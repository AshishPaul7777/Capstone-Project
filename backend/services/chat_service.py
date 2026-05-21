"""Chat service: orchestrates retrieval + Gemini + RAG evaluation."""
from __future__ import annotations

import logging
import time
import uuid

from fastapi import BackgroundTasks
from google.api_core.exceptions import (
    ResourceExhausted, InternalServerError, ServiceUnavailable, DeadlineExceeded,
)
from langsmith import traceable

from core.cache import get_cached_answer, set_cached_answer
from core import semantic_cache
from core.gemini_client import (
    CANNED_REPLY, gemini_flash_generate, is_trivial,
)
from models.domain import ChatResult, ChatbotEvent
from rag.evaluator import evaluate_and_persist
from rag.retriever import retriever_singleton
from repositories.event_repository import EventRepository
from repositories.session_repository import SessionRepository
from streaming.producer import publish

log = logging.getLogger("chat_service")

HISTORY_TURNS = 5

import re
_ANSWER_RE = re.compile(r"<ANSWER>(.*?)</ANSWER>", re.DOTALL | re.IGNORECASE)


def _strip_to_answer(raw: str) -> str:
    """Pull the user-facing answer out of a possibly chatty LLM response.

    Strategy:
    1. If a closed <ANSWER>...</ANSWER> block exists and has content, use it.
    2. If unclosed <ANSWER> tag exists with meaningful content after, use that.
    3. Otherwise: drop lines that look like planning bullets and join the rest.
    """
    m = _ANSWER_RE.search(raw)
    if m and m.group(1).strip():
        return m.group(1).strip()

    lower = raw.lower()
    if "<answer>" in lower:
        idx = lower.index("<answer>") + len("<answer>")
        tail = raw[idx:].strip()
        if tail.lower().endswith("</answer>"):
            tail = tail[: -len("</answer>")].strip()
        if len(tail) > 30:  # only trust tail if it has real content
            return tail

    # Strip tag markers if present
    cleaned = raw
    for tag in ("<ANSWER>", "</ANSWER>", "<answer>", "</answer>"):
        cleaned = cleaned.replace(tag, "")
    cleaned = cleaned.strip()

    # Only strip planning if the response clearly contains it.
    # Markers that mean the model is showing its reasoning prelude:
    planning_markers = (
        "user question:", "user's question:",
        "context provided:", "context:",
        "task:", "constraint:", "constraints:",
        "snippet 1:", "snippet 2:",
        "analysis of context:", "analysis:",
        "role:", "persona:", "scope:",
        "draft 1", "draft 2", "refining for",
        "instructions:", "requirement:",
    )
    lower_head = cleaned[:300].lower()
    has_planning = any(m in lower_head for m in planning_markers)

    if not has_planning:
        return cleaned  # already a clean answer, leave bullets alone

    # Find where the planning ends — look for the LAST top-level prose line
    # (column-0 line that isn't itself a planning marker).
    lines = cleaned.splitlines()
    last_prose = -1
    for i, line in enumerate(lines):
        s = line.rstrip()
        if not s or s.startswith((" ", "\t")):
            continue
        low = s.lower()
        if any(low.startswith(m) for m in planning_markers):
            continue
        if s.lstrip().startswith(("*", "-", "#")):
            continue
        last_prose = i

    if last_prose >= 0:
        tail = "\n".join(lines[last_prose:]).strip()
        if len(tail) >= 40:
            return tail

    return cleaned or raw.strip()


def _format_history(turns) -> str:
    if not turns:
        return ""
    lines = ["Prior conversation:"]
    for t in turns:
        if t.user_message:
            lines.append(f"User: {t.user_message}")
        if t.bot_response:
            lines.append(f"Assistant: {t.bot_response}")
    return "\n".join(lines)


