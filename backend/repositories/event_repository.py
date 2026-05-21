"""Chatbot event repository."""
from __future__ import annotations

from datetime import datetime, timedelta
from sqlalchemy import text

from db.database import async_session_factory
from models.domain import ChatbotEvent


class EventRepository:
    """Reads and writes chatbot_events."""

    async def insert(self, event: ChatbotEvent) -> str:
        async with async_session_factory() as session:
            row = await session.execute(
                text(
                    """
                    INSERT INTO chatbot_events
                    (session_id, query_id, intent, resolved, response_time_ms, user_message, bot_response)
                    VALUES (:session_id, :query_id, :intent, :resolved, :response_time_ms, :user_message, :bot_response)
                    RETURNING id::text
                    """
                ),
                {
                    "session_id": event.session_id,
                    "query_id": event.query_id,
                    "intent": event.intent,
                    "resolved": event.resolved,
                    "response_time_ms": event.response_time_ms,
                    "user_message": event.user_message,
                    "bot_response": event.bot_response,
                },
            )
            new_id = row.scalar_one()
            await session.commit()
            return new_id

    async def recent(self, days: int = 7) -> list[ChatbotEvent]:
        since = datetime.utcnow() - timedelta(days=days)
        async with async_session_factory() as session:
            res = await session.execute(
                text(
                    """
                    SELECT id::text, session_id, timestamp, intent, resolved,
                           response_time_ms, user_message, bot_response
                    FROM chatbot_events
                    WHERE timestamp >= :since
                    ORDER BY timestamp DESC
                    LIMIT 5000
                    """
                ),
                {"since": since},
            )
            return [
                ChatbotEvent(
                    id=r[0], session_id=r[1], timestamp=r[2], intent=r[3],
                    resolved=r[4], response_time_ms=r[5],
                    user_message=r[6], bot_response=r[7],
                )
                for r in res.fetchall()
            ]

    async def get_by_query_id(self, query_id: str) -> ChatbotEvent | None:
        async with async_session_factory() as session:
            res = await session.execute(
                text(
                    """
                    SELECT id::text, session_id, timestamp, intent, resolved,
                           response_time_ms, user_message, bot_response, query_id
                    FROM chatbot_events
                    WHERE query_id = :qid
                    ORDER BY timestamp DESC LIMIT 1
                    """
                ),
                {"qid": query_id},
            )
            row = res.fetchone()
            if not row:
                return None
            return ChatbotEvent(
                id=row[0], session_id=row[1], timestamp=row[2], intent=row[3],
                resolved=row[4], response_time_ms=row[5],
                user_message=row[6], bot_response=row[7], query_id=row[8],
            )

    async def history(self, session_id: str, limit: int = 5) -> list[ChatbotEvent]:
        """Last `limit` turns for a session, oldest first."""
        async with async_session_factory() as session:
            res = await session.execute(
                text(
                    """
                    SELECT id::text, session_id, timestamp, intent, resolved,
                           response_time_ms, user_message, bot_response
                    FROM chatbot_events
                    WHERE session_id = :sid
                      AND user_message IS NOT NULL
                      AND bot_response IS NOT NULL
                    ORDER BY timestamp DESC
                    LIMIT :lim
                    """
                ),
                {"sid": session_id, "lim": limit},
            )
            rows = [
                ChatbotEvent(
                    id=r[0], session_id=r[1], timestamp=r[2], intent=r[3],
                    resolved=r[4], response_time_ms=r[5],
                    user_message=r[6], bot_response=r[7],
                )
                for r in res.fetchall()
            ]
            return list(reversed(rows))

    async def metrics(self) -> dict:
        async with async_session_factory() as session:
            res = await session.execute(
                text(
                    """
                    SELECT
                        COUNT(DISTINCT session_id),
                        COALESCE(AVG(response_time_ms), 0),
                        COALESCE(AVG(CASE WHEN resolved THEN 1.0 ELSE 0.0 END), 0)
                    FROM chatbot_events
                    WHERE timestamp >= NOW() - INTERVAL '7 days'
                    """
                )
            )
            row = res.fetchone()
            return {
                "sessions": int(row[0] or 0),
                "avg_response_ms": float(row[1] or 0.0),
                "resolution_rate": float(row[2] or 0.0),
            }
