# chip

A small FPGA computer built from existing hardware IP, running Apache NuttX
with loadable applications and a shared UART connection for its shell and
networking.

## Project decisions

| Component | Working choice |
| --- | --- |
| Board | Sipeed Tang Nano 20K / Gowin GW2AR-18C; confirm the physical board before hardware bring-up |
| SoC framework | LiteX, using existing CPU and peripheral implementations |
| CPU | VexRiscv-SMP, initially one core |
| CPU features | RV32IMAC, instruction/data caches, MMU, and privilege modes |
| Operating system | Apache NuttX; target a kernel build with separately compiled applications |
| Initial interface | UART shell, then concurrent console and network channels |
| Network link | Framed IP packets over UART to an internet-connected host |
| Video | HDMI console after serial bring-up |

The main development work will be the NuttX board port, boot and toolchain
configuration, serial multiplexing, the host gateway, and applications.

## Current phase

Initial offline FPGA build. A BIOS-only bitstream has been generated using
the upstream Nano 20K target and cached VexRiscv-SMP RTL (RV32IMA, without
compressed instructions). The intended RV32IMAC variant still needs Scala
dependencies downloaded. No NuttX port or physical hardware test has run.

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

VexRiscv-SMP has an existing NuttX port, and the Nano 20K has an existing LiteX
target. Their combination with our selected features still needs synthesis,
timing, memory-layout, and boot validation.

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

- [Architecture and interfaces](docs/architecture.md)
- [Bring-up milestones](docs/roadmap.md)
- [Upstream sources and documentation](docs/sources.md)
- [Development environment](docs/environment.md)
- [Bitstream builds](docs/bitstream.md)

## Git setup

The agent workspace blocked creation of `.git`. Run the following from this
directory in a regular terminal to initialize the local repository:

```sh
git init -b main
git add README.md AGENTS.md .gitignore docs/ tools/ requirements.txt sources.lock.json toolchains.lock.json
git commit -m "docs: define NuttX and VexRiscv-SMP FPGA computer"
```

No GitHub repository or remote has been created. Initial upstream source
revisions are recorded in `sources.lock.json`; their build and boot
compatibility remains to be tested.
