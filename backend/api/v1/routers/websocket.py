"""WebSocket live router."""
from __future__ import annotations

import json
import logging

import redis.asyncio as aioredis
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from core.config import settings
from streaming.ws_manager import ws_manager

log = logging.getLogger("ws.router")
router = APIRouter(tags=["ws"])


@router.websocket("/ws/live")
async def live(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        r = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        snapshot = await r.get("metrics:live")
        await r.close()
        if snapshot:
            try:
                await websocket.send_json({"type": "snapshot", "data": json.loads(snapshot)})
            except Exception:
                pass
    except Exception as exc:
        log.warning("snapshot hydrate failed: %s", exc)

    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await ws_manager.disconnect(websocket)
