[← Home](../README.md) · [Updates and Releases](README.md)

# Kernel and DOS History — Which Version Fixed What

<!-- type: reference -->

> **Applies to**: AmigaOS 4.0 for Classic Amigas (2007) to AmigaOS 4.1 Final Edition Update 3 (2025); exec 52.15 to 54.57, dos 52.22 to 54.136

A program polls a mutex that somebody else holds, gets its 0 each time, and no other task on the machine runs until the program waits for something. That was the first archive of FE Update 2: its `MutexAttempt()` switched multitasking off and, on failure, forgot to switch it on again. A hotfix followed in January 2021, and anybody who still runs kernel 54.28 should replace it today.

This article follows the lower half of the system through all releases: the kernel file, the loader, dos.library, elf.library, newlib, the Shell commands, and the handlers for `RAM:` and `ENV:`. It is meant for two questions. Is the trouble I see known, and gone in a newer version? And from which version may I call this function? The second is harder than it sounds, because dos.library has offered slots a whole release before there was code behind them, and once became shorter with an update.

"FE" is the Final Edition; "Update 3" is the one of 2011, "FE Update 3" the one of 2025. Statements about kernel code refer to the X5000 files where they exist (53.89, 54.28, 54.30, 54.57). Each machine has its own kernel file, so they need not hold for another board. The [Release Matrix](release_matrix.md) has the versions of all other modules and the dates, and [From 4.0 to 4.1 Update 6](os40_to_update6.md) goes through the updates of 2011 and 2012 function by function.

## Which Combination to Run

| You have | Do | Reason |
|---|---|---|
| kernel 54.28 | install the hotfix, or FE Update 3 | `MutexAttempt()` |
| kernel 54.30 and freezes that look like dead input | do not expect a cure from 54.57 | K1 and K2 are in both |
| an A1222 | keep its own kernel | none is in the archives |
| a program that shows the alert 0x01000008 only since the update | look for one `ReleaseSemaphore()` too many | the check became strict |
| a mixture of modules from two releases | complete it: kernel, dos, elf, newlib and ramlib belong together | requester of `LoadSeg()`, relocation type, newlib functions |

The archives of FE Update 2 and 3 contain no A1222 kernel at all, and the change log of FE Update 3 marks its exec entry as not applicable for this machine.

## What Improved

For a programmer, the useful additions came late, and most of them in the two big updates of the Final Edition. Entries marked "log" rest on the change log alone.[^improved]

