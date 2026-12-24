[← Home](../README.md) · [Diagnostics](README.md)

# Diagnosing Hangs — Which Part of the System Still Runs

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 FE on the X5000, kernels 53.89 and 54.30; for the defects K1, K2 and K7 also 54.57

## Overview

A system *hangs* when it no longer reacts as a whole: the pointer stops, the clock stops, and the screen shows the picture of the last second. This guide shows how to find out which part of AmigaOS 4 has stopped, and where to look for the cause.

A hung system is rarely dead as a whole. The scheduler, the part of the kernel that shares the processor among the tasks, may still run while every allocation of memory waits for one lock. input.device, which delivers mouse and keyboard, may wait while programs without a window go on.

A typical cause is a *deadlock*: two tasks each hold a lock (a semaphore) that the other one needs. The log may say nothing then, because a semaphore has no time limit and no code notices. The defects known in the kernel and in Intuition differ in exactly this: which part is still alive, and what the log says last.

That gives a method in four steps. A small program that starts early, the *heartbeat*, reports over the debug output which parts still work. Its last lines, together with the last lines of the kernel, lead to one of six classes, and each class has its place to look next.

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
- **memory**: whether the lock that every allocation needs is free. See [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md).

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

**A few BUSY lines are normal under load.** Only a counter that grows for a minute while the screen stands still is a finding. In the deadlocks that were inspected the memory lock was held, so BUSY is what you should see, but the heartbeat was not running at the time. By the code there are two gaps. The two tasks of a deadlock can come from `NewStackRun()` without the memory lock; the indicator then reads `free` until a third task gets stuck with it. And if the 64 bytes need a new slab at that moment, the heartbeat itself waits for the page layer and falls silent.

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
    Q5 -->|"no"| ONE["The system runs: look<br/>at the single program"]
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

### Class E: The Firmware Banner Appears Again

The machine was reset. On the X5000, AmigaOS does that by setting a GPIO line, for example after "Reboot" in the crash window. The kernel also uses the watchdog of the processor, but by the value in its control register the watchdog does not restart the machine by itself.[^watchdog]

A reset without a report and without a request is therefore not explained by any known defect of the system.

### Class F: Input Stopped, Memory Free

Something holds a lock of the graphical system, or input.device waits for a program. Programs without windows go on. One proven way to get there is [I1](known_defects.md#i1-nested-lockscreen). A second place with a suspicious lock order between Intuition and the layer functions is an unproven candidate in [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md#outside-the-kernel).

**A dead Ctrl-Amiga-Amiga does not prove a dead kernel.** The USB keyboard driver evaluates the reset only after input.device has taken the keys. With input.device stalled for 11 s in the emulator, the reset came when the stall ended. [Input Path](../08_gui/input_path.md#telling-the-cases-apart) has a table that tells the cases of dead input apart.

### No Class: One Program Waits or Loops

The heartbeat arrives, input is alive and memory free, and the log has no report. Then the system runs, and one program waits or loops. Find out what it waits for: [Live Inspection](live_inspection.md#step-3-what-does-a-task-wait-for) from outside, [Debugging Programs](../12_toolchain/debugging_programs.md) from inside.

---

## Step 4: Look Closer

| Class | Next step | Where |
|---|---|---|
| A | list of tasks and semaphores: two owners that wait for each other | under an emulator: [Live Inspection](live_inspection.md#step-3-what-does-a-task-wait-for) |
| A | own programs: allocate once, keep worker tasks | [What a Program Can Do](../03_exec/kernel_locks_and_deadlocks.md#what-a-program-can-do) |
| B | the program that makes the bad free; `munge` with the debug kernel | [Debugging Programs](../12_toolchain/debugging_programs.md) |
| C | module, section and offset of the first report | [Reading Crash Logs](crash_logs.md) |
| D | large files in `RAM:` before the hang; interrupt servers and code under `Disable()` | [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md) |
| F | input handlers, gadget methods, screen and layer locks | [Input Path](../08_gui/input_path.md) |

In the classes C and F the system still runs, and a Shell on the serial port, `NewShell AUX:` from `S:User-Startup`, could answer `Status` or `DumpDebugBuffer`. We did not test this. On the X5000 the kernel messages and unit 0 of `serial.device` share one port, so both appear mixed. In the classes A and B it cannot help, because every command that is loaded needs memory.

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
[^classd]: K7: seen in the emulator. The effect of `MutexAttempt()` was read in the code of 54.28, not observed. The other causes are conclusions from what the heartbeat needs in order to run.
[^watchdog]: The reset by GPIO and the use of the watchdog were read in the kernel. The control register reads 0xCC140000 in the running system, with 53.89 and 54.30; the two bits that select a reset are zero in this value, by the register layout of the e5500.
[^updates]: Disassembly of all three kernels; the hang of 54.57 happened in the emulator. The patch: x5000-emu, `docs/os4-pager-deadlock.md`.
[^comphang]: Linux: [`lockup-watchdogs.rst`](https://github.com/torvalds/linux/blob/master/Documentation/admin-guide/lockup-watchdogs.rst), [`sysctl/kernel.rst`](https://github.com/torvalds/linux/blob/master/Documentation/admin-guide/sysctl/kernel.rst), [`sysrq.rst`](https://github.com/torvalds/linux/blob/master/Documentation/admin-guide/sysrq.rst), [journalctl(1)](https://man7.org/linux/man-pages/man1/journalctl.1.html), [journald.conf(5)](https://man7.org/linux/man-pages/man5/journald.conf.5.html), [`mutex-design.rst`](https://github.com/torvalds/linux/blob/master/Documentation/locking/mutex-design.rst).
