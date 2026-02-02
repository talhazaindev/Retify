from typing import Dict, List, Any, Tuple, Pattern
import pandas as pd
import numpy as np
import re
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import time
from app.core.logging import get_logger

logger = get_logger(__name__)


class PatternLearner:
    
    def __init__(self):
        self.fixes_applied = []
        self.learned_patterns = {}
        self.pattern_cache = {}
    
    def learn_and_apply_patterns(
        self,
        job_data: Dict[int, Dict[str, Any]]
    ) -> Dict[int, pd.DataFrame]:
        
        logger.info('Phase 3.2: Starting PARALLEL pattern learning and application')
        
        processed_dfs = {}
        for job_id, data in job_data.items():
            processed_dfs[job_id] = data['dataframe'].copy()
        
        logger.info('Pattern learning: Using parallel processing',
                   total_jobs=len(processed_dfs),
                   max_workers=min(4, len(processed_dfs)))
        
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=min(4, len(processed_dfs))) as executor:
            futures = {
                executor.submit(self._learn_patterns_from_dataframe_safe, df, job_id): job_id
                for job_id, df in processed_dfs.items()
            }
            
            completed = 0
            for future in as_completed(futures, timeout=30):
                job_id = futures[future]
                try:
                    result = future.result(timeout=10)
                    completed += 1
                    logger.info('Pattern learning completed for job',
                               job_id=job_id,
                               completed=completed,
                               total=len(processed_dfs),
                               elapsed_seconds=round(time.time() - start_time, 2))
                except Exception as e:
                    logger.warning('Pattern learning failed for job',
                                 job_id=job_id,
                                 error=str(e))
        
        logger.info('Patterns learned from all dataframes',
                   pattern_count=len(self.learned_patterns),
                   elapsed_seconds=round(time.time() - start_time, 2))
        
        total_applications = 0
        
        with ThreadPoolExecutor(max_workers=min(4, len(processed_dfs))) as executor:
            futures = {
                executor.submit(self._apply_learned_patterns, df, job_id): job_id
                for job_id, df in processed_dfs.items()
            }
            
            for future in as_completed(futures, timeout=30):
                job_id = futures[future]
                try:
                    applications = future.result(timeout=10)
                    total_applications += applications
                except Exception as e:
                    logger.warning('Pattern application failed for job',
                                 job_id=job_id,
                                 error=str(e))
        
        logger.info('Pattern learning and application completed',
                   total_applications=total_applications,
                   fixes_applied=len(self.fixes_applied),
                   total_elapsed_seconds=round(time.time() - start_time, 2))
        
        return processed_dfs
    
    def _learn_patterns_from_dataframe_safe(
        self,
        df: pd.DataFrame,
        job_id: int
    ) -> None:
        
        try:
            logger.info('Learning patterns from dataframe', job_id=job_id, total_columns=len(df.columns))
            
            patterns_learned = 0
            max_columns = min(10, len(df.columns))
            
            for idx, column in enumerate(list(df.columns)[:max_columns]):
                try:
                    if df[column].dtype == 'object' or pd.api.types.is_string_dtype(df[column]):
                        self._learn_string_patterns(df[column], column, job_id)
                        patterns_learned += 1
                    elif pd.api.types.is_numeric_dtype(df[column]):
                        self._learn_numeric_patterns(df[column], column, job_id)
                        patterns_learned += 1
                except Exception as e:
                    logger.warning('Failed to learn pattern for column',
                                 job_id=job_id,
                                 column=column,
                                 error=str(e))
                    continue
            
            logger.info('Pattern learning completed for dataframe',
                       job_id=job_id,
                       patterns_learned=patterns_learned,
                       total_columns=len(df.columns))
        except Exception as e:
            logger.error('Critical error in pattern learning',
                        job_id=job_id,
                        error=str(e))
            raise
    
    def _learn_patterns_from_dataframe(
        self,
        df: pd.DataFrame,
        job_id: int
    ) -> None:
        
        logger.info('Learning patterns from dataframe', job_id=job_id, total_columns=len(df.columns))
        
        patterns_learned = 0
        for column in df.columns:
            if df[column].dtype == 'object' or pd.api.types.is_string_dtype(df[column]):
                self._learn_string_patterns(df[column], column, job_id)
                patterns_learned += 1
            elif pd.api.types.is_numeric_dtype(df[column]):
                self._learn_numeric_patterns(df[column], column, job_id)
                patterns_learned += 1
        
        logger.info('Pattern learning completed for dataframe',
                   job_id=job_id,
                   patterns_learned=patterns_learned,
                   total_columns=len(df.columns))
    
    def _learn_string_patterns(
        self,
        series: pd.Series,
        column: str,
        job_id: int
    ) -> None:
        
        non_null = series.dropna()
        
        if len(non_null) < 5:
            return
        
        sample_size = min(20, len(non_null))
        format_patterns = []
        
        for value in non_null.head(sample_size):
            value_str = str(value)
            
            pattern = self._extract_format_pattern(value_str)
            format_patterns.append(pattern)
        
        pattern_counts = Counter(format_patterns)
        
        if len(pattern_counts) == 0:
            return
        
        most_common_pattern, count = pattern_counts.most_common(1)[0]
        
        consistency_threshold = 0.7
        
        if count / len(format_patterns) >= consistency_threshold:
            pattern_key = f"{job_id}_{column}"
            
            self.learned_patterns[pattern_key] = {
                'type': 'string_format',
                'pattern': most_common_pattern,
                'field': column,
                'job_id': job_id,
                'consistency': count / len(format_patterns),
                'sample_count': len(format_patterns)
            }
            
            logger.info('String pattern learned',
                       column=column,
                       job_id=job_id,
                       pattern=most_common_pattern,
                       consistency=f"{count/len(format_patterns)*100:.1f}%")
    
    def _extract_format_pattern(self, value: str) -> str:
        
        if len(value) > 100:
            return 'LONG_STRING'
        
        if len(value) == 0:
            return 'EMPTY'
        
        pattern = []
        
        i = 0
        max_iterations = len(value) + 10
        iterations = 0
        
        while i < len(value) and iterations < max_iterations:
            iterations += 1
            char = value[i]
            
            if char.isdigit():
                digit_count = 0
                inner_iter = 0
                while i < len(value) and value[i].isdigit() and inner_iter < 50:
                    digit_count += 1
                    i += 1
                    inner_iter += 1
                pattern.append(f"D{digit_count}")
            elif char.isalpha():
                if char.isupper():
                    upper_count = 0
                    inner_iter = 0
                    while i < len(value) and value[i].isupper() and inner_iter < 50:
                        upper_count += 1
                        i += 1
                        inner_iter += 1
                    pattern.append(f"U{upper_count}")
                else:
                    lower_count = 0
                    inner_iter = 0
                    while i < len(value) and value[i].islower() and inner_iter < 50:
                        lower_count += 1
                        i += 1
                        inner_iter += 1
                    pattern.append(f"L{lower_count}")
            elif char.isspace():
                pattern.append('S')
                i += 1
            elif char in '-_':
                pattern.append(char)
                i += 1
            elif char in '.':
                pattern.append('.')
                i += 1
            else:
                pattern.append('X')
                i += 1
        
        if iterations >= max_iterations:
            logger.warning('Pattern extraction hit iteration limit',
                         value_length=len(value),
                         iterations=iterations)
            return 'COMPLEX_STRING'
        
        return ''.join(pattern)
    
    def _learn_numeric_patterns(
        self,
        series: pd.Series,
        column: str,
        job_id: int
    ) -> None:
        
        non_null = series.dropna()
        
        if len(non_null) < 5:
            return
        
        mean_val = non_null.mean()
        std_val = non_null.std()
        median_val = non_null.median()
        
        sample_size = min(20, len(non_null))
        decimal_counts = []
        for value in non_null.head(sample_size):
            if isinstance(value, (int, float)):
                value_str = str(float(value))
                if '.' in value_str:
                    decimal_part = value_str.split('.')[1].rstrip('0')
                    decimal_counts.append(len(decimal_part))
                else:
                    decimal_counts.append(0)
        
        if decimal_counts:
            most_common_decimals = Counter(decimal_counts).most_common(1)[0][0]
        else:
            most_common_decimals = 0
        
        pattern_key = f"{job_id}_{column}"
        
        self.learned_patterns[pattern_key] = {
            'type': 'numeric_stats',
            'field': column,
            'job_id': job_id,
            'mean': float(mean_val),
            'std': float(std_val),
            'median': float(median_val),
            'decimal_places': most_common_decimals
        }
        
        logger.info('Numeric pattern learned',
                   column=column,
                   job_id=job_id,
                   mean=float(mean_val),
                   std=float(std_val),
                   decimal_places=most_common_decimals)
    
    def _apply_learned_patterns(
        self,
        df: pd.DataFrame,
        job_id: int
    ) -> int:
        
        total_applications = 0
        
        for column in df.columns:
            pattern_key = f"{job_id}_{column}"
            
            if pattern_key not in self.learned_patterns:
                continue
            
            pattern_info = self.learned_patterns[pattern_key]
            
            if pattern_info['type'] == 'string_format':
                applications = self._apply_string_pattern(df, column, job_id, pattern_info)
                total_applications += applications
            elif pattern_info['type'] == 'numeric_stats':
                applications = self._apply_numeric_pattern(df, column, job_id, pattern_info)
                total_applications += applications
        
        return total_applications
    
    def _apply_string_pattern(
        self,
        df: pd.DataFrame,
        column: str,
        job_id: int,
        pattern_info: Dict[str, Any]
    ) -> int:
        
        expected_pattern = pattern_info['pattern']
        
        fixed_count = 0
        
        max_rows_to_check = min(200, len(df))
        rows_to_check = df.index[:max_rows_to_check] if len(df) > max_rows_to_check else df.index
        
        logger.info('Applying string pattern',
                   column=column,
                   job_id=job_id,
                   pattern=expected_pattern,
                   rows_to_check=len(rows_to_check))
        
        for idx in rows_to_check:
            value = df.loc[idx, column]
            
            if pd.isna(value):
                continue
            
            value_str = str(value)
            actual_pattern = self._extract_format_pattern(value_str)
            
            if actual_pattern != expected_pattern:
                transformed_value = self._transform_to_pattern(value_str, expected_pattern)
                
                if transformed_value and transformed_value != value_str:
                    df.loc[idx, column] = transformed_value
                    fixed_count += 1
                    
                    self.fixes_applied.append({
                        'type': 'pattern_application',
                        'method': 'string_format_transformation',
                        'field': column,
                        'file_id': job_id,
                        'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                        'original_value': value_str,
                        'transformed_value': transformed_value,
                        'expected_pattern': expected_pattern,
                        'actual_pattern': actual_pattern
                    })
        
        if fixed_count > 0:
            logger.info('String pattern applied',
                       column=column,
                       job_id=job_id,
                       transformations=fixed_count,
                       pattern=expected_pattern)
        
        return fixed_count
    
    def _transform_to_pattern(self, value: str, target_pattern: str) -> str:
        
        value_clean = re.sub(r'\s+', '', value)
        
        if 'D' in target_pattern and 'S' in target_pattern:
            if 'S' not in value:
                parts = re.findall(r'\d+|\D+', value)
                if len(parts) >= 2:
                    return ' '.join(parts)
        
        if '-' in target_pattern and '-' not in value:
            parts = re.findall(r'\d+|\D+', value_clean)
            if len(parts) >= 2:
                return '-'.join(parts)
        
        if target_pattern.startswith('U') and value and value[0].islower():
            return value.capitalize()
        
        return value
    
    def _apply_numeric_pattern(
        self,
        df: pd.DataFrame,
        column: str,
        job_id: int,
        pattern_info: Dict[str, Any]
    ) -> int:
        
        expected_decimals = pattern_info['decimal_places']
        
        fixed_count = 0
        
        max_rows_to_check = min(200, len(df))
        rows_to_check = df.index[:max_rows_to_check] if len(df) > max_rows_to_check else df.index
        
        logger.info('Applying numeric pattern',
                   column=column,
                   job_id=job_id,
                   decimal_places=expected_decimals,
                   rows_to_check=len(rows_to_check))
        
        for idx in rows_to_check:
            value = df.loc[idx, column]
            
            if pd.isna(value):
                continue
            
            if isinstance(value, (int, float)):
                rounded_value = round(float(value), expected_decimals)
                
                if rounded_value != value:
                    df.loc[idx, column] = rounded_value
                    fixed_count += 1
                    
                    self.fixes_applied.append({
                        'type': 'pattern_application',
                        'method': 'numeric_precision_standardization',
                        'field': column,
                        'file_id': job_id,
                        'row_index': str(idx[0] if isinstance(idx, tuple) else idx),
                        'original_value': float(value),
                        'transformed_value': float(rounded_value),
                        'decimal_places': expected_decimals
                    })
        
        if fixed_count > 0:
            logger.info('Numeric pattern applied',
                       column=column,
                       job_id=job_id,
                       transformations=fixed_count,
                       decimal_places=expected_decimals)
        
        return fixed_count
    
    def get_statistics(self) -> Dict[str, Any]:
        
        applications_by_type = {}
        for fix in self.fixes_applied:
            method = fix.get('method', 'unknown')
            applications_by_type[method] = applications_by_type.get(method, 0) + 1
        
        patterns_by_type = {}
        for pattern_info in self.learned_patterns.values():
            ptype = pattern_info['type']
            patterns_by_type[ptype] = patterns_by_type.get(ptype, 0) + 1
        
        return {
            'total_patterns_learned': len(self.learned_patterns),
            'patterns_by_type': patterns_by_type,
            'total_transformations': len(self.fixes_applied),
            'transformations_by_type': applications_by_type,
            'fields_transformed': len(set(f['field'] for f in self.fixes_applied))
        }

