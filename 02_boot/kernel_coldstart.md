[← Home](../README.md) · [Boot Sequence](README.md)

# Kernel Cold Start — MMU Set-Up, Memory Systems, StartExec, First Tasks

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE on the AmigaOne X5000 (exec 53.89); other machines are compared below

## Overview

The cold start is the phase in which the AmigaOS kernel comes to life. The kernel, called *exec*, is the lowest layer of the system: it manages memory, tasks, interrupts and libraries. When the [loader](kicklayout_and_loader.md) calls it, none of that exists. There is no memory allocator, no task, no interrupt handler, and the MMU, the unit that translates the addresses of programs into those of the RAM, still uses the entries that the firmware wrote. At the end of the cold start multitasking runs, and the system modules can start.

You do not need this article to write a program. Read it if you debug crashes or drivers, or if you want to know why the system looks as it does. The address ranges chosen here are the ones in every pointer that you see in a crash log, and the access rights set here decide which stray writes are caught.[^cold]

The difficulty of this phase is a chain of circles. The kernel must build a memory system before it can allocate anything, but the memory system needs memory for its own tables. It must start exec.library, but exec.library is itself a resident module that needs a running exec. Most of the cold start is the breaking of such circles.

On AmigaOS 3.x this phase was short. Exec sized the RAM, put its base structure and a memory list there, and was ready, since it had no virtual memory. On AmigaOS 4 the kernel has a virtual address space, a page table and several layers of allocators, and most of the code between the first instruction and multitasking builds them.

That the kernel starts from nothing can be seen in the log. Every Amiga programmer knows that address 4 holds the pointer to **ExecBase**, the base structure of exec. The debug kernel looks there and reports `AbsExecBase points to 0x4E800020`. That is not an address. It is the opcode of the PowerPC instruction `blr`, left in RAM by whatever ran before. The kernel decides `No ExecBase found` and builds a new one.

---

## The Seven Phases

The flowchart gives the order. The number in a box is the phase, and the section with the same number below explains it:

```mermaid
flowchart TD
    A["1 · HAL_start: own stack,<br/>vector offsets, timers off"] --> B["2 · ColdStart: banner,<br/>CPU type, map of the<br/>address space"]
    B --> C["3 · Page table, stage 1<br/>mappings, caches on"]
    C --> D["4 · ExecBase in the data<br/>area, free page pool"]
    D --> E["5 · Struct allocators,<br/>virtual ranges, heaps,<br/>intercept areas"]
    E --> F["6 · Scan for RomTags:<br/>87 found"]
    F --> G["6 · SINGLETASK residents:<br/>priorities 120, 110, 106"]
    G -->|"the fourth: exec.library,<br/>priority 105"| H["7 · StartExec: interrupts,<br/>scheduler, watchdog,<br/>page allocator"]
    H --> I["7 · exec.task added,<br/>multitasking on"]
    I --> J["COLDSTART residents<br/>run on exec.task"]
```

Each phase adds something that all later code relies on. The picture shows from which phase on each of these things exists:

<img src="assets/coldstart_what_exists_when.svg" width="980" alt="Nine rows, from stack to multitasking, against the seven phases of the cold start as columns; a bar starts in the phase that creates the thing: stack in phase 1, address map in 2, own translations and caches in 3, ExecBase and page pool in 4, allocators and heaps in 5, resident list in 6, interrupts and tasks in 7">

*Read a column from top to bottom to see what code of that phase may use. A SINGLETASK resident runs in the last column but one: it has memory and no task.*[^exists]

### Which Phase Printed This Line?

The debug kernel puts the name of the printing function in brackets before each line. With `debuglevel=7` these names lead to the phases; phase 1 prints nothing.[^prefix]

| Phase | Names in brackets, in the order of their first line | Text that marks the phase |
|---|---|---|
| 2 | `ColdStart`, `mem_enable_munge`, `HAL_InitCPU`, `HAL_GetMemoryMap` | `[ColdStart] ExecSG`, `[HAL_InitCPU] CPU: e5500 1.2`, the four `Node` lines |
| 3 | `HAL_SetupMMU`, `rebuild_segment_info`, `HAL_SetupMemoryEnvironment`, `InternalMapMemory`, `HAL_BookECacheControl`, `HAL_BookEDCacheOn` | `[ColdStart] Setting up MMU` to `new registers: l1csr0 = ...` |
| 4 | `ColdStart`, `radix_tree_init`, `mark_pages`, `HAL_AddAllocatorPages` | `AbsExecBase points to` to `Main interface created at` |
| 5 | `struct_alloc_init`, `rmap_init`, `HAL_CreateKernelStack`, `HAL_CalibrateTimer`, `default_init`, `mem_init`, `HAL_SetupMemoryEnvironment2`, `init_kernel_heap` | `Initializing struct allocator` to `[ColdStart] Setting up kernel caches` |
| 6, scan | `res_init`, `HAL_GetResidentArea`, `FindAllTags`, `ColdStart`, `HAL_i2c_register_device` | `Scanning ROM tags`, `Done (87 tag(s) found)`, `Initializing emulation`, `Checking for OpenFirmware`, the four I²C buses |
| 6, residents | `_impl_InitCode`, `_impl_InitResident`, `HAL_AllocFlushBuffer`, `_impl_CreateLibrary` | `About to init SINGLETASK resident modules`, then one `Initializing` line per resident |
| 7 | `StartExec`, `HAL_InitInterruptController`, `HAL_mpic_Init`, `HAL_SetupMachineEvents`, `HAL_GetDefaultQuantum`, `HAL_SetupWatchdog`, `page_buddyalloc_convert_from_boot`, `_impl_AddTask`, `HAL_InitTaskContext`, `HAL_FillCPUInfo`, `rmap_dump`, `HAL_InitBoard` | `[StartExec] IExec = ...` to `About to init RTF_COLDSTART resident modules` |

