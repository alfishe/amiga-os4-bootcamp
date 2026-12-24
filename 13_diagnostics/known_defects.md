[← Home](../README.md) · [Diagnostics](README.md)

# Known Defects

> **Type**: reference
> **Applies to**: AmigaOS 4.1 Final Edition: the X5000 system disk of 2021 with kernel 53.89, FE Update 2 with its hotfix (kernel 54.30) and FE Update 3 (kernel 54.57); a few entries also on other machines, as named there

## Overview

This is a list of defects in AmigaOS 4.1 modules for which there is evidence: a disassembly, a reproducible test, or a hang whose locks were examined. It serves to answer one question quickly: is it my program or the system? Rumors and forum reports without a cause are not listed. Background on the logs quoted here is in [Reading crash logs](crash_logs.md).

**How to read the evidence.** Live observations come from the emulated X5000 unless the entry names another emulated machine: Pegasos II and Sam460ex with 54.30, Classic with 53.70. The kernels in these tests were **debug kernels**; for K11, K12 and `SetBreakpoint()` of K13 the code of the stock kernels was read too. None of these defects was reproduced on a real board for this article. The column "Real hardware" therefore states what follows from the evidence:

| Entry | Meaning |
|---|---|
| **code** | the fault is visible in the machine code and does not depend on the emulator. It exists on a real machine; how often it strikes there is not known |
| **likely** | nothing in the test depends on the hardware, but the cause was not found |
| **unknown** | the emulator or the test set-up could have contributed |
| **not expected** | the error is in the code, but the condition that triggers it comes from the emulator |

State "open" means: present in the newest version named in the second column. "Unchanged file" means that FE Update 3 does not contain the module, so the defect stays by necessity, without a new test. Which release brought a defect and which one removed it is listed in [Regressions](../16_updates/regressions.md).

## Summary

