# AI Analytics Assistant — Claude Code Instructions

## What this project is
A production-grade AI Business Analytics Assistant that ingests chatbot
logs and CSV files, runs LangGraph multi-agent analysis, streams live
events via Redpanda/Kafka, evaluates RAG quality with RAGAS, detects
anomalies using Prophet and Z-score, and serves a Streamlit UI with
dashboards, chat, prompt lab, and export centre.

---

## Non-negotiable rules — never break these

### LLM
- Gemini ONLY via google-generativeai SDK
- Never import openai, anthropic, or any other LLM SDK
- All Gemini calls wrapped with tenacity retry (min=4, max=60, attempts=5)
- Always catch google.api_core.exceptions.ResourceExhausted

### MCP servers
- mcp_servers/ is completely separate from backend/
- Never import anything from mcp_servers/ inside backend/
- Never import anything from backend/ inside mcp_servers/
- Each MCP server has its own requirements.txt
- MCP servers communicate via stdio transport only

### Code quality
- No TODO comments anywhere
- No placeholder functions — every function must be fully implemented
- No stub code — if a function exists it must work
- All secrets from environment variables only — never hardcoded
- All FastAPI routes must be async
- All database calls must be async via asyncpg / SQLAlchemy async
- Type hints on every function signature
- Docstrings on every class and public function

### Dependencies
- No version pins in any requirements.txt
- Write "fastapi" not "fastapi==0.111.0"
- Each MCP server requirements.txt contains only what that server needs

---

## Architecture — enforce strictly

### Layered structure
```
routers/      → HTTP only. Path + method + auth dep + rate limit. Calls controller. Zero logic.
controllers/  → Validate input. Call service. Map to response model. HTTP errors only.
services/     → All business logic. Orchestrates agents + repositories. No FastAPI imports.
repositories/ → Database queries only. One file per domain. Returns domain objects.
models/       → Pydantic v2 schemas only. No logic. Request, response, domain shapes.
core/         → Singleton infra: config, gemini client, langsmith, mcp client. No logic.
```

### What goes where — quick reference
- Business logic → services/
- Database queries → repositories/
- Gemini calls → core/gemini_client.py then called from services/ or agents/
- HTTP request/response shapes → models/
- Agent orchestration → agents/
- RAG pipeline → rag/
- Kafka producer/consumer → streaming/
- Safety + rate limit + auth → middleware/

### What NEVER goes in routers
- No database queries
- No Gemini calls
- No business logic
- No agent calls directly

---

## Rate limit protection — always implement all of these

1. Trivial message bypass — if message.lower().strip() in
   ["hi","hello","hey","thanks","thank you","ok","okay","bye"]
   return canned response immediately, zero Gemini calls

2. Tenacity on every Gemini call:
   @retry(wait=wait_exponential(min=4, max=60), stop=stop_after_attempt(5),
          retry=retry_if_exception_type(ResourceExhausted))

3. Friendly 429 handler — catch ResourceExhausted and return
   {"error": "AI is busy, please try again in a few seconds"}
   never let it crash with an unhandled exception

4. Tree-of-Thought: 2 parallel branches maximum (not 3)

5. Summary agent: max_iterations=2 (not 3)

6. RAGAS evaluation runs as FastAPI BackgroundTask — never blocks chat response

---

## Environment variables — reference

```
GOOGLE_API_KEY          Gemini API key from aistudio.google.com
LANGCHAIN_API_KEY       LangSmith key from smith.langchain.com
LANGCHAIN_TRACING_V2    true
LANGCHAIN_PROJECT       Capstone
LANGSMITH_TRACING       true
LANGSMITH_ENDPOINT      https://api.smith.langchain.com
POSTGRES_USER           analytics
POSTGRES_PASSWORD       analytics123
POSTGRES_DB             analytics
DATABASE_URL            postgresql+asyncpg://analytics:analytics123@postgres/analytics
REDIS_URL               redis://redis:6379
CHROMA_HOST             chromadb
CHROMA_PORT             8001
MINIO_ROOT_USER         minioadmin
MINIO_ROOT_PASSWORD     minioadmin123
MINIO_ENDPOINT          minio:9000
KAFKA_BROKER            redpanda:9092
KAFKA_TOPIC             chatbot-logs
SECRET_KEY              supersecretjwtkey2024
GRAFANA_PASSWORD        grafana123
```

### Connection hostnames — inside Docker only
- PostgreSQL host → postgres (not localhost)
- Redis host → redis (not localhost)
- ChromaDB host → chromadb (not localhost)
- Redpanda host → redpanda (not localhost)
- MinIO host → minio (not localhost)
- FastAPI (from Streamlit) → nginx (not localhost)

