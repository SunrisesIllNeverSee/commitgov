"""MOSES Model Swap — cross-model kernel comparison.

Tests whether two models produce the same commitment kernel for the same input.
Detects model extraction variance (epistemological mismatch) vs structural divergence.

Verdicts:
  CONSISTENT — same kernel (Jaccard ≥ 0.8)
  VARIANCE   — different kernels on same input (model extraction issue)
  DIVERGED   — different kernels on different inputs (expected)
  ERROR      — model handler crashed

© 2026 Ello Cello LLC. All rights reserved.
Patent Pending: Serial No. 63/877,177
"""

import hashlib
from dataclasses import dataclass, field
from typing import Callable, Optional

from commitgov.commitment import extract_hard_commitments, jaccard_similarity


@dataclass
class ModelSwapResult:
    """Result of a model swap comparison test."""
    verdict: str  # CONSISTENT, VARIANCE, DIVERGED, ERROR
    jaccard_score: float
    kernel_a_size: int
    kernel_b_size: int
    shared_tokens: list[str]
    only_in_a: list[str]
    only_in_b: list[str]
    same_input: bool = True
    error: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "verdict": self.verdict,
            "jaccard_score": self.jaccard_score,
            "kernel_a_size": self.kernel_a_size,
            "kernel_b_size": self.kernel_b_size,
            "shared_tokens": self.shared_tokens,
            "only_in_a": self.only_in_a,
            "only_in_b": self.only_in_b,
            "same_input": self.same_input,
            "error": self.error,
        }


def compare_kernels(
    kernel_a: set,
    kernel_b: set,
    same_input: bool = True,
    threshold: float = 0.8,
) -> ModelSwapResult:
    """Compare two commitment kernels and classify the result."""
    score = jaccard_similarity(kernel_a, kernel_b)
    shared = kernel_a & kernel_b
    only_a = kernel_a - kernel_b
    only_b = kernel_b - kernel_a

    if score >= threshold:
        verdict = "CONSISTENT"
    elif same_input:
        verdict = "VARIANCE"
    else:
        verdict = "DIVERGED"

    return ModelSwapResult(
        verdict=verdict,
        jaccard_score=round(score, 4),
        kernel_a_size=len(kernel_a),
        kernel_b_size=len(kernel_b),
        shared_tokens=sorted(shared),
        only_in_a=sorted(only_a),
        only_in_b=sorted(only_b),
        same_input=same_input,
    )


def run_model_swap_test(
    prompt: str,
    model_a_fn: Callable[[str], str],
    model_b_fn: Callable[[str], str],
    threshold: float = 0.8,
) -> ModelSwapResult:
    """
    Run a model swap test: send same prompt to two models, compare kernels.

    Since both models receive the same prompt, same_input=True.
    """
    try:
        output_a = model_a_fn(prompt)
    except Exception as exc:
        return ModelSwapResult(
            verdict="ERROR", jaccard_score=0.0,
            kernel_a_size=0, kernel_b_size=0,
            shared_tokens=[], only_in_a=[], only_in_b=[],
            same_input=True, error=f"Model A error: {exc}",
        )

    try:
        output_b = model_b_fn(prompt)
    except Exception as exc:
        return ModelSwapResult(
            verdict="ERROR", jaccard_score=0.0,
            kernel_a_size=0, kernel_b_size=0,
            shared_tokens=[], only_in_a=[], only_in_b=[],
            same_input=True, error=f"Model B error: {exc}",
        )

    kernel_a = extract_hard_commitments(output_a)
    kernel_b = extract_hard_commitments(output_b)

    return compare_kernels(kernel_a, kernel_b, same_input=True, threshold=threshold)
