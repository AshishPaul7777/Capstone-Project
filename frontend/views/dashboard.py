"""Dashboard: real metrics, upload widget, anomaly feed, RAGAS trend, live stream."""
from __future__ import annotations

import json
import threading
from collections import deque

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import websocket

from api_client import api

WS_URL = "ws://nginx/api/v1/ws/live"


def _ws_listener(buf: deque) -> None:
    try:
        ws = websocket.WebSocket()
        ws.connect(WS_URL, timeout=5)
        while True:
            msg = ws.recv()
            if not msg:
                break
            try:
                buf.append(json.loads(msg))
            except Exception:
                pass
    except Exception:
        return


def _ensure_listener() -> None:
    if not st.session_state.get("_ws_started"):
        t = threading.Thread(
            target=_ws_listener, args=(st.session_state["live_events"],), daemon=True,
        )
        t.start()
        st.session_state["_ws_started"] = True


def _render_uploader() -> None:
    with st.expander("📂 Upload data to RAG corpus", expanded=False):
        files = st.file_uploader(
            "CSV / .log / .txt / .md / .pdf (up to 50MB each)",
            type=["csv", "log", "txt", "md", "pdf"],
            accept_multiple_files=True,
        )
        c1, c2, c3 = st.columns([1, 1, 2])
        if c1.button("Upload + Ingest", disabled=not files):
            payload = [("files", (f.name, f.getvalue(), "application/octet-stream"))
                       for f in files]
            with st.spinner("Embedding into ChromaDB..."):
                resp = api.upload("/ingest/", payload)
            if resp.status_code == 200:
                data = resp.json()
                st.success(
                    f"Ingested {data['chunks_ingested']} chunks from "
                    f"{len(data['files_saved'])} file(s)."
                )
                st.rerun()
            else:
                st.error(f"Upload failed: {resp.text}")

        if c2.button("🔄 Re-ingest all"):
            with st.spinner("Re-embedding everything in data/..."):
                resp = api.post("/ingest/reingest")
            if resp.status_code == 200:
                st.success(f"Re-ingested {resp.json()['chunks_ingested']} chunks.")
                st.rerun()
            else:
                st.error(f"Re-ingest failed: {resp.text}")

        st.markdown("**Corpus state**")
        files_resp = api.get("/ingest/files")
        if files_resp.status_code == 200:
            payload = files_resp.json()
            existing = payload.get("files", [])
            if existing:
                df = pd.DataFrame(existing)
                df.columns = ["File", "Size (B)", "Chunks embedded"]
                st.dataframe(df, use_container_width=True, hide_index=True)
                st.caption(f"Total chunks in vector store: **{payload.get('total_chunks', 0)}**")
            else:
                st.caption("No files in corpus yet.")


def _render_metrics(metrics: dict) -> None:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Sessions (7d)", metrics.get("sessions", 0))
    c2.metric("Avg response (ms)", f"{metrics.get('avg_response_ms', 0):.0f}")
    c3.metric("Resolution rate", f"{metrics.get('resolution_rate', 0) * 100:.1f}%")
    c4.metric("Anomalies", metrics.get("anomaly_count", 0))

    fb = metrics.get("feedback", {})
    c5, c6, c7 = st.columns(3)
    c5.metric("👍 Positive", fb.get("positive", 0))
    c6.metric("👎 Negative", fb.get("negative", 0))
    c7.metric("Total feedback", fb.get("total", 0))


def _render_ragas_trend(trend: list) -> None:
    if not trend:
        st.caption("No RAGAS samples yet — chat a few times to populate.")
        return
    df = pd.DataFrame(trend)
    fig = go.Figure()
    for col, label in [
        ("faithfulness", "Faithfulness"),
        ("answer_relevance", "Answer Relevance"),
        ("context_precision", "Context Precision"),
    ]:
        fig.add_trace(go.Scatter(x=df["day"], y=df[col], mode="lines+markers", name=label))
    fig.update_layout(height=320, margin=dict(l=10, r=10, t=20, b=10),
                      yaxis=dict(range=[0, 1]))
    st.plotly_chart(fig, use_container_width=True)


def _render_forecast() -> None:
    resp = api.get("/dashboard/forecast", params={"days_history": 30, "periods": 7})
    if resp.status_code != 200:
        st.caption("Forecast unavailable.")
        return
    data = resp.json()
    history = data.get("history", [])
    forecast = data.get("forecast", [])
    note = data.get("note")
    if note:
        st.caption(note)
    if not history and not forecast:
        return
    fig = go.Figure()
    if history:
        hdf = pd.DataFrame(history)
        fig.add_trace(go.Scatter(
            x=hdf["ds"], y=hdf["y"], mode="lines+markers",
            name="actual daily events", line=dict(color="#3aa6ff"),
        ))
    if forecast:
        fdf = pd.DataFrame(forecast)
        fig.add_trace(go.Scatter(
            x=fdf["ds"], y=fdf["yhat"], mode="lines+markers",
            name="forecast", line=dict(color="#ffaf3a", dash="dash"),
        ))
        # confidence band
        fig.add_trace(go.Scatter(
            x=list(fdf["ds"]) + list(fdf["ds"][::-1]),
            y=list(fdf["yhat_upper"]) + list(fdf["yhat_lower"][::-1]),
            fill="toself", fillcolor="rgba(255,175,58,0.15)",
            line=dict(width=0), name="95% confidence",
            hoverinfo="skip",
        ))
    fig.update_layout(
        height=320, margin=dict(l=10, r=10, t=20, b=10),
        xaxis_title="date", yaxis_title="events / day",
    )
    st.plotly_chart(fig, use_container_width=True)


