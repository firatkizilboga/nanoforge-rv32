# Architecture

## Hardware

Use LiteX to integrate VexRiscv-SMP with boot ROM, SRAM, the board's SDRAM,
UART, timers/interrupts, and storage. Add HDMI output after the serial system
works. Reuse existing CPU, bus, memory-controller, and video IP.

The initial CPU configuration should have one core, compressed instructions,
atomics, instruction/data caches, and an MMU with the privilege support required
by the NuttX kernel build. A starting cache budget is 4 KiB each; actual resource
use and timing must be measured. Additional cores and an FPU are not initial
requirements.

The assumed Nano 20K has 8 MiB SDRAM. The RAM budget must include the kernel,
applications, heaps/stacks, page tables, network buffers, boot firmware,
device tree, and any video allocation. Do not copy the Arty example's boot
addresses: some are outside this board's RAM.

## Boot and userspace

The intended boot path is FPGA configuration, LiteX BIOS, OpenSBI, and NuttX.
Use NuttX's VexRiscv-SMP kernel/application build as the reference.

Userspace goals are NSH, a filesystem, separately compiled loadable programs,
terminal I/O, sockets, and pipes. Verify process address-space separation on the
selected configuration instead of assuming a working shell proves isolation.

Start with a small application image in a RAM filesystem if the memory budget
permits. An SD-backed filesystem can follow. Software should compile separately
from the FPGA bitstream when the hardware interfaces have not changed.

## One UART, multiple logical channels

```text
FPGA / NuttX                              Host

NSH / console <----> virtual terminal --+   +-- terminal / pseudo-terminal
                                      |   |
                                 serial multiplexer
                                      |   |
Network stack <----> network driver ---+   +-- virtual network interface
                                              |
                        physical UART         routing / forwarding
                        joins the muxes       and internet connection
```

One transport owns the physical UART. Console and networking code use logical
interfaces rather than independently reading or writing the same serial device.

- Console channel: terminal bytes, including keyboard input, control characters,
  and shell output. Host keyboard input does not require USB HID events here.
- Network channel: framed IP packets, with matching decoding on the host.
- Optional control channel: link negotiation and status if needed.

Prefer an existing framing design, such as SLIPMUX, after reviewing its protocol
and implementation. SLIPMUX is an Internet-Draft, not a finalized RFC. A NuttX
adapter and matching host support still need implementation.

All post-handshake console/debug output must pass through the multiplexer.
Define a raw boot-console phase and an explicit transition to framed operation.
Serialize complete frames, bound queues/frame sizes, and prioritize console
traffic between frames so bulk network transfers do not starve interaction.

## Networking

Keep the standard socket, TCP/UDP, and IP processing paths. Attach the serial
transport underneath the IP stack through a network interface driver.

NuttX's existing SLIP driver is a useful reference for serial framing and network
integration. The inspected receive path accepts IPv4 only. It is not a complete
console/network multiplexer or an already validated IPv6 solution.

Bring up IPv4 first, then implement and test IPv6 handling in the serial
adaptation layer. The host needs a virtual network interface and routing, with
NAT where appropriate. Gateway OS selection remains open; Linux TUN is the
initial reference design. Host network changes are a later setup step.

## Video and physical keyboard

Add the board-specific HDMI output after serial boot and networking work.
A working LiteX video example does not automatically provide a NuttX console
driver. Choose the display interface and RAM allocation before integrating it.
A directly attached physical keyboard is a separate later input device.
