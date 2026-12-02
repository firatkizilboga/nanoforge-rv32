"""Reproduce RX loss caused by acknowledging all events during IRQ masking."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from tools.apply_patches import apply_patch

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "os/nuttx/arch/risc-v/src/litex/litex_serial.c"
RELATIVE = Path("arch/risc-v/src/litex/litex_serial.c")


@unittest.skipUnless(SOURCE.exists() and shutil.which("cc"), "NuttX/native compiler required")
class LiteXUartTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="chip-uart-test-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.directory = Path(cls.temporary.name)
        cls.original = SOURCE.read_text()
        patched = cls.directory / RELATIVE
        patched.parent.mkdir(parents=True)
        patched.write_text(cls.original)
        apply_patch(cls.directory,
                    ROOT / "patches/nuttx-desktop/0002-litex-uart-preserve-rx-when-masking-interrupts.patch")
        cls.patched = patched.read_text()

    def compile_run(self, source, scenario):
        functions = []
        for declaration in ("static int up_receive(", "static void up_rxint(",
                            "static void up_txint("):
            start = source.rindex(declaration)  # Skip forward declarations.
            end = source.index("\n}", start) + 2
            functions.append(source[start:end])
        (self.directory / "uart_functions.inc").write_text("\n".join(functions))
        program = self.directory / "uart-test"
        compiled = subprocess.run([shutil.which("cc"), "-std=c99", "-Wall", "-Wextra", "-Werror",
                        "-I", str(self.directory), str(ROOT / "tests/litex_uart_harness.c"),
                        "-o", str(program)], capture_output=True, text=True)
        self.assertEqual(compiled.returncode, 0, compiled.stderr)
        return subprocess.run([str(program), str(scenario)], capture_output=True, text=True)

    def test_rx_mask_toggle_preserves_unread_fifo(self):
        result = self.compile_run(self.patched, 0)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_tx_mask_toggle_preserves_unread_fifo(self):
        result = self.compile_run(self.patched, 1)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_ping_survives_interleaved_rx_tx_mask_changes(self):
        result = self.compile_run(self.patched, 2)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_original_driver_loses_rx_when_masking(self):
        self.assertNotEqual(self.compile_run(self.original, 0).returncode, 0)

    def test_original_driver_loses_rx_when_transmitting(self):
        self.assertNotEqual(self.compile_run(self.original, 1).returncode, 0)

    def test_original_driver_corrupts_ping(self):
        self.assertNotEqual(self.compile_run(self.original, 2).returncode, 0)
