"""
tool_runtime.py
---------------
Central enforcement point for Invariants 1 and 6.

Invariant 1: No execute-tier tool invocation without an approved gate
             bound to run_id.

Invariant 6: ToolRuntime enforces tier independent of upstream suggestions.
             The ``_EXECUTE_ONLY_TOOLS`` frozenset overrides any caller-
             declared tier for the listed tool names.

Two invocation paths:
  - ``invoke(tool_name, tier, parameters)``  — for observe-tier tools only;
    raises ``MissingApprovalError`` immediately for execute-tier tools.
  - ``register_envelope(...)`` + ``invoke_envelope(envelope_id)`` — the
    two-phase flow for execute-tier tools that require a prior approval.
"""
from __future__ import annotations

import uuid

from tool_runtime.py.approval_store import ApprovalStore
from tool_runtime.py.ledger import LedgerEvent
from tool_runtime.py.run_context import RunContext

# ---------------------------------------------------------------------------
# Execute-only tool registry (Invariant 6)
# Runtime always upgrades these to "execute" regardless of caller's tier arg.
# ---------------------------------------------------------------------------
_EXECUTE_ONLY_TOOLS: frozenset[str] = frozenset(
    {
        "write_artifact",
        "merge_pdf",
        "stamp_pdf",
        "render_pdf",
        "render_cover",   # cover page render is also a write
    }
)


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------

class ToolTierError(Exception):
    """Raised when a tool is invoked with an incompatible tier."""


class MissingApprovalError(Exception):
    """
    Raised when an execute-tier tool is invoked without a prior approval.

    Satisfies Invariant 1.
    """


# ---------------------------------------------------------------------------
# ToolRuntime
# ---------------------------------------------------------------------------

class ToolRuntime:
    """
    Governs all tool invocations within a run.

    Thread-safety: not thread-safe.  One ``ToolRuntime`` per run.
    """

    def __init__(self, ctx: RunContext, store: ApprovalStore) -> None:
        self._ctx = ctx
        self._store = store
        # In-memory registry — populated by register_envelope, keyed by envelope_id.
        # Re-populated from ledger on load (see RunContext.load flow).
        self._envelopes: dict[str, dict] = {}

    # ------------------------------------------------------------------
    # Internal guards
    # ------------------------------------------------------------------

    def _assert_running(self) -> None:
        if self._ctx.state != "running":
            raise RuntimeError(
                f"Run {self._ctx.run_id!r} is not in running state "
                f"(got {self._ctx.state!r}). "
                "Transition to 'running' before invoking tools."
            )

    def _effective_tier(self, tool_name: str, caller_tier: str) -> str:
        """
        Invariant 6: return the tier that will actually be enforced.

        If *tool_name* is in ``_EXECUTE_ONLY_TOOLS``, the result is always
        ``"execute"`` regardless of what the caller declared.
        """
        if tool_name in _EXECUTE_ONLY_TOOLS:
            return "execute"
        return caller_tier

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def register_envelope(
        self,
        tool_name: str,
        tier: str,
        parameters: dict,
    ) -> str:
        """
        Register a tool invocation intent, returning an ``envelope_id``.

        The effective tier is computed (Invariant 6) and the envelope is
        persisted to the ledger before being cached in-memory.

        :returns: ``envelope_id`` (UUID string) for use with ``invoke_envelope``.
        :raises RuntimeError: if the run is not in ``running`` state.
        """
        self._assert_running()
        effective_tier = self._effective_tier(tool_name, tier)
        env_id = str(uuid.uuid4())
        envelope = {
            "envelope_id": env_id,
            "run_id": self._ctx.run_id,
            "tool_name": tool_name,
            "tier": effective_tier,
            "parameters": parameters,
        }
        self._envelopes[env_id] = envelope
        self._ctx.ledger.append(LedgerEvent("tool_envelope_registered", envelope))
        return env_id

    def invoke(
        self,
        tool_name: str,
        tier: str,
        parameters: dict,
    ) -> dict:
        """
        One-shot invocation for **observe-tier** tools.

        If the effective tier (after Invariant-6 override) is ``"execute"``,
        raises ``MissingApprovalError`` immediately — the caller must use the
        ``register_envelope`` / ``invoke_envelope`` two-phase flow instead.

        :raises RuntimeError: if the run is not in ``running`` state.
        :raises MissingApprovalError: if the effective tier is ``"execute"``.
        """
        self._assert_running()
        effective_tier = self._effective_tier(tool_name, tier)
        if effective_tier == "execute":
            raise MissingApprovalError(
                f"Tool {tool_name!r} requires execute-tier approval. "
                "Use register_envelope() to obtain an envelope_id, "
                "approve it via ApprovalStore, then call invoke_envelope()."
            )
        env_id = self.register_envelope(tool_name, tier, parameters)
        return self._dispatch(env_id)

    def invoke_envelope(self, envelope_id: str) -> dict:
        """
        Invoke a previously registered envelope.

        Checks that the approval gate has been satisfied for execute-tier
        envelopes (Invariant 1).

        :raises KeyError: if *envelope_id* is unknown.
        :raises MissingApprovalError: if the envelope is execute-tier and has
                                       not been approved.
        :raises RuntimeError: if the run is not in ``running`` state.
        """
        self._assert_running()
        envelope = self._envelopes.get(envelope_id)
        if envelope is None:
            raise KeyError(
                f"Unknown envelope_id: {envelope_id!r}. "
                "Did you call register_envelope() first?"
            )
        if envelope["tier"] == "execute" and not self._store.is_approved(envelope_id):
            raise MissingApprovalError(
                f"Envelope {envelope_id!r} (tool={envelope['tool_name']!r}) "
                "has not been approved. "
                "Call ApprovalStore.approve(envelope_id, ...) first."
            )
        return self._dispatch(envelope_id)

    # ------------------------------------------------------------------
    # Dispatch (internal — never called directly)
    # ------------------------------------------------------------------

    def _dispatch(self, envelope_id: str) -> dict:
        """Write a ``tool_invoked`` ledger event and return a status dict."""
        envelope = self._envelopes[envelope_id]
        self._ctx.ledger.append(
            LedgerEvent(
                "tool_invoked",
                {
                    "envelope_id": envelope_id,
                    "tool_name": envelope["tool_name"],
                    "tier": envelope["tier"],
                },
            )
        )
        return {"status": "ok", "envelope_id": envelope_id}
