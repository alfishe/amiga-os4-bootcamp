[← Home](../README.md) · [Overview](README.md)

# Versions of AmigaOS 4 — Releases, Module Versions, SDKs, and How to Ask

> **Type**: reference
> **Applies to**: AmigaOS 4.0 to 4.1 Final Edition Update 3; SDK 54.25; checked on the emulated X5000 with Final Edition Update 1

## Overview

This article has the tables that connect release names, version.library numbers, kernel versions, SDK versions and the `V5x` marks in autodocs. The source for the first table is the autodoc of version.library, which exists for this purpose. Dates with a story behind them are in [History](history.md); versions of all modules on one system are in [Module Versions](../15_references/module_versions.md).

The rule for programs comes first: **test the version of the library whose function you call, never the name of the release.** Since 2012, single components are updated through AmiUpdate between releases, so two systems with the same release name can have different modules.

## The Four Numbers

| Number | On the reference system | What it tells |
|---|---|---|
| Release string | `Release 4.1 - Final Edition Update 1` | text for people, from `IVersion->GetReleaseString()` |
| Version of version.library | 53.15 | the release, by the table below. The environment variable `Workbench` holds the same value |
| Version of exec.library | 53.89 | the kernel. The environment variable `Kickstart` holds the same value |
| Version of any other module | dos 53.158, graphics 54.226, utility 54.1, … | the only number that decides whether a function exists |

*`[Live]`: a program read all of them. The `Startup-Sequence` runs `Version` and copies its two results to `ENV:` `[Live S:Startup-Sequence]`.*

The major number of a module says when its line was renewed, not in which release it was delivered. One system therefore mixes 53 and 54, and even 4.307 for bsdsocket.library `[Live]`.

## Releases and version.library

| AmigaOS release | version.library | Date in the autodoc | Public release |
|---|---|---|---|
| 4.0 (Developer Pre-release) | 50.2 | 5/2003 | May 2004 (gone gold on 16 April) |
| 4.0 Update 1 | 51.1 | 9/2004 | 10 October 2004 |
| 4.0 Update 4 | 51.4 | 12/2005 | 8 February 2006 |
| 4.0 for Classic ("Update 4 (CyberStormPPC/BlizzardPPC)") | 52.2 | 10/2007 | 30 November 2007 |
| 4.1 | 53.1 | 12/2008 | August or early September 2008 |
| 4.1 Update 1 | 53.2 | 12/2009 | 14 January 2010 |
| 4.1 Update 2 | 53.3; Classic disc: 53.2 `[RE]` | 1/2011 | 30 April 2010 |
| 4.1 Update 3 | 53.7 | 8/2011 | 29 August 2011 |
| 4.1 Update 4 | 53.8 | 9/2011 | 22 December 2011 |
| 4.1 Update 5 | 53.10 | 1/2012 | January 2012 (X1000), 16 August 2012 |
| 4.1 Update 6 | 53.11 | 10/2012 | 30 November 2012 |
| 4.1 Updates 7 and 8 | 53.12, 53.13 | 1/2014, 9/2014 | not released |
| 4.1 Final Edition | 53.14 | 10/2014 | 18 December 2014 |
| Final Edition Update 1 | 53.15 | 5/2016 | 31 December 2016; X5000 pre-release 30 November 2016 |
| Final Edition Update 2 | 53.17 | 12/2020 | 23 December 2020 |
| Final Edition Update 2 with hotfix | 53.18 | 1/2021 | 12 January 2021 |
| Final Edition Update 3 | 53.21 `[RE]` `[Live]`, not listed in the autodoc | file: 28.8.2024 | 18 October 2025 |

*First three columns `[AutoDoc version.doc/-Releases-]`, last column `[Web]`, with links in [History](history.md).*

How to read it:

- The autodoc date is usually earlier than the release. That fits the date of the library file, not of the package `[Inferred]`: the file of the reference system is dated 7 May 2016, seven months before the public release `[RE]`.
- Two rows do not fit this rule: for 4.1 and for 4.1 Update 2 the date is months later than the release. Both dates lie shortly before a later edition for another machine, 4.1 for the Pegasos II on 31 January 2009 and Update 2 for the Sam460ex on 27 January 2011 `[Web]` ([amigaos.net](https://www.amigaos.net/content/10/history-amigaos)). They may belong to those editions `[Inferred]`. The Classic disc with Update 2 of April 2011 has version.library **53.2** of 2.12.2009 `[RE]`, so 53.2 does not prove Update 1. Update 2 for other machines was not available; whether 53.3 was on any disc is not known.
- Updates 2 and 3 of 4.0, the Final Update of December 2006 and the July 2007 Update have no row.
- The table in SDK 54.25 ends before Update 3, although the SDK belongs to that update. The library of Update 3 is 53.21 and answers "Release 4.1 - Final Edition Update 3" `[Live]`. Treat an unknown higher version as "newer", not as an error.

Hyperion also numbers its packages: the Update 2 archive with the hotfix integrated has "version number 53.14" `[Web]` ([announcement of the hotfix](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x)). That is not the version.library number, which 53.14 would make the original Final Edition.

## Kernel and System Libraries by Release

Only values with a source are shown. From 4.0 for Classic on they were read from the files of discs and archives; the releases that were not available are missing.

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
| Final Edition Update 1, X5000 | 53.89 | 53.158 | 54.226 | 54.26 | measured |
| Final Edition Update 2, first archive | 54.28 | 54.107 | 54.248 | 54.28 | release archive |
| Final Edition Update 2 with hotfix, X5000 | 54.30 | 54.112 | 54.248 | 54.28 | measured |
| Final Edition Update 3, X5000 | 54.57 | 54.136 | 54.256 | 54.33 | measured |

*Discs and archives `[RE]`; Update 6 contains none of the four. `[Web]` ([Update 2 of 2004](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/81-new-amigaos-update-available), [exec.pl: version changes](https://amigaos.exec.pl/os4preupd-historia.html), [Hyperion news](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x)); `[AutoDoc Picasso96API.doc]`; `[Live]`. The fan site and Hyperion agree on the two values that both give, exec 51.20 and dos 51.24.*

"Measured" means read from a running guest `[Live]`; the release archives contain the same versions `[RE]`. The full table of modules, with the older releases, is in the [Release Matrix](../16_updates/release_matrix.md).

The autodoc marks the obsolete `p96` functions with "From AmigaOS 4.1 Final Edition (Graphics v54.177)" `[AutoDoc Picasso96API.doc]`. The three discs of 2014 that were examined contain 54.148 `[RE]`, and FE Update 1 has 54.226. So 54.177 is no version of the examined packages. It fits an internal version from the time between: the release notes in SDK 53.30 speak of graphics.library 54.205 in an entry of 31 July 2015 `[SDK]` `[Inferred]`. Test for the version, not for "Final Edition".

The kernel of FE Update 3 is older than the release: 54.57 is dated July 29, 2023, the update October 2025 `[Live]` `[RE]`. What the updates changed for programs is described in [Kernel and DOS History](../16_updates/kernel_dos_history.md).

## What a V Mark Means

Autodocs and headers mark functions and tags with the first version of *their own library* that has them.

| Mark | Release line |
|---|---|
| V50 | 4.0 Developer Pre-release |
| V51 | 4.0 for AmigaOne, from Update 1 |
| V52 | 4.0 with support for Classic Amigas |
| V53 | 4.1 |
| V54 | components renewed for the Final Edition or later; not in the official table |

*V50 to V53 `[Web]` ([wiki.amigaos.net: AmigaOS Versions](https://wiki.amigaos.net/wiki/AmigaOS_Versions)); V54 `[Inferred]` from the modules of the reference system.*

A mark with a revision, such as V53.72, is exact. A mark without one, such as V54, means "some 54.x", and the reference system shows that this is not enough: `SortList()` of utility.library is marked V54.2 and missing in 54.1 `[Live]`.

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
| | V54 | bitmap locking, true-color pixels, board and monitor data; overlay windows V54.212 |
| layers | V53 | window transparency: `ChangeLayerAlpha()` |
| intuition | V50 | most new calls, among them BOOPSI calls as methods |
| | V54 | menus from `menuclass`; built-in iconification V54.31 |
| utility | V51 | `ClearMem()`, `MoveMem()` |
| | V53 | `CreateSplayTree()` V53.2 (the other splay tree functions are marked V50), `Strlen()` V53.4 |
| | V54 | UTF-8 and UCS-4; `SortList()` V54.2 |

*`[AutoDoc]` of the library in SDK 54.25. FE Update 1 lacks the exec and dos functions of the V54 rows and `SortList()` `[Live]`, and with intuition 54.26 also the iconification, which intuition 54.28 of FE Update 2 cannot have either `[Inferred]` from the version. FE Update 3 has slots for all functions of the exec, dos and utility rows; FE Update 2 has them without `SetTaskAffinity()` and `SubLock()` `[Live]`.*

On the X5000 with Final Edition Update 1 a program can therefore use everything up to exec V53.89 and dos V53.158. The versions that Update 1 has on other machines were not checked, so test the revision for functions that arrived late in V53. The dos functions of the V54 row need a check even where the slot exists: in dos 53.158 nearly all of them point to a function that raises an alert. [Interface Catalog](../15_references/interface_catalog.md) lists them, with the state in the two later updates.

## SDK Versions

| SDK | Date | Belongs to |
|---|---|---|
| on the CD, V50 headers | May 2004 | Developer Pre-release |
| 51.15 | 5 August 2005 | Update 3 of 4.0 |
| 51.22 | 10 April 2006 | Update 4 of 4.0 |
| 53.13 | 26 January 2009 | 4.1 |
| 53.15 | 21 August 2009 | 4.1; alignment fixes for the 440EP |
| 53.20 | 3 March 2010 (file date) | |
| 53.24 | 12 October 2013 (version file: 11.10.2013) | last SDK before the Final Edition |
| 53.30 | 6 September 2015 (file date; version file: 5.9.2015). The SDK was announced on 30 August; its first download was probably 53.29 of 10.8.2015 `[Inferred]` from the release notes | Final Edition; see [What SDK 53.30 Changed](../12_toolchain/sdk_layout.md#what-sdk-5330-changed) |
| 53.34 | 25 December 2021 (file date; version file: 15.12.2021) | includes SDK parts of Updates 1 and 2, execsg SDK 54.26, dos SDK 54.117 |
| 54.16 | 4 October 2022 (file date; version file: 22.8.2022) | execsg SDK 54.31, dos SDK 54.120 |
| 54.25 | 14 June 2026 (announcement; file date 13 June, version file 12.6.2026) | Update 3: execsg SDK 54.32, dos SDK 54.136 |

*`[Web]` (Hyperion: [2005](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/73-updated-sdk-available-for-amigaos-40-developer-pre-release), [2006](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/69-amigaos-40-sdk-available-for-download), [January 2009](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/105-new-amigaos-41-sdk-available), [August 2009](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/133-amigaos-41-sdk-available-for-download), [2015](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/163-aos4fe-sdk), [2026](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x), [current](https://www.hyperion-entertainment.com/index.php/downloads?view=files&parent=30) and [older downloads](https://www.hyperion-entertainment.com/index.php/downloads?view=files&parent=31); [SDK Release Notes](https://wiki.amigaos.net/wiki/SDK_Release_Notes))*

The parts of an SDK have versions of their own. SDK 54.25 says `execsg_sdk 54.32 (26.10.2023)` and documents a function of V54.48; `dos_sdk 54.136 (24.9.2025)` describes a library newer than any 53.x `[SDK]`. The number of the SDK is not the number of the system it runs on.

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

*`[Web]`, links in [History](history.md) and in the SDK table.*

These lists come from press texts. They name what was announced, and an announced component may differ between machines.

## Asking at Run Time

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

```text
exec 53.89
GetSystemInfo (54.27)      no
SetTaskAffinity (54.48)    no
version.library 53.15: Release 4.1 - Final Edition Update 1
```

*Output of a run on the reference system `[Live]`.*

Points to note:

- `OpenLibrary()` compares only the major version. `OpenLibrary("dos.library", 54)` cannot express "54.65". Open with the major version and test the revision with `LIB_IS_AT_LEAST` from `exec/libraries.h` `[SDK]`.
- A comparison `lib_Version >= 54 && lib_Revision >= 27` is wrong: it rejects version 55.1.
- A failed open is normal for a new library. Say which version is needed, and continue without the feature if you can.
- `GetReleaseString()` is for an "About" window or a bug report. It exists from V53.3 and its localized twin from V53.4 `[AutoDoc version.doc]`, so the original 4.1 (53.1) and Update 1 (53.2) lack it. This is why the example tests the revision although it asked for version 53.

## What Is Not Known

- The versions in the first edition of 4.1, its Update 1 and the 4.0 update of July 2007. No files were available.
- Whether version.library 53.3 was ever published on a disc.

Within one package of FE Update 1, 2 or 3 the kernels of all machines have the same version `[RE]`; the A1222 has no kernel in these archives.

## References

- SDK 54.25: `version.doc/-Releases-`, `exec.doc`, `dos.doc`, `graphics.doc`, `utility.doc`, `layers.doc`, `intuition.doc`, `Picasso96API.doc`, `exec/libraries.h`, version files of the SDK
- [wiki.amigaos.net: AmigaOS Versions](https://wiki.amigaos.net/wiki/AmigaOS_Versions), [SDK Release Notes](https://wiki.amigaos.net/wiki/SDK_Release_Notes)
- Hyperion Entertainment: [news](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x), [SDK downloads](https://www.hyperion-entertainment.com/index.php/downloads?view=files&parent=30)
- [exec.pl: version changes of the 4.0 Pre-release](https://amigaos.exec.pl/os4preupd-historia.html) (Polish)
- Live: AmigaOS 4.1 FE Update 1 on the emulated X5000

## See Also

- [Release Matrix](../16_updates/release_matrix.md): 50 modules through all releases
- [History of AmigaOS 4](history.md)
- [Interface Catalog](../15_references/interface_catalog.md): functions of the SDK that a 53.x system lacks
- [Module Versions](../15_references/module_versions.md)
- [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md): how `GetInterface()` treats versions
