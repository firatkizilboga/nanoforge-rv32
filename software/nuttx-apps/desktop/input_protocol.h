/* SPDX-License-Identifier: MIT */
#ifndef CHIP_INPUT_PROTOCOL_H
#define CHIP_INPUT_PROTOCOL_H
#include <stddef.h>
#include <stdint.h>

#define CHIP_INPUT_MAX 68
#define CHIP_INPUT_VERSION 1
#define CHIP_INPUT_KEY 1
#define CHIP_INPUT_MOUSE 2
#define CHIP_INPUT_RELEASE 3
#define CHIP_INPUT_PING 4
typedef void (*chip_input_callback)(void *, uint8_t, const uint8_t *, size_t);

struct chip_input_parser
{
  uint8_t bytes[CHIP_INPUT_MAX];
  size_t used;
  unsigned int escaped;
  unsigned int discard;
  unsigned int started;
  unsigned int rejected;
};

uint16_t chip_input_crc(const uint8_t *data, size_t length);
void chip_input_feed(struct chip_input_parser *parser, uint8_t byte,
                     chip_input_callback callback, void *context);
#endif
