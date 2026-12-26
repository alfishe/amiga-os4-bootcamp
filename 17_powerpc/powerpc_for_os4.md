[← Home](../README.md) · [PowerPC](README.md)

# PowerPC for AmigaOS 4 — CPU Families, FPU, Vector Units, Caches

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE, all PowerPC models; measured with exec 53.89 on the emulated AmigaOne X5000; other machines and versions where marked

## Overview

PowerPC is the family of processors on which AmigaOS 4 runs. Apple, IBM and Motorola designed it in the early 1990s; the original Amiga had a Motorola 68000, a different kind of processor with other machine code. This article tells a C programmer what the PowerPC means for a program on AmigaOS 4: what is the same on all machines, what differs, how to ask the system about it, and which compiler options are safe.

For most programs the answer is short. Compile with the default options, and one binary runs on every machine. You need the details if you write fast inner loops, use vector instructions, generate code at run time, or access data at odd addresses.

"PowerPC" is not one target. The machines that run AmigaOS 4 range from the 603e to 64-bit e5500 cores. They share the 32-bit user instruction set, and differ in four things a program can notice: the floating-point unit, the vector unit, the cache line size, and the set of optional instructions. One binary runs on all of them only if it uses the common part, asks the system about the rest, and selects its fast paths at run time.

What happens otherwise can be hard to find. Compile a program with `-mcpu=e5500` for the core of the AmigaOne X5000, and it can compute wrong numbers without crashing. The option allows GCC to use the 64-bit registers of that core. AmigaOS is a 32-bit system and saves only the lower half of each register when it interrupts a task. In a test, a 64-bit value kept in one register had lost its upper half in 126 of 20,000 rounds.[^lost]

Register use and calling rules are a separate subject, see [PowerPC ABI](../04_executables/ppc_abi.md); the machines are listed in [Hardware Platforms](../00_overview/hardware_platforms.md), and the processor itself is explained in the section [PowerPC](README.md).

---

## The Model a Program Sees

```mermaid
flowchart TD
    P["Program: 32-bit, big-endian, user mode"] --> C["Common part:<br/>integer, branch, load and store"]
    P --> Q["GetCPUInfo()"]
    Q --> V["Vector unit:<br/>AltiVec or none"]
    Q --> L["Cache line size"]
    Q --> F["CPU family:<br/>the only hint about the FPU"]
    F -->|"all but E500"| F1["Classic FPU:<br/>hardware"]
    F -->|"E500 (A1222)"| F2["No classic FPU:<br/>emulated through SPE"]
    C --> X["Instruction missing in the core"]
    X --> K["Kernel, exec 53.89:<br/>emulates 4 string instructions"]
    X --> G["Anything else:<br/>exception, crash report"]
```

