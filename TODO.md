# Nano 20K NuttX port TODO

## Goal and boundaries

First milestone: boot the assumed Tang Nano 20K through LiteX BIOS and OpenSBI
into a NuttX kernel with separately compiled NSH and C `hello` applications,
plus MicroPython and `hello.py`, using a plain UART console at 115200 baud,
8N1, without hardware flow control.

This checklist records future work; it is not authorization to implement all
items. Follow the current user request and `AGENTS.md`. Do not program hardware
until requested and the physical board model has been confirmed.

Completed builds, source support, and successful physical tests are distinct.
Leave a task unchecked until its stated result has been verified. The final
memory layout is deliberately not chosen until image sizes are measured.

## 0. Existing baseline

- [x] Pin and fetch NuttX/apps, LiteX dependencies, CPU sources and OpenSBI.
- [x] Install and check the project Python environment and host toolchains.
- [x] Generate a BIOS-only bitstream using cached one-core RV32IMA CPU RTL.
- [x] Pass strict nextpnr timing at 48 MHz for that cached configuration.
- [x] Save the build helper and document results in [docs/bitstream.md](docs/bitstream.md).
- [ ] Resolve command-network access or fetch the Scala dependencies from an authorized environment. GitHub/Maven DNS still failed in the last agent-session tests.
- [ ] Confirm the physical board is a Tang Nano 20K with the expected FPGA and 8 MiB SDRAM.

The cached bitstream is **not** the intended RV32IMAC configuration, does not
contain NuttX, and has not been tested on hardware.

## 1. Establish the final hardware contract

Entry point: [tools/build_bitstream.py](tools/build_bitstream.py).

- [ ] Generate the intended RV32IMAC CPU with compressed instructions enabled; do not use `--cached-cpu` for NuttX bring-up.
- [ ] Keep one hart, 4 KiB instruction/data caches, Sv32 MMU and the required privilege modes.
- [ ] Keep the initial system clock at 48 MHz and UART fixed at 115200 baud.
- [ ] Keep Ethernet, SD, HDMI, UART networking, extra cores and FPU out of the first build.
- [ ] Export the final `csr.json`, `csr.csv`, generated headers and CPU configuration.
- [ ] Record ISA, ABI assumptions, reset vector, memory regions, CSR width/ordering, interrupt numbers and clock frequencies.
- [ ] Verify synthesis warnings, resource fit and strict timing for this exact configuration.
- [ ] Record artifact hashes and matching dependency/tool versions.

## 2. Compile the reference software before porting

Reference board: `os/nuttx/boards/risc-v/litex/arty_a7/`, configuration `knsh`.

- [x] Configure the reference for the macOS host and the matching `os/apps` checkout. Resolved RV32IMAC/supervisor kernel configuration; see [reference-build notes](docs/reference-build.md).
- [x] Compile with `riscv-none-elf-`, RV32 and ILP32; verify selected ISA extensions and runtime libraries. Reference kernel and apps built; ELF attributes retained in logs.
- [x] Resolve compiler-version incompatibilities without silently reducing CPU requirements. Reference kernel/apps compile with GCC 14.2.0.
- [x] Produce the kernel ELF, raw binary, linker map and section-size report. See `build/reference/`.
- [x] Export the kernel ABI/headers/libraries and compile the reference applications separately. NSH/init, sh, hello, dd and getprime built.
- [x] Install/check `genromfs` and `dtc` for application and device-tree packaging. Pinned upstream genromfs 0.5.7 and native dtc available; Homebrew flock 0.4.0 installed.
- [x] Build OpenSBI sufficiently to measure firmware sections and runtime reservations. Reference binary 53,640 bytes; reservation including eight hart stacks 126,976 bytes. Not Nano-ready.
- [x] Measure kernel static allocations, OpenSBI, NSH/hello and application ROMFS; distinguish binary size from runtime RAM use. Baseline without MicroPython interpreter measured in `build/reference/sizes.json`.
- [x] Preserve logs as reference-build evidence, not evidence of Nano compatibility. These images still use Arty addresses.

