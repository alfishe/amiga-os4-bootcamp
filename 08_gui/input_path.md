[← Home](../README.md) · [User Interface](README.md)

# The Input Path — From the USB Report to the IntuiMessage

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE with a USB keyboard. Code read: hid.usbfd 53.14, input.device 53.6, intuition.library 54.28. Measured on Update 1 (input.device 53.5, Intuition 54.26, hid.usbfd 53.12) and, where stated, on Update 2, both on the emulated X5000

## Overview

The machine seems frozen: the pointer stands still, no key does anything, not even Ctrl-Amiga-Amiga. Yet a serial Shell may still answer. Nothing has crashed. One task waits, and everything that you type or move has to pass through it.

That task is `input.device`. A key press passes three stations; the program is the last one:

1. **`HID Keyboard`**, a process of the USB keyboard driver, turns the report into key events and sends them to input.device *one at a time*, waiting for each.
2. **`input.device`**, a task, calls a chain of handlers for each event. Intuition is one of them. Commodities are another.
3. **The program** gets an `IntuiMessage` at its window port.

Steps 1 and 2 are coupled by a synchronous call, without a timeout. A handler that waits stops input.device. Then the next key stops the keyboard driver too, and with it the keyboard reset. This article follows one key through all stations, shows where it can stop, and what the stop looks like.

## The Whole Path

```mermaid
sequenceDiagram
    participant S as hid.usbfd process
    participant K as HID Keyboard process
    participant I as input.device task
    participant H as Handler chain
    participant A as Program
    S->>K: message with the finished USB request
    K->>K: compare with previous report, map usage to raw key
    K->>I: DoIO(IND_ADDEVENT), one event
    I->>H: call each handler, highest priority first
    H->>A: Intuition: PutMsg(IntuiMessage)
    H-->>I: NULL, or the events that are left
    I-->>K: ReplyMsg
    K-->>S: ReplyMsg
    S->>S: start this transfer again (one of three)
```

| Queue or slot | Between | Limit | When it is full |
|---|---|---|---|
| Interrupt transfers | keyboard and USB stack | three requests for each interface `[RE]` | the keyboard keeps its reports, or loses them |
| Message port of `HID Keyboard` | driver server and key process | the same three requests, passed on | when all three wait here, no transfer runs |
| Port of input.device | anybody who sends events | none | requests wait, senders in `DoIO()` sleep |
| Handler chain | inside input.device | none: a plain function call | everything behind it waits |
| `UserPort` of the window | Intuition and program | none for normal keys; `WA_RptQueue` for repeats | repeats are dropped, normal keys pile up |

## Station 1: The Keyboard Driver

Two kinds of processes belong to `hid.usbfd`, all at priority 10 `[Live]`: one server for each USB interface, named `hid.usbfd`, and one process for each function in it, such as `HID Keyboard` and `HID Mouse`. How the driver gets loaded and how a transfer works is in [The USB Stack](../09_devices/usb_stack.md).

**The server** keeps three interrupt transfers running, each with a buffer of its own. When one returns, the server passes the request itself as a message to the key process, and starts this one again only after the reply `[RE]` hid.usbfd 53.14, 0xAA4, 0x30FC. The key process works on one report at a time. While it waits, the other two transfers can still finish and queue up at its port. After that no transfer is left.

Errors are handled here too `[RE]`:

| Result of the transfer | Reaction |
|---|---|
| success | the error counter is set to 0 |
| `USBERR_DETACHED` (−11) | the server ends |
| `USBERR_STALL` (−32) | clears the stall, tries again |
| any other error | log line `Interrupt req. returned …`, tries again |
| more than 20 errors in a row | log line `More than … successive errors - abandoning device.`, the server ends |

After the last case the keyboard is dead until it is connected again, although the rest of the system runs.

**The key process** does the work that keyboard.device did on older machines `[RE]` 0x73E8, 0x5F80, 0x5DA4:

1. It compares the list of pressed keys with that of the previous report. A key that is new was pressed; a key that is missing was released. It handles modifiers first, releases and presses after them.
2. It maps the USB usage number to a raw key code with a table of 256 entries. An unknown key gives the log line `Undefined raw key`.
3. It handles Num Lock and Caps Lock itself, including the light, which costs a synchronous control transfer.
4. It fills one `InputEvent` and calls `DoIO()` with `IND_ADDEVENT` for a length of one event. This happens **for each changed key**, on the stack of this process.
5. It checks the qualifiers for the reset combinations and calls `ColdReboot()` for Ctrl-Amiga-Amiga, `IceColdReboot()` for Ctrl-Alt-Alt.

