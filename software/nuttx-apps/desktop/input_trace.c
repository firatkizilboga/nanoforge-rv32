/* SPDX-License-Identifier: MIT */
/* No printf, locks or blocking operations in the NX/worker hooks. The
 * independent health task prints these approximate diagnostic snapshots. */
#include <stdio.h>
#include "input_trace.h"

static unsigned int counts[CHIP_TRACE_COUNT];
static unsigned int bridge_down;
static unsigned int window_down;
static volatile int window_x;
static volatile int window_y;
static volatile int window_buttons;
static volatile uintptr_t window_object;
static volatile int last_error;
static volatile uintptr_t keyboard_window;
static volatile uintptr_t keyboard_terminal;
static volatile int keyboard_first;
static unsigned int terminal_accepted;
static unsigned int terminal_read_bytes;
static volatile uintptr_t terminal_input;
static volatile uintptr_t terminal_reader;
static volatile uintptr_t terminal_writer;
static volatile int terminal_error;
static unsigned int framebuffer_rows;
static unsigned int framebuffer_pixels;
static unsigned int framebuffer_mismatches;
static volatile int framebuffer_x;
static volatile int framebuffer_y;
static volatile unsigned int framebuffer_expected;
static volatile unsigned int framebuffer_actual;

/* Diagnostic readback of the CPU-visible image immediately after a bitmap
 * row copy. Volatile loads prevent the compiler substituting the stores.
 * This does not bypass the CPU cache or verify HDMI DMA/scanout. */
unsigned int chip_fb_verify(const void *destination, const void *source,
                            unsigned int pixels, int x, int y)
{
  const volatile uint16_t *actual = (const volatile uint16_t *)destination;
  const uint16_t *expected = (const uint16_t *)source;
  unsigned int bad = 0;
  unsigned int i;
  for (i = 0; i < pixels; i++)
    {
      uint16_t value = actual[i];
      uint16_t reference = expected[i];
      if (value != reference)
        {
          if (__sync_fetch_and_add(&framebuffer_mismatches, 1) == 0)
            {
              framebuffer_x = x + i;
              framebuffer_y = y;
              framebuffer_expected = reference;
              framebuffer_actual = value;
            }
          bad++;
        }
    }
  __sync_fetch_and_add(&framebuffer_rows, 1);
  __sync_fetch_and_add(&framebuffer_pixels, pixels);
  return bad;
}

void chip_trace_record(unsigned int stage, int x, int y, int buttons,
                       uintptr_t object)
{
  if (stage >= CHIP_TRACE_COUNT) return;
  __sync_fetch_and_add(&counts[stage], 1);
  if (stage == CHIP_TRACE_BRIDGE && (buttons & 1))
    __sync_fetch_and_add(&bridge_down, 1);
  if (stage == CHIP_TRACE_WINDOW)
    {
      if (buttons & 1) __sync_fetch_and_add(&window_down, 1);
      window_x = x;
      window_y = y;
      window_buttons = buttons;
      window_object = object;
    }
  if (stage == CHIP_TRACE_ERROR) last_error = x;
  if (stage == CHIP_TRACE_KEY_WINDOW)
    { keyboard_window = object; keyboard_first = y; }
  if (stage == CHIP_TRACE_KEY_TERM) keyboard_terminal = object;
  if (stage == CHIP_TRACE_TERM_KBD_BYTES)
    {
      __sync_fetch_and_add(&terminal_accepted, x);
      terminal_input = object;
    }
  if (stage == CHIP_TRACE_TERM_READ) terminal_reader = object;
  if (stage == CHIP_TRACE_TERM_READ_BYTES && x > 0)
    __sync_fetch_and_add(&terminal_read_bytes, x);
  if (stage == CHIP_TRACE_TERM_WRITE) terminal_writer = object;
  if (stage == CHIP_TRACE_TERM_ERROR) terminal_error = x;
}

void chip_trace_report(void)
{
  printf("Nano clicks: bridge=%u down=%u window=%u down=%u queue=%u "
         "run=%u done=%u action=%u hit=%u err=%u code=%d "
         "last=(%d,%d,%d) wnd=%08lx\n",
         __sync_fetch_and_add(&counts[CHIP_TRACE_BRIDGE], 0),
         __sync_fetch_and_add(&bridge_down, 0),
         __sync_fetch_and_add(&counts[CHIP_TRACE_WINDOW], 0),
         __sync_fetch_and_add(&window_down, 0),
         __sync_fetch_and_add(&counts[CHIP_TRACE_QUEUE], 0),
         __sync_fetch_and_add(&counts[CHIP_TRACE_WORK_START], 0),
         __sync_fetch_and_add(&counts[CHIP_TRACE_WORK_DONE], 0),
         __sync_fetch_and_add(&counts[CHIP_TRACE_ACTION], 0),
         __sync_fetch_and_add(&counts[CHIP_TRACE_HIT], 0),
         __sync_fetch_and_add(&counts[CHIP_TRACE_ERROR], 0),
         last_error, window_x, window_y, window_buttons,
         (unsigned long)window_object);
  printf("Nano keys: send=%u window=%u term=%u widgets=%u ioctlerr=%u "
         "first=%02x wnd=%08lx terminal=%08lx\n",
         __sync_fetch_and_add(&counts[CHIP_TRACE_KEY_SEND], 0),
         __sync_fetch_and_add(&counts[CHIP_TRACE_KEY_WINDOW], 0),
         __sync_fetch_and_add(&counts[CHIP_TRACE_KEY_TERM], 0),
         __sync_fetch_and_add(&counts[CHIP_TRACE_KEY_WIDGET], 0),
         __sync_fetch_and_add(&counts[CHIP_TRACE_KEY_IOCTL_ERROR], 0),
         keyboard_first, (unsigned long)keyboard_window, (unsigned long)keyboard_terminal);
  printf("Nano terminal: accepted=%u readcalls=%u readbytes=%u writes=%u "
         "completed=%u errors=%u code=%d input=%08lx reader=%08lx writer=%08lx\n",
         __sync_fetch_and_add(&terminal_accepted, 0),
         __sync_fetch_and_add(&counts[CHIP_TRACE_TERM_READ], 0),
         __sync_fetch_and_add(&terminal_read_bytes, 0),
         __sync_fetch_and_add(&counts[CHIP_TRACE_TERM_WRITE], 0),
         __sync_fetch_and_add(&counts[CHIP_TRACE_TERM_WRITE_DONE], 0),
         __sync_fetch_and_add(&counts[CHIP_TRACE_TERM_ERROR], 0),
         terminal_error, (unsigned long)terminal_input,
         (unsigned long)terminal_reader, (unsigned long)terminal_writer);
  printf("Nano framebuffer: rows=%u pixels=%u mismatches=%u first=(%d,%d) "
         "expected=%04x actual=%04x\n",
         __sync_fetch_and_add(&framebuffer_rows, 0),
         __sync_fetch_and_add(&framebuffer_pixels, 0),
         __sync_fetch_and_add(&framebuffer_mismatches, 0),
         framebuffer_x, framebuffer_y, framebuffer_expected, framebuffer_actual);
}
