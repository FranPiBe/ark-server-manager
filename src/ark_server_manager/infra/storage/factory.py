"""Construct storage backend from settings."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ark_server_manager.config.settings import AppSettings, StorageConfig
from ark_server_manager.domain.errors import ConfigurationError
from ark_server_manager.infra.storage.drive_storage import GoogleDriveStorage
from ark_server_manager.infra.storage.local_folder import LocalSharedFolderStorage
from ark_server_manager.infra.storage.s3_stub import S3StorageStub
from ark_server_manager.infra.storage.unconfigured import UnconfiguredStorage


def create_storage_backend(settings: AppSettings) -> Any:
    """Return a StorageBackend-compatible instance."""
    cfg: StorageConfig = settings.storage
    if cfg.backend == "local_folder":
        if cfg.shared_root is None:
            return UnconfiguredStorage()
        return LocalSharedFolderStorage(cfg.shared_root)
    if cfg.backend == "google_drive":
        drive_root = (cfg.google_drive_folder_id or "").strip()
        if not drive_root:
            return UnconfiguredStorage()
        cred_path = cfg.google_drive_credentials_path or Path("credentials.json")
        token_path = cfg.google_drive_token_path or (
            settings.resolved_data_dir() / ".ark-drive-token.json"
        )
        return GoogleDriveStorage(
            root_folder_id=drive_root,
            credentials_path=cred_path.expanduser().resolve(),
            token_path=token_path.expanduser().resolve(),
        )
    if cfg.backend == "s3":
        return S3StorageStub(bucket=cfg.s3_bucket or "", prefix=cfg.s3_prefix)
    raise ConfigurationError(f"Unknown storage backend: {cfg.backend}")
