from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple
import numpy as np
import pandas as pd
from collections import defaultdict
from sklearn.metrics.pairwise import cosine_similarity
from app.core.logging import get_logger
from app.models.evaluation import EntityResolutionEvaluationResult, EvaluationGrade
from app.models.relationship import Relationship, RelationshipType
from app.services.llm.embeddings import EmbeddingService
from app.services.processing.phase_5_validation_reporting.evaluation_coordinator import EvaluationCoordinator
from app.services.ingestion.manager import IngestionManager
from app.core.config import get_settings

logger = get_logger(__name__)
settings = get_settings()




class EntityResolutionEvaluator:
    
    def __init__(self):
        self.embedding_service = None
        self.evaluation_coordinator = EvaluationCoordinator()
        self.ingestion_manager = IngestionManager()
        self._initialize_embedding_service()
    
    def _initialize_embedding_service(self):
        try:
            self.embedding_service = EmbeddingService()
            self.embedding_service.preload_model()
            logger.info('Embedding service initialized for entity resolution evaluation')
        except Exception as e:
            logger.warning('Embedding service not available for entity resolution evaluation', error=str(e))
            self.embedding_service = None
    
    def evaluate_entity_resolution(
        self,
        entity_mappings: Dict[str, str],
        relationships: List[Relationship],
        job_data: Dict[int, Dict[str, Any]],
        deduplication_stats: Optional[Dict[str, Any]] = None
    ) -> EntityResolutionEvaluationResult:
        logger.info('Starting entity resolution evaluation',
                   mapping_count=len(entity_mappings),
                   relationship_count=len(relationships),
                   job_count=len(job_data))
        
        if not entity_mappings and not relationships:
            return EntityResolutionEvaluationResult(
                entity_coherence=0.5,
                resolution_consistency=1.0,
                entity_coverage=0.0,
                cross_file_alignment=0.5,
                overall_score=0.0,
                evaluation_grade='D',
                total_entities=0,
                resolved_entities=0,
                entity_clusters=0,
                average_cluster_size=0.0,
                entity_mappings_count=0,
                evaluation_timestamp=datetime.utcnow().isoformat()
            )
        
        equivalence_rels = [
            r for r in relationships
            if r.relationship_type == RelationshipType.EQUIVALENCE
        ]
        
        entity_coherence = self.calculate_entity_coherence(
            entity_mappings,
            equivalence_rels,
            job_data
        )
        
        resolution_consistency = self.calculate_resolution_consistency(
            entity_mappings,
            job_data
        )
        
        entity_coverage = self.calculate_entity_coverage(
            entity_mappings,
            equivalence_rels,
            job_data
        )
        
        cross_file_alignment = self.calculate_cross_file_alignment(
            entity_mappings,
            equivalence_rels,
            job_data
        )
        
        total_entities, resolved_entities, clusters, avg_cluster_size = self._calculate_entity_statistics(
            entity_mappings,
            equivalence_rels,
            job_data
        )
        
        overall_score = self._calculate_overall_score(
            entity_coherence,
            resolution_consistency,
            entity_coverage,
            cross_file_alignment
        )
        
        evaluation_grade = EvaluationGrade.calculate_grade(overall_score)
        
        result = EntityResolutionEvaluationResult(
            entity_coherence=entity_coherence,
            resolution_consistency=resolution_consistency,
            entity_coverage=entity_coverage,
            cross_file_alignment=cross_file_alignment,
            overall_score=overall_score,
            evaluation_grade=evaluation_grade,
            total_entities=total_entities,
            resolved_entities=resolved_entities,
            entity_clusters=clusters,
            average_cluster_size=avg_cluster_size,
            entity_mappings_count=len(entity_mappings),
            evaluation_timestamp=datetime.utcnow().isoformat()
        )
        
        logger.info('Entity resolution evaluation completed',
                   overall_score=result.overall_score,
                   grade=result.evaluation_grade,
                   resolved_entities=result.resolved_entities)
        
        return result
    
    def calculate_entity_coherence(
        self,
        entity_mappings: Dict[str, str],
        relationships: List[Relationship],
        job_data: Dict[int, Dict[str, Any]]
    ) -> float:
        if not self.embedding_service or not entity_mappings:
            return 0.5
        
        try:
            cluster_groups = defaultdict(list)
            for old_value, new_value in entity_mappings.items():
                cluster_groups[new_value].append(old_value)
            
            if not cluster_groups:
                return 0.5
            
            all_within_similarities = []
            
            for canonical_value, cluster_values in cluster_groups.items():
                if len(cluster_values) < 2:
                    continue
                
                try:
                    value_texts = [str(v) for v in cluster_values]
                    embeddings = self.embedding_service.generate_embeddings(value_texts)
                    
                    if len(embeddings) < 2:
                        continue
                    
                    embeddings_array = np.array(embeddings)
                    
                    for i in range(len(embeddings_array)):
                        for j in range(i + 1, len(embeddings_array)):
                            sim = cosine_similarity(
                                embeddings_array[i].reshape(1, -1),
                                embeddings_array[j].reshape(1, -1)
                            )[0][0]
                            all_within_similarities.append(float(sim))
                
                except Exception as e:
                    logger.debug('Failed to calculate coherence for cluster', 
                               canonical=canonical_value, error=str(e))
                    continue
            
            if all_within_similarities:
                return float(np.mean(all_within_similarities))
            else:
                return 0.5
                
        except Exception as e:
            logger.warning('Entity coherence calculation failed', error=str(e))
            return 0.5
    
    def calculate_resolution_consistency(
        self,
        entity_mappings: Dict[str, str],
        job_data: Dict[int, Dict[str, Any]]
    ) -> float:
        if not entity_mappings:
            return 1.0
        
        try:
            reverse_mappings = defaultdict(list)
            for old_value, new_value in entity_mappings.items():
                reverse_mappings[new_value].append(old_value)
            
            consistency_scores = []
            
            for canonical_value, mapped_values in reverse_mappings.items():
                if len(mapped_values) == 1:
                    consistency_scores.append(1.0)
                else:
                    value_set = set(str(v).lower().strip() for v in mapped_values)
                    canonical_str = str(canonical_value).lower().strip()
                    
                    if canonical_str in value_set:
                        consistency_scores.append(1.0)
                    else:
                        similarity_to_canonical = []
                        for mapped_val in mapped_values:
                            mapped_str = str(mapped_val).lower().strip()
                            if mapped_str == canonical_str:
                                similarity_to_canonical.append(1.0)
                            else:
                                similarity = self._string_similarity(mapped_str, canonical_str)
                                similarity_to_canonical.append(similarity)
                        
                        if similarity_to_canonical:
                            consistency_scores.append(np.mean(similarity_to_canonical))
            
            return float(np.mean(consistency_scores)) if consistency_scores else 1.0
            
        except Exception as e:
            logger.warning('Resolution consistency calculation failed', error=str(e))
            return 0.5
    
    def calculate_entity_coverage(
        self,
        entity_mappings: Dict[str, str],
        relationships: List[Relationship],
        job_data: Dict[int, Dict[str, Any]]
    ) -> float:
        if not relationships or not job_data:
            return 0.0
        
        try:
            equivalence_rels = [
                r for r in relationships
                if r.relationship_type == RelationshipType.EQUIVALENCE
            ]
            
            if not equivalence_rels:
                return 0.0
            
            total_unique_entities = set()
            resolved_entities = set()
            
            for rel in equivalence_rels:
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
                
                source_values = set(source_df[rel.source_field].dropna().astype(str).str.strip().unique())
                target_values = set(target_df[rel.target_field].dropna().astype(str).str.strip().unique())
                
                total_unique_entities.update(source_values)
                total_unique_entities.update(target_values)
                
                for value in source_values:
                    if value in entity_mappings:
                        resolved_entities.add(value)
                
                for value in target_values:
                    if value in entity_mappings:
                        resolved_entities.add(value)
            
            if not total_unique_entities:
                return 0.0
            
            coverage = len(resolved_entities) / len(total_unique_entities)
            return float(coverage)
            
        except Exception as e:
            logger.warning('Entity coverage calculation failed', error=str(e))
            return 0.0
    
    def calculate_cross_file_alignment(
        self,
        entity_mappings: Dict[str, str],
        relationships: List[Relationship],
        job_data: Dict[int, Dict[str, Any]]
    ) -> float:
        if not relationships or not job_data:
            return 0.5
        
        try:
            equivalence_rels = [
                r for r in relationships
                if r.relationship_type == RelationshipType.EQUIVALENCE
            ]
            
            if not equivalence_rels:
                return 0.5
            
            alignment_scores = []
            
            for rel in equivalence_rels:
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
                
                source_values = set(source_df[rel.source_field].dropna().astype(str).str.strip().unique())
                target_values = set(target_df[rel.target_field].dropna().astype(str).str.strip().unique())
                
                source_resolved = set()
                target_resolved = set()
                
                for value in source_values:
                    if value in entity_mappings:
                        source_resolved.add(entity_mappings[value])
                    else:
                        source_resolved.add(value)
                
                for value in target_values:
                    if value in entity_mappings:
                        target_resolved.add(entity_mappings[value])
                    else:
                        target_resolved.add(value)
                
                if source_resolved and target_resolved:
                    intersection = len(source_resolved & target_resolved)
                    union = len(source_resolved | target_resolved)
                    jaccard = intersection / union if union > 0 else 0.0
                    alignment_scores.append(jaccard)
            
            if alignment_scores:
                return float(np.mean(alignment_scores))
            else:
                return 0.5
                
        except Exception as e:
            logger.warning('Cross-file alignment calculation failed', error=str(e))
            return 0.5
    
    def _calculate_entity_statistics(
        self,
        entity_mappings: Dict[str, str],
        relationships: List[Relationship],
        job_data: Dict[int, Dict[str, Any]]
    ) -> Tuple[int, int, int, float]:
        equivalence_rels = [
            r for r in relationships
            if r.relationship_type == RelationshipType.EQUIVALENCE
        ]
        
        total_entities = set()
        resolved_entities = set()
        
        for rel in equivalence_rels:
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
            
            source_values = set(source_df[rel.source_field].dropna().astype(str).str.strip().unique())
            target_values = set(target_df[rel.target_field].dropna().astype(str).str.strip().unique())
            
            total_entities.update(source_values)
            total_entities.update(target_values)
            
            for value in source_values:
                if value in entity_mappings:
                    resolved_entities.add(value)
            
            for value in target_values:
                if value in entity_mappings:
                    resolved_entities.add(value)
        
        cluster_groups = defaultdict(list)
        for old_value, new_value in entity_mappings.items():
            cluster_groups[new_value].append(old_value)
        
        clusters = len(cluster_groups)
        cluster_sizes = [len(values) for values in cluster_groups.values()]
        avg_cluster_size = np.mean(cluster_sizes) if cluster_sizes else 0.0
        
        return len(total_entities), len(resolved_entities), clusters, float(avg_cluster_size)
    
    def _calculate_overall_score(
        self,
        entity_coherence: float,
        resolution_consistency: float,
        entity_coverage: float,
        cross_file_alignment: float
    ) -> float:
        coherence_weight = 0.30
        consistency_weight = 0.25
        coverage_weight = 0.25
        alignment_weight = 0.20
        
        overall = (
            entity_coherence * coherence_weight +
            resolution_consistency * consistency_weight +
            entity_coverage * coverage_weight +
            cross_file_alignment * alignment_weight
        )
        
        return float(max(0.0, min(1.0, overall)))
    
    def _string_similarity(self, str1: str, str2: str) -> float:
        if not str1 or not str2:
            return 0.0
        
        if str1 == str2:
            return 1.0
        
        from difflib import SequenceMatcher
        return SequenceMatcher(None, str1, str2).ratio()

