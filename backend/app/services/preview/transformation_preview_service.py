from typing import Any, Dict, List, Optional
from pathlib import Path
import pandas as pd
from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.job import Job
from app.models.relationship import Relationship
from app.services.ingestion.manager import IngestionManager
from app.services.preview.field_transformation_extractor import FieldTransformationExtractor
from app.services.preview.json_schema_generator import JSONSchemaGenerator
from app.services.preview.relationship_enhancer import RelationshipEnhancer

settings = get_settings()
logger = get_logger(__name__)


class TransformationPreviewService:

    def __init__(self):
        self.ingestion_manager = IngestionManager()
        self.transformation_extractor = FieldTransformationExtractor()
        self.schema_generator = JSONSchemaGenerator()
        self.relationship_enhancer = RelationshipEnhancer()

    def generate_transformations_preview(
        self,
        jobs: List[Job],
        relationships: List[Relationship]
    ) -> Dict[str, Any]:
        logger.info('Generating transformations preview', jobs_count=len(jobs))
        
        if not jobs:
            raise ValueError('No jobs provided for preview generation')
        
        file_previews = []
        
        for job in jobs:
            try:
                file_preview = self._generate_file_preview(job, relationships)
                file_previews.append(file_preview)
            except Exception as e:
                logger.error('Failed to generate preview for job', 
                           job_id=job.id, 
                           filename=job.filename, 
                           error=str(e), 
                           exc_info=True)
                continue
        
        if not file_previews:
            raise ValueError('Failed to generate previews for any files')
        
        total_transformations = sum(f.get('total_transformations', 0) for f in file_previews)
        mapped_fields = sum(f.get('mapped_fields', 0) for f in file_previews)
        unmapped_fields = sum(f.get('unmapped_fields', 0) for f in file_previews)
        
        logger.info('Transformations preview generated', 
                   files_count=len(file_previews),
                   total_transformations=total_transformations,
                   mapped_fields=mapped_fields,
                   unmapped_fields=unmapped_fields)
        
        return {
            'files': file_previews,
            'total_files': len(file_previews),
            'total_transformations': total_transformations,
            'total_mapped_fields': mapped_fields,
            'total_unmapped_fields': unmapped_fields
        }

    def _generate_file_preview(
        self,
        job: Job,
        all_relationships: List[Relationship]
    ) -> Dict[str, Any]:
        logger.info('Generating file preview', job_id=job.id, filename=job.filename)
        
        if not job.job_metadata or not job.job_metadata.get('diagnosis_completed'):
            raise ValueError(f'Job {job.id} not diagnosed. Please run diagnosis first.')
        
        file_path = settings.UPLOAD_DIR / job.filename
        if not file_path.exists():
            logger.warning('File not found, using cached schema only', 
                         job_id=job.id, 
                         filename=job.filename)
            df = None
        else:
            try:
                ingestion_result = self.ingestion_manager.ingest_file(file_path)
                df = ingestion_result.get('data')
            except Exception as e:
                logger.warning('Failed to load file, using cached schema', 
                             job_id=job.id, 
                             error=str(e))
                df = None
        
        if df is None or df.empty:
            schema = job.job_metadata.get('schema_detection', {})
            if not schema:
                raise ValueError(f'No schema available for job {job.id}')
            df = pd.DataFrame()
            for field in schema.get('fields', []):
                df[field.get('source_field', '')] = []
        
        job_relationships = [rel for rel in all_relationships 
                           if rel.source_file_id == job.id or rel.target_file_id == job.id]
        
        transformations = self.transformation_extractor.extract_transformations(
            job, df, job_relationships
        )
        
        enhanced_transformations = self.relationship_enhancer.enhance_transformations(
            transformations, job_relationships, job.id
        )
        
        json_schema = self.schema_generator.generate_schema(job, enhanced_transformations)
        
        mapped_fields = len([t for t in enhanced_transformations 
                           if t.get('new_field') and t['new_field'] != t.get('old_field')])
        unmapped_fields = len(enhanced_transformations) - mapped_fields
        
        file_preview = {
            'filename': job.filename,
            'file_type': job.file_type or 'csv',
            'transformations': enhanced_transformations,
            'json_schema': json_schema,
            'total_transformations': len(enhanced_transformations),
            'mapped_fields': mapped_fields,
            'unmapped_fields': unmapped_fields
        }
        
        logger.info('File preview generated', 
                   job_id=job.id,
                   transformations_count=len(enhanced_transformations),
                   mapped_fields=mapped_fields)
        
        return file_preview

