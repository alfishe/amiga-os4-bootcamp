[← Home](../README.md) · [Hardware](README.md)

# AmigaOne X1000 — Board, Buses, South Bridge, Xena and the Driver of Each Device

<!-- type: concept -->

> **Applies to**: AmigaOne X1000 (board "Nemo", revision 2.1) with AmigaOS 4.1 Update 5 to Final Edition Update 3. Described from published sources: Linux sources, the device tree of the firmware, boot logs of owners, documents of the maker, the SDK. Nothing here was checked on hardware or in an emulator of ours

## Overview

The AmigaOne X1000 is a desktop computer built for AmigaOS 4, sold from January 2012. It has a PowerPC processor with two 64-bit cores at 1.8 GHz, DDR2 memory, SATA disks, USB 2.0, and slots for PCI Express and PCI cards. This article describes the board as an operating system sees it: which chips it has, which bus connects them, which AmigaOS driver serves each of them, and what is left without a driver. It is for people who write drivers, read boot logs, or want to know what they can expect from the machine.

The board is **half server chip, half PC**. The processor, a PA6T-1682M of P.A. Semi, is a system-on-chip (SoC): beside the two cores it holds the memory controllers, eight PCI Express ports, six Ethernet controllers, serial ports and an interrupt controller. Its I/O part is that of a chip for network and storage equipment: it has no SATA, no USB and no sound. The designers at Varisys added a chip from PC mainboards: the SB600 south bridge of ATI (AMD), with SATA, IDE, USB, audio and a PCI bridge. It hangs on one of the PCI Express ports.

For AmigaOS this was a mixed blessing. The south bridge half looks like the PCI machines that AmigaOS already knew, and its disk and USB ports worked from the first day. The server half was harder: the machine was delivered with **a network card and a sound card in its two PCI slots**, because the Ethernet port and the audio jacks on the board had no AmigaOS driver yet.[^cards]

