from datetime import datetime
from typing import Any, Dict, List, Optional
import numpy as np
from collections import defaultdict
from app.core.logging import get_logger
from app.models.evaluation import RelationshipEvaluationResult, EvaluationGrade
from app.models.relationship import Relationship, RelationshipCandidate, RelationshipType
from app.services.processing.phase_5_validation_reporting.evaluation_coordinator import EvaluationCoordinator
from app.services.ingestion.manager import IngestionManager
from app.core.config import get_settings

logger = get_logger(__name__)
settings = get_settings()




class RelationshipEvaluator:
    
    def __init__(self):
        self.evaluation_coordinator = EvaluationCoordinator()
        self.ingestion_manager = IngestionManager()
    
    def evaluate_relationships(
        self,
        relationships: List[Relationship],
        job_data: Dict[int, Dict[str, Any]],
        candidates: Optional[List[RelationshipCandidate]] = None
    ) -> RelationshipEvaluationResult:
        logger.info('Starting relationship evaluation',
                   relationship_count=len(relationships),
                   candidate_count=len(candidates) if candidates else 0)
        
        if not relationships and not candidates:
            return RelationshipEvaluationResult(
                confidence_distribution={
                    'mean': 0.0,
                    'median': 0.0,
                    'std_dev': 0.0,
                    'min': 0.0,
                    'max': 0.0,
                    'high_confidence_ratio': 0.0,
                    'low_confidence_ratio': 0.0
                },
                relationship_coverage=0.0,
                stability_score=1.0,
                alignment_quality=0.5,
                overall_score=0.0,
                evaluation_grade='D',
                total_relationships=0,
                by_type={},
                by_strategy={},
                high_confidence_count=0,
                low_confidence_count=0,
                evaluation_timestamp=datetime.utcnow().isoformat()
            )
        
        all_relationships = []
        if relationships:
            all_relationships.extend(relationships)
        if candidates:
            for candidate in candidates:
                try:
                    rel = Relationship(
                        job_id=candidate.source_file_id,
                        source_file_id=candidate.source_file_id,
                        source_field=candidate.source_field,
                        target_file_id=candidate.target_file_id,
                        target_field=candidate.target_field,
                        relationship_type=candidate.relationship_type,
                        confidence=candidate.confidence,
                        match_strategy=candidate.match_strategy
                    )
                    all_relationships.append(rel)
                except Exception:
                    continue
        
        confidence_dist = self.calculate_confidence_distribution(all_relationships)
        relationship_coverage = self.calculate_relationship_coverage(all_relationships, job_data)
        alignment_quality = self.calculate_alignment_quality(all_relationships, job_data)
        
        by_type = defaultdict(int)
        by_strategy = defaultdict(int)
        for rel in all_relationships:
            by_type[rel.relationship_type.value] += 1
            by_strategy[rel.match_strategy.value] += 1
        
        overall_score = self._calculate_overall_score(
            confidence_dist,
            relationship_coverage,
            alignment_quality
        )
        
        evaluation_grade = EvaluationGrade.calculate_grade(overall_score)
        
        high_confidence = sum(1 for rel in all_relationships if rel.confidence >= 0.8)
        low_confidence = sum(1 for rel in all_relationships if rel.confidence < 0.6)
        
        result = RelationshipEvaluationResult(
            confidence_distribution=confidence_dist,
            relationship_coverage=relationship_coverage,
            stability_score=1.0,
            alignment_quality=alignment_quality,
            overall_score=overall_score,
            evaluation_grade=evaluation_grade,
            total_relationships=len(all_relationships),
            by_type=dict(by_type),
            by_strategy=dict(by_strategy),
            high_confidence_count=high_confidence,
            low_confidence_count=low_confidence,
            evaluation_timestamp=datetime.utcnow().isoformat()
        )
        
        logger.info('Relationship evaluation completed',
                   overall_score=result.overall_score,
                   grade=result.evaluation_grade,
                   total_relationships=result.total_relationships)
        
        return result
    
    def calculate_confidence_distribution(
        self,
        relationships: List[Relationship]
    ) -> Dict[str, Any]:
        if not relationships:
            return {
                'mean': 0.0,
                'median': 0.0,
                'std_dev': 0.0,
                'min': 0.0,
                'max': 0.0,
                'high_confidence_ratio': 0.0,
                'low_confidence_ratio': 0.0
            }
        
        confidences = [rel.confidence for rel in relationships]
        confidences_array = np.array(confidences)
        
        high_confidence = sum(1 for c in confidences if c >= 0.8)
        low_confidence = sum(1 for c in confidences if c < 0.6)
        
        return {
            'mean': float(np.mean(confidences_array)),
            'median': float(np.median(confidences_array)),
            'std_dev': float(np.std(confidences_array)),
            'min': float(np.min(confidences_array)),
            'max': float(np.max(confidences_array)),
            'high_confidence_ratio': high_confidence / len(confidences) if confidences else 0.0,
            'low_confidence_ratio': low_confidence / len(confidences) if confidences else 0.0
        }
    
    def calculate_relationship_coverage(
        self,
        relationships: List[Relationship],
        job_data: Dict[int, Dict[str, Any]]
    ) -> float:
        if not relationships or not job_data:
            return 0.0
        
        all_fields = set()
        for job_id, data in job_data.items():
            df = data.get('df')
            if df is not None:
                for col in df.columns:
                    all_fields.add((job_id, col))
        
        if not all_fields:
            return 0.0
        
        relationship_fields = set()
        for rel in relationships:
            relationship_fields.add((rel.source_file_id, rel.source_field))
            relationship_fields.add((rel.target_file_id, rel.target_field))
        
        total_potential_relationships = len(all_fields) * (len(all_fields) - 1) / 2
        if total_potential_relationships == 0:
            return 0.0
        
        unique_relationships = len(set([
            (min(rel.source_file_id, rel.target_file_id), rel.source_field,
             max(rel.source_file_id, rel.target_file_id), rel.target_field)
            for rel in relationships
        ]))
        
        coverage = unique_relationships / total_potential_relationships if total_potential_relationships > 0 else 0.0
        
        return float(min(1.0, coverage * 10))
    
    def calculate_relationship_stability(
        self,
        job_ids: List[int]
    ) -> float:
        from app.database.connection import get_session
        from app.models.job import Job
        from sqlmodel import select
        
        session_gen = get_session()
        session = next(session_gen)
        
        try:
            relationship_lists = []
            for job_id in job_ids:
                relationships = session.exec(
                    select(Relationship).where(Relationship.job_id == job_id)
                ).all()
                if relationships:
                    relationship_lists.append(relationships)
            
            if len(relationship_lists) < 2:
                return 1.0
            
            def evaluate_relationship_consistency(rel_lists: List[List[Relationship]]) -> float:
                if not rel_lists:
                    return 0.0
                
                rel_sets = []
                for rel_list in rel_lists:
                    rel_set = set([
                        (rel.source_file_id, rel.source_field,
                         rel.target_file_id, rel.target_field)
                        for rel in rel_list
                    ])
                    rel_sets.append(rel_set)
                
                if not rel_sets:
                    return 0.0
                
                base_set = rel_sets[0]
                similarities = []
                
                for other_set in rel_sets[1:]:
                    if not base_set and not other_set:
                        similarities.append(1.0)
                    elif not base_set or not other_set:
                        similarities.append(0.0)
                    else:
                        intersection = len(base_set & other_set)
                        union = len(base_set | other_set)
                        jaccard = intersection / union if union > 0 else 0.0
                        similarities.append(jaccard)
                
                return np.mean(similarities) if similarities else 0.0
            
            stability = self.evaluation_coordinator.calculate_bootstrap_stability(
                relationship_lists,
                evaluate_relationship_consistency
            )
            
            return float(stability)
            
        except Exception as e:
            logger.warning('Relationship stability calculation failed', error=str(e))
            return 0.5
        finally:
            try:
                session.close()
            except Exception:
                pass
    
    def calculate_alignment_quality(
        self,
        relationships: List[Relationship],
        job_data: Dict[int, Dict[str, Any]]
    ) -> float:
        if not relationships or not job_data:
            return 0.5
        
        try:
            alignment_scores = []
            
            for rel in relationships:
                source_data = job_data.get(rel.source_file_id)
                target_data = job_data.get(rel.target_file_id)
                
                if not source_data or not target_data:
                    continue
                
                source_df = source_data.get('df')
                target_df = target_data.get('df')
                
                if source_df is None or target_df is None:
                    continue
                
                if rel.source_field not in source_df.columns or rel.target_field not in target_df.columns:
                    continue
                
                if rel.relationship_type == RelationshipType.EQUIVALENCE:
                    source_values = set(source_df[rel.source_field].dropna().astype(str).str.strip().unique())
                    target_values = set(target_df[rel.target_field].dropna().astype(str).str.strip().unique())
                    
                    if source_values and target_values:
                        overlap = len(source_values & target_values)
                        union = len(source_values | target_values)
                        jaccard = overlap / union if union > 0 else 0.0
                        alignment_scores.append(jaccard)
                
                elif rel.relationship_type == RelationshipType.FOREIGN_KEY:
                    source_values = set(source_df[rel.source_field].dropna().astype(str).str.strip().unique())
                    target_values = set(target_df[rel.target_field].dropna().astype(str).str.strip().unique())
                    
                    if source_values and target_values:
                        matching = len(source_values & target_values)
                        coverage = matching / len(source_values) if source_values else 0.0
                        alignment_scores.append(coverage)
            
            if alignment_scores:
                return float(np.mean(alignment_scores))
            else:
                return 0.5
                
        except Exception as e:
            logger.warning('Alignment quality calculation failed', error=str(e))
            return 0.5
    
    def _calculate_overall_score(
        self,
        confidence_dist: Dict[str, Any],
        relationship_coverage: float,
        alignment_quality: float
    ) -> float:
        confidence_weight = 0.40
        coverage_weight = 0.30
        alignment_weight = 0.30
        
        confidence_score = confidence_dist.get('mean', 0.5)
        
        overall = (
            confidence_score * confidence_weight +
            relationship_coverage * coverage_weight +
            alignment_quality * alignment_weight
        )
        
        return float(max(0.0, min(1.0, overall)))

