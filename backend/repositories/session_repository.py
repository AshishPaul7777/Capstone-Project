"""Chat session repository."""
from __future__ import annotations

from sqlalchemy import text

from db.database import async_session_factory


def _derive_title(message: str, max_len: int = 60) -> str:
    snippet = (message or "New chat").strip().replace("\n", " ")
    return snippet if len(snippet) <= max_len else snippet[: max_len - 1] + "…"


class SessionRepository:
    async def upsert(self, session_id: str, first_message: str, user_id: str = "anonymous") -> None:
        """Create-if-missing + bump last_message_at and message_count."""
        title = _derive_title(first_message)
        async with async_session_factory() as session:
            await session.execute(
                text(
                    """
                    INSERT INTO chat_sessions (id, title, user_id, last_message_at, message_count)
                    VALUES (:id, :title, :user_id, NOW(), 1)
                    ON CONFLICT (id) DO UPDATE
                    SET last_message_at = NOW(),
                        message_count = chat_sessions.message_count + 1
                    """
                ),
                {"id": session_id, "title": title, "user_id": user_id},
            )
            await session.commit()

    async def list_for_user(self, user_id: str = "anonymous", limit: int = 50) -> list[dict]:
        async with async_session_factory() as session:
            res = await session.execute(
                text(
                    """
                    SELECT id, title, created_at, last_message_at, message_count
                    FROM chat_sessions
                    WHERE user_id = :user_id
                    ORDER BY last_message_at DESC
                    LIMIT :lim
                    """
                ),
                {"user_id": user_id, "lim": limit},
            )
            return [
                {
                    "id": r[0],
                    "title": r[1],
                    "created_at": r[2].isoformat() if r[2] else None,
                    "last_message_at": r[3].isoformat() if r[3] else None,
                    "message_count": int(r[4] or 0),
                }
                for r in res.fetchall()
            ]

    async def analytics(self, session_id: str) -> dict:
        async with async_session_factory() as session:
            sess_row = await session.execute(
                text(
                    """
                    SELECT id, title, created_at, last_message_at, message_count
                    FROM chat_sessions WHERE id = :id
                    """
                ),
                {"id": session_id},
            )
            row = sess_row.fetchone()
            if not row:
                return {"error": "session not found"}

            metrics = await session.execute(
                text(
                    """
                    SELECT COUNT(*),
                           COALESCE(AVG(response_time_ms), 0),
                           COALESCE(AVG(CASE WHEN resolved THEN 1.0 ELSE 0.0 END), 0),
                           SUM(CASE WHEN intent IN ('qa-cached', 'qa-semantic-cached') THEN 1 ELSE 0 END)
                    FROM chatbot_events WHERE session_id = :id
                    """
                ),
                {"id": session_id},
            )
            m = metrics.fetchone()

            fb = await session.execute(
                text(
                    """
                    SELECT
                      SUM(CASE WHEN rating = 1 THEN 1 ELSE 0 END),
                      SUM(CASE WHEN rating = -1 THEN 1 ELSE 0 END)
                    FROM feedback WHERE session_id = :id
                    """
                ),
                {"id": session_id},
            )
            f = fb.fetchone()

            ragas = await session.execute(
                text(
                    """
                    SELECT
                        AVG(NULLIF(faithfulness, 'NaN'::float)),
                        AVG(NULLIF(answer_relevance, 'NaN'::float)),
                        AVG(NULLIF(context_precision, 'NaN'::float))
                    FROM ragas_scores rs
                    WHERE rs.query_id IN (
                        SELECT query_id FROM chatbot_events
                        WHERE session_id = :id AND query_id IS NOT NULL
                    )
                    """
                ),
                {"id": session_id},
            )
            r = ragas.fetchone()

            return {
                "id": row[0],
                "title": row[1],
                "created_at": row[2].isoformat() if row[2] else None,
                "last_message_at": row[3].isoformat() if row[3] else None,
                "message_count": int(row[4] or 0),
                "event_count": int(m[0] or 0),
                "avg_response_ms": float(m[1] or 0.0),
                "resolution_rate": float(m[2] or 0.0),
                "cached_hits": int(m[3] or 0),
                "feedback_positive": int(f[0] or 0),
                "feedback_negative": int(f[1] or 0),
                "ragas_faithfulness": float(r[0] or 0.0),
                "ragas_answer_relevance": float(r[1] or 0.0),
                "ragas_context_precision": float(r[2] or 0.0),
            }

    async def delete(self, session_id: str) -> bool:
        """Hard-delete a session + its events, feedback, RAGAS scores, ab results."""
        async with async_session_factory() as session:
            res = await session.execute(
                text("DELETE FROM ragas_scores WHERE query_id IN (SELECT id::text FROM chatbot_events WHERE session_id = :id)"),
                {"id": session_id},
            )
            await session.execute(
                text("DELETE FROM ab_results WHERE query_id IN (SELECT id::text FROM chatbot_events WHERE session_id = :id)"),
                {"id": session_id},
            )
            await session.execute(
                text("DELETE FROM feedback WHERE session_id = :id"),
                {"id": session_id},
            )
            await session.execute(
                text("DELETE FROM chatbot_events WHERE session_id = :id"),
                {"id": session_id},
            )
            del_sess = await session.execute(
                text("DELETE FROM chat_sessions WHERE id = :id"),
                {"id": session_id},
            )
            await session.commit()
            return del_sess.rowcount > 0

    async def messages(self, session_id: str) -> list[dict]:
        async with async_session_factory() as session:
            res = await session.execute(
                text(
                    """
                    SELECT timestamp, user_message, bot_response
                    FROM chatbot_events
                    WHERE session_id = :id
                      AND user_message IS NOT NULL
                    ORDER BY timestamp ASC
                    """
                ),
                {"id": session_id},
            )
            return [
                {
                    "timestamp": r[0].isoformat() if r[0] else None,
                    "user_message": r[1],
                    "bot_response": r[2],
                }
                for r in res.fetchall()
            ]
