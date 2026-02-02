from typing import Dict, List
from app.core.logging import get_logger
from app.models.relationship import RelationshipCandidate, RelationshipType

logger = get_logger(__name__)


class RelationshipRanker:

    def __init__(self):
        self.type_weights = {
            RelationshipType.FOREIGN_KEY: 1.2,
            RelationshipType.EQUIVALENCE: 1.0,
            RelationshipType.ENRICHMENT: 0.9,
            RelationshipType.HIERARCHICAL: 0.85
        }
        self.strategy_weights = {
            'HYBRID': 1.1,
            'CANONICAL': 1.0,
            'SEMANTIC': 0.95,
            'FUZZY': 0.85
        }

    def rank_and_finalize(
        self,
        candidates: List[RelationshipCandidate]
    ) -> List[RelationshipCandidate]:
        logger.info('Phase 6: Final ranking - Starting ranking and output preparation', candidates_count=len(candidates))
        
        scored = self._calculate_final_scores(candidates)
        logger.info('Final scores calculated', scored_count=len(scored))
        
        ranked = self._rank_candidates(scored)
        logger.info('Candidates ranked', ranked_count=len(ranked))
        
        finalized = self._finalize_output(ranked)
        logger.info('Output finalized', finalized_count=len(finalized))
        
        logger.info('Phase 6: Final ranking completed', original_count=len(candidates), final_count=len(finalized))
        return finalized

    def _calculate_final_scores(
        self,
        candidates: List[RelationshipCandidate]
    ) -> List[RelationshipCandidate]:
        scored = []
        
        for candidate in candidates:
            base_score = candidate.confidence
            
            type_weight = self.type_weights.get(candidate.relationship_type, 1.0)
            strategy_weight = self.strategy_weights.get(candidate.match_strategy.value, 1.0)
            
            evidence = candidate.evidence or {}
            confidence_factors = evidence.get('confidence_factors', [])
            
            factor_boost = len(confidence_factors) * 0.02
            
            consensus_count = evidence.get('consensus_count', 1)
            consensus_boost = min(0.1, (consensus_count - 1) * 0.03)
            
            final_score = base_score * type_weight * strategy_weight + factor_boost + consensus_boost
            final_score = min(1.0, final_score)
            
            final_evidence = evidence.copy()
            final_evidence['final_score'] = final_score
            final_evidence['type_weight'] = type_weight
            final_evidence['strategy_weight'] = strategy_weight
            final_evidence['factor_boost'] = factor_boost
            final_evidence['consensus_boost'] = consensus_boost
            
            scored_candidate = RelationshipCandidate(
                source_file_id=candidate.source_file_id,
                source_field=candidate.source_field,
                source_filename=candidate.source_filename,
                target_file_id=candidate.target_file_id,
                target_field=candidate.target_field,
                target_filename=candidate.target_filename,
                relationship_type=candidate.relationship_type,
                confidence=final_score,
                match_strategy=candidate.match_strategy,
                evidence=final_evidence,
                sample_matches=candidate.sample_matches
            )
            
            scored.append(scored_candidate)
        
        return scored

    def _rank_candidates(
        self,
        candidates: List[RelationshipCandidate]
    ) -> List[RelationshipCandidate]:
        def rank_key(candidate: RelationshipCandidate) -> tuple:
            evidence = candidate.evidence or {}
            final_score = evidence.get('final_score', candidate.confidence)
            consensus_count = evidence.get('consensus_count', 1)
            
            return (
                -final_score,
                -consensus_count,
                candidate.relationship_type.value,
                candidate.source_field,
                candidate.target_field
            )
        
        ranked = sorted(candidates, key=rank_key)
        return ranked

    def _finalize_output(
        self,
        candidates: List[RelationshipCandidate]
    ) -> List[RelationshipCandidate]:
        finalized = []
        
        for idx, candidate in enumerate(candidates, 1):
            evidence = candidate.evidence.copy() if candidate.evidence else {}
            
            evidence['rank'] = idx
            evidence['quality_grade'] = self._calculate_quality_grade(candidate)
            
            metadata = {
                'source_file': candidate.source_filename,
                'target_file': candidate.target_filename,
                'relationship_strength': self._calculate_strength(candidate),
                'recommendation': self._generate_recommendation(candidate)
            }
            evidence['metadata'] = metadata
            
            finalized_candidate = RelationshipCandidate(
                source_file_id=candidate.source_file_id,
                source_field=candidate.source_field,
                source_filename=candidate.source_filename,
                target_file_id=candidate.target_file_id,
                target_field=candidate.target_field,
                target_filename=candidate.target_filename,
                relationship_type=candidate.relationship_type,
                confidence=candidate.confidence,
                match_strategy=candidate.match_strategy,
                evidence=evidence,
                sample_matches=candidate.sample_matches
            )
            
            finalized.append(finalized_candidate)
        
        return finalized

    def _calculate_quality_grade(
        self,
        candidate: RelationshipCandidate
    ) -> str:
        evidence = candidate.evidence or {}
        final_score = evidence.get('final_score', candidate.confidence)
        consensus_count = evidence.get('consensus_count', 1)
        
        if final_score >= 0.9 and consensus_count >= 2:
            return 'A'
        elif final_score >= 0.8:
            return 'B'
        elif final_score >= 0.7:
            return 'C'
        elif final_score >= 0.6:
            return 'D'
        else:
            return 'E'

    def _calculate_strength(
        self,
        candidate: RelationshipCandidate
    ) -> str:
        evidence = candidate.evidence or {}
        final_score = evidence.get('final_score', candidate.confidence)
        
        if final_score >= 0.85:
            return 'strong'
        elif final_score >= 0.70:
            return 'moderate'
        elif final_score >= 0.55:
            return 'weak'
        else:
            return 'very_weak'

    def _generate_recommendation(
        self,
        candidate: RelationshipCandidate
    ) -> str:
        evidence = candidate.evidence or {}
        final_score = evidence.get('final_score', candidate.confidence)
        quality_grade = evidence.get('quality_grade', 'E')
        
        if quality_grade in ['A', 'B']:
            return 'highly_recommended'
        elif quality_grade == 'C':
            return 'recommended'
        elif quality_grade == 'D':
            return 'review_recommended'
        else:
            return 'manual_review_required'

