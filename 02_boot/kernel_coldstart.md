[← Home](../README.md) · [Boot Sequence](README.md)

# Kernel Cold Start

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE on the AmigaOne X5000 (exec 53.89, debug kernel for the log lines)

## Overview

The log of the debug kernel contains the line `AbsExecBase points to 0x4E800020`. Every Amiga programmer knows that address 4 holds ExecBase, and this value is not an address. It is the opcode of the PowerPC instruction `blr`, left in RAM by whatever ran before. The kernel looks at it, decides `No ExecBase found`, and starts from nothing.

"From nothing" is literal. When the loader calls the kernel there is no memory allocator, no task, no interrupt handler, and the MMU still uses the entries that U-Boot wrote. The kernel must build a memory system before it can allocate anything, but the memory system needs memory for its own tables. It must start exec.library, but exec.library is itself a resident module that needs a running exec. This article shows how the kernel breaks these circles.

On 3.x this phase was short. Exec sized the RAM, put ExecBase and a memory list there, and was ready, since the 68000 had no MMU, no caches and one flat address space. On AmigaOS 4 the kernel has a virtual address space, a page table and several layers of allocators. Most of the code between the first instruction and multitasking builds them.

The result matters later. The address ranges chosen here are the ones in every pointer that you see in a debugger. The access rights set here decide which stray writes are caught.

All log lines come from the emulated X5000 with 2 GiB of RAM `[Live]`. Instruction-level facts come from the disassembly in x5000-emu `[RE]`.

## Phases

```mermaid
flowchart TD
    A["HAL_start: own stack,<br/>vector offsets, timers off"] --> B["ColdStart: banner, CPU type,<br/>memory map"]
    B --> C["MMU table, stage 1 mappings,<br/>caches on"]
    C --> D["ExecBase in the data area,<br/>free page pool"]
    D --> E["Virtual ranges, heaps,<br/>intercept areas"]
    E --> F["Scan for RomTags:<br/>87 found"]
    F --> G["SINGLETASK residents"]
    G -->|"exec.library, priority 105"| H["StartExec: interrupts, scheduler,<br/>watchdog, page allocator"]
    H --> I["exec.task added,<br/>multitasking on"]
    I --> J["COLDSTART residents<br/>run on exec.task"]
```

### 1. HAL_start

The loader calls `HAL_start` with interrupts disabled. The first instructions `[RE]`:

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

The listing is shortened and shows the stock kernel after relocation. The debug kernel has its data 0x20000 higher.

The kernel leaves this code with `rfi`, a return from an interrupt that never happened. That instruction loads the program counter and the machine state register (MSR) in one step. Afterward floating point and machine check exceptions are on, external interrupts are off.

The stack is not allocated. It is the first 64 KiB of the kernel's own data section, because no allocator exists. This stack stays in use: the log later names it `Exec stack: 0x02140000 - 0x02150010`, and the task `exec.task` inherits it `[Live]`.

### 2. Memory Map

The board support code is compiled into the kernel. The device tree is not used to find devices, so the X5000 kernel starts on no other board. Its first result is a map of the **effective** (virtual) address space `[Live]`:

| Range | Name in the log | Content |
|---|---|---|
| 0x80000000 to 0xFFFFFFFF | IO area | registers, PCI Express windows, kernel heap from 0xE0000000 |
| 0x70000000 to 0x7FFFFFFF | executable memory, 256 MiB | code loaded from disk |
| 0x10000000 to 0x6FFFFFFF | page memory, 1.5 GiB | heaps, stacks, library bases, everything allocated at run time |
| below 0x10000000 | | low memory, mapped one to one: vectors, page table, Kickstart |

<img src="assets/effective_address_space.svg" width="980" alt="The 4 GiB address space to scale with the places of main(), an allocation and the stack, next to a zoom of the Kickstart region with SysBase, IExec and Forbid(); user mode can write to Kickstart data and constants, not to code, page table and vectors">

