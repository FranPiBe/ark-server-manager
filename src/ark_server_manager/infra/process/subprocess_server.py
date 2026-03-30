"""Configurable dedicated server process (subprocess + optional stdin save)."""

from __future__ import annotations

import contextlib
import logging
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import IO, Any

from ark_server_manager.config.settings import AppSettings, RconConfig
from ark_server_manager.domain.errors import ProcessError
from ark_server_manager.infra.process.util import process_alive
from ark_server_manager.infra.rcon.source_rcon import RconError, execute_rcon
from ark_server_manager.utils.ark_launch import build_effective_start_args
from ark_server_manager.utils.gameusersettings_mods import sync_active_mods_from_start_args


def _rcon_read_timeout_seconds(rcon: RconConfig, command: str) -> float:
    """Use save_timeout_seconds when the command matches configured save_command."""
    if rcon.save_timeout_seconds is None:
        return rcon.timeout_seconds
    if command.strip().casefold() == (rcon.save_command or "saveworld").strip().casefold():
        return rcon.save_timeout_seconds
    return rcon.timeout_seconds


logger = logging.getLogger(__name__)


class SubprocessServerProcess:
    """Starts/stops the ARK executable; optional stdin-based save command."""

    def __init__(self, settings: AppSettings) -> None:
        self._settings = settings
        self._popen: subprocess.Popen[str] | None = None

    def _pid_file(self) -> Path:
        return self._settings.resolved_pid_path()

    def _read_pid(self) -> int | None:
        path = self._pid_file()
        if not path.is_file():
            return None
        try:
            return int(path.read_text(encoding="utf-8").strip())
        except ValueError:
            return None

    def _write_pid(self, pid: int) -> None:
        path = self._pid_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(pid), encoding="utf-8")

    def _clear_pid(self) -> None:
        path = self._pid_file()
        path.unlink(missing_ok=True)

    def start(self) -> None:
        if self.is_running():
            raise ProcessError("Server process already running (PID file / subprocess).")
        exe = self._settings.server.executable.expanduser()
        if not exe.is_file():
            raise ProcessError(
                f"Server executable not found: {exe}",
                hint="Set ARK_SERVER__EXECUTABLE to your ShooterGameServer.exe path.",
            )
        eff = build_effective_start_args(self._settings.server)
        cwd = self._settings.server.working_directory
        cwd_path = cwd.expanduser().resolve() if cwd else exe.parent
        try:
            sync_active_mods_from_start_args(cwd_path, eff)
        except OSError as e:
            logger.warning("Could not sync ActiveMods in GameUserSettings.ini: %s", e)
        args = [str(exe), *eff]
        stdin: int | IO[Any] = subprocess.DEVNULL
        if self._settings.server.use_stdin_save:
            stdin = subprocess.PIPE

        creationflags = 0
        if sys.platform == "win32":
            creationflags = subprocess.CREATE_NEW_PROCESS_GROUP

        logger.info("Starting server: %s", " ".join(args))
        try:
            self._popen = subprocess.Popen(
                args,
                cwd=str(cwd_path),
                stdin=stdin,
                stdout=None,
                stderr=None,
                text=True,
                creationflags=creationflags,
            )
        except OSError as e:
            raise ProcessError(f"Failed to start server: {e}") from e
        self._write_pid(self._popen.pid)

    def is_running(self) -> bool:
        if self._popen is not None and self._popen.poll() is None:
            return True
        pid = self._read_pid()
        if pid is None:
            return False
        alive = process_alive(pid)
        if not alive:
            self._clear_pid()
        return alive

    def stop(self, *, graceful_timeout_s: float) -> None:
        pid = self._read_pid()
        if self._popen is not None and self._popen.poll() is None:
            self._popen.terminate()
            try:
                self._popen.wait(timeout=graceful_timeout_s)
            except subprocess.TimeoutExpired:
                self._popen.kill()
            self._popen = None
            self._clear_pid()
            return
        if pid is None:
            logger.info("No PID file; nothing to stop.")
            return
        logger.info("Stopping server PID %s", pid)
        if sys.platform == "win32":
            subprocess.run(
                ["taskkill", "/PID", str(pid), "/T", "/F"],
                check=False,
                capture_output=True,
                text=True,
                timeout=int(graceful_timeout_s) + 5,
            )
        else:
            with contextlib.suppress(ProcessLookupError):
                os.kill(pid, signal.SIGTERM)
            deadline = time.monotonic() + graceful_timeout_s
            while time.monotonic() < deadline and process_alive(pid):
                time.sleep(0.5)
            if process_alive(pid):
                with contextlib.suppress(ProcessLookupError):
                    os.kill(pid, signal.SIGKILL)
        self._clear_pid()

    def request_save_world(self) -> None:
        rcon = self._settings.server.rcon
        if rcon.enabled:
            pw = rcon.password.get_secret_value()
            if not pw.strip():
                raise ProcessError(
                    "RCON is enabled but the password is empty.",
                    hint="Set ARK_SERVER__RCON__PASSWORD to the same value as your server's "
                    "ServerAdminPassword (and ensure ?RCONEnabled=True / RCONPort in args or INI).",
                )
            cmd = (rcon.save_command or "saveworld").strip()
            host = (rcon.host or "127.0.0.1").strip() or "127.0.0.1"
            try:
                # Fire-and-forget saveworld (ARK can block RCON until save finishes).
                # Connect + auth only use timeout_seconds.
                execute_rcon(
                    host=host,
                    port=rcon.port,
                    password=pw,
                    command=cmd,
                    timeout_s=rcon.timeout_seconds,
                    wait_for_command_response=False,
                )
            except RconError as e:
                raise ProcessError(
                    f"RCON save failed: {e}",
                    hint="Verify ARK_SERVER__RCON__HOST/PORT, TCP reachability, firewall, and that "
                    "the dedicated server was started with RCON enabled.",
                ) from e
            logger.info("RCON save command sent (save may still be running on the server).")
            return

        if not self._settings.server.use_stdin_save:
            raise ProcessError(
                "No remote save method configured.",
                hint="Enable RCON: ARK_SERVER__RCON__ENABLED=true and ARK_SERVER__RCON__PASSWORD, "
                "or use stdin: ARK_SERVER__USE_STDIN_SAVE=true with a server started via arkctl.",
            )
        if self._popen is None or self._popen.stdin is None:
            raise ProcessError(
                "Server stdin is not available (process not started in this arkctl run?).",
                hint="Use RCON for saves when the server runs outside this CLI session: "
                "ARK_SERVER__RCON__ENABLED=true.",
            )
        cmd = (self._settings.server.stdin_save_command or "saveworld").strip() + "\n"
        try:
            self._popen.stdin.write(cmd)
            self._popen.stdin.flush()
        except BrokenPipeError as e:
            raise ProcessError("Could not send save command (broken pipe).") from e

    def rcon_exec(self, command: str) -> str:
        """Run a single admin console command via RCON."""
        rcon = self._settings.server.rcon
        if not rcon.enabled:
            raise ProcessError(
                "RCON is not enabled.",
                hint="Set ARK_SERVER__RCON__ENABLED=true and ARK_SERVER__RCON__PASSWORD.",
            )
        pw = rcon.password.get_secret_value()
        if not pw.strip():
            raise ProcessError(
                "RCON password is empty.",
                hint="Set ARK_SERVER__RCON__PASSWORD.",
            )
        host = (rcon.host or "127.0.0.1").strip() or "127.0.0.1"
        try:
            return execute_rcon(
                host=host,
                port=rcon.port,
                password=pw,
                command=command.strip(),
                timeout_s=_rcon_read_timeout_seconds(rcon, command),
            )
        except RconError as e:
            raise ProcessError(
                f"RCON command failed: {e}",
                hint="Check host, port, password, and that RCON is enabled on the server.",
            ) from e

    def send_raw(self, payload: str) -> None:
        if self._popen is None or self._popen.stdin is None:
            raise ProcessError("stdin not enabled or process not started.")
        try:
            self._popen.stdin.write(payload if payload.endswith("\n") else payload + "\n")
            self._popen.stdin.flush()
        except BrokenPipeError as e:
            raise ProcessError("Could not send raw payload.") from e
