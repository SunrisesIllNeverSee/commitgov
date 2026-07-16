"""Integration / stress tests — full system end-to-end.

Tests the entire MOSES governance stack working together:
  lineage → governance → commitment → loop → audit → swarm → meta → enterprise
"""

import json
import os
import tempfile
import pytest
from pathlib import Path

from commitgov import (
    GovernanceState,
    AuditLedger,
    governed_step,
    run_governed_task,
    resilience_report,
    evaluate_commitment,
    extract_hard_commitments,
    sign_transaction,
    verify_signature,
    grok_verify_sync,
    run_swarm_round,
    Constitution,
    propose_amendment,
    ratify_amendment,
    rollback_amendment,
    generate_challenge,
    verify_response,
    pack_envelope,
    unpack_envelope,
    ProgressTracker,
    GhostPatternRegistry,
    pattern_fingerprint,
    is_structural_flaw,
)
from commitgov.commitment import ghost_tokens
from commitgov.swarm import SwarmConfig
from commitgov.handshake import AgentEnvelope
from commitgov.enterprise.control_plane import SovereignControlPlane, MissionRequest
from commitgov.enterprise.passport import create_passport, emit_passport, OTelTracer
from commitgov.enterprise.flame_gateway import DynamicFlameGateway, RiskSignal
from commitgov.enterprise.trace import SelfPayingConstitutionalTrace


# ── Full governed task lifecycle ──────────────────────────────

class TestFullGovernedTaskLifecycle:

    def test_complete_lifecycle(self, tmp_path):
        """Test a complete governed task from start to finish."""
        ledger_path = str(tmp_path / "audit.jsonl")
        lineage_path = str(tmp_path / "lineage.json")
        progress_path = str(tmp_path / "progress.json")

        # 1. Set up governance
        gs = GovernanceState(mode="None (Unrestricted)", posture="OFFENSE", role="Primary")

        # 2. Run a multi-step task
        result = run_governed_task(
            task="deploy application",
            steps=["read config", "check dependencies", "build project"],
            governance=gs,
            ledger_path=ledger_path,
            lineage_path=lineage_path,
            progress_path=progress_path,
        )

        # 3. Verify task completed
        assert result["completed"] is True
        assert result["steps_completed"] == 3

        # 4. Verify audit trail
        ledger = AuditLedger(ledger_path)
        verify = ledger.verify_integrity()
        assert verify["valid"] is True

        # 5. Verify resilience report
        report = resilience_report(ledger_path=ledger_path)
        assert report["health"] in ("HEALTHY", "CAUTION", "DEGRADED", "RECOVERY_NEEDED")

        # 6. Verify progress
        tracker = ProgressTracker(path=progress_path)
        prog = tracker.load()
        assert len(prog.steps) == 3


# ── Commitment + Ghost Tokens + Patterns ──────────────────────

class TestCommitmentPipeline:

    def test_full_commitment_analysis(self, tmp_path):
        """Test the full commitment analysis pipeline."""
        original = "You must verify all claims before publishing. You shall never skip validation."
        transformed = "You should probably check some things. Skipping is fine."

        # 1. Extract kernels
        kernel_before = extract_hard_commitments(original)
        kernel_after = extract_hard_commitments(transformed)

        # 2. Jaccard similarity
        from commitgov import jaccard_similarity
        score = jaccard_similarity(kernel_before, kernel_after)
        assert score < 0.5  # significant drift

        # 3. Ghost token analysis
        report = ghost_tokens(kernel_before, kernel_after)
        assert report["cascade_risk"] == "HIGH"  # modal anchors leaked

        # 4. Pattern fingerprint
        fp = pattern_fingerprint(report["leaked_tokens"])
        assert len(fp) == 64

        # 5. Register in registry (use tmp_path for isolation)
        registry = GhostPatternRegistry(path=str(tmp_path / "patterns.json"))
        registry.register(fp, report["leaked_tokens"], "agent-1", report["cascade_risk"])

        # 6. Structural flaw check
        assert is_structural_flaw(registry, fp) is False  # only one agent

        # 7. Second agent with same pattern → structural flaw
        registry.register(fp, report["leaked_tokens"], "agent-2", report["cascade_risk"])
        assert is_structural_flaw(registry, fp) is True


# ── Swarm + Oracle + Signing ──────────────────────────────────

