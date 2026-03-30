"""Application-specific exceptions."""


class ArkManagerError(Exception):
    """Base error for recoverable or fatal manager failures."""

    def __init__(self, message: str, *, hint: str | None = None) -> None:
        super().__init__(message)
        self.hint = hint


class ConfigurationError(ArkManagerError):
    """Invalid or missing configuration."""


class StorageError(ArkManagerError):
    """Storage backend operation failed."""


class LockError(ArkManagerError):
    """Lock acquisition, validation, or release failed."""


class LockHeldError(LockError):
    """Another host holds a valid remote lock."""


class ProcessError(ArkManagerError):
    """Server process lifecycle or IPC failed."""


class IntegrityError(ArkManagerError):
    """World state failed basic integrity checks."""
