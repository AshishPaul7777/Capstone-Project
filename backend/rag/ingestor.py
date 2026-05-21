"""LlamaIndex ingestion pipeline → ChromaDB.

Reads CSV/log/txt/md as plain text. Reads PDFs via pypdf so we extract
the actual text, not the raw binary stream.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path

import chromadb
from llama_index.core import Document, StorageContext, VectorStoreIndex
from llama_index.core.node_parser import SentenceSplitter
from llama_index.embeddings.gemini import GeminiEmbedding
from llama_index.vector_stores.chroma import ChromaVectorStore
from pypdf import PdfReader

from core.config import settings

log = logging.getLogger("ingestor")

COLLECTION_NAME = "analytics_corpus"
DATA_DIR = "/app/data"
TEXT_EXTS = {".csv", ".log", ".txt", ".md"}


def _chroma_collection():
    client = chromadb.HttpClient(host=settings.CHROMA_HOST, port=settings.CHROMA_PORT)
    return client.get_or_create_collection(COLLECTION_NAME)


def _embed_model() -> GeminiEmbedding:
    return GeminiEmbedding(
        model_name=settings.GEMINI_EMBED_MODEL,
        api_key=settings.GOOGLE_API_KEY,
    )


def _read_pdf(path: Path) -> str:
    reader = PdfReader(str(path))
    pages = []
    for i, page in enumerate(reader.pages):
        try:
            text = page.extract_text() or ""
        except Exception as exc:
            log.warning("pdf page %d extract failed in %s: %s", i, path.name, exc)
            text = ""
        if text.strip():
            pages.append(text)
    return "\n\n".join(pages)


def _load_documents(directory: Path) -> list[Document]:
    docs: list[Document] = []
    for p in sorted(directory.iterdir()):
        if not p.is_file():
            continue
        ext = p.suffix.lower()
        try:
            if ext == ".pdf":
                text = _read_pdf(p)
            elif ext in TEXT_EXTS:
                text = p.read_text(encoding="utf-8", errors="ignore")
            else:
                continue
        except Exception as exc:
            log.warning("failed to read %s: %s", p.name, exc)
            continue
        if not text.strip():
            log.warning("no extractable text in %s — skipping", p.name)
            continue
        docs.append(Document(text=text, metadata={"file_name": p.name}))
    return docs


def ingest(directory: str = DATA_DIR) -> int:
    """Embed all files in `directory` into ChromaDB. Wipes existing chunks
    first so re-ingestion stays consistent."""
    path = Path(directory)
    if not path.is_dir():
        path.mkdir(parents=True, exist_ok=True)
        return 0

    docs = _load_documents(path)
    if not docs:
        return 0

    splitter = SentenceSplitter(chunk_size=512, chunk_overlap=50)
    nodes = splitter.get_nodes_from_documents(docs)

    collection = _chroma_collection()
    # Clean slate so chunk counts and source counts stay accurate
    try:
        existing_ids = collection.get(limit=10000).get("ids", [])
        if existing_ids:
            collection.delete(ids=existing_ids)
    except Exception as exc:
        log.warning("failed to wipe old chunks: %s", exc)

    vector_store = ChromaVectorStore(chroma_collection=collection)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)

    VectorStoreIndex(
        nodes=nodes,
        storage_context=storage_context,
        embed_model=_embed_model(),
    )
    return len(nodes)


if __name__ == "__main__":
    count = ingest()
    print(f"Ingested {count} chunks into ChromaDB collection '{COLLECTION_NAME}'")
