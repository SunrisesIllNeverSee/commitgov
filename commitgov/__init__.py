"""MOSES Constitutional Governance Framework.

Sovereign governance for AI agents — modes, postures, roles, SHA-256 audit
chain, commitment conservation, lineage custody, and enterprise hardening.

© 2026 Ello Cello LLC. All rights reserved.
Patent Pending: Serial No. 63/877,177
"""

__version__ = "1.0.0"
__author__ = "Deric McHenry / Ello Cello LLC"
__patent__ = "Serial No. 63/877,177"
__doi__ = "https://zenodo.org/records/18792459"

# Core library (Phase 1)
from commitgov.engine import GovernanceState, check_action_permitted, assemble_context, MODES
from commitgov.audit import AuditLedger
from commitgov.commitment import extract_hard_commitments, jaccard_similarity, evaluate_commitment
from commitgov.lineage import MOSES_ANCHOR, init_lineage, verify_lineage

# Execution layer (Phase 2)
from commitgov.loop import governed_step, run_governed_task, resilience_report
from commitgov.signing import sign_transaction, verify_signature
from commitgov.witness import witness_event
from commitgov.oracle import grok_verify, grok_verify_sync
from commitgov.swarm import run_swarm_round

# Extended core (Phase 3A)
from commitgov.meta import Constitution, propose_amendment, ratify_amendment, rollback_amendment
from commitgov.review import run_adversarial_review, submit_to_referee
from commitgov.model_swap import run_model_swap_test, compare_kernels
from commitgov.presence import generate_challenge, verify_response, check_liveness
from commitgov.handshake import pack_envelope, unpack_envelope, verify_envelope
from commitgov.progress import ProgressTracker
from commitgov.patterns import GhostPatternRegistry, pattern_fingerprint, is_structural_flaw
