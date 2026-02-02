import shutil
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile, status
from sqlmodel import Session, select
from pydantic import BaseModel, Field
from app.core.config import get_settings
from app.core.logging import get_logger
from app.database.connection import get_session
from app.models.job import Job, JobResponse, JobStatus, JobStage
from app.models.connection import APIConnectionConfig, ERPConnectionConfig, SQLConnectionConfig
from app.models.batch import Batch, BatchStatus
from app.services.processing.pipeline import ProcessingPipeline
from app.services.semantic.domain_discovery_service import DomainDiscoveryService
from app.models.relationship import Relationship
settings = get_settings()
logger = get_logger(__name__)
router = APIRouter(prefix='/api/jobs', tags=['jobs'])

@router.post('/upload', response_model=JobResponse, status_code=status.HTTP_201_CREATED)
async def upload_file(file: UploadFile=File(...), session: Session=Depends(get_session)):
    logger.info('File upload request received', filename=file.filename, content_type=file.content_type)
    domain_service = DomainDiscoveryService()
    try:
        file_content = await file.read()
        file_size = len(file_content)
        logger.info('File content read', filename=file.filename, size_bytes=file_size, size_mb=file_size / 1024 / 1024)
        if file_size > settings.MAX_UPLOAD_SIZE:
            logger.warning('File size exceeds limit', filename=file.filename, size=file_size, max_size=settings.MAX_UPLOAD_SIZE)
            raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=f'File size exceeds maximum of {settings.MAX_UPLOAD_SIZE} bytes')
        file_path = settings.UPLOAD_DIR / file.filename
        logger.info('Saving uploaded file', filename=file.filename, path=str(file_path))
        with open(file_path, 'wb') as f:
            f.write(file_content)
        logger.info('File saved successfully', filename=file.filename, path=str(file_path))
        file_type = Path(file.filename).suffix.lower()
        logger.info('📤 [UPLOAD] Creating job record', filename=file.filename, file_type=file_type, file_size=file_size)
        existing_jobs = session.exec(select(Job)).all()
        existing_job_ids = [j.id for j in existing_jobs]
        logger.info('📤 [UPLOAD] Jobs before creation', existing_job_count=len(existing_jobs), existing_job_ids=existing_job_ids)
        job = Job(filename=file.filename, file_type=file_type, file_size=file_size, status=JobStatus.PENDING)
        session.add(job)
        session.commit()
        session.refresh(job)
        
        batch = domain_service.create_or_get_batch(job.id, session)
        if batch:
            logger.info('Job added to batch', job_id=job.id, batch_id=batch.batch_id, batch_job_count=len(batch.job_ids))
            
            if batch.status == BatchStatus.UPLOADING:
                batch.status = BatchStatus.READY
                session.add(batch)
                session.commit()
                logger.info('Batch marked as READY', batch_id=batch.batch_id, job_count=len(batch.job_ids))
                
                if domain_service.master_schema_builder:
                    try:
                        logger.info('Attempting to auto-trigger domain discovery', batch_id=batch.batch_id, job_ids=batch.job_ids)
                        discovery_result = domain_service.discover_domains_for_jobs(batch.job_ids, batch.batch_id)
                        if discovery_result.get('success'):
                            logger.info('Domain discovery auto-triggered successfully', 
                                       batch_id=batch.batch_id, 
                                       domain_count=discovery_result.get('domain_count', 0),
                                       evaluation_stored=discovery_result.get('evaluation_stored', False))
                        else:
                            logger.warning('Domain discovery auto-trigger failed', 
                                         batch_id=batch.batch_id,
                                         error=discovery_result.get('error', 'Unknown error'))
                    except Exception as e:
                        logger.error('Failed to auto-trigger domain discovery', 
                                   batch_id=batch.batch_id, error=str(e), exc_info=True)
                else:
                    logger.warning('Domain discovery service not initialized, skipping auto-trigger', 
                                 batch_id=batch.batch_id)
        
        all_jobs_after = session.exec(select(Job)).all()
        all_job_ids_after = [j.id for j in all_jobs_after]
        logger.info('✅ [UPLOAD] Job created successfully', job_id=job.id, filename=job.filename, status=job.status, file_type=job.file_type, file_size=job.file_size, total_jobs_after=len(all_jobs_after), all_job_ids_after=all_job_ids_after, batch_id=batch.batch_id if batch else None)
        logger.info('File uploaded successfully - waiting for diagnosis step', job_id=job.id)
        return JobResponse.model_validate(job)
    except HTTPException:
        raise
    except Exception as e:
        logger.error('File upload failed', error=str(e), error_type=type(e).__name__, filename=file.filename if hasattr(file, 'filename') else 'unknown', exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

@router.get('', response_model=List[JobResponse])
def list_jobs(skip: int=0, limit: int=100, session: Session=Depends(get_session)):
    statement = select(Job).offset(skip).limit(limit).order_by(Job.created_at.desc())
    jobs = session.exec(statement).all()
    return [JobResponse.model_validate(job) for job in jobs]

@router.get('/{job_id}', response_model=JobResponse)
def get_job(job_id: int, session: Session=Depends(get_session)):
    job = session.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Job not found')
    if job.job_metadata:
        logger.debug('Job metadata structure', job_id=job_id, metadata_keys=list(job.job_metadata.keys()) if isinstance(job.job_metadata, dict) else [], has_processing_stats='processing_stats' in job.job_metadata if isinstance(job.job_metadata, dict) else False, processing_completed=job.job_metadata.get('processing_completed') if isinstance(job.job_metadata, dict) else None)
    return JobResponse.model_validate(job)

@router.delete('/{job_id}', status_code=status.HTTP_204_NO_CONTENT)
def cancel_job(job_id: int, session: Session=Depends(get_session)):
    job = session.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Job not found')
    if job.status in [JobStatus.COMPLETED, JobStatus.FAILED]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f'Cannot cancel job with status {job.status}')
    job.status = JobStatus.CANCELLED
    session.add(job)
    session.commit()
    return None

