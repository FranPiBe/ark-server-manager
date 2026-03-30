from __future__ import annotations

from ark_server_manager.config.settings import ServerConfig, ServerRatesConfig
from ark_server_manager.utils.ark_launch import (
    build_effective_start_args,
    first_map_start_arg_index,
    merge_ark_map_url_options,
    mod_csv_from_start_args,
    rcon_port_in_start_args,
)


def test_merge_ark_map_url_options_appends_and_overwrites() -> None:
    base = "TheIsland?listen?SessionName=Test?XPMultiplier=1"
    got = merge_ark_map_url_options(base, {"XPMultiplier": 2.0, "TamingSpeedMultiplier": 3.0})
    assert "XPMultiplier=2" in got
    assert got.count("XPMultiplier") == 1
    assert "TamingSpeedMultiplier=3" in got
    assert "?listen?" in got


def test_merge_ark_map_url_options_no_query_yet() -> None:
    got = merge_ark_map_url_options("TheIsland_WP", {"XPMultiplier": 1.5})
    assert got == "TheIsland_WP?XPMultiplier=1.5"


def test_first_map_start_arg_index() -> None:
    assert first_map_start_arg_index(["TheIsland?listen", "-server"]) == 0
    assert first_map_start_arg_index(["-server", "TheIsland"]) == 1
    assert first_map_start_arg_index(["-server", "-log"]) is None
    assert first_map_start_arg_index([]) is None


def test_build_effective_start_args() -> None:
    server = ServerConfig(
        start_args=["Map?listen?SessionName=S", "-server"],
        rates=ServerRatesConfig(xp_multiplier=2, harvest_amount_multiplier=1.5),
    )
    eff = build_effective_start_args(server)
    assert eff[0].startswith("Map?")
    assert "XPMultiplier=2" in eff[0]
    assert "HarvestAmountMultiplier=1.5" in eff[0]
    assert eff[1] == "-server"


def test_rcon_port_in_start_args() -> None:
    assert rcon_port_in_start_args(["X?RCONPort=27020"]) == 27020
    assert rcon_port_in_start_args(["-server"]) is None


def test_mod_csv_from_start_args() -> None:
    assert (
        mod_csv_from_start_args(["Map?listen", "-server", "-mods=1,2,3"])
        == "1,2,3"
    )
    assert mod_csv_from_start_args(["-MODS=99"]) == "99"
    assert mod_csv_from_start_args(["-server"]) is None
