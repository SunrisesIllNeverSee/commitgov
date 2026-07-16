"""pytest conftest — shared fixtures for MOSES governance tests."""

import pytest
import tempfile
import os
from pathlib import Path


@pytest.fixture
def tmp_ledger(tmp_path):
    """Provide a temporary audit ledger path."""
    return str(tmp_path / "audit.jsonl")


@pytest.fixture
def tmp_lineage(tmp_path):
    """Provide a temporary lineage file path."""
    return str(tmp_path / "lineage.json")


@pytest.fixture
def tmp_governance_dir(tmp_path):
    """Provide a temporary governance state directory."""
    gov_dir = tmp_path / "governance"
    gov_dir.mkdir()
    return str(gov_dir)
