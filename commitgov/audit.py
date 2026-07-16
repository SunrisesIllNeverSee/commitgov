"""MOSES Audit Spine — SHA-256 hashing + append-only governance ledger.

Every governed action is logged. Every log entry is hashed.
The chain is append-only. Nothing is deleted. Nothing is modified.

Merges MCP_Builder audit.py + claw-gov Isnad fields (input_hash, source_id).

© 2026 Ello Cello LLC. All rights reserved.
Patent Pending: Serial No. 63/877,177
"""

import hashlib
import json
import time
from pathlib import Path
from typing import Optional


class AuditLedger:
    """Append-only governance audit trail with integrity hashing."""

    def __init__(self, ledger_path: str = "./data/audit_ledger.jsonl"):
        self._path = Path(ledger_path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        # Touch the file so it exists even before any entries are logged
        if not self._path.exists():
            self._path.touch()
        self._entries: list[dict] = []
        self._last_hash: str = "0" * 64  # genesis hash
        self._load()

    def _load(self):
        """Load existing ledger from disk."""
        if not self._path.exists():
            return
        with open(self._path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                    self._entries.append(entry)
                    self._last_hash = entry.get("hash", self._last_hash)
                except json.JSONDecodeError:
                    continue

    def _save_entry(self, entry: dict):
        """Append single entry to ledger file."""
        with open(self._path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def log_action(
        self,
        component: str,
        action: str,
        detail: dict,
        governance_mode: str = "",
        posture: str = "",
        role: str = "",
        agent: str = "",
        input_hash: Optional[str] = None,
        source_id: Optional[str] = None,
        outcome: str = "PASS",
    ) -> dict:
        """
        Log a governed action to the audit trail.

        Args:
            component: Which system component (governance, mcp, store, vault, sequence)
            action: What happened (action_permitted, action_blocked, message_sent, etc.)
            detail: Action-specific data
            governance_mode: Active governance mode at time of action
            posture: Active posture at time of action
            role: Agent's role at time of action
            agent: Agent identity
            input_hash: Isnad Layer 0 — SHA-256 of raw input signal (provenance)
            source_id: Isnad Layer 2 — source session/agent identifier
            outcome: PASS / FAIL / BLOCKED / DECLINED / GHOST-FLAG (for resilience report)

        Returns:
            The complete audit entry with hash.
        """
        entry = {
            "id": len(self._entries),
            "timestamp": time.time(),
            "iso_time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "component": component,
            "action": action,
            "outcome": outcome,
            "agent": agent,
            "governance": {
                "mode": governance_mode,
                "posture": posture,
                "role": role,
            },
            "detail": detail,
            "previous_hash": self._last_hash,
        }

        # Isnad fields (from claw-gov) — part of the hash input for tamper-evidence
        if input_hash is not None:
            entry["input_hash"] = input_hash
        if source_id is not None:
            entry["source_id"] = source_id

        # Hash includes previous hash → creates chain
        entry["hash"] = self._hash_entry(entry)
        self._last_hash = entry["hash"]
        self._entries.append(entry)
        self._save_entry(entry)

        return entry

    def _hash_entry(self, entry: dict) -> str:
        """SHA-256 hash of an audit entry. Deterministic serialization."""
        # Exclude the hash field itself from the hash input
        hashable = {k: v for k, v in entry.items() if k != "hash"}
        payload = json.dumps(hashable, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def get_recent(self, n: int = 20) -> list[dict]:
        """Return the last N audit entries."""
        return self._entries[-n:]

    def get_since(self, entry_id: int) -> list[dict]:
        """Return entries after a given ID."""
        return [e for e in self._entries if e["id"] > entry_id]

    def get_by_agent(self, agent: str, n: int = 20) -> list[dict]:
        """Return recent entries for a specific agent."""
        agent_entries = [e for e in self._entries if e.get("agent") == agent]
        return agent_entries[-n:]

    def verify_integrity(self) -> dict:
        """
        Verify the entire chain. Reads from disk (not just in-memory)
        to detect file-level tampering.

        Returns: {"valid": bool, "entries_checked": int, "first_failure": int | None}
        """
        # Bug fix: read from disk, not just in-memory state
        disk_entries = []
        if self._path.exists():
            with open(self._path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        disk_entries.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue

        # Use disk entries if available, otherwise in-memory
        entries = disk_entries if disk_entries else self._entries

        prev_hash = "0" * 64
        for i, entry in enumerate(entries):
            # Check previous hash linkage
            if entry.get("previous_hash") != prev_hash:
                return {
                    "valid": False,
                    "entries_checked": i,
                    "first_failure": i,
                    "reason": "previous_hash mismatch",
                }
            # Check self-hash
            expected = self._hash_entry(entry)
            if entry.get("hash") != expected:
                return {
                    "valid": False,
                    "entries_checked": i,
                    "first_failure": i,
                    "reason": "entry hash mismatch — data tampered",
                }
            prev_hash = entry["hash"]

        return {
            "valid": True,
            "entries_checked": len(entries),
            "first_failure": None,
        }

    @property
    def count(self) -> int:
        return len(self._entries)

    @property
    def last_hash(self) -> str:
        return self._last_hash


# ── Session Hashing ───────────────────────────────────────────

def hash_governance_state(
    mode: str,
    posture: str,
    role: str,
    vault_docs: list[str],
    systems: list[dict],
    **kwargs,
) -> str:
    """
    Generate Session Hash 1 — Config Fingerprint.
    SHA-256 of the complete governance configuration.
    """
    state = {
        "mode": mode,
        "posture": posture,
        "role": role,
        "vault_docs": sorted(vault_docs),
        "systems": sorted([s.get("name", "") for s in systems]),
        **{k: v for k, v in sorted(kwargs.items())},
    }
    payload = json.dumps(state, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def hash_conversation(messages: list[dict]) -> str:
    """
    Generate Session Hash 2 — Content Integrity.
    SHA-256 of the full conversation content.
    """
    content = [
        {"id": m.get("id"), "sender": m.get("sender"), "text": m.get("text")}
        for m in messages
    ]
    payload = json.dumps(content, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def format_for_onchain(
    config_hash: str,
    content_hash: str,
    session_id: Optional[str] = None,
) -> str:
    """
    Format hashes for Solana memo transaction.
    This is Session Hash 3 — the onchain anchor.
    """
    memo = f"MOSES|{config_hash[:16]}|{content_hash[:16]}"
    if session_id:
        memo += f"|{session_id}"
    return memo
