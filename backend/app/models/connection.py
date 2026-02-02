from typing import Any, Dict, Optional
from pydantic import BaseModel, Field

class SQLConnectionConfig(BaseModel):
    host: str
    port: str = '5432'
    database: str
    username: str
    password: str
    db_type: str = 'postgresql'

class APIConnectionConfig(BaseModel):
    url: str
    method: str = 'GET'
    headers: Dict[str, Any] = Field(default_factory=dict)
    auth_type: str = 'none'
    api_key: Optional[str] = None
    bearer_token: Optional[str] = None

class ERPConnectionConfig(BaseModel):
    system: str = 'sap'
    connection_string: str
    username: Optional[str] = None
    password: Optional[str] = None