## 3. Add a project-owned out-of-tree board

Proposed directory: `boards/tangnano20k/`. Base it on the Arty LiteX port and
use NuttX's custom-board mechanism rather than renaming or overwriting Arty.

- [ ] Add `configs/knsh/defconfig` with custom-board selection, board name and relative directory.
- [ ] Add `Kconfig` with the application-RAMdisk option; remove the Arty-only guard from the copied option.
- [ ] Add `include/board.h`, `include/board_memorymap.h` and `include/litex_memorymap.h`.
- [ ] Add `scripts/Make.defs`, `scripts/ld-kernel.script` and the userspace `scripts/gnu-elf.ld`.
- [ ] Add `src/Makefile`, a Nano-specific private header, and the required boot, board-init, bring-up and RAMdisk sources.
- [ ] Include/adapt reset support only with a verified controller mapping.
- [ ] Preserve upstream licenses and attribution; update Arty-specific includes and guards.
- [ ] Exclude unused SDIO, automounter, Ethernet, PWM and GPIO-interrupt initialization.
- [ ] Keep required upstream fixes in tracked patches or a maintained fork, not only in ignored dependency checkouts.

## 4. Configure the NuttX kernel and userspace

Primary file: the new board's `configs/knsh/defconfig`.

- [ ] Select LiteX, VexRiscv-SMP and RV32 with the supported M/A/C extensions.
- [ ] Enable kernel build, supervisor mode, Sv32 MMU and application address environments.
- [ ] Leave multiprocessor scheduling disabled for the single-hart target.
- [ ] Enable ELF executables, syscall support and separately compiled applications.
- [ ] Configure NSH as `/system/bin/init`, with the matching initial mount and application search path.
- [ ] Enable ROMFS, ROMdisk registration, required file descriptors and `/proc` inspection.
- [ ] Set `CONFIG_LITEX_SYS_CORE_FREQ_HZ=48000000`.
- [ ] Select UART0 console, explicitly configure 115200 baud, and choose bounded RX/TX software buffers.
- [ ] Enable the custom peripheral-memory-map hook and point it at the board header.
- [ ] Set kernel/app stack sizes, interrupt stack, page limits and heap settings from the RAM budget.
- [ ] Enable appropriate boot diagnostics, assertions and stack checks for initial bring-up.
- [ ] Ensure board initialization and RAMdisk registration execute before the initial application is loaded.
- [ ] Disable unused peripherals, applications and unneeded subsystems to establish a small baseline.
- [ ] Save a minimal reproducible defconfig rather than treating generated `.config` as the maintained source.

## 5. Allocate and enforce the 8 MiB SDRAM layout

Physical SDRAM: `[0x40000000, 0x40800000)`. No reference Arty address outside
that interval is valid for our SDRAM images or allocations.

- [ ] Assign non-overlapping regions for kernel code/load image, kernel data/heap/stacks, application pages, ROMFS, OpenSBI and device tree.
- [ ] Include `.bss`, initialized-data load storage, page tables, alignment, firmware stacks and runtime state.
- [ ] Budget enough application pages for NSH plus at least one separately launched program, with runtime headroom.
- [ ] Update linker regions, `CONFIG_RAM_*`, `CONFIG_ARCH_PGPOOL_*` and linker symbols consistently.
- [ ] Exclude ROMFS, OpenSBI and the device tree from both kernel and application allocators for their required lifetimes.
- [ ] Correct the copied reference's `__pgheap_size = LENGTH(pgram) + LENGTH(ramdisk)` arrangement; do not hand the stored application image to the allocator.
- [ ] Define region starts, sizes and ends used by the board memory-map header and RAMdisk registration.
- [ ] Keep userspace virtual addresses separate from physical SDRAM allocation; do not relocate them merely because a physical peripheral has the same address.
- [ ] Add linker assertions for overflow and inappropriate overlaps.
- [ ] Validate kernel load segments, boot-image bounds, alignment and reservations automatically.
- [ ] Fail packaging when any artifact exceeds its assigned region; do not silently truncate images or expand into reserved memory.
- [ ] Document the final byte-accurate layout and the measured headroom.

