[← Home](../README.md) · [Overview](README.md)

# Hardware Platforms of AmigaOS 4 — Machines, CPUs, Chipsets, Limits

> **Type**: history
> **Applies to**: all machines for which AmigaOS 4.0 to 4.1 Final Edition was released

## Overview

AmigaOS 4 was written for a machine that did not exist. The AmigaOne announced in October 2000 was planned as an expansion of the Amiga 1200 and 4000. The maker Eyetech reduced the work on this design in the middle of 2001 and later sold a finished PowerPC board of another company instead `[Web]` ([Eyetech, March 2002](https://web.archive.org/web/20020605080644/http://www.eyetech.co.uk/addbar.php?Address=%2FNEWS%2FAMIGA001.HTM), [Wikipedia: AmigaOne](https://en.wikipedia.org/wiki/AmigaOne)). Since then the system has moved from one small board maker to the next. Each time the CPU family, the chipset and the firmware changed.

This history explains several properties of the system that look odd on a single machine:

- Drivers are chosen from lists by name, and the kernel is a different file for each platform.
- Programs ask `GetCPUInfo()` instead of assuming a CPU.
- There is no common firmware: Open Firmware on one board, several versions of U-Boot on others, CFE (Common Firmware Environment) on the next.
- One machine, the A1222, has no classic floating-point unit.

The article lists the machines, what is inside, and which AmigaOS version came first. [AmigaOne X5000](../01_hardware/amigaone_x5000.md) treats one of them in depth. The versions of the system themselves are only mentioned where hardware depends on them.

## Timeline

<img src="assets/platform_timeline.svg" width="1000" alt="Time axis from 1997 to 2025 with one lane per machine: PowerPC cards waited about ten years for AmigaOS 4, the AmigaOne one to two; the Pegasos II got it after its production had ended; X1000, X5000 and A1222 appeared together with their release">

*Dates and sources `[Web]`: the sections about the machines below. The red zone ends with the first sale of the Sam440ep to end users, according to amigaos.net.*

For a time no machine for AmigaOS 4 was on sale. The supply of AmigaOne boards ended when the supplier Mai Logic went bankrupt; Eyetech left the market in 2005 according to Wikipedia, by 2006 according to amigang.com. AmigaOS 4.0 was finished in December 2006 for machines that could no longer be bought; Hyperion wrote that suitable hardware "will be announced by third parties early 2007". The Sam440ep ended this gap, from October 2007 with a beta of 4.0 and a year later with a beta of 4.1 `[Web]` ([AmigaOne](https://en.wikipedia.org/wiki/AmigaOne), [amigang.com](https://amigang.com/amigaone.php), [Hyperion](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/68-amigaos-40-the-final-update-available), [amigaos.net](https://www.amigaos.net/content/10/history-amigaos)).

## The Machines

### Overview Table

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

CPUs and clocks: `[Web]`, sources in the sections below. Families: `[SDK]` `exec/exectags.h`. Machine types: `[SDK]` `expansion/expansion.h`. The assignment of a type to a product follows from the names of the constants; types 2, 5, 7 and 9 were seen, on the emulated Classic, Pegasos II, Sam460ex and X5000 `[Live]`. The firmware of the AmigaOne boards and the Sam460ex is described in the QEMU documentation, that of the Sam440ep is an assumption by analogy with the Sam460ex `[Inferred]`.

The header also has type 8, `MACHINETYPE_CHUNYE`, with the comment "Code name, subject to change" `[SDK]`. Which board this was is not documented; no product with this name was found.

### Classic Amigas with PowerPC Cards

The company phase5 sold accelerator boards with two CPUs: a 68040 or 68060 and a PowerPC. The CyberStorm PPC with a 604e, for the Amiga 3000 and 4000, was announced on 25 February 1997 and was shipping by the end of September. The Blizzard PPC with a 603e, for the Amiga 1200, followed; a hardware database dates it 1998. The same company offered graphics boards for them, the BlizzardVision PPC and the CyberVision PPC; the latter was advertised from April 1997, and the database dates it 1998 as well `[Web]` ([announcement](https://www.cucug.org/amiga/aminews/1997/970302-phase5.html), [Amiga Report 5.08](https://bigbookofamigahardware.com/amigareport/www.amigareport.com/ar508/news29.html), Amiga Hardware Database: [Blizzard PPC](http://amiga.resource.cx/exp/blizzardppc), [CyberVision PPC](https://amiga.resource.cx/exp/cybervisionppc); [PowerUP](https://en.wikipedia.org/wiki/PowerUP_(accelerator))).

AmigaOS 4.0 for these machines became available on 30 November 2007 `[Web]` ([ACube, press release](https://amiga-news.de/en/news/AN-2007-11-00123-EN.html)). Version 4.1 followed in May 2011, at the level of Update 2, with some items that show the limits of the platform `[Web]` ([Hyperion: AmigaOS 4.1 for Classics](https://hyperion-entertainment.com/index.php/news/36-amigaos-4x/144-amigaos-41-for-classics-imminent)):

- "increased stability in low memory conditions", with Zorro memory used as fast swap space;
- PCI graphics cards through a Mediator bus board;
- hardware compositing with Radeon cards only.

The Final Edition for Classic needs a PowerPC accelerator and 128 MB of memory. Hyperion does not support emulators such as WinUAE officially `[Web]` ([Final Edition for Classic](https://www.hyperion-entertainment.com/index.php/where-to-buy/direct-downloads/174-amigaos-41-final-edition-for-classic)). This is the only platform on which the custom chips exist.

### AmigaOne SE, XE and Micro-A1

Eyetech licensed the Teron board of Mai Logic. The AmigaOne SE has a soldered 600 MHz G3, the XE a CPU module. Developers could order the SE from March 2002; on 2 November 2002 Eyetech opened the sale of both, and in January 2003 it expected to deliver the XE to dealers and customers in February `[Web]` ([March 2002](https://web.archive.org/web/20020605080644/http://www.eyetech.co.uk/addbar.php?Address=%2FNEWS%2FAMIGA001.HTM), [November 2002](https://ftp.fau.de/aminet/mags/aupdate/021130.txt), [January 2003](https://amiga-news.de/en/news/AN-2003-01-00159-EN.html)). The boards have four PCI slots and an AGP slot. The Micro-A1 of 2004 is a Mini-ITX board with a Radeon 7000 on it and one PCI slot `[Web]` ([AmigaOne](https://en.wikipedia.org/wiki/AmigaOne)).

The chipset is the Articia S north bridge with a VIA 686B south bridge `[Web]` ([QEMU: AmigaNG boards](https://www.qemu.org/docs/master/system/ppc/amigang.html)). It became known for problems: conflicts between on-board IDE and Ethernet, and USB devices that were not detected `[Web]` ([AmigaOne](https://en.wikipedia.org/wiki/AmigaOne)).

The machines were sold with Linux at first. Their owners received a pre-release of AmigaOS 4 from May 2004, and the final version came in December 2006; dates and sources in [History](history.md#2001-to-2006-version-40). Wikipedia dates the pre-release to April, the month in which the CD went gold.

### Pegasos II

The Pegasos was designed by bplan and sold by Genesi, the main sponsor of MorphOS. The first version had the Articia S as well and was withdrawn because of its bugs. The Pegasos II has a Marvell Discovery II MV64361 north bridge, a VIA VT8231 south bridge, DDR memory, gigabit Ethernet and AGP `[Web]` ([Pegasos](https://en.wikipedia.org/wiki/Genesi_Pegasos), [QEMU](https://www.qemu.org/docs/master/system/ppc/amigang.html)). Genesi announced it for 15 October 2003, with a G3 at 600 MHz or a G4 at 1 GHz; a report of 23 December 2003 has the first systems on their way to end users. In November 2006 the last boards were sold, and Genesi wrote that neither it nor bplan would produce the board again `[Web]` ([announcement](https://amiga-news.de/en/news/AN-2003-10-00038-EN.html), [prices](https://amiga-news.de/en/news/AN-2003-10-00081-EN.html), [OSnews](https://www.osnews.com/story/5493/pegasos-ii-system-starts-shipping/), [end](https://amiga-news.de/en/news/AN-2006-11-00021-EN.html)).

AmigaOS 4.1 followed on 31 January 2009. Hyperion called it "functionally identical to the AmigaOne version" `[Web]` ([Hyperion](https://hyperion-entertainment.com/index.php/news/36-amigaos-4x/56-amigaos-41-for-pegasos-ii)). Interest in it has returned: since September 2025 the Final Edition for the Pegasos II has been sold as a download, after "a massive increase in demand" `[Web]` ([Hyperion](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/322-amigaos-41-final-edition-for-pegasos-2-is-now-available-digitally)).

The Final Edition disc for this machine, 53.54 of 28 October 2014, has the same main modules as the discs for the Sam460ex and Classic Amigas. Its own parts are the kernel, `amigaboot.of` and `loader.of` for Open Firmware, and drivers for the on-board IDE, PS/2 and parallel ports. The on-board 100 Mbit network port works with `via-rhine.device`; the disc's list of network hardware has no entry for the gigabit port `[RE]`. Details: [The Three Discs of 2014](../16_updates/final_edition_and_update1.md#the-three-discs-of-2014-are-not-the-same). Whether the download of 2025 is the same image is not known.

### Sam440ep and Sam460ex

ACube Systems builds small boards around embedded processors, where most of the chipset is in the CPU chip.

| | Sam440ep (2007) | Sam460ex (2010) |
|---|---|---|
| SoC | AMCC 440EP, 32 KB L1, no L2 | AMCC 460EX, 32 KB L1, 256 KB L2 |
| Memory | 128 to 512 MB; flex model up to 1 GB | up to 2 GB DDR2 |
| Graphics | Radeon Mobility M9 on board; flex model: PCI card | SM502 on board; cr and LE models: card needed |
| Slots | 1 PCI; flex: 3 PCI | PCIe with 4 lanes, PCIe x1, PCI |
| Storage | 4 SATA ports | 1 SATA port, shared with the x1 slot, not on the cr and LE models; SD card |

`[Web]` ([Sam440](https://en.wikipedia.org/wiki/Sam440ep), [Sam460ex](https://en.wikipedia.org/wiki/Sam460ex)). Dates of the boards `[Web]`:

- **Sam440ep**: finished on 1 April 2007, at first for industrial customers ([ACube](https://amiga-news.de/en/news/AN-2007-04-00001-EN.html)); sold to end users from 22 October 2007 with a beta of AmigaOS 4.0 ([amigaos.net](https://www.amigaos.net/content/10/history-amigaos)). The flex model was announced on 27 May 2008 ([ACube](https://amiga-news.de/en/news/AN-2008-05-00146-EN.html)) and available from 2 April 2009 (amigaos.net).
- **Sam460ex**: announced on 2 April 2010 ([ACube](https://amiga-news.de/en/news/AN-2010-04-00005-EN.html)), released in October 2010 ([Wikipedia](https://en.wikipedia.org/wiki/Sam460ex)). The AmigaOne 500, a complete computer with this board, was announced on 19 September 2011 ([amiga-news.de](https://amiga-news.de/en/news/AN-2011-09-00054-EN.html)).
- **Sam460cr**, a cheaper version: announced in October 2014 ([amiga-news.de](https://amiga-news.de/en/news/AN-2014-10-00051-EN.html)), released on 8 January 2015 ([Wikipedia](https://en.wikipedia.org/wiki/AmigaOne)). **Sam460LE**, a new edition: pre-orders from February 2022, delivered by June 2023 ([announcement](https://amiga-news.de/en/news/AN-2022-02-00052-EN.html), [delivery](https://amiga-news.de/en/news/AN-2023-06-00064-EN.html), [equipment](https://intuitionbase.com/articles/sam460-pcie-pioneer)).

Hyperion announced AmigaOS 4.1 for the Sam440ep on 17 September 2008. What ACube shipped from 20 October 2008 was a beta version; Update 1 of January 2010 ended the beta state `[Web]` ([Hyperion](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/58-oem-version-of-amigaos-41-for-sam440ep-imminent), [ACube](https://amiga-news.de/en/news/AN-2008-10-00046-EN.html), [Update 1](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/135-update-1-of-amigaos-41-available-for-immediate-download)). The Sam460ex got its version, with Update 2, on 27 or 28 January 2011; ACube still called it a kind of beta `[Web]` (amigaos.net, [amiga-news.de](https://amiga-news.de/en/news/AN-2011-01-00049-EN.html)). Update 5 of August 2012 added DMA (direct memory access) copies for both boards `[Web]` ([versions](https://en.wikipedia.org/wiki/AmigaOS_4#Versions)).

### AmigaOne X1000

The X1000 became public in January 2010; on 20 February Hyperion and A-Eon Technology, the company behind the machine, announced their partnership `[Web]` ([X1000](https://en.wikipedia.org/wiki/AmigaOne_X1000), [Hyperion](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/136-hyperion-entertainment-cvba-and-a-eon-technology-cvba-announce-strategic-partnership)). Varisys designed the board. It has a PA6T-1682M with two 64-bit cores at 1.8 GHz, DDR2 memory, PCI Express, and the "Xena" XMOS controller with its Xorro slot. The firmware is CFE. Customers received it from January 2012 with AmigaOS 4.1 Update 5; one source names 2011 as release year `[Web]` ([X1000](https://en.wikipedia.org/wiki/AmigaOne_X1000), [AmigaOS wiki](https://wiki.amigaos.net/wiki/AmigaOne_X1000)).

It was the first supported machine with two cores and with a 64-bit processor. AmigaOS uses neither: the second core stays idle ([X1000](https://en.wikipedia.org/wiki/AmigaOne_X1000)), and the system is a 32-bit system. Production ended with the CPU. Apple had bought its maker P.A. Semi in April 2008, before the X1000 was announced, and the price of the remaining chips rose to 500 and later 1000 dollars. In November 2015 a blog reported the machine as sold out `[Web]` ([PWRficient](https://en.wikipedia.org/wiki/PWRficient), [Intuition Base](https://intuitionbase.com/articles/a1222-plus-amiga-one-plus), [Epsilon's World](https://www.epsilonsworld.com/2015/10/amigaone-x1000-sold-out.html)).

### AmigaOne X5000

The board with the code name Cyrus replaced the X1000. Three models were announced, with P3041, P5020 and P5040. The first was still named X3500 in January 2014 and was dropped because its price would have been too close to the others: in 2013 according to Intuition Base, while visitors of a show reported it in June 2015 `[Web]` ([names](https://amiga-news.de/en/news/AN-2014-01-00042-EN.html), [June 2015](https://amiga-news.de/en/news/AN-2015-06-00068-EN.html), [Intuition Base](https://intuitionbase.com/articles/a1222-plus-amiga-one-plus)). The sale of the X5000/20 was announced at AmiWest in October 2016. At that time, the on-board Ethernet had no AmigaOS driver, and complete systems came with a network card `[Web]` ([amiga-news.de](https://amiga-news.de/en/news/AN-2016-10-00014-EN.html)). Hyperion supplied a "pre-release" of Final Edition Update 1 for it `[Web]` ([Hyperion](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/176-amigaos-41-final-edition-update-1-pre-release-for-the-amigaone-x5000)).

This explains two things in the system examined in this knowledge base: its kernel is from November 2016, and its Ethernet driver 52.6 from May 2018 `[Live]`.

The earliest sign of an X5000/40 at dealers found here is of June 2022 `[Web]` ([amiga-news.de](https://amiga-news.de/en/news/AN-2022-06-00015-EN.html)).

### A1222

The A1222, code name Tabor, was announced in 2015 as the affordable model. The start of production was announced on 29 June 2023; on 7 March 2024 production was reported as finished and the board as open to order, after most early adopters had been contacted in the months before `[Web]` ([press release](https://intuitionbase.com/sites/default/files/2024-08/News_Release_A1222%2B_production_underway.pdf), [amiga-news.de](https://amiga-news.de/en/news/AN-2024-03-00023-EN.html)). One source calls the board Mini-ITX, another microATX `[Web]` ([Intuition Base](https://intuitionbase.com/articles/a1222-plus-amiga-one-plus), [AmigaOne](https://en.wikipedia.org/wiki/AmigaOne), [Epsilon's World](https://www.epsilonsworld.com/2024/03/looking-at-new-amigaone-a1222-part-1.html)). It is delivered with Final Edition Update 2, additional drivers for the board and an updated kernel, whose version was not found `[Web]` ([Epsilon's World](https://www.epsilonsworld.com/2024/03/looking-at-new-amigaone-a1222-part-1.html), [amiga-news.de](https://amiga-news.de/en/news/AN-2023-12-00115-EN.html)).

Its P1022 has two e500v2 cores, one PCI Express slot with 4 lanes and memory of up to 8 GB. The cores have no classic floating-point registers. AmigaOS translates or emulates such code, and the speed of a program depends on how much floating-point code it has. [PowerPC for AmigaOS 4](../01_hardware/powerpc_for_os4.md#floating-point) explains what a developer must do.

## Which Release Supports What

| Release | Date | Machines |
|---|---|---|
| 4.0 developer pre-release | May 2004 (gone gold on 16 April) | AmigaOne |
| 4.0 final | 24 December 2006 | AmigaOne |
| 4.0 for Classic | 30 November 2007 | Blizzard PPC, CyberStorm PPC |
| 4.1 | August or early September 2008, see [History](history.md) | AmigaOne; Sam440ep from October 2008 as a beta; Pegasos II from 31 January 2009; Sam460ex from January 2011; Classic from May 2011 |
| 4.1 Update 5 | January 2012 | X1000 first, others in August 2012 |
| 4.1 Final Edition | December 2014 | all supported platforms of that time, one disc per machine; discs for Pegasos II, Sam460ex and Classic were examined |
| Final Edition Update 1 | 31 December 2016; X5000 pre-release 30 November 2016 | adds X5000 |
| Final Edition Update 2 | 23 December 2020 | AmigaOne XE, SE, Micro-A1, AmigaOne 500, X1000, X5000, Sam440, Sam460, Pegasos 2, Classic |
| Final Edition Update 3 | 18 October 2025 | new kernels for X5000, X1000, AmigaOne, Pegasos II, Sam460, Sam440 and Classic |

`[Web]` ([versions](https://en.wikipedia.org/wiki/AmigaOS_4#Versions); Hyperion's [announcements](https://hyperion-entertainment.com/index.php/news/36-amigaos-4x) for Update 2 and [Update 3](https://hyperion-entertainment.com/index.php/news/36-amigaos-4x/325-update-3-for-amigaos-41-final-edition-available)).

The A1222 is missing in both lists of Hyperion. Its system license went through another company, AAA Technology `[Web]` ([Intuition Base](https://intuitionbase.com/articles/a1222-plus-amiga-one-plus)). The archive of Update 3 contains a newlib.library of its own for the A1222 but no kernel, and its change log marks the exec entry as not applicable for this machine `[RE]` ([Final Edition Update 3](../16_updates/update3.md)).

## What the Differences Mean for Programs

| Property | Range over all machines | What to do |
|---|---|---|
| Memory | from 128 MB (Classic) to more than 2 GB | check every allocation; do not cache without limit |
| CPU speed | 150 MHz to 2.2 GHz | measure time, never count loops |
| Vector unit | AltiVec on G4 and PA6T only | ask `GCIT_VectorUnit` |
| Floating point | hardware everywhere except the A1222 | keep it out of inner loops that can use integers |
| Cache line | 64 bytes on the X5000 and, by the step of its kernel's cache loops `[RE]`, on the X1000; 32 on the others | ask `GCIT_CacheLineSize` |
| Graphics | from the AGA chips to PCI Express Radeon cards | use graphics.library and compositing, never the hardware |
| Expansion | Zorro, PCI, AGP, PCI Express | find PCI cards through expansion.library |
| Usable cores | 1: `GCIT_NumberOfCPUs` on the emulated X5000 with 53.89 and 54.30, on the Pegasos II and the Sam460ex with 54.30 `[Live]`; the other machines `[Inferred]` | do not design for parallel speed |

A program that uses only the documented interfaces runs on all of them as one binary. That is the purpose of the hardware abstraction, and also its test: a developer usually owns one of these machines.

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

It printed `type 9, AmigaOne X5000/20` on the test system `[Live]`. Use the result for a bug report or a system information window. For decisions in the code ask for the property itself, as in the table above.

## Emulated Machines

QEMU has models of the AmigaOne XE, both Pegasos versions and the Sam460ex; its documentation describes only Linux on them `[Web]` ([QEMU](https://www.qemu.org/docs/master/system/ppc/amigang.html)). AmigaOS 4.1 with exec 54.30 ran on the Pegasos II and Sam460ex models for this knowledge base `[Live]`, with changes to the start: which parts were not genuine is listed under [the test systems](../README.md#the-test-systems). Most other measurements come from a private model of the X5000, and those about Classic Amigas from an emulated Amiga 4000 with CyberStormPPC. An emulated machine is useful for logic and dangerous for conclusions about speed, timing and unusual hardware states.

## What Is Not Known

- Sales figures. No reliable source was found.
- Whether kernels for the X5000/40 and A1222 use more than one core in any released version.
- The exact limits of the memory that AmigaOS can use on each board.

## References

- Wikipedia: [AmigaOne](https://en.wikipedia.org/wiki/AmigaOne), [AmigaOne X1000](https://en.wikipedia.org/wiki/AmigaOne_X1000), [Sam440](https://en.wikipedia.org/wiki/Sam440ep), [Sam460ex](https://en.wikipedia.org/wiki/Sam460ex), [Pegasos](https://en.wikipedia.org/wiki/Genesi_Pegasos), [PowerUP](https://en.wikipedia.org/wiki/PowerUP_(accelerator)), [AmigaOS 4, table of versions](https://en.wikipedia.org/wiki/AmigaOS_4#Versions)
- Hyperion Entertainment, [news about AmigaOS 4.x](https://hyperion-entertainment.com/index.php/news/36-amigaos-4x); amigaos.net, [History of AmigaOS](https://www.amigaos.net/content/10/history-amigaos)
- [wiki.amigaos.net: AmigaOne X1000](https://wiki.amigaos.net/wiki/AmigaOne_X1000)
- [wiki.amiga.org: X5000](http://wiki.amiga.org/index.php?title=X5000)
- [Intuition Base: A1222 Plus](https://intuitionbase.com/articles/a1222-plus-amiga-one-plus)
- [QEMU: AmigaNG boards](https://www.qemu.org/docs/master/system/ppc/amigang.html)
- SDK 54.25: `exec/exectags.h`, `expansion/expansion.h`

## See Also

- [PowerPC for AmigaOS 4](../01_hardware/powerpc_for_os4.md): the CPU families and how to ask for features
- [Classic and Native](classic_and_native.md): both kinds of machine compared subsystem by subsystem
- [Classic PowerPC Cards](../01_hardware/classic_powerpc.md): how OS 4 works on BlizzardPPC and CyberStormPPC
- [Cores Compared](../17_powerpc/cores_compared.md): the processors of these machines in numbers
- [AmigaOne X5000](../01_hardware/amigaone_x5000.md): one machine in depth
- [OS 4 for 3.x Programmers](os4_for_3x_programmers.md): what changes in the code
- [Boot Overview](../02_boot/boot_overview.md): how the X5000 starts
