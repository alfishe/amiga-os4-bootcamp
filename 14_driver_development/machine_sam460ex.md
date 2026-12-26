[← Home](../README.md) · [Driver Development](README.md)

# Programming the Sam460ex — Drivers, Finding a Device, Telling the Models Apart

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 Update 2 to Final Edition Update 3 on the ACube Sam460ex; Sam460cr, Sam460LE and AmigaOne 500 where they differ. **Nothing here was checked on a physical board.** What AmigaOS does was seen on an emulated Sam460ex with kernel 54.30; the facts about the hardware come from ACube's manual and firmware source, the manuals of the processor chip and the Linux description of its reference board

## Overview

The Sam460ex is a small mainboard from the Italian company ACube Systems that runs AmigaOS 4. Nearly all of the machine is one chip, the AMCC PowerPC 460EX, a **system-on-chip** (SoC): it contains the processor core and also SATA, USB, Ethernet, the serial ports, PCI and PCI Express. This article is for people who write drivers or system tools for the board, or who read its boot log. It says which AmigaOS driver serves which part, how a program finds a device, how to tell the models of the family apart, and which mistakes are typical. The hardware itself, with block diagrams, slots, interrupt wiring and the address map, is described in [Sam460ex](../01_hardware/sam460ex/sam460ex.md).

An application needs none of this: it opens the devices of the system as on every machine.

