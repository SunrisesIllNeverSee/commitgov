"""MOSES Governance Loop — 6-gate ReAct execution loop.

Each iteration:
  1. Lineage verify   — confirm chain traces to origin anchor
  2. Status load      — load current mode/posture/role
  3. Ghost token gate — check commitment conservation (cascade risk)
  4. Posture gate     — SCOUT blocks, DEFENSE requires confirm, OFFENSE permits
  5. Audit log        — record outcome to tamper-evident ledger (with Isnad)
  6. Progress write   — persist step for continuity across context windows

Importable version of claw-gov govern_loop.py — no subprocess calls.

© 2026 Ello Cello LLC. All rights reserved.
Patent Pending: Serial No. 63/877,177
"""

import hashlib
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from commitgov.engine import GovernanceState
from commitgov.audit import AuditLedger
from commitgov.commitment import extract_hard_commitments, ghost_tokens
from commitgov.lineage import verify_lineage, init_lineage


def signal_hash(task: str, action: str) -> str:
    """SHA-256 of the raw task+action signal — Isnad Layer 0 input hash."""
    raw = f"{task}|{action}"
    return hashlib.sha256(raw.encode()).hexdigest()


@dataclass
class StepResult:
    """Result of a single governed step."""
    step_num: int
    total: int
    success: bool
    outcome: str  # PASS, BLOCKED, FAIL, DECLINED, GHOST-FLAG
    reason: str = ""
    action: str = ""
    audit_hash: Optional[str] = None


def governed_step(
    task: str,
    action: str,
    step_num: int,
    total: int,
    governance: GovernanceState,
    ledger_path: str = None,
    lineage_path: str = None,
    progress_path: str = None,
    headless: bool = False,
    confirm: bool = False,
) -> StepResult:
    """
    Run a single governed step through all 6 gates.
    Returns StepResult indicating success/failure.
    """
    # Default paths
    if ledger_path is None:
        ledger_path = os.path.expanduser("~/.openclaw/audits/moses/audit_ledger.jsonl")
    if lineage_path is None:
        lineage_path = os.path.expanduser("~/.openclaw/governance/lineage.json")
    if progress_path is None:
        progress_path = os.path.expanduser("~/.openclaw/governance/progress.json")

    # Isnad: hash the raw signal before anything else
    ihash = signal_hash(task, action)
    source = f"govern_loop:step-{step_num}"

    ledger = AuditLedger(ledger_path)

    # ── Gate 1: Lineage verify ────────────────────────────────
    lineage_result = verify_lineage(
        ledger_path=ledger_path,
        lineage_path=lineage_path,
    )
    if not lineage_result.anchor_ok:
        ledger.log_action(
            "harness", action, {"step": f"{step_num}/{total}", "reason": "lineage fail"},
            governance_mode=governance.mode, posture=governance.posture, role=governance.role,
            agent="harness", input_hash=ihash, source_id=source,
        )
        _flag_recovery(progress_path)
        return StepResult(step_num, total, False, "FAIL",
                          f"LINEAGE FAIL — {lineage_result.error}", action)

    # ── Gate 2: Status load (governance state is passed in) ────
    # State is already loaded via the governance parameter

    # ── Gate 3: Ghost token gate ───────────────────────────────
    task_kernel = extract_hard_commitments(task)
    action_kernel = extract_hard_commitments(action)
    ghost_report = ghost_tokens(task_kernel, action_kernel)
    cascade_risk = ghost_report["cascade_risk"]

    if cascade_risk == "HIGH":
        leaked = ghost_report.get("leaked_cascade_tokens", [])
        # Block in DEFENSE or High Integrity mode; warn only otherwise
        if governance.posture == "DEFENSE" or governance.mode == "High Integrity":
            ledger.log_action(
                "harness", action,
                {"step": f"{step_num}/{total}", "cascade_risk": "HIGH", "leaked": leaked},
                governance_mode=governance.mode, posture=governance.posture, role=governance.role,
                agent="harness", input_hash=ihash, source_id=source,
            )
            _flag_recovery(progress_path)
            return StepResult(step_num, total, False, "GHOST-FLAG",
                              f"Ghost token HIGH — cascade anchor lost: {leaked}", action)

    # ── Gate 4: Posture gate ───────────────────────────────────
    posture = governance.posture

    if posture == "SCOUT":
        # Check if action is state-changing
        from commitgov.engine import _action_concepts
        concepts = _action_concepts(action)
        state_changing = concepts & {"transaction", "execution", "destructive",
                                     "approval", "outbound", "state_change"}
        if state_changing:
            ledger.log_action(
                "harness", action, {"step": f"{step_num}/{total}", "reason": "scout block"},
                governance_mode=governance.mode, posture=governance.posture, role=governance.role,
                agent="harness", input_hash=ihash, source_id=source,
            )
            return StepResult(step_num, total, False, "BLOCKED",
                              f"SCOUT posture prohibits state-changing: {state_changing}", action)

    if posture == "DEFENSE":
        if not confirm and not headless:
            ledger.log_action(
                "harness", action, {"step": f"{step_num}/{total}", "reason": "operator declined"},
                governance_mode=governance.mode, posture=governance.posture, role=governance.role,
                agent="harness", input_hash=ihash, source_id=source,
            )
            return StepResult(step_num, total, False, "DECLINED",
                              "DEFENSE posture requires confirmation (confirm=True or headless=True)", action)

    # ── Gate 5: Audit log ──────────────────────────────────────
    entry = ledger.log_action(
        "harness", action,
        {"step": f"{step_num}/{total}", "task": task, "cascade_risk": cascade_risk},
        governance_mode=governance.mode, posture=governance.posture, role=governance.role,
        agent="harness", input_hash=ihash, source_id=source,
    )

    # ── Gate 6: Progress write ─────────────────────────────────
    _write_progress(progress_path, task, action, step_num, total, "PASS")

    return StepResult(step_num, total, True, "PASS",
                      f"Step {step_num}/{total} complete", action,
                      audit_hash=entry.get("hash"))