class ChatService:
    def __init__(self) -> None:
        self._events = EventRepository()
        self._sessions = SessionRepository()

    @traceable(name="chat_service.process_message")
    async def process_message(
        self,
        message: str,
        session_id: str,
        background: BackgroundTasks | None = None,
        variant: str | None = None,
    ) -> ChatResult:
        query_id = str(uuid.uuid4())
        start = time.monotonic()

        def _elapsed_ms() -> int:
            return int((time.monotonic() - start) * 1000)

        try:
            await self._sessions.upsert(session_id, message)
        except Exception as exc:
            log.warning("session upsert failed: %s", exc)

        if is_trivial(message):
            await self._events.insert(ChatbotEvent(
                session_id=session_id, query_id=query_id, intent="greeting",
                resolved=True, response_time_ms=_elapsed_ms(),
                user_message=message, bot_response=CANNED_REPLY,
            ))
            return ChatResult(text=CANNED_REPLY, sources=[], query_id=query_id, variant=variant)

        cached = await get_cached_answer(message, variant)
        if cached:
            log.info("exact cache hit for query: %s", message[:60])
            answer = cached["answer"]
            sources = cached.get("sources", [])
            await self._events.insert(ChatbotEvent(
                session_id=session_id, query_id=query_id, intent="qa-cached",
                resolved=True, response_time_ms=_elapsed_ms(),
                user_message=message, bot_response=answer,
            ))
            # Still schedule RAGAS so repeat A/B runs accrue measurable samples
            if background is not None:
                background.add_task(
                    evaluate_and_persist, query_id, message, answer, sources or [],
                )
            return ChatResult(text=answer, sources=sources, query_id=query_id, variant=variant)

        semantic_hit = await semantic_cache.lookup(message, variant)
        if semantic_hit:
            answer = semantic_hit["answer"]
            sources = semantic_hit.get("sources", [])
            await self._events.insert(ChatbotEvent(
                session_id=session_id, query_id=query_id, intent="qa-semantic-cached",
                resolved=True, response_time_ms=_elapsed_ms(),
                user_message=message, bot_response=answer,
            ))
            await set_cached_answer(message, answer, sources, variant)
            if background is not None:
                background.add_task(
                    evaluate_and_persist, query_id, message, answer, sources or [],
                )
            return ChatResult(text=answer, sources=sources, query_id=query_id, variant=variant)

        try:
            chunks = await retriever_singleton.retrieve(message, k=5)
        except Exception as exc:
            log.warning("retrieval failed: %s", exc)
            chunks = []

        context = "\n\n".join(
            f"[{c.get('source', 'unknown')}]\n{c.get('text', '')}" for c in chunks
        )
        sources = list({c.get("source", "unknown") for c in chunks})

        try:
            history = await self._events.history(session_id, limit=HISTORY_TURNS)
        except Exception as exc:
            log.warning("history fetch failed: %s", exc)
            history = []
        history_block = _format_history(history)

        guard = (
            "INSTRUCTIONS (follow strictly):\n"
            "- You are an AI Business Analytics Assistant. You answer questions about\n"
            "  ANY business analytics topic, including:\n"
            "    • Sales, revenue, retail, marketing, customer analytics (CLV, churn,\n"
            "      conversion, market analysis, pricing, product mix).\n"
            "    • Operations & KPIs (process metrics, SLAs, response times, throughput,\n"
            "      resource utilisation, performance indicators).\n"
            "    • Chatbot / conversation analytics (intents, resolution rate, drop-off,\n"
            "      RAG quality, session metrics, feedback ratios, anomalies in chat data).\n"
            "    • Financial analytics (margins, COGS, break-even, forecasting).\n"
            "    • Content from documents the user has uploaded to the RAG corpus.\n"
            "- REFUSE only if the question is clearly OUTSIDE business analytics, e.g.:\n"
            "  coding help, jokes, personal advice, current events, abstract ML/AI theory.\n"
            "- When refusing, reply with EXACTLY this and nothing else:\n"
            "  \"I'm a Business Analytics Assistant — I can help with sales, marketing,\n"
            "  operations, KPIs, financial analytics, customer behaviour, and the\n"
            "  documents you've uploaded. Please rephrase your question in that scope.\"\n"
            "- Reply directly to the user. No 'User question:', no 'Context:',\n"
            "  no 'Task:', no 'Constraint:', no 'Snippet 1', no 'Draft', no\n"
            "  'Refining', no 'Analysis of context'. Just the answer.\n"
            "- Use short paragraphs or a brief bullet list when appropriate.\n"
            "- Cite source files inline like [filename.pdf] when using their content.\n\n"
        )
        # COMMON OUTPUT REQUIREMENT — both variants MUST end with a "Final
        # answer:" section so the evaluator scores both fairly. Variants
        # differ only in reasoning style, not in the scoreable tail.
        common_tail = (
            "\n\nALWAYS end your response with:\n"
            "Final answer: <one concise paragraph that directly answers the "
            "question, with inline citations like [filename.pdf] for any "
            "claim drawn from a source>."
        )
        prompt_a = guard + (
            f"{history_block}\n\n" if history_block else ""
        ) + (
            f"User question: {message}\n\nContext:\n{context}\n\n"
            "Answer concisely. Skip unnecessary reasoning."
            + common_tail
        )
        prompt_b = guard + (
            f"{history_block}\n\n" if history_block else ""
        ) + (
            f"You are a senior business analytics expert.\n\n"
            f"Step 1 — Reasoning (≤3 short sentences): identify what the question "
            f"is really asking and what dimensions matter (e.g., financial, "
            f"operational, customer, time-window).\n"
            f"Step 2 — Evidence: list the 2–4 most relevant facts from the context "
            f"that bear on the answer. Cite each like [filename.pdf].\n"
            f"Step 3 — Synthesise: produce the required Final answer below, "
            f"using only the evidence you just listed.\n\n"
            f"Question: {message}\nContext:\n{context}"
            + common_tail
        )
        prompt = prompt_b if variant == "B" else prompt_a

        try:
            raw = await gemini_flash_generate(
                prompt,
                system=(
                    "You are an AI Business Analytics Assistant. Be precise. "
                    "Output ONLY the final answer. Do not show drafts, thinking, "
                    "persona analysis, refinement steps, or meta-commentary."
                ),
            )
            answer = _strip_to_answer(raw)
        except ResourceExhausted:
            return ChatResult(
                text="AI is busy (rate limit). Please try again in a few seconds.",
                sources=sources, query_id=query_id, variant=variant,
            )
        except (InternalServerError, ServiceUnavailable, DeadlineExceeded) as exc:
            log.warning("upstream transient error: %s", exc)
            return ChatResult(
                text="Upstream AI service had a hiccup. Please try again.",
                sources=sources, query_id=query_id, variant=variant,
            )
        except Exception as exc:
            log.exception("gemini call failed: %s", exc)
            return ChatResult(
                text="Sorry, I hit an error generating a response.",
                sources=sources, query_id=query_id, variant=variant,
            )

        await self._events.insert(ChatbotEvent(
            session_id=session_id, query_id=query_id, intent="qa",
            resolved=True, response_time_ms=_elapsed_ms(),
            user_message=message, bot_response=answer,
        ))

        await set_cached_answer(message, answer, sources, variant)
        await semantic_cache.store(message, answer, sources, variant)

        try:
            await publish({
                "type": "chat",
                "session_id": session_id,
                "query_id": query_id,
                "message": message,
                "response_time_ms": _elapsed_ms(),
                "variant": variant,
                "answer_preview": answer[:200],
            })
        except Exception:
            pass

        if background is not None:
            background.add_task(
                evaluate_and_persist,
                query_id, message, answer,
                [c.get("text", "") for c in chunks],
            )

        return ChatResult(text=answer, sources=sources, query_id=query_id, variant=variant)
