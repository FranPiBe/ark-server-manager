"""Checkpoint metadata (recoverable snapshot, separate from main remote world)."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, Field


def _utc_now() -> datetime:
    return datetime.now(UTC)


class CheckpointMetadata(BaseModel):
    """Remote checkpoint entry; artifact lives under checkpoints/ on storage."""

    checkpoint_id: str
    created_at: datetime = Field(default_factory=_utc_now)
    remote_relative_path: str
    note: str | None = None
    source_session_id: str | None = None
    size_bytes: int = 0
