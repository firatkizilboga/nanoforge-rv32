"""Exercise the actual firmware parser against packets from the host helper."""
import binascii
import ctypes
from pathlib import Path
import random
import shutil
import struct
import subprocess
import tempfile
import unittest

from tools.desktop_protocol import KEY, MOUSE, PING, RELEASE, encode, key_bytes, mouse_packet
from tools.package_gui_boot import check_desktop_config
from tools.boot_images import check_flat_gui

ROOT = Path(__file__).resolve().parents[1]


class Parser(ctypes.Structure):
    _fields_ = [("bytes", ctypes.c_uint8 * 68), ("used", ctypes.c_size_t),
                ("escaped", ctypes.c_uint), ("discard", ctypes.c_uint),
                ("started", ctypes.c_uint), ("rejected", ctypes.c_uint)]


CALLBACK = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_uint8,
                          ctypes.POINTER(ctypes.c_uint8), ctypes.c_size_t)


@unittest.skipUnless(shutil.which("cc"), "Native C compiler needed")
class DesktopProtocolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="chip-input-test-")
        cls.addClassCleanup(cls.temporary.cleanup)
        library = Path(cls.temporary.name) / "protocol.so"
        subprocess.run([shutil.which("cc"), "-shared", "-fPIC", "-std=c99",
                        "-Wall", "-Wextra", "-Werror",
                        str(ROOT / "software/nuttx-apps/desktop/input_protocol.c"),
                        "-o", str(library)], check=True, capture_output=True)
        cls.lib = ctypes.CDLL(str(library))
        cls.lib.chip_input_feed.argtypes = [ctypes.POINTER(Parser), ctypes.c_uint8,
                                            CALLBACK, ctypes.c_void_p]
        cls.lib.chip_input_crc.argtypes = [ctypes.c_char_p, ctypes.c_size_t]
        cls.lib.chip_input_crc.restype = ctypes.c_uint16

    def setUp(self):
        self.parser = Parser()
        self.events = []
        self.callback = CALLBACK(lambda _, kind, data, n:
                                 self.events.append((kind, bytes(data[:n]))))

    def feed(self, frame):
        for byte in frame:
            self.lib.chip_input_feed(ctypes.byref(self.parser), byte, self.callback, None)

    def raw_frame(self, body):
        body += struct.pack(">H", binascii.crc_hqx(body, 0))
        return b"\xc0" + body.replace(b"\xdb", b"\xdb\xdd").replace(b"\xc0", b"\xdb\xdc") + b"\xc0"

    def test_crc_standard_check_vector(self):
        self.assertEqual(self.lib.chip_input_crc(b"123456789", 9), 0x31C3)

    def test_keyboard_controls_and_slip_escape_roundtrip(self):
        for data in (b"hello\r", b"\x1b[D", b"\xc0\xdb", bytes(range(32))):
            self.feed(encode(KEY, data))
            self.assertEqual(self.events[-1], (KEY, data))

    def test_mouse_buttons_and_screen_boundaries(self):
        for x, y, buttons in ((0, 0, 0), (639, 479, 7), (320, 240, 1)):
            self.feed(mouse_packet(x, y, buttons))
            self.assertEqual(self.events[-1], (MOUSE, struct.pack("<HHB", x, y, buttons)))
        for args in ((640, 0, 0), (0, 480, 0), (0, 0, 8)):
            with self.assertRaises(ValueError):
                mouse_packet(*args)

    def test_ping_release_and_back_to_back_frames(self):
        self.feed(encode(PING) + encode(RELEASE) + encode(KEY, b"x"))
        self.assertEqual(self.events, [(PING, b""), (RELEASE, b""), (KEY, b"x")])

    def test_checksum_corruption_is_rejected(self):
        packet = bytearray(encode(KEY, b"hello"))
        packet[4] ^= 1
        self.feed(packet)
        self.assertEqual(self.events, [])
        self.assertEqual(self.parser.rejected, 1)

    def test_unframed_console_noise_is_not_keyboard_input(self):
        self.feed(b"hello\rserialboot\n")
        self.assertEqual(self.events, [])
        self.feed(encode(KEY, b"x"))
        self.assertEqual(self.events, [(KEY, b"x")])

    def test_overflow_and_invalid_escape_recover_at_delimiter(self):
        self.feed(b"\xc0" + b"X" * 1000 + b"\xc0")
        self.feed(b"\xc0\xdbx\xc0")
        self.feed(b"\xc0\xdb\xc0")
        self.feed(encode(PING))
        self.assertEqual(self.events, [(PING, b"")])
        self.assertEqual(self.parser.rejected, 3)

    def test_unknown_types_bad_lengths_and_invalid_mouse_rejected(self):
        bodies = (b"\x02\x04", b"\x01\x7f", b"\x01\x01", b"\x01\x03x",
                  b"\x01\x02" + struct.pack("<HHB", 640, 0, 0),
                  b"\x01\x02" + struct.pack("<HHB", 0, 0, 8))
        for body in bodies:
            self.feed(self.raw_frame(body))
        self.assertEqual(self.events, [])
        self.assertEqual(self.parser.rejected, len(bodies))

    def test_fragmented_and_repeated_random_valid_frames(self):
        rng = random.Random(21)
        for _ in range(500):
            data = bytes(rng.randrange(256) for _ in range(rng.randrange(1, 33)))
            self.feed(encode(KEY, data))  # Firmware is fed one byte at a time.
            self.assertEqual(self.events[-1], (KEY, data))
        self.assertEqual(self.parser.rejected, 0)


