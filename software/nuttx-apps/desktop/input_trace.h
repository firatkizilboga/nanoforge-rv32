/* SPDX-License-Identifier: MIT */
#ifndef CHIP_INPUT_TRACE_H
#define CHIP_INPUT_TRACE_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
enum chip_trace_stage
{
  CHIP_TRACE_BRIDGE,
  CHIP_TRACE_WINDOW,
  CHIP_TRACE_QUEUE,
  CHIP_TRACE_WORK_START,
  CHIP_TRACE_WORK_DONE,
  CHIP_TRACE_ACTION,
  CHIP_TRACE_HIT,
  CHIP_TRACE_ERROR,
  CHIP_TRACE_KEY_SEND,
  CHIP_TRACE_KEY_WINDOW,
  CHIP_TRACE_KEY_TERM,
  CHIP_TRACE_KEY_WIDGET,
  CHIP_TRACE_KEY_IOCTL_ERROR,
  CHIP_TRACE_TERM_READ,
  CHIP_TRACE_TERM_READ_BYTES,
  CHIP_TRACE_TERM_KBD_BYTES,
  CHIP_TRACE_TERM_WRITE,
  CHIP_TRACE_TERM_WRITE_DONE,
  CHIP_TRACE_TERM_ERROR,
  CHIP_TRACE_COUNT
};
void chip_trace_record(unsigned int stage, int x, int y, int buttons,
                       uintptr_t object);
void chip_trace_report(void);
unsigned int chip_fb_verify(const void *destination, const void *source,
                            unsigned int pixels, int x, int y);
#ifdef __cplusplus
}
#endif
#endif
