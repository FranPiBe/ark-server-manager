"""Local versioned backups (zip) with a small JSON index."""

from __future__ import annotations

import json
import logging
import uuid
from datetime import UTC, datetime
from pathlib import Path

from ark_server_manager.config.settings import AppSettings
from ark_server_manager.domain.errors import ArkManagerError
from ark_server_manager.domain.models.backup import BackupMetadata
from ark_server_manager.utils.fsops import unzip_to_directory, zip_directory

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(UTC)


class BackupService:
    def __init__(self, settings: AppSettings) -> None:
        self._settings = settings

    def _index_path(self) -> Path:
        return self._settings.resolved_backups_dir() / ".ark-backups-index.json"

    def _load_index(self) -> list[BackupMetadata]:
        p = self._index_path()
        if not p.is_file():
            return []
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            items = raw.get("backups", [])
            return [BackupMetadata.model_validate(x) for x in items]
        except (OSError, json.JSONDecodeError, ValueError) as e:
            logger.warning("Could not read backup index: %s", e)
            return []

    def _save_index(self, items: list[BackupMetadata]) -> None:
        p = self._index_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        data = {"backups": [m.model_dump(mode="json") for m in items]}
        p.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def create_local_backup(self, *, note: str | None) -> BackupMetadata:
        world = self._settings.resolved_world_live()
        if not world.is_dir():
            raise ArkManagerError(f"Local world not found: {world}")
        backup_dir = self._settings.resolved_backups_dir()
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = _utc_now().strftime("%Y%m%dT%H%M%SZ")
        bid = f"{stamp}_{uuid.uuid4().hex[:8]}"
        if self._settings.backup.compression != "zip":
            raise ArkManagerError("Only zip compression is implemented for backups.")
        dest = backup_dir / f"{bid}.zip"
        size = zip_directory(world, dest)
        meta = BackupMetadata(backup_id=bid, path=dest, note=note, size_bytes=size)
        items = self._load_index()
        items.append(meta)
        items.sort(key=lambda m: m.created_at)
        max_n = self._settings.backup.local_retention_count
        while len(items) > max_n:
            old = items.pop(0)
            try:
                old.path.unlink(missing_ok=True)
            except OSError as e:
                logger.warning("Could not delete old backup %s: %s", old.path, e)
        self._save_index(items)
        return meta

    def list_backups(self) -> list[BackupMetadata]:
        return sorted(self._load_index(), key=lambda m: m.created_at, reverse=True)

    def restore_backup(self, backup_id: str) -> None:
        items = self._load_index()
        match = next((m for m in items if m.backup_id == backup_id), None)
        if match is None:
            # allow restore from orphan zip on disk
            cand = self._settings.resolved_backups_dir() / f"{backup_id}.zip"
            if not cand.is_file():
                raise ArkManagerError(f"Unknown backup id: {backup_id}")
            path = cand
        else:
            path = match.path
        world = self._settings.resolved_world_local()
        if world.exists():
            raise ArkManagerError(
                "Local world directory already exists; move it aside before restore.",
                hint=f"Rename or delete {world} after taking a manual copy.",
            )
        world.parent.mkdir(parents=True, exist_ok=True)
        unzip_to_directory(path, world)
        logger.info("Restored backup %s -> %s", backup_id, world)
