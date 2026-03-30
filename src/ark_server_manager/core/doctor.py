"""Environment and configuration validation for `arkctl doctor`."""

from __future__ import annotations

import shutil
import sys
from dataclasses import dataclass, field
from typing import Any

from ark_server_manager import __version__
from ark_server_manager.config.settings import AppSettings
from ark_server_manager.domain.errors import ConfigurationError
from ark_server_manager.utils.ark_launch import (
    first_map_start_arg_index,
    rcon_port_in_start_args,
)


@dataclass
class DoctorReport:
    ok: bool = True
    lines: list[str] = field(default_factory=list)

    def add(self, level: str, msg: str) -> None:
        self.lines.append(f"[{level}] {msg}")
        if level == "ERROR":
            self.ok = False


def run_doctor(settings: AppSettings, storage: Any) -> DoctorReport:
    report = DoctorReport()
    report.add("INFO", f"Python {sys.version.split()[0]}")
    report.add("INFO", f"ark-server-manager {__version__}")

    try:
        data_dir = settings.resolved_data_dir()
        data_dir.mkdir(parents=True, exist_ok=True)
        report.add("INFO", f"data_dir writable: {data_dir}")
    except OSError as e:
        report.add("ERROR", f"data_dir not usable: {e}")

    exe = settings.server.executable.expanduser()
    if exe.is_file():
        report.add("INFO", f"Server executable found: {exe}")
    else:
        report.add("WARN", f"Server executable missing (expected at {exe})")

    if settings.storage.backend == "local_folder":
        root = settings.storage.shared_root
        if root is None:
            report.add("ERROR", "storage.shared_root is not set.")
        else:
            p = root.expanduser()
            if p.exists() and p.is_dir():
                report.add("INFO", f"Shared root reachable: {p}")
            else:
                report.add("ERROR", f"Shared root missing or not a directory: {p}")
    elif settings.storage.backend == "google_drive":
        drive_root = (settings.storage.google_drive_folder_id or "").strip()
        if not drive_root:
            report.add("ERROR", "storage.google_drive_folder_id is not set.")
        else:
            report.add("INFO", f"Google Drive root folder id: {drive_root}")
    elif settings.storage.backend == "s3":
        report.add("WARN", "S3 backend is stub-only in this version.")

    try:
        if storage.is_reachable():
            report.add("INFO", "Storage backend reports reachable.")
        else:
            report.add("ERROR", "Storage backend is not reachable.")
    except Exception as e:  # noqa: BLE001 — surface unexpected backend errors
        report.add("ERROR", f"Storage reachability check failed: {e}")

    du = shutil.disk_usage(settings.resolved_data_dir())
    free_gib = du.free / (1024**3)
    report.add("INFO", f"Approx free disk at data_dir: {free_gib:.1f} GiB")

    wr = settings.resolved_world_runtime_path()
    if wr is not None:
        if wr.is_dir():
            report.add("INFO", f"world_runtime_path present: {wr}")
        else:
            report.add(
                "WARN",
                f"world_runtime_path set but not a directory (only ./data/world is synced): {wr}",
            )
    else:
        report.add(
            "INFO",
            "world_runtime_path unset — sync uses ./data/world; set "
            "ARK_PATHS__WORLD_RUNTIME_PATH if ARK saves under Saved/SavedArks/<map>.",
        )

    rates_opts = settings.server.rates.url_option_updates()
    if rates_opts and first_map_start_arg_index(settings.server.start_args) is None:
        report.add(
            "WARN",
            "server.rates is set but start_args has no map URL (first token should be "
            "e.g. TheIsland?listen?...). Rates will not be applied until the map line is first.",
        )
    elif rates_opts:
        report.add(
            "INFO",
            f"server.rates active: {len(rates_opts)} map URL option(s) merged on start.",
        )

    rc = settings.server.rcon
    if rc.enabled:
        if not rc.password.get_secret_value().strip():
            report.add(
                "WARN",
                "server.rcon.enabled but password is empty; `arkctl save` will fail.",
            )
        else:
            save_t = rc.save_timeout_seconds
            extra = f", `arkctl rcon` save read {save_t}s" if save_t is not None else ""
            report.add(
                "INFO",
                f"RCON enabled: {rc.host}:{rc.port} (timeout {rc.timeout_seconds}s{extra}).",
            )
            report.add(
                "INFO",
                "RCON is local TCP (not related to world/Drive sync). If commands fail, verify the "
                "running server's RCON port matches ARK_SERVER__RCON__PORT "
                "(see server console / log).",
            )
            url_port = rcon_port_in_start_args(settings.server.start_args)
            if url_port is not None and url_port != rc.port:
                report.add(
                    "WARN",
                    f"RCONPort={url_port} appears in ARK_SERVER__START_ARGS but "
                    f"ARK_SERVER__RCON__PORT is {rc.port}; `arkctl rcon` connects to {rc.port}. "
                    "World/sync settings do not change RCON — align the map URL and RCON port, "
                    "then restart the server (or match .env to however you actually launch ARK).",
                )
    elif settings.server.use_stdin_save:
        report.add(
            "INFO",
            "Save via stdin if this arkctl process started the server "
            "(ARK_SERVER__USE_STDIN_SAVE).",
        )
    else:
        report.add(
            "WARN",
            "`arkctl save` needs RCON or stdin save: set ARK_SERVER__RCON__ENABLED "
            "or ARK_SERVER__USE_STDIN_SAVE.",
        )

    return report


def validate_config_or_raise(settings: AppSettings) -> None:
    if settings.storage.backend == "local_folder" and settings.storage.shared_root is None:
        raise ConfigurationError(
            "storage.shared_root is required for local_folder backend.",
            hint="Set ARK_STORAGE__SHARED_ROOT in .env",
        )
    if settings.storage.backend == "google_drive" and not (
        settings.storage.google_drive_folder_id or ""
    ).strip():
        raise ConfigurationError(
            "storage.google_drive_folder_id is required for google_drive backend.",
            hint="Create a folder in Drive, copy its id from the URL, set "
            "ARK_STORAGE__GOOGLE_DRIVE_FOLDER_ID.",
        )
