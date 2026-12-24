[← Home](../README.md) · [Hardware](README.md)

# AmigaOS 4 on Classic PowerPC Cards — Two Processors, Custom Chips, Zorro

> **Type**: concept
> **Applies to**: AmigaOS 4.0 for Classic (kernel 52.15) to 4.1 FE Update 3 (kernel 54.57) on BlizzardPPC and CyberStormPPC. `[Live]` in this article means an **emulated** Amiga 4000 with CyberStormPPC, 604e and AGA chips, running the files of the FE disc for Classic with the debug kernel 53.70, and with the kernels 53.89 and 54.57 where named. The system was unpacked, not installed. The BlizzardPPC was not run

## Overview

An Amiga 4000 with a CyberStormPPC board has two processors, for example a 68060 and a PowerPC 604e. Start a 68k program under AmigaOS 4 on this machine, and the 68060 does not run it. The PowerPC does, in emulation, while the real 68k processor is held in reset. The first instructions of the PowerPC kernel switched it off `[RE]`.

The board was made for the opposite arrangement. Under AmigaOS 3.x the 68k stays in charge and the PowerPC is a second processor for selected tasks. AmigaOS 4 is a PowerPC system and has no use for a second instruction set on the same bus. But the machine cannot start without the 68k: it wakes up first, runs the Kickstart ROM, and is the only one that can load the new system. So the start is a hand-over, and it begins with a complete start of AmigaOS 3.x.

After the hand-over the PowerPC inherits a computer built around other parts: custom chips with their own memory, six interrupt levels of the 68000, a Zorro bus. The kernel for this platform is mostly the same as the one for the AmigaOne machines, with another hardware layer below. This article describes that layer: how the PowerPC takes over, what the memory classes mean, how interrupts and time work, what the buses can do, and where the limits are.

