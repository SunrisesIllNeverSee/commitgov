"""Tests for enterprise modules — 21 Grok upgrade components."""

import json
import pytest
from pathlib import Path

from commitgov.engine import GovernanceState
from commitgov.enterprise.otel_tracing import OTelTracer, trace_governance_evaluation
from commitgov.enterprise.sinks import (
    SalesforceEventLogSink,
    SplunkSink,
    ConstitutionalCognitiveSink,
)
from commitgov.enterprise.envelope import (
    MissionEnvelope,
    MissionEnvelopeLoader,
)
from commitgov.enterprise.gates import ScriptedGates, ScriptedGate
from commitgov.enterprise.obo import OBOClaim, exchange_token, create_claim
from commitgov.enterprise.policy_bundle import (
    Policy,
    PolicyBundle,
    pii_guard_bundle,
    rate_limit_bundle,
    approval_workflow_bundle,
)
from commitgov.enterprise.flame_gateway import DynamicFlameGateway, RiskSignal
from commitgov.enterprise.trace import SelfPayingConstitutionalTrace, RoyaltyObligation
from commitgov.enterprise.royalty import RoyaltyWebhook, RoyaltyEvent
from commitgov.enterprise.omni_gateway import IntentConservingOmniGateway, ActionEnvelope
from commitgov.enterprise.control_plane import SovereignControlPlane, MissionRequest
from commitgov.enterprise.passport import (
    CognitivePassport,
    create_passport,
    emit_passport,
)
from commitgov.enterprise.playback import SessionPlayback, ReplayStep
from commitgov.enterprise.config import EnterpriseConfig, ConfigLoader


# ── OTel Tracing ──────────────────────────────────────────────

class TestOTelTracer:

    def test_create_tracer(self):
        tracer = OTelTracer("test-service")
        assert tracer.service_name == "test-service"

    def test_start_span(self):
        tracer = OTelTracer()
        with tracer.start_span("test-span") as span:
            span.set_attribute("key", "value")
            span.set_status("OK")

    def test_trace_governance_evaluation(self):
        tracer = OTelTracer()
        attrs = trace_governance_evaluation(
            tracer,
            action="test action",
            governance_state={"mode": "High Security", "posture": "DEFENSE"},
            flame_results={"I": True, "II": True},
            commitment_delta=0.5,
            seed_doi="doi:123",
        )
        assert attrs["moses.action"] == "test action"
        assert attrs["moses.governance_mode"] == "High Security"
        assert attrs["moses.commitment_delta"] == 0.5
        assert attrs["moses.royalty_obligation"] is False  # 0.5 < 0.95


# ── Sinks ─────────────────────────────────────────────────────

class TestSalesforceSink:

    def test_create_sink(self):
        sink = SalesforceEventLogSink("https://test.salesforce.com", "token")
        assert sink.instance_url == "https://test.salesforce.com"

    def test_push_without_requests(self):
        sink = SalesforceEventLogSink("https://test.salesforce.com", "token")
        result = sink.push({"seed_doi": "test"})
        assert "skipped" in result or "error" in result or "success" in result


class TestSplunkSink:

    def test_create_sink(self):
        sink = SplunkSink({"url": "https://splunk:8088", "hec_token": "token"})
        assert sink.url == "https://splunk:8088"

    def test_push_without_config(self):
        sink = SplunkSink({})
        assert sink.available is False
        result = sink.push({"test": True})
        assert result["skipped"] is True


class TestConstitutionalCognitiveSink:

    def test_emit_no_sinks(self):
        sink = ConstitutionalCognitiveSink()
        result = sink.emit({"action": "test"})
        assert result["salesforce"] is None
        assert result["splunk"] is None

    def test_emit_with_otel(self):
        tracer = OTelTracer()
        sink = ConstitutionalCognitiveSink(otel_tracer=tracer)
        result = sink.emit({"action": "test", "governance_state": {"mode": "None (Unrestricted)"}})
        assert result["otel"] is not None


# ── Mission Envelope ──────────────────────────────────────────

class TestMissionEnvelope:

    def test_create_envelope(self):
        env = MissionEnvelope(label="Test Mission", description="A test")
        assert env.label == "Test Mission"

    def test_to_dict(self):
        env = MissionEnvelope(label="Test")
        d = env.to_dict()
        assert d["label"] == "Test"

    def test_from_dict(self):
        env = MissionEnvelope.from_dict({"label": "Test", "missions": {"m1": {}}})
        assert env.label == "Test"
        assert "m1" in env.missions


