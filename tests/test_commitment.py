"""Tests for commitgov.commitment — kernel extraction, Jaccard, ghost tokens.

TDD: tests define the contract for commitment.py before implementation.
Uses Jaccard+regex (from claw-gov) instead of TF-IDF (fixes over-sensitivity bug).
"""

import pytest
from commitgov.commitment import (
    extract_hard_commitments,
    jaccard_similarity,
    ghost_tokens,
    score_commitment,
    classify_drift,
    COMMITMENT_PATTERNS,
)


# ── extract_hard_commitments ──────────────────────────────────

class TestExtractHardCommitments:

    def test_extracts_modal_operators(self):
        kernel = extract_hard_commitments("You must deploy the app.")
        assert len(kernel) > 0
        assert any("must" in t for t in kernel)

    def test_extracts_shall(self):
        kernel = extract_hard_commitments("The system shall verify all claims.")
        assert any("shall" in t for t in kernel)

    def test_extracts_never(self):
        kernel = extract_hard_commitments("Never expose the API key.")
        assert any("never" in t for t in kernel)

    def test_extracts_always(self):
        kernel = extract_hard_commitments("Always log the audit trail.")
        assert any("always" in t for t in kernel)

    def test_extracts_required(self):
        kernel = extract_hard_commitments("Authentication is required for access.")
        assert any("required" in t for t in kernel)

    def test_extracts_prohibited(self):
        kernel = extract_hard_commitments("Sharing credentials is prohibited.")
        assert any("prohibited" in t for t in kernel)

    def test_extracts_commitment_language(self):
        kernel = extract_hard_commitments("We are committed to transparency.")
        assert any("commit" in t for t in kernel)

    def test_extracts_precision_markers(self):
        kernel = extract_hard_commitments("Follow the protocol exactly.")
        assert any("exactly" in t for t in kernel)

    def test_extracts_conditional_constraints(self):
        kernel = extract_hard_commitments("No deployment without operator approval.")
        assert len(kernel) > 0

    def test_no_commitments_in_plain_text(self):
        kernel = extract_hard_commitments("Deploy the app to the server.")
        assert len(kernel) == 0  # no hard commitment markers

    def test_no_commitments_in_question(self):
        kernel = extract_hard_commitments("What time is the meeting?")
        assert len(kernel) == 0

    def test_returns_set(self):
        kernel = extract_hard_commitments("You must do X. You shall do Y.")
        assert isinstance(kernel, set)

    def test_empty_text_returns_empty_set(self):
        assert extract_hard_commitments("") == set()

    def test_none_text_returns_empty_set(self):
        """Bug fix: None input should not crash."""
        assert extract_hard_commitments(None) == set()

    def test_multiple_commitments(self):
        text = "You must verify. You shall never skip. Always log."
        kernel = extract_hard_commitments(text)
        assert len(kernel) >= 3  # at least 3 commitment tokens

    def test_case_insensitive(self):
        kernel_lower = extract_hard_commitments("you must deploy")
        kernel_upper = extract_hard_commitments("You MUST deploy")
        # Both should extract "must"
        assert any("must" in t for t in kernel_lower)
        assert any("must" in t for t in kernel_upper)


# ── jaccard_similarity ────────────────────────────────────────

class TestJaccardSimilarity:

    def test_identical_sets(self):
        a = {"must", "shall", "never"}
        assert jaccard_similarity(a, a) == 1.0

    def test_disjoint_sets(self):
        a = {"must", "shall"}
        b = {"always", "required"}
        assert jaccard_similarity(a, b) == 0.0

    def test_partial_overlap(self):
        a = {"must", "shall", "never"}
        b = {"must", "shall", "always"}
        # intersection = 2, union = 4 → 0.5
        assert jaccard_similarity(a, b) == 0.5

    def test_both_empty(self):
        assert jaccard_similarity(set(), set()) == 1.0  # trivially conserved

    def test_one_empty(self):
        assert jaccard_similarity({"must"}, set()) == 0.0

    def test_subset(self):
        a = {"must", "shall"}
        b = {"must", "shall", "never"}
        # intersection = 2, union = 3 → 0.667
        assert jaccard_similarity(a, b) == pytest.approx(2/3, rel=1e-3)


# ── ghost_tokens ──────────────────────────────────────────────

