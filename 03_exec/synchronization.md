[← Home](../README.md) · [Exec](README.md)

# Synchronization — Mutex, SignalSemaphore, Forbid(), Disable()

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE (exec 53.x); disassembled with exec 53.89; the wake-up, the costs and the priority test were repeated with 54.30 and 54.57

## Overview

Give a mutex to a task of higher priority that waits for it, and expect that task to run. With a `SignalSemaphore` it does: in 6 of 6 tests the waiter was running before `ReleaseSemaphore()` returned, 8 to 50 µs later. With the newer mutex of exec 53.89 it did not: `MutexRelease()` returned first every time, and the waiter started later, mostly after 0.3 to 10 ms, once after 32 µs and once after 50 ms `[Live, emulated]`. It owned the lock all that time and did nothing with it.

The reason is one missing test. Both locks protect their bookkeeping with the `Forbid()` counter. `ReleaseSemaphore()` ends with `Permit()`, which looks for a pending task switch. `MutexRelease()` in exec 53.89 only decrements the counter `[RE]`. The wake-up is not lost; it takes effect at the next interrupt or system call that checks for it. **exec 54.30 and 54.57 call the real `Permit()`**, and there the waiter ran first in 6 of 6 tests `[Live]` `[RE]` 54.30. Programs that must run on FE Update 1 still have to expect the delay.

AmigaOS 4 offers four tools, and they differ in *whom they stop*:

| Tool | Stops | May the holder wait? | Available since |
|---|---|---|---|
| Mutex | tasks that ask for the same mutex | yes | V52 `[AutoDoc]` |
| `SignalSemaphore` | tasks that ask for the same semaphore; readers can share | yes | 3.x and before |
| `Forbid()` | all other tasks | no, waiting ends the protection | always |
| `Disable()` | all other tasks and all interrupts | no | always |

