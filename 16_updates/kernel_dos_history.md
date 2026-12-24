[← Home](../README.md) · [Updates and Releases](README.md)

# Kernel and DOS History — exec, Loader, dos, elf, newlib, Commands, RAM: and ENV:

<!-- type: reference -->

> **Applies to**: AmigaOS 4.0 for Classic Amigas (2007) to AmigaOS 4.1 Final Edition Update 3 (2025); exec 52.15 to 54.57, dos 52.22 to 54.136

## Overview

This article lists what changed in the lower half of AmigaOS from 4.0 (2007) to Final Edition Update 3 (2025): the kernel file with exec.library, the loader that starts it, dos.library, elf.library, the C library newlib, the Shell commands, and the handlers for `RAM:` and `ENV:`. Use it to find out whether a known error is gone in a newer version, and from which version on a program may call a function. The files belong to `SYS:Kickstart`, `C:` and `L:`; what the parts do is explained in [ExecSG Overview](../03_exec/execsg_overview.md) and [DOS Overview](../05_dos/dos_overview.md). The [Release Matrix](release_matrix.md) has all other modules and the dates.

## The Modules at a Glance

During the boot the loader copies the kernel file and the other Kickstart modules into memory. The kernel contains exec, on which everything else rests. dos.library starts programs with the help of elf.library, and most C programs use newlib. Each part has its own version number:

```mermaid
flowchart TD
    LD["loader 54.3"] -->|"loads"| KF
    subgraph KF["kernel file 54.57"]
        direction TB
        EX["exec.library<br/>tasks, memory, interrupts"]
        RES["built in: utility.library,<br/>expansion.library, resources<br/>such as fsldma.resource"]
    end
    EX -->|"is the base of"| DOS["dos.library 54.136<br/>files, processes"]
    DOS -->|"loads programs with"| ELF["elf.library 54.5<br/>programs, shared objects"]
    ELF -->|"loads"| PRG["a C program, for example<br/>a command in the drawer C"]
    PRG -->|"standard C functions"| NL["newlib.library 53.87"]
    DOS -->|"reaches RAM: and ENV: through"| H["ram-handler 54.24,<br/>env-handler 54.18"]
```

