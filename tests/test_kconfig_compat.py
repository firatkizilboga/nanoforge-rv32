"""Exercise the deliberately limited NuttX host-configuration adapter."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


TOOL = Path(__file__).resolve().parents[1] / "tools/compat/kconfig-tweak"


class KconfigCompatTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.config = Path(self.directory.name) / ".config"
        self.config.write_text('CONFIG_OTHER="preserve"\n# CONFIG_FOO is not set\n')

    def run_tool(self, *arguments):
        return subprocess.run([sys.executable, str(TOOL), "--file", str(self.config),
                               *arguments], capture_output=True, text=True)

    def test_enable_preserves_unrelated_symbols(self):
        self.assertEqual(self.run_tool("--enable", "CONFIG_FOO").returncode, 0)
        self.assertEqual(self.config.read_text(), 'CONFIG_OTHER="preserve"\nCONFIG_FOO=y\n')

    def test_disable_and_prefix_normalization(self):
        self.assertEqual(self.run_tool("-e", "FOO").returncode, 0)
        self.assertEqual(self.run_tool("-d", "FOO").returncode, 0)
        self.assertIn("# CONFIG_FOO is not set\n", self.config.read_text())

    def test_repeated_assignments_do_not_duplicate(self):
        self.run_tool("-e", "FOO")
        self.run_tool("-e", "FOO")
        self.assertEqual(self.config.read_text().count("CONFIG_FOO"), 1)

    def test_unsupported_operation_does_not_modify(self):
        before = self.config.read_text()
        self.assertNotEqual(self.run_tool("--set-str", "FOO", "bar").returncode, 0)
        self.assertEqual(self.config.read_text(), before)

    def test_invalid_symbol_does_not_modify(self):
        before = self.config.read_text()
        self.assertNotEqual(self.run_tool("--enable", "FOO\nCONFIG_BAD").returncode, 0)
        self.assertEqual(self.config.read_text(), before)


if __name__ == "__main__":
    unittest.main()
