/* SPDX-License-Identifier: MIT */
/* NuttX application: separate ELF or a single-instance flat-build command. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <termios.h>
#include <unistd.h>

#include "py/compile.h"
#include "py/gc.h"
#include "py/mphal.h"
#include "py/repl.h"
#include "py/runtime.h"
#include "py/stackctrl.h"
#include "shared/runtime/gchelper.h"

static struct termios saved_terminal;
static bool terminal_changed;

static void restore_terminal(void) {
    if (terminal_changed) {
        tcsetattr(STDIN_FILENO, TCSANOW, &saved_terminal);
        terminal_changed = false;
    }
}

void gc_collect(void) {
    gc_collect_start();
    gc_helper_collect_regs_and_stack();
    gc_collect_end();
}

void mp_hal_stdout_tx_strn_cooked(const char *text, size_t length) {
    /* NuttX's console owns newline conversion; preserve embedded NUL bytes. */
    fwrite(text, 1, length, stdout);
}

void nlr_jump_fail(void *exception) {
    (void)exception;
    fputs("micropython: fatal uncaught runtime exception\n", stderr);
    /* The process allocator reclaims its heap on exit; never hang the shell. */
    exit(EXIT_FAILURE);
}

static int execute(const char *source, bool file, mp_parse_input_kind_t kind) {
    nlr_buf_t nlr;
    if (nlr_push(&nlr) == 0) {
        mp_lexer_t *lexer = file ? mp_lexer_new_from_file(qstr_from_str(source)) :
            mp_lexer_new_from_str_len(MP_QSTR__lt_stdin_gt_, source, strlen(source), 0);
        qstr name = lexer->source_name;
        mp_parse_tree_t tree = mp_parse(lexer, kind);
        mp_obj_t function = mp_compile(&tree, name, kind == MP_PARSE_SINGLE_INPUT);
        mp_call_function_0(function);
        nlr_pop();
        return EXIT_SUCCESS;
    }
    mp_obj_print_exception(&mp_plat_print, MP_OBJ_FROM_PTR(nlr.ret_val));
    return EXIT_FAILURE;
}

static int repl(char *source) {
    bool echo = isatty(STDIN_FILENO);
#ifdef FPGA_PY_BUILTIN
    /* NxTerm provides character input but does not implement TCGETS/ECHO. */
    echo = true;
#endif
    if (isatty(STDIN_FILENO)) {
        struct termios raw;
        if (tcgetattr(STDIN_FILENO, &saved_terminal) < 0) {
            perror("micropython: terminal configuration");
            return EXIT_FAILURE;
        }
        raw = saved_terminal;
        raw.c_lflag &= ~(ICANON | ECHO | ISIG);
        raw.c_cc[VMIN] = 1;
        raw.c_cc[VTIME] = 0;
        if (tcsetattr(STDIN_FILENO, TCSANOW, &raw) < 0) {
            perror("micropython: terminal configuration");
            return EXIT_FAILURE;
        }
        terminal_changed = true;
    }
    fputs("MicroPython: Ctrl-D on an empty prompt returns to NSH.\n", stdout);
    for (;;) {
        size_t used = 0;
        source[0] = '\0';
        bool continuation = false;
        bool overflow = false;
        do {
            fputs(continuation ? "... " : ">>> ", stdout);
            fflush(stdout);
            size_t line_start = used;
            int ch;
            /* Read raw characters so Ctrl-D and backspace work immediately. */
            while ((ch = getchar()) != EOF && ch != '\n' && ch != '\r' && ch != 4) {
                if (ch == 8 || ch == 127) {
                    if (used > line_start) {
                        --used;
                        if (echo) {
                            fputs("\b \b", stdout);
                            fflush(stdout);
                        }
                    }
                    continue;
                }
                if (used + 2 < FPGA_PY_REPL_BYTES) {
                    source[used++] = ch;
                } else {
                    overflow = true;
                }
                if (echo) {
                    putchar(ch);
                    fflush(stdout);
                }
            }
            if (ch == EOF || (ch == 4 && used == 0)) {
                putchar('\n');
                return ferror(stdin) ? EXIT_FAILURE : EXIT_SUCCESS;
            }
            if (echo) {
                putchar('\n');
            }
            if (overflow) {
                fputs("Input too long; discarded (16 KiB limit).\n", stderr);
                break;
            }
            source[used] = '\0';
            continuation = used != line_start && mp_repl_continue_with_input(source);
            source[used++] = '\n';
            source[used] = '\0';
        } while (continuation);
        if (!overflow) {
            /* Python exceptions are printed, then the REPL stays usable. */
            execute(source, false, MP_PARSE_SINGLE_INPUT);
        }
    }
}

static int run_micropython(int argc, char **argv) {
    if (argc > 2) {
        fprintf(stderr, "Usage: %s [script.py]\n", argv[0]);
        return EXIT_FAILURE;
    }
    if (atexit(restore_terminal) != 0) {
        fputs("micropython: unable to register terminal cleanup\n", stderr);
        return EXIT_FAILURE;
    }
    /* Ordinary application heap, separate from the MicroPython GC arena. */
    void *heap = malloc(FPGA_PY_GC_HEAP_BYTES);
    char *input = argc == 1 ? malloc(FPGA_PY_REPL_BYTES) : NULL;
    if (heap == NULL || (argc == 1 && input == NULL)) {
        fputs("micropython: unable to allocate runtime buffers\n", stderr);
        free(input);
        free(heap);
        return EXIT_FAILURE;
    }
    volatile uintptr_t stack_top;
    mp_stack_set_top((void *)&stack_top);
    /* Leave 8 KiB for startup, libc, exception reporting and guard headroom. */
    mp_stack_set_limit(FPGA_PY_STACK_BYTES - 8192);
    gc_init(heap, (char *)heap + FPGA_PY_GC_HEAP_BYTES);
    int result = EXIT_FAILURE;
    nlr_buf_t nlr;
    if (nlr_push(&nlr) == 0) {
        mp_init();
        result = argc == 2 ? execute(argv[1], true, MP_PARSE_FILE_INPUT) : repl(input);
        mp_deinit();
        nlr_pop();
    } else {
        mp_obj_print_exception(&mp_plat_print, MP_OBJ_FROM_PTR(nlr.ret_val));
    }
    free(input);
    free(heap);
    restore_terminal();
    return result;
}

int main(int argc, char **argv) {
#ifdef FPGA_PY_BUILTIN
    /* The embed port's VM and terminal state are global in a flat build. */
    static unsigned int running;
    if (__sync_lock_test_and_set(&running, 1)) {
        fputs("micropython: another interpreter is already running\n", stderr);
        return EXIT_FAILURE;
    }
    int result = run_micropython(argc, argv);
    __sync_lock_release(&running);
    return result;
#else
    return run_micropython(argc, argv);
#endif
}