The numbers are the newest versions in any package examined. The built-in parts of the kernel file have versions of their own, see [Built-In Resources](#built-in-resources).

| Part | Job | In 4.0 | Newest | Section |
|---|---|---|---|---|
| kernel, exec.library | tasks, memory, interrupts | 52.15 | 54.57 | [The Kernel File](#the-kernel-file) |
| dos.library | files, processes | 52.22 | 54.136 | [dos.library](#doslibrary) |
| elf.library | loads programs and shared objects | 52.4 | 54.5 | [elf.library and newlib](#elflibrary-and-newlib) |
| newlib.library | C library | 52.38 | 53.87 | [elf.library and newlib](#elflibrary-and-newlib) |
| loader | loads the kernel | – | 54.3 | [The Loader](#the-loader) |
| commands in `C:` | the Shell commands | one per file | one per file | [Shell Commands](#shell-commands) |
| ram-handler, env-handler | `RAM:` and `ENV:` | 52.2, 52.2 | 54.24, 54.18 | [RAM:, ENV: and APPDIR:](#ram-env-and-appdir) |

The article answers two questions, one after the other. The first half says which errors are repaired, which are open, and what each module changed. The function tables of exec, dos, elf and newlib stand together [at the end](#interface-of-execlibrary), for those who have to know from which version on a call works; the short answer for dos.library is under [Minimum Versions](#minimum-versions-of-dos-functions).

## How to Read the Tables

- "FE" is the Final Edition; "Update 3" is the one of 2011, "FE Update 3" the one of 2025. The updates of 2011 and 2012 are explained function by function in [From 4.0 to 4.1 Update 6](os40_to_update6.md).
- Statements about kernel code refer to the X5000 files where they exist (53.89, 54.28, 54.30, 54.57). Each machine has its own kernel file, so they need not hold for another board.
- "Log" in the column "Basis" means that only the change log says so. "Checked" means that the entry was also found in the files or tried; the footnote says how.
- An interface is a table of functions, and a *slot* is one entry in it. A slot can exist a whole release before there is code behind it, so its presence proves nothing; see [Interface of dos.library](#interface-of-doslibrary).

## Recommended Versions

**Replace kernel 54.28, the one of the first FE Update 2 archive, today.** One failed `MutexAttempt()` in any program switches multitasking off until that program waits for something. `Version exec.library` in a Shell shows which kernel you run.

| You have | Do | Reason |
|---|---|---|
| kernel 54.28 | install the hotfix of January 2021 (54.30), or FE Update 3 | `MutexAttempt()`, see [below](#what-the-hotfix-repaired) |
| kernel 54.30 and freezes that look like dead input | do not expect a cure from 54.57 | K1 and K2 are in both |
| an A1222 | keep its own kernel | none is in the archives |
| a program that shows the alert 0x01000008 only since the update | look for one `ReleaseSemaphore()` too many | the check became strict |
| a mixture of modules from two releases | complete it: kernel, dos, elf, newlib and ramlib belong together | requester of `LoadSeg()`, relocation type, newlib functions |

K1 and K2 are two known causes of a freeze, see [Open Defects](#open-defects). The archives of FE Update 2 and 3 contain no A1222 kernel at all, and the change log of FE Update 3 marks its exec entry as not applicable for this machine.

## Improvements

For a programmer, the useful additions came late, and most of them in the two big updates of the Final Edition, FE Update 2 (exec 54.28, dos 54.107) and FE Update 3 (exec 54.57, dos 54.136).[^improved]

| Area | Improvement | Since | Basis |
|---|---|---|---|
| exec | wait for a semaphore and for signals in one call | 53.89 | checked |
| exec | read task attributes without looking into `struct Task` | 53.89 | checked |
| exec | `GetSystemInfo()` replaces reading ExecBase | 54.28 | checked |
| exec | search for residents with tags | 54.28 | checked |
| exec | memory functions check sizes for integer overflow | 54.28 | log |
| exec | an empty slot returns 0 instead of jumping to address 0 | 54.28 | checked |
| exec | `CopyMem()` can use the DMA controller of the X5000 | 54.57 | checked |
| dos | asynchronous I/O, waiting for child processes, 64-bit packets | 54.107 | checked |
| dos | process contexts, Shell epilog, relation of two locks, 64-bit number parsing | 54.136 | checked |
| elf | FPU instructions that a CPU lacks are replaced while a program is loaded | 53.30 | log |
| elf | `.init_array`, `.fini_array`, `DT_RPATH` | 54.5 | log |
| elf | destructors of shared objects run when the last user closes them | 54.5 | log |
| newlib | input and output of wide characters, complex numbers, newer math library | 53.87 | log |
| newlib | 161 more slots in the interface | 53.87 | checked |
| `RAM:` | `Inhibit()` works; soft links take only the memory they need | 54.24 | log |

The DMA copy works **only after a command switches it on**, see [below](#dma-in-copymem-is-off-by-default). The new calls of exec are explained in [What FE Update 2 Changed](../00_overview/update2_changes.md#exec), those of dos 54.107 in [Inside dos.library](../05_dos/dos_internals.md); those of 54.136 were [tried under three versions](#the-same-dos-calls-under-three-versions).

## Fixed Defects

### Kernel and Loader

| Defect | Broken in | Fixed in | Basis |
|---|---|---|---|
| a failed `MutexAttempt()` leaves task switching off | 54.28 | 54.30 | checked |
| releasing a semaphore once too often goes unnoticed | 53.89, 54.28 | 54.30 | checked |
| `GetMemoryAttrs()` returns 0 for an unmapped page | 53.89, 54.28 | 54.30 | checked |
| crashes of the memory allocator on BlizzardPPC | 53.80 to before 54.28 | 54.28 | log |
| boot stops before the kernel starts, on Pegasos II and AmigaOne | loader 53.6 and later | loader 54.2 | log |

The first three are the work of the [hotfix](#what-the-hotfix-repaired). The one of `GetMemoryAttrs()` was seen on the X5000; the log names the Sam boards, too.

The allocator crashes concern Classic Amigas with a BlizzardPPC card. FE Update 1 has kernel 53.89, so their owners probably lived with this error for four years.

The boot failure came from caches that were not flushed; what loader 53.8 of the X5000 does to the caches before the jump is described in [The Loader Contract](../02_boot/loader_contract.md#what-the-loader-does-to-the-caches). The archives contain no loader between 53.5 and 54.2 for these two machines, so no package examined here has a faulty version for them.

### DOS, elf.library, newlib

| Defect | Broken in | Fixed in | Basis |
|---|---|---|---|
| programs with shared objects misbehave when they are unloaded ([details](os40_to_update6.md#shared-objects-fixes-in-updates-3-4-and-5)) | before elf 53.17 | 53.17, 53.18 | checked |
| `ChangeMode()` on a `NIL:` handle fails without an error code | 53.158, 54.112 | 54.136 | checked |
| `RemTask()` on another process waits for the children of the caller | before 54.112 | 54.112 | log |
| `ExamineDir()` reports wrong bits for programs built with an early V53 SDK | – | 54.112, again 54.136 | log |
| memory leak in `UnLoadSeg()` | before 54.107 | 54.107, again 54.136 | log |
| newlib `getgroups()` writes behind the buffer | before 53.62 | 53.62, again 53.87 | log |

The last three repairs are listed twice in the change logs, for two versions each. Nothing explains whether the first attempt failed or a second fault was found.[^fixed]

## Open Defects

FE Update 3 did not cure the freezes. Its change log says for exec that possible races in kernel subsystems and some memory allocation problems were resolved, without naming them. **The known causes of a complete freeze, K1, K2 and K7, are not among them.** All six defects below are present in 53.89, 54.30 and 54.57 alike.[^broken] The table is a selection: it shows the defects that freeze or corrupt a system. The complete list for each release, with the open kernel defects K5 (section offset in crash reports), K11 (`CacheClearE()`), K12 (start state of the FPU) and K13 (performance monitor), is in [Regressions](regressions.md#kernel).

| Defect | What goes wrong |
|---|---|
| [K1](../13_diagnostics/known_defects.md#k1-deadlock-in-the-pager) | the page layer takes two locks in opposite orders |
| [K2](../13_diagnostics/known_defects.md#k2-alert-with-the-memory-lock-held) | an alert is raised while the memory lock is held |
| [K3](../13_diagnostics/known_defects.md#k3-interrupt-chains-do-not-stop) | result 1 does not end an interrupt chain |
| [K4](../13_diagnostics/known_defects.md#k4-extended-memory-policies) | `Map()` stores to address 12 when a page is missing under a policy other than DELAYED |
| [K7](../13_diagnostics/known_defects.md#k7-extended-memory-when-no-page-is-left) | a page that cannot be allocated is mapped to physical address 0 |
| [F1](../13_diagnostics/known_defects.md#f1-ram-disk-and-4-gib-offsets) | `RAM:` accepts a seek beyond 4 GiB at a wrong position; FE Update 3 contains no new ram-handler |

What such a freeze looks like, and what a program can do about it, is the subject of [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md).

## Regressions

These errors and incompatibilities came with an update. The first table lists real errors:[^traps]

| Since | What came in | State |
|---|---|---|
| kernel 54.28 | the `MutexAttempt()` error; 53.89 is correct | gone in 54.30; replace a 54.28 kernel |
| kernels 54.28 and 54.30, X5000 | [K8](../13_diagnostics/known_defects.md#k8-program-exceptions-jump-to-address-0): illegal instructions and `trap` jump to address 0 | corrected in 54.57 |
| code in kernels 54.28 and 54.30, effect from 54.57 on; X5000 | [K9](../13_diagnostics/known_defects.md#k9-return-from-a-trap-handler): a task dies on return from its trap handler | open |

K8 and K9 belong together. Under K8 the trap handler of the task is not called at all, so the faulty way back, which is already in the code of 54.30, is never reached. 54.57 calls the handler, and the way back uses its result as an address. [Regressions](regressions.md#proven-regressions) therefore dates K9 to FE Update 2 and its effect to FE Update 3.

The second table lists changes that are intended, but can surprise a program or an installation:

| Since | Change | State or remedy |
|---|---|---|
| dos 54.107 | an unsupported call fails silently: the common stub returns 0 instead of raising an alert | by design, still so in 54.136 |
| dos 54.107 | the interface is four slots shorter than in 53.158 | 54.136 is longer than both, see [below](#why-the-interface-became-shorter) |
| dos 54.107 | `APPDIR:` is a file in `L:`, no longer a part of dos.library | copy `L:appdir-handler`, too |
| dos 54.107 with elf 53.30 | `LoadSeg()` shows a requester if ramlib is older than V54 | do not mix modules of two releases |
| kernel 54.48 and later, in practice 54.57 of FE Update 3 | needs an elf.library that knows the relocation type ADDR24 (54.x) | replace both together |

The number 54.48 is that of the change log; no release contains a kernel between 54.30 and 54.57. An installation made by hand without `L:appdir-handler` should lose `APPDIR:`. The last two rows are the reason why modules of two releases should not be mixed.

## The Kernel File

This section goes through the kernel in four steps: the hotfix of 2021, the DMA copy of FE Update 3, the resources that are built into the file, and all other changes.

### What the Hotfix Repaired

The hotfix of January 2021 states three corrections, and exactly three places differ between the X5000 kernels 54.28 and 54.30. Its log also names an addition, the number of cores in the kernel's processor information; that is not among the three differences.[^hotfix]

**`MutexAttempt()`** calls `Forbid()`, which switches multitasking off, looks at the mutex and calls `Permit()`, which switches it on again. In 54.28 the path for "somebody else owns it" returns 0 without `Permit()`. Each failed attempt raises the nesting count of the caller by one.

The program goes on and gets its 0, so the error is not visible where it happens. But no other task runs until the caller waits, and the same again after it returns from the wait. 53.89 was correct, so this came in with the first archive of FE Update 2.

**`ReleaseSemaphore()`** became stricter. 53.89 and 54.28 raise the alert AN_SemCorrupt (0x01000008) only if the nest count is negative, so one release too many finds the count 0 and passes without a message. 54.30 and 54.57 raise the alert for 0, too. An old program can therefore show a new alert after the update, and the fault is in the program.

**`GetMemoryAttrs()`** had been wrong for longer. For an address without a page, 53.89 and 54.28 return 0, which is also the value of `MEMATTRF_SUPER_RW`, a page that only the supervisor may access. From 54.30 on the answer is 0x400, `MEMATTRF_NOT_MAPPED`. For user code both mean "do not touch". dos.library 54.112 changed its test for readable memory in the same release, and 54.136 corrected that test once more, see [below](#changes-in-the-behavior-of-doslibrary).

### DMA in CopyMem Is Off by Default

DMA (direct memory access) means that a controller in the processor chip copies the data instead of the CPU. The kernel of FE Update 3 can do that in `CopyMem()` and `CopyMemQuick()` on the X5000, but out of the box nobody uses it. The change log speaks of better DMA operation on supported systems and of better error handling when memory is copied by DMA. It does not say that the function is off.[^copymem]

A copy goes to the controller if the switch is on, the size reaches a threshold, and `fsldma.resource` is present. In all other cases, and when the DMA copy fails, the CPU does it:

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
| `eccclient copymemdma e` | switches DMA on |
| `eccclient copymemdma d` | switches DMA off |
| `eccclient copymemdma r` | resets the counters |
| `eccclient copymemdma t 65536` | sets the threshold in bytes; without a number back to 1024 |

Without arguments it reports the state, here from an emulated X5000:

```text
DMA CopyMem disabled
Copies: DMA=0 CPU=191428
Threshold is set to 1024
```

The setting is lost at every reset; to keep it, the command should go into `S:User-Startup`. Before you do that, consider two things that are not known:

- **The gain.** It has not been measured, because the emulator has no DMA controller. The SDK in the same archive has a test program, `Examples/fsldma/copymemdma_test.c`, that measures it on a board.
- **The behavior with interrupts off.** The autodoc calls the DMA copy "blocking" and names `CopyMemQuick()` as its purpose, but it says nothing about a `CopyMem()` between `Disable()` and `Enable()`. That is a reason to leave the switch off on a machine that has to be stable.

Two other DMA copies are independent of this switch. On the Sam boards `CopyMem()` has used DMA since Update 5, without a switch and above 65,535 bytes ([details](os40_to_update6.md#dma-copy-in-copymem-on-the-sam-boards-update-5)). And graphics.library has a DMA path of its own with its own switch ([Graphics and GUI History](graphics_gui_history.md#how-graphicslibrary-54256-copies-with-dma)).

### Built-In Resources

`exec`, `utility.library`, `expansion.library` and several resources are residents, modules that the system starts by itself, inside the kernel file. The version of the kernel says little about them, and expansion.library stayed the same from 2008 to 2022:[^residents]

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

Two of these rows need a remark.

**`pasemi_dma.resource`** moved out of the X1000 kernel, and the change log asks for a new `MODULE` line before graphics.library. Somebody who replaces the kernel by hand and keeps the old [kicklayout](../02_boot/kicklayout_and_loader.md), the list of modules to load, must expect to lose DMA in graphics.library. The log also warns that a mistake in the kicklayout can keep the machine from booting.

**The performance monitor** of the X5000 is not in the change log at all. The code shows it: kernel 54.30 has no instruction that accesses the counters of the e5500, and 54.57 has 28 of them. Two of its functions are faulty, see [K13](../13_diagnostics/known_defects.md#k13-performancemonitorresource).

### Other Kernel Changes

This is what the change logs say about the other changes. The numbers 53.22, 53.25 and 53.34 stand for Updates 3, 4 and 5; their changes in locked memory, DMA copy on the Sam boards and the result of `Obtain()` are explained in [From 4.0 to 4.1 Update 6](os40_to_update6.md#unlockmem-wrong-page-counts-up-to-update-3).[^otherkernel]

| Version | Area | Change |
|---|---|---|
| 53.89 | memory | extended memory objects repaired |
| 53.89 | memory | Zorro III and mainboard memory can become system memory with `NORAMPAGER` |
| 53.89 | X1000 | a short press of the power button switches the machine off; before, it had to be held for seconds |
| 54.28 | interrupts | one interrupt layer for X1000, X5000 and A1222 |
| 54.28 | interrupts | "delayed disable", see below |
| 54.28 | PCI | `GetResourceRange()` could return a wrong base address; on the X5000 the address could also be wrong after a program had changed it |
| 54.28 | X5000/40 | own machine name and time base |
| 54.28 | low-memory handlers | crash with memory pools gone |
| 54.28 | low-memory handlers | a handler that returns `MEM_TRY_AGAIN` is called again, not only once |
| 54.28 | `AllocSysObject()` | priority and name of an interrupt can be given as tags, for example `ASOINTR_Pri` |
| 54.28 | mutexes | the lock count is changed atomically; the debug kernel checks owner and count at the release |
| 54.28 | memory | large blocks are allocated faster |
| 54.57 | tasks | errors in the task management corrected that caused rare crashes |
| 54.57 | interrupts | an error in the handling of debug interrupts corrected |

"Delayed disable" is meant for the multicore scheduler: `Disable()` changes the machine state register only when an interrupt really arrives. Whether the released kernels use it is not known.

No change log mentions the following changes in 54.57. They are known only from strings in the debug kernel:

- messages for modules that return from their init function with `Forbid()` or `Disable()` still active
- assertions on the owner and the counter of spinlocks
- the X5000 kernel assumes 4 GB if U-Boot reports a memory size of 0

## dos.library

### Minimum Versions of dos Functions

A program that calls a newer function has to test the version of dos.library first. The presence of a slot in the interface is no test, because a slot can be empty for a whole release:[^dosslots]

| You call | Require dos.library |
|---|---|
| `LockTags`, `GetPID`, `FlushVolume` | 53.58 |
| `ObtainConsoleDataTags`, `SameFH` | 53.76 |
| `IsFileSystemPort` and the other `…Port` functions | 53.90 |
| `ResolvePath`, `FileHandleScan` | 53.157 |
| `AsyncIO`, `CheckForChildExit`, `DoPkt64` | 54.107 |
| `WaitForChildExit` | 54.136; the autodoc says 54.120, see below |
| `SubLock`, `RelativePath`, `GetContext`, `SetCliEpilog` | 54.136 |

`WaitForChildExit()` has real code from 54.107 on, but in 54.112 it can miss the end of the child and wait without a limit; the autodoc states the repair for 54.120, and the first public version after that is 54.136, in which it waited correctly in our tests ([F10](../13_diagnostics/known_defects.md#f10-waitforchildexit-misses-the-end-of-a-child)). On older versions use `CheckForChildExit()` in a loop.

These are the versions of the releases that could be examined. The autodoc gives lower numbers for some functions, for example V54.126 for `SetChildPID()`, V54.132 for `SubLock()` and V54.134 for `HexToLongLong()` and `StrToLongLong()`; no public release with these versions was found.

How many slots each version has, and what happens if a program calls a missing one, is under [Interface of dos.library](#interface-of-doslibrary). A run-time test is in [What FE Update 2 Changed](../00_overview/update2_changes.md#a-test-at-run-time).

### Changes in the Behavior of dos.library

The change that breaks old source is in 54.107: the obsolete calls got new names, such as `OBSOLETESeek` for `Seek()`, and old source needs `dos/obsolete.h`. All entries come from the change logs, unless the footnote says otherwise.[^dosbehavior]

| Version | Change |
|---|---|
| 53.90 | the obsolete calls and the packets learned to work with vector ports ([details](os40_to_update6.md#dos-5390-file-systems-called-through-vector-ports)) |
| 54.107 | hard links are refused if the target is on another volume |
| 54.107 | the code for file notification was rewritten |
| 54.107 | stack sizes of commands are kept in a dynamic cache |
| 54.107 | the interfaces of elf.library and hunk.library are opened before the first Shell starts |
| 54.112 | four obsolete calls take a shorter way on vector-port file systems, see below |
| 54.112 | the internal test for readable memory accepts only pages that a program may read and write |
| 54.136 | the same test accepts read-only pages, too |
| 54.136 | `GetDiskInfoTags()` and `FileSystemAttr()` report the right volume when a path leads to another one through a soft link |
| 54.136 | drawers are found through soft links again; an earlier version had broken this |
| 54.136 | names in notification messages are right again for paths that start at the root |
| 54.136 | `ExamineDir()` no longer leaves a lock behind when it gets more than one name |
| 54.136 | the entry in the stack size cache lives 120 instead of 300 seconds |
| 54.136 | the requester that asks for a missing volume runs with a larger stack |
| 54.136 | functions that need a process complain, "called by task", if a plain task calls them |
| 54.136 | a process that was just created appears at once in the process list |
| 54.136 | `make` is no longer slowed down by certain paths, see below |

A file system is reached either by packets, the messages of the older model, or through a vector port, a table of functions ([Handlers and File Systems](../05_dos/handlers_and_filesystems.md)). Two of the rows concern this difference. In 54.112 the calls are `Examine()`, `ExamineFH()`, `ExNext()` and `SetFileSize()`: on a vector-port file system they go straight to the emulation, without a packet that is certain to fail. In 54.136 the paths that slowed `make` down were those on packet-based file systems that are not in the path list of the Shell.

### The Same dos Calls Under Three Versions

One program made the same calls under FE Update 1 (53.158), the Hotfix (54.112) and FE Update 3 (54.136), on the emulated X5000.[^threeversions] The seek in `RAM:` is wrong in all three; the error code of `ChangeMode()` and the new functions arrive with 54.136.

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

"Alert" and "stub" follow from the code of the stub; these calls were not made.

**`SubLock()` has no result for "the same object".** Two equal locks count as inside, as the autodoc says. Compare with `SameLock()` first if the difference matters.

**One claim stays open.** The change log says that `DoPkt64()` now returns the old 32-bit result for an unsupported packet, not always 0. The table cannot decide that, because the 32-bit result for this packet is 0 as well.

## elf.library and newlib

elf.library loads programs and shared objects; newlib is the C library that most programs use through it. If you build C++ programs, two changes in elf 54.5 concern you.

**Constructors and destructors.** elf 54.5 accepts two kinds of table, the older `.ctors` and the newer `.init_array`, so programs with only `.ctors` keep working. A program that has only `.init_array` should start on FE Update 2 without running its constructors: elf 53.30 does not contain that name. This last point is our conclusion and was not tested. Destructors through `__cxa_atexit()` need newlib 53.87 **and** elf.library 54.2 or later, says the change log.[^elfinit]

**A missing shared object.** The older library ended in Guru 0100000F ([L1](../13_diagnostics/known_defects.md#l1-missing-shared-object)); with 54.5 the program ends with an error message, and the system goes on.[^missingso]

The other changes, by the change log, which calls elf.library 54.5 by the number 54.4:[^elflog]

| Version | Change |
|---|---|
| elf 53.17, 53.18 | order of unloading, crash at program exit: [From 4.0 to 4.1 Update 6](os40_to_update6.md#shared-objects-fixes-in-updates-3-4-and-5) |
| elf 53.27 | "stability fixes", no detail |
| elf 53.30 | a shared object is not loaded a second time when two paths lead to it |
| elf 53.30 | always looks for `_start()`, also when the program comes from the cache |
| elf 54.5 | up to 20 programs stay in the cache, for 300 seconds |
| elf 54.5 | a copy of the data segment no longer reads the file again |
| elf 54.5 | relocation errors in this copy are reported, not swallowed |
| elf 54.5 | no requester if `pr_WindowPtr` is −1 |
| elf 54.5 | repairs a large memory leak with programs built with clib2 or clib4 that open their ELF handle again |
| elf 54.5 | `DLOpen()` returns `NULL` for an ELF file that is not a shared object |
| newlib 53.62 | `clock_gettime()`, `posix_memalign()`, `getaddrinfo()` and others |
| newlib 53.62 | `readlink()` works for links without a target |
| newlib 53.62 | a file that is made longer is filled with zeros; before, the new part could contain random data |
| newlib 53.62 | `lround()` and `lroundf()` no longer turn every value between −1 and 1 into 0 |
| newlib 53.87 | `clock()` no longer compares times from two different epochs |
| newlib 53.87 | position after writing with `O_APPEND` and in large files corrected |
| newlib 53.87 | `setstate()` no longer writes in front of its buffer |
| newlib 53.87 | C99 formats in the `printf()` and `scanf()` families |

If a program has no `_start()`, dos.library 54.107 and later prints a note and installs a dummy ([What FE Update 2 Changed](../00_overview/update2_changes.md#behavior-that-changed-without-a-new-function)).

### Several Builds of newlib.library Under One Version

**Do not copy newlib.library from one machine to another.** Several builds carry the same version number:[^newlib]

| Package | Builds |
|---|---|
| Updates 3 and 5, FE Update 2 and its Hotfix | two: Sam boards; all others |
| Final Edition discs of 2014 | two: Sam460ex; Pegasos II and Classic |
| FE Update 3 (53.87) | three, in four files: A1222; Sam440 and Sam460, whose two files are identical; all others |

## The Loader

The loader reads the kernel and the modules from disk and jumps into the kernel; [Kicklayout and Loader](../02_boot/kicklayout_and_loader.md) describes it. Its important version is 54.2. Before it, from 53.6 on, a loader that jumped into the kernel without flushing the caches caused the boot failures on Pegasos II and AmigaOne. Whether 53.8, the loader of every X5000 that was never updated, has the same fault is not known; the log names only those two machines. Its code does have a slip in the cache handling before the jump, read in the disassembly and without a known effect on a board: [What the Loader Does to the Caches](../02_boot/loader_contract.md#what-the-loader-does-to-the-caches). For 53.5 and 53.8 no changes are stated, and for 54.3 the log has only one common entry with exec, in which nothing refers to the loader by name.[^loader]

| Version | Release | Files for |
|---|---|---|
| 53.5 (27.6.2011) | Update 3; FE discs of 2014, see below | AmigaOne, Pegasos II, Sam440, Sam460 |
| 53.8 (26.4.2016) | FE disc for the X5000 | X5000 |
| 54.2 (7.5.2020) | FE Update 2 | also X1000, X5000 |
| 54.3 (25.4.2022) | FE Update 3 | the same |

Loader 53.5 is also on the Final Edition discs for the Sam460 and the Pegasos II.

According to its change log, 54.2 brought these other changes:

- It accepts read-only data modules.
- It hands the device tree, the description of the hardware that the firmware provides, directly to the kernel.
- It aligns sections to 4 KB instead of 64 KB, and on the Sam boards it rounds their sizes to whole megabytes. The first makes the file smaller, the second saves entries in the TLB, the address cache of the MMU.
- It corrects the size of the MMU table on the X5000 and A1222.
- It prints no debug output on the X1000 and Pegasos II.

What stands before the loader in each release, U-Boot, amigaboot and their counterparts on the other machines, is in [Firmware and Hardware by Release](firmware_and_hardware_by_release.md).

Classic Amigas have no loader file. There the command `C:BootLoader` does the work, a 68k program: 52.4 with 4.0, 53.1 with 4.1 Update 2 and the Final Edition, 53.2 (14.6.2016) with FE Update 1.

## Shell Commands

Many commands of FE Update 2 were changed mainly to accept long names and paths, among them `FileSize`, `Search` and `SetDate`. The Shell itself is unchanged since 2013; its language and limits are in [Shell and Scripts](../05_dos/shell_and_scripts.md).[^commands]

### Errors in Commands

These commands need attention. The change logs state the first four errors as fixed, `Edit` and `AddDataTypes` in FE Update 3, the other two in FE Update 2.

- **`Edit` before 53.8 cut lines at 120 characters**, whatever `WIDTH` said. If you ever edited a file with long lines in it, look at the file again.
- **`AddDataTypes` could crash other programs** at random, MultiView for example. The same log has a second repair of this kind: datatypes.library before 54.9 corrupted memory if it was opened before `AddDataTypes` ran.
- **`Copy` before 53.13 and `Move` before 53.8 did not notice an incomplete write.** They looked only for the error value −1 and not at the number of bytes. The new versions also handle names above 107 characters and files above 4 GB.
- **`DiskChange` before 53.4 crashed at random** and overwrote memory.
- **`Assign` 54.3 of FE Update 2 has no `DISMOUNT` any more**; the option prints that it is obsolete.
- **`Info` of FE Update 2 requires the full name** of a device or volume with its colon. Check your scripts.
- **`ForEach` 53.4 of FE Update 2 still crashes** in a counted loop without `STEP`, because it reads the number through a NULL pointer. `STEP 1` avoids it ([F2](../13_diagnostics/known_defects.md#f2-foreach)).

### Command Versions

A dash means that the package does not contain the command and the older file stays.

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
| `Version` | 52.2 | 53.4 | 53.5 | 53.5 | 53.11 | 53.12 |
| `shell.kmod` | 52.5 | 53.7 | 53.9, 53.12 | 53.15 | – | – |

"FE" is the disc of 2014. `Version` is 53.7 on the X5000 disc and in FE Update 1.

An update contains only what it replaces, as the number of files in `C:` shows:

| | 4.0 | 4.1 U2 | U3 | U4 | U5 | U6 | FE X5000 | FE U1 | FE U2 | FE U3 |
|---|---|---|---|---|---|---|---|---|---|---|
| Files | 118 | 149 | 8 | 9 | 7 | 0 | 163 | 11 | 69 | 45 |

Of the 45 files of FE Update 3, 26 belong to the network stack Roadshow, `wget` included.

### New Commands

| Release | New |
|---|---|
| Final Edition | `ForEach`, `NVGetVar`, NTFS tools such as `mkntfs` and `ntfsck` |
| X5000 disc | `LhA`, `SATAControl`, `ngfcheck`, fontconfig tools such as `fc-scan` |
| FE Update 2 | `Append`, `DiskDoctor`, `eccclient`, `timestat`, `lzmadec`, `xzdec` |
| FE Update 3 | `Mirror`; from Roadshow `Online`, `Offline`, `wget` and others |

`Mirror` copies a drawer or a partition and creates the links again at the destination.

### Version Mismatches Between Change Log and Files

Read the version from the file, not from the change log. The log of FE Update 2 presents `SATAControl` 54.1 as a new command; the file in the archive is 54.3, and a `SATAControl` was already on the X5000 disc. In FE Update 3 the two disagree for three modules of this article: elf.library is 54.5 and not 54.4, `AddDataTypes` 54.4 and not 54.5, `Date` 53.11 and not 53.12. Whether the fixes named for the higher numbers of the two commands are in the files is not known. The full list is in [Final Edition Update 3](update3.md#version-mismatches-between-change-log-and-files).[^logversions]

## RAM:, ENV: and APPDIR:

The Final Edition rewrote the RAM disk, and ram-handler 54.24 of FE Update 2 changed it again in ways that a program can notice. All this is from the change log of FE Update 2:[^ram]

- **Some names and links are refused.** A program that creates a name with a colon or slash, or a hard link that would make a loop, now gets an error.
- **More change notifications.** Setting a date, owner or protection always sends one, even if the value stays the same. A program that watches `RAM:` can therefore wake up more often than before; that is our conclusion.
- **Less memory.** An empty file no longer keeps a whole block. Blocks can be up to 4 MB large and are rounded to the page size.
- **`Inhibit()` works every time**, not only sometimes.

**Do not test 64-bit file code in `RAM:`.** The seek beyond 4 GiB ([F1](../13_diagnostics/known_defects.md#f1-ram-disk-and-4-gib-offsets)) was not touched.

| Handler | 4.0 | 4.1 U2 | U3 | FE | FE U1 | FE U2 |
|---|---|---|---|---|---|---|
| ram-handler | 52.2 | 53.2 | 53.3 | 53.171 | 53.172 | 54.24 |
| env-handler | 52.2 | · | · | 54.5 | · | 54.18 |
| `L:appdir-handler` | – | – | – | – | – | 54.17 |

A dot means that the older file stays. FE Update 3 has no new ram-handler. env-handler reports a DOS type of its own, `ENV\1`, since 54.18, as the change log states; it, too, now refuses names with a colon or slash. The appdir-handler offers `APPDIR:` as a virtual disk of soft links; up to dos 53.158 it was inside dos.library.

## Interface of exec.library

The rest of this article is for programmers who need the function tables. Each version of a table has a number of slots and a size in bytes, `Data.PositiveSize`, which a program can read.

No slot of exec ever moved. A program built for 52.15 finds every method at its old offset, and for seven years nothing was added either.[^execslots]

The two tables of this half as one picture, before the details:

<img src="assets/interface_slots_by_release.svg" width="1000" alt="Step lines of the slot counts over nine releases: exec stays at 244 from 4.0 to the Final Edition and rises to 250, 262 and 268; dos rises from 282 over 293, 300, 307 and 310 to 313, falls to 309 in FE Update 2 and reaches 319 in FE Update 3">

*exec is flat until 2016 and then grows with each FE update. dos grows with every release; the one step down, in FE Update 2, removes four reserved slots and no function.*[^slotpicture]

| exec | Release | Slots | Size |
|---|---|---|---|
| 52.15 to 53.70 | 4.0 Classic to FE | 244 | 1036 |
| 53.89 | FE Update 1, X5000 disc | 250 | 1060 |
| 54.28, 54.30 | FE Update 2, Hotfix | 262 | 1108 |
| 54.57 | FE Update 3 | 268 | 1132 |

The slot count includes `Obtain`, `Release`, `Expunge` and `Clone`; the size includes the 60 bytes of `struct InterfaceData`.

New slots always came at the end:

| Since | New slots |
|---|---|
| 53.89 | `AttemptSemaphoreWithSignal`, `AttemptSemaphoreSharedWithSignal` |
| 53.89 | `GetTaskAttrs`, `GetTaskAttrsTags` |
| 53.89 | `OBSOLETEMutexObtainDisable`, `OBSOLETEMutexReleaseEnable` |
| 54.28 | `FindResidentTagList`, `FindResidentTags` |
| 54.28 | `Private30` to `Private37` |
| 54.28 | `GetSystemInfo`, `GetSystemInfoTags` |
| 54.57 | `Private38` to `Private41` |
| 54.57 | `SetTaskAffinity`, `SetTaskAffinityTags` |

### Slots Without a Function in exec

Some slots lead nowhere, and until FE Update 2 that could be fatal:[^emptyslots]

| Slots | Versions | What happens |
|---|---|---|
| `AllocAbs`, `ObtainQuickVector`, `OwnerOfMem` | all | empty in every release |
| `Expunge`, `Clone`, three obsolete slots | up to 53.89 | `NULL`: a call jumps to address 0 |
| the same five | from 54.28 | common stub, returns 0 |
| `ReallocVec` | all | never did anything |

`ReallocVec` was an empty function of its own up to 53.89, and then became the common stub.

### Slots That Prepare for Several Cores

The newest slots of exec look like preparations for more than one core. That is our reading. For a program of today they do nothing useful:[^cores]

| Slots | Versions | What they do |
|---|---|---|
| `Private30` to `Private37` | 54.28 to 54.57 | nothing; meant for reader-writer locks |
| `Private38` to `Private41` | 54.57 | the same as `Forbid()`, `Permit()`, `Disable()`, `Enable()`, with one exception |
| `SetTaskAffinity` | 54.57 | one instruction, `blr`, which returns at once |

In the debug kernel, `Private30` to `Private37` print their name at debug level 20; they do nothing else. The change log of FE Update 2 names eight functions for reader-writer locks, as many as there are slots, and calls most of them stubs. It lists `RWLockAttemptRead()` and `RWLockObtainRead()` as added functions, but there is no code behind these either. **FE Update 3 did not fill them.**

`Private38` to `Private41` are called `ForbidLocal`, `PermitLocal`, `DisableLocal` and `EnableLocal` in the debug kernel. They lead to the ordinary functions. The exception: if bit 0 (`1<<0`) of the argument is set, the last three only change the nesting counter in ExecBase.

Three documents support our reading. The change log of FE Update 2 speaks of a multicore scheduler, of spinlocks and of time bases that are synchronized between all cores. The autodoc says that `SetTaskAffinity()` does nothing on a system with one core. And the tool documentation of FE Update 3 describes the commands `coredemo`, `corestat` and `mutextest` for an "X5000 multicore only" kernel. The released X5000 kernel does not offer these commands, and the change log of FE Update 3 mentions none of the slots that are new in 54.57.

### utility.library

utility.library lives in the kernel file. Its `main` interface grew twice:[^execslots]

| Kernel | Slots | New |
|---|---|---|
| up to 53.34 | 64 | – |
| 53.70, 53.89 | 76 | `Strlen()` and eleven Unicode functions |
| from 54.28 | 78 | `SortList()`, `SortMinList()` |

## Interface of dos.library

A slot of dos.library can be there before its function. `NameFromPort` and `SameFH` have a slot in dos 53.58 and code from 53.76 on, and several others came the same way. The [minimum versions](#minimum-versions-of-dos-functions) above are therefore the safe test.[^dosslots]

| dos | Release | Slots | Size |
|---|---|---|---|
| 52.22 | 4.0 Classic | 282 | 1188 |
| 53.48 | 4.1 Update 2, Kickstart drawer of the disc | 289 | 1216 |
| 53.58 | 4.1 Update 2, installed | 293 | 1232 |
| 53.76 | Update 3 | 300 | 1260 |
| 53.90 | Update 4 | 307 | 1288 |
| 53.112 | Update 5 | 310 | 1300 |
| 53.157, 53.158 | FE, FE Update 1 | 313 | 1312 |
| 54.107, 54.112 | FE Update 2, Hotfix | **309** | 1296 |
| 54.136 | FE Update 3 | 319 | 1336 |

This table shows when a slot got a real function. Update 5 added three slots, but no function:

| dos | Slots that got a real function |
|---|---|
| 53.48 | `AddBuffers` (was `NULL`) |
| 53.58 | `LockTagList`, `LockTags`, `GetPID`, `FlushVolume` |
| 53.76 | `SameFH`, `Serialize`, `NameFromPort`, `DevNameFromPort` |
| 53.76 | `ObtainConsoleData`, `ObtainConsoleDataTags`, `ReleaseConsoleData`, `PRIVATEDoPkt32` |
| 53.90 | `LockRecord` and `UnLockRecord` with 64-bit offsets |
| 53.90 | `IsFileSystemPort`, `InhibitPort`, `FormatPort`, `SerializePort`, `FlushVolumePort` |
| 53.157 | `FileHandleScan`, `GetFileSystemVectorPort`, `ResolvePath`, `WriteProtectVolumePort` |
| 54.107 | `StartPart`, `DoPkt64`, `AsyncIO`, `AsyncIOTags` |
| 54.107 | `WaitForChildExit`, `CheckForChildExit`, `DupCmdPathList` |
| 54.136 | `GetContext`, `SetContext`, `GetFinalData`, `SetChildPID` |
| 54.136 | `GetCliEpilog`, `SetCliEpilog`, `RelativePath`, `SubLock` |
| 54.136 | `HexToLongLong`, `StrToLongLong` |

### Why the Interface Became Shorter

53.158 has 313 slots and 54.107 only 309, yet no function was lost. The last slots of both versions are reserved entries that lead to the stub, and 53.158 simply had four more of them. The names `GetContext` and `SubLock` appear only in SDK 54.25.[^shorter]

If a program compiled with that SDK calls such a function on an older system, the effect depends on the version it meets:

| Running on | Call of `SubLock()` |
|---|---|
| 53.158 | alert 0x000C8007 from the stub |
| 54.112 | reads an address from memory **behind** the table; undefined |
| 54.136 | works |

The middle row is the dangerous one, because the older version at least tells you. A run-time check has to compare both the version and `Data.PositiveSize`. An example is in [What FE Update 2 Changed](../00_overview/update2_changes.md#a-test-at-run-time).

### Stubs in Three Versions of dos.library

A stub is a function that stands in a slot without doing the work. In 53.158 it raises an alert, `Alert()` with 0x000C8007; in 54.112 and 54.136 it returns 0. Which methods are concerned:

| Version | Named methods that are stubs | Named methods behind the end of the table |
|---|---|---|
| 53.158 | 14, from `StartPart` to `SubLock` | none |
| 54.112 | `GetContext`, `SetContext`, `GetFinalData`, `SetChildPID` | `GetCliEpilog`, `SetCliEpilog`, `RelativePath`, `SubLock`, and the two number functions |
| 54.136 | none | none |

The remaining stubs are reserved slots; in 54.136 they are `Expunge`, `Clone` and ten reserved slots.

## Interfaces of elf.library and newlib

| Module | Version | Slots of `main` |
|---|---|---|
| elf | 52.4 to 53.30 | 33 |
| elf | 54.5 | 34 |
| newlib | 52.38 to 53.19 | 885 |
| newlib | 53.30 | 910 |
| newlib | 53.62 | 917 |
| newlib | 53.87 | 1078 |

The new slot of elf.library is `GetSOHandles`. The autodoc gives V53.42 for it, but 53.30 of FE Update 2 does not have it.

You do not have to test newlib yourself: the version that each function needs is recorded in the program, see [C Runtimes](../12_toolchain/c_runtimes.md#a-version-for-every-function).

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
- [What FE Update 2 Changed](../00_overview/update2_changes.md)
- [Known Defects](../13_diagnostics/known_defects.md)
- [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md)
- [Interface Catalog](../15_references/interface_catalog.md)

[^improved]: Entries marked "log": ChangeLog of FE Update 2 under Exec, elf.library and ram-handler; of FE Update 3 under elf.library and newlib.library. The log of the full FE Update 2 archive contains the hotfix and gives only the last versions, exec 54.30 and dos 54.112; what the log of the hotfix does not list is assigned here to 54.28 and 54.107. `GetSystemInfo()`, the dos functions of 54.107 and 54.136 and the switch of `CopyMem()` were tried on the emulated X5000; the other entries marked "checked" were read by comparing the files of two releases. For the elf.library rows, strings of the FPU patcher and the section and tag names are in the files.
[^fixed]: Change logs: FE Update 2 under Exec (BlizzardPPC), loader and dos.library; its Hotfix under Exec, dos.library and newlib.library; FE Update 3 under dos.library and newlib.library. Shared objects: read-me files of Updates 4 and 5. `MutexAttempt()`, the semaphore and `GetMemoryAttrs()` were also found in the code; `GetMemoryAttrs()` was tested with 53.89, 54.30 and 54.57, `ChangeMode()` with dos 53.158, 54.112 and 54.136. For the unloading of shared objects the code supports the claim. In `RemTask()` the cleanup function did change. The four years on Classic are our conclusion from the version numbers.
[^broken]: K1 and K2 by comparing the code: `PageGet`, `PageMap` and `PageUnmap` differ between 54.30 and 54.57 only in addresses and branch hints, the two functions of K2 not at all. The 54.57 debug kernel also hung once in a circle of the same family as K1, between the backend lock and an allocator lock. K3 and F1 tested in all three versions. K4 read in 54.30 and 54.57, crash seen in 53.89 and 54.57. K7 read in all three; page 0 was overwritten in a test with 54.57, and the same kind of test hung 53.89 and 54.30 once each. All runs on the emulated X5000; its kernels 53.89 and 54.30 carry a patch of the pager and the alert code, 54.57 was changed only where the emulator lacks hardware.
[^traps]: The requester and the removal of the `APPDIR:` code are stated in the change log of FE Update 2 under dos.library, ADDR24 in that of FE Update 3 under elf.library. The loss of `APPDIR:` is our conclusion. For K8 and K9 see Known Defects.
[^hotfix]: ChangeLog of the Hotfix, entries Exec 54.30 and dos.library 54.112. In the two kernels, two functions differ in structure and one constant differs. The missing `Permit()` is at 0x0105988C in 54.28; that other tasks stand still until the caller waits follows from the nesting count. Unmapped memory: 53.89 returned 0 for five addresses, 54.30 and 54.57 returned 0x400 for the same five on the emulated X5000. Attribute names from SDK `exec/memory.h`.
[^copymem]: ChangeLog of FE Update 3 under Exec. Disassembly of kernel 54.57 for the X5000, 0x0100389C, including the switch and the meaning of the letters. Commands from the FE Update 3 archive, `Documentation/Kernel/Tools/eccclient.readme`; purpose and "blocking" from `fsldmares.doc/CopyMemDMA`. That `S:User-Startup` keeps the setting is our conclusion.
[^residents]: Version strings and code of the kernel files. X5000 values for FE Update 1 come from its disc of 28.11.2016. The Sam boards also use separate modules for I2C and other chips. The loss of DMA on the X1000 is our conclusion. `MODULE` line and warning: ChangeLog of FE Update 2, pasemi_dma.resource and Kicklayout.
[^otherkernel]: ChangeLogs under Exec: 53.89 in that of FE Update 1, 54.28 in that of FE Update 2 (there as 54.30), 54.57 in that of FE Update 3.
[^slotpicture]: Drawn from the two slot tables of this article, [exec](#interface-of-execlibrary) and [dos](#interface-of-doslibrary).
[^execslots]: Read from the kernel files; names from `interfaces/exec.h` of the SDKs 53.24, 53.34, 54.16 and 54.25. SDK 53.30 declares the same 244 slots as 53.24.
[^emptyslots]: Disassembly of the X5000 kernels; autodoc `exec.doc/SetTaskAffinity`. The missing commands were tried on the emulated X5000 with 54.57.
[^cores]: Code of the slots: disassembly of the X5000 kernels. ChangeLog of FE Update 2 under Exec; it has `RWLockObtainRead()` in both lists, as a function and as a stub.
[^dosslots]: Read from the module files; for 53.158, 54.112 and 54.136 the addresses in the slots were also read in running systems. Minimum versions from `dos.doc`.
[^shorter]: `interfaces/dos.h` of four SDKs. The header of SDK 53.30, the one for the Final Edition, declares 306 slots: it knows `WriteProtectVolumePort()` and leaves out the last seven of the library. The headers of SDK 53.34 and 54.16 have exactly 309 slots and call the last ones "Reserved".
[^threeversions]: The same program on the emulated X5000 under each version. Results of `SubLock()`: `dos.doc/SubLock`.
[^dosbehavior]: ChangeLogs of FE Update 2, its Hotfix and FE Update 3, each under dos.library. That 54.112 refused read-only pages is concluded from the entries of the Hotfix and of FE Update 3 for `Memory_Readable()`. The work of 53.90 and the early opening of elf and hunk were read in the code, the new names in the header. 54.112 has three new helper functions named `do_fall_forward_…`, 54.136 the message "called by task".
[^elfinit]: ChangeLog of FE Update 3 under elf.library and newlib.library; section names in the files elf.library 53.30 and 54.5. The dummy `_start()` of 53.30 is a string of dos.library and was seen in the boot log.
[^elflog]: ChangeLogs under elf.library and newlib.library: elf 53.27 in that of FE Update 1, elf 53.30 and newlib 53.62 in that of FE Update 2, elf 54.5 and newlib 53.87 in that of FE Update 3. The search for `_start()` is listed for 53.30 and again for 54.5. For 53.17 and 53.18 see the linked article.
[^missingso]: Two test programs with a missing object on the emulated X5000 with elf 54.5. The change log states the repair; the old library was not run with the same programs.
[^newlib]: Read from the module files of each package.
[^loader]: Version strings of the files; ChangeLog of FE Update 2 under Kickstart, loader 54.2, which says "Cyrus" for the board of the X5000 and "Tabor" for that of the A1222; ChangeLog of FE Update 3 under Exec.
[^commands]: Version strings of the files, counted in the common part of each package. `Edit`, `AddDataTypes`, datatypes.library and `Mirror` as stated in the ChangeLog of FE Update 3; `Copy`, `Move`, `DiskChange`, `Assign`, `Info` and the long names in that of FE Update 2 under AmigaDOS; `ForEach` was read in the code and tried.
[^logversions]: ChangeLog against version strings in the archives of FE Update 2 and of FE Update 3 (17.10.2025).
[^ram]: Versions from the files. Changes from the ChangeLog of FE Update 2: ram-handler 54.24 under RAM Disk, env-handler 54.18 under Kickstart, appdir-handler 54.17 under Handlers.
