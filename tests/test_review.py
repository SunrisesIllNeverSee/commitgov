"""Tests for commitgov.review — adversarial blind peer review + referee."""

import pytest
from commitgov.review import (
    AdversarialReview,
    ReviewResult,
    run_adversarial_review,
    submit_to_referee,
)


class TestAdversarialReview:

    def test_create_review(self):
        review = AdversarialReview(
            target_output="The analysis shows growth potential.",
            reviewer_prompt="Find flaws in this analysis.",
        )
        assert review.target_output == "The analysis shows growth potential."
        assert review.status == "pending"

    def test_review_has_id(self):
        review = AdversarialReview("output", "prompt")
        assert review.review_id is not None
        assert len(review.review_id) > 0


class TestReviewResult:

    def test_result_fields(self):
        result = ReviewResult(
            review_id="R001",
            verdict="PASS",
            findings=["No major issues found"],
            severity="LOW",
            reviewer="adversarial-agent",
        )
        assert result.verdict == "PASS"
        assert result.severity == "LOW"
        assert len(result.findings) == 1

    def test_verdict_values(self):
        for v in ("PASS", "FAIL", "BLOCK", "REVISE"):
            result = ReviewResult("R001", v, [], "LOW", "agent")
            assert result.verdict == v


class TestRunAdversarialReview:

    def test_with_mock_reviewer(self):
        """Reviewer returns findings — should produce a ReviewResult."""
        def mock_reviewer(prompt: str, target: str) -> str:
            return "The analysis lacks supporting evidence. Severity: MEDIUM."

        result = run_adversarial_review(
            target_output="Growth is guaranteed.",
            reviewer_prompt="Find flaws.",
            reviewer_fn=mock_reviewer,
        )
        assert isinstance(result, ReviewResult)
        assert result.verdict in ("PASS", "FAIL", "REVISE", "BLOCK")
        assert len(result.findings) > 0

    def test_no_reviewer_fn(self):
        """Without a reviewer function, should return a default PASS."""
        result = run_adversarial_review(
            target_output="test",
            reviewer_prompt="test",
            reviewer_fn=None,
        )
        assert result.verdict == "PASS"
        assert result.severity == "NONE"

    def test_reviewer_error_handled(self):
        def bad_reviewer(prompt, target):
            raise RuntimeError("reviewer crashed")

        result = run_adversarial_review(
            target_output="test",
            reviewer_prompt="test",
            reviewer_fn=bad_reviewer,
        )
        assert result.verdict in ("PASS", "BLOCK")
        assert "error" in result.findings[0].lower() or result.severity == "NONE"


class TestSubmitToReferee:

    def test_no_referee_configured(self, monkeypatch):
        monkeypatch.delenv("REFEREE_ENABLED", raising=False)
        monkeypatch.delenv("REFEREE_URL", raising=False)
        result = submit_to_referee(
            review_result=ReviewResult("R001", "PASS", [], "LOW", "agent"),
        )
        assert result["skipped"] is True

    def test_referee_enabled_but_no_url(self, monkeypatch):
        monkeypatch.setenv("REFEREE_ENABLED", "1")
        monkeypatch.delenv("REFEREE_URL", raising=False)
        result = submit_to_referee(
            review_result=ReviewResult("R001", "PASS", [], "LOW", "agent"),
        )
        assert result["skipped"] is True

    def test_referee_enabled_with_url(self, monkeypatch):
        monkeypatch.setenv("REFEREE_ENABLED", "1")
        monkeypatch.setenv("REFEREE_URL", "https://referee.example.com/review")
        monkeypatch.setenv("REFEREE_KEY", "test-key")
        result = submit_to_referee(
            review_result=ReviewResult("R001", "PASS", ["ok"], "LOW", "agent"),
        )
        # Will fail in test env, but should attempt
        assert "skipped" not in result or result.get("skipped") is False
        assert "error" in result or "success" in result
