[← Home](../README.md) · [DOS](README.md)

# Processes — Children, Death Messages, Worker Pools

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; described for dos.library 53.158. Functions of V54 are marked

## Overview

A *process* is the unit in which AmigaOS runs a program. It is a [task](../03_exec/tasks_and_scheduling.md), the thing that exec gives processor time to, plus everything that dos.library needs: a current directory, input and output streams, variables and an error code. A shell command, a Workbench program and a background helper of your own are all processes.

You create one for two reasons. Either a part of your program shall work beside the rest, a long calculation behind a window for example, and then you call `CreateNewProcTags()` with a function of your own. Or you want to run another program, and then you call `SystemTags()` with a command line; that half has a page of its own, [Starting Programs](starting_programs.md).

All processes share one address space. A "child" on AmigaOS is therefore not like a child process on Linux, but like a thread with DOS on top. That makes sharing data easy, and it makes the end dangerous: if a program returns from `main()` while its helper still runs, the helper executes code from memory that the parent has given back. In a test the whole system froze.[^freeze] No segmentation fault ends just the helper.

Starting a process is easy, then. Knowing that it has ended is the hard part. In 3.x every program invented its own handshake: a message as the last act of the child, `Forbid()` before it, and hope. If the child crashed, the message never came. OS 4 moves this into dos.library. DOS itself sends a **death message** with the return code, whatever happened to the child.

You should know signals and message ports ([Messages and Signals](../03_exec/messages_and_signals.md)) and the basics of DOS ([dos.library Overview](dos_overview.md)). What the library does inside is the subject of [Inside dos.library](dos_internals.md).

---

## Basic Use

```c fragment
/* Excerpt: port is a message port of this program, worker() a function in it */
struct DeathMessage death = { 0 };
death.dm_Msg.mn_ReplyPort = port;
death.dm_Msg.mn_Length    = sizeof(death);

if (IDOS->CreateNewProcTags(
        NP_Start,                worker,     /* runs in the new process */
        NP_Name,                 "my worker",
        NP_Child,                TRUE,       /* belongs to this process */
        NP_StackSize,            65536,
        NP_NotifyOnDeathMessage, &death,     /* DOS sends it at the end */
        TAG_DONE) != NULL) {
    /* ... do something else ... */
    IExec->WaitPort(port);                   /* the worker has ended */
    IExec->GetMsg(port);
}
```

