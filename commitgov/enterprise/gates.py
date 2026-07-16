"""ScriptedGates — declarative fixed-step gates in YAML.

Deterministic pre-execution checks that run before Flames.
Combines with constitutional gates for hybrid guided agent scripts.

© 2026 Ello Cello LLC. Patent Pending: Serial No. 63/877,177
"""

from dataclasses import dataclass, field
from typing import Callable, Optional


@dataclass
class ScriptedGate:
    """A single declarative gate."""
    step: str
    required: bool = True
    config: dict = field(default_factory=dict)


class ScriptedGates:
    """Collection of declarative gates that run before Flames."""

    def __init__(self, gates: Optional[list[ScriptedGate]] = None):
        self._gates = gates or []
        self._handlers: dict[str, Callable[[dict], bool]] = {}

    def add_gate(self, gate: ScriptedGate):
        self._gates.append(gate)

    def register_handler(self, step_name: str, handler: Callable[[dict], bool]):
        """Register a handler function for a gate step."""
        self._handlers[step_name] = handler

    def evaluate(self, context: dict = None) -> dict:
        """
        Run all gates in order. Returns result dict.

        If a required gate fails, evaluation stops.
        """
        context = context or {}
        results = []
        all_passed = True

        for gate in self._gates:
            handler = self._handlers.get(gate.step)
            if handler is None:
                # No handler registered — skip if not required, fail if required
                if gate.required:
                    results.append({"step": gate.step, "passed": False, "reason": "No handler registered"})
                    all_passed = False
                    break
                else:
                    results.append({"step": gate.step, "passed": True, "reason": "Skipped (not required)"})
                continue

            try:
                passed = handler(gate.config)
                results.append({"step": gate.step, "passed": passed})
                if not passed and gate.required:
                    all_passed = False
                    break
            except Exception as e:
                results.append({"step": gate.step, "passed": False, "reason": str(e)})
                if gate.required:
                    all_passed = False
                    break

        return {
            "all_passed": all_passed,
            "gates_evaluated": len(results),
            "results": results,
        }

    @classmethod
    def from_envelope(cls, envelope) -> "ScriptedGates":
        """Create ScriptedGates from a MissionEnvelope's scripted_gates list."""
        gates = []
        for g in envelope.scripted_gates:
            gates.append(ScriptedGate(
                step=g.get("step", ""),
                required=g.get("required", True),
                config=g.get("config", {}),
            ))
        return cls(gates)

    @property
    def gate_count(self) -> int:
        return len(self._gates)
