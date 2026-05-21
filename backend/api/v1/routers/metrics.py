"""Dashboard metrics router."""
from __future__ import annotations

from fastapi import APIRouter

from core.mcp_client import mcp_client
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


@router.get("/forecast")
async def forecast_daily_volume(days_history: int = 30, periods: int = 7) -> dict:
    """Prophet forecast of daily chat volume for the next `periods` days,
    based on `days_history` of historical event counts."""
    from collections import Counter
    events = await _events.recent(days=days_history)
    if not events:
        return {"history": [], "forecast": [], "note": "no historical events"}

    # Bucket events into per-day counts
    by_day: Counter = Counter()
    for e in events:
        if e.timestamp:
            by_day[e.timestamp.date().isoformat()] += 1

    history = [{"ds": day, "y": float(count)}
               for day, count in sorted(by_day.items())]

    if len(history) < 3:
        return {"history": history, "forecast": [],
                "note": "need at least 3 days of history for forecast"}

    fc = await mcp_client.call(
        "forecast", "run_prophet", {"series": history, "periods": periods},
    )
    return {"history": history, "forecast": fc.get("forecast", [])}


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
