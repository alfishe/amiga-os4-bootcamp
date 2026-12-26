[← Home](../../README.md) · [Hardware](../README.md) · [Classic Amigas](README.md)

# Classic Amiga with a PowerPC Card — BlizzardPPC and CyberStormPPC, Memory, Buses, Address Map

<!-- type: machine -->

> **Applies to**: AmigaOS 4.0 for Classic (kernel 52.15) to 4.1 FE Update 3 (kernel 54.57) on BlizzardPPC and CyberStormPPC

## Overview

In the late 1990s an Amiga could be extended with an accelerator card that carried two processors: a Motorola 68040 or 68060, compatible with the original Amiga, and a much faster PowerPC. The cards are called **BlizzardPPC**, for the Amiga 1200, and **CyberStormPPC**, for the Amiga 3000 and 4000. They came from the company phase5, and AmigaOS 4 has a version for the machines that carry them. This article describes such a computer: the two cards, the processors, the memory, the chips and buses of the Amiga around them, and the addresses at which everything lies.[^phase5]

The cards were made for another arrangement. Under AmigaOS 3.x the 68k stays in charge, and the PowerPC is a second processor for selected tasks. AmigaOS 4 is a PowerPC system: it runs on the PowerPC alone and holds the 68k in **reset**. The machine cannot start without the 68k, but after the start that half of the card is idle.

What remains around the PowerPC is a real Amiga. This is the only platform of AmigaOS 4 on which the **custom chips** exist, the chips for graphics, sound and disk DMA (direct memory access) that made the Amiga famous. The machine also has several kinds of memory with different speed, and Zorro, an expansion bus of its own.

The software side has articles of its own: [Classic Amiga: Start and Memory](../../02_boot/classic_start_and_memory.md) for the way from the 68k to the PowerPC and the use of the memory, [Programming a Classic Amiga](../../14_driver_development/machine_classic.md) for chips, interrupts and drivers.

All observations come from an **emulated** Amiga 4000 with CyberStormPPC and from the code of the kernels. No real board was measured, and the BlizzardPPC is known from code only.[^emu]

---

## At a Glance

| Property | Classic Amiga with a PowerPC card |
|---|---|
| Computers | Amiga 1200; Amiga 3000, 4000 and 4000T |
| Maker of the cards, year | phase5; CyberStormPPC announced on 25 February 1997 and shipping by the end of September, BlizzardPPC dated 1998 by a hardware database |
| Processor that runs AmigaOS 4 | PowerPC 603e, 160 to 240 MHz, or 604e, 150 to 233 MHz |
| Second processor | 68040 or 68060; starts the machine, then held in reset |
| Floating point, vector unit | FPU; no vector unit |
| Caches | level 1 only: 16 KB + 16 KB (603e) or 32 KB + 32 KB (604e) |
| Memory | four kinds: on the accelerator, on the mainboard, on Zorro III boards, and chip RAM up to 2 MB. The Final Edition needs 128 MB; a BlizzardPPC takes up to 256 MB |
| Graphics, sound | custom chips of the Amiga, with Paula for sound; or cards |
| Storage | IDE on the mainboard of the Amiga 1200, 4000 and 4000T; floppy; SCSI on the cards, on the Amiga 3000 and on the 4000T |
| Expansion | Zorro slots, a local connector on the accelerator, PCI through a bus board; PCMCIA on the Amiga 1200 |
| Firmware | Kickstart 3.x ROM, code for the 68k; none for the PowerPC |
| AmigaOS versions | 4.0 for Classic (30 November 2007) to 4.1 FE Update 3; machine types 1 and 2 |

*Sources in one footnote.*[^glance]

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

The PowerPC and its fast memory sit together on the accelerator board, and AmigaOS 4 lives there. Everything that makes the computer an Amiga is on the other side of the mainboard bus: the custom chips with their own memory, the CIAs (Complex Interface Adapters, chips for timers and ports), the IDE port, the Zorro slots.

### The Two Boards Compared

There are two boards. The BlizzardPPC with a 603e fits the Amiga 1200, and the CyberStormPPC with a 604e fits the Amiga 3000, 4000 and 4000T. The names in the last two rows are what a program gets from `GetMachineInfoTags()`.[^boards]

