"""
MOSES Constitutional Governance CLI — cli.py

Command-line interface for the MOSES governance framework.
Wraps the core library functions for terminal usage.

Usage:
    python -m commitgov.cli <command> [options]

Commands:
    status          — Show current governance state
    set-mode        — Set governance mode
    set-posture     — Set operational posture
    set-role        — Set hierarchy role
    check-action    — Check if an action is permitted
    check-commitment — Check commitment drift
    audit-recent    — Show recent audit entries
    audit-verify    — Verify audit chain integrity
    lineage-verify  — Verify lineage custody chain
    run-step        — Run a single governed step
    run-task        — Run a multi-step governed task
    resilience      — Generate resilience report
    constitution    — Show constitution status
    list-modes      — List all governance modes
    sign            — Governance-gated HMAC signing
    oracle-verify   — Grok Oracle verification
    witness         — Post to Moltbook external witness
    ghost-tokens    — Check ghost token leakage
    model-swap      — Compare two model outputs
    presence        — Generate presence challenge
    handshake       — Pack inter-agent envelope
    progress        — Show task progress
    playback        — Get session playback data

© 2026 Ello Cello LLC. All rights reserved.
Patent Pending: Serial No. 63/877,177
"""

import argparse
import json
import sys
import os
from pathlib import Path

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
    grok_verify_sync,
    run_swarm_round,
    Constitution,
    propose_amendment,
    ratify_amendment,
    rollback_amendment,
    run_adversarial_review,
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
from commitgov.engine import resolve_mode, translate_mode, translate_posture, get_role_instruction
from commitgov.commitment import ghost_tokens
from commitgov.swarm import SwarmConfig
from commitgov.handshake import AgentEnvelope


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_LEDGER = str(DATA_DIR / "audit_default.jsonl")
DEFAULT_LINEAGE = str(DATA_DIR / "lineage.json")
DEFAULT_PROGRESS = str(DATA_DIR / "progress.json")


def _print_json(data):
    """Print data as formatted JSON."""
    if isinstance(data, (dict, list)):
        print(json.dumps(data, indent=2, default=str))
    else:
        print(data)


def _load_state() -> GovernanceState:
    """Load governance state from disk or create default."""
    state_path = DATA_DIR / "governance_state.json"
    if state_path.exists():
        data = json.loads(state_path.read_text())
        gs = GovernanceState(
            mode=data.get("mode", "None (Unrestricted)"),
            posture=data.get("posture", "OFFENSE"),
            role=data.get("role", "Primary"),
            vault_documents=data.get("vault_documents", []),
        )
        return gs
    return GovernanceState()


def _save_state(gs: GovernanceState):
    """Save governance state to disk."""
    import dataclasses
    state_path = DATA_DIR / "governance_state.json"
    state_path.write_text(json.dumps(dataclasses.asdict(gs), indent=2))


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def cmd_status(args):
    """Show current governance state."""
    gs = _load_state()
    _print_json({
        "mode": gs.mode,
        "posture": gs.posture,
        "role": gs.role,
        "vault_count": len(gs.vault_documents),
        "vault_documents": [{"name": d["name"], "category": d.get("category", "general")}
                            for d in gs.vault_documents],
    })


def cmd_set_mode(args):
    """Set governance mode."""
    gs = _load_state()
    canonical = resolve_mode(args.mode)
    gs.mode = canonical
    _save_state(gs)
    result = {"mode": canonical, **translate_mode(canonical)}
    _print_json(result)


def cmd_set_posture(args):
    """Set operational posture."""
    gs = _load_state()
    gs.posture = args.posture.upper()
    _save_state(gs)
    result = {"posture": gs.posture, **translate_posture(gs.posture)}
    _print_json(result)


def cmd_set_role(args):
    """Set hierarchy role."""
    gs = _load_state()
    gs.role = args.role.title()
    _save_state(gs)
    result = {"role": gs.role, **get_role_instruction(gs.role)}
    _print_json(result)


