"""Chat request/response Pydantic models with safety validators."""
from __future__ import annotations

import re
from typing import Annotated
from pydantic import BaseModel, AfterValidator, Field

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"\b(?:\+?\d{1,3}[ -]?)?(?:\(?\d{3}\)?[ -]?)?\d{3}[ -]?\d{4}\b")
_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")


def non_empty_text(v: str) -> str:
    if not v or not v.strip():
        raise ValueError("response cannot be empty")
    return v


def within_token_budget(max_tokens: int = 8000):
    def _validator(v: str) -> str:
        if len(v.split()) > max_tokens:
            raise ValueError(f"response exceeds {max_tokens} token budget")
        return v
    return _validator


def no_pii(v: str) -> str:
    v = _EMAIL_RE.sub("[REDACTED_EMAIL]", v)
    v = _PHONE_RE.sub("[REDACTED_PHONE]", v)
    v = _SSN_RE.sub("[REDACTED_SSN]", v)
    return v


SafeText = Annotated[
    str,
    AfterValidator(non_empty_text),
    AfterValidator(within_token_budget(8000)),
    AfterValidator(no_pii),
]


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    session_id: str = Field(..., min_length=1)


class ChatResponse(BaseModel):
    response: SafeText
    sources: list[str] = []
    query_id: str
    variant: str | None = None
