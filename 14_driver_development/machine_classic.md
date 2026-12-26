[← Home](../README.md) · [Driver Development](README.md)

# Programming a Classic Amiga — Chip Memory, Interrupts, 68k Drivers

<!-- type: concept -->

> **Applies to**: AmigaOS 4.0 for Classic (kernel 52.15) to 4.1 FE Update 3 (kernel 54.57) on BlizzardPPC and CyberStormPPC

## Overview

A *Classic Amiga* is one of the original Commodore machines, here an Amiga 1200, 3000 or 4000 with a PowerPC accelerator card, on which AmigaOS 4 can run. Unlike the machines built for AmigaOS 4, it still has the hardware that made the Amiga famous: the **custom chips** for graphics, sound and disk DMA, the CIA chips for timers and ports, and Zorro slots for expansion boards, some of them with a PCI bus board. The PowerPC reaches all of this over the mainboard bus or a connector of the accelerator board. This article explains how programs and drivers reach that hardware under AmigaOS 4.

Most programs need none of this, because Intuition, graphics.library and the sound system AHI hide the difference. You need it if you write a driver, play samples through the sound chip Paula, or move many pixels. Then you have to know which memory the chips can read, who calls an interrupt server, and how slow the buses are.

The usual mistake shows why. A program allocates a sound sample as shared memory, hands it to `audio.device`, and plays it without trouble on an AmigaOne X5000. On a Classic Amiga the same code points Paula at memory that Paula cannot address. The X5000 has no Paula; its `audio.device` copies the data to AHI and accepts any memory. On the Classic machine the chip is real, and so are its limits.

