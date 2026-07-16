# MOSES Governance Unified Build — Plan

**Date:** 2026-07-16
**Author:** Drep1 (Devin)
**Status:** PLANNING — awaiting owner approval before implementation

---

## 1. What Exists Today (Three Fragmented Implementations)

### A. MCP_Builder FastMCP Server (March 2026)
**Location:** `~/Desktop/Left Screen/Need to finish/MCP_Builder/moses-governance-mcp/`
**Size:** 2,917 lines across 7 Python files + server.py (812 lines)
**Strengths:**
- 23 MCP tools (governance, vault, audit, meta-governance)
- Full FastMCP server with session management
- Swarm coordination (Primary→Secondary→Observer)
- Oracle (Grok API external verification)
- Meta-governance (constitutional amendments, rollback, proposals)
- Constitution + core principles data model

**Gaps:**
- No ReAct execution loop (no governed_step)
- No ghost token detection
- No lineage custody (MOSES_ANCHOR)
- No Moltbook witness
- No signing gate
- No archival chain
- No adversarial review
- No model swap test
- Truncated files (server.py line 636, engine.py line 513, meta.py line 517)
- Constitution/engine mode mismatch (constitution.json has 2 modes, engine has 8)

### B. moses-claw-gov CLI Harness
**Location:** `/tmp/moses-claw-gov/` (GitHub clone)
**Size:** 17 Python scripts
**Strengths:**
- 6-gate ReAct loop (lineage→state→ghost-token→posture→audit→progress)
- Ghost token detection with cascade risk (HIGH/MEDIUM/NONE)
- 3-layer lineage custody (archival→anchor→live ledger)
- Moltbook external witness
- Governance-gated HMAC signing (no bypass path)
- Adversarial blind peer review
- Cross-model kernel comparison (model swap test)
- Archival pre-drop provenance chain
- Presence (nonce challenge/response)
- Handshake (inter-agent envelope)
- Pattern registry (ghost pattern fingerprinting)

**Gaps:**
- No MCP interface (CLI only)
- No oracle (Grok API)
- No swarm coordination
- No meta-governance (no constitution, no amendments)
- Not importable as a Python library (scripts use sys.argv, not argparse)
- 3 bugs found in stress test (progress Namespace, commitment TF-IDF, meta constitution)

### C. Plugin MCP (Claude Plugin)
**Location:** `~/.claude/plugins/marketplaces/local-desktop-app-uploads/moses-governance/`
**Size:** Subset of MCP_Builder
**Strengths:** MCP server, context assembly, Solana formatting
**Gaps:** Same as MCP_Builder, plus check_action_permitted(None) crash, verify_integrity() only checks in-memory

### D. Grok Source Conversation (May 2026)
**Location:** `~/Desktop/Left Screen/GPT_WorkFlow/1_conversations/xgrok/raw/agentgovGROK.md`
**Content:** 21 enterprise hardening components from Grok xAI conversation comparing MOSES to Salesforce Agent Fabric. All at pseudocode stage — none implemented.

---

## 2. The 21 Grok Upgrade Components

Extracted from `agentgovGROK.md`. Grouped by category:

### Enterprise Observability (5 components)
1. **OTel Auto-Tracing** — OpenTelemetry spans for every GovernanceState evaluation with cognitive detail + constitutional signals
2. **SalesforceEventLogSink** — Push constitutional audit logs to Salesforce Platform Events
3. **SplunkSink** — Push constitutional audit logs to Splunk HEC
4. **ConstitutionalCognitiveSink** — Unified sink that emits OTel + pushes to Salesforce + Splunk in one call
5. **ProvenanceAwareSessionPlayback** — Replay UI endpoint that reconstructs governed sessions with full provenance

### Declarative Policy (3 components)
6. **MissionEnvelope** — YAML wrapper for a task with commitment constraints, policies, auth, exit criteria
7. **MissionEnvelopeLoader** — Loads YAML envelope, validates schema, feeds into GovernanceState
8. **ScriptedGates** — Declarative fixed-step gates in YAML that run before Flames (deterministic pre-execution checks)

### Identity & Auth (2 components)
9. **OBO Claims** — OAuth2 On-Behalf-Of token exchange for enterprise user context propagation
10. **PolicyBundle** — Importable governance policy packages (PII filters, rate limits, approval workflows)

