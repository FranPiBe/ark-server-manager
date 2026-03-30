"""Checkpoints: versioned snapshots under remote checkpoints/ (does not replace main world)."""

from __future__ import annotations

import json
import logging
import tempfile
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ark_server_manager.config.settings import AppSettings
from ark_server_manager.domain.errors import ArkManagerError, ProcessError, StorageError
from ark_server_manager.domain.models.checkpoint import CheckpointMetadata
from ark_server_manager.infra.process.subprocess_server import SubprocessServerProcess
from ark_server_manager.utils.fsops import unzip_to_directory, zip_directory

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(UTC)


class CheckpointService:
    def __init__(
        self,
        settings: AppSettings,
        storage: Any,
        server: SubprocessServerProcess,
    ) -> None:
        self._settings = settings
        self._storage = storage
        self._server = server

    def _new_id(self) -> str:
        stamp = _utc_now().strftime("%Y%m%dT%H%M%SZ")
        return f"{stamp}_{uuid.uuid4().hex[:8]}"

    def create_checkpoint(self, *, note: str | None) -> CheckpointMetadata:
        if not self._storage.is_reachable():
            raise StorageError("Shared storage not reachable.")
        if self._server.is_running():
            try:
                self._server.request_save_world()
            except ProcessError as e:
                logger.warning("Save before checkpoint skipped: %s", e)
            time.sleep(3.0)
        world = self._settings.resolved_world_live()
        if not world.is_dir():
            raise ArkManagerError(f"Local world not found: {world}")
        if self._settings.checkpoint.compression != "zip":
            raise ArkManagerError("Only zip checkpoint compression is implemented.")
        cid = self._new_id()
        base = f"{self._settings.checkpoint.remote_subdir.rstrip('/')}/{cid}"
        self._storage.ensure_dir(base)
        with tempfile.TemporaryDirectory() as tmp:
            zpath = Path(tmp) / "world.zip"
            size = zip_directory(world, zpath)
            self._storage.write_bytes(f"{base}/world.zip", zpath.read_bytes())
        meta = CheckpointMetadata(
            checkpoint_id=cid,
            remote_relative_path=base,
            note=note,
            source_session_id=None,
            size_bytes=size,
        )
        raw = json.dumps(meta.model_dump(mode="json"), indent=2).encode("utf-8")
        self._storage.write_bytes(f"{base}/meta.json", raw)
        logger.info("Checkpoint created: %s", base)
        return meta

    def list_checkpoints(self) -> list[CheckpointMetadata]:
        root = self._settings.checkpoint.remote_subdir.rstrip("/")
        names = self._storage.list_children(root)
        out: list[CheckpointMetadata] = []
        for name in names:
            rel = f"{root}/{name}/meta.json"
            if not self._storage.exists(rel):
                continue
            try:
                data = json.loads(self._storage.read_bytes(rel).decode("utf-8"))
                out.append(CheckpointMetadata.model_validate(data))
            except (OSError, json.JSONDecodeError, ValueError) as e:
                logger.warning("Skipping bad checkpoint %s: %s", name, e)
        return sorted(out, key=lambda c: c.created_at, reverse=True)

    def restore_checkpoint(self, checkpoint_id: str) -> None:
        root = self._settings.checkpoint.remote_subdir.rstrip("/")
        base = f"{root}/{checkpoint_id}"
        zip_rel = f"{base}/world.zip"
        if not self._storage.exists(zip_rel):
            raise ArkManagerError(f"Checkpoint not found: {checkpoint_id}")
        data = self._storage.read_bytes(zip_rel)
        world = self._settings.resolved_world_local()
        if world.exists():
            raise ArkManagerError(
                "Local world exists; move it aside before restoring a checkpoint.",
                hint=f"Remove or rename {world}",
            )
        world.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            zpath = Path(tmp) / "world.zip"
            zpath.write_bytes(data)
            unzip_to_directory(zpath, world)
        logger.info("Restored checkpoint %s -> %s", checkpoint_id, world)
