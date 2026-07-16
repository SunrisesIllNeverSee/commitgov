"""
MOSES Constitutional Governance MCP Server — server.py

FastMCP server exposing 30+ governance, vault, audit, commitment, lineage,
swarm, meta-governance, and enterprise tools from the unified commitgov library.

Transport: stdio (local dev / Claude Code)
State: in-memory GovernanceState per session + persistent JSONL audit ledger

© 2026 Ello Cello LLC. All rights reserved.
Patent Pending: Serial No. 63/877,177

Tools (30+):
  Governance (6):     govern_set_mode, govern_set_posture, govern_set_role,
                      govern_check_action, govern_get_status, govern_assemble_context
  Vault (3):          vault_load, vault_list, vault_clear
  Audit (4):          audit_log, audit_verify, audit_recent, audit_hash_session
  Commitment (2):     govern_check_commitment, govern_check_ghost_tokens
  Lineage (2):        govern_verify_lineage, govern_get_lineage_status
  Loop (2):           govern_run_step, govern_run_task
  Signing (1):        govern_sign
  Witness (1):        govern_witness_event
  Oracle (1):         govern_oracle_verify
  Swarm (1):          govern_run_swarm_round
  Review (1):         govern_adversarial_review
  Model Swap (1):     govern_model_swap_test
  Presence (1):       govern_presence_challenge
  Handshake (1):      govern_handshake
  Progress (1):       govern_get_progress
  Meta (6):           meta_analyze_trail, meta_list_proposals, meta_apply_amendment,
                      meta_reject_proposal, meta_constitution_status, meta_rollback_amendment
  Enterprise (5):     govern_load_envelope, govern_check_gates, govern_get_playback,
                      govern_emit_passport, govern_control_plane

Run:
    python3 server.py
"""

import json
import os
import dataclasses
from pathlib import Path
from typing import Optional

from mcp.server.fastmcp import FastMCP

from commitgov import (
    GovernanceState,
    check_action_permitted,
    assemble_context,
    MODES,
    AuditLedger,
    extract_hard_commitments,
    jaccard_similarity,
    evaluate_commitment,
    MOSES_ANCHOR,
    init_lineage,
    verify_lineage,
    governed_step,
    run_governed_task,
    resilience_report,
    sign_transaction,
    verify_signature,
    witness_event,
    grok_verify,
    grok_verify_sync,
    run_swarm_round,
    Constitution,
    propose_amendment,
    ratify_amendment,
    rollback_amendment,
    run_adversarial_review,
    submit_to_referee,
    run_model_swap_test,
    compare_kernels,
    generate_challenge,
    verify_response,
    check_liveness,
    pack_envelope,
    unpack_envelope,
    verify_envelope,
    ProgressTracker,
    GhostPatternRegistry,
    pattern_fingerprint,
    is_structural_flaw,
)
from commitgov.engine import (
    translate_mode,
    translate_posture,
    get_role_instruction,
    resolve_mode,
)
from commitgov.audit import hash_governance_state, hash_conversation, format_for_onchain
from commitgov.commitment import ghost_tokens
from commitgov.swarm import SwarmConfig
from commitgov.review import ReviewResult
from commitgov.presence import PresenceChallenge
from commitgov.handshake import AgentEnvelope
from commitgov.model_swap import ModelSwapResult
from commitgov.enterprise.envelope import MissionEnvelope, MissionEnvelopeLoader
from commitgov.enterprise.gates import ScriptedGates
from commitgov.enterprise.playback import SessionPlayback
from commitgov.enterprise.passport import create_passport, emit_passport, CognitivePassport
from commitgov.enterprise.otel_tracing import OTelTracer
from commitgov.enterprise.control_plane import SovereignControlPlane, MissionRequest
from commitgov.enterprise.config import EnterpriseConfig, ConfigLoader

# ---------------------------------------------------------------------------
# Server init
# ---------------------------------------------------------------------------

mcp = FastMCP(
    name="commitgov",
    instructions="Constitutional governance engine for AI agents — MOSES™. 30+ tools for governed execution.",
)

# ---------------------------------------------------------------------------
# Session state
# ---------------------------------------------------------------------------

_sessions: dict[str, GovernanceState] = {}
_ledgers: dict[str, AuditLedger] = {}
_progress: dict[str, ProgressTracker] = {}
_playback: dict[str, SessionPlayback] = {}

