/* SPDX-License-Identifier: MIT */
/* Native test of actual RGB565 row-copy code and the readback instrumentation.
 * A deliberate copy fault tests detection, not the physical FPGA failure. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "input_trace.h"
#define FAR
#define NXGLIB_BITSPERPIXEL 16
#define NXGLIB_SUFFIX _16bpp
#define NXGL_PIXEL_T uint16_t
#define NXGL_SCALEX(x) ((x) << 1)
typedef int16_t nxgl_coord_t;
struct nxgl_point_s { int16_t x; int16_t y; };
struct nxgl_rect_s { struct nxgl_point_s pt1; struct nxgl_point_s pt2; };
struct fb_planeinfo_s { uint8_t *fbmem; unsigned int stride; };
#define JOIN_INNER(a,b) a ## b
#define NXGL_FUNCNAME(a,b) JOIN_INNER(a,b)
#include "nxglib_pixels.inc"
static int inject_fault;
#define NXGL_MEMCPY(d,s,n) do { \
  NXGL_REAL_MEMCPY(d,s,n); \
  if (inject_fault) ((uint16_t *)(d))[0] ^= 1; \
} while (0)
#include "framebuffer_copy_body.inc"

int main(int argc, char **argv)
{
  uint16_t framebuffer[64 * 32];
  uint16_t source[32 * 32];
  uint16_t saved[32 * 32];
  struct fb_planeinfo_s plane = { (uint8_t *)framebuffer, 64 * 2 };
  struct nxgl_rect_s destination = { {3, 4}, {10, 16} };
  struct nxgl_point_s origin = {1, 2};
  assert(argc == 2);
  inject_fault = atoi(argv[1]);
  for (unsigned int i = 0; i < 64 * 32; i++) framebuffer[i] = 0xdead;
  for (unsigned int i = 0; i < 32 * 32; i++) source[i] = 0x1000 + i;
  memcpy(saved, source, sizeof(saved));
  nxgl_copyrectangle_16bpp(&plane, &destination, source, &origin, 32 * 2);
  for (int y = 0; y < 32; y++)
    for (int x = 0; x < 64; x++)
      {
        uint16_t expected = 0xdead;
        if (x >= 3 && x <= 10 && y >= 4 && y <= 16)
          {
            expected = source[(y - origin.y) * 32 + x - origin.x];
            if (inject_fault && x == 3) expected ^= 1;
          }
        assert(framebuffer[y * 64 + x] == expected);
      }
  assert(memcmp(saved, source, sizeof(saved)) == 0);
  chip_trace_report();
  return 0;
}
