"""Local / Drive-synced shared folder storage backend."""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

from ark_server_manager.domain.errors import StorageError

logger = logging.getLogger(__name__)


class LocalSharedFolderStorage:
    """Filesystem operations under a single shared root (e.g. Google Drive folder)."""

    def __init__(self, root: Path) -> None:
        self._root = root.expanduser().resolve()

    def remote_root(self) -> Path:
        return self._root

    def _full(self, relative_path: str) -> Path:
        rel = relative_path.strip().replace("\\", "/").lstrip("/")
        return (self._root / rel).resolve()

    def _ensure_under_root(self, path: Path) -> None:
        try:
            path.relative_to(self._root)
        except ValueError as e:
            raise StorageError(f"Path escapes storage root: {path}") from e

    def exists(self, relative_path: str) -> bool:
        p = self._full(relative_path)
        self._ensure_under_root(p)
        return p.exists()

    def is_reachable(self) -> bool:
        try:
            return self._root.exists() and self._root.is_dir()
        except OSError:
            return False

    def read_bytes(self, relative_path: str) -> bytes:
        p = self._full(relative_path)
        self._ensure_under_root(p)
        try:
            return p.read_bytes()
        except OSError as e:
            raise StorageError(f"Failed to read {relative_path}: {e}") from e

    def write_bytes(self, relative_path: str, data: bytes) -> None:
        p = self._full(relative_path)
        self._ensure_under_root(p)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(p.suffix + ".tmp")
        try:
            tmp.write_bytes(data)
            tmp.replace(p)
        except OSError as e:
            if tmp.exists():
                tmp.unlink(missing_ok=True)
            raise StorageError(f"Failed to write {relative_path}: {e}") from e

    def delete(self, relative_path: str) -> None:
        p = self._full(relative_path)
        self._ensure_under_root(p)
        try:
            if p.is_file():
                p.unlink()
            elif p.is_dir():
                shutil.rmtree(p)
        except OSError as e:
            raise StorageError(f"Failed to delete {relative_path}: {e}") from e

    def ensure_dir(self, relative_path: str) -> None:
        p = self._full(relative_path)
        self._ensure_under_root(p)
        p.mkdir(parents=True, exist_ok=True)

    def list_children(self, relative_path: str) -> list[str]:
        p = self._full(relative_path)
        self._ensure_under_root(p)
        if not p.is_dir():
            return []
        try:
            return sorted(x.name for x in p.iterdir())
        except OSError as e:
            raise StorageError(f"Failed to list {relative_path}: {e}") from e

    def copy_tree_to_local(self, remote_subdir: str, local_dir: Path) -> None:
        src = self._full(remote_subdir)
        self._ensure_under_root(src)
        if not src.exists():
            logger.info("Remote subdir missing; creating empty local world: %s", remote_subdir)
            local_dir.mkdir(parents=True, exist_ok=True)
            return
        if not src.is_dir():
            raise StorageError(f"Remote path is not a directory: {remote_subdir}")
        local_dir.parent.mkdir(parents=True, exist_ok=True)
        if local_dir.exists():
            shutil.rmtree(local_dir)
        shutil.copytree(src, local_dir)

    def copy_tree_to_remote(self, local_dir: Path, remote_subdir: str) -> None:
        if not local_dir.is_dir():
            raise StorageError(f"Local world is not a directory: {local_dir}")
        dst = self._full(remote_subdir)
        self._ensure_under_root(dst)
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(local_dir, dst)
