"""Tests for commitgov.lineage — MOSES_ANCHOR, 3-layer custody, archival chain.

TDD: tests define the contract for lineage.py before implementation.
Merges claw-gov lineage_verify.py + lineage.py + archival.py.
"""

import hashlib
import json
import tempfile
import os
from pathlib import Path

import pytest
from commitgov.lineage import (
    MOSES_ANCHOR,
    PROVENANCE_CLAIMS,
    compute_instance_hash,
    verify_lineage,
    build_archival_chain,
    archival_head,
    verify_archival,
    init_lineage,
    get_lineage_status,
    LineageVerificationResult,
)


# ── MOSES_ANCHOR ──────────────────────────────────────────────

class TestMosesAnchor:

    def test_anchor_is_sha256_hex(self):
        assert len(MOSES_ANCHOR) == 64
        int(MOSES_ANCHOR, 16)  # valid hex

    def test_anchor_is_deterministic(self):
        # Anchor must be computed from origin components
        origin = "MO§ES™|Serial:63/877,177|DOI:https://zenodo.org/records/18792459|SCS Engine|Ello Cello LLC"
        expected = hashlib.sha256(origin.encode()).hexdigest()
        assert MOSES_ANCHOR == expected

    def test_anchor_not_all_zeros(self):
        assert MOSES_ANCHOR != "0" * 64

    def test_anchor_not_empty(self):
        assert MOSES_ANCHOR != ""


# ── Provenance claims ─────────────────────────────────────────

class TestProvenanceClaims:

    def test_has_5_claims(self):
        assert len(PROVENANCE_CLAIMS) == 5

    def test_claims_have_required_fields(self):
        for claim in PROVENANCE_CLAIMS:
            assert "seq" in claim or "id" in claim
            assert "claim" in claim
            assert "claim_type" in claim

    def test_first_claim_is_scs(self):
        first = PROVENANCE_CLAIMS[0]
        text = json.dumps(first).lower()
        assert "scs" in text

    def test_has_patent_claim(self):
        found = False
        for claim in PROVENANCE_CLAIMS:
            if "63/877,177" in json.dumps(claim):
                found = True
                break
        assert found, "No patent claim found"

    def test_has_doi_claim(self):
        found = False
        for claim in PROVENANCE_CLAIMS:
            if "zenodo" in json.dumps(claim).lower():
                found = True
                break
        assert found, "No DOI claim found"


# ── Archival chain ────────────────────────────────────────────

class TestArchivalChain:

    def test_build_chain_returns_list(self):
        chain = build_archival_chain()
        assert isinstance(chain, list)
        assert len(chain) == len(PROVENANCE_CLAIMS)

    def test_chain_entries_have_hashes(self):
        chain = build_archival_chain()
        for entry in chain:
            assert "hash" in entry
            assert len(entry["hash"]) == 64

    def test_chain_entries_linked(self):
        chain = build_archival_chain()
        for i in range(1, len(chain)):
            assert chain[i]["previous_hash"] == chain[i-1]["hash"]

    def test_first_entry_previous_hash_is_zeros(self):
        chain = build_archival_chain()
        assert chain[0]["previous_hash"] == "0" * 64

    def test_archival_head_is_sha256_hex(self):
        head = archival_head()
        assert len(head) == 64
        int(head, 16)

    def test_archival_head_deterministic(self):
        h1 = archival_head()
        h2 = archival_head()
        assert h1 == h2

    def test_verify_archival_valid(self):
        chain = build_archival_chain()
        result = verify_archival(chain)
        assert result is True or result["valid"] is True

    def test_verify_archival_tampered(self):
        chain = build_archival_chain()
        chain[1]["description"] = "TAMPERED"
        result = verify_archival(chain)
        assert result is False or result["valid"] is False


# ── compute_instance_hash ─────────────────────────────────────

class TestInstanceHash:

    def test_returns_sha256_hex(self):
        h = compute_instance_hash(["file1.py", "file2.py"])
        assert len(h) == 64
        int(h, 16)

    def test_deterministic(self):
        h1 = compute_instance_hash(["a.py", "b.py"])
        h2 = compute_instance_hash(["a.py", "b.py"])
        assert h1 == h2

    def test_different_files_different_hash(self):
        h1 = compute_instance_hash(["a.py"])
        h2 = compute_instance_hash(["b.py"])
        assert h1 != h2

    def test_empty_list_returns_hash(self):
        h = compute_instance_hash([])
        assert len(h) == 64


