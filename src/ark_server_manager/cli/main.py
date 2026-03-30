"""Typer CLI (`arkctl`)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Annotated, cast

import typer

from ark_server_manager import __version__
from ark_server_manager.config.settings import AppSettings
from ark_server_manager.core.context import ApplicationContext, build_context
from ark_server_manager.core.doctor import run_doctor
from ark_server_manager.core.lifecycle import start_session, stop_session
from ark_server_manager.domain.errors import (
    ArkManagerError,
    LockHeldError,
    ProcessError,
)
from ark_server_manager.infra.logging_config import setup_logging
from ark_server_manager.services.sync_service import default_host_alias
from ark_server_manager.utils.ark_launch import build_effective_start_args, first_map_start_arg_index

app = typer.Typer(
    name="arkctl",
    help="Portable ARK dedicated server manager — sync, lock, backups, checkpoints.",
    no_args_is_help=True,
)
sync_app = typer.Typer(help="Synchronize remote shared state.")
backup_app = typer.Typer(help="Local backups.")
checkpoint_app = typer.Typer(help="Remote checkpoints (versioned snapshots).")
logs_app = typer.Typer(help="Manager logs.")
app.add_typer(sync_app, name="sync")
app.add_typer(backup_app, name="backup")
app.add_typer(checkpoint_app, name="checkpoint")
app.add_typer(logs_app, name="logs")


def _version_flag(value: bool) -> None:
    if value:
        typer.echo(__version__)
        raise typer.Exit()


def _bootstrap(
    config: Path | None,
    verbose: bool,
) -> ApplicationContext:
    if config is not None:
        os.environ["ARK_YAML_CONFIG"] = str(config.expanduser().resolve())
    settings = AppSettings()
    level = "DEBUG" if verbose else settings.logging.level
    setup_logging(
        log_dir=settings.resolved_logs_dir(),
        level=level,
        max_bytes=settings.logging.file_max_bytes,
        backup_count=settings.logging.file_backup_count,
    )
    return build_context(settings)


@app.callback()
def cli_main(
    ctx: typer.Context,
    config: Annotated[
        Path | None,
        typer.Option("--config", help="YAML config path (sets ARK_YAML_CONFIG)."),
    ] = None,
    verbose: Annotated[bool, typer.Option("--verbose", "-v")] = False,
    _version: Annotated[
        bool,
        typer.Option(
            "--version",
            callback=_version_flag,
            is_eager=True,
            help="Print version and exit.",
        ),
    ] = False,
) -> None:
    """Global options apply to all subcommands."""
    _ = _version
    ctx.ensure_object(dict)
    if ctx.invoked_subcommand in (None, "init"):
        return
    ctx.obj["app"] = _bootstrap(config, verbose)


def _app(ctx: typer.Context) -> ApplicationContext:
    return cast(ApplicationContext, ctx.obj["app"])


@app.command("init")
def cmd_init(
    ctx: typer.Context,
    target: Annotated[
        Path | None,
        typer.Option("--path", help="Directory to initialize (default: cwd)."),
    ] = None,
) -> None:
    """Create local data layout and starter files."""
    _ = ctx
    root = (target or Path.cwd()).resolve()
    root.mkdir(parents=True, exist_ok=True)
    data = root / "data"
    data.mkdir(exist_ok=True)
    (data / "world").mkdir(exist_ok=True)
    (data / "logs").mkdir(exist_ok=True)
    (data / "backups").mkdir(exist_ok=True)
    starter = root / ".env.example"
    if not starter.exists():
        starter.write_text(
            "# See repository .env.example for full variable list.\n"
            "# Storage: ARK_STORAGE__BACKEND=local_folder + ARK_STORAGE__SHARED_ROOT=...\n"
            "#     or: google_drive + ARK_STORAGE__GOOGLE_DRIVE_FOLDER_ID=...\n"
            "ARK_SERVER__EXECUTABLE=C:/ARK/ShooterGame/Binaries/Win64/ShooterGameServer.exe\n",
            encoding="utf-8",
        )
    typer.echo(f"Initialized layout under {root}")
    typer.echo(
        "Copy .env.example to .env and configure storage (shared folder or Google Drive) "
        "and server paths."
    )


@app.command("doctor")
def cmd_doctor(ctx: typer.Context) -> None:
    """Validate environment, paths, storage, and disk space."""
    app_ctx = _app(ctx)
    report = run_doctor(app_ctx.settings, app_ctx.storage)
    for line in report.lines:
        typer.echo(line)
    if not report.ok:
        raise typer.Exit(code=1)


@app.command("start")
def cmd_start(ctx: typer.Context) -> None:
    """Pull remote world, take lock, and start the dedicated server."""
    app_ctx = _app(ctx)
    try:
        start_session(app_ctx)
    except LockHeldError as e:
        typer.secho(str(e), fg=typer.colors.RED, err=True)
        if e.hint:
            typer.secho(e.hint, fg=typer.colors.YELLOW, err=True)
        raise typer.Exit(code=2) from e
    except ArkManagerError as e:
        typer.secho(str(e), fg=typer.colors.RED, err=True)
        if e.hint:
            typer.secho(e.hint, fg=typer.colors.YELLOW, err=True)
        raise typer.Exit(code=1) from e
    typer.secho("Server start requested. Check game console / logs.", fg=typer.colors.GREEN)


@app.command("stop")
def cmd_stop(ctx: typer.Context) -> None:
    """Stop server, backup, push world, release lock."""
    app_ctx = _app(ctx)
    try:
        stop_session(app_ctx)
    except ArkManagerError as e:
        typer.secho(str(e), fg=typer.colors.RED, err=True)
        if e.hint:
            typer.secho(e.hint, fg=typer.colors.YELLOW, err=True)
        raise typer.Exit(code=1) from e
    typer.secho("Stop sequence complete.", fg=typer.colors.GREEN)


@app.command("save")
def cmd_save(ctx: typer.Context) -> None:
    """Request save without stopping (RCON recommended, or stdin if started via arkctl)."""
    app_ctx = _app(ctx)
    try:
        app_ctx.server.request_save_world()
    except ProcessError as e:
        typer.secho(str(e), fg=typer.colors.RED, err=True)
        if e.hint:
            typer.secho(e.hint, fg=typer.colors.YELLOW, err=True)
        raise typer.Exit(code=1) from e
    typer.secho("Save command sent.", fg=typer.colors.GREEN)


@app.command("rates")
def cmd_rates(ctx: typer.Context) -> None:
    """Show server rate multipliers from config (merged into the map URL when you start the server)."""
    app_ctx = _app(ctx)
    s = app_ctx.settings.server
    overrides = s.rates.url_option_updates()
    if not overrides:
        typer.echo("No server.rates set — add e.g. server.rates.xp_multiplier in YAML or ")
        typer.echo("ARK_SERVER__RATES__XP_MULTIPLIER in .env (restart required).")
        return
    typer.echo("Configured rates (ARK map URL keys):")
    for k in sorted(overrides):
        typer.echo(f"  {k}={overrides[k]}")
    eff = build_effective_start_args(s)
    idx = first_map_start_arg_index(s.start_args)
    if idx is None:
        typer.secho(
            "WARN: no map URL in start_args — rates are not merged until the map line is first.",
            fg=typer.colors.YELLOW,
        )
        return
    typer.echo("")
    typer.echo("Map argument after merge (effective on arkctl start):")
    typer.echo(eff[idx])


@app.command("rcon")
def cmd_rcon(
    ctx: typer.Context,
    command: Annotated[
        str,
        typer.Argument(help='Admin command (e.g. ListPlayers, saveworld).'),
    ],
) -> None:
    """Run one admin command via RCON (ARK_SERVER__RCON__*)."""
    app_ctx = _app(ctx)
    try:
        out = app_ctx.server.rcon_exec(command)
    except ProcessError as e:
        typer.secho(str(e), fg=typer.colors.RED, err=True)
        if e.hint:
            typer.secho(e.hint, fg=typer.colors.YELLOW, err=True)
        raise typer.Exit(code=1) from e
    text = (out or "").strip()
    if text:
        typer.echo(text)
    else:
        typer.secho("(no response text)", fg=typer.colors.YELLOW)


@checkpoint_app.command("create")
def cmd_checkpoint_create(
    ctx: typer.Context,
    note: Annotated[str | None, typer.Option("--note", help="Optional description.")] = None,
) -> None:
    """Save (best effort), zip local world, upload checkpoint to remote subfolder."""
    app_ctx = _app(ctx)
    try:
        meta = app_ctx.checkpoint.create_checkpoint(note=note)
    except ArkManagerError as e:
        typer.secho(str(e), fg=typer.colors.RED, err=True)
        if e.hint:
            typer.secho(e.hint, fg=typer.colors.YELLOW, err=True)
        raise typer.Exit(code=1) from e
    typer.secho(
        f"Checkpoint {meta.checkpoint_id} -> {meta.remote_relative_path}", fg=typer.colors.GREEN
    )


@checkpoint_app.command("list")
def cmd_checkpoint_list(ctx: typer.Context) -> None:
    """List remote checkpoints."""
    app_ctx = _app(ctx)
    for c in app_ctx.checkpoint.list_checkpoints():
        typer.echo(
            f"{c.checkpoint_id}  {c.created_at}  {c.size_bytes}b  {c.note or ''}",
        )


@checkpoint_app.command("restore")
def cmd_checkpoint_restore(
    ctx: typer.Context,
    checkpoint_id: Annotated[str, typer.Argument(help="Checkpoint id.")],
) -> None:
    """Restore a remote checkpoint into local ./data/world (world must not exist)."""
    app_ctx = _app(ctx)
    try:
        app_ctx.checkpoint.restore_checkpoint(checkpoint_id)
    except ArkManagerError as e:
        typer.secho(str(e), fg=typer.colors.RED, err=True)
        if e.hint:
            typer.secho(e.hint, fg=typer.colors.YELLOW, err=True)
        raise typer.Exit(code=1) from e
    app_ctx.sync.deploy_staging_to_runtime()
    typer.secho("Checkpoint restore complete.", fg=typer.colors.GREEN)


@app.command("status")
def cmd_status(ctx: typer.Context) -> None:
    """Show process, lock, sync, and config summary."""
    app_ctx = _app(ctx)
    s = app_ctx.settings
    typer.echo(f"app_version: {__version__}")
    typer.echo(f"environment: {s.environment}")
    typer.echo(f"backend: {s.storage.backend}")
    typer.echo(f"shared_root: {s.storage.shared_root}")
    typer.echo(f"data_dir: {s.resolved_data_dir()}")
    wr = s.resolved_world_runtime_path()
    typer.echo(f"world_staging: {s.resolved_world_local()}")
    typer.echo(f"world_runtime: {wr if wr is not None else '(unset — ARK must use ./data/world)'}")
    typer.echo(f"server_running: {app_ctx.server.is_running()}")
    typer.echo(f"rcon_enabled: {s.server.rcon.enabled}")
    lock = app_ctx.lock_manager.read_lock()
    active = app_ctx.lock_manager.active_lock()
    typer.echo(f"remote_lock_present: {lock is not None}")
    typer.echo(f"remote_lock_active: {active is not None}")
    if lock:
        typer.echo(f"lock_user: {lock.user_alias} @ {lock.hostname} session={lock.session_id}")
    manifest = app_ctx.manifest_store.load()
    if manifest:
        typer.echo(
            f"last_manifest: files={manifest.file_count} "
            f"bytes={manifest.total_bytes} at={manifest.updated_at}",
        )
    typer.echo(f"host_alias_default: {default_host_alias(s)}")


@app.command("lock-info")
def cmd_lock_info(ctx: typer.Context) -> None:
    """Print remote lock JSON if present."""
    app_ctx = _app(ctx)
    lock = app_ctx.lock_manager.read_lock()
    if lock is None:
        typer.echo("No lock file on remote storage.")
        return
    typer.echo(lock.model_dump_json(indent=2))


@app.command("force-unlock")
def cmd_force_unlock(
    ctx: typer.Context,
    yes: Annotated[bool, typer.Option("--yes", help="Skip confirmation.")] = False,
) -> None:
    """Remove remote lock (dangerous)."""
    app_ctx = _app(ctx)
    if not yes:
        typer.confirm("Delete remote lock file?", abort=True)
    app_ctx.lock_manager.force_release()
    typer.secho("Lock removed.", fg=typer.colors.YELLOW)


@sync_app.command("pull")
def cmd_sync_pull(ctx: typer.Context) -> None:
    """Pull remote world to local data dir without starting the server."""
    app_ctx = _app(ctx)
    session_id = "manual-pull"
    alias = app_ctx.settings.host_alias or default_host_alias(app_ctx.settings)
    app_ctx.sync.pull(host_alias=alias, session_id=session_id, app_version=__version__)
    typer.secho("Pull complete.", fg=typer.colors.GREEN)


@sync_app.command("push")
def cmd_sync_push(ctx: typer.Context) -> None:
    """Push local world to remote with manifest update."""
    app_ctx = _app(ctx)
    alias = app_ctx.settings.host_alias or default_host_alias(app_ctx.settings)
    try:
        app_ctx.sync.push(host_alias=alias)
    except ArkManagerError as e:
        typer.secho(str(e), fg=typer.colors.RED, err=True)
        if e.hint:
            typer.secho(e.hint, fg=typer.colors.YELLOW, err=True)
        raise typer.Exit(code=1) from e
    typer.secho("Push complete.", fg=typer.colors.GREEN)


@backup_app.command("create")
def cmd_backup_create(
    ctx: typer.Context,
    note: Annotated[str | None, typer.Option("--note")] = None,
) -> None:
    """Create a versioned local backup (zip)."""
    app_ctx = _app(ctx)
    meta = app_ctx.backup.create_local_backup(note=note)
    typer.secho(f"Backup {meta.backup_id} -> {meta.path}", fg=typer.colors.GREEN)


@backup_app.command("list")
def cmd_backup_list(ctx: typer.Context) -> None:
    """List known local backups."""
    app_ctx = _app(ctx)
    for b in app_ctx.backup.list_backups():
        typer.echo(f"{b.backup_id}  {b.created_at}  {b.size_bytes} bytes  {b.note or ''}")


@backup_app.command("restore")
def cmd_backup_restore(
    ctx: typer.Context,
    backup_id: Annotated[str, typer.Argument(help="Backup id (timestamp suffix).")],
) -> None:
    """Restore a backup into ./data/world (world must not exist)."""
    app_ctx = _app(ctx)
    try:
        app_ctx.backup.restore_backup(backup_id)
    except ArkManagerError as e:
        typer.secho(str(e), fg=typer.colors.RED, err=True)
        if e.hint:
            typer.secho(e.hint, fg=typer.colors.YELLOW, err=True)
        raise typer.Exit(code=1) from e
    app_ctx.sync.deploy_staging_to_runtime()
    typer.secho("Restore complete.", fg=typer.colors.GREEN)


@logs_app.command("tail")
def cmd_logs_tail(
    ctx: typer.Context,
    lines: Annotated[int, typer.Option("--lines", "-n", help="Last N lines.")] = 50,
) -> None:
    """Print recent manager log lines."""
    app_ctx = _app(ctx)
    log_file = app_ctx.settings.resolved_logs_dir() / "ark-manager.log"
    if not log_file.is_file():
        typer.echo("No log file yet.")
        return
    all_lines = log_file.read_text(encoding="utf-8", errors="replace").splitlines()
    for line in all_lines[-lines:]:
        typer.echo(line)


def run() -> None:
    """Programmatic entry (also used by setuptools script)."""
    app()


if __name__ == "__main__":
    run()
