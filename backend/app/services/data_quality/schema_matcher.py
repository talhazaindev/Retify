from typing import Any, Dict, List
from difflib import SequenceMatcher
from app.core.logging import get_logger
logger = get_logger(__name__)

class SchemaMatcher:

    def detect_schema_issues(self, columns: List[str], schema_detection: Dict[str, Any] | None=None) -> List[Dict[str, Any]]:
        issues = []
        logger.info('Schema matching: Starting schema issue detection', total_columns=len(columns), has_schema_detection=bool(schema_detection))
        normalization_issues = self._detect_normalization_issues(columns)
        issues.extend(normalization_issues)
        cleaning_issues = self._detect_cleaning_issues(columns)
        issues.extend(cleaning_issues)
        similarity_issues = self._detect_similarity_issues(columns)
        issues.extend(similarity_issues)
        if schema_detection:
            canonical_issues = self._detect_canonical_mapping_issues(schema_detection)
            issues.extend(canonical_issues)
        logger.info('Schema matching: Schema issue detection completed', total_issues=len(issues), issue_types=[issue.get('type') for issue in issues])
        return issues

    def _detect_normalization_issues(self, columns: List[str]) -> List[Dict[str, Any]]:
        issues = []
        has_lower = any((col.islower() for col in columns))
        has_upper = any((col.isupper() for col in columns))
        has_mixed = any((not col.islower() and (not col.isupper()) and col.isalpha() for col in columns))
        if has_lower and has_upper or (has_mixed and (has_lower or has_upper)):
            issues.append({'type': 'schema_normalization', 'subtype': 'inconsistent_casing', 'severity': 'medium', 'message': 'Column names have inconsistent casing (mix of lowercase, uppercase, and mixed case)', 'affected_count': len(columns), 'examples': [col for col in columns if not col.islower() and (not col.isupper())][:3]})
        has_snake_case = any(('_' in col for col in columns))
        has_camel_case = any((col[0].isupper() and any((c.isupper() for c in col[1:])) for col in columns if len(col) > 1))
        has_spaces = any((' ' in col for col in columns))
        has_hyphens = any(('-' in col for col in columns))
        conventions = []
        if has_snake_case:
            conventions.append('snake_case')
        if has_camel_case:
            conventions.append('camelCase')
        if has_spaces:
            conventions.append('spaces')
        if has_hyphens:
            conventions.append('hyphens')
        if len(conventions) > 1:
            issues.append({'type': 'schema_normalization', 'subtype': 'inconsistent_naming_convention', 'severity': 'medium', 'message': f"Column names use multiple naming conventions: {', '.join(conventions)}", 'affected_count': len(columns), 'examples': [col for col in columns if any((c in col for c in [' ', '-', '_']))][:3]})
        return issues

    def _detect_cleaning_issues(self, columns: List[str]) -> List[Dict[str, Any]]:
        issues = []
        dirty_columns = []
        for col in columns:
            if col != col.strip():
                dirty_columns.append(col)
            elif '  ' in col:
                dirty_columns.append(col)
            elif any((c in col for c in ['!', '@', '#', '$', '%', '^', '&', '*', '(', ')', '+', '=', '[', ']', '{', '}', '|', '\\', ':', ';', '"', "'", '<', '>', ',', '.', '?', '/'])):
                dirty_columns.append(col)
        if dirty_columns:
            issues.append({'type': 'schema_cleaning', 'subtype': 'dirty_column_names', 'severity': 'high', 'message': f'Found {len(dirty_columns)} column names with extra spaces or special characters', 'affected_count': len(dirty_columns), 'examples': dirty_columns[:5]})
        return issues

    def _detect_similarity_issues(self, columns: List[str]) -> List[Dict[str, Any]]:
        issues = []
        normalized = {}
        for col in columns:
            normalized[col] = col.lower().strip().replace('_', '').replace('-', '').replace(' ', '')
        similar_groups = []
        processed = set()
        for i, col1 in enumerate(columns):
            if col1 in processed:
                continue
            similar = [col1]
            norm1 = normalized[col1]
            for j, col2 in enumerate(columns[i + 1:], i + 1):
                if col2 in processed:
                    continue
                norm2 = normalized[col2]
                similarity = SequenceMatcher(None, norm1, norm2).ratio()
                if similarity >= 0.8 and norm1 != norm2:
                    similar.append(col2)
                    processed.add(col2)
            if len(similar) > 1:
                similar_groups.append(similar)
                processed.add(col1)
        if similar_groups:
            for group in similar_groups:
                issues.append({'type': 'schema_similarity', 'subtype': 'similar_column_names', 'severity': 'medium', 'message': f"Similar column names detected that might represent the same field: {', '.join(group)}", 'affected_count': len(group), 'examples': group})
        return issues

    def _detect_canonical_mapping_issues(self, schema_detection: Dict[str, Any]) -> List[Dict[str, Any]]:
        issues = []
        fields = schema_detection.get('fields', [])
        if not fields:
            return issues
        low_confidence = [field for field in fields if field.get('confidence', 1.0) < 0.7]
        if low_confidence:
            issues.append({'type': 'schema_canonical_mapping', 'subtype': 'low_confidence_mapping', 'severity': 'high', 'message': f'Found {len(low_confidence)} fields with low confidence mappings (< 0.7)', 'affected_count': len(low_confidence), 'examples': [f"{f.get('source_field', 'unknown')} -> {f.get('canonical_field', 'unknown')} (confidence: {f.get('confidence', 0):.2f})" for f in low_confidence[:5]]})
        missing_canonical = [field for field in fields if not field.get('canonical_field') or field.get('canonical_field') == '']
        if missing_canonical:
            issues.append({'type': 'schema_canonical_mapping', 'subtype': 'missing_canonical_mapping', 'severity': 'high', 'message': f'Found {len(missing_canonical)} fields without canonical field mappings', 'affected_count': len(missing_canonical), 'examples': [f.get('source_field', 'unknown') for f in missing_canonical[:5]]})
        canonical_to_sources = {}
        for field in fields:
            canonical = field.get('canonical_field')
            if canonical:
                if canonical not in canonical_to_sources:
                    canonical_to_sources[canonical] = []
                canonical_to_sources[canonical].append(field.get('source_field'))
        ambiguous = {canonical: sources for canonical, sources in canonical_to_sources.items() if len(sources) > 1}
        if ambiguous:
            issues.append({'type': 'schema_canonical_mapping', 'subtype': 'ambiguous_mapping', 'severity': 'medium', 'message': f'Found {len(ambiguous)} canonical fields mapped from multiple source fields', 'affected_count': sum((len(sources) for sources in ambiguous.values())), 'examples': [f"{canonical}: {', '.join(sources)}" for canonical, sources in list(ambiguous.items())[:5]]})
        return issues