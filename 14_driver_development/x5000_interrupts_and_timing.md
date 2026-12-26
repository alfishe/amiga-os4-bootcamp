[← Home](../README.md) · [Driver Development](README.md)

# Interrupts and Timing on the X5000 — From Line to Server, Interrupt Numbers, Time Sources

<!-- type: concept -->

> **Applies to**: AmigaOne X5000/20 with AmigaOS 4.1 FE, exec 53.89, timer.device 53.2; measured on the emulated board

## Overview

An **interrupt** is a signal with which a device stops the processor for a moment: the disk has finished, a network packet has arrived. The processor leaves the running program, calls a function of the driver, the *interrupt server*, and goes back. A **timer** does the same after a certain time.

This article is for people who write a driver for the AmigaOne X5000 or who need exact time in a program. It follows an interrupt from the device to the server, says which number a driver has to pass, shows how all timer requests and the task switch live on a single counter, and helps to choose a time source.

The controller, the table of interrupt numbers and the counters themselves are described in [Interrupts and Timers of the X5000](../01_hardware/x5000/interrupts_and_timers.md). The rules that hold on all machines, with soft interrupts and traps, are in [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md), and [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md) explains what the scheduler does with a tick. If you only want to wait or to measure time in a program, start with [timer.device](../09_devices/timer_device.md).

The usual first mistake is the number. A driver that passes the number of the chip manual to `AddIntServer()` gets no error. It gets the interrupt of another device, or none.

Time depends on one place: task switching, `Delay()`, and every timer request run on a single register of the CPU core, the decrementer.

---

## Basic Use

A driver installs its server with `AddIntServer()`. For a PCI card, the device object knows the right number:

```c fragment
uint32 number = dev->MapInterrupt();        /* never a constant */
if (!IExec->AddIntServer(number, irq))      /* irq: ASOT_INTERRUPT object */
    return FALSE;
/* ... */
IExec->RemIntServer(number, irq);
```

A program that needs time asks timer.device and reads the frequency instead of assuming one:

```c fragment
struct EClockVal a, b;
uint32 freq = ITimer->ReadEClock(&a);       /* ticks per second */
work();
ITimer->ReadEClock(&b);
```

