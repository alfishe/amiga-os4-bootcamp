[← Home](../README.md) · [Driver Development](README.md)

# Programming the AmigaOne X1000 — Drivers, Finding a Device, What Is Not Documented

<!-- type: guide -->

> **Applies to**: AmigaOne X1000 with AmigaOS 4.1 Update 5 to Final Edition Update 3. Described from published sources: update archives, the SDK, Linux sources, the device tree of the firmware, boot logs of owners. Nothing here was checked on hardware or in an emulator of ours

## Overview

The AmigaOne X1000 is a desktop computer for AmigaOS 4 with a PA6T-1682M, a PowerPC processor that carries many devices on its own chip, and with the SB600, a south bridge from PC mainboards. This article is the software side of that machine: which AmigaOS driver serves each part, what is left without a driver, how a program finds a device, and which facts a driver author will miss. It is for people who write drivers, read boot logs, or want to know what they can expect from the machine. The machine itself, with its board, slots and address map, is described in [AmigaOne X1000](../01_hardware/x1000/amigaone_x1000.md).

The south bridge half looks like the PCI machines that AmigaOS already knew: its disk, USB and audio functions are PCI devices that a driver finds by vendor and device number. The blocks of the processor chip show themselves as PCI devices, too, on bus 0. An ordinary application needs nothing of this; it opens a device or a library.

