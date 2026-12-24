[← Home](../README.md) · [Exec](README.md)

# Interrupts and Exceptions — Servers, Soft Interrupts, Traps, Task Exceptions

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE (exec 53.x); measured and disassembled with exec 53.89 on the emulated X5000; statements about 54.30 and 54.57 are marked

## Overview

A driver shares an interrupt line with another card. Its server finds that its own card was the reason, returns 1, and the autodoc promises that the chain stops there. On exec 53.89 it does not stop. Two servers were added to the same chain, the first always returned 1, and the second was called just as often: 46 of 46 times on a hardware line, 87 of 87 on the vertical blank chain `[Live]`. The vertical blank chain of 54.30 and 54.57 behaves the same, 112 of 112 and 109 of 109 `[Live]`. Each server must therefore look at its own hardware and must cope with being called for nothing.

The API is that of AmigaOS 3.x, `AddIntServer()` and `Cause()`, but below it nothing is left of the old machine. There is no Paula chip with 15 interrupt sources and no seven processor levels. The PowerPC has **one** external interrupt input, and an interrupt controller in front of it (on the X5000 an MPIC, Multiprocessor Interrupt Controller) that collects many sources. exec asks the controller for the source and calls the servers with **all** interrupts off.

Four different mechanisms are easy to confuse:

| Mechanism | Triggered by | Runs in | Install with |
|---|---|---|---|
| Interrupt server | hardware | supervisor mode, interrupts off | `AddIntServer()` |
| Soft interrupt | `Cause()` | supervisor mode, interrupts off | `Cause()` itself |
| Trap handler | an instruction of this task that fails | supervisor mode, interrupts off | `SetTaskTrap()` |
| Task exception | a signal to this task | **user mode, normal task context** | the field `tc_ExceptCode` and `SetExcept()` |

---

## From the Line to the Handler

```mermaid
flowchart TD
    A["Card raises its line"] --> B["MPIC: source n, not masked"]
    B --> C["CPU: vector 0x500, EE off"]
    C --> D["HAL: save volatile registers in ExceptionContext"]
    D --> E["exec: count up IDNestCnt and TDNestCnt"]
    E --> F["Ask the MPIC for the source, mask it"]
    F --> G["Call all servers of the chain by priority"]
    G --> H["Unmask, end of interrupt"]
    H --> I{"Another source?"}
    I -->|yes| F
    I -->|no| J{"Soft interrupts queued?"}
    J -->|yes| K["Run them, +32 first"]
    J -->|no| L{"Task switch pending?"}
    K --> L
    L -->|"yes, and no Forbid()"| M["Next ready task"]
    L -->|no| N["Interrupted task"]
```

The steps in detail `[RE]` exec 53.89 kernel.debug:

1. The CPU jumps to the vector for external interrupts, `0x500` in the PowerPC numbering, and clears bit EE (External Interrupt Enable) in the machine state register.
2. The HAL (hardware abstraction layer) saves the volatile registers into a `struct ExceptionContext`. Interrupts run on **their own stack**: the stack pointer in a server was in kernel data, far from the stack of the interrupted task `[Live]`.
3. exec increments both nesting counters. Code called from here sees the state "disabled and forbidden", so a `Signal()` cannot switch tasks in the middle.
4. exec reads the source from the MPIC and masks it. It walks the chain, unmasks the source, writes the end-of-interrupt register, and asks again until no source is left.
5. On the way out it runs queued soft interrupts, then performs a pending task switch. That is how `Signal()` in a server wakes a task: the switch comes when the last handler has returned.

Interrupts do not nest. EE stays off from step 1 to the end, for hardware servers, soft interrupts and traps. In all three the machine state register read `0x00003032`, in which bit EE (`0x8000`) is 0 `[Live]`. On the 68k a received serial byte (level 5) could interrupt the handler for a finished disk block (level 1) `[Web]` (Amiga Hardware Reference Manual, figure 7-4). Here a slow server delays **every** other device and the timer. The picture shows who waits for whom:

<img src="assets/interrupt_servers_wait_in_line.svg" width="900" alt="On the 68k a level 5 handler interrupts a level 1 handler. Under ExecSG bit EE is 0 from the first server to the task switch, and server B, the soft interrupt and the woken task wait one after the other">

