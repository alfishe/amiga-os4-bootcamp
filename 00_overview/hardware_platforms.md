[← Home](../README.md) · [Overview](README.md)

# Hardware Platforms of AmigaOS 4 — Machines, CPUs, Chipsets, Limits

<!-- type: history -->

> **Applies to**: all machines for which AmigaOS 4.0 to 4.1 Final Edition was released

## Overview

AmigaOS 4 is an operating system for PowerPC computers. It runs on small boards that were sold from 2002 on, from the first AmigaOne to the X5000 and the A1222, and on older Amigas with a PowerPC accelerator card. This article describes these machines: processor, chipset, firmware (the program that starts the computer), dates, the first release of the system for each, and what the differences mean for a program.

AmigaOS 4 was written for a machine that did not exist. The AmigaOne announced in October 2000 was to be an expansion of the Amiga 1200 and 4000. In the middle of 2001 its maker Eyetech cut back the work on this design, and later sold a finished PowerPC board of another company under the name.[^origin] When the system was finally complete, in December 2006, that board could no longer be bought either.

Since then AmigaOS 4 has moved from one small board maker to the next, and each time the CPU family, the chipset and the firmware changed. This explains much that looks odd on a single machine:

- The kernel is a different file for each platform, and drivers are chosen from lists by name.
- Programs ask `GetCPUInfo()` instead of assuming a CPU.
- There is Open Firmware on one board, U-Boot in several versions on others, CFE (Common Firmware Environment) on the next.
- One machine, the A1222, has no classic floating-point unit.

You need no previous knowledge for this page; the [Glossary](glossary.md) explains the terms. How the system came about is told in [History](history.md).

## The Machines

