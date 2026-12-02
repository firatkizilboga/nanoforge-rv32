# Native NxWM desktop

The `nxwm` board profile builds upstream NxWM/NxWidgets with its taskbar,
application launcher, NuttShell terminal and hexadecimal calculator. The
project additions are the UART input adapter and a built-in MicroPython port.
This is a separate **flat build**, without MMU process isolation. The original
kernel/UART and fullscreen NxTerm profiles are preserved.

## Status

The desktop firmware compiles and fits the existing layout. The boot packager
checks the framebuffer gateware, configuration, ELF entry points, load ranges,
heap boundaries and MicroPython stack limit. Host tests exercise the actual C
input parser against Python-generated frames, plus laptop event routing.

Physical testing has confirmed desktop video, UART handshake, cursor movement
and working launcher clicks after the UART and worker-context fixes below.
Keyboard input subsequently reached an ordinary widget window rather than a
terminal. The latest image starts NuttShell automatically and serializes mouse
samples with widget polling; these latest changes require physical retesting.
GUI MicroPython runtime remains unvalidated.
The previous fullscreen NxTerm image did produce visible output on the user's
TV, but intermittent wrong/missing characters were reported even in plain text.
That fault is unresolved; this desktop build must not be presented as fixing it.
Tiny vi is included, but NxTerm's partial VT100 implementation is still not
sufficient evidence of a working graphical editor.

## Build

```sh
cd /Users/firatkizilboga/chip
source tools/activate.sh
python3 tools/build_nuttx.py --desktop
python3 tools/package_boot.py --desktop
```

Use `--reconfigure` on the build after changing the maintained defconfig. The
old generated configuration is backed up. Generated sources are kept in
`build/nano-desktop-workspace`; firmware and boot images are in
`build/nuttx-desktop-tangnano20k` and `build/boot-desktop-tangnano20k`.

The desktop uses the **existing** `build/tangnano20k-gui` FPGA bitstream. No new
RTL or bitstream is needed when switching from fullscreen NxTerm to NxWM.
If that bitstream is missing, build it with:

```sh
python3 tools/build_bitstream.py --video framebuffer
```

## Load and control

Keep the TV on the HDMI input that worked with the reference demo. Close the
previous UART terminal/input helper (Ctrl+C twice quickly exits `litex_term`).
Only one host process should own the serial port.

In terminal 1, start the existing serial uploader followed by the input pad:

```sh
cd /Users/firatkizilboga/chip
source tools/activate.sh
python3 tools/desktop_input.py --boot
```

In terminal 2, reload volatile FPGA SRAM to restart the BIOS:

```sh
cd /Users/firatkizilboga/chip
source tools/activate.sh
openFPGALoader -b tangnano20k --write-sram \
  build/tangnano20k-gui/gateware/sipeed_tang_nano_20k.fs
```

The input helper first runs LiteX's serial boot utility with safe transfers.
If the BIOS upload handshake times out, type `serialboot` at its prompt to
retry. The helper takes over the port only after `NANO-DESKTOP-READY` appears;
runtime mouse/keyboard input stays disabled until a second protocol handshake
is acknowledged by the firmware.

The laptop opens a 640×480 **input pad, not a mirrored display**. Watch the TV
while moving/clicking in the pad. Click the pad to focus it; keyboard input and
mouse events then go to the board. The desktop should have a taskbar at the
bottom. Use its Start/launcher icon to open NuttShell or the calculator. These
are upstream NxWM applications, not a custom desktop mock-up.

In the graphical NuttShell, try:

```sh
hello
cat /tmp/hello.py
micropython /tmp/hello.py
micropython
```

At the `>>>` prompt, try `print(1 + 2)`. Ctrl+D on an empty prompt returns to
NSH. Close the input-pad window to release mouse buttons and close the UART.
To attach again to an already booted desktop, use `python3 tools/desktop_input.py`
without `--boot`. Do not open a second raw serial terminal alongside it.

The port defaults to `/dev/cu.usbserial-20230306211`; pass another port as a
positional argument if macOS renames it. Host dependencies are tkinter and
pyserial (available in the current development environment). No global input
capture, host network configuration, flash programming or USB HID host support
is involved. Keyboard support is initially ASCII plus common terminal keys;
Unicode, clipboard paste and mouse-wheel handling are not implemented.

## Input transport

Host-to-board messages use standard SLIP framing (`c0` boundary, `db dc` escaped
`c0`, `db dd` escaped `db`). The unescaped packet is:

```text
version=1 | type | payload | CRC-16/XMODEM, big-endian
```

The CRC covers version, type and payload, with initial value zero. Packet types:

| Type | Payload |
| --- | --- |
| 1: keyboard | 1–32 bytes, injected with `nx_kbdin()` |
| 2: mouse | little-endian uint16 x, uint16 y, uint8 buttons |
| 3: release | empty; release all mouse buttons |
| 4: ping | empty; firmware prints `NANO-INPUT-ACK v1` |

Mouse coordinates are absolute 0–639 and 0–479. Button bits are left=1,
right=2, middle=4. The firmware separately updates the NX software cursor and
injects mouse events. NX routes keyboard input to the active window, and the
native NxWM terminal redirects all three standard descriptors to `/dev/nxtermN`.
The bridge is the sole runtime UART reader. Diagnostics remain plain text in
the other UART direction; there is no network transport yet.

The C parser bounds each frame, validates type/length/CRC/coordinates, discards
malformed input, and resynchronizes at the next delimiter. The laptop coalesces
motion, sends button transitions immediately and releases buttons when focus
is lost or the pointer leaves the pad. Held-button keepalives allow long drags;
one second without UART data releases buttons on the board. There is no
retransmission/flow-control protocol yet, so this is a bring-up link, not a
guarantee against all event loss under load.

## Memory and limitations

Memory reservations are unchanged from the fullscreen flat GUI profile:
code/load image `40000000–40100000`, shared RAM `40100000–40600000`, framebuffer
`40600000–40700000`, OpenSBI `40700000–407f0000`, device tree `407f0000–40800000`.
The framebuffer is 614,400 bytes (640×480 RGB565). Neither heap nor boot loads
may overwrite its reservation or resident firmware.

MicroPython uses the same pinned upstream embed port as the separate-ELF
application: a 512 KiB GC arena, 32 KiB task stack and 16 KiB REPL input buffer.
It is now a built-in command, not a separately isolated process image. Only one
interpreter may run at once because its VM state is global in the flat build.
Use Ctrl+D to exit normally; forced task/window termination during interpreter
execution is not validated and may require reset/reload. `/tmp/hello.py` is
seeded at boot from `software/python/hello.py`; edits under `/tmp` are volatile.
There is no external application ROMFS in this desktop profile.

The desktop-only NuttX patch initializes all three software-cursor colors in
the client/server message. The pinned source otherwise copies `color1` three
times. This is unrelated to the previously reported character corruption.
Original licenses/sources remain intact and the patch applies only to the
generated desktop workspace. No cross-address-space NX port is used.

First physical checks: desktop/taskbar visible; pointer moves and clicks;
launcher opens NuttShell/calculator; plain text remains correct; MicroPython
runs `hello.py`, enters/exits REPL, and can be started again. Only then should
editor compatibility and graphics-under-load be tackled.

## Current input-handshake investigation

Use `--trace` on `tools/desktop_input.py` to print host UART TX/RX hex. The
expected ping is `c0 01 04 73 b5 c0`; receiving its reply should change the pad
from waiting to connected. Host write success alone does not prove the board
received the frame. Starting with `--trace` but without `--boot` attaches to the
already-running desktop; close the previous helper first.

The diagnostic firmware adds a separate sleeping `input_health` task that
prints approximately every two seconds. It reports heartbeat count, bridge
stage, received bytes, accepted pings, rejected frames, poll activity, queued
UART bytes and non-destructive UART status-register reads. This is temporary
bring-up instrumentation, not a demonstrated fix. A continuing heartbeat shows
some scheduler/timer/UART output progress; its absence does not uniquely prove
a kernel crash. A visible desktop can persist if the CPU has stopped, since
framebuffer scanout is hardware-driven.

The first diagnostic run showed continuing heartbeats, increasing receive
counts, zero accepted pings and increasing rejected frames. Only approximately
2–3 bytes arrived at the parser per 6-byte host ping. This establishes scheduler
progress and some UART reception during that run, not a frozen kernel.

