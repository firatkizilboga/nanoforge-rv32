#!/usr/bin/env python3
"""Build the upstream Nano 20K SoC with BIOS; never program hardware."""

import argparse
import hashlib
import json
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cached-cpu", action="store_true",
                        help="Use cached RV32IMA RTL, NOT the intended RV32IMAC CPU.")
    parser.add_argument("--sys-clk-freq", type=int, default=48_000_000)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--video", choices=("none", "framebuffer"), default="none")
    args = parser.parse_args()
    if args.sys_clk_freq <= 0:
        parser.error("--sys-clk-freq must be positive")

    # Keep first-generation Scala downloads inside the ignored build directory.
    cache = ROOT / "build/cache"
    (cache / "tmp").mkdir(parents=True, exist_ok=True)
    java_options = " ".join([
        f"-Djava.io.tmpdir={cache}/tmp",
        f"-Dsbt.boot.directory={cache}/sbt/boot",
        f"-Dsbt.global.base={cache}/sbt/global",
        f"-Dsbt.ivy.home={cache}/ivy",
        f"-Dsbt.coursier.home={cache}/coursier",
    ])
    os.environ["JDK_JAVA_OPTIONS"] = (
        os.environ.get("JDK_JAVA_OPTIONS", "") + " " + java_options
    ).strip()
    os.environ.setdefault("COURSIER_CACHE", str(cache / "coursier"))

    subprocess.run([sys.executable, str(ROOT / "tools/apply_patches.py"),
                    "--repo", "litex-boards"], check=True)

    from litex.build.log import BuildLogTee
    from litex.soc.cores.cpu.vexriscv_smp import VexRiscvSMP
    from litex.soc.integration.builder import Builder
    from litex_boards.targets.sipeed_tang_nano_20k import BaseSoC

    if args.video == "framebuffer":
        if args.cached_cpu:
            parser.error("The graphical NuttX build requires RV32IMAC")
        # Reserve existing peripheral positions so adding video cannot move
        # the NuttX/OpenSBI UART or timer registers.
        BaseSoC.csr_map = {"buttons": 0, "ctrl": 1, "identifier_mem": 2,
                          "leds": 3, "sdram": 4, "timer0": 5, "uart": 6,
                          "video_framebuffer": 7, "video_framebuffer_vtg": 8}

    # These are existing LiteX CPU configuration parameters, not custom RTL.
    VexRiscvSMP.cpu_count = 1
    VexRiscvSMP.with_rvc = not args.cached_cpu
    VexRiscvSMP.wishbone_memory = True
    VexRiscvSMP.hardware_breakpoints = 0

    output = (args.output_dir or ROOT / "build" / (
        "tangnano20k-gui" if args.video == "framebuffer" else
        "tangnano20k-smoke" if args.cached_cpu else "tangnano20k"
    )).resolve()
    logging.basicConfig(level=logging.INFO)
    with BuildLogTee(str(output / "litex.log")):
        print("CPU ISA:", "RV32IMA (cached smoke test)" if args.cached_cpu else "RV32IMAC")
        soc = BaseSoC(
            toolchain="apicula",
            sys_clk_freq=args.sys_clk_freq,
            cpu_type="vexriscv_smp",
            cpu_variant="standard",
            integrated_rom_size=0x20000,  # Auto-resized to the compiled BIOS.
            integrated_sram_size=0x2000,
            uart_baudrate=115200,
            with_video_framebuffer=args.video == "framebuffer",
        )
        # Reuse the already generated CPU with the exact same parameterized
        # cluster name. LiteX searches its pythondata directory for cached RTL.
        # This avoids repeating Scala generation when only peripherals change.
        if args.video == "framebuffer":
            from litex import get_data_mod
            VexRiscvSMP.generate_cluster_name()
            name = VexRiscvSMP.cluster_name + ".v"
            generated = ROOT / "build/tangnano20k/gateware" / name
            cached = Path(get_data_mod("cpu", "vexriscv_smp").data_location) / name
            if generated.is_file() and not cached.exists():
                shutil.copy2(generated, cached)
                print(f"Cached existing CPU RTL: {name}")
        builder = Builder(soc, output_dir=str(output), build_log=False)
        # Unlike the stock target's default, a reported timing failure is fatal.
        builder.build(timingstrict=True, seed=args.seed)
        bitstream = Path(builder.get_bitstream_filename(mode="sram"))
        if not bitstream.is_file() or bitstream.stat().st_size == 0:
            raise RuntimeError(f"Missing or empty bitstream: {bitstream}")
        csr = output / "csr.json"
        manifest = {"rvc": not args.cached_cpu, "clock_hz": args.sys_clk_freq,
                    "video": args.video,
                    "strict_timing_passed": True, "seed": args.seed,
                    "bitstream": str(bitstream.relative_to(output)),
                    "bitstream_sha256": hashlib.sha256(bitstream.read_bytes()).hexdigest(),
                    "csr_sha256": hashlib.sha256(csr.read_bytes()).hexdigest()}
        (output / "build-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        print(f"Bitstream generated: {bitstream}")
        print("BIOS only. NuttX, SDRAM operation, and physical I/O are not validated.")


if __name__ == "__main__":
    main()
