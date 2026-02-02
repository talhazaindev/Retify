import re
from typing import Any, Dict, List
import pandas as pd
from app.core.logging import get_logger
logger = get_logger(__name__)

class ComplianceChecker:

    def detect_compliance_issues(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        issues = []
        logger.info('Compliance checking: Starting compliance issue detection', rows=len(df), columns=len(df.columns))
        if df.empty:
            return issues
        range_issues = self._detect_range_violations(df)
        issues.extend(range_issues)
        format_issues = self._detect_format_violations(df)
        issues.extend(format_issues)
        business_rule_issues = self._detect_business_rule_violations(df)
        issues.extend(business_rule_issues)
        logger.info('Compliance checking: Compliance issue detection completed', total_issues=len(issues), issue_types=[issue.get('type') for issue in issues])
        return issues

    def _detect_range_violations(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        issues = []
        price_columns = [col for col in df.columns if any((keyword in col.lower() for keyword in ['price', 'amount', 'cost', 'value', 'gross_amount', 'unit_price']))]
        for col in price_columns:
            if pd.api.types.is_numeric_dtype(df[col]):
                negative_count = (df[col] < 0).sum()
                if negative_count > 0:
                    issues.append({'type': 'compliance_range_violation', 'subtype': 'negative_price', 'severity': 'critical', 'column': col, 'message': f'Column {col} contains {negative_count} negative values', 'affected_count': negative_count, 'affected_percentage': negative_count / len(df) * 100})
                high_count = (df[col] > 1000000).sum()
                if high_count > 0:
                    issues.append({'type': 'compliance_range_violation', 'subtype': 'unrealistic_high_value', 'severity': 'medium', 'column': col, 'message': f'Column {col} contains {high_count} values exceeding 1,000,000', 'affected_count': high_count, 'affected_percentage': high_count / len(df) * 100})
        quantity_columns = [col for col in df.columns if any((keyword in col.lower() for keyword in ['quantity', 'qty', 'count', 'moq']))]
        for col in quantity_columns:
            if pd.api.types.is_numeric_dtype(df[col]):
                negative_count = (df[col] < 0).sum()
                if negative_count > 0:
                    issues.append({'type': 'compliance_range_violation', 'subtype': 'negative_quantity', 'severity': 'critical', 'column': col, 'message': f'Column {col} contains {negative_count} negative values', 'affected_count': negative_count, 'affected_percentage': negative_count / len(df) * 100})
                zero_count = (df[col] == 0).sum()
                if zero_count > 0:
                    issues.append({'type': 'compliance_range_violation', 'subtype': 'zero_quantity', 'severity': 'medium', 'column': col, 'message': f'Column {col} contains {zero_count} zero values', 'affected_count': zero_count, 'affected_percentage': zero_count / len(df) * 100})
        return issues

    def _detect_format_violations(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        issues = []
        phone_columns = [col for col in df.columns if any((keyword in col.lower() for keyword in ['phone', 'mobile', 'contact', 'tel']))]
        phone_pattern = re.compile('^[\\d\\s\\-\\+\\(\\)]{7,15}$')
        for col in phone_columns:
            if df[col].dtype == 'object':
                invalid_phones = []
                for idx, value in df[col].dropna().head(100).items():
                    value_str = str(value).strip()
                    if value_str and (not phone_pattern.match(value_str)):
                        invalid_phones.append(value_str)
                if invalid_phones:
                    invalid_pct = len(invalid_phones) / min(100, len(df[col].dropna())) * 100
                    if invalid_pct > 20:
                        issues.append({'type': 'compliance_format_violation', 'subtype': 'invalid_phone_format', 'severity': 'medium', 'column': col, 'message': f'Column {col} contains invalid phone number formats', 'affected_count': len(invalid_phones), 'affected_percentage': invalid_pct, 'examples': invalid_phones[:3]})
        email_columns = [col for col in df.columns if 'email' in col.lower()]
        email_pattern = re.compile('^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}$')
        for col in email_columns:
            if df[col].dtype == 'object':
                invalid_emails = []
                for idx, value in df[col].dropna().head(100).items():
                    value_str = str(value).strip()
                    if value_str and (not email_pattern.match(value_str)):
                        invalid_emails.append(value_str)
                if invalid_emails:
                    invalid_pct = len(invalid_emails) / min(100, len(df[col].dropna())) * 100
                    if invalid_pct > 20:
                        issues.append({'type': 'compliance_format_violation', 'subtype': 'invalid_email_format', 'severity': 'high', 'column': col, 'message': f'Column {col} contains invalid email formats', 'affected_count': len(invalid_emails), 'affected_percentage': invalid_pct, 'examples': invalid_emails[:3]})
        sku_columns = [col for col in df.columns if 'sku' in col.lower()]
        sku_pattern = re.compile('^[A-Z0-9\\-_]{3,20}$', re.IGNORECASE)
        for col in sku_columns:
            if df[col].dtype == 'object':
                invalid_skus = []
                for idx, value in df[col].dropna().head(100).items():
                    value_str = str(value).strip()
                    if value_str and (not sku_pattern.match(value_str)):
                        invalid_skus.append(value_str)
                if invalid_skus:
                    invalid_pct = len(invalid_skus) / min(100, len(df[col].dropna())) * 100
                    if invalid_pct > 20:
                        issues.append({'type': 'compliance_format_violation', 'subtype': 'invalid_sku_format', 'severity': 'medium', 'column': col, 'message': f'Column {col} contains invalid SKU formats (should be alphanumeric, 3-20 chars)', 'affected_count': len(invalid_skus), 'affected_percentage': invalid_pct, 'examples': invalid_skus[:3]})
        return issues

    def _detect_business_rule_violations(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        issues = []
        if 'quantity' in df.columns or 'qty' in df.columns:
            qty_col = 'quantity' if 'quantity' in df.columns else 'qty'
            if pd.api.types.is_numeric_dtype(df[qty_col]):
                zero_qty_count = (df[qty_col] == 0).sum()
                if zero_qty_count > 0:
                    issues.append({'type': 'compliance_business_rule', 'subtype': 'zero_quantity_order', 'severity': 'high', 'column': qty_col, 'message': f'Found {zero_qty_count} records with zero quantity (invalid orders)', 'affected_count': zero_qty_count, 'affected_percentage': zero_qty_count / len(df) * 100})
        date_columns = [col for col in df.columns if any((keyword in col.lower() for keyword in ['date', 'time', 'timestamp', 'created_at', 'txn_ts']))]
        from datetime import datetime
        current_date = datetime.now()
        for col in date_columns:
            try:
                date_series = pd.to_datetime(df[col], errors='coerce')
                future_dates = date_series[date_series > pd.Timestamp(current_date)]
                if len(future_dates) > 0:
                    future_pct = len(future_dates) / len(date_series.dropna()) * 100
                    if future_pct > 5:
                        issues.append({'type': 'compliance_business_rule', 'subtype': 'future_date_in_historical_data', 'severity': 'medium', 'column': col, 'message': f'Column {col} contains {len(future_dates)} future dates in historical data', 'affected_count': len(future_dates), 'affected_percentage': future_pct})
            except:
                pass
        price_cols = [col for col in df.columns if any((k in col.lower() for k in ['price', 'amount', 'cost']))]
        currency_cols = [col for col in df.columns if 'currency' in col.lower()]
        if price_cols and currency_cols:
            currency_col = currency_cols[0]
            if df[currency_col].dtype == 'object':
                unique_currencies = df[currency_col].dropna().unique()
                if len(unique_currencies) > 0:
                    currency_pattern = re.compile('^[A-Z]{3}$')
                    invalid_currency = []
                    for curr in unique_currencies:
                        curr_str = str(curr).strip().upper()
                        if not currency_pattern.match(curr_str):
                            invalid_currency.append(curr)
                    if len(invalid_currency) > 0:
                        invalid_pct = len(invalid_currency) / len(unique_currencies) * 100
                        if invalid_pct > 10:
                            issues.append({'type': 'compliance_business_rule', 'subtype': 'invalid_currency_code', 'severity': 'medium', 'column': currency_col, 'message': f'Column {currency_col} contains {len(invalid_currency)} currency codes that do not match ISO 4217 format (3 uppercase letters)', 'affected_count': len(invalid_currency), 'affected_percentage': invalid_pct, 'examples': invalid_currency[:5]})
        return issues