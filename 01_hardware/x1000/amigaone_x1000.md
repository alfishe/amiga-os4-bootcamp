[← Home](../../README.md) · [Hardware](../README.md) · [AmigaOne X1000](README.md)

# AmigaOne X1000 — The Machine, Its Board, South Bridge, Slots and Xena

<!-- type: machine -->

> **Applies to**: AmigaOne X1000 (board "Nemo", revision 2.1) with AmigaOS 4.1 Update 5 to Final Edition Update 3. Described from published sources: Linux sources, the device tree of the firmware, boot logs of owners, documents of the maker, the SDK. Nothing here was checked on hardware or in an emulator of ours

## Overview

The AmigaOne X1000 is a desktop computer built for AmigaOS 4, from A-EON Technology, sold from January 2012. The board was designed and built by Varisys and has the code name "Nemo". It has a PowerPC processor with two 64-bit cores at 1.8 GHz, DDR2 memory, SATA disks, USB 2.0, and slots for PCI Express and PCI cards. Its successor is the [AmigaOne X5000](../x5000/amigaone_x5000.md).

The board is **half server chip, half PC**. The processor, a PA6T-1682M of P.A. Semi, is a system-on-chip (SoC): beside the two cores it holds the memory controllers, eight PCI Express ports, six Ethernet controllers, serial ports and an interrupt controller. Its I/O part is that of a chip for network and storage equipment: it has no SATA, no USB and no sound. The designers at Varisys added a chip from PC mainboards: the SB600 south bridge of ATI (AMD), with SATA, IDE, USB, audio and a PCI bridge. It hangs on one of the PCI Express ports.

For AmigaOS this was a mixed blessing. The south bridge half looks like the PCI machines that AmigaOS already knew, and its disk and USB ports worked from the first day. The server half was harder: the machine was delivered with **a network card and a sound card in its two PCI slots**, because the Ethernet port and the audio jacks on the board had no AmigaOS driver yet.[^cards]

The board also carries a part that no AmigaOS machine had before: "Xena", a microcontroller of XMOS with its own expansion slot, "Xorro".

