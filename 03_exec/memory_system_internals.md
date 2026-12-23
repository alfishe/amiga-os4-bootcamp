[← Home](../README.md) · [Exec](README.md)

# Memory System Internals — Slab Caches, Resource Maps, Page Layer

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE; described from exec 54.30 (Update 2 with hotfix), differences to 53.89 are marked

## Overview

Ask for 64 bytes and you get a slot of 64 bytes. Ask for the same 64 bytes with `AVT_Alignment, 32` and exec takes a whole page of 4096 bytes. 512 such blocks cost 2 MiB instead of 32 KiB, and no message says so `[Live]` exec 53.89 and 54.30.

The reason is a fork inside the kernel. A normal small request goes to a *slab cache*, which hands out slots of one size. A request that is larger than 8192 bytes, executable, contiguous, or aligned to more than 16 bytes cannot be served from a slot and goes to the *page layer*. `AVT_Lock` and `AVT_ClearWithValue` do not matter here: such blocks still come from slots `[Live]` both kernels. Which way a request takes decides about its cost, about the time it needs, and about what happens to the content after `FreeVec()`.

AmigaOS 3.x kept free memory as a linked list of chunks per memory region. Every allocation walked that list, and the longer the machine ran, the more pieces it had. ExecSG replaced the list with three allocators on top of each other: one for addresses, one for physical pages, one for small objects. The price is a set of internal locks, which [Kernel Locks and Deadlocks](kernel_locks_and_deadlocks.md) describes.

This article follows an allocation down to the page table and back. How to *use* memory is in [Memory](memory.md); page table, extended memory and paging are in [Virtual Memory and Pager](virtual_memory_pager.md). The structures below are private and change between kernels: use them to read a dump, never in a program.

---

## The Path of an Allocation

```mermaid
flowchart TB
    REQ["AllocVecTagList()<br/>size rounded to 16"] --> AREA["walk the VM areas<br/>by priority"]
    AREA -->|"up to 8192 bytes,<br/>no special tag"| BUCK["first bucket that fits"]
    AREA -->|"larger, aligned, contiguous<br/>or executable"| PAGES["whole pages"]
    BUCK --> SLAB["slab cache of this size"]
    SLAB -->|"no free slot: grow"| PAGES
    PAGES --> RMAP["resource map:<br/>find virtual addresses"]
    PAGES --> BACK["page backend:<br/>find physical pages"]
    RMAP --> HASH["page descriptors,<br/>page hash"]
    BACK --> PT["write page table entries,<br/>clear the page"]
    HASH --> PT
```

What `AllocVecTagList()` does in 54.30, stock kernel link address 0x01035BAC `[RE]`:

1. It rounds the size up to a multiple of 16.
2. It obtains the *VM area semaphore*. With `AVT_Wait, FALSE` it only tries, and returns NULL if the semaphore is busy. It then obtains a mutex in addition. In the code examined, this mutex is only taken under the semaphore, so it protects nothing more.
3. It checks the type: `MEMF_SHARED`, `MEMF_PRIVATE` or `MEMF_EXECUTABLE`. Without `AVT_Type` the start value is 0x1000, `MEMF_SHARED`, in 54.30 as in 53.89. The autodoc says `MEMF_PRIVATE` `[AutoDoc]` `exec.doc/AllocVecTagList`.
4. It walks the list of areas, highest priority first. It skips areas with flag 0x01 or 0x08 at +68. Of the allowed types it tests only one bit, `MEMF_EXECUTABLE`: executable requests go only to areas that have it, all others only to areas that do not. Private and shared memory therefore come from the same heap and the same slots.
5. If nobody can serve the request and `AVT_NoExpunge` is not set, it calls the low-memory handlers and repeats.
6. It releases first the semaphore, then the mutex, and only then clears the block. A large clear does not hold up other tasks.

The two paths in step 4 differ by orders of magnitude. Best of 50 runs in ticks of a 25 MHz time base, private memory. **These are emulated timings**; only the ratios are of interest `[Live]` exec 54.30:

