[← Home](../README.md) · [Overview](README.md)

# Versions of AmigaOS 4 — Releases, Module Versions, SDKs, and How to Ask

<!-- type: reference -->

> **Applies to**: AmigaOS 4.0 to 4.1 Final Edition Update 3; SDK 54.25

## Overview

An AmigaOS 4 system has several version numbers: the name of the release, such as "4.1 Final Edition Update 2", and a separate number for the kernel and for each library, such as exec 54.30. This article connects them in tables, from release names to module versions, SDKs and the `V5x` marks in the documentation, and ends with a program that asks for them. A program tests the version of the library whose function it calls, not the name of the release. The story behind the dates is in [History](history.md), the versions of all modules of one system in [Module Versions](../15_references/module_versions.md).

## Four Numbers in One System

"4.1" alone says little. It can be a system of 2008 or one of 2025, with seventeen years of updates between them. Since 2012 single components have been updated between releases as well, so even two systems with the same release name can hold different modules. **Test the version of the library whose function you call, never the name of the release.**

This is what one X5000 with FE Update 1 says about itself:

| Number | On this system | What it tells |
|---|---|---|
| Release string | `Release 4.1 - Final Edition Update 1` | text for people, from `IVersion->GetReleaseString()` |
| Version of version.library | 53.15 | the release, by the next table. The environment variable `Workbench` holds the same value |
| Version of exec.library | 53.89 | the kernel. The environment variable `Kickstart` holds the same value |
| Version of any other module | dos 53.158, graphics 54.226, utility 54.1, … | the only number that decides whether a function exists |

The major number of a module says when its line was renewed, not in which release it was delivered. One system therefore mixes 53 and 54, and even 4.307 for bsdsocket.library.[^four]

## Releases and version.library

If you do need the release, version.library is the module that exists for this purpose. Its own version stands for the release, and its autodoc has the table.

| AmigaOS release | version.library | Date in the autodoc | Public release |
|---|---|---|---|
| 4.0 (Developer Pre-release) | 50.2 | 5/2003 | May 2004 (gone gold on 16 April) |
| 4.0 Update 1 | 51.1 | 9/2004 | 10 October 2004 |
| 4.0 Update 4 | 51.4 | 12/2005 | 8 February 2006 |
| 4.0 for Classic ("Update 4 (CyberStormPPC/BlizzardPPC)") | 52.2 | 10/2007 | 30 November 2007 |
| 4.1 | 53.1 | 12/2008 | August or early September 2008 |
| 4.1 Update 1 | 53.2 | 12/2009 | 14 January 2010 |
| 4.1 Update 2 | 53.3; Classic disc: 53.2 | 1/2011 | 30 April 2010 |
| 4.1 Update 3 | 53.7 | 8/2011 | 29 August 2011 |
| 4.1 Update 4 | 53.8 | 9/2011 | 22 December 2011 |
| 4.1 Update 5 | 53.10 | 1/2012 | January 2012 (X1000), 16 August 2012 |
| 4.1 Update 6 | 53.11 | 10/2012 | 30 November 2012 |
| 4.1 Updates 7 and 8 | 53.12, 53.13 | 1/2014, 9/2014 | not released |
| 4.1 Final Edition | 53.14 | 10/2014 | 18 December 2014 |
| Final Edition Update 1 | 53.15 | 5/2016 | 31 December 2016; X5000 pre-release 30 November 2016 |
| Final Edition Update 2 | 53.17 | 12/2020 | 23 December 2020 |
| Final Edition Update 2 with hotfix | 53.18 | 1/2021 | 12 January 2021 |
| Final Edition Update 3 | 53.21, not listed in the autodoc | file: 28.8.2024 | 18 October 2025 |

The date in the autodoc is usually earlier than the release, probably because it is the date of the library file: the version.library 53.15 on the X5000 disc is dated 7 May 2016, almost seven months before that disc came out. The archive of FE Update 1 holds a file with the same number and the date 28 December 2016. Two rows do not fit, 4.1 and 4.1 Update 2, whose dates are months *later* than the release. Both lie shortly before an edition for another machine, 4.1 for the Pegasos II on 31 January 2009 and Update 2 for the Sam460ex on 27 January 2011, and may belong to those.[^releases]

