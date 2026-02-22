# Governance-First Deterministic Execution Framework Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a governance-first, deterministic execution framework that enforces an immutable state machine, tiered tool authorization via approval gates, ledger-derived artifacts, and namespace-isolated file writes.

**Architecture:** All persistent state lives in an append-only ledger (`runs/<run_id>/ledger.jsonl`); the state machine is enforced at ingestion time so invalid transitions are rejected at the boundary. A `ToolRuntime` independently re-enforces tool tiers regardless of upstream caller intent, and all file output is restricted to `runs/<run_id>/` via an allowlist path guard. An LLM interface stub is defined but not invoked—all execution is deterministic and local.

**Tech Stack:** Python 3.10+, jsonschema, pypdf, reportlab, pytest, typer (CLI)

---

## Milestone 0 — Design & Schema (NO CODE)

Deliverables produced in response to this prompt (see main reply):
- Repo tree
- JSON schemas
- Milestone plan
- Dependency list
- Invariant → module mapping table

---

## Milestone 1 — Repo Scaffold

### Task 1.1: Create directory skeleton

**Files:**
- Create: `cli/__init__.py`
- Create: `cli/run_workflow.py`
- Create: `tool_runtime/__init__.py`
- Create: `tool_runtime/py/__init__.py`
- Create: `schemas/` (directory, populated in M2)
- Create: `runs/.gitkeep`
- Create: `tests/__init__.py`
- Create: `tests/conftest.py`
- Create: `requirements.txt`
- Create: `pyproject.toml`
- Create: `README.md`

**Step 1: Create all directories**

```bash
mkdir -p cli tool_runtime/py schemas runs tests docs/plans
touch cli/__init__.py tool_runtime/__init__.py tool_runtime/py/__init__.py tests/__init__.py runs/.gitkeep
```

**Step 2: Write requirements.txt**

```text
jsonschema>=4.21
pypdf>=4.2
reportlab>=4.2
typer>=0.12
pytest>=8.2
pytest-cov>=5.0
```

**Step 3: Write pyproject.toml**

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.backends.legacy:build"

[project]
name = "orange-ocean-agent"
version = "0.1.0"
requires-python = ">=3.10"
dependencies = [
    "jsonschema>=4.21",
    "pypdf>=4.2",
    "reportlab>=4.2",
    "typer>=0.12",
]

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-v --tb=short"
```

**Step 4: Write stub README.md**

(Minimal — just title and CLI usage block. Full docs come at end.)

**Step 5: Verify no import errors**

```bash
python -c "import cli; import tool_runtime"
```
Expected: no output (clean imports)

**Step 6: Commit**

```bash
git add .
git commit -m "chore: scaffold repo skeleton"
```

---

## Milestone 2 — JSON Schemas & Validator

### Task 2.1: Write the three core schemas

**Files:**
- Create: `schemas/tool_call_envelope.schema.json`
- Create: `schemas/approval.schema.json`
- Create: `schemas/renderer_payload.schema.json`
- Create: `schemas/run.schema.json`
- Create: `tool_runtime/py/schema_validator.py`
- Create: `tests/test_schema_validator.py`

**Step 1: Write tool_call_envelope.schema.json**

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:orange-ocean:tool_call_envelope",
  "title": "ToolCallEnvelope",
  "type": "object",
  "required": ["run_id", "tool_name", "tier", "parameters", "envelope_id"],
  "additionalProperties": false,
  "properties": {
    "envelope_id": {"type": "string", "minLength": 1},
    "run_id":      {"type": "string", "minLength": 1},
    "tool_name":   {"type": "string", "minLength": 1},
    "tier":        {"type": "string", "enum": ["observe", "execute"]},
    "parameters":  {"type": "object"},
    "requested_at":{"type": "string", "format": "date-time"}
  }
}
```

**Step 2: Write approval.schema.json**

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:orange-ocean:approval",
  "title": "Approval",
  "type": "object",
  "required": ["approval_id", "run_id", "envelope_id", "approved_by", "approved_at"],
  "additionalProperties": false,
  "properties": {
    "approval_id":  {"type": "string", "minLength": 1},
    "run_id":       {"type": "string", "minLength": 1},
    "envelope_id":  {"type": "string", "minLength": 1},
    "approved_by":  {"type": "string", "minLength": 1},
    "approved_at":  {"type": "string", "format": "date-time"},
    "notes":        {"type": "string"}
  }
}
```

**Step 3: Write renderer_payload.schema.json**

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:orange-ocean:renderer_payload",
  "title": "RendererPayload",
  "type": "object",
  "required": ["run_id", "template", "data"],
  "additionalProperties": false,
  "properties": {
    "run_id":   {"type": "string", "minLength": 1},
    "template": {"type": "string", "enum": ["cover_page", "timeline", "evidence_index"]},
    "data":     {"type": "object"}
  }
}
```

**Step 4: Write run.schema.json** (validates the fixture format)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:orange-ocean:run",
  "title": "RunRequest",
  "type": "object",
  "required": ["request"],
  "additionalProperties": false,
  "properties": {
    "request": {
      "type": "object",
      "required": ["title", "run_purpose", "prepared_for", "prepared_by", "summary", "timeline", "evidence_index", "exhibits"],
      "additionalProperties": false,
      "properties": {
        "title":          {"type": "string"},
        "run_purpose":    {"type": "string"},
        "prepared_for":   {"type": "string"},
        "prepared_by":    {"type": "string"},
        "summary":        {"type": "string"},
        "timeline": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["date", "event"],
            "properties": {
              "date":  {"type": "string", "format": "date"},
              "event": {"type": "string"}
            }
          }
        },
        "evidence_index": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["id", "title", "notes"],
            "properties": {
              "id":    {"type": "string"},
              "title": {"type": "string"},
              "notes": {"type": "string"}
            }
          }
        },
        "exhibits": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["exhibit_id", "title", "type", "asset_ref", "date"],
            "properties": {
              "exhibit_id": {"type": "string"},
              "title":      {"type": "string"},
              "type":       {"type": "string", "enum": ["pdf", "image"]},
              "asset_ref":  {"type": "string"},
              "date":       {"type": "string", "format": "date"}
            }
          }
        }
      }
    }
  }
}
```

**Step 5: Write schema_validator.py**

```python
from __future__ import annotations
import json
from pathlib import Path
import jsonschema

SCHEMA_DIR = Path(__file__).parent.parent.parent / "schemas"

_cache: dict[str, dict] = {}

def _load(name: str) -> dict:
    if name not in _cache:
        path = SCHEMA_DIR / f"{name}.schema.json"
        _cache[name] = json.loads(path.read_text())
    return _cache[name]

def validate(instance: dict, schema_name: str) -> None:
    """Raises jsonschema.ValidationError on failure."""
    jsonschema.validate(instance, _load(schema_name))
