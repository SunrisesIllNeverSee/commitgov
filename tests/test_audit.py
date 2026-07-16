"""Tests for commitgov.audit — SHA-256 chained ledger + session hashing.

TDD: tests define the contract for audit.py before implementation.
Merges MCP_Builder audit.py + claw-gov Isnad fields (input_hash, source_id).
"""

import json
import hashlib
import tempfile
import os
from pathlib import Path

import pytest
from commitgov.audit import (
    AuditLedger,
    hash_governance_state,
    hash_conversation,
    format_for_onchain,
)


# ── AuditLedger basics ────────────────────────────────────────

class TestAuditLedgerBasics:

    def test_creates_ledger_file(self, tmp_path):
        ledger_path = tmp_path / "audit.jsonl"
        ledger = AuditLedger(str(ledger_path))
        assert ledger_path.exists()

    def test_starts_empty(self, tmp_path):
        ledger = AuditLedger(str(tmp_path / "audit.jsonl"))
        assert ledger.count == 0

    def test_genesis_hash_is_zeros(self, tmp_path):
        ledger = AuditLedger(str(tmp_path / "audit.jsonl"))
        assert ledger.last_hash == "0" * 64


# ── log_action ────────────────────────────────────────────────

class TestLogAction:

    def test_log_creates_entry(self, tmp_path):
        ledger = AuditLedger(str(tmp_path / "audit.jsonl"))
        entry = ledger.log_action(
            component="governance",
            action="mode_set",
            detail={"mode": "High Security"},
            governance_mode="High Security",
            posture="DEFENSE",
            role="Primary",
            agent="drep1",
        )
        assert entry is not None
        assert entry["action"] == "mode_set"
        assert entry["component"] == "governance"
        assert entry["agent"] == "drep1"
        assert entry["governance"]["mode"] == "High Security"

    def test_entry_has_hash(self, tmp_path):
        ledger = AuditLedger(str(tmp_path / "audit.jsonl"))
        entry = ledger.log_action("test", "test_action", {"key": "value"})
        assert "hash" in entry
        assert len(entry["hash"]) == 64  # SHA-256 hex

    def test_entry_has_previous_hash(self, tmp_path):
        ledger = AuditLedger(str(tmp_path / "audit.jsonl"))
        entry = ledger.log_action("test", "test_action", {})
        assert entry["previous_hash"] == "0" * 64

    def test_chain_links_correctly(self, tmp_path):
        ledger = AuditLedger(str(tmp_path / "audit.jsonl"))
        e1 = ledger.log_action("test", "action_1", {})
        e2 = ledger.log_action("test", "action_2", {})
        e3 = ledger.log_action("test", "action_3", {})

        assert e2["previous_hash"] == e1["hash"]
        assert e3["previous_hash"] == e2["hash"]

    def test_entry_has_timestamp(self, tmp_path):
        ledger = AuditLedger(str(tmp_path / "audit.jsonl"))
        entry = ledger.log_action("test", "test", {})
        assert "timestamp" in entry
        assert "iso_time" in entry

    def test_entry_has_id(self, tmp_path):
        ledger = AuditLedger(str(tmp_path / "audit.jsonl"))
        e1 = ledger.log_action("test", "a1", {})
        e2 = ledger.log_action("test", "a2", {})
        assert e1["id"] == 0
        assert e2["id"] == 1

    def test_count_increments(self, tmp_path):
        ledger = AuditLedger(str(tmp_path / "audit.jsonl"))
        assert ledger.count == 0
        ledger.log_action("test", "a1", {})
        assert ledger.count == 1
        ledger.log_action("test", "a2", {})
        assert ledger.count == 2

    # ── Isnad fields (from claw-gov) ──────────────────────────

    def test_entry_has_isnad_fields(self, tmp_path):
        """Isnad Layer 0+2: input_hash + source_id for provenance."""
        ledger = AuditLedger(str(tmp_path / "audit.jsonl"))
        entry = ledger.log_action(
            "test", "test_action", {},
            input_hash="abc123",
            source_id="session-1",
        )
        assert entry.get("input_hash") == "abc123"
        assert entry.get("source_id") == "session-1"

    def test_isnad_fields_optional(self, tmp_path):
        ledger = AuditLedger(str(tmp_path / "audit.jsonl"))
        entry = ledger.log_action("test", "test_action", {})
        # Should not crash if input_hash/source_id not provided
        assert entry is not None

    def test_hash_includes_isnad_fields(self, tmp_path):
        """Isnad fields must be part of the hash input (tamper-evident).
        verify_integrity reads from disk, so tamper with the file."""
        ledger_path = tmp_path / "audit.jsonl"
        ledger = AuditLedger(str(ledger_path))
        ledger.log_action("test", "a", {}, input_hash="h1", source_id="s1")

        # Tamper with the disk file
        with open(ledger_path) as f:
            lines = f.readlines()
        entry = json.loads(lines[0])
        entry["input_hash"] = "TAMPERED"
        lines[0] = json.dumps(entry) + "\n"
        with open(ledger_path, "w") as f:
            f.writelines(lines)

        fresh_ledger = AuditLedger(str(ledger_path))
        result = fresh_ledger.verify_integrity()
        assert result["valid"] is False


