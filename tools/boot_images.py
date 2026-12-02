"""Memory and gateware checks for the Nano serial boot package."""
import re
from pathlib import Path
from elftools.elf.elffile import ELFFile

RAM_START = 0x40000000
RAM_END = 0x40800000
REGIONS = {
    "kernel_image": (0x40000000, 0x40080000),
    "kernel_data": (0x40080000, 0x40100000),
    "application_pages": (0x40100000, 0x40500000),
    "romfs": (0x40500000, 0x40700000),
    "firmware": (0x40700000, 0x407f0000),
    "fdt": (0x407f0000, 0x40800000),
}
GUI_REGIONS = {**REGIONS, "romfs": (0x40500000, 0x40600000),
               "framebuffer": (0x40600000, 0x40700000)}
FLAT_GUI_REGIONS = {
    "firmware_image": (0x40000000, 0x40100000),
    "task_ram": (0x40100000, 0x40600000),
    "framebuffer": (0x40600000, 0x40700000),
    "firmware": REGIONS["firmware"],
    "fdt": REGIONS["fdt"],
}


def check_stack_config(config, requested):
    if "CONFIG_TLS_ALIGNED=y" in config:
        bits = next((int(line.split("=", 1)[1]) for line in config
                     if line.startswith("CONFIG_TLS_LOG2_MAXSTACK=")), 0)
        if requested > (1 << bits):
            raise ValueError(f"Requested {requested}-byte stack exceeds aligned TLS limit {1 << bits}")


def check_images(images, gui=False, regions=None):
    """images: (name, address, byte size, reservation); reject invalid loads."""
    ranges = []
    for name, address, size, region in images:
        start, end = (regions if regions is not None else GUI_REGIONS if gui else REGIONS)[region]
        if size <= 0 or address % 4096:
            raise ValueError(f"Empty or misaligned image: {name}")
        if not RAM_START <= address < address + size <= RAM_END:
            raise ValueError(f"Image outside SDRAM: {name}")
        if not start <= address < address + size <= end:
            raise ValueError(f"Image exceeds {region} reservation: {name}")
        ranges.append((address, address + size, name))
    ranges.sort()
    for left, right in zip(ranges, ranges[1:]):
        if left[1] > right[0]:
            raise ValueError(f"Overlapping images: {left[2]} and {right[2]}")


def symbols(path):
    with Path(path).open("rb") as stream:
        table = ELFFile(stream).get_section_by_name(".symtab")
        if table is None:
            raise ValueError(f"Missing ELF symbols: {path}")
        return {symbol.name: int(symbol["st_value"]) for symbol in table.iter_symbols()}


def check_kernel(path, gui=False):
    expected = {"__kflash_start": 0x40000000, "__kflash_size": 0x80000,
                "__ksram_start": 0x40080000, "__ksram_size": 0x80000,
                "__ksram_end": 0x40100000, "__pgheap_start": 0x40100000,
                "__pgheap_size": 0x400000, "__ramdisk_start": 0x40500000,
                "__ramdisk_size": 0x100000 if gui else 0x200000,
                "__ramdisk_end": 0x40600000 if gui else 0x40700000}
    actual = symbols(path)
    for name, value in expected.items():
        if actual.get(name) != value:
            raise ValueError(f"Kernel linker symbol mismatch: {name}")
    if actual["_ebss"] + 2048 + 65536 > actual["__ksram_end"]:
        raise ValueError("Insufficient kernel heap after idle stack")
    with Path(path).open("rb") as stream:
        elf = ELFFile(stream)
        if elf["e_entry"] != RAM_START:
            raise ValueError("Kernel entry point mismatch")
        for segment in elf.iter_segments():
            if segment["p_type"] != "PT_LOAD":
                continue
            start, length = segment["p_vaddr"], segment["p_memsz"]
            region = REGIONS["kernel_data" if segment["p_flags"] & 2 else "kernel_image"]
            if not region[0] <= start <= start + length <= region[1]:
                raise ValueError("Kernel runtime segment exceeds its reservation")
            if segment["p_filesz"]:
                address = segment["p_paddr"]
                if not RAM_START <= address < address + segment["p_filesz"] <= 0x40080000:
                    raise ValueError("Kernel load segment exceeds code reservation")
    return {"kernel_heap_available_bytes": actual["__ksram_end"] - actual["_ebss"] - 2048}


