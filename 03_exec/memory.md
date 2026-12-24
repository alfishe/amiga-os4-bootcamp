[← Home](../README.md) · [Exec](README.md)

# Memory — Why `MEMF_ANY` Always Fails

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE (exec 53.x); differences in 54.x are marked

`AVT_Type, MEMF_ANY` is the obvious way to ask for "any memory". On AmigaOS 4 the allocation fails, with gigabytes free. `AllocVecTags()` accepts exactly three types, `MEMF_SHARED`, `MEMF_PRIVATE` and `MEMF_EXECUTABLE`, and answers everything else with NULL, even a harmless-looking `MEMF_SHARED | MEMF_CLEAR`.[^types]

The flags kept their names and changed their meaning. On a 68k Amiga, a `MEMF_` flag described hardware: chip memory that the custom chips could reach, fast memory that they could not. The machines that OS 4 was made for have one kind of RAM behind a page table, so there is nothing left to choose. A flag now says **what you intend to do** with the block: share it, keep it to yourself, or execute it. Clearing and alignment have become tags of their own.

This is why the mechanical port is the dangerous one. `AllocMem(size, MEMF_ANY | MEMF_CLEAR)`, turned into `AllocVecTags()` with the same flags, compiles without a warning and fails every time.

---

## Three Types, Two Heaps

| `AVT_Type` | Meant for | Locked in RAM by default |
|---|---|---|
| `MEMF_SHARED` | messages, I/O buffers, public structures: visible to everybody at the same address | yes |
| `MEMF_PRIVATE` | your own data: "will not be visible to any other address space" | no |
| `MEMF_EXECUTABLE` | code; always starts on a page boundary | yes |

The middle column is the promise of the documentation. What the kernel does is simpler. Shared and private blocks come from the same heap with the same access rights; free a shared block, ask for a private one, and you may get the same address back. Only executable memory lives in an area of its own, where pages may be read, written and executed.[^heaps]

You might try to check this with `TypeOfMem()`, and it would mislead you. For any ordinary block it returns 0x180F, which reads as public, chip, fast, virtual, private and shared all at once. The function does not look at your block. It returns the attributes of the whole *area* around the address, a list of everything that area may serve.[^typeofmem] So `if (TypeOfMem(p) & MEMF_CHIP)` is true for memory that no custom chip will ever see. Two answers are still useful: zero means "not in a heap", and `MEMF_EXECUTABLE` tells the two heaps apart. Even that works in one direction only, because the code of the kernel returns 0x0010.

Always write the type. The autodoc says that the default is `MEMF_PRIVATE`, the code of the kernel starts with `MEMF_SHARED`, and because both behave alike today, no test on a running system can tell you who is right.[^default]

### Why Private Memory Is Not Private

The type is used for two decisions only: which area to search, executable or not, and whether the block is locked by default. The documentation reserves the right to do more, and it warns that for system objects it is "generally dangerous to request MEMF_PRIVATE".[^private] Treat private memory as if other tasks could not see it, and your program will survive a kernel that enforces the rule.

---

## From Request to Address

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

*The way back from the handlers to the search is a loop: exec tries again as long as something was freed.*[^path]

The first box after the request is the one to remember. The kernel guards its memory areas with a semaphore, so **an allocation can wait**, and waiting inside `Forbid()` lets other tasks run. Before the search the size is rounded up to a multiple of 16 bytes.

