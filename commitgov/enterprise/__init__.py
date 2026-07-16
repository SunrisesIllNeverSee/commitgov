"""MOSES Enterprise — 21 Grok upgrade components.

Lightweight stubs that alert when full version is needed.
Full versions require optional dependencies (opentelemetry, requests, fastapi, yaml).

Modules:
  1.  otel_tracing    — OpenTelemetry auto-tracing with constitutional payload
  2.  sinks           — Salesforce + Splunk + unified ConstitutionalCognitiveSink
  3.  envelope        — MissionEnvelope YAML wrapper
  4.  gates           — ScriptedGates declarative pre-execution checks
  5.  obo             — OBO Claims (OAuth2 token exchange)
  6.  policy_bundle   — Importable governance policy packages
  7.  flame_gateway   — DynamicFlameGateway (adaptive posture)
  8.  trace           — SelfPayingConstitutionalTrace (royalty auto-issue)
  9.  royalty         — RoyaltyObligation webhook
  10. omni_gateway    — IntentConservingOmniGateway
  11. control_plane   — SovereignControlPlane
  12. passport        — ConstitutionalCognitivePassport
  13. playback        — ProvenanceAwareSessionPlayback
  14. config          — Enterprise YAML config loader

© 2026 Ello Cello LLC. All rights reserved.
Patent Pending: Serial No. 63/877,177
"""
