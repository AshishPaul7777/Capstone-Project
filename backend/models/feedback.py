"""Feedback models."""
from pydantic import BaseModel, Field


class FeedbackRequest(BaseModel):
    query_id: str
    session_id: str
    rating: int = Field(..., ge=-1, le=1)
    comment: str | None = None


class FeedbackResponse(BaseModel):
    id: str
    status: str = "recorded"