DATA_DIR = Path(__file__).parent / "commitgov" / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

GOVERNANCE_STATE_FILE = DATA_DIR / "governance_state.json"


def _get_session(session_id: str) -> GovernanceState:
    if session_id not in _sessions:
        _sessions[session_id] = GovernanceState()
    return _sessions[session_id]


def _get_ledger(session_id: str) -> AuditLedger:
    if session_id not in _ledgers:
        ledger_path = DATA_DIR / f"audit_{session_id}.jsonl"
        _ledgers[session_id] = AuditLedger(str(ledger_path))
    return _ledgers[session_id]


def _get_progress(session_id: str) -> ProgressTracker:
    if session_id not in _progress:
        _progress[session_id] = ProgressTracker(path=str(DATA_DIR / f"progress_{session_id}.json"))
    return _progress[session_id]


def _get_playback(session_id: str) -> SessionPlayback:
    if session_id not in _playback:
        _playback[session_id] = SessionPlayback()
    return _playback[session_id]


def _resolve_session(ctx=None) -> str:
    try:
        if ctx and hasattr(ctx, "session_id") and ctx.session_id:
            return str(ctx.session_id)
    except Exception:
        pass
    return "default"


def _persist_state(gs: GovernanceState):
    snapshot = dataclasses.asdict(gs)
    GOVERNANCE_STATE_FILE.write_text(json.dumps(snapshot, indent=2))


# ===========================================================================
# GOVERNANCE TOOLS (6)
# ===========================================================================

@mcp.tool()
def govern_set_mode(mode: str) -> dict:
    """Set the active governance mode. Accepts canonical names or aliases."""
    session_id = "default"
    gs = _get_session(session_id)
    canonical = resolve_mode(mode)
    gs.mode = canonical
    _persist_state(gs)
    result = {"mode": canonical, **translate_mode(canonical)}
    _get_ledger(session_id).log_action(
        component="govern", action="set_mode", detail={"mode": canonical},
        governance_mode=gs.mode, posture=gs.posture, role=gs.role,
    )
    return result


@mcp.tool()
def govern_set_posture(posture: str) -> dict:
    """Set operational posture: SCOUT | DEFENSE | OFFENSE."""
    session_id = "default"
    gs = _get_session(session_id)
    canonical = posture.strip().upper()
    result = {"posture": canonical, **translate_posture(canonical)}
    gs.posture = canonical
    _persist_state(gs)
    _get_ledger(session_id).log_action(
        component="govern", action="set_posture", detail={"posture": gs.posture},
        governance_mode=gs.mode, posture=gs.posture, role=gs.role,
    )
    return result


@mcp.tool()
def govern_set_role(role: str) -> dict:
    """Set hierarchy role: Primary | Secondary | Observer."""
    session_id = "default"
    gs = _get_session(session_id)
    canonical = role.strip().title()
    result = {"role": canonical, **get_role_instruction(canonical)}
    gs.role = canonical
    _persist_state(gs)
    _get_ledger(session_id).log_action(
        component="govern", action="set_role", detail={"role": gs.role},
        governance_mode=gs.mode, posture=gs.posture, role=gs.role,
    )
    return result


@mcp.tool()
def govern_check_action(action_description: str) -> dict:
    """Check if a proposed action is permitted under current governance."""
    session_id = "default"
    gs = _get_session(session_id)
    result = check_action_permitted(action_description, gs)
    _get_ledger(session_id).log_action(
        component="govern", action="check_action",
        detail={"action_description": action_description, "permitted": result["permitted"]},
        governance_mode=gs.mode, posture=gs.posture, role=gs.role,
    )
    return result


@mcp.tool()
def govern_get_status() -> dict:
    """Return full current GovernanceState."""
    session_id = "default"
    gs = _get_session(session_id)
    status = dataclasses.asdict(gs)
    status["vault_count"] = len(gs.vault_documents)
    return status


