"""
run_context.py
--------------
Combines a ``Ledger`` with a ``StateMachine`` to produce a durable,
ledger-backed run context.

All state transitions are:
  1. Validated by the state machine (raises on invalid).
  2. Persisted to the ledger only if validation succeeded.

``RunContext.load()`` reconstructs state by replaying ``state_transition``
events from the ledger — the ledger is the single source of truth.
"""
from __future__ import annotations

from pathlib import Path

from tool_runtime.py.ledger import Ledger, LedgerEvent
from tool_runtime.py.state_machine import StateMachine


class RunContext:
    """
    Durable execution context for a single run.

    State is persisted to and reconstructed from the ledger — there is no
    separate "run.json" state file.  This satisfies Invariant 3 (all
    state derives from ledger events).
    """

    def __init__(
        self,
        run_id: str,
        ledger: Ledger,
        sm: StateMachine,
        *,
        runs_root: Path,
    ) -> None:
        self._run_id = run_id
        self._ledger = ledger
        self._sm = sm
        self._runs_root = runs_root

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def run_id(self) -> str:
        return self._run_id

    @property
    def state(self) -> str:
        return self._sm.state

    @property
    def ledger(self) -> Ledger:
        return self._ledger

    @property
    def runs_root(self) -> Path:
        return self._runs_root

    # ------------------------------------------------------------------
    # Factory methods
    # ------------------------------------------------------------------

    @classmethod
    def create(cls, run_id: str, runs_root: Path) -> "RunContext":
        """
        Create a brand-new run.

        Writes a ``run_created`` event to the ledger and returns a context
        in ``created`` state.
        """
        ledger = Ledger(
            runs_root / run_id / "ledger.jsonl",
            runs_root=runs_root,
        )
        ledger.append(LedgerEvent("run_created", {"run_id": run_id}))
        sm = StateMachine("created")
        return cls(run_id, ledger, sm, runs_root=runs_root)

    @classmethod
    def load(cls, run_id: str, runs_root: Path) -> "RunContext":
        """
        Reconstruct a run from its ledger.

        Replays all ``state_transition`` events in order to recover the
        current state.  Raises ``FileNotFoundError`` if the ledger does not
        exist.
        """
        ledger_path = runs_root / run_id / "ledger.jsonl"
        if not ledger_path.exists():
            raise FileNotFoundError(
                f"Ledger not found for run {run_id!r}: {ledger_path}"
            )
        ledger = Ledger(ledger_path, runs_root=runs_root)
        sm = StateMachine("created")
        for ev in ledger.replay():
            if ev.event_type == "state_transition":
                sm.transition(ev.payload["to"])
        return cls(run_id, ledger, sm, runs_root=runs_root)

    # ------------------------------------------------------------------
    # Mutation
    # ------------------------------------------------------------------

    def transition(self, target: str) -> None:
        """
        Transition to *target* state.

        The state machine validates the transition before the ledger is
        written — if the transition is invalid the ledger is NOT mutated.

        :raises InvalidTransitionError: if the transition is not permitted.
        """
        prev = self._sm.state
        self._sm.transition(target)  # raises on invalid — ledger untouched if it does
        self._ledger.append(
            LedgerEvent("state_transition", {"from": prev, "to": target})
        )