*Lower part: drawn from the steps above, `[RE]` and `[Live]` with exec 53.89 on the emulated X5000. Upper part: from the levels in the hardware manual. Not to scale.*

The time from `Signal()` in a server until the task ran was 449 µs on average and 12 ms at worst, for a task of priority 0 in a system with other activity `[Live, emulated]`. The average is a property of the emulator. The large spread is real in principle: the task still competes by [priority](tasks_and_scheduling.md).

### Interrupt numbers

| Number | Meaning in exec 53.89 | Source |
|---|---|---|
| 0–15 | "legacy" chains with the names from `hardware/intbits.h`. No hardware behind them on an X5000; on Classic they are the sources of the Paula chip | `[AutoDoc]` `exec.doc/AddIntServer`, `[RE]` |
| 16 and up | source `number - 16` of the interrupt controller | `[RE]`, boot log |
| `0x01000000` and up | global trap handlers, `TRAPNUM_...`, with `SetIntVector()` only. `AddIntServer()` returned `FALSE` for `TRAPNUM_ILLEGAL_INSTRUCTION`, although header and autodoc allow it | `[SDK]` `exec/interrupts.h`, `[RE]`, `[Live]` |

The boot log shows the second kind. Virtual interrupt 56 is the graphics card on this machine:

```text
[_impl_AddIntServer] Adding interrupt server 0x6FFB8044 (Code: 0x01DA7D98) to virtual IRQ 56
[_impl_AddIntServer] Adding mpic interrupt to IRQ 40 (0x6FFB02E0)
[_impl_AddIntServer] Chain is empty, interrupts will be enabled
[_impl_AddIntServer] Unmasking interrupt
```

Never calculate such a number. A PCI driver gets it from `MapInterrupt()`, see [PCI Drivers](../14_driver_development/pci_drivers.md).

Of the 16 legacy chains only 3, 4, 5, 13, 14 and 15 exist on the X5000 in 53.89, 54.30 and 54.57, and on the emulated Pegasos II and Sam460ex in 54.30 `[Live]`. For the others the private data pointer in ExecBase is `NULL`, except for 6, which holds data of another kind and no handler `[Live]`, and `AddIntServer()` does not test it `[RE]`. A 3.x program that adds a server to, say, `INTB_AUD0` probably crashes inside exec `[Inferred]`; this was not tried. Classic is different: there disk.resource fills the entries 1 and 12 as well, and audio.device 7 to 10 `[Live]` (53.70).

### The vertical blank

`INTB_VERTB`, number 5, still works. It is a simulation. The servers are not called by exec's interrupt code but by graphics.library 54.226, out of a soft interrupt `[Live]` (return addresses on the stack of a server). Practical differences:

- **`Context` is `NULL`** in a `VERTB` server `[Live]`. A handler that reads `Context->ip` without a test reads address 12.
- The rate was 70 and 63 calls per second in two runs. In the second of them the interrupt of the graphics card itself came 41 times per second, and `VBlankFrequency` in ExecBase says 50 `[Live, emulated]`. The Pegasos II came to about 33 calls per second, and on the Sam460ex **not one call came in 2 seconds**; the reason was not examined (54.30) `[Live, emulated]`. So the rate is neither constant nor what ExecBase promises, and a program must not wait for this interrupt without a way out. Do not use it as a clock; use [timer.device](../09_devices/timer_device.md).
- The interval between two calls varied from 13.4 to 48 ms `[Live, emulated]`.

---

## Writing an Interrupt Server

```c fragment
/* The shape of a native server. Compare: no registers, no Z flag */
uint32 server(struct ExceptionContext *Context, struct ExecBase *SysBase, APTR userData);
```

