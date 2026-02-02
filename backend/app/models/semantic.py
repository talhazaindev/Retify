"""Semantic domain models for domain discovery and master schema."""

from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple
from pydantic import BaseModel, Field


class Domain(BaseModel):
    """Represents a semantic domain."""

    name: str = Field(..., description="Domain name, e.g., 'price_domain'")
    semantic_meaning: str = Field(..., description="Semantic meaning, e.g., 'monetary_value'")
    columns: List[Tuple[int, str]] = Field(
        default_factory=list,
        description="List of (job_id, field_name) tuples in this domain"
    )
    data_type: str = Field(..., description="Data type, e.g., 'continuous_float', 'string', 'integer'")
    units: Set[str] = Field(default_factory=set, description="Set of units found, e.g., {'USD', '$', 'PKR'}")
    value_patterns: Set[str] = Field(
        default_factory=set,
        description="Set of value patterns, e.g., {'$X', 'X USD', 'X.XX'}"
    )
    master_field: str = Field(..., description="Canonical master field name for this domain")
    confidence: float = Field(default=0.0, ge=0.0, le=1.0, description="Confidence score for domain assignment")


class MasterSchema(BaseModel):
    """Unified master schema organized by semantic domains."""

    domains: Dict[str, Dict[str, Any]] = Field(
        ...,
        description="Domain definitions with semantic meaning, data types, units, etc."
    )
    column_mappings: Dict[Tuple[int, str], Dict[str, Any]] = Field(
        ...,
        description="Mapping from (job_id, field_name) to domain and normalization rules"
    )
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Schema creation timestamp")
    version: str = Field(default="1.0", description="Schema version")


class DomainView(BaseModel):
    """Unified view of a semantic domain across multiple files."""

    domain_name: str = Field(..., description="Name of the semantic domain")
    master_field: str = Field(..., description="Master field name for this domain")
    columns: List[Dict[str, Any]] = Field(
        ...,
        description="List of columns from different files that belong to this domain"
    )
    unified_data: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Unified data rows with normalized values"
    )
    normalization_applied: bool = Field(default=False, description="Whether normalization was applied")
    total_rows: int = Field(default=0, description="Total number of rows in unified view")

