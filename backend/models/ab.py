"""A/B testing models."""
from typing import Literal
from pydantic import BaseModel


class ABRequest(BaseModel):
    query: str
    session_id: str
    force_variant: Literal["A", "B"] | None = None


class ABResponse(BaseModel):
    variant: Literal["A", "B"]
    response: str
    query_id: str


class ABWinner(BaseModel):
    winner: str | None
    samples: int
    delta_faithfulness: float
