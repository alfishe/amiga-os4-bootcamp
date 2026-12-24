[← Home](../README.md) · [Exec](README.md)

# Kernel Locks and Deadlocks — Lock Order, Two Known Hangs, Candidates

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; described from exec 54.30 (Update 2 with hotfix), differences to 53.89 are marked; the two hangs exist in 54.57 (Update 3) too

## Overview

The kernel of AmigaOS 4 protects its own lists with locks. A lock can be held by one task at a time, and every other task that asks for it sleeps until it is released. If that never happens, the sleepers wait forever. The usual cause is a **deadlock**: two tasks each hold one lock and wait for the one that the other holds. This article describes the locks of the memory system, two defects of the kernel in which tasks wait forever, how such a hang looks from outside, and what a program can do to meet it less often.

The two defects matter because nearly every program needs memory all the time. `AllocVecTags()`, `FreeVec()` and `StartDMA()` take the same semaphore, and so do calls that look like harmless questions, `AvailMem()` and `TypeOfMem()`. If its owner never releases it, the first task that touches memory stops, then the next one, and after a few seconds the machine shows a perfect but frozen picture with an idle processor.

In the first defect, two tasks take two kernel locks in opposite order; starting and ending two Shell commands is enough to trigger it. In the second, a single task is suspended by an alert while it holds a lock.

Both defects are in the machine code, so they exist on every machine that runs these kernels. The hangs themselves were observed on an emulated X5000, whose timing differs from the hardware. How often a real board meets them is unknown.