def check_flat_gui(path, desktop=False):
    actual = symbols(path)
    for name, value in {"__flat_image_start": 0x40000000,
                        "__flat_image_end": 0x40100000,
                        "__flat_data_start": 0x40100000,
                        "__flat_ram_end": 0x40600000,
                        "__framebuffer_start": 0x40600000,
                        "__framebuffer_end": 0x40700000}.items():
        if actual.get(name) != value:
            raise ValueError(f"Flat GUI linker symbol mismatch: {name}")
    commands = ("desktop_main", "nxwm_main", "micropython_main",
                "chip_trace_record", "chip_trace_report", "chip_ui_queue",
                "chip_ui_worker_start", "chip_ui_is_worker", "chip_ui_mouse",
                "chip_fb_verify") if desktop else (
        "nxterm_main", "nxhello_main")
    for name in ("nsh_main", "hello_main", "vi_main", *commands):
        if name not in actual:
            raise ValueError(f"Missing built-in GUI command: {name}")
    heap = actual["__flat_ram_end"] - actual["_ebss"] - 8192
    if heap < 65536:
        raise ValueError("Insufficient flat GUI heap after idle stack")
    with Path(path).open("rb") as stream:
        elf = ELFFile(stream)
        if elf["e_entry"] != RAM_START or actual.get("__start") != RAM_START:
            raise ValueError("Flat GUI entry point mismatch")
        for segment in elf.iter_segments():
            if segment["p_type"] != "PT_LOAD":
                continue
            start, size = segment["p_vaddr"], segment["p_memsz"]
            region = FLAT_GUI_REGIONS["task_ram" if segment["p_flags"] & 2 else "firmware_image"]
            if not region[0] <= start <= start + size <= region[1]:
                raise ValueError("Flat GUI runtime segment exceeds its reservation")
            if segment["p_filesz"]:
                address = segment["p_paddr"]
                if not RAM_START <= address < address + segment["p_filesz"] <= 0x40100000:
                    raise ValueError("Flat GUI load segment exceeds image reservation")
    return {"flat_heap_available_bytes": heap}


def check_gateware(data, require_compressed=True, gui=False):
    constants = data["constants"]
    for name, value in {"config_clock_frequency": 48000000, "config_cpu_count": 1,
                        "config_cpu_dcache_size": 4096, "config_cpu_icache_size": 4096,
                        "config_csr_data_width": 32, "config_csr_alignment": 32,
                        "uart_interrupt": 1, "timer0_interrupt": 2}.items():
        if constants.get(name) != value:
            raise ValueError(f"Gateware constant mismatch: {name}")
    isa = constants.get("config_cpu_isa", "")
    # LiteX represents these CPUs as rv32i2p0_ma or rv32i2p0_mac.
    parts = isa.removeprefix("rv32").split("_")
    extensions = "".join(re.sub(r"[0-9p]", "", part) for part in parts
                         if re.fullmatch(r"[imafdc0-9p]+", part))
    if not isa.startswith("rv32") or not set("ima").issubset(extensions):
        raise ValueError("Gateware is not the required RV32IMA CPU")
    if require_compressed and "c" not in extensions:
        raise ValueError("Gateware lacks compressed instructions required by NuttX")
    for name, value in {"uart": 0xf0003000, "timer0": 0xf0002800, "ctrl": 0xf0000800}.items():
        if data["csr_bases"].get(name) != value:
            raise ValueError(f"Gateware peripheral mismatch: {name}")
    for name, bounds in {"main_ram": (RAM_START, 0x800000),
                         "clint": (0xf0010000, 0x10000),
                         "plic": (0xf0c00000, 0x400000)}.items():
        memory = data["memories"].get(name, {})
        if (memory.get("base"), memory.get("size")) != bounds:
            raise ValueError(f"Gateware memory mismatch: {name}")
    if gui:
        # LiteX omits CONFIG_L2_SIZE entirely when that cache is disabled.
        if constants.get("config_l2_size", 0) != 0:
            raise ValueError("Framebuffer constant mismatch: config_l2_size")
        for name, value in {"video_framebuffer_base": 0x40600000,
                            "video_framebuffer_hres": 640,
                            "video_framebuffer_vres": 480,
                            "video_framebuffer_depth": 16}.items():
            if constants.get(name) != value:
                raise ValueError(f"Framebuffer constant mismatch: {name}")
        for name, address in {"video_framebuffer_dma_base": 0xf0003800,
                              "video_framebuffer_dma_length": 0xf0003804,
                              "video_framebuffer_dma_enable": 0xf0003808,
                              "video_framebuffer_dma_loop": 0xf0003810,
                              "video_framebuffer_vtg_enable": 0xf0004000}.items():
            if data["csr_registers"].get(name, {}).get("addr") != address:
                raise ValueError(f"Framebuffer register mismatch: {name}")
    return isa