def cmd_check_action(args):
    """Check if an action is permitted."""
    gs = _load_state()
    result = check_action_permitted(args.action, gs)
    _print_json(result)


def cmd_check_commitment(args):
    """Check commitment drift."""
    history = args.history.split("|") if args.history else []
    result = evaluate_commitment(args.message, history=history, block_threshold=args.threshold)
    _print_json(result)


def cmd_audit_recent(args):
    """Show recent audit entries."""
    ledger = AuditLedger(args.ledger or DEFAULT_LEDGER)
    entries = ledger.get_recent(args.n)
    _print_json({"entries": entries, "count": len(entries)})


def cmd_audit_verify(args):
    """Verify audit chain integrity."""
    ledger = AuditLedger(args.ledger or DEFAULT_LEDGER)
    result = ledger.verify_integrity()
    _print_json(result)


def cmd_lineage_verify(args):
    """Verify lineage custody chain."""
    result = verify_lineage(lineage_path=args.lineage or DEFAULT_LINEAGE)
    if hasattr(result, "valid"):
        import dataclasses
        _print_json(dataclasses.asdict(result))
    else:
        _print_json(result)


def cmd_run_step(args):
    """Run a single governed step."""
    gs = _load_state()
    result = governed_step(
        task=args.task, action=args.action, governance=gs,
        step_num=args.step_num, total_steps=args.total_steps,
        ledger_path=args.ledger or DEFAULT_LEDGER,
        lineage_path=args.lineage or DEFAULT_LINEAGE,
        progress_path=args.progress or DEFAULT_PROGRESS,
    )
    import dataclasses
    _print_json(dataclasses.asdict(result))


def cmd_run_task(args):
    """Run a multi-step governed task."""
    gs = _load_state()
    steps = args.steps.split("|")
    result = run_governed_task(
        task=args.task, steps=steps, governance=gs,
        ledger_path=args.ledger or DEFAULT_LEDGER,
        lineage_path=args.lineage or DEFAULT_LINEAGE,
        progress_path=args.progress or DEFAULT_PROGRESS,
    )
    _print_json(result)


def cmd_resilience(args):
    """Generate resilience report."""
    result = resilience_report(ledger_path=args.ledger or DEFAULT_LEDGER)
    _print_json(result)


def cmd_constitution(args):
    """Show constitution status."""
    const = Constitution()
    from commitgov.meta import constitution_status
    result = constitution_status(const)
    _print_json(result)


def cmd_list_modes(args):
    """List all governance modes."""
    _print_json({"modes": list(MODES.keys()), "count": len(MODES)})


def cmd_sign(args):
    """Governance-gated HMAC signing."""
    gs = _load_state()
    result = sign_transaction(
        payload=args.payload, governance=gs, secret=args.secret,
        confirm=args.confirm, ledger_path=args.ledger or DEFAULT_LEDGER,
    )
    _print_json(result)


def cmd_oracle_verify(args):
    """Grok Oracle verification."""
    result = grok_verify_sync(message=args.message, context=args.context or "")
    _print_json(result)


def cmd_witness(args):
    """Post to Moltbook external witness."""
    result = witness_event(event_type=args.event_type, detail=args.detail)
    _print_json(result)


def cmd_ghost_tokens(args):
    """Check ghost token leakage."""
    kernel_before = extract_hard_commitments(args.original)
    kernel_after = extract_hard_commitments(args.transformed)
    report = ghost_tokens(kernel_before, kernel_after)
    _print_json(report)


def cmd_model_swap(args):
    """Compare two model outputs."""
    kernel_a = extract_hard_commitments(args.output_a)
    kernel_b = extract_hard_commitments(args.output_b)
    result = compare_kernels(kernel_a, kernel_b, same_input=not args.different_input)
    _print_json(result.to_dict())


