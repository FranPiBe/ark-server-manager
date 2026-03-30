"""Shared pytest fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from ark_server_manager.config.settings import AppSettings
from ark_server_manager.domain.models.lock import LockRecord
from ark_server_manager.infra.lock.file_lock import FileLockManager
from ark_server_manager.infra.storage.local_folder import LocalSharedFolderStorage


@pytest.fixture()
def tmp_shared(tmp_path: Path) -> Path:
    root = tmp_path / "shared"
    root.mkdir()
    (root / "world").mkdir()
    (root / "world" / "test.bin").write_bytes(b"ok")
    return root


@pytest.fixture()
def settings(tmp_path: Path, tmp_shared: Path) -> AppSettings:
    data = tmp_path / "data"
    data.mkdir()
    return AppSettings.model_validate(
        {
            "paths": {"data_dir": data},
            "storage": {"backend": "local_folder", "shared_root": tmp_shared},
            "lock": {"filename": ".ark-lock.json", "stale_after_seconds": 60},
        }
    )


@pytest.fixture()
def storage(tmp_shared: Path) -> LocalSharedFolderStorage:
    return LocalSharedFolderStorage(tmp_shared)


@pytest.fixture()
def lock_manager(storage: LocalSharedFolderStorage, settings: AppSettings) -> FileLockManager:
    return FileLockManager(storage, settings.lock.filename, settings.lock.stale_after_seconds)


@pytest.fixture()
def sample_lock_record() -> LockRecord:
    return LockRecord(
        user_alias="tester",
        hostname="pc",
        app_version="0.1.0",
        session_id="sess",
    )
