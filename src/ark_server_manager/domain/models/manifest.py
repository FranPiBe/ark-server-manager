"""World sync manifest (remote)."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, Field


def _utc_now() -> datetime:
    return datetime.now(UTC)


class WorldManifest(BaseModel):
    """Describes last successful sync of the main world tree."""

    updated_at: datetime = Field(default_factory=_utc_now)
    source_host: str | None = None
    file_count: int = 0
    total_bytes: int = 0
    content_hash: str | None = Field(
        default=None,
        description="Optional aggregate hash; may be empty for folder backends.",
    )
    notes: str | None = None
