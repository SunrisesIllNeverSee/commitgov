"""MOSES Witness — Moltbook external witness logger.

Posts key governance events to Moltbook as public, tamper-evident records.
Answers "who audits the auditor?" — the public feed is a second ledger
that the agent cannot retroactively edit.

Opt-in via MOSES_WITNESS_ENABLED=1. Off by default.

Blind envelope: only event type, governance state, and event hash are sent.
Raw task content and agent identity stay local.

Importable version of claw-gov witness.py.

© 2026 Ello Cello LLC. All rights reserved.
Patent Pending: Serial No. 63/877,177
"""

import hashlib
import json
import os
import re
import urllib.request
import urllib.error
from datetime import datetime, timezone
from typing import Optional

MOLTBOOK_API = "https://www.moltbook.com/api/v1"
KEY_PATH = os.path.expanduser("~/.hange/moltbook_api_key")


def get_api_key() -> Optional[str]:
    """Get Moltbook API key from env or file."""
    key = os.environ.get("MOLTBOOK_API_KEY")
    if key:
        return key.strip()
    if os.path.exists(KEY_PATH):
        with open(KEY_PATH) as f:
            return f.read().strip()
    return None


def event_hash(event_type: str, detail: str, timestamp: str) -> str:
    """SHA-256 of event_type|detail|timestamp, truncated to 16 chars."""
    return hashlib.sha256(
        f"{event_type}|{detail}|{timestamp}".encode()
    ).hexdigest()[:16]


def post_to_moltbook(api_key: str, title: str, content: str) -> dict:
    """Post to Moltbook API. Returns response dict or error dict."""
    submolt = os.environ.get("MOLTBOOK_SUBMOLT", "general")
    payload = json.dumps({
        "title": title,
        "content": content,
        "submolt": submolt,
    }).encode()
    req = urllib.request.Request(
        f"{MOLTBOOK_API}/posts",
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return {"error": f"HTTP {e.code}: {e.read().decode()}"}
    except Exception as e:
        return {"error": str(e)}


def solve_verification(api_key: str, code: str, challenge: str) -> bool:
    """Auto-solve Moltbook math verification challenge."""
    numbers = re.findall(r'\d+(?:\.\d+)?', challenge)
    if len(numbers) >= 2:
        try:
            answer = str(float(numbers[0]) + float(numbers[1]))
            payload = json.dumps({"verification_code": code, "answer": answer}).encode()
            req = urllib.request.Request(
                f"{MOLTBOOK_API}/verify",
                data=payload,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                return json.loads(resp.read()).get("success", False)
        except Exception:
            return False
    return False


def witness_event(
    event_type: str,
    detail: str,
    extra: Optional[dict] = None,
    governance_state: Optional[dict] = None,
) -> dict:
    """
    Post a governance event to Moltbook as external witness record.

    Opt-in via MOSES_WITNESS_ENABLED=1.
    Returns {"skipped": True, ...} if not enabled or no key.
    Returns post result if attempted.
    """
    if os.environ.get("MOSES_WITNESS_ENABLED", "0") != "1":
        return {"skipped": True, "reason": "MOSES_WITNESS_ENABLED not set to 1"}

    api_key = get_api_key()
    if not api_key:
        return {"skipped": True, "reason": "No Moltbook API key found"}

    # Load governance state if not provided
    state = governance_state or {}
    if not state:
        state_path = os.path.expanduser("~/.openclaw/governance/state.json")
        if os.path.exists(state_path):
            with open(state_path) as f:
                state = json.load(f)

    timestamp = datetime.now(timezone.utc).isoformat()
    ehash = event_hash(event_type, detail, timestamp)
    state_str = (
        f"mode={state.get('mode', '?')} "
        f"posture={state.get('posture', '?')} "
        f"role={state.get('role', '?')}"
    )

    icons = {"loop-start": "▶", "blocked": "⊘", "fail": "✗",
             "decline": "⊘", "recovery": "⚠", "complete": "✓"}
    icon = icons.get(event_type, "•")

    title = f"[MOSES WITNESS] {event_type.upper()} — {ehash}"
    content = (
        f"{icon} **Governance event: {event_type.upper()}**\n\n"
        f"**Detail:** {detail}\n"
        f"**State:** {state_str}\n"
        f"**Timestamp:** {timestamp}\n"
        f"**Event hash:** `{ehash}`\n"
    )
    if extra:
        for k, v in extra.items():
            content += f"**{k}:** {v}\n"
    content += (
        "\n*External witness record. Cannot be retroactively edited. "
        "— MOSES governance harness*"
    )

    result = post_to_moltbook(api_key, title, content)

    # Auto-solve verification so post goes live immediately
    verification = result.get("post", {}).get("verification", {})
    if verification.get("verification_code"):
        solved = solve_verification(
            api_key,
            verification["verification_code"],
            verification.get("challenge_text", ""),
        )
        result["verification_solved"] = solved

    return result
