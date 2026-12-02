"""Reject memory corruption hazards and the incompatible cached CPU."""
import copy
import json
from pathlib import Path
import unittest

from tools.boot_images import FLAT_GUI_REGIONS, check_flat_gui, check_gateware, check_images, check_kernel, check_stack_config

ROOT = Path(__file__).resolve().parents[1]


class BootImageTests(unittest.TestCase):
    def test_flat_gui_images_fit_without_a_romfs(self):
        check_images([("nuttx", 0x40000000, 200000, "firmware_image"),
                      ("opensbi", 0x40700000, 54000, "firmware"),
                      ("fdt", 0x407f0000, 2048, "fdt")], regions=FLAT_GUI_REGIONS)

    def test_flat_gui_load_cannot_overwrite_runtime_data(self):
        with self.assertRaisesRegex(ValueError, "reservation"):
            check_images([("nuttx", 0x40000000, 0x100001, "firmware_image")],
                         regions=FLAT_GUI_REGIONS)

    def test_flat_gui_heap_cannot_include_framebuffer(self):
        with self.assertRaisesRegex(ValueError, "reservation"):
            check_images([("heap", 0x40100000, 0x500001, "task_ram")],
                         regions=FLAT_GUI_REGIONS)

    def test_actual_flat_gui_reservations_and_builtins(self):
        path = ROOT / "build/nuttx-flat-gui-tangnano20k/nuttx"
        if not path.exists():
            self.skipTest("Flat GUI ELF unavailable")
        self.assertGreater(check_flat_gui(path)["flat_heap_available_bytes"], 4 * 1024 * 1024)
        with self.assertRaisesRegex(ValueError, "symbol mismatch"):
            check_kernel(path)

    def test_gui_dma_contract(self):
        path = ROOT / "build/tangnano20k-gui/csr.json"
        if not path.exists():
            self.skipTest("GUI gateware metadata unavailable")
        data = json.loads(path.read_text())
        check_gateware(data, gui=True)
        changed = copy.deepcopy(data)
        changed["constants"]["config_l2_size"] = 128
        with self.assertRaisesRegex(ValueError, "config_l2_size"):
            check_gateware(changed, gui=True)
        changed = copy.deepcopy(data)
        changed["csr_registers"]["video_framebuffer_dma_enable"]["addr"] += 4
        with self.assertRaisesRegex(ValueError, "register mismatch"):
            check_gateware(changed, gui=True)

    def test_python_stack_rejected_by_old_tls_limit(self):
        with self.assertRaisesRegex(ValueError, "exceeds aligned TLS"):
            check_stack_config(["CONFIG_TLS_ALIGNED=y", "CONFIG_TLS_LOG2_MAXSTACK=13"], 32768)

    def test_python_stack_fits_new_tls_limit(self):
        check_stack_config(["CONFIG_TLS_ALIGNED=y", "CONFIG_TLS_LOG2_MAXSTACK=15"], 32768)

    def test_valid_nonoverlapping_images(self):
        check_images([("kernel", 0x40000000, 150000, "kernel_image"),
                      ("apps", 0x40500000, 400000, "romfs"),
                      ("firmware", 0x40700000, 54000, "firmware"),
                      ("fdt", 0x407f0000, 2048, "fdt")])

    def test_rejects_oversized_image(self):
        with self.assertRaisesRegex(ValueError, "reservation"):
            check_images([("apps", 0x40500000, 0x200001, "romfs")])

    def test_rejects_overlapping_loads(self):
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            check_images([("first", 0x40500000, 8192, "romfs"),
                          ("second", 0x40501000, 8192, "romfs")])

    def test_rejects_out_of_ram(self):
        with self.assertRaisesRegex(ValueError, "outside SDRAM"):
            check_images([("old arty firmware", 0x40f00000, 54000, "firmware")])

    def test_rejects_misaligned_load(self):
        with self.assertRaisesRegex(ValueError, "misaligned"):
            check_images([("kernel", 0x40000004, 150000, "kernel_image")])

    def test_cached_gateware_is_rejected_for_boot(self):
        path = ROOT / "build/tangnano20k-smoke/csr.json"
        if not path.exists():
            self.skipTest("cached gateware metadata unavailable")
        data = json.loads(path.read_text())
        with self.assertRaisesRegex(ValueError, "compressed"):
            check_gateware(data)
        check_gateware(data, require_compressed=False)
        # Zicsr contains a c, but does not implement compressed instructions.
        modified = copy.deepcopy(data)
        modified["constants"]["config_cpu_isa"] = "rv32ima_zicsr_zifencei"
        with self.assertRaisesRegex(ValueError, "compressed"):
            check_gateware(modified)

    def test_wrong_peripheral_address_is_rejected(self):
        path = ROOT / "build/tangnano20k-smoke/csr.json"
        if not path.exists():
            self.skipTest("cached gateware metadata unavailable")
        data = json.loads(path.read_text())
        data["csr_bases"]["uart"] = 0xf0001000
        with self.assertRaisesRegex(ValueError, "peripheral"):
            check_gateware(data, require_compressed=False)

    def test_reference_kernel_is_rejected_for_nano(self):
        path = ROOT / "build/reference/nuttx"
        if not path.exists():
            self.skipTest("reference ELF unavailable")
        with self.assertRaisesRegex(ValueError, "symbol mismatch"):
            check_kernel(path)

    def test_actual_nano_kernel_reservations(self):
        path = ROOT / "build/nuttx-tangnano20k/nuttx"
        if not path.exists():
            self.skipTest("Nano ELF unavailable")
        self.assertGreater(check_kernel(path)["kernel_heap_available_bytes"], 65536)