# ── Persistence ───────────────────────────────────────────────

class TestPersistence:

    def test_loads_existing_ledger(self, tmp_path):
        ledger_path = tmp_path / "audit.jsonl"
        ledger1 = AuditLedger(str(ledger_path))
        ledger1.log_action("test", "action_1", {})
        ledger1.log_action("test", "action_2", {})

        # New instance loads from disk
        ledger2 = AuditLedger(str(ledger_path))
        assert ledger2.count == 2
        assert ledger2.last_hash == ledger1.last_hash

    def test_persists_to_disk(self, tmp_path):
        ledger_path = tmp_path / "audit.jsonl"
        ledger = AuditLedger(str(ledger_path))
        ledger.log_action("test", "action_1", {"data": "value"})

        with open(ledger_path) as f:
            line = f.readline()
            entry = json.loads(line)
            assert entry["action"] == "action_1"


# ── verify_integrity ──────────────────────────────────────────

class TestVerifyIntegrity:

    def test_clean_chain_verifies(self, tmp_path):
        ledger = AuditLedger(str(tmp_path / "audit.jsonl"))
        for i in range(5):
            ledger.log_action("test", f"action_{i}", {})
        result = ledger.verify_integrity()
        assert result["valid"] is True
        assert result["entries_checked"] == 5

    def test_empty_chain_verifies(self, tmp_path):
        ledger = AuditLedger(str(tmp_path / "audit.jsonl"))
        result = ledger.verify_integrity()
        assert result["valid"] is True
        assert result["entries_checked"] == 0

    def _tamper_disk(self, ledger_path, index, key, value):
        """Helper: tamper with a specific entry on disk."""
        with open(ledger_path) as f:
            lines = f.readlines()
        entry = json.loads(lines[index])
        entry[key] = value
        lines[index] = json.dumps(entry) + "\n"
        with open(ledger_path, "w") as f:
            f.writelines(lines)

    def test_tampered_action_detected(self, tmp_path):
        """verify_integrity reads from disk, so tamper with the file."""
        ledger_path = tmp_path / "audit.jsonl"
        ledger = AuditLedger(str(ledger_path))
        ledger.log_action("test", "action_1", {})
        ledger.log_action("test", "action_2", {})
        ledger.log_action("test", "action_3", {})

        self._tamper_disk(ledger_path, 1, "action", "HACKED")
        fresh_ledger = AuditLedger(str(ledger_path))
        result = fresh_ledger.verify_integrity()
        assert result["valid"] is False
        assert result["first_failure"] == 1

    def test_tampered_hash_detected(self, tmp_path):
        """verify_integrity reads from disk, so tamper with the file."""
        ledger_path = tmp_path / "audit.jsonl"
        ledger = AuditLedger(str(ledger_path))
        ledger.log_action("test", "action_1", {})
        ledger.log_action("test", "action_2", {})

        self._tamper_disk(ledger_path, 0, "hash", "fake")
        fresh_ledger = AuditLedger(str(ledger_path))
        result = fresh_ledger.verify_integrity()
        assert result["valid"] is False

    def test_broken_chain_link_detected(self, tmp_path):
        """verify_integrity reads from disk, so tamper with the file."""
        ledger_path = tmp_path / "audit.jsonl"
        ledger = AuditLedger(str(ledger_path))
        ledger.log_action("test", "action_1", {})
        ledger.log_action("test", "action_2", {})

        self._tamper_disk(ledger_path, 1, "previous_hash", "broken")
        fresh_ledger = AuditLedger(str(ledger_path))
        result = fresh_ledger.verify_integrity()
        assert result["valid"] is False
        assert "previous_hash" in result["reason"]

    # ── Bug fix: verify_integrity reads from disk ─────────────

    def test_verify_reads_from_disk(self, tmp_path):
        """Bug fix: verify_integrity() should check disk, not just in-memory."""
        ledger_path = tmp_path / "audit.jsonl"
        ledger = AuditLedger(str(ledger_path))
        ledger.log_action("test", "action_1", {})
        ledger.log_action("test", "action_2", {})

        # Tamper with the FILE directly (not in-memory)
        with open(ledger_path) as f:
            lines = f.readlines()
        entry = json.loads(lines[1])
        entry["action"] = "FILE_TAMPERED"
        lines[1] = json.dumps(entry) + "\n"
        with open(ledger_path, "w") as f:
            f.writelines(lines)

        # New ledger instance should detect the tamper
        fresh_ledger = AuditLedger(str(ledger_path))
        result = fresh_ledger.verify_integrity()
        assert result["valid"] is False


