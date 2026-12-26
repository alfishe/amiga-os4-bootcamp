[← Home](../README.md) · [Exec](README.md)

# Interrupts and Exceptions — Servers, Soft Interrupts, Traps, Task Exceptions

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE (exec 53.89 on the X5000); differences in 54.30 and 54.57 and on other machines are marked

## Overview

An interrupt is a call for attention from the hardware: a disk has finished a transfer, a network card has received a packet. The processor stops the running program, executes a short function of the driver, the *interrupt server*, and goes on where it was. That way nobody has to ask the hardware again and again. This article is for people who write such a function, and for those who want to catch a failing instruction in their own program.

The kernel, exec, has four mechanisms with similar names. In each of them, code of yours is called from outside instead of by your own program:

| Mechanism | Triggered by | Runs in | Install with |
|---|---|---|---|
| Interrupt server | hardware | supervisor mode, interrupts off | `AddIntServer()` |
| Soft interrupt | `Cause()` | supervisor mode, interrupts off | `Cause()` itself |
| Trap handler | an instruction of this task that fails | supervisor mode, interrupts off | `SetTaskTrap()` |
| Task exception | a signal to this task | **user mode, normal task context** | the field `tc_ExceptCode` and `SetExcept()` |

"Supervisor mode" is the privileged state of the processor in which the kernel works. Only the last mechanism runs your code as an ordinary part of the task. The other three run with **all** interrupts off, so they must be short and must never wait.

The functions are those of AmigaOS 3.x, `AddIntServer()` and `Cause()`, but below them nothing is left of the old machine: no Paula chip with 15 interrupt sources, no seven processor levels. The PowerPC has **one** external interrupt input. An interrupt controller in front of it, on the X5000 an MPIC (Multicore Programmable Interrupt Controller), collects many sources. exec asks the controller for the source and calls the servers that are installed for it.

One difference from the documentation concerns every driver. Several cards can share a line, and the autodoc promises that the chain of servers stops at the first one that returns 1. It does not stop. Each server must therefore look at its own hardware and must cope with being called for nothing.[^chain]

You should know [tasks](tasks_and_scheduling.md) and [signals](messages_and_signals.md). An ordinary program needs none of this: window events, timers and finished I/O requests all arrive as messages.

---

## Basic Use

A driver allocates a node, installs it for the number of its interrupt, and removes it at the end:

```c fragment
/* Excerpt: "irq" comes from MapInterrupt() of the PCI device */
struct Interrupt *node = IExec->AllocSysObjectTags(ASOT_INTERRUPT,
    ASOINTR_Code, server,           /* your function */
    ASOINTR_Data, card,             /* its third argument */
    ASOINTR_Name, "example card",
    TAG_DONE);

if (node != NULL && IExec->AddIntServer(irq, node)) {
    /* ... the card may interrupt now ... */
    IExec->RemIntServer(irq, node);
}
IExec->FreeSysObject(ASOT_INTERRUPT, node);
```

