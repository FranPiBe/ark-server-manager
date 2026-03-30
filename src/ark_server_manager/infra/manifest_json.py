"""World manifest persistence on remote storage."""

from __future__ import annotations

import json
import logging
from typing import Any

from ark_server_manager.domain.models.manifest import WorldManifest

logger = logging.getLogger(__name__)


class JsonWorldManifestStore:
    def __init__(self, storage: Any, relative_path: str) -> None:
        self._storage = storage
        self._path = relative_path

    def load(self) -> WorldManifest | None:
        if not self._storage.exists(self._path):
            return None
        try:
            raw = self._storage.read_bytes(self._path).decode("utf-8")
            data = json.loads(raw)
            return WorldManifest.model_validate(data)
        except (OSError, json.JSONDecodeError, ValueError) as e:
            logger.warning("Invalid manifest: %s", e)
            return None

    def save(self, manifest: WorldManifest) -> None:
        raw = json.dumps(manifest.model_dump(mode="json"), indent=2).encode("utf-8")
        self._storage.write_bytes(self._path, raw)