## 6. Audit MMU, heap and page allocation

Review targets in `os/nuttx/arch/risc-v/src/litex/`: `litex_mm_init.c`,
`litex_pgalloc.c`, `litex_allocateheap.c`, cache support and startup code.
Review does not imply each shared source needs modification.

- [ ] Verify kernel heap start/end agree with kernel-data reservations and stack placement.
- [ ] Verify page allocation receives only the designated application page pool.
- [ ] Map kernel text and writable data with appropriate supervisor permissions.
- [ ] Ensure ROMFS and the registered device tree remain accessible after MMU activation without making their storage allocatable.
- [ ] Verify MMIO mapping attributes and coverage of UART, controller, timer, CLINT and PLIC.
- [ ] Verify sufficient L1/L2 table capacity and allocation of page-table storage.
- [ ] Check mapping behavior across 4 MiB Sv32 boundaries when subdividing the reference layout; patch only if required by the new layout.
- [ ] Verify startup uses the existing supervisor-mode entry path for VexRiscv-SMP.
- [ ] Verify ELF loading, cache/TLB maintenance, application address-space switching and page reclamation.
- [ ] Document actual kernel/user isolation guarantees and their limits; distinguish them from protection against machine-mode firmware.

## 7. Match the peripheral and interrupt maps

Use the final RV32IMAC build's generated metadata as the source of truth.
The current cached build has UART at `0xf0003000` / IRQ 1, timer at
`0xf0002800` / IRQ 2, controller at `0xf0000800`, CLINT at `0xf0010000`
and PLIC at `0xf0c00000`. These are verification inputs, not frozen promises.

- [ ] Set the actual register bases in the board's custom memory-map header.
- [ ] Verify each used register's offset, access width, CSR ordering and event-bit semantics.
- [ ] Verify multiword timer registers and the relevant clock/timebase.
- [ ] Verify PLIC supervisor-context enable, threshold and claim/complete registers.
- [ ] Verify interrupt source numbers and acknowledge/clear ordering.
- [ ] Retain existing IRQ definitions if they match; add a custom IRQ header only if necessary.
- [ ] Verify reset writes use the correct controller register and do not target another peripheral.

## 8. Validate UART, timing and cache interfaces

Existing implementation lives in the NuttX LiteX architecture drivers.

- [ ] Verify early polled UART output before relying on interrupt-driven serial I/O.
- [ ] Verify UART RX/TX interrupts, FIFO behavior, pending-event handling and byte/word bus accesses.
- [ ] Keep gateware, OpenSBI, NuttX configuration, serial loader and host terminal at the same baud and framing.
- [ ] Do not assume runtime baud changes work: the current UART setup routine does not implement baud programming.
- [ ] Avoid the optional hardcoded UART tuning-register address unless the hardware exposes it with a verified mapping.
- [ ] Verify timer load/reload, counter behavior, interrupts and scheduler tick duration.
- [ ] Verify SBI timer services and their timebase rather than assuming every timer uses the fabric clock.
- [ ] Verify required memory barriers, instruction/data cache operations and cache behavior after serial loading.
- [ ] Keep coherent-DMA configuration consistent with hardware; do not enable it without the corresponding CPU interface.

## 9. Adapt OpenSBI for this SoC

Existing platform files: `third_party/opensbi/platform/litex/vexriscv/`
contains `config.mk`, `platform.c` and `litex.c`.

- [ ] Track adaptations outside the ignored checkout as patches or a maintained platform variant.
- [ ] Replace the platform's hardcoded eight-hart configuration with one hart.
- [ ] Match UART base/register offsets and verify CLINT compatibility.
- [ ] Place firmware in the reserved SDRAM region, including runtime storage and stacks.
- [ ] Configure the NuttX jump target and device-tree pointer from the agreed boot layout.
- [ ] Build jump firmware for the separate-image boot flow; avoid packaging unrelated payload images.
- [ ] Resolve old-OpenSBI/new-toolchain ISA flag or build compatibility issues explicitly.
- [ ] Verify the kernel handoff enters supervisor mode with the expected hart ID and FDT arguments.
- [ ] Verify exception/interrupt delegation, timer services and other SBI calls required by this NuttX configuration.
- [ ] Review the platform's memory-protection behavior and firmware isolation limitations.

