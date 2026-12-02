/* SPDX-License-Identifier: MIT */
#include <cassert>
#include <cerrno>
#include <vector>
#include "graphics/nxwidgets/cwidgetcontrol.hxx"
#include "ui_worker.h"
#include "input_trace.h"
struct Job { chip_ui_callback callback; void *arg; };
static std::vector<Job> jobs;
static int reject;
static unsigned int counts[CHIP_TRACE_COUNT];

extern "C" int chip_ui_queue(chip_ui_callback callback, void *arg)
{
  if (reject) return -EAGAIN;
  Job job = { callback, arg };
  jobs.push_back(job);
  return 0;
}

extern "C" void chip_trace_record(unsigned int stage, int, int, int, uintptr_t)
{
  assert(stage < CHIP_TRACE_COUNT);
  counts[stage]++;
}

int main()
{
  NXWidgets::CWidgetControl control;
  // Listener receives press, movement, release before worker gets CPU time.
  assert(chip_ui_mouse(&control, 25, 450, 1, 0x1234) == 0);
  assert(chip_ui_mouse(&control, 26, 451, 1, 0x1234) == 0);
  assert(chip_ui_mouse(&control, 27, 452, 0, 0x1234) == 0);
  assert(control.polled.empty());
  reject = 1;
  assert(chip_ui_mouse(&control, 30, 460, 1, 0x1234) == -EAGAIN);
  assert(jobs.size() == 3);
  for (unsigned int i = 0; i < jobs.size(); i++)
    jobs[i].callback(jobs[i].arg);
  assert(control.polled.size() == 3);
  assert(control.polled[0].buttons == 1);
  assert(control.polled[1].buttons == 1);
  assert(control.polled[2].buttons == 0);
  for (unsigned int i = 0; i < 3; i++)
    {
      assert(control.polled[i].position.x == 25 + static_cast<int>(i));
      assert(control.polled[i].position.y == 450 + static_cast<int>(i));
    }
  assert(counts[CHIP_TRACE_QUEUE] == 3);
  assert(counts[CHIP_TRACE_WORK_START] == 3);
  assert(counts[CHIP_TRACE_WORK_DONE] == 3);
  return 0;
}