### Adaptive Enforcement (2 components)
11. **DynamicFlameGateway** — Runtime PEP/PDP that adapts posture based on risk signals (Semantic Zero-Trust)
12. **CommitmentDelta** — Tracks C(T(S)) drift across multi-step tasks (extends ghost tokens to task-level)

### Economic Layer (3 components)
13. **SelfPayingConstitutionalTrace** — OTel trace that auto-issues royalty obligations on high-commitment actions
14. **RoyaltyObligation** — Webhook that fires when commitment_delta > threshold, triggering backward payment flow
15. **IntentConservingOmniGateway** — Protocol-level gateway that enforces semantic intent conservation across vendors

### Coordination (3 components)
16. **SovereignControlPlane** — Protocol-level control plane where Fabric-style governance is one tile inside MOSES world
17. **HybridGuidedConstitutionalAgentScript** — Combines deterministic scripted gates with constitutional Flames (already 80% done via ScriptedGates)
18. **ConstitutionalCognitivePassport** — OTel span carrying reasoning + Flame results + provenance + royalty tag

### Infrastructure (3 components)
19. **OTel Exporter Configuration** — Configurable OTLP exporter setup (Jaeger, Datadog, etc.)
20. **Enterprise YAML Config** — Declarative YAML for auth, policies, sinks, gates (unified config)
21. **Cross-Org Agent Citizenship** — Agents as free economic citizens across organizations, respecting enterprise compliance

---

## 3. Unified Architecture

### Repo Structure

```
~/Desktop/moses-governance/
├── commitgov/           ← importable Python package (the core)
│   ├── __init__.py             ← public API exports
│   ├── engine.py               ← modes, postures, roles, GovernanceState, assemble_context, check_action
│   ├── audit.py                ← AuditLedger (SHA-256 chain, Isnad, session hashes, Solana format)
│   ├── commitment.py           ← kernel extraction, Jaccard, ghost tokens, cascade risk, commitment_delta
│   ├── lineage.py              ← MOSES_ANCHOR, 3-layer custody, archival chain, instance hash
│   ├── loop.py                 ← governed_step (6-gate ReAct loop) + resilience monitoring
│   ├── witness.py              ← Moltbook external witness + auto-verification
│   ├── signing.py              ← governance-gated HMAC signing (no bypass path)
│   ├── oracle.py               ← Grok API external verification (fail-safe)
│   ├── swarm.py                ← Primary→Secondary→Observer coordination with ghost-token gate
│   ├── meta.py                 ← constitutional amendments, rollback, proposals, constitution_status
│   ├── review.py               ← adversarial blind peer review + external referee
│   ├── model_swap.py           ← cross-model kernel comparison (CONSISTENT/VARIANCE/STRUCTURAL)
│   ├── presence.py             ← nonce challenge/response
│   ├── handshake.py            ← inter-agent envelope (pack/unpack/verify)
│   ├── progress.py             ← task tracking + recovery flags
│   ├── patterns.py             ← ghost pattern registry + fingerprinting
│   │
│   ├── enterprise/             ← Grok upgrade components (the 21)
│   │   ├── __init__.py
│   │   ├── envelope.py         ← MissionEnvelope + MissionEnvelopeLoader (YAML)
│   │   ├── gates.py            ← ScriptedGates (declarative pre-execution checks)
│   │   ├── otel_tracing.py     ← OTel auto-tracing with constitutional payload
│   │   ├── sinks.py            ← SalesforceEventLogSink + SplunkSink + ConstitutionalCognitiveSink
│   │   ├── obo.py              ← OBO Claims (OAuth2 token exchange)
│   │   ├── policy_bundle.py    ← PolicyBundle (importable governance policies)
│   │   ├── flame_gateway.py    ← DynamicFlameGateway (adaptive posture)
│   │   ├── trace.py            ← SelfPayingConstitutionalTrace (royalty auto-issue)
│   │   ├── royalty.py          ← RoyaltyObligation webhook
│   │   ├── omni_gateway.py     ← IntentConservingOmniGateway
│   │   ├── control_plane.py    ← SovereignControlPlane
│   │   ├── passport.py         ← ConstitutionalCognitivePassport
│   │   ├── playback.py         ← ProvenanceAwareSessionPlayback
│   │   └── config.py           ← Enterprise YAML config loader (unified)
│   │
│   └── data/
│       ├── constitution.json   ← ALL 8 modes (fixed from MCP_Builder)
│       └── core_principles.json
│
├── server.py                   ← FastMCP entry point (MCP interface, 30+ tools)
├── cli.py                      ← CLI entry point (argparse, not sys.argv)
├── tests/
│   ├── test_engine.py
│   ├── test_audit.py
│   ├── test_commitment.py
│   ├── test_lineage.py
│   ├── test_loop.py
│   ├── test_witness.py
│   ├── test_signing.py
│   ├── test_oracle.py
│   ├── test_swarm.py
│   ├── test_meta.py
│   ├── test_review.py
│   ├── test_model_swap.py
│   ├── test_presence.py
│   ├── test_handshake.py
│   ├── test_progress.py
│   ├── test_patterns.py
│   ├── test_envelope.py
│   ├── test_gates.py
│   ├── test_otel.py
│   ├── test_sinks.py
│   ├── test_obo.py
│   ├── test_policy_bundle.py
│   ├── test_flame_gateway.py
│   ├── test_trace.py
│   ├── test_royalty.py
│   ├── test_omni_gateway.py
│   ├── test_control_plane.py
│   ├── test_passport.py
│   ├── test_playback.py
│   └── test_stress.py          ← full system stress test
├── pyproject.toml
├── README.md
└── BRAIN_STORM_PLAN.md         ← this file
```