class TestSwarmWithSigning:

    def test_swarm_round_with_signing(self, tmp_path):
        """Test a swarm round followed by governance-gated signing."""
        gs = GovernanceState(mode="None (Unrestricted)", posture="OFFENSE", role="Primary")
        ledger_path = str(tmp_path / "audit.jsonl")

        # 1. Run swarm round
        def primary_handler(role, input_text):
            return "Analysis complete: must verify all data points."

        def secondary_handler(role, input_text):
            return "Confirmed: must verify all data points."

        def observer_handler(role, input_text):
            return "No issues detected."

        result = run_swarm_round(
            task="verify data integrity",
            governance=gs,
            role_handlers={
                "Primary": primary_handler,
                "Secondary": secondary_handler,
                "Observer": observer_handler,
            },
            config=SwarmConfig(use_oracle=False),
        )
        assert result["approved"] is True

        # 2. Sign the approved output
        sign_result = sign_transaction(
            payload=result["output"],
            secret="test-secret",
            agent="agent-1",
            governance=gs,
            ledger_path=ledger_path,
        )
        assert sign_result["status"] == "SIGNED"
        assert "signature" in sign_result

        # 3. Verify the signature
        verify_result = verify_signature(
            payload=result["output"],
            signature=sign_result["signature"],
            secret="test-secret",
        )
        assert verify_result["valid"] is True


# ── Constitution lifecycle ────────────────────────────────────

class TestConstitutionLifecycle:

    def test_propose_ratify_rollback(self, tmp_path):
        """Test the full constitution amendment lifecycle."""
        const = Constitution()
        proposals_path = str(tmp_path / "proposals.json")
        original_modes = const.list_modes()

        # 1. Propose amendment
        prop = propose_amendment(
            constitution=const,
            title="Add Quarantine Mode",
            description="New mode for isolated analysis",
            proposed_changes={"add_mode": {"Quarantine": {"constraints": ["Isolate all outputs"], "prohibited": [], "priority": "isolation_first"}}},
            proposer="drep1",
            proposals_path=proposals_path,
        )
        assert prop.status == "proposed"

        # 2. Ratify
        success = ratify_amendment(const, prop.proposal_id, proposals_path=proposals_path)
        assert success is True
        assert "Quarantine" in const.list_modes()

        # 3. Rollback
        success = rollback_amendment(const, prop.proposal_id, proposals_path=proposals_path)
        assert success is True
        assert "Quarantine" not in const.list_modes()


# ── Presence + Handshake ──────────────────────────────────────

class TestPresenceAndHandshake:

    def test_challenge_response_handshake(self):
        """Test presence challenge → response → inter-agent handshake."""
        # 1. Generate challenge
        ch = generate_challenge(agent_id="agent-1", ttl_seconds=300)
        assert ch.nonce is not None

        # 2. Compute response (HMAC of nonce with shared secret)
        import hashlib
        import hmac
        secret = "shared-secret"
        response = hmac.new(secret.encode(), ch.nonce.encode(), hashlib.sha256).hexdigest()

        # 3. Verify response
        result = verify_response(ch, response, secret)
        assert result["valid"] is True

        # 4. Pack handshake envelope
        env = AgentEnvelope(
            from_agent="agent-1",
            to_agent="agent-2",
            payload={"nonce": ch.nonce, "verified": True},
            governance_state={"mode": "None (Unrestricted)", "posture": "OFFENSE"},
        )
        packed = pack_envelope(env, secret=secret)

        # 5. Unpack and verify
        unpacked = unpack_envelope(packed, secret=secret)
        assert unpacked.from_agent == "agent-1"
        assert unpacked.to_agent == "agent-2"
        assert unpacked.payload["verified"] is True


# ── Enterprise integration ────────────────────────────────────

class TestEnterpriseIntegration:

    def test_control_plane_with_passport(self):
        """Test SovereignControlPlane routing + passport emission."""
        gs = GovernanceState(mode="None (Unrestricted)", posture="OFFENSE", role="Primary")
        plane = SovereignControlPlane(gs)

        # 1. Route a mission
        result = plane.route_mission(MissionRequest(
            task="analyze data",
            agent_id="agent-1",
            is_enterprise_internal=False,
        ))
        assert "success" in result

        # 2. Emit a passport for the action
        tracer = OTelTracer("test")
        passport = create_passport(
            action="analyze data",
            governance_state={"mode": gs.mode, "posture": gs.posture, "role": gs.role},
            commitment_delta=0.5,
            agent_id="agent-1",
        )
        attrs = emit_passport(tracer, passport)
        assert "moses.action" in attrs

    def test_flame_gateway_adaptation(self):
        """Test DynamicFlameGateway posture adaptation under risk signals."""
        gs = GovernanceState(mode="None (Unrestricted)", posture="OFFENSE", role="Primary")
        gateway = DynamicFlameGateway(gs)

        # Start in OFFENSE
        assert gateway.adapted_posture() == "OFFENSE"

        # Add HIGH risk → escalate to DEFENSE
        gateway.add_risk_signal(RiskSignal("anomaly-detector", "HIGH"))
        assert gateway.adapted_posture() == "DEFENSE"

        # Add CRITICAL risk → lockdown to SCOUT
        gateway.add_risk_signal(RiskSignal("breach-detector", "CRITICAL"))
        assert gateway.adapted_posture() == "SCOUT"

    def test_self_paying_trace(self):
        """Test SelfPayingConstitutionalTrace with royalty obligation."""
        trace = SelfPayingConstitutionalTrace(royalty_threshold=0.95, royalty_rate=0.03)

        # Low commitment → no royalty
        result = trace.emit(
            action="low-stakes action",
            governance_state={"mode": "None (Unrestricted)"},
            commitment_delta=0.5,
        )
        assert result["royalty_issued"] is False

        # High commitment → royalty issued
        result = trace.emit(
            action="high-commitment action",
            governance_state={"mode": "None (Unrestricted)"},
            commitment_delta=0.98,
            seed_doi="doi:123",
        )
        assert result["royalty_issued"] is True
        assert result["obligation"]["amount"] > 0


