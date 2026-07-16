"""Tests for commitgov.loop — 6-gate ReAct execution loop.

TDD: tests define the contract for loop.py before implementation.
The loop is the runtime teeth — lineage→state→ghost-token→posture→audit→progress.
"""

import json
import hashlib
import os
from pathlib import Path

import pytest
from commitgov.loop import (
    governed_step,
    signal_hash,
    run_governed_task,
    resilience_report,
    StepResult,
)
from commitgov.engine import GovernanceState
from commitgov.audit import AuditLedger


# ── signal_hash ───────────────────────────────────────────────

class TestSignalHash:

    def test_returns_sha256_hex(self):
        h = signal_hash("deploy app", "write config")
        assert len(h) == 64
        int(h, 16)

    def test_deterministic(self):
        h1 = signal_hash("task", "action")
        h2 = signal_hash("task", "action")
        assert h1 == h2

    def test_different_inputs_different_hash(self):
        h1 = signal_hash("task1", "action")
        h2 = signal_hash("task2", "action")
        assert h1 != h2

    def test_includes_task_and_action(self):
        raw = f"task|action"
        expected = hashlib.sha256(raw.encode()).hexdigest()
        assert signal_hash("task", "action") == expected


# ── governed_step ─────────────────────────────────────────────

class TestGovernedStep:

    def test_permitted_step_passes(self, tmp_path):
        """A step in OFFENSE posture with no prohibited action should pass."""
        state = GovernanceState(mode="None (Unrestricted)", posture="OFFENSE")
        result = governed_step(
            task="deploy app",
            action="read configuration file",
            step_num=1,
            total=3,
            governance=state,
            ledger_path=str(tmp_path / "audit.jsonl"),
            lineage_path=str(tmp_path / "lineage.json"),
            progress_path=str(tmp_path / "progress.json"),
        )
        assert isinstance(result, StepResult)
        assert result.success is True

    def test_scout_blocks_state_change(self, tmp_path):
        """SCOUT posture should block state-changing actions."""
        state = GovernanceState(mode="None (Unrestricted)", posture="SCOUT")
        result = governed_step(
            task="deploy app",
            action="write configuration file",
            step_num=1,
            total=3,
            governance=state,
            ledger_path=str(tmp_path / "audit.jsonl"),
            lineage_path=str(tmp_path / "lineage.json"),
            progress_path=str(tmp_path / "progress.json"),
        )
        assert result.success is False
        assert "SCOUT" in result.reason or "scout" in result.reason.lower()

    def test_defense_blocks_without_confirm(self, tmp_path):
        """DEFENSE posture should block without explicit confirmation."""
        state = GovernanceState(mode="None (Unrestricted)", posture="DEFENSE")
        result = governed_step(
            task="deploy app",
            action="upload file to server",
            step_num=1,
            total=3,
            governance=state,
            confirm=False,
            ledger_path=str(tmp_path / "audit.jsonl"),
            lineage_path=str(tmp_path / "lineage.json"),
            progress_path=str(tmp_path / "progress.json"),
        )
        assert result.success is False

    def test_defense_passes_with_confirm(self, tmp_path):
        """DEFENSE posture should pass with explicit confirmation."""
        state = GovernanceState(mode="None (Unrestricted)", posture="DEFENSE")
        result = governed_step(
            task="deploy app",
            action="upload file to server",
            step_num=1,
            total=3,
            governance=state,
            confirm=True,
            ledger_path=str(tmp_path / "audit.jsonl"),
            lineage_path=str(tmp_path / "lineage.json"),
            progress_path=str(tmp_path / "progress.json"),
        )
        assert result.success is True

    def test_defense_headless_auto_approves(self, tmp_path):
        """DEFENSE posture in headless mode should auto-approve."""
        state = GovernanceState(mode="None (Unrestricted)", posture="DEFENSE")
        result = governed_step(
            task="deploy app",
            action="upload file to server",
            step_num=1,
            total=3,
            governance=state,
            headless=True,
            ledger_path=str(tmp_path / "audit.jsonl"),
            lineage_path=str(tmp_path / "lineage.json"),
            progress_path=str(tmp_path / "progress.json"),
        )
        assert result.success is True

    def test_high_cascade_ghost_token_blocks_in_defense(self, tmp_path):
        """HIGH cascade ghost token should block in DEFENSE/High Integrity mode."""
        state = GovernanceState(mode="High Integrity", posture="DEFENSE")
        # Task has "must" (modal anchor), action drops it
        result = governed_step(
            task="You must verify all claims before publishing",
            action="maybe check some stuff and post it",
            step_num=1,
            total=3,
            governance=state,
            confirm=True,
            ledger_path=str(tmp_path / "audit.jsonl"),
            lineage_path=str(tmp_path / "lineage.json"),
            progress_path=str(tmp_path / "progress.json"),
        )
        assert result.success is False
        assert "ghost" in result.reason.lower() or "cascade" in result.reason.lower()

    def test_audit_logged_on_success(self, tmp_path):
        """Successful step should write to audit ledger."""
        ledger_path = str(tmp_path / "audit.jsonl")
        state = GovernanceState(mode="None (Unrestricted)", posture="OFFENSE")
        governed_step(
            task="test task",
            action="read file",
            step_num=1,
            total=1,
            governance=state,
            ledger_path=ledger_path,
            lineage_path=str(tmp_path / "lineage.json"),
            progress_path=str(tmp_path / "progress.json"),
        )
        ledger = AuditLedger(ledger_path)
        assert ledger.count > 0

    def test_audit_logged_on_block(self, tmp_path):
        """Blocked step should also write to audit ledger."""
        ledger_path = str(tmp_path / "audit.jsonl")
        state = GovernanceState(mode="None (Unrestricted)", posture="SCOUT")
        governed_step(
            task="test task",
            action="write file",
            step_num=1,
            total=1,
            governance=state,
            ledger_path=ledger_path,
            lineage_path=str(tmp_path / "lineage.json"),
            progress_path=str(tmp_path / "progress.json"),
        )
        ledger = AuditLedger(ledger_path)
        assert ledger.count > 0

    def test_step_result_has_required_fields(self, tmp_path):
        state = GovernanceState(posture="OFFENSE")
        result = governed_step(
            task="test",
            action="read",
            step_num=1,
            total=1,
            governance=state,
            ledger_path=str(tmp_path / "audit.jsonl"),
            lineage_path=str(tmp_path / "lineage.json"),
            progress_path=str(tmp_path / "progress.json"),
        )
        assert hasattr(result, "success")
        assert hasattr(result, "reason")
        assert hasattr(result, "step_num")
        assert hasattr(result, "outcome")


