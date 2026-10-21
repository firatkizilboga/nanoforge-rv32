#!/usr/bin/env python3
"""Fetch pinned upstream sources and prepare a local Python environment."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import venv


ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(*args, cwd=ROOT, capture=False, check=True):
    return subprocess.run(
        [str(arg) for arg in args], cwd=cwd, check=check,
        text=True, capture_output=capture,
    )


def destination(repo):
    path = (ROOT / repo["path"]).resolve()
    if path == ROOT or not path.is_relative_to(ROOT):
        raise RuntimeError(f"Source path must be inside the project: {path}")
    if not re.fullmatch(r"[0-9a-f]{40}", repo["revision"]):
        raise RuntimeError(f"Invalid source revision for {repo['name']}")
    return path


def head(path):
    result = run("git", "rev-parse", "--verify", "HEAD", cwd=path,
                 capture=True, check=False)
    return result.stdout.strip() if result.returncode == 0 else None


def fetch(repo):
    path = destination(repo)
    print(f"Preparing {repo['name']} at {repo['revision'][:12]}", flush=True)
    if path.exists():
        if not (path / ".git").is_dir():
            raise RuntimeError(f"Existing path is not an independent Git checkout: {path}")
        current = head(path)
        if current is not None and current != repo["revision"]:
            raise RuntimeError(f"Preserving existing checkout at a different revision: {path}")
        if current is None:
            status = run("git", "status", "--porcelain", cwd=path, capture=True)
            if status.stdout.strip():
                raise RuntimeError(f"Preserving files in unfinished checkout: {path}")
        origin = run("git", "remote", "get-url", "origin", cwd=path, capture=True)
        if origin.stdout.strip() != repo["url"]:
            raise RuntimeError(f"Preserving checkout with a different origin: {path}")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        run("git", "init", "--quiet", path)
        run("git", "remote", "add", "origin", repo["url"], cwd=path)
        current = None

    if current is None:
        run("git", "fetch", "--depth=1", "origin", repo["revision"], cwd=path)
        run("git", "checkout", "--detach", repo["revision"], cwd=path)

    if repo["recursive"]:
        status = run("git", "submodule", "status", "--recursive", cwd=path, capture=True)
        if any(line.startswith(("+", "U")) for line in status.stdout.splitlines()):
            raise RuntimeError(f"Preserving modified submodule revisions in {path}")
        run("git", "submodule", "update", "--init", "--recursive", "--depth=1", cwd=path)


def check_environment(repositories):
    ready = True
    for repo in repositories:
        path = destination(repo)
        present = (path / ".git").is_dir() and head(path) == repo["revision"]
        if present and repo["recursive"]:
            status = run("git", "submodule", "status", "--recursive", cwd=path,
                         capture=True, check=False)
            present = status.returncode == 0 and not any(
                line.startswith(("-", "+", "U")) for line in status.stdout.splitlines()
            )
        print(f"{'OK' if present else 'MISSING/MISMATCH'} source {repo['path']}")
        ready = ready and present

    if PYTHON.exists():
        result = run(PYTHON, "-c", "import litex, litex_boards, migen, litedram, "
                     "litesdcard, litespi, pythondata_cpu_vexriscv_smp, "
                     "pythondata_software_compiler_rt, pythondata_software_picolibc, "
                     "kconfiglib, elftools, mesonbuild", capture=True, check=False)
        packages_ready = result.returncode == 0
        print(f"{'OK' if packages_ready else 'MISSING'} Python dependencies in .venv")
        if not packages_ready:
            print(result.stderr.strip())
        ready = ready and packages_ready
    else:
        print("MISSING .venv")
        ready = False

    for name in ("git", "cmake", "ninja", "dtc", "gmake", "openFPGALoader", "gowin_sh", "sbt"):
        print(f"Host tool {name}: {shutil.which(name) or 'not on PATH'}")
    compiler = next((shutil.which(name) for name in (
        "riscv-none-elf-gcc", "riscv64-unknown-elf-gcc", "riscv32-unknown-elf-gcc",
        "riscv64-elf-gcc") if shutil.which(name)), None)
    print(f"RISC-V compiler: {compiler or 'not on PATH'}")
    print("Source/Python checks do not validate compiler multilibs, FPGA tools, or builds.")
    return ready


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Inspect setup without changing files")
    mode.add_argument("--sources-only", action="store_true", help="Fetch sources without installing Python packages")
    args = parser.parse_args()
    repositories = json.loads((ROOT / "sources.lock.json").read_text())["repositories"]

    if args.check:
        return 0 if check_environment(repositories) else 1
    if shutil.which("git") is None:
        raise RuntimeError("Git is required to fetch upstream sources")
    for repo in repositories:
        fetch(repo)
    if args.sources_only:
        return 0
    if not PYTHON.exists():
        venv.EnvBuilder(with_pip=True).create(ROOT / ".venv")
    run(PYTHON, "-m", "pip", "install", "--upgrade", "pip", "setuptools", "wheel")
    run(PYTHON, "-m", "pip", "install", "-r", ROOT / "requirements.txt")
    packages = [str(destination(repo)) for repo in repositories if repo["python_package"]]
    run(PYTHON, "-m", "pip", "install", *(arg for path in packages for arg in ("-e", path)))
    run(PYTHON, "-m", "pip", "check")
    return 0 if check_environment(repositories) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"Setup stopped: {error}", file=sys.stderr)
        sys.exit(1)
