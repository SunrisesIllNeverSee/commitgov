"""Enterprise Sinks — Salesforce + Splunk + ConstitutionalCognitiveSink.

Lightweight: stubs that log "full version needed" when deps not installed.
Full: pushes constitutional audit logs to Salesforce Platform Events + Splunk HEC.

© 2026 Ello Cello LLC. Patent Pending: Serial No. 63/877,177
"""

import json
from datetime import datetime, timezone
from typing import Optional

_REQUESTS_AVAILABLE = False
try:
    import requests
    _REQUESTS_AVAILABLE = True
except ImportError:
    pass


class SalesforceEventLogSink:
    """Push constitutional audit logs to Salesforce Platform Events."""

    def __init__(self, instance_url: str, access_token: str):
        self.instance_url = instance_url.rstrip("/")
        self.access_token = access_token
        self.available = _REQUESTS_AVAILABLE

    def push(self, event: dict) -> dict:
        if not self.available:
            return {"skipped": True, "reason": "requests not installed — full version needed (pip install requests)"}

        payload = {
            "Signomy_Seed_DOI__c": event.get("seed_doi", ""),
            "Flame_Results__c": json.dumps(event.get("flame_results", {})),
            "Commitment_Delta__c": event.get("commitment_delta", 0.0),
            "Operator_Context__c": event.get("operator_context", ""),
            "Royalty_Obligation__c": event.get("commitment_delta", 0) > 0.95,
            "Timestamp__c": datetime.now(timezone.utc).isoformat(),
        }
        try:
            resp = requests.post(
                f"{self.instance_url}/services/data/v63.0/sobjects/Signomy_Audit_Log__e",
                headers={
                    "Authorization": f"Bearer {self.access_token}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=10,
            )
            return {"success": resp.status_code == 201, "status_code": resp.status_code}
        except Exception as e:
            return {"error": str(e)}


class SplunkSink:
    """Push constitutional audit logs to Splunk HEC."""

    def __init__(self, config: dict):
        self.url = config.get("url", "")
        self.hec_token = config.get("hec_token", "")
        self.index = config.get("index", "moses_audit")
        self.sourcetype = config.get("sourcetype", "moses:constitutional_trace")
        self.available = _REQUESTS_AVAILABLE and bool(self.url) and bool(self.hec_token)

    def push(self, event: dict) -> dict:
        if not self.available:
            return {"skipped": True, "reason": "requests not installed or URL/token missing — full version needed"}

        payload = {
            "time": datetime.now(timezone.utc).timestamp(),
            "index": self.index,
            "sourcetype": self.sourcetype,
            "source": "commitgov",
            "event": event,
        }
        try:
            resp = requests.post(
                self.url,
                headers={"Authorization": f"Splunk {self.hec_token}"},
                json=payload,
                timeout=10,
                verify=True,
            )
            return {"success": resp.status_code == 200, "status_code": resp.status_code}
        except Exception as e:
            return {"error": str(e)}


class ConstitutionalCognitiveSink:
    """Unified sink — emits OTel + pushes to Salesforce + Splunk in one call."""

    def __init__(
        self,
        otel_tracer=None,
        salesforce_sink: Optional[SalesforceEventLogSink] = None,
        splunk_sink: Optional[SplunkSink] = None,
    ):
        self.otel = otel_tracer
        self.salesforce = salesforce_sink
        self.splunk = splunk_sink

    def emit(self, evaluation_result: dict, span_name: str = "moses_action") -> dict:
        results = {"otel": None, "salesforce": None, "splunk": None}

        if self.otel:
            from commitgov.enterprise.otel_tracing import trace_governance_evaluation
            results["otel"] = trace_governance_evaluation(
                self.otel, evaluation_result.get("action", ""),
                evaluation_result.get("governance_state", {}),
                evaluation_result.get("flame_results"),
                evaluation_result.get("commitment_delta"),
                evaluation_result.get("seed_doi"),
            )

        if self.salesforce:
            results["salesforce"] = self.salesforce.push(evaluation_result)

        if self.splunk:
            results["splunk"] = self.splunk.push(evaluation_result)

        return results
