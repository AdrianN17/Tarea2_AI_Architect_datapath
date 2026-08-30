from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
import json

from pydantic import BaseModel, field_validator

class ChatRequest(BaseModel):
    question: str
    user: str
    session_id: Optional[str] = None

class ChatResponse(BaseModel):
    user: str
    answer: str
    session_id: UUID
    trace_id: UUID
    retrieved_contexts: Optional[List[str]] = None

class HistoryItem(BaseModel):
    question: str
    answer: str
    trace_id: UUID
    session_id: UUID
    user: Optional[str] = None
    retrieved_contexts: Optional[List[str]] = None
    created_at: datetime

    @field_validator("retrieved_contexts", mode="before")
    @classmethod
    def parse_retrieved_contexts(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v)
            except (json.JSONDecodeError, ValueError):
                return None
        return v

    class Config:
        from_attributes = True

class UserSessionsResponse(BaseModel):
    user: str
    sessions: List[str]
