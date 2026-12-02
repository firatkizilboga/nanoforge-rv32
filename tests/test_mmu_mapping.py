"""Compile and exercise the real NuttX mapping loop against host table stubs."""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "os/nuttx/arch/risc-v/src/litex/litex_mm_init.c"


@unittest.skipUnless(SOURCE.is_file() and shutil.which("cc"), "NuttX sources and native C compiler required")
class MmuMappingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="chip-mmu-test-")
        cls.addClassCleanup(cls.temporary.cleanup)
        directory = Path(cls.temporary.name)
        source = SOURCE.read_text()
        start = source.index("static void map_region(")
        end = source.index("\n}", start) + 2
        (directory / "map_region.inc").write_text(source[start:end] + "\n")
        cls.program = directory / "mapping-test"
        subprocess.run([shutil.which("cc"), "-std=c99", "-Wall", "-Wextra", "-Werror",
                        "-I", str(directory), str(ROOT / "tests/mmu_mapping_harness.c"),
                        "-o", str(cls.program)], check=True, capture_output=True)

    def check_mapping(self, scenario):
        result = subprocess.run([str(self.program), str(scenario)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_legacy_aligned_regions(self):
        self.check_mapping(0)

    def test_page_pool_does_not_overwrite_kernel_mapping(self):
        self.check_mapping(1)

    def test_two_pages_crossing_boundary(self):
        self.check_mapping(2)

    def test_non_identity_unaligned_region(self):
        self.check_mapping(3)

    def test_adjacent_permissions_share_table(self):
        self.check_mapping(4)

    def test_zero_length_does_not_allocate(self):
        self.check_mapping(5)
