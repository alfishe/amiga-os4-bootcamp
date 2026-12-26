[← Home](../README.md) · [Devices](README.md)

# timer.device — Units, ITimer, E-Clock, Real Resolution

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; the inner workings are those of timer.device 53.2 (FE Update 1). Units and E-clock are the same in 53.4 (FE Update 2)

## Overview

`timer.device` is the clock of AmigaOS. A program uses it to wait for a time without keeping the processor busy, to put a time limit on another operation, to do something at regular intervals, to measure how long something took, and to read the date. It is a *device* in the sense of exec: a module that takes requests in the form of messages and answers each one when it is done. For a timer, "done" means that the time has come.

There are two ways in. To **wait**, you send a request to one of six *units*; a unit says how the time is given, for example as a duration or as a point in time. To **read a clock**, you call functions of an interface named `ITimer`, which need no request.

On AmigaOS 3.x the units stood for real hardware, the timers in the CIA chips and the vertical blank of the display. A PowerPC has two registers instead: the **time base**, a 64-bit counter that only goes up, and the **decrementer**, a 32-bit counter that raises an exception when it passes zero. timer.device owns the decrementer and builds everything on this pair: all units, the system time and even the interval at which exec switches tasks.[^code]

Two things follow that surprise people who know the old system. `UNIT_VBLANK` and `UNIT_MICROHZ`, once a cheap coarse timer and an expensive fine one, are now the same unit under two numbers, even on a Classic Amiga that still has its CIA timers.[^units] And the *E-clock*, the tick counter for measurements, no longer runs at the 709,379 Hz of a PAL Amiga: it has 25,000,000 Hz on the X5000 and [something else](#the-e-clock) on the next machine. Always use the frequency that `ReadEClock()` returns.

A request is timed to one tick, 40 ns on the X5000/20. Your task wakes up later than that, because it runs only when the scheduler lets it. A timer request is therefore a promise "not before", never "exactly at".

You should know how a request is sent and collected; [The Device Model](device_model.md) explains it. Signals and `Wait()` are covered in [Messages and Signals](../03_exec/messages_and_signals.md).

---

## Basic Use

Two excerpts show the two ways in. The first one waits for a tenth of a second:

```c fragment
/* tr is a struct TimeRequest, opened with
   IExec->OpenDevice("timer.device", UNIT_MICROHZ, (struct IORequest *)tr, 0) */
tr->Request.io_Command = TR_ADDREQUEST;
tr->Time.Seconds       = 0;
tr->Time.Microseconds  = 100000;           /* must stay below 1,000,000 */
IExec->DoIO((struct IORequest *)tr);       /* sleeps until the time is over */
```

The second one measures a duration. `ITimer` is obtained from the opened device with `GetInterface()`:

```c fragment
struct EClockVal a, b;
uint32 freq = ITimer->ReadEClock(&a);      /* returns ticks per second */
work();
ITimer->ReadEClock(&b);

uint64 ticks = (((uint64)b.ev_hi << 32) | b.ev_lo)
             - (((uint64)a.ev_hi << 32) | a.ev_lo);
uint32 us = (uint32)(ticks * 1000000 / freq);
```

`DoIO()` waits for the timer alone. To wait for the timer *or* something else, send the request with `SendIO()` and call `Wait()`; [A Time Limit for Another Operation](#a-time-limit-for-another-operation) and the [complete example](#complete-example-a-beat-without-drift) do this.

---

## The Six Units

Three units take a duration, two take a point in time, and one has nothing to do with time:[^autodoc]

| Unit | Number | The request contains | Ends when | Notes for 53.2 |
|---|---|---|---|---|
| `UNIT_MICROHZ` | 0 | `TimeVal`, a duration | duration is over | |
| `UNIT_VBLANK` | 1 | `TimeVal`, a duration | duration is over | identical to unit 0 |
| `UNIT_ECLOCK` | 2 | `EClockVal`, a duration in ticks | duration is over | |
| `UNIT_WAITUNTIL` | 3 | `TimeVal`, a point in *system time* | system time ≥ value | follows changes of the clock |
| `UNIT_WAITECLOCK` | 4 | `EClockVal`, a point in E-clock time | E-clock ≥ value | not affected by the clock |
| `UNIT_ENTROPY` | 5 | an `IOStdReq` with a buffer | bytes are collected | V51.10+, no timing |

Every other unit number makes `OpenDevice()` fail with −1 (`IOERR_OPENFAIL`).

The autodoc still says that `UNIT_VBLANK` "only has a resolution of that of the vertical blank interrupt" and that `UNIT_WAITUNTIL` shares it. For 53.2 and 53.4 that is not true. Use `UNIT_VBLANK` for long waits all the same: it states the intention, and another version may treat it differently.

---

## Choosing: Unit, Function or DOS Call

Start from the task. Often the answer is not a request at all:

| Task | Use |
|---|---|
| Time limit for some operation, "try again in 100 ms" | `UNIT_MICROHZ` or `UNIT_VBLANK`, `SendIO()` and `Wait()` |
| A periodic job without drift | `UNIT_WAITECLOCK`, with due times from a plan |
| An alarm at 18:00 | `UNIT_WAITUNTIL`: it moves with the user's clock |
| Just sleep in a DOS program | `IDOS->Delay()`, in steps of 1/50 s |
| Measure a duration | `ITimer->ReadEClock()` |
| Time stamps for a log | `ITimer->GetSysTime()`; `GetUpTime()` if they must never jump |
| Some microseconds between two register accesses in a driver | `ITimer->MicroDelay()`, V51.17+ |
| A seed for a random number generator | `UNIT_ENTROPY`, a few bytes at a time |

Do not use a timer request:

- **to poll.** If the thing you wait for can send a signal or a message, wait for that, and use the timer only as the limit;
- **as the clock of a picture that has sound.** While sound plays, the sound card is the master clock: it will not agree with the time base ([Sound](ahi_audio.md#complete-example-a-gapless-stream) shows by how much), so derive the time from the frames that were played, as [Playback Position](sound_for_games.md#playback-position) shows. Silent video and the logic of a game have no such master and use `ReadEClock()` and `UNIT_WAITECLOCK`, as in [A Beat Without Drift](#complete-example-a-beat-without-drift);
- **where a late answer is an error.** No upper limit is guaranteed, see [Latency](#latency-how-late-a-request-comes-back).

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

1. **Start.** The kernel has a simple decrementer handler of its own, which timer.device replaces when it is initialized. It writes the address of its handler to a private field of `ExecBase`; the exception code of the kernel calls it and loads the returned value into the decrementer. The device also contains a stub that it can copy over the vector code instead, but the kernel of the X5000 does not ask for it. Details are in [Interrupts and Timing on the X5000](../14_driver_development/x5000_interrupts_and_timing.md#decrementer-one-register-for-everybody). The system time is set from the battery-backed clock.
2. **Request.** `BeginIO` runs in the caller's context. It converts the time to ticks of the time base, inserts the request in a sorted list within `Disable()`, and if the new request is the earliest one, forces an early decrementer exception.
3. **Exception.** The handler reads the time base, replies to every request whose time has come, and checks whether the quantum of the running task is over. Then it loads the decrementer with the distance to the next event.
4. **Reply.** `ReplyMsg()` is called directly in the exception. No timer task stands in between that could be delayed.

Because the decrementer is always loaded with the next event, there is no periodic tick. With no request waiting, the next exception comes at the end of the quantum: 50 ms on the X5000, 29 ms on the emulated Sam460ex, see [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md).[^code]

`UNIT_WAITUNTIL` needs a list of its own because `TR_SETSYSTIME` moves the system time against the time base. The other list is in time base units and does not care.

The mechanism also tells you what a request costs: one insertion and one exception, whatever its unit. The insertion is linear in the number of requests that wait. A program with hundreds of timers should therefore keep its own list and send one request for the earliest; that is our conclusion from the code, not a measurement.

### The E-Clock

On the 68k the E-clock was a bus clock of about 0.7 MHz. Now it is the time base itself, 64 bits wide, and its frequency is a property of the board. Between four emulated machines it differs by a factor of more than 40:[^eclock]

| Machine | timer.device | `ReadEClock()` returns | `ev_lo` overflows after |
|---|---|---|---|
| X5000/20 | 53.2, 53.4 | 25,000,000 Hz | 172 s |
| Pegasos II (G4) | 53.4 | 33,333,333 Hz | 129 s |
| Classic, CyberStormPPC | 53.2 | 16,993,760 to 66,314,020 Hz, see below | 65 to 253 s |
| Sam460ex | 53.4 | 1,150,000,011 Hz | 3.7 s |

On the Sam460ex the time base runs at the processor clock, and the lower word overflows in less than 4 seconds. On a Classic system the kernel measures the frequency at boot ([Cold Start](../02_boot/kernel_coldstart.md)), and in the emulator each start gave another value: 16,993,760, 44,094,580 and 66,314,020 Hz. These say nothing about a real card. A real board can differ from all numbers of the table, also from a second one of the same type, so ask the device.

There is a switch for old programs. If a resident module named `timer_dev_legacyeclock` exists, the device reports 715,909 or 709,379 Hz and converts the values. None of the four systems had it, and we do not know whether such a module was ever published.

---

## Latency: How Late a Request Comes Back

A timer request never ends early, and there is no limit for how late it ends. The table shows 40 requests per row, sent with `DoIO()` by a program at priority 0 on a running desktop. The numbers come from an emulated X5000: they show how the software behaves on top of the emulator's own delays, and **not the latency of an X5000**, which we have not measured.[^delays]

| Requested | `UNIT_MICROHZ` min / average / max | `UNIT_VBLANK` min / average / max |
|---|---|---|
| 0 µs | 15 / 27 / 281 µs | 20 / 26 / 33 µs |
| 10 µs | 18 / 34 / 261 µs | 22 / 29 / 43 µs |
| 100 µs | 116 / 171 / 1723 µs | 122 / 130 / 153 µs |
| 1000 µs | 1020 / 1408 / 6885 µs | 1027 / 3390 / 26,600 µs |
| 5000 µs | 5029 / 7085 / 28,252 µs | 5028 / 5814 / 15,026 µs |
| 20,000 µs | 20.0 / 22.3 / 40.8 ms | 20.0 / 23.0 / 54.6 ms |

No request returned before its time. The minimum lies about 15 to 30 µs above the request, which is the path through `DoIO()`, the exception and the task switch in the emulator. The maximum has no limit, because it contains the other tasks and, here, the host.

For comparison, the calls that need no request, and `Delay()`, timed in the same emulator:

| Operation | Result |
|---|---|
| `ReadEClock()` | 173 ns |
| `GetSysTime()` | 247 ns |
| `MicroDelay(10)` | 10.96 µs |
| `IDOS->Delay(1)`, `Delay(5)` | 20.2 ms, 101.3 ms |

### Pacing Frames With a Timer

A game at 60 pictures per second has 16.7 ms per frame, and the table above has no figure for real hardware: how late a request returns on an X5000 or a Sam460ex **was not measured**. What the table does show holds everywhere: a request is never early, usually a little late, and now and then very late, because other tasks run first. A frame loop should therefore:

1. take the time with `ReadEClock()` at the start of each frame and compute the game's step from the measured difference, not from an assumed 16.7 ms;
2. wait with `UNIT_WAITECLOCK` for an absolute time, the start of the next frame, so that one late wake-up does not shift all later frames;
3. never fill the rest of a frame with a busy loop: a loop that does not wait starves every task of lower priority, and above priority 1 that includes the compositor, see [What Can Stop the Screen](../06_graphics/window_to_screen.md#what-can-stop-the-screen);
4. measure its own lateness for a second at start if it must know: the difference between the requested and the real wake-up time is two `ReadEClock()` calls.

Where the picture is synchronized to the monitor, the wait for the vertical blank takes the place of the timer: [Full Screen and Frame Loop](../06_graphics/fullscreen_and_frame_loop.md).

---

## ITimer: Reading the Clock Without a Request

The device has a `main` interface with functions that need neither a request nor a signal:[^itimer]

| Method | Effect |
|---|---|
| `ReadEClock(&ev)` | 64-bit tick count; returns the frequency |
| `GetSysTime(&tv)` | seconds and microseconds since 1 January 1978 |
| `GetUpTime(&tv)` | time since the start, cannot be set. V50+ |
| `AddTime(&dest, &src)`, `SubTime(&dest, &src)` | `dest += src`, `dest -= src`, normalized |
| `CmpTime(&a, &b)` | **−1 if `a` is later**, 0 if equal, +1 if `a` is earlier: the reverse of `strcmp()` |
| `MicroDelay(us)` | busy loop on the time base. V51.17+ |

`ReadEClock()`, `GetSysTime()`, `GetUpTime()` and `MicroDelay()` may be called from interrupts. To get the interface, open any unit once and pass `io_Device` to `GetInterface()`, as in the example below. Keep the request open as long as the interface is in use.

**`GetSysTime()` is not unique.** The autodoc promises that system time is "monotonically increasing, and guaranteed to be unique". In 53.2 two calls in succession returned the same value in 15,796 of 20,000 cases: the call is faster than a microsecond, and nothing adds a difference. Do not use the system time as a unique ID.

---

## Complete Example: A Beat Without Drift

Twenty beats of 50 ms. The due time comes from the plan (`due += period`) and not from the current time, so a late wake-up does not move the following beats. Ctrl-C ends the program at any time. `IExec` comes from the startup code, `ITimer` is obtained by hand.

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

Two runs on the emulated X5000:

```text
E-clock 25000000 Hz, 20 beats in 1000 ms, late: average 12276 us, worst 71885 us
E-clock 25000000 Hz, 20 beats in 1010 ms, late: average 9514 us, worst 38303 us
```

Single beats were very late on the busy emulator, once by more than a whole period. The total is right all the same: 1000 and 1010 ms for a plan of 1000. With relative requests of 50 ms, a delay of 10 ms would be added at every beat, and the last beat would come after 20 × 60 = 1200 ms.[^beats]

<img src="assets/timer_absolute_and_relative.svg" width="960" alt="Two time lines of twenty beats, each wake-up 10 ms late: with due times from the plan the last beat comes at 1010 ms, with relative requests it falls behind by 50 ms every five beats and comes at 1200 ms">

*Every wake-up is 10 ms late in both rows. Above, the error stays 10 ms; below, it grows with every beat. Calculated, not measured.*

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

Both outcomes of the excerpt, side by side:

```mermaid
sequenceDiagram
    participant O as Other side
    participant P as Program
    participant T as timer.device
    P->>T: SendIO(), TR_ADDREQUEST, 2 s
    P->>P: Wait() for both ports
    alt the answer comes first
        O-->>P: message at the port
        P->>T: CheckIO(): still running
        P->>T: AbortIO()
        P->>T: WaitIO(): io_Error -2
    else the time is over first
        T-->>P: ReplyMsg() of the request
        P->>T: CheckIO(): finished, so no AbortIO()
        P->>T: WaitIO(): takes the request from the port
        Note over O,P: a late answer still<br/>belongs to the other side
    end
```

The order in the second half is always the same: `CheckIO()`, `AbortIO()`, `WaitIO()`. After the abort of a waiting request `io_Error` is −2 (`IOERR_ABORTED`), and `WaitIO()` returns the same value. If the other side can still answer later, its message is still owned by it: see [Messages and Signals](../03_exec/messages_and_signals.md#ownership).

---

## Commands

| Command | Value | Behavior in 53.2 |
|---|---|---|
| `TR_ADDREQUEST` | 9 | always asynchronous: `IOF_QUICK` is accepted and cleared; `Time` reads 0 afterwards |
| `TR_GETSYSTIME` | 10 | with `IOF_QUICK` finished at once; `ITimer->GetSysTime()` is simpler |
| `TR_SETSYSTIME` | 11 | sets the clock of the running system for everybody |
| `TR_READENTROPY` | 12 | `UNIT_ENTROPY` only, needs a `struct IOStdReq` |
| `NSCMD_DEVICEQUERY` | 0x4000 | supported |

The entropy unit collects low bits of the differences between timer events. The autodoc warns that one byte can take several milliseconds and that the randomness should not be overestimated. Use it as a seed for a generator, a few bytes at a time.[^commands]

---

## Best Practices

1. Take the E-clock frequency from `ReadEClock()`, never from a constant.
2. Measure durations with `ReadEClock()` and all 64 bits, not with the system time.
3. For periodic work compute each due time from the plan and send it to `UNIT_WAITECLOCK`.
4. Finish every request with `CheckIO()`, `AbortIO()`, `WaitIO()` before you reuse or free it.
5. Use one request per running timer; copy the opened one with `ASOIOR_Duplicate`.
6. Expect to wake up late, and decide what a late beat means: catch up or skip.
7. With hundreds of timers, keep your own sorted list and send one request for the earliest.

---

## Pitfalls

### 1. The Reused Request

```c fragment
/* Wrong: tr is still in the list of the device */
IExec->SendIO((struct IORequest *)tr);
/* ... something else happened first ... */
tr->Time.Seconds = 1;
IExec->SendIO((struct IORequest *)tr);
```

The second call links a node that is already linked and destroys the timer list of the whole system. One request carries one time.

```c fragment
/* Right: finish the old use first */
if (!IExec->CheckIO((struct IORequest *)tr))
    IExec->AbortIO((struct IORequest *)tr);
IExec->WaitIO((struct IORequest *)tr);
tr->Request.io_Command = TR_ADDREQUEST;
tr->Time.Seconds       = 1;
tr->Time.Microseconds  = 0;
IExec->SendIO((struct IORequest *)tr);
```

For several timers at once, copy the opened request with `ASOIOR_Duplicate`.

### 2. The Orphaned Request

```c fragment
/* Wrong: the program ends while the request is pending */
IExec->SendIO((struct IORequest *)tr);
IExec->CloseDevice((struct IORequest *)tr);
IExec->FreeSysObject(ASOT_IOREQUEST, tr);
```

`CloseDevice()` does not remove a pending request. When the time comes, the exception handler writes into memory that has been freed. The fault should then show up in the crash log of an innocent task; we conclude this from the mechanism. Call `AbortIO()` and `WaitIO()` first, as in pitfall 1.

### 3. The PAL Constant

```c fragment
/* Wrong: the frequency of a PAL Amiga */
ms = ticks / 709;
/* Right */
ms = (uint32)(ticks * 1000 / freq);     /* freq from ReadEClock() */
```

The lower word `ev_lo` alone overflows after 172 s at 25 MHz and after less than 4 s on a Sam460ex; on a 3.x machine it took more than 1.5 hours. Calculate with all 64 bits.

### 4. The Adjustable Stopwatch

```c fragment
/* Wrong: somebody may set the clock in between */
ITimer->GetSysTime(&start);
work();
ITimer->GetSysTime(&end);
```

The user, or a time synchronization program, can set the clock between start and end. The difference may be negative, and as an unsigned value enormous. Use `ReadEClock()` or `GetUpTime()` for durations.

### 5. The Overfull Microseconds

```c fragment
/* Wrong */
tr->Time.Seconds = 0;  tr->Time.Microseconds = 1500000;
/* Right: 1.5 s */
tr->Time.Seconds = 1;  tr->Time.Microseconds = 500000;
```

`Microseconds` must be below 1,000,000. `AddTime()` normalizes its result.

### 6. The Busy Wait

```c fragment
/* Wrong in a task: 20 ms of full processor load */
ITimer->MicroDelay(20000);
```

`MicroDelay()` keeps the processor busy, and an interrupt or a task switch makes it longer. Above some 100 µs use a request. In an interrupt handler it delays all other interrupts for its duration.

### 7. The POSIX `timeval`

The names of 3.x, `struct timeval` with `tv_secs`, collided with POSIX. The new names are `struct TimeVal` with `Seconds` and `struct TimeRequest` with `Request` and `Time`. The layout is the same, and `__USE_OLD_TIMEVAL__` brings the old names back for old sources.

---

## Compared With Other Systems

| Purpose | AmigaOS 4 | AmigaOS 3.x | Linux and POSIX | Windows |
|---|---|---|---|---|
| Wait for a duration | `UNIT_MICROHZ`, `UNIT_VBLANK`, the same unit | the same names, two different timers | `nanosleep()` | `Sleep()` |
| Wait for a point in time | `UNIT_WAITECLOCK`, `UNIT_WAITUNTIL` | the same names | `clock_nanosleep()` with `TIMER_ABSTIME` | waitable timer with an absolute time |
| Wait for a timer or something else | `Wait()` on several signals | the same | `poll()` with a `timerfd` | `WaitForMultipleObjects()` |
| Measure a duration | `ReadEClock()`, frequency depends on the board | `ReadEClock()`, 709,379 Hz (PAL) or 715,909 Hz (NTSC) | `clock_gettime(CLOCK_MONOTONIC)` | `QueryPerformanceCounter()` |
| Date and time | `GetSysTime()`, seconds since 1 January 1978 | the same | `CLOCK_REALTIME`, since 1 January 1970 | `GetSystemTimeAsFileTime()`, since 1 January 1601 |

The comparison ends in these places:[^compare]

- **There is no periodic timer that rearms itself**, as POSIX timers do. Each beat is a new request.
- **There is no callback timer** as in a Linux driver. The closest thing is a request whose reply port is of type `PA_SOFTINT` ([Messages and Signals](../03_exec/messages_and_signals.md#message-ports)).
- **The vertical blank is no clock any more.** An interrupt server on it, a common habit on 3.x, does not count time here; see [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md#the-vertical-blank).

---

## FAQ

**Which unit should I take if I do not care?** `UNIT_MICROHZ` for short waits, `UNIT_VBLANK` for long ones. They behave the same in 53.2 and 53.4.

**Can I get a delay of exactly 1 ms?** No. You get at least 1 ms. In a driver, `MicroDelay()` is closer, at the price of a busy processor.

**What must change in timer code from 3.x?** The structure names ([pitfall 7](#7-the-posix-timeval)), any E-clock constant, and the calls that went through `TimerBase`: `ReadEClock()`, `GetSysTime()` and the others are now methods of `ITimer`.

**Must I keep the device open to use `ITimer`?** Yes, as long as you use the interface.

---

## References

- SDK 54.25: `devices/timer.h`, `interfaces/timer.h`, `exec/errors.h`
- SDK 54.25 autodocs: `timer.doc` (`--background--`, `TR_ADDREQUEST`, `TD_READENTROPY`, `ReadEClock`, `GetSysTime`, `GetUpTime`, `MicroDelay`)

## See Also

- [The Device Model](device_model.md)
- [Messages and Signals](../03_exec/messages_and_signals.md)
- [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md)
- [AHI Audio](ahi_audio.md)
- [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md)

[^units]: `io_Unit` compared and delays timed with 53.2 on the emulated X5000 and an emulated Classic Amiga, and with 53.4 on the emulated X5000, Pegasos II and Sam460ex. Whether the units differ again after 53.4 was not checked.
[^code]: Disassembly of timer.device 53.2; the field in `ExecBase` was checked against kernel 53.89 for the X5000.
[^autodoc]: `timer.doc`, `--background--` and `TR_ADDREQUEST`; numbers from `devices/timer.h`. The −1 for other units was read in the disassembly of 53.2.
[^eclock]: Values of `ReadEClock()` on the four emulated machines; on the X5000 it is the platform clock of 800 MHz divided by 32, see [Time Base](../01_hardware/x5000/interrupts_and_timers.md#time-base). The `timer_dev_legacyeclock` switch was read in the disassembly of 53.2.
[^delays]: Emulated X5000, timer.device 53.2, exec 53.89.
[^itimer]: `interfaces/timer.h`, and `timer.doc` under `ReadEClock`, `GetSysTime`, `GetUpTime` and `MicroDelay`. The quoted promise is in `timer.doc/TR_GETSYSTIME`; the 20,000 pairs of calls were made on the emulated X5000.
[^beats]: The other three emulated systems gave 1000 to 1080 ms for the 20 beats. The 1200 ms and the picture are calculated for a constant delay of 10 ms, about the average of the two runs.
[^commands]: Values from `devices/timer.h`; the treatment of `IOF_QUICK` was observed on the emulated X5000. The entropy command was read in the code and not run. Its autodoc entry is called `timer.doc/TD_READENTROPY`, the constant in the header `TR_READENTROPY`.
[^compare]: AmigaOS 3.x: [units](http://amigadev.elowar.com/read/ADCD_2.1/Devices_Manual_guide/node00C0.html) and [system time](http://amigadev.elowar.com/read/ADCD_2.1/Devices_Manual_guide/node00C3.html) in *Amiga ROM Kernel Reference Manual: Devices*, autodoc [timer.device](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node0573.html); the two clock rates from the *Hardware Reference Manual*, [8520 registers](http://amigadev.elowar.com/read/ADCD_2.1/Hardware_Manual_guide/node012E.html). Linux: [nanosleep(2)](https://man7.org/linux/man-pages/man2/nanosleep.2.html), [clock_nanosleep(2)](https://man7.org/linux/man-pages/man2/clock_nanosleep.2.html), [timerfd_create(2)](https://man7.org/linux/man-pages/man2/timerfd_create.2.html), [clock_gettime(2)](https://man7.org/linux/man-pages/man2/clock_gettime.2.html), [timer_settime(2)](https://man7.org/linux/man-pages/man2/timer_settime.2.html) for periodic timers, [kernel timers](https://docs.kernel.org/driver-api/basics.html). Windows: [`Sleep()`](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-sleep), [`SetWaitableTimer()`](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-setwaitabletimer), [`WaitForMultipleObjects()`](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-waitformultipleobjects), [`QueryPerformanceCounter()`](https://learn.microsoft.com/en-us/windows/win32/api/profileapi/nf-profileapi-queryperformancecounter), [`FILETIME`](https://learn.microsoft.com/en-us/windows/win32/api/minwinbase/ns-minwinbase-filetime).
