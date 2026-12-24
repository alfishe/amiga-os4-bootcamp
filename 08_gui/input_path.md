[← Home](../README.md) · [User Interface](README.md)

# The Input Path — From the USB Report to the IntuiMessage

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE with a USB keyboard; hid.usbfd 53.12 and 53.14, input.device 53.5 and 53.6, Intuition 54.26 and 54.28

## Overview

Every key press and every movement of the mouse travels through several parts of AmigaOS before a program hears of it. This article follows the way of a key from the USB keyboard to the message in the window of a program. It is for programmers who want to see input before others do, for example for a system-wide hotkey, and for everybody who has to find out why a machine no longer reacts.

A key press passes three stations, and the program is the last one:

1. **`HID Keyboard`**, a process of the USB keyboard driver (HID: Human Interface Device), turns the report of the keyboard into key events and sends them to input.device *one at a time*, waiting for each.
2. **`input.device`**, a task, calls a chain of handlers for each event. A handler is a function that may read, change or remove events. Intuition, which manages the windows, is one of them. commodities.library, which serves background tools with hotkeys, is another.
3. **The program** gets an `IntuiMessage` at its window port.

The first two are coupled by a synchronous call, without a timeout, and this has a surprising consequence. A handler that waits stops input.device. Then the next key stops the keyboard driver too, and with it the keyboard reset. The machine seems frozen: the pointer stands still, no key does anything, not even Ctrl-Amiga-Amiga. Yet nothing has crashed, and a serial Shell may still answer. [What Happens When One Station Stops](#what-happens-when-one-station-stops) helps to tell the cases apart.

**If you want the keys and the mouse of your own window**, for an application or a game, this is not your article: read the next section for the idea, then [Input for Games](game_input.md), which has the key codes, the qualifier bits for Shift, Ctrl and Alt, key repeat, mouse buttons and movement, the hidden pointer and what to do when the window loses the focus. The rest of this page is about the way below the window.

You should know [tasks](../03_exec/tasks_and_scheduling.md) and [messages](../03_exec/messages_and_signals.md).

---

## Basic Use

A program normally reads keys from the port of its window:

```c fragment
/* Fragment: win was opened with WA_IDCMP, IDCMP_RAWKEY */
struct IntuiMessage *m;

IExec->WaitPort(win->UserPort);
while ((m = (struct IntuiMessage *)IExec->GetMsg(win->UserPort)) != NULL) {
    if (m->Class == IDCMP_RAWKEY && !(m->Code & IECODE_UP_PREFIX))
        printf("key 0x%02x pressed\n", m->Code);
    IExec->ReplyMsg((struct Message *)m);
}
```

`IDCMP_RAWKEY` reports keys by their position on the keyboard, `IDCMP_VANILLAKEY` reports characters. Bit 7 of the code, `IECODE_UP_PREFIX`, marks a release. Which code belongs to which key, how a repeat differs from a press, and the message classes of the mouse are in [Input for Games](game_input.md#the-messages-a-game-needs). The table shows what fits other goals.

### When to Use What

| Goal | Use | Not |
|---|---|---|
| Keys for your own window | `IDCMP_RAWKEY`, `IDCMP_VANILLAKEY`; codes and qualifiers in [Input for Games](game_input.md#keys) | a handler |
| Mouse buttons and movement in your own window, pointer hidden or confined | `IDCMP_MOUSEBUTTONS`, `IDCMP_MOUSEMOVE` and the window tags in [Input for Games](game_input.md#mouse) | a handler |
| Keys and mouse of a full-screen program | the same messages, at a backdrop window on your screen: [Full Screen and Frame Loop](../06_graphics/fullscreen_and_frame_loop.md#events-focus-and-the-pointer) | reading the hardware |
| A hotkey for the whole system | commodities.library: it filters in its handler and sends you a message | a handler of your own |
| See or change all events before Intuition | `IND_ADDHANDLER` with a priority above 50 | patching functions |
| Send a key as if typed | `IND_ADDEVENT` | `IND_WRITEEVENT`, unless you must set the qualifiers yourself |
| Gamepads | [AmigaInput](../09_devices/amigainput.md) | input.device: it never sees them |

---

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

At every handover, events pile up or find no room:[^queues]

| Queue or slot | Between | Limit | When it is full |
|---|---|---|---|
| Interrupt transfers | keyboard and USB stack | three requests for each interface | the keyboard keeps its reports, or loses them |
| Message port of `HID Keyboard` | driver server and key process | the same three requests, passed on | when all three wait here, no transfer runs |
| Port of input.device | anybody who sends events | none | requests wait, senders in `DoIO()` sleep |
| Handler chain | inside input.device | none: a plain function call | everything behind it waits |
| `UserPort` of the window | Intuition and program | none for normal keys; `WA_RptQueue` for repeats | repeats are dropped, normal keys pile up |

---

## Station 1: The Keyboard Driver

Two kinds of processes belong to `hid.usbfd`, all at priority 10: one server for each USB interface, named `hid.usbfd`, and one process for each function in it, such as `HID Keyboard` and `HID Mouse`. How the driver gets loaded and how a transfer works is in [The USB Stack](../09_devices/usb_stack.md).

**The server** keeps three interrupt transfers running, each with a buffer of its own. When one returns, the server passes the request itself as a message to the key process, and starts this one again only after the reply. The key process works on one report at a time. While it waits, the other two transfers can still finish and queue up at its port. After that no transfer is left.[^server]

The server also decides when to give up on a keyboard:

| Result of the transfer | Reaction |
|---|---|
| success | the error counter is set to 0 |
| `USBERR_DETACHED` (−11) | the server ends |
| `USBERR_STALL` (−32) | clears the stall, tries again |
| any other error | log line `Interrupt req. returned …`, tries again |
| more than 20 errors in a row | log line `More than … successive errors - abandoning device.`, the server ends |

After the last case the keyboard is dead until it is connected again, although the rest of the system runs.

**The key process** does the work that keyboard.device did on older machines:[^keyproc]

1. It compares the list of pressed keys with that of the previous report. A key that is new was pressed; a key that is missing was released. It handles modifiers first, releases and presses after them.
2. It maps the USB usage number to a raw key code with a table of 256 entries. An unknown key gives the log line `Undefined raw key`.
3. It handles Num Lock and Caps Lock itself, including the light, which costs a synchronous control transfer.
4. It fills one `InputEvent` and calls `DoIO()` with `IND_ADDEVENT` for a length of one event. This happens **for each changed key**, on the stack of this process.
5. It checks the qualifiers for the reset combinations and calls `ColdReboot()` for Ctrl-Amiga-Amiga, `IceColdReboot()` for Ctrl-Alt-Alt.

The check comes after the modifiers have been sent by step 4. That is the reason for the dead keyboard reset, see [below](#the-keyboard-reset-needs-inputdevice).

### Key Repeat Has Two Implementations

A USB keyboard does not use the repeat of input.device. The key process has a timer of its own and sends the event again with `IEQUALIFIER_REPEAT`. It gets the two times from input.device through `IND_IMMEDIATEADDNOTIFY`: input.device calls a hook of the driver at once and again after every change of the preferences.[^repeat]

The repeat inside input.device serves events that come from keyboard.device. `IND_ADDEVENT` can only cancel it, never start it. So if your program sends a key press with `IND_ADDEVENT`, it does not repeat.

---

## Station 2: input.device

The task has priority 20 and a stack of 65536 bytes. One loop serves all sources, in this order: its 100 ms timer, the mouse port, keyboard.device, its repeat timer, and last the port with the commands that others send. `IND_ADDEVENT` from USB arrives there.[^inputdev]

For each event it does the following:

1. It merges its own qualifier state into `ie_Qualifier`. All sources share this state.
2. For a key press it fills in the two previous keys, needed for dead keys.
3. It writes `ie_TimeStamp`. **The time is the time of processing, not of the key press.**
4. It calls the handlers.

The commands with numbers from 9 to 24, except `IND_SETTHRESH` and `IND_SETPERIOD`, always go to the task, even with `IOF_QUICK`. The sender therefore sleeps until the whole chain has run. Two of them send events:

| Command | Use | Qualifiers | Events |
|---|---|---|---|
| `IND_WRITEEVENT` | send an event exactly as filled in | not merged | one; the contents are destroyed |
| `IND_ADDEVENT` (V50) | feed for a driver: raw keys, mouse, wheel | merged, state kept | several in one request; the contents are destroyed |

### The Handler Chain

A handler is a `struct Interrupt`, although no interrupt is involved:

```c sdk=exec/interrupts.h
struct Interrupt
{
    struct Node is_Node;
    APTR        is_Data;    /* server data segment */
    VOID      (*is_Code)(); /* server code entry */
};
```

It gets a list of events and returns a list of events, which becomes the input of the next handler. So a handler may remove, change or add events, and returning `NULL` ends the chain for these events.

`IND_ADDHANDLER` decides once, with `IsNative()`, what the code is, and writes the result to `ln_Type`: `NT_EXTINTERRUPT` for PowerPC code, which is then called directly with two C arguments, or `NT_INTERRUPT` for 68k code, which runs in the emulator with the events in A0 and the data in A1. Your own `ln_Type` is overwritten.

`IND_GETHANDLERLIST` (V50) returns the live list. It depends on what is running. A plain system has these handlers, all of them native code:[^handlers]

| Priority | Name | Seen on |
|---|---|---|
| 127 | `IPrefs mouse handler` | Update 1 and 2 |
| 100 | `ScreenBlanker Input Handler` | Update 1; Update 2 only on the emulated Pegasos II |
| 53 | `commodities.library` | Update 1 and 2 |
| 50 | `intuition.library` | Update 1 and 2 |
| 0 | `console.device` | Update 1 and 2 |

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

*The simple case. Not drawn: a key release can be used up without any message ([Which Message Is Sent](#which-message-is-sent)), and an active gadget gets the key itself. The way through a Shell window is explained in [How Keys Reach a Shell Window](#how-keys-reach-a-shell-window).*

**There is no protection.** No timeout, no check of the time used, no other task that takes over. A handler that waits stops keyboard, mouse and Intuition's clock. A handler that crashes does it in the context of input.device, and the crash report names that task, not the owner.

### The Tick

Every 100 ms the task sends an `IECLASS_TIMER` event down the same chain. It starts the timer again only *after* the chain has run. The ticks are therefore a little more than 100 ms apart, and slow handlers stretch them. Do not count ticks to measure time.

Intuition needs the tick for its clock, for timeouts and for gadgets that repeat. This makes the tick the heartbeat that [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md#step-2-start-a-heartbeat) watches.

---

## Station 3: Intuition's Handler

Intuition's handler works under one lock, the same one that a program gets with `LockIBase(0)`. It runs in these phases:[^intuition]

1. Obtain and release the semaphore of `TimedDisplayAlert()`. This only waits until no such alert is being written.
2. Obtain the state lock.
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

`dVerify` is the one place with a timeout: it counts 30 ticks, about 3 s, then writes `verify timeout` to the debug output and goes on. The state is a wait for a program without blocking the task. A gadget method has no such guard. [BOOPSI on PowerPC](boopsi_on_ppc.md#which-task-runs-your-method) lists which methods run here.

### Which Message Is Sent

A window that asks for both `IDCMP_RAWKEY` and `IDCMP_VANILLAKEY` never hears that a key was released. The table has the rules:[^sendidcmp]

| Window asked for | Key | Result |
|---|---|---|
| `IDCMP_RAWKEY` | press, release, repeat | `IDCMP_RAWKEY` |
| `IDCMP_VANILLAKEY` | press with a character | `IDCMP_VANILLAKEY` |
| `IDCMP_VANILLAKEY` | release | nothing, the event is used up |
| both | press with a character | `IDCMP_VANILLAKEY` |
| both | press without one (F1, Shift) | `IDCMP_RAWKEY` |
| both | release | nothing, **even with `IDCMP_RAWKEY`** |
| neither | any | not used: the event goes on to the handlers below 50 |

A program that needs releases and typed characters at once, such as a game with a text field, asks for `IDCMP_RAWKEY` alone and converts the codes to characters itself with `MapRawKey()` of keymap.library; [Text in a Game](game_input.md#text-in-a-game-releases-and-characters-together) shows the call.

The last line of the table is what makes hotkey handlers below priority 50 useless: they see a key only when the active window wanted neither kind of message. And below `console.device` at priority 0 no raw key arrives at all.

### Messages That Are Not Replied To

Intuition keeps used messages in a list for each window and takes a free one, or allocates one with memory for this event. Two kinds have a limit. `WA_RptQueue` holds for repeated keys: with the default, a window that did not read its port for 13 s got the press, **three** repeats and the release, out of about 48 repeats sent. `WA_MouseQueue` does the same for movements.[^queue]

Normal presses and releases have no limit. A program that hangs collects them in memory and will act on all of them when it wakes up.

### The Clock of the Messages

`Seconds` and `Micros` of the message do not come from the event but from `IntuitionBase`. A key moves that clock only if its time is in the same second as the clock or has just crossed into the next. A larger step is left to the tick.

Normally you see no difference. After a stall of 6 s, though, six messages in a row carried the same, 6 s old time, while the events had the right one.[^clock] If you calculate a double click or a typing speed from these fields, expect jumps.

---

## How Keys Reach a Shell Window

The handler list suggests that the text for a Shell window comes from the handler of console.device. It does not. The window of a console has `IDCMP_RAWKEY` set, and its port belongs to a process named `WinFrame n Process`. Intuition delivers the key there as an ordinary message, so the Shell needs one more process than other programs:[^shell]

`input.device` → `WinFrame n Process` → con-handler → `Read()` of the program

A hanging `WinFrame` process should therefore make one console window deaf, not the system.

---

## Timing of One Key

This is the way of the key `a`, held for 150 ms, through handlers at three priorities and into a window with `IDCMP_RAWKEY`:[^onekey]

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

The chain itself takes a fraction of a millisecond. The 15 ms are not a property of the system. The test program did not sleep at its port but looked at it every 20 ms, so the message lay there until the next look. A program that waits with `WaitPort()` or `Wait()` is woken by the arriving message and does not add this delay. On a real board expect the same order, not the same times.

---

## What Happens When One Station Stops

Suppose a handler waits for a semaphore, or a program holds `LockIBase(0)` and does something slow:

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

**`LockIBase(0)` is enough.** No key gets through Intuition for the whole time that a program holds the lock. The autodoc warns of this.[^stall]

**Short stalls lose nothing, but the times.** Three keys typed during a stall came out within 45 ms after it. A key held for 100 ms looked as if it had been held for 0.3 ms.

**Long stalls lose keys.** Of 36 events (18 presses, 18 releases) the first 19 arrived. The first three reports came within half a millisecond after the stall, the next one only after 6 to 40 ms: three had been waiting in the driver, the others in the keyboard.

**A lost release makes a key stick.** When the last event that arrived was a press, the driver saw no release, and the key repeated without end until it was pressed again.

The last two depend on the keyboard. We tested with that of QEMU, which stores events and drops new ones when its store is full. A real keyboard decides for itself what it reports after a pause. If it reports the current state, the driver should find the release by comparison, and the key does not stick.

### The Keyboard Reset Needs input.device

With input.device stalled, Ctrl-Amiga-Amiga did nothing for 11 s. The machine reset at the moment when the stall ended. Without a stall, the reset came after 0.05 s.[^reset]

The exchange of that test, with the three keys pressed during the stall:

```mermaid
sequenceDiagram
    participant U as USB keyboard
    participant K as HID Keyboard process
    participant I as input.device task
    participant H as Handler or lock that stalls
    I->>H: call the handler chain
    Note over H: waits
    U->>K: report with Ctrl, Left Amiga, Right Amiga
    K->>I: DoIO(IND_ADDEVENT), first modifier
    Note over K: sleeps in DoIO(), has not yet looked at the combination
    Note over I,H: 11 s in the test
    H-->>I: returns
    I-->>K: ReplyMsg
    K->>I: DoIO(IND_ADDEVENT) for each further modifier
    I-->>K: ReplyMsg
    K->>K: check the qualifiers: reset combination
    K->>K: ColdReboot()
```

*The check for the combination is the last step, and it is behind a call that has no timeout.*

The code explains it: each modifier is first sent as an event, and the driver waits for the reply before it looks at the combination. There is no path past input.device. **A dead Ctrl-Amiga-Amiga does not prove that the kernel is dead.** It proves only that some station between the USB controller and input.device does not work.

### Telling the Cases Apart

| Observation | Points to |
|---|---|
| Pointer moves, keys dead in one window only | that program does not read its port |
| Pointer moves, keys dead everywhere | the keyboard driver: look for the `abandoning device` line; connect the keyboard again |
| Pointer and keys dead, clock on the Workbench runs or serial Shell answers | input.device waits: a handler, a gadget method or a lock |
| Everything dead, no serial output | scheduler, interrupts or hardware; see [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md#class-d-the-heartbeat-stops-too) |

**Num Lock as a probe.** The driver toggles the Num Lock light itself and sends no event for this key. After a freeze, press Num Lock *before* any other key. If the light changes, then USB, the scheduler and the driver process are alive, and input.device is the suspect. Press a letter, then Num Lock again: if the light no longer changes, the driver now waits for input.device, which confirms it. This would separate two classes of hangs without a serial log. It follows from the code and was **not tried**, neither under emulation nor on a board.

To find what input.device waits for, read its stack: [Looking Inside a Running System](../13_diagnostics/live_inspection.md). Known causes are in [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md#how-a-hang-looks-from-outside).

---

## Complete Example: Probes in the Handler Chain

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

It prints:[^example]

```text
IND_ADDEVENT: error 0, returned after 266 us
IntuiMessage: code 0x59
IntuiMessage: code 0xd9
    99 us  code 0x59  priority  126  in input.device
   190 us  code 0x59  priority   51  in input.device
   237 us  code 0xd9  priority  126  in input.device
   242 us  code 0xd9  priority   51  in input.device
```

The two events were sent in one request, but they pass the chain **one after the other**, not as a list of two. The handlers at 49 and −1 are missing, because Intuition used the keys up. And the command returned only after the last handler: the sender pays for the whole chain.

---

## Best Practices

1. Read the keys of your window from its port; write a handler only if you must see all input.
2. Never wait in a handler: record the event, call `Signal()`, return.
3. Pass on every event that is not yours, unchanged, and follow `ie_NextEvent`.
4. Use a priority above 50 if you must see keys before Intuition.
5. Remove the handler on every way out, before its code and data go away.
6. Hold `LockIBase()` only to copy fields.
7. Do not measure time with ticks or with `Seconds` and `Micros` of the messages.
8. Test the debug output for `abandoning device` before you blame input.device.

---

## Pitfalls

### Waiting in a Handler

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
    for (struct InputEvent *e = ev; e; e = e->ie_NextEvent)
        if (e->ie_Class == IECLASS_RAWKEY)
        {
            d->ring[d->head++ % RING_SIZE] = e->ie_Code;
            IExec->Signal(d->owner, 1UL << d->sigbit);
        }
    return ev;
}
```

Both are fragments: the declarations are left out. The loop is needed because a handler may get several events at once, linked by `ie_NextEvent`.

### Ending Without IND_REMHANDLER

The list keeps a pointer to your code. When the program has gone, the next event, at most 100 ms later, calls memory that is no longer yours. Remove the handler on **every** way out, and before you free its data. `IND_REMHANDLER` runs in the same task as the chain, so after `DoIO()` returns, no call is still active.

### Sending Events From a Handler

`DoIO()` to input.device inside a handler waits for the task that is executing it: a deadlock of one task. Return additional events in the list instead.

### Holding LockIBase() While Calling Something

`LockIBase()` stops all input. Copy the few fields that you need and unlock. No window, layer or DOS call in between:

```c fragment
/* Right: one field is copied, and nothing is called under the lock. */
uint32 lock = IIntuition->LockIBase(0);
struct Screen *front = ((struct IntuitionBase *)IntuitionBase)->FirstScreen;
IIntuition->UnlockIBase(lock);
```

Use such a pointer for a comparison only: the screen can be gone a moment later.

### Relying on Priorities Below 50

A handler there sees keys only when Intuition does not use them, that is, almost never while a program with a window is active.

---

## Compared With Other Systems

| AmigaOS 4 | AmigaOS 3.x | Linux | Windows |
|---|---|---|---|
| `HID Keyboard` process | keyboard.device | HID driver in the kernel | HID driver in the kernel |
| input.device with its handler chain | the same | evdev, one buffer for each reader | system message queue, then a queue for each thread |
| Handler of your own | the same | reader of `/dev/input` | low-level keyboard hook |
| Commodity with a hotkey | the same | shortcut of the desktop | `RegisterHotKey()` |
| `IntuiMessage` | the same | event of X11 or Wayland | `WM_KEYDOWN`, `WM_CHAR` |

The low-level hook of Windows is the closest relative of a handler: it is also called for each event before a program receives it. Windows gives up waiting for it after a time limit; input.device never does.[^others]

- **AmigaOS 3.x:** do not read keys from keyboard.device. By all we know, a USB keyboard does not feed it, because the driver talks only to input.device, and [opening it is risky](../13_diagnostics/known_defects.md#i4-getinterface-on-keyboarddevice). `ie_Prev1DownCode` alone does not cover keys above 0x7F: those have the class `IECLASS_EXTENDEDRAWKEY` and need [`IDCMP_EXTENDEDKEYBOARD`](intuition_os4.md).
- **Linux:** do not look for a device file with a buffer for each reader. The handlers share one call chain: one slow handler delays all others and the driver itself. The emergency keys take the same way, so no emergency key works while input.device waits.

---

## Still Unknown

- Behavior of real keyboards during a stall, and the Num Lock check. Both need a board.
- keyboard.device as a source (PS/2 or classic hardware). The X5000 with USB does not seem to use that path.
- `bootkeyboard.usbfd` 52.3, the simple driver for the early start. It also names input.device; its details were not read.
- What the `WinFrame` process passes on, and how it becomes the text in the Shell.
- Whether later versions of hid.usbfd evaluate the reset keys earlier.

---

## References

- SDK 54.25: `devices/input.h`, `devices/inputevent.h`, `exec/interrupts.h`, `exec/nodes.h`, `usb/system.h`
- Autodocs 54.25: `input.doc` (`IND_ADDEVENT`, `IND_WRITEEVENT`, `IND_ADDHANDLER`), `intuition.doc` (`LockIBase`, `OpenWindowTagList`)
- Disassembly: hid.usbfd 53.14, input.device 53.6, intuition.library 54.28
- x5000-emu, `docs/os4-internals.md` §6: locks taken in the input handler

## See Also

- [The USB Stack](../09_devices/usb_stack.md) — what happens before the report reaches the driver
- [Input for Games](game_input.md) — keys and mouse of your own window: codes, qualifiers, repeat, relative movement, pointer, focus
- [Intuition in AmigaOS 4](intuition_os4.md) — windows, wheel messages, extended keys
- [BOOPSI on PowerPC](boopsi_on_ppc.md) — gadget methods that run in input.device
- [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md) — why input.device can wait forever
- [Known Defects](../13_diagnostics/known_defects.md#i1-nested-lockscreen) — a crash inside input.device
- [System Processes](../03_exec/system_processes.md) — the tasks named here in the list of all tasks

[^queues]: The number of transfers was read in the disassembly of hid.usbfd 53.14. The other rows are explained and sourced in the sections below.
[^server]: Disassembly of hid.usbfd 53.14, 0xAA4 and 0x30FC, also for the table of errors. Names and priorities of the processes are from the running system.
[^keyproc]: Disassembly of hid.usbfd 53.14, 0x73E8, 0x5F80 and 0x5DA4.
[^repeat]: Disassembly of hid.usbfd 53.14 and input.device 53.6. With a key held for 1.5 s, delay 0.6 s and period 0.05 s in the preferences, the first repeat came after 600.6 ms, then one about every 50 ms (emulated X5000).
[^inputdev]: Disassembly of input.device 53.6, for this section up to the tick; the two commands also from `input.doc`.
[^handlers]: Lists read on the emulated X5000 with Update 1 and Update 2. The branches of the diagram were checked with probes at priorities 49 and −1.
[^intuition]: `IntuitionHandler` in the disassembly of intuition.library 54.28, 0x23614. States and timeout are from the same module.
[^sendidcmp]: `sendIDCMP()` in the disassembly of intuition.library 54.28, confirmed with a window. A probe at priority 49 saw the key when the active window had asked for neither, and nothing when it had `IDCMP_RAWKEY`. A probe at −1 never saw a raw key.
[^queue]: `initIMsg` in the disassembly of intuition.library 54.28; the repeats were counted on the emulated X5000.
[^clock]: Rule from the disassembly of intuition.library 54.28; the stall was produced on the emulated X5000.
[^shell]: Seen with a `RAW:` console: a probe at 49, before console.device, did not see the key. That a hanging process affects one window only is our conclusion from the path.
[^onekey]: Emulated X5000. QEMU sent the key to a USB keyboard, and a probe program recorded task and time.
[^stall]: Tested on the emulated X5000 by holding a handler at priority 60 in a semaphore for a few seconds, and in a second test `LockIBase(0)` for 4 s. The warning is in `intuition.doc/LockIBase`.
[^reset]: Emulated X5000 with hid.usbfd 53.12, two runs each. The order of the steps was read in the disassembly.
[^example]: Output of Update 2 on the emulated X5000. The order is the same on Update 1 and on the emulated Pegasos II, Sam460ex and Classic (FE 53.71).
[^others]: AmigaOS 3.x: [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2), `keyboard.doc`, `input.doc/IND_ADDHANDLER`, `commodities.doc`, `intuition/intuition.h`. Linux: kernel documentation of [HID](https://docs.kernel.org/hid/hidintro.html) and [input](https://docs.kernel.org/input/input.html), buffer for each reader in [`evdev.c`](https://github.com/torvalds/linux/blob/master/drivers/input/evdev.c), [shortcuts of GNOME](https://help.gnome.org/users/gnome-help/stable/keyboard-shortcuts-set.html.en), [X11 protocol](https://www.x.org/releases/current/doc/xproto/x11protocol.html), [Wayland](https://wayland.app/protocols/wayland). Windows: Microsoft, [keyboard and mouse drivers](https://learn.microsoft.com/en-us/windows-hardware/drivers/hid/keyboard-and-mouse-hid-client-drivers), [message queues](https://learn.microsoft.com/en-us/windows/win32/winmsg/about-messages-and-message-queues), [low-level keyboard hook](https://learn.microsoft.com/en-us/windows/win32/winmsg/lowlevelkeyboardproc) with its time limit, [`RegisterHotKey()`](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-registerhotkey), [keyboard input](https://learn.microsoft.com/en-us/windows/win32/inputdev/about-keyboard-input).
