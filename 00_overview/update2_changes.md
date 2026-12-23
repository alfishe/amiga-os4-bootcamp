[← Home](../README.md) · [Overview](README.md)

# What Update 2 Changed — Interfaces, Modules, Processes, Behavior

> **Type**: reference
> **Applies to**: AmigaOS 4.1 FE for the AmigaOne X5000: Update 1 (exec 53.89, dos 53.158) compared with Update 2 and its hotfix (exec 54.30, dos 54.112). Measured on the emulated machine

## Overview

The announcement of Update 2 speaks of "more than 200 updated components" ([History](history.md)). This article lists what is different inside: interface slots, resident modules, processes, start scripts and measured behavior. It compares two installed systems, not two release packages, so it also says which differences belong to the update and which to the configuration of a disk. Release dates and version numbers are in [Versions](os_versions.md).

For a program the result is short: **exec and dos have new functions, but not all that the SDK declares; and some slots that raised an alert in Update 1 now return 0 in silence.** Test the version of the library before each call of a V54 function.

## How the Comparison Was Made

| What | How |
|---|---|
| Interfaces | all interfaces of all loaded libraries and devices were read from the memory of both guests with a script; slots were compared by position, and slots that share one target address were marked as stubs `[Live]` |
| Code behind a slot | disassembly `[RE]` |
| Modules | version string, file size, and the size of the sections that are really loaded `[RE]` |
| Residents, processes | the lists in ExecBase `[Live]` |

Limits:

- Both disks have been in use. Some modules are newer than Update 2: newlib.library 53.80 is dated 6.4.2022, while the update appeared in December 2020. They are marked "later". What the package itself contains is in the [Release Matrix](../16_updates/release_matrix.md).
- Both kicklayouts are adapted to the machine. A module that is missing in one list may only be commented out there.
- A version number alone is no change. Two examples from the comparison: sound.datatype went from 54.6 **down** to 53.7, because the two files come from different publishers `[RE]`. And timer.device went from 53.2 to 53.4 while its file shrank from 68,636 to 13,828 bytes; the loaded code shrank only from 10,408 to 9,280 bytes, the rest was data that is never loaded `[RE]`.

## Interfaces

Interfaces of the same name in both systems, with a different size `[Live]`:

| Interface | Update 1 | Update 2 | Difference |
|---|---|---|---|
| exec `main` | 1060 bytes, 250 slots | 1108, 262 | 12 new slots |
| dos `main` | 1312, 313 | **1296, 309** | 4 slots fewer |
| graphics `main` | 932, 218 | 936, 219 | `SetRastColor` |
| utility `main` | 364, 76 | 372, 78 | `SortList`, `SortMinList` |
| usbsys.device `main` | 324, 66 | 356, 74 | 8 new methods, most for isochronous transfers |
| usbprivate.library `main` | 160, 25 | 168, 27 | not examined |
| newlib `main` | 3700 | 4356 | later: 53.36 against 53.80 |
| pthreads `ptsched` | absent | 108, 12 | new interface |

Sizes include the 60 bytes of `InterfaceData`. intuition `main` has 234 slots in both versions, and none of them changed between "empty" and "used". icon, workbench, elf, layers, locale, asl, datatypes and commodities have the same sizes in both systems.

### exec

| Offset | Method | Update 1 | Update 2 |
|---|---|---|---|
| 1060, 1064 | `FindResidentTagList`, `FindResidentTags` | absent | work |
| 1068–1096 | `Private30` to `Private37` | absent | present, **empty shells** |
| 1100, 1104 | `GetSystemInfo`, `GetSystemInfoTags` | absent | work |
| 660 | `ReallocVec_UNIMPLEMENTED` | a function | common stub |
| 68, 72, 900, 904, 908 | `Expunge`, `Clone`, three obsolete slots | `NULL` | common stub |

`[Live]` for the slots, `[RE]` for the code.