1. Read the status register of your hardware. If your device is not the reason, return 0.
2. Remove the reason, and read back so that the write has reached the card. The line is level-triggered: if it is still active when exec unmasks the source, the handler starts again at once.
3. Do the minimum, then `Signal()` a task or `Cause()` a soft interrupt.
4. Return 1. exec 53.89 ignores the value `[RE]` `[Live]`, and so do 54.30 and 54.57: one function walks the chains of all sources and never looks at the result `[RE]` (debug kernels of the X5000; 54.30 also for the Pegasos II, Sam460ex and Classic). The vertical blank chain confirms it `[Live]`. But the documented meaning is "chain ends here" `[AutoDoc]`, and another version may act on it. For the same reason return 0 whenever you are not sure.

Allocate the node with `ASOT_INTERRUPT`. exec distinguishes native from 68k handlers by the origin of the code: `AddIntServer()` changes the node type from `NT_INTERRUPT` (2) to `NT_EXTINTERRUPT` (20) for PowerPC code, and calls type 2 nodes through the emulator `[RE]`; the change of the type was seen `[Live]`. Do not test for the type 2.

**What a handler may call.** There is no complete list in the autodocs. `Signal()` and `ReplyMsg()` are documented as safe `[AutoDoc]`. `PutMsg()`, `GetMsg()`, `Cause()`, `Disable()` and `Enable()` work the same way inside (interrupts off, counter, no wait) `[RE]`. Everything that can wait is forbidden: `Wait()`, semaphores, mutexes, memory allocation, DOS, I/O with `DoIO()`. `IExec->DebugPrintF()` may be used from an interrupt, but it can take considerable time `[AutoDoc]`.

**Which data it may touch.** Memory that is always resident. `MEMF_SHARED` with `AVT_Lock` set to `TRUE` is right; the autodoc still says `MEMF_PUBLIC` ([Memory](memory.md)).

**Floating point.** Do not use it, and no AltiVec either. In about 95 calls of a server on a hardware line, `Context->Flags` had `ECF_FPU` set in some calls and not in others; `ECF_FULL_GPRS` was set in all of them `[Live]`. So the FPU registers of the interrupted task are not always saved, but the FPU was enabled in the handler (bit `0x2000` of the machine state register) `[Live]`. A handler that calculates with `float` would then change the registers of an innocent task without any error message `[Inferred]`.

---

## Soft Interrupts

`Cause()` puts a handler into one of five queues, for the priorities −32, −16, 0, +16 and +32. Values in between are rounded down to these steps, so 5 becomes 0 and −5 becomes −16, and a node outside the range is ignored without a message `[RE]` (the autodoc says "not allowed").

- Called from a task, the handler runs **before `Cause()` returns** `[Live]`.
- Called from an interrupt server, it runs when the last hardware server has finished `[RE]`.
- Within `Disable()` it waits for the `Enable()`. Within `Forbid()` it runs at once `[Live]`.
- A node that is already queued is not queued again. Two `Cause()` calls within `Disable()` led to one run `[Live]`. **Count your work in your own data**, not in the number of calls.
- The queues have an order, the handlers do not preempt each other. While the handler of priority 0 was running, it caused one of priority +32. That one started only after the first had returned `[Live]`.

The node type tells the state: `NT_EXTSOFTINT` (21) while queued, `NT_EXTINTERRUPT` (20) from the start of the handler on `[RE]` `[Live]`.

On the 68k, soft interrupts ran at a lower processor level than hardware interrupts, so moving work there helped the other devices. In 53.89 they run with EE off as well. They only allow the *other sources that are already pending* to be served first. Real relief comes from a task.

