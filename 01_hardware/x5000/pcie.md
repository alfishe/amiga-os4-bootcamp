[← Home](../../README.md) · [Hardware](../README.md) · [AmigaOne X5000](README.md)

# PCI Express on the X5000 — Root Ports, Address Windows, Boot Scan, Interrupt Lines

<!-- type: machine -->

> **Applies to**: AmigaOne X5000 (P5020) with AmigaOS 4.1 Final Edition, kernel 53.89

## Overview

PCI Express (PCIe) is the bus that connects expansion cards to the processor: graphics, sound, network and disk controllers. Older PCI cards use the same programming model. Each card carries a small *configuration space* that says what it is and which address ranges it needs. This article describes the PCI Express hardware of the AmigaOne X5000: the two controllers in the processor chip, the windows through which processor and cards reach each other, the interrupt lines, and what the system finds and assigns when it starts.

It is for everybody who wants to know how a card is connected, or who reads a boot log with a missing card. How a program reaches a card on this machine is in [PCI Access on the X5000](../../14_driver_development/x5000_pci_access.md), and how to write a driver, step by step, in [PCI Drivers](../../14_driver_development/pci_drivers.md).

AmigaOS does not configure PCI Express itself. The firmware trains the links, numbers the buses and assigns all addresses. The kernel reads what it finds and maps it. If a card does not show up, the place to look is therefore the firmware.[^scan]

One register of a graphics card has three addresses on an X5000. A program sees the registers of the Radeon at 0x88000000. The CPU puts 0xC_08000000 on the on-chip bus, a 36-bit number that does not fit in a C pointer. The card itself answers to 0xE8000000, and this is the value in its own configuration space.

---

## Controllers, Root Ports and Slots

The P5020 has four PCI Express controllers, and the kernel uses two of them. Each of the two has a **root port**, the bridge inside the P5020 behind which the bus of the cards begins. Controller 1 (PEX1) serves the x16 slot alone. Controller 2 (PEX2) serves all other slots through a PCI Express switch, and the two PCI slots through a bridge behind that switch. The slots and the device numbers on a real board are in [AmigaOne X5000](amigaone_x5000.md).

The emulated board, from which the measurements in this article come, has no switch: its cards sit directly behind the root ports.

---

## The Three Address Spaces

```mermaid
flowchart LR
    DRV["Program<br/>EA 0x88000E40"] --> MMU["Kernel page table"]
    MMU --> PA["Physical, 36 bits<br/>0xC_08000E40"]
    PA --> ATMU["PCIe controller 1<br/>outbound window"]
    ATMU --> BUS["PCIe bus<br/>0xE8000E40"]
    BUS --> BAR["BAR 2 of the card<br/>register 0x0E40"]
    CARD["Bus master in the card"] --> IN["Inbound window<br/>bus = physical"]
    IN --> RAM["Main memory"]
```

The **effective address** (EA) is what a program uses. The kernel's page tables translate it into the **physical address** (PA), which is what leaves the core. The P5020 has 36 physical address bits, and its windows for PCIe lie above 4 GiB. The **bus address** is what travels on PCI Express and is compared with a card's Base Address Registers (BARs). The controller's Address Translation and Mapping Unit (ATMU) converts between PA and bus address.

Each of the two controllers has its own windows:[^windows]

| | Controller 1 (PEX1) | Controller 2 (PEX2) |
|---|---|---|
| Registers (EA) | 0xFE200000 | 0xFE201000 |
| Memory window, EA | 0x80000000 | 0xA0000000 |
| Memory window, PA | 0xC_00000000 | 0xC_20000000 |
| Memory window, bus | 0xE0000000 | 0xE0000000 |
| Memory window, size | 512 MiB | 512 MiB |
| I/O window, EA | 0xF8000000 | 0xF8010000 |

<img src="assets/pcie_address_spaces.svg" width="960" alt="The 512 MiB windows of both controllers in three address spaces: one after the other in effective and physical addresses, but with the same range 0xE0000000 to 0xFFFFFFFF on two separate buses; the Radeon registers at 0x88000000, 0xC_08000000 and 0xE8000000">

