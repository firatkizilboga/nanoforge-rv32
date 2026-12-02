#!/usr/bin/env python3
"""Build the pinned upstream genromfs host tool in the project, not /usr/local."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "toolchains/host/bin/genromfs"


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "toolchains.lock.json").read_text())["host_sources"]["genromfs"]
    cache = ROOT / "downloads/genromfs" / manifest["revision"]
    for name, checksum in manifest["files"].items():
        if Path(name).name != name:
            raise RuntimeError("Source filenames must not contain directory components")
        path = cache / name
        if not path.is_file():
            if args.check:
                raise RuntimeError(f"Missing source: {path}")
            cache.mkdir(parents=True, exist_ok=True)
            url = (f"https://raw.githubusercontent.com/chexum/genromfs/"
                   f"{manifest['revision']}/{name}")
            partial = path.with_suffix(path.suffix + ".part")
            subprocess.run(["curl", "--fail", "--location", "--connect-timeout", "15",
                            "--output", str(partial), url], check=True)
            if sha256(partial) != checksum:
                raise RuntimeError(f"Checksum mismatch; preserving {partial}")
            partial.rename(path)
        if sha256(path) != checksum:
            raise RuntimeError(f"Checksum mismatch; preserving {path}")
    stamp = TARGET.with_suffix(".json")
    if not args.check:
        compiler = shutil.which("cc")
        if compiler is None:
            raise RuntimeError("A native C compiler is required")
        TARGET.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([compiler, "-O2", "-Wall", f'-DVERSION="{manifest["version"]}"',
                        str(cache / "genromfs.c"), "-o", str(TARGET)], check=True)
        stamp.write_text(json.dumps({"source": manifest, "binary_sha256": sha256(TARGET)},
                                    indent=2) + "\n")
    if not TARGET.is_file() or not stamp.is_file():
        raise RuntimeError("genromfs is not installed; run tools/setup_romfs.py")
    installed = json.loads(stamp.read_text())
    if installed != {"source": manifest, "binary_sha256": sha256(TARGET)}:
        raise RuntimeError("genromfs installation does not match its source/binary stamp")
    subprocess.run([str(TARGET), "-h"], check=True, capture_output=True)
    print(f"Verified upstream genromfs {manifest['version']}: {TARGET}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"ROMFS tool setup stopped: {error}", file=sys.stderr)
        sys.exit(1)
