#!/usr/bin/env python3
"""Build the Nano NuttX kernel in a separate generated source workspace.

The existing Arty reference checkout/configuration is preserved. No hardware I/O.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

try:
    from .apply_patches import apply_patch, patch_series_applied
    from .reference_images import elf_report
    from .nuttx_apps import build_applications
except ImportError:
    from apply_patches import apply_patch, patch_series_applied
    from reference_images import elf_report
    from nuttx_apps import build_applications

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "build/nano-workspace"
OUTPUT = ROOT / "build/nuttx-tangnano20k"
PROFILE = "knsh"


def run(command, cwd, log):
    command = list(map(str, command))
    print("Running:", " ".join(command), flush=True)
    log.write("\n$ " + " ".join(command) + "\n")
    log.flush()
    subprocess.run(command, cwd=cwd, stdout=log, stderr=subprocess.STDOUT, check=True)


def archive_source(dependency, destination, log):
    source = ROOT / dependency["path"]
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source,
                                       text=True).strip()
    if revision != dependency["revision"]:
        raise RuntimeError(f"Unexpected source revision: {source}")
    marker = destination / ".project-source-revision"
    if destination.exists():
        if not marker.is_file() or marker.read_text().strip() != revision:
            raise RuntimeError(f"Preserving unrecognized build workspace: {destination}")
        return
    destination.mkdir(parents=True)
    # Export pinned tracked source, without in-source reference build products.
    producer = subprocess.Popen(["git", "archive", "--format=tar", revision],
                                cwd=source, stdout=subprocess.PIPE, stderr=log)
    try:
        subprocess.run(["tar", "-xf", "-", "-C", str(destination)],
                       stdin=producer.stdout, check=True, stderr=log)
    finally:
        producer.stdout.close()
        result = producer.wait()
    if result:
        raise RuntimeError(f"Could not export {source}")
    marker.write_text(revision + "\n")


def prepare(log, reconfigure=False):
    manifest = json.loads((ROOT / "sources.lock.json").read_text())
    dependencies = {item["path"]: item for item in manifest["repositories"]}
    for name in ("nuttx", "apps"):
        archive_source(dependencies[f"os/{name}"], WORK / name, log)
    if PROFILE == "nxwm":
        patches = sorted((ROOT / "patches/apps-desktop").glob("*.patch"))
        applied = 0
        for count in range(len(patches), 0, -1):
            if patch_series_applied(WORK / "apps", patches[:count]):
                applied = count
                break
        print(f"Desktop apps patches already applied: {applied}/{len(patches)}", flush=True)
        for patch in patches[applied:]:
            print(patch.name, apply_patch(WORK / "apps", patch), flush=True)
    if PROFILE not in ("nxterm", "nxwm"):
        for patch in sorted((ROOT / "patches/nuttx").glob("*.patch")):
            print(patch.name, apply_patch(WORK / "nuttx", patch), flush=True)
    if PROFILE == "nxwm":
        for patch in sorted((ROOT / "patches/nuttx-desktop").glob("*.patch")):
            print(patch.name, apply_patch(WORK / "nuttx", patch), flush=True)
    dtc_source = ROOT / "os/nuttx/libs/libc/fdt/dtc"
    dtc_target = WORK / "nuttx/libs/libc/fdt/dtc"
    expected = dependencies["os/nuttx/libs/libc/fdt/dtc"]["revision"]
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=dtc_source,
                                       text=True).strip()
    if revision != expected:
        raise RuntimeError("Pinned DTC/libfdt source revision mismatch")
    if not dtc_target.exists():
        shutil.copytree(dtc_source, dtc_target)
    actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=dtc_target,
                                    text=True).strip()
    if actual != expected:
        raise RuntimeError("Build workspace DTC/libfdt source revision mismatch")
    board = WORK / "board"
    # This is a generated board copy: upstream builds can emit objects in src/.
    shutil.copytree(ROOT / "boards/tangnano20k", board, dirs_exist_ok=True)
    if PROFILE == "nxwm":
        # Project adapters are staged as ordinary built-in NuttX applications.
        # Do not modify either pinned upstream checkout or the other profiles.
        apps = WORK / "apps/chip"
        shutil.copytree(ROOT / "software/nuttx-apps", apps, dirs_exist_ok=True)
        shutil.copy2(apps / "desktop/input_trace.h", WORK / "apps/include/chip_input_trace.h")
        shutil.copy2(apps / "desktop/input_trace.h", WORK / "nuttx/include/chip_input_trace.h")
        shutil.copy2(apps / "desktop/ui_worker.h", WORK / "apps/include/chip_ui_worker.h")
        for source, target in (("main.c", "micropython_main.c"),
                               ("mpconfigport.h", "mpconfigport.h")):
            shutil.copy2(ROOT / "software/micropython" / source,
                         apps / "micropython" / target)
        script = (ROOT / "software/python/hello.py").read_text()
        (apps / "desktop/hello_py.h").write_text(
            "/* Generated from software/python/hello.py; SPDX-License-Identifier: MIT */\n"
            + "static const char hello_py[] = " + json.dumps(script) + ";\n")
    definition = board / "configs" / PROFILE / "defconfig"
    definition.write_text(definition.read_text().replace(
        'CONFIG_ARCH_BOARD_CUSTOM_DIR="../../boards/tangnano20k"',
        'CONFIG_ARCH_BOARD_CUSTOM_DIR="../board"'))
    fingerprint = hashlib.sha256(definition.read_bytes()).hexdigest()
    config_stamp = WORK / "configured-defconfig.sha256"
    if (WORK / "nuttx/.config").exists():
        if not config_stamp.is_file() or config_stamp.read_text().strip() != fingerprint:
            if not reconfigure:
                raise RuntimeError("Preserving configured Nano workspace: defconfig changed; "
                                   "use --reconfigure to apply the maintained config with a backup")
            current = WORK / "nuttx/.config"
            timestamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            backup = WORK / f"nuttx.config-before-reconfigure-{timestamp}"
            shutil.copy2(current, backup)
            # Re-resolve the maintained defconfig, retaining configure.sh's
            # host and application-directory selections. Prior edits remain
            # in the backup; do not clean or reset source checkouts.
            host = [line for line in current.read_text().splitlines()
                    if line.startswith(("CONFIG_HOST_", "CONFIG_APPS_DIR="))]
            current.write_text(definition.read_text() + "\n" + "\n".join(host) + "\n")
            print(f"Reconfiguring Nano; previous config saved at {backup}", flush=True)
            config_stamp.write_text(fingerprint + "\n")
    else:
        run(["bash", "tools/configure.sh", "-m", "-a", "../apps",
             f"../board/configs/{PROFILE}", "KCONFIG_WARNING="], WORK / "nuttx", log)
        config_stamp.write_text(fingerprint + "\n")


def prepare_desktop_python(jobs, log):
    manifest = json.loads((ROOT / "sources.lock.json").read_text())
    dependency = next(item for item in manifest["repositories"]
                      if item["path"] == "third_party/micropython")
    upstream = ROOT / dependency["path"]
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=upstream,
                                       text=True).strip()
    if revision != dependency["revision"]:
        raise RuntimeError("MicroPython revision differs from sources.lock.json")
    generated = ROOT / "build/micropython-desktop-tangnano20k"
    package = generated / "embed"
    environment = os.environ.copy()
    environment.update(MICROPY_GIT_TAG="v1.29.0", MICROPY_GIT_HASH=revision)
    command = ["make", "-f", ROOT / "software/micropython/embed.mk", f"-j{jobs}",
               f"MICROPYTHON_TOP={upstream}", f"BUILD={generated / 'generated'}",
               f"PACKAGE_DIR={package}", "CC=riscv-none-elf-gcc",
               "PROJECT_CFLAGS=-march=rv32imac_zicsr_zifencei -mabi=ilp32 "
               f"-isystem {WORK / 'nuttx/include'}"]
    subprocess.run(list(map(str, command)), cwd=ROOT / "software/micropython",
                   env=environment, stdout=log, stderr=subprocess.STDOUT, check=True)
    shutil.copytree(package, WORK / "apps/chip/micropython/embed", dirs_exist_ok=True)
    shutil.copy2(upstream / "LICENSE", WORK / "apps/chip/micropython/LICENSE.MicroPython")


def main():
    global WORK, OUTPUT, PROFILE
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=8)
    profiles = parser.add_mutually_exclusive_group()
    profiles.add_argument("--gui", action="store_true", help="Build native flat NX/NxTerm with built-in commands")
    profiles.add_argument("--desktop", action="store_true", help="Build NxWM, framed UART input and MicroPython")
    parser.add_argument("--kernel-only", action="store_true")
    parser.add_argument("--reconfigure", action="store_true",
                        help="Apply changed board defconfig after backing up the generated configuration")
    args = parser.parse_args()
    if args.gui:
        WORK = ROOT / "build/nano-flat-gui-workspace"
        OUTPUT = ROOT / "build/nuttx-flat-gui-tangnano20k"
        PROFILE = "nxterm"
    if args.desktop:
        WORK = ROOT / "build/nano-desktop-workspace"
        OUTPUT = ROOT / "build/nuttx-desktop-tangnano20k"
        PROFILE = "nxwm"
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with (OUTPUT / "build.log").open("w") as log:
        prepare(log, args.reconfigure)
        run(["make", "olddefconfig", "KCONFIG_WARNING="], WORK / "nuttx", log)
        if args.desktop:
            run(["make", "context", "CROSSDEV=riscv-none-elf-"], WORK / "nuttx", log)
            prepare_desktop_python(args.jobs, log)
        run(["make", f"-j{args.jobs}", "CROSSDEV=riscv-none-elf-"], WORK / "nuttx", log)
        for name in ("nuttx", "nuttx.bin", "nuttx.map", ".config"):
            shutil.copy2(WORK / "nuttx" / name, OUTPUT / name)
        report = elf_report(OUTPUT / "nuttx")
        (OUTPUT / "sizes.json").write_text(json.dumps(report, indent=2) + "\n")
        run(["riscv-none-elf-size", "-A", OUTPUT / "nuttx"], ROOT, log)
        run(["riscv-none-elf-readelf", "-A", OUTPUT / "nuttx"], ROOT, log)
        if not args.kernel_only and PROFILE not in ("nxterm", "nxwm"):
            applications = build_applications(WORK / "nuttx", WORK / "apps", OUTPUT, args.jobs, log)
            print(f"Built application ROMFS: {applications['romfs']['file_bytes']} bytes")
    kind = "NxWM desktop" if args.desktop else "flat GUI firmware" if args.gui else "kernel"
    print(f"Built Nano {kind}: {OUTPUT / 'nuttx.bin'}; no hardware boot performed")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as error:
        print(f"Nano build stopped: {error}; see {OUTPUT / 'build.log'}", file=sys.stderr)
        sys.exit(1)
