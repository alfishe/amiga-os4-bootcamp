[← Home](../README.md) · [Exec](README.md)

# Tasks and Scheduling — Priorities, Quantum, Stacks

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE (exec 53.x); differences in 54.x are marked

## Overview

A *task* is a piece of a program that runs on its own: it has its own stack and its own place in the queue for the processor. AmigaOS 4 runs many tasks at once by switching between them. A *process* is a task that can also use files and the console, because dos.library has added its data to it. Every program that you start from the Shell or Workbench is a process, and it can create more tasks and processes as helpers.

The *scheduler* is the part of the kernel that decides who runs. AmigaOS 4 uses the model of AmigaOS 3.x: fixed priorities, preemption, round robin among equals. The highest-priority ready task runs, and a lower one gets nothing until every higher one waits. This makes good manners a part of every program: a task that has nothing to do must sleep in `Wait()`, never loop.

Around these rules, much is new. `struct Task` is only the public half of a task; register context and bookkeeping are in private structures. `CreateTaskTags()` replaces the 3.x link-library function `CreateTask()` and passes arguments. (The autodoc entry is still called `exec.doc/CreateTask`: in OS 4 that name is the tag list form of the same exec function, and this article writes `CreateTaskTags()` for both.) A crashed task is a visible state, `TS_CRASHED`, and not the end of the system. And the stack of a process is guarded against overflow, while the stack of a task is not.