## 10. Build and package separate applications

- [ ] Export ABI settings, headers, libraries and application linker settings from the Nano kernel build.
- [ ] Import the matching export into the pinned NuttX apps tree.
- [ ] Build NSH and `hello` as separate ELF executables.
- [ ] Verify ELF class, ISA, ABI, entry point and loadable segments; preserve the expected userspace virtual layout.
- [ ] Package applications into ROMFS and verify `/system/bin/init` will exist after mounting.
- [ ] Register the ROMdisk with the correct start, length and sector rounding; prevent reads past its reservation.
- [ ] Verify initial mount ordering, filesystem paths and executable lookup.
- [ ] Make missing/corrupt ROMFS and failed init loading visible in boot diagnostics.
- [ ] Verify applications can be rebuilt and repackaged without FPGA synthesis when the hardware interface is unchanged.

### MicroPython and hello.py — requested initial userspace addition

- [x] Pin the upstream MicroPython embed-port source revision (v1.29.0); preserve MIT licensing. Source fetch remains pending.
- [x] Add `software/python/hello.py` for packaging into the application ROMFS.
- [ ] Fetch the pinned MicroPython source through the existing setup helper.
- [ ] Integrate the embed port as a separately loaded NuttX application named `micropython`, not replacement firmware.
- [ ] Provide UART-backed standard input/output through NuttX file descriptors, a small REPL and execution of a script path.
- [ ] Start with a 512 KiB GC heap and 32 KiB application stack; measure actual code/data and adjust only with a documented budget change.
- [ ] Allow enough application heap beyond the GC reservation for libc, script loading and interpreter initialization.
- [ ] Keep hardware modules, network bindings, threads, native emitters and CPython/pip compatibility outside the initial interpreter target.
- [ ] Verify the chosen runtime configuration supports the Python syntax used in hello.py.
- [ ] Measure the RV32 MicroPython ELF and ROMFS impact before finalizing the Nano layout; do not substitute a host build as target-size evidence.
- [ ] Run `micropython /system/bin/hello.py` and exercise the REPL on the physical target once available.
- [ ] Test bounded allocation failure, Ctrl-D/exit, repeated launches and GC-heap reclamation without losing NSH.

## 11. Generate the device tree and boot package

- [ ] Generate a DT describing one CPU, its ISA/MMU, actual RAM, UART, interrupt controllers and clock/timebase information.
- [ ] Add required firmware/boot-data reservations and omit devices absent from gateware.
- [ ] Check any reused LiteX DTS generator's assumptions; do not accept Linux-specific memory defaults blindly.
- [ ] Compile the DTB and inspect its contents against final gateware metadata.
- [ ] Keep compile-time NuttX register mappings consistent with the DT; this port does not dynamically discover every device from the DT.
- [ ] Generate `boot.json` for NuttX, application ROMFS, DTB and OpenSBI at validated addresses.
- [ ] Ensure the serial loader ultimately transfers control to OpenSBI, not directly to the supervisor-mode kernel.
- [ ] Check firmware, kernel, ROMFS and DTB ranges for bounds, overlap and alignment before loading.
- [ ] Save all artifacts with resolved configuration, link maps, sizes, dependency/tool versions, hashes and logs.

## 12. Make the workflow repeatable

- [ ] Add project-owned configure/build/export/import/package/check helpers; keep programming an explicit separate operation.
- [ ] Keep build artifacts, temporary files and caches out of maintained source files.
- [ ] Handle existing configurations and source edits without destructive automatic cleanup.
- [ ] Fail clearly on missing tools, CPU-feature mismatches, missing metadata and unapplied/conflicting patches.
- [ ] Ensure maintained board files and patches survive re-fetching pinned dependencies.
- [ ] Document exact commands for kernel-only rebuild, application-only rebuild and complete boot packaging.
- [ ] Document how to identify the serial port and use `litex_term` once hardware is available.
- [ ] Update README, architecture notes and roadmap to reflect verified results rather than planned capabilities.

