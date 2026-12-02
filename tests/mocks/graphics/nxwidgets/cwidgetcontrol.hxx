/* SPDX-License-Identifier: MIT */
/* Minimal stateful stand-in; this tests sample ordering, not NX rendering. */
#ifndef CHIP_TEST_WIDGET_CONTROL_HXX
#define CHIP_TEST_WIDGET_CONTROL_HXX
#include <stdint.h>
#include <vector>
struct nxgl_point_s { int16_t x; int16_t y; };
namespace NXWidgets
{
struct Sample { nxgl_point_s position; uint8_t buttons; };
class CWidgetControl
{
public:
  Sample current;
  std::vector<Sample> polled;
  void newMouseEvent(const nxgl_point_s *position, uint8_t buttons)
  {
    current.position = *position;
    current.buttons = buttons;
  }
  bool pollEvents()
  {
    polled.push_back(current);
    return true;
  }
};
}
#endif
