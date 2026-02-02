from typing import Dict, List, Any
import pandas as pd
from app.core.logging import get_logger
from app.models.relationship import Relationship
from app.services.ingestion.manager import IngestionManager
from .cross_file_propagation import CrossFilePropagator
from .format_harmonization import FormatHarmonizer
from .constraint_validation import ConstraintValidator

logger = get_logger(__name__)


class Phase1Coordinator:
    
    def __init__(self):
        self.ingestion_manager = IngestionManager()
        self.propagator = CrossFilePropagator()
        self.harmonizer = FormatHarmonizer()
        self.validator = ConstraintValidator()
    
    def execute_phase1(
        self,
        job_ids: List[int],
        relationships: List[Relationship],
        selected_categories: List[str]
    ) -> Dict[str, Any]:
        
        logger.info('=== PHASE 1: RELATIONSHIP-DRIVEN FIXES STARTING ===',
                   job_count=len(job_ids),
                   relationship_count=len(relationships),
                   selected_categories=selected_categories)
        
        job_data = self._load_job_data(job_ids)
        
        processed_dfs = {job_id: data['dataframe'].copy() for job_id, data in job_data.items()}
        
        phase1_stats = {
            'cross_file_propagation': {},
            'format_harmonization': {},
            'constraint_validation': {}
        }
        
        should_run_propagation = self._should_run_component('missing_values', selected_categories)
        should_run_harmonization = self._should_run_component('format_issues', selected_categories)
        should_run_validation = self._should_run_component('constraint_issues', selected_categories)
        
        if should_run_propagation and relationships:
            logger.info('Phase 1.1: Executing cross-file value propagation')
            processed_dfs = self.propagator.propagate_values(relationships, job_data)
            phase1_stats['cross_file_propagation'] = self.propagator.get_statistics()
            
            for job_id in processed_dfs:
                job_data[job_id]['dataframe'] = processed_dfs[job_id]
        else:
            logger.info('Phase 1.1: Skipping cross-file propagation',
                       reason='category_not_selected' if not should_run_propagation else 'no_relationships')
        
        if should_run_harmonization and relationships:
            logger.info('Phase 1.2: Executing format harmonization')
            processed_dfs = self.harmonizer.harmonize_formats(relationships, job_data)
            phase1_stats['format_harmonization'] = self.harmonizer.get_statistics()
            
            for job_id in processed_dfs:
                job_data[job_id]['dataframe'] = processed_dfs[job_id]
        else:
            logger.info('Phase 1.2: Skipping format harmonization',
                       reason='category_not_selected' if not should_run_harmonization else 'no_relationships')
        
        if should_run_validation and relationships:
            logger.info('Phase 1.3: Executing constraint validation')
            processed_dfs = self.validator.validate_and_fix_constraints(relationships, job_data)
            phase1_stats['constraint_validation'] = self.validator.get_statistics()
        else:
            logger.info('Phase 1.3: Skipping constraint validation',
                       reason='category_not_selected' if not should_run_validation else 'no_relationships')
        
        total_fixes = (
            len(self.propagator.fixes_applied) +
            len(self.harmonizer.fixes_applied) +
            len(self.validator.fixes_applied)
        )
        
        logger.info('=== PHASE 1: RELATIONSHIP-DRIVEN FIXES COMPLETED ===',
                   total_fixes_applied=total_fixes,
                   propagation_fixes=len(self.propagator.fixes_applied),
                   harmonization_fixes=len(self.harmonizer.fixes_applied),
                   validation_fixes=len(self.validator.fixes_applied))
        
        return {
            'processed_dataframes': processed_dfs,
            'job_data': job_data,
            'statistics': phase1_stats,
            'fixes_applied': {
                'cross_file_propagation': self.propagator.fixes_applied,
                'format_harmonization': self.harmonizer.fixes_applied,
                'constraint_validation': self.validator.fixes_applied
            },
            'total_fixes': total_fixes
        }
    
    def _load_job_data(self, job_ids: List[int]) -> Dict[int, Dict[str, Any]]:
        
        from app.database.connection import get_session
        from app.models.job import Job
        from pathlib import Path
        
        logger.info('Loading job data for processing',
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
                
                logger.info('Job data loaded',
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

