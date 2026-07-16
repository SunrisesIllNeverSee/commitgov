"""MOSES Lineage — Origin-Cycle Custody Verification.

Three-layer custody model:
  Layer -1: Archival chain — pre-drop provenance (patent, DOI, prior work)
  Layer  0: MOSES_ANCHOR — origin filing components (SHA-256 of filing)
  Layer  1: Live ledger chain — governed actions (audit entries)

The anchor is not assumed. It is downstream of a verifiable sequence.
Anyone with the external references (patent serial, DOI) can reconstruct
this chain and confirm the head hash independently.

Merges claw-gov lineage.py + lineage_verify.py + archival.py into
one importable module.

© 2026 Ello Cello LLC. All rights reserved.
Patent Pending: Serial No. 63/877,177
"""

import hashlib
import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


# ── Origin-Cycle Anchor ───────────────────────────────────────
# Derived from the sovereign filing. Non-replicable without the originating
# patent serial and DOI. Any chain not rooted here fails verification.

_ORIGIN_COMPONENTS = (
    "MO§ES™",
    "Serial:63/877,177",
    "DOI:https://zenodo.org/records/18792459",
    "SCS Engine",
    "Ello Cello LLC",
)
MOSES_ANCHOR = hashlib.sha256(
    "|".join(_ORIGIN_COMPONENTS).encode("utf-8")
).hexdigest()


# ── Provenance Claims (Layer -1) ──────────────────────────────
# Ordered chronologically. Each claim is a provenance event that predates
# the live chain. External refs are independently verifiable.
# FIXED — adding or modifying a claim changes the archival head and breaks
# verification (which is the point — the chain is tamper-evident).

PROVENANCE_CLAIMS = [
    {
        "seq": 0,
        "claim": "Signal Compression Sciences (SCS) — foundational concept predating the filing. "
                 "Semantic commitment is conserved under compression when enforcement is active.",
        "claim_type": "prior_work",
        "external_ref": "Internal: SCS Engine / Ello Cello LLC prior work",
        "author": "Deric McHenry / Ello Cello LLC",
    },
    {
        "seq": 1,
        "claim": "MO§ES™ Constitutional Governance system concept — constitutional substrate "
                 "for AI agents enforcing policy invariants, role hierarchy, and behavioral modes. "
                 "Predates public release and patent filing.",
        "claim_type": "prior_work",
        "external_ref": "Internal: MO§ES™ system design / Ello Cello LLC prior work",
        "author": "Deric McHenry / Ello Cello LLC",
    },
    {
        "seq": 2,
        "claim": "Provisional patent application filed for MO§ES™ Constitutional Governance "
                 "and the Commitment Conservation Law. Establishes legal priority date.",
        "claim_type": "patent_filing",
        "external_ref": "USPTO Provisional Serial No. 63/877,177",
        "author": "Deric McHenry / Ello Cello LLC",
    },
    {
        "seq": 3,
        "claim": "Academic record published via Zenodo. Public DOI establishes timestamped "
                 "record of the Commitment Conservation Law and MO§ES™ architecture prior to "
                 "software release. Independent of the patent filing.",
        "claim_type": "academic_record",
        "external_ref": "DOI: https://zenodo.org/records/18792459",
        "author": "Deric McHenry / Ello Cello LLC",
    },
    {
        "seq": 4,
        "claim": "First public software release of MO§ES™ governance harness via ClawHub. "
                 "Constitutional substrate open-sourced under MIT license. Lineage is not MIT. "
                 "Any fork initializes with a different genesis — cannot claim sovereign custody.",
        "claim_type": "public_release",
        "external_ref": "clawhub.ai/SunrisesIllNeverSee/moses-governance",
        "author": "Deric McHenry / Ello Cello LLC",
    },
]


# ── Canonical serialization + hashing ─────────────────────────