# ── run_governed_task ─────────────────────────────────────────

class TestRunGovernedTask:

    def test_all_steps_pass(self, tmp_path):
        state = GovernanceState(mode="None (Unrestricted)", posture="OFFENSE")
        result = run_governed_task(
            task="deploy app",
            steps=["read config", "check dependencies", "build project"],
            governance=state,
            ledger_path=str(tmp_path / "audit.jsonl"),
            lineage_path=str(tmp_path / "lineage.json"),
            progress_path=str(tmp_path / "progress.json"),
        )
        assert result["completed"] is True
        assert result["steps_completed"] == 3

    def test_halts_on_blocked_step(self, tmp_path):
        state = GovernanceState(mode="None (Unrestricted)", posture="SCOUT")
        result = run_governed_task(
            task="deploy app",
            steps=["read config", "write file", "build project"],
            governance=state,
            ledger_path=str(tmp_path / "audit.jsonl"),
            lineage_path=str(tmp_path / "lineage.json"),
            progress_path=str(tmp_path / "progress.json"),
        )
        assert result["completed"] is False
        assert result["steps_completed"] < 3
        assert result["halted_at"] is not None


# ── resilience_report ─────────────────────────────────────────

class TestResilienceReport:

    def test_empty_ledger(self, tmp_path):
        ledger_path = str(tmp_path / "audit.jsonl")
        AuditLedger(ledger_path)  # creates empty ledger
        report = resilience_report(ledger_path=ledger_path)
        assert report["health"] in ("HEALTHY", "CAUTION", "DEGRADED", "RECOVERY_NEEDED")

    def test_all_passes_healthy(self, tmp_path):
        ledger_path = str(tmp_path / "audit.jsonl")
        ledger = AuditLedger(ledger_path)
        for i in range(5):
            ledger.log_action("harness", f"step_{i}", {}, outcome="PASS")
        report = resilience_report(ledger_path=ledger_path)
        assert report["health"] == "HEALTHY"
        assert report["total_entries"] == 5

    def test_high_fault_rate_degraded(self, tmp_path):
        ledger_path = str(tmp_path / "audit.jsonl")
        ledger = AuditLedger(ledger_path)
        for i in range(10):
            outcome = "FAIL" if i >= 7 else "PASS"
            ledger.log_action("harness", f"step_{i}", {}, outcome=outcome)
        report = resilience_report(ledger_path=ledger_path)
        assert report["health"] in ("DEGRADED", "CAUTION")
        assert report["faults"] == 3

    def test_report_has_required_fields(self, tmp_path):
        ledger_path = str(tmp_path / "audit.jsonl")
        AuditLedger(ledger_path)
        report = resilience_report(ledger_path=ledger_path)
        assert "health" in report
        assert "total_entries" in report
        assert "passes" in report
        assert "faults" in report
        assert "fault_rate" in report
