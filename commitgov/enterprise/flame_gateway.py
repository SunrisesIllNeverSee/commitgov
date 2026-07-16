"""DynamicFlameGateway — runtime PEP/PDP that adapts posture based on risk.

Semantic Zero-Trust: every cross-system hop re-evaluates the Six Fold Flame
at runtime using live provenance. Delegation can no longer expand silently.

© 2026 Ello Cello LLC. Patent Pending: Serial No. 63/877,177
"""

from dataclasses import dataclass, field
from typing import Optional

from commitgov.engine import GovernanceState, check_action_permitted


@dataclass
class RiskSignal:
    """A risk signal that influences posture adaptation."""
    source: str
    risk_level: str  # LOW, MEDIUM, HIGH, CRITICAL
    detail: str = ""


class DynamicFlameGateway:
    """Runtime PEP/PDP that adapts posture based on risk signals."""

    def __init__(self, base_governance: GovernanceState):
        self.base = base_governance
        self._risk_signals: list[RiskSignal] = []

    def add_risk_signal(self, signal: RiskSignal):
        self._risk_signals.append(signal)

    def clear_signals(self):
        self._risk_signals = []

    def adapted_posture(self) -> str:
        """Determine posture based on accumulated risk signals."""
        if not self._risk_signals:
            return self.base.posture

        max_risk = max(
            self._risk_signals,
            key=lambda s: {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}.get(s.risk_level, 0),
        )

        risk_map = {
            "LOW": self.base.posture,
            "MEDIUM": "DEFENSE" if self.base.posture == "OFFENSE" else self.base.posture,
            "HIGH": "DEFENSE",
            "CRITICAL": "SCOUT",  # lockdown
        }
        return risk_map.get(max_risk.risk_level, self.base.posture)

    def enforce(self, action: str, context: dict = None) -> dict:
        """
        Evaluate an action against the adapted governance state.

        Returns: {"permitted": bool, "adapted_posture": str, "reason": str}
        """
        adapted = GovernanceState(
            mode=self.base.mode,
            posture=self.adapted_posture(),
            role=self.base.role,
        )
        result = check_action_permitted(action, adapted)
        result["adapted_posture"] = adapted.posture
        result["risk_signal_count"] = len(self._risk_signals)
        return result

    @property
    def risk_level(self) -> str:
        """Current overall risk level."""
        if not self._risk_signals:
            return "LOW"
        return max(
            self._risk_signals,
            key=lambda s: {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}.get(s.risk_level, 0),
        ).risk_level