The machine itself, with its two accelerator cards, buses and addresses, is described in [Classic Amiga with a PowerPC Card](../01_hardware/classic/classic_powerpc.md). How the PowerPC takes over the computer, and what happens to accelerator, mainboard and Zorro memory, is the subject of [Classic Amiga: Start and Memory](../02_boot/classic_start_and_memory.md). In this article "the running system" is an **emulated** Amiga 4000 with CyberStormPPC, and everything about the BlizzardPPC was read from code.[^emu] Programming of the custom chips themselves belongs to [amiga-bootcamp](https://github.com/alfishe/amiga-bootcamp).

---

## When to Write Code for This Platform

For most programs the answer is never. What helps the users of such a machine is modest use of memory and of the bus. The table shows for each task whether special code is needed, and whether it still works on other machines.

| Task | Approach on a Classic machine | Portable to PowerPC-only machines |
|---|---|---|
| Application with a window | nothing special: Intuition, graphics.library, ReAction | yes |
| Sound | AHI; the user chooses Paula or a card | yes |
| Fast graphics | bitmaps in video memory, compositing with a software path | yes |
| Copper effects, sprites, audio modulation | custom chips, after the test for `classic.customchips`. The rules are documented; native code that writes to the chips [was not written or run here](#chip-registers-from-native-code) | no |
| Zorro board driver | expansion.library, interrupt server on `INTB_PORTS` | no |
| PCI card driver | the same interfaces as on an AmigaOne, short interrupt server | yes, if it does not assume a fast bus |
| Moving work to the 68k processor | not possible: it is in reset | – |

---

## Example: Asking About the Machine

One binary runs on all AmigaOS 4 machines, so a program that wants the custom chips has to ask for them. The feature string of expansion.library has the answer. In short:

```c fragment
CONST_STRPTR features = "";
IExpansion->GetMachineInfoTags(GMIT_Extensions, &features, TAG_DONE);
BOOL chips = strstr(features, "classic.customchips") != NULL;
```

The complete program compares whole words in the string, allocates chip memory only if there are chips, and lists the Zorro boards.

```c
#include <exec/exec.h>
#include <expansion/expansion.h>
#include <libraries/configregs.h>
#include <libraries/configvars.h>
#include <proto/exec.h>
#include <proto/expansion.h>

#include <stdio.h>
#include <string.h>

/* The feature string is a list of words with spaces between them. */
static BOOL has_feature(CONST_STRPTR list, CONST_STRPTR word)
{
    size_t len = strlen(word);
    const char *p = list;

    while ((p = strstr(p, word)) != NULL)
    {
        BOOL starts = (p == list) || (p[-1] == ' ');
        BOOL ends = (p[len] == '\0') || (p[len] == ' ');

        if (starts && ends)
            return TRUE;
        p += len;
    }
    return FALSE;
}

int main(void)
{
    struct Library *ExpansionBase;
    struct ExpansionIFace *IExpansion;
    int rc = 20;

    ExpansionBase = IExec->OpenLibrary("expansion.library", 50);
    if (ExpansionBase == NULL)
    {
        printf("expansion.library V50 is missing\n");
        return rc;
    }

    IExpansion = (struct ExpansionIFace *)
        IExec->GetInterface(ExpansionBase, "main", 1, NULL);
    if (IExpansion != NULL)
    {
        uint32 machine = MACHINETYPE_UNKNOWN;
        CONST_STRPTR name = "unknown", features = "";
        struct ConfigDev *cd = NULL;
        uint32 boards = 0;

        IExpansion->GetMachineInfoTags(
            GMIT_Machine,       &machine,
            GMIT_MachineString, &name,
            GMIT_Extensions,    &features,
            TAG_DONE);
        printf("%s (type %lu)\nfeatures: %s\n", name, machine, features);

        if (has_feature(features, "classic.customchips"))
        {
            /* Paula, blitter and copper read only this memory.
               AllocMem() is marked as deprecated, but it is the call
               for which MEMF_CHIP is documented. */
            APTR chip = IExec->AllocMem(1024, MEMF_CHIP | MEMF_CLEAR);

            printf("custom chips: %s\n", chip ? "chip memory allocated"
                                              : "no chip memory left");
            if (chip != NULL)
                IExec->FreeMem(chip, 1024);
        }
        else
            printf("no custom chips: do not touch 0xDFF000 or 0xBFE001\n");

        while ((cd = IExpansion->FindConfigDev(cd, -1, -1)) != NULL)
        {
            printf("Zorro board %u/%u at %p, %lu bytes%s\n",
                   cd->cd_Rom.er_Manufacturer, cd->cd_Rom.er_Product,
                   cd->cd_BoardAddr, (uint32)cd->cd_BoardSize,
                   (cd->cd_Rom.er_Type & ERTF_MEMLIST) ? ", memory" : "");
            boards++;
        }
        printf("%lu Zorro boards\n", boards);
        IExec->DropInterface((struct Interface *)IExpansion);
        rc = 0;
    }

    IExec->CloseLibrary(ExpansionBase);
    return rc;
}
```

On the Classic system with 53.70:

```text
CyberStormPPC/A4000 (type 2)
features: bus.zorro bus.pci classic.aga classic.ecs classic.ocs classic.customchips
custom chips: chip memory allocated
Zorro board 6502/1 at 0xe90000, 65536 bytes
Zorro board 2011/83 at 0x40000000, 268435456 bytes, memory
2 Zorro boards
```

Board 6502/1 belongs to the emulator. On the X5000 with exec 54.30:

```text
AmigaOne X5000/20 (type 9)
features: bus.pci bus.pcie
no custom chips: do not touch 0xDFF000 or 0xBFE001
0 Zorro boards
```

The feature string of a Classic machine is a constant of the kernel, so it can be wrong:[^features]

| Machine | String |
|---|---|
| A1200, A4000, A4000T | `bus.zorro bus.pci classic.aga classic.ecs classic.ocs classic.customchips` |
| A3000 | `bus.zorro bus.pci classic.ecs classic.ocs classic.customchips` |

The kernels 52.15 and 53.16 have only the first string, so an A3000 with these versions claims to have AGA. And `bus.pci` is always present, also on a machine like the one above, which has no PCI bus: look for a card with `FindDevice()` instead.

---

## What the Kernel Reports About the Processor

Answers of exec 53.70 on the emulated 604e. Clock rates are missing on purpose: `GetCPUInfoTags()` gave another number at each start, because the emulated clock follows the host.[^emu]

| Question | Answer |
|---|---|
| `GCIT_ModelString`, `GCIT_Family`, `GCIT_Extensions` | `604e`, 1 (`CPUFAMILY_60X`), `performancemonitor` |
| `GCIT_CacheLineSize`, L1, L2 | 32, 32,768, 0 |
| `GCIT_VectorUnit` | 0 |
| `AttnFlags`, `VBlankFrequency` | 0x8213, 50 |
| FPU | on from the first instruction of a task; start contents are [random in some tasks](../17_powerpc/floating_point_and_vectors.md#the-kernel-and-the-fpu-registers) |
| Trap handlers | [work for all classes](../17_powerpc/exceptions_and_privilege.md#the-program-exception), unlike on the X5000 |
| Performance monitor | present, but [`CounterGet()` ends in an exception](../17_powerpc/performance.md#rules-of-the-resource) |

---

## Chip Memory Is Real Here

Chip memory is the part of the RAM that the custom chips can address, at most 2 MB. Only chip memory works for Paula, the blitter, the display of the custom chips and the floppy controller. `MEMF_CHIP` is therefore not obsolete on this platform, although it is everywhere else: the autodoc makes it mandatory for data of the custom chips and turns it into `MEMF_SHARED` on other machines.

The flag works with one call only. `AllocMem()` returns chip memory; the modern `AllocVecTags()` refuses it, here as on every other machine:[^chip]

| Call | Result |
|---|---|
| `AllocMem(n, MEMF_CHIP)`, also with `MEMF_FAST` added | chip memory, `TypeOfMem()` 0x0703 |
| `AllocVecTags(n, AVT_Type, MEMF_CHIP, ...)` | **NULL**, as on every other machine (53.70) |
| `AllocMem(n, MEMF_24BITDMA)`, `MEMF_LOCAL` | ordinary memory, although chip memory has both flags |
| `TypeOfMem()` of ordinary memory | 0x180D: the bit of `MEMF_CHIP` is clear. On the X5000, Pegasos II and Sam460ex it is 0x180F |

The kernel keeps chip RAM apart from everything else. It maps it from 0x3000 with the same virtual and physical address and adds it as a memory list of its own, "chip memory", with the attributes 0x703 (`MEMF_PUBLIC`, `MEMF_CHIP`, `MEMF_LOCAL`, `MEMF_24BITDMA`, `MEMF_KICK`) and priority −20. In the running system it is the only such list, 0x3020 to 0x200000, 2,084,832 bytes.

The memory is mapped without a cache, so CPU access is slow for two reasons: the bus and the missing cache.

---

## Interrupts: Custom Chip Sources and 68k Servers

A driver on the X5000 deals with an interrupt controller inside the processor chip. Here the six interrupt levels of the 68000 are still in use, and the PowerPC kernel does what the 68k did: it finds the source in the custom chip registers and calls a vector in `ExecBase`.[^irq]

```mermaid
flowchart TD
    A["External interrupt<br/>of the PowerPC"] --> B["Board register 0xF60030:<br/>level 1 to 6"]
    B --> C["INTENAR and INTREQR:<br/>which source?"]
    C --> D["Vector in ExecBase,<br/>e.g. 3 = PORTS"]
    D --> E{"Is the code of<br/>the server native?"}
    E -->|"yes"| F["Call it"]
    E -->|"no"| G["Run it in the 68k emulator<br/>with A0, A1, A5, A6 set"]
```

*The way of an interrupt from the chips to a server, as read in kernel 53.16.*

The vectors are the known ones: serial port, disk, soft interrupt, `PORTS`, copper, vertical blank, blitter, four audio channels, `EXTER`. On the X5000 the first 16 numbers are kept free for this scheme, and only the vertical blank is imitated by a timer; see [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md#interrupt-numbers).

Many drivers for Zorro boards are 68k code, and their servers still work. The kernel runs them in the emulator inside the interrupt, with the register contents that a 68k server expects: `A0` = 0xDFF000, `A1` = data, `A5` = code, `A6` = `SysBase`. This is not a rare case: some of the system's own servers are 68k code and share a chain with native ones. In the running system `ciaa.resource`, `cybppc.device` and the server "AT-IDE" of the IDE driver all sat on the number 3. "AT-IDE" and the vectors of `disk.resource` (1 and 12) and graphics.library (6) were 68k code; those of `ciaa.resource`, `cybppc.device` and `audio.device` were native.

### The Cost of `Disable()`

On other machines, `Disable()` changes one bit in a processor register. The Classic kernel first writes 0x4000 to INTENA at 0xDFF09A and orders the store with `eieio` and `sync`, then clears that bit; `Enable()` writes 0xC000. An outermost pair costs two accesses to the custom chips, whatever the clock rate of the CPU is. A nested `Disable()` writes again, a nested `Enable()` does not. `Forbid()` leaves the chips alone.

We have not measured the time. But the rule "do not use `Disable()` as a cheap lock" has a second reason here, and [Synchronization](../03_exec/synchronization.md) lists the alternatives.[^disable]

---

## Chip Registers from Native Code

The registers of the custom chips and the CIAs are at their old addresses, 0xDFF000 and 0xBFE001/0xBFD000, and the headers `hardware/custom.h` and `hardware/cia.h` of the SDK still describe them. Native code can use these structures through a `volatile` pointer, once the test for `classic.customchips` has passed. That much was seen: a native program read both ranges in the running system.

What follows from there is a mixture of documented rules and things nobody tried for this knowledge base. **No native program that writes to the chips or installs a chip interrupt was written or run here**, so take the right column as the state of the documentation, not as experience:[^native]

| Question | What the SDK and the kernels say | Tried here |
|---|---|---|
| How to address a register | `volatile struct Custom *` at 0xDFF000, `volatile struct CIA *` at 0xBFE001 and 0xBFD000; the fields are big-endian 16-bit and 8-bit registers, so no byte swapping | reading: yes. Writing: no |
| Must writes be ordered? | the pages are mapped without a cache, which keeps the processor from merging or reordering the stores of one program in practice; the kernel still puts `eieio` and `sync` behind its own write to INTENA ([above](#the-cost-of-disable)). Where a write must have taken effect before the next instruction, do the same with `__asm__("eieio")` | no |
| Who owns the chips | the arbitration of AmigaOS 3.x is still in the SDK: `OwnBlitter()` and `DisownBlitter()` of graphics.library, channel allocation through `audio.device`, `misc.resource` for the serial and parallel registers, `potgo.resource`, `disk.resource`, and `cia.resource` with `AddICRVector()` for the CIA timers. The autodoc of `cia.resource` still says never to assume that any CIA hardware is free. The system uses the chips itself here: `ciaa.resource`, `audio.device` and graphics.library had servers installed in the running system | no call of these was run from native code |
| Handler for a CIA or audio interrupt | `AddICRVector()` and `SetIntVector()` take a `struct Interrupt`. For a native server the kernel calls `is_Code` with the context, `ExecBase` and `is_Data`, as on every machine ([Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md)). Whether a native handler installed through `cia.resource` is called the same way is **not documented**: the autodoc text is the one of 3.x and describes 68k registers | no |

So the approach is documented but untested here. If you need a CIA timer, prefer `timer.device`; if you need sound, prefer AHI or `audio.device`. What remains for direct access is what no device offers: copper lists, sprites, audio modulation.

The smallest safe use is a read. This program prints the position of the video beam twice; it touches nothing that has an owner and so needs no arbitration:

```c
#include <exec/exec.h>
#include <expansion/expansion.h>
#include <hardware/custom.h>
#include <proto/exec.h>
#include <proto/expansion.h>

#include <stdio.h>
#include <string.h>

/* TRUE if the list of words contains exactly this word. */
static BOOL has_word(CONST_STRPTR list, CONST_STRPTR word)
{
    size_t len = strlen(word);

    for (CONST_STRPTR p = strstr(list, word); p != NULL;
         p = strstr(p + 1, word))
        if ((p == list || p[-1] == ' ') && (p[len] == ' ' || p[len] == 0))
            return TRUE;
    return FALSE;
}

/* The line counter: bit 0 of VPOSR is its highest bit, the upper
   byte of VHPOSR the lower eight. */
static uint32 beam_line(volatile struct Custom *custom)
{
    uint32 high = custom->vposr & 1;
    uint32 low = custom->vhposr >> 8;

    return (high << 8) | low;
}

int main(void)
{
    int rc = 20;
    struct Library *base = IExec->OpenLibrary("expansion.library", 53);
    struct ExpansionIFace *iexp = NULL;

    if (base != NULL)
        iexp = (struct ExpansionIFace *)
            IExec->GetInterface(base, "main", 1, NULL);
    if (iexp != NULL)
    {
        CONST_STRPTR features = NULL;

        iexp->GetMachineInfoTags(GMIT_Extensions, &features, TAG_DONE);
        if (features != NULL && has_word(features, "classic.customchips"))
        {
            volatile struct Custom *custom =
                (volatile struct Custom *)0xDFF000;

            printf("beam at line %lu\n", beam_line(custom));
            printf("beam at line %lu\n", beam_line(custom));
            rc = 0;
        }
        else
        {
            printf("no custom chips: nothing read\n");
            rc = 5;
        }
        IExec->DropInterface((struct Interface *)iexp);
    }
    if (base != NULL)
        IExec->CloseLibrary(base);
    return rc;
}
```

The program compiles against SDK 54.25; it was not run.

---

## Old Drivers Run in Emulation

The Kickstart of the FE disc for Classic has the same dos, graphics, Intuition and USB stack modules as the Pegasos II and Sam460ex discs of 2014, see [The Three Discs of 2014](../16_updates/final_edition_and_update1.md#the-three-discs-of-2014-are-not-the-same). Below them, many hardware drivers are still 68k code in HUNK files: the floppy, the on-board IDE, the serial port, the Zorro graphics cards. They run in emulation, also during boot. The SCSI of the CyberStorm, `audio.device` and everything for PCI are native. The full list is in [Drivers on the Final Edition Disc](#drivers-on-the-final-edition-disc).[^drivers]

The mixture works because the system emulates the processor and not the machine ([68k Code and Petunia](../04_executables/petunia_68k.md)): a 68k driver that writes to 0xDFF000 or to a Zorro board reaches the real hardware here. On an X5000 the same driver file could presumably be loaded and would find nothing.

### Graphics

Three paths exist side by side:

1. **Custom chips.** Planar bitmaps in chip memory, displayed by the Amiga chips. graphics.library calls the 68k module for these functions. The blitter can be switched off in favor of CPU routines with `GCTRL_SetDisableAmigaBlitter`; the default leaves it on.
2. **Zorro and local bus cards**, with the 68k drivers of Picasso96 or the driver for the Permedia 2.
3. **PCI cards** behind a bus board, with the same drivers as on an AmigaOne. Only a Radeon accelerates compositing here; `CompositeTags()` has a software path for the rest. There is no `RadeonHD.chip` on the disc.

A PCI graphics card has a BIOS (Basic Input/Output System) written for x86 processors, and no PC firmware has executed it. The Kickstart contains `x86emu.resource`, and the kernel uses it to run the initialization of the card.[^graphics]

```mermaid
flowchart LR
    P["Program"] --> G["graphics.library"]
    G --> M["68k module for the chip functions,<br/>run in emulation"]
    M --> CC["Custom chips:<br/>planar bitmaps in chip memory"]
    G --> Z["68k drivers of Picasso96,<br/>or the Permedia 2 driver"]
    Z --> ZC["Zorro and local bus cards"]
    G --> N["Native drivers,<br/>the same as on an AmigaOne"]
    N --> BB["PCI bus board"]
    BB --> PC["PCI card;<br/>only a Radeon accelerates compositing"]
    X["x86emu.resource:<br/>runs the BIOS of the card at start"] -.-> PC
```

*One library, three ways to a picture. The upper two pass through 68k code; the lowest is native but crosses the bus board, whose speed is given in [Buses and Slots](../01_hardware/classic/classic_powerpc.md#buses-and-slots).*

### Sound

Programs reach Paula in two ways: directly, or through AHI (Audio Hardware Interface). `audio.device` 53.2 accesses the registers at 0xDFF000 itself. On a machine without custom chips, a later version (53.3) first asks for the feature string and passes the sound to AHI; see [audio.device without Paula](../09_devices/ahi_audio.md#audiodevice-without-paula).

For AHI programs, Paula is one more card: the mode file `PAULA` offers 8-bit modes and calibrated 14-bit modes, made from pairs of 8-bit channels. A PCI sound card with the ESS Solo-1 chip is the other supported choice, through a driver in `Storage`.

### Swap Space on the IDE Disk

The sources disagree. The 68k IDE driver was written when an address was an address, so paging needed a patch. Version 1.4 of the PowerPC patch came with 4.1 Update 4, for the A1200, A4000 and A4000T; see [4.0 to Update 6](../16_updates/os40_to_update6.md#update-4-december-2011). The FE disc has it only in the drawer and the Kicklayout of the A1200, and why the other two lost it is not stated.

The FAQ of 2014, however, restricts swap partitions to `cybppc.device` and the `sii` drivers. Which one is right for the IDE port was not tested; a partition at `cybppc.device` worked as swap space.

---

## PCI Bus Boards

PCI cards sit behind a bus board: a Mediator, a Prometheus, a Firestorm or a G-REX. The Mediator and the Prometheus reach about 8 to 10 MB/s according to the publisher, so a full screen drawn from main memory gets about three frames per second. The speeds of all buses and the attachment of the boards are in [Buses and Slots](../01_hardware/classic/classic_powerpc.md#buses-and-slots); this section has what a driver meets.[^buses]

### The Sliding PCI Window of the Mediator

Behind the Mediator of the A1200 only a part of the PCI space is visible at once. The kernel registers an area named "Mediator Window Slider" with a fault handler of its own. An access outside the current window raises a data exception; the handler writes the new window position to the bus board, changes the segment mapping, and reports the fault as handled, so that the instruction can repeat.

```mermaid
sequenceDiagram
    participant D as Driver
    participant C as CPU
    participant H as Fault handler of the<br/>"Mediator Window Slider"
    participant M as Mediator 1200
    D->>C: access inside the current window
    C->>M: reaches the PCI card
    D->>C: access outside the current window
    C->>H: data exception
    H->>M: write the new window position
    Note over H: change the segment mapping,<br/>report the fault as handled
    H-->>C: return from the exception
    C->>M: the same instruction repeats and reaches the card
```

*The driver never sees the detour; it only pays for it.*

For drivers the whole PCI space seems present. The price is an exception each time an access changes to another window, so work on one region at a time and do not alternate between two distant ones.

### PCI Interrupts Share One Line

The interrupt functions for the Mediator, the Prometheus and the Firestorm, another bus board, all return the constant 3 (`PORTS`). Every server on this chain is called for each interrupt of any card, so a driver must check its own device first and quickly return 0. The rule is the same as in [PCI drivers](pci_drivers.md); here it is hit all the time.

### The G-REX Is Experimental

Kernel 53.70 has a driver, enabled by the kernel option `GREX`; the kernels of 4.1 Updates 3 to 5 do not have the option. According to the FAQ no documentation of the board's setup was available, and only the Voodoo 3 and a network card with the RTL8029 are supported on it.

Without the driver, a G-REX in the local slot can stop the start: the detection of the CyberVision PPC and BlizzardVision PPC crashes with it. The option `IgnoreCVPPC` skips that code.

---

## Best Practices

1. Ask for `classic.customchips` before you touch a chip register or allocate chip memory.
2. Allocate chip memory with `AllocMem()` and `MEMF_CHIP`, and only as much as the chips need.
3. Use AHI for sound and leave the choice of the output to the user.
4. Keep pixels on the graphics card; do not read them back.
5. Check your own board first in an interrupt server, and return 0 at once if it is not the source.
6. Work on one region of PCI memory at a time.
7. Lock data between tasks with a mutex, not with `Disable()`.

---

## Pitfalls

### 1. The 3.x Test for Custom Chips

```c fragment
/* WRONG: all three are true on an AmigaOne X5000 */
if (IExec->AvailMem(MEMF_CHIP) > 0) ...
if (IExec->TypeOfMem(buffer) & MEMF_CHIP) ...
if (GfxBase->ChipRevBits0 & GFXF_AA_ALICE) ...
```

These answers keep old programs running. They say nothing about the hardware. On the emulated X5000, `AvailMem(MEMF_CHIP | MEMF_TOTAL)` returned 2,147,479,552, and `TypeOfMem()` gave 0x180F for a block from `AllocMem()`, with the bit of `MEMF_CHIP` set. `ChipRevBits0` was 0x1F, the value of a complete AGA chip set, there and on the emulated Pegasos II, Sam460ex and Classic alike.[^chiptest]

Look for the word `classic.customchips` in `GMIT_Extensions` instead, as in the [example](#example-asking-about-the-machine). The autodoc also warns against the shortcut through the machine type: an extension or an emulation may provide the chips on another machine.

### 2. The Sample in Ordinary Memory

```c fragment
/* WRONG on Classic: MEMF_SHARED is accelerator memory */
UBYTE *sample = IExec->AllocVecTags(size, AVT_Type, MEMF_SHARED, TAG_DONE);
```

The chips cannot address this memory. A chip that uses the lower address bits should read whatever is in chip RAM there; this is a conclusion, not a test. Use AHI, which owns the buffers. For direct use of `audio.device` on a Classic machine, allocate with `MEMF_CHIP`:

```c fragment
/* Right on Classic, also accepted elsewhere */
UBYTE *sample = IExec->AllocMem(size, MEMF_CHIP);
/* ... */
IExec->FreeMem(sample, size);
```

### 3. Performance Judged on the X5000

A loop that reads back pixels, a lock with `Disable()`, a table of 200 MB: all three pass a test on an X5000. On a Classic machine the first waits for Zorro, the second for the custom chips, and the third is larger than the memory. The FE needs only 128 MB ([Hyperion](https://www.hyperion-entertainment.com/index.php/where-to-buy/direct-downloads/174-amigaos-41-final-edition-for-classic)).

### 4. Expectations From AmigaOS 3.x

- **"The hardware is the same, so my hardware tricks work."** The registers are there, but the system uses virtual memory. The address of an ordinary buffer is not a physical address, `Forbid()` does not reserve the blitter, and code that depends on 68k timing runs in a translator.
- **"The registers are protected now."** They are not: a program could read 0xDFF000 and 0xBFE000, and the attributes of these pages allow writing too.

---

## Compared with the X5000 and AmigaOS 3.x

| Subject[^comp3x] | Classic Amiga, AmigaOS 4 | X5000, AmigaOS 4 | Classic Amiga, AmigaOS 3.x |
|---|---|---|---|
| `MEMF_CHIP` | real chip memory, through `AllocMem()` only | treated as `MEMF_SHARED` | real chip memory |
| Interrupt numbers 0 to 15 | sources of the custom chips | only the vertical blank, imitated by a timer | sources of the custom chips |
| 68k interrupt servers | run in the emulator, inside the interrupt | nothing calls them for hardware | run directly |
| Sound | Paula or a card | a card, through AHI | Paula, or AHI as an add-on |
| Expansion | Zorro, PCI bus boards | PCI Express, PCI | Zorro, PCI bus boards |
| `Disable()` | two accesses to the custom chips | one bit in a processor register | one access to the custom chips |
| Addresses | virtual | virtual | physical |

The arrangement resembles a Linux kernel on an old PC with ISA cards: a modern memory system on top, and below it devices with a small DMA range (compare `GFP_DMA`) and shared interrupt lines. The comparison ends at the drivers: many of those used here are 68k code and run in the emulator.

---

## Drivers on the Final Edition Disc

The table lists what is on the disc, not what was tested.[^drivers]

| Device | Module on the FE disc | Code |
|---|---|---|
| On-board IDE of the A1200 | `scsi.device` 52.5 (2007) with a patch `scsi.device_ppc` 1.4 (2010) | 68k + PowerPC |
| On-board IDE of the A4000 and A4000T | `scsi.device` 52.5 (2007); the patch is not on this disc | 68k |
| Floppy | `trackdisk.device` 52.3, `disk.resource` 52.1 | 68k |
| PCMCIA slot of the A1200 | `card.resource` 52.1, `carddisk.device` 52.2 | 68k |
| Display of the custom chips | `graphics68k.kmod` 52.1 | 68k |
| Zorro graphics cards (CyberVision, Picasso, Piccolo and others) | 12 card and 8 chip drivers of 2007 | 68k |
| Serial port | `serial.device` 52.1 | 68k |
| Paula through AHI | `paula.audio` 4.33 | 68k |
| Paula through `audio.device` | `audio.device` 53.2 | PowerPC |
| Parallel port | `parallel.device` 52.1 | PowerPC |
| SCSI of the CyberStorm | `cybppc.device` 53.2 | PowerPC |
| CyberVision PPC, BlizzardVision PPC | `CVisionPPC.card` 2.9, `3DLabsPermedia2.chip` 7.33 | PowerPC |
| PCI graphics cards | `PCIGraphics.card` 53.9, `ATIRadeon.chip` 53.28, `3dfxVoodoo.chip` 7.27 | PowerPC |
| PCI SATA and IDE cards | four `sii…ide.device` 53.20 | PowerPC |
| USB on the clock port | `highway.usbhcd` 1.7 (2004), the only host driver | PowerPC |

Some hardware has no driver. According to the FAQ this holds for SCSI on the BlizzardPPC, the on-board SCSI of the A4000T and the Fastlane Z3. For the on-board SCSI of the A3000 the Kicklayout has only a line that is commented out, and the disc has no such file.

---

## Unknown or Not Tested

- **PCI, USB and graphics cards.** The emulated machine has no PCI bus, no USB and no card of another graphics chip. What is said about them comes from code and documents.
- **Speed.** No bus and no lock was measured on a real board.
- **`BindDrivers`**, which starts the drivers of Zorro boards from the start script, did not work correctly on Classic machines for a long time; the change log of FE Update 3 states the repair. Which boards were affected is not said.

---

## References

- FE disc for Classic (53.71): Kickstart modules, Kicklayouts, installation documents, Classic FAQ 3.4
- 4.1 Update 4 archive: patch for the IDE driver; FE Update 1 archive: `BootLoader.doc`; FE Update 3 archive: change log
- Kernels for Classic 52.15, 53.16 (with symbols), 53.70, 53.89, 54.57: disassembly
- SDK 54.25: `expansion/expansion.h`, `exec/memory.h`, `graphics/gfxbase.h`; autodocs `expansion.doc/GetMachineInfo`, `exec.doc/AllocMem`, `graphics.doc/GraphicsControlTagList`

## See Also

- [Classic Amiga with a PowerPC Card](../01_hardware/classic/classic_powerpc.md): the two cards, buses, board registers and address map
- [Classic Amiga: Start and Memory](../02_boot/classic_start_and_memory.md): the hand-over from the 68k, swap on slow memory, memory options
- [Classic and Native](../00_overview/classic_and_native.md): the comparison by subsystem
- [68k Code and Petunia](../04_executables/petunia_68k.md): what happens to 68k programs and drivers
- [Virtual Memory and Pager](../03_exec/virtual_memory_pager.md): paging
- [Interrupts and Timers of the X5000](../01_hardware/x5000/interrupts_and_timers.md): the same subject on a machine designed for PowerPC

[^emu]: Amiga 4000 with CyberStormPPC, 604e and AGA chips, running the unpacked, not installed, files of the FE disc for Classic with the debug kernel 53.70, and with the kernels 53.89 and 54.57 where named. Functions of the kernel were read mostly in 53.16, which has symbols.
[^chip]: List and attributes from kernel 53.16, range, size and mapping from the running system. Rules for `MEMF_CHIP`, and that `AllocMem()` returns it with the caches inhibited: `exec.doc/AllocMem`. The calls were tried with 53.70, 53.89 and 54.57, `AllocVecTags()` with 53.70.
[^features]: Strings in the kernels 53.70 and 54.57.
[^irq]: `HAL_GetIRQ`, `HAL_InterruptHandler` and `HAL_InvokeVector` in kernel 53.16; the servers were listed in the running system.
[^native]: Headers: SDK 54.25, `hardware/custom.h`, `hardware/cia.h`, `interfaces/graphics.h`, `interfaces/cia.h`, `interfaces/misc.h`, `resources/potgo.h`, `resources/disk.h`. The warning is in `cia.doc/AddICRVector`, whose text describes the 8520 and gives no native calling convention. The reads of 0xDFF000 and 0xBFE000 and the installed servers were seen in the running system, see the sections above. That uncached pages keep the stores in order is our conclusion from the page attributes; the manual of the 604e was not consulted for it.
[^disable]: `HAL_Disable` and `HAL_Enable` in kernel 53.16. In the running system (53.70, 53.89, 54.57) INTENAR is 0x602C before, 0x202C after `Disable()` and until the outermost `Enable()`, and 0x602C under `Forbid()`.
[^drivers]: File formats and version strings of the FE disc. The patch of 4.1 Update 4 was found in that update; swapping to `cybppc.device` was tried in the running system.
[^graphics]: Blitter switch: `graphics.doc/GraphicsControlTagList`. Compositing: Classic FAQ. The use of `x86emu.resource` was read in the kernel, the sound paths in the drivers and mode files of the disc.
[^buses]: Classic FAQ of 2014 on the FE disc, also for the G-REX and the option `GREX`; `IgnoreCVPPC` is described in `BootLoader.doc`. The window slider is `Med1200_DataFault` in kernel 53.16, and the area is also in 54.57; the interrupt constant comes from 53.16.
[^chiptest]: Exec 54.30 on the emulated X5000. The recommended test is in `expansion.doc/GetMachineInfo`.
[^comp3x]: 3.x, from the [NDK 3.2](https://aminet.net/dev/misc/NDK3.2.lha): `hardware/intbits.h`, `exec/ables.i` for `Disable()`, `exec.doc`. Expansion and Paula: [Amiga Hardware Reference Manual](http://amigadev.elowar.com/read/ADCD_2.1/Hardware_Manual_guide/node0000.html), [AHI](https://aminet.net/driver/audio/ahiusr_4.18.readme), [openpci.library](https://aminet.net/driver/other/openpci68k.readme). Physical addresses hold as long as no MMU tool is installed: [mmu.library](https://aminet.net/util/libs/MMULib.readme). `GFP_DMA`: Linux, [`gfp_types.h`](https://github.com/torvalds/linux/blob/master/include/linux/gfp_types.h).
