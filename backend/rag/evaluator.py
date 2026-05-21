"""RAGAS evaluator. Runs as BackgroundTask — never blocks chat."""
from __future__ import annotations

import asyncio
import logging
import math


def _safe(v) -> float:
    """Coerce None/NaN/inf to 0.0 so they don't poison aggregates."""
    try:
        f = float(v)
        if math.isnan(f) or math.isinf(f):
            return 0.0
        return f
    except (TypeError, ValueError):
        return 0.0

from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings

from core.config import settings
from core.llm_judge import judge_answer
from models.domain import RagasScore
from repositories.ab_repository import ABRepository
from repositories.ragas_repository import RagasRepository

log = logging.getLogger("ragas")
_repo = RagasRepository()
_ab_repo = ABRepository()


def _run_ragas_sync(query: str, answer: str, contexts: list[str]) -> dict:
    """Synchronous RAGAS evaluation. Must run in a worker thread because
    RAGAS uses asyncio.run() internally, which uvloop forbids on its loop."""
    from datasets import Dataset
    from ragas import evaluate
    from ragas.metrics import faithfulness, answer_relevancy, context_precision
    from ragas.llms import LangchainLLMWrapper
    from ragas.embeddings import LangchainEmbeddingsWrapper

    dataset = Dataset.from_dict({
        "question": [query],
        "answer": [answer],
        "contexts": [contexts or [""]],
        "ground_truth": [answer],
    })

    raw_llm = ChatGoogleGenerativeAI(
        model=settings.RAGAS_MODEL,
        google_api_key=settings.GOOGLE_API_KEY,
        temperature=0,
        n=1,
        max_retries=3,
    )
    raw_emb = GoogleGenerativeAIEmbeddings(
        model=settings.GEMINI_EMBED_MODEL,
        google_api_key=settings.GOOGLE_API_KEY,
    )
    llm = LangchainLLMWrapper(raw_llm)
    embeddings = LangchainEmbeddingsWrapper(raw_emb)

    # Bind explicitly to each metric (RAGAS 0.1+ requires this; the
    # top-level evaluate() args don't always propagate).
    for metric in (faithfulness, answer_relevancy, context_precision):
        if hasattr(metric, "llm"):
            metric.llm = llm
        if hasattr(metric, "embeddings"):
            metric.embeddings = embeddings

    result = evaluate(
        dataset,
        metrics=[faithfulness, answer_relevancy, context_precision],
        llm=llm,
        embeddings=embeddings,
    )
    df = result.to_pandas()
    return {
        "faithfulness": _safe(df["faithfulness"].iloc[0]),
        "answer_relevance": _safe(df["answer_relevancy"].iloc[0]),
        "context_precision": _safe(df["context_precision"].iloc[0]),
    }


async def evaluate_and_persist(
    query_id: str, query: str, answer: str, contexts: list[str]
) -> None:
    """Run RAGAS in a thread (uvloop can't nest), then persist."""
    try:
        scores = await asyncio.to_thread(_run_ragas_sync, query, answer, contexts)
        await _repo.insert(RagasScore(query_id=query_id, **scores))

        ragas_composite = max(
            scores.get("faithfulness", 0.0),
            scores.get("answer_relevance", 0.0),
            scores.get("context_precision", 0.0),
        )

        # Independent LLM-as-judge signal so A/B is robust to RAGAS quirks
        joined_ctx = "\n\n".join((contexts or [])[:5])
        judge_score = await judge_answer(query, answer, joined_ctx)

        # 50/50 weighted composite — RAGAS for grounding rigor, judge for
        # holistic quality. Stored in the existing faithfulness_score column.
        combined = 0.5 * ragas_composite + 0.5 * judge_score
        try:
            await _ab_repo.update_faithfulness(query_id, combined)
        except Exception as exc:
            log.warning("ab linkage failed for %s: %s", query_id, exc)

        log.info(
            "RAGAS+judge for %s: ragas=%.3f judge=%.3f combined=%.3f",
            query_id, ragas_composite, judge_score, combined,
        )
    except Exception as exc:
        log.warning("RAGAS evaluation failed for %s: %s", query_id, exc)
