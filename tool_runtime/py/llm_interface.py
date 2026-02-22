"""
llm_interface.py
----------------
Enforces Invariant 2: LLM output cannot mutate persistent state.

In v1 this is implemented as a stub that raises ``LLMNotImplementedError``
on any invocation of ``generate()``.  The interface is defined here so
that future implementors have a clear contract to fulfil.

**Contract for future implementations:**
  - ``generate()`` MUST NOT write to the ledger, the filesystem, or any
    other persistent store directly.
  - Output must be returned as a plain string and routed through the
    normal ToolRuntime / approval pipeline if it is to influence state.
  - The LLM call itself must be observable but not directly executable.
"""
from __future__ import annotations


class LLMNotImplementedError(NotImplementedError):
    """
    Raised when LLM generation is attempted in v1.

    Invariant 2: LLM output cannot mutate persistent state.
    This error signals that no LLM is wired up in v1 — all execution
    is deterministic and local.
    """


class LLMInterface:
    """
    Stub LLM interface.

    ``generate()`` raises ``LLMNotImplementedError`` unconditionally in v1,
    preventing any code path from accidentally routing LLM output directly
    into persistent state.

    To add LLM support in a future version:
      1. Subclass or replace this implementation.
      2. Ensure ``generate()`` returns a plain ``str`` only.
      3. Route that string through ``ToolRuntime.register_envelope`` +
         ``ApprovalStore.approve`` before any state mutation occurs.
    """

    def generate(self, prompt: str) -> str:  # noqa: ARG002  (unused in stub)
        """
        Generate a response for *prompt*.

        :raises LLMNotImplementedError: always (v1 stub).
        """
        raise LLMNotImplementedError(
            "LLM generation is not implemented in v1. "
            "All execution is deterministic and local. "
            "Future implementations must route LLM output through the "
            "approval pipeline and must not allow it to mutate persistent "
            "state directly."
        )
