"""Analyze controller."""
from __future__ import annotations

from fastapi import Depends, HTTPException

from models.analyze import AnalyzeRequest, AnalyzeResponse
from services.anomaly_service import AnomalyService


class AnalyzeController:
    def __init__(self, service: AnomalyService = Depends(AnomalyService)) -> None:
        self.service = service

    async def handle(self, request: AnalyzeRequest) -> AnalyzeResponse:
        if not request.query.strip():
            raise HTTPException(400, "Query cannot be empty")
        return await self.service.analyze(
            request.query, request.session_id, request.lookback_days,
        )
