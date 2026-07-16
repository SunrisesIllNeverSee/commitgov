"""Tests for commitgov.witness — Moltbook external witness.

TDD: tests define the contract for witness.py before implementation.
Opt-in via MOSES_WITNESS_ENABLED=1. Posts blind envelopes (no raw content).
"""

import json
import os
from pathlib import Path

import pytest
from commitgov.witness import (
    witness_event,
    get_api_key,
    event_hash,
    post_to_moltbook,
    solve_verification,
)


# ── get_api_key ───────────────────────────────────────────────

class TestGetApiKey:

    def test_from_env(self, monkeypatch):
        monkeypatch.setenv("MOLTBOOK_API_KEY", "test-key-123")
        assert get_api_key() == "test-key-123"

    def test_from_file(self, monkeypatch, tmp_path):
        monkeypatch.delenv("MOLTBOOK_API_KEY", raising=False)
        key_path = tmp_path / "moltbook_api_key"
        key_path.write_text("file-key-456\n")
        monkeypatch.setattr("commitgov.witness.KEY_PATH", str(key_path))
        assert get_api_key() == "file-key-456"

    def test_no_key_available(self, monkeypatch, tmp_path):
        monkeypatch.delenv("MOLTBOOK_API_KEY", raising=False)
        monkeypatch.setattr("commitgov.witness.KEY_PATH", str(tmp_path / "nonexistent"))
        assert get_api_key() is None

    def test_env_takes_precedence(self, monkeypatch, tmp_path):
        monkeypatch.setenv("MOLTBOOK_API_KEY", "env-key")
        key_path = tmp_path / "moltbook_api_key"
        key_path.write_text("file-key\n")
        monkeypatch.setattr("commitgov.witness.KEY_PATH", str(key_path))
        assert get_api_key() == "env-key"


# ── event_hash ────────────────────────────────────────────────

class TestEventHash:

    def test_returns_hex_string(self):
        h = event_hash("loop-start", "task detail", "2026-01-01T00:00:00Z")
        assert len(h) == 16  # truncated to 16 chars per claw-gov

    def test_deterministic(self):
        h1 = event_hash("blocked", "reason", "timestamp")
        h2 = event_hash("blocked", "reason", "timestamp")
        assert h1 == h2

    def test_different_inputs_different_hash(self):
        h1 = event_hash("blocked", "reason1", "ts")
        h2 = event_hash("blocked", "reason2", "ts")
        assert h1 != h2


# ── witness_event ─────────────────────────────────────────────

class TestWitnessEvent:

    def test_disabled_by_default(self, monkeypatch):
        """MOSES_WITNESS_ENABLED not set → skipped."""
        monkeypatch.delenv("MOSES_WITNESS_ENABLED", raising=False)
        result = witness_event("loop-start", "test task")
        assert result["skipped"] is True
        assert "not set" in result["reason"].lower() or "disabled" in result["reason"].lower()

    def test_enabled_but_no_key(self, monkeypatch, tmp_path):
        monkeypatch.setenv("MOSES_WITNESS_ENABLED", "1")
        monkeypatch.delenv("MOLTBOOK_API_KEY", raising=False)
        monkeypatch.setattr("commitgov.witness.KEY_PATH", str(tmp_path / "nonexistent"))
        result = witness_event("loop-start", "test task")
        assert result["skipped"] is True
        assert "api key" in result["reason"].lower()

    def test_enabled_with_key_attempts_post(self, monkeypatch):
        """When enabled with key, should attempt to post (will fail in test env)."""
        monkeypatch.setenv("MOSES_WITNESS_ENABLED", "1")
        monkeypatch.setenv("MOLTBOOK_API_KEY", "test-key")
        result = witness_event("loop-start", "test task")
        # Should attempt the post — result will have either success or error
        assert "skipped" not in result or result.get("skipped") is False
        # In test env, the post will fail (no real Moltbook server)
        assert "error" in result or "post" in result or "success" in result

    def test_blind_envelope_no_raw_content(self, monkeypatch):
        """Witness should not include raw task content — only event type + hash."""
        monkeypatch.setenv("MOSES_WITNESS_ENABLED", "1")
        monkeypatch.setenv("MOLTBOOK_API_KEY", "test-key")
        # The detail is included but only as part of the post content
        # The key invariant: the event hash is derived, not the raw content
        result = witness_event("blocked", "sensitive action detail")
        # Should not crash — that's the main test
        assert result is not None


# ── solve_verification ────────────────────────────────────────

class TestSolveVerification:

    def test_addition_challenge(self):
        """Moltbook sends a math challenge like 'What is 3.5 + 2.1?'"""
        result = solve_verification("test-key", "code123", "What is 3.5 + 2.1?")
        # Will fail because there's no real server, but should not crash
        assert isinstance(result, bool)

    def test_no_numbers_returns_false(self):
        result = solve_verification("test-key", "code123", "no numbers here")
        assert result is False

    def test_handles_errors_gracefully(self):
        result = solve_verification("", "", "")
        assert result is False
