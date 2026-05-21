"""WebSocket connection manager."""
from __future__ import annotations

import asyncio
import logging

from fastapi import WebSocket

log = logging.getLogger("ws")


class WebSocketManager:
    def __init__(self) -> None:
        self._connections: list[WebSocket] = []
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections.append(websocket)

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            if websocket in self._connections:
                self._connections.remove(websocket)

    async def broadcast_json(self, payload: dict) -> None:
        async with self._lock:
            stale: list[WebSocket] = []
            for ws in self._connections:
                try:
                    await ws.send_json(payload)
                except Exception as exc:
                    log.debug("ws send failed: %s", exc)
                    stale.append(ws)
            for ws in stale:
                self._connections.remove(ws)


ws_manager = WebSocketManager()
