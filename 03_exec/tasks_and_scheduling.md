[← Home](../README.md) · [Exec](README.md)

# Tasks and Scheduling — Priorities, Quantum, Stacks

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE (exec 53.x); differences in 54.x are marked

## Overview

A program starts a worker task, waits for its "done" signal, frees everything and exits. It passes every test. One day the machine freezes: the worker had sent the signal but had not yet executed its last two instructions, and by then the code of the program was no longer in memory. This happened to a test program for this article and took the whole system down `[Live]` exec 53.89.

The scheduler did exactly what it promises. AmigaOS 4 keeps the model of AmigaOS 3.x: fixed priorities, preemption, round robin among equals. The highest-priority ready task runs, and a lower one gets nothing until every higher one waits. The rules are simple, and correct programs must be written against the rules, not against the timing that a test happens to show.

What did change since 3.x:

- `struct Task` is only the public half of a task. Register context and bookkeeping are in private structures.
- `CreateTaskTags()` replaces the link-library function `CreateTask()` and passes arguments.
- Process stacks have guard pages. Task stacks do not.
- A crashed task is a visible state, `TS_CRASHED`, and not the end of the system.

---

## Task or Process

| | Task | Process |
|---|---|---|
| Created with | `IExec->CreateTaskTags()` | `IDOS->CreateNewProcTags()` |
| Structure | `struct Task` | `struct Process`, begins with a `struct Task` |
| May call dos.library | **no** | yes |
| May open disk-based libraries | **no**, by the autodoc `[AutoDoc]` `exec.doc/CreateTask`; see below | yes |
| Stack guard pages in 53.89, 54.30 and 54.57 | no `[Live]` | yes `[Live]` |
| Typical use | small loop serving a device or a timer | everything else |

When in doubt, create a process. `printf()`, `fopen()` and a debugging message to the console are all dos.library calls. The example in the autodoc of `CreateTask` calls `printf()` from a task, against its own text; do not copy it.

The rule about libraries is stricter than the implementation. When a plain task calls `OpenLibrary()`, ramlib 53.19 passes the request to its own process and waits for the answer `[RE]`, so the file is found and loaded. The library's open code, however, runs in your task. In a test, a task opened lowlevel.library from disk; the library was loaded and initialized, opened AmigaInput.library in turn, and the call never returned `[Live]`. Open libraries in the process and pass the interface to the task.

### The Public Structure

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

The rest holds the pointers for exception and trap code, the stack bounds `tc_SPLower` and `tc_SPUpper`, the list `tc_MemEntry` of memory that exec frees with the task, and `tc_UserData`. The excerpt stops before `tc_ETask`: that field is a pointer to a private structure which, says the header, "must *NOT* be accessed" `[SDK]` `exec/tasks.h`. The CPU registers are in a third block, the context, allocated from the kernel heap. The debug kernel prints all three addresses for each new task `[Live]`:

```text
[HAL_InitTaskContext] Context at 0xEF84C3E0 (physical 0x1E70D3E0)
[_impl_AddTask] Task = 0x56E84840, ETask = 0xEF812010, Context = 0xEF84C3E0
[_impl_AddTask] Stack bottom = 0x586AF000, Stack top = 0x586B3000, Stack pointer = 0x586B2FD0
[_impl_AddTask] Task added to ready list
```

---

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

