from typing import Any, Dict, List
from app.core.logging import get_logger
from app.models.relationship import Relationship

logger = get_logger(__name__)


class RelationshipEnhancer:

    def __init__(self):
        pass

    def enhance_transformations(
        self,
        transformations: List[Dict[str, Any]],
        relationships: List[Relationship],
        job_id: int
    ) -> List[Dict[str, Any]]:
        logger.info('Enhancing transformations with relationships', 
                   transformations_count=len(transformations),
                   relationships_count=len(relationships),
                   job_id=job_id)
        
        relationships_by_field = self._build_relationships_map(job_id, relationships)
        
        enhanced = []
        for transformation in transformations:
            try:
                old_field = transformation.get('old_field')
                field_relationships = relationships_by_field.get(old_field, [])
                
                if field_relationships:
                    transformation['relationships'] = field_relationships
                    transformation['has_relationships'] = True
                else:
                    transformation['has_relationships'] = False
                
                enhanced.append(transformation)
            except Exception as e:
                logger.warning('Failed to enhance transformation', 
                             field=transformation.get('old_field'),
                             error=str(e))
                enhanced.append(transformation)
        
        enhanced_count = len([t for t in enhanced if t.get('has_relationships')])
        logger.info('Transformations enhanced', 
                   total=len(enhanced),
                   enhanced_count=enhanced_count)
        
        return enhanced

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