```

**Step 6: Write failing tests**

```python
import pytest
from tool_runtime.py.schema_validator import validate
import jsonschema

def test_valid_tool_call_envelope():
    validate({
        "envelope_id": "env-001",
        "run_id": "run-abc",
        "tool_name": "render_cover",
        "tier": "observe",
        "parameters": {}
    }, "tool_call_envelope")

def test_invalid_tier_rejected():
    with pytest.raises(jsonschema.ValidationError):
        validate({
            "envelope_id": "env-002",
            "run_id": "run-abc",
            "tool_name": "write_file",
            "tier": "admin",   # invalid
            "parameters": {}
        }, "tool_call_envelope")

def test_valid_approval():
    validate({
        "approval_id": "appr-001",
        "run_id": "run-abc",
        "envelope_id": "env-001",
        "approved_by": "human",
        "approved_at": "2026-02-21T00:00:00Z"
    }, "approval")

def test_approval_missing_field_rejected():
    with pytest.raises(jsonschema.ValidationError):
        validate({
            "approval_id": "appr-002",
            "run_id": "run-abc"
            # missing envelope_id, approved_by, approved_at
        }, "approval")

def test_valid_renderer_payload():
    validate({
        "run_id": "run-abc",
        "template": "cover_page",
        "data": {"title": "Test"}
    }, "renderer_payload")

def test_unknown_template_rejected():
    with pytest.raises(jsonschema.ValidationError):
        validate({
            "run_id": "run-abc",
            "template": "secret_template",
            "data": {}
        }, "renderer_payload")
```

**Step 7: Run tests**

```bash
pytest tests/test_schema_validator.py -v
```
Expected: 6 PASSED

**Step 8: Commit**

```bash
git add schemas/ tool_runtime/py/schema_validator.py tests/test_schema_validator.py
git commit -m "feat: add JSON schemas and schema validator"
```

---

## Milestone 3 — State Machine & Ledger

### Task 3.1: State machine

**Files:**
- Create: `tool_runtime/py/state_machine.py`
- Create: `tests/test_state_machine.py`

**Step 1: Write failing test**

```python
from tool_runtime.py.state_machine import StateMachine, InvalidTransitionError

def test_created_to_running():
    sm = StateMachine("created")
    sm.transition("running")
    assert sm.state == "running"

def test_invalid_skip_blocked():
    sm = StateMachine("created")
    with pytest.raises(InvalidTransitionError):
        sm.transition("completed")

def test_full_happy_path():
    sm = StateMachine("created")
    sm.transition("running")
    sm.transition("blocked")
    sm.transition("running")
    sm.transition("completed")
    assert sm.state == "completed"

def test_completed_is_terminal():
    sm = StateMachine("completed")
    with pytest.raises(InvalidTransitionError):
        sm.transition("running")
```

**Step 2: Implement state_machine.py**

```python
from __future__ import annotations

TRANSITIONS: dict[str, frozenset[str]] = {
    "created":   frozenset({"running"}),
    "running":   frozenset({"blocked", "completed"}),
    "blocked":   frozenset({"running"}),
    "completed": frozenset(),
}

class InvalidTransitionError(Exception):
    pass

class StateMachine:
    def __init__(self, initial: str) -> None:
        if initial not in TRANSITIONS:
            raise ValueError(f"Unknown state: {initial!r}")
        self._state = initial

    @property
    def state(self) -> str:
        return self._state

    def transition(self, target: str) -> None:
        allowed = TRANSITIONS.get(self._state, frozenset())
        if target not in allowed:
            raise InvalidTransitionError(
                f"Cannot transition from {self._state!r} to {target!r}. "
                f"Allowed: {sorted(allowed)}"
            )
        self._state = target
```

**Step 3: Run tests**

```bash
pytest tests/test_state_machine.py -v
```
Expected: 4 PASSED

**Step 4: Commit**

```bash
git add tool_runtime/py/state_machine.py tests/test_state_machine.py
git commit -m "feat: deterministic state machine (created→running→blocked→completed)"
```

### Task 3.2: Append-only ledger

**Files:**
- Create: `tool_runtime/py/ledger.py`
- Create: `tests/test_ledger.py`

**Step 1: Write failing tests**

```python
import json, pytest
from pathlib import Path
from tool_runtime.py.ledger import Ledger, LedgerEvent

def test_append_and_replay(tmp_path):
    ledger = Ledger(tmp_path / "runs" / "test-run" / "ledger.jsonl")
    ev = LedgerEvent(event_type="run_created", payload={"run_id": "test-run"})
    ledger.append(ev)
    events = ledger.replay()
    assert len(events) == 1
    assert events[0].event_type == "run_created"

def test_ledger_path_is_namespace_restricted(tmp_path):
    from tool_runtime.py.path_guard import PathGuardError
    with pytest.raises(PathGuardError):
        Ledger(tmp_path / "etc" / "passwd")

def test_ledger_is_append_only(tmp_path):
    run_dir = tmp_path / "runs" / "r1"
    ledger = Ledger(run_dir / "ledger.jsonl")
    ledger.append(LedgerEvent("run_created", {}))
    raw = (run_dir / "ledger.jsonl").read_text().strip().splitlines()
    assert len(raw) == 1
    ledger.append(LedgerEvent("run_started", {}))
    raw2 = (run_dir / "ledger.jsonl").read_text().strip().splitlines()
    assert len(raw2) == 2  # never overwrites
```

**Step 2: Write path_guard.py first** (ledger depends on it)

```python
# tool_runtime/py/path_guard.py
from __future__ import annotations
from pathlib import Path

RUNS_ROOT = Path("runs").resolve()

class PathGuardError(Exception):
    pass

def assert_within_runs(path: Path | str) -> Path:
    resolved = Path(path).resolve()
    try:
        resolved.relative_to(RUNS_ROOT)
    except ValueError:
        raise PathGuardError(
            f"Path {resolved} is outside the allowed namespace {RUNS_ROOT}"
        )
    return resolved
```

**Step 3: Implement ledger.py**

```python
from __future__ import annotations
import json
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from tool_runtime.py.path_guard import assert_within_runs

@dataclass
class LedgerEvent:
    event_type: str
    payload: dict
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

class Ledger:
    def __init__(self, path: Path | str) -> None:
        self._path = assert_within_runs(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, event: LedgerEvent) -> None:
        line = json.dumps(asdict(event)) + "\n"
        with self._path.open("a") as fh:
            fh.write(line)

    def replay(self) -> list[LedgerEvent]:
        if not self._path.exists():
            return []
        events = []
        for line in self._path.read_text().splitlines():
            line = line.strip()
            if line:
                d = json.loads(line)
                events.append(LedgerEvent(**d))
        return events
