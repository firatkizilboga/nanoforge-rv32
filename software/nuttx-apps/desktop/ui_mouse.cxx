/* SPDX-License-Identifier: MIT */
/* Keep each input sample together until the desktop worker consumes it.
 * Updating CWidgetControl on the listener and polling it later lets subsequent
 * samples erase leftPressed/leftReleased before the queued poll sees them.
 */
#include <cstdlib>
#include <cerrno>
#include "graphics/nxwidgets/cwidgetcontrol.hxx"
#include "ui_worker.h"
#include "input_trace.h"

struct MouseSample
{
  NXWidgets::CWidgetControl *control;
  struct nxgl_point_s position;
  unsigned int buttons;
  uintptr_t window;
};

static void mouse_work(void *opaque)
{
  MouseSample *sample = static_cast<MouseSample *>(opaque);
  chip_trace_record(CHIP_TRACE_WORK_START, 0, 0, -1, sample->window);
  sample->control->newMouseEvent(&sample->position, sample->buttons);
  sample->control->pollEvents();
  chip_trace_record(CHIP_TRACE_WORK_DONE, 0, 0, -1, sample->window);
  std::free(sample);
}

int chip_ui_mouse(void *control, int x, int y, unsigned int buttons,
                   uintptr_t window)
{
  MouseSample *sample = static_cast<MouseSample *>(std::malloc(sizeof(MouseSample)));
  if (!sample) return -ENOMEM;
  sample->control = static_cast<NXWidgets::CWidgetControl *>(control);
  sample->position.x = x;
  sample->position.y = y;
  sample->buttons = buttons;
  sample->window = window;
  int result = chip_ui_queue(mouse_work, sample);
  if (result < 0) std::free(sample);
  else chip_trace_record(CHIP_TRACE_QUEUE, x, y, buttons, window);
  return result;
}
