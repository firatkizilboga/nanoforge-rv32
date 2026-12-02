/* SPDX-License-Identifier: Apache-2.0 */
#ifndef TANGNANO20K_LITEX_MEMORYMAP_H
#define TANGNANO20K_LITEX_MEMORYMAP_H
/* Matched to the current Nano build's csr.json. Packaging must check the
 * final RV32IMAC build against these addresses before hardware loading. */
#define LITEX_CTRL_BASE   0xf0000800
#define LITEX_TIMER0_BASE 0xf0002800
#define LITEX_UART0_BASE  0xf0003000
#define LITEX_CLINT_BASE  0xf0010000
#define LITEX_PLIC_BASE   0xf0c00000
#endif