The board also carries a part that no AmigaOS machine had before: "Xena", a microcontroller of XMOS with its own expansion slot, "Xorro". The processor core has articles of its own, [PowerPC for AmigaOS 4](powerpc_for_os4.md) and [Cores Compared](../17_powerpc/cores_compared.md). The history of the machine is in [Hardware Platforms](../00_overview/hardware_platforms.md#amigaone-x1000), its boot in [Boot by Machine](../02_boot/boot_by_machine.md#amigaone-x1000-cfe-starts-the-same-file). The AmigaOS side of the hand-over from firmware to loader and kernel, and the addresses and interrupt numbers that AmigaOS uses on this board, are not described anywhere we know; [What Is Not Known](#what-is-not-known) lists the gaps.

---

## At a Glance

| Property | AmigaOne X1000 |
|---|---|
| Processor | P.A. Semi PWRficient PA6T-1682M, 1.8 GHz, 64-bit, big-endian |
| Cores | 2; AmigaOS uses one |
| Caches | 64 KB for instructions and 64 KB for data per core, lines of 64 bytes; 2 MB level 2, shared |
| Floating point, vectors | FPU and an AltiVec-compatible vector unit (VMX) |
| Memory | 4 slots for DDR2-800 modules, 1.8 V; the hardware addresses up to 8 GB, AmigaOS 2 GB |
| Graphics | none on the board; a Radeon card in the PCI Express x16 slot |
| Storage | 4 SATA ports (3 Gbit/s), 1 IDE connector, 1 CompactFlash slot |
| USB | 10 ports USB 2.0: 8 at the back, 2 on a header |
| Network | 1 gigabit Ethernet port; no driver in AmigaOS, see [below](#ethernet-the-port-without-a-driver) |
| Audio | HD audio, 7.1 channels, S/PDIF; the driver came in 2013 and is not a part of AmigaOS |
| Slots | 2 PCI Express x16, 3 PCI Express x1 (one of them in line with Xorro), 1 Xorro, 2 PCI (32 bit, 33 MHz, 5 V) |
| Serial | 2 RS-232 ports on headers, 115200 baud |
| Extra processor | "Xena": XMOS XS1-L2, two cores of 500 MHz |
| Firmware | CFE (Common Firmware Environment) in a flash chip |
| Maker, year | A-EON Technology; board designed and built by Varisys; beta boards August 2011, customers from January 2012 |
| AmigaOS | 4.1 Update 5 (own disc), Update 6, Final Edition and its Updates 1 to 3; machine type 6 |

The slots are counted in two ways, and the year has two values; both are explained below and in [Hardware Platforms](../00_overview/hardware_platforms.md#amigaone-x1000).[^glance]

What sets this board apart from the other AmigaOS 4 machines:

- **AltiVec on a 64-bit, two-core processor.** No other machine has all three. Its successor, the X5000, has no vector unit at all, so code built with AltiVec runs here and on G4 machines and stops on an X5000.
- **A PC south bridge.** Four SATA ports, IDE, ten USB ports and sound are on the board, and all of them are PCI devices that a driver finds by vendor and device number.
- **The SoC shows its blocks as PCI devices, too.** Memory controllers, serial ports and Ethernet appear on PCI bus 0 with the vendor number of P.A. Semi.
- **Xena and Xorro.** A second, freely programmable processor with a slot of its own. The X5000 inherited the slot.
- **Limits.** AmigaOS uses one core and 2 GB of memory, the on-board Ethernet had no driver for most of the machine's life, the firmware boots only from two of the four SATA ports, and from kernel 54.30 on the system does not page to disk.
- **An orphan processor.** P.A. Semi was bought by Apple in 2008 and the chip was never developed further; see [Hardware Platforms](../00_overview/hardware_platforms.md#amigaone-x1000).

---

## What Is on the Board

Two diagrams show the board at bus level: first the processor chip and what is attached to it directly, then the south bridge. Device addresses are written as Linux prints them, `bus:device.function` in hexadecimal.

### The Processor Side

```mermaid
flowchart LR
    DIMM["4 DDR2 slots"] --- MC
    subgraph SOC["PA6T-1682M, all blocks on PCI bus 0"]
        MC["2 DDR2 controllers<br/>00:04.0, 00:05.0"]
        RP["8 PCI Express root ports<br/>00:10.0 to 00:10.3, 00:11.0 to 00:11.3"]
        ETH["4 gigabit MACs 00:14.0 to 00:14.3<br/>2 ten-gigabit MACs 00:15.0, 00:15.1"]
        LOW["3 SMBus 00:1c.0 to 00:1c.2<br/>2 UART 00:1d.0, 00:1d.1"]
        LB["Local bus and LPC, 00:1e.0"]
        IC["Interrupt controller (MPIC), GPIO"]
        CORE["2 PA6T cores, 1.8 GHz<br/>2 MB level 2 cache"]
    end
    RP --- GFX["x16 slot: graphics card<br/>behind 00:10.0, bus 1"]
    RP --- SB["SB600 south bridge<br/>behind 00:11.0, bus 5"]
    RP --- OTH["other PCI Express slots:<br/>port of each slot not documented"]
    ETH --- PHY["Ethernet transceiver (PHY) on 00:14.3,<br/>then the RJ45 port"]
    LOW --- SM["EEPROM 24LC128, sensor TMP423,<br/>2 serial headers"]
    LB --- LBD["CompactFlash slot, board logic (PLD),<br/>Xena, firmware flash"]
    IC --- INT["interrupt lines of the board:<br/>south bridge, PHY, CompactFlash, Xena"]
```

*The chip is its own PCI bus: every block is a device on bus 0. Only two of the eight root ports have a known load, the graphics slot and the south bridge.*

P.A. Semi presented the PA6T-1682M in 2006: two cores, one shared level 2 cache of 2 MB, two DDR2 controllers, and an I/O part with 24 serial lanes that can be divided among eight PCI Express ports, two 10-gigabit Ethernet ports (XAUI) and four gigabit ports (SGMII). Three SMBus controllers, two UARTs, GPIO pins and a "boot bus" complete it.[^soc]

Linux on a real X1000 finds exactly these blocks, and it finds them **as PCI devices**. Bus 0 does not exist as wires. It is the chip's way to present itself: each block has a vendor number (0x1959, P.A. Semi), a device number and a page of configuration space, and for most blocks this page *is* the register block. The Ethernet controller 00:14.3, for example, has its registers at 0xE00A3000, which is nothing else than its place in the configuration space at 0xE0000000.

| Device on bus 0 | ID 1959: | Block | Used on this board for |
|---|---|---|---|
| 00:00.0 | a001 | host bridge ("I/O bridge") | root of the PCI tree |
| 00:01.0 | a009 | level 2 cache | – |
| 00:03.0 | a00c | system and debug controller | not documented |
| 00:04.0, 00:05.0 | a00a | DDR2 memory controllers | two DIMM slots each, by the vendor's advice to put a pair of modules on both sides of the processor |
| 00:08.0, 00:09.0 | a000 | the two cores | – |
| 00:10.0 to 00:10.3, 00:11.0 to 00:11.3 | a002 | PCI Express root ports | graphics slot (00:10.0), south bridge (00:11.0); the others not documented |
| 00:14.0 to 00:14.3 | a005 | gigabit Ethernet | 00:14.3 is the port on the back |
| 00:15.0, 00:15.1 | a006 | 10-gigabit Ethernet | no connector known; Linux finds no address for it and leaves it alone |
| 00:1a.0 | a007 | DMA controller | data path of the Ethernet controllers under Linux; under AmigaOS it copies to the graphics card |
| 00:1b.0 | a00b | SERDES (the serial lanes) | – |
| 00:1c.0 to 00:1c.2 | a003 | SMBus controllers | EEPROM at address 0x57 and temperature sensor at 0x4C on the first one |
| 00:1d.0, 00:1d.1 | a004 | UARTs, 16550-compatible | headers "RS232 #0" and "RS232 #1" |
| 00:1e.0 | a008 | LPC and local bus interface | CompactFlash, board logic, Xena; the firmware flash lies in the window that the tree calls LPC, and the firmware calls it an SPI flash |

That the two memory controllers serve two slots each is our reading of the vendor's advice; no document says which slot belongs to which controller.[^bus0]

### The South Bridge Side

```mermaid
flowchart LR
    RP["Root port 00:11.0<br/>of the PA6T"] --- SB
    subgraph SB["SB600, PCI bus 5"]
        SATA["SATA controller 05:12.0"]
        USB["5 OHCI 05:13.0 to 05:13.4<br/>1 EHCI 05:13.5"]
        IDE["IDE controller 05:14.1"]
        HDA["HD audio 05:14.2"]
        P2P["PCI bridge 05:14.4"]
        MISC["SMBus 05:14.0<br/>LPC bridge 05:14.3"]
        PIC["two 8259 interrupt controllers,<br/>clock with battery (RTC)"]
    end
    SATA --- S4["4 SATA connectors"]
    USB --- U10["8 USB ports at the back,<br/>2 on a header"]
    IDE --- PATA["IDE connector"]
    HDA --- COD["codec STAC92HD700:<br/>jacks, S/PDIF"]
    P2P --- SL["2 PCI slots, bus 6"]
    PIC -->|"one line"| MP["MPIC of the PA6T,<br/>input 3"]
```

*Everything a PC user expects sits behind one PCI Express port of the processor. All its interrupts reach the processor over one line.*

A south bridge normally hangs below a north bridge. Here a root port of the PA6T takes that place. The bridge then shows what it shows in a PC: one SATA controller with four ports, five USB 1.1 controllers (OHCI) and one USB 2.0 controller (EHCI) for the same ten ports, an IDE controller, HD audio, an SMBus controller, a bridge to the LPC bus and a bridge to conventional PCI. The audio function carries the subsystem number 1888:1000, and 0x1888 is the vendor number of Varisys: the board identifies itself there. Behind the audio controller Linux finds one codec, a STAC92HD700.[^sb600]

Three things on this side are unusual:

- **The south bridge sits where no PCI Express device should.** Below a root port there is normally one device, number 0. The SB600 answers at device numbers 0x12 to 0x14 on bus 5. Linux needs a special case for it: before it scans bus 5 it sets a bit in a register of the I/O bridge that tells the root port to ignore errors, and clears the bit for every other bus.
- **The interrupts are PC interrupts.** The devices of the SB600 signal through the two 8259 controllers inside the bridge, with the numbers of a PC (9 for SATA, 9 to 11 for the USB 1.1 controllers, 12 for USB 2.0). The output of the 8259 pair arrives at input 3 of the processor's interrupt controller.
- **SATA can be seen as IDE.** The firmware leaves the SATA controller in the mode of a PC IDE controller (class code 0x01018F). Linux switches it to AHCI. AmigaOS keeps the IDE view: the documentation of `sb600sata.device` speaks of a primary and a secondary IDE interface with a master and a slave each.

---

## Buses and Slots

The vendor's guide lists two PCI Express x16 slots, three x1 slots, one of them in line with the Xorro slot, and two PCI slots for 32-bit cards with 33 MHz and 5 V signals. Wikipedia counts two x1 slots plus Xorro. We read that as the same hardware counted differently, with the x1 slot in line with Xorro left out; no source says so. Wikipedia adds that the x16 slots work as one with 16 lanes or two with 8.[^slots]

| Slot or port | Attached to | Known link data |
|---|---|---|
| PCI Express x16, graphics | root port 00:10.0 | a boot log shows the link of a Radeon card at 2.5 GT/s with 8 lanes; that card has only 8 |
| second x16, three x1 | root ports of the PA6T | which port, how many lanes: not documented |
| Xorro | Xena, not PCI Express | connector of a PCI Express x8 slot, see [Xena](#xena-and-xorro) |
| 2 PCI slots | PCI bridge 05:14.4 of the SB600, bus 6 | 32 bit, 33 MHz, 5 V |
| 4 SATA | SB600 SATA controller | 3 Gbit/s |
| 10 USB | SB600 | USB 2.0, 480 Mbit/s |
| Ethernet | gigabit controller 00:14.3 of the PA6T | PHY at management address 0 |

Two consequences for drivers follow from the tree. **A card in a PCI slot sits two bridges deep**, behind the root port 00:11.0 and the PCI bridge of the SB600. Its bus number is 6 in the logs seen here and may be another one with other cards, so a driver takes the device from expansion.library and never assumes a bus number; see [PCI Drivers](../14_driver_development/pci_drivers.md). And all PCI cards share the south bridge's single interrupt line to the processor with SATA, USB and audio.

Registers of PCI devices are little-endian, and that includes the SoC blocks of this board, which Linux reads with little-endian accessors. The processor is big-endian. [PCI Express](pcie.md#byte-order-at-each-border) shows what that means for a driver.[^tree]

---

## Address Map

<img src="assets/x1000_physical_address_map.svg" width="960" alt="Physical address map of the X1000: main memory in the first 2 GiB, PCI memory from 0x80000000, PCI configuration space at 0xE0000000, and in the top 256 MiB the local bus at 0xF0000000, chip registers at 0xFC000000, PCI I/O space at 0xFC800000, the I/O bridge at 0xFD800000 and the LPC window with the firmware flash at 0xFE000000; more memory and 64-bit PCI memory lie above 4 GiB">

*The left column is to scale. Memory ends at 2 GiB and continues above 4 GiB, because the upper half of the first 4 GiB belongs to devices.*

These are physical addresses as the firmware describes them to an operating system. **Which effective addresses AmigaOS uses for them is not documented; not tested here.**

| Physical address | Size | What |
|---|---|---|
| `0x00000000` | 2 GiB | main memory, first part |
| `0x80000000` | 1.5 GiB | PCI memory: cards and south bridge |
| `0xE0000000` | 256 MiB | PCI configuration space: 1 MiB per bus, 4 KiB per function |
| `0xF0000000` | 192 MiB | local bus: CompactFlash at `0xF0000000` and `0xF1000000`, board logic at `0xF5000000` |
| `0xFC000000` | 8 MiB | chip registers: interrupt controller at `0xFC000000`, reset register `0xFC101100`, GPIO `0xFC103000`, random number generator `0xFC105000` |
| `0xFC800000` | 8 MiB | PCI I/O space: UARTs at `0xFCFF03F8` and `0xFCFF02F8`, SMBus controllers from `0xFCFF0200` |
| `0xFD800000` | 4 KiB | second register block of the I/O bridge |
| `0xFE000000` | 32 MiB | LPC window; the firmware flash at `0xFFE00000`, two parts of 1 MiB |
| `0x1_00000000` | up to 6 GiB | main memory beyond the first 2 GiB |
| `0x800_00000000` | 4 TiB | 64-bit PCI memory |

A machine with 4 GB has memory at 0 to 0x7FFFFFFF and at 0x1_00000000 to 0x1_7FFFFFFF, as the boot log of one shows; a machine with 8 GB has 6 GiB in the second part. That part lies beyond what a 32-bit pointer reaches, which fits the statement of the vendor that AmigaOS addresses 2 GB on this machine. That this is the cause is our conclusion.[^map]

---

## Which Driver Serves Which Block

"Kickstart" means a module that the boot loader reads from the directory `Kickstart` of the system partition. "Not documented" means that no source names a component; the kernel of this machine was not disassembled for this article. Versions are those of the update archives.[^drivers]

### Inside the Processor Chip

| Block | AmigaOS component | Remarks |
|---|---|---|
| Core 0, MMU, time base | kernel for the X1000 | hash table MMU of the 64-bit kind with a segment buffer (SLB): [MMU](../17_powerpc/mmu.md) |
| Core 1 | **none** | stays idle |
| Vector unit | kernel saves its registers; programs ask `GCIT_VectorUnit` | [Floating Point and Vectors](../17_powerpc/floating_point_and_vectors.md) |
| Interrupt controller | kernel | from 54.28 on one interrupt layer for X1000, X5000 and A1222 |
| PCI Express root ports | kernel, expansion.library | which ports are scanned: not documented |
| DMA controller | `pasemi_dma.resource`: part of the kernel until FE Update 1 (53.1), a Kickstart file of its own from FE Update 2 (53.3) | graphics.library copies to the card with it |
| UARTs | kernel for debug output; `serial.device` | 115200 baud; only the header "RS232 #0" carries debug output |
| Gigabit Ethernet 00:14.3 | **none in AmigaOS** | see [below](#ethernet-the-port-without-a-driver) |
| 10-gigabit Ethernet, the other three gigabit controllers | **none**; no connector known | |
| SMBus controllers, EEPROM, temperature sensor | not documented | the firmware reads both chips |
| CompactFlash on the local bus | not documented | the firmware can boot from it, Linux uses it |
| Memory controllers, level 2 cache | set up by the firmware | |

### South Bridge and Board

| Device | AmigaOS component | Remarks |
|---|---|---|
| SATA controller | `sb600sata.device` (Kickstart), 53.22 in FE Update 2 | IDE view of the controller; variables `sb600sata_…` |
| IDE controller | `sb600ide.device` (Kickstart), 53.15 in Update 6, 53.22 in FE Update 2 | |
| USB | `ohci.usbhcd`, `ehci.usbhcd` | our conclusion: they are the drivers of the [USB stack](../09_devices/usb_stack.md) for PCI controllers of these two kinds |
| HD audio with the STAC92HD700 | `hdaudio.audio` for [AHI](../09_devices/ahi_audio.md), from A-EON | released in 2013, later a part of [Enhancer Software](../16_updates/enhancer_software.md); not a part of AmigaOS |
| Clock with battery | not documented | set with the Time preferences |
| Power button, power off | kernel; `acpi.resource` | see [Reset and Power Off](#reset-and-power-off) |
| Graphics card | `PCIGraphics.card`, `RadeonHD.chip` | [Graphics Drivers](../06_graphics/graphics_drivers.md) |
| PCI cards of the first machines: RTL8139 network card, sound card | `rtl8139.device`; AHI driver of the card | |
| Xena | `xena.resource` (Kickstart), 53.1 in Update 6, 53.3 in FE Update 2 | an allocator, see [Xena](#xena-and-xorro) |
| Firmware variables | `nonvolatile.library`, by the documentation of the SATA driver, a text shared with the drivers of U-Boot machines | where the firmware keeps them: not documented |

### Ethernet: the Port Without a Driver

The RJ45 port on the back belongs to one of the four gigabit controllers of the PA6T, 00:14.3. Its PHY is reached through two GPIO pins of the chip (5 for the clock, 6 for the data of the management bus), and the controller moves its packets through the DMA controller 00:1a.0. Linux has a driver for all of this.

AmigaOS has none. The vendor's guide of December 2011 says that the drivers for Ethernet and audio "are currently in development" and tells the buyer to plug the cable into the PCI card, not into the board. The audio driver followed in May 2013. For Ethernet, a news site reported in March 2018 the statement of its developer that the driver was unfinished for, in the words of the report, "lack of time and relatively low priority". A forum post of April 2026 reports a new driver by another developer, with the log name `pa6t_eth`, working under FE Update 3 and failing on older systems because it needs version 54 of expansion.library. That is a single user report; the driver itself was not available for this article. Until you have checked it, plan with a network card.[^eth]

---

## Xena and Xorro

Xena is an XMOS XS1-L2, a microcontroller with two processor cores of 500 MHz in one package, each able to run up to eight threads. The vendor calls it a "Software Defined Silicon" chip: its pins are driven by software, so a program decides what kind of interface they form. On the X1000 it is an experiment board inside the computer, and its first use was to show debug output of the machine itself.[^xena]

```mermaid
flowchart LR
    CPU["PA6T local bus:<br/>ALE, OE#, WE#,<br/>chip select 2"] ---|"16 lines, port P16A"| X["Xena<br/>XMOS XS1-L2"]
    X -->|"port P1F"| IRQ["PA6T GPIO 4:<br/>interrupt"]
    PLD["Board logic (PLD)"] ---|"JTAG, reset, debug"| X
    X ---|"one spare line, P1L"| PLD
    X ---|"remaining pins,<br/>JTAG chain"| XO["Xorro slot,<br/>with 3.3 V, 5 V, 12 V"]
```

*Xena has three ways to the main processor: the local bus for data, one interrupt line, and the JTAG port in the board logic, through which AmigaOS loads a program into it.*

The SDK header for `xena.resource` names the wires. The 16-bit port P16A of Xena lies on the local bus of the PA6T together with the control lines ALE, OE# and WE# and the chip select 2. One pin of Xena, P1F, leads to GPIO 4 of the PA6T as an interrupt. One more, P1L, leads to the board logic and has no function assigned. The JTAG port of Xena, with its reset and debug lines, is reachable from the main processor as well; a developer of the tools states that the adapter for it is built into the board logic, a Xilinx PLD, and that the header on the board is needed only when AmigaOS is not running.

The pins that are not used for the local bus go to the Xorro slot, together with the JTAG chain for more XMOS chips on a card and with 3.3, 5 and 12 V. The slot uses the connector of a PCI Express x8 slot and is not one: a PCI Express card does not belong there. The signals have 3.3 V levels and tolerate nothing above. Wikipedia speaks of 64 I/O lines; the AmigaOS wiki says that about a third of the chip's pins go to the local bus and the rest to the slot. A pin list is in the board's Technical Reference Manual, which was not available.

`xena.resource` does not drive anything. It hands out four units, so that two programs do not use the same wires:

| Unit | What the owner may use |
|---|---|
| `XR_XTAGPORT` (0) | JTAG port with reset and debug lines: loading and debugging programs |
| `XR_DATABUS` (1) | the local bus connection |
| `XR_INTERRUPT` (2) | the interrupt line to the main processor |
| `XR_LONELYBIT` (3) | the spare line to the board logic |

Programs for Xena are written on a PC with the tools of XMOS, which do not run on AmigaOS, and copied to the X1000 as `.xe` files.

---

## Interrupts and Clocks

The interrupt controller is an OpenPIC of the kind described in [Interrupts and Timers](interrupts_and_timers.md), inside the PA6T at 0xFC000000. The firmware's device tree gives these inputs:[^irq]

| Input | Source |
|---|---|
| 0 | CompactFlash slot |
| 3 | the 8259 pair of the SB600: SATA, IDE, USB, audio, PCI slots |
| 7 | Ethernet PHY |
| 48 to 51 | INTA to INTD of PCI Express cards |
| 67, 68 | gigabit Ethernet 00:14.3; 10-gigabit Ethernet 00:15.0 |
| 70 to 72 | SMBus controllers |
| 73, 74 | UARTs |
| 128 | DMA controller |

These are the numbers of the hardware and of Linux. The numbers that AmigaOS passes to `AddIntServer()` on this machine are not documented; a driver for a PCI device gets its number from `MapInterrupt()` and needs no table.

The firmware reports 1800 MHz for the cores, 900 MHz as "bus frequency" and 66,666,666 Hz for the time base, the counter behind `timer.device`; that is the bus frequency divided by 13.5. The UARTs run from 133,333,333 Hz, which gives 115200 baud with a divisor of 72. The divisor is our calculation: a 16550 divides its clock by 16 and by the divisor. Xena has its own oscillator of 25 MHz for its 500 MHz. How the board derives these clocks from each other is not documented.

---

## Reset and Power Off

Linux resets the machine by writing to the reset register of the PA6T at 0xFC101100. It switches the machine off through the board logic: a byte at 0xF5000007 sets a line that, in the words of the source, makes the south bridge "think the power button is being pressed". So power is a matter of the SB600, as in a PC.[^power]

How the AmigaOS kernel does it was not examined. Two published facts exist. The kernels for this machine contain `acpi.resource`, whose `Shutdown()` function switches the machine off from supervisor mode. And since kernel 53.89 a short press of the power button is enough; before, the button had to be held for about four seconds, as the vendor's guide describes.

---

## Example: Sorting the PCI Devices by Their Place on the Board

The program lists what expansion.library reports on PCI and sorts each device into one of three groups by its vendor and device number: block of the processor chip, function of the south bridge, or card. It uses only documented calls and compiles; **it was not run on an X1000**. Whether the blocks of the PA6T appear in the list of expansion.library at all is one of the open questions below, and this program would answer it.

```c
#include <expansion/expansion.h>
#include <expansion/pci.h>
#include <proto/exec.h>
#include <proto/expansion.h>

#include <stdio.h>

#define VENDOR_PASEMI 0x1959
#define VENDOR_ATI    0x1002

static CONST_STRPTR place(uint16 vendor, uint16 device)
{
    if (vendor == VENDOR_PASEMI)
        return "processor chip";
    if (vendor == VENDOR_ATI && device >= 0x4380 && device <= 0x438D)
        return "south bridge";
    return "card";
}

int main(void)
{
    struct Library *base = IExec->OpenLibrary("expansion.library", 53);
    if (base == NULL)
        return 20;

    struct ExpansionIFace *iexp = (struct ExpansionIFace *)
        IExec->GetInterface(base, "main", 1, NULL);
    struct PCIIFace *ipci = (struct PCIIFace *)
        IExec->GetInterface(base, "pci", 1, NULL);

    if (iexp != NULL && ipci != NULL)
    {
        uint32 type = MACHINETYPE_UNKNOWN;
        struct PCIDevice *dev;
        uint32 i;

        iexp->GetMachineInfoTags(GMIT_Machine, &type, TAG_DONE);
        if (type != MACHINETYPE_X1000)
            printf("not an X1000 (machine type %lu); sorting anyway\n", type);

        for (i = 0; (dev = ipci->FindDeviceTags(FDT_VendorID, PCI_ANY_ID,
                 FDT_DeviceID, PCI_ANY_ID, FDT_Index, i, TAG_DONE)) != NULL; i++)
        {
            uint8 bus, slot, function;
            uint16 vendor = dev->ReadConfigWord(PCI_VENDOR_ID);
            uint16 device = dev->ReadConfigWord(PCI_DEVICE_ID);

            dev->GetAddress(&bus, &slot, &function);
            printf("%02x:%02x.%x  %04X:%04X  class %04X  %s\n",
                   bus, slot, function, vendor, device,
                   dev->ReadConfigWord(PCI_CLASS_DEVICE),
                   place(vendor, device));
            ipci->FreeDevice(dev);
        }
    }

    if (ipci != NULL)
        IExec->DropInterface((struct Interface *)ipci);
    if (iexp != NULL)
        IExec->DropInterface((struct Interface *)iexp);
    IExec->CloseLibrary(base);
    return 0;
}
```

`ReadConfigWord()` returns the value in the byte order of the processor, so the numbers can be compared as written. The device numbers 0x4380 to 0x438D are those of the SB600 functions in the tables above; a Radeon card has the same vendor number and other device numbers, and lands under "card".

---

## Finding a Device: Which Way for Which Hardware

| Device | How a program finds it | Do not |
|---|---|---|
| card in a slot | `FindDeviceTags()` of expansion.library | assume bus 1 or bus 6 |
| disk at SATA or IDE | open `sb600sata.device` or `sb600ide.device`; better: let DOS and the [partition tools](../09_devices/disks_and_partitions.md) find it | touch the controller |
| sound | AHI | open `hdaudio.audio` yourself |
| the machine itself | `GetMachineInfoTags()`, type `MACHINETYPE_X1000`; `GetCPUInfoTags()`, model `CPUTYPE_PA6T_1682M` | compare name strings |
| AltiVec | `GCIT_VectorUnit` | conclude it from the machine or the CPU family |
| Xena | `xena.resource` and its four units | use the local bus without owning the unit |
| DMA controller of the chip | `pasemi_dma.resource`, after `OpenResource()` returned it | expect it on every installation: it is a separate Kickstart file from FE Update 2 on |

---

## Compared with the X5000

The X5000 is the successor from the same vendor, sold from 2016. It dropped the south bridge and the vector unit and kept Xorro.[^x5000]

| | X1000 | X5000/20 |
|---|---|---|
| Processor | PA6T-1682M, 2 cores, 1.8 GHz | P5020, 2 e5500 cores, 2.0 GHz |
| Vector unit | AltiVec-compatible | none |
| MMU | hash table with segment buffer | software-loaded TLB (Book E) |
| Memory | DDR2, 4 slots | DDR3, 2 slots |
| SATA | 4 ports, south bridge | 2 ports, inside the SoC |
| IDE, CompactFlash | yes | no |
| USB | 10 ports, south bridge | 8 ports, inside the SoC |
| Audio | on the board | none; a card |
| Ethernet | 1 port, no AmigaOS driver | port with a driver from [Enhancer Software](../16_updates/enhancer_software.md), which came in 2018 |
| How SoC blocks are found | PCI functions on bus 0 | fixed addresses from 0xFE000000 |
| PCI slots | behind the south bridge | behind a PCI Express switch and a bridge chip |
| Xena | yes | yes |
| Firmware | CFE in flash | U-Boot on a micro SD card |
| Boot program | `amigaboot.of` | `amigaboot.ub` |
| DMA for graphics | `pasemi_dma.resource` | `fsldma.resource`, from FE Update 2 |
| Second core | idle | idle |

If you come from a PC or from Linux:

| Expectation | On the X1000 |
|---|---|
| The south bridge needs a north bridge | a root port of the processor chip takes its place |
| SATA means AHCI | the firmware and AmigaOS use the IDE view of the same controller |
| ACPI describes the board | the firmware passes a device tree; `acpi.resource` of AmigaOS can do one thing, switch the machine off |
| A device tree means the tree is right | the tree of this firmware has errors that Linux corrects at boot; the firmware cannot be rebuilt, because its source is not available to the Linux developers |
| 4 GB of memory are 4 GB | AmigaOS uses 2 GB |

---

## Best Practices

1. Ask for the machine type before you use anything of this article that is not a PCI card.
2. Find PCI devices, the south bridge functions included, through expansion.library.
3. Take interrupt numbers from `MapInterrupt()`; the table above holds the numbers of the hardware, not those of AmigaOS.
4. Convert every register of a PCI device from little-endian, the SoC blocks included.
5. Test for AltiVec with `GCIT_VectorUnit`, and keep a path without it for the X5000.
6. Open `pasemi_dma.resource` and `xena.resource` with `OpenResource()` and continue without them when the result is `NULL`.
7. Tell users to keep the system disk and the optical drive at the connectors "SATA 0" and "SATA 2". The vendor's guide puts the optical drive at "SATA 0"; the other order works too, with other unit names in the firmware menu, see [Pitfall 3](#3-a-disk-at-the-wrong-sata-connector).

---

## Pitfalls

### 1. The Network Cable in the Port of the Board

The Ethernet port on the back has no AmigaOS driver. The guide of the first machines says so in two places: the cable belongs into the PCI card. A network that "does not work" on a second-hand X1000 is first of all a question of which socket was used.

### 2. AltiVec Because It Is an AmigaOne

```c fragment
/* Wrong: excerpt. True on an X1000, crashes on its successor */
if (machine >= MACHINETYPE_X1000)
    use_altivec();
```

```c fragment
/* Right: excerpt. Ask for the unit */
uint32 unit = VECTORTYPE_NONE;
IExec->GetCPUInfoTags(GCIT_VectorUnit, &unit, TAG_DONE);
if (unit == VECTORTYPE_ALTIVEC)
    use_altivec();
```

The X1000 is the only AmigaOne after the G4 boards with a vector unit. The X5000 and the A1222 have none, and the A1222 has no classic FPU either.

### 3. A Disk at the Wrong SATA Connector

The firmware starts only from the connectors labeled "SATA 0" and "SATA 2". A disk at one of the other two works under AmigaOS and is invisible at boot time. A likely reason, which is our conclusion: the firmware lists the drives as two units of one IDE channel, and in the IDE view of this controller one channel covers two of the four ports.

Which of the two connectors holds the disk decides its name in the firmware, and the sources show both arrangements. The vendor's guide puts the optical drive at "SATA 0" and the disk at "SATA 2"; a machine wired that way reports the units `atapi0.0` and `ide0.1`. The menu commands in the AmigaOS wiki, and the tree of another owner's machine, name `ide0.0` and `atapi0.1`: there the disk is the first unit. Both work, as long as the menu command names the unit that exists.[^sataunits] Details and the menu commands are in [Boot by Machine](../02_boot/boot_by_machine.md#amigaone-x1000-cfe-starts-the-same-file).

### 4. A 3.3 V Card in a PCI Slot

The two PCI slots are keyed for 5 V. A card must have the notch for 5 V; cards for 3.3 V only do not fit and must not be forced.

### 5. A PCI Express Card in the Xorro Slot

The Xorro slot has the connector of a PCI Express x8 slot and carries the pins of Xena instead. Only cards made for Xorro belong there.

### 6. Replacing the Kernel and Losing DMA

Up to FE Update 1 the DMA resource was a part of the kernel. From FE Update 2 on it is a separate file with a line of its own in the kicklayout, before graphics.library. Who copies a new kernel into an old installation by hand and keeps the old kicklayout gets a system without DMA copies, with no message. The reason is given in [Kernel and DOS History](../16_updates/kernel_dos_history.md#built-in-resources).

### 7. Linux Numbers in an AmigaOS Driver

Bus numbers, interrupt inputs and I/O addresses of this article come from Linux logs and the firmware's tree. They describe the hardware. AmigaOS may number buses and interrupts in its own way, as it does on the X5000 ([PCI Express](pcie.md)).

---

## FAQ

**Does AmigaOS use the second core?** No. How the scheduler deals with one core is described in [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md).

**Does it use the 64 bits?** No. AmigaOS is a 32-bit system on this machine, too. Only the kernel shows the 64-bit processor: it uses the MMU of the 64-bit kind and returns from exceptions with `rfid`; see [MMU](../17_powerpc/mmu.md).

**How much memory makes sense?** 2 GB. More is addressed by the hardware and ignored by AmigaOS.

**Can I use a swap partition?** In kernel 53.89 of FE Update 1 the modules of the pager are valid. From 54.30 on they are not, so a swap partition should have no effect; see [Virtual Memory and the Pager](../03_exec/virtual_memory_pager.md).

**Which sound and network cards came with the machine?** The guide names neither card. The firmware trees of two owners' machines and the firmware output in the AmigaOS wiki show a PCI network card with an RTL8139 chip; no source seen here names the sound card.

**Is the CompactFlash slot usable under AmigaOS?** Not documented. The firmware reads it, which is how most owners start Linux.

**Where is the Technical Reference Manual?** The vendor's guide places it in the `Documentation` drawer of the installation CD for this machine. No copy was found on the web.

---

## What Is Not Known

- Which root port serves the second x16 slot and each x1 slot, and with how many lanes; how many lanes connect the south bridge.
- The type of the Ethernet PHY, and whether the two 10-gigabit controllers lead anywhere.
- What `serial.device` calls unit 0 and unit 1, and whether the second header is usable from AmigaOS.
- Which AmigaOS component reads the clock, and whether any reads the EEPROM, the temperature sensor or the CompactFlash slot.
- Whether expansion.library lists the blocks of the PA6T as PCI devices.
- The effective address map and the interrupt numbers under AmigaOS.
- Three things a PCI driver depends on: whether the address that expansion.library reports for a card (`GetResourceRange()`, `BaseAddress`) equals the value in the card's base address register, as on the older PCI machines, or differs from it, as on the X5000; how a driver reaches PCI I/O space; and whether the physical addresses from `GetDMAList()` are bus addresses that can be written into a card unchanged. The physical map above puts PCI memory at the same numbers on both sides, which speaks for "equal", but that is the firmware's view and not a test. Write the driver the portable way that [PCI Drivers](../14_driver_development/pci_drivers.md) shows, and test on the machine before you promise support for it. [Drivers Across Machines](../14_driver_development/drivers_across_machines.md) sets these three questions beside the answers for the other machines and has a program that prints them on the machine it runs on.
- The hand-over to AmigaOS: what the firmware gives to the second-stage loader, and the loader to the kernel. See [Boot by Machine](../02_boot/boot_by_machine.md#amigaone-x1000-cfe-starts-the-same-file) for the path up to there, and [its table of hand-overs](../02_boot/boot_by_machine.md#the-hand-over-machine-by-machine) for what is known per machine.
- The pin list of the Xorro slot and the address at which Xena answers on the local bus.
- The differences of board revisions before 2.1.

---

## References

- Linux kernel: [`arch/powerpc/platforms/pasemi/`](https://github.com/torvalds/linux/tree/master/arch/powerpc/platforms/pasemi) (`setup.c`, `pci.c`, `gpio_mdio.c`, `Kconfig`), [`pasemi_mac.c`](https://github.com/torvalds/linux/blob/master/drivers/net/ethernet/pasemi/pasemi_mac.c), [`patch_sigmatel.c`](https://github.com/torvalds/linux/blob/v6.6/sound/pci/hda/patch_sigmatel.c)
- Device tree of the firmware, read out under Linux: [linux-kernel, 2 July 2024](https://lkml.iu.edu/hypermail/linux/kernel/2407.0/03165.html); boot log and tree of a second machine: [linuxppc-dev, 9 July 2024](https://lists.ozlabs.org/pipermail/linuxppc-dev/2024-July/273933.html); the same tree as a file: [`nemo.dts`](https://github.com/chzigotzky/kernels/tree/main/dtb_src/X1000)
- P.A. Semi, *Low-Power, High-Performance Architecture of the PWRficient Processor Family*, Hot Chips 18, 2006 ([slides](https://old.hotchips.org/wp-content/uploads/hc_archives/hc18/2_Mon/HC18.S2/HC18.S2T1.pdf))
- A-EON Technology: [AmigaONE X1000 Quick Start Guide](https://intuitionbase.com/sites/default/files/2024-08/x1000_quickstartguide.pdf), December 2011
- AmigaOS wiki: [AmigaOne X1000](https://wiki.amigaos.net/wiki/AmigaOne_X1000), [Writing apps for Xena](https://wiki.amigaos.net/wiki/Writing_apps_for_Xena)
- [The PCI ID Repository](https://pci-ids.ucw.cz/): names of the devices of vendors 0x1959, 0x1002 and 0x1888
- SDK 54.25: `resources/xena.h`, `resources/pasemi_dma.h`, `resources/acpi.h`, `expansion/expansion.h`, `exec/exectags.h`; autodocs `xenares.doc`, `pasemi_dma.doc`, `acpires.doc`
- AmigaOS 4.1 Final Edition, `Documentation/IDE/sb600sata_dev.doc` and `sb600ide_dev.doc`

## See Also

- [AmigaOne X5000](amigaone_x5000.md): the successor, block by block
- [PCI Express](pcie.md): configuration space, byte order, interrupts of cards
- [Interrupts and Timers](interrupts_and_timers.md): the same kind of interrupt controller on the X5000
- [Cores Compared](../17_powerpc/cores_compared.md): the PA6T core beside the others
- [Boot by Machine](../02_boot/boot_by_machine.md#amigaone-x1000-cfe-starts-the-same-file): CFE, `amigaboot.of`, the menu
- [Hardware Platforms](../00_overview/hardware_platforms.md): all AmigaOS 4 machines and their history
- [Block Storage](../09_devices/block_storage.md): what lies above `sb600sata.device`

[^cards]: A-EON Technology, [AmigaONE X1000 Quick Start Guide](https://intuitionbase.com/sites/default/files/2024-08/x1000_quickstartguide.pdf), pages 6, 10 and 12. That the PA6T was aimed at network and storage equipment is our reading of its I/O part, which has offload engines for TCP/IP, iSCSI, cryptography and RAID: P.A. Semi, Hot Chips 18, slide 9.
[^glance]: Processor, memory, connectors, slots, Xena and the 2 GB limit: Quick Start Guide, pages 6 to 12. Clock, level 1 cache sizes and the cache line of 64 bytes (`d-cache-line-size`) in the firmware's device tree ([linux-kernel, 2 July 2024](https://lkml.iu.edu/hypermail/linux/kernel/2407.0/03165.html)); the shared level 2 cache and the vector unit: P.A. Semi, Hot Chips 18, slides 9 and 10. USB count, serial ports, 7.1 audio and the Xena type: [AmigaOS wiki](https://wiki.amigaos.net/wiki/AmigaOne_X1000). SATA speed and codec: boot log on [linuxppc-dev, 9 July 2024](https://lists.ozlabs.org/pipermail/linuxppc-dev/2024-July/273933.html). The beta boards of August 2011: [Wikipedia](https://en.wikipedia.org/wiki/AmigaOne_X1000). Other dates, the idle second core and the list of releases: [Hardware Platforms](../00_overview/hardware_platforms.md#amigaone-x1000) and [Release Matrix](../16_updates/release_matrix.md). Machine type: `expansion/expansion.h`. The end of paging: [Virtual Memory and the Pager](../03_exec/virtual_memory_pager.md).
[^soc]: P.A. Semi, Hot Chips 18, 2006, slide 9 (family) and slide 10 (block diagram of the PA6T-1682M).
[^bus0]: Device list of bus 0 from the boot log on [linuxppc-dev, 9 July 2024](https://lists.ozlabs.org/pipermail/linuxppc-dev/2024-July/273933.html) and from the firmware's tree; names from the PCI ID Repository. Registers in the configuration space: `pasemi_pci_getcfgaddr()` and its users in `arch/powerpc/platforms/pasemi/`, and the address 0xE00A3000 of the Ethernet controller in the tree. EEPROM and sensor: output of the firmware command `show devices` in the [AmigaOS wiki](https://wiki.amigaos.net/wiki/AmigaOne_X1000). The unused 10-gigabit controller: line `pasemi_mac 0000:00:15.0: no mac address in device tree, not configuring` of the boot log. Module placement: Quick Start Guide, page 11.
[^sb600]: Functions and device numbers: boot log and tree as above. Codec: line `autoconfig for STAC92HD700` of the same log; the entry `SND_PCI_QUIRK(0x1888, 0x1000, "AmigaOne X1000", …)` in Linux `patch_sigmatel.c`. The special case for bus 5: `sb600_set_flag()` in `arch/powerpc/platforms/pasemi/pci.c`. The 8259 pair at input 3: `nemo_init_IRQ()` in `setup.c`; the PC interrupt numbers: tree and boot log. AHCI: log line `set SATA to AHCI mode`. Clock: `nemo_init_rtc()` in `setup.c` registers a PC clock at the I/O ports 0x70 and 0x71, and the log shows `rtc_cmos`; that it sits in the south bridge is our reading. IDE view under AmigaOS: `Documentation/IDE/sb600sata_dev.doc` of the Final Edition.
[^slots]: Quick Start Guide, page 7; [Wikipedia, AmigaOne X1000](https://en.wikipedia.org/wiki/AmigaOne_X1000).
[^tree]: Bus numbers, the link of the graphics card (`limited by 2.5 GT/s PCIe x8 link at 0000:00:10.0`) and SATA speed: boot log on linuxppc-dev. PHY address: node `ethernet-phy@0` of the tree. One tree shows an RTL8139 network card at 06:05.0 and a second PCI card at 06:06.0, the other tree and its log show the network card at 06:06.0, and the `show devices` output in the AmigaOS wiki lists an RTL8139 as well; that is why bus 6 is read as the two PCI slots. Byte order: `in_le32()` and `out_le32()` in `arch/powerpc/platforms/pasemi/pci.c`.
[^map]: `reg` and `ranges` of the nodes `memory`, `pxp`, `sdc`, `localbus` and `lpc` in the firmware's tree, and the root bus resources in the boot log. Reset register and board logic: `arch/powerpc/platforms/pasemi/setup.c`. UART and flash addresses: `show devices` in the [AmigaOS wiki](https://wiki.amigaos.net/wiki/AmigaOne_X1000). The 2 GB limit: Quick Start Guide, page 11. The two parts of 4 GB: lines `Early memory node ranges` of the boot log on linuxppc-dev. The 6 GiB: node `memory` in the tree of a machine with 8 GB, the one of 2 July 2024 and of `nemo.dts`.
[^drivers]: Files and versions: [OS 4.0 to Update 6](../16_updates/os40_to_update6.md), [Drivers and Network History](../16_updates/drivers_network_history.md), [Kernel and DOS History](../16_updates/kernel_dos_history.md#built-in-resources) and [Final Edition Update 3](../16_updates/update3.md). MMU and vector unit: the articles linked in the table. `serial.device` for this machine: [History](../00_overview/history.md). Debug output and its speed: [Boot by Machine](../02_boot/boot_by_machine.md#amigaone-x1000-cfe-starts-the-same-file). DMA for graphics: [Graphics and GUI History](../16_updates/graphics_gui_history.md). Audio driver: [AHI Audio](../09_devices/ahi_audio.md) and a [user's report of May 2013](https://epsilonsworld.com/2013/05/hd-audio-driver-released-for-x1000.html). Graphics drivers and clock: [AmigaOS wiki](https://wiki.amigaos.net/wiki/AmigaOne_X1000) and Quick Start Guide, page 13. Firmware variables: `sb600sata_dev.doc`.
[^eth]: Wiring: nodes `ethernet@14,3` and `mdio@0` of the tree; Linux `pasemi_mac.c` and `gpio_mdio.c`. Vendor: Quick Start Guide, pages 6 and 12. Audio: see the previous footnote. The statement of 2018, as amiga-news.de summarizes a forum post in German: [amiga-news.de, 21 March 2018](https://amiga-news.de/en/news/AN-2018-03-00044-EN.html). The report of 2026: [Hyperion forum, "motherboard ethernet driver"](https://forum.hyperion-entertainment.com/viewtopic.php?p=54748).
[^xena]: Wires and units: `resources/xena.h` and `xenares.doc` of the SDK. Chip, cores, threads, clock, the share of the pins, voltages and tools: [AmigaOS wiki, Writing apps for Xena](https://wiki.amigaos.net/wiki/Writing_apps_for_Xena). JTAG adapter in the Xilinx PLD: a developer in the [Hyperion forum](https://forum.hyperion-entertainment.com/viewtopic.php?p=19248), February 2013. Connector, 64 lines and the first use: [Wikipedia](https://en.wikipedia.org/wiki/AmigaOne_X1000). That the resource contains no hardware access was seen in the file for the X5000: [AmigaOne X5000](amigaone_x5000.md#unused-hardware).
[^irq]: Property `interrupts` of the nodes in the firmware's tree; input 3 from `nemo_init_IRQ()` in Linux `setup.c`. Frequencies: properties `clock-frequency`, `bus-frequency` and `timebase-frequency` of the CPU nodes and `clock-frequency` of the serial nodes; the boot log prints the same values. Xena: [Writing apps for Xena](https://wiki.amigaos.net/wiki/Writing_apps_for_Xena).
[^sataunits]: Guide: Quick Start Guide, page 12. The machine of the boot log on [linuxppc-dev, 9 July 2024](https://lists.ozlabs.org/pipermail/linuxppc-dev/2024-July/273933.html) has optical drives at the first two ports and disks at the third and fourth (`ata1` to `ata4`), and the tree in the same mail has the nodes `atapi0.0` and `ide0.1` and the command `boot -fs=amigafs ide0.1:amigaboot.of`. The tree of 2 July 2024 has `ide0.0` and `atapi0.1`. Menu commands and the limit to two connectors: [AmigaOS wiki](https://wiki.amigaos.net/wiki/AmigaOne_X1000), whose `show devices` output also prints both drives as units of one "PCI IDE" device. That Linux port 1 is the connector "SATA 0" and port 3 is "SATA 2" is our assumption.
[^power]: `pas_restart()` and `pas_shutdown()` in Linux `arch/powerpc/platforms/pasemi/setup.c`. `acpires.doc` of the SDK; its presence in the kernels and the power button: [Kernel and DOS History](../16_updates/kernel_dos_history.md#built-in-resources). Four seconds: Quick Start Guide, page 13.
[^x5000]: X5000 column: [AmigaOne X5000](amigaone_x5000.md), [Boot by Machine](../02_boot/boot_by_machine.md) and [Hardware Platforms](../00_overview/hardware_platforms.md). X1000 column: the sections above. The errors of the tree and the missing firmware source: a Linux developer for this board, quoted in the [mail of 2 July 2024](https://lkml.iu.edu/hypermail/linux/kernel/2407.0/03165.html); the corrections are in `arch/powerpc/kernel/prom_init.c`.
