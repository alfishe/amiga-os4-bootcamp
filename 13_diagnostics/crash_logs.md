[← Home](../README.md) · [Diagnostics](README.md)

# Reading Crash Logs

> **Type**: guide
> **Applies to**: AmigaOS 4.1 Final Edition (exec 53.89, GrimReaper 53.19); logs taken from the debug kernel in the QEMU X5000 machine

## Overview

A program crashes, and the Grim Reaper window says "DSI (Data Storage Interrupt) on address 0x7fc1bb78". That is a precise statement and nearly useless on its own: which program line is 0x7fc1bb78? AmigaOS 4 loads every program to a different place, so the number is worth something only together with the module list and the stack trace in the full crash log.

The full log answers three questions in this order: **what** happened (the kind of exception and the address that was accessed), **where** (module and offset), and **how the program got there** (the stack trace). This guide goes through a real log line by line, shows how to turn an offset into a source line, and names the places where the log itself is wrong. There are several: on the X5000 it describes a store as a load, and section offsets are too small, by 4 or by 36 bytes.

## Prerequisites

- The program that crashed, exactly the same file, or better a copy of the same build that was not stripped
- `ppc-amigaos-addr2line`, `-readelf` and `-objdump` from the SDK
- What happens in the kernel: [When a task crashes](../03_exec/execsg_overview.md#when-a-task-crashes)

## Steps

### Step 1: Get the log

Two programs report a crash, and they are easily confused:

```mermaid
flowchart TB
    EX["Exception in a task"] --> H["Kernel: default trap handler"]
    H -->|"suspend, state 7 = crashed"| T["Crashed task, still in memory"]
    H --> S["Debug output: short dump, 'Temporary stack trace'"]
    H --> R["Kernel process reaper.task"]
    R --> L["Debug output: 'Crashed process: ...', full report"]
    R -->|"starts"| G["SYS:System/GrimReaper: window"]
    G --> F["Crashlog_*.txt in the crash log directory"]
    G -->|"Kill, Continue Program, Attach to GDB"| T
```

| Source | How to get it |
|---|---|
| Window | "More..." opens the details; "Write Crash Log" saves them as `Crashlog_<task>_<date>_<time>.txt`. The directory is a setting, stored as the tool type `LOGDIR` of the icon `SYS:System/GrimReaper`; on the examined disk it is `RAM:`, which is gone after a reset [RE] |
| Debug output | the kernel's own report, in the memory buffer (`C:DumpDebugBuffer`) or on the serial port. It also exists when the desktop is dead. See [Kernel debug output](kernel_debug_output.md) |

"Attach to GDB" needs GDB on the Amiga; it is not part of the examined system disk.

A crashed task is suspended, not removed. All its memory, locks and open files stay as they were. That is why the window can offer a debugger, and why the program cannot simply be started again if it held something exclusive.

### Step 2: What happened

The logs on this page come from a real case: `ping` crashed inside `bsdsocket.library` after a network interface had been removed and added again [Live] (see [Known defects](known_defects.md)). The window says:

```text
Guru Meditation: 80000003
Task 0x5999f940 ("C:ping")
generated an error of type DSI (Data Storage Interrupt)
on address 0x7fc1bb78
Redzone was not damaged
Stackpointer is inside bounds
```

The debug output of the kernel begins with:

```text
[HAL_SuspendTaskWithUpdate] Suspending 0x5999F940 with state=2, DAR=0x0000000E, at IP=0x7FC1BB78, LR=0x7FC1BBA4
Trap type: DSI exception
Machine State (verbose): [Critical Ints on] [ExtInt on] [User] [FPU on] [IAT on] [DAT on] 
DSISR: 00000000  DAR: 0000000E
```

- **Guru Meditation 80000003** is `ACPU_AddressErr`, the number for every bad access [SDK: `exec/alerts.h`]. It adds nothing to the exception type. Other numbers come from `Alert()` and are listed in the header.
- **DSI** (data storage interrupt): a load or store failed. The address that was accessed is **DAR**, *not* the "on address" of the window, which is the instruction.
- **ISI** (instruction storage interrupt): the processor could not fetch an instruction. The program jumped to a wrong place, and IP is that place.

The value of DAR (or of IP for an ISI) usually gives the cause away:

| Address | Likely cause |
|---|---|
| 0x00000000 to about 0x1000 | a NULL pointer; the value is the offset of the field. Here 0x0E. If the instruction is an `lwz` shortly before `mtctr`, an interface was never obtained: the value is the [offset of the method](reverse_engineering_elf.md#step-2-the-call-pattern), 60 or more. Page 0 is not mapped, so this load already fails [Live], see [Address Map](../01_hardware/address_map.md) |
| IP = 0x00000000 | call through a NULL function pointer, for example an empty slot of an interface [Inferred]. With kernel 54.28 or 54.30 on the X5000 also an illegal instruction or a `trap`: [K8](known_defects.md#k8-program-exceptions-jump-to-address-0) |
| 0xDEADBEEF, 0xFEFEBEEF, or near them | freed memory, with the kernel option `munge` [Web]. The wiki contradicts itself about the release kernel; the code of the release kernel 53.89 has the option too [RE], see [Kernel Cold Start](../02_boot/kernel_coldstart.md). 0xDEADBEEF was confirmed for `FreeVec()` on exec 53.89 [Live]; memory freed with newlib's `free()` is not filled |
| 0xABADCAFE, or near it | memory that was never initialized, with `munge` [Web], confirmed on exec 53.89 [Live] |
| 0xCCCCCCCC, or near it | the links of a node that was already removed from its list, for example a second `WaitIO()` on one request; seen with the debug kernel [Live], see [AHI audio](../09_devices/ahi_audio.md) |
| a value that reads as ASCII, such as 0x74652031 "te 1" | text was written over a pointer |
| just below the stack of the task | stack overflow; check the "Stack pointer" line |

The small offset is worth the time: find the structure whose field lies at that offset.

### Step 3: Do not trust the explanation, read the instruction

The verbose lines of the report were written for processors with a classic DSISR register. The e5500 of the X5000 reports the reason in another format, and the text can be wrong. From another crash [Live]:

```text
DSI verbose error description: Page not found in hash table (page fault)
Access was a load operation
DSISR: 00800000  DAR: 0000000C
...
>01871F50: 91D9000C   stw               r14,12(r25)
```

The instruction is a **store**. All 14 DSI reports that were examined say "load", among them three with DSISR 0x00800000, which is the store bit of the Book E register ESR [Manual: e5500 Core Reference Manual Rev. 4, table 2-7]: the same value appears in the line "Exception Syndrome Register (ESR)" of the same report. In 9 of the 14 the text also claims "Access not allowed by page protection" next to "Page not found", which cannot both be the reason. The kernel 53.89 tests another bit; 54.30 and 54.57 test the right one [RE], and 54.57 reported a store as a store [Live]. The contradictory second text is still there: [K5](known_defects.md#k5-wrong-statements-in-crash-reports).

The report of 54.30 depends on the machine `[Live]`, emulated:

| Machine | Reason registers in the report | Extra parts |
|---|---|---|
| Pegasos II (G4) | DSISR and DAR; the text "Access was a store operation" was right for a store (DSISR 42000000) | `V0` to `V31`, VSCR, VRSAVE |
| Sam460ex | ESR and DEAR | registers of critical and machine check exceptions, all entries of the TLB (translation lookaside buffer) |

So decide with the marked line of the disassembly, the register dump and DAR:

```text
 7FC1BB74: 813F001C   lwz               r9,28(r31)
>7FC1BB78: 8169FFFC   lwz               r11,-4(r9)
```

`r9` in the register dump is 0x00000012, and 0x12 − 4 = 0x0E = DAR. So r9 is not a pointer, and it was loaded one instruction earlier from offset 28 of the structure at r31. The structure is damaged or is not what the code expects.

Registers r0 to r31 are printed in rows of eight; the row numbers are 0, 8, 16, 24. By the calling convention r1 is the stack pointer, r3 to r10 are arguments (r3 also the result), r11 and r12 are scratch, r14 to r31 belong to the function and survive calls. A register with a number from 14 up often still holds a local variable of a *caller*.

### Step 4: Where: module, section, offset

```text
ip : module LIBS:bsdsocket.library at 0x7FC1BB78 (section 5 @ 0x40B54)
lr : module LIBS:bsdsocket.library at 0x7FC1BBA4 (section 5 @ 0x40B80)
```

| Form | Meaning |
|---|---|
| `module X at A (section n @ o)` | a file loaded from disk; no symbols found |
| `X:func()+0x210 (section 1 @ 0x658)` | the same, and the file has a symbol table |
| `native kernel module Kickstart/dos.library.kmod+0x000255c8` | a Kickstart module; the offset counts from the start of its `.text` section, see [Reverse Engineering ELF Files](reverse_engineering_elf.md#kickstart-modules) |
| `68k kernel module` | the same for 68k modules |
| `module X at 0x00000001 (section 0 @ 0xFFFFFFDC)` | **not a match.** The register held a small number; ignore the line |

"Registers pointing to code" only says that the *value* of a register lies in the range of a module. Data addresses are listed too.

**The offset is too small, with 53.89 by 4.** It was compared with the files for `C:ping`, `LIBS:bsdsocket.library` and two test programs: in each of 14 cases the address in the file is the start of `.text` + offset + 4 [Live] [RE]. A stack trace with symbols shows it directly, because `_start()` begins at the start of the section:

```text
RAM:program:_start()+0x1e0 (section 1 @ 0x1DC)
```

The likely reason is that a DOS segment begins with a 4-byte link word and the log counts from there [Inferred]. The section number is no ELF section index either: the `debug` interface calls it "DOS segment number" [SDK: `exec/debug.h`]. In both system files the log says 5 for code, while `.text` is ELF section 1. **In 54.30 and 54.57 the difference depends on the section number.** In "section 1" and higher it is 4, as before. Where the report says "section **0**", it was 0x24 (36) in all three files that were compared: `C:ForEach` 53.4, `DEVS:USB/fd/hid.usbfd` 53.23 and `LIBS:locale.library` 54.2 [Live] [RE]. The report said 0xB68 for `C:ForEach`, and the instruction is at 0xB8C. The reason was not traced. So check the result: the words in "Disassembly of crash site" must stand in the file at the address you computed.

The offset alone does not identify the section, because each one counts from 0: in the same report r3 points to `section 4 @ 0x95C`, which is data. The lines for ip, lr and the stack trace are code, so they belong to `.text`.

To get the source line:

```sh
ppc-amigaos-readelf -S program | grep ' .text'      # address column, for example 010000b4
ppc-amigaos-addr2line -f -e program.debug 0x10007a4 # 0x010000b4 + 0x6F0, see below
```

- For **ip**, add offset + 4; with 54.x and "section 0", offset + 0x24.
- For **lr and the stack trace**, add only the offset; with 54.x and "section 0", offset + 0x20. These are return addresses: they point behind the call. The missing 4 bytes lead to the call instruction itself, which is the line you want. In the test program below, 0x10007a4 gave `bt.c:20`, the call, and 0x10007a8 gave `bt.c:21`.

The picture shows why these are not four rules but one. The log counts from an origin that is shifted by a fixed amount. For lr, the shifted number happens to contain the step back to the call that you need anyway.

<img src="assets/crash_log_offset_shift.svg" width="940" alt="The log prints 0x6F0 for the instruction at offset 0x6F4: adding 4 gives the instruction itself, adding nothing gives the call before it; with section 0 of a 54.x kernel the shift is 0x24">

*Upper part: the test program below, exec 53.89, emulated X5000 [Live] [RE]. Lower part: `C:ForEach` 53.4 with a 54.x kernel [Live] [RE]; its report gave an ip, the lr arrow applies the same shift. The shifts are measured, their cause is not proven.*

Compile with `-g` and keep that file; ship a copy that went through `ppc-amigaos-strip`. Stripping does not move the code, so the offsets of the shipped file are valid in the unstripped one.

### Step 5: How it got there: the stack trace

```text
Stack trace:
(0x55C3F930) module LIBS:bsdsocket.library at 0x7FC1BB78 (section 5 @ 0x40B54)
(0x55C3F950) module LIBS:bsdsocket.library at 0x7FC1BBA4 (section 5 @ 0x40B80)
(0x55C3F990) module LIBS:bsdsocket.library at 0x7FBFE00C (section 5 @ 0x22FE8)
...
(0x55C3FBC0) module C:ping at 0x7F6FA0BC (section 5 @ 0x1098)
(0x55C3FBF0) module C:ping at 0x7F6FB2F4 (section 5 @ 0x22D0)
...
(0x55C3FF90) native kernel module Kickstart/dos.library.kmod+0x000255c8
```

Read from the top: the crash, then the callers. The first line is ip. The second is the **link register**, and it is only sometimes a caller. LR holds the return address of the *last call that the function made*. Here 0x7FC1BBA4 lies in the crashed function itself, behind a call that had already returned.

The report leaves out the real caller in that case. The kernel's short dump of the same crash has it:

```text
Temporary stack trace:
#0: 0x7FC1BB78
#1: 0x7FBEF818
#2: 0x7FBFE00C
```

0x7FBEF818 is in the function that called the crashed one, and the full report does not mention it. The same happened in the crash with the `stw`: the program's `main()` is missing in the full trace and present in the short one [Live]. So compare both traces, and look for the missing link among the registers.

The first line from *your* program is the place to start: this call was made with bad arguments or in a bad state. A crash inside a library is more often caused by the caller than by the library. For a crash in the functions that allocate or free memory, the damage was done earlier and elsewhere; the trace shows the victim.

The lines at the end, `dos.library.kmod` and the kernel, are the start-up of the process and always the same.

### Step 6: The stack

```text
Stack pointer (0x55C3F930) is inside bounds
Redzone is OK (4)
```

"Inside bounds" says that the stack pointer lies in the task's stack *at the time of the crash*. It does not exclude an overflow in a function that has returned. The meaning of the number after "Redzone is OK" is not documented.

## Complete Example: Your Own Stack Trace

The functions behind the report are public: the `debug` interface of `exec.library` [AutoDoc: `exec.doc/StackTrace`, `exec.doc/ObtainDebugSymbol`]. This program prints the call chain of a process that waits, which is what you need when a program hangs instead of crashing.

```c
/* Print the call chain of a waiting process: module, segment and offset of
   each return address, and the source line if the file has debug information. */
#include <dos/dostags.h>
#include <exec/debug.h>
#include <exec/exectags.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <stdio.h>

struct DebugIFace *IDebug;            /* declared by proto/exec.h */
static struct Task *mainTask;

__attribute__((noipa)) static uint32 inner(uint32 mask)
{
    return IExec->Wait(mask) + 1;      /* "+ 1": keep this stack frame */
}

__attribute__((noipa)) static uint32 outer(uint32 mask)
{
    return inner(mask) + 1;
}

static int32 child(STRPTR args UNUSED, int32 len UNUSED, struct ExecBase *sb UNUSED)
{
    outer(SIGBREAKF_CTRL_C);
    return RETURN_OK;
}

static int32 frame(struct Hook *hook UNUSED, struct Task *task UNUSED,
                   struct StackFrameMsg *msg)
{
    struct DebugSymbol *s;

    if (msg->State != STACK_FRAME_DECODED) {
        printf("%p: broken frame, state %lu\n", msg->StackPointer, msg->State);
        return 0;
    }
    printf("%p: %p", msg->StackPointer, msg->MemoryAddress);
    s = IDebug->ObtainDebugSymbolTags(msg->MemoryAddress, TAG_DONE);
    if (s) {
        printf("  type %lu %s", s->Type, s->Name ? s->Name : "?");
        if (s->Type == DEBUG_SYMBOL_MODULE || s->Type == DEBUG_SYMBOL_MODULE_STABS)
            printf(" section %lu @ 0x%lX", s->SegmentNumber, s->SegmentOffset);
        else
            printf(" + 0x%lX", s->Offset);
        if (s->SourceFunctionName)
            printf("  %s() %s:%lu", s->SourceFunctionName,
                   s->SourceFileName ? s->SourceFileName : "?", s->SourceLineNumber);
        IDebug->ReleaseDebugSymbol(s);
    }
    printf("\n");
    return 0;                          /* 0 = go on */
}

int main(void)
{
    struct Hook *hook;
    struct Process *p;
    int rc = RETURN_FAIL;

    mainTask = IExec->FindTask(NULL);
    IDebug = (struct DebugIFace *)IExec->GetInterface((struct Library *)SysBase, "debug", 1, NULL);
    hook = IExec->AllocSysObjectTags(ASOT_HOOK, ASOHOOK_Entry, frame, TAG_DONE);
    if (IDebug && hook) {
        IExec->SetSignal(0, SIGF_CHILD);
        p = IDOS->CreateNewProcTags(NP_Entry, child, NP_Name, "waiting child", NP_Child, TRUE,
                NP_NotifyOnDeathSigTask, mainTask, TAG_DONE);
        if (p) {
            IDOS->Delay(10);           /* let it reach Wait() */
            IExec->SuspendTask(&p->pr_Task, 0);
            printf("child() is at %p\n", child);
            IDebug->StackTrace(&p->pr_Task, hook);
            IExec->RestartTask(&p->pr_Task, 0);
            IExec->Signal(&p->pr_Task, SIGBREAKF_CTRL_C);
            IExec->Wait(SIGF_CHILD);   /* our code must stay until it has ended */
            rc = RETURN_OK;
        }
    }
    IExec->FreeSysObject(ASOT_HOOK, hook);
    IExec->DropInterface((struct Interface *)IDebug);
    return rc;
}
```

Output of a build with `-O2 -gstabs` on the emulated X5000, without the lines for the kernel and `dos.library` [Live]:

```text
child() is at 0x7fbd87dc
0x55ffaf70: 0x7fbd87c8  type 5 RAM:program section 1 @ 0x6F0  outer() bt.c:20
0x55ffaf80: 0x7fbd87f0  type 5 RAM:program section 1 @ 0x718  child() bt.c:25
```

Four observations from these runs:

- `inner()`, which called `Wait()`, is missing. It is the same gap as in the crash report: the function that called the kernel directly does not appear.
- Source lines appear only with `-gstabs`. A build with DWARF (`-gdwarf-2`) gave the function names, and the line came out as 0. `addr2line` on the development machine reads both formats.
- Without `-g` the names still come from the symbol table.
- `noipa` is there for a reason. With plain `noinline` at `-O2` GCC changed the functions into jumps, and `outer()` vanished from the trace. An optimized program has fewer frames than its source has calls.

`SuspendTask()` stops the process wherever it is. Do not suspend a process that may hold a lock you need: `printf()` with the console handler's process suspended would not return [Inferred].

## Troubleshooting

### The report stops after "Disassembly of crash site:"

This is a defect of 53.89; 54.30 and 54.57 print "No Disassembly (ISI)" and go on, see [K6](known_defects.md#k6-crash-report-cut-off). If ip is not a readable address, for example 0 after a call through a NULL pointer, the reporter crashes while it disassembles that address. This happened in all four crashes of this kind [Live]:

```text
Disassembly of crash site:
[HAL_DfltTrapHandler] *** Warning: Fatal exception in task 0x5B67C340 (Background CLI, etask = 0xEFB04900) at ip 0x01813250
...
[HAL_SuspendTaskWithUpdate] *** Warning: Suspending an already suspended task
[HAL_SuspendTaskWithUpdate]              Aborting to prevent infinite recursion
```

The second exception is not yours. Use the register dump above it: LR is the return address of the bad call, so it tells where the call was made.

### The report stops after "Registers pointing to code:" and the machine freezes

The crash was a bad free, and the kernel held a lock that the reporter needs. See [K2 in Known defects](known_defects.md#k2-alert-with-the-memory-lock-held).

### One crash, then many

If a shared part of the system is damaged, other tasks follow within seconds. One log of this project shows a program, the screen blanker, `compose.task`, GrimReaper itself and `idle.task` crashing one after the other, the last four at the same instruction [Live]. Only the first report matters.

### The task name is "Background CLI"

The kernel lines use the name of the task. The line `Crashed process: C:ping` of the report has the name of the command.

## Pitfalls

### Computing with the load address of another run

The same program is loaded to another address each time, and Kickstart modules move when the list of modules changes. Only module and offset can be compared between two logs.

### Using a different build

An offset in a file that was compiled again after a one-line change points to a wrong but plausible line. Keep the unstripped file of each release. A version string in the program identifies it.

### Pressing "Kill" and continuing work

Killing removes the task, not the damage. Memory, locks and messages of the program stay. Save the log, then restart before trusting a second test.

### What Linux programmers get wrong

There is no core file. The state exists only while the crashed task is in memory; write the log or attach GDB before killing it. "Segmentation fault" corresponds to DSI and ISI, but there is no process address space whose removal would clean up.

## References

- SDK: `exec/tasks.h` (`TS_CRASHED`, `STF_CRASHED`), `exec/debug.h`, `exec/alerts.h`; `exec.doc/StackTrace`, `exec.doc/ObtainDebugSymbol`, `exec.doc/SuspendTask`
- Serial logs of 14 data and 4 instruction storage exceptions in the emulated X5000, debug kernel 53.89 [Live]
- Strings of `SYS:System/GrimReaper` 53.19 and of the kernel 53.89 [RE]
- [Debug Kernel, wiki.amigaos.net](https://wiki.amigaos.net/wiki/Debug_Kernel) for the values of `munge`
- e5500 Core Reference Manual, Rev. 4, section 2.9.6 (ESR) [Manual]

## See Also

- [Kernel debug output](kernel_debug_output.md): where the log goes and how to get more of it
- [Known defects](known_defects.md): crashes that are not your fault
- [ExecSG overview](../03_exec/execsg_overview.md): what protects what
- [ELF executables](../04_executables/elf_executables.md): segments and sections
- [Exec structures](../03_exec/execbase_and_structures.md): offsets for DAR values
