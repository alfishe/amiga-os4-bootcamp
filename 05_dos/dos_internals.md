[← Home](../README.md) · [DOS](README.md)

# Inside dos.library — Servers, Lists, Process Cleanup, Asynchronous I/O

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE Update 2 (dos.library 54.112); differences to Update 1 (53.158) are marked

## Overview

This article describes how [dos.library](dos_overview.md) works inside: which processes belong to it, how it guards its lists of volumes and processes, what it does when a process ends, and how its asynchronous I/O is made. You do not need this to read a file or to start a program. You need it when a program hangs in a DOS call, when a volume or a change signal comes late, when you write a file system, or when you want to use `WaitForChildExit()` and `AsyncIO()`, the new functions of Update 2.

dos.library has no central loop and no kernel mode. Most of its code runs in the process that called it, on shared lists protected by semaphores. A handful of small server processes do the rest, some of them deliberately slowly. Once you know which part runs where, you can explain why a volume appears half a second late, why a program needs six seconds to disappear, and what stops when one process dies at the wrong moment.

An example shows how the inside becomes visible. Update 2 brings `WaitForChildExit()`, a function that waits until a child process has ended. Start a child, call the function at once, and it returns immediately: `FALSE`, `ERROR_OBJECT_NOT_FOUND`. The child has not even begun to run. The function does what its code says: it searches the list of processes, and a new process enters that list by itself, as its first act.[^opening]

You should know processes and semaphores. How to use child processes is the subject of [Processes](processes.md); how a name leads to a file system is told in [Handlers and File Systems](handlers_and_filesystems.md), and semaphores are explained in [Synchronization](../03_exec/synchronization.md).

---

## Which Function to Use

The practical result first; the sections below give the reasons.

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

---

## The Parts and Who Runs Them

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

### The Start of the Library

When the resident `dos.library.ppc` starts, it builds itself in this order:[^init]

1. Ten private semaphores and the two public ones, `DosCliProc` and `DosResident`.
2. The device `timer.device`, then the interfaces of DOS itself, the timer and utility.library.
3. The Kickstart modules `con-handler`, `filesystem` and `shell` are looked up and turned into segment lists, so that no disk is needed for them.
4. The four server processes. This is why their process IDs are 1 to 4.
5. The interfaces of intuition.library, elf.library and hunk.library.
6. The process `Initial CLI`, which gets the boot node in a message. The creating task then removes itself.

[From Kernel to Workbench](../02_boot/dos_boot.md) continues the story from there.

### The Server Processes

| Process | PID | Priority | Woken by | Work |
|---|---|---|---|---|
| `dos_lock_handler` | 1 | 5 | packets at the public port `dos_lock_handler_port` | owns the locks, files and notifications left over from dismounted file systems |
| `dos_nbmd_process` | 2 | 5 | a message | changes the DosList for callers that must not wait |
| `dos_signal_server` | 3 | −5 | two signals | tells interested processes that the DosList or the process list has changed |
| `dos_filedir_notify` | 4 | 5 | a message for every change | compares the changed name with all active requests of `StartNotify()` |

All of them carry the flag `PRF_SERVERPROCESS` in `pr_Flags`. Version 53.158 has a fifth, `dos_appdir_server` with priority −120, because `APPDIR:` was a part of dos.library there. In Update 2 a separate module, `appdir-handler` 54.17, has taken over, and its process `appdir envarc manager` carries the same flag.[^servers]

**`dos_filedir_notify`** does not watch any disk. The DOS functions that change an object report it: `Delete()`, `Rename()`, `CreateDir()`, `MakeLink()`, `SetComment()`, `SetDate()`, `SetProtection()`, the functions for owners, and `Close()`, which tells a file that was written from one that was not. The caller only posts a message and continues. A change that a program makes with a hand-made packet bypasses these functions, so by our reading the server never learns of it. [File Notification](file_notification.md) shows how to use notification.

**`dos_lock_handler`** is the reason why a program can still close its file after the volume has gone. For each object that a dismounted file system leaves behind, DOS rewrites the port in it, and from then on the packets go to this server. It knows five types and answers all others with `ERROR_ACTION_NOT_KNOWN`: `ACTION_COLLECT` (3001) takes over an object, `ACTION_FREE_LOCK`, `ACTION_END` and `ACTION_REMOVE_NOTIFY` end its life, and `ACTION_INHIBIT` holds the other packets back until it is revoked.