The child ends by returning from its function. The death message then arrives at the port, with the return value in `dm_ReturnCode`. Until it is there, the parent must not leave `main()`. A [complete program](#complete-example-a-worker-pool) with several workers follows below. For one helper that stays alive and takes its jobs as messages on a port of its own, with a start handshake and the death message at the end, see [A Worker Process](../03_exec/worker_process.md).

### Which Call for Which Purpose?

Choose by what the new process should see:

| Task | Way |
|---|---|
| command line, with redirection and scripts | `SystemTags()`, see [Starting Programs](starting_programs.md) |
| as if its icon had been double-clicked | `OpenWorkbenchObject()` of workbench.library |
| with a Workbench message under your control | `WBStartup` message, by hand: create the process and send it the message that Workbench would send. Rarely needed; the message is described in [Workbench Start](../08_gui/workbench_startup.md) |
| loaded segment list, in your own process | `RunCommand()` |
| own function, with DOS | `CreateNewProcTags()` |
| own function without DOS | `CreateTaskTags()` of exec, see [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md) |

---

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

Never remove a process with `DeleteTask()`, or its locks and files stay open forever. It ends by returning from its start function. [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md) describes how it gets the processor in between.

---

## What a New Process Gets

`CreateNewProcTags()` needs only `NP_Start`. Most of the rest is copied from the parent:[^defaults]

| Property | Default | Tag to change it |
|---|---|---|
| Input, output | newly opened `NIL:` | `NP_Input`, `NP_Output` |
| Error stream | `ZERO` | `NP_Error`, `NP_CloseError` |
| Current directory | copy of the parent's | `NP_CurrentDir` |
| Program directory (`PROGDIR:`) | copy of the parent's | `NP_ProgramDir` |
| Local variables | copied | `NP_CopyVars`, `NP_LocalVars` |
| CLI structure | none | `NP_Cli` |
| Arguments | pointer is `NULL`, length −1 | `NP_Arguments` |
| Priority | that of the parent | `NP_Priority` |
| Stack | that of the parent, at least the DOS minimum | `NP_StackSize` |

The stack deserves attention, because both directions surprise:

| `NP_StackSize` | Parent has | Child got |
|---|---|---|
| 4096 | 8388600 | 65528 |
| 200000 | 8388600 | 200696 |
| not given | 8388600 | **8388600** |

Small values are raised to the minimum from the DOS preferences, here 65536. Without the tag, each thread takes over the parent's size, so a program that was started from a shell with a big stack asks for 8 MiB per thread. State the size.

The start function has the form `int32 start(STRPTR args, int32 length, struct ExecBase *sysbase)`, the same as the entry point of a program: the argument string from `NP_Arguments`, its length, and the base of exec. A function that reads none of them is sometimes declared as `int32 start(void)`; that works, but the full form is the documented one. `NP_Entry` is the older name of `NP_Start`.[^startfn]

Parameters for your child do not go through a global variable. `NP_EntryData` stores a value that the child reads with `GetEntryData()`; `NP_UserData` puts one into `tc_UserData`.

### Start Is Not Immediate

In the emulator, `CreateNewProcTags()` returned after 1.2 to 2.2 ms, and in all runs the child's function had not begun yet. It started 0.5 to 2.5 ms later, even with a higher priority than the parent.[^start] The autodoc warns of the opposite case: the child may already be gone when the function returns. So assume neither "it runs now" nor "it still runs", and use the returned pointer only while you hold something that keeps the child alive.

On success `IoErr()` returns the process ID, from 51.94 on. It is never 0, and no two running processes have the same.

---

## From the Call to the Cleanup

Whichever way you start something, you arrive at the same code inside DOS:[^flow]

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

`RunCommand()` shares only the middle part: it returns to its caller, and nothing of the process is cleaned up. The last steps hold two surprises. The process is missing in the process list before its streams are closed. And the wait for the children comes so late that `NP_Child` alone does not protect you, as shown [below](#what-np_child-does-and-does-not-do). [Inside dos.library](dos_internals.md#the-order-of-the-cleanup) has the complete list of steps.

---

## How a Process Ends

Three optional tags name functions of the parent's program that DOS calls **in the child process**, around the start function: `NP_EntryCode` before it, `NP_ExitCode` and `NP_FinalCode` after it, both with the return code. They exist so that a parent can prepare and clean up for a child whose code it did not write.[^codes] A child with all three set goes through these stations:

```text
1 EntryCode           on a temporary stack
2 start function      on the user stack; returns 5 with SetIoErr(205)
3 ExitCode  rc=5
4 FinalCode rc=5, IoErr() = 205
  death message       dm_ReturnCode 5, dm_Result2 205
  death signal        SIGF_CHILD
```

`NP_FinalCode` belongs to the parent and is restored if the child changes it; `NP_ExitCode` may be overwritten by foreign code. In the emulator the message arrived 1.6 to 2.9 ms after the child's function had returned, once after 19 ms.

The same stations with the parent beside them, for a child started with `NP_NotifyOnDeathMessage`:

```mermaid
sequenceDiagram
    participant P as Parent
    participant D as dos.library
    participant C as Child
    P->>D: CreateNewProcTags()
    D-->>P: process pointer, IoErr() is the process ID
    Note over P: goes on, the function of the child has not begun yet
    D->>C: NP_EntryCode, on a temporary stack
    activate C
    C->>C: start function, on the user stack
    C->>C: returns 5 after SetIoErr(205)
    C->>D: NP_ExitCode, then NP_FinalCode, both see 5
    deactivate C
    D->>D: cleanup: process list, streams, variables, code
    D--)P: death message, dm_ReturnCode 5 and dm_Result2 205
    D--)P: death signal SIGF_CHILD
    P->>P: GetMsg(): the child is gone
```

*The parent learns nothing between the second arrow and the death message. Whatever it wants to know earlier, the child must send itself.*

### Six Ways to Learn of the End

The parent has six ways to learn of the end, and they differ in what happens when the child crashes:[^ways]

| Method | Since | Survives a crash of the child | Delivers the result |
|---|---|---|---|
| Death message, `NP_NotifyOnDeathMessage` | 51.55 | yes | yes |
| Death signal, `NP_NotifyOnDeathSigTask` | 51.55 | yes | no; two deaths can merge into one signal |
| Semaphore, taken in `NP_EntryCode`, released in `NP_FinalCode` | 51.77 | yes | no |
| `ProcessScan()` with `NotifyProcListChange()` | 51.81 | yes | no |
| `WaitForChildExit()` | 54.107; **a stub in 53.158**, unreliable in 54.112 | yes | no |
| Own message or signal from the child | always | **no** | yes |

"Survives" holds if the crash handler removes the process. If the user leaves the crash window open or freezes the process, the parent waits.

The death message is the right default. It can also be the first member of your own structure, and then it brings back the job data as well.

`WaitForChildExit()` sounds like the simpler choice, but Update 2 (54.112) breaks it in two ways. Called directly after `CreateNewProcTags()`, it returns `FALSE` with `IoErr()` 205 at once, because a new process enters the list that the function searches only when it runs for the first time. And a child that ends within 0.2 s after the call is missed; the parent then waits until some other process starts or ends. The second fault is documented as a race before 54.120, and it is easy to hit. In 54.136 the call waited correctly also directly after the start.[^wfce] [Inside dos.library](dos_internals.md#waitforchildexit-and-checkforchildexit) tells the whole story.

### What NP_Child Does and Does Not Do

`NP_Child, TRUE` has two effects. A parent that terminates is held back by DOS until its children are gone, from 51.71 on, so the code stays in memory. And with newlib the child uses the parent's C library context: `printf()`, `malloc()` and the open streams. Two processes that called `malloc()` and `free()` at the same time showed no error with newlib and clib4, but `errno` is one variable for all of them, and no document promises thread safety; [C Runtimes](../12_toolchain/c_runtimes.md#threads) has the table.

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

---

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

The output of one run:[^pool]

```text
started worker 0, process 381
started worker 1, process 382
started worker 2, process 383
0..10000: 1229 primes, result 0, error 0
10000..20000: 1033 primes, result 0, error 0
20000..30000: 983 primes, result 0, error 0
3245 primes in total
```

In another run the third worker finished before the second. With larger ranges and Ctrl-C after 0.4 s each worker returned 5 with error 304, `ERROR_BREAK`, and the parent ended after all three.

The loop in `main()` counts, it does not break. Ctrl-C only asks the workers to stop, and the loop continues until every message has arrived. This is also what makes it legal to keep `jobs` on the parent's stack: `main()` cannot return earlier.

The workers are stopped by a flag in the job, not by a signal through a process pointer, because the child could vanish between the last `GetMsg()` and a `Signal()`. If your child sleeps in `Wait()`, send the signal by process ID, as the example in [Starting Programs](starting_programs.md#step-4-stop-a-background-command) does.

Their lower priority keeps the calculation from blocking the desktop. Do not expect the pool to be faster than one process, though. AmigaOS 4.1 uses one CPU core, see [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md); a pool makes a program responsive.

---

## Starting Other Programs

Another program is started with a command line, not with a function: `IDOS->SystemTags("Copy a b", TAG_DONE)` runs the command in a new shell process and returns its code. [Starting Programs](starting_programs.md) is the guide for it: the plain call and its three results, the synchronous and the background mode with the ownership of the streams, capturing the output of a command, stopping a background command by its process ID, and `ReadArgs()` for the arguments of your own program.

Two rules belong here, because they concern `CreateNewProcTags()`:

- Do not load a foreign program with `LoadSeg()` and start it with `CreateNewProcTags()`. A program is started in one of two ways. A Shell gives it a line of text and a *CLI structure*, the record that describes the shell process. Workbench gives it a startup message with locks and names instead ([Workbench Start](../08_gui/workbench_startup.md)). Startup code that finds no CLI structure waits for that message, and `CreateNewProcTags()` provides neither: the program waits forever. [Program Start](../04_executables/program_start.md) follows both ways station by station.
- `OpenWorkbenchObject()` can return success although the program could not be launched.[^owo]

---

## When to Use a Process, and When Not

| Situation | Use |
|---|---|
| long calculation beside a GUI | child process with death message |
| waiting for several devices or files | one process with several signals, no threads |
| very many small jobs | a fixed pool and a message port; creation costs about 2 ms in the emulator |
| helper that outlives the program | separate program through `SystemTags()`, see [Starting Programs](starting_programs.md); not `NP_Child` |
| no DOS needed at all | task |
| one large copy beside a user interface | child process, or `AsyncIOTags()` from Update 2 on, see [Inside dos.library](dos_internals.md#asynchronous-io) |

A second process does not make a calculation faster, since AmigaOS 4.1 uses one CPU core. It helps when something must wait or calculate while the program still answers its user.

---

## Best Practices

1. Give every child a death message, and count the messages before you leave `main()`.
2. Set `NP_Child, TRUE` as a safety net, not as a replacement for waiting.
3. State `NP_StackSize`; the default is the size of the parent's stack.
4. Pass data with `NP_EntryData`, not through a global variable.
5. Return from the start function; never call `exit()`, `DeleteTask()` or `RemTask()` for a process.
6. Use the return codes `RETURN_OK` to `RETURN_FAIL`, and `SetIoErr()` for the reason.
7. Refer to a foreign process by its PID, and touch its structure only inside a `ProcessScan()` hook.
8. Let long work check a stop flag or Ctrl-C.

---

## Pitfalls

### 1. The Early Exit: Leaving `main()` While a Child Runs

```c fragment
/* WRONG: excerpt */
if (!OpenWindow())
    return RETURN_FAIL;       /* the worker started above still runs */
```

**Why it fails**: the normal path waits for the child, the error path does not. The machine can freeze.

```c fragment
/* RIGHT: excerpt. One exit point that stops and awaits all children */
if (!OpenWindow()) {
    rc = RETURN_FAIL;
    job.stop = TRUE;
}
/* ... */
while (running > 0) {
    IExec->WaitPort(port);
    while (IExec->GetMsg(port) != NULL)
        running--;
}
return rc;
```

Or start the children last, when nothing else can fail.

### 2. The Borrowed Cleanup: `exit()` in a Child

```c fragment
/* WRONG: excerpt, in the start function of a child */
if (error)
    exit(RETURN_ERROR);

/* RIGHT */
if (error)
    return RETURN_ERROR;
```

**Why it fails**: `exit()` runs the parent's cleanup, while the parent still works. It can also hide in an `assert()` or in a library's error handler.

### 3. The Home-Made Goodbye: an Own Handshake Under `Forbid()`

```c fragment
/* WRONG: excerpt, the 3.x pattern at the end of a child */
IExec->Forbid();
IExec->ReplyMsg(&startup->msg);
return 0;
```

**Why it fails**: the DOS cleanup after `return` calls `UnLock()` and `Close()`. They can wait, and `Wait()` breaks the `Forbid()`. The parent runs and unloads the code.[^forbid]

**Right**: `NP_NotifyOnDeathMessage`, as under [Basic Use](#basic-use). DOS sends it after the cleanup.

### 4. The Homeless Arguments: `NP_Arguments` Without Input

```c fragment
/* WRONG: excerpt */
IDOS->CreateNewProcTags(NP_Start, worker, NP_Input, ZERO,
                        NP_Arguments, "FILE=x\n", TAG_DONE);

/* RIGHT: without NP_Input, a NIL: handle is opened */
IDOS->CreateNewProcTags(NP_Start, worker,
                        NP_Arguments, "FILE=x\n", TAG_DONE);
```

**Why it fails**: DOS puts the argument string into the buffer of the input handle, where [`ReadArgs()`](starting_programs.md#reading-your-own-arguments-readargs) looks for it. There is none.

### 5. The Reserved −1: Return Values Outside the Convention

```c fragment
/* WRONG: excerpt, as in many C programs */
return -1;

/* RIGHT */
IDOS->SetIoErr(ERROR_NO_FREE_STORE);
return RETURN_ERROR;
```

**Why it fails**: −1 is reserved for "could not be started". `RunCommand()` changes it to `RETURN_FAIL` (20). The death message of a child made with `CreateNewProcTags()` still contains the −1.[^minusone] Use `RETURN_OK`, `RETURN_WARN`, `RETURN_ERROR` and `RETURN_FAIL`.

---

## Compared With Other Systems

All functions of 3.x exist, and `CreateNewProc()` accepts its old tags; `NP_Entry` is now an alias of `NP_Start`. New are the child relation, death notification, the PID, entry and final code, and variables by tag. Two old friends have lost their use: `CreateProc()` is only a stub that creates a bare process, and `Exit()` is not available to native code.

| Linux and POSIX | AmigaOS 3.x | AmigaOS 4 | Where the comparison ends[^others] |
|---|---|---|---|
| `fork()` | does not exist | does not exist | |
| `pthread_create()`, `pthread_join()` | `CreateNewProc()`, own handshake | `CreateNewProcTags()`, death message | the child is a full process with its own directory and streams |
| `waitpid()` | none | death message | there are no zombies, a result that nobody asked for is lost |
| `posix_spawn()`, `system()` | `SystemTagList()` | `SystemTags()` | the program runs in the same address space |
| `kill(pid, SIGINT)` | `Signal()` with a task pointer | Ctrl-C signal through `ProcessScan()` | the program must check for it |
| `kill(pid, SIGKILL)` | `RemTask()`, very dangerous for another task | no safe equivalent | |
| own address space | shared | shared | a child can damage everything |

---

## FAQ

**Is there a difference between a thread and a process?** Only in what you start. Your own function in a new process is what other systems call a thread; it shares memory, but has its own current directory and streams.

**Can I kill a process that hangs?** Not safely. Its locks, files and memory would stay behind, and a semaphore it holds stays taken. Send Ctrl-C and let the program end itself.

**How do I get the return code of a background command?** Call `SystemTags()` synchronously in a child of your own; see [Synchronous or in the Background](starting_programs.md#step-2-synchronous-or-in-the-background).

**Why does my program take six seconds to close?** It probably left a child behind; see [Inside dos.library](dos_internals.md#waiting-for-children-has-a-coarse-clock).

---

## What Is Not Known

Whether an inherited 8 MiB stack takes physical memory at creation. What `WaitForChildExit()` does when the child crashes. What creating a process costs on real hardware.

---

## References

- SDK 54.25: `dos/dostags.h`, `dos/dosextens.h`, `dos/dos.h` (`struct DeathMessage`), `dos/startup.h`, `workbench/startup.h`
- AutoDocs: `dos.doc` (`CreateNewProc`, `System`, `RunCommand`, `ProcessScan`, `NotifyProcListChange`, `WaitForChildExit`), `dos.obsolete.doc`, `workbench.doc/OpenWorkbenchObjectA`

## See Also

- [Starting Programs](starting_programs.md)
- [dos.library Overview](dos_overview.md)
- [Shell and Scripts](shell_and_scripts.md)
- [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md)
- [ELF Executables](../04_executables/elf_executables.md)
- [Program Start](../04_executables/program_start.md)

[^freeze]: Observed on the emulated AmigaOne X5000 with dos.library 53.158. All measurements and times in this article come from that system unless another version is named.
[^flow]: `dos.doc/RunCommand` and `CreateNewProc`; the order of the steps after `NP_FinalCode` was read in the disassembly of dos.library 54.112.
[^defaults]: Read inside a child that was started without further tags; the stack sizes in the next table were measured the same way.
[^start]: Times of the emulator. The warning and the process ID: `dos.doc/CreateNewProc`.
[^ways]: `dos.doc/CreateNewProc` for the methods and versions. For the death message and the death signal the sources differ: the autodoc says V51.55, the comments in `dos/dostags.h` say V51.53. Both are older than any 4.1 release, so the difference decides nothing in practice. The order of events and the times above were observed in the emulator.
[^wfce]: The immediate return was seen in 11 of 11 calls with 54.112, also with a child of higher priority; after a signal from the child the function waited correctly. In 54.136 it waited in both cases (11 of 11 and 2 of 2) and returned 0.1 to 0.65 s after the last statement of the child, in the emulator. The race is described in `dos.doc/WaitForChildExit`.
[^pool]: The example was run on the emulated X5000.
[^owo]: Documented in `workbench.doc/OpenWorkbenchObjectA`.
[^startfn]: `dos.doc/CreateNewProc`, under `NP_Start`, which gives this prototype and the history of the name; the alias is in `dos/dostags.h`. A function without parameters works because the tag takes the pointer as a plain value and the three arguments are passed in registers that the function then ignores; this is our conclusion from the PowerPC calling convention, see [PowerPC ABI](../04_executables/ppc_abi.md).
[^codes]: `dos.doc/CreateNewProc`: `NP_EntryCode` (V51.72) is called by the new process just before the start code, `NP_ExitCode` (V36) and `NP_FinalCode` (V51.77) after it and before the DOS cleanup; the final code is reserved for the process that created the child.
[^forbid]: Explained in `dos.doc/CreateNewProc`.
[^minusone]: `dos.doc/RunCommand` for the conversion; the death message was observed.
[^others]: For 3.x: [dos.library autodocs of 3.x](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node0138.html) (`CreateNewProc`, `SystemTagList`), [`RemTask()`](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node0234.html) and [`dos/dostags.h`](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node0658.html), whose `NP_NotifyOnDeath` never worked. For Linux and POSIX: [fork(2)](https://man7.org/linux/man-pages/man2/fork.2.html), [pthread_create(3)](https://man7.org/linux/man-pages/man3/pthread_create.3.html), [pthread_join(3)](https://man7.org/linux/man-pages/man3/pthread_join.3.html), [wait(2)](https://man7.org/linux/man-pages/man2/wait.2.html), [posix_spawn(3)](https://man7.org/linux/man-pages/man3/posix_spawn.3.html), [system(3)](https://man7.org/linux/man-pages/man3/system.3.html), [kill(2)](https://man7.org/linux/man-pages/man2/kill.2.html) and [signal(7)](https://man7.org/linux/man-pages/man7/signal.7.html).
