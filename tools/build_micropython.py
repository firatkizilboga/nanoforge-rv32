#!/usr/bin/env python3
"""Build a standalone MicroPython ELF against an existing NuttX apps import.

Source tools/activate.sh first. This does not configure or rebuild the kernel.
"""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

try:
    from .reference_images import elf_report
    from .boot_images import check_stack_config
except ImportError:
    from reference_images import elf_report
    from boot_images import check_stack_config

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "software/micropython"


def build(export, output, jobs=8):
    export = Path(export).resolve()
    output = Path(output).resolve()
    config = (export / ".config").read_text().splitlines()
    for setting in ("CONFIG_BUILD_KERNEL=y", "CONFIG_ARCH_RV32=y",
                    "CONFIG_ARCH_RV_ISA_C=y"):
        if setting not in config:
            raise RuntimeError(f"NuttX export missing {setting}")
    check_stack_config(config, 32768)
    sources = json.loads((ROOT / "sources.lock.json").read_text())
    dependency = next(item for item in sources["repositories"]
                      if item["path"] == "third_party/micropython")
    upstream = ROOT / dependency["path"]
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=upstream,
                                       text=True).strip()
    if revision != dependency["revision"]:
        raise RuntimeError("MicroPython source revision differs from sources.lock.json")
    # The upstream package rule replaces generated subdirectories. Keep them in
    # one fixed, project-owned build directory, never inside source or export.
    if output not in (ROOT / "build/micropython-reference",
                      ROOT / "build/micropython-tangnano20k"):
        raise RuntimeError("MicroPython output must be a designated project build directory")
    output.mkdir(parents=True, exist_ok=True)
    package = output / "embed"
    commands = [
        ["make", "-f", PROJECT / "embed.mk", f"-j{jobs}",
         f"MICROPYTHON_TOP={upstream}", f"BUILD={output / 'generated'}",
         f"PACKAGE_DIR={package}", "CC=riscv-none-elf-gcc",
         f"PROJECT_CFLAGS=-march=rv32imac_zicsr_zifencei -mabi=ilp32 -isystem {export / 'include'}"],
        ["make", "-f", PROJECT / "Makefile", f"-j{jobs}",
         f"TOPDIR={export}", f"OUTPUT={output}", f"EMBED_DIR={package}"],
    ]
    environment = os.environ.copy()
    # Upstream supports explicit version metadata. Apple Git's sandbox cache
    # warnings otherwise contaminate its merged stdout/stderr C string.
    environment.update(MICROPY_GIT_TAG="v1.29.0", MICROPY_GIT_HASH=revision)
    with (output / "build.log").open("w") as log:
        for command in commands:
            command = list(map(str, command))
            print("Running:", " ".join(command), flush=True)
            log.write("\n$ " + " ".join(command) + "\n")
            log.flush()
            result = subprocess.run(command, cwd=PROJECT, stdout=log,
                                    stderr=subprocess.STDOUT, env=environment)
            if result.returncode:
                raise RuntimeError(f"MicroPython build failed; see {output / 'build.log'}")
    shutil.copy2(upstream / "LICENSE", output / "LICENSE.MicroPython")
    report = elf_report(output / "micropython")
    report.update({"gc_heap_budget_bytes": 524288, "stack_budget_bytes": 32768,
                   "repl_buffer_bytes": 16384, "source_revision": revision,
                   "tested_on_target": False})
    (output / "sizes.json").write_text(json.dumps(report, indent=2) + "\n")
    return output / "micropython", report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path, default=ROOT / "os/apps/import")
    parser.add_argument("--jobs", type=int, default=8)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    binary, report = build(args.export, ROOT / "build/micropython-reference", args.jobs)
    print(f"Built {binary}: {report['file_bytes']} bytes (not run on target)")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as error:
        print(f"MicroPython build stopped: {error}", file=sys.stderr)
        sys.exit(1)
