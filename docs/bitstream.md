# Initial FPGA bitstream

## Scope

Target: assumed Sipeed Tang Nano 20K, GW2AR-LV18QN88C8/I7, 27 MHz input,
48 MHz system clock. Confirm the actual board before programming it.

The build reuses the pinned upstream LiteX board target and VexRiscv-SMP IP.
It includes one CPU core, 4 KiB instruction and data caches, MMU, Wishbone
memory path, CLINT/PLIC, 8 KiB SRAM, the board's 8 MiB SDRAM interface,
UART at 115200 baud, timer, buttons, LEDs, and the LiteX BIOS ROM.
It does not include NuttX, OpenSBI, HDMI, keyboard, SD card, or UART networking.
No custom RTL or OS implementation was needed for this build.

## Reproduce

From the project root:

```sh
source tools/activate.sh
python3 tools/build_bitstream.py
```

This selects RV32IMAC and generates its CPU RTL using sbt/JDK 17. The first
run needs network access for Scala/Maven dependencies. Caches are kept under
`build/cache/`. In this agent session it fails with `UnknownHostException`
for Maven/sbt repositories; rebooting did not change the observed failure.

For a separate offline synthesis/place-and-route test:

```sh
python3 tools/build_bitstream.py --cached-cpu
```

This explicitly selects cached RV32IMA RTL: no compressed instructions and
no hardware breakpoints. It is not a substitute for the intended RV32IMAC
configuration. Both commands build the BIOS and use the Apicula backend with
strict nextpnr timing checks, seed 1. They never load or flash a board.
`--output-dir`, `--sys-clk-freq`, and `--seed` allow controlled build experiments.

## Results on 2026-10-21

The cached RV32IMA build completed with exit code 0, producing a 6.9 MiB
`.fs` bitstream after synthesis and strict place-and-route at 48 MHz.
The slowest reported clock achieved 80.19 MHz in nextpnr's model;
the design remains configured for 48 MHz, and this is not a measured clock
limit on hardware.

Final utilization from the nextpnr JSON report:

| Resource | Used / available | Usage |
| --- | --- | --- |
| LUT4 | 11,335 / 20,736 | 54.7% |
| DFF | 4,945 / 15,552 | 31.8% |
| Block RAM | 20 / 46 | 43.5% |
| 18x18 multipliers | 4 / 48 | 8.3% |

These are final report values, not the different counts printed earlier at
packing. Resource/timing results apply only to this cached CPU configuration.
The BIOS ELF attributes confirm RV32IMA without compressed instructions.
Source/Python and host toolchain checks passed again; the build helper's help,
syntax, and invalid-frequency rejection were also checked.

## Artifacts

The cached build outputs go under `build/tangnano20k-smoke/`:

- `gateware/sipeed_tang_nano_20k.fs`: Gowin bitstream.
- `gateware/sipeed_tang_nano_20k.v`: generated SoC Verilog.
- `gateware/sipeed_tang_nano_20k.cst`: pin constraints.
- `gateware/sipeed_tang_nano_20k.rpt`: Yosys synthesis log.
- `gateware/sipeed_tang_nano_20k.report`: nextpnr JSON timing/resource report.
- `gateware/sipeed_tang_nano_20k_routed.json`: placed/routed design.
- `software/bios/bios.bin` and `bios.elf`: BIOS binaries embedded into ROM.
- `csr.csv` and `csr.json`: generated hardware register and memory maps.
- `litex.log`: complete build output.

The intended RV32IMAC build uses `build/tangnano20k/` instead. Build artifacts
are ignored by version control; sources and tool versions are in the lock files.

## Validation limits

A generated bitstream and passing nextpnr timing report do not prove boot,
SDRAM reliability, UART operation, pin compatibility, or NuttX support.
External SDRAM I/O timing and reset behavior require further review and real
hardware tests. The current upstream board target also marks its SDRAM model
selection with a FIXME. Yosys reports undriven internal cache/fence signals in
the cached CPU RTL; this build is not a warning-free functional validation.
The packer reports missing optional acceleration modules, but can run without
them. No hardware was connected or programmed.
