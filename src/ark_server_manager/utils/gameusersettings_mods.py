"""Keep GameUserSettings.ini [ServerSettings] ActiveMods in sync with ``-mods=`` launch args."""

from __future__ import annotations

import logging
import re
import sys
from pathlib import Path

from ark_server_manager.utils.ark_launch import mod_csv_from_start_args

logger = logging.getLogger(__name__)

_SERVER_SETTINGS_HEADER = "[ServerSettings]"
_ACTIVE_MODS_LINE = re.compile(r"^ActiveMods\s*=.*$", re.MULTILINE | re.IGNORECASE)


def gameusersettings_ini_path(ark_root: Path) -> Path:
    """``ark_root`` is the folder that contains ``ShooterGame`` (``ARK_SERVER__WORKING_DIRECTORY``)."""
    sub = "WindowsServer" if sys.platform == "win32" else "LinuxServer"
    return ark_root / "ShooterGame" / "Saved" / "Config" / sub / "GameUserSettings.ini"


def _inject_active_mods_into_section_body(section_body: str, mod_csv: str) -> tuple[str, bool]:
    """``section_body`` is the text after ``[ServerSettings]`` up to (but not including) the next ``[`` section."""
    new_line = f"ActiveMods={mod_csv}\n"
    if _ACTIVE_MODS_LINE.search(section_body):
        new_body = _ACTIVE_MODS_LINE.sub(new_line.rstrip("\n"), section_body, count=1)
        return new_body, new_body != section_body
    if section_body.startswith("\n"):
        new_body = "\n" + new_line + section_body[1:]
    else:
        new_body = new_line + section_body
    return new_body, True


def sync_active_mods_line(full_text: str, mod_csv: str) -> tuple[str, bool]:
    """Return updated INI text and whether it changed."""
    if _SERVER_SETTINGS_HEADER not in full_text:
        return full_text, False
    idx = full_text.index(_SERVER_SETTINGS_HEADER)
    after = idx + len(_SERVER_SETTINGS_HEADER)
    tail = full_text[after:]
    next_hdr = re.search(r"\n\[", tail)
    section_end = after + (next_hdr.start() if next_hdr else len(tail))
    section_body = full_text[after:section_end]
    new_body, changed = _inject_active_mods_into_section_body(section_body, mod_csv)
    if not changed:
        return full_text, False
    return full_text[:after] + new_body + full_text[section_end:], True


def sync_active_mods_from_start_args(ark_root: Path, effective_start_args: list[str]) -> None:
    """If ``-mods=`` is present, write matching ``ActiveMods=`` under ``[ServerSettings]``."""
    mod_csv = mod_csv_from_start_args(effective_start_args)
    if not mod_csv:
        return
    ini = gameusersettings_ini_path(ark_root.expanduser().resolve())
    if not ini.is_file():
        logger.warning(
            "GameUserSettings.ini not found (%s); skip ActiveMods sync until ARK creates it.",
            ini,
        )
        return
    raw = ini.read_text(encoding="utf-8", errors="replace")
    new_raw, changed = sync_active_mods_line(raw, mod_csv)
    if not changed:
        return
    ini.write_text(new_raw, encoding="utf-8")
    logger.info("Updated ActiveMods in %s (Steam browser / client mod list).", ini)