G3 and G4 are the usual names of the processor families 7xx and 74xx. Two columns are what a program gets when it asks the system: **Family in the SDK** is the processor family that `IExec->GetCPUInfoTags()` reports for the tag `GCIT_Family`, written here without the prefix `CPUFAMILY_` of its constant, and **Machine type** is the number that `GetMachineInfoTags()` of expansion.library returns. [Asking for the Machine](#asking-for-the-machine) shows the calls. The sections below the table describe the machines one by one, in the order of their appearance.

| Machine | CPU | Clock | Family in the SDK | Machine type | Firmware |
|---|---|---|---|---|---|
| Amiga 1200 with Blizzard PPC | 603e | 160 to 240 MHz | `60X` | 1 | Kickstart ROM of the Amiga |
| Amiga 3000, 4000 with CyberStorm PPC | 604e | 150 to 233 MHz | `60X` | 2 | the same |
| AmigaOne SE | 750CXe (G3) | 600 MHz | `7X0` | 3 | U-Boot |
| AmigaOne XE | 750FX (G3), 7451 or 7455 (G4) | 800, 933 MHz | `7X0`, `74XX` | 3 | U-Boot |
| Micro-A1 | 750FX, 750GX (G3) | 800 MHz | `7X0` | 3 | U-Boot |
| Pegasos II | 750CXe (G3), 7447 (G4) | 600 MHz (G3), 1.0 GHz (G4) | `7X0`, `74XX` | 5 | Open Firmware |
| Sam440ep, Sam440ep-flex | 440EP | 400 to 800 MHz | `4XX` | 4 | U-Boot |
| Sam460ex, Sam460cr, Sam460LE, AmigaOne 500 | 460EX | 1.0 to 1.15 GHz | `4XX` | 7 | U-Boot |
| AmigaOne X1000 | PA6T-1682M, 2 cores | 1.8 GHz | `PA6T` | 6 | CFE |
| AmigaOne X5000/20 | P5020, 2 cores | 2.0 GHz | `E5500` | 9 | U-Boot |
| AmigaOne X5000/40 | P5040, 4 cores | 2.2 GHz | `E5500` | 10 | U-Boot |
| A1222, A1222 Plus | P1022, 2 cores | 1.2 GHz | `E500` | 11 | U-Boot |

Families and types are constants of the SDK.[^table] The header of the machine types has one more, type 8, `MACHINETYPE_CHUNYE`, with the comment "Code name, subject to change". Which board this was is not documented, and no product of this name was found.

### Three Board Designs

Seen from the processor, the rows of the table are three designs. They decide where a driver finds its hardware: behind the bus of a Classic Amiga, on PCI behind two bridge chips, or inside the processor chip itself.

```mermaid
flowchart TB
    subgraph CL["Classic Amiga with a PowerPC card: Blizzard PPC, CyberStorm PPC"]
        direction LR
        K["68k CPU:<br/>starts the machine"] --- CB["Bus of the card"]
        PP["603e or 604e:<br/>runs AmigaOS 4"] --- CB
        CB --- CC["Amiga mainboard:<br/>custom chips, Zorro slots"]
    end
    subgraph BR["CPU with two bridge chips: AmigaOne SE, XE, Micro-A1, Pegasos II"]
        direction LR
        G["G3 or G4"] --- NB["North bridge:<br/>Articia S (AmigaOne),<br/>MV64361 (Pegasos II)"]
        NB --- SB["South bridge:<br/>VIA 686B (AmigaOne),<br/>VIA VT8231 (Pegasos II)"]
        NB --- SL["AGP and PCI slots;<br/>Micro-A1: Radeon 7000 on the board,<br/>one PCI slot"]
    end
    subgraph SO["System-on-chip: Sam440ep, Sam460ex, X5000, A1222"]
        direction LR
        S["SoC: 440EP, 460EX,<br/>P5020, P5040 or P1022<br/>cores and most controllers"] --- PS["PCI or PCI Express slots"]
        S --- OB["On-board ports"]
    end
    CL ~~~ BR
    BR ~~~ SO
```

*The X1000 is not in the picture: its processor carries most devices itself and reaches a south bridge through PCI Express, which fits none of the three designs cleanly. Each board is drawn at bus level in an article of its own: [AmigaOne X1000](../01_hardware/x1000/amigaone_x1000.md), [AmigaOne X5000](../01_hardware/x5000/amigaone_x5000.md#what-is-on-the-board), [Sam460ex](../01_hardware/sam460ex/sam460ex.md), [Pegasos II](../01_hardware/pegasos2/pegasos2.md), and a Classic Amiga in [Classic PowerPC Cards](../01_hardware/classic/classic_powerpc.md#what-is-in-the-machine).*

### Classic Amigas with PowerPC Cards

The PowerPC came to the Amiga years before AmigaOS 4 did. The company phase5 sold accelerator boards with two CPUs, a 68040 or 68060 and a PowerPC. The CyberStorm PPC with a 604e, for the Amiga 3000 and 4000, was announced on 25 February 1997 and was shipping by the end of September. The Blizzard PPC with a 603e, for the Amiga 1200, followed; a hardware database dates it 1998. For both there were graphics boards from the same company, the BlizzardVision PPC and the CyberVision PPC, the latter advertised from April 1997 and dated 1998 as well.[^phase5]

Their owners waited about ten years. AmigaOS 4.0 for these machines became available on 30 November 2007, and 4.1 followed in May 2011, at the level of Update 2. The announcement shows where such a machine is short: it promises "increased stability in low memory conditions", with Zorro memory used as fast swap space, supports PCI graphics cards through a Mediator bus board, and has hardware compositing with Radeon cards only. The Final Edition needs 128 MB of memory. Hyperion does not support emulators such as WinUAE officially.[^classic]

This is the only platform of AmigaOS 4 on which the custom chips exist.

### AmigaOne SE, XE and Micro-A1

The AmigaOne that Eyetech did sell was the Teron board of Mai Logic, under license. The SE has a soldered 600 MHz G3, the XE a CPU module; both have four PCI slots and an AGP slot. Developers could order the SE from March 2002. On 2 November 2002 Eyetech opened the sale of both, and in January 2003 it expected to deliver the XE to dealers and customers in February. The Micro-A1 of 2004 is a Mini-ITX board with a Radeon 7000 on it and one PCI slot.[^a1]

The chipset, an Articia S north bridge with a VIA 686B south bridge, became known for its problems: conflicts between on-board IDE and Ethernet, and USB devices that were not detected.

At first the machines were sold with Linux. Their owners received a pre-release of AmigaOS 4 from May 2004, and the final version in December 2006; dates and sources are in [History](history.md#2001-to-2006-version-40). Wikipedia dates the pre-release to April, the month in which the CD went gold.

### Pegasos II

The Pegasos came from the other camp. It was designed by bplan and sold by Genesi, the main sponsor of MorphOS. The first version had the Articia S as well and was withdrawn because of its bugs. The Pegasos II got a Marvell Discovery II MV64361 north bridge, a VIA VT8231 south bridge, DDR memory, gigabit Ethernet and AGP. Genesi announced it for 15 October 2003, with a G3 at 600 MHz or a G4 at 1 GHz, and by 23 December 2003 the first systems were reported on their way to end users. In November 2006 the last boards were sold; neither Genesi nor bplan would produce it again.[^peg]

AmigaOS 4.1 arrived on 31 January 2009, more than two years after the end of production. Hyperion called it "functionally identical to the AmigaOne version". Interest has returned since: from September 2025 the Final Edition for the Pegasos II has been sold as a download, after "a massive increase in demand".[^peg41]

The Final Edition disc for this machine, 53.54 of 28 October 2014, has the same main modules as the discs for the Sam460ex and Classic Amigas ([The Three Discs of 2014](../16_updates/final_edition_and_update1.md#the-three-discs-of-2014-are-not-the-same)). Its own parts are the kernel, `amigaboot.of` and `loader.of` for Open Firmware, and drivers for the on-board IDE, PS/2 and parallel ports. Use the 100 Mbit network port: it works with `via-rhine.device`, while the disc's list of network hardware has no entry for the gigabit port. Whether the download of 2025 is the same image is not known.[^pegdisc]

### Sam440ep and Sam460ex

ACube Systems took another road and built small boards around embedded processors, where most of the chipset is in the CPU chip, a system-on-chip (SoC).

| | Sam440ep (2007) | Sam460ex (2010) |
|---|---|---|
| SoC | AMCC 440EP, 32 KB L1, no L2 | AMCC 460EX, 32 KB L1, 256 KB L2 |
| Memory | 128 to 512 MB; flex model up to 1 GB | up to 2 GB DDR2 |
| Graphics | Radeon Mobility M9 on board; flex model: PCI card | SM502 on board; cr and LE models: card needed |
| Slots | 1 PCI; flex: 3 PCI | PCIe with 4 lanes, PCIe x1, PCI |
| Storage | 4 SATA ports | 1 SATA port, shared with the x1 slot, not on the cr and LE models; SD card |

The Sam440ep was finished on 1 April 2007, at first for industrial customers, and went on sale to end users on 22 October 2007 with a beta of AmigaOS 4.0. The flex model was announced on 27 May 2008 and available from 2 April 2009. The Sam460ex was announced on 2 April 2010 and released in October 2010. The AmigaOne 500, announced on 19 September 2011, is a complete computer with this board. A cheaper version, the Sam460cr, was announced in October 2014 and released on 8 January 2015; for the Sam460LE, a new edition, pre-orders began in February 2022 and deliveries were made by June 2023.[^sam]

The software took its time. Hyperion announced AmigaOS 4.1 for the Sam440ep on 17 September 2008, but what ACube shipped from 20 October 2008 was a beta, and only Update 1 of January 2010 ended the beta state. The Sam460ex got its version, with Update 2, on 27 or 28 January 2011; ACube still called it a kind of beta. Update 5 of August 2012 added copies by DMA (direct memory access) for both boards.[^samos]

### AmigaOne X1000

The X1000 became public in January 2010, and on 20 February Hyperion announced a partnership with A-Eon Technology, the company behind the machine. Varisys designed the board. It has a PA6T-1682M with two 64-bit cores at 1.8 GHz, DDR2 memory, PCI Express, and the "Xena" XMOS controller with its Xorro slot. The firmware is CFE. Customers received it from January 2012 with AmigaOS 4.1 Update 5; one source names 2011 as release year.[^x1000]

It was the first supported machine with two cores and with a 64-bit processor, and AmigaOS uses neither: the second core stays idle, and the system is a 32-bit system.

Its processor was an orphan from the start. Apple had bought the maker P.A. Semi in April 2008, before the X1000 was announced, and the price of the remaining chips rose to 500 and later 1000 dollars. When they were gone, so was the machine. In October 2015 a blog reported it as sold out.[^x1000end]

### AmigaOne X5000

The successor had the code name Cyrus. Three models were announced, with P3041, P5020 and P5040. The smallest, still named X3500 in January 2014, was dropped because its price would have been too close to the others; sources place that decision in 2013 or in June 2015. The sale of the X5000/20 was announced at AmiWest in October 2016. The earliest sign of an X5000/40 at dealers found here is of June 2022.[^x5000]

The operating system came as a "pre-release" of Final Edition Update 1, and the on-board Ethernet had no AmigaOS driver, so complete systems were sold with a network card. You can still see this in an installed system: the kernel is from November 2016, and the driver for the Ethernet port, 52.6, from May 2018. [AmigaOne X5000](../01_hardware/x5000/amigaone_x5000.md) describes the board in depth.

### A1222

The A1222, code name Tabor, was announced in 2015 as the affordable model, and the affordable model took nine years. The start of production was announced on 29 June 2023. On 7 March 2024 production was reported as finished and the board as open to order, after most early adopters had been contacted in the months before. One source calls the board Mini-ITX, another microATX. It is delivered with Final Edition Update 2, additional drivers and an updated kernel, whose version was not found.[^a1222]

Its P1022 has two e500v2 cores, one PCI Express slot with 4 lanes and memory of up to 8 GB. The cores have no classic floating-point registers. AmigaOS translates or emulates such code, so the speed of a program depends on how much floating-point code it has. [PowerPC for AmigaOS 4](../17_powerpc/powerpc_for_os4.md#floating-point) explains what a developer must do.

The A1222 is also the machine this knowledge base can say least about. No kernel for it was available, it has no board article here and no emulator model exists, so nothing about it was run or read in code: every statement on the A1222 in the base comes from published text, from the SDK and the compiler, or from files in the update archives. Its kernel is outside what this base can describe, and of its boot path only what the files for the X5000 and published text show: [the firmware card](../02_boot/boot_by_machine.md#amigaone-x5000-and-a1222-the-firmware-card).

## Timeline: Machines and Their First Release

<img src="assets/platform_timeline.svg" width="1000" alt="Time axis from 1997 to 2025 with one lane per machine: PowerPC cards waited about ten years for AmigaOS 4, the AmigaOne one to two; the Pegasos II got it after its production had ended; X1000, X5000 and A1222 appeared together with their release">

*Compare in each lane when the machine appeared and when the system did. The red zone is the time in which no machine for AmigaOS 4 was on sale; it ends with the first sale of the Sam440ep to end users.*

The supply of AmigaOne boards ended when the supplier Mai Logic went bankrupt. Eyetech left the market, in 2005 or 2006 depending on the source. AmigaOS 4.0 was finished in December 2006 for owners of old boards only; Hyperion wrote that suitable hardware "will be announced by third parties early 2007". The Sam440ep ended the gap, from October 2007 with a beta of 4.0 and a year later with a beta of 4.1.[^gap]

## Which Release Supports What

| Release | Date | Machines |
|---|---|---|
| 4.0 developer pre-release | May 2004 (gone gold on 16 April) | AmigaOne |
| 4.0 final | 24 December 2006 | AmigaOne |
| 4.0 for Classic | 30 November 2007 | Blizzard PPC, CyberStorm PPC |
| 4.1 | August or early September 2008, see [History](history.md) | AmigaOne; Sam440ep from October 2008 as a beta; Pegasos II from 31 January 2009; Sam460ex from January 2011; Classic from May 2011 |
| 4.1 Update 5 | January 2012 | X1000 first, others in August 2012 |
| 4.1 Final Edition | December 2014 | all supported platforms of that time, one disc per machine |
| Final Edition Update 1 | 31 December 2016; X5000 pre-release 30 November 2016 | adds X5000 |
| Final Edition Update 2 | 23 December 2020 | AmigaOne XE, SE, Micro-A1, AmigaOne 500, X1000, X5000, Sam440, Sam460, Pegasos 2, Classic |
| Final Edition Update 3 | 18 October 2025 | new kernels for X5000, X1000, AmigaOne, Pegasos II, Sam460, Sam440 and Classic |

The A1222 is missing in the lists of Hyperion for Updates 2 and 3, because its system license went through another company, AAA Technology. The archive of Update 3 does contain a newlib.library of its own for the A1222, but no kernel, and the change log marks the exec entry as not applicable for this machine ([Final Edition Update 3](../16_updates/update3.md)).[^releases]

## What the Differences Mean for Programs

A program that uses only the documented interfaces runs on all of these machines as one binary. That is the purpose of the hardware abstraction, and hard to check: a developer usually owns one of them. This is the range that your one binary will meet.

| Property | Range over all machines | What to do |
|---|---|---|
| Memory | from 128 MB (Classic) to more than 2 GB | check every allocation; do not cache without limit |
| CPU speed | 150 MHz to 2.2 GHz | measure time, never count loops |
| Vector unit | AltiVec on G4 and PA6T only | ask `GCIT_VectorUnit` |
| Floating point | hardware everywhere except the A1222 | keep it out of inner loops that can use integers |
| Cache line | 64 bytes on the X5000 and the X1000; 32 on the others | ask `GCIT_CacheLineSize` |
| Graphics | from the AGA chips to PCI Express Radeon cards | use graphics.library and compositing, never the hardware |
| Expansion | Zorro, PCI, AGP, PCI Express | find PCI cards through expansion.library |
| Usable cores | 1, however many the chip has | do not design for parallel speed |

The cache line of the X1000 and the single core on machines other than the X5000, Pegasos II and Sam460ex are our conclusions; the rest was measured or published.[^range]

### Asking for the Machine

```c
#include <expansion/expansion.h>
#include <proto/exec.h>
#include <proto/expansion.h>

#include <stdio.h>

int main(void)
{
    uint32 type = MACHINETYPE_UNKNOWN;
    CONST_STRPTR name = NULL;

    struct Library *base = IExec->OpenLibrary("expansion.library", 53);
    if (base == NULL)
        return 20;

    struct ExpansionIFace *iexp = (struct ExpansionIFace *)
        IExec->GetInterface(base, "main", 1, NULL);
    if (iexp != NULL)
    {
        iexp->GetMachineInfoTags(GMIT_Machine,       &type,
                                 GMIT_MachineString, &name,
                                 TAG_DONE);
        printf("type %lu, %s\n", type, name ? name : "no name");
        IExec->DropInterface((struct Interface *)iexp);
    }
    IExec->CloseLibrary(base);
    return 0;
}
```

On an X5000 it prints `type 9, AmigaOne X5000/20`. Use the result for a bug report or a system information window. For decisions in the code ask for the property itself, as in the table above.

## Choosing a Machine for Development and Tests

| You want to | Use |
|---|---|
| reach the most users with one program | any machine, and only documented interfaces; then test on one with little memory and one with a 64-byte cache line |
| write AltiVec code | a G4 (AmigaOne XE, Pegasos II) or the X1000, plus a scalar path for all others |
| test a program with much floating-point code | an A1222 as well, because it emulates that code |
| work with the custom chips | a Classic Amiga; no other platform has them |
| try logic without hardware | an [emulated machine](#emulated-machines), but not for speed or timing |
| keep a promise such as "runs on Final Edition" | the oldest system release you name, not only the newest: [Versions, Milestones for Developers](os_versions.md#milestones-for-developers) |

The table assumes a choice that few developers have. What can still be bought, and what an emulator can stand in for:[^avail]

| Machine | New from its maker | AmigaOS 4.1 edition as a download | Public emulator model |
|---|---|---|---|
| Classic Amiga with PowerPC card | no; the cards are of 1997 and 1998 | yes, "for Classic" | none in QEMU; the seller does not support UAE-type emulators |
| AmigaOne SE, XE, Micro-A1 | no; the supply ended with the board maker | no | QEMU `amigaone` |
| Pegasos II | no; last boards sold in November 2006 | yes, since September 2025 | QEMU `pegasos2` |
| Sam440ep | not checked | no | none |
| Sam460ex, Sam460cr, Sam460LE, AmigaOne 500 | Sam460LE delivered in 2023; current state not checked | yes, "for AmigaOne 500/Sam460" | QEMU `sam460ex` |
| AmigaOne X1000 | no; reported sold out in October 2015 | no | none |
| AmigaOne X5000 | at dealers in 2022; current state not checked | no; comes with the machine | none public |
| A1222 | open to order in March 2024; current state not checked | no; comes with the machine | none |

So a developer without hardware has two ways in, the Pegasos II and the Sam460ex under QEMU, each with its bought edition. They cover the logic of a program and, on the Pegasos II model, AltiVec. A 64-byte cache line (X1000, X5000) and the missing floating-point unit of the A1222 cannot be tested in any public emulator. [A System to Test On](../12_toolchain/test_system.md) has the details: firmware, start, network, file transfer, and what was and was not tried here.

## Emulated Machines

QEMU has models of the AmigaOne XE, both Pegasos versions and the Sam460ex; its documentation names AmigaOS 4 among their main uses but gives instructions for Linux only. For this knowledge base AmigaOS 4.1 ran on the models of the Pegasos II and the Sam460ex, with a changed start.[^qemu] Most measurements in this knowledge base come from a private model of the X5000, and those about Classic Amigas from an emulated Amiga 4000 with CyberStormPPC; [the test systems](../15_references/README.md#the-test-systems) are listed with the parts that were not genuine. An emulated machine is useful for logic and dangerous for conclusions about speed, timing and unusual hardware states. How a reader sets one up, as far as that is documented, is in [A System to Test On](../12_toolchain/test_system.md).

## FAQ

**Does AmigaOS 4 run on a PowerPC Macintosh or a PC?** There is no release for either. The [table of releases](#which-release-supports-what) lists all supported machines.

**Is an Amiga 1200 or 4000 enough?** Only with a PowerPC card, a BlizzardPPC or a CyberStormPPC. The 68k processor of the Amiga starts the machine but does not run AmigaOS 4, see [Classic and Native](classic_and_native.md#boot).

**Does the system use all cores of an X5000?** Not as far as we know. `GCIT_NumberOfCPUs` returned 1 on the emulated X5000/20; the kernel for the X5000/40 was not tried.

**Do I need a program file for each machine?** No, one binary runs on all of them as long as it asks for optional features such as AltiVec before it uses them.

## What Is Not Known

- Sales figures. No reliable source was found.
- Whether kernels for the X5000/40 and A1222 use more than one core in any released version.
- The exact limits of the memory that AmigaOS can use on each board.

## References

- Wikipedia: [AmigaOne](https://en.wikipedia.org/wiki/AmigaOne), [AmigaOne X1000](https://en.wikipedia.org/wiki/AmigaOne_X1000), [Sam440](https://en.wikipedia.org/wiki/Sam440ep), [Sam460ex](https://en.wikipedia.org/wiki/Sam460ex), [Pegasos](https://en.wikipedia.org/wiki/Genesi_Pegasos), [PowerUP](https://en.wikipedia.org/wiki/PowerUP_(accelerator)), [AmigaOS 4, table of versions](https://en.wikipedia.org/wiki/AmigaOS_4#Versions)
- Hyperion Entertainment, [news about AmigaOS 4.x](https://hyperion-entertainment.com/index.php/news/36-amigaos-4x); amigaos.net, [History of AmigaOS](https://www.amigaos.net/content/10/history-amigaos)
- [wiki.amigaos.net: AmigaOne X1000](https://wiki.amigaos.net/wiki/AmigaOne_X1000)
- [wiki.amiga.org: X5000, archived copy](https://web.archive.org/web/20261013145933/https://wiki.amiga.org/index.php?title=X5000)
- [Intuition Base: A1222 Plus](https://intuitionbase.com/articles/a1222-plus-amiga-one-plus)
- [QEMU: AmigaNG boards](https://www.qemu.org/docs/master/system/ppc/amigang.html)
- SDK 54.25: `exec/exectags.h`, `expansion/expansion.h`

## See Also

- [PowerPC for AmigaOS 4](../17_powerpc/powerpc_for_os4.md): the CPU families and how to ask for features
- [Classic and Native](classic_and_native.md): both kinds of machine compared subsystem by subsystem
- [Classic Amiga with a PowerPC Card](../01_hardware/classic/classic_powerpc.md): the machine with BlizzardPPC or CyberStormPPC; [Start and Memory](../02_boot/classic_start_and_memory.md): how OS 4 starts there
- [Cores Compared](../17_powerpc/cores_compared.md): the processors of these machines in numbers
- [A System to Test On](../12_toolchain/test_system.md): which machine or emulator a developer can get, and how to move a program to it
- [AmigaOne X5000](../01_hardware/x5000/amigaone_x5000.md): one machine in depth
- [OS 4 for 3.x Programmers](os4_for_3x_programmers.md): what changes in the code
- [From Power-On to Workbench](../02_boot/boot_overview.md): how the X5000 starts

[^origin]: [Eyetech, March 2002](https://web.archive.org/web/20020605080644/http://www.eyetech.co.uk/addbar.php?Address=%2FNEWS%2FAMIGA001.HTM), and [Wikipedia: AmigaOne](https://en.wikipedia.org/wiki/AmigaOne).
[^gap]: Eyetech left in 2005 according to [Wikipedia](https://en.wikipedia.org/wiki/AmigaOne), by 2006 according to [amigang.com](https://amigang.com/amigaone.php). Quotation: [Hyperion, December 2006](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/68-amigaos-40-the-final-update-available). Sale of the Sam440ep: [amigaos.net](https://www.amigaos.net/content/10/history-amigaos). The other dates of the picture have their sources in the sections about the machines.
[^table]: CPUs and clocks: the published sources of the sections below. Families: `exec/exectags.h`; types: `expansion/expansion.h`. Which type belongs to which product follows from the names of the constants; types 2, 5, 7 and 9 were seen, on the emulated Classic, Pegasos II, Sam460ex and X5000. Firmware of the AmigaOne boards and the Sam460ex: QEMU documentation; for the Sam440ep it is assumed by analogy with the Sam460ex.
[^phase5]: phase5's [announcement](https://www.cucug.org/amiga/aminews/1997/970302-phase5.html), [Amiga Report 5.08](https://bigbookofamigahardware.com/amigareport/www.amigareport.com/ar508/news29.html), Amiga Hardware Database on the [Blizzard PPC](http://amiga.resource.cx/exp/blizzardppc) and the [CyberVision PPC](https://amiga.resource.cx/exp/cybervisionppc), [Wikipedia: PowerUP](https://en.wikipedia.org/wiki/PowerUP_(accelerator)).
[^classic]: 4.0: [press release of ACube](https://amiga-news.de/en/news/AN-2007-11-00123-EN.html). 4.1: [Hyperion, AmigaOS 4.1 for Classics](https://hyperion-entertainment.com/index.php/news/36-amigaos-4x/144-amigaos-41-for-classics-imminent). Requirements: [Final Edition for Classic](https://www.hyperion-entertainment.com/index.php/where-to-buy/direct-downloads/174-amigaos-41-final-edition-for-classic).
[^a1]: Eyetech in [March 2002](https://web.archive.org/web/20020605080644/http://www.eyetech.co.uk/addbar.php?Address=%2FNEWS%2FAMIGA001.HTM), [November 2002](https://ftp.fau.de/aminet/mags/aupdate/021130.txt) and [January 2003](https://amiga-news.de/en/news/AN-2003-01-00159-EN.html). Slots, Micro-A1 and the problems of the chipset: [Wikipedia](https://en.wikipedia.org/wiki/AmigaOne); its parts: [QEMU](https://www.qemu.org/docs/master/system/ppc/amigang.html).
[^peg]: Origin and first version: [Wikipedia](https://en.wikipedia.org/wiki/Genesi_Pegasos); chips: [QEMU](https://www.qemu.org/docs/master/system/ppc/amigang.html). Dates: [announcement](https://amiga-news.de/en/news/AN-2003-10-00038-EN.html), [prices](https://amiga-news.de/en/news/AN-2003-10-00081-EN.html), [OSnews on the first deliveries](https://www.osnews.com/story/5493/pegasos-ii-system-starts-shipping/), [end of production](https://amiga-news.de/en/news/AN-2006-11-00021-EN.html).
[^peg41]: Hyperion on [4.1 for the Pegasos II](https://hyperion-entertainment.com/index.php/news/36-amigaos-4x/56-amigaos-41-for-pegasos-ii) and on the [download](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/322-amigaos-41-final-edition-for-pegasos-2-is-now-available-digitally).
[^pegdisc]: Files of the disc.
[^sam]: Equipment: Wikipedia on the [Sam440](https://en.wikipedia.org/wiki/Sam440ep) and the [Sam460ex](https://en.wikipedia.org/wiki/Sam460ex), [Intuition Base on the LE](https://intuitionbase.com/articles/sam460-pcie-pioneer). Sam440ep: ACube in [April 2007](https://amiga-news.de/en/news/AN-2007-04-00001-EN.html) and [May 2008](https://amiga-news.de/en/news/AN-2008-05-00146-EN.html), dates of sale from [amigaos.net](https://www.amigaos.net/content/10/history-amigaos). Sam460ex: [ACube](https://amiga-news.de/en/news/AN-2010-04-00005-EN.html), release date from Wikipedia. [AmigaOne 500](https://amiga-news.de/en/news/AN-2011-09-00054-EN.html). Sam460cr: [announcement](https://amiga-news.de/en/news/AN-2014-10-00051-EN.html), release date from [Wikipedia](https://en.wikipedia.org/wiki/AmigaOne). Sam460LE: [announcement](https://amiga-news.de/en/news/AN-2022-02-00052-EN.html), [delivery](https://amiga-news.de/en/news/AN-2023-06-00064-EN.html).
[^samos]: Sam440ep: [Hyperion](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/58-oem-version-of-amigaos-41-for-sam440ep-imminent), [ACube](https://amiga-news.de/en/news/AN-2008-10-00046-EN.html), [Update 1](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/135-update-1-of-amigaos-41-available-for-immediate-download). Sam460ex: amigaos.net and [amiga-news.de](https://amiga-news.de/en/news/AN-2011-01-00049-EN.html). Update 5: [Wikipedia, table of versions](https://en.wikipedia.org/wiki/AmigaOS_4#Versions).
[^x1000]: [Wikipedia](https://en.wikipedia.org/wiki/AmigaOne_X1000), also for the idle second core; [Hyperion on the partnership](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/136-hyperion-entertainment-cvba-and-a-eon-technology-cvba-announce-strategic-partnership); [AmigaOS wiki](https://wiki.amigaos.net/wiki/AmigaOne_X1000).
[^x1000end]: [Wikipedia: PWRficient](https://en.wikipedia.org/wiki/PWRficient), [Intuition Base](https://intuitionbase.com/articles/a1222-plus-amiga-one-plus), [Epsilon's World](https://www.epsilonsworld.com/2015/10/amigaone-x1000-sold-out.html).
[^x5000]: [Names of the models, January 2014](https://amiga-news.de/en/news/AN-2014-01-00042-EN.html). The P3041 model was dropped in 2013 according to [Intuition Base](https://intuitionbase.com/articles/a1222-plus-amiga-one-plus); visitors of a show reported it in [June 2015](https://amiga-news.de/en/news/AN-2015-06-00068-EN.html). [AmiWest 2016](https://amiga-news.de/en/news/AN-2016-10-00014-EN.html), also on the Ethernet port; [Hyperion on the pre-release](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/176-amigaos-41-final-edition-update-1-pre-release-for-the-amigaone-x5000); [X5000/40 in June 2022](https://amiga-news.de/en/news/AN-2022-06-00015-EN.html). Dates of kernel and Ethernet driver: read on a system with Update 1. The board manual of July 2014 (Cyrus Plus Technical Reference Manual 1.1.1, section 3.1) still lists all three processors; cores and clock rates of the P5020 and P5040 in the first table agree with it.
[^a1222]: [Press release on the production](https://intuitionbase.com/sites/default/files/2024-08/News_Release_A1222%2B_production_underway.pdf), amiga-news.de in [December 2023](https://amiga-news.de/en/news/AN-2023-12-00115-EN.html) and [March 2024](https://amiga-news.de/en/news/AN-2024-03-00023-EN.html), [Intuition Base](https://intuitionbase.com/articles/a1222-plus-amiga-one-plus), [Wikipedia](https://en.wikipedia.org/wiki/AmigaOne), [Epsilon's World](https://www.epsilonsworld.com/2024/03/looking-at-new-amigaone-a1222-part-1.html).
[^releases]: [Wikipedia, table of versions](https://en.wikipedia.org/wiki/AmigaOS_4#Versions); Hyperion's [announcements](https://hyperion-entertainment.com/index.php/news/36-amigaos-4x), among them [Update 3](https://hyperion-entertainment.com/index.php/news/36-amigaos-4x/325-update-3-for-amigaos-41-final-edition-available). License of the A1222: [Intuition Base](https://intuitionbase.com/articles/a1222-plus-amiga-one-plus). Final Edition: the discs for Pegasos II, Sam460ex and Classic were examined, as was the archive of Update 3.
[^range]: Cores: `GCIT_NumberOfCPUs` returned 1 on the emulated X5000 with exec 53.89 and 54.30 and on the emulated Pegasos II and Sam460ex with 54.30. The cache line of the X1000 follows from the step width of the cache loops in its kernel.
[^avail]: Sale: the sections on the machines above, with their sources; "not checked" means that no dealer was asked for this page. Editions: Hyperion Entertainment, [direct downloads](https://www.hyperion-entertainment.com/index.php/where-to-buy/direct-downloads), read on 24 December 2026, also for the remark on emulators of Classic Amigas. Models: [QEMU documentation](https://www.qemu.org/docs/master/system/ppc/amigang.html).
[^qemu]: [QEMU documentation](https://www.qemu.org/docs/master/system/ppc/amigang.html). The Pegasos II and Sam460ex models ran exec 54.30 for this knowledge base.
