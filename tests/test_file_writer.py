"""
test_file_writer.py
-------------------
Tests for FileWriter (Invariant 4) and path_guard extensions.

Key behaviours verified:
  - Writes land inside runs/<run_id>/.
  - Directory traversal attempts raise PathGuardError.
  - Absolute path arguments raise PathGuardError.
  - Writes are atomic (temp + replace).
  - write_text is a convenience wrapper around write_bytes.
  - Subdirectory creation works.
  - assert_asset_readable allows reads inside assets/.
  - assert_asset_readable rejects paths outside assets/.
  - assert_asset_readable raises FileNotFoundError for missing files.
"""
from __future__ import annotations

import pytest
from pathlib import Path

from tool_runtime.py.file_writer import FileWriter
from tool_runtime.py.path_guard import PathGuardError, assert_asset_readable


# ---------------------------------------------------------------------------
# FileWriter — write_bytes
# ---------------------------------------------------------------------------

class TestWriteBytes:
    def test_write_lands_in_run_directory(self, tmp_path):
        writer = FileWriter(run_id="r1", runs_root=tmp_path / "runs")
        writer.write_bytes("output.txt", b"hello")
        assert (tmp_path / "runs" / "r1" / "output.txt").read_bytes() == b"hello"

    def test_write_returns_correct_path(self, tmp_path):
        writer = FileWriter(run_id="r1", runs_root=tmp_path / "runs")
        result = writer.write_bytes("out.pdf", b"%PDF")
        assert result == (tmp_path / "runs" / "r1" / "out.pdf").resolve()

    def test_write_creates_run_directory(self, tmp_path):
        FileWriter(run_id="brand-new", runs_root=tmp_path / "runs")
        assert (tmp_path / "runs" / "brand-new").is_dir()

    def test_write_to_subdirectory(self, tmp_path):
        writer = FileWriter(run_id="r1", runs_root=tmp_path / "runs")
        writer.write_bytes("sub/dir/file.txt", b"nested")
        assert (tmp_path / "runs" / "r1" / "sub" / "dir" / "file.txt").exists()

    def test_traversal_rejected(self, tmp_path):
        writer = FileWriter(run_id="r1", runs_root=tmp_path / "runs")
        with pytest.raises(PathGuardError):
            writer.write_bytes("../../etc/passwd", b"malicious")

    def test_absolute_path_rejected(self, tmp_path):
        writer = FileWriter(run_id="r1", runs_root=tmp_path / "runs")
        with pytest.raises(PathGuardError):
            writer.write_bytes("/etc/passwd", b"malicious")

    def test_double_dot_in_middle_rejected(self, tmp_path):
        writer = FileWriter(run_id="r1", runs_root=tmp_path / "runs")
        with pytest.raises(PathGuardError):
            writer.write_bytes("a/../../b/secret.txt", b"bad")


class TestAtomicWrite:
    def test_content_correct_after_write(self, tmp_path):
        writer = FileWriter(run_id="r1", runs_root=tmp_path / "runs")
        writer.write_bytes("run.json", b'{"state":"running"}')
        assert (tmp_path / "runs" / "r1" / "run.json").read_bytes() == b'{"state":"running"}'

    def test_overwrite_replaces_content(self, tmp_path):
        writer = FileWriter(run_id="r1", runs_root=tmp_path / "runs")
        writer.write_bytes("f.txt", b"v1")
        writer.write_bytes("f.txt", b"v2")
        assert (tmp_path / "runs" / "r1" / "f.txt").read_bytes() == b"v2"

    def test_binary_content_round_trips(self, tmp_path):
        data = bytes(range(256))
        writer = FileWriter(run_id="r1", runs_root=tmp_path / "runs")
        writer.write_bytes("binary.bin", data)
        assert (tmp_path / "runs" / "r1" / "binary.bin").read_bytes() == data


class TestWriteText:
    def test_write_text_produces_utf8_file(self, tmp_path):
        writer = FileWriter(run_id="r1", runs_root=tmp_path / "runs")
        writer.write_text("hello.txt", "héllo wörld")
        content = (tmp_path / "runs" / "r1" / "hello.txt").read_text(encoding="utf-8")
        assert content == "héllo wörld"

    def test_write_text_delegates_traversal_guard(self, tmp_path):
        writer = FileWriter(run_id="r1", runs_root=tmp_path / "runs")
        with pytest.raises(PathGuardError):
            writer.write_text("../../evil.txt", "bad")


# ---------------------------------------------------------------------------
# assert_asset_readable
# ---------------------------------------------------------------------------

class TestAssertAssetReadable:
    def test_file_inside_assets_allowed(self, tmp_path):
        assets = tmp_path / "assets"
        assets.mkdir()
        (assets / "doc.pdf").write_bytes(b"%PDF")
        result = assert_asset_readable(assets / "doc.pdf", assets_root=assets)
        assert result == (assets / "doc.pdf").resolve()

    def test_file_outside_assets_rejected(self, tmp_path):
        assets = tmp_path / "assets"
        assets.mkdir()
        with pytest.raises(PathGuardError):
            assert_asset_readable(tmp_path / "secret.txt", assets_root=assets)

    def test_traversal_from_assets_rejected(self, tmp_path):
        assets = tmp_path / "assets"
        assets.mkdir()
        with pytest.raises(PathGuardError):
            assert_asset_readable(
                assets / ".." / "secret.txt",
                assets_root=assets,
            )

    def test_missing_file_raises_file_not_found(self, tmp_path):
        assets = tmp_path / "assets"
        assets.mkdir()
        with pytest.raises(FileNotFoundError):
            assert_asset_readable(assets / "missing.pdf", assets_root=assets)

    def test_returns_resolved_path(self, tmp_path):
        assets = tmp_path / "assets"
        assets.mkdir()
        (assets / "x.jpg").write_bytes(b"\xff\xd8")
        result = assert_asset_readable(assets / "x.jpg", assets_root=assets)
        assert result.is_absolute()
