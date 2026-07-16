"""MOSES Presence — nonce challenge/response for agent liveness.

Cryptographic proof that an agent is present and responsive.
Prevents replay attacks and stale agent sessions.

© 2026 Ello Cello LLC. All rights reserved.
Patent Pending: Serial No. 63/877,177
"""

import hashlib
import hmac
import os
import time
from dataclasses import dataclass
from typing import Optional


@dataclass
class PresenceChallenge:
    """A nonce challenge issued to an agent."""
    agent_id: str
    nonce: str
    timestamp: float
    expires_at: float
    ttl_seconds: int = 300  # 5 minute default


def generate_challenge(
    agent_id: str,
    ttl_seconds: int = 300,
) -> PresenceChallenge:
    """Generate a nonce challenge for an agent."""
    now = time.time()
    nonce = hashlib.sha256(
        f"{agent_id}:{now}:{os.urandom(16).hex()}".encode()
    ).hexdigest()
    return PresenceChallenge(
        agent_id=agent_id,
        nonce=nonce,
        timestamp=now,
        expires_at=now + ttl_seconds,
        ttl_seconds=ttl_seconds,
    )


def verify_response(
    challenge: PresenceChallenge,
    response: str,
    secret: str,
) -> dict:
    """
    Verify an agent's response to a presence challenge.

    The response should be HMAC-SHA256(secret, nonce).

    Returns: {"valid": bool, "reason": str}
    """
    # Check expiry
    if time.time() > challenge.expires_at:
        return {"valid": False, "reason": "Challenge expired"}

    # Compute expected response
    expected = hmac.new(
        secret.encode("utf-8"),
        challenge.nonce.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    if hmac.compare_digest(expected, response):
        return {"valid": True, "reason": "Response verified"}
    return {"valid": False, "reason": "Invalid response — secret mismatch or tampered nonce"}


def check_liveness(
    last_seen: Optional[float],
    threshold_seconds: int = 300,
) -> dict:
    """
    Check if an agent is alive based on last seen timestamp.

    Returns: {"alive": bool, "last_seen": float | None, "threshold": int}
    """
    if last_seen is None:
        return {"alive": False, "last_seen": None, "threshold": threshold_seconds}

    age = time.time() - last_seen
    alive = age < threshold_seconds
    return {
        "alive": alive,
        "last_seen": last_seen,
        "age_seconds": round(age, 1),
        "threshold": threshold_seconds,
    }