For the author of a driver this is the SoC design with the most unfamiliar rules among the AmigaOS 4 machines. As on the [AmigaOne X5000](../01_hardware/x5000/amigaone_x5000.md), a PCI scan does not find the on-chip devices. But here a part of the control registers is not in memory at all: two special processor instructions reach them. They are called Device Control Registers (DCR). And its physical addresses have 36 bits, while a program sees 32. What that means for a driver that wants to map a register is explained in [Pitfall 2](#2-a-32-bit-address-from-a-linux-source).

One property of the board reaches every program that deals with disks. The SATA port of the chip and the one-lane PCI Express slot share a transceiver, so [only one of them exists at a time](../01_hardware/sam460ex/sam460ex.md#slots-and-ports-that-exclude-each-other). The jumper J16 on the board and a firmware setting choose.

What a PCI driver does on any machine is taught in [PCI Drivers](pci_drivers.md), and what it must not assume in [Drivers Across Machines](drivers_across_machines.md). One part is missing for this board: what the loader and the kernel receive when they are started. It was read for the X5000 only; see [What Is Not Known](#what-is-not-known-about-the-software).

---

## Telling the Models Apart

`GetMachineInfoTags()` of expansion.library returns the machine type, and `GetCPUInfoTags()` of exec the processor. Together they separate the family from other machines. Within the family, the graphics chip on the board is the mark: only the Sam460ex has the Silicon Motion SM502.[^models]

| Board | Machine type | SM502 on the PCI bus |
|---|---|---|
| Sam440ep, Sam440ep-flex | 4 | no |
| Sam460ex | 7 | yes |
| Sam460cr, Sam460LE | not documented; the kernel file is the same | no |

The update packages have one Kickstart folder for the Sam460, which serves the ex, the cr and the AmigaOne 500; nothing separate was found for the LE. What the cr and LE report as their machine name is not documented.[^faq]

A driver for the Sam440ep finds its disk and USB controllers by PCI numbers; on the Sam460ex the same functions lie at fixed addresses on a bus inside the SoC, the AHB. So a driver for one board does not find the hardware of the other.

### Example: Which Sam460 Is This?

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
| SM502, card in any slot | `FindDeviceTags()` of expansion.library, see [PCI Drivers](pci_drivers.md) | assume device 6, bus 0 or a fixed address |
| disk at the SATA port | open `sam460sata.device` | assume that the port is active |
| disk at a SATA card | open the device of the card's driver | hard-code one device name: it depends on J16 |
| SD card | as any USB disk, through DOS | look for an SD controller |
| chip on the I²C bus | `i2c.resource` | drive the controller yourself |
| firmware variables | `nonvolatile.library` | write to the EEPROM |
| an on-chip block without a driver | check machine type and CPU model; no documented call maps an address above 4 GiB, see [pitfall 2](#2-a-32-bit-address-from-a-linux-source) | read a 32-bit address from the firmware's map |
| an interrupt controller or another DCR | supervisor code only | try `mfdcr` in user mode: it is privileged |

---

## Which Driver Serves Which Block

"Kickstart" means loaded by the boot loader with the kernel; "disk" means loaded later. Versions are those of the emulated system with Final Edition Update 2 and its hotfix, unless a package is named. "None known" means that no file of the examined packages names the block and no message about it appears in the log of the emulated system. The modules were **not disassembled** for this article, so a block may have a user that the tables do not show.[^drivers]

### Inside the SoC

| Block | AmigaOS component | Remarks |
|---|---|---|
| Interrupt controllers | kernel | four in [a cascade](../01_hardware/sam460ex/sam460ex.md#interrupts-four-controllers-in-a-cascade) |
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

AmigaOS follows the choice that the firmware made between the SATA port and the x1 slot. The driver for the on-chip SATA, `sam460sata.device`, looks at the mode first. On the emulated board, where the firmware had chosen the slot, it printed `not in SATA mode` and ended without starting a unit.[^share]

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

## Addresses under AmigaOS

A physical address of this chip has 36 bits, written here as `0xC_8000_0000`; the first digit selects one of sixteen slices of 4 GiB. A program sees only 32-bit effective addresses, for which firmware and kernel create the translations. The physical addresses and the firmware's view are in the [address map](../01_hardware/sam460ex/sam460ex.md#address-map) of the board.[^map]

**What AmigaOS keeps.** On the emulated board the kernel mapped the registers of the PCI devices at 0x80000000 and above, to physical `0xC_8000_0000`, as the firmware had left them: 64 MiB for the frame buffer of the graphics chip at 0x84000000 and 2 MiB for its registers at 0x88000000. A page of registers on the OPB, the on-chip bus of the serial ports, I²C and GPIO, was mapped at 0xEF600000, and `onchipmem.resource` mapped the 64 KiB of on-chip memory at 0xE0040000, which is not where the firmware has it. The kernel's own heap begins at 0xF0000000, so the firmware's addresses for flash and FPGA are not valid under AmigaOS. Where AmigaOS maps the FPGA, the USB and SATA registers and PCI Express was not examined.

---

## Interrupt Numbers under AmigaOS

The chip has four interrupt controllers (UIC, Universal Interrupt Controller) with 32 inputs each; [the cascade](../01_hardware/sam460ex/sam460ex.md#interrupts-four-controllers-in-a-cascade) is described with the board.[^irq]

The firmware writes an interrupt number into the configuration space of each PCI device, as 32 times the controller plus the input: 32 for a card in the PCI slot, 116 for the SM502. On the emulated board the driver of a SATA card in the PCI slot then installed its handler on interrupt 48, which is 32 plus 16. The X5000 kernel also places hardware interrupts after 16 numbers of its own; see [Interrupts and Timers](../01_hardware/x5000/interrupts_and_timers.md). That the Sam460 kernel uses the same rule for all inputs is our reading of this one number. A driver never needs the rule: it asks `MapInterrupt()`.

For a card behind a PCI Express port the sources disagree about the input: the firmware writes the number of the general interrupt of the port, Linux uses the four inputs of the card's lines. Which one AmigaOS uses was not examined.

---

## Time Base and Time Slice

On the emulated board the firmware reports the core at 1150 MHz; what a physical board reports [is not documented here](../01_hardware/sam460ex/sam460ex.md#clocks). Two things follow for a program. The time base of this core counts at the core clock, **1150 MHz on that board and not a fixed fraction of a bus clock**, so it differs between a 1.0 GHz and a 1.15 GHz board; use the value from `GCIT_TimeBaseSpeed`. And the kernel's time slice is a constant number of ticks, which makes it 29 ms at 1150 MHz instead of the usual 50 ms; see [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md#the-quantum-is-50-ms).[^clocks]

---

## Best Practices

1. Check `MACHINETYPE_SAM460` and `CPUTYPE_PPC460EX` before you use any address or register number of this board.
2. Find the SM502 by its PCI numbers and test whether it is enabled; on a board with a Radeon card the firmware has switched it off.
3. Take every interrupt number from `MapInterrupt()`. Firmware and Linux use different inputs behind PCI Express.
4. Share your interrupt handler: all lines of the PCI slot arrive on one input.
5. Do not derive time from a constant; read `GCIT_TimeBaseSpeed`.
6. State in your documentation which setting of J16 your hardware or software needs.
7. Test on a board. The emulator has no on-chip SATA, an empty FPGA and other firmware.

---

## Pitfalls

### 1. The Disk That Disappears with a New Card

A user adds a card to the x1 slot, opens J16 as the manual says, and the system no longer starts: the disk at J15 is gone, because [port and slot share one transceiver](../01_hardware/sam460ex/sam460ex.md#slots-and-ports-that-exclude-each-other). In the reverse case a card in the x1 slot is not found while J16 is closed. Software can only report it. `sam460sata.device` says `not in SATA mode` on the serial port and starts nothing.

### 2. A 32-Bit Address from a Linux Source

```c fragment
/* Wrong: excerpt. 0xEF600300 is an effective address of the firmware,
   and the 36-bit physical address is 0x4_EF60_0300. */
volatile uint8 *uart0 = (volatile uint8 *)0xEF600300;
```

Linux device trees, the data sheet and U-Boot each write addresses of this chip in another form: with a leading cell of 4, as 36 bits, or as the firmware's 32-bit view. None of them is an address that an AmigaOS program may use without a mapping. For the OPB devices the kernel happens to keep the firmware's view, which makes such code work until it runs on something else. Use the driver. Where there is none, the documentation does not help: `MapMemory()` of exec takes a 32-bit physical address, which cannot name a device above 4 GiB. On the X5000 a program is known that passes the upper bits in the attribute word; on this machine nobody is known to have tried it; see [Mapping Memory Yourself](../17_powerpc/caches_and_dma.md#mapping-memory-yourself-the-mmu-interface).

### 3. Expecting Both USB Host Controllers

The chip has an EHCI (Enhanced Host Controller Interface) controller for high speed and an OHCI (Open Host Controller Interface) controller for full and low speed. The notes of AmigaOS 4.1 Update 3 say that an error in the chip prevents both from working at once and that the EHCI driver therefore switches the OHCI driver off. What this means for a keyboard or mouse plugged directly into a port, without a hub, is not documented and was not tested here. Until Final Edition Update 1 the EHCI driver also ignored USB cards in the slots of machines with a built-in controller.[^usb]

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

All four interrupt lines of the PCI slot arrive on input 0 of UIC1. A handler on the interrupt of a card in the slot is therefore called for every function of that card, and for every other device that shares the input. Test your device's status register first and return 0 when it has nothing pending, as [PCI Drivers](pci_drivers.md) shows.

---

## FAQ

**Does a Sam460cr need another AmigaOS?** No. One Kickstart folder serves the family; see [Telling the Models Apart](#telling-the-models-apart).

**Why does the SATA driver start no unit?** The transceiver serves the x1 slot. See [Pitfall 1](#1-the-disk-that-disappears-with-a-new-card).

**Can I test a driver in the emulator?** Its logic, yes. What the emulated board lacks is listed in [Pitfall 4](#4-the-emulated-board-is-not-the-board).

---

## Compared with the AmigaOne X5000

Both boards are built around a system-on-chip, and a driver for one does not run on the other. These are the differences that a driver author meets; the hardware is compared in [Sam460ex and AmigaOne X5000](../01_hardware/sam460ex/sam460ex.md#sam460ex-and-amigaone-x5000).[^x5000]

| | Sam460ex | AmigaOne X5000/20 |
|---|---|---|
| Control registers of the SoC | partly DCRs, reached by `mfdcr` and `mtdcr`; the rest in memory at `0x4_EF60_0000` | all in one memory window at 0xFE000000 |
| Interrupt controller | four UICs in a cascade | one MPIC |
| Ethernet driver | `ppc460ex_eth.device`, on the AmigaOS disc | `p50x0_eth.device`, from Enhancer Software |
| Boot program of AmigaOS | SLB in the boot blocks of the disk | `amigaboot` on the firmware card |
| Time base | 1150 MHz | 25 MHz |
| Address translation | 64 entries filled by the kernel from a hash table | two TLBs, software, flat table |

Both rows about translation and the boot program are explained in [MMU](../17_powerpc/mmu.md#sam440-and-sam460-a-hash-table-searched-by-software) and [Boot by Machine](../02_boot/boot_by_machine.md).

If you come from Linux:[^linux]

| Expectation | On the Sam460ex |
|---|---|
| A device tree describes the board | U-Boot adjusts a tree before it starts Linux; the nodes it changes have the names of the reference board's tree. AmigaOS uses none; its drivers carry the addresses |
| `lspci` shows the machine | a PCI scan shows the SM502 and the cards. SATA, USB and Ethernet of the SoC are not PCI devices |
| MSI interrupts | the chip supports them by its data sheet; whether AmigaOS uses them on this board was not examined |

---

## What Is Not Known about the Software

- **The FPGA**: what `fpga.resource` offers.
- **PCI Express interrupts under AmigaOS**: whether the kernel uses the number that the firmware writes or the inputs of the four lines.
- **AmigaOS mappings** of the FPGA, the AHB devices and PCI Express, and everything that only a disassembly of the Sam460 kernel and drivers would show.
- **The hand-over to AmigaOS**: what the second-stage loader and the `loader` file receive from U-Boot and what the kernel receives from the loader (registers, structures, the form of the module list). For the X5000 this is written down in [Kicklayout and Loader](../02_boot/kicklayout_and_loader.md); for the Sam boards it was not read. The emulated board started through a U-Boot built for the emulator, so the hand-over ran unseen. What stand-in loaders show about it is collected in [Boot by Machine](../02_boot/boot_by_machine.md#the-hand-over-machine-by-machine).
- **What must answer for the system to start**: no device was removed one by one. [What AmigaOS 4 Expects of the Hardware](../02_boot/what_the_system_needs.md#the-other-boards) collects what the emulated board lacks and still reaches the Workbench.
- **The audio path**: no sound was played. The log of the emulated board has the line `SM502: Card found`, whose author was not determined, and the emulator's SM501 model is described as a display part.
- **The machine name of the Sam460cr and Sam460LE**, and whether the Ethernet driver serves two units.

Open questions about the hardware are listed [with the board](../01_hardware/sam460ex/sam460ex.md#what-is-not-known).

---

## References

- ACube Systems, [*Sam460ex User Guide*, version 1.3](https://intuitionbase.com/sites/default/files/2024-08/Sam460ex_EndUserManual_v1.3.pdf), 8 December 2012; [*Sam460cr User Guide*, version 1.0](https://www.acube-systems.biz/download/Sam460cr_EndUserManual_v1.0.pdf), 22 October 2014; [*Sam440ep-flex User Guide*, version 0.2](https://intuitionbase.com/sites/default/files/2024-08/flex_manual_0.2.pdf)
- [U-Boot for the emulated Sam460ex, QEMU project](https://github.com/qemu/u-boot-sam460ex), based on ACube's version of April 2011: `board/ACube/Sam460ex/Sam460ex.c`, `board/ACube/Sam460ex/init.S`, `include/configs/Sam460ex.h`
- AMCC, [*PowerPC 460EX Embedded Processor*, Preliminary Data Sheet, revision 1.19](http://datasheet.octopart.com/PPC460EX-NUB800T-AMCC-datasheet-11553412.pdf), 17 June 2009; revision 1.20 of 23 October 2009 for the change log
- AppliedMicro, *PPC460EX/EXr/GT Embedded Processor User's Manual*, revision 1.22, 30 March 2012: chapter 11.3, "UIC Interrupt Assignments"; chapter 20.10, "PCI Express Internal Interrupts"; the pin function register `SDR0_PFC1`
- Linux: [`arch/powerpc/boot/dts/canyonlands.dts`](https://github.com/torvalds/linux/blob/master/arch/powerpc/boot/dts/canyonlands.dts), the device tree of Canyonlands, the reference board of the 460EX; [`sam440ep.dts`](https://github.com/torvalds/linux/blob/master/arch/powerpc/boot/dts/sam440ep.dts). The Linux source has no tree for the Sam460ex
- QEMU: [`hw/ppc/sam460ex.c`](https://github.com/qemu/qemu/blob/master/hw/ppc/sam460ex.c) and the [documentation of the machine](https://www.qemu.org/docs/master/system/ppc/amigang.html)
- Intuition Base, [Sam460 - PCIe pioneer](https://intuitionbase.com/articles/sam460-pcie-pioneer): variants, a lead for the audio link and the card reader
- Serial log of the emulated Sam460ex with the debug kernel 54.30; file lists of AmigaOS 4.1 Updates 3 to 5 and of Final Edition and its updates
- SDK 54.25: `expansion/expansion.h`, `expansion/pci.h`, `exec/exectags.h`

## See Also

- [Sam460ex](../01_hardware/sam460ex/sam460ex.md): the board, its buses, slots, interrupt wiring and address map
- [PCI Drivers](pci_drivers.md): finding a card and its interrupt
- [Drivers Across Machines](drivers_across_machines.md): what a driver must not assume
- [Driver Models](driver_models.md): which contract each device class uses
- [Boot by Machine](../02_boot/boot_by_machine.md#sam440-and-sam460-the-same-scheme-with-published-source): U-Boot, `boota` and the SLB
- [MMU](../17_powerpc/mmu.md#sam440-and-sam460-a-hash-table-searched-by-software): address translation on the Sam boards
- [Release Matrix](../16_updates/release_matrix.md): which package has which Sam460 file

[^share]: Data sheet, "PCI Express Controller" and "Serial ATA". Jumper and menu entry: user guide, note 1. The variable `serdes` and the two messages: `checkboard()` and `canyonlands_sata_init()` in `Sam460ex.c`; the default in `Sam460ex.h` is `serdes=sata2`. Driver message: log of the emulated board, `sam460sata.device` 53.22.
[^irq]: Inputs of all four controllers and of the sixteen external pins: user's manual of the 460EX, tables 11-1 to 11-4; the general interrupts of the PCI Express ports: its chapter 20.10.1. `canyonlands.dts` and `hw/ppc/sam460ex.c` of QEMU have the same cascade and the same inputs for the on-chip devices, with one exception: the tree gives input 6 of UIC1 to the external bus, the manual input 5, and input 6 to the NAND controller. Board pins: the comment "Sam460ex IRQ MAP" in `Sam460ex.c`. PCI slot: the same file ("all pci IRQ on external slot are connected to UIC1-0"). The numbers 32, 116, 96 and 102: `assign_pci_irq()`. The emulator connects its SM501 model to the input of the PCI slot, not to input 20 of UIC3. Registers and interrupt 48: log of the emulated board, kernel 54.30 and `sii3112ide.device` 53.22. The polarity values in the log differ from those that the firmware source writes, so the kernel set them; for the enable bits this was not examined. The two extra inputs, 3 of UIC1 and 11 of UIC3, are those that the firmware source marks for IRQ2 and IRQ12. They belong to neither pin, which looks like an error in the firmware.
[^map]: Physical addresses: data sheet, table 1, with its note that memory, level 2 cache and on-chip memory can be placed elsewhere. Effective addresses and translations of the firmware: `Sam460ex.h` and the table `tlbtab` in `init.S` of the U-Boot source; the PCI windows in `pci_master_init()`, those of PCI Express in `arch/powerpc/cpu/ppc4xx/4xx_pcie.c`. Memory controller: data sheet, page 16, "Up to 8GB in four external banks". Flash: `CONFIG_SYS_FLASH_SIZE` and `CONFIG_SYS_EBC_PB0CR` in `Sam460ex.h`; `hw/ppc/sam460ex.c` of QEMU, with the remark about 512 KiB. On-chip memory in the firmware: `CONFIG_SYS_OCM_BASE`. AmigaOS: the lines `InternalMapMemory` and `_mmu_RemapMemory` in the log of the emulated board; the start of the kernel heap from [Boot by Machine](../02_boot/boot_by_machine.md#what-the-kernel-does-differently). Byte order of the USB host: `CONFIG_SYS_OHCI_SWAP_REG_ACCESS` in `Sam460ex.h` and `ohci-le` in `canyonlands.dts`; of the FPGA: `in_be16()` in `Sam460ex.c`. Linux windows: the `ranges` of the PCI nodes in `canyonlands.dts`.
[^drivers]: Module names, versions and messages: serial log of the emulated Sam460ex. Files per package: [Release Matrix](../16_updates/release_matrix.md), [Drivers and Network History](../16_updates/drivers_network_history.md) and [AmigaOS 4.0 to Update 6](../16_updates/os40_to_update6.md). Level 2 cache set-up in Update 5: the last of these. `nonvolatile.library` needs `nvram.resource` or `bootsd.resource`: [OS 3 API Coverage](../15_references/os3_api_coverage.md). `serial.device`: [Driver Models](driver_models.md). Disk LED: pin table in `Sam460ex.h`. What the firmware does before AmigaOS: `last_stage_init()` in `Sam460ex.c`.
[^clocks]: Banner of U-Boot and the lines of `HAL_CalibrateTimer` and `HAL_GetDefaultQuantum` in the log of the emulated board; QEMU sets these frequencies as constants in `hw/ppc/sam460ex.c`. Limits: data sheet, table 19. Reference and serial clocks: `CONFIG_SYS_CLK_FREQ` and `CONFIG_SYS_EXT_SERIAL_CLOCK` in `Sam460ex.h`.
[^example]: Constants: `expansion/expansion.h`, `exec/exectags.h`, `expansion/pci.h`. Device numbers: list of PCI devices in the log of the emulated board; `pci_find_device(PCI_VENDOR_SM, PCI_DEVICE_SM501, 0)` in `assign_pci_irq()` of the firmware source. Driver message: the same log.
[^usb]: Notes of Update 3 and the change log of Final Edition Update 1, as cited in [AmigaOS 4.0 to Update 6](../16_updates/os40_to_update6.md) and [Final Edition and Update 1](../16_updates/final_edition_and_update1.md). The two controllers: data sheet, "Universal Serial Bus 2.0".
[^faq]: Cards and memory: user guide, notes 3, 5 and 6. Larger modes: [Update 3](../16_updates/update3.md). Boot from SD or USB: ACube's guide. AmigaOne 500 and the kernel folders: [Release Matrix](../16_updates/release_matrix.md) and [Cores Compared](../17_powerpc/cores_compared.md#which-kernel-for-which-core).
[^x5000]: X5000 column: [AmigaOne X5000](../01_hardware/x5000/amigaone_x5000.md), [Interrupts and Timers](../01_hardware/x5000/interrupts_and_timers.md) and [Boot by Machine](../02_boot/boot_by_machine.md#what-the-kernel-does-differently). PCI Express version: data sheet of the 460EX, page 15.
[^linux]: Device tree: `canyonlands.dts`; `ft_board_setup()` in `Sam460ex.c` changes the flash mapping in the tree and disables either the SATA node or the first PCI Express node before Linux starts. MSI: data sheet, "PCI Controller" and "PCI Express Controller". Size of the variable store: `CONFIG_ENV_SIZE` in `Sam460ex.h`.
[^models]: Machine types: `expansion/expansion.h`. Boards without the SM502: *Sam460cr User Guide* 1.0 and, for the LE, [Intuition Base](https://intuitionbase.com/articles/sam460-pcie-pioneer). Kernel files: [Cores Compared](../17_powerpc/cores_compared.md#which-kernel-for-which-core). Sam440ep: its device tree `sam440ep.dts` in Linux.