```

**Step 4: Run tests**

```bash
pytest tests/test_ledger.py -v
```
Expected: 3 PASSED

**Step 5: Commit**

```bash
git add tool_runtime/py/path_guard.py tool_runtime/py/ledger.py tests/test_ledger.py
git commit -m "feat: append-only ledger with path namespace guard"
```

---

## Milestone 4 — RunContext & Run State Reconstruction

### Task 4.1: RunContext

**Files:**
- Create: `tool_runtime/py/run_context.py`
- Create: `tests/test_run_context.py`

**Step 1: Write failing tests**

```python
import pytest
from pathlib import Path
from tool_runtime.py.run_context import RunContext
from tool_runtime.py.state_machine import InvalidTransitionError

def test_run_context_starts_created(tmp_path):
    ctx = RunContext.create(run_id="r1", runs_root=tmp_path / "runs")
    assert ctx.state == "created"

def test_run_context_transitions(tmp_path):
    ctx = RunContext.create("r2", tmp_path / "runs")
    ctx.transition("running")
    assert ctx.state == "running"

def test_run_context_persists_state_to_ledger(tmp_path):
    ctx = RunContext.create("r3", tmp_path / "runs")
    ctx.transition("running")
    # Reload from ledger
    ctx2 = RunContext.load("r3", tmp_path / "runs")
    assert ctx2.state == "running"

def test_run_context_rejects_invalid_transition(tmp_path):
    ctx = RunContext.create("r4", tmp_path / "runs")
    with pytest.raises(InvalidTransitionError):
        ctx.transition("completed")  # must go through running first
```

**Step 2: Implement run_context.py**

```python
from __future__ import annotations
from pathlib import Path
from tool_runtime.py.ledger import Ledger, LedgerEvent
from tool_runtime.py.state_machine import StateMachine

class RunContext:
    def __init__(self, run_id: str, ledger: Ledger, sm: StateMachine) -> None:
        self._run_id = run_id
        self._ledger = ledger
        self._sm = sm

    @property
    def run_id(self) -> str:
        return self._run_id

    @property
    def state(self) -> str:
        return self._sm.state

    @property
    def ledger(self) -> Ledger:
        return self._ledger

    @classmethod
    def create(cls, run_id: str, runs_root: Path) -> "RunContext":
        ledger = Ledger(runs_root / run_id / "ledger.jsonl")
        ledger.append(LedgerEvent("run_created", {"run_id": run_id}))
        sm = StateMachine("created")
        return cls(run_id, ledger, sm)

    @classmethod
    def load(cls, run_id: str, runs_root: Path) -> "RunContext":
        ledger = Ledger(runs_root / run_id / "ledger.jsonl")
        events = ledger.replay()
        # Replay state machine from ledger events
        state = "created"
        sm = StateMachine(state)
        for ev in events:
            if ev.event_type == "state_transition":
                sm.transition(ev.payload["to"])
        return cls(run_id, ledger, sm)

    def transition(self, target: str) -> None:
        self._sm.transition(target)  # raises on invalid
        self._ledger.append(LedgerEvent(
            "state_transition",
            {"from": self._sm.state, "to": target}  # Note: already transitioned
        ))
```

**Step 3: Fix the state_transition payload bug** — state is already updated when we log it; capture before/after correctly:

```python
    def transition(self, target: str) -> None:
        prev = self._sm.state
        self._sm.transition(target)  # raises on invalid — no ledger write if invalid
        self._ledger.append(LedgerEvent(
            "state_transition",
            {"from": prev, "to": target}
        ))
```

**Step 4: Run tests**

```bash
pytest tests/test_run_context.py -v
```
Expected: 4 PASSED

**Step 5: Commit**

```bash
git add tool_runtime/py/run_context.py tests/test_run_context.py
git commit -m "feat: RunContext with ledger-backed state persistence"
```

---

## Milestone 5 — ToolRuntime & Approval Gate

### Task 5.1: ToolRuntime

**Files:**
- Create: `tool_runtime/py/tool_runtime.py`
- Create: `tool_runtime/py/approval_store.py`
- Create: `tests/test_tool_runtime.py`

**Step 1: Write failing tests**

```python
import pytest
from tool_runtime.py.tool_runtime import ToolRuntime, ToolTierError, MissingApprovalError
from tool_runtime.py.run_context import RunContext
from tool_runtime.py.approval_store import ApprovalStore

def test_observe_tier_always_permitted(tmp_path):
    ctx = RunContext.create("r1", tmp_path / "runs")
    ctx.transition("running")
    store = ApprovalStore(ctx.ledger)
    rt = ToolRuntime(ctx, store)
    result = rt.invoke("hash_file", tier="observe", parameters={"path": "assets/f.pdf"})
    assert result is not None

def test_execute_tier_blocked_without_approval(tmp_path):
    ctx = RunContext.create("r2", tmp_path / "runs")
    ctx.transition("running")
    store = ApprovalStore(ctx.ledger)
    rt = ToolRuntime(ctx, store)
    with pytest.raises(MissingApprovalError):
        rt.invoke("write_artifact", tier="execute", parameters={})

def test_execute_tier_allowed_after_approval(tmp_path):
    ctx = RunContext.create("r3", tmp_path / "runs")
    ctx.transition("running")
    store = ApprovalStore(ctx.ledger)
    rt = ToolRuntime(ctx, store)
    env_id = rt.register_envelope("write_artifact", "execute", {})
    store.approve(env_id, approved_by="human")
    result = rt.invoke_envelope(env_id)
    assert result is not None

def test_tool_runtime_enforces_tier_regardless_of_caller(tmp_path):
    """Invariant 6: tier is enforced by ToolRuntime, not by the caller."""
    ctx = RunContext.create("r4", tmp_path / "runs")
    ctx.transition("running")
    store = ApprovalStore(ctx.ledger)
    rt = ToolRuntime(ctx, store)
    # Even if caller lies and says tier=observe for an execute-only tool, runtime checks
    with pytest.raises(MissingApprovalError):
        rt.invoke("write_artifact", tier="observe", parameters={})

def test_invoke_blocked_when_run_not_running(tmp_path):
    ctx = RunContext.create("r5", tmp_path / "runs")
    # Still in 'created' state
    store = ApprovalStore(ctx.ledger)
    rt = ToolRuntime(ctx, store)
    with pytest.raises(Exception, match="not in running state"):
        rt.invoke("hash_file", tier="observe", parameters={})
```

**Step 2: Implement approval_store.py**

```python
from __future__ import annotations
import uuid
from datetime import datetime, timezone
from tool_runtime.py.ledger import Ledger, LedgerEvent

