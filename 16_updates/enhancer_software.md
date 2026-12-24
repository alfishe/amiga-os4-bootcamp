[← Home](../README.md) · [Updates and Releases](README.md)

# Enhancer Software, Release by Release

> **Type**: reference
> **Applies to**: Enhancer Software 1.3 to 2.2 of A-EON Technology (2017 to 2022), on AmigaOS 4.1 Final Edition; compared with FE Updates 1, 2 and 3

## Overview

Enhancer Software is a commercial package by A-EON Technology for AmigaOS 4.1. **It is a third-party product, not an update of the operating system**, but it replaces system files: Shell commands, datatypes.library, ReAction classes, preferences, and since version 2.0 even `Copy` and `Version` [Web 2]. It is also the source of RadeonHD.chip 2.x and 3.x, RadeonRX.chip, Warp3D Nova and ogles2.library. This article lists its releases and module versions, what the change logs state, what the files show, and which files it shares with the FE updates. The drivers themselves are described in [RadeonHD and RadeonRX Drivers](../06_graphics/radeon_hd_and_rx_drivers.md) and [Warp3D Nova](../07_3d/warp3d_nova.md).

## How to Read This Article

| Word | Meaning |
|---|---|
| **stated** | a change log, Readme or manual in the package says so. Not checked, unless the text says more |
| **in the code** | seen in the files or in the installer script `[RE]` |
| **tested** | only the sound classes, in the emulator `[Live]`: see [FE Update after the Enhancer](#fe-update-after-the-enhancer). No installer was run. The disks of Live systems 1 and 2, which carry parts of the package, were compared file by file |

- Twelve archives were compared: 1.3, 1.4, Core 1.0, 1.5, seven betas of 2.0, and 2.2. **The finals of 2.0 and 2.1 and all releases before 1.3 were not available.** Where the text says "in 2.2", the change may have come with one of the two missing releases.
- **Betas are marked as betas.** Their own version file does not do so: it says only "Plus Edition 2.0". A file from a beta on your disk therefore looks like a file from the final.
- The archive of 2.2 has several change logs. The general one, `Changes.doc`, covers only the last step and gives versions, seldom reasons. Graphics, 3D and video have real change logs. For most other modules no reason for a change is given anywhere.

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
| 2.0 | – | 28.3.2021 | not examined; announced with Nova 1.83, ogles2 3.1, RadeonRX 2.4, datatypes.library 54.11, seven Shell commands and five AK- picture datatypes [Web 2] |
| 2.1 | – | 17.10.2021 | not examined; its component list adds `AddBuffers`, AK-8SVX, AK-BMP, the tabbed gadget and the Datatypes preferences to that of 2.0 [Web 3] |
| 2.2 | 9.8.2022 | 9.8.2022 | Nova 54.16, ogles2 3.3, RadeonRX 2.11, newer Shell commands and datatypes, dt2ico |

*"Published" from [Web 1]. Version file dates: `Version.txt` of each archive `[RE]`. The examined archives of 1.3 to 1.5 call themselves "Plus Edition", that of 2.2 names no edition. amiga-news.de reported 1.1 on 30.8.2016, a day before the date in [Web 1] [Web 4].*

**The date of the version file is not always the date of the package.** Beta 25 contains an installer script of 3.11.2019; betas 27 and 28 contain RadeonHD.chip 3.7 of 19.11.2019, and beta 28 also Nova 1.67 of 22.11.2019. These packages were made later than their version file says `[RE]`.

The release notes are not a reliable list of what is inside. In every examined beta they are behind the files: beta 33 announces Nova 1.72 and contains 1.74 `[RE]`. The gap in 1.5 is not mentioned in its notes either: the 1.4 archive has `W3DN_GCN.library` 1.58, the 1.5 archive has none `[RE]`. Between the two, in October 2018, A-EON began to sell the drivers for Polaris cards as a separate product, the "Enhancer Software Graphics Upgrade", with RadeonHD 3.6, RadeonRX 1.11 and the Nova driver for RadeonRX [Web 5]. That is the likely reason for the gap `[Inferred]`.

## Modules by Version

A dash means that the archive does not have the file. All versions are the version strings of the files `[RE]`.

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

The betas between them: Nova 1.67 (28), 1.68 (29), 1.70 (30), 1.73 (32); ogles2 2.11 from beta 29; RadeonRX 1.15 (27 to 29), 1.17 (30), 2.2 (32) `[RE]`.

### Replacements for Files of AmigaOS

These paths also exist on an AmigaOS disc or in an FE update. So does RadeonHD.chip: the X5000 disc of AmigaOS has 0.65 (12.8.2016), whose version string says `RadeonHD.chip.lite` `[RE]`.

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

`System/NotificationServer` has no file of the same name in the system. It takes the place of RinghioServer: the installer offers to remove that one from the start-up drawer `[RE]`.

Beta 32 had datatypes.library **54.20**, beta 33 has **54.2** with a later date `[RE]`. The number went down. An installer that compares versions keeps the older file.

### New Components

| Group | Content in 2.2, first release examined that has it |
|---|---|
| Picture and sound datatypes | AK-ILBM 54.16, AK-JFIF 54.16, AK-PNG 54.15, AK-GIF 54.14, AK-BMP 54.4, AK-TIFF 54.17, AK-8SVX 54.1 (all 2.2); mpega 54.11, mod 54.3, info 52.3 and simplehtml 0.23 (1.3), logfile 53.5 (1.4) |
| ReAction classes | tabbed 54.455, toolbar 53.6 (2.2); listviewer 54.25, tickbox 53.14, select 53.7, progressbar 53.12, sliderbar 53.22, anim 53.7, piechart 53.1, optionbutton 53.2, clock, datesheet, time, shared.image, infowindow.class 53.15 (1.3); mediadeck 53.9 (1.4); infodata 53.3 (1.5) |
| Libraries | zip 53.12, geocode 1.4 (1.4); exif 53.1, clipview 1.12 (1.3); sensormaster 40.456 (2.0 beta); mpega 2.4 (2.2) |
| Network drivers | `p50x0_eth.device` 52.6 for the X5000, `A1222eth.device` 1.2 (1.4) |
| Audio drivers | hdaudio 6.23 (1.5), oxygenhd 4.1 (2.0 beta), a1222 6.3 (2.2) |
| Preferences | Datatypes 54.10 (2.2), Power 1.7 (2.0 beta 32), AmiSphere 53.37, CANDIPrefs 1.6 (1.3) |
| Commands and tools | SystemReboot 54.1, RequestChooser 1.2 (1.3), dt2ico 54.2 (2.2), Updater 53.73, AmiSphereServer 53.38 (1.3) |
| Programs | MultiViewer 3.18, MultiEdit 2.17, TuneNet 2.18, X-Dock 2.54, AmiDVD 1.53, PartitionWizard 53.7, Exchanger 54.4, ClipViewer 1.12, Calendar 53.31, CANDI (1.3); Archiver 53.26, InfoWB 53.43 (2.0 beta) |

*Version strings of the files `[RE]`.*

**`p50x0_eth.device` exists in no FE disc or update examined, only here.** The onboard Ethernet of the X5000 also works without this package if the driver came with the machine; where such a copy comes from was not checked.

## Changes, Library by Library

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

*Source: Enhancer Software 2.2 archive, Readme of RadeonHD.*

In the code, **the function that waits for the GPU is the same in all versions**: 0.65 from the X5000 disc of AmigaOS, 2.22, 3.6 and 3.7. All have 227 instructions and differ only in structure offsets, addresses and branch hints. Both loops in it have no limit: they end only when the awaited fence number arrives `[RE]` (offsets under [References](#references)). The function serves the command ring of chips from the R600 on; the separate 2D code for the R500 (X1300 to X1950) was not examined. This is a reading of the code. **That it causes freezes on real boards is not proven**; it means only that no version of this package can end the wait once such a chip has hung. RadeonRX.chip 2.11 does not have this loop: after about 3 s it resets the chip, marks the job as done and returns `[RE]`.

From 3.6 to 3.7 the visible texts changed only in version and address strings, so the correction is all in the code `[RE]`.

### RadeonRX.chip

| Version | Stated |
|---|---|
| 1.11 | dangling pointers; random crashes with Nova and ogles2 |
| 1.13 | a crash or lock-up when a context is closed |
| 1.15 | 64-bit addresses cut off, memory damage above 4 GiB; handlers that prepare the card for a restart of the machine |
| 1.18 | compressed firmware; an endless loop in PCI bridge code corrected. **Broke the firmware loading** |
| 1.19 | repairs 1.18; takes back command buffer optimizations that damaged graphics |
| 2.1, 2.3 | GART added; switched off again on machines without cache coherency, because the Sam460 froze |
| 2.7 | copy routine that knows the cache line size of the X1000 and X5000 |
| 2.9 | complete GART; further endless loops corrected |
| 2.10 | buffer overflow and DSI exceptions with large copies corrected; list calls for DMA run in supervisor mode |
| 2.11 | missing graphics in a Quake 3 port, **an error that 2.10 had introduced** |

*Source: Enhancer Software 2.2 archive, Readme of RadeonRX.*

In the code: the messages about a timeout, a hung ring and a GPU reset are in every version examined, from 1.12 on. Versions 1.12 to 1.17 say that GART is not supported; 2.11 has the message that turns GART off on a machine without coherency `[RE]`. The driver file shrank from 3.7 MB to 1.8 MB when the firmware was compressed `[RE]`. What the reset does is described in [RadeonHD and RadeonRX Drivers](../06_graphics/radeon_hd_and_rx_drivers.md).

### Warp3D Nova

The Readme has **two parallel lines**: 1.85 (28.4.2021) is newer than 54.1 to 54.4, and 54.1 (3.3.2021) is the first entry that names NovaBridge, which went on sale in October 2022 [Web 6]. A version test such as "54 is newer than 1.85" is wrong for these four.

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

*Source: Enhancer Software 2.2 archive, Readme of Warp3D Nova.*

Two limits remain in the Readme of 54.16: data buffers hold only 32-bit data, and only a part of SPIR-V is accepted, without boolean uniforms. **NovaBridge itself is in none of the archives** `[RE]`; it was sold separately ([3D Overview](../07_3d/3d_overview.md)).

### ogles2.library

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

*Source: Enhancer Software 2.2 archive, `OpenGLES2.doc`.*

**Take 3.2 or newer together with Nova 54.x.** The author states that newer Nova versions exposed errors of the older ogles2, among them wrong output for `glDrawElements` with 8- or 16-bit indices. The interface table grew from 152 slots (1.15) to 168 (3.3) `[RE]`, so a program made for the new functions must test the version.

### datatypes.library and Datatypes

**datatypes.library 54.x of this package is not a later version of the library in AmigaOS.** It is a separate implementation:

- Its copyright names AmigaKit Ltd; in beta 32 it named A-EON `[RE]`.
- Almost no function matches: 2 of about 140 `[RE]`. Another compiler alone could cause that, so this count supports the other points and proves nothing by itself.
- All 63 slots of the SDK interface that hold methods are filled. Reserved and private ones share a function that returns 0 `[RE]`.

FE Updates 1 to 3 carry their own 54.6, 54.7 and 54.9. **Two families of code use the same number range**, so "54.15 is newer than 54.9" is true for the number and false for the content. Even inside the package the number fell, from 54.20 in beta 32 to 54.2 in beta 33 one week later:

<img src="assets/datatypes_two_lines.svg" width="1000" alt="Version of datatypes.library over time in two separate lines: AmigaOS rises from 54.6 to 54.7 and 54.9; the Enhancer line starts at 54.20, falls to 54.2 one week later, is announced as 54.11 in 2021 and reaches 54.15 in 2022, above the 54.9 of 2025">

*Dates of the packages, not of datatypes.library. AmigaOS: 28.12.2016, 23.12.2020 (public date) and 17.10.2025, see [Release Matrix](release_matrix.md#releases). Enhancer Software: version files of 12.7.2020, 19.7.2020 and 9.8.2022, see [Releases](#releases). Versions: strings of the files `[RE]`. The hollow mark is the 54.11 in the announcement of 2.0, 28.3.2021 [Web 2]; 2.0 and 2.1 were not examined.*

| File | What the package says or shows |
|---|---|
| `AddDataTypes` 54.10 | stated: a higher priority value wins, and "Other versions work the opposite way"; the option `REVERSEPRI` turns this round. It adds `REMOVE`, `NOREPLACE`, `VERBOSE` and others `[RE]` |
| AK- datatypes | own descriptors for ILBM, JPEG, PNG, GIF, BMP, TIFF and 8SVX. AK-JFIF and AK-TIFF have priority 1, the others 0. The JPEG, PNG and GIF descriptors of the AmigaOS disc have priority 0, its TIFF 1 `[RE]` |
| sound.datatype | rewritten between 53.6 of AmigaOS and 53.27: the code is almost three times as large `[RE]`. wav, mpega and mod need 53.23 or newer (stated). FE Update 2 brings 53.7 |
| mod.datatype 54.2 | beta 32 has another build under the same number and date: 395 KB of code instead of 88 KB `[RE]` |

### Shell Commands

All eight commands of 2.2 are dated 28.7.2022 and carry a copyright of AmigaKit Ltd. Their argument templates differ from those of AmigaOS `[RE]`:

| Command | New in the template | Missing or without effect |
|---|---|---|
| `Copy` | `SPEED`, `STATS` | **`FOLLOWLINKS`**, which `Copy` 53.13 has |
| `List` | `LFORMATQUOTE`, `NOCOM` | **`MULTI`**, which `List` 53.19 has |
| `Dir` | `FOLLOWLINKS` | – |
| `Assign` | `INHIBIT` | – |
| `MakeDir` | `ICON` | – |
| `AddBuffers` | `SET`, `LIST`, `QUIET` | – |
| `Version` | `ORIGIN`, `CHECKSUM`, `NONAME`, `NOVEREXTRA`, `SKIPVER` | `UNIT`, `INTERNAL` and `RES` are accepted and do nothing (stated) |

A script that uses `Copy … FOLLOWLINKS` or `List … MULTI` gets an argument error after the installation `[Inferred]` from the templates.

### File System and Cache

SmartFilesystem 1.293 and diskcache.library 3.31 have been in the package without a change since 1.3. AmigaOS has 1.290 and 3.30 on the Sam460 disc; the X5000 disc and the FE updates contain neither `[RE]`. The package has **no change log** for either. The code is a little larger: 142,008 instead of 139,336 bytes for the file system. In diskcache.library 6 of 27 functions differ `[RE]`. What was corrected is unknown.

[Known Defect F3](../13_diagnostics/known_defects.md#f3-smartfilesystem-above-2-tib), the overwritten data above 2 TiB, was seen in a system with SmartFilesystem 1.293. So 1.293 has this error. Whether 1.290 has it was not tested.

**Consequence for this knowledge base:** the disk behind the reference "Live system 1" has RadeonHD.chip 2.22, SmartFilesystem 1.293, diskcache.library 3.31, `p50x0_eth.device` 52.6, `Format` 53.50, sound.datatype 54.6 and wav.datatype 54.4, among others, with the same checksums as this package `[RE]`. Results for these modules describe Enhancer Software, not a plain installation of FE Update 1.

### Other Modules

| Module | Change |
|---|---|
| Warp2D 1.4, 1.5 | stated: crashes and drawing errors corrected; needs Nova |
| va.library 1.4 to 1.11 | stated: a slowdown (1.4), wrong position without compositing (1.7, 1.8), a crash if the video unit does not start (1.9) |
| z, expat, ssh2-handler | same version numbers as in FE Update 2, other bytes. In ssh2-handler 380 of 385 functions are identical: another build, no other function `[RE]` |
| codesets, filesysbox, lzma | the 2.2 files and those of FE Update 2 are identical byte for byte `[RE]` |
| `Format` 54.13, listviewer 54.25, Exchanger 54.4 | rebuilt or rewritten; the package gives only the number |
| Sound preferences 53.23 | stated: wrong program name at start, volume of the EMU10k driver |
| NotificationServer 53.72 | stated: damaged pens corrected |

## Summary by Subsystem

| Subsystem | Better (stated) | Corrected (stated) | New errors |
|---|---|---|---|
| Graphics | all video memory, GART and copies by the GPU on RX | addresses above 4 GiB, buffer overflow, endless loops in RX | RX 1.18 firmware, 2.10 missing graphics: both admitted and corrected |
| 3D | Polaris, mixed vertex buffers, NovaBridge | freezes of RX 570/580, crashes after failed locks | Nova 1.76, 1.78, 54.7, 54.11, 54.13; ogles2 2.0: admitted and corrected. 1.5 has no Polaris driver `[RE]` |
| Video | decoding by the graphics card | freeze and crash of the video unit | none known |
| Datatypes | new decoders, JPEG with camera data | not listed | another order of priorities (stated); version number went down in beta 33 `[RE]` |
| Shell | more options | not listed | options lost in `Copy`, `List`, `Version` |
| Drivers | network of the X5000 and A1222, HD audio | not listed | none known |
| File system | – | not listed | none known; F3 is there in all releases examined |

**Suspicions, not proven:**

- Old AmigaOS descriptors and the AK- descriptors for the same format can both stay active (see next section). With equal priority the AK- descriptor won in one test with an 8SVX file, on Live system 2 `[Live]`; the other formats were not tested.
- The 54.x datatypes.library and the `AddDataTypes` of FE Update 3 come from different sources. Whether they agree on the order of priorities was not tested.
- An application that relies on private functions of the original datatypes.library gets 0 from the replacement.

## What the Installer Does

It is a script for the Amiga Installer. This is what the script of 2.2 does `[RE]`:

- **It does not check the version of AmigaOS.** The drivers and Nova require 4.1, Nova the Final Edition (stated).
- **Most modules are copied with the version test of the Installer** (`copylib`): only a higher number replaces a file. The script does not warn when it replaces a system file from another publisher. An expert can force the copy.
- **RadeonHD.chip and RadeonRX.chip are an exception.** If the installed driver has a higher *major* version, the script asks, with "No (recommended)" as the default. On "Yes" it deletes the newer file and installs its own. Icons, descriptors, clipview.library and some preferences are copied without a test.
- **It does not change the Kicklayout.** RadeonRX.chip, SmartFilesystem and diskcache.library only lie in `SYS:Kickstart` until you add a line. The documentation says so. A RadeonHD.chip already listed is used at the next start.
- **A backup is optional.** It goes to a drawer under `SYS:Storage`.
- **The old picture descriptors are deleted only if you choose the backup.** Without it, both sets stay in `DEVS:DataTypes`.
- It offers to change default tools of icons, to replace RAWBInfo by InfoWB and to add assigns to `S:User-Startup`.

Errors in the script `[RE]`:

- The warning "a newer revision is already installed" for RadeonRX prints the version numbers of RadeonHD.
- Three sections (Calendar, Clock, PTP) copy a missing gadget to `SYS:Classes` instead of `SYS:Classes/Gadgets`. The section for the ReAction classes uses the right drawer.

## Collisions with the FE Updates

"Higher" means the version number. The Enhancer files are those of 2.2.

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

*Compared by path, version and checksum `[RE]`. Dash: not in that update.*

**No FE update contains RadeonHD.chip, RadeonRX.chip, SmartFilesystem, diskcache.library, Nova or ogles2.library.** An FE update never replaces the drivers of this package.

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

### Enhancer after an FE Update

The version test compares two unrelated families and lets the Enhancer file win, whatever its date. On **FE Update 3** this removes two stated corrections: memory damage in datatypes.library when it is opened before `AddDataTypes` has run, and an error in `AddDataTypes` that could crash other programs such as MultiView at random (FE Update 3 archive, ChangeLog, which calls the command 54.5; the file says 54.4). It happens only if you select these two parts in the Enhancer installer. Whether the Enhancer files have the same errors is unknown.

### FE Update after the Enhancer

**It can replace the Enhancer files, although their numbers are higher.** The disk of Live system 2 shows the result; it carries parts of Enhancer 2.2 and FE Update 2. All 14 programs and libraries that the two packages share under one path with different content are there in the version of FE Update 2, byte for byte: seven commands, sound.datatype, datatypes.library, `Format`, `Clock`, z, expat and ssh2-handler. What only Enhancer has, or FE Update 2 does not touch, is the Enhancer file: CLI 54.5, wav.datatype 54.14, the Sound and Time preferences, RadeonHD.chip, RadeonRX.chip, Nova and ogles2 `[RE]`. The clearest case is sound.datatype: 54.6 was installed there earlier, and the active file is 53.7. So an FE update did replace a higher number `[Inferred]`. For the other files it is also possible that parts of Enhancer 2.2 were not selected.

The FE updates use the Installation Utility. Version 53.15 of it contains a requester "already exists. Do you want to overwrite it?" with Overwrite, Skip, Always and Never, and no text about versions `[RE]`.

- "Always" brings the system files back. sound.datatype goes from 54.14 to 53.7, while wav 54.14 and mpega 54.11 stay. **After that WAV files can no longer be opened**; see the test below. Put sound.datatype 54.14 of Enhancer 2.2 back and restart: this repaired WAV in the test below `[Live]`. Going back to the wav.datatype of AmigaOS (53.5 on the X5000 disc) should do the same `[Inferred]`.
- FE Update 2 also puts the TIFF descriptor back next to AK-TIFF, with the same priority 1. On the disk of Live system 2 all seven pairs exist: 8SVX, BMP, GIF, ILBM, JPEG, PNG and TIFF next to their AK- descriptors `[RE]`.
- "Never" leaves datatypes.library and `AddDataTypes` of 2022 in place, without any message later.

**Test of the mixed sound classes** `[Live]`. Small valid files were written to `RAM:` and opened with `NewDTObject()` and `GID_SOUND`, on the emulated X5000:

| | Live system 2 | Live system 1 |
|---|---|---|
| Classes | sound.datatype **53.7**, wav.datatype 54.14 | sound.datatype 54.6, wav.datatype 54.4 |
| WAV, 8 bit mono 22,050 Hz and 16 bit mono 44,100 Hz | recognized as WAVE; **`NewDTObject()` returns NULL**, `IoErr()` 236, `ERROR_NOT_IMPLEMENTED` | object created, attributes read, disposed |
| 8SVX | recognized by the AK- descriptor; NULL, `IoErr()` 212, `ERROR_OBJECT_WRONG_TYPE` | object created, 7999 samples |

The cause for WAV is in the code: wav.datatype 54.14 asks its superclass for the method `SDTM_FETCH` (0x661), which came with 53.23, and sets error 236 if it is missing. sound.datatype 53.7 does not have it `[RE]`. mpega.datatype 54.11 contains the same method number and error, so MP3 files probably fail as well `[Inferred]`. The cause for 8SVX was not examined.

**The repair was tested too** `[Live]`. On Live system 2, sound.datatype 53.7 was replaced by 54.14 before anything had opened it. Both WAV files then opened with the right length and rate. 8SVX still failed with `IoErr()` 212, so it has another cause. Replacing the file while 53.7 is in memory changes nothing until a restart.

Limits: emulated systems, one run of the repair, two WAV formats, no playback, MP3 not tested.

## Relevant to the Stability of an X5000

| Part | Relevance |
|---|---|
| RadeonHD.chip | 3.7 is worth having over 2.22 and 0.65: paging crash (3.2), addresses above 4 GiB (3.7). It does **not** remove the endless wait for a hung GPU, which was found by reading the code and not on a board |
| RadeonRX.chip | 2.11 is the newest here; do not stay on a beta (1.12 to 2.2). Those miss the corrections of 2.9 and 2.10: endless loops, buffer overflow, DSI |
| Nova and ogles2 | 54.16 and 3.3, both from the same release. An RX 570 or 580 needs at least 1.84 or 54.4 |
| SmartFilesystem 1.293 | keep partitions below 2 TiB, counted from the start of the disk |
| datatypes.library, `AddDataTypes` | run at each start. On FE Update 3 prefer the files of the update |
| `p50x0_eth.device` 52.6 | unchanged since 1.4; its behavior is described in [SANA-II Drivers](../10_networking/sana2_drivers.md) |

All in this table rests on change logs and on the code; nothing was measured on a board. The causes of freezes in the kernel are independent of this package: [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md).

**How to see what you have:** ask for version *and* date. The two datatypes libraries, the betas and the finals can only be told apart that way.

```sh
Version LIBS:datatypes.library FILE FULL
Version SYS:Kickstart/RadeonHD.chip FILE FULL
```

## Pitfalls

### Do not compare version numbers across publishers

*Wrong*: "54.15 is higher than 54.9, so it contains the corrections of 54.9." *Why*: the libraries come from different publishers, and no common code was found. *Right*: decide by publisher and date, and keep a copy of the file you replace.

### Do not install without the backup

Without the backup the installer keeps the old picture descriptors, and nothing tells you which files it replaced. Choose the backup, or copy `C`, `Libs`, `Classes`, `Devs` and `Kickstart` yourself.

### Do not expect a new driver after copying it

RadeonRX.chip in `SYS:Kickstart` does nothing without its line in the Kicklayout. See [Kicklayout](../02_boot/kicklayout_and_loader.md).

### Do not mix 3D parts of different releases

Nova 54.x with ogles2 2.11 shows wrong graphics for reasons that the author describes. Replace `Warp3DNova.library`, both drivers in `LIBS:Warp3DNova/` and ogles2.library together. Release 1.5 has no W3DN_GCN: over 1.4 it leaves the driver 1.58 next to the library 1.65 `[Inferred]`; whether that pair works was not tested.

## Not Known

- The files of the finals 2.0 and 2.1; their components are known only from the announcement and the wiki. For RadeonHD.chip the sources disagree: the announcement of 2.0 names 3.6 [Web 2], although betas 27 to 33 have 3.7 `[RE]`; a later report says that 3.7 came with 2.1 [Web 7].
- What SmartFilesystem 1.293 and diskcache.library 3.31 correct.
- How the two datatypes families behave together in practice, and which of two descriptors for one format wins, apart from the one 8SVX test.
- Whether the soft reset of RadeonRX.chip works on an X5000 with a hung card.
- Whether a complete release after 2.2 exists. The wiki page names 2.2 as the current one, but was last changed on 26 December 2022 [Web 1]. Single drivers did go on: RadeonHD 5.14 (September 2022) and 5.20 for the Sam460 (April 2024), RadeonRX 2.12 (January 2023) [Web 7], [Web 8], [Web 9]. They were not examined.

## References

- Enhancer Software archives 1.3, 1.4, Core 1.0, 1.5, 2.0 beta 25, 27, 28, 29, 30, 32, 33 and 2.2: `Version.txt`, `ReleaseNotes.doc`, `Changes.doc`, installer script, module files `[RE]`
- Enhancer Software 2.2 archive: Readme files of RadeonHD, RadeonRX, Warp3D Nova, Warp2D and va.library; `OpenGLES2.doc`; documents of the commands
- Wait function of RadeonHD.chip: 0x0107F280 (0.65), 0x01091284 (2.22), 0x01092BE0 (3.6 and 3.7); of RadeonRX.chip 2.11: 0x0102C918 `[RE]`
- Test for `SDTM_FETCH` in wav.datatype 54.14: 0x01003208 to 0x01003238, error set at 0x01003C60; method number: `datatypes/soundextens.h` in the SDK part of the package `[RE]`
- File lists and checksums of the disks behind Live systems 1 and 2 `[RE]`
- FE Update 1, 2 and 3 archives, AmigaOS 4.1 FE discs for the X5000 and Sam460: module files; `ChangeLog.guide` of FE Update 3
- [Web 1] [Enhancer Software, wiki.amiga.org](https://wiki.amiga.org/enhancersoftware): release dates
- [Web 2] [Enhancer Software 2.0](https://amiga-news.de/en/news/AN-2021-03-00076-EN.html), amiga-news.de, 28 March 2021: components with versions
- [Web 3] Component lists of [2.0](https://wiki.amiga.org/index.php/Enhancer_Software_2.0) and [2.1](https://wiki.amiga.org/index.php/Enhancer_Software_2.1), wiki.amiga.org
- [Web 4] [Enhancer Software 1.1](https://amiga-news.de/en/news/AN-2016-08-00064-EN.html), amiga-news.de, 30 August 2016
- [Web 5] [Enhancer Software Graphics Upgrade](https://amiga-news.de/en/news/AN-2018-10-00054-EN.html), amiga-news.de, 25 October 2018
- [Web 6] [NovaBridge V54 available](https://amiga-news.de/en/news/AN-2022-10-00116-EN.html), amiga-news.de, 27 October 2022
- [Web 7] [RadeonHD V5](https://amiga-news.de/en/news/AN-2022-09-00076-EN.html), amiga-news.de, 21 September 2022
- [Web 8] [RadeonHD V5.20 for Sam460](https://amiga-news.de/en/news/AN-2024-04-00014-EN.html), amiga-news.de, 5 April 2024
- [Web 9] [RadeonRX V2.12](https://amiga-news.de/en/news/AN-2023-01-00049-EN.html), amiga-news.de, 11 January 2023

## See Also

- [Release Matrix](release_matrix.md)
- [FE Update 3, Module by Module](update3.md)
- [Graphics and GUI History](graphics_gui_history.md)
- [Regressions](regressions.md)
- [RadeonHD and RadeonRX Drivers](../06_graphics/radeon_hd_and_rx_drivers.md)
- [Warp3D Nova](../07_3d/warp3d_nova.md) and [OpenGL ES 2](../07_3d/opengl_es2.md)
- [Known Defects](../13_diagnostics/known_defects.md)
