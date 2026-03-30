"""Placeholder storage when local_folder has no shared_root (bootstrap / doctor)."""

from __future__ import annotations

from pathlib import Path

from ark_server_manager.domain.errors import StorageError


class UnconfiguredStorage:
    """Safe no-op surface: reachable=False; mutating ops fail with a clear error."""

    def remote_root(self) -> Path:
        return Path("unconfigured")

    def is_reachable(self) -> bool:
        return False

    def exists(self, relative_path: str) -> bool:
        _ = relative_path
        return False

    def read_bytes(self, relative_path: str) -> bytes:
        _ = relative_path
        raise StorageError(
            "Shared storage is not configured.",
            hint="For local_folder set ARK_STORAGE__SHARED_ROOT; for google_drive set "
            "ARK_STORAGE__BACKEND=google_drive and ARK_STORAGE__GOOGLE_DRIVE_FOLDER_ID.",
        )

    def write_bytes(self, relative_path: str, data: bytes) -> None:
        _ = (relative_path, data)
        raise StorageError(
            "Shared storage is not configured.",
            hint="For local_folder set ARK_STORAGE__SHARED_ROOT; for google_drive set "
            "ARK_STORAGE__BACKEND=google_drive and ARK_STORAGE__GOOGLE_DRIVE_FOLDER_ID.",
        )

    def delete(self, relative_path: str) -> None:
        _ = relative_path
        raise StorageError(
            "Shared storage is not configured.",
            hint="For local_folder set ARK_STORAGE__SHARED_ROOT; for google_drive set "
            "ARK_STORAGE__BACKEND=google_drive and ARK_STORAGE__GOOGLE_DRIVE_FOLDER_ID.",
        )

    def ensure_dir(self, relative_path: str) -> None:
        _ = relative_path
        raise StorageError(
            "Shared storage is not configured.",
            hint="For local_folder set ARK_STORAGE__SHARED_ROOT; for google_drive set "
            "ARK_STORAGE__BACKEND=google_drive and ARK_STORAGE__GOOGLE_DRIVE_FOLDER_ID.",
        )

    def list_children(self, relative_path: str) -> list[str]:
        _ = relative_path
        return []

    def copy_tree_to_local(self, remote_subdir: str, local_dir: Path) -> None:
        _ = (remote_subdir, local_dir)
        raise StorageError(
            "Shared storage is not configured.",
            hint="For local_folder set ARK_STORAGE__SHARED_ROOT; for google_drive set "
            "ARK_STORAGE__BACKEND=google_drive and ARK_STORAGE__GOOGLE_DRIVE_FOLDER_ID.",
        )

    def copy_tree_to_remote(self, local_dir: Path, remote_subdir: str) -> None:
        _ = (local_dir, remote_subdir)
        raise StorageError(
            "Shared storage is not configured.",
            hint="For local_folder set ARK_STORAGE__SHARED_ROOT; for google_drive set "
            "ARK_STORAGE__BACKEND=google_drive and ARK_STORAGE__GOOGLE_DRIVE_FOLDER_ID.",
        )
