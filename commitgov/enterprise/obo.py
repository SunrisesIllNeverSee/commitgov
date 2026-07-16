"""OBO Claims — OAuth2 On-Behalf-Of token exchange.

Propagates enterprise user context across agent chains.
Lightweight: stub that returns mock token if requests not installed.

© 2026 Ello Cello LLC. Patent Pending: Serial No. 63/877,177
"""

import json
import time
from dataclasses import dataclass, field
from typing import Optional

_REQUESTS_AVAILABLE = False
try:
    import requests
    _REQUESTS_AVAILABLE = True
except ImportError:
    pass


@dataclass
class OBOClaim:
    """An On-Behalf-Of claim carrying user context."""
    operator_id: str
    operator_sub: str
    scope: str
    audience: str
    token: str = ""
    expires_at: float = 0.0
    issued_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return {
            "operator_id": self.operator_id,
            "operator_sub": self.operator_sub,
            "scope": self.scope,
            "audience": self.audience,
            "token": self.token,
            "expires_at": self.expires_at,
            "issued_at": self.issued_at,
        }

    @property
    def expired(self) -> bool:
        return time.time() > self.expires_at if self.expires_at else False


def exchange_token(
    user_assertion: str,
    client_id: str,
    client_secret: str,
    token_endpoint: str,
    target_audience: str,
    scope: str = "api",
) -> dict:
    """
    Exchange a user assertion for an OBO token.

    Lightweight: returns mock token if requests not installed.
    """
    if not _REQUESTS_AVAILABLE:
        return {
            "token": "mock-obo-token",
            "expires_in": 3600,
            "source": "lightweight-fallback",
            "note": "requests not installed — full version needed for real token exchange",
        }

    try:
        resp = requests.post(
            token_endpoint,
            data={
                "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                "assertion": user_assertion,
                "client_id": client_id,
                "client_secret": client_secret,
                "scope": scope,
                "requested_token_use": "on_behalf_of",
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=15,
        )
        if resp.status_code == 200:
            data = resp.json()
            data["source"] = "obo-exchange"
            return data
        return {"error": f"HTTP {resp.status_code}: {resp.text}"}
    except Exception as e:
        return {"error": str(e)}


def create_claim(
    operator_id: str,
    operator_sub: str,
    scope: str,
    audience: str,
    token: str = "",
    expires_in: int = 3600,
) -> OBOClaim:
    """Create an OBO claim from exchange result."""
    return OBOClaim(
        operator_id=operator_id,
        operator_sub=operator_sub,
        scope=scope,
        audience=audience,
        token=token,
        expires_at=time.time() + expires_in,
    )
