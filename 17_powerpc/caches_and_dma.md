[← Home](../README.md) · [PowerPC](README.md)

# Caches and DMA — Generated Code and Buffers for Devices

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE on all PowerPC models; the kernels differ, and the text says where

A program writes ten instructions into memory and calls `CacheClearE()` with the flag `CACRF_ClearI`, "clear the instruction cache". On a G4 the kernel writes all changed data lines back to memory, then discards the old instructions, and the new code runs. On an X5000, a Sam440 or a Sam460 the same call writes back **only the first cache line**. The loop in the kernel compares a register with itself and ends after one round, so the rest of the new code may still sit in the data cache, where the instruction fetch does not look.[^onlyfirst]

Add a second flag, `CACRF_ClearD`, and the kernel takes another path that works on every machine. Always pass both. The defect is also typical of the subject: cache errors depend on the core, on the length and on what the cache happened to do before. An emulator that has no caches never shows them, and the developer's own board often does not either.

Most programs can forget that caches exist. You have to think about them when you generate code, when a device reads or writes your memory, and when two users of the same data share a cache line.

---

## A Cache Holds Lines, Not Bytes

Everything below works on whole *lines*. Flush four bytes, and you flush the 32 or 64 bytes around them, whoever they belong to.

| Core | Line |
|---|---|
| 603e, 604e, 750 (G3), 7450 family (G4) | 32 bytes |
| 440EP, 440EPx, 460EX | 32 bytes |
| PA6T (X1000) | 64 bytes |
| e5500 (X5000) | 64 bytes |

The kernels step through memory with the same numbers. A program asks for the value with `GCIT_CacheLineSize` instead of building it in.[^lines]

### Two Caches That Do Not Talk to Each Other

On the X5000 each core has three caches:

| Level | Size | Organization | Coherent |
|---|---|---|---|
| L1 data | 32 KiB | 8 ways | yes, MESI protocol |
| L1 instructions | 32 KiB | 8 ways | **no**; only `icbi` reaches it |
| L2, one per core | 512 KiB in the P5020 | 8 ways, instructions and data | data yes, instruction lines **no** |

Behind them the chip has platform caches in front of the memory controllers. They belong to memory and need no attention from software.[^x5000caches]

