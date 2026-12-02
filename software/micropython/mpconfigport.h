/* SPDX-License-Identifier: MIT */
/* Project configuration for the upstream MicroPython embed port. */
#include <port/mpconfigport_common.h>

#define MICROPY_CONFIG_ROM_LEVEL (MICROPY_CONFIG_ROM_LEVEL_MINIMUM)
#define MICROPY_ENABLE_COMPILER (1)
#define MICROPY_ENABLE_GC (1)
#define MICROPY_PY_GC (1)
#define MICROPY_HELPER_REPL (1)
#define MICROPY_READER_POSIX (1)
#define MICROPY_STACK_CHECK (1)
/* Use upstream's RISC-V register capture and exception handling. */
#define MICROPY_GCREGS_SETJMP (0)
#define MICROPY_NLR_SETJMP (0)
#define MICROPY_PY_SYS_PLATFORM "nuttx"

#define FPGA_PY_GC_HEAP_BYTES (512 * 1024)
#define FPGA_PY_STACK_BYTES (32 * 1024)
#define FPGA_PY_REPL_BYTES (16 * 1024)
