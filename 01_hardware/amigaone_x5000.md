[← Home](../README.md) · [Hardware](README.md)

# AmigaOne X5000 — Board, Buses, Clocks and the Driver of Each Device

<!-- type: concept -->

> **Applies to**: AmigaOne X5000/20 (P5020) with AmigaOS 4.1 FE, kernel 53.89; differences of the X5000/40 (P5040) are marked

## Overview

The AmigaOne X5000 is a desktop computer built for AmigaOS 4. It has a PowerPC processor with 2 GHz or more, standard DDR3 memory, SATA disks, USB 2.0, and slots for PCI Express and PCI cards. This article describes the board as the operating system sees it: which devices it has, how they are connected, which AmigaOS driver serves each of them, and which parts are not used. It is for people who write drivers, read boot logs, or want to know what they can expect from the machine.

Almost everything on this board is inside one chip, the Freescale P5020 **system-on-chip** (SoC): two processor cores, the memory controllers, SATA, USB, Ethernet, serial ports and PCI Express. The board adds connectors, a PCI Express switch, a clock chip, some EEPROMs and a micro SD card that serves as ROM. There is no south bridge and no super I/O chip as on a PC, and also no audio chip and no video output; sound and picture come from cards.

For AmigaOS this is a break with the earlier AmigaOne machines and the Pegasos II. There, most devices sat on PCI and a driver found them by vendor and device number. Only the small Sam440ep and Sam460ex boards were built around a [system-on-chip](../00_overview/hardware_platforms.md#sam440ep-and-sam460ex) before. The SoC devices of the X5000 cannot be found that way. Their registers lie at fixed addresses, and each driver has these addresses built in: the kernel, the SATA driver, the USB driver and the Ethernet driver all contain the constant 0xFE000000 plus an offset. A driver for the X5000 therefore does not work on another SoC, even if that SoC has the same block at another place.[^fixed]

It also means that AmigaOS uses only what somebody wrote a driver for. A good part of this chip, the second core included, has no user.

The processor core has an article of its own, [PowerPC for AmigaOS 4](powerpc_for_os4.md). For the other machines see [Hardware Platforms](../00_overview/hardware_platforms.md).

---

## What Is on the Board

```mermaid
flowchart LR
    subgraph SOC["P5020 SoC, registers at 0xFE000000"]
        CORE["2 x e5500, 2 GHz<br/>interrupt controller"]
        PEX1["PCIe 1"]
        PEX2["PCIe 2"]
        STO["2 x SATA, SD"]
        IO["2 x USB 2.0<br/>4 x UART, GPIO"]
        I2C["4 x I2C"]
        FMAN["Frame Manager"]
    end
    MEM["2 x DDR3 DIMM"] --- CORE
    PEX1 --- X16["x16 slot: graphics"]
    PEX2 --- SW["PCIe switch"]
    SW --- PEXS["other PCIe slots"]
    SW --- BR["PCIe-to-PCI bridge<br/>2 PCI slots"]
    I2C --- RTC["clock chip, EEPROMs"]
    FMAN --- PHY["2 Ethernet PHYs"]
    STO --- DISK["2 SATA ports<br/>micro SD: firmware"]
```

| Property | X5000/20 | X5000/40 |
|---|---|---|
| SoC | P5020, 2 cores, 2.0 GHz | P5040, 4 cores, 2.2 GHz |
| Level 2 cache per core | 512 KiB | 512 KiB, see [Cores Compared](../17_powerpc/cores_compared.md) |
| Memory | 2 DDR3 DIMMs, 1333 MHz or faster | 2 DDR3 DIMMs, 1600 MHz or faster |
| Frame Managers | 1 | 2 |
| Machine type | 9 | 10 |

### Memory and Machine Type

The memory controllers can address up to 64 GB. What AmigaOS makes of it is another matter: programs share 1.75 GiB of address space; see [Virtual Memory and the Pager](../03_exec/virtual_memory_pager.md).[^board]

Do not trust the machine type of an old kernel. Kernel 53.89 returns 9 without looking at the chip. Kernel 54.30 (Update 2 with hotfix) reads the System Version Register and returns 10 on a P5040. `GetCPUInfo()` does not help either: the model constant `CPUTYPE_P50XX` covers both.[^type]

### Board Revisions

The code name of the board is Cyrus, and the firmware still calls it that. Revision 1.0 was micro-ATX, in early 2012; 2.0 went to ATX in early 2013; 2.1 was for the beta testers, 2014 to 2015; and 2.2, produced in 2015, is the one for customers. The start of sales was announced in October 2016, see [Hardware Platforms](../00_overview/hardware_platforms.md#amigaone-x5000).[^board]

---

## Buses and Slots

The back panel has one RS-232 port, one gigabit Ethernet port and six USB 2.0 ports. Inside are two SATA ports, a header for two more USB ports, and the slots: PCI Express x16, x4, three x1, and two 32-bit PCI slots with 33 MHz. One of the x1 connectors doubles as the Xorro slot for the Xena processor. The page of Hyperion counts two x1 slots plus Xorro, which is the same hardware counted differently.[^slots]

The x16 slot is privileged. A listing from Linux on a real X5000/20 shows how the slots are connected:

```mermaid
flowchart LR
    C1["Controller 1<br/>root port 0:0.0"] --> G["1:0.0<br/>graphics card"]
    C2["Controller 2<br/>root port 2:0.0"] --> U["3:0.0<br/>switch, IDT 111D:8092"]
    U --> P1["4:1.0"]
    U --> P3["4:3.0"]
    U --> P4["4:2.0, 4:8.0, 4:10.0<br/>nothing attached"]
    P1 --> B["5:0.0 bridge<br/>Pericom 12D8:E111"]
    B --> S["2 PCI slots"]
    P3 --> E["8:0.0<br/>USB 3 card"]
```

*Numbers as Linux prints them (bus:device.function, hexadecimal). The listing does not say which switch port belongs to which printed slot name.*[^lspci]

We read two things from it. The graphics card in the x16 slot has a controller for itself, while all other cards share controller 2, its bandwidth, and its four interrupt lines. And a PCI card sits behind the root port, two levels of the switch and the PCI bridge, so its driver must not assume bus 0 and must take the interrupt number from expansion.library. [PCI Drivers](../14_driver_development/pci_drivers.md) shows how.

The emulated board has no switch: cards sit directly behind the root ports, and bus numbers seen there do not apply to the board.

---

## The Register Window of the SoC

All SoC devices share a 16 MiB window, the Configuration, Control and Status Registers (CCSR). It lies at effective address 0xFE000000. The kernel maps it once for the whole system, so a driver needs no mapping call of its own. The registers can even be read from user mode. That is convenient for a diagnostic program and dangerous for everyone else, because a stray pointer can also write there. [Address Map](address_map.md) lists the offsets.

Byte order differs from block to block. The interrupt controller, GPIO and Ethernet registers are big-endian. The SATA registers are little-endian. UART and I²C have byte registers, so the question does not arise. Registers of PCI cards are little-endian; see [PCI Express](pcie.md).[^order]

---

## Which Driver Serves Which Block

<img src="assets/p5020_block_users.svg" width="960" alt="The blocks of the P5020 as tiles: the kernel uses core 0, the interrupt controller and PCI Express 1 and 2; drivers use SATA, USB, Ethernet, UART, I2C, GPIO and the SD controller; memory and level 3 cache are left to the firmware; core 1, PCI Express 3 and 4, DMA, SPI, local bus and the accelerators have no user">

*Every tile is a block of the P5020, sorted by who uses it under kernel 53.89. Not to scale, and not the layout of the chip.*

The tables give the details. "Kickstart" means loaded by the boot loader through the kicklayout; "disk" means loaded later from `DEVS:`. "None found" means that no access was found in the disassembled kernels and drivers of the examined system, and no driver file with a matching name. Offsets are relative to 0xFE000000. How interrupt numbers work is explained in [Interrupts and Timers](interrupts_and_timers.md).[^blocks]

### Inside the SoC

| Block | Offset | Virtual IRQ | AmigaOS component | Remarks |
|---|---|---|---|---|
| Interrupt controller (MPIC) | 0x040000 | all | kernel | |
| Time base, decrementer | in the core | none | kernel, `timer.device` | |
| UART 1 to 4 (DUART 1, 2) | 0x11C500, 0x11D500 | 52, 53 | kernel (debug output, polled); `serial.device` 54.1 (disk) | the driver uses port A of each pair (UART 1 and 3); port B: no user found, although the kernel sets UART 2 to 38400 baud |
| I²C 1 to 4 | 0x118000 to 0x119100 | none, polled | `i2c.resource` 53.2 | AmigaOS numbers them as buses 0 to 3 |
| SD card controller | 0x114000 | none, polled | `bootsd.resource` 54.5, `nonvolatile.library` 54.2 | firmware variables only; not a disk |
| GPIO | 0x130000 | none | kernel, `p5020sata.device` | reset, power off, disk LED |
| USB 2.0, two controllers | 0x210000, 0x211000 | 60, 61 | `ehci.usbhcd` 53.24 | see [USB Stack](../09_devices/usb_stack.md) |
| SATA, two controllers | 0x220000, 0x221000 | 84, 85 | `p5020sata.device` 54.69 | one port each; see [Block Storage](../09_devices/block_storage.md) |
| PCI Express 1, 2 | 0x200000, 0x201000 | 56, 57 (INTA) | kernel, expansion.library | see [PCI Express](pcie.md) |
| PCI Express 3, 4 | 0x202000, 0x203000 | none | **none found** | the kernel scans controllers 1 and 2 only |
| Frame Manager (Ethernet) | 0x400000 | 112; PHY 19, 17 | `p50x0_eth.device` 52.6 (disk) | needs microcode that the firmware loaded |
| Level 3 cache (CPC) | 0x010000 | none | kernel reads a control register | the firmware sets it up |
| Memory controllers | 0x008000, 0x009000 | none | **none found** | firmware only |
| Local bus | 0x124000 | none | **none found** | device behind it unknown |
| DMA engines 1, 2 | 0x100300, 0x101300 | none | **none found** in this version | `fsldma.resource` in the kernels 54.30 and 54.57, see [below](#unused-hardware) |
| SPI | 0x110000 | none | **none found** | |
| Crypto engine (SEC 4.2), pattern matcher, RAID engine | various | none | **none found** | |
| Queue and Buffer Managers | portals | none | **none found** | the Ethernet driver works without them |

### What Kind of Device Each Block Is

An offset says where a block is, not how it is programmed. This table names the register model of each block that AmigaOS uses, so that you know which manual or which Linux driver describes it. The registers that the system touches during a start, and what it expects to read, are in [What AmigaOS 4 Expects of the Hardware](what_the_system_needs.md).[^models]

| Block | Programming model | Described by |
|---|---|---|
| Interrupt controller | Freescale MPIC, an OpenPIC: global registers, one pair of registers per source, a block per core | Linux `arch/powerpc/sysdev/mpic.c`; [Address Map](address_map.md#interrupt-controller) |
| UART 1 to 4 | 16550-class, byte registers at offsets 0 to 7, input clock 400 MHz (platform clock / 2) | any description of the 16550; Linux `8250` drivers |
| I²C 1 to 4 | Freescale I²C controller with byte registers: address, divider, control, status, data | Linux `i2c-mpc.c` |
| SD card controller | Freescale eSDHC: the SD host controller layout with 32-bit big-endian registers | Linux `sdhci-of-esdhc.c` |
| GPIO | 32 pins, six 32-bit registers: direction, open drain, data, event, mask, edge | Linux `gpio-mpc8xxx.c`; [Reset and Power Off](#reset-and-power-off) |
| USB | EHCI with the Freescale additions (mode, port control); capability registers at offset 0x100 of the block | EHCI specification; Linux `ehci-fsl.c` |
| SATA | Freescale SATA controller, **not AHCI**: command header table in memory, little-endian registers | Linux `sata_fsl.c`; [Block Storage](../09_devices/block_storage.md) |
| PCI Express | Freescale root complex: configuration access through an address and a data register, outbound and inbound windows | Linux `fsl_pci.c`; [PCI Express](pcie.md) |
| Frame Manager | Freescale Frame Manager with dTSEC Ethernet controllers; the AmigaOS driver runs it in "independent mode", without the queue and buffer managers | Linux `fman` drivers for the registers; [SANA-II Drivers](../10_networking/sana2_drivers.md) for the AmigaOS side |

The table is our reading of the register accesses in the drivers and of the Linux drivers for the same chip. It was not checked against the P5020 reference manual, which is not freely available.

### On the Board

Outside the chip there is little for AmigaOS to drive: a clock, two Ethernet transceivers, the SD card, a button and a few GPIO lines. No component was found that reads temperatures or fan speeds.

| Device | Connected to | AmigaOS component | Remarks |
|---|---|---|---|
| Clock chip MCP7941x | I²C bus 3, address 0x6F | `battclock.resource` 54.1 | |
| EEPROMs with board ID and MAC addresses | I²C buses 0 and 3 | **none found** | firmware reads them |
| Memory module data (SPD, Serial Presence Detect) | I²C bus 1 | **none found** | firmware only |
| Two Ethernet transceivers (PHYs, Micrel KSZ90x1) | management bus, addresses 3 and 7 | `p50x0_eth.device` | from [Enhancer Software](../16_updates/enhancer_software.md), not a part of AmigaOS |
| micro SD card | SD controller | `bootsd.resource` | holds firmware and its variables |
| Power button | external interrupt 4 | kernel ("Shutdown Handler") | see below |
| Reset and power-off lines | GPIO 2 and 3 | kernel | see below |
| Disk LED | GPIO 5 | `p5020sata.device` | |
| Status LEDs, temperature warning LED | board logic (CPLD, a programmable logic chip) | **none found** | |
| Temperature and fan sensors | not known | **none found** | |
| Xena (XMOS microcontroller) | not known; the SDK names a local-bus mode | `xena.resource` 53.2, **not loaded** in the examined system | see below |
| Audio | does not exist | drivers for PCI cards | see [AHI Audio](../09_devices/ahi_audio.md) |
| Video | does not exist | `PCIGraphics.card` and a chip driver | see [PCI Express](pcie.md) |

That interrupt 4 is the power button is our conclusion. The kernel's handler for it powers the machine off, and the event is called "power button" in the emulator model; no schematic was available.

---

## Clocks

```mermaid
flowchart LR
    S["System clock<br/>133 MHz"] --> P["Platform clock<br/>800 MHz"]
    S --> C["Cores<br/>2.0 GHz"]
    P --> T["/ 32: time base<br/>25 MHz"]
    P --> D["/ 2: UART, SD<br/>400 MHz"]
    P --> L["/ 16: local bus<br/>50 MHz"]
```

The firmware sets the multipliers from a configuration word on the SD card. The kernel does not measure anything. It takes the platform clock from the data that the firmware passes on and divides it. The boot log shows both steps: `U-Boot bus frequency reported as 800000000`, `Timebase clock select is Platform clock/32`. The system clock of the X5000/40 is 100 MHz.[^clocks]

A wrong value from the firmware would make every timer of the system wrong by the same factor. See [Interrupts and Timers](interrupts_and_timers.md).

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
| card in a PCI or PCI Express slot | `FindDeviceTags()` of expansion.library, see [PCI Drivers](../14_driver_development/pci_drivers.md) | assume bus 0 or a fixed address |
| disk, network, serial port | open the exec device: `p5020sata.device`, `p50x0_eth.device`, `serial.device` | touch the registers behind it |
| I²C chip | `i2c.resource` | drive the controller yourself |
| firmware variables | `nonvolatile.library` | write to the SD card |
| the machine itself | `GetMachineInfoTags()` | compare names of the processor |
| SoC block without a driver | check the machine, then use the address from the chip manual | search it on the PCI bus |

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

Existing drivers do read such registers, after a check. `p50x0_eth.device` first asks `GetCPUInfo()` for the model and then compares the System Version Register: 0x8220xxxx is a P5020, 0x8204xxxx a P5040. Do the same: machine type or CPU model first, register second.[^type]

### 3. Treating X5000/20 and X5000/40 as Equal

The second Ethernet port of the P5040 hangs on a second Frame Manager at offset 0x500000. A driver for the P5020 that assumes one Frame Manager finds only one port there.

### 4. Two Owners for the First Serial Port

The first UART belongs to the kernel's debug output **and** to unit 0 of `serial.device`. Debug messages then appear in the middle of the data of a terminal program. Use the second unit for communication while the kernel writes to the serial port.

### 5. Transferring Results from the Emulator

The emulated board has no switch, no PCI bridge, no EEPROM contents of a real machine and no analog behavior. Unknown registers read as 0 there. A driver that works on it has shown correct logic, not correct timing.

---

## Compared with Other Machines

| | X5000 | AmigaOne XE, SE, Micro-A1 and Pegasos II | Classic Amiga[^compmachines] |
|---|---|---|---|
| Disk, USB, network on the board | inside the SoC, at fixed addresses | mostly on PCI | custom chips, CIAs, Zorro boards |
| How a driver finds them | constant in the driver, after a check of the machine | vendor and device number | autoconfig, fixed addresses |
| Sound and graphics | cards | sound partly on board, graphics card | custom chips |
| Firmware | U-Boot on an SD card | U-Boot or Open Firmware | Kickstart ROM |

If you come from AmigaOS 3.x or Linux:

| Expectation[^complinux] | On the X5000 |
|---|---|
| Custom chips, CIAs, chip memory | none. [Porting map](../00_overview/os4_for_3x_programmers.md) |
| Zorro and AutoConfig | none; PCI through expansion.library |
| Kickstart in ROM | firmware on SD, Kickstart modules on disk. [Boot Overview](../02_boot/boot_overview.md) |
| Linux device tree | the firmware has one for Linux. AmigaOS does not use it; its drivers carry fixed addresses |
| Linux `lspci` numbers | the bus numbering of the firmware; [PCI Express](pcie.md) explains what AmigaOS does with it |

---

## Unused Hardware

**The second core.** Kernel 53.89 runs on one core. See [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md).

**Xena.** The SDK describes `xena.resource` as an allocator with four units: debug port, data bus, interrupt and "lonely bit". The module exists in the Kickstart directory, but its line in the kicklayout of the examined system is commented out. In the file on the X5000 disc the line is active, and the system with exec 54.30 has the resource. It contains no hardware access at all. Programs for the chip need other tools, which were not examined.[^xena]

**DMA engines.** `fsldma.resource` offers `CopyMemDMA()` for the X5000/20, X5000/40 and A1222. Kernel 53.89 does not contain it; the kernels of FE Update 2 (resource 53.4) and FE Update 3 (54.10) do. graphics.library uses it from 54.256 on, `CopyMem()` from kernel 54.57 on and only after [a command](../16_updates/kernel_dos_history.md#dma-in-copymem-is-off-by-default). Open it with `OpenResource()` and have a fallback.[^dma]

---

## What the Firmware Leaves Behind

Several AmigaOS drivers do not initialize their hardware completely. They continue with a state that U-Boot has set up:[^firmware]

| Block | Done by U-Boot | Done by AmigaOS | State that AmigaOS finds and depends on |
|---|---|---|---|
| Memory controllers, level 3 cache | everything | nothing | memory answers; the kernel only prints the cache's control register |
| PCI Express | link training, bus numbers, card addresses | reads and maps them | bus numbers in every bridge, base address registers of every card, three outbound windows per controller: [PCI Express](pcie.md) has the values |
| Ethernet | loads the microcode, starts the ports, sets up the PHYs | rings, addresses, interrupts | not followed register by register; the driver is from Enhancer Software |
| SATA | power-up; detects the boot disk | full initialization of the ports | nothing found: the driver resets each port itself |
| UART 1 | baud rate | debug output on it | the divisor for 115200 baud, 217 at 400 MHz. The kernel never writes it; it sets only UART 2, to 38400 baud (divisor 651) |
| I²C | the clock divider of each bus | address, control and status registers | the divider register, which the kernel never writes |
| GPIO | directions of the pins | sets single pins | direction 0x3C000004 (pins 2, 3, 4, 5 and 29 are outputs), open drain 0x30000000 (pins 2 and 3), data with pins 2 and 3 high; see below |
| Time base | starts the counter of core 0 | reads it | a running time base; the kernel waits on it during the first I²C access |

Pin numbers in this table and in the next section are those of the chip manual and of the firmware: **pin 0 is the most significant bit**, so pin *n* has the mask `0x80000000 >> n`.

So if Ethernet or a PCI card stops working under AmigaOS after an update of the firmware or a change of its variables, the cause can lie before the kernel. [Firmware and amigaboot](../02_boot/firmware_and_amigaboot.md) describes this stage.

### Reset and Power Off

`ColdReboot()` ends in the kernel function that sets GPIO 2 to its active level; board logic then resets the machine. Power off works the same way with GPIO 3. The kernel's "Shutdown Handler", an interrupt server on virtual IRQ 20, does this when the interrupt arrives. A program must never write to the GPIO registers: the word that holds the disk LED also holds the reset line.

Both lines are **active low**, and all three share the data register:[^gpiobits]

| Function | Pin | Mask | Register writes, in this order | Active level |
|---|---|---|---|---|
| Reset | 2 | 0x20000000 | direction (0x130000): set the bit; open drain (0x130004): clear the bit; data (0x130008): clear the bit | 0 |
| Power off | 3 | 0x10000000 | data (0x130008): clear the bit, then an endless loop | 0 |
| Disk LED | 5 | 0x04000000 | once: set the bit in direction and in open drain. Then data: set the bit for on, clear it for off | 1 |

Every write is a read of the whole word, a change of one bit and a write of the whole word. Power off does not touch direction and open drain at all: it relies on the firmware having made pin 3 an output. A machine model that starts without the firmware must preset the three registers with the values of the table above, or the first access of the SATA driver to the LED writes zeros over the reset and power-off bits.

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
    G2 --> BL["Board logic"]
    G3 --> BL
    BL --> RS["Machine resets<br/>or switches off"]
```

*Three writers, one register word. A program that writes a whole word there to change one line also sets the other two.*

### The SD Card

The card is the ROM of the machine and has no file system. Firmware, its variables and the first boot stage lie at fixed block numbers. AmigaOS uses it only for variables: `nonvolatile.library` accesses the U-Boot environment through `bootsd.resource`. The card does not appear as a disk.

---

## What Is Not Known

- What is connected to the two chip selects of the local bus, for which the firmware opens windows. The board logic that drives the status LEDs is one candidate; no access by AmigaOS was seen.
- Which USB connector belongs to which of the two controllers.
- The purpose of GPIO 4 and 29, which the firmware sets as outputs.
- Whether the kernels of Update 3 serve more of the blocks that 53.89 ignores than the [DMA engines](#unused-hardware).

---

## References

- [wiki.amiga.org: X5000, archived copy](https://web.archive.org/web/20261013145933/https://wiki.amiga.org/index.php?title=X5000): connectors, revisions, LEDs, SD card
- [amigaos.net: AmigaOne X5000](https://www.amigaos.net/hardware/133/amigaone-x5000)
- [minQEMU](https://github.com/derfsss/minQEMU), `docs/lspci-real-x5000-vvv.txt`: PCI listing of a real X5000/20
- x5000-emu, `docs/x5000-peripherals.md`, `docs/x5000-machine.md`, `docs/os4-pcie.md`
- Freescale, *P5020 QorIQ Integrated Processor* data sheet
- SDK 54.25: `expansion/expansion.h`; autodocs `expansion.doc`, `fsldmares.doc`, `xenares.doc`

## See Also

- [PowerPC for AmigaOS 4](powerpc_for_os4.md): the e5500 core
- [Address Map](address_map.md): where everything lies
- [What AmigaOS 4 Expects of the Hardware](what_the_system_needs.md): what the boot touches in each block, and what happens when a block is missing
- [Interrupts and Timers](interrupts_and_timers.md): the interrupt numbers of the tables
- [Driver Models](../14_driver_development/driver_models.md): how drivers are bound to such devices
- [Hardware Platforms](../00_overview/hardware_platforms.md): the other AmigaOS 4 machines
- [AmigaOne X1000](amigaone_x1000.md), [Sam460ex](sam460ex.md), [Pegasos II](pegasos2.md): the same view of three other boards
- [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md): which part of a hung system still runs

[^fixed]: Disassembly of kernel and drivers; x5000-emu, `docs/x5000-peripherals.md` §1.2.
[^board]: Cores, clocks, memory and board revisions from the [X5000 page of wiki.amiga.org](https://web.archive.org/web/20261013145933/https://wiki.amiga.org/index.php?title=X5000). Level 2 cache of the P5020 from its data sheet, confirmed in the running system; Frame Managers from x5000-emu, `docs/x5000-peripherals.md` §10; machine types from `expansion/expansion.h`.
[^type]: Disassembly of both kernels and of `p50x0_eth.device`; x5000-emu, `docs/x5000-peripherals.md` §13 and §10.2.
[^order]: x5000-emu, `docs/x5000-peripherals.md` §3.2, §4.2 and §9.2. The read from user mode was tried on the emulated X5000.
[^blocks]: Disassembly of kernel 53.89 and the drivers named; x5000-emu, `docs/x5000-peripherals.md` §1.3 and §3 to §13. The LEDs and their board logic are described on wiki.amiga.org.
[^slots]: [wiki.amiga.org](https://web.archive.org/web/20261013145933/https://wiki.amiga.org/index.php?title=X5000) and [amigaos.net](https://www.amigaos.net/hardware/133/amigaone-x5000).
[^lspci]: `docs/lspci-real-x5000-vvv.txt` in [minQEMU](https://github.com/derfsss/minQEMU), made with `lspci`.
[^clocks]: Boot log of the emulated X5000. The clock of the X5000/40 comes from the U-Boot board file, cited in x5000-emu, `docs/x5000-peripherals.md`.
[^firmware]: x5000-emu, `docs/x5000-peripherals.md` §3, §6, §9 and §10; reset and power off in §6.3 and §6.4. UART divisors: §3.3, from the kernel's divisor function and the U-Boot configuration. I²C divider: §4.3, from a trace of all register accesses of a boot. GPIO values: U-Boot board file, cited in §6.2. Time base: §11.2 and §4.4. The use of the SD card is also described on wiki.amiga.org.
[^gpiobits]: Disassembly: reset in `kernel.debug` 53.89 at 0x010089D0 to 0x01008A14, power off at 0x0100BC5C to 0x0100BC74, LED in `p5020sata.device` 54.69 at 0x01015B34 to 0x01015B88. The active levels also follow from the Linux device tree of the P5040 board (`gpio-poweroff` and `gpio-restart` marked active low, LED active high). x5000-emu, `docs/x5000-peripherals.md` §6. On the emulated board `C:Reboot` and the power button were tried and reached these pins.
[^models]: Register accesses in the disassembled kernel 53.89 and drivers, compared with the Linux drivers named; x5000-emu, `docs/x5000-peripherals.md` §2 to §10. Clock of the UARTs: §3.3. Independent mode: §10.2.
[^xena]: `xenares.doc`; the missing hardware access from the disassembly of `xena.resource` 53.2.
[^dma]: Purpose and machines from `fsldmares.doc`, versions from the kernel files.
[^compmachines]: Classic Amiga: [Amiga Hardware Reference Manual](http://amigadev.elowar.com/read/ADCD_2.1/Hardware_Manual_guide/node0000.html) and `expansion.doc` of the [NDK 3.2](https://aminet.net/dev/misc/NDK3.2.lha). The other machines: [Hardware Platforms](../00_overview/hardware_platforms.md).
[^complinux]: Linux: [`cyrus_p5020.dts`](https://github.com/torvalds/linux/blob/master/arch/powerpc/boot/dts/fsl/cyrus_p5020.dts), the device tree of this board, and [lspci(8)](https://man7.org/linux/man-pages/man8/lspci.8.html). AmigaOS: the chapters linked in the table and the footnotes above.
