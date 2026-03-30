from __future__ import annotations

import socket
import struct
import threading
from typing import Any

import pytest

from ark_server_manager.infra.rcon import source_rcon


def _packet(request_id: int, cmd_type: int, body: str) -> bytes:
    payload = struct.pack("<ii", request_id, cmd_type) + body.encode("utf-8") + b"\x00\x00"
    return struct.pack("<i", len(payload)) + payload


def test_encode_decode_roundtrip() -> None:
    raw = source_rcon._encode_packet(42, source_rcon.SERVERDATA_AUTH, "pw")  # noqa: SLF001
    assert raw.startswith(struct.pack("<i", len(raw) - 4))
    (size,) = struct.unpack("<i", raw[:4])
    rid, typ, body = source_rcon._parse_packet_body(raw[4 : 4 + size])  # noqa: SLF001
    assert rid == 42
    assert typ == source_rcon.SERVERDATA_AUTH
    assert body == "pw"


def test_execute_rcon_happy_path() -> None:
    received: list[bytes] = []

    def handle(conn: socket.socket) -> None:
        def send(p: bytes) -> None:
            conn.sendall(p)

        while True:
            hdr = conn.recv(4)
            if not hdr:
                break
            (sz,) = struct.unpack("<i", hdr)
            _ = conn.recv(sz) if sz else b""
            rid = source_rcon._MCRCON_REQUEST_ID  # noqa: SLF001
            if not received:
                received.append(b"auth")
                send(_packet(rid, source_rcon.SERVERDATA_AUTH_RESPONSE, ""))
            elif len(received) == 1:
                received.append(b"exec")
                send(_packet(rid, source_rcon.SERVERDATA_RESPONSE_VALUE, "ok"))
                send(_packet(rid, source_rcon.SERVERDATA_RESPONSE_VALUE, ""))
            else:
                break
        conn.close()

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port = srv.getsockname()[1]

    def run() -> None:
        c, _ = srv.accept()
        try:
            handle(c)
        finally:
            c.close()

    th = threading.Thread(target=run, daemon=True)
    th.start()
    try:
        out = source_rcon.execute_rcon(
            host="127.0.0.1",
            port=port,
            password="secret",
            command="saveworld",
            timeout_s=5.0,
        )
        assert out == "ok"
        assert received == [b"auth", b"exec"]
    finally:
        srv.close()


def test_execute_rcon_auth_response_id_zero_ark_style() -> None:
    """ARK may ACK auth with request id 0 instead of echoing 0xBADC0DE; mcrcon accepts any id != -1."""

    def handle(conn: socket.socket) -> None:
        rid_client = source_rcon._MCRCON_REQUEST_ID  # noqa: SLF001
        hdr = conn.recv(4)
        if not hdr:
            return
        (sz,) = struct.unpack("<i", hdr)
        conn.recv(sz)
        conn.sendall(_packet(0, source_rcon.SERVERDATA_AUTH_RESPONSE, ""))
        hdr2 = conn.recv(4)
        if not hdr2:
            return
        (sz2,) = struct.unpack("<i", hdr2)
        conn.recv(sz2)
        conn.sendall(_packet(rid_client, source_rcon.SERVERDATA_RESPONSE_VALUE, "ok"))
        conn.sendall(_packet(rid_client, source_rcon.SERVERDATA_RESPONSE_VALUE, ""))
        conn.close()

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port = srv.getsockname()[1]

    def run() -> None:
        c, _ = srv.accept()
        try:
            handle(c)
        finally:
            c.close()

    th = threading.Thread(target=run, daemon=True)
    th.start()
    try:
        out = source_rcon.execute_rcon(
            host="127.0.0.1",
            port=port,
            password="secret",
            command="ListPlayers",
            timeout_s=5.0,
        )
        assert out == "ok"
    finally:
        srv.close()


def test_execute_rcon_single_body_packet_then_close() -> None:
    """ARK-style: one RESPONSE_VALUE with body, then TCP FIN (no empty terminator)."""

    def handle(conn: socket.socket) -> None:
        rid = source_rcon._MCRCON_REQUEST_ID  # noqa: SLF001
        hdr = conn.recv(4)
        if not hdr:
            return
        (sz,) = struct.unpack("<i", hdr)
        conn.recv(sz)
        conn.sendall(_packet(rid, source_rcon.SERVERDATA_AUTH_RESPONSE, ""))
        hdr2 = conn.recv(4)
        if not hdr2:
            return
        (sz2,) = struct.unpack("<i", hdr2)
        conn.recv(sz2)
        conn.sendall(_packet(rid, source_rcon.SERVERDATA_RESPONSE_VALUE, "done"))
        conn.close()

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port = srv.getsockname()[1]

    def run() -> None:
        c, _ = srv.accept()
        try:
            handle(c)
        finally:
            c.close()

    th = threading.Thread(target=run, daemon=True)
    th.start()
    try:
        out = source_rcon.execute_rcon(
            host="127.0.0.1",
            port=port,
            password="x",
            command="ListPlayers",
            timeout_s=5.0,
        )
        assert out == "done"
    finally:
        srv.close()


def test_execute_rcon_no_wait_sends_exec_without_reading_response() -> None:
    """Internal save path: auth, send command, close — ARK may never reply before save completes."""

    def handle(conn: socket.socket) -> None:
        rid = source_rcon._MCRCON_REQUEST_ID  # noqa: SLF001
        hdr = conn.recv(4)
        if not hdr:
            return
        (sz,) = struct.unpack("<i", hdr)
        conn.recv(sz)
        conn.sendall(_packet(rid, source_rcon.SERVERDATA_AUTH_RESPONSE, ""))
        hdr2 = conn.recv(4)
        if not hdr2:
            return
        (sz2,) = struct.unpack("<i", hdr2)
        conn.recv(sz2)
        # Client closes; no response packets read on client side.

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port = srv.getsockname()[1]

    def run() -> None:
        c, _ = srv.accept()
        try:
            handle(c)
        finally:
            c.close()

    th = threading.Thread(target=run, daemon=True)
    th.start()
    try:
        out = source_rcon.execute_rcon(
            host="127.0.0.1",
            port=port,
            password="pw",
            command="saveworld",
            timeout_s=5.0,
            wait_for_command_response=False,
        )
        assert out == ""
    finally:
        srv.close()


def test_empty_password_raises() -> None:
    with pytest.raises(source_rcon.RconError, match="password"):
        source_rcon.execute_rcon(
            host="127.0.0.1",
            port=1,
            password="",
            command="x",
            timeout_s=1.0,
        )


def test_settings_rcon_nested(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> None:
    monkeypatch.chdir(tmp_path)
    from ark_server_manager.config.settings import AppSettings

    monkeypatch.setenv("ARK_SERVER__RCON__ENABLED", "true")
    monkeypatch.setenv("ARK_SERVER__RCON__PORT", "32330")
    monkeypatch.setenv("ARK_SERVER__RCON__PASSWORD", "abc")
    s = AppSettings()
    assert s.server.rcon.enabled is True
    assert s.server.rcon.port == 32330
    assert s.server.rcon.password.get_secret_value() == "abc"
