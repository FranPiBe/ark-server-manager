"""Local backup metadata."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, Field


def _utc_now() -> datetime:
    return datetime.now(UTC)


class BackupMetadata(BaseModel):
    """One versioned backup artifact on disk."""

    backup_id: str
    created_at: datetime = Field(default_factory=_utc_now)
    path: Path
    note: str | None = None
    size_bytes: int = 0
