"""Tests for commitgov.oracle — Grok API external verification.

TDD: tests define the contract for oracle.py before implementation.
Graceful degradation: fails open if no API key, no httpx, or network error.
Uses grok_verify_sync to avoid async test plugin dependency.
"""

import pytest
from commitgov.oracle import (
    grok_verify,
    grok_verify_sync,
    GROK_API_URL,
    GROK_MODEL,
    ORACLE_SYSTEM_PROMPT,
)


# ── Constants ─────────────────────────────────────────────────

class TestConstants:

    def test_grok_api_url(self):
        assert "x.ai" in GROK_API_URL
        assert GROK_API_URL.startswith("https://")

    def test_grok_model(self):
        assert "grok" in GROK_MODEL.lower()

    def test_system_prompt_mentions_commitment(self):
        assert "commitment" in ORACLE_SYSTEM_PROMPT.lower()

    def test_system_prompt_asks_yes_or_no(self):
        assert "YES" in ORACLE_SYSTEM_PROMPT
        assert "NO" in ORACLE_SYSTEM_PROMPT


# ── grok_verify_sync ──────────────────────────────────────────

class TestGrokVerifySync:

    def test_no_key_returns_local_fallback(self, monkeypatch):
        """No API key → fail open (preserves_commitment=True)."""
        monkeypatch.delenv("XAI_GROK_API_KEY", raising=False)
        result = grok_verify_sync("test message")
        assert result["preserves_commitment"] is True
        assert result["source"] == "no-key"

    def test_with_key_attempts_call(self, monkeypatch):
        """With key, should attempt API call (will fail in test → fail open)."""
        monkeypatch.setenv("XAI_GROK_API_KEY", "test-key")
        result = grok_verify_sync("test message")
        # Without httpx or with network error → fail open
        assert result["preserves_commitment"] is True
        assert result["source"] in ("local-fallback", "grok-oracle", "no-key")

    def test_with_context(self, monkeypatch):
        monkeypatch.delenv("XAI_GROK_API_KEY", raising=False)
        result = grok_verify_sync("message", context="governance context")
        assert result["preserves_commitment"] is True

    def test_returns_required_fields(self, monkeypatch):
        monkeypatch.delenv("XAI_GROK_API_KEY", raising=False)
        result = grok_verify_sync("test")
        assert "preserves_commitment" in result
        assert "explanation" in result
        assert "source" in result

    def test_with_context_and_key(self, monkeypatch):
        monkeypatch.setenv("XAI_GROK_API_KEY", "test-key")
        result = grok_verify_sync("msg", context="ctx")
        assert result["preserves_commitment"] is True


# ── grok_verify (async, tested via asyncio.run) ───────────────

class TestGrokVerifyAsync:

    def test_no_key_returns_local_fallback(self, monkeypatch):
        """No API key → fail open."""
        import asyncio
        monkeypatch.delenv("XAI_GROK_API_KEY", raising=False)
        result = asyncio.run(grok_verify("test message"))
        assert result["preserves_commitment"] is True
        assert result["source"] == "no-key"

    def test_returns_required_fields(self, monkeypatch):
        import asyncio
        monkeypatch.delenv("XAI_GROK_API_KEY", raising=False)
        result = asyncio.run(grok_verify("test"))
        assert "preserves_commitment" in result
        assert "explanation" in result
        assert "source" in result