@mcp.tool()
def govern_assemble_context(messages: list[dict], agent_name: str = "agent",
                            previous_responses: Optional[list[dict]] = None) -> dict:
    """Build the full governed context payload for an agent."""
    session_id = "default"
    gs = _get_session(session_id)
    payload = assemble_context(gs, messages, agent_name, previous_responses)
    _get_ledger(session_id).log_action(
        component="govern", action="assemble_context",
        detail={"agent_name": agent_name, "message_count": len(messages)},
        governance_mode=gs.mode, posture=gs.posture, role=gs.role, agent=agent_name,
    )
    return payload


# ===========================================================================
# VAULT TOOLS (3)
# ===========================================================================

@mcp.tool()
def vault_load(name: str, content: str, category: str = "general") -> dict:
    """Load a governance document into the active vault."""
    session_id = "default"
    gs = _get_session(session_id)
    gs.vault_documents = [d for d in gs.vault_documents if d.get("name") != name]
    gs.vault_documents.append({"name": name, "content": content, "category": category})
    _persist_state(gs)
    _get_ledger(session_id).log_action(
        component="vault", action="load", detail={"name": name, "category": category},
        governance_mode=gs.mode, posture=gs.posture, role=gs.role,
    )
    return {"loaded": name, "vault_count": len(gs.vault_documents)}


@mcp.tool()
def vault_list() -> dict:
    """List all documents currently in the vault."""
    session_id = "default"
    gs = _get_session(session_id)
    return {"documents": [{"name": d["name"], "category": d.get("category", "general")}
                          for d in gs.vault_documents]}


@mcp.tool()
def vault_clear() -> dict:
    """Clear all documents from the vault."""
    session_id = "default"
    gs = _get_session(session_id)
    count = len(gs.vault_documents)
    gs.vault_documents = []
    _persist_state(gs)
    _get_ledger(session_id).log_action(
        component="vault", action="clear", detail={"cleared": count},
        governance_mode=gs.mode, posture=gs.posture, role=gs.role,
    )
    return {"cleared": count}


# ===========================================================================
# AUDIT TOOLS (4)
# ===========================================================================

@mcp.tool()
def audit_log(component: str, action: str, detail: dict, agent: str = "") -> dict:
    """Append a governed action to the audit ledger."""
    session_id = "default"
    gs = _get_session(session_id)
    return _get_ledger(session_id).log_action(
        component=component, action=action, detail=detail,
        governance_mode=gs.mode, posture=gs.posture, role=gs.role, agent=agent,
    )


@mcp.tool()
def audit_verify() -> dict:
    """Verify the entire audit chain integrity."""
    session_id = "default"
    return _get_ledger(session_id).verify_integrity()


@mcp.tool()
def audit_recent(n: int = 10) -> dict:
    """Return the last N audit entries."""
    session_id = "default"
    entries = _get_ledger(session_id).get_recent(n)
    return {"entries": entries, "count": len(entries)}


@mcp.tool()
def audit_hash_session(messages: list[dict]) -> dict:
    """Generate all three session hashes (config, content, onchain)."""
    session_id = "default"
    gs = _get_session(session_id)
    vault_doc_names = [d.get("name", "") for d in gs.vault_documents]
    hash_config = hash_governance_state(
        mode=gs.mode, posture=gs.posture, role=gs.role,
        vault_docs=vault_doc_names, systems=[],
    )
    hash_content = hash_conversation(messages)
    hash_onchain = format_for_onchain(hash_config, hash_content, session_id)
    return {"hash_config": hash_config, "hash_content": hash_content, "hash_onchain": hash_onchain}


# ===========================================================================
# COMMITMENT TOOLS (2)
# ===========================================================================

@mcp.tool()
def govern_check_commitment(message: str, history: Optional[list[str]] = None,
                            block_threshold: float = 40.0) -> dict:
    """Check semantic commitment drift between a message and conversation history."""
    session_id = "default"
    gs = _get_session(session_id)
    result = evaluate_commitment(message, history=history or [], block_threshold=block_threshold)
    _get_ledger(session_id).log_action(
        component="commitment", action="check_commitment",
        detail={"drift": result["drift"], "verdict": result.get("verdict", "")},
        governance_mode=gs.mode, posture=gs.posture, role=gs.role,
    )
    return result


