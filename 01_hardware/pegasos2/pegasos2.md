[← Home](../../README.md) · [Hardware](../README.md) · [Pegasos II](README.md)

# Pegasos II — The Board, Two Bridge Chips, Two PCI Buses, Interrupt Chain and Address Map

<!-- type: machine -->

> **Applies to**: Pegasos II (bplan, Genesi), board revisions 2B to 2B5; AmigaOS 4.1 up to Final Edition Update 3 runs on it. Nothing here was checked on a physical board. The hardware side rests on the maker's schematic, on a firmware listing of a real board, on the chip data sheet and on Linux; the AmigaOS side on the discs and on exec 54.30 running in the QEMU model

## Overview

The Pegasos II is a desktop mainboard of 2003 with a PowerPC processor on a plug-in card. bplan in Germany designed it and Genesi sold it, mainly for MorphOS and Linux. AmigaOS 4.1 came to it in January 2009, more than two years after the last board had been sold. This article describes the machine and its hardware: which chips it has, on which bus each of them sits, its slots and ports, the interrupt wiring, the address map, and what AmigaOS leaves unused. It is for owners, for people who compare this machine with another one, and for everybody who needs to know the board before reading a log or a driver.

The board looks like a PC of its time with the processor exchanged. Two large chips do nearly everything. The **system controller**, a Marvell Discovery II MV64361, connects the processor to memory and to two PCI buses and contains two Ethernet controllers. The **south bridge**, a VIA VT8231, is a chip made for PC boards: disk ports, USB, sound, a second Ethernet controller, and all the old PC ports from serial to floppy.

One part of the board stays idle under AmigaOS. The best network port of the board, the gigabit port, belongs to the Marvell chip and not to the PC part, and the AmigaOS discs carry no driver for it. The same holds for FireWire.

