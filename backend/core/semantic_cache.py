"""Semantic answer cache backed by ChromaDB.

Layered with the Redis exact-match cache in `core.cache`:
1. Redis (exact, ~1ms)
2. This (semantic similarity > threshold, ~50ms)
3. Fall through to Gemini
"""
from __future__ import annotations

import json
import logging
import uuid
from typing import Optional

import chromadb

from core.config import settings
from core.gemini_client import gemini_embed

log = logging.getLogger("semantic_cache")

COLLECTION_NAME = "qa_cache"
SIMILARITY_THRESHOLD = 0.85

_client = None
_collection = None


def _ensure() -> bool:
    global _client, _collection
    if _collection is not None:
        return True
    try:
        _client = chromadb.HttpClient(host=settings.CHROMA_HOST, port=settings.CHROMA_PORT)
        _collection = _client.get_or_create_collection(COLLECTION_NAME)
        return True
    except Exception as exc:
        log.warning("Chroma unreachable for semantic cache: %s", exc)
        _client = None
        _collection = None
        return False


async def lookup(message: str, variant: str | None = None) -> Optional[dict]:
    """Return cached {answer, sources} if a similar question is found, else None."""
    if not _ensure():
        return None
    try:
        embedding = await gemini_embed(message)
        where = {"variant": variant or "_"}
        res = _collection.query(
            query_embeddings=[embedding],
            n_results=1,
            include=["metadatas", "distances", "documents"],
            where=where,
        )
    except Exception as exc:
        log.warning("semantic cache lookup failed: %s", exc)
        return None

    docs = (res.get("documents") or [[]])[0]
    metas = (res.get("metadatas") or [[]])[0]
    dists = (res.get("distances") or [[]])[0]
    if not docs:
        return None

    # Chroma returns L2 distance by default; smaller = more similar.
    # Convert to a similarity proxy in [0, 1] where 1 = identical.
    distance = float(dists[0]) if dists else 1.0
    similarity = max(0.0, 1.0 - distance / 2.0)
    if similarity < SIMILARITY_THRESHOLD:
        return None

    meta = metas[0] or {}
    sources_raw = meta.get("sources", "[]")
    try:
        sources = json.loads(sources_raw) if isinstance(sources_raw, str) else sources_raw
    except Exception:
        sources = []
    log.info("semantic cache hit (sim=%.3f) for: %s", similarity, message[:60])
    return {
        "answer": meta.get("answer", docs[0]),
        "sources": sources,
        "matched_query": meta.get("query", ""),
        "similarity": similarity,
    }


async def invalidate(message: str) -> int:
    """Delete any qa_cache rows whose stored query matches this message exactly."""
    if not _ensure():
        return 0
    try:
        res = _collection.get(where={"query": message}, limit=100)
        ids = res.get("ids") or []
        if ids:
            _collection.delete(ids=ids)
        return len(ids)
    except Exception as exc:
        log.warning("semantic cache invalidate failed: %s", exc)
        return 0


async def store(
    message: str, answer: str, sources: list[str], variant: str | None = None,
) -> None:
    if not _ensure():
        return
    try:
        embedding = await gemini_embed(message)
        _collection.add(
            ids=[str(uuid.uuid4())],
            embeddings=[embedding],
            documents=[message],
            metadatas=[{
                "query": message,
                "answer": answer,
                "sources": json.dumps(sources),
                "variant": variant or "_",
            }],
        )
    except Exception as exc:
        log.warning("semantic cache store failed: %s", exc)