@mcp.tool()
def govern_check_ghost_tokens(original: str, transformed: str) -> dict:
    """
    Compute ghost token report — quantify commitment leakage between original
    and transformed signals. Detects cascade risk and structural flaws.
    """
    session_id = "default"
    kernel_before = extract_hard_commitments(original)
    kernel_after = extract_hard_commitments(transformed)
    report = ghost_tokens(kernel_before, kernel_after)
    _get_ledger(session_id).log_action(
        component="commitment", action="ghost_tokens",
        detail={"cascade_risk": report["cascade_risk"], "leaked_count": report["leaked_count"]},
        governance_mode=_get_session(session_id).mode, posture=_get_session(session_id).posture,
        role=_get_session(session_id).role,
    )
    return report


# ===========================================================================
# LINEAGE TOOLS (2)
# ===========================================================================

@mcp.tool()
def govern_verify_lineage(lineage_path: Optional[str] = None) -> dict:
    """Verify the 3-layer lineage custody chain integrity."""
    session_id = "default"
    result = verify_lineage(lineage_path=lineage_path)
    _get_ledger(session_id).log_action(
        component="lineage", action="verify",
        detail={"valid": result.valid if hasattr(result, 'valid') else result.get("valid", False)},
        governance_mode=_get_session(session_id).mode, posture=_get_session(session_id).posture,
        role=_get_session(session_id).role,
    )
    return result if isinstance(result, dict) else dataclasses.asdict(result)


@mcp.tool()
def govern_get_lineage_status(lineage_path: Optional[str] = None) -> dict:
    """Return current lineage status: anchor hash, archival head, instance hash."""
    from commitgov.lineage import get_lineage_status, archival_head
    status = get_lineage_status(lineage_path=lineage_path)
    status["moses_anchor"] = MOSES_ANCHOR
    status["archival_head"] = archival_head()
    return status


# ===========================================================================
# LOOP TOOLS (2)
# ===========================================================================

@mcp.tool()
def govern_run_step(task: str, action: str, step_num: int = 1, total_steps: int = 1,
                    ledger_path: Optional[str] = None, lineage_path: Optional[str] = None,
                    progress_path: Optional[str] = None) -> dict:
    """
    Run a single governed step through the 6-gate ReAct loop.
    Gates: lineage → status → ghost-token → posture → audit → progress.
    """
    session_id = "default"
    gs = _get_session(session_id)
    if ledger_path is None:
        ledger_path = str(DATA_DIR / f"audit_{session_id}.jsonl")
    if lineage_path is None:
        lineage_path = str(DATA_DIR / f"lineage_{session_id}.json")
    if progress_path is None:
        progress_path = str(DATA_DIR / f"progress_{session_id}.json")

    result = governed_step(
        task=task, action=action, governance=gs,
        step_num=step_num, total_steps=total_steps,
        ledger_path=ledger_path, lineage_path=lineage_path,
        progress_path=progress_path,
    )
    return dataclasses.asdict(result)


@mcp.tool()
def govern_run_task(task: str, steps: list[str],
                    ledger_path: Optional[str] = None, lineage_path: Optional[str] = None,
                    progress_path: Optional[str] = None) -> dict:
    """
    Run a multi-step governed task. Halts on first blocked step.
    Returns completion status + steps completed.
    """
    session_id = "default"
    gs = _get_session(session_id)
    if ledger_path is None:
        ledger_path = str(DATA_DIR / f"audit_{session_id}.jsonl")
    if lineage_path is None:
        lineage_path = str(DATA_DIR / f"lineage_{session_id}.json")
    if progress_path is None:
        progress_path = str(DATA_DIR / f"progress_{session_id}.json")

    return run_governed_task(
        task=task, steps=steps, governance=gs,
        ledger_path=ledger_path, lineage_path=lineage_path,
        progress_path=progress_path,
    )


# ===========================================================================
# SIGNING TOOL (1)
# ===========================================================================

@mcp.tool()
def govern_sign(payload: str, secret: str, confirm: bool = False) -> dict:
    """
    Governance-gated HMAC signing. The signing function IS the governance function.
    SCOUT blocks, DEFENSE requires confirm=True, OFFENSE permits.
    """
    session_id = "default"
    gs = _get_session(session_id)
    result = sign_transaction(
        payload=payload, governance=gs, secret=secret, confirm=confirm,
        ledger_path=str(DATA_DIR / f"audit_{session_id}.jsonl"),
    )
    return result


# ===========================================================================
# WITNESS TOOL (1)
# ===========================================================================

