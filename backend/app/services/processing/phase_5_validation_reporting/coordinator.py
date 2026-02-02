from typing import Dict, List, Any
import pandas as pd
from app.core.logging import get_logger
from app.services.ingestion.manager import IngestionManager
from .quality_validator import QualityValidator
from .metrics_calculator import MetricsCalculator
from .report_generator import ReportGenerator
from .results_visualizer import ResultsVisualizer

logger = get_logger(__name__)


class Phase5Coordinator:
    
    def __init__(self):
        self.ingestion_manager = IngestionManager()
        self.quality_validator = QualityValidator()
        self.metrics_calculator = MetricsCalculator()
        self.report_generator = ReportGenerator()
        self.results_visualizer = ResultsVisualizer()
    
    def execute_phase5(
        self,
        job_ids: List[int],
        unified_df: pd.DataFrame,
        unified_schema: Dict[str, Any] = None,
        processing_summary: Dict[str, Any] = None,
        original_data: Dict[int, pd.DataFrame] = None
    ) -> Dict[str, Any]:
        
        logger.info('=== PHASE 5: VALIDATION & REPORTING STARTING ===',
                   job_count=len(job_ids),
                   unified_rows=len(unified_df))
        
        if not original_data:
            original_data = self._load_original_data(job_ids)
        
        logger.info('Phase 5.1: Quality Validation')
        validation_results = self.quality_validator.validate_dataset(
            unified_df,
            schema=unified_schema
        )
        
        logger.info('Phase 5.2: Metrics Calculation')
        metrics_results = self.metrics_calculator.calculate_metrics(
            original_data,
            unified_df,
            processing_summary or {}
        )
        
        logger.info('Phase 5.3: Report Generation')
        report_results = self.report_generator.generate_reports(
            job_ids,
            validation_results,
            metrics_results,
            processing_summary or {}
        )
        
        logger.info('Phase 5.4: Visualization Preparation')
        visualization_data = self.results_visualizer.prepare_visualization_data(
            validation_results,
            metrics_results,
            processing_summary or {}
        )
        
        logger.info('Phase 5.5: Composite Evaluation')
        from .evaluation_coordinator import EvaluationCoordinator
        evaluation_coordinator = EvaluationCoordinator()
        composite_evaluation = evaluation_coordinator.calculate_composite_evaluation(job_ids)
        
        phase5_stats = {
            'quality_validator': self.quality_validator.get_statistics(),
            'metrics_calculator': self.metrics_calculator.get_statistics(),
            'report_generator': self.report_generator.get_statistics(),
            'results_visualizer': self.results_visualizer.get_statistics(),
            'composite_evaluation': composite_evaluation
        }
        
        summary = {
            'overall_quality_score': validation_results['overall_score'],
            'quality_grade': validation_results['quality_grade'],
            'validation_passed': validation_results['validation_passed'],
            'quality_improvement': metrics_results['improvements']['quality_improvement_percentage'],
            'total_fixes_applied': metrics_results['improvements']['total_fixes_applied'],
            'reports_generated': len(report_results['generated_reports']),
            'charts_prepared': len(visualization_data),
            'composite_evaluation_score': composite_evaluation.get('overall_evaluation_score', 0.0),
            'composite_evaluation_grade': composite_evaluation.get('evaluation_grade', 'N/A')
        }
        
        logger.info('=== PHASE 5: VALIDATION & REPORTING COMPLETED ===',
                   quality_score=validation_results['overall_score'],
                   quality_grade=validation_results['quality_grade'],
                   quality_improvement=f"{metrics_results['improvements']['quality_improvement_percentage']:.1f}%")
        
        return {
            'validation_results': validation_results,
            'metrics_results': metrics_results,
            'report_results': report_results,
            'visualization_data': visualization_data,
            'composite_evaluation': composite_evaluation,
            'statistics': phase5_stats,
            'summary': summary
        }
    
    def _load_original_data(
        self,
        job_ids: List[int]
    ) -> Dict[int, pd.DataFrame]:
        
        from app.database.connection import get_session
        from app.models.job import Job
        from pathlib import Path
        
        logger.info('Loading original data for metrics calculation',
                   job_ids=job_ids)
        
        session_gen = get_session()
        session = next(session_gen)
        
        original_data = {}
        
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
                
                original_data[job_id] = ingestion_result['data']
                
                logger.info('Original data loaded',
                           job_id=job_id,
                           rows=len(ingestion_result['data']),
                           columns=len(ingestion_result['data'].columns))
        
        finally:
            session.close()
        
        return original_data

