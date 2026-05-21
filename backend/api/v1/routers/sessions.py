"""Chat session listing + analytics endpoints."""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException

log = logging.getLogger("sessions_router")

from agents.export_agent import export_pdf
from agents.summary_agent import summarise
from repositories.session_repository import SessionRepository

SUMMARY_THRESHOLD_CHARS = 2000  # only summarise if transcript is long

router = APIRouter(prefix="/sessions", tags=["sessions"])
_repo = SessionRepository()


@router.get("/")
async def list_sessions(user_id: str = "anonymous", limit: int = 50) -> list[dict]:
    return await _repo.list_for_user(user_id, limit)


@router.get("/{session_id}/analytics")
async def session_analytics(session_id: str) -> dict:
    data = await _repo.analytics(session_id)
    if "error" in data:
        raise HTTPException(404, data["error"])
    return data


@router.get("/{session_id}/messages")
async def session_messages(session_id: str) -> list[dict]:
    return await _repo.messages(session_id)


@router.get("/{session_id}/export")
async def export_session(session_id: str) -> dict:
    """Bundle this session into a PDF: transcript + analytics + sources."""
    analytics = await _repo.analytics(session_id)
    if "error" in analytics:
        raise HTTPException(404, analytics["error"])
    messages = await _repo.messages(session_id)

    title = analytics.get("title") or f"Chat session {session_id[:8]}"

    lines: list[str] = []
    lines.append(f"Session ID: {session_id}")
    lines.append(f"Created: {analytics.get('created_at', '')}")
    lines.append(f"Last activity: {analytics.get('last_message_at', '')}")
    lines.append("")
    lines.append("--- ANALYTICS ---")
    lines.append(f"Messages: {analytics.get('message_count', 0)}")
    lines.append(f"Avg response (ms): {analytics.get('avg_response_ms', 0):.0f}")
    lines.append(f"Cache hits: {analytics.get('cached_hits', 0)}")
    lines.append(
        f"Feedback: {analytics.get('feedback_positive', 0)} 👍 / "
        f"{analytics.get('feedback_negative', 0)} 👎"
    )
    lines.append(
        f"RAGAS — faithfulness: {analytics.get('ragas_faithfulness', 0):.3f}, "
        f"relevance: {analytics.get('ragas_answer_relevance', 0):.3f}, "
        f"ctx precision: {analytics.get('ragas_context_precision', 0):.3f}"
    )
    transcript_lines: list[str] = []
    for idx, m in enumerate(messages, 1):
        ts = m.get("timestamp", "")
        if m.get("user_message"):
            transcript_lines.append(f"\n[{idx}] {ts}")
            transcript_lines.append(f"User: {m['user_message']}")
        if m.get("bot_response"):
            transcript_lines.append(f"Assistant: {m['bot_response']}")

    transcript = "\n".join(transcript_lines)

    # Long transcripts get a TL;DR summary via the Writer↔Editor agent.
    if len(transcript) > SUMMARY_THRESHOLD_CHARS:
        try:
            tldr = await summarise(transcript)
            lines.append("")
            lines.append("--- TL;DR (auto-generated) ---")
            lines.append(tldr.strip())
        except Exception as exc:
            log.warning("summarise() failed: %s", exc)

    lines.append("")
    lines.append("--- TRANSCRIPT ---")
    lines.append(transcript)

    content = "\n".join(lines)
    result = await export_pdf(title, content)
    if "error" in result:
        raise HTTPException(500, result["error"])

    url = result.get("url", "")
    return {
        "session_id": session_id,
        "title": title,
        "url": url,
        "minio_path": result.get("minio_path"),
    }


@router.delete("/{session_id}")
async def delete_session(session_id: str) -> dict:
    deleted = await _repo.delete(session_id)
    if not deleted:
        raise HTTPException(404, "Session not found")
    return {"id": session_id, "deleted": True}
