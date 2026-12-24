[← Home](../README.md) · [Hardware](README.md)

# Pegasos II — Board, Two PCI Buses, Interrupt Cascade and the Driver of Each Device

<!-- type: concept -->

> **Applies to**: Pegasos II (bplan, Genesi), board revisions 2B to 2B5, with AmigaOS 4.1 up to Final Edition Update 3. Nothing here was checked on a physical board. The hardware side rests on the maker's schematic, on a firmware listing of a real board, on the chip data sheet and on Linux; the AmigaOS side on the discs and on exec 54.30 running in the QEMU model

## Overview

The Pegasos II is a desktop mainboard of 2003 with a PowerPC processor on a plug-in card. bplan in Germany designed it and Genesi sold it, mainly for MorphOS and Linux. AmigaOS 4.1 came to it in January 2009, more than two years after the last board had been sold. This article describes the board as the operating system sees it: which chips it has, on which bus each of them sits, which AmigaOS driver serves it, and what AmigaOS leaves unused. It is for people who write or debug drivers, read boot logs, or compare this machine with another one.

The board looks like a PC of its time with the processor exchanged. Two large chips do nearly everything. The **system controller**, a Marvell Discovery II MV64361, connects the processor to memory and to two PCI buses and contains two Ethernet controllers. The **south bridge**, a VIA VT8231, is a chip made for PC boards: disk ports, USB, sound, a second Ethernet controller, and all the old PC ports from serial to floppy.

That PC heritage decides how drivers work here. Almost every device is a PCI function with a vendor and device number or an ISA port at an address every PC programmer knows, so a driver finds its hardware by asking expansion.library. On the [AmigaOne X5000](amigaone_x5000.md) the same kinds of devices sit inside one chip at fixed addresses and cannot be found that way.

And it explains what is missing. The best network port of the board, the gigabit port, belongs to the Marvell chip and not to the PC part, and the AmigaOS discs carry no driver for it. The same holds for FireWire.