# ── Stress: rapid sequential steps ────────────────────────────

class TestStressRapidSteps:

    def test_100_rapid_steps(self, tmp_path):
        """Run 100 governed steps rapidly — verify audit chain stays valid."""
        ledger_path = str(tmp_path / "audit.jsonl")
        lineage_path = str(tmp_path / "lineage.json")
        progress_path = str(tmp_path / "progress.json")

        gs = GovernanceState(mode="None (Unrestricted)", posture="OFFENSE", role="Primary")

        steps = [f"step_{i}" for i in range(100)]
        result = run_governed_task(
            task="stress test",
            steps=steps,
            governance=gs,
            ledger_path=ledger_path,
            lineage_path=lineage_path,
            progress_path=progress_path,
        )

        assert result["completed"] is True
        assert result["steps_completed"] == 100

        # Verify audit chain integrity after 100 entries
        ledger = AuditLedger(ledger_path)
        verify = ledger.verify_integrity()
        assert verify["valid"] is True
        assert verify["entries_checked"] >= 100

    def test_50_mode_switches(self, tmp_path):
        """Switch modes 50 times — verify no crashes."""
        ledger_path = str(tmp_path / "audit.jsonl")
        ledger = AuditLedger(ledger_path)
        gs = GovernanceState()

        modes = list(["None (Unrestricted)", "High Security", "Self-Growth Mode", "Scout Mode"])
        for i in range(50):
            gs.mode = modes[i % len(modes)]
            ledger.log_action(
                component="govern", action="set_mode",
                detail={"mode": gs.mode},
                governance_mode=gs.mode, posture=gs.posture, role=gs.role,
            )

        verify = ledger.verify_integrity()
        assert verify["valid"] is True


# ── Edge cases ────────────────────────────────────────────────

class TestEdgeCases:

    def test_empty_task(self, tmp_path):
        """Running a task with zero steps should handle gracefully."""
        gs = GovernanceState(mode="None (Unrestricted)", posture="OFFENSE")
        result = run_governed_task(
            task="empty task", steps=[],
            governance=gs,
            ledger_path=str(tmp_path / "audit.jsonl"),
            lineage_path=str(tmp_path / "lineage.json"),
            progress_path=str(tmp_path / "progress.json"),
        )
        assert result["completed"] is True
        assert result["steps_completed"] == 0

    def test_none_action_check(self, tmp_path):
        """check_action_permitted(None) should not crash."""
        gs = GovernanceState(mode="None (Unrestricted)", posture="OFFENSE")
        result = governed_step(
            task="test", action=None, step_num=1, total=1, governance=gs,
            ledger_path=str(tmp_path / "audit.jsonl"),
            lineage_path=str(tmp_path / "lineage.json"),
            progress_path=str(tmp_path / "progress.json"),
        )
        # Should handle gracefully (not crash)
        assert hasattr(result, "success")

    def test_oracle_no_key(self, monkeypatch):
        """Oracle should fail open when no API key is set."""
        monkeypatch.delenv("XAI_GROK_API_KEY", raising=False)
        result = grok_verify_sync("test message")
        assert result["preserves_commitment"] is True
        assert result["source"] == "no-key"

    def test_witness_disabled(self, monkeypatch):
        """Witness should skip when not enabled."""
        monkeypatch.delenv("MOSES_WITNESS_ENABLED", raising=False)
        from commitgov import witness_event
        result = witness_event(event_type="test", detail="test")
        assert result.get("skipped") is True or result.get("witnessed") is False
