[← Home](../README.md) · [Driver Development](README.md)

# PCI Access on the X5000 — Pointers, Ports, DMA Addresses, Byte Order in Code

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 Final Edition on the AmigaOne X5000 (P5020), kernel 53.89; one difference of 54.30 is marked

## Overview

A graphics, sound or network card in an AmigaOne X5000 is reached through PCI Express (PCIe), and a program that uses such a card needs addresses: one for its registers, others for the memory that the card reads and writes by itself (direct memory access, DMA). This guide says which call gives the right address on this machine, which numbers only look right, and where the bytes have to be swapped. It ends with a program that lists all cards.

It is for people who write or port a driver, or who want to look at a card from a small program. The hardware behind it, with the windows, the boot scan and the interrupt lines, is described in [PCI Express on the X5000](../01_hardware/x5000/pcie.md). How to write a whole driver, step by step, is in [PCI Drivers](pci_drivers.md).

The firmware configures the bus. The kernel reads what it finds, maps it, and offers it to drivers through the interfaces `pci` and `pci_device` of expansion.library.[^scan]

The part that surprises driver writers is the addresses. One register of a graphics card has three of them on an X5000, and a driver that uses the wrong one crashes. The driver of the Radeon sees its registers at 0x88000000, the effective address (EA). The CPU puts the physical address 0xC_08000000 on the on-chip bus, a 36-bit number that does not fit in a C pointer. The card itself answers to the bus address 0xE8000000, and this is the value in its own configuration space, in a Base Address Register (BAR). On earlier AmigaOS 4 machines the first and the last number were the same, so a driver that mixed them up worked, for years. On the X5000 it does not.

---

## Basic Use

A driver does not need to know the three addresses. It asks for the card and for the range, and gets a pointer that works:

```c fragment
/* IPCI is the interface "pci" of expansion.library */
struct PCIDevice *dev = IPCI->FindDeviceTags(FDT_VendorID, 0x10EC,
    FDT_DeviceID, 0x8139, FDT_Index, 0, TAG_DONE);
if (dev != NULL)
{
    struct PCIResourceRange *r = dev->GetResourceRange(1);     /* BAR 1 */
    if (r != NULL)
    {
        volatile uint8 *regs = (volatile uint8 *)r->BaseAddress;
        /* ... 16 and 32-bit registers are little-endian ... */
        dev->FreeResourceRange(r);
    }
    IPCI->FreeDevice(dev);
}
```

