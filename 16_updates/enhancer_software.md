[← Home](../README.md) · [Updates and Releases](README.md)

# Enhancer Software — Releases, Module Versions, Conflicts with FE Updates

<!-- type: reference -->

> **Applies to**: Enhancer Software 1.3 to 2.2 of A-EON Technology (2017 to 2022), on AmigaOS 4.1 Final Edition; compared with FE Updates 1, 2 and 3

## Overview

Enhancer Software is a commercial package by A-EON Technology for AmigaOS 4.1, with drivers for Radeon graphics cards, 3D libraries, datatypes, ReAction classes, Shell commands and programs. **It is a third-party product, not an update of the operating system**, yet it replaces system files. This article helps you to find out whether a file belongs to the package or to AmigaOS, what each release brought, and what happens when the package and an FE update are installed over each other. The drivers themselves are described in [RadeonHD and RadeonRX Drivers](../06_graphics/radeon_hd_and_rx_drivers.md) and [Warp3D Nova](../07_3d/warp3d_nova.md).[^archives]

## What the Package Contains

| Part | Modules | More |
|---|---|---|
| Drivers for graphics cards | RadeonHD.chip 2.x and 3.x, RadeonRX.chip | [RadeonHD.chip](#radeonhdchip), [RadeonRX.chip](#radeonrxchip) |
| 3D and video | Warp3D Nova, ogles2.library (OpenGL ES 2), Warp2D, va.library | [Warp3D Nova](#warp3d-nova), [ogles2.library](#ogles2library) |
| Network and audio drivers | `p50x0_eth.device` for the X5000, `A1222eth.device`, hdaudio, oxygenhd | [New Components](#new-components) |
| File system | SmartFilesystem 1.293, diskcache.library 3.31 | [File System and Cache](#file-system-and-cache) |
| Replacements for system files | datatypes.library, preferences, ReAction classes; since release 2.0 also Shell commands such as `Copy` and `Version` | [Replacements for Files of AmigaOS](#replacements-for-files-of-amigaos) |
| Programs | MultiViewer, MultiEdit, TuneNet, PartitionWizard and others | [New Components](#new-components) |

For a developer the package is also the only source of the files that the SDK of AmigaOS lacks. Its drawer `SDK` holds the headers, autodocs and examples of the 3D libraries: `SDK/Warp3DNova` ([Warp3D Nova](../07_3d/warp3d_nova.md)) and `SDK/OpenGLES2` ([OpenGL ES 2 in Practice](../07_3d/opengl_es2_in_practice.md)). Release 2.2 also brings the source of a skeleton driver for va.library, which is a frame for the author of a video driver and not a guide for a player program. Headers for programs that call va.library, and developer files for Warp2D, were not looked for.[^devfiles]

Most of these files have no counterpart in AmigaOS. A small group in the middle has, and that group is the subject of half this article:

<img src="assets/enhancer_and_amigaos_files.svg" width="1000" alt="Three panels: files that only AmigaOS and its FE updates contain, such as the kernel, dos.library and graphics.library; files that only Enhancer Software contains, such as RadeonHD.chip 2.x and 3.x, RadeonRX.chip, Warp3D Nova, ogles2.library and the X5000 network driver; and in the middle the paths that both install, with the version in Enhancer 2.2 and in the newest FE update that has the file">

*No FE update contains a file of the right panel, and Enhancer contains none of the upper left, so neither package can damage the other there; the old driver builds on two AmigaOS discs are the only overlap. In the middle the package installed last decides, and for twelve of the files Enhancer 2.2 has the higher number.*[^panels]

If WAV files no longer open after FE Update 2 was installed over Enhancer 2.2, go to [the repair](#wav-files-fail-after-fe-update-2-cause-and-repair): it is one file and a restart.

## What a Program May Assume Without the Package

A developer needs the reverse view: what is on a machine whose owner bought AmigaOS and nothing else, which release of the package brought each part, and how a program finds out. Dates of sale are those of the reports named in [RadeonHD and RadeonRX Drivers](../06_graphics/radeon_hd_and_rx_drivers.md).[^baseline]

| Feature | AmigaOS alone | In Enhancer Software | Also sold apart from it | A program finds out by |
|---|---|---|---|---|
| 2D on Radeon X1300 to HD 7000 | X5000 disc: RadeonHD.chip 0.65, a "lite" build. The Lite edition is limited to 800 × 600 and has no compositing; whether 0.65 has these limits was not tested | 2.22 in 1.3 to 1.5; 3.6 and 3.7 in the betas of 2.0 and in 2.2 | RadeonHD 5.x, for Southern Islands cards only, since 2022 | asking for the modes and for compositing, not for the driver: [Displays and Modes](../06_graphics/displays_and_modes.md), [Compositing](../06_graphics/compositing.md) |
| 2D on Polaris cards (RX 460 to RX 580) | no driver | RadeonRX.chip in the betas of 2.0 and in 2.2; not in 1.3 to 1.5 | "Graphics Upgrade" since October 2018 (RadeonRX 1.11, RadeonHD 3.6, the Nova driver for RX); RadeonRX 2.12 in 2023 | the same |
| Warp3D Nova on HD cards (`W3DN_SI`) | not present | from 1.3 on (1.41) | – | `OpenLibrary("Warp3DNova.library", 1)` and the version test in [Warp3D Nova](../07_3d/warp3d_nova.md#limits-and-versions) |
| Warp3D Nova on Polaris cards (`W3DN_GCN`) | not present | 1.4 (1.58), **not 1.5**, again in the betas of 2.0 and in 2.2 | in the Graphics Upgrade | the same; context creation fails without the driver |
| ogles2.library (OpenGL ES 2) | not present | from 1.3 on (1.15); 3.3 in 2.2 | – | `OpenLibrary("ogles2.library", n)`; it needs Nova below it: [OpenGL ES 2](../07_3d/opengl_es2.md) |
| va.library, Warp2D.library | not present | from 2.0 beta 25 on | not known | not examined here. The package has developer files, see [What the Package Contains](#what-the-package-contains); no program was built with them |
| Ethernet of the X5000 (`p50x0_eth.device`) | in no FE disc or update examined | from 1.4 on, and in the free Core 1.0 | – | opening the device: [SANA-II Drivers](../10_networking/sana2_drivers.md) |
| HD audio (`hdaudio.audio`) | not present | 1.5, and in the free Core 1.0 | – | the AHI audio modes: [AHI Audio](../09_devices/ahi_audio.md) |

Warp3D, MiniGL, `CompositeTags()` and AHI itself are parts of AmigaOS and need none of this. For a 3D program this means:

| The user has | To run a Nova or ogles2 program the user needs |
|---|---|
| a Radeon HD card that Nova supports (driver `W3DN_SI`) | Enhancer Software 1.3 or later; 2.2 for Nova 54.16 and ogles2 3.3 |
| a Polaris card, RX 460 to RX 580 | Enhancer Software 2.2, or 1.4, or an older release together with the Graphics Upgrade; **1.5 alone is not enough**. An RX 570 or 580 needs Nova 1.84 or 54.4 at least |
| a card with a Warp3D driver only (Radeon 7000 to 9250, Voodoo, Permedia) | nothing helps: Nova has no driver for these cards. Use Warp3D or MiniGL |

The finals 2.0 and 2.1 were not examined; by their announcements they contain Nova and RadeonRX too. When `OpenLibrary()` or the context creation fails, the honest message to the user is therefore "this program needs Warp3D Nova (and ogles2.library) from Enhancer Software, version x or later, and a Radeon card it supports"; which of the two is missing a program can tell from which call failed.

## Identifying the Publisher of a File

Ask for version *and* date. The two datatypes libraries, the betas and the finals can only be told apart that way.

```sh
Version LIBS:datatypes.library FILE FULL
Version SYS:Kickstart/RadeonHD.chip FILE FULL
```

A higher number proves nothing across publishers. "54.15 is higher than 54.9, so it contains the corrections of 54.9" is wrong, because datatypes.library 54.x of this package is not a later version of the library in AmigaOS. It is a separate implementation. Its copyright names AmigaKit Ltd (in beta 32 it named A-EON), and hardly any function matches. FE Updates 1 to 3 carry their own 54.6, 54.7 and 54.9. **Two families of code use the same number range.** Decide by publisher and date, and keep a copy of the file you replace.[^datatypes]

Even inside the package the number fell, from 54.20 in beta 32 to 54.2 in beta 33 one week later. An installer that compares versions keeps the older file.

<img src="assets/datatypes_two_lines.svg" width="1000" alt="Version of datatypes.library over time in two separate lines: AmigaOS rises from 54.6 to 54.7 and 54.9; the Enhancer line starts at 54.20, falls to 54.2 one week later, is announced as 54.11 in 2021 and reaches 54.15 in 2022, above the 54.9 of 2025">

*The upper line looks like the future of the lower one and is not. The dates are those of the packages; the hollow mark is the 54.11 announced for release 2.0.*[^twolines]

All 63 slots of the SDK interface that hold methods are filled in the replacement. Reserved and private ones share a function that returns 0, so an application that relies on private functions of the original gets 0.

### Naming the Installed Release

There is no reliable mark of the release on the system disk. `Version.txt` with a line such as `$VER: EnhancerSoftware Plus Edition 1.5 (30.06.2019)` is in the archive, and the installer script of 1.5 reads it only to show the number; it does not copy it. What the script leaves is a drawer `ENVARC:Enhancer_Software` with the backup path and the icon choice, which proves that an installer ran, not which one. For a bug report, name the modules instead. Four versions place a system fastest in the table [Modules by Version](#modules-by-version): `Version FULL` of `RadeonHD.chip` or `RadeonRX.chip`, `Warp3DNova.library`, `ogles2.library` and `datatypes.library`. A system can mix releases, so give all four.[^marker]

## Recommended Versions for an X5000

This advice rests on change logs and on the code; nothing was measured on a board. The causes of freezes in the kernel are independent of this package: [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md).

| Part | Relevance |
|---|---|
| RadeonHD.chip | 3.7 is worth having over 2.22 and 0.65: paging crash (3.2), addresses above 4 GiB (3.7). It does **not** remove the endless wait for a hung GPU, which was found by reading the code and not on a board |
| RadeonRX.chip | 2.11 is the newest here; do not stay on a beta (1.12 to 2.2). Those miss the corrections of 2.9 and 2.10: endless loops, buffer overflow, DSI (data storage interrupt, an access to a bad address) |
| Nova and ogles2 | 54.16 and 3.3, both from the same release. An RX 570 or 580 needs at least 1.84 or 54.4 |
| SmartFilesystem 1.293 | keep partitions below 2 TiB, counted from the start of the disk |
| datatypes.library, `AddDataTypes` | run at each start. On FE Update 3 prefer the files of the update |
| `p50x0_eth.device` 52.6 | unchanged since 1.4; its behavior is described in [SANA-II Drivers](../10_networking/sana2_drivers.md) |

## Conflicts with FE Updates

No FE update contains RadeonHD.chip, RadeonRX.chip, SmartFilesystem, diskcache.library, Nova or ogles2.library, so an update never replaces the drivers of this package. The conflict is about the other files. In the table, bold marks the higher number, and for two files also the newer date. The Enhancer files are those of 2.2:[^collisions]

| File | Enhancer 2.2 | FE Update 1 | FE Update 2 | FE Update 3 |
|---|---|---|---|---|
| datatypes.library | **54.15** (9.1.2022) | 54.6 | 54.7 | 54.9 (**9.10.2025**) |
| `C/AddDataTypes` | **54.10** (28.7.2022) | – | 53.1 | 54.4 (**8.10.2025**) |
| `C/List` | **54.15** | – | 53.14 | 53.19 |
| `C/Version` | **54.15** | 53.7 | 53.11 | 53.12 |
| `C/Copy`, `Assign`, `Dir`, `AddBuffers` | **54.11, 54.7, 54.5, 54.6** | – | 53.13, 54.3, 53.6, 53.2 | – |
| sound.datatype | **54.14** | – | 53.7 | – |
| `System/Format` | **54.13** | – | 53.13 | – |
| `Utilities/Clock` | **53.31** | – | 53.3 | – |
| `Prefs/Time` | **53.22** | – | – | 53.11 |
| z.library | 53.9 | – | 53.9, other build | **53.11** |
| expat.library, ssh2-handler | 53.6, 53.12 | – | same numbers, other build | – |
| codesets.library | 6.21 | 6.20 | 6.21, identical | – |
| filesysbox, lzma, `lzmadec`, `xzdec` | 54.9, 53.7 | lzma 53.5 | identical | – |

A dash means that the file is not in that update. What happens depends on the order:

```mermaid
flowchart TD
    A{"Which was installed last?"}
    A -->|Enhancer 2.2| B["Installer compares numbers"]
    B --> C["54.15 replaces 54.9 with its fixes of 2025"]
    B --> D["z.library 53.11 stays"]
    A -->|FE update| E["Utility asks before it overwrites"]
    E -->|Overwrite| F["System files are back, Enhancer programs stay"]
    E -->|Skip| G["Enhancer files stay, update is incomplete"]
```

### Installing Enhancer After an FE Update

The version test compares two unrelated families and lets the Enhancer file win, whatever its date. On **FE Update 3** this removes two corrections that its change log states: memory damage in datatypes.library when it is opened before `AddDataTypes` has run, and an error in `AddDataTypes` that could crash other programs such as MultiView at random. It happens only if you select these two parts in the Enhancer installer. Whether the Enhancer files have the same errors is unknown.

### Installing an FE Update After Enhancer

**It can replace the Enhancer files, although their numbers are higher.** The FE updates use the Installation Utility, and its requester asks "already exists. Do you want to overwrite it?", with Overwrite, Skip, Always and Never, and says nothing about versions.[^after]

"Never" leaves datatypes.library and `AddDataTypes` of 2022 in place, without any message later. "Always" brings the system files back. With FE Update 2 that includes sound.datatype 53.7, which breaks WAV. That update also puts the TIFF descriptor back next to AK-TIFF, with the same priority 1.

One system disk shows the result. It carries parts of Enhancer 2.2 and FE Update 2, and all 14 programs and libraries that the two packages share under one path with different content are there in the version of FE Update 2: seven commands, sound.datatype, datatypes.library, `Format`, `Clock`, z, expat and ssh2-handler. What only Enhancer has, or FE Update 2 does not touch, is the Enhancer file: CLI 54.5, wav.datatype 54.14, the Sound and Time preferences, RadeonHD.chip, RadeonRX.chip, Nova and ogles2. Next to all seven AK- descriptors lies the old one for the same format: 8SVX, BMP, GIF, ILBM, JPEG, PNG and TIFF.

### WAV Files Fail After FE Update 2: Cause and Repair

FE Update 2 puts its sound.datatype 53.7 in the place of the 54.14 of Enhancer 2.2, while wav.datatype 54.14 stays. From then on WAV files should no longer open, as on the one disk that was found in this state.

The cause is a missing method. wav.datatype 54.14 asks its superclass for the method `SDTM_FETCH` (0x661), which came with sound.datatype 53.23. If it is missing, the class sets error 236, and `NewDTObject()` returns NULL. sound.datatype 53.7 does not have it. The same file on two disks, one mixed and one with matching classes:[^wav]

| | Mixed classes | Matching classes |
|---|---|---|
| Classes | sound.datatype **53.7**, wav.datatype 54.14 | sound.datatype 54.6, wav.datatype 54.4 |
| WAV, 8 bit mono 22,050 Hz and 16 bit mono 44,100 Hz | recognized as WAVE; **`NewDTObject()` returns NULL**, `IoErr()` 236, `ERROR_NOT_IMPLEMENTED` | object created, attributes read, disposed |
| 8SVX | recognized by the AK- descriptor; NULL, `IoErr()` 212, `ERROR_OBJECT_WRONG_TYPE` | object created, 7999 samples |

**Put sound.datatype 54.14 of Enhancer 2.2 back and restart.** With it, both WAV files open with the right length and rate. The restart matters: replacing the file while 53.7 is in memory changes nothing. Going back to the wav.datatype of AmigaOS (53.5 on the X5000 disc) should also work, but was not tried.

8SVX still failed after the repair, so it has another cause, which is not known. mpega.datatype 54.11 contains the same method number and error, so MP3 files probably fail in the same way as WAV.

## Behavior of the Installer

The installer is a script for the Amiga Installer, and it says little about what it does. It does not check the version of AmigaOS, although the drivers and Nova require 4.1 and Nova the Final Edition. Most modules are copied with the version test of the Installer (`copylib`), where only a higher number replaces a file. There is no warning when a system file from another publisher is replaced. An expert can force the copy.[^installer]

RadeonHD.chip and RadeonRX.chip are an exception. If the installed driver has a higher *major* version, the script asks, with "No (recommended)" as the default; on "Yes" it deletes the newer file and installs its own. The warning "a newer revision is already installed" for RadeonRX prints the version numbers of RadeonHD, which is an error in the script. Icons, descriptors, clipview.library and some preferences are copied without a test.

Three sections (Calendar, Clock, PTP) copy a missing gadget to `SYS:Classes` instead of `SYS:Classes/Gadgets`. The section for the ReAction classes uses the right drawer. The script also offers to change default tools of icons, to replace RAWBInfo by InfoWB and to add assigns to `S:User-Startup`.

## Pitfalls

### Installing Without the Backup

The backup is optional and goes to a drawer under `SYS:Storage`. Take it, for a second reason: the old picture descriptors are deleted only if you choose the backup. Without it, both sets stay in `DEVS:DataTypes`, and nothing tells you which files were replaced. Otherwise copy `C`, `Libs`, `Classes`, `Devs` and `Kickstart` yourself.

### New Driver Without a Kicklayout Line

The installer does not change the Kicklayout, as the documentation says. RadeonRX.chip, SmartFilesystem and diskcache.library only lie in `SYS:Kickstart` until you add a line. A RadeonHD.chip already listed is used at the next start. See [Kicklayout](../02_boot/kicklayout_and_loader.md).

### 3D Parts of Different Releases

Nova 54.x with ogles2 2.11 shows wrong graphics, for reasons that the author describes. Replace `Warp3DNova.library`, both drivers in `LIBS:Warp3DNova/` and ogles2.library together. Release 1.5 has no W3DN_GCN: installed over 1.4 it would leave the driver 1.58 next to the library 1.65, and whether that pair works is not known.

### Scripts That Use `FOLLOWLINKS` or `MULTI`

The `Copy` of this package lacks `FOLLOWLINKS`, and its `List` lacks `MULTI`. A script that uses them should get an argument error after the installation; see [Shell Commands](#shell-commands).

## Releases

| Release | Date of the version file | Published | Main content |
|---|---|---|---|
| 1.0, 1.1, 1.2 | – | 1.5.2016, 31.8.2016, 27.12.2016 | not examined |
| 1.3 | 19.7.2017 | 19.7.2017 | RadeonHD 2.22, Nova 1.41, ogles2 1.15, first Updater |
| 1.4 | 7.9.2018 | 9.9.2018 | Nova 1.58 with the first driver for Polaris cards; X5000 network driver |
| 1.5 | 30.6.2019 | 30.6.2019 | Nova 1.65, ogles2 2.8, HDAudio driver. **Without the Polaris driver `W3DN_GCN.library`** |
| Core 1.0 | 8.9.2019 | not checked | free part: ReAction classes, network and audio drivers, Updater |
| 2.0 **beta** 25 | 21.9.2019 | – | first archive examined with RadeonRX.chip (1.12) and RadeonHD 3.x (3.6); Warp2D, va.library |
| 2.0 **beta** 27, 28 | 10.11.2019 | – | RadeonHD 3.7, RadeonRX 1.15 |
| 2.0 **beta** 29 | 22.12.2019 | – | Nova 1.68, ogles2 2.11 |
| 2.0 **beta** 30 | 16.2.2020 | – | RadeonRX 1.17 |
| 2.0 **beta** 32, 33 | 12.7.2020, 19.7.2020 | – | RadeonRX 2.2; the first datatypes.library |
| 2.0 | – | 28.3.2021 | not examined; announced with Nova 1.83, ogles2 3.1, RadeonRX 2.4, datatypes.library 54.11, seven Shell commands and five AK- picture datatypes |
| 2.1 | – | 17.10.2021 | not examined; its component list adds `AddBuffers`, AK-8SVX, AK-BMP, the tabbed gadget and the Datatypes preferences to that of 2.0 |
| 2.2 | 9.8.2022 | 9.8.2022 | Nova 54.16, ogles2 3.3, RadeonRX 2.11, newer Shell commands and datatypes, dt2ico |

<img src="assets/enhancer_and_fe_time_axis.svg" width="1000" alt="Time axis from 2016 to 2026 with two rows: AmigaOS with the X5000 disc and FE Update 1 at the end of 2016, FE Update 2 and its Hotfix around the turn of 2020 to 2021 and FE Update 3 in October 2025; Enhancer Software with 1.0 to 1.2 in 2016, 1.3 in 2017, 1.4 in 2018, 1.5 in 2019, betas of 2.0 from September 2019 to July 2020, 2.0 and 2.1 in 2021 and 2.2 in August 2022">

*The two lines take turns. Enhancer 2.0 came three months after FE Update 2, and FE Update 3 three years after Enhancer 2.2. Whoever installs each package when it appears meets both orders of the [conflict](#conflicts-with-fe-updates).*[^axis]

The finals of 2.0 and 2.1 and all releases before 1.3 were not available for this article, so a change listed for 2.2 may have come with one of the two missing releases. **Betas are easy to mistake for finals**: their own version file says only "Plus Edition 2.0".[^releases]

The date of the version file is not always the date of the package either. Beta 25 contains an installer script of 3.11.2019; betas 27 and 28 contain RadeonHD.chip 3.7 of 19.11.2019, and beta 28 also Nova 1.67 of 22.11.2019. These packages were made later than their version file says.

Nor are the release notes a reliable list of what is inside. In every examined beta they are behind the files: beta 33 announces Nova 1.72 and contains 1.74. And the notes of 1.5 do not mention what that release lost. The 1.4 archive has `W3DN_GCN.library` 1.58, the driver for Polaris cards, and the 1.5 archive has none. In between, in October 2018, A-EON began to sell the drivers for Polaris cards as a separate product, the "Enhancer Software Graphics Upgrade", with RadeonHD 3.6, RadeonRX 1.11 and the Nova driver for RadeonRX. That is the likely reason for the gap.[^upgrade]

## Changes, Library by Library

The archive of 2.2 has several change logs. The general one, `Changes.doc`, covers only the last step and gives versions, seldom reasons. Graphics, 3D and video have real change logs, which the following tables paraphrase. For most other modules no reason for a change is given anywhere.[^logs]

### RadeonHD.chip

| Version | Stated |
|---|---|
| 2.4 | message-signaled interrupts on boards with the Cyrus platform, the X5000 family |
| 2.22 | 3840 × 2160 over HDMI |
| 3.1 | uses all video memory, also the part the CPU cannot reach |
| 3.2 | a crash in the paging code corrected; faster locks |
| 3.4 | reports free video memory to newer graphics.library |
| 3.5 | copy routine for the A1222 |
| 3.7 | cards placed above 4 GiB: 64-bit addresses were cut off, which led to crashes |

What did not change is the wait for the GPU. The function is the same in 0.65 from the X5000 disc of AmigaOS, in 2.22, 3.6 and 3.7, and neither of its two loops has a limit: they end only when the awaited fence number arrives. No version of this package can end the wait once such a chip has hung. That is a reading of the code; **that it causes freezes on real boards is not proven**. RadeonRX.chip 2.11 does better. After about 3 s it resets the chip, marks the job as done and returns.[^wait]

### RadeonRX.chip

| Version | Stated |
|---|---|
| 1.11 | dangling pointers; random crashes with Nova and ogles2 |
| 1.13 | a crash or lock-up when a context is closed |
| 1.15 | 64-bit addresses cut off, damaged graphics above 4 GiB; handlers that prepare the card for a restart of the machine |
| 1.18 | compressed firmware; an endless loop in PCI bridge code corrected. **Broke the firmware loading** |
| 1.19 | repairs 1.18; takes back command buffer optimizations that damaged graphics |
| 2.1, 2.3 | GART (graphics address remapping table, through which the card reaches RAM) added; switched off again on machines without cache coherency, because the Sam460 froze |
| 2.7 | copy routine that knows the cache line size of the X1000 and X5000 |
| 2.9 | complete GART; further endless loops corrected |
| 2.10 | buffer overflow and DSI exceptions with large copies corrected; list calls for DMA run in supervisor mode |
| 2.11 | missing graphics in a Quake 3 port, **an error that 2.10 had introduced** |

Messages about a timeout, a hung ring and a GPU reset are in every version from 1.12 on. Versions 1.12 to 1.17 say that GART is not supported; 2.11 has the message that turns GART off on a machine without coherency. The driver file shrank from 3.7 MB to 1.8 MB when the firmware was compressed. What the reset does is described in [RadeonHD and RadeonRX Drivers](../06_graphics/radeon_hd_and_rx_drivers.md#when-the-gpu-hangs).

### Warp3D Nova

Do not test for "54 is newer than 1.85". The Readme has **two parallel lines**: 1.85 (28.4.2021) is newer than 54.1 to 54.4, and 54.1 (3.3.2021) is the first entry that names NovaBridge, which went on sale in October 2022.[^nova] Test for the single correction you need, with version and revision together; [Warp3D Nova](../07_3d/warp3d_nova.md#limits-and-versions) shows the test and the special case of the RX 570 and 580.

| Version | Stated |
|---|---|
| 1.56 | first driver for Polaris |
| 1.57 | memory allocation safe for several tasks |
| 1.59 | arrays with different element sizes can share a vertex buffer; follow-up corrections until 1.64 |
| 1.67 | GPU lock-up on Southern Islands with offset samplers |
| 1.76, 1.78 | each introduced an error: damaged pixels (corrected in 1.77), frozen shaders on Southern Islands (1.79) |
| 1.80, 1.82, 1.83 | further GPU freezes, among them two from `switch` in shaders |
| 1.84 and 54.4 | freezes and corruption on RX 570 and 580 |
| 1.85 and 54.5 | crash when a frame buffer cannot be locked |
| 54.7, 54.13 | each introduced an error: Southern Islands unusable (corrected in 54.8), vertex tests failed (54.14) |
| 54.9, 54.10, 54.12 | waits for the end of DMA; before, textures could be missing or damaged. Readback from GART corrected |
| 54.11 | removed a cache flush for textures; 54.16 brings it back for Southern Islands |
| 54.13 | a pointer that stayed after its lock was freed; crashes |
| 54.15, 54.16 | work again with RadeonHD.chip 3.x and older drivers that have no GART |

Two limits remain in the Readme of 54.16: data buffers hold only 32-bit data, and only a part of SPIR-V is accepted, without boolean uniforms. **NovaBridge itself is in none of the archives**; it was sold separately ([3D Overview](../07_3d/3d_overview.md)).

### ogles2.library

**Take 3.2 or newer together with Nova 54.x.** The author states that newer Nova versions exposed errors of the older ogles2, among them wrong output for `glDrawElements` with 8- or 16-bit indices. The interface table grew from 152 slots (1.15) to 168 (3.3), so a program made for the new functions must test the version: open the library, then compare `lib_Version` and `lib_Revision` with the row of the table below that brought the function or the correction. Which slot came with which version was not listed here; `OpenGLES2.doc` in the package has the full change log ([OpenGL ES 2](../07_3d/opengl_es2.md)).

| Version | Stated |
|---|---|
| 2.0 | many speed changes. One of them put geometry in wrong places; corrected in 2.2 |
| 2.4, 2.8 | missing flushes: wrong letters, wrong textures. 2.8 is slower for this reason |
| 2.5 | crash in `glVertexAttrib` calls through a null pointer |
| 2.6 | corrected: older versions closed dos.library when they were removed from memory, **and the system became unstable** |
| 2.9 | saved program binaries |
| 2.10 | limits its buffers, because Nova crashed when video memory ran out |
| 3.0 | variable cache of shared shaders was wrong in principle; uniform arrays |
| 3.2 | vertex buffers rewritten; 8- and 16-bit indices, `glFinish`, `glReadPixels`, crash with large index arrays |
| 3.3 | contexts can share textures, buffers and programs; every call checks for an active context; new format of saved program binaries |

### Datatypes

| File | What the package says or shows |
|---|---|
| `AddDataTypes` 54.10 | stated: a higher priority value wins, and "Other versions work the opposite way"; the option `REVERSEPRI` turns this round. It adds `REMOVE`, `NOREPLACE`, `VERBOSE` and others |
| AK- datatypes | own descriptors for ILBM, JPEG, PNG, GIF, BMP, TIFF and 8SVX. AK-JFIF and AK-TIFF have priority 1, the others 0. The JPEG, PNG and GIF descriptors of the AmigaOS disc have priority 0, its TIFF 1 |
| sound.datatype | rewritten between 53.6 of AmigaOS and 53.27: the code is almost three times as large. wav, mpega and mod need 53.23 or newer (stated). FE Update 2 brings 53.7 |
| mod.datatype 54.2 | beta 32 has another build under the same number and date: 395 KB of code instead of 88 KB |

Old AmigaOS descriptors and the AK- descriptors for the same format can both stay active. In one test with an 8SVX file and equal priority, the AK- descriptor won; the other formats were not tried. The 54.x datatypes.library and the `AddDataTypes` of FE Update 3 come from different sources, and whether they agree on the order of priorities is not known either.[^ak]

### Shell Commands

All eight commands of 2.2 are dated 28.7.2022 and carry a copyright of AmigaKit Ltd. They can do more than those of AmigaOS, and in three cases less:[^commands]

| Command | New in the template | Missing or without effect |
|---|---|---|
| `Copy` | `SPEED`, `STATS` | **`FOLLOWLINKS`**, which `Copy` 53.13 has |
| `List` | `LFORMATQUOTE`, `NOCOM` | **`MULTI`**, which `List` 53.19 has |
| `Dir` | `FOLLOWLINKS` | – |
| `Assign` | `INHIBIT` | – |
| `MakeDir` | `ICON` | – |
| `AddBuffers` | `SET`, `LIST`, `QUIET` | – |
| `Version` | `ORIGIN`, `CHECKSUM`, `NONAME`, `NOVEREXTRA`, `SKIPVER` | `UNIT`, `INTERNAL` and `RES` are accepted and do nothing (stated) |

### File System and Cache

[Known Defect F3](../13_diagnostics/known_defects.md#f3-smartfilesystem-above-2-tib), the overwritten data above 2 TiB, was seen with SmartFilesystem 1.293, the version of this package. Whether 1.290 of AmigaOS has the error was not tested.

SmartFilesystem 1.293 and diskcache.library 3.31 have been in the package without a change since 1.3. AmigaOS has 1.290 and 3.30 on the Sam460 disc; the X5000 disc and the FE updates contain neither. The package has **no change log** for either, so what was corrected is unknown.[^sfs]

### Other Modules

Three libraries are the very files of FE Update 2; three others only share their version numbers with it.[^versions]

| Module | Change |
|---|---|
| Warp2D 1.4, 1.5 | stated: crashes and drawing errors corrected; needs Nova |
| va.library 1.4 to 1.11 | stated: a slowdown (1.4), wrong position without compositing (1.7, 1.8), a crash if the video unit does not start (1.9) |
| z, expat, ssh2-handler | same version numbers as in FE Update 2, other bytes. In ssh2-handler 380 of 385 functions are identical: another build, no other function |
| codesets, filesysbox, lzma | the 2.2 files and those of FE Update 2 are identical byte for byte |
| `Format` 54.13, listviewer 54.25, Exchanger 54.4 | rebuilt or rewritten; the package gives only the number |
| Sound preferences 53.23 | stated: wrong program name at start, volume of the EMU10k driver |
| NotificationServer 53.72 | stated: damaged pens corrected |

### Summary: Improvements and New Errors

New errors came with improvements, mostly in 3D, and the authors admit them in their logs. The other columns are as stated in the package, too:

| Subsystem | Better | Corrected | New errors |
|---|---|---|---|
| Graphics | all video memory, GART and copies by the GPU on RX | addresses above 4 GiB, buffer overflow, endless loops in RX | RX 1.18 firmware, 2.10 missing graphics: both admitted and corrected |
| 3D | Polaris, mixed vertex buffers, NovaBridge | freezes of RX 570/580, crashes after failed locks | Nova 1.76, 1.78, 54.7, 54.11, 54.13; ogles2 2.0: admitted and corrected. 1.5 has no Polaris driver |
| Video | decoding by the graphics card | freeze and crash of the video unit | none known |
| Datatypes | new decoders, JPEG with camera data | not listed | another order of priorities (stated); version number went down in beta 33 |
| Shell | more options | not listed | options lost in `Copy`, `List`, `Version` |
| Drivers | network of the X5000 and A1222, HD audio | not listed | none known |
| File system | – | not listed | none known; F3 is there in all releases examined |

## Modules by Version

A dash means that the archive does not have the file.[^versions]

### Kickstart, Graphics, 3D, Video

| Module | 1.3 | 1.4 | 1.5 | 2.0 beta 25 | 2.0 beta 33 | 2.2 |
|---|---|---|---|---|---|---|
| RadeonHD.chip | 2.22 (25.3.2017) | 2.22 | 2.22 | 3.6 (26.4.2018) | 3.7 (19.11.2019) | 3.7 |
| RadeonRX.chip | – | – | – | 1.12 (9.3.2019) | 2.2 (15.5.2020) | 2.11 (26.1.2022) |
| SmartFilesystem | 1.293 (19.11.2015) | 1.293 | 1.293 | 1.293 | 1.293 | 1.293 |
| diskcache.library | 3.31 (25.10.2015) | 3.31 | 3.31 | 3.31 | 3.31 | 3.31 |
| Warp3DNova.library, W3DN_SI | 1.41 (16.5.2017) | 1.58 (30.8.2018) | 1.65 (31.3.2019) | 1.66 (7.8.2019) | 1.74 (10.7.2020) | 54.16 (22.4.2022) |
| W3DN_GCN | – | 1.58 | **–** | 1.66 | 1.74 | 54.16 |
| ogles2.library | 1.15 (8.5.2017) | 1.22 (26.8.2018) | 2.8 (16.4.2019) | 2.10 (19.9.2019) | 2.11 (11.11.2019) | 3.3 (30.4.2022) |
| Warp2D.library | – | – | – | 1.3 (31.3.2019) | 1.3 | 1.5 (17.11.2021) |
| va.library, driver for RadeonRX | – | – | – | 1.4 (27.9.2019) | 1.4 | 1.11 (28.12.2021) |
| Video driver for RadeonHD | – | – | – | – | – | 1.11 (28.12.2021) |

The betas between them: Nova 1.67 (28), 1.68 (29), 1.70 (30), 1.73 (32); ogles2 2.11 from beta 29; RadeonRX 1.15 (27 to 29), 1.17 (30), 2.2 (32).

### Replacements for Files of AmigaOS

These paths also exist on an AmigaOS disc or in an FE update. So does RadeonHD.chip: the X5000 disc of AmigaOS has 0.65 (12.8.2016), whose version string says `RadeonHD.chip.lite`.

| Module | 1.3 | 1.4 | 1.5 | 2.0 beta 33 | 2.2 |
|---|---|---|---|---|---|
| `C/AddBuffers`, `AddDataTypes`, `Assign`, `Copy` | – | – | – | – | 54.6, 54.10, 54.7, 54.11 |
| `C/Dir`, `List`, `MakeDir`, `Version` | – | – | – | – | 54.5, 54.15, 54.11, 54.15 |
| `System/CLI` | – | – | – | – | 54.5 |
| `System/Format` | 53.32 | 53.33 | 53.50 | 53.50 | 54.13 (16.11.2021) |
| `System/NotificationServer`, `Prefs/Notifications` | 53.72 | 53.72 | 53.72 | 53.74 | 54.5 |
| `Prefs/Sound` | 53.23 | 53.26 | 53.26 | 53.26 | 53.33 |
| `Prefs/Time` | 53.20 | 53.21 | 53.21 | 53.21 | 53.22 |
| `Utilities/AmiPDF`, `Utilities/Clock` | 1.37, 53.23 | 1.40, 53.27 | 1.40, 53.29 | 1.40, 53.29 | 1.42, 53.31 |
| datatypes.library | – | – | – | 54.2 (14.6.2020) | 54.15 (9.1.2022) |
| sound.datatype | 53.27 | 54.6 | 54.6 | 54.8 | 54.14 |
| wav.datatype | 53.26 | 54.4 | 54.4 | 54.6 | 54.14 |
| thumblist.gadget | 53.14 | 53.14 | 53.14 | 53.14 | 53.14 |
| codesets.library | 6.20 | 6.21 | 6.21 | 6.21 | 6.21 |
| z.library | 53.6 | 53.9 | 53.9 | 53.9 | 53.9 |
| expat.library | 53.6 | 53.6 | 53.6 | 53.6 | 53.6 |
| filesysbox.library | – | 54.8 | 54.8 | 54.9 | 54.9 |
| lzma.library, `C/lzmadec`, `C/xzdec` | – | – | – | – | 53.7, no version string |
| ssh2-handler | – | 53.9 | 53.10 | 53.11 | 53.12 |
| usbadm8511.device | – | 53.11 | 53.11 | 53.11 | 53.11 |
| ptp.usbfd | 53.24 | 53.24 | 53.24 | 53.24 | 53.24 |

`System/NotificationServer` has no file of the same name in the system. It takes the place of RinghioServer, which the installer offers to remove from the start-up drawer.

### New Components

`p50x0_eth.device`, the driver for the onboard Ethernet of the X5000, exists in no FE disc or update examined, only here. It does not need the paid package: the free Core 1.0 archive contains the same file, 25,796 bytes, together with `A1222eth.device` and the HD audio driver. Whether a new machine is delivered with the driver already on its disk is not known.

| Group | Content in 2.2, first release examined that has it |
|---|---|
| Picture and sound datatypes | AK-ILBM 54.16, AK-JFIF 54.16, AK-PNG 54.15, AK-GIF 54.14, AK-BMP 54.4, AK-TIFF 54.17, AK-8SVX 54.1 (all 2.2); mpega 54.11, mod 54.3, info 52.3 and simplehtml 0.23 (1.3), logfile 53.5 (1.4) |
| ReAction classes | tabbed 54.455, toolbar 53.6 (2.2); listviewer 54.25, tickbox 53.14, select 53.7, progressbar 53.12, sliderbar 53.22, anim 53.7, piechart 53.1, optionbutton 53.2, clock, datesheet, time, shared.image, infowindow.class 53.15 (1.3); mediadeck 53.9 (1.4); infodata 53.3 (1.5) |
| Libraries | zip 53.12, geocode 1.4 (1.4); exif 53.1, clipview 1.12 (1.3); sensormaster 40.456 (2.0 beta); mpega 2.4 (2.2; a file of 2004 by another author, which also reaches a system by other ways: the [reference disk](../15_references/module_versions.md#files-that-are-not-part-of-amigaos) has it although its Enhancer parts are older than 2.2) |
| Network drivers | `p50x0_eth.device` 52.6 for the X5000, `A1222eth.device` 1.2 (1.4) |
| Audio drivers | hdaudio 6.23 (1.5), oxygenhd 4.1 (2.0 beta), a1222 6.3 (2.2) |
| Preferences | Datatypes 54.10 (2.2), Power 1.7 (2.0 beta 32), AmiSphere 53.37, CANDIPrefs 1.6 (1.3) |
| Commands and tools | SystemReboot 54.1, RequestChooser 1.2 (1.3), dt2ico 54.2 (2.2), Updater 53.73, AmiSphereServer 53.38 (1.3) |
| Programs | MultiViewer 3.18, MultiEdit 2.17, TuneNet 2.18, X-Dock 2.54, AmiDVD 1.53, PartitionWizard 53.7, Exchanger 54.4, ClipViewer 1.12, Calendar 53.31, CANDI (1.3); Archiver 53.26, InfoWB 53.43 (2.0 beta) |

## Not Known

- The files of the finals 2.0 and 2.1; their components are known only from the announcement and the wiki. For RadeonHD.chip the sources disagree: the [announcement of 2.0](https://amiga-news.de/en/news/AN-2021-03-00076-EN.html) names 3.6, although betas 27 to 33 have 3.7; a [later report](https://amiga-news.de/en/news/AN-2022-09-00076-EN.html) says that 3.7 came with 2.1.
- What SmartFilesystem 1.293 and diskcache.library 3.31 correct.
- How the two datatypes families behave together in practice, and which of two descriptors for one format wins, apart from the one 8SVX test.
- Whether the soft reset of RadeonRX.chip works on an X5000 with a hung card.
- Whether a complete release after 2.2 exists. The wiki page names 2.2 as the current one, but was last changed on 26 December 2022. Single drivers did go on: [RadeonHD 5.14](https://amiga-news.de/en/news/AN-2022-09-00076-EN.html) (September 2022) and [5.20 for the Sam460](https://amiga-news.de/en/news/AN-2024-04-00014-EN.html) (April 2024), [RadeonRX 2.12](https://amiga-news.de/en/news/AN-2023-01-00049-EN.html) (January 2023). They were not examined.

## References

- Enhancer Software archives 1.3, 1.4, Core 1.0, 1.5, 2.0 beta 25, 27, 28, 29, 30, 32, 33 and 2.2: `Version.txt`, `ReleaseNotes.doc`, `Changes.doc`, installer script, module files
- Enhancer Software 2.2 archive: Readme files of RadeonHD, RadeonRX, Warp3D Nova, Warp2D and va.library; `OpenGLES2.doc`; documents of the commands
- FE Update 1, 2 and 3 archives, AmigaOS 4.1 FE discs for the X5000 and Sam460: module files; `ChangeLog.guide` of FE Update 3
- [Enhancer Software, wiki.amiga.org, archived copy](https://web.archive.org/web/20260323170103/https://wiki.amiga.org/index.php?title=Enhancer_Software): release dates; component lists of [2.0](https://web.archive.org/web/20250418004124/https://wiki.amiga.org/index.php/Enhancer_Software_2.0) and [2.1](https://web.archive.org/web/20250928191816/https://wiki.amiga.org/index.php/Enhancer_Software_2.1)
- amiga-news.de: [Enhancer Software 1.1](https://amiga-news.de/en/news/AN-2016-08-00064-EN.html), 30 August 2016; [Graphics Upgrade](https://amiga-news.de/en/news/AN-2018-10-00054-EN.html), 25 October 2018; [Enhancer Software 2.0](https://amiga-news.de/en/news/AN-2021-03-00076-EN.html), 28 March 2021; [RadeonHD V5](https://amiga-news.de/en/news/AN-2022-09-00076-EN.html), 21 September 2022; [NovaBridge V54 available](https://amiga-news.de/en/news/AN-2022-10-00116-EN.html), 27 October 2022; [RadeonRX V2.12](https://amiga-news.de/en/news/AN-2023-01-00049-EN.html), 11 January 2023; [RadeonHD V5.20 for Sam460](https://amiga-news.de/en/news/AN-2024-04-00014-EN.html), 5 April 2024

## See Also

- [Release Matrix](release_matrix.md)
- [Final Edition Update 3](update3.md)
- [Graphics and GUI History](graphics_gui_history.md)
- [Regressions](regressions.md)
- [RadeonHD and RadeonRX Drivers](../06_graphics/radeon_hd_and_rx_drivers.md)
- [Warp3D Nova](../07_3d/warp3d_nova.md) and [OpenGL ES 2](../07_3d/opengl_es2.md)
- [Known Defects](../13_diagnostics/known_defects.md)

[^devfiles]: The two drawers: installation files of Enhancer Software 1.4, as cited in the two linked articles. The skeleton driver: its sources among the developer files of Enhancer Software 2.2 (`VADriver_vectors.c`, `picture_h264.c`, `picture_hevc.c` and others); they were listed, not read.
[^baseline]: AmigaOS column: files of the FE discs and updates, see [Release Matrix](release_matrix.md); the Lite edition and its limits from the Amiga wiki, cited in [Graphics Drivers](../06_graphics/graphics_drivers.md). Enhancer column: files of the archives, see [Modules by Version](#modules-by-version) and [New Components](#new-components); Core 1.0 was listed for this table. Separate sales: reports of amiga-news.de, linked in [RadeonHD and RadeonRX Drivers](../06_graphics/radeon_hd_and_rx_drivers.md). The requirement for RX 570 and 580 is from the Nova Readme. No card was tried.
[^marker]: `Version.txt` and the installer script `Install_Enhancer_Software` of the 1.5 archive, read, not run; the scripts of the other releases were not searched for this.
[^archives]: Twelve archives were compared: 1.3, 1.4, Core 1.0, 1.5, seven betas of 2.0, and 2.2. That 2.0 replaces `Copy` and `Version` is from the [announcement](https://amiga-news.de/en/news/AN-2021-03-00076-EN.html). No installer was run. Many measurements in this base were made on a disk with parts of this package: RadeonHD.chip 2.22, SmartFilesystem 1.293, diskcache.library 3.31, `p50x0_eth.device` 52.6, `Format` 53.50, sound.datatype 54.6, wav.datatype 54.4 and others, with the same checksums. Results for these modules describe Enhancer Software, not a plain installation of FE Update 1.
[^datatypes]: Copyright and code of the files. 2 of about 140 functions match; another compiler alone could cause that, so the count supports the other points and proves nothing by itself.
[^twolines]: AmigaOS: 28.12.2016, 23.12.2020 (public date) and 17.10.2025, see [Release Matrix](release_matrix.md#releases). Enhancer Software: version files of 12.7.2020, 19.7.2020 and 9.8.2022, see [Releases](#releases); the announcement of 2.0 is of 28.3.2021. Versions from the strings of the files.
[^panels]: Middle panel: the table under [Conflicts with FE Updates](#conflicts-with-fe-updates). Right panel: [What the Package Contains](#what-the-package-contains) and [New Components](#new-components). Older builds on AmigaOS discs: [File System and Cache](#file-system-and-cache), [Replacements for Files of AmigaOS](#replacements-for-files-of-amigaos) and [Final Edition and FE Update 1](final_edition_and_update1.md#newer-on-the-x5000-disc-not-in-the-archive). The left panel names examples from the module tables of [FE Update 3](update3.md#kickstart-modules-of-the-x5000), none of which occurs in an examined Enhancer archive.
[^axis]: Dates of Enhancer Software from the table above, those of AmigaOS from the [Release Matrix](release_matrix.md#releases).
[^collisions]: Compared by path, version and checksum. The change log of FE Update 3 calls its `AddDataTypes` 54.5; the file says 54.4.
[^after]: The requester is a text in Installation Utility 53.15. The disk is that behind the emulated X5000 with FE Update 2, compared byte for byte with both packages. sound.datatype 54.6 was installed there earlier and the active file is 53.7, so an update did replace a higher number; for the other files it is also possible that parts of Enhancer 2.2 were not selected.
[^wav]: Small valid files in `RAM:`, opened with `NewDTObject()` and `GID_SOUND` on the emulated X5000 with FE Update 2 (mixed) and FE Update 1 (matching). One run of the repair; no playback; MP3 not tested. Code of wav.datatype 54.14: test at 0x01003208 to 0x01003238, error set at 0x01003C60; method number from `datatypes/soundextens.h` in the SDK part of the package. For the repair, 53.7 was replaced before anything had opened it.
[^installer]: Read in the script of 2.2. The required versions are stated in the documentation of the package.
[^releases]: Published dates from [wiki.amiga.org](https://web.archive.org/web/20260323170103/https://wiki.amiga.org/index.php?title=Enhancer_Software); amiga-news.de [reported 1.1](https://amiga-news.de/en/news/AN-2016-08-00064-EN.html) on 30.8.2016, a day before the date there. Version file dates from `Version.txt` of each archive. Content of 2.0 from its [announcement](https://amiga-news.de/en/news/AN-2021-03-00076-EN.html), of 2.1 from the [component list](https://web.archive.org/web/20250928191816/https://wiki.amiga.org/index.php/Enhancer_Software_2.1). The examined archives of 1.3 to 1.5 call themselves "Plus Edition", that of 2.2 names no edition.
[^upgrade]: Contents of both archives; [amiga-news.de](https://amiga-news.de/en/news/AN-2018-10-00054-EN.html), 25 October 2018. The connection is our conclusion.
[^logs]: Readme files of RadeonHD, RadeonRX and Warp3D Nova and `OpenGLES2.doc` in the archive of 2.2. None of the stated corrections was checked.
[^wait]: Disassembly. All four versions have 227 instructions there and differ only in structure offsets, addresses and branch hints: 0x0107F280 (0.65), 0x01091284 (2.22), 0x01092BE0 (3.6 and 3.7); RadeonRX.chip 2.11: 0x0102C918. The function serves the command ring of chips from the R600 on; the separate 2D code for the R500 (X1300 to X1950) was not examined. From 3.6 to 3.7 the visible texts changed only in version and address strings, so the correction is all in the code.
[^nova]: Dates from the Readme; sale of NovaBridge: [amiga-news.de](https://amiga-news.de/en/news/AN-2022-10-00116-EN.html).
[^ak]: Descriptors and code of the files; statements on priorities and required versions from the documents of the package. The 8SVX test ran on the emulated X5000 with FE Update 2.
[^commands]: Argument templates in the files; the switches of `Version` without effect are stated in its document. The argument error is concluded from the templates.
[^sfs]: Versions and code of the files. The file system has 142,008 instead of 139,336 bytes of code; in diskcache.library 6 of 27 functions differ.
[^versions]: Version strings, code and checksums of the files in each archive; corrections as stated in the documents of the package.
