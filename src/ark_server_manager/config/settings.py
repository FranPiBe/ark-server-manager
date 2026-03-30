"""Central application settings (pydantic-settings + optional YAML via custom source)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, SecretStr, ValidationInfo, field_validator, model_validator
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
)
from pydantic_settings.sources.providers.yaml import YamlConfigSettingsSource


class PathsConfig(BaseModel):
    """Resolved local paths under data_dir."""

    data_dir: Path = Field(default=Path("./data"))
    world_runtime_path: Path | None = Field(
        default=None,
        description=(
            "ARK map save directory (e.g. .../Saved/SavedArks/TheIsland_WP). "
            "When set, pull deploys remote data here; stop/push copy from here into data/world. "
            "Unset if the server uses data/world directly (e.g. symlink)."
        ),
    )


class StorageConfig(BaseModel):
    backend: Literal["local_folder", "google_drive", "s3"] = "local_folder"
    shared_root: Path | None = None
    s3_bucket: str | None = None
    s3_prefix: str = ""
    google_drive_folder_id: str | None = None
    google_drive_credentials_path: Path | None = None
    google_drive_token_path: Path | None = None


class LockConfig(BaseModel):
    filename: str = ".ark-lock.json"
    stale_after_seconds: int = Field(default=7200, ge=60)


class RconConfig(BaseModel):
    """Source/Valve-style RCON (TCP), same wire format ARK and mcrcon use."""

    enabled: bool = False
    host: str = "127.0.0.1"
    port: int = Field(default=27020, ge=1, le=65535)
    password: SecretStr = Field(default=SecretStr(""))
    timeout_seconds: float = Field(
        default=45.0,
        ge=0.5,
        le=600.0,
        description="Default per-read socket timeout for RCON (ListPlayers, etc.).",
    )
    save_timeout_seconds: float | None = Field(
        default=None,
        ge=0.5,
        le=600.0,
        description=(
            "Longer socket read timeout when running the save command via `arkctl rcon` only. "
            "`arkctl save` does not wait for saveworld output (ARK may block RCON until done)."
        ),
    )
    save_command: str = "saveworld"


class ServerRatesConfig(BaseModel):
    """Optional multipliers merged into the map URL (first non-flag ``start_args`` entry).

    Omitted fields are not injected. Values apply on next ``arkctl start`` (restart required).
    Names match ASE/ASA map URL options (same keys as ``GameUserSettings.ini`` ``[ServerSettings]``).
    """

    xp_multiplier: float | None = Field(default=None, gt=0)
    taming_speed_multiplier: float | None = Field(default=None, gt=0)
    harvest_amount_multiplier: float | None = Field(default=None, gt=0)
    harvest_health_multiplier: float | None = Field(default=None, gt=0)
    player_harvesting_damage_multiplier: float | None = Field(default=None, gt=0)
    difficulty_offset: float | None = Field(
        default=None,
        ge=0.01,
        le=1.0,
        description="DifficultyOffset in official range (higher max may need INI).",
    )
    dino_count_multiplier: float | None = Field(default=None, gt=0)
    day_time_speed_scale: float | None = Field(default=None, gt=0)
    night_time_speed_scale: float | None = Field(default=None, gt=0)
    craft_speed_multiplier: float | None = Field(default=None, gt=0)
    mating_interval_multiplier: float | None = Field(default=None, gt=0)
    baby_mature_speed_multiplier: float | None = Field(default=None, gt=0)
    baby_cuddle_interval_multiplier: float | None = Field(default=None, gt=0)

    def url_option_updates(self) -> dict[str, float]:
        """Map URL keys (e.g. ``XPMultiplier``) for non-None fields."""
        pairs: list[tuple[str, float | None]] = [
            ("XPMultiplier", self.xp_multiplier),
            ("TamingSpeedMultiplier", self.taming_speed_multiplier),
            ("HarvestAmountMultiplier", self.harvest_amount_multiplier),
            ("HarvestHealthMultiplier", self.harvest_health_multiplier),
            ("PlayerHarvestingDamageMultiplier", self.player_harvesting_damage_multiplier),
            ("DifficultyOffset", self.difficulty_offset),
            ("DinoCountMultiplier", self.dino_count_multiplier),
            ("DayTimeSpeedScale", self.day_time_speed_scale),
            ("NightTimeSpeedScale", self.night_time_speed_scale),
            ("CraftSpeedMultiplier", self.craft_speed_multiplier),
            ("MatingIntervalMultiplier", self.mating_interval_multiplier),
            ("BabyMatureSpeedMultiplier", self.baby_mature_speed_multiplier),
            ("BabyCuddleIntervalMultiplier", self.baby_cuddle_interval_multiplier),
        ]
        return {k: v for k, v in pairs if v is not None}


class ServerConfig(BaseModel):
    executable: Path = Path("ShooterGameServer.exe")
    start_args: list[str] = Field(default_factory=list)
    working_directory: Path | None = None
    use_stdin_save: bool = False
    stdin_save_command: str = "saveworld"
    rcon: RconConfig = Field(default_factory=RconConfig)
    rates: ServerRatesConfig = Field(default_factory=ServerRatesConfig)


class SyncConfig(BaseModel):
    manifest_name: str = ".ark-world-manifest.json"
    world_remote_subdir: str = "world"
    session_local_filename: str = ".ark-session.json"


class RetryConfig(BaseModel):
    max_attempts: int = Field(default=3, ge=1)
    backoff_seconds: float = Field(default=1.0, ge=0.0)


class BackupConfig(BaseModel):
    local_subdir: str = "backups"
    local_retention_count: int = Field(default=20, ge=1)
    compression: Literal["zip", "none"] = "zip"


class CheckpointConfig(BaseModel):
    remote_subdir: str = "checkpoints"
    compression: Literal["zip", "none"] = "zip"


class IntegrityConfig(BaseModel):
    min_files_warning: int = Field(default=10, ge=0)


class LoggingConfig(BaseModel):
    level: str = "INFO"
    file_max_bytes: int = Field(default=10_485_760, ge=4096)
    file_backup_count: int = Field(default=5, ge=0)


def _optional_yaml_path() -> Path | None:
    raw = os.environ.get("ARK_YAML_CONFIG", "").strip()
    candidates = [Path(raw) if raw else None, Path("arkctl.yaml")]
    for p in candidates:
        if p is None:
            continue
        path = p.expanduser()
        if path.is_file():
            return path.resolve()
    return None


class AppSettings(BaseSettings):
    """Settings: defaults < YAML (optional) < .env < environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="ARK_",
        env_nested_delimiter="__",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "ark-server-manager"
    environment: Literal["development", "staging", "production"] = "development"
    host_alias: str | None = Field(
        default=None,
        description="Stable name shown in locks and manifests; defaults to hostname if unset.",
    )

    paths: PathsConfig = Field(default_factory=PathsConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    lock: LockConfig = Field(default_factory=LockConfig)
    server: ServerConfig = Field(default_factory=ServerConfig)
    sync: SyncConfig = Field(default_factory=SyncConfig)
    retry: RetryConfig = Field(default_factory=RetryConfig)
    backup: BackupConfig = Field(default_factory=BackupConfig)
    checkpoint: CheckpointConfig = Field(default_factory=CheckpointConfig)
    integrity: IntegrityConfig = Field(default_factory=IntegrityConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)

    @model_validator(mode="before")
    @classmethod
    def _merge_data_dir_from_env_aliases(cls, data: Any) -> Any:
        """Support ARK_DATA_DIR (short form) and ARK_PATHS__DATA_DIR (nested pydantic env).

        If both are set, ``ARK_PATHS__DATA_DIR`` wins.
        """
        if not isinstance(data, dict):
            return data
        nested = os.environ.get("ARK_PATHS__DATA_DIR", "").strip()
        legacy = os.environ.get("ARK_DATA_DIR", "").strip()
        if not nested and not legacy:
            return data
        out = dict(data)
        paths_in = out.get("paths")
        base: dict[str, Any] = dict(paths_in) if isinstance(paths_in, dict) else {}
        if nested:
            base["data_dir"] = nested
        else:
            base["data_dir"] = legacy
        out["paths"] = base
        return out

    @field_validator("paths", "storage", "lock", "server", "sync", mode="before")
    @classmethod
    def _coerce_nested(cls, v: Any, info: ValidationInfo) -> Any:
        if v is None:
            out: dict[str, Any] = {}
        elif isinstance(v, dict):
            out = dict(v)
        else:
            return v
        if info.field_name == "server" and out.get("rates") is None:
            out["rates"] = {}
        return out

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # deep_update(current, accumulated): accumulated wins, so earlier tuple entries beat later
        # ones. Keep pydantic-settings default order, append YAML last (lowest priority).
        sources: list[PydanticBaseSettingsSource] = [
            init_settings,
            env_settings,
            dotenv_settings,
            file_secret_settings,
        ]
        yp = _optional_yaml_path()
        if yp is not None:
            sources.append(
                YamlConfigSettingsSource(
                    settings_cls,
                    yaml_file=yp,
                    deep_merge=True,
                )
            )
        return tuple(sources)

    def resolved_data_dir(self) -> Path:
        return self.paths.data_dir.expanduser().resolve()

    def resolved_world_local(self) -> Path:
        return self.resolved_data_dir() / "world"

    def resolved_world_runtime_path(self) -> Path | None:
        """Directory where ARK actually saves the map, if configured."""
        if self.paths.world_runtime_path is None:
            return None
        return self.paths.world_runtime_path.expanduser().resolve()

    def resolved_world_live(self) -> Path:
        """Directory to read for backups/checkpoints: runtime path if set, else staging."""
        rt = self.resolved_world_runtime_path()
        if rt is not None and rt.is_dir():
            return rt
        return self.resolved_world_local()

    def resolved_logs_dir(self) -> Path:
        return self.resolved_data_dir() / "logs"

    def resolved_backups_dir(self) -> Path:
        return self.resolved_data_dir() / self.backup.local_subdir

    def resolved_session_path(self) -> Path:
        return self.resolved_data_dir() / self.sync.session_local_filename

    def resolved_pid_path(self) -> Path:
        return self.resolved_data_dir() / ".ark-server.pid"


def load_settings(*, yaml_path: Path | None = None) -> AppSettings:
    """Load settings; optional YAML path sets ARK_YAML_CONFIG for this process."""
    if yaml_path is not None:
        os.environ["ARK_YAML_CONFIG"] = str(yaml_path.expanduser().resolve())
    return AppSettings()
