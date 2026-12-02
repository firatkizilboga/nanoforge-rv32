# Native flat-build HDMI/NxTerm bring-up

This is a separate NuttX profile, not a replacement for the kernel/UART build.
It uses upstream NX, NxTerm, NSH, hello and tiny vi as built-in commands in one
shared address space. No scheduler or NX address-environment patches are used.
MicroPython and separately loaded ELF programs remain in the kernel/UART profile;
they are not included in this initial flat GUI image. The separate
[NxWM desktop profile](desktop.md) now includes built-in MicroPython and framed
laptop keyboard/mouse input; it does not replace this profile.

## Build

```sh
source tools/activate.sh
python3 tools/build_bitstream.py --video framebuffer
python3 tools/build_nuttx.py --gui
python3 tools/package_boot.py --gui
```

Use `--reconfigure` on the NuttX build if the maintained defconfig changes.
The existing workspace is preserved and its old configuration is backed up.
The native profile is `boards/tangnano20k/configs/nxterm/defconfig`; its generated
sources and output are in `build/nano-flat-gui-workspace` and
`build/nuttx-flat-gui-tangnano20k`. Previous experimental kernel-GUI outputs are
not used. Ordinary commands without `--gui` retain the kernel/UART workflow.

## Load and try

Connect a monitor to the board's HDMI output. Close the previous serial-terminal
session so only one program opens the UART. In terminal 1:

```sh
cd /Users/firatkizilboga/chip
source tools/activate.sh
litex_term /dev/cu.usbserial-20230306211 --speed 115200 \
  --images build/boot-flat-gui-tangnano20k/boot.json --serial-boot --safe
```

In terminal 2, load volatile FPGA SRAM (not flash):

```sh
cd /Users/firatkizilboga/chip
source tools/activate.sh
openFPGALoader -b tangnano20k --write-sram \
  build/tangnano20k-gui/gateware/sipeed_tang_nano_20k.fs
```

Watch terminal 1 for BIOS memory-test results, the upload, OpenSBI and NxTerm's
startup messages. NxTerm starts automatically: look for the graphical `nsh>`
on the HDMI monitor, then type `hello` in terminal 1. Standard input remains the
laptop UART; shell output moves to HDMI. Starting NxTerm as the init application
avoids leaving a second UART shell competing for the same keyboard input.
If display initialization reports an error, the example's configured fallback
runs NSH on UART instead. There is no directly attached USB keyboard/mouse
support yet. Do not start a second `nxterm` inside the graphical shell.

Tiny vi is built in and `/tmp` is writable, but do not treat graphical editing
as verified: NxTerm's existing partial VT100 support may not implement all of
vi's cursor/erase operations. Test `vi /tmp/test.txt` on the UART profile first. Files in
`/tmp` disappear on reboot. Reset/reload to recover if a graphics test hangs.

## Memory and integration

| Physical range | Purpose |
| --- | --- |
| `40000000–40100000` | Linked code and initialized-data load image, maximum 1 MiB |
| `40100000–40600000` | Shared data, BSS, stacks and heap, 5 MiB |
| `40600000–40700000` | Framebuffer reservation, 1 MiB; 640×480 RGB565 uses 614,400 bytes |
| `40700000–407f0000` | Resident OpenSBI |
| `407f0000–40800000` | Device tree |

There is no external application ROMFS in this profile. The linker and boot
packager check that neither loads nor the heap can enter the framebuffer or
resident firmware reservations. This is a flat build: these are software bounds,
not MMU-enforced protection between tasks.

Video reuses LiteX's framebuffer, LiteDRAM DMA, video timing generator and Gowin
HDMI PHY. The board driver only exposes that framebuffer to NuttX. The optional
LiteX write-back L2 cache is disabled in the GUI gateware because native video
DMA bypasses it; the VexRiscv write-through L1 caches remain enabled. UART/timer
addresses and CPU configuration are unchanged. Pixel clock follows the existing
board target, approximately 25 MHz for nominal 640×480 at 60 Hz.

The user has now confirmed visible fullscreen NxTerm output on the TV. However,
intermittent wrong/missing characters were reported in shell output, including
plain ASCII, and vi is not usable. The cause has not been isolated; neither
reliable text rendering nor editor compatibility is validated. Successful
compilation, fit/timing and package checks do not establish DMA reliability
under graphics load.

## First physical attempt and font correction

The first flat build reached the NX server, connected its client and created a
640×480 window, then failed `BOARDIOC_NXTERM` with error 19 (`ENODEV`) and fell
back to UART NSH. This is not evidence of a visible HDMI image.

The resolved configuration had disabled 16-bit font rendering. NuttX 13.1's
`NXFONTS_DISABLE_16BPP` defaults from `NX_DISABLE_8BPP`, independently of the
enabled 16-bit framebuffer. The profile now explicitly enables 16-bit fonts;
the packager rejects that broken combination and tests cover it. No upstream
font or NX source patch is required. Graphics error logs are enabled, and the
framebuffer driver prints its DMA base, length and enable-state readbacks on
initialization. Retesting this correction requires a software reload, not a
newly synthesized FPGA design.
