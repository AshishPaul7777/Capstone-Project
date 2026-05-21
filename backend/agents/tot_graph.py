"""Tree-of-Thought sub-graph: 2 parallel branches → scorer → merge."""
from __future__ import annotations

import asyncio
import re
from typing import TypedDict

from langgraph.graph import StateGraph, END
from langsmith import traceable

from core.gemini_client import gemini_flash_generate

MAX_BRANCHES = 2


class ToTState(TypedDict, total=False):
    query: str
    context: str
    branches: list[str]
    scores: list[float]
    final: str


@traceable(name="tot_branch_a")
async def _branch_a(query: str, context: str) -> str:
    return await gemini_flash_generate(
        f"Question: {query}\nContext:\n{context}\n\nAngle: data-driven, focus on numbers.",
        system="You are a senior analytics expert. Be concise.",
    )


@traceable(name="tot_branch_b")
async def _branch_b(query: str, context: str) -> str:
    return await gemini_flash_generate(
        f"Question: {query}\nContext:\n{context}\n\nAngle: customer experience lens.",
        system="You are a senior CX strategist. Be concise.",
    )


@traceable(name="tot_branches")
async def branches_node(state: ToTState) -> ToTState:
    q, c = state["query"], state.get("context", "")
    results = await asyncio.gather(_branch_a(q, c), _branch_b(q, c))
    return {"branches": list(results)}


@traceable(name="tot_scorer")
async def scorer_node(state: ToTState) -> ToTState:
    branches = state.get("branches", [])
    scores: list[float] = []
    for b in branches:
        verdict = await gemini_flash_generate(
            f"Rate this analysis 1-10 for accuracy and insight. Reply with only the number.\n\n{b}",
        )
        m = re.search(r"\d+(?:\.\d+)?", verdict)
        scores.append(float(m.group(0)) if m else 5.0)
    return {"scores": scores}


@traceable(name="tot_merge")
async def merge_node(state: ToTState) -> ToTState:
    branches = state.get("branches", [])
    scores = state.get("scores", [])
    if not branches:
        return {"final": ""}
    best_idx = max(range(len(branches)), key=lambda i: scores[i] if i < len(scores) else 0)
    best = branches[best_idx]
    synthesis = await gemini_flash_generate(
        f"Refine into a polished stakeholder analysis (max 200 words):\n\n{best}",
        system="You are an executive-grade business analyst.",
    )
    return {"final": synthesis}


def build_tot_graph():
    g = StateGraph(ToTState)
    g.add_node("branches", branches_node)
    g.add_node("scorer", scorer_node)
    g.add_node("merge", merge_node)
    g.set_entry_point("branches")
    g.add_edge("branches", "scorer")
    g.add_edge("scorer", "merge")
    g.add_edge("merge", END)
    return g.compile()


tot_graph = build_tot_graph()