*Left to right: what the program sees, what leaves the core, what is on the bus. The marked example is the register window of a Radeon behind controller 1.*

**The windows are constants of the kernel, not values it reads.** The kernel takes the two controllers from a fixed table that holds every number of the table above, the bus base 0xE0000000 included, and the four interrupt inputs of each controller. It does not read the outbound windows of the controller to learn them; it only prints them when the debug level is above 0. Firmware, or an emulator that takes its place, must therefore set up exactly these windows. What the kernel does read is everything behind the root port: bus numbers, bridges, BARs.[^consttable]

Both controllers use the *same* bus addresses, so a bus address identifies a device only together with its controller. In the machine examined, a Radeon on PEX1 and a network card on PEX2 both had 0xE0000000 in a BAR, and programs saw them at 0x80000000 and 0xA0000000.

The conversion for a memory BAR is therefore a subtraction and an addition per controller:

```text
EA = BAR - 0xE0000000 + EA of the controller's window
```

For the Radeon on controller 1 it looks like this:[^bars]

| BAR | Raw value in configuration space | Address for the program | Size | Kind |
|---|---|---|---|---|
| 0 | 0xE0000008 | 0x80000000 | 0x08000000 | memory, prefetchable |
| 1 | 0x00001001 | port 0x1000 | 0x100 | I/O |
| 2 | 0xE8000000 | 0x88000000 | 0x10000 | memory |