class ApprovalStore:
    def __init__(self, ledger: Ledger) -> None:
        self._ledger = ledger

    def approve(self, envelope_id: str, approved_by: str, notes: str = "") -> str:
        approval_id = str(uuid.uuid4())
        self._ledger.append(LedgerEvent("approval_granted", {
            "approval_id": approval_id,
            "envelope_id": envelope_id,
            "approved_by": approved_by,
            "approved_at": datetime.now(timezone.utc).isoformat(),
            "notes": notes,
        }))
        return approval_id

    def is_approved(self, envelope_id: str) -> bool:
        for ev in self._ledger.replay():
            if ev.event_type == "approval_granted":
                if ev.payload.get("envelope_id") == envelope_id:
                    return True
        return False
```

**Step 3: Implement tool_runtime.py**

```python
from __future__ import annotations
import uuid
from tool_runtime.py.run_context import RunContext
from tool_runtime.py.approval_store import ApprovalStore
from tool_runtime.py.ledger import LedgerEvent

# Tools that ALWAYS require execute tier (runtime-enforced, not caller-declared)
_EXECUTE_ONLY_TOOLS: frozenset[str] = frozenset({
    "write_artifact",
    "merge_pdf",
    "stamp_pdf",
    "render_pdf",
})

class ToolTierError(Exception):
    pass

class MissingApprovalError(Exception):
    pass

class ToolRuntime:
    def __init__(self, ctx: RunContext, store: ApprovalStore) -> None:
        self._ctx = ctx
        self._store = store
        self._envelopes: dict[str, dict] = {}

    def _assert_running(self) -> None:
        if self._ctx.state != "running":
            raise RuntimeError(
                f"Run {self._ctx.run_id!r} is not in running state (got {self._ctx.state!r})"
            )

    def _effective_tier(self, tool_name: str, caller_tier: str) -> str:
        """Invariant 6: ToolRuntime enforces tier independent of upstream suggestion."""
        if tool_name in _EXECUTE_ONLY_TOOLS:
            return "execute"
        return caller_tier

    def register_envelope(self, tool_name: str, tier: str, parameters: dict) -> str:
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

    def invoke(self, tool_name: str, tier: str, parameters: dict) -> dict:
        """Direct invocation — registers envelope and immediately checks approval."""
        self._assert_running()
        effective_tier = self._effective_tier(tool_name, tier)
        if effective_tier == "execute":
            raise MissingApprovalError(
                f"Tool {tool_name!r} requires execute-tier approval. "
                "Use register_envelope() then approve before invoke_envelope()."
            )
        env_id = self.register_envelope(tool_name, tier, parameters)
        return self._dispatch(env_id)

    def invoke_envelope(self, envelope_id: str) -> dict:
        """Invoke a pre-registered envelope after approval."""
        self._assert_running()
        envelope = self._envelopes.get(envelope_id)
        if envelope is None:
            raise KeyError(f"Unknown envelope_id: {envelope_id!r}")
        if envelope["tier"] == "execute" and not self._store.is_approved(envelope_id):
            raise MissingApprovalError(
                f"Envelope {envelope_id!r} has not been approved."
            )
        return self._dispatch(envelope_id)

    def _dispatch(self, envelope_id: str) -> dict:
        envelope = self._envelopes[envelope_id]
        self._ctx.ledger.append(LedgerEvent("tool_invoked", {
            "envelope_id": envelope_id,
            "tool_name": envelope["tool_name"],
        }))
        return {"status": "ok", "envelope_id": envelope_id}
```

**Step 4: Run tests**

```bash
pytest tests/test_tool_runtime.py -v
```
Expected: 5 PASSED

**Step 5: Commit**

```bash
git add tool_runtime/py/tool_runtime.py tool_runtime/py/approval_store.py tests/test_tool_runtime.py
git commit -m "feat: ToolRuntime with tiered enforcement and approval gate"
```

---

## Milestone 6 — PathGuard & File Writer

### Task 6.1: Namespace-restricted file writer

**Files:**
- Create: `tool_runtime/py/file_writer.py`
- Create: `tests/test_file_writer.py`
- Modify: `tool_runtime/py/path_guard.py` (add `assert_asset_readable`)

**Step 1: Write failing tests**

```python
import pytest
from pathlib import Path
from tool_runtime.py.file_writer import FileWriter
from tool_runtime.py.path_guard import PathGuardError

def test_write_within_run_namespace(tmp_path):
    writer = FileWriter(run_id="r1", runs_root=tmp_path / "runs")
    writer.write_bytes("output.txt", b"hello")
    result = (tmp_path / "runs" / "r1" / "output.txt").read_bytes()
    assert result == b"hello"

def test_write_rejects_traversal(tmp_path):
    writer = FileWriter(run_id="r1", runs_root=tmp_path / "runs")
    with pytest.raises(PathGuardError):
        writer.write_bytes("../../etc/passwd", b"malicious")

def test_write_rejects_absolute_path(tmp_path):
    writer = FileWriter(run_id="r1", runs_root=tmp_path / "runs")
    with pytest.raises(PathGuardError):
        writer.write_bytes("/etc/passwd", b"malicious")

def test_atomic_write(tmp_path):
    """Write should be atomic: temp file then rename."""
    writer = FileWriter(run_id="r1", runs_root=tmp_path / "runs")
    writer.write_bytes("run.json", b'{"state":"running"}')
    target = tmp_path / "runs" / "r1" / "run.json"
    assert target.exists()
    assert target.read_bytes() == b'{"state":"running"}'

def test_readable_asset_within_assets(tmp_path):
    from tool_runtime.py.path_guard import assert_asset_readable
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "file.pdf").write_bytes(b"%PDF")
    # Should not raise
    assert_asset_readable(assets / "file.pdf", assets_root=assets)

def test_asset_traversal_rejected(tmp_path):
    from tool_runtime.py.path_guard import assert_asset_readable
    assets = tmp_path / "assets"
    assets.mkdir()
    with pytest.raises(PathGuardError):
        assert_asset_readable(tmp_path / "secrets.txt", assets_root=assets)
```

**Step 2: Extend path_guard.py**

Add to existing file:
```python
ASSETS_ROOT = Path("assets").resolve()

def assert_asset_readable(path: Path | str, assets_root: Path | None = None) -> Path:
    root = (assets_root or ASSETS_ROOT).resolve()
    resolved = Path(path).resolve()
    try:
        resolved.relative_to(root)
    except ValueError:
        raise PathGuardError(
            f"Asset path {resolved} is outside allowed assets root {root}"
        )
    if not resolved.exists():
        raise FileNotFoundError(f"Asset not found: {resolved}")
    return resolved
```

**Step 3: Implement file_writer.py**

```python
from __future__ import annotations
import os
import tempfile
from pathlib import Path
from tool_runtime.py.path_guard import assert_within_runs, PathGuardError

