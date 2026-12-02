"""Reject the configuration which failed NxTerm registration on the board."""
import unittest

from tools.package_gui_boot import check_font_config


class GuiFontTests(unittest.TestCase):
    def setUp(self):
        self.config = ["# CONFIG_NXFONTS_DISABLE_16BPP is not set",
                       "CONFIG_NXFONT_X11_MISC_FIXED_8X13=y",
                       "CONFIG_EXAMPLES_NXTERM_FONTID=35"]

    def test_rgb565_font_configuration(self):
        check_font_config(self.config)

    def test_enabled_framebuffer_but_disabled_font_renderer_rejected(self):
        self.config[0] = "CONFIG_NXFONTS_DISABLE_16BPP=y"
        self.config.append("# CONFIG_NX_DISABLE_16BPP is not set")
        with self.assertRaisesRegex(ValueError, "NXFONTS_DISABLE_16BPP"):
            check_font_config(self.config)

    def test_wrong_selected_font_rejected(self):
        self.config[2] = "CONFIG_EXAMPLES_NXTERM_FONTID=1"
        with self.assertRaisesRegex(ValueError, "FONTID"):
            check_font_config(self.config)
