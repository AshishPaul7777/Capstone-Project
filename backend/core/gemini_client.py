"""Gemini client wrapping google-generativeai with retry + rate-limit guards."""
from __future__ import annotations

import google.generativeai as genai
from google.api_core.exceptions import (
    ResourceExhausted,
    InternalServerError,
    ServiceUnavailable,
    DeadlineExceeded,
)
from tenacity import (
    retry,
    wait_exponential,
    stop_after_attempt,
    retry_if_exception_type,
)
from langsmith import traceable

from core.config import settings

genai.configure(api_key=settings.GOOGLE_API_KEY)

FLASH_MODEL = settings.GEMINI_MODEL
EMBED_MODEL = settings.GEMINI_EMBED_MODEL

TRIVIAL_RESPONSES = {
    "hi", "hello", "hey", "thanks", "thank you", "ok", "okay", "bye",
}

CANNED_REPLY = (
    "Hello! I'm your AI Analytics Assistant. Ask me about chatbot logs, "
    "metrics, anomalies, or upload a CSV to analyse."
)


def is_trivial(message: str) -> bool:
    """Return True when the message is a trivial greeting/closer."""
    return message.lower().strip() in TRIVIAL_RESPONSES


@retry(
    wait=wait_exponential(min=4, max=60),
    stop=stop_after_attempt(5),
    retry=retry_if_exception_type((ResourceExhausted, InternalServerError, ServiceUnavailable, DeadlineExceeded)),
)
@traceable(name="gemini_flash_generate")
async def gemini_flash_generate(prompt: str, system: str = "") -> str:
    """Generate text with Gemini Flash. Retries on ResourceExhausted."""
    model = genai.GenerativeModel(
        model_name=FLASH_MODEL,
        system_instruction=system if system else None,
    )
    response = await model.generate_content_async(prompt)
    return response.text or ""


@retry(
    wait=wait_exponential(min=4, max=60),
    stop=stop_after_attempt(5),
    retry=retry_if_exception_type((ResourceExhausted, InternalServerError, ServiceUnavailable, DeadlineExceeded)),
)
@traceable(name="gemini_embed")
async def gemini_embed(text: str) -> list[float]:
    """Embed text with Gemini text-embedding-004."""
    result = await genai.embed_content_async(
        model=EMBED_MODEL,
        content=text,
    )
    return result["embedding"]