### Three Interfaces, One Core

```python
# Library
from commitgov import governed_step, GovernanceState, AuditLedger

# CLI
python -m commitgov.cli run --task "deploy" --action "write config"

# MCP
python server.py  # FastMCP stdio + HTTP
```

### Component Source Map

| Component | Primary Source | Fix During Merge |
|---|---|---|
| engine.py | MCP_Builder engine.py | Fix constitution sync (all 8 modes), complete truncated CLI |
| audit.py | MCP_Builder audit.py | Add Isnad fields (input_hash, source_id) from claw-gov |
| commitment.py | claw-gov commitment_verify.py | Replace TF-IDF with Jaccard+regex (fixes over-sensitivity) |
| lineage.py | claw-gov lineage_verify.py + lineage.py | Merge 3-layer custody + archival chain |
| loop.py | claw-gov govern_loop.py | Make importable (not sys.argv-dependent) |
| witness.py | claw-gov witness.py | Keep Moltbook integration |
| signing.py | claw-gov sign_transaction.py | Keep no-bypass architecture |
| oracle.py | MCP_Builder oracle.py | Keep fail-safe design |
| swarm.py | MCP_Builder swarm.py | Wire ghost-token gate into round |
| meta.py | MCP_Builder meta.py | Complete truncated code, fix constitution sync |
| review.py | claw-gov adversarial_review.py | Keep blind review + referee |
| model_swap.py | claw-gov model_swap_test.py | Make importable |
| presence.py | claw-gov presence.py | Make importable |
| handshake.py | claw-gov handshake.py | Make importable |
| progress.py | claw-gov progress.py | Fix Namespace incompatibility, use argparse |
| patterns.py | claw-gov pattern_registry.py | Make importable |

### Enterprise Components (the 21 Grok upgrades)

All 21 are new code, designed from the Grok pseudocode in `agentgovGROK.md`:

| Component | Module | Dependencies |
|---|---|---|
| MissionEnvelope + Loader | enterprise/envelope.py | PyYAML |
| ScriptedGates | enterprise/gates.py | envelope.py |
| OTel Auto-Tracing | enterprise/otel_tracing.py | opentelemetry-sdk (optional) |
| SalesforceEventLogSink | enterprise/sinks.py | requests (optional) |
| SplunkSink | enterprise/sinks.py | requests (optional) |
| ConstitutionalCognitiveSink | enterprise/sinks.py | otel_tracing + sinks |
| OBO Claims | enterprise/obo.py | httpx (optional) |
| PolicyBundle | enterprise/policy_bundle.py | envelope.py |
| DynamicFlameGateway | enterprise/flame_gateway.py | engine.py + commitment.py |
| CommitmentDelta | commitment.py (extended) | commitment.py |
| SelfPayingConstitutionalTrace | enterprise/trace.py | otel_tracing + royalty |
| RoyaltyObligation | enterprise/royalty.py | requests (optional) |
| IntentConservingOmniGateway | enterprise/omni_gateway.py | flame_gateway + commitment |
| SovereignControlPlane | enterprise/control_plane.py | trace + omni_gateway |
| ConstitutionalCognitivePassport | enterprise/passport.py | otel_tracing |
| ProvenanceAwareSessionPlayback | enterprise/playback.py | audit + lineage |
| Enterprise YAML Config | enterprise/config.py | PyYAML |
| HybridGuidedConstitutionalAgentScript | enterprise/gates.py (merged) | gates + engine |
| OTel Exporter Config | enterprise/otel_tracing.py (merged) | otel_tracing |
| Cross-Org Agent Citizenship | enterprise/control_plane.py (merged) | control_plane |

