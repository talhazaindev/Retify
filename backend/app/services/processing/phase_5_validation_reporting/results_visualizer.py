from typing import Dict, List, Any
import pandas as pd
import numpy as np
from app.core.logging import get_logger

logger = get_logger(__name__)


class ResultsVisualizer:
    
    def __init__(self):
        self.visualization_data = {}
    
    def prepare_visualization_data(
        self,
        validation_results: Dict[str, Any],
        metrics_results: Dict[str, Any],
        processing_summary: Dict[str, Any]
    ) -> Dict[str, Any]:
        
        logger.info('Phase 5.4: Preparing visualization data')
        
        quality_dimensions_chart = self._prepare_quality_dimensions_chart(validation_results)
        
        before_after_comparison = self._prepare_before_after_comparison(metrics_results)
        
        improvements_chart = self._prepare_improvements_chart(metrics_results)
        
        processing_phases_chart = self._prepare_processing_phases_chart(processing_summary)
        
        quality_score_gauge = self._prepare_quality_score_gauge(validation_results)
        
        self.visualization_data = {
            'quality_dimensions_chart': quality_dimensions_chart,
            'before_after_comparison': before_after_comparison,
            'improvements_chart': improvements_chart,
            'processing_phases_chart': processing_phases_chart,
            'quality_score_gauge': quality_score_gauge
        }
        
        logger.info('Visualization data prepared',
                   chart_count=len(self.visualization_data))
        
        return self.visualization_data
    
    def _prepare_quality_dimensions_chart(
        self,
        validation_results: Dict[str, Any]
    ) -> Dict[str, Any]:
        
        dimension_scores = validation_results.get('dimension_scores', {})
        
        labels = [dim.capitalize() for dim in dimension_scores.keys()]
        values = [round(score * 100, 1) for score in dimension_scores.values()]
        
        chart_data = {
            'type': 'radar',
            'title': 'Quality Dimensions Assessment',
            'labels': labels,
            'datasets': [{
                'label': 'Quality Score (%)',
                'data': values,
                'backgroundColor': 'rgba(54, 162, 235, 0.2)',
                'borderColor': 'rgba(54, 162, 235, 1)',
                'borderWidth': 2
            }],
            'options': {
                'scale': {
                    'min': 0,
                    'max': 100
                }
            }
        }
        
        return chart_data
    
    def _prepare_before_after_comparison(
        self,
        metrics_results: Dict[str, Any]
    ) -> Dict[str, Any]:
        
        before = metrics_results.get('before', {})
        after = metrics_results.get('after', {})
        
        metrics = ['Missing Values', 'Duplicate Rows', 'Quality Score']
        before_values = [
            before.get('missing_values', 0),
            before.get('duplicate_rows', 0),
            before.get('data_quality_score', 0)
        ]
        after_values = [
            after.get('missing_values', 0),
            after.get('duplicate_rows', 0),
            after.get('data_quality_score', 0)
        ]
        
        chart_data = {
            'type': 'bar',
            'title': 'Before vs After Comparison',
            'labels': metrics,
            'datasets': [
                {
                    'label': 'Before Processing',
                    'data': before_values,
                    'backgroundColor': 'rgba(255, 99, 132, 0.5)',
                    'borderColor': 'rgba(255, 99, 132, 1)',
                    'borderWidth': 1
                },
                {
                    'label': 'After Processing',
                    'data': after_values,
                    'backgroundColor': 'rgba(75, 192, 192, 0.5)',
                    'borderColor': 'rgba(75, 192, 192, 1)',
                    'borderWidth': 1
                }
            ]
        }
        
        return chart_data
    
    def _prepare_improvements_chart(
        self,
        metrics_results: Dict[str, Any]
    ) -> Dict[str, Any]:
        
        improvements = metrics_results.get('improvements', {})
        
        labels = [
            'Quality Improvement',
            'Completeness Improvement',
            'Missing Reduction',
            'Duplicate Reduction'
        ]
        
        values = [
            improvements.get('quality_improvement_percentage', 0),
            improvements.get('completeness_improvement', 0),
            improvements.get('missing_reduction_percentage', 0),
            improvements.get('duplicate_reduction_percentage', 0)
        ]
        
        chart_data = {
            'type': 'horizontalBar',
            'title': 'Improvements Achieved (%)',
            'labels': labels,
            'datasets': [{
                'label': 'Improvement Percentage',
                'data': values,
                'backgroundColor': [
                    'rgba(75, 192, 192, 0.6)',
                    'rgba(54, 162, 235, 0.6)',
                    'rgba(255, 206, 86, 0.6)',
                    'rgba(153, 102, 255, 0.6)'
                ],
                'borderColor': [
                    'rgba(75, 192, 192, 1)',
                    'rgba(54, 162, 235, 1)',
                    'rgba(255, 206, 86, 1)',
                    'rgba(153, 102, 255, 1)'
                ],
                'borderWidth': 1
            }]
        }
        
        return chart_data
    
    def _prepare_processing_phases_chart(
        self,
        processing_summary: Dict[str, Any]
    ) -> Dict[str, Any]:
        
        phases = []
        fixes = []
        
        for phase_name, phase_data in processing_summary.items():
            if isinstance(phase_data, dict):
                total_fixes = 0
                
                if 'total_fixes' in phase_data:
                    total_fixes = phase_data['total_fixes']
                elif 'statistics' in phase_data:
                    stats = phase_data['statistics']
                    if isinstance(stats, dict):
                        for component_stats in stats.values():
                            if isinstance(component_stats, dict) and 'total_fixes' in component_stats:
                                total_fixes += component_stats['total_fixes']
                
                if total_fixes > 0:
                    phases.append(phase_name.replace('_', ' ').title())
                    fixes.append(total_fixes)
        
        chart_data = {
            'type': 'pie',
            'title': 'Fixes by Processing Phase',
            'labels': phases,
            'datasets': [{
                'data': fixes,
                'backgroundColor': [
                    'rgba(255, 99, 132, 0.6)',
                    'rgba(54, 162, 235, 0.6)',
                    'rgba(255, 206, 86, 0.6)',
                    'rgba(75, 192, 192, 0.6)',
                    'rgba(153, 102, 255, 0.6)'
                ],
                'borderColor': [
                    'rgba(255, 99, 132, 1)',
                    'rgba(54, 162, 235, 1)',
                    'rgba(255, 206, 86, 1)',
                    'rgba(75, 192, 192, 1)',
                    'rgba(153, 102, 255, 1)'
                ],
                'borderWidth': 1
            }]
        }
        
        return chart_data
    
    def _prepare_quality_score_gauge(
        self,
        validation_results: Dict[str, Any]
    ) -> Dict[str, Any]:
        
        overall_score = validation_results.get('overall_score', 0)
        quality_grade = validation_results.get('quality_grade', 'N/A')
        
        gauge_data = {
            'type': 'gauge',
            'title': 'Overall Quality Score',
            'value': round(overall_score * 100, 1),
            'max': 100,
            'grade': quality_grade,
            'thresholds': [
                {'value': 60, 'color': 'red', 'label': 'Poor'},
                {'value': 70, 'color': 'orange', 'label': 'Fair'},
                {'value': 80, 'color': 'yellow', 'label': 'Good'},
                {'value': 90, 'color': 'lightgreen', 'label': 'Very Good'},
                {'value': 100, 'color': 'green', 'label': 'Excellent'}
            ]
        }
        
        return gauge_data
    
    def get_statistics(self) -> Dict[str, Any]:
        
        return {
            'total_charts_prepared': len(self.visualization_data),
            'chart_types': list(self.visualization_data.keys())
        }

