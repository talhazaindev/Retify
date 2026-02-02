from typing import Dict, List, Tuple
from collections import defaultdict
from app.core.logging import get_logger
from app.models.relationship import RelationshipCandidate, MatchStrategy, RelationshipType

logger = get_logger(__name__)


class CandidateAggregator:

    def __init__(self):
        self.consensus_threshold = 2
        self.consensus_boost = 0.15

    def aggregate_candidates(
        self,
        candidates: List[RelationshipCandidate]
    ) -> List[RelationshipCandidate]:
        logger.info('Phase 4: Candidate aggregation - Starting aggregation and consensus scoring', candidates_count=len(candidates))
        
        grouped = self._group_candidates_by_relationship(candidates)
        logger.info('Candidates grouped by relationship', groups_count=len(grouped))
        
        aggregated = []
        for key, group in grouped.items():
            if len(group) == 1:
                candidate = self._boost_single_candidate(group[0])
                aggregated.append(candidate)
            else:
                merged = self._merge_candidates(group)
                aggregated.append(merged)
        
        logger.info('Phase 4: Candidate aggregation completed', original_count=len(candidates), aggregated_count=len(aggregated))
        return aggregated

    def _group_candidates_by_relationship(
        self,
        candidates: List[RelationshipCandidate]
    ) -> Dict[Tuple[int, str, int, str], List[RelationshipCandidate]]:
        groups = defaultdict(list)
        
        for candidate in candidates:
            key = (
                candidate.source_file_id,
                candidate.source_field,
                candidate.target_file_id,
                candidate.target_field
            )
            reverse_key = (
                candidate.target_file_id,
                candidate.target_field,
                candidate.source_file_id,
                candidate.source_field
            )
            
            if key in groups:
                groups[key].append(candidate)
            elif reverse_key in groups:
                groups[reverse_key].append(candidate)
            else:
                groups[key].append(candidate)
        
        return dict(groups)

    def _merge_candidates(
        self,
        candidates: List[RelationshipCandidate]
    ) -> RelationshipCandidate:
        if not candidates:
            raise ValueError('Cannot merge empty candidate list')
        
        if len(candidates) == 1:
            return candidates[0]
        
        base_candidate = max(candidates, key=lambda c: c.confidence)
        
        strategies = [c.match_strategy for c in candidates]
        relationship_types = [c.relationship_type for c in candidates]
        confidences = [c.confidence for c in candidates]
        
        consensus_count = len(candidates)
        consensus_boost = min(self.consensus_boost * (consensus_count - 1), 0.20)
        
        merged_confidence = min(1.0, base_candidate.confidence + consensus_boost)
        
        most_common_strategy = max(set(strategies), key=strategies.count)
        most_common_type = max(set(relationship_types), key=relationship_types.count)
        
        merged_evidence = self._merge_evidence(candidates)
        merged_evidence['consensus_count'] = consensus_count
        merged_evidence['consensus_boost'] = consensus_boost
        merged_evidence['original_confidences'] = confidences
        merged_evidence['detection_strategies'] = [s.value for s in strategies]
        
        merged = RelationshipCandidate(
            source_file_id=base_candidate.source_file_id,
            source_field=base_candidate.source_field,
            source_filename=base_candidate.source_filename,
            target_file_id=base_candidate.target_file_id,
            target_field=base_candidate.target_field,
            target_filename=base_candidate.target_filename,
            relationship_type=most_common_type,
            confidence=merged_confidence,
            match_strategy=MatchStrategy.HYBRID if consensus_count >= self.consensus_threshold else most_common_strategy,
            evidence=merged_evidence,
            sample_matches=base_candidate.sample_matches
        )
        
        logger.debug('Candidates merged', 
                   source_field=base_candidate.source_field,
                   target_field=base_candidate.target_field,
                   original_count=len(candidates),
                   merged_confidence=merged_confidence,
                   consensus_count=consensus_count)
        
        return merged

    def _merge_evidence(
        self,
        candidates: List[RelationshipCandidate]
    ) -> Dict:
        merged = {}
        
        for candidate in candidates:
            if not candidate.evidence:
                continue
            
            for key, value in candidate.evidence.items():
                if key not in merged:
                    merged[key] = []
                if isinstance(value, (int, float)):
                    merged[key].append(value)
                elif isinstance(value, dict):
                    merged[key] = value
                else:
                    merged[key].append(value)
        
        for key in list(merged.keys()):
            if isinstance(merged[key], list):
                if all(isinstance(v, (int, float)) for v in merged[key]):
                    merged[key] = max(merged[key])
                else:
                    merged[key] = merged[key][0] if merged[key] else None
        
        return merged

    def _boost_single_candidate(
        self,
        candidate: RelationshipCandidate
    ) -> RelationshipCandidate:
        if candidate.confidence >= 0.9:
            return candidate
        
        boosted_confidence = min(1.0, candidate.confidence * 1.05)
        
        boosted = RelationshipCandidate(
            source_file_id=candidate.source_file_id,
            source_field=candidate.source_field,
            source_filename=candidate.source_filename,
            target_file_id=candidate.target_file_id,
            target_field=candidate.target_field,
            target_filename=candidate.target_filename,
            relationship_type=candidate.relationship_type,
            confidence=boosted_confidence,
            match_strategy=candidate.match_strategy,
            evidence=candidate.evidence,
            sample_matches=candidate.sample_matches
        )
        
        return boosted

