"""MCP stdio client wrapper for backend → mcp_servers communication."""
from __future__ import annotations

import json
import logging
import sys
from contextlib import AsyncExitStack
from typing import Any, Optional

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

log = logging.getLogger("mcp_client")


class MCPClient:
    """Holds long-lived stdio sessions to each MCP server."""

    def __init__(self) -> None:
        self._stack: Optional[AsyncExitStack] = None
        self._sessions: dict[str, ClientSession] = {}

    async def start(self) -> None:
        self._stack = AsyncExitStack()
        await self._stack.__aenter__()
        server_defs = {
            "analytics": ["mcp_servers/analytics_mcp/server.py"],
            "forecast": ["mcp_servers/forecast_mcp/server.py"],
            "export": ["mcp_servers/export_mcp/server.py"],
        }
        for name, args in server_defs.items():
            try:
                params = StdioServerParameters(command=sys.executable, args=args)
                read, write = await self._stack.enter_async_context(stdio_client(params))
                session = await self._stack.enter_async_context(ClientSession(read, write))
                await session.initialize()
                self._sessions[name] = session
                log.info("MCP server '%s' initialised", name)
            except Exception as exc:
                log.warning("MCP server '%s' failed to start: %s", name, exc)

    async def stop(self) -> None:
        if self._stack is not None:
            try:
                await self._stack.__aexit__(None, None, None)
            except Exception:
                pass
            self._stack = None
            self._sessions.clear()

    async def call(self, server: str, tool: str, arguments: dict[str, Any]) -> Any:
        session = self._sessions.get(server)
        if session is None:
            return {"error": f"MCP server '{server}' not available"}
        try:
            result = await session.call_tool(tool, arguments)
        except Exception as exc:
            return {"error": str(exc)}
        if not result.content:
            return {}
        first = result.content[0]
        text = getattr(first, "text", None) or ""
        try:
            return json.loads(text)
        except Exception:
            return {"raw": text}


mcp_client = MCPClient()


async def start_mcp_servers() -> None:
    await mcp_client.start()


async def stop_mcp_servers() -> None:
    await mcp_client.stop()