Three names tell you nothing about the phase. `ColdStart` is the main function and announces every step. `mem_alloc` (`Created primary heap emu cache`) appears from phase 6 on whenever a size class is used for the first time, and `_impl_FindResident` and `_impl_OpenLibrary` appear wherever a module looks for another. Kernel 54.57 puts a processor number and a time stamp in front of every line from the first resource map of phase 5 on (`#0: 0.228000: [ColdStart] ...`); the names are the same.

### 1. HAL_start: First Instructions and Stack

The loader calls `HAL_start` with interrupts disabled. This is a shortened listing of the first instructions, from the stock kernel after relocation; the debug kernel has its data 0x20000 higher.

```asm
    lis   r1, 0x0213          ; r1 = 0x02130000 = kernel data + 64 KiB
    ori   r1, r1, 0x0000      ; both halves were patched by the loader
    mfmsr r9
    ori   r9, r9, 0x30
    xori  r9, r9, 0x30        ; clear IS and DS: translate in address space 0
    mtmsr r9
    isync
    sync
    ; if r5:r6 == "FDTVALID", store r7 (device tree) for later
    ; write the interrupt vector offsets, set TCR = 0
    ; load SRR0 with the main function and SRR1 with 0x3000 (FP and ME)
    rfi
```

The kernel leaves this code with `rfi`, a return from an interrupt that never happened. That instruction loads the program counter and the machine state register (MSR) in one step. Afterward floating point and machine check exceptions are on, external interrupts are off.

The stack is not allocated, because no allocator exists. It is simply the first 64 KiB of the kernel's own data section. It stays in use: the log later names it `Exec stack: 0x02140000 - 0x02150010`, and the task `exec.task` inherits it.

### 2. The Map of the Address Space

The board support code is compiled into the kernel. The device tree is not used to find devices, so the X5000 kernel starts on no other board.

