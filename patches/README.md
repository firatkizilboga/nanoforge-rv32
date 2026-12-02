# Maintained upstream changes

Run `python3 tools/apply_patches.py` after fetching the pinned sources, or use
the reference build helper, which does this before compiling NuttX. `--check`
does not edit files. Already-applied patches are accepted; conflicting edits
cause a failure without resetting or cleaning the source checkout.

## NuttX

`0001-fix-sv32-region-table-boundaries.patch` fixes `map_region()` in the LiteX
MMU implementation. The old loop wrote 1024 entries before looking up another
L2 table, even if a mapping started partway through a table. A region crossing
a 4 MiB boundary could therefore overwrite an earlier kernel mapping and omit
the correct mapping in the next L1 slot.

The fix stops at each L2 boundary and performs the next table lookup before
continuing. It does not change the existing 4 MiB-aligned Arty layout's intended
mappings. NuttX source attribution and Apache-2.0 licensing are retained.

`tests/test_mmu_mapping.py` extracts the actual mapping function and compiles it
against a native C page-table model. Before the fix, three of six scenarios
failed: an unaligned-start application pool, two pages crossing a boundary,
and a non-identity mapping. All six pass with the patch. This is not a hardware
MMU, permissions, cache, trap or process-isolation test.

`0002-map-board-reserved-romfs-and-fdt.patch` adds the Nano board's read-only
supervisor mappings for ROMFS and FDT without handing those regions to a heap.

`0003-preserve-shared-sv32-kernel-mappings-on-exit.patch` fixes the first physical
boot's application-exit panic. NSH loaded and executed `hello`, but the deferred
address-environment destructor then walked the kernel mappings copied into its
Sv32 root. A static kernel table at `0x40084000` became an invalid pointer
`0x4000` through the allocator's physical-to-virtual translation. The destructor
must neither walk nor free these shared kernel tables and I/O leaves. Root
entries matching the kernel root are now skipped for two-level translation;
the application's own root and private tables/pages are still released.

`0004-map-reserved-framebuffer.patch` supplies a supervisor framebuffer mapping
for the earlier experimental kernel-GUI configuration. The selected native flat
GUI build does not apply these NuttX patches and does not enable the MMU.

## LiteX-Boards

`litex-boards/0001-nano20k-enable-existing-video-framebuffer.patch` exposes the
existing LiteX RGB565 framebuffer on the Nano's existing Gowin HDMI PHY. It also
disables the optional write-back L2 cache when framebuffer video is selected:
native LiteDRAM display DMA bypasses that cache. The UART-only target keeps its
original cache setting. No custom RTL or NX scheduler/address-space port is
introduced. `tools/build_bitstream.py` applies this patch idempotently after
checking the pinned LiteX-Boards revision.
