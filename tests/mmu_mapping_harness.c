/* Host-side model of the page-table helpers used by the actual map_region.
 * This tests table selection/bounds, not RISC-V instructions or hardware.
 */

#include <assert.h>
#include <stdint.h>
#include <stdlib.h>

#define RV_MMU_PAGE_SHIFT 12
#define RV_MMU_PAGE_MASK 4095
#define RV_MMU_PAGE_ENTRIES 1024
#define KMM_PAGE_SIZE 4096
#define KMM_SPBASE_IDX 1
#define KMM_PBASE_IDX 2
#define MMU_UPGT_FLAGS 1
#define DEBUGASSERT assert

static uintptr_t l1[1024];
static uintptr_t l2[8][1024] __attribute__((aligned(4096)));
static int allocated;

#define KMM_SPBASE ((uintptr_t)l1)

static uintptr_t slab_alloc(void)
{
  assert(allocated < 8);
  return (uintptr_t)l2[allocated++];
}

static uintptr_t mmu_ln_getentry(int level, uintptr_t base, uintptr_t address)
{
  assert(level == 1 && base == (uintptr_t)l1);
  return l1[address >> 22];
}

static uintptr_t mmu_pte_to_paddr(uintptr_t entry)
{
  return entry & ~(uintptr_t)4095;
}

static void mmu_ln_setentry(int level, uintptr_t base, uintptr_t physical,
                            uintptr_t address, uint32_t flags)
{
  uintptr_t *table = (uintptr_t *)base;
  unsigned int index = level == 1 ? address >> 22 : (address >> 12) & 1023;
  table[index] = physical | flags;
}

/* Extracted unchanged from the checked-out NuttX implementation by the test. */
#include "map_region.inc"

static void check_region(uintptr_t physical, uintptr_t virtual_address,
                         size_t size, uint32_t flags)
{
  for (size_t offset = 0; offset < size; offset += 4096)
    {
      uintptr_t address = virtual_address + offset;
      uintptr_t base = mmu_pte_to_paddr(l1[address >> 22]);
      assert(base != 0);
      uintptr_t *table = (uintptr_t *)base;
      assert(table[(address >> 12) & 1023] == ((physical + offset) | flags));
    }
}

int main(int argc, char **argv)
{
  assert(argc == 2);
  switch (atoi(argv[1]))
    {
      case 0: /* Existing Arty-style 4 MiB regions. */
        map_region(0x40000000, 0x40000000, 0x400000, 0xb);
        map_region(0x40400000, 0x40400000, 0x400000, 0x7);
        check_region(0x40000000, 0x40000000, 0x400000, 0xb);
        check_region(0x40400000, 0x40400000, 0x400000, 0x7);
        assert(allocated == 2);
        break;

      case 1: /* Proposed 1 MiB kernel area followed by a 4 MiB page pool. */
        map_region(0x40000000, 0x40000000, 0x100000, 0xb);
        map_region(0x40100000, 0x40100000, 0x400000, 0x7);
        check_region(0x40000000, 0x40000000, 0x100000, 0xb);
        check_region(0x40100000, 0x40100000, 0x400000, 0x7);
        assert(allocated == 2);
        break;

      case 2: /* Two pages straddling a table boundary. */
        map_region(0x403ff000, 0x403ff000, 8192, 0x7);
        check_region(0x403ff000, 0x403ff000, 8192, 0x7);
        assert(allocated == 2);
        break;

      case 3: /* Non-identity mapping with an unaligned-to-4MiB start. */
        map_region(0x40100000, 0x10100000, 0x500000, 0x7);
        check_region(0x40100000, 0x10100000, 0x500000, 0x7);
        assert(allocated == 2);
        break;

      case 4: /* Adjacent regions inside one table retain permissions. */
        map_region(0x40000000, 0x40000000, 0x80000, 0xb);
        map_region(0x40080000, 0x40080000, 0x80000, 0x7);
        check_region(0x40000000, 0x40000000, 0x80000, 0xb);
        check_region(0x40080000, 0x40080000, 0x80000, 0x7);
        assert(allocated == 1);
        break;

      case 5:
        map_region(0x40000000, 0x40000000, 0, 0x7);
        assert(allocated == 0);
        break;

      default:
        return 1;
    }
  return 0;
}
