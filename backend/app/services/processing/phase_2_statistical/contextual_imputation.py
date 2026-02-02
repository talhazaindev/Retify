from typing import Dict, List, Any, Optional
import pandas as pd
import numpy as np
from app.core.logging import get_logger
from app.models.relationship import Relationship, RelationshipType

logger = get_logger(__name__)


class ContextualImputer:
    
    def __init__(self):
        self.fixes_applied = []
        self.imputation_methods = {
            'numeric': ['median', 'mean', 'mode', 'grouped_median', 'grouped_mean'],
            'categorical': ['mode', 'grouped_mode', 'forward_fill', 'backward_fill'],
            'datetime': ['forward_fill', 'backward_fill', 'median']
        }
    
    def impute_missing_values(
        self,
        relationships: List[Relationship],
        job_data: Dict[int, Dict[str, Any]]
    ) -> Dict[int, pd.DataFrame]:
        
        logger.info('Phase 2.1: Starting contextual statistical imputation',
                   relationship_count=len(relationships))
        
        processed_dfs = {}
        for job_id, data in job_data.items():
            processed_dfs[job_id] = data['dataframe'].copy()
        
        total_imputations = 0
        
        for job_id, df in processed_dfs.items():
            job_metadata = job_data[job_id].get('metadata', {})
            related_rels = self._get_related_relationships(job_id, relationships)
            
            imputations = self._impute_dataframe(df, job_id, related_rels, processed_dfs, job_metadata)
            total_imputations += imputations
        
        logger.info('Contextual imputation completed',
                   total_imputations=total_imputations,
                   fixes_applied=len(self.fixes_applied))
        
        return processed_dfs
    
    def _impute_dataframe(
        self,
        df: pd.DataFrame,
        job_id: int,
        relationships: List[Relationship],
        all_dataframes: Dict[int, pd.DataFrame],
        job_metadata: Dict[str, Any]
    ) -> int:
        
        total_imputations = 0
        
        for column in df.columns:
            missing_count = df[column].isna().sum()
            
            if missing_count == 0:
                continue
            
            logger.info('Missing values detected in column',
                       job_id=job_id,
                       column=column,
                       missing_count=int(missing_count),
                       missing_percentage=f"{missing_count/len(df)*100:.1f}%")
            
            column_type = self._infer_column_type(df[column])
            
            fk_relationship = self._find_fk_relationship(column, job_id, relationships)
            
            if fk_relationship:
                imputations = self._impute_via_relationship(
                    df, column, job_id, fk_relationship, all_dataframes
                )
                total_imputations += imputations
                
                if df[column].isna().sum() == 0:
                    continue
            
            if column_type == 'numeric':
                imputations = self._impute_numeric_contextual(df, column, job_id, relationships)
            elif column_type == 'categorical':
                imputations = self._impute_categorical_contextual(df, column, job_id, relationships)
            elif column_type == 'datetime':
                imputations = self._impute_datetime_contextual(df, column, job_id)
            else:
                imputations = self._impute_text_contextual(df, column, job_id)
            
            total_imputations += imputations
        
        return total_imputations
    
    def _impute_via_relationship(
        self,
        df: pd.DataFrame,
        column: str,
        job_id: int,
        relationship: Relationship,
        all_dataframes: Dict[int, pd.DataFrame]
    ) -> int:
        
        parent_id = relationship.target_file_id
        parent_field = relationship.target_field
        
        if parent_id not in all_dataframes:
            return 0
        
        parent_df = all_dataframes[parent_id]
        
        if parent_field not in parent_df.columns:
            return 0
        
        join_key = self._identify_join_key(relationship, df, parent_df)
        
        if not join_key:
            return 0
        
        missing_mask = df[column].isna()
        imputed_count = 0
        
        for idx in df[missing_mask].index:
            join_value = df.loc[idx, join_key[0]]
            
            if pd.isna(join_value):
                continue
            
            parent_rows = parent_df[parent_df[join_key[1]] == join_value]
            
            if len(parent_rows) > 0:
                if parent_field in parent_rows.columns:
                    grouped_values = parent_rows[parent_field].dropna()
                    
                    if len(grouped_values) > 0:
                        if pd.api.types.is_numeric_dtype(grouped_values):
                            fill_value = grouped_values.median()
                        else:
                            fill_value = grouped_values.mode()[0] if len(grouped_values.mode()) > 0 else grouped_values.iloc[0]
                        
                        df.loc[idx, column] = fill_value
                        imputed_count += 1
                        
                        self.fixes_applied.append({
                            'type': 'contextual_imputation',
                            'method': 'relationship_based',
                            'field': column,
                            'file_id': job_id,
                            'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                            'imputed_value': str(fill_value),
                            'context': f'from_{relationship.target_field}',
                            'relationship_confidence': float(relationship.confidence)
                        })
        
        if imputed_count > 0:
            logger.info('Relationship-based imputation applied',
                       field=column,
                       imputed_count=imputed_count,
                       parent_field=parent_field)
        
        return imputed_count
    
    def _impute_numeric_contextual(
        self,
        df: pd.DataFrame,
        column: str,
        job_id: int,
        relationships: List[Relationship]
    ) -> int:
        
        missing_mask = df[column].isna()
        missing_count = missing_mask.sum()
        
        if missing_count == 0:
            return 0
        
        context_column = self._find_context_column(df, column, relationships)
        
        if context_column and context_column in df.columns:
            grouped_median = df.groupby(context_column)[column].transform('median')
            
            df.loc[missing_mask, column] = grouped_median[missing_mask]
            
            imputed_count = missing_mask.sum() - df[column].isna().sum()
            
            for idx in df[missing_mask].index:
                if not pd.isna(df.loc[idx, column]):
                    self.fixes_applied.append({
                        'type': 'contextual_imputation',
                        'method': 'grouped_median',
                        'field': column,
                        'file_id': job_id,
                        'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                        'imputed_value': str(df.loc[idx, column]),
                        'context': context_column
                    })
            
            if imputed_count > 0:
                logger.info('Grouped median imputation applied',
                           field=column,
                           context_column=context_column,
                           imputed_count=int(imputed_count))
            
            if df[column].isna().sum() == 0:
                return int(imputed_count)
        
        overall_median = df[column].median()
        remaining_missing = df[column].isna()
        df.loc[remaining_missing, column] = overall_median
        
        imputed_count = remaining_missing.sum()
        
        for idx in df[remaining_missing].index:
            self.fixes_applied.append({
                'type': 'contextual_imputation',
                'method': 'overall_median',
                'field': column,
                'file_id': job_id,
                'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                'imputed_value': str(overall_median),
                'context': 'global'
            })
        
        logger.info('Overall median imputation applied',
                   field=column,
                   imputed_count=int(imputed_count),
                   imputed_value=float(overall_median))
        
        return int(imputed_count)
    
    def _impute_categorical_contextual(
        self,
        df: pd.DataFrame,
        column: str,
        job_id: int,
        relationships: List[Relationship]
    ) -> int:
        
        missing_mask = df[column].isna()
        missing_count = missing_mask.sum()
        
        if missing_count == 0:
            return 0
        
        context_column = self._find_context_column(df, column, relationships)
        
        if context_column and context_column in df.columns:
            grouped_mode = df.groupby(context_column)[column].apply(
                lambda x: x.mode()[0] if len(x.mode()) > 0 else None
            )
            
            for idx in df[missing_mask].index:
                context_value = df.loc[idx, context_column]
                if not pd.isna(context_value) and context_value in grouped_mode.index:
                    fill_value = grouped_mode[context_value]
                    if not pd.isna(fill_value):
                        df.loc[idx, column] = fill_value
                        
                        self.fixes_applied.append({
                            'type': 'contextual_imputation',
                            'method': 'grouped_mode',
                            'field': column,
                            'file_id': job_id,
                            'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                            'imputed_value': str(fill_value),
                            'context': context_column
                        })
            
            imputed_count = missing_count - df[column].isna().sum()
            
            if imputed_count > 0:
                logger.info('Grouped mode imputation applied',
                           field=column,
                           context_column=context_column,
                           imputed_count=int(imputed_count))
            
            if df[column].isna().sum() == 0:
                return int(imputed_count)
        
        mode_values = df[column].mode()
        if len(mode_values) > 0:
            overall_mode = mode_values[0]
            remaining_missing = df[column].isna()
            df.loc[remaining_missing, column] = overall_mode
            
            imputed_count = remaining_missing.sum()
            
            for idx in df[remaining_missing].index:
                self.fixes_applied.append({
                    'type': 'contextual_imputation',
                    'method': 'overall_mode',
                    'field': column,
                    'file_id': job_id,
                    'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                    'imputed_value': str(overall_mode),
                    'context': 'global'
                })
            
            logger.info('Overall mode imputation applied',
                       field=column,
                       imputed_count=int(imputed_count),
                       imputed_value=str(overall_mode))
            
            return int(imputed_count)
        
        return 0
    
    def _impute_datetime_contextual(
        self,
        df: pd.DataFrame,
        column: str,
        job_id: int
    ) -> int:
        
        missing_mask = df[column].isna()
        missing_count = missing_mask.sum()
        
        if missing_count == 0:
            return 0
        
        df[column] = df[column].fillna(method='ffill')
        
        imputed_count = missing_count - df[column].isna().sum()
        
        if df[column].isna().sum() > 0:
            df[column] = df[column].fillna(method='bfill')
            imputed_count = missing_count - df[column].isna().sum()
        
        for idx in df[missing_mask].index:
            if not pd.isna(df.loc[idx, column]):
                self.fixes_applied.append({
                    'type': 'contextual_imputation',
                    'method': 'forward_fill',
                    'field': column,
                    'file_id': job_id,
                    'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                    'imputed_value': str(df.loc[idx, column]),
                    'context': 'temporal'
                })
        
        logger.info('Forward/backward fill imputation applied',
                   field=column,
                   imputed_count=int(imputed_count))
        
        return int(imputed_count)
    
    def _impute_text_contextual(
        self,
        df: pd.DataFrame,
        column: str,
        job_id: int
    ) -> int:
        
        missing_mask = df[column].isna()
        missing_count = missing_mask.sum()
        
        if missing_count == 0:
            return 0
        
        mode_values = df[column].mode()
        if len(mode_values) > 0:
            fill_value = mode_values[0]
            df.loc[missing_mask, column] = fill_value
            
            for idx in df[missing_mask].index:
                self.fixes_applied.append({
                    'type': 'contextual_imputation',
                    'method': 'mode',
                    'field': column,
                    'file_id': job_id,
                    'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                    'imputed_value': str(fill_value),
                    'context': 'global'
                })
            
            logger.info('Mode imputation applied for text field',
                       field=column,
                       imputed_count=int(missing_count),
                       imputed_value=str(fill_value))
            
            return int(missing_count)
        
        return 0
    
    def _infer_column_type(self, series: pd.Series) -> str:
        
        non_null = series.dropna()
        
        if len(non_null) == 0:
            return 'text'
        
        if pd.api.types.is_numeric_dtype(series):
            return 'numeric'
        
        if pd.api.types.is_datetime64_any_dtype(series):
            return 'datetime'
        
        unique_ratio = len(non_null.unique()) / len(non_null)
        
        if unique_ratio < 0.05:
            return 'categorical'
        
        if unique_ratio < 0.5:
            return 'categorical'
        
        return 'text'
    
    def _find_context_column(
        self,
        df: pd.DataFrame,
        target_column: str,
        relationships: List[Relationship]
    ) -> Optional[str]:
        
        for rel in relationships:
            if rel.source_field == target_column and rel.relationship_type == RelationshipType.FOREIGN_KEY:
                join_field = rel.source_field.replace('_id', '') + '_category'
                if join_field in df.columns:
                    return join_field
        
        for col in df.columns:
            if col == target_column:
                continue
            
            if 'category' in col.lower() or 'type' in col.lower() or 'status' in col.lower():
                unique_ratio = len(df[col].unique()) / len(df)
                if unique_ratio < 0.2:
                    return col
        
        return None
    
    def _get_related_relationships(
        self,
        job_id: int,
        relationships: List[Relationship]
    ) -> List[Relationship]:
        
        return [
            r for r in relationships
            if r.source_file_id == job_id or r.target_file_id == job_id
        ]
    
    def _find_fk_relationship(
        self,
        column: str,
        job_id: int,
        relationships: List[Relationship]
    ) -> Optional[Relationship]:
        
        for rel in relationships:
            if (rel.source_file_id == job_id and 
                rel.source_field == column and 
                rel.relationship_type == RelationshipType.FOREIGN_KEY):
                return rel
        
        return None
    
    def _identify_join_key(
        self,
        relationship: Relationship,
        child_df: pd.DataFrame,
        parent_df: pd.DataFrame
    ) -> Optional[tuple]:
        
        evidence = relationship.evidence or {}
        
        if 'join_keys' in evidence:
            child_key = evidence['join_keys'].get('child')
            parent_key = evidence['join_keys'].get('parent')
            if child_key and parent_key:
                if child_key in child_df.columns and parent_key in parent_df.columns:
                    return (child_key, parent_key)
        
        for col in child_df.columns:
            if col.lower().endswith('_id') or col.lower() == 'id':
                if col in parent_df.columns:
                    return (col, col)
        
        return None
    
    def get_statistics(self) -> Dict[str, Any]:
        
        by_method = {}
        for fix in self.fixes_applied:
            method = fix.get('method', 'unknown')
            by_method[method] = by_method.get(method, 0) + 1
        
        by_field = {}
        for fix in self.fixes_applied:
            field = fix['field']
            by_field[field] = by_field.get(field, 0) + 1
        
        return {
            'total_imputations': len(self.fixes_applied),
            'by_method': by_method,
            'by_field': by_field,
            'fields_imputed': len(set(f['field'] for f in self.fixes_applied)),
            'files_affected': len(set(f['file_id'] for f in self.fixes_applied))
        }

