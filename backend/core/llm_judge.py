"""LLM-as-judge: score an answer's quality with an independent Gemini call.

Used alongside RAGAS so A/B winner detection has a second, more robust
signal that doesn't depend on RAGAS's claim-extraction quirks.
"""
from __future__ import annotations

import logging
import re

from core.gemini_client import gemini_flash_generate

log = logging.getLogger("llm_judge")

JUDGE_PROMPT = (
    "You are an impartial evaluator scoring an AI assistant's answer.\n\n"
    "Question:\n{question}\n\n"
    "Retrieved context (may be empty):\n{context}\n\n"
    "Answer to evaluate:\n{answer}\n\n"
    "Score the answer on these criteria, each 0-10:\n"
    "1. Relevance — does it directly address the question?\n"
    "2. Faithfulness — are claims grounded in the context (or, when no context, "
    "is it factually sensible)?\n"
    "3. Clarity — is it well-structured and easy to read?\n"
    "4. Actionability — does it give the reader something useful to do?\n\n"
    "Reply with EXACTLY this format, no other text:\n"
    "SCORES: relevance=<n>, faithfulness=<n>, clarity=<n>, actionability=<n>\n"
    "OVERALL: <single number 0-10>"
)

_OVERALL_RE = re.compile(r"overall\s*:?\s*(\d+(?:\.\d+)?)", re.IGNORECASE)


async def judge_answer(question: str, answer: str, context: str = "") -> float:
    """Return a 0..1 quality score from an independent LLM evaluation."""
    try:
        prompt = JUDGE_PROMPT.format(
            question=question[:2000],
            context=(context or "(no retrieved context)")[:4000],
            answer=answer[:4000],
        )
        verdict = await gemini_flash_generate(prompt)
    except Exception as exc:
        log.warning("judge call failed: %s", exc)
        return 0.0

    m = _OVERALL_RE.search(verdict or "")
    if not m:
        log.info("judge produced no OVERALL score; verdict=%s", (verdict or "")[:200])
        return 0.0
    raw = float(m.group(1))
    return max(0.0, min(1.0, raw / 10.0))
