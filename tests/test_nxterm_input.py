"""Check actual NxTerm driver buffering and its desktop diagnostic hooks."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from tools.apply_patches import apply_patch

ROOT = Path(__file__).resolve().parents[1]


class NxTermInputTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("cc"), "Native compiler required")
    def test_buffering_and_waiter_wakeup_with_driver_hooks(self):
        relative = Path("graphics/nxterm/nxterm_kbdin.c")
        upstream = ROOT / "os/nuttx"
        if not (upstream / relative).is_file():
            self.skipTest("NuttX source unavailable")
        with tempfile.TemporaryDirectory(prefix="chip-nxterm-test-") as directory:
            target = Path(directory)
            for name in (relative, Path("graphics/nxterm/nxterm_driver.c")):
                (target / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(upstream / name, target / name)
            apply_patch(target, ROOT / "patches/nuttx-desktop/0003-trace-nxterm-input-and-output.patch")
            source = (target / relative).read_text()
            functions = []
            for declaration in ("ssize_t nxterm_read(", "void nxterm_kbdin("):
                start = source.index(declaration)
                end = source.index("\n}", start) + 2
                functions.append(source[start:end])
            (target / "nxterm_input_functions.inc").write_text("\n".join(functions))
            executable = target / "nxterm-test"
            result = subprocess.run([
                shutil.which("cc"), "-std=c99", "-Wall", "-Wextra", "-Werror",
                "-Wno-sign-compare",  # Existing signed/unsigned comparison in upstream read loop.
                "-I", str(target), "-I", str(ROOT / "software/nuttx-apps/desktop"),
                str(ROOT / "tests/nxterm_input_harness.c"), "-o", str(executable)],
                capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            result = subprocess.run([str(executable)], capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
