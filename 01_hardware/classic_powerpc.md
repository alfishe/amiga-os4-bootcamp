[← Home](../README.md) · [Hardware](README.md)

# AmigaOS 4 on Classic PowerPC Cards — Start From the 68k, Memory, Registers

<!-- type: concept -->

> **Applies to**: AmigaOS 4.0 for Classic (kernel 52.15) to 4.1 FE Update 3 (kernel 54.57) on BlizzardPPC and CyberStormPPC

## Overview

In the late 1990s an Amiga could be extended with an accelerator card that carried two processors: a Motorola 68040 or 68060, compatible with the original Amiga, and a much faster PowerPC. The cards are called **BlizzardPPC**, for the Amiga 1200, and **CyberStormPPC**, for the Amiga 3000 and 4000. AmigaOS 4 has a version for these machines. This article explains how it starts there, how the PowerPC takes control from the 68k, and how the system uses the different kinds of memory in such a computer.

It helps to know what the [stages of the boot](../02_boot/boot_overview.md) are on a machine built for AmigaOS 4. How programs and drivers reach the custom chips, the Zorro boards and the PCI cards is told in [Hardware Access on a Classic Amiga](classic_hardware_access.md).

The cards were made for another arrangement. Under AmigaOS 3.x the 68k stays in charge, and the PowerPC is a second processor for selected tasks. AmigaOS 4 is a PowerPC system and has no use for a second instruction set on the same bus. So its kernel holds the 68k in **reset** from its first instructions on. Start a 68k program under AmigaOS 4, and it is not the 68060 that runs it. The PowerPC does, in emulation.

But the machine cannot start without the 68k: it wakes up first, runs the Kickstart ROM, and is the only one that can load the new system. Every cold start of AmigaOS 4 therefore begins with a complete start of AmigaOS 3.x. The first half of this page follows that start until the PowerPC is alone. The second half is about memory, because a large Zorro memory board does not do what its owner expects.

All observations come from an **emulated** Amiga 4000 with CyberStormPPC and from the code of the kernels. No real board was measured, and the BlizzardPPC is known from code only.[^emu]

---

## What Is in the Machine

```mermaid
flowchart LR
    PPC["PowerPC 603e or 604e<br/>runs AmigaOS 4"] --- CB["Bus of the<br/>accelerator board"]
    K["68040 or 68060<br/>held in reset"] -.- CB
    CB --- FR["Accelerator RAM<br/>kernel, programs"]
    CB --- SC["SCSI of the CyberStorm"]
    CB --- PG["CyberVision PPC,<br/>BlizzardVision PPC<br/>or G-REX bus"]
    CB --- MB["Mainboard bus"]
    MB --- CC["Custom chips, CIAs<br/>chip RAM"]
    MB --- IDE["On-board IDE"]
    MB --- Z["Zorro slots"]
    Z --- P["PCI bus board:<br/>Mediator, Prometheus"]
```

*Blocks as the kernels and drivers treat them. On an Amiga 1200, a Mediator is attached without Zorro slots; the kernel has a separate driver for it.*

The PowerPC and its fast memory sit together on the accelerator board, and AmigaOS 4 lives there. Everything that makes the computer an Amiga is on the other side of the mainboard bus: the custom chips with their own memory, the CIAs (Complex Interface Adapters, chips for timers and ports), the IDE port, the Zorro slots. The kernel for this platform is mostly the same as the one for the AmigaOne machines, with another hardware layer below.

