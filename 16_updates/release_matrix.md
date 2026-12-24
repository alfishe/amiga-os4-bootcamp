[← Home](../README.md) · [Updates and Releases](README.md)

# Release Matrix — Dates, Packages, Prerequisites, Module Versions

<!-- type: reference -->

> **Applies to**: AmigaOS 4.0 for Classic Amigas (2007) to AmigaOS 4.1 Final Edition Update 3 (2025)

## Overview

The release matrix lists every release of AmigaOS 4 from 4.0 (2007) to Final Edition Update 3 (2025) that could be examined: its date, its packages, what it requires, which machines it serves, and the version of some fifty modules in it. Use it to name a release from the version numbers in a crash log, or to find out which update contains a module version that your program needs. What the numbers and the `V5x` marks mean is explained in [Versions](../00_overview/os_versions.md); what changed is told in the articles on [4.0 to Update 6](os40_to_update6.md), on the [Final Edition and its Update 1](final_edition_and_update1.md), on [Update 2 of the Final Edition](../00_overview/update2_changes.md) and on [Update 3 of the Final Edition](update3.md).

## Names and Sources

"4.1 Update 3" is from August 2011, "4.1 Final Edition Update 3" from October 2025. This section always writes FE or "Final Edition" for the second line.

The numbers were read from the files on the original discs and in the archives, not from announcements, and that matters. The disc of 4.1 Update 2 calls itself by the number of Update 1, a few Final Edition discs bring back older files than the updates before them, and several files share a version number and differ inside.

## Recognize a Release

Three version numbers name a release. A Shell shows them:

```sh
Version version.library
Version exec.library
Version dos.library
```

Look up version.library first and confirm with exec and dos. Single modules can be newer, because AmiUpdate delivered components between releases from 2012 on.[^recognize]

| version.library | exec | dos | Release |
|---|---|---|---|
| 52.2 | 52.15 | 52.22 | 4.0 Classic |
| 53.2 | 53.16 | 53.58 | 4.1 Update 2, installed from the Classic disc |
| 53.3 | 53.12 | 53.58 | 4.1 Update 2 on a Pegasos II; other machines probably the same |
| 53.7 | 53.22 | 53.76 | 4.1 Update 3 |
| 53.8 | 53.25 | 53.90 | 4.1 Update 4 |
| 53.10 | 53.34 | 53.112 | 4.1 Update 5 |
| 53.11 | 53.34 | 53.112 | 4.1 Update 6 |
| 53.14 | 53.70 | 53.157 | Final Edition |
| 53.15 | 53.89 | 53.158 | FE Update 1, or the X5000 disc |
| 53.17 | 54.28 | 54.107 | FE Update 2 |
| 53.18 | 54.30 | 54.112 | FE Update 2 with Hotfix |
| 53.21 | 54.57 | 54.136 | FE Update 3 |

You should not meet 53.12 or 53.13: the autodoc reserves them for Updates 7 and 8 of AmigaOS 4.1, which were never released.

The release string is less precise than the number. It does not contain the word "Hotfix": 53.18 answers "Release 4.1 - Final Edition Update 2", the same text as FE Update 2 without it.

**For a program this table is the wrong tool.** A program tests the version of the library that it calls. The table is for people who read a crash log or a bug report.

## Releases

