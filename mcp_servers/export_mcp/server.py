"""Export MCP server (stdio)."""
from __future__ import annotations

import json

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

from tools.csv_tool import export_csv
from tools.pdf_tool import export_pdf
from tools.sheets_tool import push_sheets

server = Server("export-mcp")


@server.list_tools()
async def _list_tools() -> list[Tool]:
    return [
        Tool(
            name="export_csv",
            description="Export rows as CSV string.",
            inputSchema={
                "type": "object",
                "properties": {"rows": {"type": "array"}},
                "required": ["rows"],
            },
        ),
        Tool(
            name="export_pdf",
            description="Render HTML report and upload to MinIO. Returns presigned URL.",
            inputSchema={
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["title", "content"],
            },
        ),
        Tool(
            name="push_sheets",
            description="Push rows to a new Google Sheet.",
            inputSchema={
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "rows": {"type": "array"},
                },
                "required": ["title", "rows"],
            },
        ),
    ]


@server.call_tool()
async def _call_tool(name: str, arguments: dict) -> list[TextContent]:
    if name == "export_csv":
        result = {"csv": export_csv(arguments["rows"])}
    elif name == "export_pdf":
        result = export_pdf(arguments["title"], arguments["content"])
    elif name == "push_sheets":
        result = push_sheets(arguments["title"], arguments["rows"])
    else:
        result = {"error": f"unknown tool {name}"}
    return [TextContent(type="text", text=json.dumps(result, default=str))]


async def main() -> None:
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