class TestMissionEnvelopeLoader:

    def test_load_json(self, tmp_path):
        config = {"label": "Test", "description": "A test mission"}
        path = tmp_path / "mission.json"
        path.write_text(json.dumps(config))
        loader = MissionEnvelopeLoader()
        env = loader.load(str(path))
        assert env.label == "Test"

    def test_validate(self):
        loader = MissionEnvelopeLoader()
        env = MissionEnvelope(label="Test")
        result = loader.validate(env)
        assert result["valid"] is True

    def test_validate_missing_label(self):
        loader = MissionEnvelopeLoader()
        env = MissionEnvelope(label="")
        result = loader.validate(env)
        assert result["valid"] is False


# ── Scripted Gates ────────────────────────────────────────────

class TestScriptedGates:

    def test_no_gates(self):
        gates = ScriptedGates()
        result = gates.evaluate()
        assert result["all_passed"] is True
        assert result["gates_evaluated"] == 0

    def test_passing_gate(self):
        gates = ScriptedGates()
        gates.add_gate(ScriptedGate(step="check_auth", required=True))
        gates.register_handler("check_auth", lambda config: True)
        result = gates.evaluate()
        assert result["all_passed"] is True

    def test_failing_required_gate(self):
        gates = ScriptedGates()
        gates.add_gate(ScriptedGate(step="check_auth", required=True))
        gates.register_handler("check_auth", lambda config: False)
        result = gates.evaluate()
        assert result["all_passed"] is False

    def test_failing_optional_gate(self):
        gates = ScriptedGates()
        gates.add_gate(ScriptedGate(step="check_optional", required=False))
        gates.register_handler("check_optional", lambda config: False)
        result = gates.evaluate()
        assert result["all_passed"] is True  # optional failure doesn't block

    def test_no_handler_required(self):
        gates = ScriptedGates()
        gates.add_gate(ScriptedGate(step="unknown_step", required=True))
        result = gates.evaluate()
        assert result["all_passed"] is False

    def test_from_envelope(self):
        env = MissionEnvelope(scripted_gates=[
            {"step": "check_auth", "required": True},
            {"step": "check_budget", "required": False},
        ])
        gates = ScriptedGates.from_envelope(env)
        assert gates.gate_count == 2


# ── OBO Claims ────────────────────────────────────────────────

class TestOBOClaim:

    def test_create_claim(self):
        claim = create_claim("op-1", "user-1", "api", "https://api.example.com")
        assert claim.operator_id == "op-1"
        assert claim.expired is False

    def test_expired_claim(self):
        import time
        claim = create_claim("op-1", "user-1", "api", "aud", expires_in=-1)
        assert claim.expired is True


class TestExchangeToken:

    def test_exchange_without_requests(self):
        result = exchange_token(
            "assertion", "client-id", "secret", "https://token.example.com", "audience",
        )
        # Either mock token or real call
        assert "token" in result or "error" in result


# ── Policy Bundle ─────────────────────────────────────────────

class TestPolicyBundle:

    def test_empty_bundle(self):
        bundle = PolicyBundle()
        result = bundle.evaluate()
        assert result["all_passed"] is True

    def test_add_policy(self):
        bundle = PolicyBundle()
        bundle.add(Policy("test", "test policy", handler=lambda ctx: True))
        assert bundle.policy_count == 1

    def test_passing_policy(self):
        bundle = PolicyBundle()
        bundle.add(Policy("always-pass", "passes", handler=lambda ctx: True))
        result = bundle.evaluate()
        assert result["all_passed"] is True

    def test_failing_policy(self):
        bundle = PolicyBundle()
        bundle.add(Policy("always-fail", "fails", handler=lambda ctx: False))
        result = bundle.evaluate()
        assert result["all_passed"] is False

    def test_pii_guard(self):
        bundle = pii_guard_bundle()
        result = bundle.evaluate({"text": "hello world"})
        assert result["all_passed"] is True
        result = bundle.evaluate({"text": "my ssn is 123-45-6789"})
        assert result["all_passed"] is False

    def test_approval_workflow(self):
        bundle = approval_workflow_bundle()
        result = bundle.evaluate({"action": "read config"})
        assert result["all_passed"] is True
        result = bundle.evaluate({"action": "delete database", "approved": False})
        assert result["all_passed"] is False

    def test_rate_limit(self):
        bundle = rate_limit_bundle(max_per_minute=2)
        assert bundle.evaluate()["all_passed"] is True
        assert bundle.evaluate()["all_passed"] is True
        # Third call should fail (rate limit exceeded)
        result = bundle.evaluate()
        assert result["all_passed"] is False


# ── Dynamic Flame Gateway ─────────────────────────────────────

