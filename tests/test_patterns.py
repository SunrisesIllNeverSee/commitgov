"""Tests for commitgov.patterns — ghost pattern registry + fingerprinting."""

import hashlib
import json
import pytest
from commitgov.patterns import (
    GhostPatternRegistry,
    GhostPattern,
    pattern_fingerprint,
    is_structural_flaw,
)


class TestPatternFingerprint:

    def test_returns_sha256_hex(self):
        fp = pattern_fingerprint(["must", "shall", "never"])
        assert len(fp) == 64
        int(fp, 16)

    def test_deterministic(self):
        fp1 = pattern_fingerprint(["must", "shall"])
        fp2 = pattern_fingerprint(["must", "shall"])
        assert fp1 == fp2

    def test_order_independent(self):
        """Fingerprint should be the same regardless of token order."""
        fp1 = pattern_fingerprint(["must", "shall"])
        fp2 = pattern_fingerprint(["shall", "must"])
        assert fp1 == fp2

    def test_empty_list(self):
        fp = pattern_fingerprint([])
        assert len(fp) == 64

    def test_different_tokens_different_fingerprint(self):
        fp1 = pattern_fingerprint(["must"])
        fp2 = pattern_fingerprint(["shall"])
        assert fp1 != fp2


class TestGhostPattern:

    def test_create_pattern(self):
        p = GhostPattern(
            fingerprint="abc123",
            leaked_tokens=["must", "never"],
            agent="agent-1",
            cascade_risk="HIGH",
        )
        assert p.fingerprint == "abc123"
        assert p.leaked_tokens == ["must", "never"]
        assert p.cascade_risk == "HIGH"

    def test_to_dict(self):
        p = GhostPattern("abc", ["must"], "agent-1", "HIGH")
        d = p.to_dict()
        assert d["fingerprint"] == "abc"
        assert d["leaked_tokens"] == ["must"]


class TestGhostPatternRegistry:

    def test_register_pattern(self, tmp_path):
        registry = GhostPatternRegistry(path=str(tmp_path / "patterns.json"))
        registry.register("fp1", ["must", "never"], "agent-1", "HIGH")
        assert len(registry.patterns) == 1

    def test_find_by_fingerprint(self, tmp_path):
        registry = GhostPatternRegistry(path=str(tmp_path / "patterns.json"))
        registry.register("fp1", ["must"], "agent-1", "HIGH")
        registry.register("fp1", ["must"], "agent-2", "HIGH")
        matches = registry.find_by_fingerprint("fp1")
        assert len(matches) == 2

    def test_no_match(self, tmp_path):
        registry = GhostPatternRegistry(path=str(tmp_path / "patterns.json"))
        matches = registry.find_by_fingerprint("nonexistent")
        assert len(matches) == 0

    def test_persistence(self, tmp_path):
        path = str(tmp_path / "patterns.json")
        registry1 = GhostPatternRegistry(path=path)
        registry1.register("fp1", ["must"], "agent-1", "HIGH")
        registry2 = GhostPatternRegistry(path=path)
        assert len(registry2.patterns) == 1


class TestIsStructuralFlaw:

    def test_same_pattern_multiple_agents(self, tmp_path):
        """Same fingerprint across 2+ agents = structural flaw."""
        registry = GhostPatternRegistry(path=str(tmp_path / "patterns.json"))
        registry.register("fp1", ["must"], "agent-1", "HIGH")
        registry.register("fp1", ["must"], "agent-2", "HIGH")
        assert is_structural_flaw(registry, "fp1") is True

    def test_single_agent_not_structural(self, tmp_path):
        registry = GhostPatternRegistry(path=str(tmp_path / "patterns.json"))
        registry.register("fp1", ["must"], "agent-1", "HIGH")
        assert is_structural_flaw(registry, "fp1") is False

    def test_no_patterns(self, tmp_path):
        registry = GhostPatternRegistry(path=str(tmp_path / "patterns.json"))
        assert is_structural_flaw(registry, "fp1") is False