@router.post('/connect-sql', response_model=JobResponse, status_code=status.HTTP_201_CREATED)
def connect_sql(config: SQLConnectionConfig, session: Session=Depends(get_session)):
    try:
        from app.services.ingestion.sql_connection import SQLConnectionHandler
        job = Job(filename=f'sql_{config.db_type}_{config.database}', file_type='.sql', file_size=0, status=JobStatus.PENDING, job_metadata={'source_type': 'sql', 'config': config.model_dump()})
        session.add(job)
        session.commit()
        session.refresh(job)
        try:
            handler = SQLConnectionHandler()
            handler.connect_and_ingest(config.model_dump(), job.id)
        except Exception as e:
            logger.error('SQL connection failed', job_id=job.id, error=str(e))
            job.status = JobStatus.FAILED
            job.error_message = str(e)
            session.commit()
        return JobResponse.model_validate(job)
    except Exception as e:
        logger.error('SQL connection setup failed', error=str(e))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

@router.post('/connect-api', response_model=JobResponse, status_code=status.HTTP_201_CREATED)
def connect_api(config: APIConnectionConfig, session: Session=Depends(get_session)):
    try:
        from app.services.ingestion.api_handler import APIHandler
        job = Job(filename=f"api_{config.url.split('/')[-1]}", file_type='.api', file_size=0, status=JobStatus.PENDING, job_metadata={'source_type': 'api', 'config': config.model_dump()})
        session.add(job)
        session.commit()
        session.refresh(job)
        try:
            url = config.url.strip()
            if not url or len(url) < 4:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Invalid API URL. Please provide a valid HTTP/HTTPS URL.')
            from urllib.parse import urlparse
            parsed = urlparse(url)
            if not parsed.scheme or parsed.scheme not in ['http', 'https']:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='API URL must start with http:// or https://')
            if not parsed.netloc:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='API URL must include a valid domain or hostname')
            handler = APIHandler()
            handler.fetch_and_ingest(config.model_dump(), job.id)
        except HTTPException:
            raise
        except Exception as e:
            logger.error('API connection failed', job_id=job.id, error=str(e))
            job.status = JobStatus.FAILED
            job.error_message = str(e)
            session.commit()
            return JobResponse.model_validate(job)
        return JobResponse.model_validate(job)
    except Exception as e:
        logger.error('API connection setup failed', error=str(e))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

@router.post('/connect-erp', response_model=JobResponse, status_code=status.HTTP_201_CREATED)
def connect_erp(config: ERPConnectionConfig, session: Session=Depends(get_session)):
    try:
        from app.services.ingestion.erp_handler import ERPHandler
        job = Job(filename=f'erp_{config.system}', file_type='.erp', file_size=0, status=JobStatus.PENDING, job_metadata={'source_type': 'erp', 'config': config.model_dump()})
        session.add(job)
        session.commit()
        session.refresh(job)
        try:
            handler = ERPHandler()
            handler.connect_and_ingest(config.model_dump(), job.id)
        except Exception as e:
            logger.error('ERP connection failed', job_id=job.id, error=str(e))
            job.status = JobStatus.FAILED
            job.error_message = str(e)
            session.commit()
        return JobResponse.model_validate(job)
    except Exception as e:
        logger.error('ERP connection setup failed', error=str(e))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

class DiscoverDomainsRequest(BaseModel):
    job_ids: List[int] = Field(..., description='List of job IDs for domain discovery')

@router.post('/discover-domains', status_code=status.HTTP_200_OK)
def discover_domains(request: DiscoverDomainsRequest, session: Session=Depends(get_session)):
    logger.info('Domain discovery request received', job_ids=request.job_ids)
    domain_service = DomainDiscoveryService()
    result = domain_service.discover_domains_for_jobs(request.job_ids)
    if result.get('success'):
        return {
            'success': True,
            'domain_count': result.get('domain_count', 0),
            'mapping_count': result.get('mapping_count', 0),
            'domains': result.get('domains', [])
        }
    else:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=result.get('error', 'Domain discovery failed')
        )

@router.post('/{job_id}/diagnose', response_model=JobResponse, status_code=status.HTTP_200_OK)
def diagnose_job(job_id: int, session: Session=Depends(get_session)):
    logger.info('🔍 [DIAGNOSIS] Diagnosis request received', job_id=job_id, request_type='POST', endpoint='/diagnose')
    all_jobs = session.exec(select(Job)).all()
    available_ids = [j.id for j in all_jobs]
    logger.info('🔍 [DIAGNOSIS] Current jobs in database', total_jobs=len(all_jobs), available_job_ids=available_ids, requested_job_id=job_id)
    job = session.get(Job, job_id)
    if not job:
        logger.error('❌ [DIAGNOSIS] Job not found for diagnosis', requested_job_id=job_id, available_job_ids=available_ids, total_jobs=len(all_jobs), job_details=[{'id': j.id, 'filename': j.filename, 'status': j.status} for j in all_jobs])
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f'Job {job_id} not found. Available jobs: {available_ids}. Please upload files again or clear your browser session.')
    logger.info('✅ [DIAGNOSIS] Job found', job_id=job.id, filename=job.filename, status=job.status, file_type=job.file_type, file_size=job.file_size)
    file_path = settings.UPLOAD_DIR / job.filename
    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='File not found')
    try:
        logger.info('Starting diagnosis (extraction + analysis)', job_id=job_id, file_path=str(file_path))
        domain_service = DomainDiscoveryService()
        domain_context = domain_service.get_domain_context_for_job(job.id)
        if domain_context:
            logger.info('Domain context loaded for diagnosis', job_id=job_id, domain_count=len(domain_context.get('domains', {})), mapping_count=len(domain_context.get('column_mappings', {})))
        else:
            logger.info('No domain context available for diagnosis', job_id=job_id)
        pipeline = ProcessingPipeline(compliance_mode=True)
        logger.info('✅ Pipeline initialized in COMPLIANCE MODE for diagnosis', job_id=job_id)
        diagnosis_result = pipeline._extract_and_diagnose(job.id, file_path, domain_context)
        session.refresh(job)
        issues_from_result = diagnosis_result.get('issues', [])
        issues_from_metadata = job.job_metadata.get('quality_issues', []) if job.job_metadata else []
        issues_from_profile = job.job_metadata.get('data_profile', {}).get('quality_issues', []) if job.job_metadata else []
        logger.info('Job metadata structure', job_id=job_id, metadata_type=type(job.job_metadata), metadata_is_none=job.job_metadata is None, metadata_keys=list(job.job_metadata.keys()) if job.job_metadata else [], has_data_profile='data_profile' in (job.job_metadata or {}), data_profile_type=type(job.job_metadata.get('data_profile')) if job.job_metadata else None)
        logger.info('Diagnosis completed', job_id=job_id, status=job.status, issues_from_result=len(issues_from_result), issues_from_metadata=len(issues_from_metadata), issues_from_profile=len(issues_from_profile), metadata_keys=list(job.job_metadata.keys()) if job.job_metadata else [], has_data_profile='data_profile' in (job.job_metadata or {}))
        response = JobResponse.model_validate(job)
        response_metadata = response.metadata or {}
        response_quality_issues = response_metadata.get('data_profile', {}).get('quality_issues', [])
        import json
        response_dict = response.model_dump(by_alias=False)
        response_dict_json = json.dumps(response_dict, default=str)
        logger.info('JobResponse created', job_id=job_id, response_metadata_keys=list(response_metadata.keys()), response_has_data_profile='data_profile' in response_metadata, response_quality_issues_count=len(response_quality_issues), response_quality_issues_sample=response_quality_issues[:2] if response_quality_issues else [], response_has_metadata_field='metadata' in response_dict, response_has_job_metadata_field='job_metadata' in response_dict, response_dict_keys=list(response_dict.keys())[:10])
        logger.info('Response structure', job_id=job_id, response_id=response.id, response_status=response.status, response_metadata_type=type(response_metadata), response_metadata_is_dict=isinstance(response_metadata, dict))
        return response
    except Exception as e:
        logger.error('Diagnosis failed', job_id=job_id, error=str(e), error_type=type(e).__name__, exc_info=True)
        job.status = JobStatus.FAILED
        job.error_message = f'Diagnosis failed: {str(e)}'
        session.commit()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

