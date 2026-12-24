[← Home](../README.md) · [Updates and Releases](README.md)

# Final Edition Update 3 — Installation, Compatibility, Module Versions

<!-- type: reference -->

> **Applies to**: AmigaOS 4.1 Final Edition Update 3 (October 2025), compared with FE Update 2 with its hotfix (January 2021)

## Overview

FE Update 3 of October 2025 is the newest update of AmigaOS 4.1 Final Edition examined here, an archive that is installed over FE Update 2 with its hotfix. This article lists every module that it replaces or adds, with the version before and after, what the change log states and what was found in the file, first for the X5000 and then for the other machines. It also says what to check before the installation and which changes can break a program. "4.1 Update 3" of 2011 is another release, see the [Release Matrix](release_matrix.md).

## The Update at a Glance

| Area | Most important change | Details |
|---|---|---|
| Kernel | exec 54.57; DMA in `CopyMem()`, off by default | [Kernel, Loader, DOS](#kernel-loader-dos) |
| DOS and C library | ten more working functions in dos.library, 161 more slots in newlib | [Kernel, Loader, DOS](#kernel-loader-dos) |
| Graphics | copies by DMA on the X5000 and A1222, 4K modes, iconify gadget by a window tag | [Graphics and Windows](#graphics-and-windows) |
| USB | isochronous transfers, better handling of odd devices | [USB](#usb) |
| Network | Roadshow 1.15 with a working `getaddrinfo()`, AmiSSL 5, fixes in four Ethernet drivers | [Network](#network) |

<img src="assets/update3_what_moves.svg" width="1000" alt="Left, eighteen modules of the X5000 that FE Update 3 replaces, with the version before and after and a bar for the number of revisions in between: bsdsocket.library 63, the kernel 27, newlib and console.device 25, dos.library 24; right, the modules that the update does not contain, such as ram-handler 54.24, PCIGraphics.card, ATIRadeon.chip, locale.library and input.device, with the open defects that stay with them">

*The update is deep in the kernel, DOS, the C library, USB and the network, and it does not touch the RAM disk, the graphics card drivers, the input devices or the disk drivers. A defect in the right column is still there after the installation.*[^moves]

The change log is not a reliable list of the contents. It promises an IPrefs that lists the windows which prevent a screen reset, but the archive has only the help text of this version and not the program. And it does not mention that `getaddrinfo()`, for years an empty stub, works after this update. If something behaves differently and the log does not explain it, look at [Changes Missing from the Change Log](#changes-missing-from-the-change-log).

## Before You Install

### Remove Icons from the USB Driver Drawer

`usbsys.device` 53.31 reads every file in `DEVS:USB/fdclasses`. A file with a line of more than about 2050 bytes overflows a buffer, and "USB stack Process" crashes at each start. A third-party icon was enough to do it, where 53.22 had only printed an error message.[^icons]

```sh
List DEVS:USB/fdclasses PAT #?.info
```

Third-party files in this list are candidates. Mechanism: [U1](../13_diagnostics/known_defects.md#u1-long-lines-in-usb-driver-descriptions).

### Dependencies Between the Modules

Take the update as a whole. Kernel 54.57 without elf.library 54.x, graphics.library 54.256 with kernel 54.30, and programs for newlib 53.87 on an older newlib all lose something, from a missing DMA path to a module that cannot be loaded:

```mermaid
flowchart LR
    I["Installer of<br/>FE Update 3"] -->|"required: 53.18 or newer"| V["version.library"]
    G["graphics.library 54.256"] -.->|"feature lost: DMA path<br/>needs exec 54.46 or later"| K["kernel 54.57"]
    K -->|"required: 54.4 or later,<br/>relocation type ADDR24"| E["elf.library"]
    P["C++ program with<br/>__cxa_atexit()"] -->|"required: 54.2 or later"| E
    P -->|"required: 53.87"| N["newlib.library"]
    S["SDK files<br/>of the update"] -->|"required: 54.16 or newer"| D["installed SDK"]
```

*An arrow points to what is needed. "Required" means that the step or the program does not work without it; "feature lost" means that the module works, here by copying with the CPU.*[^levels]

If you go back, go back with all Kickstart modules. The [kicklayout](../02_boot/kicklayout_and_loader.md) can hold both sets as two configurations.

### Steps and Conditions of the Installer

It stops unless FE Update 2 is installed **with** the hotfix. Two other tests work quietly and may leave you with less than you expect.[^installer]

An SDK that is older than 54.16 is not updated, and the box for it does not even appear. Update the SDK first. And MUI probably stays where it is: the script installs MUI 5 only if the installed version is older than 21.210, which is exactly the version in FE Update 2, although the archive has 21.227. To get that, install the MUI drawer by hand.

| Step | Condition | Result |
|---|---|---|
| Check | version.library 53.18 or newer | otherwise it stops: FE Update 2 **with** the hotfix is required |
| Kickstart | machine name reported by the running system | common modules, plus the kernel folder of this machine |
| MUI | `muimaster.library` missing or older than 21.210 | MUI 5 is installed. The comparison is with the version of FE Update 2 |
| SDK | the `SDK:` assign exists, its version file says 54.16 or newer, and the user ticks the box | SDK files; the version file then says 54.17 (01.10.2025) |
| Shared objects | always, at the end | the names `libz.so`, `libz.so.1` and `libz.so.1.2` are deleted and made again as soft links to `libz.so.1.2.13`. The old files `libz.so.1.2.3` and `libz.so.1.2.11` are deleted without a replacement |

### Known Hangs That Remain

The change log mentions possible races, but the known causes of a complete freeze are still in 54.57. The page layer takes two locks in opposite orders ([K1](../13_diagnostics/known_defects.md#k1-deadlock-in-the-pager)), a wrong `FreeVec()` raises an alert while the memory lock is held ([K2](../13_diagnostics/known_defects.md#k2-alert-with-the-memory-lock-held)), and a full `RAM:` disk still destroys the system ([K7](../13_diagnostics/known_defects.md#k7-extended-memory-when-no-page-is-left)).[^hangs] See [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md#what-the-updates-changed).

## Compatibility: Changes That Can Break a Program

### `HexToLong()` Refuses Values Above 32 Bits

`HexToLong("123456789", &v)` used to give 9 and the value 0x23456789: the first digit was lost without a message. dos.library 54.136 returns −1 and the value 0, as the autodoc describes. Leading zeros do not count: "0012345678" works in all versions. A program that ignores the result now works with 0:[^hextolong]

```c
#include <proto/dos.h>

BOOL ParseAddress(CONST_STRPTR text, uint32 *address)
{
    uint32 value = 0;

    if (IDOS->HexToLong(text, &value) < 1)
        return FALSE;               /* no digits, or above 32 bits from 54.136 on */

    *address = value;
    return TRUE;
}
```

### `getaddrinfo()` Needs a Socket Type and a Numeric Port

bsdsocket.library 4.370 is the first version with code behind the name functions. Ported code that passes no hints still fails, and a service name silently becomes port 0:[^sockets]

| Call | Result |
|---|---|
| `getaddrinfo("127.0.0.1", "80", ...)`, `SOCK_STREAM` | right address, port 80 |
| `getaddrinfo("127.0.0.1", "http", ...)`, socket type `SOCK_STREAM` | returns 0 (success), but **port 0** |
| `getaddrinfo("localhost", "nosuchservice", ...)`, `SOCK_STREAM` | returns 0, port 0, although the autodoc has `EAI_SERVICE` and `EAI_NONAME` for this |
| `getaddrinfo()` with any port, number or name, and socket type 0 **or no hints at all** | error −8 (`EAI_SERVICE`). For a number the autodoc says so: it does not tell the socket type |
| the same without a port | 0, one entry for datagrams and one for streams |
| `getservbyname("http", "tcp")` in the same program | port 80, so the service file is there |
| `getnameinfo()`, `gethostbyname_r()` | work |

So always set `ai_socktype` in the hints, and pass the port as a number or fill it in yourself; see [N3](../13_diagnostics/known_defects.md#n3-service-names-in-getaddrinfo).

### timesync.library: `RS_ERRSTR` Returns NULL

The header of the new SDK renames this tag of timesync.library to `RS_ERRSTR_OBSOLETE` and says that it only returns NULL since 53.10. Old source does not compile, and an old program that prints the text without a check would print through a NULL pointer. Use `RS_ERRBUFFER` with `RS_ERRBUFFERSIZE`; the autodoc recommends at least 100 bytes.[^timesync]

### Interface Sizes for Run-Time Tests

| Interface | FE Update 1 | FE Update 2 | FE Update 3 |
|---|---|---|---|
| exec `main` | 1060 | 1108 | 1132 |
| dos `main` | 1312 | 1296 | 1336 |
| elf `main` | 192 | 192 | 196 |
| graphics `main` | 932 | 936 | 936 |
| intuition `main` | 996 | 996 | 996 |
| usbsys `main` | 324 | 356 | 364 |
| z `main` | 232 | 232 | 240 |
| workbench, console, bsdsocket, datatypes `main` | 196, 100, 672, 312 | the same | the same |

These are the values of `Data.PositiveSize` in bytes, including the 60 bytes of `struct InterfaceData`. An equal size does not mean equal content: bsdsocket.library has 672 bytes in all three, and six of its functions work only in the last one.[^sizes]

## Kickstart Modules of the X5000

In the tables, "Before" is the file in the full FE Update 2 archive of January 2021. "New file" means that this archive had no such file; the Final Edition disc may still have an older one. "Stated" paraphrases the change log, and a statement without a remark next to it was not checked.[^versions]

### Kernel, Loader, DOS

DMA in `CopyMem()` is new and off, and must be switched on with a command after each start: [DMA in CopyMem](kernel_dos_history.md#dma-in-copymem-is-off-by-default). The new functions of dos.library are tried out in [Kernel and DOS History](kernel_dos_history.md#the-same-dos-calls-under-three-versions).

| Module | Before | After | Stated | In the files |
|---|---|---|---|---|
| `kernel` (exec) | 54.30 (1.1.2021) | 54.57 (29.7.2023) | better cache handling and DMA; errors in task management, memory allocation, debug interrupts; possible races | six more interface slots; DMA copy that is off by default; driver for the performance counters |
| `loader` | 54.2 (7.5.2020) | 54.3 (25.4.2022) | one entry together with exec, nothing of its own | – |
| `bootimage` | 53.4 | 53.4, same date | the line "pre-release" is gone | the code is identical, only data changed |
| `dos.library` | 54.112 (4.1.2021) | 54.136 (24.9.2025) | new functions; process list, soft links, error codes, memory leak | ten more working functions |
| `elf.library` | 53.30 (27.10.2019) | 54.5 (4.9.2025) | constructors by `.init_array`, `DT_RPATH`, larger cache that keeps files longer, 17 listed fixes | one more function, `GetSOHandles()` |
| `newlib.library`, `SObjs/libc.so` | 53.62 (1.1.2021), 53.61 | 53.87 (7.9.2025) | wide characters, complex numbers, math library of newlib 3.1.0; `clock()`, file positions of large files and with `O_APPEND` corrected | 161 more slots |

### Crash Reports

If your notes on reading crash logs are from FE Update 1, they are out of date: the report now survives a jump to address 0, names the machine, lists the tasks and tells a store from a load. **Most of this came with FE Update 2, not with FE Update 3.** The change log of FE Update 2 names only the task lists, that of FE Update 3 nothing. Section offsets are still wrong. A tool that reads crash logs by fixed line positions will need a change.[^reports]

| Point | 53.89 | 54.30 | 54.57 |
|---|---|---|---|
| Store reported as load | yes: the code tested the wrong bit of the exception register | corrected | right |
| Jump to address 0 | report ends early | "No Disassembly (ISI)", then registers, stack trace, code around LR, task lists | the same |
| Machine model, TLB entries, lists of ready and waiting tasks | no | yes | yes |
| Exception Syndrome Register (ESR), meaning of the MSR bits | yes | yes | yes, at another place in the report |
| Line "Current kernel stack pointer" | no | no | yes, **new** |
| Offset after "section n @" | 4 too small | still wrong: 4 too small, and 0x24 too small in "section 0" | **still wrong**, the same |

How to read a log: [Reading Crash Logs](../13_diagnostics/crash_logs.md).

### Graphics and Windows

Two habits change. The tab of a Shell window is now changed with right Amiga and `<` or `>`, not with Alt-Tab, and the scroll wheel works only while the pointer is over the window. Details and tests: [Graphics and GUI History](graphics_gui_history.md).

| Module | Before | After | Stated | In the files |
|---|---|---|---|---|
| `graphics.library` | 54.248 (23.2.2020) | 54.256 (1.4.2025) | DMA for X5000 and A1222; 4K modes; blit error; modes above 340 MHz are dropped with RadeonHD before 2.23 | a handler task for DMA; needs exec 54.46 |
| `intuition.library` | 54.28 (3.12.2019) | 54.33 (16.5.2025) | `WA_IconifyGadget`, two gadget flags, fallback mode at boot, one crash | the tag and one flag work; [I1](../13_diagnostics/known_defects.md#i1-nested-lockscreen) still crashes input.device |
| `console.device` | 53.105 (25.1.2017) | 53.130 (8.9.2024) | menus, close buttons, 26 listed fixes | – |

### USB

ehci.usbhcd grew most of all modules, because it now carries isochronous transfers. None of this could be tried on hardware. The background is in [Drivers and Network History](drivers_network_history.md#usb).

| Module | Before | After | Stated | In the files |
|---|---|---|---|---|
| `usbsys.device` | 53.22 | 53.31 (6.10.2025) | trace for developers; several products per driver description; better with odd devices | `USBTraceIoHcd()` and `USBTraceIoHcdA()`; variable `VALIDATEIO`; **new crash**, see [above](#remove-icons-from-the-usb-driver-drawer) |
| `usbresource.library` | 53.22 | 53.31 | no change of function | – |
| `ehci.usbhcd` | 53.26 | 53.42 (11.10.2025) | isochronous transfers; error recovery for USB 1 devices; speed | text segment 41,924 → 76,928 bytes; descriptors for isochronous transfers |
| `ohci.usbhcd` | 53.22 | 53.24 (28.12.2023) | trace; faster on the X5000 | more messages about failed control transfers |
| `uhci.usbhcd` | 53.15 | 53.16 (28.12.2023) | the same | – |
| `hub.usbfd` | 53.11 | 53.20 (20.9.2024) | devices with quirks | switches a port off and on again when a device does not answer |
| `hid.usbfd` (`DEVS:USB/FD`) | 53.14 | 53.23 (20.9.2024) | keyboards that report any number of keys; devices with absolute positions count as tablets | crashes if `nonvolatile.library` cannot be opened, see [Regressions](regressions.md#hidusbfd-5323-without-nonvolatilelibrary) |
| `massstorage.usbfd` | 53.84 | 53.86 (14.4.2022) | geometry of large disks; two ports were freed twice | `usbdisk.device` keeps the number 52.6 with a new date |
| `bootkeyboard.usbfd` | new file | 52.9 (10.3.2024) | key remapping as in the HID driver | – |
| `bootmouse.usbfd` | new file | 53.9 (20.9.2024) | more mice | – |

## Classes, Libraries, Preferences

### ReAction Classes

| Class | Before | After | Stated |
|---|---|---|---|
| `window.class` | 54.14 | 54.16 (5.2.2025) | `WINDOW_CopyTitle`; a changed public screen name no longer opens a closed window; a lock on the screen could remain |
| `layout.gadget` | 54.8 | 54.10 | `PAGE_CurrentObject`; crash of `RefreshPageGadget()` with a subclass |
| `listbrowser.gadget` | 53.74 | 53.81 | edit event was sent before the value was stored; hint information without a buffer; Tab ends editing |
| `string.gadget` | 53.22 | 53.24 | text buffer no longer changed for a moment while drawing; cursor width |
| `texteditor.gadget` | 53.28 | 53.32 | limits for undo; replace all |
| `clicktab.gadget` | 53.50 | 53.51 | mixture of tabs with and without close button |
| `checkbox.gadget` | 53.12 | 53.13 | disabled boxes ignore the keyboard (the log of FE Update 2 already says this of 53.12); picture follows the mouse |

If your program works around the early `LBRE_EDIT` by a delay, the workaround should do no harm, but it is no longer needed from 53.81 on.

### Libraries

| Library | Before | After | Stated | In the files |
|---|---|---|---|---|
| `workbench.library` | 53.62 | 53.67 (1.10.2025) | gigabytes in the title bar; ARexx shutdown; sorting by date; default tool gets its own drawer; crashes in `OpenWorkbenchObjectA()` | strings of a system information window and a disk check that the log does not mention, see [history](graphics_gui_history.md#workbench-and-its-libraries) |
| `datatypes.library` | 54.7 | 54.9 (9.10.2025) | memory corruption when opened before `AddDataTypes` ran | – |
| `timesync.library` | 53.8 | 53.11 | `RS_ERRBUFFER` replaces `RS_ERRSTR`; size of a path buffer; volume names that occur twice | – |
| `z.library` | 53.9 | 53.11 | libz 1.2.13 | two more slots |
| `version.library` | 53.18 | 53.21 | marks the release | – |
| `xadmaster.library` | new file | 13.2 (17.12.2016) | spaces in drawer names | the same file as in FE Update 1, whose change log already states this repair |
| `bsdsocket.library` | new file | 4.370 (25.9.2025) | Roadshow 1.15 | six name functions work, see [above](#getaddrinfo-needs-a-socket-type-and-a-numeric-port) |
| `usergroup.library` | new file | 4.30 (11.3.2009) | – | old file |
| `update.library` | new file | 53.21 (11.10.2024) | – | not in the log |
| `amisslmaster.library` | new file | 5.25 (12.10.2025) | AmiSSL 5.24 | with `amissl_v360.library` |
| `Generic_usb.driver` (AmigaInput) | new file | 53.9 (13.3.2024) | crashes when a gamepad is plugged in again; unequal axes | – |
| MUI | 21.210 | 21.227 | "MUI v5 20210831" | not installed over 21.210, see [above](#steps-and-conditions-of-the-installer) |

### Preferences and Tools

| Program | Before | After | Stated |
|---|---|---|---|
| `Prefs/AmigaInput` | 53.13 | 53.14 | crashes with the driver "none" and with missing units |
| `Prefs/Compatibility` | new file | 53.7 | A1222 |
| `Prefs/Font` | new file | 53.7 | preview; failed start without a disk icon |
| `Prefs/ScreenMode` | 53.27 | 53.30 | exact frequencies; crash when the last resolution is deleted |
| `Prefs/Time` | new file | 53.11 | the new timesync tags |
| `Prefs/URL` | 53.21 | 53.22 | Tab key in the list |
| `Prefs/USB`, `C:USBCtrl` | 53.22 | 53.31 | no change of function |
| `Prefs/Workbench` | new file | 53.15 | gigabytes; order by date |
| `Prefs/Updates` | new file | 53.19 | **not in the log** |
| `System/Find` | 53.16 | 53.23 | time arguments; files above 4 GB; device names |
| `System/Help` | 53.11 | 53.16 | localized help; uses `C:More` in a Shell |
| `System/AmiUpdate` | new file | 2.58 | various fixes |
| `Utilities/Installer` | new file | 53.12 | radio buttons depended on a race with Intuition |
| `Utilities/USBInspector` | new file | 53.16 | display while devices come and go |
| `Utilities/UnArc` | new file | 53.11 | rebuild |
| `Utilities/KeyShow` | new file | 53.1 | Shift, Alt or Ctrl stayed pressed after the program ended |
| `ContextMenus` | 54.25 | 54.29 | crash in copy and paste; long paths |
| `BoingBall.blanker` | new file | 53.14 | missing screen mode |

### Shell Commands

| Command | Before | After | Stated |
|---|---|---|---|
| `AddDataTypes` | 53.1 | 54.4 | random crashes in **other** programs such as MultiView |
| `BindDrivers` | new file | 53.3 | works on Classic Amigas again |
| `Date` | 53.7 | 53.11 | the new timesync tags |
| `Edit` | 53.6 | 53.8 | lines were always cut at 120 characters; `WIDTH` now counts and is 1200 by default |
| `Info` | 53.15 | 53.18 | output cut at a zero byte in the DosType |
| `List` | 53.14 | 53.19 | owner of a link's target; display of links |
| `Mirror` | – | 54.33 | new: copies a drawer or partition and creates the links again |
| `Mount` | 53.4 | 53.6 | documentation |
| `SetPatch` | 53.5 | 53.6 | 64-bit arithmetic for the volume size while it waits for validation |
| `Version` | 53.11 | 53.12 | version string at the end of a file; random memory read |

`C:ForEach` is not in the update. Version 53.4 of FE Update 2 stays and still crashes in a counted loop without `STEP` ([F2](../13_diagnostics/known_defects.md#f2-foreach)).

### Network

| Part | Before | After | Note |
|---|---|---|---|
| Roadshow tools in `C:` | not in FE Update 2 | 25 files, for example `AddNetInterface` 4.63 | new: `CheckRoadshowConfig`, `Online`, `Offline`, `SampleNetSpeed`; several files are still those of 2009 and 2010 |
| `wget` | – | 1.14 (25.6.2025) | with SSL |
| `C:OpenSSL` | – | 5.25 | certificates in `DEVS:AmiSSL` |
| `rtl8029.device`, `via-rhine.device` | new file | 53.6, 53.7 | offline and online events |
| `rtl8139.device` | 53.6 | 53.11 | also: receive pointer after an error |
| `rtl8169.device` | 53.6 | 53.9 | also: PCI Express chips 8168, 8111, 8411 |

## Other Machines

All seven kernels carry the same version and date, 29.7.2023. The A1222 gets none. It does get graphics.library 54.256, which asks for exec 54.46 before it uses DMA, and elf.library 54.5; which kernel an A1222 runs is not known here.[^machines]

| Machine | Kernel | Loader | Own files | Difference |
|---|---|---|---|---|
| X5000 | 54.57 | 54.3 | bootimage; 13 backdrop pictures | the only kernel that contains `fsldma.resource` (54.10). The text of the command `copymemdma` is in all seven kernels |
| X1000 | 54.57 | `loader.of` 54.3 | – | `pasemi_dma.resource` is not in the archive, the file of FE Update 2 stays |
| AmigaOne SE, XE, Micro | 54.57 | 54.3 | catalogs | – |
| Pegasos II | 54.57 | `loader.of` 54.3 | – | – |
| Sam440 | 54.57 | 54.3 | own newlib.library | – |
| Sam460 | 54.57 | 54.3 | own newlib.library; `siliconmotion502.chip` 53.12 | graphics chip on the board: PCI bursts, up to 4096 × 2048, monitor data, odd widths |
| Classic | 54.57 | none | `p96Config`; catalogs; description for an Ariadne network card | `BindDrivers` works again (stated) |
| A1222 | **none** | none | own newlib.library | the log marks exec as not applicable. The installer copies the common modules and this newlib |

## Changes Missing from the Change Log

The six name functions of bsdsocket.library are the most useful addition that the log does not mention. Most of the rest serves developers:[^unlisted]

| Module | What is new |
|---|---|
| exec | `SetTaskAffinity()`, `SetTaskAffinityTags()` and four private slots |
| exec | performance counter driver for the e5500: 28 instructions that access the counters, 54.30 has none |
| exec | the command `copymemdma` and the counters behind it |
| exec | one more line in the crash report, see [above](#crash-reports) |
| exec | versions of built-in resources: `fsldma.resource` 53.4 → 54.10, `expansion.library`, `i2c.resource` and `acpi.resource` 54.1 |
| dos | `HexToLongLong()` and `StrToLongLong()`; `HexToLong()` refuses values above 32 bits, see [above](#hextolong-refuses-values-above-32-bits) |
| bsdsocket | six name functions |
| usbsys | variable `VALIDATEIO`, checks the buffer of each request |
| workbench | system information window, disk check |
| `camdmidi.usbfd` | 53.6 → 53.7 (12.8.2021): two functions differ |
| `memstat` | 54.1 → 54.2 (5.7.2021): other column layout |
| `eccclient` | the file calls itself "eccclient" now; before, its version string said "poolstat" |
| `cachestat`, `kdebug`, `poolstat`, `timestat`, `DumpDebugBuffer` | rebuilt with the same version **and** date |
| `update.library`, `Prefs/Updates` | new versions of the update system |
| SDK | `DOSList`, `StackUse` new; `FSTest`, `FSVPTool`, `Scan` and others newer; examples for `fsldma.resource` and AmiSSL |

One change in the start-up code of the X5000 kernel looks odd. The function that switches the second-level cache on now waits in a loop as long as the control register reads back **the same** value that was written; the usual test is the opposite. On a board the loop evidently ends, because the update runs there, so probably some bits read back differently. No consequence is known.[^l2]

## Version Mismatches Between Change Log and Files

`Date` and `AddDataTypes` are the rows to watch: the log promises a newer file than you get, and whether the listed correction is in the older one is not known. All version numbers that are not in this table agree.[^versions]

| Module | Change log | File |
|---|---|---|
| elf.library | 54.4 | 54.5 (4.9.2025) |
| `AddDataTypes` | 54.5 | 54.4 (8.10.2025) |
| `Date` | 53.12 | 53.11 (8.6.2021) |
| `ContextMenus` | 53.29 | 54.29 |
| AmiSSL | 5.24 | 5.25 (12.10.2025) |
| `IPrefs` | 53.33 | **not in the archive**; only its help text |

## Modules That Were Not Updated

These files stay at an older level, and with them their defects:

| File | Stays at | Matters for |
|---|---|---|
| ram-handler | 54.24 | seek beyond 4 GiB ([F1](../13_diagnostics/known_defects.md#f1-ram-disk-and-4-gib-offsets)); hard links in the root of `RAM:` ([F9](../13_diagnostics/known_defects.md#f9-hard-links-in-the-root-of-ram)) |
| `PCIGraphics.card`, `ATIRadeon.chip` | 53.18, 53.29 | G1 to G3 |
| `locale.library` | 54.2 | [I2](../13_diagnostics/known_defects.md#i2-catalogs-in-utf-8), still there with 54.57 |
| `input.device`, `keyboard.device` | 53.6, 53.12 | I1, I4 |
| `Generic_Mouse.driver` | 52.1 | I3 |
| `mounter.library`, `diskio.library`, SATA and IDE drivers, all disk file systems | FE Update 2 level or older | F3, F4 |
| `con-handler` | 53.82 | the new console.device works with the old handler |
| Warp3D, MiniGL | FE Update 1 and 2 level | – |

## Not Known

- Speed and stability of any DMA path: the emulated X5000 has no DMA controller.
- Behavior on a real board. Everything here was observed in an emulator, on a system disk with the files of the update.
- Which races and allocation errors exec 54.57 corrects.
- Whether the many console fixes hold; they were not tested one by one.

## References

- FE Update 3 archive 53.34 (17.10.2025): `ChangeLog.guide` 1.7, `install.py` 53.11, `post-install`, module files
- FE Update 2 full archive of January 2021: module files
- SDK in the same archive: `interfaces/exec.h`, `interfaces/dos.h`, `dos.doc` (`HexToLong`), `bsdsocket.doc` (`getaddrinfo`)

## See Also

- [Release Matrix](release_matrix.md)
- [Kernel and DOS History](kernel_dos_history.md)
- [Graphics and GUI History](graphics_gui_history.md)
- [Drivers and Network History](drivers_network_history.md)
- [Regressions](regressions.md)
- [What FE Update 2 Changed](../00_overview/update2_changes.md)
- [Known Defects](../13_diagnostics/known_defects.md)

[^moves]: Versions from the tables under [Kickstart Modules of the X5000](#kickstart-modules-of-the-x5000), [Libraries](#libraries) and [Network](#network); the right column from [Modules That Were Not Updated](#modules-that-were-not-updated). bsdsocket.library is not in FE Update 2, so its bar starts at the 4.307 of 2012: [Drivers and Network History](drivers_network_history.md#roadshow).
[^icons]: Three starts of the emulated X5000 with the icon, one complete start after it was removed.
[^levels]: Installer, SDK and graphics.library: read in the code. ADDR24 (under elf.library, for kernels from 54.48 on) and `__cxa_atexit()`: stated in the change log. No mixed system was run.
[^installer]: Read from `install.py` 53.11 and the two scripts in the archive; the installer was not run. That MUI stays is concluded from the script.
[^hangs]: K1 and K2 compared in the code of 54.30 and 54.57; a hang of each kind was seen with the 54.57 debug kernel on the emulated X5000, once each. K7 appears when memory runs out while a file in `RAM:` grows.
[^hextolong]: The same calls under dos 53.158, 54.112 and 54.136 on the emulated X5000; `dos.doc/HexToLong`.
[^sockets]: Tried on the emulated X5000 with FE Update 3. For a number without a socket type `bsdsocket.doc/getaddrinfo` announces the error, because a number does not tell the socket type.
[^timesync]: SDK `libraries/timesync.h`; `timesync.doc/RemoteSync`. The change log calls the second tag `RS_ERRBUFFERLEN` under timesync.library and `RS_ERRBUFFERSIZE` under Time and Date; the header has both names for the same tag. The call was not tested; the effect on old programs is our conclusion.
[^sizes]: Read in the running systems on the emulated X5000.
[^versions]: Version strings of the files in both archives, against ChangeLog version 1.7, where each module has an entry under its name: the commands under Shell Commands, the classes under BOOPSI Gadgets, the kernel and the loader under Exec. The log of FE Update 2 was used for checkbox.gadget. Several modules were built with a newer compiler, for example ReAction classes and intuition.library; then almost every function differs, and no numbers of changed functions are given. DOS functions, the two Intuition features and I1 were tried on the emulated X5000.
[^reports]: Debug kernels for the X5000: reports of the running systems, supplemented by the message texts in the files. The corrected bit was read in the code of 54.30.
[^machines]: Folders of the archive. Only X5000 modules were run.
[^unlisted]: Slots of exec in SDK `interfaces/exec.h` and in the running system; the crash report, the dos and the socket functions tried on the emulated X5000; the rest read in the files.
[^l2]: Kernel 54.57 for the X5000, 0x01003ED8. The explanation is our conclusion.