class DesktopConfigTests(unittest.TestCase):
    def test_actual_desktop_config(self):
        config = ROOT / "build/nuttx-desktop-tangnano20k/.config"
        if not config.exists():
            self.skipTest("Desktop not built")
        check_desktop_config(config.read_text().splitlines())

    def test_desktop_builtins_and_memory(self):
        image = ROOT / "build/nuttx-desktop-tangnano20k/nuttx"
        if not image.exists():
            self.skipTest("Desktop not built")
        self.assertGreater(check_flat_gui(image, desktop=True)["flat_heap_available_bytes"],
                           4 * 1024 * 1024)

    def test_competing_uart_keyboard_reader_rejected(self):
        config = (ROOT / "boards/tangnano20k/configs/nxwm/defconfig").read_text().splitlines()
        config.append("CONFIG_NXWM_KEYBOARD=y")
        with self.assertRaisesRegex(ValueError, "Conflicting desktop input"):
            check_desktop_config(config)

    def test_disabled_nxterm_input_rejected(self):
        config = (ROOT / "boards/tangnano20k/configs/nxwm/defconfig").read_text().splitlines()
        config.remove("CONFIG_NXTERM_NXKBDIN=y")
        with self.assertRaisesRegex(ValueError, "NXTERM_NXKBDIN"):
            check_desktop_config(config)

    def test_text_cursor_ab_configurations(self):
        config = (ROOT / "boards/tangnano20k/configs/nxwm/defconfig").read_text().splitlines()
        config = [line for line in config if not line.startswith("CONFIG_NXTERM_CURSORCHAR=")]
        for cursor in (0, 95):
            check_desktop_config(config + [f"CONFIG_NXTERM_CURSORCHAR={cursor}"])
        with self.assertRaisesRegex(ValueError, "text cursor"):
            check_desktop_config(config + ["CONFIG_NXTERM_CURSORCHAR=137"])

    def test_key_mapping(self):
        self.assertEqual(key_bytes("c", "", True), b"\x03")
        self.assertEqual(key_bytes("d", "", True), b"\x04")
        self.assertEqual(key_bytes("Left"), b"\x1b[D")
        self.assertEqual(key_bytes("Return"), b"\r")
        self.assertEqual(key_bytes("BackSpace"), b"\x08")
        self.assertEqual(key_bytes("A", "A"), b"A")
        self.assertEqual(key_bytes("idotless", "ı"), b"")
        self.assertEqual(key_bytes("Meta_L"), b"")
