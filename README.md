# AI Analytics Assistant

Production-grade AI Business Analytics Assistant. Ingests chatbot logs and CSVs, runs LangGraph multi-agent analysis, streams live events via Redpanda, evaluates RAG with RAGAS, detects anomalies via Prophet + Z-score, and serves a Streamlit UI.

## Quickstart

```bash
cp .env.example .env
# fill in GOOGLE_API_KEY and LANGCHAIN_API_KEY
docker compose up --build
```

- Streamlit UI: http://localhost
- FastAPI health: http://localhost/api/health
- Grafana: http://localhost:3000 (admin / value of GRAFANA_PASSWORD)

## Stack

Gemini (gemini-1.5-flash only) · LangGraph · LangChain · LlamaIndex · ChromaDB · RAGAS · Prophet · FastAPI · Streamlit · PostgreSQL · Redis · Redpanda · MinIO · Prometheus + Grafana · LangSmith.

## Layout

```
backend/    FastAPI + agents + RAG + streaming
mcp_servers/ analytics_mcp, forecast_mcp, export_mcp (isolated)
frontend/   Streamlit pages
templates/  Jinja2 report HTML
```

See `CLAUDE.md` for architectural rules.
