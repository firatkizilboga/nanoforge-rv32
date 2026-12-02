/* SPDX-License-Identifier: MIT */
/* Actual extracted driver functions, with deterministic mutex/semaphore mocks.
 * This checks buffering and diagnostic hooks, not target scheduler timing. */
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <sys/types.h>
#include "input_trace.h"
#define FAR
#define CONFIG_NXTERM_KBDBUFSIZE 128
#define DEBUGASSERT assert
#define gerr(...) ((void)0)
#define ginfo(...) ((void)0)
#define POLLIN 1
#define POLLOUT 2
typedef void *NXTERM;
struct nxterm_state_s
{
  int lock;
  int waitsem;
  uint8_t nwaiters;
  uint8_t head;
  uint8_t tail;
  uint8_t rxbuffer[CONFIG_NXTERM_KBDBUFSIZE];
};
struct file { void *f_priv; int f_oflags; };
static unsigned int counts[CHIP_TRACE_COUNT];
static int accepted;
static int consumed;
static struct nxterm_state_s *waiting;
static int nxmutex_lock(int *lock) { assert(!*lock); *lock = 1; return 0; }
static void nxmutex_unlock(int *lock) { assert(*lock); *lock = 0; }
static void nxterm_pollnotify(struct nxterm_state_s *priv, int events)
{ (void)priv; (void)events; }
void nxterm_kbdin(NXTERM, const uint8_t *, uint8_t);
static void nxsem_post(int *sem) { (*sem)++; }
static int nxsem_wait(int *sem)
{
  const uint8_t key = 'z';
  assert(waiting && !waiting->lock && waiting->nwaiters == 1);
  nxterm_kbdin(waiting, &key, 1);
  assert(*sem > 0);
  (*sem)--;
  return 0;
}
void chip_trace_record(unsigned int stage, int x, int y, int buttons, uintptr_t object)
{
  (void)y; (void)buttons;
  assert(object && stage < CHIP_TRACE_COUNT);
  counts[stage]++;
  if (stage == CHIP_TRACE_TERM_KBD_BYTES) accepted += x;
  if (stage == CHIP_TRACE_TERM_READ_BYTES && x > 0) consumed += x;
}
#include "nxterm_input_functions.inc"

int main(void)
{
  struct nxterm_state_s priv = {0};
  struct file file = { &priv, O_NONBLOCK };
  char buffer[16];
  assert(nxterm_read(&file, buffer, 1) == -EAGAIN);
  nxterm_kbdin(&priv, (const uint8_t *)"hello\r", 6);
  assert(nxterm_read(&file, buffer, 1) == 1 && buffer[0] == 'h');
  assert(nxterm_read(&file, buffer, sizeof(buffer)) == 5);
  assert(memcmp(buffer, "ello\r", 5) == 0);
  file.f_oflags = 0;
  waiting = &priv;
  assert(nxterm_read(&file, buffer, 1) == 1 && buffer[0] == 'z');
  assert(!priv.lock && !priv.nwaiters && priv.head == priv.tail);
  assert(accepted == 7 && consumed == 7);
  assert(counts[CHIP_TRACE_TERM_READ] == 4);
  assert(counts[CHIP_TRACE_TERM_READ_BYTES] == 4);
  assert(counts[CHIP_TRACE_TERM_ERROR] == 1);
  return 0;
}