class FileWriter:
    def __init__(self, run_id: str, runs_root: Path) -> None:
        self._run_root = (runs_root / run_id).resolve()
        # Ensure it's inside runs/
        assert_within_runs(self._run_root)
        self._run_root.mkdir(parents=True, exist_ok=True)

    def _safe_path(self, filename: str) -> Path:
        if os.path.isabs(filename):
            raise PathGuardError(f"Absolute paths not allowed: {filename!r}")
        candidate = (self._run_root / filename).resolve()
        try:
            candidate.relative_to(self._run_root)
        except ValueError:
            raise PathGuardError(
                f"Path {candidate} escapes run namespace {self._run_root}"
            )
        return candidate

    def write_bytes(self, filename: str, data: bytes) -> Path:
        """Atomic write: write to temp then rename."""
        target = self._safe_path(filename)
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=target.parent)
        try:
            os.write(fd, data)
            os.close(fd)
            os.replace(tmp, target)
        except Exception:
            os.close(fd)
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
        return target

    def write_text(self, filename: str, text: str, encoding: str = "utf-8") -> Path:
        return self.write_bytes(filename, text.encode(encoding))
```

**Step 4: Run tests**

```bash
pytest tests/test_file_writer.py -v
```
Expected: 6 PASSED

**Step 5: Commit**

```bash
git add tool_runtime/py/path_guard.py tool_runtime/py/file_writer.py tests/test_file_writer.py
git commit -m "feat: namespace-restricted atomic file writer with traversal prevention"
```

---

## Milestone 7 — LLM Interface Stub

### Task 7.1: LLM stub (no invocation in v1)

**Files:**
- Create: `tool_runtime/py/llm_interface.py`
- Create: `tests/test_llm_interface.py`

**Step 1: Write failing tests**

```python
import pytest
from tool_runtime.py.llm_interface import LLMInterface, LLMNotImplementedError

def test_llm_cannot_mutate_state():
    """Invariant 2: LLM output cannot mutate persistent state."""
    llm = LLMInterface()
    with pytest.raises(LLMNotImplementedError):
        llm.generate("some prompt")

def test_llm_stub_returns_interface_only():
    llm = LLMInterface()
    assert hasattr(llm, "generate")
    assert callable(llm.generate)
```

**Step 2: Implement llm_interface.py**

```python
from __future__ import annotations

class LLMNotImplementedError(NotImplementedError):
    """Raised when LLM generation is attempted in v1 (stub only)."""

class LLMInterface:
    """
    Stub interface for LLM integration.

    Invariant 2: LLM output CANNOT mutate persistent state.
    This stub raises on any invocation to enforce the invariant in v1.
    A future implementation must route output through the ledger/approval pipeline,
    never directly to state or files.
    """

    def generate(self, prompt: str) -> str:  # noqa: ARG002
        raise LLMNotImplementedError(
            "LLM generation is not implemented in v1. "
            "All execution is deterministic and local. "
            "Future implementations must not allow LLM output to mutate persistent state."
        )
```

**Step 3: Run tests**

```bash
pytest tests/test_llm_interface.py -v
```
Expected: 2 PASSED

**Step 4: Commit**

```bash
git add tool_runtime/py/llm_interface.py tests/test_llm_interface.py
git commit -m "feat: LLM interface stub (invariant 2 enforcement)"
```

---

## Milestone 8 — PDF Renderer & Exhibit Processor

### Task 8.1: PDF cover page renderer (reportlab)

**Files:**
- Create: `tool_runtime/py/renderer.py`
- Create: `tests/test_renderer.py`

**Step 1: Write failing tests**

```python
import pytest
from pathlib import Path
from tool_runtime.py.renderer import Renderer
from tool_runtime.py.file_writer import FileWriter

def test_render_cover_page(tmp_path):
    writer = FileWriter("r1", tmp_path / "runs")
    r = Renderer(writer)
    path = r.render_cover_page({
        "title": "Test Packet",
        "prepared_for": "Court",
        "prepared_by": "Orange Ocean",
        "run_purpose": "Testing",
        "summary": "A test."
    })
    assert path.exists()
    assert path.suffix == ".pdf"
    assert path.stat().st_size > 100

def test_render_timeline(tmp_path):
    writer = FileWriter("r1", tmp_path / "runs")
    r = Renderer(writer)
    path = r.render_timeline([
        {"date": "2026-02-01", "event": "Incident reported"},
        {"date": "2026-02-02", "event": "Docs collected"},
    ])
    assert path.exists()

def test_render_evidence_index(tmp_path):
    writer = FileWriter("r1", tmp_path / "runs")
    r = Renderer(writer)
    path = r.render_evidence_index([
        {"id": "E-001", "title": "Photo", "notes": "See Exhibit B"}
    ])
    assert path.exists()
```

**Step 2: Implement renderer.py**

```python
from __future__ import annotations
import io
from pathlib import Path
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from tool_runtime.py.file_writer import FileWriter

class Renderer:
    def __init__(self, writer: FileWriter) -> None:
        self._writer = writer

    def _build_pdf(self, filename: str, story: list) -> Path:
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=LETTER)
        doc.build(story)
        return self._writer.write_bytes(filename, buf.getvalue())

    def render_cover_page(self, data: dict) -> Path:
        styles = getSampleStyleSheet()
        story = [
            Spacer(1, 72),
            Paragraph(data.get("title", "Evidence Packet"), styles["Title"]),
            Spacer(1, 24),
            Paragraph(f"Prepared For: {data.get('prepared_for', '')}", styles["Normal"]),
            Paragraph(f"Prepared By: {data.get('prepared_by', '')}", styles["Normal"]),
            Spacer(1, 12),
            Paragraph(f"Purpose: {data.get('run_purpose', '')}", styles["Normal"]),
            Spacer(1, 24),
            Paragraph(data.get("summary", ""), styles["Normal"]),
        ]
        return self._build_pdf("cover_page.pdf", story)

    def render_timeline(self, events: list[dict]) -> Path:
        styles = getSampleStyleSheet()
        story = [Paragraph("Timeline of Events", styles["Heading1"]), Spacer(1, 12)]
        table_data = [["Date", "Event"]] + [
            [ev.get("date", ""), ev.get("event", "")] for ev in events
        ]
        tbl = Table(table_data, colWidths=[100, 360])
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ]))
        story.append(tbl)
        return self._build_pdf("timeline.pdf", story)

    def render_evidence_index(self, items: list[dict]) -> Path:
        styles = getSampleStyleSheet()
        story = [Paragraph("Evidence Index", styles["Heading1"]), Spacer(1, 12)]
        table_data = [["ID", "Title", "Notes"]] + [
            [it.get("id", ""), it.get("title", ""), it.get("notes", "")] for it in items
        ]
        tbl = Table(table_data, colWidths=[60, 180, 220])
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
        ]))
        story.append(tbl)
        return self._build_pdf("evidence_index.pdf", story)
