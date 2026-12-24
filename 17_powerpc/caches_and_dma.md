[← Home](../README.md) · [PowerPC](README.md)

# Caches and DMA — Lines, Coherency, CacheClearE, StartDMA

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE on all PowerPC models; kernels of exec 54.30 and 54.57 disassembled for seven machines, 53.89 where named; the example was run with exec 54.30 on the emulated AmigaOne X5000, Pegasos II and Sam460ex and with 53.70 on an emulated Classic system

## Overview

A program writes ten instructions into memory and calls `CacheClearE()` with the flag `CACRF_ClearI`, "clear the instruction cache". On a G4 the kernel first writes all changed data lines back to memory, then discards the old instructions, and the new code runs. On an X5000, a Sam440 and a Sam460 the same call writes back **only the first cache line** `[RE]`. The loop in the kernel compares a register with itself and ends after one round. The instructions behind the first line may still be in the data cache, where the instruction fetch does not look.

With a second flag, `CACRF_ClearD`, the kernel takes another path, and everything works on all machines. That is the practical rule of this article. The defect also shows what the subject is about: a cache error depends on the core, on the length and on what the cache happened to do before. It does not show up on an emulator, and often not on the developer's own board.

Three things need care, and nothing else does:

1. code that a program writes itself,
2. memory that a device reads or writes (DMA, direct memory access),
3. data placed so that several users share a line.

---

## Lines and Levels

A cache does not hold bytes, it holds *lines*. Every cache instruction and every defect in this article works on whole lines.

| Core | Line | Source |
|---|---|---|
| 603e, 604e, 750 (G3), 7450 family (G4) | 32 bytes | `[Web]` [1] |
| 440EP, 440EPx, 460EX | 32 bytes | `[Web]` [2] |
| PA6T (X1000) | 64 bytes | `[RE]` X1000 kernel 54.57, step of its cache loops |
| e5500 (X5000) | 64 bytes | `[Manual]` e5500 Core Reference Manual Rev. 4, §5.1; `[Live]` |

The kernels use the same values as the step of their loops: 32 in those for A1, Pegasos II, Classic, Sam440 and Sam460, 64 in those for X1000 and X5000 `[RE]` 54.57. A program asks with `GCIT_CacheLineSize`.

### The X5000

| Level | Size | Organization | Coherent |
|---|---|---|---|
| L1 data | 32 KiB | 8 ways | yes, MESI protocol |
| L1 instructions | 32 KiB | 8 ways | **no**; only `icbi` reaches it |
| L2, one per core | 512 KiB in the P5020 | 8 ways, instructions and data | data yes, instruction lines **no** |

`[Manual]` (e5500 Core Reference Manual Rev. 4, §5.1, §5.5.2, §5.9.1). Behind them the chip has platform caches in front of the memory controllers. They belong to memory and need no attention from software.

The word "coherent" has a limit. The hardware watches a page's accesses only if the page has the attribute M, *memory coherence required* `[Manual]` (EREF 2.0, §6.4). The page table of the X5000 has M set for PCI memory, but not for the heap; the heap of the emulated Pegasos II, Sam460ex and Classic system has no M either `[Live]` ([Virtual Memory](../03_exec/virtual_memory_pager.md#the-page-table)). ExecSG does not rely on the hardware for ordinary memory. It writes caches back by software, and so must you, through its functions.

---

## The Instructions

| Instruction | Effect on the line | Privileged |
|---|---|---|
| `dcbst` | write back if modified; the line may stay | no |
| `dcbf` | write back if modified, then discard | no |
| `dcbi` | discard **without** writing back | yes |
| `dcbz` | set the line to zero without reading memory | no |
| `icbi` | discard the instruction line | no |
| `dcbt` | hint: will be read soon | no |

`[Manual]` (EREF 2.0, §5)

Differences between the cores decide which code is portable:

