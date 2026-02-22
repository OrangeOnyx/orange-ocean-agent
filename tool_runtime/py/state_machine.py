"""
state_machine.py
----------------
Closed deterministic state machine enforcing Invariant 5.

Valid states and the only transitions allowed:

    created   → running
    running   → blocked | completed
    blocked   → running
    completed → (terminal — no transitions)

Any transition not in this table raises ``InvalidTransitionError``.
State is never mutated when a transition is rejected.
"""
from __future__ import annotations

# Immutable transition table.  Each key maps to the set of states that
# may be transitioned TO from that state.  An empty frozenset = terminal.
TRANSITIONS: dict[str, frozenset[str]] = {
    "created": frozenset({"running"}),
    "running": frozenset({"blocked", "completed"}),
    "blocked": frozenset({"running"}),
    "completed": frozenset(),
}


class InvalidTransitionError(Exception):
    """Raised when a state transition is not permitted by the state machine."""


class StateMachine:
    """
    Enforces Invariant 5: state transitions follow a closed deterministic
    state machine — ``created → running → blocked → completed``.

    ``completed`` is terminal; no further transitions are permitted.
    """

    def __init__(self, initial: str) -> None:
        if initial not in TRANSITIONS:
            raise ValueError(
                f"Unknown state: {initial!r}. "
                f"Valid states: {sorted(TRANSITIONS)}"
            )
        self._state = initial

    @property
    def state(self) -> str:
        """Current state (read-only)."""
        return self._state

    def transition(self, target: str) -> None:
        """
        Attempt to transition to *target*.

        :raises InvalidTransitionError: if the transition is not permitted.
        """
        allowed = TRANSITIONS.get(self._state, frozenset())
        if target not in allowed:
            raise InvalidTransitionError(
                f"Cannot transition from {self._state!r} to {target!r}. "
                f"Allowed transitions from {self._state!r}: {sorted(allowed) or '(none — terminal state)'}"
            )
        # Only mutate state if the check passed — atomicity guarantee.
        self._state = target
