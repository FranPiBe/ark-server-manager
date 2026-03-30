"""Basic world folder integrity checks."""

from __future__ import annotations

import logging

from ark_server_manager.config.settings import AppSettings
from ark_server_manager.domain.errors import IntegrityError
from ark_server_manager.utils.fsops import count_files_and_bytes

logger = logging.getLogger(__name__)


class IntegrityService:
    def __init__(self, settings: AppSettings) -> None:
        self._settings = settings

    def validate_local_world(self) -> tuple[int, int]:
        world = self._settings.resolved_world_local()
        if world.exists() and not world.is_dir():
            raise IntegrityError(f"World path is not a directory: {world}")
        n, b = count_files_and_bytes(world)
        warn_at = self._settings.integrity.min_files_warning
        if n < warn_at:
            logger.warning(
                "World has few files (%s) — threshold %s. Empty or incomplete sync?",
                n,
                warn_at,
            )
        return n, b
