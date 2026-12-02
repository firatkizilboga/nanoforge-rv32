"""Safety checks for reference builds, without invoking a compiler."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import build_reference


class ReferenceSafetyTests(unittest.TestCase):
    def test_unexpected_configuration_is_preserved(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = root / ".config"
            config.write_text('CONFIG_ARCH_BOARD="some_other_board"\n')
            before = config.read_bytes()
            with patch.object(build_reference, "NUTTX", root), \
                 patch.object(build_reference, "run") as run:
                with self.assertRaisesRegex(RuntimeError, "Preserving"):
                    build_reference.build_nuttx(1, root / "unused.log")
                run.assert_not_called()
            self.assertEqual(config.read_bytes(), before)

    def test_failed_command_reports_log(self):
        with tempfile.TemporaryDirectory() as temporary:
            log = Path(temporary) / "failure.log"
            with patch.object(build_reference.subprocess, "run") as run:
                run.return_value.returncode = 2
                with self.assertRaisesRegex(RuntimeError, "failure.log"):
                    build_reference.run(["make", "bad-target"], Path(temporary), log)
            self.assertIn("make bad-target", log.read_text())


if __name__ == "__main__":
    unittest.main()
