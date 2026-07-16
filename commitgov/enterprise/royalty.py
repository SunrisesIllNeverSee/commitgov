"""RoyaltyObligation — webhook that fires when commitment_delta > threshold.

Backward-flowing royalty via provenance. Fires when high-commitment
actions are detected, triggering payment to upstream contributors.

© 2026 Ello Cello LLC. Patent Pending: Serial No. 63/877,177
"""

import json
import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

_REQUESTS_AVAILABLE = False
try:
    import requests
    _REQUESTS_AVAILABLE = True
except ImportError:
    pass


@dataclass
class RoyaltyEvent:
    """A royalty obligation event."""
    event_id: str
    seed_doi: str
    commitment_delta: float
    amount: float
    beneficiaries: list = field(default_factory=list)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id,
            "seed_doi": self.seed_doi,
            "commitment_delta": self.commitment_delta,
            "amount": self.amount,
            "beneficiaries": self.beneficiaries,
            "timestamp": self.timestamp,
        }


class RoyaltyWebhook:
    """Webhook that fires royalty obligations to a treasury endpoint."""

    def __init__(
        self,
        webhook_url: str = "",
        threshold: float = 0.95,
        rate: float = 0.03,
    ):
        self.webhook_url = webhook_url
        self.threshold = threshold
        self.rate = rate
        self.available = _REQUESTS_AVAILABLE and bool(webhook_url)

    def should_fire(self, commitment_delta: float) -> bool:
        """Check if royalty obligation should fire."""
        return commitment_delta > self.threshold

    def fire(self, event: RoyaltyEvent) -> dict:
        """Fire the royalty webhook."""
        if not self.available:
            return {"skipped": True, "reason": "requests not installed or no URL — full version needed"}

        try:
            resp = requests.post(
                self.webhook_url,
                json=event.to_dict(),
                headers={"Content-Type": "application/json"},
                timeout=10,
            )
            return {"success": resp.status_code == 200, "status_code": resp.status_code}
        except Exception as e:
            return {"error": str(e)}

    def evaluate_and_fire(
        self,
        seed_doi: str,
        commitment_delta: float,
        beneficiaries: Optional[list] = None,
    ) -> dict:
        """Check threshold and fire if needed."""
        if not self.should_fire(commitment_delta):
            return {"fired": False, "reason": f"commitment_delta {commitment_delta} below threshold {self.threshold}"}

        event = RoyaltyEvent(
            event_id=hashlib.sha256(f"{seed_doi}{commitment_delta}".encode()).hexdigest()[:16],
            seed_doi=seed_doi,
            commitment_delta=commitment_delta,
            amount=round(commitment_delta * self.rate, 4),
            beneficiaries=beneficiaries or [],
        )

        result = self.fire(event)
        result["fired"] = True
        result["event"] = event.to_dict()
        return result
