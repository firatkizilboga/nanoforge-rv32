# Tang Nano 20K NuttX board

The layout below is the `knsh` kernel/UART profile. The independent `nxterm`
flat GUI profile uses built-in commands, no MMU isolation, and a different heap
boundary. See [native GUI profile](../../docs/gui.md) for its layout and commands.

Custom LiteX/VexRiscv-SMP board, one hart, RV32IMAC, 48 MHz, UART 115200 8N1.
The peripheral addresses come from the existing Nano gateware metadata and
must be checked against the final compressed-instruction build before loading.

The linker and basic board files derive from Apache NuttX's
`boards/risc-v/litex/arty_a7` at the revision in `sources.lock.json`.
Copied files retain their original Apache-2.0 notices. The userspace virtual
addresses remain those of the upstream kernel port.

| Physical range (end exclusive) | Reservation |
| --- | --- |
| `0x40000000–0x40080000` | 512 KiB kernel code and initialized-data load image |
| `0x40080000–0x40100000` | 512 KiB kernel data, tables, stacks and heap |
| `0x40100000–0x40500000` | 4 MiB shared physical application page pool |
| `0x40500000–0x40700000` | 2 MiB read-only application ROMFS |
| `0x40700000–0x407f0000` | 960 KiB OpenSBI reservation |
| `0x407f0000–0x40800000` | 64 KiB device tree reservation |

Each application may grow its userspace heap to 1 MiB, drawing from the shared
4 MiB page pool. MicroPython reserves 512 KiB within its heap for GC, uses a
16 KiB REPL input buffer, and requests a 32 KiB stack in its ELF metadata.
`CONFIG_TLS_LOG2_MAXSTACK=15` makes the aligned TLS stack limit and mask match
that request. Kernel and applications must be rebuilt together when changing
it. The current ELF loader allocates the configured application heap up front;
NSH and MicroPython therefore each initially consume approximately 1 MiB of
heap pages, plus code/data, stack alignment and page tables.

ROMFS and the device tree require the maintained reserved-mapping patch.
OpenSBI memory is excluded from both allocators. This does not establish
machine-mode firmware isolation. Runtime boot, allocator and I/O validation
still require the physical board.
