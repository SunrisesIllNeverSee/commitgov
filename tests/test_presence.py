"""Tests for commitgov.presence — nonce challenge/response."""

import time
import pytest
from commitgov.presence import (
    PresenceChallenge,
    generate_challenge,
    verify_response,
    check_liveness,
)


class TestPresenceChallenge:

    def test_generate_challenge(self):
        ch = generate_challenge(agent_id="agent-1")
        assert isinstance(ch, PresenceChallenge)
        assert ch.agent_id == "agent-1"
        assert ch.nonce is not None
        assert len(ch.nonce) > 0
        assert ch.timestamp > 0

    def test_challenge_has_expiry(self):
        ch = generate_challenge("agent-1", ttl_seconds=60)
        assert ch.expires_at > ch.timestamp
        assert ch.expires_at - ch.timestamp == 60

    def test_challenge_is_unique(self):
        ch1 = generate_challenge("agent-1")
        ch2 = generate_challenge("agent-1")
        assert ch1.nonce != ch2.nonce


class TestVerifyResponse:

    def test_valid_response(self):
        ch = generate_challenge("agent-1")
        # Response is HMAC of nonce with agent's secret
        import hashlib
        import hmac
        secret = "agent-secret"
        response = hmac.new(secret.encode(), ch.nonce.encode(), hashlib.sha256).hexdigest()
        result = verify_response(ch, response, secret)
        assert result["valid"] is True

    def test_invalid_response(self):
        ch = generate_challenge("agent-1")
        result = verify_response(ch, "fake-response", "secret")
        assert result["valid"] is False

    def test_wrong_secret(self):
        import hashlib
        import hmac
        ch = generate_challenge("agent-1")
        response = hmac.new(b"wrong-secret", ch.nonce.encode(), hashlib.sha256).hexdigest()
        result = verify_response(ch, response, "right-secret")
        assert result["valid"] is False

    def test_expired_challenge(self):
        ch = generate_challenge("agent-1", ttl_seconds=-1)  # already expired
        result = verify_response(ch, "any-response", "secret")
        assert result["valid"] is False
        assert "expired" in result["reason"].lower()


class TestCheckLiveness:

    def test_recent_activity_alive(self):
        result = check_liveness(last_seen=time.time())
        assert result["alive"] is True

    def test_old_activity_dead(self):
        result = check_liveness(last_seen=time.time() - 3600)  # 1 hour ago
        assert result["alive"] is False

    def test_never_seen(self):
        result = check_liveness(last_seen=None)
        assert result["alive"] is False

    def test_custom_threshold(self):
        result = check_liveness(last_seen=time.time() - 30, threshold_seconds=60)
        assert result["alive"] is True
        result = check_liveness(last_seen=time.time() - 90, threshold_seconds=60)
        assert result["alive"] is False
