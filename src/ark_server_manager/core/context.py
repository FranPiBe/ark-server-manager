"""Wired dependencies for one CLI invocation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ark_server_manager.config.settings import AppSettings
from ark_server_manager.infra.lock.file_lock import FileLockManager
from ark_server_manager.infra.manifest_json import JsonWorldManifestStore
from ark_server_manager.infra.process.subprocess_server import SubprocessServerProcess
from ark_server_manager.infra.storage.factory import create_storage_backend
from ark_server_manager.services.backup_service import BackupService
from ark_server_manager.services.checkpoint_service import CheckpointService
from ark_server_manager.services.integrity_service import IntegrityService
from ark_server_manager.services.sync_service import SyncService


@dataclass
class ApplicationContext:
    settings: AppSettings
    storage: Any
    lock_manager: FileLockManager
    sync: SyncService
    integrity: IntegrityService
    manifest_store: JsonWorldManifestStore
    server: SubprocessServerProcess
    backup: BackupService
    checkpoint: CheckpointService


def build_context(settings: AppSettings) -> ApplicationContext:
    storage = create_storage_backend(settings)
    lock_manager = FileLockManager(
        storage,
        settings.lock.filename,
        settings.lock.stale_after_seconds,
    )
    sync = SyncService(settings, storage)
    integrity = IntegrityService(settings)
    manifest_store = JsonWorldManifestStore(storage, settings.sync.manifest_name)
    server = SubprocessServerProcess(settings)
    backup = BackupService(settings)
    checkpoint = CheckpointService(settings, storage, server)
    return ApplicationContext(
        settings=settings,
        storage=storage,
        lock_manager=lock_manager,
        sync=sync,
        integrity=integrity,
        manifest_store=manifest_store,
        server=server,
        backup=backup,
        checkpoint=checkpoint,
    )
