"""
conftest.py
-----------
Shared pytest fixtures for the orange-ocean-agent test suite.

Ensures that:
  - The repo root is always on sys.path so ``tool_runtime`` and ``cli`` are
    importable without installation.
  - A ``run_dir`` fixture provides a per-test temporary runs/<uuid>/ directory
    that satisfies the path namespace guard.
"""
from __future__ import annotations

import sys
import uuid
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Path setup — insert repo root so imports work with plain ``pytest`` invocation
# ---------------------------------------------------------------------------
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def run_id() -> str:
    """Return a fresh unique run ID string."""
    return str(uuid.uuid4())[:8]


@pytest.fixture()
def runs_root(tmp_path: Path) -> Path:
    """
    Return a temporary ``runs/`` root directory.

    Each test gets its own isolated tmp_path, so runs never collide.
    """
    root = tmp_path / "runs"
    root.mkdir(parents=True, exist_ok=True)
    return root


@pytest.fixture()
def run_dir(runs_root: Path, run_id: str) -> Path:
    """Return a pre-created ``runs/<run_id>/`` directory."""
    d = runs_root / run_id
    d.mkdir(parents=True, exist_ok=True)
    return d
