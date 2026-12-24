[← Home](../README.md) · [Diagnostics](README.md)

# Diagnosing Hangs — Which Part of the System Still Runs

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 FE on the X5000, kernels 53.89 and 54.30; for the defects K1, K2 and K7 also 54.57

## Overview

A system *hangs* when it no longer reacts as a whole: the pointer stops, the clock stops, and the screen shows the picture of the last second. This guide shows how to find out which part of AmigaOS 4 has stopped, and where to look for the cause.

A hung system is rarely dead as a whole. The scheduler, the part of the kernel that shares the processor among the tasks, may still run while every allocation of memory waits for one lock. input.device, which delivers mouse and keyboard, may wait while programs without a window go on.

A typical cause is a *deadlock*: two tasks each hold a lock (a semaphore) that the other one needs. The log may say nothing then, because a semaphore has no time limit and no code notices. The defects known in the kernel and in Intuition differ in exactly this: which part is still alive, and what the log says last.

That gives a method in four steps. A small program that starts early, the *heartbeat*, reports over the debug output which parts still work. Its last lines, together with the last lines of the kernel, lead to one of seven classes, and each class has its place to look next.

One of the seven does not look like a hang at first: the pointer moves, windows can be dragged, and yet **no new program starts**. [Class G](#class-g-new-programs-do-not-start) covers it, for native and for 68k programs.

If a window reports a crashed program and the rest goes on, this is not a hang: read [Reading Crash Logs](crash_logs.md). Tasks, semaphores and signals are explained in [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md) and [Synchronization](../03_exec/synchronization.md).

The classes come from the machine code and from hangs of an emulated X5000. The symptoms follow from the code and should be the same on a board; how often and when they strike can differ.[^basis]

---

## Prerequisites

- A place outside the machine that records the debug output: the first serial port, or the serial file of an emulator. The 1 MiB buffer in memory is of no use after a hang that needs a reset; whether it survives one was not tested.
- The kernel option `serial`: [Kernel Debug Output](kernel_debug_output.md).
- The versions of the modules: `Version FULL kernel`, `Version FULL dos.library`. They decide which entries of [Known Defects](known_defects.md) apply.

---

## Step 1: Record the Debug Output

The kernel writes to the port only if its command line contains `serial`. On machines whose loader reads the firmware variable `os4_commandline`, that is the place to set it: [Firmware and amigaboot](../02_boot/firmware_and_amigaboot.md).

| Command line | Kernel | Use |
|---|---|---|
| `serial` | stock | the first choice for a hang: little output, normal timing, complete crash reports |
| `serial debuglevel=5` | `kernel.debug` | a start that stops; a driver that does not come up |
| `serial debuglevel=7` | `kernel.debug` | the same with every task and module; slow, hundreds of kilobytes per boot |
| `serial munge debuglevel=1` | `kernel.debug` | suspected use of freed memory |

**The debug kernel changes the timing.** A hang that is gone with it is not repaired. If a fault depends on timing, suspect a race; the same deadlock can show on one kernel and not on the other.[^timing]

## Step 2: Start a Heartbeat

The most common deadlock prints nothing, so a silent log says nothing by itself. The program below makes silence meaningful. Every five seconds it writes a line, and the line alone proves that processor, timer interrupt and scheduler work. It also contains two indicators:

- **input**: whether Intuition's clock still advances. input.device drives it, so it stops when input.device is blocked.
- **memory**: whether the *VM area lock* is free, the semaphore of the kernel that every allocation with `AllocVecTags()` takes first. This guide calls it the memory lock for short. It is one of several locks of the memory system; [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md#lookup-identifying-a-lock) lists them all.

Each of the three statements in a line rests on its own chain of parts. If one chain breaks, only its statement changes, and that is what tells the classes apart:

```mermaid
flowchart LR
    CPU["Processor and<br/>timer interrupt"] --> TD["timer.device answers<br/>the request after 5 s"]
    TD --> SCH["Scheduler switches<br/>to the heartbeat"]
    SCH --> L["A line arrives<br/>on the debug output"]
    ID["input.device runs"] -->|"advances"| IC["Intuition's clock:<br/>Seconds, Micros"]
    IC --> IA["'input alive'"]
    ML["Lock of the memory<br/>system is free"] -->|"AllocVecTags() with<br/>AVT_Wait FALSE succeeds"| MF["'memory free'"]
```

*No line at all: the upper chain is broken, classes D and E. A line with `input STOPPED` or `memory BUSY`: the upper chain works, and one of the lower two does not.*

The program reads two public counters and allocates 64 bytes per beat. `IExec` and `IIntuition` come from the startup code (`-lauto`).

```c
/* Reports over the debug output that the machine is alive, and which parts.
   Usage: Run >NIL: heartbeat [number of beats, default: until Ctrl-C]
   Port and request are allocated before the loop. The loop does not wait
   for the memory lock, for DOS or for a window. */
#include <stdio.h>
#include <stdlib.h>

#include <devices/timer.h>
#include <dos/dos.h>
#include <exec/exec.h>
#include <exec/execbase.h>
#include <exec/exectags.h>
#include <intuition/intuitionbase.h>
#include <proto/exec.h>
#include <proto/intuition.h>

#define PERIOD 5                        /* seconds between two beats */

int main(int argc, char **argv)
{
    uint32 beats = argc > 1 ? (uint32)strtoul(argv[1], NULL, 10) : 0;
    uint32 n = 0, busy = 0, lastDisp = 0, lastInput = 0, signals = 0;
    struct MsgPort *port;
    struct TimeRequest *req = NULL;
    BOOL open = FALSE;
    int rc = 20;

    port = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);
    if (port != NULL)
        req = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
            ASOIOR_ReplyPort, port,
            ASOIOR_Size,      sizeof(struct TimeRequest),
            TAG_DONE);
    if (req != NULL)
        open = IExec->OpenDevice(TIMERNAME, UNIT_VBLANK,
                                 (struct IORequest *)req, 0) == 0;
    if (open) {
        uint32 mask = 1UL << port->mp_SigBit;

        rc = 0;
        IExec->SetTaskPri(IExec->FindTask(NULL), 5);
        IExec->DebugPrintF("[heartbeat] start, exec %lu.%lu\n",
            (uint32)SysBase->lib_Version, (uint32)SysBase->lib_Revision);

        lastDisp = ((struct ExecBase *)SysBase)->DispCount;
        while (beats == 0 || n < beats) {
            struct IntuitionBase *ib = (struct IntuitionBase *)IntuitionBase;
            uint32 disp, input;
            APTR p;

            req->Request.io_Command = TR_ADDREQUEST;
            req->Time.Seconds = PERIOD;
            req->Time.Microseconds = 0;
            IExec->SendIO((struct IORequest *)req);
            signals = IExec->Wait(mask | SIGBREAKF_CTRL_C);
            if (signals & SIGBREAKF_CTRL_C) {
                IExec->AbortIO((struct IORequest *)req);
                IExec->WaitIO((struct IORequest *)req);
                break;
            }
            IExec->WaitIO((struct IORequest *)req);

            /* NULL at once if another task holds the memory lock. FreeVec()
               has no such option: Forbid() keeps others from taking the
               lock between the two calls. */
            IExec->Forbid();
            p = IExec->AllocVecTags(64, AVT_Type, MEMF_PRIVATE,
                AVT_Wait, FALSE, AVT_NoExpunge, TRUE, TAG_DONE);
            if (p != NULL) {
                IExec->FreeVec(p);
                busy = 0;
            } else {
                busy++;
            }
            IExec->Permit();

            disp = ((struct ExecBase *)SysBase)->DispCount;
            input = ib->Seconds * 1000 + ib->Micros / 1000;
            IExec->DebugPrintF("[heartbeat] %lu: %lu task switches, input %s, memory %s (%lu)\n",
                ++n, disp - lastDisp,
                input != lastInput ? "alive" : "STOPPED",
                busy ? "BUSY" : "free", busy);
            lastDisp = disp;
            lastInput = input;
        }
        IExec->DebugPrintF("[heartbeat] end\n");
        IExec->CloseDevice((struct IORequest *)req);
    }
    if (req != NULL)
        IExec->FreeSysObject(ASOT_IOREQUEST, req);
    if (port != NULL)
        IExec->FreeSysObject(ASOT_PORT, port);
    return rc;
}
```

Normal operation, called with the argument 1:

```text
[heartbeat] start, exec 54.30
[heartbeat] 1: 2684 task switches, input alive, memory free (0)
[heartbeat] end
```

While a test program held `LockIBase()` for three seconds, with a period of one second:

```text
[heartbeat] 2: 537 task switches, input STOPPED, memory free (0)
[heartbeat] 3: 528 task switches, input alive, memory free (0)
```

While another program allocated and freed 1 MiB without a pause, on a healthy system:

```text
[heartbeat] 1: 101 task switches, input alive, memory BUSY (1)
[heartbeat] 2: 98 task switches, input alive, memory BUSY (2)
```

The first line after the start always says `input alive`, because there is nothing to compare with.[^heartbeat]

**A few BUSY lines are normal under load.** Only a counter that grows for a minute while the screen stands still is a finding. In the deadlocks that were inspected the memory lock was held, so BUSY is what you should see, but the heartbeat was not running at the time. By the code there are two gaps. The first concerns `NewStackRun()`, the exec function with which the Shell gives each command a stack of its own. It maps and unmaps pages without taking the memory lock, so two tasks can deadlock in the page layer while the indicator still reads `free`, until a third task gets stuck with the lock. In the one hang whose owners were listed, one of the two tasks did hold the memory lock, and the indicator would have shown BUSY. And if the 64 bytes need a new slab at that moment, the heartbeat itself waits for the page layer and falls silent.

Start it before the hang, at the end of `S:User-Startup`. Afterwards no command can be loaded in the classes A and B:

```sh
Run >NIL: C:heartbeat
```

---

## Step 3: Classify the Hang

| Class | Heartbeat | Other sign | Meaning |
|---|---|---|---|
| [A](#class-a-nothing-and-memory-busy) | arrives, `memory BUSY` for a minute | no error in the log | deadlock in the memory system |
| [B](#class-b-a-report-that-breaks-off) | arrives, `memory BUSY` for a minute | a crash report that breaks off | alert while a lock was held |
| [C](#class-c-a-complete-report) | arrives, `memory free` | a complete crash report | a task of the system crashed |
| [D](#class-d-the-heartbeat-stops-too) | stops | nothing special | scheduler or processor stopped |
| [E](#class-e-the-firmware-banner-appears-again) | stops | the firmware starts again | the machine was reset |
| [F](#class-f-input-stopped-memory-free) | arrives, `input STOPPED`, `memory free` | no report | a lock of the graphical system |
| [G](#class-g-new-programs-do-not-start) | arrives, `input alive`, `memory free` | no report; commands and icons do nothing | a station on the way of a program start is blocked |

A busy counter needs about a minute to be a finding, so read the log only after some beats.

```mermaid
flowchart TB
    S["The system hangs"] --> Q1{"Does the heartbeat<br/>still arrive?"}
    Q1 -->|"no"| R0{"Last lines?"}
    Q1 -->|"yes"| Q2{"memory BUSY<br/>for a minute?"}
    R0 -->|"firmware banner"| REB["Reset:<br/>class E"]
    R0 -->|"nothing special"| DEAD["Scheduler or processor<br/>stopped: class D"]
    Q2 -->|"yes"| Q3{"Report cut off after<br/>'Registers pointing<br/>to code:'?"}
    Q3 -->|"yes"| K2["Alert under<br/>a lock: class B"]
    Q3 -->|"no"| K1["Pager deadlock<br/>likely: class A"]
    Q2 -->|"no"| Q4{"A crash report<br/>in the log?"}
    Q4 -->|"yes"| CR["Crash of a system<br/>task: class C"]
    Q4 -->|"no"| Q5{"input STOPPED?"}
    Q5 -->|"yes"| GUI["A GUI lock:<br/>class F"]
    Q5 -->|"no"| Q6{"Does any new<br/>program start?"}
    Q6 -->|"no"| G["A station of the program<br/>start is blocked: class G"]
    Q6 -->|"yes"| ONE["The system runs: look<br/>at the single program"]
```

### Class A: Nothing, and Memory BUSY

The log has no error at all. The heartbeat goes on, `memory BUSY` counts up, and `input STOPPED` follows sooner or later. Keyboard and mouse seem dead, which looks like a USB fault.

```mermaid
sequenceDiagram
    participant A as Task 1
    participant B as Task 2
    participant PL as Two locks of<br/>the page layer
    participant O as Other tasks
    participant I as input.device
    participant H as Heartbeat
    A->>PL: holds the first, asks for the second
    B->>PL: holds the second, asks for the first
    Note over A,PL: deadlock: no code notices,<br/>no line in the log
    O->>PL: need memory, wait behind the two
    H->>H: memory BUSY (1), (2), (3) ...
    I->>PL: waits, too
    H->>H: input STOPPED
    Note over I,H: pointer and keyboard are dead,<br/>the USB tasks sleep as usual
```

*The dead mouse comes last. In the log, `memory BUSY` appears before `input STOPPED`, which tells this class from class F.*

This matches the deadlock in the page layer of the kernel, [K1](known_defects.md#k1-deadlock-in-the-pager), which is in the code of 53.89, 54.30 and 54.57. It needs two tasks that map and unmap memory at the same time. In the emulator that was typically the start of the desktop, the first command in a new Shell, or a program that starts several processes.

### Class B: A Report That Breaks Off

```text
Kernel command line: serial

Registers pointing to code:
```

The first line is not a boot message, and the machine did not restart: every crash report prints the kernel's command line after the registers and before the block where this one stops ([the parts of a report](crash_logs.md#step-1-get-the-log)).

A program freed a wrong address, and the kernel stopped it while it held the memory lock: [K2](known_defects.md#k2-alert-with-the-memory-lock-held). The program is at fault for the free, and the kernel for the hang. The lines before the end name the task. One trigger does not even need an error in the program: a missing shared object, [L1](known_defects.md#l1-missing-shared-object).

### Class C: A Complete Report

With the debug kernel, a crash is announced like this:

```text
[HAL_DfltTrapHandler] *** Warning: Fatal exception in task 0x6FF3A540 (input.device, etask = 0xEFFF4240) at ip 0x0181DAA4
[HAL_Alert] ALERT! 0x80000003
[HAL_SuspendTaskWithUpdate] Suspending 0x6FF3A540 with state=2, DAR=0x00000000, at IP=0x0181DAA4, LR=0x019EE1B4
```

The stock kernel does not print these three lines. There, look for the line `Crashed process:` and the report that follows. If the task is an ordinary program, the system normally goes on. If it is `input.device`, a file system or a USB task, the system is as good as hung, although nothing is deadlocked. Take the **first** report in the log. Later ones are often consequences. [Reading Crash Logs](crash_logs.md) explains the rest.

### Class D: The Heartbeat Stops Too

Now nothing runs any more. Two defects of the system lead here. A file in `RAM:` that uses up the memory destroys the exception vectors, and the machine stands still: [K7](known_defects.md#k7-extended-memory-when-no-page-is-left). The last line in the log of the debug kernels 54.30 and 54.57 is then `[_impl_PageBackendAlloc] ***Warning: Hit high reserve`. The other is kernel 54.28, which leaves task switching off after a failed `MutexAttempt()`; no other task should then run until the caller waits, see [below](#what-the-updates-changed).

If neither applies, look at drivers and interrupt servers. What remains is code that runs with interrupts off, or an interrupt that is never acknowledged. A single task in an endless loop does *not* give this picture unless its priority is above 5. The deadlock of class A normally does not either, except when the heartbeat itself gets caught, as described in step 2. If the classes A and D alternate, think of that first.[^classd]

This class is also the only one that a hardware fault explains as well as software does. The method cannot tell the two apart.

#### Finding a Stuck Interrupt Server

Two faults of a driver stop everything, and both are silent. A server that **never returns** keeps the processor inside the interrupt, where both nesting counters are raised and no task can run. A server that returns but **does not remove the reason** leaves a level-triggered line active: exec unmasks the source, finds it pending again and calls the chain again, without end ([Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md#from-the-line-to-the-handler)). Neither case prints a line, so the serial log of both ends the same way, with the last ordinary message. We provoked neither on purpose; the following procedure is derived from the path of an interrupt and from the lines of the debug kernel.

1. **List the candidates.** Start once with `kernel.debug` and `serial debuglevel=7`, and collect the lines of `AddIntServer()`. Each names the node, the code and the source:

```text
[_impl_AddIntServer] Adding interrupt server 0x6FFA4044 (Code: 0x01E6C938) to virtual IRQ 56
[_impl_AddIntServer] Adding interrupt to IRQ 40 on controller Multicore Programmable Interrupt Controller (local irq 40)
[_impl_AddIntServer] Unmasking interrupt 40
```

   The code address leads to the module: for a Kickstart module through the load list of the same log ([Relocation](../02_boot/kicklayout_and_loader.md#relocation)), for a driver from disk through the lines of its loading just before. The last server added before the hang is the first suspect, above all if the hang follows its `Unmasking` line at once.
2. **Take the suspects out, one at a time.** A Kickstart driver leaves with a semicolon before its line in `Kickstart/Kicklayout`, a driver from disk by moving its file away. If the hang is gone, you have the module, not yet the reason.
3. **In a driver of your own, make the server speak.** `IExec->DebugPrintF()` is allowed in a server. Print one character at entry and another before `return`, for the test only, since each character costs time. An entry mark without the exit mark as the last output means "never returns", and an endless row of pairs means "the line is never released". Without the marks the two cases cannot be told apart from the log.
4. **Mask the source as a test.** Let the server, after some thousand calls in a row without a pause, switch off the interrupt enable bit in the chip itself and report that. A machine that then goes on proves a line that was never released, and the report names the status bits that stayed set. The order that prevents the storm is in [PCI Drivers](../14_driver_development/pci_drivers.md).
5. **Under an emulator**, stop the guest and read the registers five times ([Live Inspection](live_inspection.md#step-1-the-monitor)). A program counter that stays inside one server is the first case; one that moves between the interrupt code of the kernel and the server is the second.

The stock kernel prints no `AddIntServer()` lines. There only steps 2 to 4 remain.[^intsrv]

### Class E: The Firmware Banner Appears Again

The machine was reset. On the X5000, AmigaOS does that by setting a GPIO line, for example after "Reboot" in the crash window. The kernel also uses the watchdog of the processor, but by the value in its control register the watchdog does not restart the machine by itself.[^watchdog]

A reset without a report and without a request is therefore not explained by any known defect of the system.

### Class F: Input Stopped, Memory Free

Something holds a lock of the graphical system, or input.device waits for a program. Programs without windows go on. One proven way to get there is [I1](known_defects.md#i1-nested-lockscreen). A second place with a suspicious lock order between Intuition and the layer functions is an unproven candidate in [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md#outside-the-kernel).

**A dead Ctrl-Amiga-Amiga does not prove a dead kernel.** The USB keyboard driver evaluates the reset only after input.device has taken the keys. With input.device stalled for 11 s in the emulator, the reset came when the stall ended. [Input Path](../08_gui/input_path.md#telling-the-cases-apart) has a table that tells the cases of dead input apart.

### Class G: New Programs Do Not Start

The heartbeat arrives with `input alive` and `memory free`, and the log has no report. The pointer moves, windows can be dragged, running programs go on. But a command typed into a Shell does not come back, a double click on an icon does nothing, or a program stops at the first library that has to be read from disk.

Nothing is deadlocked in the memory system here. The start of a program passes a row of **stations**: the search for the file, the read from disk, the loader, shared objects, a new process, the start-up code, and for a 68k program the emulator. Each station depends on one process or one lock of the system, and when that one is stuck, every later start queues up behind it. [Program Start](../04_executables/program_start.md#where-a-start-can-block) follows the way station by station; this table is the short form for a machine that is already in this state.

| Blocked station | Typical reason | What still works | Sign and cheap test | Basis | Read on |
|---|---|---|---|---|---|
| Process list, semaphore `DosCliProc` | a hook of `ProcessScan()` that crashed or never returns; a process stopped while it entered or left the list | running programs, files, windows | no process starts **or ends**; `AttemptSemaphoreShared()` on the public semaphore fails for a minute | code, not provoked | [Inside dos.library](../05_dos/dos_internals.md#the-life-of-a-process) |
| DosList | a process stopped between `LockDosList()` and `UnLockDosList()` | programs that only calculate; open files | every `Lock()` or `Open()` with a volume or assign name waits; `AttemptLockDosList()` fails for a minute | code, not provoked | [Inside dos.library](../05_dos/dos_internals.md#where-the-whole-system-can-stop) |
| `ramlib` | the init code of a library that waits, for a requester or for a task that itself opens a library | `OpenLibrary()` of a library that is in memory; files; windows; commands that need nothing new from disk | `OpenLibrary()` of a library that is **not** in memory does not return | **tried**: task suspended in the emulator | [System Processes](../03_exec/system_processes.md#which-tasks-block-what) |
| Disk driver, on the X5000 `p5020sata.device Port 0`; a handler that does not reply | a request that the hardware never completes | everything that is in the cache or in `RAM:` | a read of a file that was not read before does not return; commands from `RAM:` or the resident list still start | **tried** for the SATA task, suspended in the emulator; the handler part is a conclusion | [System Processes](../03_exec/system_processes.md#which-tasks-block-what), [Block Storage](../09_devices/block_storage.md) |
| Loader: a shared object is missing | `DT_NEEDED` names a file that is not there; elf.library opens a requester first | everything else | a requester on some screen, perhaps behind the others; the starter waits for the click. Before elf.library 54.5 the click can end in class B | code, and one case in the emulator | [Shared Objects](../04_executables/shared_objects.md#2-the-requester-nobody-sees), [L1](known_defects.md#l1-missing-shared-object) |
| Loader: a symbol cannot be resolved | the first call of the missing function | everything else; the window of the program may even be open | requester "Unable to resolve symbol"; the process is then suspended forever and keeps its locks | code; never seen here | [Shared Objects](../04_executables/shared_objects.md#pitfalls) |
| 68k emulation | an entry for the file in `DEVS:applications.dos` with `RUNOPTION` 2 or 3 | native programs | a message or a question at the start of this one 68k program; not tried here | documentation of the list; not tried | [68k Code and Petunia](../04_executables/petunia_68k.md#controlling-the-emulation) |
| Stack of the command, `NewStackRun()` | the deadlock in the page layer, [K1](known_defects.md#k1-deadlock-in-the-pager), before a third task is caught | all that needs no new page | two Shells that both stand in a command; `memory BUSY` follows as soon as another task allocates: this is the early form of [class A](#class-a-nothing-and-memory-busy) | code of the kernel; the hang itself was observed as class A, this early form is a conclusion | [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md) |
| `Workbench` process | busy, waiting for a program or crashed | Shell windows, running programs | icons and menus of the desktop do nothing while a command in an open Shell starts normally | conclusion | [System Processes](../03_exec/system_processes.md) |

The column "Basis" separates what was seen from what was concluded. **Only two rows were provoked**, `ramlib` and the SATA task, each by suspending the task for less than a second in the emulator; no row was seen as a hang of a real machine, and no complete hang of this class was recorded here at all. Treat the other rows as places to look, not as findings.[^classg]

**Three questions sort the rows without any tool.** They need a Shell window that was opened before the hang. The first two follow from the two suspension tests; the third is a conclusion from the stations and was not tried:

1. Does a command start that is on the resident list or lies in `RAM:`, while one from the system disk does not? Then the disk driver or a file system is the station, not DOS.
2. Do commands start, while programs with a window or with many libraries do not? Then suspect `ramlib` or a requester: look at every screen for one.
3. Does nothing start, not even a resident command, while the Shell still echoes the keys? A resident command needs no file and, by our reading, no new process, so what is left is its stack (the page layer) and the path names in its arguments (the DosList). The process list stops a typed command only if `RunCommand()` passes through it, which is [not settled](../04_executables/program_start.md#6-enter-the-program). `Run` with a resident command adds the process list for certain.

#### A Second Indicator Program

The heartbeat cannot see this class. The program below can: it asks the two DOS locks without waiting, and every beat it sends a child process over the stations. The parent prints how far the last child came.

```mermaid
flowchart TB
    P["startwatch, every 5 s"] --> A1["AttemptSemaphoreShared()<br/>on DosCliProc"]
    P --> A2["AttemptLockDosList()"]
    P --> C["CreateNewProcTags():<br/>one child"]
    C --> S1["stage 1: the child runs,<br/>so the process list took it"]
    S1 --> S2["stage 2: Lock() of SYS:Libs<br/>returned"]
    S2 --> S3["stage 3: OpenLibrary() of a name<br/>that is not on disk returned"]
    S3 --> E["child ends"]
```

*Each stage needs one more part of the system: 1 the process list, 2 the DosList and the file system, 3 `ramlib` and a search on the disk.*

`IExec` and `IDOS` come from the startup code; the child uses the same two pointers, since all processes share one address space.

```c
/* Reports over the debug output whether a new process can still start.
   Usage: Run >NIL: startwatch
   Ends with Ctrl-C, but not while a child is stuck: its code is ours. */
#include <dos/dos.h>
#include <dos/dosextens.h>
#include <dos/dostags.h>
#include <exec/exec.h>
#include <exec/semaphores.h>
#include <proto/dos.h>
#include <proto/exec.h>

#define PERIOD 5                        /* seconds between two beats */

static volatile uint32 stage;           /* how far the child came: 0 to 3 */
static volatile uint32 childAlive;      /* 1 from creation to the last line */

static int32 child(STRPTR args, int32 length, struct ExecBase *sysbase)
{
    struct Library *none;
    BPTR lock;

    (void)args; (void)length; (void)sysbase;
    stage = 1;                          /* the process list has taken us */
    lock = IDOS->Lock("SYS:Libs", SHARED_LOCK);
    if (lock != ZERO)
        IDOS->UnLock(lock);
    stage = 2;                          /* DosList and file system answered */
    none = IExec->OpenLibrary("startwatch-none.library", 0);
    if (none != NULL)                   /* nobody ships this name */
        IExec->CloseLibrary(none);
    stage = 3;                          /* ramlib searched and answered */
    IExec->Forbid();                    /* no switch until the process is gone */
    childAlive = 0;
    return 0;
}

int main(void)
{
    uint32 n = 0, procBusy = 0, dosBusy = 0;

    IExec->DebugPrintF("[startwatch] start\n");
    while (!(IExec->SetSignal(0, SIGBREAKF_CTRL_C) & SIGBREAKF_CTRL_C)) {
        struct SignalSemaphore *sem;
        struct DosList *dl;

        IDOS->Delay(PERIOD * TICKS_PER_SECOND);

        IExec->Forbid();                /* the list of public semaphores */
        sem = IExec->FindSemaphore("DosCliProc");
        if (sem != NULL && IExec->AttemptSemaphoreShared(sem)) {
            IExec->ReleaseSemaphore(sem);
            procBusy = 0;
        } else {
            procBusy++;
        }
        IExec->Permit();

        dl = IDOS->AttemptLockDosList(LDF_ALL | LDF_READ);
        if (dl != NULL) {
            IDOS->UnLockDosList(LDF_ALL | LDF_READ);
            dosBusy = 0;
        } else {
            dosBusy++;
        }

        IExec->DebugPrintF("[startwatch] %lu: proclist %s (%lu), doslist %s (%lu), "
            "child %s at stage %lu of 3\n", ++n,
            procBusy ? "BUSY" : "free", procBusy,
            dosBusy ? "BUSY" : "free", dosBusy,
            childAlive ? "STUCK" : "done", (uint32)stage);

        if (!childAlive) {              /* never a second child behind a stuck one */
            stage = 0;
            childAlive = 1;
            if (IDOS->CreateNewProcTags(NP_Start, child,
                    NP_Name, "startwatch child",
                    NP_Child, TRUE,
                    TAG_DONE) == NULL) {
                childAlive = 0;
                IExec->DebugPrintF("[startwatch] no child: CreateNewProcTags() failed\n");
            }
        }
    }
    while (childAlive)                  /* its code must stay in memory */
        IDOS->Delay(TICKS_PER_SECOND);
    IExec->DebugPrintF("[startwatch] end\n");
    return 0;
}
```

**The program compiles; it was not run**, neither on a healthy system nor during a hang. Read its lines with that in mind:

| Line says | Station |
|---|---|
| `proclist BUSY` with a growing counter | somebody holds `DosCliProc`; a single BUSY is a process that starts or ends at that moment |
| `doslist BUSY` with a growing counter | somebody holds the DosList. A single BUSY means little: by the code the attempt fails whenever another process reads the list |
| `child STUCK at stage 0` | the child was created and never ran its function: the process list, or the page layer when its stack was mapped |
| `child STUCK at stage 1` | `Lock()` did not return: DosList, file system or disk driver |
| `child STUCK at stage 2` | `OpenLibrary()` did not return: `ramlib`, or the disk under it |
| no line any more | the parent itself is caught, in `CreateNewProcTags()` or in `Delay()`; compare with the heartbeat |

Two limits follow from the design. The directory `SYS:Libs` and the failed search for the library are soon in the cache of the file system, so a silent disk driver can pass stages 1 and 2 unnoticed; the three questions above test the disk better. And that a library name which is not in memory goes to `ramlib` even when no such file exists is our reading of [how `ramlib` works](../03_exec/system_processes.md#which-tasks-block-what), not a tested fact. The first `[startwatch]` line always says `done at stage 0`, because no child has run yet.[^startwatch]

Start it like the heartbeat, at the end of `S:User-Startup`. With the lists of [Live Inspection](live_inspection.md#from-a-waiting-task-to-the-owner-of-the-lock) under an emulator, the stuck child is the task to begin with: the semaphore it waits for has the culprit as its owner.

### No Class: One Program Waits or Loops

The heartbeat arrives, input is alive and memory free, the log has no report, and other programs can still be started. Then the system runs, and one program waits or loops. Find out what it waits for: [Live Inspection](live_inspection.md#step-3-what-does-a-task-wait-for) from outside, [Debugging Programs](../12_toolchain/debugging_programs.md) from inside.

---

## Step 4: Look Closer

| Class | Next step | Where |
|---|---|---|
| A | list of tasks and semaphores: two owners that wait for each other | under an emulator: [Live Inspection](live_inspection.md#from-a-waiting-task-to-the-owner-of-the-lock) |
| A | own programs: allocate once, keep worker tasks | [What a Program Can Do](../03_exec/kernel_locks_and_deadlocks.md#what-a-program-can-do) |
| B | the program that makes the bad free; `munge` with the debug kernel | [Debugging Programs](../12_toolchain/debugging_programs.md) |
| C | module, section and offset of the first report | [Reading Crash Logs](crash_logs.md) |
| D | large files in `RAM:` before the hang; interrupt servers and code under `Disable()` | [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md) |
| F | input handlers, gadget methods, screen and layer locks | [Input Path](../08_gui/input_path.md) |
| G | the three questions and `startwatch`; then the owner of the lock that the stuck start waits for | [Class G](#class-g-new-programs-do-not-start), [Program Start](../04_executables/program_start.md#where-a-start-can-block) |

### What Is Possible on a Real Board

For the classes A and B a board offers **no view of the owners**. No tool in the system lists who holds a kernel lock, every command that would have to be loaded needs memory, and a reset destroys the state. What remains is this:

- **The class itself**, from the heartbeat and the last lines of the serial log. For class B those lines name the task whose bad free started it.
- **Reproducing it under an emulator**, where [Live Inspection](live_inspection.md) shows tasks, locks and owners. The code of the kernel is the same; the rate is not.
- **The patch** that removes K1 and K2 ([The Repair](../03_exec/kernel_locks_and_deadlocks.md#the-repair)), which was tested in the emulator only. If the hangs stop with it, they were of this family.
- **Avoiding the trigger**: for class A fewer program starts at the same time, for class B the program with the bad free.

In the classes C, F and G the system still runs, and the debug kernels 54.30 and 54.57 offer one more source. Each of their crash reports ends with the lists `Ready Tasks`, `Waiting Tasks` and `Suspended Tasks`, one line per task:

```text
                                Shell Process (pri   0, sigrec 0x00000100, sigwait 0x10001000, masked 0x00000000)
                                       ramlib (pri   1, sigrec 0x00000000, sigwait 0x80001000, masked 0x00000000)
                      p5020sata.device Port 0 (pri  12, sigrec 0x08000000, sigwait 0xD000F000, masked 0x00000000)
```

`sigwait` is `tc_SigWait`. A task that normally waits for a port and now shows **0x00000010 alone** waits for a semaphore or a mutex, as explained in [Live Inspection](live_inspection.md#step-3-what-does-a-task-wait-for). The lists give names and masks, not addresses and not the owner of a lock. So any crash that still gets its report, even of a test program that was started before the hang and crashes on purpose when it gets Ctrl-C, prints what every task waits for, on a board, without an emulator. We read the lists in reports of running systems; we did not use them during a hang.[^tasklists]

**The kernel debugger is no help here.** The Kickstart contains `kdebug.resident`, described as "kernel debugger" and not started during a normal boot. By its messages it is the receiver of the command `KDebug`: the first call of that command logs "Kernel debug port not found, initializing..." and starts a resident. The documented commands set the debug level and the output and print page and address-space lists ([Kernel Debug Output](kernel_debug_output.md#step-2-switch-at-run-time)); none lists tasks, locks or owners, and `KDebug` itself is a command that must be loaded from disk. Whether the resident knows undocumented commands was not examined.[^kdebugres]

In the classes C, F and G the system still runs, and a Shell on the serial port, `NewShell AUX:` from `S:User-Startup`, could answer `Status` or `DumpDebugBuffer`. We did not test this. On the X5000 the kernel messages and unit 0 of `serial.device` share one port, so both appear mixed. In the classes A and B it cannot help, because every command that is loaded needs memory.

---

## Complete Example: From a Hang to a Class

These lines are constructed from the formats above, to show the reading. The log has no output of the kernel, only the heartbeat:

```text
[heartbeat] 41: 2590 task switches, input alive, memory free (0)
[heartbeat] 42: 611 task switches, input alive, memory BUSY (1)
[heartbeat] 43: 87 task switches, input STOPPED, memory BUSY (2)
[heartbeat] 54: 85 task switches, input STOPPED, memory BUSY (13)
```

1. The heartbeat arrives: processor, timer and scheduler work. Not D, not E.
2. `memory BUSY` has counted up for more than a minute: the memory lock is held and not given back. Not F.
3. No report between the lines: not B, not C. Class A remains.
4. `input STOPPED` came one beat **after** BUSY. The dead mouse is a consequence, not the cause.
5. `Version FULL kernel` gives the version; [K1](known_defects.md#k1-deadlock-in-the-pager) says whether it is affected.

A single hang gives a class, not a rate. To judge a change, count all starts with and without it, and change one thing at a time: three hangs in 20 starts against one in 20 is well within chance.

---

## What the Updates Changed

For the two worst defects, nothing. [K1](known_defects.md#k1-deadlock-in-the-pager) (class A) and [K2](known_defects.md#k2-alert-with-the-memory-lock-held) (class B) are in the code of 53.89, of 54.30 and of 54.57 from FE Update 3, whose debug kernel also hung once in a lock circle of this family.[^updates]

Kernel 54.28, the first of FE Update 2, added a defect of its own: a failed `MutexAttempt()` can stop task switching. The hotfix with 54.30 repairs it, so nobody should stay on 54.28. [Regressions](../16_updates/regressions.md) lists what each update broke or repaired.

A patch that removes K1 and K2 from 53.89 and 54.30 exists, tested in the emulator only. [The Repair](../03_exec/kernel_locks_and_deadlocks.md#the-repair) explains the idea.

---

## Best Practices

1. Set up the serial log and the heartbeat before you need them; after a hang it is too late.
2. Use the stock kernel first, because it keeps the normal timing.
3. Write down the versions of kernel, dos.library, graphics.library and intuition.library with every hang.
4. Wait a minute before you reset, so that the counters mean something.
5. Read the first report in the log, not the last.
6. Count starts and hangs, and change one thing at a time.
7. Look up the class in [Known Defects](known_defects.md) before you search your own code.

---

## Troubleshooting

### The Log Is Empty

`serial` is missing, or the loader started another configuration than the one that was changed.

### The Log Contains Garbage

On the X5000 a program that opens unit 0 of `serial.device` with another baud rate probably also changes the kernel's output, since both use the same UART.

### The Heartbeat Line Is Missing, the Rest Is There

`Run` could not find the program, or User-Startup stopped earlier. Start it by hand and look for `[heartbeat] start`.

### "input STOPPED" Although Input Works

Intuition's time advances with the events of input.device. If no program is blocked and the message repeats, the assumption behind the indicator does not hold on that system. It was tested with 54.30 only.

---

## Pitfalls

### "The USB Driver Is Broken, the Mouse Is Dead"

In all inspected deadlocks the USB tasks were healthy and slept as usual. input.device waited.

### "It Hangs Under the Emulator, So It Hangs as Often on a Board"

The code is the same, the timing is not. The rates in this knowledge base (for example 8 of 12) are emulator rates.

### "The Hang Went Away With the Log"

Printing changes the timing. Compare counts with the same setting before you believe it. `KDebug console memory` turns the serial output off at run time.

### "A Semaphore Will Time Out"

It will not, and code of your own can build the same deadlock as the kernel. Two tasks that take two locks in opposite orders are enough:

```c fragment
/* Wrong: task 1 and task 2 can wait for each other forever. */
/* task 1 */  IExec->ObtainSemaphore(a);  IExec->ObtainSemaphore(b);
/* task 2 */  IExec->ObtainSemaphore(b);  IExec->ObtainSemaphore(a);

/* Right: every task takes the locks in the same order. */
/* task 1 */  IExec->ObtainSemaphore(a);  IExec->ObtainSemaphore(b);
/* task 2 */  IExec->ObtainSemaphore(a);  IExec->ObtainSemaphore(b);
```

[Synchronization](../03_exec/synchronization.md#lock-order) has more about the order of locks.

---

## Compared with Other Systems

| Question[^comphang] | AmigaOS 4 | Linux |
|---|---|---|
| Who notices a hang? | nobody; a program such as the heartbeat has to be started | the kernel can warn about hung tasks and locked-up processors |
| Is there a key that still works? | no; Ctrl-Amiga-Amiga needs input.device | Magic SysRq, if it is switched on |
| Where is the log of the last run? | only where it was recorded, outside the machine | `journalctl -b -1`, as far as it was written to disk |
| What stops when one program holds a system lock? | often the whole desktop, because all tasks share the locks of the system | usually only the processes that need this lock |

---

## Unknown or Not Tested

- The heartbeat during a real deadlock, on real hardware, and on other machines than the X5000.
- How often K1 and K2 strike on a board.
- `startwatch` on a running system, and every row of class G except `ramlib` and the disk driver as a provoked case.
- A server that never returns and a line that is never released, as provoked cases with their logs.
- Where the kernel keeps suspended and crashed tasks: [Live Inspection](live_inspection.md#crashed-and-suspended-tasks).

---

## References

- x5000-emu, `docs/os4-pager-deadlock.md`, `docs/os4-defects.md` §2, `docs/x5000-peripherals.md` §3 (UARTs)
- Kernels 53.89, 54.30 and 54.57 for the X5000, and their boot logs

## See Also

- [Known Defects](known_defects.md)
- [Regressions](../16_updates/regressions.md)
- [Kernel Debug Output](kernel_debug_output.md)
- [Reading Crash Logs](crash_logs.md)
- [Live Inspection](live_inspection.md)
- [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md)

[^basis]: Disassembly of the X5000 kernels 53.89, 54.30 and 54.57, and inspected deadlocks in the emulated X5000.
[^timing]: That a fault which depends on timing is a race is a rule of thumb, not a proof. The deadlock that shows on one kernel only: x5000-emu, `docs/os4-pager-deadlock.md` §7.
[^heartbeat]: The program was run on the emulated X5000 with both kernels; the output shown is from exec 54.30, the disturbed cases with a period of one second.
[^intsrv]: The log lines are from the boot of the debug kernel 54.30 on the emulated X5000 with `debuglevel=7`; the path of an interrupt and what a server may call are in [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md). Steps 2 to 5 are our conclusions and were not carried out on a hung machine.
[^classg]: `ramlib` and the disk task: suspended with `SuspendTask()` on the emulated X5000, see [System Processes](../03_exec/system_processes.md#which-tasks-block-what). `DosCliProc` and DosList: disassembly of dos.library 54.112, not provoked. Missing object and unresolved symbol: disassembly of elf.library 53.27; the requester for a missing object was also seen once on the emulated X5000, the one for a symbol never. `RUNOPTION`: the documentation of the compatibility list, not tried. `NewStackRun()`: disassembly of the kernels, see [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md). The Workbench row is our conclusion.
[^startwatch]: Compiled with the cross compiler of the SDK 54.25, not run. `AttemptLockDosList()` asks for exclusive access even with `LDF_READ`: [Inside dos.library](../05_dos/dos_internals.md#the-doslist-and-its-lock). A child's function runs after `Begin_Process()` has entered the process into the list: same article, "The Life of a Process".
[^tasklists]: Crash reports of the debug kernels 54.30 (X5000 and Pegasos II) and 54.57 (X5000) in the emulator; the three lines are from a report of 54.30. The debug kernel 53.89 and the stock kernels did not print the lists in our logs.
[^kdebugres]: The entry of the resident: [Resident Modules](../02_boot/resident_modules.md). The message and the commands: `KDebug.doc` and the tries described in [Kernel Debug Output](kernel_debug_output.md). That the started resident is `kdebug.resident` is our conclusion from name and message.
[^classd]: K7: seen in the emulator. The effect of `MutexAttempt()` was read in the code of 54.28, not observed. The other causes are conclusions from what the heartbeat needs in order to run.
[^watchdog]: The reset by GPIO and the use of the watchdog were read in the kernel. The control register reads 0xCC140000 in the running system, with 53.89 and 54.30; the two bits that select a reset are zero in this value, by the register layout of the e5500.
[^updates]: Disassembly of all three kernels; the hang of 54.57 happened in the emulator. The patch: x5000-emu, `docs/os4-pager-deadlock.md`.
[^comphang]: Linux: [`lockup-watchdogs.rst`](https://github.com/torvalds/linux/blob/master/Documentation/admin-guide/lockup-watchdogs.rst), [`sysctl/kernel.rst`](https://github.com/torvalds/linux/blob/master/Documentation/admin-guide/sysctl/kernel.rst), [`sysrq.rst`](https://github.com/torvalds/linux/blob/master/Documentation/admin-guide/sysrq.rst), [journalctl(1)](https://man7.org/linux/man-pages/man1/journalctl.1.html), [journald.conf(5)](https://man7.org/linux/man-pages/man5/journald.conf.5.html), [`mutex-design.rst`](https://github.com/torvalds/linux/blob/master/Documentation/locking/mutex-design.rst).