@router.post('/{job_id}/process', response_model=JobResponse, status_code=status.HTTP_202_ACCEPTED)
def process_job(job_id: int, background_tasks: BackgroundTasks, session: Session=Depends(get_session)):
    logger.info('Processing request received', job_id=job_id)
    job = session.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Job not found')
    if not job.job_metadata or not job.job_metadata.get('diagnosis_completed'):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Job must be diagnosed first. Please run diagnosis step before processing.')
    if job.status == JobStatus.PROCESSING:
        logger.info('Job already processing', job_id=job_id)
        return JobResponse.model_validate(job)
    if job.status == JobStatus.COMPLETED:
        logger.info('Job already completed', job_id=job_id)
        return JobResponse.model_validate(job)
    file_path = settings.UPLOAD_DIR / job.filename
    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='File not found')
    job.status = JobStatus.PROCESSING
    job.current_stage = JobStage.EXTRACTING
    job.progress = 0
    session.commit()

    def run_processing():
        try:
            logger.info('Starting background processing', job_id=job_id, file_path=str(file_path))
            # Initialize pipeline in COMPLIANCE MODE (LLM can be used for fixes with user approval)
            pipeline = ProcessingPipeline(compliance_mode=True)
            logger.info('✅ Pipeline initialized in COMPLIANCE MODE for processing', job_id=job_id)
            process_result = pipeline._process_data(job_id, file_path)
            logger.info('Background processing completed', job_id=job_id, result=process_result)
        except Exception as e:
            logger.error('Background processing failed', job_id=job_id, error=str(e), error_type=type(e).__name__, exc_info=True)
            session_gen = get_session()
            session = next(session_gen)
            try:
                job = session.get(Job, job_id)
                if job:
                    job.status = JobStatus.FAILED
                    job.error_message = f'Processing failed: {str(e)}'
                    session.commit()
            finally:
                try:
                    session.close()
                except:
                    pass
    background_tasks.add_task(run_processing)
    logger.info('Processing started in background', job_id=job_id)
    return JobResponse.model_validate(job)


class ProcessWithCategoriesRequest(BaseModel):
    job_ids: List[int]
    selected_categories: Optional[List[str]] = None


class ProcessingResultResponse(BaseModel):
    status: str
    job_ids: List[int]
    total_fixes_applied: int
    phase1_statistics: dict
    processed_files: List[dict]


class Phase2ProcessingResultResponse(BaseModel):
    status: str
    job_ids: List[int]
    total_fixes_applied: int
    phase2_statistics: dict
    processed_files: List[dict]


class CombinedProcessingResultResponse(BaseModel):
    status: str
    job_ids: List[int]
    total_fixes_applied: int
    phase1_statistics: dict
    phase2_statistics: dict
    processed_files: List[dict]


class Phase3ProcessingResultResponse(BaseModel):
    status: str
    job_ids: List[int]
    total_fixes_applied: int
    phase3_statistics: dict
    processed_files: List[dict]


class FullProcessingResultResponse(BaseModel):
    status: str
    job_ids: List[int]
    total_fixes_applied: int
    phase1_statistics: dict
    phase2_statistics: dict
    phase3_statistics: dict
    processed_files: List[dict]


class Phase4ProcessingResultResponse(BaseModel):
    status: str
    job_ids: List[int]
    unified_dataset_info: dict
    phase4_statistics: dict
    export_files: List[dict]


class CompleteProcessingResultResponse(BaseModel):
    status: str
    job_ids: List[int]
    total_fixes_applied: int
    phase1_statistics: dict
    phase2_statistics: dict
    phase3_statistics: dict
    phase4_statistics: dict
    unified_dataset_info: dict
    export_files: List[dict]


class Phase5ValidationResultResponse(BaseModel):
    status: str
    job_ids: List[int]
    quality_assessment: dict
    metrics_comparison: dict
    reports_generated: List[dict]
    visualization_data: dict


class UltimateProcessingResultResponse(BaseModel):
    status: str
    job_ids: List[int]
    total_fixes_applied: int
    phase1_statistics: dict
    phase2_statistics: dict
    phase3_statistics: dict
    phase4_statistics: dict
    phase5_statistics: dict
    unified_dataset_info: dict
    export_files: List[dict]
    quality_assessment: dict
    metrics_comparison: dict
    reports_generated: List[dict]
    visualization_data: dict


