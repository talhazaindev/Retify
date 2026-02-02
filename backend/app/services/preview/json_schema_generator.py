from typing import Any, Dict, List
from app.core.logging import get_logger
from app.models.job import Job

logger = get_logger(__name__)


class JSONSchemaGenerator:

    def __init__(self):
        self.json_schema_version = 'http://json-schema.org/draft-07/schema#'

    def generate_schema(
        self,
        job: Job,
        transformations: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        logger.info('Generating JSON schema', job_id=job.id, filename=job.filename, transformations_count=len(transformations))
        
        schema = {
            '$schema': self.json_schema_version,
            'filename': job.filename,
            'file_type': job.file_type or 'csv',
            'type': 'object',
            'properties': {},
            'required': []
        }
        
        for transformation in transformations:
            try:
                old_field = transformation.get('old_field')
                new_field = transformation.get('new_field')
                data_type = transformation.get('data_type_after', 'string')
                
                field_schema = self._create_field_schema(transformation)
                schema['properties'][old_field] = field_schema
                
            except Exception as e:
                logger.warning('Failed to generate schema for field', 
                             job_id=job.id,
                             field=transformation.get('old_field'),
                             error=str(e))
                continue
        
        logger.info('JSON schema generated', 
                   job_id=job.id, 
                   properties_count=len(schema['properties']))
        
        return schema

    def _create_field_schema(self, transformation: Dict[str, Any]) -> Dict[str, Any]:
        data_type = transformation.get('data_type_after', 'string')
        json_type = self._map_data_type_to_json_type(data_type)
        
        field_schema = {
            'type': json_type,
            'description': transformation.get('description', f"Field '{transformation.get('old_field')}'")
        }
        
        if data_type == 'datetime':
            field_schema['format'] = 'date-time'
        
        old_field = transformation.get('old_field')
        new_field = transformation.get('new_field')
        
        if new_field and new_field != old_field:
            field_schema['canonical_field'] = new_field
            field_schema['transformation'] = f"{old_field} -> {new_field}"
        
        canonical_field = transformation.get('canonical_field')
        if canonical_field and canonical_field != old_field:
            field_schema['canonical_field'] = canonical_field
            if 'transformation' not in field_schema:
                field_schema['transformation'] = f"{old_field} -> {canonical_field}"
        
        relationships = transformation.get('relationships', [])
        if relationships:
            field_schema['relationships'] = relationships
        
        field_schema['data_type'] = data_type
        field_schema['confidence'] = transformation.get('confidence', 0.8)
        
        sample_values = transformation.get('sample_values', [])
        if sample_values:
            field_schema['examples'] = sample_values[:3]
        
        return field_schema

    def _map_data_type_to_json_type(self, data_type: str) -> str:
        type_mapping = {
            'integer': 'integer',
            'float': 'number',
            'boolean': 'boolean',
            'datetime': 'string',
            'date': 'string',
            'string': 'string'
        }
        return type_mapping.get(data_type.lower(), 'string')

