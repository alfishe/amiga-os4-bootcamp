[← Home](../README.md) · [Overview](README.md)

# What FE Update 2 Changed — Interfaces, Modules, Processes, Behavior

<!-- type: reference -->

> **Applies to**: AmigaOS 4.1 FE for the AmigaOne X5000: FE Update 1 (exec 53.89, dos 53.158) compared with FE Update 2 and its hotfix (exec 54.30, dos 54.112)

## Overview

FE Update 2 is the second update of AmigaOS 4.1 Final Edition ("FE"; not the 4.1 Update 2 of 2010), published in December 2020 and corrected by a hotfix in January 2021. This article compares two installed systems of the AmigaOne X5000, one with FE Update 1 and one with FE Update 2, from the inside: the functions in the interfaces, the modules, the processes, the kernel and the start scripts. It is for programmers who support both and for users who want to know what an update repaired. The contents of the update package are in the [Release Matrix](../16_updates/release_matrix.md), release dates and version numbers in [Versions](os_versions.md).

## The Result for Programs

exec and dos have new functions, but not all that the SDK declares, and some empty slots no longer raise an alert. **Test the version of the library before each call of a V54 function.**

The last point is easy to overlook. Call `GetContext()` on FE Update 1, and the system raises an alert. Call it on FE Update 2, and it returns 0 without a word. The function was not implemented in either; FE Update 2 only stopped complaining. A program that uses it looks correct and does nothing. The announcement of FE Update 2 mentions no such details; it speaks of "more than 200 updated components" ([History](history.md)).