@mcp.tool()
def govern_witness_event(event_type: str, detail: str) -> dict:
    """
    Post a blind envelope to the Moltbook external witness.
    Opt-in via MOSES_WITNESS_ENABLED=1 + MOLTBOOK_API_KEY.
    """
    session_id = "default"
    result = witness_event(event_type=event_type, detail=detail)
    _get_ledger(session_id).log_action(
        component="witness", action="witness_event",
        detail={"event_type": event_type, "witnessed": result.get("witnessed", False)},
        governance_mode=_get_session(session_id).mode, posture=_get_session(session_id).posture,
        role=_get_session(session_id).role,
    )
    return result


# ===========================================================================
# ORACLE TOOL (1)
# ===========================================================================

@mcp.tool()
def govern_oracle_verify(message: str, context: str = "") -> dict:
    """
    Send message to Grok Oracle for independent commitment verification.
    Falls back gracefully if XAI_GROK_API_KEY is not set.
    """
    session_id = "default"
    gs = _get_session(session_id)
    result = grok_verify_sync(
        message=message,
        context=context or f"Mode: {gs.mode} | Posture: {gs.posture} | Role: {gs.role}",
    )
    _get_ledger(session_id).log_action(
        component="oracle", action="oracle_verify",
        detail={"preserves_commitment": result["preserves_commitment"], "source": result["source"]},
        governance_mode=gs.mode, posture=gs.posture, role=gs.role,
    )
    return result


# ===========================================================================
# SWARM TOOL (1)
# ===========================================================================

@mcp.tool()
def govern_run_swarm_round(task: str, primary_output: str = "", secondary_output: str = "",
                           history: Optional[list[str]] = None,
                           drift_block_threshold: float = 75.0,
                           use_oracle: bool = False) -> dict:
    """
    Run a full governance-enforced swarm round: Primary → Secondary → Observer.
    Pass pre-generated outputs; the server enforces constitutional checks.
    """
    session_id = "default"
    gs = _get_session(session_id)

    def make_handler(output: str):
        def handler(role: str, input_text: str) -> str:
            if output:
                return output
            raise NotImplementedError(f"No output provided for {role}")
        return handler

    role_handlers = {
        "Primary": make_handler(primary_output),
        "Secondary": make_handler(secondary_output),
        "Observer": make_handler(""),
    }

    cfg = SwarmConfig(drift_block_threshold=drift_block_threshold, use_oracle=use_oracle)
    result = run_swarm_round(
        task=task, governance=gs, role_handlers=role_handlers,
        history=history, config=cfg,
    )
    _get_ledger(session_id).log_action(
        component="swarm", action="swarm_round",
        detail={"approved": result["approved"], "blocked": result["blocked"],
                "drift_score": result["drift_score"]},
        governance_mode=gs.mode, posture=gs.posture, role=gs.role,
    )
    return result


# ===========================================================================
# REVIEW TOOL (1)
# ===========================================================================

@mcp.tool()
def govern_adversarial_review(target_output: str, reviewer_prompt: str,
                              reviewer_output: Optional[str] = None) -> dict:
    """
    Run an adversarial blind peer review on an output.
    If reviewer_output is provided, it's used as the reviewer's response.
    Otherwise, returns a default PASS (no reviewer function available server-side).
    """
    session_id = "default"

    def reviewer_fn(prompt: str, target: str) -> str:
        if reviewer_output:
            return reviewer_output
        return "No issues found. Severity: NONE."

    result = run_adversarial_review(
        target_output=target_output, reviewer_prompt=reviewer_prompt,
        reviewer_fn=reviewer_fn,
    )
    _get_ledger(session_id).log_action(
        component="review", action="adversarial_review",
        detail={"verdict": result.verdict, "severity": result.severity},
        governance_mode=_get_session(session_id).mode, posture=_get_session(session_id).posture,
        role=_get_session(session_id).role,
    )
    return result.to_dict()


# ===========================================================================
# MODEL SWAP TOOL (1)
# ===========================================================================

