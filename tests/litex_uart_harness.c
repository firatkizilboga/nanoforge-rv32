/* SPDX-License-Identifier: MIT */
/* Model the pinned LiteX UART: W1C RX event pops exactly one FIFO byte.
 * Includes real extracted NuttX lower-half functions, not a rewritten driver.
 * Does not model interrupts/CPU timing or establish on-board reliability.
 */
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

#define UART_RXTX_OFFSET 0
#define UART_EV_PENDING_OFFSET 16
#define UART_EV_ENABLE_OFFSET 20
#define LITEX_CONSOLE_BASE 0x1000
#define UART_EV_RX 2
#define UART_EV_TX 1
typedef unsigned int irqstate_t;
struct up_dev_s { uint8_t im; };
struct uart_dev_s { void *priv; };
static const uint8_t ping[] = {0xc0, 1, 4, 0x73, 0xb5, 0xc0};
static unsigned int head;
static unsigned int enabled;

irqstate_t enter_critical_section(void) { return 0; }
void leave_critical_section(irqstate_t flags) { (void)flags; }
uint32_t up_serialin(struct up_dev_s *priv, unsigned int offset)
{
  (void)priv;
  if (offset == UART_RXTX_OFFSET) return head < sizeof(ping) ? ping[head] : 0;
  return UART_EV_TX | (head < sizeof(ping) ? UART_EV_RX : 0);
}
void up_serialout(struct up_dev_s *priv, unsigned int offset, uint32_t value)
{
  (void)priv;
  if (offset == UART_EV_ENABLE_OFFSET) enabled = value;
}
uint8_t getreg8(uintptr_t address)
{
  (void)address;
  return UART_EV_TX | (head < sizeof(ping) ? UART_EV_RX : 0);
}
void putreg8(uint8_t value, uintptr_t address)
{
  if (address == LITEX_CONSOLE_BASE + UART_EV_PENDING_OFFSET &&
      (value & UART_EV_RX) && head < sizeof(ping)) head++;
}
void uart_xmitchars(struct uart_dev_s *dev) { (void)dev; }

#include "uart_functions.inc"

#define CHECK(condition) do { if (!(condition)) { \
  fprintf(stderr, "check failed: %s (head=%u)\n", #condition, head); return 1; \
} } while (0)

int main(int argc, char **argv)
{
  struct up_dev_s priv = { .im = UART_EV_RX };
  struct uart_dev_s dev = { .priv = &priv };
  CHECK(argc == 2);
  switch (atoi(argv[1]))
    {
      case 0:
        up_rxint(&dev, false);
        CHECK(enabled == 0 && head == 0);
        up_rxint(&dev, true);
        CHECK(enabled == UART_EV_RX && head == 0);
        break;
      case 1:
        up_txint(&dev, true);
        CHECK(enabled == (UART_EV_RX | UART_EV_TX) && head == 0);
        up_txint(&dev, false);
        CHECK(enabled == UART_EV_RX && head == 0);
        break;
      case 2:
        for (unsigned int i = 0; i < sizeof(ping); i++)
          {
            unsigned int status = 99;
            up_rxint(&dev, false);
            up_txint(&dev, true);
            up_rxint(&dev, true);
            CHECK(up_receive(&dev, &status) == ping[i]);
            CHECK(status == 0 && head == i + 1);
            up_txint(&dev, false);
          }
        CHECK(head == sizeof(ping));
        break;
      default: return 2;
    }
  return 0;
}
