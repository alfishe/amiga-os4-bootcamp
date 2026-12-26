[← Home](../README.md) · [Driver Development](README.md)

# Programming the Pegasos II — Drivers, Finding a Device, Device Tree, Emulator against Board

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 up to Final Edition Update 3 on the Pegasos II (bplan, Genesi). Nothing here was checked on a physical board. The AmigaOS side rests on the discs and on exec 54.30 running in the QEMU model; the hardware side on the maker's schematic, a firmware listing of a real board, the chip data sheet and Linux

## Overview

The Pegasos II is a desktop mainboard of 2003 with a PowerPC processor on a plug-in card, a G3 or a G4, on which AmigaOS 4.1 runs. This article is for people who write or debug drivers and system tools for it, or who read its boot log. It says which AmigaOS driver serves which part, how a program finds a device, what the kernel takes from the firmware, and which mistakes are typical. The hardware itself, with block diagrams, slots, interrupt wiring and the address map, is described in [Pegasos II](../01_hardware/pegasos2/pegasos2.md).

An application needs none of this: it opens the devices of the system as on every machine.

Two large chips do nearly everything on the board. The **system controller**, a Marvell MV64361, connects the processor to memory and to two PCI buses and contains two Ethernet controllers. The **south bridge**, a VIA VT8231, is a chip made for PC boards and holds the disk ports, USB, sound, a second Ethernet controller and the old PC ports.

That PC heritage decides how drivers work here. Almost every device is a PCI function with a vendor and device number or an ISA port at an address every PC programmer knows, so a driver finds its hardware by asking expansion.library. On the [AmigaOne X5000](../01_hardware/x5000/amigaone_x5000.md) the same kinds of devices sit inside one chip at fixed addresses and cannot be found that way.

What a PCI driver does on any machine is taught in [PCI Drivers](pci_drivers.md), and what it must not assume in [Drivers Across Machines](drivers_across_machines.md). What the kernel takes from the firmware's device tree at the hand-over is known only in outline: [What the Kernel Needs from the Device Tree](#what-the-kernel-needs-from-the-device-tree).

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

## Which Driver Serves Which Block

"Kickstart" means loaded by the boot loader through the Kicklayout; "disk" means loaded later. "None found" means that no file with a matching name exists in the packages compared for this knowledge base (the discs and updates of the [release matrix](../16_updates/release_matrix.md)). It does not mean that no driver exists anywhere. Versions are those of the Final Edition disc and of the system with FE Update 2 that ran in the emulator.[^drivers]

### Devices on PCI

"Where" gives device and function on the 33 MHz bus, unless the column says otherwise.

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
| PS/2 keyboard and mouse | 0x60 | `ps2.resource` 52.1 (Kickstart) | `keyboard.device` takes its input from it; see [Driver Models](driver_models.md) |
| Serial port | 0x2F8 | kernel (debug output); `serial.device` (disk) | the device did not work on this machine before version 54.1 of FE Update 1 |
| Parallel port | 0x3BC | `pegparallel.device` 53.1 (disk) | |
| Clock | 0x70 | `battclock.resource` (Kickstart) | setting the clock failed before version 54.1 of FE Update 1 |
| Firmware variables | flash | `nonvolatile.library` (Kickstart) | through which path it reaches them was not examined |
| Power off, reset | 12.4 or firmware service | `acpi.resource`, inside the kernel | which of the two the kernel uses was not examined |
| Floppy | 0x3F0 | **none**: the Kicklayout has no `trackdisk.device` | |
| Game port, MIDI | | **none found** | `gameport.device` 52.1 in the Kickstart is the AmigaOS device for mouse and joystick input and starts on this machine; whether it reads the PC game port of the VT8231 was not examined |
| Infrared | | **none found** | |

One driver deserves a note. The audio function of the VT8231 has the same device number, 1106:3058, as that of the VIA 686B south bridge on the AmigaOne XE, and the firmware even prints the name of the older chip for it. That is why a driver written for the AmigaOne serves the Pegasos II as well.

---

## Interrupts under AmigaOS

