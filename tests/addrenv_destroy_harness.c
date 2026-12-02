/* SPDX-License-Identifier: Apache-2.0 */
/* Exercise the actual upstream destructor with private/shared table models. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define ARCH_SPGTS 1
#define ENTRIES_PER_PGT 1024
#define ARCH_ADDRENV_VBASE 0x10000000u
#define DEBUGASSERT assert
#define UP_ISB() ((void)0)
#define UP_DMB() ((void)0)
#define OK 0
typedef struct { uintptr_t spgtables[1]; } arch_addrenv_t;

static uintptr_t kernel[1024], root[1024], text[1024], data[1024];
static uintptr_t kernel_table[1024];
static uintptr_t g_kernel_mappings;
static uintptr_t freed[32];
static int count, shared_walks;

static uintptr_t pte(uintptr_t address) { return (address >> 2) | 1; }
static uintptr_t mmu_pte_to_paddr(uintptr_t entry) {
    return (entry << 2) & ~(uintptr_t)0xfff;
}
static size_t mmu_get_region_size(int level) { assert(level == 1); return 0x400000; }
static bool vaddr_is_shm(uintptr_t address) { (void)address; return false; }
static uintptr_t riscv_pgvaddr(uintptr_t address) {
    if (!address) return 0;
    if (address == 0x40100000) return (uintptr_t)root;
    if (address == 0x40101000) return (uintptr_t)text;
    if (address == 0x40102000) return (uintptr_t)data;
    /* Baseline enters shared mappings. Return safe model storage so the test
     * can report the ownership violation rather than crash the host process. */
    if (address == 0x40084000 || address == 0x80000000) {
        ++shared_walks;
        return (uintptr_t)kernel_table;
    }
    fprintf(stderr, "unexpected page-table walk: %lx\n", (unsigned long)address);
    exit(2);
}
static void mm_pgfree(uintptr_t address, int pages) {
    assert(pages == 1);
    assert(count < 32);
    for (int i = 0; i < count; ++i) assert(freed[i] != address);
    freed[count++] = address;
}

#include "destroy.inc"

static void setup(void) {
    memset(kernel, 0, sizeof(kernel));
    memset(root, 0, sizeof(root));
    memset(text, 0, sizeof(text));
    memset(data, 0, sizeof(data));
    memset(kernel_table, 0, sizeof(kernel_table));
    count = shared_walks = 0;
    g_kernel_mappings = (uintptr_t)kernel;
    kernel[256] = pte(0x40084000);
    kernel[512] = pte(0x80000000) | 0x26; /* Shared large I/O leaf. */
    kernel_table[0] = pte(0x40000000);
    memcpy(root, kernel, sizeof(root));
}
int main(int argc, char **argv) {
    assert(argc == 2);
    int scenario = atoi(argv[1]);
    setup();
    arch_addrenv_t environment = {{0x40100000}};
    if (scenario != 1) {
        root[64] = pte(0x40101000);
        root[65] = pte(0x40102000);
        text[0] = pte(0x40103000);
        text[1] = pte(0x40104000);
        data[1] = pte(0x40105000);
    }
    if (scenario == 2) environment.spgtables[0] = 0;
    assert(up_addrenv_destroy(&environment) == OK);
    assert(shared_walks == 0);
    assert(environment.spgtables[0] == 0);
    assert(kernel[256] == pte(0x40084000));
    assert(kernel_table[0] == pte(0x40000000));
    assert(count == (scenario == 0 ? 6 : scenario == 1 ? 1 : 0));
    if (scenario == 0) {
        assert(freed[0] == 0x40103000 && freed[1] == 0x40104000);
        assert(freed[2] == (uintptr_t)text);
        assert(freed[3] == 0x40105000 && freed[4] == (uintptr_t)data);
        assert(freed[5] == 0x40100000);
    }
    return 0;
}
