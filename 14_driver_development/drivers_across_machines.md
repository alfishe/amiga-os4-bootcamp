[← Home](../README.md) · [Driver Development](README.md)

# Drivers Across Machines — What a PCI Driver Must Not Assume, DMA Addresses, What Was Checked Where

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 Final Edition and its updates on the X5000, X1000, Sam460ex, Pegasos II and Classic Amigas with a PCI bus board. Each table says on which system a statement was checked; nothing here was checked on a physical board

## Overview

A driver for a PCI card is written once and is expected to run on every AmigaOS 4 machine that has a slot for the card. The calls are the same everywhere: `FindDeviceTags()`, `GetResourceRange()`, `MapInterrupt()`, `StartDMA()`. What stands behind them is not. On one machine the pointer to a register equals the value in the card's address register, on another it lies **0x60000000 lower**, or 0x40000000, depending on the slot. On one the cache line has 32 bytes, on another 64. On one a card has an interrupt line to itself, on another all PCI cards share one chain.

A driver that was tested on one machine carries that machine's answers without its author noticing, because each wrong assumption works there. This page puts the answers side by side, machine by machine, so that you can see which line of your driver is an assumption.

It also says how much of each answer anybody has verified. Most of this knowledge base was measured on an emulated X5000. For the Sam460ex and the Pegasos II there are emulated runs with fewer devices; for the X1000 and for Classic machines with PCI there is no run at all. A cell that says "not known" is a result too: it marks what you have to test on a board before you promise support for that machine.

The page ends with a program that prints these facts on the machine it runs on. You should have read [PCI Drivers](pci_drivers.md), which explains the calls, and you will want [PCI Express on the X5000](../01_hardware/x5000/pcie.md), [PCI Access on the X5000](x5000_pci_access.md) and [Caches and DMA](../17_powerpc/caches_and_dma.md) for the reasons behind the first two tables.

---

## The Rule That Makes the Tables Unnecessary

Take every machine-dependent value from the call that knows it, at run time:

| Value | Ask | Never |
|---|---|---|
| Pointer to registers | `GetResourceRange()`, field `BaseAddress` | the address register of the card, the field `Physical`, a constant |
| I/O port access | `InByte()`, `OutLong()` and their relatives of the device object | a pointer built from a port number |
| Interrupt number | `MapInterrupt()` | `PCI_INTERRUPT_LINE` plus a constant, a number from a Linux log |
| Address for the card's DMA | `StartDMA()`, `GetDMAList()` | your pointer, `GetPhysicalAddress()` |
| Number of pieces of a buffer | the result of `StartDMA()` | 1 |
| Cache line | `GetCPUInfoTags(GCIT_CacheLineSize, ...)` | 32 or 64 |
| Which card is mine | vendor and device ID, then bus, device and function from `GetAddress()` | a bus number, a slot number, the value of a BAR |
| Machine, when a workaround needs it | `GetMachineInfoTags(GMIT_Machine, ...)` | the processor type |

A driver that does this contains no line from the tables below. They are for the cases where a call cannot help: what the hardware does between two calls, what a card shares with its neighbors, and what nobody has tried yet.

---

## Addresses

