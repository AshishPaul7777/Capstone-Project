"""RAGAS evaluation models."""
from pydantic import BaseModel


class EvalRequest(BaseModel):
    query_id: str
    query: str
    answer: str
    contexts: list[str]


class EvalResponse(BaseModel):
    query_id: str
    status: str = "queued"


class EvalScore(BaseModel):
    query_id: str
    faithfulness: float
    answer_relevance: float
    context_precision: float