A complete program follows in [the example](#example-accuracy-of-waits-and-the-vertical-blank).

---

## From Device to Server

The Multicore Programmable Interrupt Controller (MPIC) in the P5020 collects all device interrupts and presents one of them to the CPU.

```mermaid
sequenceDiagram
    participant D as Device
    participant M as MPIC
    participant C as CPU
    participant K as Kernel
    participant S as Servers
    D->>M: raise line of source 68
    M->>C: external interrupt
    C->>K: vector 0x500
    K->>M: read acknowledge
    M-->>K: 68
    loop until the vector is spurious
        K->>M: mask source 68
        K->>S: walk the chain of virtual IRQ 84
        S->>D: serve the device
        K->>M: unmask source 68, end of interrupt
        K->>M: read acknowledge again
        alt cause cleared, no other source pending
            M-->>K: spurious, leave the loop
        else cause still set in the device
            M-->>K: 68 again, the loop never ends
        end
    end
    K->>C: return, maybe to another task
```

The e5500 has no fixed exception vectors. "Vector 0x500" here, and 0x900 further down, are offsets that the kernel itself chooses through the IVOR registers of the core; the table is in [Exceptions and Privilege](../17_powerpc/exceptions_and_privilege.md#the-vectors-of-the-x5000).

In the kernel's handler this takes five steps:[^handler]

1. The exception code saves the registers in an `ExceptionContext` and calls the handler.
2. Reading the acknowledge register returns the vector of the pending source with the highest priority. The kernel has programmed each vector to be equal to the source number, so no table lookup is needed.
3. The source is **masked**, a counter for it is incremented, and the server chain runs.
4. The source is unmasked, and the kernel writes the end-of-interrupt register.
5. The kernel reads the acknowledge register **again** and repeats steps 3 and 4 until it gets the spurious vector. Several pending interrupts are handled in one exception.

The spurious vector is 0xFFFF: the kernel writes this value to the spurious vector register at start-up and compares the low 16 bits of every acknowledge with it. When it gets that value it still writes the end-of-interrupt register once before it returns. The chip manual advises against this, because it could end an interrupt that is still in service. Here none is, since the kernel has ended each one before it asks again. Acknowledge and end of interrupt belong to the block of the calling core at CCSR offset 0x040000, the spurious vector register is a global one at 0x0410E0; the offsets are in [Address Map](../01_hardware/x5000/address_map.md#interrupt-controller).

While a server runs, its own line is masked, so it cannot be entered twice for one source. But if it returns without clearing the cause in the device, a level interrupt is pending again right after step 4, and the loop never ends: the machine freezes. If your new driver stops the whole system at its first interrupt, look here first.

---

## The Number for AddIntServer()

`AddIntServer()` takes a **virtual IRQ**. It is the number of the source at the interrupt controller plus 16, and for an internal interrupt of the chip manual the number of the manual plus 32: SATA 1 is 52 in the manual, 68 at the controller and 84 for `AddIntServer()`. The scheme is drawn in [Three Numbers for One Interrupt](../01_hardware/x5000/interrupts_and_timers.md#three-numbers-for-one-interrupt). Drivers for PCI cards must call `MapInterrupt()`, because the number depends on the slot.

The debug kernel helps by logging both numbers when a server is added:

```text
[_impl_AddIntServer] Adding interrupt server 0x6FFFD7E0 (Code: 0x01DBE0EC) to virtual IRQ 84
```

A second line names the source, `Adding mpic interrupt to IRQ 68`. For the first server on a chain two more follow: `Chain is empty, interrupts will be enabled` and `Unmasking interrupt`.

### What AddIntServer() Accepts

| Number | Meaning | Hardware |
|---|---|---|
| 0 to 15 | the interrupt levels of the old Paula chip; only some of these chains exist | none: software calls the chain |
| 16 to 263 | MPIC source 0 to 247 | yes, with gaps: the chip has no sources 12 to 15, for example |
| other numbers | `AddIntServer()` returns `FALSE` | |
| 0x01000000, 0x02000000, … | global trap handlers, `enTrapNumbers` | CPU exceptions |

The last row is a trap in itself. The autodoc allows these numbers, but `AddIntServer()` of 53.89 returns `FALSE` for them; `SetIntVector()` takes them, see [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md#interrupt-numbers). The header restricts global trap handlers to "system and debugger use"; a program should use the handler of its own task.

`AddIntServer()` checks the range, not the device. A server on virtual IRQ 28 is accepted although the chip has no such source, and it is never called.[^accept]

### Servers of a Running System

| Virtual IRQ | Device | Server found[^devices] |
|---|---|---|
| 5 | none: vertical blank (`INTB_VERTB`) | graphics.library |
| 17, 19 | transceiver chips (PHYs) of the Ethernet ports | 19: `p50x0_eth.device` for the first port. 17: the same driver for the second, seen only in its code |
| 20 | power button | kernel "Shutdown Handler" |
| 32 | errors of memory, on-chip bus, PCIe and others, collected | none |
| 52, 53 | UART pairs 1 and 2 | `serial.device` while open |
| 56, 57 | PCIe 1 and 2 INTA | graphics driver, PCI cards |
| 60, 61 | USB 1 and 2 | `ehci.usbhcd` |
| 64 | SD card controller | none, polled |
| 84, 85 | SATA 1 and 2 | `p5020sata.device` |
| 112 | Ethernet (Frame Manager) | `p50x0_eth.device` |

Two devices share virtual IRQ 19: the PHY of the first Ethernet port and any card with INTD on controller 1. The Ethernet server for the PHY always reports the interrupt as its own. By the autodoc the chain would end there, and the card's server would starve. Exec 53.89 ignores the return value and calls all servers, so the error has no effect in this version ([Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md)).

All sources have [the same priority](../01_hardware/x5000/interrupts_and_timers.md#priorities-all-sources-are-equal) at the controller. `ln_Pri` of the `struct Interrupt` orders only the servers **within one chain**.

---

## Rules for a Server

[Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md) has the prototype, the rules and an example. Four points follow from the hardware of this machine:

- **Clear the cause, then read back.** The line is a level, and the write must have reached the device before the kernel unmasks the source.
- **Expect calls for nothing.** PCI lines are shared, and all servers of a chain are called.
- **Be short.** Nothing interrupts a server, since external interrupts stay off until the last one has returned. All devices, the timer and the scheduler wait for it.
- **Do not trust the context pointer.** It was valid on virtual IRQ 56, with `Traptype` 0x500, and NULL on virtual IRQ 5, which no exception stands behind.

On an idle Workbench there is little to do. In one second, on the emulated machine, servers were called this often:

| Virtual IRQ | Calls | Remark |
|---|---|---|
| 5 | 71 | vertical blank; 39 to 71 in different runs |
| 56 | 44 | graphics card |
| 3, 20, 60, 61, 84, 85, 112 | 0 | idle devices; 3 has no device |

### Disable()

`Disable()` stops the exception for the whole machine, including the decrementer: no interrupt, no task switch, no timer. The autodoc warns about holding it for more than about 250 microseconds. The time base keeps counting, so the time of day is not lost. For data shared by tasks use a mutex or a semaphore; `Disable()` is only for data that a server also touches.

---

## Decrementer: One Register for Everybody

The decrementer is a register of the processor core. It counts down with the clock of the [time base](../01_hardware/x5000/interrupts_and_timers.md#time-base), 25 MHz on the X5000/20, and raises an exception when it reaches zero. AmigaOS uses it in "one shot" mode. The kernel's exception code works like this:[^decrementer]

1. Load the decrementer with 0x7FFF0000, about 86 seconds, so that it cannot expire again soon.
2. Clear the decrementer and watchdog status.
3. If no hook is installed: request a reschedule and load the quantum.
4. If a hook is installed: call it. **Its return value is the new decrementer value.**

Step 2 is one write of 0xC8000000 to the timer status register (TSR, SPR 336): the bits "watchdog enabled next", "watchdog interrupt" and "decrementer interrupt", each cleared by writing a 1.

That hook belongs to `timer.device`. It replies to the requests that are due, decides whether the quantum is over, and returns the time to the next event, whichever is first. A new request that is earlier than all others forces an early decrementer exception ([timer.device](../09_devices/timer_device.md#how-it-works)). That is why a request for 100 microseconds can be served on a system with a time slice of 50 ms, and why there is no periodic tick:

<img src="assets/decrementer_deadlines.svg" width="960" alt="The decrementer falls to zero several times within a quantum of 50 ms: a new request of 100 microseconds forces an early exception, its end and the end of an older request cause the next two, the end of the quantum the last; after each the distance to the nearest event is loaded">

*How one quantum of 50 ms is cut up by timer requests. Schematic, with example moments for the requests.*

It is also why the decrementer, sampled at random moments, never held more than 736,275, although the quantum is 1,250,000.

So two different things are called a tick. A **decrementer exception** comes whenever the nearest deadline is due, at irregular distances. The **end of the quantum** is one of these deadlines, and it is the only one that asks for a reschedule. It comes every 50 ms, and it is not moved when the dispatcher switches tasks in between: two busy tasks of equal priority ran for 4 ms to 49.99 ms without interruption, which a quantum counted from the task switch would not allow. [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md#the-quantum-is-50-ms) calls this periodic deadline "the tick". With a hook installed the kernel's exception code does not keep it; the hook does. Only without a hook does the kernel load the quantum itself (step 3).[^quantumtick]

`timer.device` installs the hook when it starts: it writes the address of its handler, 0x010013F4, to a private field of `ExecBase` at offset 0x244, which the exception code reads. The device also contains another way, a small stub that it copies over the vector code. It takes that way only if the kernel has put an address into the field at offset 0x2B8. Kernel 53.89 sets this field to 0, so the X5000 uses the hook.

On the X5000 the quantum of 50 ms is computed from the frequency: `Default quantum: 0x001312D0`, `Decrementer frequency: 25 MHz`. The kernels for the Sam440 and Sam460ex use a constant instead, see [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md#the-quantum-is-50-ms).

---

## Example: Accuracy of Waits and the Vertical Blank

The program measures some timer requests, then adds a server to the vertical blank for one second. The server takes its time stamps from `ReadEClock()`.

```c
#include <devices/timer.h>
#include <exec/exec.h>
#include <exec/exectags.h>
#include <exec/interrupts.h>
#include <hardware/intbits.h>
#include <proto/exec.h>
#include <proto/timer.h>

#include <stdio.h>

struct Counter
{
    volatile uint32 calls;
    volatile uint32 first;      /* low half of the E clock */
    volatile uint32 last;
    struct TimerIFace *itimer;
};

/* Runs in an interrupt: no printf, no DOS, no waiting.
   context is NULL for this interrupt number, so it is not used. */
static uint32 server(struct ExceptionContext *context,
                     struct ExecBase *sys, APTR data)
{
    struct Counter *c = data;
    struct EClockVal now;

    (void)context;
    (void)sys;
    c->itimer->ReadEClock(&now);
    if (c->calls++ == 0)
        c->first = now.ev_lo;
    c->last = now.ev_lo;
    return 0;                   /* let the other servers run too */
}

/* Waits and returns the measured time in microseconds. */
static uint32 wait_us(struct TimerIFace *itimer, struct TimeRequest *req,
                      uint32 us)
{
    struct EClockVal a, b;
    uint32 freq = itimer->ReadEClock(&a);

    req->Request.io_Command = TR_ADDREQUEST;
    req->Time.Seconds = us / 1000000;
    req->Time.Microseconds = us % 1000000;
    IExec->DoIO((struct IORequest *)req);
    itimer->ReadEClock(&b);
    return (uint32)((uint64)(b.ev_lo - a.ev_lo) * 1000000 / freq);
}

int main(void)
{
    static struct Counter counter;
    int rc = 20;
    BOOL open = FALSE;
    struct Interrupt *irq = NULL;
    struct TimeRequest *req = NULL;
    struct MsgPort *port = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);

    if (port != NULL)
        req = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
            ASOIOR_Size,      sizeof(struct TimeRequest),
            ASOIOR_ReplyPort, port,
            TAG_DONE);
    if (req != NULL)
        open = IExec->OpenDevice("timer.device", UNIT_MICROHZ,
                                 (struct IORequest *)req, 0) == 0;
    if (open)
        counter.itimer = (struct TimerIFace *)IExec->GetInterface(
            (struct Library *)req->Request.io_Device, "main", 1, NULL);
    if (counter.itimer != NULL)
        irq = IExec->AllocSysObjectTags(ASOT_INTERRUPT,
            ASOINTR_Code, server,
            ASOINTR_Data, &counter,
            TAG_DONE);
    if (irq != NULL)
    {
        static const uint32 waits[] = { 10, 100, 1000, 10000, 100000 };
        struct EClockVal e;
        uint32 freq = counter.itimer->ReadEClock(&e);

        printf("E clock %lu Hz\n", freq);
        for (uint32 i = 0; i < 5; i++)
            printf("asked for %6lu us, got %6lu us\n", waits[i],
                   wait_us(counter.itimer, req, waits[i]));

        irq->is_Node.ln_Name = "tick example";
        irq->is_Node.ln_Pri = -60;
        if (IExec->AddIntServer(INTB_VERTB, irq))
        {
            wait_us(counter.itimer, req, 1000000);
            IExec->RemIntServer(INTB_VERTB, irq);

            uint32 n = counter.calls;
            printf("vertical blank: %lu calls", n);
            if (n > 1)
                printf(", %lu us apart", (uint32)
                       ((uint64)(counter.last - counter.first) * 1000000
                        / freq / (n - 1)));
            printf("\n");
            rc = 0;
        }
    }

    if (irq != NULL)
        IExec->FreeSysObject(ASOT_INTERRUPT, irq);
    if (counter.itimer != NULL)
        IExec->DropInterface((struct Interface *)counter.itimer);
    if (open)
        IExec->CloseDevice((struct IORequest *)req);
    if (req != NULL)
        IExec->FreeSysObject(ASOT_IOREQUEST, req);
    if (port != NULL)
        IExec->FreeSysObject(ASOT_PORT, port);
    return rc;
}
```

One of two runs in the emulator, on a loaded host:

```text
E clock 25000000 Hz
asked for     10 us, got    447 us
asked for    100 us, got    134 us
asked for   1000 us, got   1025 us
asked for  10000 us, got  10043 us
asked for 100000 us, got 139196 us
vertical blank: 58 calls, 17251 us apart
```

These are not hardware timings. No request came back early in these runs. A request can be late by any amount, on hardware too, because after the reply your task has to wait until it is scheduled. In the other run the wait for 10 ms took 57 ms.

---

## Choosing a Time Source

| Need | Use | Not |
|---|---|---|
| Wait for 1 ms or longer | `TR_ADDREQUEST`, `UNIT_MICROHZ` | a loop |
| Wait until a point in time, without drift | `UNIT_WAITECLOCK` | repeated relative waits |
| Seconds | `IDOS->Delay()`, in steps of 20 ms; or `UNIT_VBLANK`, which is [the same unit as `UNIT_MICROHZ`](../09_devices/timer_device.md) and not coarse | |
| Measure a duration | `ReadEClock()` | `UNIT_VBLANK`, system time that the user can change |
| A few microseconds in a driver or a server | `MicroDelay()` | an empty loop with a constant |
| Time stamp in inline code | `mftbu`, `mftb`, `mftbu`, repeat if the high words differ | `mftb` alone for long times |

---

## Best Practices

1. Take interrupt numbers from `MapInterrupt()`; use tables of numbers only to read logs.
2. Clear the cause in the device before the server returns, and read a register back.
3. Give the server a name in `ln_Name`; it helps everybody who reads a list of servers.
4. Do the work in a task, and let the server only signal it.
5. Use `Disable()` only for data that a server touches, and for microseconds.
6. Read the clock frequency at run time: always use the return value of `ReadEClock()` or `GCIT_TimeBaseSpeed`. It is [different on other machines](../01_hardware/x5000/interrupts_and_timers.md#time-base).
7. Remove the server before you free its data or close the device.

---

## Pitfalls

### 1. The Number from the Chip Manual

```c fragment
/* Wrong: excerpt, 28 is the number of USB 1 in the manual */
IExec->AddIntServer(28, irq);
```

28 means MPIC source 12, which the chip does not have. The call succeeds and the server never runs. Use `n + 32` for an internal source of the P5020, `MapInterrupt()` for a PCI card:

```c fragment
/* Right: excerpt, internal source 28 is virtual IRQ 60 */
IExec->AddIntServer(28 + 32, irq);
```

### 2. Leaving the Cause in the Device

```c fragment
/* Wrong: excerpt, the device still asserts its line on return */
static uint32 server(struct ExceptionContext *ctx, struct ExecBase *sys, APTR data)
{
    struct Unit *u = data;
    IExec->Signal(u->task, u->mask);    /* the task shall clear the status */
    return 1;
}
```

```c fragment
/* Right: excerpt; READ() and WRITE() access a register of the device */
static uint32 server(struct ExceptionContext *ctx, struct ExecBase *sys, APTR data)
{
    struct Unit *u = data;
    uint32 status = READ(u, STATUS);

    if (status == 0)
        return 0;                       /* not our device */
    WRITE(u, STATUS, status);           /* clear the cause ... */
    READ(u, STATUS);                    /* ... and wait until it has arrived */
    u->pending |= status;
    IExec->Signal(u->task, u->mask);
    return 1;
}
```

The wrong server signals a task, and lets the task clear the status register. The task never runs: the source is pending again as soon as the kernel unmasks it, and the handler loops. Clear or mask the cause in the server, and leave only the data for the task.

### 3. The E-Clock of a PAL Amiga

709,379 Hz is a fact about a PAL Amiga. Code with this constant runs 35 times too fast on the X5000. Use the return value of `ReadEClock()`.

### 4. Reading the Acknowledge Register

Reading the acknowledge register at offset 0x0400A0 takes an interrupt away from the kernel. The source stays in service until someone writes the end-of-interrupt register, and since all sources have the same priority, no further one gets through: the controller lets only a higher priority interrupt one in service.[^inservice] All other MPIC registers mentioned here can be read without harm.

### 5. Programming the Decrementer

Loading it works only in supervisor mode, and `timer.device` overwrites it at the next exception. Every timer request of the system depends on it. Use the device.

The eight timers of the interrupt controller and the fixed-interval timer of the core are [not used by the system](../01_hardware/x5000/interrupts_and_timers.md#timers-that-are-not-used). A driver should not take one of these for itself either: nothing arbitrates them.

---

## Compared with AmigaOS 3.x and Linux

| | X5000 with AmigaOS 4 | AmigaOS 3.x on a 68k Amiga | Linux on the same chip[^compirq] |
|---|---|---|---|
| Collects the interrupts | MPIC in the processor chip | Paula, the CIAs | MPIC |
| Priority of devices | all equal | six levels | all equal by default |
| Install a handler | `AddIntServer()` with a virtual IRQ | `AddIntServer()` with an `INTB_` number | `request_irq()` with a virtual number |
| Origin of the number | `MapInterrupt()`, or manual + 32 | fixed | device tree, PCI |
| Work outside the interrupt | signal a task, `Cause()` | signal a task, `Cause()` | threaded handler, work queue |
| End of a time slice | decrementer, one shot | counted in vertical blanks, four since 2.0 | decrementer |
| Precise time | time base, 25 MHz | CIA timers, 709,379 Hz (PAL) | time base |

What changes for you on the X5000:

- **If you come from 3.x:** there are no CIA timers and no Paula levels. `INTB_VERTB` still exists; it is a software chain that graphics.library calls.
- **If you come from Linux:** AmigaOS has no threaded interrupt handlers and no work queues. Use a signal to a task, or `Cause()` for a software interrupt. Interrupt affinity does not exist either, because one core does everything.

---

## What Is Not Known

- The internals of exec 54.x. From outside, 54.30 behaves the same where it was tried: the example runs, virtual IRQ 28 is accepted, and 264, 300 and the trap numbers 0x01000000 and 0x02000000 are refused.

---

## References

- SDK 54.25: `exec/interrupts.h`, `hardware/intbits.h`, `devices/timer.h`; autodocs `exec.doc` (`AddIntServer`, `Disable`, `Cause`), `timer.doc`
- Boot log and registers of the emulated X5000, exec 53.89 debug kernel
- `kernel.debug` 53.89 and `timer.device` 53.2, disassembly
- x5000-emu, `docs/x5000-peripherals.md` §2
- NXP, *QorIQ P5020 Reference Manual*, P5020RM, Rev. 5: chapters 24 (MPIC) and 25 (interrupt assignments); see [Sources](../15_references/sources.md)
- Freescale, *e5500 Core Reference Manual*, Rev. 4: timer registers, exceptions

## See Also

- [Interrupts and Timers of the X5000](../01_hardware/x5000/interrupts_and_timers.md): the controller, the table of numbers, the counters
- [Programming the AmigaOne X5000](machine_x5000.md): the drivers of the devices in the processor chip
- [PCI Access on the X5000](x5000_pci_access.md): the interrupt of a card and its addresses
- [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md): rules for servers, soft interrupts, traps
- [PCI Drivers](pci_drivers.md): a driver that installs a server, step by step
- [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md): quantum and task switch
- [Address Map](../01_hardware/x5000/address_map.md): register offsets of the MPIC
- [Exceptions and Privilege](../17_powerpc/exceptions_and_privilege.md#the-vectors-of-the-x5000): how the kernel chooses the offsets 0x500, 0x900 and 0x1000
- [What AmigaOS 4 Expects of the Hardware](../02_boot/what_the_system_needs.md): which of these registers must answer for the system to start
- [timer.device](../09_devices/timer_device.md): units, requests, `ReadEClock()`

[^handler]: External interrupt handler in the disassembly of `kernel.debug` 53.89, 0x01009980 to 0x01009AA0, with helper functions at 0x0101B23C (end of interrupt) and 0x0101B2C0 (acknowledge, comparison with the spurious value). The value 0xFFFF is stored and written to the register in the set-up function at 0x0101A2E0. These are link addresses; for the address in a running system see [Relocation](../02_boot/kicklayout_and_loader.md#relocation). Effects of the registers: P5020 manual, sections 24.3.6 and 24.3.7; advice on the spurious vector: 24.4.1.2.4; that the additional write does no harm is our conclusion.
[^inservice]: P5020 manual, section 24.4.1.2.1.
[^accept]: Range check in `kernel.debug` 53.89, 0x0100B4AC to 0x0100B4B4; 28, 300 and the trap numbers were tried in the running system. Legacy numbers and traps: `exec.doc/AddIntServer`, `exec/interrupts.h`.
[^devices]: Sources from the P5020 manual, tables 25-1 to 25-3, and table 4 of the board manual (*Cyrus Plus Motherboard Technical Reference Manual*, 1.1.1); servers from the running system. No driver uses the number of the SD card controller. The behavior of the Ethernet server was read in `p50x0_eth.device` 52.6.
[^decrementer]: `kernel.debug` 53.89, 0x01003B40 to 0x01003BB0. The hook is installed in `timer.device` 53.2, 0x01000FCC to 0x01000FD4; the other field is cleared in the kernel at 0x0103B764 and 0x0103C5D4. The samples of the decrementer were taken on the emulated X5000.
[^quantumtick]: The exception code is the one cited for the list above; the status write is at 0x01003B74. The run lengths were measured on the emulated X5000 and are described in [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md#the-quantum-is-50-ms). That the hook keeps the deadline is our conclusion from both: the code of `timer.device` that decides it was not followed instruction by instruction.
[^compirq]: 3.x: [Hardware Reference Manual](http://amigadev.elowar.com/read/ADCD_2.1/Hardware_Manual_guide/node0160.html) for the levels, its [appendix F](http://amigadev.elowar.com/read/ADCD_2.1/Hardware_Manual_guide/node014D.html) for the clock of the CIAs, [Exec Interrupts](https://wiki.amigaos.net/wiki/Exec_Interrupts), and the [ROM Kernel Reference Manual: Libraries](https://archive.org/stream/1990-beats-steve-amiga-rom-kernel-ref-3rd/1990-beats-steve-amiga-rom-kernel-ref-3rd_djvu.txt), "Task Switching", for the time slice. Linux: [`mpic.c`](https://github.com/torvalds/linux/blob/master/arch/powerpc/sysdev/mpic.c), [`time.c`](https://github.com/torvalds/linux/blob/master/arch/powerpc/kernel/time.c), [`manage.c`](https://github.com/torvalds/linux/blob/master/kernel/irq/manage.c), [`workqueue.rst`](https://github.com/torvalds/linux/blob/master/Documentation/core-api/workqueue.rst), [`p5020si-post.dtsi`](https://github.com/torvalds/linux/blob/master/arch/powerpc/boot/dts/fsl/p5020si-post.dtsi).
