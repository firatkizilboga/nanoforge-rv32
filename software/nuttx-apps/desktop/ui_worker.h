/* SPDX-License-Identifier: MIT */
#ifndef CHIP_UI_WORKER_H
#define CHIP_UI_WORKER_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
typedef void (*chip_ui_callback)(void *);
int chip_ui_worker_start(void);
int chip_ui_queue(chip_ui_callback callback, void *arg);
int chip_ui_is_worker(void);
int chip_ui_mouse(void *control, int x, int y, unsigned int buttons,
                   uintptr_t window);
#ifdef __cplusplus
}
#endif
#endif