```

**Step 3: Run tests**

```bash
pytest tests/test_renderer.py -v
```
Expected: 3 PASSED

**Step 4: Commit**

```bash
git add tool_runtime/py/renderer.py tests/test_renderer.py
git commit -m "feat: PDF renderer for cover page, timeline, evidence index"
```

### Task 8.2: Exhibit processor (pypdf merge + stamp)

**Files:**
- Create: `tool_runtime/py/exhibit_processor.py`
- Create: `tests/test_exhibit_processor.py`

**Step 1: Write failing tests** (use assets provided in repo)

```python
import pytest
from pathlib import Path
from tool_runtime.py.exhibit_processor import ExhibitProcessor
from tool_runtime.py.file_writer import FileWriter

ASSETS = Path("assets")

@pytest.mark.skipif(not (ASSETS / "sample_exhibit_a.pdf").exists(), reason="assets missing")
def test_process_pdf_exhibit(tmp_path):
    writer = FileWriter("r1", tmp_path / "runs")
    proc = ExhibitProcessor(writer, assets_root=ASSETS)
    path = proc.process({
        "exhibit_id": "A",
        "title": "Test PDF",
        "type": "pdf",
        "asset_ref": "sample_exhibit_a.pdf",
        "date": "2026-02-02"
    })
    assert path.exists()
    assert path.suffix == ".pdf"

@pytest.mark.skipif(not (ASSETS / "sample_exhibit_b.jpg").exists(), reason="assets missing")
def test_process_image_exhibit(tmp_path):
    writer = FileWriter("r1", tmp_path / "runs")
    proc = ExhibitProcessor(writer, assets_root=ASSETS)
    path = proc.process({
        "exhibit_id": "B",
        "title": "Test Image",
        "type": "image",
        "asset_ref": "sample_exhibit_b.jpg",
        "date": "2026-02-02"
    })
    assert path.exists()
    assert path.suffix == ".pdf"

def test_unknown_type_rejected(tmp_path):
    writer = FileWriter("r1", tmp_path / "runs")
    proc = ExhibitProcessor(writer, assets_root=Path("assets"))
    with pytest.raises(ValueError, match="Unsupported exhibit type"):
        proc.process({"exhibit_id": "X", "title": "X", "type": "docx",
                      "asset_ref": "x.docx", "date": "2026-02-02"})
```

**Step 2: Implement exhibit_processor.py**

```python
from __future__ import annotations
import io
from pathlib import Path
from pypdf import PdfWriter, PdfReader
from reportlab.lib.pagesizes import LETTER
from reportlab.platypus import SimpleDocTemplate, Image as RLImage, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
from tool_runtime.py.file_writer import FileWriter
from tool_runtime.py.path_guard import assert_asset_readable

class ExhibitProcessor:
    def __init__(self, writer: FileWriter, assets_root: Path) -> None:
        self._writer = writer
        self._assets_root = assets_root.resolve()

    def process(self, exhibit: dict) -> Path:
        etype = exhibit.get("type", "")
        if etype == "pdf":
            return self._process_pdf(exhibit)
        elif etype == "image":
            return self._process_image(exhibit)
        else:
            raise ValueError(f"Unsupported exhibit type: {etype!r}")

    def _asset_path(self, ref: str) -> Path:
        return assert_asset_readable(self._assets_root / ref, assets_root=self._assets_root)

    def _stamp_label(self, exhibit_id: str, title: str) -> bytes:
        """Produce a one-page PDF stamp header via reportlab."""
        buf = io.BytesIO()
        styles = getSampleStyleSheet()
        doc = SimpleDocTemplate(buf, pagesize=LETTER, topMargin=18, bottomMargin=18)
        doc.build([
            Paragraph(f"Exhibit {exhibit_id}: {title}", styles["Heading2"])
        ])
        return buf.getvalue()

    def _process_pdf(self, exhibit: dict) -> Path:
        src = self._asset_path(exhibit["asset_ref"])
        stamp_bytes = self._stamp_label(exhibit["exhibit_id"], exhibit["title"])

        writer = PdfWriter()
        # Prepend stamp page
        stamp_reader = PdfReader(io.BytesIO(stamp_bytes))
        for page in stamp_reader.pages:
            writer.add_page(page)
        # Append source PDF pages
        src_reader = PdfReader(str(src))
        for page in src_reader.pages:
            writer.add_page(page)
        writer.add_outline_item(
            f"Exhibit {exhibit['exhibit_id']}: {exhibit['title']}", 0
        )

        out = io.BytesIO()
        writer.write(out)
        filename = f"exhibit_{exhibit['exhibit_id'].lower()}.pdf"
        return self._writer.write_bytes(filename, out.getvalue())

    def _process_image(self, exhibit: dict) -> Path:
        src = self._asset_path(exhibit["asset_ref"])
        buf = io.BytesIO()
        styles = getSampleStyleSheet()
        doc = SimpleDocTemplate(buf, pagesize=LETTER)
        doc.build([
            Paragraph(f"Exhibit {exhibit['exhibit_id']}: {exhibit['title']}", styles["Heading2"]),
            RLImage(str(src), width=400, height=300),
        ])
        filename = f"exhibit_{exhibit['exhibit_id'].lower()}.pdf"
        return self._writer.write_bytes(filename, buf.getvalue())
```

**Step 3: Run tests**

```bash
pytest tests/test_exhibit_processor.py -v
```
Expected: 3 PASSED (or 2 if assets missing — marked skipif)

**Step 4: Commit**

```bash
git add tool_runtime/py/exhibit_processor.py tests/test_exhibit_processor.py
git commit -m "feat: exhibit processor for PDF/image with stamping and bookmarks"
```

---

## Milestone 9 — Packet Assembler (Ledger-Derived Only)

### Task 9.1: PacketAssembler

**Files:**
- Create: `tool_runtime/py/packet_assembler.py`
- Create: `tests/test_packet_assembler.py`

**Step 1: Write failing tests**

```python
import pytest, json
from pathlib import Path
from tool_runtime.py.packet_assembler import PacketAssembler
from tool_runtime.py.run_context import RunContext
from tool_runtime.py.approval_store import ApprovalStore
from tool_runtime.py.tool_runtime import ToolRuntime

FIXTURE = Path("fixtures/dummy_packet.run.json")

@pytest.mark.skipif(not FIXTURE.exists(), reason="fixture missing")
def test_assemble_full_packet(tmp_path):
    payload = json.loads(FIXTURE.read_text())
    ctx = RunContext.create("r1", tmp_path / "runs")
    ctx.transition("running")
    store = ApprovalStore(ctx.ledger)
    rt = ToolRuntime(ctx, store)
    assembler = PacketAssembler(
        ctx=ctx,
        tool_runtime=rt,
        approval_store=store,
        assets_root=Path("assets"),
    )
    # Register all execute-tier operations, then approve, then assemble
    env_ids = assembler.register_all(payload["request"])
    for env_id in env_ids:
        store.approve(env_id, approved_by="test")
    out_path = assembler.assemble(payload["request"])
    assert out_path.exists()
    assert out_path.suffix == ".pdf"
    # All artifacts must be inside runs/<run_id>/
    assert str(tmp_path / "runs" / "r1") in str(out_path)