A program that lists all cards is [below](#example-listing-the-bus).

---

## When to Use Which Access

| Situation | Use | Do not use |
|---|---|---|
| Registers in a memory BAR | pointer from `BaseAddress`, byte-reversed loads, barriers | `Physical` |
| Card with memory and I/O BARs for the same registers | the memory BAR | the I/O BAR: every access is a method call |
| Address for a card's DMA descriptor | `GetDMAList()` | the C pointer, or `GetPhysicalAddress()` per buffer |
| Interrupt number | `MapInterrupt()` | `PCI_INTERRUPT_LINE` plus a constant |
| Hardware inside the P5020 | the fixed address of the unit, from the table in [Registers of the SoC (CCSR)](../01_hardware/x5000/address_map.md#registers-of-the-soc-ccsr) | the PCI interface: on-chip units are not on this bus |

---

## What the Resource Range Contains

A driver never converts a bus address itself, because `GetResourceRange()` returns the result. For a Radeon behind controller 1 it looks like this:[^bars]

| BAR | Raw value in configuration space | `BaseAddress` | `Physical` | `Size` | `Flags` |
|---|---|---|---|---|---|
| 0 | 0xE0000008 | 0x80000000 | 0xE0000008 | 0x08000000 | memory, prefetchable |
| 1 | 0x00001001 | 0x00001000 | 0x00001001 | 0x100 | I/O |
| 2 | 0xE8000000 | 0x88000000 | 0xE8000000 | 0x10000 | memory |

Beware of the field called `Physical`. With exec 53.89 it holds the raw BAR, including its flag bits in the low nibble. That is a *bus* value and not a CPU physical address, whatever the header comment says ("Physical base address of the range"). Exec 54.30 changed this: `Physical` then contains the same value as `BaseAddress`, and the bus address can only be read from the configuration space. See [Graphics Drivers](../06_graphics/graphics_drivers.md).

### GetPhysicalAddress() Fails for Device Windows

`GetPhysicalAddress()` of the MMU interface returns 0x00000000 for the EA 0x80000000 and 0x08000000 for 0x88000000. The true addresses are 0xC_00000000 and 0xC_08000000. The function returns a 32-bit pointer, so the upper four bits are lost.[^physical] Do not use this call for device windows. For RAM below 4 GiB it works. The kernel uses RAM beyond 2 GiB only with the boot option `moremem`, see [Address Map](../01_hardware/x5000/address_map.md#physical-addresses).

---

## Configuration Space

The device object hides the byte order. Configuration space is little-endian; `ReadConfigWord()` and `ReadConfigLong()` return native values, and `SetEndian()` does not influence them.

AmigaOS reaches only the first 256 bytes of the configuration space of a function. The extended space from 0x100, with Advanced Error Reporting and similar structures, [is out of reach](../01_hardware/x5000/pcie.md#configuration-space). The methods do not report the limit. The offset wraps: `ReadConfigLong(0x100)` returns the vendor and device ID from offset 0, and 0x13C returns the word at 0x3C. A write there would hit a standard register.[^config]

---

## I/O Ports

The CPU has no I/O instructions; each controller maps 64 KiB of I/O space at an EA. The device object knows the right window, so `InLong()` takes the port number.

Ports are per controller as well. The Radeon on PEX1 and the RTL8139 on PEX2 both had an I/O range at port 0x1000. The number 0x1000 passed to the wrong device object silently reaches the other card. An I/O `BaseAddress` is therefore a port number, never a pointer.

---

## The Interrupt of a Card

`MapInterrupt()` returns the number for `AddIntServer()`. That number is the index of the line at the interrupt controller plus 16; `MapInterrupt()` does the addition, so a driver should not do it by hand. The numbers of both controllers are in [PCI Express on the X5000](../01_hardware/x5000/pcie.md#interrupts).[^irq]

**Sharing must work.** Cards behind the same controller can have the same line. Level interrupts can be shared safely as long as each server looks at its own card first and lets the others run when the card is innocent. What else a server has to observe is in [Interrupts and Timing on the X5000](x5000_interrupts_and_timing.md#rules-for-a-server).

### Leave MSI Switched Off

With Message Signaled Interrupts (MSI) a device writes a value to memory instead of using a line. The SDK defines the capability structure in `expansion/pci.h`, but the API has no function to allocate a vector. The hardware is not the obstacle: the interrupt controller of the P5020 [has sources for MSI](../01_hardware/x5000/pcie.md#message-signaled-interrupts).

For a new driver the consequence is simple: **use the INTx message and `MapInterrupt()`**, and leave the MSI capability of the card switched off. A card with MSI enabled stops sending INTx, and nothing in the public API would route its vector to your server.

---

## Addresses for DMA

A card reads and writes main memory with bus addresses, and on the X5000 these equal the physical addresses. They do not equal your pointers: the buffer at EA 0x52EFB000 in a test was at 0x2177C000 on the bus. `IExec->StartDMA()` and `IExec->GetDMAList()` do the conversion and flush the caches. [Memory](../03_exec/memory.md) describes why a buffer can move, and the [driver guide](pci_drivers.md) shows the sequence.

Write a driver as if nothing protects you, because a wrong address in a descriptor can corrupt memory without a trace. The P5020 does contain an IOMMU, the [Peripheral Access Management Unit](../01_hardware/x5000/pcie.md#direct-memory-access), but no function in the exec or expansion autodocs mentions it.

### On the Other Machines

"Bus address equals physical address" is a statement about the firmware of the X5000 and its two PCI Express controllers. Nothing in the API promises it: `GetDMAList()` returns physical addresses and says nothing about buses.[^otherdma]

| Machine | May a card use the address from `GetDMAList()` as it is? |
|---|---|
| X5000 | yes |
| Sam460ex | not established: the windows from PCI and PCI Express into memory under AmigaOS were not examined |
| Pegasos II | not established: the state of the system controller after the firmware is not known |
| X1000 | not known |
| Classic with a PCI bus board | not known, including whether a card reaches main memory at all |

Three more points hold everywhere. `struct DMAEntry` carries 32 bits, and no call asks what a card can address, so a card with fewer address bits needs a check in its driver. A buffer may come in several pieces. And between `StartDMA()` and `EndDMA()` the caches are the driver's business on machines without coherent DMA. [Caches and DMA](../17_powerpc/caches_and_dma.md#what-the-calls-promise-on-every-machine) has the details, [Drivers Across Machines](drivers_across_machines.md) the whole comparison.

---

## Byte Order in Code

PCI is little-endian and the CPU runs big-endian. Bytes keep their addresses on the way, so a 32-bit value arrives reversed; [a picture of the byte lanes](../01_hardware/x5000/pcie.md#byte-order-at-each-border) shows it. Here is one register of the RTL8139 (TxConfig, value 0x74860000), read in four ways:[^endian]

| Access | Result |
|---|---|
| Plain C load from the mapped window | 0x00008674 |
| `lwbrx` (load word byte-reversed) | 0x74860000 |
| `InLong()` with the default mode | 0x74860000 |
| `InLong()` after `SetEndian(PCI_MODE_REVERSE_ENDIAN)` | 0x00008674 |

Who has to swap depends on the border:

| Border | Who swaps |
|---|---|
| Configuration space | the device object, always |
| I/O space | the device object, unless `SetEndian()` changed it |
| Mapped registers | the driver, with `lwbrx`, `stwbrx`, `lhbrx`, `sthbrx` |
| Pixels in a framebuffer | nobody; the pixel format names the byte order |
| Descriptors in main memory | the driver writes little-endian values |
| Payload (sectors, packets) | nobody; it is a string of bytes |

Some cards can swap in their own aperture. The Radeon driver sets such a bit for its register window, so plain loads work there. That is a property of the card and its driver, and no rule for others.

---

## Fixed Addresses: Rules for Drivers

The [address map](../01_hardware/x5000/address_map.md) of the X5000 is useful for reading logs. In a driver, four rules apply to its numbers:

- Take the address of a PCI card from `GetResourceRange()`. Constants such as 0x88000000 depend on the cards in the machine.
- Do not map the registers of the system-on-chip (SoC) yourself. The window at 0xFE000000 exists for all code.
- Do not compute a physical address from an effective one. The relation EA = PA holds only for Kickstart code and data.
- Check the machine before any use of 0xFE000000. The [table of registers](../01_hardware/x5000/address_map.md#registers-of-the-soc-ccsr) is wrong on every other AmigaOS 4 machine.

---

## Example: Listing the Bus

This program prints the same facts as the boot scan, with a normal kernel too. It takes no lock, which is allowed for a scanner that only reads configuration space.[^lock]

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
    if (ExpansionBase == NULL)
        return 20;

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

Output on the emulated X5000 with a Radeon on PEX1 and two cards on PEX2, exec 53.89. With 54.30 the column "bus" shows the EA, because it comes from `Physical`:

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

The two root ports have no interrupt pin, on the real chip neither. On a real board a switch and a PCI bridge add more buses, see [Buses and Slots](../01_hardware/x5000/amigaone_x5000.md#buses-and-slots).[^pin]

---

## Best Practices

1. Use the pointer from `GetResourceRange()`, field `BaseAddress`, and nothing else, for registers.
2. Identify a card by bus, device and function, or by its IDs, never by a BAR value.
3. Call `Lock()` before you touch the card, and set the bits of the command register yourself.
4. Read and write mapped registers with byte-reversed instructions and a barrier.
5. Read a register back after a write that must have arrived.
6. Get addresses for the card from `StartDMA()` and `GetDMAList()`.
7. Expect a shared interrupt line, and test your own card first.
8. Test the driver with cards behind both controllers.

---

## Pitfalls

### 1. Using `Physical` as a Pointer

```c fragment
regs = (volatile uint32 *)range->Physical;      /* wrong: a bus address */
regs = (volatile uint32 *)range->BaseAddress;   /* right */
```

The first line works on older machines, where the numbers agree; on the emulated Pegasos II and Sam460ex every memory BAR held the address that the CPU uses. On the X5000 with exec 53.89 the field is the bus address, 0x60000000 above the EA. `ATIRadeon.chip` 53.29 has this defect and stops with a data storage exception at 0xE8000E40 on the X5000 memory layout. The documentation invites the mistake: the background section of the `pci` autodoc says to examine the `Physical` field for memory access. The running system contradicts it.[^defect]

### 2. Reading Registers While Decoding Is Off

Do not rely on the command register that the firmware left, because another driver may have changed it. After `rtl8139.device` had been opened and closed, the card's command register was 0x0005: memory decoding off, and all mapped registers read as 0. That is what the emulator does. A real card answers such an access with an error, "unsupported request", which the PCIe controller of the P5020 records; what the program then reads was not tested here. Set the bits you need after `Lock()`:

```c fragment
uint16 cmd = dev->ReadConfigWord(PCI_COMMAND);
dev->WriteConfigWord(PCI_COMMAND,
                     cmd | PCI_COMMAND_MEMORY | PCI_COMMAND_MASTER);
```

Add `PCI_COMMAND_IO` if you use an I/O range. Restore the old value when the driver ends.

### 3. Treating a Write as Done

A server that writes an interrupt acknowledge and returns may be called again at once. Writes to PCIe are posted: the CPU goes on while the write is still under way, and the level interrupt fires again. Read a register of the same card after the write; a read cannot overtake it.[^posted]

### 4. Comparing Bus Addresses of Two Cards

A table of cards with the BAR as key breaks as soon as both controllers have a card, because PEX1 and PEX2 use the same bus range. Use bus, device and function from `GetAddress()`, or `BaseAddress`.

---

## Compared with Other Systems

| Task[^compbus] | X5000 with AmigaOS 4 | Pegasos II, Sam460ex | AmigaOS 3.x with Zorro | Linux |
|---|---|---|---|---|
| Who assigns addresses | firmware | firmware | expansion.library, by autoconfig | firmware, changed by the kernel if needed |
| Find a card | `FindDeviceTags()` | the same | `FindConfigDev()` | table of IDs, the kernel calls `probe()` |
| Address for the driver | `BaseAddress`, differs from the BAR | `BaseAddress`, equal to the BAR | `cd_BoardAddr` | `ioremap()` of the resource |
| Byte order of registers | little-endian, the driver swaps | the same | big-endian | `readl()` swaps |
| Interrupt | `MapInterrupt()`, `AddIntServer()` | the same | `INTB_PORTS` or `INTB_EXTER`, shared by all boards | `request_irq()`, MSI |
| Plug in at run time | no | no | no | with suitable hardware |

The table has no column for the X1000, because nothing about its addresses under AmigaOS was examined; [Drivers Across Machines](drivers_across_machines.md) lists every machine with what is known and what is not.

There is no `ioremap()`: the kernel has mapped every BAR at boot, and `GetResourceRange()` only tells where. There is also no `readl()` that swaps and orders. A dereferenced pointer is a big-endian access without a barrier.

---

## FAQ

**My card is not listed. What can I do?** AmigaOS shows what the firmware has enumerated. Look for the card in the [boot scan](../01_hardware/x5000/pcie.md#the-boot-scan) of the debug kernel; if it is missing there, try another slot, or look at the firmware.

**Does a card with more than 512 MiB of memory work?** The limit concerns the window through which the CPU looks, not the memory of the card, see [Cards with Large Video Memory](../01_hardware/x5000/pcie.md#cards-with-large-video-memory).

---

## References

- SDK 54.25: `expansion/pci.h`, `interfaces/expansion.h`, `exec/memory.h`; `expansion.doc`, `exec.doc`
- NXP, *QorIQ P5020 Reference Manual*, P5020RM, Rev. 5: chapter 18 (PCI Express); see [Sources](../15_references/sources.md)
- x5000-emu, `docs/os4-pcie.md` §1 to §8, §14; `docs/graphics-drivers.md`; `docs/radeon.md` §3
- Live measurements: the program above, `GetMemoryAttrs()` and `GetPhysicalAddress()` in supervisor mode, boot log of the debug kernel, endian comparison on an RTL8139

## See Also

- [PCI Express on the X5000](../01_hardware/x5000/pcie.md): controllers, address windows, boot scan, interrupt lines
- [Programming the AmigaOne X5000](machine_x5000.md): the devices that are not on this bus
- [PCI drivers](pci_drivers.md): find, lock, map, interrupt and DMA in a working program
- [Driver models by device class](driver_models.md): which drivers use PCI
- [Drivers across machines](drivers_across_machines.md): what differs on the X1000, Sam460ex, Pegasos II and Classic machines
- [Interrupts and Timing on the X5000](x5000_interrupts_and_timing.md): the way from a line to a server
- [Caches and DMA](../17_powerpc/caches_and_dma.md): what `StartDMA()` promises and does
- [Graphics Drivers](../06_graphics/graphics_drivers.md): the field `Physical` in the drivers of the system
- [Memory](../03_exec/memory.md): physical and effective addresses of RAM

[^scan]: The scan, the mapping and the interrupt numbers were read in the disassembly of the kernel; x5000-emu, `docs/os4-pcie.md` §1, §2 and §6. All addresses of cards come from the emulated X5000 with exec 53.89.
[^otherdma]: `exec.doc/StartDMA`, `exec.doc/GetDMAList`. The rows: [Sam460ex](machine_sam460ex.md#what-is-not-known-about-the-software), [Pegasos II](machine_pegasos2.md#what-is-not-known-about-the-software), [AmigaOne X1000](../01_hardware/x1000/amigaone_x1000.md#what-is-not-known), [Hardware Access on a Classic Amiga](machine_classic.md#unknown-or-not-tested).
[^bars]: Measured with exec 53.89 and 54.30 on the emulated X5000. In the kernels with 54.30 and 54.57, the code at 0x0100B208 and 0x0100B4E8 copies one field to the other. The comment is in `expansion/pci.h`.
[^physical]: Returned values measured with exec 53.89; that the upper bits are cut off is our conclusion from the address of the window.
[^config]: The construction of the address from x5000-emu, `docs/os4-pcie.md` §5, the wrap measured. For byte order see `expansion.doc/SetEndian`.
[^irq]: The interrupt numbers were read in the disassembly of the kernel; x5000-emu, `docs/os4-pcie.md` §1, §2 and §6. How a real board shares lines is a conclusion, §7.4.
[^endian]: Emulated X5000 with an RTL8139. The swap bit of the Radeon: x5000-emu, `docs/radeon.md` §3.
[^lock]: Permitted by `expansion.doc/Lock`.
[^pin]: Interrupt pin register of a root complex: P5020 manual, section 18.9.18.
[^posted]: Order of transactions in the PCIe controller: P5020 manual, section 18.12.1.4. The error in the pitfall before: table 18-16.
[^defect]: The crash of `ATIRadeon.chip` is analyzed in x5000-emu, `docs/graphics-drivers.md`; the emulated machine runs a patched copy of this driver. The advice to use `Physical` is in `expansion.doc/-background-`.
[^compbus]: 3.x: `expansion.doc`, `libraries/configvars.h` and `hardware/intbits.h` of the [NDK 3.2](https://aminet.net/dev/misc/NDK3.2.lha), and the [Hardware Reference Manual](http://amigadev.elowar.com/read/ADCD_2.1/Hardware_Manual_guide/node0163.html) for the two interrupts. Linux: [`pci.rst`](https://github.com/torvalds/linux/blob/master/Documentation/PCI/pci.rst), [`msi-howto.rst`](https://github.com/torvalds/linux/blob/master/Documentation/PCI/msi-howto.rst), [`pci-common.c`](https://github.com/torvalds/linux/blob/master/arch/powerpc/kernel/pci-common.c), [`device-io.rst`](https://github.com/torvalds/linux/blob/master/Documentation/driver-api/device-io.rst), [`hotplug/Kconfig`](https://github.com/torvalds/linux/blob/master/drivers/pci/hotplug/Kconfig).
