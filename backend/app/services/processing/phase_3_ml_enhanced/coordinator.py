from typing import Dict, List, Any
import pandas as pd
from app.core.logging import get_logger
from app.models.relationship import Relationship
from app.services.ingestion.manager import IngestionManager
from .anomaly_detector import AnomalyDetector
from .pattern_learner import PatternLearner
from .transformation_engine import TransformationEngine

logger = get_logger(__name__)


class Phase3Coordinator:
    
    def __init__(self):
        self.ingestion_manager = IngestionManager()
        self.anomaly_detector = AnomalyDetector()
        self.pattern_learner = PatternLearner()
        self.transformation_engine = TransformationEngine()
    
    def execute_phase3(
        self,
        job_ids: List[int],
        relationships: List[Relationship],
        selected_categories: List[str],
        job_data: Dict[int, Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        
        logger.info('=== PHASE 3: ML-ENHANCED CLEANING STARTING ===',
                   job_count=len(job_ids),
                   relationship_count=len(relationships),
                   selected_categories=selected_categories)
        
        if not job_data:
            job_data = self._load_job_data(job_ids)
        
        processed_dfs = {job_id: data['dataframe'].copy() for job_id, data in job_data.items()}
        
        for job_id in processed_dfs:
            job_data[job_id]['dataframe'] = processed_dfs[job_id]
        
        phase3_stats = {
            'anomaly_detection': {},
            'pattern_learning': {},
            'intelligent_transformation': {}
        }
        
        should_run_anomaly = self._should_run_component('anomaly_detection', selected_categories)
        should_run_pattern = self._should_run_component('pattern_issues', selected_categories)
        should_run_transformation = self._should_run_component('transformation_issues', selected_categories)
        
        if should_run_anomaly:
            logger.info('Phase 3.1: Executing ML-based anomaly detection')
            processed_dfs = self.anomaly_detector.detect_and_fix_anomalies(job_data, relationships)
            phase3_stats['anomaly_detection'] = self.anomaly_detector.get_statistics()
            
            for job_id in processed_dfs:
                job_data[job_id]['dataframe'] = processed_dfs[job_id]
        else:
            logger.info('Phase 3.1: Skipping anomaly detection',
                       reason='category_not_selected')
        
        if should_run_pattern:
            logger.info('Phase 3.2: Executing pattern learning and application')
            processed_dfs = self.pattern_learner.learn_and_apply_patterns(job_data)
            phase3_stats['pattern_learning'] = self.pattern_learner.get_statistics()
            
            for job_id in processed_dfs:
                job_data[job_id]['dataframe'] = processed_dfs[job_id]
        else:
            logger.info('Phase 3.2: Skipping pattern learning',
                       reason='category_not_selected')
        
        if should_run_transformation:
            logger.info('Phase 3.3: Executing intelligent transformation engine')
            processed_dfs = self.transformation_engine.apply_intelligent_transformations(
                job_data, relationships
            )
            phase3_stats['intelligent_transformation'] = self.transformation_engine.get_statistics()
        else:
            logger.info('Phase 3.3: Skipping intelligent transformations',
                       reason='category_not_selected')
        
        total_fixes = (
            len(self.anomaly_detector.fixes_applied) +
            len(self.pattern_learner.fixes_applied) +
            len(self.transformation_engine.fixes_applied)
        )
        
        logger.info('=== PHASE 3: ML-ENHANCED CLEANING COMPLETED ===',
                   total_fixes_applied=total_fixes,
                   anomaly_fixes=len(self.anomaly_detector.fixes_applied),
                   pattern_applications=len(self.pattern_learner.fixes_applied),
                   transformations=len(self.transformation_engine.fixes_applied))
        
        return {
            'processed_dataframes': processed_dfs,
            'job_data': job_data,
            'statistics': phase3_stats,
            'fixes_applied': {
                'anomaly_detection': self.anomaly_detector.fixes_applied,
                'pattern_learning': self.pattern_learner.fixes_applied,
                'intelligent_transformation': self.transformation_engine.fixes_applied
            },
            'total_fixes': total_fixes
        }
    
    def _load_job_data(self, job_ids: List[int]) -> Dict[int, Dict[str, Any]]:
        
        from app.database.connection import get_session
        from app.models.job import Job
        from pathlib import Path
        
        logger.info('Loading job data for Phase 3 processing',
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
                
                logger.info('Job data loaded for Phase 3',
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

