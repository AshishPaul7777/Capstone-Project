"""Analyze endpoint models."""
from __future__ import annotations

from typing import Annotated
from pydantic import BaseModel, AfterValidator

from models.chat import non_empty_text, within_token_budget, no_pii


class AnalyzeRequest(BaseModel):
    query: str
    session_id: str
    lookback_days: int = 7


SafeAlertText = Annotated[
    str,
    AfterValidator(non_empty_text),
    AfterValidator(within_token_budget(8000)),
    AfterValidator(no_pii),
]


class AnomalyAlertModel(BaseModel):
    z_score: float
    alert_type: str
    description: SafeAlertText
    resolved: bool = False


class AnalyzeResponse(BaseModel):
    summary: str
    alerts: list[AnomalyAlertModel] = []
    forecast: dict | None = None


class ConversationHealth(BaseModel):
    sentiment: str
    intent_clarity: float
    drop_off_risk: float
    notes: str