| Machine | `BaseAddress` of a memory BAR | I/O ports | Configuration space above 0xFF | Memory that AmigaOS uses |
|---|---|---|---|---|
| X5000 | **not** the BAR: BAR minus 0xE0000000 plus the window of the controller, 0x80000000 or 0xA0000000. Two controllers use the same bus range | a port number per controller; the same number exists twice | not reachable; the offset wraps to the standard registers | 2 GB; more only with the kernel option `moremem` |
| Sam460ex | equal to the BAR | a 64 KiB window of the chip; under AmigaOS not examined | not examined | 2 GB at most on the board |
| Pegasos II | equal to the BAR | a port number per bus; both PCI buses have their own port 0x1000 | does not exist: conventional PCI has 256 bytes | the size of the modules; 2 GB at most by one forum report, no figure from the maker |
| X1000 | not known | not known | not known | 2 GB of up to 8 GB |
| Classic with Mediator, Prometheus or G-REX | not known. With the Mediator of the A1200 only a part of PCI space is visible at a time, and the kernel moves the window in an exception handler | not known | does not exist | see [The Sliding PCI Window](machine_classic.md#the-sliding-pci-window-of-the-mediator) |

*"Equal to the BAR" was read with exec 54.30 on the emulated Sam460ex and Pegasos II. On the same kernels the field `Physical` of the range equals `BaseAddress` on all three emulated machines; with exec 53.89 on the X5000 it held the BAR.*[^addr]

What follows for a driver:

- **A BAR is not a pointer.** Code that casts the address register works on a Sam460ex and a Pegasos II and stops with a data storage exception on an X5000.
- **Neither a bus address nor a port number identifies a card.** They repeat between the two controllers of the X5000 and between the two buses of the Pegasos II.
- **Stay below offset 0x100 in configuration space.** The methods report no error above it.
- **The slow machine is the one to worry about for register access.** On a Classic Amiga behind Zorro III every access is far away, and behind the Mediator 1200 an access to another region of PCI space costs an exception.

---

## DMA and Caches

| Machine | Address from `GetDMAList()`, written into the card as it is | Does the hardware keep DMA and caches consistent? | Cache line |
|---|---|---|---|
| X5000 | yes: the firmware makes bus and physical addresses equal | depends on the device; for PCI Express on two fields of the inbound window, which are off after a reset and switched on by the U-Boot source for this chip. The kernel flushes in any case | 64 |
| X1000 | not known | yes, by the maker of the chip; the kernel leaves out one flush accordingly | 64 |
| Sam460ex | not established | no: Linux treats the whole processor family as not coherent | 32 |
| Pegasos II | not established | no source; the kernel treats it like the AmigaOne with the Articia S bridge | 32 |
| AmigaOne XE, SE and Micro (Articia S) | not known | no; the Linux port had to use uncached memory for DMA | 32 |
| Classic with a PCI bus board | not known, including whether a card can reach main memory at all | no source | 32 |

*The second and third column repeat [Caches and DMA](../17_powerpc/caches_and_dma.md#memory-for-devices), where the sources are named; the first column is explained in [What the Calls Promise on Every Machine](../17_powerpc/caches_and_dma.md#what-the-calls-promise-on-every-machine).*[^dma]

What follows for a driver:

- **`StartDMA()` and `EndDMA()` are right everywhere**, and they are all a driver needs for a buffer that is handed over once per transfer. They flush what the machine requires.
- **Between the two calls nothing is done for you.** A descriptor ring that card and driver both write needs a flush per access on every machine except, perhaps, the X1000. Write the driver with the flush; see [the ring recipe](pci_drivers.md#step-6-prepare-memory-for-dma).
- **Align buffers to 64 bytes and make their size a multiple of 64.** That is right for both line sizes.
- **"Physical address equals bus address" is proved for one machine.** Nothing in the API promises it. On the other machines the first DMA test on a board decides, and it fails in a clear way: the card writes somewhere else, and the buffer stays as it was.
- **A card that addresses fewer than 32 bits** gets no help on any machine: no DMA mask, no allocation tag. The driver compares each address of the list with the limit of the card.

---

## Interrupts

| Machine | Controller | Who shares a line with a PCI card | Number that the driver sees |
|---|---|---|---|
| X5000 | one MPIC (Multicore Programmable Interrupt Controller) | cards behind the same controller when a bridge or switch joins them; in the emulator two cards behind one root port shared number 57 | MPIC source plus 16 |
| X1000 | OpenPIC in the processor chip; an 8259 pair in the south bridge | every card in a PCI slot shares the single line of the south bridge with SATA, USB and audio. PCI Express cards have four inputs of their own | not documented |
| Sam460ex | four controllers in a cascade | all four lines of the PCI slot arrive on one input. Behind PCI Express: not examined | in one emulated run, input plus 16 |
| Pegasos II | an 8259 pair, chained through the system controller | a card in slot 4 shares with the FireWire chip; in the emulator all four PCI lines were one interrupt | not documented |
| Classic with Mediator, Prometheus or Firestorm | the custom chips of the Amiga | all PCI cards and every other user of the `PORTS` chain | always 3 |

*MSI, the interrupt by message, has no function in the API of any machine. Use the line and `MapInterrupt()`.*[^irq]

What follows for a driver:

- **Every line is shared somewhere.** The server tests its own card first and returns 0 when the card has nothing pending. On a Classic machine it is called for every interrupt of every card.
- **A server is called for nothing even when it is alone**, because the kernels examined call all servers of a chain whatever one returns ([known defect K3](../13_diagnostics/known_defects.md#k3-interrupt-chains-do-not-stop)).
- **The number is not portable, not even its rule.** Only `MapInterrupt()` is.

---

## What an Emulator Cannot Tell You

A driver that works in an emulator has shown that its logic is right. These points it has not met, on any of the emulated machines used for this base:

| Point | Why the emulator hides it | Where it bites |
|---|---|---|
| A missing cache flush | emulated memory is always coherent | every board; stale or lost data, depending on timing |
| A flush of the wrong line size | no caches | X5000 and X1000 against the others |
| A register write that has not arrived yet | emulated writes are immediate | a level interrupt that fires twice on PCI Express |
| A buffer in several pieces | fresh systems hand out contiguous memory | a machine that has run for a day |
| A missing `eieio` or `sync` | instructions are executed in order | any real processor |
| Shared lines as they are on the board | the emulator has its own wiring | X1000, Sam460ex, Classic |
| Physical address against bus address | the emulated bridges pass addresses through | every machine except, by its firmware, the X5000 |
| Speed of the bus | none of the timings are real | Classic above all |

Which public QEMU machines exist, how to add a network or sound card to them, how to get the serial log and how to bring a new build into the guest is described in [A System to Test On](../12_toolchain/test_system.md#a-test-bench-for-drivers). Reloading a module without a restart is shown in each guide: [device](exec_device_skeleton.md), [AHI driver](audio_drivers.md), [USB function driver](usb_function_driver.md).

---

## Complete Example: The Facts of This Machine

The program prints, for the machine it runs on, the values that the tables compare: the machine and its cache line, for every PCI function the raw address register next to `BaseAddress` and `Physical`, the interrupt line register next to `MapInterrupt()`, and for one buffer the pointer next to what `GetDMAList()` returns. Run on a board that the tables call "not known", its output fills the row. It compiles; it was not run.

```c
#include <exec/exec.h>
#include <exec/exectags.h>
#include <expansion/expansion.h>
#include <expansion/pci.h>
#include <proto/exec.h>
#include <proto/expansion.h>
#include <stdio.h>

static void show_device(struct PCIDevice *dev)
{
    uint8 bus, slot, function, bar;

    dev->GetAddress(&bus, &slot, &function);
    printf("%u:%u.%u  %04X:%04X", bus, slot, function,
           dev->ReadConfigWord(PCI_VENDOR_ID), dev->ReadConfigWord(PCI_DEVICE_ID));
    if (dev->ReadConfigByte(PCI_INTERRUPT_PIN) != 0)
        printf("  line register %u, MapInterrupt() %lu",
               dev->ReadConfigByte(PCI_INTERRUPT_LINE),
               (unsigned long)dev->MapInterrupt());
    printf("\n");

    if (dev->GetCapabilities() & PCI_CAP_BRIDGE)
        return;                                   /* a bridge: no ranges to compare */

    for (bar = 0; bar < 6; bar++)
    {
        struct PCIResourceRange *r = dev->GetResourceRange(bar);
        uint32 raw;

        if (r == NULL)
            continue;
        raw = dev->ReadConfigLong(PCI_BASE_ADDRESS_0 + 4 * bar);
        printf("    BAR%u %s  register 0x%08lX  BaseAddress 0x%08lX  Physical 0x%08lX\n",
               bar, (r->Flags & PCI_RANGE_MEMORY) ? "memory" : "I/O   ",
               (unsigned long)raw, (unsigned long)r->BaseAddress,
               (unsigned long)r->Physical);
        dev->FreeResourceRange(r);
    }
}

static void show_dma(uint32 line)
{
    uint32 size = 4 * 4096, n, i;
    uint8 *buffer = IExec->AllocVecTags(size, AVT_Type, MEMF_SHARED,
        AVT_Alignment, line, AVT_ClearWithValue, 0, TAG_DONE);

    if (buffer == NULL)
        return;
    n = IExec->StartDMA(buffer, size, 0);
    if (n != 0)
    {
        struct DMAEntry *list = IExec->AllocSysObjectTags(ASOT_DMAENTRY,
            ASODMAE_NumEntries, n, TAG_DONE);
        if (list != NULL)
        {
            IExec->GetDMAList(buffer, size, 0, list);
            printf("buffer at %p, %lu piece(s)\n", buffer, (unsigned long)n);
            for (i = 0; i < n; i++)
                printf("    physical %p, %lu bytes\n", list[i].PhysicalAddress,
                       (unsigned long)list[i].BlockLength);
            IExec->FreeSysObject(ASOT_DMAENTRY, list);
        }
        IExec->EndDMA(buffer, size, DMAF_NoModify);   /* no device ran */
    }
    IExec->FreeVec(buffer);
}

int main(void)
{
    struct Library *base = IExec->OpenLibrary("expansion.library", 53);
    struct ExpansionIFace *iexp = NULL;
    struct PCIIFace *ipci = NULL;
    uint32 machine = 0, line = 0;
    CONST_STRPTR name = NULL, cpu = NULL;

    if (base == NULL)
        return 20;
    iexp = (struct ExpansionIFace *)IExec->GetInterface(base, "main", 1, NULL);
    ipci = (struct PCIIFace *)IExec->GetInterface(base, "pci", 1, NULL);

    if (iexp != NULL)
        iexp->GetMachineInfoTags(GMIT_Machine, &machine,
                                 GMIT_MachineString, &name, TAG_DONE);
    IExec->GetCPUInfoTags(GCIT_ModelString, &cpu,
                          GCIT_CacheLineSize, &line, TAG_DONE);
    printf("machine %lu (%s), CPU %s, cache line %lu bytes\n",
           (unsigned long)machine, name ? name : "?", cpu ? cpu : "?",
           (unsigned long)line);

    if (ipci != NULL)
    {
        struct PCIDevice *dev;
        uint32 i;

        for (i = 0; (dev = ipci->FindDeviceTags(FDT_VendorID, PCI_ANY_ID,
                 FDT_DeviceID, PCI_ANY_ID, FDT_Index, i, TAG_DONE)) != NULL; i++)
        {
            show_device(dev);
            ipci->FreeDevice(dev);
        }
    }
    else
        printf("no pci interface\n");

    if (line != 0)
        show_dma(line);

    if (ipci != NULL)
        IExec->DropInterface((struct Interface *)ipci);
    if (iexp != NULL)
        IExec->DropInterface((struct Interface *)iexp);
    IExec->CloseLibrary(base);
    return 0;
}
```

How to read the output:

| Line | Tells you |
|---|---|
| `register` and `BaseAddress` of a memory BAR agree, apart from the four flag bits at the bottom of the register | a BAR is a pointer on this machine; on the X5000 they differ |
| `Physical` equals `BaseAddress` | kernel 54.30 or newer, where the field no longer holds the bus address |
| `line register` against `MapInterrupt()` | the difference is the rule of this machine; on a Classic bus board the second value is 3 |
| two functions with the same `MapInterrupt()` | they share a chain |
| `physical` against the buffer pointer | they have nothing in common; that is why a card never gets a pointer |

The program cannot answer the question of the second table, whether a card may use the physical address as it is. Only a card that performs a transfer can: the loopback test of [PCI Drivers](pci_drivers.md#complete-example-an-ethernet-frame-in-loopback) does it with an RTL8139, and "data matches" on a board is the proof for that board.

---

## Best Practices

1. Ask for every value of the first table at run time, each time the driver starts.
2. Test your own card first in the interrupt server, on every machine.
3. Flush what the card and the driver both write, also where the hardware might do it for you.
4. Align DMA buffers to 64 bytes.
5. Name in your documentation the machines the driver was run on, and say for which it was only built.
6. Run the loopback or an equivalent self-test on each new board before real data flows.
7. Treat a pass in an emulator as a test of the logic, not of the board.

---

## Pitfalls

### 1. The Machine Check in Place of the Question

```c fragment
/* Wrong: excerpt. A table of machines grows old with every new board. */
if (machine == MACHINETYPE_X5000_20)
    irq = 16 + dev->ReadConfigByte(PCI_INTERRUPT_LINE);
else
    irq = dev->ReadConfigByte(PCI_INTERRUPT_LINE);
```

```c fragment
/* Right: excerpt. */
irq = dev->MapInterrupt();
```

A check for the machine is for a defect of one board that no call reports. For everything in the first table there is a call.

### 2. Numbers From a Linux Log

Bus numbers, interrupt inputs and addresses in the board articles of this base often come from Linux logs and firmware trees. They describe the hardware. AmigaOS numbers buses and interrupts in its own way; on the X5000 a card's bus number even depends on what sits in the other slots ([Bus Numbers](../01_hardware/x5000/pcie.md#bus-numbers)).

### 3. "It Has PCI, So It Is the Same"

The blocks inside the processor chip are PCI functions on an X1000, by the published device tree, and are not on any PCI bus on an X5000 or a Sam460ex, where a driver knows their address. A search with `FindDeviceTags()` for an on-chip unit therefore finds something on one machine and nothing on the next. Whether expansion.library lists the blocks of the X1000 is itself not known.

---

## What Is Not Known

- **X1000**: everything about addresses, interrupt numbers and DMA under AmigaOS. No kernel run, no log of our own.
- **Sam460ex**: the path from PCI and PCI Express into main memory, I/O ports and the interrupt input of a PCI Express card under AmigaOS.
- **Pegasos II**: what the real firmware leaves in the system controller, and with it the DMA path and the interrupt numbers.
- **Classic with PCI**: all of it; the emulated machine has no PCI bus. The statements come from kernel code and the publisher's documents.
- **AmigaOne XE, SE and Micro, Sam440, A1222**: not examined beyond the cache line and the cache functions of their kernels.
- **Every physical board**: nothing in this base was checked on one.

---

## References

- SDK 54.25: `expansion/pci.h`, `expansion/expansion.h`, `exec/exectags.h`, `exec/memory.h`; `expansion.doc`, `exec.doc` (`StartDMA`, `GetDMAList`, `GetCPUInfo`)
- The board articles: [AmigaOne X5000](../01_hardware/x5000/amigaone_x5000.md), [AmigaOne X1000](../01_hardware/x1000/amigaone_x1000.md), [Sam460ex](../01_hardware/sam460ex/sam460ex.md), [Pegasos II](../01_hardware/pegasos2/pegasos2.md), [Programming a Classic Amiga](machine_classic.md), each with its own sources
- x5000-emu, `docs/os4-pcie.md` §4 to §8, §13

## See Also

- [PCI Drivers](pci_drivers.md): the calls, step by step, on the X5000
- [Driver Models](driver_models.md): which contract a driver needs
- [PCI Express on the X5000](../01_hardware/x5000/pcie.md): the three address spaces
- [Caches and DMA](../17_powerpc/caches_and_dma.md): what the cache functions do on each machine
- [Interrupts and Timers of the X5000](../01_hardware/x5000/interrupts_and_timers.md): one controller in detail
- [Classic and Native](../00_overview/classic_and_native.md): the same comparison for application programs
- [A System to Test On](../12_toolchain/test_system.md): real and emulated machines for testing

[^addr]: X5000: [PCI Express on the X5000](../01_hardware/x5000/pcie.md), measured on the emulated machine with exec 53.89 and 54.30. Sam460ex and Pegasos II: the same reading with exec 54.30 on the emulated machines, as cited in [PCI Drivers](pci_drivers.md#step-4-reach-the-registers); port windows from [Sam460ex](../01_hardware/sam460ex/sam460ex.md#address-map) and [Pegasos II](../01_hardware/pegasos2/pegasos2.md#address-map). X1000: [its list of what is not known](machine_x1000.md#what-is-not-known). Mediator: [The Sliding PCI Window](machine_classic.md#the-sliding-pci-window-of-the-mediator), from kernel code.
[^dma]: Line sizes and coherency: [Caches and DMA](../17_powerpc/caches_and_dma.md#cache-lines) with its footnotes. The bus address on the X5000: x5000-emu, `docs/os4-pcie.md` §8 and §13; the emulated inbound path is an identity by construction, so the statement about the board rests on the firmware configuration cited there.
[^irq]: X5000: [PCI Express](../01_hardware/x5000/pcie.md#interrupts). X1000: [Buses and Slots](../01_hardware/x1000/amigaone_x1000.md#buses-and-slots) and [Interrupts and Clocks](../01_hardware/x1000/amigaone_x1000.md#interrupts-and-clocks), from the firmware's device tree. Sam460ex: [Interrupt Numbers](machine_sam460ex.md#interrupt-numbers-under-amigaos), the number 48 from one emulated run. Pegasos II: [Interrupts](../01_hardware/pegasos2/pegasos2.md#interrupts-two-controllers-in-a-chain). Classic: [PCI Interrupts Share One Line](machine_classic.md#pci-interrupts-share-one-line), from kernel code. MSI: no function in `interfaces/expansion.h`.