You should know tasks ([Tasks and Scheduling](tasks_and_scheduling.md)) and locks; how to use locks in a program of your own is the subject of [Synchronization](synchronization.md). If you have a frozen system in front of you and want to identify a lock, go to the [lookup part](#lookup-identifying-a-lock) at the end.

---

## The Locks of the Memory System

AmigaOS 3.x protected its memory list with `Forbid()`, one lock for everything, which cannot deadlock against itself. ExecSG uses about a dozen kinds of semaphores and mutexes in its memory system. Task switching is off for less time, but now *all* code must take the locks in one order, and it does not.

Three of these locks appear in the following sections. The first covers whole allocations. The other two belong to the *page layer*, the part of the kernel that manages memory in pages of 4 KiB:

- the **VM area lock** is needed by every allocation and every release (VM: virtual memory);
- the **page lock** protects the lists of page descriptors, the kernel's records about single pages;
- the **backend lock** protects the pool of physical pages.

[Memory System Internals](memory_system_internals.md) explains the allocators behind them, and the [table of all locks](#lookup-identifying-a-lock) is at the end.

---

## Hang 1: Page Lock Against Backend Lock

The Shell runs each command with `NewStackRun()`, which maps memory for a stack when the command starts and unmaps it when the command ends. Both operations need the page lock and the backend lock. Mapping takes the page lock first, unmapping takes the backend lock first. Suppose one Shell starts a command at the moment when another command ends:

```mermaid
sequenceDiagram
    participant S as Shell Process<br/>starts a command
    participant P as page lock
    participant B as backend lock
    participant C as Background CLI<br/>its command has ended
    C->>B: PageUnmap: obtain
    B-->>C: granted
    S->>P: PageGet: obtain
    P-->>S: granted
    S->>B: PageMap: obtain, waits
    C->>P: PageUnmap, next page: obtain, waits
    Note over S,C: each waits for the lock the other one holds
```

1. The Background CLI unmaps the old stack. `PageUnmap` takes the backend lock and keeps it for the whole operation.
2. The Shell Process allocates the new stack. `PageGet` takes the page lock to fetch a page descriptor.
3. Few descriptors are left, so `PageGet` has to refill the supply. The refill calls `PageMap`, which requests the backend lock and waits for the Background CLI.
4. The Background CLI reaches the next page in its loop and requests the page lock, which the Shell Process holds.

Neither task can go on, and a semaphore has no time limit. In a hung system the lock owners show the circle:[^owners]

```text
60a16e20 Background CLI               -> sem 022d861c nest=1 queue=1 owner 5d168ab0 Shell Process
5d168ab0 Shell Process                -> sem 021730b6 nest=1 queue=1 owner 60a16e20 Background CLI
```

Each line reads: this task waits for this semaphore, which is held `nest` times by this owner while `queue` tasks wait. The lines were printed by a script of the emulator project that inspects the stopped guest from the host; it is not part of this knowledge base. What it does can be repeated by hand, and the steps are in [From a Waiting Task to the Owner of the Lock](../13_diagnostics/live_inspection.md#from-a-waiting-task-to-the-owner-of-the-lock). The two addresses are the page lock, ExecBase + 2410 with ExecBase at 0x022D7CB2, and the backend lock; the [lookup below](#lookup-identifying-a-lock) shows how to recognize them.

Two waiting tasks alone would not freeze the machine. But the Shell Process also held the VM area lock, which every allocation needs. Workbench and other programs queued up for it. The process of a console window waited for a graphics lock, input.device waited for a lock of that process, and the keyboard and mouse tasks waited for input.device.[^victims]

The order can be read directly in the code of `PageUnmap`. It takes the backend lock before the loop and the page lock once per page inside it:

```asm
; PageUnmap, exec 54.30 stock kernel, link addresses
0104d6a0  lwz   r9,892(r31)     ; IExec vector: PageBackendLock
          ...                   ; loop over the pages:
0104d7bc  addi  r4,r4,2410      ; ExecBase + 0x96A, the page lock
0104d7c8  bctrl                 ; ObtainSemaphore
          ...                   ; move the page to another list, release
0104d810  lwz   r9,896(r31)     ; PageBackendUnlock
```

### Two More Circles in the Same Layer

The page layer keeps its small records, such as page descriptors, in *struct allocators*. Each of them is a list of free records with a lock of its own. When the list runs short, the allocator refills it with a fresh page, and to get that page it calls the page layer while it still holds its lock. This leads to two more pairs of locks that are taken in both orders.

**Allocator lock and page lock.** One task calls the allocator's `get`, which takes the allocator lock, finds too few descriptors and calls `PageGet`, which takes the page lock. Another task is in `PageDrop`, holds the page lock and returns descriptors with `put`, which takes the allocator lock. This hang was seen once, with the debug kernel.

**Allocator lock and backend lock.** This one showed up in the debug kernel of FE Update 3:[^third]

| Task | Holds | Waits for |
|---|---|---|
| a program that writes to `RAM:`, in the function that allocates pages for an extended memory object | backend lock | allocator lock |
| the task that starts a new process: the allocator is empty, the refill calls `PageMap` | allocator lock | backend lock |

53.89 and 54.30 have both of these orders in their code, too, and FE Update 3 did not change the lock orders of `PageGet`, `PageMap` and `PageUnmap`. The counts of hung and clean boots are in [Known Defects](../13_diagnostics/known_defects.md#k1-deadlock-in-the-pager).

---

## Hang 2: An Alert Under a Lock

Here only one task is involved, and there is no circle. A program calls `FreeVec()` with a wrong address: it lies in a heap, but no page belongs to it.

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

1. `FreeMem()`, which does the work of `FreeVec()`, takes the VM area lock and calls the function that frees pages.
2. This function finds no page descriptor for the address and raises an alert.
3. `Alert()` suspends the task, so that the user can decide what to do with it. The task sleeps **with the lock**. In the diagram, the bar shows how long the lock is held: to the end.
4. The crash reporter, `reaper.task`, starts its report and soon needs the VM area lock itself. It is the first victim. Every task that allocates or frees memory follows.

In a test with such a free, the stock kernel froze, and the serial log ended in the middle of the report:[^alert]

```text
Kernel command line: serial

Registers pointing to code:
```

The lock owners tell this hang from the first one. Five tasks waited for the same lock, and its owner was in no task list, because suspended tasks are kept elsewhere; [Crashed and Suspended Tasks](../13_diagnostics/live_inspection.md#crashed-and-suspended-tasks) says how to reach one all the same. The kernel has two functions that free pages, and both have the error, in 53.89, 54.30 and 54.57.

---

## Why the Locks Collide

The circles above exist because some code of the page layer requests a second lock against the normal order.

The normal order is easiest to see in an `AllocVecTags()` call. It takes the VM area lock and then the lock of a *slab cache*, which hands out blocks of one size ([Memory System Internals](memory_system_internals.md) explains the allocators). If the cache is empty, it needs a new slab, and the call goes down into the page layer: the pool of physical pages, a range of addresses, and the records for both. The solid arrows show this way down. An arrow means that the first lock is held while the second is requested.[^graph]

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

The solid arrows alone have no circle. The dotted ones close circles together with the others. Three of them start at the struct allocator lock, because the refill runs with this lock held: its `PageGet` takes the page lock and the area lock of the heap it allocates from, its `PageMap` takes the backend lock.

A circle in this graph is a *possible* deadlock. It becomes a real one when two tasks are on different sides of it at the same moment, and nothing else keeps them apart. Three pairs have already stopped a system: page and backend, page and allocator, allocator and backend.

Often the outermost lock does keep the tasks apart. As long as both come through `AllocVecTagList()`, the VM area lock lets only one of them in, and the order below does not matter. The trouble comes from callers that use the page layer directly: `NewStackRun()`, task creation, the refill of a struct allocator, extended memory objects.

---

## How a Hang Looks From Outside

Kernel, interrupts and scheduler are alive, and so the symptoms point to something else: the keyboard, the USB stack, the graphics card.

| Observation | Explanation |
|---|---|
| Keyboard and mouse are dead, USB devices keep their lights | input.device waits for a graphics lock, whose owner waits for memory. The USB tasks sleep as usual |
| The pointer may move for a while, menus do not open | the first victims are the tasks that allocate; others follow when they need memory |
| Sound goes on for a moment, then stops or repeats | probably the player runs until it needs a new buffer |
| Nothing in the log for hang 1 | no code notices the deadlock. A semaphore has no time limit |
| The log ends in a report for hang 2 | the reporter needs the lock itself |
| A processor load of zero | idle.task runs. Every victim waits for signal bit 4, `SIGF_SINGLE` |

The task list of a hung system shows the pattern (excerpt, exec 53.89). `wait=00000010` is `SIGF_SINGLE`, the signal of the locks:

```text
-- running
6ffaa360 task    -128 running  wait=00000000 recvd=00000000 alloc=0000ffff sp=6ff85fc0  idle.task
-- ready
(empty)
-- waiting
6f980820 process    1 wait     wait=00000010 recvd=00000100 alloc=8000ffff sp=6064fca0  Workbench
6ff4a4e0 task      20 wait     wait=00000010 recvd=80000000 alloc=8000ffff sp=6fef3e70  input.device
```

On an emulator this list is read from the host: [Looking Inside a Running System](../13_diagnostics/live_inspection.md). The list above comes from the same script as the owner lines of hang 1; `tools/os4probe.py tasks` of this base prints the same fields. On a real board there is no such view. [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md) describes what the debug output can tell instead.

---

## What a Program Can Do

You cannot remove the defects, but you can reduce the number of moments in which they can strike. Each allocation, each new process and each command is such a moment.

| Situation | Do | Avoid |
|---|---|---|
| Large temporary buffers | allocate once, reuse | allocate and free in every pass |
| Many short jobs | a worker task that waits for messages | a new process per job |
| Many small objects | item pool or memory pool | `AllocVecTags()` per object |
| An optional cache | `AVT_NoExpunge, TRUE` and `AVT_Wait, FALSE` | waiting for memory in a time-critical task |
| Pointers to freed memory | set them to NULL after `FreeVec()` | `FreeVec()` with a wrong address, which can cause hang 2; see [Memory](memory.md#6-freevec-twice) |
| Own locks | a fixed order, written down | calling system functions that allocate while you hold a lock that a low-memory handler needs |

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

On an idle system it prints:[^probe]

```text
memory lock busy in 0 of 100 samples, longest run 0
```

**Busy is not the same as dead.** With a second task that allocated and freed 1 MiB in a loop, 99 of 100 samples were busy with 54.30 and 97 of 100 with 53.89, on a healthy system. Such a loop keeps the lock almost all the time, because pages are mapped and cleared under it. Only a lock that stays busy for many seconds while nothing works points to a hang. The number also shows how much one program can slow down all others.

`AVT_Wait` covers only this one lock. The call can still wait if a slab has to grow and the backend lock is taken, and `FreeVec()` always waits. During a real hang the program cannot be loaded any more; a version that is started early and reports over the serial port is in [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md#step-2-start-a-heartbeat).

---

## The Repair

The x5000-emu project has a kernel patch that uses the standard cure: **one order for everybody**. The page lock becomes the outermost lock of the page layer, so a task that needs any other lock of this layer takes the page lock first.

Two small helper functions sit in free space of the kernel file. `lock2` takes the page lock and then the lock that was asked for; `unlock2` releases in reverse order. Every obtain and release of the backend, area, resource map, page hash and struct allocator locks goes through them, and no other instruction changes. For hang 2, a third helper releases the VM area lock around the `Alert()` call and takes it again afterwards.

This works because semaphores nest: code that already owns the page lock simply takes it a second time. The price is less parallel work, since two tasks can no longer be in different parts of the page layer at once. On one processor core that should cost little; it was not measured.

It took four steps to get there:[^repair]

| Step | Result |
|---|---|
| Backend lock reordered | hang 1 gone in 20 boots of the stock kernel; the debug kernel then hung on the allocator circle |
| Allocator locks added | 24 clean cold boots of 54.30, then **a new hang**: `put` now took the page lock while its caller held the resource map lock |
| Area and resource map locks added | no circle with a page layer lock found by a lock checker; 28 clean boots |
| Page hash lock added | also safe for callers outside the kernel |

The second step had only moved the deadlock to another pair, and 24 clean boots did not show it. What found it was a lock checker, a tool that records the *orders* in which locks are taken instead of waiting for a collision.

The patch was tested in the emulator only, on 53.89 and 54.30. It has not been tried on a real X5000, and there is none for 54.57.

---

## Pitfalls

### 1. Blaming the Program That Hangs

The program that shows the hang is usually a victim. In the hangs we inspected, the tasks in the circle were mostly the Shell and command processes, once also `ramlib`, the process that loads libraries for everybody.

### 2. The Memory Query Under Forbid()

```c fragment
/* Wrong: AvailMem() takes the VM area lock and may wait.
   Under Forbid() the wait lets other tasks run. */
IExec->Forbid();
largest = IExec->AvailMem(MEMF_ANY | MEMF_LARGEST);
p = IExec->AllocVecTags(largest, AVT_Type, MEMF_PRIVATE, TAG_DONE);
IExec->Permit();
```

The pair is not atomic, the wait is possible twice, and the block that takes all memory starts the low-memory handlers with the lock held (candidate C3 [below](#in-the-kernel)). Allocate what you need and handle NULL:

```c fragment
/* Right: no Forbid(), a size of your own, and a way out */
p = IExec->AllocVecTags(needed, AVT_Type, MEMF_PRIVATE, TAG_DONE);
if (p == NULL)
    return FALSE;
```

### 3. Waiting for the Debug Kernel to Report It

The debug kernel changes the timing, because it prints. The hang on the struct allocator was only seen with the debug kernel, the one on the backend mostly with the stock kernel. No kernel prints a message about either.

### 4. One Clean Test as Proof of a Fix

The stock 54.30 kernel boots cleanly most of the time. A test of a rare race needs counts for both sides, before and after.

---

## Compared With Other Systems

| Question | AmigaOS 4 | AmigaOS 3.x | Linux |
|---|---|---|---|
| Locks around the memory lists | about a dozen kinds | `Forbid()` | many, with a documented order |
| Tool that checks the order | none in the system | not needed | lockdep, in debug builds of the kernel |
| Message about a hung task | none | none | "hung task" report, if the kernel is built with it |
| Task ends or is suspended while it holds a kernel lock | keeps the lock | `Forbid()` is suspended while the task waits | a signal takes effect only on the way out of the kernel; lockdep reports a lock that is still held there |
| `Forbid()` around an allocation | neither a protection nor harmless | legal and atomic | does not exist for programs |

The column for Linux describes code inside the kernel.[^others]

---

## Lookup: Identifying a Lock

The locks of the memory system are ordinary `SignalSemaphore` structures or exec mutexes. A semaphore nests: its owner can take it again. None of them has a name. To identify one in a hung system, compare the address with ExecBase and with the areas. The three in bold are the main actors in the hangs. Offsets are decimal unless marked.[^locks]

| Lock | Kind | Where | Protects |
|---|---|---|---|
| **VM area lock** | semaphore | ExecBase + 652 holds a **pointer** to the VM area structure; the semaphore is at + 32 of that structure | the list of areas, and in practice every allocation |
| memory mutex | mutex | ExecBase + 2384 | nothing in addition; only taken under the VM area lock by `AllocVecTagList()` |
| pool list mutex | mutex | ExecBase + 2380 | the list of memory pools |
| cache lock | semaphore | each slab cache + 14 | slabs and free slots of one size |
| **backend lock** | semaphore | ExecBase + 648 (`Private04`) holds a **pointer** to the page backend; the semaphore is at + 14 of it | the pool of physical pages |
| area lock | semaphore | each VM area + 20 | allocation of addresses in this area |
| resource map lock | semaphore | each resource map + 44; the map is part of its area, at area + 232 | free lists and boundary tags |
| page hash lock | semaphore | each area + 176 | the table from address to page descriptor |
| **page lock** | semaphore | **inside** ExecBase, at + 2410 (0x96A) | the four lists of pages |
| struct allocator lock | semaphore | each struct allocator + 24 | page descriptors, boundary tags, tree nodes |

The area lock and the resource map lock of one area are 0x100 bytes apart.

### From an Unknown Semaphore Address to Its Name

A semaphore that a task waits for is recognized by `ln_Type` 15 at offset 8; its owner is at + 40 ([Layout of the Lock Objects](synchronization.md#layout-of-the-lock-objects)). To name it:

1. **Compute the three fixed ones.** Read ExecBase, then the pointers at + 648 and + 652. The page lock is ExecBase + 2410, the backend lock the first pointer + 14, the VM area lock the second pointer + 32. In the hang of 53.89 shown above these were 0x022D861C, 0x021730B6 and 0x02173078.
2. **A struct allocator?** The five allocator objects lie in the data of the kernel, at fixed addresses for one kernel file. For the stock kernel 53.89 with ExecBase at 0x022D7CB2 they were: `page` 0x022DBBCC, `vmarea` 0x022D9378, `boundary tag` 0x023723A0, `buddy_tag` 0x023723F4, `radix_tree_node` 0x023728A8; the lock is 24 bytes behind each. For other kernels their addresses were not noted.
3. **An area, its resource map or its page hash?** Each area is one block of 15,360 bytes, so such a lock lies 20, 176 or 276 bytes behind the start of an area. The areas hang on lists in the VM area structure; the heads of these lists were not established well enough to give offsets here. The practical way is backwards: a page descriptor names its area at + 28 ([Memory System Internals](memory_system_internals.md#page-descriptor)).
4. **A slab cache?** The kernel keeps all caches in one list, whose head was not determined. A page descriptor of a slab page names its cache at + 20, and the lock is 14 bytes behind that address.
5. **None of these.** Then it is probably not a lock of the memory system: public semaphores are in `SemaphoreList` of ExecBase with a name, and locks of libraries lie in the data of their module ([Live Inspection](../13_diagnostics/live_inspection.md)).

The two mutexes cannot be read this way. Whether the word at ExecBase + 2380 and + 2384 is the mutex object or a pointer to it was not noted, and the layout of a mutex object is not established, so its owner cannot be taken from a dump. This matters little in practice: the memory mutex is only taken by a task that already holds the VM area lock.

**For which kernels do the offsets hold?** The page lock at ExecBase + 2410, the backend lock through + 648 and the VM area lock through + 652 were seen in the memory of hung systems with the stock kernels 53.89 and 54.30. The other rows were read in the disassembly of 54.30 only. For 54.57 none of the offsets was checked; test them before you rely on them, with the rule of step 1: a real semaphore has the value 15 at offset 8.[^lockversions]

### Who Takes the VM Area Lock

These functions can wait for it:[^vmusers]

`AllocVecTagList`, `FreeMem` (also reached through `FreeVec`), `AvailMem`, `TypeOfMem`, `LockMem`, `UnlockMem`, `CachePreDMA`, `CachePostDMA`, `StartDMA`, `EndDMA`, `GetDMAList`, the paging code, and a few internal helpers.

Disk drivers use `StartDMA()`, so file access stops as well. The crash reporter seems to use `TypeOfMem()` or a relative of it to describe the registers, because its report breaks off exactly there.

---

## Lookup: Freezes That Are Neither Hang 1 nor Hang 2

These places were found by reading the 54.30 code and with the lock checker of x5000-emu. **Only C1 has been seen to stop a system, once.** The others are possibilities.

### In the Kernel

All of them are in 53.89 and in 54.30, except what C3 says about 54.30; 54.57 was not examined for them.[^candidates]

| # | Place | What could happen | What is needed |
|---|---|---|---|
| C1 | The function that frees addresses in a resource map calls `Alert(0x01000011)` for a wrong size and `Alert(0x01000009)` for a range that is already free, both with the resource map lock held | as hang 2, first for the page layer, then for all | damaged kernel data; a normal wrong `FreeVec()` does not get there |
| C2 | When a slab grows and no page is left, `PageMap` reaps other caches while it holds the backend lock. Reaping takes their cache locks. Another task that grows one of those caches holds the cache lock and wants the backend lock | a circle | memory exhausted, and a second task outside `AllocVecTagList()`, for example one that creates a task |
| C3 | Low-memory handlers, and with them the expunge code of libraries, run with the VM area lock held. In 54.30, `PageMap` can also call them, with the backend lock held if a slab is growing, and in that case even if the caller gave `AVT_NoExpunge` | a handler that waits for another task may wait for a victim | memory exhausted, and a handler or expunge vector that waits |
| C4 | Locking a page that is swapped out suspends the caller until the pager has loaded it, with area lock and VM area lock held | the pager must not need either lock before it is done | paging in use; no swapped page was ever seen |
| C5 | `PageDrop` holds the area lock and calls `PageUnmap`, which takes the backend lock, if a page is still mapped. A growing slab takes the two in the other order | a circle, not drawn in the [graph](#why-the-locks-collide) | a caller that drops pages without unmapping them; the normal free paths unmap first |

C1 struck when a test program under 53.89 grew a file in `RAM:` until no memory was left. The debug kernel reported a wrong block size in a resource map and raised the alert; then the report broke off as in hang 2, and the system stood still:

```text
[rmap_free_nc] *** Warning: Freed block 0x0200F490 doesn't match allocation size
[rmap_free_nc]              0x00004000 given, but is reall 0x00008000
[_impl_Alert] Alert (0x01000011) called from 0x01856AB8
[_impl_SuspendTask] Suspending self (Background CLI)
```

What damaged the map was not traced. The same kernel has the defect [K7](../13_diagnostics/known_defects.md#k7-extended-memory-when-no-page-is-left), which overwrites physical page 0 in this situation. The practical rule is the same: do not fill the memory through `RAM:`.

C2 to C4 need a machine that is short of memory or paging. With 2 GiB and more that is rare, but a freeze that only comes after memory has run out would fit.

### Outside the Kernel

During a boot of 54.30 with some work in the Shell, the lock checker reported 31 pairs of locks taken in both orders, none of them in the page layer of the patched kernel. Two groups matter, with 20 and 6 pairs.[^checker] The locks of file systems and of the network stack were not examined.

**File handles and environment variables (20 pairs): probably harmless.** Each pair consists of one fixed lock, which belongs to env-handler, and one of many optional locks inside dos.library file handles. A program holds the lock of its handle while it calls the handler of `ENV:`, and the handler holds its own lock while it closes a file that *it* has opened. These are two different handles. They look like one because the memory of a closed handle is used again at the same address, and the checker compares addresses, not lifetimes.

**Windows and layers (6 pairs): open.** Locks of intuition.library and of graphics.library (the layer functions) were taken in both orders:

| First task | Second task |
|---|---|
| input.device holds a layer lock and requests an Intuition lock | input.device or Workbench holds the Intuition lock and requests the layer lock |
| a window process holds layer locks and requests the Intuition lock | Workbench holds the Intuition lock and requests one of these layer locks |

Within one task the order does not matter. Between two tasks it does, unless a third lock always lies outside both, and for these pairs the checker found no such lock in at least one direction. The autodoc recommends that programs make no Intuition calls while a layer is locked, because Intuition blocks on operations with windows and menus of that screen.[^layers] Whether the system breaks its own rule here, or whether the checker missed a guard, is not resolved.

A freeze of this kind would look different from the two hangs: programs without windows would keep running, and memory could still be allocated.

---

## References

- SDK 54.25: `exec/semaphores.h`, `exec/exectags.h`, `exec/alerts.h`; autodocs `exec.doc` (`AllocVecTagList`, `ObtainSemaphore`, `AddMemHandler`)
- x5000-emu, `docs/os4-pager-deadlock.md` (analysis, patch, test runs), `docs/os4-defects.md` §2, reports of `tools/os4-lockdep` for 54.30

## See Also

- [Memory System Internals](memory_system_internals.md)
- [Synchronization](synchronization.md)
- [Virtual Memory and Pager](virtual_memory_pager.md)
- [Known Defects](../13_diagnostics/known_defects.md)
- [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md)

[^owners]: Stock 53.89 kernel on a hung emulated X5000: x5000-emu, `docs/os4-pager-deadlock.md` §2.2 and §2.3. The circle of page lock and allocator lock is in §3 of the same document.
[^victims]: The same document, §2.3 and, for the VM area lock, `docs/os4-defects.md` §2.2. The victims were read in another run than the owner list above, with the same circle.
[^third]: Lock owners read from the memory of the hung emulated X5000, kernel without any patch; the code from the kernel, in the stock 54.57 at 0x010652E4 and 0x01065324. The orders in 53.89, 54.30 and 54.57 were compared in the disassembly. Kernel addresses in these footnotes are link addresses; in a running X5000 the kernel's code lies 0x007FFF80 higher, see [Relocation](../02_boot/kicklayout_and_loader.md#relocation).
[^alert]: x5000-emu, `docs/os4-defects.md` §2, emulated X5000. The error was read in the code of all three versions; a freeze of this kind was also seen with 54.57.
[^graph]: Disassembly of exec 54.30.
[^repair]: x5000-emu, `docs/os4-pager-deadlock.md` §7 and §10.
[^locks]: Disassembly of exec 54.30.
[^vmusers]: From a search of the kernels 53.89 and 54.30 for code that loads the address of this lock and obtains it. That the crash reporter needs the lock is our conclusion from the place where the log ends.
[^candidates]: Read in the disassembly of both versions. C1 was seen on the emulated X5000.
[^checker]: Reports of `tools/os4-lockdep` in x5000-emu, debug kernel 54.30, patched. We assigned the addresses to modules by comparing the code in memory with the module files. Of the other five pairs, three are locks of graphics.library and intuition.library during startup and two are in newlib.library. The lock of a file handle is at offset 64; the code checks for the word "FILE" in the object before it takes it. That a reused address explains the 20 pairs is our conclusion (last freed, first reused).
[^layers]: Recommended in `layers.doc/LockLayer`.
[^probe]: Emulated X5000, the same line with 53.89 and 54.30. What `AVT_Wait` does not cover was read in the code.
[^others]: AmigaOS 3.x: [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2), `exec.doc/Forbid` and `AllocPooled`, which say that `AllocMem()` and `FreeMem()` imply `Forbid()`; `exec.doc` has no function that checks locks or reports hung tasks. Linux: [lock order of the memory code](https://docs.kernel.org/mm/process_addrs.html), [lockdep](https://docs.kernel.org/locking/lockdep-design.html) and its [source](https://github.com/torvalds/linux/blob/master/kernel/locking/lockdep.c), the options `PROVE_LOCKING` and `DETECT_HUNG_TASK` in [`Kconfig.debug`](https://github.com/torvalds/linux/blob/master/lib/Kconfig.debug), [`preempt_disable()`](https://docs.kernel.org/locking/preempt-locking.html), [signal(7)](https://man7.org/linux/man-pages/man7/signal.7.html).
[^lockversions]: 53.89: x5000-emu, `docs/os4-internals.md` §2.3 and `docs/os4-defects.md` §2.2, memory of a hung guest with ExecBase at 0x022D7CB2. 54.30: `docs/os4-pager-deadlock.md` §10, a hung guest with ExecBase at 0x0239ECC2, page lock at 0x0239F62C and backend lock at 0x0223B182. The addresses of the allocator objects are from the first document.