---

## The DosList and Its Lock

Devices, volumes and assigns are nodes in one list. `LockDosList()` protects it in two ways at once: it calls `Forbid()`, and it takes a semaphore, shared for `LDF_READ` and exclusive for `LDF_WRITE`. It returns with both in force. The autodoc mentions this only in passing, in the entry of another function: the locking functions "currently imply a Forbid()".[^doslist]

So task switching is off while you hold the lock, and a long loop over the list stops every other task, including the desktop. A DOS call inside the loop does not help. It waits, waiting ends the `Forbid()`, and the others run again, but the semaphore stays with you, and whoever needs the list now hangs on it.

The flags promise more than they deliver as well. `LDF_DEVICES`, `LDF_VOLUMES` and `LDF_ASSIGNS` all select the **same** semaphore; they only filter the search, so asking for "only assigns" buys no parallelism. And `AttemptLockDosList()` always tries for exclusive access. It fails as soon as anybody reads, even with `LDF_READ`, in a situation where `LockDosList()` with the same flags gets the lock in less than 0.2 ms.

A walk through the list is therefore the wrong tool in an application. `AllocDosObjectTags(DOS_VOLUMELIST, …)` (V53.52) returns a snapshot that you can read without any lock.

### Changing the List Without a Deadlock

A file system that waits for the list can stop the machine: the holder of the list sends it a packet and waits as well. For this case V51 has `NonBlockingModifyDosEntry()`. Its name promises more than the code keeps:[^nbmd]

1. Try `AttemptLockDosList()`. If that works, change the list and return.
2. **Lower** the priority of the caller to −30 and try ten times more, with a pause of 5 ticks (0.1 s) after each attempt. Then restore the priority.
3. Give up on the lock and go on under `Forbid()`. To *add or remove* a node, look for a name conflict, or for the node, in the list as it is now. If this check fails, return `FALSE`; otherwise send a message to `dos_nbmd_process` and return success. That process waits for the lock, works through **all** waiting messages under one lock, and frees them. To *rename*, change the name directly, **without the lock**. A reader that sleeps while it holds the list can find a different name afterward.

The three steps with their ways out:

```mermaid
flowchart TD
    A["NonBlockingModifyDosEntry()"] --> B{"AttemptLockDosList()<br/>succeeds?"}
    B -->|"yes"| C["Change the list, return"]
    B -->|"no"| D["Own priority down to -30"]
    D --> E{"Up to ten more attempts,<br/>0.1 s pause after each"}
    E -->|"lock obtained"| C2["Priority restored,<br/>change the list, return"]
    E -->|"ten failures"| F["Priority restored, go on<br/>under Forbid(), without the lock"]
    F --> G{"Kind of change"}
    G -->|"rename"| L["Change the name directly"]
    G -->|"add or remove"| H{"Check against the list<br/>as it is now"}
    H -->|"fails"| I["Return FALSE"]
    H -->|"passes"| J["Message to dos_nbmd_process,<br/>return success"]
    J --> K["Later: that process waits for the lock<br/>and works through all waiting messages"]
```

*The caller itself changes the list under its lock only on the two ways that end in "change the list, return". The last box runs after the caller has its answer, so a failure there reaches nobody.*

So "non-blocking" means "does not wait forever". With a reader that held the list for 1.5 seconds, the call returned (all times here are emulated) after 1002 ms, and the entry appeared later. In 53.158 the same call took 1.6 s, until the reader had gone.

A handler that calls the function from its own process answers no packets during this second. At priority −30 it also gets the processor only when nothing else wants to run, so beside a program that calculates at priority 0 the second can become as long as the calculation. We conclude this from the code and have not seen it happen, but a volume that appears late, or a handler that is dead for a while on a busy system, would fit.

For add and remove, success in step 3 means only "accepted". The server does not look at the return value of `AddDosEntry()`, so nobody hears about a change that failed.

### Change Signals Come in Steps of Half a Second