The AmigaOS side of the hand-over from firmware to loader and kernel, and the addresses and interrupt numbers that AmigaOS uses on this board, are not described anywhere we know; [What Is Not Known](#what-is-not-known) lists the gaps. How the machine starts is in [Boot by Machine](../02_boot/boot_by_machine.md#amigaone-x1000-cfe-starts-the-same-file).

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
| Power button, power off | kernel; `acpi.resource` | see [Reset and Power Off](#reset-and-power-off-under-amigaos) |
| Graphics card | `PCIGraphics.card`, `RadeonHD.chip` | [Graphics Drivers](../06_graphics/graphics_drivers.md) |
| PCI cards of the first machines: RTL8139 network card, sound card | `rtl8139.device`; AHI driver of the card | |
| Xena | `xena.resource` (Kickstart), 53.1 in Update 6, 53.3 in FE Update 2 | an allocator, see [Xena](#xena-four-units-to-share) |
| Firmware variables | `nonvolatile.library`, by the documentation of the SATA driver, a text shared with the drivers of U-Boot machines | where the firmware keeps them: not documented |

### Ethernet: the Port Without a Driver

The RJ45 port on the back belongs to one of the four gigabit controllers of the PA6T, 00:14.3. Its PHY is reached through two GPIO pins of the chip (5 for the clock, 6 for the data of the management bus), and the controller moves its packets through the DMA controller 00:1a.0. Linux has a driver for all of this.

AmigaOS has none. The vendor's guide of December 2011 says that the drivers for Ethernet and audio "are currently in development" and tells the buyer to plug the cable into the PCI card, not into the board. The audio driver followed in May 2013. For Ethernet, a news site reported in March 2018 the statement of its developer that the driver was unfinished for, in the words of the report, "lack of time and relatively low priority". A forum post of April 2026 reports a new driver by another developer, with the log name `pa6t_eth`, working under FE Update 3 and failing on older systems because it needs version 54 of expansion.library. That is a single user report; the driver itself was not available for this article. Until you have checked it, plan with a network card.[^eth]

### Xena: Four Units to Share

Xena is an XMOS microcontroller on the board with its own slot; [Xena and Xorro](../01_hardware/x1000/amigaone_x1000.md#xena-and-xorro) describes its wiring. `xena.resource` does not drive anything. It hands out four units, so that two programs do not use the same wires:

| Unit | What the owner may use |
|---|---|
| `XR_XTAGPORT` (0) | JTAG port with reset and debug lines: loading and debugging programs |
| `XR_DATABUS` (1) | the local bus connection |
| `XR_INTERRUPT` (2) | the interrupt line to the main processor |
| `XR_LONELYBIT` (3) | the spare line to the board logic |

Programs for Xena are written on a PC with the tools of XMOS, which do not run on AmigaOS, and copied to the X1000 as `.xe` files.[^xena]

---

## What a Driver Must Know About the Buses

Two consequences for drivers follow from the [tree of the board](../01_hardware/x1000/amigaone_x1000.md#buses-and-slots). **A card in a PCI slot sits two bridges deep**, behind the root port 00:11.0 and the PCI bridge of the SB600. Its bus number is 6 in the logs seen here and may be another one with other cards, so a driver takes the device from expansion.library and never assumes a bus number; see [PCI Drivers](pci_drivers.md). And all PCI cards share the south bridge's single interrupt line to the processor with SATA, USB and audio.

Registers of PCI devices are little-endian, and that includes the SoC blocks of this board, which Linux reads with little-endian accessors. The processor is big-endian. [PCI Express](../01_hardware/x5000/pcie.md#byte-order-at-each-border) shows what that means for a driver.[^tree]

### Interrupt Numbers

The [table of interrupt inputs](../01_hardware/x1000/amigaone_x1000.md#interrupts-and-clocks) holds the numbers of the hardware and of Linux. The numbers that AmigaOS passes to `AddIntServer()` on this machine are not documented; a driver for a PCI device gets its number from `MapInterrupt()` and needs no table.

### Reset and Power Off Under AmigaOS

Linux resets the machine through a register of the processor chip and switches it off through the board logic, see [Reset and Power Off](../01_hardware/x1000/amigaone_x1000.md#reset-and-power-off). How the AmigaOS kernel does it was not examined. Two published facts exist. The kernels for this machine contain `acpi.resource`, whose `Shutdown()` function switches the machine off from supervisor mode. And since kernel 53.89 a short press of the power button is enough; before, the button had to be held for about four seconds, as the vendor's guide describes.[^power]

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

## Compared with the X5000 for a Driver

The two machines differ in what a program finds and how. The hardware is compared in [AmigaOne X1000](../01_hardware/x1000/amigaone_x1000.md#compared-with-the-x5000), the X5000 side is in [Programming the AmigaOne X5000](machine_x5000.md).[^x5000]

| | X1000 | X5000/20 |
|---|---|---|
| Vector unit | AltiVec-compatible | none |
| MMU | hash table with segment buffer | software-loaded TLB (Book E) |
| Ethernet | 1 port, no AmigaOS driver | port with a driver from [Enhancer Software](../16_updates/enhancer_software.md), which came in 2018 |
| How SoC blocks are found | PCI functions on bus 0 | fixed addresses from 0xFE000000 |
| Boot program | `amigaboot.of` | `amigaboot.ub` |
| DMA for graphics | `pasemi_dma.resource` | `fsldma.resource`, from FE Update 2 |
| Second core | idle | idle |

If you come from a PC or from Linux:

| Expectation | On the X1000 |
|---|---|
| SATA means AHCI | the firmware and AmigaOS use the IDE view of the same controller |
| ACPI describes the board | the firmware passes a device tree; `acpi.resource` of AmigaOS can do one thing, switch the machine off |
| A device tree means the tree is right | the tree of this firmware has errors that Linux corrects at boot; the firmware cannot be rebuilt, because its source is not available to the Linux developers |

---

## Best Practices

1. Ask for the machine type before you use anything of this article that is not a PCI card.
2. Find PCI devices, the south bridge functions included, through expansion.library.
3. Take interrupt numbers from `MapInterrupt()`; the table of the board article holds the numbers of the hardware, not those of AmigaOS.
4. Convert every register of a PCI device from little-endian, the SoC blocks included.
5. Test for AltiVec with `GCIT_VectorUnit`, and keep a path without it for the X5000.
6. Open `pasemi_dma.resource` and `xena.resource` with `OpenResource()` and continue without them when the result is `NULL`.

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

### 3. Replacing the Kernel and Losing DMA

Up to FE Update 1 the DMA resource was a part of the kernel. From FE Update 2 on it is a separate file with a line of its own in the kicklayout, before graphics.library. Who copies a new kernel into an old installation by hand and keeps the old kicklayout gets a system without DMA copies, with no message. The reason is given in [Kernel and DOS History](../16_updates/kernel_dos_history.md#built-in-resources).

### 4. Linux Numbers in an AmigaOS Driver

Bus numbers, interrupt inputs and I/O addresses of this article and of the board article come from Linux logs and the firmware's tree. They describe the hardware. AmigaOS may number buses and interrupts in its own way, as it does on the X5000 ([PCI Express](../01_hardware/x5000/pcie.md)).

Mistakes with cards and connectors, a 3.3 V card in a PCI slot or a disk that the firmware does not see, are described under [Buses and Slots](../01_hardware/x1000/amigaone_x1000.md#which-card-fits-which-slot).

---

## FAQ

**Does it use the 64 bits?** No. AmigaOS is a 32-bit system on this machine, too. Only the kernel shows the 64-bit processor: it uses the MMU of the 64-bit kind and returns from exceptions with `rfid`; see [MMU](../17_powerpc/mmu.md).

**Can I use a swap partition?** In kernel 53.89 of FE Update 1 the modules of the pager are valid. From 54.30 on they are not, so a swap partition should have no effect; see [Virtual Memory and the Pager](../03_exec/virtual_memory_pager.md).

---

## What Is Not Known

- What `serial.device` calls unit 0 and unit 1, and whether the second header is usable from AmigaOS.
- Which AmigaOS component reads the clock, and whether any reads the EEPROM, the temperature sensor or the CompactFlash slot.
- Whether expansion.library lists the blocks of the PA6T as PCI devices.
- The effective address map and the interrupt numbers under AmigaOS.
- Three things a PCI driver depends on: whether the address that expansion.library reports for a card (`GetResourceRange()`, `BaseAddress`) equals the value in the card's base address register, as on the older PCI machines, or differs from it, as on the X5000; how a driver reaches PCI I/O space; and whether the physical addresses from `GetDMAList()` are bus addresses that can be written into a card unchanged. The physical map above puts PCI memory at the same numbers on both sides, which speaks for "equal", but that is the firmware's view and not a test. Write the driver the portable way that [PCI Drivers](pci_drivers.md) shows, and test on the machine before you promise support for it. [Drivers Across Machines](drivers_across_machines.md) sets these three questions beside the answers for the other machines and has a program that prints them on the machine it runs on.
- The hand-over to AmigaOS: what the firmware gives to the second-stage loader, and the loader to the kernel. See [Boot by Machine](../02_boot/boot_by_machine.md#amigaone-x1000-cfe-starts-the-same-file) for the path up to there, and [its table of hand-overs](../02_boot/boot_by_machine.md#the-hand-over-machine-by-machine) for what is known per machine.

Open questions about the board itself are in [AmigaOne X1000](../01_hardware/x1000/amigaone_x1000.md#what-is-not-known).

---

## References

- Linux kernel: [`arch/powerpc/platforms/pasemi/`](https://github.com/torvalds/linux/tree/master/arch/powerpc/platforms/pasemi) (`setup.c`, `pci.c`, `gpio_mdio.c`, `Kconfig`), [`pasemi_mac.c`](https://github.com/torvalds/linux/blob/master/drivers/net/ethernet/pasemi/pasemi_mac.c), [`patch_sigmatel.c`](https://github.com/torvalds/linux/blob/v6.6/sound/pci/hda/patch_sigmatel.c)
- Device tree of the firmware, read out under Linux: [linux-kernel, 2 July 2024](https://lkml.iu.edu/hypermail/linux/kernel/2407.0/03165.html); boot log and tree of a second machine: [linuxppc-dev, 9 July 2024](https://lists.ozlabs.org/pipermail/linuxppc-dev/2024-July/273933.html); the same tree as a file: [`nemo.dts`](https://github.com/chzigotzky/kernels/tree/main/dtb_src/X1000)
- A-EON Technology: [AmigaONE X1000 Quick Start Guide](https://intuitionbase.com/sites/default/files/2024-08/x1000_quickstartguide.pdf), December 2011
- AmigaOS wiki: [AmigaOne X1000](https://wiki.amigaos.net/wiki/AmigaOne_X1000), [Writing apps for Xena](https://wiki.amigaos.net/wiki/Writing_apps_for_Xena)
- [The PCI ID Repository](https://pci-ids.ucw.cz/): names of the devices of vendors 0x1959, 0x1002 and 0x1888
- SDK 54.25: `resources/xena.h`, `resources/pasemi_dma.h`, `resources/acpi.h`, `expansion/expansion.h`, `exec/exectags.h`; autodocs `xenares.doc`, `pasemi_dma.doc`, `acpires.doc`
- AmigaOS 4.1 Final Edition, `Documentation/IDE/sb600sata_dev.doc` and `sb600ide_dev.doc`

## See Also

- [AmigaOne X1000](../01_hardware/x1000/amigaone_x1000.md): the machine, its board, buses, address map and interrupt inputs
- [Programming the AmigaOne X5000](machine_x5000.md): the same view of the successor
- [PCI Drivers](pci_drivers.md) and [Drivers Across Machines](drivers_across_machines.md): how to write a driver that does not depend on the machine
- [PCI Express](../01_hardware/x5000/pcie.md): configuration space, byte order, interrupts of cards
- [Interrupts and Timers](../01_hardware/x5000/interrupts_and_timers.md): the same kind of interrupt controller on the X5000
- [Cores Compared](../17_powerpc/cores_compared.md): the PA6T core beside the others
- [Boot by Machine](../02_boot/boot_by_machine.md#amigaone-x1000-cfe-starts-the-same-file): CFE, `amigaboot.of`, the menu
- [Block Storage](../09_devices/block_storage.md): what lies above `sb600sata.device`

[^drivers]: Files and versions: [OS 4.0 to Update 6](../16_updates/os40_to_update6.md), [Drivers and Network History](../16_updates/drivers_network_history.md), [Kernel and DOS History](../16_updates/kernel_dos_history.md#built-in-resources) and [Final Edition Update 3](../16_updates/update3.md). MMU and vector unit: the articles linked in the table. `serial.device` for this machine: [History](../00_overview/history.md). Debug output and its speed: [Boot by Machine](../02_boot/boot_by_machine.md#amigaone-x1000-cfe-starts-the-same-file). DMA for graphics: [Graphics and GUI History](../16_updates/graphics_gui_history.md). Audio driver: [AHI Audio](../09_devices/ahi_audio.md) and a [user's report of May 2013](https://epsilonsworld.com/2013/05/hd-audio-driver-released-for-x1000.html). Graphics drivers and clock: [AmigaOS wiki](https://wiki.amigaos.net/wiki/AmigaOne_X1000) and Quick Start Guide, page 13. Firmware variables: `sb600sata_dev.doc`.
[^eth]: Wiring: nodes `ethernet@14,3` and `mdio@0` of the tree; Linux `pasemi_mac.c` and `gpio_mdio.c`. Vendor: Quick Start Guide, pages 6 and 12. Audio: see the previous footnote. The statement of 2018, as amiga-news.de summarizes a forum post in German: [amiga-news.de, 21 March 2018](https://amiga-news.de/en/news/AN-2018-03-00044-EN.html). The report of 2026: [Hyperion forum, "motherboard ethernet driver"](https://forum.hyperion-entertainment.com/viewtopic.php?p=54748).
[^xena]: Wires and units: `resources/xena.h` and `xenares.doc` of the SDK. Chip, cores, threads, clock, the share of the pins, voltages and tools: [AmigaOS wiki, Writing apps for Xena](https://wiki.amigaos.net/wiki/Writing_apps_for_Xena). JTAG adapter in the Xilinx PLD: a developer in the [Hyperion forum](https://forum.hyperion-entertainment.com/viewtopic.php?p=19248), February 2013. Connector, 64 lines and the first use: [Wikipedia](https://en.wikipedia.org/wiki/AmigaOne_X1000). That the resource contains no hardware access was seen in the file for the X5000: [AmigaOne X5000](../01_hardware/x5000/amigaone_x5000.md#unused-hardware).
[^tree]: Bus numbers, the link of the graphics card (`limited by 2.5 GT/s PCIe x8 link at 0000:00:10.0`) and SATA speed: boot log on linuxppc-dev. PHY address: node `ethernet-phy@0` of the tree. One tree shows an RTL8139 network card at 06:05.0 and a second PCI card at 06:06.0, the other tree and its log show the network card at 06:06.0, and the `show devices` output in the AmigaOS wiki lists an RTL8139 as well; that is why bus 6 is read as the two PCI slots. Byte order: `in_le32()` and `out_le32()` in `arch/powerpc/platforms/pasemi/pci.c`.
[^power]: `pas_restart()` and `pas_shutdown()` in Linux `arch/powerpc/platforms/pasemi/setup.c`. `acpires.doc` of the SDK; its presence in the kernels and the power button: [Kernel and DOS History](../16_updates/kernel_dos_history.md#built-in-resources). Four seconds: Quick Start Guide, page 13.
[^x5000]: X5000 column: [AmigaOne X5000](../01_hardware/x5000/amigaone_x5000.md), [Boot by Machine](../02_boot/boot_by_machine.md) and [Hardware Platforms](../00_overview/hardware_platforms.md). X1000 column: the sections above. The errors of the tree and the missing firmware source: a Linux developer for this board, quoted in the [mail of 2 July 2024](https://lkml.iu.edu/hypermail/linux/kernel/2407.0/03165.html); the corrections are in `arch/powerpc/kernel/prom_init.c`.
