"""Remote lock record schema."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


def _utc_now() -> datetime:
    return datetime.now(UTC)


class LockRecord(BaseModel):
    """Metadata stored in the remote lock file (best-effort mutual exclusion)."""

    model_config = ConfigDict(frozen=False)

    user_alias: str = Field(..., description="Human-friendly host identifier")
    hostname: str
    created_at: datetime = Field(default_factory=_utc_now)
    app_version: str
    session_id: str
    extra: dict[str, Any] = Field(default_factory=dict)
