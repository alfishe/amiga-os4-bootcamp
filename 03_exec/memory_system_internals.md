[← Home](../README.md) · [Exec](README.md)

# Memory System Internals — Slab Caches, Resource Maps, Page Layer

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; described from exec 54.30 (Update 2 with hotfix), differences to 53.89 are marked

## Overview

When a program calls `AllocVecTags()`, the kernel has to find three things: a range of addresses, physical memory to put behind them, and a place to note both. This article follows a request through the parts of the kernel that do this work, the *memory system*. You do not need it to allocate memory; [Memory](memory.md) explains that, and you should read it first. You need it to read a memory dump, to find out who overwrote your data, or to see why a buffer is slow to get.

Three allocators stand on top of each other. One hands out virtual addresses, one hands out physical *pages* of 4096 bytes, and one cuts pages into small *slots* for small objects. The last one is called a slab allocator, and each of its *slab caches* serves one size of slot.

AmigaOS 3.x did with less. It kept free memory as a linked list of chunks per memory region. Every allocation walked that list, and the longer the machine ran, the more pieces it had. The price of the new design is a set of internal locks, which [Kernel Locks and Deadlocks](kernel_locks_and_deadlocks.md) describes.

The most important fact for a programmer is a fork in the way. A normal small request goes to a slab cache. A request that is larger than 8192 bytes, executable, contiguous, or aligned to more than 16 bytes cannot be served from a slot and goes to the *page layer*. Which way a request takes decides what it costs, how long it lasts, and what happens to the content after `FreeVec()`.

The difference can be large. Ask for 64 bytes and you get a slot of 64 bytes. Ask for the same 64 bytes with `AVT_Alignment, 32` and exec takes a whole page. 512 such blocks cost 2 MiB instead of 32 KiB, and no message says so.[^fork]

