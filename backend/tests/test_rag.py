"""Tests for RAG bits (smoke; requires running ChromaDB to fully exercise)."""
from __future__ import annotations

from core.gemini_client import is_trivial


def test_is_trivial_true():
    assert is_trivial("hi")
    assert is_trivial("  Thanks  ")
    assert is_trivial("BYE")


def test_is_trivial_false():
    assert not is_trivial("Why did engagement drop last week?")
