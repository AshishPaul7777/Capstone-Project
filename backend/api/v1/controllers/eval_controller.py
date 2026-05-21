"""Eval controller."""
from __future__ import annotations

from fastapi import BackgroundTasks, Depends

from models.eval import EvalRequest, EvalResponse
from services.eval_service import EvalService


class EvalController:
    def __init__(self, service: EvalService = Depends(EvalService)) -> None:
        self.service = service

    async def handle(self, request: EvalRequest, background: BackgroundTasks) -> EvalResponse:
        return await self.service.schedule(request, background)
