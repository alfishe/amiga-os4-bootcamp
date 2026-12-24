[← Home](../README.md) · [Overview](README.md)

# History of AmigaOS 4 — Origin, Releases, Rights, and What They Left in the Code

<!-- type: history -->

> **Applies to**: AmigaOS 4.0 to 4.1 Final Edition Update 3; web sources read in December 2026

## Overview

AmigaOS 4 is the PowerPC version of AmigaOS, the operating system of the Amiga computers that Commodore sold until 1994. The Belgian company Hyperion Entertainment has developed it since 2001, starting from AmigaOS 3.1. This article follows the releases, the companies behind them and the rights to the name and the code, with a source for each date, and shows which traces of that history a programmer still finds in the system.

It was not a quiet history. On 24 December 2006 Hyperion released AmigaOS 4.0, five years after signing the contract for it. According to the company that owned the name Amiga, that contract had ended four days earlier. A lawsuit followed, a settlement, a bankruptcy that was lifted again, more lawsuits, and a second settlement in 2026.

New releases appeared through all of it. Version 4.1 came in 2008 and is still the current one: its "Final Edition" of 2014 has received three updates since, the last in October 2025.

If you only want to program, some of this still concerns you. Systems in use differ by a decade of kernel work and all call themselves 4.1, while the SDK describes the newest. Modules carry names, version numbers and copyright lines from several eras. And old forum posts speak of version 4.2 and a multicore kernel as if they existed. Which module version belongs to which release is in [Versions of AmigaOS 4](os_versions.md); the machines are in [Hardware Platforms](hardware_platforms.md).

## AmigaOS 4 and the 68k Line

<img src="assets/release_lines.svg" width="1000" alt="Time axis from 1994 to 2026 with two lines. The 68k line has 3.1, 3.5, 3.9, then 3.1.4 in 2018 and 3.2 in 2021. AmigaOS 4 branches off from 3.1 with the contract of 2001 and leads through 4.0 and 4.1 to the Final Edition of 2014 and its updates of 2016, 2020 and 2025">

