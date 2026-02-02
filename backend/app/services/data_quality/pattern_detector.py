from typing import Any, Dict, List
import numpy as np
import pandas as pd
from scipy import stats
from app.core.logging import get_logger
logger = get_logger(__name__)

class PatternDetector:

    def detect_pattern_issues(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        issues = []
        logger.info('Pattern detection: Starting pattern issue detection', rows=len(df), columns=len(df.columns))
        if df.empty:
            return issues
        distribution_issues = self._detect_distribution_issues(df)
        issues.extend(distribution_issues)
        anomaly_issues = self._detect_anomalies(df)
        issues.extend(anomaly_issues)
        pattern_issues = self._detect_unusual_patterns(df)
        issues.extend(pattern_issues)
        zero_inflated_issues = self._detect_zero_inflated(df)
        issues.extend(zero_inflated_issues)
        
        frequent_pattern_issues = self._detect_frequent_patterns(df)
        issues.extend(frequent_pattern_issues)
        
        association_rule_issues = self._discover_association_rules(df)
        issues.extend(association_rule_issues)
        
        logger.info('Pattern detection: Pattern issue detection completed', total_issues=len(issues), issue_types=[issue.get('type') for issue in issues])
        return issues

    def _detect_distribution_issues(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        issues = []
        for col in df.select_dtypes(include=[np.number]).columns:
            series = df[col].dropna()
            if len(series) < 10:
                continue
            try:
                skewness = stats.skew(series)
                if abs(skewness) > 2:
                    issues.append({'type': 'pattern_distribution', 'subtype': 'high_skewness', 'severity': 'low', 'column': col, 'message': f'Column {col} has highly skewed distribution (skewness: {skewness:.2f})', 'affected_count': len(series), 'skewness': float(skewness)})
                kurtosis = stats.kurtosis(series)
                if abs(kurtosis) > 3:
                    issues.append({'type': 'pattern_distribution', 'subtype': 'extreme_kurtosis', 'severity': 'low', 'column': col, 'message': f'Column {col} has extreme kurtosis ({kurtosis:.2f}) - distribution is very peaked or flat', 'affected_count': len(series), 'kurtosis': float(kurtosis)})
                if len(series) > 50:
                    hist, bins = np.histogram(series, bins=min(20, len(series) // 5))
                    peaks = []
                    for i in range(1, len(hist) - 1):
                        if hist[i] > hist[i - 1] and hist[i] > hist[i + 1] and (hist[i] > np.mean(hist) * 1.5):
                            peaks.append(i)
                    if len(peaks) >= 2:
                        issues.append({'type': 'pattern_distribution', 'subtype': 'bimodal_distribution', 'severity': 'medium', 'column': col, 'message': f'Column {col} appears to have bimodal distribution (multiple peaks) - might indicate data quality issue', 'affected_count': len(series), 'peak_count': len(peaks)})
            except Exception as e:
                logger.warning('Pattern detection: Failed to analyze distribution', column=col, error=str(e))
                continue
        return issues

    def _detect_anomalies(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        issues = []
        for col in df.select_dtypes(include=[np.number]).columns:
            series = df[col].dropna()
            if len(series) < 10:
                continue
            try:
                z_scores = np.abs(stats.zscore(series))
                anomalies = series[z_scores > 3]
                if len(anomalies) > 0:
                    anomaly_pct = len(anomalies) / len(series) * 100
                    if anomaly_pct > 1:
                        issues.append({'type': 'pattern_anomaly', 'subtype': 'statistical_outliers', 'severity': 'low', 'column': col, 'message': f'Column {col} contains {len(anomalies)} statistical anomalies (z-score > 3)', 'affected_count': len(anomalies), 'affected_percentage': anomaly_pct, 'examples': anomalies.head(5).tolist()})
                Q1 = series.quantile(0.25)
                Q3 = series.quantile(0.75)
                IQR = Q3 - Q1
                if IQR > 0:
                    lower_bound = Q1 - 3 * IQR
                    upper_bound = Q3 + 3 * IQR
                    extreme_outliers = series[(series < lower_bound) | (series > upper_bound)]
                    if len(extreme_outliers) > 0:
                        extreme_pct = len(extreme_outliers) / len(series) * 100
                        if extreme_pct > 0.5:
                            issues.append({'type': 'pattern_anomaly', 'subtype': 'extreme_outliers', 'severity': 'medium', 'column': col, 'message': f'Column {col} contains {len(extreme_outliers)} extreme outliers (beyond 3*IQR)', 'affected_count': len(extreme_outliers), 'affected_percentage': extreme_pct, 'examples': extreme_outliers.head(5).tolist()})
            except Exception as e:
                logger.warning('Pattern detection: Failed to detect anomalies', column=col, error=str(e))
                continue
        return issues

    def _detect_unusual_patterns(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        issues = []
        date_columns = [col for col in df.columns if any((keyword in col.lower() for keyword in ['date', 'time', 'timestamp', 'created', 'updated']))]
        if not date_columns:
            return issues
        numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        for date_col in date_columns[:1]:
            try:
                df_sorted = df.sort_values(by=date_col)
                for num_col in numeric_cols:
                    if num_col == date_col:
                        continue
                    series = df_sorted[num_col].dropna()
                    if len(series) < 20:
                        continue
                    if len(series) > 1:
                        changes = series.diff().abs()
                        mean_change = changes.mean()
                        std_change = changes.std()
                        if std_change > 0:
                            spikes = changes[changes > mean_change + 3 * std_change]
                            if len(spikes) > 0:
                                spike_pct = len(spikes) / len(series) * 100
                                if spike_pct > 2:
                                    issues.append({'type': 'pattern_unusual', 'subtype': 'sudden_changes', 'severity': 'low', 'column': num_col, 'message': f'Column {num_col} shows {len(spikes)} sudden spikes/drops over time', 'affected_count': len(spikes), 'affected_percentage': spike_pct})
                    if series.nunique() == 1:
                        issues.append({'type': 'pattern_unusual', 'subtype': 'constant_value', 'severity': 'medium', 'column': num_col, 'message': f'Column {num_col} has constant value across all records - might be a data quality issue', 'affected_count': len(series)})
            except Exception as e:
                logger.warning('Pattern detection: Failed to detect unusual patterns', date_column=date_col, error=str(e))
                continue
        return issues

    def _detect_zero_inflated(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        issues = []
        for col in df.select_dtypes(include=[np.number]).columns:
            series = df[col].dropna()
            if len(series) < 10:
                continue
            zero_count = (series == 0).sum()
            zero_pct = zero_count / len(series) * 100
            if zero_pct > 50:
                issues.append({'type': 'pattern_distribution', 'subtype': 'zero_inflated', 'severity': 'low', 'column': col, 'message': f'Column {col} is zero-inflated ({zero_pct:.1f}% zeros) - might indicate missing data or data quality issue', 'affected_count': zero_count, 'affected_percentage': zero_pct})
        return issues
    
    def _detect_frequent_patterns(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        issues = []
        
        categorical_cols = [
            col for col in df.columns 
            if df[col].dtype == 'object' and df[col].nunique() < min(50, len(df) * 0.3)
        ]
        
        if len(categorical_cols) < 2:
            return issues
        
        logger.info('Pattern detection: Discovering frequent patterns', 
                   categorical_columns=len(categorical_cols))
        
        try:
            for i, col1 in enumerate(categorical_cols[:5]):
                for col2 in categorical_cols[i + 1:6]:
                    try:
                        co_occurrence = df.groupby([col1, col2]).size()
                        total_combinations = len(co_occurrence)
                        
                        if total_combinations == 0:
                            continue
                        
                        frequent_combinations = co_occurrence[co_occurrence >= len(df) * 0.1]
                        
                        if len(frequent_combinations) > 0 and len(frequent_combinations) < total_combinations * 0.3:
                            top_combination = frequent_combinations.idxmax()
                            support = frequent_combinations.max() / len(df)
                            
                            if support > 0.2:
                                issues.append({
                                    'type': 'pattern_frequent',
                                    'subtype': 'frequent_co_occurrence',
                                    'severity': 'low',
                                    'message': f'Frequent pattern detected: {col1}={top_combination[0]} AND {col2}={top_combination[1]} (support: {support:.1%})',
                                    'columns': [col1, col2],
                                    'pattern': f'{col1}={top_combination[0]}, {col2}={top_combination[1]}',
                                    'support': float(support),
                                    'frequency': int(frequent_combinations.max())
                                })
                    except Exception as e:
                        logger.debug('Failed to detect frequent pattern', col1=col1, col2=col2, error=str(e))
                        continue
        except Exception as e:
            logger.warning('Frequent pattern detection failed', error=str(e))
        
        return issues
    
    def _discover_association_rules(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        issues = []
        
        numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        categorical_cols = [
            col for col in df.columns 
            if df[col].dtype == 'object' and df[col].nunique() < min(20, len(df) * 0.2)
        ]
        
        if len(numeric_cols) < 1 or len(categorical_cols) < 1:
            return issues
        
        logger.info('Pattern detection: Discovering association rules',
                   numeric_columns=len(numeric_cols),
                   categorical_columns=len(categorical_cols))
        
        try:
            for cat_col in categorical_cols[:3]:
                for num_col in numeric_cols[:3]:
                    try:
                        grouped = df.groupby(cat_col)[num_col].agg(['mean', 'std', 'count'])
                        grouped = grouped[grouped['count'] >= 5]
                        
                        if len(grouped) < 2:
                            continue
                        
                        mean_values = grouped['mean']
                        std_values = grouped['std'].fillna(0)
                        
                        for category, row in grouped.iterrows():
                            if pd.notna(row['mean']) and pd.notna(row['std']):
                                if row['std'] > 0:
                                    cv = row['std'] / row['mean'] if row['mean'] != 0 else float('inf')
                                    
                                    if cv > 0.5 and row['count'] >= len(df) * 0.05:
                                        overall_mean = df[num_col].mean()
                                        if abs(row['mean'] - overall_mean) > overall_mean * 0.3:
                                            confidence = row['count'] / len(df)
                                            
                                            if confidence > 0.1:
                                                issues.append({
                                                    'type': 'pattern_association',
                                                    'subtype': 'category_numeric_association',
                                                    'severity': 'low',
                                                    'message': f'Association rule: {cat_col}={category} → {num_col} mean={row["mean"]:.2f} (confidence: {confidence:.1%}, support: {row["count"]} records)',
                                                    'antecedent': f'{cat_col}={category}',
                                                    'consequent': f'{num_col}',
                                                    'confidence': float(confidence),
                                                    'support': int(row['count']),
                                                    'mean_value': float(row['mean']),
                                                    'std_value': float(row['std'])
                                                })
                    except Exception as e:
                        logger.debug('Failed to discover association rule', 
                                   cat_col=cat_col, 
                                   num_col=num_col, 
                                   error=str(e))
                        continue
        except Exception as e:
            logger.warning('Association rule discovery failed', error=str(e))
        
        return issues