There are two boards. The BlizzardPPC with a 603e fits the Amiga 1200, and the CyberStormPPC with a 604e fits the Amiga 3000, 4000 and 4000T. [The Two Boards Compared](#the-two-boards-compared) has the details that matter to a kernel; dates and models are in [Hardware Platforms](../00_overview/hardware_platforms.md#classic-amigas-with-powerpc-cards).

---

## From the 68k to the PowerPC

### The Startup-Sequence Runs Twice

`S:Startup-Sequence` of an installed system begins like this (version 53.11; the version 53.12 of FE Update 2 has only the second and third command):

```sh
C:ATA3.driver QUIET
C:BootLoader
SetPatch QUIET WAITFORVALIDATE ADDCHIPRAM=2
```

At power-on the Kickstart 3.x in ROM starts, mounts the AmigaOS 4 partition, and executes this script on the 68k. `BootLoader` is a 68k program. It loads the Kickstart modules of AmigaOS 4, prepares the memory, and resets the computer. The PowerPC kernel starts, mounts the same partition, and executes the same script again. This time `BootLoader` finds a running AmigaOS 4 and does nothing, and `SetPatch` starts the rest of the system.[^twice]

```mermaid
flowchart LR
    subgraph C68["68k"]
        A(["Power on"]) --> B["Kickstart 3.x ROM<br/>mounts partition"]
        B --> D["Script:<br/>ATA3.driver"]
        D --> E["BootLoader loads<br/>modules, resets"]
    end
    subgraph DM["Disk and memory"]
        S[("Partition with<br/>Startup-Sequence")]
        I[("Kickstart image<br/>in memory")]
    end
    subgraph PPC["PowerPC"]
        W(["Warm reset"]) --> K["Kernel starts,<br/>mounts partition"]
        K --> N["Same script:<br/>BootLoader<br/>does nothing"]
        N --> P["SetPatch,<br/>rest of the system"]
    end
    S -.->|"first run"| D
    E --> I
    I -->|"hand-over"| K
    S -.->|"second run"| N
```

*Dotted: the script is read from the partition, once by each processor. Its first command, `ATA3.driver`, is left out in the second run. The steps between the reset by `BootLoader` and the start of the kernel follow in the next section.*

Because both systems read the boot partition, both must be able to. The FE installation notes want it within the first 4 GiB of the disk, and a file system that comes from the partition table must have a version that the 68k can run. A disk on a PCI controller cannot start the machine at all: its driver is PowerPC code, and at that time only the 68k runs.

A warm reset does not repeat all this. The Kickstart image stays in memory, and the machine returns to AmigaOS 4 directly.

### The Hand-Over in Phases

The difficult moment is the change of processors. The 68k prepares everything the PowerPC needs, but the computer has to be reset before the PowerPC can start, and the 68k must still be in control after that reset. This is how BootLoader 53.2 and kernel 53.16 do it; the kernels from 52.15 to 54.57 access the same registers.[^phases]

```mermaid
sequenceDiagram
    participant M as 68k
    participant R as Memory
    participant B as Board registers
    participant P as PowerPC
    Note over P: held in reset
    activate M
    M->>R: BootLoader loads kernel and modules
    M->>R: copy the ROM, patch its reset code
    M->>R: write the reset vector at 0xFFF00100
    M->>R: move the kernel to its final address
    M->>B: reset the Amiga
    B->>M: start again, in the patched ROM
    M->>B: release the PowerPC
    B->>P: leave reset
    activate P
    M->>M: endless STOP loop
    P->>R: reset vector: check the kernel, jump to it
    P->>B: put the 68k into reset
    B->>M: reset
    deactivate M
    Note over M: held in reset
    P->>P: silence custom chips, set up the MMU
    deactivate P
```

1. **Load.** BootLoader chooses a Kicklayout by model, for example `KickLayout-A1200`, and reads the modules. It arranges them from the start of the accelerator memory: 8 MB for the hash table of the memory management unit (MMU), then kernel code, constants, data. The top 512 KB are reserved for a copy of the ROM.
2. **Patch the ROM.** With interrupts masked and the MMU of the 68k off, BootLoader unlocks the shadow memory of the board, copies the ROM there, and replaces the code at the reset entry with 124 bytes of its own. From here on there is no way back. The "MapROM" option of the board must be off because it uses the same shadow memory.
3. **Place the kernel and reset.** BootLoader copies a short PowerPC program, the function `reset_vector` of the kernel file, to 0xFFF00100, where a PowerPC begins after a reset. It moves the kernel to its final address and resets the computer.
4. **Release the PowerPC.** The 68k starts again, now from the patched ROM. It sets the interrupt registers of the board, releases the PowerPC from reset, and executes `stop #0x271F` in an endless loop.
5. **Check the kernel.** The reset vector tests whether the first word of the kernel is 0x60000000, a `nop`. If it is not, it changes the screen color and resets the machine.
6. **Take over.** The kernel puts the 68k into reset, turns off all DMA and interrupts of the custom chips, and sets up address translation. It continues with the cold start that all platforms share, see [Kernel Cold Start](../02_boot/kernel_coldstart.md).

### What the Kernel Finds at Its Entry

On a machine with firmware a loader links the modules and leaves the kernel a module table and a block of values ([Kicklayout and Loader](../02_boot/kicklayout_and_loader.md#the-hand-over-to-the-kernel)). Here BootLoader has to do both. What it leaves was seen from the kernel's side only, in the log of the emulated Amiga 4000; **the structures that carry it were not read out of BootLoader or the kernel**:[^entry]

| What the kernel needs | What is known | Not examined |
|---|---|---|
| Its options | they arrive: the log has `Kernel commandline: serial debuglevel=1`, the arguments of `BootLoader` in the Startup-Sequence | where the string lies in memory |
| The linked modules | they lie where step 1 says. The kernel's first mappings are the hash table at 0x08000000 (8 MiB), code at 0x08800000 (8 MiB), constants at 0x09000000 (512 KiB) and data at 0x09080000 | whether a module table like the one at 0x3200 of the X5000 exists, and its format |
| Size of the accelerator memory | the page allocator gets 0x092B0000 to 0x0FEFFFFF, which is the 128 MiB board less the Kickstart below and the reserved megabyte above | whether BootLoader passes the size or the kernel finds it |
| Chip memory and mainboard memory | used as described under [Memory After the Start](#memory-after-the-start) | how the kernel learns their sizes |
| Zorro boards | expansion.library builds the list itself, after the reset: its start prints `Setting up Expansion Devices` and `CyberStorm PPC detected, Z2 & Z3` and allocates one `ConfigDev` per board | whether it runs the AutoConfig protocol again or reads addresses that the 68k assigned |
| Registers at the jump to the kernel | | not examined |

By the order of the log, this is the list that the Zorro memory pager of the [section below](#slow-memory-as-swap-space) walks later: the pager starts after expansion.library has entered the boards.

If the machine stops on the way, the background color of the screen tells where. BootLoader writes another color to 0xDFF180 before each step, because a serial console does not exist at this point. The registers of the board are listed in [Registers of the Accelerator Boards](#registers-of-the-accelerator-boards).

### How the Kernel Finds Out Where It Runs

There is no firmware for the PowerPC here that the kernel could ask about the hardware, so it looks for clues. The board follows from the address at which the kernel was loaded: above 0x10000000 means Blizzard. For the computer model, the kernel searches the old Kickstart ROM for strings such as "A3000 bonus" and "NCR scsi.device".[^boards]

The clock rate has to be measured. The kernel lets timer A of the CIA-A run for one twentieth of a second and counts the ticks of the PowerPC time base in this interval. The clock of the CPU follows from tables with the multipliers of the 603 and the 604.[^timebase]

A program sees none of this if it uses the frequency that `ReadEClock()` returns. Do not expect the 709,379 Hz of a PAL Amiga because the machine is one, nor the 25 MHz of the X5000.

---

## Memory After the Start

On the X5000 all memory is equal. A Classic Amiga has four kinds, which differ in speed and in who can reach them:

| Memory | Who can reach it | What AmigaOS 4 does with it |
|---|---|---|
| **Accelerator RAM** | PowerPC | system memory: kernel, page table, all ordinary allocations |
| **Mainboard fast RAM** | PowerPC over the mainboard bus | with the option `NORAMPAGER`: system memory. Without it: [nothing](#mainboard-memory-is-idle-by-default) |
| **Zorro III RAM** | PowerPC over Zorro | store of the RAM pager; with `NORAMPAGER`: system memory |
| **Chip RAM**, up to 2 MB | custom chips and PowerPC | real `MEMF_CHIP`, separate from everything else |

The default favors the memory next to the processor. AmigaOS 4 runs in the accelerator memory alone, uses Zorro III memory only as a place to swap to, and ignores fast memory on the mainboard. The kernel option `NORAMPAGER` turns both into system memory; this works since FE Update 1 (kernel 53.89).[^classes]

In the running system, real memory, virtual ranges and registers lie mixed in one address space. The virtual ranges have no memory of their own, and the Zorro board appears twice:

<img src="assets/classic_address_map.svg" width="960" alt="Vertical address map from 0x00000000 to 0xC0000000: chip RAM, registers, mainboard and accelerator RAM, two virtual ranges backed by accelerator RAM, the Zorro III board at 0x40000000 and again at 0x80000000, kernel heap">

*The space from chip RAM at the bottom to the kernel heap at the top, on the emulated Amiga 4000 with exec 53.70. The exact ranges and their attributes are in [Address Map of the Running System](#address-map-of-the-running-system).*

### Slow Memory as Swap Space

You add a Zorro memory board, and `AvailMem()` does not grow. The kernel walks the list of configured boards, takes those marked as memory, and gives them to the RAM pager. When the fast memory is exhausted, pages move to the board and come back on a page fault. This happens before anything is written to a swap partition, and the command `memstat` lists the paging devices. Here is its output while a program uses 200 MB:[^pager]

```text
Zorro RAM pager @0x40000000     Pages:    65536  Free:    30894
Pager on device cybppc.device/0  Pages:   170928  Free:   170928
```

The Zorro pager is half full and the disk pager untouched. Without the Zorro pager, 34,385 pages went to the swap partition instead.

The detour through the pager pays off because the Zorro bus is slow. A program with data in Zorro memory waits for the bus on every access that misses the cache. A paged system transfers 4 KB once and then works at full speed. The cost appears when more memory is in active use than the accelerator holds: then pages move all the time.

The swapped pages are not protected. The pager uses a second mapping of the board at 0x80000000 with a write-through cache. Its attributes, 0x81, allow programs to read and write, and the first mapping at 0x40000000 is open as well. So the swapped pages of other programs are as exposed as the heap. The mechanism on the side of the kernel is in [Virtual Memory and Pager](../03_exec/virtual_memory_pager.md#paging).

### Mainboard Memory Is Idle by Default

Our emulated machine had 64 MB on the mainboard, and they did nothing. `AvailMem()` counted 135,249,888 bytes, which is the accelerator and the chip RAM. Even a program that filled 200 MB, more than the accelerator holds, left the mainboard memory unchanged.[^idle]

`NORAMPAGER` adds this memory and the Zorro memory to the system, as AmigaOS 3.x did. The documentation calls the result noticeably slower as soon as the memory is used, and names one reason to do it: old software that does not get along with the pager. The option also needs a kernel that knows how:[^norampager]

| Kernel | Without the option | With `NORAMPAGER` |
|---|---|---|
| 53.70 | mainboard idle, Zorro is swap | probably both idle, see below |
| 53.89 | mainboard idle, Zorro is swap | both are system memory: 470,794,208 bytes installed |
| 54.57 | mainboard idle, Zorro is swap | not tested |

With the debug kernel 53.89 for Classic, the log confirms the option:

```text
Adding mainboard RAM from 0x04000000 to 0x07FFFFFF to systemmemory!
Adding Zorro RAM to SYSTEM memory!
```

The release kernel does not contain these messages, so their absence there means nothing; look at the amount of installed memory instead. The kernel 53.70 knows the word `NORAMPAGER`, but even its debug version lacks the messages. On the Final Edition disc without FE Update 1 the option therefore seems only to take the fast swap space away. That is our conclusion and was not tried.

### Page Zero

The first three pages stay unmapped. A program that reads through a NULL pointer crashes, as on all AmigaOS 4 machines; a read of the longword at address 4 is emulated and gives the pointer to ExecBase. The kernel option `AllowBasePageAccess` gives access to these pages. It exists because the ROM code of one expansion board, the Elbox FastATA 4000, needs it.[^zero]

### Limits of the Address Space

The 32-bit address space has to hold the accelerator memory, Zorro III space from 0x40000000 to 0x7FFFFFFF, the PCI window of a bus board, and all virtual areas of the system. The publisher's FAQ warns that a graphics card with 256 MB behind a Mediator together with large Zorro memory boards can exhaust the space, and advises smaller windows. The X5000 solves the same problem in another way: devices are at physical addresses above 4 GiB and only windows are visible, see [Address Map](address_map.md).[^space]

---

## Which Memory Option to Use

| Situation | Setting | Reason |
|---|---|---|
| Normal use | default, without `NORAMPAGER` | the system stays in the fast accelerator memory; Zorro memory is fast swap space |
| Software that does not get along with the pager | `NORAMPAGER`, kernel 53.89 or later | mainboard and Zorro memory become system memory, but slower |
| Final Edition without FE Update 1 (kernel 53.70) | default | the option probably only takes the swap space away |
| More active memory than the accelerator holds | more memory on the accelerator, if the card takes it | otherwise pages move all the time |
| Large graphics card behind a bus board | a smaller PCI window, or less Zorro memory | the 32-bit address space is shared |

---

## Best Practices

1. Keep the boot partition within the first 4 GiB of the disk, with a file system that the 68k can run.
2. Boot from a disk that the 68k can reach, not from one at a PCI controller.
3. Switch off the "MapROM" option of the board.
4. Judge free memory with `memstat` as well as with `AvailMem()`.
5. Note the background color if the start stops; it names the step.
6. Take the clock from `ReadEClock()`, never from a constant.

---

## Pitfalls

### 1. Assuming a 68k Processor Is There

A program for the PowerUP or WarpOS kernels of the 3.x time expects two processors that divide the work. Under AmigaOS 4 the 68k code of such a program runs in emulation on the PowerPC, one after the other with everything else. Whether the libraries of these kernels exist for AmigaOS 4 in some form is outside this article.

### 2. Expectations From AmigaOS 3.x

- **"More Zorro memory, more free memory."** Without `NORAMPAGER` it is swap space and does not appear in the free memory. Mainboard memory is not used at all.
- **"The accelerator menu has settings for the 68060, so they matter."** They matter until `BootLoader` runs.

Mistakes with chip memory and hardware registers are in [the companion article](classic_hardware_access.md#pitfalls).

### 3. Expectations From Linux

- **There is no device tree and no firmware call.** The kernel recognizes the board by addresses and by strings in the ROM.
- **A port to a second machine is not a second kernel configuration.** Each machine has its own kernel file; programs and libraries are common.

---

## Compared with Other Systems

| | AmigaOS 4 on a PowerPC card | AmigaOS 3.x with PowerUP or WarpOS | AmigaOS 4 on the X5000[^comppup] |
|---|---|---|---|
| Processor in charge | PowerPC | 68k | PowerPC |
| Second processor | held in reset | PowerPC, for selected tasks | second core, not used |
| 68k programs | emulated on the PowerPC | run on the 68k | emulated |
| Loads the kernel | `BootLoader`, a 68k program | the Kickstart ROM | U-Boot, amigaboot, loader |
| Kinds of memory | four, with different speed | four, with different speed | one |
| Zorro memory | swap space by default | system memory | none |

A Linux user can compare `BootLoader` with `loadlin` or `kexec`: a running system loads another kernel and gives the machine away. The difference is the processor, which changes too. The RAM pager resembles a swap file in a RAM disk on slow memory.

---

## Reference Tables

### The Two Boards Compared

The names in the last two rows are what a program gets from `GetMachineInfoTags()`.[^boards]

| | BlizzardPPC | CyberStormPPC |
|---|---|---|
| Computer | Amiga 1200 | Amiga 3000, 4000, 4000T |
| PowerPC | 603e, 16 KB + 16 KB level 1 cache | 604e, 32 KB + 32 KB level 1 cache |
| Memory on the board, width | 32 bits | 64 bits |
| Start address of this memory | 0x10000000 or higher | 0x08000000 |
| Kernel says | `BlizzardPPC/A1200` | `CyberStormPPC/A3000`, `/A4000`, `/A4000T` |
| Machine type | 1 | 2 |

### Registers of the Accelerator Boards

The boards have byte registers at 0xF60000. Neither the SDK nor the OS documentation describes them; the names below are those of the NetBSD port for these boards. The highest bit of the written byte says whether the other bits are set or cleared.[^registers]

| Address | Name | Use by AmigaOS 4 |
|---|---|---|
| 0xF60000 | RESET | the kernel writes 0x08: 68k into reset. BootLoader writes 0x04: Amiga reset |
| 0xF60012, 0xF60013 | – (0x13 is `BPPC_MAGIC`) | BlizzardPPC only: BootLoader writes 0 to 0xF60013 before it copies the ROM and 0 to 0xF60012 afterwards |
| 0xF60018, 0xF60020 | SHADOW, LOCK | shadow ROM, protected by a sequence of writes; for the copy itself on the CyberStormPPC |
| 0xF60028 | INT | interrupt enable of the board |
| 0xF60030 | IPL_EMU | current interrupt level |
| 0xF60038 | INT_LVL | which levels reach the PowerPC |

The bits of the three interrupt registers are defined in the NetBSD header [p5reg.h](https://github.com/NetBSD/src/blob/trunk/sys/arch/amigappc/amigappc/p5reg.h) (`P5_INT_*`, `P5_IPL_EMU_*`, `P5_INT_LVL_*`), the only public description. The values that BootLoader and the kernel write there were not noted down for this article; that the kernel reads the level from 0xF60030 at every interrupt is shown in [Hardware Access on a Classic Amiga](classic_hardware_access.md).

### Address Map of the Running System

The machine had 128 MB on the accelerator, 64 MB on the mainboard, 256 MB on a Zorro III board and 2 MB of chip RAM.[^map]

| Range | Content | Attributes, access by a program |
|---|---|---|
| 0x00000000–0x00002FFF | the first three pages | not mapped |
| 0x00003000–0x001FFFFF | chip RAM | 0x8A: read and write, not cached, guarded |
| 0x00BFE000, 0x00DFF000 and others | CIAs, custom chips, board registers | 0x8A: read and write, **also for programs** |
| 0x04000000–0x07FFFFFF | mainboard RAM | mapped up to 0x06FFFFFF only |
| 0x08000000–0x087FFFFF | page table, 8 MiB | 0x44: read only |
| 0x08800000–0x092AFFFF | kernel code, constants, data | readable |
| 0x092B0000–0x0FEFFFFF | pages for all allocations | through virtual addresses |
| 0x10000000–0x1FFFFFFF | virtual: `MEMF_EXECUTABLE` | execute allowed |
| 0x20000000–0x3FFFFFFF | virtual: everything else | 0x80: read and write |
| 0x40000000–0x4FFFFFFF | the Zorro III board | 0x8A: read and write, **also for programs** |
| 0x80000000–0x8FFFFFFF | the Zorro III board again, for the [RAM pager](#slow-memory-as-swap-space) | 0x81: read and write, write-through cache |
| 0xC0000000–0xC7FFFFFF | kernel heap | supervisor |

The copy of the ROM is in the top 512 KB of the accelerator memory, at 0x0FF80000, as BootLoader reports with its option `VERBOSE`.

### What the Kernel Reports About the Processor

Answers of exec 53.70 on the emulated 604e. Clock rates are missing on purpose: `GetCPUInfoTags()` gave another number at each start, because the emulated clock follows the host.[^emu]

| Question | Answer |
|---|---|
| `GCIT_ModelString`, `GCIT_Family`, `GCIT_Extensions` | `604e`, 1 (`CPUFAMILY_60X`), `performancemonitor` |
| `GCIT_CacheLineSize`, L1, L2 | 32, 32,768, 0 |
| `GCIT_VectorUnit` | 0 |
| `AttnFlags`, `VBlankFrequency` | 0x8213, 50 |
| FPU | on from the first instruction of a task; start contents are [random in some tasks](../17_powerpc/floating_point_and_vectors.md#the-kernel-and-the-fpu-registers) |
| Trap handlers | [work for all classes](../17_powerpc/exceptions_and_privilege.md#the-program-exception), unlike on the X5000 |
| Performance monitor | present, but [`CounterGet()` ends in an exception](../17_powerpc/performance.md#rules-of-the-resource) |

---

## Unknown or Not Tested

- **Speed and electrical details.** The emulator has its own bus model, so what depends on electrical details, on the caches or on the second processor was not tested.
- **The BlizzardPPC**, the A1200 and the A3000: read from code only.
- **The newer kernels in their own surroundings.** 53.89 and 54.57 ran with the other modules of the Final Edition disc. In this mixture 53.89 passed the test with 200 MB; with 54.57 two of three such runs ended in a crash when memory became short. Whether the kernel, the mixture or the emulator is the reason is open.
- **A defect of the memory allocator** affected the BlizzardPPC between the kernels 53.80 and 54.28, as the change log of FE Update 2 says. What went wrong was not examined; see [Known Regressions](../16_updates/regressions.md).
- **Why the 68k cannot be used as a helper** is not stated by the publisher. That the kernel holds it in reset is a finding; that a shared bus makes cooperation expensive is only a plausible reason.

---

## References

- FE disc for Classic (53.71), 4.1 Update 2 disc for Classic, 4.0 disc for Classic: Kickstart modules, Kicklayouts, `S:Startup-Sequence`, installation documents, Classic FAQ 3.4
- FE Update 1 archive: `BootLoader` 53.2, `BootLoader.doc`, kernel 53.89; FE Update 2 and 3 archives: change logs, kernels
- Kernels for Classic 52.15, 53.16 (with symbols), 53.70, 53.89, 54.57: disassembly
- SDK 54.25: `expansion/expansion.h`, `expansion/configregs.h`
- NetBSD: [p5reg.h](https://github.com/NetBSD/src/blob/trunk/sys/arch/amigappc/amigappc/p5reg.h), names of the board registers
- Linux 2.6.16: [amigappc.h](https://github.com/torvalds/linux/blob/v2.6.16/include/asm-ppc/amigappc.h), the same registers
- Wikipedia: [PowerUP](https://en.wikipedia.org/wiki/PowerUP_(accelerator)), [PowerPC 600](https://en.wikipedia.org/wiki/PowerPC_600)

## See Also

- [Hardware Access on a Classic Amiga](classic_hardware_access.md): chip memory, interrupts, drivers and buses
- [Classic and Native](../00_overview/classic_and_native.md): the comparison by subsystem
- [Kicklayout and Loader](../02_boot/kicklayout_and_loader.md): the same step on machines with firmware
- [AmigaOne X5000](amigaone_x5000.md): the contrast, a machine designed for PowerPC
- [68k Code and Petunia](../04_executables/petunia_68k.md): what happens to 68k programs and drivers
- [Memory Management Unit](../17_powerpc/mmu.md): the hash table of these processors
- [Cores Compared](../17_powerpc/cores_compared.md): 603e and 604e beside the other cores

[^emu]: Amiga 4000 with CyberStormPPC, 604e and AGA chips, running the unpacked, not installed, files of the FE disc for Classic with the debug kernel 53.70, and with the kernels 53.89 and 54.57 where named. "The running system" means this machine. Functions of the kernel were read mostly in 53.16, which has symbols.
[^boards]: Computer, processor and memory width: [PowerUP](https://en.wikipedia.org/wiki/PowerUP_(accelerator)). Caches: [PowerPC 600](https://en.wikipedia.org/wiki/PowerPC_600). Addresses and names: BootLoader 53.2, kernels 53.16 and 53.70. Machine types: `expansion/expansion.h`. The detection is in `HAL_bIsBlizzard` of kernel 53.16 and the code after it.
[^twice]: Script of the FE disc for Classic; `BootLoader.doc` in the FE Update 1 archive, also for the warm reset; the limits for boot partitions and PCI controllers from the installation documents and the Classic FAQ 3.4 on the disc.
[^entry]: Serial log of the emulated Amiga 4000 with CyberStormPPC, debug kernel 53.70: the lines `[ColdStart] Kernel commandline`, `[InternalMapMemory] Trying to map` (the first four), `[HAL_AddAllocatorPages]` and `[expansion_libInit]`. The meaning of the four areas follows from their order and attributes and from step 1.
[^phases]: Disassembly; the "MapROM" option also in `BootLoader.doc`. BootLoader 53.2 belongs to FE Update 1 and kernel 53.16 to 4.1 Update 2; the two did not ship together, and the kernel was chosen for its symbols. The register accesses were checked in 52.15, 53.70, 53.89 and 54.57.
[^timebase]: `HAL_CalibrateTimeBase` in kernel 53.16.
[^registers]: Names from [p5reg.h](https://github.com/NetBSD/src/blob/trunk/sys/arch/amigappc/amigappc/p5reg.h), accesses from the disassembly.
[^classes]: Kernels 53.16, 53.89 and 54.57; `BootLoader.doc` and change log of FE Update 1.
[^map]: Read in the running system with exec 53.70.
[^idle]: Checksums of the mainboard memory before and after, with 53.70 and 53.89. `memstat` lists no pager for it in 53.70, 53.89 and 54.57.
[^norampager]: Slowness and purpose: `BootLoader.doc` of FE Update 1. The first two columns and the size with 53.89 were seen in the running system. The messages are in the debug kernels 53.89, 54.30 and 54.57 for Classic; the release kernels of the same versions and both kernels 53.70 do not contain them.
[^pager]: The walk through the boards is `zorram_pager_backend_init` in kernel 53.16; order and `memstat` are described in the Classic FAQ. Output with kernel 53.89: 34,642 of 65,536 pages of the Zorro pager were taken, and every word was read back correctly. Reads at both mappings and a write at 0x4FFFFFF0 raised no exception (53.70).
[^space]: Zorro III range from `expansion/configregs.h`, warning from the Classic FAQ.
[^zero]: The emulated read at address 4 was seen in the running system. `AllowBasePageAccess`: `BootLoader.doc`.
[^comppup]: PowerUP and WarpOS: Wikipedia, [PowerUP](https://en.wikipedia.org/wiki/PowerUP_(accelerator)) and [WarpOS](https://en.wikipedia.org/wiki/WarpOS), not documents of the makers. Zorro memory: `libraries/configregs.h` (`ERTF_MEMLIST`) in the [NDK 3.2](https://aminet.net/dev/misc/NDK3.2.lha). `kexec` and `loadlin`: [kexec(8)](https://man7.org/linux/man-pages/man8/kexec.8.html) and the [x86 boot protocol](https://github.com/torvalds/linux/blob/master/Documentation/arch/x86/boot.rst).
