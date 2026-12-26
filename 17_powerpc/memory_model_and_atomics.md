[← Home](../README.md) · [PowerPC](README.md)

# Memory Order and Atomic Operations — Barriers, lwarx/stwcx., Device Registers

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE on all PowerPC models; differences between the kernels of exec 53.89, 54.30 and 54.57 are marked

## Overview

An operation on memory is *atomic* if nobody can come between its parts. *Memory order* is the order in which others, such as a graphics card or a second processor core, see the loads and stores of your program. On a PowerPC neither comes for free: adding 1 to a variable takes three instructions, and the processor may perform independent memory accesses in another order than the program wrote them.

You need the first subject as soon as two tasks, or a task and an interrupt handler, change the same variable. You need the second when you write a driver, because a card must find its data complete before it is told to start. An ordinary program that protects its data with a [mutex](../03_exec/synchronization.md) needs neither.

How much is at stake shows a small test. Two tasks add 1 to the same counter, 3,000,000 times each, and the counter ends at 4,474,230. This happens with one CPU core and no other device that writes to memory. A second counter in the same loop, updated with the instruction pair `lwarx` and `stwcx.`, ends at exactly 6,000,000.[^counter]

The tools are few: `lwarx` and `stwcx.` for atomic updates, and the *barriers* `sync`, `lwsync` and `eieio` for order. AmigaOS has no public function for either, so you use the built-in functions of GCC or a few lines of inline assembly. This article shows both, explains the rules of the processor, and says which barriers the kernel itself uses.

