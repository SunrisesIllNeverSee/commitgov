"""MOSES Handshake — inter-agent envelope pack/unpack/verify.

Agents communicate via signed envelopes. The envelope carries:
  - from_agent / to_agent identity
  - payload (the message)
  - governance_state (mode/posture/role at time of sending)
  - HMAC-SHA256 signature (prevents tampering and impersonation)

© 2026 Ello Cello LLC. All rights reserved.
Patent Pending: Serial No. 63/877,177
"""

import hashlib
import hmac
import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


@dataclass
class AgentEnvelope:
    """A signed inter-agent message envelope."""
    from_agent: str
    to_agent: str
    payload: dict
    governance_state: dict
    envelope_id: str = field(default_factory=lambda: hashlib.sha256(os.urandom(16)).hexdigest()[:16])
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "envelope_id": self.envelope_id,
            "from_agent": self.from_agent,
            "to_agent": self.to_agent,
            "payload": self.payload,
            "governance_state": self.governance_state,
            "timestamp": self.timestamp,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "AgentEnvelope":
        return cls(
            from_agent=d["from_agent"],
            to_agent=d["to_agent"],
            payload=d["payload"],
            governance_state=d["governance_state"],
            envelope_id=d.get("envelope_id", ""),
            timestamp=d.get("timestamp", ""),
        )


def _sign(data: str, secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), data.encode("utf-8"), hashlib.sha256).hexdigest()


def pack_envelope(envelope: AgentEnvelope, secret: str) -> bytes:
    """
    Pack an envelope into signed bytes for transmission.

    Returns JSON bytes with envelope + signature.
    """
    env_json = json.dumps(envelope.to_dict(), sort_keys=True)
    signature = _sign(env_json, secret)
    packed = json.dumps({
        "envelope": envelope.to_dict(),
        "signature": signature,
    }, sort_keys=True)
    return packed.encode("utf-8")


def unpack_envelope(packed: bytes, secret: str) -> AgentEnvelope:
    """
    Unpack and verify a signed envelope.

    Raises ValueError if signature is invalid or data is tampered.
    """
    try:
        data = json.loads(packed.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ValueError(f"Failed to parse packed data: {e}")

    envelope_dict = data.get("envelope")
    signature = data.get("signature")

    if not envelope_dict or not signature:
        raise ValueError("Missing envelope or signature in packed data")

    # Verify signature
    env_json = json.dumps(envelope_dict, sort_keys=True)
    expected_sig = _sign(env_json, secret)

    if not hmac.compare_digest(expected_sig, signature):
        raise ValueError("Signature verification failed — wrong secret or tampered data")

    return AgentEnvelope.from_dict(envelope_dict)


def verify_envelope(packed: bytes, secret: str) -> dict:
    """
    Verify a packed envelope without fully unpacking.
    Returns dict with valid flag + metadata.
    """
    try:
        data = json.loads(packed.decode("utf-8"))
        envelope_dict = data.get("envelope", {})
        signature = data.get("signature", "")

        env_json = json.dumps(envelope_dict, sort_keys=True)
        expected_sig = _sign(env_json, secret)

        valid = hmac.compare_digest(expected_sig, signature)

        return {
            "valid": valid,
            "from_agent": envelope_dict.get("from_agent"),
            "to_agent": envelope_dict.get("to_agent"),
            "envelope_id": envelope_dict.get("envelope_id"),
        }
    except Exception as e:
        return {"valid": False, "error": str(e)}
