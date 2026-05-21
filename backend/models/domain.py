"""Domain shapes shared across services and repositories."""
from __future__ import annotations

from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class ChatbotEvent(BaseModel):
    id: Optional[str] = None
    session_id: str
    query_id: Optional[str] = None
    timestamp: Optional[datetime] = None
    intent: Optional[str] = None
    resolved: bool = False
    response_time_ms: Optional[int] = None
    user_message: Optional[str] = None
    bot_response: Optional[str] = None


class RagasScore(BaseModel):
    id: Optional[str] = None
    query_id: str
    faithfulness: float
    answer_relevance: float
    context_precision: float


class AnomalyAlert(BaseModel):
    id: Optional[str] = None
    timestamp: Optional[datetime] = None
    z_score: float
    alert_type: str
    description: str
    resolved: bool = False


class FeedbackRecord(BaseModel):
    id: Optional[str] = None
    query_id: str
    session_id: str
    rating: int
    comment: Optional[str] = None


class ABResult(BaseModel):
    id: Optional[str] = None
    query_id: str
    variant: str
    faithfulness_score: Optional[float] = None
    user_rating: Optional[int] = None
    winner: Optional[str] = None


class ReportRecord(BaseModel):
    id: Optional[str] = None
    title: str
    content: str
    format: str
    minio_path: Optional[str] = None


class ChatResult(BaseModel):
    text: str
    sources: list[str] = []
    query_id: Optional[str] = None
    variant: Optional[str] = None
