"""Tests for commitgov.signing — governance-gated HMAC signing.

TDD: tests define the contract for signing.py before implementation.
The signing function IS the governance function — no bypass path exists.
"""

import hashlib
import hmac
import json
import os
from pathlib import Path

import pytest
from commitgov.signing import (
    GovernanceBlock,
    sign_payload,
    verify_signature,
    signing_gate_status,
    sign_transaction,
)
from commitgov.engine import GovernanceState


# ── GovernanceBlock exception ─────────────────────────────────

class TestGovernanceBlock:

    def test_is_exception(self):
        assert issubclass(GovernanceBlock, Exception)

    def test_can_be_raised(self):
        with pytest.raises(GovernanceBlock):
            raise GovernanceBlock("blocked")


# ── sign_payload ──────────────────────────────────────────────

class TestSignPayload:

    def test_signs_payload_with_secret(self):
        result = sign_payload(
            payload="test payload",
            secret="my-secret-key",
            governance=GovernanceState(posture="OFFENSE"),
        )
        assert result["status"] == "SIGNED"
        assert "signature" in result
        assert len(result["signature"]) == 64

    def test_scout_blocks_signing(self):
        with pytest.raises(GovernanceBlock):
            sign_payload(
                payload="test payload",
                secret="my-secret-key",
                governance=GovernanceState(posture="SCOUT"),
            )

    def test_defense_blocks_without_confirm(self):
        with pytest.raises(GovernanceBlock):
            sign_payload(
                payload="test payload",
                secret="my-secret-key",
                governance=GovernanceState(posture="DEFENSE"),
                confirm=False,
            )

    def test_defense_signs_with_confirm(self):
        result = sign_payload(
            payload="test payload",
            secret="my-secret-key",
            governance=GovernanceState(posture="DEFENSE"),
            confirm=True,
        )
        assert result["status"] == "SIGNED"

    def test_offense_signs_directly(self):
        result = sign_payload(
            payload="test payload",
            secret="my-secret-key",
            governance=GovernanceState(posture="OFFENSE"),
        )
        assert result["status"] == "SIGNED"

    def test_signature_is_hmac_sha256(self):
        result = sign_payload(
            payload="test payload",
            secret="my-secret-key",
            governance=GovernanceState(posture="OFFENSE"),
        )
        expected = hmac.new(
            b"my-secret-key", b"test payload", hashlib.sha256
        ).hexdigest()
        assert result["signature"] == expected

    def test_payload_hash_included(self):
        result = sign_payload(
            payload="test payload",
            secret="secret",
            governance=GovernanceState(posture="OFFENSE"),
        )
        expected_hash = hashlib.sha256(b"test payload").hexdigest()
        assert result["payload_hash"] == expected_hash

    def test_governance_state_in_result(self):
        gs = GovernanceState(mode="High Security", posture="OFFENSE", role="Primary")
        result = sign_payload("payload", "secret", gs)
        assert "governance_state" in result
        assert result["governance_state"]["mode"] == "High Security"

    def test_different_payloads_different_signatures(self):
        r1 = sign_payload("payload1", "secret", GovernanceState(posture="OFFENSE"))
        r2 = sign_payload("payload2", "secret", GovernanceState(posture="OFFENSE"))
        assert r1["signature"] != r2["signature"]

    def test_different_secrets_different_signatures(self):
        r1 = sign_payload("payload", "secret1", GovernanceState(posture="OFFENSE"))
        r2 = sign_payload("payload", "secret2", GovernanceState(posture="OFFENSE"))
        assert r1["signature"] != r2["signature"]


# ── verify_signature ──────────────────────────────────────────

class TestVerifySignature:

    def test_valid_signature(self):
        signed = sign_payload("test", "secret", GovernanceState(posture="OFFENSE"))
        result = verify_signature(
            payload="test",
            signature=signed["signature"],
            secret="secret",
        )
        assert result["valid"] is True

    def test_invalid_signature(self):
        result = verify_signature(
            payload="test",
            signature="fake-signature",
            secret="secret",
        )
        assert result["valid"] is False

    def test_wrong_secret_invalid(self):
        signed = sign_payload("test", "secret1", GovernanceState(posture="OFFENSE"))
        result = verify_signature(
            payload="test",
            signature=signed["signature"],
            secret="secret2",
        )
        assert result["valid"] is False

    def test_wrong_payload_invalid(self):
        signed = sign_payload("test1", "secret", GovernanceState(posture="OFFENSE"))
        result = verify_signature(
            payload="test2",
            signature=signed["signature"],
            secret="secret",
        )
        assert result["valid"] is False


# ── signing_gate_status ───────────────────────────────────────

class TestSigningGateStatus:

    def test_scout_blocked(self):
        status = signing_gate_status(GovernanceState(posture="SCOUT"))
        assert status["gate"] == "BLOCKED"

    def test_defense_requires_confirm(self):
        status = signing_gate_status(GovernanceState(posture="DEFENSE"))
        assert status["gate"] == "REQUIRES_CONFIRM"

    def test_offense_open(self):
        status = signing_gate_status(GovernanceState(posture="OFFENSE"))
        assert status["gate"] == "OPEN"

    def test_status_has_posture_and_mode(self):
        gs = GovernanceState(mode="High Security", posture="OFFENSE")
        status = signing_gate_status(gs)
        assert status["posture"] == "OFFENSE"
        assert status["mode"] == "High Security"


# ── sign_transaction (full flow with audit) ───────────────────

class TestSignTransaction:

    def test_signs_and_audits(self, tmp_path):
        result = sign_transaction(
            payload="transaction data",
            secret="my-secret",
            agent="drep1",
            governance=GovernanceState(posture="OFFENSE"),
            ledger_path=str(tmp_path / "audit.jsonl"),
        )
        assert result["status"] == "SIGNED"
        assert "signature" in result
        assert "audit_ref" in result or "audit_warning" in result

    def test_scout_blocks_transaction(self, tmp_path):
        with pytest.raises(GovernanceBlock):
            sign_transaction(
                payload="transaction data",
                secret="my-secret",
                agent="drep1",
                governance=GovernanceState(posture="SCOUT"),
                ledger_path=str(tmp_path / "audit.jsonl"),
            )

    def test_no_secret_raises_error(self, tmp_path):
        with pytest.raises((ValueError, GovernanceBlock)):
            sign_transaction(
                payload="transaction data",
                secret="",
                agent="drep1",
                governance=GovernanceState(posture="OFFENSE"),
                ledger_path=str(tmp_path / "audit.jsonl"),
            )
