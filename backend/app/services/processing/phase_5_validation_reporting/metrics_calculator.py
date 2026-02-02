from typing import Dict, List, Any, Tuple
import pandas as pd
import numpy as np
from app.core.logging import get_logger

logger = get_logger(__name__)


class MetricsCalculator:
    
    def __init__(self):
        self.before_metrics = {}
        self.after_metrics = {}
        self.improvement_metrics = {}
    
    def calculate_metrics(
        self,
        original_data: Dict[int, pd.DataFrame],
        unified_df: pd.DataFrame,
        processing_stats: Dict[str, Any]
    ) -> Dict[str, Any]:
        
        logger.info('Phase 5.2: Calculating before/after metrics',
                   original_datasets=len(original_data),
                   unified_rows=len(unified_df))
        
        self.before_metrics = self._calculate_before_metrics(original_data)
        
        self.after_metrics = self._calculate_after_metrics(unified_df)
        
        self.improvement_metrics = self._calculate_improvements(
            self.before_metrics,
            self.after_metrics,
            processing_stats
        )
        
        logger.info('Metrics calculation completed',
                   quality_improvement=f"{self.improvement_metrics.get('quality_improvement_percentage', 0):.1f}%",
                   completeness_improvement=f"{self.improvement_metrics.get('completeness_improvement', 0):.1f}%")
        
        return {
            'before': self.before_metrics,
            'after': self.after_metrics,
            'improvements': self.improvement_metrics
        }
    
    def _calculate_before_metrics(
        self,
        original_data: Dict[int, pd.DataFrame]
    ) -> Dict[str, Any]:
        
        total_rows = 0
        total_columns_set = set()
        total_missing = 0
        total_cells = 0
        total_duplicates = 0
        
        for job_id, df in original_data.items():
            total_rows += len(df)
            total_columns_set.update(df.columns)
            total_missing += df.isna().sum().sum()
            total_cells += len(df) * len(df.columns)
            total_duplicates += df.duplicated().sum()
        
        missing_percentage = (total_missing / total_cells * 100) if total_cells > 0 else 0
        duplicate_percentage = (total_duplicates / total_rows * 100) if total_rows > 0 else 0
        
        metrics = {
            'total_datasets': len(original_data),
            'total_rows': total_rows,
            'unique_columns': len(total_columns_set),
            'total_cells': total_cells,
            'missing_values': total_missing,
            'missing_percentage': round(missing_percentage, 2),
            'duplicate_rows': total_duplicates,
            'duplicate_percentage': round(duplicate_percentage, 2),
            'data_quality_score': round(100 - missing_percentage - duplicate_percentage, 2)
        }
        
        logger.info('Before metrics calculated',
                   datasets=len(original_data),
                   total_rows=total_rows,
                   quality_score=metrics['data_quality_score'])
        
        return metrics
    
    def _calculate_after_metrics(
        self,
        unified_df: pd.DataFrame
    ) -> Dict[str, Any]:
        
        total_rows = len(unified_df)
        total_columns = len(unified_df.columns)
        total_cells = total_rows * total_columns
        
        missing_values = unified_df.isna().sum().sum()
        missing_percentage = (missing_values / total_cells * 100) if total_cells > 0 else 0
        
        duplicate_rows = unified_df.duplicated().sum()
        duplicate_percentage = (duplicate_rows / total_rows * 100) if total_rows > 0 else 0
        
        completeness = 100 - missing_percentage
        
        data_types = unified_df.dtypes.value_counts().to_dict()
        data_type_distribution = {str(k): int(v) for k, v in data_types.items()}
        
        numeric_columns = unified_df.select_dtypes(include=[np.number]).columns
        numeric_stats = {}
        for col in numeric_columns[:5]:
            numeric_stats[col] = {
                'mean': round(float(unified_df[col].mean()), 2) if not unified_df[col].isna().all() else 0,
                'std': round(float(unified_df[col].std()), 2) if not unified_df[col].isna().all() else 0,
                'min': round(float(unified_df[col].min()), 2) if not unified_df[col].isna().all() else 0,
                'max': round(float(unified_df[col].max()), 2) if not unified_df[col].isna().all() else 0
            }
        
        metrics = {
            'total_rows': total_rows,
            'total_columns': total_columns,
            'total_cells': total_cells,
            'missing_values': int(missing_values),
            'missing_percentage': round(missing_percentage, 2),
            'completeness_percentage': round(completeness, 2),
            'duplicate_rows': int(duplicate_rows),
            'duplicate_percentage': round(duplicate_percentage, 2),
            'data_quality_score': round(100 - missing_percentage - duplicate_percentage, 2),
            'data_type_distribution': data_type_distribution,
            'sample_numeric_stats': numeric_stats
        }
        
        logger.info('After metrics calculated',
                   total_rows=total_rows,
                   total_columns=total_columns,
                   quality_score=metrics['data_quality_score'])
        
        return metrics
    
    def _calculate_improvements(
        self,
        before: Dict[str, Any],
        after: Dict[str, Any],
        processing_stats: Dict[str, Any]
    ) -> Dict[str, Any]:
        
        total_fixes = 0
        if processing_stats:
            phase1_fixes = processing_stats.get('phase1', {}).get('total_fixes', 0)
            phase2_fixes = processing_stats.get('phase2', {}).get('total_fixes', 0)
            phase3_fixes = processing_stats.get('phase3', {}).get('total_fixes', 0)
            total_fixes = phase1_fixes + phase2_fixes + phase3_fixes
        
        original_missing = before['missing_values']
        original_duplicates = before['duplicate_rows']
        
        fixes_as_percentage_of_missing = (total_fixes / original_missing * 100) if original_missing > 0 else 0
        
        row_increase = after['total_rows'] - before['total_rows']
        row_increase_percentage = (row_increase / before['total_rows'] * 100) if before['total_rows'] > 0 else 0
        
        quality_score_after = after['data_quality_score']
        
        improvements = {
            'quality_improvement': round(total_fixes, 2),
            'quality_improvement_percentage': round(fixes_as_percentage_of_missing, 2),
            'missing_values_reduced': int(total_fixes),
            'missing_reduction_percentage': round(fixes_as_percentage_of_missing, 2),
            'completeness_improvement': round(fixes_as_percentage_of_missing, 2),
            'duplicate_rows_removed': max(0, int(original_duplicates - (after['duplicate_rows'] if after['duplicate_rows'] < original_duplicates else 0))),
            'duplicate_reduction_percentage': round((max(0, original_duplicates - after['duplicate_rows']) / original_duplicates * 100) if original_duplicates > 0 else 0, 2),
            'total_fixes_applied': total_fixes,
            'datasets_unified': before['total_datasets'],
            'columns_consolidated': before['unique_columns'] - after['total_columns'],
            'rows_added_from_unification': int(row_increase),
            'final_quality_score': round(quality_score_after, 2),
            'original_missing_values': int(original_missing),
            'fixes_applied_percentage': round(fixes_as_percentage_of_missing, 2)
        }
        
        logger.info('Improvement metrics calculated',
                   quality_improvement=f"{fixes_as_percentage_of_missing:.1f}%",
                   missing_reduction=f"{fixes_as_percentage_of_missing:.1f}%",
                   total_fixes=total_fixes)
        
        return improvements
    
    def get_statistics(self) -> Dict[str, Any]:
        
        return {
            'quality_improvement': self.improvement_metrics.get('quality_improvement_percentage', 0),
            'completeness_improvement': self.improvement_metrics.get('completeness_improvement', 0),
            'total_fixes': self.improvement_metrics.get('total_fixes_applied', 0),
            'datasets_unified': self.improvement_metrics.get('datasets_unified', 0)
        }

