"""
test_run_context.py
-------------------
Tests for RunContext — the ledger-backed, durable execution context.

Key behaviours:
- ``create`` emits a ``run_created`` ledger event and starts in ``created``.
- ``transition`` persists valid transitions to the ledger.
- ``load`` reconstructs state by replaying ledger events (round-trip).
- Invalid transitions raise without mutating the ledger.
- ``load`` on a missing ledger raises ``FileNotFoundError``.
"""
from __future__ import annotations

import pytest

from tool_runtime.py.run_context import RunContext
from tool_runtime.py.state_machine import InvalidTransitionError


class TestCreate:
    def test_initial_state_is_created(self, tmp_path):
        ctx = RunContext.create(run_id="r1", runs_root=tmp_path / "runs")
        assert ctx.state == "created"

    def test_run_id_preserved(self, tmp_path):
        ctx = RunContext.create("my-run", tmp_path / "runs")
        assert ctx.run_id == "my-run"

    def test_ledger_file_created(self, tmp_path):
        RunContext.create("r1", tmp_path / "runs")
        assert (tmp_path / "runs" / "r1" / "ledger.jsonl").exists()

    def test_run_created_event_written(self, tmp_path):
        ctx = RunContext.create("r1", tmp_path / "runs")
        events = ctx.ledger.replay()
        assert any(e.event_type == "run_created" for e in events)

    def test_run_created_event_contains_run_id(self, tmp_path):
        ctx = RunContext.create("r1", tmp_path / "runs")
        ev = next(e for e in ctx.ledger.replay() if e.event_type == "run_created")
        assert ev.payload["run_id"] == "r1"


class TestTransition:
    def test_transition_updates_state(self, tmp_path):
        ctx = RunContext.create("r1", tmp_path / "runs")
        ctx.transition("running")
        assert ctx.state == "running"

    def test_transition_writes_ledger_event(self, tmp_path):
        ctx = RunContext.create("r1", tmp_path / "runs")
        ctx.transition("running")
        events = ctx.ledger.replay()
        transition_events = [e for e in events if e.event_type == "state_transition"]
        assert len(transition_events) == 1
        assert transition_events[0].payload == {"from": "created", "to": "running"}

    def test_full_path_events_recorded(self, tmp_path):
        ctx = RunContext.create("r1", tmp_path / "runs")
        ctx.transition("running")
        ctx.transition("blocked")
        ctx.transition("running")
        ctx.transition("completed")
        transitions = [
            e for e in ctx.ledger.replay() if e.event_type == "state_transition"
        ]
        expected = [
            {"from": "created", "to": "running"},
            {"from": "running", "to": "blocked"},
            {"from": "blocked", "to": "running"},
            {"from": "running", "to": "completed"},
        ]
        assert [t.payload for t in transitions] == expected

    def test_invalid_transition_raises(self, tmp_path):
        ctx = RunContext.create("r1", tmp_path / "runs")
        with pytest.raises(InvalidTransitionError):
            ctx.transition("completed")  # must go through running

    def test_invalid_transition_does_not_write_ledger(self, tmp_path):
        ctx = RunContext.create("r1", tmp_path / "runs")
        event_count_before = len(ctx.ledger.replay())
        with pytest.raises(InvalidTransitionError):
            ctx.transition("completed")
        # No new ledger entries
        assert len(ctx.ledger.replay()) == event_count_before

    def test_invalid_transition_does_not_change_state(self, tmp_path):
        ctx = RunContext.create("r1", tmp_path / "runs")
        with pytest.raises(InvalidTransitionError):
            ctx.transition("completed")
        assert ctx.state == "created"


class TestLoad:
    def test_load_reconstructs_state(self, tmp_path):
        ctx = RunContext.create("r1", tmp_path / "runs")
        ctx.transition("running")
        ctx2 = RunContext.load("r1", tmp_path / "runs")
        assert ctx2.state == "running"

    def test_load_reconstructs_after_block(self, tmp_path):
        ctx = RunContext.create("r1", tmp_path / "runs")
        ctx.transition("running")
        ctx.transition("blocked")
        ctx2 = RunContext.load("r1", tmp_path / "runs")
        assert ctx2.state == "blocked"

    def test_load_reconstructs_completed(self, tmp_path):
        ctx = RunContext.create("r1", tmp_path / "runs")
        ctx.transition("running")
        ctx.transition("completed")
        ctx2 = RunContext.load("r1", tmp_path / "runs")
        assert ctx2.state == "completed"

    def test_load_preserves_run_id(self, tmp_path):
        RunContext.create("my-run", tmp_path / "runs")
        ctx2 = RunContext.load("my-run", tmp_path / "runs")
        assert ctx2.run_id == "my-run"

    def test_load_missing_ledger_raises(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            RunContext.load("nonexistent", tmp_path / "runs")

    def test_load_does_not_duplicate_events(self, tmp_path):
        """Reloading should not append new events."""
        ctx = RunContext.create("r1", tmp_path / "runs")
        ctx.transition("running")
        count_before = len(ctx.ledger.replay())

        RunContext.load("r1", tmp_path / "runs")
        count_after = len(ctx.ledger.replay())
        assert count_before == count_after
