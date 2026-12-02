"""Check real RGB565 copy geometry/readback; no physical SDRAM or DMA model."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from tools.apply_patches import apply_patch

ROOT = Path(__file__).resolve().parents[1]
RELATIVE = Path("graphics/nxglib/fb/nxglib_copyrectangle.c")


@unittest.skipUnless(shutil.which("cc"), "Native compiler required")
class FramebufferCopyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        upstream = ROOT / "os/nuttx"
        if not (upstream / RELATIVE).is_file():
            raise unittest.SkipTest("NuttX unavailable")
        cls.temporary = tempfile.TemporaryDirectory(prefix="chip-fb-copy-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.target = Path(cls.temporary.name)
        (cls.target / RELATIVE).parent.mkdir(parents=True)
        shutil.copy2(upstream / RELATIVE, cls.target / RELATIVE)
        patch = ROOT / "patches/nuttx-desktop/0004-check-rgb565-bitmap-copy-readback.patch"
        apply_patch(cls.target, patch)
        if apply_patch(cls.target, patch) != "already applied":
            raise AssertionError("Readback patch is not idempotent")
        source = (cls.target / RELATIVE).read_text()
        body = source.split('#include "nxglib_bitblit.h"', 1)[1]
        (cls.target / "framebuffer_copy_body.inc").write_text(body)
        macros = (upstream / "graphics/nxglib/nxglib_bitblit.h").read_text()
        macros = macros.split("#else /* NXGLIB_BITSPERPIXEL == 16 || NXGLIB_BITSPERPIXEL == 32 */", 1)[1]
        macros = macros.split("#ifdef CONFIG_NX_ANTIALIASING", 1)[0]
        (cls.target / "nxglib_pixels.inc").write_text(macros.replace("NXGL_MEMCPY", "NXGL_REAL_MEMCPY"))

    def compile_run(self, inject):
        source = ROOT / "software/nuttx-apps/desktop"
        executable = self.target / "fb-test"
        result = subprocess.run([
            shutil.which("cc"), "-std=c99", "-Wall", "-Wextra", "-Werror",
            "-I", str(self.target), "-I", str(source),
            str(source / "input_trace.c"), str(ROOT / "tests/framebuffer_copy_harness.c"),
            "-o", str(executable)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = subprocess.run([str(executable), str(inject)], capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_actual_rgb565_copy_preserves_geometry_and_source(self):
        self.assertIn("Nano framebuffer: rows=13 pixels=104 mismatches=0", self.compile_run(0))

    def test_readback_detects_deliberate_pixel_copy_fault(self):
        output = self.compile_run(1)
        self.assertIn("Nano framebuffer: rows=13 pixels=104 mismatches=13", output)
        self.assertIn("first=(3,4) expected=1042 actual=1043", output)
