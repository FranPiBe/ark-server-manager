from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from ark_server_manager.cli.main import app


def test_cli_help() -> None:
    runner = CliRunner()
    r = runner.invoke(app, ["--help"])
    assert r.exit_code == 0
    assert "arkctl" in r.stdout


def test_cli_version() -> None:
    runner = CliRunner()
    r = runner.invoke(app, ["--version"])
    assert r.exit_code == 0
    assert r.stdout.strip()


def test_init_skips_bootstrap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()
    r = runner.invoke(app, ["init", "--path", str(tmp_path)])
    assert r.exit_code == 0
