"""
test_tool_runtime.py
--------------------
Tests for ToolRuntime (Invariants 1 and 6) and ApprovalStore.

Key invariants verified:
  Invariant 1: No execute-tier invocation without approved gate.
  Invariant 6: ToolRuntime enforces tier independent of upstream suggestion.

Additional behaviours:
  - observe-tier tools are dispatched freely.
  - execute-tier tools require register → approve → invoke_envelope.
  - invoke() raises immediately for execute-tier tools.
  - Run must be in 'running' state for any invocation.
  - Unknown envelope IDs raise KeyError.
  - Ledger records tool_envelope_registered and tool_invoked events.
"""
from __future__ import annotations

import pytest

from tool_runtime.py.approval_store import ApprovalStore
from tool_runtime.py.run_context import RunContext
from tool_runtime.py.tool_runtime import MissingApprovalError, ToolRuntime


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_runtime(tmp_path, run_id="r1"):
    ctx = RunContext.create(run_id, tmp_path / "runs")
    ctx.transition("running")
    store = ApprovalStore(ctx.ledger)
    rt = ToolRuntime(ctx, store)
    return ctx, store, rt


# ---------------------------------------------------------------------------
# Observe-tier (freely permitted)
# ---------------------------------------------------------------------------

class TestObserveTier:
    def test_observe_tool_dispatched_without_approval(self, tmp_path):
        _, _, rt = make_runtime(tmp_path)
        result = rt.invoke("hash_file", tier="observe", parameters={"path": "x.pdf"})
        assert result["status"] == "ok"
        assert "envelope_id" in result

    def test_observe_tool_writes_invoked_event(self, tmp_path):
        ctx, _, rt = make_runtime(tmp_path)
        rt.invoke("hash_file", tier="observe", parameters={})
        invoked = [e for e in ctx.ledger.replay() if e.event_type == "tool_invoked"]
        assert len(invoked) == 1
        assert invoked[0].payload["tool_name"] == "hash_file"

    def test_observe_envelope_registered_event_written(self, tmp_path):
        ctx, _, rt = make_runtime(tmp_path)
        rt.invoke("hash_file", tier="observe", parameters={})
        registered = [e for e in ctx.ledger.replay() if e.event_type == "tool_envelope_registered"]
        assert len(registered) == 1


# ---------------------------------------------------------------------------
# Execute-tier (requires approval gate — Invariant 1)
# ---------------------------------------------------------------------------

class TestExecuteTier:
    def test_direct_invoke_of_execute_tool_raises(self, tmp_path):
        _, _, rt = make_runtime(tmp_path)
        with pytest.raises(MissingApprovalError):
            rt.invoke("write_artifact", tier="execute", parameters={})

    def test_invoke_envelope_without_approval_raises(self, tmp_path):
        _, store, rt = make_runtime(tmp_path)
        env_id = rt.register_envelope("write_artifact", "execute", {})
        with pytest.raises(MissingApprovalError):
            rt.invoke_envelope(env_id)

    def test_invoke_envelope_after_approval_succeeds(self, tmp_path):
        _, store, rt = make_runtime(tmp_path)
        env_id = rt.register_envelope("write_artifact", "execute", {})
        store.approve(env_id, approved_by="human")
        result = rt.invoke_envelope(env_id)
        assert result["status"] == "ok"
        assert result["envelope_id"] == env_id

    def test_approval_store_returns_approval_id(self, tmp_path):
        ctx, store, rt = make_runtime(tmp_path)
        env_id = rt.register_envelope("write_artifact", "execute", {})
        appr_id = store.approve(env_id, approved_by="ops")
        assert appr_id  # non-empty UUID string

    def test_approval_recorded_in_ledger(self, tmp_path):
        ctx, store, rt = make_runtime(tmp_path)
        env_id = rt.register_envelope("write_artifact", "execute", {})
        store.approve(env_id, approved_by="ops", notes="Looks good.")
        approvals = [e for e in ctx.ledger.replay() if e.event_type == "approval_granted"]
        assert len(approvals) == 1
        assert approvals[0].payload["envelope_id"] == env_id
        assert approvals[0].payload["approved_by"] == "ops"
        assert approvals[0].payload["notes"] == "Looks good."

    def test_unapproved_envelope_is_not_approved(self, tmp_path):
        ctx, store, rt = make_runtime(tmp_path)
        env_id = rt.register_envelope("write_artifact", "execute", {})
        assert not store.is_approved(env_id)

    def test_approved_envelope_is_approved(self, tmp_path):
        ctx, store, rt = make_runtime(tmp_path)
        env_id = rt.register_envelope("write_artifact", "execute", {})
        store.approve(env_id, approved_by="human")
        assert store.is_approved(env_id)


