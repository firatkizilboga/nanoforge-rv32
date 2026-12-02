#!/usr/bin/env python3
"""Build the project-owned single-hart Nano OpenSBI platform."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

try:
    from .reference_images import elf_report
except ImportError:
    from reference_images import elf_report
from elftools.elf.elffile import ELFFile

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "build/opensbi-tangnano20k"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=8)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    source = ROOT / "third_party/opensbi"
    lock = json.loads((ROOT / "sources.lock.json").read_text())
    expected = next(repo["revision"] for repo in lock["repositories"]
                    if repo["path"] == "third_party/opensbi")
    actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source,
                                     text=True).strip()
    if actual != expected:
        raise RuntimeError("OpenSBI source revision mismatch")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    command = ["make", f"-j{args.jobs}", f"build_dir={OUTPUT}",
               f"platform_parent_dir={ROOT / 'firmware/opensbi'}",
               "PLATFORM=tangnano20k", "CROSS_COMPILE=riscv-none-elf-",
               "FW_JUMP=y", "FW_DYNAMIC=n", "FW_PAYLOAD=n"]
    with (OUTPUT / "build.log").open("w") as log:
        subprocess.run(command, cwd=source, stdout=log, stderr=subprocess.STDOUT, check=True)
    binary = OUTPUT / "platform/tangnano20k/firmware/fw_jump.elf"
    report = elf_report(binary)
    with binary.open("rb") as stream:
        symbols = ELFFile(stream).get_section_by_name(".symtab")
        start = symbols.get_symbol_by_name("_fw_start")[0]["st_value"]
        end = symbols.get_symbol_by_name("_fw_end")[0]["st_value"]
    # The pinned firmware startup reserves one 8192-byte stack/scratch block.
    report.update(firmware_start=start, firmware_end=end,
                  hart_count=1, stack_scratch_bytes=8192, reserved_end=end + 8192)
    if start != 0x40700000 or end + 8192 > 0x407f0000:
        raise RuntimeError("OpenSBI exceeds its memory reservation")
    (OUTPUT / "sizes.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"Built Nano OpenSBI: {binary}; reservation used {end + 8192 - start} bytes")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as error:
        print(f"OpenSBI build stopped: {error}; see {OUTPUT / 'build.log'}", file=sys.stderr)
        sys.exit(1)