Semaphores, `Forbid()` and `Disable()` keep the meaning they have in 3.x. New are the mutex and the `...WithSignal()` calls. What changed completely is the relation of the costs: `Forbid()` is still almost free, but `Disable()` now needs a trip into supervisor mode. Measured with the debug kernels under emulation, an uncontended mutex costs less than a semaphore in exec 53.89 and about three times as much in 54.x, still about half of `Disable()`. For the stock kernels only the code was compared, see [Cost](#cost).

---

## Which One to Use

| Situation | Use | Why not the others |
|---|---|---|
| Data shared by your own tasks | mutex | opaque object, detects nesting errors if not recursive. Not the faster one in 54.x, see [Cost](#cost) |
| Many readers, few writers | `SignalSemaphore`, shared | a mutex has no shared mode. Mind [writer starvation](#4-readers-can-lock-out-a-writer-forever) |
| Wait for a lock *or* a break signal | `MutexAttemptWithSignal()` or `AttemptSemaphoreWithSignal()` (V53.77) | a blocking call cannot be interrupted |
| Wait for several locks and messages at once | `Procure()` | result comes as a message |
| A lock that other programs find by name | public semaphore, `ASOSEM_Name` | mutexes have no name tag `[AutoDoc]` |
| A structure of the system whose documentation asks for `Forbid()`, e.g. `FindPort()` | `Forbid()` | the system takes no lock that you could share |
| A few fields shared with an interrupt handler | `Disable()`, a few instructions | an interrupt cannot wait for a lock, and does not respect `Forbid()` |
| Hand over data and responsibility | [a message](messages_and_signals.md) | no shared state, no lock |

---

## Cost

One pair of calls, uncontended. Emulated X5000, debug kernels, 20,000 pairs in a loop, best of several loops, in nanoseconds `[Live, emulated]`:

| Pair | exec 53.89 | 54.30 | 54.57 |
|---|---|---|---|
| `Forbid()`, `Permit()` | 34 | 32 | 32 |
| `MutexObtain()`, `MutexRelease()`, mutex already held by the caller | 67 | 230 | 240 |
| `MutexObtain()`, `MutexRelease()`, mutex free | 92 | 310 | 342 |
| `ObtainSemaphoreShared()`, `ReleaseSemaphore()` | 108 | 102 | 104 |
| `ObtainSemaphore()`, `ReleaseSemaphore()` | 111 | 107 | 111 |
| `Disable()`, `Enable()` | 633 | 527 | 616 |

The mutex changed places. 53.89 has its whole code in line. A pair in 54.30 calls `FindTask()`, two `Forbid()` and `Permit()` pairs, and four small atomic functions, each with a `sync` and an `isync` behind it `[RE]`. The calls of `Forbid()` and `Permit()` are only the smaller part of the difference: two pairs take 64 ns and `FindTask()` 15 ns, while one atomic addition with both barriers took 36 ns `[Live, emulated]`.

**Is the debug kernel the reason?** All three guests ran `kernel.debug`, which adds tests of the debug level to each call. The stock kernel 54.30 has the same sequence of calls, atomic functions and barriers (0x010595B4–0x01059828), and its semaphore functions have none of these atomic functions `[RE]`. So the order "semaphore cheaper than mutex" probably holds there too, with other factors `[Inferred]`. No stock kernel was timed.

On a real processor the factors will differ, because the emulator makes exceptions and atomic instructions cheap or expensive in its own way. The order has a structural reason, though: `Disable()` and `Enable()` are the only ones in this table that enter supervisor mode. The nested mutex is cheaper than the free one because it only counts and does not touch the lock word `[RE]` exec 53.89.

The cost of a *contended* lock is two task switches and does not depend on the type.

---

## Forbid() and Disable()

### Forbid()

A byte in ExecBase counts. The code is one load, one addition and one store `[RE]`. The scheduler tests the byte and does not switch while it is 0 or more. In a running task the byte reads −1; within `Forbid()` it reads 0 `[Live]`.

`Permit()` decrements it. If the result is negative and `Disable()` is not active either, it checks `SysFlags` for a pending switch and performs it at once `[RE]`.

- Interrupts continue, including soft interrupts: `Cause()` within `Forbid()` ran the handler before it returned `[Live]`.
- The counter is saved per task. When the holder waits, others run normally. When it returns, the `Forbid()` is in force again.
- Every function that may wait ends the protection: I/O, DOS, `ObtainSemaphore()`, and also memory allocation, see [Memory](memory.md).

`Forbid()` does not extend to a second processor core. Under exec 53.x only one core runs tasks ([Tasks and Scheduling](tasks_and_scheduling.md#multiple-cores)), so the question does not arise there.

### Disable()

On the 68k `Disable()` was a write to a hardware register. On PowerPC the interrupt switch is bit EE (External Interrupt Enable) of the machine state register, and user mode cannot change it. So `Disable()` enters supervisor mode, clears EE, returns and increments `IDNestCnt`. It does so on every call, also when nested `[RE]` exec 53.89, and the stock X5000 kernels 54.30 (0x010371A8) and 54.57 (0x0103A588). The change log of 54.28 announces a "delayed disable" for the multicore scheduler that avoids this ([Kernel and DOS History](../16_updates/kernel_dos_history.md#other-kernel-changes)); these two kernels do not use it in `Disable()`. `Enable()` decrements, and at the outermost level sets EE again, runs soft interrupts that have queued up, and then a pending task switch `[RE]`.

`Disable()` does not touch the `Forbid()` counter: within it `IDNestCnt` read 0 and `TDNestCnt` still −1 `[Live]`. It still implies `Forbid()`, because the switch code tests both.

The autodoc allows about 250 µs `[AutoDoc]` `exec.doc/Disable`. The number is as old as the floppy drive, but the consequences are current: while EE is off there are no timer replies, no quantum and no network interrupts.

---

## SignalSemaphore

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

`ObtainSemaphore()` `[RE]` exec 53.89:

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

Properties that follow from the code:

- **First come, first served.** Priority plays no role in the queue.
- **No priority inheritance.** If a task of low priority holds the lock and a task of medium priority computes, a waiter of high priority waits for the medium one. Keep the locked section short, or raise the priority of the holder. The picture below shows the case. The same holds for the mutex: an owner at priority −3 stayed at −3 while a task of priority 2 waited, for exclusive, shared and mutex locks `[Live]` exec 53.89, 54.30 and 54.57.
- **graphics.library is the exception.** The log of a debug kernel may show `Changing Background CLI priority to 1 (by Task compose.task)`. That is not exec: the board lock of graphics.library has its own queue and raises each holder to the highest waiting priority with `SetTaskPri()`, until the release `[RE]` graphics 54.248, 0x0104F27C–0x0104F2D0; the log line is from 54.226 `[Live]`.
- **Nesting by owner.** The same task may obtain repeatedly and must release as often.
- **Shared to exclusive is a deadlock.** A reader that asks for exclusive access waits for itself; the autodoc forbids it `[AutoDoc]` `exec.doc/ObtainSemaphoreShared`. Exclusive to shared works and just nests.

<img src="assets/priority_inversion.svg" width="960" alt="Time lanes of three tasks. The low task obtains the lock, the high task asks for it and waits. The medium task computes, so the low task cannot run and release the lock. The high task runs only after the medium task has finished and the low task has released.">

*Priority inversion, schematic. The owner at −3 that was not raised for a waiter at 2 is measured on the emulated X5000 `[Live]` exec 53.89, 54.30 and 54.57; the medium task at 0 is an example that follows from it `[Inferred]`.*

`Procure()` puts a message into the same queue. When the lock is granted, the message comes to its reply port with `ssm_Semaphore` set. Before the call, `ln_Name` of the message must be 0 for exclusive or 1 for shared access; other values are not valid `[AutoDoc]` `exec.doc/Procure`. `Vacate()` withdraws a request that has not been granted, and the message then comes back with `ssm_Semaphore` = `NULL` `[AutoDoc]` `exec.doc/Vacate`.

---

## Mutex

A mutex is an opaque object from `AllocSysObject(ASOT_MUTEX)`. It is recursive by default; `ASOMUTEX_Recursive` set to `FALSE` changes that `[AutoDoc]` `exec.doc/ASOT_MUTEX`. A non-recursive mutex helps to find errors: `MutexAttempt()` by the owner then returned 0 `[Live]`, while `MutexObtain()` would block the task forever.

exec keeps a lock word, a nesting count, a waiter list and the owner in it, at the same offsets in 53.89 and 54.30 `[RE]`. `MutexObtain()` in 53.89:

1. Increment the `Forbid()` counter in line.
2. Try to change the lock word from 0 to 1 with `lwarx` and `stwcx.`, the atomic load and store pair of the PowerPC.
3. On success store the owner, decrement the counter, done.
4. Otherwise queue up, `Wait(SIGF_SINGLE)`, decrement the counter.

The autodoc says the uncontended case works "without the use of Forbid/Permit locking" `[AutoDoc]` `exec.doc/MutexObtain`. In 53.89 the functions `Forbid()` and `Permit()` are indeed not called, but their counter is used `[RE]`. The stock kernel contains the same code as the debug kernel. In 54.30 the functions are called.

`MutexRelease()` hands over to the first waiter as the semaphore does. The autodoc notes "that no ownership test is made" `[AutoDoc]` `exec.doc/MutexRelease`: any task can release any mutex, by mistake too. This is true for the stock kernels 53.89 and 54.30. The debug kernels 54.30 and 54.57 do test it, and stop the task with `ASSERTION FAILED (IExec->FindTask(NULL) == mx->Owner)` `[RE]`; with 54.30 this was seen on the emulated X5000 and Pegasos II `[Live]`. Test a program once with a debug kernel.

### The Late Wake-Up in exec 53.89

The autodoc says that a release "might result in a reschedule". In 54.30 and 54.57 it does: the waiter ran before the return in 6 of 6 tests, 8 to 164 µs after the release `[Live, emulated]`. In exec 53.89 the release leaves the request pending. Three variants, five runs each, waiter one priority level above the releasing task `[Live, emulated]`. In each of them the waiter *owns* the lock from the release on; the question is when it *runs*:

<img src="assets/mutex_release_late_wakeup.svg" width="960" alt="Three releases of a mutex with bars for the lock owner and for the running task. In exec 53.89 the waiter owns the lock but does not run for 1710 to 50,104 microseconds. With Forbid() and Permit() around the release, and in 54.30 and 54.57, it runs before the call returns">

*Emulated X5000 `[Live, emulated]`. Upper two rows: five runs each with exec 53.89; lowest row: the six tests with 54.30 and 54.57 above. The third variant, with `Reschedule()`, is in the table only.*

| Release with | Waiter ran before the release returned | Delay |
|---|---|---|
| `MutexRelease()` | 0 of 5 | 1710 to 50,104 µs |
| `Forbid()`, `MutexRelease()`, `Permit()` | 5 of 5 | 12 to 47 µs |
| `MutexRelease()`, `Reschedule()` | 5 of 5 | 14 to 65 µs |

The delay depends on what happens next in the system. A second series of five gave 255 to 2060 µs for the first variant, again with 0 of 5 before the return.

What the delay means depends on the program. If the releasing task soon waits or makes a system call that ends in `Permit()` or `Enable()`, nobody notices. If it computes, an audio or input task can miss its deadline by up to a quantum. Use the second variant when a more urgent task may be waiting, or use a semaphore. The wrapper costs one `Forbid()` pair and is also correct with the later kernels.

---

## Complete Example: Shared Data and a Clean Stop

Two tasks update two fields that must always agree. The main program checks them 200,000 times, then closes the account. `closed` is protected by the same lock as the data. Run on the emulated X5000 `[Live]`; `IExec` comes from the startup code.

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

The data stayed consistent. The distribution did not: in this run one task did 78 % of the work, in four others 54 to 57 %, although both have the same priority. The first wait in `main()` is necessary: without it, two of four runs ended with 0 deposits, because 200,000 checks fit into one quantum. A lock guarantees exclusion, not fairness. If work must be spread evenly, distribute it with messages.

---

## Lock Order

Two tasks, two locks, opposite order: each holds what the other needs, and both wait forever. exec has no detection for that, and `ObtainSemaphore()` has no time limit. The kernel itself is an example, see [The Known Deadlock](virtual_memory_pager.md#the-known-deadlock) in the page layer.

1. **Fix one order** for all locks of a program and write it down next to the declaration.
2. **Do not call foreign code with a lock held**: no hooks, no `DoMethod()`, no DOS functions that may open a requester. You do not know which locks they take.
3. **If the order cannot be kept, do not wait.** Hold A, try B with `MutexAttempt()`. If that fails, release A and start again.
4. `ObtainSemaphoreList()` locks a list of semaphores, but only one task at a time may do so. The autodoc requires a further lock around it, also for a task that wants several but not all locks of the list `[AutoDoc]` `exec.doc/ObtainSemaphoreList`.
5. **Ending is a lock order too.** Do not wait for the end of a worker while you hold a lock that it needs.

A task that crashes or is removed keeps its locks. Nothing releases them, and the waiters stay asleep. The same holds for a task suspended by the crash handler ([ExecSG Overview](execsg_overview.md)).

---

## Pitfalls

### 1. SIGF_SINGLE Belongs to the Locks

```c fragment
/* Wrong: uses the system's bit as a private "done" signal */
IExec->Signal(worker, SIGF_SINGLE);
```

If the worker is waiting for a lock at that moment, this signal ends the wait. Tested with both types: `ObtainSemaphore()` and `MutexObtain()` returned although the task was **not** the owner `[Live]`. Then two tasks change the data, and the queue still contains a request on a stack that is in use for other things. Always use a bit from `AllocSignal()`.

### 2. "MutexAttemptWithSignal() Reports Every Signal"

It returns 0 when the lock was obtained, otherwise the signals that interrupted it. If both happen together, the result is 0 **and the signal is gone**: Ctrl-E arrived together with the hand-over, the function returned 0, and `SetSignal(0, 0)` no longer showed the bit. The result was the same with `AttemptSemaphoreWithSignal()` `[Live]`. So a signal alone must not carry the information "stop":

```c fragment
/* Right: the flag is the information, the signal only wakes up */
if (IExec->MutexAttemptWithSignal(lock, stop_mask) != 0)
    return;                         /* signaled, we do not own the lock */
if (shared->stop) {                 /* set under the lock by the other side */
    IExec->MutexRelease(lock);
    return;
}
```

### 3. "Forbid() Protects My File Operation"

```c fragment
/* Wrong: Write() waits, and the wait ends the Forbid() */
IExec->Forbid();
IDOS->Write(file, table, size);
IExec->Permit();
```

Other tasks change `table` while the file system reads it. Use a mutex, which stays locked while its owner waits.

### 4. Readers Can Lock Out a Writer Forever

Shared access is granted when the semaphore has no exclusive owner, even if a writer is already waiting `[RE]`. Two readers with overlapping access kept a writer of *higher* priority out for the whole duration of the test, 1.4 s and 182,085 read accesses, until they stopped `[Live, emulated]`. If the data has readers all the time, use exclusive access, or let readers check a "writer waiting" flag.

### 5. One Release Too Many

`ReleaseSemaphore()` on a free semaphore re-initializes it and raises an alert (`0x01000008`) in 54.30 and 54.57. 53.89 raises it only if the nest count is already negative, so the first surplus call passes in silence; see [Kernel and DOS History](../16_updates/kernel_dos_history.md#the-hotfix-checked-in-the-code) `[RE]`. A mutex gives no alert. The debug kernels 54.30 and 54.57 stop the task with the assertion on the owner, for both types. In the other kernels the damage depends on the type:

- **Recursive (the default):** the call returns silently, and the nesting count is −1 instead of 0. From then on the mutex never becomes free again. The next correct pair of `MutexObtain()` and `MutexRelease()` left it locked, and `MutexAttempt()` of another task returned 0 although nobody held it `[Live]` (53.89); the stock 54.30 has the same code `[RE]`. The error shows in a place that is correct.
- **Not recursive:** the release code expects a waiter and finds none. The debug kernel 53.89 stopped the task with `ASSERTION FAILED (pWaiter != 0)` `[Live]`. The stock kernel has no assertion and reads through the `NULL` pointer `[RE]`.

Pair the calls in one function, with one exit.

### 6. Freeing a Lock in Use

Waiters are linked into the object. End all tasks that know the lock first, then free it. Taking the lock before `FreeSysObject()` does not help: tasks may be waiting behind you.

### 7. "volatile Is Enough on One Core"

It is for a single flag that one side writes. A sequence such as `counter++` consists of three instructions, and a task switch can happen between them. In a loop that does only this the error may appear once in millions of passes `[Inferred]`.

---

## What Programmers From Other Systems Get Wrong

- **No kernel object, no cleanup.** Unlike a Linux robust mutex or a file lock, an exec lock does not notice that its owner has gone.
- **There is no condition variable.** Use a signal: release the lock, then `Wait()`. A signal that arrives between the two steps stays pending, so nothing is lost.
- **`Forbid()` is not a spinlock.** It has no address and stops everybody. It also does not stop interrupts, unlike `spin_lock_irqsave()`; that is `Disable()`.
- **Coming from 3.x:** the habit of `Forbid()` around each list was good for a 7 MHz machine. Today a mutex costs three to eleven times as much, still far below a microsecond here, and does not stop the audio task. `Disable()` as "a slightly stronger `Forbid()`" is now the most expensive choice.

---

## Unknown or Not Tested

- Cost on real hardware.
- The effect of one release too many on a mutex in the stock kernel 54.x was read in the code (54.30) and not run.
- `Procure()` and `Vacate()` were read in the code and not run.

## References

- SDK 54.25: `exec/semaphores.h`, `exec/exectags.h`, `exec/tasks.h`, `interfaces/exec.h`
- SDK 54.25 autodocs: `exec.doc` (`ObtainSemaphore`, `ObtainSemaphoreShared`, `ReleaseSemaphore`, `Procure`, `ObtainSemaphoreList`, `AttemptSemaphoreWithSignal`, `MutexObtain`, `MutexRelease`, `MutexAttempt`, `MutexAttemptWithSignal`, `ASOT_MUTEX`, `ASOT_SEMAPHORE`, `Forbid`, `Permit`, `Disable`, `Enable`)
- exec 53.89 kernel.debug, disassembly of the functions named above; the mutex functions also in the stock kernel 53.89; `MutexObtain`, `MutexRelease`, `ObtainSemaphore` and `ReleaseSemaphore` in both 54.30 kernels
- x5000-emu, `docs/os4-pager-deadlock.md` (a lock order error in the kernel)

## See Also

- [Messages and Signals](messages_and_signals.md)
- [Tasks and Scheduling](tasks_and_scheduling.md)
- [Interrupts and Exceptions](interrupts_and_exceptions.md)
- [Kernel Locks and Deadlocks](kernel_locks_and_deadlocks.md)
- [Virtual Memory and Pager](virtual_memory_pager.md)
- [Memory](memory.md)