# ---------------------------------------------------------------------------
# Invariant 6: ToolRuntime enforces tier independent of caller
# ---------------------------------------------------------------------------

class TestInvariant6TierEnforcement:
    def test_execute_only_tool_blocked_even_when_caller_says_observe(self, tmp_path):
        """
        Invariant 6: even if the caller lies and passes tier='observe' for
        write_artifact (which is in _EXECUTE_ONLY_TOOLS), the runtime
        upgrades it to 'execute' and requires approval.
        """
        _, _, rt = make_runtime(tmp_path)
        with pytest.raises(MissingApprovalError):
            rt.invoke("write_artifact", tier="observe", parameters={})

    def test_effective_tier_recorded_in_ledger(self, tmp_path):
        """The ledger must record the runtime-enforced tier, not the caller's."""
        ctx, _, rt = make_runtime(tmp_path)
        env_id = rt.register_envelope("write_artifact", tier="observe", parameters={})
        ev = next(
            e for e in ctx.ledger.replay()
            if e.event_type == "tool_envelope_registered"
            and e.payload["envelope_id"] == env_id
        )
        assert ev.payload["tier"] == "execute"  # upgraded by runtime

    def test_non_execute_only_tool_observe_tier_preserved(self, tmp_path):
        ctx, _, rt = make_runtime(tmp_path)
        env_id = rt.register_envelope("hash_file", tier="observe", parameters={})
        ev = next(
            e for e in ctx.ledger.replay()
            if e.event_type == "tool_envelope_registered"
            and e.payload["envelope_id"] == env_id
        )
        assert ev.payload["tier"] == "observe"

    def test_merge_pdf_is_execute_only(self, tmp_path):
        _, _, rt = make_runtime(tmp_path)
        with pytest.raises(MissingApprovalError):
            rt.invoke("merge_pdf", tier="observe", parameters={})

    def test_stamp_pdf_is_execute_only(self, tmp_path):
        _, _, rt = make_runtime(tmp_path)
        with pytest.raises(MissingApprovalError):
            rt.invoke("stamp_pdf", tier="observe", parameters={})


# ---------------------------------------------------------------------------
# Run state guard
# ---------------------------------------------------------------------------

class TestRunStateGuard:
    def test_invoke_fails_when_run_in_created_state(self, tmp_path):
        ctx = RunContext.create("r1", tmp_path / "runs")
        # deliberately NOT transitioning to running
        store = ApprovalStore(ctx.ledger)
        rt = ToolRuntime(ctx, store)
        with pytest.raises(RuntimeError, match="not in running state"):
            rt.invoke("hash_file", tier="observe", parameters={})

    def test_register_fails_when_run_blocked(self, tmp_path):
        ctx = RunContext.create("r1", tmp_path / "runs")
        ctx.transition("running")
        ctx.transition("blocked")
        store = ApprovalStore(ctx.ledger)
        rt = ToolRuntime(ctx, store)
        with pytest.raises(RuntimeError, match="not in running state"):
            rt.register_envelope("hash_file", tier="observe", parameters={})

    def test_invoke_envelope_fails_when_run_completed(self, tmp_path):
        ctx, store, rt = make_runtime(tmp_path)
        env_id = rt.register_envelope("hash_file", "observe", {})
        ctx.transition("completed")
        with pytest.raises(RuntimeError, match="not in running state"):
            rt.invoke_envelope(env_id)


# ---------------------------------------------------------------------------
# Unknown envelope
# ---------------------------------------------------------------------------

class TestUnknownEnvelope:
    def test_invoke_unknown_envelope_raises_key_error(self, tmp_path):
        _, _, rt = make_runtime(tmp_path)
        with pytest.raises(KeyError, match="Unknown envelope_id"):
            rt.invoke_envelope("does-not-exist")