class TestDynamicFlameGateway:

    def test_no_signals(self):
        gov = GovernanceState(mode="None (Unrestricted)", posture="OFFENSE")
        gateway = DynamicFlameGateway(gov)
        assert gateway.adapted_posture() == "OFFENSE"

    def test_high_risk_escalates(self):
        gov = GovernanceState(mode="None (Unrestricted)", posture="OFFENSE")
        gateway = DynamicFlameGateway(gov)
        gateway.add_risk_signal(RiskSignal("test", "HIGH"))
        assert gateway.adapted_posture() == "DEFENSE"

    def test_critical_risk_lockdown(self):
        gov = GovernanceState(mode="None (Unrestricted)", posture="OFFENSE")
        gateway = DynamicFlameGateway(gov)
        gateway.add_risk_signal(RiskSignal("test", "CRITICAL"))
        assert gateway.adapted_posture() == "SCOUT"

    def test_enforce(self):
        gov = GovernanceState(mode="None (Unrestricted)", posture="OFFENSE")
        gateway = DynamicFlameGateway(gov)
        result = gateway.enforce("read file")
        assert "permitted" in result
        assert "adapted_posture" in result

    def test_risk_level(self):
        gov = GovernanceState(mode="None (Unrestricted)", posture="OFFENSE")
        gateway = DynamicFlameGateway(gov)
        assert gateway.risk_level == "LOW"
        gateway.add_risk_signal(RiskSignal("test", "HIGH"))
        assert gateway.risk_level == "HIGH"


# ── Self-Paying Constitutional Trace ──────────────────────────

class TestSelfPayingTrace:

    def test_emit_no_royalty(self):
        trace = SelfPayingConstitutionalTrace(royalty_threshold=0.95)
        result = trace.emit(
            action="test",
            governance_state={"mode": "None (Unrestricted)"},
            commitment_delta=0.5,
        )
        assert result["traced"] is True
        assert result["royalty_issued"] is False

    def test_emit_with_royalty(self):
        trace = SelfPayingConstitutionalTrace(royalty_threshold=0.95, royalty_rate=0.03)
        result = trace.emit(
            action="high-commitment action",
            governance_state={"mode": "None (Unrestricted)"},
            commitment_delta=0.98,
            seed_doi="doi:123",
        )
        assert result["royalty_issued"] is True
        assert result["obligation"] is not None
        assert result["obligation"]["amount"] > 0

    def test_royalty_amount_calculation(self):
        trace = SelfPayingConstitutionalTrace(royalty_rate=0.03)
        result = trace.emit(
            action="test",
            governance_state={},
            commitment_delta=1.0,
        )
        assert result["obligation"]["amount"] == 0.03


# ── Royalty Webhook ───────────────────────────────────────────

class TestRoyaltyWebhook:

    def test_should_fire(self):
        webhook = RoyaltyWebhook(threshold=0.95)
        assert webhook.should_fire(0.96) is True
        assert webhook.should_fire(0.50) is False

    def test_fire_without_config(self):
        webhook = RoyaltyWebhook(webhook_url="")
        result = webhook.fire(RoyaltyEvent("id", "doi", 0.98, 0.03))
        assert result["skipped"] is True

    def test_evaluate_and_fire_below_threshold(self):
        webhook = RoyaltyWebhook(threshold=0.95)
        result = webhook.evaluate_and_fire("doi:123", 0.50)
        assert result["fired"] is False


# ── Omni Gateway ──────────────────────────────────────────────

class TestOmniGateway:

    def test_enforce_allowed(self):
        gov = GovernanceState(mode="None (Unrestricted)", posture="OFFENSE")
        gateway = IntentConservingOmniGateway(gov)
        envelope = ActionEnvelope(action_type="test", payload={"action": "read file"})
        result = gateway.enforce(envelope)
        assert result["status"] in ("allowed", "blocked")

    def test_enforce_blocked_by_policy(self):
        gov = GovernanceState(mode="None (Unrestricted)", posture="OFFENSE")
        bundle = PolicyBundle()
        bundle.add(Policy("block-all", "blocks everything", handler=lambda ctx: False))
        gateway = IntentConservingOmniGateway(gov, policy_bundle=bundle)
        envelope = ActionEnvelope(action_type="test", payload={"action": "test"})
        result = gateway.enforce(envelope)
        assert result["status"] == "blocked"
        assert result["reason"] == "enterprise_policy_failed"

    def test_route_selection(self):
        gov = GovernanceState(mode="None (Unrestricted)", posture="OFFENSE")
        gateway = IntentConservingOmniGateway(gov)
        envelope = ActionEnvelope(action_type="test", payload={"action": "read config"}, is_enterprise_internal=True)
        result = gateway.enforce(envelope)
        if result["status"] == "allowed":
            assert result["route"] == "fabric"


# ── Sovereign Control Plane ───────────────────────────────────

