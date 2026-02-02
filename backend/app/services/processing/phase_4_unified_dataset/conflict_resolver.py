from typing import Dict, List, Any, Optional
import pandas as pd
import numpy as np
from app.core.logging import get_logger

logger = get_logger(__name__)


class ConflictResolver:
    
    def __init__(self):
        self.conflicts_resolved = []
        self.resolution_strategies = {
            'most_recent': self._resolve_by_most_recent,
            'most_complete': self._resolve_by_most_complete,
            'most_frequent': self._resolve_by_most_frequent,
            'highest_quality': self._resolve_by_highest_quality
        }
    
    def resolve_conflicts(
        self,
        unified_df: pd.DataFrame,
        unified_schema: Dict[str, Any]
    ) -> pd.DataFrame:
        
        logger.info('Phase 4.3: Resolving conflicts in unified dataset',
                   rows=len(unified_df),
                   columns=len(unified_df.columns))
        
        conflicting_columns = self._identify_conflicting_columns(unified_df)
        
        if not conflicting_columns:
            logger.info('No conflicting columns detected')
            return unified_df
        
        logger.info('Conflicting columns identified',
                   conflict_count=len(conflicting_columns),
                   sample_conflicts=list(conflicting_columns.keys())[:5])
        
        for base_col, conflict_cols in conflicting_columns.items():
            self._resolve_column_conflicts(
                unified_df,
                base_col,
                conflict_cols
            )
        
        logger.info('Conflict resolution completed',
                   conflicts_resolved=len(self.conflicts_resolved))
        
        return unified_df
    
    def _identify_conflicting_columns(
        self,
        df: pd.DataFrame
    ) -> Dict[str, List[str]]:
        
        conflicting_columns = {}
        
        processed_bases = set()
        
        for col in df.columns:
            if '_from_job' in col:
                base_name = col.split('_from_job')[0]
                
                if base_name in processed_bases:
                    continue
                
                if base_name in df.columns:
                    conflict_cols = [
                        c for c in df.columns
                        if c.startswith(base_name + '_from_job') and c != base_name
                    ]
                    
                    if conflict_cols:
                        conflicting_columns[base_name] = conflict_cols
                        processed_bases.add(base_name)
        
        return conflicting_columns
    
    def _resolve_column_conflicts(
        self,
        df: pd.DataFrame,
        base_col: str,
        conflict_cols: List[str]
    ) -> None:
        
        logger.info('Resolving conflicts for column',
                   base_column=base_col,
                   conflict_columns=len(conflict_cols))
        
        all_cols = [base_col] + conflict_cols
        
        for idx in df.index:
            values = []
            sources = []
            
            for col in all_cols:
                value = df.loc[idx, col]
                if not pd.isna(value):
                    values.append(value)
                    sources.append(col)
            
            if len(values) == 0:
                continue
            
            if len(values) == 1:
                if pd.isna(df.loc[idx, base_col]):
                    df.loc[idx, base_col] = values[0]
                    
                    self.conflicts_resolved.append({
                        'type': 'single_value_fill',
                        'column': base_col,
                        'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                        'value': str(values[0]),
                        'source': sources[0]
                    })
                continue
            
            unique_values = list(set([str(v) for v in values]))
            
            if len(unique_values) == 1:
                if pd.isna(df.loc[idx, base_col]):
                    df.loc[idx, base_col] = values[0]
                continue
            
            resolved_value = self._resolve_value_conflict(
                values, sources, df.loc[idx, base_col]
            )
            
            if resolved_value is not None:
                original_value = df.loc[idx, base_col]
                df.loc[idx, base_col] = resolved_value
                
                self.conflicts_resolved.append({
                    'type': 'multi_value_resolution',
                    'column': base_col,
                    'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                    'original_value': str(original_value) if not pd.isna(original_value) else 'NULL',
                    'conflicting_values': [str(v) for v in values],
                    'resolved_value': str(resolved_value),
                    'resolution_method': 'most_frequent'
                })
        
        for conflict_col in conflict_cols:
            df.drop(columns=[conflict_col], inplace=True)
        
        logger.info('Column conflicts resolved',
                   base_column=base_col,
                   conflicts_dropped=len(conflict_cols))
    
    def _resolve_value_conflict(
        self,
        values: List[Any],
        sources: List[str],
        current_value: Any
    ) -> Optional[Any]:
        
        if not pd.isna(current_value):
            return current_value
        
        value_counts = {}
        for value in values:
            value_str = str(value)
            value_counts[value_str] = value_counts.get(value_str, 0) + 1
        
        most_frequent_str = max(value_counts.items(), key=lambda x: x[1])[0]
        
        for value in values:
            if str(value) == most_frequent_str:
                return value
        
        return values[0]
    
    def _resolve_by_most_recent(
        self,
        values: List[Any],
        sources: List[str]
    ) -> Any:
        
        return values[-1]
    
    def _resolve_by_most_complete(
        self,
        values: List[Any],
        sources: List[str]
    ) -> Any:
        
        longest = max(values, key=lambda x: len(str(x)))
        return longest
    
    def _resolve_by_most_frequent(
        self,
        values: List[Any],
        sources: List[str]
    ) -> Any:
        
        value_counts = {}
        for value in values:
            value_str = str(value)
            value_counts[value_str] = value_counts.get(value_str, 0) + 1
        
        most_frequent_str = max(value_counts.items(), key=lambda x: x[1])[0]
        
        for value in values:
            if str(value) == most_frequent_str:
                return value
        
        return values[0]
    
    def _resolve_by_highest_quality(
        self,
        values: List[Any],
        sources: List[str]
    ) -> Any:
        
        quality_scores = []
        
        for value in values:
            score = 0
            value_str = str(value).strip()
            
            if len(value_str) > 0:
                score += 1
            
            if not any(char.isdigit() for char in value_str):
                score += 0.5
            
            if len(value_str) > 3:
                score += 0.3
            
            quality_scores.append(score)
        
        best_idx = quality_scores.index(max(quality_scores))
        return values[best_idx]
    
    def get_statistics(self) -> Dict[str, Any]:
        
        resolution_by_type = {}
        for conflict in self.conflicts_resolved:
            ctype = conflict['type']
            resolution_by_type[ctype] = resolution_by_type.get(ctype, 0) + 1
        
        columns_affected = len(set(c['column'] for c in self.conflicts_resolved))
        
        return {
            'total_conflicts_resolved': len(self.conflicts_resolved),
            'resolution_by_type': resolution_by_type,
            'columns_affected': columns_affected
        }

