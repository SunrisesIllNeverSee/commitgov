"""Enterprise YAML Config — declarative config for auth, policies, sinks, gates.

Unified config loader. Lightweight: uses json if yaml not installed.

© 2026 Ello Cello LLC. Patent Pending: Serial No. 63/877,177
"""

import json
import os
from dataclasses import dataclass, field
from typing import Optional

_YAML_AVAILABLE = False
try:
    import yaml
    _YAML_AVAILABLE = True
except ImportError:
    pass


@dataclass
class EnterpriseConfig:
    """Declarative enterprise configuration."""
    auth: dict = field(default_factory=dict)
    policies: list = field(default_factory=list)
    sinks: dict = field(default_factory=dict)
    gates: list = field(default_factory=list)
    otel: dict = field(default_factory=dict)
    royalty: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "auth": self.auth,
            "policies": self.policies,
            "sinks": self.sinks,
            "gates": self.gates,
            "otel": self.otel,
            "royalty": self.royalty,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "EnterpriseConfig":
        return cls(
            auth=d.get("auth", {}),
            policies=d.get("policies", []),
            sinks=d.get("sinks", {}),
            gates=d.get("gates", []),
            otel=d.get("otel", {}),
            royalty=d.get("royalty", {}),
        )


class ConfigLoader:
    """Loads enterprise config from YAML or JSON files."""

    def __init__(self):
        self.yaml_available = _YAML_AVAILABLE

    def load(self, path: str) -> EnterpriseConfig:
        """Load config from file. Auto-detects YAML vs JSON."""
        with open(path) as f:
            content = f.read()

        if path.endswith((".yaml", ".yml")):
            if not self.yaml_available:
                raise ImportError("PyYAML not installed — full version needed (pip install pyyaml)")
            data = yaml.safe_load(content)
        else:
            data = json.loads(content)

        return EnterpriseConfig.from_dict(data)

    def load_string(self, content: str, format: str = "yaml") -> EnterpriseConfig:
        """Load config from string."""
        if format == "yaml":
            if not self.yaml_available:
                try:
                    data = json.loads(content)
                except json.JSONDecodeError:
                    raise ImportError("PyYAML not installed and content is not valid JSON")
            else:
                data = yaml.safe_load(content)
        else:
            data = json.loads(content)
        return EnterpriseConfig.from_dict(data)

    def load_from_env(self, prefix: str = "MOSES_") -> EnterpriseConfig:
        """Load config from environment variables."""
        config = {}
        for key, value in os.environ.items():
            if key.startswith(prefix):
                config_key = key[len(prefix):].lower()
                try:
                    config[config_key] = json.loads(value)
                except json.JSONDecodeError:
                    config[config_key] = value
        return EnterpriseConfig.from_dict(config)

    def validate(self, config: EnterpriseConfig) -> dict:
        """Validate config has required structure."""
        errors = []
        if config.sinks:
            for sink_name, sink_config in config.sinks.items():
                if sink_name == "splunk" and not sink_config.get("url"):
                    errors.append("Splunk sink missing 'url'")
                if sink_name == "splunk" and not sink_config.get("hec_token"):
                    errors.append("Splunk sink missing 'hec_token'")
        return {"valid": len(errors) == 0, "errors": errors}
