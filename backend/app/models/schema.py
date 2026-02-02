from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

class FieldMapping(BaseModel):
    source_field: str
    canonical_field: Optional[str] = None
    data_type: str = 'string'
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    transformations: List[str] = Field(default_factory=list)
    unit: Optional[str] = None
    description: Optional[str] = None

class SchemaDetection(BaseModel):
    job_id: int
    detected_fields: List[FieldMapping]
    sample_data: List[Dict[str, Any]] = Field(default_factory=list)
    confidence_score: float = Field(default=0.0, ge=0.0, le=1.0)
    raw_schema: Dict[str, Any] = Field(default_factory=dict)

class SchemaReview(BaseModel):
    job_id: int
    approved: bool = False
    field_mappings: List[FieldMapping]
    user_overrides: Dict[str, Any] = Field(default_factory=dict)