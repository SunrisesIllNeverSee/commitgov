"""MOSES Patterns — ghost pattern registry + fingerprinting.

When commitment tokens leak, the pattern of leaked tokens is fingerprinted.
If two agents produce the same fingerprint, it's a structural flaw, not
extraction variance.

© 2026 Ello Cello LLC. All rights reserved.
Patent Pending: Serial No. 63/877,177
"""

import hashlib
import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


def pattern_fingerprint(leaked_tokens: list[str]) -> str:
    """
    SHA-256 fingerprint of sorted leaked tokens.
    Order-independent — same tokens in different order = same fingerprint.
    """
    return hashlib.sha256(
        json.dumps(sorted(leaked_tokens), separators=(",", ":")).encode()
    ).hexdigest()


@dataclass
class GhostPattern:
    """A registered ghost token pattern from an agent."""
    fingerprint: str
    leaked_tokens: list[str]
    agent: str
    cascade_risk: str
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "fingerprint": self.fingerprint,
            "leaked_tokens": self.leaked_tokens,
            "agent": self.agent,
            "cascade_risk": self.cascade_risk,
            "timestamp": self.timestamp,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "GhostPattern":
        return cls(
            fingerprint=d["fingerprint"],
            leaked_tokens=d["leaked_tokens"],
            agent=d["agent"],
            cascade_risk=d["cascade_risk"],
            timestamp=d.get("timestamp", ""),
        )


class GhostPatternRegistry:
    """Registry of ghost patterns across agents."""

    def __init__(self, path: str = None):
        if path is None:
            path = os.path.expanduser("~/.openclaw/governance/patterns.json")
        self._path = path
        self.patterns: list[GhostPattern] = []
        self._load()

    def _load(self):
        if not os.path.exists(self._path):
            self.patterns = []
            return
        with open(self._path) as f:
            data = json.load(f)
        self.patterns = [GhostPattern.from_dict(d) for d in data]

    def _save(self):
        os.makedirs(os.path.dirname(self._path) or ".", exist_ok=True)
        with open(self._path, "w") as f:
            json.dump([p.to_dict() for p in self.patterns], f, indent=2)

    def register(
        self,
        fingerprint: str,
        leaked_tokens: list[str],
        agent: str,
        cascade_risk: str,
    ):
        """Register a new ghost pattern."""
        pattern = GhostPattern(
            fingerprint=fingerprint,
            leaked_tokens=leaked_tokens,
            agent=agent,
            cascade_risk=cascade_risk,
        )
        self.patterns.append(pattern)
        self._save()

    def find_by_fingerprint(self, fingerprint: str) -> list[GhostPattern]:
        """Find all patterns matching a fingerprint."""
        return [p for p in self.patterns if p.fingerprint == fingerprint]


def is_structural_flaw(registry: GhostPatternRegistry, fingerprint: str) -> bool:
    """
    Determine if a fingerprint represents a structural flaw.

    Same fingerprint across 2+ agents = structural flaw (not extraction variance).
    """
    matches = registry.find_by_fingerprint(fingerprint)
    agents = {p.agent for p in matches}
    return len(agents) >= 2