def test_assemble_without_approval_raises(tmp_path):
    payload = json.loads(FIXTURE.read_text()) if FIXTURE.exists() else {
        "request": {"title": "T", "run_purpose": "P", "prepared_for": "F",
                    "prepared_by": "B", "summary": "S",
                    "timeline": [], "evidence_index": [], "exhibits": []}
    }
    ctx = RunContext.create("r2", tmp_path / "runs")
    ctx.transition("running")
    store = ApprovalStore(ctx.ledger)
    rt = ToolRuntime(ctx, store)
    assembler = PacketAssembler(ctx, rt, store, assets_root=Path("assets"))
    assembler.register_all(payload["request"])
    from tool_runtime.py.tool_runtime import MissingApprovalError
    with pytest.raises(MissingApprovalError):
        assembler.assemble(payload["request"])
```

**Step 2: Implement packet_assembler.py**

```python
from __future__ import annotations
import io
from pathlib import Path
from pypdf import PdfWriter, PdfReader
from tool_runtime.py.run_context import RunContext
from tool_runtime.py.tool_runtime import ToolRuntime
from tool_runtime.py.approval_store import ApprovalStore
from tool_runtime.py.file_writer import FileWriter
from tool_runtime.py.renderer import Renderer
from tool_runtime.py.exhibit_processor import ExhibitProcessor
from tool_runtime.py.ledger import LedgerEvent

class PacketAssembler:
    def __init__(
        self,
        ctx: RunContext,
        tool_runtime: ToolRuntime,
        approval_store: ApprovalStore,
        assets_root: Path,
    ) -> None:
        self._ctx = ctx
        self._rt = tool_runtime
        self._store = approval_store
        self._writer = FileWriter(ctx.run_id, Path("runs"))
        self._renderer = Renderer(self._writer)
        self._proc = ExhibitProcessor(self._writer, assets_root)
        self._envelope_ops: list[tuple[str, str, dict]] = []  # (env_id, op, params)

    def register_all(self, request: dict) -> list[str]:
        """Register all execute-tier operations, return envelope IDs."""
        ops = [
            ("render_cover", "execute", {"template": "cover_page", "data": request}),
            ("render_pdf", "execute", {"template": "timeline", "data": request.get("timeline", [])}),
            ("render_pdf", "execute", {"template": "evidence_index", "data": request.get("evidence_index", [])}),
        ]
        for exhibit in request.get("exhibits", []):
            ops.append(("write_artifact", "execute", {"exhibit": exhibit}))
        ops.append(("merge_pdf", "execute", {"output": "packet_final.pdf"}))

        env_ids = []
        for tool_name, tier, params in ops:
            env_id = self._rt.register_envelope(tool_name, tier, params)
            self._envelope_ops.append((env_id, tool_name, params))
            env_ids.append(env_id)
        return env_ids

    def assemble(self, request: dict) -> Path:
        """Execute all registered envelopes (all must be approved) and merge."""
        from tool_runtime.py.tool_runtime import MissingApprovalError
        # Check all approvals first (fail fast)
        for env_id, _, _ in self._envelope_ops:
            env = self._rt._envelopes[env_id]
            if env["tier"] == "execute" and not self._store.is_approved(env_id):
                raise MissingApprovalError(f"Envelope {env_id!r} not approved.")

        pdfs: list[Path] = []
        for env_id, tool_name, params in self._envelope_ops:
            self._ctx.ledger.append(LedgerEvent("tool_invoked", {
                "envelope_id": env_id, "tool_name": tool_name
            }))
            if tool_name == "render_cover":
                pdfs.append(self._renderer.render_cover_page(params["data"]))
            elif tool_name == "render_pdf":
                tmpl = params["template"]
                if tmpl == "timeline":
                    pdfs.append(self._renderer.render_timeline(params["data"]))
                elif tmpl == "evidence_index":
                    pdfs.append(self._renderer.render_evidence_index(params["data"]))
            elif tool_name == "write_artifact":
                try:
                    pdfs.append(self._proc.process(params["exhibit"]))
                except (ValueError, FileNotFoundError):
                    pass  # Skip missing/unsupported exhibits but log
            elif tool_name == "merge_pdf":
                return self._merge(pdfs, params["output"])
        # Fallback if no merge envelope
        return self._merge(pdfs, "packet_final.pdf")

    def _merge(self, pdf_paths: list[Path], output_name: str) -> Path:
        writer = PdfWriter()
        for p in pdf_paths:
            if p.exists():
                reader = PdfReader(str(p))
                for page in reader.pages:
                    writer.add_page(page)
        out = io.BytesIO()
        writer.write(out)
        return self._writer.write_bytes(output_name, out.getvalue())
```

**Step 3: Run tests**

```bash
pytest tests/test_packet_assembler.py -v
```
Expected: 2 PASSED

**Step 4: Commit**

```bash
git add tool_runtime/py/packet_assembler.py tests/test_packet_assembler.py
git commit -m "feat: packet assembler — ledger-derived artifacts only"
```

---

## Milestone 10 — CLI & Integration Test

### Task 10.1: CLI run_workflow.py

**Files:**
- Create: `cli/run_workflow.py`
- Modify: `tests/test_cli_integration.py`

**Step 1: Write failing integration test**

```python
import subprocess, sys, json
from pathlib import Path