---

## Tech stack — locked, do not change

| Purpose | Library |
|---|---|
| LLM | google-generativeai (gemma 4) |
| Agent orchestration | LangGraph 0.2 + LangChain 0.2 |
| RAG ingestion | LlamaIndex core |
| Vector store | ChromaDB |
| Embeddings | text-embedding-004 via llama-index-embeddings-gemini |
| RAG evaluation | RAGAS |
| API framework | FastAPI + Uvicorn |
| Real-time streaming | Redpanda + aiokafka |
| WebSocket | FastAPI native WebSocket |
| UI | Streamlit + Plotly |
| Relational DB | PostgreSQL 16 via SQLAlchemy async + asyncpg |
| Cache | Redis 7 |
| Object storage | MinIO |
| MCP protocol | official Python mcp library |
| Prompt versioning | LangSmith Hub |
| Observability | LangSmith @traceable + Prometheus + Grafana |
| PDF export | WeasyPrint + Jinja2 |
| Sheets export | gspread + google-auth |
| Safety | slowapi + tenacity + Pydantic v2 AfterValidator |
| Auth | python-jose JWT |
| Retries | tenacity |
| Config | pydantic-settings |
| Testing | pytest + pytest-asyncio |

---

## Dockerfile rules

### backend/Dockerfile must include these apt packages before pip install
```dockerfile
RUN apt-get update && apt-get install -y \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libgdk-pixbuf2.0-0 \
    libcairo2 \
    libffi-dev \
    libglib2.0-0 \
    shared-mime-info \
    gcc \
    && rm -rf /var/lib/apt/lists/*
```
Without these, WeasyPrint PDF generation fails at runtime.

---

## Docker service dependencies — use healthchecks

FastAPI must wait for postgres, redis, and redpanda to be healthy:
```yaml
depends_on:
  postgres: { condition: service_healthy }
  redis:    { condition: service_healthy }
  redpanda: { condition: service_healthy }
```
Without this, FastAPI crashes on first boot because DB isn't ready.

---

## MinIO bucket bootstrap

In main.py lifespan, always bootstrap the reports bucket:
```python
if not minio_client.bucket_exists("reports"):
    minio_client.make_bucket("reports")
```
Without this the first PDF export returns a 404.

---

## LangSmith tracing

Every LangGraph node must have @traceable decorator.
Every trace must include this metadata:
- session_id
- prompt_variant (A or B)
- token_count
- latency_ms

Use:
```python
from langsmith import traceable
from langsmith.run_helpers import get_current_run_tree
```

---

## Pydantic output validation

Every agent output schema must have AfterValidators:
- non_empty_text — response cannot be empty string
- within_token_budget(max=8000) — response cannot exceed token limit
- no_pii — strip emails, phone numbers, SSNs from output

---

## Frontend rules

- All API calls go through frontend/api_client.py — never raw requests.get()
- api_client.py injects Bearer token from st.session_state["jwt"] on every call
- 401 response → clear JWT → redirect to login page
- Never call Redis, PostgreSQL, or Kafka directly from Streamlit

---

## Build order — always follow this sequence

1. CLAUDE.md, .env.example, .gitignore, docker-compose.yml, nginx.conf, prometheus.yml, README.md
2. backend/db/init.sql
3. backend/Dockerfile, backend/requirements.txt
4. backend/core/config.py, gemini_client.py, langsmith_client.py
5. backend/models/ (all files)
6. backend/db/database.py
7. backend/repositories/ (all files)
8. backend/middleware/ (all files)
9. backend/rag/ (all files)
10. backend/streaming/ (all files)
11. mcp_servers/ (all three: analytics, forecast, export)
12. backend/core/mcp_client.py
13. backend/agents/ (tot_graph.py first, then others)
14. backend/services/ (all files)
15. backend/api/v1/controllers/ (all files)
16. backend/api/v1/routers/ (all files)
17. backend/main.py
18. templates/report.html
19. frontend/ (api_client.py, app.py, pages/)
20. backend/tests/

---

## Red flags — stop and fix immediately if you see these

- Any file importing from openai or anthropic → replace with google-generativeai
- Any version pin in requirements.txt → remove the ==X.X.X
- Any mcp_servers/ file importing from backend/ → remove the import
- Any backend/ file importing from mcp_servers/ → route through mcp_client.py
- Any business logic directly in a router → move to service
- Any database query in a service → move to repository
- Any hardcoded password or API key → move to environment variable
- Any TODO or placeholder comment → implement it fully
- ANTHROPIC_API_KEY anywhere → delete it, we use GOOGLE_API_KEY only