@router.post('/process_with_categories', response_model=ProcessingResultResponse, status_code=status.HTTP_200_OK)
def process_with_categories(
    request: ProcessWithCategoriesRequest,
    session: Session = Depends(get_session)
):
    
    logger.info('Processing with category selection requested',
               job_ids=request.job_ids,
               selected_categories=request.selected_categories or ['all'])
    
    if not request.job_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='At least one job_id required'
        )
    
    jobs = []
    for job_id in request.job_ids:
        job = session.get(Job, job_id)
        if not job:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f'Job {job_id} not found'
            )
        
        if not job.job_metadata or not job.job_metadata.get('diagnosis_completed'):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f'Job {job_id} must be diagnosed first'
            )
        
        jobs.append(job)
    
    relationships = session.exec(
        select(Relationship).where(
            Relationship.source_file_id.in_(request.job_ids) |
            Relationship.target_file_id.in_(request.job_ids)
        )
    ).all()
    
    logger.info('Relationships loaded for processing',
               relationship_count=len(relationships),
               approved_count=len([r for r in relationships if r.status == 'approved']))
    
    from app.services.processing.phase_1_relationship_driven import Phase1Coordinator
    
    coordinator = Phase1Coordinator()
    
    selected_categories = request.selected_categories or ['all']
    
    try:
        phase1_result = coordinator.execute_phase1(
            job_ids=request.job_ids,
            relationships=list(relationships),
            selected_categories=selected_categories
        )
        
        processed_files = []
        for job_id in request.job_ids:
            job = session.get(Job, job_id)
            processed_files.append({
                'job_id': job_id,
                'filename': job.filename,
                'rows_processed': len(phase1_result['processed_dataframes'].get(job_id, [])),
                'fixes_applied': sum(
                    1 for fix in phase1_result['fixes_applied']['cross_file_propagation']
                    if fix.get('file_id') == job_id
                ) + sum(
                    1 for fix in phase1_result['fixes_applied']['format_harmonization']
                    if fix.get('file_id') == job_id
                ) + sum(
                    1 for fix in phase1_result['fixes_applied']['constraint_validation']
                    if fix.get('file_id') == job_id
                )
            })
        
        logger.info('Phase 1 processing completed successfully',
                   job_count=len(request.job_ids),
                   total_fixes=phase1_result['total_fixes'])
        
        return ProcessingResultResponse(
            status='phase1_completed',
            job_ids=request.job_ids,
            total_fixes_applied=phase1_result['total_fixes'],
            phase1_statistics=phase1_result['statistics'],
            processed_files=processed_files
        )
    
    except Exception as e:
        logger.error('Processing with categories failed',
                    job_ids=request.job_ids,
                    error=str(e),
                    error_type=type(e).__name__,
                    exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f'Processing failed: {str(e)}'
        )


@router.post('/process_phase2', response_model=Phase2ProcessingResultResponse, status_code=status.HTTP_200_OK)
def process_phase2(
    request: ProcessWithCategoriesRequest,
    session: Session = Depends(get_session)
):
    
    logger.info('Phase 2 processing with category selection requested',
               job_ids=request.job_ids,
               selected_categories=request.selected_categories or ['all'])
    
    if not request.job_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='At least one job_id required'
        )
    
    jobs = []
    for job_id in request.job_ids:
        job = session.get(Job, job_id)
        if not job:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f'Job {job_id} not found'
            )
        
        if not job.job_metadata or not job.job_metadata.get('diagnosis_completed'):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f'Job {job_id} must be diagnosed first'
            )
        
        jobs.append(job)
    
    relationships = session.exec(
        select(Relationship).where(
            Relationship.source_file_id.in_(request.job_ids) |
            Relationship.target_file_id.in_(request.job_ids)
        )
    ).all()
    
    logger.info('Relationships loaded for Phase 2 processing',
               relationship_count=len(relationships))
    
    from app.services.processing.phase_2_statistical import Phase2Coordinator
    
    coordinator = Phase2Coordinator()
    
    selected_categories = request.selected_categories or ['all']
    
    try:
        phase2_result = coordinator.execute_phase2(
            job_ids=request.job_ids,
            relationships=list(relationships),
            selected_categories=selected_categories
        )
        
        processed_files = []
        for job_id in request.job_ids:
            job = session.get(Job, job_id)
            processed_files.append({
                'job_id': job_id,
                'filename': job.filename,
                'rows_processed': len(phase2_result['processed_dataframes'].get(job_id, [])),
                'fixes_applied': sum(
                    1 for fix in phase2_result['fixes_applied']['contextual_imputation']
                    if fix.get('file_id') == job_id
                ) + sum(
                    1 for fix in phase2_result['fixes_applied']['taxonomy_correction']
                    if fix.get('file_id') == job_id
                ) + sum(
                    1 for fix in phase2_result['fixes_applied']['entity_deduplication']
                    if fix.get('file_id') == job_id
                )
            })
        
        logger.info('Phase 2 processing completed successfully',
                   job_count=len(request.job_ids),
                   total_fixes=phase2_result['total_fixes'])
        
        return Phase2ProcessingResultResponse(
            status='phase2_completed',
            job_ids=request.job_ids,
            total_fixes_applied=phase2_result['total_fixes'],
            phase2_statistics=phase2_result['statistics'],
            processed_files=processed_files
        )
    
    except Exception as e:
        logger.error('Phase 2 processing failed',
                    job_ids=request.job_ids,
                    error=str(e),
                    error_type=type(e).__name__,
                    exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f'Phase 2 processing failed: {str(e)}'
        )