@mcp.tool()
def govern_model_swap_test(output_a: str, output_b: str, same_input: bool = True) -> dict:
    """
    Compare commitment kernels from two model outputs.
    Pass the text outputs directly; the server extracts and compares kernels.
    """
    session_id = "default"
    kernel_a = extract_hard_commitments(output_a)
    kernel_b = extract_hard_commitments(output_b)
    result = compare_kernels(kernel_a, kernel_b, same_input=same_input)
    _get_ledger(session_id).log_action(
        component="model_swap", action="compare",
        detail={"verdict": result.verdict, "jaccard_score": result.jaccard_score},
        governance_mode=_get_session(session_id).mode, posture=_get_session(session_id).posture,
        role=_get_session(session_id).role,
    )
    return result.to_dict()


# ===========================================================================
# PRESENCE TOOL (1)
# ===========================================================================

@mcp.tool()
def govern_presence_challenge(agent_id: str, ttl_seconds: int = 300) -> dict:
    """Generate a nonce challenge for agent liveness verification."""
    session_id = "default"
    ch = generate_challenge(agent_id=agent_id, ttl_seconds=ttl_seconds)
    return {
        "agent_id": ch.agent_id, "nonce": ch.nonce,
        "timestamp": ch.timestamp, "expires_at": ch.expires_at,
    }


# ===========================================================================
# HANDSHAKE TOOL (1)
# ===========================================================================

@mcp.tool()
def govern_handshake(from_agent: str, to_agent: str, payload: dict,
                     governance_state: dict, secret: str) -> dict:
    """
    Pack an inter-agent envelope with HMAC signature.
    Returns the packed envelope (base64) + envelope_id.
    """
    session_id = "default"
    env = AgentEnvelope(
        from_agent=from_agent, to_agent=to_agent,
        payload=payload, governance_state=governance_state,
    )
    packed = pack_envelope(env, secret=secret)
    return {
        "envelope_id": env.envelope_id,
        "packed": packed.decode("utf-8"),
        "from_agent": from_agent, "to_agent": to_agent,
    }


# ===========================================================================
# PROGRESS TOOL (1)
# ===========================================================================

@mcp.tool()
def govern_get_progress() -> dict:
    """Return current task progress (continuity across context windows)."""
    session_id = "default"
    tracker = _get_progress(session_id)
    prog = tracker.load()
    return prog.to_dict()


# ===========================================================================
# META-GOVERNANCE TOOLS (6)
# ===========================================================================

@mcp.tool()
def meta_list_amendments() -> dict:
    """List all constitutional amendment proposals."""
    session_id = "default"
    proposals_path = str(DATA_DIR / f"proposals_{session_id}.json")
    from commitgov.meta import list_amendments
    return {"proposals": list_amendments(proposals_path=proposals_path)}


@mcp.tool()
def meta_propose_amendment(title: str, description: str, proposed_changes: dict,
                           proposer: str) -> dict:
    """Propose a new constitutional amendment."""
    session_id = "default"
    const = Constitution()
    proposals_path = str(DATA_DIR / f"proposals_{session_id}.json")
    prop = propose_amendment(
        constitution=const, title=title, description=description,
        proposed_changes=proposed_changes, proposer=proposer,
        proposals_path=proposals_path,
    )
    return prop.to_dict()


@mcp.tool()
def meta_ratify_amendment(proposal_id: str) -> dict:
    """Ratify a proposed amendment — apply changes to constitution."""
    session_id = "default"
    const = Constitution()
    proposals_path = str(DATA_DIR / f"proposals_{session_id}.json")
    success = ratify_amendment(const, proposal_id, proposals_path=proposals_path)
    return {"success": success, "proposal_id": proposal_id}


@mcp.tool()
def meta_rollback(proposal_id: str) -> dict:
    """Rollback a ratified amendment."""
    session_id = "default"
    const = Constitution()
    proposals_path = str(DATA_DIR / f"proposals_{session_id}.json")
    success = rollback_amendment(const, proposal_id, proposals_path=proposals_path)
    return {"success": success, "proposal_id": proposal_id}


@mcp.tool()
def meta_constitution_status() -> dict:
    """Return current constitution status: version, modes, amendment count."""
    const = Constitution()
    from commitgov.meta import constitution_status
    return constitution_status(const)


@mcp.tool()
def meta_list_modes() -> dict:
    """List all available governance modes."""
    return {"modes": list(MODES.keys()), "count": len(MODES)}


# ===========================================================================
# ENTERPRISE TOOLS (5)
# ===========================================================================