Do not read the table backward without care. The Classic disc with Update 2 of April 2011 has version.library **53.2** of 2.12.2009, so 53.2 does not prove Update 1. Updates 2 and 3 of 4.0, the Final Update of December 2006 and the July 2007 Update have no row at all. And the table ends before FE Update 3, although SDK 54.25 belongs to that update; its library is 53.21 and answers "Release 4.1 - Final Edition Update 3". Treat an unknown higher version as "newer", not as an error.

Hyperion also numbers its packages, in a way that invites confusion. The Update 2 archive with the hotfix integrated has "version number 53.14". As a version.library number, 53.14 would be the original Final Edition.

## Kernel and System Libraries by Release

When somebody sends you a version number, this table tells you what they have installed. Empty fields have no source.

| Release | exec | dos | graphics | intuition | Source |
|---|---|---|---|---|---|
| 4.0 Update 1 | 51.17 | 51.14 | | 51.9 | fan site |
| 4.0 Update 2 | 51.20 | 51.24 | 51.12 | | Hyperion |
| 4.0 Update 3 | 51.29 | 51.57 | | 51.27 | fan site |
| 4.0 Update 4 | 51.32 | 51.85 | | 51.47 | fan site |
| 4.0 for Classic | 52.15 | 52.22 | 52.1 | 52.4 | disc |
| 4.1 Update 2, Classic | 53.16 | 53.58 | 53.4 | 53.30 | disc |
| 4.1 Update 3 | 53.22 | 53.76 | not in the archive | 53.32 | release archive |
| 4.1 Update 4 | 53.25 | 53.90 | not in the archive | 53.35 | release archive |
| 4.1 Update 5 | 53.34 | 53.112 | not in the archive | not in the archive | release archive |
| 4.1 Final Edition, discs for Pegasos II, Sam460ex and Classic | 53.70 | 53.157 | 54.148 | 54.10 | disc |
| Final Edition Update 1, X5000 | 53.89 | 53.158 | 54.226 | 54.26 | running system |
| Final Edition Update 2, first archive | 54.28 | 54.107 | 54.248 | 54.28 | release archive |
| Final Edition Update 2 with hotfix, X5000 | 54.30 | 54.112 | 54.248 | 54.28 | running system |
| Final Edition Update 3, X5000 | 54.57 | 54.136 | 54.256 | 54.33 | running system |

Update 6 contains none of the four. Within one package of FE Update 1, 2 or 3 the kernels of all machines have the same version; the A1222 has no kernel in these archives.[^modules] The [Release Matrix](../16_updates/release_matrix.md) has 50 modules, and [Kernel and DOS History](../16_updates/kernel_dos_history.md) says what the updates changed for programs.

A kernel can be much older than its release: 54.57 is dated July 29, 2023, FE Update 3 came in October 2025. And a release name in a document can point to a version that nobody got. The autodoc marks the obsolete `p96` functions with "From AmigaOS 4.1 Final Edition (Graphics v54.177)", but the three discs of 2014 that we examined contain 54.148, and FE Update 1 has 54.226. 54.177 was probably an internal version of the time between.[^v177] Test for the version, not for "Final Edition".

## What a V Mark Means

Autodocs and headers mark functions and tags with the first version of *their own library* that has them.

| Mark | Release line |
|---|---|
| V50 | 4.0 Developer Pre-release |
| V51 | 4.0 for AmigaOne, from Update 1 |
| V52 | 4.0 with support for Classic Amigas |
| V53 | 4.1 |
| V54 | components renewed for the Final Edition or later; not in the official table |

A mark with a revision, such as V53.72, is exact. A mark without one, such as V54, means "some 54.x", and that is not enough to rely on: `SortList()` of utility.library is marked V54.2 and missing in the 54.1 of FE Update 1.[^marks]

### Milestones for Developers

