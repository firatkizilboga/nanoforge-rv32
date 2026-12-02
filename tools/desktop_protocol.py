"""Nano desktop input transport. SLIP + version/type/payload + CRC-16/XMODEM.

Host-to-board input only; board-to-host remains diagnostic text. Network
multiplexing is deliberately not implemented by this initial input protocol.
"""
import binascii
import struct

WIDTH, HEIGHT = 640, 480
VERSION, KEY, MOUSE, RELEASE, PING = 1, 1, 2, 3, 4
READY = b"NANO-DESKTOP-READY"
ACK = b"NANO-INPUT-ACK v1"


def encode(kind, payload=b""):
    if kind == KEY:
        if not 1 <= len(payload) <= 32:
            raise ValueError("Keyboard packets contain 1..32 bytes")
    elif kind == MOUSE:
        if len(payload) != 5:
            raise ValueError("Mouse packets contain five bytes")
        x, y, buttons = struct.unpack("<HHB", payload)
        if not (x < WIDTH and y < HEIGHT and buttons <= 7):
            raise ValueError("Mouse coordinates/buttons outside desktop")
    elif kind not in (RELEASE, PING) or payload:
        raise ValueError("Unknown input packet or invalid length")
    body = bytes((VERSION, kind)) + payload
    body += struct.pack(">H", binascii.crc_hqx(body, 0))
    return b"\xc0" + body.replace(b"\xdb", b"\xdb\xdd").replace(b"\xc0", b"\xdb\xdc") + b"\xc0"


def mouse_packet(x, y, buttons):
    return encode(MOUSE, struct.pack("<HHB", x, y, buttons))


def key_bytes(keysym, character="", control=False):
    """ASCII/VT100 keys for NSH/MicroPython; not a Unicode keyboard protocol."""
    special = {"Return": b"\r", "KP_Enter": b"\r", "BackSpace": b"\x08",
               "Tab": b"\t", "Escape": b"\x1b", "Delete": b"\x1b[3~",
               "Up": b"\x1b[A", "Down": b"\x1b[B", "Right": b"\x1b[C",
               "Left": b"\x1b[D", "Home": b"\x1b[H", "End": b"\x1b[F"}
    if control and len(keysym) == 1 and "@" <= keysym.upper() <= "_":
        return bytes((ord(keysym.upper()) & 31,))
    if keysym in special:
        return special[keysym]
    if character and len(character) == 1 and 32 <= ord(character) < 127:
        return character.encode("ascii")
    return b""