The low bits of a raw value are flags and not part of the address. Which of these numbers the system hands to a program is in [What the Resource Range Contains](../../14_driver_development/x5000_pci_access.md#what-the-resource-range-contains).

### Cards with Large Video Memory

The CPU can reach at most 512 MiB of bus space on each controller, for all BARs of all cards behind it. We expect that a graphics card with several gigabytes of memory shows only an aperture of it, typically 256 MiB, through its BAR. Everything beyond that is reachable only by the card itself. This is why a modern driver moves data into place with the card's own engines, and why "the framebuffer is mapped" cannot be assumed for every bitmap in video memory. The size of a board's memory and the size of its BAR are two numbers.

---

## Configuration Space

PCI Express defines 4 KiB of configuration space for each function. The P5020 reaches it through two registers per controller: the address goes to `PEX_CONFIG_ADDR`, at offset 0x000 of the controller's register block, and the data is read from `PEX_CONFIG_DATA` at offset 0x004. The address register has a field for the upper four bits of the offset, so the hardware reaches all 4 KiB. AmigaOS builds the address the conventional way, with 8 bits for the offset, and leaves that field at 0. The extended space from 0x100, with Advanced Error Reporting and similar structures, is therefore out of reach for its programs.

The offset wraps: an access to 0x100 reaches the vendor and device ID at offset 0, and 0x13C reaches the word at 0x3C.[^config] Configuration space is little-endian.

---

## The Boot Scan

The kernel scans both controllers before most residents start. The debug kernel reports each step, so its log is the first place to look for a missing card. An excerpt:

```text
[HAL_ScanPCI] Scanning PCIe controller 1 base address 0xFE200000 (low bus 0)
[HAL_ScanPCI] PCI device 0x1957, 0x0421 found on PCIe 1 00.00.00 (real bus 00)
[HAL_ScanPCI] Bridge device
[HAL_ScanPCI] PCI device 0x1002, 0x4966 found on PCIe 1 01.00.00 (real bus 01)
[HAL_ScanPCI] Range 0: 0x80000000 - 0x87FFFFFF
[HAL_ScanPCI] Range 2: 0x88000000 - 0x8800FFFF
[HAL_ScanPCI] IRQ assigning line 40 for pin 1 (was 0)
[HAL_ScanPCI] Scanning PCIe controller 2 base address 0xFE201000 (low bus 2)
[HAL_ScanPCI] PCI device 0x10EC, 0x8139 found on PCIe 2 03.00.00 (real bus 01)
[HAL_ScanPCI] Range 1: 0xA0000000 - 0xA00000FF
[HAL_ScanPCI] IRQ assigning line 41 for pin 1 (was 0)
```

```mermaid
flowchart TB
    FW["Firmware: links, bus numbers, BARs"] --> S["For each controller"]
    S --> D["For each bus and device:<br/>read vendor ID"]
    D -->|"0xFFFF"| D
    D --> O["Create the device object"]
    O --> T{"Header type"}
    T -->|"bridge"| B["Note bus numbers<br/>BARs are not sized"]
    T -->|"normal"| R["Size each BAR,<br/>compute EA, map memory"]
    B --> I["Write interrupt line"]
    R --> I
    I --> D
```

### Bus Numbers

**Bus numbers are global**, and they move. The kernel gives each controller a base number, one more than the last bus with a device on the controller before it, and adds the local bus number. A card in a slot of PEX1 therefore changes the bus numbers of PEX2. "3:0.0" above is bus 1 of controller 2. The first entry of each controller, 0:0.0 and 2:0.0, is the root port inside the P5020.

### Cards Without an Address

**What the firmware missed stays unusable.** If a BAR has no address, the kernel creates a range but maps nothing, and the device is visible without being accessible. The scan is not repeated either, so it does not support hot-plugging. 64-bit BARs are treated as 32-bit, and the upper half is skipped. This is safe because the firmware's window ends below 4 GiB on the bus.

### Memory Attributes of a BAR

**The mapping depends on the BAR.** Prefetchable memory gets the MMU attributes 0x86, other memory 0x8E. In the terms of `exec/memory.h` both are cache-inhibited and coherent, readable and writable for user code, and the second is also guarded. Guarded means that the CPU does not access the page speculatively. The CPU may merge or reorder accesses to the first kind, which is right for a framebuffer and wrong for registers.[^attributes]

User code can access device memory directly: the mapping is not restricted to supervisor mode. That makes a user-mode hardware test possible, and it makes a wild pointer into 0x80000000 write to the screen.

---

## Interrupts

PCI Express has no interrupt wires. A device sends an "assert INTA" message, and the root port turns it into a level on an input of the P5020's Multicore Programmable Interrupt Controller (MPIC). INTA has an input of its own. INTB to INTD are joined with the external interrupt pins 1 to 3 and 5 to 7, to which the board also connects the Ethernet transceivers, Xena and the supervisor chip. Three number spaces follow:

| Number | Example, PEX1 | Example, PEX2 | Used by |
|---|---|---|---|
| Pin | INTA = 1 | INTA = 1 | the card |
| MPIC index for INTA to INTD | 40, 1, 2, 3 | 41, 5, 6, 7 | kernel; written into `PCI_INTERRUPT_LINE` |
| Virtual interrupt | 56, 17, 18, 19 | 57, 21, 22, 23 | `AddIntServer()` |

The virtual number is the MPIC index plus 16; the numbers 0 to 15 are reserved for the classic Amiga interrupts such as the vertical blank. The numbers of all other devices are in [Interrupts and Timers](interrupts_and_timers.md#numbers-of-the-x5000).[^irq]

### Shared Lines

On the emulated board, an RTL8139 and an ES1370 at 3:0.0 and 3:1.0 both reported interrupt line 41 and virtual interrupt 57. This topology exists only in the emulator. On a real board the bus behind a root port holds one device, number 0: the controller sends no configuration access to other numbers there. Cards should share a line when a switch or bridge brings several of them to one controller. The bridge of the two PCI slots passes INTA to INTD on unchanged.

**The classic rotation is applied only partly.** On conventional PCI the pins rotate with the device number, so that device 1 uses another line than device 0. The kernel applies this rotation only to devices on a global bus number above 4, and it takes the bridge's device number into account only for bridges that sit on bus 4 itself. This is the kernel's knowledge about the X5000 board, coded as a constant.

### Message Signaled Interrupts

**Message Signaled Interrupts (MSI)** are an alternative in which the device writes a value to memory. A card with MSI enabled stops sending INTx. The hardware of the X5000 can receive them: the write goes through an inbound window to an index register of the MPIC, which has 24 sources for this, 224 to 247, each shared by up to 32 senders.[^msi] Whether any AmigaOS 4 driver for the X5000 uses MSI is not documented; not tested here. What that means for a driver is in [PCI Access on the X5000](../../14_driver_development/x5000_pci_access.md#leave-msi-switched-off).

---

## I/O Space

A few old cards have registers only in I/O space. The CPU has no I/O instructions; each controller maps 64 KiB of I/O space at an EA.

Ports are per controller as well. The Radeon on PEX1 and the RTL8139 on PEX2 both had an I/O range at port 0x1000.

---

## Direct Memory Access

In the other direction a card reads and writes main memory with bus addresses. The firmware sets the inbound windows so that a bus address equals the physical address. Physical is not effective, however: the buffer at EA 0x52EFB000 in a test was at 0x2177C000 on the bus.

The equality is a statement about the firmware of the X5000 and its two PCI Express controllers. Other machines are compared in [Addresses for DMA](../../14_driver_development/x5000_pci_access.md#on-the-other-machines).

The P5020 also contains an IOMMU, the Peripheral Access Management Unit (PAMU), which can restrict what a bus master reaches, and the Linux device tree names it as the IOMMU of the PCIe controllers. After a reset it is bypassed and lets everything pass, unless the chip starts in secure boot mode. Whether firmware or kernel changes that on the board is not documented; not tested here. The emulator has none.[^pamu]

Of the inbound windows, the kernel switches off number 2 during start-up: it writes 0 to the attribute register at offset 0xDB0, `PEXIWAR2` in the chip manual. What the real firmware uses this window for, and why the kernel disables it, is not known.

---

## Byte Order at Each Border

PCI is little-endian and the CPU runs big-endian. Nothing swaps by default, because the right swap depends on the size of the item. The address windows of the P5020 have a bit that swaps every 4 bytes; the chip manual reserves it for special cards. The rule is that **bytes keep their addresses**, so a 32-bit value arrives reversed.

Here is one register of the RTL8139 (TxConfig, value 0x74860000). It starts at offset +0 with its least significant byte, 0x00. A plain load puts that byte into the most significant place of the CPU register and gives 0x00008674. The instruction `lwbrx` (load word byte-reversed) turns the four lanes round and gives 0x74860000:[^endian]

<img src="assets/pci_byte_lanes.svg" width="920" alt="The bytes 00 00 86 74 at offsets 0 to 3: a plain load carries them straight into the register and gives 0x00008674, lwbrx crosses the four lanes and gives 0x74860000">

*The same four bytes, loaded straight and loaded crosswise.*

What lies on the other side depends on the border:

| Border | Byte order on the other side |
|---|---|
| Configuration space | little-endian |
| I/O space | little-endian |
| Registers in a memory BAR | little-endian |
| Pixels in a framebuffer | named by the pixel format |
| Descriptors in main memory, read by the card | little-endian |
| Payload (sectors, packets) | none; it is a string of bytes |

Some cards can swap in their own aperture. The Radeon has such a bit for its register window, and its driver sets it, so plain loads work there. That is a property of the card and its driver, and no rule for others. Who has to swap in a program is in [Byte Order in Code](../../14_driver_development/x5000_pci_access.md#byte-order-in-code).

---

## References

- SDK 54.25: `expansion/pci.h`, `exec/memory.h`; `expansion.doc`, `exec.doc`
- NXP, *QorIQ P5020 Reference Manual*, P5020RM, Rev. 5: chapters 10 (PAMU), 18 (PCI Express), 24 and 25 (interrupts); see [Sources](../../15_references/sources.md)
- A-EON Technology, *Cyrus Plus Motherboard Technical Reference Manual*, version 1.1.1: section 4.4, external interrupts
- Linux, [p5020si-post.dtsi](https://github.com/torvalds/linux/blob/master/arch/powerpc/boot/dts/fsl/p5020si-post.dtsi): `fsl,iommu-parent` of the PCIe nodes
- x5000-emu, `docs/os4-pcie.md` §1 to §8, §14; `docs/graphics-drivers.md`; `docs/radeon.md` §3
- Live measurements: the program in [PCI Access on the X5000](../../14_driver_development/x5000_pci_access.md#example-listing-the-bus), `GetMemoryAttrs()` in supervisor mode, boot log of the debug kernel, endian comparison on an RTL8139

## See Also

- [PCI Access on the X5000](../../14_driver_development/x5000_pci_access.md): the calls, the choice of access, byte order in code, a program that lists the bus
- [AmigaOne X5000](amigaone_x5000.md): the board and its slots
- [Address Map](address_map.md): the windows among all other addresses
- [Drivers across machines](../../14_driver_development/drivers_across_machines.md): what differs on the X1000, Sam460ex, Pegasos II and Classic machines
- [Interrupts and Timers of the X5000](interrupts_and_timers.md): the interrupt controller behind the lines of the slots
- [Firmware and AmigaBoot](../../02_boot/firmware_and_amigaboot.md): what runs before the scan
- [Kernel cold start](../../02_boot/kernel_coldstart.md): MMU set-up and the time of the scan
- [Memory](../../03_exec/memory.md): physical and effective addresses of RAM

[^scan]: The scan, the mapping and the interrupt numbers were read in the disassembly of the kernel; x5000-emu, `docs/os4-pcie.md` §1, §2 and §6. All addresses of cards come from the emulated X5000 with exec 53.89.
[^windows]: x5000-emu, `docs/os4-pcie.md` §4 and §5. The register blocks lie at the offsets 0x200000 and 0x201000 of the P5020 manual, section 18.6.
[^consttable]: x5000-emu, `docs/os4-pcie.md` §1, §3.2 and §4: the table of 48 bytes per controller in the data of kernel 53.89, and the offsets 0x000 and 0x004 of the two configuration registers. Not checked again in 54.30 and 54.57.
[^bars]: Measured with exec 53.89 and 54.30 on the emulated X5000.
[^config]: Address register and its field for the extended space: P5020 manual, section 18.6.1. The construction of the address from x5000-emu, `docs/os4-pcie.md` §5, the wrap measured with `ReadConfigLong()`. The byte order: `expansion.doc/SetEndian`.
[^attributes]: Attributes read with `GetMemoryAttrs()`, their meaning from `exec/memory.h`. The rest of the scan: x5000-emu, `docs/os4-pcie.md` §6.
[^irq]: Reserved numbers from `exec.doc/AddIntServer`. The rotation was read in the kernel, x5000-emu, `docs/os4-pcie.md` §6.7 and §7.3. Inputs of the MPIC: P5020 manual, section 25.3, and board manual, table 4. Device number 0: P5020 manual, section 18.12.1.10.1.1. PCI bridge: PI7C9X111SL data sheet, chapter 9. How a real board shares lines is a conclusion, §7.4.
[^msi]: P5020 manual, sections 18.12.2.2.2, 24.3.26 and 24.4.4.2; the source numbers follow from the position of the registers in the memory map in section 24.3.
[^pamu]: Inbound windows and the write to 0xDB0 from x5000-emu, `docs/os4-pcie.md` §8 and §14, which calls the register `PIWAR3`; its name and number: P5020 manual, section 18.6.27. PAMU: chapter 10 of the same manual, the bypass after a reset in section 27.3.27; the link to the PCIe controllers from [p5020si-post.dtsi](https://github.com/torvalds/linux/blob/master/arch/powerpc/boot/dts/fsl/p5020si-post.dtsi).
[^endian]: The rule and the swap bit of the windows: P5020 manual, section 18.12.1.2. The example: emulated X5000 with an RTL8139. The swap bit of the Radeon: x5000-emu, `docs/radeon.md` §3.