The board has two interrupt controllers [in a chain](../01_hardware/pegasos2/pegasos2.md#interrupts-two-controllers-in-a-chain): the pair of 8259 controllers of a PC inside the south bridge, whose output goes to a controller inside the MV64361.[^irq]

Linux treats the 8259 pair as the only interrupt controller of the machine. Which registers the AmigaOS kernel uses was not examined; the kernel file for this machine was not disassembled. On the emulated board, the substitute for the firmware routed all four PCI lines to ISA interrupt 9 and the IDE controller to 14, and AmigaOS ran with that. What the real firmware sets was not read from a board. For the interrupt numbers that a driver sees, see [Interrupts and Timers](../01_hardware/x5000/interrupts_and_timers.md); the numbers given there are those of the X5000.

---

## Memory Layout and Byte Order

How AmigaOS lays out its own memory on this machine (Kickstart at 0x01800000, kernel heap from 0xE0000000) is listed in [Kernel Cold Start](../02_boot/kernel_coldstart.md#on-other-machines).

PCI devices and the registers of the MV64361 are little-endian, the processor is big-endian.[^map] A driver that reads a 32-bit register of a card must swap the bytes or use the access functions of expansion.library, which do it; see [PCI Drivers](pci_drivers.md). The addresses of the I/O windows and of the MV64361 are in the [address map](../01_hardware/pegasos2/pegasos2.md#address-map) of the board.

---

## What the Kernel Needs from the Device Tree

On this board the device tree of the firmware is the hand-over: the kernel has no fixed table of the hardware. Which nodes and properties it reads was **not examined**; no Pegasos kernel was disassembled for it. The stand-in loader gives the only hint. Under the emulator's built-in firmware it has to complete the tree before `loader.of` and the kernel can use it, and it logs what it adds:[^added]

| Added by the stand-in loader | To which nodes | What that suggests |
|---|---|---|
| the property `assigned-addresses` | every device node below `/pci@80000000` and `/pci@C0000000` | AmigaOS takes the addresses of PCI devices from the tree and does not assign them itself |
| an interrupt property, value `0109` in the log | the graphics card and the network card | the interrupt line of a card comes from the tree too |

A real Open Firmware writes both by itself when it probes the buses. So for a start without the firmware, the tree must at least name the two PCI host bridges with their I/O and memory ranges and give every device its assigned addresses; the source of the stand-in loader, `brd_pegasos2.c` in BBoot, is the only description of the complete set that we know. Whether the kernel calls the firmware again after the hand-over, through the client interface or RTAS (the run-time services), was not examined either. `openfirmware.resource` offers such calls to programs. The registers that `loader.of` accepts from the stand-in loader are in [Boot by Machine](../02_boot/boot_by_machine.md#the-hand-over-machine-by-machine).

---

## What the Emulator Showed

The following was seen with exec 54.30 on QEMU's Pegasos II model, where a stand-in loader replaces Open Firmware. It shows the logic of the drivers, not the behavior of a board.[^emul]

- The kernel reports `Machine model: 5 (Pegasos II)`, and `GetCPUInfoTags()` returns one processor.
- `peg2ide.device` finds one chip with two ports at I/O 0x1000 and 0x1010 and bus master registers at 0x1020, the ranges of function 12.1, and starts one task per port.
- `uhci.usbhcd` has two units.
- With the G4 model, graphics.library prints `AltiVec/VMX enabled`.
- `it8212ide.device`, `lsi53c8xx.device` and four `sii…ide.device` drivers for controller cards start, find nothing and end.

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

The same port number can exist on both buses with different devices behind it, as the [address map](../01_hardware/pegasos2/pegasos2.md#address-map) shows. Only the `PCIDevice` knows which I/O window is meant.

### 4. Card Registers Read Without a Swap

A 32-bit register of a PCI card is little-endian, the processor big-endian. `InLong()` and `ReadConfigLong()` of the device object return the value the right way round. A pointer access to a memory range of the card does not: there the driver swaps the bytes itself, or sets the range up with `SetEndian()`. [PCI Drivers](pci_drivers.md) shows both.

### 5. AltiVec Assumed

A program built with `-maltivec` and started on a G3 card ends with an illegal instruction exception at the first vector instruction. Ask `GetCPUInfoTags()` for `GCIT_VectorUnit` and keep a scalar path; see [PowerPC for AmigaOS 4](../17_powerpc/powerpc_for_os4.md).

### 6. The Emulator Taken for the Board

QEMU's model has no gigabit controller, no FireWire controller and no Rhine Ethernet, answers unknown registers of the system controller with 0, and was started here without the real firmware. Its PCI device numbers for cards are those that the emulator chose. A driver that works there has not met the interrupt chain or the clock of a board.

---

## FAQ

**Is there a kernel for the G3 and one for the G4?** The packages contain one kernel for this machine, and both cards were sold with the board; a run on a G3 was not made here, not even in the emulator. Only the G4 has AltiVec, which graphics.library uses when it is present.

**Why does the firmware show two devices named `host`?** Each of the two PCI buses has the system controller as its device 0.

**Why does the gigabit controller not appear in a PCI scan?** It is a part of the MV64361 and has no PCI number of its own.

---

## Compared with Other Machines

A driver finds the on-board devices of the Pegasos II by PCI numbers and PC ports. The first Pegasos and the AmigaOne XE work the same way; on the AmigaOne X5000 the drivers contain fixed addresses.[^comp]

If you come from a PC or from Linux:

| Expectation[^analog] | On the Pegasos II |
|---|---|
| PCI configuration through ports 0xCF8 and 0xCFC | registers of the system controller with these offsets, one pair per bus; under AmigaOS use expansion.library |
| ISA ports through `in` and `out` instructions | PowerPC has no such instructions; ports are bytes at 0xFE000000 plus the port number |
| Interrupt numbers of the 8259 | exist in hardware; AmigaOS hands a driver its own number through `MapInterrupt()` |
| Flattened device tree of Linux | the older form: a tree that the firmware builds at every start and that the system asks through a call interface |

The hardware is compared in [Pegasos II](../01_hardware/pegasos2/pegasos2.md#compared-with-other-machines).

---

## What Is Not Known about the Software

- Which interrupt registers the AmigaOS kernel uses, the 8259 pair alone or also those of the MV64361, and which interrupt numbers drivers get. Not documented; not tested here.
- Which bus numbers AmigaOS gives the two PCI buses.
- Whether AmigaOS reads the clock, the firmware variables and the power switch through the firmware's services or through the hardware.
- Whether drivers for the gigabit port or for FireWire exist outside the packages of Hyperion.
- Which nodes and properties of the device tree the kernel and `loader.of` read, which registers the loader receives, and whether the kernel calls the firmware after the hand-over. See [What the Kernel Needs from the Device Tree](#what-the-kernel-needs-from-the-device-tree) for the little that the stand-in loader shows.

Open questions about the hardware are listed [with the board](../01_hardware/pegasos2/pegasos2.md#what-is-not-known).

---

## References

- bplan GmbH, *Pegasos II* schematic, revision 2B5, 32 sheets, published by Genesi: [powerdeveloper.org](https://www.powerdeveloper.org/platforms/pegasos/schematics), [archived copy](https://web.archive.org/web/20260723055851/https://www.powerdeveloper.org/platforms/pegasos/schematics)
- Firmware listings of two real boards (G3 and G4, revision 2B, firmware of 10 August 2004), files `PegasosII_OFW-Tree.txt` and `PegasosII_OFW-Dump.txt` at the [Pegasos II page of the qmiga project](https://codeberg.org/qmiga/pages/wiki/SubprojectPegasos2)
- Marvell, *MV64360/1/2 System Controller for PowerPC Processors*, data sheet MV-S100614-00, revision B, 2003
- VIA Technologies, *VT8231 South Bridge*, data sheet, revision 2.32 of 10 May 2004
- Linux: [`arch/powerpc/platforms/chrp/pegasos_eth.c`](https://github.com/torvalds/linux/blob/master/arch/powerpc/platforms/chrp/pegasos_eth.c), [`setup.c`](https://github.com/torvalds/linux/blob/master/arch/powerpc/platforms/chrp/setup.c) and [`pci.c`](https://github.com/torvalds/linux/blob/master/arch/powerpc/platforms/chrp/pci.c) in the same directory
- QEMU: [documentation of the machine](https://www.qemu.org/docs/master/system/ppc/amigang.html); sources `hw/ppc/pegasos.c` (`pegasos2.c` in older releases), `hw/pci-host/mv64361.c`, `pc-bios/dtb/pegasos2.dts`
- [BBoot](https://codeberg.org/qmiga/bboot), `brd_pegasos2.c`: what the loader sets up for AmigaOS when the firmware is missing
- Freescale, application note [AN2666](https://www.nxp.com/docs/en/application-note/AN2666.pdf), *Genesi Pegasos II Setup*, 2004
- SDK 54.25: `expansion/expansion.h`, `expansion/pci.h`, `interfaces/openfirmware.h`

## See Also

- [Pegasos II](../01_hardware/pegasos2/pegasos2.md): the board, its chips, buses, slots, interrupt wiring and address map
- [PCI Drivers](pci_drivers.md): finding a device, ranges, interrupts, byte order
- [Drivers Across Machines](drivers_across_machines.md): what a driver must not assume
- [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md): interrupt servers under AmigaOS 4
- [Driver Models](driver_models.md): which contract each device class uses
- [Boot by Machine](../02_boot/boot_by_machine.md): Open Firmware, `amigaboot.of` and the boot commands of this machine
- [Final Edition and Update 1](../16_updates/final_edition_and_update1.md#the-pegasos-ii-disc): the files of the disc for this machine

[^irq]: Wires: schematic 2B5, sheets 1, 2 and 13 (nets INTR, INTR_IN, INTR_OUT, PINTA to PINTD; pins INT1# on PINTA and INT0# on PINTB; the note "Southbridge is INT Controller"). Interrupt acknowledge register: Marvell data sheet, table 410. The 64 causes: `hw/pci-host/mv64361.c` in QEMU, after the data sheet. Address: property `8259-interrupt-acknowledge` of `/pci@80000000` in the firmware listing. Linux: `chrp/setup.c` takes the 8259 as the only controller on a Pegasos and reads that property; `pegasos_eth.c` gives the port interrupt 9. Routing on the emulated board: `hw/ppc/pegasos.c` and the log of BBoot.
[^map]: Windows and interrupt acknowledge address: `PegasosII_OFW-Tree.txt`. Registers at 0xF1000000 and the static memory at 0xF2000000: `pegasos_eth.c` in Linux, whose function `Enable_SRAM` switches the memory on; Linux maps 16 KiB of the registers, QEMU models 64 KiB. Configuration and interrupt acknowledge registers: Marvell data sheet, tables 408 to 410, and `hw/ppc/pegasos.c` in QEMU; little-endian registers: section 9.16 of the data sheet. The two ports at 0x4D0: `brd_pegasos2.c` of BBoot and the VT8231 data sheet, function 0. ROM: `hw/ppc/pegasos.c`. The two devices at port 0x1000: the `assigned-addresses` of `ide@C,1` and `display@8` in the listing.
[^drivers]: File names and versions: the Final Edition disc for the Pegasos II and its `install.py`, see [Final Edition and Update 1](../16_updates/final_edition_and_update1.md#the-pegasos-ii-disc), and [Drivers and Network History](../16_updates/drivers_network_history.md). Loaded modules and their messages: boot log of exec 54.30 on the emulated board. Time base: firmware listing and `timer.device` on the emulated board. Floppy: [Classic and Native](../00_overview/classic_and_native.md). `gameport.device`: [AmigaInput](../09_devices/amigainput.md). The shared audio device number: firmware listing, which prints "VT82C686A/B" for function 12.5.
[^added]: Serial log of the same run: BBoot 0.8 prints each node with `Added assigned-addresses`, for two nodes `Added assigned-addresses, set interrupt 0109`, and the ranges of the two bridges (`/pci@80000000: io fe000000/10000 mem 80000000/40000000`, `/pci@c0000000: io f8000000/10000 mem c0000000/20000000`). The conclusions in the right column are ours. Functions of the resource: SDK 54.25, `interfaces/openfirmware.h`.
[^emul]: Boot log of the debug kernel 54.30 on QEMU's `pegasos2` machine, started with BBoot 0.8; the test systems are described in [References](../15_references/README.md#the-test-systems).
[^comp]: First Pegasos: [QEMU documentation](https://www.qemu.org/docs/master/system/ppc/amigang.html) and `hw/ppc/pegasos.c` for the chips, [Wikipedia](https://en.wikipedia.org/wiki/Genesi_Pegasos) for processor, memory and network; machine types in `expansion/expansion.h`. AmigaOne XE: [Hardware Platforms](../00_overview/hardware_platforms.md#amigaone-se-xe-and-micro-a1). X5000: [AmigaOne X5000](../01_hardware/x5000/amigaone_x5000.md).
[^analog]: Firmware and its x86 emulator: [qmiga page](https://codeberg.org/qmiga/pages/wiki/SubprojectPegasos2) and the boot text in `PegasosII_OFW-Tree.txt`, which reports the cycles used for the graphics ROM. Configuration registers: `hw/ppc/pegasos.c`. Interface to the tree under AmigaOS: `interfaces/openfirmware.h`.
[^sockets]: Installer: `install.py` of the Final Edition disc. Position of the sockets: Freescale AN2666, section 3 and figure 3, for the Genesi system in its case; another case or bracket may differ.