A suspended task still receives signals, but they do not wake it `[AutoDoc]` `exec.doc/SuspendTask`. They are not lost: a server that was suspended while requests arrived answered them after the restart `[Live]` exec 53.89 and 54.30, see [System Processes](system_processes.md#how-this-list-was-made). `RestartTask()` does nothing for a crashed task `[AutoDoc]` `exec.doc/RestartTask`. Such a task stays in memory with all its locks and open files until the Grim Reaper window continues or removes it, see [Reading Crash Logs](../13_diagnostics/crash_logs.md#step-1-get-the-log).

`tc_State` uses the values `TS_RUN` 2, `TS_READY` 3, `TS_WAIT` 4, `TS_CRASHED` 7 and `TS_SUSPENDED` 8 `[SDK]` `exec/tasks.h`. A task of another program can disappear between two instructions of yours. To test a stored task pointer, use `GetTaskAttrsTags()` with `GTATAG_IsValidTask` `[SDK]` `exec/exectags.h`.

---

## How the Next Task Is Chosen

From the disassembly of exec 53.89 (`kernel.debug`, link addresses 0x01003888–0x010043A0) `[RE]`:

1. Something requests a reschedule: a decrementer tick, or `Signal()` that made a task ready which now heads the ready list.
2. At the exit of the exception, the kernel checks that neither `Forbid()` nor `Disable()` is in force. If one is, the request stays pending.
3. It compares the head of the ready list with the running task. It switches if the head has a **higher** priority, or if the quantum has ended and the head has at least the same priority.
4. The old task is put into the ready list by priority, **behind** tasks of equal priority.
5. The head of the list becomes the running task. The nesting counters are saved in and restored from `tc_IDNestCnt` and `tc_TDNestCnt`, so a `Forbid()` belongs to the task that called it.

If no task is ready, idle.task runs. It is an ordinary task with priority −128 `[Live]`.

There is no aging, no boost for interactive tasks, and no fairness between priorities in this code `[RE]`. A task at priority 1 with an endless loop stops everything at priority 0, including most applications.

### The Quantum Is 50 ms

The boot log says `Default quantum: 0x001312D0` and `Decrementer frequency: 25 MHz` `[Live]`. That is 1,250,000 ticks, or 50 ms. The fields `Quantum` and `Elapsed` in ExecBase both contain 4 and do not describe this value `[Live]`.

The number of ticks follows the clock of the machine, with one exception:

| Machine (emulated) | Ticks per second | Quantum in ticks | Time |
|---|---|---|---|
| X5000 | 25,000,000 | 1,250,000 | 50 ms |
| Pegasos II | 33,333,333 | 1,666,666 | 50 ms |
| Classic, first boot | 16,993,760 | 849,688 | 50 ms |
| Classic, second boot | 44,094,580 | 2,204,729 | 50 ms |
| Sam460ex | 1,150,000,011 | 33,333,333 | 29 ms |

*`ex_EClockFrequency` and the private quantum field of ExecBase `[Live]`; exec 54.30, Classic 53.70.* The Classic kernel measures the clock at each boot; the two values are products of the emulator. The kernels for the Sam440 and the Sam460ex use 33,333,333 as a constant `[RE]` 54.30 and 54.57. That is 50 ms only at 667 MHz, so the time shrinks with a faster processor `[Inferred]`.

On the X5000, 50 ms is the period of the tick and not a guaranteed run time. The decrementer is reloaded by its own exception, and no reload was found in the dispatcher `[RE]`. The tick is therefore a free-running clock, and a task that becomes running in the middle of a period gets only the rest `[Inferred]`. The upper half of the picture shows this case. A measurement with two busy tasks of equal priority fits: their uninterrupted runs lasted from about 4 ms to 49.99 ms (emulated X5000, 53.89) `[Live]`. Do not take 50 ms for an upper limit: on a heavily loaded host, single runs with 54.30 lasted up to 67 ms on the X5000, 83 ms on the Pegasos II and 105 ms on the Sam460ex `[Live, emulated]`. Whether the emulator or the scheduler causes this was not examined.

<img src="assets/tick_and_preemption.svg" width="960" alt="Time axis with a tick every 50 ms. Of two busy tasks of equal priority, one that starts between two ticks runs only to the next tick. A child of priority +1 waits for the next tick after CreateTaskTags(), 5 to 49 ms, but runs 2 to 26 microseconds after Signal()">

*Emulated X5000, exec 53.89. The delays are measured `[Live, emulated]`, see the next section. That a task gets only the rest of a period is `[Inferred]` from the code.*

### Signal() Preempts at Once, CreateTaskTags() Does Not

A task with a higher priority than its creator was started, then signaled several times. The creator was spinning, not waiting (emulated X5000, time values are emulated) `[Live]`:

| Event | Did the other task run before the call returned? | Delay |
|---|---|---|
| `CreateTaskTags()`, child priority +1 | no, 3 of 3 | 5 to 49 ms, up to the next tick |
| `Signal()`, child priority +1 | yes, 15 of 15 | 2 to 26 µs |
| `Signal()`, child priority −1 | no, 15 of 15 | only after the creator waited |

So a new task is placed in the ready list, but nobody asks for a reschedule. This contradicts the autodoc, which says of `AddTask()` that "a reschedule will be run" `[AutoDoc]` `exec.doc/AddTask`. The lower half of the picture above shows both calls. Do not rely on either behavior. If the child must have started before you continue, let it send a signal and wait for it.

### Priorities in a Running System

A selection from a running Workbench `[Live]` exec 53.89; the row for priority 30 was seen in 54.30 and 54.57 only:

| Priority | Who |
|---|---|
| 30 | `Exec Command and Control`, which [does nothing yet](system_processes.md#kernel) |
| 21 | ClickToFront |
| 20 | input.device, Ethernet driver |
| 18 | USB stack |
| 12–15 | SATA driver, USB host controller |
| 5–10 | file system handlers, reaper.task |
| 1 | Workbench |
| 0 | Shell and applications |
| −1 | ramlib.support, `Mounter Task` |
| −128 | idle.task |

Practical ranges `[Inferred]` from this table: applications stay at 0; calculation tasks go to −1 or lower, so that the desktop stays responsive; an audio or stream task that runs for microseconds may use 5 to 10. Above 20 you compete with the mouse pointer.

`ObtainSemaphore()` and `MutexObtain()` do not raise the priority of the owner `[Live]` exec 53.89, 54.30 and 54.57. Only the board lock of graphics.library does, see [Synchronization](synchronization.md#signalsemaphore). A low-priority owner that is kept from running by a middle task blocks a high-priority waiter for as long as the middle task is busy (priority inversion, [drawn here](synchronization.md#signalsemaphore)). Do not share a semaphore between a priority 10 task and a priority −5 task.

---

## Stacks

| Stack created by | Bounds | Below the stack |
|---|---|---|
| `NewStackRunTags()`, DOS processes, Shell commands | size rounded up to 4 KiB pages | 4 inaccessible guard pages (16 KiB) |
| `CreateTaskTags()` | page aligned, size as requested | **ordinary memory of somebody else** |

The table comes from the page table entries below the stacks of all tasks `[Live]` and from the code of `__alloc_stack` `[RE]` exec 53.89; in 54.30 and 54.57, four guard pages below process stacks and adjacent task stacks were found as well `[Live]`.

<img src="assets/stack_overflow_guard_pages.svg" width="960" alt="Two address columns. Left, a process stack with four inaccessible guard pages below it: an overflow stops there, a large array can jump over them. Right, two task stacks directly below each other: the overflow of the upper one overwrites the lower one">

*Left: exec 53.89, guard pages also seen in 54.30 and 54.57 `[RE]` `[Live]`. The addresses on the right are those of two worker tasks in a test, emulated X5000, exec 53.89 `[Live]`.*

The hub.usbfd tasks are plain tasks with guard pages: what counts is how the stack was made, not the node type. The difference has serious effects:

- A **process** that overflows its stack hits a guard page, and the debug kernel reports "Task hit stack guard page" `[RE]` (string and fault handler in `kernel.debug`). A large array can jump over 16 KiB of guard area.
- A **task** that overflows writes into the neighbor. In the test two worker tasks had stacks at 0x56E9B000–0x56E9F000 and 0x56E9F000–0x56EA3000, one directly below the other `[Live]`.

The autodoc recommends `CreateTask()` for features "like automatic stack enlargement" `[AutoDoc]` `exec.doc/CreateTask`. No such mechanism was found in the page fault path of exec 53.89 `[RE]`, and task stacks have no guard page that could trigger it. Treat stack sizes as fixed.

PowerPC code needs more stack than 68k code: every function has a frame that is a multiple of 16 bytes, and exec and library code run on your stack too. Interrupts have a [stack of their own](interrupts_and_exceptions.md). 16 KiB is a sensible minimum for a task, 64 KiB or more for a process that uses the C library `[Inferred]` from the live system, where handlers use 16 to 64 KiB.

To run one function with a large stack, for example a recursive parser, use `NewStackRunTags()` (V52.6). It allocates a guarded stack, calls the function in the same task and returns its result; −1 means failure. Your function should therefore return no negative values, or the caller cannot tell the two apart. The default size is only 8 KiB. If memory is short, it reduces the size, by default down to one page. Set `NSR_MinStackSize` to the size you really need `[AutoDoc]` `exec.doc/NewStackRun`.

---

## Complete Example: A Worker That Ends Safely

The worker receives its data through `AT_Param1`, works, and reports. The important line is `Forbid()` before the last `Signal()`. It keeps the parent from running until the worker has left its code and has been removed; the removal ends the `Forbid()`. Run on the emulated X5000 `[Live]`. `IExec` and `IDOS` are set up by the startup code and `-lauto`.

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

```text
2262 primes below 20000, worker stack 16384 bytes
```

---

## Multiple Cores

The P5020 processor of the X5000 has two cores. exec 53.89 has one ready list and one running task `[RE]`, so it uses one of them `[Inferred]`. The 54.x headers prepare for more: `SetTaskAffinityTags()` and `GetSystemInfoTags()` exist from V54.48 and V54.27, and the autodoc says that the affinity call has no effect on a single-core system `[AutoDoc]` `exec.doc/SetTaskAffinity`. Neither method exists in 53.89, and 54.30 has only the second; 54.57 has both `[Live]`. Calling a missing one jumps past the end of the interface. The [Interface Catalog](../15_references/interface_catalog.md) shows the check. As of V54 a new task is to go to the core that created it, unless the tag `AT_Core` says otherwise `[AutoDoc]` `exec.doc/AddTask`.

Code that uses `Forbid()` as a lock depends on there being one core. Use a mutex or a semaphore in new code.

---

## Pitfalls

### 1. "Signaled Means Gone"

```c fragment
/* Wrong: the worker is still inside this function when the parent wakes. */
static void worker(struct Job *job)
{
    do_work(job);
    IExec->Signal(job->parent, job->done_mask);
}   /* <- this return may be fetched from freed memory */
```

If the worker has a lower priority than the parent, `Signal()` switches to the parent at once. With equal priorities the same happens when a tick falls between the signal and the end of the worker, which is rare and therefore worse to find `[Inferred]` from rule 3 above.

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

In the test the result was an instruction fault that froze the system. Call `Forbid()` before the signal, as above. For processes, dos.library offers death messages and child tags, which are the better tool.

### 2. "Busy Waiting Is Harmless at Priority 0"

```c fragment
/* Wrong. */
while (!job.finished)
    ;
```

Equal tasks lose half of their time, and lower ones never run. If the worker has a lower priority, the loop never ends. `Wait()` costs nothing.

### 3. "Forbid() Holds While I Wait"

`Wait()` gives up a `Forbid()` until the task runs again `[AutoDoc]` `exec.doc/Forbid`. Many functions wait internally: semaphores, I/O, memory allocation. A `Forbid()` around them protects nothing.

### 4. "The Child Has Already Started"

After `CreateTaskTags()` a higher-priority child may not run for up to 50 ms. Do not read results or rely on its message port. Handshake with a signal.

### 5. "RemTask() Stops the Worker"

`RemTask()` on another task frees only the memory in `tc_MemEntry`; the autodoc calls the use on other tasks "very dangerous" `[AutoDoc]` `exec.doc/RemTask`. Semaphores stay locked, I/O keeps running and libraries stay open. Ask it to stop with a signal, usually `SIGBREAKF_CTRL_C`, and wait for the answer.

### 6. "4 KiB Was Enough on the 68k"

A task stack that is too small destroys the block below without any message. Oversize it in development, and look at the deepest use before you reduce it.

---

## What Programmers From Other Systems Get Wrong

- **Linux**: priorities are absolute, not a hint like `nice`. There is no time-sharing between different priorities. Higher numbers are more important.
- **POSIX threads**: there is no `join`, no thread-local cleanup and no cancellation. Build the end handshake yourself.
- **AmigaOS 3.x**: do not build `struct Task` by hand with `AddTask()`; the autodoc says to use `CreateTask()` instead. `tc_Switch` and `tc_Launch` hooks, and reading `ThisTask` from ExecBase, are obsolete practice: use `FindTask(NULL)`.

---

## Unknown or Not Tested

- Any use of a second core in exec 54.x. The decision at the end of an exception was read in 54.30 (`kernel.debug`, 0x010085DC–0x01008998) and is the one described above `[RE]`; the rest of the scheduler of 54.x was not compared.
- The effect of `TF_EXCEPT` signal exceptions on switching was read in the code only.

---

## References

- SDK 54.25: `exec/tasks.h`, `exec/exectags.h`, `exec/execbase.h`, `interfaces/exec.h`
- SDK 54.25 autodocs: `exec.doc` (`CreateTask`, `NewStackRun`, `SetTaskPri`, `SuspendTask`, `GetTaskAttrs`, `Forbid`, `SetTaskAffinity`, `GetSystemInfo`)
- x5000-emu, `docs/os4-internals.md` §2.4 (stacks), §6 (task list)

## See Also

- [ExecSG Overview](execsg_overview.md)
- [Memory](memory.md)
- [Virtual Memory and Pager](virtual_memory_pager.md)
- [Libraries and Interfaces](libraries_and_interfaces.md)
- [Interface Catalog](../15_references/interface_catalog.md)
