[← Home](../README.md) · [PowerPC](README.md)

# Memory Management Unit — Hash Tables, Software TLBs, the X5000

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE on all PowerPC models; details of single kernels are from exec 54.57 unless the text says otherwise

## Overview

The memory management unit (MMU) is the part of the processor that translates addresses. A program works with *virtual* addresses; the MMU turns each of them into the *physical* address of a place in RAM or of a device, one page of 4 KiB at a time, and checks whether the access is allowed. It makes a NULL pointer crash instead of doing silent damage, it protects program code from being overwritten, and it lets the pager move memory to disk.

An application needs none of this in daily life: memory from `AllocVecTags()` is mapped and ready. This article is for those who write drivers, generate machine code, tune memory access or read crash reports. What the system builds on top of the MMU, such as memory areas, extended memory and paging, is in [Virtual Memory](../03_exec/virtual_memory_pager.md); read that first if you only want to use it.

The machines that run OS 4 contain three different kinds of MMU, and the kernel hides them behind one model: one address space for all programs, pages of 4 KiB, a few attributes. The model leaves out what only one kind can do, and that has consequences you can meet.

The best known one is the right to execute. Write two instructions into a block of `MEMF_SHARED`, jump there, and the program dies with vector 0x400, the exception for a forbidden instruction fetch. The same two instructions in a block of `MEMF_EXECUTABLE` run. You would expect a bit in the page table to make the difference, but on an AmigaOne with a G4 there is no such bit: its processor can forbid execution only for a whole segment of 256 MiB. So ExecSG keeps program code in an address range of its own. The kernels of *all* machines judge the right to execute by the upper four bits of the address, even on the X5000, whose processor could decide it for each page.[^heapexec]

First come the calls, then the three kinds, then the X5000 in detail. PowerPC manuals count bits from the most significant end; here all bits are written as hexadecimal masks, `1<<n`.

---

## Basic Use

The question "how is this address mapped?" is answered by the `mmu` interface of exec, in supervisor mode:

```c fragment
APTR old = IExec->SuperState();
uint32 attrs = IMMU->GetMemoryAttrs(address, 0);

if (old != NULL)
    IExec->UserState(old);
if (attrs & MEMATTRF_NOT_MAPPED)
    printf("nothing at this address\n");
```

