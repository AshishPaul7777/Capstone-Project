"""A/B testing service."""
from __future__ import annotations

import hashlib

from fastapi import BackgroundTasks

from models.ab import ABRequest, ABResponse, ABWinner
from models.domain import ABResult
from repositories.ab_repository import ABRepository
from services.chat_service import ChatService

MIN_SAMPLES = 10
MIN_DELTA = 0.02


def _variant_for(session_id: str) -> str:
    h = int(hashlib.md5(session_id.encode()).hexdigest(), 16)
    return "A" if h % 2 == 0 else "B"


class ABService:
    def __init__(self) -> None:
        self._repo = ABRepository()
        self._chat = ChatService()

    async def serve(self, req: ABRequest, background: BackgroundTasks) -> ABResponse:
        variant = req.force_variant or _variant_for(req.session_id)
        result = await self._chat.process_message(
            req.query, req.session_id, background=background, variant=variant,
        )
        await self._repo.insert(ABResult(
            query_id=result.query_id or "", variant=variant, faithfulness_score=None,
        ))
        background.add_task(self.declare_winner)
        return ABResponse(variant=variant, response=result.text, query_id=result.query_id or "")

    async def declare_winner(self) -> ABWinner:
        agg = await self._repo.aggregate()
        fb = await self._repo.feedback_by_variant()

        # Map per-variant feedback to a satisfaction score in [0,1]
        # (pos - neg) / total, clamped, then shifted so 1.0 = all positive.
        def _sat(v: str) -> float:
            p, n = fb[v]["pos"], fb[v]["neg"]
            total = p + n
            if total == 0:
                return 0.5  # neutral when nobody has voted
            return max(0.0, min(1.0, (p / total)))

        sat_a, sat_b = _sat("A"), _sat("B")

        # Combined score = 70% automated quality + 30% user satisfaction.
        # Quality already mixes RAGAS + LLM-judge in evaluator.py.
        comb_a = 0.7 * agg["A"]["f"] + 0.3 * sat_a
        comb_b = 0.7 * agg["B"]["f"] + 0.3 * sat_b

        samples = agg["A"]["samples"] + agg["B"]["samples"]
        delta = abs(comb_a - comb_b)
        winner = None
        if samples >= MIN_SAMPLES and delta >= MIN_DELTA:
            winner = "A" if comb_a > comb_b else "B"
            await self._repo.set_winner(winner)
        return ABWinner(winner=winner, samples=samples, delta_faithfulness=delta)
