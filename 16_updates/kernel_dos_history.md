[← Home](../README.md) · [Updates and Releases](README.md)

# Kernel and DOS History — exec, Loader, dos, elf, newlib, Commands, RAM: and ENV:

> **Type**: reference
> **Applies to**: AmigaOS 4.0 for Classic Amigas (2007) to AmigaOS 4.1 Final Edition Update 3 (2025); exec 52.15 to 54.57, dos 52.22 to 54.136

## Overview

This article follows the lower half of the system through all releases: the kernel file with its hardware layer and built-in resources, the loader, dos.library, elf.library, newlib, the Shell commands, and the handlers for `RAM:` and `ENV:`. The first part says what improved, what was fixed and what stayed broken. The second part compares the interface tables slot by slot, so that you can look up from which version a method really works. Versions of all other modules and the public dates are in the [Release Matrix](release_matrix.md); the updates of 2011 and 2012 are described function by function in [From 4.0 to 4.1 Update 6](os40_to_update6.md).

## How to Read the Tables

Three kinds of statement are kept apart:

| Word | Meaning |
|---|---|
| **stated** | the change log or read-me of the release says so. Nobody checked it here |
| **in the code** | the files of two releases were compared `[RE]` |
| **tested** | a program was run in an emulated X5000 `[Live]` |

- "FE" is the Final Edition. "Update 3" is the one of 2011, "FE Update 3" the one of 2025.
- Kernel code was compared in the X5000 files where they exist (53.89, 54.28, 54.30, 54.57). Each machine has its own kernel file, so a statement about X5000 code does not automatically hold for another board.
- Different compilers built these versions. Counts of changed functions therefore say nothing and are not given.
- Not found, therefore missing here: the pre-releases of 4.0, the 4.0 update of July 2007, the first edition of 4.1, and 4.1 Update 1.

## Summary

### What Improved

