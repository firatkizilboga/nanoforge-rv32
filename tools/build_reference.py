#!/usr/bin/env python3
"""Build reference firmware for sizing; these images are NOT Nano boot images.

Source tools/activate.sh first. No clean, programming or routing is performed.
"""

import argparse
import datetime
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

try:
    from .reference_images import elf_report, verify_romfs
except ImportError:
    from reference_images import elf_report, verify_romfs


ROOT = Path(__file__).resolve().parents[1]
NUTTX = ROOT / "os/nuttx"
OUTPUT = ROOT / "build/reference"
APPS = ROOT / "os/apps"


def run(command, cwd, log):
    print("Running:", " ".join(map(str, command)), flush=True)
    with log.open("a") as stream:
        stream.write("\n$ " + " ".join(map(str, command)) + "\n")
        stream.flush()
        result = subprocess.run(list(map(str, command)), cwd=cwd,
                                stdout=stream, stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(f"Command failed ({result.returncode}); see {log}")


def build_nuttx(jobs, log):
    config = NUTTX / ".config"
    if not config.exists():
        run(["bash", "tools/configure.sh", "-m", "-a", "../apps",
             "arty_a7:knsh", "KCONFIG_WARNING="], NUTTX, log)
    resolved = config.read_text()
    required = ['CONFIG_ARCH_BOARD="arty_a7"', "CONFIG_BUILD_KERNEL=y",
                "CONFIG_LITEX_CORE_VEXRISCV_SMP=y", "CONFIG_HOST_MACOS=y"]
    if any(setting not in resolved.splitlines() for setting in required):
        raise RuntimeError("Preserving an unexpected NuttX configuration; "
                           "reference build requires macOS arty_a7:knsh.")
    run([sys.executable, ROOT / "tools/apply_patches.py"], ROOT, log)
    # Avoid the upstream Bash process-substitution warning filter, which cannot
    # open /dev/fd in this sandbox. Warnings remain visible in the build log.
    run(["make", "olddefconfig", "KCONFIG_WARNING="], NUTTX, log)
    expanded = config.read_text().splitlines()
    for setting in ("CONFIG_ARCH_RV32=y", "CONFIG_ARCH_RV_ISA_C=y",
                    "CONFIG_ARCH_USE_S_MODE=y"):
        if setting not in expanded:
            raise RuntimeError(f"Reference configuration missing {setting}")
    shutil.copy2(config, OUTPUT / "nuttx.config")
    manifest = json.loads((ROOT / "sources.lock.json").read_text())
    dependency = next(repo for repo in manifest["repositories"]
                      if repo["name"] == "nuttx-libfdt")
    dtc = ROOT / dependency["path"]
    if not (dtc / ".git").is_dir():
        raise RuntimeError("Missing pinned DTC/libfdt 1.7.0 sources. Run "
                           "python3 tools/setup_environment.py --sources-only "
                           "from a terminal with GitHub access.")
    revision = subprocess.run(["git", "rev-parse", "HEAD"], cwd=dtc,
                              capture_output=True, text=True, check=True).stdout.strip()
    if revision != dependency["revision"]:
        raise RuntimeError("DTC/libfdt checkout revision differs from sources.lock.json; "
                           "preserving the checkout.")
    run(["make", f"-j{jobs}", "CROSSDEV=riscv-none-elf-"], NUTTX, log)
    for filename in ("nuttx", "nuttx.bin", "nuttx.map", ".config"):
        shutil.copy2(NUTTX / filename, OUTPUT / filename)
    return NUTTX / "nuttx"


def build_opensbi(jobs, log):
    build = ROOT / "build/opensbi-reference"
    build.mkdir(parents=True, exist_ok=True)
    # This pinned Makefile defaults to missing greadlink on macOS when O= is
    # used. An explicit, absolute build_dir avoids an empty /lib output path.
    run(["make", f"-j{jobs}", f"build_dir={build}",
         "CROSS_COMPILE=riscv-none-elf-", "PLATFORM=litex/vexriscv",
         "PLATFORM_RISCV_ISA=rv32ima_zicsr_zifencei",
         "FW_JUMP=y", "FW_DYNAMIC=n", "FW_PAYLOAD=n"],
        ROOT / "third_party/opensbi", log)
    firmware = build / "platform/litex/vexriscv/firmware"
    for filename in ("fw_jump.elf", "fw_jump.bin"):
        shutil.copy2(firmware / filename, OUTPUT / filename)
    return firmware / "fw_jump.elf"


def build_apps(jobs, log):
    if shutil.which("flock") is None:
        raise RuntimeError("Missing flock; install it with brew install flock")
    run(["make", f"-j{jobs}", "export", "CROSSDEV=riscv-none-elf-"], NUTTX, log)
    version = next(line.split("=", 1)[1].strip('"')
                   for line in (NUTTX / ".version").read_text().splitlines()
                   if line.startswith("CONFIG_VERSION_STRING="))
    archive = NUTTX / f"nuttx-export-{version}.tar.gz"
    if not archive.is_file():
        raise RuntimeError(f"Expected kernel export missing: {archive}")
    run(["bash", "tools/mkimport.sh", "-z", "-x", archive], APPS, log)
    command = ["make", f"-j{jobs}", "import", "CROSSDEV=riscv-none-elf-"]
    # Upstream can leave .built stamps after an archive subprocess fails.
    # Force rules if the shared archive is absent; never delete source files.
    if not (APPS / "libapps.a").is_file():
        command.insert(1, "-B")
    run(command, APPS, log)
    binaries = APPS / "bin"
    for required in ("init", "hello"):
        if not (binaries / required).is_file():
            raise RuntimeError(f"Required application was not built: {required}")
    programs = {}
    copied = OUTPUT / "apps"
    copied.mkdir(exist_ok=True)
    for path in sorted(binaries.iterdir()):
        if path.is_file():
            programs[path.name] = elf_report(path)
            shutil.copy2(path, copied / path.name)
            run(["riscv-none-elf-size", "-A", path], ROOT, log)
            run(["riscv-none-elf-readelf", "-A", path], ROOT, log)
    run([sys.executable, ROOT / "tools/setup_romfs.py"], ROOT, log)
    image = OUTPUT / "romfs.img"
    with tempfile.TemporaryDirectory(prefix="romfs-root-", dir=OUTPUT) as temporary:
        staged = Path(temporary)
        for path in binaries.iterdir():
            if path.is_file():
                shutil.copy2(path, staged / path.name)
        shutil.copyfile(ROOT / "software/python/hello.py", staged / "hello.py")
        run([ROOT / "toolchains/host/bin/genromfs", "-f", image,
             "-d", staged, "-V", "NuttXBootVol"], ROOT, log)
        romfs = verify_romfs(image, staged)
    report = {"scope": "Arty reference sizing only; not Nano boot validation",
              "kernel": elf_report(NUTTX / "nuttx"), "applications": programs,
              "romfs": romfs,
              "micropython": {"built": False, "gc_heap_budget_bytes": 524288,
                              "note": "hello.py is packaged; interpreter port is pending"}}
    (OUTPUT / "sizes.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"Verified ROMFS: {report['romfs']['file_bytes']} bytes; "
          f"applications: {', '.join(programs)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--component", choices=("all", "nuttx", "opensbi", "apps"), default="all")
    parser.add_argument("--jobs", type=int, default=8)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    for tool in ("make", "riscv-none-elf-gcc", "riscv-none-elf-size",
                 "riscv-none-elf-readelf"):
        if shutil.which(tool) is None:
            raise RuntimeError(f"Missing {tool}; source tools/activate.sh first")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    log = OUTPUT / f"build-{args.component}-{timestamp}.log"
    for name, build in (("opensbi", build_opensbi), ("nuttx", build_nuttx)):
        if args.component not in ("all", name) and not (args.component == "apps" and name == "nuttx"):
            continue
        elf = build(args.jobs, log)
        run(["riscv-none-elf-size", "-A", elf], ROOT, log)
        run(["riscv-none-elf-readelf", "-A", elf], ROOT, log)
        print(f"Built reference {name}; log: {log}", flush=True)
    if args.component in ("all", "apps"):
        build_apps(args.jobs, log)
    print("REFERENCE ONLY: unchanged Arty memory/boot addresses and firmware "
          "platform defaults. Not ready for Nano loading.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as error:
        print(f"Reference build stopped: {error}", file=sys.stderr)
        sys.exit(1)