# ── Query methods ─────────────────────────────────────────────

class TestQueryMethods:

    def test_get_recent(self, tmp_path):
        ledger = AuditLedger(str(tmp_path / "audit.jsonl"))
        for i in range(10):
            ledger.log_action("test", f"action_{i}", {})
        recent = ledger.get_recent(3)
        assert len(recent) == 3
        assert recent[-1]["action"] == "action_9"

    def test_get_since(self, tmp_path):
        ledger = AuditLedger(str(tmp_path / "audit.jsonl"))
        for i in range(5):
            ledger.log_action("test", f"action_{i}", {})
        after = ledger.get_since(2)
        assert len(after) == 2
        assert after[0]["id"] == 3

    def test_get_by_agent(self, tmp_path):
        ledger = AuditLedger(str(tmp_path / "audit.jsonl"))
        ledger.log_action("test", "a1", {}, agent="alpha")
        ledger.log_action("test", "a2", {}, agent="beta")
        ledger.log_action("test", "a3", {}, agent="alpha")
        alpha_entries = ledger.get_by_agent("alpha")
        assert len(alpha_entries) == 2
        assert all(e["agent"] == "alpha" for e in alpha_entries)


# ── Session Hashing ───────────────────────────────────────────

class TestSessionHashing:

    def test_hash_governance_state_deterministic(self):
        h1 = hash_governance_state(
            "High Security", "DEFENSE", "Primary",
            ["doc1", "doc2"], [{"name": "sys1"}],
        )
        h2 = hash_governance_state(
            "High Security", "DEFENSE", "Primary",
            ["doc1", "doc2"], [{"name": "sys1"}],
        )
        assert h1 == h2

    def test_hash_governance_state_different_inputs(self):
        h1 = hash_governance_state("High Security", "DEFENSE", "Primary", [], [])
        h2 = hash_governance_state("Creative", "OFFENSE", "Observer", [], [])
        assert h1 != h2

    def test_hash_governance_state_vault_order_independent(self):
        h1 = hash_governance_state("HS", "DEF", "P", ["a", "b"], [])
        h2 = hash_governance_state("HS", "DEF", "P", ["b", "a"], [])
        assert h1 == h2  # sorted before hashing

    def test_hash_conversation_deterministic(self):
        msgs = [{"id": 1, "sender": "user", "text": "hello"}]
        h1 = hash_conversation(msgs)
        h2 = hash_conversation(msgs)
        assert h1 == h2

    def test_hash_conversation_different_messages(self):
        h1 = hash_conversation([{"id": 1, "sender": "user", "text": "hello"}])
        h2 = hash_conversation([{"id": 1, "sender": "user", "text": "bye"}])
        assert h1 != h2

    def test_format_for_onchain_basic(self):
        memo = format_for_onchain("a" * 64, "b" * 64)
        assert memo.startswith("MOSES|")
        assert "a" * 16 in memo
        assert "b" * 16 in memo

    def test_format_for_onchain_with_session(self):
        memo = format_for_onchain("a" * 64, "b" * 64, session_id="sess-123")
        assert "sess-123" in memo

    def test_format_for_onchain_truncates_hashes(self):
        memo = format_for_onchain("a" * 64, "b" * 64)
        # Should only include first 16 chars of each hash
        parts = memo.split("|")
        assert len(parts[1]) == 16
        assert len(parts[2]) == 16
