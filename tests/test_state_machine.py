"""
test_state_machine.py
---------------------
Tests for the closed deterministic state machine.

Valid states:  created → running → blocked → completed
``completed`` is terminal (no further transitions).
"""
from __future__ import annotations

import pytest

from tool_runtime.py.state_machine import InvalidTransitionError, StateMachine


class TestHappyPath:
    def test_created_to_running(self):
        sm = StateMachine("created")
        sm.transition("running")
        assert sm.state == "running"

    def test_running_to_blocked(self):
        sm = StateMachine("running")
        sm.transition("blocked")
        assert sm.state == "blocked"

    def test_blocked_back_to_running(self):
        sm = StateMachine("blocked")
        sm.transition("running")
        assert sm.state == "running"

    def test_running_to_completed(self):
        sm = StateMachine("running")
        sm.transition("completed")
        assert sm.state == "completed"

    def test_full_happy_path_with_block(self):
        sm = StateMachine("created")
        sm.transition("running")
        sm.transition("blocked")
        sm.transition("running")
        sm.transition("completed")
        assert sm.state == "completed"

    def test_full_happy_path_no_block(self):
        sm = StateMachine("created")
        sm.transition("running")
        sm.transition("completed")
        assert sm.state == "completed"

    def test_initial_state_preserved(self):
        sm = StateMachine("created")
        assert sm.state == "created"


class TestInvalidTransitions:
    def test_cannot_skip_running_from_created(self):
        sm = StateMachine("created")
        with pytest.raises(InvalidTransitionError):
            sm.transition("completed")

    def test_cannot_skip_running_to_blocked_from_created(self):
        sm = StateMachine("created")
        with pytest.raises(InvalidTransitionError):
            sm.transition("blocked")

    def test_completed_is_terminal(self):
        sm = StateMachine("completed")
        with pytest.raises(InvalidTransitionError):
            sm.transition("running")

    def test_completed_cannot_go_to_blocked(self):
        sm = StateMachine("completed")
        with pytest.raises(InvalidTransitionError):
            sm.transition("blocked")

    def test_completed_cannot_go_to_created(self):
        sm = StateMachine("completed")
        with pytest.raises(InvalidTransitionError):
            sm.transition("created")

    def test_blocked_cannot_go_to_completed(self):
        sm = StateMachine("blocked")
        with pytest.raises(InvalidTransitionError):
            sm.transition("completed")

    def test_running_cannot_go_to_created(self):
        sm = StateMachine("running")
        with pytest.raises(InvalidTransitionError):
            sm.transition("created")

    def test_invalid_transition_error_message_contains_states(self):
        sm = StateMachine("created")
        with pytest.raises(InvalidTransitionError, match="created"):
            sm.transition("completed")

    def test_state_unchanged_after_invalid_transition(self):
        """Failed transition must NOT mutate state."""
        sm = StateMachine("created")
        with pytest.raises(InvalidTransitionError):
            sm.transition("completed")
        assert sm.state == "created"  # state must be unchanged


class TestConstructor:
    def test_unknown_initial_state_raises(self):
        with pytest.raises(ValueError, match="Unknown state"):
            StateMachine("limbo")

    def test_all_valid_initial_states_accepted(self):
        for state in ("created", "running", "blocked", "completed"):
            sm = StateMachine(state)
            assert sm.state == state
