[← Home](../README.md) · [Exec](README.md)

# Kernel Locks and Deadlocks — Lock Order, Two Known Hangs, Candidates

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE; described from exec 54.30 (Update 2 with hotfix), differences to 53.89 are marked; the two hangs were also checked with 54.57 (Update 3)

## Overview

`AvailMem()` looks like a harmless question. In exec 53.89, 54.30 and 54.57 it can wait forever, and so can `TypeOfMem()`, `FreeVec()` and `StartDMA()`. All of them take the same semaphore as `AllocVecTags()`. When the owner of that semaphore stops, the first task that touches memory stops with it, then the next one, and after a few seconds the machine shows a perfect but frozen picture with an idle processor.

Two defects of the kernel lead there. In the first, two tasks take two kernel locks in opposite order. In the second, one task is suspended by an alert while it holds a lock. Neither needs a broken program that writes to foreign memory: in the first case, starting and ending two Shell commands is enough.

AmigaOS 3.x protected its memory list with `Forbid()`. That is one lock for everything, and it cannot deadlock against itself. ExecSG uses about a dozen kinds of semaphores and mutexes in its memory system. That shortens the time in which task switching is off, but it creates a new obligation: *all* code must take the locks in one order. This article lists the locks, the orders found in the code, the two proven hangs, the repair, and further places that look suspicious.

What locks are and how to use them in a program is described in [Synchronization](synchronization.md). The allocators themselves are in [Memory System Internals](memory_system_internals.md).

**How to read the evidence.** The lock orders are read from the machine code, so they exist on every machine that runs these kernels. The hangs were observed in the emulated X5000. The emulator's timing differs from the hardware, so no frequency can be given for a real board.

---

## The Locks

All of them are ordinary `SignalSemaphore` structures or exec mutexes. A semaphore nests: its owner can take it again. Offsets are decimal unless marked `[RE]` exec 54.30:

| Lock | Where | Protects |
|---|---|---|
| **VM area lock** | structure at ExecBase + 652, there + 32 | the list of areas, and in practice every allocation |
| memory mutex | ExecBase + 2384 | nothing in addition; only taken under the VM area lock by `AllocVecTagList()` |
| pool list mutex | ExecBase + 2380 | the list of memory pools |
| cache lock | each slab cache + 14 | slabs and free slots of one size |
| **backend lock** | page backend + 14 | the pool of physical pages |
| area lock | each VM area + 20 | allocation of addresses in this area |
| resource map lock | each resource map + 44 | free lists and boundary tags |
| page hash lock | each area + 176 | the table from address to page descriptor |
| **page lock** | ExecBase + 2410 (0x96A) | the four lists of pages |
| struct allocator lock | each struct allocator + 24 | page descriptors, boundary tags, tree nodes |

None of them has a name. To identify one in a hung system, compare the address with ExecBase and with the areas. The area lock and the resource map lock of one area are 0x100 bytes apart.

### Who Takes the VM Area Lock

A search of the kernel for code that loads the address of this lock and obtains it gives this list for 53.89 and 54.30 `[RE]`:

`AllocVecTagList`, `FreeMem` (also reached through `FreeVec`), `AvailMem`, `TypeOfMem`, `LockMem`, `UnlockMem`, `CachePreDMA`, `CachePostDMA`, `StartDMA`, `EndDMA`, `GetDMAList`, the paging code, and a few internal helpers.

Disk drivers use `StartDMA()`, so file access stops as well. The crash reporter uses `TypeOfMem()` or a relative of it to describe the registers, so it stops in the middle of the report `[Inferred]` from the place where the log ends.

---

## The Order in Which They Are Taken

An `AllocVecTags()` that needs a new slab passes through most of the locks:

```mermaid
flowchart TB
    VM["VM area lock"] --> CA["cache lock"]
    CA --> BE["backend lock<br/>held while the slab grows"]
    BE --> PL["page lock"]
    BE --> AR["area lock"]
    AR --> RM["resource map lock"]
    AR --> PH["page hash lock"]
    RM --> SA["struct allocator lock"]
    PH --> SA
    PL -.->|"get, refill, PageMap"| BE
    PL -.->|"PageDrop: put"| SA
    SA -.->|"refill: PageGet"| PL
    SA -.->|"refill: PageGet"| AR
    SA -.->|"refill: PageMap"| BE
```