How this machine starts is described in [Boot by Machine](../02_boot/boot_by_machine.md#pegasos-ii-open-firmware-and-a-file-named-amigabootof), its history in [Hardware Platforms](../00_overview/hardware_platforms.md#pegasos-ii), its processors in [PowerPC for AmigaOS 4](powerpc_for_os4.md). What the kernel takes from the firmware's device tree at the hand-over is known only in outline: [What the Kernel Needs from the Device Tree](#what-the-kernel-needs-from-the-device-tree).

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

Linux treats the 8259 pair as the only interrupt controller of the machine. Which registers the AmigaOS kernel uses was not examined; the kernel file for this machine was not disassembled. On the emulated board, the substitute for the firmware routed all four PCI lines to ISA interrupt 9 and the IDE controller to 14, and AmigaOS ran with that. What the real firmware sets was not read from a board. For the interrupt numbers that a driver sees, see [Interrupts and Timers](interrupts_and_timers.md); the numbers given there are those of the X5000.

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

**Byte order.** The processor is big-endian. PCI devices are little-endian, and so are the registers of the MV64361: its data sheet says they are always kept in little-endian order, and QEMU's model and the Linux code treat them so. A driver that reads a 32-bit register of a card must swap the bytes or use the access functions of expansion.library, which do it; see [PCI Drivers](../14_driver_development/pci_drivers.md).

How AmigaOS lays out its own memory on this machine (Kickstart at 0x01800000, kernel heap from 0xE0000000) is listed in [Kernel Cold Start](../02_boot/kernel_coldstart.md#on-other-machines).

---

## Which Driver Serves Which Block

"Kickstart" means loaded by the boot loader through the Kicklayout; "disk" means loaded later. "None found" means that no file with a matching name exists in the packages compared for this knowledge base (the discs and updates of the [release matrix](../16_updates/release_matrix.md)). It does not mean that no driver exists anywhere. Versions are those of the Final Edition disc and of the system with FE Update 2 that ran in the emulator.[^drivers]

### Devices on PCI

| Block | Where | AmigaOS component | Remarks |
|---|---|---|---|
| Processor, time base | card | kernel built for this machine ("Pegasos 2"), `timer.device` | time base 33,333,333 Hz, a quarter of the bus clock |
| Host bridges of the MV64361 | device 0 of each bus | kernel, expansion.library | |
| Device tree and services of the firmware | memory | `openfirmware.resource`, inside the kernel | see [Boot by Machine](../02_boot/boot_by_machine.md#pegasos-ii-open-firmware-and-a-file-named-amigabootof) |
| IDE | 12.1 | `peg2ide.device` 53.20, later 53.22 (Kickstart) | two channels, units 0 to 3; settings from the text module `nvram.config` |
| USB 1.1 | 12.2, 12.3 | `uhci.usbhcd` (Kickstart) | two units, one per controller; see [USB Stack](../09_devices/usb_stack.md) |
| AC97 audio | 12.5 | `via-ac97.audio` 5.9 (disk), a driver for [AHI](../09_devices/ahi_audio.md) | on the emulated board the driver found the device, and its codec did not answer |
| AC97 modem | 12.6 | **none found** | |
| 10/100 Ethernet | 13.0 | `via-rhine.device` 53.5 and later (disk) | the installer names it for the on-board port. Not run here: the emulated board has another network card |
| Gigabit Ethernet | inside the MV64361 | **none found** | the installer's list of network hardware has no entry for it |
| FireWire | 1.0 | **none found** | |
| Graphics card | AGP slot or PCI slot | `PCIGraphics.card` with `ATIRadeon.chip` or `3dfxVoodoo.chip` (Kickstart) | no `RadeonHD.chip` on the Final Edition disc for this machine; see [Graphics Drivers](../06_graphics/graphics_drivers.md) |
| Static memory, timers, serial controllers, I²C of the MV64361 | registers | not examined | |

The Kickstart also loads `ohci.usbhcd` and `ehci.usbhcd`. The board itself has no controller of these two kinds; they can only serve USB cards in the PCI slots.

### Old PC Ports

| Block | Port | AmigaOS component | Remarks |
|---|---|---|---|
| PS/2 keyboard and mouse | 0x60 | `ps2.resource` 52.1 (Kickstart) | `keyboard.device` takes its input from it; see [Driver Models](../14_driver_development/driver_models.md) |
| Serial port | 0x2F8 | kernel (debug output); `serial.device` (disk) | the device did not work on this machine before version 54.1 of FE Update 1 |
| Parallel port | 0x3BC | `pegparallel.device` 53.1 (disk) | |
| Clock | 0x70 | `battclock.resource` (Kickstart) | setting the clock failed before version 54.1 of FE Update 1 |
| Firmware variables | flash | `nonvolatile.library` (Kickstart) | through which path it reaches them was not examined |
| Power off, reset | 12.4 or firmware service | `acpi.resource`, inside the kernel | which of the two the kernel uses was not examined |
| Floppy | 0x3F0 | **none**: the Kicklayout has no `trackdisk.device` | |
| Game port, MIDI | | **none found** | `gameport.device` 52.1 in the Kickstart is the AmigaOS device for mouse and joystick input and starts on this machine; whether it reads the PC game port of the VT8231 was not examined |
| Infrared | | **none found** | |

One driver deserves a note. The audio function of the VT8231 has the same device number, 1106:3058, as that of the VIA 686B south bridge on the AmigaOne XE, and the firmware even prints the name of the older chip for it. That is why a driver written for the AmigaOne serves the Pegasos II as well.

### What the Emulator Showed

The following was seen with exec 54.30 on QEMU's Pegasos II model, where a stand-in loader replaces Open Firmware. It shows the logic of the drivers, not the behavior of a board.[^emul]

- The kernel reports `Machine model: 5 (Pegasos II)`, and `GetCPUInfoTags()` returns one processor.
- `peg2ide.device` finds one chip with two ports at I/O 0x1000 and 0x1010 and bus master registers at 0x1020, the ranges of function 12.1, and starts one task per port.
- `uhci.usbhcd` has two units.
- With the G4 model, graphics.library prints `AltiVec/VMX enabled`.
- `it8212ide.device`, `lsi53c8xx.device` and four `sii…ide.device` drivers for controller cards start, find nothing and end.

### What the Kernel Needs from the Device Tree

On this board the device tree of the firmware is the hand-over: the kernel has no fixed table of the hardware. Which nodes and properties it reads was **not examined**; no Pegasos kernel was disassembled for it. The stand-in loader gives the only hint. Under the emulator's built-in firmware it has to complete the tree before `loader.of` and the kernel can use it, and it logs what it adds:[^tree]

| Added by the stand-in loader | To which nodes | What that suggests |
|---|---|---|
| the property `assigned-addresses` | every device node below `/pci@80000000` and `/pci@C0000000` | AmigaOS takes the addresses of PCI devices from the tree and does not assign them itself |
| an interrupt property, value `0109` in the log | the graphics card and the network card | the interrupt line of a card comes from the tree too |

A real Open Firmware writes both by itself when it probes the buses. So for a start without the firmware, the tree must at least name the two PCI host bridges with their I/O and memory ranges and give every device its assigned addresses; the source of the stand-in loader, `brd_pegasos2.c` in BBoot, is the only description of the complete set that we know. Whether the kernel calls the firmware again after the hand-over, through the client interface or RTAS (the run-time services), was not examined either. `openfirmware.resource` offers such calls to programs. The registers that `loader.of` accepts from the stand-in loader are in [Boot by Machine](../02_boot/boot_by_machine.md#the-hand-over-machine-by-machine).

---

## Example: List the PCI Devices and Name Those of the Board

The program asks for the machine type, walks through all PCI devices and prints a name for those that belong to the board. It identifies them by vendor and device number, because the pair of bus and device number is not a safe key on a machine with two buses. It was compiled; it was not run on a Pegasos II, real or emulated.

```c
#include <expansion/expansion.h>
#include <expansion/pci.h>
#include <proto/exec.h>
#include <proto/expansion.h>

#include <stdio.h>

struct Known
{
    uint16 vendor, device;
    CONST_STRPTR name;
};

static const struct Known board[] =
{
    { 0x11AB, 0x6460, "MV64361 host bridge"          },
    { 0x1106, 0x3044, "VT6306 FireWire"              },
    { 0x1106, 0x8231, "VT8231 ISA bridge"            },
    { 0x1106, 0x0571, "VT8231 IDE"                   },
    { 0x1106, 0x3038, "VT8231 USB 1.1"               },
    { 0x1106, 0x8235, "VT8231 power management"      },
    { 0x1106, 0x3058, "VT8231 AC97 audio"            },
    { 0x1106, 0x3068, "VT8231 AC97 modem"            },
    { 0x1106, 0x3065, "VT8231 Ethernet (Rhine II)"   },
};

static CONST_STRPTR name_of(uint16 vendor, uint16 device)
{
    uint32 i;

    for (i = 0; i < sizeof(board) / sizeof(board[0]); i++)
        if (board[i].vendor == vendor && board[i].device == device)
            return board[i].name;
    return "card in a slot";
}

int main(void)
{
    struct Library *ExpansionBase = IExec->OpenLibrary("expansion.library", 53);
    if (ExpansionBase == NULL)
        return 20;

    struct ExpansionIFace *IExpansion = (struct ExpansionIFace *)
        IExec->GetInterface(ExpansionBase, "main", 1, NULL);
    struct PCIIFace *IPCI = (struct PCIIFace *)
        IExec->GetInterface(ExpansionBase, "pci", 1, NULL);

    if (IExpansion != NULL && IPCI != NULL)
    {
        uint32 type = MACHINETYPE_UNKNOWN;
        struct PCIDevice *dev;
        uint32 i;

        IExpansion->GetMachineInfoTags(GMIT_Machine, &type, TAG_DONE);
        if (type != MACHINETYPE_PEGASOS2)
            printf("machine type %lu is not a Pegasos II; names may be wrong\n",
                   type);

        for (i = 0; (dev = IPCI->FindDeviceTags(FDT_VendorID, PCI_ANY_ID,
                 FDT_DeviceID, PCI_ANY_ID, FDT_Index, i, TAG_DONE)) != NULL; i++)
        {
            uint8 bus, slot, function;
            uint16 vendor = dev->ReadConfigWord(PCI_VENDOR_ID);
            uint16 device = dev->ReadConfigWord(PCI_DEVICE_ID);

            dev->GetAddress(&bus, &slot, &function);
            printf("%u:%u.%u  %04X:%04X  %s\n", bus, slot, function,
                   vendor, device, name_of(vendor, device));
            IPCI->FreeDevice(dev);
        }
    }

    if (IPCI != NULL)
        IExec->DropInterface((struct Interface *)IPCI);
    if (IExpansion != NULL)
        IExec->DropInterface((struct Interface *)IExpansion);
    IExec->CloseLibrary(ExpansionBase);
    return 0;
}
```

`ReadConfigWord()` returns the value in the byte order of the processor, so the numbers can be compared directly. The gigabit controller does not appear in the output: it is a part of the host bridge and has no PCI number of its own.

---

## Finding a Device: Which Way for Which Hardware

| Device | How a program finds it | Do not |
|---|---|---|
| chip on the board with a PCI number, or a card | `FindDeviceTags()` with vendor and device number | use bus and device number as the key |
| disk, network, serial, parallel port | open the Exec device: `peg2ide.device`, `via-rhine.device`, `serial.device`, `pegparallel.device` | touch the ports behind it |
| keyboard, mouse | `input.device`; see [Input Path](../08_gui/input_path.md) | read port 0x60 |
| sound | AHI | open the audio function yourself |
| description of the hardware by the firmware | `openfirmware.resource` | assume that it exists on another machine |
| the machine itself | `GetMachineInfoTags()`, type `MACHINETYPE_PEGASOS2` | compare the name of the processor |
| vector unit | `GetCPUInfoTags()` with `GCIT_VectorUnit` | conclude it from the machine type |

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
| How a driver finds on-board devices | PCI numbers, PC ports | the same | the same | fixed addresses in the driver |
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
| PCI configuration through ports 0xCF8 and 0xCFC | registers of the system controller with these offsets, one pair per bus; under AmigaOS use expansion.library |
| ISA ports through `in` and `out` instructions | PowerPC has no such instructions; ports are bytes at 0xFE000000 plus the port number |
| Interrupt numbers of the 8259 | exist in hardware; AmigaOS hands a driver its own number through `MapInterrupt()` |
| Flattened device tree of Linux | the older form: a tree that the firmware builds at every start and that the system asks through a call interface |

---

## Best Practices

1. Identify on-board chips by vendor and device number, not by their position on a bus.
2. Check `GCIT_VectorUnit` before AltiVec code runs; the board exists with a G3.
3. Reach I/O ports through the access functions of the `PCIDevice` and never through a constant address.
4. Take the interrupt number from `MapInterrupt()`; the 8259 input behind it is not your concern.
5. Share interrupt lines correctly: FireWire and slot 4 use one line, and the emulated firmware put all four lines on one ISA interrupt.
6. Use the 10/100 socket for AmigaOS, and say so in instructions for users.
7. Treat results from the QEMU model as results about logic; test timing, DMA and interrupts on a board.

---

## Pitfalls

### 1. The Cable in the Gigabit Socket

The board has two network sockets side by side, and AmigaOS serves one of them. The installer of the Final Edition offers `via-rhine.device` for the on-board port; that is the 10/100 controller of the south bridge. A cable in the other socket gives no network; whether its link light comes on without a driver was not tested. On the machine that Freescale documented, the gigabit socket was the one next to the mouse socket and the 10/100 socket the one farther away.[^sockets]

### 2. Bus and Device Number as a Key

```c fragment
/* Wrong: excerpt. Device 0 exists on both buses, and bus numbers are not documented */
if (bus == 0 && slot == 12 && function == 1)
    use_ide(dev);
```

```c fragment
/* Right: excerpt. Ask for what the device is */
dev = IPCI->FindDeviceTags(FDT_VendorID, 0x1106, FDT_DeviceID, 0x0571, TAG_DONE);
```

Both host bridges number their bus from 0 in the firmware's listing. Whether AmigaOS renumbers one of them was not recorded, so code that depends on either answer is a guess.

### 3. A Port Number Used as an Address

```c fragment
/* Wrong: excerpt. 0x1000 is a port of one of two buses, not a pointer */
volatile uint8 *status = (volatile uint8 *)0x1007;
```

```c fragment
/* Right: excerpt. The device object knows its bus */
uint8 status = dev->InByte(range->BaseAddress + 7);
```

The same port number can exist on both buses with different devices behind it, as the [address map](#address-map) shows. Only the `PCIDevice` knows which I/O window is meant.

### 4. Card Registers Read Without a Swap

A 32-bit register of a PCI card is little-endian, the processor big-endian. `InLong()` and `ReadConfigLong()` of the device object return the value the right way round. A pointer access to a memory range of the card does not: there the driver swaps the bytes itself, or sets the range up with `SetEndian()`. [PCI Drivers](../14_driver_development/pci_drivers.md) shows both.

### 5. AltiVec Assumed

A program built with `-maltivec` and started on a G3 card ends with an illegal instruction exception at the first vector instruction. Ask `GetCPUInfoTags()` for `GCIT_VectorUnit` and keep a scalar path; see [PowerPC for AmigaOS 4](powerpc_for_os4.md).

### 6. The Emulator Taken for the Board

QEMU's model has no gigabit controller, no FireWire controller and no Rhine Ethernet, answers unknown registers of the system controller with 0, and was started here without the real firmware. Its PCI device numbers for cards are those that the emulator chose. A driver that works there has not met the interrupt chain or the clock of a board.

---

## FAQ

**Does AmigaOS 4 use the gigabit port?** No driver for it was found on the discs and in the updates that were compared, and the installer does not offer one. Whether a driver from another source exists was not researched.

**Does FireWire work?** No driver for the VT6306 was found in the same packages.

**G3 or G4?** The packages contain one kernel for this machine, and both cards were sold with the board; a run on a G3 was not made here, not even in the emulator. Only the G4 has AltiVec, which graphics.library uses when it is present.

**Were there other processor cards?** Two are documented: the 750CXe at 600 MHz and the MPC7447 at 1 GHz. In February 2004 Genesi announced that the G4 card would change to the 7447A once that processor was available; whether such cards were delivered was not found. No source for a card with a 750FX or 750GX was found, although the system controller supports the 750FX.[^cards]

**How much memory can I install?** The board has two DDR sockets. A maximum of 2 GB is reported in a forum thread that Wikipedia cites, together with the statement that both sockets can be used at once only on revision 2B5. Neither was verified here, and QEMU's model refuses more than 2 GiB. What AmigaOS can use of it is a separate question: see [Virtual Memory and the Pager](../03_exec/virtual_memory_pager.md).

**Can I use USB 2.0?** Not with the board alone; the VT8231 has USB 1.1 controllers only. The Kickstart contains `ehci.usbhcd`, which serves a USB 2.0 card in a PCI slot.

**Is the AGP slot slower than on a PC?** It transfers data as a 66 MHz PCI bus, since the lines for the faster AGP modes are not connected. No measurement under AmigaOS is known to us.

**Why does the firmware show two devices named `host`?** Each of the two PCI buses has the system controller as its device 0.

**Can I still buy AmigaOS for this board?** Since September 2025 the Final Edition for the Pegasos II has been sold as a download; see [Hardware Platforms](../00_overview/hardware_platforms.md#pegasos-ii).

---

## What Is Not Known

- Which interrupt registers the AmigaOS kernel uses, the 8259 pair alone or also those of the MV64361, and which interrupt numbers drivers get. Not documented; not tested here.
- Which bus numbers AmigaOS gives the two PCI buses.
- Whether AmigaOS reads the clock, the firmware variables and the power switch through the firmware's services or through the hardware.
- The device numbers of cards in the PCI slots as seen on a real board. The numbers 5, 6 and 7 are derived from the schematic and the data sheet.
- How the reset vector of the processor reaches the flash chip behind the south bridge, and the equations of the logic chip at the AGP slot, which would confirm why lines 16 and 24 are exchanged.
- The largest memory configuration that the maker supported.
- Whether a card with two processors, or with a 7447A, was ever delivered. The connector and the chip allow two processors.
- Whether drivers for the gigabit port or for FireWire exist outside the packages of Hyperion.
- Which nodes and properties of the device tree the kernel and `loader.of` read, which registers the loader receives, and whether the kernel calls the firmware after the hand-over. See [What the Kernel Needs from the Device Tree](#what-the-kernel-needs-from-the-device-tree) for the little that the stand-in loader shows.
- The state in which the firmware leaves the MV64361: which windows, which interrupt masks. The values in QEMU's model are marked there as possibly specific to the board.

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
- SDK 54.25: `expansion/expansion.h`, `expansion/pci.h`, `interfaces/openfirmware.h`

## See Also

- [Boot by Machine](../02_boot/boot_by_machine.md): Open Firmware, `amigaboot.of` and the boot commands of this machine
- [Hardware Platforms](../00_overview/hardware_platforms.md): history and the other AmigaOS 4 machines
- [AmigaOne X5000](amigaone_x5000.md): the same kind of description for a board built around one chip
- [PCI Drivers](../14_driver_development/pci_drivers.md): finding a device, ranges, interrupts, byte order
- [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md): interrupt servers under AmigaOS 4
- [Final Edition and Update 1](../16_updates/final_edition_and_update1.md#the-pegasos-ii-disc): the files of the disc for this machine

[^glance]: Maker, dates and processors: [Hardware Platforms](../00_overview/hardware_platforms.md#pegasos-ii) with its sources. Processor, bus clock and time base also from the firmware listings of two real boards (750CXe at 599,999,994 Hz, 74x7 at 999,999,990 Hz, bus 133,333,333 Hz). Ports, slots and memory type: [amigaos.net](https://amigaos.net/hardware/36/pegasos-ii) and the schematic. Two processors: the data sheet of the MV64361 and the signal pairs on sheets 1 and 7 of the schematic, whose file calls the board a "dual PowerPC mainboard". Memory maximum: [Wikipedia](https://en.wikipedia.org/wiki/Genesi_Pegasos), which cites a forum thread. Codec and FireWire chip: sheets 14 and 30 of the schematic. One core under AmigaOS and machine type 5: `GCIT_NumberOfCPUs` and the kernel's log on the emulated board with exec 54.30; `expansion/expansion.h`. AmigaOS versions: [Release Matrix](../16_updates/release_matrix.md).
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
[^drivers]: File names and versions: the Final Edition disc for the Pegasos II and its `install.py`, see [Final Edition and Update 1](../16_updates/final_edition_and_update1.md#the-pegasos-ii-disc), and [Drivers and Network History](../16_updates/drivers_network_history.md). Loaded modules and their messages: boot log of exec 54.30 on the emulated board. Time base: firmware listing and `timer.device` on the emulated board. Floppy: [Classic and Native](../00_overview/classic_and_native.md). `gameport.device`: [AmigaInput](../09_devices/amigainput.md). The shared audio device number: firmware listing, which prints "VT82C686A/B" for function 12.5.
[^tree]: Serial log of the same run: BBoot 0.8 prints each node with `Added assigned-addresses`, for two nodes `Added assigned-addresses, set interrupt 0109`, and the ranges of the two bridges (`/pci@80000000: io fe000000/10000 mem 80000000/40000000`, `/pci@c0000000: io f8000000/10000 mem c0000000/20000000`). The conclusions in the right column are ours. Functions of the resource: SDK 54.25, `interfaces/openfirmware.h`.
[^emul]: Boot log of the debug kernel 54.30 on QEMU's `pegasos2` machine, started with BBoot 0.8; the test systems are described in [References](../15_references/README.md#the-test-systems).
[^comp]: First Pegasos: [QEMU documentation](https://www.qemu.org/docs/master/system/ppc/amigang.html) and `hw/ppc/pegasos.c` for the chips, [Wikipedia](https://en.wikipedia.org/wiki/Genesi_Pegasos) for processor, memory and network; machine types in `expansion/expansion.h`. AmigaOne XE: [Hardware Platforms](../00_overview/hardware_platforms.md#amigaone-se-xe-and-micro-a1). X5000: [AmigaOne X5000](amigaone_x5000.md).
[^compos]: Linux: `pegasos_eth.c`, `chrp/setup.c`; Freescale AN2666, section 3, of July 2004. MorphOS and Genesi: [Hardware Platforms](../00_overview/hardware_platforms.md#pegasos-ii).
[^analog]: Firmware and its x86 emulator: [qmiga page](https://codeberg.org/qmiga/pages/wiki/SubprojectPegasos2) and the boot text in `PegasosII_OFW-Tree.txt`, which reports the cycles used for the graphics ROM. Configuration registers: `hw/ppc/pegasos.c`. Interface to the tree under AmigaOS: `interfaces/openfirmware.h`.
[^cards]: The two cards: [amigaos.net](https://amigaos.net/hardware/36/pegasos-ii), the page of the schematic at powerdeveloper.org and the firmware listings (750CXE; 74x7 with processor version 0x80020101, the number of the 7447 and 7457, not of the 7447A). Announcement: OSNews of 25 February 2004, see References. 750FX: list of supported processors on the first page of the Marvell data sheet.
[^sockets]: Installer: `install.py` of the Final Edition disc. Position of the sockets: Freescale AN2666, section 3 and figure 3, for the Genesi system in its case; another case or bracket may differ.
