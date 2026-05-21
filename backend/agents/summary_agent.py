"""Summary agent: Writer ↔ Editor self-review loop (max 2 iterations)."""
from __future__ import annotations

import re
from typing import TypedDict

from langgraph.graph import StateGraph, END
from langsmith import traceable

from core.gemini_client import gemini_flash_generate

MAX_ITERATIONS = 2


class SummaryState(TypedDict, total=False):
    raw: str
    draft: str
    score: float
    iteration: int


@traceable(name="summary_writer")
async def writer_node(state: SummaryState) -> SummaryState:
    raw = state.get("raw", "")
    prior = state.get("draft", "")
    prompt = (
        f"Improve this draft to be tighter and clearer.\nPrevious draft: {prior}\n\nSource:\n{raw}"
        if prior else f"Summarise concisely:\n{raw}"
    )
    draft = await gemini_flash_generate(prompt, system="Crisp, factual summariser.")
    return {"draft": draft, "iteration": state.get("iteration", 0) + 1}


@traceable(name="summary_editor")
async def editor_node(state: SummaryState) -> SummaryState:
    verdict = await gemini_flash_generate(
        f"Rate this summary 1-10 for clarity and faithfulness. Reply with only the number.\n\n{state.get('draft', '')}",
    )
    m = re.search(r"\d+(?:\.\d+)?", verdict)
    return {"score": float(m.group(0)) if m else 5.0}


def _route(state: SummaryState) -> str:
    if state.get("score", 0) >= 8 or state.get("iteration", 0) >= MAX_ITERATIONS:
        return "end"
    return "writer"


def build_summary_graph():
    g = StateGraph(SummaryState)
    g.add_node("writer", writer_node)
    g.add_node("editor", editor_node)
    g.set_entry_point("writer")
    g.add_edge("writer", "editor")
    g.add_conditional_edges("editor", _route, {"writer": "writer", "end": END})
    return g.compile()


summary_graph = build_summary_graph()


async def summarise(text: str) -> str:
    result = await summary_graph.ainvoke({"raw": text, "iteration": 0})
    return result.get("draft", "")
