# orange-ocean-agent

A **governance-first, deterministic execution framework** for assembling evidence packets.

All execution is local-only (no network calls). Every artifact is derived exclusively from
ledger events. Mutating tools require an explicit human-operator approval gate before they
can be dispatched.

---

## Absolute Invariants

These are enforced in code, not documentation:

| # | Invariant | Enforcing module / function |
|---|-----------|----------------------------|
| 1 | No execute-tier tool invocation without an approved gate bound to `run_id` | `tool_runtime/py/tool_runtime.py` → `ToolRuntime.invoke_envelope` checks `ApprovalStore.is_approved` |
| 2 | LLM output cannot mutate persistent state | `tool_runtime/py/llm_interface.py` → `LLMInterface.generate` raises `LLMNotImplementedError` unconditionally (v1 stub) |
| 3 | All artifacts derive solely from ledger events | `tool_runtime/py/packet_assembler.py` → `PacketAssembler.assemble` iterates only ledger-recorded envelope ops |
| 4 | File writes are namespace-restricted to `runs/<run_id>/` | `tool_runtime/py/path_guard.py` → `assert_within_runs` + `tool_runtime/py/file_writer.py` → `FileWriter._safe_path` |
| 5 | State transitions follow a closed deterministic state machine: `created → running → blocked → completed` | `tool_runtime/py/state_machine.py` → `StateMachine.transition` rejects any unlisted target |
| 6 | `ToolRuntime` enforces tier independent of upstream suggestions | `tool_runtime/py/tool_runtime.py` → `ToolRuntime._effective_tier` overrides caller-declared tier for execute-only tools |

---

## State Machine

```
created ──► running ──► blocked ──► running ──► completed
                  └─────────────────────────────────────►(terminal)
```

`completed` is terminal — no further transitions are permitted.

---

## Repository Layout

```
orange-ocean-agent/
├── assets/                         # Provided input assets (PDF, images)
├── cli/
│   └── run_workflow.py             # CLI entry points (Milestone 10)
├── docs/plans/                     # Implementation plans
├── fixtures/
│   └── dummy_packet.run.json       # Integration test fixture
├── runs/                           # Runtime output (gitignored per-run)
│   └── <run_id>/
│       ├── ledger.jsonl            # Append-only event log
│       ├── pending_envelopes.json  # Envelope IDs awaiting operator approval
│       ├── cover_page.pdf
│       ├── timeline.pdf
│       ├── evidence_index.pdf
│       ├── exhibit_a.pdf
│       ├── exhibit_b.pdf
│       └── packet_final.pdf
├── schemas/
│   ├── tool_call_envelope.schema.json
│   ├── approval.schema.json
│   ├── renderer_payload.schema.json
│   └── run.schema.json
├── tests/
│   ├── conftest.py
│   └── test_schema_validator.py    # (more tests added per milestone)
├── tool_runtime/
│   └── py/
│       ├── schema_validator.py
│       ├── state_machine.py        # (Milestone 3+)
│       ├── ledger.py
│       ├── path_guard.py
│       ├── run_context.py
│       ├── approval_store.py
│       ├── tool_runtime.py
│       ├── file_writer.py
│       ├── llm_interface.py
│       ├── renderer.py
│       ├── exhibit_processor.py
│       └── packet_assembler.py
├── pyproject.toml
└── requirements.txt
```

---

## Quickstart

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

Or in editable/dev mode:

```bash
pip install -e ".[dev]"
```

### 2. Run the test suite

```bash
pytest
```

Or with coverage:

```bash
pytest --cov=tool_runtime --cov-report=term-missing
```

### 3. Start a run from a fixture

```bash
python cli/run_workflow.py --fixture fixtures/dummy_packet.run.json
```

Output includes the `run_id`. The run will transition to `blocked` state, waiting for
operator approval.

### 4. Approve and complete a run

```bash
python cli/run_workflow.py --run-id <run_id> --approve
```

The assembled `packet_final.pdf` will be written to `runs/<run_id>/packet_final.pdf`.

---

## JSON Schemas

All data structures crossing module boundaries are validated against schemas in `schemas/`:

| Schema | Validates |
|--------|-----------|
| `tool_call_envelope` | Every tool invocation request |
| `approval` | Operator approval records |
| `renderer_payload` | PDF renderer inputs |
| `run` | Fixture / CLI input format |

---

## Running Tests (make-equivalent)

There is no `Makefile` dependency. Use these commands:

```bash
# Run all tests
pytest

# Run with short traceback (CI-friendly)
pytest --tb=short -q

# Run a specific test file
pytest tests/test_schema_validator.py -v

# Run with coverage report
pytest --cov=tool_runtime --cov=cli --cov-report=term-missing
```

---

## Milestone Progress

| Milestone | Description | Status |
|-----------|-------------|--------|
| M0 | Design & Schema | ✅ Complete |
| M1 | Repo scaffold, schemas, test harness | ✅ Complete |
| M2 | Schemas & validator (merged into M1) | ✅ Complete |
| M3 | State machine & ledger | ⬜ Pending |
| M4 | RunContext | ⬜ Pending |
| M5 | ToolRuntime & approval gate | ⬜ Pending |
| M6 | PathGuard & FileWriter | ⬜ Pending |
| M7 | LLM interface stub | ⬜ Pending |
| M8 | PDF renderer & exhibit processor | ⬜ Pending |
| M9 | Packet assembler | ⬜ Pending |
| M10 | CLI & integration tests | ⬜ Pending |

---

## Design Decisions

**Why an append-only ledger?**
Ledger events are the single source of truth. Replaying them from scratch at any point
produces identical state — there is no in-memory-only state that can diverge.

**Why a two-tier tool model (observe / execute)?**
Observe-tier tools (read-only operations) can be dispatched freely during a run. Execute-tier
tools (anything that writes state or files) require a named, ledger-recorded approval gate.
This prevents any automated path — including a future LLM integration — from silently
mutating persistent state.

**Why no LLM in v1?**
The framework must be provably deterministic before adding probabilistic components. The
`LLMInterface` stub raises unconditionally so that future implementors are forced to route
LLM output through the approval pipeline rather than directly to state.
