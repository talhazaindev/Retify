from typing import Any, Dict, List
import numpy as np
import pandas as pd
from scipy import stats
from app.core.logging import get_logger
logger = get_logger(__name__)

class AdvancedPatternDetector:

    def detect_advanced_patterns(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        issues = []
        logger.info('Advanced pattern detection: Starting advanced pattern detection', rows=len(df), columns=len(df.columns))
        if df.empty:
            return issues
        date_columns = self._find_date_columns(df)
        if not date_columns:
            logger.info('Advanced pattern detection: No date columns found, skipping temporal patterns')
        else:
            seasonal_issues = self._detect_seasonal_patterns(df, date_columns[0])
            issues.extend(seasonal_issues)
            trend_issues = self._detect_trends(df, date_columns[0])
            issues.extend(trend_issues)
        distribution_issues = self._detect_advanced_distributions(df)
        issues.extend(distribution_issues)
        correlation_issues = self._detect_correlation_anomalies(df)
        issues.extend(correlation_issues)
        logger.info('Advanced pattern detection: Advanced pattern detection completed', total_issues=len(issues), issue_types=[issue.get('type') for issue in issues])
        return issues

    def _find_date_columns(self, df: pd.DataFrame) -> List[str]:
        date_columns = []
        for col in df.columns:
            col_lower = col.lower()
            if any((keyword in col_lower for keyword in ['date', 'time', 'timestamp', 'created', 'updated', 'txn_ts'])):
                date_columns.append(col)
        for col in df.columns:
            if pd.api.types.is_datetime64_any_dtype(df[col]):
                if col not in date_columns:
                    date_columns.append(col)
        return date_columns

    def _detect_seasonal_patterns(self, df: pd.DataFrame, date_col: str) -> List[Dict[str, Any]]:
        issues = []
        try:
            df_sorted = df.copy()
            df_sorted[date_col] = pd.to_datetime(df_sorted[date_col], errors='coerce')
            df_sorted = df_sorted.dropna(subset=[date_col]).sort_values(by=date_col)
            if len(df_sorted) < 30:
                return issues
            df_sorted['year'] = df_sorted[date_col].dt.year
            df_sorted['month'] = df_sorted[date_col].dt.month
            df_sorted['day_of_week'] = df_sorted[date_col].dt.dayofweek
            numeric_cols = df_sorted.select_dtypes(include=[np.number]).columns.tolist()
            for num_col in numeric_cols:
                if num_col == date_col:
                    continue
                monthly_means = df_sorted.groupby('month')[num_col].mean()
                if len(monthly_means) > 1:
                    cv = monthly_means.std() / monthly_means.mean() if monthly_means.mean() != 0 else 0
                    if cv > 0.3:
                        issues.append({'type': 'pattern_seasonal', 'subtype': 'monthly_seasonality', 'severity': 'low', 'column': num_col, 'message': f'Column {num_col} shows monthly seasonal patterns (CV: {cv:.2f})', 'affected_count': len(df_sorted), 'temporal_column': date_col})
                dow_means = df_sorted.groupby('day_of_week')[num_col].mean()
                if len(dow_means) > 1:
                    cv = dow_means.std() / dow_means.mean() if dow_means.mean() != 0 else 0
                    if cv > 0.2:
                        issues.append({'type': 'pattern_seasonal', 'subtype': 'weekly_seasonality', 'severity': 'low', 'column': num_col, 'message': f'Column {num_col} shows day-of-week seasonal patterns (CV: {cv:.2f})', 'affected_count': len(df_sorted), 'temporal_column': date_col})
        except Exception as e:
            logger.warning('Advanced pattern detection: Failed to detect seasonal patterns', date_column=date_col, error=str(e))
        return issues

    def _detect_trends(self, df: pd.DataFrame, date_col: str) -> List[Dict[str, Any]]:
        issues = []
        try:
            df_sorted = df.copy()
            df_sorted[date_col] = pd.to_datetime(df_sorted[date_col], errors='coerce')
            df_sorted = df_sorted.dropna(subset=[date_col]).sort_values(by=date_col)
            if len(df_sorted) < 10:
                return issues
            df_sorted['time_index'] = range(len(df_sorted))
            numeric_cols = df_sorted.select_dtypes(include=[np.number]).columns.tolist()
            numeric_cols = [col for col in numeric_cols if col not in [date_col, 'time_index']]
            for num_col in numeric_cols:
                x = df_sorted['time_index'].values
                y = df_sorted[num_col].dropna().values
                if len(y) < 10:
                    continue
                valid_indices = df_sorted[num_col].notna()
                x_aligned = x[valid_indices]
                y_aligned = y
                if len(x_aligned) != len(y_aligned) or len(y_aligned) < 10:
                    continue
                try:
                    slope, intercept, r_value, p_value, std_err = stats.linregress(x_aligned, y_aligned)
                    if p_value < 0.05:
                        mean_y = np.mean(y_aligned)
                        relative_slope = abs(slope / mean_y) if mean_y != 0 else abs(slope)
                        if relative_slope > 0.01:
                            trend_direction = 'increasing' if slope > 0 else 'decreasing'
                            issues.append({'type': 'pattern_trend', 'subtype': f'{trend_direction}_trend', 'severity': 'low', 'column': num_col, 'message': f'Column {num_col} shows {trend_direction} trend over time (slope: {slope:.4f}, p-value: {p_value:.4f})', 'affected_count': len(y_aligned), 'temporal_column': date_col, 'trend_strength': float(abs(r_value))})
                except Exception as e:
                    logger.warning('Advanced pattern detection: Failed to detect trend', column=num_col, error=str(e))
                    continue
        except Exception as e:
            logger.warning('Advanced pattern detection: Failed to detect trends', date_column=date_col, error=str(e))
        return issues

    def _detect_advanced_distributions(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        issues = []
        for col in df.select_dtypes(include=[np.number]).columns:
            series = df[col].dropna()
            if len(series) < 20:
                continue
            try:
                if len(series) < 5000:
                    stat, p_value = stats.shapiro(series)
                    if p_value < 0.05:
                        skewness = stats.skew(series)
                        kurtosis = stats.kurtosis(series)
                        if abs(skewness) > 3:
                            issues.append({'type': 'pattern_distribution_advanced', 'subtype': 'extreme_skewness', 'severity': 'low', 'column': col, 'message': f'Column {col} has extreme skewness ({skewness:.2f}) - distribution is highly asymmetric', 'affected_count': len(series), 'skewness': float(skewness)})
                        if kurtosis > 5:
                            issues.append({'type': 'pattern_distribution_advanced', 'subtype': 'very_peaked_distribution', 'severity': 'low', 'column': col, 'message': f'Column {col} has very high kurtosis ({kurtosis:.2f}) - distribution is very peaked', 'affected_count': len(series), 'kurtosis': float(kurtosis)})
                hist, bins = np.histogram(series, bins=min(20, len(series) // 5))
                if len(hist) > 1:
                    expected_freq = len(series) / len(hist)
                    chi_squared = np.sum((hist - expected_freq) ** 2 / expected_freq)
                    df_chi = len(hist) - 1
                    p_value_chi = 1 - stats.chi2.cdf(chi_squared, df_chi)
                    if p_value_chi > 0.95:
                        issues.append({'type': 'pattern_distribution_advanced', 'subtype': 'suspiciously_uniform', 'severity': 'low', 'column': col, 'message': f'Column {col} has suspiciously uniform distribution - might indicate synthetic or random data', 'affected_count': len(series)})
            except Exception as e:
                logger.warning('Advanced pattern detection: Failed to analyze distribution', column=col, error=str(e))
                continue
        return issues

    def _detect_correlation_anomalies(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        issues = []
        numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        if len(numeric_cols) < 2:
            return issues
        try:
            corr_matrix = df[numeric_cols].corr()
            for i, col1 in enumerate(numeric_cols):
                for col2 in numeric_cols[i + 1:]:
                    corr = corr_matrix.loc[col1, col2]
                    if abs(corr) > 0.99:
                        issues.append({'type': 'pattern_correlation', 'subtype': 'perfect_correlation', 'severity': 'medium', 'message': f"Columns '{col1}' and '{col2}' have near-perfect correlation ({corr:.3f}) - might be duplicates or derived columns", 'affected_count': 2, 'columns': [col1, col2], 'correlation': float(corr)})
                    if col1.lower() in ['price', 'cost', 'amount'] and col2.lower() in ['quantity', 'qty', 'count']:
                        if corr > 0.5:
                            issues.append({'type': 'pattern_correlation', 'subtype': 'unexpected_correlation', 'severity': 'low', 'message': f"Columns '{col1}' and '{col2}' have unexpected positive correlation ({corr:.3f})", 'affected_count': 2, 'columns': [col1, col2], 'correlation': float(corr)})
        except Exception as e:
            logger.warning('Advanced pattern detection: Failed to detect correlation anomalies', error=str(e))
        return issues