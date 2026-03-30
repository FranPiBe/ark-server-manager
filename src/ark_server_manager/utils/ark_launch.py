"""Parse and build ARK dedicated server launch arguments (map URL, etc.)."""

from __future__ import annotations

import re
from typing import Sequence

from ark_server_manager.config.settings import ServerConfig


def rcon_port_in_start_args(start_args: list[str]) -> int | None:
    """Return RCONPort from launch args if present (e.g. ``...?RCONPort=27020``)."""
    if not start_args:
        return None
    blob = " ".join(str(a) for a in start_args)
    m = re.search(r"RCONPort\s*=\s*(\d+)", blob, flags=re.IGNORECASE)
    if not m:
        return None
    return int(m.group(1))


def _format_option_value(value: float) -> str:
    if value == int(value):
        return str(int(value))
    return str(value)


def merge_ark_map_url_options(map_arg: str, updates: dict[str, float]) -> str:
    """Merge ``Key=Value`` pairs into an ARK map URL (segments separated by ``?``).

    Existing keys in the URL are overwritten. Bare flags without ``=`` (e.g. ``listen``)
    are preserved in order before ``key=value`` segments.
    """
    if not updates:
        return map_arg
    parts = map_arg.split("?")
    base = parts[0]
    tail = parts[1:] if len(parts) > 1 else []

    bare: list[str] = []
    kv_order: list[str] = []
    kv: dict[str, str] = {}
    for seg in tail:
        seg = seg.strip()
        if not seg:
            continue
        if "=" in seg:
            k, _, v = seg.partition("=")
            k, v = k.strip(), v.strip()
            if k not in kv:
                kv_order.append(k)
            kv[k] = v
        else:
            bare.append(seg)

    for k, v in updates.items():
        vk = k.strip()
        if vk not in kv:
            kv_order.append(vk)
        kv[vk] = _format_option_value(v)

    kv_segments = [f"{k}={kv[k]}" for k in kv_order]
    merged_tail = bare + kv_segments
    if not merged_tail:
        return base
    return f"{base}?{'?'.join(merged_tail)}"


def mod_csv_from_start_args(start_args: Sequence[str]) -> str | None:
    """Return comma-separated Workshop ids from a ``-mods=a,b`` argument, if present."""
    for raw in start_args:
        s = str(raw).strip()
        if s.lower().startswith("-mods="):
            return s.split("=", 1)[1].strip() or None
    return None


def first_map_start_arg_index(start_args: Sequence[str]) -> int | None:
    """Index of the map URL fragment: first entry that does not start with ``-``."""
    for i, raw in enumerate(start_args):
        s = str(raw).strip()
        if s and not s.startswith("-"):
            return i
    return None


def build_effective_start_args(server: ServerConfig) -> list[str]:
    """Return ``start_args`` with ``server.rates`` merged into the map URL, if applicable."""
    args = [str(a) for a in server.start_args]
    updates = server.rates.url_option_updates()
    if not updates:
        return args
    idx = first_map_start_arg_index(args)
    if idx is None:
        return args
    args[idx] = merge_ark_map_url_options(args[idx], updates)
    return args
