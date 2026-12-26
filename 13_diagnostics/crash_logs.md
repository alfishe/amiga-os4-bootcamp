[← Home](../README.md) · [Diagnostics](README.md)

# Reading Crash Logs — Exception, Registers, Source Line, Stack Trace

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 Final Edition; the examples come from an X5000 with exec 53.89 and the debug kernel, differences in 54.30 and 54.57 are marked

## Overview

When a program does something the processor cannot carry out, such as reading from an address that is not mapped, AmigaOS 4 stops it and writes a **crash log**. This is a text with the kind of error, the contents of the processor registers, the place in the code and the chain of function calls that led there. A window with the name Grim Reaper reports the crash and can save the log to a file.

The log answers three questions: **what** happened, **where**, and **how the program got there**. This guide goes through a real one line by line and turns an address into a line of source code.

The window alone is not enough for that. It says, for example, "DSI (Data Storage Interrupt) on address 0x7fc1bb78". That is a precise statement and nearly useless on its own, because AmigaOS 4 loads every program to a different place. The number is worth something only together with the module list and the stack trace in the full log.

The log also contains errors of its own. On the X5000 it describes a store as a load, and its section offsets are too small, by 4 or by 36 bytes. Each step says what you can believe.

You should be able to read C and know what a pointer is. A few lines of PowerPC assembly appear below and are explained; [PowerPC ABI](../04_executables/ppc_abi.md) has the background.

## Prerequisites

