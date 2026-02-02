from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlmodel import Session, select
from app.core.logging import get_logger
from app.database.connection import get_session
from app.models.job import Job
from app.models.evaluation import (
    SchemaEvaluationResult,
    DomainEvaluationResult,
    RelationshipEvaluationResult,
    EntityResolutionEvaluationResult
)
from app.services.evaluation.schema_evaluator import SchemaEvaluator
from app.services.evaluation.domain_evaluator import DomainEvaluator
from app.services.evaluation.relationship_evaluator import RelationshipEvaluator
from app.services.evaluation.entity_resolution_evaluator import EntityResolutionEvaluator
from app.services.ingestion.manager import IngestionManager
from app.services.processing.phase_5_validation_reporting.evaluation_coordinator import EvaluationCoordinator
from app.core.config import get_settings
from pathlib import Path

logger = get_logger(__name__)
settings = get_settings()
router = APIRouter(prefix='/api/evaluation', tags=['evaluation'])


@router.post('/schema/{job_id}', response_model=SchemaEvaluationResult, status_code=status.HTTP_200_OK)
def evaluate_schema(job_id: int, session: Session = Depends(get_session)):
    logger.info('Schema evaluation request received', job_id=job_id)
    
    job = session.get(Job, job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f'Job {job_id} not found'
        )
    
    if not job.job_metadata or not job.job_metadata.get('schema_detection'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Job must have schema detection completed. Please run diagnosis first.'
        )
    
    file_path = settings.UPLOAD_DIR / job.filename
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='File not found'
        )
    
    try:
        ingestion_manager = IngestionManager()
        ingestion_result = ingestion_manager.ingest_file(file_path)
        df = ingestion_result['data']
        
        schema_detection = job.job_metadata.get('schema_detection', {})
        
        from app.services.semantic.domain_discovery_service import DomainDiscoveryService
        domain_service = DomainDiscoveryService()
        domain_context = domain_service.get_domain_context_for_job(job_id)
        
        schema_evaluator = SchemaEvaluator()
        schema_evaluation = schema_evaluator.evaluate_schema_matching(
            schema_detection,
            df,
            domain_context
        )
        
        if not job.job_metadata:
            job.job_metadata = {}
        job.job_metadata['schema_evaluation'] = schema_evaluation.model_dump()
        from sqlalchemy.orm.attributes import flag_modified
        flag_modified(job, 'job_metadata')
        session.add(job)
        session.commit()
        
        logger.info('Schema evaluation completed and stored', 
                   job_id=job_id,
                   overall_score=schema_evaluation.overall_score,
                   grade=schema_evaluation.evaluation_grade)
        
        return schema_evaluation
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error('Schema evaluation failed', job_id=job_id, error=str(e), exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f'Schema evaluation failed: {str(e)}'
        )


class DomainEvaluationRequest(BaseModel):
    job_ids: List[int] = Field(..., description='List of job IDs for domain evaluation')