@router.post('/process_combined', response_model=CombinedProcessingResultResponse, status_code=status.HTTP_200_OK)
def process_combined(
    request: ProcessWithCategoriesRequest,
    session: Session = Depends(get_session)
):
    
    logger.info('Combined Phase 1 + Phase 2 processing requested',
               job_ids=request.job_ids,
               selected_categories=request.selected_categories or ['all'])
    
    if not request.job_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='At least one job_id required'
        )
    
    jobs = []
    for job_id in request.job_ids:
        job = session.get(Job, job_id)
        if not job:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f'Job {job_id} not found'
            )
        
        if not job.job_metadata or not job.job_metadata.get('diagnosis_completed'):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f'Job {job_id} must be diagnosed first'
            )
        
        jobs.append(job)
    
    relationships = session.exec(
        select(Relationship).where(
            Relationship.source_file_id.in_(request.job_ids) |
            Relationship.target_file_id.in_(request.job_ids)
        )
    ).all()
    
    logger.info('Relationships loaded for combined processing',
               relationship_count=len(relationships))
    
    from app.services.processing.phase_1_relationship_driven import Phase1Coordinator
    from app.services.processing.phase_2_statistical import Phase2Coordinator
    
    phase1_coordinator = Phase1Coordinator()
    phase2_coordinator = Phase2Coordinator()
    
    selected_categories = request.selected_categories or ['all']
    
    try:
        logger.info('Starting Phase 1 of combined processing')
        phase1_result = phase1_coordinator.execute_phase1(
            job_ids=request.job_ids,
            relationships=list(relationships),
            selected_categories=selected_categories
        )
        
        logger.info('Phase 1 completed, starting Phase 2 with Phase 1 results')
        phase2_result = phase2_coordinator.execute_phase2(
            job_ids=request.job_ids,
            relationships=list(relationships),
            selected_categories=selected_categories,
            job_data=phase1_result['job_data']
        )
        
        total_fixes = phase1_result['total_fixes'] + phase2_result['total_fixes']
        
        processed_files = []
        for job_id in request.job_ids:
            job = session.get(Job, job_id)
            
            phase1_fixes = sum(
                1 for fix in phase1_result['fixes_applied']['cross_file_propagation']
                if fix.get('file_id') == job_id
            ) + sum(
                1 for fix in phase1_result['fixes_applied']['format_harmonization']
                if fix.get('file_id') == job_id
            ) + sum(
                1 for fix in phase1_result['fixes_applied']['constraint_validation']
                if fix.get('file_id') == job_id
            )
            
            phase2_fixes = sum(
                1 for fix in phase2_result['fixes_applied']['contextual_imputation']
                if fix.get('file_id') == job_id
            ) + sum(
                1 for fix in phase2_result['fixes_applied']['taxonomy_correction']
                if fix.get('file_id') == job_id
            ) + sum(
                1 for fix in phase2_result['fixes_applied']['entity_deduplication']
                if fix.get('file_id') == job_id
            )
            
            processed_files.append({
                'job_id': job_id,
                'filename': job.filename,
                'rows_processed': len(phase2_result['processed_dataframes'].get(job_id, [])),
                'phase1_fixes': phase1_fixes,
                'phase2_fixes': phase2_fixes,
                'total_fixes': phase1_fixes + phase2_fixes
            })
        
        logger.info('Combined processing completed successfully',
                   job_count=len(request.job_ids),
                   phase1_fixes=phase1_result['total_fixes'],
                   phase2_fixes=phase2_result['total_fixes'],
                   total_fixes=total_fixes)
        
        return CombinedProcessingResultResponse(
            status='combined_completed',
            job_ids=request.job_ids,
            total_fixes_applied=total_fixes,
            phase1_statistics=phase1_result['statistics'],
            phase2_statistics=phase2_result['statistics'],
            processed_files=processed_files
        )
    
    except Exception as e:
        logger.error('Combined processing failed',
                    job_ids=request.job_ids,
                    error=str(e),
                    error_type=type(e).__name__,
                    exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f'Combined processing failed: {str(e)}'
        )


@router.post('/process_phase3', response_model=Phase3ProcessingResultResponse, status_code=status.HTTP_200_OK)
def process_phase3(
    request: ProcessWithCategoriesRequest,
    session: Session = Depends(get_session)
):
    
    logger.info('Phase 3 processing with category selection requested',
               job_ids=request.job_ids,
               selected_categories=request.selected_categories or ['all'])
    
    if not request.job_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='At least one job_id required'
        )
    
    jobs = []
    for job_id in request.job_ids:
        job = session.get(Job, job_id)
        if not job:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f'Job {job_id} not found'
            )
        
        if not job.job_metadata or not job.job_metadata.get('diagnosis_completed'):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f'Job {job_id} must be diagnosed first'
            )
        
        jobs.append(job)
    
    relationships = session.exec(
        select(Relationship).where(
            Relationship.source_file_id.in_(request.job_ids) |
            Relationship.target_file_id.in_(request.job_ids)
        )
    ).all()
    
    logger.info('Relationships loaded for Phase 3 processing',
               relationship_count=len(relationships))
    
    from app.services.processing.phase_3_ml_enhanced import Phase3Coordinator
    
    coordinator = Phase3Coordinator()
    
    selected_categories = request.selected_categories or ['all']
    
    try:
        phase3_result = coordinator.execute_phase3(
            job_ids=request.job_ids,
            relationships=list(relationships),
            selected_categories=selected_categories
        )
        
        processed_files = []
        for job_id in request.job_ids:
            job = session.get(Job, job_id)
            processed_files.append({
                'job_id': job_id,
                'filename': job.filename,
                'rows_processed': len(phase3_result['processed_dataframes'].get(job_id, [])),
                'fixes_applied': sum(
                    1 for fix in phase3_result['fixes_applied']['anomaly_detection']
                    if fix.get('file_id') == job_id
                ) + sum(
                    1 for fix in phase3_result['fixes_applied']['pattern_learning']
                    if fix.get('file_id') == job_id
                ) + sum(
                    1 for fix in phase3_result['fixes_applied']['intelligent_transformation']
                    if fix.get('file_id') == job_id
                )
            })
        
        logger.info('Phase 3 processing completed successfully',
                   job_count=len(request.job_ids),
                   total_fixes=phase3_result['total_fixes'])
        
        return Phase3ProcessingResultResponse(
            status='phase3_completed',
            job_ids=request.job_ids,
            total_fixes_applied=phase3_result['total_fixes'],
            phase3_statistics=phase3_result['statistics'],
            processed_files=processed_files
        )
    
    except Exception as e:
        logger.error('Phase 3 processing failed',
                    job_ids=request.job_ids,
                    error=str(e),
                    error_type=type(e).__name__,
                    exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f'Phase 3 processing failed: {str(e)}'
        )


