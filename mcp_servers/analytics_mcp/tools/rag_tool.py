"""RAG search via ChromaDB HTTP API."""
from __future__ import annotations

import os
import httpx

CHROMA_HOST = os.environ.get("CHROMA_HOST", "chromadb")
CHROMA_PORT = int(os.environ.get("CHROMA_PORT", "8000"))
COLLECTION = "analytics_corpus"


async def rag_search(query: str, k: int = 5) -> list[dict]:
    """Call ChromaDB REST API to retrieve top-k chunks."""
    base = f"http://{CHROMA_HOST}:{CHROMA_PORT}/api/v1"
    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            cresp = await client.get(f"{base}/collections/{COLLECTION}")
            cresp.raise_for_status()
            cid = cresp.json().get("id")
            qresp = await client.post(
                f"{base}/collections/{cid}/query",
                json={"query_texts": [query], "n_results": k},
            )
            qresp.raise_for_status()
            data = qresp.json()
        except Exception as exc:
            return [{"error": str(exc)}]

    docs = (data.get("documents") or [[]])[0]
    metas = (data.get("metadatas") or [[]])[0]
    return [{"text": d, "source": (m or {}).get("file_name", "unknown")}
            for d, m in zip(docs, metas)]
