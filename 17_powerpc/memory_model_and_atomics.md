[← Home](../README.md) · [PowerPC](README.md)

# Memory Order and Atomic Operations — Barriers, lwarx/stwcx., Device Registers

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE on all PowerPC models; kernels of exec 54.30 and 54.57 disassembled, 53.89 where named; programs run with exec 54.30 on the emulated AmigaOne X5000, the counter example also on the emulated Pegasos II, Sam460ex and a Classic system

## Overview

Two tasks added 1 to the same counter, 3,000,000 times each. The counter ended at 4,474,230 instead of 6,000,000 `[Live]` exec 54.30. There was one CPU core and no second bus master. Each increment is a load, an addition and a store, and a task switch between the load and the store lets one task write back a stale value. A second counter in the same loop, updated with the instruction pair `lwarx` and `stwcx.`, ended at exactly 6,000,000.

One lost update and its cure, step by step:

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

*The values 5, 6 and 7 are examples, not a measurement. How the kernel drops the reservation is described under [What Happens at a Task Switch](#what-happens-at-a-task-switch).*

That is one of two separate problems, and they need different tools:

- **Atomicity**: nobody may come between the load and the store. Tools: `lwarx`/`stwcx.`, a mutex, `Forbid()`, `Disable()`.
- **Order**: others may see your memory accesses in an order different from that of the program. The PowerPC architecture allows this for ordinary memory. Tools: the barriers `sync`, `lwsync`, `eieio`.

A program on AmigaOS 4 meets the second problem mostly at devices. ExecSG schedules on one core only, and a core always sees its own accesses in program order. A graphics card, a DMA engine and a register block do not share this view. This article gives the rules, shows which barriers the kernel itself uses, and says which one you need.

**Bit numbers.** PowerPC manuals count bits from the most significant end. This article avoids bit numbers and gives values.

---

## What the CPU May Reorder

Freescale's manuals call loads and stores *weakly ordered*. Four orders hold without any barrier `[Manual]` (e5500 Core Reference Manual Rev. 4, §5.5.5.1; EREF 2.0, §6.4.8.2):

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

*A permitted order, not an observed one `[Inferred]` from the rules above; the card is imaginary. If the descriptor lies in cached memory, the card also needs a write-back before the `sync`, see [Caches and DMA](caches_and_dma.md#descriptors-in-memory).*

`volatile` does not help. It binds the compiler, not the CPU.

### Memory Attributes

Each page carries five attribute bits, named WIMGE after their letters. Three of them decide about order:

| Bit | Name | Effect on order |
|---|---|---|
| I | caching-inhibited | every access goes to the bus |
| G | guarded | no speculative loads; together with I, loads stay in order and stores stay in order |
| M | memory coherence required | accesses are made visible to other caching masters |

The remaining two are W (write-through) and E (little-endian page). `[Manual]` (EREF 2.0, §6.4)

The page table marks heap memory with none of them, on the emulated X5000, Pegasos II, Sam460ex and Classic alike `[Live]`. On the X5000 PCI memory differs: it depends on the kind of BAR (base address register) `[Live]`: memory that a card declares as prefetchable, such as video memory, gets I and M; other memory, where the registers usually are, gets I, M and G ([PCI Express](../01_hardware/pcie.md)). So rule 3 covers ordinary card registers and **does not cover video memory**. A command queue that lies in video memory needs a barrier between its stores and before the register write that starts it `[Inferred]`.

---

## The Barriers

| Instruction | Orders | Opcode | Use |
|---|---|---|---|
| `sync` (`msync`) | everything before against everything after, all kinds of memory; later instructions do not start before it has finished | 0x7C0004AC | normal memory against device memory; when in doubt |
| `mbar 0` | as `sync` for memory accesses, but later instructions may start | 0x7C0006AC | Book E cores |
| `eieio`, `mbar 1` | two separate groups: (a) loads and stores to I+G memory together with stores to write-through memory, (b) stores to cacheable coherent memory. It does **not** order (a) against (b) | 0x7C0006AC, 0x7C2006AC | between two device accesses |
| `lwsync` | cacheable memory only; all pairs except store followed by load | 0x7C2004AC | locks, publishing data to another core |
| `isync` | no memory access as such: discards prefetched instructions, so everything after it is executed anew | 0x4C00012C | after a lock, after changed code or changed MMU state |

`[Manual]` (EREF 2.0, Table 4-41 and §6.4.8.3; e5500 Core Reference Manual Rev. 4, §5.5.5.2)

**`eieio` has two meanings.** The mnemonic without an operand gives 0x7C0006AC. On a classic core (G3, G4) that is `eieio`. On a Book E core the same bits mean `mbar 0`, the stronger barrier; the equivalent of the old `eieio` there is `mbar 1` `[Manual]` (EREF 2.0, Table 4-41). Code with `eieio` is therefore right on both, and a Book E core merely does more than was asked for.

**`lwsync` is not universal.** EREF says that some older implementations do not provide it and may raise an illegal instruction exception `[Manual]` (EREF 2.0, §5, `sync`). The e500 core is one of them: Linux had to replace `lwsync` there because it generates an illegal instruction exception `[Web]` [1]. The CPU of the A1222 contains e500v2 cores, see [Hardware Platforms](../00_overview/hardware_platforms.md). For all other 32-bit cores Linux emits a full `sync` in its place `[Web]` [2]. An application that shall run on every OS 4 machine uses `sync`.

### Which One Between Which Accesses

| First → second | Both in I+G memory | Both in I memory without G (video memory on the X5000) | Both in normal cached memory | One of each |
|---|---|---|---|---|
| store → store | in order | `sync` | `lwsync` | `sync` |
| load → load | in order | `sync` | `lwsync` | `sync` |
| store → load | `eieio` | `sync` | `sync` | `sync` |
| load → store | in order (Freescale) | in order (Freescale) | in order (Freescale) | in order (Freescale) |

`[Manual]` (EREF 2.0, Table 6-3; `sync` stands for "`mbar 0` or `sync`"). The guarantee in the last line is not part of the general architecture. Code that also runs on G3, G4 or 440 places a barrier there too. The PA6T of the X1000 is the exception in the other direction: its makers describe a "strongly ordered memory model" `[Web]` [3]. An error in the order of accesses may therefore stay hidden on an X1000 `[Inferred]`.

---

## lwarx and stwcx.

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

The reservation is lost through a `stwcx.` of another task or to another address, through a write of another master into the granule if the page has the attribute M, and possibly through an asynchronous interrupt. A new `lwarx` in the state Reserved moves the reservation to the new address `[Manual]` (sections below).

Properties that matter `[Manual]` (EREF 2.0, §4.6.1.16; e5500 Core Reference Manual Rev. 4, §3.4.9 and Table 3-35):

- **One reservation per core.** A second `lwarx` replaces it. Two pairs cannot be nested.
- **A granule, not a word, is reserved.** It has 64 bytes on the e5500. A store of another core to a neighboring word destroys the reservation. Give a contended lock a granule of its own.
- **Other masters count only if the page has the M attribute.** The e5500 watches stores of others for a reservation only in memory marked coherent. The heap of the X5000 is not marked so (see above). A DMA write into heap memory therefore need not cancel a reservation: `lwarx`/`stwcx.` protects against other tasks and interrupts there, not against a device `[Inferred]`.
- **`stwcx.` clears any reservation**, also one that belongs to another address. A `stwcx.` after a `stwcx.` failed in a test, and so did one to a different cache line `[Live]` exec 54.30, emulated core. For a different address EREF leaves open whether the store happens. The e5500 manual lets it succeed if both addresses lie in the same 64-byte granule; the emulator refused that too `[Live]`. Do not rely on either outcome.
- **The word must be aligned to 4 bytes**, or an alignment exception follows. In write-through memory the pair raises a data storage exception on the e5500.
- **A reservation can vanish without a reason that you can see.** The loop is not optional, and there is no promise of fairness.
- **The A-B-A problem does not exist.** The reservation watches for stores, not for values, unlike a compare-and-swap instruction. Between tasks the `stwcx.` in the switch code, described next, has the same effect. For stores of other masters the limit of the M attribute applies.

### What Happens at a Task Switch

A task may be stopped between `lwarx` and `stwcx.`. If the next task executed its own `lwarx`, and the first one came back in time, its `stwcx.` would find a valid reservation that is not its own. The manual therefore obliges the system to execute a dummy `stwcx.` at a context switch `[Manual]` (EREF 2.0, §4.6.1.16.1). ExecSG does it:

```asm
/* X5000 kernel 54.30, 0x01007130, in the code that loads a task's registers */
        lis     r6,265
        ori     r6,r6,43056          /* a scratch word in the kernel's data */
        stwcx.  r6,0,r6              /* drop whatever is reserved           */
```

`[RE]` exec 54.30 at 0x01007138 and 54.57 at 0x010073E8 (X5000). The kernels for A1, Sam460, X1000 and Classic contain the same instruction in their switch code. `lwarx` loops are thus safe in user programs and need neither `Forbid()` nor supervisor mode.

---

## What ExecSG Uses

### Mutexes

In exec 53.89 `MutexObtain()` and `MutexRelease()` changed the lock word with `lwarx`/`stwcx.`, but no barrier followed; the other fields were changed with plain loads and stores under `Forbid()`. From 54.30 on both use small atomic functions with barriers `[RE]` (X5000: 53.89 at 0x0103CA64 and 0x0103CBA0, 54.30 at 0x010595B4 and 0x010596F0). This is the test-and-set of the stock X5000 kernel, 54.30 on the left and 54.57 on the right:

```asm
1:      lwarx   r5,0,r3              1:      lwarx   r5,0,r3
        ...                                  ...
        stwcx.  r4,0,r3                      stwcx.  r4,0,r3
        bne     1b                           bne     1b
        msync                                lwsync
        isync                                isync
```

The primitives of 54.30 are at 0x01011208–0x01011308, those of 54.57 at 0x01013F08–0x01014060.

| Kernel, all machines | `lwarx` instructions | Barrier behind them | `lwsync` instructions |
|---|---|---|---|
| 53.89 | 5 | none, or `isync` alone | 0 |
| 54.30 | 9 | `sync; isync` | 0 |
| 54.57 | 10 | `lwsync; isync` | 11 |

In 54.30 one function, an atomic decrement, has the `sync` in front of the loop and nothing behind it. In 54.57 one of the ten pairs only drops a reservation and has no barrier. 54.57 adds a compare-and-swap, and a store with a barrier behind it. `[RE]`: instruction counts of the stock kernels for A1, Pegasos II, Classic, Sam440, Sam460, X1000 and X5000. The A1222 kernel was not available.

So Update 3 moved to the barrier that the manual recommends for locks, on every machine, also on the 440 and on Classic boards. As these kernels boot there, `lwsync` cannot be an illegal instruction on those cores `[Inferred]`. This says nothing about the e500v2.

**Is a mutex enough to protect data?** In 54.x, when you take it, the barrier comes after the lock has been won and before your first access. When you give it back, `MutexRelease()` first decrements the nesting count atomically, and the barrier of *that* operation separates your last store from the store that opens the lock `[RE]` exec 54.30 at 0x010596F0. Both directions are covered. You need no barrier of your own. In 53.89 there is none, and with one core none is needed.

### Semaphores, Forbid, Signal

| Function | Barrier | Protected by |
|---|---|---|
| `MutexObtain()`, `MutexRelease()` | yes, in the atomic functions | atomic lock word; `Forbid()` around the waiter list |
| `ObtainSemaphore()`, `ObtainSemaphoreShared()`, `AttemptSemaphore()`, `ReleaseSemaphore()` | **none** | `Forbid()` |
| `Forbid()`, `Permit()` | **none** | a byte counter in ExecBase, incremented with `lbz`, `addi`, `stb` |
| `Signal()` | **none** | `Disable()` |
| `Disable()` | none of its own: `mtmsr`, `isync`. The `Supervisor()` call around it executes `msync` before and after it changes the machine state register | interrupt enable bit of the CPU |

`[RE]` exec 54.30 and 54.57, X5000

This is correct as long as one core runs all tasks: a core sees its own stores in order, and an interrupt sees the state of the core it interrupts. It also means that `Forbid()` is no barrier. **Do not use a semaphore as a way to order accesses to a device.** With a second core the whole table would have to change. See [Synchronization](../03_exec/synchronization.md) for the use and the cost of the locks.

### Is There a Public Atomic Function?

No. Neither the headers of SDK 54.25 nor `exec.doc` contain an atomic add, exchange or barrier `[SDK]` `interfaces/exec.h`. The primitives of the kernel are internal. Write them as inline assembly, as below, or use the built-ins of GCC. The second way has a trap. GCC 11 for AmigaOS turns `__atomic_store_n(p, 1, __ATOMIC_RELEASE)` and `__sync_lock_release()` into code with `lwsync`, also **without any `-mcpu` option**. Of the settings none, `e5500`, `440`, `7450` and `8540`, only the last one, an e500 core, produced `sync`; `__sync_synchronize()` gave `sync` with all of them (output of the compiler, not run).

---

## Device Registers

The HAL (hardware abstraction layer) of each kernel contains functions that read and write one register, plain and byte-reversed. The authors chose different sequences:

| Kernel 54.57 | Load | Store |
|---|---|---|
| X5000 | `msync; isync; lwbrx` | `msync; stwbrx; isync` |
| X1000 | `sync; lwbrx` | `stwbrx; eieio` |
| A1 | `lwbrx; sync` | `stwbrx; sync` |

`[RE]`: X5000 at 0x01004094–0x01004130, X1000 at 0x01007508 and 0x0100752C, A1 at 0x01006C60–0x01006CA4

On the X5000 the `msync` *before* each access orders it after everything that the program did earlier, including stores to normal memory. That is the pattern to copy in a driver: `sync` before a store that starts something.

The e5500 has a switch that keeps all I+G accesses in order, `HID0[CIGLSO]`, and the manual recommends that drivers have it set at boot `[Manual]` (e5500 Core Reference Manual Rev. 4, §5.5.5.2.1). The X5000 kernels 53.89, 54.30 and 54.57 contain no instruction that writes HID0 `[RE]`. Whether the firmware of a board sets the bit is not known here. Do not count on it. It would not cover video memory anyway, which is not guarded.

### Byte Order

The CPU is big-endian, PCI devices are little-endian. A plain `lwz` of the bytes 11 22 33 44 gave 0x11223344, `lwbrx` gave 0x44332211 `[Live]`. The byte-reversed instructions `lwbrx`, `lhbrx`, `stwbrx` and `sthbrx` load or store and swap in one step, without touching memory twice. Two rules avoid most errors:

- Swap **registers and descriptors**, never a stream of bytes. A network frame has no byte order, its descriptor has.
- Do not use `*reg = swap(*reg | bit)` twice in a row on a register that clears itself on reading.

The architecture knows little-endian *pages* (the E bit). The OS 4 attribute flags `MEMATTRF_…` have no name for it `[SDK]` `exec/memory.h`, so a mapping of this kind cannot be requested.

Ready-made access functions with the right barriers are in [PCI Drivers](../14_driver_development/pci_drivers.md).

---

## Example: Two Counters, Two Tasks

This is the program from the overview. It was run in the emulator with exec 54.30 and printed `expected 6000000, atomic 6000000, plain 4474230`. The number of lost updates varies. On the emulated Pegasos II, Sam460ex and Classic system the atomic counter was right too; the plain counter lost about half of its updates on the first two and, in a single run, none on Classic `[Live]`. A run without a loss proves nothing.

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

## Which Tool When

| Situation | Use | Not |
|---|---|---|
| Counter, bit mask, reference count shared by tasks | `lwarx`/`stwcx.` loop | `volatile`; it does not make an update atomic |
| The same word changed by a task and an interrupt handler | `lwarx`/`stwcx.` loop in both, or `Disable()` in the task | a mutex; a handler must not wait |
| Several fields that belong together | mutex or semaphore | several atomic operations |
| Buffer in memory, then a doorbell register | `sync` between them | `eieio`: the two are in different groups |
| Buffer that a device reads by DMA | `StartDMA()`/`EndDMA()`, then `sync`, then the doorbell | a barrier alone; it orders, it does not write back caches |
| Two writes to registers of one PCI card | nothing on the X5000; `eieio` in code for all machines | |
| A write to a register, then a read of another one | `eieio` or `sync` between them | trust in rule 3 |
| Commands in video memory, then a register | `sync` between them | |
| Changed instructions | [CacheClearE()](caches_and_dma.md) | `isync` alone |

For video memory on the X5000, which has I but not G, EREF lists only `sync` and `mbar 0` as sufficient. An assembled `eieio` is `mbar 0` on that core, so existing drivers are right there.

---

## Pitfalls

### Unlocking with a plain store

```c fragment
data->value = 5;
lock = 0;               /* wrong: no barrier before the store that opens */
```

It is a fragment, and wrong. The store to `lock` may become visible first, and a second observer then reads the old `value`. On one core nothing happens, which is why the error survives testing. **Right**: a barrier before the unlocking store, as in `Publish()`, or a mutex.

### An atomic loop with work in it

A function call, a `printf()` or a second `lwarx` between `lwarx` and `stwcx.` can lose the reservation in every round, and the loop never ends. Keep the two apart by a few register instructions. If the new value needs real computation, load it, compute, and use a compare-and-swap at the end.

### Locks packed into one cache line

Two unrelated lock words in the same 64 bytes share a reservation granule. With a second core, a write to one makes `stwcx.` on the other fail. With the one core that ExecSG uses, it costs nothing between tasks. A DMA buffer in the same line causes retries only where the page has the M attribute, which the heap of the X5000 has not `[Inferred]`; there the shared line is a cache problem instead, see [Caches and DMA](caches_and_dma.md#whole-lines-only). Align with `AVT_Alignment` and the value of `GCIT_CacheLineSize`.

### lwsync taken from a book

The program works on an X5000 and dies with an illegal instruction on a core of the e500 family. The built-ins of the compiler give the same result without a warning. **Right**: `sync`, or a separate build with `-mcpu=8540`.

### A barrier in place of a cache flush

`sync` waits until earlier accesses are *performed*. For cached memory this may mean "in the data cache". A device that does not look into the caches still reads old bytes. See [Caches and DMA](caches_and_dma.md).

---

## What a 3.x or Linux Programmer Will Get Wrong

- **From 68k:** `addq.l #1,(a0)` cannot be interrupted, and code depended on it. `x++` on PowerPC is three instructions. `ADDQ` counters shared with interrupts must be rewritten when a program is ported.
- **From 68k:** the CPU executed device accesses in program order. No barrier was ever needed in 3.x sources, so none is there to port.
- **From Linux:** `writel()` contains a barrier and a byte swap. A dereferenced pointer from `GetResourceRange()` contains neither.
- **From Linux:** `atomic_t`, `smp_wmb()` and spinlocks have no counterpart in ExecSG's public interface.
- **From x86:** stores become visible in program order there. Lock-free queues written for x86 need `lwsync` or `sync` on PowerPC.

---

## What Is Not Known

- Barriers of the A1222 kernel, and how Update 3 handles `lwsync` there.
- Cost of the barriers on real hardware. It was not measured, and times from the emulator say nothing about it.
- Whether any board's firmware sets `HID0[CIGLSO]`.
- An actual reordering was not observed here. The emulator runs one virtual core and does not reproduce the effect.

---

## References

- `[Manual]` EREF 2.0: A Programmer's Reference Manual for Freescale Power Architecture Processors, §4.5.4, §4.6.1.16, §6.4.8, Tables 4-41 and 6-3
- `[Manual]` e5500 Core Reference Manual Rev. 4, §3.4.9, §5.5.5, Table 3-35
- `[SDK]` SDK 54.25: `interfaces/exec.h`, `exec/memory.h`, `exec/exectags.h`
- `[RE]` stock kernels of exec 53.89, 54.30 and 54.57 for seven machines
- [1] [Linux commit "Fix rmb() for e500-based machines"](https://android-kvm.googlesource.com/linux/+/e0da0daee14862e0a5c49f2059641a8deb27eca2)
- [2] [Linux `arch/powerpc/include/asm/synch.h`](https://github.com/torvalds/linux/blob/master/arch/powerpc/include/asm/synch.h)
- [3] [P.A. Semi at Hot Chips 18](https://old.hotchips.org/wp-content/uploads/hc_archives/hc18/2_Mon/HC18.S2/HC18.S2T1.pdf) (PDF), slide 12

## See Also

- [Instruction Set](instruction_set.md): inline assembly and its constraints
- [Performance](performance.md): measuring without a wrong order
- [Synchronization](../03_exec/synchronization.md): mutex, semaphore, message port
- [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md)
- [PCI Drivers](../14_driver_development/pci_drivers.md): register access in a driver
- [Virtual Memory](../03_exec/virtual_memory_pager.md): attributes in the page table
