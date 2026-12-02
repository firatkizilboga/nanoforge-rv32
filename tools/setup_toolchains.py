#!/usr/bin/env python3
"""Install/check Apple Silicon build tools without building the project."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "toolchains"
DOWNLOADS = ROOT / "downloads"


def run(*args, capture=False, env=None, input_text=None):
    return subprocess.run([str(arg) for arg in args], check=True, text=True,
                          cwd=ROOT, capture_output=capture, env=env, input=input_text)


def digest(path):
    checksum = hashlib.sha256()
    with path.open("rb") as archive:
        for chunk in iter(lambda: archive.read(1024 * 1024), b""):
            checksum.update(chunk)
    return checksum.hexdigest()


def install_archive(item):
    target = TOOLS / item["directory"]
    stamp = target / ".chip-install.json"
    if target.exists():
        if (stamp.is_file() and json.loads(stamp.read_text()) == item
                and (target / item["executable"]).is_file()):
            print(f"Already installed: {item['name']} {item['version']}", flush=True)
            return
        raise RuntimeError(f"Preserving existing or incomplete installation: {target}")

    expected = item.get("sha256")
    if expected is None:
        result = run("curl", "-fsSL", "--connect-timeout", "15",
                     item["checksum_url"], capture=True)
        matches = re.findall(r"\b[0-9a-fA-F]{64}\b", result.stdout)
        if len(matches) != 1:
            raise RuntimeError(f"Expected one SHA-256 in {item['checksum_url']}")
        expected = matches[0].lower()
    archive = DOWNLOADS / item["url"].rsplit("/", 1)[1]
    if not archive.is_file():
        partial = archive.with_name(archive.name + ".part")
        run("curl", "--fail", "--location", "--retry", "2", "--connect-timeout", "15",
            "--output", partial, item["url"])
        if digest(partial) != expected:
            raise RuntimeError(f"SHA-256 mismatch: {partial}")
        partial.rename(archive)
    elif digest(archive) != expected:
        raise RuntimeError(f"SHA-256 mismatch; preserving cached archive: {archive}")

    print(f"Extracting {item['name']} {item['version']}", flush=True)
    with tempfile.TemporaryDirectory(prefix=".install-", dir=TOOLS) as staging:
        run("tar", "-xzf", archive, "-C", staging)
        extracted = Path(staging) / item["archive_root"]
        if not (extracted / item["executable"]).is_file():
            raise RuntimeError(f"Unexpected archive layout: {archive}")
        (extracted / ".chip-install.json").write_text(json.dumps(item, indent=2) + "\n")
        extracted.rename(target)


def tool_environment():
    env = os.environ.copy()
    directories = [ROOT / ".venv/bin", TOOLS / "riscv/bin", TOOLS / "host/bin",
                   TOOLS / "oss-cad-suite/bin", TOOLS / "sbt/bin"]
    env["PATH"] = os.pathsep.join(str(path) for path in directories) + os.pathsep + env["PATH"]
    if shutil.which("brew"):
        prefix = run("brew", "--prefix", "openjdk@17", capture=True).stdout.strip()
        java_home = Path(prefix) / "libexec/openjdk.jdk/Contents/Home"
        if (java_home / "bin/java").is_file():
            env["JAVA_HOME"] = str(java_home)
            env["PATH"] = str(java_home / "bin") + os.pathsep + env["PATH"]
    return env


def check_tools(manifest):
    env = tool_environment()
    ready = True
    for item in manifest["archives"]:
        target = TOOLS / item["directory"]
        stamp = target / ".chip-install.json"
        installed = (target / item["executable"]).is_file() and stamp.is_file()
        installed = installed and json.loads(stamp.read_text()) == item
        print(f"{'OK' if installed else 'MISSING'} {item['name']} {item['version']}")
        ready = ready and installed
    probes = [("gmake", "--version"), ("flock", "--version"),
              ("genromfs", "-h"), ("riscv-none-elf-gcc", "--version"),
              ("yosys", "-V"), ("nextpnr-himbaechel", "--version"),
              ("gowin_pack", "--help"), ("openFPGALoader", "--version"),
              ("verilator", "--version"), ("java", "-version")]
    for command in probes:
        executable = shutil.which(command[0], path=env["PATH"])
        if executable is None:
            print(f"MISSING executable: {command[0]}")
            ready = False
            continue
        result = subprocess.run([executable, *command[1:]], env=env, cwd=ROOT,
                                capture_output=True, text=True)
        output = (result.stdout + result.stderr).strip().splitlines()
        print(f"{'OK' if result.returncode == 0 else 'FAILED'} {command[0]}: "
              f"{output[0] if output else executable}")
        ready = ready and result.returncode == 0
    sbt = shutil.which("sbt", path=env["PATH"])
    print(f"{'OK' if sbt else 'MISSING'} sbt launcher: {sbt or 'not on PATH'}")
    ready = ready and sbt is not None
    if ready:
        with tempfile.TemporaryDirectory(prefix="chip-compiler-check-") as staging:
            obj = Path(staging) / "probe.o"
            run("riscv-none-elf-gcc", "-march=rv32imac_zicsr_zifencei", "-mabi=ilp32",
                "-ffreestanding", "-x", "c", "-c", "-", "-o", obj, env=env,
                input_text="int chip_toolchain_probe(void) { return 42; }\n")
            result = run("riscv-none-elf-objdump", "-f", obj, env=env, capture=True)
            if "elf32-littleriscv" not in result.stdout:
                raise RuntimeError("Compiler did not produce a 32-bit RISC-V object")
            library = run("riscv-none-elf-gcc", "-march=rv32imac_zicsr_zifencei",
                          "-mabi=ilp32", "-print-libgcc-file-name", env=env,
                          capture=True).stdout.strip()
            if not Path(library).is_file():
                raise RuntimeError("RV32IMAC libgcc was not found")
            print("OK RV32IMAC/ILP32 compilation and libgcc lookup")
    print("sbt dependencies resolve on first generation; no CPU/OS build was run.")
    return ready


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check installed tools only")
    args = parser.parse_args()
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        raise RuntimeError("The pinned toolchains target Apple Silicon macOS")
    manifest = json.loads((ROOT / "toolchains.lock.json").read_text())
    if args.check:
        return 0 if check_tools(manifest) else 1
    if shutil.which("brew") is None:
        raise RuntimeError("Homebrew is needed for GNU Make and OpenJDK 17")
    env = os.environ.copy()
    env["HOMEBREW_NO_AUTO_UPDATE"] = "1"
    env["HOMEBREW_NO_INSTALL_CLEANUP"] = "1"
    run("brew", "install", *manifest["homebrew"], env=env)
    TOOLS.mkdir(exist_ok=True)
    DOWNLOADS.mkdir(exist_ok=True)
    for item in manifest["archives"]:
        install_archive(item)
    run(sys.executable, ROOT / "tools/setup_romfs.py")
    ready = check_tools(manifest)
    if ready:
        print("Toolchains ready. Run: source tools/activate.sh")
    return 0 if ready else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, subprocess.CalledProcessError, ValueError) as error:
        print(f"Toolchain setup stopped: {error}", file=sys.stderr)
        sys.exit(1)