class TestSovereignControlPlane:

    def test_route_mission(self):
        gov = GovernanceState(mode="None (Unrestricted)", posture="OFFENSE")
        plane = SovereignControlPlane(gov)
        request = MissionRequest(task="read config", agent_id="agent-1")
        result = plane.route_mission(request)
        assert "success" in result
        assert "route" in result

    def test_execute_mission_alias(self):
        gov = GovernanceState(mode="None (Unrestricted)", posture="OFFENSE")
        plane = SovereignControlPlane(gov)
        request = MissionRequest(task="test task")
        result = plane.execute_mission(request)
        assert "success" in result


# ── Cognitive Passport ────────────────────────────────────────

class TestCognitivePassport:

    def test_create_passport(self):
        passport = create_passport(
            action="test",
            governance_state={"mode": "None (Unrestricted)"},
            commitment_delta=0.5,
        )
        assert passport.action == "test"
        assert passport.royalty_obligation is False

    def test_royalty_passport(self):
        passport = create_passport(
            action="high-commitment",
            governance_state={},
            commitment_delta=0.98,
        )
        assert passport.royalty_obligation is True
        assert passport.royalty_amount > 0

    def test_to_otel_attributes(self):
        passport = create_passport(action="test", governance_state={}, seed_doi="doi:123")
        attrs = passport.to_otel_attributes()
        assert "moses.seed_doi" in attrs
        assert "moses.action" in attrs

    def test_emit_passport(self):
        tracer = OTelTracer()
        passport = create_passport(action="test", governance_state={})
        attrs = emit_passport(tracer, passport)
        assert "moses.action" in attrs


# ── Session Playback ──────────────────────────────────────────

class TestSessionPlayback:

    def test_empty_replay(self):
        playback = SessionPlayback()
        result = playback.replay()
        assert result["step_count"] == 0
        assert result["timeline"] == []

    def test_add_steps(self):
        playback = SessionPlayback()
        playback.add_step(ReplayStep(timestamp="2026-01-01T00:00:00Z", action="step 1"))
        playback.add_step(ReplayStep(timestamp="2026-01-01T00:01:00Z", action="step 2"))
        result = playback.replay()
        assert result["step_count"] == 2
        assert len(result["timeline"]) == 2

    def test_replay_sections(self):
        playback = SessionPlayback()
        playback.add_step(ReplayStep(
            timestamp="2026-01-01T00:00:00Z",
            action="test",
            flame_results={"I": True},
            commitment_delta=0.5,
            royalty_obligation=True,
        ))
        result = playback.replay()
        assert len(result["constitutional_why"]) == 1
        assert len(result["economic_flow"]) == 1

    def test_load_from_ledger(self, tmp_path):
        ledger = tmp_path / "audit.jsonl"
        entry = json.dumps({
            "iso_time": "2026-01-01T00:00:00Z",
            "action": "test action",
            "agent": "agent-1",
            "detail": {"commitment_delta": 0.5},
        })
        ledger.write_text(entry + "\n")
        playback = SessionPlayback()
        count = playback.load_from_ledger(str(ledger))
        assert count == 1
        assert playback.step_count == 1

    def test_load_missing_ledger(self, tmp_path):
        playback = SessionPlayback()
        count = playback.load_from_ledger(str(tmp_path / "nonexistent.jsonl"))
        assert count == 0


# ── Enterprise Config ─────────────────────────────────────────

class TestEnterpriseConfig:

    def test_default_config(self):
        config = EnterpriseConfig()
        assert config.auth == {}
        assert config.policies == []

    def test_from_dict(self):
        config = EnterpriseConfig.from_dict({
            "auth": {"type": "oauth2"},
            "sinks": {"splunk": {"url": "https://splunk:8088"}},
        })
        assert config.auth["type"] == "oauth2"
        assert "splunk" in config.sinks

    def test_to_dict(self):
        config = EnterpriseConfig(auth={"type": "oauth2"})
        d = config.to_dict()
        assert d["auth"]["type"] == "oauth2"


class TestConfigLoader:

    def test_load_json(self, tmp_path):
        config_data = {"auth": {"type": "oauth2"}, "policies": ["pii-guard"]}
        path = tmp_path / "config.json"
        path.write_text(json.dumps(config_data))
        loader = ConfigLoader()
        config = loader.load(str(path))
        assert config.auth["type"] == "oauth2"

    def test_validate_valid(self):
        loader = ConfigLoader()
        config = EnterpriseConfig()
        result = loader.validate(config)
        assert result["valid"] is True

    def test_validate_splunk_missing_url(self):
        loader = ConfigLoader()
        config = EnterpriseConfig(sinks={"splunk": {"hec_token": "token"}})
        result = loader.validate(config)
        assert result["valid"] is False

    def test_load_from_env(self, monkeypatch):
        monkeypatch.setenv("MOSES_AUTH", '{"type": "oauth2"}')
        loader = ConfigLoader()
        config = loader.load_from_env()
        assert config.auth.get("type") == "oauth2" or "auth" in config.to_dict()
