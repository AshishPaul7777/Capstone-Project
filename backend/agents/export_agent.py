"""Export agent: routes to CSV / PDF / Sheets via MCP."""
from __future__ import annotations

from langsmith import traceable

from core.mcp_client import mcp_client


@traceable(name="export_csv")
async def export_csv(rows: list[dict]) -> str:
    res = await mcp_client.call("export", "export_csv", {"rows": rows})
    return res.get("csv", "")


@traceable(name="export_pdf")
async def export_pdf(title: str, content: str) -> dict:
    return await mcp_client.call("export", "export_pdf", {"title": title, "content": content})


@traceable(name="export_sheets")
async def export_sheets(title: str, rows: list[list]) -> dict:
    return await mcp_client.call("export", "push_sheets", {"title": title, "rows": rows})
