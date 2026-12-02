#!/usr/bin/env python3
"""Validate and package Nano boot images; never transfer them to hardware.

--software-only emits boot-candidate.json using the cached peripheral map.
The normal mode requires a successful RV32IMAC bitstream build manifest.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

try:
    from .boot_images import REGIONS, check_gateware, check_images, check_kernel, check_stack_config, symbols
    from .reference_images import elf_report, romfs_files
except ImportError:
    from boot_images import REGIONS, check_gateware, check_images, check_kernel, check_stack_config, symbols
    from reference_images import elf_report, romfs_files

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "build/boot-tangnano20k"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--software-only", action="store_true")
    profiles = parser.add_mutually_exclusive_group()
    profiles.add_argument("--gui", action="store_true", help="Package the matching HDMI/NX build")
    profiles.add_argument("--desktop", action="store_true", help="Package native NxWM and MicroPython")
    args = parser.parse_args()
    if (args.gui or args.desktop) and args.software_only:
        parser.error("GUI packaging requires the matching framebuffer bitstream")
    if args.gui or args.desktop:
        try:
            from .package_gui_boot import package
        except ImportError:
            from package_gui_boot import package
        package(desktop=args.desktop)
        return
    gateware = ROOT / "build" / ("tangnano20k-smoke" if args.software_only else "tangnano20k")
    csr = gateware / "csr.json"
    isa = check_gateware(json.loads(csr.read_text()), not args.software_only)
    bitstream_hash = None
    if not args.software_only:
        manifest = json.loads((gateware / "build-manifest.json").read_text())
        bitstream = gateware / manifest["bitstream"]
        if (not manifest.get("rvc") or not manifest.get("strict_timing_passed") or
                manifest.get("clock_hz") != 48000000 or
                manifest.get("csr_sha256") != digest(csr) or
                manifest.get("bitstream_sha256") != digest(bitstream)):
            raise ValueError("RV32IMAC bitstream build evidence mismatch")
        bitstream_hash = digest(bitstream)
    kernel = ROOT / "build/nuttx-tangnano20k"
    firmware = ROOT / "build/opensbi-tangnano20k/platform/tangnano20k/firmware"
    memory = check_kernel(kernel / "nuttx")
    # Check the resolved configuration as well as linker symbols.
    config = (kernel / ".config").read_text().splitlines()
    if "CONFIG_NANO_GUI=y" in config:
        raise ValueError("Kernel framebuffer reservation does not match selected boot profile")
    app_build = json.loads((kernel / "apps-sizes.json").read_text())
    for name in ("kernel_config_sha256", "import_config_sha256"):
        if app_build.get(name) != digest(kernel / ".config"):
            raise ValueError("Userspace was not built against the current kernel configuration; rebuild apps")
    for setting in ('CONFIG_ARCH_BOARD_CUSTOM_NAME="tangnano20k"',
                    "CONFIG_LITEX_SYS_CORE_FREQ_HZ=48000000",
                    "CONFIG_ARCH_HEAP_NPAGES=256", "CONFIG_ARCH_PGPOOL_SIZE=4194304",
                    "CONFIG_ARCH_PGPOOL_PBASE=0x40100000", "CONFIG_SERIAL_TERMIOS=y",
                    "CONFIG_TLS_LOG2_MAXSTACK=15",
                    "CONFIG_BOARD_LATE_INITIALIZE=y", "CONFIG_UART0_BAUD=115200",
                    "CONFIG_LITEX_FDT_MEMORY_ADDRESS=0x407f0000"):
        if setting not in config:
            raise ValueError(f"Kernel configuration mismatch: {setting}")
    firmware_symbols = symbols(firmware / "fw_jump.elf")
    if (firmware_symbols["_fw_start"] != 0x40700000 or
            firmware_symbols["_fw_end"] + 8192 > 0x407f0000):
        raise ValueError("OpenSBI runtime reservation mismatch")
    files = romfs_files((kernel / "romfs.img").read_bytes())
    required = ["init", "hello", "micropython"]
    if "CONFIG_SYSTEM_VI=y" in config:
        required.append("vi")
        if "CONFIG_FS_TMPFS=y" not in config:
            raise ValueError("Editor configuration must include writable TMPFS")
    for name in required:
        if name not in files or not files[name]["executable"]:
            raise ValueError(f"Missing executable in ROMFS: {name}")
        source = kernel / "apps" / name
        if files[name]["content"] != source.read_bytes():
            raise ValueError(f"ROMFS program differs from built ELF: {name}")
        elf_report(source)
        stack = symbols(source).get("nx_stacksize", 2048)
        check_stack_config(config, stack)
    if files.get("hello.py", {}).get("content") != (ROOT / "software/python/hello.py").read_bytes():
        raise ValueError("ROMFS hello.py mismatch")
    if symbols(kernel / "apps/micropython").get("nx_stacksize") != 32768:
        raise ValueError("MicroPython must request its 32 KiB stack")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with (OUTPUT / "dtc.log").open("w") as log:
        subprocess.run(["dtc", "-I", "dts", "-O", "dtb", "-o", str(OUTPUT / "board.dtb"),
                        str(ROOT / "boards/tangnano20k/board.dts")],
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    images = [("nuttx.bin", kernel / "nuttx.bin", "kernel_image"),
              ("romfs.img", kernel / "romfs.img", "romfs"),
              ("board.dtb", OUTPUT / "board.dtb", "fdt"),
              ("fw_jump.bin", firmware / "fw_jump.bin", "firmware")]
    check_images([(name, REGIONS[region][0], source.stat().st_size, region)
                  for name, source, region in images])
    # litex_term jumps to the LAST image. Keep OpenSBI last, entering M-mode.
    boot = {}
    artifacts = {}
    for name, source, region in images:
        if source != OUTPUT / name:
            shutil.copy2(source, OUTPUT / name)
        boot[name] = hex(REGIONS[region][0])
        artifacts[name] = {"bytes": source.stat().st_size, "sha256": digest(source)}
    name = "boot-candidate.json" if args.software_only else "boot.json"
    (OUTPUT / name).write_text(json.dumps(boot, indent=2) + "\n")
    report = {"software_only": args.software_only, "tested_on_target": False,
              "gateware_isa_checked": isa, "csr_sha256": digest(csr),
              "bitstream_sha256": bitstream_hash, "artifacts": artifacts,
              "memory": memory, "regions": REGIONS,
              "sources_lock_sha256": digest(ROOT / "sources.lock.json")}
    (OUTPUT / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"Validated {'software candidate' if args.software_only else 'boot package'}: {OUTPUT / name}")
    if args.software_only:
        print("RV32IMAC gateware and physical boot remain unverified.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        print(f"Boot packaging stopped: {error}", file=sys.stderr)
        sys.exit(1)