This article describes the hardware. Which AmigaOS driver serves which part, how a program finds a device, and what a driver must know are in [Programming the AmigaOne X1000](../../14_driver_development/machine_x1000.md). The processor core has articles of its own, [PowerPC for AmigaOS 4](../../17_powerpc/powerpc_for_os4.md) and [Cores Compared](../../17_powerpc/cores_compared.md). The history of the machine is in [Hardware Platforms](../../00_overview/hardware_platforms.md#amigaone-x1000), its boot in [Boot by Machine](../../02_boot/boot_by_machine.md#amigaone-x1000-cfe-starts-the-same-file). Some things about the board are not described anywhere we know; [What Is Not Known](#what-is-not-known) lists the gaps.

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
| Network | 1 gigabit Ethernet port; no driver in AmigaOS, see [below](#the-ethernet-port) |
| Audio | HD audio, 7.1 channels, S/PDIF; the driver came in 2013 and is not a part of AmigaOS |
| Slots | 2 PCI Express x16, 3 PCI Express x1 (one of them in line with Xorro), 1 Xorro, 2 PCI (32 bit, 33 MHz, 5 V) |
| Serial | 2 RS-232 ports on headers, 115200 baud |
| Extra processor | "Xena": XMOS XS1-L2, two cores of 500 MHz |
| Firmware | CFE (Common Firmware Environment) in a flash chip |
| Maker, year | A-EON Technology; board designed and built by Varisys; beta boards August 2011, customers from January 2012 |
| AmigaOS | 4.1 Update 5 (own disc), Update 6, Final Edition and its Updates 1 to 3; machine type 6 |

The slots are counted in two ways, and the year has two values; both are explained below and in [Hardware Platforms](../../00_overview/hardware_platforms.md#amigaone-x1000).[^glance]

What sets this board apart from the other AmigaOS 4 machines:

- **AltiVec on a 64-bit, two-core processor.** No other machine has all three. Its successor, the X5000, has no vector unit at all, so code built with AltiVec runs here and on G4 machines and stops on an X5000.
- **A PC south bridge.** Four SATA ports, IDE, ten USB ports and sound are on the board, and all of them are PCI devices with a vendor and a device number.
- **The SoC shows its blocks as PCI devices, too.** Memory controllers, serial ports and Ethernet appear on PCI bus 0 with the vendor number of P.A. Semi.
- **Xena and Xorro.** A second, freely programmable processor with a slot of its own. The X5000 inherited the slot.
- **Limits.** AmigaOS uses one core and 2 GB of memory, the on-board Ethernet had no driver for most of the machine's life, the firmware boots only from two of the four SATA ports, and from kernel 54.30 on the system does not page to disk.
- **An orphan processor.** P.A. Semi was bought by Apple in 2008 and the chip was never developed further; see [Hardware Platforms](../../00_overview/hardware_platforms.md#amigaone-x1000).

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

### The Ethernet Port

The RJ45 port on the back belongs to one of the four gigabit controllers of the PA6T, 00:14.3. Its PHY is reached through two GPIO pins of the chip (5 for the clock, 6 for the data of the management bus), and the controller moves its packets through the DMA controller 00:1a.0. Linux has a driver for all of this. AmigaOS has none, so the network cable belongs into a network card. The history of the missing driver and the report of a new one are in [Programming the AmigaOne X1000](../../14_driver_development/machine_x1000.md#ethernet-the-port-without-a-driver).[^eth]

### Which Parts Work Under AmigaOS

| Part | Under AmigaOS |
|---|---|
| First core, vector unit, interrupt controller, PCI Express | works |
| Second core | idle |
| DMA controller | works: copies to the graphics card |
| Serial ports | the first header carries debug output; use of the second is not documented |
| SATA, IDE, USB | works |
| Audio on the board | works, with a driver that is not a part of AmigaOS |
| Ethernet on the board | no driver in AmigaOS |
| 10-gigabit Ethernet, the other three gigabit controllers | no driver; no connector known |
| CompactFlash slot, EEPROM, temperature sensor | not documented; the firmware reads them |
| Clock with battery, power button | works |
| Xena | AmigaOS shares out its wires; it does not drive the chip |

The drivers behind these lines, with versions, are in [Programming the AmigaOne X1000](../../14_driver_development/machine_x1000.md#which-driver-serves-which-block).[^works]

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

**A card in a PCI slot sits two bridges deep**, behind the root port 00:11.0 and the PCI bridge of the SB600. Its bus number is 6 in the logs seen here and may be another one with other cards. All PCI cards share the south bridge's single interrupt line to the processor with SATA, USB and audio.

Registers of PCI devices are little-endian, and that includes the SoC blocks of this board, which Linux reads with little-endian accessors. The processor is big-endian.[^tree]

### Which Card Fits Which Slot

- **PCI slots: cards for 5 V.** The two slots are keyed for 5 V. A card must have the notch for 5 V; cards for 3.3 V only do not fit and must not be forced.
- **Xorro slot: only cards made for Xorro.** The slot has the connector of a PCI Express x8 slot and carries the pins of Xena instead. A PCI Express card does not belong there.

### SATA Connectors and the Firmware

Keep the system disk and the optical drive at the connectors labeled "SATA 0" and "SATA 2". The firmware starts only from these two. A disk at one of the other two works under AmigaOS and is invisible at boot time. A likely reason, which is our conclusion: the firmware lists the drives as two units of one IDE channel, and in the IDE view of this controller one channel covers two of the four ports.

Which of the two connectors holds the disk decides its name in the firmware, and the sources show both arrangements. The vendor's guide puts the optical drive at "SATA 0" and the disk at "SATA 2"; a machine wired that way reports the units `atapi0.0` and `ide0.1`. The menu commands in the AmigaOS wiki, and the tree of another owner's machine, name `ide0.0` and `atapi0.1`: there the disk is the first unit. Both work, as long as the menu command names the unit that exists.[^sataunits] Details and the menu commands are in [Boot by Machine](../../02_boot/boot_by_machine.md#amigaone-x1000-cfe-starts-the-same-file).

---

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

The pins that are not used for the local bus go to the Xorro slot, together with the JTAG chain for more XMOS chips on a card and with 3.3, 5 and 12 V. The slot uses the connector of a PCI Express x8 slot and is not one: a PCI Express card does not belong there. The signals have 3.3 V levels and tolerate nothing above. Wikipedia speaks of 64 I/O lines; the AmigaOS wiki says that about a third of the chip's pins go to the local bus and the rest to the slot. The [Technical Reference Manual](https://amigaone.wordpress.com/wp-content/uploads/2014/11/x1000_trm.pdf) of the board, version 1.5, lists the contacts in its tables 16 and 17. All 98 have the same signals as in the X5000; see [Xena and Xorro](../x5000/xena_and_xorro.md#the-xorro-slot) for what they carry. The manual shows 3.3 V and 5 V there, no 12 V.

AmigaOS divides these wires among programs with [`xena.resource`](../../14_driver_development/machine_x1000.md#xena-four-units-to-share); it does not drive the chip itself.

---

## Interrupts and Clocks

The interrupt controller is an OpenPIC of the kind described in [Interrupts and Timers](../x5000/interrupts_and_timers.md), inside the PA6T at 0xFC000000. The firmware's device tree gives these inputs:[^irq]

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

These are the numbers of the hardware and of Linux. The numbers that AmigaOS uses on this machine are [not documented](../../14_driver_development/machine_x1000.md#interrupt-numbers).

The firmware reports 1800 MHz for the cores, 900 MHz as "bus frequency" and 66,666,666 Hz for the time base, the counter behind `timer.device`; that is the bus frequency divided by 13.5. The UARTs run from 133,333,333 Hz, which gives 115200 baud with a divisor of 72. The divisor is our calculation: a 16550 divides its clock by 16 and by the divisor. Xena has its own oscillator of 25 MHz for its 500 MHz. How the board derives these clocks from each other is not documented.

---

## Reset and Power Off

Linux resets the machine by writing to the reset register of the PA6T at 0xFC101100. It switches the machine off through the board logic: a byte at 0xF5000007 sets a line that, in the words of the source, makes the south bridge "think the power button is being pressed". So power is a matter of the SB600, as in a PC.[^power]

How AmigaOS switches the machine off is described in [Programming the AmigaOne X1000](../../14_driver_development/machine_x1000.md#reset-and-power-off-under-amigaos). Since kernel 53.89 a short press of the power button is enough; before, the button had to be held for about four seconds.

---

## Compared with the X5000

The X5000 is the successor from the same vendor, sold from 2016. It dropped the south bridge and the vector unit and kept Xorro, with [another connection](../x5000/xena_and_xorro.md#compared-with-the-x1000) between Xena and the processor.[^x5000]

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
| Ethernet | 1 port, no AmigaOS driver | port with a driver from [Enhancer Software](../../16_updates/enhancer_software.md), which came in 2018 |
| PCI slots | behind the south bridge | behind a PCI Express switch and a bridge chip |
| Xena | yes | yes |
| Firmware | CFE in flash | U-Boot on a micro SD card |
| Second core | idle | idle |

If you come from a PC or from Linux:

| Expectation | On the X1000 |
|---|---|
| The south bridge needs a north bridge | a root port of the processor chip takes its place |
| SATA means AHCI | the firmware and AmigaOS use the IDE view of the same controller |
| A device tree means the tree is right | the tree of this firmware has errors that Linux corrects at boot; the firmware cannot be rebuilt, because its source is not available to the Linux developers |
| 4 GB of memory are 4 GB | AmigaOS uses 2 GB |

---

## FAQ

**Does AmigaOS use the second core?** No. How the scheduler deals with one core is described in [Tasks and Scheduling](../../03_exec/tasks_and_scheduling.md).

**Does it use the 64 bits?** No. AmigaOS is a 32-bit system on this machine, too. More is in [Programming the AmigaOne X1000](../../14_driver_development/machine_x1000.md#faq).

**How much memory makes sense?** 2 GB. More is addressed by the hardware and ignored by AmigaOS.

**Which sound and network cards came with the machine?** The guide names neither card. The firmware trees of two owners' machines and the firmware output in the AmigaOS wiki show a PCI network card with an RTL8139 chip; no source seen here names the sound card.

**Is the CompactFlash slot usable under AmigaOS?** Not documented. The firmware reads it, which is how most owners start Linux.

**Where is the Technical Reference Manual?** The vendor's guide places it in the `Documentation` drawer of the installation CD for this machine. Version 1.5 of December 2011 is also [on the web](https://amigaone.wordpress.com/wp-content/uploads/2014/11/x1000_trm.pdf). This article was written before it was found and is not yet checked against it.

---

## What Is Not Known

- Which root port serves the second x16 slot and each x1 slot, and with how many lanes; how many lanes connect the south bridge.
- The type of the Ethernet PHY, and whether the two 10-gigabit controllers lead anywhere.
- The address at which Xena answers on the local bus is not in the board manual. The example program `localbus.c` of the [AmigaOS wiki](https://wiki.amigaos.net/wiki/Writing_apps_for_Xena) uses 0xF4000000.
- The differences of board revisions before 2.1.

What is not known about addresses, interrupt numbers and components under AmigaOS is listed in [Programming the AmigaOne X1000](../../14_driver_development/machine_x1000.md#what-is-not-known).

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

- [Programming the AmigaOne X1000](../../14_driver_development/machine_x1000.md): the driver of each device, finding a device, open questions for drivers
- [AmigaOne X5000](../x5000/amigaone_x5000.md): the successor, block by block
- [PCI Express](../x5000/pcie.md): configuration space, byte order, interrupts of cards
- [Interrupts and Timers](../x5000/interrupts_and_timers.md): the same kind of interrupt controller on the X5000
- [Cores Compared](../../17_powerpc/cores_compared.md): the PA6T core beside the others
- [Boot by Machine](../../02_boot/boot_by_machine.md#amigaone-x1000-cfe-starts-the-same-file): CFE, `amigaboot.of`, the menu
- [Hardware Platforms](../../00_overview/hardware_platforms.md): all AmigaOS 4 machines and their history

[^cards]: A-EON Technology, [AmigaONE X1000 Quick Start Guide](https://intuitionbase.com/sites/default/files/2024-08/x1000_quickstartguide.pdf), pages 6, 10 and 12. That the PA6T was aimed at network and storage equipment is our reading of its I/O part, which has offload engines for TCP/IP, iSCSI, cryptography and RAID: P.A. Semi, Hot Chips 18, slide 9.
[^glance]: Processor, memory, connectors, slots, Xena and the 2 GB limit: Quick Start Guide, pages 6 to 12. Clock, level 1 cache sizes and the cache line of 64 bytes (`d-cache-line-size`) in the firmware's device tree ([linux-kernel, 2 July 2024](https://lkml.iu.edu/hypermail/linux/kernel/2407.0/03165.html)); the shared level 2 cache and the vector unit: P.A. Semi, Hot Chips 18, slides 9 and 10. USB count, serial ports, 7.1 audio and the Xena type: [AmigaOS wiki](https://wiki.amigaos.net/wiki/AmigaOne_X1000). SATA speed and codec: boot log on [linuxppc-dev, 9 July 2024](https://lists.ozlabs.org/pipermail/linuxppc-dev/2024-July/273933.html). The beta boards of August 2011: [Wikipedia](https://en.wikipedia.org/wiki/AmigaOne_X1000). Other dates, the idle second core and the list of releases: [Hardware Platforms](../../00_overview/hardware_platforms.md#amigaone-x1000) and [Release Matrix](../../16_updates/release_matrix.md). Machine type: `expansion/expansion.h`. The end of paging: [Virtual Memory and the Pager](../../03_exec/virtual_memory_pager.md).
[^soc]: P.A. Semi, Hot Chips 18, 2006, slide 9 (family) and slide 10 (block diagram of the PA6T-1682M).
[^bus0]: Device list of bus 0 from the boot log on [linuxppc-dev, 9 July 2024](https://lists.ozlabs.org/pipermail/linuxppc-dev/2024-July/273933.html) and from the firmware's tree; names from the PCI ID Repository. Registers in the configuration space: `pasemi_pci_getcfgaddr()` and its users in `arch/powerpc/platforms/pasemi/`, and the address 0xE00A3000 of the Ethernet controller in the tree. EEPROM and sensor: output of the firmware command `show devices` in the [AmigaOS wiki](https://wiki.amigaos.net/wiki/AmigaOne_X1000). The unused 10-gigabit controller: line `pasemi_mac 0000:00:15.0: no mac address in device tree, not configuring` of the boot log. Module placement: Quick Start Guide, page 11.
[^sb600]: Functions and device numbers: boot log and tree as above. Codec: line `autoconfig for STAC92HD700` of the same log; the entry `SND_PCI_QUIRK(0x1888, 0x1000, "AmigaOne X1000", …)` in Linux `patch_sigmatel.c`. The special case for bus 5: `sb600_set_flag()` in `arch/powerpc/platforms/pasemi/pci.c`. The 8259 pair at input 3: `nemo_init_IRQ()` in `setup.c`; the PC interrupt numbers: tree and boot log. AHCI: log line `set SATA to AHCI mode`. Clock: `nemo_init_rtc()` in `setup.c` registers a PC clock at the I/O ports 0x70 and 0x71, and the log shows `rtc_cmos`; that it sits in the south bridge is our reading. IDE view under AmigaOS: `Documentation/IDE/sb600sata_dev.doc` of the Final Edition.
[^eth]: Wiring: nodes `ethernet@14,3` and `mdio@0` of the tree; Linux `pasemi_mac.c` and `gpio_mdio.c`. The missing driver and the advice about the cable: Quick Start Guide, pages 6 and 12.
[^works]: The table in [Programming the AmigaOne X1000](../../14_driver_development/machine_x1000.md#which-driver-serves-which-block) and its sources.
[^slots]: Quick Start Guide, page 7; [Wikipedia, AmigaOne X1000](https://en.wikipedia.org/wiki/AmigaOne_X1000).
[^tree]: Bus numbers, the link of the graphics card (`limited by 2.5 GT/s PCIe x8 link at 0000:00:10.0`) and SATA speed: boot log on linuxppc-dev. PHY address: node `ethernet-phy@0` of the tree. One tree shows an RTL8139 network card at 06:05.0 and a second PCI card at 06:06.0, the other tree and its log show the network card at 06:06.0, and the `show devices` output in the AmigaOS wiki lists an RTL8139 as well; that is why bus 6 is read as the two PCI slots. Byte order: `in_le32()` and `out_le32()` in `arch/powerpc/platforms/pasemi/pci.c`.
[^sataunits]: Guide: Quick Start Guide, page 12. The machine of the boot log on [linuxppc-dev, 9 July 2024](https://lists.ozlabs.org/pipermail/linuxppc-dev/2024-July/273933.html) has optical drives at the first two ports and disks at the third and fourth (`ata1` to `ata4`), and the tree in the same mail has the nodes `atapi0.0` and `ide0.1` and the command `boot -fs=amigafs ide0.1:amigaboot.of`. The tree of 2 July 2024 has `ide0.0` and `atapi0.1`. Menu commands and the limit to two connectors: [AmigaOS wiki](https://wiki.amigaos.net/wiki/AmigaOne_X1000), whose `show devices` output also prints both drives as units of one "PCI IDE" device. That Linux port 1 is the connector "SATA 0" and port 3 is "SATA 2" is our assumption.
[^map]: `reg` and `ranges` of the nodes `memory`, `pxp`, `sdc`, `localbus` and `lpc` in the firmware's tree, and the root bus resources in the boot log. Reset register and board logic: `arch/powerpc/platforms/pasemi/setup.c`. UART and flash addresses: `show devices` in the [AmigaOS wiki](https://wiki.amigaos.net/wiki/AmigaOne_X1000). The 2 GB limit: Quick Start Guide, page 11. The two parts of 4 GB: lines `Early memory node ranges` of the boot log on linuxppc-dev. The 6 GiB: node `memory` in the tree of a machine with 8 GB, the one of 2 July 2024 and of `nemo.dts`.
[^xena]: Wires and units: `resources/xena.h` and `xenares.doc` of the SDK. Chip, cores, threads, clock, the share of the pins, voltages and tools: [AmigaOS wiki, Writing apps for Xena](https://wiki.amigaos.net/wiki/Writing_apps_for_Xena). JTAG adapter in the Xilinx PLD: a developer in the [Hyperion forum](https://forum.hyperion-entertainment.com/viewtopic.php?p=19248), February 2013. Connector, 64 lines and the first use: [Wikipedia](https://en.wikipedia.org/wiki/AmigaOne_X1000). That the resource contains no hardware access was seen in the file for the X5000: [AmigaOne X5000](../x5000/amigaone_x5000.md#unused-hardware).
[^irq]: Property `interrupts` of the nodes in the firmware's tree; input 3 from `nemo_init_IRQ()` in Linux `setup.c`. Frequencies: properties `clock-frequency`, `bus-frequency` and `timebase-frequency` of the CPU nodes and `clock-frequency` of the serial nodes; the boot log prints the same values. Xena: [Writing apps for Xena](https://wiki.amigaos.net/wiki/Writing_apps_for_Xena).
[^power]: `pas_restart()` and `pas_shutdown()` in Linux `arch/powerpc/platforms/pasemi/setup.c`. `acpires.doc` of the SDK; its presence in the kernels and the power button: [Kernel and DOS History](../../16_updates/kernel_dos_history.md#built-in-resources). Four seconds: Quick Start Guide, page 13.
[^x5000]: X5000 column: [AmigaOne X5000](../x5000/amigaone_x5000.md), [Boot by Machine](../../02_boot/boot_by_machine.md) and [Hardware Platforms](../../00_overview/hardware_platforms.md). X1000 column: the sections above. The errors of the tree and the missing firmware source: a Linux developer for this board, quoted in the [mail of 2 July 2024](https://lkml.iu.edu/hypermail/linux/kernel/2407.0/03165.html); the corrections are in `arch/powerpc/kernel/prom_init.c`.
