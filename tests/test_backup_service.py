from __future__ import annotations

from pathlib import Path

from ark_server_manager.services.backup_service import BackupService


def test_backup_create_list_restore(settings, tmp_path: Path) -> None:
    world = settings.resolved_world_local()
    world.mkdir(parents=True)
    (world / "f.bin").write_bytes(b"data")
    svc = BackupService(settings)
    meta = svc.create_local_backup(note="t1")
    items = svc.list_backups()
    assert any(x.backup_id == meta.backup_id for x in items)
    import shutil

    shutil.rmtree(world)
    svc.restore_backup(meta.backup_id)
    assert (world / "f.bin").read_bytes() == b"data"
