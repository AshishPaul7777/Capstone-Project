"""Feedback service."""
from __future__ import annotations

import json
import logging

import redis.asyncio as aioredis

from core import semantic_cache
from core.cache import invalidate as redis_invalidate
from core.config import settings
from models.domain import FeedbackRecord
from models.feedback import FeedbackRequest, FeedbackResponse
from repositories.event_repository import EventRepository
from repositories.feedback_repository import FeedbackRepository

log = logging.getLogger("feedback_service")


class FeedbackService:
    def __init__(self) -> None:
        self._repo = FeedbackRepository()
        self._events = EventRepository()

    async def record(self, req: FeedbackRequest) -> FeedbackResponse:
        rid = await self._repo.insert(FeedbackRecord(**req.model_dump()))

        if req.rating == -1:
            await self._invalidate_caches(req.query_id)

        try:
            r = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
            await r.publish("feedback_updates", json.dumps(req.model_dump()))
            await r.close()
        except Exception as exc:
            log.warning("redis publish failed: %s", exc)

        return FeedbackResponse(id=rid, status="recorded")

    async def _invalidate_caches(self, query_id: str) -> None:
        """On 👎, evict the cached answer so the next user gets a fresh attempt."""
        try:
            evt = await self._events.get_by_query_id(query_id)
        except Exception as exc:
            log.warning("event lookup for invalidation failed: %s", exc)
            return
        if not evt or not evt.user_message:
            return
        red = await redis_invalidate(evt.user_message)
        sem = await semantic_cache.invalidate(evt.user_message)
        log.info(
            "👎 cache eviction for query_id=%s: redis=%d sem=%d msg=%r",
            query_id, red, sem, evt.user_message[:60],
        )
