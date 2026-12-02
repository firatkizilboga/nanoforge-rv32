# Project instructions

## Current authorization

The user has authorized repository and development-environment setup, including
fetching upstream sources and preparing dependencies. Environment setup helpers,
dependency manifests, and documentation are in scope.
The user has also authorized generating and building an initial FPGA bitstream
without the physical board. Build configuration and integration fixes are in
scope. The user has now requested work on TODO.md, including the NuttX board
port, build integration and necessary OS/firmware patches. Ask about substantive
design choices or unclear next steps. Temporary FPGA SRAM programming and UART
boot are now authorized for bring-up. Flash programming and host-network changes
still require explicit authorization.

## Accepted direction

- NuttX with VexRiscv-SMP, initially one core, integrated using LiteX.
- Prioritize an inspectable networking stack and useful userspace, including
  separately compiled, loadable programs.
- Share one physical UART between console input/output and networking.
- Budget MicroPython as a separate userspace application plus hello.py in the
  initial system. Keep NSH and the C hello example; CPython is not selected.
- Reuse existing hardware IP. Do not invent custom RTL to create project work.
- The requested next graphics direction is NX/NxTerm with a small text editor.
  The user selected a separate flat-build GUI profile using upstream NX/NxTerm
  and built-in commands, without MMU isolation. Preserve the kernel/UART profile;
  do not port NX to separate address environments for this bring-up.
  Tiny vi and writable TMPFS are selected; HDMI/NxTerm editor compatibility is
  not yet implemented or proven.
- The user also selected native NxWM (taskbar/launcher) in a separate flat
  desktop profile, with built-in MicroPython and hello.py. A focused laptop
  input pad forwards framed/checksummed keyboard and mouse events over UART to
  NX; this software input bridge is authorized. Preserve both previous builds.
  No physical USB HID host or host-network configuration is implied.
  Fullscreen NxTerm has displayed on the TV, but intermittent text corruption
  remains unresolved. The desktop has reached READY and an interface is visible
  on the TV, but UART input handshake stalls (host pings, no received reply).
  Desktop interaction and GUI MicroPython runtime are not validated.
  Diagnostic heartbeats subsequently confirmed scheduler progress and partial
  UART reception, with damaged frames. A desktop-only UART patch now prevents
  interrupt-mask updates from acknowledging RX and popping unread FIFO bytes;
  model regression tests pass. Physical retest confirmed cursor movement and
  accepted pings with zero rejected frames, but launcher clicks still fail.
  A desktop-only apps patch now traces window callbacks, worker dispatch and
  taskbar widget hits; its diagnostic image needs physical testing.
  That trace subsequently showed a widget worker stalled and client opcode 31
  (server-bound BITMAP) appearing on a client queue. NxWM deferred drawing is now
  routed through one bounded desktop-owned pthread queue instead of kernel
  LPWORK, preserving task-group-local message-queue descriptor meaning. Built
  and native-tested, then physically confirmed working launcher/clicks.
  Keyboard input is inactive despite host key capture and synthetic hello
  packets being sent. A new `Nano keys:` diagnostic traces NX submission,
  window callback, terminal-vs-widget routing and terminal ioctl failures;
  its image needs retesting. MicroPython runtime remains unvalidated.
  The new trace showed keys reaching ordinary widgets (`term=0 widgets=1`),
  not an NxTerm. The latest desktop image autostarts native NuttShell and queues
  immutable mouse samples so worker polling sees each press/release before a
  later sample can overwrite it. These changes require physical retesting;
  they do not establish that terminal input or click regressions are fixed.
  Physical retesting now shows matching NX send/window/terminal counts with
  zero ioctl errors, increasing taskbar hits and completed widget work, but
  typing still does nothing despite a visible nsh> prompt. New desktop-only
  NxTerm driver hooks count buffered input, actual reads and completed writes;
  the diagnostic image needs physical testing. Do not claim working keyboard.
  That trace subsequently showed accepted=4/readbytes=4 on the same terminal
  handle, but no writes after startup. The pinned common line reader lacks
  ordinary-character echo and only submits LF, whereas the helper sends CR.
  Desktop apps patch 0005 restores printable/newline echo and accepts CR or LF.
  Native tests reproduce both original failures and pass with the patch; the
  rebuilt desktop image still needs physical typing/command-execution testing.
  Physical testing now confirms keyboard input and command execution work.
  Text output remains visually corrupted, but minimize/restore repairs existing
  text. Current desktop defconfig disables only the text cursor (CURSORCHAR=0)
  as an A/B test of erase/draw damage; this is not a confirmed fix. Mouse input
  and pointer remain enabled. Cursor-enabled working-input artifacts are saved
  under build/desktop-with-text-cursor. The new diagnostic needs physical test.
  The user subsequently confirmed loading the cursor-off image while still
  reporting the symptom. The underscore cursor is restored; disabling it did
  not establish a fix. Desktop NuttX patch 0004 verifies CPU-visible RGB565
  bitmap rows against source pixels immediately after copying and reports
  Nano framebuffer counters. Native geometry/fault-injection tests pass; this
  does not test uncached SDRAM, DMA, later damage, or prove a rendering fix.
  Cursor-off artifacts are preserved under build/desktop-without-text-cursor.
- The physical board is confirmed as Tang Nano 20K. JTAG reports Gowin
  GW2A(R)-18(C), ID 0x81b. UART NSH and a separately loaded C hello have run.

## Working conventions

Preserve local changes. Keep upstream source provenance and licenses intact.
Distinguish proposed configuration, source-level support, successful builds,
and tests on physical hardware. Never present one as evidence of another.