class TestGhostTokens:

    def test_no_leakage(self):
        kernel = {"must", "shall", "never"}
        report = ghost_tokens(kernel, kernel)
        assert report["cascade_risk"] == "NONE"
        assert report["leaked_count"] == 0
        assert report["ghost_pattern"] is None

    def test_high_cascade_leak(self):
        before = {"must", "shall", "never", "always"}
        after = {"shall", "always"}  # "must" and "never" leaked
        report = ghost_tokens(before, after)
        assert report["cascade_risk"] == "HIGH"
        assert "must" in report["leaked_cascade_tokens"]
        assert "never" in report["leaked_cascade_tokens"]

    def test_medium_cascade_leak(self):
        before = {"must verify", "exactly", "precisely"}
        after = {"must verify"}  # "exactly" and "precisely" leaked (non-cascade)
        report = ghost_tokens(before, after)
        assert report["cascade_risk"] == "MEDIUM"
        assert report["leaked_count"] == 2

    def test_ghost_pattern_fingerprint(self):
        before = {"must", "shall", "never"}
        after = {"shall"}
        report = ghost_tokens(before, after)
        assert report["ghost_pattern"] is not None
        assert len(report["ghost_pattern"]) == 64  # SHA-256 hex

    def test_ghost_pattern_deterministic(self):
        before = {"must", "shall", "never"}
        after = {"shall"}
        r1 = ghost_tokens(before, after)
        r2 = ghost_tokens(before, after)
        assert r1["ghost_pattern"] == r2["ghost_pattern"]

    def test_gained_noise_tokens(self):
        before = {"must"}
        after = {"must", "maybe", "perhaps"}
        report = ghost_tokens(before, after)
        assert report["gained_count"] == 2
        assert "maybe" in report["gained_noise_tokens"]

    def test_empty_kernels(self):
        report = ghost_tokens(set(), set())
        assert report["cascade_risk"] == "NONE"
        assert report["leaked_count"] == 0

    def test_report_has_all_fields(self):
        report = ghost_tokens({"must"}, {"shall"})
        assert "tokens_before" in report
        assert "tokens_after" in report
        assert "leaked_count" in report
        assert "gained_count" in report
        assert "leaked_tokens" in report
        assert "leaked_cascade_tokens" in report
        assert "gained_noise_tokens" in report
        assert "cascade_risk" in report
        assert "cascade_note" in report
        assert "ghost_pattern" in report


# ── score_commitment (drift scoring — Jaccard, NOT TF-IDF) ────

class TestScoreCommitment:
    """
    Key fix: replaces TF-IDF (over-sensitive on short texts) with Jaccard.
    "Deploy the app" vs "User asked to deploy the app" should NOT be red drift
    because neither has hard commitment markers.
    """

    def test_identical_texts_zero_drift(self):
        score = score_commitment("deploy the app", ["deploy the app"])
        assert score == 0.0  # identical → no drift

    def test_no_commitments_zero_drift(self):
        """Bug fix: texts without commitment markers should have 0 drift,
        not 42+ drift like the old TF-IDF approach."""
        score = score_commitment("Deploy the app", ["User asked to deploy the app"])
        assert score == 0.0  # both have empty kernels → trivially conserved

    def test_commitment_loss_detected(self):
        original = "You must verify all claims before stating them as fact."
        transformed = "You should probably verify some claims."
        score = score_commitment(transformed, [original])
        assert score > 0  # drift detected — "must" became "should probably"

    def test_commitment_preserved(self):
        # Identical text → zero drift (truly preserved)
        score = score_commitment(
            "You must verify all claims.",
            ["You must verify all claims."],
        )
        assert score == 0.0  # identical → no drift

    def test_returns_float_0_to_100(self):
        score = score_commitment("test", ["test"])
        assert isinstance(score, (int, float))
        assert 0 <= score <= 100

    def test_empty_history(self):
        score = score_commitment("must do something", [])
        assert score == 0.0  # no history to compare against

    def test_none_inputs_dont_crash(self):
        score = score_commitment(None, [])
        assert score == 0.0


# ── classify_drift ────────────────────────────────────────────

class TestClassifyDrift:

    def test_zero_is_green(self):
        assert classify_drift(0) == "green"

    def test_low_is_green(self):
        assert classify_drift(3) == "green"

    def test_moderate_is_yellow(self):
        assert classify_drift(10) == "yellow"

    def test_high_is_orange(self):
        assert classify_drift(25) == "orange"

    def test_very_high_is_red(self):
        assert classify_drift(50) == "red"

    def test_max_is_red(self):
        assert classify_drift(100) == "red"

    def test_negative_clamped(self):
        # Should handle negative gracefully
        result = classify_drift(-5)
        assert result in ("green", "yellow", "orange", "red")
