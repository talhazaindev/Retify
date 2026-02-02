from typing import Any, Dict, List, Optional
from uuid import uuid4
from datetime import datetime
from app.core.logging import get_logger
from app.database.connection import get_session
from app.models.job import Job, JobStatus
from app.models.batch import Batch, BatchStatus
from app.models.semantic import MasterSchema
from app.services.ingestion.manager import IngestionManager
from app.services.semantic.master_schema import MasterSchemaBuilder
from app.services.semantic.domain_detector import SemanticDomainDetector
from app.services.semantic.value_analyzer import ValueSemanticAnalyzer
from app.core.config import get_settings
from sqlmodel import select

logger = get_logger(__name__)
settings = get_settings()


class DomainDiscoveryService:
    
    def __init__(self):
        self.ingestion_manager = IngestionManager()
        self.master_schema_builder = None
        self._initialize_services()
    
    def _initialize_services(self):
        try:
            value_analyzer = ValueSemanticAnalyzer(llm_client=None)
            domain_detector = SemanticDomainDetector(value_analyzer=value_analyzer, llm_client=None)
            self.master_schema_builder = MasterSchemaBuilder(domain_detector=domain_detector)
            logger.info('Domain discovery services initialized')
        except Exception as e:
            logger.warning('Domain discovery services initialization failed', error=str(e))
            self.master_schema_builder = None
    
    def discover_domains_for_jobs(
        self,
        job_ids: List[int],
        batch_id: Optional[str] = None
    ) -> Dict[str, Any]:
        if not self.master_schema_builder:
            logger.warning('Master schema builder not available, skipping domain discovery')
            return {'success': False, 'error': 'Domain discovery service not initialized'}
        
        if not job_ids:
            logger.warning('No job IDs provided for domain discovery')
            return {'success': False, 'error': 'No job IDs provided'}
        
        session_gen = get_session()
        session = next(session_gen)
        
        try:
            jobs = []
            for job_id in job_ids:
                job = session.get(Job, job_id)
                if not job:
                    logger.warning('Job not found for domain discovery', job_id=job_id)
                    continue
                if job.status == JobStatus.FAILED:
                    logger.warning('Skipping failed job for domain discovery', job_id=job_id)
                    continue
                jobs.append(job)
            
            if not jobs:
                logger.warning('No valid jobs found for domain discovery')
                return {'success': False, 'error': 'No valid jobs found'}
            
            logger.info('Starting domain discovery for batch', batch_id=batch_id, job_count=len(jobs), job_ids=job_ids)
            
            if batch_id:
                batch = session.exec(select(Batch).where(Batch.batch_id == batch_id)).first()
                if batch:
                    batch.status = BatchStatus.DOMAIN_DISCOVERY_IN_PROGRESS
                    session.add(batch)
                    session.commit()
            
            master_schema = self.master_schema_builder.build_master_schema(jobs, self.ingestion_manager)
            
            if not master_schema or not master_schema.domains:
                logger.warning('No domains discovered', job_count=len(jobs))
                
                master_schema_data = {
                    'domains': {},
                    'column_mappings': {},
                    'created_at': datetime.utcnow().isoformat(),
                    'version': 1
                }
                
                for job in jobs:
                    if not job.job_metadata:
                        job.job_metadata = {}
                    job.job_metadata['master_schema'] = master_schema_data
                    from sqlalchemy.orm.attributes import flag_modified
                    flag_modified(job, 'job_metadata')
                    session.add(job)
                
                logger.info('Evaluating domain discovery with no domains', batch_id=batch_id)
                try:
                    from app.services.evaluation.domain_evaluator import DomainEvaluator
                    
                    job_data = {}
                    for job in jobs:
                        try:
                            ingestion_result = self.ingestion_manager.ingest_file(
                                settings.UPLOAD_DIR / job.filename
                            )
                            job_data[job.id] = {'df': ingestion_result['data']}
                        except Exception as e:
                            logger.warning('Failed to load data for domain evaluation', 
                                         job_id=job.id, error=str(e))
                    
                    domain_evaluator = DomainEvaluator()
                    domain_evaluation = domain_evaluator.evaluate_domain_discovery(
                        master_schema_data,
                        job_data
                    )
                    
                    for job in jobs:
                        if not job.job_metadata:
                            job.job_metadata = {}
                        job.job_metadata['domain_evaluation'] = domain_evaluation.model_dump()
                        flag_modified(job, 'job_metadata')
                        session.add(job)
                    
                    if batch_id:
                        batch = session.exec(select(Batch).where(Batch.batch_id == batch_id)).first()
                        if batch:
                            if not batch.batch_metadata:
                                batch.batch_metadata = {}
                            batch.batch_metadata['domain_evaluation'] = domain_evaluation.model_dump()
                            flag_modified(batch, 'batch_metadata')
                            session.add(batch)
                    
                    logger.info('Domain evaluation completed for empty domains', 
                               overall_score=domain_evaluation.overall_score,
                               grade=domain_evaluation.evaluation_grade)
                except Exception as e:
                    logger.warning('Domain evaluation failed, continuing without evaluation', error=str(e))
                
                if batch_id:
                    batch = session.exec(select(Batch).where(Batch.batch_id == batch_id)).first()
                    if batch:
                        batch.status = BatchStatus.DOMAIN_DISCOVERY_FAILED
                        session.add(batch)
                
                session.commit()
                return {'success': False, 'error': 'No domains discovered', 'evaluation_stored': True}
            
            column_mappings_serialized = {
                f"{k[0]}_{k[1]}": v for k, v in master_schema.column_mappings.items()
            }
            
            master_schema_data = {
                'domains': master_schema.domains,
                'column_mappings': column_mappings_serialized,
                'created_at': master_schema.created_at.isoformat(),
                'version': master_schema.version
            }
            
            for job in jobs:
                if not job.job_metadata:
                    job.job_metadata = {}
                job.job_metadata['master_schema'] = master_schema_data
                from sqlalchemy.orm.attributes import flag_modified
                flag_modified(job, 'job_metadata')
                session.add(job)
            
            if batch_id:
                batch = session.exec(select(Batch).where(Batch.batch_id == batch_id)).first()
                if batch:
                    batch.status = BatchStatus.DOMAIN_DISCOVERY_COMPLETED
                    batch.domain_discovery_completed = True
                    batch.batch_metadata['master_schema'] = master_schema_data
                    from sqlalchemy.orm.attributes import flag_modified
                    flag_modified(batch, 'batch_metadata')
                    session.add(batch)
            
            logger.info('Evaluating domain discovery', batch_id=batch_id)
            try:
                from app.services.evaluation.domain_evaluator import DomainEvaluator
                
                job_data = {}
                for job in jobs:
                    try:
                        ingestion_result = self.ingestion_manager.ingest_file(
                            settings.UPLOAD_DIR / job.filename
                        )
                        job_data[job.id] = {'df': ingestion_result['data']}
                    except Exception as e:
                        logger.warning('Failed to load data for domain evaluation', 
                                     job_id=job.id, error=str(e))
                
                domain_evaluator = DomainEvaluator()
                domain_evaluation = domain_evaluator.evaluate_domain_discovery(
                    master_schema_data,
                    job_data
                )
                
                for job in jobs:
                    if not job.job_metadata:
                        job.job_metadata = {}
                    job.job_metadata['domain_evaluation'] = domain_evaluation.model_dump()
                    from sqlalchemy.orm.attributes import flag_modified
                    flag_modified(job, 'job_metadata')
                    session.add(job)
                
                if batch_id:
                    batch = session.exec(select(Batch).where(Batch.batch_id == batch_id)).first()
                    if batch:
                        if not batch.batch_metadata:
                            batch.batch_metadata = {}
                        batch.batch_metadata['domain_evaluation'] = domain_evaluation.model_dump()
                        flag_modified(batch, 'batch_metadata')
                        session.add(batch)
                
                logger.info('Domain evaluation completed', 
                           overall_score=domain_evaluation.overall_score,
                           grade=domain_evaluation.evaluation_grade)
            except Exception as e:
                logger.warning('Domain evaluation failed, continuing without evaluation', error=str(e))
            
            session.commit()
            
            logger.info('Domain discovery completed successfully', 
                       batch_id=batch_id,
                       job_count=len(jobs),
                       domain_count=len(master_schema.domains),
                       mapping_count=len(master_schema.column_mappings))
            
            return {
                'success': True,
                'domain_count': len(master_schema.domains),
                'mapping_count': len(master_schema.column_mappings),
                'domains': list(master_schema.domains.keys())
            }
            
        except Exception as e:
            logger.error('Domain discovery failed', batch_id=batch_id, error=str(e), exc_info=True)
            if batch_id:
                try:
                    batch = session.exec(select(Batch).where(Batch.batch_id == batch_id)).first()
                    if batch:
                        batch.status = BatchStatus.DOMAIN_DISCOVERY_FAILED
                        session.add(batch)
                        session.commit()
                except Exception as batch_error:
                    logger.error('Failed to update batch status', error=str(batch_error))
            return {'success': False, 'error': str(e)}
        finally:
            try:
                session.close()
            except Exception:
                pass
    
    def get_domain_context_for_job(self, job_id: int) -> Optional[Dict[str, any]]:
        session_gen = get_session()
        session = next(session_gen)
        
        try:
            job = session.get(Job, job_id)
            if not job or not job.job_metadata:
                return None
            
            master_schema = job.job_metadata.get('master_schema')
            if not master_schema:
                return None
            
            column_mappings = master_schema.get('column_mappings', {})
            domain_mappings = {}
            
            for key, mapping in column_mappings.items():
                if '_' in key:
                    parts = key.rsplit('_', 1)
                    if len(parts) == 2:
                        try:
                            source_job_id = int(parts[0])
                            field_name = parts[1]
                            if source_job_id == job_id:
                                domain_mappings[field_name] = mapping
                        except (ValueError, IndexError):
                            continue
            
            return {
                'domains': master_schema.get('domains', {}),
                'column_mappings': domain_mappings,
                'version': master_schema.get('version', 1)
            }
        except Exception as e:
            logger.warning('Failed to get domain context for job', job_id=job_id, error=str(e))
            return None
        finally:
            try:
                session.close()
            except Exception:
                pass
    
    def create_or_get_batch(self, job_id: int, session) -> Optional[Batch]:
        try:
            existing_batch = session.exec(
                select(Batch).where(Batch.status.in_([
                    BatchStatus.PENDING,
                    BatchStatus.UPLOADING,
                    BatchStatus.READY
                ]))
            ).first()
            
            if existing_batch:
                if job_id not in existing_batch.job_ids:
                    existing_batch.job_ids.append(job_id)
                    session.add(existing_batch)
                    session.commit()
                return existing_batch
            
            batch_id = str(uuid4())
            new_batch = Batch(
                batch_id=batch_id,
                job_ids=[job_id],
                status=BatchStatus.UPLOADING
            )
            session.add(new_batch)
            session.commit()
            session.refresh(new_batch)
            return new_batch
        except Exception as e:
            logger.error('Failed to create or get batch', job_id=job_id, error=str(e))
            return None
    
    def check_and_trigger_domain_discovery(self, batch_id: str) -> bool:
        session_gen = get_session()
        session = next(session_gen)
        
        try:
            batch = session.exec(select(Batch).where(Batch.batch_id == batch_id)).first()
            if not batch:
                return False
            
            if batch.domain_discovery_completed:
                return True
            
            if batch.status != BatchStatus.READY:
                batch.status = BatchStatus.READY
                session.add(batch)
                session.commit()
            
            job_ids = batch.job_ids
            if not job_ids:
                return False
            
            result = self.discover_domains_for_jobs(job_ids, batch_id)
            return result.get('success', False)
        except Exception as e:
            logger.error('Failed to trigger domain discovery', batch_id=batch_id, error=str(e))
            return False
        finally:
            try:
                session.close()
            except Exception:
                pass

