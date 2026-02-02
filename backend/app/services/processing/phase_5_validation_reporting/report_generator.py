from typing import Dict, List, Any
from datetime import datetime
from pathlib import Path
import json
import numpy as np
import pandas as pd
from app.core.logging import get_logger

logger = get_logger(__name__)


def convert_numpy_types(obj):
    """Recursively convert numpy/pandas types to native Python types for JSON serialization."""
    if isinstance(obj, dict):
        return {key: convert_numpy_types(value) for key, value in obj.items()}
    elif isinstance(obj, list):
        return [convert_numpy_types(item) for item in obj]
    elif isinstance(obj, tuple):
        return tuple(convert_numpy_types(item) for item in obj)
    elif isinstance(obj, pd.DataFrame):
        return obj.to_dict('records')
    elif isinstance(obj, pd.Series):
        return obj.tolist()
    elif isinstance(obj, (np.integer, np.int64, np.int32)):
        return int(obj)
    elif isinstance(obj, (np.floating, np.float64, np.float32)):
        return float(obj)
    elif isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif obj is None or (not isinstance(obj, (pd.DataFrame, pd.Series)) and pd.isna(obj)):
        return None
    elif hasattr(obj, 'model_dump'):
        return convert_numpy_types(obj.model_dump())
    elif hasattr(obj, 'dict'):
        return convert_numpy_types(obj.dict())
    elif hasattr(obj, '__dict__') and not isinstance(obj, type):
        return convert_numpy_types(vars(obj))
    else:
        return obj