| Library | From | What arrived |
|---|---|---|
| exec | V50 | interfaces, `AllocSysObject()`, `AllocVecPooled()`, item pools, `CreateTaskTags()`, DMA calls, `GetCPUInfo()` |
| | V51 | `AllocVecTagList()`, named memory, list functions `GetHead()` to `GetTail()` |
| | V52 | mutexes; `NewStackRun()` from V52.6 |
| | V53 | `ReadTaskContext()` V53.25, debug symbols and `StackTrace()` V53.41, `AttemptSemaphoreWithSignal()` V53.77 |
| | V54 | `GetSystemInfo()` V54.27, `SetTaskAffinity()` V54.48 |
| dos | V51 | 64-bit file positions V51.64, notification of the process and DOS lists, `ExamineObject()` and `ObtainDirContext()` V51.104 |
| | V52 | `GetOwnerInfo()`, `SetOwnerInfo()` V52.18 |
| | V53 | `GetPID()` V53.58, functions for vector ports, `ResolvePath()` V53.137 |
| | V54 | `DoPkt64()` V54.65, asynchronous I/O V54.91, waiting for child processes V54.107, `SubLock()` V54.132 |
| graphics | V51 | `BltBitMapTagList()` |
| | V53 | `CompositeTagList()` |
| | V54 | bitmap locking, true-color pixels, board and monitor data: all in the interface of 54.148, see below; overlay windows V54.212 |
| layers | V53 | window transparency: `ChangeLayerAlpha()` |
| intuition | V50 | most new calls, among them BOOPSI calls as methods |
| | V54 | menus from `menuclass`; built-in iconification V54.31 |
| utility | V51 | `ClearMem()`, `MoveMem()` |
| | V53 | `CreateSplayTree()` V53.2 (the other splay tree functions are marked V50), `Strlen()` V53.4 |
| | V54 | UTF-8 and UCS-4; `SortList()` V54.2 |

The graphics row is the one case where a plain "V54" can be read as "every released 54.x". `LockBitMapTags()`, `UnlockBitMap()`, `RectFillColor()`, `ReadPixelColor()`, `WritePixelColor()`, `ReadPixelArray()`, `WritePixelArray()`, `GetBoardDataTags()` and `GetMonitorDataTags()` have slots 191 to 202 of the 211 slots of graphics.library 54.148, the version on the Final Edition discs of 2014 and the oldest 54.x in any release. The test `LIB_IS_AT_LEAST(GfxBase, 54, 148)` therefore covers them on every machine, also on a Sam460, Pegasos II or Classic that never got an update. The slots were counted in the file; the calls themselves were run here only on 54.226 and later. The overlay windows (`PIP_OpenTags()`) begin at slot 212 and need 54.212, which means FE Update 1.[^gfx54]

With FE Update 1 on an X5000 a program can use everything up to exec V53.89 and dos V53.158. That excludes the exec and dos functions of the V54 rows, `SortList()`, and the iconification of Intuition. FE Update 2 has slots for all functions of the exec, dos and utility rows except `SetTaskAffinity()` and `SubLock()`, FE Update 3 has them all; the iconification needs FE Update 3 too, by its version.[^milestones]

A slot in the interface is not proof of a function. In dos 53.158 nearly all dos functions of the V54 row have a slot that points to a function that raises an alert, so check the version first. [Interface Catalog](../15_references/interface_catalog.md) lists them, with the state in the two later updates. The versions that FE Update 1 has on other machines were not checked here; test the revision for functions that arrived late in V53.

### Versions an Application Depends On

An application rarely asks for exec or dos. What decides whether it starts is the C library and the GUI classes. These are the versions in each package; a dot means that the package has no newer file:[^appversions]

| Module | Final Edition discs of 2014 | FE Update 1 | FE Update 2 with Hotfix | FE Update 3 |
|---|---|---|---|---|
| newlib.library | 53.30 | · (the X5000 disc of 2016 has 53.36) | 53.62 | 53.87 |
| intuition.library | 54.10 | 54.26 | 54.28 | 54.33 |
| window.class | 54.1 | 54.7 | 54.14 | 54.16 |
| layout.gadget | 54.2 | · | 54.8 | 54.10 |
| application.library | 53.12 (since Update 3) | · | 53.30 | · |

