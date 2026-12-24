[← Home](../README.md) · [Hardware](README.md)

# PCI Express on the X5000 — Address Spaces, Boot Scan, Interrupts, Byte Order

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 Final Edition on the AmigaOne X5000 (P5020), kernel 53.89; one difference of 54.30 is marked

## Overview

PCI Express (PCIe) is the bus that connects expansion cards to the processor: graphics, sound, network and disk controllers. Older PCI cards use the same programming model. Each card carries a small *configuration space* that says what it is and which address ranges it needs. This article explains how AmigaOS finds the cards of an AmigaOne X5000, at which addresses a driver reaches them, and how interrupts, DMA and byte order work on this machine.

It is the background for driver writers and for everybody who reads a boot log with a missing card. How to write the code of a driver, step by step, is in [PCI Drivers](../14_driver_development/pci_drivers.md).

AmigaOS does not configure PCI Express itself. The firmware trains the links, numbers the buses and assigns all addresses. The kernel reads what it finds, maps it, and offers it to drivers through the interfaces `pci` and `pci_device` of expansion.library. If a card does not show up, the place to look is therefore the firmware.[^scan]

The part that surprises driver writers is the addresses. One register of a graphics card has three of them on an X5000, and a driver that uses the wrong one crashes. The driver of the Radeon sees its registers at 0x88000000. The CPU puts 0xC_08000000 on the on-chip bus, a 36-bit number that does not fit in a C pointer. The card itself answers to 0xE8000000, and this is the value in its own configuration space. On earlier AmigaOS 4 machines the first and the last number were the same, so a driver that mixed them up worked, for years. On the X5000 it does not.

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

