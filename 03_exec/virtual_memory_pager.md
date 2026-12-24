[← Home](../README.md) · [Exec](README.md)

# Virtual Memory and Pager — Page Table, Extended Memory, Paging

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE (exec 53.x); differences in 54.x are marked

## Overview

Start a Shell command on a stock AmigaOS 4.1 FE system and, with bad luck, the mouse pointer stops. The processor is idle, the USB driver is healthy, and nothing has crashed. Two tasks were mapping and unmapping memory pages at the same moment, and each holds a lock the other one needs.

This is the layer below `AllocVecTags()`: pages, mappings and pagers. Most programs never call it directly, but every program uses it, because loading code, starting a command and allocating a buffer all change the page table. The layer explains several things that look unrelated: why a pointer is not a physical address, how a program can use memory beyond its address space, what paging can and cannot do, and why exec sometimes hangs with nobody at fault but itself.

AmigaOS 3.x had none of this. An address was a wire on the bus, memory fragmentation was permanent, and a missing megabyte stayed missing. ExecSG maps scattered physical pages to a continuous range of addresses, so physical fragmentation no longer limits a normal allocation.

The structure layouts below were read from exec 53.89 on an emulated X5000. They are private: use them for debugging, never in a program.

---

## Four Layers

```mermaid
flowchart TB
    API["AllocVecTags, stacks,<br/>program loader"] --> VMA["VM areas<br/>who owns which addresses"]
    EXT["Extended memory object<br/>Map() and Unmap()"] --> VMA
    VMA --> PG["Page layer<br/>one descriptor per 4 KiB page"]
    PG --> BE["Page backend<br/>pool of physical pages"]
    PG --> PT["Page table<br/>one entry per virtual page"]
    PG -->|"page is swapped out"| PAGER["Pager<br/>RAM or disk"]
    PT --> MISS["TLB miss handler<br/>reads the entry"]
    MISS -->|"valid entry"| TLB["TLB in the CPU"]
    MISS -->|"invalid entry"| FAULT["Page fault handler"]
    FAULT --> VMA
```