If memory is short, exec calls the handlers installed with `AddMemHandler()`. One of them, at priority 0, expunges unused libraries and devices. A handler of your own must not break the `Forbid()` under which it is called, so it cannot wait either. The kernel also holds the lock of the memory areas at that moment ([Memory System Internals](memory_system_internals.md#when-memory-runs-out)).[^handlers]

Small blocks come from slab caches, which hand out slots of fixed sizes; large ones are whole pages. You can make the slots visible: allocate a few hundred blocks of one size, sort the addresses, and look at the distances.[^slots]

| Request | Distance between neighbors |
|---|---|
| 1 and 16 bytes | 16 bytes |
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

A request of 8192 bytes is the largest that still gets a slot. All slot sizes are listed in [Memory System Internals](memory_system_internals.md#buckets). There is no header in front of a small block, so small allocations waste little memory. What they cost is time (see [Pools](#pools)).

Memory is mapped when you allocate it, not when you touch it. After an allocation of 8 MiB, `AvailMem()` falls by 8,388,608 bytes at once, and using the block changes nothing more.[^mapped] There is no overcommitment as on Linux: a pointer you received has memory behind it.

### Never Request Zero Bytes

exec 54.30 and 54.57 test the size first and return NULL for every type. Code that treats NULL as "out of memory" then reports a false error.

exec 53.89 has no such test, and there it gets worse. A plain `MEMF_SHARED` request returned a valid pointer, to a slot of 16 bytes. A request that goes to whole pages, however, asks for 0 pages, and the kernel computes the index −1 into a cache table. When we tried it with `MEMF_EXECUTABLE`, the program died in the kernel and the system did not recover ([K10](../13_diagnostics/known_defects.md#k10-zero-bytes-of-executable-memory)). By the code, `AVT_Alignment` above 16 takes the same path.[^zero] Test the size before the call.

---

## The Tags That Matter

Everything that is not a type has a tag of its own. The defaults stand in parentheses.[^tags]

- **`AVT_ClearWithValue`** (not cleared). The value is a **fill byte, not a boolean**. `AVT_ClearWithValue, 0` clears. `AVT_ClearWithValue, TRUE` fills the block with 0x01. `AVT_Clear` is a second name for the same tag, which invites exactly this mistake.
- **`AVT_Lock`** (FALSE for private, TRUE for shared and executable). A locked block is never paged out.
- **`AVT_Alignment`** (16). Alignment of the virtual address, a power of two. Any value above 16 moves the block out of the slab caches: even a small one then costs a whole page.
- **`AVT_PhysicalAlignment`** (16) and **`AVT_Contiguous`** (FALSE). For hardware only, with the same cost of a page for a small block. On an idle system a default block of 4 MiB was physically contiguous without the tag; that was luck, not a guarantee.
- **`AVT_Wait`** (TRUE). With FALSE the call returns NULL instead of waiting. NULL then means "not now" rather than "out of memory".
- **`AVT_NoExpunge`** (FALSE). TRUE skips the low-memory handlers, for optional caches.

Release with `FreeVec()`, which accepts NULL.

---

## Pools

`AllocVecTags()` takes the system's semaphore on every call and rounds the size up to the next slot. For few or large blocks that does not matter. A program that allocates thousands of small ones should fetch memory in batches and divide it itself, and exec has two objects that do this.

| Kind | Object | Best for | Weakness |
|---|---|---|---|
| Item pool | `ASOT_ITEMPOOL` | many objects of one size | one size only |
| Memory pool | `ASOT_MEMPOOL` | many blocks of mixed size with a common end of life | fragments inside the pool |

An item pool is a slab allocator: it takes memory in batches and hands out slots of a fixed size. Optional hooks construct and destroy items, and `ItemPoolGC()` returns empty batches to the system. Freeing either pool frees everything in it.

How much that saves, for 1000 operations on 64-byte blocks. These are timings from an emulator, so read the ratios and forget the milliseconds:[^cost]

| Method | 1000 allocations | 1000 frees |
|---|---|---|
| `AllocVecTags(MEMF_SHARED)` / `FreeVec()` | 2.07 ms | 1.31 ms |
| `AllocVecTags(MEMF_PRIVATE)` / `FreeVec()` | 1.65 ms | 1.29 ms |
| `AllocVecPooled()` / `FreeVecPooled()` | 0.56 ms | 0.16 ms |
| `ItemPoolAlloc()` / `ItemPoolFree()` | 0.42 ms | 0.07 ms |

**Pools are not thread safe by default.** Set `ASOPOOL_Protected` or `ASOITEM_Protected` to TRUE when several tasks use the pool, or hold your own mutex. `Forbid()` is no substitute, because the pool may call the allocator, and the allocator may wait.

---

## Complete Example: A Buffer and an Item Pool

The program allocates a cleared buffer and a pool of list nodes, and releases both on one path. `IExec` comes from the startup code. The output below is from the emulated X5000.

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

`AllocMem()`, `AllocVec()` and their flags still work, although the interface marks `AllocMem()`, `AllocVec()` and `FreeMem()` as deprecated. They accept the old flags and translate them, and the translation is short: `MEMF_ANY`, `MEMF_PUBLIC`, `MEMF_CHIP`, `MEMF_FAST`, `MEMF_VIRTUAL`, `MEMF_PRIVATE` and `MEMF_SHARED` all return blocks from the same primary heap.[^old]

| 3.x source | OS 4 replacement |
|---|---|
| `AllocMem(n, MEMF_ANY)`, private to one task | `AVT_Type, MEMF_PRIVATE` |
| `AllocMem(n, MEMF_PUBLIC)`, messages, I/O buffers | `AVT_Type, MEMF_SHARED` |
| `... \| MEMF_CLEAR` | `AVT_ClearWithValue, 0` |
| `MEMF_CHIP` for bitmaps, sound | the owner allocates: `AllocBitMapTags()`, `AllocSysObjectTags()`; a plain buffer is `MEMF_SHARED` |
| `MEMF_LOCAL`, `MEMF_KICK`, `MEMF_24BITDMA` | no replacement; ignored since V51.34 |
| A structure from `AllocMem(sizeof(struct MsgPort))` | `AllocSysObjectTags(ASOT_PORT, ...)` |
| `CreatePool()` | `AllocSysObjectTags(ASOT_MEMPOOL, ...)` |

### Chip Memory on a Machine Without Chips

On a Classic Amiga, `MEMF_CHIP` is real memory of the custom chips, and `AllocMem()` is the only way to get it, because `AllocVecTags()` refuses the type there too; see [Chip Memory Is Real Here](../01_hardware/classic_hardware_access.md#chip-memory-is-real-here). Everywhere else, since V51.34, a request for chip memory is treated as `MEMF_SHARED`.

An X5000 with FE Update 1 nevertheless reports 2,097,120 bytes for `AvailMem(MEMF_CHIP)`. The number is made up. `C:SetPatch` replaces `AvailMem()` and reads the answer from a 2 MiB memory header named "chip memory", while `AllocMem(3 MiB, MEMF_CHIP)` succeeds and comes from the primary heap. A program that checks `AvailMem(MEMF_CHIP)` before opening a window is checking a constant.

With exec 54.30 and 54.57 the call returned the free memory of the heap, the same number as for `MEMF_ANY`. The reason is a script, not the kernel. The Startup-Sequence on the Final Edition disc calls `SetPatch` with `ADDCHIPRAM=2`; the script in the FE Update 2 archive no longer does, except the one for Classic machines, and `AvailMem()` stays the kernel's own function. A system that kept its old script should therefore still report 2 MiB, though we have not seen one.[^chip]

### Public Memory Is Not Physical Memory

The autodoc of `AllocMem()` says that `MEMF_PUBLIC` memory has equal physical and virtual addresses. It does not: the two addresses of a public block differed in every version we tried. Never hand a virtual address to hardware.

The autodoc also demands `MEMF_PUBLIC` for memory used by interrupts, a type that `AllocVecTags()` rejects. The equivalent, as we read it, is a locked `MEMF_SHARED` block, which is the default.[^public]

### AvailMem() Counts Pages

On a machine with 2 GiB, `AvailMem()` returned 1,689,767,936 for `MEMF_ANY`, `MEMF_SHARED`, `MEMF_EXECUTABLE` and also for `MEMF_LARGEST`. `MEMF_TOTAL` gave 2,147,479,552, and `MEMF_PRIVATE` gave 0.[^avail] The value counts free pages. `MEMF_LARGEST` does not promise that one block of that size can be allocated: the autodoc limits it to physically addressed memory. Try the allocation instead of predicting it.

---

## Memory for Devices

Hardware needs physical addresses, and a virtual block may be scattered over physical memory. Allocate the buffer as `MEMF_SHARED` and ask exec for the pieces. These calls replace the 3.x pair `CachePreDMA()` / `CachePostDMA()`:[^dma]

1. `StartDMA()` pins the mapping, flushes the caches and returns the number of physical fragments. **Zero means failure**: abort the transfer and do not call `EndDMA()`.
2. Allocate that many entries with `ASOT_DMAENTRY` and fill them with `GetDMAList()`.
3. Program the device with the list.
4. Call `EndDMA()` with the same address, size and flags. After a successful `StartDMA()` this is required even if the transfer never started, for example because step 2 ran out of memory; add `DMAF_NoModify` to say that memory was not changed.

PCI devices are little-endian, structures in memory are big-endian.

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

The debug kernel logs `Wrong memory type requested`. Whether the release kernel says anything was not tested.

### 2. "TRUE Means Cleared"

`AVT_ClearWithValue, TRUE` gives memory full of 0x01 bytes. Counters start at 16,843,009, pointers are 0x01010101, and the program works until somebody checks for NULL.

### 3. "It Runs from the Heap"

Heap pages have no execute right, so code generated into a `MEMF_SHARED` block must end in an instruction storage exception. Allocate `MEMF_EXECUTABLE`, write the code, then call `CacheClearE()` for the range, so that the instruction cache sees it.

### 4. "Allocate Under Forbid()"

```c fragment
/* Wrong: the allocation may wait, and the wait ends the Forbid(). */
IExec->Forbid();
node = IExec->AllocVecTags(sizeof(*node), AVT_Type, MEMF_SHARED, TAG_DONE);
IExec->AddTail(list, node);
IExec->Permit();
```

Allocate first, then lock the list with a mutex and insert. Interrupt code must not allocate at all: the autodoc forbids it for `AllocMem()`, and `AllocVecTags()` can wait, which an interrupt cannot.

### 5. "Exit Frees It"

The system does not promise to release `AllocVecTags()` blocks when a program ends. For system objects there is an emergency tracking: with `ASO_NoTrack, FALSE`, exec frees the object when the task ends, and the autodoc presents this as a safety net only.

### 6. "FreeVec() Twice"

A bad `FreeVec()` can stop more than your program. If the address lies in a memory area but its page is gone, exec 53.89 raises the alert while it holds the lock of the memory areas, and every task that allocates afterwards waits forever.

We have not tested a double free, but by the code it takes this path if the first `FreeVec()` released the page; if the page is still there, the damage depends on who owns the slot by then.[^pitfalls] Set the pointer to NULL after freeing, because `FreeVec(NULL)` is harmless. [Known Defects](../13_diagnostics/known_defects.md) has the details.

---

## What Linux Programmers Get Wrong

There is no lazy allocation. Reserving a huge block "just in case" takes the memory from everybody. Whether an unlocked block is ever paged out is another matter: see [Virtual Memory and Pager](virtual_memory_pager.md).

`MEMF_SHARED` is not `mmap(MAP_SHARED)`. It needs no name and no attach step: send the pointer in a message. For the same reason a use-after-free does not stay local. The block may already belong to another program.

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

[^types]: `exec.doc/AllocVecTagList`, and tried on exec 53.89, 54.30 and 54.57 with `MEMF_ANY`, `MEMF_PUBLIC`, `MEMF_FAST`, `MEMF_VIRTUAL` and `MEMF_CHIP`: NULL each time.
[^heaps]: Purposes from `exec.doc/AllocVecTagList`. Measured on the emulated X5000 with 2 GiB, one 64 KiB block each, exec 53.89: shared and private both at 0x58745000 with page attributes 0x080 (read/write), executable at 0x7F6EA000 with 0x280 (read/write/execute). The addresses vary; types and attributes are the same in 54.30 and 54.57.
[^typeofmem]: 0x180F is `MEMF_PUBLIC | MEMF_CHIP | MEMF_FAST | MEMF_VIRTUAL | MEMF_PRIVATE | MEMF_SHARED`; an executable block returns 0x1810. Values measured on exec 53.89, 54.30 and 54.57, the reason read in the disassembly of `kernel.debug` 53.89.
[^default]: The code of 53.89, 54.30 and 54.57 loads 0x1000, `MEMF_SHARED`, before it reads the tags (stock kernel 54.57: 0x0103906C).
[^private]: Disassembly of exec 53.89; the warning stands in `exec.doc/AllocSysObject`.
[^path]: `AllocVecTagList()` in the disassembly of `kernel.debug` 53.89.
[^handlers]: `exec.doc/AddMemHandler`; that the lock is held was read in the disassembly of exec 54.30. Rounding: `MEM_BLOCKSIZE` in `exec/memory.h`. The autodoc mentions the wait under `AVT_Wait`.
[^slots]: 500 to 4000 blocks per size on the emulated X5000; the slot sizes are the same in exec 53.89, 54.30 and 54.57. The boot log of the debug kernel lists slot sizes up to 8192 and then says `MaxAlloc = 8192`. Slab caches: x5000-emu, `docs/os4-internals.md` §2.
[^mapped]: Measured on exec 53.89, 54.30 and 54.57.
[^zero]: Tried on the emulated X5000: every type with exec 54.30 and 54.57, `MEMF_SHARED` and, in one run, `MEMF_EXECUTABLE` with 53.89. The index: disassembly of `kernel.debug` 53.89, 0x0105C7CC and 0x01055B24–0x01055B78; the test of the size: disassembly of 54.30.
[^tags]: `exec.doc/AllocVecTagList`, `exec/exectags.h`. The fill byte, the cost of a page (exec 53.89, 54.30 and 54.57) and the contiguous block were measured on the emulated X5000.
[^cost]: QEMU with a time base of 25 MHz, debug kernel, one run. The behavior of item pools: `exec.doc/ASOT_ITEMPOOL`.
[^old]: Deprecation: `interfaces/exec.h`. Flags without effect: `exec.doc/AllocMem`. All seven flags tried on exec 53.89, 54.30 and 54.57 on the emulated X5000.
[^chip]: `exec.doc/AllocMem` for the rule since V51.34; Classic tried with exec 53.70. The memory header was found in the disassembly of `C:SetPatch` and in the running system with exec 53.89, the arguments in the scripts of the disc and of the update archive. The last sentence is our conclusion.
[^public]: `exec.doc/AllocMem` against both addresses of a public block on exec 53.89, 54.30 and 54.57.
[^avail]: exec 53.89, emulated X5000; the relations are the same in 54.30 and 54.57. The limit of `MEMF_LARGEST`: `exec.doc/AvailMem`.
[^dma]: `exec.doc/StartDMA`, `GetDMAList` and `EndDMA`.
[^pitfalls]: The log text and the alert under the lock were read in the disassembly of exec 53.89; the second is defect D2 in x5000-emu, `docs/os4-defects.md`. The exception in pitfall 3 and the wait in an interrupt are conclusions from the page attributes and from the semaphore above; `exec.doc/AllocMem` has the rule for interrupts, `exec.doc/AllocSysObject` the tracking.
