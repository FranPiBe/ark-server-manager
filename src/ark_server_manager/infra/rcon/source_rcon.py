"""Source RCON protocol (Valve) over TCP — compatible with ARK dedicated server RCON."""

from __future__ import annotations

import contextlib
import errno
import socket
import struct
import time

SERVERDATA_RESPONSE_VALUE = 0
SERVERDATA_AUTH_RESPONSE = 2
SERVERDATA_EXECCOMMAND = 2
SERVERDATA_AUTH = 3

# mcrcon uses this id for every packet; ARK dedicated servers typically echo it on responses.
_MCRCON_REQUEST_ID = 0xBADC0DE

# Size field excludes itself; still cap to avoid allocating unbounded buffers.
_MAX_PACKET = 4 * 1024 * 1024

# ARK may spam SERVERDATA_RESPONSE_VALUE chunks (e.g. "Keep Alive") without a terminal empty packet.
_MAX_RESPONSE_CHUNKS = 512


class RconError(Exception):
    """Failed to complete an RCON exchange (transport, auth, or malformed packet)."""


def _is_connection_refused(err: OSError) -> bool:
    if isinstance(err, ConnectionRefusedError):
        return True
    if err.errno == errno.ECONNREFUSED:
        return True
    # Windows: [WinError 10061] WSAECONNREFUSED
    return getattr(err, "winerror", None) == 10061


def _is_socket_timeout(err: BaseException) -> bool:
    if isinstance(err, TimeoutError):
        return True
    if isinstance(err, OSError):
        if getattr(err, "winerror", None) == 10060:  # WSAETIMEDOUT
            return True
        if err.errno in (errno.ETIMEDOUT, errno.EWOULDBLOCK):
            return True
    return "timed out" in str(err).lower()


def _encode_packet(request_id: int, cmd_type: int, body: str) -> bytes:
    if "\x00" in body:
        raise RconError("Command or payload must not contain NUL bytes")
    payload = struct.pack("<ii", request_id, cmd_type) + body.encode("utf-8") + b"\x00\x00"
    return struct.pack("<i", len(payload)) + payload


def _recv_exact(sock: socket.socket, n: int) -> bytes:
    chunks: list[bytes] = []
    remaining = n
    while remaining > 0:
        try:
            chunk = sock.recv(remaining)
        except (TimeoutError, OSError) as e:
            # Windows may surface socket timeouts as OSError (e.g. WSAETIMEDOUT) in edge cases.
            if isinstance(e, OSError) and not _is_socket_timeout(e):
                raise
            raise RconError(
                f"RCON socket timed out while reading ({n} bytes expected). "
                "Slow admin commands (e.g. saveworld) may still be running—increase "
                "ARK_SERVER__RCON__SAVE_TIMEOUT_SECONDS for saves only, or "
                "ARK_SERVER__RCON__TIMEOUT_SECONDS for all RCON reads (each up to 600s)."
            ) from e
        if not chunk:
            raise RconError(f"Connection closed while reading ({n} bytes expected)")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def _parse_packet_body(data: bytes) -> tuple[int, int, str]:
    if len(data) < 10:
        raise RconError("RCON packet too short")
    request_id, cmd_type = struct.unpack("<ii", data[:8])
    rest = data[8:]
    try:
        z = rest.index(b"\x00")
    except ValueError as e:
        raise RconError("RCON packet missing body terminator") from e
    tail = rest[z + 1 :]
    if not tail.startswith(b"\x00"):
        raise RconError("RCON packet missing trailing terminator")
    body_raw = rest[:z]
    return request_id, cmd_type, body_raw.decode("utf-8", errors="replace")


def _read_packet(sock: socket.socket) -> tuple[int, int, str]:
    (size,) = struct.unpack("<i", _recv_exact(sock, 4))
    if size < 10 or size > _MAX_PACKET:
        raise RconError(f"Invalid RCON packet size: {size}")
    return _parse_packet_body(_recv_exact(sock, size))


def _apply_socket_deadline(sock: socket.socket, deadline: float) -> None:
    """Shrink per-read timeout so the whole RCON exchange cannot exceed *deadline*."""
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise RconError("RCON timed out (overall deadline).")
    sock.settimeout(remaining)


def _authenticate(sock: socket.socket, password: str, deadline: float) -> None:
    req_id = _MCRCON_REQUEST_ID
    sock.sendall(_encode_packet(req_id, SERVERDATA_AUTH, password))
    while True:
        _apply_socket_deadline(sock, deadline)
        rid, typ, _body = _read_packet(sock)
        if typ == SERVERDATA_AUTH_RESPONSE:
            if rid == -1:
                raise RconError("Authentication failed (password mismatch?)")
            # Same wire value as SERVERDATA_EXECCOMMAND (2); mcrcon treats any id != -1 as OK.
            return


def _send_exec_packet(sock: socket.socket, command: str) -> None:
    sock.sendall(_encode_packet(_MCRCON_REQUEST_ID, SERVERDATA_EXECCOMMAND, command.strip()))


def _read_exec_responses(sock: socket.socket, deadline: float) -> str:
    parts: list[str] = []
    non_empty_chunks = 0
    while non_empty_chunks < _MAX_RESPONSE_CHUNKS:
        try:
            _apply_socket_deadline(sock, deadline)
            _rid, typ, body = _read_packet(sock)
        except RconError as e:
            err = str(e).lower()
            if parts and (
                "closed" in err
                or "timed out" in err
                or "deadline" in err
                or "bytes expected" in err
            ):
                return "".join(parts)
            raise
        if typ == SERVERDATA_AUTH_RESPONSE:
            continue
        if typ != SERVERDATA_RESPONSE_VALUE:
            continue
        # ARK/Source sometimes use a response id that does not match the client packet id; if we
        # only accepted rid == 0xBADC0DE | 0, we would spin until socket timeout with empty parts.
        if body == "":
            break
        parts.append(body)
        non_empty_chunks += 1
    return "".join(parts)


def execute_rcon(
    *,
    host: str,
    port: int,
    password: str,
    command: str,
    timeout_s: float,
    connect_timeout_s: float | None = None,
    wait_for_command_response: bool = True,
) -> str:
    """Connect, authenticate, run one command, return combined response text.

    If ``wait_for_command_response`` is False, the command is sent with ``sendall`` and the
    socket is closed without reading output. Use for ``saveworld``-style calls where ARK may
    block the RCON thread until the save finishes, which can exceed any reasonable socket timeout.
    """
    password = password.strip()
    if not password:
        raise RconError("RCON password is empty")
    if not command.strip():
        raise RconError("RCON command is empty")
    connect_t = (
        connect_timeout_s if connect_timeout_s is not None else min(30.0, max(timeout_s, 0.5))
    )
    try:
        sock = socket.create_connection((host, port), timeout=connect_t)
    except OSError as e:
        msg = f"Could not connect to {host}:{port}: {e}"
        if _is_connection_refused(e):
            msg += (
                " Nothing is listening (server stopped, wrong RCON port, or map still loading)."
            )
        raise RconError(msg) from e
    try:
        op_deadline = time.monotonic() + timeout_s
        sock.settimeout(timeout_s)
        with contextlib.suppress(OSError):
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        _authenticate(sock, password, op_deadline)
        cmd = command.strip()
        _send_exec_packet(sock, cmd)
        if not wait_for_command_response:
            return ""
        return _read_exec_responses(sock, op_deadline)
    finally:
        with contextlib.suppress(OSError):
            sock.shutdown(socket.SHUT_RDWR)
        sock.close()
