[← Home](../README.md) · [Exec](README.md)

# Messages and Signals — Ports, Ownership, What PutMsg() Really Does

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE (exec 53.x); measured and disassembled with exec 53.89; single points repeated with 54.30 and 54.57 are marked

## Overview

A server task calls `Wait()` for its port, takes one message with `GetMsg()`, answers it and waits again. With one client it works. With two clients it sometimes stops: a message sits in the port and the server sleeps. Two `PutMsg()` calls had set the same signal bit, and a bit can be set only once. `Wait()` cleared it, one message was fetched, and nothing announces the second. If a third message arrives, the server fetches the second and is again one behind.

The cause is that AmigaOS has two mechanisms where other systems have one. A **signal** is one bit in a task: "something happened", with no count and no data. A **message port** is a list plus an instruction what to do on arrival, normally "set this signal". The list carries the data and never loses anything; the signal only ends the sleep. Every rule in this article follows from that separation.

A message is not copied. `PutMsg()` links the sender's own memory into the receiver's list `[AutoDoc]` `exec.doc/PutMsg`. That makes it fast and independent of size, and it makes **ownership** the real protocol: from `PutMsg()` to the reply the memory belongs to the receiver, although nothing prevents the sender from writing to it.

For programs this subsystem is equivalent to AmigaOS 3.x. The structures, the function names and the meaning of the calls are the same; see [What Changed Since 3.x](#what-changed-since-3x) for the exceptions. The same mechanism carries device I/O ([Device Model](../09_devices/device_model.md)), window events and DOS traffic.

---

## Signals

Each task has 32 signal bits. Four masks in `struct Task` describe them:

| Field | Meaning | Written by |
|---|---|---|
| `tc_SigAlloc` | bits in use | `AllocSignal()`, `FreeSignal()` |
| `tc_SigRecvd` | bits that have arrived and were not consumed | `Signal()`, `Wait()`, `SetSignal()` |
| `tc_SigWait` | bits the task is waiting for | `Wait()` |
| `tc_SigExcept` | bits that start an exception handler instead | `SetExcept()` |

The low 16 bits belong to the system. A new process has `tc_SigAlloc` = `0x0000FFFF`, and `AllocSignal(-1)` then returned 31, 30, 29 and so on down to 16, sixteen signals in total `[Live]`. The named bits in the header are `[SDK]` `exec/tasks.h`, `dos/dos.h`:

| Bit | Name | Used for |
|---|---|---|
| 0 | `SIGB_ABORT` | |
| 1 | `SIGB_CHILD` | |
| 4 | `SIGB_SINGLE`, `SIGB_BLIT` | semaphores, mutexes: see [Synchronization](synchronization.md) |
| 5 | `SIGB_INTUITION` | |
| 7 | `SIGB_NET` | |
| 8 | `SIGB_DOS` | the process message port, `pr_MsgPort` `[Live]` |
| 12–15 | `SIGBREAKB_CTRL_C` to `SIGBREAKB_CTRL_F` | break signals of the shell |

(Bit numbers as in `1 << n`, bit 0 is the least significant.)

### What Signal() does

`[RE]` exec 53.89 kernel.debug:

1. `Disable()`.
2. `tc_SigRecvd |= signals`.
3. If one of the bits is in `tc_SigExcept`, mark the task for its exception handler.
4. If the task is in `TS_WAIT` and one of the bits is in `tc_SigWait`, move it from the waiting list to the ready list, behind tasks of equal priority.
5. If it is now the first ready task, set the "reschedule pending" bit in `SysFlags`.
6. `Enable()`. This call sees the pending bit and switches tasks.

So `Signal()` to a waiting task of higher priority does not return until that task has run and waits again. Within `Forbid()`, `Disable()` or an interrupt handler the switch is postponed until the last of these ends. Measured behavior is in [Tasks and Scheduling](tasks_and_scheduling.md#how-the-next-task-is-chosen).

### What Wait() does

1. Interrupts off, `tc_SigWait = mask`.
2. If `tc_SigRecvd & mask` is not zero, go to step 5 at once. There is no task switch.
3. Save the `Forbid()` and `Disable()` counters of this task, set both to "enabled", put the task into the waiting list and switch to the next ready task.
4. When the task runs again, restore the counters and test again.
5. Clear the bits that are returned, and only those. Bits outside the mask stay pending `[RE]`.

Step 3 is why `Wait()` breaks a `Forbid()`. The protection is gone while the task sleeps and is back when `Wait()` returns.

The order of steps 1 and 2 closes the classic race: a signal that arrives before `Wait()` is not lost, because it is already in `tc_SigRecvd`. Condition variables without a predicate do not have this property.

---

## Message Ports

```c sdk=exec/ports.h
struct MsgPort
{
    struct Node mp_Node;
    uint8       mp_Flags;
    uint8       mp_SigBit;  /* signal bit number */
    APTR        mp_SigTask; /* object to be signalled */
    struct List mp_MsgList; /* message linked list  */
};
```

```c sdk=exec/ports.h
struct Message
{
    struct Node      mn_Node;
    struct MsgPort * mn_ReplyPort; /* message reply port */
    uint16           mn_Length;
};
```

`mn_Length` is the total length in bytes, header included. Being 16 bits wide, it limits a message to 65,535 bytes; larger data goes behind a pointer.

The low two bits of `mp_Flags` select the arrival action:

| Action | `mp_SigTask` points to | `PutMsg()` does | Use |
|---|---|---|---|
| `PA_SIGNAL` | a task | `Signal(task, 1 << mp_SigBit)` | normal case |
| `PA_SOFTINT` | a `struct Interrupt` | `Cause(interrupt)` | handle the message at once, without a task switch |
| `PA_IGNORE` | – | nothing | a queue that somebody polls |

Create both objects with `AllocSysObjectTags()`. The defaults do what most programs want `[AutoDoc]` `exec.doc/ASOT_PORT`, `exec.doc/ASOT_MESSAGE`:

- `ASOT_PORT` allocates a signal bit and enters the calling task as target. So **the task that waits must be the task that creates the port.**
- A port with `ASOPORT_Name` is public unless `ASOPORT_Public` says otherwise. Two ports with the same name can exist: the second allocation succeeded and `FindPort()` returned the first `[Live]` exec 53.89, 54.30, 54.57.
- `ASOT_MESSAGE` with `ASOMSG_Size` allocates room for your data behind the header and sets `mn_Length`. The memory is `MEMF_SHARED`. If an interrupt touches the message, the autodoc suggests `MEMF_PUBLIC` instead (tag `ASO_MemoryOvr`).
- `FreeSysObject()` accepts `NULL`, removes a public port from the list and frees the signal. It must therefore run in the task that created the port, as `FreeSignal()` must `[AutoDoc]` `exec.doc/FreeSignal`. It does not reply messages that are still queued: one that was in the port stayed in the state `NT_MESSAGE` and never came back `[Live]`.

### What PutMsg(), GetMsg() and ReplyMsg() do

```mermaid
sequenceDiagram
    participant C as Client task
    participant P as Server port
    participant S as Server task
    participant R as Reply port
    C->>P: PutMsg(): type = NT_MESSAGE, AddTail
    P-->>S: Signal(1 << mp_SigBit)
    Note over C,S: message memory belongs to the server
    S->>P: GetMsg(): RemHead, repeat until NULL
    S->>S: work, write the result into the message
    S->>R: ReplyMsg(): type = NT_REPLYMSG, AddTail
    R-->>C: Signal(1 << mp_SigBit)
    Note over C,S: message memory belongs to the client
    C->>R: GetMsg()
```

The kernel code is short `[RE]` exec 53.89:

- **`PutMsg()`**: `Disable()`, set `ln_Type` to `NT_MESSAGE`, `AddTail()`, perform the arrival action, `Enable()`. If `mp_SigTask` is `NULL` there is no action, whatever the flags say.
- **`GetMsg()`**: `Disable()`, `RemHead()`, `Enable()`. It does not touch the signal. After the message had been taken out, the signal bit was still set `[Live]`.
- **`ReplyMsg()`**: the same routine as `PutMsg()`, with `mn_ReplyPort` as destination and the type `NT_REPLYMSG`. If `mn_ReplyPort` is `NULL`, it writes the type `NT_FREEMSG` and does nothing else. The memory is not freed, and nobody is informed.
- **`WaitPort()`**: while the list is empty, `Wait(1 << mp_SigBit)`. It returns the first message **without removing it**.

Two consequences:

- Everything happens in the caller's context, and there is no kernel buffer that could be full. A sender never blocks. A slow receiver shows as growing memory use at the sender's side, not as an error.
- Because the list is protected by `Disable()`, `PutMsg()`, `GetMsg()` and `ReplyMsg()` work from interrupt handlers. The autodoc says it for `Signal()` and `ReplyMsg()`; `Wait()` and `WaitPort()` are forbidden there `[AutoDoc]`.

### Cost

Emulated X5000, debug kernel. The relations are useful, the absolute times are not those of an X5000 `[Live, emulated]`:

| Operation | Time |
|---|---|
| `Forbid()` and `Permit()` | 35 ns |
| `Disable()` and `Enable()` | 621 ns |
| `Signal()` to itself | 659 ns |
| `Signal()` and `Wait()` for a bit that is already set | 1237 ns |
| `PutMsg()` and `GetMsg()`, `PA_IGNORE` | 1537 ns |
| `PutMsg()` and `GetMsg()`, own port, `PA_SIGNAL` | 1954 ns |

Nearly all of it is `Disable()` and `Enable()`, which enter supervisor mode; see [Synchronization](synchronization.md). The size of the message plays no role.

---

## Ownership

| Moment | Owner | The other side may |
|---|---|---|
| after allocation | sender | not know the address |
| `PutMsg()` returned | receiver | sender: nothing, not even read |
| `GetMsg()` returned | receiver | – |
| `ReplyMsg()` called | sender | receiver: nothing, also not between the call and its return |
| reply taken with `GetMsg()` | sender | – |

"After `PutMsg()` returned" is already too late to look. A receiver of higher priority has then finished: with a `PA_SOFTINT` port the message had been processed **and** replied before `PutMsg()` returned `[Live]`. Set every field first, then send.

`ln_Type` shows the state, but it is a debugging aid and not a lock. After `GetMsg()` the type is still `NT_MESSAGE`.

There is no garbage collection for messages in flight. If the receiver ends without answering, the sender waits forever. If the sender ends first, the reply is written into freed memory. Both sides therefore need a rule for the end, and the next example is mostly about that rule.

---

## Complete Example: A Server Task With an Orderly End

The server creates its own port and passes the address back. The client sends three jobs and a quit message. The server answers the quit message last, after `Forbid()`: that reply is at the same time the notice that its code is no longer in use (the reason is in [Tasks and Scheduling](tasks_and_scheduling.md#1-signaled-means-gone)). `IExec` is set up by the startup code. Run on the emulated X5000 `[Live]`.

```c
#include <stdio.h>

#include <exec/exec.h>
#include <exec/exectags.h>
#include <proto/exec.h>

enum { OP_SQUARE, OP_QUIT };

struct Job
{
    struct Message msg;         /* must come first */
    uint32         op;
    uint32         value;       /* input */
    uint32         result;      /* output, valid after the reply */
};

struct Startup
{
    struct Task             *parent;
    uint32                   ready_mask;
    struct MsgPort *volatile port;      /* NULL: the worker failed */
};

static void worker(struct Startup *start)
{
    struct Job *job, *quit = NULL;

    /* The port signals the task that creates it, so the worker
       has to do this itself. */
    struct MsgPort *port = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);

    IExec->Forbid();
    start->port = port;
    IExec->Signal(start->parent, start->ready_mask);
    if (port == NULL)
        return;                         /* Forbid() until we are removed */
    IExec->Permit();
    /* "start" may be gone from here on. */

    while (quit == NULL) {
        IExec->WaitPort(port);
        while ((job = (struct Job *)IExec->GetMsg(port)) != NULL) {
            if (job->op == OP_QUIT) {
                quit = job;             /* answer it last */
                continue;
            }
            job->result = job->value * job->value;
            IExec->ReplyMsg(&job->msg);
            /* "job" belongs to the sender again. */
        }
    }

    IExec->FreeSysObject(ASOT_PORT, port);
    IExec->Forbid();                    /* no return to the parent ... */
    IExec->ReplyMsg(&quit->msg);        /* ... before this task is gone */
}

#define JOBS 3

int main(void)
{
    struct Startup start = { 0 };
    struct Job *job[JOBS + 1] = { NULL };
    struct MsgPort *reply;
    int8 sig = IExec->AllocSignal(-1);
    int i, pending = 0, rc = 20;

    reply = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);
    for (i = 0; i <= JOBS; i++)
        job[i] = IExec->AllocSysObjectTags(ASOT_MESSAGE,
            ASOMSG_Size, sizeof(struct Job),
            ASOMSG_ReplyPort, reply,
            TAG_DONE);

    if (sig == -1 || reply == NULL)
        goto out;
    for (i = 0; i <= JOBS; i++)
        if (job[i] == NULL)
            goto out;

    start.parent = IExec->FindTask(NULL);
    start.ready_mask = 1UL << sig;
    if (IExec->CreateTaskTags("example.server", 0, worker, 16384,
            AT_Param1, &start, TAG_DONE) == NULL)
        goto out;
    IExec->Wait(start.ready_mask);
    if (start.port == NULL)
        goto out;

    for (i = 0; i <= JOBS; i++) {
        job[i]->op = (i < JOBS) ? OP_SQUARE : OP_QUIT;
        job[i]->value = i + 10;
        IExec->PutMsg(start.port, &job[i]->msg);
        pending++;
    }

    while (pending > 0) {
        struct Job *done;

        IExec->WaitPort(reply);
        while ((done = (struct Job *)IExec->GetMsg(reply)) != NULL) {
            pending--;
            if (done->op == OP_SQUARE)
                printf("%lu * %lu = %lu\n", (unsigned long)done->value,
                       (unsigned long)done->value,
                       (unsigned long)done->result);
            else
                printf("worker has ended\n");
        }
    }
    rc = 0;

out:
    for (i = 0; i <= JOBS; i++)
        IExec->FreeSysObject(ASOT_MESSAGE, job[i]);
    IExec->FreeSysObject(ASOT_PORT, reply);
    if (sig != -1)
        IExec->FreeSignal(sig);
    return rc;
}
```

```text
10 * 10 = 100
11 * 11 = 121
12 * 12 = 144
worker has ended
```

What to copy from it:

- Two nested loops, the inner one until `GetMsg()` returns `NULL`.
- The client counts what is pending and does not free anything before the count is zero.
- The quit message goes through the same queue, so all jobs sent earlier are finished first.
- A sender that fails before the server exists goes to one cleanup point, where every pointer is either valid or `NULL`.

---

## Waiting for Several Sources

Collect the bits, wait once, then check **all** sources. This is the event loop of every AmigaOS program:

```c fragment
/* Excerpt: port, reply and handle() exist, error checks are left out */
uint32 pmask = 1UL << port->mp_SigBit;
uint32 rmask = 1UL << reply->mp_SigBit;
BOOL   run   = TRUE;

while (run) {
    uint32 got = IExec->Wait(pmask | rmask | SIGBREAKF_CTRL_C);
    struct Message *m;

    while ((m = IExec->GetMsg(port)) != NULL)
        handle(m);
    while ((m = IExec->GetMsg(reply)) != NULL)
        pending--;
    if (got & SIGBREAKF_CTRL_C)
        run = FALSE;                /* then drain what is pending */
}
```

Reading a port without testing its bit is harmless and saves mistakes. A break signal has no list behind it, so its bit must be tested. For a time limit add a timer request, see [timer.device](../09_devices/timer_device.md).

| Need | Use | Reason |
|---|---|---|
| "Look again", no data | `Signal()` with an allocated bit | cheapest; several events may merge into one |
| Every event counts, or has data | message port | the list does not merge |
| Request and answer | message with reply port | ownership returns with the reply |
| Reaction within an interrupt, no task switch | `PA_SOFTINT` port | the handler runs in supervisor mode with [strict limits](interrupts_and_exceptions.md) |
| Shared data, no transfer | mutex or semaphore | see [Synchronization](synchronization.md) |
| Bytes between two processes | a DOS pipe | messages need a common structure and common memory |

---

## Public Ports

`FindPort()` returns a pointer without any protection. The port can disappear in the next microsecond, so the search and the use must be one step:

```c fragment
/* Excerpt: "msg" is a complete message with a reply port */
IExec->Forbid();
struct MsgPort *p = IExec->FindPort("EXAMPLE.1");
if (p != NULL)
    IExec->PutMsg(p, msg);
IExec->Permit();
if (p == NULL)
    puts("server not running");
```

`Forbid()` is the documented rule here `[AutoDoc]` `exec.doc/FindPort`. To allow only one instance of a program, put the search and the creation of the port into one `Forbid()` section, because the system accepts duplicate names. `AllocSysObject()` may wait for memory, and waiting breaks `Forbid()`. So allocate the port with `ASOPORT_Public` set to `FALSE` first, then `Forbid()`, `FindPort()`, `AddPort()`, `Permit()`.

---

## What Changed Since 3.x

| Topic | 3.x | 4.1 |
|---|---|---|
| Allocation | `CreateMsgPort()`, `CreateIORequest()` | `AllocSysObject()`; the old functions are marked `DEPRECATED` `[SDK]` `interfaces/exec.h` |
| Port for a name | `CreatePort()` in the link library | `ASOPORT_Name` |
| Message memory | `MEMF_PUBLIC` by convention | object default `MEMF_SHARED`; private memory of a task must not be sent, see [Memory](memory.md) |
| Ports of 68k programs | – | the same lists; a message from a 68k program looks like any other. Structures have the 68k layout, see [ExecBase and Structures](execbase_and_structures.md) |

Equivalent without change: 32 signals with 16 for the user, the arrival actions, `NT_FREEMSG` for a missing reply port, FIFO order without priorities.

---

## Pitfalls

### 1. "One Signal, One Message"

```c fragment
/* Wrong: loses the wake-up for the second message */
for (;;) {
    IExec->Wait(1UL << port->mp_SigBit);
    struct Message *m = IExec->GetMsg(port);
    IExec->ReplyMsg(m);
}
```

```mermaid
sequenceDiagram
    participant A as Client 1
    participant B as Client 2
    participant P as Server port
    participant S as Server task
    Note over S: busy with an earlier message
    A->>P: PutMsg(), list length 1
    P-->>S: Signal(), bit is set
    B->>P: PutMsg(), list length 2
    P-->>S: Signal(), bit was set already
    S->>S: Wait() returns and clears the bit
    S->>P: one GetMsg(), list length 1
    S-->>A: ReplyMsg()
    S->>S: Wait() sleeps, bit is clear
    Note over P,S: one message is left, the server sleeps
    Note over P,S: Right: GetMsg() until NULL, then Wait()
```

Two arrivals before the `Wait()` leave one message behind. The opposite also happens: the signal bit stays set after `GetMsg()`, so the next `Wait()` returns although the list is empty, and `ReplyMsg()` is called with `NULL`. Right: `while ((m = IExec->GetMsg(port)) != NULL)`.

### 2. "The Reply Port Can Be Shared by Two Tasks"

```c fragment
/* Wrong: created by the parent, waited on by the child */
reply = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);     /* parent */
IExec->WaitPort(reply);                                     /* child  */
```

The port signals the parent. The child waits for a bit that was allocated in another task and sleeps forever. The waiting task must create the port.

### 3. "Reading the Result After ReplyMsg() Is Safe for a Moment"

```c fragment
/* Wrong: a client of higher priority has already freed the job */
IExec->ReplyMsg(&job->msg);
printf("result was %lu\n", job->result);
```

Copy what you need before the reply. On a system without memory protection between tasks the error is silent until the memory is used again.

### 4. "Clear the Signal First, Then Look"

`SetSignal(0, mask)` followed by `GetMsg()` is correct. `GetMsg()` followed by `SetSignal(0, mask)` loses the wake-up of a message that arrives between the two calls. Usually neither is needed: a superfluous wake-up costs one empty pass of the loop.

### 5. "Exit When the User Presses Ctrl-C"

Messages that were sent and not yet answered, or received and not yet replied, still have an owner on the other side. Stop sending, collect all outstanding replies, reply everything in the own port, then free. For I/O requests that means `AbortIO()` **and** `WaitIO()`.

### 6. Freeing a Public Port With Messages Queued

Between the last `GetMsg()` and `FreeSysObject()` another task can send. Remove the port within `Forbid()`, drain it, and free it afterwards:

```c fragment
/* Excerpt: the port was made public with AddPort() */
IExec->Forbid();
IExec->RemPort(port);
while ((m = IExec->GetMsg(port)) != NULL)
    IExec->ReplyMsg(m);
IExec->Permit();
IExec->FreeSysObject(ASOT_PORT, port);
```

`FreeSysObject()` removes public ports itself. Use this sequence only for a port that you made public with `AddPort()` and allocated with `ASOPORT_Public` = `FALSE`, otherwise the node could be removed twice. Whether 53.89 detects that was not tested.

---

## What Programmers From Other Systems Get Wrong

- **Signals are not POSIX signals.** They do not interrupt anything. A task sees them when it asks, with `Wait()` or `SetSignal()`. The nearest relative of a POSIX handler is `SetExcept()`, see [Interrupts and Exceptions](interrupts_and_exceptions.md#task-exceptions).
- **A port is not a pipe or a socket.** No copy, no back pressure, no end-of-file. When the peer dies, nothing is reported.
- **`Wait()` has no time limit argument.** A time limit is one more message.
- **Pointers are valid on the other side.** All tasks share one address space, so a message may point to more data. The ownership rule then covers that data too.

---

## Unknown or Not Tested

- exec 54.57: the code was not read. In 54.30 (`kernel.debug`) `Signal`, `Wait`, `PutMsg`, `GetMsg`, `ReplyMsg` and `WaitPort` take the same steps as in 53.89 `[RE]`. In 54.30 and 54.57 these points were tested and match 53.89 `[Live]`: two ports with one name, a queued message that `FreeSysObject()` does not reply, and a new task of higher priority that does not run before `CreateTaskTags()` returns.
- An `mp_Flags` action of 3 is not defined in the header. exec 53.89 and 54.30 call `mp_SigTask` as a function in this case `[RE]`. Do not use it.
- What the kernel uses `SIGB_NET` for is not documented in the SDK headers.

## References

- SDK 54.25: `exec/ports.h`, `exec/tasks.h`, `exec/exectags.h`, `exec/nodes.h`, `interfaces/exec.h`, `dos/dos.h`
- SDK 54.25 autodocs: `exec.doc` (`PutMsg`, `GetMsg`, `ReplyMsg`, `WaitPort`, `Wait`, `Signal`, `SetSignal`, `AllocSignal`, `FindPort`, `AllocSysObject`, `ASOT_PORT`, `ASOT_MESSAGE`)
- exec 53.89 kernel.debug, disassembly of the functions named above
- NDK 3.2 autodocs, `exec.doc`, for the comparison with 3.x

## See Also

- [Synchronization](synchronization.md)
- [Tasks and Scheduling](tasks_and_scheduling.md)
- [Interrupts and Exceptions](interrupts_and_exceptions.md)
- [Device Model](../09_devices/device_model.md)
- [timer.device](../09_devices/timer_device.md)