A program that lists all cards is [below](#example-listing-the-bus). The rest of this article explains what stands behind these calls.

---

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

Both controllers use the *same* bus addresses, so a bus address identifies a device only together with its controller. In the machine examined, a Radeon on PEX1 and a network card on PEX2 both had 0xE0000000 in a BAR, and the driver saw them at 0x80000000 and 0xA0000000.

The conversion for a memory BAR is therefore a subtraction and an addition per controller:

```text
EA = BAR - 0xE0000000 + EA of the controller's window
```

A driver never does this calculation, because `GetResourceRange()` returns the result. For the Radeon it looks like this:[^bars]

| BAR | Raw value in configuration space | `BaseAddress` | `Physical` | `Size` | `Flags` |
|---|---|---|---|---|---|
| 0 | 0xE0000008 | 0x80000000 | 0xE0000008 | 0x08000000 | memory, prefetchable |
| 1 | 0x00001001 | 0x00001000 | 0x00001001 | 0x100 | I/O |
| 2 | 0xE8000000 | 0x88000000 | 0xE8000000 | 0x10000 | memory |

Beware of the field called `Physical`. With exec 53.89 it holds the raw BAR, including its flag bits in the low nibble. That is a *bus* value and not a CPU physical address, whatever the header comment says ("Physical base address of the range"). Exec 54.30 changed this: `Physical` then contains the same value as `BaseAddress`, and the bus address can only be read from the configuration space. See [Graphics Drivers](../06_graphics/graphics_drivers.md).

### GetPhysicalAddress() Fails for Device Windows

`GetPhysicalAddress()` of the MMU interface returns 0x00000000 for the EA 0x80000000 and 0x08000000 for 0x88000000. The true addresses are 0xC_00000000 and 0xC_08000000. The function returns a 32-bit pointer, so the upper four bits are lost.[^physical] Do not use this call for device windows. For RAM below 4 GiB it works. The kernel uses RAM beyond 2 GiB only with the boot option `moremem`, see [Address Map](address_map.md#physical-addresses).

### Cards with Large Video Memory

The CPU can reach at most 512 MiB of bus space on each controller, for all BARs of all cards behind it. We expect that a graphics card with several gigabytes of memory shows only an aperture of it, typically 256 MiB, through its BAR. Everything beyond that is reachable only by the card itself. This is why a modern driver moves data into place with the card's own engines, and why "the framebuffer is mapped" cannot be assumed for every bitmap in video memory. The size of a board's memory and the size of its BAR are two numbers.

---

## Configuration Space

PCI Express defines 4 KiB of configuration space for each function. The P5020 reaches it through two registers per controller: the address goes to `PEX_CONFIG_ADDR`, at offset 0x000 of the controller's register block, and the data is read from `PEX_CONFIG_DATA` at offset 0x004. AmigaOS builds the address the conventional way, with 8 bits for the offset. The extended space from 0x100, with Advanced Error Reporting and similar structures, is out of reach through this path.

The methods do not report the limit. The offset wraps: `ReadConfigLong(0x100)` returns the vendor and device ID from offset 0, and 0x13C returns the word at 0x3C. A write there would hit a standard register.[^config]

The device object hides the byte order. Configuration space is little-endian; `ReadConfigWord()` and `ReadConfigLong()` return native values, and `SetEndian()` does not influence them.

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

PCI Express has no interrupt wires. A device sends an "assert INTA" message, and the root port turns it into a level on an input of the P5020's Multicore Programmable Interrupt Controller (MPIC). Three number spaces follow:

| Number | Example, PEX1 | Example, PEX2 | Used by |
|---|---|---|---|
| Pin | INTA = 1 | INTA = 1 | the card |
| MPIC index for INTA to INTD | 40, 1, 2, 3 | 41, 5, 6, 7 | kernel; written into `PCI_INTERRUPT_LINE` |
| Virtual interrupt | 56, 17, 18, 19 | 57, 21, 22, 23 | `AddIntServer()` |

The virtual number is the MPIC index plus 16; the numbers 0 to 15 are reserved for the classic Amiga interrupts such as the vertical blank. `MapInterrupt()` does the addition, so a driver should not do it by hand.[^irq]

### Shared Lines

**Sharing must work.** On the emulated board, an RTL8139 and an ES1370 at 3:0.0 and 3:1.0 both reported interrupt line 41 and virtual interrupt 57. This topology exists only in the emulator. On a real board the bus behind a root port holds one device, number 0, and cards should share a line when a switch or bridge brings several of them to one controller. Level interrupts can be shared safely as long as each server looks at its own card first and lets the others run when the card is innocent.

**The classic rotation is applied only partly.** On conventional PCI the pins rotate with the device number, so that device 1 uses another line than device 0. The kernel applies this rotation only to devices on a global bus number above 4, and it takes the bridge's device number into account only for bridges that sit on bus 4 itself. This is the kernel's knowledge about the X5000 board, coded as a constant.

### Message Signaled Interrupts

**Message Signaled Interrupts (MSI)** are an alternative in which the device writes a value to memory. The SDK defines the capability structure in `expansion/pci.h`, but the API has no function to allocate a vector. Whether any AmigaOS 4 driver for the X5000 uses MSI is not documented; not tested here.

For a new driver the consequence is simple: **use the INTx message and `MapInterrupt()`**, and leave the MSI capability of the card switched off. A card with MSI enabled stops sending INTx, and nothing in the public API would route its vector to your server.

---

## I/O Space

A few old cards have registers only in I/O space. The CPU has no I/O instructions; each controller maps 64 KiB of I/O space at an EA. The device object knows the right window, so `InLong()` takes the port number.

Ports are per controller as well. The Radeon on PEX1 and the RTL8139 on PEX2 both had an I/O range at port 0x1000. The number 0x1000 passed to the wrong device object silently reaches the other card. An I/O `BaseAddress` is therefore a port number, never a pointer.

---

## Direct Memory Access

In the other direction a card reads and writes main memory with bus addresses. The firmware sets the inbound windows so that a bus address equals the physical address. Physical is not effective, however: the buffer at EA 0x52EFB000 in a test was at 0x2177C000 on the bus. `IExec->StartDMA()` and `IExec->GetDMAList()` do the conversion and flush the caches. [Memory](../03_exec/memory.md) describes why a buffer can move, and the [driver guide](../14_driver_development/pci_drivers.md) shows the sequence.

Write a driver as if nothing protects you, because a wrong address in a descriptor can corrupt memory without a trace. The P5020 does contain an IOMMU, the Peripheral Access Management Unit (PAMU), which can restrict what a bus master reaches, and the Linux device tree names it as the IOMMU of the PCIe controllers. But no function in the exec or expansion autodocs mentions it, and whether firmware or kernel programs it on the board is not documented; not tested here. The emulator has none.[^pamu]

The kernel clears one attribute register of an inbound window (`PIWAR3`) during start-up. Which window of the real firmware this disables, and why, is not known.

### On the Other Machines

"Bus address equals physical address" is a statement about the firmware of the X5000 and its two PCI Express controllers. Nothing in the API promises it: `GetDMAList()` returns physical addresses and says nothing about buses.[^otherdma]

| Machine | May a card use the address from `GetDMAList()` as it is? |
|---|---|
| X5000 | yes |
| Sam460ex | not established: the windows from PCI and PCI Express into memory under AmigaOS were not examined |
| Pegasos II | not established: the state of the system controller after the firmware is not known |
| X1000 | not known |
| Classic with a PCI bus board | not known, including whether a card reaches main memory at all |

Three more points hold everywhere. `struct DMAEntry` carries 32 bits, and no call asks what a card can address, so a card with fewer address bits needs a check in its driver. A buffer may come in several pieces. And between `StartDMA()` and `EndDMA()` the caches are the driver's business on machines without coherent DMA. [Caches and DMA](../17_powerpc/caches_and_dma.md#what-the-calls-promise-on-every-machine) has the details, [Drivers Across Machines](../14_driver_development/drivers_across_machines.md) the whole comparison.

---

## Byte Order at Each Border

PCI is little-endian and the CPU runs big-endian. There is no hardware that swaps in general, because the right swap depends on the size of the item. The rule is that **bytes keep their addresses**, so a 32-bit value arrives reversed.

Here is one register of the RTL8139 (TxConfig, value 0x74860000), read in four ways:[^endian]

| Access | Result |
|---|---|
| Plain C load from the mapped window | 0x00008674 |
| `lwbrx` (load word byte-reversed) | 0x74860000 |
| `InLong()` with the default mode | 0x74860000 |
| `InLong()` after `SetEndian(PCI_MODE_REVERSE_ENDIAN)` | 0x00008674 |

The register starts at offset +0 with its least significant byte, 0x00. The plain load puts that byte into the most significant place of the CPU register; `lwbrx` turns the four lanes round:

<img src="assets/pci_byte_lanes.svg" width="920" alt="The bytes 00 00 86 74 at offsets 0 to 3: a plain load carries them straight into the register and gives 0x00008674, lwbrx crosses the four lanes and gives 0x74860000">

*The same four bytes, loaded straight and loaded crosswise.*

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

The two root ports have no interrupt pin. The bus numbers on a real board depend on its slot wiring and on any bridge chip, which were not checked here.

---

## When to Use Which Access

| Situation | Use | Do not use |
|---|---|---|
| Registers in a memory BAR | pointer from `BaseAddress`, byte-reversed loads, barriers | `Physical` |
| Card with memory and I/O BARs for the same registers | the memory BAR | the I/O BAR: every access is a method call |
| Address for a card's DMA descriptor | `GetDMAList()` | the C pointer, or `GetPhysicalAddress()` per buffer |
| Interrupt number | `MapInterrupt()` | `PCI_INTERRUPT_LINE` plus a constant |
| Hardware inside the P5020 | the fixed address of the unit, from the table in [Registers of the SoC (CCSR)](address_map.md#registers-of-the-soc-ccsr) | the PCI interface: on-chip units are not on this bus |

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

Do not rely on the command register that the firmware left, because another driver may have changed it. After `rtl8139.device` had been opened and closed, the card's command register was 0x0005: memory decoding off, and all mapped registers read as 0. That is what the emulator does; a real root port reports an unsupported request instead, with a result that was not tested here. Set the bits you need after `Lock()`:

```c fragment
uint16 cmd = dev->ReadConfigWord(PCI_COMMAND);
dev->WriteConfigWord(PCI_COMMAND,
                     cmd | PCI_COMMAND_MEMORY | PCI_COMMAND_MASTER);
```

Add `PCI_COMMAND_IO` if you use an I/O range. Restore the old value when the driver ends.

### 3. Treating a Write as Done

A server that writes an interrupt acknowledge and returns may be called again at once. Writes to PCIe are posted: the CPU goes on while the write is still under way, and the level interrupt fires again. Read a register of the same card after the write; a read cannot overtake it.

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

The table has no column for the X1000, because nothing about its addresses under AmigaOS was examined; [Drivers Across Machines](../14_driver_development/drivers_across_machines.md) lists every machine with what is known and what is not.

There is no `ioremap()`: the kernel has mapped every BAR at boot, and `GetResourceRange()` only tells where. There is also no `readl()` that swaps and orders. A dereferenced pointer is a big-endian access without a barrier.

---

## FAQ

**My card is not listed. What can I do?** AmigaOS shows what the firmware has enumerated. Look for the card in the [boot scan](#the-boot-scan) of the debug kernel; if it is missing there, try another slot, or look at the firmware.

**Does a card with more than 512 MiB of memory work?** The limit concerns the window through which the CPU looks, not the memory of the card, see [Cards with Large Video Memory](#cards-with-large-video-memory).

---

## References

- SDK 54.25: `expansion/pci.h`, `interfaces/expansion.h`, `exec/memory.h`; `expansion.doc`, `exec.doc`
- NXP (Freescale), *P5020 QorIQ Integrated Processor* data sheet, block diagram: the PAMU; no stable direct link, see [Sources](../15_references/sources.md)
- Linux, [p5020si-post.dtsi](https://github.com/torvalds/linux/blob/master/arch/powerpc/boot/dts/fsl/p5020si-post.dtsi): `fsl,iommu-parent` of the PCIe nodes
- x5000-emu, `docs/os4-pcie.md` §1 to §8, §14; `docs/graphics-drivers.md`; `docs/radeon.md` §3
- Live measurements: the program above, `GetMemoryAttrs()` and `GetPhysicalAddress()` in supervisor mode, boot log of the debug kernel, endian comparison on an RTL8139

## See Also

- [PCI drivers](../14_driver_development/pci_drivers.md): find, lock, map, interrupt and DMA in a working program
- [Driver models by device class](../14_driver_development/driver_models.md): which drivers use PCI
- [Drivers across machines](../14_driver_development/drivers_across_machines.md): what differs on the X1000, Sam460ex, Pegasos II and Classic machines
- [Interrupts and Timers of the X5000](interrupts_and_timers.md): the interrupt controller behind `MapInterrupt()`
- [Caches and DMA](../17_powerpc/caches_and_dma.md): what `StartDMA()` promises and does
- [Firmware and AmigaBoot](../02_boot/firmware_and_amigaboot.md): what runs before the scan
- [Kernel cold start](../02_boot/kernel_coldstart.md): MMU set-up and the time of the scan
- [Memory](../03_exec/memory.md): physical and effective addresses of RAM

[^scan]: The scan, the mapping and the interrupt numbers were read in the disassembly of the kernel; x5000-emu, `docs/os4-pcie.md` §1, §2 and §6. All addresses of cards come from the emulated X5000 with exec 53.89.
[^windows]: x5000-emu, `docs/os4-pcie.md` §4 and §5.
[^consttable]: x5000-emu, `docs/os4-pcie.md` §1, §3.2 and §4: the table of 48 bytes per controller in the data of kernel 53.89, and the offsets 0x000 and 0x004 of the two configuration registers. Not checked again in 54.30 and 54.57.
[^otherdma]: `exec.doc/StartDMA`, `exec.doc/GetDMAList`. The rows: [Sam460ex](sam460ex.md#what-is-not-known), [Pegasos II](pegasos2.md#what-is-not-known), [AmigaOne X1000](amigaone_x1000.md#what-is-not-known), [Hardware Access on a Classic Amiga](classic_hardware_access.md#unknown-or-not-tested).
[^bars]: Measured with exec 53.89 and 54.30 on the emulated X5000. In the kernels with 54.30 and 54.57, the code at 0x0100B208 and 0x0100B4E8 copies one field to the other. The comment is in `expansion/pci.h`.
[^physical]: Returned values measured with exec 53.89; that the upper bits are cut off is our conclusion from the address of the window.
[^config]: The construction of the address from x5000-emu, `docs/os4-pcie.md` §5, the wrap measured. For byte order see `expansion.doc/SetEndian`.
[^attributes]: Attributes read with `GetMemoryAttrs()`, their meaning from `exec/memory.h`. The rest of the scan: x5000-emu, `docs/os4-pcie.md` §6.
[^irq]: Reserved numbers from `exec.doc/AddIntServer`. The rotation was read in the kernel, x5000-emu, `docs/os4-pcie.md` §6.7 and §7.3. How a real board shares lines is a conclusion, §7.4.
[^pamu]: Inbound windows and `PIWAR3` from x5000-emu, `docs/os4-pcie.md` §8 and §14; the PAMU from the block diagram in the P5020 data sheet and from [p5020si-post.dtsi](https://github.com/torvalds/linux/blob/master/arch/powerpc/boot/dts/fsl/p5020si-post.dtsi).
[^endian]: Emulated X5000 with an RTL8139. The swap bit of the Radeon: x5000-emu, `docs/radeon.md` §3.
[^lock]: Permitted by `expansion.doc/Lock`.
[^defect]: The crash of `ATIRadeon.chip` is analyzed in x5000-emu, `docs/graphics-drivers.md`; the emulated machine runs a patched copy of this driver. The advice to use `Physical` is in `expansion.doc/-background-`.
[^compbus]: 3.x: `expansion.doc`, `libraries/configvars.h` and `hardware/intbits.h` of the [NDK 3.2](https://aminet.net/dev/misc/NDK3.2.lha), and the [Hardware Reference Manual](http://amigadev.elowar.com/read/ADCD_2.1/Hardware_Manual_guide/node0163.html) for the two interrupts. Linux: [`pci.rst`](https://github.com/torvalds/linux/blob/master/Documentation/PCI/pci.rst), [`msi-howto.rst`](https://github.com/torvalds/linux/blob/master/Documentation/PCI/msi-howto.rst), [`pci-common.c`](https://github.com/torvalds/linux/blob/master/arch/powerpc/kernel/pci-common.c), [`device-io.rst`](https://github.com/torvalds/linux/blob/master/Documentation/driver-api/device-io.rst), [`hotplug/Kconfig`](https://github.com/torvalds/linux/blob/master/drivers/pci/hotplug/Kconfig).