- **`FindResidentTags(FRT_Name, "ramlib", TAG_DONE)`** returned the same address as `FindResident("ramlib")`. With `FRT_Skip` a program can walk through all residents without reading ExecBase `[Live]`.
- **`GetSystemInfoTags()`** answers questions about the scheduler: `GSITAG_SchedulerState` gave 0 outside and 1 inside `Forbid()` `[Live]`. The autodoc presents the function as the replacement for reading ExecBase directly `[AutoDoc]` `exec.doc/GetSystemInfo`.
- **`Private30` to `Private37`** are the first trace of reader-writer locks in the kernel. The debug messages in the code name them: obtain, release and attempt for readers and for writers, plus variants with a signal. In 54.30 they do nothing but print their name, and that only at a debug level of 20 or more. The attempts always return 0 `[RE]`. Do not build on them.
- **The common stub** consists of `li r3,0; blr`. A call of an empty slot no longer jumps to address 0. That is safer, but it also hides the error: a program that called `ReallocVec` by its private slot gets `NULL` instead of memory `[Inferred]`.

### dos

| Methods | Update 1 (53.158) | Update 2 (54.112) |
|---|---|---|
| `StartPart`, `DoPkt64` | stub | work |
| `AsyncIO`, `AsyncIOTags` | stub | work |
| `CheckForChildExit` | stub | work |
| `WaitForChildExit` | stub | real code, but it can miss the end of the child and hang; reliable from 54.120 `[AutoDoc]` |
| `DupCmdPathList` | same address as `OBSOLETESeek` | a function of its own |
| `GetContext`, `SetContext`, `GetFinalData`, `SetChildPID` | stub | **stub** |
| `GetCliEpilog`, `SetCliEpilog`, `RelativePath`, `SubLock` | stub | **outside the interface** |

`[Live]`. "Work" means that the slot leads to real code. `AsyncIO()` and the child functions were tested in [Inside dos.library](../05_dos/dos_internals.md).

Two traps follow:

