from typing import Dict, List, Any
import pandas as pd
from app.core.logging import get_logger
from app.models.relationship import Relationship
from app.services.ingestion.manager import IngestionManager
from .schema_merger import SchemaMerger
from .data_merger import DataMerger
from .conflict_resolver import ConflictResolver
from .dataset_exporter import DatasetExporter

logger = get_logger(__name__)


class Phase4Coordinator:
    
    def __init__(self):
        self.ingestion_manager = IngestionManager()
        self.schema_merger = SchemaMerger()
        self.data_merger = DataMerger()
        self.conflict_resolver = ConflictResolver()
        self.dataset_exporter = DatasetExporter()
    
    def execute_phase4(
        self,
        job_ids: List[int],
        relationships: List[Relationship],
        export_formats: List[str] = None,
        job_data: Dict[int, Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        
        logger.info('=== PHASE 4: UNIFIED DATASET CREATION STARTING ===',
                   job_count=len(job_ids),
                   relationship_count=len(relationships),
                   export_formats=export_formats or ['csv', 'excel'])
        
        if not job_data:
            job_data = self._load_job_data(job_ids)
        
        logger.info('Phase 4.1: Creating unified schema')
        schema_result = self.schema_merger.create_unified_schema(job_data, relationships)
        
        unified_schema = schema_result['schema']
        field_mappings = schema_result['field_mappings']
        
        logger.info('Phase 4.2: Merging datasets')
        unified_df = self.data_merger.merge_datasets(
            job_data,
            relationships,
            unified_schema,
            field_mappings
        )
        
        logger.info('Phase 4.3: Resolving conflicts')
        unified_df = self.conflict_resolver.resolve_conflicts(
            unified_df,
            unified_schema
        )
        
        logger.info('Phase 4.4: Exporting unified dataset')
        export_result = self.dataset_exporter.export_unified_dataset(
            unified_df,
            job_ids,
            export_formats or ['csv', 'excel']
        )
        
        phase4_stats = {
            'schema_merger': self.schema_merger.get_statistics(),
            'data_merger': self.data_merger.get_statistics(),
            'conflict_resolver': self.conflict_resolver.get_statistics(),
            'dataset_exporter': self.dataset_exporter.get_statistics()
        }
        
        logger.info('=== PHASE 4: UNIFIED DATASET CREATION COMPLETED ===',
                   unified_rows=len(unified_df),
                   unified_columns=len(unified_df.columns),
                   files_exported=len(self.dataset_exporter.exported_files))
        
        return {
            'unified_dataframe': unified_df,
            'unified_schema': unified_schema,
            'export_results': export_result,
            'statistics': phase4_stats,
            'summary': {
                'total_rows': len(unified_df),
                'total_columns': len(unified_df.columns),
                'common_fields': len(schema_result['common_fields']),
                'unique_fields': len(schema_result['unique_fields']),
                'conflicts_resolved': len(self.conflict_resolver.conflicts_resolved),
                'files_exported': len(self.dataset_exporter.exported_files)
            }
        }
    
    def _load_job_data(self, job_ids: List[int]) -> Dict[int, Dict[str, Any]]:
        
        from app.database.connection import get_session
        from app.models.job import Job
        from pathlib import Path
        
        logger.info('Loading job data for Phase 4 processing',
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
                
                logger.info('Job data loaded for Phase 4',
                           job_id=job_id,
                           rows=len(ingestion_result['data']),
                           columns=len(ingestion_result['data'].columns))
        
        finally:
            session.close()
        
        return job_data