@router.post('/process_full', response_model=FullProcessingResultResponse, status_code=status.HTTP_200_OK)
def process_full(
    request: ProcessWithCategoriesRequest,
    session: Session = Depends(get_session)
):
    
    logger.info('Full Phase 1 + 2 + 3 processing requested',
               job_ids=request.job_ids,
               selected_categories=request.selected_categories or ['all'])
    
    if not request.job_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='At least one job_id required'
        )
    
    jobs = []
    for job_id in request.job_ids:
        job = session.get(Job, job_id)
        if not job:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f'Job {job_id} not found'
            )
        
        if not job.job_metadata or not job.job_metadata.get('diagnosis_completed'):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f'Job {job_id} must be diagnosed first'
            )
        
        jobs.append(job)
    
    relationships = session.exec(
        select(Relationship).where(
            Relationship.source_file_id.in_(request.job_ids) |
            Relationship.target_file_id.in_(request.job_ids)
        )
    ).all()
    
    logger.info('Relationships loaded for full processing',
               relationship_count=len(relationships))
    
    from app.services.processing.phase_1_relationship_driven import Phase1Coordinator
    from app.services.processing.phase_2_statistical import Phase2Coordinator
    from app.services.processing.phase_3_ml_enhanced import Phase3Coordinator
    
    phase1_coordinator = Phase1Coordinator()
    phase2_coordinator = Phase2Coordinator()
    phase3_coordinator = Phase3Coordinator()
    
    selected_categories = request.selected_categories or ['all']
    
    try:
        logger.info('Starting Phase 1 of full processing')
        phase1_result = phase1_coordinator.execute_phase1(
            job_ids=request.job_ids,
            relationships=list(relationships),
            selected_categories=selected_categories
        )
        
        logger.info('Phase 1 completed, starting Phase 2 with Phase 1 results')
        phase2_result = phase2_coordinator.execute_phase2(
            job_ids=request.job_ids,
            relationships=list(relationships),
            selected_categories=selected_categories,
            job_data=phase1_result['job_data']
        )
        
        logger.info('Phase 2 completed, starting Phase 3 with Phase 2 results')
        phase3_result = phase3_coordinator.execute_phase3(
            job_ids=request.job_ids,
            relationships=list(relationships),
            selected_categories=selected_categories,
            job_data=phase2_result['job_data']
        )
        
        total_fixes = (
            phase1_result['total_fixes'] + 
            phase2_result['total_fixes'] + 
            phase3_result['total_fixes']
        )
        
        processed_files = []
        for job_id in request.job_ids:
            job = session.get(Job, job_id)
            
            phase1_fixes = sum(
                1 for fix in phase1_result['fixes_applied']['cross_file_propagation']
                if fix.get('file_id') == job_id
            ) + sum(
                1 for fix in phase1_result['fixes_applied']['format_harmonization']
                if fix.get('file_id') == job_id
            ) + sum(
                1 for fix in phase1_result['fixes_applied']['constraint_validation']
                if fix.get('file_id') == job_id
            )
            
            phase2_fixes = sum(
                1 for fix in phase2_result['fixes_applied']['contextual_imputation']
                if fix.get('file_id') == job_id
            ) + sum(
                1 for fix in phase2_result['fixes_applied']['taxonomy_correction']
                if fix.get('file_id') == job_id
            ) + sum(
                1 for fix in phase2_result['fixes_applied']['entity_deduplication']
                if fix.get('file_id') == job_id
            )
            
            phase3_fixes = sum(
                1 for fix in phase3_result['fixes_applied']['anomaly_detection']
                if fix.get('file_id') == job_id
            ) + sum(
                1 for fix in phase3_result['fixes_applied']['pattern_learning']
                if fix.get('file_id') == job_id
            ) + sum(
                1 for fix in phase3_result['fixes_applied']['intelligent_transformation']
                if fix.get('file_id') == job_id
            )
            
            processed_files.append({
                'job_id': job_id,
                'filename': job.filename,
                'rows_processed': len(phase3_result['processed_dataframes'].get(job_id, [])),
                'phase1_fixes': phase1_fixes,
                'phase2_fixes': phase2_fixes,
                'phase3_fixes': phase3_fixes,
                'total_fixes': phase1_fixes + phase2_fixes + phase3_fixes
            })
        
        logger.info('Full processing completed successfully',
                   job_count=len(request.job_ids),
                   phase1_fixes=phase1_result['total_fixes'],
                   phase2_fixes=phase2_result['total_fixes'],
                   phase3_fixes=phase3_result['total_fixes'],
                   total_fixes=total_fixes)
        
        return FullProcessingResultResponse(
            status='full_completed',
            job_ids=request.job_ids,
            total_fixes_applied=total_fixes,
            phase1_statistics=phase1_result['statistics'],
            phase2_statistics=phase2_result['statistics'],
            phase3_statistics=phase3_result['statistics'],
            processed_files=processed_files
        )
    
    except Exception as e:
        logger.error('Full processing failed',
                    job_ids=request.job_ids,
                    error=str(e),
                    error_type=type(e).__name__,
                    exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f'Full processing failed: {str(e)}'
        )


@router.post('/process_phase4', response_model=Phase4ProcessingResultResponse, status_code=status.HTTP_200_OK)
def process_phase4(
    request: ProcessWithCategoriesRequest,
    session: Session = Depends(get_session)
):
    
    logger.info('Phase 4 unified dataset creation requested',
               job_ids=request.job_ids)
    
    if not request.job_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='At least one job_id required'
        )
    
    if len(request.job_ids) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='At least 2 jobs required for unified dataset creation'
        )
    
    jobs = []
    for job_id in request.job_ids:
        job = session.get(Job, job_id)
        if not job:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f'Job {job_id} not found'
            )
        
        if not job.job_metadata or not job.job_metadata.get('diagnosis_completed'):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f'Job {job_id} must be diagnosed first'
            )
        
        jobs.append(job)
    
    relationships = session.exec(
        select(Relationship).where(
            Relationship.source_file_id.in_(request.job_ids) |
            Relationship.target_file_id.in_(request.job_ids)
        )
    ).all()
    
    logger.info('Relationships loaded for Phase 4 processing',
               relationship_count=len(relationships))
    
    from app.services.processing.phase_4_unified_dataset import Phase4Coordinator
    
    coordinator = Phase4Coordinator()
    
    try:
        phase4_result = coordinator.execute_phase4(
            job_ids=request.job_ids,
            relationships=list(relationships),
            export_formats=['csv', 'excel']
        )
        
        logger.info('Phase 4 processing completed successfully',
                   job_count=len(request.job_ids),
                   unified_rows=phase4_result['summary']['total_rows'],
                   unified_columns=phase4_result['summary']['total_columns'])
        
        return Phase4ProcessingResultResponse(
            status='phase4_completed',
            job_ids=request.job_ids,
            unified_dataset_info=phase4_result['summary'],
            phase4_statistics=phase4_result['statistics'],
            export_files=phase4_result['export_results']['exported_files']
        )
    
    except Exception as e:
        logger.error('Phase 4 processing failed',
                    job_ids=request.job_ids,
                    error=str(e),
                    error_type=type(e).__name__,
                    exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f'Phase 4 processing failed: {str(e)}'
        )