**How the kernel identifies the machine** is short, because there is little to identify. It prints the core as `[HAL_InitCPU] CPU: e5500 1.2`; the two digits are the last two of the Processor Version Register (PVR), the major and minor revision of the core: an emulated core with PVR 0x80240012 gives 1.2, one with 0x80240020 gave 2.0. It does not look at the chip to find the board: kernel 53.89 reports the machine type of the X5000/20 on any chip, and only 54.30 reads the System Version Register of the chip to tell a P5020 (0x8228xxxx with the security engine, 0x8220xxxx without) from a P5040 (0x8204xxxx), see [Programming the AmigaOne X5000](../14_driver_development/machine_x5000.md#telling-the-models-apart). Which PVR values the kernel accepts, and what it does with an unknown one, was not examined; no line of the log reports a check. The special registers that the kernel reads and writes are collected in [what the kernels use](../17_powerpc/kernel_register_use.md), and what it expects of the board in [What the System Needs](what_the_system_needs.md).[^ident]

The first result of this phase is a map of the **effective** (virtual) address space:

| Range | Name in the log | Content |
|---|---|---|
| 0x80000000 to 0xFFFFFFFF | IO area | registers, PCI Express windows, kernel heap from 0xE0000000 |
| 0x70000000 to 0x7FFFFFFF | executable memory, 256 MiB | code loaded from disk |
| 0x10000000 to 0x6FFFFFFF | page memory, 1.5 GiB | heaps, stacks, library bases, everything allocated at run time |
| below 0x10000000 | | low memory, mapped one to one: vectors, page table, Kickstart |

<img src="assets/effective_address_space.svg" width="980" alt="The 4 GiB address space to scale with the places of main(), an allocation and the stack, next to a zoom of the Kickstart region with SysBase, IExec and Forbid(); user mode can write to Kickstart data and constants, not to code, page table and vectors">

*The whole address space to scale on the left, the Kickstart region enlarged on the right. The six addresses are the output of the [example](#example-check-the-results-of-the-cold-start), the write rights are explained in [phase 3](#3-mmu-code-is-protected-data-is-not).*[^picture]

These are address ranges, not RAM. The machine has 2 GiB of RAM, and the two ranges for programs cover 1.75 GiB. Where a page of RAM appears in them is decided when it is mapped.

Keep the picture in mind for debugging; more ranges are in the [Address Map](../01_hardware/x5000/address_map.md#reading-a-pointer). A pointer 0x6FFAxxxx is allocated memory, 0x7Fxxxxxx is code of a program or a disk-based library, 0x01xxxxxx is Kickstart code. A pointer below 0x10000000 that is not in the Kickstart is suspicious, unless it points into a [window of an extended memory object](../03_exec/virtual_memory_pager.md#rules-for-windows).

### 3. MMU: Code Is Protected, Data Is Not

The kernel places its page table at 0x01000000, exactly over the loader, which is dead by now. The table is 8 MiB. That size is no accident: 2^20 pages of 4 KiB in a 32-bit address space, 8 bytes each. It is **one flat array, indexed by the page number**, and the miss handler can load any entry with one access.

The log nevertheless calls it a hash table (`g_htaborg`, `SR[0]` to `SR[15]`). Those names come from older PowerPC processors, whose MMU walked a hashed table and had 16 segment registers. The e5500 has neither. Apparently the software view was kept while the hardware layer below it was replaced; we conclude that from the names and the contents of the table.

Five mappings make up the first stage. The attribute values are those of `exec/memory.h`:[^stage1]

| Range | Attributes | Decoded |
|---|---|---|
| 0x01000000, 8 MiB: page table | 0x44 | supervisor writes, user reads; coherent |
| 0x02000000, 0x140000: Kickstart constants | 0xC0 | read-only for everybody; not enforced, see below |
| 0x02140000, 0x25FFFF: Kickstart data | 0x80 | everybody reads and writes |
| 0x01800000, 0x7FFFFF: Kickstart code | 0xC0 | read-only for everybody |
| 0x00000000, 0x3000: vectors | 0x80 | everybody reads and writes |

```c sdk=exec/memory.h
    MEMATTRF_SUPER_RW         = (0L<< 6),
    MEMATTRF_SUPER_RW_USER_RO = (1l<< 6),
    MEMATTRF_SUPER_RW_USER_RW = (2l<< 6),
    MEMATTRF_SUPER_RO_USER_RO = (3l<< 6),
    MEMATTRF_RW_MASK          = (3l<< 6),
```

Read the rows for code and data together. Kickstart **code is write-protected**, so a stray write there causes an exception. Kickstart **data, including ExecBase, is writable by every program**, and that does not change later: in the running system the page of ExecBase can still be written from user mode. AmigaOS 4 is not a protected operating system; it is a system with some protected areas.

The other rows promise more or less than they keep, because fixed entries in TLB1, one of the two translation buffers of the processor, take precedence over the page table:[^rights]

- The **constants** are marked read-only, but the fixed entries from 0x02000000 on allow writing in user mode, for constants and data alike. A program can store a word at 0x02000000 without an exception.
- The **page table** is marked readable, but in 53.89 and 54.30 a program cannot read it: a fixed entry for the supervisor only covers the range. 54.57 allows reading, see [MMU](../17_powerpc/mmu.md#tlb1-what-is-mapped-for-good).
- The **vectors** lose their open rights before programs run. In the running system their pages, 0x0000 to 0x2FFF, are marked invalid. An access by a program ends in a data storage exception, which is how a NULL pointer is caught.

After the mappings, the kernel switches address space, so that its own translations replace those of U-Boot, and enables the L1 and L2 caches. The e5500 has two address spaces, selected by the bits IS and DS of the MSR, and every fixed translation belongs to one of them. U-Boot and the loader run in **space 0**, and phase 1 made sure that the kernel starts there too. The kernel writes its own fixed entries for **space 1** and then sets IS and DS. From then on ExecSG and all tasks run in space 1. Space 0 does not disappear: every exception enters it, because the processor clears IS and DS, so the kernel keeps a one-to-one map there for the first instructions of its exception code. [TLB1: What Is Mapped for Good](../17_powerpc/mmu.md#tlb1-what-is-mapped-for-good) lists the entries of both spaces.

The order of these steps in the log, with the two moments at which the owner of the translations changes:

```mermaid
sequenceDiagram
    participant F as Entries of U-Boot
    participant K as Kernel
    participant T as Page table at 0x01000000
    participant C as Caches
    Note over F,K: the kernel runs on the one-to-one<br/>map that the firmware left
    K->>T: HAL_SetupMMU: 8 MiB over the dead loader
    K->>T: map the page table itself, attributes 0x44
    K->>T: map constants 0xC0, data 0x80,<br/>code 0xC0, vectors 0x80
    K->>F: Enabling MMU: switch from address space 0 to 1
    Note over K,T: from here the kernel's own<br/>translations are in force
    K->>C: L2 on, L1 invalidated and on
    Note over K: only now: look at address 4,<br/>build ExecBase
```

The fourth arrow is the hand-over. Before it the kernel depends on what U-Boot set up, after it on its own entries, and it looks for an old ExecBase only when that is done.[^mmuorder]

### 4. ExecBase and Physical Pages

ExecBase is built inside the kernel's data area, at 0x022E7CB2 in the observed boot. The address is only 2-byte aligned, as the structures have 68k packing. It has 151 jump table entries for 68k programs, and next to it lies the main interface `IExec` at 0x021828D4.

Then the kernel counts pages:

```text
[mark_pages] Marking pages from 0x00000000 to 0x00002FFF as used
[mark_pages] Marking pages from 0x01000000 to 0x0239FFFF as used
[HAL_AddAllocatorPages] Free pages in pool = 519263
[HAL_AddAllocatorPages] Total pages in pool = 524288
```

524,288 pages of 4 KiB are the 2 GiB of RAM. Everything the loader left behind, including the module table at 0x3200 and the raw files, is now free memory.

### 5. Memory Systems

Three layers appear, each built on the one before:

```mermaid
flowchart LR
    P["Page pool<br/>physical pages"] --> S["Struct allocators<br/>fixed-size kernel objects"]
    S --> R["Resource maps<br/>virtual address ranges"]
    R --> H["Heaps<br/>primary, executable, kernel"]
    H --> U["AllocVecTagList()"]
```

**Struct allocators** hand out kernel objects of one size: page descriptors, boundary tags, memory areas. They need nothing but whole pages, which breaks the circle "allocator needs memory". **Resource maps** manage ranges of addresses: 0x70000000 to 0x7FFFFFFF for code, 0x10000000 to 0x6FFFFFFF for data, 0xE0000000 upward for the kernel heap. The **heaps** on top serve allocations. The primary heap has 31 size classes from 16 to 8192 bytes; larger requests get whole pages.

The kernel also registers areas that exist to be hit: interceptors for the **custom chip registers, the CIAs and the ROM space** of a classic Amiga. An old program that pokes 0xDFF000 meets no hardware. Judging by the names in the log, the interceptor can handle the exception.

### 6. Residents

The kernel scans 0x02000000 to 0x0239FFFF, the areas for constants and data, for RomTags, the headers of [resident modules](resident_modules.md), and finds 87. The range ends where the stage 1 mapping of the Kickstart data ends. The kernel does not scan the code area: the tags lie among the constants and only point into the code.

Then it initializes the residents with the flag `RTF_SINGLETASK`. There are five. The fourth in order is exec.library itself, and its init function is `StartExec`.

### 7. StartExec: Interrupts, Scheduler, First Task

`StartExec` does what needs a complete memory system:

1. Initialize the interrupt controller (MPIC): 248 sources in the software; the chip reports 195, which its manual defines as the number of the highest source minus one.
2. Install the exception handlers from 0x100 to 0x2400.
3. Enable the decrementer, the CPU's count-down timer, as the source of task switches.
4. Set up the scheduler and the watchdog.
5. Create exec.library and utility.library as real libraries.
6. Convert the boot page pool into a buddy allocator.
7. Add the first task, `exec.task`, whose stack is the one currently in use.
8. Enable interrupts.

```text
[StartExec] Adding exec.task
[StartExec] Going to enable interrupts (SysBase = 0x022E7CB2)
[StartExec] Enabling multitasking (SysBase = 0x022E7CB2)
[StartExec] Let the good times roll !!! Multitasking enabled
[StartExec] About to init RTF_COLDSTART resident modules
```

Step 7 turns the running code into a task after the fact. Before it, the CPU executed a program without a name. Afterward the same code continues as `exec.task`, and another task can interrupt it.

The sequence diagram shows why this start cannot be an ordinary function call. The left lifeline is code without a task; it calls the residents one by one and never gets control back from the fourth:

```mermaid
sequenceDiagram
    participant L as loader
    participant C as Kernel start code, no task
    participant R as SINGLETASK residents
    participant S as StartExec
    participant T as exec.task
    L->>C: HAL_start, interrupts disabled
    Note over C: phases 1 to 5: stack, map,<br/>MMU, ExecBase, memory systems
    Note over C: phase 6: 87 RomTags found
    C->>R: flush.resident 120, expansion.library 110,<br/>post reset code of timer.device 106
    R-->>C: each returns
    C->>S: exec.library, priority 105
    Note over S: MPIC, exception handlers, decrementer,<br/>scheduler, watchdog, buddy allocator
    S->>T: add exec.task on the stack in use
    Note over S,T: the same code goes on as a task,<br/>interrupts are enabled
    T->>T: COLDSTART residents, 127 down to -60
    Note over C: never resumed: uhci_early_stop 102<br/>is not started from this loop
```

One consequence is visible in the list of residents. `StartExec` does not return to the loop that initializes the SINGLETASK residents. The fifth of them, `uhci_early_stop` with priority 102, comes after exec.library (105) in the list, and the log shows it starting in the COLDSTART pass, because it carries both flags. We conclude that a resident with `RTF_SINGLETASK` alone and a priority below 105 would never start.

---

## The First Tasks

`exec.task` initializes one resident after the other, up to `strap` and dos.library, and the drivers among them add tasks of their own:

| Order | Task | Added by | Purpose |
|---|---|---|---|
| 1 | `exec.task` | `StartExec` | runs the rest of the boot |
| 2 | `idle.task` | resident `idle.task`, priority 90 | runs when nothing else is ready |
| 3 | `bootimage` | graphics start | draws the boot picture |
| 4 | `input.device` | input.device | input events |
| 5 | `Mounter Task` | mounter.library | looks at announced disks |
| 6 onward | SATA ports, USB stack, USB controllers | drivers | device I/O |

The table gives the order. The diagram adds who was at work when each task appeared: every arrow is labeled with the resident that `exec.task` was initializing at that moment, and its priority.

```mermaid
flowchart LR
    SE["StartExec"] --> ET["exec.task"]
    ET -->|"idle.task, 90"| IT["idle.task"]
    ET -->|"Graphics Startup, 63"| BI["bootimage"]
    ET -->|"input.device, 40"| ID["input.device"]
    ET -->|"mounter.library, -45"| MT["Mounter Task"]
    ET -->|"massstorage.usbfd, -46"| MN["MassStorage Notifier"]
    ET -->|"p5020sata.device launch, -46"| SP["p5020sata.device<br/>Port 0, Port 1"]
    ET -->|"usbsys.device, -48"| US["USB stack"]
    ET -->|"USB boot point delay, -49"| EH["EHCI Controller Task<br/>Unit 0, Unit 1"]
    ET -->|"strap, -60: dos.library"| DS["five service processes<br/>of dos.library"]
    ET -->|"strap, -60: dos.library"| IC["Initial CLI"]
```

All these tasks start while one task, `exec.task`, works through the list. A driver task that is added at −46 runs in parallel with the residents below it. That is why the driver of a boot disk has to wait for the mounter before its init code returns, see [The DOS Boot](dos_boot.md#from-the-driver-to-the-boot-node-announcedevice).[^tasks]

You will not find `exec.task` in a running system. Its last action is to remove itself: `initial doslib create task now ending`. See [Resident Modules](resident_modules.md) and [The DOS Boot](dos_boot.md).

---

## Time Base and Quantum

The time base of the CPU runs at the platform clock divided by 32: 800 MHz / 32 = 25 MHz. That is the default of the P5020 (the P5040 of the X5000/40 divides by 16), which could also use an external clock signal.[^timebase] The kernel does not measure the rate. It believes the bus frequency that came from U-Boot through the loader.

The default quantum, the time slice of a task, is 0x1312D0 ticks. That is 1,250,000 / 25 MHz = 50 ms. A CPU-bound task at the same priority can delay yours by that much.

Neither value is common to all machines. The kernel for the Sam460ex uses a constant of 33,333,333 ticks, which is 29 ms at the 1150 MHz of the emulated board; see [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md#the-quantum-is-50-ms).

---

## Example: Check the Results of the Cold Start

The program reads back clocks, page size, and the place of ExecBase and `IExec`. `GetCPUInfoTags()` stores the speeds as 64-bit values; a 32-bit variable is [a pitfall](#4-a-32-bit-variable-for-a-64-bit-clock).

```c
#include <exec/exectags.h>
#include <proto/exec.h>
#include <stdio.h>

static const char *range_name(const void *p)
{
    uint32 a = (uint32)p;

    if (a < 0x01000000UL) return "low memory";
    if (a < 0x01800000UL) return "page table";
    if (a < 0x02000000UL) return "Kickstart code";
    if (a < 0x03000000UL) return "Kickstart constants and data, or free RAM";
    if (a < 0x10000000UL) return "physical RAM, not mapped for programs";
    if (a < 0x70000000UL) return "page memory";
    if (a < 0x80000000UL) return "executable memory";
    return "I/O area or kernel heap";
}

int main(void)
{
    CONST_STRPTR model = "?", version = "?";
    uint64 bus = 0, cpu = 0, timebase = 0;
    uint32 pages = 0;
    APTR heap = IExec->AllocVecTags(64, AVT_Type, MEMF_PRIVATE, TAG_DONE);

    IExec->GetCPUInfoTags(GCIT_ModelString, &model,
                          GCIT_VersionString, &version,
                          GCIT_FrontsideSpeed, &bus,
                          GCIT_ProcessorSpeed, &cpu,
                          GCIT_TimeBaseSpeed, &timebase,
                          GCIT_ExecPageSize, &pages,
                          TAG_DONE);

    printf("%s %s, CPU %llu Hz, bus %llu Hz, time base %llu Hz, page mask 0x%lx\n",
           model, version, cpu, bus, timebase, pages);
    printf("SysBase    %p  %s\n", SysBase, range_name(SysBase));
    printf("IExec      %p  %s\n", IExec, range_name(IExec));
    printf("Forbid()   %p  %s\n", IExec->Forbid, range_name(IExec->Forbid));
    printf("main()     %p  %s\n", main, range_name(main));
    printf("allocation %p  %s\n", heap, range_name(heap));
    printf("stack      %p  %s\n", &heap, range_name(&heap));

    IExec->FreeVec(heap);           /* FreeVec(NULL) is allowed */
    return 0;
}
```

Output on the emulated X5000:

```text
Freescale P50XX (E5500 core) 1.2, CPU 2000000000 Hz, bus 800000000 Hz, time base 25000000 Hz, page mask 0x1000
SysBase    0x22e7cb2  Kickstart constants and data, or free RAM
IExec      0x21828d4  Kickstart constants and data, or free RAM
Forbid()   0x1826afc  Kickstart code
main()     0x7fbd85d0  executable memory
allocation 0x5bd1b510  page memory
stack      0x56ca9ce4  page memory
```

The boundaries in `range_name()` are those of this kernel on this board. They are good for reading a crash log, not for decisions in a program.

---

## Kernel Options

The options come from the firmware variable `os4_commandline`, see [Firmware and amigaboot](firmware_and_amigaboot.md).[^options]

| Option | Effect | When to use | When not |
|---|---|---|---|
| `serial` | debug output on the first serial port | always during development | the port is needed by a program |
| `debuglevel=N` | amount of output of the debug kernel, 0 to 20; 7 already names every task and resident | boot problems | normal work: it slows the system down |
| `munge` | memory munging: marks freed memory (0xDEADBEEF, 0xFEFEBEEF) and uninitialized memory (0xABADCAFE); the values show up as fault addresses in crash logs | search for use after free | performance tests |
| `nofpuemu` | `AttnFlags` in ExecBase describe a 68020 without FPU | testing how 68k programs behave without an FPU | normal use |
| `moremem` | memory size from the device tree | more than 2 GiB of RAM | [direct boot](loader_contract.md#the-direct-boot-of-the-emulator) in the emulator: no tree |

The AmigaOS wiki is not right about all of them. It says that `serial` sends the output to the port "instead of" the memory buffer, but kernel 53.89 fills both, see [Kernel Debug Output](../13_diagnostics/kernel_debug_output.md). It lists `baudrate` for the speed of the serial port, but no kernel 53.89, release or debug, contains a string with `baud`, so the option probably has no effect there; we did not try it.

About `munge` on the release kernel the wiki contradicts itself: the option works with both kernels, and it does nothing on a release kernel. The code of 53.89 supports the first statement. The release kernel reads the option and then fills memory with 0xABADCAFE and 0xDEADBEEF, only without a message. We tried it with the debug kernel only.

---

## Best Practices

1. Develop with the debug kernel in a second `LABEL` and with `serial` in `os4_commandline`.
2. Read the first digits of a pointer before you do anything else with a crash log; the [Address Map](../01_hardware/x5000/address_map.md#reading-a-pointer) has the ranges.
3. Never build the addresses of this article into a program: they change with kernel and machine.
4. Ask the system for clocks and page sizes with `GetCPUInfoTags()`.
5. Put early hardware work into a `RTF_COLDSTART` resident; use `RTF_SINGLETASK` only for what must happen before interrupts are on.

---

## Pitfalls

### 1. Address 4 as a Test for a Running System

```c fragment
/* Wrong in code that starts before exec: old RAM contents pass the test */
if (*(volatile uint32 *)4 != 0)
    use_exec();
```

"Address 4 is not zero, so exec runs" fails in code that starts before exec. RAM keeps old contents, and here the old content was the opcode of an instruction. Do not check at all, or verify the structure behind the pointer after a range check: `ChkBase` holds the complement of the address. Do not require 4-byte alignment, because the ExecBase of the observed system is at 0x022E7CB2. Which tests the kernel itself makes was not examined.

### 2. Waiting in a SINGLETASK Resident

A resident with `RTF_SINGLETASK` cannot wait for a signal or open a device. There is no task yet, `Wait()` has nothing to switch to, and only a few residents have run. Use `RTF_COLDSTART` unless the code must run before interrupts are enabled, such as stopping a DMA engine that the firmware left active.

### 3. Trusting the Protection of Kickstart Memory

Only the code is read-only in practice. The data area and, through the TLB1 entries, the constants can be written from user mode, so a stray pointer can damage the system. Treat every write through a bad pointer as able to destroy ExecBase, and look for the pointer's origin with `munge`, which exposes freed and uninitialized values.

### 4. A 32-Bit Variable for a 64-Bit Clock

```c fragment
uint32 cpu;                         /* wrong: the call writes 8 bytes */
IExec->GetCPUInfoTags(GCIT_ProcessorSpeed, &cpu, TAG_DONE);
```

```c fragment
uint64 cpu = 0;                     /* right */
IExec->GetCPUInfoTags(GCIT_ProcessorSpeed, &cpu, TAG_DONE);
```

The three clock tags store 64 bits, so the function also overwrites the four bytes after a 32-bit variable. The compiler cannot warn, because a tag list has no types; see [PowerPC for AmigaOS 4](../17_powerpc/powerpc_for_os4.md#asking-the-system).

---

## Compared with AmigaOS 3.x and Linux

| Step | AmigaOS 4 on the X5000 | AmigaOS 3.x | Linux on PowerPC[^systems] |
|---|---|---|---|
| First code | `HAL_start`, called by the loader | reset vector in ROM | entry point of the kernel image, called by the boot loader |
| Who relocates the kernel | the loader, before the start | nobody: fixed ROM addresses | the kernel itself, if it is relocatable |
| Knowledge of the board | compiled into the kernel | autoconfig for expansion boards, the rest fixed | device tree |
| Address space | one for all programs, with a page table | one for all programs, without virtual memory | one per process |
| First task | `exec.task`, which removes itself after the boot | – | the idle task, then `init`, which stays |
| Drivers | residents by priority | residents by priority | initcalls by level |

Four consequences for programmers of these systems:

- **`MEMF_CHIP` and the memory list**: on 3.x the boot code adds chip and fast RAM to a list, and allocations walk it. Here the list is a facade. Allocations come from the heaps above.
- **There is no `init` process.** The task that initializes the system is `exec.task`, and it ends. No task is the parent of all others.
- **The kernel does not relocate itself, and it does not learn its devices from a device tree.** The loader did the first, and the board code is fixed at compile time. Only PCI Express is scanned.
- **User mode exists, but address spaces do not.** All tasks share the map of phase 2.

---

## On Other Machines

The phases are the same, the numbers are not. If you compare a crash log with one from another machine, start here:[^others]

| | X5000, 53.89 | Pegasos II, 54.30 | Sam460ex, 54.30 | Classic A4000, 53.70 |
|---|---|---|---|---|
| Kickstart code from | 0x01800000 | 0x01800000 | 0x01800000 | 0x08800000 |
| Constants and data from | 0x02000000 | 0x02000000 | 0x01F00000 | 0x09000000 |
| ExecBase | 0x022E7CB2 | 0x021D6702 | 0x0219DCE2 | 0x091D1F02 |
| Page memory | 0x10000000–0x6FFFFFFF | the same | the same | 0x20000000–0x3FFFFFFF |
| Executable memory | 0x70000000–0x7FFFFFFF | the same | the same | 0x10000000–0x1FFFFFFF |
| Kernel heap from | 0xE0000000 | 0xE0000000 | 0xF0000000 | 0xC0000000 |
| Exec stack | 64 KiB | 64 KiB | 64 KiB | 16 KiB |
| Word at address 4 when the kernel starts, before it builds ExecBase | 0x4E800020 | 0 | 0 | 0x080008A0 |
| Time base | 25 MHz | 33.3 MHz | 1150 MHz | measured at boot |

All four kernels print `No ExecBase found` and build ExecBase with 151 jump table entries. The flat page table of phase 3 belongs to the X5000; the others are in [MMU](../17_powerpc/mmu.md).

---

## What Is Not Known

- The first memory node is printed as `0x023A0000 - 0x0205FFFF`, with the end below the start. It appears in every boot, and the Pegasos II and Sam460ex kernels print a range of the same kind. Whether that is an error in the output or a coded meaning is not known.
- The first argument block (r3) and the constant 0x1111 (r4) are not read by `HAL_start`. The kernel uses the copy in `HAL_BootArea`; both are described in [The Loader Contract](loader_contract.md#loader-to-kernel).
- Which values of the Processor Version Register the kernel accepts.
- The blocks at 0x00BF0000, 0x00DA0000 and 0x00F80000 are marked as used after `StartExec`. They are the interceptors for CIA, custom chips and Kickstart ROM from [phase 5](#5-memory-systems); what their fault handler does with an access was not examined.

---

## References

- Boot log of the debug kernel 53.89 in the emulated X5000, `debuglevel=7`
- x5000-emu, `docs/os4-boot-chain.md` §6 (HAL_start, vectors, log)
- x5000-emu, `docs/os4-internals.md` §2 (page table format)
- [Debug Kernel, wiki.amigaos.net](https://wiki.amigaos.net/wiki/Debug_Kernel)
- SDK 54.25: `exec/memory.h` (attributes), `exec/exectags.h`, `exec.doc` (`GetCPUInfo`)

## See Also

- [Boot Overview](boot_overview.md)
- [Kicklayout and Loader](kicklayout_and_loader.md)
- [The Loader Contract](loader_contract.md): registers at `HAL_start`, `HAL_BootArea`, module table
- [Resident Modules](resident_modules.md)
- [The DOS Boot](dos_boot.md)
- [MMU](../17_powerpc/mmu.md): the two address spaces and the fixed entries
- [Interface Catalog](../15_references/interface_catalog.md)

[^cold]: Unless a note says otherwise, log lines, addresses and counts come from the debug kernel 53.89 on an emulated X5000 with 2 GiB of RAM. Statements about single instructions come from the disassembly in x5000-emu, `docs/os4-boot-chain.md` §6. The number of interrupt sources: feature register of the interrupt controller, P5020 manual, section 24.3.8, with the same value 195.
[^prefix]: Log of the debug kernel 53.89 on the emulated X5000, `debuglevel=7`: the first line of each name between the banner and `About to init RTF_COLDSTART resident modules`. The form of the lines of 54.57 from its log on the same emulated machine.
[^ident]: Log lines of the debug kernels 53.89, 54.30 and 54.57 on the emulated X5000; the two PVR values are those of two versions of the emulator's processor model (x5000-emu, `docs/os4-boot-chain.md` §6.8.1, `docs/x5000-machine.md` §5.1). Fields of the PVR and the SVR values of the P5020: P5020 manual, tables 7-1 and 7-2 with the text above the second; that manual shows both PVR values, 0x80240012 there and 0x80240020 in section 27.3.7. The value of the P5040 is not in it.
[^exists]: Each row is a statement of the numbered sections below; the phase is the one in which the log of the debug kernel 53.89 on the emulated X5000 first shows the thing.
[^mmuorder]: Order of the lines `[HAL_SetupMMU]`, `[InternalMapMemory]`, `Enabling MMU`, `Setting up L2 cache`, `Enabling caches`, `Flash invalidating L1 cache before enabling it` and `AbsExecBase points to` in the log of the debug kernel 53.89.
[^timebase]: P5020 manual, section 28.3.16. The time base of each core must also be enabled, which the firmware has to do (section 28.3.15).
[^tasks]: `Adding Task` lines of the same log, each assigned to the last `Initializing` line before it. The log names the task, not its creator, so "added while this resident was initializing" is what the arrows mean.
[^picture]: Emulated X5000 with 2 GiB, debug kernel 53.89.
[^stage1]: Ranges and values from the boot log; the meaning of the bits from `exec/memory.h`.
[^rights]: Tried from a program on 53.89: stores to 0x02000000, 0x02100000 and 0x0213FFFC succeeded, stores to 0x01800000 and 0x01C00000 were refused. In the page table of the running system, the page of ExecBase has the access bits 0x0F (read and write for supervisor and user), Kickstart code and constants have 0x03 (read only). The pages of the vectors keep 0x0F, but the second word of each entry has the invalid bit set (0x0000000F 0x00000001 for page 0).
[^others]: Logs of the debug kernels and the running systems, all emulated. In the emulated Pegasos II the loader stages were replaced by a substitute, so its Kickstart addresses may differ on a board.
[^options]: The names are strings in the kernel. The effects of all but `moremem` are described on the [Debug Kernel](https://wiki.amigaos.net/wiki/Debug_Kernel) page; `moremem`, the missing `baud` string and the code behind `munge` were read in kernel 53.89.
[^systems]: For 3.x: [reset](http://amigadev.elowar.com/read/ADCD_2.1/Hardware_Manual_guide/node0171.html), [memory map of the A3000](http://amigadev.elowar.com/read/ADCD_2.1/Hardware_Manual_guide/node00D4.html), [Autoconfig](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node0416.html), [memory allocation](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node0288.html), which names virtual memory as a possible future feature, and [*Rom Kernel Reference Manual: DOS*, Thomas Richter](https://ftp.fau.de/aminet/docs/misc/rkrm-dos.pdf), section 17.4. For Linux: [booting PowerPC with a device tree](https://docs.kernel.org/arch/powerpc/booting.html), [`CONFIG_RELOCATABLE`](https://github.com/torvalds/linux/blob/master/arch/powerpc/Kconfig), [`init/main.c`](https://github.com/torvalds/linux/blob/master/init/main.c) and [fork(2)](https://man7.org/linux/man-pages/man2/fork.2.html).