The first half of the article shows the way of a request and what it costs. The second half looks into each layer and at a machine that runs out of memory. Field offsets for readers of a dump are in [Private Structures](#private-structures) at the end. All these structures change between kernels, so never use them in a program. The page table, extended memory and paging are in [Virtual Memory and Pager](virtual_memory_pager.md).

---

## The Path of an Allocation

A request passes up to four layers. The first decides who is responsible, the other three are the allocators named above:

| Layer | Its job | Unit |
|---|---|---|
| 1. [VM areas](#layer-1-vm-areas) | choose the heap | address range |
| 2. [Slab caches](#layer-2-slab-caches) | hand out small objects | slot of 16 to 8192 bytes |
| 3. [Resource maps](#layer-3-resource-maps) | hand out virtual addresses | page of 4096 bytes |
| 4. [Pages](#layer-4-pages) | hand out physical memory and enter it in the page table | page of 4096 bytes |

VM stands for virtual memory. In the picture, the left branch is the way of small requests and the right branch that of whole pages. A small request normally ends at the slab cache. Only if the cache has no free slot does it go on to the lower layers, to fetch new pages:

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

Around this search, `AllocVecTagList()` does the following:[^path]

1. It rounds the size up to a multiple of 16.
2. It obtains the *VM area semaphore*, the lock that every `AllocVecTags()` call of every task passes. With `AVT_Wait, FALSE` it only tries, and returns NULL if the semaphore is busy.
3. It walks the list of areas, highest priority first, until one can serve the request.
4. If nobody can, and `AVT_NoExpunge` is not set, it calls the low-memory handlers and repeats the search.
5. It releases the semaphore, and only then clears the block. A large clear does not hold up other tasks.

The search in step 3 looks at one property of the type only: is it `MEMF_EXECUTABLE` or not? Private and shared memory therefore come from the same heap and the same slots.

Other tags have less influence than one might think. `AVT_Lock` and `AVT_ClearWithValue` do not decide between slot and pages: such blocks still come from slots.

### Slot or Whole Pages: Time and Advice

Slot or pages makes a difference of orders of magnitude. The numbers are ticks of a 25 MHz time base, best of 50 runs, **taken in an emulator**, so only the ratios count:[^ticks]

| Size | `AllocVecTags()` | `FreeVec()` | Path |
|---|---|---|---|
| 64, 1024, 8192 bytes | 25 | 25 | slab slot |
| 8193 bytes | 275 | 250 | 3 pages |
| 64 KiB | 650 | 950 | 16 pages |
| 1 MiB | 9475 | 16,800 | 256 pages |

The first line only says "short", because the emulated clock advances in steps of 25 ticks. The others grow with the number of pages: every page is mapped, cleared and later unmapped one by one.

The table turns the two ways into advice for your own programs:

| You need | Use | Why |
|---|---|---|
| Many small aligned blocks | one block with room for all of them, aligned once | one page for each otherwise |
| A few large buffers | `AllocVecTags()`, kept and reused | each allocation maps and unmaps every page |
| Many objects of one size | `ASOT_ITEMPOOL` | a slab cache of your own, without the system-wide semaphore per call |
| Sizes just above 8192 | 8192, or go to the next multiple of 4096 | 8193 bytes take 12,288 |

---

## Measuring What a Block Costs

You can watch the fork from a program of your own. This one allocates 512 blocks per line and compares `AvailMem()` before and after. The second and the last line are the ones that leave the slab caches. `IExec` comes from the startup code.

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

---

## Layer 1: VM Areas

A *VM area* describes one range of virtual addresses and says how to allocate in it. The kernel keeps a list of them, and the first step of every request is to find the right one. On an X5000 with 2 GiB the list looks like this:[^areas]

| Priority | Name | Range | Serves `AllocVecTags()` |
|---|---|---|---|
| 70 | primary heap | 0x10000000–0x6FFFFFFF | yes, all data types |
| −120 | executable heap | 0x70000000–0x7FFFFFFF | yes, `MEMF_EXECUTABLE` |
| −127 | Kernel Heap | 0xE0000000–0xEFFFFFFF | no, the kernel allocates here for itself |
| −128 | kernel text and data, interceptors, configuration space, PCI memory | see [Virtual Memory and Pager](virtual_memory_pager.md#vm-areas-of-a-running-system) | no, nothing is allocated here |

So an ordinary program meets two areas: the primary heap for data and the executable heap for code.

An area is an object with methods. Its structure contains pointers to the functions that allocate, free and lock memory in this range. `StartDMA()`, for example, walks the areas, finds the one that contains the address and calls its function; the two PCI windows have other functions than the heaps.

The area also explains an odd result of `TypeOfMem()`. The function returns one word of the area structure, the types that the area may serve. That is why it says 0x180F for every address in the primary heap, private or shared, and 0x1810 in the executable heap.

---

## Layer 2: Slab Caches

Small requests end here. A slab cache keeps pages that are already mapped and cut into slots of one size, so that an allocation only has to take a free slot.

### Buckets

The primary heap serves small requests from 31 *buckets*, one slab cache each. This is the complete list of slot sizes; the debug kernel prints it at boot as `[mem_init] Bucket 0 size = 16` and so on:[^buckets]

```text
   16   32   48   64   80   96  128  160  192  240  256  320  384  464  512
  624  752  912 1024 1232 1488 1792 2048 2464 2960 3552 4096 4928 5920 7104 8192
```

A request takes the first bucket that is large enough. From 64 bytes on, the next bucket is at most a third larger, so a slot wastes little. If a bucket cannot deliver, exec tries the next larger one before it gives up.

The cache behind a bucket is created at the first use, with the name `primary heap emu cache 64` for example.

### Slabs, and What a Freed Block Looks Like

A *slab* is a run of pages, cut into slots of one size. The caches follow the slab design that Bonwick published for SunOS, to judge by structure and terms (slab, color, constructor, reap).

The allocator has to remember which slots are free. Where it writes this down depends on the size, and that decides what you see in a dump:[^slabs]

| Slot size | Description of the slab | List of the free slots |
|---|---|---|
| up to 512 bytes | in the last 48 bytes of the page | **inside the free slot itself**: its first 16 bytes |
| 624 bytes and more | outside the slab | outside the slab |

<img src="assets/slab_layouts.svg" width="960" alt="Left, a page with slots of up to 512 bytes: a coloring gap, used slots, a freed slot that begins with the four pointers next, previous, slab and itself, and the slab header at 0xFD0. Right, slots of 624 bytes and more: no marks in the pages, the description lies in kern_SlabCache and kern_BufCtrlCache, and the freed slot still holds its old content">

*Compare the two freed slots: the small one now begins with four pointers, the large one still holds its old content. The gap before the first slot, the coloring, spreads the slabs over different cache lines.*

You can see the same thing from outside. Fill a block with 0x55, free it, and read it again under `Forbid()`. The line shows size, address and the first six words after the free, then the address of the next allocation of that size:[^freed]

```text
   64 6af91680: 6af91fe0 6af91fdc 6af91fd0 6af91680 55555555 55555555  next 6af91680
  512 6cec84d0: 6cec8fe0 6cec8fdc 6cec8fd0 6cec84d0 55555555 55555555  next 6cec84d0
  624 6ade84e0: 55555555 55555555 55555555 55555555 55555555 55555555  next 6ade84e0
 1024 6b150c00: 55555555 55555555 55555555 55555555 55555555 55555555  next 6b150c00
```

For debugging, these four lines are worth a great deal:

- **A freed block of up to 512 bytes starts with four pointers** into the same page, and the fourth is the address of the block. A structure that suddenly begins with such a pattern has been freed.
- **A freed block of 624 bytes or more is unchanged.** Code that reads it after the free works in every test, until another task allocates.

The `next` column shows how soon that happens. The slot that was freed last is handed out first, as long as its slab still has another used slot; only a slab that becomes empty moves to the end of the queue. A stale pointer very soon points to somebody else's data.

Writing is worse than reading. A write to a freed small block destroys the free list of the whole system. The next allocation of that size then uses the broken pointer, in a program that has done nothing wrong.

### Bookkeeping of the Slabs

For slots of 624 bytes and more, the outside description lies in two caches that belong to the kernel: `kern_SlabCache` for the slab, `kern_BufCtrlCache` for its slots. A hash table finds the slots. The kernel can also ask for the first layout, the one with the description inside, for larger objects. It does so for `kern_CacheCache` (576 bytes) and `kern_TaskContextCache` (992 bytes).[^slabs]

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

Whole pages need addresses first. A *resource map* hands out ranges of numbers, and here the numbers are virtual addresses, in units of 4096. The heap of each area has one, and the kernel also has a global map.

The design resembles the "vmem" allocator that belongs to the slab papers:[^rmap]

- Free ranges are kept in one list per power of two. The search starts at the order that fits and takes the first range that is large enough, then splits it.
- Each range has a descriptor of 28 bytes, called *boundary tag*. When a range is freed, it is merged with free neighbors at once.
- Used ranges are found through a hash table of 101 lists.
- Ranges of 1 to 7 pages come from slab caches of their own, the *quantum caches* `QCache 00` to `QCache 06`. The Kernel Heap has none.

With this scheme address space does not fragment easily. After a session with many test programs, the primary heap had 72 free ranges, 1.41 GiB in total, and one of them held 1.41 GiB. Most of the others were single pages.

---

## Layer 4: Pages

Addresses alone hold no data. The last layer finds physical pages, enters them in the page table, and keeps a record of each page.

### Descriptors

The record is a *page descriptor* of 48 bytes. Every page of virtual memory that is in use has one. It names the virtual and the physical address, the area, a lock count, and what the page belongs to: a block of whole pages or a slab cache.[^descr]

`FreeVec()` uses it to find out what it is dealing with. It finds the area by address, then the descriptor through a hash table, the page hash. If the descriptor is marked as the start of an allocation, the block consists of whole pages. If not, the descriptor names the slab cache.

**There is no header in front of a block, so `FreeVec()` cannot check that your pointer is the start of one.** An address without a descriptor ends in alert 0x0100000F, `AN_BadFreeAddr`. The alert comes while the VM area semaphore is held and can stop the whole system, see [Hang 2](kernel_locks_and_deadlocks.md#hang-2-an-alert-under-a-lock).

`FreeVec()` has only the address to go by, and these are its decisions:

```mermaid
flowchart TD
    F["FreeVec(address)"] --> A["Find the VM area<br/>that contains the address"]
    A --> H{"Page descriptor<br/>in the page hash?"}
    H -->|"no"| AL["Alert 0x0100000F, AN_BadFreeAddr,<br/>with the VM area semaphore held"]
    H -->|"yes"| ST{"Marked as the start<br/>of an allocation?"}
    ST -->|"yes"| WP["Block of whole pages:<br/>every page is unmapped"]
    ST -->|"no"| SC["The descriptor names the slab cache:<br/>the slot goes back to it"]
    SC --> SM{"Slot size"}
    SM -->|"up to 512 bytes"| P4["First 16 bytes become<br/>four pointers"]
    SM -->|"624 bytes and more"| UN["Content stays as it was"]
```

*No branch compares the address with the start of a block: only a missing descriptor is noticed.*

Each descriptor is in one of four lists. They say whether a page has memory and whether it may be paged out, that is, written to disk to free its memory. The numbers are from an X5000 with exec 54.30:

| List | Pages | Meaning |
|---|---|---|
| without memory | 316 | address reserved, no physical page |
| mapped, pageable | 4329 | unlocked blocks: could be written to a pager |
| mapped, not pageable | 21,296 | slabs, locked blocks, kernel heap, code |
| swapped | 0 | content is with a pager |

### Backend

The physical pages belong to the *page backend*. It starts as a bitmap during early boot and is converted to a *buddy allocator*: blocks of 2^n pages, which are split and joined in pairs. On the 2 GiB system it managed 524,287 pages, and after the same session the largest block was still 262,144 pages, or 1 GiB.[^backend]

`PageMap`, the kernel function that fetches the pages, asks for the largest power of two that is not more than what it needs, and for smaller blocks if that fails. A buffer on a fresh system is therefore usually contiguous in physical memory, without any promise. `AVT_Contiguous` makes it a promise.

### Struct Allocators

Descriptors need memory themselves, and the page layer cannot call `AllocVecTags()`. Five simple allocators, each for one structure of fixed size, solve this:

| Structure | Bytes |
|---|---|
| page | 48 |
| boundary tag | 28 |
| vmarea | 15,360 |
| buddy_tag | 24 |
| radix_tree_node | 256 |

When one runs low it fetches new pages from the page layer. This loop back into the layer above is one half of a known deadlock; see [Kernel Locks and Deadlocks](kernel_locks_and_deadlocks.md).

---

## Why the X5000 Never Pages

The kernel could write unlocked pages to a disk partition and use their memory for something else. The X5000 does not do so. On the running system the list of swapped pages was empty, and the pointer that marks the next candidate for paging was NULL. The X5000 kernel does contain the paging code, but three 16-bit words keep it switched off.

Each part of the kernel that starts by itself has a *resident tag*, a structure that exec recognizes by its first word, `RTC_MATCHWORD` (0x4AFC). Three such tags start what paging needs:

| Resident tag | Starts |
|---|---|
| `pager launch` 52.1 | the process `pager` |
| `pager backend init` 52.1 | the search for a pager partition |
| `page_sweeper launch` 52.2 | the task `page_sweep`, priority 12, which presumably ages the pages |

In the kernels for the X5000, and from 54.30 on in those for the X1000, the match word of these three is 0x0000, so exec does not find them.

The kernels for the AmigaOne, Sam440, Sam460ex, Pegasos II and Classic have the valid word. The running systems agree: `pager` and `page_sweep` exist on the Pegasos II and the Sam460ex and not on the X5000.[^pager]

---

## When Memory Runs Out

The handlers of `AddMemHandler()` are not the first resort. When no physical page is left, exec 54.30 goes through its own reserves before:[^short]

1. The slab caches give back empty slabs, one cache after the other.
2. The memory pools that can be locked at once are asked to give back empty puddles.
3. The low-memory handlers run, highest priority first; the handler that expunges libraries is at priority 0.
4. `PageMap` fails without another try. `AllocVecTagList()` then calls the handlers itself and repeats the search as long as one of them reports success.

This order is from the code, and we could not watch it in a real shortage. Three tests that filled the memory through `RAM:` all ended the system, with 53.89, 54.30 and 54.57; see [K7](../13_diagnostics/known_defects.md#k7-extended-memory-when-no-page-is-left).

### What a Handler Must Not Do

The handlers are called under `Forbid()`, and **with the VM area semaphore held**, when the call comes from `AllocVecTagList()`. The autodoc demands that a handler does not break `Forbid()`. The semaphore is the stronger reason: a handler that waits for another task can wait for one that is itself waiting for memory.

### AVT_NoExpunge in 54.30

**In 54.30 `AVT_NoExpunge` does not keep the handlers away in every case.** The tag reaches `PageMap` for large and for executable blocks. It is lost when a slab has to grow and when an alignment above 16 is requested; `PageMap` then runs the handlers if no page is left. In 53.89, `PageMap` itself does not call the handlers; only `AllocVecTagList()` does.

---

## Best Practices

1. Leave `AVT_Alignment` at its default of 16 unless something really needs more.
2. Align one large block instead of many small ones.
3. Keep large buffers and use them again.
4. Fill a block with a pattern before you free it while you look for a stale pointer.
5. Judge a leak by the second and third run of a test, never by the first.
6. Read the first 16 bytes of a suspicious block in a dump: four pointers into its own page mean "freed".
7. Free ready objects in a low-memory handler and do nothing else there.

---

## Pitfalls

### 1. "Cache Line Alignment Is Free": A Page for Every Node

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

```c fragment
/* Wrong: the first run fills the slab caches, and they keep the pages. */
before = IExec->AvailMem(MEMF_ANY);
test();
leak = before - IExec->AvailMem(MEMF_ANY);
```

Slab caches keep empty slabs until memory is short. Run the test twice in the same session and compare the second run with the third:

```c fragment
/* Right: warm up first. Other tasks still add some noise. */
test();
before = IExec->AvailMem(MEMF_ANY);
test();
leak = before - IExec->AvailMem(MEMF_ANY);
```

### 3. "The Debugger Shows Valid Data, So It Is Not Freed"

Only a freed block of up to 512 bytes shows that it is free, and only in its first 16 bytes. Everything behind them, and every larger slot, keeps its old content. Fill a block with a pattern before you free it while you look for such an error:

```c fragment
/* For debugging: a stale pointer now finds 0xDD bytes, not good data. */
memset(block, 0xDD, size);
IExec->FreeVec(block);
block = NULL;
```

### 4. "FreeVec() Would Have Complained": Freeing Twice

By the code, the stock kernel does not notice a second free of a small block: the slot enters the free list twice, and two later allocations get the same address. We have not tried it. The debug kernel warns about an object that is returned to the wrong cache. Only an address whose page is gone raises an alert.

### 5. "My Low-Memory Handler Can Save Its Data First"

```c fragment
/* Wrong: Write() waits, and the handler runs under Forbid() and a kernel lock. */
IDOS->Write(file, cache->data, cache->size);
IExec->FreeVec(cache->data);
return MEM_ALL_DONE;
```

It runs under `Forbid()` with a kernel lock held. No DOS calls, no messages, no semaphores of other tasks. Free something that is ready to be freed, and return `MEM_ALL_DONE`, or `MEM_DID_NOTHING` if there was nothing.

With `MEM_TRY_AGAIN` exec calls the same handler again, so return it only if the next call can free more. The change log of 54.28 lists as repaired that such a handler was called only once: do not rely on the second call in 53.89.[^handler]

---

## Compared with Other Systems

| ExecSG | AmigaOS 3.x | Linux | Where the comparison ends |
|---|---|---|---|
| bucket and slab cache | list of free chunks | `kmalloc()` caches, SLUB | ordinary programs allocate from them directly |
| resource map | none, addresses are physical | vmalloc areas | also serves the heap of all programs |
| page backend, a buddy allocator | none | buddy allocator (`alloc_pages()`) | one pool, no zones |
| page descriptor, 48 bytes | none | `struct page` | exists for virtual pages in use, not for all of RAM |
| low-memory handlers | `AddMemHandler()`, since V39 | shrinkers | programs can install them; there is no counterpart to the OOM (out of memory) killer, which ends a process to get memory |

A **Linux** programmer recognizes the names, slab and buddy, and may draw the wrong conclusion. All of this is one heap for kernel objects *and* programs. `AllocVecTags()` is closer to `kmalloc()` than to `malloc()`, and there is no private heap in between unless you create a pool. There is no per-thread cache either: every allocation of every task passes one semaphore.[^compare]

On **AmigaOS 3.x** the caller of `FreeMem()` had to state the size of the block, and exec returned that many bytes to the free list. Here the size is not used on this path, and `FreeVec()` calls `FreeMem()` with size 0. Do not conclude that the size may be wrong; other kernels may use it.

---

## FAQ

**Is a freed block returned to the system?** To its slab cache. The pages go back when memory is short, see [When Memory Runs Out](#when-memory-runs-out).

**Can memory fragment?** Physical memory hardly matters, because any free pages will do, unless you ask for a contiguous block. Addresses are merged when they are freed, see [Resource Maps](#layer-3-resource-maps). Slabs that are partly used are what remains.

**How do I find out who wrote into my block?** Start from the four pointers of a freed slot, see [Slabs, and What a Freed Block Looks Like](#slabs-and-what-a-freed-block-looks-like), and use guard pages as in [Debugging Programs](../12_toolchain/debugging_programs.md).

---

## Differences Between 53.89 and 54.30

Areas, buckets, slab layout and page lists are the same in both, and so is the order of locks when a slab grows. Two things differ:[^diff]

- In 54.30, `PageMap` calls the low-memory handlers itself, as described [above](#avt_noexpunge-in-5430).
- In 53.89 some pages had negative lock counts (0xFFFFFFFF and below), which means that they were unlocked more often than locked. Who did it was not examined; 54.30 showed none.

---

## Private Structures

This section is for readers of a dump or a disassembly. The offsets are those of exec 54.30; whether they hold in 53.89 and 54.57 was not checked field by field.

### VM Area

ExecBase points to a small structure with two lists of areas and the VM area semaphore: the pointer is at ExecBase + 652. In a dump of 53.89 the structure began with the word 0x00123456, followed by a list header at + 4 and the semaphore at + 32; where the second list header lies, and which areas hang on which list, was not noted. Do not expect to walk the areas from here with the offsets of this page alone. Going backwards works: every page descriptor names its area at + 28. An area takes 15,360 bytes, because it contains its resource map and its bucket table. These are the useful fields, offsets in decimal:[^areas]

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

The word at +66 is what `TypeOfMem()` returns.

### Page Descriptor

| Offset | Content |
|---|---|
| +0 | node in one of the four [page lists](#descriptors) |
| +8 | next page of the same allocation |
| +12, +16 | virtual address, physical address |
| +20 | first page of a block: number of pages; page of a slab: its cache |
| +24 | lock count |
| +28 | area |
| +32 | flags, see below |

| Flag at +32 | Meaning |
|---|---|
| 0x02 | heap page that may be paged when unlocked |
| 0x04 | start of an allocation |
| 0x08 | addresses came from the aligned allocator (alignment above 4096) |
| 0x100 | mapped |
| 0x400 | swapped out |

`FreeVec()` tests flag 0x04. If it is not set, the field at +20 names the slab cache.[^descr]

### From an Address to Its Descriptor: What Is Missing

The layout above lets you decode a descriptor that you have. Finding the descriptor of a given address in a dump is not possible with what was worked out:[^missing]

| Needed | State |
|---|---|
| The structure behind area + 164, the "page hash" | In spite of its name it is a radix tree: its nodes come from the struct allocator `radix_tree_node`, 256 bytes each. The layout of a node and the way the address is cut into indexes were not decoded |
| A function that does the lookup | `IExec` has a private slot for it, named `PageFindByVA` in the strings of the debug kernel, at interface offset 0x368 in 53.89. Its arguments were not worked out, and private slots move between kernels |
| The heads of the four page lists | not determined. They are protected by the page lock at ExecBase + 2410, so they are probably near it; nothing more is known |
| The head of the list of all slab caches | not determined |
| The five struct allocators | fixed addresses in the data of one kernel file; those of the stock kernel 53.89 are in [Kernel Locks and Deadlocks](kernel_locks_and_deadlocks.md#from-an-unknown-semaphore-address-to-its-name) |

What does work without them: the page table of the X5000 gives the physical address for any mapped effective address ([Live Inspection](../13_diagnostics/live_inspection.md)), and a descriptor found by other means, for example as a neighbor in memory of one you know, can be checked by its fields at +12 and +16.

### Details of AllocVecTagList()

These points complete the [steps above](#the-path-of-an-allocation):[^path]

- **The second lock.** After the VM area semaphore the function obtains a mutex in addition. In the code examined, this mutex is only taken under the semaphore, so it protects nothing more. At the end the semaphore is released first, then the mutex, then the block is cleared.
- **The default type.** The function checks for `MEMF_SHARED`, `MEMF_PRIVATE` or `MEMF_EXECUTABLE`. Without `AVT_Type` the start value is 0x1000, `MEMF_SHARED`, although the autodoc says `MEMF_PRIVATE`.
- **The choice of the area.** The search skips areas with flag 0x01 or 0x08 at +68; 0x08 is what excludes the Kernel Heap. Of the allowed types it tests only one bit, `MEMF_EXECUTABLE`: executable requests go only to areas that have it, all others only to areas that do not.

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
[^path]: Disassembly of exec 54.30, stock kernel, link address 0x01035BAC. 53.89 has the same start value for the type. The autodoc: `exec.doc/AllocVecTagList`. Kernel addresses in these footnotes are link addresses; in a running X5000 the kernel's code lies 0x007FFF80 higher, see [Relocation](../02_boot/kicklayout_and_loader.md#relocation).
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
[^compare]: Linux: [memory allocation](https://docs.kernel.org/core-api/memory-allocation.html) for `kmalloc()`, vmalloc and `alloc_pages()`, [slab allocator](https://docs.kernel.org/admin-guide/mm/slab.html) for SLUB, [physical memory](https://docs.kernel.org/mm/physical_memory.html) for zones, the buddy allocator and `struct page`, [memory management APIs](https://docs.kernel.org/core-api/mm-api.html) for shrinkers, [concepts](https://docs.kernel.org/admin-guide/mm/concepts.html) for the OOM killer. AmigaOS 3.x: NDK 3.2, `exec/memory.h` (`struct MemHeader`, `struct MemChunk`) and `exec.doc` (`AddMemHandler`, `FreeMem`).
[^missing]: The radix tree and the allocator names: strings of `kernel.debug` 53.89 (`radix_tree_node`, `radix_tree_init`) and x5000-emu, `docs/os4-pager-deadlock.md` §1 and §10.7; the slot name and offset: `docs/os4-internals.md` §4.4. The dump of the structure behind ExecBase + 652: `docs/os4-defects.md` §2.2.