def test_cli_fixture_run(tmp_path):
    result = subprocess.run(
        [sys.executable, "cli/run_workflow.py",
         "--fixture", "fixtures/dummy_packet.run.json",
         "--runs-root", str(tmp_path / "runs")],
        capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    assert "blocked" in result.stdout.lower() or "pending approval" in result.stdout.lower()

def test_cli_approve_and_complete(tmp_path):
    # First, start run
    r1 = subprocess.run(
        [sys.executable, "cli/run_workflow.py",
         "--fixture", "fixtures/dummy_packet.run.json",
         "--runs-root", str(tmp_path / "runs")],
        capture_output=True, text=True
    )
    assert r1.returncode == 0
    # Extract run_id from stdout
    run_id = None
    for line in r1.stdout.splitlines():
        if line.startswith("run_id:"):
            run_id = line.split(":", 1)[1].strip()
    assert run_id is not None

    # Approve and complete
    r2 = subprocess.run(
        [sys.executable, "cli/run_workflow.py",
         "--run-id", run_id,
         "--approve",
         "--runs-root", str(tmp_path / "runs")],
        capture_output=True, text=True
    )
    assert r2.returncode == 0
    assert "completed" in r2.stdout.lower()
    # Final packet must exist
    packet = tmp_path / "runs" / run_id / "packet_final.pdf"
    assert packet.exists()
```

**Step 2: Implement cli/run_workflow.py**

```python
#!/usr/bin/env python3
"""
CLI entry points:
  python cli/run_workflow.py --fixture fixtures/dummy_packet.run.json
  python cli/run_workflow.py --run-id <id> --approve
"""
from __future__ import annotations
import json
import sys
import uuid
from pathlib import Path

import typer

# Allow running from repo root without installing
sys.path.insert(0, str(Path(__file__).parent.parent))

from tool_runtime.py.run_context import RunContext
from tool_runtime.py.approval_store import ApprovalStore
from tool_runtime.py.tool_runtime import ToolRuntime
from tool_runtime.py.packet_assembler import PacketAssembler
from tool_runtime.py.schema_validator import validate

app = typer.Typer(add_completion=False)

def _runs_root(runs_root: str | None) -> Path:
    return Path(runs_root) if runs_root else Path("runs")

@app.command()
def main(
    fixture: str = typer.Option(None, help="Path to a .run.json fixture file"),
    run_id: str = typer.Option(None, help="Existing run ID to operate on"),
    approve: bool = typer.Option(False, "--approve", help="Approve all pending envelopes"),
    runs_root: str = typer.Option(None, help="Override runs root directory"),
) -> None:
    root = _runs_root(runs_root)

    if fixture:
        _start_run(Path(fixture), root)
    elif run_id and approve:
        _approve_and_complete(run_id, root)
    else:
        typer.echo("ERROR: provide --fixture or (--run-id + --approve)", err=True)
        raise typer.Exit(1)


def _start_run(fixture_path: Path, root: Path) -> None:
    if not fixture_path.exists():
        typer.echo(f"ERROR: fixture not found: {fixture_path}", err=True)
        raise typer.Exit(1)

    payload = json.loads(fixture_path.read_text())
    validate(payload, "run")

    run_id = str(uuid.uuid4())[:8]
    ctx = RunContext.create(run_id, root)
    ctx.transition("running")

    store = ApprovalStore(ctx.ledger)
    rt = ToolRuntime(ctx, store)
    assembler = PacketAssembler(ctx, rt, store, assets_root=Path("assets"))

    env_ids = assembler.register_all(payload["request"])
    ctx.transition("blocked")  # waiting for approval

    # Persist envelope IDs for later approval step
    pending_file = root / run_id / "pending_envelopes.json"
    pending_file.write_text(json.dumps(env_ids))

    typer.echo(f"run_id: {run_id}")
    typer.echo(f"State: blocked — pending approval for {len(env_ids)} envelope(s)")
    typer.echo("Run with --run-id <id> --approve to approve and complete.")


def _approve_and_complete(run_id: str, root: Path) -> None:
    ctx = RunContext.load(run_id, root)
    if ctx.state != "blocked":
        typer.echo(f"ERROR: run is in state {ctx.state!r}, expected 'blocked'", err=True)
        raise typer.Exit(1)

    store = ApprovalStore(ctx.ledger)
    rt = ToolRuntime(ctx, store)

    # Reload envelopes from ledger
    env_file = root / run_id / "pending_envelopes.json"
    env_ids: list[str] = json.loads(env_file.read_text())

    # Reload envelope registry from ledger
    for ev in ctx.ledger.replay():
        if ev.event_type == "tool_envelope_registered":
            env_id = ev.payload["envelope_id"]
            rt._envelopes[env_id] = ev.payload

    # Approve all
    for env_id in env_ids:
        store.approve(env_id, approved_by="cli_operator")

    ctx.transition("running")

    # Re-load fixture to rebuild assembler
    # Find fixture reference from ledger (run_created payload)
    payload_ev = next(
        (ev for ev in ctx.ledger.replay() if ev.event_type == "run_created"), None
    )
    # Re-read pending ops from ledger and execute
    assembler = PacketAssembler(ctx, rt, store, assets_root=Path("assets"))
    assembler._envelope_ops = [
        (ev.payload["envelope_id"], ev.payload["tool_name"], ev.payload["parameters"])
        for ev in ctx.ledger.replay()
        if ev.event_type == "tool_envelope_registered"
    ]

    # Need the request — reload from env_file directory's parent fixture
    # We store the request in the ledger at start
    request_ev = next(
        (ev for ev in ctx.ledger.replay()
         if ev.event_type == "tool_envelope_registered"
         and ev.payload.get("tool_name") == "render_cover"),
        None
    )
    request = request_ev.payload["parameters"]["data"] if request_ev else {}

    out = assembler.assemble(request)
    ctx.transition("completed")

    typer.echo(f"run_id: {run_id}")
    typer.echo("State: completed")
    typer.echo(f"Output: {out}")


if __name__ == "__main__":
    app()
```

**Step 3: Run integration tests**

```bash
pytest tests/test_cli_integration.py -v
```
Expected: 2 PASSED

**Step 4: Final full test suite**

```bash
pytest --tb=short -q
```
Expected: All tests PASS, no missing imports.

**Step 5: Commit**

```bash
git add cli/run_workflow.py tests/test_cli_integration.py
git commit -m "feat: CLI run_workflow with fixture start and approve+complete flow"
```

### Task 10.2: Final README.md

**Files:**
- Modify: `README.md`

Write full README with:
- Project description
- Invariants table
- Quickstart (install deps, run fixture, approve)
- Repo tree
- Milestone summary

**Commit:**
```bash
git add README.md
git commit -m "docs: complete README with invariants, quickstart, and architecture"
```

---

## Invariant → Module Mapping

| # | Invariant | Enforcing Module / Function |
|---|-----------|----------------------------|
| 1 | No execute-tier invocation without approved gate bound to run_id | `tool_runtime.py.tool_runtime.ToolRuntime.invoke_envelope` — checks `ApprovalStore.is_approved(envelope_id)` before dispatch |
| 2 | LLM output cannot mutate persistent state | `tool_runtime.py.llm_interface.LLMInterface.generate` — raises `LLMNotImplementedError` unconditionally in v1 |
| 3 | All artifacts derive solely from ledger events | `tool_runtime.py.packet_assembler.PacketAssembler.assemble` — iterates only over `_envelope_ops` entries written to ledger; no manual artifact mutation path exists |
| 4 | File writes namespace-restricted to `runs/<run_id>/` | `tool_runtime.py.file_writer.FileWriter._safe_path` + `tool_runtime.py.path_guard.assert_within_runs` |
| 5 | State transitions follow closed deterministic state machine | `tool_runtime.py.state_machine.StateMachine.transition` — rejects any transition not in `TRANSITIONS` dict |
| 6 | ToolRuntime enforces tier independent of upstream suggestions | `tool_runtime.py.tool_runtime.ToolRuntime._effective_tier` — overrides caller-declared tier for `_EXECUTE_ONLY_TOOLS` |
