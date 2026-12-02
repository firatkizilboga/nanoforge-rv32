/* SPDX-License-Identifier: MIT */
/* Compile the actual common reader with native byte-input/output callbacks. */
#include <assert.h>
#include <stdbool.h>
#include <ctype.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>
#define FAR
#define DEBUGASSERT assert
#define CONFIG_READLINE_ECHO 1
#ifndef CHIP_NO_EDIT
#define CONFIG_READLINE_EDIT 1
#define CONFIG_READLINE_CMD_HISTORY 1
#define CONFIG_READLINE_CMD_HISTORY_LEN 16
#define CONFIG_READLINE_CMD_HISTORY_LINELEN 80
#endif
#define READLINE_CTRL_D_EOF 1
#define ASCII_BS 8
#define ASCII_DEL 127
#define ASCII_ESC 27
#define ASCII_ETX 3
#define ASCII_LBRACKET '['
#define ASCII_O 'O'
#define VT100_CLEAREOL "\033[K"
struct rl_common_s
{
  int (*rl_getc)(struct rl_common_s *);
  void (*rl_putc)(struct rl_common_s *, int);
  void (*rl_write)(struct rl_common_s *, const char *, size_t);
};
#define RL_GETC(v) ((v)->rl_getc(v))
#define RL_PUTC(v,c) ((v)->rl_putc(v,c))
#define RL_WRITE(v,b,n) ((v)->rl_write(v,b,n))
#include "readline_common_body.inc"

static const char *input;
static int exhausted;
static char output[2048];
static size_t used;
static int get_byte(struct rl_common_s *vtbl)
{
  (void)vtbl;
  if (!*input) { exhausted++; return EOF; }
  return (unsigned char)*input++;
}
static void put_byte(struct rl_common_s *vtbl, int ch)
{
  (void)vtbl;
  assert(used + 1 < sizeof(output));
  output[used++] = ch;
  output[used] = 0;
}
static void write_bytes(struct rl_common_s *vtbl, const char *data, size_t len)
{
  for (size_t i = 0; i < len; i++) put_byte(vtbl, data[i]);
}
int main(int argc, char **argv)
{
  struct rl_common_s callbacks = { get_byte, put_byte, write_bytes };
  char line[80];
  assert(argc == 2);
  input = atoi(argv[1]) == 0 ? "hello\r" : "hello\n";
  ssize_t count = readline_common(&callbacks, line, sizeof(line), 0);
  if (count != 6 || strcmp(line, "hello\n") || exhausted)
    { fprintf(stderr, "Enter did not submit: count=%ld exhausted=%d\n", (long)count, exhausted); return 1; }
  /* The upstream initial clear-EOL write includes its trailing NUL. Compare
   * the captured byte suffix rather than treating the whole output as text. */
  if (used < 6 || memcmp(output + used - 6, "hello\n", 6))
    { fprintf(stderr, "Printable input/newline not echoed\n"); return 2; }
  return 0;
}
