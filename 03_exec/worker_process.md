[← Home](../README.md) · [Exec](README.md)

# A Worker Process with a Port — Start Handshake, Jobs by Message, Death Message

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 FE (dos.library 53.x and 54.x); the death message needs V51.55

## Overview

A program that wants a helper has two choices: a plain task or a process. The exec articles show the mechanics with a task, because a task needs nothing but exec. For real work the advice is the opposite: [create a process](tasks_and_scheduling.md#task-or-process), because only a process may use files, the console and most libraries, and because dos.library tells the parent reliably when a child process has ended.

This guide joins the pieces that are otherwise in three articles: the helper is a **process**, it owns a **message port** and receives its jobs as messages, the parent learns that the port exists through a **start handshake**, and it learns that the helper is gone through a **death message**. With the death message the delicate last step of the task examples, `Forbid()` before the final `Signal()`, is not needed.

You should know what a message and a port are ([Messages and Signals](messages_and_signals.md)) and what `CreateNewProcTags()` does ([Processes](../05_dos/processes.md)).

---

## The Protocol

Four kinds of message arrive at the one port of the parent, and the parent tells them apart by their address:

```mermaid
sequenceDiagram
    participant P as Parent
    participant D as dos.library
    participant C as Child process
    P->>D: CreateNewProcTags(NP_EntryData, NP_NotifyOnDeathMessage)
    D->>C: start
    C->>C: create own port
    C->>P: ready message, with the address of the port
    P->>C: job message
    C-->>P: reply, with the result
    P->>C: quit message
    C-->>P: reply
    C->>C: free port, return from entry function
    D-->>P: death message with return code
    Note over P: only now free the shared memory and leave
```

| Message | Sent by | Meaning for the parent |
|---|---|---|
| ready | the child, with `PutMsg()` | the child runs; `child_port` is valid, or `NULL` if the child could not create its port |
| job | the parent; comes back by `ReplyMsg()` | the result is in the message |
| quit | the parent; comes back by `ReplyMsg()` | the child has seen it. **Send nothing after it**: the child frees its port next |
| death message | dos.library, by `ReplyMsg()` | the child no longer exists. Return code and `IoErr()` are in the message |

Three rules make the protocol safe:

1. **The port of the child belongs to the child.** A port signals the task that created it, so the child must create it, not the parent. That is why the parent needs the handshake to learn its address.[^port]
2. **Everything both sides touch is shared memory.** The start data and the messages are allocated with `MEMF_SHARED`, not kept in `malloc()` memory or on a stack.
3. **The parent's loop has one exit: the death message.** It arrives when the child returns normally, and also when the child fails early. Until then the parent must not free the shared block and must not leave `main()`.

---

## Complete Example

The child counts prime numbers on request. `IExec` and `IDOS` come from the startup code; the child uses only these two and no C library function.

```c
#include <dos/dos.h>
#include <dos/dostags.h>
#include <proto/dos.h>
#include <proto/exec.h>

enum { CMD_COUNT, CMD_QUIT };

struct Job
{
    struct Message msg;
    uint32         command;
    uint32         limit;            /* input  */
    uint32         primes;           /* output */
};

struct Shared                        /* one MEMF_SHARED block, owned by the parent */
{
    struct DeathMessage death;       /* replied by DOS when the child has ended */
    struct Message      ready;       /* sent by the child when its port exists */
    struct MsgPort     *parent_port;
    struct MsgPort     *child_port;  /* set by the child; NULL: no port */
    struct Job          job;
    struct Job          quit;
};

static int32 child(STRPTR args, int32 length, struct ExecBase *sysbase)
{
    struct Shared  *sh   = (struct Shared *)IDOS->GetEntryData();
    struct MsgPort *port = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);
    struct Job     *job;
    BOOL            quit = FALSE;

    /* Handshake: tell the parent where the port is, or that there is none */
    sh->child_port = port;
    IExec->PutMsg(sh->parent_port, &sh->ready);
    if (port == NULL)
        return RETURN_FAIL;          /* the death message follows */

    while (!quit)
    {
        IExec->WaitPort(port);
        while ((job = (struct Job *)IExec->GetMsg(port)) != NULL)
        {
            if (job->command == CMD_QUIT)
            {
                quit = TRUE;         /* but answer what is still queued */
            }
            else
            {
                uint32 n, d, count = 0;

                for (n = 2; n < job->limit; n++)
                {
                    for (d = 2; d * d <= n; d++)
                        if (n % d == 0)
                            break;
                    if (d * d > n)
                        count++;
                }
                job->primes = count;
            }
            IExec->ReplyMsg(&job->msg);
        }
    }

    IExec->FreeSysObject(ASOT_PORT, port);
    return RETURN_OK;                /* DOS replies the death message after this */
}

int main(void)
{
    struct MsgPort *port = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);
    struct Shared  *sh   = IExec->AllocVecTags(sizeof(*sh),
                               AVT_Type, MEMF_SHARED,
                               AVT_ClearWithValue, 0,
                               TAG_DONE);
    BOOL alive = FALSE;
    int  rc    = RETURN_FAIL;

    if (port != NULL && sh != NULL)
    {
        sh->parent_port = port;
        sh->death.dm_Msg.mn_ReplyPort = port;
        sh->death.dm_Msg.mn_Length    = sizeof(struct DeathMessage);

        sh->job.msg.mn_ReplyPort  = port;
        sh->job.msg.mn_Length     = sizeof(struct Job);
        sh->job.command           = CMD_COUNT;
        sh->job.limit             = 20000;

        sh->quit.msg.mn_ReplyPort = port;
        sh->quit.msg.mn_Length    = sizeof(struct Job);
        sh->quit.command          = CMD_QUIT;

        if (IDOS->CreateNewProcTags(
                NP_Start,                child,
                NP_Name,                 "example.worker",
                NP_Child,                TRUE,
                NP_EntryData,            sh,
                NP_Priority,             -1,
                NP_StackSize,            65536,
                NP_NotifyOnDeathMessage, &sh->death,
                TAG_DONE) != NULL)
            alive = TRUE;
        else
            IDOS->PrintFault(IDOS->IoErr(), "worker");

        while (alive)                /* one way out: the death message */
        {
            struct Message *m;

            IExec->WaitPort(port);
            while ((m = IExec->GetMsg(port)) != NULL)
            {
                if (m == &sh->death.dm_Msg)
                {
                    IDOS->Printf("worker ended with result %ld\n",
                                 sh->death.dm_ReturnCode);
                    alive = FALSE;
                }
                else if (m == &sh->ready)
                {
                    if (sh->child_port != NULL)
                        IExec->PutMsg(sh->child_port, &sh->job.msg);
                    /* else: the child returns; wait for the death message */
                }
                else if (m == &sh->job.msg)
                {
                    IDOS->Printf("%lu primes below %lu\n",
                                 sh->job.primes, sh->job.limit);
                    rc = RETURN_OK;
                    IExec->PutMsg(sh->child_port, &sh->quit.msg);
                    /* nothing may be sent to the child after this */
                }
                /* else: the reply of the quit message */
            }
        }
    }

    /* Both calls accept NULL */
    IExec->FreeVec(sh);
    IExec->FreeSysObject(ASOT_PORT, port);
    return rc;
}
```

Compiles; not run. From the task example in [Tasks and Scheduling](tasks_and_scheduling.md#complete-example-a-worker-that-ends-safely), which was run, the expected first line is `2262 primes below 20000`.

What each side may rely on:

- The function named by `NP_Start` has the prototype of a program's `_start()`: the argument string (`NULL` here, because no `NP_Arguments` is given), its length, and the exec base. The example uses none of them.
- The child reads its start data with `GetEntryData()` (V51.73), which returns the value of `NP_EntryData`.[^entry]
- The child prints nothing, and it could not: without `NP_Input` and `NP_Output` DOS opens `NIL:` for both and closes them at the end, and the error stream is empty. A child that must print gets a file handle of its own through `NP_Output`; the autodoc forbids sharing the parent's input handle.[^streams]
- dos.library fills `dm_ReturnCode` and `dm_Result2` only if `mn_Length` of the death message is at least `sizeof(struct DeathMessage)`; otherwise it only replies.[^death]
- `NP_Child, TRUE` makes DOS hold the parent back at its end until the children are gone, so the code of `child()` stays loaded. It does not replace the loop: the C library of the parent cleans up before that, see [What NP_Child Does and Does Not Do](../05_dos/processes.md#what-np_child-does-and-does-not-do).[^child]
- The death message also arrives when the child crashes and the crash handler removes the process. If the user leaves the crash window open, the parent waits; see [Six Ways to Learn of the End](../05_dos/processes.md#six-ways-to-learn-of-the-end).

The example leaves out a time limit and Ctrl-C. To add them, wait with `Wait()` for the port bit and `SIGBREAKF_CTRL_C` in place of `WaitPort()`, and on a break send the quit message if it is not on its way yet; the loop still ends only with the death message.

---

## When to Use This Form, and When Not

| Situation | Use |
|---|---|
| A helper that lives as long as the program and gets several jobs | this form |
| A helper for one job with a result | no port for the child: put the job data behind the death message, as the [worker pool](../05_dos/processes.md#complete-example-a-worker-pool) does |
| A helper that never calls dos.library and serves a device or a timer | a task, see [Tasks and Scheduling](tasks_and_scheduling.md) and the server task in [Messages and Signals](messages_and_signals.md#complete-example-a-server-task-with-an-orderly-end) |
| Another program must run | `SystemTags()`, see [Starting Programs](../05_dos/starting_programs.md) |

---

## Best Practices

1. Let the child create its own port, and hand its address over in a ready message.
2. Allocate everything that crosses between the two with `MEMF_SHARED`.
3. Recognize incoming messages by address or by a field of your own, not by arrival order.
4. Send the quit message last, and nothing after it.
5. Leave the parent's loop only on the death message.
6. Return from the entry function in the child; never call `exit()` there.
7. Give the child a priority below the parent's if it computes.

---

## Pitfalls

### 1. The Port Made by the Parent

```c fragment
/* Wrong: the parent creates the port that the child is to wait on */
sh->child_port = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);
IDOS->CreateNewProcTags(NP_Start, child, NP_EntryData, sh, TAG_DONE);
```

A port wakes the task named in `mp_SigTask`, and `AllocSysObjectTags()` enters the caller there. Messages for the child would signal the parent, and the child would sleep in `WaitPort()` forever. Create the port in the child, as the example does.

### 2. Leaving on the Reply of the Quit Message

```c fragment
/* Wrong: the child is still running when this loop ends */
else if (m == &sh->quit.msg)
    alive = FALSE;
```

The reply says that the child has read the message. It still has to free its port and return, and it does that in code and with data of the parent. Freeing the shared block or leaving `main()` now pulls both away under it. The death message is the only proof that the child is gone.

### 3. The Start Data on the Stack

```c fragment
/* Wrong by the contract: private memory handed to another process */
struct Shared sh = { 0 };
```

It works on the examined systems, where all tasks see all memory. The contract says that a stack and `MEMF_PRIVATE` memory belong to one task; see [Memory](memory.md#malloc-and-allocvectags). Shared memory costs one call.

---

## References

- SDK 54.25: `dos/dostags.h`, `dos/dos.h` (`struct DeathMessage`), `interfaces/dos.h`, `exec/ports.h`
- SDK 54.25 autodocs: `dos.doc` (`CreateNewProc`, `GetEntryData`), `exec.doc` (`AllocSysObject`, `FreeSysObject`, `PutMsg`, `ReplyMsg`)

## See Also

- [Tasks and Scheduling](tasks_and_scheduling.md)
- [Messages and Signals](messages_and_signals.md)
- [Processes](../05_dos/processes.md)
- [Memory](memory.md)
- [Synchronization](synchronization.md)

[^entry]: `dos.doc/GetEntryData` and the comment at `NP_EntryData` in `dos/dostags.h`.
[^streams]: `dos.doc/CreateNewProc`: the prototype under `NP_Start`, the defaults under `NP_Input`, `NP_Output`, `NP_Error`, `NP_CloseInput` and `NP_CloseOutput`, and the warning about a shared input handle.
[^death]: `dos.doc/CreateNewProc`, tag `NP_NotifyOnDeathMessage`; the version V51.55 is given there, while the comment in `dos/dostags.h` says V51.53. Both are older than any 4.1 release. That `FreeVec()` and `FreeSysObject()` accept `NULL` stands in their entries of `exec.doc`.
[^port]: `exec.doc/ASOT_PORT`: a signal is allocated and the calling task becomes the target unless `ASOPORT_Target` names another one; see [Messages and Signals](messages_and_signals.md#creating-and-freeing-a-port).
[^child]: The effect of `NP_Child` and its limits are documented with their sources in [Processes](../05_dos/processes.md#what-np_child-does-and-does-not-do); the tag itself: `dos/dostags.h`.
