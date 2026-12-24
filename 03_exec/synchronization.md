[← Home](../README.md) · [Exec](README.md)

# Synchronization — Mutex, SignalSemaphore, Forbid(), Disable()

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; mutexes behave differently in exec 53.89 (Update 1) and in 54.30 and later (Update 2 and 3), which is marked

## Overview

AmigaOS runs many tasks at once in one common memory, and it can stop a task between any two instructions to run another. If two tasks change the same list or the same pair of variables, one of them can see the data half changed. Synchronization means that a task keeps the others out while it works on shared data. This article describes the four tools that AmigaOS 4 has for it, what each one costs, and how to use them without a program that waits forever.

The usual tool is a **lock**: a small object that only one task can hold at a time. A task obtains it, works on the data and releases it, and whoever asks in between sleeps until it is free. AmigaOS 4 has two kinds, the **mutex** (mutual exclusion), new in this system, and the older **`SignalSemaphore`**, which can also let several readers in at once. Use a mutex if nothing speaks for one of the others.

The other two tools need no object. `Forbid()` stops all other tasks, and `Disable()` stops the interrupts as well. On AmigaOS 3.x `Forbid()` around each list was a common habit, because it is simple and cheap. It is still cheap, but it holds up the whole system for the sake of two tasks, and it ends as soon as you wait for something. `Disable()` now needs a trip into supervisor mode and has become the most expensive choice.

