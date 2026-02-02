from typing import Any, Dict, List, Optional, Tuple
from collections import defaultdict
import pandas as pd
import numpy as np
from app.core.logging import get_logger
from app.services.llm.embeddings import EmbeddingService

logger = get_logger(__name__)

class TaxonomyValidator:

    def __init__(self):
        self.embedding_service = None
        self.clustering_threshold = 0.85
        self.min_categories_for_clustering = 5

    def _get_embedding_service(self) -> Optional[EmbeddingService]:
        if self.embedding_service is None:
            try:
                self.embedding_service = EmbeddingService()
            except Exception as e:
                logger.warning('Taxonomy validation: Failed to initialize embedding service', error=str(e))
        return self.embedding_service

    def detect_taxonomy_issues(self, df: pd.DataFrame, schema_detection: Dict[str, Any] | None=None) -> List[Dict[str, Any]]:
        issues = []
        logger.info('Taxonomy validation: Starting taxonomy issue detection', rows=len(df), columns=len(df.columns))
        if df.empty:
            return issues
        category_columns = self._find_category_columns(df, schema_detection)
        if not category_columns:
            return issues
        for col in category_columns:
            mismatch_issues = self._detect_category_mismatches(df, col)
            issues.extend(mismatch_issues)
            hierarchy_issues = self._detect_hierarchy_problems(df, col)
            issues.extend(hierarchy_issues)
            format_issues = self._detect_inconsistent_formats(df, col)
            issues.extend(format_issues)
            missing_issues = self._detect_missing_categories(df, col)
            issues.extend(missing_issues)
            clustering_issues = self._detect_clustering_issues(df, col)
            issues.extend(clustering_issues)
        logger.info('Taxonomy validation: Taxonomy issue detection completed', total_issues=len(issues), issue_types=[issue.get('type') for issue in issues])
        return issues

    def _find_category_columns(self, df: pd.DataFrame, schema_detection: Dict[str, Any] | None) -> List[str]:
        category_columns = []
        for col in df.columns:
            col_lower = col.lower()
            if any((keyword in col_lower for keyword in ['category', 'cat', 'type', 'class', 'group', 'classification', 'taxonomy'])):
                category_columns.append(col)
        if schema_detection:
            fields = schema_detection.get('fields', [])
            for field in fields:
                canonical = field.get('canonical_field', '').lower()
                source = field.get('source_field', '')
                if any((keyword in canonical for keyword in ['category', 'type', 'class'])):
                    if source in df.columns and source not in category_columns:
                        category_columns.append(source)
        return category_columns

    def _detect_category_mismatches(self, df: pd.DataFrame, col: str) -> List[Dict[str, Any]]:
        issues = []
        if df[col].dtype != 'object':
            return issues
        unique_categories = df[col].dropna().unique()
        case_variations = {}
        for cat in unique_categories:
            cat_lower = str(cat).lower().strip()
            if cat_lower not in case_variations:
                case_variations[cat_lower] = []
            case_variations[cat_lower].append(cat)
        inconsistent_casing = {k: v for k, v in case_variations.items() if len(v) > 1 and len(set(v)) > 1}
        if inconsistent_casing:
            issues.append({'type': 'taxonomy_category_mismatch', 'subtype': 'inconsistent_casing', 'severity': 'medium', 'column': col, 'message': f'Column {col} has categories with inconsistent casing', 'affected_count': sum((len(v) for v in inconsistent_casing.values())), 'examples': [f'{v[0]} vs {v[1]}' for v in list(inconsistent_casing.values())[:3]]})
        suspicious = []
        for cat in unique_categories:
            cat_str = str(cat)
            if len(cat_str) > 50:
                suspicious.append(cat_str)
            elif any((c in cat_str for c in ['@', '#', '$', '%', '&', '*', '(', ')', '+', '='])):
                suspicious.append(cat_str)
        if suspicious:
            issues.append({'type': 'taxonomy_category_mismatch', 'subtype': 'suspicious_category_values', 'severity': 'low', 'column': col, 'message': f'Column {col} contains {len(suspicious)} suspicious category values (very long or special characters)', 'affected_count': len(suspicious), 'examples': suspicious[:5]})
        return issues

    def _detect_hierarchy_problems(self, df: pd.DataFrame, col: str) -> List[Dict[str, Any]]:
        issues = []
        if df[col].dtype != 'object':
            return issues
        unique_categories = df[col].dropna().unique()
        hierarchical_categories = []
        flat_categories = []
        for cat in unique_categories:
            cat_str = str(cat)
            if '>' in cat_str or '/' in cat_str or '|' in cat_str:
                hierarchical_categories.append(cat_str)
            else:
                flat_categories.append(cat_str)
        if hierarchical_categories and flat_categories:
            issues.append({'type': 'taxonomy_hierarchy', 'subtype': 'mixed_hierarchy_formats', 'severity': 'medium', 'column': col, 'message': f'Column {col} mixes hierarchical categories (with > or /) and flat categories', 'affected_count': len(hierarchical_categories) + len(flat_categories), 'examples': hierarchical_categories[:3] + flat_categories[:2]})
        if hierarchical_categories:
            separators = {}
            for cat in hierarchical_categories:
                if '>' in cat:
                    separators['>'] = separators.get('>', 0) + 1
                if '/' in cat:
                    separators['/'] = separators.get('/', 0) + 1
                if '|' in cat:
                    separators['|'] = separators.get('|', 0) + 1
            if len(separators) > 1:
                issues.append({'type': 'taxonomy_hierarchy', 'subtype': 'inconsistent_separators', 'severity': 'medium', 'column': col, 'message': f"Column {col} uses multiple separators for hierarchical categories: {', '.join(separators.keys())}", 'affected_count': len(hierarchical_categories), 'examples': hierarchical_categories[:5]})
        if hierarchical_categories:
            parent_categories = set()
            all_parts = set()
            for cat in hierarchical_categories:
                parts = []
                if '>' in cat:
                    parts = [p.strip() for p in cat.split('>')]
                elif '/' in cat:
                    parts = [p.strip() for p in cat.split('/')]
                elif '|' in cat:
                    parts = [p.strip() for p in cat.split('|')]
                if len(parts) > 1:
                    parent_categories.add(parts[0])
                    for part in parts:
                        all_parts.add(part)
            orphaned = []
            for cat in flat_categories:
                if cat in all_parts and cat not in parent_categories:
                    orphaned.append(cat)
            if orphaned:
                issues.append({'type': 'taxonomy_hierarchy', 'subtype': 'orphaned_subcategories', 'severity': 'low', 'column': col, 'message': f'Column {col} contains {len(orphaned)} categories that appear as subcategories elsewhere but lack parent context', 'affected_count': len(orphaned), 'examples': orphaned[:5]})
        return issues

    def _detect_inconsistent_formats(self, df: pd.DataFrame, col: str) -> List[Dict[str, Any]]:
        issues = []
        if df[col].dtype != 'object':
            return issues
        unique_categories = df[col].dropna().unique()
        has_upper = any((str(cat).isupper() for cat in unique_categories))
        has_lower = any((str(cat).islower() for cat in unique_categories))
        has_title = any((str(cat).istitle() for cat in unique_categories))
        case_types = []
        if has_upper:
            case_types.append('UPPERCASE')
        if has_lower:
            case_types.append('lowercase')
        if has_title:
            case_types.append('Title Case')
        if len(case_types) > 1:
            issues.append({'type': 'taxonomy_format', 'subtype': 'inconsistent_casing', 'severity': 'low', 'column': col, 'message': f"Column {col} has categories with inconsistent casing: {', '.join(case_types)}", 'affected_count': len(unique_categories)})
        has_spaces = any((str(cat) != str(cat).strip() for cat in unique_categories))
        if has_spaces:
            spaced_categories = [cat for cat in unique_categories if str(cat) != str(cat).strip()]
            issues.append({'type': 'taxonomy_format', 'subtype': 'leading_trailing_spaces', 'severity': 'medium', 'column': col, 'message': f'Column {col} has {len(spaced_categories)} categories with leading or trailing spaces', 'affected_count': len(spaced_categories), 'examples': [f"'{cat}'" for cat in spaced_categories[:3]]})
        return issues

    def _detect_missing_categories(self, df: pd.DataFrame, col: str) -> List[Dict[str, Any]]:
        issues = []
        null_count = df[col].isna().sum()
        if null_count > 0:
            null_pct = null_count / len(df) * 100
            if null_pct > 10:
                issues.append({'type': 'taxonomy_missing', 'subtype': 'null_categories', 'severity': 'high' if null_pct > 50 else 'medium', 'column': col, 'message': f'Column {col} has {null_count} missing category values ({null_pct:.1f}%)', 'affected_count': null_count, 'affected_percentage': null_pct})
        return issues

    def _detect_clustering_issues(self, df: pd.DataFrame, col: str) -> List[Dict[str, Any]]:
        issues = []
        if df[col].dtype != 'object':
            return issues

        unique_categories = df[col].dropna().unique()
        if len(unique_categories) < self.min_categories_for_clustering:
            return issues

        embedding_service = self._get_embedding_service()
        if embedding_service is None:
            return issues

        try:
            category_embeddings = {}
            for cat in unique_categories:
                cat_str = str(cat)
                try:
                    embedding = embedding_service.generate_embedding(cat_str)
                    category_embeddings[cat] = np.array(embedding)
                except Exception as e:
                    logger.warning('Taxonomy validation: Failed to generate embedding for category', category=cat_str, error=str(e))
                    continue

            if len(category_embeddings) < self.min_categories_for_clustering:
                return issues

            clusters = self._hierarchical_cluster_categories(category_embeddings)
            if clusters:
                similar_groups = [group for group in clusters if len(group) > 1]
                if similar_groups:
                    total_similar = sum(len(group) for group in similar_groups)
                    issues.append({
                        'type': 'taxonomy_clustering',
                        'subtype': 'semantically_similar_categories',
                        'severity': 'medium',
                        'column': col,
                        'message': f'Column {col} contains {len(similar_groups)} groups of semantically similar categories (total {total_similar} categories) - might need consolidation',
                        'affected_count': total_similar,
                        'cluster_count': len(similar_groups),
                        'examples': [list(group)[:3] for group in similar_groups[:3]]
                    })

            outliers = self._detect_category_outliers(category_embeddings, unique_categories)
            if outliers:
                issues.append({
                    'type': 'taxonomy_clustering',
                    'subtype': 'outlier_categories',
                    'severity': 'low',
                    'column': col,
                    'message': f'Column {col} contains {len(outliers)} categories that are semantically distant from others - might be misclassified',
                    'affected_count': len(outliers),
                    'examples': list(outliers)[:5]
                })

        except Exception as e:
            logger.warning('Taxonomy validation: Failed to perform clustering analysis', column=col, error=str(e))

        return issues

    def _hierarchical_cluster_categories(self, category_embeddings: Dict[str, np.ndarray]) -> List[List[str]]:
        try:
            from sklearn.metrics.pairwise import cosine_similarity
            from sklearn.cluster import AgglomerativeClustering

            categories = list(category_embeddings.keys())
            embeddings_matrix = np.array([category_embeddings[cat] for cat in categories])

            embeddings_matrix_clean = np.nan_to_num(embeddings_matrix)

            similarity_matrix = cosine_similarity(embeddings_matrix_clean)
            distance_matrix = 1 - similarity_matrix

            n_clusters = max(2, min(len(categories) // 2, 10))
            clustering = AgglomerativeClustering(
                n_clusters=n_clusters,
                metric='precomputed',
                linkage='average'
            )
            cluster_labels = clustering.fit_predict(distance_matrix)

            clusters = defaultdict(list)
            for idx, label in enumerate(cluster_labels):
                clusters[label].append(categories[idx])

            return [list(cluster) for cluster in clusters.values() if len(cluster) > 1]

        except ImportError:
            logger.warning('Taxonomy validation: scikit-learn not available, using simple similarity-based clustering')
            return self._simple_similarity_clustering(category_embeddings)
        except Exception as e:
            logger.warning('Taxonomy validation: Clustering failed, using simple similarity', error=str(e))
            return self._simple_similarity_clustering(category_embeddings)

    def _simple_similarity_clustering(self, category_embeddings: Dict[str, np.ndarray]) -> List[List[str]]:
        try:
            from sklearn.metrics.pairwise import cosine_similarity

            categories = list(category_embeddings.keys())
            embeddings_matrix = np.array([category_embeddings[cat] for cat in categories])
            embeddings_matrix_clean = np.nan_to_num(embeddings_matrix)

            similarity_matrix = cosine_similarity(embeddings_matrix_clean)

            clusters = []
            processed = set()

            for i, cat1 in enumerate(categories):
                if cat1 in processed:
                    continue

                cluster = [cat1]
                for j, cat2 in enumerate(categories):
                    if i != j and cat2 not in processed:
                        similarity = similarity_matrix[i][j]
                        if similarity >= self.clustering_threshold:
                            cluster.append(cat2)
                            processed.add(cat2)

                if len(cluster) > 1:
                    clusters.append(cluster)
                    processed.add(cat1)

            return clusters

        except Exception as e:
            logger.warning('Taxonomy validation: Simple similarity clustering failed', error=str(e))
            return []

    def _detect_category_outliers(self, category_embeddings: Dict[str, np.ndarray], all_categories: np.ndarray) -> set:
        outliers = set()
        if len(category_embeddings) < 3:
            return outliers

        try:
            from sklearn.metrics.pairwise import cosine_similarity

            categories = list(category_embeddings.keys())
            embeddings_matrix = np.array([category_embeddings[cat] for cat in categories])
            embeddings_matrix_clean = np.nan_to_num(embeddings_matrix)

            similarity_matrix = cosine_similarity(embeddings_matrix_clean)

            for i, cat in enumerate(categories):
                similarities = [sim for j, sim in enumerate(similarity_matrix[i]) if i != j]
                if similarities:
                    avg_similarity = np.mean(similarities)
                    if avg_similarity < 0.5:
                        outliers.add(cat)

        except Exception as e:
            logger.warning('Taxonomy validation: Failed to detect outliers', error=str(e))

        return outliers