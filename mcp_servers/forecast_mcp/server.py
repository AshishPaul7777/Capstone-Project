"""Forecast MCP server (stdio)."""
from __future__ import annotations

import json

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

from tools.prophet_tool import run_prophet
from tools.anomaly_tool import detect_anomaly
from tools.semantic_tool import semantic_health_check

server = Server("forecast-mcp")


@server.list_tools()
async def _list_tools() -> list[Tool]:
    return [
        Tool(
            name="run_prophet",
            description="Run Prophet forecast on time series.",
            inputSchema={
                "type": "object",
                "properties": {
                    "series": {"type": "array"},
                    "periods": {"type": "integer", "default": 14},
                },
                "required": ["series"],
            },
        ),
        Tool(
            name="detect_anomaly",
            description="IsolationForest + Z-score anomaly detection.",
            inputSchema={
                "type": "object",
                "properties": {
                    "values": {"type": "array"},
                    "threshold": {"type": "number", "default": 2.5},
                },
                "required": ["values"],
            },
        ),
        Tool(
            name="semantic_health_check",
            description="Semantic ConversationHealth assessment.",
            inputSchema={
                "type": "object",
                "properties": {"transcript": {"type": "string"}},
                "required": ["transcript"],
            },
        ),
    ]


@server.call_tool()
async def _call_tool(name: str, arguments: dict) -> list[TextContent]:
    if name == "run_prophet":
        result = run_prophet(arguments["series"], arguments.get("periods", 14))
    elif name == "detect_anomaly":
        result = detect_anomaly(arguments["values"], arguments.get("threshold", 2.5))
    elif name == "semantic_health_check":
        result = await semantic_health_check(arguments["transcript"])
    else:
        result = {"error": f"unknown tool {name}"}
    return [TextContent(type="text", text=json.dumps(result, default=str))]


async def main() -> None:
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