What to do for each case is under [Advice for Programs](#advice-for-programs).

A call that the compiler accepts can end in five ways, and only the version number tells them apart beforehand:

```mermaid
flowchart TD
    C["Call of a method that SDK 54.25 declares"] --> I{"Is its offset inside the interface<br/>of the installed library?"}
    I -->|"no: SubLock() on dos 54.112"| W["Address taken from the memory<br/>behind the table: wild jump"]
    I -->|"yes"| S{"Does the slot lead<br/>to real code?"}
    S -->|"no, dos 53.158"| A["Alert 0x000C8007"]
    S -->|"no, dos 54.112"| Z["Returns 0 without a message"]
    S -->|"yes"| R{"Is the library as new as<br/>the autodoc demands?"}
    R -->|"yes"| OK["Works"]
    R -->|"no: WaitForChildExit() before 54.120"| H["Runs, but can hang"]
```

*The examples are those of the sections [exec](#exec) and [dos](#dos) below.*

Two installed systems are not two release packages. Both disks had been in use, and what belongs to their configuration rather than to the update is marked below.[^method]

## Interfaces

An interface is a table of function pointers, and each place in it is a *slot* ([Libraries and Interfaces](../03_exec/libraries_and_interfaces.md)). A new function shows up as a longer interface, a removed one as a shorter one. The interfaces that changed size:

| Interface | FE Update 1 | FE Update 2 | Difference |
|---|---|---|---|
| exec `main` | 1060 bytes, 250 slots | 1108, 262 | 12 new slots |
| dos `main` | 1312, 313 | **1296, 309** | 4 slots fewer |
| graphics `main` | 932, 218 | 936, 219 | `SetRastColor` |
| utility `main` | 364, 76 | 372, 78 | `SortList`, `SortMinList` |
| usbsys.device `main` | 324, 66 | 356, 74 | 8 new methods, most for isochronous transfers |
| usbprivate.library `main` | 160, 25 | 168, 27 | not examined |
| newlib `main` | 3700 | 4356 | 53.36 against 53.80. The second file is a stray one that is not part of FE Update 2, see [Kickstart Modules](#kickstart-modules); the size belongs to it, not to the 53.62 of the update |
| pthreads `ptsched` | absent | 108, 12 | new interface |

Sizes include the 60 bytes of `InterfaceData`. icon, workbench, elf, layers, locale, asl, datatypes and commodities have the same sizes in both systems. So has intuition: 234 slots, and none of them changed between "empty" and "used".[^slots]

### exec

| Offset | Method | FE Update 1 | FE Update 2 |
|---|---|---|---|
| 1060, 1064 | `FindResidentTagList`, `FindResidentTags` | absent | work |
| 1068–1096 | `Private30` to `Private37` | absent | present, **empty shells** |
| 1100, 1104 | `GetSystemInfo`, `GetSystemInfoTags` | absent | work |
| 660 | `ReallocVec_UNIMPLEMENTED` | a function | common stub |
| 68, 72, 900, 904, 908 | `Expunge`, `Clone`, three obsolete slots | `NULL` | common stub |

The two public additions replace the reading of private structures. `FindResidentTags(FRT_Name, "ramlib", TAG_DONE)` finds what `FindResident("ramlib")` finds, and with `FRT_Skip` a program can walk through all residents without touching ExecBase. `GetSystemInfoTags()` answers questions about the scheduler: `GSITAG_SchedulerState` is 0 outside and 1 inside `Forbid()`.

`Private30` to `Private37` are the first trace of reader-writer locks in the kernel. The debug messages in the code name them: obtain, release and attempt, for readers and for writers, plus variants with a signal. In 54.30 they do nothing but print their name, and that only at a debug level of 20 or more; the attempts always return 0. The change log presents two of them, for obtaining and attempting a read lock, as new functions and the rest as stubs; in the code all eight are empty. Do not build on them.

The stub in the last two rows consists of `li r3,0; blr`. A call of an empty slot no longer jumps to address 0, which is safer and also hides the error. By this code, a program that calls `ReallocVec` through its private slot now gets `NULL` instead of memory.[^exec]

### dos

| Methods | FE Update 1 (53.158) | FE Update 2 (54.112) |
|---|---|---|
| `StartPart`, `DoPkt64` | stub | work |
| `AsyncIO`, `AsyncIOTags` | stub | work |
| `CheckForChildExit` | stub | work |
| `WaitForChildExit` | stub | real code, but it can miss the end of the child and hang; reliable from 54.120 |
| `DupCmdPathList` | same address as `OBSOLETESeek` | a function of its own |
| `GetContext`, `SetContext`, `GetFinalData`, `SetChildPID` | stub | **stub** |
| `GetCliEpilog`, `SetCliEpilog`, `RelativePath`, `SubLock` | stub | **outside the interface** |

"Work" means that the slot leads to real code; `AsyncIO()` and the child functions were tested in [Inside dos.library](../05_dos/dos_internals.md). The stubs are of the kind of `GetContext()` above: in 53.158 they call `Alert()` with 0x000C8007 ([Interface Catalog](../15_references/interface_catalog.md#slots-that-exist-but-do-nothing)), in 54.112 they return 0.

The last row is worse. The interface became *shorter*, because 53.158 has four more reserved slots at its end than 54.112. No function was lost, but SDK 54.25 gives the place of the last one the name `SubLock()`, where SDK 53.34 and 54.16 still say "Reserved". So your compiler accepts the call, and on FE Update 2 it takes the address from the memory behind the table. In the system that we examined the four words there were 0, and the program would jump to address 0. Nothing guarantees that value.[^dos]

<img src="assets/dos_interface_tail.svg" width="960" alt="Slots at offsets 1280 to 1332 of the dos interface in three columns: the SDK 54.25 header names all of them, dos 53.158 ends at 1312 with alert stubs up to SubLock, dos 54.112 ends at 1296 and leaves GetCliEpilog to SubLock behind its table">

*Read each row from left to right: the name that the compiler accepts, and what a call finds in the two systems. The heavy line is the end of the table.*[^tail]

### A Test at Run Time

The version decides, as given in the autodoc.

```c
#include <stddef.h>
#include <stdio.h>

#include <exec/exec.h>
#include <exec/exectags.h>
#include <interfaces/exec.h>
#include <proto/dos.h>
#include <proto/exec.h>

/* TRUE if library lib is at least version.revision. */
static BOOL at_least(const struct Library *lib, uint16 version, uint16 revision)
{
    return lib->lib_Version > version ||
           (lib->lib_Version == version && lib->lib_Revision >= revision);
}

int main(void)
{
    const struct Library *exec = &((struct ExecBase *)SysBase)->LibNode;
    const struct Library *dos  = IDOS->Data.LibBase;

    printf("exec %u.%u, dos %u.%u\n", exec->lib_Version, exec->lib_Revision,
           dos->lib_Version, dos->lib_Revision);

    if (at_least(exec, 54, 27))
    {
        uint32 outside = 0, inside = 0;

        IExec->GetSystemInfoTags(GSITAG_SchedulerState, &outside, TAG_DONE);
        IExec->Forbid();
        IExec->GetSystemInfoTags(GSITAG_SchedulerState, &inside, TAG_DONE);
        IExec->Permit();
        printf("GetSystemInfo: %lu outside, %lu inside Forbid()\n", outside, inside);
    }
    else
        printf("GetSystemInfo: missing\n");

    printf("WaitForChildExit: %s\n", at_least(dos, 54, 120) ? "usable" : "do not call");
    printf("SubLock: %s\n",          at_least(dos, 54, 132) ? "usable" : "do not call");
    return 0;
}
```

Output on FE Update 1 and then on FE Update 2:

```text
exec 53.89, dos 53.158
GetSystemInfo: missing
WaitForChildExit: do not call
SubLock: do not call
exec 54.30, dos 54.112
GetSystemInfo: 0 outside, 1 inside Forbid()
WaitForChildExit: do not call
SubLock: do not call
```

## Kickstart Modules

Neither the version number nor the file size shows how much a module changed. The file of timer.device shrank from 68,636 to 13,828 bytes between 53.2 and 53.4, which looks like a rewrite. Nearly all of the difference is data that is never loaded; the code went from 10,408 to 9,280 bytes. And sound.datatype went *down* from 54.6 to 53.7, because the two files come from different publishers.

This table therefore lists the modules whose loaded *code* changed, with the size of the executable sections in bytes. "Stated" marks what only the change log says; it was not checked here:

| Module | FE Update 1 | FE Update 2 | Code | What is known |
|---|---|---|---|---|
| kernel | 53.89 | 54.30 | 427,544 → 453,740 | see [Kernel](#kernel) |
| loader | 53.8 | 54.2 | not an ELF file | not examined; stated: size of the MMU table corrected on the X5000 |
| dos.library | 53.158 | 54.112 | 314,352 → 305,664 | new functions; `APPDIR:` moved out |
| elf.library | 53.27 | 53.30 | 38,444 → 67,112 | contains many trace messages; same interface size; stated: replaces missing FPU instructions while loading, no longer loads a shared object twice |
| graphics.library | 54.226 | 54.248 | 870,368 → 896,632 | `SetRastColor` |
| intuition.library | 54.26 | 54.28 | 672,360 → 667,832 | no new methods; stated: image for closing tabs, border of hidden windows |
| usbsys.device | 53.14 | 53.22 | 70,184 → 86,236 | 8 new methods |
| ramlib | 53.19 | 54.2 | 11,436 → 9,836 | `ramlib.support` at −2 instead of −1 |
| ram-handler | 53.172 | 54.24 | 30,080 → 30,604 | stated: `Inhibit()` works; soft links take less memory; no names with a colon or slash |
| env-handler | 54.5 | 54.18 | 19,796 → 19,188 | starts later, see below |
| con-handler | 53.78 | 53.82 | 55,900 → 56,380 | stated: several commands in one input, separated by line feeds |
| console.device | 53.99 | 53.105 | 136,304 → 137,000 | stated: lock-ups with long lines; last line missing in a saved history |
| timer.device | 53.2 | 53.4 | 10,408 → 9,280 | the file lost data that was never loaded, see above |
| mounter.library | 53.19 | 53.20 | 47,948 → 47,924 | stated: unit numbers for media without partitions |
| nonvolatile.library | 54.2 | 54.7 | 6,152 → 7,100 | stated: reads and writes the U-Boot variables on the SD card |
| ramdrive.device | 52.6 | 54.1 | 7,880 → 8,348 | stated: 64-bit commands |
| gadtools.library | 53.7 | 53.8 | 55,772 → 56,060 | stated: internal change only |
| bootsd.resource | 54.5 | 54.9 | 20,192 → 19,684 | stated: new U-Boot format of the X5000/40; longer delay when reading |
| usbresource.library | 53.14 | 53.22 | 5,356 → 5,980 | |
| hub.usbfd | 53.10 | 53.11 | 17,772 → 16,348 | stated: ports get their power back after an overcurrent |
| PCIGraphics.card | 53.15 | 53.18 | 5,944 → 6,748 | stated: display of the A1222 |
| RadeonHD.chip | 2.22 | 3.7 | 702,764 → 739,824 | from [Enhancer Software](../16_updates/enhancer_software.md), not from FE Update 2; not used by the emulated graphics card |
| xena.resource | 53.2 | 53.3 | 596 → 712 | stated: support for the X5000 |
| sii0680, sii3112, sii3114, sii3512, it8212, lsi53c8xx | 53.20 | 53.22 | small changes | drivers of PCI disk controllers |
| CDFileSystem | 53.4 | 53.8 | 68,872 → 71,168 | stated: buffer overflow with long CD-TEXT |
| massstorage.usbfd | 53.83 | 53.84 | 36,976 → 32,508 | stated: workaround for disks that answer an inquiry wrongly |
| strap | 53.4 | 53.5 | 15,072 → 11,876 | stated: internal change only |
| ohci, uhci, ehci | 53.21, 53.13, 53.24 | 53.22, 53.15, 53.26 | small growth | |
| newlib.library | 53.36 | 53.80 | 424,304 → 546,752 | **not a file of FE Update 2**: dated 6.4.2022, while the archive with the hotfix contains 53.62 of 1.1.2021. Origin not known: no package examined here contains 53.80. By its interface, 164 slots longer than that of 53.36, it is a build on the way to the 53.87 of FE Update 3, which has 168 more than 53.30. Real machines may carry it, since this disk is a copy of one |

What did *not* change matters as much, because a defect in an unchanged file is not repaired. These are FastFileSystem 53.2, SmartFilesystem 1.293 (from Enhancer Software), NGFileSystem 54.34, shell 53.15, petunia.library 53.6, layers.library 54.12, p5020sata.device 54.69, bootmenu 53.12 and keyboard.device 53.12. Except for layers.library, which has no file of its own, the files are identical byte for byte. New is `p50x0sata.device` 54.79, the SATA driver for both X5000 models and the A1222, which replaces p5020sata.device under a new name. **The change is not automatic**: during the installation NotePad opens the Kicklayout, and you replace the line of the old driver by hand. A mistake there can keep the machine from booting, so have a boot medium ready.

Outside the Kickstart, almost every ReAction class has a new version, for example window.class 54.7 → 54.14, layout.gadget 54.2 → 54.8, listbrowser.gadget 53.62 → 53.74, and among the libraries workbench.library 53.53 → 53.62, icon.library 53.16 → 54.6, asl.library 53.49 → 53.54, diskfont.library 53.9 → 53.13. After the update and a restart, run `SYS:System/FixFonts` once to make the font cache again.

An FE Update 2 disk may also carry `RadeonRX.chip`, Warp3D Nova 54.16, ogles2.library 3.3, warp2d.library and the `AK-` datatypes. They are **not a part of the update**, but products of other publishers or dated later.[^modules]

## Residents and Processes

Residents are the modules that the kernel starts by priority at boot ([Resident Modules](../02_boot/resident_modules.md)). The resident list of the FE Update 1 system has 87 entries, that of FE Update 2 has 97. Most of the difference is configuration: PCI disk drivers that one disk has switched on and the other has not. The first four rows come from the update.

| Module | Change | Reason |
|---|---|---|
| `fsldma.resource` 53.4 | new | in the kernel; controls the DMA engines of the SoC |
| `Command and Control Launch` 54.1, priority −30 | new | in the kernel |
| `appdir-handler`, priority −10 | gone from the list | now a file in `L:`, version 54.17 |
| `env-handler` | priority 0 → −111 | starts after `ram-handler` (−110) |
| `SmartFilesystem`, `diskcache.library` | only in FE Update 1 | configuration of the disk |
| PCI disk drivers, `xena.resource`, Permedia and Voodoo chips | only in FE Update 2 | configuration of the disk |
| `RadeonRX.chip` with `RXCardPatch` | only in FE Update 2 | third-party driver |

The new kernel modules and the move of `APPDIR:` out of dos.library are visible in the process list:

| Process | FE Update 1 | FE Update 2 |
|---|---|---|
| `Exec Command and Control` (30), 8 DMA tasks (0) | absent | new |
| `dos_appdir_server` (−120) | present | absent |
| `appdir envarc manager` (−50) | absent | new |
| `ELF Collector` | started by the first Shell | started with dos.library, PID 5 |

`compose.task` may run in one system and not in the other. That is the setting for compositing, not the update: the task comes and goes with a screen that has `SA_Compositing`. The complete list of residents of 53.89 is in [Resident Modules](../02_boot/resident_modules.md), stacks and roles of the processes in [System Processes](../03_exec/system_processes.md#differences-between-update-1-and-update-2).[^lists]

## Kernel

If you hoped that the update cures a machine that freezes, look at the rows about the page layer and the memory lock. Both errors are in both kernels; [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md) describes them. And one defect is new.

| Topic | 53.89 | 54.30 |
|---|---|---|
| Deadlock of the page layer | present | **present** |
| Alert with the memory lock held | present | **present** |
| Illegal instruction or `trap` in a program | works with a trap handler | **new defect**: jump to address 0, [K8](../13_diagnostics/known_defects.md#k8-program-exceptions-jump-to-address-0) |
| P5040 (X5000/40) | reported as the same machine type as P5020 | own type, see [Programming the AmigaOne X5000](../14_driver_development/machine_x5000.md#telling-the-models-apart) |
| Boot option `stacktrace` | absent | present: a debug routine that otherwise prints one instruction pointer prints a whole stack trace |
| Crash output of the debug kernel on the serial port | the crashed task | also lists of ready, waiting and suspended tasks with priority and signals |
| `GetMemoryAttrs()` for an address that is not mapped | returns 0 | returns `MEMATTRF_NOT_MAPPED`, as the change log of the hotfix states |
| Low-memory handlers | called by `AllocVecTagList()` | also by the page layer, see [Memory System Internals](../03_exec/memory_system_internals.md#differences-between-5389-and-5430) |

Under emulation 53.89 hung more often than 54.30 during the boot; the counts are in [Known Defects](../13_diagnostics/known_defects.md#k1-deadlock-in-the-pager). For a real board there are no counts here. A comparison there needs the same disk, the same programs and many cold starts with each kernel.[^kernel]

## Start Scripts

The Startup-Sequence went from 53.11 to 53.12. `SetPatch`, now 53.5 instead of 53.3, is called without `ADDCHIPRAM=2`, and `APPDIR:` is added to the path only if it is mounted. See [From Startup to Workbench](../02_boot/startup_to_workbench.md#changes-from-5311-to-5312).

## Behavior That Changed Without a New Function

| Behavior | FE Update 1 | FE Update 2 |
|---|---|---|
| Opening a `CON:` window while the `ENV:` handler does not run | waits | works |
| `NonBlockingModifyDosEntry()` while a reader holds the list | waited 1.6 s, until the reader ended | returned after about 1 s ([Inside dos.library](../05_dos/dos_internals.md#changing-the-list-without-a-deadlock)) |
| Loading a file without `_start()` | no message in the boot log | `NOTE: No _start() found in file ... installing dummy_start()` |
| Suspending the boot file system, `ramlib` or `input.device` | same effect | same effect ([System Processes](../03_exec/system_processes.md#which-tasks-block-what)) |

These were seen on the emulated X5000, the times included.

## Advice for Programs

| You want | Do |
|---|---|
| to run on both | use only functions up to exec 53.89 and dos 53.158, and check all V54 functions as in the example |
| to use `AsyncIO()` or `CheckForChildExit()` | require dos.library 54.107, and say so in the error message |
| to wait for a child process | a loop with `CheckForChildExit()` and a short `Delay()`; `WaitForChildExit()` only from 54.120, which in a public release means 54.136 of FE Update 3, see [Inside dos.library](../05_dos/dos_internals.md#waitforchildexit-and-checkforchildexit) |
| to use `SubLock()` | require 54.132, which is newer than FE Update 2 |
| to report a bug | name the versions of kernel, dos.library and the module, not "FE Update 2" |

## Unknown or Not Tested

Not examined were the internal changes of intuition.library, most of those of graphics.library, and other machines, for each of which FE Update 2 has another kernel. The exact file lists of the release archives are in the [Release Matrix](../16_updates/release_matrix.md), their contents in [Kernel and DOS History](../16_updates/kernel_dos_history.md) and [Graphics and GUI History](../16_updates/graphics_gui_history.md). The next step is [Final Edition Update 3](../16_updates/update3.md).

## References

- SDK 54.25: `interfaces/exec.h`, `interfaces/dos.h`, `exec/exectags.h`; `exec.doc` (`GetSystemInfo`, `FindResidentTagList`), `dos.doc`
- Change logs of FE Update 2 and its hotfix (`ChangeLog.guide` in the archives)
- Announcement of FE Update 2 and its hotfix: links in [History](history.md)
- x5000-emu, `docs/os4-pager-deadlock.md`

## See Also

- [Versions](os_versions.md)
- [Module Versions](../15_references/module_versions.md)
- [Interface Catalog](../15_references/interface_catalog.md)
- [System Processes](../03_exec/system_processes.md)
- [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md)

[^method]: Both systems ran on the emulated X5000, with a patch of the pager and the alert code in both kernels (x5000-emu, `docs/os4-pager-deadlock.md`). Both kicklayouts are adapted to the machine, so a module that is missing in one resident list may only be commented out there.
[^slots]: All interfaces of all loaded libraries and devices were read from the memory of both systems with a script. Slots were compared by position; slots that share one target address were marked as stubs.
[^exec]: Slots: read from memory as above. `FindResidentTags()` and `GetSystemInfoTags()` were called; `exec.doc/GetSystemInfo` presents the function as the replacement for reading ExecBase directly. The private slots, the stub and the consequence for `ReallocVec` come from the disassembly.
[^dos]: Slots: read from memory. Stubs: disassembly of both versions, and a call of `GetContext()` on 54.112, which returned 0 without a message. `WaitForChildExit()`: `dos.doc`. Names of the reserved slots: `interfaces/dos.h` of the three SDKs.
[^modules]: What is marked as stated: change log of FE Update 2 in the archive of January 2021, chapters Kickstart (with the loader), Devices, Libraries, Console, RAM Disk and USB; the new SATA driver under Devices and Kicklayout, `FixFonts` under Diskfont. The rest: version strings, file sizes and the sizes of the sections that are really loaded, read from the installed files.
[^lists]: Lists in ExecBase of both running systems.
[^kernel]: `GetMemoryAttrs()`: change log of the hotfix, under Exec, for the Sam440, Sam460 and X5000. The rest: disassembly of both kernels. The defect K8 and the crash output were also seen in the running system, the latter with the debug kernel.
[^tail]: Offsets counted in `interfaces/dos.h` of SDK 54.25, which declares 319 slots, 1336 bytes with `InterfaceData`. The states of the slots are those of the table above.
