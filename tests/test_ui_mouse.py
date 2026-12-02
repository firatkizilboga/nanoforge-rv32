"""Exercise the real mouse adapter with delayed work and a mock widget control."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class UiMouseTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("c++"), "Native C++ compiler needed")
    def test_queued_press_and_release_keep_independent_state(self):
        with tempfile.TemporaryDirectory(prefix="chip-ui-mouse-") as directory:
            source = ROOT / "software/nuttx-apps/desktop"
            executable = Path(directory) / "mouse"
            result = subprocess.run([
                shutil.which("c++"), "-std=c++11", "-Wall", "-Wextra", "-Werror",
                "-I", str(ROOT / "tests/mocks"), "-I", str(source),
                str(source / "ui_mouse.cxx"), str(ROOT / "tests/ui_mouse_harness.cxx"),
                "-o", str(executable)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            result = subprocess.run([str(executable)], capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
