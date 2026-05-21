"""Analyst agent: Research → Analyze (ToT) → Report."""
from __future__ import annotations

import asyncio
from typing import TypedDict

from langgraph.graph import StateGraph, END
from langsmith import traceable

from agents.tot_graph import tot_graph
from core.gemini_client import gemini_flash_generate
from core.mcp_client import mcp_client
from rag.retriever import retriever_singleton


class ResearchState(TypedDict, total=False):
    query: str
    session_id: str
    raw_docs: list[dict]
    log_rows: list[dict]
    analysis: str
    final_report: str
    error: str


@traceable(name="analyst_research")
async def research_node(state: ResearchState) -> ResearchState:
    async def _rag():
        try:
            return await retriever_singleton.retrieve(state["query"], k=5)
        except Exception:
            return []

    async def _logs():
        try:
            return await mcp_client.call(
                "analytics", "query_logs", {"days": 7, "limit": 100}
            ) or []
        except Exception:
            return []

    docs, logs = await asyncio.gather(_rag(), _logs())
    if isinstance(logs, dict):
        logs = logs.get("rows", []) if "rows" in logs else []
    return {"raw_docs": docs, "log_rows": logs if isinstance(logs, list) else []}


@traceable(name="analyst_analyze")
async def analyze_node(state: ResearchState) -> ResearchState:
    docs = state.get("raw_docs", [])
    logs = state.get("log_rows", [])
    context = "\n\n".join(
        [f"[Source: {d.get('source', 'unknown')}]\n{d.get('text', '')}" for d in docs[:5]]
    )
    if logs:
        context += "\n\nRecent logs:\n" + "\n".join(str(l)[:200] for l in logs[:10])
    result = await tot_graph.ainvoke({"query": state["query"], "context": context})
    return {"analysis": result.get("final", "")}


@traceable(name="analyst_report")
async def report_node(state: ResearchState) -> ResearchState:
    analysis = state.get("analysis", "")
    report = await gemini_flash_generate(
        f"Question: {state['query']}\n\nAnalysis:\n{analysis}\n\n"
        "Write a stakeholder report: TL;DR (2 lines), Key findings (bullets), Recommendation.",
        system="You write crisp executive analytics reports.",
    )
    return {"final_report": report}


def build_analyst_graph():
    g = StateGraph(ResearchState)
    g.add_node("research", research_node)
    g.add_node("analyze", analyze_node)
    g.add_node("report", report_node)
    g.set_entry_point("research")
    g.add_edge("research", "analyze")
    g.add_edge("analyze", "report")
    g.add_edge("report", END)
    return g.compile()


analyst_graph = build_analyst_graph()
