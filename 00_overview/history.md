[← Home](../README.md) · [Overview](README.md)

# History of AmigaOS 4 — Origin, Releases, Rights, and What They Left in the Code

> **Type**: history
> **Applies to**: AmigaOS 4.0 to 4.1 Final Edition Update 3; web sources read in December 2026

## Overview

The contract for AmigaOS 4 was signed in November 2001. The first users outside the test group had a CD in 2004, and the release that ended the pre-release series came on 24 December 2006, four days after the date on which the licensor says it ended the contract. Version 4.1 followed in 2008 and is still the current one: the "Final Edition" of 2014 has received three updates since, the last in October 2025.

For a developer the dates matter for three reasons:

- Systems in use differ by a decade of kernel work, although all of them call themselves 4.1. The SDK describes the newest.
- Many modules carry names, version numbers and copyright lines from this history, and some of it changes how a program must check for a feature.
- Announced features such as version 4.2 or a multicore kernel appear in old forum posts as if they existed.

This article gives the dated facts. Which module version belongs to which release is in [Versions of AmigaOS 4](os_versions.md); the machines are in [Hardware Platforms](hardware_platforms.md).

## Timeline

```mermaid
flowchart TD
    A["1994: AmigaOS 3.1<br/>last Commodore release"] --> B["1999, 2000: 3.5 and 3.9<br/>by Haage & Partner"]
    A --> C["3 November 2001: contract<br/>Amiga, Inc. and Hyperion"]
    B -.->|"some modules"| C
    C --> D["April 2004: 4.0<br/>Developer Pre-release"]
    D --> E["December 2006: 4.0<br/>The Final Update"]
    E --> F["2008: 4.1<br/>paging, compositing"]
    F --> G["2010 to 2012:<br/>Updates 1 to 6"]
    G --> H["December 2014:<br/>4.1 Final Edition"]
    H --> I["2016, 2020, 2025:<br/>Updates 1, 2, 3"]
    A -.->|"separate line, 68k"| J["2018, 2021:<br/>3.1.4 and 3.2"]
```