The boards and their dates are in [Hardware Platforms](../00_overview/hardware_platforms.md#classic-amigas-with-powerpc-cards). A comparison with the machines designed for PowerPC is easier to read with [AmigaOne X5000](amigaone_x5000.md) at hand. Programming of the custom chips themselves is a subject of [amiga-bootcamp](https://github.com/alfishe/amiga-bootcamp).

## The Machine the Kernel Finds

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

*Blocks as the kernels and drivers treat them `[RE]`. On an Amiga 1200, a Mediator is attached without Zorro slots; the kernel has a separate driver for it.*

| | BlizzardPPC | CyberStormPPC |
|---|---|---|
| Computer | Amiga 1200 | Amiga 3000, 4000, 4000T |
| PowerPC | 603e, 16 KB + 16 KB level 1 cache | 604e, 32 KB + 32 KB level 1 cache |
| Memory on the board, width | 32 bits | 64 bits |
| Start address of this memory | 0x10000000 or higher | 0x08000000 |
| Kernel says | `BlizzardPPC/A1200` | `CyberStormPPC/A3000`, `/A4000`, `/A4000T` |
| Machine type | 1 | 2 |

*Computer, processor and memory width: `[Web]` ([PowerUP](https://en.wikipedia.org/wiki/PowerUP_(accelerator))). Caches: `[Web]` ([PowerPC 600](https://en.wikipedia.org/wiki/PowerPC_600)). Addresses and names: `[RE]` (BootLoader 53.2, kernels 53.16 and 53.70). Machine types: `[SDK]` `expansion/expansion.h`.*

The kernel has no firmware to ask. It distinguishes the two boards by the address at which it was loaded: above 0x10000000 means Blizzard. It finds the computer model by searching the old Kickstart ROM for strings such as "A3000 bonus" and "NCR scsi.device" `[RE]` (kernel 53.16, `HAL_bIsBlizzard` and the code after it).

## From the 68k to the PowerPC

### The Same Script Runs Twice

`S:Startup-Sequence` of an installed system begins like this `[RE]` (version 53.11, FE disc for Classic; the version 53.12 of FE Update 2 has only the second and third command):

```text
C:ATA3.driver QUIET
C:BootLoader
SetPatch QUIET WAITFORVALIDATE ADDCHIPRAM=2
```

At power-on the Kickstart 3.x in ROM starts, mounts the AmigaOS 4 partition, and executes this script on the 68k. `BootLoader` is a 68k program. It loads the Kickstart modules of AmigaOS 4, prepares the memory, and resets the computer. The PowerPC kernel starts, mounts the same partition, and executes the same script again. This time `BootLoader` finds a running AmigaOS 4 and does nothing `[RE]` (`BootLoader.doc`, FE Update 1 archive), and `SetPatch` starts the rest of the system.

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

*Sources as in the text above. Dotted: the script is read from the partition, once by each processor. Its first command, `ATA3.driver`, is left out in the second run. Between the reset by `BootLoader` and the start of the kernel lie more steps, see [The Hand-Over in Phases](#the-hand-over-in-phases).*

Three consequences follow:

- **The boot partition must be readable by both systems.** The FE installation notes want it within the first 4 GiB of the disk, and a file system that comes from the partition table must have a version that the 68k can run `[RE]` (installation documents on the disc).
- **A disk on a PCI controller cannot start the machine.** Its driver is PowerPC code, and at that time only the 68k runs `[RE]` (Classic FAQ 3.4 on the disc).
- **A warm reset does not repeat all this.** The Kickstart image stays in memory, and the machine returns to AmigaOS 4 directly `[RE]` (`BootLoader.doc`).

### The Hand-Over in Phases

This is the sequence of BootLoader 53.2 (FE Update 1) and kernel 53.16 (4.1 Update 2). The two did not ship together; the kernel was chosen because it has symbols. The accesses to the same registers were found in the kernels 52.15, 53.70, 53.89 and 54.57 `[RE]`.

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
2. **Point of no return.** With interrupts masked and the MMU of the 68k off, it unlocks the shadow memory of the board, copies the ROM there, and replaces the code at the reset entry with 124 bytes of its own. This is why the "MapROM" option of the board must be off: it uses the same facility.
3. **Reset vector.** It copies a short PowerPC program, the function `reset_vector` of the kernel file, to 0xFFF00100, where a PowerPC begins after a reset, moves the kernel to its final address, and resets the computer.
4. **Last work of the 68k.** The 68k starts from the patched ROM. It sets the interrupt registers of the board, releases the PowerPC from reset, and executes `stop #0x271F` in an endless loop.
5. **First work of the PowerPC.** The reset vector checks that the first word of the kernel is 0x60000000, a `nop`. If it is not, it changes the screen color and resets the machine.
6. **Take-over.** The kernel puts the 68k into reset, turns off all DMA and interrupts of the custom chips, sets up address translation, and continues with the cold start that all platforms share, see [Kernel Cold Start](../02_boot/kernel_coldstart.md).

BootLoader writes another background color to 0xDFF180 before each step. If the machine stops, the color tells where: a serial console does not exist at this point.

**The board registers.** The boards have byte registers at 0xF60000. Neither the SDK nor the OS documentation describes them. The names below are those of the NetBSD port for these boards `[Web]` ([p5reg.h](https://github.com/NetBSD/src/blob/trunk/sys/arch/amigappc/amigappc/p5reg.h)); the accesses are `[RE]`. In these registers, the highest bit of the written byte says whether the other bits are set or cleared.

| Address | Name | Use by AmigaOS 4 |
|---|---|---|
| 0xF60000 | RESET | the kernel writes 0x08: 68k into reset. BootLoader writes 0x04: Amiga reset |
| 0xF60012, 0xF60013 | – (0x13 is `BPPC_MAGIC`) | BlizzardPPC only: BootLoader writes 0 to 0xF60013 before it copies the ROM and 0 to 0xF60012 afterwards |
| 0xF60018, 0xF60020 | SHADOW, LOCK | shadow ROM, protected by a sequence of writes; for the copy itself on the CyberStormPPC |
| 0xF60028 | INT | interrupt enable of the board |
| 0xF60030 | IPL_EMU | current interrupt level |
| 0xF60038 | INT_LVL | which levels reach the PowerPC |

## Memory Classes

On the X5000 all memory is equal. On a Classic Amiga, four kinds of memory differ in speed and in who can reach them.

| Memory | Who can reach it | What AmigaOS 4 does with it |
|---|---|---|
| **Accelerator RAM** | PowerPC | system memory: kernel, page table, all ordinary allocations |
| **Mainboard fast RAM** | PowerPC over the mainboard bus | with the option `NORAMPAGER`: system memory. Without it: [nothing](#mainboard-memory-is-idle-by-default) |
| **Zorro III RAM** | PowerPC over Zorro | store of the RAM pager; with `NORAMPAGER`: system memory |
| **Chip RAM**, up to 2 MB | custom chips and PowerPC | real `MEMF_CHIP`, separate from everything else |

*`[RE]` kernels 53.16, 53.89 and 54.57; `BootLoader.doc` of FE Update 1. System memory from mainboard and Zorro III RAM exists since FE Update 1 (kernel 53.89).*

The map of the running system `[Live]` (53.70; 128 MB on the accelerator, 64 MB on the mainboard, 256 MB on a Zorro III board, 2 MB chip RAM):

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

Real memory, virtual ranges and registers lie mixed in this one space. The virtual ranges have no memory of their own, and the Zorro board appears twice:

<img src="assets/classic_address_map.svg" width="960" alt="Vertical address map from 0x00000000 to 0xC0000000: chip RAM, registers, mainboard and accelerator RAM, two virtual ranges backed by accelerator RAM, the Zorro III board at 0x40000000 and again at 0x80000000, kernel heap">

*Emulated Amiga 4000 with CyberStormPPC, exec 53.70 `[Live]`; numbers as in the table.*

The copy of the ROM is in the top 512 KB of the accelerator memory, at 0x0FF80000, as BootLoader reports with its option `VERBOSE` `[Live]`.

### Mainboard Memory Is Idle by Default

The 64 MB on the mainboard did nothing. `AvailMem()` counted 135,249,888 bytes, which is the accelerator and the chip RAM. A program filled 200 MB, more than the accelerator holds, and compared checksums of the mainboard memory before and after: unchanged (53.70, 53.89). `memstat` lists no pager for it (53.70, 53.89, 54.57) `[Live]`.

`NORAMPAGER` is what adds it, and only with a kernel that knows how:

| Kernel | Without the option | With `NORAMPAGER` |
|---|---|---|
| 53.70 | mainboard idle, Zorro is swap | probably both idle: the kernel knows the word, but lacks the log messages of 53.89 for adding either memory `[RE]` `[Inferred]` |
| 53.89 | mainboard idle, Zorro is swap | both are system memory: 470,794,208 bytes installed |
| 54.57 | mainboard idle, Zorro is swap | not tested |

The other cells: `[Live]`. The log of 53.89 says `Adding mainboard RAM from 0x04000000 to 0x07FFFFFF to systemmemory!` and `Adding Zorro RAM to SYSTEM memory!`. On the Final Edition disc without FE Update 1 the option therefore seems only to take the fast swap space away `[Inferred]`.

### Slow Memory as Swap Space

Adding a Zorro memory board does not make `AvailMem()` larger. The kernel walks the list of configured boards, takes those marked as memory, and gives them to the RAM pager: when the fast memory is exhausted, pages move to the board and come back on a page fault `[RE]` (kernel 53.16, `zorram_pager_backend_init`; Classic FAQ). The publisher's FAQ says that this happens before anything is written to a swap partition, and that the command `memstat` lists the paging devices `[RE]` (Classic FAQ). The running system confirms both `[Live]`: while a program used 200 MB, 34,932 of 65,536 pages of the Zorro pager were taken and the disk pager still had all of its pages free; every word was read back correctly. Without the Zorro pager, 34,385 pages went to the swap partition instead.

```text
Zorro RAM pager @0x40000000     Pages:    65536  Free:    30894
Pager on device cybppc.device/0  Pages:   170928  Free:   170928
```

*Output of `memstat` during the same test with kernel 53.89.* The pager uses a second mapping of the board at 0x80000000 with a write-through cache. Its attributes, 0x81, allow programs to read and write, and a program could read there `[Live]`. The first mapping is open as well: a program read at 0x40000000 and wrote at 0x4FFFFFF0 without an exception `[Live]` (53.70). So the swapped pages of other programs are as unprotected as the heap.

The trade-off is a good example of virtual memory that pays off. A program with data in Zorro memory pays the slow bus on every access that misses the cache. A paged system pays 4 KB of transfer once and then works at full speed. The cost appears when more memory is in active use than the accelerator holds: then pages move all the time.

`NORAMPAGER` selects the older behavior. The documentation calls the result noticeably slower as soon as the memory is used, and names one reason to do it: old software that does not get along with the pager `[RE]` (`BootLoader.doc`). The mechanism on the side of the kernel is in [Virtual Memory and Pager](../03_exec/virtual_memory_pager.md#paging).

### Chip Memory Is Real Here

The kernel maps chip RAM from 0x3000 with the same virtual and physical address and adds it as a memory list of its own, "chip memory", with the attributes 0x703 (`MEMF_PUBLIC`, `MEMF_CHIP`, `MEMF_LOCAL`, `MEMF_24BITDMA`, `MEMF_KICK`) and priority −20 `[RE]` (kernel 53.16). The running system has this list as the only one: 0x3020 to 0x200000, 2,084,832 bytes, mapped without a cache `[Live]`. Only this memory works for Paula, the blitter, the display of the custom chips and the floppy controller. `AllocMem()` returns it with the caches inhibited `[AutoDoc]` `exec.doc/AllocMem`, so CPU access is slow for two reasons: the bus and the missing cache. `MEMF_CHIP` is therefore not obsolete on this platform, although it is everywhere else: the autodoc makes it mandatory for data of the custom chips and turns it into `MEMF_SHARED` on other machines `[AutoDoc]` `exec.doc/AllocMem`.

What the calls do on a Classic system `[Live]` (53.70, 53.89, 54.57):

| Call | Result |
|---|---|
| `AllocMem(n, MEMF_CHIP)`, also with `MEMF_FAST` added | chip memory, `TypeOfMem()` 0x0703 |
| `AllocVecTags(n, AVT_Type, MEMF_CHIP, ...)` | **NULL**, as on every other machine (53.70) |
| `AllocMem(n, MEMF_24BITDMA)`, `MEMF_LOCAL` | ordinary memory, although chip memory has both flags |
| `TypeOfMem()` of ordinary memory | 0x180D: the bit of `MEMF_CHIP` is clear. On the X5000, Pegasos II and Sam460ex it is 0x180F |

So the modern allocator has no chip memory. The old call is the only way, which is why the example below uses it.

The first three pages stay unmapped. A program that reads through a NULL pointer crashes, as on all AmigaOS 4 machines; a read of the longword at address 4 is emulated and gives the pointer to ExecBase `[Live]`. The option `AllowBasePageAccess` gives access to them. It exists because the ROM code of one expansion board, the Elbox FastATA 4000, needs it `[RE]` (`BootLoader.doc`).

### One Address Space for Too Much

The 32-bit address space has to hold the accelerator memory, Zorro III space from 0x40000000 to 0x7FFFFFFF `[SDK]` `expansion/configregs.h`, the PCI window of a bus board, and all virtual areas of the system. The FAQ warns that a graphics card with 256 MB behind a Mediator together with large Zorro memory boards can exhaust the space, and advises smaller windows `[RE]` (Classic FAQ). The X5000 solves the same problem in another way: devices are at physical addresses above 4 GiB and only windows are visible, see [Address Map](address_map.md).

## Interrupts and Time

**Interrupts are those of an Amiga.** An external interrupt of the PowerPC leads the kernel to 0xF60030 for the current level, 1 to 6, and then to the custom chip registers INTENAR and INTREQR for the source. The handler calls the interrupt vectors in `ExecBase`: serial port, disk, soft interrupt, `PORTS`, copper, vertical blank, blitter, four audio channels, `EXTER` `[RE]` (kernel 53.16, `HAL_GetIRQ`, `HAL_InterruptHandler`). On the X5000 the first 16 numbers are kept free for this scheme, and only the vertical blank is imitated by a timer; see [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md#interrupt-numbers). In the running system `ciaa.resource`, `cybppc.device` and a server named "AT-IDE" shared the number 3 `[Live]`.

**A 68k server is possible.** Many drivers for Zorro boards are 68k code. The kernel tests whether the code of a server is native. If it is not, it runs the server in the emulator inside the interrupt, with the register contents that a 68k server expects: `A0` = 0xDFF000, `A1` = data, `A5` = code, `A6` = `SysBase` `[RE]` (kernel 53.16, `HAL_InvokeVector`). This happens on every start: the server "AT-IDE" of the IDE driver and the vectors of `disk.resource` (1 and 12) and graphics.library (6) were 68k code, those of `ciaa.resource`, `cybppc.device` and `audio.device` were native `[Live]`.

**`Disable()` goes over the mainboard bus.** On other machines, `Disable()` changes one bit in a processor register. The Classic kernel first writes 0x4000 to INTENA at 0xDFF09A and orders the store with `eieio` and `sync`, then clears that bit; `Enable()` writes 0xC000 `[RE]` (kernel 53.16, `HAL_Disable`, `HAL_Enable`). An outermost pair costs two accesses to the custom chips, whatever the clock rate of the CPU is; a nested `Disable()` writes again, a nested `Enable()` does not. INTENAR shows it `[Live]` (53.70, 53.89, 54.57): 0x602C before, 0x202C after `Disable()` and until the outermost `Enable()`; `Forbid()` leaves 0x602C. The time was not measured. The rule "do not use `Disable()` as a cheap lock" has here a second reason; [Synchronization](../03_exec/synchronization.md) lists the alternatives.

**The time base is measured.** No firmware reports the bus clock. The kernel lets timer A of the CIA-A run for one twentieth of a second and counts the ticks of the PowerPC time base in this interval. The clock of the CPU follows from tables with the multipliers of the 603 and the 604 `[RE]` (kernel 53.16, `HAL_CalibrateTimeBase`). A program sees none of this if it uses the frequency that `ReadEClock()` returns. Do not expect the 709,379 Hz of a PAL Amiga because the machine is one, nor the 25 MHz of the X5000.

## Drivers: Native, 68k, Patched

The Kickstart of the FE disc for Classic has the same dos, graphics, Intuition and USB stack modules as the Pegasos II and Sam460ex discs of 2014 `[RE]`, see [The Three Discs of 2014](../16_updates/final_edition_and_update1.md#the-three-discs-of-2014-are-not-the-same). Below them, old drivers survive as 68k code in HUNK files and run in emulation, also during boot:

| Device | Module on the FE disc | Code |
|---|---|---|
| On-board IDE of the A1200 | `scsi.device` 52.5 (2007) with a patch `scsi.device_ppc` 1.4 (2010) | 68k + PowerPC |
| On-board IDE of the A4000 and A4000T | `scsi.device` 52.5 (2007); the patch is not on this disc | 68k |
| Floppy | `trackdisk.device` 52.3, `disk.resource` 52.1 | 68k |
| PCMCIA slot of the A1200 | `card.resource` 52.1, `carddisk.device` 52.2 | 68k |
| Display of the custom chips | `graphics68k.kmod` 52.1 | 68k |
| Zorro graphics cards (CyberVision, Picasso, Piccolo and others) | 12 card and 8 chip drivers of 2007 | 68k |
| Serial port | `serial.device` 52.1 | 68k |
| Paula through AHI | `paula.audio` 4.33 | 68k |
| Paula through `audio.device` | `audio.device` 53.2 | PowerPC |
| Parallel port | `parallel.device` 52.1 | PowerPC |
| SCSI of the CyberStorm | `cybppc.device` 53.2 | PowerPC |
| CyberVision PPC, BlizzardVision PPC | `CVisionPPC.card` 2.9, `3DLabsPermedia2.chip` 7.33 | PowerPC |
| PCI graphics cards | `PCIGraphics.card` 53.9, `ATIRadeon.chip` 53.28, `3dfxVoodoo.chip` 7.27 | PowerPC |
| PCI SATA and IDE cards | four `sii…ide.device` 53.20 | PowerPC |
| USB on the clock port | `highway.usbhcd` 1.7 (2004), the only host driver | PowerPC |

*`[RE]`: file formats and version strings of the disc. The table lists what is present, not what was tested.*

The mixture works because the system emulates the processor and not the machine ([68k Code and Petunia](../04_executables/petunia_68k.md)): a 68k driver that writes to 0xDFF000 or to a Zorro board reaches the real hardware here. On an X5000 the same driver file could be loaded and would find nothing `[Inferred]`.

**The IDE driver needed a patch for paging.** The 68k driver was written when an address was an address. For swapping, version 1.4 of the PowerPC patch came with 4.1 Update 4, for the A1200, A4000 and A4000T `[RE]`; see [4.0 to Update 6](../16_updates/os40_to_update6.md#update-4-december-2011). The FE disc has it only in the drawer and the Kicklayout of the A1200 `[RE]`; why the other two lost it is not stated. The FAQ restricts swap partitions to `cybppc.device` and the `sii` drivers `[RE]` (Classic FAQ, 2014), so the two sources disagree. Which one is right for the IDE port was not tested; a partition at `cybppc.device` worked as swap space `[Live]`.

### Graphics

Three paths exist side by side:

1. **Custom chips.** Planar bitmaps in chip memory, displayed by the Amiga chips. graphics.library calls the 68k module for these functions. The blitter can be switched off in favor of CPU routines with `GCTRL_SetDisableAmigaBlitter`; the default leaves it on `[AutoDoc]` `graphics.doc/GraphicsControlTagList`.
2. **Zorro and local bus cards**, with the 68k drivers of Picasso96 or the driver for the Permedia 2.
3. **PCI cards** behind a bus board, with the same drivers as on an AmigaOne. Only a Radeon accelerates compositing here `[RE]` (Classic FAQ); `CompositeTags()` has a software path for the rest. There is no `RadeonHD.chip` on the disc.

A PCI graphics card has a BIOS (Basic Input/Output System) written for x86 processors, and no PC firmware has executed it. The Kickstart contains `x86emu.resource`, and the kernel uses it to run the initialization of the card `[RE]`.

### Sound

Paula has two roads. `audio.device` 53.2 accesses the registers at 0xDFF000 itself. On a machine without custom chips, a later version (53.3) first asks for the feature string and passes the sound to AHI (Audio Hardware Interface) `[RE]`; see [audio.device without Paula](../09_devices/ahi_audio.md#audiodevice-without-paula). For AHI programs, Paula is one more card: the mode file `PAULA` offers 8-bit modes and calibrated 14-bit modes, made from pairs of 8-bit channels `[RE]`. A PCI sound card with the ESS Solo-1 chip is the other supported choice, through a driver in `Storage` `[RE]`.

## Processor and Kernel as a Program Sees Them

`[Live]` with exec 53.70 on the emulated 604e:

| Question | Answer |
|---|---|
| `GCIT_ModelString`, `GCIT_Family`, `GCIT_Extensions` | `604e`, 1 (`CPUFAMILY_60X`), `performancemonitor` |
| `GCIT_CacheLineSize`, L1, L2 | 32, 32,768, 0 |
| `GCIT_VectorUnit` | 0 |
| `AttnFlags`, `VBlankFrequency` | 0x8213, 50 |
| FPU | on from the first instruction of a task; start contents are [random in some tasks](../17_powerpc/floating_point_and_vectors.md#the-kernel-and-the-fpu-registers) |
| Trap handlers | [work for all classes](../17_powerpc/exceptions_and_privilege.md#the-program-exception), unlike on the X5000 |
| Performance monitor | present, but [`CounterGet()` ends in an exception](../17_powerpc/performance.md#rules-of-the-resource) |

Clock rates are missing here on purpose: `GetCPUInfoTags()` gave another number at each start, because the emulated clock follows the host.

## Buses

| Bus | Reached through | Publisher's statement of 2014 |
|---|---|---|
| On-board IDE | mainboard bus | PIO (programmed I/O) mode 0 |
| Zorro III | mainboard bus | – |
| Mediator, Prometheus | Zorro III, or the slot of the A1200 | about 8 to 10 MB/s, limited by Zorro III |
| G-REX 1200 | local connector of the BlizzardPPC | up to 25 MB/s |
| G-REX 4000 | local connector of the CyberStormPPC | 40 to 50 MB/s "in theory" |

*Speeds: Classic FAQ on the FE disc, a claim and not a measurement `[RE]`. For comparison: the slots of the X5000 are described in [PCI Express on the X5000](pcie.md).*

These numbers explain the shape of the system. A 1024 × 768 picture with 32 bits has 3 MB. At 10 MB/s, sending it once takes 0.3 seconds `[Inferred]`, by division. Everything that keeps pixels on the graphics card is therefore worth much more here than on a modern machine, and a program that redraws a full screen from main memory reaches about three frames per second.

**PCI windows that move.** Behind the Mediator of the A1200 only a part of the PCI space is visible at once. The kernel registers an area named "Mediator Window Slider" with a fault handler of its own. An access outside the current window raises a data exception; the handler writes the new window position to the bus board, changes the segment mapping, and reports the fault as handled, so that the instruction can repeat `[RE]` (kernel 53.16, `Med1200_DataFault`; the area is also in 54.57). For drivers the whole PCI space seems present. The price is an exception each time an access changes to another window, which is the reason to work on one region at a time and not alternate between two distant ones `[Inferred]`.

**PCI interrupts share one line.** The interrupt functions for the Mediator, the Prometheus and the Firestorm, another bus board, all return the constant 3 (`PORTS`) `[RE]` (kernel 53.16). Every server on this chain is called for each interrupt of any card, so a driver must check its own device first and quickly return 0. The rule is the same as in [PCI drivers](../14_driver_development/pci_drivers.md); here it is hit all the time.

**The G-REX is experimental.** Kernel 53.70 has a driver, enabled by the kernel option `GREX`; the kernels of 4.1 Updates 3 to 5 do not have the option. Without the driver, a G-REX in the local slot can stop the start: the detection of the CyberVision PPC and BlizzardVision PPC crashes with it, and the option `IgnoreCVPPC` skips that code `[RE]` (`BootLoader.doc`). According to the FAQ no documentation of the board's setup was available, and only the Voodoo 3 and a network card with the RTL8029 are supported on it `[RE]`.

## Example: Asking About the Machine

One binary runs on all AmigaOS 4 machines. This program shows how to decide about custom chips and Zorro boards without guessing. It uses the feature string of expansion.library, compares whole words, and allocates chip memory only if there are chips.

```c
#include <exec/exec.h>
#include <expansion/expansion.h>
#include <libraries/configregs.h>
#include <libraries/configvars.h>
#include <proto/exec.h>
#include <proto/expansion.h>

#include <stdio.h>
#include <string.h>

/* The feature string is a list of words with spaces between them. */
static BOOL has_feature(CONST_STRPTR list, CONST_STRPTR word)
{
    size_t len = strlen(word);
    const char *p = list;

    while ((p = strstr(p, word)) != NULL)
    {
        BOOL starts = (p == list) || (p[-1] == ' ');
        BOOL ends = (p[len] == '\0') || (p[len] == ' ');

        if (starts && ends)
            return TRUE;
        p += len;
    }
    return FALSE;
}

int main(void)
{
    struct Library *ExpansionBase;
    struct ExpansionIFace *IExpansion;
    int rc = 20;

    ExpansionBase = IExec->OpenLibrary("expansion.library", 50);
    if (ExpansionBase == NULL)
    {
        printf("expansion.library V50 is missing\n");
        return rc;
    }

    IExpansion = (struct ExpansionIFace *)
        IExec->GetInterface(ExpansionBase, "main", 1, NULL);
    if (IExpansion != NULL)
    {
        uint32 machine = MACHINETYPE_UNKNOWN;
        CONST_STRPTR name = "unknown", features = "";
        struct ConfigDev *cd = NULL;
        uint32 boards = 0;

        IExpansion->GetMachineInfoTags(
            GMIT_Machine,       &machine,
            GMIT_MachineString, &name,
            GMIT_Extensions,    &features,
            TAG_DONE);
        printf("%s (type %lu)\nfeatures: %s\n", name, machine, features);

        if (has_feature(features, "classic.customchips"))
        {
            /* Paula, blitter and copper read only this memory.
               AllocMem() is marked as deprecated, but it is the call
               for which MEMF_CHIP is documented. */
            APTR chip = IExec->AllocMem(1024, MEMF_CHIP | MEMF_CLEAR);

            printf("custom chips: %s\n", chip ? "chip memory allocated"
                                              : "no chip memory left");
            if (chip != NULL)
                IExec->FreeMem(chip, 1024);
        }
        else
            printf("no custom chips: do not touch 0xDFF000 or 0xBFE001\n");

        while ((cd = IExpansion->FindConfigDev(cd, -1, -1)) != NULL)
        {
            printf("Zorro board %u/%u at %p, %lu bytes%s\n",
                   cd->cd_Rom.er_Manufacturer, cd->cd_Rom.er_Product,
                   cd->cd_BoardAddr, (uint32)cd->cd_BoardSize,
                   (cd->cd_Rom.er_Type & ERTF_MEMLIST) ? ", memory" : "");
            boards++;
        }
        printf("%lu Zorro boards\n", boards);
        IExec->DropInterface((struct Interface *)IExpansion);
        rc = 0;
    }

    IExec->CloseLibrary(ExpansionBase);
    return rc;
}
```

On the Classic system with 53.70 `[Live]`:

```text
CyberStormPPC/A4000 (type 2)
features: bus.zorro bus.pci classic.aga classic.ecs classic.ocs classic.customchips
custom chips: chip memory allocated
Zorro board 6502/1 at 0xe90000, 65536 bytes
Zorro board 2011/83 at 0x40000000, 268435456 bytes, memory
2 Zorro boards
```

Board 6502/1 belongs to the emulator. The machine has no PCI bus, and the string says `bus.pci` all the same. On the X5000 with exec 54.30 `[Live]`:

```text
AmigaOne X5000/20 (type 9)
features: bus.pci bus.pcie
no custom chips: do not touch 0xDFF000 or 0xBFE001
0 Zorro boards
```

The feature string of a Classic machine is a constant of the kernel `[RE]` (kernels 53.70 and 54.57):

| Machine | String |
|---|---|
| A1200, A4000, A4000T | `bus.zorro bus.pci classic.aga classic.ecs classic.ocs classic.customchips` |
| A3000 | `bus.zorro bus.pci classic.ecs classic.ocs classic.customchips` |

Two details matter. The kernels 52.15 and 53.16 have only the first string, so an A3000 with these versions claims to have AGA. And `bus.pci` is always present, also without a bus board: look for a card with `FindDevice()` instead.

## When to Write Code for This Platform

| Task | Approach on a Classic machine | Portable to PowerPC-only machines |
|---|---|---|
| Application with a window | nothing special: Intuition, graphics.library, ReAction | yes |
| Sound | AHI; the user chooses Paula or a card | yes |
| Fast graphics | bitmaps in video memory, compositing with a software path | yes |
| Copper effects, sprites, audio modulation | custom chips, after the test for `classic.customchips` | no |
| Zorro board driver | expansion.library, interrupt server on `INTB_PORTS` | no |
| PCI card driver | the same interfaces as on an AmigaOne, short interrupt server | yes, if it does not assume a fast bus |
| Moving work to the 68k processor | not possible: it is in reset | – |

For most programs the correct number of lines for Classic machines is zero. What helps is modest use of memory and of the bus.

## Pitfalls

### 1. Testing for Chips With the 3.x Methods

```c fragment
/* WRONG: all three are true on an AmigaOne X5000 */
if (IExec->AvailMem(MEMF_CHIP) > 0) ...
if (IExec->TypeOfMem(buffer) & MEMF_CHIP) ...
if (GfxBase->ChipRevBits0 & GFXF_AA_ALICE) ...
```

On the emulated X5000 with exec 54.30, `AvailMem(MEMF_CHIP | MEMF_TOTAL)` returned 2,147,479,552. `TypeOfMem()` gave 0x180F for a block from `AllocMem()`, with the bit of `MEMF_CHIP` set. `ChipRevBits0` was 0x1F, the value of a complete AGA chip set `[Live]`. These answers keep old programs running. They say nothing about the hardware: `ChipRevBits0` was 0x1F on the emulated Pegasos II, Sam460ex and Classic too `[Live]`.

Right: look for the word `classic.customchips` in `GMIT_Extensions`, as in the example `[AutoDoc]` `expansion.doc/GetMachineInfo`. The same autodoc warns against the shortcut through the machine type: an extension or an emulation may provide the chips on another machine.

### 2. Handing Ordinary Memory to a Custom Chip

```c fragment
/* WRONG on Classic: MEMF_SHARED is accelerator memory */
UBYTE *sample = IExec->AllocVecTags(size, AVT_Type, MEMF_SHARED, TAG_DONE);
```

The chips cannot address this memory. A chip that uses the lower address bits reads whatever is in chip RAM there `[Inferred]`. The program worked on the developer's X5000, because its `audio.device` copies the data to AHI and accepts any memory.

Right: use AHI, which owns the buffers. For direct use of `audio.device` on a Classic machine, allocate with `MEMF_CHIP`.

### 3. Assuming a 68k Processor Is There

A program for the PowerUP or WarpOS kernels of the 3.x time expects two processors that divide the work. Under AmigaOS 4 the 68k code of such a program runs in emulation on the PowerPC, one after the other with everything else. Whether the libraries of these kernels exist for AmigaOS 4 in some form is outside this article.

### 4. Reading Performance From the X5000

A loop that reads back pixels, a lock with `Disable()`, a table of 200 MB: all three pass a test on an X5000. On a Classic machine the first waits for Zorro, the second for the custom chips, and the third is larger than the memory. The FE needs only 128 MB `[Web]` ([Hyperion](https://www.hyperion-entertainment.com/index.php/where-to-buy/direct-downloads/174-amigaos-41-final-edition-for-classic)).

### What 3.x Programmers Get Wrong

- **"The hardware is the same, so my hardware tricks work."** The registers are there, but the system uses virtual memory. The address of an ordinary buffer is not a physical address, `Forbid()` does not reserve the blitter, and code that depends on 68k timing runs in a translator.
- **"More Zorro memory, more free memory."** Without `NORAMPAGER` it is swap space and does not appear in the free memory. Mainboard memory is not used at all.
- **"The registers are protected now."** They are not: a program could read 0xDFF000 and 0xBFE000, and the attributes of these pages allow writing too `[Live]`.
- **"The accelerator menu has settings for the 68060, so they matter."** They matter until `BootLoader` runs.

### What Linux Programmers Get Wrong

- **There is no device tree and no firmware call.** The kernel recognizes the board by addresses and by strings in the ROM.
- **A port to a second machine is not a second kernel configuration.** Each machine has its own kernel file; programs and libraries are common.

## Unknown or Not Tested

- **No real board and no speed.** Speeds are statements of the publisher. The live results come from an emulator with its own bus model, so what depends on electrical details, on the caches or on the second processor was not tested. The emulated machine has no PCI bus, no USB and no card of another graphics chip.
- **The BlizzardPPC**, the A1200 and the A3000: read from code only.
- **The newer kernels in their own surroundings.** 53.89 and 54.57 ran with the other modules of the Final Edition disc. In this mixture 53.89 passed the test with 200 MB; with 54.57 two of three such runs ended in a crash when memory became short. Whether the kernel, the mixture or the emulator is the reason is open.
- **SCSI on the BlizzardPPC** has no driver according to the FAQ; the same holds for the on-board SCSI of the A4000T and the Fastlane Z3. For the on-board SCSI of the A3000 the Kicklayout has only a line that is commented out, and the disc has no such file `[RE]`.
- **`BindDrivers`**, which starts the drivers of Zorro boards from the start script, did not work correctly on Classic machines for a long time; FE Update 3 states the repair `[RE]` (ChangeLog). Which boards were affected is not said.
- **A defect of the memory allocator** affected the BlizzardPPC between the kernels 53.80 and 54.28, as the change log of FE Update 2 says. What went wrong was not examined; see [Known Regressions](../16_updates/regressions.md).
- **Why the 68k cannot be used as a helper** is not stated by the publisher. That the kernel holds it in reset is a finding; that a shared bus makes cooperation expensive is a plausible reason `[Inferred]`.

## References

- FE disc for Classic (53.71), 4.1 Update 2 disc for Classic, 4.0 disc for Classic: Kickstart modules, Kicklayouts, `S:Startup-Sequence`, installation documents, Classic FAQ 3.4 `[RE]`
- FE Update 1 archive: `BootLoader` 53.2, `BootLoader.doc`, kernel 53.89; FE Update 2 and 3 archives: change logs, kernels `[RE]`
- Kernels for Classic 52.15, 53.16 (with symbols), 53.70, 53.89, 54.57: disassembly `[RE]`
- SDK 54.25: `expansion/expansion.h`, `expansion/configregs.h`, `exec/memory.h`, `graphics/gfxbase.h`; autodocs `expansion.doc/GetMachineInfo`, `exec.doc/AllocMem`, `graphics.doc/GraphicsControlTagList`
- NetBSD: [p5reg.h](https://github.com/NetBSD/src/blob/trunk/sys/arch/amigappc/amigappc/p5reg.h), names of the board registers `[Web]`
- Linux 2.6.16: [amigappc.h](https://github.com/torvalds/linux/blob/v2.6.16/include/asm-ppc/amigappc.h), the same registers `[Web]`
- Wikipedia: [PowerUP](https://en.wikipedia.org/wiki/PowerUP_(accelerator)), [PowerPC 600](https://en.wikipedia.org/wiki/PowerPC_600) `[Web]`

## See Also

- [Hardware Platforms](../00_overview/hardware_platforms.md): all machines, dates and supported releases
- [Kicklayout and Loader](../02_boot/kicklayout_and_loader.md): the same step on machines with firmware
- [68k Code and Petunia](../04_executables/petunia_68k.md): what happens to 68k programs and drivers
- [Virtual Memory and Pager](../03_exec/virtual_memory_pager.md): paging
- [Memory Management Unit](../17_powerpc/mmu.md): the hash table of these processors
- [Cores Compared](../17_powerpc/cores_compared.md): 603e and 604e beside the other cores
- [Classic and Native](../00_overview/classic_and_native.md): the comparison by subsystem
- [Interrupts and Timers of the X5000](interrupts_and_timers.md): the same subject on a machine designed for PowerPC
