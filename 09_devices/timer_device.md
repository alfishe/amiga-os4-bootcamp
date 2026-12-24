[← Home](../README.md) · [Devices](README.md)

# timer.device — Units, ITimer, E-Clock, Real Resolution

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE; timer.device 53.2 with exec 53.89, measured on the emulated X5000. Units and E-clock were also checked with 53.4 (FE Update 2) on the emulated X5000, Pegasos II and Sam460ex, and with 53.2 on an emulated Classic Amiga

## Overview

The documentation gives timer.device two units for delays: `UNIT_MICROHZ`, fine but costly, and `UNIT_VBLANK`, cheap but with a resolution of 1/50 or 1/60 s. On AmigaOS 4.1 this choice does not exist. Both numbers open **the same unit**: `io_Unit` contains the same pointer, and a request for 1 ms on `UNIT_VBLANK` came back after 1 ms and not after 20 ms. That is so on all four machines that were tested, even on a Classic Amiga, which still has the CIA timers and the vertical blank `[Live]`.

The reason is that the device no longer uses the clocks behind them. On AmigaOS 3.x the units stood for real hardware, the CIA timers and the vertical blank. A PowerPC has two registers instead: the **time base**, a 64-bit counter that only goes up, and the **decrementer**, a 32-bit counter that raises an exception when it passes zero. timer.device 53.2 owns the decrementer and builds everything on this one pair: all units, the system time and even exec's task switching interval `[RE]`.

Two consequences for programs:

