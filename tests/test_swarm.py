"""Tests for commitgov.swarm — Primary→Secondary→Observer coordination.

TDD: tests define the contract for swarm.py before implementation.
Wires ghost-token gate into the round.
"""

import pytest
from commitgov.swarm import (
    SwarmConfig,
    run_swarm_round,
)
from commitgov.engine import GovernanceState


# ── SwarmConfig ───────────────────────────────────────────────

class TestSwarmConfig:

    def test_default_config(self):
        cfg = SwarmConfig()
        assert cfg.drift_block_threshold == 40.0
        assert cfg.use_oracle is True

    def test_custom_config(self):
        cfg = SwarmConfig(drift_block_threshold=60.0, use_oracle=False)
        assert cfg.drift_block_threshold == 60.0
        assert cfg.use_oracle is False

    def test_genesis_hash_generated(self):
        cfg = SwarmConfig()
        assert cfg.genesis_hash.startswith("MOSES-GENESIS-")

    def test_unique_genesis_per_instance(self):
        cfg1 = SwarmConfig()
        cfg2 = SwarmConfig()
        assert cfg1.genesis_hash != cfg2.genesis_hash


# ── run_swarm_round ───────────────────────────────────────────

class TestRunSwarmRound:

    def _mock_handlers(self):
        """Return mock role handlers for testing."""
        return {
            "Primary": lambda role, task: f"Primary analysis of: {task}",
            "Secondary": lambda role, inp: f"Secondary validates: {inp[:50]}",
            "Observer": lambda role, inp: f"Observer flags: {inp[:50]}",
        }

    def test_successful_round(self):
        gs = GovernanceState(mode="None (Unrestricted)", posture="OFFENSE")
        result = run_swarm_round(
            task="analyze data",
            governance=gs,
            role_handlers=self._mock_handlers(),
        )
        assert result["approved"] is True
        assert result["blocked"] is False
        assert "primary_output" in result
        assert "secondary_output" in result
        assert "observer_report" in result

    def test_scout_blocks_at_pre_flight(self):
        """SCOUT posture should block at pre-flight governance check."""
        gs = GovernanceState(posture="SCOUT")
        result = run_swarm_round(
            task="write file",
            governance=gs,
            role_handlers=self._mock_handlers(),
        )
        assert result["approved"] is False
        assert result["blocked"] is True
        assert "pre-flight" in result["block_reason"].lower() or "scout" in result["block_reason"].lower()

    def test_no_primary_handler_blocks(self):
        gs = GovernanceState(posture="OFFENSE")
        result = run_swarm_round(
            task="test",
            governance=gs,
            role_handlers={},
        )
        assert result["approved"] is False
        assert result["blocked"] is True

    def test_primary_handler_error_blocks(self):
        def bad_handler(role, task):
            raise RuntimeError("handler crashed")

        gs = GovernanceState(posture="OFFENSE")
        result = run_swarm_round(
            task="test",
            governance=gs,
            role_handlers={"Primary": bad_handler},
        )
        assert result["approved"] is False
        assert result["blocked"] is True

    def test_secondary_not_provided_accepts_primary(self):
        """If no Secondary handler, should accept Primary output."""
        gs = GovernanceState(posture="OFFENSE")
        result = run_swarm_round(
            task="test",
            governance=gs,
            role_handlers={"Primary": lambda r, t: "primary output"},
        )
        assert result["approved"] is True
        assert result["primary_output"] == "primary output"

    def test_observer_not_provided(self):
        """If no Observer handler, should still complete."""
        gs = GovernanceState(posture="OFFENSE")
        result = run_swarm_round(
            task="test",
            governance=gs,
            role_handlers={
                "Primary": lambda r, t: "primary",
                "Secondary": lambda r, i: "secondary",
            },
        )
        assert result["approved"] is True
        assert result["observer_report"] is not None

    def test_oracle_skipped_when_disabled(self):
        gs = GovernanceState(posture="OFFENSE")
        result = run_swarm_round(
            task="test",
            governance=gs,
            role_handlers=self._mock_handlers(),
            config=SwarmConfig(use_oracle=False),
        )
        assert result["approved"] is True
        assert result["oracle"]["source"] == "skipped"

    def test_steps_trail_present(self):
        gs = GovernanceState(posture="OFFENSE")
        result = run_swarm_round(
            task="test",
            governance=gs,
            role_handlers=self._mock_handlers(),
        )
        assert "steps" in result
        assert len(result["steps"]) > 0
        # Should have pre_flight, primary, commitment_check, secondary, observer, oracle
        step_names = [s["step"] for s in result["steps"]]
        assert "pre_flight" in step_names
        assert "primary" in step_names

    def test_drift_score_in_result(self):
        gs = GovernanceState(posture="OFFENSE")
        result = run_swarm_round(
            task="test",
            governance=gs,
            role_handlers=self._mock_handlers(),
        )
        assert "drift_score" in result
        assert isinstance(result["drift_score"], (int, float))

    def test_commitment_preserved_flag(self):
        gs = GovernanceState(posture="OFFENSE")
        result = run_swarm_round(
            task="test",
            governance=gs,
            role_handlers=self._mock_handlers(),
        )
        assert "commitment_preserved" in result
        assert isinstance(result["commitment_preserved"], bool)

    def test_block_reason_none_when_approved(self):
        gs = GovernanceState(posture="OFFENSE")
        result = run_swarm_round(
            task="test",
            governance=gs,
            role_handlers=self._mock_handlers(),
        )
        assert result["block_reason"] is None

    def test_block_reason_set_when_blocked(self):
        gs = GovernanceState(posture="SCOUT")
        result = run_swarm_round(
            task="write file",
            governance=gs,
            role_handlers=self._mock_handlers(),
        )
        assert result["block_reason"] is not None
