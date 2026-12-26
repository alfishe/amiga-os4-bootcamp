[← Home](../../README.md) · [Hardware](../README.md) · [AmigaOne X5000](README.md)

# AmigaOne X5000 — The Machine, Its Board, Chips, Buses and Clocks

<!-- type: machine -->

> **Applies to**: AmigaOne X5000/20 (P5020) and X5000/40 (P5040), board "Cyrus". Statements about AmigaOS: 4.1 FE, kernel 53.89 on the X5000/20, unless another version is named

## Overview

The AmigaOne X5000 is a desktop computer built for AmigaOS 4, from A-EON Technology. The board was designed by Varisys and has the code name Cyrus. The computer has a 64-bit PowerPC processor with 2 GHz or more, standard DDR3 memory, SATA disks, USB 2.0, and slots for PCI Express and PCI cards. It is the successor of the [AmigaOne X1000](../x1000/amigaone_x1000.md). The sale of the first model, the X5000/20, was announced in October 2016.[^maker]

Almost everything on this board is inside one chip, the Freescale P5020 **system-on-chip** (SoC): two processor cores, the memory controllers, SATA, USB, Ethernet, serial ports and PCI Express. The board adds connectors, a PCI Express switch, a clock chip, some EEPROMs and a micro SD card that serves as ROM. There is no south bridge and no super I/O chip as on a PC, and also no audio chip and no video output; sound and picture come from cards.

