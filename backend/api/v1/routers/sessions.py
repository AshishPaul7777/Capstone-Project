"""Chat session listing + analytics endpoints."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from repositories.session_repository import SessionRepository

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


@router.delete("/{session_id}")
async def delete_session(session_id: str) -> dict:
    deleted = await _repo.delete(session_id)
    if not deleted:
        raise HTTPException(404, "Session not found")
    return {"id": session_id, "deleted": True}