You should know what a task is ([Tasks and Scheduling](../03_exec/tasks_and_scheduling.md)). The notation for inline assembly is explained in [Instruction Set](instruction_set.md#inline-assembly).

---

## Basic Use

A counter that several tasks change, with a built-in function of GCC:

```c fragment
static volatile uint32 users;

__sync_fetch_and_add(&users, 1);        /* atomic: no update can get lost */
```

Data for a device, then the register that starts it, often called a *doorbell*:

```c fragment
descriptor->length = 1500;
descriptor->owner  = DEVICE;
__asm__ volatile ("sync" : : : "memory");   /* the stores above come first */
card->doorbell     = 1;
```

Both are excerpts, and the types of the second one belong to an imaginary card. GCC 11.5.0 turns the first into a `lwarx`/`stwcx.` loop with `sync` in front and `isync` behind it.[^builtin] A descriptor in cached memory also needs a write-back of the cache before the `sync`, see [Caches and DMA](caches_and_dma.md#descriptors-in-memory).

### Which Tool When

| Situation | Use | Not |
|---|---|---|
| Counter, bit mask, reference count shared by tasks | `lwarx`/`stwcx.` loop | `volatile`; it does not make an update atomic |
| The same word changed by a task and an interrupt handler | `lwarx`/`stwcx.` loop in both, or `Disable()` in the task | a mutex; a handler must not wait |
| Several fields that belong together | mutex or semaphore | several atomic operations |
| Buffer in memory, then a doorbell register | `sync` between them | `eieio`: it does not order normal memory against [device memory](#the-barriers) |
| Buffer that a device reads by DMA | `StartDMA()`/`EndDMA()`, then `sync`, then the doorbell | a barrier alone; it orders, it does not write back caches |
| Two writes to registers of one PCI card | nothing on the X5000; `eieio` in code for all machines | |
| A write to a register, then a read of another one | `eieio` or `sync` between them | trust in [rule 3](#what-the-cpu-may-reorder) |
| Commands in video memory, then a register | `sync` between them | |
| Changed instructions | [CacheClearE()](caches_and_dma.md) | `isync` alone |

---

## Two Different Problems

### Atomicity: a Lost Update

Each increment is a load, an addition and a store, and a task switch between the load and the store lets one task write back a stale value.

One lost update and its cure, step by step, with 5, 6 and 7 as example values:

```mermaid
sequenceDiagram
    participant A as Task A
    participant M as Counter
    participant B as Task B
    Note over A,B: Plain load, add, store
    A->>M: load
    M-->>A: 5
    Note over A,B: task switch
    B->>M: load
    M-->>B: 5
    B->>M: store 6
    Note over A,B: task switch back
    A->>M: store 6
    Note over A,B: two increments, counter 6, one update lost
    Note over A,B: The same with lwarx and stwcx.
    A->>M: lwarx
    M-->>A: 5, reserved
    Note over A,B: task switch, the kernel drops the reservation
    B->>M: lwarx
    M-->>B: 5, reserved
    B->>M: stwcx. 6, stored
    Note over A,B: task switch back
    A-xM: stwcx. 6, nothing stored
    A->>M: lwarx again
    M-->>A: 6, reserved
    A->>M: stwcx. 7, stored
```

The kernel drops the reservation on purpose, with a dummy `stwcx.` in the code that loads the registers of the next task: [What a Task Switch Saves and Restores](../03_exec/tasks_and_scheduling.md#what-a-task-switch-saves-and-restores).

Besides `lwarx`/`stwcx.`, a mutex, `Forbid()` or `Disable()` solve the problem.

### Order: a Card That Starts Too Early

The second problem is harder to see. Others may see your memory accesses in an order different from that of the program, and the PowerPC architecture allows this for ordinary memory. The tools against it are the barriers. ExecSG schedules on one core only, and a core always sees its own accesses in program order, so tasks do not notice. A graphics card, a DMA engine and a register block do.

---

## What the CPU May Reorder

Freescale's manuals call loads and stores *weakly ordered*. Four orders hold without any barrier:[^order]

1. Accesses to overlapping addresses keep their order. Your own code reads what it wrote.
2. An access that depends on the data of an earlier load waits for that load. `node = list->head; x = node->value;` is safe.
3. Stores to memory that is caching-inhibited *and* guarded stay in order among themselves; so do loads.
4. A load followed by a store stays in order. This is a promise of Freescale cores. The manual warns that others may not give it.

Everything else is free, in particular the case that looks harmless:

```c fragment
descriptor->length = 1500;      /* ordinary memory */
descriptor->owner  = DEVICE;    /* ordinary memory */
card->doorbell     = 1;         /* device register */
```

It is a fragment because the types belong to an imaginary card. The three stores go to two kinds of memory. No rule in the list covers them, so the card may see the doorbell before the descriptor is complete:

```mermaid
sequenceDiagram
    participant C as CPU
    participant M as Ordinary memory
    participant R as Doorbell register
    participant D as Card
    Note over C,D: Without a barrier
    C->>M: store length
    C->>R: store doorbell, before owner
    R->>D: start
    D->>M: read the descriptor
    M-->>D: length new, owner old
    C->>M: store owner, too late
    Note over C,D: With sync before the doorbell
    C->>M: store length
    C->>M: store owner
    Note over C: sync waits for both stores
    C->>R: store doorbell
    R->>D: start
    D->>M: read the descriptor
    M-->>D: length and owner new
```

The upper half shows an order that the rules permit, not one that we observed. If the descriptor lies in cached memory, the card also needs a write-back before the `sync`, see [Caches and DMA](caches_and_dma.md#descriptors-in-memory). `volatile` does not help. It binds the compiler, not the CPU.

### Memory Attributes

Whether rule 3 applies depends on the page. Each page carries five attribute bits, named WIMGE after their letters. Three of them decide about order; the other two are W (write-through) and E (little-endian page):

| Bit | Name | Effect on order |
|---|---|---|
| I | caching-inhibited | every access goes to the bus |
| G | guarded | no speculative loads; together with I, loads stay in order and stores stay in order |
| M | memory coherence required | accesses are made visible to other caching masters |

Heap memory has none of them. PCI memory on the X5000 depends on the kind of BAR (base address register): memory that a card declares as prefetchable, such as video memory, gets I and M; other memory, where the registers usually are, gets I, M and G ([PCI Express](../01_hardware/x5000/pcie.md)). So rule 3 covers ordinary card registers and **does not cover video memory**. We conclude that a command queue in video memory needs a barrier between its stores and before the register write that starts it.[^wimge]

---

## The Barriers

| Instruction | Orders | Opcode | Use |
|---|---|---|---|
| `sync` (`msync`) | everything before against everything after, all kinds of memory; later instructions do not start before it has finished | 0x7C0004AC | normal memory against device memory; when in doubt |
| `mbar 0` | as `sync` for memory accesses, but later instructions may start | 0x7C0006AC | Book E cores |
| `eieio`, `mbar 1` | two separate groups: (a) loads and stores to I+G memory together with stores to write-through memory, (b) stores to cacheable coherent memory. It does **not** order (a) against (b) | 0x7C0006AC, 0x7C2006AC | between two device accesses |
| `lwsync` | cacheable memory only; all pairs except store followed by load | 0x7C2004AC | locks, publishing data to another core |
| `isync` | no memory access as such: discards prefetched instructions, so everything after it is executed anew | 0x4C00012C | after a lock, after changed code or changed MMU state |

*Book E* is the design of the 440, 460, e500 and e5500 cores; `mbar` exists only there. Two of the instructions need care when a program shall run on more than one machine.[^barriers]

**`eieio` has two meanings.** The mnemonic without an operand gives 0x7C0006AC. On a classic core (G3, G4) that is `eieio`. On a Book E core the same bits mean `mbar 0`, the stronger barrier; the equivalent of the old `eieio` there is `mbar 1`. Code with `eieio` is therefore right on both, and a Book E core merely does more than was asked for.

**`lwsync` is not universal.** Some older implementations do not provide it and may raise an illegal instruction exception. The e500 core is one of them, and Linux had to replace `lwsync` there for that reason. The A1222 contains e500v2 cores, see [Hardware Platforms](../00_overview/hardware_platforms.md). For all other 32-bit cores Linux emits a full `sync` in its place. An application that shall run on every OS 4 machine uses `sync`.

### Which Barrier Between Which Accesses

Find the kind of memory in the head of the table and the pair of accesses at the left. `sync` stands for "`mbar 0` or `sync`":[^pairs]

| First → second | Both in I+G memory | Both in I memory without G (video memory on the X5000) | Both in normal cached memory | One of each |
|---|---|---|---|---|
| store → store | in order | `sync` | `lwsync` | `sync` |
| load → load | in order | `sync` | `lwsync` | `sync` |
| store → load | `eieio` | `sync` | `sync` | `sync` |
| load → store | in order (Freescale) | in order (Freescale) | in order (Freescale) | in order (Freescale) |

The guarantee in the last line is not part of the general architecture, so code that also runs on G3, G4 or 440 places a barrier there too. The PA6T of the X1000 is the exception in the other direction: its makers describe a "strongly ordered memory model". An error in the order of accesses may therefore stay hidden on an X1000.

For video memory on the X5000, which has I but not G, only `sync` and `mbar 0` are listed as sufficient. An assembled `eieio` is `mbar 0` on that core, so existing drivers are right there.

---

## Atomic Updates with `lwarx` and `stwcx.`

`lwarx` loads a word and puts a *reservation* on it. `stwcx.` stores only if the reservation still exists, and reports the outcome in condition register field 0. If it was lost, the code starts again.

```mermaid
stateDiagram-v2
    direction LR
    state "Free: stwcx. stores nothing, EQ clear" as Free
    [*] --> Free
    Free --> Reserved: lwarx
    Reserved --> Free: stwcx. stores, EQ set
    Reserved --> Free: reservation lost
```

A new `lwarx` in the state Reserved moves the reservation to the new address. The reservation is lost through a `stwcx.` of another task or to another address, through a write of another master, and possibly through an asynchronous interrupt. It can vanish without a reason that you can see, so the loop around the pair is not optional, and there is no promise of fairness.[^reservation]

There is **one reservation per core**. A second `lwarx` replaces it, and two pairs cannot be nested. The reservation covers a granule, not a word: 64 bytes on the e5500. A store of another core to a neighboring word destroys it, so give a contended lock a granule of its own. The word itself must be aligned to 4 bytes, or an alignment exception follows. The variants for bytes and halfwords, `lbarx` and `lharx`, do not exist on the e5500, so update the whole word. In write-through memory the pair raises a data storage exception on the e5500.

Other masters count only if the page has the M attribute, and the heap of the X5000 has not. A DMA write into heap memory therefore need not cancel a reservation. `lwarx`/`stwcx.` protects against other tasks and interrupts there, but, as we read the manuals, not against a device.

### Two Addresses, and the A-B-A Problem

`stwcx.` clears any reservation, also one that belongs to another address. Whether the store to that other address happens is a trap for people who test: EREF leaves it open, the e5500 manual lets it succeed if both addresses lie in the same 64-byte granule, and the emulator refuses even that. Do not rely on either outcome.

If you know compare-and-swap from other processors, you will look for the A-B-A problem. It does not exist here, because the reservation watches for stores, not for values. Between tasks the `stwcx.` in the switch code, described next, has the same effect. For stores of other masters the limit of the M attribute applies.

### What Happens at a Task Switch

A task may be stopped between `lwarx` and `stwcx.`. If the next task executed its own `lwarx`, and the first one came back in time, its `stwcx.` would find a valid reservation that is not its own. The manual therefore obliges the system to execute a dummy `stwcx.` at a context switch. ExecSG does it:[^switch]

```asm
/* X5000 kernel 54.30, 0x01007130, in the code that loads a task's registers */
        lis     r6,265
        ori     r6,r6,43056          /* a scratch word in the kernel's data */
        stwcx.  r6,0,r6              /* drop whatever is reserved           */
```

`lwarx` loops are thus safe in user programs and need neither `Forbid()` nor supervisor mode.

---

## Complete Example: Two Counters, Two Tasks

This is the program behind the numbers in the Overview. It printed `expected 6000000, atomic 6000000, plain 4474230` on the emulated X5000. The number of lost updates varies: on two other machines the plain counter lost about half, and on a Classic system, in a single run, none at all. The atomic counter was right everywhere. A run without a loss proves nothing.[^runs]

```c
#include <exec/exec.h>
#include <dos/dos.h>
#include <proto/exec.h>
#include <proto/dos.h>
#include <stdio.h>

#define ROUNDS 3000000

/* Adds n to *p and returns the new value. No ordering of other memory. */
static inline uint32 AtomicAdd(volatile uint32 *p, uint32 n)
{
    uint32 v;

    __asm__ volatile (
        "1: lwarx  %0,0,%2\n"      /* load and reserve                 */
        "   add    %0,%0,%3\n"
        "   stwcx. %0,0,%2\n"      /* store only if still reserved     */
        "   bne-   1b\n"           /* reservation lost: start again    */
        : "=&r" (v), "+m" (*p)
        : "r" (p), "r" (n)
        : "cr0");
    return v;
}

/* Makes everything written before visible before the flag. */
static inline void Publish(volatile uint32 *flag, uint32 value)
{
    __asm__ volatile ("sync" : : : "memory");   /* runs on every core */
    *flag = value;
}

static uint32 AddPlain(uint32 v) { return v + 1; }

/* A pointer keeps the compiler from merging load, add and store. */
static uint32 (* volatile step)(uint32) = AddPlain;

static volatile uint32 atomic_count, plain_count, finished;
static struct Task *parent;
static int8 sig = -1;

static void Work(void)
{
    uint32 i;

    for (i = 0; i < ROUNDS; i++)
    {
        AtomicAdd(&atomic_count, 1);
        plain_count = step(plain_count);
    }
}

static int32 Child(STRPTR args UNUSED, int32 length UNUSED,
                   struct ExecBase *sysbase UNUSED)
{
    Work();
    Publish(&finished, 1);
    IExec->Signal(parent, 1UL << sig);
    return RETURN_OK;
}

int main(void)
{
    struct Process *child;

    parent = IExec->FindTask(NULL);
    sig = IExec->AllocSignal(-1);
    if (sig == -1)
        return RETURN_FAIL;

    /* NP_Child: the parent's code stays loaded until the child has ended. */
    child = IDOS->CreateNewProcTags(
        NP_Entry, Child,
        NP_Name,  "atomic demo",
        NP_Child, TRUE,
        TAG_END);
    if (child == NULL)
    {
        IExec->FreeSignal(sig);
        return RETURN_FAIL;
    }

    Work();
    do                              /* the child signals after it published */
        IExec->Wait(1UL << sig);
    while (!finished);

    printf("expected %lu, atomic %lu, plain %lu\n",
        2UL * ROUNDS, (unsigned long)atomic_count, (unsigned long)plain_count);
    IExec->FreeSignal(sig);
    return RETURN_OK;
}
```

Details worth copying:

- `"=&r"` (early clobber) keeps the compiler from putting the result into the same register as the address or the operand. Without `&` the loop would add the wrong value after a retry.
- `"b"` (any register but `r0`) instead of `"r"` is not necessary here, as the address is the second of the two index registers and the first is the constant 0. The rule is explained in [Instruction Set](instruction_set.md).
- `AtomicAdd()` has no barrier. A statistics counter does not need one. A lock does.
- The parent always waits for the signal, even if `finished` is set already. Otherwise it could leave `main()` while the child still needs `IExec`; `NP_Child` protects the code only, see [Processes](../05_dos/processes.md).
- `Publish()` uses `sync`, because `lwsync` is not safe on all machines.

---

## Device Registers and Byte Order

### Barriers Around a Register Access

The HAL (hardware abstraction layer) of each kernel contains functions that read and write one register, plain and byte-reversed. The authors chose different sequences:[^hal]

| Kernel 54.57 | Load | Store |
|---|---|---|
| X5000 | `msync; isync; lwbrx` | `msync; stwbrx; isync` |
| X1000 | `sync; lwbrx` | `stwbrx; eieio` |
| A1 | `lwbrx; sync` | `stwbrx; sync` |

On the X5000 the `msync` *before* each access orders it after everything that the program did earlier, including stores to normal memory. That is the pattern to copy in a driver: `sync` before a store that starts something.

You may read about a switch of the e5500 that keeps all I+G accesses in order, `HID0[CIGLSO]`; the manual recommends that drivers have it set at boot. It is 0 after a reset. The X5000 kernels do not write HID0, the loader before them sets only another bit, 0x800, which the manual lists as reserved, and whether the firmware of a board sets the switch is not known here. Do not count on it. It would not cover video memory anyway, which is not guarded.[^ciglso]

### Byte Order

The CPU is big-endian, PCI devices are little-endian. A plain `lwz` of the bytes 11 22 33 44 gives 0x11223344, `lwbrx` gives 0x44332211. The byte-reversed instructions `lwbrx`, `lhbrx`, `stwbrx` and `sthbrx` load or store and swap in one step, without touching memory twice.[^byteorder]

Swap **registers and descriptors**, never a stream of bytes: a network frame has no byte order, its descriptor has. And do not use `*reg = swap(*reg | bit)` twice in a row on a register that clears itself on reading.

The architecture knows little-endian *pages* (the E bit), but the OS 4 attribute flags `MEMATTRF_…` have no name for it, so a mapping of this kind cannot be requested. Ready-made access functions with the right barriers are in [PCI Drivers](../14_driver_development/pci_drivers.md).

---

## What ExecSG Uses

### Mutexes

The mutex of exec 53.89 worked without a barrier. `MutexObtain()` and `MutexRelease()` changed the lock word with `lwarx`/`stwcx.`, and the other fields with plain loads and stores under `Forbid()`. From 54.30 on both use small atomic functions with barriers. This is the test-and-set of the stock X5000 kernel, 54.30 on the left and 54.57 on the right:[^mutex]

```asm
1:      lwarx   r5,0,r3              1:      lwarx   r5,0,r3
        ...                                  ...
        stwcx.  r4,0,r3                      stwcx.  r4,0,r3
        bne     1b                           bne     1b
        msync                                lwsync
        isync                                isync
```

The numbers of instructions show the same development on every machine:[^counts]

| Kernel, all machines | `lwarx` instructions | Barrier behind them | `lwsync` instructions |
|---|---|---|---|
| 53.89 | 5 | none, or `isync` alone | 0 |
| 54.30 | 9 | `sync; isync` | 0 |
| 54.57 | 10 | `lwsync; isync` | 11 |

So Update 3 (54.57) moved to the barrier that the manual recommends for locks, also on the 440 and on Classic boards. As these kernels boot there, `lwsync` cannot be an illegal instruction on those cores. This says nothing about the e500v2.

**Is a mutex enough to protect data?** Yes. In 54.x, when you take it, the barrier comes after the lock has been won and before your first access. When you give it back, `MutexRelease()` first decrements the nesting count atomically, and the barrier of *that* operation separates your last store from the store that opens the lock. You need no barrier of your own. In 53.89 there is none, and with one core none is needed.

### Semaphores, Forbid, Signal

The other locks never got a barrier:[^locks]

| Function | Barrier | Protected by |
|---|---|---|
| `MutexObtain()`, `MutexRelease()` | yes, in the atomic functions | atomic lock word; `Forbid()` around the waiter list |
| `ObtainSemaphore()`, `ObtainSemaphoreShared()`, `AttemptSemaphore()`, `ReleaseSemaphore()` | **none** | `Forbid()` |
| `Forbid()`, `Permit()` | **none** | a byte counter in ExecBase, incremented with `lbz`, `addi`, `stb` |
| `Signal()` | **none** | `Disable()` |
| `Disable()` | none of its own: `mtmsr`, `isync`. The `Supervisor()` call around it executes `msync` before and after it changes the machine state register | interrupt enable bit of the CPU |

This is correct as long as one core runs all tasks: a core sees its own stores in order, and an interrupt sees the state of the core it interrupts. With a second core the whole table would have to change. It also means that `Forbid()` is no barrier, and a semaphore neither. **Do not use them to order accesses to a device.** See [Synchronization](../03_exec/synchronization.md) for the use and the cost of the locks.

### Is There a Public Atomic Function?

No. The SDK offers no atomic add, exchange or barrier; the primitives of the kernel are internal. Write them as inline assembly, as in the [example](#complete-example-two-counters-two-tasks), or use the built-ins of GCC.

The second way has a trap. GCC 11 for AmigaOS turns `__atomic_store_n(p, 1, __ATOMIC_RELEASE)` and `__sync_lock_release()` into code with `lwsync`, also **without any `-mcpu` option**. Of the settings none, `e5500`, `440`, `7450` and `8540`, only the last one, an e500 core, produced `sync`; `__sync_synchronize()` gave `sync` with all of them.[^gcc]

---

## Best Practices

1. Use a mutex or a semaphore for data with more than one field, an atomic operation for a single word.
2. Change a shared word with atomic operations everywhere, or nowhere: one plain `x++` spoils it.
3. Keep the code between `lwarx` and `stwcx.` to a few register instructions, and always loop.
4. Put `sync` between stores to normal memory and the register write that starts a device.
5. Use `sync`, not `lwsync`, in a program for all machines.
6. Pair barriers with cache functions: order and cache contents are separate questions.
7. Swap registers and descriptors with `lwbrx` and `stwbrx`, never streams of bytes.
8. Do not conclude from a test that ran well that the order is right.

---

## Pitfalls and Antipatterns

### 1. The Open Door: Unlocking With a Plain Store

```c fragment
data->value = 5;
lock = 0;               /* wrong: no barrier before the store that opens */
```

It is a fragment, and wrong. The store to `lock` may become visible first, and a second observer then reads the old `value`. On one core nothing happens, which is why the error survives testing. Put a barrier before the unlocking store, as in `Publish()`, or use a mutex.

```c fragment
data->value = 5;
Publish(&lock, 0);      /* right: sync, then the store */
```

### 2. The Endless Retry: an Atomic Loop With Work in It

A function call, a `printf()` or a second `lwarx` between `lwarx` and `stwcx.` can lose the reservation in every round, and the loop never ends. Keep the two apart by a few register instructions. If the new value needs real computation, load it, compute, and use a compare-and-swap at the end.

```c fragment
/* right: the work is outside the atomic part */
do {
    old = *p;
    new = compute(old);
} while (!__sync_bool_compare_and_swap(p, old, new));
```

### 3. The Crowded Line: Locks Packed Into One Granule

Two unrelated lock words in the same 64 bytes share a reservation granule. With a second core, a write to one makes `stwcx.` on the other fail. With the one core that ExecSG uses, it costs nothing between tasks. A DMA buffer in the same line causes retries only where the page has the M attribute, which the heap of the X5000 has not; there the shared line is a cache problem instead, see [Caches and DMA](caches_and_dma.md#whole-lines-only). Align with `AVT_Alignment` and the value of `GCIT_CacheLineSize`.

### 4. The Borrowed Barrier: `lwsync` Taken From a Book

The program works on an X5000 and dies with an illegal instruction on a core of the e500 family. The built-ins of the compiler give the same result without a warning. Use `sync`, or a separate build with `-mcpu=8540`.

### 5. The Barrier That Should Have Been a Flush

```c fragment
__asm__ volatile ("sync" : : : "memory");       /* wrong: the data may stay in the cache */

IExec->CacheClearE(desc, sizeof(*desc), CACRF_ClearD);  /* right: write back, */
__asm__ volatile ("sync" : : : "memory");               /* then order,        */
card->doorbell = 1;                                     /* then start         */
```

`sync` waits until earlier accesses are *performed*. For cached memory this may mean "in the data cache". A device that does not look into the caches still reads old bytes. See [Caches and DMA](caches_and_dma.md).

---

## Compared with Other Systems

The 68000 family of AmigaOS 3.x has instructions that read, change and write memory in one step, and the programs of its time relied on them.

On the 68k, `addq.l #1,(a0)` cannot be interrupted, and code depended on it. `x++` on PowerPC is three instructions, so `ADDQ` counters shared with interrupts must be rewritten when a program is ported. Do not expect barriers in the source of a 3.x driver either: a port to PowerPC has to add them.

A Linux driver relies on `writel()`, which on PowerPC contains a barrier and a byte swap. A dereferenced pointer from `GetResourceRange()` contains neither, and `atomic_t`, `smp_wmb()` and spinlocks have no counterpart in ExecSG's public interface. On x86, stores become visible in program order; lock-free queues written for it need `lwsync` or `sync` on PowerPC.

| Task[^compatomic] | AmigaOS 4 | AmigaOS 3.x | Linux kernel | C11 | Where the comparison ends |
|---|---|---|---|---|---|
| Atomic add | `lwarx`/`stwcx.`, `__sync_fetch_and_add()` | `addq.l` on memory | `atomic_add()` | `atomic_fetch_add()` | |
| Full barrier | `sync` | none in the API | `mb()` | `atomic_thread_fence()` | the C11 fence speaks about threads, not about devices |
| Order stores to publish data | `sync`; `lwsync` where the core has it | none in the API | `smp_wmb()` | `memory_order_release` | GCC may emit `lwsync`, see [above](#is-there-a-public-atomic-function) |
| Write a device register | your own function with `sync` and `stwbrx` | a plain store | `writel()` | none | `writel()` includes barrier and byte swap |
| Lock | `MutexObtain()` | `ObtainSemaphore()` | `mutex_lock()` | `mtx_lock()` | |

---

## FAQ

**Is `volatile` enough for a shared counter?** No. It makes the compiler perform each access, but the load and the store stay two instructions.

**Do I need a barrier when I use a mutex?** No, see [Mutexes](#mutexes).

**Is `Forbid()` a replacement?** It makes an update atomic among tasks, because no other task runs. It does nothing against interrupts and is no barrier for a device.

**Why does my program work without any of this?** One core runs all tasks, and in an ordinary program a switch exactly between load and store is rare. The test above does little else than count, and lost a quarter of the updates.

---

## What Is Not Known

The kernel of the A1222 was not available, so its barriers, and how Update 3 handles `lwsync` there, are open. The cost of the barriers on real hardware was not measured. Nor have we observed an actual reordering: the emulator runs one virtual core and does not reproduce the effect.

---

## References

- EREF 2.0: A Programmer's Reference Manual for Freescale Power Architecture Processors, §4.5.4, §4.6.1.16, §6.4.8, Tables 4-41 and 6-3
- e5500 Core Reference Manual Rev. 4, §3.4.9, §5.5.5, Table 3-35
- SDK 54.25: `interfaces/exec.h`, `exec/memory.h`, `exec/exectags.h`
- Stock kernels of exec 53.89, 54.30 and 54.57 for seven machines
- [Linux commit "Fix rmb() for e500-based machines"](https://android-kvm.googlesource.com/linux/+/e0da0daee14862e0a5c49f2059641a8deb27eca2)
- [Linux `arch/powerpc/include/asm/synch.h`](https://github.com/torvalds/linux/blob/master/arch/powerpc/include/asm/synch.h)
- [P.A. Semi at Hot Chips 18](https://old.hotchips.org/wp-content/uploads/hc_archives/hc18/2_Mon/HC18.S2/HC18.S2T1.pdf) (PDF), slide 12

## See Also

- [Instruction Set](instruction_set.md): inline assembly and its constraints
- [Performance](performance.md): measuring without a wrong order
- [Synchronization](../03_exec/synchronization.md): mutex, semaphore, message port
- [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md)
- [PCI Drivers](../14_driver_development/pci_drivers.md): register access in a driver
- [Virtual Memory](../03_exec/virtual_memory_pager.md): attributes in the page table

[^counter]: Output of the example program below, exec 54.30 on the emulated X5000.
[^order]: e5500 Core Reference Manual Rev. 4, §5.5.5.1; EREF 2.0, §6.4.8.2.
[^wimge]: The bits: EREF 2.0, §6.4. Page tables read on the emulated X5000, Pegasos II, Sam460ex and Classic system for the heap, on the X5000 for PCI memory.
[^barriers]: The table: EREF 2.0, Table 4-41 and §6.4.8.3, and e5500 Core Reference Manual Rev. 4, §5.5.5.2. `lwsync`: EREF 2.0, §5, `sync`; Linux commit "Fix rmb() for e500-based machines" and `synch.h`.
[^pairs]: EREF 2.0, Table 6-3, and for the e5500 the same in the e5500 Core Reference Manual Rev. 4, Table 5-3. PA6T: P.A. Semi at Hot Chips 18; that errors may stay hidden there is our conclusion.
[^reservation]: This section: EREF 2.0, §4.6.1.16; e5500 Core Reference Manual Rev. 4, §3.4.9, §5.5.5.5, Table 3-35, and Table 3-1 for the missing variants. Tried on the emulated X5000 with exec 54.30: a `stwcx.` after a `stwcx.`, one to a different cache line, and one to another address in the same granule all failed.
[^switch]: The rule: EREF 2.0, §4.6.1.16.1. The instruction: X5000 54.30 at 0x01007138 and 54.57 at 0x010073E8. The kernels for A1, Sam460, X1000 and Classic contain the same one in their switch code.
[^mutex]: Disassembly of the X5000 kernels: 53.89 at 0x0103CA64 and 0x0103CBA0, 54.30 at 0x010595B4 and 0x010596F0. The primitives of 54.30 are at 0x01011208–0x01011308, those of 54.57 at 0x01013F08–0x01014060.
[^counts]: Counted in the stock kernels for A1, Pegasos II, Classic, Sam440, Sam460, X1000 and X5000. In 54.30 one function, an atomic decrement, has the `sync` in front of the loop and nothing behind it. In 54.57 one of the ten pairs only drops a reservation and has no barrier; this version adds a compare-and-swap, and a store with a barrier behind it.
[^locks]: Disassembly of the X5000 kernels 54.30 and 54.57.
[^gcc]: Output of the compiler, not run. The missing functions: `interfaces/exec.h` and `exec.doc` of SDK 54.25.
[^hal]: Disassembly, 54.57: X5000 at 0x01004094–0x01004130, X1000 at 0x01007508 and 0x0100752C, A1 at 0x01006C60–0x01006CA4.
[^ciglso]: e5500 Core Reference Manual Rev. 4, §2.12 and §5.5.5.2.1. Loader: x5000-emu, `docs/os4-boot-chain.md` §5.2. Kernels 53.89, 54.30 and 54.57 searched for instructions that write HID0.
[^byteorder]: The two loads were run on the emulated X5000. Attribute flags: `exec/memory.h`.
[^runs]: exec 54.30 on the X5000; the two machines with half of the updates lost are the Pegasos II and the Sam460ex. All emulated.
[^builtin]: Output of GCC 11.5.0 with `-O2`, no `-mcpu` option; not run.
[^compatomic]: 3.x: `exec.doc` of the [NDK 3.2](https://aminet.net/dev/misc/NDK3.2.lha); that an interrupt waits for the end of an instruction: [M68000 User's Manual](https://bitsavers.org/components/motorola/68000/68000/M68000UM_AD_M68000_Microprocessor_Users_Manual_Rev8_1993.pdf), section 6. Linux: [`atomic_t.txt`](https://github.com/torvalds/linux/blob/master/Documentation/atomic_t.txt), [`memory-barriers.txt`](https://github.com/torvalds/linux/blob/master/Documentation/memory-barriers.txt), [`mutex-design.rst`](https://github.com/torvalds/linux/blob/master/Documentation/locking/mutex-design.rst), [`io.h`](https://github.com/torvalds/linux/blob/master/arch/powerpc/include/asm/io.h). C11: [N1570](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n1570.pdf), sections 7.17 and 7.26. x86: [Intel SDM](https://cdrdv2-public.intel.com/825743/325462-sdm-vol-1-2abcd-3abcd-4.pdf), volume 3, section 9.2.
