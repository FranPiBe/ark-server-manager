"""Remote lock file using a storage backend."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Any

from ark_server_manager.domain.errors import LockError, LockHeldError, StorageError
from ark_server_manager.domain.models.lock import LockRecord

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(UTC)


class FileLockManager:
    """Read/write lock JSON via StorageBackend atomic write (local_folder)."""

    def __init__(self, storage: Any, lock_relative_path: str, stale_after_seconds: int) -> None:
        self._storage = storage
        self._lock_path = lock_relative_path
        self._stale_after_seconds = stale_after_seconds

    def read_lock(self) -> LockRecord | None:
        if not self._storage.exists(self._lock_path):
            return None
        try:
            raw = self._storage.read_bytes(self._lock_path).decode("utf-8")
            data = json.loads(raw)
            return LockRecord.model_validate(data)
        except (OSError, json.JSONDecodeError, ValueError) as e:
            logger.warning("Corrupt or unreadable lock file: %s", e)
            return None

    def active_lock(self) -> LockRecord | None:
        """Return the lock if present and not stale; stale locks are treated as absent."""
        record = self.read_lock()
        if record is None:
            return None
        if self._is_stale(record):
            logger.warning("Ignoring stale lock from %s", record.user_alias)
            return None
        return record

    def _is_stale(self, record: LockRecord) -> bool:
        created = record.created_at
        if created.tzinfo is None:
            created = created.replace(tzinfo=UTC)
        age = (_utc_now() - created).total_seconds()
        return age > self._stale_after_seconds

    def acquire(self, record: LockRecord) -> None:
        existing = self.read_lock()
        if existing is not None and not self._is_stale(existing):
            raise LockHeldError(
                f"Lock held by {existing.user_alias} on {existing.hostname} "
                f"(session {existing.session_id}).",
                hint="Run `arkctl lock-info` or wait until the lock goes stale, then "
                "`arkctl force-unlock` if the host crashed.",
            )
        if existing is not None and self._is_stale(existing):
            logger.warning("Overwriting stale lock from %s", existing.user_alias)
        payload = record.model_dump(mode="json")
        raw = json.dumps(payload, indent=2).encode("utf-8")
        try:
            self._storage.write_bytes(self._lock_path, raw)
        except StorageError as e:
            raise LockError(f"Could not write lock: {e}") from e

    def release(self) -> None:
        if not self._storage.exists(self._lock_path):
            return
        try:
            self._storage.delete(self._lock_path)
        except StorageError as e:
            raise LockError(f"Could not release lock: {e}") from e

    def force_release(self) -> None:
        self.release()