| | BlizzardPPC | CyberStormPPC |
|---|---|---|
| Computer | Amiga 1200 | Amiga 3000, 4000, 4000T |
| PowerPC | 603e, 16 KB + 16 KB level 1 cache | 604e, 32 KB + 32 KB level 1 cache |
| Memory on the board, width | 32 bits | 64 bits |
| Local connector for | BlizzardVision PPC, G-REX 1200 | CyberVision PPC, G-REX 4000 |
| SCSI on the board | no driver in AmigaOS 4 | driver in AmigaOS 4 |
| Start address of this memory | 0x10000000 or higher | 0x08000000 |
| Kernel says | `BlizzardPPC/A1200` | `CyberStormPPC/A3000`, `/A4000`, `/A4000T` |
| Machine type | 1 | 2 |

The BlizzardVision PPC and the CyberVision PPC are graphics boards of the same company. The latter was advertised from April 1997 and is dated 1998.[^phase5] The dates and the AmigaOS releases for all machines are in [Hardware Platforms](../../00_overview/hardware_platforms.md#classic-amigas-with-powerpc-cards), and the 603e and 604e stand beside the other processors in [Cores Compared](../../17_powerpc/cores_compared.md).

---

## Kinds of Memory

On the X5000 all memory is equal. A Classic Amiga has four kinds, which differ in speed and in who can reach them:

| Memory | Where it is | Who can reach it |
|---|---|---|
| **Accelerator RAM** | beside the processor, 32 bits wide on the BlizzardPPC, 64 bits on the CyberStormPPC | PowerPC |
| **Mainboard fast RAM** | on the mainboard | PowerPC over the mainboard bus |
| **Zorro III RAM** | on an expansion board | PowerPC over Zorro |
| **Chip RAM**, up to 2 MB | on the mainboard, beside the custom chips | custom chips and PowerPC |

The accelerator RAM is the fast one. Chip RAM is slow for the processor for two reasons: the bus, and the missing cache, because it is mapped without one. What the system does with each kind, and why a large Zorro memory board does not raise the amount of free memory, is told in [Memory After the Start](../../02_boot/classic_start_and_memory.md#memory-after-the-start).[^classes]

---

## Custom Chips and CIAs

The registers of the custom chips and the CIAs are at their old addresses, 0xDFF000 and 0xBFE001/0xBFD000. The custom chips read and write chip RAM only: this holds for the sound chip Paula, the blitter, the display and the floppy controller. The kernel describes the Amiga 1200, 4000 and 4000T as machines with the AGA chip set and the Amiga 3000 as one with ECS.[^chips]

How a program asks for the chips and uses them is in [Programming a Classic Amiga](../../14_driver_development/machine_classic.md#example-asking-about-the-machine).

---

## Buses and Slots

Everything outside the accelerator board is far away, and how far depends on the bus.

| Bus | Reached through | Publisher's statement of 2014 |
|---|---|---|
| On-board IDE | mainboard bus | PIO (programmed I/O) mode 0 |
| Zorro III | mainboard bus | – |
| Mediator, Prometheus | Zorro III, or the slot of the A1200 | about 8 to 10 MB/s, limited by Zorro III |
| G-REX 1200 | local connector of the BlizzardPPC | up to 25 MB/s |
| G-REX 4000 | local connector of the CyberStormPPC | 40 to 50 MB/s "in theory" |

*Speeds are claims of the publisher's FAQ, not measurements. For comparison: the slots of the X5000 are described in [PCI Express on the X5000](../x5000/pcie.md).*[^buses]

A 1024 × 768 picture with 32 bits has 3 MB. At 10 MB/s, sending it once takes 0.3 seconds by simple division, so a program that redraws a full screen from main memory reaches about three frames per second. Everything that keeps pixels on the graphics card is therefore worth much more here than on a modern machine.

### PCI Through a Bus Board

A Classic Amiga has no PCI slots of its own; a *bus board* adds them. The Mediator and the Prometheus are attached to Zorro III, or in an Amiga 1200 to its own slot; the G-REX 1200 and 4000 plug into the local connector of the accelerator and so avoid the slow path. The kernel also knows a bus board named Firestorm.

Behind the Mediator of the Amiga 1200 only a part of the PCI space is visible at once, through a window whose position is written to the bus board. All cards behind a Mediator, a Prometheus or a Firestorm share one interrupt line.[^pci] How the kernel moves the window, what the shared line means for a driver, and how far the G-REX is supported is in [PCI Bus Boards](../../14_driver_development/machine_classic.md#pci-bus-boards).

---

## Interrupts

The six interrupt levels of the 68000 are still in use. The custom chips collect the sources, a register of the accelerator board, 0xF60030, holds the current level, and the PowerPC gets one external interrupt. The source is then read from the chip registers INTENAR and INTREQR.[^irq]

| Sources of the custom chips | |
|---|---|
| Ports | serial port, disk, `PORTS` (the CIA-A, Zorro boards and PCI bus boards), `EXTER` |
| Display | copper, vertical blank, blitter |
| Sound | four audio channels |
| Software | soft interrupt |

The way from there to a server of a program or driver is in [Interrupts: Custom Chip Sources and 68k Servers](../../14_driver_development/machine_classic.md#interrupts-custom-chip-sources-and-68k-servers).

---

## Which Parts Work Under AmigaOS 4

The table follows the drivers on the Final Edition disc; it lists what is on the disc, not what was tested. The driver files are named in [Drivers on the Final Edition Disc](../../14_driver_development/machine_classic.md#drivers-on-the-final-edition-disc).[^drivers]

| Part | Driver |
|---|---|
| 68040 or 68060 | not used: held in reset |
| Mainboard fast RAM | idle [by default](../../02_boot/classic_start_and_memory.md#mainboard-memory-is-idle-by-default) |
| Custom chips: display, Paula, floppy | yes |
| Serial and parallel port | yes |
| On-board IDE of the Amiga 1200, 4000, 4000T | yes |
| PCMCIA slot of the Amiga 1200 | yes |
| SCSI of the CyberStormPPC | yes |
| SCSI of the BlizzardPPC, on-board SCSI of the Amiga 4000T, Fastlane Z3 | no |
| On-board SCSI of the Amiga 3000 | no driver on the disc |
| CyberVision PPC, BlizzardVision PPC, Zorro graphics cards | yes |
| PCI cards behind a bus board | graphics, SATA and IDE, sound with the ESS Solo-1 |
| USB | one host driver, for a controller on the clock port |

---

## Registers of the Accelerator Boards

The boards have byte registers at 0xF60000. Neither the SDK nor the OS documentation describes them; the names below are those of the NetBSD port for these boards. The highest bit of the written byte says whether the other bits are set or cleared.[^registers]

| Address | Name | Use by AmigaOS 4 |
|---|---|---|
| 0xF60000 | RESET | the kernel writes 0x08: 68k into reset. BootLoader writes 0x04: Amiga reset |
| 0xF60012, 0xF60013 | – (0x13 is `BPPC_MAGIC`) | BlizzardPPC only: BootLoader writes 0 to 0xF60013 before it copies the ROM and 0 to 0xF60012 afterwards |
| 0xF60018, 0xF60020 | SHADOW, LOCK | shadow ROM, protected by a sequence of writes; for the copy itself on the CyberStormPPC |
| 0xF60028 | INT | interrupt enable of the board |
| 0xF60030 | IPL_EMU | current interrupt level |
| 0xF60038 | INT_LVL | which levels reach the PowerPC |

The bits of the three interrupt registers are defined in the NetBSD header [p5reg.h](https://github.com/NetBSD/src/blob/trunk/sys/arch/amigappc/amigappc/p5reg.h) (`P5_INT_*`, `P5_IPL_EMU_*`, `P5_INT_LVL_*`), the only public description. The values that BootLoader and the kernel write there were not noted down; that the kernel reads the level from 0xF60030 at every interrupt is shown in [Programming a Classic Amiga](../../14_driver_development/machine_classic.md#interrupts-custom-chip-sources-and-68k-servers).

---

## Address Map of the Running System

In the running system, real memory, virtual ranges and registers lie mixed in one address space. The virtual ranges have no memory of their own, and the Zorro board appears twice:

<img src="assets/classic_address_map.svg" width="960" alt="Vertical address map from 0x00000000 to 0xC0000000: chip RAM, registers, mainboard and accelerator RAM, two virtual ranges backed by accelerator RAM, the Zorro III board at 0x40000000 and again at 0x80000000, kernel heap">

*The space from chip RAM at the bottom to the kernel heap at the top, on the emulated Amiga 4000 with exec 53.70. The exact ranges and their attributes follow in the table.*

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
| 0x80000000–0x8FFFFFFF | the Zorro III board again, for the [RAM pager](../../02_boot/classic_start_and_memory.md#slow-memory-as-swap-space) | 0x81: read and write, write-through cache |
| 0xC0000000–0xC7FFFFFF | kernel heap | supervisor |

The copy of the ROM is in the top 512 KB of the accelerator memory, at 0x0FF80000, as BootLoader reports with its option `VERBOSE`.

### Limits of the Address Space

The 32-bit address space has to hold the accelerator memory, Zorro III space from 0x40000000 to 0x7FFFFFFF, the PCI window of a bus board, and all virtual areas of the system. The publisher's FAQ warns that a graphics card with 256 MB behind a Mediator together with large Zorro memory boards can exhaust the space, and advises smaller windows. The X5000 solves the same problem in another way: devices are at physical addresses above 4 GiB and only windows are visible, see [Address Map](../x5000/address_map.md).[^space]

---

## Compared with Other Machines

| | Classic Amiga with a PowerPC card | Pegasos II | AmigaOne X5000 |
|---|---|---|---|
| Processor | 603e or 604e, 150 to 240 MHz | G3 at 600 MHz or G4 at 1.0 GHz | P5020 or P5040 at 2.0 or 2.2 GHz |
| Second processor | 68040 or 68060, held in reset | none | more cores of the same kind, not used |
| Design | card in an older computer | two bridge chips | system-on-chip |
| Custom chips | yes | no | no |
| Kinds of memory | four, with different speed | one | one |
| Expansion | Zorro, PCI through a bus board | PCI, AGP slot | PCI Express, PCI |
| On-board storage | IDE, SCSI, floppy | IDE with DMA | SATA |
| Firmware | Kickstart 3.x ROM on the 68k | Open Firmware | U-Boot |

*Sources in one footnote.*[^compared] The strength of the Classic machine is that everything Amiga is really there: old Zorro boards, Paula, the copper. Its limits are the memory next to the processor and the slow way to everything else. The use of the machine by AmigaOS 3.x with PowerUP or WarpOS is compared in [Classic Amiga: Start and Memory](../../02_boot/classic_start_and_memory.md#compared-with-other-systems), and [Classic and Native](../../00_overview/classic_and_native.md) goes through the system part by part.

---

## What Is Not Known

- **Speed and electrical details.** The emulator has its own bus model, so what depends on electrical details, on the caches or on the second processor was not tested.
- **The BlizzardPPC**, the A1200 and the A3000: read from code only.
- **The speed of the buses.** The figures above are statements of the publisher; no bus was measured on a real board.
- **PCI, USB and other graphics chips.** The emulated machine has none of them. What is said about them comes from code and documents.
- **Why the 68k cannot be used as a helper** is not stated by the publisher. That the kernel holds it in reset is a finding; that a shared bus makes cooperation expensive is only a plausible reason.

---

## References

- FE disc for Classic (53.71): Kickstart modules, Kicklayouts, Classic FAQ 3.4
- FE Update 1 archive: `BootLoader` 53.2
- Kernels for Classic 52.15, 53.16 (with symbols), 53.70, 53.89, 54.57: disassembly
- SDK 54.25: `expansion/expansion.h`, `expansion/configregs.h`
- NetBSD: [p5reg.h](https://github.com/NetBSD/src/blob/trunk/sys/arch/amigappc/amigappc/p5reg.h), names of the board registers
- Linux 2.6.16: [amigappc.h](https://github.com/torvalds/linux/blob/v2.6.16/include/asm-ppc/amigappc.h), the same registers
- Wikipedia: [PowerUP](https://en.wikipedia.org/wiki/PowerUP_(accelerator)), [PowerPC 600](https://en.wikipedia.org/wiki/PowerPC_600)
- phase5: [announcement of the CyberStorm PPC](https://www.cucug.org/amiga/aminews/1997/970302-phase5.html); Amiga Hardware Database: [Blizzard PPC](http://amiga.resource.cx/exp/blizzardppc), [CyberVision PPC](https://amiga.resource.cx/exp/cybervisionppc)

## See Also

- [Classic Amiga: Start and Memory](../../02_boot/classic_start_and_memory.md): from the 68k to the PowerPC, swap on slow memory, memory options
- [Programming a Classic Amiga](../../14_driver_development/machine_classic.md): chip memory, interrupts, drivers
- [Classic and Native](../../00_overview/classic_and_native.md): the comparison by subsystem
- [Hardware Platforms](../../00_overview/hardware_platforms.md): all machines side by side
- [AmigaOne X5000](../x5000/amigaone_x5000.md): the contrast, a machine designed for PowerPC
- [Memory Management Unit](../../17_powerpc/mmu.md): the hash table of these processors
- [Cores Compared](../../17_powerpc/cores_compared.md): 603e and 604e beside the other cores

[^emu]: Amiga 4000 with CyberStormPPC, 604e and AGA chips, running the unpacked, not installed, files of the FE disc for Classic with the debug kernel 53.70, and with the kernels 53.89 and 54.57 where named. "The running system" means this machine. Functions of the kernel were read mostly in 53.16, which has symbols.
[^phase5]: phase5's [announcement](https://www.cucug.org/amiga/aminews/1997/970302-phase5.html), [Amiga Report 5.08](https://bigbookofamigahardware.com/amigareport/www.amigareport.com/ar508/news29.html), Amiga Hardware Database on the [Blizzard PPC](http://amiga.resource.cx/exp/blizzardppc) and the [CyberVision PPC](https://amiga.resource.cx/exp/cybervisionppc), [Wikipedia: PowerUP](https://en.wikipedia.org/wiki/PowerUP_(accelerator)).
[^glance]: Maker and dates: the footnote above. Clocks, releases and the 128 MB: the sources listed in [Hardware Platforms](../../00_overview/hardware_platforms.md#classic-amigas-with-powerpc-cards). Caches: [PowerPC 600](https://en.wikipedia.org/wiki/PowerPC_600). Memory of the BlizzardPPC: Classic FAQ 3.4 on the FE disc. Storage and slots: drivers and FAQ on the same disc. Machine types: `expansion/expansion.h`.
[^boards]: Computer, processor and memory width: [PowerUP](https://en.wikipedia.org/wiki/PowerUP_(accelerator)). Caches: [PowerPC 600](https://en.wikipedia.org/wiki/PowerPC_600). Addresses and names: BootLoader 53.2, kernels 53.16 and 53.70. Machine types: `expansion/expansion.h`. SCSI: drivers on the FE disc and Classic FAQ. Local connector: the same FAQ for the G-REX; for the two graphics boards our conclusion, because their detection crashes on a G-REX in the same place (option `IgnoreCVPPC` in `BootLoader.doc`).
[^classes]: Four kinds: kernels 53.16, 53.89 and 54.57. Width: [PowerUP](https://en.wikipedia.org/wiki/PowerUP_(accelerator)). Chip RAM without a cache: `exec.doc/AllocMem` and the mapping in the running system.
[^chips]: Addresses: SDK 54.25, `hardware/custom.h` and `hardware/cia.h`; a native program read both ranges in the running system. Memory of the chips: `exec.doc/AllocMem`. Chip sets: feature strings in the kernels 53.70 and 54.57.
[^buses]: Classic FAQ of 2014 on the FE disc, also for the G-REX.
[^pci]: Window of the Mediator: `Med1200_DataFault` in kernel 53.16; the area is also in 54.57. The interrupt constant comes from 53.16.
[^irq]: `HAL_GetIRQ`, `HAL_InterruptHandler` and `HAL_InvokeVector` in kernel 53.16. That the CIA-A is on `PORTS` follows from the server of `ciaa.resource`, which was listed in the running system.
[^drivers]: File formats and version strings of the FE disc; what has no driver: Classic FAQ 3.4 on the disc.
[^registers]: Names from [p5reg.h](https://github.com/NetBSD/src/blob/trunk/sys/arch/amigappc/amigappc/p5reg.h), accesses from the disassembly.
[^map]: Read in the running system with exec 53.70.
[^space]: Zorro III range from `expansion/configregs.h`, warning from the Classic FAQ.
[^compared]: Classic: the sections above. Processors, slots and firmware of the others: [Hardware Platforms](../../00_overview/hardware_platforms.md), [Pegasos II](../pegasos2/pegasos2.md) and [AmigaOne X5000](../x5000/amigaone_x5000.md), each with its sources. Storage: [Classic and Native](../../00_overview/classic_and_native.md#storage).
