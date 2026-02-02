from typing import Any, Dict, List, Set, Tuple
import pandas as pd
import numpy as np
from itertools import combinations
from app.core.logging import get_logger

logger = get_logger(__name__)


class ConstraintDiscovery:
    
    def __init__(self):
        self.min_support = 0.8
        self.max_columns_to_check = 10
    
    def discover_constraints(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        issues = []
        logger.info('Constraint discovery: Starting constraint discovery', 
                   rows=len(df), 
                   columns=len(df.columns))
        
        if df.empty or len(df.columns) < 2:
            return issues
        
        try:
            functional_dependencies = self._discover_functional_dependencies(df)
            issues.extend(functional_dependencies)
            
            conditional_dependencies = self._discover_conditional_dependencies(df)
            issues.extend(conditional_dependencies)
            
            denial_constraints = self._discover_denial_constraints(df)
            issues.extend(denial_constraints)
            
            logger.info('Constraint discovery: Completed', 
                       total_constraints=len(issues),
                       fds=len(functional_dependencies),
                       cfds=len(conditional_dependencies),
                       dcs=len(denial_constraints))
        except Exception as e:
            logger.warning('Constraint discovery failed, continuing without constraints', error=str(e))
        
        return issues
    
    def _discover_functional_dependencies(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        issues = []
        columns_to_check = list(df.columns[:self.max_columns_to_check])
        
        if len(columns_to_check) < 2:
            return issues
        
        logger.info('Constraint discovery: Discovering functional dependencies', 
                   columns_to_check=len(columns_to_check))
        
        for i, col1 in enumerate(columns_to_check):
            for col2 in columns_to_check[i + 1:]:
                try:
                    if df[col1].dtype == 'object' and df[col2].dtype == 'object':
                        fd_score = self._calculate_fd_score(df, col1, col2)
                        if fd_score >= self.min_support:
                            issues.append({
                                'type': 'constraint_functional_dependency',
                                'subtype': 'functional_dependency',
                                'severity': 'low',
                                'message': f'Functional dependency detected: {col1} → {col2} (confidence: {fd_score:.2%})',
                                'left_hand_side': col1,
                                'right_hand_side': col2,
                                'confidence': float(fd_score),
                                'support': float(fd_score),
                                'violations': int(len(df) * (1 - fd_score))
                            })
                            
                            reverse_fd_score = self._calculate_fd_score(df, col2, col1)
                            if reverse_fd_score >= self.min_support:
                                issues.append({
                                    'type': 'constraint_functional_dependency',
                                    'subtype': 'bidirectional_dependency',
                                    'severity': 'low',
                                    'message': f'Bidirectional dependency detected: {col1} ↔ {col2} (confidence: {fd_score:.2%})',
                                    'left_hand_side': col1,
                                    'right_hand_side': col2,
                                    'confidence': float(min(fd_score, reverse_fd_score)),
                                    'support': float(fd_score),
                                    'violations': int(len(df) * (1 - min(fd_score, reverse_fd_score)))
                                })
                except Exception as e:
                    logger.debug('Failed to check FD', col1=col1, col2=col2, error=str(e))
                    continue
        
        return issues
    
    def _calculate_fd_score(self, df: pd.DataFrame, lhs: str, rhs: str) -> float:
        try:
            grouped = df.groupby(lhs)[rhs].nunique()
            total_groups = len(grouped)
            if total_groups == 0:
                return 0.0
            
            unique_rhs_per_lhs = grouped
            consistent_groups = (unique_rhs_per_lhs == 1).sum()
            consistency_ratio = consistent_groups / total_groups if total_groups > 0 else 0.0
            
            return float(consistency_ratio)
        except Exception as e:
            logger.debug('FD score calculation failed', lhs=lhs, rhs=rhs, error=str(e))
            return 0.0
    
    def _discover_conditional_dependencies(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        issues = []
        columns_to_check = list(df.columns[:self.max_columns_to_check])
        
        if len(columns_to_check) < 3:
            return issues
        
        logger.info('Constraint discovery: Discovering conditional functional dependencies',
                   columns_to_check=len(columns_to_check))
        
        for i, condition_col in enumerate(columns_to_check):
            if df[condition_col].dtype != 'object':
                continue
            
            for j, lhs_col in enumerate(columns_to_check):
                if i == j:
                    continue
                for k, rhs_col in enumerate(columns_to_check):
                    if k == i or k == j:
                        continue
                    
                    try:
                        cfd_score = self._calculate_cfd_score(df, condition_col, lhs_col, rhs_col)
                        if cfd_score >= self.min_support:
                            unique_conditions = df[condition_col].nunique()
                            if unique_conditions > 1 and unique_conditions < len(df) * 0.5:
                                issues.append({
                                    'type': 'constraint_conditional_dependency',
                                    'subtype': 'conditional_functional_dependency',
                                    'severity': 'low',
                                    'message': f'Conditional dependency: {condition_col}={{{df[condition_col].unique()[:3].tolist()}}} → ({lhs_col} → {rhs_col}) (confidence: {cfd_score:.2%})',
                                    'condition_column': condition_col,
                                    'left_hand_side': lhs_col,
                                    'right_hand_side': rhs_col,
                                    'confidence': float(cfd_score),
                                    'support': float(cfd_score),
                                    'condition_values': df[condition_col].unique()[:5].tolist()
                                })
                    except Exception as e:
                        logger.debug('Failed to check CFD', 
                                   condition=condition_col, 
                                   lhs=lhs_col, 
                                   rhs=rhs_col, 
                                   error=str(e))
                        continue
        
        return issues
    
    def _calculate_cfd_score(self, df: pd.DataFrame, condition_col: str, lhs: str, rhs: str) -> float:
        try:
            grouped = df.groupby([condition_col, lhs])[rhs].nunique()
            total_groups = len(grouped)
            if total_groups == 0:
                return 0.0
            
            consistent_groups = (grouped == 1).sum()
            consistency_ratio = consistent_groups / total_groups if total_groups > 0 else 0.0
            
            return float(consistency_ratio)
        except Exception as e:
            logger.debug('CFD score calculation failed', 
                        condition=condition_col, 
                        lhs=lhs, 
                        rhs=rhs, 
                        error=str(e))
            return 0.0
    
    def _discover_denial_constraints(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        issues = []
        numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()[:self.max_columns_to_check]
        
        if len(numeric_cols) < 2:
            return issues
        
        logger.info('Constraint discovery: Discovering denial constraints',
                   numeric_columns=len(numeric_cols))
        
        for i, col1 in enumerate(numeric_cols):
            for col2 in numeric_cols[i + 1:]:
                try:
                    violations = self._check_denial_constraints(df, col1, col2)
                    if violations:
                        issues.extend(violations)
                except Exception as e:
                    logger.debug('Failed to check denial constraints', 
                               col1=col1, 
                               col2=col2, 
                               error=str(e))
                    continue
        
        return issues
    
    def _check_denial_constraints(self, df: pd.DataFrame, col1: str, col2: str) -> List[Dict[str, Any]]:
        violations = []
        
        try:
            valid_data = df[[col1, col2]].dropna()
            if len(valid_data) < 10:
                return violations
            
            if any(keyword in col1.lower() for keyword in ['price', 'cost', 'amount']) and \
               any(keyword in col2.lower() for keyword in ['quantity', 'qty', 'count']):
                
                negative_price_with_positive_qty = valid_data[
                    (valid_data[col1] < 0) & (valid_data[col2] > 0)
                ]
                
                if len(negative_price_with_positive_qty) > 0:
                    violation_pct = len(negative_price_with_positive_qty) / len(valid_data) * 100
                    violations.append({
                        'type': 'constraint_denial',
                        'subtype': 'negative_price_positive_quantity',
                        'severity': 'high',
                        'message': f'Denial constraint violation: {col1} < 0 AND {col2} > 0 (found {len(negative_price_with_positive_qty)} violations)',
                        'columns': [col1, col2],
                        'violation_count': len(negative_price_with_positive_qty),
                        'violation_percentage': float(violation_pct),
                        'constraint': f'{col1} < 0 → {col2} <= 0'
                    })
            
            if any(keyword in col1.lower() for keyword in ['date', 'time', 'timestamp']) and \
               any(keyword in col2.lower() for keyword in ['date', 'time', 'timestamp']):
                
                try:
                    date1 = pd.to_datetime(valid_data[col1], errors='coerce')
                    date2 = pd.to_datetime(valid_data[col2], errors='coerce')
                    
                    valid_dates = pd.DataFrame({col1: date1, col2: date2}).dropna()
                    
                    if len(valid_dates) > 10:
                        start_after_end = valid_dates[valid_dates[col1] > valid_dates[col2]]
                        
                        if len(start_after_end) > 0:
                            violation_pct = len(start_after_end) / len(valid_dates) * 100
                            if violation_pct > 5:
                                violations.append({
                                    'type': 'constraint_denial',
                                    'subtype': 'start_after_end_date',
                                    'severity': 'high',
                                    'message': f'Denial constraint violation: {col1} > {col2} (found {len(start_after_end)} violations)',
                                    'columns': [col1, col2],
                                    'violation_count': len(start_after_end),
                                    'violation_percentage': float(violation_pct),
                                    'constraint': f'{col1} <= {col2}'
                                })
                except Exception:
                    pass
            
            if any(keyword in col1.lower() for keyword in ['min', 'minimum', 'lower']) and \
               any(keyword in col2.lower() for keyword in ['max', 'maximum', 'upper']):
                
                min_greater_than_max = valid_data[valid_data[col1] > valid_data[col2]]
                
                if len(min_greater_than_max) > 0:
                    violation_pct = len(min_greater_than_max) / len(valid_data) * 100
                    violations.append({
                        'type': 'constraint_denial',
                        'subtype': 'min_greater_than_max',
                        'severity': 'high',
                        'message': f'Denial constraint violation: {col1} > {col2} (found {len(min_greater_than_max)} violations)',
                        'columns': [col1, col2],
                        'violation_count': len(min_greater_than_max),
                        'violation_percentage': float(violation_pct),
                        'constraint': f'{col1} <= {col2}'
                    })
        
        except Exception as e:
            logger.debug('Denial constraint check failed', col1=col1, col2=col2, error=str(e))
        
        return violations

