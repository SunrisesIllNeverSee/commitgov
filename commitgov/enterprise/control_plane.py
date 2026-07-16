"""SovereignControlPlane — Fabric becomes one tile inside MOSES world.

The atomic game-changer: protocol-level control plane where Fabric-style
governance is one district inside the MOSES sovereign economy.

© 2026 Ello Cello LLC. Patent Pending: Serial No. 63/877,177
"""

from dataclasses import dataclass, field
from typing import Optional

from commitgov.engine import GovernanceState
from commitgov.enterprise.omni_gateway import IntentConservingOmniGateway, ActionEnvelope
from commitgov.enterprise.trace import SelfPayingConstitutionalTrace


@dataclass
class MissionRequest:
    """A mission request to the control plane."""
    task: str
    agent_id: str = ""
    is_enterprise_internal: bool = False
    payload: dict = field(default_factory=dict)
    seed_doi: str = ""


class SovereignControlPlane:
    """
    Protocol-level control plane.

    Routes missions to either:
    - Fabric district (enterprise internal, Salesforce-style governance)
    - Sovereign district (cross-org, MOSES constitutional governance)
    """

    def __init__(
        self,
        governance: GovernanceState,
        omni_gateway: Optional[IntentConservingOmniGateway] = None,
        trace: Optional[SelfPayingConstitutionalTrace] = None,
    ):
        self.governance = governance
        self.gateway = omni_gateway or IntentConservingOmniGateway(governance)
        self.trace = trace or SelfPayingConstitutionalTrace()

    def route_mission(self, request: MissionRequest) -> dict:
        """
        Route a mission through the sovereign control plane.

        1. Create action envelope
        2. Enforce via omni-gateway (intent conservation)
        3. If allowed, emit self-paying trace
        """
        envelope = ActionEnvelope(
            seed_doi=request.seed_doi,
            action_type="mission",
            payload={"action": request.task, **request.payload},
            is_enterprise_internal=request.is_enterprise_internal,
        )

        decision = self.gateway.enforce(envelope)

        if decision["status"] == "allowed":
            trace_result = self.trace.emit(
                action=request.task,
                governance_state={
                    "mode": self.governance.mode,
                    "posture": self.governance.posture,
                    "role": self.governance.role,
                },
                commitment_delta=1.0 - decision.get("drift_score", 0) / 100 if "drift_score" in decision else 0.5,
                seed_doi=request.seed_doi,
            )
            return {
                "success": True,
                "route": decision["route"],
                "trace": trace_result,
                "royalty_issued": trace_result.get("royalty_issued", False),
            }

        return {
            "success": False,
            "route": None,
            "reason": decision.get("reason", "blocked"),
            "decision": decision,
        }

    def execute_mission(self, request: MissionRequest) -> dict:
        """Alias for route_mission — the public API."""
        return self.route_mission(request)
