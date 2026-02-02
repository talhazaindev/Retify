from typing import Any, Dict, List
import pandas as pd
from app.core.logging import get_logger
logger = get_logger(__name__)

class EntityResolver:

    def __init__(self):
        pass

    def detect_entity_issues(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        issues = []
        logger.info('Entity resolution: Starting entity issue detection', rows=len(df), columns=len(df.columns))
        if df.empty:
            return issues
        missing_id_issues = self._detect_missing_identifiers(df)
        issues.extend(missing_id_issues)
        duplicate_entity_issues = self._detect_duplicate_entities(df)
        issues.extend(duplicate_entity_issues)
        similar_entity_issues = self._detect_similar_entities(df)
        issues.extend(similar_entity_issues)
        inconsistent_issues = self._detect_inconsistent_representations(df)
        issues.extend(inconsistent_issues)
        logger.info('Entity resolution: Entity issue detection completed', total_issues=len(issues), issue_types=[issue.get('type') for issue in issues])
        return issues

    def _detect_missing_identifiers(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        issues = []
        id_columns = [col for col in df.columns if any((keyword in col.lower() for keyword in ['id', 'code', 'key', 'uuid', 'identifier', 'sku']))]
        if not id_columns:
            name_columns = [col for col in df.columns if any((keyword in col.lower() for keyword in ['name', 'title', 'label']))]
            if name_columns:
                for name_col in name_columns:
                    unique_ratio = df[name_col].nunique() / len(df[name_col].dropna()) if len(df[name_col].dropna()) > 0 else 0
                    if unique_ratio > 0.9:
                        issues.append({'type': 'entity_missing_identifier', 'subtype': 'no_id_column', 'severity': 'medium', 'message': f"No ID column found. Column '{name_col}' has high uniqueness ({unique_ratio * 100:.1f}%) and might serve as identifier", 'affected_count': 1, 'suggested_identifier': name_col})
        else:
            for id_col in id_columns:
                null_count = df[id_col].isna().sum()
                if null_count > 0:
                    null_pct = null_count / len(df) * 100
                    if null_pct > 5:
                        issues.append({'type': 'entity_missing_identifier', 'subtype': 'null_identifiers', 'severity': 'high', 'column': id_col, 'message': f"Entity identifier column '{id_col}' has {null_count} null values ({null_pct:.1f}%)", 'affected_count': null_count, 'affected_percentage': null_pct})
        return issues

    def _detect_duplicate_entities(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        issues = []
        id_columns = [col for col in df.columns if any((keyword in col.lower() for keyword in ['id', 'code', 'key', 'sku']))]
        name_columns = [col for col in df.columns if any((keyword in col.lower() for keyword in ['name', 'title', 'label', 'description']))]
        
        for id_col in id_columns:
            duplicates = df[df.duplicated(subset=[id_col], keep=False)]
            if len(duplicates) > 0:
                unique_duplicate_ids = duplicates[id_col].nunique()
                issues.append({
                    'type': 'entity_duplicate', 
                    'subtype': 'duplicate_ids', 
                    'severity': 'high', 
                    'column': id_col, 
                    'message': f'Found {unique_duplicate_ids} duplicate {id_col} values with different associated data', 
                    'affected_count': len(duplicates), 
                    'affected_percentage': len(duplicates) / len(df) * 100
                })
        
        for name_col in name_columns:
            try:
                from rapidfuzz import fuzz, process
                
                unique_names = df[name_col].dropna().unique()
                if len(unique_names) < 2:
                    continue
                
                if len(unique_names) > 500:
                    logger.info('Entity resolution: Too many unique names for fuzzy matching, using exact match only', 
                              column=name_col, unique_count=len(unique_names))
                    name_groups = df.groupby(name_col).size()
                    duplicate_names = name_groups[name_groups > 1]
                    if len(duplicate_names) > 0:
                        issues.append({
                            'type': 'entity_duplicate', 
                            'subtype': 'duplicate_names', 
                            'severity': 'medium', 
                            'column': name_col, 
                            'message': f'Found {len(duplicate_names)} {name_col} values appearing multiple times - might be duplicate entities', 
                            'affected_count': len(duplicate_names), 
                            'affected_percentage': len(duplicate_names) / len(df) * 100
                        })
                    continue
                
                fuzzy_duplicates = []
                processed = set()
                
                for name1 in unique_names:
                    if name1 in processed:
                        continue
                    
                    name1_str = str(name1).strip()
                    if not name1_str:
                        continue
                    
                    matches = process.extract(
                        name1_str,
                        [str(n).strip() for n in unique_names if n != name1 and n not in processed],
                        scorer=fuzz.token_sort_ratio,
                        limit=10,
                        score_cutoff=85
                    )
                    
                    for match_name, score, _ in matches:
                        if score >= 85:
                            fuzzy_duplicates.append((name1_str, match_name, score))
                            processed.add(match_name)
                    
                    if matches:
                        processed.add(name1)
                
                if fuzzy_duplicates:
                    issues.append({
                        'type': 'entity_duplicate', 
                        'subtype': 'fuzzy_duplicate_names', 
                        'severity': 'medium', 
                        'column': name_col, 
                        'message': f'Found {len(fuzzy_duplicates)} pairs of similar {name_col} values (fuzzy match >= 85%) - likely duplicate entities', 
                        'affected_count': len(fuzzy_duplicates) * 2, 
                        'affected_percentage': (len(fuzzy_duplicates) * 2) / len(df) * 100,
                        'examples': [f"'{pair[0]}' ≈ '{pair[1]}' ({pair[2]:.0f}%)" for pair in fuzzy_duplicates[:5]],
                        'detection_method': 'fuzzy_matching'
                    })
                
                name_groups = df.groupby(name_col).size()
                duplicate_names = name_groups[name_groups > 1]
                if len(duplicate_names) > 0:
                    issues.append({
                        'type': 'entity_duplicate', 
                        'subtype': 'exact_duplicate_names', 
                        'severity': 'medium', 
                        'column': name_col, 
                        'message': f'Found {len(duplicate_names)} {name_col} values appearing multiple times (exact match)', 
                        'affected_count': len(duplicate_names), 
                        'affected_percentage': len(duplicate_names) / len(df) * 100,
                        'detection_method': 'exact_matching'
                    })
                    
            except ImportError:
                logger.warning('rapidfuzz not available, using exact match only', column=name_col)
                name_groups = df.groupby(name_col).size()
                duplicate_names = name_groups[name_groups > 1]
                if len(duplicate_names) > 0:
                    issues.append({
                        'type': 'entity_duplicate', 
                        'subtype': 'duplicate_names', 
                        'severity': 'medium', 
                        'column': name_col, 
                        'message': f'Found {len(duplicate_names)} {name_col} values appearing multiple times - might be duplicate entities', 
                        'affected_count': len(duplicate_names), 
                        'affected_percentage': len(duplicate_names) / len(df) * 100
                    })
            except Exception as e:
                logger.warning('Fuzzy duplicate detection failed, using exact match', column=name_col, error=str(e))
                name_groups = df.groupby(name_col).size()
                duplicate_names = name_groups[name_groups > 1]
                if len(duplicate_names) > 0:
                    issues.append({
                        'type': 'entity_duplicate', 
                        'subtype': 'duplicate_names', 
                        'severity': 'medium', 
                        'column': name_col, 
                        'message': f'Found {len(duplicate_names)} {name_col} values appearing multiple times', 
                        'affected_count': len(duplicate_names), 
                        'affected_percentage': len(duplicate_names) / len(df) * 100
                    })
        
        return issues

    def _detect_similar_entities(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        issues = []
        name_columns = [col for col in df.columns if any((keyword in col.lower() for keyword in ['name', 'title', 'label', 'description', 'product']))]
        if not name_columns:
            return issues
        
        for name_col in name_columns[:1]:
            try:
                unique_names = df[name_col].dropna().unique()
                if len(unique_names) > 200:
                    logger.info('Entity resolution: Skipping similarity check (too many entities for diagnosis)', 
                              column=name_col, unique_count=len(unique_names))
                    continue
                
                try:
                    from rapidfuzz import fuzz, process
                    
                    similar_pairs = []
                    processed = set()
                    
                    for name1 in unique_names:
                        if name1 in processed:
                            continue
                        
                        name1_str = str(name1).strip()
                        if not name1_str:
                            continue
                        
                        matches = process.extract(
                            name1_str,
                            [str(n).strip() for n in unique_names if n != name1 and n not in processed],
                            scorer=fuzz.token_sort_ratio,
                            limit=5,
                            score_cutoff=85
                        )
                        
                        for match_name, score, _ in matches:
                            if score >= 85:
                                similar_pairs.append((name1_str, match_name, score))
                                processed.add(match_name)
                        
                        if matches:
                            processed.add(name1)
                    
                    if similar_pairs:
                        issues.append({
                            'type': 'entity_similar', 
                            'subtype': 'similar_entity_names', 
                            'severity': 'medium', 
                            'column': name_col, 
                            'message': f'Found {len(similar_pairs)} pairs of similar {name_col} values (fuzzy similarity >= 85%) - might be duplicate entities', 
                            'affected_count': len(similar_pairs) * 2, 
                            'examples': [f"'{pair[0]}' ≈ '{pair[1]}' ({pair[2]:.0f}%)" for pair in similar_pairs[:5]],
                            'detection_method': 'fuzzy_matching'
                        })
                        
                except ImportError:
                    from difflib import SequenceMatcher
                    similar_pairs = []
                    processed = set()
                    
                    for i, name1 in enumerate(unique_names):
                        if name1 in processed:
                            continue
                        name1_norm = str(name1).lower().strip()
                        for name2 in unique_names[i + 1:]:
                            if name2 in processed:
                                continue
                            name2_norm = str(name2).lower().strip()
                            if name1_norm == name2_norm:
                                continue
                            similarity = SequenceMatcher(None, name1_norm, name2_norm).ratio()
                            if similarity >= 0.85:
                                similar_pairs.append((name1, name2, similarity))
                                processed.add(name2)
                        if similar_pairs:
                            processed.add(name1)
                    
                    if similar_pairs:
                        issues.append({
                            'type': 'entity_similar', 
                            'subtype': 'similar_entity_names', 
                            'severity': 'medium', 
                            'column': name_col, 
                            'message': f'Found {len(similar_pairs)} pairs of similar {name_col} values (similarity >= 85%) - might be duplicate entities', 
                            'affected_count': len(similar_pairs) * 2, 
                            'examples': [f"'{pair[0]}' ≈ '{pair[1]}' ({pair[2] * 100:.0f}%)" for pair in similar_pairs[:5]],
                            'detection_method': 'sequence_matcher_fallback'
                        })
                        
            except Exception as e:
                logger.warning('Entity resolution: Failed to detect similar entities', column=name_col, error=str(e))
                continue
        
        return issues

    def _detect_inconsistent_representations(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        issues = []
        name_columns = [col for col in df.columns if any((keyword in col.lower() for keyword in ['name', 'title', 'label']))]
        for name_col in name_columns:
            if df[name_col].dtype == 'object':
                unique_values = df[name_col].dropna().unique()
                if len(unique_values) > 1:
                    normalized = {}
                    for val in unique_values:
                        norm = str(val).lower().strip()
                        if norm not in normalized:
                            normalized[norm] = []
                        normalized[norm].append(val)
                    inconsistent = {k: v for k, v in normalized.items() if len(v) > 1}
                    if inconsistent:
                        total_inconsistent = sum((len(v) for v in inconsistent.values()))
                        issues.append({'type': 'entity_inconsistent', 'subtype': 'inconsistent_casing', 'severity': 'low', 'column': name_col, 'message': f'Column {name_col} has inconsistent casing for {len(inconsistent)} entity names', 'affected_count': total_inconsistent, 'examples': [f'{v[0]} vs {v[1]}' for v in list(inconsistent.values())[:3]]})
        return issues