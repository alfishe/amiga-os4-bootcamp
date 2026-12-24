[← Home](../README.md) · [Exec](README.md)

# Memory — AllocVecTagList, Memory Types, Pools

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE (exec 53.x); differences in 54.x are marked

## Overview

`AVT_Type, MEMF_ANY` is the obvious way to ask for "any memory". On AmigaOS 4 the allocation fails, with gigabytes free. `AllocVecTags()` accepts exactly three types, `MEMF_SHARED`, `MEMF_PRIVATE` and `MEMF_EXECUTABLE`, and returns NULL for everything else, including combinations such as `MEMF_SHARED | MEMF_CLEAR` `[AutoDoc]` `exec.doc/AllocVecTagList` `[Live]` exec 53.89, 54.30 and 54.57.

The reason is a change of meaning. In AmigaOS 3.x a `MEMF_` flag described hardware: chip memory that the custom chips could reach, fast memory that they could not. The machines that OS 4 runs on have one kind of RAM, reached through a page table. A flag now describes **what you intend to do** with the block: share it with other tasks, keep it to yourself, or execute it. Properties such as clearing and alignment moved into tags of their own.

The consequences for a program:

- Port the flags, not just the function name. A mechanical replacement of `AllocMem(size, MEMF_ANY | MEMF_CLEAR)` compiles and always fails.
- An address is virtual. It says nothing about the physical address, and only a locked block is guaranteed to stay in RAM.
- Nothing separates your heap from that of another program. See [ExecSG Overview](execsg_overview.md) for what is protected.

---

## The Three Types

| `AVT_Type` | Purpose by documentation `[AutoDoc]` | Found in exec 53.89, 54.30 and 54.57 |
|---|---|---|
| `MEMF_SHARED` | visible at the same address everywhere; messages, I/O buffers, public structures | primary heap; locked by default |
| `MEMF_PRIVATE` | "will not be visible to any other address space" | same heap, same rights as `MEMF_SHARED`; not locked by default |
| `MEMF_EXECUTABLE` | code; always page aligned | separate area; readable, writable, executable; locked by default |

The measurements behind the last column `[Live]` exec 53.89, emulated X5000 with 2 GiB, one 64 KiB block each. The addresses vary; the other two columns are the same in 54.30 and 54.57 `[Live]`:

| Type | Address | `TypeOfMem()` | Page attributes |
|---|---|---|---|
| `MEMF_SHARED` | 0x58745000 | 0x180F | 0x080, read/write |
| `MEMF_PRIVATE` | 0x58745000 (reused after the free) | 0x180F | 0x080, read/write |
| `MEMF_EXECUTABLE` | 0x7F6EA000 | 0x1810 | 0x280, read/write/execute |
| `MEMF_ANY`, `MEMF_PUBLIC`, `MEMF_FAST`, `MEMF_VIRTUAL`, `MEMF_CHIP` | NULL | | |

Two of the values need explaining.

**`TypeOfMem()` does not return the type of the block.** 0x180F is `MEMF_PUBLIC | MEMF_CHIP | MEMF_FAST | MEMF_VIRTUAL | MEMF_PRIVATE | MEMF_SHARED`. The function returns the attribute word of the *area* that contains the address, which lists every type the area may serve `[RE]` exec 53.89, `kernel.debug`. A test such as `if (TypeOfMem(p) & MEMF_CHIP)` is true for ordinary heap memory. What the function can still tell you: zero means "not in a heap", and `MEMF_EXECUTABLE` separates the two heaps. The reverse is not true: an address in the kernel code returns 0x0010 `[Live]`.

**The default type is not certain.** The autodoc gives `MEMF_PRIVATE` as the default of `AVT_Type`. The code of 53.89, 54.30 and 54.57 starts with 0x1000, which is `MEMF_SHARED` `[RE]` (stock kernel 54.57: 0x0103906C). The live system cannot decide between the two, because both types give the same result. Always write the type.

### Why Private Memory Is Not Private

The type is used for two decisions only: which area to search (executable or not), and whether the block is locked by default `[RE]` exec 53.89. The autodoc reserves the right to do more. `AllocSysObject()` warns that it is "generally dangerous to request MEMF_PRIVATE for system objects" `[AutoDoc]`. Treat private memory as if other tasks could not see it, and your program will survive a kernel that enforces the rule.

---

## From Request to Address

The path of `AllocVecTagList()` in exec 53.89 `[RE]` `kernel.debug`:

