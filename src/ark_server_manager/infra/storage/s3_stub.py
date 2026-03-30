"""S3-oriented storage stub: interface contract and placeholder implementation.

See docs/storage-backends.md for how a full AWS SDK implementation would plug in.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ark_server_manager.domain.errors import StorageError


class S3StorageStub:
    """Prototype backend: validates config; operations raise until implemented."""

    def __init__(self, *, bucket: str, prefix: str = "") -> None:
        if not bucket:
            raise StorageError(
                "S3 backend requires a non-empty bucket name.",
                hint="Set ARK_STORAGE__S3_BUCKET.",
            )
        self._bucket = bucket
        self._prefix = prefix.strip("/")

    def remote_root(self) -> Path:
        """S3 has no local root; return a synthetic path for logging/display only."""
        return Path(f"s3://{self._bucket}/{self._prefix}")

    def exists(self, relative_path: str) -> bool:
        _ = relative_path
        raise StorageError(
            "S3 backend is not implemented yet.",
            hint="Use storage.backend=local_folder or implement S3Storage.",
        )

    def is_reachable(self) -> bool:
        return False

    def read_bytes(self, relative_path: str) -> bytes:
        _ = relative_path
        raise StorageError(
            "S3 backend is not implemented yet.",
            hint="Use storage.backend=local_folder or implement S3Storage.",
        )

    def write_bytes(self, relative_path: str, data: bytes) -> None:
        _ = (relative_path, data)
        raise StorageError("S3 backend is not implemented yet.")

    def delete(self, relative_path: str) -> None:
        _ = relative_path
        raise StorageError("S3 backend is not implemented yet.")

    def ensure_dir(self, relative_path: str) -> None:
        _ = relative_path
        raise StorageError("S3 backend is not implemented yet.")

    def list_children(self, relative_path: str) -> list[str]:
        _ = relative_path
        raise StorageError("S3 backend is not implemented yet.")

    def copy_tree_to_local(self, remote_subdir: str, local_dir: Path) -> None:
        _ = (remote_subdir, local_dir)
        raise StorageError("S3 backend is not implemented yet.")

    def copy_tree_to_remote(self, local_dir: Path, remote_subdir: str) -> None:
        _ = (local_dir, remote_subdir)
        raise StorageError("S3 backend is not implemented yet.")

    def connection_hint(self) -> dict[str, Any]:
        return {
            "bucket": self._bucket,
            "prefix": self._prefix,
            "sdk": "boto3.client('s3') suggested",
            "keys": "Use environment/IAM roles; never commit secrets.",
        }