- The e5500 executes `dcbst` exactly as `dcbf`, so the line is gone afterwards. `[Manual]` (e5500 Core Reference Manual Rev. 4, Table 3-36)
- `dcbi` on the e5500 discards if the page has M = 0. With M = 1 it writes back like `dcbf`. `[Manual]` (same manual, §5.6.3)
- `dcbz` clears 64 bytes on the X5000 `[Live]`. The e5500 has a compatibility bit that reduces it to 32, `L1CSR0[DCBZ32]`. It raises an alignment exception in write-through and caching-inhibited memory, such as video memory. `[Manual]` (same manual, Table 3-36). For the X1000, 64 bytes follow from its line size `[Inferred]`.
- Old code with a step of 32 bytes clears twice as much as it wants on a 64-byte core. `dcbz` is therefore missing in the X1000 and X5000 kernels, and present in the others `[RE]` 53.89, 54.30, 54.57.

All except `dcbi` work in user mode, but there is rarely a reason to use them directly. `dcbz` for clearing large blocks is an exception, with the line size asked from the system; the function `Clear()` in [PowerPC for AmigaOS 4](../01_hardware/powerpc_for_os4.md) does it.

---

## Code That a Program Writes

Data and instructions have separate first-level caches. The path of a new instruction:

```mermaid
flowchart LR
    CPU["store instruction"] --> D["L1 data cache"]
    D -->|"1. dcbf or dcbst"| M["L2 or memory"]
    M -->|"4. next fetch"| I["L1 instruction cache"]
    I --> F["fetch unit"]
    X["old copy of the line"] -.->|"2. icbi removes it"| I
    Q["instructions fetched ahead"] -.->|"3. isync discards them"| F
```

The complete sequence is `dcbst` (or `dcbf`), `sync`, `icbi`, `sync`, `isync` `[Manual]` (EREF 2.0, §6.4.7.2). For a longer range the kernel runs `dcbst` over all lines, then one `sync`, then `icbi` over all lines, then `sync` and `isync` `[RE]`. None of the steps can be left out. The first `sync` waits for the write-back, the second for the invalidation.

`IExec->CacheClearE(address, length, caps)` does this. `LoadSeg()`, `MakeLibrary()` and `SetFunction()` do it themselves `[AutoDoc]` `exec.doc/CacheClearE`. A just-in-time compiler, a trampoline generator and a program that patches code must call it.

### What the Kernel Does With the Flags

`CacheClearE()` enters supervisor mode, disables interrupts, and calls one function of the HAL (hardware abstraction layer). It rounds the start down and the end up to whole lines `[RE]` X5000 54.30 at 0x01042C44 and 0x01008648.

| Flags | A1, Pegasos II, Classic | Sam440, Sam460 | X1000 | X5000 |
|---|---|---|---|---|
| `ClearD` | `dcbf` | `dcbf` | `dcbf` | `dcbf` |
| `InvalidateD` | `dcbi` | `dcbi` | **ignored** | `dcbf` |
| `ClearI` | `dcbst`, `icbi` | `dcbst` **first line only**, `icbi` | `dcbst`, `icbi` | `dcbst` **first line only**, `icbi` |
| `ClearD` + `ClearI` | `dcbf`, `icbi` | `dcbf`, `icbi` | `dcbf`, `icbi` | `dcbf`, `icbi` |

`[RE]` kernels 54.57. The names stand for `CACRF_ClearD` and so on.

The faulty loop, X5000 54.57 at 0x010044C0:

```asm
1:      dcbst   0,r3
        add     r3,r3,r5        /* next line                       */
        cmplw   r4,r4           /* end against end: always "equal" */
        blt     1b              /* never taken                     */
        msync
        blr
```

In the kernels for A1, Pegasos II, Classic and X1000 the comparison is `cmplw r3,r4`, which is right. What the faulty loop leaves behind, for new code that covers four lines:

