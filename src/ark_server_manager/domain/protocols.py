"""Protocols for storage, locking, process control, and backup/checkpoint orchestration."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from ark_server_manager.domain.models.backup import BackupMetadata
from ark_server_manager.domain.models.checkpoint import CheckpointMetadata
from ark_server_manager.domain.models.lock import LockRecord
from ark_server_manager.domain.models.manifest import WorldManifest


@runtime_checkable
class StorageBackend(Protocol):
    """Abstract remote storage: synced folder, Google Drive API, S3 stub, etc."""

    def exists(self, relative_path: str) -> bool:
        """Return True if the object exists at the given path relative to remote root."""
        ...

    def is_reachable(self) -> bool:
        """Return True if the backend root can be accessed."""
        ...

    def read_bytes(self, relative_path: str) -> bytes: ...

    def write_bytes(self, relative_path: str, data: bytes) -> None: ...

    def delete(self, relative_path: str) -> None: ...

    def ensure_dir(self, relative_path: str) -> None:
        """Create remote directory (and parents) if missing."""
        ...

    def list_children(self, relative_path: str) -> list[str]:
        """Basenames of direct children; empty if missing or not a directory."""
        ...

    def copy_tree_to_local(self, remote_subdir: str, local_dir: Path) -> None:
        """Recursively copy remote subdir into local_dir (overwrite)."""
        ...

    def copy_tree_to_remote(self, local_dir: Path, remote_subdir: str) -> None:
        """Recursively upload local_dir into remote subdir."""
        ...

    def remote_root(self) -> Path:
        """Underlying path or logical root (for local_folder, a Path)."""
        ...


@runtime_checkable
class LockManager(Protocol):
    """Acquire and release remote locks with metadata."""

    def read_lock(self) -> LockRecord | None: ...

    def acquire(self, record: LockRecord) -> None: ...

    def release(self) -> None: ...

    def force_release(self) -> None: ...


@runtime_checkable
class ServerProcess(Protocol):
    """ARK (or compatible) dedicated server process."""

    def start(self) -> None: ...

    def stop(self, *, graceful_timeout_s: float) -> None: ...

    def is_running(self) -> bool: ...

    def request_save_world(self) -> None:
        """Trigger in-game save without stopping (RCON/stdin strategy depends on impl)."""
        ...

    def rcon_exec(self, command: str) -> str:
        """Run an admin command via RCON when the implementation supports it."""
        ...

    def send_raw(self, payload: str) -> None:
        """Send arbitrary input if the implementation supports it."""
        ...


@runtime_checkable
class BackupManager(Protocol):
    """Versioned local backups and optional remote registration."""

    def create_local_backup(self, *, note: str | None) -> BackupMetadata: ...

    def list_backups(self) -> list[BackupMetadata]: ...

    def restore_backup(self, backup_id: str) -> None: ...


@runtime_checkable
class CheckpointOrchestrator(Protocol):
    """Save + consistent snapshot + remote artifact (does not replace main world remote)."""

    def create_checkpoint(self, *, note: str | None) -> CheckpointMetadata: ...

    def list_checkpoints(self) -> list[CheckpointMetadata]: ...

    def restore_checkpoint(self, checkpoint_id: str) -> None: ...


@runtime_checkable
class WorldManifestStore(Protocol):
    """Read/write world sync manifest on remote."""

    def load(self) -> WorldManifest | None: ...

    def save(self, manifest: WorldManifest) -> None: ...
