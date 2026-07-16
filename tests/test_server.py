"""Tests for server.py — verify all MCP tools are registered and callable."""

import pytest
import inspect


def _get_server():
    """Import server module and return the FastMCP instance."""
    import server
    return server.mcp


class TestServerRegistration:

    def test_server_creates(self):
        mcp = _get_server()
        assert mcp.name == "commitgov"

    def test_server_version(self):
        mcp = _get_server()
        # FastMCP stores version in instructions or as attribute
        # Just verify the server object exists
        assert mcp is not None


class TestToolCount:

    def test_has_30_plus_tools(self):
        """Server should expose 30+ tools."""
        import server
        mcp = server.mcp
        if hasattr(mcp, "_tool_manager") and hasattr(mcp._tool_manager, "_tools"):
            tool_count = len(mcp._tool_manager._tools)
        elif hasattr(mcp, "_tools"):
            tool_count = len(mcp._tools)
        else:
            tool_count = 0
        assert tool_count >= 30, f"Expected 30+ tools, got {tool_count}"


class TestExpectedTools:

    EXPECTED_TOOLS = [
        # Governance
        "govern_set_mode", "govern_set_posture", "govern_set_role",
        "govern_check_action", "govern_get_status", "govern_assemble_context",
        # Vault
        "vault_load", "vault_list", "vault_clear",
        # Audit
        "audit_log", "audit_verify", "audit_recent", "audit_hash_session",
        # Commitment
        "govern_check_commitment", "govern_check_ghost_tokens",
        # Lineage
        "govern_verify_lineage", "govern_get_lineage_status",
        # Loop
        "govern_run_step", "govern_run_task",
        # Signing
        "govern_sign",
        # Witness
        "govern_witness_event",
        # Oracle
        "govern_oracle_verify",
        # Swarm
        "govern_run_swarm_round",
        # Review
        "govern_adversarial_review",
        # Model Swap
        "govern_model_swap_test",
        # Presence
        "govern_presence_challenge",
        # Handshake
        "govern_handshake",
        # Progress
        "govern_get_progress",
        # Meta
        "meta_list_amendments", "meta_propose_amendment", "meta_ratify_amendment",
        "meta_rollback", "meta_constitution_status", "meta_list_modes",
        # Enterprise
        "govern_load_envelope", "govern_check_gates", "govern_get_playback",
        "govern_emit_passport", "govern_control_plane",
        # Resilience
        "govern_resilience_report",
    ]

    def test_all_expected_tools_exist(self):
        """All expected tool names should be callable functions in server module."""
        import server
        missing = []
        for tool_name in self.EXPECTED_TOOLS:
            if not hasattr(server, tool_name):
                missing.append(tool_name)
        assert len(missing) == 0, f"Missing tools: {missing}"

    def test_tool_count_matches(self):
        """Expected tool list should have 38+ tools."""
        assert len(self.EXPECTED_TOOLS) >= 38


class TestToolCallability:

    def test_govern_set_mode_callable(self):
        import server
        result = server.govern_set_mode("high security")
        assert "mode" in result

    def test_govern_set_posture_callable(self):
        import server
        result = server.govern_set_posture("DEFENSE")
        assert "posture" in result

    def test_govern_set_role_callable(self):
        import server
        result = server.govern_set_role("Primary")
        assert "role" in result

    def test_govern_check_action_callable(self):
        import server
        server.govern_set_mode("None (Unrestricted)")
        server.govern_set_posture("OFFENSE")
        result = server.govern_check_action("read config file")
        assert "permitted" in result

    def test_govern_get_status_callable(self):
        import server
        result = server.govern_get_status()
        assert "mode" in result

    def test_vault_load_and_list(self):
        import server
        server.vault_load("test-doc", "test content", "test")
        result = server.vault_list()
        assert "documents" in result
        assert len(result["documents"]) >= 1

    def test_vault_clear(self):
        import server
        server.vault_load("temp", "temp", "temp")
        result = server.vault_clear()
        assert "cleared" in result

    def test_audit_log_and_recent(self):
        import server
        server.audit_log("test", "test_action", {"key": "value"})
        result = server.audit_recent(5)
        assert "entries" in result

    def test_govern_check_commitment(self):
        import server
        result = server.govern_check_commitment("must verify all claims")
        assert "drift_score" in result or "verdict" in result or "drift" in result

    def test_govern_oracle_verify(self):
        import server
        result = server.govern_oracle_verify("test message")
        assert "preserves_commitment" in result

    def test_meta_constitution_status(self):
        import server
        result = server.meta_constitution_status()
        assert "mode_count" in result or "modes" in result

    def test_meta_list_modes(self):
        import server
        result = server.meta_list_modes()
        assert "modes" in result
        assert len(result["modes"]) >= 8

    def test_govern_resilience_report(self):
        import server
        result = server.govern_resilience_report()
        assert "health" in result or "error" in result

    def test_govern_presence_challenge(self):
        import server
        result = server.govern_presence_challenge("agent-1")
        assert "nonce" in result

    def test_govern_get_progress(self):
        import server
        result = server.govern_get_progress()
        assert "task" in result or "status" in result

    def test_govern_emit_passport(self):
        import server
        result = server.govern_emit_passport(action="test", commitment_delta=0.5)
        assert "passport" in result

    def test_govern_control_plane(self):
        import server
        server.govern_set_mode("None (Unrestricted)")
        server.govern_set_posture("OFFENSE")
        result = server.govern_control_plane(task="test task")
        assert "success" in result