@router.post('/domain', response_model=DomainEvaluationResult, status_code=status.HTTP_200_OK)
def evaluate_domains(request: DomainEvaluationRequest, session: Session = Depends(get_session)):
    job_ids = request.job_ids
    logger.info('Domain evaluation request received', job_ids=job_ids)
    
    if not job_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='At least one job_id is required'
        )
    
    jobs = []
    for job_id in job_ids:
        job = session.get(Job, job_id)
        if not job:
            continue
        jobs.append(job)
    
    if not jobs:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='No valid jobs found'
        )
    
    master_schema = None
    for job in jobs:
        if job.job_metadata and job.job_metadata.get('master_schema'):
            master_schema = job.job_metadata.get('master_schema')
            break
    
    if not master_schema:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='No master schema found. Please run domain discovery first.'
        )
    
    try:
        ingestion_manager = IngestionManager()
        job_data = {}
        for job in jobs:
            file_path = settings.UPLOAD_DIR / job.filename
            if file_path.exists():
                try:
                    ingestion_result = ingestion_manager.ingest_file(file_path)
                    job_data[job.id] = {'df': ingestion_result['data']}
                except Exception as e:
                    logger.warning('Failed to load data for evaluation', job_id=job.id, error=str(e))
        
        domain_evaluator = DomainEvaluator()
        domain_evaluation = domain_evaluator.evaluate_domain_discovery(master_schema, job_data)
        
        for job in jobs:
            if not job.job_metadata:
                job.job_metadata = {}
            else:
                job.job_metadata = dict(job.job_metadata)
            job.job_metadata['domain_evaluation'] = domain_evaluation.model_dump()
            from sqlalchemy.orm.attributes import flag_modified
            flag_modified(job, 'job_metadata')
            session.add(job)
        
        session.commit()
        
        logger.info('Domain evaluation completed and stored',
                   overall_score=domain_evaluation.overall_score,
                   grade=domain_evaluation.evaluation_grade)
        
        return domain_evaluation
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error('Domain evaluation failed', job_ids=job_ids, error=str(e), exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f'Domain evaluation failed: {str(e)}'
        )


class RelationshipEvaluationRequest(BaseModel):
    job_ids: List[int] = Field(..., description='List of job IDs for relationship evaluation')

@router.post('/relationship', response_model=RelationshipEvaluationResult, status_code=status.HTTP_200_OK)
def evaluate_relationships(request: RelationshipEvaluationRequest, session: Session = Depends(get_session)):
    job_ids = request.job_ids
    logger.info('Relationship evaluation request received', job_ids=job_ids)
    
    if not job_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='At least one job_id is required'
        )
    
    jobs = []
    for job_id in job_ids:
        job = session.get(Job, job_id)
        if not job:
            continue
        jobs.append(job)
    
    if not jobs:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='No valid jobs found'
        )
    
    try:
        from app.models.relationship import Relationship
        from sqlmodel import select
        
        relationships = session.exec(
            select(Relationship).where(Relationship.job_id.in_(job_ids))
        ).all()
        
        candidates = []
        for job in jobs:
            if job.job_metadata and job.job_metadata.get('relationships'):
                candidates_data = job.job_metadata.get('relationships', {}).get('candidates', [])
                for cand_data in candidates_data:
                    try:
                        from app.models.relationship import RelationshipCandidate
                        candidates.append(RelationshipCandidate(**cand_data))
                    except Exception:
                        continue
        
        ingestion_manager = IngestionManager()
        job_data = {}
        for job in jobs:
            file_path = settings.UPLOAD_DIR / job.filename
            if file_path.exists():
                try:
                    ingestion_result = ingestion_manager.ingest_file(file_path)
                    job_data[job.id] = {'df': ingestion_result['data']}
                except Exception as e:
                    logger.warning('Failed to load data for evaluation', job_id=job.id, error=str(e))
        
        relationship_evaluator = RelationshipEvaluator()
        relationship_evaluation = relationship_evaluator.evaluate_relationships(
            list(relationships),
            job_data,
            candidates if candidates else None
        )
        
        for job in jobs:
            if not job.job_metadata:
                job.job_metadata = {}
            else:
                job.job_metadata = dict(job.job_metadata)
            job.job_metadata['relationship_evaluation'] = relationship_evaluation.model_dump()
            from sqlalchemy.orm.attributes import flag_modified
            flag_modified(job, 'job_metadata')
            session.add(job)
        
        session.commit()
        
        logger.info('Relationship evaluation completed and stored',
                   overall_score=relationship_evaluation.overall_score,
                   grade=relationship_evaluation.evaluation_grade)
        
        return relationship_evaluation
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error('Relationship evaluation failed', job_ids=job_ids, error=str(e), exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f'Relationship evaluation failed: {str(e)}'
        )


