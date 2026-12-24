[← Home](../README.md) · [Hardware](README.md)

# PCI Express on the X5000

> **Type**: concept
> **Applies to**: AmigaOS 4.1 Final Edition on the AmigaOne X5000 (P5020); measured with kernel 53.89 in the QEMU X5000 machine; one difference of 54.30 is marked

## Overview

One register of a graphics card has three addresses on an X5000, and a driver that uses the wrong one crashes. The driver of the Radeon sees its registers at 0x88000000. The CPU puts 0xC_08000000 on the on-chip bus, a 36-bit number that does not fit in a C pointer. The card itself answers to 0xE8000000, and this is the value in its own configuration space. On earlier AmigaOS 4 machines the first and the last number were the same, so a driver that mixed them up worked, for years. On the X5000 it does not [RE: x5000-emu, `docs/os4-pcie.md` §2].

The second surprise is where the work is done. AmigaOS does not configure PCI Express. The firmware trains the links, numbers the buses and assigns all addresses. The kernel reads what it finds, maps it, and offers it to drivers through the interfaces `pci` and `pci_device` of expansion.library [RE: x5000-emu, `docs/os4-pcie.md` §1, §6].

This article explains the path of an access and the scan at boot. [PCI drivers](../14_driver_development/pci_drivers.md) shows the code of a driver.

## The Three Address Spaces

```mermaid
flowchart LR
    DRV["Driver<br/>EA 0x88000E40"] --> MMU["Kernel page table"]
    MMU --> PA["Physical, 36 bits<br/>0xC_08000E40"]
    PA --> ATMU["PCIe controller 1<br/>outbound window"]
    ATMU --> BUS["PCIe bus<br/>0xE8000E40"]
    BUS --> BAR["BAR 2 of the card<br/>register 0x0E40"]
    CARD["Bus master in the card"] --> IN["Inbound window<br/>bus = physical"]
    IN --> RAM["Main memory"]
```

- The **effective address** (EA) is what a program uses. The kernel's page tables translate it.
- The **physical address** (PA) is what leaves the core. The P5020 has 36 physical address bits, and its windows for PCIe lie above 4 GiB.
- The **bus address** is what travels on PCI Express and is compared with a card's Base Address Registers (BARs). The controller's Address Translation and Mapping Unit (ATMU) converts between PA and bus address.

The layout on the X5000 [RE: x5000-emu, `docs/os4-pcie.md` §4, §5]:

| | Controller 1 (PEX1) | Controller 2 (PEX2) |
|---|---|---|
| Registers (EA) | 0xFE200000 | 0xFE201000 |
| Memory window, EA | 0x80000000 | 0xA0000000 |
| Memory window, PA | 0xC_00000000 | 0xC_20000000 |
| Memory window, bus | 0xE0000000 | 0xE0000000 |
| Memory window, size | 512 MiB | 512 MiB |
| I/O window, EA | 0xF8000000 | 0xF8010000 |

<img src="assets/pcie_address_spaces.svg" width="960" alt="The 512 MiB windows of both controllers in three address spaces: one after the other in effective and physical addresses, but with the same range 0xE0000000 to 0xFFFFFFFF on two separate buses; the Radeon registers at 0x88000000, 0xC_08000000 and 0xE8000000">

*Windows: the table above `[RE]`. Register window of a Radeon behind PEX1: emulated X5000, exec 53.89 `[Live]`.*

Note that both controllers use the *same* bus addresses. A bus address identifies a device only together with its controller. In the test machine a Radeon on PEX1 and a network card on PEX2 both had 0xE0000000 in a BAR, and the driver saw them at 0x80000000 and 0xA0000000 [Live].

The conversion for a memory BAR is therefore a subtraction and an addition per controller:

```text
EA = BAR - 0xE0000000 + EA of the controller's window
```

A driver never does this calculation. `GetResourceRange()` returns the result. The measured values for one card with exec 53.89 [Live]:

| BAR | Raw value in configuration space | `BaseAddress` | `Physical` | `Size` | `Flags` |
|---|---|---|---|---|---|
| 0 | 0xE0000008 | 0x80000000 | 0xE0000008 | 0x08000000 | memory, prefetchable |
| 1 | 0x00001001 | 0x00001000 | 0x00001001 | 0x100 | I/O |
| 2 | 0xE8000000 | 0x88000000 | 0xE8000000 | 0x10000 | memory |

