/* SPDX-License-Identifier: MIT */
/* Keep the upstream NxWM desktop; adapt only its board input transport. */
#include <nuttx/config.h>
#include <nuttx/nx/nx.h>
#include <nuttx/nx/nxcursor.h>
#include <nuttx/input/mouse.h>
#include <arch/board/litex_memorymap.h>
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <sched.h>
#include <string.h>
#include <sys/ioctl.h>
#include <termios.h>
#include <unistd.h>
#include "cursor-arrow1-16x16.h"
#include "input_protocol.h"
#include "input_trace.h"
#include "ui_worker.h"
#include "hello_py.h"

extern int nxwm_main(int argc, char **argv);

/* Temporary bring-up diagnostics. This independent, sleeping task can report
 * an input-loop stall without depending on that loop or any NX request.
 * Register reads below are non-destructive: never read/pop RXTX here. */
static struct
{
  int fd;
  const char * volatile stage;
  volatile unsigned int rx_bytes;
  volatile unsigned int pings;
  volatile unsigned int rejected;
  volatile unsigned int polls;
  volatile unsigned int timeouts;
} health;

static unsigned long uart_status(unsigned int offset)
{
  return *(volatile uint32_t *)(LITEX_UART0_BASE + offset);
}

static int input_health(int argc, char **argv)
{
  unsigned int beat = 0;
  (void)argc;
  (void)argv;
  for (;;)
    {
      struct termios current = {0};
      int queued = -1;
      ioctl(health.fd, FIONREAD, (unsigned long)&queued);
      tcgetattr(health.fd, &current);
      printf("Nano input health: beat=%u stage=%s rx=%u ping=%u bad=%u "
             "poll=%u timeout=%u queued=%d hwempty=%lu pending=%lx enabled=%lx "
             "lflag=%lx min=%u\n",
             ++beat, health.stage, health.rx_bytes, health.pings,
             health.rejected, health.polls, health.timeouts, queued,
             uart_status(0x08), uart_status(0x10), uart_status(0x14),
             (unsigned long)current.c_lflag, (unsigned int)current.c_cc[VMIN]);
      chip_trace_report();
      fflush(stdout);
      sleep(2);
    }
  return 0;
}

struct input_context
{
  NXHANDLE nx;
  int x;
  int y;
  uint8_t buttons;
};

static void input_event(void *arg, uint8_t type, const uint8_t *data, size_t n)
{
  struct input_context *ctx = arg;
  int ret;
  if (type == CHIP_INPUT_PING)
    {
      health.stage = "ping-reply";
      health.pings++;
      puts("NANO-INPUT-ACK v1");
      fflush(stdout);
      return;
    }
  if (type == CHIP_INPUT_KEY)
    {
      health.stage = "nx-key";
      ret = nx_kbdin(ctx->nx, n, data);
      if (ret >= 0) chip_trace_record(CHIP_TRACE_KEY_SEND, n, data[0], -1, 0);
    }
  else
    {
      health.stage = "nx-mouse";
      if (type == CHIP_INPUT_MOUSE)
        {
          struct nxgl_point_s position;
          ctx->x = data[0] | (unsigned int)data[1] << 8;
          ctx->y = data[2] | (unsigned int)data[3] << 8;
          ctx->buttons = data[4];
          position.x = ctx->x;
          position.y = ctx->y;
          /* NX routes mouse events separately from its cursor drawing API. */
          if (nxcursor_setposition(ctx->nx, &position) < 0)
            fprintf(stderr, "Nano input: cursor move failed: %d\n", errno);
        }
      else ctx->buttons = 0;
      ret = nx_mousein(ctx->nx, ctx->x, ctx->y, ctx->buttons);
      if (ret >= 0)
        chip_trace_record(CHIP_TRACE_BRIDGE, ctx->x, ctx->y, ctx->buttons, 0);
    }
  if (ret < 0)
    {
      chip_trace_record(CHIP_TRACE_ERROR, -errno, 0, -1, 0);
      fprintf(stderr, "Nano input: NX event failed: %d\n", errno);
    }
}

