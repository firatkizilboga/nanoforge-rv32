#!/usr/bin/env python3
"""Focused laptop mouse/keyboard surface for the Nano's HDMI NxWM desktop.

This is NOT screen mirroring: watch the TV while using the 640x480 input pad.
--boot runs the existing LiteX serial uploader first and hands over the UART
only after the firmware readiness marker. No FPGA programming or flash writes.
"""
import argparse
from pathlib import Path
import subprocess
import sys
import time

try:
    from .desktop_protocol import ACK, READY, KEY, RELEASE, PING, encode, key_bytes, mouse_packet
except ImportError:
    from desktop_protocol import ACK, READY, KEY, RELEASE, PING, encode, key_bytes, mouse_packet

ROOT = Path(__file__).resolve().parents[1]


class InputWindow:
    def __init__(self, root, port, trace=False):
        import tkinter as tk
        self.root, self.port = root, port
        self.buttons = 0
        self.x, self.y = 320, 240
        self.ready = False
        self.closing = False
        self.pending_mouse = False
        self.received = b""
        self.next_ping = 0
        self.next_heartbeat = 0
        self.trace = trace
        self.tx_bytes = self.rx_bytes = self.ping_count = 0
        root.title("Nano NxWM — keyboard / mouse input")
        root.resizable(False, False)
        self.status = tk.StringVar(value="Waiting for desktop input handshake…")
        tk.Label(root, text="Watch the HDMI display. Click this pad to focus; Tab/keys go to the board.").pack()
        tk.Button(root, text="Open launcher", command=self.open_launcher).pack()
        tk.Button(root, text="Keyboard test: hello + Enter", command=self.test_keyboard).pack()
        self.pad = tk.Canvas(root, width=640, height=480, bg="#233a49",
                             highlightthickness=0, takefocus=True)
        self.pad.pack()
        self.pad.create_text(320, 220, fill="white", text="INPUT PAD — not a copy of the TV screen")
        self.dot = self.pad.create_oval(317, 237, 323, 243, fill="white", outline="")
        tk.Label(root, textvariable=self.status).pack()
        self.pad.bind("<Motion>", self.motion)
        for button, bit in ((1, 1), (2, 4), (3, 2)):
            self.pad.bind(f"<ButtonPress-{button}>", lambda event, bit=bit: self.button(event, bit, True))
            self.pad.bind(f"<ButtonRelease-{button}>", lambda event, bit=bit: self.button(event, bit, False))
        self.pad.bind("<KeyPress>", self.key)
        self.pad.bind("<FocusOut>", self.release)
        self.pad.bind("<Leave>", self.release)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.pad.focus_set()
        root.after(20, self.tick)

    def send(self, packet):
        if self.closing:
            return
        try:
            if self.port.write(packet) != len(packet):
                raise OSError("Short serial write")
            self.tx_bytes += len(packet)
            if self.trace:
                print(f"[NANO INPUT TX] {packet.hex(' ')}", flush=True)
        except Exception as error:
            # SerialException subclasses IOError; keep the GUI recoverable on
            # cable removal without continuing to send partial input frames.
            self.status.set(f"UART stopped: {error}. Close and reconnect.")
            self.closing = True

    def open_launcher(self):
        if not self.ready or self.closing:
            return
        self.pad.focus_set()
        self.buttons = 0
        self.pending_mouse = False
        self.x, self.y = 25, 450
        self.send(mouse_packet(25, 450, 1))
        self.root.after(250, lambda: self.send(mouse_packet(25, 450, 0)))

    def test_keyboard(self):
        if not self.ready or self.closing:
            return
        self.pad.focus_set()
        self.send(encode(KEY, b"hello\r"))
        self.status.set("Sent hello + Enter — check the active NuttShell window on the TV.")

    def position(self, event):
        self.x, self.y = max(0, min(639, event.x)), max(0, min(479, event.y))
        self.pad.coords(self.dot, self.x - 3, self.y - 3, self.x + 3, self.y + 3)

    def motion(self, event):
        if self.root.focus_get() is self.pad:
            self.position(event)
            self.pending_mouse = True

    def button(self, event, bit, pressed):
        self.pad.focus_set()
        self.position(event)
        self.buttons = (self.buttons | bit) if pressed else (self.buttons & ~bit)
        self.pending_mouse = False
        if self.ready:
            if self.trace:
                action = "down" if pressed else "up"
                print(f"[NANO INPUT CLICK] bit={bit} {action} "
                      f"x={self.x} y={self.y} buttons={self.buttons}", flush=True)
            self.send(mouse_packet(self.x, self.y, self.buttons))
        return "break"

    def key(self, event):
        if self.ready:
            data = key_bytes(event.keysym, event.char, bool(event.state & 4))
            if self.trace:
                print(f"[NANO INPUT KEY] keysym={event.keysym!r} bytes={data.hex(' ')}", flush=True)
            if data:
                self.send(encode(KEY, data))
        return "break"  # Tab must reach NSH, not change Tk widget focus.

    def release(self, event=None):
        self.buttons = 0
        self.pending_mouse = False
        if self.ready and not self.closing:
            self.send(encode(RELEASE))

    def tick(self):
        if self.closing:
            return
        try:
            data = self.port.read(4096)
            if data:
                self.rx_bytes += len(data)
                if self.trace:
                    print(f"[NANO INPUT RX] {data.hex(' ')}", flush=True)
                sys.stdout.buffer.write(data)
                sys.stdout.buffer.flush()
                self.received = (self.received + data)[-4096:]
                if not self.ready and ACK in self.received:
                    self.ready = True
                    self.status.set("Connected — ASCII keyboard + mouse. Close window to release UART.")
                    self.send(encode(RELEASE))
            now = time.monotonic()
            if not self.ready and now >= self.next_ping:
                self.send(encode(PING))
                self.ping_count += 1
                self.status.set(f"Waiting for ACK — pings {self.ping_count}, "
                                f"TX {self.tx_bytes} bytes, RX {self.rx_bytes} bytes")
                self.next_ping = now + 1
            # At most 50 motion packets/sec; button transitions are immediate.
            # Held-button keepalives preserve long drags across the 1s watchdog.
            if self.ready and (self.pending_mouse or
                               (self.buttons and now >= self.next_heartbeat)):
                self.send(mouse_packet(self.x, self.y, self.buttons))
                self.pending_mouse = False
                self.next_heartbeat = now + .25
        except Exception as error:
            self.status.set(f"UART stopped: {error}. Close and reconnect.")
            self.closing = True
        self.root.after(20, self.tick)

    def close(self):
        self.release()
        self.closing = True
        self.root.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port", nargs="?", default="/dev/cu.usbserial-20230306211")
    parser.add_argument("--speed", type=int, default=115200)
    parser.add_argument("--boot", action="store_true", help="Upload boot images before opening the input pad")
    parser.add_argument("--trace", action="store_true", help="Print UART TX/RX hex and handshake counters")
    parser.add_argument("--images", type=Path, default=ROOT / "build/boot-desktop-tangnano20k/boot.json")
    args = parser.parse_args()
    try:
        import tkinter as tk
        import serial
    except ImportError as error:
        parser.exit(1, f"Missing desktop input dependency: {error}. Need tkinter and pyserial.\n")
    # Check Tk before taking ownership of the UART or waiting for a board boot.
    root = tk.Tk()
    root.withdraw()
    try:
        if args.boot:
            if not args.images.is_file():
                parser.error(f"Build/package the desktop first: missing {args.images}")
            subprocess.run([sys.executable, "-m", "litex.tools.litex_term", args.port,
                            "--speed", str(args.speed), "--images", str(args.images),
                            "--serial-boot", "--safe", "--exit-on", READY.decode()], check=True)
        with serial.Serial(args.port, args.speed, timeout=0, write_timeout=.25,
                           exclusive=True) as port:
            InputWindow(root, port, trace=args.trace)
            root.deiconify()
            root.mainloop()
    finally:
        try:
            root.destroy()
        except tk.TclError:
            pass


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"Desktop input stopped: {error}")