For AmigaOS this is a break with the earlier AmigaOne machines and the Pegasos II, where most devices sat on PCI. Only the small Sam440ep and Sam460ex boards were built around a [system-on-chip](../../00_overview/hardware_platforms.md#sam440ep-and-sam460ex) before. The devices of such a chip lie at fixed addresses, and no PCI scan finds them.[^fixed]

AmigaOS uses only what somebody wrote a driver for. A good part of this chip, the second core included, [has no user](#unused-hardware).

This article describes the hardware. Which driver serves which part, how a program finds a device, and what a driver must know are in [Programming the AmigaOne X5000](../../14_driver_development/machine_x5000.md). The processor core has an article of its own, [PowerPC for AmigaOS 4](../../17_powerpc/powerpc_for_os4.md). For the other machines see [Hardware Platforms](../../00_overview/hardware_platforms.md).

---

## At a Glance

| Property | AmigaOne X5000 |
|---|---|
| Processor | X5000/20: Freescale P5020, 2.0 GHz; X5000/40: P5040, 2.2 GHz; 64-bit, big-endian |
| Cores | e5500; 2 in the P5020, 4 in the P5040; kernel 53.89 uses one |
| Caches | per core 32 KB for instructions, 32 KB for data and 512 KB level 2; 2 MB platform cache (level 3), shared; lines of 64 bytes |
| Floating point, vectors | FPU; no AltiVec unit |
| Memory | 2 slots for DDR3 modules; the memory controllers address up to 64 GB, AmigaOS programs share 1.75 GiB of address space |
| Graphics | none on the board; a card in the PCI Express x16 slot |
| Storage | 2 SATA ports; the micro SD card holds the firmware and is not a disk |
| USB | 8 ports USB 2.0: 6 at the back, 2 on a header |
| Network | gigabit Ethernet; the driver is a part of Enhancer Software, not of AmigaOS |
| Audio | none on the board; a card |
| Slots | PCI Express x16, x4 and three x1 (one of them doubles as the Xorro slot), 2 PCI (32 bit, 33 MHz) |
| Serial | 1 RS-232 port at the back |
| Extra processor | "Xena", an XMOS microcontroller |
| Firmware | U-Boot on a micro SD card |
| Maker | A-EON Technology; board designed by Varisys |
| Dates | sale of the X5000/20 announced in October 2016; earliest sign of an X5000/40 at dealers in June 2022 |
| AmigaOS | 4.1 Final Edition on a disc of its own (pre-release of 30 November 2016), Updates 2 and 3; machine type 9 (X5000/20) or 10 (X5000/40) |

The slots are counted in two ways, see [Buses and Slots](#buses-and-slots).[^glance]

---

## What Is on the Board

```mermaid
flowchart LR
    subgraph SOC["P5020 SoC, registers at 0xFE000000"]
        CORE["2 x e5500, 2 GHz<br/>interrupt controller"]
        PEX1["PCIe 1"]
        PEX2["PCIe 2"]
        STO["2 x SATA, SD"]
        IO["2 x USB 2.0<br/>4 x UART, GPIO"]
        I2C["4 x I2C"]
        FMAN["Frame Manager"]
    end
    MEM["2 x DDR3 DIMM"] --- CORE
    PEX1 --- X16["x16 slot: graphics"]
    PEX2 --- SW["PCIe switch"]
    SW --- PEXS["other PCIe slots"]
    SW --- BR["PCIe-to-PCI bridge<br/>2 PCI slots"]
    I2C --- RTC["clock chip, EEPROMs"]
    FMAN --- PHY["2 Ethernet PHYs"]
    STO --- DISK["2 SATA ports<br/>micro SD: firmware"]
```

*The chip carries nearly everything; the board adds the switch, the bridge, transceivers and connectors.*

### The Two Models

| Property | X5000/20 | X5000/40 |
|---|---|---|
| SoC | P5020, 2 cores, 2.0 GHz | P5040, 4 cores, 2.2 GHz |
| Level 2 cache per core | 512 KiB | 512 KiB, see [Cores Compared](../../17_powerpc/cores_compared.md) |
| Memory | 2 DDR3 DIMMs, 1333 MHz or faster | 2 DDR3 DIMMs, 1600 MHz or faster |
| Frame Managers | 1 | 2 |
| Machine type | 9 | 10 |

### Memory

The memory controllers can address up to 64 GB. What AmigaOS makes of it is another matter: programs share 1.75 GiB of address space; see [Virtual Memory and the Pager](../../03_exec/virtual_memory_pager.md).[^board]

### Board Revisions

The code name of the board is Cyrus, and the firmware still calls it that. Revision 1.0 was micro-ATX, in early 2012; 2.0 went to ATX in early 2013; 2.1 was for the beta testers, 2014 to 2015; and 2.2, produced in 2015, is the one for customers. The start of sales was announced in October 2016, see [Hardware Platforms](../../00_overview/hardware_platforms.md#amigaone-x5000).[^board]

---

## Buses and Slots

The back panel has one RS-232 port, one gigabit Ethernet port and six USB 2.0 ports. Inside are two SATA ports, a header for two more USB ports, and the slots: PCI Express x16, x4, three x1, and two 32-bit PCI slots with 33 MHz. One of the x1 connectors doubles as the Xorro slot for the Xena processor. The page of Hyperion counts two x1 slots plus Xorro, which is the same hardware counted differently.[^slots]

The x16 slot is privileged. A listing from Linux on a real X5000/20 shows how the slots are connected:

```mermaid
flowchart LR
    C1["Controller 1<br/>root port 0:0.0"] --> G["1:0.0<br/>graphics card"]
    C2["Controller 2<br/>root port 2:0.0"] --> U["3:0.0<br/>switch, IDT 111D:8092"]
    U --> P1["4:1.0"]
    U --> P3["4:3.0"]
    U --> P4["4:2.0, 4:8.0, 4:10.0<br/>nothing attached"]
    P1 --> B["5:0.0 bridge<br/>Pericom 12D8:E111"]
    B --> S["2 PCI slots"]
    P3 --> E["8:0.0<br/>USB 3 card"]
```

*Numbers as Linux prints them (bus:device.function, hexadecimal). The listing does not say which switch port belongs to which printed slot name.*[^lspci]

We read two things from it. The graphics card in the x16 slot has a controller for itself, while all other cards share controller 2, its bandwidth, and its four interrupt lines. And a PCI card sits behind the root port, two levels of the switch and the PCI bridge. What follows from this for a driver is in [Programming the AmigaOne X5000](../../14_driver_development/machine_x5000.md#a-card-sits-behind-several-bridges).

The emulated board has no switch: cards sit directly behind the root ports, and bus numbers seen there do not apply to the board.

---

## The Blocks of the Chip

All devices of the SoC share a 16 MiB window, the Configuration, Control and Status Registers (CCSR). It lies at effective address 0xFE000000, and the offsets in the table are relative to it. "Under AmigaOS" says whether kernel 53.89 or a driver uses the block. "No user found" means that no access was found in the disassembled kernels and drivers of the examined system. The table with drivers, interrupt numbers and versions is in [Programming the AmigaOne X5000](../../14_driver_development/machine_x5000.md#which-driver-serves-which-block).[^blocks]

| Block | Offset | What it is | Under AmigaOS |
|---|---|---|---|
| Interrupt controller (MPIC) | 0x040000 | OpenPIC of Freescale | works |
| UART 1 to 4 (DUART 1, 2) | 0x11C500, 0x11D500 | 16550-class serial ports | UART 1 and 3 work; no user found for the second port of each pair |
| I²C 1 to 4 | 0x118000 to 0x119100 | Freescale I²C controllers | works |
| SD card controller | 0x114000 | Freescale eSDHC | works, for firmware variables only |
| GPIO | 0x130000 | 32 pins | works: reset, power off, disk LED |
| USB 2.0, two controllers | 0x210000, 0x211000 | EHCI with Freescale additions | works |
| SATA, two controllers | 0x220000, 0x221000 | Freescale SATA, **not AHCI**; one port each | works |
| PCI Express 1, 2 | 0x200000, 0x201000 | Freescale root complexes | works |
| PCI Express 3, 4 | 0x202000, 0x203000 | the same | no user found |
| Frame Manager | 0x400000; the second one of the P5040 at 0x500000 | Ethernet controllers (dTSEC); needs microcode that the firmware loads | works, with a driver that is not a part of AmigaOS |
| Level 3 cache (CPC) | 0x010000 | platform cache | set up by the firmware |
| Memory controllers | 0x008000, 0x009000 | DDR3 | set up by the firmware |
| Local bus | 0x124000 | parallel bus with chip selects | no user found; device behind it unknown |
| DMA engines 1, 2 | 0x100300, 0x101300 | copy memory without the processor | from kernel 54.30 on, see [below](#unused-hardware) |
| SPI | 0x110000 | serial bus | no user found |
| Crypto engine (SEC 4.2), pattern matcher, RAID engine | various | accelerators | no user found |
| Queue and Buffer Managers | portals | packet queues for the Frame Manager | no user found |

What kind of device each block is, is our reading of the register accesses in the drivers and of the Linux drivers for the same chip. It was not checked against the P5020 reference manual, which is not freely available.[^models]

### Address Map and Byte Order

Seen from the outside, main memory starts at physical address 0, and the devices lie above 4 GiB: the PCI Express memory windows from 0xC_00000000, the register window at 0xF_FE000000. [Address Map](address_map.md) has the complete physical and effective maps and the register offsets.

Byte order differs from block to block. The interrupt controller, GPIO and Ethernet registers are big-endian. The SATA registers are little-endian. UART and I²C have byte registers, so the question does not arise. Registers of PCI cards are little-endian; see [PCI Express](pcie.md).[^order]

### Interrupt Wiring

All blocks signal to the interrupt controller inside the chip. PCI Express cards use four lines per controller. From the board comes at least the power button, on external interrupt 4. [Interrupts and Timers](interrupts_and_timers.md) lists the numbers.

---

## Devices on the Board

Outside the chip there is little: a clock, two Ethernet transceivers, the SD card, a button and a few LEDs.[^blocks]

| Device | Connected to | Under AmigaOS |
|---|---|---|
| Clock chip MCP7941x | I²C bus 3, address 0x6F | works |
| EEPROMs with board ID and MAC addresses | I²C buses 0 and 3 | no user found; the firmware reads them |
| Memory module data (SPD, Serial Presence Detect) | I²C bus 1 | no user found; firmware only |
| Two Ethernet transceivers (PHYs, Micrel KSZ90x1) | management bus, addresses 3 and 7 | work, with a driver that is not a part of AmigaOS |
| micro SD card | SD controller | firmware variables only |
| Power button | external interrupt 4 | works |
| Reset and power-off lines | GPIO 2 and 3 | work |
| Disk LED | GPIO 5 | works |
| Status LEDs, temperature warning LED | board logic (CPLD, a programmable logic chip) | no user found |
| Temperature and fan sensors | not known | no user found |
| Xena (XMOS microcontroller) | not known; the SDK names a local-bus mode | see [Unused Hardware](#unused-hardware) |

The I²C buses are numbered 0 to 3 here, as AmigaOS does; the table of the chip's blocks counts the same controllers from 1 to 4.

That interrupt 4 is the power button is our conclusion. The kernel's handler for it powers the machine off, and the event is called "power button" in the emulator model; no schematic was available.

### The SD Card

The card is the ROM of the machine and has no file system. Firmware, its variables and the first boot stage lie at fixed block numbers. AmigaOS uses it only for the variables. The card does not appear as a disk.[^firmware]

---

## Clocks

```mermaid
flowchart LR
    S["System clock<br/>133 MHz"] --> P["Platform clock<br/>800 MHz"]
    S --> C["Cores<br/>2.0 GHz"]
    P --> T["/ 32: time base<br/>25 MHz"]
    P --> D["/ 2: UART, SD<br/>400 MHz"]
    P --> L["/ 16: local bus<br/>50 MHz"]
```

The firmware sets the multipliers from a configuration word on the SD card. The kernel does not measure anything. It takes the platform clock from the data that the firmware passes on and divides it. The boot log shows both steps: `U-Boot bus frequency reported as 800000000`, `Timebase clock select is Platform clock/32`. The system clock of the X5000/40 is 100 MHz.[^clocks]

A wrong value from the firmware would make every timer of the system wrong by the same factor. See [Interrupts and Timers](interrupts_and_timers.md).

---

## Reset and Power Off

Three pins of the chip's GPIO block lead to the board logic and to the disk LED. **Pin 0 is the most significant bit**, as in the chip manual and in the firmware, so pin *n* has the mask `0x80000000 >> n`.

| Function | Pin | Mask | Active level |
|---|---|---|---|
| Reset | 2 | 0x20000000 | 0 |
| Power off | 3 | 0x10000000 | 0 |
| Disk LED | 5 | 0x04000000 | 1 |

When the reset line goes to its active level, the board logic resets the machine; power off works the same way. The power button does not cut the power itself: it raises external interrupt 4, and the kernel then pulls the power-off line. All three pins share one data register, so a careless write to it can reset the machine. The order of the register writes is in [Programming the AmigaOne X5000](../../14_driver_development/machine_x5000.md#reset-power-off-and-the-disk-led).[^gpiobits]

---

## Compared with Other Machines

| | X5000 | AmigaOne XE, SE, Micro-A1 and Pegasos II | Classic Amiga[^compmachines] |
|---|---|---|---|
| Disk, USB, network on the board | inside the SoC, at fixed addresses | mostly on PCI | custom chips, CIAs, Zorro boards |
| Sound and graphics | cards | sound partly on board, graphics card | custom chips |
| Firmware | U-Boot on an SD card | U-Boot or Open Firmware | Kickstart ROM |

The direct predecessor is compared point by point in [AmigaOne X1000](../x1000/amigaone_x1000.md#compared-with-the-x5000).

If you come from a Classic Amiga:

| Expectation[^complinux] | On the X5000 |
|---|---|
| Custom chips, CIAs, chip memory | none. [Porting map](../../00_overview/os4_for_3x_programmers.md) |
| Zorro and AutoConfig | none; PCI through expansion.library |
| Kickstart in ROM | firmware on SD, Kickstart modules on disk. [Boot Overview](../../02_boot/boot_overview.md) |

---

## Unused Hardware

<img src="assets/p5020_block_users.svg" width="960" alt="The blocks of the P5020 as tiles: the kernel uses core 0, the interrupt controller and PCI Express 1 and 2; drivers use SATA, USB, Ethernet, UART, I2C, GPIO and the SD controller; memory and level 3 cache are left to the firmware; core 1, PCI Express 3 and 4, DMA, SPI, local bus and the accelerators have no user">

*Every tile is a block of the P5020, sorted by who uses it under kernel 53.89. Not to scale, and not the layout of the chip.*

**The second core.** Kernel 53.89 runs on one core. See [Tasks and Scheduling](../../03_exec/tasks_and_scheduling.md).

**PCI Express 3 and 4, SPI, the local bus and the accelerators.** No user was found in kernel 53.89 and its drivers. The Ethernet driver works without the Queue and Buffer Managers.

**Xena.** The microcontroller is on the board, but in the examined system even the resource that shares out its wires was not loaded. Programs for the chip need tools of their own, which were not examined. See [Xena and the DMA Engines](../../14_driver_development/machine_x5000.md#xena-and-the-dma-engines).[^xena]

**DMA engines.** Kernel 53.89 does not use them. The kernels of FE Update 2 and FE Update 3 contain a resource for them, and graphics.library uses it from 54.256 on.[^dma]

---

## What Is Not Known

- What is connected to the two chip selects of the local bus, for which the firmware opens windows. The board logic that drives the status LEDs is one candidate; no access by AmigaOS was seen.
- Which USB connector belongs to which of the two controllers.
- The purpose of GPIO 4 and 29, which the firmware sets as outputs.
- Whether the kernels of Update 3 serve more of the blocks that 53.89 ignores than the [DMA engines](#unused-hardware).

---

## References

- [wiki.amiga.org: X5000, archived copy](https://web.archive.org/web/20261013145933/https://wiki.amiga.org/index.php?title=X5000): connectors, revisions, LEDs, SD card
- [amigaos.net: AmigaOne X5000](https://www.amigaos.net/hardware/133/amigaone-x5000)
- [minQEMU](https://github.com/derfsss/minQEMU), `docs/lspci-real-x5000-vvv.txt`: PCI listing of a real X5000/20
- x5000-emu, `docs/x5000-peripherals.md`, `docs/x5000-machine.md`, `docs/os4-pcie.md`
- Freescale, *P5020 QorIQ Integrated Processor* data sheet
- SDK 54.25: `expansion/expansion.h`; autodocs `expansion.doc`, `fsldmares.doc`, `xenares.doc`

## See Also

- [Programming the AmigaOne X5000](../../14_driver_development/machine_x5000.md): the driver of each device, finding a device, what the firmware leaves behind
- [PowerPC for AmigaOS 4](../../17_powerpc/powerpc_for_os4.md): the e5500 core
- [Address Map](address_map.md): where everything lies
- [What AmigaOS 4 Expects of the Hardware](../../02_boot/what_the_system_needs.md): what the boot touches in each block, and what happens when a block is missing
- [Interrupts and Timers](interrupts_and_timers.md): the interrupt numbers of the tables
- [Hardware Platforms](../../00_overview/hardware_platforms.md): the other AmigaOS 4 machines
- [AmigaOne X1000](../x1000/amigaone_x1000.md), [Sam460ex](../sam460ex/sam460ex.md), [Pegasos II](../pegasos2/pegasos2.md): the same view of three other boards

[^maker]: Maker, the board designer (given as Ultra Varisys) and the relation to the X1000: [amigaos.net](https://www.amigaos.net/hardware/133/amigaone-x5000). Date of sale: [Hardware Platforms](../../00_overview/hardware_platforms.md#amigaone-x5000), from a report on AmiWest 2016.
[^fixed]: Disassembly of kernel and drivers; x5000-emu, `docs/x5000-peripherals.md` §1.2.
[^glance]: Processor clocks, memory and connectors: the sections below and their footnotes. Maker, slots, USB and Xena: [amigaos.net](https://www.amigaos.net/hardware/133/amigaone-x5000). Caches: [Cores Compared](../../17_powerpc/cores_compared.md). Vector unit: [Floating Point and Vectors](../../17_powerpc/floating_point_and_vectors.md). Dates and machine types: [Hardware Platforms](../../00_overview/hardware_platforms.md#amigaone-x5000). Releases: [Release Matrix](../../16_updates/release_matrix.md).
[^board]: Cores, clocks, memory and board revisions from the [X5000 page of wiki.amiga.org](https://web.archive.org/web/20261013145933/https://wiki.amiga.org/index.php?title=X5000). Level 2 cache of the P5020 from its data sheet, confirmed in the running system; Frame Managers from x5000-emu, `docs/x5000-peripherals.md` §10; machine types from `expansion/expansion.h`.
[^order]: x5000-emu, `docs/x5000-peripherals.md` §3.2, §4.2 and §9.2. The read from user mode was tried on the emulated X5000.
[^blocks]: Disassembly of kernel 53.89 and the drivers named; x5000-emu, `docs/x5000-peripherals.md` §1.3 and §3 to §13. The LEDs and their board logic are described on wiki.amiga.org.
[^slots]: [wiki.amiga.org](https://web.archive.org/web/20261013145933/https://wiki.amiga.org/index.php?title=X5000) and [amigaos.net](https://www.amigaos.net/hardware/133/amigaone-x5000).
[^lspci]: `docs/lspci-real-x5000-vvv.txt` in [minQEMU](https://github.com/derfsss/minQEMU), made with `lspci`.
[^clocks]: Boot log of the emulated X5000. The clock of the X5000/40 comes from the U-Boot board file, cited in x5000-emu, `docs/x5000-peripherals.md`.
[^firmware]: x5000-emu, `docs/x5000-peripherals.md`. The use of the SD card is also described on wiki.amiga.org.
[^gpiobits]: Disassembly: reset in `kernel.debug` 53.89 at 0x010089D0 to 0x01008A14, power off at 0x0100BC5C to 0x0100BC74, LED in `p5020sata.device` 54.69 at 0x01015B34 to 0x01015B88. The active levels also follow from the Linux device tree of the P5040 board (`gpio-poweroff` and `gpio-restart` marked active low, LED active high). x5000-emu, `docs/x5000-peripherals.md` §6. On the emulated board `C:Reboot` and the power button were tried and reached these pins.
[^models]: Register accesses in the disassembled kernel 53.89 and drivers, compared with the Linux drivers named; x5000-emu, `docs/x5000-peripherals.md` §2 to §10. Clock of the UARTs: §3.3. Independent mode: §10.2.
[^xena]: `xenares.doc`; the missing hardware access from the disassembly of `xena.resource` 53.2.
[^dma]: Purpose and machines from `fsldmares.doc`, versions from the kernel files.
[^compmachines]: Classic Amiga: [Amiga Hardware Reference Manual](http://amigadev.elowar.com/read/ADCD_2.1/Hardware_Manual_guide/node0000.html) and `expansion.doc` of the [NDK 3.2](https://aminet.net/dev/misc/NDK3.2.lha). The other machines: [Hardware Platforms](../../00_overview/hardware_platforms.md).
[^complinux]: The chapters linked in the table and the footnotes above.