@router.post('/process_complete', response_model=CompleteProcessingResultResponse, status_code=status.HTTP_200_OK)
def process_complete(
    request: ProcessWithCategoriesRequest,
    session: Session = Depends(get_session)
):
    
    logger.info('Complete Phase 1+2+3+4 processing requested',
               job_ids=request.job_ids,
               selected_categories=request.selected_categories or ['all'])
    
    if not request.job_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='At least one job_id required'
        )
    
    if len(request.job_ids) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='At least 2 jobs required for complete processing with unified dataset'
        )
    
    jobs = []
    for job_id in request.job_ids:
        job = session.get(Job, job_id)
        if not job:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f'Job {job_id} not found'
            )
        
        if not job.job_metadata or not job.job_metadata.get('diagnosis_completed'):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f'Job {job_id} must be diagnosed first'
            )
        
        jobs.append(job)
    
    relationships = session.exec(
        select(Relationship).where(
            Relationship.source_file_id.in_(request.job_ids) |
            Relationship.target_file_id.in_(request.job_ids)
        )
    ).all()
    
    logger.info('Relationships loaded for complete processing',
               relationship_count=len(relationships))
    
    from app.services.processing.phase_1_relationship_driven import Phase1Coordinator
    from app.services.processing.phase_2_statistical import Phase2Coordinator
    from app.services.processing.phase_3_ml_enhanced import Phase3Coordinator
    from app.services.processing.phase_4_unified_dataset import Phase4Coordinator
    
    phase1_coordinator = Phase1Coordinator()
    phase2_coordinator = Phase2Coordinator()
    phase3_coordinator = Phase3Coordinator()
    phase4_coordinator = Phase4Coordinator()
    
    selected_categories = request.selected_categories or ['all']
    
    try:
        logger.info('Starting Phase 1 of complete processing')
        phase1_result = phase1_coordinator.execute_phase1(
            job_ids=request.job_ids,
            relationships=list(relationships),
            selected_categories=selected_categories
        )
        
        logger.info('Phase 1 completed, starting Phase 2')
        phase2_result = phase2_coordinator.execute_phase2(
            job_ids=request.job_ids,
            relationships=list(relationships),
            selected_categories=selected_categories,
            job_data=phase1_result['job_data']
        )
        
        logger.info('Phase 2 completed, starting Phase 3')
        phase3_result = phase3_coordinator.execute_phase3(
            job_ids=request.job_ids,
            relationships=list(relationships),
            selected_categories=selected_categories,
            job_data=phase2_result['job_data']
        )
        
        logger.info('Phase 3 completed, starting Phase 4')
        phase4_result = phase4_coordinator.execute_phase4(
            job_ids=request.job_ids,
            relationships=list(relationships),
            export_formats=['csv', 'excel', 'json'],
            job_data=phase3_result['job_data']
        )
        
        total_fixes = (
            phase1_result['total_fixes'] + 
            phase2_result['total_fixes'] + 
            phase3_result['total_fixes']
        )
        
        logger.info('Complete processing finished successfully',
                   job_count=len(request.job_ids),
                   phase1_fixes=phase1_result['total_fixes'],
                   phase2_fixes=phase2_result['total_fixes'],
                   phase3_fixes=phase3_result['total_fixes'],
                   total_fixes=total_fixes,
                   unified_rows=phase4_result['summary']['total_rows'],
                   unified_columns=phase4_result['summary']['total_columns'])
        
        return CompleteProcessingResultResponse(
            status='complete_processing_finished',
            job_ids=request.job_ids,
            total_fixes_applied=total_fixes,
            phase1_statistics=phase1_result['statistics'],
            phase2_statistics=phase2_result['statistics'],
            phase3_statistics=phase3_result['statistics'],
            phase4_statistics=phase4_result['statistics'],
            unified_dataset_info=phase4_result['summary'],
            export_files=phase4_result['export_results']['exported_files']
        )
    
    except Exception as e:
        logger.error('Complete processing failed',
                    job_ids=request.job_ids,
                    error=str(e),
                    error_type=type(e).__name__,
                    exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f'Complete processing failed: {str(e)}'
        )


@router.post('/process_phase5', response_model=Phase5ValidationResultResponse, status_code=status.HTTP_200_OK)
def process_phase5(
    request: ProcessWithCategoriesRequest,
    session: Session = Depends(get_session)
):
    
    logger.info('Phase 5 validation & reporting requested',
               job_ids=request.job_ids)
    
    if not request.job_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='At least one job_id required'
        )
    
    if len(request.job_ids) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='At least 2 jobs required for validation'
        )
    
    jobs = []
    for job_id in request.job_ids:
        job = session.get(Job, job_id)
        if not job:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f'Job {job_id} not found'
            )
        
        if not job.job_metadata or not job.job_metadata.get('diagnosis_completed'):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f'Job {job_id} must be diagnosed first'
            )
        
        jobs.append(job)
    
    relationships = session.exec(
        select(Relationship).where(
            Relationship.source_file_id.in_(request.job_ids) |
            Relationship.target_file_id.in_(request.job_ids)
        )
    ).all()
    
    logger.info('Relationships loaded for Phase 5 validation',
               relationship_count=len(relationships))
    
    from app.services.processing.phase_4_unified_dataset import Phase4Coordinator
    from app.services.processing.phase_5_validation_reporting import Phase5Coordinator
    
    phase4_coordinator = Phase4Coordinator()
    phase5_coordinator = Phase5Coordinator()
    
    try:
        logger.info('Creating unified dataset for validation')
        phase4_result = phase4_coordinator.execute_phase4(
            job_ids=request.job_ids,
            relationships=list(relationships),
            export_formats=['csv']
        )
        
        logger.info('Starting Phase 5 validation and reporting')
        phase5_result = phase5_coordinator.execute_phase5(
            job_ids=request.job_ids,
            unified_df=phase4_result['unified_dataframe'],
            unified_schema=phase4_result['unified_schema'],
            processing_summary={}
        )
        
        logger.info('Phase 5 validation completed successfully',
                   job_count=len(request.job_ids),
                   quality_score=phase5_result['summary']['overall_quality_score'],
                   quality_grade=phase5_result['summary']['quality_grade'])
        
        return Phase5ValidationResultResponse(
            status='phase5_completed',
            job_ids=request.job_ids,
            quality_assessment={
                'overall_score': phase5_result['validation_results']['overall_score'],
                'quality_grade': phase5_result['validation_results']['quality_grade'],
                'validation_passed': phase5_result['validation_results']['validation_passed'],
                'dimension_scores': phase5_result['validation_results']['dimension_scores']
            },
            metrics_comparison={
                'before': phase5_result['metrics_results']['before'],
                'after': phase5_result['metrics_results']['after'],
                'improvements': phase5_result['metrics_results']['improvements']
            },
            reports_generated=phase5_result['report_results']['generated_reports'],
            visualization_data=phase5_result['visualization_data']
        )
    
    except Exception as e:
        logger.error('Phase 5 validation failed',
                    job_ids=request.job_ids,
                    error=str(e),
                    error_type=type(e).__name__,
                    exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f'Phase 5 validation failed: {str(e)}'
        )


