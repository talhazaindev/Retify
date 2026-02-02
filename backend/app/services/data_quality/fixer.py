import json
import re
from typing import Any, Dict, List, Tuple
import pandas as pd
from app.core.logging import get_logger
logger = get_logger(__name__)

class DataQualityFixer:

    def __init__(self, llm_client=None):
        self.llm_client = llm_client

    def apply_all_fixes(self, df: pd.DataFrame, issues: List[Dict[str, Any]]) -> pd.DataFrame:
        fixed_df = df.copy()
        fixes_applied = []
        logger.info('Applying data quality fixes', total_issues=len(issues), rows=len(fixed_df), columns=list(fixed_df.columns))
        issue_types = {}
        for issue in issues:
            issue_type = issue.get('type', 'unknown')
            if issue_type not in issue_types:
                issue_types[issue_type] = []
            issue_types[issue_type].append(issue)
        if 'high_null_percentage' in issue_types:
            fixed_df, fixes = self.fix_nulls(fixed_df, issue_types['high_null_percentage'])
            fixes_applied.extend(fixes)
        if 'duplicates' in issue_types:
            fixed_df, fixes = self.fix_duplicates(fixed_df, issue_types['duplicates'])
            fixes_applied.extend(fixes)
        if 'outliers' in issue_types:
            fixed_df, fixes = self.fix_outliers(fixed_df, issue_types['outliers'])
            fixes_applied.extend(fixes)
        if 'invalid_format' in issue_types:
            fixed_df, fixes = self.fix_invalid_formats(fixed_df, issue_types['invalid_format'])
            fixes_applied.extend(fixes)
        if 'inconsistent_format' in issue_types:
            fixed_df, fixes = self.fix_inconsistent_formats_llm(fixed_df, issue_types['inconsistent_format'])
            fixes_applied.extend(fixes)
        if 'potential_type_mismatch' in issue_types:
            fixed_df, fixes = self.fix_type_mismatches_llm(fixed_df, issue_types['potential_type_mismatch'])
            fixes_applied.extend(fixes)
        if 'compliance_format_violation' in issue_types:
            fixed_df, fixes = self.fix_compliance_formats_llm(fixed_df, issue_types['compliance_format_violation'])
            fixes_applied.extend(fixes)
        logger.info('Data quality fixes completed', fixes_applied=len(fixes_applied), rows_before=len(df), rows_after=len(fixed_df))
        fixed_df.attrs = getattr(fixed_df, 'attrs', {})
        fixed_df.attrs['fixes_applied'] = fixes_applied
        return fixed_df

    def fix_nulls(self, df: pd.DataFrame, issues: List[Dict[str, Any]]) -> Tuple[pd.DataFrame, List[Dict[str, Any]]]:
        fixed_df = df.copy()
        fixes_applied = []
        for issue in issues:
            column = issue.get('column')
            if not column or column not in fixed_df.columns:
                continue
            null_pct = issue.get('message', '').split('%')[0] if '%' in issue.get('message', '') else '0'
            try:
                null_pct = float(null_pct)
            except:
                null_pct = 0
            if null_pct > 50:
                if pd.api.types.is_numeric_dtype(fixed_df[column]):
                    fill_value = fixed_df[column].median() if not fixed_df[column].isna().all() else 0
                    fixed_df[column] = fixed_df[column].fillna(fill_value)
                    fixes_applied.append({'type': 'filled_nulls', 'column': column, 'action': f'Filled {fixed_df[column].isna().sum()} null values with {fill_value}', 'null_percentage_before': null_pct})
                elif pd.api.types.is_datetime64_any_dtype(fixed_df[column]):
                    fixed_df[column] = fixed_df[column].fillna(pd.Timestamp.now())
                    fixes_applied.append({'type': 'filled_nulls', 'column': column, 'action': f'Filled {fixed_df[column].isna().sum()} null datetime values', 'null_percentage_before': null_pct})
                else:
                    fixed_df[column] = fixed_df[column].fillna('')
                    fixes_applied.append({'type': 'filled_nulls', 'column': column, 'action': f'Filled {fixed_df[column].isna().sum()} null string values with empty string', 'null_percentage_before': null_pct})
                logger.info('Fixed nulls in column', column=column, null_pct=null_pct, rows_filled=fixed_df[column].isna().sum())
        return (fixed_df, fixes_applied)

    def fix_duplicates(self, df: pd.DataFrame, issues: List[Dict[str, Any]]) -> Tuple[pd.DataFrame, List[Dict[str, Any]]]:
        fixed_df = df.copy()
        fixes_applied = []
        duplicate_count = fixed_df.duplicated().sum()
        if duplicate_count > 0:
            rows_before = len(fixed_df)
            fixed_df = fixed_df.drop_duplicates(keep='first')
            rows_after = len(fixed_df)
            rows_removed = rows_before - rows_after
            fixes_applied.append({'type': 'removed_duplicates', 'action': f'Removed {rows_removed} duplicate rows', 'rows_before': rows_before, 'rows_after': rows_after})
            logger.info('Removed duplicate rows', duplicates_removed=rows_removed, rows_before=rows_before, rows_after=rows_after)
        return (fixed_df, fixes_applied)

    def fix_outliers(self, df: pd.DataFrame, issues: List[Dict[str, Any]]) -> Tuple[pd.DataFrame, List[Dict[str, Any]]]:
        fixed_df = df.copy()
        fixes_applied = []
        for issue in issues:
            column = issue.get('column')
            if not column or column not in fixed_df.columns:
                continue
            if not pd.api.types.is_numeric_dtype(fixed_df[column]):
                continue
            Q1 = fixed_df[column].quantile(0.25)
            Q3 = fixed_df[column].quantile(0.75)
            IQR = Q3 - Q1
            if IQR == 0:
                continue
            lower_bound = Q1 - 1.5 * IQR
            upper_bound = Q3 + 1.5 * IQR
            outliers_before = ((fixed_df[column] < lower_bound) | (fixed_df[column] > upper_bound)).sum()
            if outliers_before > 0:
                fixed_df[column] = fixed_df[column].clip(lower=lower_bound, upper=upper_bound)
                fixes_applied.append({'type': 'capped_outliers', 'column': column, 'action': f'Capped {outliers_before} outliers to range [{lower_bound:.2f}, {upper_bound:.2f}]', 'outliers_fixed': outliers_before})
                logger.info('Capped outliers in column', column=column, outliers_fixed=outliers_before, lower_bound=lower_bound, upper_bound=upper_bound)
        return (fixed_df, fixes_applied)

    def fix_invalid_formats(self, df: pd.DataFrame, issues: List[Dict[str, Any]]) -> Tuple[pd.DataFrame, List[Dict[str, Any]]]:
        fixed_df = df.copy()
        fixes_applied = []
        logger.info('Format fixes handled during standardization stage')
        return (fixed_df, fixes_applied)

    def fix_inconsistent_formats_llm(self, df: pd.DataFrame, issues: List[Dict[str, Any]]) -> Tuple[pd.DataFrame, List[Dict[str, Any]]]:
        fixed_df = df.copy()
        fixes_applied = []
        if not self.llm_client:
            logger.warning('LLM client not available, skipping LLM-based format fixes')
            return (fixed_df, fixes_applied)
        for issue in issues:
            column = issue.get('column')
            if not column or column not in fixed_df.columns:
                continue
            logger.info('Fixing inconsistent formats with LLM', column=column, issue_type=issue.get('type'))
            try:
                sample_values = fixed_df[column].dropna().head(20).tolist()
                if not sample_values:
                    continue
                system_prompt = 'You are a data normalization expert. Your task is to normalize inconsistent data formats to a consistent standard.\n\nCRITICAL: You MUST return ONLY valid JSON. Do NOT include code examples, explanations, or markdown. Return ONLY the JSON object.\n\nExamples:\n- Currency: "PKR 100", "Rs.100", "100 PKR", "$100" → "100.00"\n- Dates: "2024-11-12", "12/11/2024", "Nov 12, 2024" → "2024-11-12"\n- Numbers: "1,234.56", "1234.56", "1.234,56" → "1234.56"\n- Product names: "CocaCola Zero 330 ML Bottle" → "Coca-Cola Zero 330ml Bottle"\n\nReturn ONLY this JSON structure (no other text):\n{\n  "normalized_values": ["value1", "value2", ...],\n  "pattern": "description of normalization pattern applied"\n}'
                user_prompt = f"Normalize these inconsistent values from column '{column}':\n\nValues to normalize:\n{json.dumps(sample_values, indent=2)}\n\nReturn normalized values in the same order, maintaining the same number of items."
                response = self.llm_client.generate(user_prompt, system_prompt=system_prompt, temperature=0.1)
                from app.services.llm.json_parser import parse_llm_json_response, extract_list_from_json
                result = parse_llm_json_response(response, expected_keys=['normalized_values'])
                if result:
                    normalized_values = extract_list_from_json(result, 'normalized_values', 'values')
                    if normalized_values and len(normalized_values) == len(sample_values):
                        value_map = dict(zip(sample_values, normalized_values))
                        fixed_df[column] = fixed_df[column].apply(lambda x: value_map.get(x, x) if pd.notna(x) and x in value_map else x)
                        fixes_applied.append({'type': 'llm_format_normalization', 'column': column, 'action': f'Normalized {len(sample_values)} sample values using LLM', 'pattern': result.get('pattern', 'unknown')})
                        logger.info('LLM format normalization completed', column=column, values_normalized=len(sample_values))
                else:
                    logger.warning('LLM response format invalid, skipping', column=column)
                    fixed_df[column] = fixed_df[column].astype(str).str.strip().str.replace('\\s+', ' ', regex=True)
                    fixes_applied.append({'type': 'rule_based_format_cleaning', 'column': column, 'action': 'Applied rule-based format cleaning (LLM parsing failed)'})
            except Exception as e:
                logger.warning('LLM format fix failed, continuing with rule-based', column=column, error=str(e))
                try:
                    fixed_df[column] = fixed_df[column].astype(str).str.strip().str.replace('\\s+', ' ', regex=True)
                    fixes_applied.append({'type': 'rule_based_format_cleaning', 'column': column, 'action': 'Applied rule-based format cleaning (LLM error)'})
                except:
                    pass
                continue
        return (fixed_df, fixes_applied)

    def fix_type_mismatches_llm(self, df: pd.DataFrame, issues: List[Dict[str, Any]]) -> Tuple[pd.DataFrame, List[Dict[str, Any]]]:
        fixed_df = df.copy()
        fixes_applied = []
        if not self.llm_client:
            logger.warning('LLM client not available, skipping LLM-based type fixes')
            return (fixed_df, fixes_applied)
        for issue in issues:
            column = issue.get('column')
            if not column or column not in fixed_df.columns:
                continue
            logger.info('Fixing type mismatches with LLM', column=column)
            try:
                sample_values = fixed_df[column].dropna().head(20).tolist()
                if not sample_values:
                    continue
                system_prompt = 'You are a data type conversion expert. Convert text values to their proper numeric types.\n\nCRITICAL: You MUST return ONLY valid JSON. Do NOT include code examples, explanations, or markdown. Return ONLY the JSON object.\n\nExamples:\n- "PKR 100" → 100.0\n- "1,234.56" → 1234.56\n- "ten" → 10\n- "5.5" → 5.5\n- "N/A" → null\n\nReturn ONLY this JSON structure (no other text):\n{\n  "converted_values": [value1, value2, ...],\n  "target_type": "float|integer",\n  "null_count": number of values that couldn\'t be converted\n}'
                user_prompt = f"Convert these text values from column '{column}' to proper numeric types:\n\nValues:\n{json.dumps(sample_values, indent=2)}\n\nReturn converted numeric values. Use null for values that cannot be converted."
                response = self.llm_client.generate(user_prompt, system_prompt=system_prompt, temperature=0.1)
                from app.services.llm.json_parser import parse_llm_json_response, extract_list_from_json
                result = parse_llm_json_response(response, expected_keys=['converted_values'])
                if result:
                    converted_values = extract_list_from_json(result, 'converted_values', 'values')
                    target_type = result.get('target_type', 'float')
                    if converted_values and len(converted_values) == len(sample_values):
                        value_map = dict(zip(sample_values, converted_values))
                        fixed_df[column] = fixed_df[column].apply(lambda x: value_map.get(x, x) if pd.notna(x) and x in value_map else x)
                        if target_type == 'integer':
                            fixed_df[column] = pd.to_numeric(fixed_df[column], errors='coerce').astype('Int64')
                        else:
                            fixed_df[column] = pd.to_numeric(fixed_df[column], errors='coerce')
                        fixes_applied.append({'type': 'llm_type_conversion', 'column': column, 'action': f'Converted {len(sample_values)} values to {target_type} using LLM', 'target_type': target_type})
                        logger.info('LLM type conversion completed', column=column, target_type=target_type)
            except Exception as e:
                logger.warning('LLM type fix failed, using rule-based fallback', column=column, error=str(e))
                try:
                    fixed_df[column] = pd.to_numeric(fixed_df[column], errors='coerce')
                    fixes_applied.append({'type': 'rule_based_type_conversion', 'column': column, 'action': 'Converted to numeric using pandas (fallback)', 'fallback_reason': str(e)})
                except Exception as fallback_error:
                    logger.warning('Pandas fallback also failed', column=column, error=str(fallback_error))
                    pass
        return (fixed_df, fixes_applied)

    def fix_compliance_formats_llm(self, df: pd.DataFrame, issues: List[Dict[str, Any]]) -> Tuple[pd.DataFrame, List[Dict[str, Any]]]:
        fixed_df = df.copy()
        fixes_applied = []
        if not self.llm_client:
            logger.warning('LLM client not available, skipping LLM-based compliance fixes')
            return (fixed_df, fixes_applied)
        for issue in issues:
            column = issue.get('column')
            issue_subtype = issue.get('subtype', '')
            if not column or column not in fixed_df.columns:
                continue
            logger.info('Fixing compliance formats with LLM', column=column, issue_subtype=issue_subtype)
            try:
                sample_values = fixed_df[column].dropna().head(20).tolist()
                if not sample_values:
                    continue
                format_type = 'unknown'
                if 'phone' in issue_subtype.lower():
                    format_type = 'phone'
                elif 'email' in issue_subtype.lower():
                    format_type = 'email'
                elif 'sku' in issue_subtype.lower():
                    format_type = 'sku'
                system_prompt = f'You are a data format validation expert. Fix invalid {format_type} formats.\n\nCRITICAL: You MUST return ONLY valid JSON. Do NOT include code examples, explanations, or markdown. Return ONLY the JSON object.\n\nExamples:\n- Phone: "+92-300-1234567", "03001234567", "300 123 4567" → "+923001234567"\n- Email: "user@domain", "user @ domain.com" → "user@domain.com"\n- SKU: "PROD-123", "prod_123", "PROD123" → "PROD-123"\n\nReturn ONLY this JSON structure (no other text):\n{{\n  "fixed_values": ["value1", "value2", ...],\n  "format_applied": "description"\n}}'
                user_prompt = f"Fix invalid {format_type} formats in column '{column}':\n\nInvalid values:\n{json.dumps(sample_values, indent=2)}\n\nReturn fixed values in standard format."
                response = self.llm_client.generate(user_prompt, system_prompt=system_prompt, temperature=0.1)
                from app.services.llm.json_parser import parse_llm_json_response, extract_list_from_json
                result = parse_llm_json_response(response, expected_keys=['fixed_values'])
                if result:
                    fixed_values = extract_list_from_json(result, 'fixed_values', 'values')
                    if fixed_values and len(fixed_values) == len(sample_values):
                        value_map = dict(zip(sample_values, fixed_values))
                        fixed_df[column] = fixed_df[column].apply(lambda x: value_map.get(x, x) if pd.notna(x) and x in value_map else x)
                        fixes_applied.append({'type': 'llm_compliance_fix', 'column': column, 'action': f'Fixed {len(sample_values)} {format_type} format violations using LLM', 'format_type': format_type})
                        logger.info('LLM compliance fix completed', column=column, format_type=format_type)
            except Exception as e:
                logger.warning('LLM compliance fix failed', column=column, error=str(e))
                try:
                    fixed_df[column] = fixed_df[column].astype(str).str.strip()
                    fixes_applied.append({'type': 'rule_based_compliance_cleaning', 'column': column, 'action': 'Applied basic cleaning (LLM error)', 'format_type': format_type})
                except:
                    pass
                continue
        return (fixed_df, fixes_applied)

    def generate_fix_proposals(self, df: pd.DataFrame, issues: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        proposals = []
        logger.info('Generating fix proposals', total_issues=len(issues), rows=len(df))
        issue_types = {}
        for issue in issues:
            issue_type = issue.get('type', 'unknown')
            if issue_type not in issue_types:
                issue_types[issue_type] = []
            issue_types[issue_type].append(issue)
        fix_id_counter = 1
        for issue_type, type_issues in issue_types.items():
            for issue in type_issues:
                column = issue.get('column')
                severity = issue.get('severity', 'medium')
                message = issue.get('message', '')
                proposal = {'fix_id': f'fix_{fix_id_counter}', 'issue_type': issue_type, 'issue_subtype': issue.get('subtype'), 'column': column, 'severity': severity, 'description': message, 'affected_rows': 0, 'confidence': issue.get('confidence', 0.8), 'fix_category': self._get_fix_category(issue_type)}
                if column and column in df.columns:
                    sample_before = df[column].dropna().head(3).tolist()
                    proposal['before_example'] = sample_before[0] if sample_before else None
                    if issue_type == 'duplicates':
                        proposal['affected_rows'] = int(df.duplicated().sum())
                    elif issue_type == 'high_null_percentage':
                        proposal['affected_rows'] = int(df[column].isna().sum())
                    elif issue_type == 'outliers' and column:
                        if pd.api.types.is_numeric_dtype(df[column]):
                            Q1 = df[column].quantile(0.25)
                            Q3 = df[column].quantile(0.75)
                            IQR = Q3 - Q1
                            if IQR > 0:
                                lower = Q1 - 1.5 * IQR
                                upper = Q3 + 1.5 * IQR
                                proposal['affected_rows'] = int(((df[column] < lower) | (df[column] > upper)).sum())
                    proposal['after_example'] = self._generate_after_example(df, column, issue_type)
                proposals.append(proposal)
                fix_id_counter += 1
        logger.info('Fix proposals generated', total_proposals=len(proposals))
        return proposals

    def _get_fix_category(self, issue_type: str) -> str:
        category_map = {'high_null_percentage': 'nulls', 'duplicates': 'duplicates', 'outliers': 'outliers', 'invalid_format': 'format', 'inconsistent_format': 'format', 'potential_type_mismatch': 'type', 'compliance_format_violation': 'compliance'}
        return category_map.get(issue_type, 'general')

    def _generate_after_example(self, df: pd.DataFrame, column: str, issue_type: str) -> Any:
        if column not in df.columns:
            return None
        sample = df[column].dropna().head(1)
        if len(sample) == 0:
            return None
        original = sample.iloc[0]
        if issue_type == 'high_null_percentage':
            if pd.api.types.is_numeric_dtype(df[column]):
                return df[column].median() if not df[column].isna().all() else 0
            else:
                return ''
        elif issue_type == 'outliers':
            if pd.api.types.is_numeric_dtype(df[column]):
                Q1 = df[column].quantile(0.25)
                Q3 = df[column].quantile(0.75)
                IQR = Q3 - Q1
                if IQR > 0:
                    lower = Q1 - 1.5 * IQR
                    upper = Q3 + 1.5 * IQR
                    if original < lower:
                        return lower
                    elif original > upper:
                        return upper
        elif issue_type in ['invalid_format', 'inconsistent_format']:
            if isinstance(original, str):
                return original.strip()
        return original

    def apply_selected_fixes(self, df: pd.DataFrame, issues: List[Dict[str, Any]], approved_fix_ids: List[str], fix_proposals: List[Dict[str, Any]]) -> Tuple[pd.DataFrame, List[Dict[str, Any]]]:
        fix_id_to_proposal = {p.get('fix_id'): p for p in fix_proposals if p.get('fix_id')}
        approved_issues = []
        for fix_id in approved_fix_ids:
            proposal = fix_id_to_proposal.get(fix_id)
            if not proposal:
                logger.warning('Fix proposal not found', fix_id=fix_id)
                continue
            issue_type = proposal.get('issue_type')
            column = proposal.get('column')
            for issue in issues:
                if issue.get('type') == issue_type:
                    if column:
                        if issue.get('column') == column:
                            approved_issues.append(issue)
                            break
                    elif not issue.get('column'):
                        approved_issues.append(issue)
                        break
        fixed_df = self.apply_all_fixes(df, approved_issues)
        fixes_applied_list = []
        if hasattr(fixed_df, 'attrs') and 'fixes_applied' in fixed_df.attrs:
            fixes_applied_list = fixed_df.attrs.get('fixes_applied', [])
        return (fixed_df, fixes_applied_list)