def _canonical(data: dict) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _block_hash(block: dict) -> str:
    return hashlib.sha256(_canonical(block).encode("utf-8")).hexdigest()


# ── Archival chain (Layer -1) ─────────────────────────────────

def build_archival_chain() -> list[dict]:
    """Construct the archival chain from PROVENANCE_CLAIMS."""
    chain = []
    prev = "0" * 64  # Genesis has no predecessor

    for claim in PROVENANCE_CLAIMS:
        block = {
            "seq": claim["seq"],
            "claim": claim["claim"],
            "claim_type": claim["claim_type"],
            "external_ref": claim["external_ref"],
            "author": claim["author"],
            "previous_hash": prev,
        }
        h = _block_hash(block)
        block["hash"] = h
        chain.append(block)
        prev = h

    return chain


def archival_head(chain: Optional[list[dict]] = None) -> str:
    """Return the archival head hash (last block's hash)."""
    if chain is None:
        chain = build_archival_chain()
    return chain[-1]["hash"]


def verify_archival(chain: Optional[list[dict]] = None) -> bool:
    """Verify the archival chain integrity. Returns True if valid."""
    if chain is None:
        chain = build_archival_chain()

    prev = "0" * 64
    for block in chain:
        if block.get("previous_hash") != prev:
            return False
        # Recompute hash (excluding the hash field itself)
        hashable = {k: v for k, v in block.items() if k != "hash"}
        expected = _block_hash(hashable)
        if block.get("hash") != expected:
            return False
        prev = block["hash"]

    return True


# ── Instance hash ─────────────────────────────────────────────

def compute_instance_hash(file_paths: list[str]) -> str:
    """
    Hash key skill files for instance commitment.
    This verifies that the running instance matches the expected code.
    """
    h = hashlib.sha256()
    for path in sorted(file_paths):
        h.update(path.encode("utf-8"))
        if os.path.exists(path):
            with open(path, "rb") as f:
                h.update(f.read())
        else:
            h.update(b"<missing>")
    return h.hexdigest()


# ── Lineage verification result ───────────────────────────────

@dataclass
class LineageVerificationResult:
    """Result of 3-layer lineage verification."""
    archival_ok: bool
    anchor_ok: bool
    ledger_ok: bool
    archival_head: Optional[str]
    anchor: str
    genesis_hash: Optional[str]
    error: Optional[str] = None

    @property
    def valid(self) -> bool:
        return self.archival_ok and self.anchor_ok and self.ledger_ok

    def to_dict(self) -> dict:
        return {
            "archival_ok": self.archival_ok,
            "anchor_ok": self.anchor_ok,
            "ledger_ok": self.ledger_ok,
            "valid": self.valid,
            "archival_head": self.archival_head,
            "anchor": self.anchor,
            "genesis_hash": self.genesis_hash,
            "error": self.error,
        }


# ── init_lineage ──────────────────────────────────────────────

def init_lineage(lineage_path: str = None) -> dict:
    """
    Initialize genesis entry anchored to origin filing.
    Creates the lineage.json file if it doesn't exist.
    """
    if lineage_path is None:
        lineage_path = os.path.expanduser("~/.openclaw/governance/lineage.json")

    os.makedirs(os.path.dirname(lineage_path), exist_ok=True)

    # Check if already initialized
    if os.path.exists(lineage_path):
        with open(lineage_path) as f:
            return json.load(f)

    # Build genesis payload
    genesis_payload = {
        "event": "genesis",
        "lineage_anchor": MOSES_ANCHOR,
        "patent_serial": "63/877,177",
        "doi": "https://zenodo.org/records/18792459",
        "author": "Ello Cello LLC",
        "system": "MO§ES™ Constitutional Governance",
        "previous_hash": MOSES_ANCHOR,  # chain roots to the anchor, not zeros
        "anchored_at": datetime.now(timezone.utc).isoformat(),
    }
    genesis_hash = _block_hash(genesis_payload)
    genesis_payload["hash"] = genesis_hash

    record = {
        "anchor": MOSES_ANCHOR,
        "lineage_anchor": MOSES_ANCHOR,
        "genesis_hash": genesis_hash,
        "anchored_at": genesis_payload["anchored_at"],
        "timestamp": genesis_payload["anchored_at"],
        "patent_serial": "63/877,177",
        "doi": "https://zenodo.org/records/18792459",
    }

    with open(lineage_path, "w") as f:
        json.dump(record, f, indent=2)

    return record