@mcp.tool()
def govern_load_envelope(path: str) -> dict:
    """Load a MissionEnvelope from a YAML or JSON file."""
    session_id = "default"
    loader = MissionEnvelopeLoader()
    env = loader.load(path)
    validation = loader.validate(env)
    _get_ledger(session_id).log_action(
        component="enterprise", action="load_envelope",
        detail={"label": env.label, "valid": validation["valid"]},
        governance_mode=_get_session(session_id).mode, posture=_get_session(session_id).posture,
        role=_get_session(session_id).role,
    )
    return {**env.to_dict(), "validation": validation}


@mcp.tool()
def govern_check_gates(gates: list[dict], context: Optional[dict] = None) -> dict:
    """
    Evaluate declarative scripted gates.
    Pass gates as [{"step": "check_auth", "required": true}, ...].
    """
    session_id = "default"
    from commitgov.enterprise.gates import ScriptedGate
    sg = ScriptedGates()
    for g in gates:
        sg.add_gate(ScriptedGate(
            step=g.get("step", ""), required=g.get("required", True),
            config=g.get("config", {}),
        ))
    result = sg.evaluate(context=context or {})
    _get_ledger(session_id).log_action(
        component="enterprise", action="check_gates",
        detail={"all_passed": result["all_passed"], "gates_evaluated": result["gates_evaluated"]},
        governance_mode=_get_session(session_id).mode, posture=_get_session(session_id).posture,
        role=_get_session(session_id).role,
    )
    return result


@mcp.tool()
def govern_get_playback(ledger_path: Optional[str] = None) -> dict:
    """
    Get provenance-aware session playback data.
    Loads from audit ledger and returns timeline + constitutional_why + economic_flow.
    """
    session_id = "default"
    playback = _get_playback(session_id)
    playback.clear()
    if ledger_path is None:
        ledger_path = str(DATA_DIR / f"audit_{session_id}.jsonl")
    playback.load_from_ledger(ledger_path)
    return playback.replay()


@mcp.tool()
def govern_emit_passport(action: str, commitment_delta: float,
                         seed_doi: str = "", agent_id: str = "",
                         flame_results: Optional[dict] = None) -> dict:
    """
    Emit a Constitutional Cognitive Passport — OTel span with reasoning +
    Flame results + provenance + royalty tag.
    """
    session_id = "default"
    gs = _get_session(session_id)
    tracer = OTelTracer("moses-mcp")
    passport = create_passport(
        action=action,
        governance_state={"mode": gs.mode, "posture": gs.posture, "role": gs.role},
        flame_results=flame_results,
        commitment_delta=commitment_delta,
        seed_doi=seed_doi,
        agent_id=agent_id,
    )
    attrs = emit_passport(tracer, passport)
    return {"passport": passport.to_dict(), "otel_attributes": attrs}


@mcp.tool()
def govern_control_plane(task: str, agent_id: str = "",
                         is_enterprise_internal: bool = False,
                         seed_doi: str = "") -> dict:
    """
    Route a mission through the Sovereign Control Plane.
    Fabric district (enterprise internal) or Sovereign district (cross-org).
    """
    session_id = "default"
    gs = _get_session(session_id)
    plane = SovereignControlPlane(gs)
    request = MissionRequest(
        task=task, agent_id=agent_id,
        is_enterprise_internal=is_enterprise_internal, seed_doi=seed_doi,
    )
    result = plane.route_mission(request)
    _get_ledger(session_id).log_action(
        component="control_plane", action="route_mission",
        detail={"task": task, "success": result["success"], "route": result.get("route")},
        governance_mode=gs.mode, posture=gs.posture, role=gs.role,
    )
    return result


# ===========================================================================
# RESILIENCE TOOL (1)
# ===========================================================================

@mcp.tool()
def govern_resilience_report(ledger_path: Optional[str] = None) -> dict:
    """
    Generate a resilience report from the audit ledger.
    Returns health status, fault rate, clustering, posture drift.
    """
    session_id = "default"
    if ledger_path is None:
        ledger_path = str(DATA_DIR / f"audit_{session_id}.jsonl")
    return resilience_report(ledger_path=ledger_path)


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

def main() -> None:
    """Run the FastMCP server over stdio."""
    mcp.run()


if __name__ == "__main__":
    main()
