from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

class FieldPreview(BaseModel):
    source_field: str
    canonical_field: Optional[str] = None
    data_type_before: str
    data_type_after: str
    sample_values_before: List[Any] = Field(default_factory=list)
    sample_values_after: List[Any] = Field(default_factory=list)
    transformation_applied: Optional[str] = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    relationships: List[Dict[str, Any]] = Field(default_factory=list, description='Relationships for this field')

class FilePreview(BaseModel):
    filename: str
    file_type: str
    row_count_before: int
    row_count_after: int
    column_count_before: int
    column_count_after: int
    fields: List[FieldPreview] = Field(default_factory=list)
    sample_data_before: List[Dict[str, Any]] = Field(default_factory=list)
    sample_data_after: List[Dict[str, Any]] = Field(default_factory=list)
    transformations_summary: Dict[str, Any] = Field(default_factory=dict)

class ProcessingPreviewResponse(BaseModel):
    job_id: int
    files: List[FilePreview] = Field(default_factory=list)
    total_rows_before: int = 0
    total_rows_after: int = 0
    total_columns_before: int = 0
    total_columns_after: int = 0
    fixes_to_apply: int = 0
    standardization_changes: int = 0

class FieldTransformation(BaseModel):
    old_field: str
    new_field: str
    transformation_type: str
    data_type_before: str
    data_type_after: str
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    relationships: List[Dict[str, Any]] = Field(default_factory=list)
    sample_values: List[Any] = Field(default_factory=list)
    description: Optional[str] = None
    canonical_field: Optional[str] = None

class FileTransformations(BaseModel):
    filename: str
    file_type: str
    transformations: List[FieldTransformation] = Field(default_factory=list)
    json_schema: Dict[str, Any] = Field(default_factory=dict)
    total_transformations: int = 0
    mapped_fields: int = 0
    unmapped_fields: int = 0

class TransformationsPreviewResponse(BaseModel):
    job_id: int
    files: List[FileTransformations] = Field(default_factory=list)
    total_files: int = 0
    total_transformations: int = 0
    total_mapped_fields: int = 0
    total_unmapped_fields: int = 0