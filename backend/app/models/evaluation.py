from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class EvaluationMetrics(BaseModel):
    mean: float = Field(..., ge=0.0, le=1.0, description='Mean score')
    median: float = Field(..., ge=0.0, le=1.0, description='Median score')
    std_dev: float = Field(..., ge=0.0, description='Standard deviation')
    min: float = Field(..., ge=0.0, le=1.0, description='Minimum score')
    max: float = Field(..., ge=0.0, le=1.0, description='Maximum score')
    high_confidence_ratio: float = Field(..., ge=0.0, le=1.0, description='Ratio of high confidence scores (>=0.8)')
    low_confidence_ratio: float = Field(..., ge=0.0, le=1.0, description='Ratio of low confidence scores (<0.6)')


class ConfidenceDistribution(BaseModel):
    distribution: EvaluationMetrics = Field(..., description='Confidence score distribution')
    total_fields: int = Field(..., ge=0, description='Total number of fields')
    high_confidence_count: int = Field(..., ge=0, description='Number of high confidence mappings')
    low_confidence_count: int = Field(..., ge=0, description='Number of low confidence mappings')


class CanonicalCoherenceMetrics(BaseModel):
    overall_coherence: float = Field(..., ge=0.0, le=1.0, description='Overall canonical field coherence')
    canonical_groups: Dict[str, float] = Field(default_factory=dict, description='Coherence per canonical field')
    average_within_canonical_similarity: float = Field(..., ge=0.0, le=1.0, description='Average similarity within canonical groups')
    total_canonical_fields: int = Field(..., ge=0, description='Total number of unique canonical fields')
    fields_per_canonical: Dict[str, int] = Field(default_factory=dict, description='Number of fields per canonical')


class SchemaCoverageMetrics(BaseModel):
    total_fields: int = Field(..., ge=0, description='Total number of fields in dataset')
    mapped_fields: int = Field(..., ge=0, description='Number of successfully mapped fields')
    unmapped_fields: int = Field(..., ge=0, description='Number of unmapped fields')
    coverage_percentage: float = Field(..., ge=0.0, le=100.0, description='Percentage of fields mapped')
    unmapped_field_names: List[str] = Field(default_factory=list, description='List of unmapped field names')


class DomainAlignmentMetrics(BaseModel):
    alignment_score: float = Field(..., ge=0.0, le=1.0, description='Overall domain alignment score')
    aligned_fields: int = Field(..., ge=0, description='Number of fields aligned with domain mappings')
    misaligned_fields: int = Field(..., ge=0, description='Number of fields not aligned with domain mappings')
    alignment_percentage: float = Field(..., ge=0.0, le=100.0, description='Percentage of fields aligned')
    cross_file_consistency: float = Field(..., ge=0.0, le=1.0, description='Cross-file schema consistency score')


class SchemaEvaluationResult(BaseModel):
    overall_score: float = Field(..., ge=0.0, le=1.0, description='Overall schema evaluation score')
    confidence_distribution: ConfidenceDistribution = Field(..., description='Confidence score distribution')
    canonical_coherence: CanonicalCoherenceMetrics = Field(..., description='Canonical field coherence metrics')
    schema_coverage: SchemaCoverageMetrics = Field(..., description='Schema coverage metrics')
    domain_alignment: Optional[DomainAlignmentMetrics] = Field(None, description='Domain alignment metrics (if domain context available)')
    stability_score: Optional[float] = Field(None, ge=0.0, le=1.0, description='Schema stability score (bootstrap)')
    evaluation_grade: str = Field(..., description='Evaluation grade (A+, A, B+, etc.)')
    evaluation_timestamp: str = Field(..., description='ISO timestamp of evaluation')


class DomainEvaluationResult(BaseModel):
    embedding_coherence: float = Field(..., ge=0.0, le=1.0, description='Embedding coherence score')
    silhouette_score: float = Field(..., ge=0.0, le=1.0, description='Silhouette score (normalized)')
    domain_coverage: float = Field(..., ge=0.0, le=1.0, description='Domain coverage percentage')
    stability_score: float = Field(..., ge=0.0, le=1.0, description='Domain stability score')
    davies_bouldin_index: float = Field(..., ge=0.0, le=1.0, description='Davies-Bouldin index (normalized)')
    overall_score: float = Field(..., ge=0.0, le=1.0, description='Overall domain evaluation score')
    evaluation_grade: str = Field(..., description='Evaluation grade')
    domain_count: int = Field(..., ge=0, description='Number of domains discovered')
    total_fields: int = Field(..., ge=0, description='Total number of fields')
    fields_in_domains: int = Field(..., ge=0, description='Number of fields in domains')
    evaluation_timestamp: str = Field(..., description='ISO timestamp of evaluation')


class RelationshipEvaluationResult(BaseModel):
    confidence_distribution: Dict[str, Any] = Field(..., description='Confidence score distribution')
    relationship_coverage: float = Field(..., ge=0.0, le=1.0, description='Relationship coverage score')
    stability_score: float = Field(..., ge=0.0, le=1.0, description='Relationship stability score')
    alignment_quality: float = Field(..., ge=0.0, le=1.0, description='Alignment quality score')
    overall_score: float = Field(..., ge=0.0, le=1.0, description='Overall relationship evaluation score')
    evaluation_grade: str = Field(..., description='Evaluation grade')
    total_relationships: int = Field(..., ge=0, description='Total number of relationships')
    by_type: Dict[str, int] = Field(default_factory=dict, description='Relationships by type')
    by_strategy: Dict[str, int] = Field(default_factory=dict, description='Relationships by strategy')
    high_confidence_count: int = Field(..., ge=0, description='Number of high confidence relationships')
    low_confidence_count: int = Field(..., ge=0, description='Number of low confidence relationships')
    evaluation_timestamp: str = Field(..., description='ISO timestamp of evaluation')


class EntityResolutionEvaluationResult(BaseModel):
    entity_coherence: float = Field(..., ge=0.0, le=1.0, description='Entity coherence score')
    resolution_consistency: float = Field(..., ge=0.0, le=1.0, description='Resolution consistency score')
    entity_coverage: float = Field(..., ge=0.0, le=1.0, description='Entity coverage percentage')
    cross_file_alignment: float = Field(..., ge=0.0, le=1.0, description='Cross-file entity alignment score')
    overall_score: float = Field(..., ge=0.0, le=1.0, description='Overall entity resolution evaluation score')
    evaluation_grade: str = Field(..., description='Evaluation grade')
    total_entities: int = Field(..., ge=0, description='Total number of unique entities')
    resolved_entities: int = Field(..., ge=0, description='Number of resolved entities')
    entity_clusters: int = Field(..., ge=0, description='Number of entity clusters')
    average_cluster_size: float = Field(..., ge=0.0, description='Average cluster size')
    entity_mappings_count: int = Field(..., ge=0, description='Number of entity mappings')
    evaluation_timestamp: str = Field(..., description='ISO timestamp of evaluation')


class EvaluationGrade:
    
    @staticmethod
    def calculate_grade(score: float) -> str:
        if score >= 0.95:
            return 'A+'
        elif score >= 0.90:
            return 'A'
        elif score >= 0.85:
            return 'A-'
        elif score >= 0.80:
            return 'B+'
        elif score >= 0.75:
            return 'B'
        elif score >= 0.70:
            return 'B-'
        elif score >= 0.65:
            return 'C+'
        elif score >= 0.60:
            return 'C'
        else:
            return 'D'

