"""Reproduce absent raw-terminal echo/CR submission in the pinned line reader."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from tools.apply_patches import apply_patch

ROOT = Path(__file__).resolve().parents[1]
RELATIVE = Path("system/readline/readline_common.c")


@unittest.skipUnless(shutil.which("cc"), "Native compiler required")
class DesktopReadlineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = ROOT / "os/apps" / RELATIVE
        if not source.is_file():
            raise unittest.SkipTest("Apps source unavailable")
        cls.temporary = tempfile.TemporaryDirectory(prefix="chip-readline-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.target = Path(cls.temporary.name)
        (cls.target / RELATIVE).parent.mkdir(parents=True)
        shutil.copy2(source, cls.target / RELATIVE)
        cls.original = source.read_text()
        patch = ROOT / "patches/apps-desktop/0005-readline-echo-printable-keys-and-accept-carriage-return.patch"
        apply_patch(cls.target, patch)
        cls.patched = (cls.target / RELATIVE).read_text()

    def compile_run(self, source, enter, edit=True):
        # Keep the entire implementation after its includes, not a rewritten
        # parser; provide only platform definitions and byte callbacks natively.
        body = source.split('#include "readline.h"', 1)[1]
        (self.target / "readline_common_body.inc").write_text(body)
        program = self.target / "readline-test"
        command = [shutil.which("cc"), "-std=c99", "-Wall", "-Wextra", "-Werror",
                   "-I", str(self.target), str(ROOT / "tests/readline_harness.c"), "-o", str(program)]
        if not edit:
            command.insert(1, "-DCHIP_NO_EDIT")
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return subprocess.run([str(program), str(enter)], capture_output=True, text=True, timeout=5)

    def test_original_ignores_raw_cr_enter(self):
        result = self.compile_run(self.original, 0)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Enter did not submit", result.stderr)

    def test_original_does_not_echo_printable_input(self):
        result = self.compile_run(self.original, 1)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not echoed", result.stderr)

    def test_patched_echoes_and_submits_cr(self):
        result = self.compile_run(self.patched, 0)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_patched_echoes_and_submits_lf(self):
        result = self.compile_run(self.patched, 1)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_nonediting_configuration_also_echoes(self):
        result = self.compile_run(self.patched, 0, edit=False)
        self.assertEqual(result.returncode, 0, result.stderr)
