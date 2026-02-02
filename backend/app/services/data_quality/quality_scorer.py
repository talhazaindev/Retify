from typing import Any, Dict, List
import pandas as pd
import numpy as np
from app.core.logging import get_logger

logger = get_logger(__name__)


class QualityScorer:
    
    QUALITY_DIMENSIONS = {
        'completeness': {'weight': 0.25, 'threshold': 0.8},
        'accuracy': {'weight': 0.20, 'threshold': 0.9},
        'consistency': {'weight': 0.20, 'threshold': 0.85},
        'validity': {'weight': 0.15, 'threshold': 0.9},
        'uniqueness': {'weight': 0.10, 'threshold': 0.95},
        'timeliness': {'weight': 0.10, 'threshold': 0.8}
    }
    
    def calculate_quality_scores(self, df: pd.DataFrame, issues: List[Dict[str, Any]]) -> Dict[str, Any]:
        logger.info('Quality scoring: Starting multi-dimensional quality scoring',
                   rows=len(df),
                   columns=len(df.columns),
                   total_issues=len(issues))
        
        if df.empty:
            return self._empty_quality_scores()
        
        dimension_scores = {}
        
        completeness_score = self._calculate_completeness(df, issues)
        dimension_scores['completeness'] = completeness_score
        
        accuracy_score = self._calculate_accuracy(df, issues)
        dimension_scores['accuracy'] = accuracy_score
        
        consistency_score = self._calculate_consistency(df, issues)
        dimension_scores['consistency'] = consistency_score
        
        validity_score = self._calculate_validity(df, issues)
        dimension_scores['validity'] = validity_score
        
        uniqueness_score = self._calculate_uniqueness(df, issues)
        dimension_scores['uniqueness'] = uniqueness_score
        
        timeliness_score = self._calculate_timeliness(df, issues)
        dimension_scores['timeliness'] = timeliness_score
        
        overall_score = self._calculate_overall_score(dimension_scores)
        
        quality_grade = self._calculate_grade(overall_score)
        
        dimension_details = {}
        for dimension, score in dimension_scores.items():
            dimension_details[dimension] = {
                'score': float(score),
                'weight': self.QUALITY_DIMENSIONS[dimension]['weight'],
                'threshold': self.QUALITY_DIMENSIONS[dimension]['threshold'],
                'status': 'pass' if score >= self.QUALITY_DIMENSIONS[dimension]['threshold'] else 'fail',
                'contribution': float(score * self.QUALITY_DIMENSIONS[dimension]['weight'])
            }
        
        result = {
            'overall_score': float(overall_score),
            'overall_grade': quality_grade,
            'dimension_scores': dimension_scores,
            'dimension_details': dimension_details,
            'total_issues': len(issues),
            'issues_by_severity': self._count_issues_by_severity(issues),
            'recommendations': self._generate_recommendations(dimension_details, issues)
        }
        
        logger.info('Quality scoring: Completed',
                   overall_score=overall_score,
                   overall_grade=quality_grade,
                   dimension_scores=dimension_scores)
        
        return result
    
    def _empty_quality_scores(self) -> Dict[str, Any]:
        return {
            'overall_score': 0.0,
            'overall_grade': 'F',
            'dimension_scores': {dim: 0.0 for dim in self.QUALITY_DIMENSIONS.keys()},
            'dimension_details': {},
            'total_issues': 0,
            'issues_by_severity': {},
            'recommendations': []
        }
    
    def _calculate_completeness(self, df: pd.DataFrame, issues: List[Dict[str, Any]]) -> float:
        total_cells = len(df) * len(df.columns)
        if total_cells == 0:
            return 0.0
        
        non_null_cells = df.notna().sum().sum()
        base_completeness = non_null_cells / total_cells
        
        null_issues = [i for i in issues if 'null' in i.get('type', '').lower() or 'missing' in i.get('type', '').lower()]
        null_penalty = len(null_issues) * 0.05
        
        completeness_score = max(0.0, min(1.0, base_completeness - null_penalty))
        
        return float(completeness_score)
    
    def _calculate_accuracy(self, df: pd.DataFrame, issues: List[Dict[str, Any]]) -> float:
        accuracy_issues = [
            i for i in issues 
            if any(keyword in i.get('type', '').lower() for keyword in [
                'outlier', 'anomaly', 'incorrect', 'invalid', 'mismatch', 
                'violation', 'error', 'wrong'
            ])
        ]
        
        total_issues = len(issues)
        if total_issues == 0:
            return 1.0
        
        accuracy_penalty = len(accuracy_issues) / max(total_issues, 1) * 0.5
        
        accuracy_score = max(0.0, min(1.0, 1.0 - accuracy_penalty))
        
        return float(accuracy_score)
    
    def _calculate_consistency(self, df: pd.DataFrame, issues: List[Dict[str, Any]]) -> float:
        consistency_issues = [
            i for i in issues 
            if any(keyword in i.get('type', '').lower() for keyword in [
                'inconsistent', 'duplicate', 'conflict', 'mismatch', 
                'contradiction', 'variation'
            ])
        ]
        
        total_issues = len(issues)
        if total_issues == 0:
            return 1.0
        
        consistency_penalty = len(consistency_issues) / max(total_issues, 1) * 0.4
        
        consistency_score = max(0.0, min(1.0, 1.0 - consistency_penalty))
        
        return float(consistency_score)
    
    def _calculate_validity(self, df: pd.DataFrame, issues: List[Dict[str, Any]]) -> float:
        validity_issues = [
            i for i in issues 
            if any(keyword in i.get('type', '').lower() for keyword in [
                'invalid', 'violation', 'format', 'compliance', 
                'rule', 'constraint', 'taxonomy'
            ])
        ]
        
        total_issues = len(issues)
        if total_issues == 0:
            return 1.0
        
        validity_penalty = len(validity_issues) / max(total_issues, 1) * 0.3
        
        validity_score = max(0.0, min(1.0, 1.0 - validity_penalty))
        
        return float(validity_score)
    
    def _calculate_uniqueness(self, df: pd.DataFrame, issues: List[Dict[str, Any]]) -> float:
        duplicate_issues = [
            i for i in issues 
            if 'duplicate' in i.get('type', '').lower()
        ]
        
        total_rows = len(df)
        if total_rows == 0:
            return 0.0
        
        duplicate_count = sum(i.get('affected_count', 0) for i in duplicate_issues)
        duplicate_ratio = duplicate_count / total_rows if total_rows > 0 else 0.0
        
        uniqueness_score = max(0.0, min(1.0, 1.0 - duplicate_ratio))
        
        return float(uniqueness_score)
    
    def _calculate_timeliness(self, df: pd.DataFrame, issues: List[Dict[str, Any]]) -> float:
        date_columns = [
            col for col in df.columns 
            if any(keyword in col.lower() for keyword in ['date', 'time', 'timestamp', 'created', 'updated'])
        ]
        
        if not date_columns:
            return 1.0
        
        timeliness_issues = [
            i for i in issues 
            if any(keyword in i.get('type', '').lower() for keyword in [
                'future', 'past', 'date', 'time', 'timestamp', 'temporal'
            ])
        ]
        
        total_issues = len(issues)
        if total_issues == 0:
            return 1.0
        
        timeliness_penalty = len(timeliness_issues) / max(total_issues, 1) * 0.2
        
        timeliness_score = max(0.0, min(1.0, 1.0 - timeliness_penalty))
        
        return float(timeliness_score)
    
    def _calculate_overall_score(self, dimension_scores: Dict[str, float]) -> float:
        weighted_sum = 0.0
        total_weight = 0.0
        
        for dimension, score in dimension_scores.items():
            if dimension in self.QUALITY_DIMENSIONS:
                weight = self.QUALITY_DIMENSIONS[dimension]['weight']
                weighted_sum += score * weight
                total_weight += weight
        
        if total_weight == 0:
            return 0.0
        
        overall_score = weighted_sum / total_weight
        
        return float(overall_score)
    
    def _calculate_grade(self, score: float) -> str:
        if score >= 0.9:
            return 'A'
        elif score >= 0.8:
            return 'B'
        elif score >= 0.7:
            return 'C'
        elif score >= 0.6:
            return 'D'
        else:
            return 'F'
    
    def _count_issues_by_severity(self, issues: List[Dict[str, Any]]) -> Dict[str, int]:
        severity_counts = {'critical': 0, 'high': 0, 'medium': 0, 'low': 0}
        
        for issue in issues:
            severity = issue.get('severity', 'low').lower()
            if severity in severity_counts:
                severity_counts[severity] += 1
            else:
                severity_counts['low'] += 1
        
        return severity_counts
    
    def _generate_recommendations(self, dimension_details: Dict[str, Dict[str, Any]], issues: List[Dict[str, Any]]) -> List[str]:
        recommendations = []
        
        for dimension, details in dimension_details.items():
            if details['status'] == 'fail':
                if dimension == 'completeness':
                    recommendations.append(f"Improve data completeness (current: {details['score']:.1%}, target: {details['threshold']:.1%}) - address missing values")
                elif dimension == 'accuracy':
                    recommendations.append(f"Improve data accuracy (current: {details['score']:.1%}, target: {details['threshold']:.1%}) - fix outliers and anomalies")
                elif dimension == 'consistency':
                    recommendations.append(f"Improve data consistency (current: {details['score']:.1%}, target: {details['threshold']:.1%}) - resolve duplicates and inconsistencies")
                elif dimension == 'validity':
                    recommendations.append(f"Improve data validity (current: {details['score']:.1%}, target: {details['threshold']:.1%}) - fix format violations and constraint violations")
                elif dimension == 'uniqueness':
                    recommendations.append(f"Improve data uniqueness (current: {details['score']:.1%}, target: {details['threshold']:.1%}) - remove duplicate records")
                elif dimension == 'timeliness':
                    recommendations.append(f"Improve data timeliness (current: {details['score']:.1%}, target: {details['threshold']:.1%}) - fix temporal inconsistencies")
        
        high_severity_issues = [i for i in issues if i.get('severity', '').lower() in ['critical', 'high']]
        if high_severity_issues:
            recommendations.append(f"Address {len(high_severity_issues)} high-priority issues first")
        
        if not recommendations:
            recommendations.append("Data quality is good - maintain current standards")
        
        return recommendations

