"""Export a built kernel, compile matching userspace, and package its ROMFS."""
import json
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

try:
    from .build_micropython import build as build_micropython
    from .reference_images import elf_report, verify_romfs
except ImportError:
    from build_micropython import build as build_micropython
    from reference_images import elf_report, verify_romfs

ROOT = Path(__file__).resolve().parents[1]


def build_applications(nuttx, apps, output, jobs, log):
    def run(command, cwd):
        command = list(map(str, command))
        print("Running:", " ".join(command), flush=True)
        log.write("\n$ " + " ".join(command) + "\n")
        log.flush()
        subprocess.run(command, cwd=cwd, stdout=log, stderr=subprocess.STDOUT, check=True)

    if shutil.which("flock") is None:
        raise RuntimeError("Missing flock; install with brew install flock")
    run(["make", f"-j{jobs}", "export", "CROSSDEV=riscv-none-elf-"], nuttx)
    version = next(line.split("=", 1)[1].strip('"')
                   for line in (nuttx / ".version").read_text().splitlines()
                   if line.startswith("CONFIG_VERSION_STRING="))
    run(["bash", "tools/mkimport.sh", "-z", "-x", nuttx / f"nuttx-export-{version}.tar.gz"], apps)
    command = ["make", f"-j{jobs}", "import", "CROSSDEV=riscv-none-elf-"]
    if not (apps / "libapps.a").is_file():
        command.insert(1, "-B")
    run(command, apps)
    python, python_report = build_micropython(apps / "import",
                                             ROOT / "build/micropython-tangnano20k", jobs)
    binaries = output / "apps"
    binaries.mkdir(exist_ok=True)
    programs = {}
    config = (nuttx / ".config").read_text().splitlines()
    if "CONFIG_SYSTEM_VI=y" in config and not (apps / "bin/vi").is_file():
        raise RuntimeError("Configured vi editor was not built")
    with tempfile.TemporaryDirectory(prefix="romfs-", dir=output) as temporary:
        staging = Path(temporary)
        for source in [*sorted((apps / "bin").iterdir()), python]:
            if source.is_file():
                programs[source.name] = elf_report(source)
                shutil.copy2(source, binaries / source.name)
                shutil.copy2(source, staging / source.name)
        shutil.copyfile(ROOT / "software/python/hello.py", staging / "hello.py")
        run([sys.executable, ROOT / "tools/setup_romfs.py"], ROOT)
        run([ROOT / "toolchains/host/bin/genromfs", "-f", output / "romfs.img",
             "-d", staging, "-V", "NanoApps"], ROOT)
        romfs = verify_romfs(output / "romfs.img", staging)
        if not romfs["files"].get("micropython", {}).get("executable"):
            raise RuntimeError("ROMFS does not contain executable MicroPython")
        limit = (1 if "CONFIG_NANO_GUI=y" in config else 2) * 1024 * 1024
        if romfs["file_bytes"] > limit:
            raise RuntimeError(f"Application ROMFS exceeds its {limit}-byte reservation")
    report = {"applications": programs, "micropython": python_report, "romfs": romfs,
              "tested_on_target": False,
              "kernel_config_sha256": hashlib.sha256((nuttx / ".config").read_bytes()).hexdigest(),
              "import_config_sha256": hashlib.sha256((apps / "import/.config").read_bytes()).hexdigest()}
    (output / "apps-sizes.json").write_text(json.dumps(report, indent=2) + "\n")
    return report
