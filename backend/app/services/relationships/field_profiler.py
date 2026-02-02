from typing import Any, Dict, List, Optional, Set
import pandas as pd
import numpy as np
import re
from collections import Counter
from app.core.logging import get_logger
from app.models.job import Job

logger = get_logger(__name__)


class FieldProfiler:

    def __init__(self):
        self.max_sample_values = 100
        self.min_values_for_distribution = 10

    def profile_fields_from_jobs(self, jobs: List[Job], ingestion_manager) -> Dict[int, Dict[str, Dict[str, Any]]]:
        logger.info('Field profiling: Starting field profiling from jobs', job_count=len(jobs))
        all_field_profiles = {}
        
        for job in jobs:
            try:
                job_profiles = self.profile_fields_from_job(job, ingestion_manager)
                if job_profiles:
                    all_field_profiles[job.id] = job_profiles
                    logger.info('Field profiling: Completed for job', job_id=job.id, filename=job.filename, fields_profiled=len(job_profiles))
            except Exception as e:
                logger.warning('Field profiling: Failed to profile job', job_id=job.id, filename=job.filename, error=str(e))
                continue
        
        logger.info('Field profiling: Completed for all jobs', total_jobs=len(all_field_profiles), total_fields=sum(len(profiles) for profiles in all_field_profiles.values()))
        return all_field_profiles

    def profile_fields_from_job(self, job: Job, ingestion_manager) -> Dict[str, Dict[str, Any]]:
        from pathlib import Path
        from app.core.config import get_settings
        
        settings = get_settings()
        field_profiles = {}
        
        try:
            file_path = settings.UPLOAD_DIR / job.filename
            if not file_path.exists():
                logger.warning('Field profiling: File not found', job_id=job.id, filename=job.filename, file_path=str(file_path))
                return field_profiles
            
            ingestion_result = ingestion_manager.ingest_file(file_path)
            df = ingestion_result.get('data')
            
            if df is None or df.empty:
                logger.warning('Field profiling: No data available', job_id=job.id, filename=job.filename)
                return field_profiles
            
            schema_detection = job.job_metadata.get('schema_detection', {}) if job.job_metadata else {}
            schema_fields = {f.get('source_field'): f for f in schema_detection.get('fields', [])}
            
            for col in df.columns:
                try:
                    field_profile = self.profile_field(
                        field_name=col,
                        series=df[col],
                        schema_info=schema_fields.get(col),
                        all_columns=list(df.columns),
                        job_id=job.id,
                        filename=job.filename
                    )
                    field_profiles[col] = field_profile
                except Exception as e:
                    logger.warning('Field profiling: Failed to profile field', job_id=job.id, field=col, error=str(e))
                    continue
            
        except Exception as e:
            logger.error('Field profiling: Failed to process job', job_id=job.id, filename=job.filename, error=str(e), exc_info=True)
        
        return field_profiles

    def profile_field(
        self,
        field_name: str,
        series: pd.Series,
        schema_info: Optional[Dict[str, Any]] = None,
        all_columns: Optional[List[str]] = None,
        job_id: Optional[int] = None,
        filename: Optional[str] = None
    ) -> Dict[str, Any]:
        profile = {
            'field_name': field_name,
            'job_id': job_id,
            'filename': filename,
            'data_type': self._detect_data_type(series),
            'cardinality': self._calculate_cardinality(series),
            'null_count': int(series.isna().sum()),
            'null_percentage': float(series.isna().sum() / len(series) * 100) if len(series) > 0 else 0.0,
            'sample_values': self._extract_sample_values(series),
            'value_distribution': self._analyze_value_distribution(series),
            'format_patterns': self._detect_format_patterns(series),
            'canonical_mapping': self._extract_canonical_mapping(schema_info),
            'context': self._extract_context(field_name, all_columns) if all_columns else {},
            'statistical_summary': self._calculate_statistical_summary(series)
        }
        
        return profile

    def _detect_data_type(self, series: pd.Series) -> str:
        if series.empty:
            return 'unknown'
        
        dtype = str(series.dtype).lower()
        
        if 'int' in dtype:
            return 'integer'
        elif 'float' in dtype:
            return 'float'
        elif 'bool' in dtype:
            return 'boolean'
        elif 'datetime' in dtype or 'date' in dtype:
            return 'datetime'
        elif 'object' in dtype or 'string' in dtype:
            non_null = series.dropna()
            if len(non_null) == 0:
                return 'string'
            
            sample = non_null.head(100)
            
            if self._is_numeric_string(sample):
                return 'numeric_string'
            elif self._is_date_string(sample):
                return 'date_string'
            elif self._is_boolean_string(sample):
                return 'boolean_string'
            else:
                return 'string'
        else:
            return 'unknown'

    def _is_numeric_string(self, sample: pd.Series) -> bool:
        try:
            numeric_count = 0
            for val in sample:
                try:
                    float(str(val).replace(',', '').replace('$', '').replace('%', '').strip())
                    numeric_count += 1
                except (ValueError, TypeError):
                    pass
            return numeric_count / len(sample) >= 0.8 if len(sample) > 0 else False
        except Exception:
            return False

    def _is_date_string(self, sample: pd.Series) -> bool:
        try:
            date_count = 0
            for val in sample:
                val_str = str(val)
                if re.match(r'\d{4}[-/]\d{1,2}[-/]\d{1,2}', val_str) or \
                   re.match(r'\d{1,2}[-/]\d{1,2}[-/]\d{4}', val_str) or \
                   re.match(r'\d{4}-\d{2}-\d{2}', val_str):
                    date_count += 1
            return date_count / len(sample) >= 0.7 if len(sample) > 0 else False
        except Exception:
            return False

    def _is_boolean_string(self, sample: pd.Series) -> bool:
        try:
            bool_values = {'true', 'false', 'yes', 'no', '1', '0', 'y', 'n', 't', 'f'}
            bool_count = sum(1 for val in sample if str(val).lower().strip() in bool_values)
            return bool_count / len(sample) >= 0.8 if len(sample) > 0 else False
        except Exception:
            return False

    def _calculate_cardinality(self, series: pd.Series) -> Dict[str, Any]:
        non_null = series.dropna()
        if len(non_null) == 0:
            return {
                'unique_count': 0,
                'total_count': 0,
                'cardinality_ratio': 0.0,
                'is_high_cardinality': False,
                'is_low_cardinality': False
            }
        
        unique_count = non_null.nunique()
        total_count = len(non_null)
        cardinality_ratio = unique_count / total_count if total_count > 0 else 0.0
        
        return {
            'unique_count': int(unique_count),
            'total_count': int(total_count),
            'cardinality_ratio': float(cardinality_ratio),
            'is_high_cardinality': cardinality_ratio >= 0.95,
            'is_low_cardinality': cardinality_ratio <= 0.1
        }

    def _extract_sample_values(self, series: pd.Series) -> List[str]:
        non_null = series.dropna()
        if len(non_null) == 0:
            return []
        
        unique_values = non_null.unique()
        sample_size = min(self.max_sample_values, len(unique_values))
        
        if len(unique_values) <= sample_size:
            sample = unique_values.tolist()
        else:
            sample = np.random.choice(unique_values, size=sample_size, replace=False).tolist()
        
        return [str(val) for val in sample]

    def _analyze_value_distribution(self, series: pd.Series) -> Dict[str, Any]:
        non_null = series.dropna()
        if len(non_null) < self.min_values_for_distribution:
            return {
                'distribution_type': 'insufficient_data',
                'value_counts': {},
                'top_values': [],
                'entropy': 0.0
            }
        
        value_counts = non_null.value_counts().head(20).to_dict()
        top_values = [{'value': str(k), 'count': int(v), 'percentage': float(v / len(non_null) * 100)} 
                      for k, v in list(value_counts.items())[:10]]
        
        entropy = self._calculate_entropy(non_null)
        
        distribution_type = 'uniform' if entropy > 0.9 else 'skewed' if entropy < 0.5 else 'normal'
        
        return {
            'distribution_type': distribution_type,
            'value_counts': {str(k): int(v) for k, v in value_counts.items()},
            'top_values': top_values,
            'entropy': float(entropy)
        }

    def _calculate_entropy(self, series: pd.Series) -> float:
        try:
            value_counts = series.value_counts()
            probabilities = value_counts / len(series)
            entropy = -np.sum(probabilities * np.log2(probabilities + 1e-10))
            max_entropy = np.log2(len(value_counts)) if len(value_counts) > 1 else 1.0
            normalized_entropy = entropy / max_entropy if max_entropy > 0 else 0.0
            return min(1.0, max(0.0, normalized_entropy))
        except Exception:
            return 0.0

    def _detect_format_patterns(self, series: pd.Series) -> Dict[str, Any]:
        non_null = series.dropna().astype(str)
        if len(non_null) == 0:
            return {
                'patterns': [],
                'common_pattern': None,
                'pattern_consistency': 0.0
            }
        
        sample = non_null.head(100)
        patterns = []
        
        for val in sample:
            pattern = self._extract_pattern(str(val))
            if pattern:
                patterns.append(pattern)
        
        if not patterns:
            return {
                'patterns': [],
                'common_pattern': None,
                'pattern_consistency': 0.0
            }
        
        pattern_counts = Counter(patterns)
        most_common_pattern = pattern_counts.most_common(1)[0][0] if pattern_counts else None
        pattern_consistency = pattern_counts[most_common_pattern] / len(patterns) if most_common_pattern else 0.0
        
        return {
            'patterns': list(set(patterns)),
            'common_pattern': most_common_pattern,
            'pattern_consistency': float(pattern_consistency)
        }

    def _extract_pattern(self, value: str) -> Optional[str]:
        if not value or value == 'nan':
            return None
        
        pattern = value
        
        pattern = re.sub(r'\d+', 'N', pattern)
        pattern = re.sub(r'[A-Z]+', 'A', pattern)
        pattern = re.sub(r'[a-z]+', 'a', pattern)
        pattern = re.sub(r'[^\w\s]', 'S', pattern)
        pattern = re.sub(r'\s+', ' ', pattern)
        
        if len(pattern) > 50:
            pattern = pattern[:50]
        
        return pattern if pattern else None

    def _extract_canonical_mapping(self, schema_info: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        if not schema_info:
            return {
                'canonical_field': None,
                'confidence': 0.0,
                'unit': None
            }
        
        return {
            'canonical_field': schema_info.get('canonical_field'),
            'confidence': float(schema_info.get('confidence', 0.0)),
            'unit': schema_info.get('unit')
        }

    def _extract_context(self, field_name: str, all_columns: List[str]) -> Dict[str, Any]:
        if not all_columns:
            return {}
        
        field_index = all_columns.index(field_name) if field_name in all_columns else -1
        
        surrounding_columns = []
        if field_index >= 0:
            start = max(0, field_index - 2)
            end = min(len(all_columns), field_index + 3)
            surrounding_columns = [col for col in all_columns[start:end] if col != field_name]
        
        field_lower = field_name.lower()
        
        naming_patterns = {
            'has_id_suffix': field_lower.endswith('_id') or field_lower.endswith('id'),
            'has_code_suffix': field_lower.endswith('_code') or field_lower.endswith('code'),
            'has_name_suffix': field_lower.endswith('_name') or field_lower.endswith('name'),
            'has_date_suffix': 'date' in field_lower or 'time' in field_lower or 'timestamp' in field_lower,
            'has_amount_suffix': 'amount' in field_lower or 'price' in field_lower or 'cost' in field_lower,
            'has_quantity_suffix': 'quantity' in field_lower or 'qty' in field_lower or 'count' in field_lower
        }
        
        return {
            'surrounding_columns': surrounding_columns,
            'column_position': field_index,
            'total_columns': len(all_columns),
            'naming_patterns': naming_patterns
        }

    def _calculate_statistical_summary(self, series: pd.Series) -> Dict[str, Any]:
        non_null = series.dropna()
        
        if len(non_null) == 0:
            return {
                'min': None,
                'max': None,
                'mean': None,
                'median': None,
                'std': None,
                'is_numeric': False
            }
        
        is_numeric = pd.api.types.is_numeric_dtype(non_null)
        
        if is_numeric:
            return {
                'min': float(non_null.min()) if not pd.isna(non_null.min()) else None,
                'max': float(non_null.max()) if not pd.isna(non_null.max()) else None,
                'mean': float(non_null.mean()) if not pd.isna(non_null.mean()) else None,
                'median': float(non_null.median()) if not pd.isna(non_null.median()) else None,
                'std': float(non_null.std()) if not pd.isna(non_null.std()) else None,
                'is_numeric': True
            }
        else:
            try:
                numeric_series = pd.to_numeric(non_null, errors='coerce').dropna()
                if len(numeric_series) > 0:
                    return {
                        'min': float(numeric_series.min()) if not pd.isna(numeric_series.min()) else None,
                        'max': float(numeric_series.max()) if not pd.isna(numeric_series.max()) else None,
                        'mean': float(numeric_series.mean()) if not pd.isna(numeric_series.mean()) else None,
                        'median': float(numeric_series.median()) if not pd.isna(numeric_series.median()) else None,
                        'std': float(numeric_series.std()) if not pd.isna(numeric_series.std()) else None,
                        'is_numeric': True
                    }
            except Exception:
                pass
            
            return {
                'min': None,
                'max': None,
                'mean': None,
                'median': None,
                'std': None,
                'is_numeric': False
            }