A process can ask to be signaled with `NotifyDosListChange()` and `NotifyProcListChange()`. Every change sends a signal to `dos_signal_server`, and this process sleeps for 25 ticks **before** each `Wait()`, then runs through the process list. One change in a quiet system is reported at once. A burst is reported twice per second:[^signals]

```text
signal at 20 ms, after change 2
signal at 505 ms, after change 26
signal at 1030 ms, after change 52
signal at 1514 ms, after change 76
80 changes in 1615 ms gave 4 signals
```

The signal carries no count and no name. Compare the whole list each time, and do not take a quiet half second for "no change".

---

## The Life of a Process

`CreateNewProcTags()` allocates and fills the `struct Process`, opens the default streams, and adds the task. The rest happens in the context of the new process. A function named `Begin_Process()` enters it into the process list, calls `NP_EntryCode`, and calls your function on the user stack with `NewStackRunTags()`.[^life]

The list is protected by the public semaphore `DosCliProc`: exclusive for entering and leaving, shared for `ProcessScan()`. **No process can start or end while someone holds it.** From this follows, though we did not provoke it, that a hook of `ProcessScan()` that crashes or never returns stops the creation of every further process, and with it every command that needs a new process. Whether a command typed into a Shell is among them is open: it runs on the Shell's own process, but `RunCommand()` generates a process list change signal for every command, and whether that path takes the semaphore was not traced ([Program Start](../04_executables/program_start.md#6-enter-the-program)).

### The Order of the Cleanup

When your function returns, `CleanupProcess()` takes the process apart:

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

<img src="assets/process_cleanup.svg" width="900" alt="Bars over the ten cleanup steps: the process leaves the list at step 4, its streams close at step 5, it waits for children at step 7, its code stays until step 8, the death message comes at step 9 and the task ends at step 10; from step 5 to 8 the process is invisible but still busy">

*What still exists at each step. From step 5 to step 8 the process is invisible but still busy. The axis is the order of the steps, not time.*

For the parent there are thus two different ends. One is "not in the list any more", the other is "the death message has arrived", and only the second says that the streams are closed. A program that starts another one with a Workbench message sees the latest end of all: the reply is the very last action, after the code is gone.

### Waiting for Children Has a Coarse Clock

Step 7 concerns children that were created with `NP_Child`. The parent looks into the list, sleeps for 1 second, looks again, then twelve times with pauses of 5 seconds. After about a minute it opens a requester, "Parent process has tried to exit before all children have", and continues to look every 10 seconds.

The grid is easy to notice from outside. When a child ended 1.9 s after its parent had returned, the death message of the parent came after **6.0 s**: 1 s + 5 s.[^six] A program that seems to hang for exactly six seconds when you close it has probably left a child behind.

### WaitForChildExit() and CheckForChildExit()

Both are real functions in 54.112 and stubs in 53.158 (see [Interface Catalog](../15_references/interface_catalog.md)). `CheckForChildExit()` calls `ProcessScan()` with a hook that looks for a process that was started as a child (`NP_Child`) and whose `pr_ParentID` is yours. `WaitForChildExit()` repeats that until nothing is found. Between two checks it pauses for 10 ticks with `Delay()` and then sleeps in `Wait(0x100)` until the process list changes. From 54.94 to 54.106 it accepted only 0, for "all children", as its argument.[^wfce]

**Before 54.120 this wait has a gap, and the gap is 0.2 seconds wide.** The autodoc admits that a child that ends between the check and the `Wait()` is missed, and that the parent then sleeps until some other process starts or ends. It calls this "remotely possible". But the pause of 10 ticks lies in exactly this place, and in 54.112 a child that ends during the pause is missed nearly every time. In the following test, an unrelated process ended after 3.5 s, on an otherwise quiet system:[^gap]

| Child ended after | `WaitForChildExit()` returned after |
|---|---|
| 0, 4 or 7 ticks (up to 140 ms) | 3.5 s: only the end of the *other* process woke the parent |
| 12, 20 or 40 ticks | 0.25, 0.4 and 0.8 s |

<img src="assets/child_exit_gap.svg" width="900" alt="Two time lanes of WaitForChildExit(). Upper lane: the child ends within the pause of 0.2 s after the check, and the parent sleeps until another process ends at 3.5 s. Lower lane: the child ends after the pause, and the call returns after 0.25, 0.4 or 0.8 s">

