"""
test_schema_validator.py
------------------------
Tests for ``tool_runtime.py.schema_validator``.

Covers:
  - Valid instances pass without error for all three primary schemas.
  - Invalid instances raise ``jsonschema.ValidationError``.
  - Missing required fields are caught.
  - Enum constraints on ``tier`` and ``template`` are enforced.
  - Unknown schema name raises ``FileNotFoundError``.
  - The ``run`` fixture schema validates the provided fixture file.
"""
from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest

from tool_runtime.py.schema_validator import validate, clear_cache

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

FIXTURE_PATH = Path(__file__).resolve().parent.parent / "fixtures" / "dummy_packet.run.json"


@pytest.fixture(autouse=True)
def _reset_cache():
    """Clear the schema cache before each test to avoid cross-test pollution."""
    clear_cache()
    yield
    clear_cache()


# ---------------------------------------------------------------------------
# tool_call_envelope
# ---------------------------------------------------------------------------

class TestToolCallEnvelope:
    SCHEMA = "tool_call_envelope"

    def test_valid_observe_tier(self):
        validate(
            {
                "envelope_id": "env-001",
                "run_id": "run-abc",
                "tool_name": "hash_file",
                "tier": "observe",
                "parameters": {"path": "assets/sample_exhibit_a.pdf"},
            },
            self.SCHEMA,
        )

    def test_valid_execute_tier(self):
        validate(
            {
                "envelope_id": "env-002",
                "run_id": "run-abc",
                "tool_name": "write_artifact",
                "tier": "execute",
                "parameters": {},
                "requested_at": "2026-02-21T00:00:00Z",
            },
            self.SCHEMA,
        )

    def test_valid_empty_parameters(self):
        """parameters must be an object — empty dict is valid."""
        validate(
            {
                "envelope_id": "env-003",
                "run_id": "run-abc",
                "tool_name": "noop",
                "tier": "observe",
                "parameters": {},
            },
            self.SCHEMA,
        )

    def test_invalid_tier_value_rejected(self):
        with pytest.raises(jsonschema.ValidationError, match="tier"):
            validate(
                {
                    "envelope_id": "env-004",
                    "run_id": "run-abc",
                    "tool_name": "write_file",
                    "tier": "admin",  # not in enum
                    "parameters": {},
                },
                self.SCHEMA,
            )

    def test_missing_envelope_id_rejected(self):
        with pytest.raises(jsonschema.ValidationError):
            validate(
                {
                    "run_id": "run-abc",
                    "tool_name": "noop",
                    "tier": "observe",
                    "parameters": {},
                },
                self.SCHEMA,
            )

    def test_missing_parameters_rejected(self):
        with pytest.raises(jsonschema.ValidationError):
            validate(
                {
                    "envelope_id": "env-005",
                    "run_id": "run-abc",
                    "tool_name": "noop",
                    "tier": "observe",
                    # parameters omitted
                },
                self.SCHEMA,
            )

    def test_additional_properties_rejected(self):
        with pytest.raises(jsonschema.ValidationError):
            validate(
                {
                    "envelope_id": "env-006",
                    "run_id": "run-abc",
                    "tool_name": "noop",
                    "tier": "observe",
                    "parameters": {},
                    "secret_override": True,  # not in schema
                },
                self.SCHEMA,
            )


# ---------------------------------------------------------------------------
# approval
# ---------------------------------------------------------------------------

class TestApproval:
    SCHEMA = "approval"

    def test_valid_approval(self):
        validate(
            {
                "approval_id": "appr-001",
                "run_id": "run-abc",
                "envelope_id": "env-001",
                "approved_by": "human-operator",
                "approved_at": "2026-02-21T12:00:00Z",
            },
            self.SCHEMA,
        )

    def test_valid_approval_with_notes(self):
        validate(
            {
                "approval_id": "appr-002",
                "run_id": "run-abc",
                "envelope_id": "env-001",
                "approved_by": "human-operator",
                "approved_at": "2026-02-21T12:00:00Z",
                "notes": "Reviewed and confirmed correct exhibit set.",
            },
            self.SCHEMA,
        )

    def test_missing_envelope_id_rejected(self):
        with pytest.raises(jsonschema.ValidationError):
            validate(
                {
                    "approval_id": "appr-003",
                    "run_id": "run-abc",
                    # envelope_id missing
                    "approved_by": "human",
                    "approved_at": "2026-02-21T12:00:00Z",
                },
                self.SCHEMA,
            )

    def test_missing_approved_by_rejected(self):
        with pytest.raises(jsonschema.ValidationError):
            validate(
                {
                    "approval_id": "appr-004",
                    "run_id": "run-abc",
                    "envelope_id": "env-001",
                    # approved_by missing
                    "approved_at": "2026-02-21T12:00:00Z",
                },
                self.SCHEMA,
            )

    def test_missing_approved_at_rejected(self):
        with pytest.raises(jsonschema.ValidationError):
            validate(
                {
                    "approval_id": "appr-005",
                    "run_id": "run-abc",
                    "envelope_id": "env-001",
                    "approved_by": "human",
                    # approved_at missing
                },
                self.SCHEMA,
            )

    def test_additional_properties_rejected(self):
        with pytest.raises(jsonschema.ValidationError):
            validate(
                {
                    "approval_id": "appr-006",
                    "run_id": "run-abc",
                    "envelope_id": "env-001",
                    "approved_by": "human",
                    "approved_at": "2026-02-21T12:00:00Z",
                    "injected_field": "bad",
                },
                self.SCHEMA,
            )