| Release | Public date | Package examined | Kernel | version.library | Needs | Content in one line |
|---|---|---|---|---|---|---|
| 4.0 for Classic | 30 Nov 2007 | disc 52.21 (19.11.2007) | 52.15 (20.9.2007) | 52.2 | – | complete system for BlizzardPPC and CyberStormPPC |
| 4.1 with Update 2, Classic | 17 or 18 May 2011 | disc 53.46 (13.4.2011) | 53.16 (21.2.2011) | **53.2** | – | complete system; paging to disk and Zorro memory, notifications, JXFS |
| 4.1 Update 3 | 29 Aug 2011 | archive | 53.22 (22.8.2011) | 53.7 | Update 2 | USB 2.0, I2C on the Sam boards, DOS with argument checks |
| 4.1 Update 4 | 22 Dec 2011 | archive | 53.25 (9.12.2011) | 53.8 | Update 3 | ROM files of old Amigas for UAE, vector-port file systems in DOS, fixes |
| 4.1 Update 5 | 16 Aug 2012; X1000 disc January 2012 (press release of 25 January) | archive | 53.34 (15.7.2012) | 53.10 | Update 4 | DMA copy on the 440EP and 460EX, UDMA by default, camd.library |
| 4.1 Update 6 | 30 Nov 2012 | archive | none | 53.11 | Update 5 | AmiUpdate and its preferences; 12 program files in total |
| 4.1 Final Edition | 18 Dec 2014 | discs for Pegasos II, Sam460ex and Classic | 53.70 (16.10.2014) | 53.14 (8.10.2014) | – | complete system; one graphics.library, new console, extended memory |
| Final Edition, X5000 | 30 Nov 2016, called pre-release | disc 53.25 (28.11.2016) | 53.89 (28.11.2016) | 53.15 (7.5.2016) | – | complete system at the level of FE Update 1, plus X5000 drivers |
| FE Update 1 | 31 Dec 2016 | archive | 53.89 (28.11.2016) | 53.15 (28.12.2016) | Final Edition | fixes in all areas, MUI 5, MiniGL 2.21 |
| FE Update 2 | 23 Dec 2020 | archive, two builds | 54.28 (21.12.2020) | 53.17 | FE Update 1 | more than 200 components, new functions in exec and dos |
| FE Update 2, Hotfix | 12 Jan 2021 | hotfix 53.8 and full archive 53.14, both of 12.1.2021 | 54.30 (1.1.2021) | 53.18 | FE Update 2; for the full archive FE Update 1 | six replaced modules, a new debug kernel, and the two MUI libraries of the second December build |
| FE Update 3 | 18 Oct 2025 | archive 53.34 (17.10.2025) | 54.57 (29.7.2023) | 53.21 (28.8.2024) | FE Update 2 with Hotfix | new kernels, dos 54.136, USB isochronous transfers, Roadshow 1.15 |

<img src="assets/release_time_axis.svg" width="1000" alt="Time axis from 2007 to 2026 with twelve releases and the kernel of each: 4.0 Classic with 52.15 in 2007, five releases of 4.1 between May 2011 and November 2012 with 53.16 to 53.34, the Final Edition with 53.70 in December 2014, the X5000 disc and FE Update 1 with 53.89 at the end of 2016, FE Update 2 with 54.28 and its Hotfix with 54.30 around the turn of 2020 to 2021, FE Update 3 with 54.57 in October 2025">

*The table makes the releases look evenly spaced. On the axis five of the twelve fall into the 18 months from May 2011 to November 2012; after that come gaps of two years, almost two, four and almost five years in which no package changed an installed system.*

The numbers in the column "Package examined" (disc 53.25, hotfix 53.8, archive 53.14 and 53.34) are a numbering of the packages and discs of its own. Do not compare them with the numbers of version.library, of a kernel or of an SDK: 53.14 is also the version.library of the Final Edition, and 53.34 is also a kernel of 2012 and an SDK of 2021.

Public dates and package dates are different things, and in one case even the public date is disputed.[^releases] amigaos.net lists "April 2011" for the Classic edition with Update 2 and, as a second entry, 17 May 2011; dealers had it on 18 May. April fits the date of the disc. The version.library on this disc is 53.2 of 2.12.2009, which the autodoc assigns to Update 1 (Update 2 should have 53.3), although the start script of the disc says "AmigaOS 4.1 Update 2". A tool that maps this number to a release name gives the wrong answer on such a system.

The X1000 got its system on discs of its own, which were not available for this comparison. No kernel for it is in Updates 3 to 6. Update 6, which has no kernel at all, is the first archive here that knows the machine; its folders are AmigaOne, AmigaOne X1000, Pegasos II, Sam440EP and Sam460ex, none for Classic Amigas. The first package here with an X1000 kernel is FE Update 1. An X5000, on the other hand, needs no FE Update 1: its disc has that level already, and the archive has no X5000 kernel.

### Final Edition Disc Images