*AmigaOS 4 leaves the older line at 3.1, not at 3.9. The dashed line stands for the few modules of the 3.9 era that are still in the system, see [What the History Left in the System](#what-the-history-left-in-the-system).*

AmigaOS 3.1.4 of 2018 and 3.2 of 2021 have lower numbers than 4.1 and are younger. They continue the 68k system and are not ancestors of AmigaOS 4.[^lines]

### Related Systems

Two more systems run Amiga programs or offer the programming interface of the Amiga. They are independent developments, and programs for them are not AmigaOS 4 programs.[^related]

| System | Processor | Relation to AmigaOS 3.1 | Who develops it |
|---|---|---|---|
| AmigaOS 3.1.4, 3.2 | 68k | continues it | Hyperion |
| AmigaOS 4 | PowerPC | based in part on it, with a new kernel | Hyperion |
| MorphOS | PowerPC | an independent system that runs its 68k programs in emulation | the MorphOS team |
| AROS | several, among them x86 | an open-source reimplementation of its interface | the AROS Development Team |

## Before 2001

Workbench 3.1 of 1994 was the last AmigaOS that Commodore released.[^v31] In the same year the company filed for bankruptcy, and from then on the rights moved faster than the code. The Amiga assets went to Escom, then to Gateway 2000, and on 31 December 1999 to Amino Development, which renamed itself Amiga, Inc. Haage & Partner meanwhile released 3.5 on 18 October 1999 and 3.9 on 4 December 2000, both still for the 68k.[^before]

PowerPC code on Amigas is older than AmigaOS 4. Accelerator cards with a second processor were sold from 1997, but the 68k system stayed in charge of the machine ([Hardware Platforms](hardware_platforms.md#classic-amigas-with-powerpc-cards)). AmigaOS 4 is the step at which the PowerPC became the only processor.

## 2001 to 2006: Version 4.0

The "(OEM) License and Software Development Agreement" is dated 3 November 2001. The parties were the company then named Amiga, Inc., Hyperion, and Eyetech, the maker of the AmigaOne. The starting point was AmigaOS 3.1: a later settlement calls AmigaOS 4 "developed by Hyperion and based in part on the Software", and "the Software" is Amiga OS 3.1. The kernel, ExecSG, has an origin of its own. The boot log of a system from 2016 still says "Copyright (c) 2002-2015 Thomas and Hans-Joerg Frieden".[^contract]

It took "nearly 30 months" until a CD went gold, and even that was a pre-release for AmigaOne owners. The final version needed more than two and a half years more, in steps that today's code still shows.

| Date | Event |
|---|---|
| 25 December 2003 | Hyperion announces a Developer Pre-release on CD for AmigaOne owners |
| 16 April 2004 | The CD "goes gold". It contains an SDK with V50 headers and GCC |
| May to June 2004 | Delivery: planned for the dealers on 21 May; on 5 June the CD "is right now being shipped to end users". Hyperion later gives May as the release |
| 10 October 2004 | Update 1: AltiVec in the kernel, Picasso96 and MUI as PowerPC code, USB input devices |
| 27 December 2004 | Update 2: kernel 51.20, dos.library 51.24, USB mass storage |
| 14 June 2005 | Update 3 |
| 8 February 2006 | Update 4: the Petunia JIT for 68k code, new Warp3D, a rewritten Intuition with screen dragging |
| 24 December 2006 | "The Final Update", for registered AmigaOne customers |
| 18 July 2007 | July 2007 Update: mutexes, stack guard pages, shared objects, pthreads, Python 2.5.1 |
| 30 November 2007 | 4.0 for Classic Amigas with PowerPC cards is available, according to the distributor ACube |
| 23 February 2008 | Update for Classic |

The entry for July 2007 explains advice elsewhere in this base.[^v40] Mutexes arrived only then. Code written for the pre-releases could use nothing but semaphores and `Forbid()`, and such code is still copied today; [Synchronization](../03_exec/synchronization.md) compares the three. Shared objects came with the same update, three years after the first public CD, whose native libraries already had interfaces. They exist to port Unix software and do not replace libraries ([Shared Objects](../04_executables/shared_objects.md)).

## 2008 to 2012: Version 4.1

Version 4.1 was announced on 11 July 2008 with four main features. Two of them shaped the system for good: [memory paging](../03_exec/virtual_memory_pager.md), and [hardware compositing](../06_graphics/compositing.md), at first on Radeon R1xx and R2xx cards. The third was the Cairo library. The fourth, the file system JXFS, did not last everywhere; on the X5000 system disk that we examined there is no file of that name ([File System Catalog](../05_dos/filesystem_catalog.md)).[^v41]

| Date | Release | Main content according to Hyperion |
|---|---|---|
| August or early September 2008 | 4.1 for AmigaOne | see above |
| 31 January 2009 | 4.1 for Pegasos II | "functionally identical to the AmigaOne version" |
| 21 June 2009 | second Quick Fix, includes the first one of the same year | shared objects, Warp3D, IDE and JXFS fixes |
| 14 January 2010 | Update 1 | notifications, AppDir:, DDC monitor detection, shadows and fading; ends the beta state of the Sam440 |
| 30 April 2010 | Update 2 | "a minor update which contains mostly bugfixes": Python, Cairo 1.8.10, Ringhio, AmiDock; needs Update 1 |
| 17 or 18 May 2011 | 4.1 for Classic | at the level of Update 2; paging to disk and Zorro memory, Mediator PCI boards |
| 29 August 2011 | Update 3 | USB 2.0, I2C on the Sam boards, one baseline for all machines |
| 22 December 2011 | Update 4 | drawer with ROM and Workbench files of old Amigas for emulators, better DHCP, repairs |
| 25 January 2012 | Update 5 for the X1000 | the CD "has gone gold", a special version for the first customers; delivery of the machines has begun (press release, published on 28 January) |
| 16 August 2012 | Update 5 | DMA copy on 440EP and 460EX, camd.library |
| 30 November 2012 | Update 6 | the updater AmiUpdate; the read-me lists no repairs |

Update 6 lists no repairs, but it changed how the system is versioned. With AmiUpdate, single components were delivered when they were ready instead of waiting for the next package, and Hyperion counted "at least 88 smaller updates" up to October 2014.[^amiupdate] Since then the name of a release no longer tells which modules a machine has.

## Since 2014: The Final Edition

"Final" did not announce the end of the system. It was probably meant as the last edition of 4.1 before a 4.2, because the same announcement says that "work on AmigaOS 4.2 is ongoing apace albeit somewhat behind schedule".[^final]

| Date | Release | Notes |
|---|---|---|
| 18 December 2014 | 4.1 Final Edition | consolidates all updates; extended memory objects, new console, one graphics.library with the functions of Picasso96 |
| 30 August 2015 | SDK for the Final Edition | announced without a number; see [Versions](os_versions.md#sdk-versions) |
| 30 November 2016 | Update 1, pre-release for the X5000 | |
| 31 December 2016 | Update 1 | all other machines |
| 23 December 2020 | Update 2 | "more than 200 updated components", kernel 54.28 |
| 12 January 2021 | Hotfix for Update 2 | after reports of instability; kernel 54.30 on the X5000, see [Versions](os_versions.md#kernel-and-system-libraries-by-release) |
| 18 October 2025 | Update 3 | new kernels, Roadshow 1.15, USB isochronous transfers |
| 14 June 2026 | SDK 54.25 | baseline of Update 3; the file on the download page is dated 13 June |

In source code, the unified graphics.library is the change you will meet first. The functions with the prefix `p96` became deprecated in favor of functions in graphics.library from V54.177 on. [Graphics Evolution](../06_graphics/graphics_evolution.md) follows this line back to the first graphics cards.

## Announced, Not Released: 4.2 and Several Cores

Two features have been on their way for so long that many posts describe them in the present tense.

AmigaOS 4.2 was promised to buyers of the X1000 in January 2012, as a free update. An interview of the same year names "hardware accelerated 3D support" and "a vastly improved file system API". No release was found, and everything since is called 4.1. On 4 August 2026 Hyperion's director looked forward to "completing the development of AmigaOS 3.3 and AmigaOS 4.2".

Support for several CPU cores was "currently being worked on" in that interview, without a version; Wikipedia lists it for 4.2. In October 2016 it was deferred for the X5000 port. In October 2024 it was "not functional", with problems to keep it running, and Update 3 was announced with a single-core kernel. Do not be misled by the SDK: 54.25 documents `SetTaskAffinity()` for exec V54.48, but the existence of the call is not evidence of a released multicore kernel.[^announced]

## Names and Rights

The company names in version strings, headers and news articles change over the years, and more than one company was called Amiga, Inc. This is who did what, and when.

| Date | Event |
|---|---|
| 3 November 2001 | Development contract of Hyperion and Eyetech with the company then named Amiga, Inc., later Amino Development Corporation |
| 2004 | The Pre-release is "developed under license from KMOS, Inc."; KMOS later took the name Amiga, Inc. |
| 20 December 2006 | Date on which Amiga, Inc. says it terminated the license |
| 26 April 2007 | Amiga, Inc. files suit against Hyperion in the US District Court in Seattle |
| 30 September 2009 | Settlement, announced on 17 October. Hyperion is recognized as owner of AmigaOS 4 except for the parts from AmigaOS 3.1, for which it receives an exclusive license |
| 27 January 2015 | A court in Brussels declares Hyperion bankrupt; the decision is lifted on 2 April 2015 |
| 14 December 2017 to 2026 | Lawsuits between Cloanto and related companies and Hyperion about trademarks, copyright and the settlement of 2009. On 30 March 2023 a court in Seattle decided for Hyperion; on 12 June 2025 the appeals court overturned this in part |
| 1 February 2019 | Amiga, Inc. transfers its Amiga trademarks to C-A Acquisition Corp., later renamed Amiga Corporation |
| 5 June 2026 | New settlement between Amiga Corporation and Hyperion, made public on 3 or 4 August; it replaces the one of 2009 |

Two points of the agreement of 2026 may change the system itself. Hyperion may now develop AmigaOS 4 for any processor architecture except the 68k, so no contract ties the system to the PowerPC any more. No port to another processor has been announced in the sources read here. And Hyperion ends its business with the 68k line, 3.2 and 3.3, by 31 December 2027 at the latest, unless both sides agree on another date.[^rights]

Hyperion itself appears under three legal forms: a VOF in 2006, a CVBA from 2009, a BV in 2026. The version.library of FE Update 1 answers `Hyperion Entertainment CVBA`. A program must not compare this string.

## What the History Left in the System

Look at the version strings of an X5000 with FE Update 1, and the layers lie open. Between modules of 2016 there is a `rexxsupport.library` of December 1989.

| Trace | Where it comes from |
|---|---|
| Library versions 50 to 54 | V50 to V52 belong to 4.0, V53 to 4.1, V54 to components renewed for the Final Edition and later |
| `resource.library` 44.103, `mathieeesingtrans.library` 45.4 | dated 2001 and 2000, the time of 3.9 |
| `rexxsupport.library` 34.9 | dated December 1989 |
| `bullet.library` 44.1 | 68k code from May 1999; native programs get their fonts from ft2.library |
| `powerpc.library` 16.41 | dated March 2009; its text calls it a "WarpOS emulation", for programs from the time of the accelerator cards |
| ReAction classes in `Classes/` | the GUI toolkit introduced with 3.5; see [API Coverage](../15_references/os3_api_coverage.md) |
| Names such as `ChipRevBits0` in `struct GfxBase` | the custom chips of the first Amigas; the fields have no meaning on newer machines |

So a low version number does not mean an old or broken module, and a high one does not mean that the whole system is new.[^traces] The same feature can exist in several generations: there are three interfaces to draw pixels, and [API Selection](../15_references/api_selection.md) names the current one. Documentation written before 2014 is often right about concepts and wrong about the recommended function.

## FAQ

**Is AmigaOS 3.2 newer than AmigaOS 4.1?** Its first release is younger, 2021 against 2008, but it is a different system for another processor. Neither replaces the other.

**Is there an AmigaOS 4.2?** No release was found. The current version is 4.1 Final Edition with Update 3.

**Is the Final Edition the last version?** No. It has had three updates since 2014.

**Can I tell the release from the version of a module?** Only with a table, because components are updated one by one: see [Versions](os_versions.md#kernel-and-system-libraries-by-release).

## Where the Sources Disagree

Even the date of a release is not always certain, sometimes not even to its publisher.

| Question | Answers | Assessment |
|---|---|---|
| Start of the contract | 3 November 2001 (settlement text) or 2002 (amigaos.net) | the settlement cites the contract |
| AmigaOS 3.1 | 1993 (settlement of 2026); exec 40.10 in its ROM is of 15 July 1993; Wikipedia: 1993 for the CD32, 1994 for the other models | both, depending on the model |
| Release of 4.1 | "gone gold" on 6 August 2008 with dealers expected in mid August; "August of 2008" (Hyperion, 2011); "September of 2008" (Hyperion, 2014, and amigaos.net); 17 September 2008 (Wikipedia) | between 6 August and 5 September: on that day amiga-news.de reported the first users. 17 September is the date of the Sam440 announcement |
| 4.0 for Classic | 30 November 2007 (ACube: "immediate availability"); December 2007 (Wikipedia, article AmigaOne) | the press release of the distributor is the better source |
| 4.1 for Classic | April 2011 and, as "update 1", 17 May 2011 (both amigaos.net); "imminent" on 7 May (Hyperion); at dealers on 18 May (amiga-news.de) | 17 or 18 May. April fits the date of the disc, 13 April 2011, so it may stand for its production |
| Update 5 for the X1000 | January 2012 (press release) or 20 April 2012 (amigaos.net: "AmigaOS Update") | two deliveries: the CD, and in April a download with `serial.device` and `sb600ide.device` |
| Settlement of 2009 | 30 September (agreement) or 20 September (one Wikipedia article) | the agreement states its effective date |
| Update 2 of 4.1 | 30 April 2010 (Hyperion), while the version.library table says 1/2011 | the later date fits the edition for the Sam460ex; see [Versions](os_versions.md#releases-and-versionlibrary). The Classic disc with Update 2 of 2011 carries version.library 53.2, not 53.3 |

The assessments are ours.[^disagree]

## What Is Not Known

- The number of users, sales and developers. No reliable source was found.
- Which modules of AmigaOS 4 come from the sources of 3.5 and 3.9. The contract of 2001 licensed "the Source Code of Amiga OS 3.1 and the upgrades of Amiga OS 3.1 including but not limited to OS 3.5 and 3.9"; the settlement of 2009 names only 3.1. Hyperion's Evert Carton, that is, one party, declared in the lawsuit of 2007 that Amiga, Inc. had no access to the sources of 3.5 and 3.9, and that Hyperion made agreements with single developers and duplicated what it could not get.[^carton] No list of modules was found.
- The contents of Updates 7 and 8. The autodoc of version.library lists them as "unreleased".

## References

- Hyperion Entertainment: [news about AmigaOS 4.x](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x)
- amigaos.net: [History of AmigaOS](https://www.amigaos.net/content/10/history-amigaos)
- Settlement agreements, published by amiga-news.de: [2009](https://www.amiga-news.de/files/hyperion_vs_cloanto/2009-12-11_amiga-hyperion_settlement-agreement.pdf), [2026](https://www.amiga-news.de/files/2026-06-05_hyperion-amiga_settlement-agreement.pdf)
- Wikipedia: [AmigaOS 4](https://en.wikipedia.org/wiki/AmigaOS_4), [Amiga, Inc.](https://en.wikipedia.org/wiki/Amiga,_Inc.), [Hyperion Entertainment](https://en.wikipedia.org/wiki/Hyperion_Entertainment)
- SDK 54.25: `version.doc/-Releases-`, `Picasso96API.doc`, `exec.doc/SetTaskAffinity`
- Classic disc of 4.1 with Update 2: version string of version.library

## See Also

- [Release Matrix](../16_updates/release_matrix.md): the packages, their prerequisites and 50 modules in each
- [Versions of AmigaOS 4](os_versions.md): which module version belongs to which release
- [Hardware Platforms](hardware_platforms.md): the machines in the same period
- [Known Defects](../13_diagnostics/known_defects.md): what was wrong in one of these releases

[^lines]: Hyperion on [3.1.4](https://www.hyperion-entertainment.com/index.php/news/1-latest-news/280-update-to-amigaos-314-released) and [3.2](https://www.hyperion-entertainment.com/index.php/news/1-latest-news/290-amigaos-42-for-all-classic-amigas-released-and-available). The other dates of the picture have their sources at the tables below.
[^v31]: Other sources say 1993; see [Where the Sources Disagree](#where-the-sources-disagree).
[^before]: Rights: [Wikipedia: Amiga, Inc.](https://en.wikipedia.org/wiki/Amiga,_Inc.) 3.5 and 3.9: [amigaos.net](https://www.amigaos.net/content/10/history-amigaos).
[^contract]: Contract: [amiga-news.de](https://amiga-news.de/en/news/AN-2008-08-00017-EN.html). Its date and the quotations: [settlement of 2009](https://www.amiga-news.de/files/hyperion_vs_cloanto/2009-12-11_amiga-hyperion_settlement-agreement.pdf). Copyright line: debug output of exec 53.89.
[^v40]: Dates and contents come from Hyperion's announcements: [2003](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/92-qamigaos-40-developer-pre-releaseq-cd-announced-for-early-2004), [April 2004](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/90-amigaos-40-developer-pre-release-goes-gold), [May 2004](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/89-amigaos-40-developer-pre-release-will-reach-the-dealers-on-may-21st-2004), [June 2004](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x?start=45), [October 2004](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/84-first-amigaos-40-pre-release-update-available), [December 2004](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/81-new-amigaos-update-available), [2005](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/75-amigaos-40-prerelease-update-3-available), [February 2006](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/71-amigaos40-developer-prerelease-update-4-released), [December 2006](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/68-amigaos-40-the-final-update-available), [July 2007](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/65--amigaos-40-july-2007-update-available), [November 2007](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/63--amigaos-40-for-classic-amiga-gone-gold), [February 2008](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/61-amigaos-40-february-2008-update-for-cyberstormppc-and-blizzardppc-available); and from [ACube, 30 November 2007](https://amiga-news.de/en/news/AN-2007-11-00123-EN.html). Interfaces since V50: `exec.doc/GetInterface`.
[^v41]: [Announcement of 4.1](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/60-announcing-amigaos-41). For the table: [amigaos.net](https://www.amigaos.net/content/10/history-amigaos); Hyperion on the [Quick Fix](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/132-new-amigaos-41-quick-fix-available), [Update 1](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/135-update-1-of-amigaos-41-available-for-immediate-download), [Update 2](https://amiga-news.de/en/news/AN-2010-04-00075-EN.html), [Classic](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/144-amigaos-41-for-classics-imminent), [Update 3](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/145-amigaos41update3) and [Update 4](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/146-amigaos41update4); [Classic on sale](https://amiga-news.de/en/news/AN-2011-05-00032-EN.html), [X1000 press release](https://amiga-news.de/de/news/AN-2012-01-00070-DE.html), [Update 5](https://www.amigaos.net/content/125/amigaos-41-update-5).
[^amiupdate]: [amiga-news.de on Update 6](https://amiga-news.de/en/news/AN-2012-12-00001-EN.html) and [Hyperion's announcement of the Final Edition](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/157-amigaos-41-final-edition).
[^final]: [Announcement of October 2014](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/157-amigaos-41-final-edition); the reading of the name is ours. For the table: Hyperion on the [Final Edition](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/158-amigaos-41-final-edition-now-shipping), [its SDK](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/163-aos4fe-sdk), the [X5000 pre-release](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/176-amigaos-41-final-edition-update-1-pre-release-for-the-amigaone-x5000), [Update 1](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/177-announcing-amigaos-41-final-edition-update-1), and the [news page](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x) for the entries from 2020 on. Deprecated `p96` functions: `Picasso96API.doc`.
[^announced]: [X1000 announcement](https://forum.amigaone.pl/amigaos-f3/amigaos-4-1-update-5-cd-for-the-amigaone-x1000-first-contac-t60.html), [Computerworld interview, archived](https://web.archive.org/web/20130429224831/http://www.computerworld.com.au/article/426217/amigaos_4_developer_interview_why_it_endures_what_future_holds/?pp=3), [Wikipedia: AmigaOS 4](https://en.wikipedia.org/wiki/AmigaOS_4), [Hyperion, August 2026](https://www.hyperion-entertainment.com/index.php/news/38-corporate), amiga-news.de on AmiWest [2016](https://www.amiga-news.de/en/news/AN-2016-10-00014-EN.html) and [2024](https://amiga-news.de/en/news/AN-2024-10-00114-EN.html); `exec.doc/SetTaskAffinity`.
[^rights]: Agreements of [2009](https://www.amiga-news.de/files/hyperion_vs_cloanto/2009-12-11_amiga-hyperion_settlement-agreement.pdf) and [2026, sections 1, 3 and 4](https://www.amiga-news.de/files/2026-06-05_hyperion-amiga_settlement-agreement.pdf); [announcement of April 2004](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/90-amigaos-40-developer-pre-release-goes-gold); amiga-news.de of [April 2007](https://www.amiga-news.de/de/news/AN-2007-04-00110-DE.html), [October 2009](https://amiga-news.de/en/news/AN-2009-10-00042-EN.html), [February 2015](https://www.amiga-news.de/en/news/AN-2015-02-00018-EN.html), [April 2015](https://www.amiga-news.de/de/news/AN-2015-04-00006-DE.html), [December 2017](https://www.amiga-news.de/en/news/AN-2017-12-00038-EN.html), [February 2019](https://www.amiga-news.de/en/news/AN-2019-02-00009-EN.html), [July 2020](https://amiga-news.de/en/news/AN-2020-07-00032-EN.html), [August 2026](https://www.amiga-news.de/en/news/AN-2026-08-00028-EN.html); [documents of the appeal](https://amiga-news.de/en/static/cloanto_vs_hyperion_appeal.html); [Hyperion on the lawsuit of 2017](https://www.hyperion-entertainment.com/index.php/news/38-corporate). Legal forms: the same sources.
[^traces]: Version strings read on an installed system with FE Update 1 and later additions; the full list is in [Module Versions](../15_references/module_versions.md).
[^disagree]: [3.1](https://en.wikipedia.org/wiki/AmigaOS_version_history), with the date of exec 40.10 read in the ROM; 4.1 [gone gold](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/59-amigaos-41-gone-gold), [first users](https://amiga-news.de/en/news/AN-2008-09-00017-EN.html) and [Sam440](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/58-oem-version-of-amigaos-41-for-sam440ep-imminent); [amigaos.net](https://www.amigaos.net/content/10/history-amigaos); Classic [4.0](https://amiga-news.de/en/news/AN-2007-11-00123-EN.html), 4.1 at [Hyperion](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/144-amigaos-41-for-classics-imminent) and at [amiga-news.de](https://amiga-news.de/en/news/AN-2011-05-00032-EN.html); [X1000 in April 2012](https://amiga-news.de/en/news/AN-2012-04-00061-EN.html). Dates of the Classic disc and its version.library: read from the disc.
[^carton]: [Declaration, paragraphs 25 to 31](https://cases.justia.com/federal/district-courts/washington/wawdce/2:2007cv00631/143245/26/0.pdf), which also quotes the contract.
[^related]: MorphOS: the team's [introduction](https://www.morphos-team.net/intro) and [FAQ](https://www.morphos-team.net/faq), which also says that parts of MorphOS came from AROS. AROS: [introduction](https://aros.sourceforge.io/introduction/), with AmigaOS 3.1 as the goal of compatibility. AmigaOS 3.1.4 and 3.2: Hyperion's announcements, linked above.