# ---------------------------------------------------------------------------
# renderer_payload
# ---------------------------------------------------------------------------

class TestRendererPayload:
    SCHEMA = "renderer_payload"

    def test_valid_cover_page(self):
        validate(
            {
                "run_id": "run-abc",
                "template": "cover_page",
                "data": {"title": "Test Packet"},
            },
            self.SCHEMA,
        )

    def test_valid_timeline(self):
        validate(
            {
                "run_id": "run-abc",
                "template": "timeline",
                "data": {"events": []},
            },
            self.SCHEMA,
        )

    def test_valid_evidence_index(self):
        validate(
            {
                "run_id": "run-abc",
                "template": "evidence_index",
                "data": {},
            },
            self.SCHEMA,
        )

    def test_unknown_template_rejected(self):
        with pytest.raises(jsonschema.ValidationError, match="template"):
            validate(
                {
                    "run_id": "run-abc",
                    "template": "executive_summary",  # not in enum
                    "data": {},
                },
                self.SCHEMA,
            )

    def test_missing_run_id_rejected(self):
        with pytest.raises(jsonschema.ValidationError):
            validate(
                {
                    "template": "cover_page",
                    "data": {},
                },
                self.SCHEMA,
            )

    def test_missing_data_rejected(self):
        with pytest.raises(jsonschema.ValidationError):
            validate(
                {
                    "run_id": "run-abc",
                    "template": "cover_page",
                    # data missing
                },
                self.SCHEMA,
            )


# ---------------------------------------------------------------------------
# run (fixture schema)
# ---------------------------------------------------------------------------

class TestRunSchema:
    SCHEMA = "run"

    def test_fixture_validates(self):
        """The provided dummy_packet.run.json must pass schema validation."""
        assert FIXTURE_PATH.exists(), f"Fixture not found at {FIXTURE_PATH}"
        payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        validate(payload, self.SCHEMA)

    def test_minimal_valid_run(self):
        validate(
            {
                "request": {
                    "title": "Minimal Run",
                    "run_purpose": "Unit test",
                    "prepared_for": "QA",
                    "prepared_by": "Test Suite",
                    "summary": "Minimal fixture.",
                    "timeline": [],
                    "evidence_index": [],
                    "exhibits": [],
                }
            },
            self.SCHEMA,
        )

    def test_exhibit_type_must_be_pdf_or_image(self):
        with pytest.raises(jsonschema.ValidationError):
            validate(
                {
                    "request": {
                        "title": "T",
                        "run_purpose": "P",
                        "prepared_for": "F",
                        "prepared_by": "B",
                        "summary": "S",
                        "timeline": [],
                        "evidence_index": [],
                        "exhibits": [
                            {
                                "exhibit_id": "C",
                                "title": "Word Doc",
                                "type": "docx",  # invalid
                                "asset_ref": "doc.docx",
                                "date": "2026-02-21",
                            }
                        ],
                    }
                },
                self.SCHEMA,
            )

    def test_missing_request_key_rejected(self):
        with pytest.raises(jsonschema.ValidationError):
            validate({}, self.SCHEMA)

    def test_additional_top_level_keys_rejected(self):
        with pytest.raises(jsonschema.ValidationError):
            validate(
                {
                    "request": {
                        "title": "T",
                        "run_purpose": "P",
                        "prepared_for": "F",
                        "prepared_by": "B",
                        "summary": "S",
                        "timeline": [],
                        "evidence_index": [],
                        "exhibits": [],
                    },
                    "extra_key": "bad",
                },
                self.SCHEMA,
            )


# ---------------------------------------------------------------------------
# Error cases in the validator itself
# ---------------------------------------------------------------------------

class TestValidatorErrors:
    def test_unknown_schema_name_raises_file_not_found(self):
        with pytest.raises(FileNotFoundError, match="Schema file not found"):
            validate({}, "nonexistent_schema")
