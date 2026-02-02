from typing import Dict, List, Any
import pandas as pd
from app.core.logging import get_logger
from app.models.relationship import Relationship
from app.services.ingestion.manager import IngestionManager
from .contextual_imputation import ContextualImputer
from .taxonomy_corrector import TaxonomyCorrector
from .entity_deduplication import EntityDeduplicator

logger = get_logger(__name__)


class Phase2Coordinator:
    
    def __init__(self):
        self.ingestion_manager = IngestionManager()
        self.imputer = ContextualImputer()
        self.taxonomy_corrector = TaxonomyCorrector()
        self.deduplicator = EntityDeduplicator()
    
    def execute_phase2(
        self,
        job_ids: List[int],
        relationships: List[Relationship],
        selected_categories: List[str],
        job_data: Dict[int, Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        
        logger.info('=== PHASE 2: STATISTICAL & EMBEDDING-BASED FIXES STARTING ===',
                   job_count=len(job_ids),
                   relationship_count=len(relationships),
                   selected_categories=selected_categories)
        
        if not job_data:
            job_data = self._load_job_data(job_ids)
        
        processed_dfs = {job_id: data['dataframe'].copy() for job_id, data in job_data.items()}
        
        for job_id in processed_dfs:
            job_data[job_id]['dataframe'] = processed_dfs[job_id]
        
        phase2_stats = {
            'contextual_imputation': {},
            'taxonomy_correction': {},
            'entity_deduplication': {}
        }
        
        should_run_imputation = self._should_run_component('missing_values', selected_categories)
        should_run_taxonomy = self._should_run_component('taxonomy_issues', selected_categories)
        should_run_deduplication = self._should_run_component('duplicate_entities', selected_categories)
        
        if should_run_imputation:
            logger.info('Phase 2.1: Executing contextual statistical imputation')
            processed_dfs = self.imputer.impute_missing_values(relationships, job_data)
            phase2_stats['contextual_imputation'] = self.imputer.get_statistics()
            
            for job_id in processed_dfs:
                job_data[job_id]['dataframe'] = processed_dfs[job_id]
        else:
            logger.info('Phase 2.1: Skipping contextual imputation',
                       reason='category_not_selected')
        
        if should_run_taxonomy:
            logger.info('Phase 2.2: Executing embedding-based taxonomy correction')
            processed_dfs = self.taxonomy_corrector.correct_taxonomy_issues(job_data)
            phase2_stats['taxonomy_correction'] = self.taxonomy_corrector.get_statistics()
            
            for job_id in processed_dfs:
                job_data[job_id]['dataframe'] = processed_dfs[job_id]
        else:
            logger.info('Phase 2.2: Skipping taxonomy correction',
                       reason='category_not_selected')
        
        if should_run_deduplication and relationships:
            logger.info('Phase 2.3: Executing embedding-based entity deduplication')
            processed_dfs = self.deduplicator.deduplicate_entities(relationships, job_data)
            phase2_stats['entity_deduplication'] = self.deduplicator.get_statistics()
            
            logger.info('Evaluating entity resolution', job_ids=job_ids)
            try:
                from app.services.evaluation.entity_resolution_evaluator import EntityResolutionEvaluator
                
                entity_mappings = self.deduplicator.entity_mappings
                deduplication_stats = self.deduplicator.get_statistics()
                
                entity_evaluator = EntityResolutionEvaluator()
                entity_evaluation = entity_evaluator.evaluate_entity_resolution(
                    entity_mappings,
                    relationships,
                    job_data,
                    deduplication_stats
                )
                
                from app.database.connection import get_session
                from app.models.job import Job
                from sqlalchemy.orm.attributes import flag_modified
                
                session_gen = get_session()
                session = next(session_gen)
                
                try:
                    for job_id in job_ids:
                        job = session.get(Job, job_id)
                        if job:
                            if not job.job_metadata:
                                job.job_metadata = {}
                            else:
                                job.job_metadata = dict(job.job_metadata)
                            job.job_metadata['entity_evaluation'] = entity_evaluation.model_dump()
                            flag_modified(job, 'job_metadata')
                            session.add(job)
                    
                    session.commit()
                    logger.info('Entity resolution evaluation completed and stored',
                               overall_score=entity_evaluation.overall_score,
                               grade=entity_evaluation.evaluation_grade)
                except Exception as e:
                    logger.warning('Failed to store entity evaluation', error=str(e))
                    session.rollback()
                finally:
                    try:
                        session.close()
                    except Exception:
                        pass
                        
            except Exception as e:
                logger.warning('Entity resolution evaluation failed, continuing without evaluation', error=str(e))
        else:
            logger.info('Phase 2.3: Skipping entity deduplication',
                       reason='category_not_selected' if not should_run_deduplication else 'no_relationships')
        
        total_fixes = (
            len(self.imputer.fixes_applied) +
            len(self.taxonomy_corrector.fixes_applied) +
            len(self.deduplicator.fixes_applied)
        )
        
        logger.info('=== PHASE 2: STATISTICAL & EMBEDDING-BASED FIXES COMPLETED ===',
                   total_fixes_applied=total_fixes,
                   imputation_fixes=len(self.imputer.fixes_applied),
                   taxonomy_fixes=len(self.taxonomy_corrector.fixes_applied),
                   deduplication_fixes=len(self.deduplicator.fixes_applied))
        
        return {
            'processed_dataframes': processed_dfs,
            'job_data': job_data,
            'statistics': phase2_stats,
            'fixes_applied': {
                'contextual_imputation': self.imputer.fixes_applied,
                'taxonomy_correction': self.taxonomy_corrector.fixes_applied,
                'entity_deduplication': self.deduplicator.fixes_applied
            },
            'total_fixes': total_fixes
        }
    
    def _load_job_data(self, job_ids: List[int]) -> Dict[int, Dict[str, Any]]:
        
        from app.database.connection import get_session
        from app.models.job import Job
        from pathlib import Path
        
        logger.info('Loading job data for Phase 2 processing',
                   job_ids=job_ids)
        
        session_gen = get_session()
        session = next(session_gen)
        
        job_data = {}
        
        try:
            for job_id in job_ids:
                job = session.get(Job, job_id)
                
                if not job:
                    logger.warning('Job not found', job_id=job_id)
                    continue
                
                file_path = Path('data/uploads') / job.filename
                
                if not file_path.exists():
                    logger.warning('Job file not found',
                                 job_id=job_id,
                                 file_path=str(file_path))
                    continue
                
                ingestion_result = self.ingestion_manager.ingest_file(file_path)
                
                job_data[job_id] = {
                    'job': job,
                    'dataframe': ingestion_result['data'],
                    'metadata': {
                        **ingestion_result.get('metadata', {}),
                        **(job.job_metadata or {})
                    },
                    'filename': job.filename
                }
                
                logger.info('Job data loaded for Phase 2',
                           job_id=job_id,
                           rows=len(ingestion_result['data']),
                           columns=len(ingestion_result['data'].columns))
        
        finally:
            session.close()
        
        return job_data
    
    def _should_run_component(self, component_category: str, selected_categories: List[str]) -> bool:
        
        if not selected_categories:
            return True
        
        if 'all' in selected_categories:
            return True
        
        return component_category in selected_categories