def convert_numpy_types(obj):
    """Recursively convert numpy/pandas types to native Python types for JSON serialization."""
    import numpy as np
    import pandas as pd
    
    if isinstance(obj, dict):
        return {key: convert_numpy_types(value) for key, value in obj.items()}
    elif isinstance(obj, list):
        return [convert_numpy_types(item) for item in obj]
    elif isinstance(obj, tuple):
        return tuple(convert_numpy_types(item) for item in obj)
    elif isinstance(obj, (np.integer, np.int64, np.int32)):
        return int(obj)
    elif isinstance(obj, (np.floating, np.float64, np.float32)):
        return float(obj)
    elif isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif pd.isna(obj):
        return None
    else:
        return obj

@router.post('/process_ultimate', response_model=UltimateProcessingResultResponse, status_code=status.HTTP_200_OK)
def process_ultimate(
    request: ProcessWithCategoriesRequest,
    session: Session = Depends(get_session)
):
    
    logger.info('ULTIMATE PROCESSING (Phase 1+2+3+4+5) requested',
               job_ids=request.job_ids,
               selected_categories=request.selected_categories or ['all'])
    
    if not request.job_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='At least one job_id required'
        )
    
    if len(request.job_ids) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='At least 2 jobs required for ultimate processing'
        )
    
    jobs = []
    for job_id in request.job_ids:
        job = session.get(Job, job_id)
        if not job:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f'Job {job_id} not found'
            )
        
        if not job.job_metadata or not job.job_metadata.get('diagnosis_completed'):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f'Job {job_id} must be diagnosed first'
            )
        
        jobs.append(job)
    
    relationships = session.exec(
        select(Relationship).where(
            Relationship.source_file_id.in_(request.job_ids) |
            Relationship.target_file_id.in_(request.job_ids)
        )
    ).all()
    
    logger.info('Relationships loaded for ultimate processing',
               relationship_count=len(relationships))
    
    from app.services.processing.phase_1_relationship_driven import Phase1Coordinator
    from app.services.processing.phase_2_statistical import Phase2Coordinator
    from app.services.processing.phase_3_ml_enhanced import Phase3Coordinator
    from app.services.processing.phase_4_unified_dataset import Phase4Coordinator
    from app.services.processing.phase_5_validation_reporting import Phase5Coordinator
    
    phase1_coordinator = Phase1Coordinator()
    phase2_coordinator = Phase2Coordinator()
    phase3_coordinator = Phase3Coordinator()
    phase4_coordinator = Phase4Coordinator()
    phase5_coordinator = Phase5Coordinator()
    
    selected_categories = request.selected_categories or ['all']
    
    try:
        logger.info('=== ULTIMATE PROCESSING STARTING ===')
        
        logger.info('Phase 1: Relationship-driven fixes')
        phase1_result = phase1_coordinator.execute_phase1(
            job_ids=request.job_ids,
            relationships=list(relationships),
            selected_categories=selected_categories
        )
        
        logger.info('Phase 2: Statistical & embedding-based fixes')
        phase2_result = phase2_coordinator.execute_phase2(
            job_ids=request.job_ids,
            relationships=list(relationships),
            selected_categories=selected_categories,
            job_data=phase1_result['job_data']
        )
        
        logger.info('Phase 3: ML-enhanced cleaning')
        phase3_result = phase3_coordinator.execute_phase3(
            job_ids=request.job_ids,
            relationships=list(relationships),
            selected_categories=selected_categories,
            job_data=phase2_result['job_data']
        )
        
        logger.info('Phase 4: Unified dataset creation')
        phase4_result = phase4_coordinator.execute_phase4(
            job_ids=request.job_ids,
            relationships=list(relationships),
            export_formats=['csv', 'excel', 'json'],
            job_data=phase3_result['job_data']
        )
        
        logger.info('Phase 5: Validation & reporting')
        
        processing_summary = {
            'phase1': phase1_result,
            'phase2': phase2_result,
            'phase3': phase3_result,
            'phase4': phase4_result
        }
        
        phase5_result = phase5_coordinator.execute_phase5(
            job_ids=request.job_ids,
            unified_df=phase4_result['unified_dataframe'],
            unified_schema=phase4_result['unified_schema'],
            processing_summary=processing_summary
        )
        
        total_fixes = (
            phase1_result['total_fixes'] + 
            phase2_result['total_fixes'] + 
            phase3_result['total_fixes']
        )
        
        logger.info('=== ULTIMATE PROCESSING COMPLETED ===',
                   job_count=len(request.job_ids),
                   phase1_fixes=phase1_result['total_fixes'],
                   phase2_fixes=phase2_result['total_fixes'],
                   phase3_fixes=phase3_result['total_fixes'],
                   total_fixes=total_fixes,
                   unified_rows=phase4_result['summary']['total_rows'],
                   unified_columns=phase4_result['summary']['total_columns'],
                   quality_score=phase5_result['summary']['overall_quality_score'],
                   quality_grade=phase5_result['summary']['quality_grade'])
        
        response_data = {
            'status': 'ultimate_processing_completed',
            'job_ids': request.job_ids,
            'total_fixes_applied': int(total_fixes),
            'phase1_statistics': phase1_result['statistics'],
            'phase2_statistics': phase2_result['statistics'],
            'phase3_statistics': phase3_result['statistics'],
            'phase4_statistics': phase4_result['statistics'],
            'phase5_statistics': phase5_result['statistics'],
            'unified_dataset_info': phase4_result['summary'],
            'export_files': phase4_result['export_results']['exported_files'],
            'quality_assessment': {
                'overall_score': phase5_result['validation_results']['overall_score'],
                'quality_grade': phase5_result['validation_results']['quality_grade'],
                'validation_passed': phase5_result['validation_results']['validation_passed'],
                'dimension_scores': phase5_result['validation_results']['dimension_scores']
            },
            'reports_generated': phase5_result['report_results']['generated_reports'],
            'visualization_data': phase5_result['visualization_data'],
            'metrics_comparison': phase5_result['metrics_results']
        }
        
        response_data = convert_numpy_types(response_data)
        
        return UltimateProcessingResultResponse(**response_data)
    
    except Exception as e:
        logger.error('Ultimate processing failed',
                    job_ids=request.job_ids,
                    error=str(e),
                    error_type=type(e).__name__,
                    exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f'Ultimate processing failed: {str(e)}'
        )