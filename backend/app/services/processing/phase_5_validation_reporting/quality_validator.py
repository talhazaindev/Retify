from typing import Dict, List, Any, Tuple
import pandas as pd
import numpy as np
from app.core.logging import get_logger

logger = get_logger(__name__)


class QualityValidator:
    
    def __init__(self):
        self.validation_results = {}
        self.validation_score = 0.0
        self.quality_dimensions = [
            'completeness',
            'consistency',
            'accuracy',
            'validity',
            'uniqueness',
            'timeliness'
        ]
    
    def validate_dataset(
        self,
        df: pd.DataFrame,
        schema: Dict[str, Any] = None,
        original_issues: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        
        logger.info('Phase 5.1: Validating unified dataset quality',
                   rows=len(df),
                   columns=len(df.columns))
        
        completeness_score, completeness_details = self._validate_completeness(df)
        
        consistency_score, consistency_details = self._validate_consistency(df)
        
        validity_score, validity_details = self._validate_validity(df, schema)
        
        uniqueness_score, uniqueness_details = self._validate_uniqueness(df)
        
        accuracy_score, accuracy_details = self._validate_accuracy(df)
        
        dimension_scores = {
            'completeness': completeness_score,
            'consistency': consistency_score,
            'validity': validity_score,
            'uniqueness': uniqueness_score,
            'accuracy': accuracy_score
        }
        
        overall_score = sum(dimension_scores.values()) / len(dimension_scores)
        
        quality_grade = self._calculate_quality_grade(overall_score)
        
        self.validation_results = {
            'overall_score': round(overall_score, 2),
            'quality_grade': quality_grade,
            'dimension_scores': dimension_scores,
            'dimension_details': {
                'completeness': completeness_details,
                'consistency': consistency_details,
                'validity': validity_details,
                'uniqueness': uniqueness_details,
                'accuracy': accuracy_details
            },
            'validation_passed': overall_score >= 0.70,
            'total_rows': len(df),
            'total_columns': len(df.columns)
        }
        
        logger.info('Quality validation completed',
                   overall_score=round(overall_score, 2),
                   quality_grade=quality_grade,
                   validation_passed=overall_score >= 0.70)
        
        return self.validation_results
    
    def _validate_completeness(self, df: pd.DataFrame) -> Tuple[float, Dict[str, Any]]:
        
        total_cells = len(df) * len(df.columns)
        missing_cells = df.isna().sum().sum()
        filled_cells = total_cells - missing_cells
        
        completeness_score = filled_cells / total_cells if total_cells > 0 else 0.0
        
        column_completeness = {}
        for col in df.columns:
            col_missing = df[col].isna().sum()
            col_total = len(df)
            col_completeness = (col_total - col_missing) / col_total if col_total > 0 else 0.0
            column_completeness[col] = round(col_completeness, 2)
        
        incomplete_columns = [col for col, score in column_completeness.items() if score < 0.90]
        
        details = {
            'score': round(completeness_score, 2),
            'total_cells': total_cells,
            'filled_cells': filled_cells,
            'missing_cells': missing_cells,
            'missing_percentage': round((missing_cells / total_cells * 100), 2) if total_cells > 0 else 0,
            'columns_with_missing': len(incomplete_columns),
            'worst_columns': sorted(
                [(col, column_completeness[col]) for col in incomplete_columns],
                key=lambda x: x[1]
            )[:5]
        }
        
        logger.info('Completeness validation',
                   score=round(completeness_score, 2),
                   missing_percentage=details['missing_percentage'])
        
        return completeness_score, details
    
    def _validate_consistency(self, df: pd.DataFrame) -> Tuple[float, Dict[str, Any]]:
        
        consistency_checks = []
        
        for col in df.columns:
            if df[col].dtype == 'object':
                unique_values = df[col].dropna().unique()
                
                if len(unique_values) > 0:
                    value_lengths = [len(str(v)) for v in unique_values]
                    length_variance = np.var(value_lengths) if len(value_lengths) > 1 else 0
                    
                    max_length_diff = max(value_lengths) - min(value_lengths) if len(value_lengths) > 1 else 0
                    
                    col_consistency = 1.0 - min(max_length_diff / 100, 1.0)
                    consistency_checks.append(col_consistency)
        
        for col in df.select_dtypes(include=[np.number]).columns:
            if len(df[col].dropna()) > 0:
                values = df[col].dropna()
                
                q1 = values.quantile(0.25)
                q3 = values.quantile(0.75)
                iqr = q3 - q1
                
                if iqr > 0:
                    outliers = ((values < (q1 - 1.5 * iqr)) | (values > (q3 + 1.5 * iqr))).sum()
                    outlier_ratio = outliers / len(values)
                    col_consistency = 1.0 - min(outlier_ratio, 1.0)
                    consistency_checks.append(col_consistency)
        
        consistency_score = np.mean(consistency_checks) if consistency_checks else 1.0
        
        details = {
            'score': round(consistency_score, 2),
            'checks_performed': len(consistency_checks),
            'string_format_consistency': round(consistency_score, 2),
            'numeric_range_consistency': round(consistency_score, 2)
        }
        
        logger.info('Consistency validation',
                   score=round(consistency_score, 2),
                   checks=len(consistency_checks))
        
        return consistency_score, details
    
    def _validate_validity(
        self,
        df: pd.DataFrame,
        schema: Dict[str, Any] = None
    ) -> Tuple[float, Dict[str, Any]]:
        
        validity_checks = []
        invalid_values = {}
        
        for col in df.select_dtypes(include=[np.number]).columns:
            non_null_values = df[col].dropna()
            if len(non_null_values) > 0:
                valid_count = len(non_null_values[np.isfinite(non_null_values)])
                validity_ratio = valid_count / len(non_null_values)
                validity_checks.append(validity_ratio)
                
                if validity_ratio < 1.0:
                    invalid_values[col] = len(non_null_values) - valid_count
        
        for col in df.columns:
            if 'email' in col.lower():
                email_pattern = df[col].dropna().astype(str).str.contains(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', regex=True)
                if len(email_pattern) > 0:
                    validity_ratio = email_pattern.sum() / len(email_pattern)
                    validity_checks.append(validity_ratio)
                    
                    if validity_ratio < 1.0:
                        invalid_values[col] = len(email_pattern) - email_pattern.sum()
            
            elif 'phone' in col.lower():
                phone_pattern = df[col].dropna().astype(str).str.contains(r'[\d\-\(\)\+\s]{7,}', regex=True)
                if len(phone_pattern) > 0:
                    validity_ratio = phone_pattern.sum() / len(phone_pattern)
                    validity_checks.append(validity_ratio)
                    
                    if validity_ratio < 1.0:
                        invalid_values[col] = len(phone_pattern) - phone_pattern.sum()
        
        validity_score = np.mean(validity_checks) if validity_checks else 1.0
        
        details = {
            'score': round(validity_score, 2),
            'checks_performed': len(validity_checks),
            'columns_with_invalid_values': len(invalid_values),
            'invalid_value_counts': invalid_values
        }
        
        logger.info('Validity validation',
                   score=round(validity_score, 2),
                   invalid_columns=len(invalid_values))
        
        return validity_score, details
    
    def _validate_uniqueness(self, df: pd.DataFrame) -> Tuple[float, Dict[str, Any]]:
        
        total_duplicates = df.duplicated().sum()
        duplicate_ratio = total_duplicates / len(df) if len(df) > 0 else 0
        uniqueness_score = 1.0 - duplicate_ratio
        
        duplicate_columns = {}
        for col in df.columns:
            col_duplicates = df[col].duplicated().sum()
            if col_duplicates > 0:
                duplicate_columns[col] = col_duplicates
        
        details = {
            'score': round(uniqueness_score, 2),
            'total_duplicate_rows': int(total_duplicates),
            'duplicate_percentage': round(duplicate_ratio * 100, 2),
            'columns_with_duplicates': len(duplicate_columns),
            'top_duplicate_columns': sorted(
                duplicate_columns.items(),
                key=lambda x: x[1],
                reverse=True
            )[:5]
        }
        
        logger.info('Uniqueness validation',
                   score=round(uniqueness_score, 2),
                   duplicate_rows=int(total_duplicates))
        
        return uniqueness_score, details
    
    def _validate_accuracy(self, df: pd.DataFrame) -> Tuple[float, Dict[str, Any]]:
        
        accuracy_checks = []
        
        for col in df.select_dtypes(include=[np.number]).columns:
            non_null_values = df[col].dropna()
            if len(non_null_values) > 0:
                negative_count = (non_null_values < 0).sum()
                
                if 'id' in col.lower() or 'count' in col.lower() or 'quantity' in col.lower():
                    accuracy_ratio = 1.0 - (negative_count / len(non_null_values))
                    accuracy_checks.append(accuracy_ratio)
        
        for col in df.columns:
            if 'date' in col.lower():
                try:
                    dates = pd.to_datetime(df[col], errors='coerce')
                    valid_dates = dates.notna().sum()
                    accuracy_ratio = valid_dates / len(df[col].dropna()) if len(df[col].dropna()) > 0 else 1.0
                    accuracy_checks.append(accuracy_ratio)
                except:
                    pass
        
        accuracy_score = np.mean(accuracy_checks) if accuracy_checks else 0.95
        
        details = {
            'score': round(accuracy_score, 2),
            'checks_performed': len(accuracy_checks),
            'validation_method': 'rule_based'
        }
        
        logger.info('Accuracy validation',
                   score=round(accuracy_score, 2),
                   checks=len(accuracy_checks))
        
        return accuracy_score, details
    
    def _calculate_quality_grade(self, score: float) -> str:
        
        if score >= 0.95:
            return 'A+'
        elif score >= 0.90:
            return 'A'
        elif score >= 0.85:
            return 'A-'
        elif score >= 0.80:
            return 'B+'
        elif score >= 0.75:
            return 'B'
        elif score >= 0.70:
            return 'B-'
        elif score >= 0.65:
            return 'C+'
        elif score >= 0.60:
            return 'C'
        else:
            return 'D'
    
    def get_statistics(self) -> Dict[str, Any]:
        
        return {
            'overall_score': self.validation_results.get('overall_score', 0),
            'quality_grade': self.validation_results.get('quality_grade', 'N/A'),
            'validation_passed': self.validation_results.get('validation_passed', False),
            'dimensions_validated': len(self.quality_dimensions)
        }

