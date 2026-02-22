"""
test_ledger.py
--------------
Tests for the append-only ledger and path_guard integration.

Key behaviours verified:
- Events are appended and replayed in order.
- The ledger file is strictly append-only (never truncated/overwritten).
- Constructing a Ledger outside ``runs/`` raises ``PathGuardError``.
- Paths with traversal sequences are rejected.
- Replay on a fresh (non-existent) file returns [].
- LedgerEvent fields are round-tripped faithfully.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from tool_runtime.py.ledger import Ledger, LedgerEvent
from tool_runtime.py.path_guard import PathGuardError


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_ledger(runs_root: Path, run_id: str = "test-run") -> Ledger:
    """Create a Ledger with an explicit runs_root so tests are CWD-independent."""
    return Ledger(runs_root / run_id / "ledger.jsonl", runs_root=runs_root)


# ---------------------------------------------------------------------------
# Append & replay
# ---------------------------------------------------------------------------

class TestAppendReplay:
    def test_single_event_round_trips(self, tmp_path):
        ledger = make_ledger(tmp_path / "runs")
        ev = LedgerEvent(event_type="run_created", payload={"run_id": "test-run"})
        ledger.append(ev)

        events = ledger.replay()
        assert len(events) == 1
        assert events[0].event_type == "run_created"
        assert events[0].payload == {"run_id": "test-run"}
        assert events[0].event_id == ev.event_id

    def test_multiple_events_preserved_in_order(self, tmp_path):
        ledger = make_ledger(tmp_path / "runs")
        types = ["run_created", "state_transition", "tool_envelope_registered", "approval_granted"]
        for et in types:
            ledger.append(LedgerEvent(et, {}))

        events = ledger.replay()
        assert [e.event_type for e in events] == types

    def test_replay_empty_on_new_file(self, tmp_path):
        ledger = make_ledger(tmp_path / "runs", "fresh-run")
        assert ledger.replay() == []

    def test_timestamp_is_populated(self, tmp_path):
        ledger = make_ledger(tmp_path / "runs")
        ledger.append(LedgerEvent("run_created", {}))
        ev = ledger.replay()[0]
        assert ev.timestamp  # non-empty string
        assert "T" in ev.timestamp  # ISO-8601 format


# ---------------------------------------------------------------------------
# Append-only guarantee
# ---------------------------------------------------------------------------

class TestAppendOnly:
    def test_second_append_does_not_overwrite_first(self, tmp_path):
        runs = tmp_path / "runs"
        ledger = make_ledger(runs, "r1")
        ledger.append(LedgerEvent("run_created", {}))

        # Verify raw line count = 1
        raw = (runs / "r1" / "ledger.jsonl").read_text().strip().splitlines()
        assert len(raw) == 1

        ledger.append(LedgerEvent("state_transition", {"from": "created", "to": "running"}))

        raw2 = (runs / "r1" / "ledger.jsonl").read_text().strip().splitlines()
        assert len(raw2) == 2

    def test_file_contains_valid_jsonl(self, tmp_path):
        ledger = make_ledger(tmp_path / "runs")
        ledger.append(LedgerEvent("run_created", {"run_id": "x"}))
        ledger.append(LedgerEvent("run_started", {}))

        raw_lines = (tmp_path / "runs" / "test-run" / "ledger.jsonl").read_text().splitlines()
        for line in raw_lines:
            parsed = json.loads(line)  # must not raise
            assert "event_type" in parsed
            assert "payload" in parsed

    def test_parent_dirs_created_automatically(self, tmp_path):
        deep = tmp_path / "runs" / "deep" / "nested"
        ledger = Ledger(deep / "ledger.jsonl", runs_root=tmp_path / "runs")
        ledger.append(LedgerEvent("test", {}))
        assert (deep / "ledger.jsonl").exists()


# ---------------------------------------------------------------------------
# Path guard integration
# ---------------------------------------------------------------------------

class TestPathGuard:
    def test_path_outside_runs_rejected(self, tmp_path):
        """Constructing a Ledger outside runs/ must raise PathGuardError."""
        with pytest.raises(PathGuardError):
            # tmp_path / "etc" / "passwd" is not inside any runs/ directory
            Ledger(
                tmp_path / "etc" / "passwd",
                runs_root=tmp_path / "runs",
            )

    def test_traversal_attempt_rejected(self, tmp_path):
        runs = tmp_path / "runs"
        with pytest.raises(PathGuardError):
            Ledger(
                runs / "r1" / ".." / ".." / "secrets" / "ledger.jsonl",
                runs_root=runs,
            )

    def test_path_inside_runs_accepted(self, tmp_path):
        runs = tmp_path / "runs"
        # Should not raise
        ledger = Ledger(runs / "r1" / "ledger.jsonl", runs_root=runs)
        assert ledger.path.is_relative_to(runs.resolve())
