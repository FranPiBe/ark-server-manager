from __future__ import annotations

from ark_server_manager.utils.gameusersettings_mods import sync_active_mods_line


def test_sync_active_mods_inserts_under_server_settings() -> None:
    raw = "[Other]\nX=1\n\n[ServerSettings]\nShowMap=True\n\n[SessionSettings]\n"
    new, changed = sync_active_mods_line(raw, "111,222")
    assert changed
    assert "ActiveMods=111,222" in new
    assert "\n[ServerSettings]\nActiveMods=111,222\nShowMap=True\n" in new


def test_sync_active_mods_replaces_existing() -> None:
    raw = "[ServerSettings]\nActiveMods=1,2\nFoo=1\n"
    new, changed = sync_active_mods_line(raw, "9")
    assert changed
    assert "ActiveMods=9" in new
    assert "ActiveMods=1" not in new