The discs of 2014 have a media number per machine: 53.54 for the Pegasos II, 53.58 for the Sam460ex and 53.71 for Classic. The first one is also written on the disc, in `CD-Version.txt`: "AmigaOS-Pegasos2 53.54 (28.10.2014)".

The Classic image described here is a later pressing. Its volume was created on 18 May 2015, and one file, `KickLayout-A3000`, is dated 29 April 2015; all others are from 23 November 2014 or older. The disc of December 2014 probably differs in that one file.

Not every image in circulation is a release. One named "Classic Final Edition", with 661 MB, contains all 11,388 files of disc 53.71 unchanged, plus a drawer `Update` with the FE Update 1 archive, the same archive unpacked, and a boot floppy image `BootFloppy-3K.adf`. Its volume was written on 5 May 2017 with UltraISO, a general image editor, and has no version of its own. It looks like a private combination. Its Kickstart is still that of 2014, so **it installs the Final Edition without the update**.[^images]

### How the Packages Depend on Each Other

```mermaid
flowchart LR
    U2["4.1 Update 2 (disc)"] --> U3["Update 3"] --> U4["Update 4"] --> U5["Update 5"] --> U6["Update 6"]
    FE["Final Edition (disc)"] --> F1["FE Update 1"]
    X5["Final Edition X5000 (disc)"] --> F2["FE Update 2"]
    F1 --> F2 --> HF["Hotfix"] --> F3["FE Update 3"]
    F1 --> F2C["FE Update 2, full archive of January 2021"] --> F3
    X5 --> F2C
```

The line of 2011 and 2012 is a strict chain: each archive contains only what changed since the one before, and each read-me says that it does not work on anything older. A disc cuts the chain, because it contains the whole system. From Update 6 to the Final Edition no archive is known, so the way there is a new installation.

The diagram shows the Classic line, where Update 2 came as a disc. On the AmigaOne, Sam440ep and Pegasos II, Update 2 was itself an update and needed Update 1, which had to be installed on a clean partition.[^chain]

### Prerequisite Tests of the Installers

The old archives ask you to check the prerequisite yourself. From FE Update 2 on, the script runs `Version` on `LIBS:version.library` and stops when the number is too low:[^installers]

| Package | Test | Refuses |
|---|---|---|
| Updates 3, 4, 5, 6 | none; the welcome page asks the user to check | nothing |
| FE Update 1 | none | nothing |
| FE Update 2, all builds | version.library 53.15 or newer | an original Final Edition |
| FE Update 2 Hotfix | 53.17 or newer | FE Update 1 |
| FE Update 3 | 53.18 or newer | FE Update 2 without the Hotfix |

So the old archives install on a system that skipped a step, and leave a mixture of module versions. The newer test has a gap too. It looks at `LIBS:` of the **running** system, while you can choose another partition as destination; an update of a second installation is not protected by it. FE Update 3 asks the user to check this case himself. A version.library that was restored from a backup breaks the chain in the same way.

### Which Machines a Package Serves

| Package | A1 | X1000 | X5000 | Pegasos II | Sam440 | Sam460 | Classic |
|---|---|---|---|---|---|---|---|
| Final Edition, discs seen | not seen | not seen | yes, 2016 | yes | not seen | yes | yes |
| Updates 3, 4, 5 | yes | – | – | yes | yes | yes | yes |
| Update 6 | yes | yes | – | yes | yes | yes | common files only |
| FE Update 1 | yes | yes | – | yes | yes | yes | yes |
| FE Update 2, both builds, and Hotfix | yes | yes | yes | yes | yes | yes | yes |
| FE Update 3 | yes | yes | yes | yes | yes | yes | yes |

"A1" is the first AmigaOne line (SE, XE, Micro). The Sam460ex disc is also the one for the AmigaOne 500, as its installer says. FE Update 3 has a newlib.library for the A1222, but no kernel. Machines are explained in [Hardware Platforms](../00_overview/hardware_platforms.md).[^machines]

All kernels of a package have the same version and date but different contents, because a kernel is built per machine. "exec 53.89" therefore names a source level, not a file.

## Modules by Release