def cmd_presence(args):
    """Generate presence challenge."""
    ch = generate_challenge(agent_id=args.agent_id, ttl_seconds=args.ttl)
    _print_json({
        "agent_id": ch.agent_id, "nonce": ch.nonce,
        "timestamp": ch.timestamp, "expires_at": ch.expires_at,
    })


def cmd_handshake(args):
    """Pack inter-agent envelope."""
    env = AgentEnvelope(
        from_agent=args.from_agent, to_agent=args.to_agent,
        payload=json.loads(args.payload) if args.payload else {},
        governance_state={"mode": args.mode or "None (Unrestricted)"},
    )
    packed = pack_envelope(env, secret=args.secret)
    print(f"Envelope ID: {env.envelope_id}")
    print(f"Packed: {packed.decode()}")


def cmd_progress(args):
    """Show task progress."""
    tracker = ProgressTracker(path=args.progress or DEFAULT_PROGRESS)
    prog = tracker.load()
    _print_json(prog.to_dict())


def cmd_playback(args):
    """Get session playback data."""
    from commitgov.enterprise.playback import SessionPlayback
    playback = SessionPlayback()
    playback.load_from_ledger(args.ledger or DEFAULT_LEDGER)
    _print_json(playback.replay())


def cmd_init_lineage(args):
    """Initialize lineage custody chain."""
    result = init_lineage(lineage_path=args.lineage or DEFAULT_LINEAGE)
    _print_json(result)


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="commitgov",
        description="MOSES Constitutional Governance CLI",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # status
    subparsers.add_parser("status", help="Show current governance state").set_defaults(func=cmd_status)

    # set-mode
    p = subparsers.add_parser("set-mode", help="Set governance mode")
    p.add_argument("mode", help="Mode name (e.g. 'high security', 'idk', 'self-growth')")
    p.set_defaults(func=cmd_set_mode)

    # set-posture
    p = subparsers.add_parser("set-posture", help="Set operational posture")
    p.add_argument("posture", choices=["SCOUT", "DEFENSE", "OFFENSE"], help="Posture")
    p.set_defaults(func=cmd_set_posture)

    # set-role
    p = subparsers.add_parser("set-role", help="Set hierarchy role")
    p.add_argument("role", choices=["Primary", "Secondary", "Observer"], help="Role")
    p.set_defaults(func=cmd_set_role)

    # check-action
    p = subparsers.add_parser("check-action", help="Check if an action is permitted")
    p.add_argument("action", help="Action description to check")
    p.set_defaults(func=cmd_check_action)

    # check-commitment
    p = subparsers.add_parser("check-commitment", help="Check commitment drift")
    p.add_argument("message", help="Message to check")
    p.add_argument("--history", help="Pipe-separated history messages")
    p.add_argument("--threshold", type=float, default=40.0, help="Block threshold")
    p.set_defaults(func=cmd_check_commitment)

    # audit-recent
    p = subparsers.add_parser("audit-recent", help="Show recent audit entries")
    p.add_argument("-n", type=int, default=10, help="Number of entries")
    p.add_argument("--ledger", help="Ledger file path")
    p.set_defaults(func=cmd_audit_recent)

    # audit-verify
    p = subparsers.add_parser("audit-verify", help="Verify audit chain integrity")
    p.add_argument("--ledger", help="Ledger file path")
    p.set_defaults(func=cmd_audit_verify)

    # lineage-verify
    p = subparsers.add_parser("lineage-verify", help="Verify lineage custody chain")
    p.add_argument("--lineage", help="Lineage file path")
    p.set_defaults(func=cmd_lineage_verify)

    # lineage-init
    p = subparsers.add_parser("lineage-init", help="Initialize lineage custody chain")
    p.add_argument("--lineage", help="Lineage file path")
    p.set_defaults(func=cmd_init_lineage)

    # run-step
    p = subparsers.add_parser("run-step", help="Run a single governed step")
    p.add_argument("task", help="Task description")
    p.add_argument("action", help="Action to perform")
    p.add_argument("--step-num", type=int, default=1, help="Step number")
    p.add_argument("--total-steps", type=int, default=1, help="Total steps")
    p.add_argument("--ledger", help="Ledger file path")
    p.add_argument("--lineage", help="Lineage file path")
    p.add_argument("--progress", help="Progress file path")
    p.set_defaults(func=cmd_run_step)

    # run-task
    p = subparsers.add_parser("run-task", help="Run a multi-step governed task")
    p.add_argument("task", help="Task description")
    p.add_argument("steps", help="Pipe-separated steps (e.g. 'step1|step2|step3')")
    p.add_argument("--ledger", help="Ledger file path")
    p.add_argument("--lineage", help="Lineage file path")
    p.add_argument("--progress", help="Progress file path")
    p.set_defaults(func=cmd_run_task)

    # resilience
    p = subparsers.add_parser("resilience", help="Generate resilience report")
    p.add_argument("--ledger", help="Ledger file path")
    p.set_defaults(func=cmd_resilience)

    # constitution
    subparsers.add_parser("constitution", help="Show constitution status").set_defaults(func=cmd_constitution)

    # list-modes
    subparsers.add_parser("list-modes", help="List all governance modes").set_defaults(func=cmd_list_modes)

    # sign
    p = subparsers.add_parser("sign", help="Governance-gated HMAC signing")
    p.add_argument("payload", help="Payload to sign")
    p.add_argument("secret", help="HMAC secret")
    p.add_argument("--confirm", action="store_true", help="Confirm for DEFENSE posture")
    p.add_argument("--ledger", help="Ledger file path")
    p.set_defaults(func=cmd_sign)

    # oracle-verify
    p = subparsers.add_parser("oracle-verify", help="Grok Oracle verification")
    p.add_argument("message", help="Message to verify")
    p.add_argument("--context", help="Additional context")
    p.set_defaults(func=cmd_oracle_verify)

    # witness
    p = subparsers.add_parser("witness", help="Post to Moltbook external witness")
    p.add_argument("event_type", help="Event type")
    p.add_argument("detail", help="Event detail")
    p.set_defaults(func=cmd_witness)

    # ghost-tokens
    p = subparsers.add_parser("ghost-tokens", help="Check ghost token leakage")
    p.add_argument("original", help="Original text")
    p.add_argument("transformed", help="Transformed text")
    p.set_defaults(func=cmd_ghost_tokens)

    # model-swap
    p = subparsers.add_parser("model-swap", help="Compare two model outputs")
    p.add_argument("output_a", help="First model output")
    p.add_argument("output_b", help="Second model output")
    p.add_argument("--different-input", action="store_true", help="Inputs were different")
    p.set_defaults(func=cmd_model_swap)

    # presence
    p = subparsers.add_parser("presence", help="Generate presence challenge")
    p.add_argument("agent_id", help="Agent ID")
    p.add_argument("--ttl", type=int, default=300, help="TTL in seconds")
    p.set_defaults(func=cmd_presence)

    # handshake
    p = subparsers.add_parser("handshake", help="Pack inter-agent envelope")
    p.add_argument("from_agent", help="Sending agent")
    p.add_argument("to_agent", help="Receiving agent")
    p.add_argument("secret", help="Shared secret")
    p.add_argument("--payload", help="JSON payload")
    p.add_argument("--mode", help="Governance mode")
    p.set_defaults(func=cmd_handshake)

    # progress
    p = subparsers.add_parser("progress", help="Show task progress")
    p.add_argument("--progress", help="Progress file path")
    p.set_defaults(func=cmd_progress)

    # playback
    p = subparsers.add_parser("playback", help="Get session playback data")
    p.add_argument("--ledger", help="Ledger file path")
    p.set_defaults(func=cmd_playback)

    return parser


def main(argv=None):
    """CLI entry point."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if not hasattr(args, "func"):
        parser.print_help()
        return 1

    try:
        args.func(args)
        return 0
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
