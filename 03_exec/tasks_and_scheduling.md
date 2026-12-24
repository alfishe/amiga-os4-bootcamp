[← Home](../README.md) · [Exec](README.md)

# Tasks and Scheduling — Who Runs, for How Long, on Which Stack

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE (exec 53.x); differences in 54.x are marked

A program starts a worker task, waits for its "done" signal, frees everything and exits. It passes every test. One day the machine freezes: the worker had sent the signal but had not yet executed its last two instructions, and by then the code of the program was no longer in memory. A small test program of ours did exactly this and took the whole system down.

The scheduler had kept its promises. AmigaOS 4 uses the model of AmigaOS 3.x: fixed priorities, preemption, round robin among equals. The highest-priority ready task runs, and a lower one gets nothing until every higher one waits. Write your program against these rules, not against the timing that a test happens to show.

Around the rules, much is new. `struct Task` is only the public half of a task; register context and bookkeeping are in private structures. `CreateTaskTags()` replaces the link-library function `CreateTask()` and passes arguments. A crashed task is a visible state, `TS_CRASHED`, and not the end of the system. And the stack of a process is guarded against overflow, while the stack of a task is not.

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

The rest holds the pointers for exception and trap code, the stack bounds `tc_SPLower` and `tc_SPUpper`, the list `tc_MemEntry` of memory that exec frees with the task, and `tc_UserData`. The excerpt stops before `tc_ETask`: that field is a pointer to a private structure which, says the header, "must *NOT* be accessed". The CPU registers are in a third block, the context, allocated from the kernel heap. The debug kernel prints all three addresses for each new task:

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