Even the "yes" in the last column has a condition. The hardware watches accesses to a page only if the page carries the attribute M, *memory coherence required*, and AmigaOS sets M for PCI memory on the X5000 but not for the heap. The heaps of the other systems we looked at have no M either ([Virtual Memory](../03_exec/virtual_memory_pager.md#the-page-table)).[^m] ExecSG does not rely on the hardware for ordinary memory. It writes caches back by software, and so must you, through its functions.

---

## The Instructions Underneath

| Instruction | Effect on the line | Privileged |
|---|---|---|
| `dcbst` | write back if modified; the line may stay | no |
| `dcbf` | write back if modified, then discard | no |
| `dcbi` | discard **without** writing back | yes |
| `dcbz` | set the line to zero without reading memory | no |
| `icbi` | discard the instruction line | no |
| `dcbt` | hint: will be read soon | no |

The cores take liberties with this table. The e5500 executes `dcbst` exactly as `dcbf`, so the line is gone afterwards. Its `dcbi` discards only if the page has M = 0; with M = 1 it writes back like `dcbf`.[^instr]

The instruction that breaks old programs is `dcbz`. It clears one line, which means 64 bytes on the X5000, and by its line size also on the X1000. Code written for a G3 or G4 walks forward in steps of 32 and clears twice as much as it wants. The authors of the kernel avoided the problem: `dcbz` is used in the kernels for 32-byte machines and missing in those for the X1000 and X5000. A second trap is the memory type. In write-through and caching-inhibited memory, such as video memory, `dcbz` raises an alignment exception.[^dcbz]

All of these except `dcbi` work in user mode, but there is rarely a reason to use them directly. Clearing large blocks with `dcbz` is the exception, with the line size asked from the system; the function `Clear()` in [PowerPC for AmigaOS 4](../01_hardware/powerpc_for_os4.md) does it.

---

## Code That a Program Writes

To the processor, a new instruction is data at first. It enters the L1 data cache, and it has to travel from there to a place where the instruction cache can fetch it:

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

### What the Kernel Does With the Flags

`CacheClearE()` enters supervisor mode, disables interrupts, rounds the start down and the end up to whole lines, and calls one function of the HAL (hardware abstraction layer). That function is different on each machine, and so is the meaning of the flags. The names stand for `CACRF_ClearD` and so on:[^flags]

| Flags | A1, Pegasos II, Classic | Sam440, Sam460 | X1000 | X5000 |
|---|---|---|---|---|
| `ClearD` | `dcbf` | `dcbf` | `dcbf` | `dcbf` |
| `InvalidateD` | `dcbi` | `dcbi` | **ignored** | `dcbf` |
| `ClearI` | `dcbst`, `icbi` | `dcbst` **first line only**, `icbi` | `dcbst`, `icbi` | `dcbst` **first line only**, `icbi` |
| `ClearD` + `ClearI` | `dcbf`, `icbi` | `dcbf`, `icbi` | `dcbf`, `icbi` | `dcbf`, `icbi` |

Read the `ClearI` row again. On three machines the first step stops after one line, and this is the loop that does it on the X5000:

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

We read the failure from the code and have not seen it happen, because the emulator keeps no separate caches. It takes `ClearI` without `ClearD`, new code longer than one line, and a line that is still waiting in the cache. The list of [Known Defects](../13_diagnostics/known_defects.md#k11-cachecleare-for-generated-code) has it as K11.

### Everything at Once, and Emulated Code

A length of -1 stands for all memory and leads to `CacheClearU()`. On the X5000 this invalidates the whole L1 instruction cache, reads 64 KiB to displace the data cache, executes `dcbf` over the same 64 KiB and flushes the L2 cache, all with interrupts disabled.

Emulated 68k programs that call the cache functions get functions of their own. Those also tell Petunia, the emulator, to discard its translation of the code. See [Petunia](../04_executables/petunia_68k.md).[^clearu]

---

## Memory for Devices

With DMA (direct memory access) a device reads and writes memory without asking the CPU. If the newest data is still in the data cache when a device reads, the device gets old bytes. In the other direction, an old line in the cache hides what the device wrote. Worse, if that line was modified, it is written back later and destroys the new data.

Whether the hardware prevents this depends on the machine, and for some of them nobody has said so in public:[^coherent]

| Machine | Does the hardware keep DMA and caches consistent? |
|---|---|
| A1 (Articia S) | No. The Linux port had to use uncached memory for DMA, because of design flaws in the north bridge |
| Sam440, Sam460 | Linux treats the whole 44x family as not coherent |
| X1000 | Yes: the chip has a coherent connection between I/O and the cores, and the kernel ignores `InvalidateD` |
| X5000 | Depends on the device. The SATA descriptors have a bit for snooping in each entry; the USB driver sets the snoop windows of its controller to 0, which should mean no coherence. For PCI Express it is not known. The kernel writes caches back in any case |
| Pegasos II, Classic | No source found. The kernels treat them like the A1 |

A driver does not have to know this table. `StartDMA()` and `EndDMA()` do what the machine needs.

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
| Memory mapped as caching-inhibited | no flush at all; what Linux does on machines without coherency | needs `MMUIFace`; every access is slow |
| Trust in coherent hardware | fastest | only for a driver of one machine, with M set in the page |

With the first method, remember that `CACRF_ClearD` before a read writes back a line that you have modified. Never write to a descriptor that the device owns.

---

## Example: Generated Code and a DMA Buffer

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

### Only `ClearI` for Generated Code

```c fragment
IExec->CacheClearE(code, size, CACRF_ClearI);                   /* wrong */
IExec->CacheClearE(code, size, CACRF_ClearD | CACRF_ClearI);    /* right */
```

A fragment, because it shows the two calls only. The first one is right by the documentation and works on G3, G4 and PA6T. On 440, 460EX and e5500 it flushes one line.

### `InvalidateD` to Save Time

`CACRF_InvalidateD` looks like the cheap choice before a device writes. On machines with `dcbi` it throws away modified data of neighbors, on the X1000 it does nothing at all. Use `StartDMA()`, with a buffer of whole lines.

### Clearing Megabytes in One Call

`CacheClearE()` works through the range with interrupts disabled. For 16 MiB on the X5000 that means 262,144 `dcbf` instructions without an interrupt. Call it in pieces, for example of 64 KiB.

### Two Structures in One Line

A structure allocated with 32-byte alignment because "a line has 32 bytes" shares its line with a neighbor on X1000 and X5000. Ask for the size at run time.

### `dcbz` on a Bitmap

A fast clear routine that uses `dcbz` causes an alignment exception as soon as the bitmap lies in video memory. The kernel emulates the instruction, one slow exception per line, and its emulation clears 32 bytes; see [PowerPC for AmigaOS 4](../01_hardware/powerpc_for_os4.md).

### Testing on the Emulator Only

An emulator without cache simulation passes every program shown here, with and without the calls. Cache errors must be found by reading the code, or on a board.

---

## What a 3.x or Linux Programmer Will Get Wrong

Coming from 3.x, you may call `CacheClearU()` after `LoadSeg()` "to be safe". It is unnecessary, and on the X5000 it flushes three caches with interrupts off. `CachePreDMA()` in a loop with `DMA_Continue` still compiles, but new code uses `StartDMA()`. And do not look for a memory type for DMA: `MEMF_CHIP` never meant "uncached for the device" on OS 4. All memory is cached, and the functions make it safe.

For a Linux programmer, `dma_map_single()` is `StartDMA()` plus `GetDMAList()`, and `dma_unmap_single()` is `EndDMA()`. `dma_alloc_coherent()` has no counterpart. If you come from x86, the surprise is the generated code: instruction caches follow stores there, while on PowerPC the software does it.

---

## What Is Not Known

How the `dcbst` defect behaves on real boards and what a flush costs on hardware has not been measured. Whether DMA is coherent on Pegasos II and Classic boards is open. The kernel of the A1222 was not available either; its e500v2 cores have lines of 32 bytes, unlike the e5500.[^e500]

---

## References

- EREF 2.0, §5, §6.4; e5500 Core Reference Manual Rev. 4, §5.1, §5.5, §5.6.3, §5.9.1, Table 3-36
- SDK 54.25, `exec.doc`: `CacheClearE`, `CacheClearU`, `CachePreDMA`, `StartDMA`, `GetDMAList`, `EndDMA`
- `exec/execbase.h`, `exec/exectags.h`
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
- [PCI Drivers](../14_driver_development/pci_drivers.md): the complete DMA sequence
- [PowerPC for AmigaOS 4](../01_hardware/powerpc_for_os4.md): line size, alignment, `dcbz`

[^onlyfirst]: Disassembly of the kernels of exec 53.89, 54.30 and 54.57 for the three machines; addresses in the table under "What the Kernel Does With the Flags".
[^lines]: 603e to G4: Linux `cpu_specs_book3s_32.h`; 440 and 460: Linux `cpu_specs_44x.h`; e5500: e5500 Core Reference Manual Rev. 4, §5.1, and measured on the emulated X5000. PA6T, and the comparison with the other cores: step of the cache loops in the 54.57 kernels, 32 for A1, Pegasos II, Classic, Sam440 and Sam460, 64 for X1000 and X5000.
[^x5000caches]: e5500 Core Reference Manual Rev. 4, §5.1, §5.5.2, §5.9.1.
[^m]: The attribute: EREF 2.0, §6.4. Page tables read on the emulated X5000, Pegasos II, Sam460ex and Classic system.
[^instr]: The table: EREF 2.0, §5. `dcbst` and `dcbi` on the e5500: e5500 Core Reference Manual Rev. 4, Table 3-36 and §5.6.3.
[^dcbz]: 64 bytes measured on the emulated X5000; a compatibility bit of the e5500, `L1CSR0[DCBZ32]`, reduces it to 32 (e5500 Core Reference Manual Rev. 4, Table 3-36, also for the alignment exception). For the X1000 our conclusion from the line size. Use in the kernels: disassembly of 53.89, 54.30 and 54.57.
[^sequence]: EREF 2.0, §6.4.7.2, and the disassembled kernels.
[^whocalls]: Named in the autodoc, `exec.doc/CacheClearE`.
[^flags]: Disassembly. The table: kernels of exec 54.57. The rounding and the way into the HAL: X5000 54.30 at 0x01042C44 and 0x01008648. The faulty loop: X5000 54.57 at 0x010044C0.
[^clearipic]: Four lines are an example. Drawn from the code of the 54.57 kernels; the course of the lower case is our conclusion, not reproduced.
[^clearu]: Disassembly of exec 54.30 for the X5000: `CacheClearU()` at 0x010429A8 and 0x01003700, the entry for 68k code at 0x01042D7C.
[^coherent]: A1: Linux commit for the AmigaOne platform and `Kconfig.cputype`. Sam: `Kconfig.cputype`. X1000: P.A. Semi at Hot Chips 18, and the disassembled kernel. X5000: x5000-emu, `docs/x5000-peripherals.md` §8.4 and §9.6.1; that a snoop window of 0 means no coherence is our conclusion. Kernels of X5000, Pegasos II and Classic: disassembly.
[^startdma]: Disassembly, for heap memory: X5000 54.30 at 0x01051598 and 0x010519B4; the kernels of all other machines, 54.30 and 54.57, use the same flags.
[^dmaflags]: Meaning of the flags: `exec/execbase.h`; effect: disassembly as before. `CachePreDMA()`: `exec.doc/CachePreDMA`, and exec 54.30 at 0x01042EC0.
[^sharedpic]: Case 1 is drawn for the kernels of A1, Pegasos II, Classic and Sam, case 2 for the X5000, all 54.57. The instructions are read from the kernels, the course of events is concluded from them.
[^overlap]: `exec.doc/CachePreDMA`; HAL functions of A1, Sam460, X1000 and X5000 disassembled, 54.57. Alignment: `exec.doc/AllocVecTagList`.
[^example]: Run with exec 54.30 on the emulated X5000, Pegasos II and Sam460ex, and with 53.70 on an emulated Classic system. That `CacheClearE()` works with interrupts disabled, as the pitfalls below say, is read from the kernels.
[^e500]: e5500 Core Reference Manual Rev. 4, comparison of cache block sizes.
