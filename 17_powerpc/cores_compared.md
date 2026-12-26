[← Home](../README.md) · [PowerPC](README.md)

# Cores Compared — Pipelines, Latencies, Caches, Kernel Files

<!-- type: reference -->

> **Applies to**: AmigaOS 4.1 FE on all supported machines; kernel files of FE Update 3 (exec 54.57)

## Overview

This page compares the nine PowerPC cores and core families that run AmigaOS 4, from the 603e of 1995 with two 16 KB caches to the e5500 of 2010 with three levels of cache.[^dates] A *core* is the part of a processor chip that executes instructions; the tables list its pipeline, latencies, caches, address translation and optional instructions, and the kernel file that serves it. The numbers are taken from the manuals and data sheets of the manufacturers; none of them was measured, and a "?" means that no source was found. What a program should do with the differences is in [PowerPC for AmigaOS 4](powerpc_for_os4.md), the machines are described in [Hardware Platforms](../00_overview/hardware_platforms.md), and [Performance](performance.md) applies the numbers to loops.

### Which Table Answers Which Question

| Question | Section |
|---|---|
| Which core is in my machine, and which kernel file belongs to it? | [Which Kernel for Which Core](#which-kernel-for-which-core) |
| Which properties must my program ask for at run time? | [Properties That Matter to a Program](#properties-that-matter-to-a-program) |
| How many instructions per cycle, how expensive is a wrong branch? | [Pipeline and Execution Units](#pipeline-and-execution-units) |
| How long does an add, a divide, a load take? | [Latencies](#latencies) |
| How large are the caches and the lines? | [Caches](#caches) |
| How much memory do the TLBs cover? | [Address Translation](#address-translation) |
| Does the core have this instruction? | [Instruction Set Differences](#instruction-set-differences) |

---

## Properties That Matter to a Program

What matters most when you write code fits into one picture:

<img src="assets/machines_code_properties.svg" width="1000" alt="Eight machines and their cores against cache line, FPU, vector unit, page table search, L2 cache and string instructions. X1000 and X5000 have 64-byte lines, only G4 machines and the X1000 have AltiVec, the A1222 has no FPU">

*No two columns split the machines in the same way, so ask for each property separately. "Emulated" means that the X5000 kernel completes string instructions after an exception.*[^picture]

The matching settings of the compiler are in [Which Options to Use](powerpc_for_os4.md#which-options-to-use).

---

## Which Kernel for Which Core

A kernel is built per machine, not per core. FE Update 3 brings seven of them, all with the version 54.57 and the date 29.7.2023:[^kernels]

| Folder in the archive | Machines | Core | CPU names in the kernel | MMU code | AltiVec code |
|---|---|---|---|---|---|
| `KickstartClassic` | Amiga 1200, 3000, 4000 with PowerPC board | 603e, 604e | 603e, 604e | hash table; software reload for the 603e | no |
| `KickstartA1` | AmigaOne SE, XE, Micro-A1 | 750CXe, 750FX, 750GX, 744x, 745x | 750 CXe, FX, GX; "7441/7451 Vger", "7445/7455 Apollo", "7447/7457 Apollo", 7447A | hash table, BATs | yes |
| `KickstartPeg2` | Pegasos II | 750CXe, 7447 | the same list as A1 | the same | yes |
| `KickstartSam440` | Sam440ep, Sam440ep-flex | 440EP | PPC440EP, PPC460EX | software TLB | no |
| `KickstartSam460` | Sam460ex, Sam460cr, AmigaOne 500 | 460EX | PPC440EP, PPC460EX | software TLB | no |
| `KickstartX1000` | AmigaOne X1000 | PA6T | PA6T-1682M | hash table with segment buffer (SLB) | yes |
| `KickstartX5000` | AmigaOne X5000/20, X5000/40 | e5500 | "P10XX (E500 core)", "P5020 (E5500 core)", "P5040 (E5500 core)" | software TLB, two arrays | no |
| `KickstartA1222` | A1222 | e500v2 | no kernel in this archive | – | – |

Do not read support out of the names. The Sam440 kernel knows the name of the 460EX and the reverse, and the X5000 kernel knows the e500, but the rest of each kernel is written for its board. For the same reason a kernel file cannot be moved between machines, although the version is the same everywhere. The file says where it belongs, for example "AmigaOne X5000 release".

In the other direction, one kernel can serve several cores. The A1 kernel has separate start-up code for the 750CXe, 750FX, 750GX and the 74xx variants, and separate code for the second-level cache of "745x", "750CX(e)", "750GX" and "750FX".

A program learns the core with `GetCPUInfoTags()`: `GCIT_Family`, `GCIT_Model`, `GCIT_Version`. An example is in [PowerPC for AmigaOS 4](powerpc_for_os4.md#example-ask-once-then-choose).

---

## Pipeline and Execution Units

A pipeline works on several instructions at once, each in a different stage. The first column of numbers says how many can start or finish per cycle. It is a limit, not a promise. An instruction that needs the result of its neighbor waits on any of these cores, and so do two instructions that need the same single unit. Most of the cores let an instruction overtake an older one only within a short queue. The e5500, for example, dispatches in program order and issues integer instructions and loads out of order from the two lowest entries of a queue of four.[^pipeline]

The row of the e5500, the core of the X5000, as a picture:

```mermaid
flowchart TB
    BT["Branch target buffer: 512 entries with history.<br/>After a wrong prediction: 5 cycles until<br/>the next instruction executes"] -.-> F1
    F1["Fetch 1"] --> F2["Fetch 2:<br/>up to 4 instructions per cycle"]
    F2 --> D["Dispatch: in program order,<br/>up to 2 per cycle"]
    D --> Q["Issue queue of 4 for<br/>integer instructions and loads:<br/>the 2 lowest entries may<br/>leave out of order"]
    D --> FQ["Floating-point<br/>instructions"]
    subgraph EX["Execute"]
        SU["2 simple integer units"]
        CU["1 complex integer unit"]
        LS["1 load/store unit,<br/>3 stages, fully pipelined"]
        FP["1 FPU, fully pipelined"]
    end
    Q --> SU
    Q --> CU
    Q --> LS
    FQ --> FP
    SU --> C["Complete:<br/>up to 2 per cycle,<br/>14 instructions in flight"]
    CU --> C
    LS --> C
    FP --> C
    C --> W["Write-back"]
```

*Four instructions are fetched per cycle, but only two are dispatched and two completed. The other narrow places are the units that exist once: complex integer, load/store and FPU. The branch unit is not drawn.*

| Core | Instructions per cycle | Stages, short integer instruction | Order of execution | Integer units | FPU | Vector unit | Instructions in flight (completion queue) |
|---|---|---|---|---|---|---|---|
| 603e | 3 issued (2 + 1 branch), 2 completed from the queue | ? | out of order, in-order completion | 1, plus add and compare in the system unit | 1 | – | 5 |
| 604e | 4 issued, 4 completed | 6 | out of order | 2 simple, 1 complex | 1, 3 stages | – | 16 |
| 750 | 2 + 1 branch | 4 | out of order | 2 | 1, 3 stages | – | 6 |
| 744x, 745x | 3 + 1 branch | 7 | out of order | 3 simple, 1 complex | 1, 5 stages | AltiVec, 4 units, 2 issued | 16 |
| 440EP, 460EX | 2 | 7 | out of order: the second of two waiting instructions may be issued first | 2 (one simple, one complex) | 1, 5 stages | – | ? |
| PA6T | 4 fetched, 3 issued | 16 numbered in the diagram, load to use | out of order | 2 | 1 | AltiVec (VMX), 2 pipes | 64-entry scheduler |
| e500v2 | 2 | 7 | out of order | 2 simple, 1 complex | none; floating point in the complex unit | SPE, 2 × 32 bits in one register | 14 |
| e5500 | 4 fetched, 2 dispatched, 2 completed | fetch 1, fetch 2, dispatch, issue, execute, complete, write-back | out of order | 2 simple, 1 complex | 1, fully pipelined | – | 14 |

### Branches

A processor that guesses a branch wrong throws away what it has begun. The PA6T pays most for a wrong guess and has the largest tables to avoid one. Where the documents give a number for the others, a mispredicted branch costs about as much as two loads.

| Core | Prediction | Lost cycles after a wrong prediction | Return addresses |
|---|---|---|---|
| 603e | static, from the instruction | ? | – |
| 604e | 512-entry history, 64-entry target cache | ? | – |
| 750 | 512-entry history, 64-entry target cache | at least 4 | – |
| 744x, 745x | 2048-entry history, 128-entry target cache | at least 6; one worked example in the guide costs 7 | 8-entry stack |
| 440 | history table, agrees or disagrees with the static prediction; 2 × 8 entries for targets | ? | ? |
| PA6T | 16K-entry history, 64-entry target predictor | 13 | 16-entry stack |
| e500v2 | 512-entry target buffer with history | 5 | – |
| e5500 | 512-entry target buffer with history | 5 | link stack |

The third column does not count the same thing everywhere: Motorola's guide for the G4 and P.A. Semi give a penalty, the two e500 manuals the time until the next instruction reaches the execute stage.[^pipeline]

---

## Latencies

`4:1` means that the next instruction can use the result after 4 cycles (*latency*), and that a new operation of this kind can start every cycle (*throughput*). A single number is the latency. All values hold for a hit in the first cache and no other delay.[^latencies]

| Operation | 603e | 604e | 750 | 7450 family | PA6T | e500v2 | e5500 |
|---|---|---|---|---|---|---|---|
| Add, logical, `rlwinm` | 1 | 1 | 1 | 1 | 2 | 1 | 1 |
| Shift by register, `slw` | 1 | 1 | 1 | 1 | 2 | 1 | **2:2** |
| Multiply, 32 × 32 bits | 2–6 | 4:2 | 2–6 | 4:2 | ? | 4:1 | 4:1 |
| Divide, 32 bits | 37 | 20 | 19 | 23 | ? | 4–35 | 4–16 |
| Load, integer | 2:1 | 2:1 | 2:1 | 3:1 | 4 | 3:1 | 3:1 |
| Load, floating point | 2:1 | 3:1 | 2:1 | 4:1 | 4 | – | 4:1 |
| Load, AltiVec | – | – | – | 3:1 | 4 | – | – |
| Add, `double` | 3:1 | 3:1 | 3:1 | 5:1 | 8 | 6:1 | 7:1 |
| Multiply, multiply-add, `double` | 4:2 | 3:1 | 4:2 | 5:1 | 8 | 6:1 | 7:1 |
| Multiply-add, `float` | 3:1 | 3:1 | 3:1 | 5:1 | 8 | 4:1 | 7:1 |
| Divide, `double` | 33 | 31–32 | 31 | 35 | ? | 32 | 35:31 |
| Divide, `float` | 18 | 18 | 17 | 21 | ? | 29 | 20:16 |
| AltiVec: simple integer | – | – | – | 1 | 2 | – | – |
| AltiVec: permute | – | – | – | 2 | 2 | – | – |
| AltiVec: complex integer | – | – | – | 4 | 6 | – | – |
| AltiVec: floating point | – | – | – | 4 | 8 | – | – |

The 440EP and 460EX are missing because the documents at hand give no latencies. Their data sheets say only that cache hits and most floating-point instructions have single-cycle throughput and that the FPU has five stages.

For the 750, Motorola's guide contradicts itself. Two of its tables give 4 cycles for the `double` multiply and multiply-add and 3 for `float`, a third has the two lines the other way round. IBM's manual for the 750GX lists `fmadds` with 3 cycles, which supports the first two.[^an2203]

The e500v2 does its floating point in general registers, with the instructions of SPE and embedded floating point: `efdadd` instead of `fadd`. Classic FPU instructions do not exist on this core.

On the e5500, three entries hide a condition:[^e5500]

- **Integer divide** depends on the operands: 4 cycles if one is 0 or the dividend is smaller than the divisor, otherwise 5 + (n + 1) / 3 for n expected result bits. A 64-bit divide takes up to 26 cycles, but a program on OS 4 cannot use the upper halves of the registers.
- **Floating divide** takes 7 cycles if the dividend or the divisor is 0, infinite or a NaN, and 35 (`double`) or 20 (`float`) for all ordinary numbers.
- **`slw`** with the amount in a register takes 2 cycles and blocks the unit for 2, while `rlwinm` and `srawi` with a constant take 1.

Some special instructions of the same core: `mfcr` 5, `mfspr` of LR or CTR 1, `mftb` 4, `lwarx` 3 cycles; `sync` depends on the bus.

### What the Cycles Mean in Nanoseconds

Cycles of different cores cannot be compared without the clock. This table is calculated from the latencies and the highest clock of each machine:[^time]

| Machine | Clock | Load, L1 hit | `double` multiply-add, latency | `double` multiply-adds per second, peak | `float` multiply-adds per second, peak |
|---|---|---|---|---|---|
| Blizzard PPC, 603e | 240 MHz | 8.3 ns | 16.7 ns | 120 million | 240 million |
| CyberStorm PPC, 604e | 233 MHz | 8.6 ns | 12.9 ns | 233 million | 233 million |
| AmigaOne XE, 750FX | 800 MHz | 2.5 ns | 5.0 ns | 400 million | 800 million |
| AmigaOne XE, 7455 | 933 MHz | 3.2 ns | 5.4 ns | 933 million | 3700 million (AltiVec) |
| X1000, PA6T | 1.8 GHz | 2.2 ns | 4.4 ns | 1800 million | 7200 million (AltiVec) |
| X5000/20, e5500 | 2.0 GHz | 1.5 ns | 3.5 ns | 2000 million | 2000 million |

These are upper limits, with one operation started per cycle and all data in the first cache. Real loops stay far below.

They do show how little the clock says alone. On paper, an AmigaOne with a G3 at 800 MHz can beat one with a G4 at 933 MHz: if every `double` multiply-add has to wait for the one before, a step takes 5.0 nanoseconds on the G3 and 5.4 on the G4, which has the longer pipeline. With vectors of `float` the same documents put the G4 far ahead, even of a 2 GHz X5000, which has no vector unit.

---

## Caches

The line size is a matter of correctness: a loop with `dcbz` or `dcbf` that assumes 32 bytes is wrong on the X5000. Ask `GCIT_CacheLineSize`. The other columns decide how much data a loop can touch before it becomes slow.[^caches]

| Core | L1 instruction, data | Associativity | Line | L2 | L2 latency | L3 |
|---|---|---|---|---|---|---|
| 603e | 16 KB, 16 KB | 4-way | 32 bytes | none on the chip | – | – |
| 604e | 32 KB, 32 KB | 4-way | 32 bytes | none on the chip | – | – |
| 750CXe | 32 KB, 32 KB | 8-way | 32 bytes | 256 KB on the chip | ? | – |
| 750FX | 32 KB, 32 KB | 8-way | 32 bytes | 512 KB on the chip | ? | – |
| 750GX | 32 KB, 32 KB | 8-way | 32 bytes | 1 MB on the chip, 4-way | ? | – |
| 7441, 7445, 7451, 7455 | 32 KB, 32 KB | 8-way | 32 bytes | 256 KB on the chip, 8-way | 9 cycles in total | 1 or 2 MB outside, 7451 and 7455 only |
| 7447, 7447A, 7457 | 32 KB, 32 KB | 8-way | 32 bytes | 512 KB on the chip, 8-way | 9 cycles in total | outside, 7457 only |
| 440EP | 32 KB, 32 KB | 64-way | 32 bytes | none | – | – |
| 460EX | 32 KB, 32 KB | 64-way | 32 bytes | 256 KB, 4-way, between the core and the processor bus; also usable as plain memory | ? | – |
| PA6T-1682M | 64 KB, 64 KB | 2-way (instruction) | 64 bytes | 2 MB, shared by both cores | 24 cycles, load to use | – |
| e500v2 (P1022) | 32 KB, 32 KB | 8-way | 32 bytes | 256 KB | ? | – |
| e5500 (P5020, P5040) | 32 KB, 32 KB | 8-way | **64 bytes** | 512 KB per core, 8-way | 11 cycles after the L1 access | 2 MB platform cache, shared, in two halves of 1 MB, 32-way |

The L2 of the e5500 is a victim cache for data. A line gets there when it leaves the L1 data cache; it is not copied there when it is loaded. Data therefore fills L1 and L2 one after the other, about 544 KB in all.

<img src="assets/cache_sizes_by_core.svg" width="1000" alt="One row per core with bars to scale for the level 1 data cache, level 2 and level 3: 16 KB on the 603e, 32 KB on most cores, level 2 from 256 KB to 2 MB, level 3 only on some G4 chips and the e5500; the line size is 32 bytes except 64 on the PA6T and the e5500">

*The first cache is the thin stripe at the left edge of each row. A loop over more data than that pays the latency of the next bar, and on the 603e, 604e and 440EP there is no next bar on the chip.*

For the PA6T the cost of missing both caches is known too: 100 cycles for a load from an open memory page, 120 from a closed one, 42 from the L1 cache of the other core.

---

## Address Translation

The TLB (translation lookaside buffer) is a small table of recent translations from virtual to physical addresses. On some of these cores the hardware looks up a missing translation, on the others each miss is an exception handled in software. The X5000 belongs to the second kind. The 512 entries of its TLB0, for pages of 4 KB, cover 2 MB of memory, and a program that jumps through more than that takes a miss again and again. This is one of the few costs that is *larger* on the X5000 than on an old G3, whose hardware does the search.[^mmu]

| Core | Type | Entries that software sees | First level | Page table search |
|---|---|---|---|---|
| 603e | hash table, 4 + 4 BATs | 64 instruction, 64 data, 2-way | the same | **software**, by a fast exception |
| 604e | hash table, 4 + 4 BATs | 128, 128, 2-way | the same | hardware |
| 750GX | hash table, 8 + 8 BATs | 128, 128, 2-way | the same | hardware |
| 744x, 745x | hash table, BATs | 128, 128, 2-way | the same | hardware, optionally software |
| 440EP, 460EX | Book E | 64, any page size, fully associative | small separate instruction and data TLBs | software |
| PA6T | hash table, SLB with 64 entries | 1024, 4-way | 64 instruction, 128 data | hardware, 4 searches at a time |
| e500v2 | Book E | TLB0: 512 for 4 KB pages, 4-way; TLB1: 16 of any size | 64 + 4 each for instructions and data | software |
| e5500 | Book E | TLB0: 512 for 4 KB pages, 4-way; TLB1: 64 of any size | 64 + 8 each for instructions and data | software |

A BAT (block address translation register) holds a large fixed mapping. How the kernels use each type is in [MMU](mmu.md).

---

## Instruction Set Differences

| Core | FPU instructions | Vector | 64-bit instructions | String instructions |
|---|---|---|---|---|
| 603e, 604e, 750, 74xx | yes | 74xx: AltiVec | no | yes |
| 440EP, 460EX | yes | no | no | ? |
| PA6T | yes | AltiVec | yes, not usable under OS 4 | ? |
| e500v2 | **no** | SPE | no | no |
| e5500 | yes, without `fsqrt`, `fre`, `frsqrtes`, `frim` and others | no | yes, not usable under OS 4 | no, the kernel emulates them |

A "?" means that the feature list we had does not say. The kernel's emulation of string instructions is described in [Exceptions and Privilege](exceptions_and_privilege.md#instructions-that-the-kernel-emulates). [Instruction Set](instruction_set.md#optional-instructions) lists the optional instructions of the e5500 and what each kernel does with an instruction that is missing; a matrix of single optional instructions for the other cores does not exist in this base, because only the e5500 was checked against its manual.[^isa]

---

## What Is Not Known

Which optional instructions (`isel`, `popcntw`, `fsel`, `fres`, `frsqrte`, `stfiwx`, string instructions on the 440 and the PA6T) each core other than the e5500 has was not taken from the manuals. The user manual of the 440 core was not available, so the latencies of the core and its FPU are missing. P.A. Semi published little about the PA6T; integer multiply, integer divide and the associativity of the data cache are open. No source gives the L2 latencies of the 750 family, the 460EX and the P1022.

The tables describe chips, not single machines. Whether an AmigaOne CPU module has an L3 cache, for example, they cannot say; `GCIT_L3CacheSize` returns what the kernel found.

---

## References

- Motorola, *MPC603e & EC603e RISC Microprocessors User's Manual*, Rev. 1, 1997 ([bitsavers mirror](https://ftp.mirrorservice.org/sites/www.bitsavers.org/components/motorola/PowerPC/1997_MPC603EUM_MPC603e_EC603e_Users_Manual_Rev_1.pdf))
- Motorola/IBM, *PowerPC 604e RISC Microprocessor User's Manual*, 3/98 ([bitsavers mirror](https://ftp.mirrorservice.org/sites/www.bitsavers.org/components/motorola/PowerPC/1998_MPC604EUM_PowerPC_604e_Users_Manual.pdf))
- IBM, *PowerPC 750GX and 750GL RISC Microprocessor User's Manual*, version 1.2, 2006
- Motorola, *MPC7450 RISC Microprocessor Family User's Manual*, Rev. 3.1, 2004 ([bitsavers mirror](https://ftp.mirrorservice.org/sites/www.bitsavers.org/components/motorola/PowerPC/2004_MPC7450UM_MPC7450_RISC_Microprocessor_Family_Users_Manual_Rev_3.1.pdf))
- Freescale, AN2203, *MPC7450 RISC Microprocessor Family Software Optimization Guide*, Rev. 2: compares 750, 7400 and 7450
- IBM, *The PowerPC 440 Core*, 1999 ([bitsavers mirror](https://bitsavers.mirrorservice.org/components/amcc/PPC440/The_PowerPC_440_Core_199909.pdf)); AMCC, data sheets *440EP*, Rev. 1.26, and *460EX*, Rev. 1.19
- P.A. Semi, *Low-Power, High-Performance Architecture of the PWRficient Processor Family*, Hot Chips 18, 2006 ([slides](https://old.hotchips.org/wp-content/uploads/hc_archives/hc18/2_Mon/HC18.S2/HC18.S2T1.pdf))
- Freescale, *PowerPC e500 Core Family Reference Manual*, Rev. 1, 2005; *e5500 Core Reference Manual*, Rev. 4; *QorIQ P5020 Reference Manual*, Rev. 5; *EREF 2.0*, Rev. 0
- NXP product pages: [P1022](https://nxp.com/products/P1022), [P5040](https://nxp.com/products/P5040)
- Wikipedia: [PowerPC 7xx](https://en.wikipedia.org/wiki/PowerPC_7xx)

## See Also

- [PowerPC for AmigaOS 4](powerpc_for_os4.md) — CPU families, `GetCPUInfoTags()`, compiler options
- [Hardware Platforms](../00_overview/hardware_platforms.md) — machines, clocks, dates
- [Exceptions and Privilege](exceptions_and_privilege.md) — the three exception designs of these cores
- [Instruction Set](instruction_set.md) — which instructions exist where
- [MMU](mmu.md) — address translation of these cores in detail
- [Floating Point and Vectors](floating_point_and_vectors.md) — FPU, AltiVec and SPE
- [Performance](performance.md) — how to use the numbers
- [FE Update 3](../16_updates/update3.md) — the files of each kernel folder

[^dates]: Years: Wikipedia, [PowerPC 600](https://en.wikipedia.org/wiki/PowerPC_600) and [e5500](https://en.wikipedia.org/wiki/PowerPC_e5500).
[^picture]: Collected from the tables below, where the sources are. Page table search: the 74xx can also search by software. The L2 of the 460EX lies between the core and the processor bus.
[^kernels]: Folders, versions, names and code: strings and disassembly of the kernel files. "Yes" under AltiVec means that `lvx` and `stvx` occur in the task switch code. Machines and cores: [Hardware Platforms](../00_overview/hardware_platforms.md).
[^pipeline]: MPC603e manual Rev. 1, sections 1.1.1 and 1.1.4.5; PowerPC 604e manual (3/98), section 1.1 and figure 6-4; AN2203 Rev. 2, table 2 (750, 7450); IBM 750GX manual 1.2, section 1.2; *The PowerPC 440 Core* (1999) and the data sheets of 440EP and 460EX; P.A. Semi, Hot Chips 18; e500 manual Rev. 1, chapters 1 and 4; e5500 manual Rev. 4, chapters 1 and 10, the issue queue in section 10.2. The e500 manual counts seven stages; the e5500 manual names the same ones without a number.
[^latencies]: 603e: tables 6-4 to 6-6, which give the cycles per pipeline stage (`fmadd` 2-1-1, `fmadds` 1-1-1), here added up. 604e: tables 6-1 and 6-2, which differ by one cycle for the `double` divide. 750 and 7450: AN2203, tables 2, 42, 46 to 48. PA6T: Hot Chips 18, slides 17 and 18. e500v2: tables 4-2 and 4-6 to 4-8. e5500: tables 10-1, 10-2 and 10-4.
[^an2203]: AN2203, tables 2 and 42 against table 47. IBM's 750GX manual gives 1-1-1 for `fmadds`, one cycle in each of three stages.
[^e5500]: e5500 manual, tables 10-1, 10-2 and 10-4; the formula for the divide is in table 10-1.
[^time]: Clocks from [Hardware Platforms](../00_overview/hardware_platforms.md). For the PA6T the calculation assumes that its FPU and its AltiVec float pipe start one operation per cycle, which the slides suggest and do not state.
[^caches]: Platform cache of the P5040: P5040 manual, sections 1.2 and 8.1.2. 603e, section 1.1.1; 604e, section 1.1; 750GX, section 1.2; L2 of 750CXe and 750FX: Wikipedia, PowerPC 7xx; MPC7450 manual Rev. 3.1, sections 1.1 and 1.2; 440: *The PowerPC 440 Core*, table 3, for the associativity, and the data sheets; PA6T: Hot Chips 18, slides 10, 15 and 18, and for the line size the step of the cache loops in the X1000 kernel (0x0100DAA0); P1022 and P5040: product pages; e5500 manual, section 5.1 and table 1-2, and the P5020 manual, sections 1.7.1 and 8.1.2.
[^mmu]: Feature lists in the manuals named above; e500 manual, section 1.1 and chapter 12; e5500 manual, chapter 6; PA6T, slide 19. The kernels contain the matching instructions: `tlbld` and `tlbli` for Classic, `slbmte` for the X1000, `tlbwe` for the Sam boards and the X5000.
[^isa]: Feature lists in the manuals; e5500 manual, table 3-1; for the missing string instructions of the Freescale Book E cores EREF 2.0, description of XER, and the list of supported categories in the e5500 manual, section 3.1.1.