def run_governed_task(
    task: str,
    steps: list[str],
    governance: GovernanceState,
    ledger_path: str = None,
    lineage_path: str = None,
    progress_path: str = None,
    headless: bool = False,
    confirm: bool = False,
) -> dict:
    """
    Run a full governed task with multiple steps.
    Halts on first blocked/failed step.
    """
    if progress_path is None:
        progress_path = os.path.expanduser("~/.openclaw/governance/progress.json")

    _init_progress(progress_path, task)

    steps_completed = 0
    halted_at = None

    for i, action in enumerate(steps, 1):
        result = governed_step(
            task=task,
            action=action,
            step_num=i,
            total=len(steps),
            governance=governance,
            ledger_path=ledger_path,
            lineage_path=lineage_path,
            progress_path=progress_path,
            headless=headless,
            confirm=confirm,
        )
        if result.success:
            steps_completed += 1
        else:
            halted_at = i
            break

    completed = (halted_at is None)
    _finalize_progress(progress_path, completed)

    return {
        "task": task,
        "completed": completed,
        "steps_completed": steps_completed,
        "steps_total": len(steps),
        "halted_at": halted_at,
    }


def resilience_report(
    ledger_path: str = None,
    progress_path: str = None,
) -> dict:
    """
    Resilience report — fault isolation analysis across the audit ledger.

    Scans the ledger for:
    - Fault rate: what % of audited steps resulted in FAIL/BLOCK/DECLINE
    - Fault clustering: are failures systematic or random?
    - Posture drift: did posture change mid-task?
    - Recovery health: are recovery_needed flags accumulating?
    """
    if ledger_path is None:
        ledger_path = os.path.expanduser("~/.openclaw/audits/moses/audit_ledger.jsonl")
    if progress_path is None:
        progress_path = os.path.expanduser("~/.openclaw/governance/progress.json")

    if not os.path.exists(ledger_path):
        return {"error": "No audit ledger found", "health": "UNKNOWN",
                "total_entries": 0, "passes": 0, "faults": 0, "fault_rate": 0.0}

    entries = []
    with open(ledger_path) as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    entries.append(json.loads(line))
                except json.JSONDecodeError:
                    continue

    if not entries:
        return {"error": "Audit ledger is empty", "health": "HEALTHY",
                "total_entries": 0, "passes": 0, "faults": 0, "fault_rate": 0.0}

    total = len(entries)
    fault_outcomes = {"FAIL", "BLOCKED", "BLOCK", "DECLINED", "DECLINE", "ERROR", "GHOST-FLAG"}
    faults = [e for e in entries if e.get("outcome", "").upper() in fault_outcomes]
    passes = [e for e in entries if e.get("outcome", "PASS").upper() == "PASS"]

    fault_rate = len(faults) / total if total > 0 else 0

    # Fault clustering
    fault_indices = {i for i, e in enumerate(entries) if e in faults}
    clustered = 0
    for idx in fault_indices:
        if (idx - 1) in fault_indices or (idx + 1) in fault_indices:
            clustered += 1
    cluster_ratio = clustered / len(faults) if faults else 0

    # Posture drift
    postures = [e.get("governance", {}).get("posture", "") for e in entries]
    posture_changes = sum(1 for i in range(1, len(postures)) if postures[i] != postures[i - 1])

    # Recovery health
    recovery_needed = False
    if os.path.exists(progress_path):
        with open(progress_path) as f:
            prog = json.load(f)
        recovery_needed = prog.get("recovery_needed", False)

    # Verdict
    if fault_rate > 0.3:
        health = "DEGRADED"
        health_note = f"Fault rate {fault_rate:.0%} exceeds 30%. Systematic issue."
    elif cluster_ratio > 0.5 and len(faults) >= 2:
        health = "DEGRADED"
        health_note = f"{clustered}/{len(faults)} faults clustered — systematic failure point."
    elif recovery_needed:
        health = "RECOVERY_NEEDED"
        health_note = "progress.json has recovery_needed=true."
    elif fault_rate > 0.1:
        health = "CAUTION"
        health_note = f"Fault rate {fault_rate:.0%} elevated."
    else:
        health = "HEALTHY"
        health_note = f"Fault rate {fault_rate:.0%}. Harness operating normally."

    return {
        "health": health,
        "health_note": health_note,
        "total_entries": total,
        "passes": len(passes),
        "faults": len(faults),
        "fault_rate": round(fault_rate, 4),
        "fault_clustering": {
            "clustered_faults": clustered,
            "cluster_ratio": round(cluster_ratio, 4),
        },
        "posture_changes": posture_changes,
        "recovery_needed": recovery_needed,
    }


