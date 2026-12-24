[← Home](../README.md) · [Exec](README.md)

# Memory System Internals — How 64 Bytes Can Cost a Page

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; described from exec 54.30 (Update 2 with hotfix), differences to 53.89 are marked

Ask for 64 bytes and you get a slot of 64 bytes. Ask for the same 64 bytes with `AVT_Alignment, 32` and exec takes a whole page of 4096 bytes. 512 such blocks cost 2 MiB instead of 32 KiB, and no message says so.[^fork]

The reason is a fork inside the kernel. A normal small request goes to a *slab cache*, which hands out slots of one size. A request that is larger than 8192 bytes, executable, contiguous, or aligned to more than 16 bytes cannot be served from a slot and goes to the *page layer*. `AVT_Lock` and `AVT_ClearWithValue` do not matter here: such blocks still come from slots. Which way a request takes decides what it costs, how long it lasts, and what happens to the content after `FreeVec()`.

AmigaOS 3.x kept free memory as a linked list of chunks per memory region. Every allocation walked that list, and the longer the machine ran, the more pieces it had. ExecSG replaced the list with three allocators on top of each other: one for addresses, one for physical pages, one for small objects. The price is a set of internal locks, which [Kernel Locks and Deadlocks](kernel_locks_and_deadlocks.md) describes.

Knowing the way down to the page table helps you to read a memory dump, to find out who overwrote your data, or to see why a buffer is slow to get. The structures below are private and change between kernels, so never use them in a program. How to *use* memory is in [Memory](memory.md); page table, extended memory and paging are in [Virtual Memory and Pager](virtual_memory_pager.md).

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

In more detail, `AllocVecTagList()` works like this:[^path]

1. It rounds the size up to a multiple of 16.
2. It obtains the *VM area semaphore*. With `AVT_Wait, FALSE` it only tries, and returns NULL if the semaphore is busy. It then obtains a mutex in addition. In the code examined, this mutex is only taken under the semaphore, so it protects nothing more.
3. It checks the type: `MEMF_SHARED`, `MEMF_PRIVATE` or `MEMF_EXECUTABLE`. Without `AVT_Type` the start value is 0x1000, `MEMF_SHARED`, although the autodoc says `MEMF_PRIVATE`.
4. It walks the list of areas, highest priority first. It skips areas with flag 0x01 or 0x08 at +68. Of the allowed types it tests only one bit, `MEMF_EXECUTABLE`: executable requests go only to areas that have it, all others only to areas that do not. Private and shared memory therefore come from the same heap and the same slots.
5. If nobody can serve the request and `AVT_NoExpunge` is not set, it calls the low-memory handlers and repeats.
6. It releases first the semaphore, then the mutex, and only then clears the block. A large clear does not hold up other tasks.

Slot or pages makes a difference of orders of magnitude. The numbers are ticks of a 25 MHz time base, best of 50 runs, **taken in an emulator**, so only the ratios count:[^ticks]

| Size | `AllocVecTags()` | `FreeVec()` | Path |
|---|---|---|---|
| 64, 1024, 8192 bytes | 25 | 25 | slab slot |
| 8193 bytes | 275 | 250 | 3 pages |
| 64 KiB | 650 | 950 | 16 pages |
| 1 MiB | 9475 | 16,800 | 256 pages |

The first line only says "short", because the emulated clock advances in steps of 25 ticks. The others grow with the number of pages: every page is mapped, cleared and later unmapped one by one.

---

## Layer 1: VM Areas

A *VM area* describes one range of virtual addresses and says how to allocate in it. ExecBase points to a small structure with two lists of areas and the VM area semaphore. On an X5000 with 2 GiB the list looks like this:[^areas]