You should know what a task, a priority and a signal are: see [Tasks and Scheduling](tasks_and_scheduling.md) and [Messages and Signals](messages_and_signals.md). If your program must run on FE Update 1, read [The Late Wake-Up](#the-late-wake-up-in-exec-5389) too: there, a task that is given a mutex may start milliseconds later than you expect.

---

## Basic Use

```c fragment
/* Excerpt: "shared" is a structure that several of your tasks know */
APTR lock = IExec->AllocSysObjectTags(ASOT_MUTEX, TAG_DONE);    /* once; may be NULL */

IExec->MutexObtain(lock);       /* sleeps while another task holds it */
shared->count++;                /* nobody else is in here */
shared->total += value;
IExec->MutexRelease(lock);

IExec->FreeSysObject(ASOT_MUTEX, lock);     /* after all tasks that use it have ended */
```

The lock protects nothing by itself. It works because **every** task takes the same lock before it touches the data, also for reading. A [complete program](#complete-example-shared-data-and-a-clean-stop) with several tasks follows below.

---

## Which Tool to Use

The four tools of AmigaOS 4 differ in the tasks they hold up, from the few that ask for the same lock to the whole machine with its interrupts:[^tools]

| Tool | Stops | May the holder wait? | Available since |
|---|---|---|---|
| Mutex | tasks that ask for the same mutex | yes | V52 |
| `SignalSemaphore` | tasks that ask for the same semaphore; readers can share | yes | 3.x and before |
| `Forbid()` | all other tasks | no, waiting ends the protection | always |
| `Disable()` | all other tasks and all interrupts | no | always |

Semaphores, `Forbid()` and `Disable()` mean what they meant in 3.x. The mutex and the `...WithSignal()` calls are new. The price of `Disable()` has changed completely, see [Cost](#cost).

For data that only your own tasks share, the first line of the next table is all you need. The other lines are the cases in which a mutex does not fit:

| Situation | Use | Why not the others |
|---|---|---|
| Data shared by your own tasks | mutex | opaque object, detects nesting errors if not recursive. Not the faster one in 54.x, see [Cost](#cost) |
| Many readers, few writers | `SignalSemaphore`, shared | a mutex has no shared mode. Mind [writer starvation](#4-readers-can-lock-out-a-writer-forever) |
| Wait for a lock *or* a break signal | `MutexAttemptWithSignal()` or `AttemptSemaphoreWithSignal()` (V53.77) | a blocking call cannot be interrupted |
| Wait for several locks and messages at once | `Procure()` | result comes as a message |
| A lock that other programs find by name | public semaphore, `ASOSEM_Name` | mutexes have no name tag |
| One counter or flag word that several tasks change | no lock: an atomic update with `__sync_fetch_and_add()` and its relatives, see [Memory Order and Atomic Operations](../17_powerpc/memory_model_and_atomics.md#atomic-updates-with-lwarx-and-stwcx) | a lock works too, but costs two calls per change; exec has no public atomic function |
| A structure of the system whose documentation asks for `Forbid()`, e.g. `FindPort()` | `Forbid()` | the system takes no lock that you could share |
| A few fields shared with an interrupt handler | `Disable()`, a few instructions | an interrupt cannot wait for a lock, and does not respect `Forbid()` |
| Hand over data and responsibility | [a message](messages_and_signals.md) | no shared state, no lock |

The same choice as a series of questions. Ask them in this order, and take the first tool whose question you answer with yes:

```mermaid
flowchart TD
    S["Data that more than one<br/>context touches"] --> I{"Shared with an<br/>interrupt handler?"}
    I -->|"yes"| DIS["Disable() and Enable(),<br/>a few instructions"]
    I -->|"no"| SY{"A system structure whose<br/>documentation asks for Forbid()?"}
    SY -->|"yes"| FOR["Forbid() and Permit()"]
    SY -->|"no"| HO{"Can the data change hands<br/>instead of being shared?"}
    HO -->|"yes"| MSG["A message"]
    HO -->|"no"| RD{"Many readers, few writers,<br/>or other programs find it by name?"}
    RD -->|"yes"| SEM["SignalSemaphore"]
    RD -->|"no"| SV{"Must the wait cover several<br/>locks and messages at once?"}
    SV -->|"yes"| PRO["SignalSemaphore with Procure()"]
    SV -->|"no"| MUT["Mutex"]
    MUT --> BR{"Must a break signal<br/>end the wait?"}
    BR -->|"yes"| ATT["MutexAttemptWithSignal()"]
    BR -->|"no"| OB["MutexObtain()"]
```

---

## Forbid() and Disable()

### Forbid() Is a Counter

`Forbid()` stops task switching until the matching `Permit()`. It increments a byte in ExecBase: one load, one addition, one store. The scheduler tests the byte and does not switch while it is 0 or more. In a running task it reads −1, within `Forbid()` it reads 0. `Permit()` decrements it, and if the result is negative and `Disable()` is not active either, it checks `SysFlags` for a pending switch and performs it at once.[^forbid]

Interrupts continue, including soft interrupts: `Cause()` within `Forbid()` runs the handler before it returns.

The counter is saved per task. When the holder waits, others run normally, and when it returns, the `Forbid()` is in force again. So every function that may wait ends the protection: I/O, DOS, `ObtainSemaphore()`, and also memory allocation (see [Memory](memory.md)).

`Forbid()` does not extend to a second processor core. Under exec 53.x only one core runs tasks ([Tasks and Scheduling](tasks_and_scheduling.md#multiple-cores)), so the question does not arise there.

### Disable() Has to Ask the Supervisor

`Disable()` stops interrupts and task switching until the matching `Enable()`. On the 68k it was a write to a hardware register. On PowerPC the interrupt switch is bit EE (External Interrupt Enable) of the machine state register, and user mode cannot change it. So `Disable()` enters supervisor mode, clears EE, returns and increments `IDNestCnt`. It does so on every call, also when nested. The change log of exec 54.28 announces a "delayed disable" for the multicore scheduler that avoids this ([Kernel and DOS History](../16_updates/kernel_dos_history.md#other-kernel-changes)), but the X5000 kernels 54.30 and 54.57 do not use it in `Disable()`.[^disable]

`Enable()` decrements, and at the outermost level sets EE again, runs soft interrupts that have queued up, and then a pending task switch.

`Disable()` implies `Forbid()`, although it does not touch the `Forbid()` counter: the switch code tests both. Within `Disable()` alone, `IDNestCnt` reads 0 and `TDNestCnt` still −1.

The autodoc allows about 250 µs. The number is as old as the floppy drive, but the consequences are current: while EE is off there are no timer replies, no quantum and no network interrupts.

---

## SignalSemaphore

A `SignalSemaphore` is a lock with two modes. `ObtainSemaphore()` asks for exclusive access, `ObtainSemaphoreShared()` for access together with other readers, and `ReleaseSemaphore()` ends both. Unlike the semaphores of a textbook it does not count free units; it is a recursive lock with an owner.

```c sdk=exec/semaphores.h
struct SignalSemaphore
{
    struct Node             ss_Link;
    int16                   ss_NestCount;
    struct MinList          ss_WaitQueue;
    struct SemaphoreRequest ss_MultipleLink;
    struct Task *           ss_Owner;
    int16                   ss_QueueCount;
};
```

When the semaphore is taken, `ObtainSemaphore()` puts the caller into a queue, using memory from the caller's own stack:[^sem]

1. `Forbid()`, increment `ss_QueueCount`.
2. If the count was −1 (free) or the caller is `ss_Owner`: take it, increment `ss_NestCount`, `Permit()`, done.
3. Otherwise clear `SIGF_SINGLE` in the own task, put a small request structure **on the own stack**, link it at the end of `ss_WaitQueue` and `Wait(SIGF_SINGLE)`. The `Wait()` ends the `Forbid()`.
4. After waking up, `Permit()` and return. There is **no second test of who the owner is**.

`ReleaseSemaphore()` decrements. At zero it does not simply open the lock, it **hands it over**: it takes the first waiter from the queue, writes it into `ss_Owner` and signals it. A task that calls `ObtainSemaphore()` in between cannot overtake. If the first waiter wants shared access, *all* waiting readers in the queue are served, also those behind a waiting writer.

```mermaid
sequenceDiagram
    participant L as Task L, priority 0
    participant S as Semaphore
    participant H as Task H, priority 1
    L->>S: ObtainSemaphore(): owner = L
    H->>S: ObtainSemaphore(): request into queue
    H->>H: Wait(SIGF_SINGLE)
    L->>S: ReleaseSemaphore(): owner = H
    S-->>H: Signal(SIGF_SINGLE)
    Note over L: Permit() finds a pending switch
    H->>H: runs as the owner
    H->>S: ReleaseSemaphore(): free
    Note over L: ReleaseSemaphore() returns only now
```

The queue is strictly first come, first served, and priority plays no role in it. The same task may obtain the semaphore repeatedly and must release it as often. One combination is a trap: a reader that asks for exclusive access waits for itself, and the autodoc forbids it. Exclusive to shared works and just nests.[^upgrade]

### A Waiter Does Not Raise the Owner

Neither the semaphore nor the mutex has priority inheritance. If a task of low priority holds the lock and a task of medium priority computes, a waiter of high priority waits for the medium one:

<img src="assets/priority_inversion.svg" width="960" alt="Time lanes of three tasks. The low task obtains the lock, the high task asks for it and waits. The medium task computes, so the low task cannot run and release the lock. The high task runs only after the medium task has finished and the low task has released.">

*Schematic. The high task waits for the low one, and the low one does not get the processor while the medium task computes.*[^inherit]

Keep the locked section short, or raise the priority of the holder yourself. graphics.library does the latter for its board lock, which has its own queue and raises each holder to the highest waiting priority with `SetTaskPri()` until the release. That explains a line in the log of a debug kernel that looks like exec's doing and is not: `Changing Background CLI priority to 1 (by Task compose.task)`.[^gfx]

### Asking by Message

`Procure()` puts a message into the same queue. When the lock is granted, the message comes to its reply port with `ssm_Semaphore` set. Before the call, `ln_Name` of the message must be 0 for exclusive or 1 for shared access; other values are not valid. `Vacate()` withdraws a request that has not been granted, and the message then comes back with `ssm_Semaphore` = `NULL`. If the lock was already granted, `Vacate()` releases it.[^procure]

---

## Mutex

A mutex is a lock with one mode, exclusive. It is an opaque object from `AllocSysObject(ASOT_MUTEX)`, introduced with V52. By default it is recursive, so the owner may obtain it again and must release it as often; `ASOMUTEX_Recursive` set to `FALSE` changes that. A non-recursive mutex helps to find errors, because `MutexAttempt()` by the owner then returns 0. `MutexObtain()` by the owner would block the task forever.

exec keeps a lock word, a nesting count, a waiter list and the owner in it. `MutexObtain()` in 53.89:[^mutex]

1. Increment the `Forbid()` counter in line.
2. Try to change the lock word from 0 to 1 with `lwarx` and `stwcx.`, the atomic load and store pair of the PowerPC.
3. On success store the owner, decrement the counter, done.
4. Otherwise queue up, `Wait(SIGF_SINGLE)`, decrement the counter.

The autodoc says the uncontended case works "without the use of Forbid/Permit locking". In 53.89 that is true to the letter: the functions `Forbid()` and `Permit()` are not called, but their counter is used. In 54.30 the functions are called.

`MutexRelease()` hands over to the first waiter as the semaphore does. The autodoc notes "that no ownership test is made", so any task can release any mutex, by mistake too. The stock kernels 53.89 and 54.30 behave like that. The debug kernels 54.30 and 54.57 do test it, and stop the task with `ASSERTION FAILED (IExec->FindTask(NULL) == mx->Owner)`, which is a good reason to run a program once with a debug kernel.[^owner]

### Layout of the Lock Objects

For reading a memory dump of a hung system. The semaphore and its request are public structures, with the offsets that the compiler gives them (the headers pack to 2 bytes):[^layout]

```c sdk=exec/semaphores.h
struct SemaphoreRequest
{
    struct MinNode sr_Link;
    struct Task *  sr_Waiter;
};
```

| Structure | Offset | Field | In a dump |
|---|---|---|---|
| `SignalSemaphore`, 46 bytes | 0 | `ss_Link` | `ln_Type` at offset 8 is 15, `NT_SIGNALSEM`: the test for "is this a semaphore". `ln_Name` at 10 is set for public semaphores only |
| | 14 | `ss_NestCount` | how often the owner holds it |
| | 16 | `ss_WaitQueue` | list of the waiting requests, first come first |
| | 28 | `ss_MultipleLink` | a request used by `ObtainSemaphoreList()` |
| | 40 | `ss_Owner` | the task that holds it exclusively; 0 if free or held shared |
| | 44 | `ss_QueueCount` | −1 free; 0 taken, nobody waits; n: taken, n wait |
| `SemaphoreRequest`, 12 bytes | 0 | `sr_Link` | successor and predecessor in the wait queue |
| | 8 | `sr_Waiter` | the waiting task |

The request is the only link from a waiting task to its lock, and it lies **on the stack of that task**, because `ObtainSemaphore()` builds it there. In a dump it shows as three words: two pointers and the address of the task itself. Following the predecessor pointers leads to the list header inside the semaphore, at its offset 16. Old requests of earlier calls can still stand on the stack and look the same; a candidate is real only if the structure it leads to has 15 at offset 8. The procedure, with the stack search, is in [From a Waiting Task to the Owner of the Lock](../13_diagnostics/live_inspection.md#from-a-waiting-task-to-the-owner-of-the-lock).

A request made with `Procure()` is a `struct SemaphoreMessage` in the same queue, a message with `ssm_Semaphore` behind it, and does not lie on a stack.

**The mutex object has no public layout, and its offsets are not established here.** The disassembly shows that it holds a lock word, which `MutexObtain()` changes from 0 to 1, a nesting count, a waiter list and the owner, and that these fields have the same places in 53.89 and 54.30; the numbers were not recorded when the code was read, and the SDK has no structure for it. So a dump tells you that a task waits for `SIGF_SINGLE`, but for a mutex neither which one nor who owns it. Two things help: the debug kernels 54.30 and 54.57 name the owner field in their assertion (`mx->Owner`), so the object can be worked out from `MutexRelease()` of such a kernel; and the mutexes of the memory system are only taken under a semaphore, whose owner you can read ([Kernel Locks and Deadlocks](kernel_locks_and_deadlocks.md#lookup-identifying-a-lock)).

### The Late Wake-Up in exec 53.89

The autodoc says that a release "might result in a reschedule". In 54.30 and 54.57 it does. In 53.89 it does not: `MutexRelease()` returns first, and a waiter of higher priority starts later: on the emulated X5000 typically after some milliseconds, once after 50. The waiter *owns* the lock from the release on and does nothing with it; the question is when it *runs*.[^late]

The reason is one missing test. Both kinds of lock protect their bookkeeping with the `Forbid()` counter. `ReleaseSemaphore()` ends with `Permit()`, which looks for a pending task switch, so a waiter of higher priority runs before the call returns. This `MutexRelease()` only decrements the counter. The wake-up is not lost, but it takes effect at the next interrupt or system call that checks for it. exec 54.30 and 54.57 call the real `Permit()`, and there the waiter runs first. A program that must work on FE Update 1 still has to expect the delay.

<img src="assets/mutex_release_late_wakeup.svg" width="960" alt="Three releases of a mutex with bars for the lock owner and for the running task. In exec 53.89 the waiter owns the lock but does not run for 1710 to 50,104 microseconds. With Forbid() and Permit() around the release, and in 54.30 and 54.57, it runs before the call returns">

*The upper bar shows who owns the lock, the lower one who runs. Emulated X5000.*

| Release with, exec 53.89 | Waiter ran before the release returned | Delay |
|---|---|---|
| `MutexRelease()` | 0 of 5 | 1710 to 50,104 µs |
| `Forbid()`, `MutexRelease()`, `Permit()` | 5 of 5 | 12 to 47 µs |
| `MutexRelease()`, `Reschedule()` | 5 of 5 | 14 to 65 µs |

The delay depends on what happens next in the system.[^delay] If the releasing task soon waits or makes a system call that ends in `Permit()` or `Enable()`, nobody notices. If it computes, an audio or input task can miss its deadline by up to a quantum. Use the second variant when a more urgent task may be waiting, or use a semaphore. The wrapper costs one `Forbid()` pair and is also correct with the later kernels.

---

## Cost

One pair of calls on a free lock, in nanoseconds. The numbers come from an emulated X5000 with debug kernels, so compare them with each other and not with a stopwatch on real hardware:[^cost]

| Pair | exec 53.89 | 54.30 | 54.57 |
|---|---|---|---|
| `Forbid()`, `Permit()` | 34 | 32 | 32 |
| `MutexObtain()`, `MutexRelease()`, mutex already held by the caller | 67 | 230 | 240 |
| `MutexObtain()`, `MutexRelease()`, mutex free | 92 | 310 | 342 |
| `ObtainSemaphoreShared()`, `ReleaseSemaphore()` | 108 | 102 | 104 |
| `ObtainSemaphore()`, `ReleaseSemaphore()` | 111 | 107 | 111 |
| `Disable()`, `Enable()` | 633 | 527 | 616 |

The mutex changed places. In 53.89 it is cheaper than a semaphore, because its whole code is in line. In 54.x it costs about three times as much, though still about half of `Disable()`. A pair in 54.30 calls `FindTask()`, two `Forbid()` and `Permit()` pairs, and four small atomic functions, each with a `sync` and an `isync` behind it. The `Forbid()` calls are the smaller part of the difference: two pairs take 64 ns and `FindTask()` 15 ns, while one atomic addition with both barriers took 36 ns.[^mutexcost]

The debug kernel is probably not to blame, although it adds tests to each call. The stock kernel 54.30 goes through the same calls, atomic functions and barriers, and its semaphore functions have none of these atomic functions. So "semaphore cheaper than mutex" should hold there too, with other factors.

A real processor will also shift the factors, since an emulator makes exceptions and atomic instructions cheap or expensive in its own way. The last row has a structural reason, though: only `Disable()` and `Enable()` enter supervisor mode. And the nested mutex is cheaper than the free one in 53.89 because it only counts and does not touch the lock word.

When a lock is *contended*, none of this matters. The cost is then two task switches, whatever the type.

---

## Complete Example: Shared Data and a Clean Stop

Two tasks update two fields that must always agree. The main program checks them 200,000 times, then closes the account. `closed` is protected by the same lock as the data. `IExec` comes from the startup code.

```c
#include <stdio.h>

#include <exec/exec.h>
#include <exec/exectags.h>
#include <proto/exec.h>

struct Account
{
    APTR         lock;          /* protects everything below */
    uint32       deposits;
    uint32       balance;       /* rule: balance == deposits * 10 */
    BOOL         closed;
};

struct Clerk
{
    struct Account *account;
    struct Task    *parent;
    uint32          mask;       /* sent twice: first deposit, end */
    uint32          count;      /* written by the clerk only */
};

/* Release and give a waiting task of higher priority its chance now. */
static void release_now(APTR mutex)
{
    IExec->Forbid();
    IExec->MutexRelease(mutex);
    IExec->Permit();
}

static void clerk(struct Clerk *c)
{
    struct Account *a = c->account;

    IExec->MutexObtain(a->lock);
    while (!a->closed) {        /* read under the lock, like all the rest */
        a->deposits++;
        a->balance += 10;
        if (c->count++ == 0)
            IExec->Signal(c->parent, c->mask);
        release_now(a->lock);
        IExec->MutexObtain(a->lock);
    }
    IExec->MutexRelease(a->lock);

    IExec->Forbid();            /* until this task has been removed */
    IExec->Signal(c->parent, c->mask);
}

#define CLERKS 2

int main(void)
{
    static struct Account account;
    static struct Clerk c[CLERKS];
    struct Task *me = IExec->FindTask(NULL);
    int8 sig[CLERKS] = { -1, -1 };
    uint32 checks, bad = 0, wait = 0, started;
    int i, rc = 20;

    account.lock = IExec->AllocSysObjectTags(ASOT_MUTEX,
        ASOMUTEX_Recursive, FALSE, TAG_DONE);
    if (account.lock == NULL)
        return rc;

    for (i = 0; i < CLERKS; i++) {
        sig[i] = IExec->AllocSignal(-1);
        if (sig[i] == -1)
            break;
        c[i].account = &account;
        c[i].parent = me;
        c[i].mask = 1UL << sig[i];
        if (IExec->CreateTaskTags("example.clerk", 0, clerk, 16384,
                AT_Param1, &c[i], TAG_DONE) == NULL)
            break;
        wait |= c[i].mask;
    }

    /* Until every clerk that exists has made a deposit. Without this the
       checks can be over before the first clerk gets the processor. */
    for (started = wait; started != 0; )
        started &= ~IExec->Wait(started);

    if (i == CLERKS) {
        for (checks = 0; checks < 200000; checks++) {
            IExec->MutexObtain(account.lock);
            if (account.balance != account.deposits * 10)
                bad++;
            release_now(account.lock);
        }
        rc = bad ? 10 : 0;
    }

    /* From here on also the way out for a partly failed start. */
    IExec->MutexObtain(account.lock);
    account.closed = TRUE;
    IExec->MutexRelease(account.lock);

    while (wait != 0)
        wait &= ~IExec->Wait(wait);

    printf("%lu deposits, balance %lu, %lu violations\n",
           (unsigned long)account.deposits, (unsigned long)account.balance,
           (unsigned long)bad);
    for (i = 0; i < CLERKS; i++) {
        printf("clerk %d: %lu\n", i, (unsigned long)c[i].count);
        if (sig[i] != -1)
            IExec->FreeSignal(sig[i]);
    }
    IExec->FreeSysObject(ASOT_MUTEX, account.lock);
    return rc;
}
```

```text
272379 deposits, balance 2723790, 0 violations
clerk 0: 212702
clerk 1: 59677
```

The data stayed consistent. The distribution did not: in this run one task did 78 % of the work, in four others 54 to 57 %, although both have the same priority. A lock guarantees exclusion, not fairness. If work must be spread evenly, distribute it with messages.[^example]

The first wait in `main()` is necessary. Without it, two of four runs ended with 0 deposits, because 200,000 checks fit into one quantum.

---

## Lock Order

Two tasks, two locks, opposite order: each holds what the other needs, and both wait forever. exec has no detection for that, and `ObtainSemaphore()` has no time limit. The kernel itself fell into this trap, see [The Known Deadlock](virtual_memory_pager.md#the-known-deadlock) in the page layer.

```mermaid
sequenceDiagram
    participant T1 as Task 1
    participant A as Mutex A
    participant B as Mutex B
    participant T2 as Task 2
    alt Wrong: opposite order, both wait
        T1->>A: MutexObtain(): owner
        T2->>B: MutexObtain(): owner
        T1->>B: MutexObtain(): waits for task 2
        T2->>A: MutexObtain(): waits for task 1
        Note over T1,T2: neither can release, both sleep forever
    else Right: the order cannot be kept, so task 2 does not wait
        T1->>A: MutexObtain(): owner
        T2->>B: MutexObtain(): owner
        T1->>B: MutexObtain(): waits for task 2
        T2->>A: MutexAttempt(): fails
        T2->>B: MutexRelease(): handed over to task 1
        Note over T2: starts again, later
    end
```

*The first three arrows are the same in both halves. The difference is the fourth: task 2 asks without waiting, and gives up what it holds when the answer is no.* The rules that follow from it:

1. **Fix one order** for all locks of a program and write it down next to the declaration.
2. **Do not call foreign code with a lock held**: no hooks, no `DoMethod()`, no DOS functions that may open a requester. You do not know which locks they take.
3. **If the order cannot be kept, do not wait.** Hold A, try B with `MutexAttempt()`. If that fails, release A and start again.
4. `ObtainSemaphoreList()` locks a list of semaphores, but only one task at a time may do so. The autodoc requires a further lock around it, also for a task that wants several but not all locks of the list.[^list]
5. **Ending is a lock order too.** Do not wait for the end of a worker while you hold a lock that it needs.

A task that crashes or is removed keeps its locks. Nothing releases them, and the waiters stay asleep. The same holds for a task suspended by the crash handler ([ExecSG Overview](execsg_overview.md)).

---

## Best Practices

1. Write down next to each lock which data it protects.
2. Use a mutex for your own data; take `Forbid()` only where the documentation of the system asks for it.
3. Keep the locked section short, and compute, allocate and print outside it.
4. Follow the rules under [Lock Order](#lock-order): one fixed order, and no foreign code with a lock held.
5. Release on every path, best through one common exit.
6. End all users of a lock before you free it.
7. Test once with a debug kernel 54.30 or later: it stops a task that releases a lock it does not own.
8. If a more urgent task may wait for a mutex on exec 53.x, put `Forbid()` and `Permit()` around the release.

---

## Pitfalls

### 1. The Borrowed SIGF_SINGLE

```c fragment
/* Wrong: uses the system's bit as a private "done" signal */
IExec->Signal(worker, SIGF_SINGLE);
```

If the worker is waiting for a lock at that moment, this signal ends the wait. Both `ObtainSemaphore()` and `MutexObtain()` then return although the task is **not** the owner.[^single] Two tasks change the data, and the queue still contains a request on a stack that is in use for other things. Always use a bit from `AllocSignal()`:

```c fragment
/* Right: the worker allocated "done_sig" itself and waits for it */
IExec->Signal(worker, 1UL << done_sig);
```

### 2. The Swallowed Stop Signal

```c fragment
/* Wrong: a stop signal that arrives together with the lock is lost */
if (IExec->MutexAttemptWithSignal(lock, stop_mask) != 0)
    return;
work(shared);
IExec->MutexRelease(lock);
```

`MutexAttemptWithSignal()` returns 0 when the lock was obtained, otherwise the signals that interrupted it. If both happen together, the result is 0 **and the signal is gone**. When Ctrl-E arrived together with the hand-over, the function returned 0, and `SetSignal(0, 0)` no longer showed the bit; `AttemptSemaphoreWithSignal()` does the same.[^withsignal] So a signal alone must not carry the information "stop":

```c fragment
/* Right: the flag is the information, the signal only wakes up */
if (IExec->MutexAttemptWithSignal(lock, stop_mask) != 0)
    return;                         /* signaled, we do not own the lock */
if (shared->stop) {                 /* set under the lock by the other side */
    IExec->MutexRelease(lock);
    return;
}
```

### 3. The Forbid() Around a File Operation

```c fragment
/* Wrong: Write() waits, and the wait ends the Forbid() */
IExec->Forbid();
IDOS->Write(file, table, size);
IExec->Permit();
```

Other tasks change `table` while the file system reads it. A mutex stays locked while its owner waits:

```c fragment
/* Right */
IExec->MutexObtain(table_lock);
IDOS->Write(file, table, size);
IExec->MutexRelease(table_lock);
```

### 4. Readers Can Lock Out a Writer Forever

Shared access is granted when the semaphore has no exclusive owner, even if a writer is already waiting. Two readers with overlapping access kept a writer of *higher* priority out for a whole test, 1.4 s and 182,085 read accesses, until they stopped.[^starve] If the data has readers all the time, use exclusive access, or let readers check a "writer waiting" flag.

### 5. One Release Too Many

```c fragment
/* Wrong: releases even if the lock was not obtained */
if (IExec->MutexAttempt(lock))
    work(shared);
IExec->MutexRelease(lock);
```

A semaphore complains about it. `ReleaseSemaphore()` on a free semaphore re-initializes it and raises an alert (`0x01000008`) in 54.30 and 54.57. 53.89 raises it only if the nest count is already negative, so the first surplus call passes in silence; see [Kernel and DOS History](../16_updates/kernel_dos_history.md#what-the-hotfix-repaired).

A mutex gives no alert. The debug kernels 54.30 and 54.57 stop the task with the assertion on the owner, for both types. In the other kernels the damage depends on the type:[^surplus]

- **Recursive (the default):** the call returns silently, and the nesting count is −1 instead of 0. From then on the mutex never becomes free again. The next correct pair of `MutexObtain()` and `MutexRelease()` leaves it locked, and `MutexAttempt()` of another task returns 0 although nobody holds it. The error shows in a place that is correct.
- **Not recursive:** the release code expects a waiter and finds none. The debug kernel 53.89 stops the task with `ASSERTION FAILED (pWaiter != 0)`. The stock kernel has no assertion and reads through the `NULL` pointer.

Pair the calls in one function, with one exit:

```c fragment
/* Right */
if (IExec->MutexAttempt(lock)) {
    work(shared);
    IExec->MutexRelease(lock);
}
```

### 6. Freeing a Lock in Use

Waiters are linked into the object. End all tasks that know the lock first, then free it. Taking the lock before `FreeSysObject()` does not help: tasks may be waiting behind you.

### 7. The volatile Counter

```c fragment
/* Wrong if two tasks do it, "volatile" or not */
shared->counter++;
```

`volatile` is enough for a single flag that one side writes. A sequence such as `counter++` consists of three instructions, and a task switch can happen between them. In a loop that does only this, expect the error perhaps once in millions of passes.[^volatile] Take the lock, as in [Basic Use](#basic-use), or give each task a counter of its own. For a single word there is a third way without a lock: `__sync_fetch_and_add(&shared->counter, 1)`, which GCC turns into a loop of the atomic instruction pair `lwarx` and `stwcx.`; [Memory Order and Atomic Operations](../17_powerpc/memory_model_and_atomics.md#atomic-updates-with-lwarx-and-stwcx) explains it and shows the test.

---

## Compared With Other Systems

| AmigaOS 4 | AmigaOS 3.x | Linux and POSIX | Windows | Where the comparison ends |
|---|---|---|---|---|
| Mutex | none | `pthread_mutex_t`, recursive type | `CRITICAL_SECTION` | works between programs without a name or a handle, and stays locked when the program that owns it ends |
| `SignalSemaphore` | the same | `pthread_rwlock_t` | slim reader/writer lock | also recursive; not a counting semaphore such as `sem_t` |
| `MutexAttemptWithSignal()` | none | none: a signal does not end `pthread_mutex_lock()` | `WaitForMultipleObjects()` on a mutex and an event | a signal that arrives together with the lock is lost |
| `Forbid()` | the same | `preempt_disable()` inside the kernel | none for programs; a driver can raise the IRQL (interrupt request level) | any program may call it, and waiting ends it |
| `Disable()` | the same, but cheap | `local_irq_disable()` inside the kernel | none for programs; `_disable()` in kernel mode | any program may call it |

The differences that matter most in practice:[^others]

- **No kernel object, no cleanup.** Like an ordinary POSIX mutex, and unlike a *robust* one or a file lock, an exec lock does not notice that its owner has gone.
- **There is no condition variable.** Use a signal: release the lock, then `Wait()`. A signal that arrives between the two steps stays pending, so nothing is lost.
- **`Forbid()` is not a spinlock.** It has no address and stops everybody. It also does not stop interrupts, unlike `spin_lock_irqsave()`; that is `Disable()`.
- **Coming from 3.x:** the habit of `Forbid()` around each list was good for a 7 MHz machine. A mutex costs three to eleven times as much, still far below a microsecond in our measurements, and does not stop the audio task. `Disable()` as "a slightly stronger `Forbid()`" is now the most expensive choice.

---

## FAQ

**Mutex or semaphore?** A mutex for exclusive access, a semaphore if several readers shall work at the same time or if other programs must find the lock by name. The speed is no argument: both are far below a microsecond on a free lock.

**Can I obtain a lock with a time limit?** Not directly. Send yourself a request to [timer.device](../09_devices/timer_device.md) and wait with `MutexAttemptWithSignal()` for the lock or the signal of the timer port. If you get the lock first, cancel the request with `AbortIO()` and `WaitIO()`.

**May I hold a lock while I wait for something else?** Yes, unlike `Forbid()` it stays locked. Everybody who needs the lock then waits with you.

---

## References

- SDK 54.25: `exec/semaphores.h`, `exec/exectags.h`, `exec/tasks.h`, `interfaces/exec.h`
- SDK 54.25 autodocs: `exec.doc` (`ObtainSemaphore`, `ObtainSemaphoreShared`, `ReleaseSemaphore`, `Procure`, `ObtainSemaphoreList`, `AttemptSemaphoreWithSignal`, `MutexObtain`, `MutexRelease`, `MutexAttempt`, `MutexAttemptWithSignal`, `ASOT_MUTEX`, `ASOT_SEMAPHORE`, `Forbid`, `Permit`, `Disable`, `Enable`)
- x5000-emu, `docs/os4-pager-deadlock.md` (a lock order error in the kernel)

## See Also

- [Messages and Signals](messages_and_signals.md)
- [Tasks and Scheduling](tasks_and_scheduling.md)
- [Interrupts and Exceptions](interrupts_and_exceptions.md)
- [Kernel Locks and Deadlocks](kernel_locks_and_deadlocks.md)
- [Virtual Memory and Pager](virtual_memory_pager.md)
- [Memory](memory.md)

[^late]: Timed on the emulated X5000 with the waiter one priority level above. Semaphore, 53.89: 6 of 6 tests, waiter running 8 to 50 µs after the release. Mutex, 53.89: mostly 0.3 to 10 ms, once 32 µs and once 50 ms. Mutex, 54.30 and 54.57: before the return in 6 of 6 tests, after 8 to 164 µs. The cause was read in the disassembly of 53.89 and 54.30.
[^tools]: Introduction of the mutex and the missing name tag: `exec.doc`, `MutexObtain` and `ASOT_MUTEX`.
[^cost]: Exec 53.89, 54.30 and 54.57, `kernel.debug` in each case, 20,000 pairs in a loop, best of several loops. No stock kernel and no real hardware was timed.
[^mutexcost]: Calls and barriers from the disassembly; the single times measured on the same emulated machine. Stock kernel 54.30: 0x010595B4–0x01059828. That the order also holds for the stock kernels is our conclusion from its code.
[^forbid]: Disassembly of exec 53.89; the values of the byte and the soft interrupt within `Forbid()` were checked on the emulated X5000.
[^disable]: Disassembly of exec 53.89 and of the stock X5000 kernels 54.30 (0x010371A8) and 54.57 (0x0103A588); the counters were read on the emulated X5000. The limit of 250 µs is in `exec.doc/Disable`. Kernel addresses in these footnotes are link addresses; in a running X5000 the kernel's code lies 0x007FFF80 higher, see [Relocation](../02_boot/kicklayout_and_loader.md#relocation).
[^sem]: Disassembly of `kernel.debug` 53.89. `ObtainSemaphore()` and `ReleaseSemaphore()` were also read in both 54.30 kernels.
[^upgrade]: Documented in `exec.doc/ObtainSemaphoreShared`.
[^inherit]: Measured on the emulated X5000 with exec 53.89, 54.30 and 54.57, for exclusive, shared and mutex locks: an owner at priority −3 stayed at −3 while a task of priority 2 waited. The medium task at 0 in the picture is an example that follows from it.
[^gfx]: Disassembly of graphics 54.248, 0x0104F27C–0x0104F2D0; the log line is from a system with graphics 54.226.
[^procure]: `exec.doc/Procure` and `exec.doc/Vacate`, and the code of both functions. They were not run.
[^mutex]: Disassembly of the debug and stock kernels 53.89, which contain the same code, and of 54.30, which has the fields at the same offsets. Defaults from `exec.doc/ASOT_MUTEX`, the quotation from `exec.doc/MutexObtain`. The answer of `MutexAttempt()` was tested on 53.89.
[^owner]: Quotation from `exec.doc/MutexRelease`. The test, or its absence, was read in the kernels named; the assertion of 54.30 was also seen on the emulated X5000 and Pegasos II.
[^delay]: Five runs for each variant. A second series of five gave 255 to 2060 µs for the first variant, again with 0 of 5 before the return. The lowest row of the picture shows the six tests with 54.30 and 54.57; the variant with `Reschedule()` is in the table only.
[^example]: All runs on the emulated X5000.
[^list]: Documented in `exec.doc/ObtainSemaphoreList`.
[^single]: Tested with both lock types on the emulated X5000, exec 53.89.
[^withsignal]: Tested on the emulated X5000, exec 53.89.
[^starve]: Emulated X5000, exec 53.89; the condition for shared access was read in the code.
[^surplus]: Semaphore: disassembly of 53.89, 54.30 and 54.57. Mutex: both cases were run with the debug kernel 53.89. The stock 54.30 has the same code for the recursive case; that and the `NULL` pointer were read and not run.
[^volatile]: An estimate from the length of the window, not a measurement.
[^others]: AmigaOS 3.x: [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2), `exec.doc/Forbid`, `Disable`, `ObtainSemaphore` and `ObtainSemaphoreShared`, and `exec/ables.i`, where `Disable()` is two instructions. POSIX: [pthread_mutex_lock(3p)](https://man7.org/linux/man-pages/man3/pthread_mutex_lock.3p.html), [pthread_rwlock_rdlock(3p)](https://man7.org/linux/man-pages/man3/pthread_rwlock_rdlock.3p.html), [pthread_mutexattr_setrobust(3)](https://man7.org/linux/man-pages/man3/pthread_mutexattr_setrobust.3.html), [flock(2)](https://man7.org/linux/man-pages/man2/flock.2.html), [sem_overview(7)](https://man7.org/linux/man-pages/man7/sem_overview.7.html). Linux kernel: [preemption](https://docs.kernel.org/locking/preempt-locking.html), [locking](https://docs.kernel.org/kernel-hacking/locking.html). Windows: [critical sections](https://learn.microsoft.com/en-us/windows/win32/sync/critical-section-objects), [SRW locks](https://learn.microsoft.com/en-us/windows/win32/sync/slim-reader-writer--srw--locks), [WaitForMultipleObjects](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-waitformultipleobjects), [hardware priorities](https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/managing-hardware-priorities), [`_disable()`](https://learn.microsoft.com/en-us/cpp/intrinsics/disable).
[^layout]: `exec/semaphores.h`; offsets computed by the compiler, see [ExecBase and Structures](execbase_and_structures.md#nodes-lists-ports-requests-locks). The request on the stack and the walk back to the semaphore: disassembly of `ObtainSemaphore()` in the stock kernel 53.89 and memory of a hung emulated X5000, x5000-emu, `docs/os4-internals.md` §5.2. The same document lists the layout of the mutex object as an open question.