Almost every line gets a new number at three points: from 4.0 to 4.1, from Update 6 to the Final Edition, and from FE Update 1 to FE Update 2. Updates 3 to 6 are small, with 12 to 232 program files each. Do not read "54" as "newer than the release 53". The major number changes when a module gets a new development line, graphics and intuition in 2014, datatypes and locale in 2016, exec and dos in 2020.

Some modules hardly move. FastFileSystem has the same version, 53.2 of 11.3.2009, since the 4.1 disc; SmartFilesystem and hunk.library have not changed since Updates 5 and 3. usbsys.device stood at 53.12 through Update 4, Update 5, the Final Edition and FE Update 1; only the X5000 disc of 2016 had 53.14, and other machines got a newer file four years later, with FE Update 2.

How to read the tables:[^modules]

- A number is a version **contained in that package**. A dot means that the package has no newer file, so the version to the left stays in place.
- A dash means that no such Kickstart file or library is in the package or before it; "gone" means that the file was dropped, because its library moved into `graphics.library.kmod`.
- "X5000:" marks a version that is on the X5000 disc but **not** in the FE Update 1 archive. Other machines keep the version to the left.
- An arrow separates the first FE Update 2 from its Hotfix.
- Update 6 has no column. From these tables it contains only workbench.library 53.49 and version.library 53.11.

### Kernel and AmigaDOS

| Module | 4.0 Classic | 4.1 U2 | U3 | U4 | U5 | FE | FE U1 | FE U2 | FE U3 |
|---|---|---|---|---|---|---|---|---|---|
| kernel (exec) | 52.15 | 53.16 | 53.22 | 53.25 | 53.34 | 53.70 | 53.89 | 54.28 → 54.30 | 54.57 |
| dos | 52.22 | 53.58 | 53.76 | 53.90 | 53.112 | 53.157 | 53.158 | 54.107 → 54.112 | 54.136 |
| elf | 52.4 | 53.12 | 53.14 | 53.17 | 53.18 | 53.19 | 53.27 | 53.30 | 54.5 |
| hunk | 52.5 | 53.3 | 53.4 | · | · | · | · | · | · |
| newlib | 52.38 | 53.10 | 53.18 | · | 53.19 | 53.30 | X5000: 53.36 | 53.61 → 53.62 | 53.87 |
| petunia | 52.5 | 53.3 | · | · | 53.4 | 53.6 | · | · | · |
| ramlib | 52.1 | 53.10 | 53.19 | · | · | · | · | 54.2 | · |
| shell | 52.5 | 53.7 | · | 53.9 | 53.12 | 53.15 | · | · | · |
| con-handler | 52.3 | 53.1 | · | · | · | 53.72 | 53.78 | 53.82 | · |
| console.device | 52.4 | 53.1 | · | · | · | 53.83 | 53.99 | 53.105 | 53.130 |
| ram-handler | 52.2 | 53.2 | 53.3 | · | · | 53.171 | 53.172 | 54.24 | · |
| env-handler | 52.2 | · | · | · | · | 54.5 | · | 54.18 | · |
| bootmenu | 52.4 | 53.3 | · | · | · | 53.6 | 53.12 | · | · |
| version.library | 52.2 | 53.2 | 53.7 | 53.8 | 53.10 | 53.14 | 53.15 | 53.17 → 53.18 | 53.21 |

### Graphics and GUI

