/* SPDX-License-Identifier: Apache-2.0 */
/* NuttX framebuffer interface for the existing LiteX RGB565 DMA display. */
#include <nuttx/config.h>
#include <nuttx/arch.h>
#include <nuttx/video/fb.h>
#include <arch/board/board_memorymap.h>
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#include <syslog.h>

#include "riscv_internal.h"

#define FB_WIDTH 640
#define FB_HEIGHT 480
#define FB_BYTES (FB_WIDTH * FB_HEIGHT * 2)
#define DMA_BASE 0xf0003800u

static bool initialized;

static int nano_videoinfo(struct fb_vtable_s *vtable,
                          struct fb_videoinfo_s *info)
{
  if (!info) return -EINVAL;
  memset(info, 0, sizeof(*info));
  info->fmt = FB_FMT_RGB16_565;
  info->xres = FB_WIDTH;
  info->yres = FB_HEIGHT;
  info->nplanes = 1;
  return OK;
}

static int nano_planeinfo(struct fb_vtable_s *vtable, int plane,
                          struct fb_planeinfo_s *info)
{
  if (!info || plane != 0) return -EINVAL;
  memset(info, 0, sizeof(*info));
  info->fbmem = (void *)LITEX_BOARD_FB_START;
  info->fblen = FB_BYTES;
  info->stride = FB_WIDTH * 2;
  info->bpp = 16;
  info->xres_virtual = FB_WIDTH;
  info->yres_virtual = FB_HEIGHT;
  return OK;
}

static struct fb_vtable_s nano_vtable =
{
  .getvideoinfo = nano_videoinfo,
  .getplaneinfo = nano_planeinfo
};

int up_fbinitialize(int display)
{
  if (display != 0) return -EINVAL;
  if (!initialized)
    {
      /* Offsets must match the generated GUI csr.json. The CPU's 32-bit
       * VexRiscv data cache is write-through. The GUI gateware disables
       * LiteX's write-back L2 so native DMA sees the same SDRAM writes. */
      putreg32(0, DMA_BASE + 8);      /* enable */
      memset((void *)LITEX_BOARD_FB_START, 0, FB_BYTES);
      putreg32(LITEX_BOARD_FB_START, DMA_BASE);    /* base */
      putreg32(FB_BYTES, DMA_BASE + 4);             /* length */
      putreg32(1, DMA_BASE + 16);                   /* loop */
      __asm__ volatile ("fence rw,rw" ::: "memory");
      putreg32(1, DMA_BASE + 8);
      syslog(LOG_INFO, "Nano FB: base=%08lx length=%lu DMA=%lu VTG=%lu\n",
             (unsigned long)getreg32(DMA_BASE),
             (unsigned long)getreg32(DMA_BASE + 4),
             (unsigned long)getreg32(DMA_BASE + 8),
             (unsigned long)getreg32(0xf0004000u));
      initialized = true;
    }
  return OK;
}

struct fb_vtable_s *up_fbgetvplane(int display, int plane)
{
  return display == 0 && plane == 0 ? &nano_vtable : NULL;
}

void up_fbuninitialize(int display)
{
  if (display == 0)
    {
      putreg32(0, DMA_BASE + 8);
      initialized = false;
    }
}
