"""Dashboard metrics router."""
from __future__ import annotations

from fastapi import APIRouter

from repositories.anomaly_repository import AnomalyRepository
from repositories.event_repository import EventRepository
from repositories.feedback_repository import FeedbackRepository
from repositories.ragas_repository import RagasRepository

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

_events = EventRepository()
_anomaly = AnomalyRepository()
_feedback = FeedbackRepository()
_ragas = RagasRepository()


@router.get("/metrics")
async def metrics() -> dict:
    base = await _events.metrics()
    alerts = await _anomaly.recent(limit=10)
    sentiment = await _feedback.sentiment_ratio()
    trend = await _ragas.trend(days=7)
    return {
        **base,
        "anomaly_count": len(alerts),
        "feedback": sentiment,
        "ragas_trend": trend,
    }


@router.get("/feedback-by-intent")
async def feedback_by_intent(days: int = 7) -> list[dict]:
    return await _feedback.feedback_by_intent(days=days)


@router.get("/anomalies")
async def anomalies(limit: int = 10) -> list[dict]:
    alerts = await _anomaly.recent(limit=limit)
    return [
        {
            "id": a.id,
            "timestamp": a.timestamp.isoformat() if a.timestamp else None,
            "z_score": a.z_score,
            "alert_type": a.alert_type,
            "description": a.description,
            "resolved": a.resolved,
        }
        for a in alerts
    ]
