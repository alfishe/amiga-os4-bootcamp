[← Home](../README.md) · [Hardware](README.md)

# Sam460ex — Board at Bus Level, the Buses of the 460EX, Interrupt Cascade, Drivers and Address Map

<!-- type: concept -->

> **Applies to**: ACube Sam460ex with AmigaOS 4.1 Update 2 to Final Edition Update 3; Sam460cr, Sam460LE and AmigaOne 500 where they differ. **Nothing here was checked on a physical board.** The wiring comes from ACube's manual and firmware source, the data sheet and user's manual of the processor chip and the Linux description of its reference board; what AmigaOS does was seen on an emulated Sam460ex with kernel 54.30

## Overview

The Sam460ex is a small mainboard from the Italian company ACube Systems, sold from 2010 and built to run AmigaOS 4, Linux and other PowerPC systems. It has a PowerPC processor with 1.0 to 1.15 GHz, one socket for DDR2 memory, graphics and sound on the board, USB 2.0, gigabit Ethernet, one SATA port, and slots for PCI Express and PCI cards. This article describes the board at the level of its buses: which device hangs on which bus, which AmigaOS driver serves it, where its registers lie, and which parts AmigaOS does not use. It is for people who write drivers, read boot logs, or decide which card goes into which slot.

Nearly all of the machine is one chip, the AMCC (later AppliedMicro) PowerPC 460EX. It is a **system-on-chip** (SoC): next to the processor core it contains the memory controller, a PCI bridge, two PCI Express ports, SATA, USB, two Ethernet controllers, serial ports and four interrupt controllers. The board adds only what a chip cannot contain: the graphics chip, an audio codec, an FPGA (field-programmable gate array, a chip whose logic is loaded from a file), a clock chip, a few small memories, and the connectors.

That design has a price, and the price is visible in every slot plan. The chip has **one high-speed transceiver that serves either the SATA port or the one-lane PCI Express slot**, never both. A jumper and a firmware setting choose. Who wants a disk on the board loses a slot; who wants the slot needs a SATA card.

For a programmer this is the SoC design with the most unfamiliar rules among the AmigaOS 4 machines. As on the [AmigaOne X5000](amigaone_x5000.md), a PCI scan does not find the on-chip devices. But here a part of the control registers is not in memory at all: two special processor instructions reach them. And its physical addresses have 36 bits, while a program sees 32.

