[← Home](../README.md) · [Exec](README.md)

# Virtual Memory and Pager — Page Table, Extended Memory, Paging

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE (exec 53.x); differences in 54.x are marked

## Overview

*Virtual memory* means that the addresses in a program are not the addresses of the memory chips. The Memory Management Unit (MMU) of the processor translates each address, in units of 4 KiB called *pages*, with the help of a table that the kernel keeps: the *page table*. A *pager* is the part of the kernel that can move the content of a page out of RAM and bring it back later.

You use this layer all the time without calling it, because loading code, starting a command and allocating a buffer all change the page table. Three consequences reach ordinary programs. A pointer is not a physical address, so a device cannot use it. A block may have to be locked in RAM. And a program can use more memory than it has addresses for, through *extended memory objects*.

AmigaOS 3.x had none of this. The addresses in a program were those of the memory chips, so once the free memory was cut into small pieces, a large block could not be allocated any more. ExecSG maps scattered physical pages to a continuous range of addresses, so physical fragmentation no longer limits a normal allocation.

Two things are different from what users of other systems expect. All programs share one page table and one address space. And swapping to disk is mostly not in use: the kernel contains it, but on the X5000 it is switched off.

The layer also has a serious defect. Two tasks that map and unmap pages at the same moment can block each other for good, and then the mouse pointer stops although nothing has crashed; see [The Known Deadlock](#the-known-deadlock).

You should have read [Memory](memory.md), which explains `AllocVecTags()`. The allocators between that call and the page table are in [Memory System Internals](memory_system_internals.md), the translation in the processor is in [MMU](../17_powerpc/mmu.md).

---

## What a Program Can Use

| You need | Use | Section |
|---|---|---|
| Ordinary memory of any size | `AllocVecTags()`; nothing on this page | [Memory](memory.md) |
| Data that does not fit into the address space | an extended memory object | [Extended Memory](#extended-memory-more-data-than-addresses) |
| A page that must stay in RAM | `AVT_Lock` or `LockMem()` | [Keeping a Page in RAM](#keeping-a-page-in-ram) |
| Physical addresses for a device | `StartDMA()` and `GetDMAList()` | [Memory for Devices](memory.md#memory-for-devices) |
| The rights of a page, for diagnostics | `GetMemoryAttrs()` of the `mmu` interface | [The mmu Interface](#the-mmu-interface) |
| To map or protect pages | nothing in a normal program: the calls are for the system | [The mmu Interface](#the-mmu-interface) |

The shortest use of an extended memory object:

```c fragment
/* Excerpt: 64 MiB of memory, seen through a window of 1 MiB. */
uint64 size = 64ULL * 1024 * 1024;
struct ExtMemIFace *ext = IExec->AllocSysObjectTags(ASOT_EXTMEM,
    ASOEXTMEM_Size, &size,              /* a pointer to 64 bits */
    TAG_DONE);
uint32 *window = ext->Map(NULL, 1024 * 1024, 0, 0);
window[0] = 42;
ext->Unmap(window, 1024 * 1024);        /* the pages keep the data */
IExec->FreeSysObject(ASOT_EXTMEM, ext);
```

The [complete example](#example-a-256-mib-object-through-a-1-mib-window) checks every result, and so must you.

---

## Four Layers Between a Program and the Page Table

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

Each layer answers one question. The *VM areas* know which address ranges exist and what they are for. The *page layer* knows which physical page is behind a virtual page (in the kernel these are functions like `PageGet`, `PageMap`, `PageUnmap` and `PageDrop`). The *page backend* knows which physical pages are free (`PageBackendAlloc`, `PageBackendFree`). And a *pager* knows where the content of a page is when it is not in RAM (`PagerPageIn`, `PagerPageOut`).[^layers]

### What the Page Fault Handler Resolves

The box "Page fault handler" is where an access to an invalid entry arrives, on the X5000 as a data storage exception (DSI) at vector 0x300 or its instruction twin at 0x400. For someone who watches these exceptions from outside, the question is which of them are normal. What is known, in the order in which the handler decides:[^faults]

| Case | What happens | On an X5000 |
|---|---|---|
| A `lwz` or `lwzx` from effective address 4 | the handler looks at the instruction first and supplies ExecBase; the program continues | happens with old code; normal |
| The address lies in an area whose pages may be without memory, and the page is swapped out | message to the process `pager`, the task waits, the page comes back | **cannot happen**: the pager is not started, and the list of swapped pages is empty |
| The address lies in one of the interceptor areas (custom chips, CIAs) | the area has a fault handler of its own; what it does was not examined | not examined |
| The page below a stack made by `NewStackRunTags()` or DOS | a guard page: the entry exists and is invalid. The debug kernel logs "Task hit stack guard page"; the task crashes | a crash, not a resolved fault |
| A reserved page without memory outside these cases; 316 such pages existed on an idle 54.30 system | whether any of them gets memory at the first access was not examined. The one delayed mechanism we measured, an extended memory object, maps at `Map()` and not at the access | not known |
| Anything else | the trap handler of the task if it has one, else the crash report | the usual crash |

So on a machine without pager a DSI that **returns** to the program is, as far as we can say, either the read of address 4 or the work of a task's own trap handler. Heap pages get their memory when they are allocated, and windows of extended memory when they are mapped; neither waits for a fault. Treat this as the state of our knowledge and not as a rule of the kernel: the steps of the handler between "which area contains the address" and "call its fault handler" were not written down, and the area structure in [Memory System Internals](memory_system_internals.md#vm-area) has no field named for it, because its offset was not noted.

The last step, from the page table to the TLB (Translation Lookaside Buffer), is that of the X5000, where the kernel fills the TLB. The G4 of the Pegasos II searches its table in hardware, see [MMU](../17_powerpc/mmu.md#hash-table-machines).

### VM Areas of a Running System

The address space of an X5000 with 2 GiB of RAM, as the kernel's own list describes it:[^areas]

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

The three interceptors are a trap for old software. No memory exists at the addresses of the custom chips and of the CIAs (Complex Interface Adapters, the I/O chips of the old Amiga), but the areas have a fault handler of their own, so an access can be recognized. What the handler does with it was not examined.

The Pegasos II and the Sam460ex have the same primary and executable heap. The kernel heap is also the same on the Pegasos II; on the Sam460ex it is 0xF0000000–0xFFFFFFFF. **Classic is different:** primary heap 0x20000000–0x3FFFFFFF, only 512 MiB; executable heap 0x10000000–0x1FFFFFFF, 256 MiB; kernel heap 0xC0000000–0xC7FFFFFF, 128 MiB.

<img src="assets/heaps_native_and_classic.svg" width="960" alt="Two address spaces of 4 GiB to scale. X5000 and Pegasos II: primary heap of 1.5 GiB, executable heap of 256 MiB above it, kernel heap of 256 MiB at 0xE0000000. Classic: executable heap of 256 MiB, primary heap of 512 MiB above it, kernel heap of 128 MiB at 0xC0000000.">

*Both columns have the same scale, so the difference in the size of the heaps is real. The Kickstart region below 0x10000000 is drawn in [Kernel Cold Start](../02_boot/kernel_coldstart.md).*

The primary and the executable heap together are 1.75 GiB of address space, 768 MiB on Classic, shared by all programs. This, and not the amount of RAM, is the limit on a machine with more memory.

---

## Extended Memory: More Data Than Addresses

The primary heap has 1.5 GiB of addresses (512 MiB on Classic), shared by all programs. An *extended memory object* separates memory from addresses: it is a set of pages without an address, of a size given in 64 bits. The program maps a window onto it when it needs the data. The files of `RAM:` are such objects.

You create one with `AllocSysObjectTags(ASOT_EXTMEM, ...)`. The pointer it returns is an interface:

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

Three policies are documented for the moment when physical pages are taken. Do not use the third:[^policies]

| `ASOEXTMEM_AllocationPolicy` | Pages are taken | Status |
|---|---|---|
| `EXTMEMPOLICY_IMMEDIATE` | when the object is created | works in 54.57; not tested in older kernels, whose constructor has a code path for it |
| `EXTMEMPOLICY_DELAYED` (default) | when a window is first mapped | works in 53.89, 54.30 and 54.57 |
| `EXTMEMPOLICY_ACCESS` | documented as a policy, by name on first access | **`Map()` crashes**, see [the defect](#defect-extmempolicy_access-crashes) |

"Delayed" means delayed until `Map()`, not until the first access. With a 64 MiB object, creation cost 64 KiB for the table of pages (4 bytes per page). Mapping a 4 MiB window took 4 MiB at once, and the first write took nothing more.

### Example: A 256 MiB Object Through a 1 MiB Window

The program writes one word into two distant places of the object, then maps the second place again to show that the data survived. `IExec` comes from the startup code.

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

On the emulated X5000 it printed:

```text
creation took 256 KiB, two windows 2048 KiB
read back 0x22222222 at 0xe00000
```

`Unmap()` gives back addresses, not memory. The pages stay with the object until `FreeSysObject()`.

<img src="assets/extended_memory_window.svg" width="980" alt="Three steps. Map() at offset 0 gives 1 MiB of pages a window in the address space. After Unmap() the window is gone and the pages remain. Map() at offset 200 MiB adds another 1 MiB of pages.">

*Watch the line "memory taken": after step 2 the window is gone, and its pages still count.*[^window]

### Rules for Windows

- **Do not hand a window to anything that does DMA (direct memory access).** The autodoc explicitly includes device I/O and dos.library calls like `Read()`. Read into a normal buffer and copy.
- Base address and offset must be multiples of the page size. Pass NULL as the base and let exec choose. An address that you pass is only a wish: if it is not free, exec moves the window, or returns NULL if you gave `EXTMEMF_FAIL_UNAVAIL`. Always test the result, and use only the address that `Map()` returns.
- The address may lie anywhere. We saw windows at 0x00010000 and at 0xF8020000, outside both heaps and also above 2 GiB. Code that treats a pointer as a signed integer fails here.
- A second window onto pages that are mapped already returned NULL, both with and without `EXTMEMF_READONLY`. Do not use two windows as an alias of the same data.
- `TypeOfMem()` returns 0 for a window, and `EXTMEMF_PRIVATE` is documented as not implemented.[^rules]

### Defect: EXTMEMPOLICY_ACCESS Crashes

`Map()` walks the pages of the window. For a page that does not exist yet, it allocates one **only if the policy is DELAYED**. Otherwise it continues with the NULL pointer and stores to offset 12 of it: a DSI exception (data storage interrupt), address 0x0000000C, inside the kernel, in supervisor mode. The faulty path is in 53.89, 54.30 and 54.57.[^access] Use DELAYED. See [K4](../13_diagnostics/known_defects.md#k4-extended-memory-policies).

### Defect: No Check When No Page Is Left

If the page backend has no page, `Map()` under DELAYED and the function that allocates pages in advance store the answer 0 as the physical address of the page. The window then shows physical address 0, where the exception vectors are, and the first write destroys them. With 54.57 this happened after a program had written about 1400 MB to `RAM:`.[^nopage]

`Map()` does not return NULL in this case, so a check of the result does not help. Compare the size with `AvailMem(MEMF_ANY)` first, and leave a reserve. By the same code, the attempt to fill an object larger than the installed RAM ends the system. Addresses and evidence: [K7](../13_diagnostics/known_defects.md#k7-extended-memory-when-no-page-is-left).

---

## Paging

Memory that is not locked may be written to a backing store and its physical page reused. The kernel contains the complete machinery. The kernel module `pager launch` 52.1 starts a process named `pager`, and a page fault on a swapped page becomes a message to that process: "Page-in request on page ... on behalf of ...".[^paging]

There are two backing stores. The **disk pager** searches the drives for a pager partition ("Found pager device: %s/%d, sectors ...") and logs "No pager device found" if there is none; the word `NODISKPAGER` disables it. The **RAM pager** ("rampager") uses additional RAM as the store.

Whether any of this runs depends on the machine:

- **X5000 and X1000: no.** The kernels contain the machinery, but the resident tags that start the pager process and the search for a partition are made invalid, on the X1000 from 54.30 on; in its kernel 53.89 of Update 1 they are still valid. See [Memory System Internals](memory_system_internals.md#why-the-x5000-never-pages). A pager partition should therefore have no effect there; we have not tried one.
- **Pegasos II and Sam460ex: ready.** The process runs with 54.30, and the boot log says "No pager device found".
- **Classic: yes.** With 53.70 and 53.89, pages moved to the RAM pager and to a swap partition and came back intact: [Slow Memory as Swap Space](../02_boot/classic_start_and_memory.md#slow-memory-as-swap-space).

How fast paging is, and whether paging to disk works on a machine designed for PowerPC, we do not know.

On a machine whose pager runs, an access to a page that was written out goes this way:

```mermaid
sequenceDiagram
    participant T as Task
    participant F as Page fault handler
    participant P as Process pager
    participant S as Backing store:<br/>RAM pager or partition
    T->>F: access to a page whose entry is invalid
    Note over F: the page is swapped out
    F->>P: message: page-in request on page ... on behalf of ...
    activate P
    Note over T: waits, other tasks run
    P->>S: fetch the content of the page
    S-->>P: content
    P-->>F: reply
    deactivate P
    F-->>T: the page is in RAM again, the task continues
```

*Between the fault and the reply the task sleeps like any task that waits for a message.*

A page fault is resolved by waiting for a message. Code that must not wait must therefore not touch pageable memory. That is why interrupt data has to be locked, and why `MEMF_SHARED` is locked by default.

### Keeping a Page in RAM

There are four means:[^locking]

| Method | Use |
|---|---|
| `AVT_Lock, TRUE`, default for shared and executable memory | a block that is used by an interrupt, or by a critical task |
| `LockMem()` / `UnlockMem()`; calls nest, and the lock can fail. Some kernels before the Final Edition unlocked too few or too many pages, see [Three Kernels and One Memory Lock](../16_updates/os40_to_update6.md#unlockmem-wrong-page-counts-up-to-update-3) | a limited time |
| `StartDMA()` / `EndDMA()` | a hardware transfer |
| `CT_LockStack` for `CreateTaskTags()` | the stack of a time-critical task |

---

## The Page Table

The e5500 core has no hardware that searches a page table. When the TLB has no entry for an address, the processor raises an exception and the kernel supplies one. ExecSG on this machine uses the simplest table that is possible: one flat array for the whole 4 GiB address space, 2^20 entries of 8 bytes, 8 MiB in total, at physical and effective address 0x01000000; the kernel maps the range 1:1 with a fixed entry of TLB1, so both views of a debugger show it ([MMU](../17_powerpc/mmu.md#tlb1-what-is-mapped-for-good)). Other machines have other tables: [MMU](../17_powerpc/mmu.md).

The entry for an address is at `0x01000000 + (address >> 12) * 8`. What its bits mean follows from the TLB miss handler, which copies them into the MMU assist registers (MAS):[^pte]

<img src="assets/page_table_entry_bits.svg" width="980" alt="Bit fields of the two words of a page table entry. Word 0: physical page in bits 31 to 12, six rights in bits 5 to 0. Word 1: physical address bits 35 to 32 in bits 31 to 28, cache attributes W, I, M, G in bits 4 to 1, invalid in bit 0. Below each word, the bits of entries that were found.">

*Below each word are the bits of entries that were found on a running system. Bits are numbered by value, `1<<n`, not in PowerPC numbering.*

Word 0 goes to MAS3 as a whole: the physical page, address bits 31 to 12 (mask 0xFFFFF000), and the rights (mask 0x3F). Word 1 holds the physical address bits 35 to 32 (mask 0xF0000000, to MAS7), the cache attributes (mask 0x1E, to MAS2) and the invalid bit. Of the remaining bits of word 0, the mask 0x3C0 would land in four user attribute bits of the TLB entry, which the processor stores and does not interpret.

The rights are 0x01 supervisor read, 0x02 user read, 0x04 supervisor write, 0x08 user write, 0x10 supervisor execute and 0x20 user execute. In word 1, 0x10 is write-through, 0x08 cache-inhibited, 0x04 coherent, 0x02 guarded and 0x01 invalid.

The handler tests the lowest bit of word 1 first. If it is set, control passes to the data storage exception at vector 0x300 and nothing is loaded into the TLB. A page can therefore keep its old physical address and rights in word 0 and still be inaccessible. A [walk by hand](../13_diagnostics/live_inspection.md#translating-by-hand) for one address is drawn in the article on live inspection.

These are the combinations you will meet:[^entries]

| Memory | Rights | Word 1, low bits | Meaning |
|---|---|---|---|
| Heap data | 0x0F | 0x0 | read/write, cached |
| Program code | 0x33 | 0x0 | read/execute |
| Constants | 0x03 | 0x0 | read-only |
| Buffer of diskcache.library | 0x05 | 0x0 | supervisor only |
| Page table | 0x07 | 0x4 | user read-only, coherent; not used, see below |
| PCI memory window | 0x0F | 0xC | cache-inhibited, coherent |
| Processor configuration space | 0x0F | 0xA | cache-inhibited, guarded |
| Page 0, guard pages | any | 0x1 | invalid |

The entry of the page table for itself has no effect, because a fixed TLB1 entry covers the range. That one is for the supervisor only up to 54.30, so a read by a program raises an exception; in 54.57 it allows reading ([MMU](../17_powerpc/mmu.md#tlb1-what-is-mapped-for-good)).

The supervisor-only entries are one block of 202 MiB (51,744 pages) in the primary heap: the disk cache. Its first page holds a root block of the SmartFilesystem (SFS), and its address is stored next to the base of diskcache.library. Programs cannot read cached disk blocks directly.

There is one table, and a task switch does not change it. That is the technical form of "one address space".

Virtual and physical addresses have no fixed relation in the heap, but you could easily believe otherwise. Of 59,006 heap pages mapped in one system, the disk cache not counted, 54,134 were followed by their physical neighbor. Long contiguous runs are common right after boot. That is probably why a driver that ignores fragmentation seems to work until the machine has been used for a day.

### The `mmu` Interface

exec.library exports `MMUIFace` with `GetMemoryAttrs()`, `SetMemoryAttrs()`, `MapMemory()`, `UnmapMemory()`, `RemapMemory()` and `GetPhysicalAddress()`. All are documented to need supervisor mode and carry the same warning: they are "extremely dangerous", because the architecture "is not publically documented". The attributes use the `MEMATTRF_` constants, not the bits of the table.

`GetMemoryAttrs()` is usable for diagnostics, but it does not always tell the truth:[^mmu]

- For unmapped addresses exec 53.89 returns 0, which is also the value of `MEMATTRF_SUPER_RW`. exec 54.30 and 54.57 return the documented `MEMATTRF_NOT_MAPPED`, 0x400. Test for both.
- For the guard pages below a process stack it reported `MEMATTRF_READ_WRITE` and a physical address, although such pages are inaccessible. It seems to ignore the invalid bit.
- For 0x80000000 it returned undocumented high bits. Mask the result.
- It disables interrupts and locks and unlocks the page in every call. Do not scan the address space with it.

---

## The Known Deadlock

Start a Shell command on a stock AmigaOS 4.1 FE system and, with bad luck, the mouse pointer stops. The processor is idle, the USB driver is healthy, and nothing has crashed. Two tasks were mapping and unmapping memory pages at the same moment, and each holds a lock the other one needs.

The page layer is protected by several semaphores. Three matter here: a page lock, a backend lock, and one lock in each of the small allocators that supply page descriptors. Different functions of the kernel take them in different orders:[^locks]

| Function | First lock | Second lock |
|---|---|---|
| `PageUnmap` | backend | page |
| `PageGet`, when few descriptors are left: the refill calls `PageMap` | page | backend |
| allocator refill, called by `get` | allocator | page |
| `PageDrop`, calling `put` | page | allocator |

`PageMap` alone takes only the backend lock. The wrong order arises because `PageGet` still holds the page lock when it calls the refill. A Shell is the typical trigger: every command runs on a stack made by `NewStackRun()`, and that stack is mapped at the start and unmapped at the end.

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

The function that allocates pages for an extended memory object adds one more pair: it takes the backend lock and then the allocator lock, while a refill takes them the other way round. This pair hung 54.57 once, see [Hang 1](kernel_locks_and_deadlocks.md#hang-1-page-lock-against-backend-lock). The area, resource map and page hash locks also belong to the layer; [Kernel Locks and Deadlocks](kernel_locks_and_deadlocks.md) has the full list.

How often does it happen? Only the emulator has been counted. The wrong lock order is in the code that also runs on real hardware, but the race depends on timing, and the frequency there is not known.[^rate]

| Kernel | Result |
|---|---|
| 53.89 unmodified | 8 of 12 test runs hung |
| 53.89 with a patch that always takes the page lock first | 0 of 16 hung |
| 54.30 unmodified | about one of 8 to 10 cold boots hung |
| 54.57, debug kernel, without that patch | one hang seen, between backend lock and allocator lock; no rate measured ([K1](../13_diagnostics/known_defects.md#k1-deadlock-in-the-pager)) |

You cannot fix it, but you can stop feeding it. A program that maps and unmaps pages in a tight loop widens the window. Reuse large buffers instead of freeing and allocating them per operation, and take small blocks from item pools and memory pools. Keep worker tasks alive instead of creating one per job, and keep an extended memory window open while you work in it.

To recognize the deadlock on a debug system: idle.task is running, Workbench and input.device both wait, and the semaphore owners form a circle.

---

## Best Practices

1. Use `AllocVecTags()` until the data really does not fit.
2. Create extended memory objects with `EXTMEMPOLICY_DELAYED`, the default.
3. Compare the size of the object with `AvailMem(MEMF_ANY)` first, and leave a reserve.
4. Keep windows small, and keep a window open while you work in it.
5. Unmap with the same address and the same length.
6. Copy through a normal buffer for all file and device I/O.
7. Lock what an interrupt touches, and nothing else.
8. Reuse large buffers and worker tasks instead of creating them per operation.

---

## Pitfalls

### 1. "The Pointer Is the Address": Virtual Addresses in Hardware

```c fragment
/* Wrong: a virtual address in a device register. */
regs->dma_address = (uint32)buffer;
```

The device reads whatever lies at that physical address. Use `StartDMA()`, `GetDMAList()` and `EndDMA()`:

```c fragment
/* Right, excerpt: `list` has room for `count` entries, see the link below. */
count = IExec->StartDMA(buffer, size, DMA_ReadFromRAM);
if (count != 0) {
    IExec->GetDMAList(buffer, size, DMA_ReadFromRAM, list);
    regs->dma_address = (uint32)list[0].PhysicalAddress;
    /* ... one entry after the other, then EndDMA() ... */
}
```

The whole sequence is in [Memory for Devices](memory.md#memory-for-devices). PCI devices also want little-endian values.

### 2. "Map Has No Size Limit": The Whole Object in One Window

```c fragment
/* Wrong: maps the whole object, and passes the size by value. */
ext = IExec->AllocSysObjectTags(ASOT_EXTMEM, ASOEXTMEM_Size, 512 << 20, TAG_DONE);
all = ext->Map(NULL, 512 << 20, 0, 0);
```

Two errors. `ASOEXTMEM_Size` expects a **pointer** to a 64-bit integer; here exec would read the size from address 0x20000000. And a window as large as the object uses the address space that the object was meant to save. The result of both calls is also unchecked.

```c fragment
/* Right: a pointer to the size, and a window that moves. */
uint64 size = 512ULL << 20;
ext = IExec->AllocSysObjectTags(ASOT_EXTMEM, ASOEXTMEM_Size, &size, TAG_DONE);
if (ext != NULL)
    part = ext->Map(NULL, 1 << 20, offset, 0);
```

### 3. "Read the File Straight into the Window"

```c fragment
/* Wrong. */
IDOS->Read(file, window, WINDOW_SIZE);
/* Right: `bounce` comes from AllocVecTags(). */
got = IDOS->Read(file, bounce, WINDOW_SIZE);
if (got > 0)
    IExec->CopyMem(bounce, window, got);
```

`IDOS->Read()` into a window is forbidden by the autodoc, and it may work in tests, because it depends on how the file system transfers the data. Use a bounce buffer.

### 4. "Free Memory Is Not a Problem, It Will Swap": Designing for Paging

Do not design for paging. It needs a prepared partition, it is switched off on the X5000, the default locks shared and executable memory, and the address space is limited to 1.75 GiB (768 MiB on Classic) with or without it.

---

## Compared with Other Systems

| | AmigaOS 4 | AmigaOS 3.x | Linux, Windows, macOS |
|---|---|---|---|
| Address spaces | one, for all programs | one, physical | one per process |
| Page tables | one | none | one per process |
| Memory is mapped | at allocation | always there | at the first access |
| Swapping to disk | off on the X5000, possible on others | not part of the system | normal |
| More data than addresses | extended memory object | not possible | several mappings of one memory object |
| Stack | fixed size, guard pages for processes | fixed size, no guard | grows on demand up to a limit |

An extended memory object has close relatives elsewhere, and they explain the idea well:

| Extended memory | Equivalent | Where the comparison ends |
|---|---|---|
| object | `memfd_create()` on Linux, `CreateFileMapping()` on Windows | cannot be backed by a file of yours |
| `Map()`, `Unmap()` | `mmap()`, `MapViewOfFile()` | one page has one window at a time |
| window moved over the object | bank switching, EMS on the PC | the pages are ordinary RAM, only the mapping changes |

From **Linux**: `mmap()` of a file has no counterpart here.[^others] An extended memory object is anonymous memory with a movable window, closest to `memfd_create()` plus `mmap()`. Page faults do not grow anything on demand either. Heap pages are mapped at allocation, and stacks have a fixed size.

From **AmigaOS 3.x**: `CachePreDMA()` returned one physical address and a shortened length, while the new calls return a list. MMU libraries for the 68k and tools that remap Kickstart have no equivalent.

---

## FAQ

**Can I use more than 2 GiB of RAM?** Not with `AllocVecTags()`, whose heaps have 1.75 GiB of addresses for all programs together. Extended memory objects are the way to use pages without giving each an address.

**Does AmigaOS 4 swap?** On the X5000 no. On Classic machines yes, to slow memory boards or to a swap partition (seen in an emulator). The others need a pager partition too, which we have not tested; see [Paging](#paging).

**Is a pointer above 0x80000000 valid?** Yes. Windows and PCI memory lie there; treat pointers as unsigned.

**Can I protect a page of my own?** The `mmu` interface can do it, but it is meant for the system. For finding errors it is useful, see [Debugging Programs](../12_toolchain/debugging_programs.md).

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

[^layers]: Function names from the debug strings in `kernel.debug` 53.89; their entry points are `Private...` vectors of the `main` interface (x5000-emu, `docs/os4-internals.md` §2.3). The TLB miss path was read in the disassembly, the G4 is described in the linked article from its manual.
[^areas]: Read from the memory of the emulated X5000 with exec 53.89. The other machines were emulated too: Pegasos II and Sam460ex with 54.30, Classic with 53.70 (boot log). The fault handlers of the interceptors were found in the disassembly and in memory.
[^pte]: TLB miss handler in `kernel.debug` 53.89, link address 0x010013F8; place and size of the table: x5000-emu, `docs/os4-internals.md` §2.2. Fields of MAS2, MAS3 and MAS7, and that the core has no table search of its own: e5500 Core Reference Manual Rev. 4, tables 2-33, 2-34 and 2-38 and section 6.1.1. "Not examined" in the picture means that the use of these bits by the kernel was not looked into. Kernel addresses in these footnotes are link addresses; in a running X5000 the kernel's code lies 0x007FFF80 higher, see [Relocation](../02_boot/kicklayout_and_loader.md#relocation).
[^entries]: Entries, disk cache and page counts read on the emulated X5000 with exec 53.89; the TLB1 entry of 54.57 in the disassembly. The structures of this layer are private: use them for debugging, never in a program.
[^mmu]: Warning and supervisor mode: `exec.doc/MMU`, with its spelling; functions: `interfaces/exec.h`. The results were measured on exec 53.89, 54.30 and 54.57; that the invalid bit is ignored is our conclusion from comparing the output with the table. The cost of a call: disassembly of 53.89.
[^policies]: `exec.doc/ASOT_EXTMEM`, `exec/extmem.h`. Tests on the emulated X5000; `EXTMEMPOLICY_IMMEDIATE` with one object that was mapped, written and unmapped under the debug kernel 54.57. The older constructors were read in the disassembly.
[^access]: Disassembly: `kernel.debug` 53.89 at 0x01072018–0x01072024 and 0x01071FD0, 54.30 at 0x010906B4 to 0x010904D4, 54.57 at 0x010AF4D4 to 0x010AF2F4. With 54.57 each policy was tried alone, and only this one crashed. With 53.89 a program that tried all three in turn crashed at the same address; its output was lost, so the policy is concluded from the code. 54.30 was not tried.
[^nopage]: Read in the disassembly of 53.89, 54.30 and 54.57; the crash was seen with 54.57 on the emulated X5000.
[^window]: Sizes from the output above, policy DELAYED.
[^rules]: The rules come from `exec.doc/ASOT_EXTMEM`; the addresses, the refused second window and `TypeOfMem()` were observed on the emulated X5000.
[^paging]: Strings and functions of `kernel.debug` 53.89. Resident tags read in the X5000 kernels 53.89, 54.30 and 54.57 and the X1000 kernels 53.89, 54.30 and 54.57. The behavior of the machines was observed in emulators. On the X5000, pager.resource is initialized at boot, but the log contained no disk pager message, and no page was seen to be swapped with 1.6 GiB free.
[^locking]: `exec.doc/AllocVecTagList`, `LockMem`, `StartDMA` and `CreateTask`.
[^locks]: x5000-emu, `docs/os4-pager-deadlock.md` §1–3, from the disassembly of exec 53.89 and 54.30; in 54.30 `PageGet` is at 0x0104CB18–0x0104CB5C and `PageMap` at 0x0104D118. 54.57 has the same code.
[^rate]: x5000-emu, `docs/os4-pager-deadlock.md` §7 for 53.89 and §10 for 54.30. Other measurements in this article with 53.89 and 54.30 were made with the patched kernels, those with 54.57 without that patch.
[^others]: AmigaOS 3.x: ROM Kernel Reference Manual on [missing memory protection](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node000C.html) and [task stacks](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node02BE.html); [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2), `exec.doc/CachePreDMA`. Linux: [memory concepts](https://docs.kernel.org/admin-guide/mm/concepts.html), [fork(2)](https://man7.org/linux/man-pages/man2/fork.2.html), [mmap(2)](https://man7.org/linux/man-pages/man2/mmap.2.html), [memfd_create(2)](https://man7.org/linux/man-pages/man2/memfd_create.2.html), [swapon(2)](https://man7.org/linux/man-pages/man2/swapon.2.html), [getrlimit(2)](https://man7.org/linux/man-pages/man2/getrlimit.2.html). Windows: [address space](https://learn.microsoft.com/en-us/windows/win32/memory/virtual-address-space), [working set](https://learn.microsoft.com/en-us/windows/win32/memory/working-set), [CreateFileMapping](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-createfilemappinga), [MapViewOfFile](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-mapviewoffile), [stack size](https://learn.microsoft.com/en-us/windows/win32/procthread/thread-stack-size). macOS: [virtual memory](https://developer.apple.com/library/archive/documentation/Performance/Conceptual/ManagingMemory/Articles/AboutMemory.html), [allocation](https://developer.apple.com/library/archive/documentation/Performance/Conceptual/ManagingMemory/Articles/MemoryAlloc.html), [Mach](https://developer.apple.com/library/archive/documentation/Darwin/Conceptual/KernelProgramming/Mach/Mach.html), [stack size](https://developer.apple.com/library/archive/qa/qa1419/_index.html). EMS: [LIM specification 4.0](https://www.phatcode.net/res/218/files/limems40.txt).
[^faults]: Address 4: disassembly of exec 54.57, see [Exceptions and Privilege](../17_powerpc/exceptions_and_privilege.md#instructions-that-the-kernel-emulates). Pager and swapped list: [Paging](#paging) and [Memory System Internals](memory_system_internals.md#descriptors). Guard pages: string of the fault handler in `kernel.debug` 53.89 and the page table entries below process stacks. Interceptors: their fault handlers were found in the disassembly and in memory of 53.89, their effect was not followed. The 316 pages: page lists of the emulated X5000 with 54.30. The conclusion in the last paragraph is ours.