1. **The stub is a different one.** In 53.158 the stub calls `Alert()` with 0x000C8007 ([Interface Catalog](../15_references/interface_catalog.md#slots-that-exist-but-do-nothing)). In 54.112 it returns 0 `[RE]`; a call through the slot of `GetContext()` returned 0 without a message `[Live]`. A program that uses such a method looks correct on Update 2 and does nothing.
2. **The interface became shorter.** 53.158 has four more *reserved* slots at the end than 54.112. The headers of SDK 53.34 and 54.16 call the last slots "Reserved"; only SDK 54.25 gives the place of the last one the name `SubLock()` `[SDK]` `interfaces/dos.h`. No function was lost, but a call of `SubLock()` on Update 2 takes the address from memory behind the table. In the examined guest the four words there were 0 `[Live]`, so the program would jump to address 0; nothing guarantees that value. The headers of the SDK 54.25 declare the method, so the compiler does not complain.

### A Test at Run Time

The version decides, as given in the autodoc. The program was run on both systems.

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

Modules whose loaded code changed, without those that only got a new number. "Code" is the sum of the executable sections in bytes `[RE]`:

| Module | Update 1 | Update 2 | Code | What is known |
|---|---|---|---|---|
| kernel | 53.89 | 54.30 | 427,544 → 453,740 | see [Kernel](#kernel) |
| loader | 53.8 | 54.2 | not an ELF file | not examined |
| dos.library | 53.158 | 54.112 | 314,352 → 305,664 | new functions; `APPDIR:` moved out |
| elf.library | 53.27 | 53.30 | 38,444 → 67,112 | contains many trace messages; same interface size |
| graphics.library | 54.226 | 54.248 | 870,368 → 896,632 | `SetRastColor` |
| intuition.library | 54.26 | 54.28 | 672,360 → 667,832 | no new methods |
| usbsys.device | 53.14 | 53.22 | 70,184 → 86,236 | 8 new methods |
| ramlib | 53.19 | 54.2 | 11,436 → 9,836 | `ramlib.support` at −2 instead of −1 |
| ram-handler | 53.172 | 54.24 | 30,080 → 30,604 | |
| env-handler | 54.5 | 54.18 | 19,796 → 19,188 | starts later, see below |
| con-handler | 53.78 | 53.82 | 55,900 → 56,380 | |
| console.device | 53.99 | 53.105 | 136,304 → 137,000 | |
| timer.device | 53.2 | 53.4 | 10,408 → 9,280 | the file lost data that was never loaded, see above |
| mounter.library | 53.19 | 53.20 | 47,948 → 47,924 | |
| nonvolatile.library | 54.2 | 54.7 | 6,152 → 7,100 | |
| ramdrive.device | 52.6 | 54.1 | 7,880 → 8,348 | |
| gadtools.library | 53.7 | 53.8 | 55,772 → 56,060 | |
| bootsd.resource | 54.5 | 54.9 | 20,192 → 19,684 | |
| usbresource.library | 53.14 | 53.22 | 5,356 → 5,980 | |
| hub.usbfd | 53.10 | 53.11 | 17,772 → 16,348 | |
| PCIGraphics.card | 53.15 | 53.18 | 5,944 → 6,748 | |
| RadeonHD.chip | 2.22 | 3.7 | 702,764 → 739,824 | from [Enhancer Software](../16_updates/enhancer_software.md), not from FE Update 2; not used by the emulated graphics card |
| xena.resource | 53.2 | 53.3 | 596 → 712 | |
| sii0680, sii3112, sii3114, sii3512, it8212, lsi53c8xx | 53.20 | 53.22 | small changes | drivers of PCI disk controllers |
| CDFileSystem | 53.4 | 53.8 | 68,872 → 71,168 | |
| massstorage.usbfd | 53.83 | 53.84 | 36,976 → 32,508 | |
| strap | 53.4 | 53.5 | 15,072 → 11,876 | |
| ohci, uhci, ehci | 53.21, 53.13, 53.24 | 53.22, 53.15, 53.26 | small growth | |
| newlib.library | 53.36 | 53.80 | 424,304 → 546,752 | later. The archive of the update with the hotfix contains 53.62 of 1.1.2021 `[RE]` |

**Unchanged** on this machine: FastFileSystem 53.2, SmartFilesystem 1.293 (from Enhancer Software), NGFileSystem 54.34, shell 53.15, petunia.library 53.6, layers.library 54.12, p5020sata.device 54.69, bootmenu 53.12, keyboard.device 53.12 `[RE]`. Except for layers.library, which has no file of its own, the files are identical byte for byte. A defect in one of them is therefore not repaired by the update. New beside the old SATA driver is `p50x0sata.device` 54.79.

Outside the Kickstart, almost every ReAction class has a new version, for example window.class 54.7 → 54.14, layout.gadget 54.2 → 54.8, listbrowser.gadget 53.62 → 53.74, and among the libraries workbench.library 53.53 → 53.62, icon.library 53.16 → 54.6, asl.library 53.49 → 53.54, diskfont.library 53.9 → 53.13 `[RE]`.

**Not a part of the update**, although present on the Update 2 disk: `RadeonRX.chip`, Warp3D Nova 54.16, ogles2.library 3.3, warp2d.library and the `AK-` datatypes. They are products of other publishers or are dated later than the update `[RE]`.

## Residents

The resident list has 87 entries in the Update 1 guest and 97 in the Update 2 guest `[Live]`:

| Module | Change | Reason |
|---|---|---|
| `fsldma.resource` 53.4 | new | in the kernel; controls the DMA engines of the SoC |
| `Command and Control Launch` 54.1, priority −30 | new | in the kernel |
| `appdir-handler`, priority −10 | gone from the list | now a file in `L:`, version 54.17 |
| `env-handler` | priority 0 → −111 | starts after `ram-handler` (−110) |
| `SmartFilesystem`, `diskcache.library` | only in Update 1 | configuration of the disk |
| PCI disk drivers, `xena.resource`, Permedia and Voodoo chips | only in Update 2 | configuration of the disk |
| `RadeonRX.chip` with `RXCardPatch` | only in Update 2 | third-party driver |

The complete list of 53.89 is in [Resident Modules](../02_boot/resident_modules.md).

## Processes

| Process | Update 1 | Update 2 |
|---|---|---|
| `Exec Command and Control` (30), 8 DMA tasks (0) | absent | new |
| `dos_appdir_server` (−120) | present | absent |
| `appdir envarc manager` (−50) | absent | new |
| `ELF Collector` | started by the first Shell | started with dos.library, PID 5 |

`[Live]`. Stacks and roles are in [System Processes](../03_exec/system_processes.md#differences-between-update-1-and-update-2). `compose.task` runs in one of the two guests and not in the other. That is the setting for compositing, not the update: the task comes and goes with a screen that has `SA_Compositing` `[Live]`.

## Kernel

| Topic | 53.89 | 54.30 |
|---|---|---|
| P5040 (X5000/40) | reported as the same machine type as P5020 | own type, see [AmigaOne X5000](../01_hardware/amigaone_x5000.md) `[RE]` |
| Boot option `stacktrace` | absent | present: a debug routine that otherwise prints one instruction pointer prints a whole stack trace `[RE]` |
| Crash output on the serial port | the crashed task | also lists of ready, waiting and suspended tasks with priority and signals `[Live]` debug kernel |
| Low-memory handlers | called by `AllocVecTagList()` | also by the page layer, see [Memory System Internals](../03_exec/memory_system_internals.md#differences-between-5389-and-5430) `[RE]` |
| Deadlock of the page layer | present | **present** `[RE]` |
| Alert with the memory lock held | present | **present** `[RE]` |
| Illegal instruction or `trap` in a program | works with a trap handler | **new defect**: jump to address 0, [K8](../13_diagnostics/known_defects.md#k8-program-exceptions-jump-to-address-0) `[RE]` `[Live]` |

The two rows before the last matter most for a machine that freezes. Both errors are in both kernels, and both are described in [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md). Under emulation 53.89 hung more often than 54.30 during the boot; the counts are in [Known Defects](../13_diagnostics/known_defects.md#k1-deadlock-in-the-pager). For a real board there are no counts here. A comparison there needs the same disk, the same programs and many cold starts with each kernel.

## Start Scripts

The Startup-Sequence went from 53.11 to 53.12. `SetPatch` lost `ADDCHIPRAM=2`, and `APPDIR:` is added to the path only if it is mounted. See [From Startup to Workbench](../02_boot/startup_to_workbench.md#changes-from-5311-to-5312). `SetPatch` itself is 53.5 instead of 53.3.

## Behavior That Changed Without a New Function

| Behavior | Update 1 | Update 2 |
|---|---|---|
| Opening a `CON:` window while the `ENV:` handler does not run | waits | works `[Live]` |
| `NonBlockingModifyDosEntry()` while a reader holds the list | waited 1.6 s, until the reader ended | returned after about 1 s `[Live]` ([Inside dos.library](../05_dos/dos_internals.md#changing-the-list-without-a-deadlock)) |
| Loading a file without `_start()` | no message in the boot log | `NOTE: No _start() found in file ... installing dummy_start()` `[Live]` |
| Suspending the boot file system, `ramlib` or `input.device` | same effect | same effect `[Live]` ([System Processes](../03_exec/system_processes.md#which-tasks-block-what)) |

## Advice for Programs

| You want | Do |
|---|---|
| to run on both | use only functions up to exec 53.89 and dos 53.158, and check all V54 functions as in the example |
| to use `AsyncIO()` or `CheckForChildExit()` | require dos.library 54.107, and say so in the error message |
| to wait for a child process | a loop with `CheckForChildExit()` and a short `Delay()`; `WaitForChildExit()` only from 54.120, see [Inside dos.library](../05_dos/dos_internals.md#waitforchildexit-and-checkforchildexit) |
| to use `SubLock()` | require 54.132, which is newer than Update 2 |
| to report a bug | name the versions of kernel, dos.library and the module, not "Update 2" |

## Unknown or Not Tested

- Internal changes of intuition.library, and most of those of graphics.library.
- Other machines: Update 2 has another kernel for each.

The release archives were examined after this comparison. They give the exact file lists: [Release Matrix](../16_updates/release_matrix.md) for the versions, [Kernel and DOS History](../16_updates/kernel_dos_history.md) and [Graphics and GUI History](../16_updates/graphics_gui_history.md) for the contents. The next step is in [Final Edition Update 3](../16_updates/update3.md).

## References

- Interfaces, residents and process lists of both guests, read through the QEMU monitor; the test programs named above `[Live]`. Both kernels carry a patch of the pager and the alert code (x5000-emu, `docs/os4-pager-deadlock.md`)
- Version strings and section sizes of the installed modules; disassembly of the kernels and of dos.library, both versions `[RE]`
- SDK 54.25: `interfaces/exec.h`, `interfaces/dos.h`, `exec/exectags.h`; `exec.doc` (`GetSystemInfo`, `FindResidentTagList`), `dos.doc`
- Announcement of Update 2 and its hotfix: links in [History](history.md)

## See Also

- [Versions](os_versions.md)
- [Module Versions](../15_references/module_versions.md)
- [Interface Catalog](../15_references/interface_catalog.md)
- [System Processes](../03_exec/system_processes.md)
- [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md)