The processor core is covered in [PowerPC for AmigaOS 4](powerpc_for_os4.md) and [Cores Compared](../17_powerpc/cores_compared.md), the way the board starts in [Boot by Machine](../02_boot/boot_by_machine.md#sam440-and-sam460-the-same-scheme-with-published-source), and the other machines in [Hardware Platforms](../00_overview/hardware_platforms.md#sam440ep-and-sam460ex). One part is missing for this board: what the loader and the kernel receive when they are started. It was read for the X5000 only; see [What Is Not Known](#what-is-not-known).

---

## At a Glance

| Property | Sam460ex |
|---|---|
| Maker, year | ACube Systems, Italy; announced April 2010, sold from October 2010 |
| Processor | AMCC PowerPC 460EX: one PowerPC 440 core, 32-bit; boards with 1.066 or 1.15 GHz, the Lite model of 2011 with 1.0 GHz |
| Cores, and how many AmigaOS uses | 1, 1 |
| Floating point, vector unit | double-precision FPU; no AltiVec |
| Caches | 32 KB instructions, 32 KB data, 256 KB level 2 |
| Memory | one 200-pin DDR2 SO-DIMM, at most 2 GB |
| Graphics | Silicon Motion SM502 on the board, at most 64 MB, no 3D; or a card |
| Storage ports | 1 SATA (3 Gbit/s), instead of the one-lane PCIe slot; SD card reader |
| USB | 6 ports USB 2.0, 1 port USB 1.1 |
| Network | 1 gigabit Ethernet port, a second one optional |
| Audio | Realtek ALC655 codec behind the SM502 |
| Slots | PCI Express with 4 lanes in an x16 connector; PCI Express with 1 lane; PCI, 32 bits, 33 or 66 MHz, 3.3 V |
| Firmware | U-Boot 2010.06 in a flash chip on the board, with the AmigaOS boot command `boota` |
| AmigaOS versions | 4.1 Update 2 (January 2011) to Final Edition Update 3; machine type 7 |

The clock of 1.15 GHz is ACube's figure, and no data sheet of the chip supports it. Revisions 1.19 and 1.20 of 2009 list parts for 600 MHz, 800 MHz and 1 GHz only. Their change log shows that a grade of 1.066 GHz was added in September 2008 and withdrawn three months later for the first revision of the chip. Whether ACube received faster parts or runs the chip above its grade is not documented.[^glance]

What sets this board apart from the other AmigaOS 4 machines:

- **It was the first AmigaOS 4 machine with PCI Express**, more than a year before the AmigaOne X1000, and it still has a real PCI bus from the chip itself, without a bridge chip in between.
- **SATA and the one-lane slot exclude each other.** The owner chooses with a jumper and a firmware setting which of the two exists.
- **It runs without a fan.** The data sheet gives the typical power of the chip as less than 5 W at 1 GHz.
- **It has an FPGA with room for a connector of 80 signals** (the connector itself is optional), and AmigaOS has a resource for the chip. What a program can do with it is not documented.
- **Its on-board graphics are for a desktop without effects**: no 3D and no compositing, and the manual gives 1280 × 1024 or 1440 × 900 as the largest mode.
- **One core, 32 bits, no vector unit.** Programs built for AltiVec do not run.[^peculiar]

---

## What Is on the Board

Three pictures follow: the inside of the chip, the fast buses that leave it, and the slow ones. Read them in that order, because the second and third begin where the first ends.

### Inside the 460EX

```mermaid
flowchart LR
    UIC["4 interrupt controllers<br/>(UIC)"] --> CORE["PowerPC 440 core, FPU<br/>32 KB + 32 KB caches<br/>256 KB level 2 cache"]
    CORE --- PLB["PLB<br/>processor local bus<br/>128 bits"]
    PLB --- DDR["DDR2 memory controller"]
    PLB --- PCI["PCI bridge, 32 bits, 66 MHz"]
    PLB --- PE["2 PCI Express ports<br/>port 0: 1 lane, port 1: 4 lanes"]
    PLB --- MAL["Ethernet buffers (MAL)"]
    PLB --- DMA["DMA with 4 channels,<br/>fast DMA, crypto"]
    PLB --- AHB["AHB<br/>32 bits"]
    PLB --- OPB["OPB<br/>on-chip peripheral bus<br/>32 bits"]
    AHB --- SATA["SATA with its own DMA"]
    AHB --- USB["USB host (EHCI, OHCI),<br/>USB OTG"]
    OPB --- SLOW["4 UARTs, 2 I2C, SPI, GPIO,<br/>timers, 2 Ethernet MACs"]
    OPB --- EBC["EBC: external bus,<br/>6 chip selects"]
    PE -.- SER["1 transceiver,<br/>shared"]
    SATA -.- SER
```

*The buses of the chip. The dotted lines are the one transceiver that port 0 of PCI Express and the SATA controller share.*

The chip has four internal buses and one that leaves it. The bus of a device tells you how fast it is and how its registers are reached:[^buses]

| Bus | Full name | Width, clock in the data sheet | What hangs on it |
|---|---|---|---|
| PLB | Processor Local Bus | 128 bits, 200 MHz | core, memory controller, PCI, PCI Express, DMA, the bridges to the other buses |
| AHB | Advanced High-performance Bus | 32 bits, 200 MHz | USB host, USB OTG (On-The-Go), SATA and the DMA controller of SATA |
| OPB | On-chip Peripheral Bus | 32 bits, 100 MHz | UARTs, I²C, SPI, GPIO, timers, the registers of the Ethernet controllers, the external bus controller |
| DCR | Device Control Register bus | not a memory bus: 1024 register numbers of 32 bits | interrupt controllers, memory controller, clocks, pin functions, set-up of PCI Express and of the external bus |
| EBC | External Bus Controller | up to 32 bits, 100 MHz | leaves the chip: flash memory, the FPGA |

The DCR bus is the unusual one. Its registers have numbers, not addresses, and only the privileged instructions `mfdcr` and `mtdcr` reach them. A program in user mode therefore cannot read an interrupt controller of this board even for diagnosis. On the X5000 it can, because all registers there lie in memory.

### PCI, PCI Express and SATA

```mermaid
flowchart TB
    subgraph SOC["460EX"]
        PCI["PCI bridge"]
        PE1["PCIe port 1<br/>4 lanes"]
        PE0["PCIe port 0<br/>1 lane"]
        SATA["SATA controller"]
        SER["Shared transceiver"]
        PE0 --- SER
        SATA --- SER
    end
    PCI --- SM["SM502 graphics chip<br/>PCI device 6"]
    PCI --- PSLOT["PCI slot<br/>33 or 66 MHz, 3.3 V"]
    SM --- VID["VGA, LVDS,<br/>video add-on connectors"]
    SM --- AC["ALC655 audio codec"]
    PE1 --- X16["x16 connector<br/>with 4 lanes"]
    SER --- J16{"Jumper J16 and<br/>firmware setting"}
    J16 -->|"open"| X1["x1 slot"]
    J16 -->|"closed"| J15["SATA port J15"]
```

*Everything that carries a picture or a disk. The SM502 is soldered to the same PCI bus as the slot.*

The SM502 is an ordinary PCI device, which is why AmigaOS finds it like a card. ACube's firmware looks for it by vendor and device number (0x126F and 0x0501, the numbers of the older SM501), expects it as device 6 of bus 0, and treats device 4 as the place of a graphics card in the PCI slot. The audio codec has no bus connection of its own: it hangs on the SM502, which the manual calls an audio and video chip. That the link between them is AC'97, the usual serial connection between a controller and an audio codec, is our conclusion from the manual's "AC97" front panel connector and from a description by Intuition Base. No schematic was available.[^fast]

The x16 connector has four lanes, so a graphics card works in it at a quarter of the width it was built for. ACube recommends a Radeon HD 2400 or newer there and warns that X600 and X800 cards may not work.

**The Sam460cr** (2014) and **the Sam460LE** (2022) are the same design without the SM502, without the codec and without the SATA connector. They need a graphics card, a sound card and a SATA card. The LE has a micro-ATX board with the SD slot at the back.[^variants]

### The Slow Buses

```mermaid
flowchart LR
    EBC["460EX:<br/>external bus (EBC)"] --- FL["Bank 0: flash with U-Boot"]
    EBC --- FP["Bank 2: FPGA, Lattice XP2"]
    FP --- LED["LEDs, reset, power off,<br/>80-pin connector"]
    I2C["460EX:<br/>I2C bus 0"] --- RTC["Clock chip, 0x68"]
    I2C --- EE["EEPROMs: 0x50 module data,<br/>0x52 chip set-up,<br/>0x54 firmware variables"]
    MAC["460EX:<br/>2 Ethernet MACs, RGMII"] --- PHY["Ethernet transceivers<br/>at addresses 0 and 1"]
    USB["460EX:<br/>USB host and OTG"] --- UP["6 ports USB 2.0,<br/>1 port USB 1.1,<br/>SD card reader"]
    U0["460EX:<br/>UART 0"] --- SP["Serial port J6"]
```

*The left column is inside the chip. This is what the firmware source and the manual tell about the rest of the board. Each of the two USB controllers of the chip has one port, so the seven USB ports and the card reader must reach them through a hub. That is our conclusion; no source names the hub.*

The table gives the source of each line of the three diagrams, and what no source says.[^slow]

| Device | Connected to | How we know |
|---|---|---|
| Memory module | DDR2 controller; its data EEPROM at I²C address 0x50 | manual; firmware configuration |
| SM502 | PCI bus 0, device 6 | firmware source; the emulator puts its model there too |
| ALC655 codec | SM502 | manual names both; the link is our conclusion |
| PCI slot | PCI bus; all four interrupt lines on one input | firmware source |
| x16 connector | PCI Express port 1 | firmware source: the port that stays when SATA is chosen |
| x1 slot, SATA port | PCI Express port 0 or the SATA controller | manual, data sheet, firmware source |
| Flash with U-Boot | external bus, bank 0, 8 bits wide | firmware configuration |
| FPGA, Lattice XP2 | external bus, bank 2, 16 bits wide | firmware configuration |
| Clock chip | I²C bus 0, address 0x68 | firmware configuration. **Chip type: not established**, see below |
| EEPROM with the firmware variables | I²C, address 0x54, 1 KiB used | firmware configuration |
| EEPROM with the start-up settings of the chip | I²C, address 0x52 | firmware configuration |
| Ethernet transceivers (PHYs) | both MACs in RGMII mode, management addresses 0 and 1 | firmware source. **Chip type: not documented** |
| Serial port J6, 8 wires | UART 0 | manual; the firmware switches UART 0 to its mode with 8 pins. Its pin table, unchanged from the reference board, still gives most of the six extra pins to UART 1 to 3 |
| SD card reader | USB | ACube's guide selects `usbdisk.device` for it. **Chip and port: not documented** |
| 6 ports USB 2.0, 1 port USB 1.1 | the USB host and OTG controllers, each with one port | manual, data sheet. **Hub and transceiver chips between: not documented** |
| NAND flash, 512 MB, optional | external bus, bank 3 | firmware configuration, switched off there |
| UMTS module, SIM socket, optional | **not documented** | manual lists the connectors only |
| I²C header J9, SPI and I²C header J10 | **not documented** which controller | manual |

The type of the clock chip is not established. The firmware is configured for an M41T62, but that line is unchanged from the configuration of the reference board. Linux names an M41T80 for the reference board and for the Sam440ep, and the emulator contains an M41T80. Both belong to one family with the same address, and the Linux name is that of the family's driver.

---

## Slots and Ports That Exclude Each Other

**You can use the SATA port or the one-lane PCI Express slot, not both.** The data sheet says it in one sentence: the one-lane interface shares a high-speed transceiver with the SATA interface.[^share]

The choice has three parts that must agree:

1. The jumper J16: closed for SATA, open for the slot.
2. The entry "PCI-E 1x / SATA-2" in the menu of U-Boot. The firmware decides by its variable `serdes`; the value `sata2` selects SATA. With SATA chosen, the firmware programs the transceiver for SATA and reports `Board: Sam460ex, PCIe 4x + SATA-2`, otherwise `PCIe 4x + PCIe 1x`.
3. A restart.

AmigaOS follows the firmware. Its driver for the on-chip SATA looks at the mode first. On the emulated board, where the firmware had chosen the slot, it printed `not in SATA mode` and ended without starting a unit.

| You want | J16 | Menu entry | Disks go to | Free slots |
|---|---|---|---|---|
| a disk at the board, no SATA card | closed | SATA-2 | port J15, one device | x16 connector, PCI |
| a card in the x1 slot | open | PCI-E 1x | a SATA card in the PCI slot | x16 connector |
| more than one SATA device | either | either | a SATA card in the PCI slot | depends on the choice above |

ACube's own advice for a home computer is the third row: a SATA card in the PCI slot. The firmware can start AmigaOS from cards with the Silicon Image chips 0680, 3512 and 3114, by the manual.

---

## Interrupts: Four Controllers in a Cascade

The 460EX has four Universal Interrupt Controllers (UIC) with 32 inputs each. Only the first one, UIC0, is connected to the core. The other three each deliver their result to two inputs of UIC0: one for normal and one for critical interrupts. The numbers below are those of the chip's user's manual; the Linux description and the emulator agree with them except where the text says so.[^irq]

```mermaid
flowchart TB
    S1["UIC1 inputs:<br/>0 PCI slot<br/>1 UART 0<br/>5 external bus<br/>11 level 2 cache<br/>20 FPGA, second line"] --> U1["UIC1"]
    S2["UIC2 inputs:<br/>3 to 7 Ethernet buffers<br/>16, 17 Ethernet MACs<br/>25 clock chip<br/>28 USB OTG<br/>29 EHCI, 30 OHCI"] --> U2["UIC2"]
    S3["UIC3 inputs:<br/>0 SATA or PCIe port 0<br/>5 SATA DMA, 6 PCIe port 1<br/>12 to 15 card lines, port 0<br/>16 to 19 card lines, port 1<br/>20 SM502"] --> U3["UIC3"]
    S0["UIC0 inputs:<br/>1 UART 1<br/>2, 3 I2C<br/>9 Ethernet transceiver<br/>18 FPGA<br/>29 crypto"] --> U0["UIC0"]
    U1 -->|"inputs 30, 31"| U0
    U2 -->|"inputs 10, 11"| U0
    U3 -->|"inputs 16, 17"| U0
    U0 -->|"normal and critical"| CPU["440 core"]
```

*Input 0 is the most significant bit of a UIC register, the PowerPC way. Only the inputs that this article mentions are shown; each controller has 32.*

The kernel agrees with this picture. At start it prints the registers of the four controllers. On the emulated board UIC0 had exactly six enable bits set: 10, 11, 16, 17, 30 and 31, the six cascade inputs. The polarity registers marked as active low all sixteen inputs that the manual gives to the external pins, and two more that the firmware source sets.

The chip has sixteen external interrupt pins, each with a fixed input. The firmware source lists six that the board uses:

| External pin | Source on the board | UIC input |
|---|---|---|
| IRQ0 | Ethernet transceiver | UIC0, input 9 |
| IRQ1 | FPGA | UIC0, input 18 |
| IRQ2 | PCI slot, all four lines INTA to INTD together | UIC1, input 0 |
| IRQ3 | FPGA, second line | UIC1, input 20 |
| IRQ11 | clock chip | UIC2, input 25 |
| IRQ12 | SM502 | UIC3, input 20 |

The PCI slot has one input for all four lines; [Pitfall 5](#5-one-input-for-four-pci-lines) says what that means for a handler.

**Numbers in AmigaOS.** The firmware writes an interrupt number into the configuration space of each PCI device, as 32 times the controller plus the input: 32 for a card in the PCI slot, 116 for the SM502. On the emulated board the driver of a SATA card in the PCI slot then installed its handler on interrupt 48, which is 32 plus 16. The X5000 kernel also places hardware interrupts after 16 numbers of its own; see [Interrupts and Timers](interrupts_and_timers.md). That the Sam460 kernel uses the same rule for all inputs is our reading of this one number. A driver never needs the rule: it asks `MapInterrupt()`.

**PCI Express has two kinds of inputs, and the sources use different ones.** Each port has a general interrupt of its own, on inputs 0 and 6 of UIC3, and four inputs for the lines INTA to INTD of a card: 12 to 15 for port 0, 16 to 19 for port 1. Input 0 also serves SATA, which fits the shared transceiver. The firmware writes 96 for a card in the x1 slot and 102 for one in the x16 connector, the general inputs. The Linux description of the reference board routes a card's lines to inputs 12 to 19. Which one AmigaOS uses was not examined; no card behind a PCI Express port was run.

---

## Address Map

A physical address of the 460EX has 36 bits, written here with an underscore after the first digit and in the middle: `0x4_EF60_0300`. The first digit selects one of sixteen slices of 4 GiB. A program never sees this digit. Firmware and kernel create translations that put the needed parts of several slices into one 32-bit space.[^map]

<img src="assets/sam460ex_address_map.svg" width="980" alt="Sixteen slices of 4 GiB of physical address space: slices 0 to 3 memory, slice 4 the devices of the chip with the external bus, slices 8 to 11 a second view of the memory, slice C PCI, slices D to F PCI Express. For slices 4, C and D a table gives the ranges that the firmware of the Sam460ex uses, with the 32-bit effective address of each">

*Left, the whole physical space to scale; right, the ranges that matter, with the effective address that U-Boot gives each. Look at the first digit: memory, chip devices, PCI and PCI Express lie in different slices.*

| Physical address | Size | Contents | Effective address in U-Boot |
|---|---|---|---|
| `0x0_0000_0000` | space for 16 GiB; the controller handles 8 GB, the board holds 2 GB | memory | the same |
| `0x4_0000_0000` | 256 KiB | level 2 cache when used as plain memory | location can be changed |
| `0x4_0004_0000` | 64 KiB | on-chip memory | location can be changed |
| `0x4_0010_0000` | 64 KiB | I2O and fast DMA; at `0x4_0011_0000` random numbers (64 KiB), at `0x4_0018_0000` crypto (512 KiB) | not mapped |
| `0x4_BFF8_0000` | 256 KiB | USB OTG | inside 0xE2000000 |
| `0x4_BFFD_0000` | 1 KiB each | USB host: OHCI, then EHCI at `0x4_BFFD_0400`, then the DMA controller of SATA at `0x4_BFFD_0800` | 0xE20D0000 |
| `0x4_BFFD_1000` | 2 KiB | SATA | 0xE20D1000 |
| `0x4_EF60_0300` | 8 bytes each | UART 0; UART 1 to 3 at `0400`, `0500`, `0600` | 0xEF600300 |
| `0x4_EF60_0700` | 32 bytes each | I²C 0; I²C 1 at `0800` | 0xEF600700 |
| `0x4_EF60_0900` | | SPI; GPIO at `0B00` and `0C00`; Ethernet MACs at `0E00` and `0F00` | 0xEF600900 |
| `0x4_FF00_0000` | 2 MiB | FPGA (external bus, bank 2) | 0xFF000000 |
| `0x4_FFF0_0000` | 1 MiB | flash with U-Boot (external bus, bank 0) | 0xFFF00000 |
| `0x8_0000_0000` | 16 GiB | the memory a second time | not mapped |
| `0xC_0800_0000` | 64 KiB | PCI I/O ports | 0xD8000000 |
| `0xC_0801_0000` | 4 KiB each | registers of PCI Express port 0, port 1 at `0xC_0801_1000` | 0xE4000000 |
| `0xC_0EC0_0000` | 8 bytes | PCI configuration access | inside 0xD0000000 |
| `0xC_8000_0000` | 2 × 256 MiB | PCI memory: SM502 and PCI cards | 0x80000000 |
| `0xD_0000_0000`, `0xD_2000_0000` | 16 MiB mapped of each | configuration space of PCI Express port 0 and port 1 | 0xE0000000, 0xE1000000 |
| `0xD_A000_0000` | 3 × 256 MiB | PCI Express memory: 512 MiB for the x16 connector, then 256 MiB for the x1 slot | 0xA0000000 |

The address of the FPGA is our conclusion from two firmware settings, the bank register and the translation entry for the top 256 MiB; the others are given by the data sheet or the firmware source directly. The firmware is configured for 1 MiB of flash. The emulator's source notes that the physical board appears to have 512 KiB; neither was checked on a board.

**What AmigaOS keeps.** On the emulated board the kernel mapped the registers of the PCI devices at 0x80000000 and above, to physical `0xC_8000_0000`, as the firmware had left them: 64 MiB for the frame buffer of the graphics chip at 0x84000000 and 2 MiB for its registers at 0x88000000. A page of OPB registers was mapped at 0xEF600000, and `onchipmem.resource` mapped the 64 KiB of on-chip memory at 0xE0040000, which is not where the firmware has it. The kernel's own heap begins at 0xF0000000, so the firmware's addresses for flash and FPGA are not valid under AmigaOS. Where AmigaOS maps the FPGA, the USB and SATA registers and PCI Express was not examined.

**Byte order.** The processor and the registers on the OPB are big-endian. The USB host registers on the AHB are little-endian, by the firmware source and the Linux description. So are all registers of PCI and PCI Express devices, the SM502 included. The firmware reads the 16-bit registers of the FPGA as big-endian.

**The Linux description uses other PCI windows.** It places PCI memory at `0xD_8000_0000` and PCI Express memory in slices E and F. Those are choices of the firmware and operating system of the reference board, not properties of the chip. For the Sam460ex, the firmware source and the AmigaOS log agree on `0xC_8000_0000`.

---

## Which Driver Serves Which Block

"Kickstart" means loaded by the boot loader with the kernel; "disk" means loaded later. Versions are those of the emulated system with Final Edition Update 2 and its hotfix, unless a package is named. "None known" means that no file of the examined packages names the block and no message about it appears in the log of the emulated system. The modules were **not disassembled** for this article, so a block may have a user that the tables do not show.[^drivers]

### Inside the SoC

| Block | AmigaOS component | Remarks |
|---|---|---|
| Interrupt controllers | kernel | cascade as above |
| Time base and decrementer | kernel, `timer.device` 53.4 | run at the clock of the core: 1150 MHz on the emulated board |
| Memory controller | none known | the firmware sets it up from the data EEPROM of the module |
| Level 2 cache | kernel | Update 5 changed its set-up on both Sam boards |
| On-chip memory, 64 KiB | `onchipmem.resource` 53.1 (Kickstart) | purpose not documented |
| PCI bridge, PCI Express ports | kernel and expansion.library | cards are found with `FindDeviceTags()` as on every machine |
| SATA | `sam460sata.device` 53.22 (Kickstart) | one port; needs the transceiver in SATA mode |
| USB host, EHCI | `ehci.usbhcd` 53.26 (Kickstart) | one unit ran on the emulated board |
| USB host, OHCI | `ohci.usbhcd` 53.22 (Kickstart) | switched off by the EHCI driver on this chip, see [Pitfalls](#3-expecting-both-usb-host-controllers) |
| USB OTG | none known | |
| Ethernet MACs and their buffers | `ppc460ex_eth.device` 53.3 (disk, on the Final Edition disc) | not seen running: the emulated system used a network card |
| UART 0 | kernel, for its debug output | the kernel banner follows the last line of U-Boot on the same port |
| UART 1 to 3 | not examined | `serial.device` carries a table of machines; its entry for this board was not read |
| I²C 0 and 1 | `i2c.resource` 53.2 (Kickstart) | |
| DMA controller | kernel, from 53.34 on | `CopyMem()` hands large blocks to it, see [DMA Copy](../16_updates/os40_to_update6.md#dma-copy-in-copymem-on-the-sam-boards-update-5) |
| GPIO | not examined | the firmware's pin table names pin 52 "HD LED" |
| SPI, NAND control, extra timers, fast DMA with I2O, crypto, random numbers | none known | |

### On the Board

| Device | AmigaOS component | Remarks |
|---|---|---|
| SM502, graphics | `PCIGraphics.card` with `SiliconMotion502.chip` 53.9 to 53.12 | see [Graphics Drivers](../06_graphics/graphics_drivers.md#chip-drivers) |
| SM502 with ALC655, sound | `sm502.audio` 6.3 (Update 5) to 6.5, a driver for AHI | no sound driver before Update 5; see [AHI Audio](../09_devices/ahi_audio.md) |
| Clock chip | `battclock.resource` 54.1 (Kickstart) | |
| EEPROM with firmware variables | `nvram.resource` 53.3 (Kickstart), used by `nonvolatile.library` | that it reads the chip at address 0x54 is our conclusion |
| FPGA | `fpga.resource` 53.1 (Kickstart) | no header in the SDK; its functions are not documented |
| SD card reader | the USB stack: `massstorage.usbfd`, `usbdisk.device` | appears as a USB disk |
| Ethernet transceivers | `ppc460ex_eth.device` | |
| Cards in the PCI slot | Kickstart drivers for Silicon Image 0680, 3112, 3114 and 3512, ITE 8212, LSI 53C8xx | each ends at once when its chip is absent |
| Graphics cards | chip drivers of AmigaOS and of [Enhancer Software](../16_updates/enhancer_software.md) | the Final Edition disc for this board has a limited RadeonHD driver |
| Flash with U-Boot, start-up EEPROM | none known | |
| LVDS, Zoom Video and S-Video connectors | not documented | |

The firmware leaves traces here as on the X5000. It trains the PCI Express links, gives every PCI device its addresses and its interrupt number, chooses between SATA and the slot, and switches the SM502 off in its command register when a Radeon card is the active display. A device that works under Linux and not under AmigaOS, or the reverse, may differ in what each system redoes after the firmware.

---

## Clocks

On the emulated board the firmware reports the core at 1150 MHz, the PLB at 230 MHz, and the OPB and the external bus at 115 MHz. The kernel prints the first two as "Internal frequency" and "Frontside bus frequency". These are constants of the emulator, and all of them lie above the limits of the data sheet: 1000, 200 and 100 MHz. The firmware is built for a reference clock of 50 MHz, below the 66.66 MHz that the data sheet names as the minimum, and gives the serial ports an external clock of 11.0592 MHz.[^clocks]

Two things follow for a program. The time base of this core counts at the core clock, **1150 MHz on that board and not a fixed fraction of a bus clock**, so it differs between a 1.0 GHz and a 1.15 GHz board; use the value from `GCIT_TimeBaseSpeed`. And the kernel's time slice is a constant number of ticks, which makes it 29 ms at 1150 MHz instead of the usual 50 ms; see [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md#the-quantum-is-50-ms).

What a physical board reports, at 1.15 GHz or at another clock, is not documented here.

---

## Example: Which Sam460 Is This?

The program asks for the machine and the processor, looks for the SM502 on the PCI bus, and tests whether the SATA driver of the chip is in the device list. It opens expansion.library by hand and uses two of its interfaces. It compiles against SDK 54.25 and **was not run**.

```c
#include <exec/exec.h>
#include <exec/execbase.h>
#include <expansion/expansion.h>
#include <expansion/pci.h>
#include <proto/exec.h>
#include <proto/expansion.h>

#include <stdio.h>

#define VENDOR_SILICON_MOTION 0x126F
#define DEVICE_SM501_SM502    0x0501

/* The node may disappear after Permit(), so only its presence is returned. */
static BOOL device_present(CONST_STRPTR name)
{
    struct ExecBase *sys = (struct ExecBase *)IExec->Data.LibBase;
    BOOL found;

    IExec->Forbid();
    found = IExec->FindName(&sys->DeviceList, name) != NULL;
    IExec->Permit();
    return found;
}

int main(void)
{
    int result = 20;
    struct Library *base = IExec->OpenLibrary("expansion.library", 53);
    if (base == NULL)
        return result;

    struct ExpansionIFace *iexp = (struct ExpansionIFace *)
        IExec->GetInterface(base, "main", 1, NULL);
    struct PCIIFace *ipci = (struct PCIIFace *)
        IExec->GetInterface(base, "pci", 1, NULL);

    if (iexp != NULL && ipci != NULL)
    {
        uint32 machine = MACHINETYPE_UNKNOWN, model = CPUTYPE_UNKNOWN;
        uint64 core = 0, timebase = 0;
        CONST_STRPTR name = NULL;

        iexp->GetMachineInfoTags(GMIT_Machine,       &machine,
                                 GMIT_MachineString, &name,
                                 TAG_DONE);
        IExec->GetCPUInfoTags(GCIT_Model,          &model,
                              GCIT_ProcessorSpeed, &core,
                              GCIT_TimeBaseSpeed,  &timebase,
                              TAG_DONE);

        printf("machine %lu: %s\n", machine, name ? name : "?");

        if (machine != MACHINETYPE_SAM460 || model != CPUTYPE_PPC460EX)
        {
            printf("not a Sam460: nothing below applies\n");
            result = 5;
        }
        else
        {
            printf("core %llu Hz, time base %llu Hz\n", core, timebase);

            /* The SM502 is a PCI device; the cr and LE boards have none. */
            struct PCIDevice *sm = ipci->FindDeviceTags(
                FDT_VendorID, VENDOR_SILICON_MOTION,
                FDT_DeviceID, DEVICE_SM501_SM502,
                TAG_DONE);
            if (sm != NULL)
            {
                uint8 bus, dev, fn;
                uint16 cmd = sm->ReadConfigWord(PCI_COMMAND);

                sm->GetAddress(&bus, &dev, &fn);
                printf("SM502 at %u:%u.%u, %s\n", bus, dev, fn,
                       (cmd & PCI_COMMAND_MEMORY) ? "enabled"
                                                  : "switched off");
                ipci->FreeDevice(sm);
            }
            else
                printf("no SM502: Sam460cr, Sam460LE, or not found\n");

            printf("on-chip SATA driver: %s\n",
                   device_present("sam460sata.device") ? "in the device list"
                                                       : "not in the device list");
            result = 0;
        }
    }

    IExec->DropInterface((struct Interface *)ipci);
    IExec->DropInterface((struct Interface *)iexp);
    IExec->CloseLibrary(base);
    return result;
}
```

On the emulated board the first line should read `machine 7: Sam460ex`, the type and name that the kernel prints in a crash report there. The numbers 0x126F and 0x0501 are those that the firmware lists for device 6 on the emulated board, whose graphics model is an SM501. ACube's firmware searches for the chip of the board with the same two numbers, so a real SM502 should answer with them; this was not seen on a board.

The last line is a guess with a stated basis. The driver's log on the emulated board ends with `Nothing started, bailing out` when the transceiver serves the slot; whether its device node is then absent from the list was not checked.[^example]

---

## Finding a Device: Which Way for Which Hardware

| Device | How a program finds it | Do not |
|---|---|---|
| SM502, card in any slot | `FindDeviceTags()` of expansion.library, see [PCI Drivers](../14_driver_development/pci_drivers.md) | assume device 6, bus 0 or a fixed address |
| disk at the SATA port | open `sam460sata.device` | assume that the port is active |
| disk at a SATA card | open the device of the card's driver | hard-code one device name: it depends on J16 |
| SD card | as any USB disk, through DOS | look for an SD controller |
| chip on the I²C bus | `i2c.resource` | drive the controller yourself |
| firmware variables | `nonvolatile.library` | write to the EEPROM |
| an on-chip block without a driver | check machine type and CPU model, map the 36-bit address in a driver | read a 32-bit address from the firmware's map |
| an interrupt controller or another DCR | supervisor code only | try `mfdcr` in user mode: it is privileged |

---

## What AmigaOS Leaves Unused

By the file lists and the log, with the reservation stated above:[^unused]

- **USB OTG, crypto engine, random number generator, fast DMA with I2O, SPI, NAND control.** No driver file names them. Whether one of the seven USB ports is wired to the OTG controller is not documented either.
- **The second Ethernet port** is optional hardware; whether the driver serves two units was not examined.
- **The 80 signals of the FPGA.** `fpga.resource` exists, and nothing documents an interface for user logic.
- **Memory above 2 GB.** The memory controller of the chip handles up to 8 GB, and the manual limits the board to 2 GB. The emulator's source notes that the chip could handle 4 GiB but the firmware does not work with it, and Intuition Base reports that a 4 GB module did not work.

---

## Compared with Other Machines

### The Sam Boards

| | Sam440ep (2007), Sam440ep-flex (2009) | Sam460ex (2010) | Sam460cr (2014), Sam460LE (2022) |
|---|---|---|---|
| SoC | AMCC 440EP, 400 to 800 MHz, no level 2 cache | AMCC 460EX, 1.0 to 1.15 GHz, 256 KB level 2 cache | 460EX; cr 1.0 or 1.1 GHz, LE 1.1 or 1.14 GHz |
| Memory | DDR; flex: 2 sockets, at most 1 GB | DDR2, 1 socket, at most 2 GB | as Sam460ex |
| PCI Express | none | 4 lanes and 1 lane | as Sam460ex; the x1 slot is always free |
| PCI | flex: 3 slots, and a PCI bridge chip on the board | 1 slot, directly at the SoC | as Sam460ex |
| SATA | 4 ports, Silicon Image 3114 on PCI | 1 port inside the SoC, shared | none |
| USB | USB 2.0 through a NEC chip on PCI | inside the SoC | as Sam460ex |
| Ethernet | 2 × 10/100 | 1 × gigabit, a second optional | cr: as Sam460ex; LE: 1 × gigabit |
| Graphics | Radeon Mobility M9 on board; flex: a PCI card | SM502 on board | a card |
| Sound | CS4281 with ALC655 on PCI | ALC655 behind the SM502 | a card |
| FPGA | Lattice XP | Lattice XP2 | Lattice XP2 |
| AmigaOS machine type | 4 | 7 | not documented; the kernel file is the same |

The step from the 440EP to the 460EX moved USB and SATA from PCI chips into the SoC. A driver for the Sam440ep finds its disk and USB controllers by PCI numbers; on the Sam460ex the same functions lie at fixed addresses on the AHB.[^sams]

### Sam460ex and AmigaOne X5000

| | Sam460ex | AmigaOne X5000/20 |
|---|---|---|
| SoC | AMCC 460EX | Freescale P5020 |
| Cores | 1 × 440, 32 bits, 1.15 GHz | 2 × e5500, 64 bits, 2.0 GHz; AmigaOS uses one |
| Control registers of the SoC | partly DCRs, reached by `mfdcr` and `mtdcr`; the rest in memory at `0x4_EF60_0000` | all in one memory window at 0xFE000000 |
| Interrupt controller | four UICs in a cascade | one MPIC |
| PCI | bridge inside the SoC, one slot | bridge chip behind a PCI Express switch, two slots |
| PCI Express | 2 ports, version 1.1, 1 and 4 lanes | 2 controllers used, an x16 slot with a controller of its own |
| SATA | 1 port, or the x1 slot | 2 ports |
| Graphics and sound | on the board | cards only |
| Ethernet driver | `ppc460ex_eth.device`, on the AmigaOS disc | `p50x0_eth.device`, from Enhancer Software |
| Firmware and its variables | flash chip; EEPROM on I²C | micro SD card for both |
| Boot program of AmigaOS | SLB in the boot blocks of the disk | `amigaboot` on the firmware card |
| Time base | 1150 MHz | 25 MHz |
| Address translation | 64 entries filled by the kernel from a hash table | two TLBs, software, flat table |

Both rows about translation and the boot program are explained in [MMU](../17_powerpc/mmu.md#sam440-and-sam460-a-hash-table-searched-by-software) and [Boot by Machine](../02_boot/boot_by_machine.md).[^x5000]

### If You Come from Linux or a PC

What a Linux or PC user expects, and what the board does:[^linux]

| Expectation | On the Sam460ex |
|---|---|
| A device tree describes the board | U-Boot adjusts a tree before it starts Linux; the nodes it changes have the names of the reference board's tree. AmigaOS uses none; its drivers carry the addresses |
| `lspci` shows the machine | a PCI scan shows the SM502 and the cards. SATA, USB and Ethernet of the SoC are not PCI devices |
| MSI interrupts | the chip supports them by its data sheet; whether AmigaOS uses them on this board was not examined |
| A BIOS set-up screen | the menu of U-Boot, opened at start; its settings are firmware variables in an EEPROM of 1 KiB |
| The SD slot is a controller | it is a USB card reader |

---

## Best Practices

1. Check `MACHINETYPE_SAM460` and `CPUTYPE_PPC460EX` before you use any address or register number of this article.
2. Find the SM502 by its PCI numbers and test whether it is enabled; on a board with a Radeon card the firmware has switched it off.
3. Take every interrupt number from `MapInterrupt()`. Firmware and Linux use different inputs behind PCI Express.
4. Share your interrupt handler: all lines of the PCI slot arrive on one input.
5. Do not derive time from a constant; read `GCIT_TimeBaseSpeed`.
6. State in your documentation which setting of J16 your hardware or software needs.
7. Test on a board. The emulator has no on-chip SATA, an empty FPGA and other firmware.

---

## Pitfalls

### 1. The Disk That Disappears with a New Card

A user adds a card to the x1 slot, opens J16 as the manual says, and the system no longer starts: the disk at J15 is gone, because [port and slot share one transceiver](#slots-and-ports-that-exclude-each-other). In the reverse case a card in the x1 slot is not found while J16 is closed. Software can only report it. `sam460sata.device` says `not in SATA mode` on the serial port and starts nothing.

### 2. A 32-Bit Address from a Linux Source

```c fragment
/* Wrong: excerpt. 0xEF600300 is an effective address of the firmware,
   and the 36-bit physical address is 0x4_EF60_0300. */
volatile uint8 *uart0 = (volatile uint8 *)0xEF600300;
```

Linux device trees, the data sheet and U-Boot each write addresses of this chip in another form: with a leading cell of 4, as 36 bits, or as the firmware's 32-bit view. None of them is an address that an AmigaOS program may use without a mapping. For the OPB devices the kernel happens to keep the firmware's view, which makes such code work until it runs on something else. Use the driver. Where there is none, the public call does not help: `MapMemory()` of exec takes a 32-bit physical address and cannot name a device above 4 GiB, so for such a device no supported way exists; see [Mapping Memory Yourself](../17_powerpc/caches_and_dma.md#mapping-memory-yourself-the-mmu-interface).

### 3. Expecting Both USB Host Controllers

The chip has an EHCI controller for high speed and an OHCI controller for full and low speed. The notes of AmigaOS 4.1 Update 3 say that an error in the chip prevents both from working at once and that the EHCI driver therefore switches the OHCI driver off. What this means for a keyboard or mouse plugged directly into a port, without a hub, is not documented and was not tested here. Until Final Edition Update 1 the EHCI driver also ignored USB cards in the slots of machines with a built-in controller.[^usb]

### 4. The Emulated Board Is Not the Board

| | Board | Emulated board as used here |
|---|---|---|
| SATA of the chip | exists | not emulated; a Silicon Image 3112 card is added |
| Ethernet | the MACs of the chip | a Realtek card was added |
| FPGA | Lattice XP2 with a revision date | reads as zero: `FPGA: Revision 00` |
| Firmware | ACube's U-Boot | a build for the emulator, which warns against use on a board |
| Firmware variables | stored in the EEPROM | "bad CRC, using default environment" |
| PCI devices | SM502 at device 6, slot at device 4 by the firmware source | SM501 model at device 6, cards at devices 1 and 2 |

A driver that works there has shown that its logic is right. It has shown nothing about the transceiver, the FPGA, the audio path or timing.

### 5. One Input for Four PCI Lines

All four interrupt lines of the PCI slot arrive on input 0 of UIC1. A handler on the interrupt of a card in the slot is therefore called for every function of that card, and for every other device that shares the input. Test your device's status register first and return 0 when it has nothing pending, as [PCI Drivers](../14_driver_development/pci_drivers.md) shows.

---

## FAQ

**Can I use the SATA port and a card in the small PCI Express slot together?** No. See [Slots and Ports That Exclude Each Other](#slots-and-ports-that-exclude-each-other).

**Which graphics card fits?** Any card in the x16 connector runs on four lanes. ACube recommends a Radeon HD 2400 or newer. Which cards AmigaOS can drive is a question of the chip driver: [Graphics Drivers](../06_graphics/graphics_drivers.md).

**Is the on-board graphics chip enough?** For a desktop in 16 bits per pixel without compositing, by the manual: no 3D, 1280 × 1024 or 1440 × 900 at most. The notes of Final Edition Update 3 promise larger modes for the driver, up to 4096 × 2048; this was not tried.

**Can AmigaOS start from the SD card or a USB stick?** Yes, by ACube's guide: the medium needs the boot code `slb_v2`, a bootable partition and the system, and "USB HD" must be a boot source in the menu of U-Boot. See [Boot by Machine](../02_boot/boot_by_machine.md#sam440-and-sam460-the-same-scheme-with-published-source).

**How much memory can I install?** One module of at most 2 GB. ACube suggests a module for 667 or 800 MHz with CAS latency 6.

**Is the AmigaOne 500 a different machine?** It is a complete computer with a Sam460ex board, and the Final Edition disc for the Sam460ex is also the one for it, as its installer says.

**Does a Sam460cr need another AmigaOS?** No. The update packages have one Kickstart folder for the Sam460, which serves the ex, the cr and the AmigaOne 500; nothing separate was found for the LE. What the cr and LE report as their machine name is not documented.[^faq]

---

## What Is Not Known

- **Chips**: the Ethernet transceivers, the USB hub and transceivers, the SD card reader, the flash chip and its size, the clock chip.
- **USB wiring**: which ports belong to the host controller and which, if any, to the OTG controller; where the USB 1.1 port J28 comes from.
- **The FPGA**: what its logic does beyond LEDs, reset and power, which the firmware uses, and what `fpga.resource` offers.
- **PCI Express interrupts under AmigaOS**: whether the kernel uses the number that the firmware writes or the inputs of the four lines.
- **Clocks of a physical board**, and which part runs at 1.15 GHz.
- **AmigaOS mappings** of the FPGA, the AHB devices and PCI Express, and everything that only a disassembly of the Sam460 kernel and drivers would show.
- **The hand-over to AmigaOS**: what the second-stage loader and the `loader` file receive from U-Boot and what the kernel receives from the loader (registers, structures, the form of the module list). For the X5000 this is written down in [Kicklayout and Loader](../02_boot/kicklayout_and_loader.md); for the Sam boards it was not read. The emulated board started through a U-Boot built for the emulator, so the hand-over ran unseen. What stand-in loaders show about it is collected in [Boot by Machine](../02_boot/boot_by_machine.md#the-hand-over-machine-by-machine).
- **What must answer for the system to start**: no device was removed one by one. [What AmigaOS 4 Expects of the Hardware](what_the_system_needs.md#the-other-boards) collects what the emulated board lacks and still reaches the Workbench.
- **The audio path**: no sound was played. The log of the emulated board has the line `SM502: Card found`, whose author was not determined, and the emulator's SM501 model is described as a display part.
- **Sam460cr and Sam460LE**: nothing beyond the manual of the cr and published descriptions.

---

## References

- ACube Systems, [*Sam460ex User Guide*, version 1.3](https://intuitionbase.com/sites/default/files/2024-08/Sam460ex_EndUserManual_v1.3.pdf), 8 December 2012; [*Sam460cr User Guide*, version 1.0](https://www.acube-systems.biz/download/Sam460cr_EndUserManual_v1.0.pdf), 22 October 2014; [*Sam440ep-flex User Guide*, version 0.2](https://intuitionbase.com/sites/default/files/2024-08/flex_manual_0.2.pdf)
- ACube Systems, [How to make an AmigaOS 4 bootable USB key or SD card for Sam4x0](https://intuitionbase.com/sites/default/files/2024-08/Make_Bootable_USB-SD_QuickGuide_v.1.0.pdf)
- [U-Boot for the emulated Sam460ex, QEMU project](https://github.com/qemu/u-boot-sam460ex), based on ACube's version of April 2011: `board/ACube/Sam460ex/Sam460ex.c`, `board/ACube/Sam460ex/init.S`, `include/configs/Sam460ex.h`
- AMCC, [*PowerPC 460EX Embedded Processor*, Preliminary Data Sheet, revision 1.19](http://datasheet.octopart.com/PPC460EX-NUB800T-AMCC-datasheet-11553412.pdf), 17 June 2009; revision 1.20 of 23 October 2009 for the change log
- AppliedMicro, *PPC460EX/EXr/GT Embedded Processor User's Manual*, revision 1.22, 30 March 2012: chapter 11.3, "UIC Interrupt Assignments"; chapter 20.10, "PCI Express Internal Interrupts"; the pin function register `SDR0_PFC1`
- Linux: [`arch/powerpc/boot/dts/canyonlands.dts`](https://github.com/torvalds/linux/blob/master/arch/powerpc/boot/dts/canyonlands.dts), the device tree of Canyonlands, the reference board of the 460EX; [`sam440ep.dts`](https://github.com/torvalds/linux/blob/master/arch/powerpc/boot/dts/sam440ep.dts). The Linux source has no tree for the Sam460ex
- QEMU: [`hw/ppc/sam460ex.c`](https://github.com/qemu/qemu/blob/master/hw/ppc/sam460ex.c) and the [documentation of the machine](https://www.qemu.org/docs/master/system/ppc/amigang.html)
- Intuition Base, [Sam460 - PCIe pioneer](https://intuitionbase.com/articles/sam460-pcie-pioneer): variants, a lead for the audio link and the card reader
- Serial log of the emulated Sam460ex with the debug kernel 54.30; file lists of AmigaOS 4.1 Updates 3 to 5 and of Final Edition and its updates
- SDK 54.25: `expansion/expansion.h`, `expansion/pci.h`, `exec/exectags.h`

## See Also

- [AmigaOne X5000](amigaone_x5000.md): the same kind of description for the other SoC board
- [Hardware Platforms](../00_overview/hardware_platforms.md#sam440ep-and-sam460ex): history and dates of the Sam boards
- [Boot by Machine](../02_boot/boot_by_machine.md#sam440-and-sam460-the-same-scheme-with-published-source): U-Boot, `boota` and the SLB
- [Cores Compared](../17_powerpc/cores_compared.md): the 440 core of the 460EX next to the others
- [MMU](../17_powerpc/mmu.md#sam440-and-sam460-a-hash-table-searched-by-software): address translation on the Sam boards
- [PCI Drivers](../14_driver_development/pci_drivers.md): finding a card and its interrupt
- [Interrupts and Timers](interrupts_and_timers.md): the same subject on the X5000
- [Release Matrix](../16_updates/release_matrix.md): which package has which Sam460 file

[^glance]: Board data: ACube's *Sam460ex User Guide* 1.3. Dates, the release of AmigaOS for the board and the AmigaOne 500: [Hardware Platforms](../00_overview/hardware_platforms.md#sam440ep-and-sam460ex) with its sources. Clocks of the board variants: Intuition Base; "upto 1.150 Ghz": user guide. Core, FPU, caches, clock grades, SATA speed: data sheet of the 460EX, revision 1.19, pages 1, 5, 11 and 21; revision 1.20 has the same grades, and its revision log has the entries of 26 September and 18 December 2008 about 1.066 GHz. Machine type: `expansion/expansion.h` and the crash report of the emulated board, "Machine model: 7 (Sam460ex)". Kernel files for the Sam460 exist from Update 3 to Final Edition Update 3: [Release Matrix](../16_updates/release_matrix.md).
[^peculiar]: First with PCI Express: dates in [Hardware Platforms](../00_overview/hardware_platforms.md). Power: data sheet, page 1, "less than 5W at 1GHz with DDR2". Passive cooling, FPGA connector and the limits of the graphics chip: user guide. `fpga.resource` 53.1 is a Kickstart file since Update 3 and starts on the emulated board; the SDK 54.25 has no header for it. AltiVec: the data sheet lists none, see [Cores Compared](../17_powerpc/cores_compared.md).
[^buses]: Data sheet of the 460EX, block diagram on page 6 and "Internal Buses" on page 12; the shared transceiver on pages 15 and 21. That DCRs are reached by `mtdcr` and `mfdcr`: the same data sheet, page 7. That these instructions are privileged: Book E of the PowerPC architecture; not tried here.
[^fast]: SM502 as a PCI device at 0:6.0 and the slot's graphics card at 0:4: `fix_pci_bars()` and `assign_pci_irq()` in `Sam460ex.c` of the U-Boot source; the list of PCI devices that U-Boot prints on the emulated board has 126F:0501 at device 6. Port 1 as the four-lane port: `board_pcie_first()` in the same file and the block diagram of the data sheet. The two numbers: the constants for the SM501 in `include/sm501.h` of the same source. Connectors, jumper and the advice on cards: user guide. Audio: the user guide names the SM502 as "audio/video" chip and the ALC655 as codec; Intuition Base writes that on the Sam460ex "you can use the AC97 on the SM502 chip for sound".
[^variants]: *Sam460cr User Guide* 1.0, whose list lacks the SM502, the codec and the SATA port; [announcement of the cr](https://amiga-news.de/en/news/AN-2014-10-00051-EN.html); LE: Intuition Base and the [announcement of 2022](https://amiga-news.de/en/news/AN-2022-02-00052-EN.html).
[^slow]: `include/configs/Sam460ex.h` of the U-Boot source: bank registers of the external bus (`CONFIG_SYS_EBC_PB0CR`, `PB2CR`), I²C addresses of the memory module data, the bootstrap EEPROM, the environment EEPROM (`0xa8>>1`) and the clock chip, the transceiver addresses, the pin table, and the NAND bank. UART 0: `board_early_init_f()` in `Sam460ex.c` writes 0 to `SDR0_PFC1` under the comment "UART0: 8 pins", which the user's manual of the chip confirms for that register; the reference board's file sets 4 pins there. Pins 34 to 39 of the pin table are the same in `canyonlands.h` of U-Boot 2010.06. RGMII mode: `misc_init_r()` in `Sam460ex.c`. Clock chip: `CONFIG_RTC_M41T62` stands in `canyonlands.h` too; `st,m41t80` in `canyonlands.dts` and `sam440ep.dts`; `hw/ppc/sam460ex.c` of QEMU. One port per USB controller: data sheet, page 20, one ULPI interface each, and `CONFIG_SYS_USB_OHCI_MAX_ROOT_PORTS` in `Sam460ex.h`. SD card: ACube's guide for a bootable USB key or SD card; Intuition Base says the reader is connected by USB 2.0. USB ports and optional parts: user guide.
[^share]: Data sheet, "PCI Express Controller" and "Serial ATA". Jumper and menu entry: user guide, note 1. The variable `serdes` and the two messages: `checkboard()` and `canyonlands_sata_init()` in `Sam460ex.c`; the default in `Sam460ex.h` is `serdes=sata2`. Driver message: log of the emulated board, `sam460sata.device` 53.22.
[^irq]: Inputs of all four controllers and of the sixteen external pins: user's manual of the 460EX, tables 11-1 to 11-4; the general interrupts of the PCI Express ports: its chapter 20.10.1. `canyonlands.dts` and `hw/ppc/sam460ex.c` of QEMU have the same cascade and the same inputs for the on-chip devices, with one exception: the tree gives input 6 of UIC1 to the external bus, the manual input 5, and input 6 to the NAND controller. Board pins: the comment "Sam460ex IRQ MAP" in `Sam460ex.c`. PCI slot: the same file ("all pci IRQ on external slot are connected to UIC1-0"). The numbers 32, 116, 96 and 102: `assign_pci_irq()`. The emulator connects its SM501 model to the input of the PCI slot, not to input 20 of UIC3. Registers and interrupt 48: log of the emulated board, kernel 54.30 and `sii3112ide.device` 53.22. The polarity values in the log differ from those that the firmware source writes, so the kernel set them; for the enable bits this was not examined. The two extra inputs, 3 of UIC1 and 11 of UIC3, are those that the firmware source marks for IRQ2 and IRQ12. They belong to neither pin, which looks like an error in the firmware.
[^map]: Physical addresses: data sheet, table 1, with its note that memory, level 2 cache and on-chip memory can be placed elsewhere. Effective addresses and translations of the firmware: `Sam460ex.h` and the table `tlbtab` in `init.S` of the U-Boot source; the PCI windows in `pci_master_init()`, those of PCI Express in `arch/powerpc/cpu/ppc4xx/4xx_pcie.c`. Memory controller: data sheet, page 16, "Up to 8GB in four external banks". Flash: `CONFIG_SYS_FLASH_SIZE` and `CONFIG_SYS_EBC_PB0CR` in `Sam460ex.h`; `hw/ppc/sam460ex.c` of QEMU, with the remark about 512 KiB. On-chip memory in the firmware: `CONFIG_SYS_OCM_BASE`. AmigaOS: the lines `InternalMapMemory` and `_mmu_RemapMemory` in the log of the emulated board; the start of the kernel heap from [Boot by Machine](../02_boot/boot_by_machine.md#what-the-kernel-does-differently). Byte order of the USB host: `CONFIG_SYS_OHCI_SWAP_REG_ACCESS` in `Sam460ex.h` and `ohci-le` in `canyonlands.dts`; of the FPGA: `in_be16()` in `Sam460ex.c`. Linux windows: the `ranges` of the PCI nodes in `canyonlands.dts`.
[^drivers]: Module names, versions and messages: serial log of the emulated Sam460ex. Files per package: [Release Matrix](../16_updates/release_matrix.md), [Drivers and Network History](../16_updates/drivers_network_history.md) and [AmigaOS 4.0 to Update 6](../16_updates/os40_to_update6.md). Level 2 cache set-up in Update 5: the last of these. `nonvolatile.library` needs `nvram.resource` or `bootsd.resource`: [OS 3 API Coverage](../15_references/os3_api_coverage.md). `serial.device`: [Driver Models](../14_driver_development/driver_models.md). Disk LED: pin table in `Sam460ex.h`. What the firmware does before AmigaOS: `last_stage_init()` in `Sam460ex.c`.
[^clocks]: Banner of U-Boot and the lines of `HAL_CalibrateTimer` and `HAL_GetDefaultQuantum` in the log of the emulated board; QEMU sets these frequencies as constants in `hw/ppc/sam460ex.c`. Limits: data sheet, table 19. Reference and serial clocks: `CONFIG_SYS_CLK_FREQ` and `CONFIG_SYS_EXT_SERIAL_CLOCK` in `Sam460ex.h`.
[^example]: Constants: `expansion/expansion.h`, `exec/exectags.h`, `expansion/pci.h`. Device numbers: list of PCI devices in the log of the emulated board; `pci_find_device(PCI_VENDOR_SM, PCI_DEVICE_SM501, 0)` in `assign_pci_irq()` of the firmware source. Driver message: the same log.
[^usb]: Notes of Update 3 and the change log of Final Edition Update 1, as cited in [AmigaOS 4.0 to Update 6](../16_updates/os40_to_update6.md) and [Final Edition and Update 1](../16_updates/final_edition_and_update1.md). The two controllers: data sheet, "Universal Serial Bus 2.0".
[^faq]: Cards and memory: user guide, notes 3, 5 and 6. Larger modes: [Update 3](../16_updates/update3.md). Boot from SD or USB: ACube's guide. AmigaOne 500 and the kernel folders: [Release Matrix](../16_updates/release_matrix.md) and [Cores Compared](../17_powerpc/cores_compared.md#which-kernel-for-which-core).
[^unused]: File lists as for the driver tables. Memory controller: data sheet, page 16. Limit of 2 GB: user guide; the remark about 4 GiB: `hw/ppc/sam460ex.c` of QEMU; the 4 GB module: Intuition Base, a single report.
[^sams]: Sam440ep-flex: its user guide 0.2 and `sam440ep.dts` of Linux. Sam440ep, dates and clocks: [Hardware Platforms](../00_overview/hardware_platforms.md#sam440ep-and-sam460ex). Sam460cr and LE: their sources above. Kernel files: [Cores Compared](../17_powerpc/cores_compared.md#which-kernel-for-which-core). Machine types: `expansion/expansion.h`.
[^x5000]: X5000 column: [AmigaOne X5000](amigaone_x5000.md), [Interrupts and Timers](interrupts_and_timers.md) and [Boot by Machine](../02_boot/boot_by_machine.md#what-the-kernel-does-differently). PCI Express version: data sheet of the 460EX, page 15.
[^linux]: Device tree: `canyonlands.dts`; `ft_board_setup()` in `Sam460ex.c` changes the flash mapping in the tree and disables either the SATA node or the first PCI Express node before Linux starts. MSI: data sheet, "PCI Controller" and "PCI Express Controller". Size of the variable store: `CONFIG_ENV_SIZE` in `Sam460ex.h`.