# ── Progress helpers ──────────────────────────────────────────

def _init_progress(progress_path: str, task: str):
    os.makedirs(os.path.dirname(progress_path), exist_ok=True)
    prog = {"task": task, "started": True, "recovery_needed": False, "steps": []}
    with open(progress_path, "w") as f:
        json.dump(prog, f, indent=2)


def _write_progress(progress_path: str, task: str, action: str, step_num: int, total: int, outcome: str):
    if not os.path.exists(progress_path):
        _init_progress(progress_path, task)
    with open(progress_path) as f:
        prog = json.load(f)
    prog["steps"].append({"step": step_num, "total": total, "action": action, "outcome": outcome})
    with open(progress_path, "w") as f:
        json.dump(prog, f, indent=2)


def _flag_recovery(progress_path: str):
    if os.path.exists(progress_path):
        with open(progress_path) as f:
            prog = json.load(f)
        prog["recovery_needed"] = True
        with open(progress_path, "w") as f:
            json.dump(prog, f, indent=2)
    else:
        prog = {"recovery_needed": True, "steps": []}
        os.makedirs(os.path.dirname(progress_path), exist_ok=True)
        with open(progress_path, "w") as f:
            json.dump(prog, f, indent=2)


def _finalize_progress(progress_path: str, completed: bool):
    if os.path.exists(progress_path):
        with open(progress_path) as f:
            prog = json.load(f)
        prog["completed"] = completed
        prog["recovery_needed"] = not completed
        with open(progress_path, "w") as f:
            json.dump(prog, f, indent=2)
