[← Home](../README.md) · [PowerPC](README.md)

# Caches and DMA — Lines, Coherency, CacheClearE, StartDMA

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE on all PowerPC models; the kernels differ, and the text says where

## Overview

A *cache* is a small, fast memory inside the processor. It holds copies of those parts of main memory that were used last, so that most loads and stores need not wait for the RAM. A PowerPC core has one cache for data and a separate one for instructions, and it moves everything between them and memory in *lines* of 32 or 64 bytes. With *DMA* (direct memory access) a device, for example a disk controller or a network card, reads and writes main memory by itself, without asking the processor.

Most programs can forget both. The processor keeps its caches right for its own loads and stores, and tasks that share data need nothing special. You have to think about caches in three situations: when you **generate or patch machine code**, when **a device reads or writes your memory**, and when two users of the same data share one cache line.

The problem is always a stale copy. Write ten instructions into memory and jump to them, and the processor may execute what was there before: the new instructions are still in the data cache, where the instruction fetch does not look. In the same way a disk controller can write old bytes to the disk, because the new ones have not left the cache.

ExecSG, the kernel of AmigaOS 4, has functions for both cases: `CacheClearE()` for code, `StartDMA()` and `EndDMA()` for devices. This article shows which one to call, then what they do on the different machines. One rule deserves to be known at once: **for generated code always pass two flags, `CACRF_ClearD | CACRF_ClearI`**. `CACRF_ClearI` alone, "clear the instruction cache", is right by the documentation and works on a G4, but on an X5000, a Sam440 or a Sam460 the kernel then writes back [only the first cache line](#a-defect-cacrf_cleari-alone-writes-back-one-line).[^onlyfirst]

Such errors depend on the core, on the length and on what the cache happened to do before. An emulator that has no caches never shows them, and the developer's own board often does not either. So this is a subject where knowing the rule beats testing.

You should know what a pointer and an address are; the processors are introduced in [PowerPC for AmigaOS 4](powerpc_for_os4.md), allocation in [Memory](../03_exec/memory.md).

---

## Basic Use

After writing machine code into memory of the type `MEMF_EXECUTABLE`:

```c fragment
IExec->CacheClearE(code, size, CACRF_ClearD | CACRF_ClearI);
```

Around a transfer in which a device writes into your buffer:

```c fragment
frags = IExec->StartDMA(buffer, size, 0);       /* 0: the call failed */
if (frags != 0)
{
    /* ... GetDMAList(), start the device, wait for its interrupt ... */
    IExec->EndDMA(buffer, size, 0);             /* same address and size, at least the same flags */
}
```

If the device *reads* the buffer, pass `DMAF_ReadFromRAM` to both calls. If the transfer did not take place, add `DMAF_NoModify` in `EndDMA()`. Both excerpts are used in the [complete program](#complete-example-generated-code-and-a-dma-buffer) below.

### Which Call for Which Situation

| Situation | Call |
|---|---|
| Ordinary data shared by tasks | nothing |
| Generated or patched code | `CacheClearE(p, n, CACRF_ClearD \| CACRF_ClearI)` |
| Device reads a buffer | `StartDMA(p, n, DMAF_ReadFromRAM)`, later `EndDMA()` with the same flags |
| Device writes a buffer | `StartDMA(p, n, 0)`, later `EndDMA(p, n, 0)` |
| Descriptor ring in cached memory | `CacheClearE(p, n, CACRF_ClearD)` |
| Bitmap in video memory | nothing for the CPU; the memory is caching-inhibited on the X5000 |
| "Something is wrong, maybe the cache" | not `CacheClearU()`; find the missing call |

---

## Cache Lines

Everything below works on whole *lines*. Flush four bytes, and you flush the 32 or 64 bytes around them, whoever they belong to.

| Core | Line |
|---|---|
| 603e, 604e, 750 (G3), 7450 family (G4) | 32 bytes |
| 440EP, 440EPx, 460EX | 32 bytes |
| PA6T (X1000) | 64 bytes |
| e5500 (X5000) | 64 bytes |

The kernels step through memory with the same numbers. A program asks for the value with `GCIT_CacheLineSize` instead of building it in.[^lines]

### The Caches of the X5000

On the X5000 each core has three caches:

| Level | Size | Organization | Coherent |
|---|---|---|---|
| L1 data | 32 KiB | 8 ways | yes, MESI protocol |
| L1 instructions | 32 KiB | 8 ways | **no**; only `icbi` reaches it |
| L2, one per core | 512 KiB in the P5020 | 8 ways, instructions and data | data yes, instruction lines **no** |

Behind them the P5020 has two platform caches of 1 MiB with 32 ways, one in front of each memory controller. Every access to main memory passes through them, also that of a device, so they need no attention from software.[^x5000caches]

```mermaid
flowchart TD
    F["Instruction fetch"] --> L1I
    D["Loads and stores"] --> L1D
    subgraph CORE["Each e5500 core"]
        L1I["L1 instructions: 32 KiB, 8 ways.<br/>Not coherent: only icbi reaches it"]
        L1D["L1 data: 32 KiB, 8 ways.<br/>Coherent by the MESI protocol"]
        L2["L2: 512 KiB, 8 ways,<br/>instructions and data"]
        L1I --- L2
        L1D --- L2
    end
    L2 --- FAB["CoreNet fabric: asks the data side<br/>of the cores only if the access requests it"]
    DEV["Device that reads or writes<br/>memory by itself (DMA)"] --- FAB
    FAB --- PC["2 platform caches, 1 MiB each"]
    PC --- MEM["Memory controllers,<br/>main memory"]
```

*The core has two entry paths, and neither sees the other: an instruction that a program has just stored sits on the data side, while the fetch still finds the old one on the instruction side. A device enters below the cores and sees neither, unless its controller asks for it. The sections [Generated Code](#generated-code) and [Memory for Devices](#memory-for-devices) deal with one case each.*

Even the "yes" in the last column has a condition. The hardware watches accesses to a page only if the page carries the attribute M, *memory coherence required*, and AmigaOS sets M for PCI memory on the X5000 but not for the heap. The heaps of the other systems we looked at have no M either ([Virtual Memory](../03_exec/virtual_memory_pager.md#the-page-table)).[^m] ExecSG does not rely on the hardware for ordinary memory. It writes caches back by software, and so must you, through its functions.

---

## Generated Code

A program generates code when it contains a just-in-time compiler, builds trampolines, or patches functions. To the processor, a new instruction is data at first. It enters the L1 data cache, and it has to travel from there to a place where the instruction cache can fetch it:

```mermaid
flowchart LR
    CPU["store instruction"] --> D["L1 data cache"]
    D -->|"1. dcbf or dcbst"| M["L2 or memory"]
    M -->|"4. next fetch"| I["L1 instruction cache"]
    I --> F["fetch unit"]
    X["old copy of the line"] -.->|"2. icbi removes it"| I
    Q["instructions fetched ahead"] -.->|"3. isync discards them"| F
```

The complete sequence is `dcbst` (or `dcbf`), `sync`, `icbi`, `sync`, `isync`. For a longer range the kernel runs `dcbst` over all lines, then one `sync`, then `icbi` over all lines, then `sync` and `isync`. No step can be left out: the first `sync` waits for the write-back, the second for the invalidation.[^sequence]

`IExec->CacheClearE(address, length, caps)` does all of this. `LoadSeg()`, `MakeLibrary()` and `SetFunction()` call for it themselves; a just-in-time compiler, a trampoline generator or a program that patches code must do it on its own.[^whocalls]

### `CacheClearE()` Flags on Each Machine

`CacheClearE()` enters supervisor mode, disables interrupts, rounds the start down and the end up to whole lines, and calls one function of the HAL (hardware abstraction layer). That function is different on each machine, and so is the meaning of the flags. The names stand for `CACRF_ClearD` and so on:[^flags]

| Flags | A1, Pegasos II, Classic | Sam440, Sam460 | X1000 | X5000 |
|---|---|---|---|---|
| `ClearD` | `dcbf` | `dcbf` | `dcbf` | `dcbf` |
| `InvalidateD` | `dcbi` | `dcbi` | **ignored** | `dcbf` |
| `ClearI` | `dcbst`, `icbi` | `dcbst` **first line only**, `icbi` | `dcbst`, `icbi` | `dcbst` **first line only**, `icbi` |
| `ClearD` + `ClearI` | `dcbf`, `icbi` | `dcbf`, `icbi` | `dcbf`, `icbi` | `dcbf`, `icbi` |

#### A Defect: `CACRF_ClearI` Alone Writes Back One Line

In the `ClearI` row, three machines stop the first step after one line. On a G4 the kernel writes all changed data lines back to memory, then discards the old instructions, and the new code runs. On an X5000, a Sam440 or a Sam460 the rest of the new code may still sit in the data cache. The loop in the kernel compares a register with itself and ends after one round:

```asm
1:      dcbst   0,r3
        add     r3,r3,r5        /* next line                       */
        cmplw   r4,r4           /* end against end: always "equal" */
        blt     1b              /* never taken                     */
        msync
        blr
```

The kernels for A1, Pegasos II, Classic and X1000 have `cmplw r3,r4` in this place, which is right. For new code that covers four lines, the faulty loop leaves this behind:

<img src="assets/clear_i_first_line.svg" width="980" alt="New code over four cache lines. With ClearD and ClearI all four lines are written back and fetched as new. With ClearI alone on X5000, Sam440 and Sam460 only line 1 reaches memory, and lines 2 to 4 are fetched with their old contents">

*Above, both flags: four new lines arrive. Below, `ClearI` alone: line 1 is new, lines 2 to 4 are fetched with their old contents, unless the cache has written one of them back by itself in the meantime.*[^clearipic]

The error is in the kernels of all three updates of the Final Edition. The stock kernels have the loop at these addresses:

| Kernel | 53.89 | 54.30 | 54.57 |
|---|---|---|---|
| Sam440 | 0x01013524 | 0x01007D18 | 0x01007D2C |
| Sam460 | 0x010109A0 | 0x01003EF4 | 0x01003F08 |
| X5000 | 0x01001598 | 0x010041D4 | 0x010044C0 |

We read the failure from the code and have not seen it happen, because the emulator keeps no separate caches. It takes `ClearI` without `ClearD`, new code longer than one line, and a line that is still waiting in the cache. With the second flag, `CACRF_ClearD`, the kernel takes another path that works on every machine. The list of [Known Defects](../13_diagnostics/known_defects.md#k11-cachecleare-for-generated-code) has it as K11.

### `CacheClearU()`, and Emulated 68k Code

A length of -1 stands for all memory and leads to `CacheClearU()`. On the X5000 this invalidates the whole L1 instruction cache, reads 64 KiB to displace the data cache, executes `dcbf` over the same 64 KiB and flushes the L2 cache, all with interrupts disabled.

Emulated 68k programs that call the cache functions get functions of their own. Those also tell Petunia, the emulator, to discard its translation of the code. See [Petunia](../04_executables/petunia_68k.md).[^clearu]

---

## Memory for Devices

If the newest data is still in the data cache when a device reads, the device gets old bytes. In the other direction, an old line in the cache hides what the device wrote. Worse, if that line was modified, it is written back later and destroys the new data.

Whether the hardware prevents this depends on the machine, and for some of them nobody has said so in public:[^coherent]

| Machine | Does the hardware keep DMA and caches consistent? |
|---|---|
| A1 (Articia S) | No. The Linux port had to use uncached memory for DMA, because of design flaws in the north bridge |
| Sam440, Sam460 | Linux treats the whole 44x family as not coherent |
| X1000 | Yes: the chip has a coherent connection between I/O and the cores, and the kernel ignores `InvalidateD` |
| X5000 | The chip can do it, and each controller has its own switch. PCI Express: two fields of the inbound window, one for reads and one for writes, both off after a reset; the published U-Boot code switches them on, a board was not examined. SATA: a bit in each descriptor entry. USB: two address windows, which the driver sets to 0, and that means no coherence. The kernel writes caches back in any case |
| Pegasos II, Classic | No source found. The kernels treat them like the A1 |

A driver does not have to know this table. `StartDMA()` and `EndDMA()` do what the machine needs.

### What the Calls Promise on Every Machine

The autodoc of `StartDMA()` gives three guarantees, and they do not depend on the machine:[^promise]

- the range is mapped to physical memory;
- the mapping does not change until `EndDMA()`, however long that takes;
- the cache contents of the range are flushed.

`GetDMAList()` then returns **physical** addresses, one entry for each contiguous piece, in the order of the buffer. That is all. Four things a driver author from another system expects are not promised:

| Not promised | What to do |
|---|---|
| that a physical address is the address the card must use on its bus | nothing on the X5000, where the firmware makes them equal for PCI Express. For the other machines see the table below |
| an upper limit of the address | check each entry against what the card can address; there is no allocation tag for "below address X" and no DMA mask |
| a single piece | take as many entries as `StartDMA()` returns, or allocate with `AVT_Contiguous` and check for 1 |
| coherency between the two calls | flush yourself what CPU and device both write in between, see [Descriptors in Memory](#descriptors-in-memory) |

Whether the physical address may be written into a card's register as it is:[^busaddr]

| Machine | Bus address of main memory, seen from a card |
|---|---|
| X5000, PCI Express | equal to the physical address: the firmware sets the inbound windows so ([PCI Express](../01_hardware/x5000/pcie.md#direct-memory-access)). Seen on the emulated machine, whose inbound path is an identity by construction |
| Sam460ex, PCI and PCI Express | not established. Memory lies at physical 0, in the lowest of sixteen slices of 4 GiB; which PCI addresses the bridge maps onto it under AmigaOS was not examined |
| Pegasos II | not established. The state in which the firmware leaves the windows of the system controller is not known |
| X1000 | not known; nothing about AmigaOS addresses on this machine was examined |
| A1 (Articia S) | not known |
| Classic with Mediator, Prometheus or G-REX | not known, including whether a card can reach main memory at all. The emulated Classic system has no PCI bus |

On every machine in this list AmigaOS uses at most 2 GB of main memory by default, and physical memory starts at 0, so an address from the list fits in 32 bits. A driver written for the first row runs on the others only after a test on a board; the [driver guide](../14_driver_development/drivers_across_machines.md) has a program that prints what such a test needs.

### What `StartDMA()` and `EndDMA()` Do

```mermaid
sequenceDiagram
    participant D as Driver
    participant E as ExecSG
    participant C as Caches
    participant H as Device
    D->>E: StartDMA(buffer, size, flags)
    E->>E: lock the pages, count fragments
    alt DMAF_ReadFromRAM
        E->>C: CacheClearE ClearD
    else device writes memory
        E->>C: CacheClearE InvalidateD
    end
    D->>E: GetDMAList()
    D->>H: start
    H-->>D: interrupt
    D->>E: EndDMA(same buffer, size, flags)
    opt memory was modified
        E->>C: CacheClearE InvalidateD and ClearI
    end
    E->>E: unlock the pages
```

The same steps and flags are in the kernels of all machines; only the cache functions at the bottom differ, as in the table of flags above.[^startdma]

Why is the cache cleaned a second time after the transfer? Our explanation is that the CPU may load lines of the buffer again between the two calls, by a speculative load or because somebody touches a neighboring variable. Those copies are old when the device has finished.

The third argument tells the kernel how much of this work is needed:

| Flag | Meaning | Effect |
|---|---|---|
| `DMAF_ReadFromRAM` | transfer from memory to the device | write back before; nothing after |
| `DMAF_NoModify` | the transfer did not change memory | nothing after |
| `DMAF_Continue` | continuation of an earlier call | no cache operation in `StartDMA()` |

The older `CachePreDMA()` is obsolete since V50. It still works, by calling the same function as `StartDMA()`, but it returns only the first fragment.[^dmaflags]

### Whole Lines Only

The start and the end of the buffer are rounded **outward** to whole lines. If the buffer begins in the middle of a line, the first line also holds somebody else's data, for example a list header that the CPU modifies. While the device works, this line can exist twice, in the cache and in memory, with different contents:

<img src="assets/shared_cache_line_dma.svg" width="980" alt="Cache copy and memory copy of one line in three steps: with dcbi before the transfer the modified header is discarded; with dcbf after the transfer the old buffer bytes overwrite the data of the device">

*One line, two owners. In case 1 the list header loses its last change, in case 2 the buffer loses what the device wrote.*[^sharedpic]

On A1, Pegasos II, Classic and Sam, the `dcbi` before the transfer discards the modified header: a store has disappeared. On the X5000, the danger is the `dcbf` after the transfer. If the header was modified in the meantime, the *whole* line goes back to memory, together with the old bytes of the buffer, and data from the device has disappeared.

The autodoc of `CachePreDMA()` says the opposite: care has been taken that activities on overlapping cache lines do not harm data. We found no special treatment of the first and last line in the kernels we examined. The two losses are our conclusion from the instructions, not something we watched on a board.[^overlap]

Both losses would show up in memory that looks unrelated. So start a DMA buffer on a line and make its size a multiple of the line. `GCIT_CacheLineSize` gives the number (64 is right for all present machines), `AVT_Alignment` gives the start.

### Descriptors in Memory

A ring of descriptors is written by the CPU and by the device all the time, and `StartDMA()` for each change is too expensive. The choices:

| Method | Advantage | Price |
|---|---|---|
| `CacheClearE(desc, size, CACRF_ClearD)` after each write and before each read | works everywhere with one kind of memory | one descriptor per line at least, or two owners share a line |
| Memory mapped as caching-inhibited | no flush at all; what Linux does on machines without coherency | needs `MMUIFace`; every access is slow; **never tried under AmigaOS by us** |
| Trust in coherent hardware | fastest | only for a driver of one machine, with M set in the page |

With the first method, remember that `CACRF_ClearD` before a read writes back a line that you have modified. Never write to a descriptor that the device owns.

**Where the ring gets its bus address.** From one `StartDMA()` and `GetDMAList()` when the ring is set up, and the matching `EndDMA()` when the driver stops the device for good. The pair is not meant per access: `StartDMA()` promises that the mapping stays until `EndDMA()`, without a time limit. Between the two calls the kernel does nothing for the ring, which is why the table above exists. Pass `DMAF_ReadFromRAM` to both: by the diagram above, `StartDMA()` then writes the start values of the ring back to memory, while without the flag it invalidates the range, which on the machines whose `InvalidateD` is `dcbi` drops lines that were never written. This is our conclusion from the kernels' cache operations; no ring was run. The code is in [PCI Drivers, step 6](../14_driver_development/pci_drivers.md#step-6-prepare-memory-for-dma).

Use the first method. The second one needs the calls of the next section, and the third one is a statement about one board that you would have to prove on that board.

### Mapping Memory Yourself: the `mmu` Interface

Method 2 above, and every advice to "map the physical address in a driver", leads to the interface `mmu` of exec.library. It is public, it is in the SDK, and a driver should still stay away from it. The reasons first, then the calls for those who need them for an experiment.

```c sdk=interfaces/exec.h
	BOOL APICALL (*MapMemory)(struct MMUIFace *Self, APTR virtualAddress, APTR phyiscal, ULONG length, ULONG attrib);
	void APICALL (*UnmapMemory)(struct MMUIFace *Self, APTR virtualAddress, ULONG length);
	void APICALL (*SetMemoryAttrs)(struct MMUIFace *Self, APTR virtualAddress, ULONG length, ULONG attrib);
	ULONG APICALL (*GetMemoryAttrs)(struct MMUIFace *Self, APTR virtualAddress, ULONG flags);
```

| Question | What is established[^mmuiface] |
|---|---|
| How do I get the interface? | `IExec->GetInterface((struct Library *)SysBase, "mmu", 1, NULL)` |
| In which mode? | supervisor mode, for all of its functions, by the autodoc. A program brackets the call with `IExec->SuperState()` and `IExec->UserState()` |
| Attributes for a register window | `MEMATTRF_CACHEINHIBIT | MEMATTRF_GUARDED | MEMATTRF_READ_WRITE`, by the meaning of the constants in `exec/memory.h`. The kernel maps the BARs of PCI cards itself; see [Memory Attributes of a BAR](../01_hardware/x5000/pcie.md#memory-attributes-of-a-bar) for what it chooses |
| Attributes for a descriptor ring | the attributes the block has, plus `MEMATTRF_CACHEINHIBIT`, set with `SetMemoryAttrs()` on whole pages |
| Can `MapMemory()` map a device of the X5000 or the Sam460ex? | **On the X5000 yes, in a way that no document describes.** The physical address is an `APTR` of 32 bits, and the devices of both machines lie above 4 GiB (`0xC_0000_0000`, `0x4_EF60_0000`). The missing four bits go into the top four bits of the attribute word: `0xF0000000` for the devices at 0xF_xxxxxxxx. The open source program XTools maps the board logic of the X5000 like this, and the kernels use the same form for themselves. For the Sam460ex nobody is known to have tried it |
| Which effective address may I map to? | not documented. No public call reserves a range of addresses for a mapping |
| Does `SetMemoryAttrs()` do what it is asked? | not always. It does not make a heap page executable ([MMU](mmu.md#executable-or-not-one-segment)), and before exec 53.42 it "could leave the final underlying memory page attributes unchanged", as its autodoc says. Whether it honors `MEMATTRF_CACHEINHIBIT` on a heap page was not tried here |
| Tried here | `GetMemoryAttrs()` and `GetPhysicalAddress()`, in supervisor mode, on the emulated systems; `SetMemoryAttrs()` for access rights in [Debugging Programs](../12_toolchain/debugging_programs.md#step-3-guard-pages-against-buffer-overflows). `MapMemory()`, `UnmapMemory()` and `RemapMemory()`: never called by us |

So for a device that the kernel has not mapped there is no documented way on the machines with 36-bit physical addresses, only the one that XTools uses. For a ring without cache there is an untested one. The program below is that experiment: it asks for one page, adds the attribute, and prints what the kernel made of it. It compiles; it was not run. An emulator could confirm the attribute, and never the effect.

```c
#include <exec/exectags.h>
#include <exec/memory.h>
#include <proto/exec.h>
#include <stdio.h>

#define PAGE 4096UL

int main(void)
{
    struct MMUIFace *immu = (struct MMUIFace *)IExec->GetInterface(
        (struct Library *)SysBase, "mmu", 1, NULL);
    uint8 *ring;
    int rc = 20;

    if (immu == NULL)
        return rc;
    /* Whole pages, locked: an attribute belongs to a page, not to a block. */
    ring = IExec->AllocVecTags(PAGE, AVT_Type, MEMF_SHARED, AVT_Alignment, PAGE,
        AVT_Lock, TRUE, AVT_ClearWithValue, 0, TAG_DONE);
    if (ring != NULL)
    {
        uint32 before, after;
        APTR old;

        IExec->CacheClearE(ring, PAGE, CACRF_ClearD);   /* nothing left in the cache */
        old = IExec->SuperState();
        before = immu->GetMemoryAttrs(ring, 0);
        immu->SetMemoryAttrs(ring, PAGE, before | MEMATTRF_CACHEINHIBIT);
        after = immu->GetMemoryAttrs(ring, 0);
        immu->SetMemoryAttrs(ring, PAGE, before);       /* before the page goes back */
        if (old != NULL)
            IExec->UserState(old);

        printf("attributes 0x%08lX, with CACHEINHIBIT asked 0x%08lX: %s\n",
            (unsigned long)before, (unsigned long)after,
            (after & MEMATTRF_CACHEINHIBIT) ? "set" : "NOT set");
        rc = 0;
        IExec->FreeVec(ring);
    }
    IExec->DropInterface((struct Interface *)immu);
    return rc;
}
```

**Do not copy this into a driver.** The program only reports a flag. Nothing here shows that the kernel keeps the attribute when it remaps the page, that a card and the processor then see the same bytes, or that the call behaves alike on another machine or kernel. A driver uses method 1 of the table above.

### The Cache Control Registers of the X5000

The instructions above work on lines. Switching a whole cache on, or emptying it at once, is done through registers of the core, and an emulator must answer them in the way the code expects. What was seen:[^cachereg]

| Who | What | How it shows |
|---|---|---|
| The loader, last thing before it starts the kernel | sets a bit in `L2CSR0` (0x400, clear locks, then 0x800, flush) and reads the register in a loop **until the bit is 0 again**; then the same wait on bit 0x2 of `L1CSR1`, flash invalidate | no output. If the bits read back as written, the machine hangs here |
| The kernel at cold start | switches on both level 1 caches and the level 2 cache | debug kernel: `[HAL_BookECacheControl] old registers: ...`, `Flash invalidating L1 cache before enabling it`, `new registers: l1csr0 = 0x00000001, l1csr1 = 0x00000001, l2csr0 = 0x80000002` |
| `CacheClearU()` | sets bit 0x800 of `L2CSR0`, bit 0x80 of `L1CSR0` (not implemented in the e5500, always reads 0) and bit 0x2 of `L1CSR1`, and after each write reads the register in a loop **until the bit is 0 again** | no output; interrupts are off, so a bit that reads back as written hangs the machine. Addresses and the full list of such loops: [Cache Registers and Their Wait Loops](kernel_register_use.md#cache-registers-and-their-wait-loops) |

So the kernel enables the caches, not the firmware, at least on the emulated machine, where the "old" values were 0. The new values say two more things about that machine. Bit 0x8 of `L1CSR0`, `DCBZ32`, is 0, as after a reset, so `dcbz` clears 64 bytes. And the error checking of the caches is off: its bits are 0x00010000 in `L1CSR0` and `L1CSR1` and 0x40000000 in `L2CSR0`. Which values the firmware of a board leaves is not recorded here.

---

## Complete Example: Generated Code and a DMA Buffer

The program generates a small function three times at the same address and prepares a buffer for a device:

```text
cache line 64 bytes
generated code returned 100
generated code returned 101
generated code returned 102
1536 bytes at 0x6adbc000, 1 fragment(s)
```

The output, from the emulated X5000, shows that the calls are right. It does not prove that the flush is needed: the emulator would run the new code without it.[^example]

```c
#include <exec/exec.h>
#include <exec/exectags.h>
#include <proto/exec.h>
#include <stdio.h>
#include <string.h>

/* li r3,value ; blr */
static void PutFunction(uint32 *code, uint16 value)
{
    code[0] = 0x38600000 | value;
    code[1] = 0x4E800020;
}

int main(void)
{
    uint32 line = 0, frags, size = 4096, i;
    uint32 *code;
    uint8 *buffer;
    int result = 20;

    IExec->GetCPUInfoTags(GCIT_CacheLineSize, &line, TAG_END);
    if (line == 0)
        return 20;
    printf("cache line %lu bytes\n", (unsigned long)line);

    /* 1. Code written by the program. */
    code = IExec->AllocVecTags(size, AVT_Type, MEMF_EXECUTABLE, TAG_END);
    if (code == NULL)
        return 20;
    for (i = 0; i < 3; i++)
    {
        uint32 (*func)(void) = (uint32 (*)(void))code;

        PutFunction(code, 100 + i);
        IExec->CacheClearE(code, 2 * sizeof(uint32),
            CACRF_ClearD | CACRF_ClearI);       /* always both */
        printf("generated code returned %lu\n", (unsigned long)func());
    }

    /* 2. A buffer for a device: whole lines, nobody else's data in them. */
    size = (1500 + line - 1) & ~(line - 1);
    buffer = IExec->AllocVecTags(size,
        AVT_Type,      MEMF_SHARED,
        AVT_Alignment, line,
        TAG_END);
    if (buffer != NULL)
    {
        memset(buffer, 0, size);
        frags = IExec->StartDMA(buffer, size, 0);   /* device writes RAM */
        if (frags != 0)
        {
            printf("%lu bytes at %p, %lu fragment(s)\n",
                (unsigned long)size, buffer, (unsigned long)frags);
            /* GetDMAList(), start the device, wait for its interrupt.
               Here no device ran, so memory was not modified. */
            IExec->EndDMA(buffer, size, DMAF_NoModify);
            result = 0;
        }
        IExec->FreeVec(buffer);
    }
    IExec->FreeVec(code);
    return result;
}
```

The complete DMA path with descriptor, interrupt and fragments is in [PCI Drivers](../14_driver_development/pci_drivers.md).

---

## Cache Instructions

The functions above are built from a few PowerPC instructions. You meet them in a disassembly, and rarely need them in your own code.

| Instruction | Effect on the line | Privileged |
|---|---|---|
| `dcbst` | write back if modified; the line may stay | no |
| `dcbf` | write back if modified, then discard | no |
| `dcbi` | discard **without** writing back | yes |
| `dcbz` | set the line to zero without reading memory | no |
| `icbi` | discard the instruction line | no |
| `dcbt` | hint: will be read soon | no |

The cores take liberties with this table. The e5500 executes `dcbst` exactly as `dcbf`, so the line is gone afterwards. Its `dcbi` discards only if the page has M = 0; with M = 1 it writes back like `dcbf`. And `dcbf` itself is sent to the other caches of the chip only for a page with M = 1; for the heap it cleans the caches of its own core, which is enough while one core runs everything.[^instr]

The instruction that breaks old programs is `dcbz`. It clears one line, which means 64 bytes on the X5000, and by its line size also on the X1000. Code written for a G3 or G4 walks forward in steps of 32 and clears twice as much as it wants. The authors of the kernel avoided the problem: `dcbz` is used in the kernels for 32-byte machines and missing in those for the X1000 and X5000. A second trap is the memory type. In write-through and caching-inhibited memory, such as video memory, `dcbz` raises an alignment exception.[^dcbz]

All of these except `dcbi` work in user mode, but there is rarely a reason to use them directly. Clearing large blocks with `dcbz` is the exception, with the line size asked from the system; the function `Clear()` in [PowerPC for AmigaOS 4](powerpc_for_os4.md) does it.

---

## Best Practices

1. After writing code, call `CacheClearE()` with `CACRF_ClearD | CACRF_ClearI`, for exactly the range you wrote.
2. Leave DMA to `StartDMA()` and `EndDMA()`. Give both the same address and size, and `EndDMA()` at least the flags of `StartDMA()`.
3. Start a DMA buffer on a cache line and make its size a multiple of the line.
4. Ask for the line with `GCIT_CacheLineSize`; do not write 32 into the source.
5. Do not write to a buffer or a descriptor while the device owns it.
6. Split large ranges, so that interrupts are not disabled for long.
7. Do not flush "to be safe": ordinary data between tasks needs nothing.
8. Add barriers where the *order* matters; a flush does not replace them, and [they do not replace a flush](memory_model_and_atomics.md#5-the-barrier-that-should-have-been-a-flush).

---

## Pitfalls and Antipatterns

### 1. The Half Flush: `ClearI` Without `ClearD`

```c fragment
IExec->CacheClearE(code, size, CACRF_ClearI);                   /* wrong */
IExec->CacheClearE(code, size, CACRF_ClearD | CACRF_ClearI);    /* right */
```

A fragment, because it shows the two calls only. The first one is right by the documentation and works on G3, G4 and PA6T. On 440, 460EX and e5500 it flushes one line.

### 2. The Cheap Invalidate: `CACRF_InvalidateD` Before a Transfer

```c fragment
IExec->CacheClearE(buffer, size, CACRF_InvalidateD);            /* wrong */
frags = IExec->StartDMA(buffer, size, 0);                       /* right */
```

`CACRF_InvalidateD` looks like the cheap choice before a device writes. On machines with `dcbi` it throws away modified data of neighbors, on the X1000 it does nothing at all. Use `StartDMA()`, with a buffer of whole lines.

### 3. The Long Silence: Megabytes in One Call

```c fragment
IExec->CacheClearE(p, bytes, CACRF_ClearD);                     /* wrong for 16 MiB */

while (bytes > 0)                                               /* right */
{
    uint32 part = bytes > 65536 ? 65536 : bytes;

    IExec->CacheClearE(p, part, CACRF_ClearD);
    p += part;                                                  /* p is a uint8 * */
    bytes -= part;
}
```

`CacheClearE()` works through the range with interrupts disabled. For 16 MiB on the X5000 that means 262,144 `dcbf` instructions without an interrupt. Call it in pieces, for example of 64 KiB.

### 4. The Shared Line: 32 Bytes Taken for Granted

```c fragment
AVT_Alignment, 32,      /* wrong on X1000 and X5000 */
AVT_Alignment, line,    /* right: the value of GCIT_CacheLineSize */
```

A structure allocated with 32-byte alignment because "a line has 32 bytes" shares its line with a neighbor on X1000 and X5000. Ask for the size at run time.

### 5. `dcbz` on Video Memory

A fast clear routine that uses `dcbz` causes an alignment exception as soon as the bitmap lies in video memory. The kernel emulates the instruction, one slow exception per line, and its emulation clears 32 bytes; see [PowerPC for AmigaOS 4](powerpc_for_os4.md). Let graphics.library fill bitmaps, for example with `RectFillColor()`.

### 6. The Green Test: Trusting an Emulator

An emulator without cache simulation passes every program shown here, with and without the calls. Cache errors must be found by reading the code, or on a board.

---

## Compared with Other Systems

The first Amigas had a 68000 without any cache, and a program could write code and jump to it. Later 68k processors brought caches, and AmigaOS 2.04 (V37) had `CacheClearU()`, `CacheClearE()`, `CachePreDMA()` and `CachePostDMA()` for them. AmigaOS 4 keeps the first two and has `StartDMA()` and `EndDMA()` in place of the DMA pair. They do more than handle caches: memory is virtual here, so a buffer can lie in many physical pieces, and its pages must be locked while a device uses them.

| Task[^compdma] | AmigaOS 4 | AmigaOS 3.x | Linux | Windows | Where the comparison ends |
|---|---|---|---|---|---|
| New code | `CacheClearE()` | `CacheClearE()` | `__builtin___clear_cache()` in a program | `FlushInstructionCache()` | on x86 the instruction cache follows stores, so the missing call shows only on other processors |
| Start a transfer | `StartDMA()`, `GetDMAList()` | `CachePreDMA()` | `dma_map_single()`, `dma_map_sg()` in a driver | `MapTransfer()` in a driver | the Linux call returns bus addresses at once; here the list is a second call |
| End a transfer | `EndDMA()` | `CachePostDMA()` | `dma_unmap_single()` | `FlushAdapterBuffers()` | |
| Memory that is always consistent | none in the public interface | none | `dma_alloc_coherent()` | `AllocateCommonBuffer()` | see [Descriptors in Memory](#descriptors-in-memory) for the substitutes |

Coming from 3.x, you may call `CacheClearU()` after `LoadSeg()` "to be safe". It is unnecessary, and on the X5000 it flushes three caches with interrupts off. `CachePreDMA()` in a loop with `DMA_Continue` still compiles, but new code uses `StartDMA()`. And do not look for a memory type for DMA: `MEMF_CHIP` never meant "uncached for the device" on OS 4. Ordinary memory is always cached, and the functions make it safe.

---

## FAQ

**Do two tasks that share a buffer need a cache call?** No. They run on the same core and see the same data cache. They need a lock, see [Synchronization](../03_exec/synchronization.md).

**Do I have to flush after `LoadSeg()` or `SetFunction()`?** No, these functions call for it themselves.

**Is `volatile` enough for memory that a device writes?** No. It binds the compiler, not the cache. Use `StartDMA()` and `EndDMA()`, or `CacheClearE()` for a descriptor.

**Do I need this for bitmaps?** Not for drawing with the CPU into video memory, which is caching-inhibited on the X5000.

---

## What Is Not Known

How the `dcbst` defect behaves on real boards and what a flush costs on hardware has not been measured. Whether DMA is coherent on Pegasos II and Classic boards is open. Whether the physical addresses of `GetDMAList()` are bus addresses is established for the X5000 only, see [What the Calls Promise on Every Machine](#what-the-calls-promise-on-every-machine). Whether a page can be made caching-inhibited with `SetMemoryAttrs()` was not examined. The kernel of the A1222 was not available either; its e500v2 cores have lines of 32 bytes, unlike the e5500.[^e500]

---

## References

- EREF 2.0, §5, §6.4; e5500 Core Reference Manual Rev. 4, §5.1, §5.5, §5.6.3, §5.9.1, Table 3-36
- NXP, *QorIQ P5020 Reference Manual*, P5020RM, Rev. 5: chapters 8 (platform cache), 9 (fabric), 16, 18 and 21 (snooping by USB, PCI Express, SATA)
- SDK 54.25, `exec.doc`: `CacheClearE`, `CacheClearU`, `CachePreDMA`, `StartDMA`, `GetDMAList`, `EndDMA`
- `exec/execbase.h`, `exec/exectags.h`, `exec/memory.h` (`struct DMAEntry`, `MEMATTRF_`), `interfaces/exec.h` (`struct MMUIFace`); `exec.doc`, entries under `MMU/`
- [Linux `cpu_specs_book3s_32.h`](https://github.com/torvalds/linux/blob/master/arch/powerpc/kernel/cpu_specs_book3s_32.h): line sizes of 603e to 7447A
- [Linux `cpu_specs_44x.h`](https://github.com/torvalds/linux/blob/master/arch/powerpc/kernel/cpu_specs_44x.h): line sizes of the 440 and 460 cores
- [Linux commit for the AmigaOne platform](https://github.com/torvalds/linux/commit/54b318aa5211ab7bba617a27d9cbd7fd759dcfd0)
- [Linux `Kconfig.cputype`](https://github.com/torvalds/linux/blob/master/arch/powerpc/platforms/Kconfig.cputype): the option for caches that are not coherent depends on 44x, AMIGAONE and others
- [P.A. Semi at Hot Chips 18](https://old.hotchips.org/wp-content/uploads/hc_archives/hc18/2_Mon/HC18.S2/HC18.S2T1.pdf) (PDF)

## See Also

- [Memory Order and Atomic Operations](memory_model_and_atomics.md): barriers, which do not replace a flush
- [Cores Compared](cores_compared.md): cache sizes and latencies of all cores
- [Performance](performance.md): loops, prefetch, misses
- [Memory Management Unit](mmu.md): where the attributes come from
- [Memory](../03_exec/memory.md): allocation for devices
- [PCI Drivers](../14_driver_development/pci_drivers.md): the complete DMA sequence, and the recipe for a descriptor ring
- [Drivers Across Machines](../14_driver_development/drivers_across_machines.md): the differences of this article and of the bus, machine by machine
- [PowerPC for AmigaOS 4](powerpc_for_os4.md): line size, alignment, `dcbz`

[^onlyfirst]: Disassembly of the kernels of exec 53.89, 54.30 and 54.57 for the three machines; addresses in the table in "A Defect: `CACRF_ClearI` Alone Writes Back One Line".
[^lines]: 603e to G4: Linux `cpu_specs_book3s_32.h`; 440 and 460: Linux `cpu_specs_44x.h`; e5500: e5500 Core Reference Manual Rev. 4, §5.1, and measured on the emulated X5000. PA6T, and the comparison with the other cores: step of the cache loops in the 54.57 kernels, 32 for A1, Pegasos II, Classic, Sam440 and Sam460, 64 for X1000 and X5000.
[^x5000caches]: e5500 Core Reference Manual Rev. 4, §5.1, §5.5.2, §5.9.1; the size of the L2 and the platform caches: P5020 manual, sections 1.7.1 and 8.1; the fabric: section 9.1.
[^m]: The attribute: EREF 2.0, §6.4. Page tables read on the emulated X5000, Pegasos II, Sam460ex and Classic system.
[^instr]: The table: EREF 2.0, §5. `dcbst` and `dcbi` on the e5500: e5500 Core Reference Manual Rev. 4, Table 3-36, Table 3-42 and §5.6.3.
[^dcbz]: 64 bytes measured on the emulated X5000; a compatibility bit of the e5500, `L1CSR0[DCBZ32]`, reduces it to 32 (e5500 Core Reference Manual Rev. 4, Table 3-36, also for the alignment exception). For the X1000 our conclusion from the line size. Use in the kernels: disassembly of 53.89, 54.30 and 54.57.
[^sequence]: EREF 2.0, §6.4.7.2, and the disassembled kernels.
[^whocalls]: Named in the autodoc, `exec.doc/CacheClearE`.
[^flags]: Disassembly. The table: kernels of exec 54.57. The rounding and the way into the HAL: X5000 54.30 at 0x01042C44 and 0x01008648. The faulty loop: X5000 54.57 at 0x010044C0.
[^clearipic]: Four lines are an example. Drawn from the code of the 54.57 kernels; the course of the lower case is our conclusion, not reproduced.
[^clearu]: Disassembly of exec 54.30 for the X5000: `CacheClearU()` at 0x010429A8 and 0x01003700, the entry for 68k code at 0x01042D7C.
[^coherent]: A1: Linux commit for the AmigaOne platform and `Kconfig.cputype`. Sam: `Kconfig.cputype`. X1000: P.A. Semi at Hot Chips 18, and the disassembled kernel. X5000, the switches: P5020 manual, sections 18.6.27 (PCI Express), 21.3.8 with tables 21-4 and 21-9 (SATA) and 16.3.32 (USB); U-Boot 2014.04, [`fsl_pci_init.c`](https://github.com/u-boot/u-boot/blob/v2014.04/drivers/pci/fsl_pci_init.c), function `set_inbound_window()`; what the drivers write: x5000-emu, `docs/x5000-peripherals.md` §8.4 and §9.6.1. Kernels of X5000, Pegasos II and Classic: disassembly.
[^promise]: `exec.doc/StartDMA` ("The following conditions are guaranteed to be met", and "All addresses given in the array are physical") and `exec.doc/GetDMAList`. The tags of an allocation: `exec.doc/AllocVecTagList`; `AVT_PhysicalAlignment` sets the alignment of the physical address, nothing sets its range.
[^busaddr]: X5000: x5000-emu, `docs/os4-pcie.md` §8 and §13. Sam460ex: [Sam460ex](../01_hardware/sam460ex/sam460ex.md#address-map) and the list of [what is not known about its software](../14_driver_development/machine_sam460ex.md#what-is-not-known-about-the-software). Pegasos II: [Pegasos II](../14_driver_development/machine_pegasos2.md#what-is-not-known-about-the-software). X1000: [AmigaOne X1000](../14_driver_development/machine_x1000.md#what-is-not-known). Classic: [Programming a Classic Amiga](../14_driver_development/machine_classic.md#unknown-or-not-tested). The 2 GB: the board articles, and for the X5000 [Address Map](../01_hardware/x5000/address_map.md#physical-addresses).
[^mmuiface]: Prototypes: `interfaces/exec.h`. Supervisor mode, the attributes and the remark on 53.42: `exec.doc`, entries `MMU/MapMemory`, `MMU/SetMemoryAttrs`, `MMU/GetMemoryAttrs`. Physical addresses of the devices: [PCI Express](../01_hardware/x5000/pcie.md#the-three-address-spaces) and [Sam460ex](../01_hardware/sam460ex/sam460ex.md#address-map). XTools: `setupX5000MemorySpace()` in `xena_x5000.c`, [source](https://svn.code.sf.net/p/xena-xtools/code/trunk/Source/); that it works on real boards is stated in the documentation of version 1.8. The kernel's own mapping call with the upper address bits in the attribute word: `kernel.debug` 54.57 at 0x01001934 to 0x01001968; x5000-emu, `docs/os4-pcie.md` §6.6 and §6.10, kernel 53.89.
[^cachereg]: x5000-emu, `docs/os4-boot-chain.md` §5.12 (disassembly of the loader, with the remark that its third write goes to `L2CSR0` where `L1CSR1` was meant) and §6.8.4 (log of the debug kernel 53.89 on the emulated X5000). Names of the registers and bits: e5500 Core Reference Manual Rev. 4, tables 2-13, 2-14 and 2-19, and section 2.14.1 for the bit that is not implemented. The row for `CacheClearU()`: disassembly of the kernels 53.89 and 54.30, as cited in the linked article.
[^startdma]: Disassembly, for heap memory: X5000 54.30 at 0x01051598 and 0x010519B4; the kernels of all other machines, 54.30 and 54.57, use the same flags.
[^dmaflags]: Meaning of the flags: `exec/execbase.h`; effect: disassembly as before. `CachePreDMA()`: `exec.doc/CachePreDMA`, and exec 54.30 at 0x01042EC0.
[^sharedpic]: Case 1 is drawn for the kernels of A1, Pegasos II, Classic and Sam, case 2 for the X5000, all 54.57. The instructions are read from the kernels, the course of events is concluded from them.
[^overlap]: `exec.doc/CachePreDMA`; HAL functions of A1, Sam460, X1000 and X5000 disassembled, 54.57. Alignment: `exec.doc/AllocVecTagList`.
[^example]: Run with exec 54.30 on the emulated X5000, Pegasos II and Sam460ex, and with 53.70 on an emulated Classic system. That `CacheClearE()` works with interrupts disabled, as pitfall 3 says, is read from the kernels.
[^e500]: e5500 Core Reference Manual Rev. 4, comparison of cache block sizes.
[^compdma]: 3.x: `exec.doc` of the [NDK 3.2](https://aminet.net/dev/misc/NDK3.2.lha). Linux: [`__builtin___clear_cache()`](https://gcc.gnu.org/onlinedocs/gcc/Other-Builtins.html) of GCC, [`dma-api.rst`](https://github.com/torvalds/linux/blob/master/Documentation/core-api/dma-api.rst), [`dma-api-howto.rst`](https://github.com/torvalds/linux/blob/master/Documentation/core-api/dma-api-howto.rst). Windows: [`FlushInstructionCache()`](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-flushinstructioncache), [`MapTransfer()`](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nc-wdm-pmap_transfer), [`FlushAdapterBuffers()`](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nc-wdm-pflush_adapter_buffers), [`AllocateCommonBuffer()`](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nc-wdm-pallocate_common_buffer). x86: [Intel SDM](https://cdrdv2-public.intel.com/825743/325462-sdm-vol-1-2abcd-3abcd-4.pdf), volume 3, section 12.6.
