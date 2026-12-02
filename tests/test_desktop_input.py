"""Test laptop event routing without opening a GUI or physical serial port."""
import types
import unittest
from unittest.mock import patch

from tools.desktop_input import InputWindow
from tools.desktop_protocol import ACK, KEY, RELEASE, PING, encode, mouse_packet


class Port:
    def __init__(self):
        self.written = []
        self.incoming = b""

    def write(self, data):
        self.written.append(data)
        return len(data)

    def read(self, count):
        data, self.incoming = self.incoming, b""
        return data


class Surface:
    def coords(self, *args):
        pass

    def focus_set(self):
        pass


class Root:
    def __init__(self, focus):
        self.focus = focus

    def focus_get(self):
        return self.focus

    def after(self, *args):
        pass


class DesktopInputTests(unittest.TestCase):
    def setUp(self):
        self.window = InputWindow.__new__(InputWindow)
        self.window.port = Port()
        self.window.pad = Surface()
        self.window.root = Root(self.window.pad)
        self.window.dot = 1
        self.window.status = types.SimpleNamespace(set=lambda _: None)
        self.window.buttons = 0
        self.window.x, self.window.y = 320, 240
        self.window.ready = False
        self.window.closing = False
        self.window.pending_mouse = False
        self.window.received = b""
        self.window.next_ping = self.window.next_heartbeat = 0
        self.window.trace = False
        self.window.tx_bytes = self.window.rx_bytes = self.window.ping_count = 0

    def key(self, keysym="a", char="a", state=0):
        return types.SimpleNamespace(keysym=keysym, char=char, state=state)

    def mouse(self, x=100, y=200):
        return types.SimpleNamespace(x=x, y=y)

    def test_keyboard_blocked_until_firmware_handshake(self):
        self.window.key(self.key())
        self.assertEqual(self.window.port.written, [])
        self.window.ready = True
        self.window.key(self.key())
        self.assertEqual(self.window.port.written, [encode(KEY, b"a")])

    def test_tick_sends_only_ping_before_ack(self):
        self.window.pending_mouse = True
        self.window.tick()
        self.assertEqual(self.window.port.written, [encode(PING)])

    def test_ack_can_arrive_in_fragments(self):
        self.window.next_ping = float("inf")
        with patch("sys.stdout"):
            self.window.port.incoming = ACK[:7]
            self.window.tick()
            self.assertFalse(self.window.ready)
            self.window.port.incoming = ACK[7:]
            self.window.tick()
        self.assertTrue(self.window.ready)
        self.assertEqual(self.window.rx_bytes, len(ACK))
        self.assertEqual(self.window.port.written, [encode(RELEASE)])

    def test_local_keyboard_is_not_counted_as_received_uart_data(self):
        self.window.ready = True
        self.window.key(self.key())
        self.assertEqual(self.window.rx_bytes, 0)

    def test_mouse_motion_coalesces_and_requires_focus(self):
        self.window.ready = True
        self.window.motion(self.mouse(1, 2))
        self.window.motion(self.mouse(30, 40))
        self.assertEqual(self.window.port.written, [])
        self.window.tick()
        self.assertEqual(self.window.port.written, [mouse_packet(30, 40, 0)])
        self.window.root.focus = None
        self.window.motion(self.mouse(50, 60))
        self.assertFalse(self.window.pending_mouse)

    def test_buttons_immediate_and_focus_loss_releases(self):
        self.window.ready = True
        self.window.button(self.mouse(123, 234), 1, True)
        self.window.release()
        self.assertEqual(self.window.buttons, 0)
        self.assertEqual(self.window.port.written,
                         [mouse_packet(123, 234, 1), encode(RELEASE)])

    def test_coordinate_clipping_and_right_button_release(self):
        self.window.ready = True
        self.window.button(self.mouse(999, -10), 2, True)
        self.window.button(self.mouse(999, -10), 2, False)
        self.assertEqual(self.window.port.written,
                         [mouse_packet(639, 0, 2), mouse_packet(639, 0, 0)])

    def test_held_button_keepalive(self):
        self.window.ready = True
        self.window.buttons = 1
        self.window.tick()
        self.assertEqual(self.window.port.written, [mouse_packet(320, 240, 1)])

    def test_launcher_sends_press_and_delayed_release(self):
        self.window.ready = True
        delayed = []
        self.window.root.after = lambda delay, callback: delayed.append(callback)
        self.window.open_launcher()
        self.assertEqual(self.window.port.written, [mouse_packet(25, 450, 1)])
        delayed[0]()
        self.assertEqual(self.window.port.written[-1], mouse_packet(25, 450, 0))

    def test_keyboard_probe_bypasses_host_key_capture(self):
        self.window.test_keyboard()
        self.assertEqual(self.window.port.written, [])
        self.window.ready = True
        self.window.test_keyboard()
        self.assertEqual(self.window.port.written, [encode(KEY, b"hello\r")])

    def test_serial_failure_stops_further_writes(self):
        self.window.port.write = lambda _: 0
        self.window.send(encode(PING))
        self.assertTrue(self.window.closing)
        self.window.port.write = lambda _: self.fail("write after transport failure")
        self.window.send(encode(PING))
