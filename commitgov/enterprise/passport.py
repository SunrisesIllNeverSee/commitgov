"""ConstitutionalCognitivePassport — OTel span carrying reasoning + Flame + provenance + royalty.

An OTel span that carries the full cognitive + constitutional + economic payload.
Enables provenance-aware session playback with constitutional "why" transparency.

© 2026 Ello Cello LLC. Patent Pending: Serial No. 63/877,177
"""

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

from commitgov.enterprise.otel_tracing import OTelTracer


@dataclass
class CognitivePassport:
    """A constitutional cognitive passport — the full payload of one governed action."""
    seed_doi: str = ""
    agent_id: str = ""
    action: str = ""
    reasoning_steps: list = field(default_factory=list)
    flame_results: dict = field(default_factory=dict)
    commitment_delta: float = 0.0
    royalty_obligation: bool = False
    royalty_amount: float = 0.0
    operator_context: str = ""
    governance_state: dict = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "seed_doi": self.seed_doi,
            "agent_id": self.agent_id,
            "action": self.action,
            "reasoning_steps": self.reasoning_steps,
            "flame_results": self.flame_results,
            "commitment_delta": self.commitment_delta,
            "royalty_obligation": self.royalty_obligation,
            "royalty_amount": self.royalty_amount,
            "operator_context": self.operator_context,
            "governance_state": self.governance_state,
            "timestamp": self.timestamp,
        }

    def to_otel_attributes(self) -> dict:
        """Convert to OTel span attributes."""
        return {
            "moses.seed_doi": self.seed_doi,
            "moses.agent_id": self.agent_id,
            "moses.action": self.action,
            "moses.reasoning": json.dumps(self.reasoning_steps),
            "moses.flame_results": json.dumps(self.flame_results),
            "moses.commitment_delta": self.commitment_delta,
            "moses.royalty_obligation": self.royalty_obligation,
            "moses.royalty_amount": self.royalty_amount,
            "moses.operator_context": self.operator_context,
        }


def emit_passport(
    tracer: OTelTracer,
    passport: CognitivePassport,
) -> dict:
    """
    Emit a cognitive passport as an OTel span.

    Returns the attributes dict (useful for testing in lightweight mode).
    """
    attrs = passport.to_otel_attributes()
    with tracer.start_span("constitutional_cognitive_passport") as span:
        for k, v in attrs.items():
            try:
                span.set_attribute(k, v)
            except Exception:
                pass
    return attrs


def create_passport(
    action: str,
    governance_state: dict,
    flame_results: Optional[dict] = None,
    commitment_delta: float = 0.0,
    seed_doi: str = "",
    agent_id: str = "",
    reasoning_steps: Optional[list] = None,
    operator_context: str = "",
    royalty_rate: float = 0.03,
) -> CognitivePassport:
    """Create a cognitive passport from governance evaluation results."""
    royalty_obligation = commitment_delta > 0.95
    return CognitivePassport(
        seed_doi=seed_doi,
        agent_id=agent_id,
        action=action,
        reasoning_steps=reasoning_steps or [],
        flame_results=flame_results or {},
        commitment_delta=commitment_delta,
        royalty_obligation=royalty_obligation,
        royalty_amount=round(commitment_delta * royalty_rate, 4) if royalty_obligation else 0.0,
        operator_context=operator_context,
        governance_state=governance_state,
    )