So a program that promises "AmigaOS 4.1 Final Edition" without updates may require newlib 53.30, window.class 54.1 and layout.gadget 54.2 and nothing newer; `menuclass` is in intuition from V54, so it is there. A program that requires newlib 53.36 runs on an X5000 with its original disc, but not on a Sam460 with FE Update 1. The other classes are in the [Release Matrix](../16_updates/release_matrix.md#graphics-and-gui); how a program records the newlib version it needs is in [C Runtimes](../12_toolchain/c_runtimes.md#a-version-for-every-function).

### Versions for Games and Media Programs

The libraries for 3D, sound and game input have their own numbering and their own carriers. Two of them are in no AmigaOS release at all:[^media]

| Library | Version by release | What to rely on | Details |
|---|---|---|---|
| Warp3D.library | 53.22 on the Final Edition discs, 53.27 with FE Update 1; no newer file in FE Updates 2 and 3 | API level V5 (vertex arrays, multitexturing) in all of these; only for cards with a Warp3D driver | [Warp3D](../07_3d/warp3d.md) |
| minigl.library | 2.5 on the Final Edition discs for the Sam460 and the Classic, 2.21 on the X5000 disc and with FE Update 1, 2.24 with FE Update 2 | the version string in `GL_VENDOR` only from 2.24; before, read `lib_Version` and `lib_Revision` | [MiniGL](../07_3d/minigl.md) |
| Warp3D Nova, ogles2.library | in no AmigaOS release; part of Enhancer Software (third party) | open the library and test its version, never the release of AmigaOS | [Enhancer Software](../16_updates/enhancer_software.md#what-a-program-may-assume-without-the-package), [Warp3D Nova](../07_3d/warp3d_nova.md) |
| ahi.device | 6.6 of 2005 on every disc; no update contains the file | the same API everywhere; what differs is the sound driver of the machine | [AHI Audio](../09_devices/ahi_audio.md), [Drivers and Network History](../16_updates/drivers_network_history.md) |
| AmigaInput.library | 53.3 on the Final Edition discs, 53.4 with FE Update 2 | API version 1 in `AIN_CreateContext()` | [AmigaInput](../09_devices/amigainput.md) |
| graphics.library | 54.148, 54.226, 54.248, 54.256 | `CompositeTags()` V53; the true-color calls from 54.148, see above | [Graphics Stack](../06_graphics/graphics_stack.md) |

## SDK Versions

The number of an SDK is not the number of the system on which its programs run, and it can be far ahead. SDK 54.25 documents an exec function of V54.48 and a dos.library newer than any 53.x; a program built with it compiles without a warning and fails on FE Update 1.

| SDK | Date | Belongs to |
|---|---|---|
| on the CD, V50 headers | May 2004 | Developer Pre-release |
| 51.15 | 5 August 2005 | Update 3 of 4.0 |
| 51.22 | 10 April 2006 | Update 4 of 4.0 |
| 53.13 | 26 January 2009 | 4.1 |
| 53.15 | 21 August 2009 | 4.1; alignment fixes for the 440EP |
| 53.20 | 3 March 2010 (file date) | |
| 53.24 | 12 October 2013 (version file: 11.10.2013) | last SDK before the Final Edition |
| 53.30 | 6 September 2015 (file date; version file: 5.9.2015). The SDK was announced on 30 August; its first download was probably 53.29 of 10.8.2015 | Final Edition; see [What SDK 53.30 Changed](../12_toolchain/sdk_layout.md#what-sdk-5330-changed) |
| 53.34 | 25 December 2021 (file date; version file: 15.12.2021) | includes SDK parts of FE Updates 1 and 2, execsg SDK 54.26, dos SDK 54.117 |
| 54.16 | 4 October 2022 (file date; version file: 22.8.2022) | execsg SDK 54.31, dos SDK 54.120 |
| 54.17 | 1 October 2025 (version file written by the installer) | the SDK files inside the FE Update 3 archive, installed over an SDK 54.16 or newer if the user asks for it. Not a separate download; its headers were not compared with 54.25 here |
| 54.25 | 14 June 2026 (announcement; file date 13 June, version file 12.6.2026) | the full SDK for FE Update 3: `execsg_sdk 54.32 (26.10.2023)`, `dos_sdk 54.136 (24.9.2025)` |

The parts of an SDK have versions of their own, as the last rows show.[^sdk]

<img src="assets/kernel_and_sdk_calendar.svg" width="1000" alt="Time axis from 2004 to 2026 with two lanes. Upper lane, the kernel of each release: exec 51.17 in 2004, 51.32, 52.15, 53.16, 53.34, 53.70 in 2014, 53.89 in 2016, 54.30 in 2021 and 54.57 in 2025. Lower lane, the SDKs: 51.15 in 2005 to 54.25 in June 2026, which documents an exec function of V54.48">

*The two lanes do not move together. Between FE Update 1 of 2016 and FE Update 2 of 2020 the table has no kernel, and the SDKs of 2021 and later describe an exec that a system with FE Update 1 does not have. Kernel versions are those of the [table above](#kernel-and-system-libraries-by-release), dates those of [Releases and version.library](#releases-and-versionlibrary).*

## Features by Release

| Release | Arrived, according to the announcement |
|---|---|
| 4.0 Update 1 | AltiVec support in the kernel, PowerPC versions of Picasso96 and MUI, USB input |
| 4.0 Update 4 | Petunia JIT, new Intuition with draggable screens |
| July 2007 | mutexes, guard pages, pthreads, shared objects, Python 2.5.1 |
| 4.1 | paging, compositing, Cairo, 64-bit DOS, notification of DOS objects |
| 4.1 Update 1 | notification windows, `AppDir:`, `URLopen`, DDC |
| 4.1 Update 3 | USB 2.0, I2C on Sam boards |
| 4.1 Update 5 | DMA copies on 440EP and 460EX, MIDI through camd.library |
| 4.1 Update 6 | AmiUpdate |
| Final Edition | extended memory, unified graphics.library, new console, `menuclass`, btree, diskio and z libraries |
| Final Edition Update 2 | appdir-handler, ssh2-handler, `SataControl`, DiskDoctor |
| Final Edition Update 3 | Roadshow 1.15, isochronous USB transfers, 4K monitor detection |

The list comes from press texts. It names what was announced, and an announced component may differ between machines.[^features]

## Asking at Run Time

This program prints the version of exec, tests for two newer functions, and asks version.library for the name of the release:

```c
#include <exec/libraries.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <proto/version.h>

#include <stdio.h>

static void show(CONST_STRPTR what, BOOL there)
{
    printf("%-26s %s\n", what, there ? "yes" : "no");
}

int main(void)
{
    struct Library *exec = (struct Library *)SysBase;
    struct Library *base = IExec->OpenLibrary("version.library", 53);

    printf("exec %u.%u\n", exec->lib_Version, exec->lib_Revision);
    show("GetSystemInfo (54.27)",   LIB_IS_AT_LEAST(exec, 54, 27));
    show("SetTaskAffinity (54.48)", LIB_IS_AT_LEAST(exec, 54, 48));

    if (base == NULL)
    {
        printf("version.library 53 not available\n");
        return RETURN_WARN;
    }
    if (!LIB_IS_AT_LEAST(base, 53, 3))      /* GetReleaseString() is V53.3 */
    {
        printf("version.library %u.%u\n", base->lib_Version, base->lib_Revision);
        IExec->CloseLibrary(base);
        return RETURN_OK;
    }

    struct VersionIFace *iversion = (struct VersionIFace *)
        IExec->GetInterface(base, "main", 1, NULL);
    if (iversion != NULL)
    {
        printf("version.library %u.%u: %s\n", base->lib_Version,
               base->lib_Revision, iversion->GetReleaseString());
        IExec->DropInterface((struct Interface *)iversion);
    }
    IExec->CloseLibrary(base);
    return RETURN_OK;
}
```

On FE Update 1 it prints:

```text
exec 53.89
GetSystemInfo (54.27)      no
SetTaskAffinity (54.48)    no
version.library 53.15: Release 4.1 - Final Edition Update 1
```

The example tests the revision although it asked for version 53 of version.library, and this is no excess of caution. `OpenLibrary()` compares only the major version; `OpenLibrary("dos.library", 54)` cannot express "54.65". So open with the major version and test the revision with `LIB_IS_AT_LEAST` from `exec/libraries.h`. `GetReleaseString()` itself exists only from V53.3 and its localized twin from V53.4, so the original 4.1 (53.1) and Update 1 (53.2) lack it.[^runtime]

Do not write the comparison by hand. `lib_Version >= 54 && lib_Revision >= 27` looks right and rejects version 55.1.

A failed open is normal for a new library. Say which version is needed, and continue without the feature if you can. The release string belongs in an "About" window or a bug report, not in an `if`.

## What Is Not Known

- The versions in the first edition of 4.1, its Update 1 and the 4.0 update of July 2007. No files were available.
- Whether version.library 53.3 was ever published on a disc. Update 2 for machines other than Classic was not available.

## References

- SDK 54.25: `version.doc/-Releases-`, `exec.doc`, `dos.doc`, `graphics.doc`, `utility.doc`, `layers.doc`, `intuition.doc`, `Picasso96API.doc`, `exec/libraries.h`, version files of the SDK
- [wiki.amigaos.net: AmigaOS Versions](https://wiki.amigaos.net/wiki/AmigaOS_Versions), [Release Notes of the SDK](https://wiki.amigaos.net/wiki/SDK_Release_Notes)
- Hyperion Entertainment: [news](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x), [downloads of the SDK](https://www.hyperion-entertainment.com/index.php/downloads?view=files&parent=30)
- [exec.pl: version changes of the 4.0 Pre-release](https://amigaos.exec.pl/os4preupd-historia.html) (Polish)

## See Also

- [Release Matrix](../16_updates/release_matrix.md): 50 modules through all releases
- [History of AmigaOS 4](history.md)
- [Interface Catalog](../15_references/interface_catalog.md): functions of the SDK that a 53.x system lacks
- [Module Versions](../15_references/module_versions.md)
- [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md): how `GetInterface()` treats versions

[^four]: Read by a program on the emulated X5000 with FE Update 1. Its `S:Startup-Sequence` runs `Version` and copies the two results to `ENV:`.
[^releases]: First three columns: `version.doc/-Releases-`. Last column: published dates, with links in [History](history.md). Row of FE Update 3: read from the library file and from a running system. Dates of the editions for the Pegasos II and Sam460ex: [amigaos.net](https://www.amigaos.net/content/10/history-amigaos). Classic disc and the two dates of 53.15: read from the files. Number of the hotfix package: [Hyperion's announcement](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x).
[^modules]: From 4.0 for Classic on, the versions were read from the files of discs and archives, or in a running emulated system; for these the archives contain the same versions. Before that: [Hyperion on Update 2 of 2004](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/81-new-amigaos-update-available) and the fan site [exec.pl](https://amigaos.exec.pl/os4preupd-historia.html). The two agree on the values that both give, exec 51.20 and dos 51.24.
[^v177]: `Picasso96API.doc`. Our conclusion rests on the release notes in SDK 53.30, which speak of graphics.library 54.205 in an entry of 31 July 2015.
[^marks]: V50 to V53: [wiki.amigaos.net](https://wiki.amigaos.net/wiki/AmigaOS_Versions). V54: our reading of the modules in FE Update 1. `SortList()`: looked for in the running system.
[^milestones]: The table comes from the autodocs of SDK 54.25, the statements about the updates from the interfaces of the three running systems. The iconification needs intuition V54.31; FE Update 1 has 54.26, FE Update 2 has 54.28, FE Update 3 has 54.33.
[^gfx54]: Slot numbers counted in `interfaces/graphics.h` of SDK 54.25, with `Obtain()` as slot 1; 211 slots of 54.148 from the length of the function table in the file of the Final Edition discs, see [Graphics and GUI History](../16_updates/graphics_gui_history.md) and [Final Edition and Update 1](../16_updates/final_edition_and_update1.md). A slot can be empty, as dos.library shows; for these graphics slots in 54.148 that was not checked by a call. `PIP_OpenTags()`: V54.212 in `graphics.doc`.
[^appversions]: Version strings of the files in the discs and archives: [Release Matrix](../16_updates/release_matrix.md#modules-by-release).
[^media]: Versions from the files in the discs and archives: [Release Matrix](../16_updates/release_matrix.md#graphics-and-gui) for Warp3D and MiniGL, [Drivers and Network History](../16_updates/drivers_network_history.md) for ahi.device and AmigaInput.library, [MiniGL](../07_3d/minigl.md) for the X5000 disc and `GL_VENDOR`. API levels: [Warp3D](../07_3d/warp3d.md).
[^sdk]: Version files of the SDKs; Hyperion's announcements of [2005](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/73-updated-sdk-available-for-amigaos-40-developer-pre-release), [2006](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/69-amigaos-40-sdk-available-for-download), [January 2009](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/105-new-amigaos-41-sdk-available), [August 2009](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/133-amigaos-41-sdk-available-for-download), [2015](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/163-aos4fe-sdk) and [2026](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x); the [current](https://www.hyperion-entertainment.com/index.php/downloads?view=files&parent=30) and the [older downloads](https://www.hyperion-entertainment.com/index.php/downloads?view=files&parent=31). That 53.29 came first is concluded from the [release notes](https://wiki.amigaos.net/wiki/SDK_Release_Notes).
[^features]: Links to the announcements are in [History](history.md) and at the SDK table.
[^runtime]: `version.doc` and `exec/libraries.h`. The program was run on the emulated X5000.
