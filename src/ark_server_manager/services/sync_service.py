"""Remote <-> local world synchronization."""

from __future__ import annotations

import logging
import socket
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ark_server_manager.config.settings import AppSettings
from ark_server_manager.domain.errors import StorageError
from ark_server_manager.domain.models.manifest import WorldManifest
from ark_server_manager.domain.models.session import SessionMetadata
from ark_server_manager.infra.manifest_json import JsonWorldManifestStore
from ark_server_manager.services.integrity_service import IntegrityService
from ark_server_manager.utils.fsops import count_files_and_bytes, mirror_directory

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(UTC)


class SyncService:
    def __init__(self, settings: AppSettings, storage: Any) -> None:
        self._settings = settings
        self._storage = storage
        self._manifest_store = JsonWorldManifestStore(storage, settings.sync.manifest_name)

    def _staging_dir(self) -> Path:
        return self._settings.resolved_world_local()

    def ingest_runtime_to_staging(self) -> None:
        """Copy ARK's on-disk save tree into ``data/world`` before backup/push."""
        rt = self._settings.resolved_world_runtime_path()
        if rt is None:
            return
        if not rt.is_dir():
            logger.warning(
                "world_runtime_path is not an existing directory (%s); "
                "push/backup would only see ./data/world. Set ARK_PATHS__WORLD_RUNTIME_PATH "
                "to your map folder under ShooterGame/Saved/SavedArks/.",
                rt,
            )
            return
        staging = self._staging_dir()
        logger.info("Syncing live ARK world into staging: %s -> %s", rt, staging)
        mirror_directory(rt, staging)

    def deploy_staging_to_runtime(self) -> None:
        """After pull or restore, copy ``data/world`` to the ARK save directory."""
        rt = self._settings.resolved_world_runtime_path()
        if rt is None:
            return
        staging = self._staging_dir()
        if not staging.is_dir():
            logger.warning("Staging world missing; skip deploy to runtime: %s", staging)
            return
        logger.info("Deploying staged world to ARK save path: %s -> %s", staging, rt)
        mirror_directory(staging, rt)

    def _session_path(self) -> Any:
        return self._settings.resolved_session_path()

    def _load_session(self) -> SessionMetadata | None:
        p = self._session_path()
        if not p.is_file():
            return None
        import json

        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            return SessionMetadata.model_validate(data)
        except (OSError, json.JSONDecodeError, ValueError):
            return None

    def _save_session(self, session: SessionMetadata) -> None:
        p = self._session_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        import json

        p.write_text(json.dumps(session.model_dump(mode="json"), indent=2), encoding="utf-8")

    def pull(self, *, host_alias: str, session_id: str, app_version: str) -> WorldManifest:
        if not self._storage.is_reachable():
            raise StorageError("Shared storage root is not reachable.")
        sub = self._settings.sync.world_remote_subdir
        local_world = self._settings.resolved_world_local()
        logger.info("Pulling remote %s -> %s", sub, local_world)
        self._storage.copy_tree_to_local(sub, local_world)
        file_count, total_bytes = count_files_and_bytes(local_world)
        manifest = WorldManifest(
            updated_at=_utc_now(),
            source_host=host_alias,
            file_count=file_count,
            total_bytes=total_bytes,
            content_hash=None,
        )
        self._manifest_store.save(manifest)
        session = self._load_session() or SessionMetadata(
            session_id=session_id, app_version=app_version
        )
        session.session_id = session_id
        session.last_host_alias = host_alias
        session.last_sync_pull_at = _utc_now()
        session.app_version = app_version
        self._save_session(session)
        self.deploy_staging_to_runtime()
        return manifest

    def push(
        self, *, host_alias: str, ingest_from_runtime: bool = True
    ) -> WorldManifest:
        if not self._storage.is_reachable():
            raise StorageError("Shared storage root is not reachable.")
        if ingest_from_runtime:
            self.ingest_runtime_to_staging()
        IntegrityService(self._settings).validate_local_world()
        local_world = self._settings.resolved_world_local()
        if not local_world.is_dir():
            raise StorageError(f"Local world missing: {local_world}")
        sub = self._settings.sync.world_remote_subdir
        logger.info("Pushing local world -> remote %s", sub)
        self._storage.copy_tree_to_remote(local_world, sub)
        file_count, total_bytes = count_files_and_bytes(local_world)
        manifest = WorldManifest(
            updated_at=_utc_now(),
            source_host=host_alias,
            file_count=file_count,
            total_bytes=total_bytes,
            content_hash=None,
        )
        self._manifest_store.save(manifest)
        session = self._load_session()
        if session:
            session.last_sync_push_at = _utc_now()
            session.last_host_alias = host_alias
            self._save_session(session)
        return manifest

    def remote_manifest(self) -> WorldManifest | None:
        return self._manifest_store.load()


def default_host_alias(settings: AppSettings) -> str:
    raw = socket.gethostname()
    return f"{settings.environment}:{raw}"
