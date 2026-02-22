"""
file_writer.py
--------------
Namespace-restricted, atomic file writer enforcing Invariant 4.

All writes are:
  1. Restricted to ``runs/<run_id>/`` via ``path_guard.assert_within_runs``.
  2. Atomic: data is written to a temp file in the same directory, then
     ``os.replace()`` is used to rename it to the target path.  This
     prevents partial reads of in-progress writes and satisfies the atomic
     write requirement for ``run.json`` and generated PDFs.

Absolute paths and directory traversal attempts (``../../``) are caught
before any I/O occurs.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

from tool_runtime.py.path_guard import PathGuardError, assert_within_runs


class FileWriter:
    """
    Atomic, namespace-restricted file writer for a single run directory.

    Construction validates that ``runs_root / run_id`` is inside the runs
    namespace.  The directory is created if it does not exist.

    :param run_id:    The run identifier (used as a subdirectory name).
    :param runs_root: The root of the runs tree (e.g. ``Path("runs")``).
    """

    def __init__(self, run_id: str, runs_root: Path) -> None:
        self._run_root = assert_within_runs(
            runs_root / run_id,
            runs_root=runs_root,
        )
        self._run_root.mkdir(parents=True, exist_ok=True)
        self._runs_root = runs_root

    @property
    def run_root(self) -> Path:
        """Absolute path of the run directory."""
        return self._run_root

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _safe_path(self, filename: str) -> Path:
        """
        Resolve *filename* relative to the run directory and verify it
        stays inside that directory.

        :raises PathGuardError: for absolute paths or traversal attempts.
        """
        if os.path.isabs(filename):
            raise PathGuardError(
                f"Absolute paths are not allowed: {filename!r}"
            )
        candidate = (self._run_root / filename).resolve()
        try:
            candidate.relative_to(self._run_root)
        except ValueError:
            raise PathGuardError(
                f"Path {candidate} escapes the run namespace {self._run_root}"
            )
        return candidate

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def write_bytes(self, filename: str, data: bytes) -> Path:
        """
        Atomically write *data* to ``<run_root>/<filename>``.

        The write uses a sibling temp file + ``os.replace()`` to ensure
        atomicity.  On failure the temp file is cleaned up.

        :returns: The resolved path of the written file.
        :raises PathGuardError: if *filename* escapes the run namespace.
        """
        target = self._safe_path(filename)
        target.parent.mkdir(parents=True, exist_ok=True)

        # Write to a temp file in the same directory to guarantee that
        # os.replace() is an atomic rename (same filesystem).
        fd, tmp_path = tempfile.mkstemp(dir=target.parent)
        try:
            os.write(fd, data)
            os.close(fd)
            fd = -1  # mark as closed
            os.replace(tmp_path, target)
        except Exception:
            if fd >= 0:
                try:
                    os.close(fd)
                except OSError:
                    pass
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise
        return target

    def write_text(self, filename: str, text: str, encoding: str = "utf-8") -> Path:
        """Convenience wrapper: encode *text* and call ``write_bytes``."""
        return self.write_bytes(filename, text.encode(encoding))
