"""File upload + RAG ingestion router."""
from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile

from rag.ingestor import ingest

log = logging.getLogger("ingest")
router = APIRouter(prefix="/ingest", tags=["ingest"])

DATA_DIR = Path("/app/data")
ALLOWED_EXTS = {".csv", ".log", ".txt", ".md", ".pdf"}
MAX_BYTES = 50 * 1024 * 1024  # 50 MB cap


@router.post("/")
async def upload_and_ingest(files: list[UploadFile] = File(...)) -> dict:
    if not files:
        raise HTTPException(400, "No files uploaded")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    saved: list[str] = []

    for f in files:
        ext = os.path.splitext(f.filename or "")[1].lower()
        if ext not in ALLOWED_EXTS:
            raise HTTPException(400, f"Unsupported file type: {f.filename}")
        content = await f.read()
        if len(content) > MAX_BYTES:
            raise HTTPException(413, f"{f.filename} exceeds 50MB limit")
        target = DATA_DIR / f.filename
        target.write_bytes(content)
        saved.append(f.filename)
        log.info("saved %s (%d bytes)", f.filename, len(content))

    try:
        chunks = await asyncio.to_thread(ingest)
    except Exception as exc:
        log.exception("ingest failed: %s", exc)
        raise HTTPException(500, f"Ingestion failed: {exc}")

    return {"files_saved": saved, "chunks_ingested": chunks}


@router.get("/files")
async def list_files() -> dict:
    """List raw files on disk + chunk count per file in ChromaDB."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # Aggregate chunk counts from ChromaDB
    chunk_counts: dict[str, int] = {}
    try:
        import chromadb
        from core.config import settings
        client = chromadb.HttpClient(host=settings.CHROMA_HOST, port=settings.CHROMA_PORT)
        coll = client.get_or_create_collection("analytics_corpus")
        res = coll.get(include=["metadatas"], limit=10000)
        for m in res.get("metadatas") or []:
            name = (m or {}).get("file_name", "unknown")
            chunk_counts[name] = chunk_counts.get(name, 0) + 1
    except Exception as exc:
        log.warning("chunk count lookup failed: %s", exc)

    files = []
    for p in sorted(DATA_DIR.iterdir()):
        if p.is_file() and p.suffix.lower() in ALLOWED_EXTS:
            files.append({
                "name": p.name,
                "size_bytes": p.stat().st_size,
                "chunks": chunk_counts.get(p.name, 0),
            })
    return {
        "files": files,
        "total_chunks": sum(chunk_counts.values()),
    }


@router.post("/reingest")
async def reingest_existing() -> dict:
    """Re-run ingestion on all files already on disk."""
    try:
        chunks = await asyncio.to_thread(ingest)
    except Exception as exc:
        log.exception("re-ingest failed: %s", exc)
        raise HTTPException(500, f"Re-ingest failed: {exc}")
    return {"chunks_ingested": chunks}
