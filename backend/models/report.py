"""Report models."""
from __future__ import annotations

from typing import Literal
from pydantic import BaseModel


class ReportRequest(BaseModel):
    title: str
    content: str
    format: Literal["csv", "pdf", "sheets"] = "pdf"
    dataset: str | None = None


class ReportResponse(BaseModel):
    id: str
    title: str
    format: str
    url: str | None = None
