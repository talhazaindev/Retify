from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from sqlalchemy import JSON, Text
from sqlmodel import Field as SQLField, SQLModel

class ChatMessageBase(SQLModel):
    role: str = Field(..., description="Message role: 'user' or 'assistant'")
    content: str = Field(..., description='Message content')
    sources: Dict[str, Any] = SQLField(default_factory=dict, sa_type=JSON, description='Source references for the message')
    created_at: datetime = SQLField(default_factory=datetime.utcnow)

class ConversationBase(SQLModel):
    job_id: int = Field(..., description='Associated job ID')
    created_at: datetime = SQLField(default_factory=datetime.utcnow)
    updated_at: datetime = SQLField(default_factory=datetime.utcnow, sa_column_kwargs={'onupdate': datetime.utcnow})

class Conversation(ConversationBase, table=True):
    __tablename__ = 'conversations'
    id: Optional[int] = SQLField(default=None, primary_key=True)

class ChatMessage(ChatMessageBase, table=True):
    __tablename__ = 'chat_messages'
    id: Optional[int] = SQLField(default=None, primary_key=True)
    conversation_id: int = SQLField(foreign_key='conversations.id', index=True)

class ChatRequest(BaseModel):
    job_id: int = Field(..., description='Job ID for context')
    message: str = Field(..., description='User message')
    conversation_id: Optional[int] = Field(None, description='Optional conversation ID to continue existing conversation')

class SourceReference(BaseModel):
    type: str = Field(..., description="Source type: 'schema', 'metadata', 'warehouse', 'document'")
    reference: str = Field(..., description='Reference identifier')
    description: Optional[str] = Field(None, description='Human-readable description')
    metadata: Dict[str, Any] = Field(default_factory=dict, description='Additional metadata')

class ChatResponse(BaseModel):
    message: str = Field(..., description='Assistant response')
    sources: List[SourceReference] = Field(default_factory=list, description='Source references')
    conversation_id: int = Field(..., description='Conversation ID')
    confidence: float = Field(default=0.8, ge=0.0, le=1.0, description='Confidence score')
    message_id: Optional[int] = Field(None, description='Message ID in database')

class ConversationHistory(BaseModel):
    conversation_id: int
    job_id: int
    messages: List[Dict[str, Any]] = Field(default_factory=list, description='List of messages')
    created_at: datetime
    updated_at: datetime

class ContextInfo(BaseModel):
    job_id: int
    has_schema: bool = Field(default=False, description='Whether schema detection is available')
    has_issues: bool = Field(default=False, description='Whether quality issues are available')
    has_stats: bool = Field(default=False, description='Whether processing stats are available')
    has_warehouse: bool = Field(default=False, description='Whether warehouse data is available')
    schema_fields: List[str] = Field(default_factory=list, description='Available schema fields')
    warehouse_tables: List[str] = Field(default_factory=list, description='Available warehouse tables')
    total_issues: int = Field(default=0, description='Total number of quality issues')