Inspection found that the pinned LiteX UART lower-half driver acknowledged all
pending UART events when changing either RX or TX interrupt masks. In the
configured LiteX UART, acknowledging RX also pops the receive FIFO, so those
mask changes can discard unread bytes. Desktop patch `0002` removes that RX
acknowledge from mask changes and limits TX actions to TX acknowledge; RX is
still acknowledged after reading a byte in `up_receive()`. Host regression
tests extract the actual C functions: the original loses bytes in the modeled
FIFO and corrupts the ping, while the patched version preserves it across
interleaved mask changes. After loading the fix, the user confirmed cursor
movement and the diagnostic run showed accepted pings with zero rejected
frames. Taskbar clicks still did not open the launcher, including a forced
press/release at (25,450). This does not establish a fix for HDMI text corruption.

The next diagnostic image adds a `Nano clicks:` line every two seconds. It
counts bridge injection, NX window callback, mouse work queued, worker entry
and completion, taskbar action and launcher-icon hit. `down` counts left-held
samples at the bridge and window callback, not distinct clicks. `last` is the
last window-relative mouse coordinate/buttons, and `wnd` its window handle.
Hooks only update counters; logging stays in the independent health task.
They are applied as a maintained patch only to the generated desktop apps.

Test with `python3 tools/desktop_input.py --boot` (omit `--trace` to avoid hex
noise), reload the same SRAM bitstream, then use **Open launcher** once. Keep
the mouse still during that click. Save one `Nano clicks:` line before and
one after. These counters locate a stalled stage; they are not a click fix.

The physical trace showed a left-button sample reaching both bridge and window,
with jobs still queued, while one worker entered and did not finish (`run=170`,
`done=169`). At the same time the NX client rejected opcode 31, which is the
client-to-server BITMAP command, not a server-to-client event. Inspection found
NxWM was invoking widget drawing in kernel LPWORK, whereas NX stores `mqd_t`
descriptors in the desktop task group's table. Interpreting those descriptor
numbers in the kernel worker's table can address a different queue.

Desktop apps patch `0002` routes NxWM mouse, keyboard and destruction callbacks
through one desktop-owned pthread, sharing the NX connection's descriptor table.
The 64-job FIFO returns `-EAGAIN` on overflow rather than blocking the listener;
rejected state objects are freed. The worker releases its mutex before invoking
callbacks and uses an 8 KiB target stack. Native tests cover FIFO order, bounded
capacity and sharing a descriptor opened after the worker started (using a larger
host stack). This is a source-backed fix for the suspected descriptor-context
fault, but still requires physical retesting. The click counters remain enabled.

Physical retesting confirmed the launcher/clicks work with the desktop-owned
worker. Keyboard input remained inactive. Host tracing showed both real key
capture and the synthetic `hello\r` packet being transmitted; no malformed
input frames were reported. The next diagnostic image prints `Nano keys:`:
`send` counts accepted NX keyboard submissions, `window` counts window keyboard
callbacks, `term` counts routing attempts to NxTerm, `widgets` counts routing to
ordinary widgets instead, and `ioctlerr` counts terminal-routing failures.
`first` is the first byte of the last window keyboard message. Use one keyboard
test-button press and compare two lines; these are diagnostics, not a keyboard
fix or proof of terminal read/echo behavior.

The resulting physical trace showed `send=1 window=1 term=0 widgets=1`, with
completed widget jobs but no launcher hit. This establishes that the key reached
an ordinary widget callback, not an NxTerm driver. It does not prove terminal
input itself is broken. Desktop patch `0004` now creates a native NuttShell
application before starting the window manager, making it the initial active
application without requiring a launcher click.

That patch also addresses a mouse-state race: previously, the listener updated
shared widget mouse flags immediately, but deferred polling could run after a
later motion or release had overwritten the press. Each mouse sample is now
copied to the bounded desktop queue; the worker updates mouse state and polls
widgets together before consuming the next sample. The messenger avoids a
redundant queued poll when already on that worker. A native test delays work
until press, motion and release are all queued, then checks that each is polled
with its original coordinates and buttons. This is a model test of the real
adapter with a mock widget, not physical proof of resolved clicks.

After reloading, NuttShell should appear automatically. Use **Keyboard test:
hello + Enter** once, without first opening the launcher. If nothing appears,
save one `Nano keys:` and one `Nano clicks:` line; `term` should now increase
and `ioctlerr` should remain zero. Launcher clicks and MicroPython still need
physical retesting on this image.

The subsequent physical run showed `send=23 window=23 term=23 widgets=0
ioctlerr=0`, with increasing taskbar hits and completed worker jobs. The user
sees `nsh>` but no response to typing. Thus terminal routing is now observed,
but successful `boardctl` return is not proof of bytes buffered or consumed:
the underlying `nxterm_kbdin()` API returns void. Keyboard operation remains
broken on that run; no terminal read/echo fix has been established.

