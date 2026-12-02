#!/usr/bin/env python3
"""Package native flat NX/NxTerm firmware with its matching HDMI gateware.

No ROMFS, separate application import, or kernel address-environment port.
This never transfers images to the FPGA.
"""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

try:
    from .boot_images import FLAT_GUI_REGIONS, check_flat_gui, check_gateware, check_images, check_stack_config, symbols
    from .reference_images import elf_report
except ImportError:
    from boot_images import FLAT_GUI_REGIONS, check_flat_gui, check_gateware, check_images, check_stack_config, symbols
    from reference_images import elf_report

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check_font_config(config, desktop=False):
    # NuttX 13.1 defaults NXFONTS_DISABLE_16BPP from NX_DISABLE_8BPP,
    # not NX_DISABLE_16BPP. Framebuffer depth alone is not sufficient.
    font = ("CONFIG_NXWM_DEFAULT_FONTID=35" if desktop else
            "CONFIG_EXAMPLES_NXTERM_FONTID=35")
    for setting in ("# CONFIG_NXFONTS_DISABLE_16BPP is not set",
                    "CONFIG_NXFONT_X11_MISC_FIXED_8X13=y", font):
        if setting not in config:
            raise ValueError(f"Flat GUI font configuration mismatch: {setting}")


def check_desktop_config(config):
    check_font_config(config, desktop=True)
    check_stack_config(config, 32768)
    for setting in ('CONFIG_INIT_ENTRYPOINT="desktop_main"', "CONFIG_NXWM=y",
                    "CONFIG_NXWM_NXTERM=y", "CONFIG_NXTERM_NXKBDIN=y",
                    "CONFIG_CHIP_DESKTOP=y", "CONFIG_CHIP_MICROPYTHON=y",
                    "CONFIG_NX_XYINPUT_MOUSE=y", "CONFIG_NX_KBD=y",
                    "CONFIG_NX_SWCURSOR=y", "CONFIG_SCHED_LPWORK=y",
                    "CONFIG_NXSTART_SERVERPRIO=120",
                    "CONFIG_UART0_RXBUFSIZE=512", "CONFIG_SERIAL_TERMIOS=y"):
        if setting not in config:
            raise ValueError(f"Desktop input/runtime configuration mismatch: {setting}")
    # 0 has no glyph in the selected font: diagnostic text-cursor-off build.
    # Keep accepting the original underscore cursor for A/B comparison.
    if not any(setting in config for setting in ("CONFIG_NXTERM_CURSORCHAR=0",
                                                 "CONFIG_NXTERM_CURSORCHAR=95")):
        raise ValueError("Unsupported desktop text cursor configuration")
    for setting in ("CONFIG_NXWM_KEYBOARD=y", "CONFIG_NXWM_TOUCHSCREEN=y"):
        if setting in config:
            raise ValueError(f"Conflicting desktop input reader: {setting}")


