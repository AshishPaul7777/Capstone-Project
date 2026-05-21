"""Evaluation service — schedules RAGAS as a BackgroundTask."""
from __future__ import annotations

from fastapi import BackgroundTasks

from models.eval import EvalRequest, EvalResponse
from rag.evaluator import evaluate_and_persist


class EvalService:
    async def schedule(self, req: EvalRequest, background: BackgroundTasks) -> EvalResponse:
        background.add_task(
            evaluate_and_persist, req.query_id, req.query, req.answer, req.contexts,
        )
        return EvalResponse(query_id=req.query_id, status="queued")
