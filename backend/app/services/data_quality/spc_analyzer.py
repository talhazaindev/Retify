from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
from scipy import stats
from app.core.logging import get_logger

logger = get_logger(__name__)


class SPCAnalyzer:

    def __init__(self):
        self.control_limit_multiplier = 3.0
        self.min_samples_for_spc = 20

    def detect_spc_issues(self, df: pd.DataFrame, historical_data: Optional[pd.DataFrame] = None) -> List[Dict[str, Any]]:
        issues = []
        logger.info('SPC analysis: Starting statistical process control analysis', rows=len(df), columns=len(df.columns))
        if df.empty:
            return issues

        numeric_columns = df.select_dtypes(include=[np.number]).columns.tolist()
        if not numeric_columns:
            logger.info('SPC analysis: No numeric columns found, skipping SPC analysis')
            return issues

        for col in numeric_columns:
            series = df[col].dropna()
            if len(series) < self.min_samples_for_spc:
                continue

            try:
                control_limits = self._calculate_control_limits(series, historical_data[col] if historical_data is not None and col in historical_data.columns else None)
                out_of_control = self._detect_out_of_control_points(series, control_limits)
                if out_of_control:
                    issues.extend(out_of_control)

                trend_issues = self._detect_control_chart_trends(series, col)
                if trend_issues:
                    issues.extend(trend_issues)

                shift_issues = self._detect_mean_shifts(series, col)
                if shift_issues:
                    issues.extend(shift_issues)

            except Exception as e:
                logger.warning('SPC analysis: Failed to analyze column', column=col, error=str(e))
                continue

        logger.info('SPC analysis: SPC analysis completed', total_issues=len(issues), issue_types=[issue.get('type') for issue in issues])
        return issues

    def _calculate_control_limits(self, series: pd.Series, historical_series: Optional[pd.Series] = None) -> Dict[str, float]:
        if historical_series is not None and len(historical_series) >= self.min_samples_for_spc:
            mean = historical_series.mean()
            std = historical_series.std()
        else:
            mean = series.mean()
            std = series.std()

        if std == 0 or np.isnan(std):
            std = series.std() if len(series) > 1 else 0.0
            if std == 0:
                std = 0.01

        ucl = mean + (self.control_limit_multiplier * std)
        lcl = mean - (self.control_limit_multiplier * std)
        center = mean

        return {
            'ucl': float(ucl),
            'lcl': float(lcl),
            'center': float(center),
            'std': float(std)
        }

    def _detect_out_of_control_points(self, series: pd.Series, control_limits: Dict[str, float]) -> List[Dict[str, Any]]:
        issues = []
        ucl = control_limits['ucl']
        lcl = control_limits['lcl']
        center = control_limits['center']

        out_of_control = series[(series > ucl) | (series < lcl)]
        if len(out_of_control) > 0:
            out_of_control_pct = len(out_of_control) / len(series) * 100
            severity = 'high' if out_of_control_pct > 5 else 'medium' if out_of_control_pct > 1 else 'low'

            above_ucl = series[series > ucl]
            below_lcl = series[series < lcl]

            message_parts = []
            if len(above_ucl) > 0:
                message_parts.append(f'{len(above_ucl)} above upper control limit ({ucl:.2f})')
            if len(below_lcl) > 0:
                message_parts.append(f'{len(below_lcl)} below lower control limit ({lcl:.2f})')

            issues.append({
                'type': 'spc_out_of_control',
                'subtype': 'control_limit_violation',
                'severity': severity,
                'column': series.name if hasattr(series, 'name') else 'unknown',
                'message': f'Column has {len(out_of_control)} points out of control limits ({out_of_control_pct:.1f}%): {", ".join(message_parts)}',
                'affected_count': len(out_of_control),
                'affected_percentage': out_of_control_pct,
                'control_limits': control_limits,
                'examples': {
                    'above_ucl': above_ucl.head(5).tolist() if len(above_ucl) > 0 else [],
                    'below_lcl': below_lcl.head(5).tolist() if len(below_lcl) > 0 else []
                }
            })

        return issues

    def _detect_control_chart_trends(self, series: pd.Series, col_name: str) -> List[Dict[str, Any]]:
        issues = []
        if len(series) < 7:
            return issues

        try:
            center = series.mean()
            std = series.std()
            if std == 0:
                return issues

            normalized = (series - center) / std
            window_size = min(7, len(series) // 3)

            consecutive_above = 0
            consecutive_below = 0
            consecutive_increasing = 0
            consecutive_decreasing = 0

            for i in range(1, len(normalized)):
                if normalized.iloc[i] > 1:
                    consecutive_above += 1
                    consecutive_below = 0
                elif normalized.iloc[i] < -1:
                    consecutive_below += 1
                    consecutive_above = 0
                else:
                    consecutive_above = 0
                    consecutive_below = 0

                if normalized.iloc[i] > normalized.iloc[i-1]:
                    consecutive_increasing += 1
                    consecutive_decreasing = 0
                elif normalized.iloc[i] < normalized.iloc[i-1]:
                    consecutive_decreasing += 1
                    consecutive_increasing = 0
                else:
                    consecutive_increasing = 0
                    consecutive_decreasing = 0

                if consecutive_above >= 7:
                    issues.append({
                        'type': 'spc_trend',
                        'subtype': 'consecutive_above_center',
                        'severity': 'medium',
                        'column': col_name,
                        'message': f'Column {col_name} has 7+ consecutive points above center line - possible process shift',
                        'affected_count': consecutive_above,
                        'start_index': i - consecutive_above + 1,
                        'end_index': i
                    })
                    consecutive_above = 0

                if consecutive_below >= 7:
                    issues.append({
                        'type': 'spc_trend',
                        'subtype': 'consecutive_below_center',
                        'severity': 'medium',
                        'column': col_name,
                        'message': f'Column {col_name} has 7+ consecutive points below center line - possible process shift',
                        'affected_count': consecutive_below,
                        'start_index': i - consecutive_below + 1,
                        'end_index': i
                    })
                    consecutive_below = 0

                if consecutive_increasing >= 7:
                    issues.append({
                        'type': 'spc_trend',
                        'subtype': 'consecutive_increasing',
                        'severity': 'low',
                        'column': col_name,
                        'message': f'Column {col_name} has 7+ consecutive increasing points - possible trend',
                        'affected_count': consecutive_increasing,
                        'start_index': i - consecutive_increasing + 1,
                        'end_index': i
                    })
                    consecutive_increasing = 0

                if consecutive_decreasing >= 7:
                    issues.append({
                        'type': 'spc_trend',
                        'subtype': 'consecutive_decreasing',
                        'severity': 'low',
                        'column': col_name,
                        'message': f'Column {col_name} has 7+ consecutive decreasing points - possible trend',
                        'affected_count': consecutive_decreasing,
                        'start_index': i - consecutive_decreasing + 1,
                        'end_index': i
                    })
                    consecutive_decreasing = 0

        except Exception as e:
            logger.warning('SPC analysis: Failed to detect trends', column=col_name, error=str(e))

        return issues

    def _detect_mean_shifts(self, series: pd.Series, col_name: str) -> List[Dict[str, Any]]:
        issues = []
        if len(series) < 20:
            return issues

        try:
            window_size = max(5, len(series) // 4)
            half_point = len(series) // 2

            first_half = series.iloc[:half_point]
            second_half = series.iloc[half_point:]

            if len(first_half) >= window_size and len(second_half) >= window_size:
                mean1 = first_half.mean()
                mean2 = second_half.mean()
                std1 = first_half.std()
                std2 = second_half.std()

                if std1 == 0:
                    std1 = 0.01
                if std2 == 0:
                    std2 = 0.01

                pooled_std = np.sqrt((std1**2 + std2**2) / 2)
                if pooled_std > 0:
                    t_stat = (mean2 - mean1) / (pooled_std * np.sqrt(2 / min(len(first_half), len(second_half))))
                    p_value = 2 * (1 - stats.t.cdf(abs(t_stat), df=min(len(first_half), len(second_half)) - 1))

                    mean_shift_pct = abs(mean2 - mean1) / abs(mean1) * 100 if mean1 != 0 else abs(mean2 - mean1)

                    if p_value < 0.05 and mean_shift_pct > 10:
                        severity = 'high' if mean_shift_pct > 50 else 'medium' if mean_shift_pct > 20 else 'low'
                        shift_direction = 'increased' if mean2 > mean1 else 'decreased'

                        issues.append({
                            'type': 'spc_shift',
                            'subtype': 'mean_shift',
                            'severity': severity,
                            'column': col_name,
                            'message': f'Column {col_name} shows significant mean shift: {shift_direction} by {mean_shift_pct:.1f}% (p-value: {p_value:.4f})',
                            'affected_count': len(second_half),
                            'mean_shift_percentage': mean_shift_pct,
                            'p_value': float(p_value),
                            'first_half_mean': float(mean1),
                            'second_half_mean': float(mean2)
                        })

        except Exception as e:
            logger.warning('SPC analysis: Failed to detect mean shifts', column=col_name, error=str(e))

        return issues

