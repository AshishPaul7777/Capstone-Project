"""Analyze router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from api.v1.controllers.analyze_controller import AnalyzeController
from middleware.rate_limit import limiter
from models.analyze import AnalyzeRequest, AnalyzeResponse

router = APIRouter(prefix="/analyze", tags=["analyze"])


@router.post("/", response_model=AnalyzeResponse)
@limiter.limit("10/minute")
async def analyze(
    request: Request,
    body: AnalyzeRequest,
    controller: AnalyzeController = Depends(AnalyzeController),
):
    return await controller.handle(body)