Desktop NuttX patch `0003` adds non-blocking counter hooks to actual NxTerm
input buffering, read calls/returned bytes, and output entry/completion. The
health task prints `Nano terminal:` with aggregate byte counts and the most
recent input/reader/writer terminal handles. These are diagnostic snapshots,
not per-window histories; test with the initial NuttShell only, without opening
additional terminals. Press the keyboard test once and capture a line before
and after. Increasing `accepted` with unchanged `readbytes` points downstream
of input buffering; increasing reads without completed writes points toward
output. Matching handles are needed to associate those stages. The native
driver harness checks buffering and a simulated waiter wakeup, not target
scheduler timing. This diagnostic image requires physical testing.

The next physical trace showed identical input/reader/writer handles, with
`accepted=4 readbytes=4` while writes stayed at their three startup calls. This
confirms that NxTerm delivered bytes to the shell's reader on that run. Source
inspection then found two matching problems in the pinned common line reader:
normal printable insertion did not echo the inserted character, and only LF
submitted a line. The helper intentionally sends CR for Enter (also needed by
MicroPython); NxTerm does not provide serial-TTY CR-to-LF translation.

Desktop apps patch `0005` restores printable-character and submission-newline
echo under `CONFIG_READLINE_ECHO`, and accepts either CR or LF as Enter. It is
applied only in the generated desktop workspace; the helper, UART protocol,
kernel profile and fullscreen GUI profile are unchanged. Native tests compile
the actual common-reader implementation: the original fails raw-CR submission
and printable echo, while the patched reader echoes and returns `hello\n`
for `hello\r` and `hello\n`, including a non-editing build. Build/package checks
pass, but terminal typing and command execution still require physical retest.
The helper sends CR alone, not CRLF; a caller sending CRLF to this reader can
produce an additional empty submission.

Physical retest confirmed typing and command execution now work. The user
still sees missing/malformed letters in both echoed input and fixed program
output; minimizing/restoring NuttShell repairs the existing text. This shows
the saved character data can redraw correctly, but does not identify the
original drawing fault. `clear` is not a command in this build; its command-not-
found error is separate from the damaged rendering of that message.

The text-cursor-off diagnostic set `CONFIG_NXTERM_CURSORCHAR=0`, a code with
no glyph in the selected fixed font (its 7-bit range is 33–126). Consequently
NxTerm's text cursor draws/erases no bitmap. Mouse-pointer drawing, UART input,
line-reader fixes and gateware are unchanged. This A/B test checks the text
cursor's repeated erase/draw path, not a proven cause; the latest image needs
physical retesting. Type `hello` several times and inspect *new* output without
minimizing/restoring between commands. If corruption persists, the cursor
hypothesis is not supported and the framebuffer/drawing path needs further
investigation. The cursor-enabled firmware, ELF, config and boot package are
preserved under `build/desktop-with-text-cursor/`; this is the physically tested
keyboard-working image, still with reported text corruption.

The user confirmed loading the cursor-off diagnostic while reporting the same
missing/altered glyph symptom. The current defconfig restores the underscore
cursor (95); its disabling has not established a remedy. Cursor-off artifacts
are preserved under `build/desktop-without-text-cursor/`.

Desktop NuttX patch `0004` now calls `chip_fb_verify()` after each actual RGB565
bitmap row copy. It compares volatile CPU-visible framebuffer reads against
the corresponding source pixels, before software-cursor backup/draw. It does
not change or repair those pixels. `Nano framebuffer:` reports tested rows,
pixels, cumulative mismatches, and the first differing coordinate/value pair.
Native tests compile the real copy routine and RGB565 macro with pitched input
and cropped geometry; deliberately corrupting one pixel per row is detected.
This verifies the instrumentation, not reproduction of the physical fault.

After loading this diagnostic, run `hello` until new output is visibly damaged
without minimizing/restoring, then save one `Nano framebuffer:` line. A nonzero
mismatch is an immediate CPU-visible copy/readback discrepancy. Zero excludes
only such a discrepancy in the checked bitmap rows, not bad source glyphs,
later fills/moves/cursor erases, cache-vs-SDRAM differences or HDMI DMA scanout.
The additional reads also alter timing, so disappearance of corruption is not
proof of a fix. No RTL or bitstream changes were made; the new image needs
physical testing.
