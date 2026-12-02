"""Reproduce the first hardware boot's shared-page-table cleanup fault."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "os/nuttx/arch/risc-v/src/common/riscv_addrenv.c"


@unittest.skipUnless(SOURCE.exists() and shutil.which("cc"), "NuttX and native compiler required")
class AddrenvDestroyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="chip-destroy-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.directory = Path(cls.temporary.name)
        content = SOURCE.read_text()
        start = content.index("int up_addrenv_destroy(")
        end = content.index("\n}", start) + 2
        cls.function = content[start:end]

    def compile_run(self, function, scenario):
        (self.directory / "destroy.inc").write_text(function)
        program = self.directory / "destroy-test"
        subprocess.run([shutil.which("cc"), "-std=c99", "-Wall", "-Wextra", "-Werror",
                        "-I", str(self.directory), str(ROOT / "tests/addrenv_destroy_harness.c"),
                        "-o", str(program)], check=True, capture_output=True)
        return subprocess.run([str(program), str(scenario)], capture_output=True, text=True)

    def test_private_pages_reclaimed_shared_kernel_untouched(self):
        result = self.compile_run(self.function, 0)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_partial_allocation_reclaims_only_root(self):
        result = self.compile_run(self.function, 1)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_empty_environment(self):
        result = self.compile_run(self.function, 2)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_original_destructor_reproduces_ownership_failure(self):
        original = subprocess.check_output(["git", "show", "HEAD:arch/risc-v/src/common/riscv_addrenv.c"],
                                           cwd=ROOT / "os/nuttx", text=True)
        start = original.index("int up_addrenv_destroy(")
        end = original.index("\n}", start) + 2
        result = self.compile_run(original[start:end], 0)
        self.assertNotEqual(result.returncode, 0)
