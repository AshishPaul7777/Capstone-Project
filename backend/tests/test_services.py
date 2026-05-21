"""Service-layer tests using canned/trivial inputs (no Gemini call)."""
from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, patch

import pytest

from services.chat_service import ChatService


@pytest.mark.asyncio
async def test_trivial_bypasses_gemini():
    svc = ChatService()
    with patch.object(svc, "_events") as repo:
        repo.insert = AsyncMock(return_value="evt-id")
        result = await svc.process_message("hi", "session-1")
    assert "AI Analytics Assistant" in result.text


@pytest.mark.asyncio
async def test_ab_variant_assignment_is_deterministic():
    from services.ab_service import _variant_for
    assert _variant_for("abc") == _variant_for("abc")
    assert _variant_for("abc") in ("A", "B")