@router.post('/entity-resolution', response_model=EntityResolutionEvaluationResult, status_code=status.HTTP_200_OK)
def evaluate_entity_resolution(request: RelationshipEvaluationRequest, session: Session = Depends(get_session)):
    logger.info('Entity resolution evaluation request received', job_ids=request.job_ids)
    
    if not request.job_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='At least one job_id is required'
        )
    
    jobs = []
    for job_id in request.job_ids:
        job = session.get(Job, job_id)
        if not job:
            continue
        jobs.append(job)
    
    if not jobs:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='No valid jobs found'
        )
    
    try:
        from app.models.relationship import Relationship, RelationshipType
        from sqlmodel import select
        
        relationships = session.exec(
            select(Relationship).where(Relationship.job_id.in_(request.job_ids))
        ).all()
        
        equivalence_rels = [
            r for r in relationships
            if r.relationship_type == RelationshipType.EQUIVALENCE
        ]
        
        if not equivalence_rels:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail='No equivalence relationships found. Please run relationship detection first.'
            )
        
        ingestion_manager = IngestionManager()
        job_data = {}
        for job in jobs:
            file_path = settings.UPLOAD_DIR / job.filename
            if file_path.exists():
                try:
                    ingestion_result = ingestion_manager.ingest_file(file_path)
                    job_data[job.id] = {'df': ingestion_result['data']}
                except Exception as e:
                    logger.warning('Failed to load data for evaluation', job_id=job.id, error=str(e))
        
        entity_mappings = {}
        for job in jobs:
            if job.job_metadata and job.job_metadata.get('entity_deduplication'):
                dedup_data = job.job_metadata.get('entity_deduplication', {})
                if isinstance(dedup_data, dict) and 'mappings' in dedup_data:
                    entity_mappings.update(dedup_data['mappings'])
        
        if not entity_mappings:
            from app.services.processing.phase_2_statistical.entity_deduplication import EntityDeduplicator
            deduplicator = EntityDeduplicator()
            processed_dfs = deduplicator.deduplicate_entities(list(relationships), job_data)
            entity_mappings = deduplicator.entity_mappings
        
        entity_evaluator = EntityResolutionEvaluator()
        entity_evaluation = entity_evaluator.evaluate_entity_resolution(
            entity_mappings,
            list(relationships),
            job_data
        )
        
        for job in jobs:
            if not job.job_metadata:
                job.job_metadata = {}
            else:
                job.job_metadata = dict(job.job_metadata)
            job.job_metadata['entity_evaluation'] = entity_evaluation.model_dump()
            from sqlalchemy.orm.attributes import flag_modified
            flag_modified(job, 'job_metadata')
            session.add(job)
        
        session.commit()
        
        logger.info('Entity resolution evaluation completed and stored',
                   overall_score=entity_evaluation.overall_score,
                   grade=entity_evaluation.evaluation_grade)
        
        return entity_evaluation
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error('Entity resolution evaluation failed', job_ids=request.job_ids, error=str(e), exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f'Entity resolution evaluation failed: {str(e)}'
        )


class CompositeEvaluationRequest(BaseModel):
    job_ids: List[int] = Field(..., description='List of job IDs for composite evaluation')

@router.post('/composite', status_code=status.HTTP_200_OK)
def evaluate_composite(request: CompositeEvaluationRequest, session: Session = Depends(get_session)):
    logger.info('Composite evaluation request received', job_ids=request.job_ids)
    
    if not request.job_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='At least one job_id is required'
        )
    
    try:
        evaluation_coordinator = EvaluationCoordinator()
        composite_evaluation = evaluation_coordinator.calculate_composite_evaluation(request.job_ids)
        
        logger.info('Composite evaluation completed',
                   overall_score=composite_evaluation.get('overall_evaluation_score'),
                   grade=composite_evaluation.get('evaluation_grade'))
        
        return composite_evaluation
        
    except Exception as e:
        logger.error('Composite evaluation failed', job_ids=request.job_ids, error=str(e), exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f'Composite evaluation failed: {str(e)}'
        )