The path from the page table to the TLB is that of the X5000, where the kernel fills the TLB `[RE]`. The G4 of the Pegasos II searches its table in hardware `[Web]`, see [MMU](../17_powerpc/mmu.md#hash-table-machines).

| Layer | Question it answers | Evidence |
|---|---|---|
| VM area | Which address ranges exist, and for what? | `[Live]` list below |
| Page layer | Which physical page is behind a virtual page? | `[RE]` `PageGet`, `PageMap`, `PageUnmap`, `PageDrop` in `kernel.debug` |
| Page backend | Which physical pages are free? | `[RE]` `PageBackendAlloc`, `PageBackendFree` |
| Pager | Where is the content of a page that is not in RAM? | `[RE]` `PagerPageIn`, `PagerPageOut` |

The function names come from the debug strings of the kernel; the entry points are `Private...` vectors of the `main` interface (x5000-emu, `docs/os4-internals.md` §2.3) `[RE]`.

### VM Areas of a Running System

Read from guest memory `[Live]` exec 53.89, emulated X5000 with 2 GiB:

| Virtual range | Name or use | Priority |
|---|---|---|
| 0x00BF0000–0x00BFFFFF | CIA interceptor | |
| 0x00DA0000–0x00DFFFFF | custom chip interceptor | |
| 0x00F80000–0x00FFFFFF | Kickstart ROM interceptor | |
| 0x01800000–0x01FFFFFF | kernel text segment | |
| 0x02000000–0x0239FFFE | kernel static data segment | |
| 0x10000000–0x6FFFFFFF | primary heap: data of all programs | 70 |
| 0x70000000–0x7FFFFFFF | executable heap: program code | −120 |
| 0x80000000–0x87FFFFFF | PCI memory | |
| 0xE0000000–0xEFFFFFFF | kernel heap: slab caches, task contexts | |
| 0xFE000000–0xFEFFFFFF | processor configuration space | |

The primary and the executable heap have the same ranges on the emulated Pegasos II and Sam460ex (54.30). The kernel heap has it on the Pegasos II; on the Sam460ex it is 0xF0000000–0xFFFFFFFF. **Classic is different:** primary heap 0x20000000–0x3FFFFFFF, only 512 MiB; executable heap 0x10000000–0x1FFFFFFF, 256 MiB; kernel heap 0xC0000000–0xC7FFFFFF, 128 MiB `[Live]` (boot log).

The three interceptors are a trap for old software. No memory exists at the addresses of the custom chips, but the areas have a fault handler of their own `[Live]` `[RE]`, so an access can be recognized. What the handler does with it was not examined.

<img src="assets/heaps_native_and_classic.svg" width="960" alt="Two address spaces of 4 GiB to scale. X5000 and Pegasos II: primary heap of 1.5 GiB, executable heap of 256 MiB above it, kernel heap of 256 MiB at 0xE0000000. Classic: executable heap of 256 MiB, primary heap of 512 MiB above it, kernel heap of 128 MiB at 0xC0000000.">

*Ranges of the three heaps `[Live]`: X5000 with exec 53.89, Pegasos II with 54.30, Classic with 53.70, all emulated. The Kickstart region below 0x10000000 is drawn in [Kernel Cold Start](../02_boot/kernel_coldstart.md).*

The primary and the executable heap together are 1.75 GiB of address space, 768 MiB on Classic, shared by all programs. This, and not the amount of RAM, is the limit on a machine with more memory.

---

## The Page Table

The e5500 core has no hardware that searches a page table. When the Translation Lookaside Buffer (TLB) has no entry for an address, the processor raises an exception and the kernel supplies one. ExecSG on this machine uses the simplest table that is possible: one flat array for the whole 4 GiB address space, 2^20 entries of 8 bytes, 8 MiB in total, at 0x01000000 `[Live]` (x5000-emu, `docs/os4-internals.md` §2.2).

The meaning of the bits follows from the TLB miss handler, which copies them into the MMU assist registers (MAS) `[RE]` exec 53.89, `kernel.debug` link address 0x010013F8. Bits are numbered by value, `1<<n`, not in PowerPC numbering.

<img src="assets/page_table_entry_bits.svg" width="980" alt="Bit fields of the two words of a page table entry. Word 0: physical page in bits 31 to 12, six rights in bits 5 to 0. Word 1: physical address bits 35 to 32 in bits 31 to 28, cache attributes W, I, M, G in bits 4 to 1, invalid in bit 0. Below each word, the bits of entries that were found.">

*Fields `[RE]` exec 53.89, the TLB miss handler; examples `[Live]`, emulated X5000, from the table below. "Not examined" means that the use of these bits was not looked into.*

The entry for an address is at `0x01000000 + (address >> 12) * 8`. Word 0 goes to MAS3 as a whole: the physical page, address bits 31 to 12 (mask 0xFFFFF000), and the rights (mask 0x3F). Word 1 holds the physical address bits 35 to 32 (mask 0xF0000000, to MAS7), the cache attributes (mask 0x1E, to MAS2) and the invalid bit `[RE]` exec 53.89.

The rights are 0x01 supervisor read, 0x02 user read, 0x04 supervisor write, 0x08 user write, 0x10 supervisor execute and 0x20 user execute. In word 1, 0x10 is write-through, 0x08 cache-inhibited, 0x04 coherent, 0x02 guarded and 0x01 invalid.

The handler tests the lowest bit of word 1 first. If it is set, control passes to the data storage exception at vector 0x300 and nothing is loaded into the TLB. A page can therefore keep its old physical address and rights in word 0 and still be inaccessible. [Live Inspection](../13_diagnostics/live_inspection.md#translating-by-hand) shows the walk for one address as a picture.

Entries as found `[Live]`:

| Memory | Rights | Word 1, low bits | Meaning |
|---|---|---|---|
| Heap data | 0x0F | 0x0 | read/write, cached |
| Program code | 0x33 | 0x0 | read/execute |
| Constants | 0x03 | 0x0 | read-only |
| Buffer of diskcache.library | 0x05 | 0x0 | supervisor only |
| Page table | 0x07 | 0x4 | user read-only, coherent. This entry is not used: a TLB1 entry covers the range. It is for the supervisor only up to 54.30, so a read by a program raises an exception, and allows reading in 54.57 `[RE]` ([MMU](../17_powerpc/mmu.md#tlb1-what-is-mapped-for-good)) |
| PCI memory window | 0x0F | 0xC | cache-inhibited, coherent |
| Processor configuration space | 0x0F | 0xA | cache-inhibited, guarded |
| Page 0, guard pages | any | 0x1 | invalid |

The supervisor-only entries are one block of 202 MiB (51,744 pages) in the primary heap. Its first page holds a root block of the SmartFilesystem (SFS), and its address is stored next to the base of diskcache.library `[Live]`. Programs cannot read cached disk blocks directly.

There is one table, and a task switch does not change it. That is the technical form of "one address space".

Virtual and physical addresses have no fixed relation in the heap. Apart from the diskcache.library buffer, 59,006 heap pages were mapped in the measured system, and 54,134 of them were followed by their physical neighbor `[Live]`. Long physically contiguous runs are common right after boot, and that is why a driver that ignores fragmentation seems to work until the machine has been used for a day `[Inferred]`.

### The `mmu` Interface

exec.library exports `MMUIFace` with `GetMemoryAttrs()`, `SetMemoryAttrs()`, `MapMemory()`, `UnmapMemory()`, `RemapMemory()` and `GetPhysicalAddress()` `[SDK]` `interfaces/exec.h`. All are documented to need supervisor mode and carry the same warning: they are "extremely dangerous", because the architecture "is not publically documented" `[AutoDoc]` `exec.doc/MMU`. The attributes use the `MEMATTRF_` constants, not the bits of the table.

`GetMemoryAttrs()` is usable for diagnostics, with these limits `[Live]` exec 53.89, 54.30 and 54.57:

- For unmapped addresses exec 53.89 returns 0, which is also the value of `MEMATTRF_SUPER_RW`. exec 54.30 and 54.57 return the documented `MEMATTRF_NOT_MAPPED`, 0x400. Test for both.
- For the guard pages below a process stack it reported `MEMATTRF_READ_WRITE` and a physical address, although such pages are inaccessible. It does not report the invalid bit `[Inferred]` from comparing its output with the table layout above.
- For 0x80000000 it returned undocumented high bits. Mask the result.
- It disables interrupts and locks and unlocks the page in every call `[RE]` exec 53.89. Do not scan the address space with it.

---

## Extended Memory Objects

The primary heap has 1.5 GiB of addresses (512 MiB on Classic), shared by all programs. An *extended memory object* separates memory from addresses: it is a set of pages without an address, of a size given in 64 bits. The program maps a window onto it when it needs the data `[AutoDoc]` `exec.doc/ASOT_EXTMEM`.

The object is created with `AllocSysObjectTags(ASOT_EXTMEM, ...)`. The pointer it returns is an interface:

```c sdk=exec/extmem.h
struct ExtMemIFace
{
	struct InterfaceData Data;

	uint32 APICALL (*Obtain)(struct ExtMemIFace *Self);
	uint32 APICALL (*Release)(struct ExtMemIFace *Self);
	void   APICALL (*Expunge)(struct ExtMemIFace *Self);
	struct Interface * APICALL (*Clone)(struct ExtMemIFace *Self);

	APTR APICALL (*Map)(struct ExtMemIFace *Self, APTR baseAddress, uint32 length, uint64 offset, uint32 flags);
	void APICALL (*Unmap)(struct ExtMemIFace *Self, APTR baseAddress, uint32 length);
};
```

Three policies decide when physical pages are taken:

| `ASOEXTMEM_AllocationPolicy` | Pages are taken | Status |
|---|---|---|
| `EXTMEMPOLICY_IMMEDIATE` | when the object is created | works `[Live]` 54.57, debug kernel, one object mapped, written and unmapped; not tested in older kernels, whose constructor has a code path for it `[RE]` |
| `EXTMEMPOLICY_DELAYED` (default) | when a window is first mapped | works `[Live]` 53.89, 54.30, 54.57 |
| `EXTMEMPOLICY_ACCESS` | documented as a policy, by name on first access | **`Map()` crashes** `[RE]`, see below |

"Delayed" means delayed until `Map()`, not until the first access. With a 64 MiB object, creation cost 64 KiB for the table of pages (4 bytes per page). Mapping a 4 MiB window took 4 MiB at once, and the first write took nothing more `[Live]`.

### The Access Policy Is Broken

`Map()` walks the pages of the window. For a page that does not exist yet, it allocates one **only if the policy is DELAYED**; otherwise it continues with the NULL pointer and stores to offset 12 of it `[RE]` `kernel.debug` 53.89, link addresses 0x01072018–0x01072024 and 0x01071FD0. The same path is in 54.30 (0x010906B4 to 0x010904D4) and in 54.57 (0x010AF4D4 to 0x010AF2F4) `[RE]`. With 53.89, a test program that tried all three policies in turn died there: DSI exception (data storage interrupt), address 0x0000000C, inside the kernel, in supervisor mode `[Live]`. The output of the program was lost, so the policy in use at that moment is concluded from the code `[Inferred]`. With 54.57 each policy ran alone, and only `EXTMEMPOLICY_ACCESS` died, at the same address 0x0000000C `[Live]`. Use DELAYED. See [K4](../13_diagnostics/known_defects.md#k4-extended-memory-policies).

### No Page Left: Not Checked Either

If the page backend has no page, `Map()` under DELAYED and the function that allocates pages in advance store the answer 0 as the physical address of the page `[RE]` 53.89, 54.30 and 54.57. The window then shows physical address 0, where the exception vectors are, and the first write destroys them. With 54.57 this happened after a program had written about 1400 MB to `RAM:`, whose files are extended memory objects `[Live]`. `Map()` does not return NULL in this case, so a check of the result does not help. Compare the size with `AvailMem(MEMF_ANY)` first, and leave a reserve. Addresses and evidence: [K7](../13_diagnostics/known_defects.md#k7-extended-memory-when-no-page-is-left).

### Example: A 256 MiB Object Through a 1 MiB Window

The program writes one word into two distant places of the object, then maps the second place again to show that the data survived. It was run on the emulated X5000 `[Live]`. `IExec` comes from the startup code.

```c
#include <stdio.h>

#include <exec/exec.h>
#include <exec/exectags.h>
#include <exec/extmem.h>
#include <proto/exec.h>

#define MIB         ((uint64)1024 * 1024)
#define WINDOW_SIZE (1024 * 1024)

static BOOL poke(struct ExtMemIFace *ext, uint64 offset, uint32 value)
{
    uint32 *window = ext->Map(NULL, WINDOW_SIZE, offset, 0);

    if (window == NULL)
        return FALSE;
    window[0] = value;
    ext->Unmap(window, WINDOW_SIZE);    /* same address, same length */
    return TRUE;
}

int main(void)
{
    uint64 size = 256 * MIB;            /* the tag wants a pointer to it */
    struct ExtMemIFace *ext;
    uint32 before, created, *window;
    int rc = 20;

    before = IExec->AvailMem(MEMF_ANY);
    ext = IExec->AllocSysObjectTags(ASOT_EXTMEM,
        ASOEXTMEM_Size,             &size,
        ASOEXTMEM_AllocationPolicy, EXTMEMPOLICY_DELAYED,
        TAG_DONE);
    if (ext == NULL) {
        printf("no extended memory object\n");
        return rc;
    }
    created = IExec->AvailMem(MEMF_ANY);

    if (poke(ext, 0, 0x11111111) && poke(ext, 200 * MIB, 0x22222222)) {
        printf("creation took %lu KiB, two windows %lu KiB\n",
               (unsigned long)(before - created) / 1024,
               (unsigned long)(created - IExec->AvailMem(MEMF_ANY)) / 1024);

        window = ext->Map(NULL, WINDOW_SIZE, 200 * MIB, EXTMEMF_READONLY);
        if (window != NULL) {
            printf("read back 0x%08lx at %p\n",
                   (unsigned long)window[0], window);
            ext->Unmap(window, WINDOW_SIZE);
            rc = 0;
        }
    }

    IExec->FreeSysObject(ASOT_EXTMEM, ext);     /* frees all pages */
    return rc;
}
```

```text
creation took 256 KiB, two windows 2048 KiB
read back 0x22222222 at 0xe00000
```

`Unmap()` gives back addresses, not memory. The pages stay with the object until `FreeSysObject()`.

<img src="assets/extended_memory_window.svg" width="980" alt="Three steps. Map() at offset 0 gives 1 MiB of pages a window in the address space. After Unmap() the window is gone and the pages remain. Map() at offset 200 MiB adds another 1 MiB of pages.">

*The two windows of the example, policy DELAYED. Sizes from its output, emulated X5000 `[Live]`.*

### Rules for Windows

- Base address and offset must be multiples of the page size `[AutoDoc]`. Pass NULL as the base and let exec choose.
- An address that you pass is only a wish: if it is not free, exec moves the window. With `EXTMEMF_FAIL_UNAVAIL` the call returns NULL instead `[AutoDoc]`. Always test the result, and use only the address that `Map()` returns.
- **Do not hand a window to anything that does DMA (direct memory access).** The autodoc explicitly includes device I/O and dos.library calls like `Read()` `[AutoDoc]`. Read into a normal buffer and copy.
- The address may lie anywhere. Windows were mapped at 0x00010000 and at 0xF8020000 `[Live]`, outside both heaps and also above 2 GiB. Code that treats a pointer as a signed integer fails here.
- A second window onto pages that are mapped already returned NULL, both with and without `EXTMEMF_READONLY` `[Live]`. Do not use two windows as an alias of the same data.
- `TypeOfMem()` returns 0 for a window `[Live]`.
- `EXTMEMF_PRIVATE` is documented as not implemented `[AutoDoc]`.

---

## Paging

Memory that is not locked may be written to a backing store and its physical page reused. The kernel contains the complete machinery `[RE]` (strings and functions of `kernel.debug` 53.89):

- The kernel module `pager launch` 52.1 starts a process named `pager`. A page fault on a swapped page becomes a message to that task: "Page-in request on page ... on behalf of ...".
- The **disk pager** searches the drives for a pager partition ("Found pager device: %s/%d, sectors ..."). If there is none it logs "No pager device found". The word `NODISKPAGER` is a switch that disables it.
- The **RAM pager** ("rampager") maps additional RAM as a backing store.

A page fault is resolved by waiting for a message. Code that must not wait must therefore not touch pageable memory. That is why interrupt data has to be locked, and why `MEMF_SHARED` is locked by default `[AutoDoc]` `exec.doc/AllocVecTagList`.

Pages are protected from paging in these ways `[AutoDoc]`:

| Method | Use |
|---|---|
| `AVT_Lock, TRUE`, default for shared and executable memory | a block that is used by an interrupt, or by a critical task |
| `LockMem()` / `UnlockMem()`; calls nest, and the lock can fail. Some kernels before the Final Edition unlocked too few or too many pages, see [Three Kernels and One Memory Lock](../16_updates/os40_to_update6.md#three-kernels-and-one-memory-lock) | a limited time |
| `StartDMA()` / `EndDMA()` | a hardware transfer |
| `CT_LockStack` for `CreateTaskTags()` | the stack of a time-critical task |

**Not on every machine.** The kernels for the X5000 (53.89, 54.30, 54.57) and the X1000 (54.30, 54.57) contain this machinery, but the resident tags that start the pager process and the search for a partition are made invalid `[RE]`; in the X1000 kernel 53.89 of Update 1 they are still valid. See [Memory System Internals](memory_system_internals.md#descriptors). On this evidence a pager partition has no effect there `[Inferred]`; it was not tried. On the emulated Pegasos II and Sam460ex (54.30) the process runs, and the boot log says "No pager device found" `[Live]`.

**What was observed.** On the X5000 pager.resource is initialized at boot, but the serial log contains no disk pager message, and the test programs ran with 1.6 GiB free `[Live]`. No page was seen to be swapped there. On the emulated Classic system (53.70, 53.89) pages did move, to the RAM pager and to a swap partition, and came back intact `[Live]`: [Slow Memory as Swap Space](../01_hardware/classic_powerpc.md#slow-memory-as-swap-space).

---

## The Known Deadlock

The page layer is protected by several semaphores. Three matter here: a page lock, a backend lock, and one lock in each of the small allocators that supply page descriptors. The area, resource map and page hash locks also belong to the layer; the full list is in [Kernel Locks and Deadlocks](kernel_locks_and_deadlocks.md). The kernel takes the three in different orders in different functions (x5000-emu, `docs/os4-pager-deadlock.md` §1–3) `[RE]` exec 53.89 and 54.30:

| Function | First lock | Second lock |
|---|---|---|
| `PageUnmap` | backend | page |
| `PageGet`, when few descriptors are left: the refill calls `PageMap` | page | backend |
| allocator refill, called by `get` | allocator | page |
| `PageDrop`, calling `put` | page | allocator |

`PageMap` alone takes only the backend lock. The wrong order arises because `PageGet` still holds the page lock when it calls the refill `[RE]` exec 54.30, `PageGet` at 0x0104CB18–0x0104CB5C, `PageMap` at 0x0104D118. 54.57 has the same code.

The function that allocates pages for an extended memory object adds one more pair: it takes the backend lock and then the allocator lock, while a refill takes them the other way round. This pair hung 54.57 once `[Live]` `[RE]`, see [Hang 1](kernel_locks_and_deadlocks.md#hang-1-page-lock-against-backend-lock).

```mermaid
sequenceDiagram
    participant A as Shell: allocates a stack
    participant P as Page lock
    participant B as Backend lock
    participant C as Ending command: frees a stack
    A->>P: obtain (PageGet)
    C->>B: obtain (PageUnmap)
    A->>B: obtain (refill, PageMap): waits for the command
    C->>P: obtain: waits for the Shell
    Note over A,C: both wait forever
    Note over P,B: every task that allocates<br/>pages now queues up behind them
```

A Shell is the typical trigger. Every command runs on a stack made by `NewStackRun()`, and that stack is mapped at the start and unmapped at the end.

How often it happens, all under emulation:

| Kernel | Result | Source |
|---|---|---|
| 53.89 unmodified | 8 of 12 test runs hung | x5000-emu, `docs/os4-pager-deadlock.md` §7 |
| 53.89 with a patch that always takes the page lock first | 0 of 16 hung | same |
| 54.30 unmodified | about one of 8 to 10 cold boots hung | same, §10 |
| 54.57, debug kernel, without that patch | one hang seen, between backend lock and allocator lock; no rate measured | [Known Defects](../13_diagnostics/known_defects.md#k1-deadlock-in-the-pager) |

The race depends on timing. The wrong lock order is in the code that also runs on real hardware; the frequency there is not known. The live measurements in this article with 53.89 and 54.30 were made with patched kernels; 54.57 ran without that patch.

**What it means for a program.** You cannot fix it, but you can stop feeding it. A program that maps and unmaps pages in a tight loop widens the window:

- reuse large buffers instead of freeing and allocating them per operation;
- use item pools and memory pools for small blocks;
- keep worker tasks alive instead of creating one per job;
- keep an extended memory window open while you work in it.

To recognize it on a debug system: idle.task is running, Workbench and input.device both wait, and the semaphore owners form a circle.

---

## Pitfalls

### 1. "The Pointer Is the Address"

```c fragment
/* Wrong: a virtual address in a device register. */
regs->dma_address = (uint32)buffer;
```

The device reads whatever lies at that physical address. Use `StartDMA()`, `GetDMAList()` and `EndDMA()`; see [Memory](memory.md).

### 2. "Map Has No Size Limit"

```c fragment
/* Wrong: maps the whole object, and passes the size by value. */
ext = IExec->AllocSysObjectTags(ASOT_EXTMEM, ASOEXTMEM_Size, 512 << 20, TAG_DONE);
all = ext->Map(NULL, 512 << 20, 0, 0);
```

Two errors. `ASOEXTMEM_Size` expects a **pointer** to a 64-bit integer; here exec would read the size from address 0x20000000. And a window as large as the object uses the address space that the object was meant to save. The result of both calls is also unchecked.

### 3. "Read the File Straight into the Window"

`IDOS->Read()` into a window is forbidden by the autodoc, and it may work in tests, because it depends on how the file system transfers the data. Use a bounce buffer.

### 4. "Free Memory Is Not a Problem, It Will Swap"

Do not design for paging. It needs a prepared partition, it is switched off on the X5000, the default locks shared and executable memory, and the address space is limited to 1.75 GiB (768 MiB on Classic) with or without it.

---

## What Programmers From Other Systems Get Wrong

- **Linux**: `mmap()` of a file has no counterpart here. An extended memory object is anonymous memory with a movable window, closest to `memfd_create()` plus `mmap()`.
- **Linux**: page faults do not grow anything on demand. Heap pages are mapped at allocation, and stacks have a fixed size.
- **AmigaOS 3.x**: `CachePreDMA()` returned one physical address and a shortened length. The new calls return a list. MMU libraries for the 68k and tools that remap Kickstart have no equivalent.

---

## Unknown or Not Tested

- The speed of paging, and paging to disk on a native machine.
- The flat page table belongs to the e5500. Other machines have other tables: [MMU](../17_powerpc/mmu.md).
- Extended memory objects larger than the installed RAM. By the code of K7 the attempt to fill one ends the system.

---

## References

- SDK 54.25: `exec/extmem.h`, `exec/exectags.h`, `exec/memory.h`, `interfaces/exec.h`
- SDK 54.25 autodocs: `exec.doc` (`ASOT_EXTMEM`, `AllocVecTagList`, `LockMem`, `MMU/...`, `StartDMA`, `CreateTask`)
- x5000-emu, `docs/os4-internals.md` §2 (page table, memory layers), `docs/os4-pager-deadlock.md` (lock analysis, test runs)

## See Also

- [Memory](memory.md)
- [ExecSG Overview](execsg_overview.md)
- [Tasks and Scheduling](tasks_and_scheduling.md)
- [ELF Executables](../04_executables/elf_executables.md)
