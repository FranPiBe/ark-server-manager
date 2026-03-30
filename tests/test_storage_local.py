from __future__ import annotations

from pathlib import Path

from ark_server_manager.infra.storage.local_folder import LocalSharedFolderStorage


def test_copy_roundtrip(tmp_path: Path, tmp_shared: Path) -> None:
    storage = LocalSharedFolderStorage(tmp_shared)
    local_world = tmp_path / "local_world"
    storage.copy_tree_to_local("world", local_world)
    assert (local_world / "test.bin").read_bytes() == b"ok"
    out = tmp_path / "upload"
    out.mkdir()
    (out / "a.txt").write_text("x", encoding="utf-8")
    storage.copy_tree_to_remote(out, "uploaded")
    assert (tmp_shared / "uploaded" / "a.txt").read_text(encoding="utf-8") == "x"