Which AmigaOS driver serves which part and how a program finds a device is the subject of [Programming the Pegasos II](../../14_driver_development/machine_pegasos2.md). How this machine starts is described in [Boot by Machine](../../02_boot/boot_by_machine.md#pegasos-ii-open-firmware-and-a-file-named-amigabootof), its history in [Hardware Platforms](../../00_overview/hardware_platforms.md#pegasos-ii), its processors in [PowerPC for AmigaOS 4](../../17_powerpc/powerpc_for_os4.md).

---

## At a Glance

| Property | Pegasos II[^glance] |
|---|---|
| Maker, year | designed by bplan GmbH, sold by Genesi; announced for October 2003, last boards sold in November 2006 |
| Processor | on a card: PowerPC 750CXe (G3) at 600 MHz or MPC7447 (G4) at 1.0 GHz; bus clock 133 MHz |
| Cores | one. The connector and the system controller are laid out for two processors; a card with two is not documented |
| Cores used by AmigaOS | one |
| FPU, vector unit | FPU on both; AltiVec only on the G4 card |
| Memory | two sockets for 184-pin DDR modules, "266 MHz". Maximum: 2 GB by a forum report that Wikipedia cites; no figure from the maker was found |
| Graphics | none on the board; a card in the AGP slot or in a PCI slot |
| Storage ports | two ATA100 channels (four drives), one floppy connector |
| USB | USB 1.1 only: two sockets at the back, one header for the front, one pair of pins in the AGP slot |
| Network | 10/100 Mbit/s (in the VT8231) and gigabit (in the MV64361), one socket each |
| Audio | AC97 with a Sigmatel STAC9766 codec: line out, microphone, optical S/PDIF; game and MIDI port |
| FireWire | VIA VT6306, three ports of 400 Mbit/s |
| Slots | one AGP slot, three PCI slots (32 bit, 33 MHz), one of them with a riser connector |
| Old PC ports | serial, parallel, PS/2 keyboard and mouse, infrared header |
| Firmware | Open Firmware, built on SmartFirmware, in a flash chip |
| AmigaOS | 4.1 (31 January 2009), its Updates, Final Edition (2014) and FE Updates 1 to 3; machine type 5 |

What sets the board apart from the other AmigaOS 4 machines:

- **The processor is a card.** The same board runs with a G3 or a G4, so a program cannot conclude from "Pegasos II" that AltiVec exists.
- **Two host bridges.** The AGP slot is not a slot of the PCI bus. It is a second PCI bus of its own, at 66 MHz, and both buses count their devices from 0.
- **Open Firmware.** It is the only board with this firmware that AmigaOS 4 supports, and the kernel carries `openfirmware.resource`, the interface to the firmware's device tree.
- **Two Ethernet ports, one usable.** The installer of the Final Edition knows only the 10/100 port.
- **FireWire without a driver.** No driver for the VT6306 was found in any AmigaOS package that was compared for this knowledge base.
- **Two interrupt controllers in a chain**, of which the PC part does the work: see [Interrupts](#interrupts-two-controllers-in-a-chain).

---

## What Is on the Board

The schematic of the last revision, 2B5, is public. Its first sheet gives the structure: the processor card, the system controller (the sheet is named "Spider") and around it memory, the AGP slot, the PCI part and two Ethernet ports.[^schem]

```mermaid
flowchart LR
    CPU["Processor card<br/>750CXe or 7447"]
    subgraph MV["MV64361 system controller, registers at 0xF1000000"]
        BUS["CPU bus, 133 MHz"]
        DDR["DDR memory controller"]
        P0["PCI_0, 66 MHz"]
        P1["PCI_1, 33 MHz"]
        GE["2 Ethernet controllers"]
        TW["I2C"]
        IC["Interrupt controller,<br/>multi-purpose pins"]
    end
    CPU --- BUS
    DDR --- DIMM["2 DDR sockets"]
    P0 --- AGP["AGP slot"]
    P1 --- FW["VT6306 FireWire"]
    P1 --- SL["3 PCI slots"]
    P1 --- SB["VT8231 south bridge"]
    GE ---|"port 1"| PHY["88E1111 transceiver,<br/>gigabit socket"]
    GE ---|"port 0"| OPT["Option connector,<br/>no transceiver"]
    TW --- EE["24Cxx EEPROM"]
    IC --- IRQ["PCI interrupt lines,<br/>request of the south bridge"]
```

*The system controller side. Everything to the right of the box hangs on one of its interfaces; the south bridge is just one more device on PCI_1. How the interrupt lines run is shown [below](#interrupts-two-controllers-in-a-chain).*

### The System Controller

The MV64361 belongs to a family of three chips. Its data sheet gives it two 32-bit PCI interfaces, two Ethernet controllers for 10, 100 and 1000 Mbit/s, a DDR memory controller with four chip selects, a device bus for ROMs, two serial controllers (MPSC, Multi-Protocol Serial Controller), I²C, four timers, an interrupt controller, 2 Mbit of static memory and 32 multi-purpose pins. It supports the bus of the 750 and 74xx processors with one or two processors.[^ds]

The board uses a part of that:[^mvboard]

| Interface of the chip | Use on the Pegasos II |
|---|---|
| CPU bus | to the card connector, with the signals for two processors |
| Memory controller | two DDR sockets, two chip selects each |
| PCI_0 | the AGP slot and nothing else |
| PCI_1 | FireWire controller, three PCI slots, south bridge |
| Ethernet port 1 | Marvell 88E1111 transceiver (PHY), gigabit socket |
| Ethernet port 0 | a connector for an optional second transceiver; none on the board |
| I²C | one EEPROM of the 24Cxx kind |
| Multi-purpose pins 0 to 11, 16, 17 | request and grant lines of the two PCI buses |
| Multi-purpose pins 12 to 15 | the four PCI interrupt lines |
| Multi-purpose pin 31 | the interrupt request of the south bridge |
| Device bus | only resistors that set options at reset; no ROM |
| Serial controllers | no pins. They would need multi-purpose pins, and none is wired for them |

The last two lines are our reading of sheet 2 of the schematic. They explain two things that surprise at first: the firmware does not sit at the system controller, and the serial port of the board is a PC port.

### The South Bridge

```mermaid
flowchart LR
    P1["PCI_1 of<br/>the MV64361"]
    subgraph VT["VT8231, PCI devices 12 and 13"]
        ISA["Function 0: ISA bridge,<br/>super I/O, clock, 2 x 8259"]
        IDE["Function 1: IDE"]
        USB["Functions 2, 3: USB 1.1"]
        PM["Function 4: power<br/>management, SMBus"]
        AC["Functions 5, 6:<br/>AC97 audio, modem"]
        LAN["Device 13: Ethernet"]
    end
    P1 --- VT
    ISA --- FL["Flash chip: firmware"]
    ISA --- LEG["Serial, parallel, floppy,<br/>PS/2, infrared, game, MIDI"]
    IDE --- ATA["2 ATA100 connectors"]
    USB --- UP["4 ports"]
    PM --- SMB["Memory module data,<br/>clock generator"]
    AC --- COD["STAC9766 codec"]
    LAN --- RTL["RTL8201 transceiver,<br/>10/100 socket"]
```

*The south bridge side. One chip, one PCI connection, two device numbers.*

The VT8231 appears on the bus as device 12 with seven functions, and its Ethernet controller as device 13. The firmware of a real board lists them like this:[^tree]

| Device.function | Vendor:device | What it is | Firmware node |
|---|---|---|---|
| 12.0 | 1106:8231 | bridge to the ISA bus, with the super I/O part | `isa@C` |
| 12.1 | 1106:0571 | IDE controller, two channels | `ide@C,1` |
| 12.2, 12.3 | 1106:3038 | two USB 1.1 controllers (UHCI, Universal Host Controller Interface) | `usb@C,2`, `usb@C,3` |
| 12.4 | 1106:8235 | power management | `other@C,4` |
| 12.5 | 1106:3058 | AC97 audio | `sound@C,5` |
| 12.6 | 1106:3068 | AC97 modem | `pci1106,3068@C,6` |
| 13.0 | 1106:3065 | Ethernet, "VT6102 Rhine II" | `ethernet@D` |

Behind function 0 lie the devices without a PCI number. The firmware describes them as children of the ISA node, with the port numbers of a PC:

| Device | I/O port | ISA interrupt |
|---|---|---|
| Serial port | 0x2F8 | 3 |
| Keyboard controller (8042), PS/2 | 0x60 | 1 |
| Clock with battery (RTC, real-time clock) | 0x70 | 8 |
| Timer (8254) | 0x40 | none listed |
| Floppy controller | 0x3F0 | 6 |
| Parallel port | 0x3BC | 7 |

The flash chip with the firmware hangs on the ISA side of the south bridge as well: sheet 25 of the schematic connects its chip select, read and write lines to the VT8231. According to the data sheet of the VT8231, the chip selects this ROM for PCI memory addresses 0xFFF80000 to 0xFFFFFFFF, and for further ranges below when a configuration register enables them.

How the processor's first instruction after reset reaches a ROM that lies behind a PCI bus is not stated in the sources read here. One piece is visible: the MV64361 can load register values from a serial EEPROM on its I²C bus before the processor starts, and the board has such an EEPROM. Whether its contents send the boot addresses to PCI_1 was not verified.[^flash]

The four USB ports are distributed oddly. Two go to the sockets at the back, one to the front panel header, and one to the USB pins of the AGP connector, where no ordinary graphics card uses it. That is how the vendor's page arrives at three ports for a chip that has four.[^usb]

The clock generator is a chip that the firmware sets through SMBus to choose the bus clock. The 2B5 schematic shows an ICS9248-151. The boot text of a real board says "Reading W83194", a part of another maker. That listing does not state the board revision (the second listing, from another board, reports 2B), so the difference may lie in the revision or in the name the firmware prints; it was not resolved.[^clockgen]

---

## Buses and Slots

<img src="assets/pegasos2_pci_buses.svg" width="960" alt="Two bus lanes. On the 33 MHz bus: host bridge as device 0, VT6306 FireWire as device 1, three PCI slots as devices 5, 6 and 7, the VT8231 south bridge with seven functions as device 12 and its Ethernet controller as device 13. On the 66 MHz bus: host bridge as device 0 and the AGP slot as device 8. Each bus has its own memory and I/O window">

*Both buses start at device 0 with the same host bridge. A device is identified by bus and number together, never by the number alone.*[^buses]

The firmware names the buses after the start of their memory windows, `/pci@80000000` and `/pci@C0000000`. The numbering of the three sources does not agree, which is worth knowing before reading a log:

| | 33 MHz bus with slots and south bridge | 66 MHz bus with the AGP slot |
|---|---|---|
| Marvell data sheet, schematic | PCI_1 | PCI_0 |
| Firmware, `pci-bridge-number` | 0 | 1 |
| Firmware node | `/pci@80000000` | `/pci@C0000000` |

Which bus numbers AmigaOS assigns was not recorded on the emulated machine.

### The AGP Slot

AGP (Accelerated Graphics Port) is electrically a PCI bus with one slot, a faster clock and some extra lines. The Pegasos II implements the first part only. The slot is the single device of interface PCI_0, which runs at 66 MHz; the firmware reports the clock as 66,666,666 Hz. The side-band address lines, the strobes for the faster AGP transfer rates and the pipelining signals of the connector end unconnected on the top sheet of the schematic. A graphics card therefore works here as a 66 MHz PCI device. A small logic chip and a multiplexer sit between the controller and the slot; the schematic names them "AGPPATCH" and "AGPMUX". The multiplexer can exchange address lines 16 and 24 on their way to the slot, and the logic chip, which watches the bus control signals, switches it. The schematic does not say why. Our conclusion: an AGP connector has no select pin, and an AGP card takes its select from address line 16, while the system controller drives line 24 for device 8 and would drive line 16 for device 0, its own number. Exchanging the two lines during configuration access makes the card answer as device 8, the number under which the firmware lists it.[^agp]

### PCI Slots and Device Numbers

The schematic numbers the PCI slots 2, 3 and 4 and gives each device its select line. The device number is the number of that address line minus 16: the data sheet of the MV64361 has a table for it, in which device 0 selects line 16 and device 15 line 31. The firmware listing agrees for the two soldered devices (FireWire on line 17 is device 1, the south bridge on line 28 is device 12). For the slots the numbers follow from the schematic and that table; they are derived, not observed, since no listing with a card in a PCI slot was found.

| Device | Select line | Device number | Its pin INTA goes to line |
|---|---|---|---|
| VT6306 FireWire | AD17 | 1 | D |
| PCI slot 4 | AD21 | 5 (derived) | D |
| PCI slot 3 | AD22 | 6 (derived) | C |
| PCI slot 2, also the riser connector | AD23 | 7 (derived) | B |
| VT8231 | AD28 | 12 | A to D, by function |
| AGP slot, on the other bus | AD24 at the controller, exchanged with AD16 before the slot (see above) | 8 | A |

A card in slot 4 shares its interrupt line with the FireWire controller. The schematic notes that the select lines of the slots break the riser card specification on purpose, to stay compatible with the first board revision, while the interrupt lines follow it.

---

## Interrupts: Two Controllers in a Chain

The board has two interrupt controllers, and the old one does the work. Inside the VT8231 are the two 8259 controllers of a PC with their 15 inputs. Inside the MV64361 is a controller of its own with 64 causes. They are connected in a chain:[^irq]

```mermaid
flowchart TB
    ISA["ISA devices:<br/>keyboard 1, serial 3, floppy 6,<br/>parallel 7, clock 8"] --> PIC
    PCI["PCI interrupt lines A to D"] --> PIC["2 x 8259 inside the VT8231"]
    PCI --> GPP["MV64361, pins 12 to 15"]
    MVI["Ethernet and other blocks<br/>of the MV64361"] -->|"its pins INT1# and INT0#,<br/>wired to lines A and B"| PCI
    PIC -->|"INTR"| P31["MV64361, pin 31"]
    P31 --> MIC["Interrupt controller<br/>of the MV64361"]
    GPP --> MIC
    MIC -->|"through a transistor"| CPU["Processor: external interrupt"]
    CPU -.->|"read 0xF1000CB4:<br/>which 8259 input?"| MIC
```

*Solid arrows are wires of the schematic. The dotted arrow is the read access with which software asks for the pending interrupt.*

Four facts are behind the picture.

- The PCI interrupt lines reach **both** chips: pins 12 to 15 of the system controller and the four PCI inputs of the south bridge.
- The south bridge's single interrupt output does not go to the processor. It goes to pin 31 of the system controller, whose output drives the processor's interrupt input.
- The system controller has two interrupt outputs meant for PCI, and both end on the PCI interrupt lines of the board: the one of PCI_1 on line A, the one of PCI_0 on line B. So an interrupt of the gigabit port can travel out of the Marvell chip, into the 8259 of the south bridge, and back into the Marvell chip. Linux gives the gigabit port ISA interrupt 9, which fits this path; that the firmware routes line A to interrupt 9 is our conclusion, not a value read from a board.
- To learn which input of the 8259 is active, software reads the address 0xF1000CB4. The data sheet calls this register "PCI_1 Interrupt Acknowledge": the system controller runs an interrupt acknowledge cycle on PCI_1, and the south bridge answers with the number. The firmware publishes the address in the property `8259-interrupt-acknowledge`.

Linux treats the 8259 pair as the only interrupt controller of the machine. What the real firmware sets in the controllers was not read from a board. What AmigaOS does with them is described in [Interrupts under AmigaOS](../../14_driver_development/machine_pegasos2.md#interrupts-under-amigaos).

---

## Address Map

The firmware of a real board reports these ranges; the last two lines come from other sources, as marked.[^map]

| CPU address | Size | What |
|---|---|---|
| 0x00000000 | size of the modules | memory |
| 0x80000000 | 1 GiB | memory of cards on the 33 MHz bus |
| 0xC0000000 | 512 MiB | memory of the card in the AGP slot |
| 0xF1000000 | 64 KiB | registers of the MV64361 |
| 0xF2000000 | 256 KiB | static memory inside the MV64361. Linux switches it on at this address for the gigabit driver; the firmware leaves it off |
| 0xF8000000 | 64 KiB | I/O ports of the AGP bus |
| 0xFE000000 | 64 KiB | I/O ports of the 33 MHz bus, the ISA ports among them |
| 0xFFF00000 | 512 KiB | firmware ROM, as the QEMU model places it. On a board the VT8231 selects the flash chip for 0xFFF80000 to 0xFFFFFFFF, and for more when configured |

An I/O port is therefore a memory address for this processor: port 0x2F8 of the serial chip is the byte at 0xFE0002F8. And port numbers are not unique. On the listed board, the IDE controller had its first range at port 0x1000 of the 33 MHz bus and the graphics card its range at port 0x1000 of the AGP bus, 0xFE001000 and 0xF8001000 for the processor.

A few registers that software for this board needs; the offsets of the first five are those of the data sheet:

| Address | Name | R/W | Description |
|---|---|---|---|
| `0xF1000C78` | PCI_1 configuration address | R/W | selects bus, device, function and register for the 33 MHz bus |
| `0xF1000C7C` | PCI_1 configuration data | R/W | the selected configuration register |
| `0xF1000CF8` | PCI_0 configuration address | R/W | the same for the AGP bus |
| `0xF1000CFC` | PCI_0 configuration data | R/W | the selected configuration register |
| `0xF1000CB4` | PCI_1 interrupt acknowledge | R | reading returns the pending input of the 8259 |
| `0xFE0004D0`, `0xFE0004D1` | edge or level, per ISA interrupt | R/W | ISA ports of the VT8231; one bit per interrupt 0 to 15. The chip ignores them until a configuration bit enables them |

**Byte order.** The processor is big-endian. PCI devices are little-endian, and so are the registers of the MV64361: its data sheet says they are always kept in little-endian order, and QEMU's model and the Linux code treat them so. What that means for a driver is shown in [Programming the Pegasos II](../../14_driver_development/machine_pegasos2.md#4-card-registers-read-without-a-swap).

---

## What Works under AmigaOS

"Yes" means that a driver was found in the packages of AmigaOS that were compared for this knowledge base; "none found" does not mean that no driver exists anywhere. The names of the drivers and the details are in [Which Driver Serves Which Block](../../14_driver_development/machine_pegasos2.md#which-driver-serves-which-block).[^drivers]

| Part | Supported | Remarks |
|---|---|---|
| Disks at the two ATA100 channels | yes | |
| USB 1.1 | yes | USB 2.0 only with a card in a PCI slot |
| Sound (AC97) | yes | on the emulated board the codec did not answer |
| 10/100 Ethernet | yes | not run here: the emulated board has another network card |
| Gigabit Ethernet | none found | |
| FireWire | none found | |
| Graphics card in the AGP slot or a PCI slot | yes | Radeon and Voodoo drivers on the disc for this machine, no RadeonHD driver |
| PS/2 keyboard and mouse, parallel port | yes | |
| Serial port, clock | yes | both had errors before FE Update 1 |
| Game port, MIDI | none found | |
| Infrared, AC97 modem | none found | |
| Floppy | none | the Kickstart has no floppy driver |

---

## Compared with Other Machines

| | Pegasos II | Pegasos (first version) | AmigaOne XE | AmigaOne X5000[^comp] |
|---|---|---|---|---|
| Processor | G3 or G4 on a card | G3 on a card | on a module | P5020 or P5040, soldered |
| System controller | Marvell MV64361 | Mai Logic Articia S | Mai Logic Articia S | inside the processor chip |
| South bridge | VIA VT8231 | VIA VT8231 | VIA 686B | none |
| Memory | DDR | SDRAM (PC133) | not checked here | DDR3 |
| Disk ports | IDE | IDE | IDE | SATA |
| Network on board | 10/100 and gigabit | 10/100 | Ethernet; speed not checked here | gigabit |
| Graphics slot | AGP, wired as 66 MHz PCI | not checked here | AGP | PCI Express x16 |
| Firmware | Open Firmware | Open Firmware | U-Boot | U-Boot |
| AmigaOS 4 | yes, from 4.1 | no; the SDK has no machine type for it | yes, from 4.0 | yes, from 4.1 FE |

The first Pegasos is, in the words of the QEMU documentation, "mostly the same" board with the north bridge of the AmigaOne; the Pegasos II was the redesign that got rid of that chip. Against the X5000 the difference is one of generation: the Pegasos II spreads over a dozen PCI functions what the X5000 has in one chip, and the X5000 has no ISA port left at all.

The board under the systems it can run:

| System[^compos] | On-board gigabit port | On-board FireWire | Remarks |
|---|---|---|---|
| AmigaOS 4.1 | no driver found | no driver found | arrived in 2009, after the end of production |
| MorphOS | not examined | not examined | the system the board was sold for; Genesi was its main sponsor |
| Linux | supported: the kernel sets up port 1 of the MV64361 for its `mv643xx_eth` driver | not examined | treats the machine as a CHRP system; in 2004 a guide of Freescale still said that the port "currently has no driver" |
| AmigaOS 3.x, AROS | – | – | AmigaOS 3.x does not run on PowerPC; AROS was not examined |

If you come from a PC or from Linux:

| Expectation[^analog] | On the Pegasos II |
|---|---|
| North bridge and south bridge | the same division; the north bridge is called system controller and also contains Ethernet |
| BIOS | Open Firmware with a Forth prompt; it can run the x86 ROM of a graphics card in an emulator |

---

## FAQ

**Does AmigaOS 4 use the gigabit port?** No driver for it was found on the discs and in the updates that were compared, and the installer does not offer one. Whether a driver from another source exists was not researched.

**Does FireWire work?** No driver for the VT6306 was found in the same packages.

**G3 or G4?** The packages contain one kernel for this machine, and both cards were sold with the board; a run on a G3 was not made here, not even in the emulator. Only the G4 has AltiVec, which graphics.library uses when it is present.

**Were there other processor cards?** Two are documented: the 750CXe at 600 MHz and the MPC7447 at 1 GHz. In February 2004 Genesi announced that the G4 card would change to the 7447A once that processor was available; whether such cards were delivered was not found. No source for a card with a 750FX or 750GX was found, although the system controller supports the 750FX.[^cards]

**How much memory can I install?** The board has two DDR sockets. A maximum of 2 GB is reported in a forum thread that Wikipedia cites, together with the statement that both sockets can be used at once only on revision 2B5. Neither was verified here, and QEMU's model refuses more than 2 GiB. What AmigaOS can use of it is a separate question: see [Virtual Memory and the Pager](../../03_exec/virtual_memory_pager.md).

**Can I use USB 2.0?** Not with the board alone; the VT8231 has USB 1.1 controllers only. The Kickstart contains `ehci.usbhcd`, which serves a USB 2.0 card in a PCI slot.

**Is the AGP slot slower than on a PC?** It transfers data as a 66 MHz PCI bus, since the lines for the faster AGP modes are not connected. No measurement under AmigaOS is known to us.

**Why does the firmware show two devices named `host`?** Each of the two PCI buses has the system controller as its device 0.

**Can I still buy AmigaOS for this board?** Since September 2025 the Final Edition for the Pegasos II has been sold as a download; see [Hardware Platforms](../../00_overview/hardware_platforms.md#pegasos-ii).

---

## What Is Not Known

- The device numbers of cards in the PCI slots as seen on a real board. The numbers 5, 6 and 7 are derived from the schematic and the data sheet.
- How the reset vector of the processor reaches the flash chip behind the south bridge, and the equations of the logic chip at the AGP slot, which would confirm why lines 16 and 24 are exchanged.
- The largest memory configuration that the maker supported.
- Whether a card with two processors, or with a 7447A, was ever delivered. The connector and the chip allow two processors.
- The state in which the firmware leaves the MV64361: which windows, which interrupt masks. The values in QEMU's model are marked there as possibly specific to the board.

Open questions about the kernel and the drivers are listed in [Programming the Pegasos II](../../14_driver_development/machine_pegasos2.md#what-is-not-known-about-the-software).

---

## References

- bplan GmbH, *Pegasos II* schematic, revision 2B5, 32 sheets, published by Genesi: [powerdeveloper.org](https://www.powerdeveloper.org/platforms/pegasos/schematics), [archived copy](https://web.archive.org/web/20260723055851/https://www.powerdeveloper.org/platforms/pegasos/schematics)
- Firmware listings of two real boards (G3 and G4, revision 2B, firmware of 10 August 2004), files `PegasosII_OFW-Tree.txt` and `PegasosII_OFW-Dump.txt` at the [Pegasos II page of the qmiga project](https://codeberg.org/qmiga/pages/wiki/SubprojectPegasos2)
- Marvell, *MV64360/1/2 System Controller for PowerPC Processors*, data sheet MV-S100614-00, revision B, 2003
- VIA Technologies, *VT8231 South Bridge*, data sheet, revision 2.32 of 10 May 2004
- Linux: [`arch/powerpc/platforms/chrp/pegasos_eth.c`](https://github.com/torvalds/linux/blob/master/arch/powerpc/platforms/chrp/pegasos_eth.c), [`setup.c`](https://github.com/torvalds/linux/blob/master/arch/powerpc/platforms/chrp/setup.c) and [`pci.c`](https://github.com/torvalds/linux/blob/master/arch/powerpc/platforms/chrp/pci.c) in the same directory
- QEMU: [documentation of the machine](https://www.qemu.org/docs/master/system/ppc/amigang.html); sources `hw/ppc/pegasos.c` (`pegasos2.c` in older releases), `hw/pci-host/mv64361.c`, `pc-bios/dtb/pegasos2.dts`
- [BBoot](https://codeberg.org/qmiga/bboot), `brd_pegasos2.c`: what the loader sets up for AmigaOS when the firmware is missing
- Genesi, *Pegasos Device Tree Supplement* of 18 October 2007, from powerdeveloper.org
- Freescale, application note [AN2666](https://www.nxp.com/docs/en/application-note/AN2666.pdf), *Genesi Pegasos II Setup*, 2004
- [amigaos.net: Pegasos II](https://amigaos.net/hardware/36/pegasos-ii)
- OSNews, [Genesi Selects Motorola 7447A CPU for Upcoming Pegasos G4 line](https://www.osnews.com/?p=6162), 25 February 2004
- SDK 54.25: `expansion/expansion.h`, `interfaces/openfirmware.h`

## See Also

- [Programming the Pegasos II](../../14_driver_development/machine_pegasos2.md): drivers, finding a device, example, pitfalls
- [Boot by Machine](../../02_boot/boot_by_machine.md): Open Firmware, `amigaboot.of` and the boot commands of this machine
- [Hardware Platforms](../../00_overview/hardware_platforms.md): history and the other AmigaOS 4 machines
- [AmigaOne X5000](../x5000/amigaone_x5000.md): the same kind of description for a board built around one chip
- [Final Edition and Update 1](../../16_updates/final_edition_and_update1.md#the-pegasos-ii-disc): the files of the disc for this machine

[^glance]: Maker, dates and processors: [Hardware Platforms](../../00_overview/hardware_platforms.md#pegasos-ii) with its sources. Processor, bus clock and time base also from the firmware listings of two real boards (750CXe at 599,999,994 Hz, 74x7 at 999,999,990 Hz, bus 133,333,333 Hz). Ports, slots and memory type: [amigaos.net](https://amigaos.net/hardware/36/pegasos-ii) and the schematic. Two processors: the data sheet of the MV64361 and the signal pairs on sheets 1 and 7 of the schematic, whose file calls the board a "dual PowerPC mainboard". Memory maximum: [Wikipedia](https://en.wikipedia.org/wiki/Genesi_Pegasos), which cites a forum thread. Codec and FireWire chip: sheets 14 and 30 of the schematic. One core under AmigaOS and machine type 5: `GCIT_NumberOfCPUs` and the kernel's log on the emulated board with exec 54.30; `expansion/expansion.h`. AmigaOS versions: [Release Matrix](../../16_updates/release_matrix.md).
[^schem]: bplan, *Pegasos II* schematic 2B5, sheet 1 ("Top Level Pegasos"). The diagram is our summary of sheets 1, 2, 5, 6 and 13.
[^ds]: Marvell, data sheet MV-S100614-00 revision B, feature list on its first pages. The serial controllers share the multi-purpose pins: section on the MPSC in the same document.
[^mvboard]: Schematic 2B5, sheet 2 ("Marvell System Controller"): pin names and the nets on them. Sheet 1 connects the sheet "Giga" with the 88E1111 (sheet 5) to port 1 and the sheet "GigaOption" with a bare connector (sheet 6) to port 0. Linux agrees: `pegasos_eth.c` sets up port 1 with transceiver address 7. That no serial controller has pins is our conclusion from the pin list; the data sheet says that the serial controllers are multiplexed on the multi-purpose pins.
[^tree]: `PegasosII_OFW-Tree.txt`: commands `ls`, `.properties` and `show-pci-full` at the firmware prompt of a board with a 750CXe. The ISA children with ports and interrupts are in `PegasosII_OFW-Dump.txt`, from a board with a G4, and in QEMU's `pegasos2.dts`, which was written after such a listing. Functions, device numbers of the chip and its four USB ports on two controllers agree with the data sheet of the VT8231 (register chapters "Device 0 Function 0" to "Function 6" and "Device 1 Function 0 - LAN").
[^flash]: Schematic 2B5, sheets 25 ("VT8231 ATA100 + Flash Memory") and 26 ("Flash Memory Options"). ROM addresses: VT8231 data sheet, pin ROMCS# and register "BIOS ROM Decode Control" of function 0. Serial EEPROM: Marvell data sheet, section 27.3 "Serial ROM Initialization", and the part "24CXX" on sheet 2 of the schematic. QEMU maps a ROM of 512 KiB at 0xFFF00000 directly and so does not answer the question.
[^usb]: Schematic 2B5, sheets 32, 18, 1 and 4: ports 1 and 3 to the stacked socket, port 2 to the front panel, port 0 to the AGP connector. Three ports: [amigaos.net](https://amigaos.net/hardware/36/pegasos-ii). Freescale's AN2666 describes two sockets at the back and one connected socket at the front.
[^clockgen]: Schematic 2B5, sheet 8 ("Clock Generator ICS9248-151", "frequency selection by software via I²C"). Boot text at the top of `PegasosII_OFW-Tree.txt`, from the board with the 750CXe: "Reading W83194", then "Setting Front Side Bus to 133MHz". Revision "2B": root node in `PegasosII_OFW-Dump.txt`, from the board with the G4. The qmiga page names the W83194 as well.
[^buses]: Device numbers 0, 1, 12, 13 and 8, vendor and device numbers, clocks and windows: `PegasosII_OFW-Tree.txt`. Select lines and interrupt lines: schematic 2B5, sheet 13 ("PCI Top Level") with its two tables. Device numbers 5, 6 and 7 are derived, see the text; the rule is table 48, "Device Number to IDSEL Mapping", of the Marvell data sheet.
[^agp]: Schematic 2B5, sheet 1: the ports for side-band addressing, strobes, status and pipelining of the sheet "AGP" carry the mark for "not connected". Sheet 2 shows the 66 MHz enable pin of PCI_0 tied high and that of PCI_1 tied to ground, and the parts "AGPMUX" (a multiplexer between the controller's lines 16 and 24 and the slot's lines 16 and 24) and "AGPPATCH" (a programmable logic chip with the bus control signals as inputs and the multiplexer's select as an output). Select of an AGP card from line 16: stated in an Intel design guide for AGP boards, of which only an excerpt was read; the AGP specification itself was not opened; the explanation of the exchange is our conclusion. Line 24 for device 8: table 48 of the Marvell data sheet. Clock: property `clock-frequency` of `/pci@C0000000` in the firmware listing.
[^irq]: Wires: schematic 2B5, sheets 1, 2 and 13 (nets INTR, INTR_IN, INTR_OUT, PINTA to PINTD; pins INT1# on PINTA and INT0# on PINTB; the note "Southbridge is INT Controller"). Interrupt acknowledge register: Marvell data sheet, table 410. The 64 causes: `hw/pci-host/mv64361.c` in QEMU, after the data sheet. Address: property `8259-interrupt-acknowledge` of `/pci@80000000` in the firmware listing. Linux: `chrp/setup.c` takes the 8259 as the only controller on a Pegasos and reads that property; `pegasos_eth.c` gives the port interrupt 9. Routing on the emulated board: `hw/ppc/pegasos.c` and the log of BBoot.
[^map]: Windows and interrupt acknowledge address: `PegasosII_OFW-Tree.txt`. Registers at 0xF1000000 and the static memory at 0xF2000000: `pegasos_eth.c` in Linux, whose function `Enable_SRAM` switches the memory on; Linux maps 16 KiB of the registers, QEMU models 64 KiB. Configuration and interrupt acknowledge registers: Marvell data sheet, tables 408 to 410, and `hw/ppc/pegasos.c` in QEMU; little-endian registers: section 9.16 of the data sheet. The two ports at 0x4D0: `brd_pegasos2.c` of BBoot and the VT8231 data sheet, function 0. ROM: `hw/ppc/pegasos.c`. The two devices at port 0x1000: the `assigned-addresses` of `ide@C,1` and `display@8` in the listing.
[^drivers]: File names and versions: the Final Edition disc for the Pegasos II and its `install.py`, see [Final Edition and Update 1](../../16_updates/final_edition_and_update1.md#the-pegasos-ii-disc), and [Drivers and Network History](../../16_updates/drivers_network_history.md). Loaded modules and their messages: boot log of exec 54.30 on the emulated board. Time base: firmware listing and `timer.device` on the emulated board. Floppy: [Classic and Native](../../00_overview/classic_and_native.md). `gameport.device`: [AmigaInput](../../09_devices/amigainput.md). The shared audio device number: firmware listing, which prints "VT82C686A/B" for function 12.5.
[^comp]: First Pegasos: [QEMU documentation](https://www.qemu.org/docs/master/system/ppc/amigang.html) and `hw/ppc/pegasos.c` for the chips, [Wikipedia](https://en.wikipedia.org/wiki/Genesi_Pegasos) for processor, memory and network; machine types in `expansion/expansion.h`. AmigaOne XE: [Hardware Platforms](../../00_overview/hardware_platforms.md#amigaone-se-xe-and-micro-a1). X5000: [AmigaOne X5000](../x5000/amigaone_x5000.md).
[^compos]: Linux: `pegasos_eth.c`, `chrp/setup.c`; Freescale AN2666, section 3, of July 2004. MorphOS and Genesi: [Hardware Platforms](../../00_overview/hardware_platforms.md#pegasos-ii).
[^analog]: Firmware and its x86 emulator: [qmiga page](https://codeberg.org/qmiga/pages/wiki/SubprojectPegasos2) and the boot text in `PegasosII_OFW-Tree.txt`, which reports the cycles used for the graphics ROM. Configuration registers: `hw/ppc/pegasos.c`. Interface to the tree under AmigaOS: `interfaces/openfirmware.h`.
[^cards]: The two cards: [amigaos.net](https://amigaos.net/hardware/36/pegasos-ii), the page of the schematic at powerdeveloper.org and the firmware listings (750CXE; 74x7 with processor version 0x80020101, the number of the 7447 and 7457, not of the 7447A). Announcement: OSNews of 25 February 2004, see References. 750FX: list of supported processors on the first page of the Marvell data sheet.