class ReportGenerator:
    
    def __init__(self):
        self.report_dir = Path('data/reports')
        self.report_dir.mkdir(parents=True, exist_ok=True)
        self.generated_reports = []
    
    def generate_reports(
        self,
        job_ids: List[int],
        validation_results: Dict[str, Any],
        metrics_results: Dict[str, Any],
        processing_summary: Dict[str, Any]
    ) -> Dict[str, Any]:
        
        logger.info('Phase 5.3: Generating quality reports',
                   job_count=len(job_ids))
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        job_ids_str = '_'.join(map(str, job_ids))
        
        summary_report = self._generate_summary_report(
            job_ids,
            validation_results,
            metrics_results,
            processing_summary,
            timestamp
        )
        
        detailed_report = self._generate_detailed_report(
            job_ids,
            validation_results,
            metrics_results,
            processing_summary,
            timestamp
        )
        
        json_report = self._generate_json_report(
            job_ids,
            validation_results,
            metrics_results,
            processing_summary,
            timestamp
        )
        
        logger.info('Reports generated',
                   report_count=len(self.generated_reports))
        
        return {
            'summary_report': summary_report,
            'detailed_report': detailed_report,
            'json_report': json_report,
            'generated_reports': self.generated_reports
        }
    
    def _generate_summary_report(
        self,
        job_ids: List[int],
        validation_results: Dict[str, Any],
        metrics_results: Dict[str, Any],
        processing_summary: Dict[str, Any],
        timestamp: str
    ) -> Dict[str, Any]:
        
        job_ids_str = '_'.join(map(str, job_ids))
        filename = f"quality_summary_jobs_{job_ids_str}_{timestamp}.txt"
        filepath = self.report_dir / filename
        
        report_lines = []
        report_lines.append("=" * 80)
        report_lines.append("DATA QUALITY PROCESSING - SUMMARY REPORT")
        report_lines.append("=" * 80)
        report_lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report_lines.append(f"Job IDs: {', '.join(map(str, job_ids))}")
        report_lines.append("")
        
        report_lines.append("-" * 80)
        report_lines.append("OVERALL QUALITY ASSESSMENT")
        report_lines.append("-" * 80)
        report_lines.append(f"Quality Score: {validation_results.get('overall_score', 0)}/1.00")
        report_lines.append(f"Quality Grade: {validation_results.get('quality_grade', 'N/A')}")
        report_lines.append(f"Validation Status: {'PASSED ✓' if validation_results.get('validation_passed') else 'NEEDS IMPROVEMENT'}")
        report_lines.append("")
        
        report_lines.append("-" * 80)
        report_lines.append("QUALITY DIMENSIONS")
        report_lines.append("-" * 80)
        dimension_scores = validation_results.get('dimension_scores', {})
        for dimension, score in dimension_scores.items():
            report_lines.append(f"{dimension.capitalize():20s}: {score:.2f}/1.00")
        report_lines.append("")
        
        report_lines.append("-" * 80)
        report_lines.append("BEFORE vs AFTER COMPARISON")
        report_lines.append("-" * 80)
        before = metrics_results.get('before', {})
        after = metrics_results.get('after', {})
        improvements = metrics_results.get('improvements', {})
        
        report_lines.append(f"Datasets Processed: {before.get('total_datasets', 0)} → 1 (Unified)")
        report_lines.append(f"Total Rows: {before.get('total_rows', 0)} → {after.get('total_rows', 0)}")
        report_lines.append(f"Total Columns: {before.get('unique_columns', 0)} → {after.get('total_columns', 0)}")
        report_lines.append(f"Missing Values: {before.get('missing_values', 0)} → {after.get('missing_values', 0)} (-{improvements.get('missing_values_reduced', 0)})")
        report_lines.append(f"Duplicate Rows: {before.get('duplicate_rows', 0)} → {after.get('duplicate_rows', 0)} (-{improvements.get('duplicate_rows_removed', 0)})")
        report_lines.append(f"Quality Score: {before.get('data_quality_score', 0):.2f} → {after.get('data_quality_score', 0):.2f} (+{improvements.get('quality_improvement', 0):.2f})")
        report_lines.append("")
        
        report_lines.append("-" * 80)
        report_lines.append("IMPROVEMENTS ACHIEVED")
        report_lines.append("-" * 80)
        report_lines.append(f"Quality Improvement: {improvements.get('quality_improvement_percentage', 0):.1f}%")
        report_lines.append(f"Completeness Improvement: {improvements.get('completeness_improvement', 0):.1f}%")
        report_lines.append(f"Missing Values Reduced: {improvements.get('missing_reduction_percentage', 0):.1f}%")
        report_lines.append(f"Duplicates Removed: {improvements.get('duplicate_reduction_percentage', 0):.1f}%")
        report_lines.append(f"Total Fixes Applied: {improvements.get('total_fixes_applied', 0)}")
        report_lines.append("")
        
        report_lines.append("-" * 80)
        report_lines.append("PROCESSING SUMMARY")
        report_lines.append("-" * 80)
        if processing_summary:
            for phase, stats in processing_summary.items():
                if isinstance(stats, dict) and 'total_fixes' in stats:
                    report_lines.append(f"{phase}: {stats.get('total_fixes', 0)} fixes applied")
        report_lines.append("")
        
        report_lines.append("=" * 80)
        report_lines.append("END OF SUMMARY REPORT")
        report_lines.append("=" * 80)
        
        report_content = "\n".join(report_lines)
        
        try:
            with open(filepath, 'w') as f:
                f.write(report_content)
            
            file_size = filepath.stat().st_size
            
            self.generated_reports.append({
                'type': 'summary',
                'filename': filename,
                'filepath': str(filepath),
                'size_bytes': file_size
            })
            
            logger.info('Summary report generated',
                       filename=filename,
                       size_bytes=file_size)
            
            return {
                'success': True,
                'filename': filename,
                'filepath': str(filepath),
                'content': report_content
            }
        
        except Exception as e:
            logger.error('Summary report generation failed',
                        filename=filename,
                        error=str(e))
            return {
                'success': False,
                'error': str(e)
            }
    
    def _generate_detailed_report(
        self,
        job_ids: List[int],
        validation_results: Dict[str, Any],
        metrics_results: Dict[str, Any],
        processing_summary: Dict[str, Any],
        timestamp: str
    ) -> Dict[str, Any]:
        
        job_ids_str = '_'.join(map(str, job_ids))
        filename = f"quality_detailed_jobs_{job_ids_str}_{timestamp}.txt"
        filepath = self.report_dir / filename
        
        report_lines = []
        report_lines.append("=" * 80)
        report_lines.append("DATA QUALITY PROCESSING - DETAILED REPORT")
        report_lines.append("=" * 80)
        report_lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report_lines.append(f"Job IDs: {', '.join(map(str, job_ids))}")
        report_lines.append("")
        
        report_lines.append("-" * 80)
        report_lines.append("COMPLETENESS DETAILS")
        report_lines.append("-" * 80)
        completeness = validation_results.get('dimension_details', {}).get('completeness', {})
        report_lines.append(f"Score: {completeness.get('score', 0):.2f}/1.00")
        report_lines.append(f"Total Cells: {completeness.get('total_cells', 0)}")
        report_lines.append(f"Filled Cells: {completeness.get('filled_cells', 0)}")
        report_lines.append(f"Missing Cells: {completeness.get('missing_cells', 0)}")
        report_lines.append(f"Missing Percentage: {completeness.get('missing_percentage', 0):.2f}%")
        report_lines.append(f"Columns with Missing Values: {completeness.get('columns_with_missing', 0)}")
        
        worst_columns = completeness.get('worst_columns', [])
        if worst_columns:
            report_lines.append("\nColumns with Most Missing Values:")
            for col, score in worst_columns[:5]:
                report_lines.append(f"  - {col}: {score:.2f} completeness")
        report_lines.append("")
        
        report_lines.append("-" * 80)
        report_lines.append("CONSISTENCY DETAILS")
        report_lines.append("-" * 80)
        consistency = validation_results.get('dimension_details', {}).get('consistency', {})
        report_lines.append(f"Score: {consistency.get('score', 0):.2f}/1.00")
        report_lines.append(f"Checks Performed: {consistency.get('checks_performed', 0)}")
        report_lines.append(f"String Format Consistency: {consistency.get('string_format_consistency', 0):.2f}")
        report_lines.append(f"Numeric Range Consistency: {consistency.get('numeric_range_consistency', 0):.2f}")
        report_lines.append("")
        
        report_lines.append("-" * 80)
        report_lines.append("VALIDITY DETAILS")
        report_lines.append("-" * 80)
        validity = validation_results.get('dimension_details', {}).get('validity', {})
        report_lines.append(f"Score: {validity.get('score', 0):.2f}/1.00")
        report_lines.append(f"Checks Performed: {validity.get('checks_performed', 0)}")
        report_lines.append(f"Columns with Invalid Values: {validity.get('columns_with_invalid_values', 0)}")
        
        invalid_counts = validity.get('invalid_value_counts', {})
        if invalid_counts:
            report_lines.append("\nColumns with Invalid Values:")
            for col, count in list(invalid_counts.items())[:5]:
                report_lines.append(f"  - {col}: {count} invalid values")
        report_lines.append("")
        
        report_lines.append("-" * 80)
        report_lines.append("UNIQUENESS DETAILS")
        report_lines.append("-" * 80)
        uniqueness = validation_results.get('dimension_details', {}).get('uniqueness', {})
        report_lines.append(f"Score: {uniqueness.get('score', 0):.2f}/1.00")
        report_lines.append(f"Total Duplicate Rows: {uniqueness.get('total_duplicate_rows', 0)}")
        report_lines.append(f"Duplicate Percentage: {uniqueness.get('duplicate_percentage', 0):.2f}%")
        report_lines.append(f"Columns with Duplicates: {uniqueness.get('columns_with_duplicates', 0)}")
        
        top_dups = uniqueness.get('top_duplicate_columns', [])
        if top_dups:
            report_lines.append("\nColumns with Most Duplicates:")
            for col, count in top_dups[:5]:
                report_lines.append(f"  - {col}: {count} duplicates")
        report_lines.append("")
        
        report_lines.append("-" * 80)
        report_lines.append("ACCURACY DETAILS")
        report_lines.append("-" * 80)
        accuracy = validation_results.get('dimension_details', {}).get('accuracy', {})
        report_lines.append(f"Score: {accuracy.get('score', 0):.2f}/1.00")
        report_lines.append(f"Checks Performed: {accuracy.get('checks_performed', 0)}")
        report_lines.append(f"Validation Method: {accuracy.get('validation_method', 'N/A')}")
        report_lines.append("")
        
        report_lines.append("=" * 80)
        report_lines.append("END OF DETAILED REPORT")
        report_lines.append("=" * 80)
        
        report_content = "\n".join(report_lines)
        
        try:
            with open(filepath, 'w') as f:
                f.write(report_content)
            
            file_size = filepath.stat().st_size
            
            self.generated_reports.append({
                'type': 'detailed',
                'filename': filename,
                'filepath': str(filepath),
                'size_bytes': file_size
            })
            
            logger.info('Detailed report generated',
                       filename=filename,
                       size_bytes=file_size)
            
            return {
                'success': True,
                'filename': filename,
                'filepath': str(filepath)
            }
        
        except Exception as e:
            logger.error('Detailed report generation failed',
                        filename=filename,
                        error=str(e))
            return {
                'success': False,
                'error': str(e)
            }
    
    def _generate_json_report(
        self,
        job_ids: List[int],
        validation_results: Dict[str, Any],
        metrics_results: Dict[str, Any],
        processing_summary: Dict[str, Any],
        timestamp: str
    ) -> Dict[str, Any]:
        
        job_ids_str = '_'.join(map(str, job_ids))
        filename = f"quality_report_jobs_{job_ids_str}_{timestamp}.json"
        filepath = self.report_dir / filename
        
        report_data = {
            'metadata': {
                'generated_at': datetime.now().isoformat(),
                'job_ids': job_ids,
                'report_version': '1.0'
            },
            'validation_results': validation_results,
            'metrics_results': metrics_results,
            'processing_summary': processing_summary
        }
        
        report_data = convert_numpy_types(report_data)
        
        try:
            with open(filepath, 'w') as f:
                json.dump(report_data, f, indent=2)
            
            file_size = filepath.stat().st_size
            
            self.generated_reports.append({
                'type': 'json',
                'filename': filename,
                'filepath': str(filepath),
                'size_bytes': file_size
            })
            
            logger.info('JSON report generated',
                       filename=filename,
                       size_bytes=file_size)
            
            return {
                'success': True,
                'filename': filename,
                'filepath': str(filepath)
            }
        
        except Exception as e:
            logger.error('JSON report generation failed',
                        filename=filename,
                        error=str(e))
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_statistics(self) -> Dict[str, Any]:
        
        return {
            'total_reports_generated': len(self.generated_reports),
            'report_types': list(set(r['type'] for r in self.generated_reports)),
            'report_directory': str(self.report_dir)
        }

