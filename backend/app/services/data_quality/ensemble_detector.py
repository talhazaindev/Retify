from typing import Any, Dict, List, Set, Tuple
import pandas as pd
import re
from collections import defaultdict
from app.core.logging import get_logger

logger = get_logger(__name__)


class EnsembleDetector:

    def __init__(self):
        self.consensus_threshold = 0.6
        self.confidence_boost = 0.1
        self.message_similarity_threshold = 0.85
        self.example_overlap_threshold = 0.5

    def aggregate_issues(self, all_issues: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        logger.info('Ensemble detection: Starting issue aggregation', total_issues=len(all_issues))
        if not all_issues:
            return []

        pre_deduped = self._pre_deduplicate_exact_matches(all_issues)
        logger.info('Ensemble detection: Pre-deduplication completed', original=len(all_issues), after_pre_dedup=len(pre_deduped))
        
        normalized_issues = self._normalize_issues(pre_deduped)
        grouped_issues = self._group_similar_issues(normalized_issues)
        merged_groups = self._merge_similar_groups(grouped_issues)
        aggregated = self._aggregate_grouped_issues(merged_groups)
        deduplicated = self._final_deduplication(aggregated)
        prioritized = self._prioritize_issues(deduplicated)

        logger.info('Ensemble detection: Issue aggregation completed', 
                   original_count=len(all_issues),
                   normalized_count=len(normalized_issues),
                   grouped_count=len(grouped_issues),
                   merged_count=len(merged_groups),
                   aggregated_count=len(aggregated),
                   final_count=len(prioritized),
                   reduction_pct=((len(all_issues) - len(prioritized)) / len(all_issues) * 100) if all_issues else 0)

        return prioritized

    def _pre_deduplicate_exact_matches(self, issues: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        seen = {}
        deduplicated = []
        
        for issue in issues:
            issue_type = issue.get('type', '')
            subtype = issue.get('subtype', '')
            column = issue.get('column', '')
            message = issue.get('message', '')
            
            examples = self._extract_examples(issue)
            examples_tuple = tuple(sorted(examples)) if examples else tuple()
            
            key = (issue_type, subtype, column, message[:200], examples_tuple)
            
            if key in seen:
                seen[key]['count'] = seen[key].get('count', 1) + 1
            else:
                seen[key] = issue.copy()
                seen[key]['count'] = 1
                deduplicated.append(seen[key])
        
        for issue in deduplicated:
            count = issue.pop('count', 1)
            if count > 1:
                issue['detection_count'] = count
        
        return deduplicated

    def _normalize_issues(self, issues: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        normalized = []
        for issue in issues:
            normalized_issue = issue.copy()
            column = issue.get('column', 'unknown')
            if column and column != 'unknown':
                normalized_issue['normalized_column'] = self._normalize_column_name(column)
            else:
                normalized_issue['normalized_column'] = 'multiple_columns'
            
            message = issue.get('message', '')
            normalized_issue['normalized_message'] = self._normalize_message(message)
            
            normalized_issue['message_keywords'] = self._extract_keywords(message)
            
            examples = self._extract_examples(issue)
            normalized_issue['normalized_examples'] = examples
            
            normalized.append(normalized_issue)
        
        return normalized

    def _normalize_column_name(self, column: str) -> str:
        if not column or column.lower() in ['multiple columns', 'unknown']:
            return 'multiple_columns'
        return column.lower().strip().replace(' ', '_').replace('-', '_').replace('|', '_')

    def _normalize_message(self, message: str) -> str:
        if not message:
            return ''
        normalized = message.lower()
        normalized = re.sub(r'\d+', 'NUM', normalized)
        normalized = re.sub(r'[^\w\s]', '', normalized)
        normalized = re.sub(r'\s+', ' ', normalized)
        return normalized.strip()

    def _extract_keywords(self, message: str) -> Set[str]:
        if not message:
            return set()
        keywords = set()
        words = re.findall(r'\b\w{4,}\b', message.lower())
        stop_words = {'found', 'column', 'contains', 'values', 'detected', 'multiple', 'columns', 'affected'}
        keywords = {w for w in words if w not in stop_words}
        return keywords

    def _extract_examples(self, issue: Dict[str, Any]) -> Set[str]:
        examples = set()
        if 'examples' in issue:
            if isinstance(issue['examples'], list):
                examples.update(str(e).lower().strip() for e in issue['examples'])
            elif isinstance(issue['examples'], dict):
                for value in issue['examples'].values():
                    if isinstance(value, list):
                        examples.update(str(e).lower().strip() for e in value)
        if 'sample_values' in issue:
            if isinstance(issue['sample_values'], list):
                examples.update(str(e).lower().strip() for e in issue['sample_values'])
        return examples

    def _group_similar_issues(self, issues: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        groups = defaultdict(list)

        for issue in issues:
            issue_type = issue.get('type', 'unknown')
            normalized_column = issue.get('normalized_column', 'unknown')
            subtype = issue.get('subtype', 'general')
            
            examples = issue.get('normalized_examples', set())
            
            if normalized_column == 'multiple_columns':
                if examples and len(examples) > 0:
                    examples_hash = hash(tuple(sorted(examples))) % 10000
                    primary_key = f"{issue_type}_{normalized_column}_{subtype}_{examples_hash}"
                else:
                    msg_keywords = issue.get('message_keywords', set())
                    if msg_keywords:
                        keyword_hash = hash(tuple(sorted(msg_keywords))) % 10000
                        primary_key = f"{issue_type}_{normalized_column}_{subtype}_{keyword_hash}"
                    else:
                        normalized_msg = issue.get('normalized_message', '')
                        msg_hash = hash(normalized_msg) % 10000
                        primary_key = f"{issue_type}_{normalized_column}_{subtype}_{msg_hash}"
            else:
                if examples and len(examples) > 0:
                    examples_hash = hash(tuple(sorted(examples))) % 10000
                    primary_key = f"{issue_type}_{normalized_column}_{subtype}_{examples_hash}"
                else:
                    primary_key = f"{issue_type}_{normalized_column}_{subtype}"
            
            groups[primary_key].append(issue)

        return dict(groups)

    def _merge_similar_groups(self, grouped_issues: Dict[str, List[Dict[str, Any]]]) -> Dict[str, List[Dict[str, Any]]]:
        merged = {}
        processed = set()
        
        group_keys = list(grouped_issues.keys())
        
        for i, key1 in enumerate(group_keys):
            if key1 in processed:
                continue
            
            merged_group = grouped_issues[key1].copy()
            processed.add(key1)
            
            for j, key2 in enumerate(group_keys[i+1:], i+1):
                if key2 in processed:
                    continue
                
                if self._are_groups_similar(grouped_issues[key1], grouped_issues[key2]):
                    merged_group.extend(grouped_issues[key2])
                    processed.add(key2)
            
            merged[key1] = merged_group
        
        return merged

    def _are_groups_similar(self, group1: List[Dict[str, Any]], group2: List[Dict[str, Any]]) -> bool:
        if not group1 or not group2:
            return False
        
        issue1 = group1[0]
        issue2 = group2[0]
        
        if issue1.get('type') != issue2.get('type'):
            return False
        
        if issue1.get('subtype') != issue2.get('subtype'):
            return False
        
        col1 = issue1.get('normalized_column', '')
        col2 = issue2.get('normalized_column', '')
        
        both_multiple = (col1 == 'multiple_columns' and col2 == 'multiple_columns')
        
        if not both_multiple:
            if col1 != col2:
                return False
        
        msg1 = issue1.get('normalized_message', '')
        msg2 = issue2.get('normalized_message', '')
        
        if msg1 and msg2:
            similarity = self._calculate_message_similarity(msg1, msg2)
            if similarity >= self.message_similarity_threshold:
                return True
            if both_multiple and similarity >= 0.75:
                return True
        
        keywords1 = issue1.get('message_keywords', set())
        keywords2 = issue2.get('message_keywords', set())
        
        if keywords1 and keywords2:
            overlap = len(keywords1 & keywords2) / max(len(keywords1 | keywords2), 1)
            if overlap >= 0.7:
                return True
            if both_multiple and overlap >= 0.5:
                return True
        
        examples1 = issue1.get('normalized_examples', set())
        examples2 = issue2.get('normalized_examples', set())
        
        if examples1 and examples2:
            if len(examples1) == len(examples2) and examples1 == examples2:
                return True
            overlap = len(examples1 & examples2) / max(len(examples1 | examples2), 1)
            if overlap >= self.example_overlap_threshold:
                return True
            if both_multiple and overlap >= 0.3:
                return True
            if both_multiple and len(examples1 & examples2) >= 3:
                return True
        
        if both_multiple:
            if msg1 and msg2 and len(msg1) > 20 and len(msg2) > 20:
                if msg1[:50] == msg2[:50]:
                    return True
        
        return False

    def _calculate_message_similarity(self, msg1: str, msg2: str) -> float:
        if not msg1 or not msg2:
            return 0.0
        
        try:
            from rapidfuzz import fuzz
            return fuzz.ratio(msg1, msg2) / 100.0
        except ImportError:
            from difflib import SequenceMatcher
            return SequenceMatcher(None, msg1, msg2).ratio()

    def _aggregate_grouped_issues(self, grouped_issues: Dict[str, List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
        aggregated = []

        for group_key, group_issues in grouped_issues.items():
            if len(group_issues) == 1:
                issue = group_issues[0].copy()
                issue.pop('normalized_column', None)
                issue.pop('normalized_message', None)
                issue.pop('message_keywords', None)
                issue.pop('normalized_examples', None)
                aggregated.append(issue)
                continue

            base_issue = group_issues[0].copy()

            severities = [issue.get('severity', 'low') for issue in group_issues]
            severity_weights = {'critical': 4, 'high': 3, 'medium': 2, 'low': 1, 'info': 0.5}
            severity_scores = [severity_weights.get(s, 1) for s in severities]
            max_severity_idx = severity_scores.index(max(severity_scores))
            base_issue['severity'] = severities[max_severity_idx]

            affected_counts = [issue.get('affected_count', 0) for issue in group_issues if issue.get('affected_count', 0) > 0]
            if affected_counts:
                base_issue['affected_count'] = max(affected_counts)
            else:
                base_issue['affected_count'] = len(group_issues)

            affected_percentages = [issue.get('affected_percentage', 0) for issue in group_issues if 'affected_percentage' in issue and issue.get('affected_percentage', 0) > 0]
            if affected_percentages:
                base_issue['affected_percentage'] = max(affected_percentages)

            all_examples = []
            all_columns = set()
            for issue in group_issues:
                col = issue.get('column', '')
                if col and col not in ['Multiple columns', 'unknown', '']:
                    all_columns.add(col)
                
                if 'examples' in issue:
                    if isinstance(issue['examples'], list):
                        all_examples.extend(issue['examples'])
                    elif isinstance(issue['examples'], dict):
                        for key, value in issue['examples'].items():
                            if isinstance(value, list):
                                all_examples.extend(value)
                if 'sample_values' in issue:
                    if isinstance(issue['sample_values'], list):
                        all_examples.extend(issue['sample_values'])

            if all_examples:
                unique_examples = []
                seen = set()
                for ex in all_examples:
                    ex_str = str(ex).lower().strip()
                    if ex_str and ex_str not in seen:
                        unique_examples.append(ex)
                        seen.add(ex_str)
                base_issue['examples'] = unique_examples[:10]

            if len(all_columns) == 1:
                base_issue['column'] = list(all_columns)[0]
            elif len(all_columns) > 1:
                base_issue['column'] = 'Multiple columns'
                if 'examples' not in base_issue:
                    base_issue['examples'] = list(all_columns)[:5]

            base_issue['detection_count'] = len(group_issues)
            base_issue['consensus_confidence'] = min(1.0, 0.7 + (len(group_issues) - 1) * self.confidence_boost)

            messages = [issue.get('message', '') for issue in group_issues if issue.get('message')]
            if messages:
                unique_messages = list(set(messages))
                if len(unique_messages) == 1:
                    base_issue['message'] = unique_messages[0]
                else:
                    base_issue['message'] = unique_messages[0]
                    if len(group_issues) > 1:
                        base_issue['message'] = f"{base_issue['message']} (detected {len(group_issues)} times)"

            base_issue.pop('normalized_column', None)
            base_issue.pop('normalized_message', None)
            base_issue.pop('message_keywords', None)
            base_issue.pop('normalized_examples', None)

            aggregated.append(base_issue)

        return aggregated

    def _final_deduplication(self, aggregated: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        deduplicated = []
        seen_signatures = set()
        seen_content = set()

        for issue in aggregated:
            signature = self._create_dedup_signature(issue)
            
            content_key = self._create_content_key(issue)
            
            if signature in seen_signatures or content_key in seen_content:
                logger.debug('Ensemble detection: Removed duplicate issue', signature=signature, type=issue.get('type'), column=issue.get('column'))
                continue
            
            seen_signatures.add(signature)
            seen_content.add(content_key)
            deduplicated.append(issue)

        return deduplicated

    def _create_content_key(self, issue: Dict[str, Any]) -> str:
        issue_type = issue.get('type', '')
        subtype = issue.get('subtype', '')
        column = issue.get('column', '')
        
        examples = self._extract_examples(issue)
        examples_str = ','.join(sorted(examples)[:10]) if examples else ''
        
        if examples_str:
            if column and column.lower() not in ['multiple columns', 'unknown', '']:
                return f"{issue_type}:{subtype}:{self._normalize_column_name(column)}:{examples_str}"
            else:
                return f"{issue_type}:{subtype}:multiple:{examples_str}"
        else:
            message = issue.get('message', '')
            normalized_msg = self._normalize_message(message)
            msg_prefix = normalized_msg[:100] if len(normalized_msg) > 100 else normalized_msg
            
            if column and column.lower() not in ['multiple columns', 'unknown', '']:
                return f"{issue_type}:{subtype}:{self._normalize_column_name(column)}:{msg_prefix}"
            else:
                return f"{issue_type}:{subtype}:multiple:{msg_prefix}"

    def _create_dedup_signature(self, issue: Dict[str, Any]) -> str:
        issue_type = issue.get('type', 'unknown')
        column = issue.get('column', 'unknown')
        subtype = issue.get('subtype', 'general')
        message = issue.get('message', '')
        
        normalized_msg = self._normalize_message(message)
        msg_hash = hash(normalized_msg) % 10000
        
        if column and column.lower() not in ['multiple columns', 'unknown', '']:
            normalized_col = self._normalize_column_name(column)
            return f"{issue_type}:{normalized_col}:{subtype}:{msg_hash}"
        else:
            examples = self._extract_examples(issue)
            if examples:
                examples_hash = hash(tuple(sorted(examples))) % 10000
                return f"{issue_type}:multiple:{subtype}:{msg_hash}:{examples_hash}"
            else:
                return f"{issue_type}:multiple:{subtype}:{msg_hash}"

    def _prioritize_issues(self, issues: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        def priority_score(issue: Dict[str, Any]) -> float:
            severity_weights = {'critical': 4.0, 'high': 3.0, 'medium': 2.0, 'low': 1.0, 'info': 0.5}
            severity = issue.get('severity', 'low')
            base_score = severity_weights.get(severity, 1.0)

            affected_count = issue.get('affected_count', 0)
            affected_pct = issue.get('affected_percentage', 0)

            count_score = min(1.0, affected_count / 1000.0)
            pct_score = min(1.0, affected_pct / 100.0)

            consensus = issue.get('consensus_confidence', 0.7)
            detection_count = issue.get('detection_count', 1)

            priority = base_score * (1 + count_score + pct_score) * consensus * (1 + 0.1 * detection_count)

            return priority

        sorted_issues = sorted(issues, key=priority_score, reverse=True)
        return sorted_issues

    def detect_consensus_issues(self, issue_sets: List[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
        logger.info('Ensemble detection: Starting consensus detection', issue_set_count=len(issue_sets))
        if not issue_sets or len(issue_sets) < 2:
            return []

        issue_signatures = defaultdict(list)

        for set_idx, issue_set in enumerate(issue_sets):
            for issue in issue_set:
                signature = self._create_issue_signature(issue)
                issue_signatures[signature].append((set_idx, issue))

        consensus_issues = []
        for signature, occurrences in issue_signatures.items():
            if len(occurrences) >= len(issue_sets) * self.consensus_threshold:
                base_issue = occurrences[0][1].copy()
                base_issue['consensus_count'] = len(occurrences)
                base_issue['consensus_ratio'] = len(occurrences) / len(issue_sets)
                base_issue['consensus_confidence'] = min(1.0, 0.8 + (len(occurrences) / len(issue_sets)) * 0.2)

                severities = [occ[1].get('severity', 'low') for occ in occurrences]
                severity_counts = defaultdict(int)
                for s in severities:
                    severity_counts[s] += 1
                most_common_severity = max(severity_counts.items(), key=lambda x: x[1])[0]
                base_issue['severity'] = most_common_severity

                base_issue['message'] = f"{base_issue.get('message', 'Issue')} (consensus: {len(occurrences)}/{len(issue_sets)} detectors agree)"

                consensus_issues.append(base_issue)

        logger.info('Ensemble detection: Consensus detection completed', consensus_issues=len(consensus_issues))
        return consensus_issues

    def _create_issue_signature(self, issue: Dict[str, Any]) -> str:
        issue_type = issue.get('type', 'unknown')
        column = issue.get('column', 'unknown')
        subtype = issue.get('subtype', 'general')
        return f"{issue_type}:{column}:{subtype}"

