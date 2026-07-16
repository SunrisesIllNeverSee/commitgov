"""SelfPayingConstitutionalTrace — OTel trace that auto-issues royalty obligations.

Atomic Game Changer #1: One trace = audit + contract + payment obligation.
Cognitive (Fabric replay) + Constitutional (Flame + delta) + Economic (royalty).

© 2026 Ello Cello LLC. Patent Pending: Serial No. 63/877,177
"""

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

from commitgov.enterprise.otel_tracing import OTelTracer, trace_governance_evaluation


@dataclass
class RoyaltyObligation:
    """A royalty obligation issued by a self-paying trace."""
    seed_doi: str
    commitment_delta: float
    amount: float
    beneficiaries: list = field(default_factory=list)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    trace_id: str = ""

    def to_dict(self) -> dict:
        return {
            "seed_doi": self.seed_doi,
            "commitment_delta": self.commitment_delta,
            "amount": self.amount,
            "beneficiaries": self.beneficiaries,
            "timestamp": self.timestamp,
            "trace_id": self.trace_id,
        }


class SelfPayingConstitutionalTrace:
    """Atomic primitive: One trace = audit + contract + payment obligation."""

    def __init__(
        self,
        royalty_threshold: float = 0.95,
        royalty_rate: float = 0.03,
        royalty_webhook_url: Optional[str] = None,
    ):
        self.royalty_threshold = royalty_threshold
        self.royalty_rate = royalty_rate
        self.royalty_webhook_url = royalty_webhook_url
        self._tracer = OTelTracer("moses-self-paying-trace")

    def emit(
        self,
        action: str,
        governance_state: dict,
        flame_results: Optional[dict] = None,
        commitment_delta: float = 0.0,
        seed_doi: str = "",
        beneficiaries: Optional[list] = None,
    ) -> dict:
        """
        Emit a self-paying constitutional trace.

        Returns: {"traced": bool, "royalty_issued": bool, "obligation": RoyaltyObligation | None}
        """
        # Trace the governance evaluation
        attrs = trace_governance_evaluation(
            self._tracer,
            action,
            governance_state,
            flame_results,
            commitment_delta,
            seed_doi,
        )

        # Check if royalty obligation should be issued
        royalty_issued = commitment_delta > self.royalty_threshold
        obligation = None

        if royalty_issued:
            obligation = RoyaltyObligation(
                seed_doi=seed_doi,
                commitment_delta=commitment_delta,
                amount=round(commitment_delta * self.royalty_rate, 4),
                beneficiaries=beneficiaries or [],
                trace_id=attrs.get("moses.timestamp", ""),
            )

            # Fire webhook if configured
            if self.royalty_webhook_url:
                self._fire_webhook(obligation)

        return {
            "traced": True,
            "royalty_issued": royalty_issued,
            "obligation": obligation.to_dict() if obligation else None,
            "trace_attrs": attrs,
        }

    def _fire_webhook(self, obligation: RoyaltyObligation):
        """Fire royalty obligation webhook (best-effort, non-blocking)."""
        try:
            import urllib.request
            payload = json.dumps(obligation.to_dict()).encode()
            req = urllib.request.Request(
                self.royalty_webhook_url,
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            urllib.request.urlopen(req, timeout=5)
        except Exception:
            pass  # non-blocking — webhook failure doesn't fail the trace
