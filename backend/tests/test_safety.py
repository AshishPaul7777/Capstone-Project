"""Tests for safety validators."""
from __future__ import annotations

import pytest

from models.chat import ChatResponse, no_pii, non_empty_text, within_token_budget


def test_no_pii_strips_email():
    assert "[REDACTED_EMAIL]" in no_pii("contact me at a@b.com please")


def test_no_pii_strips_phone():
    assert "[REDACTED_PHONE]" in no_pii("call 555-123-4567")


def test_no_pii_strips_ssn():
    assert "[REDACTED_SSN]" in no_pii("ssn 123-45-6789")


def test_non_empty_text_rejects_blank():
    with pytest.raises(ValueError):
        non_empty_text("   ")


def test_token_budget():
    long_text = "word " * 9000
    with pytest.raises(ValueError):
        within_token_budget(8000)(long_text)


def test_chat_response_redacts_pii():
    resp = ChatResponse(
        response="reach me at user@example.com",
        sources=[], query_id="abc",
    )
    assert "[REDACTED_EMAIL]" in resp.response