| Module | 4.0 Classic | 4.1 U2 | U3 | U4 | U5 | FE | FE U1 | FE U2 | FE U3 |
|---|---|---|---|---|---|---|---|---|---|
| graphics | 52.1 | 53.4 | · | · | · | 54.148 | 54.226 | 54.248 | 54.256 |
| layers | 52.1 | 53.5 | 53.6 | 53.7 | · | gone | – | – | – |
| rtg | 41.4301 | 41.4340 | 41.4355 | · | 53.28 | gone | – | – | – |
| Picasso96API | 2.344 | 2.356 | · | 2.359 | 53.4 | gone | – | – | – |
| PCIGraphics.card | 52.4 | 53.2 | · | · | 53.4 | 53.9 | 53.15 | 53.18 | · |
| ATIRadeon.chip | 52.6 | 53.20 | 53.23 | · | 53.25 | 53.28 | 53.29 | · | · |
| intuition | 52.4 | 53.30 | 53.32 | 53.35 | · | 54.10 | 54.26 | 54.28 | 54.33 |
| window.class | 52.1 | 53.34 | 53.42 | 53.48 | · | 54.1 | 54.7 | 54.14 | 54.16 |
| layout.gadget | 52.2 | 53.17 | 53.19 | · | · | 54.2 | · | 54.8 | 54.10 |
| workbench | 52.8 | 53.25 | 53.37 | 53.42 | 53.45 | 53.53 | · | 53.62 | 53.67 |
| icon | 52.4 | 53.12 | 53.13 | · | · | 53.16 | · | 54.6 | · |
| asl | 52.5 | 53.38 | 53.45 | · | 53.46 | 53.49 | · | 53.54 | · |
| application | 52.1 | 53.10 | 53.12 | · | · | · | · | 53.29 → 53.30 | · |
| datatypes | 52.3 | 53.4 | · | · | · | · | 54.6 | 54.7 | 54.9 |
| diskfont | 52.5 | 53.4 | · | · | · | 53.5 | 53.9 | 53.13 | · |
| locale | 52.4 | 53.3 | · | 53.4 | · | 53.7 | 54.2 | · | · |
| Warp3D | 52.1 | 53.1 | 53.7 | · | 53.13 | 53.22 | 53.27 | · | · |
| minigl | 1.4 | 2.2 | 2.5 | · | · | · | 2.21 | 2.24 | · |
| muimaster | 20.2282 | 20.2309 | 20.2328 | 20.2336 | 20.2344 | 20.6271 | 21.1 | 21.210 | 21.227 |

rtg.library, Picasso96API.library and layers.library still open by name; see [The Graphics Stack](../06_graphics/graphics_stack.md). The Pegasos II disc has a leftover file, `LIBS:Picasso96API.library` 2.356 of 2009.

### Devices, USB and file systems

| Module | 4.0 Classic | 4.1 U2 | U3 | U4 | U5 | FE | FE U1 | FE U2 | FE U3 |
|---|---|---|---|---|---|---|---|---|---|
| timer.device | 52.4 | 53.1 | · | · | · | 53.2 | · | 53.4 | · |
| input.device | 52.2 | 53.3 | · | · | 53.4 | 53.5 | · | 53.6 | · |
| keyboard.device | 52.1 | · | 53.5 | · | 53.10 | 53.11 | X5000: 53.12 | · | · |
| usbsys.device | 52.8 | 53.6 | 53.11 | 53.12 | · | · | X5000: 53.14 | 53.22 | 53.31 |
| massstorage.usbfd | 52.9 | 53.6 | 53.13 | · | · | 53.39 | 53.83 | 53.84 | 53.86 |
| hub.usbfd | 52.4 | 53.6 | 53.8 | · | · | 53.10 | · | 53.11 | 53.20 |
| ehci.usbhcd | – | – | 53.15 | 53.17 | · | 53.18 | 53.24 | 53.26 | 53.42 |
| ohci.usbhcd | – | – | 53.18 | 53.19 | · | · | 53.21 | 53.22 | 53.24 |
| uhci.usbhcd | – | – | 53.7 | 53.12 | · | 53.13 | · | 53.15 | 53.16 |
| mounter.library | – | – | – | – | – | 53.2 | 53.19 | 53.20 | · |
| sii3112ide.device | – | 53.3 | 53.8 | · | 53.15 | 53.20 | · | 53.22 | · |
| SmartFilesystem | 1.277 | 1.286 | · | · | 1.290 | · | · | · | · |
| CDFileSystem | 52.11 | 53.2 | · | · | · | 53.4 | · | 53.8 | · |
| FastFileSystem | 52.5 | 53.2 | · | · | · | · | · | · | · |
| nonvolatile | – | 53.2 | · | · | 53.5 | · | X5000: 54.2 | 54.7 | · |
| bsdsocket | 4.289 | 4.292 | · | 4.302 | 4.307 | · | · | · | 4.370 |
| pthreads | 52.2 | 53.7 | · | · | 53.9 | 53.11 | · | 53.12 | · |