*Upper lane: the child ends within the pause and nobody wakes the parent. Lower lane: it ends after the pause, and all is well. The time between 1.1 s and 3.5 s is shortened.*

Without that other process the parent hangs without a limit. So do not call `WaitForChildExit()` in versions before 54.120. Ask with `CheckForChildExit()` in a loop with a short `Delay()`, as the example below does, or wait for the death message.

The second trap is the one from the beginning. Before 54.121 a process was registered in the context of the child, so `CreateNewProc()` could return earlier. In 54.112 that is the normal case, not an exception:[^early]

| Situation | Time in 54.112, emulated |
|---|---|
| Called directly after `CreateNewProcTags()` | returns `FALSE`, error 205, **without waiting** |
| Until a new child is in the list | 4 to 46 ms; the parent was polling at the same priority |
| Return after the child has ended, outside the gap | 1 to 460 ms later: the wake-up comes from `dos_signal_server` in its half-second steps |
| For comparison: the death message | 1.3 to 1.5 ms later |

Let the child signal the parent as its first action, and wait for this signal; a child that can signal has already passed the entry into the list. When you need a result or a fast answer, use the death message, which works in both versions. If you use both, still take the message from the port before you leave. When the child is no longer found, the message may not have arrived, because it comes five steps later.

---

## Asynchronous I/O

`AsyncIO()` reads, writes or copies in the background and reports by message, hook, flag or counter. There is no asynchronous path into the file system behind it, only a process that calls `Read()` and `Write()` for you:[^async]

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

**There is one process per file handle**; for a copy it belongs to the *write* handle. Requests for the same handle are served in order and never overlap. Four requests of 1 MiB for one file came back in the order in which they were sent, all from one process.

**The process stays** until the file is closed or a request is aborted, and then sleeps for another 500 ticks (10 s; a tick of DOS is 1/50 s) before it frees its port. It was still in the process list 10.1 s after `Close()`. Copy a thousand small files this way, and you have a thousand sleeping processes for a while. You also pay for creating each of them: twenty files of 4 KiB on `RAM:` took 4.8 ms with `Write()` and 65 ms with `AsyncIOTags()` in the emulator.

**The counter goes down late.** `AIO_NotifyCounter` is decremented when your reply has arrived at the process, not when the I/O has ended. With the first of four messages in hand, but not yet replied, it still showed 4.

### Abort

`AIO_AbortFileHandle` sets a flag in the port of the process and forgets the port, so the next request starts a new process. The call returns "true" and sets `IoErr()` to 304 (`ERROR_BREAK`). For a handle without such a process it returns `FALSE` with the same error code.

The flag is read between two steps, not during one. Here four requests are in the queue and the second one is running:[^abort]

```text
abort at 304 ms ret -1 ioerr 304
req 0 at 304 ms result 65536 ioerr 0
req 1 at 405 ms result 65536 ioerr 0
req 2 at 406 ms result -1 ioerr 304
req 3 at 406 ms result -1 ioerr 304
```

Every request is reported, the aborted ones too, so collect the notifications after an abort exactly as after a success.

`Close()` on a handle with running requests sends the same abort and then closes the file **at once**. Nothing in the code waits for the process, which may be inside `Write()` with this handle. The autodoc forbids it, for good reason; we did not try what happens.

---

## Complete Example

The program copies a file with `AsyncIOTags()` while a child adds up the bytes of the source. It shows the version check, the start signal that makes `CheckForChildExit()` reliable, the abort with Ctrl-C and the order of the cleanup. The interfaces come from `-lauto`.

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

On the two versions it prints:[^example]

```text
> asynccopy SYS:Kickstart/kernel.debug          (54.112)
copied 1247240 bytes, error 0
child had ended before, sum 0x051adae6 over 1247240 bytes

> asynccopy                                      (53.158)
needs dos.library 54.107, this is 53.158
```

The buffer, the port and both file handles must live until the message has arrived, so there is no way out of `copy()` before that, and the files are closed only after the last request has been answered. `job` may be on the stack of `main()` only because the loop with `CheckForChildExit()` stands before every return that follows the creation of the child. Do not drop the version check either: in 53.158 the slot of `AsyncIO()` exists and leads to a stub.

