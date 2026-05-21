"""Redis live-metrics reader."""
from __future__ import annotations

import json
import os

import redis.asyncio as aioredis

REDIS_URL = os.environ.get("REDIS_URL", "redis://redis:6379")


async def get_metrics() -> dict:
    r = aioredis.from_url(REDIS_URL, decode_responses=True)
    try:
        raw = await r.get("metrics:live")
        if not raw:
            return {"status": "no-data"}
        try:
            return json.loads(raw)
        except Exception:
            return {"raw": raw}
    finally:
        await r.close()