It is an excerpt; how to obtain `IMMU` is shown in the [complete example](#complete-example-attributes-of-your-own-memory).

### Which Function for Which Purpose

| Purpose | Use | Not |
|---|---|---|
| Memory for generated code | `AllocVecTags()` with `MEMF_EXECUTABLE` | `SetMemoryAttrs()` on a heap block |
| Physical addresses for a device | `StartDMA()`, `GetDMAList()` | `GetPhysicalAddress()` for the first byte only |
| Access to a card | `GetResourceRange()`; the mapping exists | `MapMemory()` |
| More memory than the address space holds | extended memory objects | – |
| Find out whether an address is valid | `GetMemoryAttrs()` for a single address, with a [limit](#complete-example-attributes-of-your-own-memory): it reports the page table only | scanning a range with it; it disables interrupts for each call. A trap handler that skips instructions |
| Write-combining for a private purpose | not offered | – |

---

## Three Kinds of MMU

Every one of these processors keeps recent translations in a small table, the TLB (translation lookaside buffer). They differ in what happens when the TLB has no entry. Either the processor searches a page table in memory by itself, and then the architecture dictates what the table looks like; or it raises an exception and leaves the search to software, and then the table can have any form.[^kinds]

| | Hash table, 32 bits | Hash table, 64 bits | Software TLB (Book E) |
|---|---|---|---|
| Cores | 603e, 604e, 750, 74xx | PA6T | 440EP, 440EPx, 460EX, e500v2, e5500 |
| Machines | Classic, AmigaOne G3/G4, Pegasos II | X1000 | Sam440, Sam460, A1222, X5000 |
| On a TLB miss | the processor searches the table; the 603e raises an exception | the processor searches the table | exception, software writes the entry |
| Format of the table | fixed by the architecture | fixed by the architecture | free |
| Large blocks | BAT registers (block address translation) | the kernel uses none | TLB entries of variable size |
| Segments | 16 segment registers | segment lookaside buffer (SLB) | none |
| Execute right, as the kernel uses it | per segment | per segment | the processor has one per page, separate for user and supervisor; the kernel sets it by segment |
| MMU can be switched off | yes | yes | no; two address spaces instead |

Sizes of the TLBs are in [Cores Compared](cores_compared.md#address-translation). If you have a kernel file and want to know which kind it was built for, count its privileged instructions:[^count]

| Kernel | `mtsdr1` (hash table base) | Segment registers | `tlbld`, `tlbli` | SLB instructions | `tlbwe` |
|---|---|---|---|---|---|
| A1, Pegasos II | 1 | yes | – | – | – |
| Classic | 1 | yes | yes | – | – |
| X1000 | 1 | – | – | yes | – |
| Sam440, Sam460 | – | – | – | – | 33 and 30 |
| X5000 | – | – | – | – | 5 (53.89: 4) |

The A1222 kernel was not available. Its core has the same kind of MMU as the X5000, with TLB0 and TLB1.

---

## From a Load Instruction to the Pager

This is the way of one access on the X5000. It has two TLBs, [TLB0 and TLB1](#two-tlbs), and its miss handler looks into a simple table at 0x01000000:

```mermaid
flowchart TD
    A["load from address A"] --> B{"L1 TLB, TLB0 or TLB1 hit?"}
    B -->|yes| R{"right allowed?"}
    R -->|yes| OK["access"]
    R -->|no| DSI["vector 0x300, data storage exception"]
    B -->|no| H["miss handler: entry at 0x01000000 + (A >> 12) * 8"]
    H --> V{"invalid bit set?"}
    V -->|no| W["tlbwe, rfi, repeat the load"]
    W --> B
    V -->|yes| DSI
    DSI --> F{"does a memory area with a fault handler contain A?"}
    F -->|"yes: page delayed or paged out"| P["get a page, read it from disk, enter it in the table"]
    P --> A
    F -->|no| G["trap handler of the task, else Grim Reaper"]
```

The handler cannot tell "never mapped" from "paged out", because both have the invalid bit. The decision is made above, by the memory area. A page can also have a physical address in the table and still be inaccessible, for example the guard page of a stack: its entry keeps word 0 and has the invalid bit, `0x1` of word 1, set. The miss handler then jumps to 0x300 as for a page that was never mapped. The combinations found in the table, listed in [Virtual Memory](../03_exec/virtual_memory_pager.md#the-page-table), include no valid entry without rights. Our conclusion: on the X5000 an inaccessible page arrives through the miss handler, not as a storage exception that the hardware raises on its own.

The path is the same on the other machines; what changes is who does each step:[^walk]

| Step | A1, Pegasos II, Classic 604e | Classic 603e | X1000 | Sam440, Sam460 | X5000 |
|---|---|---|---|---|---|
| Search | hardware, hash | handler, hash | hardware, hash | handler, hash | handler, index |
| Entries looked at, worst case | 16 | 16 | 16 | 16 | 1 |
| Choice of the TLB entry to replace | hardware | handler, bit from the saved state | hardware | counter | hint of the hardware |
| Not found | 0x300, 0x400 | jump to 0x300, 0x400 | 0x300, 0x400 | jump to 0x300, 0x400 | jump to 0x300, 0x400 |

---

## Attributes and Rights

The names in `exec/memory.h` and the bits in the tables have the same order of letters, W I M G, and the opposite order of bits: what the API calls 0x1 is the highest of the four in the hardware.

| Attribute | `exec/memory.h` | Hash PTE, word 1 | X5000 table, word 1 |
|---|---|---|---|
| W, write-through | `MEMATTRF_WRITETHROUGH` 0x1 | 0x40 | 0x10 |
| I, caching-inhibited | `MEMATTRF_CACHEINHIBIT` 0x2 | 0x20 | 0x08 |
| M, coherent | `MEMATTRF_COHERENT` 0x4 | 0x10 | 0x04 |
| G, guarded | `MEMATTRF_GUARDED` 0x8 | 0x08 | 0x02 |

W and I together are not supported by the architecture.

The access rights show their origin. The four combinations are those of the hash table. Book E could do more, for example execute-only pages, but the API has no names for them:[^attrs]

| `exec/memory.h` | Supervisor | User | Hash PTE | X5000 rights |
|---|---|---|---|---|
| `MEMATTRF_SUPER_RW` | read, write | – | 0 | 0x05 |
| `MEMATTRF_SUPER_RW_USER_RO` | read, write | read | 1 | 0x07 |
| `MEMATTRF_SUPER_RW_USER_RW` | read, write | read, write | 2 | 0x0F |
| `MEMATTRF_SUPER_RO_USER_RO` | read | read | 3 | 0x03 |

In the executable segment 0x30 is added on the X5000.

### Executable or Not: One Segment

On the hash table machines all segment registers are written with the *no execute* bit (0x10000000), except the one of the executable segment; on Classic the last segment is excepted too. The X1000 kernel does the same with the entries of its SLB. It leaves two segments executable, the executable range and the segment of the kernel, because it has no BATs.[^noexec]

On machines with a software TLB nothing forces this rule, and the kernels follow it anyway. The function that fills a page table entry compares the upper four bits of the address with those of the executable range, and adds the execute rights only if they are equal. On the X5000:

```asm
/* X5000 kernel 54.57, 0x01008270, shortened */
        lwz     r9,27516(r9)        /* start of the executable range   */
        xor     r9,r9,r3            /* compare with the address        */
        clrrwi  r9,r9,28            /* only the segment number counts  */
        ...
        cmpwi   cr7,r9,0
        bne     cr7,1f
        ori     r10,r10,48          /* 0x30: execute, user and super   */
1:
```

**The attribute `MEMATTRF_EXECUTE` does not take part in the decision.** So `SetMemoryAttrs()` cannot make a heap page executable. On all four systems where we tried it, the call left the attributes at 0x80, and the jump still raised vector 0x400. Jumps into `MEMF_PRIVATE` memory, the stack and the data section end the same way. Allocate with `MEMF_EXECUTABLE`; the memory then comes from the executable range, 0x70000000–0x7FFFFFFF on the X5000.[^setattrs]

---

## Complete Example: Attributes of Your Own Memory

Both calls need supervisor mode, so they stand between `SuperState()` and `UserState()`, with no `printf()` in between. The interface is obtained by hand; `IMMU` is not `static`, because `proto/exec.h` declares it.

```c
#include <exec/exec.h>
#include <exec/memory.h>
#include <proto/exec.h>
#include <interfaces/exec.h>
#include <stdio.h>

struct MMUIFace *IMMU;      /* declared extern by proto/exec.h */

static void Show(const char *name, APTR address)
{
    uint32 attrs;
    APTR   phys = NULL;
    APTR   oldstack;

    oldstack = IExec->SuperState();        /* both calls need supervisor mode */
    attrs = IMMU->GetMemoryAttrs(address, 0);
    if (attrs != 0 && !(attrs & MEMATTRF_NOT_MAPPED))
        phys = IMMU->GetPhysicalAddress(address);
    if (oldstack != NULL)
        IExec->UserState(oldstack);

    if (attrs & MEMATTRF_NOT_MAPPED)
    {
        printf("%-10s %p not mapped\n", name, address);
        return;
    }
    printf("%-10s %p -> %p  %c%c%c%c %s%s\n", name, address, phys,
        (attrs & MEMATTRF_WRITETHROUGH) ? 'W' : '-',
        (attrs & MEMATTRF_CACHEINHIBIT) ? 'I' : '-',
        (attrs & MEMATTRF_COHERENT)     ? 'M' : '-',
        (attrs & MEMATTRF_GUARDED)      ? 'G' : '-',
        (attrs & MEMATTRF_RW_MASK) == MEMATTRF_READ_ONLY  ? "read-only"  :
        (attrs & MEMATTRF_RW_MASK) == MEMATTRF_READ_WRITE ? "read/write" :
        "restricted",
        (attrs & MEMATTRF_EXECUTE) ? ", execute" : "");
}

static const char constant[] = "read-only data";

int main(void)
{
    uint32 local = 0;
    APTR   heap;

    IMMU = (struct MMUIFace *)IExec->GetInterface(
        (struct Library *)SysBase, "mmu", 1, NULL);
    if (IMMU == NULL)
        return 20;

    heap = IExec->AllocVecTags(4096, AVT_Type, MEMF_SHARED,
        AVT_ClearWithValue, 0, TAG_END);
    if (heap != NULL)
    {
        Show("heap", heap);
        Show("stack", &local);
        Show("code", (APTR)main);
        Show("constant", (APTR)constant);
        Show("exec code", (APTR)IExec->Forbid);
        Show("page 0", NULL);
        IExec->FreeVec(heap);
    }
    IExec->DropInterface((struct Interface *)IMMU);
    return 0;
}
```

On the emulated X5000 the program prints:[^example]

```text
heap       0x6d641000 -> 0x407b000  ---- read/write
stack      0x6ad3bcf0 -> 0x73f0cf0  ---- read/write
code       0x7ffb36c4 -> 0x72976c4  ---- read-only, execute
constant   0x6ac1a0d8 -> 0x73f60d8  ---- read-only
exec code  0x1844000 -> 0x1844000  ---- read-only
page 0     0x0 not mapped
```

Only the address in 0x70000000–0x7FFFFFFF is executable, as the segment rule demands. But look at the line `exec code`: the code of exec is reported as not executable, and it runs. The call reads the page table, and the real translation is in TLB1. **`GetMemoryAttrs()` reports the table, not the processor.** The other machines answer differently for the same address, "read-only, execute" on the Pegasos II and Classic, "not mapped" on the Sam460ex, whose kernel is covered by fixed TLB entries.

None of these pages has the M bit, on any of the four machines. What that means for DMA is in [Caches and DMA](caches_and_dma.md).

---

## Hash Table Machines

### Page Table and Groups

A page table entry (PTE) has 8 bytes. Its place follows from a hash of segment identifier and page number. A group holds 8 entries, and a second hash gives a second group, so there are 16 places where a translation may be.

```mermaid
flowchart TD
    A["Effective address"] --> B{"Does a BAT register<br/>cover it?"}
    B -->|"yes"| BA["Block translation,<br/>no table, no segment rule"]
    B -->|"no"| S["Upper 4 bits: one of 16 segment registers<br/>gives the segment identifier<br/>and the no-execute bit"]
    S --> T{"Translation<br/>in the TLB?"}
    T -->|"yes"| OK["Access"]
    T -->|"no"| H["Hash of segment identifier<br/>and page number"]
    H --> P1{"Primary group:<br/>one of 8 entries fits?"}
    P1 -->|"no"| P2{"Second hash, secondary group:<br/>one of 8 entries fits?"}
    P1 -->|"yes"| L["Load the TLB"]
    P2 -->|"yes"| L
    L --> OK
    P2 -->|"no"| X["Vector 0x300 or 0x400:<br/>memory area, pager,<br/>trap handler or crash report"]
```

*The search from the hash to the loaded TLB is done by the hardware of the 604e, the 750 and the 74xx. On the 603e, and on the Sam boards with their [software copy of this design](#sam440-and-sam460-a-hash-table-searched-by-software), an exception handler of the kernel walks the same path.*

On A1 and Pegasos II the table starts at 0x01000000 and ends below the kernel. On Classic it occupies the 8 MiB directly below the kernel, enough for 1,048,576 entries. The 16 segment registers get different identifiers at a constant distance, 801 on the A1 and 291 on Classic, and are written once. There is one address space, so no task switch changes them.[^hash]

The kernel inserts a page into the first free entry of the primary group, then of the secondary group. If all 16 are in use, the function fails, and the debug kernel reports `Out of page table entries`. It does **not** replace an old entry. Because the processor may search at the same moment, the entry is written in a fixed order: second word, `eieio`, first word with the valid bit, `sync`.

The 603e is the exception among these machines, because it does not search by itself. The Classic kernel therefore contains three more exception handlers, which search with the hash address that the 603e computes and load the TLB with `tlbld` and `tlbli`. One kernel serves both the 603e and the 604e.[^603e]

### BATs

A BAT register pair maps a block of 128 KiB to 256 MiB without any table. The A1 kernel maps its own code with instruction BATs. We conclude that this also frees it from the [segment rule](#executable-or-not-one-segment): BATs are not subject to it, so the kernel can execute in segment 0.[^bat]

---

## Sam440 and Sam460: a Hash Table Searched by Software

The 440 family has one TLB with 64 entries, and the processor knows no table format. The authors of the kernel could have invented one. They kept the hash table of the older machines, with the same hash function, 8 entries per group and two groups, and search it in the exception handler:[^sam]

1. Hash the page number with the identifier of the segment.
2. Compare up to 8 entries of the primary group, then up to 8 of the secondary group.
3. If the entry is found, write the three words of the TLB entry with `tlbwe`, note in the PTE that the page was used, and advance a counter that chooses the next victim.
4. If not, jump to the ordinary handler at vector 0x300 (data) or 0x400 (instructions).

The counter runs from 0 to a limit and starts again. Above the limit are fixed entries for the kernel, the page table and the devices on the chip. Replacement is thus round-robin, and a fixed entry is never displaced.

---

## The X5000 in Depth

### Two TLBs

The X5000 divides the work. A small table, TLB1, holds large blocks that are mapped once and stay. A larger one, TLB0, holds single pages and is refilled all the time:[^twotlbs]

| | TLB0 | TLB1 |
|---|---|---|
| Entries | 512, 4 ways | 64, fully associative |
| Page sizes | 4 KiB | 4 KiB to 4 GiB in 11 steps |
| Used by ExecSG for | everything in the page table | kernel, page table, registers of the chip |
| Filled | on demand, by the miss handler | once at start |
| Survives an invalidation | no | yes, with the IPROT bit |

In front of them the core keeps two small first-level TLBs for each of instructions and data, with 64 entries for the pages of TLB0 and 8 for entries of TLB1, whatever their size. The hardware fills them from the two big ones, and software does not see them.

```mermaid
flowchart TD
    K["Kernel at start"] -->|"writes once"| T1
    subgraph CORE["e5500 core"]
        L1["First-level TLBs for instructions and for data:<br/>64 entries for pages of TLB0, 8 for entries of TLB1"]
        T1["TLB1: 64 entries,<br/>4 KiB to 4 GiB"]
        T0["TLB0: 512 entries, 4 ways,<br/>4 KiB pages"]
        L1 -->|"miss: hardware asks"| T1
        L1 -->|"miss: hardware asks"| T0
    end
    T0 -->|"miss: exception"| MH["Miss handler of the kernel,<br/>33 instructions"]
    MH -->|"tlbwe"| T0
    MH -->|"reads one entry"| PT["Page table at 0x01000000:<br/>2^20 entries of 8 bytes"]
    MF["Functions that map, change<br/>or unmap a page"] -->|"write the entry"| PT
    MF -->|"tlbivax"| T0
```

*Software writes only at three places: the miss handler into TLB0, the start-up code into TLB1, and the mapping functions into the page table. The sections below take them in this order.*

TLB0 covers 512 × 4 KiB = **2 MiB**. A program that jumps around in more memory than this causes an exception for many accesses, even if the data is in the cache. OS 4 offers no large pages to programs; `exec/exectags.h` has no tag for it. Data that is used together belongs together, on few pages.

### TLB1: What Is Mapped for Good

The kernel fills TLB1 at start:[^tlb1]

| Range | Size of the entries | Rights | Attributes |
|---|---|---|---|
| 0xFE000000, registers of the chip | 16 MiB | supervisor and user read, write | caching-inhibited, guarded |
| 0x01000000, page table | 2 × 4 MiB | supervisor read, write; user nothing in 53.89 and 54.30, **read in 54.57** | none |
| 0x01800000, code of the Kickstart | 2 × 4 MiB | read, execute | none |
| 0x02000000, constants and data of the Kickstart | 1 MiB down to 64 KiB | read, write | none |
| 0x00000000 and 0x40000000, in address space 0 | 2 × 1 GiB | all | none |

A crash report of the debug kernels prints the table as the processor holds it. This one is from 54.57; the sizes are the size field of the entry, 4 to the power of the number in KiB, and the last column gives the rights as six bits, execute, write and read, each for user and supervisor:[^tlb1dump]

```text
TLB1 (64 entries):
 * [ 53]: size=7 tid = 0 TS = 1 epn=0xFE000000 rpn=0x0000000F_FE000000 WIMG=0x5 XXWWRR=0xF protected
 * [ 54]: size=6 tid = 0 TS = 1 epn=0x01000000 rpn=0x00000000_01000000 WIMG=0x0 XXWWRR=0x7 protected
 * [ 55]: size=6 tid = 0 TS = 1 epn=0x01400000 rpn=0x00000000_01400000 WIMG=0x0 XXWWRR=0x7 protected
 * [ 56]: size=6 tid = 0 TS = 1 epn=0x01800000 rpn=0x00000000_01800000 WIMG=0x0 XXWWRR=0x33 protected
 * [ 57]: size=6 tid = 0 TS = 1 epn=0x01C00000 rpn=0x00000000_01C00000 WIMG=0x0 XXWWRR=0x33 protected
 * [ 58]: size=6 tid = 0 TS = 1 epn=0x02000000 rpn=0x00000000_02000000 WIMG=0x0 XXWWRR=0xF protected
 * [ 59]: size=4 tid = 0 TS = 1 epn=0x02400000 rpn=0x00000000_02400000 WIMG=0x0 XXWWRR=0xF protected
 * [ 60]: size=4 tid = 0 TS = 1 epn=0x02440000 rpn=0x00000000_02440000 WIMG=0x0 XXWWRR=0xF protected
 * [ 61]: size=7 tid = 0 TS = 0 epn=0xFE000000 rpn=0x0000000F_FE000000 WIMG=0x5 XXWWRR=0xF protected
 * [ 62]: size=A tid = 0 TS = 0 epn=0x00000000 rpn=0x00000000_00000000 WIMG=0x0 XXWWRR=0x3F protected
 * [ 63]: size=A tid = 0 TS = 0 epn=0x40000000 rpn=0x00000000_40000000 WIMG=0x0 XXWWRR=0x3F protected
HAL_MaxTLB = 52, HAL_NextTLB = 0
```

`TS` is the address space, `tid` the process ID that an entry belongs to, where 0 means every process, and `protected` the IPROT bit. The kernel fills the table from the top: 63 to 61 for space 0, where the registers of the chip are mapped a second time, then downward for space 1. The number and size of the entries for the Kickstart data depend on the size of the debug or stock kernel and its modules; the same report of 54.30 has entries 51 to 60 for space 1, with three entries of 64 KiB at the end and rights `0x5` for the page table. The entries that the firmware had left are dropped: the kernel clears their valid and protection bits in a loop. Nothing in TLB1 covers the PCI windows or the heap. Those go through the page table and TLB0.

If TLB1 covers an address, there is no miss, and the page table is never asked. This is why the Kickstart constants can be written although the table says read-only, see [Address Map](../01_hardware/x5000/address_map.md).

The last row belongs to a peculiarity of Book E: the MMU is never off. The bits IS and DS of the machine state register select one of two address spaces, and every exception switches to space 0. ExecSG runs in space 1 and keeps in space 0 a plain 1:1 map of the first 2 GiB. The miss handler can therefore read the page table and its own instructions without causing a miss itself. See [Exceptions and Privilege](exceptions_and_privilege.md).

The second row changed with 54.57. Up to 54.30 a program that reads 0x01000000 gets a data storage exception, vector 0x300; by the new constant, reading should be allowed now, which was not tried. This read protection was never general. On the other emulated machines a program could read the page table, at 0x01000000 on the Pegasos II and Sam460ex and at 0x08000000 on Classic. A store raised an exception there.[^pteaccess]

### The Page Table and the Miss Handler

One flat array: 2^20 entries of 8 bytes at 0x01000000, one for each page of the 4 GiB. No hash and no search; the entry for an address is at `0x01000000 + (address >> 12) * 8`. The debug kernel still prints the names of the old design in its log (`g_htaborg`, `SR[0]` to `SR[15]`), but nothing uses them for translation. The layout is described in [Virtual Memory](../03_exec/virtual_memory_pager.md#the-page-table), and [Translating by Hand](../13_diagnostics/live_inspection.md#translating-by-hand) has a picture of the walk with the numbers of a real address.

The price is a fixed 8 MiB. The gain is a miss handler without a loop:

```asm
/* X5000 kernel 54.57, data TLB miss, from 0x0100433C; saving registers omitted */
        mfdear  r4                  /* address that missed                */
        clrrwi  r4,r4,12            /* its page                           */
        lis     r3,266
        lwz     r3,27580(r3)        /* start of the table                 */
        srwi    r4,r4,9             /* page number * 8                    */
        add     r3,r3,r4
        lwz     r4,4(r3)            /* word 1: attributes, address 35..32 */
        andi.   r5,r4,1
        bne     invalid             /* restore, continue at 0x300         */
        mfspr   r5,626              /* MAS2: page, set by the hardware    */
        rlwinm  r6,r4,0,27,30       /* W I M G                            */
        or      r5,r5,r6
        mtspr   626,r5
        rlwinm  r4,r4,4,27,31       /* upper address bits                 */
        mtspr   944,r4              /* MAS7                               */
        lwz     r4,0(r3)            /* word 0: address 31..12, rights     */
        mtspr   627,r4              /* MAS3                               */
        msync
        isync
        tlbwe
```

From the first saved register to `rfi` the handler has 33 instructions. The MMU assist registers (MAS) do part of the work: on a miss the processor itself fills in the page number, the page size, the address space and a proposal which of the four ways to replace, based on defaults in MAS4. The kernel sets MAS4 to 0x100, which selects TLB0 and 4 KiB pages. Replacement is therefore round-robin within a set.[^miss]

What the handler leaves to the hardware, register by register:[^masdefaults]

| Register | Set by the hardware on a miss | Written by the handler |
|---|---|---|
| MAS0 | TLB0, and the way to replace next | – |
| MAS1 | valid, 4 KiB, the address space of the access (1 for all tasks and for exec), and as process ID the content of the process ID register | – |
| MAS2 | the page of the address, and W, I, M, G from the defaults in MAS4, here 0 | the bits W, I, M, G from word 1 |
| MAS3 | zeros | word 0: physical page and rights |
| MAS7 | zeros | physical address bits 35 to 32 |
| MAS6 | address space and process ID for a later search | only before `tlbivax`: 1, which means space 1 and process ID 0; the e5500 ignores both there |

The kernel never writes the process ID register, so it runs with the value that it finds at start. That does no harm: on the e5500 `tlbivax` compares neither the process ID nor the address space, only the page. The handler for instruction misses at vector 0x1800 is the same code with one difference: it takes the address from SRR0 instead of DEAR. Both handlers stay in address space 0 from the first to the last instruction and keep the registers they need in SPRGs, not in memory. All special registers of the MMU code are listed in [Special Registers and Privileged Instructions of the X5000 Kernels](kernel_register_use.md#registers-of-the-mmu-at-run-time).

### Changing a Mapping

Mapping, changing attributes and unmapping are three short functions: write the entry, then invalidate. Unmapping only sets the invalid bit; the old address stays in the entry. The invalidation is a function with interrupts disabled:

```asm
/* 0x010042A0, shortened */
        msync                       /* the new entry is visible first     */
        ...
        tlbivax 0,r3                /* drop the page from TLB0            */
        msync
        tlbsync
        msync
        isync
```

`tlbivax` is a broadcast. It reaches the TLBs of all cores in the coherence domain. For a second core that alone would not be enough: the manual allows only one `tlbsync` at a time in the whole system, because a second one can hang the processors, and asks for a lock around the sequence. This function only disables interrupts.[^tlbivax]

---

## Best Practices

1. Allocate memory for code with `MEMF_EXECUTABLE`; no other type can be made executable later.
2. Get physical addresses from `StartDMA()` and `GetDMAList()`, never from the first byte of a buffer.
3. Treat the page table and the MMU registers as private to exec.
4. Lock memory that is touched while task switching or interrupts are disabled.
5. Keep data that is used together on few pages.
6. Read `GetMemoryAttrs()` as "what the table says"; fixed mappings can differ.

---

## Pitfalls and Antipatterns

### 1. The Heap Jump: Executing From `MEMF_SHARED`

```c fragment
code = IExec->AllocVecTags(64, AVT_Type, MEMF_SHARED, TAG_END);     /* wrong */
code = IExec->AllocVecTags(64, AVT_Type, MEMF_EXECUTABLE, TAG_END); /* right */
```

A fragment, showing two alternatives. The first block lies outside the executable segment on every machine, and the jump into it raises an instruction storage exception, vector 0x400.

### 2. The First-Byte Address: Physical Address of a Whole Buffer

```c fragment
card->address = (uint32)IMMU->GetPhysicalAddress(buffer);           /* wrong */
```

A fragment with an imaginary card. The next page of the buffer can lie anywhere, and the page can be moved or paged out after the call. Use `StartDMA()`, which locks the pages and counts the fragments.

```c fragment
frags = IExec->StartDMA(buffer, size, 0);                           /* right */
list  = IExec->AllocSysObjectTags(ASOT_DMAENTRY,
            ASODMAE_NumEntries, frags, TAG_END);
IExec->GetDMAList(buffer, size, 0, list);
```

Check both results; the complete sequence is in [PCI Drivers](../14_driver_development/pci_drivers.md).

### 3. The Private Table: Relying on Its Location

The table is at 0x01000000 on all machines examined except Classic, and its format differs between them. Reading it is no substitute for the API: on the X5000 a user program cannot even read it up to 54.30, and that 54.57 allows reading is no promise for later versions.

### 4. The Forbidden Fault: a Page Fault Where None Is Allowed

Memory that can be paged out must not be touched with task switching or interrupts disabled. The MMU raises the exception at any time, and the pager must wait for a disk. See [Virtual Memory](../03_exec/virtual_memory_pager.md#the-known-deadlock).

### 5. The Page Hopper: Large Tables With a Wide Stride

```c fragment
static uint32 table[2048][1024];        /* 8 MiB; one row is 4 KiB, one page */

for (x = 0; x < 1024; x++)              /* wrong: a new page for every access */
    for (y = 0; y < 2048; y++)
        sum += table[y][x];

for (y = 0; y < 2048; y++)              /* right: 1024 accesses per page */
    for (x = 0; x < 1024; x++)
        sum += table[y][x];
```

An array of 8 MiB read column by column with a stride of 4 KiB needs a new page for every access. The TLB0 of the X5000 holds 512 of them, so every access is a miss, with an exception each. Work in blocks that stay within a few pages.

---

## Compared with Other Systems

| Subject[^compmmu] | AmigaOS 4 | AmigaOS 3.x | Linux | Windows | Where the comparison ends |
|---|---|---|---|---|---|
| Who uses the MMU | exec, always | debugging tools such as Enforcer, and CPU libraries, if installed | kernel | kernel | |
| Address spaces | one for all programs | one, physical | one per process | one per process | the MMU here does not separate programs |
| Ask for the attributes of an address | `GetMemoryAttrs()` | – | `/proc/self/maps` | `VirtualQuery()` | needs supervisor mode here |
| Make memory executable | choose `MEMF_EXECUTABLE` at allocation | all memory is | `mprotect()` | `VirtualProtect()` | cannot be changed afterward |
| Large pages for programs | no | – | huge pages | large pages | |
| Page faults for paging | yes, for memory that is not locked | no | yes | yes | |

On 3.x the MMU was optional: exec did not need it, and add-ons such as Enforcer or the third-party `mmu.library` set it up. On OS 4 it is always active and belongs to exec, and a program that writes MMU registers itself breaks the system. The address of a buffer is also no longer its address on the bus; without an MMU set-up the two were equal on 3.x.

A Linux programmer finds one table for all programs. A task switch costs no TLB flush, and no process is protected from another by the MMU. There are no huge pages, no `mprotect()` for execution and no `mmap()` of a file. If you know the MMU of x86: Book E has no page table format, and the hardware sets no "accessed" and "dirty" bits. The X5000 miss handler does not record use either.

---

## FAQ

**Why can another program overwrite my data although there is an MMU?** All programs share one address space, and heap pages are writable for everybody.

**Can I make a heap block executable?** No. `SetMemoryAttrs()` leaves it as it is, see [Executable or Not](#executable-or-not-one-segment).

**Why is walking through a large table slower on an X5000 than its clock suggests?** Every page that is not among the 512 entries of TLB0 costs an exception, see [Two TLBs](#two-tlbs).

---

## What Is Not Known

We have not seen the table and the handlers of the A1222 kernel. Of the three kinds of MMU the second, the 64-bit hash table of the X1000, is described here only by what the count of instructions and the segment rule show: the kernel sets a table base once, uses the segment lookaside buffer instead of segment registers, and installs handlers at 0x380 and 0x480. Where its table lies, how large an entry and the table are, how many segment entries the kernel writes and what the two segment handlers do when an entry is missing was not read out of the X1000 kernel, and nothing of it was run. For a TLB miss on a real X5000 we know the number of instructions but not the time, and a time taken in the emulator would be wrong.

For the hash table of the A1 we have no size. On the emulated Pegasos II with 1 GiB the register SDR1 held 0x0100007F: base 0x01000000 and mask 0x7F, which means 8 MiB. How the kernels react when a hash group is full, above the function that reports it, was not followed.[^sdr1]

---

## References

- EREF 2.0, §6.5; *EREF: A Programmer's Reference Manual for Freescale Power Architecture Processors*, Rev. 1, §7.4.1, §7.5
- e5500 Core Reference Manual Rev. 4, §2.16, §6.1–6.7
- SDK 54.25: `exec/memory.h`, `exec/exectags.h`, `interfaces/exec.h`; `exec.doc/MMU`
- Stock and debug kernels of exec 54.57 and 54.30 for A1, Pegasos II, Classic, Sam440, Sam460, X1000, X5000
- x5000-emu, `docs/os4-boot-chain.md` §2.2 and `docs/os4-internals.md` §2.2
- [MPC7451 fact sheet](https://www.nxp.com.cn/docs/en/fact-sheet/MPC7451FACT.pdf) (PDF): hardware table search, software search as an option
- [Linux `cpu_specs_book3s_32.h`](https://github.com/torvalds/linux/blob/master/arch/powerpc/kernel/cpu_specs_book3s_32.h): the hash table feature is set for 604e, 750 and 74xx, not for 603e

## See Also

- [Virtual Memory](../03_exec/virtual_memory_pager.md): areas, extended memory, pager
- [Address Map](../01_hardware/x5000/address_map.md): what is where on the X5000
- [Cores Compared](cores_compared.md): TLB sizes of all cores
- [Performance](performance.md): what a TLB miss means for a loop
- [Classic Amiga: Start and Memory](../02_boot/classic_start_and_memory.md): memory classes above this layer
- [Exceptions and Privilege](exceptions_and_privilege.md): vectors 0x300 and 0x400
- [Memory Order and Atomic Operations](memory_model_and_atomics.md): what guarded and caching-inhibited mean for order
- [Caches and DMA](caches_and_dma.md)
- [Special Registers and Privileged Instructions of the X5000 Kernels](kernel_register_use.md): every MMU register the kernels touch

[^heapexec]: Jumps tried with exec 54.30 on the emulated X5000; the rule read in the disassembled kernels, see "Executable or Not: One Segment".
[^kinds]: Book E: EREF 2.0, §6.5, and e5500 Core Reference Manual Rev. 4, §6.1. What the kernels do with each kind: disassembly.
[^count]: Counted in the stock kernels of 53.89, 54.30 and 54.57. The A1222: EREF 2.0, §6.5.
[^hash]: Disassembly: A1 54.57 debug, 0x0100F1EC and 0x0100FBA4; Classic 54.57, 0x010128CC. The insertion and its order are from the same functions.
[^603e]: Handlers: Classic 54.57, 0x01011D58–0x01012044. Linux makes the same distinction for the 603e: `cpu_specs_book3s_32.h`.
[^bat]: BAT set-up: A1 54.57 debug, 0x010050EC.
[^noexec]: Disassembly: A1 54.57 debug, 0x0100F1EC; Classic 54.57, 0x010128CC; X1000 54.57, 0x0100CCC0–0x0100CDEC.
[^setattrs]: The Sam460 kernel has the same comparison at 0x01009BC4 (54.57 debug). Tried on the emulated X5000, Pegasos II and Sam460ex with exec 54.30 and on Classic with 53.70.
[^sam]: Disassembly of the Sam460 kernel 54.57, handler at 0x01004168–0x010042FC, counter and fixed entries at 0x01007BEC. The kernels initialize and list the TLB entries 0 to 63.
[^twotlbs]: e5500 Core Reference Manual Rev. 4, §2.16.5, §6.1.1, §6.2.3, §6.3.1 to §6.3.3; use by ExecSG from the disassembly. No large pages: `exec/exectags.h` in SDK 54.25.
[^tlb1]: Function at 0x01003D04, 54.57. A dump of the emulated TLB under an earlier kernel shows the same entries, apart from the rights for the page table: x5000-emu, `docs/os4-boot-chain.md` §2.2. The two address spaces: EREF Rev. 1, §7.5.2.1.
[^tlb1dump]: Crash report of the debug kernel 54.57 (FE Update 3) on the emulated X5000; the comparison from a report of the debug kernel 54.30. The loop that drops the firmware's entries: 53.89, 0x01001348. Size field and order of the rights: e5500 Core Reference Manual Rev. 4, tables 2-32 and 2-34.
[^masdefaults]: Hardware column: e5500 Core Reference Manual Rev. 4, section 6.7.1, table 6-6. Handler column and MAS6: X5000 kernels 53.89 (0x010013A8 to 0x01001548) and 54.30 (0x01003FB8 to 0x01004180), instruction handler included. The same crash reports print `mas4 = 0x00000100` and `mas6 = 0x00000001`. No instruction in 53.89 and 54.30 reads or writes SPR 48, the process ID register. What `tlbivax` compares: e5500 manual, section 6.4.5; the architecture allows a stricter comparison, so this holds for the e5500 only.
[^pteaccess]: The rights are the constant 5 in 53.89 (0x01009F68) and 54.30 (0x01003AA8), and 7 in 54.57 (0x01003D84). Reading tried on the X5000, Pegasos II and Sam460ex with 54.30 and on Classic with 53.70, 53.89 and 54.57; storing on Pegasos II and Sam460ex with 54.30 and on Classic with 53.70. All emulated.
[^miss]: Disassembly of the X5000 kernel 54.57; MAS4 is set at 0x01008228. The work of the hardware: e5500 Core Reference Manual Rev. 4, §6.3.2.2.
[^tlbivax]: The three functions: X5000 54.57, 0x01008270, 0x01008374 and 0x0100833C. The broadcast and the rule for `tlbsync`: e5500 Core Reference Manual Rev. 4, §6.4.5 and §6.4.6.
[^walk]: Disassembly: the diagram from the X5000 kernel 54.57 down to vector 0x300; the part below is described in [Virtual Memory](../03_exec/virtual_memory_pager.md) and [Exceptions and Privilege](exceptions_and_privilege.md). The table from the 54.57 kernels; hardware search on the 74xx: MPC7451 fact sheet.
[^attrs]: `exec/memory.h`, and the conversion functions of the A1 (0x0100FC70, debug) and X5000 (0x01008278) kernels 54.57. W with I: EREF Rev. 1, §7.4.1.
[^example]: exec 54.30. Also run on the emulated Pegasos II and Sam460ex with 54.30 and on Classic with 53.70.
[^sdr1]: Read under exec 54.30.
[^compmmu]: 3.x: [mmu.library](https://aminet.net/util/libs/MMULib.readme), whose text also names Enforcer and says that the system itself does not support the MMU. Linux: [`mm/concepts.rst`](https://github.com/torvalds/linux/blob/master/Documentation/admin-guide/mm/concepts.rst), [`hugetlbpage.rst`](https://github.com/torvalds/linux/blob/master/Documentation/admin-guide/mm/hugetlbpage.rst), [proc_pid_maps(5)](https://man7.org/linux/man-pages/man5/proc_pid_maps.5.html), [mprotect(2)](https://man7.org/linux/man-pages/man2/mprotect.2.html). Windows: [address space](https://learn.microsoft.com/en-us/windows/win32/memory/virtual-address-space), [working set](https://learn.microsoft.com/en-us/windows/win32/memory/working-set), [large pages](https://learn.microsoft.com/en-us/windows/win32/memory/large-page-support), [`VirtualQuery()`](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualquery), [`VirtualProtect()`](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualprotect). x86: [Intel SDM](https://cdrdv2-public.intel.com/825743/325462-sdm-vol-1-2abcd-3abcd-4.pdf), volume 3, section 4.8.
