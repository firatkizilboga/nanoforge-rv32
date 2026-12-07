# NanoForge RV32

NanoForge RV32 runs Apache NuttX on a Tang Nano 20K FPGA with a LiteX SoC
and an MMU-equipped VexRiscv RV32IMAC core. On the board, the kernel boots
to a UART shell and runs a separately loaded C program.

## Project decisions

| Component | Working choice |
| --- | --- |
| Board | Confirmed Tang Nano 20K; JTAG identifies Gowin GW2A(R)-18(C) |
| SoC framework | LiteX, using existing CPU and peripheral implementations |
| CPU | VexRiscv-SMP, initially one core |
| CPU features | RV32IMAC, instruction/data caches, MMU, and privilege modes |
| Operating system | Apache NuttX; target a kernel build with separately compiled applications |
| Initial interface | UART shell, then concurrent console and network channels |
| Network link | Framed IP packets over UART to an internet-connected host |
| Video | Separate flat-build NX/NxTerm and NxWM desktop profiles over LiteX HDMI framebuffer |

The main development work will be the NuttX board port, boot and toolchain
configuration, serial multiplexing, the host gateway, and applications.

## Current phase

The RV32IMAC SoC and custom NuttX kernel/UART profile have booted on the board:
NSH and a separately loaded C `hello` have run. MicroPython runtime reliability,
application lifecycle stress tests and networking are not yet validated.

A separate native flat-build GUI profile uses built-in NSH/NxTerm commands and
an RGB565 HDMI framebuffer. It does not replace the kernel/UART build or provide
MMU process isolation. See [GUI build and loading instructions](docs/gui.md).
The fullscreen terminal has produced visible HDMI output, with intermittent
text corruption still unresolved. A separate NxWM desktop build adds the
native launcher/calculator, framed laptop mouse/keyboard input and built-in
MicroPython. On-board tests confirmed launcher clicks, keyboard input, and shell command
execution. Text corruption remains under investigation. See [desktop instructions](docs/desktop.md).

Upstream sources and Python dependencies have been fetched and checked in an
isolated `.venv`. Host build tools are installed; setup/check commands are:

```sh
python3 tools/setup_toolchains.py
source tools/activate.sh
python3 tools/setup_environment.py --check
python3 tools/setup_toolchains.py --check
```

See [environment setup](docs/environment.md) for the dependency layout, host
tools, and the exact setup status. The helper does not configure or build NuttX,
generate gateware, program the FPGA, or change host networking.

The hardware reuses the existing Nano 20K target and VexRiscv-SMP IP. Additional
peripherals and software features need their own fit/timing and physical tests.

## Generate a bitstream without the board

```sh
source tools/activate.sh
python3 tools/build_bitstream.py
```

The default builds the intended RV32IMAC CPU and needs Maven access on first
use. For an offline toolchain/fit test using cached RV32IMA RTL:

```sh
python3 tools/build_bitstream.py --cached-cpu
```

Both builds use strict timing checks at 48 MHz and include a UART BIOS, not
NuttX. Neither command programs hardware. See [build results and limitations](docs/bitstream.md).

## Project notes

- [Detailed NuttX port TODO](TODO.md)
- [Native flat-build HDMI/NxTerm profile](docs/gui.md)
- [NxWM desktop, laptop input and MicroPython](docs/desktop.md)
- [Reference software builds and current blockers](docs/reference-build.md)
- [Architecture and interfaces](docs/architecture.md)
- [Bring-up milestones](docs/roadmap.md)
- [Upstream sources and documentation](docs/sources.md)
- [Development environment](docs/environment.md)
- [Bitstream builds](docs/bitstream.md)

Upstream revisions are recorded in `sources.lock.json`. The local Git repository
is initialized; build helpers do not commit changes or publish them.