*Emulated X5000 with 2 GiB, debug kernel 53.89. The six addresses are the output of the [example](#example-check-the-results-of-the-cold-start), the write rights are explained in [phase 3](#3-mmu) `[Live]`.*

These are address ranges, not RAM. The machine has 2 GiB of RAM, and the two ranges for programs cover 1.75 GiB. Where a page of RAM appears in them is decided when it is mapped.

Keep the picture in mind for debugging; more ranges are in the [Address Map](../01_hardware/address_map.md#reading-a-pointer). A pointer 0x6FFAxxxx is allocated memory, 0x7Fxxxxxx is code of a program or a disk-based library, 0x01xxxxxx is Kickstart code. A pointer below 0x10000000 that is not in the Kickstart is suspicious, unless it points into a [window of an extended memory object](../03_exec/virtual_memory_pager.md#rules-for-windows).

### 3. MMU

The kernel places its page table at 0x01000000, exactly over the loader, which is dead by now. The table is 8 MiB. That size is no accident: 2^20 pages of 4 KiB in a 32-bit address space, 8 bytes each. It is **one flat array, indexed by the page number**, and the miss handler can load any entry with one access `[RE]`.

The log calls it a hash table (`g_htaborg`, `SR[0]` to `SR[15]`). Those names come from older PowerPC processors, whose MMU walked a hashed table and had 16 segment registers. The e5500 has neither. The software view was kept, the hardware layer below was replaced `[Inferred]`, a conclusion from the names and the observed table contents.

Five mappings make stage 1 `[Live]`. The attribute values are those of `exec/memory.h` `[SDK]`:

| Range | Attributes | Decoded |
|---|---|---|
| 0x01000000, 8 MiB: page table | 0x44 | supervisor writes, user reads; coherent. In practice a program cannot read it with 53.89 and 54.30: a TLB1 entry for the supervisor only covers the range. 54.57 allows reading `[RE]`, see [MMU](../17_powerpc/mmu.md#tlb1-what-is-mapped-for-good) |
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

Read the rows for code and data together. Kickstart **code is write-protected**, so a stray write there causes an exception. Kickstart **data, including ExecBase, is writable by every program**. AmigaOS 4 is not a protected operating system; it is a system with some protected areas. This is not only a property of stage 1. In the page table of the running system the page of ExecBase still has the access bits 0x0F (read and write for supervisor and user), while Kickstart code and constants have 0x03 (read only) `[Live]`.

For the **constants** the attribute has no effect in the running system. Fixed TLB1 entries cover the Kickstart, and those from 0x02000000 on, for constants and data alike, allow writing in user mode. A program stored a word at 0x02000000, 0x02100000 and 0x0213FFFC without an exception; stores to 0x01800000 and 0x01C00000 were refused `[Live]`.

The vectors are different. Their pages, 0x0000 to 0x2FFF, keep the access bits 0x0F, but the running system has the invalid bit set in the second word of each entry (0x0000000F 0x00000001 for page 0) `[Live]`. An access by a program ends in a data storage exception, which is how a NULL pointer is caught. The table above shows only the state during stage 1.

After the mappings, the kernel switches address space, so that its own translations replace those of U-Boot, and enables the L1 and L2 caches.

### 4. ExecBase and Physical Pages

ExecBase is built inside the kernel's data area, at 0x022E7CB2 in the observed boot. The address is only 2-byte aligned, as the structures have 68k packing. It has 151 jump table entries for 68k programs, and next to it lies the main interface `IExec` at 0x021828D4 `[Live]`.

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

- **Struct allocators** hand out kernel objects of one size: page descriptors, boundary tags, memory areas. They need nothing but whole pages, which breaks the circle "allocator needs memory".
- **Resource maps** manage ranges of addresses: 0x70000000 to 0x7FFFFFFF for code, 0x10000000 to 0x6FFFFFFF for data, 0xE0000000 upward for the kernel heap.
- **Heaps** serve allocations. The primary heap has 31 size classes from 16 to 8192 bytes; larger requests get whole pages `[Live]`.

The kernel also registers areas that exist to be hit: interceptors for the **custom chip registers, the CIAs and the ROM space** of a classic Amiga. An old program that pokes 0xDFF000 meets no hardware, and the interceptor can handle the exception `[Inferred]`, from the names in the log.

### 6. Residents

The kernel scans 0x02000000 to 0x0239FFFF, the areas for constants and data, for RomTags and finds 87. The range ends where the stage 1 mapping of the Kickstart data ends. The kernel does not scan the code area: the tags lie among the constants and only point into the code.

Then it initializes the residents with the flag `RTF_SINGLETASK`. There are five. The fourth in order is exec.library itself, and its init function is `StartExec`.

### 7. StartExec

`StartExec` does what needs a complete memory system `[Live]`:

1. Initialize the interrupt controller (MPIC): 248 sources in the software, 195 reported by the chip.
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

One consequence is visible in the list of residents. `StartExec` does not return to the loop that initializes the SINGLETASK residents. The fifth of them, `uhci_early_stop` with priority 102, comes after exec.library (105) in the list, and the log shows it starting in the COLDSTART pass. It carries both flags `[Live]`. A resident with `RTF_SINGLETASK` alone and a priority below 105 would never start `[Inferred]`.

## The First Tasks

| Order | Task | Added by | Purpose |
|---|---|---|---|
| 1 | `exec.task` | `StartExec` | runs the rest of the boot |
| 2 | `idle.task` | resident `idle.task`, priority 90 | runs when nothing else is ready |
| 3 | `bootimage` | graphics start | draws the boot picture |
| 4 | `input.device` | input.device | input events |
| 5 | `Mounter Task` | mounter.library | looks at announced disks |
| 6 onward | SATA ports, USB stack, USB controllers | drivers | device I/O |

`exec.task` initializes one resident after the other, up to `strap` and dos.library. Its last action is to remove itself: `initial doslib create task now ending` `[Live]`. In a running system you will not find it. See [Resident Modules](resident_modules.md) and [The DOS Boot](dos_boot.md).

## Time

The time base of the CPU runs at the platform clock divided by 32: 800 MHz / 32 = 25 MHz. The kernel does not measure this. It believes the bus frequency that came from U-Boot through the loader `[Live]`.

The default quantum, the time slice of a task, is 0x1312D0 ticks. That is 1,250,000 / 25 MHz = 50 ms. A CPU-bound task at the same priority can delay yours by that much.

Neither value is common to all machines. The kernel for the Sam460ex uses a constant of 33,333,333 ticks, which is 29 ms at the 1150 MHz of the emulated board; see [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md#the-quantum-is-50-ms).

## On Other Machines

The phases are the same, the numbers are not. From the logs of the debug kernels and the running systems, all emulated `[Live]`:

| | X5000, 53.89 | Pegasos II, 54.30 | Sam460ex, 54.30 | Classic A4000, 53.70 |
|---|---|---|---|---|
| Kickstart code from | 0x01800000 | 0x01800000 | 0x01800000 | 0x08800000 |
| Constants and data from | 0x02000000 | 0x02000000 | 0x01F00000 | 0x09000000 |
| ExecBase | 0x022E7CB2 | 0x021D6702 | 0x0219DCE2 | 0x091D1F02 |
| Page memory | 0x10000000–0x6FFFFFFF | the same | the same | 0x20000000–0x3FFFFFFF |
| Executable memory | 0x70000000–0x7FFFFFFF | the same | the same | 0x10000000–0x1FFFFFFF |
| Kernel heap from | 0xE0000000 | 0xE0000000 | 0xF0000000 | 0xC0000000 |
| Exec stack | 64 KiB | 64 KiB | 64 KiB | 16 KiB |
| Word at address 4 | 0x4E800020 | 0 | 0 | 0x080008A0 |
| Time base | 25 MHz | 33.3 MHz | 1150 MHz | measured at boot |

All four logs say `No ExecBase found`, and all four kernels build ExecBase with 151 jump table entries. In the emulated Pegasos II, the loader stages were replaced by a substitute, so its Kickstart addresses may differ on a board. The flat page table of phase 3 belongs to the X5000; the others are in [MMU](../17_powerpc/mmu.md).

## Kernel Options

The options come from the firmware variable `os4_commandline`, see [Firmware and amigaboot](firmware_and_amigaboot.md).

The names are strings in the kernel `[RE]`. The effects of all but `moremem` are described in the AmigaOS wiki `[Web]`:

| Option | Effect | When to use | When not |
|---|---|---|---|
| `serial` | debug output on the first serial port. The wiki says "instead of" the memory buffer; kernel 53.89 fills both, see [Kernel Debug Output](../13_diagnostics/kernel_debug_output.md) `[Live]` | always during development | the port is needed by a program |
| `debuglevel=N` | amount of output of the debug kernel, 0 to 20; 7 already names every task and resident | boot problems | normal work: it slows the system down |
| `munge` | memory munging: marks freed memory (0xDEADBEEF, 0xFEFEBEEF) and uninitialized memory (0xABADCAFE); the values show up as fault addresses in crash logs | search for use after free | performance tests |
| `nofpuemu` | `AttnFlags` in ExecBase describe a 68020 without FPU | testing how 68k programs behave without an FPU | normal use |
| `moremem` | memory size from the device tree | more than 2 GiB of RAM `[RE]` | direct boot in the emulator: no tree |

The wiki also lists `baudrate` for the speed of the serial port `[Web]`. Neither kernel 53.89, release or debug, contains a string with `baud` `[RE]`, so the option probably has no effect there `[Inferred]`; not tested here.

The wiki contradicts itself about `munge` on the release kernel: it says that the option works with both kernels and that it does nothing on a release kernel. The code of the release kernel 53.89 supports the first statement: it reads the option and then fills memory with 0xABADCAFE and 0xDEADBEEF, only without a message `[RE]`. It was tested with the debug kernel only `[Live]`.

## Example: Check the Results of the Cold Start

The program reads back what this article describes: clocks, page size, and the place of ExecBase and `IExec`. `GetCPUInfoTags()` stores the speeds as 64-bit values. If you pass the address of a 32-bit variable, the function also overwrites the four bytes after the variable.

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

Output in the emulated X5000 `[Live]`:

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

## Pitfalls

### 1. Using address 4 to detect a running system

**Wrong**: "Address 4 is not zero, so exec runs", in code that starts before exec.

**Why**: RAM keeps old contents. The observed value was the opcode of an instruction.

**Right**: do not check at all, or verify the structure behind the pointer (`ChkBase` holds the complement of the address) after a range check. Which tests the kernel itself makes was not examined. Do not require 4-byte alignment: the ExecBase of the observed system is at 0x022E7CB2.

### 2. Waiting in a SINGLETASK resident

**Wrong**: wait for a signal or open a device in a resident with `RTF_SINGLETASK`.

**Why**: there is no task yet. `Wait()` has nothing to switch to, and only a few residents have run.

**Right**: use `RTF_COLDSTART` unless the code must run before interrupts are enabled, such as stopping a DMA engine that the firmware left active.

### 3. Assuming that Kickstart memory is protected

**Wrong**: "The kernel is write-protected, so a stray pointer cannot damage the system."

**Why**: only the code is read-only in practice. The data area and, through the TLB1 entries, the constants can be written from user mode.

**Right**: treat every write through a bad pointer as able to destroy ExecBase, and look for the pointer's origin with `munge`, which exposes freed and uninitialized values.

## What 3.x and Linux Programmers Get Wrong

- **`MEMF_CHIP` and the memory list**: on 3.x the boot code adds chip and fast RAM to a list, and allocations walk it. Here the list is a facade. Allocations come from the heaps above.
- **There is no `init` process.** The task that initializes the system is `exec.task`, and it ends. No task is the parent of all others.
- **The kernel does not relocate itself, and it does not learn its devices from a device tree.** The loader did the first, and the board code is fixed at compile time. Only PCI Express is scanned.
- **User mode exists, but address spaces do not.** All tasks share the map of phase 2.

## What Is Not Known

- The first memory node is printed as `0x023A0000 - 0x0205FFFF`, with the end below the start. It appears in every boot, and the Pegasos II and Sam460ex kernels print a range of the same kind `[Live]`. Whether that is an error in the output or a coded meaning is not known.
- The first argument block (r3) and the constant 0x1111 (r4) are not read by `HAL_start`. The kernel uses the copy in `HAL_BootArea` `[RE]`.
- The blocks at 0x00BF0000, 0x00DA0000 and 0x00F80000 are marked as used after `StartExec` `[Live]`. They are the interceptors for CIA, custom chips and Kickstart ROM from [phase 5](#5-memory-systems); what their fault handler does with an access was not examined.

## References

- Boot log of the debug kernel 53.89 in the emulated X5000, `debuglevel=7`
- x5000-emu, `docs/os4-boot-chain.md` §6 (HAL_start, vectors, log)
- x5000-emu, `docs/os4-internals.md` §2 (page table format)
- [Debug Kernel, wiki.amigaos.net](https://wiki.amigaos.net/wiki/Debug_Kernel) `[Web]`
- SDK 54.25: `exec/memory.h` (attributes), `exec/exectags.h`, `exec.doc` (`GetCPUInfo`)

## See Also

- [Boot Overview](boot_overview.md)
- [Kicklayout and Loader](kicklayout_and_loader.md)
- [Resident Modules](resident_modules.md)
- [The DOS Boot](dos_boot.md)
- [Interface Catalog](../15_references/interface_catalog.md)