| Work | Place |
|---|---|
| Read status, acknowledge, empty a small hardware queue (FIFO) | interrupt server |
| Something that several servers or the timer trigger, some microseconds long | soft interrupt |
| Reaction to a reply message without a task switch | [`PA_SOFTINT` port](messages_and_signals.md#message-ports) |
| Everything longer, everything that allocates, waits or copies much | a task with high priority |

---

## Complete Example: Three Stages

A server on the vertical blank chain counts. Every tenth call it causes a soft interrupt, which signals the task. Run on the emulated X5000 `[Live]`; `IExec` comes from the startup code.

```c
#include <stdio.h>

#include <dos/dos.h>
#include <exec/exec.h>
#include <exec/exectags.h>
#include <exec/interrupts.h>
#include <hardware/intbits.h>
#include <proto/exec.h>

struct Counter
{
    struct Interrupt *soft;
    struct Task      *task;
    uint32            mask;
    volatile uint32   hard_count;
    volatile uint32   soft_count;
};

/* Stage 1: with real hardware, read and clear the reason here. */
static uint32 hard_handler(struct ExceptionContext *ctx,
                           struct ExecBase *sysbase, APTR data)
{
    struct Counter *c = data;

    if (++c->hard_count % 10 == 0)
        IExec->Cause(c->soft);
    return 0;                   /* 1 if our card was the reason */
}

/* Stage 2: still an interrupt, but after the hardware was served. */
static void soft_handler(int32 unused, struct ExecBase *sysbase, APTR data)
{
    struct Counter *c = data;

    c->soft_count++;
    IExec->Signal(c->task, c->mask);
}

int main(void)
{
    struct Interrupt *hard = NULL;
    struct Counter *c;
    int8 sig = IExec->AllocSignal(-1);
    int i, rc = 20;

    c = IExec->AllocVecTags(sizeof(*c), AVT_Type, MEMF_SHARED,
                            AVT_Lock, TRUE, AVT_ClearWithValue, 0, TAG_DONE);
    if (sig == -1 || c == NULL)
        goto out;

    c->task = IExec->FindTask(NULL);
    c->mask = 1UL << sig;
    c->soft = IExec->AllocSysObjectTags(ASOT_INTERRUPT,
        ASOINTR_Code, soft_handler, ASOINTR_Data, c,
        ASOINTR_SoftInt, TRUE, TAG_DONE);
    hard = IExec->AllocSysObjectTags(ASOT_INTERRUPT,
        ASOINTR_Code, hard_handler, ASOINTR_Data, c,
        ASOINTR_Name, "example vblank counter", TAG_DONE);
    if (c->soft == NULL || hard == NULL)
        goto out;

    if (!IExec->AddIntServer(INTB_VERTB, hard))
        goto out;

    /* Stage 3: a task, where everything is allowed. */
    for (i = 0; i < 5; i++) {
        /* The interrupt may never come: Ctrl-C must work. */
        if (IExec->Wait(c->mask | SIGBREAKF_CTRL_C) & SIGBREAKF_CTRL_C)
            break;
        printf("hard %lu, soft %lu\n", (unsigned long)c->hard_count,
               (unsigned long)c->soft_count);
    }
    rc = 0;

    /* RemIntServer() first; then no new Cause() can happen. */
    IExec->RemIntServer(INTB_VERTB, hard);

out:
    IExec->FreeSysObject(ASOT_INTERRUPT, hard);
    if (c != NULL) {
        IExec->FreeSysObject(ASOT_INTERRUPT, c->soft);
        IExec->FreeVec(c);
    }
    if (sig != -1)
        IExec->FreeSignal(sig);
    return rc;
}
```

```text
hard 10, soft 1
hard 20, soft 2
hard 30, soft 3
hard 40, soft 4
hard 50, soft 5
```

The order at the end matters. After `RemIntServer()` nobody can call `Cause()` any more, and a soft interrupt that was still queued has run before the task continues. Only then may the memory go. A program that ends without `RemIntServer()` leaves a pointer to unloaded code in a system chain.

---

## Traps

When an instruction fails, the CPU enters the kernel on another vector. If the task has a handler for this class, exec calls it. Without one, or if it returns 0, the kernel logs a fatal exception and calls its own handler, which suspends the task `[RE]`; then the Grim Reaper reports it ([ExecSG Overview](execsg_overview.md#when-a-task-crashes)).

On 3.x there was one `tc_TrapCode` for everything, with 68k exception frames. The field still exists but `SetTaskTrap()` replaces it: one handler per class, in C.

| Trap number | Reason | Address of the data |
|---|---|---|
| `TRAPNUM_DATA_SEGMENT_VIOLATION` | load or store without permission or mapping | `Context->dar` |
| `TRAPNUM_INST_SEGMENT_VIOLATION` | jump to memory that is not executable | `Context->ip` |
| `TRAPNUM_ALIGNMENT` | an access that the CPU cannot do unaligned | `Context->dar` `[Inferred]` |
| `TRAPNUM_ILLEGAL_INSTRUCTION`, `TRAPNUM_PRIVILEGE_VIOLATION`, `TRAPNUM_TRAP` | opcode, supervisor instruction in user mode, `trap` | – |
| `TRAPNUM_BUS_ERROR` | bus error or machine check | – |
| `TRAPNUM_FPU`, `TRAPNUM_TRACE`, `TRAPNUM_DATA_BREAKPOINT`, `TRAPNUM_INST_BREAKPOINT`, `TRAPNUM_ALTIVEC_ASSIST` | floating point, single step, breakpoints, AltiVec assist `[SDK]` `exec/interrupts.h`; not tested here | – |

exec refuses `TRAPNUM_THERMAL` with the result 0 in all three versions. On the X5000, 53.89 accepts `TRAPNUM_PERFORMANCE`, and 54.30 and 54.57 refuse it `[Live]`. The answer depends on the machine: with 54.30 the Pegasos II accepts it and the Sam460ex refuses it, and Classic with 53.70 refuses it `[Live]`. The header marks both as "System use only".

### Handlers for Illegal Instructions Are Broken in 54.30 and 54.57

Handlers for a data access (DSI, data storage interrupt) work in all three versions `[Live]`. The class "program exception" does not. It covers `TRAPNUM_ILLEGAL_INSTRUCTION`, `TRAPNUM_PRIVILEGE_VIOLATION`, `TRAPNUM_TRAP` and floating-point errors, which share one CPU vector and one path in the kernel `[RE]`. On the X5000 only `TRAPNUM_TRAP` was run. A test program with a handler for `TRAPNUM_TRAP` and one `trap` instruction `[Live]`:

| exec | Result | Reason in the X5000 kernel, debug and stock `[RE]` |
|---|---|---|
| 53.89 | the handler runs, the program continues | |
| 54.30 | the task dies: jump to address 0 | the vector takes the *address* of the pointer to the handler table for the table itself (stock 0x01005DA4–0x01005E34) |
| 54.57 | the handler runs, then the kernel faults at 0x0000000D and the task dies | after the handler returns, new code uses the return value 1 as a pointer: `lwz r5,12(r3)` (stock 0x01006088–0x01006090). The code belongs to another case, in which r3 holds the context. 54.30 has it too (0x01005E38), but never gets there |

Two consequences. Do not use these classes for tests such as "does the CPU know this instruction"; ask `GetCPUInfoTags()`. And in 54.30, a crash report with `ip` 0x00000000 can come from an illegal instruction or a `trap` somewhere else, for example a failed assertion: look at the link register and the stack `[Inferred]`. The first archive of FE Update 2 (54.28) has the same code as 54.30 `[RE]`. **Other machines are not affected**: with 54.30 on the emulated Pegasos II and Sam460ex and with 53.70 on an emulated Classic system, handlers for trap, illegal and privileged instructions ran and the program continued `[Live]`; see [the table by machine](../17_powerpc/exceptions_and_privilege.md#the-program-exception). Both errors are listed as [K8 and K9](../13_diagnostics/known_defects.md#k8-program-exceptions-jump-to-address-0).

### Writing a Trap Handler

The handler has the same prototype as an interrupt server, with the opposite use of the context: it *changes* it. The return value 1 means "continue at `Context->ip`", 0 means "not mine", and the default handler takes over.

Two details that the autodoc leaves out:

- `Context->Traptype` is the PowerPC vector, not the `TRAPNUM_...` value: `0x700` for `TRAPNUM_TRAP`, `0x300` for a data access `[Live]`.
- `ip` points **to** the failing instruction. If the handler returns 1 without changing `ip` or the reason, the instruction fails again, forever.

A probe for a readable address, run on the emulated X5000 with 53.89, 54.30 and 54.57 `[Live]`:

```c
#include <stdio.h>

#include <exec/exec.h>
#include <exec/interrupts.h>
#include <proto/exec.h>

struct Probe
{
    volatile BOOL   armed;
    volatile uint32 address;
};

static ULONG dsi_handler(struct ExceptionContext *ctx,
                         struct ExecBase *sysbase, APTR data)
{
    struct Probe *p = data;

    if (!p->armed)
        return 0;               /* a real bug: let the system report it */
    p->armed = FALSE;
    p->address = ctx->dar;
    ctx->ip += 4;               /* skip the one faulting instruction */
    return 1;
}

static BOOL readable(struct Probe *p, const volatile uint32 *where)
{
    BOOL ok;

    p->armed = TRUE;
    (void)*where;               /* one load instruction */
    ok = p->armed;              /* the handler clears it */
    p->armed = FALSE;
    return ok;
}

int main(void)
{
    static struct Probe probe;
    static uint32 good = 1;

    if (!IExec->SetTaskTrap(TRAPNUM_DATA_SEGMENT_VIOLATION,
                            dsi_handler, &probe))
        return 20;

    printf("good: %d\n", readable(&probe, &good));
    printf("bad:  %d", readable(&probe, (uint32 *)0x00000010));
    printf(", fault address 0x%08lx\n", (unsigned long)probe.address);

    IExec->SetTaskTrap(TRAPNUM_DATA_SEGMENT_VIOLATION, NULL, NULL);
    return 0;
}
```

```text
good: 1
bad:  0, fault address 0x00000010
```

The `armed` flag is essential. A handler that skips every failing instruction turns a crash with a report into silent data corruption. Every other fault must return 0. For a plain question about access rights, `IMMU->GetMemoryAttrs()` needs no trap; see [ExecSG Overview](execsg_overview.md).

### The context

```c sdk=exec/interrupts.h
struct ExceptionContext
{
    uint32  Flags;    /* Flags, describing the context (READ-ONLY)*/
    uint32  Traptype; /* Type of trap (READ-ONLY) */
    uint32  msr;      /* Machine state */
    uint32  ip;       /* Return instruction pointer */
    uint32  gpr[32];  /* r0 - r31 */
    uint32  cr;       /* Condition code register */
    uint32  xer;      /* Extended exception register */
    uint32  ctr;      /* Count register */
    uint32  lr;       /* Link register */
    uint32  dsisr;    /* DSI status register. Only set when valid */
    uint32  dar;      /* Data address register. Only set when valid */
    float64 fpr[32];  /* Floating point registers */
    uint64  fpscr;    /* Floating point control and status register */
```

`gpr[14]` to `gpr[31]` are valid only if `ECF_FULL_GPRS` is set in `Flags` `[SDK]`. The autodoc says that an interrupt server normally gets only the volatile registers and must be prepared for both cases `[AutoDoc]` `exec.doc/AddIntServer`. In 53.89 the flag was set in every call that was examined, for a hardware line and for a trap; in 54.30 and 54.57 it was set for a DSI trap `[Live]`. Test the flag, do not assume either. Offsets are in [ExecBase and Structures](execbase_and_structures.md).

---

## Task Exceptions

A program stores the address of its handler in `tc_ExceptCode` of its own task. `SetExcept(mask, mask)` then marks signals that shall *interrupt* the task instead of waiting for `Wait()`. When one arrives, exec calls `tc_ExceptCode` with three arguments, `SysBase`, the signals and `tc_ExceptData`; the return value is the set of signals to enable again `[AutoDoc]` `exec.doc/SetExcept`. This is the closest relative of a POSIX signal handler.

Tested in 53.89 `[Live]`: the handler ran in user mode, on the stack of the task, with task switching and interrupts enabled. The received bit was cleared, and the exception signal stayed enabled because the handler returned it. `Permit()` and `Enable()` also deliver a pending exception `[RE]`, so `Forbid()` holds it back.

**The delivery is later in 54.30 and 54.57.** A task that signals itself runs the handler at once in 53.89, after about 20 to 270 µs. In the 54.x kernels the call returns first. The exception then arrives at the next `Permit()` or `Reschedule()`, or later by itself, after 24 to 35 ms in our runs, if the task computes. `Enable()` no longer delivers it, and a task in `Delay()` got it only after the delay had ended `[Live, emulated]`. Do not rely on "the handler has run when `Signal()` returns".

Despite the name it has nothing to do with CPU exceptions. The handler can interrupt the task in the middle of `malloc()` or of a semaphore operation. Set a flag and return. In new programs use a normal signal and an event loop.

---

## Pitfalls

### 1. Relying on the Return Value for a Shared Line

```c fragment
/* Wrong: assumes that nobody calls us when another card interrupted */
static uint32 server(struct ExceptionContext *c, struct ExecBase *s, APTR data)
{
    struct Card *card = data;
    IExec->Signal(card->task, card->mask);      /* "it must be us" */
    return 1;
}
```

Read your status register first and return 0 if nothing is pending. You are called in every case.

### 2. Using a Lock in a Handler

```c fragment
/* Wrong: MutexObtain() may wait, an interrupt cannot */
IExec->MutexObtain(card->lock);
card->pending |= status;
IExec->MutexRelease(card->lock);
```

If the mutex is free this works, which makes the error hard to find. Protect data shared with a handler by `Disable()` and `Enable()` in the *task*; the handler needs nothing, because it cannot be interrupted.

### 3. 68k Conventions

`A1` for the data, `A5` for the code, the Z flag as result, "preserve `A6`": all this is for 68k handlers only. A native handler is an ordinary C function with three arguments, and for soft interrupts the first one is unused.

### 4. "A Soft Interrupt Is Cheap, So It May Take Long"

It stops the timer, the network and the audio in the same way as a hardware server. The autodoc for `Disable()` gives 250 µs as the limit for time without interrupts.

### 5. Freeing While a Handler Is Installed

`FreeSysObject()` does not know that a node is in a chain. Stop the hardware, `RemIntServer()`, then free.

### 6. `ObtainQuickVector()`

It "will always return 0 from V50 upward" `[AutoDoc]`, confirmed `[Live]`. The fallback path with `AddIntServer()` is the only path. `AllocTrap()` still returns numbers, but the 68k `TRAP` instructions they stand for do not exist in native code.

---

## What Programmers From Other Systems Get Wrong

- **Linux: no threaded interrupts, no per-line affinity, no `IRQ_HANDLED` accounting.** exec does not detect a stuck line and does not disable it. The machine just hangs in the handler loop.
- **Linux: a soft interrupt is not a softirq.** It runs with interrupts off.
- **3.x: interrupts have no levels.** A priority in the node orders one chain, nothing else.
- **3.x: `SetIntVector()`** has no Paula sources to offer, except on Classic. Use it, if at all, for the global trap numbers, which the header reserves for system and debugger use.

---

## Unknown or Not Tested

- Two servers on one hardware line with exec 54.x: that the return value is ignored was read in the code there, not measured.
- Why no `VERTB` server was called on the emulated Sam460ex.
- What drives the soft interrupt of graphics.library that calls the `VERTB` chain, and its rate on real hardware.
- The size of the interrupt stack.
- Why `SetTaskTrap()` refuses the performance monitor trap on some machines and accepts it on others.
- Behavior of `AddIntServer()` for the legacy chains without data.

## References

- SDK 54.25: `exec/interrupts.h`, `hardware/intbits.h`, `exec/tasks.h`, `exec/nodes.h`, `exec/exectags.h`
- SDK 54.25 autodocs: `exec.doc` (`AddIntServer`, `RemIntServer`, `Cause`, `SetIntVector`, `SetTaskTrap`, `SetExcept`, `ObtainQuickVector`, `AllocTrap`, `ASOT_INTERRUPT`, `Disable`)
- exec 53.89 kernel.debug, disassembly and boot log
- x5000-emu, `docs/x5000-peripherals.md` §2 (interrupt numbers, MPIC)
- [Amiga Hardware Reference Manual, figure 7-4: Interrupt Priorities](http://amigadev.elowar.com/read/ADCD_2.1/Hardware_Manual_guide/node016F.html) (68k levels)

## See Also

- [Synchronization](synchronization.md)
- [Messages and Signals](messages_and_signals.md)
- [PCI Drivers](../14_driver_development/pci_drivers.md)
- [Exec Device Skeleton](../14_driver_development/exec_device_skeleton.md)
- [Petunia](../04_executables/petunia_68k.md)
