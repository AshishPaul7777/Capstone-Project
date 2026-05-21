"""A/B testing result repository."""
from __future__ import annotations

from sqlalchemy import text

from db.database import async_session_factory
from models.domain import ABResult


class ABRepository:
    async def insert(self, ab: ABResult) -> str:
        async with async_session_factory() as session:
            res = await session.execute(
                text(
                    """
                    INSERT INTO ab_results
                    (query_id, variant, faithfulness_score, user_rating, winner)
                    VALUES (:q, :v, :f, :u, :w)
                    RETURNING id::text
                    """
                ),
                {"q": ab.query_id, "v": ab.variant, "f": ab.faithfulness_score,
                 "u": ab.user_rating, "w": ab.winner},
            )
            new_id = res.scalar_one()
            await session.commit()
            return new_id

    async def aggregate(self) -> dict:
        async with async_session_factory() as session:
            res = await session.execute(
                text(
                    """
                    SELECT variant,
                           COUNT(*) AS samples,
                           AVG(faithfulness_score) AS f
                    FROM ab_results
                    WHERE faithfulness_score IS NOT NULL
                    GROUP BY variant
                    """
                )
            )
            out = {"A": {"samples": 0, "f": 0.0}, "B": {"samples": 0, "f": 0.0}}
            for r in res.fetchall():
                out[r[0]] = {"samples": int(r[1] or 0), "f": float(r[2] or 0.0)}
            return out

    async def update_faithfulness(self, query_id: str, score: float) -> None:
        """Link a RAGAS score back to its A/B row.

        The column is named `faithfulness_score` for historical reasons but
        we actually use a composite RAGAS signal so the A/B winner detection
        has meaningful variance even when strict faithfulness is 0.
        """
        async with async_session_factory() as session:
            await session.execute(
                text(
                    "UPDATE ab_results SET faithfulness_score = :s "
                    "WHERE query_id = :q AND faithfulness_score IS NULL"
                ),
                {"s": score, "q": query_id},
            )
            await session.commit()

    async def feedback_by_variant(self) -> dict:
        """Aggregate 👍/👎 per variant via join on query_id."""
        async with async_session_factory() as session:
            res = await session.execute(
                text(
                    """
                    SELECT ar.variant,
                           SUM(CASE WHEN fb.rating = 1 THEN 1 ELSE 0 END) AS pos,
                           SUM(CASE WHEN fb.rating = -1 THEN 1 ELSE 0 END) AS neg
                    FROM ab_results ar
                    JOIN feedback fb ON fb.query_id = ar.query_id
                    GROUP BY ar.variant
                    """
                )
            )
            out = {"A": {"pos": 0, "neg": 0}, "B": {"pos": 0, "neg": 0}}
            for r in res.fetchall():
                out[r[0]] = {"pos": int(r[1] or 0), "neg": int(r[2] or 0)}
            return out

    async def set_winner(self, winner: str) -> None:
        async with async_session_factory() as session:
            await session.execute(
                text("UPDATE ab_results SET winner = :w WHERE winner IS NULL"),
                {"w": winner},
            )
            await session.commit()