```mermaid
flowchart TB
    REQ["AllocVecTags(size, tags)"] --> SEM["take the VM area semaphore"]
    SEM -->|"AVT_Wait FALSE<br/>and it is busy"| NUL["return NULL"]
    SEM --> TYPE{"Type is SHARED,<br/>PRIVATE or<br/>EXECUTABLE?"}
    TYPE -->|"no: log message"| NUL
    TYPE -->|"yes"| AREA["search areas by priority:<br/>primary heap or executable heap"]
    AREA --> PG["addresses from the area,<br/>pages from the page allocator"]
    PG -->|"success"| LOCK["lock, clear, return pointer"]
    PG -->|"no memory"| HAND["low-memory handlers"]
    HAND -->|"something was freed"| AREA
    HAND -->|"nothing left, or<br/>AVT_NoExpunge"| NUL
```

1. The size is rounded up to a multiple of 16 bytes (`MEM_BLOCKSIZE` `[SDK]` `exec/memory.h`).
2. The semaphore step means that **an allocation can wait**. Waiting inside `Forbid()` lets other tasks run. The autodoc says so for `AVT_Wait` `[AutoDoc]`.
3. If memory is short, exec calls the handlers installed with `AddMemHandler()`. One of them, at priority 0, expunges unused libraries and devices `[AutoDoc]` `exec.doc/AddMemHandler`. A handler of your own must not break the `Forbid()` under which it is called, so it cannot wait `[AutoDoc]`; the kernel also holds the lock of the memory areas at that moment `[RE]` 54.30 ([Memory System Internals](memory_system_internals.md#when-memory-runs-out)).

Small blocks come from slab caches (x5000-emu, `docs/os4-internals.md` §2) `[RE]`, large ones are whole pages. To see the slot sizes, 500 to 4000 blocks of one size were allocated and their addresses sorted `[Live]`:

| Request | Distance between neighbors |
|---|---|
| 0, 1 and 16 bytes | 16 bytes |
| 17 and 32 bytes | 32 bytes |
| 48 bytes | 48 bytes |
| 64 bytes | 64 bytes |
| 100 and 128 bytes | 128 bytes |
| 200 bytes | 240 bytes |
| 500, 1000, 2000 bytes | 512, 1024, 2048 bytes |
| 3000 bytes | 3552 bytes |
| 4000 and 4096 bytes | 4096 bytes, page aligned |
| 5000 bytes | 5920 bytes |
| 6000 and 7000 bytes | 7104 bytes |
| more than 8192 bytes | whole pages, page aligned |

A request of 8192 bytes still gets a slot: the boot log of the debug kernel lists slot sizes up to 8192 and then says `MaxAlloc = 8192`. The list of sizes is the same in 53.89, 54.30 and 54.57 `[Live]`; it is complete in [Memory System Internals](memory_system_internals.md#buckets).

There is no header in front of a small block, so small allocations waste little memory. What they cost is time (see [Pools](#pools)).

**Never request zero bytes.** exec 54.30 and 54.57 test the size first and return NULL for every type `[Live]` `[RE]` 54.30. Code that treats NULL as "out of memory" then reports a false error. exec 53.89 has no such test. There a plain `MEMF_SHARED` request returned a valid pointer, but a request that goes to whole pages asks for 0 pages, and the kernel computes the index −1 into a cache table `[RE]` `kernel.debug` 53.89, 0x0105C7CC and 0x01055B24–0x01055B78. A test program with `MEMF_EXECUTABLE` and size 0 died in the kernel, and the guest did not recover `[Live]`, one run ([K10](../13_diagnostics/known_defects.md#k10-zero-bytes-of-executable-memory)). By the code the same path serves `AVT_Alignment` above 16. Test the size before the call.

The mapping happens at allocation time. After an allocation of 8 MiB, `AvailMem()` fell by 8,388,608 bytes at once, and touching the memory changed nothing more `[Live]`. 54.30 and 54.57 do the same. There is no overcommitment as on Linux: a pointer you received has memory behind it.

---

## The Tags That Matter

All tags are documented in `exec.doc/AllocVecTagList` `[AutoDoc]`; defaults in parentheses.

- **`AVT_ClearWithValue`** (not cleared). The value is a **fill byte, not a boolean**. `AVT_ClearWithValue, 0` clears. `AVT_ClearWithValue, TRUE` fills the block with 0x01 `[Live]`. `AVT_Clear` is a second name for the same tag `[SDK]` `exec/exectags.h`, which invites exactly this mistake.
- **`AVT_Lock`** (FALSE for private, TRUE for shared and executable). A locked block is never paged out.
- **`AVT_Alignment`** (16). Alignment of the virtual address, a power of two. Any value above 16 moves the block out of the slab caches: even a small one then costs a whole page `[Live]` exec 53.89, 54.30 and 54.57.
- **`AVT_PhysicalAlignment`** (16) and **`AVT_Contiguous`** (FALSE). For hardware only, with the same cost of a page for a small block. A default 4 MiB block was physically contiguous too on an idle system `[Live]`; that was luck, not a guarantee.
- **`AVT_Wait`** (TRUE). With FALSE the call returns NULL instead of waiting. NULL then means "not now" rather than "out of memory".
- **`AVT_NoExpunge`** (FALSE). TRUE skips the low-memory handlers, for optional caches.

Release with `FreeVec()`, which accepts NULL.

---

## Pools

| Kind | Object | Best for | Weakness |
|---|---|---|---|
| Single blocks | `AllocVecTags()` | few or large blocks | a semaphore per call; the size is rounded up to the next slot |
| Item pool | `ASOT_ITEMPOOL` | many objects of one size | one size only |
| Memory pool | `ASOT_MEMPOOL` | many blocks of mixed size with a common end of life | fragments inside the pool |

An item pool is a slab allocator: it takes memory in batches and hands out slots of a fixed size. Optional hooks construct and destroy items, `ItemPoolGC()` returns empty batches to the system `[AutoDoc]` `exec.doc/ASOT_ITEMPOOL`. Freeing either pool frees everything in it.

Relative cost, 1000 operations on 64-byte blocks. **These are emulated timings** (QEMU, time base 25 MHz, debug kernel, one run) and only the ratios are of interest `[Live]`:

| Method | 1000 allocations | 1000 frees |
|---|---|---|
| `AllocVecTags(MEMF_SHARED)` / `FreeVec()` | 2.07 ms | 1.31 ms |
| `AllocVecTags(MEMF_PRIVATE)` / `FreeVec()` | 1.65 ms | 1.29 ms |
| `AllocVecPooled()` / `FreeVecPooled()` | 0.56 ms | 0.16 ms |
| `ItemPoolAlloc()` / `ItemPoolFree()` | 0.42 ms | 0.07 ms |

**Pools are not thread safe by default.** Set `ASOPOOL_Protected` or `ASOITEM_Protected` to TRUE when several tasks use the pool, or hold your own mutex. `Forbid()` is no substitute, because the pool may call the allocator, and the allocator may wait.

---

## Complete Example: A Buffer and an Item Pool

The program allocates a cleared buffer and a pool of list nodes, and releases both on one path. `IExec` comes from the startup code. The program was run on the emulated X5000 `[Live]`.

```c
#include <stdio.h>

#include <exec/exec.h>
#include <exec/exectags.h>
#include <proto/exec.h>

#define BUFFER_SIZE 65536
#define SAMPLES     1000

struct Sample
{
    struct MinNode node;
    uint32         value;
    uint32         square;
};

int main(void)
{
    struct MinList list;
    struct Sample *s;
    uint8 *buffer;
    APTR pool;
    uint32 i, sum = 0;
    int rc = 20;

    /* Shared: this buffer could be sent to a device or another task. */
    buffer = IExec->AllocVecTags(BUFFER_SIZE,
        AVT_Type,           MEMF_SHARED,
        AVT_ClearWithValue, 0,
        TAG_DONE);

    /* One task uses the pool, so it needs no protection. */
    pool = IExec->AllocSysObjectTags(ASOT_ITEMPOOL,
        ASOITEM_MFlags,     MEMF_PRIVATE,
        ASOITEM_ItemSize,   sizeof(struct Sample),
        ASOITEM_BatchItems, 128,
        TAG_DONE);

    if (buffer != NULL && pool != NULL) {
        IExec->NewList((struct List *)&list);

        for (i = 0; i < SAMPLES; i++) {
            s = IExec->ItemPoolAlloc(pool);
            if (s == NULL)
                break;
            s->value = i;
            s->square = i * i;
            IExec->AddTail((struct List *)&list, (struct Node *)&s->node);
        }

        while ((s = (struct Sample *)IExec->RemHead((struct List *)&list)) != NULL) {
            sum += s->value;
            IExec->ItemPoolFree(pool, s);
        }

        printf("buffer %p, first byte %u, type 0x%04lx\n", buffer,
               buffer[0], (unsigned long)IExec->TypeOfMem(buffer));
        printf("%lu items, sum %lu\n", (unsigned long)i, (unsigned long)sum);
        rc = 0;
    }

    if (pool != NULL)
        IExec->FreeSysObject(ASOT_ITEMPOOL, pool);
    IExec->FreeVec(buffer);
    return rc;
}
```

```text
buffer 0x54d12000, first byte 0, type 0x180f
1000 items, sum 499500
```

---

## The Old Calls

`AllocMem()`, `AllocVec()` and their flags still work, but the interface marks `AllocMem()`, `AllocVec()` and `FreeMem()` as deprecated `[SDK]` `interfaces/exec.h`. They accept the old flags and translate them. In exec 53.89, 54.30 and 54.57, `MEMF_ANY`, `MEMF_PUBLIC`, `MEMF_CHIP`, `MEMF_FAST`, `MEMF_VIRTUAL`, `MEMF_PRIVATE` and `MEMF_SHARED` all returned blocks from the same primary heap `[Live]`.

| 3.x source | OS 4 replacement |
|---|---|
| `AllocMem(n, MEMF_ANY)`, private to one task | `AVT_Type, MEMF_PRIVATE` |
| `AllocMem(n, MEMF_PUBLIC)`, messages, I/O buffers | `AVT_Type, MEMF_SHARED` |
| `... \| MEMF_CLEAR` | `AVT_ClearWithValue, 0` |
| `MEMF_CHIP` for bitmaps, sound | the owner allocates: `AllocBitMapTags()`, `AllocSysObjectTags()`; a plain buffer is `MEMF_SHARED` |
| `MEMF_LOCAL`, `MEMF_KICK`, `MEMF_24BITDMA` | no replacement; ignored since V51.34 `[AutoDoc]` |
| A structure from `AllocMem(sizeof(struct MsgPort))` | `AllocSysObjectTags(ASOT_PORT, ...)` |
| `CreatePool()` | `AllocSysObjectTags(ASOT_MEMPOOL, ...)` |

**`MEMF_CHIP`.** Since V51.34, a request for chip memory on machines without custom chips is treated as `MEMF_SHARED` `[AutoDoc]` `exec.doc/AllocMem`. On Classic Amigas it is real memory of the custom chips, and `AllocMem()` is the only way to get it: `AllocVecTags()` refuses the type there too `[Live]` (53.70); see [Chip Memory Is Real Here](../01_hardware/classic_powerpc.md#chip-memory-is-real-here). On the X5000, FE Update 1 still reports 2,097,120 bytes for `AvailMem(MEMF_CHIP)`. The answer comes from `C:SetPatch`, which replaces `AvailMem()` and reads the number from a 2 MiB memory header named "chip memory" `[Live]` `[RE]`. The number means nothing: `AllocMem(3 MiB, MEMF_CHIP)` succeeded and came from the primary heap `[Live]`. A program that checks `AvailMem(MEMF_CHIP)` before opening a window is checking a constant. With exec 54.30 and 54.57 the call returned the free memory of the heap, the same number as for `MEMF_ANY` `[Live]`. The reason is the script, not the kernel: the Startup-Sequence on the Final Edition disc calls `SetPatch` with `ADDCHIPRAM=2`, and the script in the FE Update 2 archive no longer does, except the one for Classic machines `[RE]`. `AvailMem()` then stays the kernel's own function `[Live]` 54.30 and 54.57. So a system that kept its old script should still report 2 MiB `[Inferred]`.

**`MEMF_PUBLIC`.** The autodoc says that such memory has equal physical and virtual addresses `[AutoDoc]` `exec.doc/AllocMem`. It does not: the two addresses of a public block differed in 53.89, 54.30 and 54.57 `[Live]`. Never hand a virtual address to hardware. The autodoc also demands `MEMF_PUBLIC` for memory used by interrupts, a type that `AllocVecTags()` rejects; the tag equivalent is a locked `MEMF_SHARED` block, which is the default `[Inferred]`.

### AvailMem()

On a machine with 2 GiB, `AvailMem()` returned 1,689,767,936 for `MEMF_ANY`, `MEMF_SHARED`, `MEMF_EXECUTABLE` and also for `MEMF_LARGEST`. `MEMF_TOTAL` gave 2,147,479,552, and `MEMF_PRIVATE` gave 0 `[Live]` exec 53.89; the relations are the same in 54.30 and 54.57. The value counts free pages. `MEMF_LARGEST` does not promise that one block of that size can be allocated: the autodoc limits it to physically addressed memory `[AutoDoc]`. Try the allocation instead of predicting it.

---

## Memory for Devices

Hardware needs physical addresses, and a virtual block may be scattered over physical memory. The sequence is `[AutoDoc]` `exec.doc/StartDMA`, `GetDMAList`, `EndDMA`:

1. `StartDMA()` pins the mapping, flushes the caches and returns the number of physical fragments. **Zero means failure**: abort the transfer and do not call `EndDMA()`.
2. Allocate that many entries with `ASOT_DMAENTRY` and fill them with `GetDMAList()`.
3. Program the device with the list.
4. Call `EndDMA()` with the same address, size and flags. After a successful `StartDMA()` this is required even if the transfer never started, for example because step 2 ran out of memory; add `DMAF_NoModify` to say that memory was not changed.

The 3.x pair `CachePreDMA()` / `CachePostDMA()` is replaced by these calls. Allocate the buffer as `MEMF_SHARED`. PCI devices are little-endian, structures in memory are big-endian.

---

## Pitfalls

### 1. "Any Memory Will Do"

```c fragment
/* Wrong: returns NULL in every case. */
p = IExec->AllocVecTags(size, AVT_Type, MEMF_ANY, TAG_DONE);
q = IExec->AllocVecTags(size, AVT_Type, MEMF_SHARED | MEMF_CLEAR, TAG_DONE);
```

```c fragment
/* Right. */
p = IExec->AllocVecTags(size, AVT_Type, MEMF_PRIVATE, TAG_DONE);
q = IExec->AllocVecTags(size, AVT_Type, MEMF_SHARED,
                        AVT_ClearWithValue, 0, TAG_DONE);
```

The debug kernel logs `Wrong memory type requested` `[RE]`. The release kernel's behavior was not tested.

### 2. "TRUE Means Cleared"

`AVT_ClearWithValue, TRUE` gives memory full of 0x01 bytes. Counters start at 16,843,009, pointers are 0x01010101, and the program works until somebody checks for NULL.

### 3. "It Runs from the Heap"

Code generated into a `MEMF_SHARED` block raises an instruction storage exception, because heap pages have no execute right `[Inferred]` from the page attributes above. Allocate `MEMF_EXECUTABLE`, write the code, then call `CacheClearE()` for the range, so that the instruction cache sees it.

### 4. "Allocate Under Forbid()"

```c fragment
/* Wrong: the allocation may wait, and the wait ends the Forbid(). */
IExec->Forbid();
node = IExec->AllocVecTags(sizeof(*node), AVT_Type, MEMF_SHARED, TAG_DONE);
IExec->AddTail(list, node);
IExec->Permit();
```

Allocate first, then lock the list with a mutex and insert. Interrupt code must not allocate at all: the autodoc forbids it for `AllocMem()` `[AutoDoc]` `exec.doc/AllocMem`, and `AllocVecTags()` can wait, which an interrupt cannot `[Inferred]`.

### 5. "Exit Frees It"

The system does not promise to release `AllocVecTags()` blocks when a program ends. For system objects there is an emergency tracking: with `ASO_NoTrack, FALSE`, exec frees the object when the task ends, and the autodoc presents this as a safety net only `[AutoDoc]` `exec.doc/AllocSysObject`.

### 6. "FreeVec() Twice"

A bad `FreeVec()` can stop more than your program. If the address lies in a memory area but its page is gone, exec 53.89 raises the alert while it holds the lock of the memory areas, and every task that allocates afterwards waits forever (x5000-emu, `docs/os4-defects.md`, defect D2) `[RE]`. A second `FreeVec()` of one block takes this path if the first one released its page `[Inferred]`; if the page is still there, the damage depends on who owns the slot by then. Neither case was tested with a double free. [Known Defects](../13_diagnostics/known_defects.md) has the details. Set the pointer to NULL after freeing; `FreeVec(NULL)` is harmless.

---

## What Linux Programmers Get Wrong

- There is no lazy allocation. Reserving a huge block "just in case" takes the memory from everybody.
- `MEMF_SHARED` is not `mmap(MAP_SHARED)`. It needs no name and no attach step: send the pointer in a message.
- Use-after-free is not local. The block may already belong to another program.

---

## Unknown or Not Tested

- Whether an unlocked block is ever paged out on this system: see [Virtual Memory and Pager](virtual_memory_pager.md).

---

## References

- SDK 54.25: `exec/memory.h`, `exec/exectags.h`, `interfaces/exec.h`
- SDK 54.25 autodocs: `exec.doc` (`AllocVecTagList`, `AllocMem`, `AvailMem`, `TypeOfMem`, `LockMem`, `AddMemHandler`, `ASOT_ITEMPOOL`, `ASOT_MEMPOOL`, `StartDMA`)
- x5000-emu, `docs/os4-defects.md` (defect D2), `docs/os4-internals.md` §2

## See Also

- [Memory System Internals](memory_system_internals.md)
- [ExecSG Overview](execsg_overview.md)
- [Virtual Memory and Pager](virtual_memory_pager.md)
- [Libraries and Interfaces](libraries_and_interfaces.md)
- [ELF Executables](../04_executables/elf_executables.md)
