"""RAGAS score repository."""
from __future__ import annotations

from sqlalchemy import text

from db.database import async_session_factory
from models.domain import RagasScore


class RagasRepository:
    async def insert(self, score: RagasScore) -> str:
        async with async_session_factory() as session:
            res = await session.execute(
                text(
                    """
                    INSERT INTO ragas_scores
                    (query_id, faithfulness, answer_relevance, context_precision)
                    VALUES (:q, :f, :a, :c)
                    RETURNING id::text
                    """
                ),
                {
                    "q": score.query_id,
                    "f": score.faithfulness,
                    "a": score.answer_relevance,
                    "c": score.context_precision,
                },
            )
            new_id = res.scalar_one()
            await session.commit()
            return new_id

    async def trend(self, days: int = 7) -> list[dict]:
        async with async_session_factory() as session:
            res = await session.execute(
                text(
                    """
                    SELECT DATE(created_at) AS day,
                           AVG(faithfulness), AVG(answer_relevance), AVG(context_precision)
                    FROM ragas_scores
                    WHERE created_at >= NOW() - (:days || ' days')::interval
                    GROUP BY day
                    ORDER BY day
                    """
                ),
                {"days": str(days)},
            )
            return [
                {
                    "day": str(r[0]),
                    "faithfulness": float(r[1] or 0),
                    "answer_relevance": float(r[2] or 0),
                    "context_precision": float(r[3] or 0),
                }
                for r in res.fetchall()
            ]
