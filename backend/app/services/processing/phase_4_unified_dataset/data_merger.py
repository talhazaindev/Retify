from typing import Dict, List, Any, Set, Tuple, Optional
import pandas as pd
import numpy as np
from app.core.logging import get_logger
from app.models.relationship import Relationship, RelationshipType

logger = get_logger(__name__)


class DataMerger:
    
    def __init__(self):
        self.merge_operations = []
        self.unified_dataframe = None
    
    def merge_datasets(
        self,
        job_data: Dict[int, Dict[str, Any]],
        relationships: List[Relationship],
        unified_schema: Dict[str, Any],
        field_mappings: Dict[str, str]
    ) -> pd.DataFrame:
        
        logger.info('Phase 4.2: Merging datasets into unified dataframe',
                   dataset_count=len(job_data),
                   unified_fields=len(unified_schema))
        
        primary_job_id = self._select_primary_dataset(job_data, relationships)
        
        logger.info('Primary dataset selected',
                   primary_job_id=primary_job_id,
                   primary_rows=len(job_data[primary_job_id]['dataframe']))
        
        self.unified_dataframe = self._initialize_unified_dataframe(
            job_data[primary_job_id]['dataframe'],
            primary_job_id,
            unified_schema,
            field_mappings
        )
        
        remaining_jobs = [jid for jid in job_data.keys() if jid != primary_job_id]
        
        for job_id in remaining_jobs:
            self._merge_dataset_into_unified(
                job_data[job_id],
                job_id,
                relationships,
                unified_schema,
                field_mappings
            )
        
        logger.info('Dataset merging completed',
                   total_rows=len(self.unified_dataframe),
                   total_columns=len(self.unified_dataframe.columns),
                   merge_operations=len(self.merge_operations))
        
        return self.unified_dataframe
    
    def _select_primary_dataset(
        self,
        job_data: Dict[int, Dict[str, Any]],
        relationships: List[Relationship]
    ) -> int:
        
        scores = {}
        
        for job_id in job_data.keys():
            df = job_data[job_id]['dataframe']
            
            row_count = len(df)
            
            col_count = len(df.columns)
            
            completeness = 1 - (df.isna().sum().sum() / (len(df) * len(df.columns)))
            
            rel_count = len([
                r for r in relationships
                if r.source_file_id == job_id or r.target_file_id == job_id
            ])
            
            score = (row_count * 0.3) + (col_count * 0.2) + (completeness * 100 * 0.3) + (rel_count * 0.2)
            
            scores[job_id] = score
            
            logger.info('Dataset scoring',
                       job_id=job_id,
                       rows=row_count,
                       columns=col_count,
                       completeness=f"{completeness*100:.1f}%",
                       relationships=rel_count,
                       score=f"{score:.2f}")
        
        primary_job_id = max(scores.items(), key=lambda x: x[1])[0]
        
        return primary_job_id
    
    def _initialize_unified_dataframe(
        self,
        primary_df: pd.DataFrame,
        primary_job_id: int,
        unified_schema: Dict[str, Any],
        field_mappings: Dict[str, str]
    ) -> pd.DataFrame:
        
        logger.info('Initializing unified dataframe from primary dataset',
                   primary_job_id=primary_job_id,
                   rows=len(primary_df))
        
        unified_df = pd.DataFrame()
        
        for col in primary_df.columns:
            mapping_key = f"{primary_job_id}:{col}"
            
            if mapping_key in field_mappings:
                unified_col_name = field_mappings[mapping_key]
                unified_df[unified_col_name] = primary_df[col].copy()
            else:
                unified_col_name = f"{col}_from_job{primary_job_id}"
                unified_df[unified_col_name] = primary_df[col].copy()
        
        unified_df['_source_job_id'] = primary_job_id
        unified_df['_row_origin'] = 'primary'
        
        logger.info('Unified dataframe initialized',
                   columns=len(unified_df.columns),
                   rows=len(unified_df))
        
        return unified_df
    
    def _merge_dataset_into_unified(
        self,
        job_data: Dict[str, Any],
        job_id: int,
        relationships: List[Relationship],
        unified_schema: Dict[str, Any],
        field_mappings: Dict[str, str]
    ) -> None:
        
        df = job_data['dataframe']
        
        logger.info('Merging dataset into unified dataframe',
                   job_id=job_id,
                   rows=len(df),
                   columns=len(df.columns))
        
        join_relationships = self._find_join_relationships(job_id, relationships)
        
        if join_relationships:
            self._merge_via_relationships(df, job_id, join_relationships, unified_schema, field_mappings)
        else:
            self._append_as_new_rows(df, job_id, unified_schema, field_mappings)
    
    def _find_join_relationships(
        self,
        job_id: int,
        relationships: List[Relationship]
    ) -> List[Relationship]:
        
        join_rels = [
            r for r in relationships
            if (r.source_file_id == job_id or r.target_file_id == job_id) and
            r.relationship_type in [RelationshipType.FOREIGN_KEY, RelationshipType.EQUIVALENCE]
        ]
        
        return join_rels
    
    def _merge_via_relationships(
        self,
        df: pd.DataFrame,
        job_id: int,
        join_relationships: List[Relationship],
        unified_schema: Dict[str, Any],
        field_mappings: Dict[str, str]
    ) -> None:
        
        logger.info('Merging via relationships',
                   job_id=job_id,
                   relationship_count=len(join_relationships))
        
        df_renamed = self._rename_columns_for_merge(df, job_id, field_mappings, unified_schema)
        
        best_join_rel = self._select_best_join_relationship(join_relationships, df_renamed)
        
        if not best_join_rel:
            logger.warning('No suitable join relationship found, appending as new rows',
                          job_id=job_id)
            self._append_as_new_rows(df, job_id, unified_schema, field_mappings)
            return
        
        join_keys = self._determine_join_keys(best_join_rel, job_id, df_renamed)
        
        if not join_keys:
            logger.warning('Could not determine join keys, appending as new rows',
                          job_id=job_id)
            self._append_as_new_rows(df, job_id, unified_schema, field_mappings)
            return
        
        left_key, right_key = join_keys
        
        logger.info('Performing merge',
                   job_id=job_id,
                   join_type='outer',
                   left_key=left_key,
                   right_key=right_key)
        
        df_renamed['_source_job_id'] = job_id
        df_renamed['_row_origin'] = 'merged'
        
        try:
            merged_df = pd.merge(
                self.unified_dataframe,
                df_renamed,
                left_on=left_key,
                right_on=right_key,
                how='outer',
                suffixes=('', f'_from_job{job_id}')
            )
            
            self.unified_dataframe = merged_df
            
            self.merge_operations.append({
                'type': 'relationship_merge',
                'job_id': job_id,
                'join_keys': {'left': left_key, 'right': right_key},
                'rows_before': len(self.unified_dataframe),
                'rows_after': len(merged_df),
                'relationship': str(best_join_rel.relationship_type)
            })
            
            logger.info('Merge completed',
                       job_id=job_id,
                       rows_before=len(self.unified_dataframe),
                       rows_after=len(merged_df))
        
        except Exception as e:
            logger.error('Merge failed, appending as new rows',
                        job_id=job_id,
                        error=str(e))
            self._append_as_new_rows(df, job_id, unified_schema, field_mappings)
    
    def _rename_columns_for_merge(
        self,
        df: pd.DataFrame,
        job_id: int,
        field_mappings: Dict[str, str],
        unified_schema: Dict[str, Any]
    ) -> pd.DataFrame:
        
        df_renamed = pd.DataFrame()
        
        for col in df.columns:
            mapping_key = f"{job_id}:{col}"
            
            if mapping_key in field_mappings:
                unified_col_name = field_mappings[mapping_key]
                df_renamed[unified_col_name] = df[col].copy()
            else:
                unified_col_name = f"{col}_from_job{job_id}"
                df_renamed[unified_col_name] = df[col].copy()
        
        return df_renamed
    
    def _select_best_join_relationship(
        self,
        join_relationships: List[Relationship],
        df_renamed: pd.DataFrame
    ) -> Optional[Relationship]:
        
        fk_relationships = [
            r for r in join_relationships
            if r.relationship_type == RelationshipType.FOREIGN_KEY
        ]
        
        if fk_relationships:
            return max(fk_relationships, key=lambda r: r.confidence)
        
        eq_relationships = [
            r for r in join_relationships
            if r.relationship_type == RelationshipType.EQUIVALENCE
        ]
        
        if eq_relationships:
            return max(eq_relationships, key=lambda r: r.confidence)
        
        return None
    
    def _determine_join_keys(
        self,
        relationship: Relationship,
        job_id: int,
        df_renamed: pd.DataFrame
    ) -> Optional[Tuple[str, str]]:
        
        if relationship.source_file_id == job_id:
            right_field = relationship.source_field
            left_field = relationship.target_field
        else:
            right_field = relationship.target_field
            left_field = relationship.source_field
        
        if left_field in self.unified_dataframe.columns and right_field in df_renamed.columns:
            return (left_field, right_field)
        
        return None
    
    def _append_as_new_rows(
        self,
        df: pd.DataFrame,
        job_id: int,
        unified_schema: Dict[str, Any],
        field_mappings: Dict[str, str]
    ) -> None:
        
        logger.info('Appending dataset as new rows',
                   job_id=job_id,
                   rows=len(df))
        
        df_renamed = self._rename_columns_for_merge(df, job_id, field_mappings, unified_schema)
        
        df_renamed['_source_job_id'] = job_id
        df_renamed['_row_origin'] = 'appended'
        
        for col in self.unified_dataframe.columns:
            if col not in df_renamed.columns:
                df_renamed[col] = np.nan
        
        for col in df_renamed.columns:
            if col not in self.unified_dataframe.columns:
                self.unified_dataframe[col] = np.nan
        
        self.unified_dataframe = pd.concat(
            [self.unified_dataframe, df_renamed],
            ignore_index=True
        )
        
        self.merge_operations.append({
            'type': 'append',
            'job_id': job_id,
            'rows_added': len(df)
        })
        
        logger.info('Dataset appended',
                   job_id=job_id,
                   total_rows=len(self.unified_dataframe))
    
    def get_statistics(self) -> Dict[str, Any]:
        
        if self.unified_dataframe is None:
            return {}
        
        merge_types = {}
        for op in self.merge_operations:
            op_type = op['type']
            merge_types[op_type] = merge_types.get(op_type, 0) + 1
        
        return {
            'total_rows': len(self.unified_dataframe),
            'total_columns': len(self.unified_dataframe.columns),
            'merge_operations': len(self.merge_operations),
            'merge_types': merge_types,
            'null_percentage': f"{self.unified_dataframe.isna().sum().sum() / (len(self.unified_dataframe) * len(self.unified_dataframe.columns)) * 100:.1f}%"
        }

