"""Redis exact-match answer cache (24h TTL)."""
from __future__ import annotations

import hashlib
import json
import logging
from typing import Optional

import redis.asyncio as aioredis

from core.config import settings

log = logging.getLogger("cache")

CACHE_TTL_SECONDS = 60 * 60 * 24
CACHE_PREFIX = "chat:answer:"


def _key(message: str, variant: str | None = None) -> str:
    seed = f"{variant or '_'}::{message.strip().lower()}"
    digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()
    return f"{CACHE_PREFIX}{digest}"


async def get_cached_answer(message: str, variant: str | None = None) -> Optional[dict]:
    try:
        r = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        raw = await r.get(_key(message, variant))
        await r.close()
        if not raw:
            return None
        return json.loads(raw)
    except Exception as exc:
        log.warning("cache get failed: %s", exc)
        return None


async def set_cached_answer(
    message: str, answer: str, sources: list[str], variant: str | None = None,
) -> None:
    try:
        r = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        payload = json.dumps({"answer": answer, "sources": sources})
        await r.setex(_key(message, variant), CACHE_TTL_SECONDS, payload)
        await r.close()
    except Exception as exc:
        log.warning("cache set failed: %s", exc)


async def invalidate(message: str, variant: str | None = None) -> int:
    """Delete cache entry. If variant is None, wipe all variants of this message."""
    try:
        r = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        keys = [_key(message, variant)] if variant else [
            _key(message, v) for v in (None, "A", "B")
        ]
        n = await r.delete(*keys)
        await r.close()
        return int(n)
    except Exception as exc:
        log.warning("cache invalidate failed: %s", exc)
        return 0
