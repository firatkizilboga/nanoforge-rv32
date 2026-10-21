# Bring-up milestones

The host/source environment is installed and a BIOS-only cached-CPU bitstream
has been built without hardware. The intended RV32IMAC generation remains
blocked on dependency downloads. OS bring-up and all physical tests remain
future work. See [build results](bitstream.md).

## 1. Establish a reproducible build environment

Confirm the board marking. Select and record compatible revisions of NuttX,
nuttx-apps, LiteX and its dependencies, VexRiscv-SMP, and OpenSBI. Choose the
RISC-V compiler/ABI, FPGA tools, and programmer. Resolve the boot memory map
for 8 MiB SDRAM before producing NuttX hardware images. A BIOS-only FPGA build
can be tested before resolving the OS boot layout.

Acceptance: documented pinned dependencies and repeatable build commands.

## 2. Boot NuttX over a plain UART

Build a single-core SoC and validate timing/resource use. Adapt the NuttX board
configuration, interrupts, clock settings, and peripheral addresses. Verify
SDRAM and boot through OpenSBI to NSH.

Acceptance: reliable reset/boot and an interactive shell on the physical board.

## 3. Validate userspace

Build a small application separately, load it from a filesystem, and run it from
NSH. Exercise files, pipes, and application lifecycle. Verify the configured
kernel/user and process memory boundaries with a controlled fault test.

Acceptance: application updates without FPGA resynthesis and verified userspace
behavior, including the actual isolation guarantees.

## 4. Share the UART

Implement the NuttX serial multiplexer and host counterpart. Provide virtual
console and network endpoints. Test framing recovery, concurrent writes,
backpressure, the boot-mode transition, and terminal responsiveness.

Acceptance: usable console while binary network-channel traffic is active.

## 5. Connect networking

Start with IPv4, ping between target and host, and a bidirectional UDP test.
Then add host internet forwarding, DNS, and a small TCP/HTTP transfer.
Implement and validate IPv6 transport support as a separate step.

Acceptance: applications use ordinary sockets over the UART link while the
console remains available. Confirm packet behavior with captures on the host.

## 6. Add local video and input

Integrate HDMI output with NuttX and add directly attached keyboard input.

Acceptance: local interactive console, retaining UART as a development link.
