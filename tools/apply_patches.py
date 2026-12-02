#!/usr/bin/env python3
"""Apply maintained NuttX fixes without resetting local source changes."""

import argparse
import json
import os
import re
import shutil
import tempfile
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]


def patch_series_applied(repository, patches):
    """Verify an overlapping stack by reversing it in a disposable copy.

    Checking each patch in isolation is insufficient when later patches
    intentionally edit earlier hunks. Never reverse the real source tree.
    """
    repository = Path(repository).resolve()
    paths = set()
    for patch in patches:
        paths.update(re.findall(r"^\+\+\+ b/(.+)$", patch.read_text(), re.MULTILINE))
    with tempfile.TemporaryDirectory(prefix="chip-patch-stack-") as directory:
        temporary = Path(directory)
        for relative in paths:
            path = Path(relative)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("Unsafe patch path")
            source = repository / path
            if not source.is_file():
                return False
            (temporary / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, temporary / path)
        environment = os.environ.copy()
        environment["GIT_CEILING_DIRECTORIES"] = str(temporary.parent)
        for patch in reversed(patches):
            result = subprocess.run(["git", "apply", "--reverse", str(patch.resolve())],
                                    cwd=temporary, env=environment, capture_output=True)
            if result.returncode:
                return False
    return True


def apply_patch(repository, patch, check_only=False):
    environment = os.environ.copy()
    # Exported build sources have no .git. Do not discover the outer project
    # repository: git apply can then silently skip paths outside its prefix.
    environment["GIT_CEILING_DIRECTORIES"] = str(Path(repository).resolve().parent)
    command = ["git", "apply", "--check", str(patch)]
    forward = subprocess.run(command, cwd=repository, capture_output=True, text=True,
                             env=environment)
    if forward.returncode == 0:
        if not check_only:
            subprocess.run(["git", "apply", str(patch)], cwd=repository, check=True,
                           env=environment)
        return "applicable" if check_only else "applied"
    reverse = subprocess.run(["git", "apply", "--reverse", "--check", str(patch)],
                             cwd=repository, capture_output=True, text=True, env=environment)
    if reverse.returncode == 0:
        return "already applied"
    raise RuntimeError(f"Patch conflicts with local source; preserving files: {patch.name}\n"
                       f"{forward.stderr.strip()}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check without editing sources")
    parser.add_argument("--repo", choices=("nuttx", "litex-boards"), default="nuttx")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "sources.lock.json").read_text())
    dependency = next(repo for repo in manifest["repositories"] if repo["name"] == args.repo)
    repository = ROOT / dependency["path"]
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repository,
                          capture_output=True, text=True, check=True).stdout.strip()
    if head != dependency["revision"]:
        raise RuntimeError(f"{args.repo} revision differs from sources.lock.json; preserving checkout")
    for patch in sorted((ROOT / "patches" / args.repo).glob("*.patch")):
        print(f"{patch.name}: {apply_patch(repository, patch.resolve(), args.check)}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"Patch setup stopped: {error}", file=sys.stderr)
        sys.exit(1)
