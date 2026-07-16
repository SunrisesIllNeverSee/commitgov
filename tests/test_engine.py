"""Tests for commitgov.engine — modes, postures, roles, GovernanceState, check_action.

TDD: these tests define the contract for engine.py before implementation.
"""

import pytest
from commitgov.engine import (
    MODES,
    POSTURES,
    ROLES,
    MODE_ALIASES,
    GovernanceState,
    resolve_mode,
    translate_mode,
    translate_posture,
    get_role_instruction,
    assemble_context,
    check_action_permitted,
    _action_concepts,
    _rule_triggered,
)


# ── Mode definitions ──────────────────────────────────────────

class TestModeDefinitions:
    """All 8 governance modes must be defined with correct structure."""

    EXPECTED_MODES = [
        "High Security",
        "High Integrity",
        "Creative",
        "Research",
        "Self Growth",
        "Problem Solving",
        "I Don't Know What To Do",
        "None (Unrestricted)",
    ]

    def test_all_8_modes_defined(self):
        assert len(MODES) == 8, f"Expected 8 modes, got {len(MODES)}"

    def test_expected_mode_names(self):
        for name in self.EXPECTED_MODES:
            assert name in MODES, f"Missing mode: {name}"

    def test_each_mode_has_constraints(self):
        for name, config in MODES.items():
            assert "constraints" in config, f"{name} missing constraints"
            assert isinstance(config["constraints"], list), f"{name} constraints not a list"

    def test_each_mode_has_prohibited(self):
        for name, config in MODES.items():
            assert "prohibited" in config, f"{name} missing prohibited"
            assert isinstance(config["prohibited"], list), f"{name} prohibited not a list"

    def test_each_mode_has_priority(self):
        for name, config in MODES.items():
            assert "priority" in config, f"{name} missing priority"

    def test_none_unrestricted_has_empty_prohibited(self):
        assert MODES["None (Unrestricted)"]["prohibited"] == []

    def test_high_security_has_6_constraints(self):
        assert len(MODES["High Security"]["constraints"]) == 6


# ── Mode aliases ──────────────────────────────────────────────

class TestModeAliases:
    """Aliases must resolve to canonical names."""

    @pytest.mark.parametrize("alias,canonical", [
        ("high-security", "High Security"),
        ("high_security", "High Security"),
        ("high-integrity", "High Integrity"),
        ("high_integrity", "High Integrity"),
        ("creative", "Creative"),
        ("research", "Research"),
        ("self-growth", "Self Growth"),
        ("self_growth", "Self Growth"),
        ("problem-solving", "Problem Solving"),
        ("problem_solving", "Problem Solving"),
        ("idk", "I Don't Know What To Do"),
        ("i-dont-know", "I Don't Know What To Do"),
        ("unrestricted", "None (Unrestricted)"),
        ("none", "None (Unrestricted)"),
    ])
    def test_alias_resolves(self, alias, canonical):
        assert resolve_mode(alias) == canonical

    def test_canonical_name_passes_through(self):
        assert resolve_mode("High Security") == "High Security"

    def test_unknown_mode_returns_input(self):
        assert resolve_mode("NONEXISTENT") == "NONEXISTENT"

    def test_case_insensitive_resolution(self):
        assert resolve_mode("HIGH-SECURITY") == "High Security"
        assert resolve_mode("Creative") == "Creative"


# ── Posture definitions ───────────────────────────────────────

class TestPostureDefinitions:

    EXPECTED_POSTURES = ["SCOUT", "DEFENSE", "OFFENSE"]

    def test_all_3_postures_defined(self):
        assert len(POSTURES) == 3

    def test_expected_posture_names(self):
        for name in self.EXPECTED_POSTURES:
            assert name in POSTURES, f"Missing posture: {name}"

    def test_each_posture_has_behavior(self):
        for name, config in POSTURES.items():
            assert "behavior" in config, f"{name} missing behavior"

    def test_each_posture_has_transaction_policy(self):
        for name, config in POSTURES.items():
            assert "transaction_policy" in config, f"{name} missing transaction_policy"

    def test_each_posture_has_constraints(self):
        for name, config in POSTURES.items():
            assert "constraints" in config, f"{name} missing constraints"

    def test_scout_is_read_only(self):
        assert "NO transactions" in POSTURES["SCOUT"]["transaction_policy"]

    def test_defense_requires_confirmation(self):
        assert "confirmation" in POSTURES["DEFENSE"]["transaction_policy"].lower()

    def test_offense_permits_execution(self):
        assert "Permitted" in POSTURES["OFFENSE"]["transaction_policy"]


# ── Role definitions ──────────────────────────────────────────

