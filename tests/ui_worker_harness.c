/* SPDX-License-Identifier: MIT */
#include <pthread.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>
#include "ui_worker.h"

static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t changed = PTHREAD_COND_INITIALIZER;
static int entered;
static int release_worker;
static int completed;
static int wrong_order;
static int identifiers[64];
static int opened_later;
static int descriptor_result;
static int worker_identity;

static void block_worker(void *arg)
{
  (void)arg;
  pthread_mutex_lock(&lock);
  worker_identity = chip_ui_is_worker();
  entered = 1;
  pthread_cond_broadcast(&changed);
  while (!release_worker) pthread_cond_wait(&changed, &lock);
  pthread_mutex_unlock(&lock);
}

static void record(void *arg)
{
  pthread_mutex_lock(&lock);
  if (*(int *)arg != completed) wrong_order = 1;
  completed++;
  pthread_cond_broadcast(&changed);
  pthread_mutex_unlock(&lock);
}

static void descriptor_check(void *arg)
{
  (void)arg;
  pthread_mutex_lock(&lock);
  descriptor_result = write(opened_later, "x", 1) == 1 ? 1 : -1;
  pthread_cond_broadcast(&changed);
  pthread_mutex_unlock(&lock);
}

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "Failed: %s\n", #x); return 1; } } while (0)
int main(void)
{
  alarm(5);
  CHECK(!chip_ui_is_worker());
  CHECK(chip_ui_queue(record, identifiers) == -ENODEV);
  CHECK(chip_ui_worker_start() == 0);
  CHECK(chip_ui_worker_start() == 0);
  CHECK(chip_ui_queue(NULL, NULL) == -EINVAL);
  CHECK(chip_ui_queue(block_worker, NULL) == 0);
  pthread_mutex_lock(&lock);
  while (!entered) pthread_cond_wait(&changed, &lock);
  pthread_mutex_unlock(&lock);
  CHECK(worker_identity);
  CHECK(!chip_ui_is_worker());
  for (int i = 0; i < 64; i++)
    {
      identifiers[i] = i;
      CHECK(chip_ui_queue(record, &identifiers[i]) == 0);
    }
  CHECK(chip_ui_queue(record, identifiers) == -EAGAIN);
  pthread_mutex_lock(&lock);
  release_worker = 1;
  pthread_cond_broadcast(&changed);
  while (completed < 64) pthread_cond_wait(&changed, &lock);
  pthread_mutex_unlock(&lock);
  CHECK(!wrong_order);
  opened_later = open("/dev/null", O_WRONLY);
  CHECK(opened_later >= 0);
  CHECK(chip_ui_queue(descriptor_check, NULL) == 0);
  pthread_mutex_lock(&lock);
  while (!descriptor_result) pthread_cond_wait(&changed, &lock);
  pthread_mutex_unlock(&lock);
  CHECK(descriptor_result == 1);
  close(opened_later);
  return 0;
}
