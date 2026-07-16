"""MOSES Progress — task tracking + recovery flags.

Gives sessions continuity across context windows. Each governed step
is logged to progress.json. If a step fails, recovery_needed is flagged.

Importable version of claw-gov progress.py.

© 2026 Ello Cello LLC. All rights reserved.
Patent Pending: Serial No. 63/877,177
"""

import hashlib
import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


@dataclass
class TaskProgress:
    """Current task progress state."""
    task: str = ""
    status: str = "idle"  # idle, in_progress, complete, failed
    started_at: str = ""
    completed_at: str = ""
    steps: list = field(default_factory=list)
    recovery_needed: bool = False
    recovery_flagged_at: str = ""

    def to_dict(self) -> dict:
        return {
            "task": self.task,
            "status": self.status,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "steps": self.steps,
            "recovery_needed": self.recovery_needed,
            "recovery_flagged_at": self.recovery_flagged_at,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "TaskProgress":
        return cls(
            task=d.get("task", ""),
            status=d.get("status", "idle"),
            started_at=d.get("started_at", ""),
            completed_at=d.get("completed_at", ""),
            steps=d.get("steps", []),
            recovery_needed=d.get("recovery_needed", False),
            recovery_flagged_at=d.get("recovery_flagged_at", ""),
        )


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ProgressTracker:
    """Tracks task progress across context windows."""

    def __init__(self, path: str = None):
        if path is None:
            path = os.path.expanduser("~/.openclaw/governance/progress.json")
        self._path = path

    def _load(self) -> TaskProgress:
        if not os.path.exists(self._path):
            return TaskProgress()
        with open(self._path) as f:
            return TaskProgress.from_dict(json.load(f))

    def _save(self, prog: TaskProgress):
        os.makedirs(os.path.dirname(self._path) or ".", exist_ok=True)
        with open(self._path, "w") as f:
            json.dump(prog.to_dict(), f, indent=2)

    def load(self) -> TaskProgress:
        return self._load()

    def start(self, task: str):
        prog = TaskProgress(
            task=task,
            status="in_progress",
            started_at=_now(),
        )
        self._save(prog)

    def step(self, action: str):
        prog = self._load()
        step_entry = {
            "action": action,
            "at": _now(),
            "hash": hashlib.sha256(f"{action}{_now()}".encode()).hexdigest()[:16],
        }
        prog.steps.append(step_entry)
        prog.recovery_needed = False  # clear on successful step
        self._save(prog)

    def done(self):
        prog = self._load()
        prog.status = "complete"
        prog.completed_at = _now()
        self._save(prog)

    def reset(self):
        if os.path.exists(self._path):
            os.remove(self._path)

    def flag_recovery(self):
        prog = self._load()
        prog.recovery_needed = True
        prog.recovery_flagged_at = _now()
        self._save(prog)

    @property
    def step_count(self) -> int:
        return len(self._load().steps)
