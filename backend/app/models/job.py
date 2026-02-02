from datetime import datetime
from enum import Enum
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field
from sqlalchemy import JSON
from sqlmodel import Field as SQLField, SQLModel

class JobStatus(str, Enum):
    PENDING = 'pending'
    PROCESSING = 'processing'
    COMPLETED = 'completed'
    FAILED = 'failed'
    CANCELLED = 'cancelled'

class JobStage(str, Enum):
    UPLOADED = 'uploaded'
    EXTRACTING = 'extracting'
    SCHEMA_DETECTION = 'schema_detection'
    STANDARDIZING = 'standardizing'
    MATCHING = 'matching'
    PROFILING = 'profiling'
    STORING = 'storing'
    COMPLETED = 'completed'

class JobBase(SQLModel):
    filename: str
    file_type: str
    file_size: int
    status: JobStatus = JobStatus.PENDING
    current_stage: Optional[JobStage] = None
    progress: int = Field(default=0, ge=0, le=100)
    error_message: Optional[str] = None
    job_metadata: Dict[str, Any] = SQLField(default_factory=dict, sa_type=JSON)

class Job(JobBase, table=True):
    __tablename__ = 'jobs'
    id: Optional[int] = SQLField(default=None, primary_key=True)
    created_at: datetime = SQLField(default_factory=datetime.utcnow)
    updated_at: datetime = SQLField(default_factory=datetime.utcnow, sa_column_kwargs={'onupdate': datetime.utcnow})

class JobResponse(BaseModel):
    id: int
    filename: str
    file_type: str
    file_size: int
    status: JobStatus
    current_stage: Optional[JobStage]
    progress: int
    error_message: Optional[str]
    metadata: Dict[str, Any] = Field(default_factory=dict, alias='job_metadata')

    class Config:
        from_attributes = True
        populate_by_name = True

class JobCreate(BaseModel):
    filename: str
    file_type: str
    file_size: int