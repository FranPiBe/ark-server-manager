"""RCON read timeout selection (save vs general commands)."""

from __future__ import annotations

from pydantic import SecretStr

from ark_server_manager.config.settings import RconConfig
from ark_server_manager.infra.process.subprocess_server import _rcon_read_timeout_seconds


def test_save_timeout_used_only_for_matching_save_command() -> None:
    rcon = RconConfig(
        enabled=True,
        password=SecretStr("x"),
        timeout_seconds=45.0,
        save_timeout_seconds=600.0,
        save_command="saveworld",
    )
    assert _rcon_read_timeout_seconds(rcon, "saveworld") == 600.0
    assert _rcon_read_timeout_seconds(rcon, " SaveWorld ") == 600.0
    assert _rcon_read_timeout_seconds(rcon, "ListPlayers") == 45.0


def test_save_read_falls_back_when_save_timeout_unset() -> None:
    rcon = RconConfig(
        enabled=True,
        password=SecretStr("x"),
        timeout_seconds=90.0,
        save_timeout_seconds=None,
    )
    assert _rcon_read_timeout_seconds(rcon, "saveworld") == 90.0


def test_explicit_save_timeout_for_rcon_cli_save_command() -> None:
    rcon = RconConfig(
        enabled=True,
        password=SecretStr("x"),
        timeout_seconds=45.0,
        save_timeout_seconds=120.0,
    )
    assert _rcon_read_timeout_seconds(rcon, "saveworld") == 120.0
