from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

class FixProposal(BaseModel):
    fix_id: str
    issue_type: str
    issue_subtype: Optional[str] = None
    column: Optional[str] = None
    severity: str = 'medium'
    description: str
    before_example: Any = None
    after_example: Any = None
    affected_rows: int = 0
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    fix_category: str = 'general'

class FixReviewRequest(BaseModel):
    job_id: int
    approved_fix_ids: List[str] = Field(default_factory=list)
    rejected_fix_ids: List[str] = Field(default_factory=list)
    manual_fixes: List[Dict[str, Any]] = Field(default_factory=list)
    skip_all: bool = False

class FixReviewResponse(BaseModel):
    job_id: int
    total_issues: int
    total_fixes_proposed: int
    fixes_by_category: Dict[str, int] = Field(default_factory=dict)
    fixes: List[FixProposal] = Field(default_factory=list)
    can_skip: bool = True

class FixApplicationResult(BaseModel):
    job_id: int
    fixes_applied: int
    fixes_rejected: int
    manual_fixes_applied: int
    rows_affected: int
    before_stats: Dict[str, Any] = Field(default_factory=dict)
    after_stats: Dict[str, Any] = Field(default_factory=dict)