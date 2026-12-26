[← Home](../README.md) · [Diagnostics](README.md)

# Known Defects — Kernel, Libraries, DOS, Network, USB, Graphics

<!-- type: reference -->

> **Applies to**: AmigaOS 4.1 Final Edition on the X5000: a system disk of 2021 with kernel 53.89, FE Update 2 with its hotfix (kernel 54.30) and FE Update 3 (kernel 54.57); a few entries also on other machines, as named there

## Overview

This is a list of 39 defects in modules of AmigaOS 4.1 and in some drivers and libraries that are used with it. It answers one question: is it my program or the system? Each entry gives the affected versions, the symptom, a way round where one is known, and the cause as far as it was found. Every entry rests on a disassembly, a reproducible test, or a hang whose locks were examined; rumors and forum reports without a cause are not here. Which release brought a defect and which one removed it is in [Regressions](../16_updates/regressions.md); how to read a crash report is in [Reading Crash Logs](crash_logs.md).

## Find by Symptom

| What you see | Look at |
|---|---|
| The whole desktop freezes, no error | [K1](#k1-deadlock-in-the-pager) |
| A crash report breaks off, then everything freezes | [K2](#k2-alert-with-the-memory-lock-held), [K10](#k10-zero-bytes-of-executable-memory), [L1](#l1-missing-shared-object) |
| The machine stands still while a large file is written to `RAM:` | [K7](#k7-extended-memory-when-no-page-is-left) |
| `RAM:` no longer answers | [F9](#f9-hard-links-in-the-root-of-ram) |
| Data are lost | [F3](#f3-smartfilesystem-above-2-tib) on large disks, [F6](#f6-ngfs-loses-changes-at-dismount) and [F8](#f8-ngfcheck-repairs-only-a-part) on NGFS volumes |
| Success is reported, the result is wrong | [N3](#n3-service-names-in-getaddrinfo), [N1](#n1-name-functions-without-code), [F1](#f1-ram-disk-and-4-gib-offsets), [G3](#g3-negative-offsets-in-compositing) |
| Crash with `ip` 0x00000000 | [K8](#k8-program-exceptions-jump-to-address-0), [K6](#k6-crash-report-cut-off), [G4](#g4-forced-software-composition) |
| The crash report contradicts itself | [K5](#k5-wrong-statements-in-crash-reports) |
| Input is dead and windows can no longer be opened, but the log has a crash of input.device | [I1](#i1-nested-lockscreen) |
| Keyboard and mouse work only with the simple drivers, other USB devices do not | [U1](#u1-long-lines-in-usb-driver-descriptions) |
| Generated code misbehaves | [K11](#k11-cachecleare-for-generated-code) |
| Calculations round differently from run to run | [K12](#k12-start-values-of-the-floating-point-registers) |
| The kernel log of an X5000 has `l2csr0 = 0x00000002` in its line "old registers"; no other symptom is known | [L3](#l3-loader-writes-a-cache-bit-to-the-wrong-register) |
| Garbage instead of the mouse pointer | [G1](#g1-pcigraphicscard-loses-the-start-of-video-memory) |
| The picture freezes while the processor runs; a 3D window stays black; wrong colors or textures in 3D; no sound; WAV files do not open | [Graphics, 3D and Sound Defects](graphics_3d_sound_defects.md#find-by-symptom), an index of the defects that other articles describe |
| The pointer moves, but no new program starts | not a defect of its own: [Diagnosing Hangs, class G](diagnosing_hangs.md#class-g-new-programs-do-not-start) |
| A driver of your own misbehaves | [Defects That Concern Driver Code](#defects-that-concern-driver-code) |

## How to Read an Entry

Three X5000 systems were examined, and the entries name them by the version of their kernel:

| Kernel | System |
|---|---|
| 53.89 | the system disk of 2021, with the kernel of FE Update 1 |
| 54.30 | FE Update 2 with its hotfix |
| 54.57 | FE Update 3, the newest |

Below the heading of each entry stands a line with three facts.

**Affected** names the module and the versions in which the defect was found. Other versions were not examined unless the text says so.

**Real hardware** says what the entry means for your board. None of these defects was reproduced on a real one; the tests ran on emulated machines.[^systems] The words mean:

- **code**: the fault is visible in the machine code and does not depend on the emulator. It exists on a real machine, however often it strikes there.
- **likely**: nothing in the test depends on the hardware, but the cause was not found.
- **unknown**: the emulator or the test set-up could have contributed.
- **not expected**: the trigger comes from the emulator.

**State** tells whether an update repaired it. "Open" means present in the newest version named under "Affected". "Unchanged file" means that FE Update 3 does not contain the module, so the defect stays by necessity, without a new test.

In the quoted logs, `IP` or `ip` is the address of the instruction that failed, `LR` the address to which the current function returns, and `DAR` the address that the instruction tried to read or write. The *Grim Reaper* is the part of the system that reports a crash, in a window and on the serial port.

Addresses are *link addresses*, the ones a disassembler shows for the module file. In a running X5000 the code of the kernel lies 0x007FFF80 higher ([Relocation](../02_boot/kicklayout_and_loader.md#relocation)); for any other module, the table that maps an address in memory to its file is described in [The Loader Contract](../02_boot/loader_contract.md#one-entry-of-the-module-table). A *stock* kernel is the file `kernel`, a *debug* kernel the file `kernel.debug`, which checks and logs more.

## All Defects

The letter names the area: K kernel, L loader and libraries, F files and DOS, N network, U USB, I input, windows and locale, G graphics.

| ID | Module | What goes wrong | State |
|---|---|---|---|
| [K1](#k1-deadlock-in-the-pager) | kernel | the whole desktop freezes | open |
| [K2](#k2-alert-with-the-memory-lock-held) | kernel | one bad `FreeVec()` can freeze the system | open |
| [K3](#k3-interrupt-chains-do-not-stop) | kernel | result 1 of an interrupt server does not end the chain | open |
| [K4](#k4-extended-memory-policies) | kernel | `Map()` crashes in the kernel | open |
| [K5](#k5-wrong-statements-in-crash-reports) | kernel | the crash report calls a store a load, offsets are wrong | partly fixed |
| [K6](#k6-crash-report-cut-off) | kernel | no stack trace after a jump to address 0 | fixed in 54.30 |
| [K7](#k7-extended-memory-when-no-page-is-left) | kernel | a file that fills `RAM:` stops the machine | open |
| [K8](#k8-program-exceptions-jump-to-address-0) | kernel | an illegal instruction ends in a jump to address 0 | fixed in 54.57 |
| [K9](#k9-return-from-a-trap-handler) | kernel | the task dies after its trap handler returned | open |
| [K10](#k10-zero-bytes-of-executable-memory) | kernel | `AllocVecTags()` with size 0 crashes | fixed in 54.30 |
| [K11](#k11-cachecleare-for-generated-code) | kernel | `CacheClearE()` writes back only one cache line | open |
| [K12](#k12-start-values-of-the-floating-point-registers) | kernel | a new process has a foreign rounding mode | open |
| [K13](#k13-performancemonitorresource) | performancemonitor.resource | three functions do something else than promised | open |
| [L1](#l1-missing-shared-object) | elf.library or SetPatch | a missing shared object ends in Guru 0100000F | stated as fixed |
| [L2](#l2-libzso1-is-missing) | system disk of 2021 | Python does not start | fixed |
| [L3](#l3-loader-writes-a-cache-bit-to-the-wrong-register) | `Kickstart/loader` 53.8 | L2CSR0 gets a value meant for L1CSR1, the instruction cache is not invalidated | read in code; later loaders not examined |
| [F1](#f1-ram-disk-and-4-gib-offsets) | ram-handler | a seek beyond 4 GiB ends at a wrong position | open |
| [F2](#f2-foreach) | `C:ForEach` | crash in a counted loop without `STEP` | open |
| [F3](#f3-smartfilesystem-above-2-tib) | SmartFilesystem 1.293 | writes to the wrong blocks: **data loss** | open |
| [F4](#f4-other-limits-above-2-tib) | mounter.library, usbdisk.device | wrong partition geometry, read errors | open; USB not retested |
| [F5](#f5-relative-soft-links-in-the-root-of-ram) | dos.library, ram-handler | a relative soft link cannot be opened | fixed in FE Update 2 |
| [F6](#f6-ngfs-loses-changes-at-dismount) | NGFileSystem | a file is missing after a dismount: **data loss** | open |
| [F7](#f7-ngfs-with-an-invalid-root-directory) | NGFileSystem | every program that touches the volume crashes or waits | open |
| [F8](#f8-ngfcheck-repairs-only-a-part) | `C:NGFCheck` | used blocks stay marked as free: **data loss** later | open |
| [F9](#f9-hard-links-in-the-root-of-ram) | ram-handler | a hard link in the root crashes and blocks `RAM:` | open, new in FE Update 2 |
| [F10](#f10-waitforchildexit-misses-the-end-of-a-child) | dos.library | `WaitForChildExit()` waits without a limit | stated as fixed |
| [N1](#n1-name-functions-without-code) | bsdsocket.library | `getaddrinfo()` reports success without a result | fixed in FE Update 3 |
| [N2](#n2-network-interface-added-again) | bsdsocket.library | crash or endless loop in `ping` | open, 4.370 not tested |
| [N3](#n3-service-names-in-getaddrinfo) | bsdsocket.library | a service name gives port 0 | open, new in FE Update 3 |
| [U1](#u1-long-lines-in-usb-driver-descriptions) | usbsys.device | an icon in a system drawer crashes the USB stack | open, new in FE Update 3 |
| [U2](#u2-hidusbfd-without-nonvolatilelibrary) | hid.usbfd | the driver crashes without `nonvolatile.library` | open, new in FE Update 3 |
| [I1](#i1-nested-lockscreen) | intuition.library | input.device crashes, no window opens or closes | open |
| [I2](#i2-catalogs-in-utf-8) | locale.library | `OpenCatalog()` crashes when asked for UTF-8 | open |
| [I3](#i3-mouse-axes-in-amigainput) | Generic_Mouse.driver | movements of both axes are added to X | open |
| [I4](#i4-getinterface-on-keyboarddevice) | keyboard.device | `GetInterface()` returns 0xFFFFFFFF, not NULL | open |
| [G1](#g1-pcigraphicscard-loses-the-start-of-video-memory) | PCIGraphics.card | garbage instead of the mouse pointer | open |
| [G2](#g2-atiradeonchip-and-pci-addresses) | ATIRadeon.chip | crash at start with kernel 53.89 | open, no effect expected from 54.30 on |
| [G3](#g3-negative-offsets-in-compositing) | ATIRadeon.chip | `CompositeTags()` succeeds and draws nothing | open |
| [G4](#g4-forced-software-composition) | graphics.library | crash with `COMPFLAG_ForceSoftware` | 54.256 passed a simple test |

The picture sorts the same 39 entries by what they do to the machine, so that the dangerous ones stand out from the merely annoying:

<img src="assets/defects_by_effect.svg" width="1000" alt="Grid of seven areas and four effects: K1, K2, K7, K10, L1, L2, F7, F9, U1, I1, I2 and G2 stop the system or a shared part; F3, F6 and F8 lose data; K4, K8, K9, K13, F2, F10, N2, U2 and G4 crash one program or driver or make it wait; the other 15, L3 among them, give wrong results or reports">

*The left column is the one that costs a session: 12 entries, and only three of them are repaired or stated as repaired. Data loss occurs only in the row of files and DOS. Which release brought or removed an entry is drawn in [Regressions](../16_updates/regressions.md).*[^map]

## Kernel

### K1: Deadlock in the Pager

**Affected**: kernel 53.89, 54.30, 54.57 · **Real hardware**: code · **State**: open in all three; a patch exists for the emulator

The whole desktop freezes without an error message. The first visible sign is often dead keyboard and mouse input, which looks like a USB problem. The typical trigger is commands that start and end in Shells.

What to do: allocate once and reuse, and keep worker processes alive. [Diagnosing Hangs](diagnosing_hangs.md) shows how to recognize the defect in a log.

**Cause.** The functions that map and unmap pages take two locks in opposite orders. If one task allocates a stack while another frees one, both wait forever, and every task that later needs memory joins them.

**How often.** Under emulation, 53.89 hung in 8 of 12 test boots and 54.30 in about one of 8 to 10 cold boots. A kernel that always takes the page lock first hung in 0 of 16. On a real board the hang should be rarer, because the emulator's clock runs too fast in relation to its instructions, which makes the race more frequent. The order of the locks is the same.[^k1]

**In FE Update 3.** The lock orders of `PageGet`, `PageMap` and `PageUnmap` are unchanged, and 54.57 hung once too, without any patch, while a program filled a file in `RAM:` and another task was being created. That hang used another pair of locks of the same layer. 53.89 and 54.30 contain the same two orders:

| Task | Holds | Waits for |
|---|---|---|
| the program, while it allocates pages for an extended memory object | backend lock | lock of the page descriptor allocator |
| the task that starts a new process | lock of the page descriptor allocator | backend lock |

The first task takes the backend lock at 0x010652E4 and asks the allocator at 0x01065324 (stock 54.57). The second one finds the allocator empty. To grow, it calls `PageMap`, which takes the backend lock.

The mechanism is explained step by step in [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md#hang-1-page-lock-against-backend-lock) and [The known deadlock](../03_exec/virtual_memory_pager.md#the-known-deadlock).

### K2: Alert with the Memory Lock Held

**Affected**: kernel 53.89, 54.30, 54.57 · **Real hardware**: code · **State**: open in all three; patch as for K1

One wrong pointer in one program can stop the machine. The program frees an address that lies in a memory area but has no page. A crash report begins and breaks off, and then everything freezes. These are the last lines on the serial port:

```text
Kernel command line: serial

Registers pointing to code:
```

The first line belongs to the crash report, which prints the command line of the kernel on its way; the machine did not restart.

What to do: find the bad free. Set pointers to NULL after freeing, see [Memory](../03_exec/memory.md).

**Cause.** `FreeVec()` answers such an address with `Alert(AN_BadFreeAddr)`, number 0x0100000F. Two kernel functions raise this alert while they hold the **VM area lock**, the semaphore of the memory areas that every allocation takes first (other articles say memory lock; it is the lock at ExecBase + 652, + 32 of the [lock table](../03_exec/kernel_locks_and_deadlocks.md#lookup-identifying-a-lock), not the memory mutex). The alert suspends the task, the semaphore stays taken, and the next task that allocates memory waits forever. The report stops because the reporter needs the same semaphore. More on the locks: [An Alert Under a Lock](../03_exec/kernel_locks_and_deadlocks.md#hang-2-an-alert-under-a-lock).

The sequence shows why one bad free is enough, and why the report that would explain it never arrives:

```mermaid
sequenceDiagram
    participant P as Program
    participant K as Kernel
    participant M as VM area lock
    participant R as Crash reporter
    participant O as Other tasks
    P->>K: FreeVec(address without a page)
    K->>M: obtain
    activate M
    K->>K: Alert(AN_BadFreeAddr)
    Note over P,K: the alert suspends the task,<br/>the semaphore stays taken
    K->>R: report the alert
    R->>M: obtain
    Note over M,R: never granted: the report<br/>breaks off in the middle
    O->>M: obtain, for their next allocation
    Note over M,O: never granted: the system freezes<br/>task by task
    deactivate M
```

In a test with 54.57, Workbench, a file system and five other tasks soon waited, directly or in a chain, for the VM area lock that the suspended program held. The observed cases are frees of a garbage address. A second `FreeVec()` of one block should take this path too if its page is already gone; that was not tested.[^k2]

### K3: Interrupt Chains Do Not Stop

**Affected**: kernel 53.89, 54.30, 54.57 · **Real hardware**: code · **State**: open

Several interrupt servers can share one interrupt; the kernel calls them one after the other. The autodoc says that a server that returns 1 ends the processing of the chain. It does not. In the tests the next server was called every single time, with all three kernels, and the code shows why: one function walks the chains of all sources and never looks at the result.[^k3]

What to do: each server must examine its own hardware and tolerate calls for nothing. Whether the code or the documentation is wrong is a matter of opinion; for the author of a driver only the behavior counts. Details: [Interrupts and exceptions](../03_exec/interrupts_and_exceptions.md).

### K4: Extended Memory Policies

**Affected**: kernel 53.89, 54.30, 54.57 · **Real hardware**: code · **State**: open

An *extended memory object* is memory without a fixed address, which a program sees through a window ([Virtual Memory and Pager](../03_exec/virtual_memory_pager.md)). Its policy says when it gets its pages. With `EXTMEMPOLICY_ACCESS` alone, `Map()` crashes in the kernel, with DAR 0x0000000C, in 54.57 as well.

What to do: use `EXTMEMPOLICY_DELAYED`. `EXTMEMPOLICY_IMMEDIATE` works too; the object was mapped, written and unmapped.

**Cause.** `Map()` allocates missing pages only if the policy is DELAYED. If a page is missing under another policy, it goes on with a NULL pointer and stores to offset 12 of it, in supervisor mode.[^k4]

### K5: Wrong Statements in Crash Reports

**Affected**: kernel 53.89, 54.30, 54.57 · **Real hardware**: code · **State**: the wrong "load" is fixed in 54.30, the rest is open

The report itself contains errors, and they send you in the wrong direction:

- **A store is called a load.** "Access was a load operation" is printed also if the instruction is a store. The kernel 53.89 tests the wrong bit. Fixed in 54.30.
- **Two reasons at once.** "Access not allowed by page protection" is printed together with "Page not found", which cannot both be the reason. The same in 54.57.
- **Offsets are too small.** The number after "section n @" is too small by 4 with 53.89. With 54.30 and 54.57 it is too small by 4 or, where the report says "section **0**", by 0x24. For `C:ForEach` it said "0xB68", and the instruction is at 0xB8C.
- **A caller is missing.** The function that called the kernel, or that called the crashed function, can be missing in the full stack trace, while the kernel's "Temporary stack trace" shows it.

What to do: compare the instruction words in the report with your disassembly before you trust an offset. How to work with such a report: [Reading crash logs](crash_logs.md).[^k5]

### K6: Crash Report Cut Off

**Affected**: kernel 53.89 · **Real hardware**: likely · **State**: fixed in 54.30 (FE Update 2)

After a jump to address 0 the crash report has no disassembly and no stack trace. This happened in four of four such jumps.

What to do: the registers are printed before the report stops; LR shows where the wrong call was made.

**Cause.** If the instruction pointer is not a readable address, the reporter reads from it to disassemble and causes a second exception. The kernel notices the recursion and stops the report. 54.30 says "No Disassembly (ISI)" instead and goes on with registers, stack trace, the code around LR and the task lists. The change log of FE Update 2 does not mention the repair.[^k6]

### K7: Extended Memory When No Page Is Left

**Affected**: kernel 53.89, 54.30, 54.57 · **Real hardware**: code · **State**: open in all three

A program writes a large file to `RAM:`, and the memory runs out. You would expect the error "disk full". Instead the machine stands still. There is no Grim Reaper and no error code: the program that writes gets no chance to see that the disk is full.

What to do: before you write much to `RAM:`, compare the size with `AvailMem(MEMF_ANY)` and leave a generous rest, for example 200 MB. Never grow a file in `RAM:` by `ChangeFileSize()` to a size that comes from outside without this test. For your own extended memory objects the same rule holds.

**Cause.** `ram-handler` keeps the contents of files in extended memory objects (see [K4](#k4-extended-memory-policies)), which get their memory page by page. Two functions of the kernel ask for a physical page and store the answer **without looking at it**. If no page is left, the answer is 0, and 0 becomes the physical address of the page.

At physical address 0 are the exception vectors, the code that the processor jumps to at every interrupt and system call. The first write to this part of the object overwrites them, and the next interrupt or system call ends the system.

**Seen.** With 54.57 it took about 1400 MB. The first 4 KB of memory contained zeros, as the file did, and the serial log ended with this line:

```text
[_impl_PageBackendAlloc] ***Warning: Hit high reserve (127 remaining in pool)
```

The kernels 53.89 and 54.30 hung in the same kind of test, once each. The same two places are in the kernels for all other machines, from FE Update 1 to FE Update 3; which address is hit first depends on the program.[^k7]

### K8: Program Exceptions Jump to Address 0

**Affected**: X5000 kernels 54.28, 54.30 · **Real hardware**: code · **State**: came with FE Update 2, fixed in 54.57

"Program exception" is the processor's class for illegal instructions, privileged instructions in user mode, `trap` instructions and floating-point errors (vector 0x700). A task can install a handler for them. In 54.30 the handler is not called: a program with a handler for `TRAPNUM_TRAP` and one `trap` instruction died with `ip` 0x00000000. In 53.89 the handler ran and the program went on.

The code does not ask first whether the task has a handler, so an illegal instruction in any program should end in the same way.

What to do: do not use these exceptions as a test in a program. In a crash report of 54.30 with `ip` 0, also look for an illegal instruction or a `trap`; see [Traps](../03_exec/interrupts_and_exceptions.md#handlers-for-illegal-instructions-are-broken-in-5430-and-5457).

**Cause.** The kernel looks up the handler in a table. Up to 53.89 the table was at a fixed address. In 54.28 and 54.30 a variable holds a *pointer* to the table, but the code for this vector still uses the address of the variable as if the table were there. It takes two unrelated words behind the pointer for the data and the function of the handler, and calls 0.

<img src="assets/k8_table_or_pointer.svg" width="990" alt="Kernel 53.89 goes straight to the table and the handler runs; 54.28 and 54.30 treat the pointer variable as the table and call address 0; 54.57 follows the pointer, but the return from the handler fails">

*In the middle row the kernel takes the pointer for the table itself. In the last row the handler runs, and the return from it fails, which is [K9](#k9-return-from-a-trap-handler).*

| Kernel (stock) | What the code loads | Where |
|---|---|---|
| 53.89 | address of the table: correct | 0x010030F0 to 0x01003178 |
| 54.28, 54.30 | address of the **pointer** 0x010A2108 | 0x01005DA4 to 0x01005E34 |
| 54.57 | the pointer: correct up to the call | 0x01005FF4 to 0x01006084 |

**Only the X5000 is affected.** The kernels for the other machines in the same packages take the table correctly, and they have no code like K9. On the Pegasos II and Sam460ex with 54.30, and on Classic with 53.70, handlers for a `trap`, an illegal and a privileged instruction all ran and the program went on.[^k8]

### K9: Return from a Trap Handler

**Affected**: X5000 kernel 54.57; the same code in 54.28 and 54.30 · **Real hardware**: code · **State**: open

In 54.57 the handler for a `trap` instruction runs, but the task dies when the handler returns. In our test the handler for `TRAPNUM_TRAP` returned 1, and the task was suspended:

```text
[HAL_SuspendTaskWithUpdate] Suspending 0x6DD3C930 with state=2, DAR=0x0000000D, at IP=0x01808D00, LR=0x01808D00
```

What to do: use only handlers for a data access (`TRAPNUM_DATA_SEGMENT_VIOLATION`). They use another path and work in all three kernels. To learn what the processor can do, ask `GetCPUInfoTags()` instead of trying an instruction.

**Cause.** Directly behind the call of the handler is code for another case: it skips one instruction by adding 4 to `ip` in the saved context. It expects the address of the context in r3. A branch for one special instruction jumps there with the right r3. The normal return from the handler runs into the same code, and then r3 is the **result of the handler**. With the result 1, the kernel read address 1 + 12.[^k9]

### K10: Zero Bytes of Executable Memory

**Affected**: kernel 53.89 · **Real hardware**: code · **State**: fixed in 54.30

`AllocVecTags()` with size 0 and `MEMF_EXECUTABLE` crashes in the kernel with a lock held:

```text
[_impl_ObtainSemaphore:108] *** WARNING: "Semaphore might be uninitialized", called from 0x0184B7A8
[HAL_SuspendTaskWithUpdate] Suspending 0x5BB8AC40 with state=2, DAR=0xC1E4022E, at IP=0x0181CAA8, LR=0x0182C9C4
```

The report then broke off at "Registers pointing to code:", as in K2, and the system did not recover. **54.30 and 54.57 return NULL** for every type.

What to do: test the size before the call, see [Memory](../03_exec/memory.md).

**Cause.** 53.89 does not test the size. A request that is served with whole pages then asks for 0 pages, and the kernel uses the index −1 in a table of caches. What it finds there is no semaphore. By the code, `AVT_Alignment` above 16 takes the same path; plain shared memory of size 0 gave a valid pointer.[^k10]

### K11: CacheClearE() for Generated Code

**Affected**: kernels 53.89, 54.30, 54.57 for X5000, Sam440 and Sam460 · **Real hardware**: code · **State**: open, easy way round

A program that writes machine code must call `CacheClearE()` before it runs the code. With the flag `CACRF_ClearI` alone, the call writes back only the first cache line, and the CPU may execute old instructions. A code generator can then work for short functions and fail for a longer one, if its later lines are still only in the data cache.

What to do: pass `CACRF_ClearD | CACRF_ClearI`. This path has the correct loop on all machines.

**Cause.** The function must write new instructions from the data cache to memory for the whole range before it invalidates the instruction cache. The loop for this first half compares the end address with itself, `cmplw r4,r4`, and so it stops after the first line. The kernels for AmigaOne, Pegasos II, Classic and X1000 compare correctly.

The error was found by **reading the code only**: the emulators keep no separate caches, so no test can show the effect there.[^k11]

### K12: Start Values of the Floating-Point Registers

**Affected**: all kernels examined · **Real hardware**: code · **State**: open, easy way round

The kernel gives a new process no defined floating-point state. The process can start with the rounding mode and the register contents of another one, and so calculate with another rounding mode than it expects. Whether this is an error or an undocumented rule cannot be decided from the outside: no document of the SDK mentions it.

What to do: set FPSCR, the register with the rounding mode, at the start of each process that depends on it, and never read a vector register before writing it. Example in [Floating Point and Vectors](../17_powerpc/floating_point_and_vectors.md#complete-example-rounding-mode-and-run-time-choice).

Each run of the test started 40 processes on the native machines; on Classic there were 200:

| Machine | What a new process finds |
|---|---|
| X5000, 54.30 | in 22 to 26 of 40 the rounding mode and `f14` of the parent |
| Pegasos II, 54.30 | the same in 18 to 24 of 40; the parent's vector register `v20` in 40 of 40 |
| Sam460ex, 54.30 | the same as on the X5000 in 17 to 21 of 40 |
| Classic, 53.70 | zeros in 195 of 200, random values in 5, also in FPSCR; never the values of the parent |

Not tested, but with the same handler in the kernel: AmigaOne, X1000 and Sam440 with 53.89, 54.30 and 54.57, and the native machines of the table with 53.89 and 54.57.[^k12]

### K13: performancemonitor.resource

**Affected**: version 54.1 on the X5000, 52.1 on Pegasos II and Classic · **Real hardware**: code; for `CounterGet()` unknown · **State**: open; new on the X5000 with FE Update 3

This resource gives access to the event counters of the processor. Three of its functions do something else than they promise.

**`SetBreakpoint()`** writes the wrong register on the X5000. For a data breakpoint it uses SPR 1013. This is the breakpoint register of the older cores; on the e5500 it is BUCSR, the control of branch prediction. An instruction breakpoint does nothing. This was read in the code of 54.1 in kernel 54.57, not tried.

**`CounterControl()`** returns TRUE for an item that the counter cannot count, against its autodoc, and puts −1 into the control register. This was tested on the Pegasos II (52.1 in 54.30) and Classic (52.1 in 53.70), and read in the code for the X5000 (54.1 in 54.57). On the Pegasos II the value −1 probably also spills into other fields of the control register. After one such call, and valid calls after it, MMCR0 read 0x87FFE042, where only the lowest bits belong to the selected events.

**`CounterGet()`** crashes on the emulated CyberStormPPC with a privilege violation (52.1 in 53.70). It reads SPR 937, 938, 941 and 942, which the 604e manual does not list; the same instructions are in 54.57. The violation is the answer of the emulator; a real 604e may report an illegal instruction instead, or something else.[^k13]

What to do: do not call `SetBreakpoint()` on an X5000. Ask `CounterMatch()` before each `CounterControl()`. Leave the resource alone if `GCIT_Family` is `CPUFAMILY_60X`. Details in [Performance](../17_powerpc/performance.md#rules-of-the-resource).

## Loader and Libraries

### L1: Missing Shared Object

**Affected**: elf.library or SetPatch, disk of 2021 · **Real hardware**: likely · **State**: not seen with elf.library 54.5; stated as fixed there

If a shared object that a program needs is missing, the requesters "Failed to load shared object ..." appear as they should. After that comes Guru 0100000F, and with the stock kernel the freeze of [K2](#k2-alert-with-the-memory-lock-held).

What to do: install the missing object. The list of needed objects of a program is in its dynamic section, see [Shared objects](../04_executables/shared_objects.md).

**Cause.** The error path frees the address 0x74652031, which is the text "te 1" and no pointer. The call comes from elf.library and passes through code of SetPatch; which of the two supplies the wrong address is not known.

**In FE Update 3.** With elf.library 54.5 a program with a missing object, and one whose shared object needs a missing object, ended with an error message and "file is not executable", and the system went on. The change log states the repair. The old version was not run with the same two programs, so this is no proof that the path of the first observation is gone.[^l1]

### L2: `libz.so.1` Is Missing

**Affected**: system disk of 2021 · **Real hardware**: code (content of the disk) · **State**: fixed by one copy command; FE Updates 2 and 3 set the links

`C:Python` does not start and fails with [L1](#l1-missing-shared-object). `SYS:SObjs` of the examined disk contains `libz.so.1.2.3` but not the name `libz.so.1` that `libpython25.so` asks for. One command repairs it:

```sh
Copy SYS:SObjs/libz.so.1.2.3 SYS:SObjs/libz.so.1
```

The defect belongs to this disk of 2021; an installed system was not checked. The change log of FE Update 2 mentions the links, and the installer of FE Update 3 deletes the old names and links them to `libz.so.1.2.13`.[^l2]

### L3: Loader Writes a Cache Bit to the Wrong Register

**Affected**: `Kickstart/loader` 53.8 of the X5000; the loaders 54.2 and 54.3 were not disassembled · **Real hardware**: code; the effect on a board is unknown · **State**: not known for later loaders

The loader here is the boot loader that reads the kernel and the modules, not elf.library. Directly before it jumps into the kernel it handles the cache control registers of the e5500 in three steps. In the third it reads L1CSR1, the control register of the instruction cache, sets bit `0x2`, the flash invalidate, and writes the result to L2CSR0, the control register of the L2 cache. Then it waits until L1CSR1 reads the bit as 0.

Two things follow from the instructions. This loader never invalidates the instruction cache, and L2CSR0 is left with the former content of L1CSR1 plus bit `0x2` in place of what U-Boot had set there. **This was read in the code; what it does on a board was not observed.** The emulator has no caches. There the debug kernel 53.89 prints the value it finds, `l2csr0 = 0x00000002`, and then sets up all caches itself. By the manual of the core the enable bit of the L2 cache, `0x80000000`, is a reserved bit in L1CSR1, and `0x2` is a reserved bit in L2CSR0. So the write should switch the L2 cache off until the kernel enables it again; the loader has flushed it before.

What to do: nothing in a program. Do not read the line "old registers" of the kernel log as the state that U-Boot left. The instructions, the addresses and the relation to the boot failure that the change log of loader 54.2 mentions are in [The Loader Contract](../02_boot/loader_contract.md#what-the-loader-does-to-the-caches).[^l3]

## DOS

### F1: RAM Disk and 4 GiB Offsets

**Affected**: ram-handler 53.172, 54.24 · **Real hardware**: likely · **State**: open

`ChangeFilePosition()` to 4 GiB + 5 in a file of 10 bytes on `RAM:` succeeds, and the position is 5. The handler uses only the low 32 bits, in version 53.172 as in 54.24 of FE Update 2 and 3. FastFileSystem and SmartFilesystem return an error, as they should.[^f1]

What to do: do not test 64-bit file code on `RAM:`. Details: [DOS overview](../05_dos/dos_overview.md).

### F2: ForEach

**Affected**: `C:ForEach` 53.3, 53.4 · **Real hardware**: code for 53.4 · **State**: open, easy way round

`ForEach i FROM 1 TO 3 COM "Echo n$i"` crashes with an access through a null pointer. **With `STEP` the loop works**, in 53.3 and in 53.4:

```sh
ForEach i FROM 1 TO 3 STEP 1 COM "Echo n$i"
```

`Lab` and `Skip BACK` with `Eval` do the same job, see [Shell and scripts](../05_dos/shell_and_scripts.md).

**Cause.** The command checks that `FROM` and `TO` were given and then reads the number for `STEP` through its pointer without a check. Without `STEP` the pointer is NULL.[^f2]

### F3: SmartFilesystem Above 2 TiB

**Affected**: SmartFilesystem 1.293 (Enhancer Software) · **Real hardware**: likely · **State**: open; 1.290 of AmigaOS not tested

On a partition that lies beyond 2 TiB of the disk, writes go to the wrong blocks. Whatever lies there is overwritten, and no error is reported: **data loss**.

What to do: keep every partition below 2 TiB, counted from the start of the disk. Details: [Disks and Partitions](../09_devices/disks_and_partitions.md#large-disks).

**Seen.** A partition that began at block 6442450944 of a sparse 5 TiB disk was formatted with SFS\2. The writes went to block 2147483648, which is the same number without its upper bits. p5020sata.device itself reads above 2 TiB correctly.

The tested version **is not a file of AmigaOS**. It comes from the Enhancer Software package; the discs and updates of AmigaOS have 1.290 or older, and the X5000 disc has none. Whether 1.290 has the same defect was not tested.[^f3]

### F4: Other Limits Above 2 TiB

**Affected**: mounter.library, usbdisk.device 53.83 · **Real hardware**: likely · **State**: mounter open, unchanged file; USB: 53.86 not tested

Two more modules fail on such large disks, and the advice is the same as for F3.

`mounter.library` describes a GPT (GUID partition table) partition on a SATA disk of that size with a geometry that does not fit the device. The partition then appears as "Uninitialized", and formatting it would write to the wrong place. `usbdisk.device` 53.83 returns error −5 for reads beyond block 2^32.[^f4]

### F5: Relative Soft Links in the Root of RAM:

**Affected**: dos.library 53.158 with ram-handler 53.172 · **Real hardware**: likely · **State**: fixed in FE Update 2

A soft link in the root of `RAM:` whose target is a relative path cannot be locked or opened; the error is 205, object not found. For the old system, make links with an absolute target.

The same program ran on three systems. It made a drawer `RAM:kq` with a file `f` and soft links to both:

| Link, target text | dos 53.158, ram-handler 53.172 | dos 54.112 and 54.136, ram-handler 54.24 |
|---|---|---|
| `RAM:kl1`, "kq" | `Lock()` fails | works |
| `RAM:kl3`, "kq/f" | `Lock()` and `Open()` fail | works |
| `RAM:kl2`, "RAM:kq" | works | works |
| `RAM:kl1/f`, through the first link | works | works |

Which of the two modules was at fault was not examined.[^f5]

### F6: NGFS Loses Changes at Dismount

**Affected**: NGFileSystem 54.34 · **Real hardware**: code · **State**: open, unchanged file

A file that was written, closed and "flushed" with `FlushVolume()` was gone after an immediate `DismountDevice()`: **data loss**, in two of two runs, also with a pause of 1 s. With 2 s it was there.

What to do: stop writing, **wait two seconds**, then dismount, reset or switch off. Details: [FlushVolume() Does Not Flush](../05_dos/ngfs.md#flushvolume-does-not-flush).

**Cause.** NGFS writes its cache 1.5 s after the last change. `FlushVolume()`, `Inhibit()` and `ACTION_FLUSH` return success without writing, and `DismountDevice()` frees the cache. A reset in this time should lose the same changes.[^f6]

### F7: NGFS with an Invalid Root Directory

**Affected**: NGFileSystem 54.34 · **Real hardware**: code · **State**: open, unchanged file

NGFS mounts a volume with a damaged root directory without a message to the user. Then every program that touches the volume crashes or waits forever, in our case Workbench first. The log has one hint:

```text
Assert 'ValidRelAddress (gd, address)' failed at src/objutil.c:35
```

What to do: restart, and do not access this volume from programs with unsaved work. No repair was tested. Details: [The Journal Overwrites Itself](../05_dos/ngfs.md#the-journal-overwrites-itself).

**Cause.** The first access stores an error number through a NULL pointer. The code of the file system runs in the calling program, so this *program* crashes. It keeps the semaphore of the volume, and every later access waits.

The directory was damaged for the test, by an interrupted write over the journal. Whether a real drive can leave this state is not known.[^f7]

### F8: NGFCheck Repairs Only a Part

**Affected**: `C:NGFCheck` 54.23 · **Real hardware**: likely · **State**: open, unchanged file

After a repair, some blocks of a file can still be marked as free. A new file then gets these blocks and overwrites the old one: **data loss** later.

What to do: read the text of the report, not the return code. Copy a file that is reported as "not allocated" to another volume. Details: [Checking: NGFCheck](../05_dos/ngfs.md#checking-ngfcheck).

**Seen.** After a simulated power cut, 98 blocks of a file were marked as free. `NGFCheck` reported them. After `Repair` the last 37 were still free, and the next check said "looks OK" with return code 0. A new file then got these blocks.[^f8]

### F9: Hard Links in the Root of RAM:

**Affected**: ram-handler 54.24 · **Real hardware**: code · **State**: open, easy way round; **new in FE Update 2**

`MakeLink()` with `LINK_HARD` and a name directly in the root, such as `RAM:link`, crashes the calling program and blocks `RAM:`. In the test the system answered no further job until it was restarted:

```text
DAR=0x0000000C, ram-handler.kmod+0x4644
```

What to do: create the link in a subdirectory; `RAM:d/link` works. Details: [Hard Links on RAM:](../05_dos/examining_objects.md#hard-links-on-ram).

**Cause.** DOS passes no directory lock for the root, and `FSCreateHardLink()` reads offset 12 from it without a test. The code of the handler runs in the calling program, so this *program* crashes, and it keeps the lock of the file system. ram-handler 53.172 does not have this access. FE Update 3 contains no ram-handler, so the defect stays.[^f9]

### F10: WaitForChildExit() Misses the End of a Child

**Affected**: dos.library 54.112 · **Real hardware**: code · **State**: stated as fixed in 54.120 (FE Update 3); easy way round

`WaitForChildExit()` waits without a limit if the child ends within 0.2 s after the call. The parent then sleeps until some other process starts or ends.

What to do: call `CheckForChildExit()` in a loop with a short `Delay()`, or wait for the death message. Details: [WaitForChildExit() and CheckForChildExit()](../05_dos/dos_internals.md#waitforchildexit-and-checkforchildexit).

**Cause.** Between its check and its sleep, the function pauses for 10 ticks. A child that ends in this time is missed. Children that ended 0, 4 or 7 ticks after the call were noticed only after 3.5 s, when another process of the test ended; with 12 ticks and more the call returned in time.

The autodoc knows the gap, calls it "remotely possible" and limits it to versions before 54.120. 54.136 was not tested for it. In 53.158 the function is only a stub.[^f10]

## Network

### N1: Name Functions Without Code

**Affected**: bsdsocket.library 4.307 · **Real hardware**: code · **State**: fixed in 4.370 (FE Update 3)

`getaddrinfo()` turns a host name into addresses. In version 4.307 it returns 0, which means **success**, but no result. The program goes on with a NULL list and crashes when it reads it. Five other functions do nothing either: `freeaddrinfo()`, `gai_strerror()`, which returns NULL, `getnameinfo()`, `gethostbyname_r()` and `gethostbyaddr_r()`.

What to do: use `gethostbyname()` and copy the result. Before you call one of the six, test the version, or ask with `SBTC_HAVE_GETHOSTADDR_R_API`: 4.307 does not know the tag, 4.370 answers TRUE. Details: [bsdsocket](../10_networking/bsdsocket.md).

**Cause.** The functions are declared in the interface, but their slots point to the same function as a reserved slot, and it returns 0. In 4.370 all six have code, and numeric addresses and ports work. The change log does not say so.

The function of the C library depends on the same gap, but `getaddrinfo()` of newlib 53.62 (FE Update 2) at least returns an error a program can see, −11 with the text "no reentrant resolve functions".[^n1]

### N2: Network Interface Added Again

**Affected**: bsdsocket.library 4.307 · **Real hardware**: unknown · **State**: open, cause not found; 4.370 not tested

After `RemoveNetInterface ... FORCE` and a second `AddNetInterface` for the same `rtl8139.device`, the next `ping` crashed inside `bsdsocket.library`:

```text
[HAL_SuspendTaskWithUpdate] Suspending 0x5999F940 with state=2, DAR=0x0000000E, at IP=0x7FC1BB78, LR=0x7FC1BBA4
Trap type: DSI exception
```

What to do: configure interfaces once, at boot. Restart after removing one.

**What is known.** The crashed function returns chains of packet buffers to a free list. In another run, with a test driver and a first `ping` directly after `AddNetInterface`, the same function ran in an endless loop: a buffer in the chain pointed to itself, as it does after being freed twice. Other runs with the same steps worked. Each failure was observed once and the cause is not known.[^n2]

### N3: Service Names in getaddrinfo()

**Affected**: bsdsocket.library 4.370 · **Real hardware**: likely · **State**: open; new with the repair of N1

`getaddrinfo()` accepts a service name such as "http", returns 0 for success, and delivers the port 0. A `connect()` to port 0 then fails with a message that does not lead to the cause. Without a socket type the call fails altogether.

What to do: **always set `ai_socktype` in the hints**, and pass the port as a decimal number, or replace a port 0 with the result of `getservbyname()`.

| Service, socket type | Result | Port |
|---|---|---|
| "80", `SOCK_STREAM` | 0 | 80 |
| "http" or "telnet", `SOCK_STREAM` | 0 | **0** |
| "nosuchservice", `SOCK_STREAM` | 0 | **0** |
| "telnet", 0 | −8 | – |
| "80", 0, or no hints at all | −8 | – |

`getservbyname("http", "tcp")` in the same program gave 80, so the list of services was readable. By the autodoc an unknown name is an error (`EAI_SERVICE` or `EAI_NONAME`).

The value −8 is `EAI_SERVICE`. For a number without a socket type the autodoc announces it; ported code that passes NULL for the hints fails for this reason.[^n3]

## USB

### U1: Long Lines in USB Driver Descriptions

**Affected**: usbsys.device 53.31 · **Real hardware**: code · **State**: open; **new in FE Update 3**

An icon can stop the USB stack. At start `usbsys.device` reads all files in `DEVS:USB/fdclasses`, icons included, and a binary file has long "lines". With a third-party icon, 9418 bytes up to the first line end, "USB stack Process" crashed in every start that was examined:

```text
[HAL_SuspendTaskWithUpdate] Suspending 0x6DBF5AE0 with state=2, DAR=0x6D6CA000, at IP=0x0187111C, LR=0x01871328
```

Keyboard and mouse go on with the simple drivers from the Kickstart; drivers from disk are not started. Without the icon the stack started completely.

What to do: keep nothing but driver descriptions in this drawer. Background: [Drivers and Network History](../16_updates/drivers_network_history.md#usb-stack-crash-on-long-lines-in-fdclasses).

**Cause.** Version 53.22 (FE Update 2) cuts a line at 1024 characters and reports an error in the file. Version 53.31 (FE Update 3) starts with 1028 bytes; for a longer line it allocates **one** larger buffer of 2052 bytes and copies the **whole** line into it.

With the line end and the zero byte that follow, a line of 2051 characters or more, counted without its end, writes behind the buffer. A shorter line that ends before the next unmapped page should damage foreign memory without a message.[^u1]

### U2: hid.usbfd Without nonvolatile.library

**Affected**: hid.usbfd 53.23 · **Real hardware**: not expected · **State**: open; new in FE Update 3

`hid.usbfd` is the driver for keyboards and mice. If `nonvolatile.library` does not open, version 53.23 calls through an interface pointer that is NULL. It crashed twice in one start, once for each device:

```text
USB FD Starter {6D7F4980}: Unable to open nonvolatile.library v52!
[HAL_SuspendTaskWithUpdate] Suspending 0x6D7F4B00 with state=2, DAR=0x000000CC, at IP=0x7FCE5D4C, LR=0x7FCE2DF8
```

The library never opens in the emulator, which has no NVRAM (nonvolatile memory). **On a real X5000 we expect it to open**, so this entry is no explanation for trouble on a board.

What to do: if the message does appear in the log of a board, the driver of FE Update 2 should be the way round. Its `hid.usbfd` 53.14 survives the missing library.[^u2]

## Input, Windows, Locale

### I1: Nested LockScreen()

**Affected**: intuition.library 54.26, 54.28, 54.33 · **Real hardware**: likely · **State**: open

If a task calls `LockScreen()` twice, the second call returns FALSE, as documented. Shortly after `UnlockScreen()`, input.device takes an exception inside a call from intuition.library:

```text
[HAL_SuspendTaskWithUpdate] Suspending 0x6FF3A540 with state=2, DAR=0x00000000, at IP=0x0181DAA4, LR=0x019EE1B4
```

From then on no program can open or close a window; with 54.57, two Shell processes waited for a semaphore that the dead input.device owned. All three versions of intuition.library do this, and the invalid address is not always 0.[^i1]

What to do: never lock twice from one task. A single lock and unlock is harmless. Details: [Intuition](../08_gui/intuition_os4.md#nested-lockscreen).

### I2: Catalogs in UTF-8

**Affected**: locale.library 54.2 · **Real hardware**: code · **State**: open, unchanged file

`OpenCatalog()` crashes when it is asked for UTF-8: with `OC_WantedCodeSet` 106 it passes NULL to `strlen()`. The value 3, US-ASCII, does the same. The crashed task keeps a semaphore of locale.library, so Workbench and the Shells soon wait, too.[^i2]

What to do: open the catalog without the tag and convert the strings. Details: [Locale and Character Sets](../11_libraries/locale_and_charsets.md#asking-for-utf-8-crashes).

### I3: Mouse Axes in AmigaInput

**Affected**: Generic_Mouse.driver 52.1 · **Real hardware**: likely · **State**: open, unchanged file

In event mode, `AIN_ReadDevice()` adds the movements of both axes to X. It reported x = 13, y = 0 after a movement of (9, 4), in three of three runs. The events are correct.

What to do: use either events or polling, not both. Details: [AmigaInput](../09_devices/amigainput.md).

### I4: GetInterface() on keyboard.device

**Affected**: keyboard.device 53.12 · **Real hardware**: likely · **State**: open, unchanged file; seen in all three systems

The device exports only `__device`. `GetInterface()` on its base returned 0xFFFFFFFF for `main` and for an invented name; nine other devices returned NULL or a valid pointer. A test for "not NULL" passes, and `DropInterface()` did not return in earlier tests, probably because of this value.[^i4]

What to do: use the device through its commands only. Details: [Device Model](../09_devices/device_model.md).

## Graphics

### G1: PCIGraphics.card Loses the Start of Video Memory

**Affected**: PCIGraphics.card 53.15, 53.18 · **Real hardware**: code · **State**: open, unchanged file; a patch exists

You see garbage instead of the mouse pointer. It concerns classic Radeon cards (R100 and R200 family) with a ROM. The RadeonHD driver of a normal X5000 does not use this path.

**Cause.** To read the ROM of the graphics card, the driver changes the mapping of the first 64 KiB of video memory and passes the effective address, the one a program uses, as the physical one. On the X5000 the two differ. The mapping is not restored correctly, and everything that is written to the first 64 KiB is lost. The hardware pointer image lies there.[^g1]

### G2: ATIRadeon.chip and PCI Addresses

**Affected**: ATIRadeon.chip 53.29 · **Real hardware**: code · **State**: open, unchanged file; no effect expected from kernel 54.30 on

On the X5000 with kernel 53.89 the driver stops with a data storage exception at start. It is active in the kicklayout of the X5000 disc, but only a card of the R100 to R300 families brings it into use.

**Cause.** The driver uses the bus address from `Physical` of a resource range as a pointer, and with this kernel nothing is mapped at that address. From kernel 54.30 on, `Physical` holds the CPU address, the same as `BaseAddress`, so the mistake should have no effect there; the unpatched driver was not tested with it.[^g2]

What to do in a driver of your own: use `BaseAddress`, see [Graphics Drivers](../06_graphics/graphics_drivers.md#using-the-bus-address-as-a-cpu-pointer) and [PCI Access on the X5000](../14_driver_development/x5000_pci_access.md#1-using-physical-as-a-pointer).

### G3: Negative Offsets in Compositing

**Affected**: ATIRadeon.chip 53.29 · **Real hardware**: code · **State**: open, unchanged file

`CompositeTags()` with a negative `COMPTAG_OffsetX` or `COMPTAG_OffsetY` returns success and draws nothing. The driver compares the values as unsigned numbers, so the rectangle seems empty.[^g3]

What to do: enlarge `COMPTAG_SrcX` and `COMPTAG_SrcY` instead. Details: [Compositing](../06_graphics/compositing.md).

### G4: Forced Software Composition

**Affected**: graphics.library 54.226 · **Real hardware**: likely · **State**: trigger not isolated; 54.256 passed a simple test

`CompositeTags()` with `COMPFLAG_ForceSoftware` and a set of mixed source formats jumped to address 0 inside graphics.library. The format that causes it was not isolated.

What to do: convert unusual formats to ARGB first.

With graphics.library 54.256 each of the 21 source formats alone, copied 1:1 to an ARGB bitmap with this flag, worked. This does not prove a repair: the first test used a mixture and other operations.[^g4]

The defects of RadeonHD.chip, RadeonRX.chip, Warp3D, Warp3D Nova, ogles2, MiniGL and sound are described in the articles on those subjects. [Graphics, 3D and Sound Defects](graphics_3d_sound_defects.md) lists them by symptom, module and version.

## Defects That Concern Driver Code

An author of a driver meets these entries, wherever they are filed:

| Entry | What it means for a driver |
|---|---|
| [K3](#k3-interrupt-chains-do-not-stop) | every server of a shared interrupt chain is called, whatever the one before it returned: look at your own hardware in each call |
| [K2](#k2-alert-with-the-memory-lock-held) | a bad `FreeVec()` in driver code freezes the machine under a stock kernel instead of producing a report |
| [K11](#k11-cachecleare-for-generated-code) | `CacheClearE()` with `CACRF_ClearI` alone writes back only the first cache line: matters for code that a driver generates or copies |
| [G2](#g2-atiradeonchip-and-pci-addresses) | `Physical` of a resource range is a bus address under kernel 53.89 and a CPU address from 54.30 on: use `BaseAddress` |
| [U1](#u1-long-lines-in-usb-driver-descriptions) | usbsys.device 53.31 reads every file in `DEVS:USB/fdclasses` as a description, icons included, and a long line crashes the USB stack: install only the description file there |
| [N2](#n2-network-interface-added-again) | after a network interface was removed and added again, the next program crashed inside bsdsocket.library; the cause was not found, so a driver that is restarted this way cannot be tested reliably |
| [I4](#i4-getinterface-on-keyboarddevice) | `GetInterface()` on the base of keyboard.device returns 0xFFFFFFFF, not NULL: a test for "not NULL" passes |

---

## Suspected, but Not a Defect of AmigaOS

These looked like system errors first and turned out to be something else:[^innocent]

| Observation | Cause |
|---|---|
| The second card on a PCI Express controller got no interrupts | the emulator rotated the interrupt pins; corrected there. A real root port has only one device |
| TuneNet "hangs the machine" at start | K1: the program starts several processes at once |
| No sound with an SB128 card | the audio settings of the disk name a mode of another card |
| `usbsys.device` executes instructions that the e5500 does not have (`lswi`, `stswi`) | intended or at least harmless: the kernel emulates them |

## Reporting a New One

A useful entry has: module and version (`Version FULL FILE ...`), the smallest program or command sequence, the number of attempts and failures, the crash log as text, and whether the machine is a real one. Without the count nobody can tell later whether a change helped.

## References

- x5000-emu, `docs/os4-defects.md`, `docs/os4-pager-deadlock.md`, `docs/graphics-drivers.md`, `docs/debugging-boot.md`
- FE Update 2 and 3 archives: change logs, module files
- [curl pull request 9265](https://github.com/curl/curl/pull/9265): `getaddrinfo()` on AmigaOS 4.x

## See Also

- [Reading crash logs](crash_logs.md)
- [Regressions](../16_updates/regressions.md): which release brought or removed a defect
- [Kernel debug output](kernel_debug_output.md)
- [Module versions](../15_references/module_versions.md): what the examined disk contains
- [Virtual memory and pager](../03_exec/virtual_memory_pager.md)

[^map]: The placement is our reading of the symptom and cause of each entry; an entry with several effects stands at the worst one that it describes, so K13 stands at the crash of `CounterGet()`. A crash that follows only when the caller uses a wrong result, as in N1 and I4, does not count. The states are those of the table above. L3 stands at the wrong register content, the only effect that is certain.
[^systems]: Tests ran on the emulated X5000 unless the entry names another emulated machine: Pegasos II and Sam460ex with 54.30, Classic with 53.70. The kernels were debug kernels; for K11, K12 and `SetBreakpoint()` of K13 the code of the stock kernels was read too. The kernels 53.89 and 54.30 were patched against K1 and K2 for most measurements in this knowledge base, 54.57 was not.
[^k1]: x5000-emu, `docs/os4-pager-deadlock.md` §7 and §10; lock orders from the disassembly of the three kernels. For the hang with 54.57 (debug kernel) the lock owners were read from the memory of the hung system.
[^k2]: x5000-emu, `docs/os4-defects.md` §2, and disassembly. In 54.57 both functions are the same as in 54.30, instruction for instruction (0x010569F4 and 0x01056ED0 in the stock kernel). The test program there called `FreeVec()` with 0x74652031, the address of L1. With a patched kernel the same program gave a normal Grim Reaper window, and the system went on after "Kill".
[^k3]: Second server called with 53.89: 46 of 46 times on a hardware line, 87 of 87 on the vertical blank chain. On that chain with 54.30 and 54.57: 75 of 75 each; the linked article gives 112 of 112 and 109 of 109 from a longer run.
[^k4]: Disassembly, and one test program for each policy.
[^k5]: Mask 0x00200000 in 53.89 (0x0100807C), 0x00800000, the store bit of the e5500, in 54.30 (0x0101AB30) and 54.57. Seen with `stw r14,12(r25)` and DSISR 0x00800000 in 53.89; 54.57 reported a store as a store. The contradiction stood in 9 of 14 reports. Offsets: 14 addresses with 53.89 compared with the files; with 54.30 and 54.57 a symbol at the start of its section is reported at 0xFFFFFFFC, and section 0 was compared for `C:ForEach` 53.4, `hid.usbfd` 53.23 and `locale.library` 54.2.
[^k6]: Debug kernel 53.89; two jumps to address 0 with 54.30, and with 54.57.
[^k7]: The functions are `Extmem_Map`, for a page that is missing under the policy DELAYED, and `Extmem_Alloc_Pages` (names from strings of the debug kernel). Both have `stw r3,16(...)` directly after the call of `PageBackendAlloc`: 53.89 at 0x010446A8 and 0x01044A90; 54.30 at 0x010617EC and 0x01061D48; 54.57 at 0x01064DF0 and 0x0106534C. All other callers in these kernels compare the result with 0. In the hung 54.57 the page table had three pages of an object at physical address 0, and the processor stood at vector 0x700. 54.30 ended with the same line, 53.89 in an alert about a damaged resource map; page 0 was not examined there. Other machines: code only.
[^k8]: Code of the stock X5000 kernels; the ends were seen with 53.89, 54.30 and 54.57. The other machines were emulated. That programs without a handler die in the same way is a conclusion from the code.
[^k9]: Stock 54.57 from 0x01006088, and 54.28 and 54.30 from 0x01005E38, where K8 strikes first. 53.89 does not have this code. Two runs with 54.57.
[^k10]: `kernel.debug` 53.89, 0x01055B24 to 0x01055B78, and one run with `MEMF_EXECUTABLE` and size 0. NULL was seen on 54.30 and 54.57.
[^k11]: Addresses in nine kernels: [Caches and DMA](../17_powerpc/caches_and_dma.md). No real board was used.
[^k12]: Tests on the emulated machines. On the X5000 and the machines of the last row, the handler for "FPU unavailable" loads nothing, in stock and debug kernels; on Classic the context is allocated and not cleared.
[^k13]: Stock 54.57: `SetBreakpoint()` 0x01010BC0 to 0x01010BD4, `CounterControl()` 0x01011C98; registers from the e5500 manual, §2.11, and the 604e manual. The tests of `CounterControl()` gave TRUE for `PMCI_L2DCacheMiss` and FALSE for counter 9. On the Pegasos II the function ORs the unmasked value into the register (54.30 debug, 0x01014A6C), but the register was not read before the test. The 604e manual does not say which exception a read of these unlisted numbers raises.
[^l1]: x5000-emu, `docs/os4-defects.md` §3; the two programs with elf.library 54.5 were run with FE Update 3.
[^l3]: Disassembly of loader 53.8, 0x01000D84 to 0x01000DEC, and the log line of the emulated X5000: x5000-emu, `docs/os4-boot-chain.md` §5.12. Register and bit names: e5500 Core Reference Manual Rev. 4, sections 2.14.2 and 2.15.2. The consequences are our conclusions from the instructions.
[^l2]: x5000-emu, `docs/os4-defects.md` §4; Python ran after the copy. Installer and change logs of the update archives.
[^f1]: The same test program on all three file systems.
[^f2]: Code of 53.4, 0x01000BD8 and 0x01000BE0. 53.3 crashed once, 53.4 in two of two tries.
[^f3]: Trace of the emulated disk controller. Versions of the file system: files of the discs and updates.
[^f4]: Tried on the emulated X5000. Details: [Disks and Partitions](../09_devices/disks_and_partitions.md#large-disks).
[^f5]: Error 205 is "object not found". One run on each system.
[^f6]: Disassembly of NGFileSystem 54.34 and tests with dos 53.158. The statement about a reset is a conclusion.
[^f7]: The store is at offset 0x9794 of the `.text` section. One case.
[^f8]: One case; the cause was not examined.
[^f9]: Disassembly of both versions; one crash on the emulated X5000, and the link in a subdirectory with 54.24.
[^f10]: Disassembly, tests on the emulated Pegasos II and Sam460ex, `dos.doc/WaitForChildExit`.
[^n1]: Slots read and functions called with both versions. A contributor to curl called the first one broken in 2022: [curl pull request 9265](https://github.com/curl/curl/pull/9265). newlib: emulated Pegasos II and Sam460ex.
[^n2]: Disassembly and two failed runs. The double free is a conclusion from the state of the chain.
[^n3]: One test program; `bsdsocket.doc/getaddrinfo`.
[^u1]: Code of 53.22, 0x010017EC to 0x01001820, and of 53.31, 0x010013A0 to 0x01001454. In the first crash a missing page stopped the copy. The start without the icon was made once.
[^u2]: The call is at link address 0x01003DC0. The crash happened in the start without the icon (U1), and in the same way with kernel 54.30.
[^i1]: Three of three runs with 54.26, one run each with 54.28 and 54.33. With 54.28 the address was `DAR=0x6A15DBDC`.
[^i2]: Disassembly of locale.library 54.2 and tests; the waiting Workbench and Shells were seen with 54.57.
[^i4]: Tried with all three systems.
[^g1]: x5000-emu, `docs/os4-defects.md` §6.
[^g2]: Crash: x5000-emu, `docs/radeon.md` §7. The meaning of `Physical` in 54.30: disassembly and a running system.
[^g3]: Disassembly of ATIRadeon.chip 53.29.
[^g4]: graphics.library 54.226 for the crash.
[^innocent]: x5000-emu, `docs/os4-defects.md` §1, §5, §7, and `docs/debugging-boot.md` §10.8.
