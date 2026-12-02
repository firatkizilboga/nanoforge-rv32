/* SPDX-License-Identifier: MIT */
/* SLIP framing, version/type/payload, CRC-16/XMODEM (big-endian trailer).
 * UART noise, malformed escapes and oversized packets discard a whole frame.
 * Only recognized, length-checked packets reach NX. No networking channel yet.
 */
#include "input_protocol.h"

uint16_t chip_input_crc(const uint8_t *data, size_t length)
{
  uint16_t crc = 0;
  size_t i;
  unsigned int bit;
  for (i = 0; i < length; i++)
    {
      crc ^= (uint16_t)data[i] << 8;
      for (bit = 0; bit < 8; bit++)
        {
          crc = (crc & 0x8000) ? (crc << 1) ^ 0x1021 : crc << 1;
        }
    }
  return crc;
}

static void dispatch(struct chip_input_parser *p, chip_input_callback callback,
                     void *context)
{
  size_t n = p->used;
  uint8_t type;
  if (p->discard || p->escaped || n < 4 ||
      p->bytes[0] != CHIP_INPUT_VERSION ||
      chip_input_crc(p->bytes, n - 2) !=
        ((uint16_t)p->bytes[n - 2] << 8 | p->bytes[n - 1]))
    {
      p->rejected++;
      return;
    }
  type = p->bytes[1];
  n -= 4;
  if ((type == CHIP_INPUT_KEY && n >= 1 && n <= 32) ||
      (type == CHIP_INPUT_MOUSE && n == 5 &&
       (p->bytes[6] & ~7u) == 0 &&
       (p->bytes[2] | (unsigned int)p->bytes[3] << 8) < 640 &&
       (p->bytes[4] | (unsigned int)p->bytes[5] << 8) < 480) ||
      ((type == CHIP_INPUT_RELEASE || type == CHIP_INPUT_PING) && n == 0))
    {
      callback(context, type, p->bytes + 2, n);
    }
  else
    {
      p->rejected++;
    }
}

void chip_input_feed(struct chip_input_parser *p, uint8_t byte,
                     chip_input_callback callback, void *context)
{
  if (byte == 0xc0)
    {
      if (p->started && (p->used || p->discard || p->escaped))
        {
          dispatch(p, callback, context);
        }
      p->used = p->discard = p->escaped = 0;
      p->started = 1;
      return;
    }
  if (!p->started || p->discard) return;
  if (p->escaped)
    {
      p->escaped = 0;
      if (byte == 0xdc) byte = 0xc0;
      else if (byte == 0xdd) byte = 0xdb;
      else { p->discard = 1; return; }
    }
  else if (byte == 0xdb)
    {
      p->escaped = 1;
      return;
    }
  if (p->used == sizeof(p->bytes)) { p->discard = 1; return; }
  p->bytes[p->used++] = byte;
}
