"""Exercise the desktop pthread queue, not the kernel worker or physical NX."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class UiWorkerTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("cc"), "Native compiler needed")
    def test_order_capacity_and_shared_descriptor_context(self):
        with tempfile.TemporaryDirectory(prefix="chip-ui-worker-") as directory:
            source = ROOT / "software/nuttx-apps/desktop"
            executable = Path(directory) / "worker"
            result = subprocess.run([shutil.which("cc"), "-std=c99", "-Wall", "-Wextra",
                                     "-Werror", "-pthread", "-DCHIP_UI_STACKSIZE=32768",
                                     "-I", str(source), str(source / "ui_worker.c"),
                                     str(ROOT / "tests/ui_worker_harness.c"), "-o", str(executable)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            result = subprocess.run([str(executable)], capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
