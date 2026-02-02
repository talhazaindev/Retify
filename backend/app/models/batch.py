from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from sqlalchemy import JSON
from sqlmodel import Field as SQLField, SQLModel


class BatchStatus(str, Enum):
    PENDING = 'pending'
    UPLOADING = 'uploading'
    READY = 'ready'
    DOMAIN_DISCOVERY_IN_PROGRESS = 'domain_discovery_in_progress'
    DOMAIN_DISCOVERY_COMPLETED = 'domain_discovery_completed'
    DOMAIN_DISCOVERY_FAILED = 'domain_discovery_failed'
    COMPLETED = 'completed'
    FAILED = 'failed'


class BatchBase(SQLModel):
    batch_id: str = Field(..., description='Unique batch identifier')
    job_ids: List[int] = SQLField(default_factory=list, sa_type=JSON, description='List of job IDs in this batch')
    status: BatchStatus = Field(default=BatchStatus.PENDING, description='Batch status')
    domain_discovery_completed: bool = Field(default=False, description='Whether domain discovery has completed')
    batch_metadata: Dict[str, Any] = SQLField(default_factory=dict, sa_type=JSON, description='Batch metadata')


class Batch(BatchBase, table=True):
    __tablename__ = 'batches'
    id: Optional[int] = SQLField(default=None, primary_key=True)
    created_at: datetime = SQLField(default_factory=datetime.utcnow)
    updated_at: datetime = SQLField(default_factory=datetime.utcnow, sa_column_kwargs={'onupdate': datetime.utcnow})


class BatchResponse(BaseModel):
    id: int
    batch_id: str
    job_ids: List[int]
    status: BatchStatus
    domain_discovery_completed: bool
    metadata: Dict[str, Any] = Field(default_factory=dict, alias='batch_metadata')
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
        populate_by_name = True


class BatchCreate(BaseModel):
    batch_id: str
    job_ids: List[int] = Field(default_factory=list)

