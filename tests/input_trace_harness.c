/* SPDX-License-Identifier: MIT */
#include "input_trace.h"
int main(void)
{
  chip_trace_record(CHIP_TRACE_BRIDGE, 25, 450, 1, 0);
  chip_trace_record(CHIP_TRACE_BRIDGE, 25, 450, 0, 0);
  chip_trace_record(CHIP_TRACE_WINDOW, 25, 24, 1, 0x1234);
  chip_trace_record(CHIP_TRACE_WINDOW, 25, 24, 0, 0x1234);
  chip_trace_record(CHIP_TRACE_QUEUE, 0, 0, -1, 0);
  chip_trace_record(CHIP_TRACE_WORK_START, 0, 0, -1, 0);
  chip_trace_record(CHIP_TRACE_WORK_DONE, 0, 0, -1, 0);
  chip_trace_record(CHIP_TRACE_ACTION, 0, 0, -1, 0);
  chip_trace_record(CHIP_TRACE_HIT, 0, 0, -1, 0);
  chip_trace_record(CHIP_TRACE_ERROR, -16, 0, -1, 0);
  chip_trace_record(99, 0, 0, 0, 0);
  chip_trace_record(CHIP_TRACE_KEY_SEND, 6, 'h', -1, 0);
  chip_trace_record(CHIP_TRACE_KEY_WINDOW, 6, 'h', -1, 0x2345);
  chip_trace_record(CHIP_TRACE_KEY_TERM, 6, 0, -1, 0x3456);
  chip_trace_record(CHIP_TRACE_TERM_KBD_BYTES, 6, 6, -1, 0x3456);
  chip_trace_record(CHIP_TRACE_TERM_READ, 1, 0, -1, 0x3456);
  chip_trace_record(CHIP_TRACE_TERM_READ_BYTES, 1, 0, -1, 0x3456);
  chip_trace_record(CHIP_TRACE_TERM_WRITE, 1, 0, -1, 0x3456);
  chip_trace_record(CHIP_TRACE_TERM_WRITE_DONE, 1, 0, -1, 0x3456);
  chip_trace_report();
  return 0;
}