| Area | Improvement | Since | Evidence |
|---|---|---|---|
| exec | wait for a semaphore and for signals in one call; read task attributes without looking into `struct Task` | 53.89 | in the code |
| exec | `GetSystemInfo()` replaces reading ExecBase; search for residents with tags | 54.28 | tested ([What Update 2 Changed](../00_overview/update2_changes.md#exec)) |
| exec | memory functions check sizes for integer overflow | 54.28 | stated |
| exec | an empty slot returns 0 instead of jumping to address 0 | 54.28 | in the code |
| exec | `CopyMem()` can use the DMA controller of the X5000, **but only after a command switches it on** | 54.57 | in the code and tested, see [below](#dma-in-copymem-is-off-by-default) |
| dos | asynchronous I/O, waiting for child processes, 64-bit packets | 54.107 | tested ([Inside dos.library](../05_dos/dos_internals.md)) |
| dos | process contexts, Shell epilog, relation of two locks, 64-bit number parsing | 54.136 | tested, see [below](#test-in-the-running-system) |
| elf | FPU instructions that a CPU lacks are replaced while a program is loaded | 53.30 | stated; strings of the patcher are in the file |
| elf | `.init_array`, `.fini_array`, `DT_RPATH`; destructors of shared objects run when the last user closes them | 54.5 | stated; section and tag names are in the file |
| newlib | complete wide-character output, complex numbers, newer math library | 53.87 | stated; 161 more slots in the interface |
| `RAM:` | `Inhibit()` works; soft links take only the memory they need | 54.24 | stated |

### What Was Fixed

| Defect | Broken in | Fixed in | Evidence |
|---|---|---|---|
| a failed `MutexAttempt()` leaves task switching off | 54.28 | 54.30 | stated and in the code, see [below](#the-hotfix-checked-in-the-code) |
| releasing a semaphore once too often goes unnoticed | 53.89, 54.28 | 54.30 | stated; in the code |
| `GetMemoryAttrs()` returns 0 for an unmapped page | 53.89, 54.28 (X5000; stated also for the Sam boards) | 54.30 | stated, in the code, and tested with 53.89, 54.30 and 54.57 |
| crashes of the memory allocator on BlizzardPPC | 53.80 to before 54.28 | 54.28 | stated. FE Update 1 has 53.89, so Classic owners had this for four years `[Inferred]` |
| boot stops before the kernel starts, on Pegasos II and AmigaOne | loader 53.6 and later | loader 54.2 | stated: caches were not flushed. The archives contain no loader between 53.5 and 54.2 for these machines |
| programs with shared objects misbehave when they are unloaded | before elf 53.17 | 53.17, 53.18 | stated; the code supports it ([details](os40_to_update6.md#shared-objects-three-fixes-in-three-updates)) |
| `ChangeMode()` on a `NIL:` handle fails without an error code | 53.158, 54.112 | 54.136 | stated and tested |
| `RemTask()` on another process waits for the children of the caller | before 54.112 | 54.112 | stated; the cleanup function did change |
| `ExamineDir()` reports wrong bits for programs built with an early V53 SDK | – | 54.112, again 54.136 | stated twice |
| memory leak in `UnLoadSeg()` | before 54.107 | 54.107, again 54.136 | stated twice. Whether it is one leak or two is not said |
| newlib `getgroups()` writes behind the buffer | before 53.62 | 53.62, listed again for 53.87 | stated twice |

### What Stayed Broken

| Defect | 53.89 | 54.30 | 54.57 | Evidence |
|---|---|---|---|---|
| [K1](../13_diagnostics/known_defects.md#k1-deadlock-in-the-pager): the page layer takes two locks in opposite orders | yes | yes | **yes** | in the code: `PageGet`, `PageMap` and `PageUnmap` differ between 54.30 and 54.57 only in addresses and branch hints |
| [K2](../13_diagnostics/known_defects.md#k2-alert-with-the-memory-lock-held): alert while the memory lock is held | yes | yes | **yes** | in the code: both functions are the same, instruction for instruction |
| [K3](../13_diagnostics/known_defects.md#k3-interrupt-chains-do-not-stop): result 1 does not end an interrupt chain | yes | yes | **yes** | tested in all three |
| [K4](../13_diagnostics/known_defects.md#k4-extended-memory-policies): `Map()` stores to address 12 when a page is missing under a policy other than DELAYED | yes | yes | **yes** | in the code for 54.30 and 54.57; crash seen in 53.89 and 54.57 |
| [K7](../13_diagnostics/known_defects.md#k7-extended-memory-when-no-page-is-left): a page that cannot be allocated is mapped to physical address 0 | yes | yes | **yes** | in the code of all three; page 0 overwritten in a test with 54.57; the same kind of test also hung 53.89 and 54.30, once each |
| [F1](../13_diagnostics/known_defects.md#f1-ram-disk-and-4-gib-offsets): `RAM:` accepts a seek beyond 4 GiB at a wrong position | yes | yes | **yes** | tested; FE Update 3 contains no new ram-handler |

The change log of FE Update 3 says for exec that possible races in kernel subsystems and some memory allocation problems were resolved. It does not say which. **The known causes of a complete freeze, K1, K2 and K7, are not among them.** K1 was compared in the code, and the 54.57 debug kernel hung once in a circle of the same family, between the backend lock and an allocator lock `[Live]`. What the freeze looks like and what a program can do: [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md).

### Regressions and Traps

| Release | What came in | State |
|---|---|---|
| FE Update 2, first archive (kernel 54.28) | the `MutexAttempt()` error above. 53.89 is correct | gone in 54.30. Replace a 54.28 kernel |
| FE Update 2 (kernels 54.28 and 54.30, X5000) | illegal instructions and `trap` jump to address 0, and the trap handler of the task is not called ([K8](../13_diagnostics/known_defects.md#k8-program-exceptions-jump-to-address-0)) | corrected in 54.57 |
| FE Update 3 (kernel 54.57, X5000) | the handler is called, but the way back uses its result as an address, and the task dies ([K9](../13_diagnostics/known_defects.md#k9-return-from-a-trap-handler)) | open |
| dos 54.107 | the common stub returns 0 instead of raising an alert; an unsupported call fails silently | by design, still so in 54.136 |
| dos 54.107 | the interface is four slots shorter than in 53.158 | 54.136 is longer than both, see [below](#why-the-interface-became-shorter) |
| dos 54.107 | `APPDIR:` is no longer part of dos.library but a file in `L:` | a hand-made installation without `L:appdir-handler` loses it `[Inferred]` |
| dos 54.107 with elf 53.30 | `LoadSeg()` shows a requester if ramlib is older than V54 | stated; do not mix modules of two releases |
| kernel 54.48 and later | needs an elf.library that knows the relocation type ADDR24 (54.x) | stated under elf.library; replace both together |

## Interface of exec.library

The slot count includes `Obtain`, `Release`, `Expunge` and `Clone`. The size includes the 60 bytes of `struct InterfaceData`.

| exec | Release | Slots | Size | New at the end |
|---|---|---|---|---|
| 52.15 to 53.70 | 4.0 Classic to FE | 244 | 1036 | nothing in seven years |
| 53.89 | FE Update 1, X5000 disc | 250 | 1060 | `AttemptSemaphoreWithSignal`, `AttemptSemaphoreSharedWithSignal`, `GetTaskAttrs`, `GetTaskAttrsTags`, `OBSOLETEMutexObtainDisable`, `OBSOLETEMutexReleaseEnable` |
| 54.28, 54.30 | FE Update 2, Hotfix | 262 | 1108 | `FindResidentTagList`, `FindResidentTags`, `Private30` to `Private37`, `GetSystemInfo`, `GetSystemInfoTags` |
| 54.57 | FE Update 3 | 268 | 1132 | `Private38` to `Private41`, `SetTaskAffinity`, `SetTaskAffinityTags` |

*Read from the kernel files `[RE]`; names from `interfaces/exec.h` of the SDKs 53.24, 53.34, 54.16 and 54.25 `[SDK]`. SDK 53.30 declares the same 244 slots as 53.24.*

No slot ever moved. A program built for 52.15 finds every method at its old offset.

### Slots Without a Function

| Slots | Versions | What happens |
|---|---|---|
| `AllocAbs`, `ObtainQuickVector`, `OwnerOfMem` | all | empty in every release |
| `Expunge`, `Clone`, three obsolete slots | up to 53.89 | `NULL`: a call jumps to address 0 |
| the same five | from 54.28 | common stub, returns 0 |
| `ReallocVec` | up to 53.89 an empty function of its own, then the common stub | never did anything |
| `Private30` to `Private37` | 54.28 to 54.57 | functions for reader-writer locks. In the debug kernel they print their name at debug level 20; they do nothing else. **FE Update 3 did not fill them** |
| `Private38` to `Private41` | 54.57 | called `ForbidLocal`, `PermitLocal`, `DisableLocal` and `EnableLocal` in the debug kernel. They lead to the ordinary `Forbid()`, `Permit()`, `Disable()` and `Enable()`. If bit 0 (`1<<0`) of the argument is set, the last three only change the nesting counter in ExecBase |
| `SetTaskAffinity` | 54.57 | one instruction, `blr` |

*Code of the X5000 kernels `[RE]`.*

The last three rows look like preparations for more than one core `[Inferred]`. The autodoc says that `SetTaskAffinity()` does nothing on a system with one core `[AutoDoc]` `exec.doc/SetTaskAffinity`, and the released X5000 kernel is such a system. The tool documentation of FE Update 3 describes the commands `coredemo`, `corestat` and `mutextest` for an "X5000 multicore only" kernel; the released kernel does not offer them `[Live]`. The change log mentions none of the new slots.

### utility.library

It lives in the kernel file. Its `main` interface has 64 slots up to exec 53.34, 76 in 53.70 and 53.89 (`Strlen()` and eleven Unicode functions), and 78 from 54.28 on (`SortList()`, `SortMinList()`) `[RE]`.

## Interface of dos.library

| dos | Release | Slots | Size | Slots that got a real function |
|---|---|---|---|---|
| 52.22 | 4.0 Classic | 282 | 1188 | – |
| 53.48 | 4.1 Update 2, Kickstart drawer of the disc | 289 | 1216 | `AddBuffers` (was `NULL`) |
| 53.58 | 4.1 Update 2, installed | 293 | 1232 | `LockTagList`, `LockTags`, `GetPID`, `FlushVolume` |
| 53.76 | Update 3 | 300 | 1260 | `SameFH`, `Serialize`, `NameFromPort`, `DevNameFromPort`, `ObtainConsoleData`, `ObtainConsoleDataTags`, `ReleaseConsoleData`, `PRIVATEDoPkt32` |
| 53.90 | Update 4 | 307 | 1288 | `LockRecord` and `UnLockRecord` with 64-bit offsets, `IsFileSystemPort`, `InhibitPort`, `FormatPort`, `SerializePort`, `FlushVolumePort` |
| 53.112 | Update 5 | 310 | 1300 | none |
| 53.157, 53.158 | FE, FE Update 1 | 313 | 1312 | `FileHandleScan`, `GetFileSystemVectorPort`, `ResolvePath`, `WriteProtectVolumePort` |
| 54.107, 54.112 | FE Update 2, Hotfix | **309** | 1296 | `StartPart`, `DoPkt64`, `AsyncIO`, `AsyncIOTags`, `WaitForChildExit`, `CheckForChildExit`, `DupCmdPathList` |
| 54.136 | FE Update 3 | 319 | 1336 | `GetContext`, `SetContext`, `GetFinalData`, `SetChildPID`, `GetCliEpilog`, `SetCliEpilog`, `RelativePath`, `SubLock`, `HexToLongLong`, `StrToLongLong` |

*Read from the module files `[RE]`. The addresses in the slots of 53.158, 54.112 and 54.136 were also read in running systems `[Live]`.*

Several slots existed one release before they worked. `NameFromPort` and `SameFH` have a slot in 53.58 and code from 53.76 on. The presence of a slot is therefore no test. Ask for the version:

| You call | Require dos.library |
|---|---|
| `LockTags`, `GetPID`, `FlushVolume` | 53.58 |
| `ObtainConsoleDataTags`, `SameFH` | 53.76 |
| `IsFileSystemPort` and the other `…Port` functions | 53.90 |
| `ResolvePath`, `FileHandleScan` | 53.157 |
| `AsyncIO`, `WaitForChildExit`, `DoPkt64` | 54.107 |
| `SubLock`, `RelativePath`, `GetContext`, `SetCliEpilog` | 54.136 |

These are the versions of the releases that were examined. The autodoc gives lower numbers for some functions, for example V54.126 for `SetChildPID()`, V54.132 for `SubLock()` and V54.134 for `HexToLongLong()` and `StrToLongLong()` `[AutoDoc]` `dos.doc`; no public release with these versions was found.

### Why the Interface Became Shorter

53.158 has 313 slots and 54.107 only 309. No function was lost. The last slots of both versions are reserved entries that lead to the stub. The header of SDK 53.30, the one for the Final Edition, declares 306 slots: it knows `WriteProtectVolumePort()` and leaves out the last seven of the library. The headers of SDK 53.34 and 54.16 have exactly 309 slots and call the last ones "Reserved"; the names `GetContext` and `SubLock` appear only in the SDK 54.25 `[SDK interfaces/dos.h]`. So 53.158 had four more spare slots at the end, not an early `SubLock()`.

For a program compiled with SDK 54.25 the result is a trap in three steps:

| Running on | Call of `SubLock()` |
|---|---|
| 53.158 | alert 0x000C8007 from the stub |
| 54.112 | reads an address from memory **behind** the table; undefined |
| 54.136 | works |

A run-time check has to compare both the version and `Data.PositiveSize`. An example is in [What Update 2 Changed](../00_overview/update2_changes.md#a-test-at-run-time).

### Stubs in the Three V53 and V54 Lines

| | 53.158 | 54.112 | 54.136 |
|---|---|---|---|
| Stub behavior | `Alert()` with 0x000C8007 | returns 0 | returns 0 |
| Named methods that are stubs | 14, from `StartPart` to `SubLock` | `GetContext`, `SetContext`, `GetFinalData`, `SetChildPID` | none |
| Named methods outside the table | none | `GetCliEpilog`, `SetCliEpilog`, `RelativePath`, `SubLock`, and the two number functions | none |
| Remaining stubs | reserved slots | reserved slots | `Expunge`, `Clone`, ten reserved slots |

## Other Interfaces

| Module | Slots by version | Remark |
|---|---|---|
| elf `main` | 33 in 52.4 to 53.30, 34 in 54.5 | new: `GetSOHandles`. The autodoc says V53.42, but 53.30 of FE Update 2 does not have it |
| newlib `main` | 885 in 52.38 to 53.19; 910 in 53.30; 917 in 53.62; 1078 in 53.87 | the version that each function needs is recorded in the program, see [C Runtimes](../12_toolchain/c_runtimes.md#a-version-for-every-function) |

*Read from the module files `[RE]`.*

FE Update 3 has three builds of newlib 53.87 in four files: one for the A1222, one for the Sam440 and Sam460, whose two files are identical, and one for all other machines. They share one version number. The older packages have two builds: FE Update 2 and its Hotfix, like Updates 3 and 5, one for the Sam boards and one for the others, the Final Edition discs of 2014 one for the Sam460ex and one for the Pegasos II and Classic `[RE]`. Do not copy the file from one machine to another.

## The Kernel File

### Built-In Resources

`exec`, `utility.library`, `expansion.library` and several resources are residents inside the kernel file. The version of the kernel says little about them:

| Resident | FE Update 1 | FE Update 2 | FE Update 3 | Machines |
|---|---|---|---|---|
| expansion.library | 53.1 (2008) | 53.1 (2008) | 54.1 (26.3.2022) | all |
| acpi.resource | 53.4 | 53.5 | 54.1 | Sam460, Pegasos II, X1000, X5000 |
| openfirmware.resource | 53.2 | 53.2 | 54.1 | Pegasos II, X1000 |
| i2c.resource | 53.2 | 53.3 | 54.1 | X5000 |
| fsldma.resource | – | 53.4 | 54.10 | X5000 |
| pasemi_dma.resource | 53.1, in the kernel | 53.3, a file of its own | not in the archive | X1000 |
| performance monitor | 52.1 | 52.1 | 54.1 | A1, Classic, Pegasos II; **X5000 only from 54.57** |
| Command and Control | – | 54.1 | 54.2 | all |

*Version strings in the kernel files `[RE]`. X5000 values for FE Update 1 come from its disc of 28.11.2016. The Sam boards also use separate modules for I2C and other chips.*

Two rows deserve a warning:

- **`pasemi_dma.resource` moved out of the X1000 kernel.** The change log asks for a new `MODULE` line before graphics.library. Someone who replaces the kernel by hand and keeps the old [kicklayout](../02_boot/kicklayout_and_loader.md) loses DMA in graphics.library `[Inferred]`.
- **The performance monitor of the X5000 is not in the change log.** Kernel 54.30 has no instruction that accesses the counters of the e5500, 54.57 has 28 of them `[RE]`.

### The Hotfix, Checked in the Code

The hotfix of January 2021 states three kernel corrections. In the X5000 kernels 54.28 and 54.30, two functions differ in structure and one constant differs. That matches the list exactly `[RE]`.

**1. `MutexAttempt()`.** The function calls `Forbid()`, looks at the mutex and calls `Permit()`. In 54.28 the path for "somebody else owns it" returns 0 without `Permit()` (0x0105988C). Each failed attempt raises the nesting count of the caller by one. The program goes on and gets its 0, so the error is not visible where it happens. From then on no other task runs until the caller waits, and again after it returns from the wait `[Inferred]`. A program that polls a busy mutex stops the desktop. 53.89 is correct, so this came in with the first archive of FE Update 2.

**2. `ReleaseSemaphore()`.** 53.89 and 54.28 raise the alert AN_SemCorrupt (0x01000008) only if the nest count is negative. One `ReleaseSemaphore()` too many finds the count 0 and passed without a message. 54.30 and 54.57 raise the alert for 0, too. **An old program can therefore show a new alert after the update, and the fault is in the program.**

**3. `GetMemoryAttrs()`.** For an address without a page the helper returned 0; from 54.30 on it returns 0x400, which is `MEMATTRF_NOT_MAPPED`. The error is older than FE Update 2: 53.89 returned 0 for five unmapped addresses, 54.30 and 54.57 returned 0x400 for the same five `[Live]`. In 53.89 the result 0 is therefore ambiguous: it is also the value of `MEMATTRF_SUPER_RW`, a page that only the supervisor may access `[SDK]` `exec/memory.h`. For user code both mean "do not touch". dos.library 54.112 changed its test for readable memory in the same release.

How to see which one you have: `Version exec.library`. 54.28 must be replaced.

### DMA in CopyMem Is Off by Default

The change log of FE Update 3 speaks of "upgraded cache handling and DMA operation". Behind this is a new path in `CopyMem()` and `CopyMemQuick()` of the X5000 kernel 54.57 (0x0100389C) `[RE]`:

```mermaid
flowchart TB
    A["CopyMem()"] --> B{"Switch on?"}
    B -- "no (default)" --> C["CPU copy, count CPU"]
    B -- "yes" --> D{"size >= threshold (default 1024)"}
    D -- "no" --> C
    D -- "yes" --> E{"fsldma.resource present?"}
    E -- "no" --> C
    E -- "yes" --> F["CopyMemDMA()"]
    F -- "TRUE" --> G["count DMA"]
    F -- "FALSE" --> C
```

The switch is a variable that starts as 0. The only code in the kernel that writes it belongs to the command `copymemdma` `[RE]`. The command is sent with `C:eccclient`, a tool of FE Update 2 and 3:

| Command | Effect |
|---|---|
| `eccclient copymemdma` | shows state, counters and threshold |
| `eccclient copymemdma e` | switches DMA on; `d` switches it off; `r` resets the counters |
| `eccclient copymemdma t 65536` | sets the threshold in bytes; without a number back to 1024 |

*FE Update 3 archive, `Documentation/Kernel/Tools/eccclient.readme`; meaning of the letters checked in the code `[RE]`.*

In the emulated X5000 the first command answered `[Live]`:

```text
DMA CopyMem disabled
Copies: DMA=0 CPU=191428
Threshold is set to 1024
```

- **The setting is lost at every reset.** It is a variable in the kernel. To keep it, put the command into `S:User-Startup` `[Inferred]`.
- **The gain was not measured.** The emulator has no DMA controller. The SDK in the same archive has a test program, `Examples/fsldma/copymemdma_test.c`, that measures it on a board.
- **The autodoc calls the DMA copy "blocking"** and names `CopyMemQuick()` as its purpose `[AutoDoc]` `fsldmares.doc/CopyMemDMA`. What happens if a program calls `CopyMem()` between `Disable()` and `Enable()` with the switch on is not documented and was not examined. That is a reason to leave it off on a machine that has to be stable.
- **The Sam boards are different.** Their DMA copy has existed since Update 5, needs no switch and starts above 65,535 bytes ([details](os40_to_update6.md#dma-copy-in-update-5)).
- **graphics.library has its own DMA path** with its own switch ([Graphics and GUI History](graphics_gui_history.md#the-dma-path-of-graphicslibrary-54256)).

### Other Kernel Changes

| Version | Change | Evidence |
|---|---|---|
| 53.22, 53.25, 53.34 | locked memory, DMA copy on the Sam boards, `Obtain()` result | [From 4.0 to 4.1 Update 6](os40_to_update6.md#the-changes-in-detail) |
| 53.89 | extended memory objects repaired; Zorro III and mainboard memory can become system memory with `NORAMPAGER`; the power button of the X1000 works | stated |
| 54.28 | one interrupt layer for X1000, X5000 and A1222 | stated |
| 54.28 | "delayed disable": `Disable()` changes the machine state register only when an interrupt really arrives | stated for the multicore scheduler. Whether the released kernels use it was not examined |
| 54.28 | base addresses of PCI devices on the X5000 corrected; own machine name and time base for the X5000/40 | stated |
| 54.28 | low-memory handlers: crash with memory pools gone, `MEM_TRY_AGAIN` is called more than once | stated |
| 54.57 | messages for modules that return from their init function with `Forbid()` or `Disable()` still active; assertions on the owner and the counter of spinlocks | strings of the debug kernel only; not in the change log |
| 54.57 | the X5000 kernel assumes 4 GB if U-Boot reports a memory size of 0 | string of the debug kernel only; the code was not examined; not in the change log |

There is no A1222 kernel in the archives of FE Update 2 and 3. The change log of FE Update 3 marks its exec entry as not applicable for this machine.

## The Loader

| Version | Release | Files for | Stated changes |
|---|---|---|---|
| 53.5 (27.6.2011) | Update 3; also on the FE discs for the Sam460 and the Pegasos II of 2014 | AmigaOne, Pegasos II, Sam440, Sam460 | – |
| 53.8 (26.4.2016) | FE disc for the X5000 | X5000 | – |
| 54.2 (7.5.2020) | FE Update 2 | also X1000, X5000 | read-only data modules; the device tree of the X5000 goes to the kernel; sections aligned to 4 KB instead of 64 KB; caches flushed before the jump into the kernel; no output on Open Firmware machines |
| 54.3 (25.4.2022) | FE Update 3 | the same | none given |

*Version strings of the files `[RE]`; FE Update 2 archive, ChangeLog.*

Classic Amigas have no loader file. There the command `C:BootLoader` does the work, a 68k program: 52.4 with 4.0, 53.1 with 4.1 Update 2 and the Final Edition, 53.2 (14.6.2016) with FE Update 1 `[RE]`. Mechanism and messages: [Kicklayout and Loader](../02_boot/kicklayout_and_loader.md).

## dos.library

What changed in behavior, not in the interface:

| Version | Change | Evidence |
|---|---|---|
| 53.90 | the obsolete calls and the packets learned to work with vector ports | [in the code](os40_to_update6.md#update-4-made-dos-ready-for-vector-ports) |
| 54.107 | hard links are refused if the target is on another volume | stated |
| 54.107 | stack sizes of commands are kept in a dynamic cache | stated |
| 54.107 | the obsolete calls got new names such as `OBSOLETESeek`; old source needs `dos/obsolete.h` | stated and in the header |
| 54.107 | the interfaces of elf.library and hunk.library are opened before the first Shell starts | stated and in the code |
| 54.112 | the four obsolete calls `Examine()`, `ExamineFH()`, `ExNext()` and `SetFileSize()` go straight to the emulation on a vector-port file system, without a packet that is certain to fail | stated; three new helper functions named `do_fall_forward_…` |
| 54.136 | the entry in the stack size cache lives 120 instead of 300 seconds | stated |
| 54.136 | the requester that asks for a missing volume runs with a larger stack | stated |
| 54.136 | functions that need a process complain if a plain task calls them | stated; the message "called by task" is in the file |
| 54.136 | a process that was just created appears at once in the process list | stated |
| 54.136 | `make` is no longer slowed down by paths on packet-based file systems that are not in the path list of the Shell | stated |

### Test in the Running System

The same program ran under three versions `[Live]`:

| Test | 53.158 | 54.112 | 54.136 |
|---|---|---|---|
| `ChangeFilePosition()` to 4 GiB + 5 in a file of 10 bytes in `RAM:` | succeeds, position 5 | the same | **the same** |
| `ChangeMode()` on `NIL:` | 0, `IoErr()` 0 | 0, `IoErr()` 0 | 0, `IoErr()` **212** (`ERROR_OBJECT_WRONG_TYPE`) |
| `DoPkt64()` with an unknown packet to `RAM:` | stub | 0, `IoErr()` 209 | 0, `IoErr()` 209 |
| `SubLock()` for a drawer and a drawer inside it | alert | not there | −1, `SL_INSIDE` |
| `SubLock()` for the same object twice | alert | not there | −1, `SL_INSIDE` |
| `SubLock()` with exchanged arguments, or with an object on another volume | alert | not there | 1, `SL_OUTSIDE` |
| `RelativePath()` two levels down, two levels up | alert | not there | `b/c`, `//` |
| `SetContext()`, then `GetContext()` | alert | stub, 0 | the value that was set |

*The entries "alert" and "stub" follow from the code of the stub; these calls were not made.*

- The change log says that `DoPkt64()` now returns the old 32-bit result for an unsupported packet, not always 0. The test neither confirms nor refutes this, because the 32-bit result for this packet is 0 as well `[Inferred]`.
- `SubLock()` has **no** result for "the same object". Two equal locks count as inside, as the autodoc says `[AutoDoc]` `dos.doc/SubLock`. Compare with `SameLock()` first if the difference matters.

## elf.library and newlib

| Version | Change | Evidence |
|---|---|---|
| elf 53.17, 53.18 | order of unloading, crash at program exit | [From 4.0 to 4.1 Update 6](os40_to_update6.md#shared-objects-three-fixes-in-three-updates) |
| elf 53.27 | "stability fixes", no detail | stated |
| elf 53.30 | a shared object is not loaded a second time when two paths lead to it | stated |
| elf 53.30 | always looks for `_start()`, also when the program comes from the cache. If there is none, dos.library 54.107 and later prints a note and installs a dummy | search stated; the note is a string of dos.library and was seen in the boot log ([What Update 2 Changed](../00_overview/update2_changes.md#behavior-that-changed-without-a-new-function)) |
| elf 54.5 | up to 20 programs stay in the cache, for 300 seconds | stated |
| elf 54.5 | a copy of the data segment no longer reads the file again; relocation errors in it are reported, not swallowed | stated |
| elf 54.5 | no requester if `pr_WindowPtr` is −1 | stated |
| newlib 53.62 | `clock_gettime()`, `posix_memalign()`, `getaddrinfo()` and others; `readlink()` works for links without a target | stated |
| newlib 53.87 | `clock()` compared times from two different epochs | stated as fixed |
| newlib 53.87 | position after writing with `O_APPEND` and in large files | stated as fixed |
| newlib 53.87 | `setstate()` wrote in front of its buffer | stated as fixed |

**For a developer the start-up change in elf 54.5 matters most.** C++ destructors through `__cxa_atexit()` need newlib 53.87 **and** elf.library 54.2 or later, as the change log says. Programs with only `.ctors` keep working; the library accepts both kinds of table `[RE]` (section names in the file). A program that has only `.init_array` starts on FE Update 2 without running its constructors `[Inferred]`: no such name occurs in elf 53.30. This was not tested.

A missing shared object ended in Guru 0100000F with the older library ([L1](../13_diagnostics/known_defects.md#l1-missing-shared-object)). With elf 54.5 two test programs with a missing object ended with an error message, and the system went on `[Live]`. The change log states the repair; the old library was not run with the same programs.

## Shell Commands

Files in `C:` per package. An update contains only what it replaces:

| | 4.0 | 4.1 U2 | U3 | U4 | U5 | U6 | FE X5000 | FE U1 | FE U2 | FE U3 |
|---|---|---|---|---|---|---|---|---|---|---|
| Files | 118 | 149 | 8 | 9 | 7 | 0 | 163 | 11 | 69 | 45 |

*Counted in the common part of each package `[RE]`; 26 of the 45 files of FE Update 3 belong to the network stack Roadshow, `wget` included.*

| Command | 4.0 | 4.1 U2 | Updates 3 to 5 | FE | FE U2 | FE U3 |
|---|---|---|---|---|---|---|
| `Assign` | 52.3 | 52.3 | – | 53.5 | 54.3 | – |
| `Copy` | 52.2 | 52.4 | 53.6 | 53.6 | 53.13 | – |
| `Delete` | 52.2 | 53.1 | – | 53.2 | 53.4 | – |
| `Dir` | 52.1 | 52.1 | 53.3 | 53.3 | 53.6 | – |
| `Edit` | 52.1 | 52.1 | 53.4 | 53.4 | 53.6 | 53.8 |
| `Info` | 52.1 | 53.1 | 53.3 | 53.4 | 53.15 | 53.18 |
| `List` | 52.1 | 53.1 | 53.5 | 53.10 | 53.14 | 53.19 |
| `MakeLink` | 52.1 | 52.1 | 53.2 | 53.3 | – | – |
| `Mount` | 52.5 | 52.5 | – | 52.5 | 53.4 | 53.6 |
| `SetPatch` | 52.5 | 53.1 | – | 53.3 | 53.5 | 53.6 |
| `Type` | 52.1 | 52.2 | – | 53.1 | 54.2 | – |
| `Version` | 52.2 | 53.4 | 53.5 | 53.5; X5000 and FE U1: 53.7 | 53.11 | 53.12 |
| `shell.kmod` | 52.5 | 53.7 | 53.9, 53.12 | 53.15 | – | – |

*Version strings `[RE]`. "–" means: not in the package, the older file stays.*

- **New commands,** compared with the older packages `[RE]`. Final Edition: `ForEach`, `NVGetVar` and the NTFS tools (`mkntfs`, `ntfsck` and others); on the X5000 disc also `LhA`, `SATAControl`, `ngfcheck` and the fontconfig tools (`fc-scan` and others). FE Update 2: `Append`, `DiskDoctor`, `eccclient`, `timestat`, `lzmadec`, `xzdec`. FE Update 3: `Mirror`, which copies a drawer or a partition and creates the links again at the destination, plus `Online`, `Offline`, `wget` and others from Roadshow.
- **Behavior that can break a script.** `Info` of FE Update 2 requires the full name of a device or volume with its colon (stated).
- **Longer names.** Many commands of FE Update 2 were only changed to accept long names and paths (stated for `FileSize`, `ForEach`, `Group` and others).
- **`ForEach` 53.4 of FE Update 2 still crashes** in a counted loop without `STEP`: it reads the number through a NULL pointer. `STEP 1` avoids it `[RE]` `[Live]` ([F2](../13_diagnostics/known_defects.md#f2-foreach)).
- **`Edit` cut lines at 120 characters,** whatever `WIDTH` said, up to 53.6. Files edited with it can have lost text. Stated as fixed in 53.8.
- **`AddDataTypes`** could cause random crashes in *other* programs, MultiView for example. Stated as fixed in FE Update 3, together with memory corruption in datatypes.library.
- **The Shell itself is unchanged since 2013.** Language and limits: [Shell and Scripts](../05_dos/shell_and_scripts.md).

### Change Log and Files Do Not Agree

Read the version from the file, not from the change log. In FE Update 3:

| Module | Change log | File |
|---|---|---|
| elf.library | 54.4 | 54.5 |
| `AddDataTypes` | 54.5 | 54.4 |
| `Date` | 53.12 | 53.11 |
| `IPrefs` | 53.33 | no such file in the archive |
| ContextMenus | 53.29 | 54.29 |

*FE Update 3 archive of 17.10.2025: ChangeLog against version strings `[RE]`.*

Whether the fixes named for the higher numbers of `AddDataTypes` and `Date` are in the files is not known.

## RAM:, ENV: and APPDIR:

| Handler | Versions | Remarks |
|---|---|---|
| ram-handler | 52.2, 53.2, 53.3 (Update 3), 53.171 (FE), 53.172 (FE Update 1), 54.24 (FE Update 2) | not in FE Update 3 |
| env-handler | 52.2 up to Update 6, 54.5 (FE), 54.18 (FE Update 2) | a file system of its own type `ENV\1` since 54.18 (stated) |
| appdir-handler | inside dos.library up to 53.158; `L:appdir-handler` 54.17 from FE Update 2 on | offers `APPDIR:` as a virtual disk of soft links |

*Version strings `[RE]`.*

ram-handler 54.24 is the largest change of the RAM disk since 4.0. By the change log of FE Update 2:

- An empty file no longer keeps a whole block. Blocks are up to 4 MB large and are rounded to the page size.
- `Inhibit()` works every time, not only sometimes.
- Hard links that would create a loop, and names with a colon or slash, are refused. A program that created such names now gets an error.
- Setting a date, owner or protection always sends a change notification, even if the value stays the same. A program that watches `RAM:` can wake up more often than before.

The seek beyond 4 GiB (F1) was not touched. Do not test 64-bit file code in `RAM:`.

## Which Combination to Run

| You have | Do | Reason |
|---|---|---|
| kernel 54.28 | install the hotfix, or FE Update 3 | `MutexAttempt()` |
| kernel 54.30 and freezes that look like dead input | do not expect a cure from 54.57 | K1 and K2 are in both |
| an A1222 | keep its own kernel | none is in the archives |
| a program that shows the alert 0x01000008 only since the update | look for one `ReleaseSemaphore()` too many | the check became strict |
| a mixture of modules from two releases | complete it: kernel, dos, elf, newlib and ramlib belong together | requester of `LoadSeg()`, relocation type, newlib functions |

## Not Known

- Which races and which memory problems 54.57 fixes. The change log does not name them, and nearly every function differs at least in branch hints, so an automatic comparison of 54.30 with 54.57 does not single out the edits.
- How fast the DMA copy of an X5000 is, and whether it is safe under `Disable()`.
- Whether K1 strikes less often with 54.57. One hang was seen; counts exist for 53.89 and 54.30 only.
- Whether the statements about `MutexAttempt()` and `ReleaseSemaphore()` hold for the 54.28 kernels of other machines. The change log does not limit them.

## References

- ReadMe files of 4.1 Updates 3, 4, 5 and 6; ChangeLog of FE Update 1, FE Update 2 (both archives), its Hotfix and FE Update 3
- Kernel, loader, dos.library, elf.library, newlib.library, handlers and commands from these archives and from the discs of 4.0 Classic, 4.1 with Update 2 and the Final Edition: version strings, interface tables, disassembly `[RE]`
- FE Update 3 archive: `Documentation/Kernel/Tools/eccclient.readme`, `fsldmares.doc` (`CopyMemDMA`), `Examples/fsldma`
- SDK 53.24, 53.30, 53.34, 54.16, 54.25: `interfaces/exec.h`, `interfaces/dos.h`, `interfaces/elf.h`, `interfaces/utility.h`; `exec.doc`, `dos.doc`
- Tests in emulated X5000 systems with exec 53.89 and dos 53.158, exec 54.30 and dos 54.112, exec 54.57 and dos 54.136 `[Live]`. The first two kernels carry a patch of the pager and the alert code; the third was changed only where the emulator lacks hardware
- x5000-emu, `docs/os4-pager-deadlock.md`, `docs/os4-defects.md`

## See Also

- [Release Matrix](release_matrix.md)
- [From 4.0 to 4.1 Update 6](os40_to_update6.md)
- [Graphics and GUI History](graphics_gui_history.md)
- [What Update 2 Changed](../00_overview/update2_changes.md)
- [Known Defects](../13_diagnostics/known_defects.md)
- [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md)
- [Interface Catalog](../15_references/interface_catalog.md)
