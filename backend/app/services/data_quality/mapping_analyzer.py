from typing import Any, Dict, List
from app.core.logging import get_logger
logger = get_logger(__name__)

class MappingAnalyzer:

    def detect_mapping_issues(self, schema_detection: Dict[str, Any] | None) -> List[Dict[str, Any]]:
        issues = []
        if not schema_detection:
            return issues
        logger.info('Mapping analysis: Starting mapping issue detection', has_schema_detection=bool(schema_detection))
        fields = schema_detection.get('fields', [])
        if not fields:
            return issues
        ambiguous_issues = self._detect_ambiguous_mappings(fields)
        issues.extend(ambiguous_issues)
        incorrect_issues = self._detect_incorrect_mappings(fields)
        issues.extend(incorrect_issues)
        missing_required_issues = self._detect_missing_required_mappings(fields)
        issues.extend(missing_required_issues)
        type_mismatch_issues = self._detect_type_mismatches(fields)
        issues.extend(type_mismatch_issues)
        logger.info('Mapping analysis: Mapping issue detection completed', total_issues=len(issues), issue_types=[issue.get('type') for issue in issues])
        return issues

    def _detect_ambiguous_mappings(self, fields: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        issues = []
        canonical_to_sources = {}
        for field in fields:
            canonical = field.get('canonical_field')
            source = field.get('source_field')
            if canonical and source:
                if canonical not in canonical_to_sources:
                    canonical_to_sources[canonical] = []
                canonical_to_sources[canonical].append({'source': source, 'confidence': field.get('confidence', 1.0)})
        ambiguous = {canonical: sources for canonical, sources in canonical_to_sources.items() if len(sources) > 1}
        if ambiguous:
            for canonical, sources in ambiguous.items():
                confidences = [s['confidence'] for s in sources]
                max_conf = max(confidences)
                min_conf = min(confidences)
                if max_conf - min_conf < 0.2:
                    issues.append({'type': 'mapping_ambiguous', 'subtype': 'multiple_sources_same_canonical', 'severity': 'high', 'message': f"Canonical field '{canonical}' is mapped from multiple source fields with similar confidence", 'affected_count': len(sources), 'examples': [f"{s['source']} (conf: {s['confidence']:.2f})" for s in sources], 'canonical_field': canonical, 'source_fields': [s['source'] for s in sources]})
                else:
                    issues.append({'type': 'mapping_ambiguous', 'subtype': 'conflicting_mappings', 'severity': 'medium', 'message': f"Canonical field '{canonical}' has conflicting mappings with different confidence scores", 'affected_count': len(sources), 'examples': [f"{s['source']} (conf: {s['confidence']:.2f})" for s in sources], 'canonical_field': canonical, 'source_fields': [s['source'] for s in sources]})
        return issues

    def _detect_incorrect_mappings(self, fields: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        issues = []
        semantic_rules = {'price': ['price', 'amount', 'cost', 'value', 'total'], 'quantity': ['quantity', 'qty', 'count', 'number'], 'date': ['date', 'time', 'timestamp', 'created', 'updated'], 'id': ['id', 'code', 'key', 'identifier', 'uuid'], 'name': ['name', 'title', 'label', 'description']}
        for field in fields:
            canonical = field.get('canonical_field', '').lower()
            source = field.get('source_field', '').lower()
            confidence = field.get('confidence', 1.0)
            for semantic_category, keywords in semantic_rules.items():
                if semantic_category in canonical:
                    source_matches = any((keyword in source for keyword in keywords))
                    if not source_matches and confidence < 0.6:
                        issues.append({'type': 'mapping_incorrect', 'subtype': 'semantic_mismatch', 'severity': 'high', 'message': f"Source field '{field.get('source_field')}' mapped to '{canonical}' but doesn't match semantic category '{semantic_category}'", 'affected_count': 1, 'canonical_field': field.get('canonical_field'), 'source_field': field.get('source_field'), 'confidence': confidence})
        low_confidence = [field for field in fields if field.get('confidence', 1.0) < 0.5]
        if low_confidence:
            issues.append({'type': 'mapping_incorrect', 'subtype': 'very_low_confidence', 'severity': 'high', 'message': f'Found {len(low_confidence)} mappings with very low confidence (< 0.5) - likely incorrect', 'affected_count': len(low_confidence), 'examples': [f"{f.get('source_field')} -> {f.get('canonical_field')} (conf: {f.get('confidence', 0):.2f})" for f in low_confidence[:5]]})
        return issues

    def _detect_missing_required_mappings(self, fields: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        issues = []
        if not fields:
            return issues
        mapped_canonicals = {field.get('canonical_field', '').lower() for field in fields if field.get('canonical_field')}
        if not mapped_canonicals:
            return issues
        id_like_canonicals = {canonical for canonical in mapped_canonicals if any(keyword in canonical for keyword in ['id', 'code', 'key', 'identifier', 'uuid'])}
        name_like_canonicals = {canonical for canonical in mapped_canonicals if any(keyword in canonical for keyword in ['name', 'title', 'label', 'description'])}
        numeric_canonicals = {canonical for canonical in mapped_canonicals if any(keyword in canonical for keyword in ['price', 'amount', 'cost', 'value', 'quantity', 'qty', 'count', 'number'])}
        date_canonicals = {canonical for canonical in mapped_canonicals if any(keyword in canonical for keyword in ['date', 'time', 'timestamp', 'created', 'updated'])}
        has_identifiers = len(id_like_canonicals) > 0
        has_names = len(name_like_canonicals) > 0
        has_numeric = len(numeric_canonicals) > 0
        has_dates = len(date_canonicals) > 0
        missing_patterns = []
        if has_names and not has_identifiers:
            missing_patterns.append('identifier fields (id, code, key)')
        if has_numeric and not has_dates:
            missing_patterns.append('temporal fields (date, timestamp)')
        if len(mapped_canonicals) > 5 and not has_names:
            missing_patterns.append('descriptive fields (name, title, description)')
        if missing_patterns:
            issues.append({
                'type': 'mapping_missing_required',
                'subtype': 'missing_field_patterns',
                'severity': 'low',
                'message': f"Dataset appears to be missing common field patterns: {', '.join(missing_patterns)}. This may indicate incomplete schema detection.",
                'affected_count': len(missing_patterns),
                'examples': missing_patterns
            })
        return issues

    def _detect_type_mismatches(self, fields: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        issues = []
        type_expectations = {'price': ['float', 'numeric', 'decimal'], 'quantity': ['integer', 'int', 'numeric'], 'date': ['date', 'datetime', 'timestamp'], 'id': ['string', 'integer', 'int'], 'name': ['string', 'text'], 'email': ['string', 'text'], 'phone': ['string', 'text']}
        for field in fields:
            canonical = field.get('canonical_field', '').lower()
            detected_type = field.get('data_type', '').lower()
            for pattern, expected_types in type_expectations.items():
                if pattern in canonical:
                    if detected_type and detected_type not in expected_types:
                        issues.append({'type': 'mapping_type_mismatch', 'subtype': 'unexpected_data_type', 'severity': 'medium', 'message': f"Field '{field.get('source_field')}' mapped to '{canonical}' but has unexpected type '{detected_type}' (expected: {', '.join(expected_types)})", 'affected_count': 1, 'canonical_field': field.get('canonical_field'), 'source_field': field.get('source_field'), 'detected_type': detected_type, 'expected_types': expected_types})
                    break
        return issues