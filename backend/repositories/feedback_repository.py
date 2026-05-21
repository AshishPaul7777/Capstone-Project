"""Feedback repository."""
from __future__ import annotations

from sqlalchemy import text

from db.database import async_session_factory
from models.domain import FeedbackRecord


class FeedbackRepository:
    async def insert(self, fb: FeedbackRecord) -> str:
        async with async_session_factory() as session:
            res = await session.execute(
                text(
                    """
                    INSERT INTO feedback (query_id, session_id, rating, comment)
                    VALUES (:q, :s, :r, :c)
                    RETURNING id::text
                    """
                ),
                {"q": fb.query_id, "s": fb.session_id, "r": fb.rating, "c": fb.comment},
            )
            new_id = res.scalar_one()
            await session.commit()
            return new_id

    async def recent_negative_ratio(self, hours: int = 1) -> dict:
        async with async_session_factory() as session:
            res = await session.execute(
                text(
                    """
                    SELECT
                      SUM(CASE WHEN rating = 1 THEN 1 ELSE 0 END) AS pos,
                      SUM(CASE WHEN rating = -1 THEN 1 ELSE 0 END) AS neg,
                      COUNT(*) AS total
                    FROM feedback
                    WHERE created_at >= NOW() - (:h || ' hours')::interval
                    """
                ),
                {"h": str(hours)},
            )
            row = res.fetchone()
            pos = int(row[0] or 0)
            neg = int(row[1] or 0)
            total = int(row[2] or 0)
            ratio = (neg / total) if total > 0 else 0.0
            return {"positive": pos, "negative": neg, "total": total, "neg_ratio": ratio}

    async def feedback_by_intent(self, days: int = 7) -> list[dict]:
        """Per-intent 👍/👎 counts via join on query_id."""
        async with async_session_factory() as session:
            res = await session.execute(
                text(
                    """
                    SELECT COALESCE(ce.intent, 'unknown') AS intent,
                           SUM(CASE WHEN fb.rating = 1 THEN 1 ELSE 0 END) AS pos,
                           SUM(CASE WHEN fb.rating = -1 THEN 1 ELSE 0 END) AS neg,
                           COUNT(*) AS total
                    FROM feedback fb
                    JOIN chatbot_events ce ON ce.query_id = fb.query_id
                    WHERE fb.created_at >= NOW() - (:d || ' days')::interval
                    GROUP BY ce.intent
                    ORDER BY total DESC
                    """
                ),
                {"d": str(days)},
            )
            return [
                {"intent": r[0], "positive": int(r[1] or 0),
                 "negative": int(r[2] or 0), "total": int(r[3] or 0)}
                for r in res.fetchall()
            ]

    async def sentiment_ratio(self) -> dict:
        async with async_session_factory() as session:
            res = await session.execute(
                text(
                    """
                    SELECT
                        SUM(CASE WHEN rating = 1 THEN 1 ELSE 0 END),
                        SUM(CASE WHEN rating = -1 THEN 1 ELSE 0 END),
                        COUNT(*)
                    FROM feedback
                    """
                )
            )
            row = res.fetchone()
            pos, neg, total = int(row[0] or 0), int(row[1] or 0), int(row[2] or 0)
            return {"positive": pos, "negative": neg, "total": total}
