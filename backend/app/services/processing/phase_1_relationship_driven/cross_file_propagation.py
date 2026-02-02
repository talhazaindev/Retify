from typing import Dict, List, Any, Tuple
import pandas as pd
from app.core.logging import get_logger
from app.models.relationship import Relationship, RelationshipType
from app.services.ingestion.manager import IngestionManager

logger = get_logger(__name__)


class CrossFilePropagator:
    
    def __init__(self):
        self.ingestion_manager = IngestionManager()
        self.fixes_applied = []
    
    def propagate_values(
        self, 
        relationships: List[Relationship],
        job_data: Dict[int, Dict[str, Any]]
    ) -> Dict[int, pd.DataFrame]:
        
        logger.info('Phase 1.1: Starting cross-file value propagation', 
                   relationship_count=len(relationships))
        
        processed_dfs = {}
        total_fills = 0
        
        for job_id, data in job_data.items():
            processed_dfs[job_id] = data['dataframe'].copy()
        
        fk_relationships = [r for r in relationships if r.relationship_type == RelationshipType.FOREIGN_KEY]
        
        logger.info('Foreign key relationships identified for propagation',
                   fk_count=len(fk_relationships))
        
        for rel in fk_relationships:
            fills = self._propagate_via_foreign_key(rel, processed_dfs)
            total_fills += fills
        
        eq_relationships = [r for r in relationships if r.relationship_type == RelationshipType.EQUIVALENCE]
        
        for rel in eq_relationships:
            fills = self._propagate_via_equivalence(rel, processed_dfs)
            total_fills += fills
        
        logger.info('Cross-file value propagation completed',
                   total_values_filled=total_fills,
                   fixes_applied=len(self.fixes_applied))
        
        return processed_dfs
    
    def _propagate_via_foreign_key(
        self,
        relationship: Relationship,
        dataframes: Dict[int, pd.DataFrame]
    ) -> int:
        
        child_id = relationship.source_file_id
        parent_id = relationship.target_file_id
        child_field = relationship.source_field
        parent_field = relationship.target_field
        
        if child_id not in dataframes or parent_id not in dataframes:
            logger.warning('Missing dataframe for FK propagation',
                          child_id=child_id, parent_id=parent_id)
            return 0
        
        child_df = dataframes[child_id]
        parent_df = dataframes[parent_id]
        
        if child_field not in child_df.columns or parent_field not in parent_df.columns:
            logger.warning('Missing columns for FK propagation',
                          child_field=child_field,
                          parent_field=parent_field)
            return 0
        
        missing_mask = child_df[child_field].isna()
        missing_count_before = missing_mask.sum()
        
        if missing_count_before == 0:
            return 0
        
        logger.info('FK propagation attempt',
                   child_field=child_field,
                   parent_field=parent_field,
                   missing_values=int(missing_count_before))
        
        join_keys = self._identify_join_keys(relationship, child_df, parent_df)
        
        if not join_keys:
            logger.warning('No join keys identified for FK propagation')
            return 0
        
        child_join_key, parent_join_key = join_keys
        
        filled_count = 0
        for idx in child_df[missing_mask].index:
            join_value = child_df.loc[idx, child_join_key]
            
            if pd.isna(join_value):
                continue
            
            parent_match = parent_df[parent_df[parent_join_key] == join_value]
            
            if len(parent_match) == 1:
                fill_value = parent_match.iloc[0][parent_field]
                
                if not pd.isna(fill_value):
                    child_df.loc[idx, child_field] = fill_value
                    filled_count += 1
                    
                    self.fixes_applied.append({
                        'type': 'cross_file_propagation',
                        'method': 'foreign_key_lookup',
                        'field': child_field,
                        'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                        'source_file_id': parent_id,
                        'source_field': parent_field,
                        'relationship_confidence': float(relationship.confidence)
                    })
        
        logger.info('FK propagation completed',
                   child_field=child_field,
                   values_filled=filled_count,
                   fill_rate=f"{filled_count/missing_count_before*100:.1f}%" if missing_count_before > 0 else "0%")
        
        return filled_count
    
    def _propagate_via_equivalence(
        self,
        relationship: Relationship,
        dataframes: Dict[int, pd.DataFrame]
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
        
        source_missing = source_df[source_field].isna().sum()
        target_missing = target_df[target_field].isna().sum()
        
        if source_missing == 0 and target_missing == 0:
            return 0
        
        filled_count = 0
        
        if source_missing > 0 and target_missing == 0:
            filled_count += self._fill_from_equivalence(
                source_df, source_field, source_id,
                target_df, target_field, target_id,
                relationship
            )
        
        if target_missing > 0 and source_missing == 0:
            filled_count += self._fill_from_equivalence(
                target_df, target_field, target_id,
                source_df, source_field, source_id,
                relationship
            )
        
        return filled_count
    
    def _fill_from_equivalence(
        self,
        target_df: pd.DataFrame,
        target_field: str,
        target_id: int,
        source_df: pd.DataFrame,
        source_field: str,
        source_id: int,
        relationship: Relationship
    ) -> int:
        
        if relationship.confidence < 0.8:
            logger.info('Skipping low confidence equivalence for value propagation',
                       confidence=float(relationship.confidence),
                       threshold=0.8)
            return 0
        
        missing_mask = target_df[target_field].isna()
        missing_count = missing_mask.sum()
        
        if missing_count == 0:
            return 0
        
        source_value_counts = source_df[source_field].value_counts()
        
        if len(source_value_counts) == 0:
            return 0
        
        most_common_value = source_value_counts.index[0]
        most_common_ratio = source_value_counts.iloc[0] / len(source_df)
        
        if most_common_ratio > 0.8:
            fill_count = missing_mask.sum()
            target_df.loc[missing_mask, target_field] = most_common_value
            
            logger.info('Filled via equivalence with dominant value',
                       field=target_field,
                       value=str(most_common_value),
                       count=int(fill_count),
                       dominance_ratio=f"{most_common_ratio*100:.1f}%")
            
            for idx in target_df[missing_mask].index:
                self.fixes_applied.append({
                    'type': 'cross_file_propagation',
                    'method': 'equivalence_dominant_value',
                    'field': target_field,
                    'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                    'source_file_id': source_id,
                    'source_field': source_field,
                    'filled_value': str(most_common_value),
                    'relationship_confidence': float(relationship.confidence)
                })
            
            return fill_count
        
        return 0
    
    def _identify_join_keys(
        self,
        relationship: Relationship,
        child_df: pd.DataFrame,
        parent_df: pd.DataFrame
    ) -> Tuple[str, str] | None:
        
        evidence = relationship.evidence or {}
        
        if 'join_keys' in evidence:
            child_key = evidence['join_keys'].get('child')
            parent_key = evidence['join_keys'].get('parent')
            if child_key and parent_key:
                if child_key in child_df.columns and parent_key in parent_df.columns:
                    return (child_key, parent_key)
        
        potential_keys = []
        for col in child_df.columns:
            if col.lower().endswith('_id') or col.lower() == 'id':
                if col in parent_df.columns:
                    potential_keys.append((col, col))
        
        if potential_keys:
            return potential_keys[0]
        
        for child_col in child_df.columns:
            for parent_col in parent_df.columns:
                if child_col.lower() == parent_col.lower():
                    if child_df[child_col].dtype == parent_df[parent_col].dtype:
                        return (child_col, parent_col)
        
        return None
    
    def get_statistics(self) -> Dict[str, Any]:
        
        fk_fills = [f for f in self.fixes_applied if f['method'] == 'foreign_key_lookup']
        eq_fills = [f for f in self.fixes_applied if f['method'] == 'equivalence_dominant_value']
        
        return {
            'total_values_filled': len(self.fixes_applied),
            'fk_propagation_fills': len(fk_fills),
            'equivalence_fills': len(eq_fills),
            'fields_affected': len(set(f['field'] for f in self.fixes_applied)),
            'fixes_by_field': self._group_fixes_by_field()
        }
    
    def _group_fixes_by_field(self) -> Dict[str, int]:
        
        field_counts = {}
        for fix in self.fixes_applied:
            field = fix['field']
            field_counts[field] = field_counts.get(field, 0) + 1
        return field_counts

