from datetime import datetime
from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
from collections import defaultdict
from sklearn.metrics.pairwise import cosine_similarity
from app.core.logging import get_logger
from app.models.evaluation import (
    SchemaEvaluationResult,
    ConfidenceDistribution,
    EvaluationMetrics,
    CanonicalCoherenceMetrics,
    SchemaCoverageMetrics,
    DomainAlignmentMetrics,
    EvaluationGrade
)
from app.services.llm.embeddings import EmbeddingService
from app.services.processing.phase_5_validation_reporting.evaluation_coordinator import EvaluationCoordinator

logger = get_logger(__name__)


class SchemaEvaluator:
    
    def __init__(self):
        self.embedding_service = None
        self.evaluation_coordinator = EvaluationCoordinator()
        self._initialize_embedding_service()
    
    def _initialize_embedding_service(self):
        try:
            self.embedding_service = EmbeddingService()
            self.embedding_service.preload_model()
            logger.info('Embedding service initialized for schema evaluation')
        except Exception as e:
            logger.warning('Embedding service not available for schema evaluation', error=str(e))
            self.embedding_service = None
    
    def evaluate_schema_matching(
        self,
        schema_detection: Dict[str, Any],
        df: pd.DataFrame,
        domain_context: Optional[Dict[str, Any]] = None
    ) -> SchemaEvaluationResult:
        logger.info('Starting schema evaluation', 
                   fields_count=len(schema_detection.get('fields', [])),
                   has_domain_context=domain_context is not None)
        
        confidence_dist = self.calculate_confidence_distribution(schema_detection)
        canonical_coherence = self.calculate_canonical_coherence(schema_detection, df, domain_context)
        schema_coverage = self.calculate_schema_coverage(schema_detection, df)
        domain_alignment = None
        if domain_context:
            domain_alignment = self.calculate_domain_alignment(schema_detection, domain_context, df)
        
        overall_score = self._calculate_overall_score(
            confidence_dist,
            canonical_coherence,
            schema_coverage,
            domain_alignment
        )
        
        evaluation_grade = EvaluationGrade.calculate_grade(overall_score)
        
        result = SchemaEvaluationResult(
            overall_score=round(overall_score, 3),
            confidence_distribution=confidence_dist,
            canonical_coherence=canonical_coherence,
            schema_coverage=schema_coverage,
            domain_alignment=domain_alignment,
            stability_score=None,
            evaluation_grade=evaluation_grade,
            evaluation_timestamp=datetime.utcnow().isoformat()
        )
        
        logger.info('Schema evaluation completed', 
                   overall_score=result.overall_score,
                   grade=result.evaluation_grade,
                   coverage=result.schema_coverage.coverage_percentage)
        
        return result
    
    def calculate_confidence_distribution(
        self,
        schema_detection: Dict[str, Any]
    ) -> ConfidenceDistribution:
        fields = schema_detection.get('fields', [])
        if not fields:
            return ConfidenceDistribution(
                distribution=EvaluationMetrics(
                    mean=0.0, median=0.0, std_dev=0.0,
                    min=0.0, max=0.0,
                    high_confidence_ratio=0.0, low_confidence_ratio=0.0
                ),
                total_fields=0,
                high_confidence_count=0,
                low_confidence_count=0
            )
        
        confidences = [field.get('confidence', 0.5) for field in fields]
        confidences_array = np.array(confidences)
        
        high_confidence = sum(1 for c in confidences if c >= 0.8)
        low_confidence = sum(1 for c in confidences if c < 0.6)
        
        metrics = EvaluationMetrics(
            mean=float(np.mean(confidences_array)),
            median=float(np.median(confidences_array)),
            std_dev=float(np.std(confidences_array)),
            min=float(np.min(confidences_array)),
            max=float(np.max(confidences_array)),
            high_confidence_ratio=high_confidence / len(confidences) if confidences else 0.0,
            low_confidence_ratio=low_confidence / len(confidences) if confidences else 0.0
        )
        
        return ConfidenceDistribution(
            distribution=metrics,
            total_fields=len(fields),
            high_confidence_count=high_confidence,
            low_confidence_count=low_confidence
        )
    
    def calculate_canonical_coherence(
        self,
        schema_detection: Dict[str, Any],
        df: pd.DataFrame,
        domain_context: Optional[Dict[str, Any]] = None
    ) -> CanonicalCoherenceMetrics:
        fields = schema_detection.get('fields', [])
        if not fields or not self.embedding_service:
            return CanonicalCoherenceMetrics(
                overall_coherence=0.5,
                canonical_groups={},
                average_within_canonical_similarity=0.5,
                total_canonical_fields=0,
                fields_per_canonical={}
            )
        
        canonical_groups = defaultdict(list)
        for field in fields:
            canonical = field.get('canonical_field')
            source = field.get('source_field')
            if canonical and source:
                canonical_groups[canonical].append(source)
        
        if not canonical_groups:
            return CanonicalCoherenceMetrics(
                overall_coherence=0.5,
                canonical_groups={},
                average_within_canonical_similarity=0.5,
                total_canonical_fields=0,
                fields_per_canonical={}
            )
        
        canonical_coherences = {}
        all_within_similarities = []
        
        for canonical, source_fields in canonical_groups.items():
            if len(source_fields) < 2:
                canonical_coherences[canonical] = 1.0
                continue
            
            try:
                field_texts = []
                for field_name in source_fields:
                    if field_name in df.columns:
                        sample_values = df[field_name].dropna().head(5).astype(str).tolist()
                        field_text = f"{field_name} {' '.join(sample_values)}"
                    else:
                        field_text = field_name
                    field_texts.append(field_text)
                
                if len(field_texts) < 2:
                    canonical_coherences[canonical] = 1.0
                    continue
                
                embeddings = self.embedding_service.generate_embeddings(field_texts)
                if len(embeddings) < 2:
                    canonical_coherences[canonical] = 0.5
                    continue
                
                embeddings_array = np.array(embeddings)
                similarities = []
                
                for i in range(len(embeddings_array)):
                    for j in range(i + 1, len(embeddings_array)):
                        sim = cosine_similarity(
                            embeddings_array[i].reshape(1, -1),
                            embeddings_array[j].reshape(1, -1)
                        )[0][0]
                        similarities.append(float(sim))
                        all_within_similarities.append(float(sim))
                
                if similarities:
                    avg_similarity = np.mean(similarities)
                    canonical_coherences[canonical] = float(avg_similarity)
                else:
                    canonical_coherences[canonical] = 0.5
                    
            except Exception as e:
                logger.warning('Failed to calculate coherence for canonical field', 
                             canonical=canonical, error=str(e))
                canonical_coherences[canonical] = 0.5
        
        overall_coherence = np.mean(list(canonical_coherences.values())) if canonical_coherences else 0.5
        avg_within_similarity = np.mean(all_within_similarities) if all_within_similarities else 0.5
        
        fields_per_canonical = {canonical: len(fields) for canonical, fields in canonical_groups.items()}
        
        return CanonicalCoherenceMetrics(
            overall_coherence=float(overall_coherence),
            canonical_groups=canonical_coherences,
            average_within_canonical_similarity=float(avg_within_similarity),
            total_canonical_fields=len(canonical_groups),
            fields_per_canonical=fields_per_canonical
        )
    
    def calculate_schema_coverage(
        self,
        schema_detection: Dict[str, Any],
        df: pd.DataFrame
    ) -> SchemaCoverageMetrics:
        fields = schema_detection.get('fields', [])
        total_fields = len(df.columns)
        
        mapped_fields = len([f for f in fields if f.get('canonical_field')])
        unmapped_fields = total_fields - mapped_fields
        
        unmapped_field_names = []
        mapped_field_names = {f.get('source_field') for f in fields if f.get('canonical_field')}
        for col in df.columns:
            if col not in mapped_field_names:
                unmapped_field_names.append(col)
        
        coverage_percentage = (mapped_fields / total_fields * 100) if total_fields > 0 else 0.0
        
        return SchemaCoverageMetrics(
            total_fields=total_fields,
            mapped_fields=mapped_fields,
            unmapped_fields=unmapped_fields,
            coverage_percentage=round(coverage_percentage, 2),
            unmapped_field_names=unmapped_field_names
        )
    
    def calculate_domain_alignment(
        self,
        schema_detection: Dict[str, Any],
        domain_context: Dict[str, Any],
        df: pd.DataFrame
    ) -> DomainAlignmentMetrics:
        if not domain_context or not domain_context.get('column_mappings'):
            return DomainAlignmentMetrics(
                alignment_score=0.5,
                aligned_fields=0,
                misaligned_fields=0,
                alignment_percentage=0.0,
                cross_file_consistency=0.5
            )
        
        domain_mappings = domain_context.get('column_mappings', {})
        schema_fields = schema_detection.get('fields', [])
        
        aligned_count = 0
        misaligned_count = 0
        
        for field in schema_fields:
            source_field = field.get('source_field')
            schema_canonical = field.get('canonical_field')
            
            if source_field in domain_mappings:
                domain_mapping = domain_mappings[source_field]
                domain_canonical = domain_mapping.get('master_field')
                
                if schema_canonical == domain_canonical:
                    aligned_count += 1
                else:
                    misaligned_count += 1
            else:
                misaligned_count += 1
        
        total_fields = len(schema_fields)
        alignment_percentage = (aligned_count / total_fields * 100) if total_fields > 0 else 0.0
        
        alignment_score = aligned_count / total_fields if total_fields > 0 else 0.0
        
        cross_file_consistency = self._calculate_cross_file_consistency(
            schema_fields,
            domain_mappings
        )
        
        return DomainAlignmentMetrics(
            alignment_score=round(alignment_score, 3),
            aligned_fields=aligned_count,
            misaligned_fields=misaligned_count,
            alignment_percentage=round(alignment_percentage, 2),
            cross_file_consistency=round(cross_file_consistency, 3)
        )
    
    def calculate_schema_stability(
        self,
        job_ids: List[int]
    ) -> float:
        from app.database.connection import get_session
        from app.models.job import Job
        
        session_gen = get_session()
        session = next(session_gen)
        
        try:
            schema_detections = []
            for job_id in job_ids:
                job = session.get(Job, job_id)
                if not job or not job.job_metadata:
                    continue
                
                schema = job.job_metadata.get('schema_detection')
                if schema:
                    schema_detections.append(schema)
            
            if len(schema_detections) < 2:
                return 1.0
            
            def evaluate_schema_consistency(schemas: List[Dict[str, Any]]) -> float:
                if not schemas:
                    return 0.0
                
                canonical_field_sets = []
                for schema in schemas:
                    fields = schema.get('fields', [])
                    canonical_set = {f.get('canonical_field') for f in fields if f.get('canonical_field')}
                    canonical_field_sets.append(canonical_set)
                
                if not canonical_field_sets:
                    return 0.0
                
                base_set = canonical_field_sets[0]
                similarities = []
                
                for other_set in canonical_field_sets[1:]:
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
                schema_detections,
                evaluate_schema_consistency
            )
            
            return float(stability)
            
        except Exception as e:
            logger.warning('Schema stability calculation failed', error=str(e))
            return 0.5
        finally:
            try:
                session.close()
            except Exception:
                pass
    
    def _calculate_overall_score(
        self,
        confidence_dist: ConfidenceDistribution,
        canonical_coherence: CanonicalCoherenceMetrics,
        schema_coverage: SchemaCoverageMetrics,
        domain_alignment: Optional[DomainAlignmentMetrics]
    ) -> float:
        confidence_weight = 0.25
        coherence_weight = 0.30
        coverage_weight = 0.25
        alignment_weight = 0.20
        
        confidence_score = confidence_dist.distribution.mean
        coherence_score = canonical_coherence.overall_coherence
        coverage_score = schema_coverage.coverage_percentage / 100.0
        
        if domain_alignment:
            alignment_score = domain_alignment.alignment_score
        else:
            alignment_score = 0.5
            alignment_weight = 0.0
            coverage_weight = 0.30
            coherence_weight = 0.35
        
        total_weight = confidence_weight + coherence_weight + coverage_weight + alignment_weight
        
        overall = (
            confidence_score * confidence_weight +
            coherence_score * coherence_weight +
            coverage_score * coverage_weight +
            alignment_score * alignment_weight
        ) / total_weight if total_weight > 0 else 0.0
        
        return float(max(0.0, min(1.0, overall)))
    
    def _calculate_cross_file_consistency(
        self,
        schema_fields: List[Dict[str, Any]],
        domain_mappings: Dict[str, Dict[str, Any]]
    ) -> float:
        canonical_to_domain = {}
        
        for field in schema_fields:
            source = field.get('source_field')
            canonical = field.get('canonical_field')
            
            if source in domain_mappings and canonical:
                domain_canonical = domain_mappings[source].get('master_field')
                if domain_canonical:
                    if canonical not in canonical_to_domain:
                        canonical_to_domain[canonical] = []
                    canonical_to_domain[canonical].append(domain_canonical)
        
        if not canonical_to_domain:
            return 0.5
        
        consistency_scores = []
        for canonical, domain_canonicals in canonical_to_domain.items():
            if len(set(domain_canonicals)) == 1:
                consistency_scores.append(1.0)
            else:
                most_common = max(set(domain_canonicals), key=domain_canonicals.count)
                consistency = domain_canonicals.count(most_common) / len(domain_canonicals)
                consistency_scores.append(consistency)
        
        return np.mean(consistency_scores) if consistency_scores else 0.5