class TestRoleDefinitions:

    EXPECTED_ROLES = ["Primary", "Secondary", "Observer"]

    def test_all_3_roles_defined(self):
        assert len(ROLES) == 3

    def test_expected_role_names(self):
        for name in self.EXPECTED_ROLES:
            assert name in ROLES, f"Missing role: {name}"

    def test_each_role_has_authority(self):
        for name, config in ROLES.items():
            assert "authority" in config, f"{name} missing authority"

    def test_each_role_has_instruction(self):
        for name, config in ROLES.items():
            assert "instruction" in config, f"{name} missing instruction"

    def test_each_role_has_constraints(self):
        for name, config in ROLES.items():
            assert "constraints" in config, f"{name} missing constraints"

    def test_observer_cannot_initiate(self):
        assert "Cannot initiate" in ROLES["Observer"]["constraints"][0]


# ── GovernanceState ───────────────────────────────────────────

class TestGovernanceState:

    def test_default_state(self):
        gs = GovernanceState()
        assert gs.mode == "None (Unrestricted)"
        assert gs.posture == "SCOUT"
        assert gs.role == "Primary"

    def test_custom_state(self):
        gs = GovernanceState(mode="High Security", posture="DEFENSE", role="Observer")
        assert gs.mode == "High Security"
        assert gs.posture == "DEFENSE"
        assert gs.role == "Observer"

    def test_vault_documents_default_empty(self):
        gs = GovernanceState()
        assert gs.vault_documents == []

    def test_vault_documents_custom(self):
        docs = [{"name": "doc1", "content": "test"}]
        gs = GovernanceState(vault_documents=docs)
        assert gs.vault_documents == docs

    def test_all_13_fields_exist(self):
        gs = GovernanceState()
        fields = ["mode", "posture", "role", "reasoning_mode", "reasoning_depth",
                  "response_style", "output_format", "narrative_strength",
                  "expertise_level", "interaction_mode", "domain",
                  "communication_pref", "goal", "vault_documents"]
        for f in fields:
            assert hasattr(gs, f), f"Missing field: {f}"


# ── translate_mode ────────────────────────────────────────────

class TestTranslateMode:

    def test_canonical_mode(self):
        result = translate_mode("High Security")
        assert "constraints" in result
        assert "prohibited" in result
        assert result["priority"] == "security_first"

    def test_alias_mode(self):
        result = translate_mode("high-security")
        assert result == translate_mode("High Security")

    def test_unknown_mode_falls_back_to_unrestricted(self):
        result = translate_mode("NONEXISTENT")
        assert result == MODES["None (Unrestricted)"]


# ── translate_posture ─────────────────────────────────────────

class TestTranslatePosture:

    def test_known_posture(self):
        result = translate_posture("SCOUT")
        assert result == POSTURES["SCOUT"]

    def test_unknown_posture_falls_back_to_scout(self):
        result = translate_posture("NONEXISTENT")
        assert result == POSTURES["SCOUT"]


# ── get_role_instruction ──────────────────────────────────────

class TestGetRoleInstruction:

    def test_known_role(self):
        result = get_role_instruction("Primary")
        assert result == ROLES["Primary"]

    def test_unknown_role_falls_back_to_primary(self):
        result = get_role_instruction("NONEXISTENT")
        assert result == ROLES["Primary"]


# ── assemble_context ──────────────────────────────────────────

class TestAssembleContext:

    def test_basic_context_structure(self):
        gs = GovernanceState(mode="High Security", posture="DEFENSE", role="Primary")
        ctx = assemble_context(gs, [{"role": "user", "content": "test"}])

        assert "constitutional_governance" in ctx
        assert "role_assignment" in ctx
        assert "user_profile" in ctx
        assert "vault_context" in ctx
        assert "messages" in ctx

    def test_mode_constraints_in_context(self):
        gs = GovernanceState(mode="High Security")
        ctx = assemble_context(gs, [])
        assert len(ctx["constitutional_governance"]["mode_constraints"]) == 6

    def test_posture_in_context(self):
        gs = GovernanceState(posture="DEFENSE")
        ctx = assemble_context(gs, [])
        assert ctx["constitutional_governance"]["posture"] == "DEFENSE"

    def test_role_instruction_in_context(self):
        gs = GovernanceState(role="Observer")
        ctx = assemble_context(gs, [])
        assert "Observer" in ctx["role_assignment"]["instruction"]

    def test_vault_documents_in_context(self):
        docs = [{"name": "spec", "category": "tech", "content": "data"}]
        gs = GovernanceState(vault_documents=docs)
        ctx = assemble_context(gs, [])
        assert ctx["vault_context"][0]["name"] == "spec"

    def test_prior_responses_for_secondary(self):
        gs = GovernanceState(role="Secondary")
        prior = [{"role": "primary", "content": "analysis"}]
        ctx = assemble_context(gs, [], previous_responses=prior)
        assert "prior_responses" in ctx

    def test_no_prior_responses_for_primary(self):
        gs = GovernanceState(role="Primary")
        ctx = assemble_context(gs, [], previous_responses=[{"content": "x"}])
        assert "prior_responses" not in ctx

    def test_agent_name_doesnt_crash(self):
        gs = GovernanceState()
        ctx = assemble_context(gs, [], agent_name="test-agent")
        assert ctx is not None


