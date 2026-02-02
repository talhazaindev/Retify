from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from sqlalchemy import JSON
from sqlmodel import Field as SQLField, SQLModel

class RelationshipType(str, Enum):
    EQUIVALENCE = 'equivalence'
    FOREIGN_KEY = 'foreign_key'
    HIERARCHICAL = 'hierarchical'
    ENRICHMENT = 'enrichment'

class MatchStrategy(str, Enum):
    EXACT = 'exact'
    FUZZY = 'fuzzy'
    SEMANTIC = 'semantic'
    DATA_OVERLAP = 'data_overlap'
    HYBRID = 'hybrid'
    CANONICAL = 'canonical'

class ValidationStatus(str, Enum):
    PENDING = 'pending'
    APPROVED = 'approved'
    REJECTED = 'rejected'

class RelationshipBase(SQLModel):
    job_id: int = Field(..., description='Parent job or session ID')
    source_file_id: int = Field(..., description='Job ID of source file')
    source_field: str = Field(..., description='Source field name')
    target_file_id: int = Field(..., description='Job ID of target file')
    target_field: str = Field(..., description='Target field name')
    relationship_type: RelationshipType = Field(..., description='Type of relationship')
    confidence: float = Field(default=0.0, ge=0.0, le=1.0, description='Confidence score')
    match_strategy: MatchStrategy = Field(..., description='Strategy used to detect this relationship')
    validation_status: ValidationStatus = Field(default=ValidationStatus.PENDING, description='Validation status')
    relationship_metadata: Dict[str, Any] = SQLField(default_factory=dict, sa_type=JSON, description='Additional relationship properties')

class Relationship(RelationshipBase, table=True):
    __tablename__ = 'relationships'
    id: Optional[int] = SQLField(default=None, primary_key=True)
    created_at: datetime = SQLField(default_factory=datetime.utcnow)
    updated_at: datetime = SQLField(default_factory=datetime.utcnow, sa_column_kwargs={'onupdate': datetime.utcnow})

class RelationshipCandidate(BaseModel):
    source_file_id: int = Field(..., description='Job ID of source file')
    source_field: str = Field(..., description='Source field name')
    source_filename: str = Field(..., description='Source filename')
    target_file_id: int = Field(..., description='Job ID of target file')
    target_field: str = Field(..., description='Target field name')
    target_filename: str = Field(..., description='Target filename')
    relationship_type: RelationshipType = Field(..., description='Type of relationship')
    confidence: float = Field(..., ge=0.0, le=1.0, description='Confidence score')
    match_strategy: MatchStrategy = Field(..., description='Detection strategy')
    evidence: Dict[str, Any] = Field(default_factory=dict, description='Evidence supporting this relationship')
    sample_matches: List[Dict[str, Any]] = Field(default_factory=list, description='Sample matching values')

class RelationshipRequest(BaseModel):
    source_file_id: int = Field(..., description='Job ID of source file')
    source_field: str = Field(..., description='Source field name')
    target_file_id: int = Field(..., description='Job ID of target file')
    target_field: str = Field(..., description='Target field name')
    relationship_type: RelationshipType = Field(..., description='Type of relationship')
    match_strategy: Optional[MatchStrategy] = Field(None, description='Detection strategy')
    confidence: Optional[float] = Field(None, ge=0.0, le=1.0, description='Confidence score')
    metadata: Dict[str, Any] = Field(default_factory=dict, description='Additional metadata')

class RelationshipResponse(BaseModel):
    relationships: List[Relationship] = Field(default_factory=list, description='Approved relationships')
    candidates: List[RelationshipCandidate] = Field(default_factory=list, description='Detected relationship candidates')
    detection_stats: Dict[str, Any] = Field(default_factory=dict, description='Statistics about detection')

class RelationshipApprovalRequest(BaseModel):
    approved_ids: List[int] = Field(default_factory=list, description='IDs of relationships to approve')
    rejected_ids: List[int] = Field(default_factory=list, description='IDs of relationships to reject')

class RelationshipDetectionRequest(BaseModel):
    job_ids: List[int] = Field(..., description='List of job IDs to analyze')
    detection_strategies: List[str] = Field(default_factory=lambda: ['canonical', 'similarity'], description='Strategies to use for detection')
    min_confidence: float = Field(default=0.6, ge=0.0, le=1.0, description='Minimum confidence threshold')

class FieldWithRelationships(BaseModel):
    job_id: int = Field(..., description='Job ID containing this field')
    filename: str = Field(..., description='Filename')
    source_field: str = Field(..., description='Source field name')
    canonical_field: Optional[str] = Field(None, description='Canonical field name if mapped')
    data_type: Optional[str] = Field(None, description='Data type')
    relationships: List[Dict[str, Any]] = Field(default_factory=list, description='List of relationships for this field')

class AllFieldsResponse(BaseModel):
    fields: List[FieldWithRelationships] = Field(default_factory=list, description='All fields from all jobs')
    total_fields: int = Field(default=0, description='Total number of fields')
    total_relationships: int = Field(default=0, description='Total number of relationships')