"""ChromaDB retriever returning top-k chunks with source metadata."""
from __future__ import annotations

import logging
from typing import Optional

import chromadb

from core.config import settings
from core.gemini_client import gemini_embed
from rag.ingestor import COLLECTION_NAME

log = logging.getLogger("retriever")


class Retriever:
    """Lazy ChromaDB client — connects on first use, not at import."""

    def __init__(self) -> None:
        self._client = None
        self._collection = None

    def _ensure(self) -> bool:
        if self._collection is not None:
            return True
        try:
            self._client = chromadb.HttpClient(
                host=settings.CHROMA_HOST, port=settings.CHROMA_PORT,
            )
            self._collection = self._client.get_or_create_collection(COLLECTION_NAME)
            return True
        except Exception as exc:
            log.warning("Chroma not reachable yet: %s", exc)
            self._client = None
            self._collection = None
            return False

    async def retrieve(self, query: str, k: int = 5) -> list[dict]:
        if not self._ensure():
            return []
        try:
            embedding = await gemini_embed(query)
            res = self._collection.query(
                query_embeddings=[embedding],
                n_results=k,
                include=["documents", "metadatas", "distances"],
            )
        except Exception as exc:
            log.warning("retrieve failed: %s", exc)
            return []

        out: list[dict] = []
        docs = (res.get("documents") or [[]])[0]
        metas = (res.get("metadatas") or [[]])[0]
        dists = (res.get("distances") or [[]])[0]
        for doc, meta, dist in zip(docs, metas, dists):
            out.append({
                "text": doc,
                "source": (meta or {}).get("file_name", "unknown"),
                "score": float(1.0 - dist) if dist is not None else 0.0,
            })
        return out


retriever_singleton = Retriever()
