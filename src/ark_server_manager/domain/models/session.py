"""Local session metadata (current run, last host hints)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field


def _utc_now() -> datetime:
    return datetime.now(UTC)


class SessionMetadata(BaseModel):
    """Tracks the current or last local session for status and auditing."""

    session_id: str
    started_at: datetime = Field(default_factory=_utc_now)
    last_host_alias: str | None = None
    last_sync_pull_at: datetime | None = None
    last_sync_push_at: datetime | None = None
    last_checkpoint_id: str | None = None
    app_version: str = ""
    extra: dict[str, Any] = Field(default_factory=dict)
