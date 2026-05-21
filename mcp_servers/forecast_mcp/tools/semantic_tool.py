"""Semantic conversation health check via Gemini Flash."""
from __future__ import annotations

import json
import os
import re

import google.generativeai as genai

GOOGLE_API_KEY = os.environ.get("GOOGLE_API_KEY", "")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")
if GOOGLE_API_KEY:
    genai.configure(api_key=GOOGLE_API_KEY)


PROMPT = (
    "Analyse the conversation transcript and return strict JSON with keys: "
    "sentiment (one of positive/neutral/negative), "
    "intent_clarity (0..1), drop_off_risk (0..1), notes (string). "
    "Reply with JSON only, no prose."
)


async def semantic_health_check(transcript: str) -> dict:
    model = genai.GenerativeModel(GEMINI_MODEL)
    resp = await model.generate_content_async(f"{PROMPT}\n\nTranscript:\n{transcript}")
    text = (resp.text or "").strip()
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return {"sentiment": "neutral", "intent_clarity": 0.5,
                "drop_off_risk": 0.5, "notes": text[:500]}
    try:
        return json.loads(match.group(0))
    except Exception:
        return {"sentiment": "neutral", "intent_clarity": 0.5,
                "drop_off_risk": 0.5, "notes": text[:500]}