### MCP Tools (30+)

All 23 from MCP_Builder + 7 new for enterprise:

**Existing (23):** govern_set_mode, govern_set_posture, govern_set_role, govern_check_action, govern_get_status, govern_assemble_context, govern_check_commitment, govern_oracle_verify, govern_run_swarm_round, vault_load, vault_list, vault_clear, audit_log, audit_verify, audit_recent, audit_hash_session, meta_analyze_trail, meta_list_proposals, meta_get_proposal, meta_apply_amendment, meta_reject_proposal, meta_constitution_status, meta_rollback_amendment

**New (7+):** govern_run_step (ReAct loop), govern_check_ghost_tokens, govern_verify_lineage, govern_witness_event, govern_sign, govern_adversarial_review, govern_load_envelope, govern_check_gates, govern_get_playback

---

## 4. Bugs to Fix During Merge

| # | Bug | Source | Fix |
|---|---|---|---|
| 1 | Constitution/engine mode mismatch | MCP_Builder | Single source of truth (constitution.json has all 8 modes) |
| 2 | Truncated files (server.py, engine.py, meta.py) | MCP_Builder | Complete from claw-gov equivalents or rewrite |
| 3 | Commitment scoring over-sensitive (TF-IDF + stop_words) | Both | Use claw-gov's Jaccard+regex kernel extraction |
| 4 | check_action_permitted(None) crash | Plugin | None guard in check_action |
| 5 | progress.cmd_start() Namespace incompatibility | claw-gov | argparse-compatible interface |
| 6 | verify_integrity() only checks in-memory | Plugin | Read from disk |
| 7 | meta.py constitution crashes silently | claw-gov | Proper init + error handling |

---

## 5. Build Order (TDD, all three interfaces in parallel)

### Phase 1: Core Library + Tests (foundation)
1. Create repo structure + pyproject.toml
2. Write tests for engine.py (modes, postures, roles, GovernanceState, check_action)
3. Implement engine.py (from MCP_Builder, fix constitution sync)
4. Write tests for audit.py (SHA-256 chain, Isnad, tamper detection, session hashes)
5. Implement audit.py (merge MCP_Builder + claw-gov Isnad fields)
6. Write tests for commitment.py (kernel extraction, Jaccard, ghost tokens, cascade risk)
7. Implement commitment.py (from claw-gov, replace TF-IDF with Jaccard+regex)
8. Write tests for lineage.py (MOSES_ANCHOR, 3-layer custody, archival chain)
9. Implement lineage.py (merge claw-gov lineage_verify + lineage + archival)

### Phase 2: Execution Layer + Tests
10. Write tests for loop.py (6-gate ReAct loop, headless mode, resilience)
11. Implement loop.py (from claw-gov govern_loop, make importable)
12. Write tests for signing.py (governance gate, HMAC, no-bypass)
13. Implement signing.py (from claw-gov sign_transaction)
14. Write tests for witness.py (Moltbook, auto-verification, blind envelope)
15. Implement witness.py (from claw-gov witness)
16. Write tests for oracle.py (Grok API, fail-safe)
17. Implement oracle.py (from MCP_Builder oracle)
18. Write tests for swarm.py (Primary→Secondary→Observer, ghost-token gate)
19. Implement swarm.py (from MCP_Builder, wire ghost-token gate)

### Phase 3: Meta + Review + Tests
20. Write tests for meta.py (amendments, rollback, proposals, constitution_status)
21. Implement meta.py (from MCP_Builder, complete truncated code)
22. Write tests for review.py (blind review, referee, structural finding)
23. Implement review.py (from claw-gov adversarial_review)
24. Write tests for model_swap.py, presence.py, handshake.py, progress.py, patterns.py
25. Implement all 5 (from claw-gov, make importable, fix progress Namespace bug)

