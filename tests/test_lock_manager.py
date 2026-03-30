from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from ark_server_manager.config.settings import AppSettings
from ark_server_manager.domain.errors import LockHeldError
from ark_server_manager.domain.models.lock import LockRecord
from ark_server_manager.infra.lock.file_lock import FileLockManager
from ark_server_manager.infra.storage.local_folder import LocalSharedFolderStorage


def test_acquire_and_release(
    storage: LocalSharedFolderStorage,
    lock_manager: FileLockManager,
    sample_lock_record: LockRecord,
) -> None:
    lock_manager.acquire(sample_lock_record)
    got = lock_manager.read_lock()
    assert got is not None
    assert got.session_id == sample_lock_record.session_id
    lock_manager.release()
    assert lock_manager.read_lock() is None


def test_active_lock_blocks_second_acquire(
    storage: LocalSharedFolderStorage,
    lock_manager: FileLockManager,
    sample_lock_record: LockRecord,
) -> None:
    lock_manager.acquire(sample_lock_record)
    other = LockRecord(
        user_alias="b",
        hostname="b",
        app_version="0.1.0",
        session_id="other",
    )
    with pytest.raises(LockHeldError):
        lock_manager.acquire(other)


def test_stale_lock_can_be_replaced(
    settings: AppSettings,
    storage: LocalSharedFolderStorage,
) -> None:
    old = LockRecord(
        user_alias="old",
        hostname="old",
        app_version="0.1.0",
        session_id="old",
        created_at=datetime.now(UTC) - timedelta(seconds=9999),
    )
    lm = FileLockManager(storage, settings.lock.filename, stale_after_seconds=60)
    lm.acquire(old)
    new = LockRecord(
        user_alias="new",
        hostname="new",
        app_version="0.1.0",
        session_id="new",
    )
    lm.acquire(new)
    assert lm.read_lock() is not None
    assert lm.read_lock().session_id == "new"