The two lines at the bottom are easily confused. AmigaOS 3.1.4 and 3.2 have lower numbers but are younger than 4.1. They continue the 68k system and are not ancestors of AmigaOS 4 `[Web]` ([3.1.4](https://www.hyperion-entertainment.com/index.php/news/1-latest-news/280-update-to-amigaos-314-released), [3.2](https://www.hyperion-entertainment.com/index.php/news/1-latest-news/290-amigaos-42-for-all-classic-amigas-released-and-available)).

## Before 2001

Workbench 3.1 of 1994 was the last AmigaOS released by Commodore. Haage & Partner released 3.5 on 18 October 1999 and 3.9 on 4 December 2000 `[Web]` ([amigaos.net: History](https://www.amigaos.net/content/10/history-amigaos)). Both still ran on the 68k.

The rights moved faster than the code. Commodore filed for bankruptcy in 1994; its Amiga assets went to Escom, then to Gateway 2000, and on 31 December 1999 to Amino Development, which renamed itself Amiga, Inc. `[Web]` ([Wikipedia: Amiga, Inc.](https://en.wikipedia.org/wiki/Amiga,_Inc.)).

PowerPC code on Amigas is older than AmigaOS 4. Accelerator cards with a second processor were sold from 1997, with the 68k system still in charge; see [Hardware Platforms](hardware_platforms.md#classic-amigas-with-powerpc-cards). AmigaOS 4 is the step at which the PowerPC became the only processor.

## 2001 to 2006: Version 4.0

The "(OEM) License and Software Development Agreement" is dated 3 November 2001, between the company then named Amiga, Inc. and Hyperion. The date is given in the settlement of 2009 `[Web]` ([agreement, PDF](https://www.amiga-news.de/files/hyperion_vs_cloanto/2009-12-11_amiga-hyperion_settlement-agreement.pdf)). The history page of amigaos.net says 2002 instead. The contract text is the better source.

The starting point was AmigaOS 3.1. The settlement of 2009 defines AmigaOS 4 as "developed by Hyperion and based in part on the Software", and "the Software" as Amiga OS 3.1. The kernel, ExecSG, has its own origin: the boot log of a 2016 system says "Copyright (c) 2002-2015 Thomas and Hans-Joerg Frieden" `[Live]`.

| Date | Event |
|---|---|
| 25 December 2003 | Hyperion announces a Developer Pre-release on CD for AmigaOne owners |
| 16 April 2004 | The CD "goes gold", after "nearly 30 months" of development. It contains an SDK with V50 headers and GCC |
| 10 October 2004 | Update 1: AltiVec in the kernel, Picasso96 and MUI as PowerPC code, USB input devices |
| 27 December 2004 | Update 2: kernel 51.20, dos.library 51.24, USB mass storage |
| 14 June 2005 | Update 3 |
| 8 February 2006 | Update 4: the Petunia JIT for 68k code, new Warp3D, a rewritten Intuition with screen dragging |
| 24 December 2006 | "The Final Update", for registered AmigaOne customers |
| 18 July 2007 | July 2007 Update: mutexes, stack guard pages, shared objects, pthreads, Python 2.5.1 |
| 30 November 2007 | Announced shipping date of 4.0 for Classic Amigas with PowerPC cards |
| 23 February 2008 | Update for Classic |

`[Web]` Hyperion's own announcements: [2003](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/92-qamigaos-40-developer-pre-releaseq-cd-announced-for-early-2004), [April 2004](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/90-amigaos-40-developer-pre-release-goes-gold), [October 2004](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/84-first-amigaos-40-pre-release-update-available), [December 2004](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/81-new-amigaos-update-available), [2005](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/75-amigaos-40-prerelease-update-3-available), [February 2006](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/71-amigaos40-developer-prerelease-update-4-released), [December 2006](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/68-amigaos-40-the-final-update-available), [July 2007](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/65--amigaos-40-july-2007-update-available), [November 2007](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/63--amigaos-40-for-classic-amiga-gone-gold), [February 2008](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/61-amigaos-40-february-2008-update-for-cyberstormppc-and-blizzardppc-available)

Two entries of this list explain advice elsewhere in this base:

- **Mutexes arrived in July 2007.** Code written for the pre-releases could only use semaphores and `Forbid()`, and such code is still copied today. [Synchronization](../03_exec/synchronization.md) compares them.
- **Shared objects arrived in the same update**, three years after the first public CD, whose native libraries already had interfaces (V50 `[AutoDoc exec.doc/GetInterface]`). They exist to port Unix software and do not replace libraries; see [Shared Objects](../04_executables/shared_objects.md).

## 2008 to 2012: Version 4.1

Version 4.1 was announced on 11 July 2008 with four main features: memory paging, hardware compositing on Radeon R1xx and R2xx cards, the JXFS file system, and the Cairo library `[Web]` ([announcement](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/60-announcing-amigaos-41)). The first two shaped the system for good: see [Virtual Memory and the Pager](../03_exec/virtual_memory_pager.md) and [Compositing](../06_graphics/compositing.md). JXFS did not last on every system: no file of that name exists on the X5000 volume examined here `[Live]`; [File System Catalog](../05_dos/filesystem_catalog.md) lists what is there.

| Date | Release | Main content according to Hyperion |
|---|---|---|
| August or September 2008 | 4.1 for AmigaOne | see above |
| 31 January 2009 | 4.1 for Pegasos II | "functionally identical to the AmigaOne version" |
| 21 June 2009 | Quick Fix | shared objects, Warp3D, IDE and JXFS fixes |
| 14 January 2010 | Update 1 | notifications, AppDir:, DDC monitor detection, shadows and fading; ends the beta state of the Sam440 |
| 30 April 2010 | Update 2 | |
| April or May 2011 | 4.1 for Classic | paging to disk and Zorro memory, Mediator PCI boards |
| 29 August 2011 | Update 3 | USB 2.0, I2C on the Sam boards, one baseline for all machines |
| 22 December 2011 | Update 4 | Emulation drawer with AmigaOS 3.x ROM files |
| 28 January 2012 | Update 5 for the X1000 | a special version for the first customers |
| 16 August 2012 | Update 5 | DMA copy on 440EP and 460EX, camd.library |
| 30 November 2012 | Update 6 | the updater AmiUpdate; no bug fixes |

`[Web]` ([amigaos.net: History](https://www.amigaos.net/content/10/history-amigaos); Hyperion on the [Quick Fix](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/132-new-amigaos-41-quick-fix-available), [Update 1](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/135-update-1-of-amigaos-41-available-for-immediate-download), [Classic](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/144-amigaos-41-for-classics-imminent), [Update 3](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/145-amigaos41update3), [Update 4](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/146-amigaos41update4); [Update 5](https://www.amigaos.net/content/125/amigaos-41-update-5); [X1000 announcement](https://forum.amigaone.pl/amigaos-f3/amigaos-4-1-update-5-cd-for-the-amigaone-x1000-first-contac-t60.html); [amiga-news.de on Update 6](https://amiga-news.de/en/news/AN-2012-12-00001-EN.html))

Update 6 changed how the system is versioned. From then on, single components were delivered through AmiUpdate when they were ready, instead of being collected for the next package `[Web]` ([amiga-news.de](https://amiga-news.de/en/news/AN-2012-12-00001-EN.html)). Hyperion counted "at least 88 smaller updates" up to October 2014 `[Web]` ([announcement of the Final Edition](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/157-amigaos-41-final-edition)). So the name of a release no longer tells which modules a machine has.

## Since 2014: The Final Edition

| Date | Release | Notes |
|---|---|---|
| 18 December 2014 | 4.1 Final Edition | consolidates all updates; extended memory objects, new console, one graphics.library with the functions of Picasso96 |
| 30 August 2015 | SDK for the Final Edition | |
| 30 November 2016 | Update 1, pre-release for the X5000 | |
| 31 December 2016 | Update 1 | all other machines |
| 23 December 2020 | Update 2 | "more than 200 updated components", kernel 54.28 |
| 12 January 2021 | Hotfix for Update 2 | after reports of instability; kernel 54.30 on the X5000, see [Versions](os_versions.md#kernel-and-system-libraries-by-release) |
| 18 October 2025 | Update 3 | new kernels, Roadshow 1.15, USB isochronous transfers |
| 14 June 2026 | SDK 54.25 | baseline of Update 3 |

`[Web]` (Hyperion on the [Final Edition](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/158-amigaos-41-final-edition-now-shipping), [its SDK](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/163-aos4fe-sdk), the [X5000 pre-release](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/176-amigaos-41-final-edition-update-1-pre-release-for-the-amigaone-x5000), [Update 1](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/177-announcing-amigaos-41-final-edition-update-1), and the [news page](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x) for the entries from 2020 on)

"Final" did not announce the end of the system. It was probably meant as the last edition of 4.1 before a 4.2 `[Inferred]`: the announcement of October 2014 says that "work on AmigaOS 4.2 is ongoing apace albeit somewhat behind schedule" `[Web]` ([2014](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/157-amigaos-41-final-edition)).

The unified graphics.library is the change most visible in source code. Functions with the prefix `p96` became deprecated in favor of functions in graphics.library from V54.177 on `[AutoDoc Picasso96API.doc]`. [Graphics Evolution](../06_graphics/graphics_evolution.md) follows this line back to the first graphics cards.

## Announced, Not Released

| Topic | Announced | State in the sources |
|---|---|---|
| AmigaOS 4.2 | January 2012: X1000 buyers were promised a free update to it. Wikipedia quotes an interview of May 2012 that names 3D support, multicore support and a new file system interface | no release found; the updates since then are called 4.1 |
| Several CPU cores | as part of 4.2 | October 2016: deferred for the X5000 port. October 2024: "not functional", with problems to keep it running. Update 3 was announced with a single-core kernel |

`[Web]` ([X1000 announcement](https://forum.amigaone.pl/amigaos-f3/amigaos-4-1-update-5-cd-for-the-amigaone-x1000-first-contac-t60.html), [Wikipedia: AmigaOS 4](https://en.wikipedia.org/wiki/AmigaOS_4), amiga-news.de on AmiWest [2016](https://www.amiga-news.de/en/news/AN-2016-10-00014-EN.html) and [2024](https://amiga-news.de/en/news/AN-2024-10-00114-EN.html))

SDK 54.25 documents `SetTaskAffinity()` for exec V54.48 `[AutoDoc exec.doc/SetTaskAffinity]`. The existence of the call is not evidence of a released multicore kernel.

## Names and Rights

Company names in version strings, headers and news articles change over the years. This table lists dated events only.

| Date | Event |
|---|---|
| 3 November 2001 | Development contract with the company then named Amiga, Inc., later Amino Development Corporation |
| 2004 | The Pre-release is "developed under license from KMOS, Inc."; KMOS later took the name Amiga, Inc. |
| 20 December 2006 | Date on which Amiga, Inc. says it terminated the license |
| 26 April 2007 | Amiga, Inc. files suit against Hyperion in the US District Court in Seattle |
| 30 September 2009 | Settlement. Hyperion is recognized as owner of AmigaOS 4 except for the parts from AmigaOS 3.1, for which it receives a license |
| 27 January 2015 | A court in Brussels declares Hyperion bankrupt; the decision is lifted on 2 April 2015 |
| December 2017 to 2026 | Lawsuits between Cloanto and related companies and Hyperion, mainly about trademarks |
| 1 February 2019 | Amiga, Inc. transfers its Amiga trademarks to C-A Acquisition Corp., later renamed Amiga Corporation |
| 5 June 2026 | New settlement between Amiga Corporation and Hyperion, made public on 3 or 4 August; it replaces the one of 2009 |

`[Web]` ([agreement of 2009](https://www.amiga-news.de/files/hyperion_vs_cloanto/2009-12-11_amiga-hyperion_settlement-agreement.pdf) and [of 2026](https://www.amiga-news.de/files/2026-06-05_hyperion-amiga_settlement-agreement.pdf); [announcement of April 2004](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/90-amigaos-40-developer-pre-release-goes-gold); amiga-news.de of [April 2007](https://www.amiga-news.de/de/news/AN-2007-04-00110-DE.html), [February 2015](https://www.amiga-news.de/en/news/AN-2015-02-00018-EN.html), [April 2015](https://www.amiga-news.de/de/news/AN-2015-04-00006-DE.html), [December 2017](https://www.amiga-news.de/en/news/AN-2017-12-00038-EN.html), [February 2019](https://www.amiga-news.de/en/news/AN-2019-02-00009-EN.html), [July 2020](https://amiga-news.de/en/news/AN-2020-07-00032-EN.html), [August 2026](https://www.amiga-news.de/en/news/AN-2026-08-00028-EN.html))

The agreement of 2026 has two points with technical relevance. It lets Hyperion develop AmigaOS 4 for any processor architecture except the 68k, so the system is no longer tied to the PowerPC by contract. And it names the 68k line, 3.2 and 3.3, as a business that Hyperion ends by 31 December 2027 at the latest, unless both sides agree on another date `[Web]` ([agreement, sections 1, 3 and 4](https://www.amiga-news.de/files/2026-06-05_hyperion-amiga_settlement-agreement.pdf)). No port to another processor has been announced in the sources read here.

Hyperion itself appears under three legal forms. It was a VOF in 2006, a CVBA from 2009, and signs as a BV in 2026 `[Web]` (sources above). The version.library of the reference system answers `Hyperion Entertainment CVBA` `[Live]`. A program must not compare this string.

## What the History Left in the System

The reference system is an X5000 volume with Update 1 of the Final Edition, plus later additions. It shows its layers when you look at version strings `[Live]` `[RE]` ([Module Versions](../15_references/module_versions.md)):

| Trace | Where it comes from |
|---|---|
| Library versions 50 to 54 | V50 to V52 belong to 4.0, V53 to 4.1, V54 to components renewed for the Final Edition and later |
| `resource.library` 44.103, `mathieeesingtrans.library` 45.4 | dated 2001 and 2000, the time of 3.9 |
| `rexxsupport.library` 34.9 | dated December 1989 |
| `bullet.library` 44.1 | 68k code from May 1999; native programs get their fonts from ft2.library |
| `powerpc.library` 16.41 | the library name of WarpOS, for programs from the time of the accelerator cards `[Inferred]` from the name |
| ReAction classes in `Classes/` | the GUI toolkit introduced with 3.5; see [API Coverage](../15_references/os3_api_coverage.md) |
| Names such as `ChipRevBits0` in `struct GfxBase` | the custom chips of the first Amigas; the fields have no meaning on newer machines |

Three consequences:

1. A low version number does not mean an old or broken module, and a high one does not mean that the whole system is new.
2. The same feature can exist in several generations, for example three interfaces to draw pixels. [API Selection](../15_references/api_selection.md) names the current one.
3. Documentation written before 2014 is often right about concepts and wrong about the recommended function.

## Where the Sources Disagree

| Question | Answers | Assessment |
|---|---|---|
| Start of the contract | 3 November 2001 (settlement text) or 2002 (amigaos.net) | the settlement cites the contract |
| Release of 4.1 | "gone gold" on 6 August 2008 with dealers expected in mid August; "August of 2008" (Hyperion, 2011); "September of 2008" (Hyperion, 2014, and amigaos.net); 17 September 2008 (Wikipedia) | the month is not certain. 17 September is the date of the Sam440 announcement, not of the first version `[Inferred]` |
| 4.0 for Classic | gone gold on 22 November 2007, on sale "around 30 November" | sources that say November or December can both be right |
| 4.1 for Classic | April 2011 (amigaos.net), or all material completed and release imminent on 7 May 2011 (Hyperion) | the announcement supports May |
| Update 5 for the X1000 | 28 January 2012 (announcement) or 20 April 2012 (amigaos.net) | probably two different deliveries, a first CD and an update `[Inferred]` |
| Settlement of 2009 | 30 September (agreement) or 20 September (one Wikipedia article) | the agreement states its effective date |
| Update 2 of 4.1 | 30 April 2010 (Hyperion), while the version.library table says 1/2011 | the later date fits the edition for the Sam460ex. The Classic disc with Update 2 of 2011 carries version.library 53.2, not 53.3 `[RE]`; see [Versions](os_versions.md#releases-and-versionlibrary) |

`[Web]` ([gone gold](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/59-amigaos-41-gone-gold), [Sam440](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/58-oem-version-of-amigaos-41-for-sam440ep-imminent), [Classic 2011](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/144-amigaos-41-for-classics-imminent), [amigaos.net](https://www.amigaos.net/content/10/history-amigaos))

## What Is Not Known

- The number of users, sales and developers. No reliable source was found.
- Which parts of AmigaOS 4 come from the sources of 3.5 and 3.9. Wikipedia says "partially"; the contract texts read here name only 3.1 as the licensed basis.
- The contents of the unreleased Updates 7 and 8. The autodoc of version.library lists them as "unreleased" `[AutoDoc version.doc/-Releases-]`.

## References

- Hyperion Entertainment: [news about AmigaOS 4.x](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x)
- amigaos.net: [History of AmigaOS](https://www.amigaos.net/content/10/history-amigaos)
- Settlement agreements, published by amiga-news.de: [2009](https://www.amiga-news.de/files/hyperion_vs_cloanto/2009-12-11_amiga-hyperion_settlement-agreement.pdf), [2026](https://www.amiga-news.de/files/2026-06-05_hyperion-amiga_settlement-agreement.pdf)
- Wikipedia: [AmigaOS 4](https://en.wikipedia.org/wiki/AmigaOS_4), [Amiga, Inc.](https://en.wikipedia.org/wiki/Amiga,_Inc.), [Hyperion Entertainment](https://en.wikipedia.org/wiki/Hyperion_Entertainment)
- SDK 54.25: `version.doc/-Releases-`, `Picasso96API.doc`, `exec.doc/SetTaskAffinity`
- Classic disc of 4.1 with Update 2: version string of version.library `[RE]`
- Live: boot log and version.library of AmigaOS 4.1 FE Update 1 on the emulated X5000

## See Also

- [Release Matrix](../16_updates/release_matrix.md): the packages, their prerequisites and 50 modules in each
- [Versions of AmigaOS 4](os_versions.md): which module version belongs to which release
- [Hardware Platforms](hardware_platforms.md): the machines in the same period
- [Known Defects](../13_diagnostics/known_defects.md): what was wrong in one of these releases
