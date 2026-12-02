"""Check trace counters and repeatable upstream patch staging."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from tools.apply_patches import apply_patch, patch_series_applied

ROOT = Path(__file__).resolve().parents[1]


class DesktopTraceTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("cc"), "Native compiler needed")
    def test_actual_counter_implementation(self):
        with tempfile.TemporaryDirectory(prefix="chip-trace-test-") as directory:
            source = ROOT / "software/nuttx-apps/desktop"
            executable = Path(directory) / "trace"
            result = subprocess.run([shutil.which("cc"), "-std=c99", "-Wall", "-Wextra",
                                     "-Werror", "-I", str(source), str(source / "input_trace.c"),
                                     str(ROOT / "tests/input_trace_harness.c"), "-o", str(executable)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            output = subprocess.check_output([str(executable)], text=True)
            self.assertIn("bridge=2 down=1 window=2 down=1 queue=1 run=1 done=1", output)
            self.assertIn("action=1 hit=1 err=1 code=-16 last=(25,24,0) wnd=00001234", output)
            self.assertIn("Nano keys: send=1 window=1 term=1 widgets=0 ioctlerr=0", output)
            self.assertIn("first=68 wnd=00002345 terminal=00003456", output)
            self.assertIn("Nano terminal: accepted=6 readcalls=1 readbytes=1 writes=1 completed=1 errors=0", output)
            self.assertIn("input=00003456 reader=00003456 writer=00003456", output)

    def test_terminal_driver_diagnostic_patch(self):
        upstream = ROOT / "os/nuttx"
        files = ("graphics/nxterm/nxterm_driver.c", "graphics/nxterm/nxterm_kbdin.c")
        if not all((upstream / name).is_file() for name in files):
            self.skipTest("NuttX unavailable")
        with tempfile.TemporaryDirectory(prefix="chip-term-patch-") as directory:
            target = Path(directory)
            for name in files:
                (target / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(upstream / name, target / name)
            patch = ROOT / "patches/nuttx-desktop/0003-trace-nxterm-input-and-output.patch"
            self.assertEqual(apply_patch(target, patch), "applied")
            self.assertEqual(apply_patch(target, patch), "already applied")
            self.assertIn("CHIP_TRACE_TERM_READ_BYTES", (target / files[1]).read_text())
            self.assertIn("CHIP_TRACE_TERM_WRITE_DONE", (target / files[0]).read_text())

    def test_hooks_apply_to_pinned_apps_once_only(self):
        upstream = ROOT / "os/apps"
        if not upstream.exists():
            self.skipTest("Apps unavailable")
        with tempfile.TemporaryDirectory(prefix="chip-trace-patch-") as directory:
            target = Path(directory)
            files = ("graphics/nxwidgets/src/ccallback.cxx",
                     "graphics/nxwm/src/cwindowmessenger.cxx",
                     "graphics/nxwm/src/ctaskbar.cxx",
                     "graphics/nxwm/src/nxwm_main.cxx",
                     "system/readline/readline_common.c")
            for name in files:
                (target / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(upstream / name, target / name)
            patch = ROOT / "patches/apps-desktop/0001-trace-nxwm-click-dispatch.patch"
            self.assertEqual(apply_patch(target, patch), "applied")
            self.assertEqual(apply_patch(target, patch), "already applied")
            fix = ROOT / "patches/apps-desktop/0002-run-widget-work-in-desktop-task-group.patch"
            self.assertEqual(apply_patch(target, fix), "applied")
            self.assertEqual(apply_patch(target, fix), "already applied")
            content = (target / files[1]).read_text()
            self.assertNotIn("work_queue(USRWORK,", content)
            self.assertEqual(content.count("chip_ui_queue("), 3)
            self.assertTrue(patch_series_applied(target, [patch, fix]))
            self.assertEqual((target / files[1]).read_text(), content)
            keyboard = ROOT / "patches/apps-desktop/0003-trace-keyboard-window-and-terminal-delivery.patch"
            self.assertFalse(patch_series_applied(target, [patch, fix, keyboard]))
            self.assertEqual(apply_patch(target, keyboard), "applied")
            self.assertTrue(patch_series_applied(target, [patch, fix, keyboard]))
            mouse = ROOT / "patches/apps-desktop/0004-snapshot-mouse-events-and-start-in-nuttshell.patch"
            self.assertEqual(apply_patch(target, mouse), "applied")
            self.assertEqual(apply_patch(target, mouse), "already applied")
            self.assertTrue(patch_series_applied(target, [patch, fix, keyboard, mouse]))
            self.assertIn("chip_ui_mouse(", (target / files[0]).read_text())
            self.assertIn("if (chip_ui_is_worker()) return;", (target / files[1]).read_text())
            self.assertIn("startApplication(initial, false)", (target / files[3]).read_text())
            reader = ROOT / "patches/apps-desktop/0005-readline-echo-printable-keys-and-accept-carriage-return.patch"
            self.assertEqual(apply_patch(target, reader), "applied")
            self.assertTrue(patch_series_applied(target, [patch, fix, keyboard, mouse, reader]))
