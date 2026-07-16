"""MOSES Adversarial Review — blind peer review + external referee.

Automated red-team: an adversarial reviewer examines outputs for flaws
before they're accepted. Optional external referee forwards results to
an independent reviewer service.

© 2026 Ello Cello LLC. All rights reserved.
Patent Pending: Serial No. 63/877,177
"""

import hashlib
import json
import os
import urllib.request
import urllib.error
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Optional


@dataclass
class AdversarialReview:
    """A pending or completed adversarial review."""
    target_output: str
    reviewer_prompt: str
    review_id: str = field(default_factory=lambda: hashlib.sha256(str(datetime.now(timezone.utc).timestamp()).encode()).hexdigest()[:12])
    status: str = "pending"
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass
class ReviewResult:
    """Result of an adversarial review."""
    review_id: str
    verdict: str  # PASS, FAIL, BLOCK, REVISE
    findings: list[str]
    severity: str  # NONE, LOW, MEDIUM, HIGH, CRITICAL
    reviewer: str
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "review_id": self.review_id,
            "verdict": self.verdict,
            "findings": self.findings,
            "severity": self.severity,
            "reviewer": self.reviewer,
            "timestamp": self.timestamp,
        }


def _classify_severity(text: str) -> str:
    """Classify severity from reviewer output text."""
    text_lower = text.lower()
    if "critical" in text_lower:
        return "CRITICAL"
    if "high" in text_lower:
        return "HIGH"
    if "medium" in text_lower:
        return "MEDIUM"
    if "low" in text_lower:
        return "LOW"
    return "NONE"


def _classify_verdict(text: str, severity: str) -> str:
    """Classify verdict from reviewer output + severity."""
    text_lower = text.lower()
    if "block" in text_lower or severity == "CRITICAL":
        return "BLOCK"
    if "fail" in text_lower or severity == "HIGH":
        return "FAIL"
    if "revise" in text_lower or severity == "MEDIUM":
        return "REVISE"
    return "PASS"


def run_adversarial_review(
    target_output: str,
    reviewer_prompt: str,
    reviewer_fn: Optional[Callable[[str, str], str]] = None,
) -> ReviewResult:
    """
    Run an adversarial review on target_output.

    Args:
        target_output: The output to review.
        reviewer_prompt: Instructions for the reviewer.
        reviewer_fn: Callable(prompt, target) → str. If None, returns default PASS.

    Returns:
        ReviewResult with verdict, findings, severity.
    """
    review = AdversarialReview(target_output=target_output, reviewer_prompt=reviewer_prompt)

    if reviewer_fn is None:
        return ReviewResult(
            review_id=review.review_id,
            verdict="PASS",
            findings=["No reviewer function provided — default PASS"],
            severity="NONE",
            reviewer="none",
        )

    try:
        review_output = reviewer_fn(reviewer_prompt, target_output)
        severity = _classify_severity(review_output)
        verdict = _classify_verdict(review_output, severity)
        findings = [line.strip() for line in review_output.split("\n") if line.strip()]

        return ReviewResult(
            review_id=review.review_id,
            verdict=verdict,
            findings=findings,
            severity=severity,
            reviewer="adversarial-agent",
        )
    except Exception as exc:
        return ReviewResult(
            review_id=review.review_id,
            verdict="BLOCK",
            findings=[f"Reviewer error: {exc}"],
            severity="HIGH",
            reviewer="adversarial-agent",
        )


def submit_to_referee(
    review_result: ReviewResult,
    referee_url: Optional[str] = None,
    referee_key: Optional[str] = None,
) -> dict:
    """
    Submit review result to external referee service.

    Opt-in via REFEREE_ENABLED=1 + REFEREE_URL.
    Returns {"skipped": True} if not configured.
    """
    enabled = os.environ.get("REFEREE_ENABLED", "0") == "1"
    url = referee_url or os.environ.get("REFEREE_URL")
    key = referee_key or os.environ.get("REFEREE_KEY")

    if not enabled:
        return {"skipped": True, "reason": "REFEREE_ENABLED not set to 1"}
    if not url:
        return {"skipped": True, "reason": "REFEREE_URL not set"}

    payload = json.dumps(review_result.to_dict()).encode()
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Authorization": f"Bearer {key}" if key else "",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return {"error": f"HTTP {e.code}: {e.read().decode()}"}
    except Exception as e:
        return {"error": str(e)}
