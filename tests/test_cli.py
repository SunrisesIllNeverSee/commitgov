"""Tests for the CLI — cli.py."""

import json
import subprocess
import sys
import pytest
from pathlib import Path


def _run_cli(*args) -> tuple[int, str, str]:
    """Run the CLI and return (exit_code, stdout, stderr)."""
    result = subprocess.run(
        [sys.executable, "-m", "commitgov.cli", *args],
        capture_output=True, text=True, timeout=10,
    )
    return result.returncode, result.stdout, result.stderr


class TestCLIHelp:

    def test_no_args_shows_help(self):
        code, out, err = _run_cli()
        assert code == 1
        assert "Available commands" in out or "usage" in out.lower()

    def test_help_flag(self):
        code, out, err = _run_cli("--help")
        assert code == 0
        assert "MOSES" in out or "moses" in out.lower()


class TestCLIStatus:

    def test_status(self):
        code, out, err = _run_cli("status")
        assert code == 0
        data = json.loads(out)
        assert "mode" in data
        assert "posture" in data


class TestCLISetMode:

    def test_set_mode(self):
        code, out, err = _run_cli("set-mode", "High Security")
        assert code == 0
        data = json.loads(out)
        assert data["mode"] == "High Security"

    def test_set_mode_alias(self):
        code, out, err = _run_cli("set-mode", "idk")
        assert code == 0
        data = json.loads(out)
        assert "mode" in data


class TestCLISetPosture:

    def test_set_posture(self):
        code, out, err = _run_cli("set-posture", "DEFENSE")
        assert code == 0
        data = json.loads(out)
        assert data["posture"] == "DEFENSE"


class TestCLISetRole:

    def test_set_role(self):
        code, out, err = _run_cli("set-role", "Primary")
        assert code == 0
        data = json.loads(out)
        assert data["role"] == "Primary"


class TestCLICheckAction:

    def test_check_action(self):
        _run_cli("set-mode", "None (Unrestricted)")
        _run_cli("set-posture", "OFFENSE")
        code, out, err = _run_cli("check-action", "read config file")
        assert code == 0
        data = json.loads(out)
        assert "permitted" in data


class TestCLIListModes:

    def test_list_modes(self):
        code, out, err = _run_cli("list-modes")
        assert code == 0
        data = json.loads(out)
        assert "modes" in data
        assert len(data["modes"]) >= 8


class TestCLIConstitution:

    def test_constitution(self):
        code, out, err = _run_cli("constitution")
        assert code == 0
        data = json.loads(out)
        assert "mode_count" in data or "modes" in data


class TestCLIGhostTokens:

    def test_ghost_tokens(self):
        code, out, err = _run_cli("ghost-tokens",
                                  "You must verify all claims.",
                                  "You should probably check things.")
        assert code == 0
        data = json.loads(out)
        assert "cascade_risk" in data


class TestCLIModelSwap:

    def test_model_swap(self):
        code, out, err = _run_cli("model-swap",
                                  "You must verify all claims.",
                                  "You must verify all claims.")
        assert code == 0
        data = json.loads(out)
        assert "verdict" in data


class TestCLIPresence:

    def test_presence(self):
        code, out, err = _run_cli("presence", "agent-1")
        assert code == 0
        data = json.loads(out)
        assert "nonce" in data
        assert len(data["nonce"]) > 0


class TestCLIOracleVerify:

    def test_oracle_verify(self):
        code, out, err = _run_cli("oracle-verify", "test message")
        assert code == 0
        data = json.loads(out)
        assert "preserves_commitment" in data


class TestCLIAuditRecent:

    def test_audit_recent(self):
        code, out, err = _run_cli("audit-recent", "-n", "5")
        assert code == 0
        data = json.loads(out)
        assert "entries" in data


class TestCLILineageInit:

    def test_lineage_init(self):
        code, out, err = _run_cli("lineage-init")
        assert code == 0
        data = json.loads(out)
        assert "anchor" in data or "valid" in data or "moses_anchor" in data