The check comes after the modifiers have been sent by step 4. That is the reason for the dead keyboard reset, see [below](#the-keyboard-reset-needs-inputdevice).

### Key repeat has two implementations

A USB keyboard does not use the repeat of input.device. The key process has a timer of its own and sends the event again with `IEQUALIFIER_REPEAT` `[RE]`. It gets the two times from input.device through `IND_IMMEDIATEADDNOTIFY`: input.device calls a hook of the driver at once and again after every change of the preferences.

The repeat inside input.device serves events that come from keyboard.device. `IND_ADDEVENT` can only cancel it, never start it `[RE]` input.device 53.6. If your program sends a key press with `IND_ADDEVENT`, it does not repeat.

Measured with a key held for 1.5 s, delay 0.6 s and period 0.05 s in the preferences `[Live, emulated]`: first repeat after 600.6 ms, then about every 50 ms.

## Station 2: input.device

The task has priority 20 and a stack of 65536 bytes `[RE]`. One loop serves all sources, in this order: its 100 ms timer, the mouse port, keyboard.device, its repeat timer, and last the port with the commands that others send. `IND_ADDEVENT` from USB arrives there `[RE]`.

For each event it does the following:

1. It merges its own qualifier state into `ie_Qualifier`. All sources share this state.
2. For a key press it fills in the two previous keys, needed for dead keys.
3. It writes `ie_TimeStamp`. **The time is the time of processing, not of the key press.**
4. It calls the handlers.

The commands with numbers from 9 to 24, except `IND_SETTHRESH` and `IND_SETPERIOD`, always go to the task, even with `IOF_QUICK` `[RE]`. The sender therefore sleeps until the whole chain has run.

| Command | Use | Qualifiers | Events |
|---|---|---|---|
| `IND_WRITEEVENT` | send an event exactly as filled in | not merged | one; the contents are destroyed |
| `IND_ADDEVENT` (V50) | feed for a driver: raw keys, mouse, wheel | merged, state kept | several in one request; the contents are destroyed |

`[AutoDoc]` input.doc, `[RE]`

### The handler chain

A handler is a `struct Interrupt`, although no interrupt is involved:

```c sdk=exec/interrupts.h
struct Interrupt
{
    struct Node is_Node;
    APTR        is_Data;    /* server data segment */
    VOID      (*is_Code)(); /* server code entry */
};
```

It gets a list of events and returns a list of events. Returning `NULL` ends the chain for these events `[RE]`. The return value becomes the input of the next handler, so a handler may remove, change or add events.

`IND_ADDHANDLER` decides once, with `IsNative()`, what the code is `[RE]`. It writes the result to `ln_Type`: `NT_EXTINTERRUPT` for PowerPC code, which is then called directly with two C arguments, or `NT_INTERRUPT` for 68k code, which runs in the emulator with the events in A0 and the data in A1. Your own `ln_Type` is overwritten.

`IND_GETHANDLERLIST` (V50) returns the live list. The systems used here contain `[Live]`:

| Priority | Name | Seen on |
|---|---|---|
| 127 | `IPrefs mouse handler` | both |
| 100 | `ScreenBlanker Input Handler` | Update 1; Update 2 only on the emulated Pegasos II |
| 53 | `commodities.library` | both |
| 50 | `intuition.library` | both |
| 0 | `console.device` | both |

*"Both" means FE Update 1 and FE Update 2.*

All of them are native code. The list depends on what is running.

A key press runs down this list until a handler uses it:

```mermaid
flowchart TB
    EV["Key event in input.device"] --> M["127: IPrefs mouse handler<br/>100: ScreenBlanker<br/>53: commodities.library"]
    M --> IN["50: intuition.library"]
    IN --> Q{"Did the active window<br/>ask for this key?"}
    Q -->|"yes, event is used up"| UP["IntuiMessage to the UserPort"]
    UP --> APP["Program"]
    UP -->|"Shell window"| WF["WinFrame process"]
    WF --> CH["con-handler, then<br/>Read() of the program"]
    Q -->|"no"| LOW["Handlers from 49 to 1"]
    LOW --> CON["0: console.device"]
    CON --> END["Raw keys stop here"]
```

*Order from `IND_GETHANDLERLIST`, the branches from probes at priorities 49 and −1 `[Live]`. The way through a Shell window is explained in [Shell Windows Are Not Special](#shell-windows-are-not-special), the exact rules for the question in [Which message is sent](#which-message-is-sent): a key release, for example, can be used up without any message. The diagram leaves out the other states of the table below: an active gadget, for example, gets the key itself.*

**There is no protection.** No timeout, no check of the time used, no other task that takes over. A handler that waits stops keyboard, mouse and Intuition's clock. A handler that crashes does it in the context of input.device, and the crash report names that task, not the owner.

### The tick

Every 100 ms the task sends an `IECLASS_TIMER` event down the same chain. It starts the timer again only *after* the chain has run `[RE]`. The ticks are therefore a little more than 100 ms apart, and slow handlers stretch them. Do not count ticks to measure time.

Intuition needs the tick for its clock, for timeouts and for gadgets that repeat. This makes the tick the heartbeat that [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md#step-2-start-a-heartbeat) watches.

## Station 3: Intuition's Handler

`IntuitionHandler` runs in these phases `[RE]` intuition.library 54.28, 0x23614:

1. Obtain and release the semaphore of `TimedDisplayAlert()`. This only waits until no such alert is being written.
2. Obtain the state lock, the same one that a program gets with `LockIBase(0)`.
3. Collect `IntuiMessage`s that the active window has replied to.
4. Turn each event into an internal token. For keys, call `MapRawKey()` where a character is needed, and pick out the keys that move the pointer or stand for mouse buttons.
5. Give each token to the state machine.
6. Return the events that nobody used, plus events of its own, and release the lock.

The state decides what a key means. The names are symbols in the module:

| State | A key press becomes |
|---|---|
| `dNoWindow` | nothing for a program; the event goes on down the chain |
| `dIdleWindow` | with Right Amiga: a menu shortcut, if one matches. Otherwise a message to the active window |
| `dGadget` | input for the active gadget: `GM_HANDLEINPUT`, **in the task of input.device** |
| `dRequester` | a message, only if the requester allows it |
| `dLocked` | a message to the active window; other actions are put off |
| `dVerify` | default handling while a program must answer `IDCMP_MENUVERIFY` or `IDCMP_SIZEVERIFY` |

`dVerify` is the one place with a timeout: it counts 30 ticks, about 3 s, then writes `verify timeout` to the debug output and goes on `[RE]`. The state is a wait for a program without blocking the task. A gadget method has no such guard. [BOOPSI on PowerPC](boopsi_on_ppc.md#which-task-runs-your-method) lists which methods run here.

### Which message is sent

The rules of `sendIDCMP()` for a key `[RE]`, confirmed with a window `[Live]`:

| Window asked for | Key | Result |
|---|---|---|
| `IDCMP_RAWKEY` | press, release, repeat | `IDCMP_RAWKEY` |
| `IDCMP_VANILLAKEY` | press with a character | `IDCMP_VANILLAKEY` |
| `IDCMP_VANILLAKEY` | release | nothing, the event is used up |
| both | press with a character | `IDCMP_VANILLAKEY` |
| both | press without one (F1, Shift) | `IDCMP_RAWKEY` |
| both | release | nothing, **even with `IDCMP_RAWKEY`** |
| neither | any | not used: the event goes on to the handlers below 50 |

A probe at priority 49 confirms the last line. It saw the key when the active window had asked for neither, and it saw nothing when the window had `IDCMP_RAWKEY` `[Live]`. A probe at −1 never saw a raw key: `console.device` at priority 0 did not pass it on.

### Messages that are not replied to

Intuition keeps used messages in a list for each window and takes a free one, or allocates one with memory for this event `[RE]` `initIMsg`. There are two limits:

- `WA_RptQueue` for repeated keys. With the default, a window that did not read its port for 13 s got the press, **three** repeats and the release, out of about 48 repeats sent `[Live]`.
- `WA_MouseQueue` for movements.

Normal presses and releases have no limit. A program that hangs collects them in memory and will act on all of them when it wakes up.

### The clock of the messages

`Seconds` and `Micros` of the message do not come from the event but from `IntuitionBase` `[RE]`. A key moves that clock only if its time is in the same second as the clock or has just crossed into the next. A larger step is left to the tick.

Normally you see no difference. After a stall of 6 s, six messages in a row carried the same, 6 s old time, while the events had the right one `[Live]`. Do not calculate a double click or a typing speed from these fields without expecting jumps.

## Shell Windows Are Not Special

The handler list suggests that the text for a Shell window comes from the handler of console.device. It does not. In the test, the active window of a `RAW:` console had `IDCMP_RAWKEY` set, and its port belonged to a process named `WinFrame n Process`. The probe at 49, before console.device, did not see the key `[Live]`. So Intuition delivered it as an ordinary message, and the Shell needs one more process:

`input.device` → `WinFrame n Process` → con-handler → `Read()` of the program

A hanging `WinFrame` process makes one console window deaf, not the system `[Inferred]` from the path. What this process passes to console.device was not traced.

## One Key, Measured

A probe program added handlers at several priorities and recorded the task and the time. QEMU sent the key `a` to a USB keyboard, held for 150 ms. The window had `IDCMP_RAWKEY` `[Live, emulated]`:

```text
    0.000 ms  priority 126   code 0x20  in input.device
    0.086 ms  priority  60   code 0x20  in input.device
    0.121 ms  priority  51   code 0x20  in input.device
   15.497 ms  IntuiMessage   code 0x20  in the program
  158.880 ms  priority 126   code 0xa0  in input.device
  158.900 ms  priority  60   code 0xa0  in input.device
  158.932 ms  priority  51   code 0xa0  in input.device
  164.964 ms  IntuiMessage   code 0xa0  in the program
```

The chain itself takes a fraction of a millisecond. The 15 ms are the program's: the test looked at its port once per 20 ms tick. The times are from an emulator; on a board only the order can be expected to be the same.

## What Happens When One Station Stops

The same probe held its handler at priority 60 in a semaphore for a few seconds, in a private guest. A second test held `LockIBase(0)` for 4 s instead `[Live, emulated]`.

```mermaid
flowchart TD
    L["A program holds a lock<br/>or a handler waits"] --> I["input.device waits"]
    I --> T["no tick: Intuition's clock stands still"]
    I --> M["mouse pointer stands still"]
    I --> K["HID Keyboard waits in DoIO()"]
    K --> R["reset keys are not evaluated"]
    K --> U["after three reports:<br/>no USB transfer left"]
    U --> X["key presses are lost or arrive late"]
```

1. **`LockIBase(0)` is enough.** No key got through Intuition for the whole time that the program held the lock. The autodoc warns of this. `[Live]`
2. **Short stalls lose nothing, but the times.** Three keys typed during the stall came out within 45 ms after it. A key held for 100 ms looked as if it had been held for 0.3 ms.
3. **Long stalls lose keys.** Of 36 events (18 presses, 18 releases) the first 19 arrived. In the runs with the stopped handler, the first three reports came within half a millisecond after the stall, the next one only after 6 to 40 ms: three reports had been waiting in the driver, the others in the keyboard.
4. **A lost release makes a key stick.** In that test the last event that arrived was a press. The driver saw no release, and the key repeated without end until the key was pressed again.

Points 3 and 4 depend on the keyboard. QEMU's keyboard stores events and drops new ones when its store is full. A real keyboard decides for itself what it reports after a pause. If it reports the current state, the driver finds the release by comparison, and the key does not stick `[Inferred]`.

### The keyboard reset needs input.device

With input.device stalled, Ctrl-Amiga-Amiga did nothing for 11 s. The machine reset at the moment when the stall ended. Without a stall, the reset came after 0.05 s `[Live, emulated]`, two runs each. The runs used hid.usbfd 53.12.

The code explains it: each modifier is first sent as an event, and the driver waits for the reply before it looks at the combination `[RE]`. There is no path past input.device. **A dead Ctrl-Amiga-Amiga does not prove that the kernel is dead.** It proves only that some station between the USB controller and input.device does not work.

### Telling the cases apart

| Observation | Points to |
|---|---|
| Pointer moves, keys dead in one window only | that program does not read its port |
| Pointer moves, keys dead everywhere | the keyboard driver: look for the `abandoning device` line; connect the keyboard again |
| Pointer and keys dead, clock on the Workbench runs or serial Shell answers | input.device waits: a handler, a gadget method or a lock |
| Everything dead, no serial output | scheduler, interrupts or hardware; see [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md#class-d-the-heartbeat-stops-too) |

**Num Lock as a probe.** The driver toggles the Num Lock light itself and sends no event for this key `[RE]`. After a freeze, press Num Lock *before* any other key. If the light changes, then USB, the scheduler and the driver process are alive, and input.device is the suspect. Press a letter, then Num Lock again: if the light no longer changes, the driver now waits for input.device, which confirms it. This follows from the code and was **not tried**, neither under emulation nor on a board. It would separate two classes of hangs without a serial log.

To find what input.device waits for, read its stack: [Live Inspection](../13_diagnostics/live_inspection.md). Known causes are in [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md#how-a-hang-looks-from-outside).

## Complete Example

The program adds four handlers, sends F10 with the command that a USB driver uses, and prints who saw it and when. It opens a small window, so that the key reaches no other program. Everything is opened by hand except the standard interfaces (`-lauto`).

```c
#include <exec/exectags.h>
#include <exec/interrupts.h>
#include <devices/input.h>
#include <devices/inputevent.h>
#include <devices/timer.h>
#include <intuition/intuition.h>
#include <dos/dos.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <proto/intuition.h>
#include <proto/timer.h>
#include <stdio.h>

#define PROBES   4
#define MAX_RECS 64
#define KEY      0x59                       /* F10: does nothing in most programs */

struct Record { uint64 ticks; uint16 code; int8 priority; CONST_STRPTR task; };

struct Probe { struct Interrupt *node; int8 priority; };

struct TimerIFace *ITimer = NULL;
static struct Record records[MAX_RECS];
static uint32 count;                        /* written by input.device only */

static uint64 now(uint32 *hz)
{
    struct EClockVal e;
    uint32 f = ITimer->ReadEClock(&e);
    if (hz) *hz = f;
    return ((uint64)e.ev_hi << 32) | e.ev_lo;
}

/* Runs in the input.device task. No Wait(), no DOS, no Intuition, no printf. */
static struct InputEvent *probe(struct InputEvent *events, struct Probe *p)
{
    for (struct InputEvent *e = events; e; e = e->ie_NextEvent)
    {
        if (e->ie_Class == IECLASS_RAWKEY && (e->ie_Code & 0x7F) == KEY &&
            count < MAX_RECS)
        {
            struct Record *r = &records[count++];
            r->ticks    = now(NULL);
            r->code     = e->ie_Code;
            r->priority = p->priority;
            r->task     = IExec->FindTask(NULL)->tc_Node.ln_Name;
        }
    }
    return events;                          /* pass everything on, unchanged */
}

static int8 command(struct IOStdReq *io, uint16 cmd, APTR data, uint32 length)
{
    io->io_Command = cmd;
    io->io_Data    = data;
    io->io_Length  = length;
    io->io_Flags   = 0;
    return IExec->DoIO((struct IORequest *)io);
}

int main(void)
{
    static const int8 priorities[PROBES] = { 126, 51, 49, -1 };
    struct Probe probes[PROBES] = { { NULL, 0 } };
    int rc = RETURN_FAIL, added = 0;
    BOOL inputOpen = FALSE, timerOpen = FALSE;
    struct Window *win = NULL;

    struct MsgPort *port = IExec->AllocSysObjectTags(ASOT_PORT, TAG_END);
    struct IOStdReq *io = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
        ASOIOR_Size, sizeof(struct IOStdReq), ASOIOR_ReplyPort, port, TAG_END);
    struct TimeRequest *tr = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
        ASOIOR_Size, sizeof(struct TimeRequest), ASOIOR_ReplyPort, port, TAG_END);
    if (!port || !io || !tr) goto out;

    timerOpen = !IExec->OpenDevice("timer.device", UNIT_VBLANK,
                                   (struct IORequest *)tr, 0);
    inputOpen = !IExec->OpenDevice("input.device", 0, (struct IORequest *)io, 0);
    if (!timerOpen || !inputOpen) goto out;
    ITimer = (struct TimerIFace *)IExec->GetInterface(
        (struct Library *)tr->Request.io_Device, "main", 1, NULL);
    if (!ITimer) goto out;

    win = IIntuition->OpenWindowTags(NULL,
        WA_Title, "Input path probe", WA_InnerWidth, 300, WA_InnerHeight, 40,
        WA_IDCMP, IDCMP_RAWKEY, WA_Activate, TRUE, WA_DragBar, TRUE, TAG_END);
    if (!win) goto out;
    IDOS->Delay(25);                        /* let the activation happen */

    for (int i = 0; i < PROBES; i++)
    {
        probes[i].priority = priorities[i];
        probes[i].node = IExec->AllocSysObjectTags(ASOT_INTERRUPT,
            ASOINTR_Code, probe, ASOINTR_Data, &probes[i], TAG_END);
        if (!probes[i].node) goto out;
        probes[i].node->is_Node.ln_Name = "input path probe";
        probes[i].node->is_Node.ln_Pri  = priorities[i];
        if (command(io, IND_ADDHANDLER, probes[i].node, 0)) goto out;
        added++;
    }

    /* The command a USB keyboard driver uses. Press, then release. */
    struct InputEvent key[2] = { { NULL } };
    key[0].ie_Class = key[1].ie_Class = IECLASS_RAWKEY;
    key[0].ie_Code  = KEY;
    key[1].ie_Code  = KEY | IECODE_UP_PREFIX;

    uint32 hz;
    uint64 start = now(&hz);
    int8 error = command(io, IND_ADDEVENT, key, sizeof(key));
    uint64 back = now(NULL);
    printf("IND_ADDEVENT: error %d, returned after %lu us\n", error,
           (unsigned long)((back - start) * 1000000 / hz));

    for (int tries = 0, got = 0; got < 2 && tries < 50; tries++)
    {
        struct IntuiMessage *m;
        while ((m = (struct IntuiMessage *)IExec->GetMsg(win->UserPort)))
        {
            printf("IntuiMessage: code 0x%02x\n", m->Code);
            IExec->ReplyMsg((struct Message *)m);
            got++;
        }
        IDOS->Delay(1);
    }
    for (uint32 i = 0; i < count; i++)
        printf("%6lu us  code 0x%02x  priority %4d  in %s\n",
               (unsigned long)((records[i].ticks - start) * 1000000 / hz),
               records[i].code, records[i].priority, records[i].task);
    rc = RETURN_OK;

out:
    for (int i = 0; i < PROBES; i++)        /* before the code goes away */
    {
        if (i < added) command(io, IND_REMHANDLER, probes[i].node, 0);
        IExec->FreeSysObject(ASOT_INTERRUPT, probes[i].node);
    }
    if (win) IIntuition->CloseWindow(win);
    IExec->DropInterface((struct Interface *)ITimer);
    if (inputOpen) IExec->CloseDevice((struct IORequest *)io);
    if (timerOpen) IExec->CloseDevice((struct IORequest *)tr);
    IExec->FreeSysObject(ASOT_IOREQUEST, tr);
    IExec->FreeSysObject(ASOT_IOREQUEST, io);
    IExec->FreeSysObject(ASOT_PORT, port);
    return rc;
}
```

Output on Update 2 `[Live, emulated]`; the order is the same on Update 1 and on the emulated Pegasos II, Sam460ex and Classic (FE 53.71):

```text
IND_ADDEVENT: error 0, returned after 266 us
IntuiMessage: code 0x59
IntuiMessage: code 0xd9
    99 us  code 0x59  priority  126  in input.device
   190 us  code 0x59  priority   51  in input.device
   237 us  code 0xd9  priority  126  in input.device
   242 us  code 0xd9  priority   51  in input.device
```

Three things to see here:

- Two events in one request pass the chain **one after the other**, not as a list of two.
- The handlers at 49 and −1 are missing: Intuition used the keys up.
- The command returned after the last handler. The sender pays for the whole chain.

## When to Use What

| Goal | Use | Not |
|---|---|---|
| Keys for your own window | `IDCMP_RAWKEY`, `IDCMP_VANILLAKEY` | a handler |
| A hotkey for the whole system | commodities.library: it filters in its handler and sends you a message | a handler of your own |
| See or change all events before Intuition | `IND_ADDHANDLER` with a priority above 50 | patching functions |
| Send a key as if typed | `IND_ADDEVENT` | `IND_WRITEEVENT`, unless you must set the qualifiers yourself |
| Gamepads | [AmigaInput](../09_devices/amigainput.md) | input.device: it never sees them |

## Pitfalls

### Waiting in a handler

```c fragment
/* Wrong: runs in input.device and stops input for the whole system. */
static struct InputEvent *handler(struct InputEvent *ev, struct Data *d)
{
    IExec->ObtainSemaphore(d->lock);        /* the owner may wait for input */
    IDOS->Printf("key 0x%x\n", ev->ie_Code); /* input.device is no process */
    IExec->ReleaseSemaphore(d->lock);
    return ev;
}
```

Record the event and call `Signal()`. Do the work in your own process:

```c fragment
/* Right: a fixed buffer and a signal, no waiting. */
static struct InputEvent *handler(struct InputEvent *ev, struct Data *d)
{
    if (ev->ie_Class == IECLASS_RAWKEY)
    {
        d->ring[d->head++ % RING_SIZE] = ev->ie_Code;
        IExec->Signal(d->owner, 1UL << d->sigbit);
    }
    return ev;
}
```

Both are fragments: the declarations are left out. A handler in the middle of the chain may get several events: follow `ie_NextEvent`, as the complete example does.

### Ending without IND_REMHANDLER

The list keeps a pointer to your code. When the program has gone, the next event, at most 100 ms later, calls memory that is no longer yours. Remove the handler on **every** way out, and before you free its data. `IND_REMHANDLER` runs in the same task as the chain, so after `DoIO()` returns, no call is still active `[RE]`.

### Sending events from a handler

`DoIO()` to input.device inside a handler waits for the task that is executing it: a deadlock of one task `[Inferred]` from the loop. Return additional events in the list instead.

### Holding LockIBase() while calling something

`LockIBase()` stops all input. Copy the few fields that you need and unlock. No window, layer or DOS call in between.

### Relying on priorities below 50

A handler there sees keys only when Intuition does not use them, that is, almost never while a program with a window is active.

### What programmers from other systems get wrong

- **AmigaOS 3.x:** do not read keys from keyboard.device. A USB keyboard does not feed it `[Inferred]` from the driver, which talks only to input.device, and [opening it is risky](../13_diagnostics/known_defects.md#i4-getinterface-on-keyboarddevice). `ie_Prev1DownCode` alone does not cover keys above 0x7F: those have the class `IECLASS_EXTENDEDRAWKEY` and need [`IDCMP_EXTENDEDKEYBOARD`](intuition_os4.md).
- **Linux:** do not look for a device file with a buffer for each reader. The handlers share one call chain: one slow handler delays all others and the driver itself. The emergency keys take the same way, so there is no key that works when input.device waits.

## Unknown or Not Tested

- Behavior of real keyboards during a stall, and the Num Lock check. Both need a board.
- keyboard.device as a source (PS/2 or classic hardware). The X5000 with USB does not use that path `[Inferred]`: all measured keys came as commands of the USB driver.
- `bootkeyboard.usbfd` 52.3, the simple driver for the early start. It also names input.device `[RE]`; its details were not read.
- The way from the `WinFrame` process to the text in the Shell.
- Whether later versions of hid.usbfd evaluate the reset keys earlier.

## References

- SDK 54.25: `devices/input.h`, `devices/inputevent.h`, `exec/interrupts.h`, `exec/nodes.h`, `usb/system.h`
- Autodocs 54.25: `input.doc` (`IND_ADDEVENT`, `IND_WRITEEVENT`, `IND_ADDHANDLER`), `intuition.doc` (`LockIBase`, `OpenWindowTagList`)
- Disassembly: hid.usbfd 53.14, input.device 53.6, intuition.library 54.28
- x5000-emu, `docs/os4-internals.md` §6: locks taken in the input handler

## See Also

- [The USB Stack](../09_devices/usb_stack.md) — what happens before the report reaches the driver
- [Intuition in AmigaOS 4](intuition_os4.md) — windows, wheel messages, extended keys
- [BOOPSI on PowerPC](boopsi_on_ppc.md) — gadget methods that run in input.device
- [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md) — why input.device can wait forever
- [Known Defects](../13_diagnostics/known_defects.md#i1-nested-lockscreen) — a crash inside input.device
- [System Processes](../03_exec/system_processes.md) — the tasks named here in the list of all tasks
