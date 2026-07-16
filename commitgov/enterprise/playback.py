"""ProvenanceAwareSessionPlayback — replay UI endpoint.

Reconstructs governed sessions with full provenance, constitutional "why",
and economic flow. Feeds to visualizer (Cytoscape.js, etc.).

© 2026 Ello Cello LLC. Patent Pending: Serial No. 63/877,177
"""

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


@dataclass
class ReplayStep:
    """A single step in a session replay."""
    timestamp: str
    action: str
    flame_results: dict = field(default_factory=dict)
    commitment_delta: float = 0.0
    royalty_obligation: bool = False
    beneficiaries: list = field(default_factory=list)
    agent_id: str = ""

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp,
            "action": self.action,
            "flame_results": self.flame_results,
            "commitment_delta": self.commitment_delta,
            "royalty_obligation": self.royalty_obligation,
            "beneficiaries": self.beneficiaries,
            "agent_id": self.agent_id,
        }


class SessionPlayback:
    """Reconstructs governed sessions for provenance-aware playback."""

    def __init__(self):
        self._steps: list[ReplayStep] = []

    def add_step(self, step: ReplayStep):
        self._steps.append(step)

    def replay(self, seed_doi: Optional[str] = None) -> dict:
        """
        Generate replay data for visualization.

        Returns: {"timeline": [...], "constitutional_why": [...], "economic_flow": [...]}
        """
        steps = sorted(self._steps, key=lambda s: s.timestamp)

        timeline = [s.to_dict() for s in steps]
        constitutional_why = [
            {
                "action": s.action,
                "flame_results": s.flame_results,
                "commitment_delta": s.commitment_delta,
            }
            for s in steps
        ]
        economic_flow = [
            {
                "action": s.action,
                "royalty_obligation": s.royalty_obligation,
                "beneficiaries": s.beneficiaries,
            }
            for s in steps
        ]

        return {
            "timeline": timeline,
            "constitutional_why": constitutional_why,
            "economic_flow": economic_flow,
            "step_count": len(steps),
        }

    def load_from_ledger(self, ledger_path: str) -> int:
        """Load replay steps from an audit ledger JSONL file."""
        count = 0
        try:
            with open(ledger_path) as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    entry = json.loads(line)
                    step = ReplayStep(
                        timestamp=entry.get("iso_time", ""),
                        action=entry.get("action", ""),
                        flame_results=entry.get("detail", {}).get("flame_results", {}),
                        commitment_delta=entry.get("detail", {}).get("commitment_delta", 0.0),
                        royalty_obligation=entry.get("detail", {}).get("royalty_obligation", False),
                        beneficiaries=entry.get("detail", {}).get("beneficiaries", []),
                        agent_id=entry.get("agent", ""),
                    )
                    self.add_step(step)
                    count += 1
        except FileNotFoundError:
            pass
        return count

    @property
    def step_count(self) -> int:
        return len(self._steps)

    def clear(self):
        self._steps = []
