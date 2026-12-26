[← Home](../README.md) · [References](README.md)

# Sources — What Each Is Good For

<!-- type: reference -->

> **Applies to**: AmigaOS 4.0 to 4.1 Final Edition; web pages as of December 2026

## Overview

This page lists the sources on AmigaOS 4: the SDK with its headers and autodocs (the reference texts for each function), running systems, hardware manuals, the publisher's pages, community sites and open source projects. For each it says which questions it answers and which errors it is known for, because every one of them, the official ones included, is right about something and wrong about something else. The rules for conflicts are under [When Sources Disagree](#when-sources-disagree). See [Module Versions](module_versions.md) for exact library versions and [History](../00_overview/history.md) for release dates and their conflicts.

---

## Which Source for Which Question

| Question | First | Then | Not |
|---|---|---|---|
| Does this function exist, and with which arguments? | SDK `interfaces/*.h` | autodoc | web examples |
| What does it do, since when, what may it return? | autodoc | live test | autodocs of 3.x |
| Does it work on the installed version? | live test | [API Coverage](os3_api_coverage.md#declared-but-not-implemented) | the presence of a prototype |
| What is the value of a constant or the layout of a structure? | SDK header | | autodoc, forum |
| How do several functions work together? | SDK examples, wiki tutorials | os4coding.net | |
| How does the kernel do it inside? | disassembly, debug output | x5000-emu notes | wiki pages of the 4.0 era |
| What does the processor do? | Freescale manuals | QEMU source | |
| When was it released? | publisher's news item | amiga-news.de | Wikipedia alone |
| Which version belongs to which update? | `version.library` autodoc, up to FE Update 2 with Hotfix | archive of the update | wiki "AmigaOS Versions": it lists only main numbers, such as 53 for 4.1 |
| Does the board behave so? | a real board | Linux device tree, board manual | an emulator alone |

For a question about one function, the first rows of the table form a path, and the rules under [When Sources Disagree](#when-sources-disagree) decide at its end:

```mermaid
flowchart TD
    Q["question about a function"] --> H{"Declared in interfaces/*.h<br/>of the SDK?"}
    H -->|"no"| X["for the compiler it does not exist;<br/>a web example is no proof"]
    H -->|"yes"| A{"Autodoc entry?"}
    A -->|"yes"| R["read behavior, version of<br/>introduction, return values"]
    A -->|"no"| E["SDK examples, then a test"]
    R --> T{"Live test on the<br/>installed version"}
    E --> T
    T -->|"agrees"| OK["cite header, autodoc and test"]
    T -->|"disagrees with the autodoc"| C["report both, and the version tested"]
    T -->|"disagrees with the header"| W["the running module wins<br/>for that version"]
    T -->|"leaves the mechanism open"| D["disassembly: valid for<br/>that exact version only"]
```

---

## Primary: the SDK

The SDK comes from the [download page of Hyperion Entertainment](https://www.hyperion-entertainment.com/index.php/downloads?view=files&parent=30). This knowledge base uses SDK 54.25, dated 12 June 2026 in its version file and announced on 14 June. It contains the separately versioned parts execsg 54.32, dos 54.136 and USB stack 53.30.[^sdk]

| Part | Good for | Limits |
|---|---|---|
| `include/include_h/interfaces/*.h` | Every method with its C prototype and its place in the table; `DEPRECATED` marks | Lists methods that the installed system may lack; reserved slots carry `UNIMPLEMENTED` or `Private` names, but not all stubs do |
| Other headers | Structures, tags, constants; version comments beside many tags | A comment may name a constant that no header defines |
| `include/interfaces/*.xml` | Input of the tool `IDLTool`, which generates interface headers | |
| `Documentation/AutoDocs/*.doc` | Behavior, version of introduction, side conditions | Text of three decades; see below |
| `Documentation/` (other) | newlib, AHI, gdb, Warp3D multitexturing paper, tool guides | Several are upstream documents, not specific to AmigaOS |
| `Examples/` | Working patterns: classes in `GUI/`, function drivers in `USB/`, DMA in `fsldma/`, file system tests in `FastFileSystem/` | Quality varies; some use `__USE_INLINE__` |
| `*.pdf` in the root | Introduction, set-up | |

The Warp3D Nova SDK is distributed apart from this. Its headers and `Warp3DNova.doc` are the only full description of that interface; see [Warp3D Nova](../07_3d/warp3d_nova.md).

### How Far to Trust an Autodoc

An autodoc is written by the people who wrote the module. It is the best description of the *intended* behavior, but some of the text is three decades old, and four kinds of error occur regularly:

| Kind | Example | Found in |
|---|---|---|
| Outdated name | the wheel code is called `EXMCODE_INTUIWHEELDATA`, the header has `IMSGCODE_INTUIWHEELDATA` | [Intuition](../08_gui/intuition_os4.md#new-and-extended-messages) |
| Text of 3.x that no longer fits | `CreateTask()` sends the reader to `CreateProc()`, which is obsolete; the example for `ObtainQuickVector()` is 68k assembly, and the function always returns 0 since V50 | `exec.doc` |
| Rule that the code does not enforce | skip lists: duplicate keys are "an error", version 54.1 accepts them | [utility.library](../11_libraries/utility_library.md) |
| Advice that is wrong on some hardware | use of the physical PCI address as a pointer | [PCI Drivers](../14_driver_development/pci_drivers.md) |

Some methods have no entry at all: 1 of 217 public methods in exec, 9 of 212 in graphics and 24 of 222 in intuition. The article on the [layout of the SDK](../12_toolchain/sdk_layout.md#holes-in-the-autodocs) has the method of counting and the names. The PIP functions of graphics.library have an entry without a description.[^holes]

Copies of the autodocs are also on the [wiki](https://wiki.amigaos.net/wiki/Autodocs:Main). They are convenient for links, but may be of another SDK version than yours.

---

## Primary: a Running System

When documents leave a question open, ask the system itself. Each way of asking has its own blind spot:

| Method | Shows | Pitfall |
|---|---|---|
| A test program | What a call really returns | One version, one machine |
| `C:Version`, `lib_Version` | Module versions | A Kickstart module can be replaced by an update without a change of the release name |
| Kernel debug output | Boot, module initialization, alerts: [Kernel Debug Output](../13_diagnostics/kernel_debug_output.md) | Needs the debug kernel or a debug level |
| Crash log | Registers, stack, module offsets: [Crash Logs](../13_diagnostics/crash_logs.md) | |
| Disassembly of a module | Mechanism, stubs, undocumented conditions | Valid for that exact version only |

"Measured" in this base usually means measured on an emulated X5000, first with Final Edition Update 1, later also with Updates 2 and 3. Emulated Pegasos II, Sam460ex and Classic systems were added for differences between machines; the [overview of the test systems](README.md#the-test-systems) says what is not genuine about each.

An emulator answers questions about software: which exception a kernel handles, which slot is a stub. For timing, cache effects, analog hardware and errata it proves nothing.

---

## Primary: Hardware Documents

| Document | For |
|---|---|
| Freescale, *EREF: A Programmer's Reference Manual for Freescale Power Architecture Processors* | Instruction set and memory model of the e500 family |
| Freescale, *e5500 Core Reference Manual*, Rev. 4 | Core of the X5000: registers, timers, caches, MMU |
| Freescale, *e500mc Core Reference Manual*, Rev. 3 | The predecessor of the e5500, with the same model of special registers; explains points that the e5500 manual takes as known |
| Freescale, *P5020 QorIQ Integrated Processor* data sheet | Block diagram, pins, clock limits. Register descriptions are in the reference manual, not here |
| NXP, *QorIQ P5020 Reference Manual*, P5020RM, Rev. 5 | Registers of every block of the chip outside the cores. Free, but only for registered users of nxp.com |
| NXP, *QorIQ P5040 Reference Manual*, P5040RM, Rev. 3 | The same for the chip of the X5000/40; not every section has the same number |
| A-EON, *Cyrus Plus Motherboard Technical Reference Manual* 1.1.1 ([online viewer](https://www.manualslib.com/manual/1379947/A-Eon-Amigaone-X5000.html)) | Board of the X5000: wiring, GPIO, interrupts, board logic, Xena, slots |
| *System V ABI, PowerPC Processor Supplement* (1995) | Stack frame and argument passing: [PowerPC ABI](../04_executables/ppc_abi.md) |
| Data sheets of peripheral chips | Registers for driver writers. On the X5000: Microchip MCP7941x (clock), Micrel KSZ9021RN (Ethernet PHY), Pericom PI7C9X111SL (PCI bridge) |

The manufacturer is now NXP. Old direct links to these files often fail, among them the usual paths for the P5020 and e5500 documents; search by title on [nxp.com](https://www.nxp.com/) instead.[^web] When you read them, remember that PowerPC manuals number bit 0 as the most significant bit. The P5020 manual is not uniform: its chapters on USB and SATA count little-endian registers the other way, with bit 31 as the most significant.

---

## The Publisher

Hyperion's own pages are the first place for dates, and a poor one for behavior. An announcement also stays online when the plan has changed.

| Source | Good for | Known weakness |
|---|---|---|
| [Hyperion Entertainment news](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x) | Release announcements with dates | Announcements of *plans* stay online beside those of facts. For 4.1 they say "mid Q3", then "mid August"; the item on the Final Edition says September 2008: see [History](../00_overview/history.md) |
| [Download page](https://www.hyperion-entertainment.com/index.php/downloads?view=files&parent=30) | What is offered now, archive names, sizes, dates | Descriptions are not always updated: the entry of `SDK_54.25.lha` is described as version 53.34 |
| amigaos.net | [History](https://www.amigaos.net/content/10/history-amigaos) with a date for each release up to FE Update 1, [supported hardware](https://www.amigaos.net/content/72/supported-hardware), features | The history ends in December 2016. Marketing text; use for "announced feature", not for behavior |
| [wiki.amigaos.net](https://wiki.amigaos.net/wiki/Main_Page) | Manual texts, [AmigaOS Versions](https://wiki.amigaos.net/wiki/AmigaOS_Versions) from 0.7 to 4.1 by main number, [Debug Kernel](https://wiki.amigaos.net/wiki/Debug_Kernel), [Release Notes of the SDK](https://wiki.amigaos.net/wiki/SDK_Release_Notes), library tutorial | Much is the 3.x manual in revision: the Workbench manual carries a notice that parts may not yet apply. The SDK notes end at 53.34; the later ones are in the file `sdk_relnotes` of the SDK archive |
| [Hyperion forum](https://forum.hyperion-entertainment.com/) | Support questions, statements about single functions and bugs | A post is a lead; check the date and who wrote it |

---

## Community and Press

| Source | Good for | Known weakness |
|---|---|---|
| [os4coding.net](https://os4coding.net/) | Programming questions and tutorials for OS 4; active in December 2026 | Old answers refer to old SDKs |
| [amiga-news.de](https://amiga-news.de/en/) | Dated news with an archive that covers the whole life of OS 4; copies of court documents | Repeats announcements; the date is that of the report |
| [amigans.net](https://www.amigans.net/) | User experience, hardware reports, forums of projects | Opinion and measurement mixed |
| [os4depot.net](https://os4depot.net/) | Programs with source, ports, small libraries | Read the license of each archive |
| [Aminet](https://aminet.net/) | The general Amiga archive, with mirrors of old documents | For all Amiga systems: check the architecture of each entry |
| [Intuition Base](https://intuitionbase.com/) | Reviews and speed tests of new boards and cards | Compare only numbers from the same article |
| [exec.pl](https://amigaos.exec.pl/os4preupd-historia.html) | Contents of the developer pre-release updates | Private page, Polish |
| wiki.amiga.org, [archived copy](https://web.archive.org/web/20261013145933/https://wiki.amiga.org/index.php?title=X5000) of October 2026 | User notes on X5000 and Radeon HD | Individual experience. The server itself refused every page on 23 December 2026 |
| Wikipedia ([AmigaOS 4](https://en.wikipedia.org/wiki/AmigaOS_4)) | Overview, list of further sources | Some release dates differ from the publisher's by days. The former separate page on the version history now leads to a section of this article. Use it to find a source, not as the source |

---

## Open Source to Read

AmigaOS 4 itself is closed, but several programs around it are not, and they show from the outside what the system expects:

| Project | Shows |
|---|---|
| [QEMU](https://www.qemu.org/docs/master/system/ppc/amigang.html) | AmigaOne, Pegasos II and Sam460ex machines; which parts OS 4 needs from the hardware |
| [BBoot](https://codeberg.org/qmiga/bboot) | A small loader for the emulated AmigaOne and Pegasos II that starts a zip archive of the Kickstart: the handover to the kernel, and which PCI devices the firmware must configure |
| [minQEMU](https://github.com/derfsss/minQEMU) | An independent X5000 machine for QEMU on Windows; beta by its own statement |
| [clib4](https://github.com/AmigaLabs/clib4) | A C library for OS 4 only, made from clib2: how POSIX calls map to dos and exec |
| Linux, [device tree of the P5020](https://github.com/torvalds/linux/blob/master/arch/powerpc/boot/dts/fsl/p5020si-post.dtsi) | Addresses and interrupt numbers of the chip |
| [AHI](../09_devices/ahi_audio.md), in the SDK under `Documentation/AHI` and `Examples/AHI` | Audio driver interface |
| [P96 driver documentation of iComp](https://wiki.icomp.de/wiki/P96_Driver_Development) | The 3.x side of the graphics driver interface. OS 4 has its own version of it: [Graphics Drivers](../06_graphics/graphics_drivers.md) |

---

## Background on AmigaOS 3.x

| Source | Use |
|---|---|
| NDK 3.1 and NDK 3.2 | Function lists and autodocs of the ancestor and of the sibling; basis of [API Coverage](os3_api_coverage.md) |
| [amiga-bootcamp](https://github.com/alfishe/amiga-bootcamp) | Custom chips, HUNK format, 68k assembly |
| *Amiga ROM Kernel Reference Manuals* | Concepts of Exec, Intuition and DOS. The developer section of the wiki covers the same subjects, updated for 4.0 and higher by its own statement |

A 3.x text explains *why* a mechanism exists. It never proves how OS 4 implements it. Library offsets, `A6`, `MEMF_CHIP` and planar bitmaps are the usual false carry-overs; see [AmigaOS 4 for 3.x Programmers](../00_overview/os4_for_3x_programmers.md).

---

## Not Public

"x5000-emu" in the footnotes of this knowledge base is a private project: an emulated X5000 with notes on boot chain, kernel, drivers and defects. You cannot look up these notes. Most of them rest on disassembly or on tests in the running system, so the articles quote module, version and offset, with which a claim can be checked in the original binary.

The source code of AmigaOS 4 is proprietary. For the firmware that is delivered with the X5000 and for the loader amigaboot, a search of GitHub, Codeberg and the web in December 2026 found no published source. An independent open replacement for the firmware is in development, [u-boot_X5000](https://github.com/derfsss/u-boot_X5000).[^search]

The settlement agreements between Hyperion and the Amiga companies are public: [2009](https://www.amiga-news.de/files/hyperion_vs_cloanto/2009-12-11_amiga-hyperion_settlement-agreement.pdf), as an exhibit of the judgment, and [2026](https://www.amiga-news.de/files/2026-06-05_hyperion-amiga_settlement-agreement.pdf).

---

## When Sources Disagree

| Conflict | Rule | Case |
|---|---|---|
| Header against autodoc | The header wins: the compiler uses it | Warp3D constants with two spellings, [Warp3D](../07_3d/warp3d.md) |
| Autodoc against live system | Report both, and say on which version the test ran | 15 soft links as a limit, [Examining Objects](../05_dos/examining_objects.md#the-limit-of-15-soft-links) |
| Header against live system | The running module wins for that version | `DoPkt64()`: declared, stub in dos 53.158, a real function in 54.112 and 54.136 |
| Publisher against press | The publisher for the date, unless the item announces a future event | Table of dates in [History](../00_overview/history.md) |
| Publisher against publisher | Give both | Release of 4.1: August or September 2008 |
| Emulator against board manual | The manual, until somebody measures a board | [Interrupts and Timers](../01_hardware/x5000/interrupts_and_timers.md) |

---

## References

- SDK 54.25: `SDK-Version.txt`, `dos_sdk_version.txt`, `execsg_sdk_version.txt`, `usb_stack_sdk_version.txt`, directories `include`, `Documentation`, `Examples`
- All web pages linked above

## See Also

- [Module Versions](module_versions.md)
- [AmigaOS 4 Versions](../00_overview/os_versions.md)
- [History](../00_overview/history.md)
- [API Selection](api_selection.md)

[^sdk]: `SDK-Version.txt` and the `*_sdk_version.txt` files of the SDK; the table below from the directories of SDK 54.25.
[^holes]: Interface headers compared with the autodocs of SDK 54.25.
[^web]: All links of this article were opened on 23 December 2026 and compared with what the tables say about them. Two did not answer as expected: wiki.amiga.org refused access, and nxp.com returned an error to a command-line download, so its front page was not seen. Direct links to the manuals of the e5500 and e500mc, the EREF and the P5020 data sheet returned "not found".
[^search]: The search is recorded in x5000-emu, `docs/public-sources.md`.