static int seed_script(void)
{
  int fd = open("/tmp/hello.py", O_WRONLY | O_CREAT | O_EXCL, 0666);
  size_t done = 0;
  if (fd < 0) return errno == EEXIST ? 0 : -1;
  while (done < sizeof(hello_py) - 1)
    {
      ssize_t n = write(fd, hello_py + done, sizeof(hello_py) - 1 - done);
      if (n < 0 && errno == EINTR) continue;
      if (n <= 0) { close(fd); return -1; }
      done += n;
    }
  return close(fd);
}

static int run_desktop(int argc, char **argv)
{
  struct chip_input_parser parser = {0};
  struct input_context context = { .x = 320, .y = 240 };
  struct termios saved;
  struct termios raw;
  uint8_t buffer[64];
  struct pollfd input = {0};
  int result = 1;
  int fd;

  /* Open/configure the sole runtime UART reader BEFORE creating any terminal
   * tasks. Every NxWM terminal uses /dev/nxtermN for stdin, never this UART. */
  fd = open("/dev/console", O_RDONLY);
  if (fd < 0 || tcgetattr(fd, &saved) < 0)
    { perror("Nano input: console"); if (fd >= 0) close(fd); return 1; }
  raw = saved;
  raw.c_lflag &= ~(ICANON | ECHO | ISIG);
  raw.c_iflag &= ~(ICRNL | INLCR | IGNCR | ISTRIP | IXON | IXOFF);
  raw.c_cc[VMIN] = 1;
  raw.c_cc[VTIME] = 0;
  if (tcsetattr(fd, TCSANOW, &raw) < 0)
    { perror("Nano input: raw UART"); close(fd); return 1; }
  health.fd = fd;
  health.stage = "nxwm-start";
  if (task_create("input_health", 110, 4096, input_health, NULL) < 0)
    { perror("Nano input: health task"); goto out; }
  if (seed_script() < 0)
    { perror("Nano: /tmp/hello.py"); goto out; }
  {
    int error = chip_ui_worker_start();
    if (error < 0)
      { fprintf(stderr, "Nano: desktop worker failed: %d\n", error); goto out; }
  }
  if (nxwm_main(argc, argv) != 0) goto out;
  health.stage = "nx-connect";
  context.nx = nx_connect();
  if (!context.nx) { perror("Nano input: nx_connect"); goto out; }
  /* This connection has no windows: its only incoming event is CONNECTED. */
  health.stage = "nx-cursor";
  if (nx_eventhandler(context.nx) < 0 ||
      nxcursor_setimage(context.nx, &g_arrow1Cursor) < 0 ||
      nxcursor_enable(context.nx, true) < 0)
    { perror("Nano input: NX setup"); goto disconnect; }
  {
    const uint8_t initial_mouse[] = {0x40, 0x01, 0xf0, 0x00, 0};
    input_event(&context, CHIP_INPUT_MOUSE, initial_mouse, sizeof(initial_mouse));
  }
  puts("NANO-DESKTOP-READY v1 640x480");
  fflush(stdout);
  input.fd = fd;
  input.events = POLLIN;
  for (;;)
    {
      /* A disconnected laptop must not leave a drag/button stuck down. */
      health.stage = "uart-poll";
      health.polls++;
      int ready = poll(&input, 1, 1000);
      if (ready < 0 && errno == EINTR) continue;
      if (ready < 0 || (input.revents & (POLLERR | POLLHUP | POLLNVAL))) break;
      if (!ready)
        {
          health.timeouts++;
          if (context.buttons) input_event(&context, CHIP_INPUT_RELEASE, NULL, 0);
          continue;
        }
      health.stage = "uart-read";
      ssize_t n = read(fd, buffer, sizeof(buffer));
      if (n < 0 && errno == EINTR) continue;
      if (n <= 0) break;
      health.rx_bytes += n;
      health.stage = "parse";
      for (ssize_t i = 0; i < n; i++)
        chip_input_feed(&parser, buffer[i], input_event, &context);
      health.rejected = parser.rejected;
    }
  perror("Nano input: UART stopped");
disconnect:
  nx_disconnect(context.nx);
out:
  health.stage = "stopped";
  tcsetattr(fd, TCSANOW, &saved);
  close(fd);
  return result;
}

int main(int argc, char **argv)
{
  /* Launching the built-in again must not create another UART reader/NxWM. */
  static unsigned int started;
  if (__sync_lock_test_and_set(&started, 1))
    {
      fputs("desktop: already started; reset/reload to restart it\n", stderr);
      return 1;
    }
  return run_desktop(argc, argv);
}