The hard part is not the start of a helper but its end. A program starts a worker task, waits for its "done" signal, frees everything and exits. It passes every test. One day the machine freezes: the worker had sent the signal but had not yet executed its last two instructions, and by then the code of the program was no longer in memory. A small test program of ours did exactly this and took the whole system down. The [complete example](#complete-example-a-worker-that-ends-safely) shows the safe way.

Write your program against the rules, not against the timing that a test happens to show. Of the exec articles this is the one to read first. It needs one term from the next one: a *signal* is a single bit that one task sets in another to wake it from `Wait()`; [Messages and Signals](messages_and_signals.md) has the details. How tasks protect shared data is in [Synchronization](synchronization.md), and processes have an article of their own, [Processes](../05_dos/processes.md).

---

## Basic Use

```c fragment
/* Excerpt: start a helper task. worker() is a function of this program. */
struct Task *task = IExec->CreateTaskTags("example.worker",
    -1,                     /* priority, one below normal programs */
    worker,                 /* where it starts */
    16384,                  /* stack in bytes */
    AT_Param1, &job,        /* first argument of worker() */
    TAG_DONE);

if (task == NULL)
    printf("no memory for the task\n");
```

The task ends when `worker()` returns. Do not store `task` for later use: when the helper has ended, the pointer points to freed memory. And the program must not end before the helper does; the complete example shows how to wait for it.

---

## Task or Process

When in doubt, create a process. `printf()`, `fopen()` and a debugging message to the console are all dos.library calls, and a plain task may not make them.[^dos]

| | Task | Process |
|---|---|---|
| Created with | `IExec->CreateTaskTags()` | `IDOS->CreateNewProcTags()` |
| Structure | `struct Task` | `struct Process`, begins with a `struct Task` |
| May call dos.library | **no** | yes |
| May open disk-based libraries | **no**, by the autodoc; see below | yes |
| Stack guard pages | no | yes |
| Typical use | small loop serving a device or a timer | everything else |

The rule about libraries is stricter than the implementation. When a plain task calls `OpenLibrary()`, ramlib passes the request to its own process and waits for the answer, so the file is found and loaded. The library's open code, however, runs in your task. We let a task open lowlevel.library from disk; the library was loaded and initialized, opened AmigaInput.library in turn, and the call never returned.[^openlib] Open libraries in the process and pass the interface to the task.

## States

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Ready: CreateTaskTags()
    Ready --> Running: head of the list
    Running --> Ready: preempted
    Running --> Waiting: Wait()
    Waiting --> Ready: Signal() with an awaited bit
    Running --> Crashed: exception without handler
    Running --> Suspended: SuspendTask()
    Ready --> Suspended: SuspendTask()
    Waiting --> Suspended: SuspendTask()
    Suspended --> Ready: RestartTask(), was running or ready
    Suspended --> Waiting: RestartTask(), was waiting
    Running --> [*]: entry function returns
```

"Preempted" means that a task of higher priority is ready, or that the quantum has ended and a task of equal priority is ready.

A suspended task still receives signals, but they do not wake it. They are not lost either: a server that was suspended while requests arrived answered them after the restart, see [System Processes](system_processes.md#which-tasks-block-what). `RestartTask()` does nothing for a crashed task. Such a task stays in memory with all its locks and open files until the Grim Reaper window continues or removes it, see [Reading Crash Logs](../13_diagnostics/crash_logs.md#step-1-get-the-log).[^states]

`tc_State` uses the values `TS_RUN` 2, `TS_READY` 3, `TS_WAIT` 4, `TS_CRASHED` 7 and `TS_SUSPENDED` 8. A task of another program can disappear between two instructions of yours. To test a stored task pointer, use `GetTaskAttrsTags()` with `GTATAG_IsValidTask`.

---

## How the Next Task Is Chosen

The rules, as the code of the kernel has them:[^dispatch]

1. Something requests a reschedule: the end of a quantum, or `Signal()` that made a task ready which now heads the ready list. The end of the quantum is reported from the exception of the *decrementer*, the timer of the processor core; who programs it is in [The Quantum Is 50 ms](#the-quantum-is-50-ms).
2. At the exit of the exception, the kernel checks that neither `Forbid()` nor `Disable()` is in force. If one is, the request stays pending.
3. It compares the head of the ready list with the running task. It switches if the head has a **higher** priority, or if the quantum has ended and the head has at least the same priority.
4. The old task is put into the ready list by priority, **behind** tasks of equal priority.
5. The head of the list becomes the running task. The nesting counters are saved in and restored from `tc_IDNestCnt` and `tc_TDNestCnt`, so a `Forbid()` belongs to the task that called it.

The same rules as a flow, from the request to the task that runs afterwards:

```mermaid
flowchart TD
    TICK["End of the quantum,<br/>from the decrementer exception"] --> REQ["Reschedule requested"]
    SIG["Signal() made a task ready<br/>that now heads the ready list"] --> REQ
    REQ --> FD{"Forbid() or Disable()<br/>in force?"}
    FD -->|"yes"| PEND["Request stays pending<br/>until the last Permit() or Enable()"]
    PEND --> FD
    FD -->|"no"| HP{"Head of the ready list has<br/>a higher priority?"}
    HP -->|"no"| QE{"Quantum ended, and the head<br/>has the same priority?"}
    QE -->|"no"| STAY["The running task continues"]
    HP -->|"yes"| OLD["Old task into the ready list,<br/>behind tasks of equal priority"]
    QE -->|"yes"| OLD
    OLD --> SAVE["Its nesting counters go to<br/>tc_IDNestCnt and tc_TDNestCnt"]
    SAVE --> NEW["Head of the list runs,<br/>with its own counters restored"]
```

*There are two ways to the switch and only one of them needs the quantum: a task of higher priority never waits for its end.*

These rules describe **preemption**: the switch at the exit of an exception, against the will of the running task. The other way is voluntary. A task that calls `Wait()` and finds none of its signals set puts itself into the waiting list and gives up the processor at once, without waiting for an interrupt. It gets into the dispatcher through the system call instruction `sc`, which exec uses for this purpose ([Exceptions and Privilege](../17_powerpc/exceptions_and_privilege.md#the-system-call-instruction)), so the voluntary switch is an exception too and the same code picks the next task: step 5 above, without the comparison of steps 3 and 4. What is saved on the way is in [What a Task Switch Saves and Restores](#what-a-task-switch-saves-and-restores).[^voluntary]

If no task is ready, idle.task runs, an ordinary task with priority −128. On the X5000 its code is a loop of three instructions: `wait`, `wait`, and a branch back to the first. `wait` stops the core until the next interrupt arrives, so an idle X5000 does not spin. In the debug kernel 53.89 the program counter of an idle machine is found at 0x0180880C or 0x01808810, behind the first `wait`. The manual calls the instruction a hint with which the processor may save power. Older cores have power-saving bits in HID0 or in the machine state register; the e5500 has neither.[^idle]

Look also for what is not in the list. There is no aging, no boost for interactive tasks, and no fairness between priorities. A task at priority 1 with an endless loop stops everything at priority 0, including most applications.

### The Quantum Is 50 ms

At boot the kernel logs `Default quantum: 0x001312D0` and `Decrementer frequency: 25 MHz`. That is 1,250,000 ticks, or 50 ms. (The fields `Quantum` and `Elapsed` in ExecBase both contain 4 and do not describe this value.) The number of ticks follows the clock of the machine, with one exception:[^quantum]

| Machine (emulated) | Ticks per second | Quantum in ticks | Time |
|---|---|---|---|
| X5000/20 | 25,000,000 | 1,250,000 | 50 ms |
| Pegasos II | 33,333,333 | 1,666,666 | 50 ms |
| Classic, first boot | 16,993,760 | 849,688 | 50 ms |
| Classic, second boot | 44,094,580 | 2,204,729 | 50 ms |
| Sam460ex | 1,150,000,011 | 33,333,333 | 29 ms |

The exception is the Sam. The kernels for the Sam440 and the Sam460ex use 33,333,333 as a constant, which is 50 ms only at 667 MHz, so the time should shrink with a faster processor. The Classic kernel measures the clock at each boot; its two values are products of the emulator.

Who counts the quantum? Not a periodic timer interrupt. The decrementer of the X5000 is used as a one-shot timer: each of its exceptions loads it with the distance to the **next event**, and the code that chooses that distance is a hook of timer.device, which also serves all timer requests with the same register. Between two ends of a quantum the decrementer can therefore fire many times, for timer requests, without any effect on the scheduler; and with no request pending its next exception is the end of the quantum. Only if no hook is installed, before timer.device starts, does the kernel itself reload the quantum and ask for a reschedule at every decrementer exception. The mechanics, the register values and the role of the watchdog are in [Interrupts and Timing on the X5000](../14_driver_development/x5000_interrupts_and_timing.md#decrementer-one-register-for-everybody), [Interrupts and Timers of the X5000](../01_hardware/x5000/interrupts_and_timers.md#where-time-comes-from) and in [timer.device](../09_devices/timer_device.md#how-it-works).

So "tick" in this article means **the end of a quantum**, not a decrementer exception. What matters to a program is that the quantum is **not restarted when a task is switched in**. We found no reload in the dispatcher, and the measurement agrees: on the X5000, 50 ms is the distance between two ends of a quantum and not a guaranteed run time. A task that starts to run in the middle of that period gets only the rest. Two busy tasks of equal priority behaved like that: their uninterrupted runs lasted from about 4 ms to 49.99 ms.

Do not take 50 ms for an upper limit either. On a heavily loaded host, single runs lasted up to 67 ms on the emulated X5000, 83 ms on the Pegasos II and 105 ms on the Sam460ex. Whether the emulator or the scheduler causes this was not examined.[^runs]

<img src="assets/tick_and_preemption.svg" width="960" alt="Time axis with the end of a quantum every 50 ms, called tick. Of two busy tasks of equal priority, one that starts between two ticks runs only to the next tick. A child of priority +1 waits for the next tick after CreateTaskTags(), 5 to 49 ms, but runs 2 to 26 microseconds after Signal()">

*Upper half: two equal tasks, and the one that starts late gets a short turn. Lower half: a child of higher priority waits for the tick after `CreateTaskTags()`, but runs at once after `Signal()`.*[^picture]

### Signal() Preempts at Once, CreateTaskTags() Does Not

The lower half of the picture comes from an experiment. A busy task, spinning and not waiting, started another one and then signaled it several times:[^signal]

| Event | Did the other task run before the call returned? | Delay |
|---|---|---|
| `CreateTaskTags()`, child priority +1 | no, 3 of 3 | 5 to 49 ms, up to the next tick |
| `Signal()`, child priority +1 | yes, 15 of 15 | 2 to 26 µs |
| `Signal()`, child priority −1 | no, 15 of 15 | only after the creator waited |

So a new task is placed in the ready list, but nobody asks for a reschedule. This contradicts the autodoc, which says of `AddTask()` that "a reschedule will be run". Do not rely on either behavior. If the child must have started before you continue, let it send a signal and wait for it.

### Which Priority Should My Task Have?

Look at the neighbors first. This is who runs where on a Workbench system:[^priorities]

| Priority | Who |
|---|---|
| 30 | `Exec Command and Control`, only from 54.30 on; it [does nothing yet](system_processes.md#kernel) |
| 21 | ClickToFront |
| 20 | input.device, Ethernet driver |
| 18 | USB stack |
| 12–15 | SATA driver, USB host controller |
| 5–10 | file system handlers, reaper.task |
| 1 | Workbench; `compose.task`, which puts the windows of a composited screen on the monitor |
| 0 | Shell and applications |
| −1 | ramlib.support, `Mounter Task` |
| −128 | idle.task |

Our advice from this table: applications stay at 0. Calculation tasks go to −1 or lower, so that the desktop stays responsive. An audio or stream task that runs for microseconds may use 5 to 10. Above 20 you compete with the mouse pointer.

The rule behind that advice, shared with the graphics and sound articles: **a task may sit above `compose.task` only if it runs for a moment and then waits**, as the thread that feeds the sound card does. The threads that decode and draw stay at 0 or below, because a busy task at priority 2 or higher stops every update of the screen, its own picture included: [What Can Stop the Screen](../06_graphics/window_to_screen.md#what-can-stop-the-screen). For the sound thread, see [Latency](../09_devices/sound_for_games.md#latency).

`ObtainSemaphore()` and `MutexObtain()` do not raise the priority of the owner; only the board lock of graphics.library does. A low-priority owner that is kept from running by a middle task blocks a high-priority waiter for as long as the middle task is busy. This is priority inversion, [drawn here](synchronization.md#signalsemaphore). Do not share a semaphore between a priority 10 task and a priority −5 task.

---

## Stacks

What lies below your stack depends on who made it:[^stacks]

| Stack created by | Bounds | Below the stack |
|---|---|---|
| `NewStackRunTags()`, DOS processes, Shell commands | size rounded up to 4 KiB pages | 4 inaccessible guard pages (16 KiB) |
| `CreateTaskTags()` | page aligned, size as requested | **ordinary memory of somebody else** |

<img src="assets/stack_overflow_guard_pages.svg" width="960" alt="Two address columns. Left, a process stack with four inaccessible guard pages below it: an overflow stops there, a large array can jump over them. Right, two task stacks directly below each other: the overflow of the upper one overwrites the lower one">

*Left, the overflow of a process runs into the guard pages. Right, the overflow of one task lands in the stack of the next. The two task stacks are real: they belonged to two workers of a test program.*

A **process** that overflows its stack hits a guard page, and the debug kernel reports "Task hit stack guard page". Only a large array can jump over the 16 KiB. A **task** that overflows writes into the neighbor. In our test the stacks were at 0x56E9B000–0x56E9F000 and 0x56E9F000–0x56EA3000, one directly below the other. What counts is how the stack was made, not the node type: the hub.usbfd tasks are plain tasks with guard pages.

The autodoc recommends `CreateTaskTags()` over `AddTask()` for features "like automatic stack enlargement". We found no such mechanism in the page fault path of exec 53.89, and task stacks have no guard page that could trigger it. Treat stack sizes as fixed.

PowerPC code needs more stack than 68k code: every function has a frame that is a multiple of 16 bytes, and exec and library code run on your stack too. (Interrupts have a [stack of their own](interrupts_and_exceptions.md).) Going by what the handlers of a running system use, 16 to 64 KiB, we suggest 16 KiB as a minimum for a task and 64 KiB or more for a process that uses the C library.

To run one function with a large stack, for example a recursive parser, use `NewStackRunTags()` (V52.6). It allocates a guarded stack, calls the function in the same task and returns its result; −1 means failure. Your function should therefore return no negative values, or the caller cannot tell the two apart. The default size is only 8 KiB. If memory is short, it reduces the size, by default down to one page. Set `NSR_MinStackSize` to the size you really need.[^newstack]

---

## Complete Example: A Worker That Ends Safely

The worker receives its data through `AT_Param1`, works, and reports. The important line is `Forbid()` before the last `Signal()`. `Forbid()` stops task switching until the caller ends, waits or calls `Permit()` ([Synchronization](synchronization.md#forbid-and-disable)). Here it keeps the parent from running until the worker has left its code and has been removed; the removal ends the `Forbid()`. `IExec` and `IDOS` are set up by the startup code and `-lauto`.

```c
#include <stdio.h>

#include <exec/exec.h>
#include <exec/exectags.h>
#include <proto/exec.h>

struct Job
{
    struct Task *parent;
    uint32       done_mask;
    uint32       limit;         /* input  */
    uint32       primes;        /* output */
    uint32       stack_size;    /* output */
};

static void worker(struct Job *job)
{
    struct Task *me = IExec->FindTask(NULL);
    uint32 n, d, count = 0;

    for (n = 2; n < job->limit; n++) {
        for (d = 2; d * d <= n; d++)
            if (n % d == 0)
                break;
        if (d * d > n)
            count++;
    }
    job->primes = count;
    job->stack_size = (uint8 *)me->tc_SPUpper - (uint8 *)me->tc_SPLower;

    /* The parent may unload this code as soon as it runs again.
       Forbid() holds it back until this task has been removed. */
    IExec->Forbid();
    IExec->Signal(job->parent, job->done_mask);
}

int main(void)
{
    struct Job job = { 0 };
    int8 signal;
    int rc = 20;

    signal = IExec->AllocSignal(-1);
    if (signal == -1)
        return rc;

    job.parent = IExec->FindTask(NULL);
    job.done_mask = 1UL << signal;
    job.limit = 20000;

    /* One below us: the worker must not disturb the desktop. */
    if (IExec->CreateTaskTags("example.worker",
            job.parent->tc_Node.ln_Pri - 1, worker, 16384,
            AT_Param1, &job,
            TAG_DONE) != NULL) {
        /* job is on our stack: we must not leave before the signal. */
        IExec->Wait(job.done_mask);
        printf("%lu primes below %lu, worker stack %lu bytes\n",
               (unsigned long)job.primes, (unsigned long)job.limit,
               (unsigned long)job.stack_size);
        rc = 0;
    }

    IExec->FreeSignal(signal);
    return rc;
}
```

The output on the emulated X5000:

```text
2262 primes below 20000, worker stack 16384 bytes
```

The example uses a task to show the mechanism with exec alone. The same job done by a **process**, which is what the advice above recommends, is in [A Worker Process with a Port](worker_process.md): the child creates a port, receives its jobs as messages, and a death message of dos.library takes the place of the `Forbid()` hand-over. For helpers without a port of their own, see the worker pool in [Processes](../05_dos/processes.md#complete-example-a-worker-pool).

---

## The Task Structure

`IExec->FindTask(NULL)` returns a pointer to the structure of the calling task. This is its public part:

```c sdk=exec/tasks.h
struct Task
{
    struct Node tc_Node;
    uint8       tc_Flags;
    uint8       tc_State;
    int8        tc_IDNestCnt;  /* intr disabled nesting*/
    int8        tc_TDNestCnt;  /* task disabled nesting*/
    uint32      tc_SigAlloc;   /* sigs allocated */
    uint32      tc_SigWait;    /* sigs we are waiting for */
    uint32      tc_SigRecvd;   /* sigs we have received */
    uint32      tc_SigExcept;  /* sigs we will take excepts for */
```

The rest holds the pointers for exception and trap code, the stack bounds `tc_SPLower` and `tc_SPUpper`, the list `tc_MemEntry` of memory that exec frees with the task, and `tc_UserData`. The excerpt stops before `tc_ETask`: that field is a pointer to a private structure which, says the header, "must *NOT* be accessed". The CPU registers are in a third block, the context, allocated from the kernel heap; [the next section](#what-a-task-switch-saves-and-restores) says what is known about it. The debug kernel prints all three addresses for each new task:

```text
[HAL_InitTaskContext] Context at 0xEF84C3E0 (physical 0x1E70D3E0)
[_impl_AddTask] Task = 0x56E84840, ETask = 0xEF812010, Context = 0xEF84C3E0
[_impl_AddTask] Stack bottom = 0x586AF000, Stack top = 0x586B3000, Stack pointer = 0x586B2FD0
[_impl_AddTask] Task added to ready list
```

---

## What a Task Switch Saves and Restores

A task switch is always the second half of an exception: of an interrupt for a preemption, of the system call instruction `sc` for a task that goes to sleep in `Wait()`. The sequence, as far as it was read, for the X5000 kernels:[^switch]

1. **The exception stub saves the registers.** It takes a piece of the kernel's exception stack, reserves 992 bytes there and fills a `struct ExceptionContext`: program counter (`ip`, from SRR0), machine state register (`msr`, from SRR1), the general registers, CR, XER, CTR and LR. The floating-point registers are saved **only if the task had the FPU switched on** (bit FP in its MSR), and a task gets that bit at its first floating-point instruction. Details: [The Path of an Exception](../17_powerpc/exceptions_and_privilege.md#the-path-of-an-exception).
2. **The handler runs** on that stack: interrupt servers and soft interrupts, or, for `sc`, the function of exec that was passed in r3.
3. **The dispatcher decides** by the [rules above](#how-the-next-task-is-chosen). If the running task stays, the stub loads the registers back and returns with `rfi`.
4. **If another task is to run**, the state of the old one is kept in *its* context block, a block of 992 bytes from the kernel cache `kern_TaskContextCache` that every task gets when it is created. Its stack pointer is also written to `tc_SPReg` of the public `struct Task`, and the two nesting counters of `Forbid()` and `Disable()` go to `tc_TDNestCnt` and `tc_IDNestCnt`.
5. **The registers of the new task are loaded** from its block, with its own nesting counters. The loading code executes a dummy `stwcx.`, which cancels a reservation that the old task may have left from `lwarx` ([Memory Order and Atomic Operations](../17_powerpc/memory_model_and_atomics.md)).
6. **`rfi`** continues the new task where it had been stopped: after the interrupted instruction, or behind the `sc` inside `Wait()`.

Three things are **not** restored, or only under a condition:

| State | Treatment | Consequence |
|---|---|---|
| Floating-point registers and FPSCR | saved and loaded only for tasks that have used the FPU; a new task does not get initialized ones | a new task can find the rounding mode of another, see [Floating Point and Vector Units](../17_powerpc/floating_point_and_vectors.md#the-kernel-and-the-fpu-registers) |
| Vector registers | only those whose bit is set in VRSAVE | a program that uses a vector register without its bit loses it at a switch |
| The reservation of `lwarx` | canceled on purpose | a `lwarx`/`stwcx.` loop simply repeats |

A voluntary switch and a preemption do not differ in what is saved: both go through the stub. They differ in where the task stands afterwards. A preempted task can be at any instruction. A task that waits always stands behind the `sc` in `Wait()`, with the arguments of the surrounding calls already overwritten by the scratch registers of the functions in between.

### Reading the Registers of a Task That Does Not Run

What a debugger wants is the saved `ip`, `lr`, `msr` and the general registers of a ready or waiting task. Here the examined material ends, and it is better to say exactly where:

| Question | State of knowledge |
|---|---|
| Where is the saved stack pointer? | `tc_SPReg`, offset 54 of `struct Task`. Public, valid while the task does not run |
| Where is the context block of a task? | The debug kernel prints it when the task is created: `[_impl_AddTask] Task = ..., ETask = ..., Context = ...`. The blocks lie 992 bytes apart, the private ETask structures 192 bytes (`kern_ExtendedTaskCache`) |
| Which field of `Task` or ETask points to the context? | **Not determined.** `tc_ETask` (offset 34 of the public structure) leads to the ETask; the offset of a context pointer inside it was not read. With a stock kernel, which prints no such line, the block of a given task can therefore not be found by a documented or established path |
| Is the block a `struct ExceptionContext`? | **Not verified.** The public structure has 968 bytes; the block has 992, the same number that the stub reserves on the exception stack, where the structure begins 16 bytes above the stack pointer. That the per-task block has the same layout is a plausible reading, nothing more |
| How does the state get from the exception stack into the block? | Not read: whether the stub writes into the block directly or the dispatcher copies it |
| The other boards (Pegasos II, Sam460ex, AmigaOne, Classic) | Not examined beyond the dummy `stwcx.`, which all their kernels contain |

If you want to test the reading on a stopped guest with a debug kernel: take the `Context` address of a waiting task from the log, and look at offsets 0 and 16 of the block for a `struct ExceptionContext`. The layout is right where `gpr[1]` (offset 20 of the structure) equals `tc_SPReg` of the task, `ip` (offset 12) lies in the code of the kernel and `msr` (offset 8) looks like a user-mode value. [ExecBase and Structures](execbase_and_structures.md#exceptioncontext) has the offsets.

Without that, the fallback is the stack. `tc_SPReg` and the back chain give the chain of callers of every sleeping task, which is what `taskstack.py` prints; the function that called the kernel directly does not appear in it, the same gap as in a crash report ([Reading Crash Logs](../13_diagnostics/crash_logs.md)). For the purpose of a hang that is usually enough: [Live Inspection](../13_diagnostics/live_inspection.md#from-a-waiting-task-to-the-owner-of-the-lock) goes on from a waiting task to the lock it waits for.

---

## Multiple Cores

The P5020 processor of the X5000 has two cores. exec 53.89 has one ready list and one running task, so it uses only one of them. Whether any 54.x kernel uses the second we do not know.

The second core does not start by itself. After a reset the chip holds it until software sets its bit in the *boot release register*; only core 0 may begin to fetch instructions. Under the emulator the firmware U-Boot releases it and parks it in a waiting loop, and AmigaOS leaves it there.[^cores]

The headers prepare for it. `SetTaskAffinityTags()` and `GetSystemInfoTags()` exist from V54.48 and V54.27, and the autodoc says that the affinity call has no effect on a single-core system. Neither method exists in 53.89, and 54.30 has only the second; 54.57 has both. Calling a missing one jumps past the end of the interface; the [Interface Catalog](../15_references/interface_catalog.md) shows the check. As of V54 a new task is to go to the core that created it, unless the tag `AT_Core` says otherwise.

Code that uses `Forbid()` as a lock depends on there being one core. Use a mutex or a semaphore in new code.

---

## When to Use a Helper, and When Not

| Situation | Use |
|---|---|
| The program waits for windows, ports and timers | no helper: one `Wait()` on several signals does it |
| A long calculation, while the window must react | a process at priority −1 or lower |
| Slow file or network work beside the window | a process, because a task may not call dos.library |
| A small loop with exact timing beside a device | a task whose stack is locked with the tag `CT_LockStack, TRUE`: the stack stays in physical memory, so that no page fault can delay the task. On a machine without a pager, such as the X5000, it changes nothing |
| Many short jobs | one worker that waits for messages, not one task per job |
| Another program must run | `SystemTags()` or a process, see [Processes](../05_dos/processes.md) |
| More speed from a second processor core | nothing to gain with exec 53.89, see [Multiple Cores](#multiple-cores) |

A helper may not simply use what the main process has opened. As a rule, an object that **waits or is waited on** belongs to one task: a message port signals the task that created it, an I/O request comes back to the reply port of its sender, and a window's IDCMP port belongs to the task that opened the window. Let each task create its own ports and requests, and pass data between tasks by message. Whether a second task may draw into the same window, use the same 3D context or play on the same audio unit is a rule of each library, not of exec; this article cannot answer it in general. Start at [Messages and Signals](messages_and_signals.md#creating-and-freeing-a-port) for ports, [Device Model](../09_devices/device_model.md) for I/O requests, [Bitmaps and RastPorts](../06_graphics/bitmaps_and_rastports.md) for drawing and [AHI Audio](../09_devices/ahi_audio.md) for sound, and look in the autodoc of the library for the word "task".

---

## Best Practices

1. Create a process, unless you are sure that the helper never needs dos.library.
2. Stay at priority 0 or below; go higher only for work that takes microseconds.
3. Sleep in `Wait()`. Never test a variable in a loop.
4. Pass arguments with `AT_Param1`, and keep them valid until the helper has reported.
5. Signal when the helper is ready, and signal when it is done.
6. Call `Forbid()` before the last signal of a task.
7. Give a task at least 16 KiB of stack, and check the deepest use.
8. Do not leave the program while a helper still runs.

---

## Pitfalls

### 1. "Signaled Means Gone"

This is the bug from the overview:

```c fragment
/* Wrong: the worker is still inside this function when the parent wakes. */
static void worker(struct Job *job)
{
    do_work(job);
    IExec->Signal(job->parent, job->done_mask);
}   /* <- this return may be fetched from freed memory */
```

If the worker has a lower priority than the parent, `Signal()` switches to the parent at once. With equal priorities the same happens when a tick falls between the signal and the end of the worker, which is rare and therefore worse to find.

```mermaid
sequenceDiagram
    participant P as Parent
    participant W as Worker, lower priority
    participant C as Program code in memory
    alt Wrong: Signal() alone
        W->>P: Signal(done_mask), the parent runs at once
        P->>C: exits, the program is unloaded
        W->>C: fetches its return from freed memory
    else Right: Forbid() first
        W->>W: Forbid()
        W->>P: Signal(done_mask)
        Note over P: ready, but held back
        W->>C: executes its return
        Note over W: task removed, Forbid() ends
        P->>C: exits, the program is unloaded
    end
```

In our test the result was an instruction fault that froze the system. Call `Forbid()` before the signal, as in the example:

```c fragment
/* Right: the parent cannot run until this task is gone. */
IExec->Forbid();
IExec->Signal(job->parent, job->done_mask);
```

For processes, dos.library offers death messages and child tags, which are the better tool.

### 2. "Busy Waiting Is Harmless at Priority 0"

```c fragment
/* Wrong. */
while (!job.finished)
    ;
```

Equal tasks lose half of their time, and lower ones never run. If the worker has a lower priority, the loop never ends. `Wait()` costs nothing:

```c fragment
/* Right: sleep until the worker signals. */
IExec->Wait(job.done_mask);
```

### 3. "Forbid() Holds While I Wait"

```c fragment
/* Wrong: DoIO() waits, and other tasks change the list meanwhile. */
IExec->Forbid();
entry = find_entry(list, name);
IExec->DoIO(io);
IExec->Remove(entry);
IExec->Permit();
```

`Wait()` gives up a `Forbid()` until the task runs again. Many functions wait internally: semaphores, I/O, memory allocation. A `Forbid()` around them protects nothing. Protect the list with a mutex, which stays locked while its owner waits.

### 4. "The Child Has Already Started"

After `CreateTaskTags()` a higher-priority child may not run for up to 50 ms. Do not read results or rely on its message port. Handshake with a signal:

```c fragment
/* Wrong: the child has not created its port yet. */
IExec->CreateTaskTags("server", 1, server, 16384, AT_Param1, &start, TAG_DONE);
IExec->PutMsg(start.port, msg);
```

```c fragment
/* Right: the child signals when start.port is ready. */
if (IExec->CreateTaskTags("server", 1, server, 16384, AT_Param1, &start, TAG_DONE) != NULL) {
    IExec->Wait(start.ready_mask);
    IExec->PutMsg(start.port, msg);
}
```

### 5. "RemTask() Stops the Worker"

`RemTask()` on another task frees only the memory in `tc_MemEntry`; the autodoc calls the use on other tasks "very dangerous". Semaphores stay locked, I/O keeps running and libraries stay open. Ask it to stop with a signal, usually `SIGBREAKF_CTRL_C`, and wait for the answer.[^pitfalls]

```c fragment
/* Wrong. */
IExec->RemTask(worker_task);
/* Right: the worker checks for this signal and reports as in the example. */
IExec->Signal(worker_task, SIGBREAKF_CTRL_C);
IExec->Wait(job.done_mask);
```

### 6. "4 KiB Was Enough on the 68k"

A task stack that is too small destroys the block below without any message. Oversize it in development, and look at the deepest use before you reduce it.

---

## Compared with Other Systems

| | AmigaOS 4 | AmigaOS 3.x | Linux | Windows |
|---|---|---|---|---|
| Unit that runs | task, process | task, process | thread | thread |
| Normal policy | fixed priority, round robin | fixed priority, round robin | fair share of time | priority with temporary boosts |
| Higher number means | more important | more important | `nice`: less important | more important |
| Low priority under load | gets nothing | gets nothing | gets a small share | gets an occasional boost |
| End of a helper is reported by | your own signal; for a process also a death message | your own signal | `pthread_join()` | wait for the thread handle |
| Memory of a program | shared by all | shared by all | private to the process | private to the process |

The closest relative on Linux is the real-time policy SCHED_RR: fixed priorities, and equal tasks take turns. The comparison ends at the limits, because Linux reserves some time for normal threads by default, and exec reserves none.[^others]

On **Linux**, `nice` is a hint. Here priorities are absolute, higher numbers are more important, and there is no time-sharing between different priorities. Those who know **POSIX threads** will miss `join`, thread-local cleanup and cancellation: build the end handshake yourself.

Coming from **AmigaOS 3.x**, do not build `struct Task` by hand with `AddTask()`; the autodoc says to use `CreateTaskTags()` instead. `tc_Switch` and `tc_Launch` hooks, and reading `ThisTask` from ExecBase, are obsolete practice: use `FindTask(NULL)`.

---

## FAQ

**Why does my program freeze the desktop?** It probably loops without `Wait()` at a priority above that of Workbench or input.device, see [Which Priority Should My Task Have?](#which-priority-should-my-task-have).

**Can I use POSIX threads?** Some C libraries offer them, see [C Runtimes](../12_toolchain/c_runtimes.md).

---

## References

- SDK 54.25: `exec/tasks.h`, `exec/exectags.h`, `exec/execbase.h`, `interfaces/exec.h`
- SDK 54.25 autodocs: `exec.doc` (`CreateTask`, `NewStackRun`, `SetTaskPri`, `SuspendTask`, `GetTaskAttrs`, `Forbid`, `SetTaskAffinity`, `GetSystemInfo`)
- x5000-emu, `docs/os4-internals.md` §2.4 (stacks), §6 (task list)

## See Also

- [ExecSG Overview](execsg_overview.md)
- [Processes](../05_dos/processes.md)
- [Messages and Signals](messages_and_signals.md)
- [Memory](memory.md)
- [Virtual Memory and Pager](virtual_memory_pager.md)
- [Libraries and Interfaces](libraries_and_interfaces.md)
- [A Worker Process with a Port](worker_process.md)
- [Interrupts and Timers of the X5000](../01_hardware/x5000/interrupts_and_timers.md)
- [Exceptions and Privilege](../17_powerpc/exceptions_and_privilege.md)
- [Live Inspection](../13_diagnostics/live_inspection.md)
- [Interface Catalog](../15_references/interface_catalog.md)

[^dos]: `exec.doc/CreateTask`. Its own example calls `printf()` from a task, against its own text; do not copy it. The guard pages were checked on exec 53.89, 54.30 and 54.57.
[^openlib]: Disassembly of `ramlib.kmod` 53.19, and one test on the emulated X5000 with exec 53.89.
[^states]: `exec.doc/SuspendTask` and `exec.doc/RestartTask`; the suspended server was observed with exec 53.89 and 54.30. State values: `exec/tasks.h`; the test of a pointer: `exec/exectags.h`.
[^dispatch]: Disassembly of `kernel.debug` 53.89, link addresses 0x01003888–0x010043A0. The decision at the end of an exception is the same in 54.30 (`kernel.debug`, 0x010085DC–0x01008998); the rest of the 54.x scheduler was not compared. The effect of `TF_EXCEPT` signal exceptions on switching was read in the code only. Kernel addresses in these footnotes are link addresses; in a running X5000 the kernel's code lies 0x007FFF80 higher, see [Relocation](../02_boot/kicklayout_and_loader.md#relocation).
[^quantum]: Boot log of the X5000 with exec 53.89; the table shows `ex_EClockFrequency` and the private quantum field of ExecBase on emulated machines, exec 54.30, Classic 53.70. The constant of the Sam kernels was read in the disassembly of 54.30 and 54.57, the shrinking time is our conclusion.
[^runs]: All emulated: the runs up to 49.99 ms on the X5000 with exec 53.89, the longer ones with 54.30. The reload was looked for in the disassembly of the dispatcher of 53.89; that a task gets only the rest of a period is our conclusion from it and from the runs. The one-shot use of the decrementer and the hook of timer.device: disassembly of `kernel.debug` 53.89 and timer.device 53.2, as cited in [Interrupts and Timing on the X5000](../14_driver_development/x5000_interrupts_and_timing.md#decrementer-one-register-for-everybody). How the hook computes the end of the quantum was not read here; that the ends form a fixed grid of 50 ms is inferred from the runs.
[^picture]: Delays measured on the emulated X5000, exec 53.89, see the next section.
[^signal]: Emulated X5000, exec 53.89; the times are emulated times. The quotation: `exec.doc/AddTask`.
[^priorities]: Task list of a running X5000 system with exec 53.89; priority 30 was seen with 54.30 and 54.57. The priority of `compose.task` and the stopped screen: measured on the emulated X5000, as cited in the linked article. That semaphores and mutexes leave the priority alone was tested on all three.
[^stacks]: Page table entries below the stacks of all tasks and the code of `__alloc_stack`, exec 53.89; guard pages below process stacks and adjacent task stacks were also found with 54.30 and 54.57. The message about the guard page is a string in the fault handler of `kernel.debug` 53.89, and the quotation stands in `exec.doc/CreateTask`.
[^newstack]: All from the autodoc, `exec.doc/NewStackRun`.
[^cores]: One list and one running task: disassembly of exec 53.89; that this means one core is our conclusion. Start of the cores: P5020 manual, section 27.3.15; U-Boot and the parked core: x5000-emu, `docs/x5000-machine.md` §5.1. The new calls: `exec.doc/SetTaskAffinity`, `GetSystemInfo` and `AddTask`; which kernel has them was checked on the running systems.
[^pitfalls]: `exec.doc/RemTask`; for `Forbid()` in pitfall 3 `exec.doc/Forbid`.
[^others]: AmigaOS 3.x: ROM Kernel Reference Manual on [scheduling](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node0287.html), [priorities](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node02BF.html) and [missing memory protection](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node000C.html); [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2), `exec.doc/AddTask` and `RemTask`. Linux: [sched(7)](https://man7.org/linux/man-pages/man7/sched.7.html), [nice(2)](https://man7.org/linux/man-pages/man2/nice.2.html), [pthread_join(3)](https://man7.org/linux/man-pages/man3/pthread_join.3.html), [pthread_cleanup_push(3)](https://man7.org/linux/man-pages/man3/pthread_cleanup_push.3.html). Windows: [scheduling priorities](https://learn.microsoft.com/en-us/windows/win32/procthread/scheduling-priorities), [priority boosts](https://learn.microsoft.com/en-us/windows/win32/procthread/priority-boosts), [creating threads](https://learn.microsoft.com/en-us/windows/win32/procthread/creating-threads), [address space](https://learn.microsoft.com/en-us/windows/win32/memory/virtual-address-space).
[^voluntary]: That `Wait()` puts the task into the waiting list and switches: disassembly of exec 53.89, see [Messages and Signals](messages_and_signals.md#wait-ends-a-forbid-while-the-task-sleeps). That exec switches tasks through `sc`: stated for the X5000 kernels in [Exceptions and Privilege](../17_powerpc/exceptions_and_privilege.md#the-system-call-instruction). Which function of exec is passed in r3 was not noted.
[^idle]: Address range: program counter sampled on the emulated X5000 with the debug kernel 53.89, as given in [Live Inspection](../13_diagnostics/live_inspection.md). The loop: disassembly of `kernel.debug` 53.89, link addresses 0x01008888 to 0x01008890; the kernels of 54.30, stock and debug, contain the same three instructions. `wait`, HID0 and the machine state register: e5500 Core Reference Manual Rev. 4, sections 3.4.6.3, 2.12 and 2.7.1. The kernel 54.57 and those of the other boards were not examined for this.
[^switch]: Steps 1 to 3 and 6: the stub of the X5000 debug kernel 54.57, as described and cited in [Exceptions and Privilege](../17_powerpc/exceptions_and_privilege.md#the-path-of-an-exception). Counters in step 4: disassembly of `kernel.debug` 53.89. Size and purpose of the two caches: boot log of the debug kernel, see [Memory System Internals](memory_system_internals.md). The dummy `stwcx.`: X5000 54.30 at 0x01007138 and 54.57 at 0x010073E8. The log line and the distance of 992 bytes: boot log of the debug kernel 53.89 on the emulated X5000. FPU and VRSAVE: tests cited in [Floating Point and Vector Units](../17_powerpc/floating_point_and_vectors.md).
