"""Tests for commitgov.handshake — inter-agent envelope pack/unpack/verify."""

import hashlib
import hmac
import json
import pytest
from commitgov.handshake import (
    AgentEnvelope,
    pack_envelope,
    unpack_envelope,
    verify_envelope,
)


class TestAgentEnvelope:

    def test_create_envelope(self):
        env = AgentEnvelope(
            from_agent="agent-1",
            to_agent="agent-2",
            payload={"message": "hello"},
            governance_state={"mode": "High Security", "posture": "DEFENSE"},
        )
        assert env.from_agent == "agent-1"
        assert env.to_agent == "agent-2"
        assert env.payload["message"] == "hello"

    def test_envelope_has_timestamp(self):
        env = AgentEnvelope("a", "b", {}, {})
        assert env.timestamp is not None

    def test_envelope_has_envelope_id(self):
        env = AgentEnvelope("a", "b", {}, {})
        assert env.envelope_id is not None
        assert len(env.envelope_id) > 0


class TestPackEnvelope:

    def test_pack_returns_bytes(self):
        env = AgentEnvelope("a", "b", {"msg": "hi"}, {"mode": "None (Unrestricted)"})
        packed = pack_envelope(env, secret="shared-secret")
        assert isinstance(packed, bytes)
        assert len(packed) > 0

    def test_pack_includes_signature(self):
        env = AgentEnvelope("a", "b", {"msg": "hi"}, {})
        packed = pack_envelope(env, secret="shared-secret")
        # Packed should be JSON with signature field
        data = json.loads(packed.decode())
        assert "signature" in data
        assert "envelope" in data


class TestUnpackEnvelope:

    def test_unpack_roundtrip(self):
        env = AgentEnvelope("a", "b", {"msg": "hi"}, {"mode": "None (Unrestricted)"})
        packed = pack_envelope(env, secret="shared-secret")
        unpacked = unpack_envelope(packed, secret="shared-secret")
        assert unpacked.from_agent == "a"
        assert unpacked.to_agent == "b"
        assert unpacked.payload["msg"] == "hi"

    def test_unpack_wrong_secret(self):
        env = AgentEnvelope("a", "b", {"msg": "hi"}, {})
        packed = pack_envelope(env, secret="secret-1")
        with pytest.raises((ValueError, Exception)):
            unpack_envelope(packed, secret="secret-2")

    def test_unpack_tampered(self):
        env = AgentEnvelope("a", "b", {"msg": "hi"}, {})
        packed = pack_envelope(env, secret="secret")
        # Tamper with packed data
        tampered = packed[:-5] + b"XXXXX"
        with pytest.raises((ValueError, Exception)):
            unpack_envelope(tampered, secret="secret")


class TestVerifyEnvelope:

    def test_valid_envelope(self):
        env = AgentEnvelope("a", "b", {"msg": "hi"}, {})
        packed = pack_envelope(env, secret="secret")
        result = verify_envelope(packed, secret="secret")
        assert result["valid"] is True

    def test_invalid_envelope(self):
        env = AgentEnvelope("a", "b", {"msg": "hi"}, {})
        packed = pack_envelope(env, secret="secret-1")
        result = verify_envelope(packed, secret="secret-2")
        assert result["valid"] is False

    def test_verify_returns_fields(self):
        env = AgentEnvelope("a", "b", {}, {})
        packed = pack_envelope(env, secret="s")
        result = verify_envelope(packed, secret="s")
        assert "valid" in result
        assert "from_agent" in result
        assert "to_agent" in result
