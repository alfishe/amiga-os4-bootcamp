[← Home](../README.md) · [DOS](README.md)

# Inside dos.library — Servers, Lists, Process Cleanup, Asynchronous I/O

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE Update 2 (dos.library 54.112, exec 54.30); differences to Update 1 (dos.library 53.158, exec 53.89) are marked. Measured on the emulated AmigaOne X5000

## Overview

Update 2 brings `WaitForChildExit()`, a function that waits until a child process has ended. Start a child, call the function at once, and it returns immediately: `FALSE`, `ERROR_OBJECT_NOT_FOUND`. The child has not even begun to run `[Live]`, dos 54.112. The function does what its code says. It searches the list of processes, and a new process is entered into that list by itself, as its first act.

Many surprises of dos.library are of this kind. The library has no central loop and no kernel mode. Most of its code runs in the process that called it, on shared lists that are protected by semaphores. A handful of small server processes do the rest, some of them deliberately slowly. Whoever knows which part runs where can explain why a volume appears half a second late, why a program needs six seconds to disappear, and which part of the system stops when one process dies at the wrong moment.

The way from a name to a file system, packets and vector ports are the subject of [Handlers and File Systems](handlers_and_filesystems.md). The use of child processes is explained in [Processes](processes.md). This article shows what lies behind both.

The statements marked `[RE]` come from the disassembly of dos.library 54.112, which still contains its symbol names. They hold for real hardware too, because the same binary runs there. Times are those of the emulator.

## Who Runs What

```mermaid
flowchart LR
    subgraph C["your process"]
        F["IDOS function"]
    end
    subgraph L["shared state in the library"]
        DL["DosList<br/>semaphore + Forbid()"]
        PL["process list<br/>semaphore DosCliProc"]
    end
    subgraph S["server processes"]
        N["dos_nbmd_process"]
        G["dos_signal_server"]
        D["dos_filedir_notify"]
        K["dos_lock_handler"]
    end
    F --> DL
    F --> PL
    F -->|"list is busy"| N
    N --> DL
    DL -->|"changed"| G
    PL -->|"changed"| G
    G -->|"at most 2 per second"| W["processes that asked<br/>for list changes"]
    F -->|"object changed"| D
    F -->|"UnLock() after a dismount"| K
```

When the resident `dos.library.ppc` starts, a function builds the library in this order `[RE]`:

1. Ten private semaphores and the two public ones, `DosCliProc` and `DosResident`.
2. The device `timer.device`, then the interfaces of DOS itself, the timer and utility.library.
3. The Kickstart modules `con-handler`, `filesystem` and `shell` are looked up and turned into segment lists, so that no disk is needed for them.
4. The four server processes. Their process IDs are therefore 1 to 4 on every system `[Live]`, 53.158 and 54.112.
5. The interfaces of intuition.library, elf.library and hunk.library.
6. The process `Initial CLI`, which gets the boot node in a message. The creating task then removes itself.

What happens next is described in [From Kernel to Workbench](../02_boot/dos_boot.md).

### The Server Processes

| Process | PID | Priority | Woken by | Work |
|---|---|---|---|---|
| `dos_lock_handler` | 1 | 5 | packets at the public port `dos_lock_handler_port` | owns the locks, files and notifications left over from dismounted file systems |
| `dos_nbmd_process` | 2 | 5 | a message | changes the DosList for callers that must not wait |
| `dos_signal_server` | 3 | −5 | two signals | tells interested processes that the DosList or the process list has changed |
| `dos_filedir_notify` | 4 | 5 | a message for every change | compares the changed name with all active requests of `StartNotify()` |

`[RE]`, `[Live]`. They carry the flag `PRF_SERVERPROCESS` in `pr_Flags`. Version 53.158 has a fifth one, `dos_appdir_server` with priority −120, because `APPDIR:` was a part of dos.library there. In Update 2 a separate module, `appdir-handler` 54.17, has taken over, and its process `appdir envarc manager` carries the same flag `[Live]`.

