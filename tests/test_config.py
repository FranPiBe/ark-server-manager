from __future__ import annotations

from pathlib import Path

import pytest

from ark_server_manager.config.settings import AppSettings
from ark_server_manager.core.doctor import validate_config_or_raise
from ark_server_manager.domain.errors import ConfigurationError


def test_settings_nested_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    d = tmp_path / "d"
    d.mkdir()
    monkeypatch.setenv("ARK_PATHS__DATA_DIR", str(d))
    s = AppSettings()
    assert s.resolved_data_dir() == d.resolve()


def test_settings_ark_data_dir_legacy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ARK_PATHS__DATA_DIR", raising=False)
    d = tmp_path / "legacy"
    d.mkdir()
    monkeypatch.setenv("ARK_DATA_DIR", str(d))
    s = AppSettings()
    assert s.resolved_data_dir() == d.resolve()


def test_settings_data_dir_nested_wins_over_legacy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    d_nested = tmp_path / "nested"
    d_legacy = tmp_path / "legacy"
    d_nested.mkdir()
    d_legacy.mkdir()
    monkeypatch.setenv("ARK_DATA_DIR", str(d_legacy))
    monkeypatch.setenv("ARK_PATHS__DATA_DIR", str(d_nested))
    s = AppSettings()
    assert s.resolved_data_dir() == d_nested.resolve()


def test_yaml_merges_app_name(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ARK_APP_NAME", raising=False)
    y = tmp_path / "c.yaml"
    y.write_text("app_name: from-yaml\n", encoding="utf-8")
    monkeypatch.setenv("ARK_YAML_CONFIG", str(y))
    s = AppSettings()
    assert s.app_name == "from-yaml"


def test_validate_google_drive_requires_folder_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ARK_STORAGE__GOOGLE_DRIVE_FOLDER_ID", raising=False)
    s = AppSettings.model_validate({"storage": {"backend": "google_drive"}})
    with pytest.raises(ConfigurationError, match="google_drive_folder_id"):
        validate_config_or_raise(s)


def test_env_overrides_yaml(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    y = tmp_path / "c.yaml"
    y.write_text("app_name: from-yaml\n", encoding="utf-8")
    monkeypatch.setenv("ARK_YAML_CONFIG", str(y))
    monkeypatch.setenv("ARK_APP_NAME", "from-env")
    s = AppSettings()
    assert s.app_name == "from-env"
