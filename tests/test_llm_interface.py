"""
test_llm_interface.py
---------------------
Tests for the LLM interface stub (Invariant 2).

Verifies:
  - ``generate()`` raises ``LLMNotImplementedError`` unconditionally.
  - The interface exists and is callable (contract for future impl).
  - ``LLMNotImplementedError`` is a subclass of ``NotImplementedError``.
  - The error message references the invariant.
"""
from __future__ import annotations

import pytest

from tool_runtime.py.llm_interface import LLMInterface, LLMNotImplementedError


class TestLLMStub:
    def test_generate_raises_llm_not_implemented(self):
        """Invariant 2: LLM output cannot mutate persistent state (v1 stub)."""
        llm = LLMInterface()
        with pytest.raises(LLMNotImplementedError):
            llm.generate("summarise this document")

    def test_generate_raises_for_any_prompt(self):
        llm = LLMInterface()
        for prompt in ("", "hello", "x" * 10_000):
            with pytest.raises(LLMNotImplementedError):
                llm.generate(prompt)

    def test_error_message_mentions_v1(self):
        llm = LLMInterface()
        with pytest.raises(LLMNotImplementedError, match="v1"):
            llm.generate("test")

    def test_error_message_mentions_persistent_state(self):
        llm = LLMInterface()
        with pytest.raises(LLMNotImplementedError, match="persistent"):
            llm.generate("test")

    def test_llm_not_implemented_is_not_implemented_error(self):
        """LLMNotImplementedError must be a NotImplementedError subclass."""
        assert issubclass(LLMNotImplementedError, NotImplementedError)

    def test_interface_has_generate_method(self):
        llm = LLMInterface()
        assert hasattr(llm, "generate")
        assert callable(llm.generate)

    def test_no_state_mutation_on_call(self, tmp_path):
        """
        Calling generate() must not create files or directories — it raises
        before any I/O occurs.
        """
        files_before = set(tmp_path.rglob("*"))
        llm = LLMInterface()
        with pytest.raises(LLMNotImplementedError):
            llm.generate("write something to disk")
        files_after = set(tmp_path.rglob("*"))
        assert files_before == files_after
