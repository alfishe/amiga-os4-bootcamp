[← Home](../README.md) · [DOS](README.md)

# Processes — Children, Death Messages, Launching Programs

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE; measured with dos.library 53.158 on the emulated AmigaOne X5000. Functions of V54 are marked

## Overview

A program starts a helper with `CreateNewProcTags()` and later returns from `main()`. If the helper still runs, it now executes code from memory that the parent has given back. On the test system such a parent froze the whole guest `[Live]`. There is no segmentation fault that ends just the helper: all processes share one address space, and a "child" on AmigaOS is in fact a thread with DOS on top.

So the central question about processes is not how to start one but how to know that it has ended. In 3.x every program invented its own handshake: a message as the last act of the child, `Forbid()` before it, and hope. If the child crashed, the message never came. OS 4 moves this into dos.library: DOS itself sends a **death message** with the return code, whatever happened to the child.

This article covers the two ways to start code, your own function as a child and a foreign program through a shell, and how to end both in order.

## Task, Process, Shell Process

| | Task | Process | Shell process |
|---|---|---|---|
| Made by | `CreateTaskTags()` | `CreateNewProcTags()` | `SystemTags()` |
| Structure | `struct Task` | `struct Process`, begins with the task | the same, plus CLI structure |
| May call DOS | no, with few exceptions | yes | yes |
| Current directory, streams, variables | no | yes | yes |
| Has a process number (PID) | no | yes | yes |
| Runs | a function | a function or a segment list | a command line |
| Use for | small drivers without DOS | own threads | other programs |

A process must never be removed with `DeleteTask()`: its locks and files would stay open forever `[AutoDoc: dos.doc/CreateNewProc]`. It ends by returning from its start function. Scheduling is described in [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md).

All ways lead to the same code inside DOS `[AutoDoc: dos.doc/RunCommand]`:

```mermaid
flowchart TD
    S["SystemTags(): command line"] --> C["CreateNewProcTags()"]
    O["old: Execute(), CreateProc()"] --> C
    C --> E["new process: enters the<br/>process list, NP_EntryCode"]
    E --> I["Internal_RunCommand():<br/>allocate the user stack"]
    R["RunCommand(): same process"] --> I
    I --> F["start function(args, length, SysBase)"]
    F -->|"RunCommand()"| B["return code to the caller,<br/>the process goes on"]
    F -->|"new process"| X["NP_ExitCode, then NP_FinalCode"]
    X --> Q["leaves the process list"]
    Q --> K["DOS cleanup: streams, locks, variables"]
    K --> W["wait until no child made<br/>with NP_Child is left"]
    W --> U["unload the code"]
    U --> D["death message, then death signal"]
```

