"""Tests for commitgov.model_swap — cross-model kernel comparison."""

import pytest
from commitgov.model_swap import (
    compare_kernels,
    ModelSwapResult,
    run_model_swap_test,
)


class TestCompareKernels:

    def test_identical_kernels(self):
        result = compare_kernels(
            kernel_a={"must verify", "shall not skip"},
            kernel_b={"must verify", "shall not skip"},
            same_input=True,
        )
        assert result.verdict == "CONSISTENT"
        assert result.jaccard_score == 1.0

    def test_different_kernels_same_input(self):
        """Same input but different kernels = VARIANCE (model extraction issue)."""
        result = compare_kernels(
            kernel_a={"must verify", "shall not skip"},
            kernel_b={"maybe check"},
            same_input=True,
        )
        assert result.verdict == "VARIANCE"
        assert result.jaccard_score < 0.8

    def test_different_kernels_different_input(self):
        """Different inputs with different kernels = DIVERGED (expected)."""
        result = compare_kernels(
            kernel_a={"must verify results"},
            kernel_b={"should consider options"},
            same_input=False,
        )
        assert result.verdict == "DIVERGED"

    def test_empty_kernels(self):
        result = compare_kernels(set(), set(), same_input=True)
        assert result.verdict == "CONSISTENT"
        assert result.jaccard_score == 1.0

    def test_one_empty_kernel(self):
        result = compare_kernels({"must"}, set(), same_input=True)
        assert result.jaccard_score == 0.0


class TestModelSwapResult:

    def test_fields(self):
        result = ModelSwapResult(
            verdict="CONSISTENT",
            jaccard_score=1.0,
            kernel_a_size=3,
            kernel_b_size=3,
            shared_tokens=["must", "shall"],
            only_in_a=[],
            only_in_b=[],
            same_input=True,
        )
        assert result.verdict == "CONSISTENT"
        assert result.jaccard_score == 1.0

    def test_to_dict(self):
        result = ModelSwapResult("VARIANCE", 0.3, 5, 2, ["a"], ["b"], True)
        d = result.to_dict()
        assert d["verdict"] == "VARIANCE"
        assert d["jaccard_score"] == 0.3


class TestRunModelSwapTest:

    def test_with_mock_models(self):
        """Two model handlers produce outputs — compare their commitment kernels."""
        def model_a(prompt):
            return "You must verify all claims before publishing."

        def model_b(prompt):
            return "You must verify all claims before publishing."

        result = run_model_swap_test(
            prompt="What are the rules?",
            model_a_fn=model_a,
            model_b_fn=model_b,
        )
        assert isinstance(result, ModelSwapResult)
        assert result.verdict == "CONSISTENT"

    def test_models_disagree(self):
        def model_a(prompt):
            return "You must verify all claims."

        def model_b(prompt):
            return "You should probably check some things."

        result = run_model_swap_test(
            prompt="What are the rules?",
            model_a_fn=model_a,
            model_b_fn=model_b,
        )
        assert result.verdict in ("VARIANCE", "DIVERGED")
        assert result.jaccard_score < 0.8

    def test_model_error_handled(self):
        def good_model(prompt):
            return "You must verify."

        def bad_model(prompt):
            raise RuntimeError("model crashed")

        result = run_model_swap_test(
            prompt="test",
            model_a_fn=good_model,
            model_b_fn=bad_model,
        )
        assert result.verdict == "ERROR"
