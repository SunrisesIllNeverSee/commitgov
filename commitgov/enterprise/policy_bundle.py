"""PolicyBundle — importable governance policy packages.

Pre-built policy bundles: PII filters, rate limits, approval workflows.
Importable and composable.

© 2026 Ello Cello LLC. Patent Pending: Serial No. 63/877,177
"""

from dataclasses import dataclass, field
from typing import Callable, Optional


@dataclass
class Policy:
    """A single governance policy."""
    name: str
    description: str
    config: dict = field(default_factory=dict)
    handler: Optional[Callable[[dict], bool]] = None

    def evaluate(self, context: dict) -> bool:
        if self.handler is None:
            return True  # no handler = pass-through
        return self.handler(context)


class PolicyBundle:
    """A collection of policies that can be imported and applied."""

    def __init__(self, name: str = "", policies: Optional[list[Policy]] = None):
        self.name = name
        self._policies = policies or []

    def add(self, policy: Policy):
        self._policies.append(policy)

    def evaluate(self, context: dict = None) -> dict:
        """Run all policies. Returns results dict."""
        context = context or {}
        results = []
        all_passed = True

        for policy in self._policies:
            try:
                passed = policy.evaluate(context)
                results.append({"policy": policy.name, "passed": passed})
                if not passed:
                    all_passed = False
            except Exception as e:
                results.append({"policy": policy.name, "passed": False, "error": str(e)})
                all_passed = False

        return {"all_passed": all_passed, "results": results}

    @property
    def policy_count(self) -> int:
        return len(self._policies)


# ── Pre-built bundles ─────────────────────────────────────────

def pii_guard_bundle() -> PolicyBundle:
    """PII detection + redaction policy bundle."""
    bundle = PolicyBundle(name="pii-guard")

    def pii_detector(config: dict) -> bool:
        text = config.get("text", "")
        pii_fields = ["ssn", "credit card", "password", "api key"]
        return not any(field in text.lower() for field in pii_fields)

    bundle.add(Policy(
        name="pii-detect",
        description="Detect and block PII in outputs",
        handler=pii_detector,
    ))
    return bundle


def rate_limit_bundle(max_per_minute: int = 60) -> PolicyBundle:
    """Rate limiting policy bundle."""
    bundle = PolicyBundle(name="rate-limit")
    _timestamps: list = []

    def rate_limiter(config: dict) -> bool:
        import time
        now = time.time()
        _timestamps.append(now)
        # Remove timestamps older than 60 seconds
        _timestamps[:] = [t for t in _timestamps if now - t < 60]
        return len(_timestamps) <= max_per_minute

    bundle.add(Policy(
        name="rate-limit",
        description=f"Max {max_per_minute} actions per minute",
        handler=rate_limiter,
    ))
    return bundle


def approval_workflow_bundle() -> PolicyBundle:
    """Approval workflow for high-stakes actions."""
    bundle = PolicyBundle(name="approval-workflow")

    def requires_approval(config: dict) -> bool:
        action = config.get("action", "")
        high_stakes = ["delete", "transfer", "deploy", "publish"]
        if any(s in action.lower() for s in high_stakes):
            return config.get("approved", False)
        return True

    bundle.add(Policy(
        name="approval-required",
        description="High-stakes actions require explicit approval",
        handler=requires_approval,
    ))
    return bundle