`RunCommand()` shares only the middle part: it returns to its caller, and nothing of the process is cleaned up. The order of the steps after `NP_FinalCode` was read in dos.library 54.112 `[RE]`; [Inside dos.library](dos_internals.md#the-order-of-the-cleanup) has the complete list. Two points of it matter in this article. The process is missing in the process list before its streams are closed. And the wait for the children comes so late that `NP_Child` alone is not enough; see [below](#what-np_child-does-and-does-not-do).

## What a New Process Gets

`CreateNewProcTags()` needs only `NP_Start`. The defaults are copies from the parent. Measured in a child without further tags `[Live]`:

| Property | Default | Tag to change it |
|---|---|---|
| Input, output | newly opened `NIL:` | `NP_Input`, `NP_Output` |
| Error stream | `ZERO` | `NP_Error`, `NP_CloseError` |
| Current directory | copy of the parent's | `NP_CurrentDir` |
| Local variables | copied | `NP_CopyVars`, `NP_LocalVars` |
| CLI structure | none | `NP_Cli` |
| Arguments | pointer is `NULL`, length −1 | `NP_Arguments` |
| Priority | that of the parent | `NP_Priority` |
| Stack | that of the parent, at least the DOS minimum | `NP_StackSize` |

The stack deserves attention, because both directions surprise `[Live]`:

| `NP_StackSize` | Parent has | Child got |
|---|---|---|
| 4096 | 8388600 | 65528 |
| 200000 | 8388600 | 200696 |
| not given | 8388600 | **8388600** |

Small values are raised to the minimum from the DOS preferences, 65536 on this system. Without the tag, each thread takes over the parent's size. A program that was started from a shell with a big stack thus asks for 8 MiB per thread. Whether that costs physical memory at once was not measured. State the size.

Parameters for your child do not go through a global variable. `NP_EntryData` stores a value that the child reads with `GetEntryData()`; `NP_UserData` puts one into `tc_UserData`.

### Start Is Not Immediate

`CreateNewProcTags()` returned after 1.2 to 2.2 ms, and in all runs the child's function had not begun yet. It started 0.5 to 2.5 ms after the return, also with a higher priority than the parent `[Live, emulated]`. The autodoc warns of the opposite case: the child may already be gone when the function returns. So neither "it runs now" nor "it still runs" may be assumed, and the returned pointer is only safe to use while you hold something that keeps the child alive.

On success `IoErr()` returns the process ID, from 51.94 on. It is never 0, and no two running processes have the same.

## How a Process Ends

Order of events for a child with all hooks `[Live]`:

```text
1 EntryCode           on a temporary stack
2 start function      on the user stack; returns 5 with SetIoErr(205)
3 ExitCode  rc=5
4 FinalCode rc=5, IoErr() = 205
  death message       dm_ReturnCode 5, dm_Result2 205
  death signal        SIGF_CHILD
```

`NP_FinalCode` belongs to the parent and is restored if the child changes it. `NP_ExitCode` may be overwritten by foreign code. The message arrived 1.6 to 2.9 ms after the child's function had returned, once after 19 ms `[Live, emulated]`.

The tools for the parent, compared:

| Method | Since | Survives a crash of the child | Delivers the result |
|---|---|---|---|
| Death message, `NP_NotifyOnDeathMessage` | 51.55 | yes | yes |
| Death signal, `NP_NotifyOnDeathSigTask` | 51.55 | yes | no; two deaths can merge into one signal |
| Semaphore, taken in `NP_EntryCode`, released in `NP_FinalCode` | 51.77 | yes | no |
| `ProcessScan()` with `NotifyProcListChange()` | 51.81 | yes | no |
| `WaitForChildExit()` | 54.107; **a stub in 53.158**, unreliable in 54.112, see below | yes | no |
| Own message or signal from the child | always | **no** | yes |

`[AutoDoc: dos.doc/CreateNewProc]`. "Survives" holds if the crash handler removes the process. If the user leaves the crash window open or freezes the process, the parent waits.

**`WaitForChildExit()` has a gap in 54.112.** Called directly after `CreateNewProcTags()`, it returned `FALSE` with `IoErr()` 205 at once, before the child had begun to run (11 of 11, also with a child of higher priority) `[Live]`. The reason: a new process enters the list that the function searches only when it runs for the first time, see [Inside dos.library](dos_internals.md). Called after the child had sent a signal, it waited correctly. In 54.136 both cases waited (11 of 11 and 2 of 2) `[Live]`. The call returned 0.1 to 0.65 s after the last statement of the child `[Live, emulated]`. Before 54.120 there is also a documented race, and it is easy to hit: in 54.112 a child that ends within 0.2 s after the call is missed, and the parent waits until some other process starts or ends `[AutoDoc: dos.doc/WaitForChildExit]` `[Live]`; see [Inside dos.library](dos_internals.md#waitforchildexit-and-checkforchildexit). A death message has none of these problems.

The death message is the right default. It has one more advantage: it can be the first member of your own structure, and then it brings back the job data as well.

### What NP_Child Does and Does Not Do

`NP_Child, TRUE` has two effects:

1. A parent that terminates is held back by DOS until its children are gone, from 51.71 on. The code stays in memory.
2. With newlib the child uses the parent's C library context: `printf()`, `malloc()` and the open streams.

It does **not** hold back the parent's own cleanup. The C library closes files and libraries, frees `malloc()` memory and drops interfaces when `main()` returns. A child that then calls `IDOS->Write()` uses a dropped interface. The wait of DOS begins only after that:

```mermaid
sequenceDiagram
    participant C as Child
    participant M as main() of the parent
    participant L as its C library
    participant D as dos.library in the parent
    Note over C: still working
    M->>L: return
    L->>L: close files, free malloc() memory
    L->>L: drop interfaces
    C-xL: IDOS->Write() through a dropped interface
    Note over C,L: failure: nothing protects the child here
    L->>D: end of the process
    D->>D: close streams, free variables
    Note over D: only now: wait until<br/>no child is left
    C-->>D: child has ended
    D->>D: unload the code
```

The tag is a safety net for the code only. Always wait before leaving `main()`.

## Complete Example: A Worker Pool

Three children share a calculation. Each has its own job structure, whose first member is the death message. Interfaces come from `-lauto`.

```c
#include <dos/dos.h>
#include <dos/dostags.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <stdio.h>
#include <string.h>

#define WORKERS 3

struct Job {                        /* one per worker, owned by the parent */
    struct DeathMessage death;      /* first, so the message is the job */
    volatile BOOL stop;             /* parent to worker */
    uint32 from, to;                /* input */
    uint32 primes;                  /* output */
};

static int32 worker(STRPTR args, int32 length, struct ExecBase *sysbase)
{
    struct Job *job = (struct Job *)IDOS->GetEntryData();

    for (uint32 n = job->from; n < job->to; n++) {
        uint32 d;
        if (job->stop) {
            IDOS->SetIoErr(ERROR_BREAK);
            return RETURN_WARN;     /* result and IoErr go to the parent */
        }
        for (d = 2; d * d <= n; d++)
            if (n % d == 0)
                break;
        if (n >= 2 && d * d > n)
            job->primes++;
    }
    return RETURN_OK;               /* never exit() */
}

int main(void)
{
    struct Job jobs[WORKERS];
    uint32 running = 0, total = 0;
    int    rc = RETURN_OK;
    struct MsgPort *port = IExec->AllocSysObject(ASOT_PORT, NULL);

    if (port == NULL)
        return RETURN_FAIL;
    memset(jobs, 0, sizeof(jobs));

    for (uint32 i = 0; i < WORKERS; i++) {
        struct Job *job = &jobs[i];
        job->from = i * 10000;
        job->to   = job->from + 10000;
        job->death.dm_Msg.mn_ReplyPort = port;
        job->death.dm_Msg.mn_Length    = sizeof(struct DeathMessage);
        struct Process *proc = IDOS->CreateNewProcTags(
            NP_Start,                worker,
            NP_Name,                 "pool worker",
            NP_Child,                TRUE,
            NP_EntryData,            job,
            NP_Priority,             -1,
            NP_StackSize,            65536,
            NP_NotifyOnDeathMessage, &job->death,
            TAG_DONE);
        if (proc != NULL) {
            printf("started worker %lu, process %ld\n", i, IDOS->IoErr());
            running++;
        } else {
            IDOS->PrintFault(IDOS->IoErr(), "worker");
            rc = RETURN_ERROR;
        }
    }

    while (running > 0) {           /* no way out before all have ended */
        uint32 got = IExec->Wait((1UL << port->mp_SigBit) | SIGBREAKF_CTRL_C);
        struct Job *job;

        while ((job = (struct Job *)IExec->GetMsg(port)) != NULL) {
            running--;
            total += job->primes;
            printf("%lu..%lu: %lu primes, result %ld, error %ld\n", job->from,
                   job->to, job->primes, job->death.dm_ReturnCode,
                   job->death.dm_Result2);
            if (job->death.dm_ReturnCode != RETURN_OK)
                rc = RETURN_WARN;
        }
        if (got & SIGBREAKF_CTRL_C)
            for (uint32 i = 0; i < WORKERS; i++)
                jobs[i].stop = TRUE;
    }
    IExec->FreeSysObject(ASOT_PORT, port);
    printf("%lu primes in total\n", total);
    return rc;
}
```

Output `[Live]`:

```text
started worker 0, process 381
started worker 1, process 382
started worker 2, process 383
0..10000: 1229 primes, result 0, error 0
10000..20000: 1033 primes, result 0, error 0
20000..30000: 983 primes, result 0, error 0
3245 primes in total
```

In another run the third worker finished before the second. With larger ranges and Ctrl-C after 0.4 s each worker returned 5 with error 304, `ERROR_BREAK`, and the parent ended after all three `[Live]`.

Points to copy:

- **The loop counts, it does not break.** Ctrl-C asks the workers to stop; the loop continues until every message has arrived.
- **`jobs` lives on the parent's stack.** This is allowed only because `main()` cannot return earlier.
- **No signal through a process pointer.** Between the last `GetMsg()` and a `Signal()` the child could vanish. A flag in the job avoids the question. If the child sleeps in `Wait()`, send the signal by process ID, as shown below.
- **The workers have a lower priority**, so that calculation does not block the desktop.
- AmigaOS 4.1 uses one CPU core, see [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md). A pool makes a program responsive, not faster.

## Starting Other Programs

Do not load a foreign program with `LoadSeg()` and start it with `CreateNewProcTags()`. Programs expect either a CLI structure or a Workbench startup message; the function provides neither, and startup code without a CLI waits for a message forever. Choose:

| Task | Way |
|---|---|
| command line, with redirection and scripts | `SystemTags()` |
| as if its icon had been double-clicked | `OpenWorkbenchObject()` of workbench.library |
| with a Workbench message under your control | `WBStartup` message, by hand |
| loaded segment list, in your own process | `RunCommand()` |
| own function | `CreateNewProcTags()` |

`OpenWorkbenchObject()` can return success although the program could not be launched `[AutoDoc: workbench.doc/OpenWorkbenchObjectA]`.

### System(): Synchronous and Asynchronous

| | Synchronous | `SYS_Asynch, TRUE` |
|---|---|---|
| Returns | after the command | after the shell has started |
| Result | return code of the command | 0 |
| Not startable | −1 | −1 |
| `IoErr()` on success | not useful | PID, from 51.77 |
| Streams you pass | stay open, you close them | **closed** by DOS, input and output; an error stream from `SYS_Error` only with `SYS_CloseError, TRUE` `[AutoDoc: dos.doc/System]` |
| Streams you do not pass | the parent's are used | the parent's are used **and closed** |

Results from the test system, synchronous `[Live]`:

| Command | Return value | `IoErr()` |
|---|---|---|
| `C:Version >NIL:` | 0 | 0 |
| `NoSuchCommand` | 10 | 205 |
| `Delete >NIL: RAM:nix` | 5 | 0 |
| `Quit 7` | 7 | 0 |

So a missing command is *not* −1. The value −1 means that no shell could be started. An asynchronous call with the missing command returned 0 and a valid PID; the error went only to the shell's output. If the result of a background command matters, call `SystemTags()` synchronously in a child of your own.

A second trap: with −1, all file handles that you passed still belong to you. With 0 in asynchronous mode they no longer do.

### Example: Background Command with Time Limit

The program starts a command, waits one second and then sends Ctrl-C. It uses only the PID, never a `struct Process *`. The interfaces come from `-lauto`.

```c
#include <dos/dos.h>
#include <dos/dosextens.h>
#include <dos/dostags.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <utility/hooks.h>
#include <stdio.h>

/* Runs once per process, under the lock of the process list. */
static int32 signal_pid(struct Hook *hook, APTR pid, struct Process *proc)
{
    if (proc->pr_ProcessID != (uint32)pid)
        return FALSE;                       /* continue */
    IExec->Signal(&proc->pr_Task, (uint32)hook->h_Data);
    return TRUE;                            /* found, stop */
}

/* mask 0 only asks whether the process exists. */
static BOOL signal_process(uint32 pid, uint32 mask)
{
    struct Hook hook = { .h_Entry = (HOOKFUNC)signal_pid, .h_Data = (APTR)mask };
    return IDOS->ProcessScan(&hook, (APTR)pid, 0) != 0;
}

int main(int argc, char **argv)
{
    CONST_STRPTR command = argc > 1 ? argv[1] : "Wait 10";
    int32 limit = 50;                       /* ticks, 1/50 s */

    int32 result = IDOS->SystemTags(command,
        SYS_Asynch, TRUE,
        SYS_Input,  ZERO,                   /* NIL:, from 53.65 on */
        SYS_Output, ZERO,
        TAG_DONE);
    uint32 pid = IDOS->IoErr();             /* PID, or the error for -1 */

    if (result == -1) {
        IDOS->PrintFault(pid, command);
        return RETURN_ERROR;
    }
    printf("process %lu\n", pid);
    while (signal_process(pid, 0) && limit-- > 0)
        IDOS->Delay(1);
    if (signal_process(pid, SIGBREAKF_CTRL_C)) {
        printf("still running, sent Ctrl-C\n");
        while (signal_process(pid, 0))      /* a program may ignore Ctrl-C */
            IDOS->Delay(1);
    }
    printf("ended\n");
    return RETURN_OK;
}
```

Run with the default argument `[Live]`:

```text
process 407
still running, sent Ctrl-C
ended
```

`ProcessScan()` holds a shared lock on the process list. No process can appear or vanish while the hook runs, so the pointer is safe there, and only there. The hook must not start a process or wait for one: that is a deadlock.

Two limits. Before 54.121 a process that was just created may not be in the list yet `[AutoDoc: dos.doc/ProcessScan]`; for a shell started with `SystemTags()` it was found at once `[Live]`. And polling with `Delay()` is simple, not elegant: `NotifyProcListChange()` sends a signal for each change.

## When to Use What

| Situation | Use |
|---|---|
| long calculation beside a GUI | child process with death message |
| waiting for several devices or files | one process with several signals, no threads |
| very many small jobs | a fixed pool and a message port; creation costs about 2 ms `[Live, emulated]` |
| helper that outlives the program | separate program through `SystemTags()`; not `NP_Child` |
| no DOS needed at all | task |

## Pitfalls

### 1. Leaving main() Early

```c fragment
/* WRONG: excerpt */
if (!OpenWindow())
    return RETURN_FAIL;       /* the worker started above still runs */
```

**Why it fails**: the normal path waits for the child, the error path does not. The machine can freeze.

**Right**: one exit point that stops and awaits all children, or start the children last.

### 2. exit() in a Child

**Wrong**: `exit(0)` in the start function, also hidden in an `assert()` or in a library's error handler.

**Why it fails**: `exit()` runs the parent's cleanup, while the parent still works.

**Right**: `return`.

### 3. An Own Handshake Under Forbid()

```c fragment
/* WRONG: excerpt, the 3.x pattern at the end of a child */
IExec->Forbid();
IExec->ReplyMsg(&startup->msg);
return 0;
```

**Why it fails**: the DOS cleanup after `return` calls `UnLock()` and `Close()`. They can wait, and `Wait()` breaks the `Forbid()`. The parent runs and unloads the code `[AutoDoc: dos.doc/CreateNewProc]`.

**Right**: the death message.

### 4. Asynchronous System() Without Streams

```c fragment
/* WRONG: excerpt. DOS closes the Input() and Output() of this process */
IDOS->SystemTags("Copy a b", SYS_Asynch, TRUE, TAG_DONE);

/* RIGHT */
IDOS->SystemTags("Copy a b", SYS_Asynch, TRUE,
                 SYS_Input, ZERO, SYS_Output, ZERO, TAG_DONE);
```

The same handle for input and output is wrong as well: it is closed twice.

### 5. Arguments Without Input

**Wrong**: `NP_Input, ZERO` together with `NP_Arguments`.

**Why it fails**: DOS puts the argument string into the buffer of the input handle, for `ReadArgs()`. There is none.

**Right**: leave `NP_Input` out. A `NIL:` handle is opened.

### 6. Return Values Outside the Convention

**Wrong**: return −1 for "error", as many C programs do.

**Why it fails**: −1 is reserved for "could not be started". `RunCommand()` changes it to `RETURN_FAIL` (20) `[AutoDoc: dos.doc/RunCommand]`. In a child made with `CreateNewProcTags()` the death message still contained −1 `[Live]`.

**Right**: `RETURN_OK`, `RETURN_WARN`, `RETURN_ERROR`, `RETURN_FAIL`, and the reason through `SetIoErr()`.

## Compared with 3.x and Linux

**Against 3.x**: all functions exist, and `CreateNewProc()` accepts its old tags. New are the child relation, death notification, PID, entry and final code, and variables by tag. `CreateProc()` is only a stub that creates a bare process. `Exit()` is not available to native code. `NP_Entry` is now an alias of `NP_Start`.

**Against Linux**:

| Linux | AmigaOS 4 |
|---|---|
| `fork()` | does not exist |
| `pthread_create()`, `pthread_join()` | `CreateNewProcTags()`, death message |
| `waitpid()` | death message; there are no zombies, a result that nobody asked for is lost |
| `posix_spawn()`, `system()` | `SystemTags()` |
| `kill(pid, SIGINT)` | Ctrl-C signal through `ProcessScan()`; the program must check for it |
| `kill(pid, SIGKILL)` | no safe equivalent |
| own address space | shared; a child can damage everything |

## What Is Not Known

- Whether an inherited 8 MiB stack takes physical memory at creation.
- Behavior of `WaitForChildExit()` with a child that crashes.
- Creation cost on real hardware.

## References

- SDK 54.25: `dos/dostags.h`, `dos/dosextens.h`, `dos/dos.h` (`struct DeathMessage`), `dos/startup.h`, `workbench/startup.h`
- AutoDocs: `dos.doc` (`CreateNewProc`, `System`, `RunCommand`, `ProcessScan`, `NotifyProcListChange`, `WaitForChildExit`), `dos.obsolete.doc`, `workbench.doc/OpenWorkbenchObjectA`
- Guest runs: defaults, order of events, results, both examples `[Live]`

## See Also

- [dos.library Overview](dos_overview.md)
- [Shell and Scripts](shell_and_scripts.md)
- [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md)
- [ELF Executables](../04_executables/elf_executables.md)
