"""Analytics MCP server (stdio)."""
from __future__ import annotations

import json

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

from tools.rag_tool import rag_search
from tools.log_query_tool import query_logs
from tools.metrics_tool import get_metrics

server = Server("analytics-mcp")


@server.list_tools()
async def _list_tools() -> list[Tool]:
    return [
        Tool(
            name="rag_search",
            description="Retrieve top-k chunks from analytics RAG corpus.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "k": {"type": "integer", "default": 5},
                },
                "required": ["query"],
            },
        ),
        Tool(
            name="query_logs",
            description="Query chatbot_events table by intent + lookback days.",
            inputSchema={
                "type": "object",
                "properties": {
                    "intent": {"type": "string"},
                    "days": {"type": "integer", "default": 7},
                    "limit": {"type": "integer", "default": 200},
                },
            },
        ),
        Tool(
            name="get_metrics",
            description="Get latest live metrics snapshot from Redis.",
            inputSchema={"type": "object", "properties": {}},
        ),
    ]


@server.call_tool()
async def _call_tool(name: str, arguments: dict) -> list[TextContent]:
    if name == "rag_search":
        result = await rag_search(arguments["query"], arguments.get("k", 5))
    elif name == "query_logs":
        result = await query_logs(
            arguments.get("intent"),
            arguments.get("days", 7),
            arguments.get("limit", 200),
        )
    elif name == "get_metrics":
        result = await get_metrics()
    else:
        result = {"error": f"unknown tool {name}"}
    return [TextContent(type="text", text=json.dumps(result, default=str))]


async def main() -> None:
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