---

## Where the Whole System Can Stop

At a few points of dos.library one process can block all the others. The table is read from the code of 54.112; we did not provoke any of these cases.

| Process stops or dies | What hangs then | How it looks |
|---|---|---|
| while holding the DosList | every path with a device, volume or assign name that must be looked up | programs stop in `Open()` or `Lock()`; those that only calculate continue |
| in a hook of `ProcessScan()` | every start and every end of a process | the shell accepts a command and nothing happens |
| in a hook for file notification | all file notifications, since the hook runs in `dos_filedir_notify` | preferences are saved, but nobody reacts |
| a handler that does not reply | each program that uses this one volume | waits without a time limit in `DoPkt()` |
| between steps 4 and 9 of the cleanup | the parent, if it waits for the message | the process is missing in the list, but its task exists |

Exec does not release the semaphores of a dead task. When a child took a semaphore and ended, `AttemptSemaphore()` failed from then on, and the owner field still held the address of the task that no longer existed.[^dead] On a hung machine, look at what the stopped tasks wait for. Many tasks that wait for the same semaphore point to the first row, and the owner in that semaphore is the culprit, if its task still exists.

How to find them from outside is described in two other articles. [From a Waiting Task to the Owner of the Lock](../13_diagnostics/live_inspection.md#from-a-waiting-task-to-the-owner-of-the-lock) follows the wait request on the stack of a waiting task to the semaphore and reads `ss_Owner` there; it needs no knowledge of where the semaphore lies. That matters here, because the semaphore of the DosList is one of the private ones: it has no name and appears in no public list, and its offset in the base of dos.library is **not recorded here**: no header documents it, and it was not written down for the examined versions. That the waiters came through `LockDosList()` is seen from their return addresses, which lie inside dos.library. [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md#class-g-new-programs-do-not-start) has cheap tests from inside the system (`AttemptLockDosList()`, `AttemptSemaphoreShared()` on `DosCliProc`), and [Program Start](../04_executables/program_start.md#where-a-start-can-block) lists the stations at which the start of a program waits when one of these rows applies.

---

## Best Practices

1. Take the death message as the normal way to learn of the end of a child.
2. Before 54.120, do not call `WaitForChildExit()`; poll with `CheckForChildExit()` after a start signal.
3. Check the version of dos.library before you call `AsyncIOTags()`: in 53.158 it is a stub.
4. Read volumes from `DOS_VOLUMELIST`; hold `LockDosList()` only for a few instructions.
5. After a change signal, compare the whole list, because one signal stands for many changes.
6. Keep hooks for processes and notifications short, without waiting.
7. Collect the message of every asynchronous request, also after an abort, and only then close the file.

---

## Pitfalls

### 1. The Unborn Child: Waiting Directly After Creating

```c fragment
/* WRONG: excerpt. In 54.112 this returns at once, and the child still runs */
IDOS->CreateNewProcTags(NP_Start, worker, NP_Child, TRUE, TAG_END);
IDOS->WaitForChildExit(0);
FreeEverything();
```

**Why it fails**: the child is not in the list yet.

```c fragment
/* RIGHT: excerpt. The child signals first, so it is in the list */
IDOS->CreateNewProcTags(NP_Start, worker, NP_Child, TRUE, TAG_END);
IExec->Wait(started);
while (IDOS->CheckForChildExit(0))
    IDOS->Delay(5);
FreeEverything();
```

A [death message](processes.md#basic-use) does the same without a loop.

### 2. The Locked Question: DOS Calls Under the DosList Lock

```c fragment
/* WRONG: excerpt */
struct DosList *dl = IDOS->LockDosList(LDF_VOLUMES | LDF_READ);
while ((dl = IDOS->NextDosEntry(dl, LDF_VOLUMES)) != NULL)
    ShowFreeSpace(dl);          /* calls Lock() and GetDiskInfoTags() */
IDOS->UnLockDosList(LDF_VOLUMES | LDF_READ);
```

**Why it fails**: the call goes to a file system. If this file system is just now trying to change the list, both wait for each other.

```c fragment
/* RIGHT: excerpt. A snapshot needs no lock */
struct List *volumes = IDOS->AllocDosObjectTags(DOS_VOLUMELIST,
    ADO_Type, LDF_VOLUMES, ADO_AddColon, TRUE, TAG_END);
if (volumes != NULL) {
    for (struct Node *n = IExec->GetHead(volumes); n != NULL; n = IExec->GetSucc(n))
        ShowFreeSpace(n->ln_Name);
    IDOS->FreeDosObject(DOS_VOLUMELIST, volumes);
}
```

Or copy the names, unlock, then ask.

### 3. The Kept Message: Freeing an AsyncInfoMsg, or Keeping It

```c fragment
/* WRONG: excerpt */
IExec->ReplyMsg(&aim->Msg);
if (aim->Result < 0)                    /* the message is gone already */
    ShowError(aim->IoErr);

/* RIGHT: copy, reply, do not touch it again */
int64 result = aim->Result;
int32 error  = aim->IoErr;
IExec->ReplyMsg(&aim->Msg);
```

**Why it fails**: the message belongs to an item pool of dos.library. After `ReplyMsg()` it is gone. Without the reply the process never ends.

### 4. The Moved Position: Two Requests on One File Handle

```c fragment
/* WRONG: excerpt. Both requests may read at the second position */
IDOS->ChangeFilePosition(fh, first, OFFSET_BEGINNING);
IDOS->AsyncIOTags(AIO_ReadFileHandle, fh, /* ... */ TAG_END);
IDOS->ChangeFilePosition(fh, second, OFFSET_BEGINNING);
IDOS->AsyncIOTags(AIO_ReadFileHandle, fh, /* ... */ TAG_END);
```

**Why it fails**: the requests carry no position. They are executed later, at the position that the handle has then.

**Right**: one handle per position, or the next request after the message of the previous one.

### 5. The Lost Buffer: a Request Into a Local Array

```c fragment
/* WRONG: excerpt */
static void start(BPTR fh, struct MsgPort *port)
{
    uint8 block[4096];
    IDOS->AsyncIOTags(AIO_ReadFileHandle, fh, AIO_Buffer, block,
                      AIO_Length, sizeof(block), AIO_NotifyPort, port, TAG_END);
}                                       /* block is gone, the request runs */
```

**Why it fails**: the process writes into the memory of whatever function runs next.

**Right**: allocate the buffer, or stay in the function until the notification.

---

## Compared With Other Systems

| AmigaOS 4 | AmigaOS 3.x | Linux | Where the comparison ends[^others] |
|---|---|---|---|
| DosList, `LockDosList()` | the same call | mount table | every path lookup may need the lock, and it includes `Forbid()` |
| process list, `ProcessScan()` | shell processes only: `MaxCli()`, `FindCliProc()` | `/proc` | knows no zombies: who has left the list leaves no result behind |
| `WaitForChildExit()` | none | `waitpid()` | before 54.120 not free of races, and without a result |
| death message | own handshake | `SIGCHLD` with `waitpid()` | delivers the result by itself |
| `AsyncIO()` | none; `SendPkt()` sends a packet without waiting | a thread with a queue, not `io_uring` | makes a program responsive, but does not raise the throughput of a file system by overlapping requests |
| `dos_signal_server` and the others | – | kernel threads | ordinary processes, which a busy task of higher priority can starve |

Coming from 3.x, you may take the DosList lock for a mere semaphore. It was more there too: `LockDosList()` also called `Forbid()`, for the sake of programs from the time of 1.3. OS 4 has kept that, and every path lookup may need the semaphore, so hold it only briefly.

The last row has a practical effect. `dos_signal_server` runs at −5, so we expect no change reports at all while a program calculates at priority 0.

---

## What Is Not Known

What `Close()` with a running request finally does to the asynchronous process is open, and so is whether later versions report the result of a change made by `dos_nbmd_process`. Of 54.121 and newer we checked only that 54.136 waits correctly directly after `CreateNewProcTags()` ([Processes](processes.md#how-a-process-ends)). That the gap is closed in 54.120 is the word of the autodoc.

---

## References

- SDK 54.25: `dos/dos.h`, `dos/dosextens.h` (`struct Process`, `struct AsyncInfoMsg`, `PRB_…`, `LDF_…`), `dos/dostags.h`
- AutoDocs: `dos.doc` (`AsyncIO`, `WaitForChildExit`, `CheckForChildExit`, `CreateNewProc`, `NonBlockingModifyDosEntry`, `LockDosList`, `AttemptLockDosList`, `NotifyDosListChange`, `ProcessScan`), `dos.dospackets.doc` (`ACTION_COLLECT`, `ACTION_SHUTDOWN`)
- Disassembly of dos.library 54.112 (4.1.2021): functions `init_doslibrary_PPC`, `internalLockDosList`, `J_NonBlockingModifyDosEntry`, `NBMD_process`, `Async_signal_server_process`, `LockCollectorProcess`, `Begin_Process`, `CleanupProcess`, `J_WaitForChildExit`, `J_AsyncIO`, `asyncio_process`, `J_Close`

## See Also

- [Processes](processes.md)
- [Handlers and File Systems](handlers_and_filesystems.md)
- [dos.library Overview](dos_overview.md)
- [Synchronization](../03_exec/synchronization.md)
- [Known Defects](../13_diagnostics/known_defects.md)
- [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md)
- [Live Inspection](../13_diagnostics/live_inspection.md)
- [Program Start](../04_executables/program_start.md)

[^opening]: Result observed with dos.library 54.112 and exec 54.30. What this article says about the inner workings of the library is read from the disassembly of 54.112, which still contains its symbol names; the same binary runs on real machines. Behavior and times were measured on the emulated AmigaOne X5000 with 54.112 and with 53.158 (exec 53.89), so the times are those of the emulator.
[^init]: Function `init_doslibrary_PPC`. The process IDs were the same on running systems with 53.158 and 54.112.
[^servers]: Names, priorities and flags seen in the process list of both versions; the work of each server from its code. That hand-made packets go unnoticed is our conclusion.
[^doslist]: The quotation is from `dos.doc/NonBlockingModifyDosEntry`, the two steps from `internalLockDosList`. On both versions the nesting counter of exec was −1 before the call, 0 after it, and −1 after `UnLockDosList()`. The two lock functions were compared while a second process held a read lock: `AttemptLockDosList(LDF_ALL | LDF_READ)` returned `NULL`. The snapshot: `dos/dos.h`.
[^nbmd]: `J_NonBlockingModifyDosEntry` and `NBMD_process` in 54.112; both times measured.
[^signals]: The delay is in `Async_signal_server_process`. The log is from 54.112; 53.158 gave the same pattern.
[^life]: This section: `Begin_Process` and `CleanupProcess` in 54.112.
[^six]: Measured on both versions; the pauses are in the code of `CleanupProcess`.
[^wfce]: Code of 54.112; the restricted argument from `dos.doc/WaitForChildExit`.
[^gap]: Measured on the emulated Pegasos II and Sam460ex with dos.library 54.112, same result on both; pause and sleep are from the code. In a second series on three machines, eight of nine calls hung in this way. The change signal probably gets lost inside `Delay()`, which is our conclusion. The autodoc describes the gap in the BUGS section of `WaitForChildExit`.
[^early]: `dos.doc/CreateNewProc` for the change in 54.121; the times are measured.
[^async]: `J_AsyncIO`, `asyncio_process` and `J_Close` in 54.112. Order, life time and counter were also observed on the running system.
[^abort]: The log is from 54.112; the return values are also visible in the code.
[^example]: Run on the emulated X5000 with 54.112 and 53.158.
[^dead]: Tried on both versions.
[^others]: For 3.x: [dos.library autodocs of 3.x](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node0138.html) (`LockDosList`, `MaxCli`, `FindCliProc`, `SendPkt`) and the comments in [`dos/dostags.h`](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node0658.html), where notification of a death is "not functional yet". For Linux: [proc_pid_mountinfo(5)](https://man7.org/linux/man-pages/man5/proc_pid_mountinfo.5.html), [wait(2)](https://man7.org/linux/man-pages/man2/wait.2.html), [io_uring(7)](https://man7.org/linux/man-pages/man7/io_uring.7.html) and the source of [kernel threads](https://github.com/torvalds/linux/blob/master/kernel/kthread.c).
