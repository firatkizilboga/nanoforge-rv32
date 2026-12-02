/* SPDX-License-Identifier: Apache-2.0 */
#ifndef TANGNANO20K_MEMORYMAP_H
#define TANGNANO20K_MEMORYMAP_H
#include <stdint.h>

extern uint8_t __kflash_start[], __kflash_size[];
extern uint8_t __ksram_start[], __ksram_size[], __ksram_end[];
extern uint8_t __pgheap_start[], __pgheap_size[];
extern uint8_t __ramdisk_start[], __ramdisk_size[];

#define KFLASH_START ((uintptr_t)__kflash_start)
#define KFLASH_SIZE  ((uintptr_t)__kflash_size)
#define KSRAM_START  ((uintptr_t)__ksram_start)
#define KSRAM_SIZE   ((uintptr_t)__ksram_size)
#define KSRAM_END    ((uintptr_t)__ksram_end)
#define PGPOOL_START ((uintptr_t)__pgheap_start)
#define PGPOOL_SIZE  ((uintptr_t)__pgheap_size)
#define PGPOOL_END   (PGPOOL_START + PGPOOL_SIZE)
#define RAMDISK_START ((uintptr_t)__ramdisk_start)
#define RAMDISK_SIZE  ((uintptr_t)__ramdisk_size)

/* Read-only supervisor mappings, excluded from both allocators. */
#define LITEX_BOARD_ROMFS_START RAMDISK_START
#define LITEX_BOARD_ROMFS_SIZE  RAMDISK_SIZE
#define LITEX_BOARD_FDT_START   0x407f0000u
#define LITEX_BOARD_FDT_SIZE    0x00010000u
#ifdef CONFIG_NANO_GUI
#define LITEX_BOARD_FB_START    0x40600000u
#define LITEX_BOARD_FB_SIZE     0x00100000u
#endif
#endif
