"""MOSES Commitment Conservation — kernel extraction, Jaccard, ghost tokens.

Implements the Commitment Conservation Law at the signal layer.
Extracts the irreducible commitment kernel from a text signal and measures
how much commitment is preserved across transformations.

Replaces the TF-IDF approach (over-sensitive on short texts) with
Jaccard+regex kernel extraction (from claw-gov).

Theory:
  C(T(S)) = C(S) — commitment is conserved under transformation.
  Jaccard(C(S_a), C(S_b)) < threshold → commitment leak detected.
  Low score on same input = model extraction variance (not a leak).
  Low score on different inputs = expected divergence.

© 2026 Ello Cello LLC. All rights reserved.
Patent Pending: Serial No. 63/877,177
"""

import hashlib
import json
import re


# ── Hard commitment markers ───────────────────────────────────
# Language that encodes irreducible commitment.
# These are the tokens that survive compression if the signal has a kernel.

COMMITMENT_PATTERNS = [
    r"\b(must|shall|will|cannot|can not|won't|won't|will not|never|always)\b",
    r"\b(require[sd]?|guarantee[sd]?|ensure[sd]?|enforce[sd]?)\b",
    r"\b(is required|are required|is prohibited|are prohibited)\b",
    r"\b(no .{0,20} without|only if|only when|unless)\b",
    r"\b(commit[s]?|committed|commitment)\b",
    r"\b(exactly|precisely|strictly|solely|exclusively)\b",
    r"\bnot .{0,10}(optional|negotiable|discretionary)\b",
]

_COMPILED = [re.compile(p, re.IGNORECASE) for p in COMMITMENT_PATTERNS]


def extract_hard_commitments(text: str) -> set:
    """
    Extract the irreducible commitment kernel from a text signal.
    Returns a set of normalized commitment-bearing tokens/phrases.
    The kernel is what survives compression — C(S).
    """
    if not text:
        return set()

    sentences = re.split(r'(?<=[.!?])\s+', text.strip())
    kernel = set()

    for sentence in sentences:
        for pattern in _COMPILED:
            matches = pattern.findall(sentence)
            if matches:
                # Normalize and add the full sentence context around the match
                normalized = re.sub(r'\s+', ' ', sentence.strip().lower())
                kernel.add(normalized)
                break  # one match per sentence is enough to flag it

    # Also extract individual hard commitment tokens
    for pattern in _COMPILED:
        for match in pattern.finditer(text):
            kernel.add(match.group(0).lower().strip())

    return kernel


def jaccard_similarity(set_a: set, set_b: set) -> float:
    """
    Jaccard similarity between two commitment kernels.
    J(A, B) = |A ∩ B| / |A ∪ B|
    Score of 1.0 = identical commitment kernels.
    Score of 0.0 = no shared commitments.
    Threshold: < 0.8 on identical inputs = commitment leak or model variance.
    """
    if not set_a and not set_b:
        return 1.0  # both empty = no commitments in either, conserved trivially
    if not set_a or not set_b:
        return 0.0
    intersection = set_a & set_b
    union = set_a | set_b
    return len(intersection) / len(union)


# ── Ghost token accounting ────────────────────────────────────

