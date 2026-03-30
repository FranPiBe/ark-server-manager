"""Tests for directory mirroring used in world staging <-> ARK runtime sync."""

from __future__ import annotations

from pathlib import Path

import pytest

from ark_server_manager.utils.fsops import mirror_directory


def test_mirror_directory_replaces_destination(tmp_path: Path) -> None:
    src = tmp_path / "src"
    dst = tmp_path / "dst"
    (src / "nested").mkdir(parents=True)
    (src / "nested" / "a.txt").write_text("hello", encoding="utf-8")
    dst.mkdir()
    (dst / "old.txt").write_text("gone", encoding="utf-8")

    mirror_directory(src, dst)

    assert (dst / "nested" / "a.txt").read_text(encoding="utf-8") == "hello"
    assert not (dst / "old.txt").exists()


def test_mirror_directory_missing_source(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        mirror_directory(tmp_path / "nope", tmp_path / "dst")
