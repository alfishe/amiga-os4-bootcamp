[← Home](../README.md) · [Driver Development](README.md)

# Programming the AmigaOne X5000 — Drivers, Finding a Device, What the Firmware Leaves

<!-- type: guide -->

> **Applies to**: AmigaOne X5000/20 (P5020) with AmigaOS 4.1 FE, kernel 53.89; differences of the X5000/40 (P5040) and of later kernels are marked

## Overview

The AmigaOne X5000 is a desktop computer for AmigaOS 4 whose disk, USB, network and serial controllers all sit inside the processor chip, a Freescale P5020 or P5040 **system-on-chip** (SoC). This article is the software side of that machine: which AmigaOS driver serves each part, how a program finds a device, and which state of the hardware a driver takes over from the firmware. It is for people who write drivers, read boot logs or build a machine model. The machine itself, with its board, slots and clocks, is described in [AmigaOne X5000](../01_hardware/x5000/amigaone_x5000.md).

Most programs need nothing from this page. They open a device or a library and never see the hardware. If you write a driver for a **card**, start with [PCI Drivers](pci_drivers.md); the X5000 then only adds [a few bridges](#a-card-sits-behind-several-bridges).

The devices of the chip are another matter. On the earlier AmigaOne machines and the Pegasos II most devices sat on PCI, and a driver found them by vendor and device number. The SoC devices of the X5000 cannot be found that way. Their registers lie at fixed addresses, and each driver has these addresses built in: the kernel, the SATA driver, the USB driver and the Ethernet driver all contain the constant 0xFE000000 plus an offset. A driver for the X5000 therefore does not work on another SoC, even if that SoC has the same block at another place.[^fixed]

---

## Which Driver Serves Which Block

The tables give the details. "Kickstart" means loaded by the boot loader through the kicklayout; "disk" means loaded later from `DEVS:`. "None found" means that no access was found in the disassembled kernels and drivers of the examined system, and no driver file with a matching name. Offsets are relative to 0xFE000000. How interrupt numbers work is explained in [Interrupts and Timers](../01_hardware/x5000/interrupts_and_timers.md).[^blocks]

A picture of the same blocks, sorted by who uses them, is in [Unused Hardware](../01_hardware/x5000/amigaone_x5000.md#unused-hardware).

### Inside the SoC

| Block | Offset | Virtual IRQ | AmigaOS component | Remarks |
|---|---|---|---|---|
| Interrupt controller (MPIC) | 0x040000 | all | kernel | |
| Time base, decrementer | in the core | none | kernel, `timer.device` | |
| UART 1 to 4 (DUART 1, 2) | 0x11C500, 0x11D500 | 52, 53 | kernel (debug output, polled); `serial.device` 54.1 (disk) | the driver uses port A of each pair (UART 1 and 3), but [UART 3 has no pins](#4-two-owners-for-the-first-serial-port) on this board; port B: no user found in AmigaOS. The kernel sets UART 2 to 38400 baud, the speed of the [supervisor chip](#temperature-fan-and-voltages) behind it |
| I²C 1 to 4 | 0x118000 to 0x119100 | none, polled | `i2c.resource` 53.2 | AmigaOS numbers them as buses 0 to 3 |
| SD card controller | 0x114000 | none, polled | `bootsd.resource` 54.5, `nonvolatile.library` 54.2 | firmware variables only; not a disk |
| GPIO | 0x130000 | none | kernel, `p5020sata.device` | reset, power off, disk LED |
| USB 2.0, two controllers | 0x210000, 0x211000 | 60, 61 | `ehci.usbhcd` 53.24 | [fault of the chip at high speed](../09_devices/usb_stack.md#high-speed-on-the-x5000) |
| SATA, two controllers | 0x220000, 0x221000 | 84, 85 | `p5020sata.device` 54.69 | one port each; hardware: [SATA](../01_hardware/x5000/sata.md), driver: [Block Storage](../09_devices/block_storage.md) |
| PCI Express 1, 2 | 0x200000, 0x201000 | 56, 57 (INTA) | kernel, expansion.library | see [PCI Express](../01_hardware/x5000/pcie.md) |
| PCI Express 3, 4 | 0x202000, 0x203000 | none | **none found** | the kernel scans controllers 1 and 2 only |
| Frame Manager (Ethernet) | 0x400000 | 112; PHY 19, 17 | `p50x0_eth.device` 52.6 (disk) | needs microcode that the firmware loaded |
| Level 3 cache (CPC) | 0x010000, 0x011000 | none | kernel reads a control register | the firmware sets it up |
| Memory controllers | 0x008000, 0x009000 | none | **none found** | firmware only |
| Local bus | 0x124000 | none; 18 comes from the board logic behind it | kernel 54.57 maps two pages; otherwise **none found** | leads to the board logic and [Xena](#xena) |
| DMA engines 1, 2 | 0x100000, 0x101000 | none | **none found** in this version | `fsldma.resource` in the kernels 54.30 and 54.57, see [below](#the-dma-engines) |
| SPI | 0x110000 | none | **none found** | leads to the flash chip of [Xena](#xena) |
| Crypto engine (SEC 4.2), pattern matcher, RAID engine | 0x300000, 0x316000, 0x320000 | none | **none found** | |
| Queue and Buffer Managers | 0x318000, 0x31A000, and portals | none | **none found** | the Ethernet driver works without them |

### What Kind of Device Each Block Is

An offset says where a block is, not how it is programmed. This table names the register model of each block that AmigaOS uses, so that you know which manual or which Linux driver describes it. The registers that the system touches during a start, and what it expects to read, are in [What AmigaOS 4 Expects of the Hardware](../02_boot/what_the_system_needs.md).[^models]

| Block | Programming model | Described by |
|---|---|---|
| Interrupt controller | Freescale MPIC, an OpenPIC: global registers, one pair of registers per source, a block per core | P5020 manual, chapter 24; Linux `arch/powerpc/sysdev/mpic.c`; [Address Map](../01_hardware/x5000/address_map.md#interrupt-controller) |
| UART 1 to 4 | 16550-class, byte registers at offsets 0 to 7, input clock 400 MHz (platform clock / 2) | P5020 manual, chapter 17; any description of the 16550; Linux `8250` drivers |
| I²C 1 to 4 | Freescale I²C controller with byte registers, four bytes apart: address, divider, control, status, data, input filter | P5020 manual, chapter 12; Linux `i2c-mpc.c` |
| SD card controller | Freescale eSDHC: the SD host controller layout with 32-bit big-endian registers | P5020 manual, chapter 15; Linux `sdhci-of-esdhc.c` |
| GPIO | 32 pins, six 32-bit registers: direction, open drain, data, event, mask, edge | P5020 manual, chapter 26; Linux `gpio-mpc8xxx.c`; [Reset, Power Off and the Disk LED](#reset-power-off-and-the-disk-led) |
| USB | EHCI with the Freescale additions (mode, port control); capability registers at offset 0x100 of the block; little-endian, the additions from 0x400 on big-endian | P5020 manual, chapter 16; EHCI specification; Linux `ehci-fsl.c` |
| SATA | Freescale SATA controller, **not AHCI**: command header table in memory, little-endian registers | P5020 manual, chapter 21; [SATA on the X5000](../01_hardware/x5000/sata.md), Linux `sata_fsl.c` |
| PCI Express | Freescale root complex: configuration access through an address and a data register, outbound and inbound windows | P5020 manual, chapter 18; Linux `fsl_pci.c`; [PCI Express](../01_hardware/x5000/pcie.md) |
| Frame Manager | Freescale Frame Manager with dTSEC Ethernet controllers; the AmigaOS driver runs it in "independent mode", without the queue and buffer managers | NXP's DPAA reference manual, chapter 8; Linux `fman` drivers for the registers; [SANA-II Drivers](../10_networking/sana2_drivers.md) for the AmigaOS side |

The models agree with the manuals named in the last column, as far as those cover them. NXP gives the P5020 reference manual (P5020RM) to registered users free of charge.

### On the Board

Outside the chip there is little for AmigaOS to drive: a clock, two Ethernet transceivers, the SD card, a button and a few GPIO lines. No component of AmigaOS was found that reads temperatures or fan speeds, although the board can report them.

| Device | Connected to | AmigaOS component | Remarks |
|---|---|---|---|
| Clock chip MCP7941x | I²C bus 3, address 0x6F | `battclock.resource` 54.1 | |
| EEPROMs with board ID and MAC addresses | I²C bus 0; one more address in the EEPROM of the clock chip, bus 3 | **none found** | firmware reads them |
| Memory module data (SPD, Serial Presence Detect) | I²C bus 1 | **none found** | firmware only |
| Two Ethernet transceivers (PHYs, Micrel KSZ9021RN) | management bus, addresses 3 and 7 | `p50x0_eth.device` | from [Enhancer Software](../16_updates/enhancer_software.md), not a part of AmigaOS |
| micro SD card | SD controller | `bootsd.resource` | holds firmware and its variables |
| Power button | external interrupt 4 | kernel ("Shutdown Handler") | see [below](#reset-power-off-and-the-disk-led) |
| Reset and power-off lines | GPIO 2 and 3, to the supervisor chip | kernel | see [below](#reset-power-off-and-the-disk-led) |
| Disk LED | GPIO 5 | `p5020sata.device` | |
| Status LEDs | board logic (CPLD, a programmable logic chip) | **none found** | |
| LEDs for temperature warning and errors | supervisor chip | **none found** | |
| Temperature and fan sensors | supervisor chip at UART 2 | **none found** | see [below](#temperature-fan-and-voltages) |
| Xena (XMOS microcontroller) | board logic (CPLD) at the local bus | `xena.resource` 53.2, **not loaded** in the examined system | see [below](#xena) |
| Audio | does not exist | drivers for PCI cards | see [AHI Audio](../09_devices/ahi_audio.md) |
| Video | does not exist | `PCIGraphics.card` and a chip driver | see [PCI Express](../01_hardware/x5000/pcie.md) |

That interrupt 4 is the power button is stated in the [board manual](https://www.manualslib.com/manual/1379947/A-Eon-Amigaone-X5000.html), section 8.1.1; the kernel's handler for it powers the machine off.

### Xena

[Xena](../01_hardware/x5000/xena_and_xorro.md) is an XMOS microcontroller with a slot of its own. AmigaOS does not drive it. `xena.resource` only shares out its connections, so that two programs do not use the same wires:

| Unit | Number | On the X5000 |
|---|---|---|
| `XR_XTAGPORT` | 0 | JTAG, reset and debug lines: registers 0x000C and 0x000D of the board logic (CPLD) |
| `XR_DATABUS` | 1 | the mailbox and the shared memory |
| `XR_INTERRUPT` | 2 | the interrupt from Xena, virtual IRQ 18 |
| `XR_LONELYBIT` | 3 | the spare line from Xena to the CPLD |

The names come from `resources/xena.h`, whose comments describe the wires of the X1000. The right column is our assignment to the X5000. A program that wants to use the chip:

1. Opens the resource with `OpenResource()`, gets its interface and allocates the units with `AllocResource()`. Any answer other than `NULL` is the name of the present owner.
2. Needs access to the two registers of the CPLD. Kernel 54.57 maps them, at 0xF5000000 for the index and 0xF5008000 for the data, with rights for user mode. With 53.89 and 54.30 an access there ends in an exception. XTools does not rely on the kernel: it maps the physical addresses 0xF_E0000000 and 0xF_E0008000 itself with `MapMemory()`, the upper four address bits in the attribute word; see [Mapping Memory Yourself](../17_powerpc/caches_and_dma.md#mapping-memory-yourself-the-mmu-interface).
3. Has its program loaded into Xena. No tool for it is part of AmigaOS, but [XTools 1.8](https://os4depot.net/?function=showfile&file=development/misc/xtools.lha) does it on the X5000, with source: `XRunXE program.xe`. The older versions on the X1000 know only the wiring of that machine.
4. Exchanges data through the [mailbox](../01_hardware/x5000/xena_and_xorro.md#the-mailbox).

The **index register is shared by everybody** who uses the CPLD, for example a tool that shows the speed of the fan from register 0x0010. Between writing the index and reading the data no other program may change it, and `xena.resource` has no unit for that register.

The module exists in the Kickstart directory, but its line in the kicklayout of the examined system with 53.89 is commented out. In the file on the X5000 disc the line is active, and the systems with exec 54.30 and 54.57 have the resource. It contains no hardware access at all.[^xena]

### Temperature, Fan and Voltages

A [supervisor chip](../01_hardware/x5000/amigaone_x5000.md#the-supervisor) answers questions about them on UART 2 with a simple text protocol. `serial.device` 54.1 does not offer this port, and no component of AmigaOS was found that uses it. A user of a real board reports that desktop programs such as `X5000Temp.docky` read the fan through this chip. Which program has the port at a given moment is not arranged by anything we know of.[^supervisor]

### The DMA Engines

**DMA engines.** `fsldma.resource` offers `CopyMemDMA()` for the X5000/20, X5000/40 and A1222. Kernel 53.89 does not contain it; the kernels of FE Update 2 (resource 53.4) and FE Update 3 (54.10) do. graphics.library uses it from 54.256 on, `CopyMem()` from kernel 54.57 on and only after [a command](../16_updates/kernel_dos_history.md#dma-in-copymem-is-off-by-default). Open it with `OpenResource()` and have a fallback.[^dma]

---

## Reaching the Registers

All SoC devices share a 16 MiB window, the Configuration, Control and Status Registers (CCSR), at effective address 0xFE000000. The kernel maps it once for the whole system, so a driver needs no mapping call of its own. The registers can even be read from user mode. That is convenient for a diagnostic program and dangerous for everyone else, because a stray pointer can also write there. [Address Map](../01_hardware/x5000/address_map.md) lists the offsets.

Byte order differs from block to block. Most registers of the chip are big-endian, among them those of the interrupt controller, GPIO and Ethernet. The SATA registers are little-endian. The USB controllers have both: the EHCI registers, below offset 0x200 of each controller, are little-endian, the additions of the chip maker from 0x400 on are big-endian. UART and I²C have byte registers, so the question does not arise. Registers of PCI cards are little-endian; see [PCI Express](../01_hardware/x5000/pcie.md).[^order]

### A Card Sits Behind Several Bridges

The graphics card in the x16 slot has a PCI Express controller for itself. All other cards share controller 2, its bandwidth, and its four interrupt lines. A PCI card sits behind the root port, two levels of the switch and the PCI bridge, so its driver must not assume bus 0 and must take the interrupt number from expansion.library. [PCI Drivers](pci_drivers.md) shows how; the tree of a real board is in [Buses and Slots](../01_hardware/x5000/amigaone_x5000.md#buses-and-slots).

The emulated board has no switch: cards sit directly behind the root ports, and bus numbers seen there do not apply to the board.

### Telling the Models Apart

Do not trust the machine type of an old kernel. Kernel 53.89 returns 9 without looking at the chip. Kernel 54.30 (Update 2 with hotfix) reads the System Version Register and returns 10 on a P5040. `GetCPUInfo()` does not help either: the model constant `CPUTYPE_P50XX` covers both.[^type]

---

## Example: Which Drivers Are Present

The program prints the machine data and looks for each on-board driver in the lists of exec. The lists may change while they are read, so it holds `Forbid()` during the search and keeps no pointer to a node.

```c
#include <exec/exec.h>
#include <exec/execbase.h>
#include <expansion/expansion.h>
#include <proto/exec.h>
#include <proto/expansion.h>

#include <stdio.h>

struct Entry
{
    char type;             /* 'd' device list, 'r' resource list, 'k' resident */
    CONST_STRPTR name;
    CONST_STRPTR block;
};

static const struct Entry table[] =
{
    { 'r', "i2c.resource",         "I2C controllers 1 to 4"    },
    { 'r', "battclock.resource",   "real-time clock on I2C"    },
    { 'k', "bootsd.resource",      "SD card controller"        },
    { 'd', "p5020sata.device",     "two SATA controllers"      },
    { 'd', "ehci.usbhcd",          "two USB 2.0 controllers"   },
    { 'd', "serial.device",        "DUART 1 and 2"             },
    { 'd', "p50x0_eth.device",     "two Ethernet ports"        },
    { 'r', "xena.resource",        "Xena (XMOS) allocator"     },
};

/* The node may disappear after Permit(), so only its presence is returned. */
static BOOL present(const struct Entry *e)
{
    struct ExecBase *sys = (struct ExecBase *)IExec->Data.LibBase;
    BOOL found = FALSE;

    if (e->type == 'k')
        return IExec->FindResident(e->name) != NULL;

    IExec->Forbid();
    struct List *list = (e->type == 'd') ? &sys->DeviceList
                                         : &sys->ResourceList;
    found = IExec->FindName(list, e->name) != NULL;
    IExec->Permit();
    return found;
}

int main(void)
{
    struct Library *base = IExec->OpenLibrary("expansion.library", 53);
    if (base == NULL)
        return 20;

    struct ExpansionIFace *iexp = (struct ExpansionIFace *)
        IExec->GetInterface(base, "main", 1, NULL);
    if (iexp != NULL)
    {
        uint32 type = MACHINETYPE_UNKNOWN, memory = 0;
        CONST_STRPTR name = NULL, buses = NULL;

        iexp->GetMachineInfoTags(
            GMIT_Machine,         &type,
            GMIT_MachineString,   &name,
            GMIT_MemoryAvailable, &memory,
            GMIT_Extensions,      &buses,
            TAG_DONE);

        printf("machine %lu: %s, %lu MiB, buses: %s\n", type,
               name ? name : "?", memory >> 20, buses ? buses : "?");

        for (uint32 i = 0; i < sizeof(table) / sizeof(table[0]); i++)
            printf("%-20s %-7s %s\n", table[i].name,
                   present(&table[i]) ? "present" : "absent",
                   table[i].block);

        IExec->DropInterface((struct Interface *)iexp);
    }
    IExec->CloseLibrary(base);
    return 0;
}
```

Output on the emulated X5000:

```text
machine 9: AmigaOne X5000/20, 2048 MiB, buses: bus.pci bus.pcie
i2c.resource         present I2C controllers 1 to 4
battclock.resource   present real-time clock on I2C
bootsd.resource      present SD card controller
p5020sata.device     present two SATA controllers
ehci.usbhcd          present two USB 2.0 controllers
serial.device        absent  DUART 1 and 2
p50x0_eth.device     present two Ethernet ports
xena.resource        absent  Xena (XMOS) allocator
```

"Absent" has two meanings here. `serial.device` is on the disk and enters the list when a program opens it. `xena.resource` is not loaded at all in this system. "Present" says that the module was loaded, not that hardware answered. `bootsd.resource` is not in the resource list although its module ran, which is why the program looks for its resident structure instead; see [Resident Modules](../02_boot/resident_modules.md).

---

## Finding a Device: Which Way for Which Hardware

| Device | How a program finds it | Do not |
|---|---|---|
| card in a PCI or PCI Express slot | `FindDeviceTags()` of expansion.library, see [PCI Drivers](pci_drivers.md) | assume bus 0 or a fixed address |
| disk, network, serial port | open the exec device: `p5020sata.device`, `p50x0_eth.device`, `serial.device` | touch the registers behind it |
| I²C chip | `i2c.resource` | drive the controller yourself |
| firmware variables | `nonvolatile.library` | write to the SD card |
| the machine itself | `GetMachineInfoTags()` | compare names of the processor |
| SoC block without a driver | check the machine, then use the address from the chip manual | search it on the PCI bus |

---

## What the Firmware Leaves Behind

Several AmigaOS drivers do not initialize their hardware completely. They continue with a state that U-Boot has set up:[^firmware]

| Block | Done by U-Boot | Done by AmigaOS | State that AmigaOS finds and depends on |
|---|---|---|---|
| Memory controllers, level 3 cache | everything | nothing | memory answers; the kernel only prints the cache's control register |
| PCI Express | link training, bus numbers, card addresses | reads and maps them | bus numbers in every bridge, base address registers of every card, three outbound windows per controller: [PCI Express](../01_hardware/x5000/pcie.md) has the values |
| Ethernet | loads the microcode, starts the ports, sets up the PHYs | rings, addresses, interrupts | not followed register by register; the driver is from Enhancer Software |
| SATA | power-up; detects the boot disk | full initialization of the ports | nothing found: the driver resets each port itself |
| UART 1 | baud rate | debug output on it | the divisor for 115200 baud, 217 at 400 MHz. The kernel never writes it; it sets only UART 2, to 38400 baud (divisor 651) |
| I²C | the clock divider of each bus | address, control and status registers | the divider register, which the kernel never writes |
| GPIO | directions of the pins | sets single pins | direction 0x3C000004 (pins 2, 3, 4, 5 and 29 are outputs), open drain 0x30000000 (pins 2 and 3), data with pins 2 and 3 high; see [below](#reset-power-off-and-the-disk-led) |
| Time base | starts the counter of core 0 | reads it | a running time base; the kernel waits on it during the first I²C access |

Pin numbers in this table and in the next section are those of the chip manual and of the firmware: **pin 0 is the most significant bit**, so pin *n* has the mask `0x80000000 >> n`.

So if Ethernet or a PCI card stops working under AmigaOS after an update of the firmware or a change of its variables, the cause can lie before the kernel. [Firmware and amigaboot](../02_boot/firmware_and_amigaboot.md) describes this stage.

The SD card, the ROM of the machine, holds firmware variables that AmigaOS can read and change: `nonvolatile.library` accesses the U-Boot environment through `bootsd.resource`. The card has no file system and does not appear as a disk.

---

## Reset, Power Off and the Disk LED

`ColdReboot()` ends in the kernel function that sets GPIO 2 to its active level; the supervisor chip of the board then resets the machine. Power off works the same way with GPIO 3. The kernel's "Shutdown Handler", an interrupt server on virtual IRQ 20, does this when the interrupt arrives. A program must never write to the GPIO registers: the word that holds the disk LED also holds the reset line.

Both lines are **active low**, and all three share the data register:[^gpiobits]

| Function | Pin | Mask | Register writes, in this order | Active level |
|---|---|---|---|---|
| Reset | 2 | 0x20000000 | direction (0x130000): set the bit; open drain (0x130004): clear the bit; data (0x130008): clear the bit | 0 |
| Power off | 3 | 0x10000000 | data (0x130008): clear the bit, then an endless loop | 0 |
| Disk LED | 5 | 0x04000000 | once: set the bit in direction and in open drain. Then data: set the bit for on, clear it for off | 1 |

Every write is a read of the whole word, a change of one bit and a write of the whole word. For an output, the chip returns the level at the pin, not the value last written. Power off does not touch direction and open drain at all: it relies on the firmware having made pin 3 an output. A machine model that starts without the firmware must preset the three registers with the values listed under [What the Firmware Leaves Behind](#what-the-firmware-leaves-behind), or the first access of the SATA driver to the LED writes zeros over the reset and power-off bits.

```mermaid
flowchart TB
    CR["ColdReboot()"] --> KR["Kernel function"]
    PB["Power button"] --> EI["External interrupt 4,<br/>virtual IRQ 20"]
    EI --> SH["Kernel: Shutdown Handler"]
    SD["p5020sata.device"]
    subgraph GP["One GPIO word, registers at CCSR offset 0x130000"]
        G2["GPIO 2: reset"]
        G3["GPIO 3: power off"]
        G5["GPIO 5: disk LED"]
    end
    KR --> G2
    SH --> G3
    SD --> G5
    G2 --> BL["Supervisor chip"]
    G3 --> BL
    BL --> RS["Machine resets<br/>or switches off"]
```

*Three writers, one register word. A program that writes a whole word there to change one line also sets the other two.*

---

## Best Practices

1. Check the machine type or the CPU model before you use an address of this article.
2. Read registers if you must; write only to blocks that your driver owns.
3. Never write to the GPIO registers: reset, power off and the disk LED share one word.
4. Take interrupt numbers of cards from `MapInterrupt()`, not from a table.
5. Have a fallback for everything that a newer kernel added, such as `fsldma.resource`.
6. Test timing, bridges and cards on a real board; the emulator has none of them.

---

## Pitfalls

### 1. Searching SoC Devices on the PCI Bus

A PCI scan on the X5000 shows bridges and cards, no SATA and no USB controller of the SoC. A diagnostic tool that lists "the hardware" from expansion.library shows less than half of it. Use the device and resource lists as well.

### 2. The Address Without a Machine Check

```c fragment
/* Wrong: excerpt, crashes or worse on every other machine */
volatile uint32 *svr = (volatile uint32 *)0xFE0E00A4;
```

```c fragment
/* Right: excerpt, ask for the model first */
uint32 model = 0;
IExec->GetCPUInfoTags(GCIT_Model, &model, TAG_DONE);
if (model == CPUTYPE_P50XX)
    version = *(volatile uint32 *)0xFE0E00A4;
```

Existing drivers do read such registers, after a check. `p50x0_eth.device` first asks `GetCPUInfo()` for the model and then compares the System Version Register: 0x8220xxxx is a P5020, 0x8204xxxx a P5040. Before the comparison it clears the bit 0x00080000, and that matters: a P5020 with the crypto engine reads 0x8228xxxx. Do the same: machine type or CPU model first, register second.[^type]

### 3. Treating X5000/20 and X5000/40 as Equal

The second Ethernet port of the P5040 hangs on a second Frame Manager at offset 0x500000. A driver for the P5020 that assumes one Frame Manager finds only one port there.

The time base of the P5040 is the platform clock divided by 16, not by 32. By our calculation it runs with 50 MHz instead of 25 MHz. Never use 25 MHz as a constant; ask `ReadEClock()` or `GCIT_TimeBaseSpeed`. See [Time Base](../01_hardware/x5000/interrupts_and_timers.md#time-base).

### 4. Two Owners for the First Serial Port

The first UART belongs to the kernel's debug output **and** to unit 0 of `serial.device`. Debug messages then appear in the middle of the data of a terminal program. The second unit is no way out. It drives UART 3, and the pins that UART 3 would need carry the handshake lines of the first port on this board. For communication, keep the debug output quiet or take another way, for example the network.[^uartpins]

### 5. Transferring Results from the Emulator

The emulated board has no switch, no PCI bridge, no EEPROM contents of a real machine and no analog behavior. Unknown registers read as 0 there. A driver that works on it has shown correct logic, not correct timing.

---

## Coming from Linux

| Expectation[^complinux] | On the X5000 |
|---|---|
| Linux device tree | the firmware has one for Linux. AmigaOS does not use it; its drivers carry fixed addresses |
| Linux `lspci` numbers | the bus numbering of the firmware; [PCI Express](../01_hardware/x5000/pcie.md) explains what AmigaOS does with it |
| A driver finds its device by asking a bus | only for cards. The address of an SoC block is a constant in the driver, used after a check of the machine |

On a Classic Amiga a driver finds its board by AutoConfig or at a fixed address, on the AmigaOne XE, SE, Micro-A1 and Pegasos II by vendor and device number. [Drivers Across Machines](drivers_across_machines.md) compares what a PCI driver meets on each machine.

---

## What Is Not Known

- Whether the kernels of Update 3 serve more of the blocks that 53.89 ignores than the [DMA engines](#the-dma-engines).
- Which state the Ethernet driver expects from the firmware, register by register.
- Who serializes the index register of the CPLD.

Open questions about the board itself are in [AmigaOne X5000](../01_hardware/x5000/amigaone_x5000.md#what-is-not-known).

---

## References

- A-EON Technology, *Cyrus Plus Motherboard Technical Reference Manual*, version 1.1.1, 16 July 2014 ([online viewer](https://www.manualslib.com/manual/1379947/A-Eon-Amigaone-X5000.html))
- NXP, *QorIQ P5020 Reference Manual*, P5020RM, Rev. 5, June 2016 ([product page](https://www.nxp.com/products/P5020), download with an account); "P5020 manual" in the tables and notes
- SDK 54.25: `expansion/expansion.h`, `resources/xena.h`; autodocs `expansion.doc`, `fsldmares.doc`, `xenares.doc`
- x5000-emu, `docs/x5000-peripherals.md`, `docs/x5000-machine.md`, `docs/os4-pcie.md`
- [wiki.amiga.org: X5000, archived copy](https://web.archive.org/web/20261013145933/https://wiki.amiga.org/index.php?title=X5000): LEDs, SD card

## See Also

- [AmigaOne X5000](../01_hardware/x5000/amigaone_x5000.md): the machine, its board, buses and clocks
- [Driver Models](driver_models.md): how drivers are bound to such devices
- [Address Map](../01_hardware/x5000/address_map.md): where everything lies
- [What AmigaOS 4 Expects of the Hardware](../02_boot/what_the_system_needs.md): what the boot touches in each block, and what happens when a block is missing
- [Interrupts and Timers](../01_hardware/x5000/interrupts_and_timers.md): the interrupt numbers of the tables
- [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md): which part of a hung system still runs
- [Programming the AmigaOne X1000](machine_x1000.md): the same view of the predecessor

[^fixed]: Disassembly of kernel and drivers; x5000-emu, `docs/x5000-peripherals.md` §1.2.
[^type]: The bit for the crypto engine: P5020 manual, sections 7.3.4.2 and 27.3.8. The rest: disassembly of both kernels and of `p50x0_eth.device`; x5000-emu, `docs/x5000-peripherals.md` §13 and §10.2.
[^order]: P5020 manual, sections 16.3 (USB), 18.12.1.2.3 (big-endian as the rule) and 21.3 (SATA); x5000-emu, `docs/x5000-peripherals.md` §3.2, §4.2 and §9.2. The read from user mode was tried on the emulated X5000.
[^blocks]: Offsets: P5020 manual, table 2-5; interrupts: table 25-1, internal source n is virtual IRQ n + 32. Components: disassembly of kernel 53.89 and the drivers named; x5000-emu, `docs/x5000-peripherals.md` §1.3 and §3 to §13. The LEDs and their board logic are described on wiki.amiga.org.
[^models]: Register accesses in the disassembled kernel 53.89 and drivers, compared with the Linux drivers named; x5000-emu, `docs/x5000-peripherals.md` §2 to §10. Clock of the UARTs: §3.3 and P5020 manual, section 17.6.2. Independent mode: §10.2.
[^firmware]: x5000-emu, `docs/x5000-peripherals.md` §3, §6, §9 and §10; reset and power off in §6.3 and §6.4. UART divisors: §3.3, from the kernel's divisor function and the U-Boot configuration; the same values in the P5020 manual, table 17-2. I²C divider: §4.3, from a trace of all register accesses of a boot. GPIO values: U-Boot board file, cited in §6.2; after a reset of the chip all three registers are 0 (P5020 manual, section 26.4). Time base: §11.2 and §4.4. The use of the SD card is also described on wiki.amiga.org.
[^gpiobits]: Registers and the level that a read returns: P5020 manual, sections 26.4.1 to 26.4.3. That the supervisor receives reset and power off is our reading of the line names in the board manual, table 3 (`CPU_MCU_GPIO0`, `CPU_MCU_GPIO1`). Disassembly: reset in `kernel.debug` 53.89 at 0x010089D0 to 0x01008A14, power off at 0x0100BC5C to 0x0100BC74, LED in `p5020sata.device` 54.69 at 0x01015B34 to 0x01015B88. The active levels also follow from the Linux device tree of the P5040 board (`gpio-poweroff` and `gpio-restart` marked active low, LED active high). x5000-emu, `docs/x5000-peripherals.md` §6. On the emulated board `C:Reboot` and the power button were tried and reached these pins.
[^xena]: `resources/xena.h` and `xenares.doc`; the missing hardware access from the complete disassembly of `xena.resource` 53.2. Registers of the CPLD: Technical Reference Manual, tables 10 to 12. Mapping: `kernel.debug` 54.57 at 0x01001934 to 0x01001968; the attribute word 0xF000008E contains `MEMATTRF_SUPER_RW_USER_RW`, the access itself was not tried by us. XTools: `xena_x5000.c` in the [source of XTools](https://svn.code.sf.net/p/xena-xtools/code/trunk/Source/). The exception on older kernels and the shared index: an owner of an X5000 at [amigans.net](https://www.amigans.net/modules/newbb/viewtopic.php?topic_id=9358), October 2023.
[^supervisor]: Protocol and port: Technical Reference Manual, chapter 8. The desktop programs: the same thread at amigans.net, post of 24 October 2023; not examined here.
[^uartpins]: UART 3 shares its pins with RTS and CTS of UART 1: P5020 manual, section 3.5.2. The RS-232 port has RTS and CTS, and only two UARTs are in use: board manual, section 4.2. The configuration word on the SD card of an X5000/20 selects the same: x5000-emu, `docs/x5000-boot-sd.md` §4.2.
[^dma]: Purpose and machines from `fsldmares.doc`, versions from the kernel files.
[^complinux]: Linux: [`cyrus_p5020.dts`](https://github.com/torvalds/linux/blob/master/arch/powerpc/boot/dts/fsl/cyrus_p5020.dts), the device tree of this board, and [lspci(8)](https://man7.org/linux/man-pages/man8/lspci.8.html). AmigaOS: the chapters linked in the table and the footnotes above.
