from typing import Dict, List, Any, Callable
import pandas as pd
import numpy as np
import re
from datetime import datetime
from app.core.logging import get_logger
from app.models.relationship import Relationship, RelationshipType

logger = get_logger(__name__)


class TransformationEngine:
    
    def __init__(self):
        self.fixes_applied = []
        self.transformation_rules = {}
    
    def _safe_isna(self, value) -> bool:
        
        if isinstance(value, pd.Series):
            if len(value) == 0:
                return True
            return pd.isna(value.iloc[0])
        return pd.isna(value)
    
    def _safe_get_value(self, value):
        
        if isinstance(value, pd.Series):
            if len(value) == 0:
                return None
            return value.iloc[0]
        return value
    
    def apply_intelligent_transformations(
        self,
        job_data: Dict[int, Dict[str, Any]],
        relationships: List[Relationship]
    ) -> Dict[int, pd.DataFrame]:
        
        logger.info('Phase 3.3: Starting intelligent transformation engine')
        
        processed_dfs = {}
        for job_id, data in job_data.items():
            processed_dfs[job_id] = data['dataframe'].copy()
        
        total_transformations = 0
        
        for job_id, df in processed_dfs.items():
            job_metadata = job_data[job_id].get('metadata', {})
            
            type_transformations = self._apply_type_corrections(df, job_id, job_metadata)
            total_transformations += type_transformations
            
            semantic_transformations = self._apply_semantic_transformations(df, job_id, job_metadata)
            total_transformations += semantic_transformations
            
            relationship_transformations = self._apply_relationship_transformations(
                df, job_id, relationships, processed_dfs
            )
            total_transformations += relationship_transformations
        
        logger.info('Intelligent transformation engine completed',
                   total_transformations=total_transformations,
                   fixes_applied=len(self.fixes_applied))
        
        return processed_dfs
    
    def _apply_type_corrections(
        self,
        df: pd.DataFrame,
        job_id: int,
        job_metadata: Dict[str, Any]
    ) -> int:
        
        logger.info('Applying intelligent type corrections', job_id=job_id)
        
        schema_detection = job_metadata.get('schema_detection', {})
        fields = schema_detection.get('fields', [])
        
        total_corrections = 0
        
        for field_info in fields:
            field_name = field_info.get('source_field')
            detected_type = field_info.get('data_type', '')
            
            if field_name not in df.columns:
                continue
            
            if 'integer' in detected_type.lower() or 'numeric' in detected_type.lower():
                corrections = self._correct_to_numeric(df, field_name, job_id)
                total_corrections += corrections
            
            elif 'date' in detected_type.lower() or 'timestamp' in detected_type.lower():
                corrections = self._correct_to_datetime(df, field_name, job_id)
                total_corrections += corrections
            
            elif 'boolean' in detected_type.lower():
                corrections = self._correct_to_boolean(df, field_name, job_id)
                total_corrections += corrections
        
        return total_corrections
    
    def _correct_to_numeric(
        self,
        df: pd.DataFrame,
        column: str,
        job_id: int
    ) -> int:
        
        if pd.api.types.is_numeric_dtype(df[column]):
            return 0
        
        fixed_count = 0
        
        for idx in df.index:
            value = df.loc[idx, column]
            
            if self._safe_isna(value):
                continue
            
            value = self._safe_get_value(value)
            
            try:
                value_str = str(value).strip()
                
                value_str = re.sub(r'[,$€£¥]', '', value_str)
                value_str = value_str.replace(' ', '')
                
                numeric_value = float(value_str)
                
                if str(df.loc[idx, column]) != str(numeric_value):
                    df.loc[idx, column] = numeric_value
                    fixed_count += 1
                    
                    self.fixes_applied.append({
                        'type': 'type_correction',
                        'method': 'to_numeric',
                        'field': column,
                        'file_id': job_id,
                        'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                        'original_value': str(value),
                        'corrected_value': float(numeric_value)
                    })
            
            except (ValueError, TypeError):
                continue
        
        if fixed_count > 0:
            logger.info('Type correction to numeric applied',
                       column=column,
                       job_id=job_id,
                       corrections=fixed_count)
        
        return fixed_count
    
    def _correct_to_datetime(
        self,
        df: pd.DataFrame,
        column: str,
        job_id: int
    ) -> int:
        
        if pd.api.types.is_datetime64_any_dtype(df[column]):
            return 0
        
        fixed_count = 0
        
        for idx in df.index:
            value = df.loc[idx, column]
            
            if self._safe_isna(value):
                continue
            
            value = self._safe_get_value(value)
            
            try:
                datetime_value = pd.to_datetime(value, errors='coerce')
                
                if not pd.isna(datetime_value):
                    df.loc[idx, column] = datetime_value
                    fixed_count += 1
                    
                    self.fixes_applied.append({
                        'type': 'type_correction',
                        'method': 'to_datetime',
                        'field': column,
                        'file_id': job_id,
                        'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                        'original_value': str(value),
                        'corrected_value': str(datetime_value)
                    })
            
            except Exception:
                continue
        
        if fixed_count > 0:
            logger.info('Type correction to datetime applied',
                       column=column,
                       job_id=job_id,
                       corrections=fixed_count)
        
        return fixed_count
    
    def _correct_to_boolean(
        self,
        df: pd.DataFrame,
        column: str,
        job_id: int
    ) -> int:
        
        if df[column].dtype == 'bool':
            return 0
        
        true_values = {'true', 't', 'yes', 'y', '1', 'on', 'active', 'enabled'}
        false_values = {'false', 'f', 'no', 'n', '0', 'off', 'inactive', 'disabled'}
        
        fixed_count = 0
        
        for idx in df.index:
            value = df.loc[idx, column]
            
            if self._safe_isna(value):
                continue
            
            value = self._safe_get_value(value)
            value_str = str(value).strip().lower()
            
            if value_str in true_values:
                df.loc[idx, column] = True
                fixed_count += 1
                
                self.fixes_applied.append({
                    'type': 'type_correction',
                    'method': 'to_boolean',
                    'field': column,
                    'file_id': job_id,
                    'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                    'original_value': str(value),
                    'corrected_value': True
                })
            
            elif value_str in false_values:
                df.loc[idx, column] = False
                fixed_count += 1
                
                self.fixes_applied.append({
                    'type': 'type_correction',
                    'method': 'to_boolean',
                    'field': column,
                    'file_id': job_id,
                    'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                    'original_value': str(value),
                    'corrected_value': False
                })
        
        if fixed_count > 0:
            logger.info('Type correction to boolean applied',
                       column=column,
                       job_id=job_id,
                       corrections=fixed_count)
        
        return fixed_count
    
    def _apply_semantic_transformations(
        self,
        df: pd.DataFrame,
        job_id: int,
        job_metadata: Dict[str, Any]
    ) -> int:
        
        logger.info('Applying semantic transformations', job_id=job_id)
        
        total_transformations = 0
        
        for column in df.columns:
            column_lower = column.lower()
            
            if 'email' in column_lower:
                transformations = self._normalize_emails(df, column, job_id)
                total_transformations += transformations
            
            elif 'phone' in column_lower or 'tel' in column_lower:
                transformations = self._normalize_phones(df, column, job_id)
                total_transformations += transformations
            
            elif 'name' in column_lower:
                transformations = self._normalize_names(df, column, job_id)
                total_transformations += transformations
            
            elif 'url' in column_lower or 'website' in column_lower:
                transformations = self._normalize_urls(df, column, job_id)
                total_transformations += transformations
        
        return total_transformations
    
    def _normalize_emails(
        self,
        df: pd.DataFrame,
        column: str,
        job_id: int
    ) -> int:
        
        fixed_count = 0
        
        for idx in df.index:
            value = df.loc[idx, column]
            
            if self._safe_isna(value):
                continue
            
            value = self._safe_get_value(value)
            value_str = str(value).strip()
            normalized = value_str.lower()
            
            normalized = re.sub(r'\s+', '', normalized)
            
            if normalized != value_str:
                df.loc[idx, column] = normalized
                fixed_count += 1
                
                self.fixes_applied.append({
                    'type': 'semantic_transformation',
                    'method': 'email_normalization',
                    'field': column,
                    'file_id': job_id,
                    'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                    'original_value': value_str,
                    'normalized_value': normalized
                })
        
        if fixed_count > 0:
            logger.info('Email normalization applied',
                       column=column,
                       job_id=job_id,
                       transformations=fixed_count)
        
        return fixed_count
    
    def _normalize_phones(
        self,
        df: pd.DataFrame,
        column: str,
        job_id: int
    ) -> int:
        
        fixed_count = 0
        
        for idx in df.index:
            value = df.loc[idx, column]
            
            if self._safe_isna(value):
                continue
            
            value = self._safe_get_value(value)
            value_str = str(value).strip()
            
            digits = re.sub(r'\D', '', value_str)
            
            if len(digits) == 10:
                normalized = f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
            elif len(digits) == 11 and digits[0] == '1':
                normalized = f"+1 ({digits[1:4]}) {digits[4:7]}-{digits[7:]}"
            else:
                normalized = value_str
            
            if normalized != value_str:
                df.loc[idx, column] = normalized
                fixed_count += 1
                
                self.fixes_applied.append({
                    'type': 'semantic_transformation',
                    'method': 'phone_normalization',
                    'field': column,
                    'file_id': job_id,
                    'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                    'original_value': value_str,
                    'normalized_value': normalized
                })
        
        if fixed_count > 0:
            logger.info('Phone normalization applied',
                       column=column,
                       job_id=job_id,
                       transformations=fixed_count)
        
        return fixed_count
    
    def _normalize_names(
        self,
        df: pd.DataFrame,
        column: str,
        job_id: int
    ) -> int:
        
        fixed_count = 0
        
        for idx in df.index:
            value = df.loc[idx, column]
            
            if self._safe_isna(value):
                continue
            
            value = self._safe_get_value(value)
            value_str = str(value).strip()
            
            normalized = ' '.join(value_str.split())
            
            normalized = normalized.title()
            
            if normalized != value_str:
                df.loc[idx, column] = normalized
                fixed_count += 1
                
                self.fixes_applied.append({
                    'type': 'semantic_transformation',
                    'method': 'name_normalization',
                    'field': column,
                    'file_id': job_id,
                    'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                    'original_value': value_str,
                    'normalized_value': normalized
                })
        
        if fixed_count > 0:
            logger.info('Name normalization applied',
                       column=column,
                       job_id=job_id,
                       transformations=fixed_count)
        
        return fixed_count
    
    def _normalize_urls(
        self,
        df: pd.DataFrame,
        column: str,
        job_id: int
    ) -> int:
        
        fixed_count = 0
        
        for idx in df.index:
            value = df.loc[idx, column]
            
            if self._safe_isna(value):
                continue
            
            value = self._safe_get_value(value)
            value_str = str(value).strip()
            normalized = value_str.lower()
            
            if not normalized.startswith(('http://', 'https://')):
                normalized = 'https://' + normalized
            
            normalized = re.sub(r'/+$', '', normalized)
            
            if normalized != value_str:
                df.loc[idx, column] = normalized
                fixed_count += 1
                
                self.fixes_applied.append({
                    'type': 'semantic_transformation',
                    'method': 'url_normalization',
                    'field': column,
                    'file_id': job_id,
                    'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                    'original_value': value_str,
                    'normalized_value': normalized
                })
        
        if fixed_count > 0:
            logger.info('URL normalization applied',
                       column=column,
                       job_id=job_id,
                       transformations=fixed_count)
        
        return fixed_count
    
    def _apply_relationship_transformations(
        self,
        df: pd.DataFrame,
        job_id: int,
        relationships: List[Relationship],
        all_dataframes: Dict[int, pd.DataFrame]
    ) -> int:
        
        equivalence_rels = [
            r for r in relationships
            if r.relationship_type == RelationshipType.EQUIVALENCE and 
            (r.source_file_id == job_id or r.target_file_id == job_id)
        ]
        
        if not equivalence_rels:
            return 0
        
        logger.info('Applying relationship-driven transformations',
                   job_id=job_id,
                   relationship_count=len(equivalence_rels))
        
        total_transformations = 0
        
        for rel in equivalence_rels:
            source_id = rel.source_file_id
            target_id = rel.target_file_id
            source_field = rel.source_field
            target_field = rel.target_field
            
            if source_id == job_id:
                local_field = source_field
                remote_id = target_id
                remote_field = target_field
            else:
                local_field = target_field
                remote_id = source_id
                remote_field = source_field
            
            if remote_id not in all_dataframes:
                continue
            
            remote_df = all_dataframes[remote_id]
            
            if local_field not in df.columns or remote_field not in remote_df.columns:
                continue
            
            transformations = self._align_equivalent_fields(
                df, local_field, job_id,
                remote_df, remote_field, remote_id
            )
            
            total_transformations += transformations
        
        return total_transformations
    
    def _align_equivalent_fields(
        self,
        df: pd.DataFrame,
        field: str,
        job_id: int,
        ref_df: pd.DataFrame,
        ref_field: str,
        ref_job_id: int
    ) -> int:
        
        local_type = df[field].dtype
        remote_type = ref_df[ref_field].dtype
        
        if local_type == remote_type:
            return 0
        
        if pd.api.types.is_numeric_dtype(remote_type) and not pd.api.types.is_numeric_dtype(local_type):
            return self._transform_to_match_type(df, field, job_id, 'numeric', ref_job_id, ref_field)
        
        elif pd.api.types.is_datetime64_any_dtype(remote_type) and not pd.api.types.is_datetime64_any_dtype(local_type):
            return self._transform_to_match_type(df, field, job_id, 'datetime', ref_job_id, ref_field)
        
        return 0
    
    def _transform_to_match_type(
        self,
        df: pd.DataFrame,
        field: str,
        job_id: int,
        target_type: str,
        ref_job_id: int,
        ref_field: str
    ) -> int:
        
        fixed_count = 0
        
        for idx in df.index:
            value = df.loc[idx, field]
            
            if self._safe_isna(value):
                continue
            
            value = self._safe_get_value(value)
            
            try:
                if target_type == 'numeric':
                    converted_value = float(str(value).strip())
                elif target_type == 'datetime':
                    converted_value = pd.to_datetime(value)
                else:
                    continue
                
                df.loc[idx, field] = converted_value
                fixed_count += 1
                
                self.fixes_applied.append({
                    'type': 'semantic_transformation',
                    'method': 'relationship_type_alignment',
                    'field': field,
                    'file_id': job_id,
                    'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                    'original_value': str(value),
                    'transformed_value': str(converted_value),
                    'target_type': target_type,
                    'reference_file_id': ref_job_id,
                    'reference_field': ref_field
                })
            
            except Exception:
                continue
        
        if fixed_count > 0:
            logger.info('Type alignment via relationship applied',
                       field=field,
                       job_id=job_id,
                       transformations=fixed_count,
                       target_type=target_type)
        
        return fixed_count
    
    def get_statistics(self) -> Dict[str, Any]:
        
        transformations_by_method = {}
        for fix in self.fixes_applied:
            method = fix.get('method', 'unknown')
            transformations_by_method[method] = transformations_by_method.get(method, 0) + 1
        
        transformations_by_type = {}
        for fix in self.fixes_applied:
            ttype = fix.get('type', 'unknown')
            transformations_by_type[ttype] = transformations_by_type.get(ttype, 0) + 1
        
        return {
            'total_transformations': len(self.fixes_applied),
            'transformations_by_type': transformations_by_type,
            'transformations_by_method': transformations_by_method,
            'fields_transformed': len(set(f['field'] for f in self.fixes_applied)),
            'files_affected': len(set(f['file_id'] for f in self.fixes_applied))
        }