def _render_feedback_by_intent() -> None:
    resp = api.get("/dashboard/feedback-by-intent", params={"days": 7})
    if resp.status_code != 200:
        st.caption("Feedback-by-intent unavailable.")
        return
    items = resp.json()
    if not items:
        st.caption("No feedback recorded yet. Use 👍/👎 on chat responses.")
        return
    df = pd.DataFrame(items)
    df["satisfaction %"] = (df["positive"] / df["total"] * 100).round(1)
    df = df[["intent", "positive", "negative", "total", "satisfaction %"]]
    st.dataframe(df, use_container_width=True, hide_index=True)


def _render_anomalies() -> None:
    c1, c2 = st.columns([1, 3])
    lookback = c2.slider(
        "Lookback days", min_value=1, max_value=30, value=7,
        key="anomaly_lookback", help="How far back to scan chatbot events",
    )
    if c1.button("🚨 Run anomaly scan", use_container_width=True):
        with st.spinner(f"Scanning last {lookback} days (statistical + ML + semantic)..."):
            resp = api.post("/analyze/", json={
                "query": "Run anomaly scan",
                "session_id": st.session_state.get("session_id", "dashboard-scan"),
                "lookback_days": lookback,
            })
        if resp.status_code == 200:
            data = resp.json()
            alerts = data.get("alerts", []) or []
            if alerts:
                st.success(f"Scan complete — {len(alerts)} alert(s) recorded.")
            else:
                st.info("Scan complete — no anomalies detected.")
        else:
            st.error(f"Scan failed: {resp.text}")
        st.rerun()

    resp = api.get("/dashboard/anomalies", params={"limit": 10})
    if resp.status_code != 200:
        st.caption("Anomaly feed unavailable.")
        return
    items = resp.json()
    if not items:
        st.caption("No anomalies recorded. Click **Run anomaly scan** above.")
        return
    df = pd.DataFrame(items)[["timestamp", "alert_type", "z_score", "description", "resolved"]]
    st.dataframe(df, use_container_width=True, hide_index=True)


def _render_live_stream() -> None:
    events = list(st.session_state["live_events"])
    if not events:
        st.caption("Waiting for live events (post a chat to see one appear)…")
        return
    df = pd.DataFrame(events)
    if "data" not in df.columns:
        return
    sub = pd.json_normalize(df["data"])

    # Latency series (real response_time_ms from chat_service)
    if "response_time_ms" in sub.columns:
        sub["latency_ms"] = pd.to_numeric(sub["response_time_ms"], errors="coerce").fillna(0)
        sub["event_no"] = range(1, len(sub) + 1)

        fig = go.Figure()
        if "variant" in sub.columns and sub["variant"].notna().any():
            for v, grp in sub.groupby(sub["variant"].fillna("default")):
                fig.add_trace(go.Scatter(
                    x=grp["event_no"], y=grp["latency_ms"],
                    mode="lines+markers", name=f"variant {v}",
                ))
        else:
            fig.add_trace(go.Scatter(
                x=sub["event_no"], y=sub["latency_ms"],
                mode="lines+markers", name="latency",
            ))
        fig.update_layout(
            height=300, margin=dict(l=10, r=10, t=30, b=10),
            xaxis_title="event #", yaxis_title="response time (ms)",
            title=f"Last {len(sub)} chat events · latency",
        )
        st.plotly_chart(fig, use_container_width=True)

        # Side panel — most recent event details
        last = sub.iloc[-1].to_dict()
        c1, c2, c3 = st.columns(3)
        c1.metric("Last latency", f"{int(last.get('latency_ms', 0))} ms")
        c2.metric("Last variant", last.get("variant") or "—")
        sid = last.get("session_id") or ""
        c3.metric("Last session", sid[:8] + "…" if sid else "—")
    else:
        st.caption("Older events present but no latency data yet — send a new chat.")


def render() -> None:
    st.title("Dashboard")

    if "live_events" not in st.session_state:
        st.session_state["live_events"] = deque(maxlen=100)
    _ensure_listener()

    _render_uploader()

    resp = api.get("/dashboard/metrics")
    metrics = resp.json() if resp.status_code == 200 else {}
    _render_metrics(metrics)

    st.subheader("RAGAS trend (last 7 days)")
    _render_ragas_trend(metrics.get("ragas_trend", []))

    st.subheader("Prophet forecast — daily event volume (next 7 days)")
    _render_forecast()

    st.subheader("Feedback by intent (last 7 days)")
    _render_feedback_by_intent()

    st.subheader("Recent anomalies")
    _render_anomalies()

    st.subheader("Live event stream")
    _render_live_stream()
