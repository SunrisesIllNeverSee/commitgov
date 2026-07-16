"""IntentConservingOmniGateway — Semantic Zero-Trust at protocol scale.

Atomic Game Changer #2: Every cross-system hop re-evaluates the full
constitutional intent. Delegation can no longer expand silently.

© 2026 Ello Cello LLC. Patent Pending: Serial No. 63/877,177
"""

from dataclasses import dataclass, field
from typing import Optional

from commitgov.engine import GovernanceState, check_action_permitted
from commitgov.commitment import evaluate_commitment
from commitgov.enterprise.flame_gateway import DynamicFlameGateway
from commitgov.enterprise.policy_bundle import PolicyBundle


@dataclass
class ActionEnvelope:
    """An action request envelope for the omni-gateway."""
    seed_doi: str = ""
    action_type: str = ""
    payload: dict = field(default_factory=dict)
    mission_envelope: Optional[dict] = None
    obo_claims: Optional[dict] = None
    is_enterprise_internal: bool = False


class IntentConservingOmniGateway:
    """Protocol-level gateway enforcing semantic intent conservation across vendors."""

    def __init__(
        self,
        governance: GovernanceState,
        flame_gateway: Optional[DynamicFlameGateway] = None,
        policy_bundle: Optional[PolicyBundle] = None,
    ):
        self.governance = governance
        self.flame_gateway = flame_gateway or DynamicFlameGateway(governance)
        self.policy_bundle = policy_bundle

    def enforce(self, envelope: ActionEnvelope) -> dict:
        """
        Evaluate an action through the full omni-gateway.

        1. Run enterprise policies (if configured)
        2. Constitutional re-evaluation (Flame + commitment)
        3. Sovereign routing decision

        Returns: {"status": "allowed" | "blocked", "route": str, ...}
        """
        # 1. Enterprise policies
        if self.policy_bundle:
            policy_result = self.policy_bundle.evaluate(envelope.payload)
            if not policy_result["all_passed"]:
                return {
                    "status": "blocked",
                    "reason": "enterprise_policy_failed",
                    "policy_results": policy_result["results"],
                }

        # 2. Constitutional re-evaluation via flame gateway
        action_desc = envelope.payload.get("action", envelope.action_type)
        gov_result = self.flame_gateway.enforce(action_desc, envelope.payload)
        if not gov_result["permitted"]:
            return {
                "status": "blocked",
                "reason": "intent_conservation_failed",
                "governance_result": gov_result,
            }

        # 3. Commitment conservation check
        commit_eval = evaluate_commitment(
            action_desc,
            history=envelope.payload.get("history", []),
        )
        if commit_eval["verdict"] == "BLOCKED":
            return {
                "status": "blocked",
                "reason": "commitment_drift",
                "drift_score": commit_eval["drift"],
            }

        # 4. Sovereign routing decision
        route = "fabric" if envelope.is_enterprise_internal else "sovereign"
        return {
            "status": "allowed",
            "route": route,
            "seed_doi": envelope.seed_doi,
            "adapted_posture": gov_result.get("adapted_posture"),
            "royalty_obligation": commit_eval["drift"] < 0.05,  # high commitment = royalty
        }
