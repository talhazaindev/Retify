from typing import Any, Dict, List, Optional
import pandas as pd
import numpy as np
from app.core.logging import get_logger
from app.models.job import Job
from app.models.relationship import Relationship

logger = get_logger(__name__)


class FieldTransformationExtractor:

    def __init__(self):
        pass

    def extract_transformations(
        self,
        job: Job,
        df: pd.DataFrame,
        relationships: List[Relationship]
    ) -> List[Dict[str, Any]]:
        logger.info('Extracting field transformations', job_id=job.id, filename=job.filename, columns=len(df.columns))
        
        schema = job.job_metadata.get('schema_detection', {})
        if not schema:
            logger.warning('Schema detection not found, inferring from DataFrame', job_id=job.id)
            return self._infer_transformations_from_dataframe(df, relationships)
        
        fields = schema.get('fields', [])
        if not fields:
            logger.warning('No fields in schema, inferring from DataFrame', job_id=job.id)
            return self._infer_transformations_from_dataframe(df, relationships)
        
        schema_fields_map = {f.get('source_field'): f for f in fields if f.get('source_field')}
        all_field_names = set(df.columns.tolist())
        schema_field_names = set(schema_fields_map.keys())
        
        missing_fields = all_field_names - schema_field_names
        for missing_field in missing_fields:
            inferred_type = self._infer_data_type(df[missing_field])
            schema_fields_map[missing_field] = {
                'source_field': missing_field,
                'data_type': inferred_type,
                'description': f"Field '{missing_field}' detected from data",
                'confidence': 0.7
            }
        
        transformations = []
        relationships_by_field = self._build_relationships_map(job.id, relationships)
        
        for source_field_name in sorted(all_field_names):
            try:
                field_data = schema_fields_map.get(source_field_name, {})
                if not field_data.get('source_field'):
                    field_data['source_field'] = source_field_name
                
                transformation = self._build_transformation_mapping(
                    field_data,
                    df,
                    source_field_name,
                    relationships_by_field.get(source_field_name, [])
                )
                transformations.append(transformation)
            except Exception as e:
                logger.warning('Failed to extract transformation for field', 
                             job_id=job.id, 
                             field=source_field_name, 
                             error=str(e))
                continue
        
        logger.info('Field transformations extracted', 
                   job_id=job.id, 
                   total_transformations=len(transformations),
                   mapped_fields=len([t for t in transformations if t.get('new_field') and t['new_field'] != t.get('old_field')]))
        
        return transformations

    def _build_transformation_mapping(
        self,
        field_data: Dict[str, Any],
        df: pd.DataFrame,
        source_field: str,
        field_relationships: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        canonical_field = field_data.get('canonical_field')
        old_field = field_data.get('source_field', source_field)
        new_field = canonical_field if canonical_field and canonical_field != old_field else old_field
        
        data_type_before = self._infer_data_type(df[source_field]) if source_field in df.columns else field_data.get('data_type', 'string')
        data_type_after = field_data.get('data_type', data_type_before)
        
        transformation_type = 'no_change'
        if canonical_field and canonical_field != old_field:
            transformation_type = 'canonical_mapping'
        elif old_field != new_field:
            transformation_type = 'field_rename'
        
        sample_values = []
        if source_field in df.columns:
            try:
                sample_values_raw = df[source_field].dropna().head(5).tolist()
                sample_values = [self._convert_to_native(v) for v in sample_values_raw]
            except Exception as e:
                logger.debug('Failed to extract sample values', field=source_field, error=str(e))
        
        confidence = field_data.get('confidence', 0.8)
        if not canonical_field:
            confidence = 0.7
        
        transformation = {
            'old_field': old_field,
            'new_field': new_field,
            'transformation_type': transformation_type,
            'data_type_before': data_type_before,
            'data_type_after': data_type_after,
            'confidence': float(confidence),
            'relationships': field_relationships,
            'sample_values': sample_values,
            'description': field_data.get('description', f"Field '{old_field}'")
        }
        
        if canonical_field:
            transformation['canonical_field'] = canonical_field
        
        return transformation

    def _infer_transformations_from_dataframe(
        self,
        df: pd.DataFrame,
        relationships: List[Relationship]
    ) -> List[Dict[str, Any]]:
        transformations = []
        
        for column in df.columns:
            data_type = self._infer_data_type(df[column])
            sample_values = []
            try:
                sample_values_raw = df[column].dropna().head(5).tolist()
                sample_values = [self._convert_to_native(v) for v in sample_values_raw]
            except Exception:
                pass
            
            transformation = {
                'old_field': column,
                'new_field': column,
                'transformation_type': 'no_change',
                'data_type_before': data_type,
                'data_type_after': data_type,
                'confidence': 0.7,
                'relationships': [],
                'sample_values': sample_values,
                'description': f"Field '{column}' inferred from data"
            }
            transformations.append(transformation)
        
        return transformations

    def _infer_data_type(self, series: pd.Series) -> str:
        if pd.api.types.is_integer_dtype(series):
            return 'integer'
        elif pd.api.types.is_float_dtype(series):
            return 'float'
        elif pd.api.types.is_bool_dtype(series):
            return 'boolean'
        elif pd.api.types.is_datetime64_any_dtype(series):
            return 'datetime'
        else:
            return 'string'

    def _build_relationships_map(
        self,
        job_id: int,
        relationships: List[Relationship]
    ) -> Dict[str, List[Dict[str, Any]]]:
        relationships_map = {}
        
        for rel in relationships:
            if rel.source_file_id == job_id:
                field_key = rel.source_field
                if field_key not in relationships_map:
                    relationships_map[field_key] = []
                
                relationships_map[field_key].append({
                    'target_file_id': rel.target_file_id,
                    'target_field': rel.target_field,
                    'relationship_type': rel.relationship_type.value,
                    'confidence': rel.confidence,
                    'match_strategy': rel.match_strategy.value,
                    'status': 'approved'
                })
        
        return relationships_map

    def _convert_to_native(self, obj: Any) -> Any:
        if obj is None:
            return None
        if pd.isna(obj):
            return None
        if isinstance(obj, (np.integer, np.int64, np.int32, np.int16, np.int8)):
            return int(obj)
        if isinstance(obj, (np.floating, np.float64, np.float32, np.float16)):
            return float(obj)
        if isinstance(obj, np.bool_):
            return bool(obj)
        if isinstance(obj, (np.str_, np.unicode_)):
            return str(obj)
        return obj

