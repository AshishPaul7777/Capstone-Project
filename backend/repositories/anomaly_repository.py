"""Anomaly alert repository."""
from __future__ import annotations

from sqlalchemy import text

from db.database import async_session_factory
from models.domain import AnomalyAlert


class AnomalyRepository:
    async def insert(self, alert: AnomalyAlert) -> str:
        async with async_session_factory() as session:
            res = await session.execute(
                text(
                    """
                    INSERT INTO anomaly_alerts (z_score, alert_type, description, resolved)
                    VALUES (:z, :t, :d, :r)
                    RETURNING id::text
                    """
                ),
                {"z": alert.z_score, "t": alert.alert_type,
                 "d": alert.description, "r": alert.resolved},
            )
            new_id = res.scalar_one()
            await session.commit()
            return new_id

    async def recent(self, limit: int = 10) -> list[AnomalyAlert]:
        async with async_session_factory() as session:
            res = await session.execute(
                text(
                    """
                    SELECT id::text, timestamp, z_score, alert_type, description, resolved
                    FROM anomaly_alerts
                    ORDER BY timestamp DESC
                    LIMIT :lim
                    """
                ),
                {"lim": limit},
            )
            return [
                AnomalyAlert(
                    id=r[0], timestamp=r[1], z_score=r[2],
                    alert_type=r[3], description=r[4], resolved=r[5],
                )
                for r in res.fetchall()
            ]
