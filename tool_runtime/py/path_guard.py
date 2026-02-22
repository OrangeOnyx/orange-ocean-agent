"""
path_guard.py
-------------
Enforces Invariant 4: all file writes are namespace-restricted to
``runs/<run_id>/`` and all asset reads are restricted to ``assets/``.

Both guard functions accept an optional override root (used in tests and
by callers that manage non-CWD directory trees).  When no override is
supplied the defaults resolve relative to CWD at call time, which is the
correct behaviour for the CLI entry point.
"""
from __future__ import annotations

import os
from pathlib import Path


class PathGuardError(Exception):
    """Raised when a path falls outside the permitted namespace."""


# ---------------------------------------------------------------------------
# Runs namespace
# ---------------------------------------------------------------------------

def _default_runs_root() -> Path:
    """Returns the canonical runs root resolved from CWD."""
    return (Path(os.getcwd()) / "runs").resolve()


def assert_within_runs(
    path: Path | str,
    *,
    runs_root: Path | None = None,
) -> Path:
    """
    Verify that *path* is inside the runs namespace.

    :param path:       The path to check.
    :param runs_root:  Override the runs root (defaults to ``<CWD>/runs``).
    :raises PathGuardError: if the resolved path is outside the namespace.
    :returns: The resolved, verified path.
    """
    root = runs_root.resolve() if runs_root is not None else _default_runs_root()
    resolved = Path(path).resolve()
    try:
        resolved.relative_to(root)
    except ValueError:
        raise PathGuardError(
            f"Path {resolved} is outside the allowed runs namespace {root}"
        )
    return resolved


# ---------------------------------------------------------------------------
# Assets namespace (read-only)
# ---------------------------------------------------------------------------

def _default_assets_root() -> Path:
    return (Path(os.getcwd()) / "assets").resolve()


def assert_asset_readable(
    path: Path | str,
    *,
    assets_root: Path | None = None,
) -> Path:
    """
    Verify that *path* is inside the assets namespace and exists.

    :param path:        The asset path to check.
    :param assets_root: Override the assets root (defaults to ``<CWD>/assets``).
    :raises PathGuardError:  if the path is outside the assets namespace.
    :raises FileNotFoundError: if the asset file does not exist.
    :returns: The resolved, verified path.
    """
    root = assets_root.resolve() if assets_root is not None else _default_assets_root()
    resolved = Path(path).resolve()
    try:
        resolved.relative_to(root)
    except ValueError:
        raise PathGuardError(
            f"Asset path {resolved} is outside the allowed assets root {root}"
        )
    if not resolved.exists():
        raise FileNotFoundError(f"Asset not found: {resolved}")
    return resolved