def package(desktop=False):
    gateware = ROOT / "build/tangnano20k-gui"
    profile = "desktop" if desktop else "flat-gui"
    software = ROOT / f"build/nuttx-{profile}-tangnano20k"
    firmware = ROOT / "build/opensbi-tangnano20k/platform/tangnano20k/firmware"
    output = ROOT / f"build/boot-{profile}-tangnano20k"
    csr = gateware / "csr.json"
    isa = check_gateware(json.loads(csr.read_text()), gui=True)
    manifest = json.loads((gateware / "build-manifest.json").read_text())
    bitstream = gateware / manifest["bitstream"]
    if (not manifest.get("rvc") or not manifest.get("strict_timing_passed") or
            manifest.get("clock_hz") != 48000000 or manifest.get("video") != "framebuffer" or
            manifest.get("csr_sha256") != digest(csr) or
            manifest.get("bitstream_sha256") != digest(bitstream)):
        raise ValueError("Matching HDMI bitstream build evidence missing or changed")
    config = (software / ".config").read_text().splitlines()
    check_font_config(config, desktop=desktop)
    if desktop:
        check_desktop_config(config)
    entrypoint = "desktop_main" if desktop else "nxterm_main"
    for setting in ("CONFIG_BUILD_FLAT=y", "CONFIG_ARCH_USE_S_MODE=y",
                    "# CONFIG_ARCH_USE_MMU is not set", "CONFIG_NANO_GUI=y",
                    "CONFIG_RAM_START=0x40000000", "CONFIG_RAM_SIZE=6291456",
                    "CONFIG_LITEX_SYS_CORE_FREQ_HZ=48000000", "CONFIG_UART0_BAUD=115200",
                    "CONFIG_IDLETHREAD_STACKSIZE=8192", "CONFIG_BOARD_LATE_INITIALIZE=y",
                    f'CONFIG_INIT_ENTRYPOINT="{entrypoint}"', "CONFIG_NSH_BUILTIN_APPS=y",
                    "CONFIG_VIDEO_FB=y", "CONFIG_NX=y", "CONFIG_NXTERM=y",
                    "# CONFIG_NX_DISABLE_16BPP is not set", "CONFIG_NXTERM_BPP=16"):
        if setting not in config:
            raise ValueError(f"Flat GUI configuration mismatch: {setting}")
    if any(setting in config for setting in ("CONFIG_BUILD_KERNEL=y", "CONFIG_ARCH_ADDRENV=y")):
        raise ValueError("Flat GUI must not enable kernel address environments")
    memory = check_flat_gui(software / "nuttx", desktop=desktop)
    if desktop and memory["flat_heap_available_bytes"] < 2 * 1024 * 1024:
        raise ValueError("Insufficient heap for desktop and 512 KiB MicroPython GC arena")
    elf_report(software / "nuttx")
    fw = symbols(firmware / "fw_jump.elf")
    if fw["_fw_start"] != 0x40700000 or fw["_fw_end"] + 8192 > 0x407f0000:
        raise ValueError("OpenSBI runtime reservation mismatch")
    output.mkdir(parents=True, exist_ok=True)
    subprocess.run(["dtc", "-I", "dts", "-O", "dtb", "-o", str(output / "board.dtb"),
                    str(ROOT / "boards/tangnano20k/board-flat-gui.dts")], check=True)
    images = [("nuttx.bin", software / "nuttx.bin", "firmware_image"),
              ("board.dtb", output / "board.dtb", "fdt"),
              ("fw_jump.bin", firmware / "fw_jump.bin", "firmware")]
    check_images([(name, FLAT_GUI_REGIONS[region][0], source.stat().st_size, region)
                  for name, source, region in images], regions=FLAT_GUI_REGIONS)
    boot, artifacts = {}, {}
    for name, source, region in images:
        if source != output / name:
            shutil.copy2(source, output / name)
        boot[name] = hex(FLAT_GUI_REGIONS[region][0])
        artifacts[name] = {"bytes": source.stat().st_size, "sha256": digest(source)}
    # litex_term jumps to the LAST image; enter OpenSBI in M-mode first.
    (output / "boot.json").write_text(json.dumps(boot, indent=2) + "\n")
    report = {"profile": profile, "tested_on_target": False, "process_isolation": False,
              "gateware_isa_checked": isa, "bitstream_sha256": digest(bitstream),
              "csr_sha256": digest(csr), "config_sha256": digest(software / ".config"),
              "regions": FLAT_GUI_REGIONS, "memory": memory, "artifacts": artifacts}
    if desktop:
        report["micropython"] = {"gc_heap_bytes": 524288, "stack_bytes": 32768,
                                 "repl_buffer_bytes": 16384, "builtin": True}
        report["input"] = {"transport": "UART SLIP + CRC16/XMODEM", "version": 1,
                           "mouse": True, "keyboard": "ASCII/VT100", "networking": False}
        report["text_cursor_enabled"] = "CONFIG_NXTERM_CURSORCHAR=95" in config
        report["framebuffer_readback_diagnostic"] = "CPU-visible RGB565 bitmap rows; not uncached SDRAM/DMA"
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"Validated flat GUI boot package: {output / 'boot.json'}")
    print("This packaged build has not been tested on physical hardware.")