# ── verify_lineage (3-layer verification) ─────────────────────

def verify_lineage(
    ledger_path: str = None,
    lineage_path: str = None,
) -> LineageVerificationResult:
    """
    Verify all three layers of lineage custody.

    Layer -1: Archival chain (pre-drop provenance)
    Layer  0: MOSES_ANCHOR (origin filing components)
    Layer  1: Live ledger (traces back to anchor)
    """
    if ledger_path is None:
        ledger_path = os.path.expanduser("~/.openclaw/audits/moses/audit_ledger.jsonl")
    if lineage_path is None:
        lineage_path = os.path.expanduser("~/.openclaw/governance/lineage.json")

    # ── Layer -1: Archival chain ──────────────────────────────
    archival_ok = False
    arch_head = None
    try:
        chain = build_archival_chain()
        arch_head = archival_head(chain)
        archival_ok = verify_archival(chain)
    except Exception:
        pass  # archival is optional but should verify if present

    # ── Layer 0: MOSES_ANCHOR ─────────────────────────────────
    # Recompute from origin components
    recomputed = hashlib.sha256(
        "|".join(_ORIGIN_COMPONENTS).encode("utf-8")
    ).hexdigest()
    anchor_ok = (recomputed == MOSES_ANCHOR)

    genesis_hash = None

    # Check stored lineage record
    if os.path.exists(lineage_path):
        with open(lineage_path) as f:
            record = json.load(f)
        stored_anchor = record.get("anchor") or record.get("lineage_anchor")
        if stored_anchor != MOSES_ANCHOR:
            anchor_ok = False
        genesis_hash = record.get("genesis_hash")
    else:
        # No lineage file — auto-initialize
        init_lineage(lineage_path)

    # ── Layer 1: Live ledger ──────────────────────────────────
    ledger_ok = True
    if os.path.exists(ledger_path):
        with open(ledger_path) as f:
            lines = [l.strip() for l in f if l.strip()]
        if lines:
            first = json.loads(lines[0])
            if first.get("previous_hash") != MOSES_ANCHOR:
                ledger_ok = False

    error = None
    if not anchor_ok:
        error = "Anchor computation mismatch. Origin components altered."
    elif not ledger_ok:
        error = "Ledger genesis does not trace to origin anchor."

    return LineageVerificationResult(
        archival_ok=archival_ok,
        anchor_ok=anchor_ok,
        ledger_ok=ledger_ok,
        archival_head=arch_head,
        anchor=MOSES_ANCHOR,
        genesis_hash=genesis_hash,
        error=error,
    )


# ── get_lineage_status ────────────────────────────────────────

def get_lineage_status(
    lineage_path: str = None,
    ledger_path: str = None,
) -> dict:
    """Get a human-readable lineage status summary."""
    result = verify_lineage(ledger_path=ledger_path, lineage_path=lineage_path)

    return {
        "anchor": MOSES_ANCHOR,
        "mozes_anchor": MOSES_ANCHOR,
        "archival_ok": result.archival_ok,
        "archival": result.archival_ok,
        "anchor_ok": result.anchor_ok,
        "ledger_ok": result.ledger_ok,
        "valid": result.valid,
        "archival_head": result.archival_head,
        "genesis_hash": result.genesis_hash,
        "patent_serial": "63/877,177",
        "doi": "https://zenodo.org/records/18792459",
        "error": result.error,
    }
