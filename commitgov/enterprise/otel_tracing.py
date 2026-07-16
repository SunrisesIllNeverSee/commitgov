"""OTel Auto-Tracing — OpenTelemetry spans with constitutional payload.

Lightweight: logs span data to console if opentelemetry not installed.
Full: emits OTel spans with flame_results, commitment_delta, royalty_tag.

© 2026 Ello Cello LLC. Patent Pending: Serial No. 63/877,177
"""

import json
from datetime import datetime, timezone
from typing import Optional

_OTEL_AVAILABLE = False
try:
    from opentelemetry import trace
    from opentelemetry.sdk.trace import TracerProvider
    _OTEL_AVAILABLE = True
except ImportError:
    pass


class OTelTracer:
    """Constitutional auto-tracer. Lightweight fallback logs to console."""

    def __init__(self, service_name: str = "commitgov"):
        self.service_name = service_name
        self._tracer = None
        if _OTEL_AVAILABLE:
            trace.set_tracer_provider(TracerProvider())
            self._tracer = trace.get_tracer(service_name)

    @property
    def available(self) -> bool:
        return _OTEL_AVAILABLE and self._tracer is not None

    def start_span(self, name: str = "commitgov_evaluation"):
        """Start a span. Returns a context manager."""
        if self.available:
            return self._tracer.start_as_current_span(name)
        return _ConsoleSpan(name)


class _ConsoleSpan:
    """Lightweight fallback span — logs to console."""
    def __init__(self, name: str):
        self.name = name
        self._attrs = {}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        print(f"[OTel-lite] {self.name}: {json.dumps(self._attrs, default=str)}")

    def set_attribute(self, key: str, value):
        self._attrs[key] = value

    def set_status(self, status):
        self._attrs["_status"] = str(status)

    def end(self):
        pass


def trace_governance_evaluation(
    tracer: OTelTracer,
    action: str,
    governance_state: dict,
    flame_results: Optional[dict] = None,
    commitment_delta: Optional[float] = None,
    seed_doi: Optional[str] = None,
) -> dict:
    """
    Trace a governance evaluation with constitutional payload.

    Returns the span attributes dict (useful for testing in lightweight mode).
    """
    attrs = {
        "moses.action": action,
        "moses.governance_mode": governance_state.get("mode", ""),
        "moses.posture": governance_state.get("posture", ""),
        "moses.role": governance_state.get("role", ""),
        "moses.timestamp": datetime.now(timezone.utc).isoformat(),
    }
    if flame_results:
        attrs["moses.flame_results"] = json.dumps(flame_results)
    if commitment_delta is not None:
        attrs["moses.commitment_delta"] = float(commitment_delta)
        attrs["moses.royalty_obligation"] = commitment_delta > 0.95
    if seed_doi:
        attrs["moses.seed_doi"] = seed_doi

    with tracer.start_span("commitgov_evaluation") as span:
        for k, v in attrs.items():
            try:
                span.set_attribute(k, v)
            except Exception:
                pass

    return attrs
