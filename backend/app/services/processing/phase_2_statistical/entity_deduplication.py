from typing import Dict, List, Any, Set, Tuple
import pandas as pd
import numpy as np
from app.core.logging import get_logger
from app.services.llm.embeddings import EmbeddingService
from app.models.relationship import Relationship, RelationshipType

logger = get_logger(__name__)


class EntityDeduplicator:
    
    def __init__(self):
        self.embedding_service = None
        self.fixes_applied = []
        self.entity_mappings = {}
    
    def deduplicate_entities(
        self,
        relationships: List[Relationship],
        job_data: Dict[int, Dict[str, Any]]
    ) -> Dict[int, pd.DataFrame]:
        
        logger.info('Phase 2.3: Starting embedding-based entity deduplication',
                   relationship_count=len(relationships))
        
        self._initialize_embedding_service()
        
        processed_dfs = {}
        for job_id, data in job_data.items():
            processed_dfs[job_id] = data['dataframe'].copy()
        
        equivalence_rels = [
            r for r in relationships
            if r.relationship_type == RelationshipType.EQUIVALENCE
        ]
        
        logger.info('Equivalence relationships identified for deduplication',
                   equivalence_count=len(equivalence_rels))
        
        total_deduplication = 0
        
        for rel in equivalence_rels:
            if rel.confidence >= 0.8:
                deduplication_count = self._deduplicate_via_relationship(
                    rel, processed_dfs, job_data
                )
                total_deduplication += deduplication_count
        
        for job_id in processed_dfs:
            internal_dedup = self._deduplicate_within_file(
                processed_dfs[job_id], job_id, job_data.get(job_id, {})
            )
            total_deduplication += internal_dedup
        
        logger.info('Entity deduplication completed',
                   total_entities_merged=total_deduplication,
                   fixes_applied=len(self.fixes_applied))
        
        return processed_dfs
    
    def _initialize_embedding_service(self):
        
        if self.embedding_service is None:
            try:
                self.embedding_service = EmbeddingService()
                self.embedding_service.preload_model()
                logger.info('Embedding service initialized for entity deduplication',
                           model='sentence-transformers/all-MiniLM-L6-v2')
            except Exception as e:
                logger.error('Failed to initialize embedding service',
                            error=str(e),
                            error_type=type(e).__name__)
                raise
    
    def _deduplicate_via_relationship(
        self,
        relationship: Relationship,
        dataframes: Dict[int, pd.DataFrame],
        job_data: Dict[int, Dict[str, Any]]
    ) -> int:
        
        source_id = relationship.source_file_id
        target_id = relationship.target_file_id
        source_field = relationship.source_field
        target_field = relationship.target_field
        
        if source_id not in dataframes or target_id not in dataframes:
            return 0
        
        source_df = dataframes[source_id]
        target_df = dataframes[target_id]
        
        if source_field not in source_df.columns or target_field not in target_df.columns:
            return 0
        
        source_values = source_df[source_field].dropna().unique().tolist()
        target_values = target_df[target_field].dropna().unique().tolist()
        
        all_values = list(set(source_values + target_values))
        
        if len(all_values) < 2:
            return 0
        
        logger.info('Deduplication attempt via equivalence relationship',
                   source_field=source_field,
                   target_field=target_field,
                   unique_values=len(all_values))
        
        try:
            embeddings = self.embedding_service.generate_embeddings([str(v) for v in all_values])
            
            clusters = self._cluster_similar_values(all_values, embeddings, threshold=0.88)
            
            logger.info('Entity clusters identified',
                       source_field=source_field,
                       target_field=target_field,
                       cluster_count=len(clusters),
                       original_unique=len(all_values))
            
            merge_count = 0
            
            for cluster_values in clusters:
                if len(cluster_values) > 1:
                    canonical_value = self._select_canonical_value(cluster_values)
                    
                    for value in cluster_values:
                        if value != canonical_value:
                            merge_count += self._merge_entity_value(
                                source_df, source_field, source_id,
                                value, canonical_value
                            )
                            merge_count += self._merge_entity_value(
                                target_df, target_field, target_id,
                                value, canonical_value
                            )
            
            return merge_count
        
        except Exception as e:
            logger.warning('Entity deduplication failed for relationship',
                          source_field=source_field,
                          target_field=target_field,
                          error=str(e))
            return 0
    
    def _deduplicate_within_file(
        self,
        df: pd.DataFrame,
        job_id: int,
        job_metadata: Dict[str, Any]
    ) -> int:
        
        entity_fields = self._identify_entity_fields(df, job_metadata)
        
        if not entity_fields:
            return 0
        
        logger.info('Entity fields identified for internal deduplication',
                   job_id=job_id,
                   entity_fields=entity_fields)
        
        total_merged = 0
        
        for field in entity_fields:
            unique_values = df[field].dropna().unique().tolist()
            
            if len(unique_values) < 2:
                continue
            
            try:
                embeddings = self.embedding_service.generate_embeddings([str(v) for v in unique_values])
                
                clusters = self._cluster_similar_values(unique_values, embeddings, threshold=0.90)
                
                for cluster_values in clusters:
                    if len(cluster_values) > 1:
                        canonical_value = self._select_canonical_value(cluster_values)
                        
                        for value in cluster_values:
                            if value != canonical_value:
                                merged = self._merge_entity_value(
                                    df, field, job_id,
                                    value, canonical_value
                                )
                                total_merged += merged
            
            except Exception as e:
                logger.warning('Internal deduplication failed for field',
                              job_id=job_id,
                              field=field,
                              error=str(e))
                continue
        
        return total_merged
    
    def _cluster_similar_values(
        self,
        values: List[Any],
        embeddings: List[List[float]],
        threshold: float
    ) -> List[List[Any]]:
        
        n = len(values)
        embeddings_array = np.array(embeddings)
        
        similarity_matrix = np.zeros((n, n))
        for i in range(n):
            for j in range(i+1, n):
                sim = self._cosine_similarity(embeddings_array[i], embeddings_array[j])
                similarity_matrix[i][j] = sim
                similarity_matrix[j][i] = sim
        
        clusters = []
        assigned = set()
        
        for i in range(n):
            if i in assigned:
                continue
            
            cluster = [values[i]]
            assigned.add(i)
            
            for j in range(i+1, n):
                if j not in assigned and similarity_matrix[i][j] >= threshold:
                    cluster.append(values[j])
                    assigned.add(j)
            
            clusters.append(cluster)
        
        return clusters
    
    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        
        dot_product = np.dot(vec1, vec2)
        norm1 = np.linalg.norm(vec1)
        norm2 = np.linalg.norm(vec2)
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        similarity = dot_product / (norm1 * norm2)
        
        return (similarity + 1) / 2
    
    def _select_canonical_value(self, cluster_values: List[Any]) -> Any:
        
        value_strings = [str(v) for v in cluster_values]
        
        longest_value = max(cluster_values, key=lambda x: len(str(x)))
        
        has_special_chars = [
            bool(any(c.isdigit() or c.isspace() or c in '-_.' for c in str(v)))
            for v in cluster_values
        ]
        
        if any(has_special_chars):
            for i, v in enumerate(cluster_values):
                if not has_special_chars[i]:
                    return v
        
        return longest_value
    
    def _merge_entity_value(
        self,
        df: pd.DataFrame,
        field: str,
        job_id: int,
        old_value: Any,
        new_value: Any
    ) -> int:
        
        mask = df[field] == old_value
        affected_rows = mask.sum()
        
        if affected_rows == 0:
            return 0
        
        df.loc[mask, field] = new_value
        
        for idx in df[mask].index:
            self.fixes_applied.append({
                'type': 'entity_deduplication',
                'method': 'embedding_clustering',
                'field': field,
                'file_id': job_id,
                'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                'original_value': str(old_value),
                'canonical_value': str(new_value)
            })
        
        if old_value not in self.entity_mappings:
            self.entity_mappings[old_value] = new_value
        
        logger.info('Entity values merged',
                   field=field,
                   original_value=str(old_value),
                   canonical_value=str(new_value),
                   affected_rows=int(affected_rows))
        
        return int(affected_rows)
    
    def _identify_entity_fields(
        self,
        df: pd.DataFrame,
        job_metadata: Dict[str, Any]
    ) -> List[str]:
        
        entity_fields = []
        
        schema_detection = job_metadata.get('schema_detection', {})
        fields = schema_detection.get('fields', [])
        
        for field in fields:
            field_name = field.get('source_field')
            canonical = field.get('canonical_field', '')
            
            if any(keyword in canonical.lower() for keyword in ['name', 'customer', 'supplier', 'product', 'company']):
                if field_name in df.columns:
                    entity_fields.append(field_name)
        
        for col in df.columns:
            if col in entity_fields:
                continue
            
            if any(keyword in col.lower() for keyword in ['name', 'customer', 'supplier', 'product', 'company']):
                if not pd.api.types.is_numeric_dtype(df[col]):
                    unique_ratio = len(df[col].dropna().unique()) / len(df)
                    if 0.1 < unique_ratio < 0.8:
                        entity_fields.append(col)
        
        return entity_fields
    
    def get_statistics(self) -> Dict[str, Any]:
        
        merges_by_field = {}
        for fix in self.fixes_applied:
            field = fix['field']
            merges_by_field[field] = merges_by_field.get(field, 0) + 1
        
        unique_mappings = len(self.entity_mappings)
        
        return {
            'total_entities_merged': len(self.fixes_applied),
            'merges_by_field': merges_by_field,
            'fields_deduplicated': len(set(f['field'] for f in self.fixes_applied)),
            'unique_entity_mappings': unique_mappings,
            'files_affected': len(set(f['file_id'] for f in self.fixes_applied)),
            'embedding_model': 'sentence-transformers/all-MiniLM-L6-v2'
        }