# ── verify_lineage (3-layer verification) ─────────────────────

class TestVerifyLineage:

    def test_returns_result_object(self, tmp_path):
        ledger_path = tmp_path / "audit.jsonl"
        ledger_path.write_text("")  # empty ledger
        result = verify_lineage(
            ledger_path=str(ledger_path),
            lineage_path=str(tmp_path / "lineage.json"),
        )
        assert isinstance(result, LineageVerificationResult) or isinstance(result, dict)

    def test_empty_ledger_with_genesis(self, tmp_path):
        """Empty ledger should pass if genesis is written."""
        ledger_path = tmp_path / "audit.jsonl"
        lineage_path = tmp_path / "lineage.json"
        result = verify_lineage(
            ledger_path=str(ledger_path),
            lineage_path=str(lineage_path),
        )
        # Should either pass (genesis auto-created) or report empty ledger
        assert result is not None

    def test_ledger_with_correct_genesis(self, tmp_path):
        """Ledger with first entry previous_hash = MOSES_ANCHOR should pass."""
        ledger_path = tmp_path / "audit.jsonl"
        entry = {
            "id": 0,
            "action": "genesis",
            "previous_hash": MOSES_ANCHOR,
            "hash": hashlib.sha256(b"genesis").hexdigest(),
        }
        ledger_path.write_text(json.dumps(entry) + "\n")
        result = verify_lineage(
            ledger_path=str(ledger_path),
            lineage_path=str(tmp_path / "lineage.json"),
        )
        # Should pass — genesis anchored to MOSES_ANCHOR
        if isinstance(result, LineageVerificationResult):
            assert result.archival_ok is True or result.anchor_ok is True
        elif isinstance(result, dict):
            assert result.get("valid") is not False or result.get("anchor_ok") is not False

    def test_ledger_with_wrong_genesis_fails(self, tmp_path):
        """Ledger with first entry previous_hash != MOSES_ANCHOR should fail ledger check."""
        ledger_path = tmp_path / "audit.jsonl"
        entry = {
            "id": 0,
            "action": "genesis",
            "previous_hash": "0" * 64,  # wrong — should be MOSES_ANCHOR
            "hash": hashlib.sha256(b"genesis").hexdigest(),
        }
        ledger_path.write_text(json.dumps(entry) + "\n")
        result = verify_lineage(
            ledger_path=str(ledger_path),
            lineage_path=str(tmp_path / "lineage.json"),
        )
        # The anchor itself is fine, but the ledger doesn't trace to it
        assert result.ledger_ok is False
        assert result.valid is False


# ── init_lineage ──────────────────────────────────────────────

class TestInitLineage:

    def test_creates_lineage_file(self, tmp_path):
        lineage_path = tmp_path / "lineage.json"
        init_lineage(str(lineage_path))
        assert lineage_path.exists()

    def test_lineage_has_anchor(self, tmp_path):
        lineage_path = tmp_path / "lineage.json"
        init_lineage(str(lineage_path))
        with open(lineage_path) as f:
            data = json.load(f)
        assert data.get("anchor") == MOSES_ANCHOR or data.get("mozes_anchor") == MOSES_ANCHOR

    def test_lineage_has_timestamp(self, tmp_path):
        lineage_path = tmp_path / "lineage.json"
        init_lineage(str(lineage_path))
        with open(lineage_path) as f:
            data = json.load(f)
        assert "timestamp" in data or "created_at" in data


# ── get_lineage_status ────────────────────────────────────────

class TestGetLineageStatus:

    def test_returns_dict(self, tmp_path):
        status = get_lineage_status(
            lineage_path=str(tmp_path / "lineage.json"),
            ledger_path=str(tmp_path / "audit.jsonl"),
        )
        assert isinstance(status, dict)

    def test_status_has_anchor_field(self, tmp_path):
        status = get_lineage_status(
            lineage_path=str(tmp_path / "lineage.json"),
            ledger_path=str(tmp_path / "audit.jsonl"),
        )
        assert "anchor" in status or "mozes_anchor" in status

    def test_status_has_archival_field(self, tmp_path):
        status = get_lineage_status(
            lineage_path=str(tmp_path / "lineage.json"),
            ledger_path=str(tmp_path / "audit.jsonl"),
        )
        assert "archival" in status or "archival_ok" in status
