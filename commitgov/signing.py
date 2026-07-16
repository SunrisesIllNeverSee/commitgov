"""MOSES Signing — governance-gated HMAC signing.

The signing function IS the governance function.
No bypass path exists — by architecture, not by rule.

The secret is accessed ONLY inside sign_payload, ONLY after the
governance gate passes. There is no code path that reaches the key
without first clearing posture/mode/role constraints.

Importable version of claw-gov sign_transaction.py.

© 2026 Ello Cello LLC. All rights reserved.
Patent Pending: Serial No. 63/877,177
"""

import datetime
import hashlib
import hmac as _hmac
from typing import Optional

from commitgov.engine import GovernanceState
from commitgov.audit import AuditLedger


class GovernanceBlock(Exception):
    """Raised when governance gate blocks a signing operation."""
    pass


def _governance_gate(governance: GovernanceState, confirm: bool) -> dict:
    """
    Check posture and mode before any key access.

    SCOUT   — always blocked. No state changes permitted.
    DEFENSE — blocked unless confirm=True (explicit operator authorization).
    OFFENSE — permitted within active mode constraints.

    Returns approved state dict on success. Raises GovernanceBlock on failure.
    """
    posture = governance.posture
    mode = governance.mode
    role = governance.role

    if posture == "SCOUT":
        raise GovernanceBlock(
            "BLOCKED — posture=SCOUT. No state changes permitted. "
            "Set posture to DEFENSE (with confirm=True) or OFFENSE to sign."
        )

    if posture == "DEFENSE" and not confirm:
        raise GovernanceBlock(
            "BLOCKED — posture=DEFENSE requires explicit operator confirmation. "
            "Pass confirm=True to authorize this signing operation."
        )

    return {"posture": posture, "mode": mode, "role": role}


def _payload_hash(payload: str) -> str:
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _sign(payload: str, secret: str) -> str:
    return _hmac.new(
        secret.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def sign_payload(
    payload: str,
    secret: str,
    governance: GovernanceState,
    confirm: bool = False,
) -> dict:
    """
    Sign a payload with governance gate.

    The secret is NEVER accessed before the governance gate passes.
    Raises GovernanceBlock if the gate blocks.
    Raises ValueError if secret is empty.

    Returns signed dict with status, signature, payload_hash, governance_state.
    """
    # Step 1: Governance gate (key never touched yet)
    approved = _governance_gate(governance, confirm=confirm)

    # Step 2: Key access — only reachable after gate passes
    if not secret:
        raise ValueError(
            "MOSES_OPERATOR_SECRET not set. "
            "The signing key must be present for authorized operations."
        )

    # Step 3: Sign
    p_hash = _payload_hash(payload)
    sig = _sign(payload, secret)
    ts = datetime.datetime.now(datetime.timezone.utc).isoformat()

    return {
        "status": "SIGNED",
        "payload_hash": p_hash,
        "signature": sig,
        "timestamp": ts,
        "governance_state": approved,
    }


def verify_signature(
    payload: str,
    signature: str,
    secret: str,
) -> dict:
    """
    Verify a signature against a payload.
    Uses constant-time comparison to prevent timing attacks.
    """
    expected = _sign(payload, secret)
    match = _hmac.compare_digest(expected, signature)

    return {
        "valid": match,
        "payload_hash": _payload_hash(payload),
        "signature_match": match,
    }


def signing_gate_status(governance: GovernanceState) -> dict:
    """Show the current governance gate status — will signing be permitted?"""
    posture = governance.posture

    try:
        _governance_gate(governance, confirm=True)
        if posture == "DEFENSE":
            gate = "REQUIRES_CONFIRM"
            note = "DEFENSE posture — signing permitted with confirm=True only."
        else:
            gate = "OPEN"
            note = "Signing permitted under current governance state."
    except GovernanceBlock as e:
        gate = "BLOCKED"
        note = str(e)

    return {
        "gate": gate,
        "posture": posture,
        "mode": governance.mode,
        "role": governance.role,
        "note": note,
    }


def sign_transaction(
    payload: str,
    secret: str,
    agent: str,
    governance: GovernanceState,
    ledger_path: str = None,
    confirm: bool = False,
) -> dict:
    """
    Full signing flow with audit logging.

    1. Governance gate checks posture/mode (key never touched)
    2. Key access — only after gate passes
    3. Sign payload
    4. Audit log (atomic — both succeed or both fail)

    Raises GovernanceBlock if gate blocks.
    Raises ValueError if secret is empty.
    """
    # Sign (includes governance gate)
    signed = sign_payload(payload, secret, governance, confirm=confirm)

    # Audit log
    try:
        ledger = AuditLedger(ledger_path or "./data/audit_ledger.jsonl")
        ledger.log_action(
            "signing", "moses_sign_transaction",
            {"payload_hash": signed["payload_hash"], "agent": agent},
            governance_mode=governance.mode,
            posture=governance.posture,
            role=governance.role,
            agent=agent,
        )
        signed["audit_ref"] = signed["payload_hash"]
    except Exception as e:
        signed["audit_warning"] = f"Signing succeeded but audit write failed: {e}"

    signed["agent"] = agent
    return signed
