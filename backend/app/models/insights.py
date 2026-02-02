from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

class SQLQuery(BaseModel):
    query: str
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    explanation: Optional[str] = None
    parameters: Dict[str, Any] = Field(default_factory=dict)

class InsightRequest(BaseModel):
    question: str
    context: Optional[Dict[str, Any]] = Field(default_factory=dict)

class InsightResponse(BaseModel):
    question: str
    sql_query: SQLQuery
    results: List[Dict[str, Any]] = Field(default_factory=list)
    narration: str
    visualization_suggestions: List[str] = Field(default_factory=list)