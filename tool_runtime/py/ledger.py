"""
ledger.py
---------
Append-only event ledger stored as newline-delimited JSON (JSONL).

Each call to ``Ledger.append()`` writes exactly one line; existing lines
are never modified or deleted.  ``Ledger.replay()`` reads all lines and
returns them as ``LedgerEvent`` instances in insertion order.

The ledger path is validated through ``path_guard.assert_within_runs``
on construction — Invariant 4 is enforced at the boundary.
"""
from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from tool_runtime.py.path_guard import PathGuardError, assert_within_runs  # noqa: F401


@dataclass
class LedgerEvent:
    """A single immutable entry in the ledger."""

    event_type: str
    payload: dict
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class Ledger:
    """
    Append-only JSONL ledger bound to a single run directory.

    Construction validates that the path is inside ``runs/<run_id>/``
    (via ``assert_within_runs``).  The parent directory is created
    automatically if it does not exist.
    """

    def __init__(self, path: Path | str, *, runs_root: Path | None = None) -> None:
        """
        :param path:       Full path to the ledger file (e.g. ``runs/r1/ledger.jsonl``).
        :param runs_root:  Override runs root for the path guard check.
                           Passed through to ``assert_within_runs``.
        """
        self._path = assert_within_runs(path, runs_root=runs_root)
        self._path.parent.mkdir(parents=True, exist_ok=True)

    @property
    def path(self) -> Path:
        return self._path

    def append(self, event: LedgerEvent) -> None:
        """Append a single event as a JSON line.  Never overwrites existing lines."""
        line = json.dumps(asdict(event), ensure_ascii=False) + "\n"
        with self._path.open("a", encoding="utf-8") as fh:
            fh.write(line)

    def replay(self) -> list[LedgerEvent]:
        """
        Read all events from disk in insertion order.

        Returns an empty list if the ledger file does not yet exist.
        """
        if not self._path.exists():
            return []
        events: list[LedgerEvent] = []
        for line in self._path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                d = json.loads(line)
                events.append(LedgerEvent(**d))
        return events
