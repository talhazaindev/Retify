from typing import Dict, List, Any, Optional
import pandas as pd
import re
from datetime import datetime
from app.core.logging import get_logger
from app.models.relationship import Relationship, RelationshipType

logger = get_logger(__name__)


class FormatHarmonizer:
    
    def __init__(self):
        self.fixes_applied = []
        self.format_patterns = {
            'date': [
                r'\d{4}-\d{2}-\d{2}',
                r'\d{2}/\d{2}/\d{4}',
                r'\d{2}-\d{2}-\d{4}',
                r'\d{1,2}/\d{1,2}/\d{4}',
            ],
            'phone': [
                r'\(\d{3}\)\s*\d{3}-\d{4}',
                r'\d{3}-\d{3}-\d{4}',
                r'\d{10}',
            ],
            'currency': [
                r'\$[\d,]+\.?\d*',
                r'[\d,]+\.?\d*',
            ]
        }
    
    def harmonize_formats(
        self,
        relationships: List[Relationship],
        job_data: Dict[int, Dict[str, Any]]
    ) -> Dict[int, pd.DataFrame]:
        
        logger.info('Phase 1.2: Starting format harmonization',
                   relationship_count=len(relationships))
        
        processed_dfs = {}
        for job_id, data in job_data.items():
            processed_dfs[job_id] = data['dataframe'].copy()
        
        equivalence_rels = [r for r in relationships if r.relationship_type == RelationshipType.EQUIVALENCE]
        
        logger.info('Equivalence relationships identified for harmonization',
                   equivalence_count=len(equivalence_rels))
        
        harmonized_count = 0
        
        for rel in equivalence_rels:
            if rel.confidence >= 0.8:
                count = self._harmonize_equivalent_fields(rel, processed_dfs, job_data)
                harmonized_count += count
        
        logger.info('Format harmonization completed',
                   fields_harmonized=harmonized_count,
                   fixes_applied=len(self.fixes_applied))
        
        return processed_dfs
    
    def _harmonize_equivalent_fields(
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
        
        source_format = self._detect_format(source_df[source_field])
        target_format = self._detect_format(target_df[target_field])
        
        if source_format == target_format:
            logger.info('Formats already consistent',
                       field1=source_field,
                       field2=target_field,
                       format=source_format)
            return 0
        
        if not source_format or not target_format:
            return 0
        
        canonical_format = self._choose_canonical_format(
            source_format, target_format,
            source_df[source_field], target_df[target_field]
        )
        
        logger.info('Format harmonization identified',
                   source_field=source_field,
                   target_field=target_field,
                   source_format=source_format,
                   target_format=target_format,
                   canonical_format=canonical_format)
        
        harmonized = 0
        
        if source_format != canonical_format:
            count = self._convert_format(source_df, source_field, source_format, canonical_format, source_id)
            harmonized += count
        
        if target_format != canonical_format:
            count = self._convert_format(target_df, target_field, target_format, canonical_format, target_id)
            harmonized += count
        
        return harmonized
    
    def _detect_format(self, series: pd.Series) -> Optional[str]:
        
        sample = series.dropna().head(100)
        
        if len(sample) == 0:
            return None
        
        sample_str = sample.astype(str)
        
        for format_type, patterns in self.format_patterns.items():
            for pattern in patterns:
                matches = sample_str.str.match(pattern).sum()
                match_ratio = matches / len(sample)
                
                if match_ratio > 0.7:
                    return f"{format_type}:{pattern}"
        
        if pd.api.types.is_datetime64_any_dtype(series):
            return 'datetime:iso'
        
        if pd.api.types.is_numeric_dtype(series):
            if all(sample_str.str.contains(r'^\d+$', na=False)):
                return 'numeric:integer'
            return 'numeric:float'
        
        return 'string:text'
    
    def _choose_canonical_format(
        self,
        format1: str,
        format2: str,
        series1: pd.Series,
        series2: pd.Series
    ) -> str:
        
        iso_formats = ['date:\\d{4}-\\d{2}-\\d{2}', 'datetime:iso']
        
        if format1 in iso_formats:
            return format1
        if format2 in iso_formats:
            return format2
        
        count1 = series1.notna().sum()
        count2 = series2.notna().sum()
        
        if count1 > count2:
            return format1
        return format2
    
    def _convert_format(
        self,
        df: pd.DataFrame,
        field: str,
        from_format: str,
        to_format: str,
        file_id: int
    ) -> int:
        
        logger.info('Converting format',
                   field=field,
                   from_format=from_format,
                   to_format=to_format)
        
        converted_count = 0
        
        if 'date' in from_format and 'date' in to_format:
            converted_count = self._convert_date_format(df, field, from_format, to_format, file_id)
        elif 'phone' in from_format and 'phone' in to_format:
            converted_count = self._convert_phone_format(df, field, from_format, to_format, file_id)
        elif 'currency' in from_format and 'currency' in to_format:
            converted_count = self._convert_currency_format(df, field, from_format, to_format, file_id)
        
        return converted_count
    
    def _convert_date_format(
        self,
        df: pd.DataFrame,
        field: str,
        from_format: str,
        to_format: str,
        file_id: int
    ) -> int:
        
        converted_count = 0
        
        try:
            original_values = df[field].copy()
            df[field] = pd.to_datetime(df[field], errors='coerce')
            
            if 'iso' in to_format or '\\d{4}-\\d{2}-\\d{2}' in to_format:
                df[field] = df[field].dt.strftime('%Y-%m-%d')
            elif '\\d{2}/\\d{2}/\\d{4}' in to_format:
                df[field] = df[field].dt.strftime('%m/%d/%Y')
            elif '\\d{2}-\\d{2}-\\d{4}' in to_format:
                df[field] = df[field].dt.strftime('%m-%d-%Y')
            
            converted_mask = original_values != df[field]
            converted_count = converted_mask.sum()
            
            for idx in df[converted_mask].index:
                self.fixes_applied.append({
                    'type': 'format_harmonization',
                    'category': 'date_format',
                    'field': field,
                    'file_id': file_id,
                    'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                    'original_value': str(original_values[idx]),
                    'converted_value': str(df.loc[idx, field]),
                    'from_format': from_format,
                    'to_format': to_format
                })
            
            logger.info('Date format conversion completed',
                       field=field,
                       converted_count=int(converted_count))
        
        except Exception as e:
            logger.warning('Date format conversion failed',
                          field=field,
                          error=str(e))
        
        return converted_count
    
    def _convert_phone_format(
        self,
        df: pd.DataFrame,
        field: str,
        from_format: str,
        to_format: str,
        file_id: int
    ) -> int:
        
        converted_count = 0
        
        def format_phone(phone_str):
            if pd.isna(phone_str):
                return phone_str
            
            digits = re.sub(r'\D', '', str(phone_str))
            
            if len(digits) == 10:
                if '\\(\\d{3}\\)' in to_format:
                    return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
                elif '\\d{3}-\\d{3}-\\d{4}' in to_format:
                    return f"{digits[:3]}-{digits[3:6]}-{digits[6:]}"
                else:
                    return digits
            
            return phone_str
        
        try:
            original_values = df[field].copy()
            df[field] = df[field].apply(format_phone)
            
            converted_mask = original_values != df[field]
            converted_count = converted_mask.sum()
            
            for idx in df[converted_mask].index:
                self.fixes_applied.append({
                    'type': 'format_harmonization',
                    'category': 'phone_format',
                    'field': field,
                    'file_id': file_id,
                    'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                    'original_value': str(original_values[idx]),
                    'converted_value': str(df.loc[idx, field]),
                    'from_format': from_format,
                    'to_format': to_format
                })
            
            logger.info('Phone format conversion completed',
                       field=field,
                       converted_count=int(converted_count))
        
        except Exception as e:
            logger.warning('Phone format conversion failed',
                          field=field,
                          error=str(e))
        
        return converted_count
    
    def _convert_currency_format(
        self,
        df: pd.DataFrame,
        field: str,
        from_format: str,
        to_format: str,
        file_id: int
    ) -> int:
        
        converted_count = 0
        
        def clean_currency(value_str):
            if pd.isna(value_str):
                return value_str
            
            cleaned = re.sub(r'[^\d.]', '', str(value_str))
            
            try:
                return float(cleaned)
            except:
                return value_str
        
        try:
            original_values = df[field].copy()
            df[field] = df[field].apply(clean_currency)
            
            converted_mask = original_values.astype(str) != df[field].astype(str)
            converted_count = converted_mask.sum()
            
            for idx in df[converted_mask].index:
                self.fixes_applied.append({
                    'type': 'format_harmonization',
                    'category': 'currency_format',
                    'field': field,
                    'file_id': file_id,
                    'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                    'original_value': str(original_values[idx]),
                    'converted_value': str(df.loc[idx, field]),
                    'from_format': from_format,
                    'to_format': to_format
                })
            
            logger.info('Currency format conversion completed',
                       field=field,
                       converted_count=int(converted_count))
        
        except Exception as e:
            logger.warning('Currency format conversion failed',
                          field=field,
                          error=str(e))
        
        return converted_count
    
    def get_statistics(self) -> Dict[str, Any]:
        
        by_category = {}
        for fix in self.fixes_applied:
            category = fix.get('category', 'unknown')
            by_category[category] = by_category.get(category, 0) + 1
        
        return {
            'total_conversions': len(self.fixes_applied),
            'by_category': by_category,
            'fields_affected': len(set(f['field'] for f in self.fixes_applied)),
            'files_affected': len(set(f['file_id'] for f in self.fixes_applied))
        }