The last two boxes are about missing instructions only. The kernel also completes some misaligned accesses ([Alignment](#alignment)) and a few other cases without a report; [Exceptions and Privilege](exceptions_and_privilege.md#what-the-kernel-handles-without-a-report) has the list of all of them, with the kernels in which each was read.

Whatever the core can do, a program sees a **32-bit** machine. Pointers, `long` and the saved registers have 32 bits, also on the e5500 and the PA6T, which are 64-bit cores. It is always **big-endian**, while PCI devices are little-endian; see [PCI Express on the X5000](../01_hardware/x5000/pcie.md). It has **one CPU**: `GCIT_NumberOfCPUs` is 1 on the X5000, whose P5020 has two cores, see [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md). And programs run in **user mode**, where supervisor instructions are forbidden. Reading the time base is allowed: `mftb` and `mftbu` work.

AmigaOS 3.x described the CPU with the bits of `ExecBase->AttnFlags`. `GetCPUInfo()` replaces that mechanism. The field still exists, but its low bits describe the 68k processor and FPU that [Petunia](../04_executables/petunia_68k.md) offers to old programs, and only a few high bits name PowerPC families.[^attn]

---

## Which Options to Use

| Goal | Build | Selection |
|---|---|---|
| One binary for all machines | default options | none needed |
| Tuned instruction order for one CPU, still portable | default instruction set, `-mtune=` | none needed |
| AltiVec inner loop | [one extra file](../12_toolchain/building_projects.md#one-file-with-altivec) with `-O2 -maltivec` | `GCIT_VectorUnit` |
| Fast code for the e5500 | one extra file with `-mcpu=e500mc` | `GCIT_Family == CPUFAMILY_E5500` |
| SPE code for the A1222 | an older GCC with SPE support; **no such build was tried here**, see [below](#the-a1222-has-no-classic-fpu) | `GCIT_Family == CPUFAMILY_E500` |
| 64-bit integers in registers | not possible on AmigaOS 4 | |

---

## Families

The kernel sorts CPUs into families. The numbers are in an enumeration:

```c sdk=exec/exectags.h
    CPUFAMILY_UNKNOWN = 0,
    CPUFAMILY_60X     = 1,
    CPUFAMILY_7X0     = 2,
    CPUFAMILY_74XX    = 3,
    CPUFAMILY_4XX     = 4,
    CPUFAMILY_PA6T    = 5,
    CPUFAMILY_E300    = 6,
    CPUFAMILY_E5500   = 7,
    CPUFAMILY_E500    = 8
```

| Family | Models with a constant in the header | Seen in | Differs from the common part by |
|---|---|---|---|
| `60X` | 603e, 604e | PowerPC accelerator boards for classic Amigas | small caches, no vector unit |
| `7X0` (G3) | 750CXe, 750FX, 750GX | AmigaOne SE, XE, Micro-A1, Pegasos II | no vector unit |
| `74XX` (G4) | 7410, "Vger" (744x, 745x), "Apollo" (7445, 7447, 7455, 7457) | AmigaOne XE, Pegasos II | AltiVec |
| `4XX` | 405, 440 and 460EX variants | Sam440ep, Sam460ex, AmigaOne 500 | embedded core; the 405 has no FPU, the 440EP and 460EX have one |
| `PA6T` | PA6T-1682M | AmigaOne X1000 | 64-bit core, AltiVec-compatible unit |
| `E300` | 5121E | no supported machine known | |
| `E5500` | P50XX | AmigaOne X5000 | 64-bit core, no vector unit |
| `E500` | P10XX | A1222 | **no classic FPU**; SPE instead |

A constant in the header does not prove that a machine with this CPU ran AmigaOS 4: no supported machine with a 405 was found. The autodoc describes only the first three families and sends the reader to the header for the others.[^families]

---

## Asking the System

In short, a program that wants to use the vector unit asks like this:

```c fragment
uint32 vector = VECTORTYPE_NONE;            /* stays valid if the tag is unknown */
IExec->GetCPUInfoTags(GCIT_VectorUnit, &vector, TAG_DONE);
if (vector == VECTORTYPE_ALTIVEC)
    transform = transform_altivec;
```

`GetCPUInfo()` takes a tag list. The data of each tag is a **pointer to the variable** that receives the answer. Three values are 64 bits wide: `GCIT_FrontsideSpeed`, `GCIT_ProcessorSpeed` and `GCIT_TimeBaseSpeed`. A `uint32` variable there means that the call overwrites the next four bytes too.

The emulated X5000 answers like this:

| Tag | Type | Answer | Remark |
|---|---|---|---|
| `GCIT_NumberOfCPUs` | `uint32` | 1 | the chip has two cores |
| `GCIT_Family` | `uint32` | 7 | `CPUFAMILY_E5500` |
| `GCIT_Model` | `uint32` | 21 | `CPUTYPE_P50XX` |
| `GCIT_ModelString` | `CONST_STRPTR` | `Freescale P50XX (E5500 core)` | read-only |
| `GCIT_Version` | `uint32` | 0x1 | the autodoc promises 0x0102 for version 1.2 |
| `GCIT_VersionString` | `CONST_STRPTR` | `1.2` | agrees with the boot log |
| `GCIT_ProcessorSpeed` | `uint64` | 2,000,000,000 | |
| `GCIT_FrontsideSpeed` | `uint64` | 800,000,000 | platform clock |
| `GCIT_TimeBaseSpeed` | `uint64` | 25,000,000 | platform clock / 32 (P5020) |
| `GCIT_L1CacheSize` | `uint32` | 32,768 | data cache; the instruction cache has the same size |
| `GCIT_L2CacheSize` | `uint32` | 524,288 | per core |
| `GCIT_L3CacheSize` | `uint32` | 0 | the P5020 has 2 MiB of platform cache |
| `GCIT_CacheLineSize` | `uint32` | 64 | |
| `GCIT_VectorUnit` | `uint32` | 0 | `VECTORTYPE_NONE` |
| `GCIT_Extensions` | `CONST_STRPTR` | empty string | |
| `GCIT_CPUPageSize`, `GCIT_ExecPageSize` | `uint32` | 0x1000 | bit mask: bit *n* (value `1<<n`) = pages of 2^n bytes |
| `GCIT_CurrentCPUNum` | `uint32` | variable not changed | V54.48+ |

The last row shows why you should **initialize every variable**: a tag that the kernel does not know is skipped without an error. For a version, use the string and not the number, since the two disagree on this system. Do not compare model strings either. Their style differs from machine to machine: `Motorola MPC 7447/7457 Apollo` on the Pegasos II, `AMCC PPC460EX` on the Sam460ex, `604e` on Classic.

And a zero is an answer about the kernel, not about the chip. The P5020 does have a level 3 cache, two CoreNet platform caches of 1 MiB each, and the boot log shows the kernel reading the control register of the first. The kernel still reports 0, at least on the emulator, where this register reads 0, which means "cache disabled"; what a real board reports was not measured.[^answers]

The machine has its own query, `IExpansion->GetMachineInfo()`. Its answers for the X5000 are in [Programming the AmigaOne X5000](../14_driver_development/machine_x5000.md#telling-the-models-apart). Do not derive CPU features from the machine type.

---

## Floating Point

Interface calls pass `float` and `double` in the registers `f1` to `f8`, so the classic FPU is part of the ABI. All supported CPUs except the e500 have one.

### Not Every FPU Has Every Instruction

The e5500 lacks, among others, `fsqrt`, `fre`, `frsqrtes`, `fcpsgn`, and the rounding instructions `frim`, `frin`, `frip` and `friz`. Executing one raises an illegal-instruction exception, and the kernel does not help: it treats the instruction as a program error.[^fpu]

It does help with four others. `lswi`, `lswx`, `stswi` and `stswx` belong to the PowerPC user instruction set, but the e500 line of cores, including the e5500, leaves them out. The kernel completes them in software. `usbsys.device` executes two at each start. The program works, slower than intended, and nobody is told.

### The A1222 Has No Classic FPU

Its e500v2 cores have no floating-point registers. They calculate in the general registers with the Signal Processing Engine (SPE), whose instructions are incompatible with the classic FPU. AmigaOS runs ordinary programs there with emulation: a fast translator, called LTE by its users, and a slower compatible emulator for programs that the translator cannot handle. One published comparison with the FPU of the Sam460LE gives 11% to 83% of its speed for the fast path and around 1% for the slow one; we have not measured it.[^spe]

Code compiled for the SPE is fast but has a different ABI, because its floating-point arguments travel in general registers. A library can therefore use SPE code only inside, behind functions with the normal ABI. GCC 11.5.0 for AmigaOS cannot produce it: the option `-mspe` is rejected. Mainline GCC had SPE in its PowerPC back end up to version 7 and moved it to a separate target in version 8, which was removed later; the builds for AmigaOS that are named for the A1222 are GCC 6 ([Cross Compiling](../12_toolchain/cross_compiling.md)). We have neither built such a compiler nor run SPE code, and we know of no published library for AmigaOS that is built this way. For a port that calculates much in floating point, plan with the emulated FPU and the figures above until you have measured on the machine.[^spegcc]

---

## Vector Units

AltiVec exists on the G4 and, in a compatible form, on the PA6T. `GCIT_VectorUnit` returns `VECTORTYPE_ALTIVEC` for an AltiVec unit. On the emulated Pegasos II with a G4 it did, and `GCIT_Extensions` was `performancemonitor altivec`. The kernel for the PA6T contains the same value, see [Floating Point and Vectors](floating_point_and_vectors.md#what-a-program-can-ask). The header has no constant for the SPE of the e500.[^altivec]

An AltiVec instruction on an X5000 is an illegal instruction, and this decides how to build. Put vector code in **its own source file**, compiled with `-maltivec`, and keep the rest free of it. With the GCC of the SDK this one option allows the instructions, selects the calling convention that passes vectors in vector registers, and makes the compiler maintain `VRSAVE`; `-mabi=altivec`, often written next to it, adds nothing. [One File With AltiVec](../12_toolchain/building_projects.md#one-file-with-altivec) has the makefile rule and the table of options. With the option on, the compiler may use vector registers wherever it likes, also in code that runs before your check. Ask once, store a function pointer, and call through it. Always have the scalar version.

The system does the same: graphics.library contains AltiVec routines for the G4 and selects other code on the X5000, see [Acceleration](../06_graphics/acceleration.md). exec saves vector registers only for tasks that use the unit, and of these only the registers whose bit is set in `VRSAVE`: see [VRSAVE Is Not Optional](floating_point_and_vectors.md#vrsave-is-not-optional).

---

## 64-Bit Cores in a 32-Bit System

The e5500 runs AmigaOS in its 32-bit mode. The mode changes how addresses and condition bits are computed. It does not disable the 64-bit instructions, and instructions that set a 64-bit register still affect all 64 bits. So `ld`, `std` and `mulld` work. The trouble begins at the next interrupt:

```c sdk=exec/interrupts.h
    uint32  Flags;    /* Flags, describing the context (READ-ONLY)*/
    uint32  Traptype; /* Type of trap (READ-ONLY) */
    uint32  msr;      /* Machine state */
    uint32  ip;       /* Return instruction pointer */
    uint32  gpr[32];  /* r0 - r31 */
```

The context has 32 bits for each general register, and the exception code of the kernel stores and reloads them with `stw` and `lwz`. `lwz` clears the upper half.[^context]

<img src="assets/r14_upper_half.svg" width="900" alt="Register r14 as two halves in three stages: before the interrupt 0x00001234 and 0x00005678; the field gpr[14] of the context holds only the lower half; after the interrupt the upper half is zero">

*One register before, during and after an interrupt.*

The test from the beginning of this page kept 0x00001234_00005678 in `r14` during a loop of 131,072 steps and then looked at both halves. It ran 20,000 rounds in the emulator:

```text
short: lost 0 of 1
iteration 190: hi=00000000 lo=00005678
long: lost 126 of 20000
```

A single short run looks correct, which is what makes the error hard to find. exec 54.30 does the same: 108 of 20,000 rounds lost the upper half. The lower half always survived.

The compiler does not protect you. This is what GCC 11.5.0 makes of the same small functions with different options:

| Option | `long long` multiplication | `long long` to `double` | `a ? b : c` | Safe on AmigaOS |
|---|---|---|---|---|
| none | 32-bit instructions | library call | branch | yes, all machines |
| `-mcpu=e5500` | **`mulld`, 64-bit registers** | **`fcfid`** | `isel` | **no** |
| `-mcpu=e5500 -mno-powerpc64` | 32-bit instructions | library call | `isel` | only on cores with `isel` |
| `-mcpu=e500mc` | 32-bit instructions | library call | `isel` | only on cores with `isel` |
| `-mcpu=G5` | **`mulld`** | **`fcfid`** | branch | **no** |

With `-mcpu=e5500`, GCC also copied a 16-byte structure with `ld` and `std`. Code of this kind is the usual victim: no `long long` appears in the source.

---

## Caches

The size of a cache line is the difference that breaks programs. It is 64 bytes on the X5000, and `dcbz` clears 64 bytes there. The 604e, G3, G4, 440, 460EX and e500v2 have 32. A loop written for those CPUs, with one `dcbz` for every 32 bytes, clears memory behind the end of the buffer on the X5000. `GCIT_CacheLineSize` also gives the alignment that `CacheClearE()` uses.[^lines]

What the cache calls do on each machine is in [Caches and DMA](caches_and_dma.md). A program meets the caches in two situations:

| Situation | Problem | Call |
|---|---|---|
| Code written to memory, then executed | The new instructions are in the data cache, the CPU fetches old ones | `CacheClearE(addr, length, CACRF_ClearD \| CACRF_ClearI)`; [never `ClearI` alone](../13_diagnostics/known_defects.md#k11-cachecleare-for-generated-code) |
| A device reads or writes memory (DMA) | The device may see old data, or the CPU may see old data afterwards | `StartDMA()` and `EndDMA()`, see [Memory](../03_exec/memory.md) |

`LoadSeg()`, `MakeLibrary()` and `SetFunction()` flush the caches themselves. `CacheClearU()` flushes everything and costs accordingly; the autodoc recommends the version with an address. `CacheControl()` switches caches for the **whole system**, never for one task.

`CachePreDMA()` and `CachePostDMA()` have been obsolete since V50. Their autodoc adds a rule that is new compared with 3.x: memory is virtual, so a driver must expect that one buffer is several physical pieces.

---

## Alignment

System structures use 2-byte packing, and a file format may put a floating-point number at any offset. On the e5500, reading a `double` in place then costs a trip through an exception handler for each access, and reading a **`float`** in place ends the program. That is our conclusion from the manual and the code of the kernel, because the emulator hides the problem: it completes misaligned accesses without a visible exception. Copy the bytes with `memcpy()` into an aligned variable first.

Integers are harmless. The e5500 completes a misaligned integer load or store in hardware. It costs nothing extra inside an aligned doubleword, and one access per three cycles when it crosses the border. These accesses raise an alignment exception instead:[^align]

| Access | Requirement |
|---|---|
| **Floating-point load or store** | word aligned (4 bytes) |
| `lmw`, `stmw` | word aligned |
| `lwarx`, `stwcx.` | word aligned; must not be emulated |
| `ldarx`, `stdcx.` (64-bit) | doubleword aligned; must not be emulated |
| `dcbz` | page must be cached, copy-back |

The kernel emulates only a part of them:[^alignkernel]

| Instruction | Kernel 53.89 |
|---|---|
| `lfd`, `lfdu`, `stfd`, `stfdu`, `lfdx`, `lfdux`, `stfdx`, `stfdux` | completed in software |
| `lfs`, `lfsu`, `stfs`, `stfsu` | the entry is a stub that logs "Unimplemented opcode" and reports failure |
| `lfsx`, `stfsx` and their update forms, `lwarx`, `stwcx.` | not known to the handler: failure |
| `lmw`, `stmw` | no entry in the table: failure |
| `dcbz` | clears **32 bytes**, whatever the line size is |

The table was read in the debug kernel 53.89 of the X5000. The kernel 54.30 contains the same message text, but the handlers of 54.30 and 54.57 **were not compared** with it line by line, and the kernels of the other boards were not examined for this at all; what their cores do in hardware with a misaligned access differs too. The alignment exception has its own vector, 0x600, so the defect of the program exception in 54.30 and 54.57 named below the diagram does not apply to this path by itself.

After a failure the exception goes to the trap handler of the task, and without one the program has crashed. For the emulated instructions a kernel message says: "Execution will continue, but may be slowed down due to emulation." The debug command `alignment` with `warn` or `nowarn` switches it.

Together with the missing instructions of [Floating Point](#floating-point), this is what happens on an X5000 with kernel 53.89 when the core cannot do what the code asks:

```mermaid
flowchart TD
    I["Instruction that the e5500<br/>does not execute as it stands"] --> K{"Which kind?"}
    K -->|"misaligned integer<br/>load or store"| HW["Completed in hardware,<br/>no exception"]
    K -->|"lswi, lswx, stswi, stswx"| E1["Program exception:<br/>the kernel completes it in software"]
    K -->|"misaligned lfd, stfd<br/>and their forms"| E2["Alignment exception:<br/>the kernel completes it in software"]
    K -->|"misaligned lfs, stfs,<br/>lmw, stmw, lwarx, stwcx."| F["Alignment exception:<br/>the kernel reports failure"]
    K -->|"fsqrt, fre, frim and the like,<br/>any AltiVec instruction"| P["Illegal instruction:<br/>treated as a program error"]
    E1 --> S["The program continues, slower"]
    E2 --> S
    F --> T{"Trap handler<br/>of the task?"}
    P --> T
    T -->|"yes"| H["The handler decides"]
    T -->|"no"| C["Crash report"]
```

*Only the two boxes in the middle are help from the kernel. Everything to the right of them ends the program unless it has a trap handler, and on the X5000 such handlers have a [defect](../13_diagnostics/known_defects.md#k8-program-exceptions-jump-to-address-0) in exec 54.30 and 54.57.*

---

## Example: Ask Once, Then Choose

The program prints the CPU data and selects a routine that clears memory with `dcbz`, using the line size of the machine.

```c
#include <exec/exectags.h>
#include <proto/exec.h>

#include <stdio.h>
#include <string.h>

typedef void (*ClearFunc)(void *mem, uint32 size, uint32 line);

static void clear_plain(void *mem, uint32 size, uint32 line)
{
    (void)line;
    memset(mem, 0, size);
}

/* mem and size must be multiples of the line size, mem must be cacheable. */
static void clear_dcbz(void *mem, uint32 size, uint32 line)
{
    uint8 *p = mem;
    uint8 *end = p + size;

    for (; p < end; p += line)
        __asm__ volatile ("dcbz 0,%0" : : "r" (p) : "memory");
}

int main(void)
{
    uint32 family = CPUFAMILY_UNKNOWN, vector = VECTORTYPE_NONE;
    uint32 line = 0, l1 = 0, l2 = 0, cpus = 0;
    uint64 speed = 0, timebase = 0;
    CONST_STRPTR model = NULL;

    IExec->GetCPUInfoTags(
        GCIT_NumberOfCPUs,   &cpus,
        GCIT_Family,         &family,
        GCIT_ModelString,    &model,
        GCIT_ProcessorSpeed, &speed,
        GCIT_TimeBaseSpeed,  &timebase,
        GCIT_CacheLineSize,  &line,
        GCIT_L1CacheSize,    &l1,
        GCIT_L2CacheSize,    &l2,
        GCIT_VectorUnit,     &vector,
        TAG_DONE);

    printf("%s, family %lu, %lu CPU, %llu MHz, time base %llu Hz\n",
           model ? model : "unknown", family, cpus,
           speed / 1000000, timebase);
    printf("L1 %lu, L2 %lu, line %lu, vector unit %s\n", l1, l2, line,
           vector == VECTORTYPE_ALTIVEC ? "AltiVec" : "none");

    /* Choose the code path once, from facts, not from the machine name. */
    ClearFunc clear = clear_plain;
    if (line >= 16 && (line & (line - 1)) == 0)
        clear = clear_dcbz;
    else
        line = 16;

    uint32 size = 16 * line;
    uint8 *mem = IExec->AllocVecTags(size,
        AVT_Type,      MEMF_PRIVATE,
        AVT_Alignment, line,
        TAG_DONE);
    if (mem == NULL)
        return 20;

    memset(mem, 0xFF, size);
    clear(mem, size, line);

    uint32 left = 0;
    for (uint32 i = 0; i < size; i++)
        left += (mem[i] != 0);
    printf("%lu bytes cleared with %s, %lu left\n", size,
           clear == clear_dcbz ? "dcbz" : "memset", left);

    IExec->FreeVec(mem);
    return left == 0 ? 0 : 5;
}
```

Output on the emulated X5000:

```text
Freescale P50XX (E5500 core), family 7, 1 CPU, 2000 MHz, time base 25000000 Hz
L1 32768, L2 524288, line 64, vector unit none
1024 bytes cleared with dcbz, 0 left
```

The example shows the method, not a speed-up. Whether `dcbz` beats `memset()` was not measured on hardware.

---

## Best Practices

1. Build with the default options, and tune only with `-mtune=`.
2. Keep code for one CPU in a source file of its own, with its own options.
3. Ask for features with `GetCPUInfoTags()`, once at start, and store a function pointer.
4. Initialize every variable that receives an answer, and use `uint64` for the three clocks.
5. Always have a plain version of each fast routine.
6. Take the cache line size from `GCIT_CacheLineSize`.
7. Copy unaligned floating-point values with `memcpy()` before you use them.
8. Look at the assembler output if you use an option for one CPU: `ld`, `std` and `mulld` must not appear.

---

## Pitfalls

### 1. Assuming a 32-Byte Cache Line

```c fragment
/* Wrong: excerpt, clears beyond the buffer when a line has 64 bytes */
for (i = 0; i < size; i += 32)
    __asm__ volatile ("dcbz 0,%0" : : "r" (p + i));
```

<img src="assets/dcbz_line_size.svg" width="900" alt="A 96-byte buffer cleared by three dcbz: with 32-byte lines exactly the buffer, with 64-byte lines also the 32 bytes behind it">

*The same three instructions with both line sizes, for a buffer of 96 bytes.*

If the buffer starts on a 64-byte border and `size` is an odd multiple of 32, the last `dcbz` clears 32 bytes behind the end. With 96 bytes, that is the range from +96 to +127. Use `GCIT_CacheLineSize` as in the example, and require a size that is a multiple of it.

### 2. A 32-Bit Variable for a 64-Bit Answer

```c fragment
/* Wrong: excerpt, the kernel writes 8 bytes */
uint32 mhz;
IExec->GetCPUInfoTags(GCIT_ProcessorSpeed, &mhz, TAG_DONE);
```

The compiler does not warn, because the tag list has no types. Memory next to the variable is overwritten, and `mhz` holds the upper half, which is 0. Declare it as `uint64`.

### 3. Testing the Family to Find a Feature

```c fragment
if (family == CPUFAMILY_74XX)       use_altivec();   /* wrong */
if (vector == VECTORTYPE_ALTIVEC)   use_altivec();   /* right */
```

`family == CPUFAMILY_74XX` misses the X1000, which also has a vector unit. Ask for the feature: `GCIT_VectorUnit`. Compare families only for instructions that no tag describes, and treat an unknown family as the plain case, because new constants have been added over time.

### 4. Generated Code Without a Cache Flush

It works on an emulator, and it often works on hardware, until the line happens to be in the instruction cache. Call `CacheClearE()` with both `CACRF_ClearD` and `CACRF_ClearI`, and allocate the memory as `MEMF_EXECUTABLE`; see [Memory](../03_exec/memory.md).

### 5. Measuring Speed in an Emulator

The emulator reports 2000 MHz because the simulated firmware says so. Instruction timings, cache effects and alignment costs are not those of the board.

---

## Compared with AmigaOS 3.x and Linux

| | AmigaOS 4 | AmigaOS 3.x on 68k | Linux on PowerPC[^compcpu] |
|---|---|---|---|
| Program model | 32-bit, big-endian | 32-bit, big-endian | 32 or 64-bit, big or little-endian |
| Ask for features | `GetCPUInfo()` | `ExecBase->AttnFlags` | auxiliary vector, `/proc/cpuinfo` |
| Registers saved at an interrupt | lower 32 bits; FPU only if the interrupted program [had used it](exceptions_and_privilege.md#fpu-and-altivec-off-until-used); AltiVec with `VRSAVE` | those a server may use: `D0`, `D1`, `A0`, `A1`, `A5`, `A6` | general registers, 64 bits with a 64-bit kernel; FPU and vector registers at a task switch |
| Missing FPU | emulated on the A1222 | the math libraries calculate in software; `68040.library` emulates single instructions that the 68040 lacks | emulated in the kernel, if configured |
| Address of data at odd places | integers yes, floating point no | an address error on the 68000 | mostly completed by the kernel |

For a Linux programmer three things are different in daily work:

- There is no `/proc/cpuinfo` and no auxiliary vector with capability bits. `GetCPUInfo()` takes their place.
- An illegal instruction is not a signal to a handler of your program. By default it ends with the task suspended and a crash report.
- Tuning for the build machine is a bad default. A binary built with the option of one CPU is not a "faster PowerPC binary"; it may fail on other machines, and on its own as shown above.

---

## FAQ

**Is `long` 32 or 64 bits wide?** 32 bits, on every machine. Use `uint64` or `long long` for 64-bit numbers; the compiler builds them from two registers.

**Do I need a special version for the A1222?** Not to run: ordinary programs work there with emulated floating point. Programs that calculate much are slow and profit from SPE code.

---

## What Is Not Known

- What `GCIT_VectorUnit` and `GCIT_Extensions` return on a running A1222 or X1000.

---

## References

- SDK 54.25: `exec/exectags.h`, `exec/interrupts.h`, `exec/execbase.h`; autodoc `exec.doc` (`GetCPUInfo`, `CacheClearE`, `CacheClearU`, `CacheControl`, `CachePreDMA`)
- QEMU, [`target/ppc/cpu_init.c`](https://gitlab.com/qemu-project/qemu/-/blob/master/target/ppc/cpu_init.c): cache line sizes per CPU model
- Freescale, *e5500 Core Reference Manual*, Rev. 4; *QorIQ P5020 Reference Manual*, Rev. 5 ([nxp.com](https://www.nxp.com/))
- x5000-emu, `docs/debugging-boot.md` §10.8, `docs/x5000-peripherals.md` §12
- [Intuition Base: A1222 Plus](https://intuitionbase.com/articles/a1222-plus-amiga-one-plus), comparison of the FPU emulators
- [Kea Sigma Delta: Optimizing Code for the e500 SPE](https://keasigmadelta.com/?p=8295), ABI and compiler versions

## See Also

- [PowerPC ABI](../04_executables/ppc_abi.md): registers, stack frame, compiler options for data
- [AmigaOne X5000](../01_hardware/x5000/amigaone_x5000.md): the board around the e5500
- [Interrupts and Timers](../01_hardware/x5000/interrupts_and_timers.md): time base and decrementer
- [Petunia](../04_executables/petunia_68k.md): the 68k CPU that old programs see

[^lost]: Emulated X5000, exec 53.89; the test is described under [64-Bit Cores in a 32-Bit System](#64-bit-cores-in-a-32-bit-system). The numbers for 54.30 below come from the same machine.
[^attn]: `exec.doc/GetCPUInfo` and `exec/execbase.h`. The number of CPUs and the use of `mftb` were tried on the emulated X5000.
[^families]: Families and models from `exec/exectags.h` and `exec.doc/GetCPUInfo`. For the machines, the FPU of the 440EP and 460EX, and the A1222, the published sources are in [Hardware Platforms](../00_overview/hardware_platforms.md).
[^answers]: Emulated X5000 with exec 53.89, Pegasos II and Sam460ex with 54.30, Classic with 53.70. The log line is `cpccsr0 = 0x00000000`. From the P5020 manual: the platform caches (section 8.1) and the enable bit of this register (section 8.2.1), the core revision 1.2 (table 7-1), and the platform clock divided by 32 as the source of the time base after a reset (section 28.3.16).
[^fpu]: Missing instructions: *e5500 Core Reference Manual*, Table 3-1; the string instructions belong to a category that its section 3.1.1 does not list as supported. In a test with kernel 53.89, `fsqrt`, `fre`, `frsqrtes`, `frim` and `fcpsgn` all reached the trap handler of the task. The four emulated instructions were read in `kernel.debug` 53.89, 0x01003110 to 0x01003154; the case of `usbsys.device` is in x5000-emu, `docs/debugging-boot.md` §10.8.
[^spe]: Speeds: [Intuition Base](https://intuitionbase.com/articles/a1222-plus-amiga-one-plus). ABI and compiler versions: [Kea Sigma Delta](https://keasigmadelta.com/?p=8295). The rejected option was tried.
[^altivec]: `exec.doc/GetCPUInfo` and `exec/exectags.h`; Pegasos II with exec 54.30.
[^context]: Behavior of the 32-bit mode: *e5500 Core Reference Manual*, §2.7.1 and §3.2. Exception code: `kernel.debug` 53.89, 0x01003184 and following. The compiler table below comes from the assembler output of GCC 11.5.0.
[^lines]: X5000: reported by the kernel and tried with `dcbz` in the emulator. Other CPUs: definitions in QEMU, [`target/ppc/cpu_init.c`](https://gitlab.com/qemu-project/qemu/-/blob/master/target/ppc/cpu_init.c). Rules for the calls: `exec.doc`, entries `GetCPUInfo`, `CacheClearE`, `CacheClearU`, `CacheControl` and `CachePreDMA`.
[^align]: *e5500 Core Reference Manual*, §3.4.3.2 and §4.9.7. QEMU completed misaligned `lwz`, `lfs` and `lfd` without an exception.
[^spegcc]: [GCC 8 release notes](https://gcc.gnu.org/gcc-8/changes.html), section on PowerPC: the SPE support became the separate `powerpcspe` target. Rejection of `-mspe`: tried with the cross compiler of this knowledge base.
[^alignkernel]: Handler at 0x0105FCF4 and table of primary opcodes at 0x010D99C4 in `kernel.debug` 53.89; message and debug command are strings in the same file. A misaligned `lwarx` in a test arrived at the trap handler with the vector 0x600.
[^compcpu]: 3.x: `exec/execbase.h` and `68040.doc` in the [NDK 3.2](https://aminet.net/dev/misc/NDK3.2.lha), [Exec Interrupts](https://wiki.amigaos.net/wiki/Exec_Interrupts), [Task Traps](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node02C6.html), and the [ROM Kernel Reference Manual: Libraries](https://archive.org/stream/1990-beats-steve-amiga-rom-kernel-ref-3rd/1990-beats-steve-amiga-rom-kernel-ref-3rd_djvu.txt) for the math libraries. Linux: [getauxval(3)](https://man7.org/linux/man-pages/man3/getauxval.3.html), [`process.c`](https://github.com/torvalds/linux/blob/master/arch/powerpc/kernel/process.c), [`align.c`](https://github.com/torvalds/linux/blob/master/arch/powerpc/kernel/align.c), [`Kconfig`](https://github.com/torvalds/linux/blob/master/arch/powerpc/Kconfig), [`Kconfig.cputype`](https://github.com/torvalds/linux/blob/master/arch/powerpc/platforms/Kconfig.cputype).