The server itself is an ordinary C function; [Writing an Interrupt Server](#writing-an-interrupt-server) describes it. A [complete program](#complete-example-three-stages) that needs no special hardware follows below.

### What to Use for Which Purpose

| Need | Use |
|---|---|
| React to a PCI card of your driver | interrupt server, then a signal to a task |
| Measure time, wait for a moment | [timer.device](../09_devices/timer_device.md), not the vertical blank |
| Find out whether an address may be read | `IMMU->GetMemoryAttrs()`, not a trap handler |
| Find out what the processor can do | `GetCPUInfoTags()`, not a trap handler |
| Continue after an access error at a known place | trap handler for your own task |
| React to Ctrl-C or another signal | a normal signal and `Wait()`, not a task exception |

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

Seen from the kernel, one interrupt goes like this:[^path]

1. The CPU jumps to the vector for external interrupts, `0x500` in the PowerPC numbering, and clears bit EE (External Interrupt Enable) in the machine state register.
2. The HAL (hardware abstraction layer) saves the volatile registers into a `struct ExceptionContext`. Interrupts run on **their own stack**, not on that of the interrupted task; [which one](#which-stack-a-server-runs-on) is said below.
3. exec increments both nesting counters. Code called from here sees the state "disabled and forbidden", so a `Signal()` cannot switch tasks in the middle.
4. exec reads the source from the MPIC and masks it. It walks the chain, unmasks the source, writes the end-of-interrupt register, and asks again until no source is left.
5. On the way out it runs queued soft interrupts, then performs a pending task switch. That is how `Signal()` in a server wakes a task: the switch comes when the last handler has returned.

How the processor gets from the device to step 1, the registers of the interrupt controller and the timer that causes most of these exceptions are in [Interrupts and Timers of the X5000](../01_hardware/x5000/interrupts_and_timers.md).

Interrupts do not nest. EE stays off from step 1 to the end, for hardware servers, soft interrupts and traps alike. On the 68k a received serial byte (level 5) could interrupt the handler for a finished disk block (level 1). Here a slow server delays **every** other device and the timer:

<img src="assets/interrupt_servers_wait_in_line.svg" width="900" alt="On the 68k a level 5 handler interrupts a level 1 handler. Under ExecSG bit EE is 0 from the first server to the task switch, and server B, the soft interrupt and the woken task wait one after the other">

*Follow the lower part from left to right: server B, the soft interrupt and the woken task can only wait one after the other. Not to scale.*[^nest]

The woken task then competes by [priority](tasks_and_scheduling.md) like any other. For a task of priority 0 in a system with other activity, the time from `Signal()` in a server until the task ran was 449 µs on average and 12 ms at worst. The average is a property of the emulator we measured on. The large spread is to be expected on real hardware too.

### Which Stack a Server Runs On

It is the exception stack of the kernel, the one that every exception uses, and not a separate interrupt stack. The stub at the vector takes the stack pointer from the special register SPRG0 and stores the register back lowered by one step, so that an exception inside the handler gets the next piece: [The Path of an Exception](../17_powerpc/exceptions_and_privilege.md#the-path-of-an-exception), steps 4 and 5. In the X5000 kernel 54.57 the step is 4096 bytes, of which 992 are reserved for the saved context; in the other examined kernels of 54.57 it is 8192 bytes. A server on the X5000 and everything it calls therefore have about 3 KiB. That figure is our conclusion from the stub. For 53.89 we only saw that the stack pointer in a server pointed into kernel data; its step was not read. How many steps the whole area holds is not known for any kernel.[^intstack]

### Interrupt Numbers

`AddIntServer()` takes a number, and three ranges of numbers mean three different things:[^numbers]

| Number | Meaning in exec 53.89 |
|---|---|
| 0–15 | "legacy" chains with the names from `hardware/intbits.h`. No hardware behind them on an X5000; on Classic they are the sources of the Paula chip |
| 16 and up | source `number - 16` of the interrupt controller |
| `0x01000000` and up | global trap handlers, `TRAPNUM_...`, with `SetIntVector()` only. `AddIntServer()` returned `FALSE` for `TRAPNUM_ILLEGAL_INSTRUCTION`, although header and autodoc allow it |

The boot log shows the second kind. Virtual interrupt 56 is the graphics card on this machine:

```text
[_impl_AddIntServer] Adding interrupt server 0x6FFB8044 (Code: 0x01DA7D98) to virtual IRQ 56
[_impl_AddIntServer] Adding mpic interrupt to IRQ 40 (0x6FFB02E0)
[_impl_AddIntServer] Chain is empty, interrupts will be enabled
[_impl_AddIntServer] Unmasking interrupt
```

Never calculate such a number. A PCI driver gets it from `MapInterrupt()`, see [PCI Drivers](../14_driver_development/pci_drivers.md).

The legacy chains are a trap for old programs. Of the 16, only 3, 4, 5, 13, 14 and 15 exist on the X5000 and on the emulated Pegasos II and Sam460ex. For the others the private data pointer in ExecBase is `NULL`, except for 6, which holds data of another kind and no handler, and `AddIntServer()` does not test it. A 3.x program that adds a server to, say, `INTB_AUD0` therefore probably crashes inside exec; we did not try. Classic is different: there disk.resource fills the entries 1 and 12 as well, and audio.device 7 to 10.[^legacy]

**How does a program know which chains it may use?** No call answers that, and none is documented. For a program that must run on both kinds of machine the rule is:

| Chain | Use it |
|---|---|
| 3 `INTB_PORTS`, 4 `INTB_COPER`, 5 `INTB_VERTB`, 13 `INTB_EXTER`, 14, 15 `INTB_NMI` | on every machine. Whether anything ever calls the chain is another matter: see [The Vertical Blank](#the-vertical-blank) |
| all others (serial, disk, audio, blitter) | only on a Classic Amiga, after the test for custom chips: the word `classic.customchips` in the feature string, see [Programming a Classic Amiga](../14_driver_development/machine_classic.md). Elsewhere do not call `AddIntServer()` or `SetIntVector()` for them at all |

The test with `classic.customchips` is our advice, not a documented contract: on the emulated Classic system the chains 1, 7 to 10 and 12 were filled, by disk.resource and audio.device, and the remaining ones (0, 2, 6, 11) were not examined one by one. A look at `SysBase->IntVects[n].iv_Data` does not replace it: the field is `NULL` for most missing chains, but entry 6 holds other data on the X5000.

### The Vertical Blank

`INTB_VERTB`, number 5, still works, but it is a simulation. The servers are not called by exec's interrupt code. graphics.library calls them out of a soft interrupt, and so **`Context` is `NULL`** in a `VERTB` server. A handler that reads `Context->ip` without a test reads address 12.

Do not use this interrupt as a clock. `VBlankFrequency` in ExecBase says 50, and the servers were called 63 or 70 times per second on one emulated machine, about 33 times on another, and on the emulated Sam460ex **not once in 2 seconds**. The interval between two calls varied from 13.4 to 48 ms.[^vblank] A program must not wait for the vertical blank without a way out. For time, use [timer.device](../09_devices/timer_device.md).

---

## Writing an Interrupt Server

```c fragment
/* The shape of a native server. Compare: no registers, no Z flag */
uint32 server(struct ExceptionContext *Context, struct ExecBase *SysBase, APTR userData);
```

1. Read the status register of your hardware. If your device is not the reason, return 0.
2. Remove the reason, and read back so that the write has reached the card. The line is level-triggered: if it is still active when exec unmasks the source, the handler starts again at once.
3. Do the minimum, then `Signal()` a task or `Cause()` a soft interrupt.
4. Return 1. No version we examined looks at the value: put two servers on one chain, let the first always return 1, and the second is called just as often. But the documented meaning is "chain ends here", and another version may act on it. For the same reason return 0 whenever you are not sure.

Allocate the node with `ASOT_INTERRUPT`. exec distinguishes native from 68k handlers by the origin of the code: `AddIntServer()` changes the node type from `NT_INTERRUPT` (2) to `NT_EXTINTERRUPT` (20) for PowerPC code, and calls type 2 nodes through the emulator. Do not test for the type 2.[^nodetype]

**What a handler may call.** The autodocs have no complete list. They document `Signal()` and `ReplyMsg()` as safe. `PutMsg()`, `GetMsg()`, `Cause()`, `Disable()` and `Enable()` work the same way inside: interrupts off, counter, no wait. Everything that can wait is forbidden: `Wait()`, semaphores, mutexes, memory allocation, DOS, I/O with `DoIO()`. `IExec->DebugPrintF()` may be used from an interrupt, but it can take considerable time.[^maycall]

**Which data it may touch.** Memory that is always resident. `MEMF_SHARED` with `AVT_Lock` set to `TRUE` is right; the autodoc still says `MEMF_PUBLIC` ([Memory](memory.md)).

**Floating point.** Do not use it, and no AltiVec either. The FPU is enabled in the handler, so `float` seems to work, but the FPU registers of the interrupted task are not always saved. By our reasoning, a handler that calculates with `float` would change the registers of an innocent task without any error message.[^fpu]

---

## Soft Interrupts

`Cause()` puts a handler into one of five queues, for the priorities −32, −16, 0, +16 and +32. Values in between are rounded down to these steps, so 5 becomes 0 and −5 becomes −16. A node outside the range is ignored without a message, where the autodoc only says "not allowed".

When the handler runs depends on the caller. Called from a task, it runs **before `Cause()` returns**. Called from an interrupt server, it runs when the last hardware server has finished. Within `Disable()` it waits for the `Enable()`; within `Forbid()` it runs at once.[^soft]

One call of `Cause()`, with the places where it ends without a new run of the handler or with a delayed one:

```mermaid
flowchart TD
    C["Cause(node)"] --> R{"Priority within<br/>-32 to +32?"}
    R -->|"no"| IGN["Ignored, no message"]
    R -->|"yes"| RD["Rounded down to<br/>-32, -16, 0, +16 or +32"]
    RD --> QD{"Node already queued?<br/>type NT_EXTSOFTINT, 21"}
    QD -->|"yes"| ONE["Nothing more: one run<br/>for both calls"]
    QD -->|"no"| Q["Into the queue of its priority,<br/>type becomes 21"]
    Q --> W{"Who called?"}
    W -->|"a task, also within Forbid()"| NOW["Handler runs before<br/>Cause() returns"]
    W -->|"code within Disable()"| EN["Handler runs at Enable()"]
    W -->|"an interrupt server"| AFT["Handler runs after the last<br/>hardware server"]
    W -->|"another soft interrupt handler"| RET["Handler runs after that one<br/>has returned, whatever the priority"]
```

A node that is already queued is not queued again, so two `Cause()` calls within `Disable()` lead to one run. **Count your work in your own data**, not in the number of calls. And the queues have an order, but the handlers do not preempt each other: one of priority +32 that is caused by a running handler of priority 0 starts only after that one has returned.

The node type tells the state: `NT_EXTSOFTINT` (21) while queued, `NT_EXTINTERRUPT` (20) from the start of the handler on.

On the 68k, soft interrupts ran at a lower processor level than hardware interrupts, so moving work there helped the other devices. Under ExecSG they run with EE off as well, and all they do for others is let the *sources that are already pending* go first. Real relief comes from a task.

| Work | Place |
|---|---|
| Read status, acknowledge, empty a small hardware queue (FIFO) | interrupt server |
| Something that several servers or the timer trigger, some microseconds long | soft interrupt |
| Reaction to a reply message without a task switch | [`PA_SOFTINT` port](messages_and_signals.md#message-ports) |
| Everything longer, everything that allocates, waits or copies much | a task with high priority |

---

## Complete Example: Three Stages

A server on the vertical blank chain counts. Every tenth call it causes a soft interrupt, which signals the task. `IExec` comes from the startup code.[^example]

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

When an instruction fails, the CPU enters the kernel on another vector. If the task has a handler for this class, exec calls it. Without one, or if it returns 0, the kernel logs a fatal exception and calls its own handler, which suspends the task; then the Grim Reaper reports it ([ExecSG Overview](execsg_overview.md#when-a-task-crashes)).

The way of a failing instruction, to the two possible ends:

```mermaid
flowchart TD
    F["An instruction of the task fails"] --> V["CPU enters the kernel on the vector of the class,<br/>0x300 for a data access, 0x700 for a program exception"]
    V --> H{"Handler of this task<br/>for this class?"}
    H -->|"yes"| TH["Trap handler: supervisor mode,<br/>interrupts off, may change the context"]
    TH --> RV{"Return value"}
    RV -->|"1"| CONT["Task continues<br/>at Context->ip"]
    RV -->|"0: not mine"| LOG
    H -->|"no"| LOG["Kernel logs a fatal exception<br/>and calls its default handler"]
    LOG --> SUS["Task is suspended, with all<br/>its memory, locks and files"]
    SUS --> GR["reaper.task reports: registers,<br/>stack trace, disassembly"]
```

*Only one end lets the task go on. The task reaches it again and again if the handler returns 1 and has changed neither `ip` nor the reason of the fault.*

On 3.x there was one `tc_TrapCode` for everything, with 68k exception frames. The field still exists but `SetTaskTrap()` replaces it: one handler per class, in C.[^traps]

| Trap number | Reason | Address of the data |
|---|---|---|
| `TRAPNUM_DATA_SEGMENT_VIOLATION` | load or store without permission or mapping | `Context->dar` |
| `TRAPNUM_INST_SEGMENT_VIOLATION` | jump to memory that is not executable | `Context->ip` |
| `TRAPNUM_ALIGNMENT` | an access that the CPU cannot do unaligned | probably `Context->dar` |
| `TRAPNUM_ILLEGAL_INSTRUCTION`, `TRAPNUM_PRIVILEGE_VIOLATION`, `TRAPNUM_TRAP` | opcode, supervisor instruction in user mode, `trap` | – |
| `TRAPNUM_BUS_ERROR` | bus error or machine check | – |
| `TRAPNUM_FPU`, `TRAPNUM_TRACE`, `TRAPNUM_DATA_BREAKPOINT`, `TRAPNUM_INST_BREAKPOINT`, `TRAPNUM_ALTIVEC_ASSIST` | floating point, single step, breakpoints, AltiVec assist; not tested here | – |

The header marks two more, `TRAPNUM_THERMAL` and `TRAPNUM_PERFORMANCE`, as "System use only". exec refuses the first with the result 0, and whether it accepts the second depends on version and machine.[^sysonly]

### Handlers for Illegal Instructions Are Broken in 54.30 and 54.57

Handlers for a data access (DSI, data storage interrupt) work in all versions. The class "program exception" does not. It covers `TRAPNUM_ILLEGAL_INSTRUCTION`, `TRAPNUM_PRIVILEGE_VIOLATION`, `TRAPNUM_TRAP` and floating-point errors, which share one CPU vector and one path in the kernel. This is what a handler for `TRAPNUM_TRAP` and a single `trap` instruction do on the X5000:[^program]

| exec | Result | Reason in the kernel |
|---|---|---|
| 53.89 | the handler runs, the program continues | |
| 54.30 | the task dies: jump to address 0 | the vector takes the *address* of the pointer to the handler table for the table itself |
| 54.57 | the handler runs, then the kernel faults at 0x0000000D and the task dies | after the handler returns, new code uses the return value 1 as a pointer: `lwz r5,12(r3)`. The code belongs to another case, in which r3 holds the context. 54.30 has it too, but never gets there |

So do not use these classes for tests such as "does the CPU know this instruction"; ask `GetCPUInfoTags()`. And be careful with a crash report from 54.30 in which `ip` is 0x00000000. It can come from an illegal instruction or a `trap` somewhere else, for example a failed assertion, and the link register and the stack are the place to look.

**Other machines are not affected.** On the emulated Pegasos II and Sam460ex with 54.30 and on an emulated Classic system with 53.70, handlers for trap, illegal and privileged instructions run and the program continues; see [the table by machine](../17_powerpc/exceptions_and_privilege.md#the-program-exception). Both errors are listed as [K8 and K9](../13_diagnostics/known_defects.md#k8-program-exceptions-jump-to-address-0).

### Writing a Trap Handler

The handler has the same prototype as an interrupt server, with the opposite use of the context: it *changes* it. The return value 1 means "continue at `Context->ip`", 0 means "not mine", and the default handler takes over.

The autodoc leaves out two details. `Context->Traptype` is the PowerPC vector, not the `TRAPNUM_...` value: `0x700` for `TRAPNUM_TRAP`, `0x300` for a data access. And `ip` points **to** the failing instruction. If the handler returns 1 without changing `ip` or the reason, the instruction fails again, forever.

This program probes whether an address is readable:[^probe]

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

### The Context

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

`gpr[14]` to `gpr[31]` are valid only if `ECF_FULL_GPRS` is set in `Flags`. The autodoc says that an interrupt server normally gets only the volatile registers and must be prepared for both cases. In every call that we examined the flag was set, which is exactly how a missing test goes unnoticed.[^context]

The description of the exception stub of 54.57 in [Exceptions and Privilege](../17_powerpc/exceptions_and_privilege.md#the-path-of-an-exception) says that device interrupts are saved "with a shorter context". That is the case the autodoc warns about. Our servers on a hardware line ran on 53.89 only, and there the full set was saved; what a server sees in `Flags` on 54.30 and 54.57 was not examined. Test the flag.

The excerpt stops before the AltiVec registers `vscr`, `vr` and `vrsave`, which follow it. Offsets are in [ExecBase and Structures](execbase_and_structures.md).

---

## Task Exceptions

Despite the name, these have nothing to do with CPU exceptions. They are the closest relative of a POSIX signal handler. A program stores the address of its handler in `tc_ExceptCode` of its own task. `SetExcept(mask, mask)` then marks signals that shall *interrupt* the task instead of waiting for `Wait()`. When one arrives, exec calls `tc_ExceptCode` with three arguments, `SysBase`, the signals and `tc_ExceptData`; the return value is the set of signals to enable again.[^except]

The handler runs in user mode, on the stack of the task, with task switching and interrupts enabled. The received bit is cleared, and the exception signal stays enabled if the handler returns it. `Forbid()` holds an exception back.

**The delivery is later in 54.30 and 54.57.** A task that signals itself runs the handler at once in 53.89. In the 54.x kernels the call returns first. The exception then arrives at the next `Permit()` or `Reschedule()`, or later by itself if the task computes. `Enable()` no longer delivers it, and a task in `Delay()` gets it only after the delay has ended.[^late] Do not rely on "the handler has run when `Signal()` returns".

The handler can interrupt the task in the middle of `malloc()` or of a semaphore operation. Set a flag and return. In new programs use a normal signal and an event loop.

---

## Best Practices

1. Read your status register first, and return 0 if your card was not the reason.
2. Clear the reason in the hardware and read back before you return.
3. Move the work to a task; the server only acknowledges and signals.
4. Count work in your own data, not in calls of `Cause()`.
5. Never wait, allocate, print through DOS or use floating point in a handler.
6. Keep data for handlers in `MEMF_SHARED` memory with `AVT_Lock, TRUE`.
7. Test `Context` for `NULL` before you read it, and `ECF_FULL_GPRS` before you read `gpr[14]` to `gpr[31]`.
8. Get interrupt numbers from `MapInterrupt()`, never from a calculation or a table.
9. Stop the hardware, remove the server, free the node, in this order.
10. Let a trap handler accept only the one fault it expects.

---

## Pitfalls

### 1. The Server That Never Looks

```c fragment
/* Wrong: assumes that nobody calls us when another card interrupted */
static uint32 server(struct ExceptionContext *c, struct ExecBase *s, APTR data)
{
    struct Card *card = data;
    IExec->Signal(card->task, card->mask);      /* "it must be us" */
    return 1;
}
```

```c fragment
/* Right: read_status() and clear_status() stand for your register access */
static uint32 server(struct ExceptionContext *c, struct ExecBase *s, APTR data)
{
    struct Card *card = data;
    uint32 status = read_status(card);

    if (status == 0)
        return 0;                               /* another card */
    clear_status(card, status);
    IExec->Signal(card->task, card->mask);
    return 1;
}
```

You are called in every case, whichever card on the line was the reason.

### 2. The Lock in a Handler

```c fragment
/* Wrong: MutexObtain() may wait, an interrupt cannot */
IExec->MutexObtain(card->lock);
card->pending |= status;
IExec->MutexRelease(card->lock);
```

If the mutex is free this works, which makes the error hard to find. Protect data shared with a handler by `Disable()` and `Enable()` in the *task*; the handler needs nothing, because it cannot be interrupted:

```c fragment
/* Right: in the handler */
card->pending |= status;

/* Right: in the task */
IExec->Disable();
todo = card->pending;
card->pending = 0;
IExec->Enable();
```

### 3. The 68k Conventions

`A1` for the data, `A5` for the code, the Z flag as result, "preserve `A6`": all this is for 68k handlers only. A native handler is an ordinary C function with three arguments, and for soft interrupts the first one is unused.

### 4. The Long Soft Interrupt

A soft interrupt that takes long stops the timer, the network and the audio in the same way as a hardware server. The autodoc for `Disable()` gives 250 µs as the limit for time without interrupts. Signal a task and work there.

### 5. The Freed Node in the Chain

```c fragment
/* Wrong: the chain still points to the node and to the code */
IExec->FreeSysObject(ASOT_INTERRUPT, node);
```

`FreeSysObject()` does not know that a node is in a chain. Stop the hardware, take the node out, then free it:

```c fragment
/* Right: disable_card() stands for your register access */
disable_card(card);
IExec->RemIntServer(irq, node);
IExec->FreeSysObject(ASOT_INTERRUPT, node);
```

### 6. The Quick Interrupt

`ObtainQuickVector()` "will always return 0 from V50 upward", and it does. The fallback path with `AddIntServer()` is the only path. `AllocTrap()` still returns numbers, but the 68k `TRAP` instructions they stand for do not exist in native code.[^quick]

---

## Compared With Other Systems

| AmigaOS 4 | AmigaOS 3.x | Linux | Windows | Where the comparison ends |
|---|---|---|---|---|
| `AddIntServer()` | the same, by Paula source | `request_irq()` with `IRQF_SHARED` | `IoConnectInterruptEx()` | here every server of a chain is called, and the result is ignored |
| `Cause()` | the same, at a lower processor level | tasklet | deferred procedure call (DPC) | here interrupts are off meanwhile |
| Signal to a task | the same | threaded interrupt handler | work item | you create the task yourself |
| `SetTaskTrap()` | `tc_TrapCode` | handler for `SIGSEGV`, `SIGILL` | structured or vectored exception handling | the handler runs in supervisor mode |
| `SetExcept()` | the same | handler for `SIGUSR1` | asynchronous procedure call (APC) | delivery can be late, see [Task Exceptions](#task-exceptions) |

What a driver writer from one of these systems should know in addition:[^others]

- **Linux: no threaded interrupts, no per-line affinity, no `IRQ_HANDLED` accounting.** exec does not detect a stuck line and does not disable it. The machine just hangs in the handler loop.
- **Linux: a soft interrupt is not a softirq.** It runs with interrupts off.
- **3.x: interrupts have no levels.** A priority in the node orders one chain, nothing else.
- **3.x: `SetIntVector()`** has no Paula sources to offer, except on Classic. Use it, if at all, for the global trap numbers, which the header reserves for system and debugger use.

---

## Still Unknown

- Why no `VERTB` server was called on the emulated Sam460ex.
- What drives the soft interrupt of graphics.library that calls the `VERTB` chain, and its rate on real hardware.
- The total size of the exception stack on which servers run, and the size of one step in 53.89; see [Which Stack a Server Runs On](#which-stack-a-server-runs-on).
- Whether a server on a hardware line gets a context without `ECF_FULL_GPRS` on 54.30 and 54.57.
- Why `SetTaskTrap()` refuses the performance monitor trap on some machines and accepts it on others.

---

## References

- SDK 54.25: `exec/interrupts.h`, `hardware/intbits.h`, `exec/tasks.h`, `exec/nodes.h`, `exec/exectags.h`
- SDK 54.25 autodocs: `exec.doc` (`AddIntServer`, `RemIntServer`, `Cause`, `SetIntVector`, `SetTaskTrap`, `SetExcept`, `ObtainQuickVector`, `AllocTrap`, `ASOT_INTERRUPT`, `Disable`)
- x5000-emu, `docs/x5000-peripherals.md` §2 (interrupt numbers, MPIC)
- [Amiga Hardware Reference Manual, figure 7-4: Interrupt Priorities](http://amigadev.elowar.com/read/ADCD_2.1/Hardware_Manual_guide/node016F.html) (68k levels)

## See Also

- [Synchronization](synchronization.md)
- [Messages and Signals](messages_and_signals.md)
- [PCI Drivers](../14_driver_development/pci_drivers.md)
- [Exec Device Skeleton](../14_driver_development/exec_device_skeleton.md)
- [Petunia](../04_executables/petunia_68k.md)

[^chain]: The promise is in `exec.doc/AddIntServer`. Emulated X5000, calls of the second server for calls of the first. exec 53.89: 46 of 46 on a hardware line, 87 of 87 on the vertical blank chain. Vertical blank chain in 54.30 and 54.57: 112 of 112 and 109 of 109. For a shared hardware line in 54.x we only read the code: one function walks the chains of all sources and never looks at the result (debug kernels of the X5000; 54.30 also for the Pegasos II, Sam460ex and Classic).
[^path]: Disassembly of `kernel.debug` 53.89. What reading the source and writing the end of interrupt do in the MPIC: P5020 manual, section 24.4.1.2. The separate stack was seen on the emulated X5000: the stack pointer in a server was in kernel data.
[^nest]: In a hardware server, a soft interrupt and a trap the machine state register read `0x00003032`, in which bit EE (`0x8000`) is 0 (emulated X5000, exec 53.89). The upper part follows the levels in the Amiga Hardware Reference Manual, figure 7-4, see References. The delay of the woken task was measured on the same emulated machine.
[^numbers]: `exec/interrupts.h`, `exec.doc/AddIntServer`, the disassembly of 53.89 and the boot log. The refused trap number was tried.
[^legacy]: Read from the running systems: 53.89, 54.30 and 54.57 on the emulated X5000, 54.30 on the emulated Pegasos II and Sam460ex, 53.70 on an emulated Classic system. The missing test in `AddIntServer()` was read in the code.
[^vblank]: All rates are from emulated machines. X5000: 70 and 63 calls per second in two runs; in the second the interrupt of the graphics card itself came 41 times per second. Pegasos II and Sam460ex with exec 54.30. The caller was identified by the return addresses on the stack of a server, graphics.library 54.226.
[^nodetype]: Disassembly of exec 53.89; the change of the type was also seen on the running system.
[^maycall]: `exec.doc` for `Signal()`, `ReplyMsg()` and `DebugPrintF()`; the other functions were read in the disassembly of 53.89.
[^fpu]: In about 95 calls of a server on a hardware line, `Context->Flags` had `ECF_FPU` set in some calls and not in others; `ECF_FULL_GPRS` was set in all of them. The FPU was enabled by bit `0x2000` of the machine state register. Emulated X5000, exec 53.89.
[^soft]: Queues, rounding and the run after the last server: disassembly of exec 53.89. The other statements of this section were tested on the emulated X5000 with 53.89.
[^example]: The program was run on the emulated X5000; the output is from that run.
[^traps]: Classes from `exec/interrupts.h`; the path without a handler from the disassembly of 53.89. The use of `dar` for alignment faults is our conclusion.
[^sysonly]: `TRAPNUM_THERMAL` is refused in 53.89, 54.30 and 54.57. `TRAPNUM_PERFORMANCE`: accepted by 53.89 on the X5000 and by 54.30 on the Pegasos II; refused by 54.30 and 54.57 on the X5000, by 54.30 on the Sam460ex and by 53.70 on Classic. All machines emulated.
[^program]: Run on the emulated X5000; on this machine only `TRAPNUM_TRAP` was tried, the others share its path. The reasons were read in the debug and stock kernels. Stock 54.30: 0x01005DA4–0x01005E34, and the code that is never reached at 0x01005E38. Stock 54.57: 0x01006088–0x01006090. The first archive of FE Update 2 (54.28) has the same code as 54.30. How to read a crash report with `ip` 0 is our conclusion. Kernel addresses in these footnotes are link addresses; in a running X5000 the kernel's code lies 0x007FFF80 higher, see [Relocation](../02_boot/kicklayout_and_loader.md#relocation).
[^probe]: The program was run on the emulated X5000 with 53.89, 54.30 and 54.57. The values of `Traptype` were read in the same way.
[^context]: `exec/interrupts.h` and `exec.doc/AddIntServer`. The flag was set in 53.89 for a hardware line and for a trap, in 54.30 and 54.57 for a DSI trap.
[^except]: `exec.doc/SetExcept`. The behavior of the handler was tested on the emulated X5000 with 53.89; there `Permit()` and `Enable()` also deliver a pending exception, as read in the code.
[^late]: Emulated X5000. 53.89: after about 20 to 270 µs. 54.30 and 54.57: after 24 to 35 ms in our runs if the task computes.
[^quick]: Quotation from `exec.doc/ObtainQuickVector`; the result 0 was checked on the running system.
[^others]: AmigaOS 3.x: [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2), `exec.doc/AddIntServer`, `Cause`, `SetExcept` and `SetIntVector`, and `exec/tasks.h`. Linux: [generic IRQ handling](https://docs.kernel.org/core-api/genericirq.html), [softirqs and tasklets](https://docs.kernel.org/kernel-hacking/hacking.html), [IRQ affinity](https://docs.kernel.org/core-api/irq/irq-affinity.html), the sources [`spurious.c`](https://github.com/torvalds/linux/blob/master/kernel/irq/spurious.c) for a stuck line and [`softirq.c`](https://github.com/torvalds/linux/blob/master/kernel/softirq.c), and [signal(7)](https://man7.org/linux/man-pages/man7/signal.7.html). Windows: [IoConnectInterruptEx](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nf-wdm-ioconnectinterruptex), [DPC objects](https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/introduction-to-dpc-objects), [work items](https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/system-worker-threads), [structured](https://learn.microsoft.com/en-us/windows/win32/debug/structured-exception-handling) and [vectored exception handling](https://learn.microsoft.com/en-us/windows/win32/debug/vectored-exception-handling), [APC](https://learn.microsoft.com/en-us/windows/win32/sync/asynchronous-procedure-calls).
[^intstack]: The stub: disassembly of the X5000 debug kernel 54.57, as cited in [Exceptions and Privilege](../17_powerpc/exceptions_and_privilege.md#the-path-of-an-exception). That external interrupts take the same stub steps is stated there. The remaining 3 KiB are our subtraction. The observation on 53.89 is from the emulated X5000.
