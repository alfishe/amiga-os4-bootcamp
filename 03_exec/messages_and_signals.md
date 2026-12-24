[← Home](../README.md) · [Exec](README.md)

# Messages and Signals — Ports, Ownership, What PutMsg() Really Does

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE (exec 53.x and 54.x)

## Overview

Tasks on AmigaOS work together by sending each other messages. A program learns that way that the user clicked into its window, that a disk read has finished, or that a helper task has a result. While nothing arrives, the program sleeps in `Wait()` and uses no processor time. exec, the kernel, provides the two mechanisms behind this, and this article explains how to use them and what they do inside.

A **signal** is one bit in a task. It says "something happened", with no count and no data. A **message port** is a queue of messages in memory, together with an instruction what to do when one arrives, normally "set this signal". The queue carries the data and never loses anything; the signal only ends the sleep.

Most rules below follow from that separation, and so does the most common bug. A server task waits for its port, takes one message with `GetMsg()`, answers it and waits again. With one client it works. With two clients it sometimes stops: both `PutMsg()` calls set the same bit, and a bit can be set only once. `Wait()` clears it, one message is fetched, and nothing announces the second. The cure is to empty the queue after each wake-up.

The second idea to remember is that a message is never copied. `PutMsg()` links the sender's own memory into the receiver's list, which makes it fast and independent of size. It also makes **ownership** the real protocol: from `PutMsg()` to the reply the memory belongs to the receiver, although nothing prevents the sender from writing to it.[^nocopy]

