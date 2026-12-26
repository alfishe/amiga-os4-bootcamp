[← Home](../README.md) · [PowerPC](README.md)

# Performance — Measuring, Compiler Options, Loops, Memory

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 FE on PowerPC machines; details for the e5500 (X5000); GCC 11.5.0 (adtools)

## Overview

This guide shows how to make a program faster on a PowerPC Amiga: how to measure how long a piece of code takes, which options to give the compiler, and how to change loops and memory access so that the processor does not have to wait. It is written for C programmers. You need it when a program is too slow and you know, or want to find out, which part is to blame; for code that runs once, clear source is worth more than any step below.

Waiting is the main subject. A modern core works on several instructions at the same time, but an instruction that needs the result of another one must wait for it. How long depends on the core. The obvious loop over an array of `double` values gives an X5000 one addition every 7 cycles, although its floating-point unit can start one in every cycle: each addition waits for the sum of the one before. The same loop on a G3 waits 3 cycles. Nothing in the source shows the difference, and a rewrite that can win a factor of seven on the X5000 can win at most three on the G3.[^opening]

So the order of work is: measure, choose the compiler options, then change loops and memory access, and measure again. This needs the real machine. All statements about cycles here come from manuals; **no timing was measured**, because our test systems are emulated, and an emulator has no pipeline ([below](#what-emulation-cannot-show)). The numbers for the single cores are in [Cores Compared](cores_compared.md).

```mermaid
flowchart TD
    M["Step 1: measure with the time base,<br/>find the part that takes the time"] --> S{"Large share of the run time,<br/>and the CPU is busy in it?"}
    S -->|"no: small share, or waiting<br/>for disk, network, user"| STOP["Leave the code as it is"]
    S -->|"yes"| P["Step 2: ask the performance monitor,<br/>if the kernel has the resource"]
    P --> O["Step 3: compiler options,<br/>special ones only for hot files"]
    O --> Q{"Instructions per cycle<br/>in step 2, on the e5500?"}
    Q -->|"near 2"| L["Limited by the number of<br/>instructions: do less work"]
    Q -->|"clearly below 1"| W["The code waits,<br/>or may wait"]
    Q -->|"no resource:<br/>go by the symptom"| W
    W --> W4["Step 4: dependency chains<br/>in sums, filters, matrices"]
    W --> W5["Step 5: branches<br/>that depend on data"]
    W --> W6["Step 6: memory,<br/>if slow only with much data"]
    L --> A["Measure again, on the same machine"]
    W4 --> A
    W5 --> A
    W6 --> A
    A --> M
```

*Every path ends at a new measurement. Without the real machine the loop stops after step 3.*

### Where to Start

| What you see | Go to |
|---|---|
| "It is slow", nothing else known | [Step 1](#step-1-measure-with-the-time-base): find the part that takes the time |
| Sums, filters, matrices over `float` or `double` | [Step 4](#step-4-break-dependency-chains), and AltiVec where it exists: [Floating Point and Vectors](floating_point_and_vectors.md) |
| Decisions on data inside a hot loop | [Step 5](#step-5-branches) |
| Fast with little data, slow with much | [Step 6](#step-6-memory) |
| Scaling, blending, filling of images | the graphics card: [Compositing](../06_graphics/compositing.md) |
| Pixels computed by the CPU must reach the screen every frame | the copy to video memory: [Acceleration](../06_graphics/acceleration.md#choosing-the-fast-call) and [Frame Buffers and Video Memory](../06_graphics/framebuffers_and_vram.md) |
| Data from little-endian files or code from x86 and ARM | swap once at load time, not per access: [Porting Little-Endian Code](../12_toolchain/porting_little_endian_code.md); the instruction behind it is `lwbrx`, see [Instruction Set](instruction_set.md#builtins-instead-of-assembly) |
| Many small allocations | an item pool: [Memory](../03_exec/memory.md#pools) |

### When Not to Optimize

- The part takes a small share of the run time. Making 5% of the time twice as fast saves 2.5%.
- The program waits for a disk, the network or the user.
- The system already offers the operation, for example `CopyMem()` or a blit of the graphics card. Try that before you write your own loop.
- You cannot measure on the machine in question. Then stop after step 3.

---

## Prerequisites

- GCC of the SDK or the cross compiler; set-up in [Cross Compiling](../12_toolchain/cross_compiling.md)
- Real hardware of the kind that you optimize for
- Basic reading of PowerPC assembly: [Instruction Set](instruction_set.md)
- For the performance monitor: a machine and a kernel from the [table in step 2](#step-2-ask-the-performance-monitor)

---

## Step 1: Measure With the Time Base

The time base is a 64-bit counter that every program can read. Do not take its frequency for the core clock:[^timebase]

| Counter | Read with | Frequency | Where |
|---|---|---|---|
| Time base | `mftb`, `mftbu` | `GCIT_TimeBaseSpeed`; 25 MHz on the X5000/20 | all cores |
| Alternate time base | `mfspr` 526 (low), 527 (high) | on the e5500 the **core clock** | e500v2, e5500 |
| E clock | `ITimer->ReadEClock()` | its return value | every machine |

One tick of the time base is 40 ns on the X5000/20, that is 80 cycles at 2 GHz. Anything shorter than some thousand cycles must be repeated in a loop, or measured with the alternate time base, which counts single cycles and is readable in user mode. The number is 526 on the two e500 cores only. On another CPU the same instruction is an illegal instruction: test `GCIT_Family` first.

Rules for a result that means something:

1. **Run it once without measuring.** The first run fills the caches and the TLB (translation lookaside buffer) and maps memory that the pager gives only on first access.
2. **Repeat and take the minimum**, not the average. Interrupts and other tasks only ever add time.
3. **Do not use `Disable()` or `Forbid()`** for the measurement. The minimum has already removed most of the noise.
4. **Use the result**, for example by a store to a `volatile` variable. Otherwise the compiler removes the work.
5. **Use the real data size.** A loop over 4 KB says nothing about one over 4 MB.
6. **Compare on one machine** with one binary change at a time.

### Finding the Part in a Large Program

A counter tells how long a piece takes, not which of 500 functions to look at. A profiler was not run for this base. The compiler accepts `-pg`, and the program links with newlib as it is and with clib2 or clib4 after `-lprofile`; whether the result writes a usable `gmon.out` on a running system is open: [A Build for the Profiler](../12_toolchain/building_projects.md#a-build-for-the-profiler). No sampling profiler for programs under AmigaOS 4 is known to us.

What always works is to divide by hand. Read the time base at the borders of the large stages of one frame or one job (input, simulation, drawing, sound, the copy to the screen), add the differences per stage in a small table, and print the table every few hundred frames. Then repeat the division inside the largest stage. Three or four rounds lead to a loop that the steps below can treat.

---

## Step 2: Ask the Performance Monitor

The time base says how long something takes. The performance monitor says why: the CPU has counters for cycles, completed instructions, cache reloads, wrong predictions. exec offers them as `performancemonitor.resource`, but not everywhere.[^where]

| Kernel | FE Update 2 (54.30) | FE Update 3 (54.57) |
|---|---|---|
| Classic, AmigaOne, Pegasos II | performancemonitor 52.1 (4.12.2006) | performancemonitor 54.1 (3.1.2022) |
| **X5000** | **not present** | performancemonitor 54.1 |
| Sam440, Sam460 | not present | not present |
| X1000 | not present | not present |

A program must therefore be able to live without it. If it is there, **the resource is the interface.** `OpenResource()` returns the pointer to a `struct PerformanceMonitorIFace`, ready for use, and `GetInterface()` on it returns NULL. The kernel makes the interface with `MakeInterface()`, writes a name and the node type 8 (`NT_RESOURCE`) into it, and hands the interface itself to `AddResource()`.[^iface]

### The Four Items That Count

The header lists 22 items, from `PMCI_Hold` to `PMCI_DataBreak`. The autodoc calls the list "preliminary and incomplete", and the X5000 kernel supports four of them:[^items]

| Item | Event number on the e5500 | Event in the manual |
|---|---|---|
| `PMCI_Hold` | 0 | nothing |
| `PMCI_CPUCycles` | 1 | processor cycles |
| `PMCI_Instr` | 2 | instructions completed |
| `PMCI_Transition` | 90 | transitions of a time base bit |

All four can be used on each of the four counters. Every other item, among them all cache items, has the entry "impossible". A Classic system and a Pegasos II gave the same answer when asked with `CounterMatch()`.

So with this API an X5000 gives you cycles and instructions, and their quotient: instructions per cycle. That is less than it sounds and still the best first question. At most two instructions complete per cycle on the e5500. If the quotient is **near 2**, the code is limited by its number of instructions: make it do less. If it is **clearly below 1**, the code waits, for results, for memory or after wrong predictions, and steps 4 to 6 are for you.

The hardware can do more. These events would answer most questions:

| Event | Counts |
|---|---|
| 15 | mispredicted branches |
| 18, 19 | cycles in which nothing was decoded, nothing was issued |
| 34 | misaligned loads and stores |
| 41 | reloads of the L1 data cache |
| 55 | cycles lost by address collisions of loads and stores |
| 66 | TLB misses that raised an exception |
| 112, 113 | L2 data accesses, L2 data hits |

The resource gives no access to them. A program could write the control registers itself, in supervisor mode, with `mtpmr`; it would compete with the resource and with every other program that does the same, and we have not tried it.

### Rules of the Resource

| Function | Mode | Note |
|---|---|---|
| `Query()`, `CounterMatch()`, `CounterGet()`, `GetSampledAddress()` | user | documented for `GetSampledAddress()`; for the others the autodoc names no restriction, and `CounterGet()` reads registers that the CPU opens to user mode |
| `CounterControl()`, `MonitorControl()`, `EventControl()`, `SetBreakpoint()` | **supervisor** | |
| `Mark()`, `Unmark()` | task, not interrupt | sets a bit in the MSR of the task, so that only this task is counted |

All counting is frozen by default and must be frozen while a counter is changed. Counters have 31 bits, so at 2 GHz a cycle counter overflows after 1.07 seconds.[^rules] Beyond that, three functions have traps:

**`CounterControl()` does not reject what it cannot count.** The autodoc says that it returns FALSE for such an item. The code checks only the number of the counter. For an impossible item it writes the value -1 into the control register and returns TRUE. That value contains the bit FC, "freeze counter", and the function that sets the event keeps this bit, so a later call with a valid item should not start the counter again either. Always call `CounterMatch()` first.[^countercontrol]

**`CounterGet()` can end your program on a Classic system.** The function reads the counters through SPR 937, 938, 941 and 942. These are the user-mode copies UPMC1 to UPMC4 of the 750. The 604e has the counters only as supervisor registers, SPR 953 and following. On the emulated CyberStormPPC the call ended with a privilege violation; a real 604e was not available, and the manual does not say what a read of these unlisted numbers does. Do not call it there.[^counterget]

**`SetBreakpoint()` on the X5000 may slow down the whole system.** The set-up for the e500 family replaces the other functions but not this one. For an instruction breakpoint it does nothing. For a data breakpoint it writes the address, with low bits 4 or 7, into SPR 1013. That is the breakpoint register DABR on the older cores, but on the e5500 it is BUCSR, which controls branch prediction. Bit 0 of the value switches prediction on. By this reading, a call with `except` = FALSE and an aligned address switches branch prediction off for every program, and the link stack and the target cache follow bits of the address. We did not run it.[^breakpoint]

---

## Step 3: Choose the Compiler Options

What an option promises and what it changes are two things, so this table lists what appeared in the assembly, always with `-O2`:[^options]

| Option | What changed in the output | Runs on |
|---|---|---|
| default | common 32-bit PowerPC with FPU; `a*b+c` becomes `fmadd` | all; A1222 only with FPU emulation |
| `-mtune=e5500`, `-mtune=7450`, `-mtune=603e` | only the order of instructions | all; A1222 only with FPU emulation |
| `-mcpu=603e`, `604e`, `750`, `440fp` | order; none of the optional instructions looked for | all; A1222 only with FPU emulation |
| `-mcpu=7450` | the same at `-O2`; with `-O3` the loop became AltiVec code, because this `-mcpu` includes `-maltivec` | 74xx, PA6T |
| `-mcpu=e500mc` | `isel` instead of a branch | e5500 |
| `-mcpu=e5500` | `isel`, and 64-bit instructions (`ld`, `std`, `mulld`, `fcfid`) | **nowhere under OS 4** |
| `-mcpu=e5500 -mno-powerpc64` | as `e500mc` | e5500 |
| `-mcpu=8548` (the e500v2) | **still `fmadd`**: this compiler has no SPE support | A1222 only with FPU emulation, so nothing is gained |
| `-ffast-math` | `fsel` for a comparison with 0 if a CPU with `fsel` is chosen; allows reordered sums | depends on the CPU option |
| `-ffp-contract=off` | no `fmadd` | all; A1222 only with FPU emulation |
| `-fprefetch-loop-arrays` | loops unrolled, one `dcbt` per block; block of 32 bytes by default, 64 with `-mcpu=e500mc` | as the CPU option |

**`-mcpu=e5500` looks right and is wrong.** The kernel saves only the lower half of each register, so 64-bit code breaks at a random task switch. [64-Bit Cores in a 32-Bit System](powerpc_for_os4.md#64-bit-cores-in-a-32-bit-system) has the experiment. Use `-mcpu=e500mc`.

**`-O3 -mcpu=7450` puts AltiVec into ordinary C.** `-mcpu=7450` switches `-maltivec` on by itself, and at `-O3` the vectorizer uses it for plain loops. The program then needs a G4 or an X1000, and an X5000 stops at the first `lvx`.

`-mtune` is free, and gives little. In a function with independent integer and floating-point work, `-mtune=e5500` moved a `mullw` behind two loads. The cores that execute out of order should hide part of a bad order themselves.

The practical set for one program: everything with default options and `-O2`, plus separate source files for the hot loops: one compiled with `-O2 -mcpu=e500mc` for the X5000, and one for AltiVec, written with `<altivec.h>` and compiled with `-O2 -maltivec` (the makefile rule: [One File With AltiVec](../12_toolchain/building_projects.md#one-file-with-altivec)). They are selected at run time by `GCIT_Family` and `GCIT_VectorUnit`. `-O3 -mcpu=7450` on a file of plain C loops is the alternative for the AltiVec file when you want the compiler to vectorize; all these spellings keep `VRSAVE` right, and what each option adds is in [Which Options Give What](floating_point_and_vectors.md#which-options-give-what). The table of choices is in [Which Options to Use](powerpc_for_os4.md#which-options-to-use).

Check the result, not the option:

```sh
ppc-amigaos-gcc -O2 -mcpu=e500mc -S loop.c -o -
ppc-amigaos-objdump -d loop.o | grep -wE 'lvx|stvx|ld|std|isel'
```

---

## Step 4: Break Dependency Chains

A long latency costs nothing if there is other work, and everything if the next instruction waits. A sum is the typical chain:

```c fragment
for (i = 0; i < n; i++)      /* fragment: loop body only */
    s += a[i] * b[i];
```

Each `fmadd` needs the `s` of the one before, so the loop cannot run faster than one element per FPU latency. The cure is several sums side by side, added at the end. How many you need is the latency divided by the throughput:[^chains]

| Core | Latency of `fmadd`, `double` | Accumulators for full speed |
|---|---|---|
| 750 | 4, a new one every 2 cycles | 2 |
| 74xx | 5 | 5 |
| e5500 | 7 | 7 |
| PA6T | 8 | 8, if the unit starts one per cycle |

In 28 cycles an e5500 starts 4 `fmadd` with one accumulator, 8 with two and 28 with seven. A 750 starts 7 with one and 14 with two, and more accumulators do not help it:

<img src="assets/fmadd_accumulators.svg" width="980" alt="Timing of fmadd over 28 cycles: on the e5500 one accumulator leaves the unit idle for 6 of 7 cycles, two fill 2 of 7, seven start one operation in every cycle; on the 750 two accumulators already reach full speed">

*Every gap is a cycle in which the unit could have started something. Loads, loop control and the limit on instructions per cycle are left out.*

You might leave this to the compiler. GCC 11 does the following at `-O2 -ffast-math -mcpu=e500mc`:

| Added option | Result in the assembly |
|---|---|
| none | two `fmadd` per round into **two** registers, added at the end |
| `-funroll-loops` | eight `fmadd` per round, **still two chains** of four |
| `-funroll-loops -fvariable-expansion-in-unroller --param=max-variable-expansions-in-unroller=7` | eight `fmadd` into eight different registers, added at the end |

The result without a CPU option and with `-mcpu=750` or `7450` is also two chains. Two are enough for the 750 and too few for the others: `-funroll-loops` alone removes branches and leaves the bottleneck. Without `-ffast-math` every variant stays **one chain**, unrolled or not, because floating-point addition is not associative and the compiler must keep its order. Writing the accumulators by hand works with any option and says what is meant:

```c fragment
/* fragment: n is a multiple of 4 here */
for (i = 0; i < n; i += 4)
{
    s0 += a[i]     * b[i];
    s1 += a[i + 1] * b[i + 1];
    s2 += a[i + 2] * b[i + 2];
    s3 += a[i + 3] * b[i + 3];
}
s = (s0 + s1) + (s2 + s3);
```

Integer code has shorter chains. On the e5500 the operations to look for are the divide (4 to 16 cycles, blocks the next divide, but not a multiply), the multiply (4 cycles, one per cycle; with a constant, as `mulli`, 4 or 5 cycles and one every 2), and a shift by a variable amount (2 cycles, blocks its unit). Divide by a constant and the compiler uses a multiplication. Divide often by the same variable and it pays to compute the reciprocal once.

---

## Step 5: Branches

A correctly predicted branch is nearly free. A wrong one costs about 5 cycles on the e5500, at least 6 on a 74xx, 13 on the PA6T, plus the work that was thrown away ([table](cores_compared.md#branches)).

What is predictable needs nothing. The e5500 has a table of 512 branches with history. A branch that it has never seen taken is predicted as not taken; it ignores hints in the instruction. `__builtin_expect()` still helps, because GCC moves the unlikely path out of the way.[^branches]

What depends on data can be computed instead. `isel` selects between two registers in one cycle on the e5500; the e500v2 has it too, the 60x, 7xx and 74xx have not ([Instruction Set](instruction_set.md#optional-instructions)). In portable C, masks do the same. For `float` and `double`, `fsel` does it, and GCC emits it only with `-ffast-math`.

If a branch must stay, set its condition early: put other instructions between the compare and the branch, and between `mtctr` or `mtlr` and the branch that uses it.

Calls through pointers use `bctrl`, and every OS call is of this kind, because it goes through an interface pointer. The target is predicted from the last call at the same place. One call in a loop over 1000 elements is nothing; one per element is a cost. Use the calls that take arrays.

---

## Step 6: Memory

For most programs this step matters more than the last two. On the e5500 a load takes 3 cycles from the L1 cache and 11 more from the L2. For the PA6T its maker gives 24 cycles for the L2 and 100 to 120 for memory. Behind the L2 of the X5000 come the two platform caches of the P5020, 1 MB each and shared by the cores, and then the memory. The latency of neither was found in a document; the manual of the chip gives no cycles.[^memory]

<img src="assets/load_cost_by_cache_level.svg" width="980" alt="Bars to scale for the cycles of one load: on the e5500 3 from the level 1 cache and 14 from the level 2, main memory unknown; on the PA6T 4, 24, 42 from the cache of the other core, 100 and 120 from memory; a mispredicted branch costs 5 cycles on the e5500">

*A load from memory costs the PA6T as much as about 25 to 30 loads from its first cache. For the X5000 only the first two bars are documented. The 4 cycles of an L1 load on the PA6T and the 42 cycles for a line in the cache of its other core are from [Cores Compared](cores_compared.md#caches); the length of a cycle is 1 divided by the clock of 2.0 and 1.8 GHz.*

### Layout

Work through memory in order, and in blocks that fit into the L1 data cache: 32 KB on all cores from the 604e to the e5500, 16 KB on the 603e, 64 KB on the PA6T. Fields that are used together belong into one line, 64 bytes on the X5000.

### TLB Misses

The e5500 has 512 entries for 4 KB pages, enough for 2 MB. In front of them is a faster set of 64 for data, enough for 256 KB; a page found only in the large set costs at least 5 cycles more. A miss in both is not a hardware search as on the G3 and G4, but an exception that the kernel handles in software (see [MMU](mmu.md)).[^tlb] A walk through a large table with one access per page hits this case every time. Go through images by rows, and split large tables so that hot data lies together.

### Prefetch

`dcbt`, in C `__builtin_prefetch(p)`, asks for a line before it is needed. The manual of the e5500 describes no automatic prefetch for data, so a sequential loop over uncached memory should gain from it. The core can have nine load misses open at the same time, in up to five different lines. The right distance depends on memory latency and must be measured on the board. `-fprefetch-loop-arrays` inserts the instruction for you, but uses blocks of 32 bytes unless `-mcpu=e500mc` is given: two prefetches per line on the X5000.

On the e5500 `dcbt` silently does nothing in these cases:[^dcbt]

- the address has **no entry in the data TLB**: a prefetch across a page border into a page not used lately is lost;
- the page is cache-inhibited or guarded: useless for video memory;
- a flush of the same line is still in progress.

### Writing Whole Lines

A store that misses the cache makes the CPU read the line first, even if all of it will be overwritten. The e5500 collects stores to one line in a buffer and takes only the missing bytes from memory; when all 64 bytes are there, the line goes into the cache. The manual describes the read as part of every such miss and names no case in which it is saved.[^storemiss]

`dcbz` avoids the read: it creates a line of zeros in the cache. It is only correct for whole lines, with the line size asked from the system, and it raises an alignment exception on cache-inhibited memory. `IExec->CopyMem()` and `IUtility->ClearMem()` are the safe way to the same effect. Whether they use `dcbz` inside was not examined. What is known about `CopyMem()` concerns large blocks: on the Sam440EP and Sam460ex the kernel hands copies above 65,535 bytes to the DMA controller of the chip under some conditions, since 4.1 Update 5 ([details](../16_updates/os40_to_update6.md#dma-copy-in-copymem-on-the-sam-boards-update-5)), and on the X5000 the kernel of FE Update 3 can do the same but leaves it switched off, so the CPU copies ([details](../16_updates/kernel_dos_history.md#dma-in-copymem-is-off-by-default)). For a frame buffer of some megabytes on a Sam board `CopyMem()` can therefore take another path than `memcpy()`; which is faster there was not measured.

### Collisions of Stores and Loads

A load from an address with a store still in the queue has to wait. The usual source is a conversion between number formats, because PowerPC cores up to the e5500 in 32-bit mode have no move between general and floating-point registers. For `(float)i` with an `int`, GCC emits two stores (`stw`) to the stack and one 8-byte load (`lfd`) of both. The e5500 counts such events as "address collision" (events 47 and 55). Convert once outside the loop, or keep a `double` counter beside the integer one.

### Alignment

An integer load inside one aligned 8-byte unit costs nothing extra on the e5500 if it is misaligned. Across the border it is split in two and is not pipelined. A floating-point access, `lmw` or `stmw` at an address that is not a multiple of 4 raises an exception. How OS 4 treats that is described in [Alignment](powerpc_for_os4.md#alignment).

### Instructions That Look Cheap

These are short in a listing and long on the e5500:[^cheap]

| Instruction | e5500 |
|---|---|
| `lwzu` and other update forms | two operations, count twice for the queues |
| `lmw`, `stmw` | 3 cycles plus one per register |
| `mfcr` | 5 cycles, waits for older instructions |
| `sync` | waits for the bus; `lwsync` is enough between normal memory accesses, see [Memory Order](memory_model_and_atomics.md) |
| `lswi`, `stswi` | not present: an exception, emulated by the kernel |

---

## Complete Example: Time, Cycles, Instructions

The program measures one function with the time base, then asks for cycles and instructions if the kernel has the resource. It marks its own task, so the work of other tasks is not counted. `IExec` is opened by the C startup code.

```c
#include <exec/exec.h>
#include <exec/exectags.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <proto/performancemonitor.h>
#include <resources/performancemonitor.h>

#include <stdio.h>

#define COUNT 4096
#define RUNS  9

static float a[COUNT], b[COUNT], c[COUNT];
static volatile float sink;

static void work(void)
{
    uint32 i;

    for (i = 0; i < COUNT; i++)
        a[i] = b[i] * 0.5f + c[i];
    sink = a[COUNT - 1];             /* keeps the compiler from dropping it */
}

/* 64-bit time base: repeat if the low half wrapped between the reads. */
static uint64 time_base(void)
{
    uint32 hi, lo, again;

    do
    {
        __asm__ volatile ("mftbu %0" : "=r" (hi));
        __asm__ volatile ("mftb  %0" : "=r" (lo));
        __asm__ volatile ("mftbu %0" : "=r" (again));
    } while (hi != again);
    return ((uint64)hi << 32) | lo;
}

static uint32 best_ticks(void)
{
    uint32 best = 0xFFFFFFFF, i;

    for (i = 0; i < RUNS; i++)
    {
        uint64 start = time_base();
        uint32 ticks;

        work();
        ticks = (uint32)(time_base() - start);
        if (ticks < best)
            best = ticks;            /* the run with the least disturbance */
    }
    return best;
}

/* Cycles and instructions of one run; FALSE if this kernel cannot count. */
static BOOL count_events(uint32 *cycles, uint32 *instructions)
{
    /* The resource is the interface itself. No GetInterface() here. */
    struct PerformanceMonitorIFace *ipm = (struct PerformanceMonitorIFace *)
        IExec->OpenResource("performancemonitor.resource");
    uint32 family = CPUFAMILY_UNKNOWN;
    BOOL ok = FALSE;

    if (ipm == NULL)
        return FALSE;
    /* CounterGet() reads registers that the 604e does not have. */
    IExec->GetCPUInfoTags(GCIT_Family, &family, TAG_DONE);
    if (family == CPUFAMILY_60X)
        return FALSE;

    if ((ipm->CounterMatch(PMCI_CPUCycles) & 1) != 0 &&     /* counter 1 */
        (ipm->CounterMatch(PMCI_Instr) & 2) != 0)           /* counter 2 */
    {
        APTR old;

        ipm->Mark(NULL);                       /* count this task only */
        old = IExec->SuperState();
        ipm->MonitorControlTags(PMMCT_FreezeCounters, PMMC_Always, TAG_DONE);
        ok = ipm->CounterControl(1, 0, PMCI_CPUCycles) &&
             ipm->CounterControl(2, 0, PMCI_Instr);
        if (ok)
            ipm->MonitorControlTags(PMMCT_FreezeCounters, PMMC_Unmarked,
                                    TAG_DONE);
        if (old != NULL)
            IExec->UserState(old);
        if (!ok)                               /* counters stay frozen */
        {
            ipm->Unmark(NULL);
            return FALSE;
        }

        work();

        old = IExec->SuperState();
        ipm->MonitorControlTags(PMMCT_FreezeCounters, PMMC_Always, TAG_DONE);
        if (old != NULL)
            IExec->UserState(old);
        ipm->Unmark(NULL);

        *cycles       = ipm->CounterGet(1) & 0x7FFFFFFF;
        *instructions = ipm->CounterGet(2) & 0x7FFFFFFF;
    }
    return ok;                       /* nothing to close or drop */
}

int main(void)
{
    uint64 tb_hz = 0, cpu_hz = 0;
    uint32 ticks, cycles, instructions;

    IExec->GetCPUInfoTags(GCIT_TimeBaseSpeed,  &tb_hz,
                          GCIT_ProcessorSpeed, &cpu_hz,
                          TAG_DONE);
    if (tb_hz == 0 || cpu_hz == 0)
        return 20;
    printf("time base %lu Hz, one tick = %lu core cycles\n",
           (unsigned long)tb_hz, (unsigned long)(cpu_hz / tb_hz));

    work();                                    /* warm the caches */
    ticks = best_ticks();
    printf("best of %d: %lu ticks, %lu ns\n", RUNS, (unsigned long)ticks,
           (unsigned long)((uint64)ticks * 1000000000ULL / tb_hz));

    if (count_events(&cycles, &instructions))
        printf("%lu cycles, %lu instructions, %lu.%02lu per cycle\n",
               (unsigned long)cycles, (unsigned long)instructions,
               (unsigned long)(instructions / (cycles ? cycles : 1)),
               (unsigned long)((uint64)instructions * 100 /
                               (cycles ? cycles : 1) % 100));
    else
        printf("no usable performance monitor\n");
    return 0;
}
```

The output on the X5000 with exec 54.30, without the times, which would be times of the emulator:

```text
time base 25000000 Hz, one tick = 80 core cycles
best of 9: ... ticks, ... ns
no usable performance monitor
```

On an emulated Pegasos II the resource exists, all calls return, and the last line is `0 cycles, 0 instructions, 0.00 per cycle`. QEMU does not count. That run shows that the sequence is accepted, not that it measures.[^example]

A counted range also contains the end of one `MonitorControlTags()` call and the start of the next, and two changes of mode. Count a range of at least some ten thousand cycles, or subtract the result of an empty range.

---

## What Emulation Cannot Show

An emulator translates PowerPC code into code of the host. It keeps the results and loses everything that makes up the time:

| Question | Emulator | Reason |
|---|---|---|
| Is the result right? | yes | that is its purpose |
| Which instructions are executed, does a trap occur? | yes | |
| How many cycles? | **no** | no pipeline, no units, no queues |
| Cache misses, line effects, `dcbt` | **no** | caches are not modeled |
| Which of two variants is faster? | **no, may be reversed** | a cheap instruction on the e5500 can be an expensive sequence on the host, `fmadd` for example |
| Time base | runs, 25 MHz | it follows the clock of the host, whatever the code did meanwhile |

The alternate time base shows how convincing a wrong number can be. It must run at the core clock, 80 times faster than the time base. In the emulator both counters gave almost the same value. A program that computes "cycles" from it gets a number that is wrong by a factor of 80 and looks plausible.[^timebase]

---

## Best Practices

1. Measure before and after each change, on the machine you optimize for.
2. Take the minimum of several runs with the real data size.
3. Compile everything with `-O2`; give special `-mcpu` options only to files with hot loops.
4. Choose the variant at run time with `GCIT_Family` and `GCIT_VectorUnit`.
5. Use several accumulators for long sums; the longer the latency, the more of them.
6. Go through memory in order and in blocks that fit into the L1 data cache.
7. Move conversions between integer and floating point out of the loop.
8. Look into the listing; an option promises, the listing shows.
9. Keep the simple version as a reference for correct results.

---

## Antipatterns

### 1. The Wrong CPU: `-mcpu=e5500`

```sh
ppc-amigaos-gcc -O2 -mcpu=e5500 -c loop.c       # wrong: 64-bit registers
ppc-amigaos-gcc -O2 -mcpu=e500mc -c loop.c      # right for the X5000
```

The name fits the machine, and the program may pass a short test. The upper halves of the registers get lost at a task switch, see [step 3](#step-3-choose-the-compiler-options).

### 2. The Global G4 Build

`-O3 -mcpu=7450` for the whole program puts AltiVec code anywhere, also in front of your test for the vector unit. Give the option only to the files that you call after the test.

### 3. The Vanished Work

```c fragment
start = time_base();
for (i = 0; i < n; i++)
    s += a[i];
ticks = time_base() - start;        /* wrong if s is never used: no loop is left */
sink = s;                           /* right: a store to a volatile variable */
```

### 4. The Unrolled Chain

```c fragment
s += a[i];                          /* wrong: unrolled, but still one chain */
s += a[i + 1];

s0 += a[i];                         /* right: two chains, added at the end */
s1 += a[i + 1];
```

### 5. The Column Walk

Reading a large image column by column needs a new cache line for every pixel, and with rows of 4 KiB or more also a new page. On the X5000 each page that is not in the TLB costs an exception. Exchange the two loops; [MMU](mmu.md#5-the-page-hopper-large-tables-with-a-wide-stride) has the code.

---

## Troubleshooting

| Symptom | Reason | Remedy |
|---|---|---|
| First run much slower than the others | cold caches and TLB, pages mapped on first access | warm up, then measure |
| Times jump between two values | the measurement is shorter than some ticks of 40 ns | repeat the work in a loop, or use the alternate time base on an e5500 |
| Time is 0 or absurdly small | the compiler removed the work | use the result |
| `OpenResource()` returns NULL | kernel without the resource, see step 2 | time base only |
| A counter stays 0 | counting frozen, or the item cannot be counted | `CounterMatch()`; `PMMCT_FreezeCounters` without `PMMC_Always` |
| Privilege violation in `CounterControl()` | called in user mode | `SuperState()` around it |
| Counts are too high | other tasks are counted | `Mark()` and `PMMC_Unmarked` |
| Program stops on an X5000 with an illegal instruction | AltiVec code from `-mcpu=7450 -O3` | build per CPU, select at run time |
| Wrong results at random, only on the X5000 | built with `-mcpu=e5500` | `-mcpu=e500mc` |
| Everything slower after a debugging session on an X5000 | possibly `SetBreakpoint()`, see step 2 | restart |
| Unrolling brings nothing | the chain is still there | separate accumulators, step 4 |

---

## Compared with the 68k and x86

Counting the cycles of single instructions and adding them up does not work here. The time of an instruction depends on its neighbors. Self-modifying code, unrolling to save every branch, and shifts instead of multiplications were good on a 68000; on an e5500 a multiplication by a variable takes 4 cycles in the background, and a predicted branch is almost free.

| Subject[^compperf] | PowerPC under AmigaOS 4 | 68k under AmigaOS 3.x | x86-64 under Linux | Where the comparison ends |
|---|---|---|---|---|
| Clock for short times | `mftb` | E clock, `ReadEClock()` | `rdtsc`, `clock_gettime()` | the time base is much slower than the core clock |
| Event counters | `performancemonitor.resource`, four items | none | `perf stat` | `perf` offers cache and branch events, too |
| Prefetch of data by the hardware | none described for the e5500 | none described for the 68060 | yes | a sequential loop needs `dcbt` here |

---

## What Is Not Known

No timing of a real machine is in this base: no copy speed in memory, no upload speed to video memory, no ratio between the machines. A frame budget for a Sam460 or a Classic can therefore not be derived from these pages; it has to be measured on the machine, with the method of Step 1. For large copies the SDK of FE Update 3 has a test program, `Examples/fsldma/copymemdma_test.c`, named in [Kernel and DOS History](../16_updates/kernel_dos_history.md#dma-in-copymem-is-off-by-default); what it prints on a board is not recorded here. Memory latency and bandwidth of the X5000, X1000 and Sam boards under OS 4, and the effect of `-mtune` in real programs, need somebody with the hardware. So does the question whether the counters of `performancemonitor.resource` 54.1 work on a real X5000; its code was read, not run.

---

## References

- NXP/Freescale, *e5500 Core Reference Manual*, Rev. 4: sections 2.8.6, 2.18, 5.1, 9.11 (table 9-47), chapter 10; table 3-36 (`dcbt`)
- Freescale, AN2203, *MPC7450 RISC Microprocessor Family Software Optimization Guide*, Rev. 2
- P.A. Semi, Hot Chips 18, 2006 ([slides](https://old.hotchips.org/wp-content/uploads/hc_archives/hc18/2_Mon/HC18.S2/HC18.S2T1.pdf))
- GCC manual, [RS/6000 and PowerPC options](https://gcc.gnu.org/onlinedocs/gcc-11.5.0/gcc/RS_002f6000-and-PowerPC-Options.html)
- SDK 54.25: `resources/performancemonitor.h`, `interfaces/performancemonitor.h`, `exec/exectags.h`; autodoc `performancemonitor.doc`
- Kernel files of FE Update 2 (54.30) and FE Update 3 (54.57), stock and debug

## See Also

- [Cores Compared](cores_compared.md) — latencies, caches and branch prediction per core
- [PowerPC for AmigaOS 4](powerpc_for_os4.md) — CPU detection, alignment, compiler options
- [Interrupts and Timers](../01_hardware/x5000/interrupts_and_timers.md) — time base and `timer.device`
- [Caches and DMA](caches_and_dma.md) — cache instructions and coherency
- [Memory Order and Atomic Operations](memory_model_and_atomics.md) — barriers and their cost in design
- [Cross Compiling](../12_toolchain/cross_compiling.md) — the compiler used here

[^opening]: Latencies: e5500 Core Reference Manual, chapter 10, and AN2203; the cycles per addition and the possible gains follow from them.
[^timebase]: The time base of the X5000 was read on the emulated machine, see [Interrupts and Timers](../01_hardware/x5000/interrupts_and_timers.md#time-base). Alternate time base: e5500 manual, section 2.8.6; a user program read it under exec 54.30.
[^where]: Version strings of the stock kernels. `OpenResource()` returned NULL with exec 54.30 on the emulated X5000 and Sam460ex, and a resource on the emulated Pegasos II (54.30) and Classic system (53.70); with 54.57 the start-up log and the resource list of the X5000 contain the module. The resource contains code for the PA6T, but the kernel of the X1000 does not contain the resource.
[^iface]: `GetInterface()` tried with 53.70 on Classic and 54.30 on the Pegasos II; the code read in the X5000 debug kernel 54.57, `0x0101C184` to `0x0101C1CC`.
[^items]: `performancemonitor.doc/-items-`; X5000 debug kernel 54.57, tables written at `0x0101CA54` and `0x0101CC50`. The table for other CPUs that the same function builds has the same four items; the AmigaOne kernel has a copy of it, but variants for single CPUs were not all followed. `CounterMatch()` answered 0xF, all four counters, for these items and 0 for the other 18, on the emulated Classic system (53.70 and 54.57) and Pegasos II (54.30). Limit of two instructions and the event numbers below: e5500 manual, chapter 10 and table 9-47.
[^rules]: Modes and freezing: `performancemonitor.doc`, for the freezing `MonitorControl`.
[^countercontrol]: X5000 debug kernel 54.57, `0x0101DA58`; the function that sets the event is at `0x0101CBC0`. FC: e5500 manual, table 2-53. Resource 52.1 has the same missing check: with 54.30 on the Pegasos II and 53.70 on Classic the function returned TRUE for `PMCI_L2DCacheMiss`.
[^counterget]: Classic debug kernels 53.70 and 54.57; the crash happened with 53.70 at the `mfspr` from SPR 937. MPC750 user's manual, section 2.1.2; 604e user's manual, section 2.1.2.5.3.
[^breakpoint]: X5000 debug kernel 54.57, `0x0101C880` and `0x0101C884`; BUCSR: e5500 manual, section 2.11.
[^options]: Assembly of GCC 11.5.0 (adtools) for 17 small functions. "Runs on" follows from the instructions that appeared.
[^chains]: Latencies: [Cores Compared](cores_compared.md#latencies). The accumulators, the numbers for 28 cycles and the picture are calculated from them, not measured. The integer operations at the end of this step: e5500 manual, sections 10.4.2.1 to 10.4.2.3 and table 10-4.
[^branches]: e5500 manual, sections 10.3 and 10.4.1.2; early conditions: section 10.6. `isel`: manuals of the e5500 and the e500v2; the assembler rejects it for the 60x, 7xx and 74xx.
[^memory]: e5500 manual, sections 5.1 and 10.4.3; platform caches: P5020 manual, chapter 8; PA6T: P.A. Semi, Hot Chips 18.
[^tlb]: e5500 manual, sections 1.2 and 10.3.1.1.
[^storemiss]: e5500 manual, sections 5.1, 5.3.1.2 and 5.5.4.1.
[^dcbt]: e5500 manual, table 3-36; nine open misses and the collecting of stores: section 5.1; misaligned accesses: section 4.9.7. That a loop gains is our conclusion.
[^cheap]: e5500 manual, table 10-4, and section 10.3.2 for the update forms; string instructions: [Exceptions and Privilege](exceptions_and_privilege.md#instructions-that-the-kernel-emulates).
[^example]: Run on four emulated systems. X5000 and Sam460ex (54.30) have no resource, the Classic system (53.70) is excluded by the test of the CPU family, and on the Pegasos II (54.30) the part with the counters ran.
[^compperf]: 3.x and 68k: `timer.doc` of the [NDK 3.2](https://aminet.net/dev/misc/NDK3.2.lha); cycles of shifts and multiplications: [M68000 User's Manual](https://bitsavers.org/components/motorola/68000/68000/M68000UM_AD_M68000_Microprocessor_Users_Manual_Rev8_1993.pdf), section 8; [M68060 User's Manual](https://bitsavers.org/components/motorola/68000/68060/MC68060UM_AD_Rev1_M68060_Users_Manual_1994.pdf), which describes neither event counters nor a prefetch of data. x86-64: [Intel SDM](https://cdrdv2-public.intel.com/825743/325462-sdm-vol-1-2abcd-3abcd-4.pdf), volumes 1 and 3; [clock_gettime(3)](https://man7.org/linux/man-pages/man3/clock_gettime.3.html), [perf-stat(1)](https://man7.org/linux/man-pages/man1/perf-stat.1.html), [perf-list(1)](https://man7.org/linux/man-pages/man1/perf-list.1.html).