- The program that crashed, exactly the same file, or better a copy of the same build that was not stripped
- `ppc-amigaos-addr2line`, `-readelf` and `-objdump` from the SDK
- What happens in the kernel: [When a task crashes](../03_exec/execsg_overview.md#when-a-task-crashes)

## The Short Way

For a crash in your own program, with a copy of the file that still has its debug information, this is often all you need:

1. Save the log with "More..." and "Write Crash Log" in the Grim Reaper window.
2. Find the line that begins with `ip :`. It names the module, the section and the offset of the instruction that failed.
3. Add the start address of the `.text` section, the offset and 4, and give the sum to `addr2line`:

```sh
ppc-amigaos-readelf -S program | grep ' .text'      # start of the code, for example 010000b4
ppc-amigaos-addr2line -f -e program.debug 0x10007a8 # 0x010000b4 + offset 0x6F0 + 4
```

4. If the `ip :` line names a library, take the first line of the stack trace that names your program, and leave out the 4.

With a kernel 54.x and "section 0" in the line, the numbers are different: add 0x24 for the `ip :` line, and 0x20 for a line of the stack trace. [Step 4](#step-4-where-module-section-offset) says why.

The same rules as a decision, from the `ip :` line to the number that `addr2line` gets:

```mermaid
flowchart TB
    L["Line 'ip :' of the saved log"] --> Q1{"Which module<br/>does it name?"}
    Q1 -->|"your program"| Q2{"Kernel 54.x and<br/>'section 0'?"}
    Q1 -->|"a library or a<br/>Kickstart module"| ST["First line of the stack trace<br/>that names your program"]
    ST --> Q3{"Kernel 54.x and<br/>'section 0'?"}
    Q2 -->|"no"| A1["start of .text<br/>+ offset + 4"]
    Q2 -->|"yes"| A2["start of .text<br/>+ offset + 0x24"]
    Q3 -->|"no"| B1["start of .text<br/>+ offset"]
    Q3 -->|"yes"| B2["start of .text<br/>+ offset + 0x20"]
    A1 & A2 --> I["addr2line: the line<br/>that failed"]
    B1 & B2 --> C["addr2line: the line<br/>of the call"]
```

The steps below explain each part, and what to do when this does not work.

## Steps

### Step 1: Get the Log

Two programs report a crash, and they are easily confused. The kernel writes its own report to the debug output, in the memory buffer or on the serial port. The Grim Reaper is an ordinary program with a window, started by the kernel afterwards.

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

In the window, "More..." opens the details, and "Write Crash Log" saves them as `Crashlog_<task>_<date>_<time>.txt`. Look at the directory before you rely on it. It is a setting, the tool type `LOGDIR` of the icon `SYS:System/GrimReaper`, and on the disk that we examined it was `RAM:`, which is gone after a reset.[^window] "Attach to GDB" needs GDB on the Amiga, which was not on that disk either.

The kernel's report is the one to use when the desktop is dead. Read it with `C:DumpDebugBuffer` or record it from the serial port, as described in [Kernel debug output](kernel_debug_output.md).

Both reports of one crash follow each other in the debug output. The picture shows their blocks in the order in which they are printed, and names the step of this guide that reads each one:

<img src="assets/crash_report_anatomy.svg" width="980" alt="Blocks of a crash report in their order: the kernel's suspending line, trap type with DSISR and DAR, and temporary stack trace; then the full report with the process name, the verbose description, the registers, the disassembly of the crash site, the registers pointing to code with the ip and lr lines, the stack trace and the state of the stack">

*Three blocks are marked in red: the description that can be wrong, and the two places where a report of a defective kernel ends early. If your log stops at one of them, go to [Troubleshooting](#troubleshooting).*[^anatomy]

A crashed task is suspended, not removed. All its memory, locks and open files stay as they were. That is why the window can offer a debugger, and why the program cannot simply be started again if it held something exclusive.

### Step 2: What Happened

The logs on this page come from a real case. A network interface had been removed and added again, and then `ping` crashed inside `bsdsocket.library` (see [Known defects](known_defects.md)). The window said:

```text
Guru Meditation: 80000003
Task 0x5999f940 ("C:ping")
generated an error of type DSI (Data Storage Interrupt)
on address 0x7fc1bb78
Redzone was not damaged
Stackpointer is inside bounds
```

The debug output of the kernel began with:

```text
[HAL_SuspendTaskWithUpdate] Suspending 0x5999F940 with state=2, DAR=0x0000000E, at IP=0x7FC1BB78, LR=0x7FC1BBA4
Trap type: DSI exception
Machine State (verbose): [Critical Ints on] [ExtInt on] [User] [FPU on] [IAT on] [DAT on] 
DSISR: 00000000  DAR: 0000000E
```

`state=2` in the first line is the state the task had *before* the kernel stopped it: 2 is running ([Tasks and Scheduling](../03_exec/tasks_and_scheduling.md#states)). Afterwards the task is in state 7, crashed.

The Guru number adds nothing here: 80000003 is `ACPU_AddressErr`, the number for every bad access. Other numbers come from `Alert()` and are listed in `exec/alerts.h`.

The type of the exception does say something. A **DSI** (data storage interrupt) is a load or store that failed. The address that was accessed is **DAR**, *not* the "on address" of the window, which is the instruction. An **ISI** (instruction storage interrupt) means that the processor could not fetch an instruction. The program jumped to a wrong place, and IP is that place.

The value of DAR, or of IP for an ISI, usually gives the cause away:

| Address | Likely cause |
|---|---|
| 0x00000000 to about 0x1000 | a NULL pointer; the value is the offset of the field. Here 0x0E. If the instruction is an `lwz` shortly before `mtctr`, an interface was never obtained: the value is the [offset of the method](reverse_engineering_elf.md#step-2-the-call-pattern), 60 or more. Page 0 is not mapped, so this load already fails, see [Address Map](../01_hardware/x5000/address_map.md) |
| IP = 0x00000000 | call through a NULL function pointer, for example an empty slot of an interface. With kernel 54.28 or 54.30 on the X5000 also an illegal instruction or a `trap`: [K8](known_defects.md#k8-program-exceptions-jump-to-address-0) |
| 0xDEADBEEF, 0xFEFEBEEF, or near them | freed memory, with the kernel option `munge`, see [Kernel Cold Start](../02_boot/kernel_coldstart.md). Memory freed with newlib's `free()` is not filled |
| 0xABADCAFE, or near it | memory that was never initialized, with `munge` |
| 0xCCCCCCCC, or near it | the links of a node that was already removed from its list, for example a second `WaitIO()` on one request; seen with the debug kernel, see [AHI audio](../09_devices/ahi_audio.md) |
| a value that reads as ASCII, such as 0x74652031 "te 1" | text was written over a pointer |
| just below the stack of the task | stack overflow; check the "Stack pointer" line |

The small offset is worth the time: find the structure whose field lies at that offset.[^addresses]

### Step 3: Which Instruction Failed

Decide with the instruction, not with the explanation in the report. The verbose lines of the report were written for processors with a classic DSISR register. The e5500 of the X5000 reports the reason in another format, and the text can be wrong. From another crash:

```text
DSI verbose error description: Page not found in hash table (page fault)
Access was a load operation
DSISR: 00800000  DAR: 0000000C
...
>01871F50: 91D9000C   stw               r14,12(r25)
```

The instruction is a **store**. Every one of 14 such reports from kernel 53.89 said "load", and 9 of them also claimed "Access not allowed by page protection" next to "Page not found", which cannot both be the reason. The kernel tests the wrong bit of the register. 54.30 and 54.57 test the right one, but the contradictory second text is still there ([K5](known_defects.md#k5-wrong-statements-in-crash-reports)).[^esr]

On the X5000 the number after `DSISR:` is this register, the ESR. For a DSI, 0x00800000 means a store or a cache instruction that counts as one, such as `dcbz`; 0x01000000 is added for a floating-point load or store. For an ISI it says nothing: a jump to an unmapped page does not change the register.

Other machines print other registers. With 54.30, a Pegasos II (G4) shows DSISR and DAR, was right about a store, and adds the vector registers `V0` to `V31`, VSCR and VRSAVE. A Sam460ex shows ESR and DEAR, the registers of critical and machine check exceptions, and all entries of the TLB (translation lookaside buffer).[^machines]

So decide with the marked line of the disassembly, the register dump and DAR:

```text
 7FC1BB74: 813F001C   lwz               r9,28(r31)
>7FC1BB78: 8169FFFC   lwz               r11,-4(r9)
```

`r9` in the register dump is 0x00000012, and 0x12 − 4 = 0x0E = DAR. So r9 is not a pointer, and it was loaded one instruction earlier from offset 28 of the structure at r31. The structure is damaged or is not what the code expects.

Registers r0 to r31 are printed in rows of eight; the row numbers are 0, 8, 16, 24. By the calling convention r1 is the stack pointer, r3 to r10 are arguments (r3 also the result), r11 and r12 are scratch, r14 to r31 belong to the function and survive calls. A register with a number from 14 up often still holds a local variable of a *caller*.

### Step 4: Where: Module, Section, Offset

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
| `native kernel module kernel+0x0001daa4` | the kernel file itself; the offset counts from the start of its `.text`, which is loaded at 0x01800000 on the X5000 |
| a bare number such as `IP=0x0181DAA4`, `#1: 0x7FBEF818` or "called from 0x01856AB8" | the kernel's own lines do not always name the module: see [A Bare Address](#a-bare-address-in-a-kernel-line) |
| `module X at 0x00000001 (section 0 @ 0xFFFFFFDC)` | **not a match.** The register held a small number; ignore the line |

"Registers pointing to code" only says that the *value* of a register lies in the range of a module. Data addresses are listed too. And because the offset counts from 0 in each section, it does not identify the place by itself. In the same report r3 points to `section 4 @ 0x95C`, which is data. The lines for ip, lr and the stack trace are code, so they belong to `.text`.

**Which section is "section n"?** The SDK calls the number a "DOS segment number": the position of a segment in the list that `LoadSeg()` returned, not an ELF section index. That list is not a copy of the section table, and it changed between the versions ([ELF Executables](../04_executables/elf_executables.md#the-seglist-in-memory)):

| Seen | Number of `.text` | What we know |
|---|---|---|
| 53.89, file without symbols (`C:ping`, `bsdsocket.library`) | 5 | in this version elf.library puts segments of its own bookkeeping into the same list, so the count does not start at the first section |
| 53.89, file with a symbol table (the test program below) | 1 | the same as the ELF index of `.text`; whether the report takes the number from the symbol in this case was not traced |
| 54.30 and 54.57 | 0 | in these versions the list has one segment for each loaded section that is not empty, and `.text` is the first |

So the rule behind the number is **not worked out** for 53.89, and for 54.x it is our reading of the list layout, not a test of each number. Do not compute with it. To find the ELF section of a line that is not code, use the two numbers that are reliable: the address and the offset. Their difference is the start of the section in memory, the same for every line with the same section number, and the offset must be smaller than the size that `readelf -S` shows for the candidate. Under 54.x the program in [ELF Executables](../04_executables/elf_executables.md#complete-example-inspect-the-running-program) walks the list of a running program.[^segnum]

**The offset is too small, with 53.89 by 4.** A stack trace with symbols shows it directly, because `_start()` begins at the start of the section:

```text
RAM:program:_start()+0x1e0 (section 1 @ 0x1DC)
```

The likely reason is that a DOS segment begins with a 4-byte link word and the log counts from there. In 54.30 and 54.57 the difference depends on the section number. In "section 1" and higher it is 4, as before. Where the report says "section **0**", it was 0x24 (36) in all three files that we compared: for `C:ForEach` it said 0xB68, and the instruction is at 0xB8C. The reason was not traced, so check the result. The words in "Disassembly of crash site" must stand in the file at the address you computed.[^shift]

To get the source line:

```sh
ppc-amigaos-readelf -S program | grep ' .text'      # address column, for example 010000b4
ppc-amigaos-addr2line -f -e program.debug 0x10007a4 # 0x010000b4 + 0x6F0, see below
```

- For **ip**, add offset + 4; with 54.x and "section 0", offset + 0x24.
- For **lr and the stack trace**, add only the offset; with 54.x and "section 0", offset + 0x20. These are return addresses: they point behind the call. The missing 4 bytes lead to the call instruction itself, which is the line you want. In the test program below, 0x10007a4 gave `bt.c:20`, the call, and 0x10007a8 gave `bt.c:21`.

All four rules have one cause: the log counts from an origin that is shifted by a fixed amount. For lr, the shifted number happens to contain the step back to the call that you need anyway.

<img src="assets/crash_log_offset_shift.svg" width="940" alt="The log prints 0x6F0 for the instruction at offset 0x6F4: adding 4 gives the instruction itself, adding nothing gives the call before it; with section 0 of a 54.x kernel the shift is 0x24">

*Above: the test program from the end of this guide, with exec 53.89. Below: `C:ForEach` with a 54.x kernel. The shifts are measured, their cause is not proven.*

Compile with `-g` and keep that file; ship a copy that went through `ppc-amigaos-strip`. Stripping does not move the code, so the offsets of the shipped file are valid in the unstripped one.

#### A Bare Address in a Kernel Line

The short lines of the kernel, the messages of the debug kernel ("called from 0x…") and sometimes the temporary stack trace give an address without a module. After a report that was cut off they are all you have. The range tells the kind, with the numbers of the X5000:

| Address | What it is | Next step |
|---|---|---|
| 0x01800000 to below 0x02000000 | code of a Kickstart module | find the module whose `Code:` line in the boot log of the debug kernel contains the address, and subtract its start: that is the offset in `.text` of that file. The lines are shown in [Kickstart Layout and Loader](../02_boot/kicklayout_and_loader.md#relocation). The kernel is the first module, so an address just above 0x01800000 is the kernel, and the offset is the address minus 0x01800000 |
| 0x02000000 and above, below the heap | constants and data of a Kickstart module | the same with the `ROData:` and `Data:` lines |
| 0x7… | a program or library from disk | the full report names it; without one, the lines of the debug kernel about the loading of each file |
| anything else | heap, a stack, or no address at all | not code |

From module and offset to the instruction and the function around it: [Reverse Engineering ELF Files](reverse_engineering_elf.md#step-6-a-kickstart-module-and-the-kernel). The stock kernel prints no `Code:` lines; take them from one boot of the debug kernel of the same release with the same Kicklayout, since the modules follow each other in the order of that file.

The debug kernel 53.89 saves that work in its temporary trace when the address is in a Kickstart module. From the crash of `input.device` that [Diagnosing Hangs](diagnosing_hangs.md#class-c-a-complete-report) quotes:

```text
Temporary stack trace:
#0: in module kernel.debug+0x0001DAA4 (0x0181DAA4)
#1: in module Kickstart/intuition.library.kmod+0x00023194 (0x019EE1B4)
#2: in module Kickstart/intuition.library.kmod+0x00021574 (0x019EC594)
#3: in module Kickstart/input.device.kmod+0x00002AE0 (0x019CABC0)
#4: in module kernel.debug+0x00028FCC (0x01828FCC)
```

The full report prints the same places as `native kernel module kernel.debug+0x0001daa4`. The kernel appears under the name of the file that the loader was given.[^bare]

### Step 5: How It Got There: The Stack Trace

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

0x7FBEF818 is in the function that called the crashed one, and the full report does not mention it. The same happened in the crash with the `stw`: the program's `main()` is missing in the full trace and present in the short one. So compare both traces, and look for the missing link among the registers.

The temporary trace exists only with the debug kernel; the serial logs of the stock kernel 54.30 had none. With a stock kernel the registers are the only place to look for the missing caller: a value in r14 to r31 or on the stack that lies in the range of your program.

The first line from *your* program is the place to start: this call was made with bad arguments or in a bad state. A crash inside a library is more often caused by the caller than by the library. For a crash in the functions that allocate or free memory, the damage was done earlier and elsewhere; the trace shows the victim.

The lines at the end, `dos.library.kmod` and the kernel, are the start-up of the process and always the same. In full they read, for a command started from a Shell under the debug kernel 53.89:

```text
(0x57C0EFC0) native kernel module kernel.debug+0x0006b268
(0x57C0EFD0) native kernel module kernel.debug+0x0006b2b0
```

### Step 6: The Stack

```text
Stack pointer (0x55C3F930) is inside bounds
Redzone is OK (4)
```

"Inside bounds" says that the stack pointer lies in the task's stack *at the time of the crash*. It does not exclude an overflow in a function that has returned. The meaning of the number after "Redzone is OK" is not documented.

## A 68k Program, a Driver, an Interrupt

The steps above follow a native program. Three other cases differ in what the report says and in what happens afterwards.

### A 68k Program

A report has a block for the registers of the emulated processor, after the lines about the stack:

```text
68k register dump
DATA: 00000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000
ADDR: 00000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000
```

`DATA` is `d0` to `d7`, `ADDR` is `a0` to `a7`; for a native task all are zero, or leftovers. **We have no report of a crashed 68k program**, so the questions that matter are open here: which line holds the 68k program counter, whether `ip` then points into the interpreter, into translated code or elsewhere, and how to get from there to a hunk and an offset of the file. What the base knows about emulated code that fails, the kernel's own messages such as "68k ILLEGAL INSTRUCTION" and the test `IDebug->IsIn68kEmulator()`, is in [68k Code and Petunia](../04_executables/petunia_68k.md#controlling-the-emulation).

### A Task of a Driver or of the System

Many drivers do their work in a task of their own: `input.device`, the unit tasks of USB and SATA, the file systems. A fault there is reported like that of a program, with one visible difference in the full report: a plain task gets the line `Crashed task: input.device (0x6FF3A540)`, a process `Crashed process:`. The report is complete, the task is suspended, and the Grim Reaper window appears if the desktop can still show one.

The difference is in the consequence. The system loses what the task did, and nothing restarts it: after a crash of `input.device` keyboard and mouse are dead while everything else runs. That is class C of [Diagnosing Hangs](diagnosing_hangs.md#class-c-a-complete-report); [System Processes](../03_exec/system_processes.md#which-tasks-block-what) says which task carries which service. The cause is often not in the driver: in the case quoted above `input.device` crashed inside a function of Intuition, because a program had locked a screen twice.[^drivertask]

### Code Called from an Interrupt

An interrupt server or a soft interrupt has no task of its own. It runs on whatever task the interrupt met, in supervisor state. The kernel has only one answer to a fault, to suspend the current task, and it gives that answer here as well. One of our logs shows what follows. The handler of a program was still called after its code had gone, and each call failed at the same instruction:

```text
[HAL_DfltTrapHandler] *** Warning: Fatal exception in task 0x5877C050 (BlankerModule, etask = 0xEFB01B40) at ip 0x7FBDA52C
[HAL_SuspendTaskWithUpdate] Suspending 0x5877C050 with state=2, DAR=0x00000000, at IP=0x7FBDA52C, LR=0x01CBE480
Machine State (verbose): [Super] [FPU on] [IAT on] [DAT on] [Recoverable] 
Temporary stack trace:
#0: 0x7FBDA52C
#1: in module kernel.debug+0x00018A3C (0x01818A3C)
#2: in module kernel.debug+0x0000978C (0x0180978C)
#3: in module kernel.debug+0x00003B5C (0x01803B5C)
...
[HAL_DfltTrapHandler] *** Warning: Fatal exception in task 0x6FF3A420 (compose.task, etask = 0xEFB94250) at ip 0x7FBDA52C
...
[HAL_DfltTrapHandler] *** Warning: Fatal exception in task 0x6FFAA360 (idle.task, etask = 0xEFFF40C0) at ip 0x7FBDA52C
```

The screen blanker, `compose.task`, a Shell process and at last `idle.task` were suspended one after the other, each one innocent, each one simply running when the handler was called. After `idle.task` the log ends. Three signs tell this case from a crash of the named task:

- **The machine state.** The line says `[Super]` and has no `[ExtInt on]`; a program crashes with `[ExtInt on] [User]`.
- **The same `ip` in reports about different tasks**, among them tasks that never execute such code, in the end `idle.task`.
- **A short trace**: the failing address, then only frames of the kernel, without the start-up frames of a process.

The log does not name the handler. Find it through `ip`: a handler in a module that is still loaded is named in the `ip :` line of the full report; one whose code is gone, as here, has to be found among the `AddIntServer()` lines of the debug kernel ([Finding a Stuck Interrupt Server](diagnosing_hangs.md#finding-a-stuck-interrupt-server)).

That the code in this log was reached from the interrupt path is our conclusion from the three signs; the log does not say whether it was a server or a soft interrupt, and we have no separate test for each.[^intfault]

### Init Code During the Cold Start

Not tested here. Two things follow from how a report comes about. The kernel itself prints the short lines and, in the debug kernel, the temporary trace; the long report and the window come from `reaper.task`, which exists only after dos.library has started ([System Processes](../03_exec/system_processes.md#kernel)). A fault in the init function of an earlier Kickstart module should therefore leave at most the short lines, and the boot stops, since the task that initializes the modules is the one that gets suspended. In the log of the debug kernel the last `[_impl_InitResident] Initializing rom tag …` line names the module ([Resident Modules](../02_boot/resident_modules.md)).

| Context | Report | Task named | Does the machine go on? |
|---|---|---|---|
| Program (process) | full, `Crashed process:` | the program | yes |
| Task of a driver or of the system | full, `Crashed task:` | the task | yes, without the service of that task |
| Interrupt server, soft interrupt | one per call, until `idle.task` is hit | whichever task was running | no; seen once, with the debug kernel 53.89 |
| Init code before `reaper.task` exists | short lines only, by our reasoning | the initializing task | no; not tested |

---

## Complete Example: Your Own Stack Trace

The functions behind the report are public: `StackTrace()` and `ObtainDebugSymbol()` in the `debug` interface of `exec.library`. This program prints the call chain of a process that waits, which is what you need when a program hangs instead of crashing.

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

Output of a build with `-O2 -gstabs`, without the lines for the kernel and `dos.library`:[^example]

```text
child() is at 0x7fbd87dc
0x55ffaf70: 0x7fbd87c8  type 5 RAM:program section 1 @ 0x6F0  outer() bt.c:20
0x55ffaf80: 0x7fbd87f0  type 5 RAM:program section 1 @ 0x718  child() bt.c:25
```

`inner()`, which called `Wait()`, is missing. It is the same gap as in the crash report: the function that called the kernel directly does not appear.

What else you see depends on the build. Function names come from the symbol table, so they are there even without `-g`. Source lines appear only with `-gstabs`; with DWARF (`-gdwarf-2`) the line came out as 0, while `addr2line` on the development machine reads both formats. And an optimized program has fewer frames than its source has calls. `noipa` is in the example for that reason: with plain `noinline` at `-O2` GCC changed the functions into jumps, and `outer()` vanished from the trace.

`SuspendTask()` stops the process wherever it is, so do not suspend one that may hold a lock you need. With the console handler's process suspended, `printf()` would not return.

## A Program That Classifies Addresses

The first digits of a pointer tell what it points at: code, heap, kernel or a card. The ranges of the X5000 are listed in [Reading a Pointer](../01_hardware/x5000/address_map.md#reading-a-pointer); this program shows the classification at work. Its table is valid for this machine and this kernel only.[^classify]

```c
#include <proto/exec.h>
#include <proto/dos.h>

#include <stdio.h>

struct Range { uint32 first, last; CONST_STRPTR name; };

/* X5000, exec 53.89. Other machines and kernels use other ranges. */
static const struct Range ranges[] =
{
    { 0x00000000, 0x00002FFF, "vectors (not readable)"           },
    { 0x01000000, 0x017FFFFF, "page table"                       },
    { 0x01800000, 0x01FFFFFF, "kernel and Kickstart code"        },
    { 0x02000000, 0x0239FFFF, "kernel and Kickstart data"        },
    { 0x10000000, 0x6FFFFFFF, "heap: data, stacks, libraries"    },
    { 0x70000000, 0x7FFFFFFF, "heap: code loaded from disk"      },
    { 0x80000000, 0x9FFFFFFF, "PCIe controller 1, memory window" },
    { 0xA0000000, 0xBFFFFFFF, "PCIe controller 2, memory window" },
    { 0xE0000000, 0xEFFFFFFF, "kernel heap"                      },
    { 0xF8000000, 0xF801FFFF, "PCIe I/O windows"                 },
    { 0xFE000000, 0xFEFFFFFF, "SoC registers (CCSR)"             },
};

static CONST_STRPTR where(uint32 address)
{
    for (uint32 i = 0; i < sizeof(ranges) / sizeof(ranges[0]); i++)
        if (address >= ranges[i].first && address <= ranges[i].last)
            return ranges[i].name;
    return "nothing known";
}

static void show(CONST_STRPTR what, CONST_APTR address)
{
    printf("%-22s 0x%08lX  %s\n", what, (uint32)address,
           where((uint32)address));
}

int main(void)
{
    static uint32 variable = 1;
    uint32 local = 2;
    APTR shared = IExec->AllocVecTags(4096, AVT_Type, MEMF_SHARED, TAG_DONE);
    APTR code = IExec->AllocVecTags(4096, AVT_Type, MEMF_EXECUTABLE, TAG_DONE);

    show("main()", main);
    show("static variable", &variable);
    show("local variable", &local);
    if (shared != NULL)
        show("MEMF_SHARED", shared);
    if (code != NULL)
        show("MEMF_EXECUTABLE", code);
    show("this task", IExec->FindTask(NULL));
    show("ExecBase", IExec->Data.LibBase);
    show("IExec->AllocVecTags", IExec->AllocVecTags);
    show("IDOS->Delay", IDOS->Delay);

    IExec->FreeVec(code);
    IExec->FreeVec(shared);
    return 0;
}
```

Output on the emulated X5000 with exec 53.89:

```text
main()                 0x7FBDA5B0  heap: code loaded from disk
static variable        0x5BC64930  heap: data, stacks, libraries
local variable         0x553FCCD8  heap: data, stacks, libraries
MEMF_SHARED            0x5873C000  heap: data, stacks, libraries
MEMF_EXECUTABLE        0x7FBD9000  heap: code loaded from disk
this task              0x5B279AC0  heap: data, stacks, libraries
ExecBase               0x022E7CB2  kernel and Kickstart data
IExec->AllocVecTags    0x01824C68  kernel and Kickstart code
IDOS->Delay            0x01960468  kernel and Kickstart code
```

A new kernel shifts the borders. With exec 54.30 on the same board, ExecBase was at 0x023AECC2 and the program said `nothing known`: the Kickstart data of that system ends at 0x0246FFFF. The other lines fell into the same ranges, also on the emulated Pegasos II and Sam460ex. A Classic Amiga uses quite different ranges, see [Kernel Cold Start](../02_boot/kernel_coldstart.md#on-other-machines).

---

## Troubleshooting

### The Report Stops After "Disassembly of crash site:"

This is a defect of 53.89 ([K6](known_defects.md#k6-crash-report-cut-off)). If ip is not a readable address, for example 0 after a call through a NULL pointer, the reporter crashes while it disassembles that address. It did so in all four crashes of this kind that we saw. 54.30 and 54.57 print "No Disassembly (ISI)" and go on.

```text
Disassembly of crash site:
[HAL_DfltTrapHandler] *** Warning: Fatal exception in task 0x5B67C340 (Background CLI, etask = 0xEFB04900) at ip 0x01813250
...
[HAL_SuspendTaskWithUpdate] *** Warning: Suspending an already suspended task
[HAL_SuspendTaskWithUpdate]              Aborting to prevent infinite recursion
```

The second exception is not yours. Use the register dump above it: LR is the return address of the bad call, so it tells where the call was made.

### The Report Stops After "Registers pointing to code:" and the Machine Freezes

The crash was a bad free, and the kernel held a lock that the reporter needs. See [K2 in Known defects](known_defects.md#k2-alert-with-the-memory-lock-held).

### One Crash, Then Many

If a shared part of the system is damaged, other tasks follow within seconds. In one of our logs a program, the screen blanker, `compose.task`, GrimReaper itself and `idle.task` crashed one after the other, the last four at the same instruction. Only the first report matters.

### The Task Name Is "Background CLI"

The kernel lines use the name of the task. The line `Crashed process: C:ping` of the report has the name of the command.

## Best Practices

1. Compile with `-g`, keep the unstripped file of every release, and ship a stripped copy.
2. Put a version string into the program, so that a log can be matched with its file.
3. Set the log directory to a place that survives a reset.
4. Write the log before you press "Kill".
5. Take the first report of a series; later ones are often consequences.
6. Compare the instruction words of the report with the file before you trust a computed address.
7. Look for the cause in the caller when the crash is inside a library.
8. Restart the machine before a second test.

## Pitfalls

### Computing with the Load Address of Another Run

The same program is loaded to another address each time, and Kickstart modules move when the list of modules changes. Only module and offset can be compared between two logs.

```sh
# Wrong: an address of the running system means nothing in the file.
ppc-amigaos-addr2line -f -e program.debug 0x7fbd87c8

# Right: start of .text + offset from the log (+ 4 for ip).
ppc-amigaos-addr2line -f -e program.debug 0x10007a4
```

### Using a Different Build

An offset in a file that was compiled again after a one-line change points to a wrong but plausible line. Keep the unstripped file of each release. A version string in the program identifies it.

### Pressing "Kill" and Continuing Work

Killing removes the task, not the damage. Memory, locks and messages of the program stay. Save the log, then restart before trusting a second test.

## Compared with Other Systems

| AmigaOS 4[^compcrash] | AmigaOS 3.x | Linux | Where the comparison ends |
|---|---|---|---|
| DSI and ISI exceptions | a "software error" requester or an alert (Guru Meditation), if the access was noticed at all | "Segmentation fault" | there is no process address space whose removal would clean up |
| the crashed task stays suspended in memory | the task is stopped; after a deadend alert the machine restarts | the process ends | locks and memory stay taken until a restart |
| crash log of Grim Reaper and kernel | an error number and an address | core file | the log is a text; the state itself exists only while the task is in memory, so write the log or attach GDB before killing it |
| `StackTrace()`, `ObtainDebugSymbol()` | – | `backtrace()`, `addr2line` | they work for other tasks, too |

## FAQ

**The log names a library. Is the library at fault?** More often it is the caller. See [Step 5](#step-5-how-it-got-there-the-stack-trace).

**Do I need the debug kernel?** No, the normal kernel writes the complete crash report. The debug kernel adds more messages before the crash, see [Kernel Debug Output](kernel_debug_output.md#when-to-use-what).

## References

- SDK: `exec/tasks.h` (`TS_CRASHED`, `STF_CRASHED`), `exec/debug.h`, `exec/alerts.h`; `exec.doc/StackTrace`, `exec.doc/ObtainDebugSymbol`, `exec.doc/SuspendTask`
- [Debug Kernel, wiki.amigaos.net](https://wiki.amigaos.net/wiki/Debug_Kernel) for the values of `munge`
- e5500 Core Reference Manual, Rev. 4, section 2.9.6 (ESR)

## See Also

- [Kernel debug output](kernel_debug_output.md): where the log goes and how to get more of it
- [Known defects](known_defects.md): crashes that are not your fault
- [ExecSG overview](../03_exec/execsg_overview.md): what protects what
- [ELF executables](../04_executables/elf_executables.md): segments and sections
- [Exec structures](../03_exec/execbase_and_structures.md): offsets for DAR values

[^window]: Strings of `SYS:System/GrimReaper` 53.19 and its icon.
[^anatomy]: Order of the blocks: reports of the debug kernel 53.89 on the emulated X5000. The lines are those of the crash of `C:ping` that the steps quote; lines that the steps do not quote are shortened to dots. The "Suspending" line and the temporary stack trace were missing in the serial logs of crashes with the stock kernel 54.30 on the same machine; those reports begin with "Dump of context" and the trap type.
[^segnum]: "DOS segment number": comment at `SegmentNumber` in `exec/debug.h`. The numbers 5 and 1: reports of the debug kernel 53.89 for `C:ping`, `LIBS:bsdsocket.library` and two test programs. The number 0: the three files of 54.30 and 54.57 named in the note on the shift. The layouts of the list: [ELF Executables](../04_executables/elf_executables.md#the-seglist-in-memory).
[^bare]: Lines from reports of the debug kernel 53.89 on the emulated X5000; the path of the kernel file on the host is shortened to its name. The ranges: [Address Map](../01_hardware/x5000/address_map.md).
[^drivertask]: Report of the debug kernel 53.89 on the emulated X5000; the cause is [I1](known_defects.md#i1-nested-lockscreen).
[^intfault]: One log of the debug kernel 53.89 on the emulated X5000. The failing address lies in the range of programs from disk, the machine state word was 0x00003032, and the three kernel frames were the same in every report of the series. What the test program was is not recorded with the log.
[^addresses]: Our interpretation of the logs of 14 data and 4 instruction storage exceptions on the emulated X5000, debug kernel 53.89. The values of `munge`: [wiki.amigaos.net](https://wiki.amigaos.net/wiki/Debug_Kernel). It contradicts itself about the release kernel, but the code of the release kernel 53.89 has the option too. 0xDEADBEEF after `FreeVec()` and 0xABADCAFE were confirmed on exec 53.89.
[^esr]: The value 0x00800000 is the store bit of the Book E register ESR (e5500 Core Reference Manual Rev. 4, table 2-7; which exception sets which bit: tables 4-2, 4-13, 4-25 and 4-27); three of the 14 reports had it, and the same value stands in their line "Exception Syndrome Register (ESR)". Which bit the kernels test was read in the disassembly; 54.57 reported a store as a store.
[^machines]: Seen on the emulated machines. The store on the Pegasos II had DSISR 42000000 and the text "Access was a store operation".
[^shift]: 53.89: addresses compared with the files of `C:ping`, `LIBS:bsdsocket.library` and two test programs, 14 cases. 54.30 and 54.57: `C:ForEach` 53.4, `DEVS:USB/fd/hid.usbfd` 53.23 and `LIBS:locale.library` 54.2. The report of `C:ForEach` gave an ip; the lr arrow in the picture applies the same shift. The words "DOS segment number" are in `exec/debug.h`. That the link word is the reason is our conclusion.
[^example]: Run on the emulated X5000. The functions are described in `exec.doc/StackTrace` and `exec.doc/ObtainDebugSymbol`. The warning about the console handler is a conclusion, not a test.
[^compcrash]: 3.x: [Task Traps](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node02C6.html), [Intuition Alerts](https://wiki.amigaos.net/wiki/Intuition_Alerts), and `exec.doc/Alert` of the [NDK 3.2](https://aminet.net/dev/misc/NDK3.2.lha). Linux: [signal(7)](https://man7.org/linux/man-pages/man7/signal.7.html), [core(5)](https://man7.org/linux/man-pages/man5/core.5.html), [backtrace(3)](https://man7.org/linux/man-pages/man3/backtrace.3.html), [addr2line(1)](https://man7.org/linux/man-pages/man1/addr2line.1.html).
[^classify]: Ranges observed with exec 53.89 on the emulated X5000. Fill patterns: [Kernel Cold Start](../02_boot/kernel_coldstart.md).
