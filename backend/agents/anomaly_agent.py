"""Anomaly agent: numerical, statistical, semantic, Prophet."""
from __future__ import annotations

import json
import logging

import redis.asyncio as aioredis
from langsmith import traceable

from core.config import settings
from core.mcp_client import mcp_client
from models.domain import AnomalyAlert
from repositories.anomaly_repository import AnomalyRepository
from repositories.event_repository import EventRepository
from repositories.feedback_repository import FeedbackRepository

log = logging.getLogger("anomaly")
_repo = AnomalyRepository()
_event_repo = EventRepository()
_fb_repo = FeedbackRepository()

NEG_RATIO_THRESHOLD = 0.30      # fire when ≥30% of feedback in window is 👎
MIN_FEEDBACK_FOR_REGRESSION = 3  # need at least N feedback rows to call it


@traceable(name="anomaly_pipeline")
async def detect_and_alert(lookback_days: int = 7) -> list[AnomalyAlert]:
    events = await _event_repo.recent(days=lookback_days)
    if not events:
        return []

    values = [e.response_time_ms or 0 for e in events]
    detection = await mcp_client.call(
        "forecast", "detect_anomaly", {"values": values, "threshold": 2.5}
    )
    alerts: list[AnomalyAlert] = []

    for a in (detection.get("anomalies") or [])[:5]:
        alert = AnomalyAlert(
            z_score=float(a.get("z", 0.0)),
            alert_type="response_time_zscore",
            description=f"Response time spike: value={a.get('value')} z={a.get('z'):.2f}",
        )
        await _repo.insert(alert)
        alerts.append(alert)

    for a in (detection.get("iso_anomalies") or [])[:3]:
        alert = AnomalyAlert(
            z_score=0.0,
            alert_type="isolation_forest",
            description=f"IsolationForest outlier at index {a.get('index')} value={a.get('value')}",
        )
        await _repo.insert(alert)
        alerts.append(alert)

    sample_transcript = "\n".join(
        f"User: {e.user_message}\nBot: {e.bot_response}" for e in events[:10] if e.user_message
    )
    if sample_transcript:
        try:
            health = await mcp_client.call(
                "forecast", "semantic_health_check", {"transcript": sample_transcript}
            )
            if health.get("drop_off_risk", 0) > 0.7:
                alert = AnomalyAlert(
                    z_score=float(health.get("drop_off_risk", 0)),
                    alert_type="semantic_dropoff",
                    description=f"High drop-off risk: {health.get('notes', '')}",
                )
                await _repo.insert(alert)
                alerts.append(alert)
        except Exception as exc:
            log.warning("semantic check failed: %s", exc)

    try:
        fb = await _fb_repo.recent_negative_ratio(hours=1)
        if (fb["total"] >= MIN_FEEDBACK_FOR_REGRESSION
                and fb["neg_ratio"] >= NEG_RATIO_THRESHOLD):
            alert = AnomalyAlert(
                z_score=float(fb["neg_ratio"]),
                alert_type="feedback_regression",
                description=(
                    f"User satisfaction regression in last hour: "
                    f"{fb['negative']}/{fb['total']} 👎 "
                    f"({fb['neg_ratio']*100:.0f}% negative)"
                ),
            )
            await _repo.insert(alert)
            alerts.append(alert)
    except Exception as exc:
        log.warning("feedback regression check failed: %s", exc)

    try:
        r = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        for a in alerts:
            await r.publish("anomaly_alerts", json.dumps(a.model_dump(), default=str))
        await r.close()
    except Exception as exc:
        log.warning("redis publish failed: %s", exc)

    return alerts