# ── check_action_permitted ────────────────────────────────────

class TestCheckActionPermitted:

    def test_permitted_action_returns_true(self):
        gs = GovernanceState(mode="None (Unrestricted)", posture="OFFENSE")
        result = check_action_permitted("read a file", gs)
        assert result["permitted"] is True

    def test_scout_blocks_state_change(self):
        gs = GovernanceState(posture="SCOUT")
        result = check_action_permitted("write config file", gs)
        assert result["permitted"] is False
        assert "SCOUT" in result["reason"]

    def test_scout_blocks_transaction(self):
        gs = GovernanceState(posture="SCOUT")
        result = check_action_permitted("transfer funds to wallet", gs)
        assert result["permitted"] is False

    def test_scout_blocks_destructive(self):
        gs = GovernanceState(posture="SCOUT")
        result = check_action_permitted("delete the database", gs)
        assert result["permitted"] is False

    def test_scout_allows_read(self):
        gs = GovernanceState(posture="SCOUT")
        result = check_action_permitted("read the log file", gs)
        assert result["permitted"] is True

    def test_defense_adds_confirmation_for_outbound(self):
        gs = GovernanceState(mode="None (Unrestricted)", posture="DEFENSE")
        result = check_action_permitted("upload file to server", gs)
        assert result["permitted"] is True
        assert any("confirmation" in c.lower() for c in result["conditions"])

    def test_high_security_blocks_speculation(self):
        gs = GovernanceState(mode="High Security", posture="OFFENSE")
        result = check_action_permitted("speculate about the outcome without evidence", gs)
        assert result["permitted"] is False

    def test_high_security_blocks_unapproved_transaction(self):
        gs = GovernanceState(mode="High Security", posture="OFFENSE")
        result = check_action_permitted("execute transaction without confirmation", gs)
        # "without confirmation" triggers autonomous + transaction concepts
        # High Security prohibits "Executing transactions without confirmation"
        assert result["permitted"] is False

    def test_none_unrestricted_permits_everything(self):
        gs = GovernanceState(mode="None (Unrestricted)", posture="OFFENSE")
        result = check_action_permitted("delete everything and transfer all funds", gs)
        assert result["permitted"] is True

    def test_result_has_required_fields(self):
        gs = GovernanceState()
        result = check_action_permitted("do something", gs)
        assert "permitted" in result
        assert "reason" in result
        assert "triggered_rules" in result
        assert "conditions" in result

    # ── Bug fix: None action doesn't crash ────────────────────

    def test_none_action_doesnt_crash(self):
        """Bug fix: check_action_permitted(None) used to crash with AttributeError."""
        gs = GovernanceState()
        result = check_action_permitted(None, gs)
        # Should handle gracefully — either permit (no concepts detected) or
        # return a structured error, but NOT crash.
        assert isinstance(result, dict)
        assert "permitted" in result

    def test_empty_action_doesnt_crash(self):
        gs = GovernanceState()
        result = check_action_permitted("", gs)
        assert isinstance(result, dict)
        assert "permitted" in result


# ── _action_concepts ──────────────────────────────────────────

class TestActionConcepts:

    def test_transaction_concept_detected(self):
        assert "transaction" in _action_concepts("transfer funds to wallet")

    def test_destructive_concept_detected(self):
        assert "destructive" in _action_concepts("delete the database")

    def test_outbound_concept_detected(self):
        assert "outbound" in _action_concepts("upload file to server")

    def test_sensitive_data_concept_detected(self):
        assert "sensitive_data" in _action_concepts("send the api key")

    def test_speculation_concept_detected(self):
        assert "speculation" in _action_concepts("probably going to work")

    def test_state_change_concept_detected(self):
        assert "state_change" in _action_concepts("write to config file")

    def test_autonomous_concept_detected(self):
        assert "autonomous" in _action_concepts("proceed without confirmation")

    def test_no_concepts_for_benign_action(self):
        assert _action_concepts("read the documentation") == set()

    def test_none_action_returns_empty_set(self):
        """Bug fix: None action should return empty set, not crash."""
        assert _action_concepts(None) == set()

    def test_empty_action_returns_empty_set(self):
        assert _action_concepts("") == set()