- The resolution is much better than the waiting. A request is timed to one tick, 40 ns on the X5000, but your task runs only when the scheduler lets it.
- Classic E-clock numbers are wrong. `ReadEClock()` returned 25,000,000 Hz on the X5000 and not 709,379 `[Live]`; other machines give [other values](#the-e-clock). Always use the returned frequency.

The device interface is otherwise that of AmigaOS 3.x, so old code works after a change of structure names. The rules for requests in general are in [The Device Model](device_model.md).

---

## Units

| Unit | Number | The request contains | Ends when | Notes for 53.2 |
|---|---|---|---|---|
| `UNIT_MICROHZ` | 0 | `TimeVal`, a duration | duration is over | |
| `UNIT_VBLANK` | 1 | `TimeVal`, a duration | duration is over | identical to unit 0 `[Live]` |
| `UNIT_ECLOCK` | 2 | `EClockVal`, a duration in ticks | duration is over | |
| `UNIT_WAITUNTIL` | 3 | `TimeVal`, a point in *system time* | system time ≥ value | follows changes of the clock |
| `UNIT_WAITECLOCK` | 4 | `EClockVal`, a point in E-clock time | E-clock ≥ value | not affected by the clock |
| `UNIT_ENTROPY` | 5 | an `IOStdReq` with a buffer | bytes are collected | V51.10+ `[AutoDoc]`, no timing |

Every other unit number makes `OpenDevice()` fail with −1 (`IOERR_OPENFAIL`) `[RE]`.

The autodoc still says that `UNIT_VBLANK` "only has a resolution of that of the vertical blank interrupt" and that `UNIT_WAITUNTIL` shares it. For 53.2 and 53.4 that is not true. Continue to use `UNIT_VBLANK` for long waits anyway: it states the intention, and another version may treat it differently.

### Which one to use

| Task | Use |
|---|---|
| Time limit for some operation, "try again in 100 ms" | `UNIT_MICROHZ` or `UNIT_VBLANK`, `SendIO()` and `Wait()` |
| A periodic job without drift | `UNIT_WAITECLOCK`, with due times from a plan |
| An alarm at 18:00 | `UNIT_WAITUNTIL`: it moves with the user's clock |
| Just sleep in a DOS program | `IDOS->Delay()`, in steps of 1/50 s |
| Measure a duration | `ITimer->ReadEClock()` |
| Time stamps for a log | `ITimer->GetSysTime()`; `GetUpTime()` if they must never jump |
| Some microseconds between two register accesses in a driver | `ITimer->MicroDelay()`, V51.17+ `[AutoDoc]` |

---

## How It Works

```mermaid
flowchart TD
    P["Program: SendIO(TR_ADDREQUEST)"] --> B["BeginIO: sort into a list, interrupts off"]
    B --> I["Interval list<br/>units 0, 1, 2, 4"]
    B --> W["Wait-until list<br/>unit 3"]
    Q["Quantum of exec<br/>50 ms on the X5000"] --> D
    I --> D["Decrementer = earliest of the three"]
    W --> D
    D --> X["Decrementer exception"]
    X --> R["ReplyMsg() for all requests that are due"]
    X --> S["Quantum over: ask exec for a task switch"]
    R --> D
    S --> D
```

All of this is `[RE]` from timer.device 53.2:

1. **Start.** The kernel has a simple decrementer handler of its own. When timer.device is initialized, it installs a handler of its own: it writes the address to a private field of `ExecBase`, and the exception code of the kernel calls it and loads the returned value into the decrementer `[RE]` (timer.device 53.2, kernel 53.89 for the X5000). The device also contains a stub that it can copy over the vector code instead; that kernel does not ask for it. Details: [Interrupts and Timers](../01_hardware/interrupts_and_timers.md#decrementer-one-register-for-everybody). The system time is set from the battery-backed clock.
2. **Request.** `BeginIO` runs in the caller's context. It converts the time to ticks of the time base, inserts the request in a sorted list within `Disable()`, and if the new request is the earliest one, forces an early decrementer exception.
3. **Exception.** The handler reads the time base, replies to every request whose time has come, and checks whether the quantum of the running task is over. Then it loads the decrementer with the distance to the next event. There is no periodic tick. With nothing to do the next exception comes at the end of the quantum: 50 ms on the X5000, 29 ms on the emulated Sam460ex, see [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md).
4. **Reply.** `ReplyMsg()` is called directly in the exception. There is no timer task in between that could be delayed.

`UNIT_WAITUNTIL` needs its own list because `TR_SETSYSTIME` moves the system time against the time base. The other list is in time base units and does not care.

This also explains the cost: a request costs an insertion and one exception, whatever its unit. The insertion is linear in the number of requests that wait. Hundreds of timers in a program are better managed by the program with one request for the earliest `[Inferred]`.

### The E-clock

On the 68k the E-clock was a bus clock of about 0.7 MHz. Now it is the time base itself, 64 bits wide. Its frequency differs by a factor of more than 40 between the machines that were tested `[Live, emulated]`:

| Machine | timer.device | `ReadEClock()` returns | `ev_lo` overflows after |
|---|---|---|---|
| X5000 | 53.2, 53.4 | 25,000,000 Hz | 172 s |
| Pegasos II (G4) | 53.4 | 33,333,333 Hz | 129 s |
| Classic, CyberStormPPC | 53.2 | 16,993,760 to 66,314,020 Hz, see below | 65 to 253 s |
| Sam460ex | 53.4 | 1,150,000,011 Hz | 3.7 s |

On a Classic system the kernel measures the frequency at boot, see [Cold Start](../02_boot/kernel_coldstart.md). In the emulator each start gave another value; 16,993,760, 44,094,580 and 66,314,020 Hz were seen `[Live, emulated]`. They say nothing about a real card. On the Sam460ex the time base runs at the processor clock. The frequencies come from the emulated boards; a real board can differ, also between two of the same type, so ask the device.

The code contains a compatibility switch: if a resident module named `timer_dev_legacyeclock` exists, the frequency is reported as 715,909 or 709,379 Hz and the values are converted `[RE]`. It is absent in all four systems `[Live]`. Whether a published module of this name exists was not investigated.

---

## What Was Measured

All numbers are from the emulated X5000, a system with a running desktop, and a program at priority 0. They show the behavior of the software on top of the emulator's own delays, and **not the latency of an X5000** `[Live, emulated]`. 40 requests each with `DoIO()`:

| Requested | `UNIT_MICROHZ` min / average / max | `UNIT_VBLANK` min / average / max |
|---|---|---|
| 0 µs | 15 / 27 / 281 µs | 20 / 26 / 33 µs |
| 10 µs | 18 / 34 / 261 µs | 22 / 29 / 43 µs |
| 100 µs | 116 / 171 / 1723 µs | 122 / 130 / 153 µs |
| 1000 µs | 1020 / 1408 / 6885 µs | 1027 / 3390 / 26,600 µs |
| 5000 µs | 5029 / 7085 / 28,252 µs | 5028 / 5814 / 15,026 µs |
| 20,000 µs | 20.0 / 22.3 / 40.8 ms | 20.0 / 23.0 / 54.6 ms |

What can be read from it:

- **Never early.** In no case did a request return before its time.
- **The minimum is about 15 to 30 µs above the request.** That is the path through `DoIO()`, the exception and the task switch in the emulator.
- **There is no upper limit.** The maximum contains other tasks and, here, the host. A timer request is a lower bound and nothing else.

| Operation | Result |
|---|---|
| `ReadEClock()` | 173 ns |
| `GetSysTime()` | 247 ns |
| `MicroDelay(10)` | 10.96 µs |
| `IDOS->Delay(1)`, `Delay(5)` | 20.2 ms, 101.3 ms |

---

## ITimer

The device has a `main` interface with functions that need no request and no signal `[SDK]` `interfaces/timer.h`:

| Method | Effect |
|---|---|
| `ReadEClock(&ev)` | 64-bit tick count; returns the frequency |
| `GetSysTime(&tv)` | seconds and microseconds since 1 January 1978 |
| `GetUpTime(&tv)` | time since the start, cannot be set. V50+ |
| `AddTime(&dest, &src)`, `SubTime(&dest, &src)` | `dest += src`, `dest -= src`, normalized |
| `CmpTime(&a, &b)` | **−1 if `a` is later**, 0 if equal, +1 if `a` is earlier: the reverse of `strcmp()` |
| `MicroDelay(us)` | busy loop on the time base. V51.17+ |

`ReadEClock()`, `GetSysTime()`, `GetUpTime()` and `MicroDelay()` may be called from interrupts `[AutoDoc]`.

To get the interface, open any unit once and pass `io_Device` to `GetInterface()`, as in the example. Keep the request open as long as the interface is in use.

**`GetSysTime()` is not unique.** The autodoc promises that system time is "monotonically increasing, and guaranteed to be unique" `[AutoDoc]` `timer.doc/TR_GETSYSTIME`. In 53.2 two calls in succession returned the same value in 15,796 of 20,000 cases `[Live]`: the call is faster than a microsecond, and nothing adds a difference. Do not use the system time as a unique ID.

---

## Complete Example: A Beat Without Drift

Twenty beats of 50 ms. The due time comes from the plan (`due += period`) and not from the current time, so a late wake-up does not move the following beats. Ctrl-C ends the program at any time. Run on the emulated X5000 `[Live]`; `IExec` comes from the startup code, `ITimer` is obtained by hand.

```c
#include <stdio.h>

#include <devices/timer.h>
#include <dos/dos.h>
#include <exec/exec.h>
#include <exec/exectags.h>
#include <interfaces/timer.h>
#include <proto/exec.h>

#define BEATS 20

static uint64 read_clock(struct TimerIFace *ITimer, uint32 *freq)
{
    struct EClockVal e;
    uint32 f = ITimer->ReadEClock(&e);

    if (freq != NULL)
        *freq = f;
    return ((uint64)e.ev_hi << 32) | e.ev_lo;
}

int main(void)
{
    struct TimerIFace *ITimer = NULL;
    struct TimeRequest *tr = NULL;
    struct MsgPort *port;
    BOOL open = FALSE;
    int rc = 20;

    port = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);
    tr = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
        ASOIOR_Size, sizeof(struct TimeRequest),
        ASOIOR_ReplyPort, port, TAG_DONE);
    if (port == NULL || tr == NULL)
        goto out;

    if (IExec->OpenDevice("timer.device", UNIT_WAITECLOCK,
                          (struct IORequest *)tr, 0) != 0)
        goto out;
    open = TRUE;
    ITimer = (struct TimerIFace *)IExec->GetInterface(
        (struct Library *)tr->Request.io_Device, "main", 1, NULL);
    if (ITimer != NULL) {
        uint32 freq, late, worst = 0, got = 0, beats = 0;
        uint64 sum = 0;                 /* 32 bits: under 4 s at 1.15 GHz */
        uint64 start = read_clock(ITimer, &freq);
        uint64 period = freq / 20;                      /* 50 ms */
        uint64 due = start;

        while (beats < BEATS && !(got & SIGBREAKF_CTRL_C)) {
            due += period;              /* from the plan, not from "now" */
            tr->Request.io_Command = TR_ADDREQUEST;
            /* TimeVal and EClockVal share the space behind the request. */
            ((struct EClockVal *)&tr->Time)->ev_hi = (uint32)(due >> 32);
            ((struct EClockVal *)&tr->Time)->ev_lo = (uint32)due;
            IExec->SendIO((struct IORequest *)tr);

            got = IExec->Wait(1UL << port->mp_SigBit | SIGBREAKF_CTRL_C);
            if (!IExec->CheckIO((struct IORequest *)tr))
                IExec->AbortIO((struct IORequest *)tr);
            IExec->WaitIO((struct IORequest *)tr);      /* always */

            if (!(got & SIGBREAKF_CTRL_C)) {
                late = (uint32)(read_clock(ITimer, NULL) - due);
                sum += late;
                if (late > worst)
                    worst = late;
                beats++;
            }
        }
        if (beats > 0)
            printf("E-clock %lu Hz, %lu beats in %lu ms, late: "
                   "average %lu us, worst %lu us\n",
                   (unsigned long)freq, (unsigned long)beats,
                   (unsigned long)((read_clock(ITimer, NULL) - start)
                                   * 1000 / freq),
                   (unsigned long)(sum * 1000000 / freq / beats),
                   (unsigned long)((uint64)worst * 1000000 / freq));
        rc = 0;
    }

out:
    IExec->DropInterface((struct Interface *)ITimer);
    if (open)
        IExec->CloseDevice((struct IORequest *)tr);
    IExec->FreeSysObject(ASOT_IOREQUEST, tr);
    IExec->FreeSysObject(ASOT_PORT, port);
    return rc;
}
```

Two runs on the X5000. The other three systems gave 1000 to 1080 ms for the 20 beats `[Live, emulated]`.

```text
E-clock 25000000 Hz, 20 beats in 1000 ms, late: average 12276 us, worst 71885 us
E-clock 25000000 Hz, 20 beats in 1010 ms, late: average 9514 us, worst 38303 us
```

Single beats were very late on the busy emulator, once by more than a whole period. The total is right all the same: 1000 and 1010 ms for a plan of 1000. With relative requests of 50 ms, a delay of 10 ms would be added at every beat, and the last beat would come after 20 × 60 = 1200 ms `[Inferred: calculated]`.

<img src="assets/timer_absolute_and_relative.svg" width="960" alt="Two time lines of twenty beats, each wake-up 10 ms late: with due times from the plan the last beat comes at 1010 ms, with relative requests it falls behind by 50 ms every five beats and comes at 1200 ms">

*Calculated for a constant delay of 10 ms, about the average of the runs above; not a measurement.*

If a due time has already passed when the request is sent, it returns at once, so the program catches up. If missed beats should be skipped instead, advance `due` until it lies in the future.

---

## A Time Limit for Another Operation

`Wait()` has no time limit; a timer request provides it:

```c fragment
/* Excerpt: tr is open on UNIT_MICROHZ with reply port tport, port is
   the port on which an answer is expected */
tr->Request.io_Command = TR_ADDREQUEST;
tr->Time.Seconds = 2;
tr->Time.Microseconds = 0;
IExec->SendIO((struct IORequest *)tr);

uint32 got = IExec->Wait(1UL << port->mp_SigBit | 1UL << tport->mp_SigBit);
struct Message *answer = IExec->GetMsg(port);

if (!IExec->CheckIO((struct IORequest *)tr))
    IExec->AbortIO((struct IORequest *)tr);
IExec->WaitIO((struct IORequest *)tr);
if (answer == NULL)
    puts("no answer within 2 s");
```

The order in the second half is always the same: `CheckIO()`, `AbortIO()`, `WaitIO()`. After the abort of a waiting request `io_Error` is −2 (`IOERR_ABORTED`), and `WaitIO()` returns the same value `[Live]`. If the other side can still answer later, its message is still owned by it: see [Messages and Signals](../03_exec/messages_and_signals.md#ownership).

---

## Commands

| Command | Value | Behavior in 53.2 |
|---|---|---|
| `TR_ADDREQUEST` | 9 | always asynchronous: `IOF_QUICK` is accepted and cleared `[Live]`; `Time` reads 0 afterwards |
| `TR_GETSYSTIME` | 10 | with `IOF_QUICK` finished at once `[Live]`; `ITimer->GetSysTime()` is simpler |
| `TR_SETSYSTIME` | 11 | sets the clock of the running system for everybody |
| `TR_READENTROPY` | 12 | `UNIT_ENTROPY` only, needs a `struct IOStdReq` |
| `NSCMD_DEVICEQUERY` | 0x4000 | supported |

The entropy unit collects low bits of the differences between timer events. The autodoc warns that one byte can take several milliseconds and that the randomness should not be overestimated `[AutoDoc]` `timer.doc/TD_READENTROPY` (the entry has this name; the constant in the header is `TR_READENTROPY`). Use it as a seed for a generator, a few bytes at a time.

---

## Pitfalls

### 1. A Request That Is Used Twice

```c fragment
/* Wrong: tr is still in the list of the device */
IExec->SendIO((struct IORequest *)tr);
/* ... something else happened first ... */
tr->Time.Seconds = 1;
IExec->SendIO((struct IORequest *)tr);
```

The second call links a node that is already linked and destroys the timer list of the whole system. One request carries one time. For several timers copy the opened request with `ASOIOR_Duplicate`, and finish the old use with `AbortIO()` and `WaitIO()` before a new one.

### 2. Ending the Program With a Request Pending

`CloseDevice()` does not remove it. When the time comes, the exception handler writes into memory that has been freed. In a crash log the fault then appears in an innocent task `[Inferred]`.

### 3. Classic Constants

```c fragment
/* Wrong: the frequency of a PAL Amiga */
ms = ticks / 709;
/* Right */
ms = (uint32)(ticks * 1000 / freq);     /* freq from ReadEClock() */
```

The lower word `ev_lo` alone overflows after 172 s at 25 MHz and after less than 4 s on a Sam460ex; on a 3.x machine it took more than 1.5 hours. Calculate with all 64 bits.

### 4. Measuring With the System Time

The user, or a time synchronization program, can set the clock between start and end. The difference may be negative, and as an unsigned value enormous. Use `ReadEClock()` or `GetUpTime()`.

### 5. Microseconds Not Normalized

`Microseconds` must be below 1,000,000 `[AutoDoc]`. For 1.5 s write 1 and 500,000. `AddTime()` normalizes its result.

### 6. `MicroDelay()` in a Task

It keeps the processor busy, and an interrupt or a task switch makes it longer. Above some 100 µs use a request. In an interrupt handler it delays all other interrupts for its duration.

### 7. `struct timeval`

The names of 3.x, `struct timeval` with `tv_secs`, collided with POSIX. The new names are `struct TimeVal` with `Seconds` and `struct TimeRequest` with `Request` and `Time`. The layout is the same. `__USE_OLD_TIMEVAL__` brings the old names back for old sources `[SDK]` `devices/timer.h`.

---

## What Programmers From Other Systems Get Wrong

- **POSIX:** the epoch is 1 January 1978 and not 1970. `nanosleep()` corresponds to unit 0 and `CLOCK_MONOTONIC` to `ReadEClock()` or `GetUpTime()`.
- **POSIX:** there is no periodic timer that rearms itself. Each beat is a new request.
- **Linux drivers:** there is no callback timer. The closest thing is a request whose reply port is of type `PA_SOFTINT` ([Messages and Signals](../03_exec/messages_and_signals.md#message-ports)).
- **3.x:** an interrupt server on the vertical blank is no clock any more, see [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md#the-vertical-blank).

---

## Unknown or Not Tested

- Latency on real hardware.
- Whether `UNIT_VBLANK` is a unit of its own in versions after 53.4.
- `TR_READENTROPY` was read in the code and not run.

## References

- SDK 54.25: `devices/timer.h`, `interfaces/timer.h`, `exec/errors.h`
- SDK 54.25 autodocs: `timer.doc` (`--background--`, `TR_ADDREQUEST`, `TD_READENTROPY`, `ReadEClock`, `GetSysTime`, `GetUpTime`, `MicroDelay`)
- timer.device 53.2, disassembly
- x5000-emu, `docs/x5000-peripherals.md` (time base)

## See Also

- [The Device Model](device_model.md)
- [Messages and Signals](../03_exec/messages_and_signals.md)
- [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md)
- [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md)
