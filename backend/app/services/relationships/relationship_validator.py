from typing import Dict, List, Set, Tuple
from collections import defaultdict
from app.core.logging import get_logger
from app.models.relationship import RelationshipCandidate, RelationshipType

logger = get_logger(__name__)


class RelationshipValidator:

    def __init__(self):
        self.conflict_threshold = 0.3
        self.min_confidence_delta = 0.1

    def validate_and_refine(
        self,
        candidates: List[RelationshipCandidate]
    ) -> List[RelationshipCandidate]:
        logger.info('Phase 5: Relationship validation - Starting validation and refinement', candidates_count=len(candidates))
        
        validated = []
        conflicts = self._detect_conflicts(candidates)
        logger.info('Conflicts detected', conflicts_count=len(conflicts))
        
        resolved_conflicts = self._resolve_conflicts(conflicts, candidates)
        logger.info('Conflicts resolved', resolved_count=len(resolved_conflicts))
        
        validated_candidates = self._validate_candidates(candidates, resolved_conflicts)
        logger.info('Candidates validated', validated_count=len(validated_candidates))
        
        refined = self._refine_evidence(validated_candidates)
        logger.info('Evidence refined', refined_count=len(refined))
        
        logger.info('Phase 5: Relationship validation completed', original_count=len(candidates), final_count=len(refined))
        return refined

    def _detect_conflicts(
        self,
        candidates: List[RelationshipCandidate]
    ) -> Dict[Tuple[int, str], List[RelationshipCandidate]]:
        conflicts = defaultdict(list)
        
        field_relationships = defaultdict(list)
        for candidate in candidates:
            source_key = (candidate.source_file_id, candidate.source_field)
            target_key = (candidate.target_file_id, candidate.target_field)
            
            field_relationships[source_key].append((target_key, candidate))
            field_relationships[target_key].append((source_key, candidate))
        
        for field_key, relationships in field_relationships.items():
            if len(relationships) > 1:
                targets = [rel[0] for rel in relationships]
                if len(set(targets)) > 1:
                    conflicts[field_key] = [rel[1] for rel in relationships]
        
        return dict(conflicts)

    def _resolve_conflicts(
        self,
        conflicts: Dict[Tuple[int, str], List[RelationshipCandidate]],
        all_candidates: List[RelationshipCandidate]
    ) -> Set[Tuple[int, str, int, str]]:
        resolved = set()
        
        for field_key, conflicting_candidates in conflicts.items():
            if len(conflicting_candidates) <= 1:
                continue
            
            best_candidate = max(conflicting_candidates, key=lambda c: c.confidence)
            best_confidence = best_candidate.confidence
            
            for candidate in conflicting_candidates:
                if candidate.confidence < best_confidence - self.min_confidence_delta:
                    key = (
                        candidate.source_file_id,
                        candidate.source_field,
                        candidate.target_file_id,
                        candidate.target_field
                    )
                    resolved.add(key)
                    logger.debug('Conflict resolved: lower confidence candidate removed',
                               source_field=candidate.source_field,
                               target_field=candidate.target_field,
                               confidence=candidate.confidence,
                               best_confidence=best_confidence)
        
        return resolved

    def _validate_candidates(
        self,
        candidates: List[RelationshipCandidate],
        resolved_conflicts: Set[Tuple[int, str, int, str]]
    ) -> List[RelationshipCandidate]:
        validated = []
        
        for candidate in candidates:
            key = (
                candidate.source_file_id,
                candidate.source_field,
                candidate.target_file_id,
                candidate.target_field
            )
            
            if key in resolved_conflicts:
                logger.debug('Candidate removed: conflict resolution', 
                           source_field=candidate.source_field,
                           target_field=candidate.target_field)
                continue
            
            if self._is_valid_relationship(candidate):
                validated.append(candidate)
            else:
                logger.debug('Candidate removed: validation failed',
                           source_field=candidate.source_field,
                           target_field=candidate.target_field)
        
        return validated

    def _is_valid_relationship(
        self,
        candidate: RelationshipCandidate
    ) -> bool:
        if candidate.confidence < 0.5:
            return False
        
        if candidate.source_file_id == candidate.target_file_id:
            if candidate.source_field == candidate.target_field:
                return False
        
        evidence = candidate.evidence or {}
        
        if candidate.relationship_type == RelationshipType.FOREIGN_KEY:
            data_overlap = evidence.get('data_overlap', {})
            if isinstance(data_overlap, dict):
                overlap_ratio = data_overlap.get('overlap_ratio', 0.0)
                if overlap_ratio < 0.3:
                    return False
        
        return True

    def _refine_evidence(
        self,
        candidates: List[RelationshipCandidate]
    ) -> List[RelationshipCandidate]:
        refined = []
        
        for candidate in candidates:
            refined_evidence = candidate.evidence.copy() if candidate.evidence else {}
            
            confidence_factors = []
            
            if 'semantic_name_similarity' in refined_evidence:
                semantic = refined_evidence['semantic_name_similarity']
                if semantic > 0.8:
                    confidence_factors.append('high_semantic_similarity')
            
            if 'data_overlap' in refined_evidence:
                overlap = refined_evidence['data_overlap']
                if isinstance(overlap, dict):
                    jaccard = overlap.get('jaccard_similarity', 0.0)
                    if jaccard > 0.7:
                        confidence_factors.append('high_data_overlap')
            
            if 'consensus_count' in refined_evidence:
                consensus = refined_evidence['consensus_count']
                if consensus >= 2:
                    confidence_factors.append('multi_strategy_consensus')
            
            refined_evidence['confidence_factors'] = confidence_factors
            refined_evidence['validation_status'] = 'validated'
            
            refined_candidate = RelationshipCandidate(
                source_file_id=candidate.source_file_id,
                source_field=candidate.source_field,
                source_filename=candidate.source_filename,
                target_file_id=candidate.target_file_id,
                target_field=candidate.target_field,
                target_filename=candidate.target_filename,
                relationship_type=candidate.relationship_type,
                confidence=candidate.confidence,
                match_strategy=candidate.match_strategy,
                evidence=refined_evidence,
                sample_matches=candidate.sample_matches
            )
            
            refined.append(refined_candidate)
        
        return refined

