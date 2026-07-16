"""Tests for commitgov.progress — task tracking + recovery flags."""

import json
from pathlib import Path

import pytest
from commitgov.progress import (
    ProgressTracker,
    TaskProgress,
)


class TestProgressTracker:

    def test_start_task(self, tmp_path):
        tracker = ProgressTracker(path=str(tmp_path / "progress.json"))
        tracker.start("deploy application")
        prog = tracker.load()
        assert prog.task == "deploy application"
        assert prog.status == "in_progress"
        assert prog.steps == []

    def test_log_step(self, tmp_path):
        tracker = ProgressTracker(path=str(tmp_path / "progress.json"))
        tracker.start("test task")
        tracker.step("read config")
        tracker.step("write file")
        prog = tracker.load()
        assert len(prog.steps) == 2
        assert prog.steps[0]["action"] == "read config"
        assert prog.steps[1]["action"] == "write file"

    def test_done(self, tmp_path):
        tracker = ProgressTracker(path=str(tmp_path / "progress.json"))
        tracker.start("test task")
        tracker.step("do thing")
        tracker.done()
        prog = tracker.load()
        assert prog.status == "complete"

    def test_reset(self, tmp_path):
        path = str(tmp_path / "progress.json")
        tracker = ProgressTracker(path=path)
        tracker.start("test")
        assert Path(path).exists()
        tracker.reset()
        assert not Path(path).exists()

    def test_flag_recovery(self, tmp_path):
        tracker = ProgressTracker(path=str(tmp_path / "progress.json"))
        tracker.start("test")
        tracker.flag_recovery()
        prog = tracker.load()
        assert prog.recovery_needed is True

    def test_clear_recovery(self, tmp_path):
        tracker = ProgressTracker(path=str(tmp_path / "progress.json"))
        tracker.start("test")
        tracker.flag_recovery()
        tracker.step("recovery step")  # should clear recovery
        prog = tracker.load()
        assert prog.recovery_needed is False

    def test_no_active_task(self, tmp_path):
        tracker = ProgressTracker(path=str(tmp_path / "progress.json"))
        prog = tracker.load()
        assert prog.task is None or prog.task == ""

    def test_step_count(self, tmp_path):
        tracker = ProgressTracker(path=str(tmp_path / "progress.json"))
        tracker.start("test")
        for i in range(5):
            tracker.step(f"step_{i}")
        assert tracker.step_count == 5


class TestTaskProgress:

    def test_fields(self):
        prog = TaskProgress(task="test", status="in_progress")
        assert prog.task == "test"
        assert prog.status == "in_progress"
        assert prog.steps == []
        assert prog.recovery_needed is False

    def test_to_dict(self):
        prog = TaskProgress(task="test", status="complete")
        d = prog.to_dict()
        assert d["task"] == "test"
        assert d["status"] == "complete"
