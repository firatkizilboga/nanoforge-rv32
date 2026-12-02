/* SPDX-License-Identifier: Apache-2.0 */
#include <nuttx/config.h>
#include <nuttx/board.h>
#include <nuttx/drivers/ramdisk.h>
#include <nuttx/fs/fs.h>
#include <arch/board/board_memorymap.h>
#include <stdint.h>
#include <string.h>
#include <syslog.h>

void board_late_initialize(void)
{
  int ret;
#ifdef CONFIG_LITEX_APPLICATION_RAMDISK
  const uint8_t *image = (const uint8_t *)RAMDISK_START;
  uint32_t size;

  if (memcmp(image, "-rom1fs-", 8) != 0)
    {
      syslog(LOG_ERR, "Nano: missing application ROMFS at %08lx\n",
             (unsigned long)RAMDISK_START);
      return;
    }

  size = ((uint32_t)image[8] << 24) | ((uint32_t)image[9] << 16) |
         ((uint32_t)image[10] << 8) | image[11];
  if (size < 32 || size > RAMDISK_SIZE)
    {
      syslog(LOG_ERR, "Nano: invalid ROMFS length %lu\n", (unsigned long)size);
      return;
    }

  /* The entire reservation is page/sector aligned; never expose app pages.
   * ROMFS validates its on-image length and checksum when init mounts it. */
  ret = romdisk_register(0, image, RAMDISK_SIZE / 512, 512);
  if (ret < 0)
    {
      syslog(LOG_ERR, "Nano: ROMdisk registration failed: %d\n", ret);
      return;
    }

#endif /* CONFIG_LITEX_APPLICATION_RAMDISK */

#ifdef CONFIG_FS_PROCFS
  ret = nx_mount(NULL, "/proc", "procfs", 0, NULL);
  if (ret < 0)
    {
      syslog(LOG_ERR, "Nano: procfs mount failed: %d\n", ret);
    }
#endif

#ifdef CONFIG_FS_TMPFS
  ret = nx_mount(NULL, "/tmp", "tmpfs", 0, NULL);
  if (ret < 0)
    {
      syslog(LOG_ERR, "Nano: tmpfs mount failed: %d\n", ret);
    }
#endif
}