A suspended task still receives signals, but they do not wake it. They are not lost either: a server that was suspended while requests arrived answered them after the restart, see [System Processes](system_processes.md#which-tasks-block-what). `RestartTask()` does nothing for a crashed task. Such a task stays in memory with all its locks and open files until the Grim Reaper window continues or removes it, see [Reading Crash Logs](../13_diagnostics/crash_logs.md#step-1-get-the-log).[^states]

`tc_State` uses the values `TS_RUN` 2, `TS_READY` 3, `TS_WAIT` 4, `TS_CRASHED` 7 and `TS_SUSPENDED` 8. A task of another program can disappear between two instructions of yours. To test a stored task pointer, use `GetTaskAttrsTags()` with `GTATAG_IsValidTask`.

---

## How the Next Task Is Chosen

The rules, as the code of the kernel has them:[^dispatch]

1. Something requests a reschedule: a decrementer tick, or `Signal()` that made a task ready which now heads the ready list.
2. At the exit of the exception, the kernel checks that neither `Forbid()` nor `Disable()` is in force. If one is, the request stays pending.
3. It compares the head of the ready list with the running task. It switches if the head has a **higher** priority, or if the quantum has ended and the head has at least the same priority.
4. The old task is put into the ready list by priority, **behind** tasks of equal priority.
5. The head of the list becomes the running task. The nesting counters are saved in and restored from `tc_IDNestCnt` and `tc_TDNestCnt`, so a `Forbid()` belongs to the task that called it.

If no task is ready, idle.task runs, an ordinary task with priority −128.

Look also for what is not in the list. There is no aging, no boost for interactive tasks, and no fairness between priorities. A task at priority 1 with an endless loop stops everything at priority 0, including most applications.

### The Quantum Is 50 ms

At boot the kernel logs `Default quantum: 0x001312D0` and `Decrementer frequency: 25 MHz`. That is 1,250,000 ticks, or 50 ms. (The fields `Quantum` and `Elapsed` in ExecBase both contain 4 and do not describe this value.) The number of ticks follows the clock of the machine, with one exception:[^quantum]

| Machine (emulated) | Ticks per second | Quantum in ticks | Time |
|---|---|---|---|
| X5000 | 25,000,000 | 1,250,000 | 50 ms |
| Pegasos II | 33,333,333 | 1,666,666 | 50 ms |
| Classic, first boot | 16,993,760 | 849,688 | 50 ms |
| Classic, second boot | 44,094,580 | 2,204,729 | 50 ms |
| Sam460ex | 1,150,000,011 | 33,333,333 | 29 ms |

The exception is the Sam. The kernels for the Sam440 and the Sam460ex use 33,333,333 as a constant, which is 50 ms only at 667 MHz, so the time should shrink with a faster processor. The Classic kernel measures the clock at each boot; its two values are products of the emulator.

On the X5000, 50 ms is the period of the tick and not a guaranteed run time. The decrementer is reloaded by its own exception, and we found no reload in the dispatcher. The tick is therefore a free-running clock, and a task that starts to run in the middle of a period should get only the rest. Two busy tasks of equal priority behaved like that: their uninterrupted runs lasted from about 4 ms to 49.99 ms.

Do not take 50 ms for an upper limit either. On a heavily loaded host, single runs lasted up to 67 ms on the emulated X5000, 83 ms on the Pegasos II and 105 ms on the Sam460ex. Whether the emulator or the scheduler causes this was not examined.[^runs]

<img src="assets/tick_and_preemption.svg" width="960" alt="Time axis with a tick every 50 ms. Of two busy tasks of equal priority, one that starts between two ticks runs only to the next tick. A child of priority +1 waits for the next tick after CreateTaskTags(), 5 to 49 ms, but runs 2 to 26 microseconds after Signal()">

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
| 1 | Workbench |
| 0 | Shell and applications |
| −1 | ramlib.support, `Mounter Task` |
| −128 | idle.task |

Our advice from this table: applications stay at 0. Calculation tasks go to −1 or lower, so that the desktop stays responsive. An audio or stream task that runs for microseconds may use 5 to 10. Above 20 you compete with the mouse pointer.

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

The autodoc recommends `CreateTask()` for features "like automatic stack enlargement". We found no such mechanism in the page fault path of exec 53.89, and task stacks have no guard page that could trigger it. Treat stack sizes as fixed.

PowerPC code needs more stack than 68k code: every function has a frame that is a multiple of 16 bytes, and exec and library code run on your stack too. (Interrupts have a [stack of their own](interrupts_and_exceptions.md).) Going by what the handlers of a running system use, 16 to 64 KiB, we suggest 16 KiB as a minimum for a task and 64 KiB or more for a process that uses the C library.

To run one function with a large stack, for example a recursive parser, use `NewStackRunTags()` (V52.6). It allocates a guarded stack, calls the function in the same task and returns its result; −1 means failure. Your function should therefore return no negative values, or the caller cannot tell the two apart. The default size is only 8 KiB. If memory is short, it reduces the size, by default down to one page. Set `NSR_MinStackSize` to the size you really need.[^newstack]

---

## Complete Example: A Worker That Ends Safely

The worker receives its data through `AT_Param1`, works, and reports. The important line is `Forbid()` before the last `Signal()`. It keeps the parent from running until the worker has left its code and has been removed; the removal ends the `Forbid()`. `IExec` and `IDOS` are set up by the startup code and `-lauto`.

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

---

## Multiple Cores

The P5020 processor of the X5000 has two cores. exec 53.89 has one ready list and one running task, so it uses only one of them. Whether any 54.x kernel uses the second we do not know.[^cores]

The headers prepare for it. `SetTaskAffinityTags()` and `GetSystemInfoTags()` exist from V54.48 and V54.27, and the autodoc says that the affinity call has no effect on a single-core system. Neither method exists in 53.89, and 54.30 has only the second; 54.57 has both. Calling a missing one jumps past the end of the interface; the [Interface Catalog](../15_references/interface_catalog.md) shows the check. As of V54 a new task is to go to the core that created it, unless the tag `AT_Core` says otherwise.

Code that uses `Forbid()` as a lock depends on there being one core. Use a mutex or a semaphore in new code.

---

## Pitfalls

### 1. "Signaled Means Gone"

This is the bug from the beginning of the article:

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

In our test the result was an instruction fault that froze the system. Call `Forbid()` before the signal, as in the example. For processes, dos.library offers death messages and child tags, which are the better tool.

### 2. "Busy Waiting Is Harmless at Priority 0"

```c fragment
/* Wrong. */
while (!job.finished)
    ;
```

Equal tasks lose half of their time, and lower ones never run. If the worker has a lower priority, the loop never ends. `Wait()` costs nothing.

### 3. "Forbid() Holds While I Wait"

`Wait()` gives up a `Forbid()` until the task runs again. Many functions wait internally: semaphores, I/O, memory allocation. A `Forbid()` around them protects nothing.

### 4. "The Child Has Already Started"

After `CreateTaskTags()` a higher-priority child may not run for up to 50 ms. Do not read results or rely on its message port. Handshake with a signal.

### 5. "RemTask() Stops the Worker"

`RemTask()` on another task frees only the memory in `tc_MemEntry`; the autodoc calls the use on other tasks "very dangerous". Semaphores stay locked, I/O keeps running and libraries stay open. Ask it to stop with a signal, usually `SIGBREAKF_CTRL_C`, and wait for the answer.[^pitfalls]

### 6. "4 KiB Was Enough on the 68k"

A task stack that is too small destroys the block below without any message. Oversize it in development, and look at the deepest use before you reduce it.

---

## What Programmers From Other Systems Get Wrong

On **Linux**, `nice` is a hint. Here priorities are absolute, higher numbers are more important, and there is no time-sharing between different priorities. Those who know **POSIX threads** will miss `join`, thread-local cleanup and cancellation: build the end handshake yourself.

Coming from **AmigaOS 3.x**, do not build `struct Task` by hand with `AddTask()`; the autodoc says to use `CreateTask()` instead. `tc_Switch` and `tc_Launch` hooks, and reading `ThisTask` from ExecBase, are obsolete practice: use `FindTask(NULL)`.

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

[^dos]: `exec.doc/CreateTask`. Its own example calls `printf()` from a task, against its own text; do not copy it. The guard pages were checked on exec 53.89, 54.30 and 54.57.
[^openlib]: Disassembly of `ramlib.kmod` 53.19, and one test on the emulated X5000 with exec 53.89.
[^states]: `exec.doc/SuspendTask` and `exec.doc/RestartTask`; the suspended server was observed with exec 53.89 and 54.30. State values: `exec/tasks.h`; the test of a pointer: `exec/exectags.h`.
[^dispatch]: Disassembly of `kernel.debug` 53.89, link addresses 0x01003888–0x010043A0. The decision at the end of an exception is the same in 54.30 (`kernel.debug`, 0x010085DC–0x01008998); the rest of the 54.x scheduler was not compared. The effect of `TF_EXCEPT` signal exceptions on switching was read in the code only.
[^quantum]: Boot log of the X5000 with exec 53.89; the table shows `ex_EClockFrequency` and the private quantum field of ExecBase on emulated machines, exec 54.30, Classic 53.70. The constant of the Sam kernels was read in the disassembly of 54.30 and 54.57, the shrinking time is our conclusion.
[^runs]: All emulated: the runs up to 49.99 ms on the X5000 with exec 53.89, the longer ones with 54.30. The reload was looked for in the disassembly of 53.89; that a task gets only the rest of a period is our conclusion from it.
[^picture]: Delays measured on the emulated X5000, exec 53.89, see the next section.
[^signal]: Emulated X5000, exec 53.89; the times are emulated times. The quotation: `exec.doc/AddTask`.
[^priorities]: Task list of a running X5000 system with exec 53.89; priority 30 was seen with 54.30 and 54.57. That semaphores and mutexes leave the priority alone was tested on all three.
[^stacks]: Page table entries below the stacks of all tasks and the code of `__alloc_stack`, exec 53.89; guard pages below process stacks and adjacent task stacks were also found with 54.30 and 54.57. The message about the guard page is a string in the fault handler of `kernel.debug` 53.89, and the quotation stands in `exec.doc/CreateTask`.
[^newstack]: All from the autodoc, `exec.doc/NewStackRun`.
[^cores]: One list and one running task: disassembly of exec 53.89; that this means one core is our conclusion. The new calls: `exec.doc/SetTaskAffinity`, `GetSystemInfo` and `AddTask`; which kernel has them was checked on the running systems.
[^pitfalls]: `exec.doc/RemTask`; for `Forbid()` in pitfall 3 `exec.doc/Forbid`.