| Area | Improvement | Since |
|---|---|---|
| exec | wait for a semaphore and for signals in one call; read task attributes without looking into `struct Task` | 53.89 |
| exec | `GetSystemInfo()` replaces reading ExecBase; search for residents with tags ([What Update 2 Changed](../00_overview/update2_changes.md#exec)) | 54.28 |
| exec | memory functions check sizes for integer overflow (log) | 54.28 |
| exec | an empty slot returns 0 instead of jumping to address 0 | 54.28 |
| exec | `CopyMem()` can use the DMA controller of the X5000, **but only after a command switches it on**, see [below](#dma-in-copymem-is-off-by-default) | 54.57 |
| dos | asynchronous I/O, waiting for child processes, 64-bit packets ([Inside dos.library](../05_dos/dos_internals.md)) | 54.107 |
| dos | process contexts, Shell epilog, relation of two locks, 64-bit number parsing, see [below](#the-same-calls-under-three-versions) | 54.136 |
| elf | FPU instructions that a CPU lacks are replaced while a program is loaded (log) | 53.30 |
| elf | `.init_array`, `.fini_array`, `DT_RPATH`; destructors of shared objects run when the last user closes them (log) | 54.5 |
| newlib | complete wide-character output, complex numbers, newer math library (log); 161 more slots in the interface | 53.87 |
| `RAM:` | `Inhibit()` works; soft links take only the memory they need (log) | 54.24 |

## What Was Fixed

Again, "log" means that only the change log says so. Three repairs are listed twice in the change logs, for two versions each, and nothing explains whether the first attempt failed or a second fault was found.[^fixed]

| Defect | Broken in | Fixed in |
|---|---|---|
| a failed `MutexAttempt()` leaves task switching off, see [below](#what-the-hotfix-repaired) | 54.28 | 54.30 |
| releasing a semaphore once too often goes unnoticed | 53.89, 54.28 | 54.30 |
| `GetMemoryAttrs()` returns 0 for an unmapped page | 53.89, 54.28 (X5000; by the log also the Sam boards) | 54.30 |
| crashes of the memory allocator on BlizzardPPC (log). FE Update 1 has 53.89, so Classic owners probably lived with this for four years | 53.80 to before 54.28 | 54.28 |
| boot stops before the kernel starts, on Pegasos II and AmigaOne, because caches were not flushed (log). The archives contain no loader between 53.5 and 54.2 for these machines | loader 53.6 and later | loader 54.2 |
| programs with shared objects misbehave when they are unloaded ([details](os40_to_update6.md#shared-objects-three-fixes-in-three-updates)) | before elf 53.17 | 53.17, 53.18 |
| `ChangeMode()` on a `NIL:` handle fails without an error code | 53.158, 54.112 | 54.136 |
| `RemTask()` on another process waits for the children of the caller (log) | before 54.112 | 54.112 |
| `ExamineDir()` reports wrong bits for programs built with an early V53 SDK (log) | – | 54.112, again 54.136 |
| memory leak in `UnLoadSeg()` (log) | before 54.107 | 54.107, again 54.136 |
| newlib `getgroups()` writes behind the buffer (log) | before 53.62 | 53.62, again 53.87 |

## What Stayed Broken

FE Update 3 did not cure the freezes. Its change log says for exec that possible races in kernel subsystems and some memory allocation problems were resolved, without naming them. **The known causes of a complete freeze, K1, K2 and K7, are not among them.** All six defects below are present in 53.89, 54.30 and 54.57 alike.[^broken]

| Defect | What goes wrong |
|---|---|
| [K1](../13_diagnostics/known_defects.md#k1-deadlock-in-the-pager) | the page layer takes two locks in opposite orders |
| [K2](../13_diagnostics/known_defects.md#k2-alert-with-the-memory-lock-held) | an alert is raised while the memory lock is held |
| [K3](../13_diagnostics/known_defects.md#k3-interrupt-chains-do-not-stop) | result 1 does not end an interrupt chain |
| [K4](../13_diagnostics/known_defects.md#k4-extended-memory-policies) | `Map()` stores to address 12 when a page is missing under a policy other than DELAYED |
| [K7](../13_diagnostics/known_defects.md#k7-extended-memory-when-no-page-is-left) | a page that cannot be allocated is mapped to physical address 0 |
| [F1](../13_diagnostics/known_defects.md#f1-ram-disk-and-4-gib-offsets) | `RAM:` accepts a seek beyond 4 GiB at a wrong position; FE Update 3 contains no new ram-handler |

What such a freeze looks like, and what a program can do about it, is the subject of [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md).

## What Updates Broke

An update can also take something away. The entries for ramlib and ADDR24 are the reason why modules of two releases should not be mixed.[^traps]

| Release | What came in | State |
|---|---|---|
| FE Update 2, first archive (kernel 54.28) | the `MutexAttempt()` error. 53.89 is correct | gone in 54.30. Replace a 54.28 kernel |
| FE Update 2 (kernels 54.28 and 54.30, X5000) | illegal instructions and `trap` jump to address 0, and the trap handler of the task is not called ([K8](../13_diagnostics/known_defects.md#k8-program-exceptions-jump-to-address-0)) | corrected in 54.57 |
| FE Update 3 (kernel 54.57, X5000) | the handler is called, but the way back uses its result as an address, and the task dies ([K9](../13_diagnostics/known_defects.md#k9-return-from-a-trap-handler)) | open |
| dos 54.107 | the common stub returns 0 instead of raising an alert; an unsupported call fails silently | by design, still so in 54.136 |
| dos 54.107 | the interface is four slots shorter than in 53.158 | 54.136 is longer than both, see [below](#why-the-interface-became-shorter) |
| dos 54.107 | `APPDIR:` is no longer part of dos.library but a file in `L:` | an installation made by hand without `L:appdir-handler` should lose it |
| dos 54.107 with elf 53.30 | `LoadSeg()` shows a requester if ramlib is older than V54 | do not mix modules of two releases |
| kernel 54.48 and later | needs an elf.library that knows the relocation type ADDR24 (54.x) | replace both together |

## The Kernel File

### What the Hotfix Repaired

The hotfix of January 2021 states three corrections, and exactly three places differ between the X5000 kernels 54.28 and 54.30.[^hotfix] To see which kernel you have, type `Version exec.library`.

`MutexAttempt()` calls `Forbid()`, looks at the mutex and calls `Permit()`. In 54.28 the path for "somebody else owns it" returns 0 without `Permit()`. Each failed attempt raises the nesting count of the caller by one. The program goes on and gets its 0, so the error is not visible where it happens; but no other task runs until the caller waits, and the same again after it returns from the wait. 53.89 was correct, so this came in with the first archive of FE Update 2.

`ReleaseSemaphore()` became stricter. 53.89 and 54.28 raise the alert AN_SemCorrupt (0x01000008) only if the nest count is negative, so one release too many finds the count 0 and passes without a message. 54.30 and 54.57 raise the alert for 0, too. **An old program can therefore show a new alert after the update, and the fault is in the program.**

`GetMemoryAttrs()` had been wrong for longer. For an address without a page, 53.89 and 54.28 return 0, which is also the value of `MEMATTRF_SUPER_RW`, a page that only the supervisor may access. From 54.30 on the answer is 0x400, `MEMATTRF_NOT_MAPPED`. For user code both mean "do not touch". dos.library 54.112 changed its test for readable memory in the same release.

### DMA in CopyMem Is Off by Default

The change log of FE Update 3 speaks of "upgraded cache handling and DMA operation". Behind this is a new path in `CopyMem()` and `CopyMemQuick()` of the X5000 kernel, and out of the box nobody uses it:[^copymem]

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

The switch is a variable that starts as 0. The only code in the kernel that writes it belongs to the command `copymemdma`, which is sent with `C:eccclient`, a tool of FE Update 2 and 3:

| Command | Effect |
|---|---|
| `eccclient copymemdma` | shows state, counters and threshold |
| `eccclient copymemdma e` | switches DMA on; `d` switches it off; `r` resets the counters |
| `eccclient copymemdma t 65536` | sets the threshold in bytes; without a number back to 1024 |

Without arguments it reports the state, here from an emulated X5000:

```text
DMA CopyMem disabled
Copies: DMA=0 CPU=191428
Threshold is set to 1024
```

The setting is lost at every reset; to keep it, the command should go into `S:User-Startup`. Before you do that, consider what is not known. The gain has not been measured, because the emulator has no DMA controller; the SDK in the same archive has a test program, `Examples/fsldma/copymemdma_test.c`, that measures it on a board. The autodoc calls the DMA copy "blocking" and names `CopyMemQuick()` as its purpose, but it says nothing about a `CopyMem()` between `Disable()` and `Enable()`. That is a reason to leave the switch off on a machine that has to be stable.

The Sam boards are different: their DMA copy has existed since Update 5, needs no switch and starts above 65,535 bytes ([details](os40_to_update6.md#dma-copy-in-update-5)). And graphics.library has a DMA path of its own with its own switch ([Graphics and GUI History](graphics_gui_history.md#how-graphicslibrary-54256-copies-with-dma)).

### Built-In Resources

`exec`, `utility.library`, `expansion.library` and several resources are residents inside the kernel file. The version of the kernel says little about them, and expansion.library stayed the same from 2008 to 2022:[^residents]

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

Two of these rows can cost you an evening. `pasemi_dma.resource` moved out of the X1000 kernel, and the change log asks for a new `MODULE` line before graphics.library. Somebody who replaces the kernel by hand and keeps the old [kicklayout](../02_boot/kicklayout_and_loader.md) must expect to lose DMA in graphics.library. And the performance monitor of the X5000 is not in the change log at all, although kernel 54.30 has no instruction that accesses the counters of the e5500 and 54.57 has 28 of them.

### Other Kernel Changes

Apart from the first row and the last two, this is what the change logs say. The last two are only strings in the debug kernel 54.57, and no change log mentions them.

| Version | Change |
|---|---|
| 53.22, 53.25, 53.34 | locked memory, DMA copy on the Sam boards, `Obtain()` result: [From 4.0 to 4.1 Update 6](os40_to_update6.md#three-kernels-and-one-memory-lock) |
| 53.89 | extended memory objects repaired; Zorro III and mainboard memory can become system memory with `NORAMPAGER`; the power button of the X1000 works |
| 54.28 | one interrupt layer for X1000, X5000 and A1222 |
| 54.28 | "delayed disable" for the multicore scheduler: `Disable()` changes the machine state register only when an interrupt really arrives. Whether the released kernels use it is not known |
| 54.28 | base addresses of PCI devices on the X5000 corrected; own machine name and time base for the X5000/40 |
| 54.28 | low-memory handlers: crash with memory pools gone, `MEM_TRY_AGAIN` is called more than once |
| 54.57 | messages for modules that return from their init function with `Forbid()` or `Disable()` still active; assertions on the owner and the counter of spinlocks |
| 54.57 | the X5000 kernel assumes 4 GB if U-Boot reports a memory size of 0 |

## Interface of exec.library

No slot of exec ever moved. A program built for 52.15 finds every method at its old offset, and for seven years nothing was added either.[^execslots]

| exec | Release | Slots | Size | New at the end |
|---|---|---|---|---|
| 52.15 to 53.70 | 4.0 Classic to FE | 244 | 1036 | nothing in seven years |
| 53.89 | FE Update 1, X5000 disc | 250 | 1060 | `AttemptSemaphoreWithSignal`, `AttemptSemaphoreSharedWithSignal`, `GetTaskAttrs`, `GetTaskAttrsTags`, `OBSOLETEMutexObtainDisable`, `OBSOLETEMutexReleaseEnable` |
| 54.28, 54.30 | FE Update 2, Hotfix | 262 | 1108 | `FindResidentTagList`, `FindResidentTags`, `Private30` to `Private37`, `GetSystemInfo`, `GetSystemInfoTags` |
| 54.57 | FE Update 3 | 268 | 1132 | `Private38` to `Private41`, `SetTaskAffinity`, `SetTaskAffinityTags` |

The slot count includes `Obtain`, `Release`, `Expunge` and `Clone`; the size includes the 60 bytes of `struct InterfaceData`.

### Slots Without a Function

Some slots lead nowhere, and until FE Update 2 that could be fatal:[^emptyslots]

| Slots | Versions | What happens |
|---|---|---|
| `AllocAbs`, `ObtainQuickVector`, `OwnerOfMem` | all | empty in every release |
| `Expunge`, `Clone`, three obsolete slots | up to 53.89 | `NULL`: a call jumps to address 0 |
| the same five | from 54.28 | common stub, returns 0 |
| `ReallocVec` | up to 53.89 an empty function of its own, then the common stub | never did anything |
| `Private30` to `Private37` | 54.28 to 54.57 | functions for reader-writer locks. In the debug kernel they print their name at debug level 20; they do nothing else. **FE Update 3 did not fill them** |
| `Private38` to `Private41` | 54.57 | called `ForbidLocal`, `PermitLocal`, `DisableLocal` and `EnableLocal` in the debug kernel. They lead to the ordinary `Forbid()`, `Permit()`, `Disable()` and `Enable()`. If bit 0 (`1<<0`) of the argument is set, the last three only change the nesting counter in ExecBase |
| `SetTaskAffinity` | 54.57 | one instruction, `blr` |

The last three rows look like preparations for more than one core. That is our reading, supported by the autodoc, which says that `SetTaskAffinity()` does nothing on a system with one core, and by the tool documentation of FE Update 3, which describes the commands `coredemo`, `corestat` and `mutextest` for an "X5000 multicore only" kernel. The released X5000 kernel does not offer these commands, and the change log mentions none of the new slots.

### utility.library

It lives in the kernel file. Its `main` interface has 64 slots up to exec 53.34, 76 in 53.70 and 53.89 (`Strlen()` and eleven Unicode functions), and 78 from 54.28 on (`SortList()`, `SortMinList()`).[^execslots]

## Interface of dos.library

`NameFromPort` and `SameFH` have a slot in dos 53.58 and code from 53.76 on. Several others came the same way, so the presence of a slot is no test. The last column shows when a function really arrived:[^dosslots]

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

Ask for the version instead:

| You call | Require dos.library |
|---|---|
| `LockTags`, `GetPID`, `FlushVolume` | 53.58 |
| `ObtainConsoleDataTags`, `SameFH` | 53.76 |
| `IsFileSystemPort` and the other `…Port` functions | 53.90 |
| `ResolvePath`, `FileHandleScan` | 53.157 |
| `AsyncIO`, `WaitForChildExit`, `DoPkt64` | 54.107 |
| `SubLock`, `RelativePath`, `GetContext`, `SetCliEpilog` | 54.136 |

These are the versions of the releases that could be examined. The autodoc gives lower numbers for some functions, for example V54.126 for `SetChildPID()`, V54.132 for `SubLock()` and V54.134 for `HexToLongLong()` and `StrToLongLong()`; no public release with these versions was found.

### Why the Interface Became Shorter

53.158 has 313 slots and 54.107 only 309, yet no function was lost. The last slots of both versions are reserved entries that lead to the stub, and 53.158 simply had four more of them. The names `GetContext` and `SubLock` appear only in SDK 54.25.[^shorter]

A program compiled with that SDK walks into a trap whose effect depends on the version it meets:

| Running on | Call of `SubLock()` |
|---|---|
| 53.158 | alert 0x000C8007 from the stub |
| 54.112 | reads an address from memory **behind** the table; undefined |
| 54.136 | works |

The middle row is the dangerous one, because the older version at least tells you. A run-time check has to compare both the version and `Data.PositiveSize`. An example is in [What Update 2 Changed](../00_overview/update2_changes.md#a-test-at-run-time).

What the stubs do, and which methods are stubs, in the three versions side by side:

| | 53.158 | 54.112 | 54.136 |
|---|---|---|---|
| Stub behavior | `Alert()` with 0x000C8007 | returns 0 | returns 0 |
| Named methods that are stubs | 14, from `StartPart` to `SubLock` | `GetContext`, `SetContext`, `GetFinalData`, `SetChildPID` | none |
| Named methods outside the table | none | `GetCliEpilog`, `SetCliEpilog`, `RelativePath`, `SubLock`, and the two number functions | none |
| Remaining stubs | reserved slots | reserved slots | `Expunge`, `Clone`, ten reserved slots |

### The Same Calls Under Three Versions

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

`SubLock()` has **no** result for "the same object": two equal locks count as inside, as the autodoc says. Compare with `SameLock()` first if the difference matters. The change log also claims that `DoPkt64()` now returns the old 32-bit result for an unsupported packet, not always 0. The table cannot decide that, because the 32-bit result for this packet is 0 as well.[^threeversions]

### Changes in Behavior

These come from the change logs, unless noted otherwise. The new name for `Seek()` is the one that breaks old source.[^dosbehavior]

| Version | Change |
|---|---|
| 53.90 | the obsolete calls and the packets learned to work with vector ports ([details](os40_to_update6.md#update-4-made-dos-ready-for-vector-ports)) |
| 54.107 | hard links are refused if the target is on another volume |
| 54.107 | stack sizes of commands are kept in a dynamic cache |
| 54.107 | the obsolete calls got new names such as `OBSOLETESeek`; old source needs `dos/obsolete.h` |
| 54.107 | the interfaces of elf.library and hunk.library are opened before the first Shell starts |
| 54.112 | the four obsolete calls `Examine()`, `ExamineFH()`, `ExNext()` and `SetFileSize()` go straight to the emulation on a vector-port file system, without a packet that is certain to fail |
| 54.136 | the entry in the stack size cache lives 120 instead of 300 seconds |
| 54.136 | the requester that asks for a missing volume runs with a larger stack |
| 54.136 | functions that need a process complain, "called by task", if a plain task calls them |
| 54.136 | a process that was just created appears at once in the process list |
| 54.136 | `make` is no longer slowed down by paths on packet-based file systems that are not in the path list of the Shell |

## elf.library and newlib

If you build C++ programs, watch elf 54.5. Destructors through `__cxa_atexit()` need newlib 53.87 **and** elf.library 54.2 or later, says the change log. Programs with only `.ctors` keep working, because the library accepts both kinds of table. A program that has only `.init_array` should start on FE Update 2 without running its constructors: elf 53.30 does not contain that name. This last point is our conclusion and was not tested.[^elfinit]

The new elf.library is also kinder when a shared object is missing. The older one ended in Guru 0100000F ([L1](../13_diagnostics/known_defects.md#l1-missing-shared-object)); with 54.5 the program ends with an error message, and the system goes on.[^missingso]

| Version | Change, by the change log |
|---|---|
| elf 53.17, 53.18 | order of unloading, crash at program exit: [From 4.0 to 4.1 Update 6](os40_to_update6.md#shared-objects-three-fixes-in-three-updates) |
| elf 53.27 | "stability fixes", no detail |
| elf 53.30 | a shared object is not loaded a second time when two paths lead to it |
| elf 53.30 | always looks for `_start()`, also when the program comes from the cache. If there is none, dos.library 54.107 and later prints a note and installs a dummy ([What Update 2 Changed](../00_overview/update2_changes.md#behavior-that-changed-without-a-new-function)) |
| elf 54.5 | up to 20 programs stay in the cache, for 300 seconds |
| elf 54.5 | a copy of the data segment no longer reads the file again; relocation errors in it are reported, not swallowed |
| elf 54.5 | no requester if `pr_WindowPtr` is −1 |
| newlib 53.62 | `clock_gettime()`, `posix_memalign()`, `getaddrinfo()` and others; `readlink()` works for links without a target |
| newlib 53.87 | `clock()` no longer compares times from two different epochs |
| newlib 53.87 | position after writing with `O_APPEND` and in large files corrected |
| newlib 53.87 | `setstate()` no longer writes in front of its buffer |

### Their Interfaces

| Module | Slots by version | Remark |
|---|---|---|
| elf `main` | 33 in 52.4 to 53.30, 34 in 54.5 | new: `GetSOHandles`. The autodoc says V53.42, but 53.30 of FE Update 2 does not have it |
| newlib `main` | 885 in 52.38 to 53.19; 910 in 53.30; 917 in 53.62; 1078 in 53.87 | the version that each function needs is recorded in the program, see [C Runtimes](../12_toolchain/c_runtimes.md#a-version-for-every-function) |

Do not copy newlib.library from one machine to another. FE Update 3 has three builds of 53.87 in four files: one for the A1222, one for the Sam440 and Sam460, whose two files are identical, and one for all other machines. All three carry the same version number. The older packages have two builds. FE Update 2 and its Hotfix, like Updates 3 and 5, have one for the Sam boards and one for the others; the Final Edition discs of 2014 have one for the Sam460ex and one for the Pegasos II and Classic.[^newlib]

## The Loader

A loader that jumped into the kernel without flushing the caches is behind the boot failures that 54.2 cured on Pegasos II and AmigaOne. The same version brought most of the other changes; for 53.5, 53.8 and 54.3 none are stated.[^loader]

| Version | Release | Files for |
|---|---|---|
| 53.5 (27.6.2011) | Update 3; also on the FE discs for the Sam460 and the Pegasos II of 2014 | AmigaOne, Pegasos II, Sam440, Sam460 |
| 53.8 (26.4.2016) | FE disc for the X5000 | X5000 |
| 54.2 (7.5.2020) | FE Update 2 | also X1000, X5000 |
| 54.3 (25.4.2022) | FE Update 3 | the same |

According to its change log, 54.2 also accepts read-only data modules, hands the device tree of the X5000 to the kernel, aligns sections to 4 KB instead of 64 KB, and prints nothing on Open Firmware machines.

Classic Amigas have no loader file. There the command `C:BootLoader` does the work, a 68k program: 52.4 with 4.0, 53.1 with 4.1 Update 2 and the Final Edition, 53.2 (14.6.2016) with FE Update 1. Mechanism and messages: [Kicklayout and Loader](../02_boot/kicklayout_and_loader.md).

## Shell Commands

If you ever edited a file with long lines in `Edit` before 53.8, look at it again: the editor cut lines at 120 characters, whatever `WIDTH` said. `AddDataTypes` did its damage elsewhere and could crash *other* programs at random, MultiView for example. The change log of FE Update 3 states both as fixed, the second together with memory corruption in datatypes.library.

Scripts have two things to watch. `Info` of FE Update 2 requires the full name of a device or volume with its colon. And `ForEach` 53.4 of the same update still crashes in a counted loop without `STEP`, because it reads the number through a NULL pointer; `STEP 1` avoids it ([F2](../13_diagnostics/known_defects.md#f2-foreach)). Otherwise many commands of FE Update 2 were changed only to accept long names and paths, among them `FileSize`, `ForEach` and `Group`. The Shell itself is unchanged since 2013; its language and limits are in [Shell and Scripts](../05_dos/shell_and_scripts.md).[^commands]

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

A dash means that the package does not contain the command and the older file stays. An update contains only what it replaces, as the number of files in `C:` shows:

| | 4.0 | 4.1 U2 | U3 | U4 | U5 | U6 | FE X5000 | FE U1 | FE U2 | FE U3 |
|---|---|---|---|---|---|---|---|---|---|---|
| Files | 118 | 149 | 8 | 9 | 7 | 0 | 163 | 11 | 69 | 45 |

Of the 45 files of FE Update 3, 26 belong to the network stack Roadshow, `wget` included.

New commands came with the Final Edition (`ForEach`, `NVGetVar` and the NTFS tools `mkntfs`, `ntfsck` and others; on the X5000 disc also `LhA`, `SATAControl`, `ngfcheck` and the fontconfig tools such as `fc-scan`), with FE Update 2 (`Append`, `DiskDoctor`, `eccclient`, `timestat`, `lzmadec`, `xzdec`) and with FE Update 3. The last brought `Online`, `Offline`, `wget` and others from Roadshow, and `Mirror`, which copies a drawer or a partition and creates the links again at the destination.

### Do Not Trust the Version in the Change Log

Read it from the file. In FE Update 3 the two disagree five times:[^logversions]

| Module | Change log | File |
|---|---|---|
| elf.library | 54.4 | 54.5 |
| `AddDataTypes` | 54.5 | 54.4 |
| `Date` | 53.12 | 53.11 |
| `IPrefs` | 53.33 | no such file in the archive |
| ContextMenus | 53.29 | 54.29 |

Whether the fixes named for the higher numbers of `AddDataTypes` and `Date` are in the files is not known.

## RAM:, ENV: and APPDIR:

The Final Edition rewrote the RAM disk, and ram-handler 54.24 of FE Update 2 changed it again in ways that a program can notice. Names with a colon or slash, and hard links that would create a loop, are now refused, so a program that created them gets an error. Setting a date, owner or protection always sends a change notification, even if the value stays the same; a program that watches `RAM:` can wake up more often than before. On the other side, an empty file no longer keeps a whole block, blocks are up to 4 MB large and are rounded to the page size, and `Inhibit()` works every time, not only sometimes. All this is from the change log of FE Update 2.[^ram]

The seek beyond 4 GiB (F1) was not touched. Do not test 64-bit file code in `RAM:`.

| Handler | Versions | Remarks |
|---|---|---|
| ram-handler | 52.2, 53.2, 53.3 (Update 3), 53.171 (FE), 53.172 (FE Update 1), 54.24 (FE Update 2) | not in FE Update 3 |
| env-handler | 52.2 up to Update 6, 54.5 (FE), 54.18 (FE Update 2) | a file system of its own type `ENV\1` since 54.18 (stated) |
| appdir-handler | inside dos.library up to 53.158; `L:appdir-handler` 54.17 from FE Update 2 on | offers `APPDIR:` as a virtual disk of soft links |

## Not Known

- Which races and which memory problems 54.57 fixes. The change log does not name them, and nearly every function differs at least in branch hints, so comparing 54.30 with 54.57 does not single out the edits.
- How fast the DMA copy of an X5000 is, and whether it is safe under `Disable()`.
- Whether K1 strikes less often with 54.57. One hang was seen; counts exist for 53.89 and 54.30 only.
- Whether the statements about `MutexAttempt()` and `ReleaseSemaphore()` hold for the 54.28 kernels of other machines. The change log does not limit them.

## References

- ReadMe files of 4.1 Updates 3, 4, 5 and 6; ChangeLog of FE Update 1, FE Update 2 (both archives), its Hotfix and FE Update 3
- Kernel, loader, dos.library, elf.library, newlib.library, handlers and commands from these archives and from the discs of 4.0 Classic, 4.1 with Update 2 and the Final Edition. The pre-releases of 4.0, the 4.0 update of July 2007, the first edition of 4.1, and 4.1 Update 1 could not be examined
- FE Update 3 archive: `Documentation/Kernel/Tools/eccclient.readme`, `fsldmares.doc` (`CopyMemDMA`), `Examples/fsldma`
- SDK 53.24, 53.30, 53.34, 54.16, 54.25: `interfaces/exec.h`, `interfaces/dos.h`, `interfaces/elf.h`, `interfaces/utility.h`; `exec.doc`, `dos.doc`
- x5000-emu, `docs/os4-pager-deadlock.md`, `docs/os4-defects.md`

## See Also

- [Release Matrix](release_matrix.md)
- [From 4.0 to 4.1 Update 6](os40_to_update6.md)
- [Graphics and GUI History](graphics_gui_history.md)
- [What Update 2 Changed](../00_overview/update2_changes.md)
- [Known Defects](../13_diagnostics/known_defects.md)
- [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md)
- [Interface Catalog](../15_references/interface_catalog.md)

[^improved]: `GetSystemInfo()`, the dos functions of 54.107 and 54.136 and the switch of `CopyMem()` were tried on the emulated X5000; the other entries without "log" were read by comparing the files of two releases. For the elf.library rows, strings of the FPU patcher and the section and tag names are in the files.
[^fixed]: Change logs of FE Update 2, its Hotfix and FE Update 3, and the read-me files of Updates 4 and 5. `MutexAttempt()`, the semaphore and `GetMemoryAttrs()` were also found in the code; `GetMemoryAttrs()` was tested with 53.89, 54.30 and 54.57, `ChangeMode()` with dos 53.158, 54.112 and 54.136. For the unloading of shared objects the code supports the claim. In `RemTask()` the cleanup function did change. The four years on Classic are our conclusion from the version numbers.
[^broken]: K1 and K2 by comparing the code: `PageGet`, `PageMap` and `PageUnmap` differ between 54.30 and 54.57 only in addresses and branch hints, the two functions of K2 not at all. The 54.57 debug kernel also hung once in a circle of the same family as K1, between the backend lock and an allocator lock. K3 and F1 tested in all three versions. K4 read in 54.30 and 54.57, crash seen in 53.89 and 54.57. K7 read in all three; page 0 was overwritten in a test with 54.57, and the same kind of test hung 53.89 and 54.30 once each. All runs on the emulated X5000; its kernels 53.89 and 54.30 carry a patch of the pager and the alert code, 54.57 was changed only where the emulator lacks hardware.
[^traps]: The requester and ADDR24 are stated in the change logs, the latter under elf.library. The loss of `APPDIR:` is our conclusion. For K8 and K9 see Known Defects.
[^hotfix]: In the two kernels, two functions differ in structure and one constant differs. The missing `Permit()` is at 0x0105988C in 54.28; that other tasks stand still until the caller waits follows from the nesting count. Unmapped memory: 53.89 returned 0 for five addresses, 54.30 and 54.57 returned 0x400 for the same five on the emulated X5000. Attribute names from SDK `exec/memory.h`.
[^copymem]: Disassembly of kernel 54.57 for the X5000, 0x0100389C, including the switch and the meaning of the letters. Commands from the FE Update 3 archive, `Documentation/Kernel/Tools/eccclient.readme`; purpose and "blocking" from `fsldmares.doc/CopyMemDMA`. That `S:User-Startup` keeps the setting is our conclusion.
[^residents]: Version strings and code of the kernel files. X5000 values for FE Update 1 come from its disc of 28.11.2016. The Sam boards also use separate modules for I2C and other chips. The loss of DMA on the X1000 is our conclusion.
[^execslots]: Read from the kernel files; names from `interfaces/exec.h` of the SDKs 53.24, 53.34, 54.16 and 54.25. SDK 53.30 declares the same 244 slots as 53.24.
[^emptyslots]: Disassembly of the X5000 kernels; autodoc `exec.doc/SetTaskAffinity`. The missing commands were tried on the emulated X5000 with 54.57.
[^dosslots]: Read from the module files; for 53.158, 54.112 and 54.136 the addresses in the slots were also read in running systems. Minimum versions from `dos.doc`.
[^shorter]: `interfaces/dos.h` of four SDKs. The header of SDK 53.30, the one for the Final Edition, declares 306 slots: it knows `WriteProtectVolumePort()` and leaves out the last seven of the library. The headers of SDK 53.34 and 54.16 have exactly 309 slots and call the last ones "Reserved".
[^threeversions]: The same program on the emulated X5000 under each version. The entries "alert" and "stub" follow from the code of the stub; these calls were not made. Results of `SubLock()`: `dos.doc/SubLock`.
[^dosbehavior]: The work of 53.90 and the early opening of elf and hunk were read in the code, the new names in the header. 54.112 has three new helper functions named `do_fall_forward_…`, 54.136 the message "called by task".
[^elfinit]: ChangeLog of FE Update 3; section names in the files elf.library 53.30 and 54.5. The dummy `_start()` of 53.30 is a string of dos.library and was seen in the boot log.
[^missingso]: Two test programs with a missing object on the emulated X5000 with elf 54.5. The change log states the repair; the old library was not run with the same programs.
[^newlib]: Read from the module files of each package.
[^loader]: Version strings of the files; ChangeLog in the FE Update 2 archive.
[^commands]: Version strings of the files, counted in the common part of each package. `Info`, `Edit`, `AddDataTypes` and the long names as stated in the change logs; `ForEach` was read in the code and tried.
[^logversions]: FE Update 3 archive of 17.10.2025: ChangeLog against version strings.
[^ram]: Versions from the files. That env-handler 54.18 is a file system of its own type is stated in the change log.
