/* SPDX-License-Identifier: MIT */
/* NX connection mqd_t values belong to the desktop task group's descriptor
 * table. Its deferred widget work must run in a pthread sharing that table,
 * not in the kernel LPWORK task. Never block the NX listener on a full queue:
 * the active worker may be waiting for a reply delivered by that listener.
 */
#include <pthread.h>
#include <stdbool.h>
#include <errno.h>
#include <sched.h>
#include "ui_worker.h"

#define JOB_COUNT 64
#ifndef CHIP_UI_STACKSIZE
#define CHIP_UI_STACKSIZE 8192
#endif
static struct
{
  chip_ui_callback callback;
  void *arg;
} jobs[JOB_COUNT];
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t available = PTHREAD_COND_INITIALIZER;
static unsigned int head;
static unsigned int tail;
static unsigned int count;
static bool started;
static pthread_t worker_id;

static void *ui_worker(void *unused)
{
  (void)unused;
  for (;;)
    {
      chip_ui_callback callback;
      void *arg;
      pthread_mutex_lock(&lock);
      while (!count) pthread_cond_wait(&available, &lock);
      callback = jobs[tail].callback;
      arg = jobs[tail].arg;
      tail = (tail + 1) % JOB_COUNT;
      count--;
      pthread_mutex_unlock(&lock);
      callback(arg);
    }
  return NULL;
}

int chip_ui_worker_start(void)
{
  pthread_attr_t attr;
  struct sched_param priority = { .sched_priority = 100 };
  int ret;
  pthread_mutex_lock(&lock);
  if (started) { pthread_mutex_unlock(&lock); return 0; }
  ret = pthread_attr_init(&attr);
  if (ret != 0) { pthread_mutex_unlock(&lock); return -ret; }
  ret = pthread_attr_setstacksize(&attr, CHIP_UI_STACKSIZE);
  if (!ret) ret = pthread_attr_setdetachstate(&attr, PTHREAD_CREATE_DETACHED);
#ifdef __NuttX__
  if (!ret) ret = pthread_attr_setschedparam(&attr, &priority);
#else
  (void)priority;
#endif
  if (!ret) ret = pthread_create(&worker_id, &attr, ui_worker, NULL);
  pthread_attr_destroy(&attr);
  if (!ret) started = true;
  pthread_mutex_unlock(&lock);
  return -ret;
}

int chip_ui_is_worker(void)
{
  int result;
  pthread_mutex_lock(&lock);
  result = started && pthread_equal(pthread_self(), worker_id);
  pthread_mutex_unlock(&lock);
  return result;
}

int chip_ui_queue(chip_ui_callback callback, void *arg)
{
  int ret = 0;
  if (!callback) return -EINVAL;
  pthread_mutex_lock(&lock);
  if (!started) ret = -ENODEV;
  else if (count == JOB_COUNT) ret = -EAGAIN;
  else
    {
      jobs[head].callback = callback;
      jobs[head].arg = arg;
      head = (head + 1) % JOB_COUNT;
      count++;
      pthread_cond_signal(&available);
    }
  pthread_mutex_unlock(&lock);
  return ret;
}