| Priority | Name | Range | Allocates |
|---|---|---|---|
| 70 | primary heap | 0x10000000–0x6FFFFFFF | yes, all data types |
| −120 | executable heap | 0x70000000–0x7FFFFFFF | yes, `MEMF_EXECUTABLE` |
| −127 | Kernel Heap | 0xE0000000–0xEFFFFFFF | yes, but not for `AllocVecTags()`: flag 0x08 excludes it |
| −128 | kernel text and data, interceptors, configuration space, PCI memory | see [Virtual Memory and Pager](virtual_memory_pager.md#vm-areas-of-a-running-system) | no |

The function pointers in the area structure make it an object with methods. `StartDMA()`, for example, walks the areas, finds the one that contains the address and calls its function; the two PCI windows have other functions than the heaps. The structure takes 15,360 bytes, because it contains its resource map and its bucket table. For readers of a dump, these are the useful fields, offsets in decimal:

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

The word at +66 is what `TypeOfMem()` returns. It explains the odd result 0x180F for every address in the primary heap, private or shared, and 0x1810 in the executable heap.

---

## Layer 2: Slab Caches

### Buckets

The primary heap serves small requests from 31 *buckets*. This is the complete list; the debug kernel prints it at boot as `[mem_init] Bucket 0 size = 16` and so on:[^buckets]

```text
   16   32   48   64   80   96  128  160  192  240  256  320  384  464  512
  624  752  912 1024 1232 1488 1792 2048 2464 2960 3552 4096 4928 5920 7104 8192
```

A request takes the first bucket that is large enough. From 64 bytes on, the next bucket is at most a third larger, so a slot wastes little. The cache behind a bucket is created at the first use, with the name `primary heap emu cache 64` for example. If a bucket cannot deliver, exec tries the next larger one before it gives up.

### Slabs, and What a Freed Block Looks Like

The caches follow the slab design that Bonwick published for SunOS, to judge by structure and terms (slab, color, constructor, reap). A *slab* is a run of pages, cut into slots of one size. The decisive question is where the bookkeeping lives:[^slabs]

| Slot size | Description of the slab | Free slots are linked |
|---|---|---|
| up to 512 bytes | in the last 48 bytes of the page | **inside the free slot itself**: its first 16 bytes |
| 624 bytes and more (buckets) | outside, in `kern_SlabCache` | outside, in `kern_BufCtrlCache`; a hash table finds them |

The kernel can also ask for the first layout with larger objects, as it does for `kern_CacheCache` (576 bytes) and `kern_TaskContextCache` (992 bytes).

<img src="assets/slab_layouts.svg" width="960" alt="Left, a page with slots of up to 512 bytes: a coloring gap, used slots, a freed slot that begins with the four pointers next, previous, slab and itself, and the slab header at 0xFD0. Right, slots of 624 bytes and more: no marks in the pages, the description lies in kern_SlabCache and kern_BufCtrlCache, and the freed slot still holds its old content">

*Compare the two freed slots: the small one now begins with four pointers, the large one still holds its old content. The gap before the first slot, the coloring, spreads the slabs over different cache lines.*

You can see the same thing from outside. Fill a block with 0x55, free it, and read it again under `Forbid()`:[^freed]

```text
   64 6af91680: 6af91fe0 6af91fdc 6af91fd0 6af91680 55555555 55555555  next 6af91680
  512 6cec84d0: 6cec8fe0 6cec8fdc 6cec8fd0 6cec84d0 55555555 55555555  next 6cec84d0
  624 6ade84e0: 55555555 55555555 55555555 55555555 55555555 55555555  next 6ade84e0
 1024 6b150c00: 55555555 55555555 55555555 55555555 55555555 55555555  next 6b150c00
```

For debugging, these four lines are worth a great deal. **A freed block of up to 512 bytes starts with four pointers** into the same page, and the fourth is the address of the block: a structure that suddenly begins with such a pattern has been freed. **A freed block of 624 bytes or more is unchanged.** Code that reads it after the free works in every test, until another task allocates.

The `next` column shows how soon that happens. The slot that was freed last is handed out first, as long as its slab still has another used slot; only a slab that becomes empty moves to the end of the queue. A stale pointer very soon points to somebody else's data.

Writing is worse than reading. A write to a freed small block destroys the free list of the whole system. The next allocation of that size then uses the broken pointer, in a program that has done nothing wrong.

All pages of a slab are mapped as locked, with or without `AVT_Lock`. Only blocks that have pages of their own could ever be paged out.

### Caches of a Running System

The kernel has caches for itself, too, and keeps all of them in one list. A selection from an idle desktop:[^caches]

| Cache | Object size | Used | Purpose |
|---|---|---|---|
| `kern_CacheCache` | 576 | 42 | the cache descriptors |
| `kern_BufCtrlCache`, `kern_SlabCache` | 16, 48 | 4248, 1048 | bookkeeping of large slots |
| `kern_TaskContextCache` | 992 | 98 | saved registers of tasks |
| `kern_ExtendedTaskCache` | 192 | 98 | private part of a task |
| `user_MutexCache` | 32 | 58 | mutexes |
| `QCache 00` to `06`, per heap | 4096 to 28,672 | 930 in the first | address ranges, see layer 3 |
| 31 bucket caches | 16 to 8192 | 7.3 MB of slabs together | your blocks |

`kern_BufCtrlCache` and `kern_SlabCache` had not freed a single object since boot, on 53.89 and on 54.30. So no slab with an outside description had been given back.

---

## Layer 3: Resource Maps

A *resource map* hands out ranges of numbers. Here the numbers are virtual addresses, in units of 4096. The heap of each area has one, and the kernel also has a global map. The design resembles the "vmem" allocator that belongs to the slab papers:[^rmap]

- Free ranges are kept in one list per power of two. The search starts at the order that fits and takes the first range that is large enough, then splits it.
- Each range has a descriptor of 28 bytes, called *boundary tag*. When a range is freed, it is merged with free neighbors at once.
- Used ranges are found through a hash table of 101 lists.
- Ranges of 1 to 7 pages come from slab caches of their own, the *quantum caches* `QCache 00` to `QCache 06`. The Kernel Heap has none.

With this scheme address space does not fragment easily. After a session with many test programs, the primary heap had 72 free ranges, 1.41 GiB in total, and one of them held 1.41 GiB. Most of the others were single pages.

---

## Layer 4: Pages

### Descriptors

Every page of virtual memory that is in use has a descriptor of 48 bytes:[^descr]

| Offset | Content |
|---|---|
| +0 | node in one of the four lists below |
| +8 | next page of the same allocation |
| +12, +16 | virtual address, physical address |
| +20 | first page of a block: number of pages; page of a slab: its cache |
| +24 | lock count |
| +28 | area |
| +32 | flags: 0x02 heap page that may be paged when unlocked, 0x04 start of an allocation, 0x08 addresses came from the aligned allocator (alignment above 4096), 0x100 mapped, 0x400 swapped out |

`FreeVec()` uses it to find out what it is dealing with. It finds the area by address, then the descriptor through the page hash. If flag 0x04 is set, the block consists of whole pages. If not, the field at +20 names the slab cache. **There is no header in front of a block, so `FreeVec()` cannot check that your pointer is the start of one.** An address without a descriptor ends in alert 0x0100000F, `AN_BadFreeAddr`. The alert comes while the VM area semaphore is held and can stop the whole system, see [Hang 2](kernel_locks_and_deadlocks.md#hang-2-an-alert-under-a-lock).

Each descriptor is in one of four lists. The numbers are from an X5000 with exec 54.30:

| List | Pages | Meaning |
|---|---|---|
| without memory | 316 | address reserved, no physical page |
| mapped, pageable | 4329 | unlocked blocks: could be written to a pager |
| mapped, not pageable | 21,296 | slabs, locked blocks, kernel heap, code |
| swapped | 0 | content is with a pager |

### Why the X5000 Never Pages

The swapped list was empty, and the pointer that marks the next candidate for paging was NULL. The X5000 kernel does contain the paging code, but three 16-bit words keep it switched off.

Three resident tags of the kernel start the parts that paging needs: `pager launch` 52.1 (the process `pager`), `pager backend init` 52.1 (the search for a pager partition) and `page_sweeper launch` 52.2 (the task `page_sweep`, priority 12, which presumably ages the pages). In the kernels for the X5000, and from 54.30 on in those for the X1000, their match word is 0x0000 instead of `RTC_MATCHWORD` (0x4AFC), so exec does not find them.

The kernels for the AmigaOne, Sam440, Sam460ex, Pegasos II and Classic have the valid word. The running systems agree: `pager` and `page_sweep` exist on the Pegasos II and the Sam460ex and not on the X5000.[^pager]

### Backend

The physical pages belong to the *page backend*. It starts as a bitmap during early boot and is converted to a *buddy allocator*: blocks of 2^n pages, which are split and joined in pairs. On the 2 GiB system it managed 524,287 pages, and after the same session the largest block was still 262,144 pages, or 1 GiB.[^backend]

`PageMap`, the kernel function that fetches the pages, asks for the largest power of two that is not more than what it needs, and for smaller blocks if that fails. A buffer on a fresh system is therefore usually contiguous in physical memory, without any promise. `AVT_Contiguous` makes it a promise.

### Struct Allocators

Descriptors need memory themselves, and the page layer cannot call `AllocVecTags()`. Five simple allocators with a fixed size solve this: page (48 bytes), boundary tag (28), vmarea (15,360), buddy_tag (24) and radix_tree_node (256). When one runs low it fetches new pages from the page layer. This loop back into the layer above is one half of a known deadlock.

---

## When Memory Runs Out

The handlers of `AddMemHandler()` are not the first resort. When no physical page is left, exec 54.30 goes through its own reserves before:[^short]

1. The slab caches give back empty slabs, one cache after the other.
2. The memory pools that can be locked at once are asked to give back empty puddles.
3. The low-memory handlers run, highest priority first; the handler that expunges libraries is at priority 0.
4. `PageMap` fails without another try. `AllocVecTagList()` then calls the handlers itself and repeats the search as long as one of them reports success.

This order is from the code, and we could not watch it in a real shortage. Three tests that filled the memory through `RAM:` all ended the system, with 53.89, 54.30 and 54.57; see [K7](../13_diagnostics/known_defects.md#k7-extended-memory-when-no-page-is-left).

**In 54.30 `AVT_NoExpunge` does not keep the handlers away in every case.** The tag reaches `PageMap` for large and for executable blocks. It is lost when a slab has to grow and when an alignment above 16 is requested; `PageMap` then runs the handlers if no page is left. In 53.89, `PageMap` itself does not call the handlers; only `AllocVecTagList()` does.

The handlers are called under `Forbid()`, and **with the VM area semaphore held**, when the call comes from `AllocVecTagList()`. The autodoc demands that a handler does not break `Forbid()`. The semaphore is the stronger reason: a handler that waits for another task can wait for one that is itself waiting for memory.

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

The first run on the emulated X5000:

```text
exec 53.89, 512 blocks per line
small                64 bytes, alignment  16:     64 bytes of RAM per block
small, aligned       64 bytes, alignment  32:   4128 bytes of RAM per block
slot fits          4096 bytes, alignment  16:   4096 bytes of RAM per block
slot wastes        4200 bytes, alignment  16:   4944 bytes of RAM per block
whole pages        8200 bytes, alignment  16:  12320 bytes of RAM per block
```

The numbers slightly above a multiple of the page size contain descriptors and the activity of other tasks. Now the second run, directly afterwards:

```text
small                64 bytes, alignment  16:      0 bytes of RAM per block
small, aligned       64 bytes, alignment  32:   4096 bytes of RAM per block
slot fits          4096 bytes, alignment  16:      0 bytes of RAM per block
slot wastes        4200 bytes, alignment  16:      0 bytes of RAM per block
whole pages        8200 bytes, alignment  16:  12288 bytes of RAM per block
```

The slab lines cost nothing the second time, because the caches kept the empty slabs of the first run. 54.30 behaved the same way.

For your own programs this means:

| You need | Use | Why |
|---|---|---|
| Many small aligned blocks | one block with room for all of them, aligned once | one page for each otherwise |
| A few large buffers | `AllocVecTags()`, kept and reused | each allocation maps and unmaps every page |
| Many objects of one size | `ASOT_ITEMPOOL` | a slab cache of your own, without the system-wide semaphore per call |
| Sizes just above 8192 | 8192, or go to the next multiple of 4096 | 8193 bytes take 12,288 |

---

## Differences Between 53.89 and 54.30

Areas, buckets, slab layout and page lists are the same in both, and so is the order of locks when a slab grows. Two things differ. In 54.30, `PageMap` calls the low-memory handlers itself, as described above. And in 53.89 some pages had negative lock counts (0xFFFFFFFF and below), which means that they were unlocked more often than locked. Who did it was not examined; 54.30 showed none.[^diff]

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

`AVT_PhysicalAlignment` and `AVT_Contiguous` have the same effect: five blocks of 64 bytes came from five pages. An `AVT_Alignment` of 16 is the default and harmless.

### 2. "AvailMem() Did Not Go Back, So I Have a Leak"

Slab caches keep empty slabs until memory is short. Run the test twice in the same session and compare the second run with the third.

### 3. "The Debugger Shows Valid Data, So It Is Not Freed"

Only a freed block of up to 512 bytes shows that it is free, and only in its first 16 bytes. Everything behind them, and every larger slot, keeps its old content. Fill a block with a pattern before you free it while you look for such an error.

### 4. "FreeVec() Would Have Complained"

By the code, the stock kernel does not notice a second free of a small block: the slot enters the free list twice, and two later allocations get the same address. We have not tried it. The debug kernel warns about an object that is returned to the wrong cache. Only an address whose page is gone raises an alert.

### 5. "My Low-Memory Handler Can Save Its Data First"

It runs under `Forbid()` with a kernel lock held. No DOS calls, no messages, no semaphores of other tasks. Free something that is ready to be freed, and return `MEM_ALL_DONE`, or `MEM_DID_NOTHING` if there was nothing.

With `MEM_TRY_AGAIN` exec calls the same handler again, so return it only if the next call can free more. The change log of 54.28 lists as repaired that such a handler was called only once: do not rely on the second call in 53.89.[^handler]

---

## What Programmers From Other Systems Get Wrong

A **Linux** programmer recognizes the names, slab and buddy, and draws the wrong conclusion. All of this is one heap for kernel objects *and* programs. `AllocVecTags()` is closer to `kmalloc()` than to `malloc()`, and there is no private heap in between unless you create a pool. There is no per-thread cache either: every allocation of every task passes one semaphore.

On **AmigaOS 3.x**, `FreeMem()` with a wrong size corrupted the free list. Here the size is not used on this path, and `FreeVec()` calls `FreeMem()` with size 0. Do not conclude that the size may be wrong; other kernels may use it.

---

## References

- SDK 54.25: `exec/memory.h`, `exec/exectags.h`, `exec/alerts.h`
- SDK 54.25 autodocs: `exec.doc` (`AllocVecTagList`, `AddMemHandler`)
- Disassembly of `kernel` and `kernel.debug`, exec 53.89 and 54.30; boot logs and memory of the emulated X5000
- x5000-emu, `docs/os4-internals.md` §2, `docs/os4-pager-deadlock.md` §2

## See Also

- [Memory](memory.md)
- [Virtual Memory and Pager](virtual_memory_pager.md)
- [Kernel Locks and Deadlocks](kernel_locks_and_deadlocks.md)
- [Synchronization](synchronization.md)
- [Inspecting a Live System](../13_diagnostics/live_inspection.md)

[^fork]: Measured on the emulated X5000 with exec 53.89 and 54.30. This and all other measurements in the article were made with debug kernels whose page locks are patched against the known deadlock; the patch changes the order of locks, not the allocators.
[^path]: Disassembly of exec 54.30, stock kernel, link address 0x01035BAC. 53.89 has the same start value for the type. The autodoc: `exec.doc/AllocVecTagList`.
[^ticks]: exec 54.30 on the emulated X5000, private memory. The work per page was read in the disassembly.
[^areas]: Running system with exec 54.30, emulated X5000. The fields of the structure were worked out from the disassembly and compared with memory.
[^buckets]: Boot log of the debug kernel 54.30; the choice of the bucket from the disassembly.
[^slabs]: Disassembly and memory dumps of exec 54.30. The relation to Bonwick's design is our conclusion. The slab header at 0xFD0 holds the cache, the free list, the number of used slots and a time.
[^freed]: exec 54.30, emulated X5000; 53.89 gave the same picture. The picture above uses the lines for 64 and 624 bytes. The order of the queue and the locked pages were read in the disassembly.
[^caches]: exec 54.30, emulated X5000.
[^rmap]: Disassembly of exec 54.30, the global map from the boot log, the numbers from memory of the emulated X5000. The relation to vmem is our conclusion.
[^descr]: Disassembly of exec 54.30; the alert number from `exec/alerts.h`; the list counts from memory of the emulated X5000. The swapped list was empty on 53.89 too.
[^pager]: Resident tags read in the kernel files: X5000 53.89, 54.30 and 54.57, X1000 54.30 and 54.57, the other machines 54.30. Processes looked up on the emulated machines, Pegasos II and Sam460ex with 54.30. What `page_sweep` does is our conclusion from its name and place. That nothing else can start paging on the X5000 was not proved.
[^backend]: Disassembly of exec 54.30 and memory of the emulated X5000; the five struct allocators are listed in the boot log.
[^short]: Disassembly of exec 54.30 and, for the difference, 53.89. The priority of the expunge handler: `exec.doc/AddMemHandler`.
[^diff]: Structures compared on both running systems, lock order and `PageMap` in both disassemblies.
[^handler]: `exec.doc/AddMemHandler`, and the change log of the kernel.
