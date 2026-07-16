"""MissionEnvelope — YAML wrapper for tasks with commitment constraints.

Lightweight: uses json if yaml not installed.
Full: loads YAML mission envelopes with policies, auth, exit criteria.

© 2026 Ello Cello LLC. Patent Pending: Serial No. 63/877,177
"""

import json
from dataclasses import dataclass, field
from typing import Optional

_YAML_AVAILABLE = False
try:
    import yaml
    _YAML_AVAILABLE = True
except ImportError:
    pass


@dataclass
class MissionEnvelope:
    """YAML wrapper for a task with commitment constraints + policies + auth."""
    label: str = ""
    description: str = ""
    missions: dict = field(default_factory=dict)
    agents: dict = field(default_factory=dict)
    connections: dict = field(default_factory=dict)
    policies: list = field(default_factory=list)
    scripted_gates: list = field(default_factory=list)
    exit_criteria: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "label": self.label,
            "description": self.description,
            "missions": self.missions,
            "agents": self.agents,
            "connections": self.connections,
            "policies": self.policies,
            "scripted_gates": self.scripted_gates,
            "exit_criteria": self.exit_criteria,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "MissionEnvelope":
        return cls(
            label=d.get("label", ""),
            description=d.get("description", ""),
            missions=d.get("missions", {}),
            agents=d.get("agents", {}),
            connections=d.get("connections", {}),
            policies=d.get("policies", []),
            scripted_gates=d.get("scripted_gates", []),
            exit_criteria=d.get("exit_criteria", []),
        )


class MissionEnvelopeLoader:
    """Loads mission envelopes from YAML or JSON files."""

    def __init__(self):
        self.yaml_available = _YAML_AVAILABLE

    def load(self, path: str) -> MissionEnvelope:
        """Load envelope from file. Auto-detects YAML vs JSON."""
        with open(path) as f:
            content = f.read()

        if path.endswith(".yaml") or path.endswith(".yml"):
            if not self.yaml_available:
                raise ImportError("PyYAML not installed — full version needed (pip install pyyaml)")
            data = yaml.safe_load(content)
        else:
            data = json.loads(content)

        return MissionEnvelope.from_dict(data)

    def load_string(self, content: str, format: str = "yaml") -> MissionEnvelope:
        """Load envelope from string."""
        if format == "yaml":
            if not self.yaml_available:
                # Fallback: try JSON
                try:
                    data = json.loads(content)
                except json.JSONDecodeError:
                    raise ImportError("PyYAML not installed and content is not valid JSON")
            else:
                data = yaml.safe_load(content)
        else:
            data = json.loads(content)
        return MissionEnvelope.from_dict(data)

    def validate(self, envelope: MissionEnvelope) -> dict:
        """Validate envelope has required fields."""
        errors = []
        if not envelope.label:
            errors.append("Missing required field: label")
        return {"valid": len(errors) == 0, "errors": errors}
