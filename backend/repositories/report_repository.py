"""Report metadata repository."""
from __future__ import annotations

from sqlalchemy import text

from db.database import async_session_factory
from models.domain import ReportRecord


class ReportRepository:
    async def insert(self, r: ReportRecord) -> str:
        async with async_session_factory() as session:
            res = await session.execute(
                text(
                    """
                    INSERT INTO reports (title, content, format, minio_path)
                    VALUES (:t, :c, :f, :m)
                    RETURNING id::text
                    """
                ),
                {"t": r.title, "c": r.content, "f": r.format, "m": r.minio_path},
            )
            new_id = res.scalar_one()
            await session.commit()
            return new_id