| Size | `AllocVecTags()` | `FreeVec()` | Path |
|---|---|---|---|
| 64, 1024, 8192 bytes | 25 | 25 | slab slot |
| 8193 bytes | 275 | 250 | 3 pages |
| 64 KiB | 650 | 950 | 16 pages |
| 1 MiB | 9475 | 16,800 | 256 pages |

The clock of the emulator advances in steps of 25 ticks here, so the first line only says "short". Page allocations grow with the number of pages, because every page is mapped, cleared and later unmapped one by one `[RE]`.

---

## Layer 1: VM Areas

A *VM area* describes one range of virtual addresses and says how to allocate in it. ExecBase points to a small structure with two lists of areas and the VM area semaphore. The areas of a running system `[Live]` exec 54.30, emulated X5000 with 2 GiB:

| Priority | Name | Range | Allocates |
|---|---|---|---|
| 70 | primary heap | 0x10000000–0x6FFFFFFF | yes, all data types |
| −120 | executable heap | 0x70000000–0x7FFFFFFF | yes, `MEMF_EXECUTABLE` |
| −127 | Kernel Heap | 0xE0000000–0xEFFFFFFF | yes, but not for `AllocVecTags()`: flag 0x08 excludes it |
| −128 | kernel text and data, interceptors, configuration space, PCI memory | see [Virtual Memory and Pager](virtual_memory_pager.md#vm-areas-of-a-running-system) | no |

The area structure takes 15,360 bytes, because it contains its resource map and its bucket table. The fields that help when reading a dump, offsets in decimal `[RE]` `[Live]`:

```text
 +9    priority             +10   name
 +20   area semaphore       +66   allowed memory types    +68   flags
 +72   lowest address       +76   highest address (inclusive)
 +96   allocate function    +100  free function
 +104  allocate aligned     +108  free aligned
 +124  lock function        +128  unlock function
 +132  StartDMA function    +136  EndDMA     +140  GetDMAList
 +164  page hash            +232  resource map
 +10992 bucket table of the small-block allocator
```

The function pointers make the area an object with methods. `StartDMA()` walks the areas, finds the one that contains the address and calls its function; the two PCI windows have other functions than the heaps `[RE]` `[Live]`. The word at +66 is what `TypeOfMem()` returns. It explains the odd result 0x180F for every address in the primary heap, private or shared, and 0x1810 in the executable heap `[RE]` `[Live]`.

---

## Layer 2: Slab Caches

### Buckets

The primary heap has 31 buckets. This is the complete list, from the boot log of the debug kernel `[Live]` exec 54.30 (`[mem_init] Bucket 0 size = 16` and so on):

```text
   16   32   48   64   80   96  128  160  192  240  256  320  384  464  512
  624  752  912 1024 1232 1488 1792 2048 2464 2960 3552 4096 4928 5920 7104 8192
```

A request takes the first bucket that is large enough. From 64 bytes on, the next bucket is at most a third larger, so a slot wastes little. The cache behind a bucket is created at the first use, with the name `primary heap emu cache 64` for example. If a bucket cannot deliver, exec tries the next larger one before it gives up `[RE]`.

### Slabs

The caches follow the slab design that Bonwick published for SunOS `[Inferred]` from structure and terms (slab, color, constructor, reap). A *slab* is a run of pages, cut into slots of one size. Two layouts exist `[RE]` `[Live]`:

| Slot size | Description of the slab | Free slots are linked |
|---|---|---|
| up to 512 bytes | in the last 48 bytes of the page | **inside the free slot itself**: its first 16 bytes |
| 624 bytes and more (buckets) | outside, in `kern_SlabCache` | outside, in `kern_BufCtrlCache`; a hash table finds them |

The kernel can also ask for the first layout with larger objects, as it does for `kern_CacheCache` (576 bytes) and `kern_TaskContextCache` (992 bytes).

All pages of a slab are mapped as locked, with or without `AVT_Lock` `[RE]`. Only blocks that have pages of their own could ever be paged out.

The first slot of a page may start behind a gap. This *coloring* spreads the slabs over different cache lines.

<img src="assets/slab_layouts.svg" width="960" alt="Left, a page with slots of up to 512 bytes: a coloring gap, used slots, a freed slot that begins with the four pointers next, previous, slab and itself, and the slab header at 0xFD0. Right, slots of 624 bytes and more: no marks in the pages, the description lies in kern_SlabCache and kern_BufCtrlCache, and the freed slot still holds its old content">

*Emulated X5000, exec 54.30 `[RE]` `[Live]`. The contents of the freed slots are the lines for 64 and 624 bytes of the dump below.*

The slab header at 0xFD0 holds the cache, the free list, the number of used slots and a time `[RE]`. The difference can be seen from outside. A block was filled with 0x55, freed, and read again under `Forbid()` `[Live]` exec 54.30; 53.89 gave the same picture:

```text
   64 6af91680: 6af91fe0 6af91fdc 6af91fd0 6af91680 55555555 55555555  next 6af91680
  512 6cec84d0: 6cec8fe0 6cec8fdc 6cec8fd0 6cec84d0 55555555 55555555  next 6cec84d0
  624 6ade84e0: 55555555 55555555 55555555 55555555 55555555 55555555  next 6ade84e0
 1024 6b150c00: 55555555 55555555 55555555 55555555 55555555 55555555  next 6b150c00
```

Three facts for debugging follow from these lines:

- **The slot that was freed last is handed out first**, as long as its slab still has another used slot. A slab that becomes empty moves to the end of the queue `[RE]`. A stale pointer very soon points to somebody else's data.
- **A freed block of up to 512 bytes starts with four pointers** into the same page, and the fourth is the address of the block. A structure that suddenly begins with such a pattern has been freed.
- **A freed block of 624 bytes or more is unchanged.** Code that reads it after the free works in every test, until another task allocates.

A write to a freed small block destroys the free list of the whole system. The next allocation of that size then uses the broken pointer, in a program that has done nothing wrong.

### Caches of a Running System

The kernel has caches for itself, too. All caches are in one list. A selection `[Live]` exec 54.30, desktop idle:

| Cache | Object size | Used | Purpose |
|---|---|---|---|
| `kern_CacheCache` | 576 | 42 | the cache descriptors |
| `kern_BufCtrlCache`, `kern_SlabCache` | 16, 48 | 4248, 1048 | bookkeeping of large slots |
| `kern_TaskContextCache` | 992 | 98 | saved registers of tasks |
| `kern_ExtendedTaskCache` | 192 | 98 | private part of a task |
| `user_MutexCache` | 32 | 58 | mutexes |
| `QCache 00` to `06`, per heap | 4096 to 28,672 | 930 in the first | address ranges, see layer 3 |
| 31 bucket caches | 16 to 8192 | 7.3 MB of slabs together | your blocks |

`kern_BufCtrlCache` and `kern_SlabCache` had not freed a single object since boot, on both kernels. So no slab with an outside description had been given back `[Live]`.

---

## Layer 3: Resource Maps

A *resource map* hands out ranges of numbers. Here the numbers are virtual addresses, in units of 4096. The heap of each area has one, and the kernel also has a global map `[Live]` boot log. The design resembles the "vmem" allocator that belongs to the slab papers `[Inferred]`:

- Free ranges are kept in one list per power of two. The search starts at the order that fits and takes the first range that is large enough, then splits it.
- Each range has a descriptor of 28 bytes, called *boundary tag*. When a range is freed, it is merged with free neighbors at once.
- Used ranges are found through a hash table of 101 lists.
- Ranges of 1 to 7 pages come from slab caches of their own, the *quantum caches* `QCache 00` to `QCache 06`. The Kernel Heap has none.

The effect is visible in the numbers. After a session with many test programs, the primary heap had 72 free ranges, 1.41 GiB in total, and one of them held 1.41 GiB. Most of the others were single pages `[Live]` exec 54.30. Address space does not fragment easily here.

## Layer 4: Pages

### Descriptors

Every page of virtual memory that is in use has a descriptor of 48 bytes `[RE]`:

| Offset | Content |
|---|---|
| +0 | node in one of the four lists below |
| +8 | next page of the same allocation |
| +12, +16 | virtual address, physical address |
| +20 | first page of a block: number of pages; page of a slab: its cache |
| +24 | lock count |
| +28 | area |
| +32 | flags: 0x02 heap page that may be paged when unlocked, 0x04 start of an allocation, 0x08 addresses came from the aligned allocator (alignment above 4096), 0x100 mapped, 0x400 swapped out |

`FreeVec()` uses it to find out what it is dealing with. It finds the area by address, then the descriptor through the page hash. If flag 0x04 is set, the block consists of whole pages. If not, the field at +20 names the slab cache. **There is no header in front of a block, so `FreeVec()` cannot check that your pointer is the start of one.** An address without a descriptor ends in alert 0x0100000F, `AN_BadFreeAddr` `[SDK]` `exec/alerts.h` `[RE]`. The alert comes while the VM area semaphore is held and can stop the whole system, see [Hang 2](kernel_locks_and_deadlocks.md#hang-2-an-alert-under-a-lock).

Each descriptor is in one of four lists `[Live]` exec 54.30:

| List | Pages | Meaning |
|---|---|---|
| without memory | 316 | address reserved, no physical page |
| mapped, pageable | 4329 | unlocked blocks: could be written to a pager |
| mapped, not pageable | 21,296 | slabs, locked blocks, kernel heap, code |
| swapped | 0 | content is with a pager |

The swapped list was empty on both systems, and the pointer that marks the next candidate for paging was NULL. On the X5000 the paging code is present but idle, and the reason is in the resident tags of the kernel. Three of them start the parts that paging needs: `pager launch` 52.1 (the process `pager`), `pager backend init` 52.1 (the search for a pager partition) and `page_sweeper launch` 52.2 (the task `page_sweep`, priority 12, which would age the pages `[Inferred]`). In the kernels for the X5000 (53.89, 54.30, 54.57) and the X1000 (54.30, 54.57) their match word is 0x0000 instead of `RTC_MATCHWORD` (0x4AFC), so exec does not find them. The kernels 54.30 for the AmigaOne, Sam440, Sam460ex, Pegasos II and Classic have the valid word `[RE]`. The running systems agree: `pager` and `page_sweep` exist on the emulated Pegasos II and Sam460ex (54.30) and not on the X5000 `[Live]`.

### Backend

The physical pages belong to the *page backend*. It starts as a bitmap during early boot and is converted to a *buddy allocator*: blocks of 2^n pages, which are split and joined in pairs `[RE]`. On the 2 GiB system it managed 524,287 pages, and after the same session the largest block was still 262,144 pages, or 1 GiB `[Live]`.

`PageMap` asks for the largest power of two that is not more than what it needs, and for smaller blocks if that fails `[RE]`. A buffer on a fresh system is therefore usually contiguous in physical memory, without any promise. `AVT_Contiguous` makes it a promise.

### Struct Allocators

Descriptors need memory themselves, and the page layer cannot call `AllocVecTags()`. Five simple allocators with a fixed size solve this: page (48 bytes), boundary tag (28), vmarea (15,360), buddy_tag (24) and radix_tree_node (256) `[Live]` boot log. When one runs low it fetches new pages from the page layer. This loop back into the layer above is one half of a known deadlock.

---

## When Memory Runs Out

The handlers of `AddMemHandler()` are not the first resort. The order in 54.30 when no physical page is left `[RE]`:

1. The slab caches give back empty slabs, one cache after the other.
2. The memory pools that can be locked at once are asked to give back empty puddles.
3. The low-memory handlers run, highest priority first; the handler that expunges libraries is at priority 0 `[AutoDoc]` `exec.doc/AddMemHandler`.
4. `PageMap` fails without another try. `AllocVecTagList()` then calls the handlers itself and repeats the search as long as one of them reports success.

**In 54.30 `AVT_NoExpunge` does not keep the handlers away in every case.** The tag reaches `PageMap` for large and for executable blocks. It is lost when a slab has to grow and when an alignment above 16 is requested; `PageMap` then runs the handlers if no page is left `[RE]`. In 53.89, `PageMap` itself does not call the handlers; only `AllocVecTagList()` does `[RE]`.

The handlers are called under `Forbid()`, and **with the VM area semaphore held**, when the call comes from `AllocVecTagList()` `[RE]` exec 54.30. The autodoc demands that a handler does not break `Forbid()`. This is the stronger reason: a handler that waits for another task can wait for one that is itself waiting for memory.

---

## What a Block Really Costs

The program allocates 512 blocks per line and compares `AvailMem()` before and after. `IExec` comes from the startup code.

```c
#include <stdio.h>

#include <exec/exec.h>
#include <exec/exectags.h>
#include <proto/exec.h>

#define COUNT 512

/* Allocates COUNT blocks and prints how much free memory each one took. */
static BOOL cost(const char *what, uint32 size, uint32 alignment)
{
    static APTR block[COUNT];
    uint32 before, taken, i, n = 0;

    before = IExec->AvailMem(MEMF_ANY);
    while (n < COUNT) {
        block[n] = IExec->AllocVecTags(size,
            AVT_Type,      MEMF_PRIVATE,
            AVT_Alignment, alignment,
            AVT_NoExpunge, TRUE,
            TAG_DONE);
        if (block[n] == NULL)
            break;
        n++;
    }
    taken = before - IExec->AvailMem(MEMF_ANY);

    printf("%-16s %6lu bytes, alignment %3lu: %6lu bytes of RAM per block\n",
           what, (unsigned long)size, (unsigned long)alignment,
           n ? (unsigned long)(taken / n) : 0UL);

    for (i = 0; i < n; i++)
        IExec->FreeVec(block[i]);
    return n == COUNT;
}

int main(void)
{
    BOOL ok;

    printf("exec %u.%u, %lu blocks per line\n",
           SysBase->lib_Version, SysBase->lib_Revision, (unsigned long)COUNT);
    ok = cost("small", 64, 16)
      && cost("small, aligned", 64, 32)
      && cost("slot fits", 4096, 16)
      && cost("slot wastes", 4200, 16)
      && cost("whole pages", 8200, 16);
    return ok ? 0 : 20;
}
```

First run on the emulated X5000 `[Live]`:

```text
exec 53.89, 512 blocks per line
small                64 bytes, alignment  16:     64 bytes of RAM per block
small, aligned       64 bytes, alignment  32:   4128 bytes of RAM per block
slot fits          4096 bytes, alignment  16:   4096 bytes of RAM per block
slot wastes        4200 bytes, alignment  16:   4944 bytes of RAM per block
whole pages        8200 bytes, alignment  16:  12320 bytes of RAM per block
```

The numbers slightly above a multiple of the page size contain descriptors and the activity of other tasks. Second run, directly afterwards:

```text
small                64 bytes, alignment  16:      0 bytes of RAM per block
small, aligned       64 bytes, alignment  32:   4096 bytes of RAM per block
slot fits          4096 bytes, alignment  16:      0 bytes of RAM per block
slot wastes        4200 bytes, alignment  16:      0 bytes of RAM per block
whole pages        8200 bytes, alignment  16:  12288 bytes of RAM per block
```

The slab lines cost nothing the second time: the caches kept the empty slabs of the first run. 54.30 behaved the same way.

**Which one to use:**

| You need | Use | Why |
|---|---|---|
| Many small aligned blocks | one block with room for all of them, aligned once | one page for each otherwise |
| A few large buffers | `AllocVecTags()`, kept and reused | each allocation maps and unmaps every page |
| Many objects of one size | `ASOT_ITEMPOOL` | a slab cache of your own, without the system-wide semaphore per call |
| Sizes just above 8192 | 8192, or go to the next multiple of 4096 | 8193 bytes take 12,288 |

---

## Differences Between 53.89 and 54.30

| Topic | 53.89 | 54.30 |
|---|---|---|
| Areas, buckets tested, slab layout, page lists | same | same `[Live]` |
| Lock order when a slab grows | same | same `[RE]` |
| Low-memory handlers from `PageMap` | no | yes `[RE]` |
| Lock counts of pages | some were negative (0xFFFFFFFF and below) `[Live]` | none seen |

The negative counts mean that some pages were unlocked more often than locked. Who did it was not examined.

---

## Pitfalls

### 1. "Cache Line Alignment Is Free"

```c fragment
/* Wrong for many blocks: every node takes a page of RAM and a page
   of address space, and is slow to allocate and to free. */
node = IExec->AllocVecTags(sizeof(*node), AVT_Type, MEMF_SHARED,
                           AVT_Alignment, 32, TAG_DONE);
```

```c fragment
/* Right: one allocation, the array elements are padded to 32 bytes. */
nodes = IExec->AllocVecTags(count * PADDED_SIZE, AVT_Type, MEMF_SHARED,
                            AVT_Alignment, 32, TAG_DONE);
```

`AVT_PhysicalAlignment` and `AVT_Contiguous` have the same effect: five blocks of 64 bytes came from five pages `[Live]`. An `AVT_Alignment` of 16 is the default and harmless.

### 2. "AvailMem() Did Not Go Back, So I Have a Leak"

Slab caches keep empty slabs until memory is short. Run the test twice in the same session and compare the second run with the third.

### 3. "The Debugger Shows Valid Data, So It Is Not Freed"

Only a freed block of up to 512 bytes shows that it is free, and only in its first 16 bytes. Everything behind them, and every larger slot, keeps its old content. Fill a block with a pattern before you free it while you look for such an error.

### 4. "FreeVec() Would Have Complained"

A second free of a small block is not detected by the stock kernel: the slot enters the free list twice, and two later allocations get the same address `[Inferred]` from the code, not tested. The debug kernel warns about an object that is returned to the wrong cache `[RE]`. Only an address whose page is gone raises an alert.

### 5. "My Low-Memory Handler Can Save Its Data First"

It runs under `Forbid()` with a kernel lock held. No DOS calls, no messages, no semaphores of other tasks. Free something that is ready to be freed, and return `MEM_ALL_DONE`, or `MEM_DID_NOTHING` if there was nothing. With `MEM_TRY_AGAIN` exec calls the same handler again `[AutoDoc]` `exec.doc/AddMemHandler`, so return it only if the next call can free more. The change log of 54.28 lists as repaired that such a handler was called only once: do not rely on the second call in 53.89.

---

## What Programmers From Other Systems Get Wrong

- **Linux**: the layers have the same names (slab, buddy), but all of this is one heap for kernel objects *and* programs. `AllocVecTags()` is closer to `kmalloc()` than to `malloc()`. There is no private heap in between unless you create a pool.
- **Linux**: there is no per-thread cache. Every allocation of every task passes one semaphore.
- **AmigaOS 3.x**: `FreeMem()` with a wrong size corrupted the free list. Here the size is not used on this path `[RE]`: `FreeVec()` calls `FreeMem()` with size 0. Do not conclude that the size may be wrong; other kernels may use it.

---

## Unknown or Not Tested

- Whether the handlers run in exactly this order in a real shortage. The order above is from the code. Three tests that filled the memory through `RAM:` all ended the system, with 53.89, 54.30 and 54.57 `[Live]`; see [K7](../13_diagnostics/known_defects.md#k7-extended-memory-when-no-page-is-left).
- Whether anything else can start paging on the X5000. The regular start is switched off, see [Descriptors](#descriptors).
- All measurements were made in the emulator, with debug kernels whose page locks are patched against the known deadlock. The patch changes the order of locks, not the allocators.

---

## References

- SDK 54.25: `exec/memory.h`, `exec/exectags.h`, `exec/alerts.h`
- SDK 54.25 autodocs: `exec.doc` (`AllocVecTagList`, `AddMemHandler`)
- Disassembly of `kernel` and `kernel.debug`, exec 53.89 and 54.30 `[RE]`; boot logs and memory of the emulated X5000 `[Live]`
- x5000-emu, `docs/os4-internals.md` §2, `docs/os4-pager-deadlock.md` §2

## See Also

- [Memory](memory.md)
- [Virtual Memory and Pager](virtual_memory_pager.md)
- [Kernel Locks and Deadlocks](kernel_locks_and_deadlocks.md)
- [Synchronization](synchronization.md)
- [Live Inspection](../13_diagnostics/live_inspection.md)
