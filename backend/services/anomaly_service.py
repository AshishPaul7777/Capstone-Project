"""Anomaly service."""
from __future__ import annotations

from agents.anomaly_agent import detect_and_alert
from models.analyze import AnalyzeResponse, AnomalyAlertModel
from agents.analyst_agent import analyst_graph


class AnomalyService:
    async def analyze(self, query: str, session_id: str, lookback_days: int = 7) -> AnalyzeResponse:
        alerts = await detect_and_alert(lookback_days=lookback_days)
        result = await analyst_graph.ainvoke({"query": query, "session_id": session_id})
        summary = result.get("final_report", "")
        return AnalyzeResponse(
            summary=summary,
            alerts=[
                AnomalyAlertModel(
                    z_score=a.z_score,
                    alert_type=a.alert_type,
                    description=a.description,
                    resolved=a.resolved,
                )
                for a in alerts
            ],
        )
