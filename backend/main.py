"""FastAPI entrypoint."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from minio import Minio
from prometheus_client import make_asgi_app
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

# Boot env for langsmith first
import core.langsmith_client  # noqa: F401
from core.config import settings
from core.mcp_client import start_mcp_servers, stop_mcp_servers
from middleware.rate_limit import limiter
from middleware.safety import SafetyMiddleware
from streaming.consumer import start_consumer
from streaming.producer import start_producer, stop_producer

from api.v1.routers import ab, analyze, chat, eval as eval_router, feedback, ingest, metrics as metrics_router, report, sessions, websocket

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        client = Minio(
            settings.MINIO_ENDPOINT,
            access_key=settings.MINIO_ROOT_USER,
            secret_key=settings.MINIO_ROOT_PASSWORD,
            secure=False,
        )
        if not client.bucket_exists("reports"):
            client.make_bucket("reports")
    except Exception as exc:
        log.warning("MinIO bootstrap failed: %s", exc)

    await start_producer()
    await start_consumer()
    await start_mcp_servers()
    try:
        yield
    finally:
        await stop_producer()
        await stop_mcp_servers()


app = FastAPI(title="AI Analytics Assistant", lifespan=lifespan)

app.state.limiter = limiter
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(SafetyMiddleware)
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)


@app.exception_handler(RateLimitExceeded)
async def _rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content={"error": "AI is busy, please try again in a few seconds"},
    )


metrics_app = make_asgi_app()
app.mount("/metrics", metrics_app)

PREFIX = "/api/v1"
app.include_router(chat.router, prefix=PREFIX)
app.include_router(analyze.router, prefix=PREFIX)
app.include_router(report.router, prefix=PREFIX)
app.include_router(eval_router.router, prefix=PREFIX)
app.include_router(ab.router, prefix=PREFIX)
app.include_router(feedback.router, prefix=PREFIX)
app.include_router(sessions.router, prefix=PREFIX)
app.include_router(ingest.router, prefix=PREFIX)
app.include_router(metrics_router.router, prefix=PREFIX)
app.include_router(websocket.router, prefix=PREFIX)


@app.get("/api/health")
async def health() -> dict:
    return {"status": "ok"}