With exec 53.89 the field called `Physical` holds the raw BAR, including its flag bits in the low nibble. It is a *bus* value and not a CPU physical address. The header comment, "Physical base address of the range", is misleading on this machine [SDK: `expansion/pci.h`]. Exec 54.30 changed this: `Physical` then contains the same value as `BaseAddress`, and the bus address can only be read from the configuration space [Live]. The kernels with 54.30 and 54.57 copy one field to the other [RE: 0x0100B208 and 0x0100B4E8]; see [Graphics Drivers](../06_graphics/graphics_drivers.md).

### The kernel cannot tell you the physical address

`GetPhysicalAddress()` of the MMU interface returned 0x00000000 for the EA 0x80000000 and 0x08000000 for 0x88000000 [Live]. The true addresses are 0xC_00000000 and 0xC_08000000. The function returns a 32-bit pointer, and the upper four bits are lost [Inferred: from the PA of the window]. Device windows are outside the range for which this call is useful. For RAM below 4 GiB it works. More RAM than that is possible only with the boot option `moremem`, see [Address Map](address_map.md#physical-addresses).

### What this means for large video memory

The CPU can reach at most 512 MiB of bus space on each controller, for all BARs of all cards behind it. A graphics card with several gigabytes of memory shows only an aperture of it, typically 256 MiB, through its BAR [Inferred]. Everything beyond that is reachable only by the card itself. This is why a modern driver moves data into place with the card's own engines, and why "the framebuffer is mapped" cannot be assumed for every bitmap in video memory. The size of a board's memory and the size of its BAR are two numbers.

## Configuration Space

PCI Express defines 4 KiB of configuration space for each function. The P5020 reaches it through two registers per controller: the address goes to `PEX_CONFIG_ADDR` and the data is read from `PEX_CONFIG_DATA`. AmigaOS builds the address the conventional way, with 8 bits for the offset. The extended space from 0x100, with Advanced Error Reporting and similar structures, is out of reach through this path [RE: x5000-emu, `docs/os4-pcie.md` §5]. The methods do not report the limit. The offset wraps: `ReadConfigLong(0x100)` returned the vendor and device ID from offset 0, and 0x13C returned the word at 0x3C [Live]. A write there would hit a standard register.

The device object hides the byte order. Configuration space is little-endian; `ReadConfigWord()` and `ReadConfigLong()` return native values, and `SetEndian()` does not influence them [AutoDoc: `expansion.doc/SetEndian`].

## The Boot Scan

The kernel scans both controllers before most residents start. The debug kernel reports each step. An excerpt [Live]:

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

Details that matter to a driver author [RE: x5000-emu, `docs/os4-pcie.md` §6]:

- **Bus numbers are global.** The kernel gives each controller a base number, one more than the last bus with a device on the controller before it, and adds the local bus number. A card in a slot of PEX1 therefore changes the bus numbers of PEX2. "3:0.0" above is bus 1 of controller 2. The first entry of each controller, 0:0.0 and 2:0.0, is the root port inside the P5020.
- **An unassigned BAR stays unassigned.** If the firmware did not give a BAR an address, the kernel creates a range but maps nothing. A device that the firmware missed is visible and unusable.
- **64-bit BARs are treated as 32-bit.** The upper half is skipped. This is safe because the firmware's window ends below 4 GiB on the bus.
- **The mapping attributes depend on the BAR.** Prefetchable memory got the MMU attributes 0x86, other memory 0x8E [Live]. In the terms of `exec/memory.h` both are cache-inhibited and coherent, readable and writable for user code, and the second is also guarded [SDK: `exec/memory.h`]. Guarded means that the CPU does not access the page speculatively. The CPU may merge or reorder accesses to the first kind, which is right for a framebuffer and wrong for registers.
- **The scan is not repeated.** Hot-plugging of PCIe cards is not supported by it.

User code can access device memory directly: the mapping is not restricted to supervisor mode. That makes a user-mode hardware test possible, and it makes a wild pointer into 0x80000000 write to the screen.

## Interrupts

PCI Express has no interrupt wires. A device sends an "assert INTA" message, and the root port turns it into a level on an input of the P5020's Multicore Programmable Interrupt Controller (MPIC). Three number spaces follow:

| Number | Example, PEX1 | Example, PEX2 | Used by |
|---|---|---|---|
| Pin | INTA = 1 | INTA = 1 | the card |
| MPIC index for INTA to INTD | 40, 1, 2, 3 | 41, 5, 6, 7 | kernel; written into `PCI_INTERRUPT_LINE` |
| Virtual interrupt | 56, 17, 18, 19 | 57, 21, 22, 23 | `AddIntServer()` |

The virtual number is the MPIC index plus 16; the numbers 0 to 15 are reserved for the classic Amiga interrupts such as the vertical blank [AutoDoc: `exec.doc/AddIntServer`] [Live]. `MapInterrupt()` does the addition, so a driver should not do it by hand.

**Sharing must work.** An RTL8139 and an ES1370 at 3:0.0 and 3:1.0 both reported interrupt line 41 and virtual interrupt 57 [Live]. This topology exists only in the emulator: on a real board the bus behind a root port holds one device, number 0, and cards share a line when a switch or bridge brings several of them to one controller [Inferred: x5000-emu, `docs/os4-pcie.md` §7.4]. Level interrupts can be shared safely as long as each server looks at its own card first and lets the others run when the card is innocent.

**The classic rotation is applied only partly.** On conventional PCI the pins rotate with the device number, so that device 1 uses another line than device 0. The kernel applies this rotation only to devices on a global bus number above 4, and it takes the bridge's device number into account only for bridges that sit on bus 4 itself [RE: x5000-emu, `docs/os4-pcie.md` §6.7, §7.3]. This is the kernel's knowledge about the X5000 board, coded as a constant.

**Message Signaled Interrupts (MSI)** are an alternative in which the device writes a value to memory. The SDK defines the capability structure in `expansion/pci.h`, but the API has no function to allocate a vector. Whether any AmigaOS 4 driver for the X5000 uses MSI is not documented; not tested here.

## I/O Space

A few old cards have registers only in I/O space. The CPU has no I/O instructions; each controller maps 64 KiB of I/O space at an EA. The device object knows the right window, so `InLong()` takes the port number.

Ports are per controller as well. The Radeon on PEX1 and the RTL8139 on PEX2 both had an I/O range at port 0x1000 [Live]. The number 0x1000 passed to the wrong device object silently reaches the other card. An I/O `BaseAddress` is therefore a port number, never a pointer.

## Direct Memory Access

In the other direction a card reads and writes main memory with bus addresses. The firmware sets the inbound windows so that a bus address equals the physical address [RE: x5000-emu, `docs/os4-pcie.md` §8]. The P5020 does contain an IOMMU, the Peripheral Access Management Unit (PAMU), which can restrict what a bus master reaches [Manual: P5020 data sheet, block diagram]. The Linux device tree names it as the IOMMU of the PCIe controllers [Web: `p5020si-post.dtsi`]. No function in the exec or expansion autodocs mentions it, and whether firmware or kernel programs it on the board is not documented; not tested here. The emulator has none. Write a driver as if nothing protects you: a wrong address in a descriptor then corrupts memory without a trace.

Physical is not effective. The buffer at EA 0x52EFB000 in a test was at 0x2177C000 on the bus [Live]. `IExec->StartDMA()` and `IExec->GetDMAList()` do the conversion and flush the caches. [Memory](../03_exec/memory.md) describes why a buffer can move, and the [driver guide](../14_driver_development/pci_drivers.md) shows the sequence.

The kernel clears one attribute register of an inbound window (`PIWAR3`) during start-up. Which window of the real firmware this disables, and why, is not known [RE: x5000-emu, `docs/os4-pcie.md` §14].

## Byte Order at Each Border

PCI is little-endian and the CPU runs big-endian. There is no hardware that swaps in general, because the right swap depends on the size of the item. The rule is that **bytes keep their addresses**, so a 32-bit value arrives reversed.

One register of the RTL8139 (TxConfig, value 0x74860000) read in four ways [Live]:

| Access | Result |
|---|---|
| Plain C load from the mapped window | 0x00008674 |
| `lwbrx` (load word byte-reversed) | 0x74860000 |
| `InLong()` with the default mode | 0x74860000 |
| `InLong()` after `SetEndian(PCI_MODE_REVERSE_ENDIAN)` | 0x00008674 |

The register starts at offset +0 with its least significant byte, 0x00. The plain load puts that byte into the most significant place of the CPU register; `lwbrx` turns the four lanes round:

<img src="assets/pci_byte_lanes.svg" width="920" alt="The bytes 00 00 86 74 at offsets 0 to 3: a plain load carries them straight into the register and gives 0x00008674, lwbrx crosses the four lanes and gives 0x74860000">

*Values: TxConfig of the RTL8139, emulated X5000 `[Live]`.*

Who has to swap depends on the border:

| Border | Who swaps |
|---|---|
| Configuration space | the device object, always |
| I/O space | the device object, unless `SetEndian()` changed it |
| Mapped registers | the driver, with `lwbrx`, `stwbrx`, `lhbrx`, `sthbrx` |
| Pixels in a framebuffer | nobody; the pixel format names the byte order |
| Descriptors in main memory | the driver writes little-endian values |
| Payload (sectors, packets) | nobody; it is a string of bytes |

Some cards can swap in their own aperture. The Radeon driver sets such a bit for its register window [RE: x5000-emu, `docs/radeon.md` §3], so plain loads work there. That is a property of the card and its driver, and no rule for others.

## Listing the Bus

This program prints the same facts as the boot scan, with a normal kernel too. It takes no lock, which is allowed for a scanner that only reads configuration space [AutoDoc: `expansion.doc/Lock`].

```c
#include <expansion/pci.h>
#include <proto/exec.h>
#include <proto/expansion.h>
#include <stdio.h>

static void show(struct PCIDevice *dev)
{
    uint8 bus, slot, function, bar;

    dev->GetAddress(&bus, &slot, &function);
    printf("%u:%u.%u  %04X:%04X  class %04X  virtual IRQ ",
           bus, slot, function,
           dev->ReadConfigWord(PCI_VENDOR_ID),
           dev->ReadConfigWord(PCI_DEVICE_ID),
           dev->ReadConfigWord(PCI_CLASS_DEVICE));
    if (dev->ReadConfigByte(PCI_INTERRUPT_PIN) != 0)
        printf("%lu\n", dev->MapInterrupt());
    else
        printf("none\n");

    if (dev->GetCapabilities() & PCI_CAP_BRIDGE)
        return;                           /* only two BARs, not sized */

    for (bar = 0; bar < 6; bar++)
    {
        struct PCIResourceRange *r = dev->GetResourceRange(bar);
        if (r == NULL)
            continue;
        if (r->Flags & PCI_RANGE_MEMORY)
            printf("    BAR%u memory  EA 0x%08lX  bus 0x%08lX  size 0x%lX%s\n",
                   bar, r->BaseAddress, r->Physical & ~0xFUL, r->Size,
                   (r->Flags & PCI_RANGE_PREFETCH) ? "  prefetchable" : "");
        else
            printf("    BAR%u I/O     port 0x%04lX  size 0x%lX\n",
                   bar, r->BaseAddress, r->Size);
        dev->FreeResourceRange(r);
    }
}

int main(void)
{
    struct Library *ExpansionBase = IExec->OpenLibrary("expansion.library", 53);
    struct PCIIFace *IPCI = (struct PCIIFace *)
        IExec->GetInterface(ExpansionBase, "pci", 1, NULL);

    if (IPCI != NULL)
    {
        struct PCIDevice *dev;
        uint32 i;

        for (i = 0; (dev = IPCI->FindDeviceTags(FDT_VendorID, PCI_ANY_ID,
                 FDT_DeviceID, PCI_ANY_ID, FDT_Index, i, TAG_DONE)) != NULL; i++)
        {
            show(dev);
            IPCI->FreeDevice(dev);
        }
    }
    IExec->DropInterface((struct Interface *)IPCI);
    IExec->CloseLibrary(ExpansionBase);
    return 0;
}
```

Output on the emulated X5000 with a Radeon on PEX1 and two cards on PEX2, exec 53.89 [Live]. With 54.30 the column "bus" shows the EA, because it comes from `Physical`:

```text
0:0.0  1957:0421  class 0604  virtual IRQ none
1:0.0  1002:4966  class 0300  virtual IRQ 56
    BAR0 memory  EA 0x80000000  bus 0xE0000000  size 0x8000000  prefetchable
    BAR1 I/O     port 0x1000  size 0x100
    BAR2 memory  EA 0x88000000  bus 0xE8000000  size 0x10000
2:0.0  1957:0421  class 0604  virtual IRQ none
3:0.0  10EC:8139  class 0200  virtual IRQ 57
    BAR0 I/O     port 0x1000  size 0x100
    BAR1 memory  EA 0xA0000000  bus 0xE0000000  size 0x100
3:1.0  1274:5000  class 0401  virtual IRQ 57
    BAR0 I/O     port 0x1100  size 0x100
```

The two root ports have no interrupt pin. The bus numbers on a real board depend on its slot wiring and on any bridge chip, which were not checked here.

## When to Use Which Access

| Situation | Use | Do not use |
|---|---|---|
| Registers in a memory BAR | pointer from `BaseAddress`, byte-reversed loads, barriers | `Physical` |
| Card with memory and I/O BARs for the same registers | the memory BAR | the I/O BAR: every access is a method call |
| Address for a card's DMA descriptor | `GetDMAList()` | the C pointer, or `GetPhysicalAddress()` per buffer |
| Interrupt number | `MapInterrupt()` | `PCI_INTERRUPT_LINE` plus a constant |
| Hardware inside the P5020 | the address from the documentation | the PCI interface: on-chip units are not on this bus |

## Pitfalls

### Using `Physical` as a pointer

*Wrong*: `regs = (volatile uint32 *)range->Physical`. *Why*: on the X5000 with exec 53.89 it is the bus address, 0x60000000 above the EA. `ATIRadeon.chip` 53.29 has this defect and stops with a data storage exception at 0xE8000E40 on the X5000 memory layout [RE: x5000-emu, `docs/graphics-drivers.md`]. The emulated test machine runs a patched copy of this driver. On older machines, where the numbers agree, nobody noticed; on the emulated Pegasos II and Sam460ex every memory BAR held the address that the CPU uses [Live]. The documentation invites the mistake: the background section of the `pci` autodoc says to examine the `Physical` field for memory access [AutoDoc: `expansion.doc/-background-`]. The live system contradicts it. *Right*: `range->BaseAddress`.

### Reading registers while decoding is off

*Wrong*: relying on the command register that the firmware left. *Why*: another driver may have changed it. After `rtl8139.device` had been opened and closed, the card's command register was 0x0005: memory decoding off, and all mapped registers read as 0 [Live]. In the emulator this gives zeros; a real root port reports an unsupported request instead, with a result that was not tested here. *Right*: set `PCI_COMMAND_MEMORY`, `PCI_COMMAND_IO` and `PCI_COMMAND_MASTER` as needed after `Lock()`.

### Treating a write as done

*Wrong*: writing an interrupt acknowledge and returning. *Why*: writes to PCIe are posted. The CPU goes on while the write is still under way, and the level interrupt fires again. *Right*: read a register of the same card after the write; a read cannot overtake it.

### Comparing bus addresses of two cards

*Wrong*: keeping cards in a table with the BAR as key. *Why*: PEX1 and PEX2 use the same bus range. *Right*: use bus, device and function from `GetAddress()`, or `BaseAddress`.

### What Linux programmers get wrong

There is no `ioremap()`: the kernel has mapped every BAR at boot, and `GetResourceRange()` only tells where. There is also no `readl()` that swaps and orders. A dereferenced pointer is a big-endian access without a barrier.

## References

- SDK 54.25: `expansion/pci.h`, `interfaces/expansion.h`, `exec/memory.h`; `expansion.doc`, `exec.doc`
- NXP (Freescale), *P5020 QorIQ Integrated Processor* data sheet, block diagram: the PAMU [Manual]; no stable direct link, see [Sources](../15_references/sources.md)
- Linux, [p5020si-post.dtsi](https://github.com/torvalds/linux/blob/master/arch/powerpc/boot/dts/fsl/p5020si-post.dtsi): `fsl,iommu-parent` of the PCIe nodes [Web]
- x5000-emu, `docs/os4-pcie.md` §1 to §8, §14; `docs/graphics-drivers.md`; `docs/radeon.md` §3
- Live measurements: the program above, `GetMemoryAttrs()` and `GetPhysicalAddress()` in supervisor mode, boot log of the debug kernel, endian comparison on an RTL8139

## See Also

- [PCI drivers](../14_driver_development/pci_drivers.md): find, lock, map, interrupt and DMA in a working program
- [Driver models by device class](../14_driver_development/driver_models.md): which drivers use PCI
- [Firmware and AmigaBoot](../02_boot/firmware_and_amigaboot.md): what runs before the scan
- [Kernel cold start](../02_boot/kernel_coldstart.md): MMU set-up and the time of the scan
- [Memory](../03_exec/memory.md): physical and effective addresses of RAM
