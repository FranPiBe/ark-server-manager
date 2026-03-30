"""Start/stop orchestration."""

from __future__ import annotations

import logging
import socket
import uuid
from datetime import UTC, datetime

from ark_server_manager import __version__
from ark_server_manager.core.context import ApplicationContext
from ark_server_manager.core.doctor import validate_config_or_raise
from ark_server_manager.domain.errors import LockHeldError
from ark_server_manager.domain.models.lock import LockRecord
from ark_server_manager.services.sync_service import default_host_alias

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _alias(ctx: ApplicationContext) -> str:
    return ctx.settings.host_alias or default_host_alias(ctx.settings)


def start_session(ctx: ApplicationContext) -> None:
    validate_config_or_raise(ctx.settings)

    active = ctx.lock_manager.active_lock()
    if active is not None:
        raise LockHeldError(
            f"Remote lock held by {active.user_alias} on {active.hostname} "
            f"(session {active.session_id}).",
            hint="Run `arkctl lock-info` or `arkctl status`. If the host crashed, wait for "
            "stale timeout or use `arkctl force-unlock`.",
        )

    session_id = str(uuid.uuid4())
    alias = _alias(ctx)
    ctx.sync.pull(host_alias=alias, session_id=session_id, app_version=__version__)
    ctx.integrity.validate_local_world()

    record = LockRecord(
        user_alias=alias,
        hostname=socket.gethostname(),
        app_version=__version__,
        session_id=session_id,
        created_at=_utc_now(),
    )
    ctx.lock_manager.acquire(record)
    ctx.server.start()
    logger.info("Server start sequence complete (session %s).", session_id)


def stop_session(ctx: ApplicationContext, *, graceful_timeout_s: float = 60.0) -> None:
    validate_config_or_raise(ctx.settings)
    alias = _alias(ctx)
    if ctx.server.is_running():
        try:
            ctx.server.request_save_world()
        except Exception as e:  # noqa: BLE001
            logger.warning("Save on stop skipped: %s", e)
    ctx.server.stop(graceful_timeout_s=graceful_timeout_s)
    ctx.sync.ingest_runtime_to_staging()
    try:
        ctx.backup.create_local_backup(note="auto-on-stop")
    except Exception as e:  # noqa: BLE001
        logger.warning("Exit backup skipped: %s", e)
    try:
        ctx.sync.push(host_alias=alias, ingest_from_runtime=False)
    finally:
        ctx.lock_manager.release()
    logger.info("Server stop sequence complete.")