<img src="assets/clear_i_first_line.svg" width="980" alt="New code over four cache lines. With ClearD and ClearI all four lines are written back and fetched as new. With ClearI alone on X5000, Sam440 and Sam460 only line 1 reaches memory, and lines 2 to 4 are fetched with their old contents">

*Four lines are an example. Drawn from the code of the kernels 54.57 `[RE]`; the course of the lower case is `[Inferred]`, not reproduced. A line that the cache has written back by itself in the meantime is new in memory too.*

| Kernel | 53.89 | 54.30 | 54.57 |
|---|---|---|---|
| Sam440 | 0x01013524 | 0x01007D18 | 0x01007D2C |
| Sam460 | 0x010109A0 | 0x01003EF4 | 0x01003F08 |
| X5000 | 0x01001598 | 0x010041D4 | 0x010044C0 |

`[RE]` addresses of the faulty loop in the stock kernels

The failure was read from the code and not reproduced: the emulator keeps no separate caches. It is listed as [K11](../13_diagnostics/known_defects.md#k11-cachecleare-for-generated-code). Its range is limited. It needs `ClearI` without `ClearD`, new code longer than one line, and a line that the cache has not written back by itself in the meantime.

**A length of -1** stands for everything and leads to `CacheClearU()`. On the X5000 this invalidates the whole L1 instruction cache, reads 64 KiB to displace the data cache, executes `dcbf` over the same 64 KiB and flushes the L2 cache, all with interrupts disabled `[RE]` 54.30 at 0x010429A8 and 0x01003700.

**68k code** can be translated already. Calls from emulated programs go through functions of their own, which also tell Petunia to discard its translation `[RE]` 54.30 at 0x01042D7C. See [Petunia](../04_executables/petunia_68k.md).

---

## Memory for Devices

A device reads and writes memory without the CPU. Two things go wrong when nobody cares about the caches:

- **Memory to device:** the newest data is still in the data cache. The device reads old bytes.
- **Device to memory:** an old line in the cache hides what the device wrote. Worse, if that line was modified, it is written back later and destroys the new data.

Whether the hardware prevents this depends on the machine.

| Machine | Does the hardware keep DMA and caches consistent? |
|---|---|
| A1 (Articia S) | No. The Linux port had to use uncached memory for DMA, because of design flaws in the north bridge `[Web]` [3], [4] |
| Sam440, Sam460 | Linux treats the whole 44x family as not coherent `[Web]` [4] |
| X1000 | The chip has a coherent connection between I/O and the cores `[Web]` [5]. The kernel agrees: it ignores `InvalidateD` `[RE]` |
| X5000 | Depends on the device. The SATA descriptors have a bit for snooping in each entry; the USB driver sets the snoop windows of its controller to 0, which should mean no coherence `[Inferred]` (x5000-emu, `docs/x5000-peripherals.md` §8.4, §9.6.1). For PCI Express it is not known. The kernel writes caches back in any case `[RE]` |
| Pegasos II, Classic | No source found. The kernels treat them like the A1 `[RE]` |

A driver does not have to know this table. `StartDMA()` and `EndDMA()` do what the machine needs.

### What StartDMA and EndDMA Do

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

`[RE]` heap memory, X5000 54.30 at 0x01051598 and 0x010519B4. The kernels of all other machines, 54.30 and 54.57, use the same flags. The differences lie only in the HAL functions of the table above.

| Flag | Meaning `[SDK]` `exec/execbase.h` | Effect |
|---|---|---|
| `DMAF_ReadFromRAM` | transfer from memory to the device | write back before; nothing after |
| `DMAF_NoModify` | the transfer did not change memory | nothing after |
| `DMAF_Continue` | continuation of an earlier call | no cache operation in `StartDMA()` |

Why is the cache cleaned a second time after the transfer? Between the two calls the CPU may load lines of the buffer again, by a speculative load or because somebody touches a neighboring variable. Those copies are old `[Inferred]`.

`CachePreDMA()` is obsolete since V50 `[AutoDoc]` `exec.doc/CachePreDMA`. It still works: it calls the same function as `StartDMA()` and returns only the first fragment `[RE]` 54.30 at 0x01042EC0.

### Whole Lines Only

The start and the end of the buffer are rounded **outward** to whole lines. If the buffer begins in the middle of a line, the first line also holds somebody else's data, for example a list header that the CPU modifies. While the device works, this line can exist twice, in the cache and in memory, with different contents:

<img src="assets/shared_cache_line_dma.svg" width="980" alt="Cache copy and memory copy of one line in three steps: with dcbi before the transfer the modified header is discarded; with dcbf after the transfer the old buffer bytes overwrite the data of the device">

*Case 1 is drawn for the kernels of A1, Pegasos II, Classic and Sam, case 2 for the X5000 `[RE]` 54.57. The course of both cases is `[Inferred]` from the instructions, not reproduced.*

- `dcbi` before the transfer (A1, Pegasos II, Classic, Sam) discards the modified header. A store has disappeared.
- `dcbf` after the transfer (X5000), with the header modified in the meantime, writes the *whole* line back, together with the old bytes of the buffer. Data from the device has disappeared.

Both follow from the instructions in the kernels and were not reproduced `[Inferred]`. The autodoc of `CachePreDMA()` says the opposite: care has been taken that activities on overlapping cache lines do not harm data `[AutoDoc]` `exec.doc/CachePreDMA`. The HAL functions examined for A1, Sam460, X1000 and X5000 contain no special treatment of the first and last line `[RE]` 54.57.

Both happen in memory that looks unrelated. So a DMA buffer starts on a line and its size is a multiple of the line. Take the size from `GCIT_CacheLineSize`; 64 is right for all present machines. `AVT_Alignment` gives the start `[AutoDoc]` `exec.doc/AllocVecTagList`.

### Descriptors in Memory

A ring of descriptors is written by the CPU and by the device all the time, and `StartDMA()` for each change is too expensive. The choices:

| Method | Advantage | Price |
|---|---|---|
| `CacheClearE(desc, size, CACRF_ClearD)` after each write and before each read | works everywhere with one kind of memory | one descriptor per line at least, or two owners share a line |
| Memory mapped as caching-inhibited | no flush at all; what Linux does on machines without coherency | needs `MMUIFace`; every access is slow |
| Trust in coherent hardware | fastest | only for a driver of one machine, with M set in the page |

For the first method: `CACRF_ClearD` before a read writes back a line that you have modified. Never write to a descriptor that the device owns.

---

## Example

The program generates a small function three times at the same address and prepares a buffer for a device. It was run with exec 54.30 in the emulator:

```text
cache line 64 bytes
generated code returned 100
generated code returned 101
generated code returned 102
1536 bytes at 0x6adbc000, 1 fragment(s)
```

This shows that the calls are right. It does not prove that the flush is needed: the emulator would run the new code without it.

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

## When to Call What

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

## Pitfalls

### Only ClearI for generated code

```c fragment
IExec->CacheClearE(code, size, CACRF_ClearI);                   /* wrong */
IExec->CacheClearE(code, size, CACRF_ClearD | CACRF_ClearI);    /* right */
```

A fragment, because it shows the two calls only. The first one is right by the documentation and works on G3, G4 and PA6T. On 440, 460EX and e5500 it hits the defect described above.

### InvalidateD to save time

`CACRF_InvalidateD` looks like the cheap choice before a device writes. On machines with `dcbi` it throws away modified data of neighbors, on the X1000 it does nothing at all. **Right**: `StartDMA()`, with a buffer of whole lines.

### Clearing megabytes in one call

`CacheClearE()` works through the range with interrupts disabled `[RE]`. For 16 MiB on the X5000 that means 262,144 `dcbf` instructions without an interrupt. **Right**: call it in pieces, for example of 64 KiB.

### Two structures in one line

A structure allocated with 32-byte alignment because "a line has 32 bytes" shares its line with a neighbor on X1000 and X5000. **Right**: ask for the size at run time.

### dcbz on a bitmap

A fast clear routine that uses `dcbz` causes an alignment exception as soon as the bitmap lies in video memory. The kernel emulates the instruction, one slow exception per line, and its emulation clears 32 bytes; see [PowerPC for AmigaOS 4](../01_hardware/powerpc_for_os4.md).

### Testing on the emulator only

An emulator without cache simulation passes every program in this article, with and without the calls. Cache errors must be found by reading the code, or on a board.

---

## What a 3.x or Linux Programmer Will Get Wrong

- **From 3.x:** `CacheClearU()` after `LoadSeg()` "to be safe" is unnecessary, and on the X5000 it flushes three caches with interrupts off.
- **From 3.x:** `CachePreDMA()` in a loop with `DMA_Continue` still compiles. New code uses `StartDMA()`.
- **From 3.x:** `MEMF_CHIP` never meant "uncached for the device" on OS 4. There is no memory type for DMA. All memory is cached, and the functions make it safe.
- **From Linux:** `dma_map_single()` is `StartDMA()` plus `GetDMAList()`, `dma_unmap_single()` is `EndDMA()`. `dma_alloc_coherent()` has no counterpart.
- **From x86:** instruction caches follow stores there. On PowerPC the software does it.

---

## What Is Not Known

- Effect of the `dcbst` defect on real boards: not measured.
- Cache functions of the A1222 kernel: not available for this article. Its e500v2 cores have lines of 32 bytes, unlike the e5500 `[Manual]` (e5500 Core Reference Manual Rev. 4, comparison of cache block sizes).
- Whether DMA is coherent on Pegasos II and Classic boards.
- Cost of a flush on hardware.

---

## References

- `[Manual]` EREF 2.0, §5, §6.4; e5500 Core Reference Manual Rev. 4, §5.1, §5.5, §5.6.3, §5.9.1, Table 3-36
- `[AutoDoc]` SDK 54.25, `exec.doc`: `CacheClearE`, `CacheClearU`, `CachePreDMA`, `StartDMA`, `GetDMAList`, `EndDMA`
- `[SDK]` `exec/execbase.h`, `exec/exectags.h`
- [1] [Linux `cpu_specs_book3s_32.h`](https://github.com/torvalds/linux/blob/master/arch/powerpc/kernel/cpu_specs_book3s_32.h): line sizes of 603e to 7447A
- [2] [Linux `cpu_specs_44x.h`](https://github.com/torvalds/linux/blob/master/arch/powerpc/kernel/cpu_specs_44x.h)
- [3] [Linux commit for the AmigaOne platform](https://github.com/torvalds/linux/commit/54b318aa5211ab7bba617a27d9cbd7fd759dcfd0)
- [4] [Linux `Kconfig.cputype`](https://github.com/torvalds/linux/blob/master/arch/powerpc/platforms/Kconfig.cputype): the option for caches that are not coherent depends on 44x, AMIGAONE and others
- [5] [P.A. Semi at Hot Chips 18](https://old.hotchips.org/wp-content/uploads/hc_archives/hc18/2_Mon/HC18.S2/HC18.S2T1.pdf) (PDF)

## See Also

- [Memory Order and Atomic Operations](memory_model_and_atomics.md): barriers, which do not replace a flush
- [Cores Compared](cores_compared.md): cache sizes and latencies of all cores
- [Performance](performance.md): loops, prefetch, misses
- [Memory Management Unit](mmu.md): where the attributes come from
- [Memory](../03_exec/memory.md): allocation for devices
- [PCI Drivers](../14_driver_development/pci_drivers.md): the complete DMA sequence
- [PowerPC for AmigaOS 4](../01_hardware/powerpc_for_os4.md): line size, alignment, `dcbz`