### Phase 4: Enterprise Components (the 21 Grok upgrades)
26. Write tests for enterprise/envelope.py (MissionEnvelope, loader, YAML schema)
27. Implement envelope.py (from Grok pseudocode)
28. Write tests for enterprise/gates.py (ScriptedGates, declarative checks)
29. Implement gates.py (from Grok pseudocode)
30. Write tests for enterprise/otel_tracing.py (OTel spans, constitutional payload)
31. Implement otel_tracing.py (from Grok pseudocode, optional dep)
32. Write tests for enterprise/sinks.py (Salesforce, Splunk, unified sink)
33. Implement sinks.py (from Grok pseudocode, optional dep)
34. Write tests for enterprise/obo.py (OBO token exchange)
35. Implement obo.py (from Grok pseudocode, optional dep)
36. Write tests for enterprise/policy_bundle.py (importable policies)
37. Implement policy_bundle.py (from Grok pseudocode)
38. Write tests for enterprise/flame_gateway.py (adaptive posture, risk signals)
39. Implement flame_gateway.py (from Grok pseudocode)
40. Write tests for enterprise/trace.py (self-paying trace, royalty auto-issue)
41. Implement trace.py (from Grok pseudocode)
42. Write tests for enterprise/royalty.py (webhook, backward flow)
43. Implement royalty.py (from Grok pseudocode, optional dep)
44. Write tests for enterprise/omni_gateway.py (intent conservation, protocol-level)
45. Implement omni_gateway.py (from Grok pseudocode)
46. Write tests for enterprise/control_plane.py (sovereign control, tiles)
47. Implement control_plane.py (from Grok pseudocode)
48. Write tests for enterprise/passport.py (cognitive passport, OTel span)
49. Implement passport.py (from Grok pseudocode)
50. Write tests for enterprise/playback.py (session replay, provenance)
51. Implement playback.py (from Grok pseudocode)
52. Write tests for enterprise/config.py (unified YAML config)
53. Implement config.py (from Grok pseudocode)

### Phase 5: Interfaces (MCP + CLI)
54. Write tests for server.py (MCP tool exposure, session management)
55. Implement server.py (merge MCP_Builder + new enterprise tools)
56. Write tests for cli.py (argparse, all subcommands)
57. Implement cli.py (unified CLI, not sys.argv)

### Phase 6: Integration + Stress Test
58. Write test_stress.py (full system stress test)
59. Run stress test, fix any issues
60. Write README.md
61. Final verification: all tests pass, MCP server starts, CLI works, library imports clean

---

## 6. Dependencies

### Required
- Python 3.11+
- No required third-party packages (stdlib only for core)

### Optional (graceful degradation if missing)
- `pyyaml` — for MissionEnvelope YAML loading
- `opentelemetry-sdk` + `opentelemetry-exporter-otlp` — for OTel tracing
- `requests` — for Salesforce/Splunk sinks, royalty webhook
- `httpx` — for OBO token exchange, oracle API
- `scikit-learn` — NOT used (replaced by Jaccard+regex)

### Dev
- `pytest` — test runner
- `pytest-cov` — coverage
- `fastmcp` — MCP server framework

---

## 7. Design Principles

1. **Constitutional hard gates are non-negotiable** — enterprise components are optional overlays, never bypass the core
2. **Graceful degradation** — optional deps fail-safe, never block core governance
3. **Single source of truth** — constitution.json has all 8 modes, engine reads from it
4. **Importable first** — everything works as `from commitgov import X`, CLI/MCP are thin wrappers
5. **No TF-IDF** — commitment scoring uses Jaccard+regex kernel extraction (fixes the over-sensitivity bug)
6. **Isnad chain** — every audit entry carries input_hash + source_id + previous_hash
7. **Lineage custody** — MOSES_ANCHOR is the genesis, not "0"*64
8. **No bypass path** — signing key is never accessed before governance gate passes
9. **TDD** — tests first, then implementation
10. **Brand voice** — sovereign, lineage, invariants, compression, receipts, constitutional, physics-of-meaning. NEVER: magic, intelligent, smart AI, revolutionary, disruptive, next-gen, human-level, AGI, game-changing

---

## 8. What I Need From You

- [ ] Approval to start building at `~/Desktop/moses-governance/`
- [ ] Confirmation on the 21 Grok components (all of them, or trim the list?)
- [ ] Any components I missed that you want included
- [ ] The `mcbuild` tool you mentioned — is it the `MCP_Builder` at `Left Screen/Need to finish/MCP_Builder/`? Or something else?

---

## 9. Estimated Scope

- ~30 Python modules (16 core + 14 enterprise)
- ~30 test files
- 3 interfaces (library, CLI, MCP server)
- ~4,000-6,000 lines of code total (merged + new)
- This is a multi-session build — likely 2-3 sessions to complete all phases