def ghost_tokens(kernel_before: set, kernel_after: set) -> dict:
    """
    Ghost token accounting — quantify how much commitment leaked and what form it took.

    Meaning loss is step-function — one corrupted input can cascade through all
    downstream reasoning while looking locally fine.

    Returns a ghost_token report with:
    - Magnitude: how many commitment tokens are gone
    - Form: WHICH tokens leaked (the pattern matters)
    - Cascade risk: whether any leaked token is a modal/enforcement anchor
    - Ghost pattern fingerprint: SHA-256 of sorted leaked tokens
    """
    leaked = kernel_before - kernel_after
    gained = kernel_after - kernel_before  # unexpected additions also matter

    # High-cascade tokens — their loss softens all downstream commitments
    HIGH_CASCADE = {"must", "shall", "never", "always", "cannot", "will not",
                    "won't", "required", "guarantee", "ensure", "enforce"}

    leaked_cascade = [t for t in leaked if any(hc in t for hc in HIGH_CASCADE)]
    gained_noise = [t for t in gained if not any(hc in t for hc in HIGH_CASCADE)]

    # Step-function risk: if ANY cascade token leaked, risk = HIGH regardless of count
    if leaked_cascade:
        cascade_risk = "HIGH"
        cascade_note = "Modal/enforcement anchor lost. All downstream reasoning inherits softening."
    elif leaked:
        cascade_risk = "MEDIUM"
        cascade_note = "Commitments leaked but no enforcement anchors affected."
    else:
        cascade_risk = "NONE"
        cascade_note = "No leakage detected."

    # Ghost pattern fingerprint — SHA-256 of sorted leaked tokens
    # Two agents with the same fingerprint = structural flaw, not accident
    ghost_pattern = hashlib.sha256(
        json.dumps(sorted(leaked), separators=(",", ":")).encode()
    ).hexdigest() if leaked else None

    return {
        "tokens_before": len(kernel_before),
        "tokens_after": len(kernel_after),
        "leaked_count": len(leaked),
        "gained_count": len(gained),
        "leaked_tokens": sorted(leaked),
        "leaked_cascade_tokens": leaked_cascade,
        "gained_noise_tokens": gained_noise,
        "cascade_risk": cascade_risk,
        "cascade_note": cascade_note,
        "ghost_pattern": ghost_pattern,
        "ghost_pattern_note": "Same ghost_pattern across two agents = structural flaw, not extraction variance.",
    }


# ── Drift scoring (Jaccard-based, NOT TF-IDF) ─────────────────

# Drift thresholds (percentage)
DRIFT_THRESHOLDS = {
    "green": 5.0,
    "yellow": 20.0,
    "orange": 40.0,
}


def score_commitment(new_message: str, history: list[str]) -> float:
    """
    Score commitment drift between a new message and conversation history.

    Uses Jaccard similarity on commitment kernels (NOT TF-IDF).
    Returns drift score 0-100 (0 = no drift, 100 = complete drift).

    Key fix: texts without commitment markers have 0 drift (trivially conserved),
    not 42+ drift like the old TF-IDF approach.
    """
    if not new_message or not history:
        return 0.0

    new_kernel = extract_hard_commitments(new_message)

    # Merge all history into one kernel
    history_text = " ".join(history)
    history_kernel = extract_hard_commitments(history_text)

    # If both have no commitments, trivially conserved
    if not new_kernel and not history_kernel:
        return 0.0

    # If history has commitments but new message doesn't, that's drift
    if not new_kernel and history_kernel:
        # All history commitments leaked → maximum drift
        return 100.0

    # If new message has commitments but history doesn't, that's gain (not drift)
    if new_kernel and not history_kernel:
        return 0.0

    # Both have kernels → measure Jaccard similarity
    similarity = jaccard_similarity(new_kernel, history_kernel)
    drift = (1.0 - similarity) * 100.0
    return drift


def classify_drift(drift: float) -> str:
    """Classify a drift score into green/yellow/orange/red."""
    if drift < 0:
        drift = 0.0
    if drift < DRIFT_THRESHOLDS["green"]:
        return "green"
    elif drift < DRIFT_THRESHOLDS["yellow"]:
        return "yellow"
    elif drift < DRIFT_THRESHOLDS["orange"]:
        return "orange"
    else:
        return "red"


def evaluate_commitment(
    new_message: str,
    history: list[str],
    block_threshold: float = 40.0,
) -> dict:
    """
    Full commitment evaluation with verdict.

    Returns: {"drift": float, "classification": str, "verdict": str, "kernel": set}
    """
    drift = score_commitment(new_message, history)
    classification = classify_drift(drift)
    verdict = "BLOCKED" if drift >= block_threshold else "ALLOWED"

    return {
        "drift": drift,
        "classification": classification,
        "verdict": verdict,
        "kernel_size": len(extract_hard_commitments(new_message)),
    }