Read [Tasks and Scheduling](tasks_and_scheduling.md) first: it says what a task is, and this article builds on it. If you know ports and signals from AmigaOS 3.x, you know them here: structures, function names and the meaning of the calls are the same, with [a few exceptions](#what-changed-since-3x). Device I/O ([Device Model](../09_devices/device_model.md)), window events and DOS traffic all run on this mechanism.

---

## Basic Use

A task that receives messages creates a port, waits for it, and empties it after every wake-up:

```c fragment
/* Excerpt: handle() is yours; the NULL check and the way out are left out */
struct MsgPort *port = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);
struct Message *m;

for (;;) {
    IExec->WaitPort(port);                          /* sleep until one is there */
    while ((m = IExec->GetMsg(port)) != NULL) {     /* take all of them */
        handle(m);
        IExec->ReplyMsg(m);                         /* give the memory back */
    }
}
```

The sender allocates a message that names its own reply port, fills it in, and calls `IExec->PutMsg(port, m)`. A [complete program](#complete-example-a-server-task-with-an-orderly-end) with both sides follows below.

### When to Use a Port, and When Not

| Need | Use | Reason |
|---|---|---|
| "Look again", no data | `Signal()` with an allocated bit | cheapest; several events may merge into one |
| Every event counts, or has data | message port | the list does not merge |
| Request and answer | message with reply port | ownership returns with the reply |
| Reaction within an interrupt, no task switch | `PA_SOFTINT` port | the handler runs in supervisor mode with [strict limits](interrupts_and_exceptions.md) |
| Shared data, no transfer | mutex or semaphore | see [Synchronization](synchronization.md) |
| Bytes between two processes | a DOS pipe | messages need a common structure and common memory |

---

## Signals

A signal is a bit, not an event: setting it twice before the task looks is the same as setting it once. Each task has 32 of them. Four masks in `struct Task` describe them:

| Field | Meaning | Written by |
|---|---|---|
| `tc_SigAlloc` | bits in use | `AllocSignal()`, `FreeSignal()` |
| `tc_SigRecvd` | bits that have arrived and were not consumed | `Signal()`, `Wait()`, `SetSignal()` |
| `tc_SigWait` | bits the task is waiting for | `Wait()` |
| `tc_SigExcept` | bits that start an exception handler instead | `SetExcept()` |

The low 16 bits belong to the system, which leaves you sixteen: in a new process, `AllocSignal(-1)` returns 31, 30, 29 and so on down to 16. The header gives names to some of the system's bits:[^bits]

| Bit | Name | Used for |
|---|---|---|
| 0 | `SIGB_ABORT` | |
| 1 | `SIGB_CHILD` | |
| 4 | `SIGB_SINGLE`, `SIGB_BLIT` | semaphores, mutexes: see [Synchronization](synchronization.md) |
| 5 | `SIGB_INTUITION` | |
| 7 | `SIGB_NET` | not documented in the SDK headers |
| 8 | `SIGB_DOS` | the process message port, `pr_MsgPort` |
| 12–15 | `SIGBREAKB_CTRL_C` to `SIGBREAKB_CTRL_F` | break signals of the shell |

<img src="assets/signal_bits.svg" width="980" alt="The 32 signal bits of a task from bit 31 at the left to bit 0 at the right. Bits 31 to 16 are free for the program and are handed out downwards from 31. Bits 15 to 0 belong to the system, with the break signals at 15 to 12, SIGB_DOS at 8, SIGB_NET at 7, SIGB_INTUITION at 5, SIGB_SINGLE at 4, SIGB_CHILD at 1 and SIGB_ABORT at 0">

*The gray bits of the system half have no name in the headers, but they are allocated all the same: a new task starts with `tc_SigAlloc` = 0x0000FFFF, the value of `TaskSigAlloc` in [ExecBase](execbase_and_structures.md#execbase).*

Bit numbers are those of `1 << n`; bit 0 is the least significant.

### Signal() Can Switch Tasks Before It Returns

`Signal()` does more than set a bit. The kernel goes through these steps:[^sigcode]

1. `Disable()`.
2. `tc_SigRecvd |= signals`.
3. If one of the bits is in `tc_SigExcept`, mark the task for its exception handler.
4. If the task is in `TS_WAIT` and one of the bits is in `tc_SigWait`, move it from the waiting list to the ready list, behind tasks of equal priority.
5. If it is now the first ready task, set the "reschedule pending" bit in `SysFlags`.
6. `Enable()`. This call sees the pending bit and switches tasks.

So `Signal()` to a waiting task of higher priority does not return until that task has run and waits again. Within `Forbid()`, `Disable()` or an interrupt handler the switch is postponed until the last of these ends. [Tasks and Scheduling](tasks_and_scheduling.md#how-the-next-task-is-chosen) shows measurements.

### Wait() Ends a Forbid() While the Task Sleeps

1. Interrupts off, `tc_SigWait = mask`.
2. If `tc_SigRecvd & mask` is not zero, go to step 5 at once. There is no task switch.
3. Save the `Forbid()` and `Disable()` counters of this task, set both to "enabled", put the task into the waiting list and switch to the next ready task.
4. When the task runs again, restore the counters and test again.
5. Clear the bits that are returned, and only those. Bits outside the mask stay pending.

The same steps as a flow. The test is repeated after every wake-up, so `Wait()` returns only with a bit of the mask:

```mermaid
flowchart TD
    W["Wait(mask):<br/>interrupts off, tc_SigWait = mask"] --> T{"tc_SigRecvd & mask<br/>not zero?"}
    T -->|"yes"| R["Clear the returned bits in tc_SigRecvd,<br/>leave the others pending"]
    R --> RET["Return the bits"]
    T -->|"no"| S["Save the Forbid() and Disable() counters,<br/>set both to enabled"]
    S --> Q["Task into the waiting list,<br/>switch to the next ready task"]
    Q --> SIG["Another task or an interrupt calls Signal()<br/>with a bit of the mask: task is ready"]
    SIG --> B["Task runs again:<br/>restore the counters"]
    B --> T
```

Step 3 is why `Wait()` breaks a `Forbid()`. The protection is gone while the task sleeps and is back when `Wait()` returns.

The order of steps 1 and 2 closes the classic race. A signal that arrives before `Wait()` is not lost, because it is already in `tc_SigRecvd`. Condition variables without a predicate do not have this property.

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

What happens on arrival is stored in the low two bits of `mp_Flags`:

| Action | `mp_SigTask` points to | `PutMsg()` does | Use |
|---|---|---|---|
| `PA_SIGNAL` | a task | `Signal(task, 1 << mp_SigBit)` | normal case |
| `PA_SOFTINT` | a `struct Interrupt` | `Cause(interrupt)` | handle the message at once, without a task switch |
| `PA_IGNORE` | – | nothing | a queue that somebody polls |

The value 3 is not defined in the header, and the kernel then calls `mp_SigTask` as a function. Do not use it.[^action]

### Creating and Freeing a Port

Create ports and messages with `AllocSysObjectTags()`. `ASOT_PORT` allocates a signal bit and enters the calling task as the target, so **the task that waits must be the task that creates the port.** `ASOT_MESSAGE` with `ASOMSG_Size` allocates room for your data behind the header and sets `mn_Length`. A message is `MEMF_SHARED` memory by default, a port `MEMF_PUBLIC`; if an interrupt touches the message, the autodoc suggests `MEMF_PUBLIC` instead (tag `ASO_MemoryOvr`). `MEMF_PUBLIC` is not a third kind for you to choose: it is the old name, behaves like `MEMF_SHARED` today, and `AllocVecTags()` does not even accept it, see [Memory](memory.md#the-old-calls). The defaults are right; leave the tag alone.[^create]

A port with `ASOPORT_Name` is public unless `ASOPORT_Public` says otherwise. The name need not be unique. A second port with the same name is created without complaint, and `FindPort()` returns the first.

`FreeSysObject()` accepts `NULL`, removes a public port from the list and frees the signal, so it must run in the task that created the port, just like `FreeSignal()`. It does not reply messages that are still queued. They stay in the state `NT_MESSAGE` and never come back to their senders.[^free]

### What PutMsg(), GetMsg() and ReplyMsg() Do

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

The kernel code behind these arrows is short:[^putcode]

- **`PutMsg()`**: `Disable()`, set `ln_Type` to `NT_MESSAGE`, `AddTail()`, perform the arrival action, `Enable()`. If `mp_SigTask` is `NULL` there is no action, whatever the flags say.
- **`GetMsg()`**: `Disable()`, `RemHead()`, `Enable()`. It does not touch the signal, which is still set after the message has been taken out.
- **`ReplyMsg()`**: the same routine as `PutMsg()`, with `mn_ReplyPort` as destination and the type `NT_REPLYMSG`. If `mn_ReplyPort` is `NULL`, it writes the type `NT_FREEMSG` and does nothing else. The memory is not freed, and nobody is informed.
- **`WaitPort()`**: while the list is empty, `Wait(1 << mp_SigBit)`. It returns the first message **without removing it**.

Everything happens in the caller's context, and there is no kernel buffer that could be full. A sender never blocks. A slow receiver shows as growing memory use at the sender's side, not as an error.

Because the list is protected by `Disable()`, `PutMsg()`, `GetMsg()` and `ReplyMsg()` work from interrupt handlers. `Wait()` and `WaitPort()` are forbidden there.[^intr]

### Cost

A message costs little more than the `Disable()` and `Enable()` around its list operation, because those two enter supervisor mode (see [Synchronization](synchronization.md)). Its size plays no role. Read the times below as relations; they come from an emulated X5000 with the debug kernel and are not those of the hardware.

| Operation | Time |
|---|---|
| `Forbid()` and `Permit()` | 35 ns |
| `Disable()` and `Enable()` | 621 ns |
| `Signal()` to itself | 659 ns |
| `Signal()` and `Wait()` for a bit that is already set | 1237 ns |
| `PutMsg()` and `GetMsg()`, `PA_IGNORE` | 1537 ns |
| `PutMsg()` and `GetMsg()`, own port, `PA_SIGNAL` | 1954 ns |

---

## Ownership

| Moment | Owner | The other side may |
|---|---|---|
| after allocation | sender | not know the address |
| `PutMsg()` returned | receiver | sender: nothing, not even read |
| `GetMsg()` returned | receiver | – |
| `ReplyMsg()` called | sender | receiver: nothing, also not between the call and its return |
| reply taken with `GetMsg()` | sender | – |

"After `PutMsg()` returned" is already too late to look. A receiver of higher priority has then finished: with a `PA_SOFTINT` port the message had been processed **and** replied before `PutMsg()` returned.[^softint] Set every field first, then send.

The table as a life cycle, with the node type that `ln_Type` shows in each state and the two ways on which a message is lost:

```mermaid
stateDiagram-v2
    state "With the sender: fill in every field" as Sender
    state "In the server port: NT_MESSAGE, owner is the receiver" as Queued
    state "With the receiver: still NT_MESSAGE" as Held
    state "In the reply port: NT_REPLYMSG, owner is the sender" as Replied
    state "NT_FREEMSG: nobody is informed, memory not freed" as Free
    state "Still NT_MESSAGE: never comes back" as Lost
    [*] --> Sender: AllocSysObjectTags(ASOT_MESSAGE)
    Sender --> Queued: PutMsg()
    Queued --> Held: GetMsg()
    Held --> Replied: ReplyMsg()
    Replied --> Sender: GetMsg() at the reply port
    Sender --> [*]: FreeSysObject()
    Held --> Free: ReplyMsg(), mn_ReplyPort is NULL
    Queued --> Lost: port freed with messages queued
```

*In the two dead ends the memory is still allocated. No call reports them, so the sender needs a rule of its own to know when it may free the message.*

`ln_Type` shows the state, but it is a debugging aid and not a lock. After `GetMsg()` the type is still `NT_MESSAGE`.

Nobody collects messages in flight. If the receiver ends without answering, the sender waits forever. If the sender ends first, the reply is written into freed memory. Both sides therefore need a rule for the end, and the next example is mostly about that rule.

### What a Message May Point To

All tasks share one address space, so a pointer in a message is valid on the other side. The contract is narrower than that: memory that another task touches must have been requested as `MEMF_SHARED`. Everything else counts as private to its task: variables on the stack, blocks from `malloc()`, blocks of type `MEMF_PRIVATE`. Sending a pointer to such memory works on the kernels examined here, where nothing separates the two kinds, and it is forbidden by the documentation, which may be enforced one day. Allocate the message and whatever hangs behind it with `MEMF_SHARED`; the reasons and the case of `malloc()` are in [Memory](memory.md#malloc-and-allocvectags).

---

## Complete Example: A Server Task With an Orderly End

The server creates its own port and passes the address back. The client sends three jobs and a quit message. The server answers the quit message last, after `Forbid()`, the call that stops task switching until the task ends or calls `Permit()` ([Synchronization](synchronization.md#forbid-and-disable)): that reply is at the same time the notice that its code is no longer in use (the reason is in [Tasks and Scheduling](tasks_and_scheduling.md#1-signaled-means-gone)). `IExec` is set up by the startup code. The same exchange with a process as the server, where a death message of dos.library replaces the `Forbid()`, is in [A Worker Process with a Port](worker_process.md).[^example]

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

Take the two nested loops with you, the inner one running until `GetMsg()` returns `NULL`. The client counts what is pending and frees nothing before the count is zero. The quit message goes through the same queue as the work, so all jobs sent earlier are finished first. And if the client fails before the server exists, it goes to one cleanup point where every pointer is either valid or `NULL`.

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

---

## Public Ports

A public port has a name, and any program can look it up with `FindPort()`. The call returns a pointer without any protection. The port can disappear in the next microsecond, so the search and the use must be one step:[^findport]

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

To allow only one instance of a program, put the search and the creation of the port into one `Forbid()` section, because the system accepts duplicate names. `AllocSysObject()` may wait for memory, and waiting breaks `Forbid()`. So allocate the port with `ASOPORT_Public` set to `FALSE` first, then `Forbid()`, `FindPort()`, `AddPort()`, `Permit()`.

---

## What Changed Since 3.x

| Topic | 3.x | 4.1 |
|---|---|---|
| Allocation | `CreateMsgPort()`, `CreateIORequest()` | `AllocSysObject()`; the old functions are marked `DEPRECATED` |
| Port for a name | `CreatePort()` in the link library | `ASOPORT_Name` |
| Message memory | `MEMF_PUBLIC` by convention | object default `MEMF_SHARED`; private memory of a task must not be sent, see [What a Message May Point To](#what-a-message-may-point-to) |
| Ports of 68k programs | – | the same lists; a message from a 68k program looks like any other. Structures have the 68k layout, see [ExecBase and Structures](execbase_and_structures.md) |

The rest carried over: 32 signals with 16 for the user, the arrival actions, `NT_FREEMSG` for a missing reply port, first in, first out without priorities. For urgent messages use a second port and empty it first.[^since]

---

## Best Practices

1. Empty the port after every wake-up: `while (GetMsg())`, never `if (GetMsg())`.
2. Create a port in the task that waits for it, and free it there.
3. Fill in every field before `PutMsg()`; touch nothing between `PutMsg()` and the reply.
4. Reply every message exactly once, also in the error paths.
5. Copy what you need out of a message before you reply it.
6. Count the messages that are on their way, and free nothing before the count is zero.
7. Use `AllocSignal()` for bits of your own; never borrow a bit of the system.
8. End a server with a quit message through its own port.
9. Keep `FindPort()` and `PutMsg()` together in one `Forbid()` section.

---

## Pitfalls

### 1. The Single GetMsg()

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

Two arrivals before the `Wait()` leave one message behind. If a third one arrives, the server fetches the second and is again one behind. The opposite also happens: the signal bit stays set after `GetMsg()`, so the next `Wait()` returns although the list is empty, and `ReplyMsg()` is called with `NULL`. The inner loop cures both:

```c fragment
/* Right: take everything that is there, then sleep */
for (;;) {
    struct Message *m;

    IExec->Wait(1UL << port->mp_SigBit);
    while ((m = IExec->GetMsg(port)) != NULL)
        IExec->ReplyMsg(m);
}
```

### 2. The Borrowed Reply Port

```c fragment
/* Wrong: created by the parent, waited on by the child */
reply = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);     /* parent */
IExec->WaitPort(reply);                                     /* child  */
```

The port signals the parent. The child waits for a bit that was allocated in another task and sleeps forever. The waiting task must create the port:

```c fragment
/* Right: the child does both */
reply = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);     /* child */
IExec->WaitPort(reply);                                     /* child */
```

### 3. The Look Back After ReplyMsg()

```c fragment
/* Wrong: a client of higher priority has already freed the job */
IExec->ReplyMsg(&job->msg);
printf("result was %lu\n", job->result);
```

```c fragment
/* Right: copy first, then give the message away */
uint32 result = job->result;
IExec->ReplyMsg(&job->msg);
printf("result was %lu\n", (unsigned long)result);
```

On a system without memory protection between tasks the error is silent until the memory is used again.

### 4. The Late SetSignal()

```c fragment
/* Wrong: a message that arrives between the two calls loses its wake-up */
while ((m = IExec->GetMsg(port)) != NULL)
    IExec->ReplyMsg(m);
IExec->SetSignal(0, mask);
```

```c fragment
/* Right: clear the signal first, then look */
IExec->SetSignal(0, mask);
while ((m = IExec->GetMsg(port)) != NULL)
    IExec->ReplyMsg(m);
```

Usually you need no `SetSignal()` at all: a superfluous wake-up costs one empty pass of the loop.

### 5. The Hasty Exit

```c fragment
/* Wrong: the server still works on our messages and will reply to freed memory */
if (got & SIGBREAKF_CTRL_C) {
    IExec->FreeSysObject(ASOT_MESSAGE, m);
    IExec->FreeSysObject(ASOT_PORT, reply);
    return;
}
```

Messages that were sent and not yet answered, or received and not yet replied, still have an owner on the other side. Stop sending, collect all outstanding replies, reply everything in the own port, then free:

```c fragment
/* Right: wait until every message has come home */
while (pending > 0) {
    IExec->WaitPort(reply);
    while (IExec->GetMsg(reply) != NULL)
        pending--;
}
IExec->FreeSysObject(ASOT_MESSAGE, m);
IExec->FreeSysObject(ASOT_PORT, reply);
```

For I/O requests that means `AbortIO()` **and** `WaitIO()`.

### 6. The Undrained Public Port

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

`FreeSysObject()` removes public ports itself. Use this sequence only for a port that you made public with `AddPort()` and allocated with `ASOPORT_Public` = `FALSE`, otherwise the node could be removed twice. Whether exec detects that was not tested.

---

## Compared With Other Systems

| AmigaOS 4 | Linux and POSIX | Windows | Where the comparison ends |
|---|---|---|---|
| Signal bit | `eventfd` | auto-reset event object | an `eventfd` counts, a signal does not; signals belong to a task and need no handle |
| `Wait(mask)` | `poll()` on several descriptors | `WaitForMultipleObjects()` | no time limit argument: a time limit is one more message, from [timer.device](../09_devices/timer_device.md) |
| Message port | POSIX message queue, Unix socket | message queue of a thread | no copy, no limit on the number of messages, no end-of-file |
| Public port | path of a socket | named pipe | a name is not unique, and the port can vanish after the lookup |
| `SetExcept()` | signal handler | asynchronous procedure call (APC) | a task exception can start between any two instructions, an ordinary APC only while the thread waits in an *alertable* call; see [Task Exceptions](interrupts_and_exceptions.md#task-exceptions) |

Three habits from other systems lead to errors here:[^others]

- **Signals are not POSIX signals.** They do not interrupt the task, unless it asked for that with `SetExcept()`. It sees them when it looks, with `Wait()` or `SetSignal()`.
- **A port has no back pressure.** The sender is never slowed down, so limit the number of messages that you send without an answer. When the peer dies, nothing is reported.
- **Pointers are valid on the other side.** All tasks share one address space, so a message may point to more data. The ownership rule then covers that data too.

---

## References

- SDK 54.25: `exec/ports.h`, `exec/tasks.h`, `exec/exectags.h`, `exec/nodes.h`, `interfaces/exec.h`, `dos/dos.h`
- SDK 54.25 autodocs: `exec.doc` (`PutMsg`, `GetMsg`, `ReplyMsg`, `WaitPort`, `Wait`, `Signal`, `SetSignal`, `AllocSignal`, `FindPort`, `AllocSysObject`, `ASOT_PORT`, `ASOT_MESSAGE`)
- NDK 3.2 autodocs, `exec.doc`, for the comparison with 3.x

## See Also

- [Lists and Nodes](lists_and_nodes.md)
- [A Worker Process with a Port](worker_process.md)
- [Synchronization](synchronization.md)
- [Tasks and Scheduling](tasks_and_scheduling.md)
- [Interrupts and Exceptions](interrupts_and_exceptions.md)
- [Device Model](../09_devices/device_model.md)
- [timer.device](../09_devices/timer_device.md)

[^nocopy]: Documented in `exec.doc/PutMsg`.
[^bits]: `exec/tasks.h` and `dos/dos.h`. In a new process `tc_SigAlloc` was `0x0000FFFF`, and `AllocSignal()` succeeded sixteen times; bit 8 was the signal of `pr_MsgPort`. Read on the emulated X5000, exec 53.89.
[^sigcode]: `Signal()` and `Wait()` in the disassembly of `kernel.debug` 53.89. 54.30 takes the same steps; the code of 54.57 was not read.
[^action]: Read in the disassembly of exec 53.89 and 54.30.
[^create]: Defaults and memory types from `exec.doc/ASOT_PORT` and `exec.doc/ASOT_MESSAGE`. Duplicate names were tried on exec 53.89, 54.30 and 54.57.
[^free]: The rule about the task is in `exec.doc/FreeSignal`. The queued message was left behind in a test on exec 53.89, 54.30 and 54.57.
[^putcode]: Disassembly of `kernel.debug` 53.89 for all four functions; 54.30 takes the same steps. That the signal stays set after `GetMsg()` was also seen in a test on 53.89.
[^intr]: The autodocs in `exec.doc` allow `Signal()` and `ReplyMsg()` in interrupts and forbid the two waiting calls. For `PutMsg()` and `GetMsg()` we conclude it from the code.
[^softint]: Measured on the emulated X5000, exec 53.89.
[^example]: The program was run on the emulated X5000; the output is from that run.
[^findport]: The rule is in `exec.doc/FindPort`.
[^since]: `DEPRECATED` as in `interfaces/exec.h`; 3.x according to the NDK 3.2 autodocs.
[^others]: Linux and POSIX: [eventfd(2)](https://man7.org/linux/man-pages/man2/eventfd.2.html), [poll(2)](https://man7.org/linux/man-pages/man2/poll.2.html), [mq_overview(7)](https://man7.org/linux/man-pages/man7/mq_overview.7.html), [unix(7)](https://man7.org/linux/man-pages/man7/unix.7.html), [signal(7)](https://man7.org/linux/man-pages/man7/signal.7.html). Windows: [event objects](https://learn.microsoft.com/en-us/windows/win32/sync/event-objects), [WaitForMultipleObjects](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-waitformultipleobjects), [message queues](https://learn.microsoft.com/en-us/windows/win32/winmsg/about-messages-and-message-queues), [named pipes](https://learn.microsoft.com/en-us/windows/win32/ipc/named-pipes), [APC](https://learn.microsoft.com/en-us/windows/win32/sync/asynchronous-procedure-calls).