## 13. Offline acceptance tests

- [ ] Clean-build the Nano kernel, OpenSBI, applications, ROMFS and DTB.
- [ ] Verify every executable's ISA/ABI against the intended CPU, including absence of unsupported FPU instructions.
- [ ] Verify final linker symbols, load segments, allocator bounds and reserved-region mappings.
- [ ] Test rejection of oversized, overlapping, misaligned and out-of-RAM boot images.
- [ ] Test rejection of a cached non-compressed CPU configuration for this NuttX port.
- [ ] Check ROMFS contents, init path and application ELF loading requirements.
- [ ] Confirm kernel/OpenSBI use the same memory and device contract as the boot package.
- [ ] Verify final RV32IMAC bitstream fit/timing and retain all build warnings for review.
- [ ] Repeat builds and check that no unexpected upstream source changes are introduced.

Offline completion means build/package consistency, not proven boot or I/O.

## 14. Physical-board acceptance tests — later, when authorized

- [ ] Confirm board/device identity before loading the correct bitstream.
- [ ] Verify FPGA configuration and BIOS UART output at 115200 baud.
- [ ] Run BIOS SDRAM tests before attempting NuttX boot.
- [ ] Verify serial loading, image addresses and OpenSBI console output.
- [ ] Observe NuttX startup checkpoints and capture trap diagnostics on failure.
- [ ] Verify timer operation, scheduler timing and UART interrupts.
- [ ] Reach an interactive `nsh>` prompt with working input and output.
- [ ] Run `uname`, inspect `/proc`, list `/system/bin` and execute `hello`.
- [ ] Repeatedly launch and exit applications; check page/heap recovery and filesystem integrity.
- [ ] Exercise application allocation failure without corrupting the kernel, ROMFS or firmware.
- [ ] Exercise a controlled application fault and verify actual address-space isolation/recovery behavior.
- [ ] Test UART bursts and sustained output while tasks are scheduled.
- [ ] Verify reset and repeated cold boot; preserve logs and exact artifact hashes.

## 15. Later milestones — not required for the first UART port

- [ ] Add SD-backed application storage after the RAMdisk-based userspace works.
- [ ] Add the serial multiplexer with distinct console and packet channels, a raw-boot phase, recovery and backpressure.
- [ ] Add the host-side terminal/network counterpart without conflicting readers of the physical UART.
- [ ] Attach UART packet transport below the existing IP stack; do not rewrite IPv4/TCP just to change the link.
- [ ] Validate IPv4 host connectivity, UDP, DNS, TCP and then internet forwarding with explicit host-network authorization.
- [ ] Add and test IPv6 transport support separately.
- [ ] Integrate HDMI and a NuttX display/console interface with an explicit memory budget.
- [ ] Bring up an NX/NxTerm graphical NSH window using a LiteX framebuffer and the Gowin HDMI PHY.
- [x] Build a separate native flat NX/NxTerm profile with built-in commands; keep the kernel/UART profile intact.
- [ ] Support vi's required cursor-positioning/erase controls in NxTerm; do not assume the existing partial VT100 parser is sufficient.
- [ ] Verify tiny vi can edit, save and reopen a file in the graphical terminal and run the saved script with MicroPython.
- [ ] Add directly attached keyboard input; host-terminal keyboard input already works through the UART console.

## Definition of done for the first port

- [ ] A repeatable build produces matching bitstream, OpenSBI, kernel, DTB and userspace ROMFS.
- [ ] All static memory/ABI/interface checks pass, with remaining warnings documented.
- [ ] The physical board reliably boots into separately compiled NSH over plain UART.
- [ ] Another ELF application runs, exits and can be rebuilt without FPGA resynthesis.
- [ ] MicroPython runs hello.py and provides a UART REPL within the documented RAM budget.
- [ ] Basic memory/process tests pass, and verified isolation limits are documented.

See [docs/roadmap.md](docs/roadmap.md) for the higher-level project milestones.