A SmartFilesystem 1.293 or diskcache.library 3.31 on your disk does not come from AmigaOS but from [Enhancer Software](enhancer_software.md).

### Exceptions to the Tables

An installed 4.1 Update 2 does not have the dos of its own disc. The disc starts with dos 53.48 from its Kickstart folder, and the installer then copies dos 53.58 from the drawer `Installation-Files` over it. The table shows 53.58.

The column FE holds for all three discs of 2014. Every module in the tables that is on a disc has the same version on the others and, except for two, the same bytes. The two are the kernel, built per machine, and newlib 53.30, with one build for the Sam460ex and one for the Pegasos II and Classic. The Classic disc has no EHCI, OHCI and UHCI drivers. Outside these tables the discs do differ: see [The Three Discs of 2014](final_edition_and_update1.md#the-three-discs-of-2014-are-not-the-same).

The change logs do not always agree with the files, and the tables follow the files. FE Update 1 announces `datatypes.library` 54.7 and contains 54.6. FE Update 2 announces IPrefs 53.28, launch-handler 54.28 and `System/Mounter` 53.1 and contains 53.29, 53.39 and 53.2. For FE Update 3 see [Version Mismatches](update3.md#version-mismatches-between-change-log-and-files).[^logfile]

## Same Version Number, Different File

A version check cannot see a file that was rebuilt under its old number, and there are more of these than one would like: up to 25 per package, in the column "Same version, other bytes".[^counts]

| Package | ELF files | New names | Other version | Same version, other bytes | Identical to an earlier package |
|---|---|---|---|---|---|
| 4.0 Classic disc | 753 | 753 | – | – | – |
| 4.1 Update 2 Classic disc | 859 | 121 | 380 | 4 | 354 |
| Update 3 | 232 | 40 | 167 | 23 | 2 |
| Update 4 | 160 | 5 | 131 | 23 | 1 |
| Update 5 | 166 | 6 | 135 | 10 | 15 |
| Update 6 | 12 | 8 | 4 | 0 | 0 |
| Final Edition, Sam460ex disc | 877 | 81 | 345 | 25 | 426 |
| Final Edition, X5000 disc | 901 | 40 | 166 | 22 | 673 |

<img src="assets/package_composition.svg" width="1000" alt="Stacked bars to one scale for eight packages: the discs hold 753, 859, 877 and 901 ELF files, the archives of Updates 3 to 6 hold 232, 160, 166 and 12; each bar is split into new names, other versions, same version with other bytes, and files identical to an earlier package">

*Two things to see: how small an update archive is beside a disc, and the thin bright slice of files that changed under an unchanged version number. On the X5000 disc three quarters of the files are identical to an earlier package.*

"New names" are paths that no earlier package in the table has, so a moved file counts as new. The Pegasos II disc has 873 ELF files by the same count. 859 of them are byte for byte the files of the Sam460ex disc, 7 have the same path and other bytes, and 7 exist only on the Pegasos II disc; 11 files of the Sam460ex disc are missing.

These are the cases that matter for a bug report, and how to tell them apart:[^builds]

| Name | Builds | How to tell them apart |
|---|---|---|
| version.library 53.15 | 7.5.2016 on the X5000 disc; 28.12.2016 in the FE Update 1 archive | the date in the version string: `Version FULL` |
| kernel 53.70, kernel 53.89 | one per machine, all with one date: 16.10.2014 and 28.11.2016 | the machine name behind the version, such as "Pegasos 2 version"; size and checksum |
| newlib.library 53.30 | two builds of 12.2.2014: Sam460ex disc; Pegasos II and Classic discs | size: 574,888 and 574,912 bytes |
| "AmigaOS 4.1 Final Edition Update 1" | the X5000 disc has several newer modules in Kickstart than a machine that was updated by the archive | newlib 53.36 against 53.30, usbsys.device 53.14 against 53.12 |
| FE Update 2, December 2020 | two archives. The second adds guigfx.library 20.0 and render.library 40.8 for MUI; everything else is identical | presence of the two files |
| FE Update 2, January 2021 | the full archive 53.14 with the Hotfix included, and the Hotfix 53.8 alone | same modules after the installation |
| wbstartup.library 53.6 | 8.12.2009 and 19.11.2011 (Update 4) | the date |

The two FE Update 2 levels differ in few modules: the kernel (54.28 → 54.30) with its debug build, dos.library (54.107 → 54.112), newlib.library (53.61 → 53.62), application.library (53.29 → 53.30), textclip-handler (53.3 → 53.4) and version.library (53.17 → 53.18). The read-me file of the full archive is the same as in December and does not mention the exchange. Its ChangeLog lists the new versions and marks version.library 53.18 as "Update 2 Hotfix".

### Downgrades by Installation

A newer package can bring an **older** file back. No change log mentions these cases:[^downgrades]

| File | Before | After |
|---|---|---|
| `generic_keyboard.driver` (AmigaInput) | 52.1 in 4.0, again 52.1 in Update 3 | 51.3 on the 4.1 disc of 2011, again 51.3 on all Final Edition discs |
| `C:RoadshowControl` | 4.8 in Update 4 | 4.7 on the Final Edition discs |
| `C:Traceroute` | 4.7 in Update 4 | 4.6 on the Final Edition discs |
| `Prefs/Serial` | 53.2 in Update 3 | 52.1 on the Final Edition discs |
| `solo_one.audio` (AHI) | 5.6 on the 4.1 disc of 2011 | 5.4 on the Final Edition discs |

Each time an archive carried a newer file, and the next disc was built without it. The cause is not documented; a disc source tree that did not get the change is the simplest explanation. If a bug that was fixed in Update 3 or 4 is back in the Final Edition, compare the file first. Errors that a *newer* file brought are in [Regressions](regressions.md).

## Releases Not Examined

| Release | State |
|---|---|
| Developer Pre-release of 2004 and the updates to it | no files found; the known numbers are in [Versions](../00_overview/os_versions.md#kernel-and-system-libraries-by-release) |
| 4.0 July 2007 Update | no files found |
| 4.1, first edition (2008), the two Quick Fixes (2009) and Update 1 (2010) | no files found |
| Update 2 for machines other than Classic | not available as an original package; the numbers under [Recognize a Release](#recognize-a-release) are from one crash log |
| X1000 discs | no files found |
| Final Edition discs for the A1, Sam440 and X1000 | no files found. The three discs of 2014 seen here agree in every main module, and published crash logs of a Sam440 and an X1000 name the same version.library, exec and dos[^modules] |
| Classic Final Edition disc in its first pressing of December 2014 | not seen, only the image of May 2015 |
| Modules delivered only through AmiUpdate | not visible in this comparison |

## References

- Discs: 4.0 Classic 52.21; 4.1 with Update 2 Classic 53.46; Final Edition for the Pegasos II (53.54), the Sam460ex (53.58) and Classic (53.71); Final Edition for the X5000 53.25.
- Archives: 4.1 Updates 3, 4, 5 and 6, with ReadMe and `install.py`; FE Update 1, ChangeLog 1.10; FE Update 2 (two builds and the reissue 53.14) and Hotfix 53.8; FE Update 3 53.34.
- SDK 54.25 autodocs: `version.doc/-Releases-`
- [History of AmigaOS](https://www.amigaos.net/content/10/history-amigaos) (amigaos.net)
- Hyperion Entertainment: [Update 3](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/145-amigaos41update3), [Update 4](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/146-amigaos41update4), [Final Edition](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/158-amigaos-41-final-edition-now-shipping), [FE Update 1](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/177-announcing-amigaos-41-final-edition-update-1), [news page](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x)
- [Update 6 released](https://amiga-news.de/en/news/AN-2012-12-00001-EN.html) (amiga-news.de)

## See Also

- [Final Edition Update 3](update3.md)
- [Regressions](regressions.md): what a release broke, repaired or left broken
- [Kernel and DOS History](kernel_dos_history.md)
- [Versions of AmigaOS 4](../00_overview/os_versions.md): how a program asks, and what the `V` marks mean
- [Module Versions](../15_references/module_versions.md): all modules of the X5000 reference system
- [What FE Update 2 Changed](../00_overview/update2_changes.md)
- [Graphics and GUI History](graphics_gui_history.md)
- [Kicklayout and the Loader](../02_boot/kicklayout_and_loader.md): where the Kickstart modules are listed

[^recognize]: Versions from the packages. The row 53.3 is from a [crash log of a Pegasos II](https://forum.hyperion-entertainment.com/viewtopic.php?p=2312) of June 2011 and agrees with `version.doc/-Releases-`. Confirmed on the emulated X5000 with FE Update 1 (53.15, exec 53.89, "Release 4.1 - Final Edition Update 1"), with the Hotfix (53.18, exec 54.30) and with FE Update 3 (53.21, exec 54.57, "Release 4.1 - Final Edition Update 3"). Unreleased updates: `version.doc/-Releases-`. Delivery by AmiUpdate: [amiga-news.de](https://amiga-news.de/en/news/AN-2012-12-00001-EN.html).
[^logfile]: ChangeLog of FE Update 1 under Datatypes, of FE Update 2 under AmigaDOS, Handlers and System, against the version strings of the files.
[^releases]: Public dates with all links in [History](../00_overview/history.md); for the 2011 Classic edition [amigaos.net](https://www.amigaos.net/content/10/history-amigaos) and [amiga-news.de](https://amiga-news.de/en/news/AN-2011-05-00032-EN.html); for the X1000 the [announcement of January 2012](https://forum.amigaone.pl/amigaos-f3/amigaos-4-1-update-5-cd-for-the-amigaone-x1000-first-contac-t60.html). Package dates, kernels and version.library from the version strings of the files; Update 1 and 2 in `version.doc/-Releases-`. Prerequisites from read-me files and installer scripts; for FE Update 1 from the name of the package, because its script tests nothing.
[^images]: The numbers 53.58 and 53.71 come from the names of the images; no version file was found inside. The Final Edition discs do not carry the UltraISO mark. The image of the 4.1 Update 2 disc used here does, with the same date, and its drawer `Updates` holds the archives of Updates 3 to 6; that drawer was not counted as part of the disc. That the images are private combinations, and what the first pressing contains, are our conclusions.
[^chain]: Read-me files of the archives. Other machines: [Update 2](https://amiga-news.de/en/news/AN-2010-04-00075-EN.html), [Update 1](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/135-update-1-of-amigaos-41-available-for-immediate-download). That there was no archive from Update 6 to the Final Edition is concluded from the packages seen.
[^installers]: `install.py` of each archive.
[^machines]: Kernel folders in the archives, for Update 6 folders with machine files; for the Final Edition one disc per machine.
[^modules]: Version strings of the files in the discs and archives. Crash logs that users published name the same versions of version.library, exec, dos, elf, icon, asl, diskfont and locale: [Update 4](https://forum.hyperion-entertainment.com/viewtopic.php?p=8804) and [Update 5](https://forum.hyperion-entertainment.com/viewtopic.php?p=15680) on Sam boards, the [Final Edition](https://forum.hyperion-entertainment.com/viewtopic.php?p=31821) on a Sam440, which also has CDFileSystem 53.4. A log of an [X1000](https://forum.hyperion-entertainment.com/viewtopic.php?p=34660) of August 2015 differs in diskfont 53.8 and graphics 54.156, probably delivered by AmiUpdate. The Kickstart copy is used where a module also exists elsewhere: 4.0 and the 4.1 disc have a second nonvolatile.library 52.2 in `LIBS:`. That an installed Update 2 has dos 53.58 was read in the installer, not tried.
[^counts]: Counted over the files of each package, without the emulation bonus files, the `Extras` drawer, catalogs and documentation. Machine folders are counted separately, so one kernel version counts once per machine folder in Updates 3 to 5 (AmigaOne, Pegasos II, Sam440, Sam460, Classic). A changed file without a version string is counted under "Other version". Such a file with an unchanged number is a rebuild or a machine variant.
[^builds]: Dates, sizes and contents of the files in the packages.
[^downgrades]: Version strings of the files in the packages.