An arrow means: the first lock is held while the second is requested. The solid arrows alone have no circle. The dotted arrows are the problem: together with the others they close circles. Three of them start at the struct allocator lock, because the refill of an allocator runs with this lock held: its `PageGet` takes the page lock and the area lock of the heap it allocates from, its `PageMap` takes the backend lock `[RE]`. Each of the pairs page and backend, page and allocator, allocator and backend has already stopped a system, see [Hang 1](#hang-1-page-lock-against-backend-lock). The candidate C5 [below](#in-the-kernel) is not drawn. A circle in this graph is a *possible* deadlock. It becomes a real one when two tasks are on different sides of it at the same moment, and nothing else keeps them apart.

The outer lock often does keep them apart. As long as both tasks come through `AllocVecTagList()`, the VM area lock lets only one of them in, and the order below does not matter. The trouble comes from callers that use the page layer directly: `NewStackRun()`, task creation, the refill of a struct allocator, extended memory objects.

---

## Hang 1: Page Lock Against Backend Lock

| Function | Holds | Then wants |
|---|---|---|
| `PageGet`: fetches a page descriptor; if few are left, the refill calls `PageMap` | page lock | backend lock |
| `PageUnmap` | backend lock | page lock, once per page |

The code of `PageUnmap` in 54.30 takes the backend lock for the whole operation and the page lock inside the loop `[RE]`:

```asm
; PageUnmap, exec 54.30 stock kernel, link addresses
0104d6a0  lwz   r9,892(r31)     ; IExec vector: PageBackendLock
          ...                   ; loop over the pages:
0104d7bc  addi  r4,r4,2410      ; ExecBase + 0x96A, the page lock
0104d7c8  bctrl                 ; ObtainSemaphore
          ...                   ; move the page to another list, release
0104d810  lwz   r9,896(r31)     ; PageBackendUnlock
```

A Shell runs each command with `NewStackRun()`, which maps a stack at the start and unmaps it at the end. If one Shell starts a command while another command ends, the two tasks can each get their first lock. The lock owners in a hung guest with the stock 53.89 kernel (x5000-emu, `docs/os4-pager-deadlock.md` §2.3) `[Live]`:

```text
60a16e20 Background CLI               -> sem 022d861c nest=1 queue=1 owner 5d168ab0 Shell Process
5d168ab0 Shell Process                -> sem 021730b6 nest=1 queue=1 owner 60a16e20 Background CLI
```

A second circle in the same layer runs over a struct allocator. `get` takes the allocator lock, finds too few descriptors, and calls `PageGet`, which takes the page lock. `PageDrop` holds the page lock and returns descriptors with `put`, which takes the allocator lock. This one was seen once, with the debug kernel (§3 of the same document) `[Live]`.

**The third pair, seen with 54.57.** In the debug kernel of FE Update 3, without any patch, the same allocator lock met the *backend* lock. The owners were read from the memory of the hung guest `[Live]`, the code from the kernel `[RE]`:

| Task | Holds | Waits for |
|---|---|---|
| a program that writes to `RAM:`, in the function that allocates pages for an extended memory object (stock 54.57, 0x010652E4 and 0x01065324) | backend lock | allocator lock |
| the task that starts a new process: the allocator is empty, the refill calls `PageMap` | allocator lock | backend lock |

53.89 and 54.30 have both orders in their code, too. FE Update 3 did not change the lock orders of `PageGet`, `PageMap` and `PageUnmap` `[RE]`.

The counts of hung and clean boots are in [Known Defects](../13_diagnostics/known_defects.md#k1-deadlock-in-the-pager).

---

## Hang 2: An Alert Under a Lock

Here only one task is involved, and there is no circle.

```mermaid
sequenceDiagram
    participant P as Program
    participant L as VM area lock
    participant O as reaper.task, others
    P->>L: FreeVec(wrong address): obtain
    activate L
    L-->>P: granted
    Note over P: no page descriptor:<br/>Alert(0x0100000F)<br/>calls SuspendTask()
    Note over P: sleeps,<br/>still the owner
    Note over O: the report starts
    O->>L: reaper.task: obtain, waits
    O->>L: every task that allocates or frees: obtain, waits
    Note over O: all of them<br/>wait forever
    deactivate L
```

The wrong address lies in a heap, but no page belongs to it. `FreeMem()`, which does the work of `FreeVec()`, takes the VM area lock and calls the page-free function, and this function raises the alert. `Alert()` suspends the task so that the user can decide what to do with it, and the task sleeps **with the lock**. The bar shows how long the lock is held: to the end. The first victim is the reporter itself.

Both page-free functions have this error, in 53.89, 54.30 and 54.57 `[RE]`; a freeze of this kind was seen with 54.57, too `[Live]`. With a program that made such a free, the stock kernel froze and the serial log ended here `[Live]` (x5000-emu, `docs/os4-defects.md` §2):

```text
Kernel command line: serial

Registers pointing to code:
```

The difference to hang 1 is visible in the lock owners: five tasks wait for the same lock, and its owner is in no task list, because suspended tasks are kept elsewhere.

---

## How a Hang Looks From Outside

Kernel, interrupts and scheduler are alive. That is why the symptoms look like something else.

| Observation | Explanation |
|---|---|
| Keyboard and mouse are dead, USB devices keep their lights | input.device waits for a graphics lock, whose owner waits for memory. The USB tasks sleep as usual |
| The pointer may move for a while, menus do not open | the first victims are the tasks that allocate; others follow when they need memory |
| Sound goes on for a moment, then stops or repeats | the player runs until it needs a new buffer `[Inferred]` |
| Nothing in the log for hang 1 | no code notices the deadlock. A semaphore has no time limit |
| The log ends in a report for hang 2 | see above |
| A processor load of zero | idle.task runs. Every victim waits for signal bit 4, `SIGF_SINGLE` |

The list of a hung guest shows the pattern (excerpt) `[Live]` exec 53.89. `wait=00000010` is `SIGF_SINGLE`:

```text
-- running
6ffaa360 task    -128 running  wait=00000000 recvd=00000000 alloc=0000ffff sp=6ff85fc0  idle.task
-- ready
(empty)
-- waiting
6f980820 process    1 wait     wait=00000010 recvd=00000100 alloc=8000ffff sp=6064fca0  Workbench
6ff4a4e0 task      20 wait     wait=00000010 recvd=80000000 alloc=8000ffff sp=6fef3e70  input.device
```

On an emulator this list is read from the host: [Live Inspection](../13_diagnostics/live_inspection.md). On a real board there is no such view. [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md) describes what the debug output can tell instead.

---

## The Repair

The kernel patch of the x5000-emu project uses the standard cure: **one order for everybody**. The page lock becomes the outermost lock of the page layer.

- Two small helper functions were placed in free space of the kernel file. `lock2` takes the page lock and then the lock that was asked for. `unlock2` releases in reverse order.
- Every obtain and release of the backend, area, resource map, page hash and struct allocator locks goes through them. No other instruction changes.
- For hang 2, a third helper releases the VM area lock around the `Alert()` call and takes it again afterwards.

This works because semaphores nest: code that already owns the page lock simply takes it a second time. The price is less parallel work. Two tasks can no longer be in different parts of the page layer at once. On one processor core that costs little `[Inferred]`; it was not measured.

The history of the patch is a lesson in itself (x5000-emu, `docs/os4-pager-deadlock.md` §7, §10):

| Step | Result |
|---|---|
| Backend lock reordered | hang 1 gone in 20 boots of the stock kernel; the debug kernel then hung on the allocator circle |
| Allocator locks added | 24 clean cold boots of 54.30, then **a new hang**: `put` now took the page lock while its caller held the resource map lock |
| Area and resource map locks added | no circle with a page layer lock found by a lock checker; 28 clean boots |
| Page hash lock added | also safe for callers outside the kernel |

A partial reordering moved the deadlock to another pair. Clean boots alone did not find that; a tool that records *orders* instead of waiting for a collision did.

**Status.** The patch was tested in the emulator only, on 53.89 and 54.30. It has not been tried on a real X5000. There is no patch for 54.57.

---

## Candidates

The following places were found by reading the 54.30 code and in the reports of the lock checker (x5000-emu, `tools/os4-lockdep`). "Both versions" means 53.89 and 54.30. **Only C1 has been seen to stop a system, once.** The others are possibilities. They are listed so that someone who meets a freeze that is neither hang 1 nor hang 2 knows where to look.

### In the Kernel

| # | Place | What could happen | What is needed |
|---|---|---|---|
| C1 | The function that frees addresses in a resource map calls `Alert(0x01000011)` for a wrong size and `Alert(0x01000009)` for a range that is already free, both with the resource map lock held. Both versions `[RE]` | as hang 2, first for the page layer, then for all | damaged kernel data; a normal wrong `FreeVec()` does not get there. **Seen once**, see below |
| C2 | When a slab grows and no page is left, `PageMap` reaps other caches while it holds the backend lock. Reaping takes their cache locks. Another task that grows one of those caches holds the cache lock and wants the backend lock. Both versions `[RE]` | a circle | memory exhausted, and a second task outside `AllocVecTagList()`, for example one that creates a task |
| C3 | Low-memory handlers, and with them the expunge code of libraries, run with the VM area lock held. In 54.30, `PageMap` can also call them, with the backend lock held if a slab is growing, and in that case even if the caller gave `AVT_NoExpunge` `[RE]` | a handler that waits for another task may wait for a victim | memory exhausted, and a handler or expunge vector that waits |
| C4 | Locking a page that is swapped out suspends the caller until the pager has loaded it, with area lock and VM area lock held. Both versions `[RE]` | the pager must not need either lock before it is done | paging in use; no swapped page was ever seen |
| C5 | `PageDrop` holds the area lock and calls `PageUnmap`, which takes the backend lock, if a page is still mapped. A growing slab takes the two in the other order. Both versions `[RE]` | a circle | a caller that drops pages without unmapping them; the normal free paths unmap first |

**C1 was seen with 53.89.** A test program grew a file in `RAM:` until no memory was left. The debug kernel reported a wrong block size in a resource map and raised the alert; then the report broke off as in hang 2, and the guest stood still `[Live]`:

```text
[rmap_free_nc] *** Warning: Freed block 0x0200F490 doesn't match allocation size
[rmap_free_nc]              0x00004000 given, but is reall 0x00008000
[_impl_Alert] Alert (0x01000011) called from 0x01856AB8
[_impl_SuspendTask] Suspending self (Background CLI)
```

What damaged the map was not traced. The same kernel has the defect [K7](../13_diagnostics/known_defects.md#k7-extended-memory-when-no-page-is-left), which overwrites physical page 0 in this situation. The practical rule is the same: do not fill the memory through `RAM:`.

C2 to C4 have a common condition: memory is short or paging is active. A machine with 2 GiB and more rarely gets there. A freeze that only comes after memory has run out would fit.

### Outside the Kernel

The lock checker reported 31 pairs of locks taken in both orders during a boot of 54.30 with some work in the Shell, none of them in the page layer `[Live]` (debug kernel, patched). The addresses were assigned to modules for this article by comparing the code in memory with the module files. Two groups matter, with 20 and 6 pairs; of the other five, three are locks of graphics.library and intuition.library during startup and two are in newlib.library.

**File handles and environment variables: probably harmless.** 20 of the 31 pairs consist of one fixed lock and many different ones. The fixed lock belongs to env-handler. The others are the optional locks inside dos.library file handles: the code checks for the word "FILE" in the object before it takes the lock at offset 64 `[RE]`. A program holds the lock of its handle while it calls the handler of `ENV:`; the handler holds its own lock while it closes a file that *it* has opened. These are two different handles. They look like one because the memory of a closed handle is used again at the same address (last freed, first reused). The checker compares addresses, not lifetimes `[Inferred]`.

**Windows and layers: open.** Locks of intuition.library and of graphics.library (the layer functions) were taken in both orders:

| First task | Second task |
|---|---|
| input.device holds a layer lock and requests an Intuition lock | input.device or Workbench holds the Intuition lock and requests the layer lock |
| a window process holds layer locks and requests the Intuition lock | Workbench holds the Intuition lock and requests one of these layer locks |

Within one task the order does not matter. Between two tasks it does, unless a third lock always lies outside both. The checker found no such lock for these pairs in at least one direction `[Live]`. The autodoc recommends that programs make no Intuition calls while a layer is locked, because Intuition blocks on operations with windows and menus of that screen `[AutoDoc]` `layers.doc/LockLayer`. Whether the system breaks its own rule here, or whether the checker missed a guard, was not resolved. A freeze of this kind would look different: programs without windows would keep running, and memory could still be allocated.

---

## Example: Is the Memory Lock Busy?

`AVT_Wait, FALSE` is the only documented way to ask for the VM area lock without waiting. The program tries it 100 times. Run it from a script or a Shell that is already open. `IExec` and `IDOS` come from the startup code.

```c
#include <stdio.h>

#include <exec/exec.h>
#include <exec/exectags.h>
#include <proto/dos.h>
#include <proto/exec.h>

#define SAMPLES 100         /* one per 20 ms tick: about two seconds */

int main(void)
{
    uint32 busy = 0, run = 0, longest = 0, i;
    APTR p;

    for (i = 0; i < SAMPLES; i++) {
        /* AVT_Wait FALSE: NULL at once if another task holds the lock. */
        p = IExec->AllocVecTags(64,
            AVT_Type,      MEMF_PRIVATE,
            AVT_Wait,      FALSE,
            AVT_NoExpunge, TRUE,
            TAG_DONE);
        if (p != NULL) {
            IExec->FreeVec(p);
            run = 0;
        } else {
            busy++;
            if (++run > longest)
                longest = run;
        }
        IDOS->Delay(1);
    }
    printf("memory lock busy in %lu of %lu samples, longest run %lu\n",
           (unsigned long)busy, (unsigned long)SAMPLES, (unsigned long)longest);
    return busy == SAMPLES ? 20 : 0;
}
```

On the idle emulated system it printed the same line with 53.89 and 54.30 `[Live]`:

```text
memory lock busy in 0 of 100 samples, longest run 0
```

With a second task that allocated and freed 1 MiB in a loop, the result was 99 of 100 busy with 54.30 and 97 of 100 with 53.89, and the system was healthy `[Live]`. **Busy is therefore not the same as dead.** Such a loop keeps the lock almost all the time, because pages are mapped and cleared under it. Only a lock that stays busy for many seconds while nothing works points to a hang. The number also shows how much one program can slow down all others.

`AVT_Wait` covers only this one lock. The call can still wait if a slab has to grow and the backend lock is taken, and `FreeVec()` always waits `[RE]`.

The program is a probe, not a watchdog: during a real hang it cannot be loaded any more. A version that is started early and reports over the serial port is in [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md#step-2-start-a-heartbeat).

---

## What a Program Can Do

| Situation | Do | Avoid |
|---|---|---|
| Large temporary buffers | allocate once, reuse | allocate and free in every pass |
| Many short jobs | a worker task that waits for messages | a new process per job |
| Many small objects | item pool or memory pool | `AllocVecTags()` per object |
| An optional cache | `AVT_NoExpunge, TRUE` and `AVT_Wait, FALSE` | waiting for memory in a time-critical task |
| Own locks | a fixed order, written down | calling system functions that allocate while you hold a lock that a low-memory handler needs |

None of this removes the defects. It reduces the number of moments in which they can strike.

---

## Pitfalls

### 1. "It Hangs in My Program, So It Is My Lock"

The program that shows the hang is usually a victim. In all inspected cases the tasks in the circle were the Shell and command processes, not the program on the screen `[Live]`.

### 2. "A Memory Query Is Safe Everywhere"

```c fragment
/* Wrong: AvailMem() takes the VM area lock and may wait.
   Under Forbid() the wait lets other tasks run. */
IExec->Forbid();
largest = IExec->AvailMem(MEMF_ANY | MEMF_LARGEST);
p = IExec->AllocVecTags(largest, AVT_Type, MEMF_PRIVATE, TAG_DONE);
IExec->Permit();
```

The pair is not atomic, the wait is possible twice, and the block that takes all memory starts the handlers of candidate C3. Allocate what you need and handle NULL.

### 3. "The Debug Kernel Will Show the Deadlock"

It changes the timing, because it prints. The hang on the struct allocator was only seen with the debug kernel, the one on the backend mostly with the stock kernel. No kernel prints a message about either.

### 4. "One Clean Test Proves the Fix"

The stock 54.30 kernel boots cleanly most of the time. A test of a rare race needs counts for both sides, before and after.

---

## What Programmers From Other Systems Get Wrong

- **Linux**: the kernel tool lockdep has no counterpart in AmigaOS. Lock classes, annotations and warnings do not exist, and there is no "hung task" message.
- **Linux**: killing a process releases its kernel locks, because it leaves the kernel first. Here a suspended or removed task keeps every semaphore it owns.
- **AmigaOS 3.x**: `Forbid()` around an allocation was legal and atomic. Now it is neither a protection nor harmless.

---

## Unknown or Not Tested

- Frequency of either hang on real hardware.
- Whether the candidates C2 to C5 have ever caused a freeze.
- The candidates in 54.57. Only the two hangs were compared there.
- Locks of file systems and of the network stack were not examined.

---

## References

- SDK 54.25: `exec/semaphores.h`, `exec/exectags.h`, `exec/alerts.h`; autodocs `exec.doc` (`AllocVecTagList`, `ObtainSemaphore`, `AddMemHandler`)
- Disassembly of the kernels 53.89 and 54.30, for the two hangs also 54.57; of dos.library, env-handler, intuition.library and graphics.library of Update 2 `[RE]`
- x5000-emu, `docs/os4-pager-deadlock.md` (analysis, patch, test runs), `docs/os4-defects.md` §2, reports of `tools/os4-lockdep` for 54.30

## See Also

- [Memory System Internals](memory_system_internals.md)
- [Synchronization](synchronization.md)
- [Virtual Memory and Pager](virtual_memory_pager.md)
- [Known Defects](../13_diagnostics/known_defects.md)
- [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md)
