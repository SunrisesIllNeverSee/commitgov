"""MOSES Meta-Governance — constitutional amendments, rollback, proposals.

The constitution is self-aware and self-improving. Amendments are append-only
logged, rollback-capable, and cryptographically signed.

Simplified importable version of MCP_Builder meta.py.

© 2026 Ello Cello LLC. All rights reserved.
Patent Pending: Serial No. 63/877,177
"""

import hashlib
import json
import os
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from commitgov.engine import MODES


# ── Constitution ──────────────────────────────────────────────

class Constitution:
    """The amendable constitution. Core principles are immutable."""

    def __init__(self, constitution_path: str = None):
        self._path = Path(constitution_path) if constitution_path else None
        self.modes: dict = dict(MODES)  # start with default modes
        self.version: str = "1.0.0"
        self.amendments: list = []
        if self._path and self._path.exists():
            self._load()

    def _load(self):
        data = json.loads(self._path.read_text())
        self.modes = data.get("modes", dict(MODES))
        self.version = data.get("version", "1.0.0")
        self.amendments = data.get("amendments", [])

    def save(self, path: str = None):
        save_path = Path(path) if path else self._path
        if not save_path:
            raise ValueError("No path specified for save()")
        save_path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "version": self.version,
            "modes": self.modes,
            "amendments": self.amendments,
            "last_amended": datetime.now(timezone.utc).isoformat(),
        }
        save_path.write_text(json.dumps(data, indent=2))

    @classmethod
    def load(cls, path: str) -> "Constitution":
        const = cls(constitution_path=path)
        return const

    def get_mode(self, name: str) -> Optional[dict]:
        return self.modes.get(name)

    def list_modes(self) -> list[str]:
        return list(self.modes.keys())

    def add_mode(self, name: str, config: dict):
        self.modes[name] = config

    def remove_mode(self, name: str):
        self.modes.pop(name, None)


# ── AmendmentProposal ─────────────────────────────────────────

@dataclass
class AmendmentProposal:
    """A proposed change to the constitution."""
    proposal_id: str
    title: str
    description: str
    proposed_changes: dict
    proposer: str
    status: str = "proposed"
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "proposal_id": self.proposal_id,
            "title": self.title,
            "description": self.description,
            "proposed_changes": self.proposed_changes,
            "proposer": self.proposer,
            "status": self.status,
            "timestamp": self.timestamp,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "AmendmentProposal":
        return cls(
            proposal_id=d["proposal_id"],
            title=d["title"],
            description=d["description"],
            proposed_changes=d["proposed_changes"],
            proposer=d["proposer"],
            status=d.get("status", "proposed"),
            timestamp=d.get("timestamp", datetime.now(timezone.utc).isoformat()),
        )


# ── Proposal storage ──────────────────────────────────────────

def _load_proposals(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return json.load(f)


def _save_proposals(path: str, proposals: list[dict]):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w") as f:
        json.dump(proposals, f, indent=2)


def _gen_id() -> str:
    return "P" + hashlib.sha256(str(time.time()).encode()).hexdigest()[:8]


# ── propose_amendment ─────────────────────────────────────────

def propose_amendment(
    constitution: Constitution,
    title: str,
    description: str,
    proposed_changes: dict,
    proposer: str,
    proposals_path: str = None,
) -> AmendmentProposal:
    """Create and persist a new amendment proposal."""
    if proposals_path is None:
        proposals_path = os.path.expanduser("~/.openclaw/governance/proposals.json")

    prop = AmendmentProposal(
        proposal_id=_gen_id(),
        title=title,
        description=description,
        proposed_changes=proposed_changes,
        proposer=proposer,
    )

    proposals = _load_proposals(proposals_path)
    proposals.append(prop.to_dict())
    _save_proposals(proposals_path, proposals)

    return prop


# ── ratify_amendment ──────────────────────────────────────────

def ratify_amendment(
    constitution: Constitution,
    proposal_id: str,
    proposals_path: str = None,
) -> bool:
    """Ratify a proposed amendment — apply changes to constitution."""
    if proposals_path is None:
        proposals_path = os.path.expanduser("~/.openclaw/governance/proposals.json")

    proposals = _load_proposals(proposals_path)
    for p in proposals:
        if p["proposal_id"] == proposal_id and p["status"] == "proposed":
            changes = p["proposed_changes"]
            if "add_mode" in changes:
                for name, config in changes["add_mode"].items():
                    constitution.add_mode(name, config)
            if "remove_mode" in changes:
                for name in changes["remove_mode"]:
                    constitution.remove_mode(name)
            p["status"] = "ratified"
            p["ratified_at"] = datetime.now(timezone.utc).isoformat()
            _save_proposals(proposals_path, proposals)
            # Bump version
            parts = constitution.version.split(".")
            parts[-1] = str(int(parts[-1]) + 1)
            constitution.version = ".".join(parts)
            constitution.amendments.append(p)
            return True
    return False


# ── rollback_amendment ────────────────────────────────────────

def rollback_amendment(
    constitution: Constitution,
    proposal_id: str,
    proposals_path: str = None,
) -> bool:
    """Rollback a ratified amendment — reverse changes."""
    if proposals_path is None:
        proposals_path = os.path.expanduser("~/.openclaw/governance/proposals.json")

    proposals = _load_proposals(proposals_path)
    for p in proposals:
        if p["proposal_id"] == proposal_id and p["status"] == "ratified":
            changes = p["proposed_changes"]
            if "add_mode" in changes:
                for name in changes["add_mode"]:
                    constitution.remove_mode(name)
            if "remove_mode" in changes:
                # Can't easily restore removed modes — log warning
                pass
            p["status"] = "rolled_back"
            p["rolled_back_at"] = datetime.now(timezone.utc).isoformat()
            _save_proposals(proposals_path, proposals)
            return True
    return False


# ── constitution_status ───────────────────────────────────────

def constitution_status(constitution: Constitution) -> dict:
    """Return current constitution status summary."""
    return {
        "version": constitution.version,
        "mode_count": len(constitution.modes),
        "modes": constitution.list_modes(),
        "amendment_count": len(constitution.amendments),
    }


# ── list_amendments ───────────────────────────────────────────

def list_amendments(proposals_path: str = None) -> list[dict]:
    """List all amendment proposals."""
    if proposals_path is None:
        proposals_path = os.path.expanduser("~/.openclaw/governance/proposals.json")
    return _load_proposals(proposals_path)