**`dos_filedir_notify`** does not watch any disk. The DOS functions that change an object report it: `Delete()`, `Rename()`, `CreateDir()`, `MakeLink()`, `SetComment()`, `SetDate()`, `SetProtection()`, the functions for owners, and `Close()`. Close distinguishes a file that was written from one that was not `[RE]`. The caller only posts a message and continues. A change that a program makes with a hand-made packet does not pass through these functions, so this server learns nothing of it `[Inferred]`. For the use see [Examining Objects](examining_objects.md#notification).

**`dos_lock_handler`** knows five packet types and answers all others with `ERROR_ACTION_NOT_KNOWN` `[RE]`: `ACTION_COLLECT` (3001) takes over an object, `ACTION_FREE_LOCK`, `ACTION_END` and `ACTION_REMOVE_NOTIFY` end its life, `ACTION_INHIBIT` holds the other packets back until it is taken back. For each object that is handed over, DOS rewrites the port in it. That is the whole trick behind "the volume is gone, and the program still closes its file without a crash".

## The DosList and Its Lock

Devices, volumes and assigns are nodes in one list. `LockDosList()` protects it in two ways at once `[RE]`:

1. It calls `Forbid()`.
2. It takes a semaphore, shared for `LDF_READ`, exclusive for `LDF_WRITE`.

It returns with both in force. In the test the nesting counter of exec was −1 before the call, 0 after it, and −1 after `UnLockDosList()` `[Live]`, both versions. The autodoc mentions this in passing: the locking functions "currently imply a Forbid()" `[AutoDoc: dos.doc/NonBlockingModifyDosEntry]`.

What follows from that:

| Fact | Consequence |
|---|---|
| `LDF_DEVICES`, `LDF_VOLUMES` and `LDF_ASSIGNS` select the **same** semaphore | asking for "only assigns" gives no more parallelism; the flags filter the search |
| Task switching is off while you hold the lock | a long loop over the list stops every other task, including the desktop |
| `Wait()` ends the `Forbid()`, the semaphore stays | a DOS call inside the loop lets others run, and those who need the list now hang on the semaphore |
| `AttemptLockDosList()` always tries for exclusive access | it fails as soon as anybody reads, even with `LDF_READ` |

The last row was measured with a second process that held a read lock: `AttemptLockDosList(LDF_ALL | LDF_READ)` returned `NULL`, while `LockDosList()` with the same flags succeeded in less than 0.2 ms `[Live]`, both versions.

A walk through the list is therefore the wrong tool in an application. `AllocDosObjectTags(DOS_VOLUMELIST, …)` returns a snapshot that you can read without any lock (V53.52) `[SDK: dos/dos.h]`.

### Changing the List Without a Deadlock

A file system that waits for the list can stop the machine: the holder of the list sends it a packet and waits as well. For this case V51 has `NonBlockingModifyDosEntry()`. Its name promises more than the code keeps `[RE]`, 54.112:

1. Try `AttemptLockDosList()`. If that works, change the list and return.
2. **Lower** the priority of the caller to −30 and try ten times more, with a pause of 5 ticks (0.1 s) after each attempt. Then restore the priority.
3. Give up on the lock and go on under `Forbid()`:
   - **Add or remove**: look for a name conflict, or for the node, in the list as it is now. If this check fails, return `FALSE`. Otherwise send a message to `dos_nbmd_process` and return success. This process waits for the lock, works through **all** waiting messages under one lock, and frees them.
   - **Rename**: change the name directly, **without the lock**. A reader that sleeps while it holds the list can find a different name afterward.

With a reader that held the list for 1.5 seconds, the call returned after 1002 ms, and the entry appeared later `[Live]`, 54.112. In 53.158 the same test took 1.6 s, until the reader had gone. So "non-blocking" means "does not wait forever". A handler that calls the function from its own process answers no packets during this second. And with priority −30 it gets the processor only when nothing else wants to run: beside a program that calculates at priority 0, the second can become as long as the calculation `[Inferred]`. A volume that appears late or a handler that is dead for a while on a busy system fits this pattern; it was not observed here.

For add and remove, the success of step 3 means "accepted". The result of the change itself is not reported `[RE]`: the server does not look at the return value of `AddDosEntry()`.

### Change Signals Come in Steps of Half a Second

A process can ask to be signaled with `NotifyDosListChange()` and `NotifyProcListChange()`. Every change sends a signal to `dos_signal_server`. This process sleeps for 25 ticks **before** each `Wait()` and then runs through the process list `[RE]`:

```text
signal at 20 ms, after change 2
signal at 505 ms, after change 26
signal at 1030 ms, after change 52
signal at 1514 ms, after change 76
80 changes in 1615 ms gave 4 signals
```

`[Live]`, 54.112; 53.158 gave the same pattern. One change in a quiet system is reported at once, a burst is reported twice per second. The signal carries no count and no name. A program must compare the whole list each time, and it must not treat a quiet half second as "no change".

## The Life of a Process

`CreateNewProcTags()` allocates and fills the `struct Process`, opens the default streams, and adds the task. The rest happens in the context of the new process. A function named `Begin_Process()` enters it into the process list, calls `NP_EntryCode`, and calls your function on the user stack with `NewStackRunTags()` `[RE]`.

The list uses the public semaphore `DosCliProc`: exclusive for entering and leaving, shared for `ProcessScan()`. **No process can start or end while someone holds it.** A hook of `ProcessScan()` that never returns, or a crash in it, stops the creation of every further process, thus also every new command `[Inferred]` from the code.

### The Order of the Cleanup

When your function returns, `CleanupProcess()` runs. The order in 54.112 `[RE]`:

| Step | Action |
|---|---|
| 1 | Workbench startup message: noted if it was never taken from the port |
| 2 | `NP_ExitCode`, then `NP_FinalCode`, each on a stack of its own |
| 3 | The message port is emptied. Packets go back with `ERROR_ACTION_NOT_KNOWN`, messages are replied |
| 4 | **The process leaves the process list** |
| 5 | Current directory, program directory, output, input, error stream |
| 6 | Local variables, CLI structure, path buffers, list of things to restore |
| 7 | Children: wait until none is left |
| 8 | Segment lists: the code is unloaded |
| 9 | Death message, then death signal |
| 10 | Workbench message is replied; the task ends |

The bars show what still exists at each step:

<img src="assets/process_cleanup.svg" width="900" alt="Bars over the ten cleanup steps: the process leaves the list at step 4, its streams close at step 5, it waits for children at step 7, its code stays until step 8, the death message comes at step 9 and the task ends at step 10; from step 5 to 8 the process is invisible but still busy">

*Source: `CleanupProcess()` in dos.library 54.112 `[RE]`. The axis is the order of the steps, not time.*

Steps 1 and 10 also explain what a program sees that starts another one with a Workbench message: the reply is the very last action, after the code is gone.

Between steps 4 and 9 the process is invisible, but still busy with files and locks. For the parent there are thus two different ends. One is "not in the list any more", the other is "the death message has arrived". Only the second one says that the streams are closed.

### Waiting for Children Has a Coarse Clock

Step 7 concerns children that were created with `NP_Child`. The parent looks into the list, sleeps for 1 second, looks again, then twelve times with pauses of 5 seconds. After about a minute it opens a requester, "Parent process has tried to exit before all children have", and continues to look every 10 seconds `[RE]`.

A test confirmed the grid. The child of a process ended 1.9 s after its parent had returned from its function. The death message of the parent came after **6.0 s**: 1 s + 5 s `[Live]`, both versions. A program that seems to hang for exactly six seconds when it is closed has probably left a child behind.

### WaitForChildExit() and CheckForChildExit()

Both are real functions in 54.112 and stubs in 53.158 (see [Interface Catalog](../15_references/interface_catalog.md)). From 54.94 to 54.106 `WaitForChildExit()` accepted only 0, for "all children", as its argument `[AutoDoc: dos.doc/WaitForChildExit]`. `CheckForChildExit()` calls `ProcessScan()` with a hook that looks for a process that was started as a child (`NP_Child`) and whose `pr_ParentID` is yours. `WaitForChildExit()` repeats that until nothing is found. Between two checks it first pauses for 10 ticks with `Delay()` and then sleeps in `Wait(0x100)` until the process list changes `[RE]`.

**The wait has a gap before 54.120, and it is 0.2 seconds wide.** The autodoc says in its BUGS section that a child that ends between the check and the `Wait()` is missed, and that the parent then sleeps until some other process starts or ends `[AutoDoc: dos.doc/WaitForChildExit]`. It calls this "remotely possible". But the pause of 10 ticks lies in exactly this place, and in 54.112 a child that ends during the pause is missed nearly every time. In this test the process list was quiet, the parent told its child to end, and another process ended 3.5 s later `[Live]`, emulated Pegasos II and Sam460ex with the same result:

| Child ended after | `WaitForChildExit()` returned after |
|---|---|
| 0, 4 or 7 ticks (up to 140 ms) | 3.5 s: only the end of the *other* process woke the parent |
| 12, 20 or 40 ticks | 0.25, 0.4 and 0.8 s |

<img src="assets/child_exit_gap.svg" width="900" alt="Two time lanes of WaitForChildExit(). Upper lane: the child ends within the pause of 0.2 s after the check, and the parent sleeps until another process ends at 3.5 s. Lower lane: the child ends after the pause, and the call returns after 0.25, 0.4 or 0.8 s">

*Source: the measurements above `[Live]`, dos 54.112 on the emulated Pegasos II and Sam460ex; the pause and the sleep are from the code `[RE]`. The time between 1.1 s and 3.5 s is shortened.*

In a second series on three machines, eight of nine calls hung in this way. The change signal probably gets lost inside `Delay()` `[Inferred]`. Without another process the parent hangs without a limit. So do not call this function in versions before 54.120. Ask with `CheckForChildExit()` in a loop with a short `Delay()`, as the example below does, or wait for the death message.

| Situation | Measured in 54.112 `[Live]` |
|---|---|
| Called directly after `CreateNewProcTags()` | returns `FALSE`, error 205, **without waiting** |
| Time until a new child is in the list | 4 to 46 ms; the parent was polling at the same priority |
| Return after the child has ended, outside the gap | 1 to 460 ms later: the wake-up comes from `dos_signal_server` in its half-second steps |
| For comparison: the death message | 1.3 to 1.5 ms later |

The autodoc confirms the reason: before 54.121 a process was registered in the context of the child, so `CreateNewProc()` could return earlier `[AutoDoc: dos.doc/CreateNewProc]`. In 54.112 that is the normal case, not an exception.

Two rules for both functions:

1. Let the child signal the parent as its first action, and wait for this signal. A child that can signal has already passed the entry into the list.
2. Use the death message when you need a result or a fast answer. It works in both versions. If you use both, still take the message from the port before you leave: when the child is no longer found, it may not have arrived, because it comes five steps later.

## Asynchronous I/O

`AsyncIO()` reads, writes or copies in the background and reports by message, hook, flag or counter. There is no asynchronous path into the file system behind it. It is a process that calls `Read()` and `Write()` for you `[RE]`:

```mermaid
sequenceDiagram
    participant P as your process
    participant D as AsyncIOTags()
    participant A as asyncio process
    P->>D: request 1 for file handle F
    D->>A: create, stack 16000, port stored in F
    D->>A: message 1
    P->>D: request 2 for F
    D->>A: message 2, same process
    A->>A: Read() / Write(), one after the other
    A-->>P: AsyncInfoMsg 1
    P->>A: ReplyMsg()
    Note over A: frees the message
    A-->>P: AsyncInfoMsg 2
    P->>A: ReplyMsg()
    P->>D: Close(F) sends an abort
    Note over A: ends 10 s later
```

What this design means in practice:

- **One process per file handle.** For a copy it belongs to the *write* handle. Requests for the same handle are served in order and never overlap. Four requests of 1 MiB for one file came back in the order in which they were sent, all from one process `[Live]`.
- **The process stays** until the file is closed or a request is aborted. Then it still sleeps for 500 ticks before it frees its port. It was seen in the process list for 10.1 s after `Close()` `[Live]`. Who copies a thousand small files this way has a thousand sleeping processes for a while.
- **It costs a process creation per file.** Twenty files of 4 KiB on `RAM:` took 4.8 ms with `Write()` and 65 ms with `AsyncIOTags()` `[Live, emulated]`.
- **The counter goes down late.** `AIO_NotifyCounter` is decremented when your reply has arrived at the process, not when the I/O has ended. With the first of four messages in hand, but not yet replied, it still showed 4 `[Live]`.

### Abort

`AIO_AbortFileHandle` sets a flag in the port of the process and forgets the port, so the next request starts a new process. The call returns "true" and sets `IoErr()` to 304 (`ERROR_BREAK`). For a handle without such a process it returns `FALSE` with the same error code `[RE]`, `[Live]`.

The flag is read between two steps, not during one. With four requests in the queue and the second one running `[Live]`:

```text
abort at 304 ms ret -1 ioerr 304
req 0 at 304 ms result 65536 ioerr 0
req 1 at 405 ms result 65536 ioerr 0
req 2 at 406 ms result -1 ioerr 304
req 3 at 406 ms result -1 ioerr 304
```

Every request is reported, the aborted ones too. The notification must be collected after an abort as after a success.

`Close()` on a handle with running requests sends the same abort and then closes the file **at once**. Nothing in the code waits for the process, which may be inside `Write()` with this handle `[RE]`. The autodoc forbids it for a good reason; the result was not tried here.

## Complete Example

The program copies a file with `AsyncIOTags()`. At the same time a child adds up the bytes of the source. It shows the version check, the start signal that makes `CheckForChildExit()` reliable, the abort with Ctrl-C and the order of the cleanup. The interfaces come from `-lauto`.

```c
/* asynccopy: copy a file in the background while a child sums the source */
#include <dos/dos.h>
#include <dos/dosextens.h>
#include <dos/dostags.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <stdio.h>
#include <string.h>

#define BUFFER_SIZE 65536

struct Summer {                         /* shared with the child */
    CONST_STRPTR name;
    struct Task *parent;
    uint32       started;               /* signal mask: child is running */
    uint32       sum;
    int64        bytes;
};

static int32 summer(STRPTR args, int32 length, struct ExecBase *sysbase)
{
    struct Summer *job = (struct Summer *)IDOS->GetEntryData();
    uint8 block[4096];
    int32 got;

    IExec->Signal(job->parent, job->started);
    BPTR fh = IDOS->Open(job->name, MODE_OLDFILE);
    if (fh == ZERO)
        return RETURN_ERROR;
    while ((got = IDOS->Read(fh, block, sizeof(block))) > 0) {
        for (int32 i = 0; i < got; i++)
            job->sum += block[i];
        job->bytes += got;
    }
    IDOS->Close(fh);
    return got < 0 ? RETURN_ERROR : RETURN_OK;
}

/* Returns 0 or a DOS error code. Leaves only when the copy has ended. */
static int32 copy(BPTR from, BPTR to, struct MsgPort *port, APTR buffer)
{
    if (!IDOS->AsyncIOTags(AIO_ReadFileHandle,  from,
                           AIO_WriteFileHandle, to,      /* both: a copy */
                           AIO_Buffer,          buffer,
                           AIO_Length,          BUFFER_SIZE,
                           AIO_NotifyPort,      port,
                           AIO_Priority,        -1,
                           TAG_END))
        return IDOS->IoErr();

    for (;;) {
        uint32 got = IExec->Wait((1UL << port->mp_SigBit) | SIGBREAKF_CTRL_C);

        if (got & SIGBREAKF_CTRL_C)     /* the message still comes */
            IDOS->AsyncIOTags(AIO_AbortFileHandle, to, TAG_END);

        struct AsyncInfoMsg *aim = (struct AsyncInfoMsg *)IExec->GetMsg(port);
        if (aim != NULL) {
            int32 error = aim->Result < 0 ? aim->IoErr : 0;
            printf("copied %lld bytes, error %ld\n", aim->Result, error);
            IExec->ReplyMsg(&aim->Msg); /* DOS frees it, do not touch it */
            return error;
        }
    }
}

int main(int argc, char **argv)
{
    struct Library *dosbase = (struct Library *)DOSBase;
    CONST_STRPTR source = argc > 1 ? argv[1] : "C:Dir";
    CONST_STRPTR target = argc > 2 ? argv[2] : "RAM:asynccopy.tmp";
    struct Summer job = { .name = source, .parent = IExec->FindTask(NULL) };
    BPTR  from = ZERO, to = ZERO;
    int32 error = 0;
    int   rc = RETURN_ERROR;

    if (!LIB_IS_AT_LEAST(dosbase, 54, 107)) {   /* older: slots are stubs */
        printf("needs dos.library 54.107, this is %u.%u\n",
               dosbase->lib_Version, dosbase->lib_Revision);
        return RETURN_FAIL;
    }

    struct MsgPort *port = IExec->AllocSysObject(ASOT_PORT, NULL);
    APTR  buffer = IExec->AllocVecTags(BUFFER_SIZE, AVT_Type, MEMF_SHARED, TAG_END);
    int8  bit  = IExec->AllocSignal(-1);

    if (port == NULL || buffer == NULL || bit == -1)
        error = ERROR_NO_FREE_STORE;
    else if ((from = IDOS->Open(source, MODE_OLDFILE)) == ZERO ||
             (to = IDOS->Open(target, MODE_NEWFILE)) == ZERO)
        error = IDOS->IoErr();          /* before another call changes it */
    else {
        job.started = 1UL << bit;
        if (IDOS->CreateNewProcTags(NP_Start,     summer,
                                    NP_Name,      "asynccopy sum",
                                    NP_Child,     TRUE,
                                    NP_EntryData, &job,
                                    NP_StackSize, 65536,
                                    TAG_END) != NULL) {
            uint32 pid = IDOS->IoErr();

            IExec->Wait(job.started);   /* now it is in the process list */
            error = copy(from, to, port, buffer);
            BOOL waited = IDOS->CheckForChildExit(pid) != 0;
            while (IDOS->CheckForChildExit(pid))
                IDOS->Delay(5);         /* WaitForChildExit() can hang in 54.112 */
            printf("child %s, sum 0x%08lx over %lld bytes\n",
                   waited ? "was still running" : "had ended before",
                   job.sum, job.bytes);
            rc = error ? RETURN_ERROR : RETURN_OK;
        } else
            error = IDOS->IoErr();
    }
    if (error != 0)
        IDOS->PrintFault(error, "asynccopy");

    if (to != ZERO)   IDOS->Close(to);  /* also ends the AsyncIO() process */
    if (from != ZERO) IDOS->Close(from);
    if (bit != -1)    IExec->FreeSignal(bit);
    IExec->FreeVec(buffer);
    if (port != NULL) IExec->FreeSysObject(ASOT_PORT, port);
    if (to != ZERO && argc <= 2)
        IDOS->Delete(target);           /* only our own demonstration file */
    return rc;
}
```

Run in both systems `[Live]`:

```text
> asynccopy SYS:Kickstart/kernel.debug          (54.112)
copied 1247240 bytes, error 0
child had ended before, sum 0x051adae6 over 1247240 bytes

> asynccopy                                      (53.158)
needs dos.library 54.107, this is 53.158
```

- The buffer, the port and both file handles live until the message has arrived. There is no way out of `copy()` before that.
- The version check is not decoration. In 53.158 the slot of `AsyncIO()` exists and leads to a stub.
- `job` is on the stack of `main()`. That is allowed only because the loop with `CheckForChildExit()` stands before every return that follows the creation of the child.
- The files are closed after the last request has been answered.

## When to Use What

| Task | Use |
|---|---|
| One large copy beside a user interface | `AsyncIOTags()`, if Update 2 can be required |
| Many small files | one child process with a loop and ordinary `Read()`, `Write()` |
| The same on Update 1 | a child process with a death message |
| End of a child: result needed, or fast | death message |
| Last safety net before `main()` returns | a loop with `CheckForChildExit(0)` and `Delay()`, after every child has reported its start; `WaitForChildExit(0)` only from 54.120 on |
| List of volumes | `DOS_VOLUMELIST` |
| React to inserted disks | `NotifyDosListChange()`, then a new snapshot |
| Handler adds or removes its volume node | `NonBlockingModifyDosEntry()` |

## Where the Whole System Can Stop

These are the points of dos.library at which one process blocks others. The mechanism is read from the code of 54.112. That a crash at such a point really happens on a given machine is a different question, and none of these cases was provoked here.

| Process stops or dies | What hangs then | How it looks |
|---|---|---|
| while holding the DosList | every path with a device, volume or assign name that must be looked up | programs stop in `Open()` or `Lock()`; those that only calculate continue |
| in a hook of `ProcessScan()` | every start and every end of a process | the shell accepts a command and nothing happens |
| in a hook for file notification | all file notifications, since the hook runs in `dos_filedir_notify` | preferences are saved, but nobody reacts |
| a handler that does not reply | each program that uses this one volume | waits without a time limit in `DoPkt()` |
| between steps 4 and 9 of the cleanup | the parent, if it waits for the message | the process is missing in the list, but its task exists |

Exec does not release the semaphores of a dead task. In a test a child took a semaphore and ended; afterward `AttemptSemaphore()` failed, and the owner field still held the address of the task that no longer existed `[Live]`, both versions. For a diagnosis on a hung machine, look at what the stopped tasks wait for: many tasks in `ObtainSemaphore()` called from `LockDosList()` point to the first row, and the owner in the semaphore is the culprit, if its task still exists. [Live Inspection](../13_diagnostics/live_inspection.md) shows how to get such lists.

## Pitfalls

### 1. Waiting Directly After Creating

```c fragment
/* WRONG: excerpt. In 54.112 this returns at once, and the child still runs */
IDOS->CreateNewProcTags(NP_Start, worker, NP_Child, TRUE, TAG_END);
IDOS->WaitForChildExit(0);
FreeEverything();
```

**Why it fails**: the child is not in the list yet.

**Right**: a start signal from the child first and then a loop with `CheckForChildExit()`, as in the example, or a death message.

### 2. DOS Calls Under the DosList Lock

```c fragment
/* WRONG: excerpt */
struct DosList *dl = IDOS->LockDosList(LDF_VOLUMES | LDF_READ);
while ((dl = IDOS->NextDosEntry(dl, LDF_VOLUMES)) != NULL)
    ShowFreeSpace(dl);          /* calls Lock() and GetDiskInfoTags() */
IDOS->UnLockDosList(LDF_VOLUMES | LDF_READ);
```

**Why it fails**: the call goes to a file system. If this file system is just now trying to change the list, both wait for each other.

**Right**: copy the names, unlock, then ask.

### 3. Freeing an AsyncInfoMsg, or Keeping It

**Why it fails**: the message belongs to an item pool of dos.library. After `ReplyMsg()` it is gone. Without the reply the process never ends.

**Right**: copy `Result` and `IoErr`, reply, do not touch it again.

### 4. Two Requests at Different Positions of One File

**Wrong**: treat the queue of a handle as a set of parallel requests, with `ChangeFilePosition()` between the calls.

**Why it fails**: the requests carry no position. They are executed later, at the position that the handle has then.

**Right**: one handle per position, or the next request after the message of the previous one.

### 5. A Pointer to a Local Buffer

**Wrong**: start a request with a buffer on the stack and return from the function.

**Why it fails**: the process writes into the memory of whatever function runs next.

**Right**: allocate the buffer, or stay in the function until the notification.

## What 3.x and Linux Programmers Get Wrong

- **The DosList lock looks like a semaphore and is more.** Here it means `Forbid()` plus a semaphore that every path lookup may need. Keep it short.
- **`waitpid()` has no equivalent that is free of races.** The process list knows no zombies: who has left the list leaves no result behind. The result comes only with the death message.
- **`AsyncIO()` is not `io_uring`.** It creates one thread per file and queues calls. It makes a program responsive; it does not raise the throughput of one file system by overlapping requests.
- **A server process is not a kernel thread.** It can be starved by a busy task of higher priority. `dos_signal_server` runs with priority −5 and reports nothing while a program calculates at priority 0 `[Inferred]`.

## What Is Not Known

- What `Close()` with a running request does to the asynchronous process in the end.
- Whether later versions report the result of a change made by `dos_nbmd_process`.
- Most of the behavior of 54.121 and newer. Measured was only that 54.136 waits correctly directly after `CreateNewProcTags()` ([Processes](processes.md#how-a-process-ends)); the closing of the gap in 54.120 is taken from the autodoc.

## References

- SDK 54.25: `dos/dos.h`, `dos/dosextens.h` (`struct Process`, `struct AsyncInfoMsg`, `PRB_…`, `LDF_…`), `dos/dostags.h`
- AutoDocs: `dos.doc` (`AsyncIO`, `WaitForChildExit`, `CheckForChildExit`, `CreateNewProc`, `NonBlockingModifyDosEntry`, `LockDosList`, `AttemptLockDosList`, `NotifyDosListChange`, `ProcessScan`), `dos.dospackets.doc` (`ACTION_COLLECT`, `ACTION_SHUTDOWN`)
- `[RE]` dos.library 54.112 (4.1.2021): functions `init_doslibrary_PPC`, `internalLockDosList`, `J_NonBlockingModifyDosEntry`, `NBMD_process`, `Async_signal_server_process`, `LockCollectorProcess`, `Begin_Process`, `CleanupProcess`, `J_WaitForChildExit`, `J_AsyncIO`, `asyncio_process`, `J_Close`
- Guest runs on both updates: lock tests, signal timing, process life times, asynchronous requests, the example `[Live]`

## See Also

- [Processes](processes.md)
- [Handlers and File Systems](handlers_and_filesystems.md)
- [dos.library Overview](dos_overview.md)
- [Synchronization](../03_exec/synchronization.md)
- [Known Defects](../13_diagnostics/known_defects.md)
