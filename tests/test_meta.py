"""Tests for commitgov.meta — constitutional amendments, rollback, proposals.

TDD: tests define the contract for meta.py before implementation.
Meta-governance: how the constitution itself changes over time.
"""

import json
from pathlib import Path

import pytest
from commitgov.meta import (
    Constitution,
    AmendmentProposal,
    propose_amendment,
    ratify_amendment,
    rollback_amendment,
    constitution_status,
    list_amendments,
)


# ── Constitution ──────────────────────────────────────────────

class TestConstitution:

    def test_load_default_constitution(self):
        """Constitution loads with default modes on init."""
        const = Constitution()
        assert len(const.modes) > 0
        assert "High Security" in const.modes

    def test_get_mode(self):
        const = Constitution()
        mode = const.get_mode("High Security")
        assert mode is not None
        assert "constraints" in mode

    def test_get_nonexistent_mode(self):
        const = Constitution()
        assert const.get_mode("Nonexistent") is None

    def test_list_modes(self):
        const = Constitution()
        modes = const.list_modes()
        assert "High Security" in modes
        assert "None (Unrestricted)" in modes
        assert len(modes) >= 8

    def test_save_and_load(self, tmp_path):
        const = Constitution()
        path = tmp_path / "constitution.json"
        const.save(str(path))
        assert path.exists()
        const2 = Constitution.load(str(path))
        assert const2.list_modes() == const.list_modes()


# ── AmendmentProposal ─────────────────────────────────────────

class TestAmendmentProposal:

    def test_create_proposal(self):
        prop = AmendmentProposal(
            proposal_id="P001",
            title="Add Quarantine Mode",
            description="New mode for isolated analysis",
            proposed_changes={"add_mode": {"Quarantine": {"constraints": []}}},
            proposer="drep1",
        )
        assert prop.proposal_id == "P001"
        assert prop.status == "proposed"

    def test_proposal_has_timestamp(self):
        prop = AmendmentProposal("P001", "Test", "desc", {}, "drep1")
        assert prop.timestamp is not None

    def test_proposal_status_transitions(self):
        prop = AmendmentProposal("P001", "Test", "desc", {}, "drep1")
        assert prop.status == "proposed"
        prop.status = "ratified"
        assert prop.status == "ratified"


# ── propose_amendment ─────────────────────────────────────────

class TestProposeAmendment:

    def test_propose_creates_proposal(self, tmp_path):
        const = Constitution()
        prop = propose_amendment(
            constitution=const,
            title="Add Quarantine Mode",
            description="New mode for isolated analysis",
            proposed_changes={"add_mode": {"Quarantine": {"constraints": ["Isolate all outputs"]}}},
            proposer="drep1",
            proposals_path=str(tmp_path / "proposals.json"),
        )
        assert prop.proposal_id is not None
        assert prop.status == "proposed"

    def test_proposal_persisted(self, tmp_path):
        const = Constitution()
        proposals_path = str(tmp_path / "proposals.json")
        propose_amendment(const, "Test", "desc", {}, "drep1", proposals_path=proposals_path)
        assert Path(proposals_path).exists()


# ── ratify_amendment ──────────────────────────────────────────

class TestRatifyAmendment:

    def test_ratify_adds_mode(self, tmp_path):
        const = Constitution()
        proposals_path = str(tmp_path / "proposals.json")
        prop = propose_amendment(
            const, "Add Quarantine", "desc",
            {"add_mode": {"Quarantine": {"constraints": ["Isolate"], "prohibited": [], "priority": "isolation_first"}}},
            "drep1", proposals_path=proposals_path,
        )
        ratified = ratify_amendment(const, prop.proposal_id, proposals_path=proposals_path)
        assert ratified is True
        assert "Quarantine" in const.list_modes()

    def test_ratify_changes_status(self, tmp_path):
        const = Constitution()
        proposals_path = str(tmp_path / "proposals.json")
        prop = propose_amendment(const, "Test", "desc", {"add_mode": {"TestMode": {"constraints": []}}}, "drep1",
                                 proposals_path=proposals_path)
        ratify_amendment(const, prop.proposal_id, proposals_path=proposals_path)
        proposals = list_amendments(proposals_path=proposals_path)
        assert any(p["status"] == "ratified" for p in proposals)


# ── rollback_amendment ────────────────────────────────────────

class TestRollbackAmendment:

    def test_rollback_removes_mode(self, tmp_path):
        const = Constitution()
        proposals_path = str(tmp_path / "proposals.json")
        prop = propose_amendment(
            const, "Add Quarantine", "desc",
            {"add_mode": {"Quarantine": {"constraints": ["Isolate"], "prohibited": [], "priority": "isolation_first"}}},
            "drep1", proposals_path=proposals_path,
        )
        ratify_amendment(const, prop.proposal_id, proposals_path=proposals_path)
        assert "Quarantine" in const.list_modes()
        rollback_amendment(const, prop.proposal_id, proposals_path=proposals_path)
        assert "Quarantine" not in const.list_modes()

    def test_rollback_changes_status(self, tmp_path):
        const = Constitution()
        proposals_path = str(tmp_path / "proposals.json")
        prop = propose_amendment(const, "Test", "desc", {"add_mode": {"TestMode": {"constraints": []}}}, "drep1",
                                 proposals_path=proposals_path)
        ratify_amendment(const, prop.proposal_id, proposals_path=proposals_path)
        rollback_amendment(const, prop.proposal_id, proposals_path=proposals_path)
        proposals = list_amendments(proposals_path=proposals_path)
        assert any(p["status"] == "rolled_back" for p in proposals)


# ── constitution_status ───────────────────────────────────────

class TestConstitutionStatus:

    def test_status_returns_dict(self):
        const = Constitution()
        status = constitution_status(const)
        assert isinstance(status, dict)
        assert "mode_count" in status
        assert "modes" in status

    def test_status_lists_modes(self):
        const = Constitution()
        status = constitution_status(const)
        assert len(status["modes"]) >= 8


# ── list_amendments ───────────────────────────────────────────

class TestListAmendments:

    def test_empty_list(self, tmp_path):
        proposals = list_amendments(proposals_path=str(tmp_path / "proposals.json"))
        assert proposals == []

    def test_lists_proposals(self, tmp_path):
        const = Constitution()
        proposals_path = str(tmp_path / "proposals.json")
        propose_amendment(const, "Test1", "desc", {}, "drep1", proposals_path=proposals_path)
        propose_amendment(const, "Test2", "desc", {}, "drep2", proposals_path=proposals_path)
        proposals = list_amendments(proposals_path=proposals_path)
        assert len(proposals) == 2
