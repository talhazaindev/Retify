from typing import Any, Dict, List, Optional, Tuple
import numpy as np
from collections import Counter
from app.core.logging import get_logger
from app.services.ingestion.manager import IngestionManager
from app.core.config import get_settings

logger = get_logger(__name__)
settings = get_settings()


class SimilarityCalculator:

    def __init__(self):
        self.weights = {
            'semantic_name': 0.30,
            'value_semantic': 0.25,
            'data_overlap': 0.20,
            'statistical_compatibility': 0.15,
            'pattern_matching': 0.10
        }
        self.min_confidence_threshold = 0.50
        self.high_confidence_threshold = 0.80

    def calculate_comprehensive_similarity(
        self,
        field1_profile: Dict[str, Any],
        field1_embeddings: Dict[str, Any],
        field2_profile: Dict[str, Any],
        field2_embeddings: Dict[str, Any],
        field1_data: Optional[List[Any]] = None,
        field2_data: Optional[List[Any]] = None
    ) -> Dict[str, Any]:
        similarity_scores = {}
        
        semantic_name_score = self._calculate_semantic_name_similarity(field1_embeddings, field2_embeddings)
        similarity_scores['semantic_name'] = semantic_name_score
        
        value_semantic_score = self._calculate_value_semantic_similarity(field1_embeddings, field2_embeddings, field1_profile, field2_profile)
        similarity_scores['value_semantic'] = value_semantic_score
        
        data_overlap_scores = self._calculate_data_overlap_similarity(field1_profile, field2_profile, field1_data, field2_data)
        similarity_scores['data_overlap'] = data_overlap_scores
        
        statistical_compatibility_score = self._calculate_statistical_compatibility(field1_profile, field2_profile)
        similarity_scores['statistical_compatibility'] = statistical_compatibility_score
        
        pattern_matching_score = self._calculate_pattern_matching_similarity(field1_profile, field2_profile)
        similarity_scores['pattern_matching'] = pattern_matching_score
        
        ensemble_confidence = self._calculate_ensemble_confidence(similarity_scores)
        similarity_scores['ensemble_confidence'] = ensemble_confidence
        
        relationship_type = self._determine_relationship_type(similarity_scores, field1_profile, field2_profile)
        similarity_scores['relationship_type'] = relationship_type
        
        return similarity_scores

    def _calculate_semantic_name_similarity(
        self,
        embeddings1: Dict[str, Any],
        embeddings2: Dict[str, Any]
    ) -> float:
        field_name_emb1 = embeddings1.get('field_name_embedding')
        field_name_emb2 = embeddings2.get('field_name_embedding')
        
        if field_name_emb1 is None or field_name_emb2 is None:
            return 0.0
        
        try:
            vec1 = np.array(field_name_emb1)
            vec2 = np.array(field_name_emb2)
            
            vec1_clean = np.nan_to_num(vec1)
            vec2_clean = np.nan_to_num(vec2)
            
            dot_product = np.dot(vec1_clean, vec2_clean)
            norm1 = np.linalg.norm(vec1_clean)
            norm2 = np.linalg.norm(vec2_clean)
            
            if norm1 == 0 or norm2 == 0:
                return 0.0
            
            cosine_similarity = dot_product / (norm1 * norm2)
            normalized_similarity = max(0.0, min(1.0, (cosine_similarity + 1) / 2))
            
            return float(normalized_similarity)
        except Exception as e:
            logger.warning('Semantic name similarity calculation failed', error=str(e))
            return 0.0

    def _calculate_value_semantic_similarity(
        self,
        embeddings1: Dict[str, Any],
        embeddings2: Dict[str, Any],
        profile1: Dict[str, Any],
        profile2: Dict[str, Any]
    ) -> float:
        value_emb1 = embeddings1.get('value_sample_embedding')
        value_emb2 = embeddings2.get('value_sample_embedding')
        
        if value_emb1 is None or value_emb2 is None:
            sample_values1 = profile1.get('sample_values', [])
            sample_values2 = profile2.get('sample_values', [])
            
            if not sample_values1 or not sample_values2:
                return 0.0
            
            overlap = len(set(sample_values1) & set(sample_values2))
            union = len(set(sample_values1) | set(sample_values2))
            jaccard = overlap / union if union > 0 else 0.0
            return float(jaccard)
        
        try:
            vec1 = np.array(value_emb1)
            vec2 = np.array(value_emb2)
            
            vec1_clean = np.nan_to_num(vec1)
            vec2_clean = np.nan_to_num(vec2)
            
            dot_product = np.dot(vec1_clean, vec2_clean)
            norm1 = np.linalg.norm(vec1_clean)
            norm2 = np.linalg.norm(vec2_clean)
            
            if norm1 == 0 or norm2 == 0:
                return 0.0
            
            cosine_similarity = dot_product / (norm1 * norm2)
            normalized_similarity = max(0.0, min(1.0, (cosine_similarity + 1) / 2))
            
            return float(normalized_similarity)
        except Exception as e:
            logger.warning('Value semantic similarity calculation failed', error=str(e))
            return 0.0

    def _calculate_data_overlap_similarity(
        self,
        profile1: Dict[str, Any],
        profile2: Dict[str, Any],
        data1: Optional[List[Any]] = None,
        data2: Optional[List[Any]] = None
    ) -> Dict[str, float]:
        sample_values1 = set(profile1.get('sample_values', []))
        sample_values2 = set(profile2.get('sample_values', []))
        
        if data1 is not None and data2 is not None:
            values1 = set(str(v).strip().lower() for v in data1 if v is not None and not (isinstance(v, float) and np.isnan(v)))
            values2 = set(str(v).strip().lower() for v in data2 if v is not None and not (isinstance(v, float) and np.isnan(v)))
        else:
            values1 = set(str(v).lower().strip() for v in sample_values1)
            values2 = set(str(v).lower().strip() for v in sample_values2)
        
        if not values1 or not values2:
            return {
                'jaccard_similarity': 0.0,
                'overlap_ratio': 0.0,
                'containment_ratio': 0.0,
                'overlap_count': 0
            }
        
        overlap = len(values1 & values2)
        union = len(values1 | values2)
        min_size = min(len(values1), len(values2))
        max_size = max(len(values1), len(values2))
        
        jaccard = overlap / union if union > 0 else 0.0
        overlap_ratio = overlap / min_size if min_size > 0 else 0.0
        containment_ratio = overlap / max_size if max_size > 0 else 0.0
        
        return {
            'jaccard_similarity': float(jaccard),
            'overlap_ratio': float(overlap_ratio),
            'containment_ratio': float(containment_ratio),
            'overlap_count': int(overlap)
        }

    def _calculate_statistical_compatibility(
        self,
        profile1: Dict[str, Any],
        profile2: Dict[str, Any]
    ) -> float:
        scores = []
        
        data_type1 = profile1.get('data_type', '')
        data_type2 = profile2.get('data_type', '')
        
        type_compatibility = self._calculate_type_compatibility(data_type1, data_type2)
        scores.append(type_compatibility)
        
        cardinality1 = profile1.get('cardinality', {})
        cardinality2 = profile2.get('cardinality', {})
        
        cardinality_compatibility = self._calculate_cardinality_compatibility(cardinality1, cardinality2)
        scores.append(cardinality_compatibility)
        
        stat1 = profile1.get('statistical_summary', {})
        stat2 = profile2.get('statistical_summary', {})
        
        distribution_compatibility = self._calculate_distribution_compatibility(stat1, stat2)
        scores.append(distribution_compatibility)
        
        format_compatibility = self._calculate_format_compatibility(profile1, profile2)
        scores.append(format_compatibility)
        
        if scores:
            return float(np.mean(scores))
        return 0.0

    def _calculate_type_compatibility(self, type1: str, type2: str) -> float:
        if type1 == type2:
            return 1.0
        
        compatible_types = {
            'integer': ['float', 'numeric_string'],
            'float': ['integer', 'numeric_string'],
            'numeric_string': ['integer', 'float'],
            'string': ['date_string', 'boolean_string'],
            'date_string': ['datetime', 'string'],
            'datetime': ['date_string'],
            'boolean_string': ['boolean', 'string'],
            'boolean': ['boolean_string']
        }
        
        if type1 in compatible_types and type2 in compatible_types[type1]:
            return 0.8
        
        if type2 in compatible_types and type1 in compatible_types[type2]:
            return 0.8
        
        if 'string' in type1 and 'string' in type2:
            return 0.6
        
        return 0.3

    def _calculate_cardinality_compatibility(
        self,
        cardinality1: Dict[str, Any],
        cardinality2: Dict[str, Any]
    ) -> float:
        ratio1 = cardinality1.get('cardinality_ratio', 0.0)
        ratio2 = cardinality2.get('cardinality_ratio', 0.0)
        
        ratio_diff = abs(ratio1 - ratio2)
        
        if ratio_diff < 0.1:
            return 1.0
        elif ratio_diff < 0.2:
            return 0.8
        elif ratio_diff < 0.3:
            return 0.6
        else:
            unique1 = cardinality1.get('unique_count', 0)
            unique2 = cardinality2.get('unique_count', 0)
            
            if unique1 > 0 and unique2 > 0:
                size_ratio = min(unique1, unique2) / max(unique1, unique2)
                if size_ratio > 0.8:
                    return 0.7
                elif size_ratio > 0.5:
                    return 0.5
            
            return 0.3

    def _calculate_distribution_compatibility(
        self,
        stat1: Dict[str, Any],
        stat2: Dict[str, Any]
    ) -> float:
        is_numeric1 = stat1.get('is_numeric', False)
        is_numeric2 = stat2.get('is_numeric', False)
        
        if not is_numeric1 or not is_numeric2:
            return 0.5
        
        mean1 = stat1.get('mean')
        mean2 = stat2.get('mean')
        std1 = stat1.get('std')
        std2 = stat2.get('std')
        
        if mean1 is None or mean2 is None or std1 is None or std2 is None:
            return 0.5
        
        if mean1 == 0 and mean2 == 0:
            return 1.0
        
        mean_diff = abs(mean1 - mean2) / max(abs(mean1), abs(mean2), 1.0)
        std_diff = abs(std1 - std2) / max(std1, std2, 1.0) if std1 > 0 and std2 > 0 else 1.0
        
        mean_score = 1.0 - min(1.0, mean_diff)
        std_score = 1.0 - min(1.0, std_diff)
        
        return float((mean_score + std_score) / 2)

    def _calculate_format_compatibility(
        self,
        profile1: Dict[str, Any],
        profile2: Dict[str, Any]
    ) -> float:
        patterns1 = profile1.get('format_patterns', {})
        patterns2 = profile2.get('format_patterns', {})
        
        common_pattern1 = patterns1.get('common_pattern')
        common_pattern2 = patterns2.get('common_pattern')
        
        if common_pattern1 and common_pattern2:
            if common_pattern1 == common_pattern2:
                return 1.0
            
            pattern1_set = set(common_pattern1)
            pattern2_set = set(common_pattern2)
            overlap = len(pattern1_set & pattern2_set)
            union = len(pattern1_set | pattern2_set)
            
            if union > 0:
                return float(overlap / union)
        
        pattern_consistency1 = patterns1.get('pattern_consistency', 0.0)
        pattern_consistency2 = patterns2.get('pattern_consistency', 0.0)
        
        if pattern_consistency1 > 0.8 and pattern_consistency2 > 0.8:
            return 0.7
        
        return 0.5

    def _calculate_pattern_matching_similarity(
        self,
        profile1: Dict[str, Any],
        profile2: Dict[str, Any]
    ) -> float:
        scores = []
        
        field_name1 = profile1.get('field_name', '').lower()
        field_name2 = profile2.get('field_name', '').lower()
        
        naming_similarity = self._calculate_naming_pattern_similarity(field_name1, field_name2)
        scores.append(naming_similarity)
        
        canonical1 = profile1.get('canonical_mapping', {})
        canonical2 = profile2.get('canonical_mapping', {})
        
        canonical_similarity = self._calculate_canonical_similarity(canonical1, canonical2)
        scores.append(canonical_similarity)
        
        context1 = profile1.get('context', {})
        context2 = profile2.get('context', {})
        
        context_similarity = self._calculate_context_similarity(context1, context2)
        scores.append(context_similarity)
        
        if scores:
            return float(np.mean(scores))
        return 0.0

    def _calculate_naming_pattern_similarity(self, name1: str, name2: str) -> float:
        try:
            from rapidfuzz import fuzz
            similarity = fuzz.ratio(name1, name2) / 100.0
        except ImportError:
            from difflib import SequenceMatcher
            similarity = SequenceMatcher(None, name1, name2).ratio()
        
        prefix1 = name1.split('_')[0] if '_' in name1 else name1.split('-')[0] if '-' in name1 else name1[:5]
        prefix2 = name2.split('_')[0] if '_' in name2 else name2.split('-')[0] if '-' in name2 else name2[:5]
        
        suffix1 = name1.split('_')[-1] if '_' in name1 else name1.split('-')[-1] if '-' in name1 else name1[-5:]
        suffix2 = name2.split('_')[-1] if '_' in name2 else name2.split('-')[-1] if '-' in name2 else name2[-5:]
        
        prefix_match = 1.0 if prefix1 == prefix2 else 0.0
        suffix_match = 1.0 if suffix1 == suffix2 else 0.0
        
        pattern_score = (prefix_match * 0.4 + suffix_match * 0.6)
        
        return float((similarity * 0.7 + pattern_score * 0.3))

    def _calculate_canonical_similarity(
        self,
        canonical1: Dict[str, Any],
        canonical2: Dict[str, Any]
    ) -> float:
        canonical_field1 = canonical1.get('canonical_field')
        canonical_field2 = canonical2.get('canonical_field')
        
        if canonical_field1 and canonical_field2:
            if canonical_field1 == canonical_field2:
                conf1 = canonical1.get('confidence', 0.0)
                conf2 = canonical2.get('confidence', 0.0)
                return float((conf1 + conf2) / 2)
            else:
                return 0.3
        
        if canonical_field1 or canonical_field2:
            return 0.5
        
        return 0.0

    def _calculate_context_similarity(
        self,
        context1: Dict[str, Any],
        context2: Dict[str, Any]
    ) -> float:
        patterns1 = context1.get('naming_patterns', {})
        patterns2 = context2.get('naming_patterns', {})
        
        pattern_matches = 0
        total_patterns = 0
        
        for key in patterns1.keys():
            if key in patterns2:
                total_patterns += 1
                if patterns1[key] == patterns2[key]:
                    pattern_matches += 1
        
        if total_patterns > 0:
            return float(pattern_matches / total_patterns)
        
        return 0.5

    def _calculate_ensemble_confidence(self, similarity_scores: Dict[str, Any]) -> float:
        semantic_name = similarity_scores.get('semantic_name', 0.0)
        value_semantic = similarity_scores.get('value_semantic', 0.0)
        
        data_overlap = similarity_scores.get('data_overlap', {})
        if isinstance(data_overlap, dict):
            overlap_score = max(
                data_overlap.get('jaccard_similarity', 0.0),
                data_overlap.get('overlap_ratio', 0.0),
                data_overlap.get('containment_ratio', 0.0)
            )
        else:
            overlap_score = float(data_overlap) if isinstance(data_overlap, (int, float)) else 0.0
        
        statistical = similarity_scores.get('statistical_compatibility', 0.0)
        pattern = similarity_scores.get('pattern_matching', 0.0)
        
        weighted_sum = (
            semantic_name * self.weights['semantic_name'] +
            value_semantic * self.weights['value_semantic'] +
            overlap_score * self.weights['data_overlap'] +
            statistical * self.weights['statistical_compatibility'] +
            pattern * self.weights['pattern_matching']
        )
        
        total_weight = sum(self.weights.values())
        ensemble_confidence = weighted_sum / total_weight if total_weight > 0 else 0.0
        
        return float(max(0.0, min(1.0, ensemble_confidence)))

    def _determine_relationship_type(
        self,
        similarity_scores: Dict[str, Any],
        profile1: Dict[str, Any],
        profile2: Dict[str, Any]
    ) -> str:
        data_overlap = similarity_scores.get('data_overlap', {})
        if isinstance(data_overlap, dict):
            overlap_ratio = data_overlap.get('overlap_ratio', 0.0)
            jaccard = data_overlap.get('jaccard_similarity', 0.0)
        else:
            overlap_ratio = 0.0
            jaccard = 0.0
        
        cardinality1 = profile1.get('cardinality', {})
        cardinality2 = profile2.get('cardinality', {})
        unique1 = cardinality1.get('unique_count', 0)
        unique2 = cardinality2.get('unique_count', 0)
        
        semantic_name = similarity_scores.get('semantic_name', 0.0)
        ensemble = similarity_scores.get('ensemble_confidence', 0.0)
        
        if overlap_ratio > 0.8 and unique1 != unique2 and (unique1 > unique2 * 1.5 or unique2 > unique1 * 1.5):
            return 'foreign_key'
        
        if semantic_name > 0.75 and ensemble > 0.70:
            return 'equivalence'
        
        if semantic_name > 0.65 and overlap_ratio > 0.5:
            return 'equivalence'
        
        if semantic_name > 0.60 and ensemble > 0.65:
            return 'enrichment'
        
        return 'equivalence'

