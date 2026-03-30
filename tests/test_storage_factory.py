from __future__ import annotations

from pathlib import Path

import pytest

from ark_server_manager.config.settings import AppSettings
from ark_server_manager.infra.storage.drive_storage import GoogleDriveStorage
from ark_server_manager.infra.storage.factory import create_storage_backend
from ark_server_manager.infra.storage.unconfigured import UnconfiguredStorage


def test_drive_unconfigured_if_no_folder_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    s = AppSettings.model_validate({"storage": {"backend": "google_drive"}})
    st = create_storage_backend(s)
    assert isinstance(st, UnconfiguredStorage)


def test_google_drive_factory_builds_backend(tmp_path: Path) -> None:
    data = tmp_path / "data"
    data.mkdir()
    cred = tmp_path / "credentials.json"
    cred.write_text("{}", encoding="utf-8")
    s = AppSettings.model_validate(
        {
            "paths": {"data_dir": data},
            "storage": {
                "backend": "google_drive",
                "google_drive_folder_id": "folderIdExample",
                "google_drive_credentials_path": cred,
            },
        }
    )
    st = create_storage_backend(s)
    assert isinstance(st, GoogleDriveStorage)