| ID | Module and version | Symptom | Real hardware | State |
|---|---|---|---|---|
| [K1](#k1-deadlock-in-the-pager) | kernel 53.89, 54.30, 54.57 | the whole desktop freezes, keyboard and mouse seem dead | code | open in all three; patch exists for the emulator |
| [K2](#k2-alert-with-the-memory-lock-held) | kernel 53.89, 54.30, 54.57 | one bad `FreeVec()` in one program can freeze the system | code | open in all three; patch as K1 |
| [K3](#k3-interrupt-chains-do-not-stop) | kernel 53.89, 54.30, 54.57 | an interrupt server's result 1 does not end the chain | code | open |
| [K4](#k4-extended-memory-policies) | kernel 53.89, 54.30, 54.57 | `Map()` crashes in the kernel | code | open |
| [K5](#k5-wrong-statements-in-crash-reports) | kernel 53.89, 54.30, 54.57 | the crash report calls a store a load; offsets are too small by 4 or by 0x24 | code | text fixed in 54.30; offsets open in all three |
| [K6](#k6-crash-report-cut-off) | kernel 53.89 | no disassembly and no stack trace after a jump to address 0 | likely | fixed in 54.30 (FE Update 2) |
| [K7](#k7-extended-memory-when-no-page-is-left) | kernel 53.89, 54.30, 54.57 | a file in `RAM:` that uses up the memory destroys the exception vectors; the machine stands still | code | open in all three |
| [K8](#k8-program-exceptions-jump-to-address-0) | kernel 54.28, 54.30 | an illegal instruction or a `trap` ends in a jump to address 0; the trap handler of the task is not called | code | came with FE Update 2; fixed in 54.57 |
| [K9](#k9-return-from-a-trap-handler) | kernel 54.57; the same code in 54.28 and 54.30 | the task dies after its trap handler for a `trap` instruction has returned | code | open |
| [K10](#k10-zero-bytes-of-executable-memory) | kernel 53.89 | `AllocVecTags()` with size 0 and `MEMF_EXECUTABLE` crashes in the kernel with a lock held | code | fixed in 54.30 |
| [K11](#k11-cachecleare-for-generated-code) | kernels for X5000, Sam440 and Sam460: 53.89, 54.30, 54.57 | `CacheClearE()` with `CACRF_ClearI` alone writes back only the first cache line: the CPU may execute old instructions | code | open; easy way round |
| [K12](#k12-start-values-of-the-floating-point-registers) | all kernels examined | a new process starts with a foreign rounding mode and foreign register contents | code | open; easy way round |
| [K13](#k13-performancemonitorresource) | performancemonitor.resource 54.1 on the X5000, 52.1 on Pegasos II and Classic | `SetBreakpoint()` writes the wrong register, `CounterControl()` accepts impossible items, `CounterGet()` crashes on an emulated 604e | code; `CounterGet()`: unknown | open; new on the X5000 with FE Update 3 |
| [L1](#l1-missing-shared-object) | elf.library or SetPatch, disk of 2021 | a missing shared object ends in Guru 0100000F | likely | not seen with elf.library 54.5; stated as fixed there |
| [L2](#l2-libzso1-is-missing) | system disk of 2021 | Python does not start | code (disk content) | fixed by one copy command; FE Updates 2 and 3 set the links |
| [F1](#f1-ram-disk-and-4-gib-offsets) | ram-handler 53.172, 54.24 | a seek beyond 4 GiB succeeds at a wrong position | likely | open |
| [F2](#f2-foreach) | `C:ForEach` 53.3, 53.4 | crash with a counted loop without `STEP` | code for 53.4 | open; easy way round |
| [F3](#f3-smartfilesystem-above-2-tib) | SmartFilesystem 1.293 (Enhancer Software) | writes go to the wrong blocks: **data loss** | likely | open; 1.290 of AmigaOS not tested |
| [F4](#f4-other-limits-above-2-tib) | mounter.library, usbdisk.device 53.83 | wrong partition geometry; read errors | likely | mounter: open, unchanged file; USB: 53.86 not tested |
| [F5](#f5-relative-soft-links-in-the-root-of-ram) | dos.library 53.158 with ram-handler 53.172 | a relative soft link in the root of `RAM:` cannot be locked or opened | likely | fixed in FE Update 2 |
| [F6](#f6-ngfs-loses-changes-at-dismount) | NGFileSystem 54.34 | a file is missing after `FlushVolume()` and `DismountDevice()`: **data loss** | code | open, unchanged file |
| [F7](#f7-ngfs-with-an-invalid-root-directory) | NGFileSystem 54.34 | every program that touches the volume crashes or waits forever | code | open, unchanged file |
| [F8](#f8-ngfcheck-repairs-only-a-part) | `C:NGFCheck` 54.23 | after `Repair` blocks of a file are still marked as free: **data loss** later | likely | open, unchanged file |
| [F9](#f9-hard-links-in-the-root-of-ram) | ram-handler 54.24 | `MakeLink()` for a hard link in the root of `RAM:` crashes the calling program and blocks `RAM:` | code | open; **new in FE Update 2**; easy way round |
| [F10](#f10-waitforchildexit-misses-the-end-of-a-child) | dos.library 54.112 | `WaitForChildExit()` waits without a limit if the child ends within 0.2 s after the call | code | stated as fixed in 54.120 (FE Update 3); easy way round |
| [N1](#n1-name-functions-without-code) | bsdsocket.library 4.307 | `getaddrinfo()` reports success without a result; five others do nothing either | code | fixed in 4.370 (FE Update 3) |
| [N2](#n2-network-interface-added-again) | bsdsocket.library 4.307 | crash or endless loop in `ping` after adding an interface | unknown | open, cause not found; 4.370 not tested |
| [N3](#n3-service-names-in-getaddrinfo) | bsdsocket.library 4.370 | `getaddrinfo()` with a service name reports success and port 0; without a socket type it fails | likely | open; new with N1's repair |
| [U1](#u1-long-lines-in-usb-driver-descriptions) | usbsys.device 53.31 | the USB stack crashes at each start if an icon lies in `DEVS:USB/fdclasses` | code | open; **new in FE Update 3** |
| [U2](#u2-hidusbfd-without-nonvolatilelibrary) | hid.usbfd 53.23 | the driver for keyboards and mice crashes when `nonvolatile.library` cannot be opened | not expected | open; new in FE Update 3 |
| [I1](#i1-nested-lockscreen) | intuition.library 54.26, 54.28, 54.33 | input.device crashes, windows can no longer be opened or closed | likely | open |
| [I2](#i2-catalogs-in-utf-8) | locale.library 54.2 | `OpenCatalog()` crashes when asked for UTF-8 or US-ASCII | code | open, unchanged file |
| [I3](#i3-mouse-axes-in-amigainput) | Generic_Mouse.driver 52.1 | movements of both axes are added to X | likely | open, unchanged file |
| [I4](#i4-getinterface-on-keyboarddevice) | keyboard.device 53.12 | `GetInterface()` returns 0xFFFFFFFF instead of NULL | likely | open, unchanged file; seen in all three systems |
| [G1](#g1-pcigraphicscard-loses-the-start-of-video-memory) | PCIGraphics.card 53.15, 53.18 | garbage instead of the mouse pointer | code | open, unchanged file; patch exists |
| [G2](#g2-atiradeonchip-and-pci-addresses) | ATIRadeon.chip 53.29 | crash at start on the X5000 with kernel 53.89 and such a card | code | open, unchanged file; no effect expected from kernel 54.30 on |
| [G3](#g3-negative-offsets-in-compositing) | ATIRadeon.chip 53.29 | `CompositeTags()` succeeds and draws nothing | code | open, unchanged file |
| [G4](#g4-forced-software-composition) | graphics.library 54.226 | crash with `COMPFLAG_ForceSoftware` | likely | trigger not isolated; 54.256 passed a simple test |

## Kernel

### K1: Deadlock in the pager

The functions that map and unmap pages take two locks in opposite orders. If one task allocates a stack while another frees one, both wait forever, and every task that later needs memory joins them. The first visible sign is often dead input, which looks like a USB problem.

| | |
|---|---|
| Trigger | two tasks allocate and free pages at the same moment; typically commands that start and end in shells |
| Observed | 53.89: 8 of 12 test boots hung. 54.30: about one of 8 to 10 cold boots. 54.57 (debug kernel, without any patch): one hang while a program filled a file in `RAM:` and another task was being created. All under emulation [Live] |
| Not observed | 0 of 16 with a kernel that always takes the page lock first |
| Real hardware | the order is in the code [RE]. The emulator's clock runs too fast in relation to its instructions, which makes the race more frequent there |
| What to do | allocate once and reuse; keep worker processes alive |
| Source | x5000-emu, `docs/os4-pager-deadlock.md` §7, §10 |

**The hang with 54.57 used another pair of locks of the same layer.** The lock owners were read from the memory of the hung system [Live] and the functions from the code [RE]:

| Task | Holds | Waits for | Code (stock 54.57, link address) |
|---|---|---|---|
| the program's process, inside the function that allocates pages for an extended memory object | backend lock | lock of the page descriptor allocator | takes the backend lock at 0x010652E4, asks the allocator at 0x01065324 |
| the task that starts a new process | lock of the page descriptor allocator, which is empty and has to grow | backend lock | the allocator calls `PageMap`, which takes the backend lock |

53.89 and 54.30 contain the same two orders [RE]. FE Update 3 has therefore not removed K1: the lock orders of `PageGet`, `PageMap` and `PageUnmap` are the same as in 54.30, too [RE].

Explanation and diagram: [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md#hang-1-page-lock-against-backend-lock) and [The known deadlock](../03_exec/virtual_memory_pager.md#the-known-deadlock). How to recognize it in a log: [Diagnosing Hangs](diagnosing_hangs.md). The live measurements in this knowledge base with 53.89 and 54.30 were made with patched kernels, so K1 and K2 did not disturb them.

### K2: Alert with the memory lock held

`FreeVec()` with an address that lies in a memory area but has no page leads to `Alert(AN_BadFreeAddr)`, number 0x0100000F. Two kernel functions raise this alert while they hold the semaphore of the memory areas. The alert suspends the task, the semaphore stays taken, and the next task that allocates memory waits forever. The observed case is a free of a garbage address (L1). A second `FreeVec()` of one block takes this path if its page is already gone [Inferred]; that was not tested.

**Same in 54.57.** Both functions are the same as in 54.30, instruction for instruction (0x010569F4 and 0x01056ED0 in the stock kernel) [RE]. A program that called `FreeVec()` with 0x74652031 stopped the report at the usual place, and soon afterwards Workbench, a file system and five other tasks waited, directly or in a chain, for the memory lock of the suspended program [Live].

**How to recognize it.** The report stops because the reporter needs the same semaphore. These are the last lines on the serial port:

```text
Kernel command line: serial

Registers pointing to code:
```

With the patched kernel the same program gave a normal Grim Reaper window, and the system went on after "Kill". Source: x5000-emu, `docs/os4-defects.md` §2 [RE] [Live].

What to do: find the bad free. Set pointers to NULL after freeing, see [Memory](../03_exec/memory.md). The locks involved: [An Alert Under a Lock](../03_exec/kernel_locks_and_deadlocks.md#hang-2-an-alert-under-a-lock).

### K3: Interrupt chains do not stop

The autodoc says that a server that returns 1 ends the processing of the chain. In a test with 53.89 the second server was still called in 46 of 46 cases on a hardware line and in 87 of 87 on the vertical blank chain. On that chain 54.30 and 54.57 do the same, 75 of 75 each [Live]. The article linked below gives 112 of 112 and 109 of 109 for these two kernels: that is another run with a longer test, and the result is the same. In all three kernels one function walks the chains of all sources and never looks at the result [RE]. Each server must examine its own hardware and tolerate calls for nothing. Details: [Interrupts and exceptions](../03_exec/interrupts_and_exceptions.md).

Whether the code or the documentation is wrong is a matter of opinion. For the author of a driver only the behavior counts.

### K4: Extended memory policies

`Map()` of an extended memory object allocates missing pages only if the policy is `EXTMEMPOLICY_DELAYED`. If a page is missing under another policy, it goes on with a NULL pointer and stores to offset 12 of it, in supervisor mode [RE]. This hits `EXTMEMPOLICY_ACCESS`: alone, it died with DAR 0x0000000C in 54.57 as well. `EXTMEMPOLICY_IMMEDIATE` works; the object was mapped, written and unmapped [Live]. Use DELAYED. Details: [Virtual memory and pager](../03_exec/virtual_memory_pager.md).

### K5: Wrong statements in crash reports

- "Access was a load operation" is printed also if the instruction is a store. Seen with `stw r14,12(r25)` and DSISR 0x00800000 [Live]. The 53.89 code tests the mask 0x00200000 (0x0100807C); 54.30 (0x0101AB30) and 54.57 test 0x00800000, the store bit of the e5500 [RE]. **Fixed in 54.30**; a store was reported as a store by 54.57 [Live].
- "Access not allowed by page protection" is printed together with "Page not found", in 9 of 14 reports [Live]. The same in 54.57.
- The number after "section n @" is too small. With 53.89 it was 4 less than the offset in `.text` in all 14 addresses that were compared with the files [Live] [RE]. 54.30 and 54.57 still do it: a symbol at the start of its section is reported at 0xFFFFFFFC [Live]. **The difference is not always 4.** In reports of 54.30 and 54.57 that say "section **0**", it was 0x24 in all three files that were compared: `C:ForEach` 53.4 ("0xB68", the instruction is at 0xB8C), `hid.usbfd` 53.23 and `locale.library` 54.2 [Live] [RE]. Compare the instruction words in the report with your disassembly before you trust the number.
- The function that called the kernel, or that called the crashed function, can be missing in the full stack trace, while the kernel's "Temporary stack trace" shows it [Live].

How to work with such a report: [Reading crash logs](crash_logs.md).

### K6: Crash report cut off

If the instruction pointer is not a readable address, the reporter reads from it to disassemble and causes a second exception. The kernel notices the recursion and stops the report. Seen in four of four jumps to address 0 with the debug kernel [Live]. The registers are printed before that point; LR shows where the wrong call was made.

**Fixed in 54.30:** the report says "No Disassembly (ISI)" and goes on with registers, stack trace, the code around LR and the task lists. Seen in two jumps to address 0 with 54.30, and with 54.57 [Live]. The change log of FE Update 2 does not mention it.

### K7: Extended memory when no page is left

An extended memory object gets its memory page by page. Two functions of the kernel ask for a physical page and store the answer **without looking at it**. If no page is left, the answer is 0, and 0 becomes the physical address of the page. The object then has a mapping to physical address 0, where the exception vectors of the processor are. The first write to this part of the object overwrites them, and the next interrupt or system call ends the system.

| | |
|---|---|
| Functions | `Extmem_Map`, for a page that is missing under the policy DELAYED, and `Extmem_Alloc_Pages` (names from strings of the debug kernel) |
| Code [RE] | `stw r3,16(...)` directly after the call of `PageBackendAlloc`: 53.89 at 0x010446A8 and 0x01044A90; 54.30 at 0x010617EC and 0x01061D48; 54.57 at 0x01064DF0 and 0x0106534C. All other callers of the function in these kernels compare the result with 0 |
| Who uses it | `ram-handler`, for the contents of files. So the trigger is a program that writes a large file to `RAM:` |
| Observed in 54.57 [Live] | after about 1400 MB the serial log ended with the line below. The page table had three pages of an object at physical address 0, the first 4 KB of memory contained zeros, as the file did, and the processor stood at vector 0x700 |
| Other kernels [Live] | the same kind of test also hung 53.89 and 54.30, once each. 54.30 ended with the same line; 53.89 ended in an alert about a damaged resource map. Page 0 was not examined there |

```text
[_impl_PageBackendAlloc] ***Warning: Hit high reserve (127 remaining in pool)
```

The same two places are in the kernels for all other machines, from FE Update 1 to FE Update 3 [RE]. There is no Grim Reaper and no error code: the program that writes gets no chance to see that the disk is full. On a real machine the code is the same; which address is hit first depends on the program [Inferred].

What to do: before you write much to `RAM:`, compare the size with `AvailMem(MEMF_ANY)` and leave a generous rest, for example 200 MB. Never grow a file in `RAM:` by `ChangeFileSize()` to a size that comes from outside without this test. For your own extended memory objects the same rule holds.

### K8: Program exceptions jump to address 0

"Program exception" is the processor's class for illegal instructions, privileged instructions in user mode, `trap` instructions and floating-point errors (vector 0x700). The kernel looks up the handler in a table. Up to 53.89 the table was at a fixed address. In 54.28 and 54.30 a variable holds a *pointer* to the table, but the code for this vector still uses the address of the variable as if the table were there [RE]:

| Kernel | Code for the table (stock, link address) | Effect |
|---|---|---|
| 53.89 | address of the table (0x010030F0 to 0x01003178) | correct |
| 54.28, 54.30 | address of the **pointer** 0x010A2108 (0x01005DA4 to 0x01005E34) | takes two unrelated words behind the pointer for the data and the function of the handler, and calls 0 |
| 54.57 | loads the pointer (0x01005FF4 to 0x01006084) | correct up to the call, then [K9](#k9-return-from-a-trap-handler) |

<img src="assets/k8_table_or_pointer.svg" width="990" alt="Kernel 53.89 goes straight to the table and the handler runs; 54.28 and 54.30 treat the pointer variable as the table and call address 0; 54.57 follows the pointer, but the return from the handler fails">

*The three rows of the table above, code of the stock X5000 kernels [RE]; the ends were seen with 53.89, 54.30 and 54.57 on the emulated X5000 [Live].*

A program with a handler for `TRAPNUM_TRAP` and one `trap` instruction died with `ip` 0x00000000 in 54.30; in 53.89 the handler ran and the program went on [Live]. **Only the X5000 is affected.** The kernels for the other machines in the same packages take the table correctly, and they have no code like K9 [RE]. On the emulated Pegasos II and Sam460ex with 54.30, handlers for a `trap`, an illegal and a privileged instruction all ran and the program went on; the same holds for Classic with 53.70 [Live]. The code does not ask first whether the task has a handler, so an illegal instruction in any program should end in the same way [Inferred].

What to do: do not use these exceptions as a test in a program. In a crash report of 54.30 with `ip` 0, also look for an illegal instruction or a `trap`; see [Traps](../03_exec/interrupts_and_exceptions.md#handlers-for-illegal-instructions-are-broken-in-5430-and-5457).

### K9: Return from a trap handler

Directly behind the call of the handler is code for another case: it skips one instruction by adding 4 to `ip` in the saved context. It expects the address of the context in r3. A branch for one special instruction jumps there with the right r3. The normal return from the handler runs into the same code, and then r3 is the **result of the handler** [RE]: stock 54.57 from 0x01006088, and 54.28 and 54.30 from 0x01005E38, where K8 strikes first. 53.89 does not have this code.

With 54.57 the handler for `TRAPNUM_TRAP` ran and returned 1. The kernel then read address 1 + 12, and the task was suspended [Live], two runs:

```text
[HAL_SuspendTaskWithUpdate] Suspending 0x6DD3C930 with state=2, DAR=0x0000000D, at IP=0x01808D00, LR=0x01808D00
```

Handlers for a data access (`TRAPNUM_DATA_SEGMENT_VIOLATION`) use another path and work in all three kernels [Live]. What to do: use only those, and ask `GetCPUInfoTags()` for the abilities of the processor.

### K10: Zero bytes of executable memory

53.89 does not test the size. A request that is served with whole pages then asks for 0 pages, and the kernel uses the index −1 in a table of caches. What it finds there is no semaphore [RE] `kernel.debug` 53.89, 0x01055B24 to 0x01055B78. One run with `MEMF_EXECUTABLE` and size 0 [Live]:

```text
[_impl_ObtainSemaphore:108] *** WARNING: "Semaphore might be uninitialized", called from 0x0184B7A8
[HAL_SuspendTaskWithUpdate] Suspending 0x5BB8AC40 with state=2, DAR=0xC1E4022E, at IP=0x0181CAA8, LR=0x0182C9C4
```

The report then broke off at "Registers pointing to code:", as in K2, and the guest did not recover. By the code, `AVT_Alignment` above 16 takes the same path; plain shared memory of size 0 gave a valid pointer. **54.30 and 54.57 return NULL** for every type [Live]. Test the size before the call, see [Memory](../03_exec/memory.md).

### K11: CacheClearE() for generated code

`CacheClearE(address, length, CACRF_ClearI)` must write new instructions from the data cache to memory for the whole range before it invalidates the instruction cache. The loop for the first half compares the end address with itself, `cmplw r4,r4`, and so it stops after the first line. The addresses in nine kernels are in [Caches and DMA](../17_powerpc/caches_and_dma.md) [RE]. The kernels for AmigaOne, Pegasos II, Classic and X1000 compare correctly.

Found by **reading the code only**. The emulators keep no separate caches, so no test can show the effect there, and no real board was used. The defect needs code longer than one cache line whose later lines are still only in the data cache.

What to do: pass `CACRF_ClearD | CACRF_ClearI`. This path has the correct loop on all machines [RE].

### K12: Start values of the floating-point registers

The kernel gives a new process no defined floating-point state. Whether this is an error or an undocumented rule cannot be decided from the outside: no document of the SDK mentions it. The effect is that a program can calculate with another rounding mode than the one it expects.

| Machine | What a new process finds | Evidence |
|---|---|---|
| X5000, 54.30 | in 22 to 26 of 40 processes the rounding mode and `f14` of the parent | **test** [Live]; handler for "FPU unavailable" loads nothing [RE] |
| Pegasos II, 54.30 | the same, 18 to 24 of 40; the parent's vector register `v20` in 40 of 40 | **test** [Live] |
| Sam460ex, 54.30 | the same, 17 to 21 of 40 | **test** [Live] |
| Classic, 53.70 | zeros in 195 of 200, random values in 5, also in FPSCR; never the values of the parent | **test** [Live]; the context is allocated and not cleared [RE] |
| AmigaOne, X1000, Sam440 with 53.89, 54.30, 54.57; the native machines above with 53.89, 54.57 | same handler as above, in stock and debug kernels | code only [RE] |

What to do: set FPSCR at the start of each process that depends on it, and never read a vector register before writing it. Example in [Floating Point and Vectors](../17_powerpc/floating_point_and_vectors.md#example-rounding-mode-and-run-time-choice).

### K13: performancemonitor.resource

Three errors, with different evidence:

| Function | Error | Machines and versions | Evidence |
|---|---|---|---|
| `SetBreakpoint()` | for a data breakpoint it writes SPR 1013. This is the breakpoint register of the older cores; on the e5500 it is BUCSR, the control of branch prediction. An instruction breakpoint does nothing | X5000, 54.1 in kernel 54.57 | **code only** [RE], stock 0x01010BC0 to 0x01010BD4; register: e5500 manual, §2.11 [Manual] |
| `CounterControl()` | returns TRUE for an item that the counter cannot count, against its autodoc, and puts −1 into the control register | X5000, 54.1 in kernel 54.57; Pegasos II, 52.1 in 54.30; Classic, 52.1 in 53.70 | X5000: **code only** [RE], stock 0x01011C98. Pegasos II and Classic: **test**, TRUE for `PMCI_L2DCacheMiss`, FALSE for counter 9 [Live] |
| `CounterGet()` | reads SPR 937, 938, 941 and 942, which the 604e manual does not list; privilege violation | Classic, 52.1 in kernel 53.70; same instructions in 54.57 | **test** on the emulated CyberStormPPC [Live], [RE] |

On the Pegasos II the value −1 also spills into other fields. After one such call, and valid calls after it, MMCR0 read 0x87FFE042, where only the lowest bits belong to the selected events [Live]; the function ORs the unmasked value into the register [RE] (54.30 debug, 0x01014A6C). The register was not read before the test, so the cause is [Inferred].

The privilege violation is the answer of the emulator. The 604e manual does not say which exception a read of these unlisted numbers raises, so a real 604e may report an illegal instruction instead, or something else.

What to do: do not call `SetBreakpoint()` on an X5000. Ask `CounterMatch()` before each `CounterControl()`. Leave the resource alone if `GCIT_Family` is `CPUFAMILY_60X`. Details in [Performance](../17_powerpc/performance.md#rules-of-the-resource).

## Loader and Libraries

### L1: Missing shared object

If a shared object that a program needs is missing, the requesters "Failed to load shared object ..." appear as they should. After that the error path frees the address 0x74652031, which is the text "te 1" and no pointer. The result is Guru 0100000F, and with the stock kernel the freeze of K2.

The call comes from elf.library and passes through code of SetPatch. Which of the two supplies the wrong address is not known. Source: x5000-emu, `docs/os4-defects.md` §3 [Live].

With elf.library 54.5 a program with a missing object, and one whose shared object needs a missing object, ended with an error message and "file is not executable"; the system went on [Live]. The change log of FE Update 3 states the repair. The old version was not run with the same two programs, so this is no proof that the path of the first observation is gone.

What to do: install the missing object. The list of needed objects of a program is in its dynamic section, see [Shared objects](../04_executables/shared_objects.md).

### L2: `libz.so.1` is missing

`SYS:SObjs` of the examined disk contains `libz.so.1.2.3` but not the name `libz.so.1` that `libpython25.so` asks for. `C:Python` then fails with L1.

```sh
Copy SYS:SObjs/libz.so.1.2.3 SYS:SObjs/libz.so.1
```

After this Python ran [Live]. The defect belongs to this disk image; an installed system was not checked. The change log of FE Update 2 mentions the links, and the installer of FE Update 3 deletes the old names and links them to `libz.so.1.2.13` [RE]. Source: x5000-emu, `docs/os4-defects.md` §4.

## DOS

### F1: RAM disk and 4 GiB offsets

`ChangeFilePosition()` to 4 GiB + 5 in a file of 10 bytes on `RAM:` succeeds, and the position is 5. The handler uses only the low 32 bits. The result is the same with ram-handler 53.172 and 54.24, the version of FE Update 2 and 3. FastFileSystem and SmartFilesystem return an error, as they should [Live]. Do not test 64-bit file code on `RAM:`. Details: [DOS overview](../05_dos/dos_overview.md).

### F2: ForEach

`ForEach i FROM 1 TO 3 COM "Echo n$i"` crashes with an access through a null pointer inside `C:ForEach` [Live]: 53.3 once, 53.4 in two of two tries.

The cause is in the code of 53.4 (0x01000BD8 and 0x01000BE0): the program checks that `FROM` and `TO` were given and then reads the number for `STEP` through its pointer without a check [RE]. Without `STEP` the pointer is NULL. **With `STEP` the loop works**, in 53.3 and in 53.4 [Live]:

```sh
ForEach i FROM 1 TO 3 STEP 1 COM "Echo n$i"
```

`Lab` and `Skip BACK` with `Eval` do the same job, see [Shell and scripts](../05_dos/shell_and_scripts.md).

### F3: SmartFilesystem above 2 TiB

A partition that began at block 6442450944 of a sparse 5 TiB disk was formatted with SFS\2. The trace of the disk controller shows the writes at block 2147483648, which is the same number without its upper bits [Live]. Whatever lies there is overwritten, and no error is reported. **SmartFilesystem 1.293 is not a file of AmigaOS.** It comes from the Enhancer Software package; the discs and updates of AmigaOS have 1.290 or older, and the X5000 disc has none [RE]. Whether 1.290 has the same defect was not tested. p5020sata.device itself reads above 2 TiB correctly.

What to do: keep every partition below 2 TiB, counted from the start of the disk. Details: [Disks and Partitions](../09_devices/disks_and_partitions.md#large-disks).

### F4: Other limits above 2 TiB

`usbdisk.device` 53.83 returns error −5 for reads beyond block 2^32. `mounter.library` describes a GPT (GUID partition table) partition on a SATA disk of that size with a geometry that does not fit the device. The partition then appears as "Uninitialized", and formatting it would write to the wrong place [Live]. Details as for F3.

### F5: Relative soft links in the root of RAM:

The same program ran on three systems. It made a drawer `RAM:kq` with a file `f` and soft links to both [Live]:

| Link, target text | dos 53.158, ram-handler 53.172 | dos 54.112 and 54.136, ram-handler 54.24 |
|---|---|---|
| `RAM:kl1`, "kq" | `Lock()` fails, error 205 (object not found) | works |
| `RAM:kl3`, "kq/f" | `Lock()` and `Open()` fail, error 205 | works |
| `RAM:kl2`, "RAM:kq" | works | works |
| `RAM:kl1/f`, through the first link | works | works |

Which of the two modules was at fault was not examined. For the old system, make links with an absolute target.

### F6: NGFS loses changes at dismount

NGFS writes its cache 1.5 s after the last change. `FlushVolume()`, `Inhibit()` and `ACTION_FLUSH` return success without writing, and `DismountDevice()` frees the cache [RE] [Live]. A file that was written, closed and "flushed" was gone after an immediate dismount in two of two runs, also with a pause of 1 s; with 2 s it was there [Live] dos 53.158. A reset in this time should lose the same changes [Inferred].

What to do: stop writing, **wait two seconds**, then dismount, reset or switch off. Details: [FlushVolume() Does Not Flush](../05_dos/ngfs.md#flushvolume-does-not-flush).

### F7: NGFS with an invalid root directory

NGFS mounts such a volume without a message to the user. The first access stores an error number through a NULL pointer, at offset 0x9794 of its `.text` section [RE]. The code of the file system runs in the calling program, so this *program* crashes, here Workbench. It keeps the semaphore of the volume, and every later access waits [Live], one case. The log has one hint:

```text
Assert 'ValidRelAddress (gd, address)' failed at src/objutil.c:35
```

The invalid directory was made for the test, by an interrupted write over the journal. Whether a real drive can leave this state is not known. What to do: restart, and do not access this volume from programs with unsaved work. No repair was tested. Details: [The Journal Overwrites Itself](../05_dos/ngfs.md#the-journal-overwrites-itself).

### F8: NGFCheck repairs only a part

After a simulated power cut, 98 blocks of a file were marked as free. `NGFCheck` reported them. After `Repair` the last 37 were still free, and the next check said "looks OK" with return code 0 [Live], one case; the cause was not examined. A new file then got these blocks.

What to do: read the text of the report, not the return code. Copy a file that is reported as "not allocated" to another volume. Details: [Checking: NGFCheck](../05_dos/ngfs.md#checking-ngfcheck).

### F9: Hard links in the root of RAM:

`MakeLink()` with `LINK_HARD` and a name directly in the root, such as `RAM:link`, crashes in ram-handler 54.24. DOS passes no directory lock for the root, and `FSCreateHardLink()` reads offset 12 from it without a test [RE]:

```text
DAR=0x0000000C, ram-handler.kmod+0x4644
```

The code of the handler runs in the calling program, so this *program* crashes. It keeps the lock of the file system; in the test the guest answered no further job until it was restarted [Live], one case, emulated X5000. ram-handler 53.172 of the older system does not have this access [RE]. FE Update 3 contains no ram-handler, so the defect stays.

What to do: create the link in a subdirectory. `RAM:d/link` worked with 54.24 [Live]. Details: [Hard Links on RAM:](../05_dos/examining_objects.md#hard-links-on-ram).

### F10: WaitForChildExit() misses the end of a child

Between its check and its sleep, `WaitForChildExit()` of dos.library 54.112 pauses for 10 ticks [RE]. A child that ends in this time is missed, and the parent sleeps until some other process starts or ends. Children that ended 0, 4 or 7 ticks after the call were noticed only after 3.5 s, when another process of the test ended; with 12 ticks and more the call returned in time [Live], emulated Pegasos II and Sam460ex. Without another process nothing limits the wait.

The autodoc knows the gap, calls it "remotely possible" and limits it to versions before 54.120 [AutoDoc `dos.doc/WaitForChildExit`]. 54.136 was not tested for it. In 53.158 the function is only a stub.

What to do: call `CheckForChildExit()` in a loop with a short `Delay()`, or wait for the death message. Details: [WaitForChildExit() and CheckForChildExit()](../05_dos/dos_internals.md#waitforchildexit-and-checkforchildexit).

## Network

### N1: Name functions without code

`getaddrinfo()`, `freeaddrinfo()`, `gai_strerror()`, `getnameinfo()`, `gethostbyname_r()` and `gethostbyaddr_r()` are declared in the interface. In version 4.307 their slots point to the same function as a reserved slot. It returns 0, and for `getaddrinfo()` 0 means **success**: the program goes on with a NULL list and crashes when it reads it. `gai_strerror()` returns NULL [Live]. A contributor to curl called the first one broken in 2022 [Web: curl pull request 9265]. Use `gethostbyname()` and copy the result. Details: [bsdsocket](../10_networking/bsdsocket.md).

**Fixed in 4.370** of FE Update 3: all six have code, and numeric addresses and ports work [Live]. The change log does not say so. Test the version before you call them, or ask with `SBTC_HAVE_GETHOSTADDR_R_API`: 4.307 does not know the tag, 4.370 answers TRUE [Live].

The function of the C library depends on the same gap. `getaddrinfo()` of newlib 53.62 (FE Update 2) returns −11 with the text "no reentrant resolve functions" [Live], emulated Pegasos II and Sam460ex. That is at least an error a program can see.

### N2: Network interface added again

After `RemoveNetInterface ... FORCE` and a second `AddNetInterface` for the same `rtl8139.device`, the next `ping` crashed inside `bsdsocket.library`:

```text
[HAL_SuspendTaskWithUpdate] Suspending 0x5999F940 with state=2, DAR=0x0000000E, at IP=0x7FC1BB78, LR=0x7FC1BBA4
Trap type: DSI exception
```

The crashed function returns chains of packet buffers to a free list [RE]. In another run, with a test driver and a first `ping` directly after `AddNetInterface`, the same function ran in an endless loop: a buffer in the chain pointed to itself, as it does after being freed twice [Live] [Inferred]. Other runs with the same steps worked. Each failure was observed once and the cause is not known.

What to do: configure interfaces once, at boot. Restart after removing one.

### N3: Service names in getaddrinfo()

With bsdsocket.library 4.370, `getaddrinfo()` accepts a service name, returns 0 for success, and delivers the port 0 [Live]:

| Service, socket type | Result | Port |
|---|---|---|
| "80", `SOCK_STREAM` | 0 | 80 |
| "http" or "telnet", `SOCK_STREAM` | 0 | **0** |
| "nosuchservice", `SOCK_STREAM` | 0 | **0** |
| "telnet", 0 | −8 | – |
| "80", 0, or no hints at all | −8 | – |

`getservbyname("http", "tcp")` in the same program gave 80, so the list of services was readable. By the autodoc an unknown name is an error (`EAI_SERVICE` or `EAI_NONAME`) [AutoDoc `bsdsocket.doc/getaddrinfo`]. A `connect()` to port 0 then fails with a message that does not lead to the cause.

The value −8 is `EAI_SERVICE`. For a number without a socket type the autodoc announces it; ported code that passes NULL for the hints fails for this reason.

What to do: **always set `ai_socktype` in the hints**, and pass the port as a decimal number, or replace a port 0 with the result of `getservbyname()`.

## USB

### U1: Long lines in USB driver descriptions

At start `usbsys.device` reads all files in `DEVS:USB/fdclasses`, icons included. A binary file has long "lines".

| Version | What the line reader does [RE] |
|---|---|
| 53.22 (FE Update 2) | cuts a line at 1024 characters (0x010017EC to 0x01001820) and reports an error in the file |
| 53.31 (FE Update 3) | starts with 1028 bytes. For a longer line it allocates **one** larger buffer of 2052 bytes and copies the **whole** line into it (0x010013A0 to 0x01001454) |

The copy includes the line end, and a zero byte follows. So a line of 2051 characters or more, counted without its end, writes behind the buffer. With a third-party icon, 9418 bytes up to the first line end, "USB stack Process" crashed in every start that was examined, the first time a missing page stopped the copy [Live]:

```text
[HAL_SuspendTaskWithUpdate] Suspending 0x6DBF5AE0 with state=2, DAR=0x6D6CA000, at IP=0x0187111C, LR=0x01871328
```

A shorter line that ends before the next unmapped page would damage foreign memory without a message [Inferred]. Keyboard and mouse go on with the simple drivers from the Kickstart; drivers from disk are not started [Live]. Without the icon the stack started completely, one start [Live].

What to do: keep nothing but driver descriptions in this drawer. Background: [Drivers and Network History](../16_updates/drivers_network_history.md#regression-in-usbsysdevice-5331).

### U2: hid.usbfd without nonvolatile.library

In the start without the icon (U1), `hid.usbfd` 53.23 crashed twice, once for each device: a call through an interface pointer that is NULL (link address 0x01003DC0) [RE] [Live]:

```text
USB FD Starter {6D7F4980}: Unable to open nonvolatile.library v52!
[HAL_SuspendTaskWithUpdate] Suspending 0x6D7F4B00 with state=2, DAR=0x000000CC, at IP=0x7FCE5D4C, LR=0x7FCE2DF8
```

The same driver crashed in the same way with kernel 54.30 [Live]. `hid.usbfd` 53.14 of FE Update 2 survives the missing library. The library never opens in the emulator, which has no NVRAM (nonvolatile memory). **On a real X5000 it is expected to open** [Inferred], so this entry is no explanation for trouble on a board. If the message does appear in the log of a board, the driver of FE Update 2 is the way round [Inferred].

## Input, Windows, Locale

### I1: Nested LockScreen()

If a task calls `LockScreen()` twice, the second call returns FALSE, as documented. Shortly after `UnlockScreen()`, input.device takes an exception inside a call from intuition.library:

```text
[HAL_SuspendTaskWithUpdate] Suspending 0x6FF3A540 with state=2, DAR=0x00000000, at IP=0x0181DAA4, LR=0x019EE1B4
```

From then on no program can open or close a window. Seen in three of three runs; a single lock and unlock is harmless [Live]. FE Update 3 with intuition.library 54.33 does the same, one run: input.device crashed in the same way, and two Shell processes waited for a semaphore that it owned [Live]. With 54.28 of FE Update 2, one run, input.device crashed too. The invalid address is not always 0: there it was `DAR=0x6A15DBDC` [Live]. Details: [Intuition](../08_gui/intuition_os4.md#nested-lockscreen).

### I2: Catalogs in UTF-8

`OpenCatalog()` with `OC_WantedCodeSet` 106 passes NULL to `strlen()` [RE] [Live]. The value 3, US-ASCII, does the same [Live]. The crashed task keeps a semaphore of locale.library, so Workbench and the Shells soon wait, too: seen with 54.57 [Live]. Open the catalog without the tag and convert the strings. Details: [Locale and Character Sets](../11_libraries/locale_and_charsets.md#asking-for-utf-8-crashes).

### I3: Mouse axes in AmigaInput

In event mode, `AIN_ReadDevice()` reported x = 13, y = 0 after a movement of (9, 4), in three of three runs. The events are correct [Live]. Use either events or polling, not both. Details: [AmigaInput](../09_devices/amigainput.md).

### I4: GetInterface() on keyboard.device

The device exports only `__device`. `GetInterface()` on its base returned 0xFFFFFFFF for `main` and for an invented name; nine other devices returned NULL or a valid pointer. The same with exec 54.30 and 54.57 [Live]. A test for "not NULL" passes, and `DropInterface()` on that value did not return in earlier tests [Live]; that this value is the reason is a conclusion [Inferred]. Use the device through its commands only. Details: [Device Model](../09_devices/device_model.md).

## Graphics

### G1: PCIGraphics.card loses the start of video memory

To read the ROM of the graphics card, the driver changes the mapping of the first 64 KiB of video memory and passes the effective address as the physical one. On the X5000 the two differ. The mapping is not restored correctly, and everything that is written to the first 64 KiB is lost. The hardware pointer image lies there.

It concerns classic Radeon cards (R100 and R200 family) with a ROM. The RadeonHD driver of a normal X5000 does not use this path. Source: x5000-emu, `docs/os4-defects.md` §6 [RE] [Live].

### G2: ATIRadeon.chip and PCI addresses

The driver uses the bus address from `Physical` of a resource range as a pointer. On the X5000 with kernel 53.89 nothing is mapped at this address, and the driver stops with a data storage exception [RE] [Live]. The driver is active in the kicklayout of the X5000 disc [RE], but only a card of the R100 to R300 families brings it into use.

From kernel 54.30 on, `Physical` holds the CPU address, the same as `BaseAddress` [RE] [Live], so the mistake should have no effect there [Inferred]; the unpatched driver was not tested with it. A driver of your own must use `BaseAddress`, see [Graphics Drivers](../06_graphics/graphics_drivers.md#using-the-bus-address-as-a-cpu-pointer) and [PCI Express](../01_hardware/pcie.md). Source for the crash: x5000-emu, `docs/radeon.md` §7.

### G3: Negative offsets in compositing

ATIRadeon.chip compares negative values of `COMPTAG_OffsetX` and `COMPTAG_OffsetY` as unsigned numbers. The rectangle seems empty; the call returns success and draws nothing [RE]. Enlarge `COMPTAG_SrcX` and `COMPTAG_SrcY` instead. Details: [Compositing](../06_graphics/compositing.md).

### G4: Forced software composition

`CompositeTags()` with `COMPFLAG_ForceSoftware` and a set of mixed source formats jumped to address 0 inside graphics.library [Live]. The format that causes it was not isolated. With graphics.library 54.256 each of the 21 source formats alone, copied 1:1 to an ARGB bitmap with this flag, worked [Live]. This does not prove a repair: the first test used a mixture and other operations. Convert unusual formats to ARGB first.

## Not Defects of AmigaOS

These were suspected first and turned out to be something else:

| Observation | Cause |
|---|---|
| The second card on a PCI Express controller got no interrupts | the emulator rotated the interrupt pins; corrected there. A real root port has only one device |
| TuneNet "hangs the machine" at start | K1: the program starts several processes at once |
| No sound with an SB128 card | the audio settings of the disk name a mode of another card |
| `usbsys.device` executes instructions that the e5500 does not have (`lswi`, `stswi`) | intended or at least harmless: the kernel emulates them |

Source: x5000-emu, `docs/os4-defects.md` §1, §5, §7, and `docs/debugging-boot.md` §10.8.

## Reporting a New One

A useful entry has: module and version (`Version FULL FILE ...`), the smallest program or command sequence, the number of attempts and failures, the crash log as text, and whether the machine is a real one. Without the count nobody can tell later whether a change helped.

## References

- x5000-emu, `docs/os4-defects.md`, `docs/os4-pager-deadlock.md`, `docs/graphics-drivers.md`, `docs/debugging-boot.md`
- Serial logs of the emulated X5000, kernels 53.89, 54.30 and 54.57 [Live]. The 54.57 kernel carries no patch of pager or alert code
- FE Update 2 and 3 archives: change logs, module files [RE]
- [curl pull request 9265](https://github.com/curl/curl/pull/9265): `getaddrinfo()` on AmigaOS 4.x

## See Also

- [Reading crash logs](crash_logs.md)
- [Regressions](../16_updates/regressions.md): which release brought or removed a defect
- [Kernel debug output](kernel_debug_output.md)
- [Module versions](../15_references/module_versions.md): what the examined disk contains
- [Virtual memory and pager](../03_exec/virtual_memory_pager.md)
