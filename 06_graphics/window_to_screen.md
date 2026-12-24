[← Home](../README.md) · [Graphics](README.md)

# Window to Screen — One Frame from RectFill() to the Monitor

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE with compositing (intuition.library 54.26 and 54.28)

## Overview

When a program draws into a window on a modern AmigaOS 4 desktop, the pixels go into a private picture of that window, its *surface*. A task of the system, `compose.task`, one for each composited screen, later combines the surfaces of the windows and copies the result to the bitmap that the monitor shows. This way of building the desktop is called compositing. The article follows one drawing call through it, from `RectFill()` to the monitor, with the time that each step takes.

You need this when something about the picture is wrong in time: an animation that is not smooth, a window that flickers, a screen that stands still while the pointer moves. It presupposes that you can open a window and draw into it ([Bitmaps and RastPorts](bitmaps_and_rastports.md)) and know what a task is ([Tasks and Scheduling](../03_exec/tasks_and_scheduling.md)). What surfaces are for, and how transparency works, is in [Compositing](compositing.md).

On AmigaOS 3.x there was nothing to follow: a program drew into the bitmap on the monitor, and the change was visible at once. Now there is a second party with a rhythm of its own, and that has a measurable effect. A test program filled a small window without a pause, 246,000 times in one second. **The visible screen changed 29 times.** Not 60, although the display ran at 60 Hz and `WaitTOF()`, the call of graphics.library that waits for the next vertical blank, returned every 16.7 ms.[^measured]

A faster graphics processing unit (GPU) would not help. `compose.task` copies window contents to the screen at a pace it sets itself. With vertical synchronization on, as it was on both test systems, it waits twice in each round: once for a timer of 1/60 second, then for the next vertical blank, the pause of the monitor between two pictures. On a 60 Hz display the two waits do not fit into one frame, so it takes two.

The same task explains other oddities: a window that shows half of what you drew although you held its lock, a pointer that glides over a dead screen, and why reading the screen right after drawing returns the old picture.

---

## Basic Use: Draw Complete Pictures, Once per Frame

The compositor may read the surface at any moment. A window animation therefore prepares its picture off-screen, transfers it in one call, and waits before it draws the next:

```c fragment
/* off is a RastPort with an off-screen bitmap of w x h pixels. */
while (running) {
    draw_picture(&off);                               /* as many calls as you like */
    IGraphics->BltBitMapRastPort(off.BitMap, 0, 0, win->RPort,
                                 x, y, w, h, 0xC0);   /* one call: no half pictures */
    IGraphics->WaitTOF();                             /* sleep until the next vertical blank */
    running = handle_input(win);                      /* your loop over the window's messages */
}
```

`draw_picture()` and `handle_input()` are yours. [Full Screen and Frame Loop](fullscreen_and_frame_loop.md) has the complete program, with the message loop, the clock and the variant for a screen of your own.

[Phase 4](#phase-4-composition-and-copy) shows why the single transfer matters.

---

## The Path in Five Phases

```mermaid
sequenceDiagram
    participant A as Program
    participant L as Layer and surface
    participant D as Damage list of the screen
    participant T as compose.task
    participant F as Screen bitmap
    A->>L: RectFill(), clipped, drawn by the GPU
    L->>D: compose hook, action LCM_DAMAGE
    L-->>A: return
    Note over T: timer.device, 1/60 s
    T->>T: any damage? then WaitTOF()
    loop each rectangle
        T->>D: take one rectangle
        T->>T: blend all layers into the back buffer
        T->>F: BltBitMap()
    end
    T->>T: start the timer again
    Note over F: display engine reads this bitmap all the time
```

The program is finished after the first two steps. Everything that makes the picture visible happens in another task, later:[^path]

| Phase | Runs in | Lock | Typical time |
|---|---|---|---|
| 1. Draw into the surface | The program | Its own layer | Immediately, queued on the GPU |
| 2. Record the damage | The program | Semaphore of the damage list | Immediately |
| 3. Wait for a round | `compose.task` | None | 0 to about 33 ms |
| 4. Compose and copy | `compose.task` | "Compose lock", shared | Per rectangle |
| 5. Scan out | Display engine | None | Up to one frame |

The third row is where the time goes.

---

## Phase 1 and 2: Drawing and Damage

`RectFill()` locks the layer, clips, and draws into the surface of the window. The visible bitmap is not touched. Then graphics.library informs the owner of the screen's layers through a hook. The header shows the message and marks it as private to the system:

```c sdk=graphics/layers.h
struct LayerComposeMsg
{
   ULONG Action;
   struct Layer_Info *LayerInfo;
   struct BitMap *BackBitMap;
   struct Rectangle Bounds;
};
```

```c sdk=graphics/layers.h
#define LCM_COMPOSE 0
#define LCM_DAMAGE  1
```

Intuition installs this hook when it opens a composited screen, with the tags `LAYERINFO_ComposeHook` and `LAYERINFO_ComposeLock`. **The compositor is a part of intuition.library**, not of graphics.library, which only supplies the tools `CompositeTags()` and `BltBitMap()`.[^hook]

### Composition Now or Later: the Layer_Info Flags

The bits in `Layer_Info.Flags` decide what the layer code asks for:

| Flag | Value | Effect |
|---|---|---|
| `LIF_OFFSCREEN` | 0x0400 | Layers have surfaces; without it there is no hook call |
| `LIF_SYNCCOMPOSE` | 0x0800 | Composition inside the calling task is allowed |
| `LIF_SYNCALWAYS` | 0x1000 | Together with `LIF_SYNCCOMPOSE`: always compose inside the calling task |
| `LIF_COLLECTONLY` | 0x2000 | Only collect damage |
| `LIF_IGNORE` | 0x4000 | Do nothing |

A composited screen had the value 0x8C00: surfaces, and synchronous composition allowed but not forced; the remaining bit is `LIF_OPTIMIZE`, 0x8000. With this value, **ordinary drawing** sends `LCM_DAMAGE`, and the program pays for adding a rectangle to a list, no more. **A layer operation by a task that has locked the `Layer_Info` and all layers** sends `LCM_COMPOSE` instead. The composition then runs at once, in the task that moves or resizes the layer.[^flags]

The decision of the layer code, without the two flags that switch the reporting off (`LIF_COLLECTONLY`, `LIF_IGNORE`):

```mermaid
flowchart TD
    D["A drawing call or a layer operation<br/>has changed a layer"] --> O{"LIF_OFFSCREEN?"}
    O -- no --> N["No hook call:<br/>no surfaces on this screen"]
    O -- yes --> A{"LIF_SYNCCOMPOSE and<br/>LIF_SYNCALWAYS?"}
    A -- yes --> C["LCM_COMPOSE: composition now,<br/>in the calling task"]
    A -- no --> L{"LIF_SYNCCOMPOSE, and the task has locked<br/>the Layer_Info and all layers?"}
    L -- yes --> C
    L -- no --> M["LCM_DAMAGE: one rectangle more in the damage list;<br/>compose.task shows it in a later round"]
```

*A composited screen with the value 0x8C00 reaches the last question: ordinary drawing ends in `LCM_DAMAGE`, moving and resizing a layer in `LCM_COMPOSE`.*

Intuition sets `LIF_SYNCALWAYS` while it opens a screen and clears it after `compose.task` has been created. If the task cannot be created, the bit stays, and every drawing call composes for itself. The system stays usable, but each small `RectFill()` should then cost a full composition.

### The Damage List

Rectangles are merged while they are added. Two rectangles become one if the surrounding rectangle has at most 16,384 pixels, or at most 1.5 times the pixels of both together. Rectangles that still overlap are cut, so that no pixel is composed twice.[^damage]

So many small changes close together cost one operation, while a clock at the left edge and a meter at the right edge stay two small ones.

Three pairs of rectangles under this rule:

<img src="assets/damage_merge_rule.svg" width="980" alt="Three pairs of damaged rectangles to scale. Two small rectangles whose surrounding rectangle of 120 by 100 pixels stays below 16,384 pixels are merged. Two large neighbors of 20,000 and 15,000 pixels are merged because their surrounding rectangle of 43,200 pixels is below 1.5 times their sum. Two rectangles of 2,400 pixels at a distance, with 25,200 pixels around them, stay two.">

*In a) the first limit applies, in b) the second one. The dashed square in a) is the size of the first limit. The rectangles are examples computed from the rule, not observed lists.*[^mergepic]

---

## Phase 3: The Rhythm of compose.task

There is one `compose.task` for each composited screen, with priority 1. Its loop is short:[^loop]

1. Compose whatever is damaged.
2. Send a request to timer.device for 1/60 second.
3. Wait for the timer or for the signal to quit.

In step 1, before it takes the first rectangle, the task calls `WaitTOF()` if vertical synchronization is on. This is the attribute `GUIA_VSyncCompose`.

`GUIA_VSyncCompose` is one of Intuition's GUI attributes, the settings behind the GUI preferences of the user. The header lists it as readable and settable for a screen and globally, with `GetGUIAttrs()` and `SetGUIAttrs()`, and asks programs to have "a good reason" before they touch such attributes. It was on in both test systems as installed. Which gadget of the preferences editor stands for it was not looked up, and for the test below it was switched off by another route, so `SetGUIAttrs()` with this tag is untried. A program should leave it alone: it is the user's setting for all windows, and a program that needs every picture has a better way, [a screen of its own without compositing](fullscreen_and_frame_loop.md).[^vsync]

The task wakes up 60 times per second even when nothing changes; it then finds an empty list and goes back to sleep. The value 60 is a constant of Intuition, not the refresh rate of the monitor. Private Intuition calls can change it; no preferences program for it is known here.

### Why This Gives 30 Updates per Second

<img src="assets/compose_task_rhythm.svg" width="980" alt="Timing of compose.task over 100 ms: at 50 Hz composition and the 16.7 ms timer fit into one frame and give 50 updates per second; at 60 Hz the timer ends just after a blank and the task waits for the next one, 30 updates; at 75 Hz every second blank is lost, 37.5 updates">

*Look at the 60 Hz row: the timer starts after the composition, so it ends just after a vertical blank, and the task sleeps until the one after that. The width of the composition is not to scale.*[^rhythm]

The measurement confirms the row for 60 Hz. With the synchronization switched off, the rate doubles:

| Setting | Updates of the screen | Interval, median |
|---|---|---|
| Vertical synchronization on, 54.28 | 45 in 1.5 s | 33.3 ms |
| The same, 54.26 | 45 in 1.5 s | 33.4 ms |
| Off, 54.28 | 89 in 1.5 s | 16.8 ms |

A real card should not do better, because the rule lies in the loop and not in the speed. Its composition takes longer than that of the emulator, which is nearly free.

A frame of 20.0 ms leaves room for both waits, a frame of 13.3 ms does not. For other refresh rates the loop therefore predicts, without a measurement to back it:

| Monitor | Frame | Updates |
|---|---|---|
| 50 Hz | 20.0 ms | 50 per second, if composing takes less than 3.3 ms |
| 60 Hz | 16.7 ms | 30 per second |
| 75 Hz | 13.3 ms | 37.5 per second |

A 50 Hz mode can look smoother in windowed video than a 60 Hz mode.

### Latency

How long does a single change take? From the return of `RectFill()` to the changed pixel in the screen bitmap, 60 trials at random moments gave:[^latency]

| | Minimum | Quartile | Median | Quartile | Maximum |
|---|---|---|---|---|---|
| 54.28 | 17.7 ms | 20.9 ms | 25.0 ms | 29.1 ms | 33.1 ms |
| 54.26 | 5.3 ms | 19.9 ms | 24.8 ms | 29.5 ms | 46.1 ms |

A typical change needs 25 ms. Under load a round can be missed, and the scan-out comes on top.

---

## Phase 4: Composition and Copy

For each damaged rectangle the task blends the layers from back to front into a back buffer of screen size, then copies the rectangle with `BltBitMap()` into the screen bitmap.[^compose]

**There is no page flip.** The screen bitmap stays the same, and the display engine reads it while the copy runs. Vertical synchronization means only that the task starts after a vertical blank. If all copies are done before the beam reaches them, there is no tearing. With a large damaged area, or many rectangles, we expect that the later copies can be overtaken.

The back buffer costs memory: 1920 × 1080 with 32 bits needs 8 MiB per screen. The option `GUIA_ShareComposeBitMap` lets screens share one; it was off on both test systems. If neither the shared back buffer nor a temporary one can be allocated, the task composes directly into the visible bitmap. The picture is right in the end, but you should see it being built, as flicker.

Finally, **the task takes no layer locks**. With the settings of the test systems it asks only for the shared "compose lock" and does not wait for it: if it is taken, the damage stays in the list for the next round. This has a visible effect.

### Half-Finished Pictures

A program locked its layer, filled the left half of the window, waited, filled the right half, and unlocked:

```text
left half visible 10 to 33 ms after it was drawn, right half still old
right half visible 33 to 34 ms after it was drawn
```

`LockLayer()` protects a layer against other tasks that draw or move it. **It does not hold back the compositor.** Holding the lock of another window, or `LockLayerInfo()`, did not delay the update either.[^half]

```mermaid
sequenceDiagram
    participant P as Program
    participant S as Window surface
    participant T as compose.task
    participant F as Screen bitmap
    alt drawn in two steps under a lock
        P->>S: LockLayer()
        activate S
        P->>S: RectFill(), left half
        T->>S: read, without asking for the layer lock
        T->>F: BltBitMap()
        Note over F: left half new,<br/>right half old
        P->>S: RectFill(), right half
        P->>S: UnlockLayer()
        deactivate S
        T->>S: read in the next round
        T->>F: BltBitMap()
        Note over F: complete
    else prepared off-screen
        P->>P: draw off-screen
        P->>S: one BltBitMapRastPort()
        T->>S: read
        T->>F: BltBitMap()
        Note over F: complete at once
    end
```

The bar is the time in which the program holds the layer lock. The back buffer is left out. The upper half is what was measured, the lower half follows from the same mechanism.

So a window that is erased and then drawn again in many steps can flicker, even with a surface of its own. The solution is the old one: draw into an off-screen bitmap and transfer it with a single call.

### Two Windows at Once

Two windows drawn directly after each other appeared in the same round, less than 0.1 ms apart, in all 16 trials. There is no guarantee: if the round starts between the two calls, they are 33 ms apart.

---

## Phase 5: Scan-Out and Pointer

The display engine of the card reads the screen bitmap line by line. A change of the *bitmap*, when another screen comes to the front or a game shows a second buffer of its screen, is a register write by the chip driver and independent of `compose.task`; see [RadeonHD and RadeonRX](radeon_hd_and_rx_drivers.md#display-interrupts-power). The call with which a game does that, `ChangeScreenBuffer()`, and what is known about it on graphics cards, is in [Full Screen and Frame Loop](fullscreen_and_frame_loop.md#flip-allocscreenbuffer-and-changescreenbuffer).

The mouse pointer is not part of the composition. It is a separate layer of the display engine, and the driver sets position and image by registers ([Graphics Drivers](graphics_drivers.md#boardinfo-the-real-interface)). In the screen bitmap no pixel differs under the pointer. That is why it moves smoothly at the full refresh rate, while windows follow at the rate of `compose.task`, half of it at 60 Hz.

It is also why **a moving pointer does not show that the graphics system is alive**. If `compose.task` or the GPU hangs, input.device can still move the pointer.[^pointer]

### Moving a Window

`MoveWindow()` only puts a request in a queue. It returned after less than 0.1 ms, and the window was at its new place 57 to 101 ms later in eight trials on 54.28, 27 to 105 ms in four on 54.26. The frequent value of 100 ms suggests that Intuition does the work with the next input event, and that without mouse or keyboard this is the regular tick, ten times per second.[^move]

While the user drags a window or another gadget, Intuition raises `compose.task` to priority 21, one above input.device, and restores the normal value at the end.

---

## What Can Stop the Screen

| Cause | What is seen |
|---|---|
| A busy task with priority 2 or higher | Nothing is updated; the pointer moves. No update came in 200 ms, and all was normal again after returning to priority 0 |
| A hung GPU | The same, permanently; see [RadeonHD and RadeonRX](radeon_hd_and_rx_drivers.md#when-the-gpu-hangs) |
| A task that keeps the compose lock | Damage is collected, not shown |
| A crash inside a drawing call | That program stops; if it held a graphics lock, all |
| `Forbid()` for a long time | Everything except interrupts stops |

Only the first line was provoked; the others follow from the code and the mechanism.[^stop] It is also the easiest mistake. Priority 1 is low: a video player that "needs" priority 5 and polls instead of waiting blocks its own output. The rule that this article shares with [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md): a thread may sit above `compose.task` only if it runs for a moment and then waits, as the thread that feeds the sound card does; the threads that decode and draw stay at 0 or below.

---

## Choosing a Technique

| Goal | Do | Do not |
|---|---|---|
| Animation in a window | Draw at most once per frame and sleep on a timer in between. `WaitTOF()` also sleeps, but it is a wait, not a clock | Draw as fast as possible: most pictures are never seen |
| No flicker | Off-screen bitmap, then one `BltBitMapRastPort()` | Rely on `LockLayer()` |
| 60 pictures per second | Own screen with `SA_Compositing` FALSE, picture transferred after `WaitTOF()`: [Full Screen and Frame Loop](fullscreen_and_frame_loop.md) | A window on a composited 60 Hz screen |
| Know when a picture is visible | Not possible exactly; count on up to two frames | Read the screen bitmap |
| Background computation | Priority 0 or lower | Priority above 1 without waiting |

---

## Example: Measuring the Rate of the Compositor

The program opens a composited screen for one second, fills a window as fast as possible, and counts how often the screen bitmap changes. Link with `-lauto`.

```c
#include <proto/exec.h>
#include <proto/graphics.h>
#include <proto/intuition.h>
#include <proto/timer.h>
#include <graphics/clip.h>
#include <stdio.h>

struct TimerIFace *ITimer;              /* defined here: not opened by -lauto */

static uint32 now_us(void)
{
    struct EClockVal e;
    uint32 freq = ITimer->ReadEClock(&e);
    uint64 ticks = ((uint64)e.ev_hi << 32) | e.ev_lo;

    /* Seconds and the rest apart: ticks * 1000000 would overflow 64 bits
       after some days of uptime.  The uint32 wraps; differences stay right. */
    return (uint32)(ticks / freq * 1000000ULL + ticks % freq * 1000000ULL / freq);
}

static void measure(struct Screen *scr, struct Window *win)
{
    struct RastPort front;              /* the screen bitmap, without layer */
    int x = win->LeftEdge + 50, y = win->TopEdge + 50;
    uint32 fills = 0, updates = 0, start = now_us(), last;

    IGraphics->InitRastPort(&front);
    front.BitMap = scr->RastPort.BitMap;
    last = IGraphics->ReadPixelColor(&front, x, y);

    while (now_us() - start < 1000000) {
        IGraphics->SetRPAttrs(win->RPort, RPTAG_APenColor,
                              0xFF400000 | (++fills & 0xFFFF), TAG_DONE);
        IGraphics->RectFill(win->RPort, 0, 0, 99, 99);
        uint32 c = IGraphics->ReadPixelColor(&front, x, y);
        if (c != last) { updates++; last = c; }
    }
    printf("%lu fills, %lu updates of the screen in 1 s\n", fills, updates);
}

int main(void)
{
    int rc = 20;
    struct MsgPort *port = IExec->AllocSysObject(ASOT_PORT, NULL);
    struct IORequest *req = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
        ASOIOR_ReplyPort, port, ASOIOR_Size, sizeof(struct TimeRequest), TAG_DONE);

    if (port != NULL && req != NULL &&
        IExec->OpenDevice("timer.device", UNIT_MICROHZ, req, 0) == 0) {
        ITimer = (struct TimerIFace *)IExec->GetInterface(
            (struct Library *)req->io_Device, "main", 1, NULL);
        struct Screen *scr = IIntuition->OpenScreenTags(NULL,
            SA_LikeWorkbench, TRUE, SA_Compositing, TRUE,
            SA_Title, "Compositor rate", TAG_DONE);
        struct Window *win = NULL;
        if (scr != NULL)
            win = IIntuition->OpenWindowTags(NULL, WA_CustomScreen, scr,
                WA_Left, 100, WA_Top, 100, WA_InnerWidth, 100,
                WA_InnerHeight, 100, WA_Borderless, TRUE, TAG_DONE);
        if (ITimer != NULL && win != NULL) {
            if (win->WLayer->BitMap == NULL ||
                win->WLayer->BitMap == scr->RastPort.BitMap)
                printf("no window surface: compositing is not active\n");
            measure(scr, win);
            rc = 0;
        }
        if (win != NULL) IIntuition->CloseWindow(win);
        if (scr != NULL) IIntuition->CloseScreen(scr);
        if (ITimer != NULL) IExec->DropInterface((struct Interface *)ITimer);
        IExec->CloseDevice(req);
    }
    if (req != NULL) IExec->FreeSysObject(ASOT_IOREQUEST, req);
    if (port != NULL) IExec->FreeSysObject(ASOT_PORT, port);
    return rc;
}
```

The first line of output comes from intuition.library 54.28, the second from 54.26:[^example]

```text
246441 fills, 29 updates of the screen in 1 s
187099 fills, 29 updates of the screen in 1 s
```

On an emulated Pegasos II and Sam460ex, where the CPU composes in software, the program counted 12 updates. The rule of two frames holds only when the composition itself is short.

On a real machine the program shows two things at once: whether the rule of two frames applies there too, and how many fills the GPU accepts. Reading the screen bitmap directly is slow on real cards and allowed here only as a measurement.

---

## Best Practices

1. Draw into an off-screen bitmap and copy once per frame.
2. Do not draw more often than the monitor shows pictures; the rest is never seen.
3. Wait with `WaitTOF()` or timer.device, never in a polling loop.
4. Keep busy work at priority 0 or below. From priority 2 on a busy task stops the desktop.
5. Use an own screen without compositing for 60 pictures per second; [Full Screen and Frame Loop](fullscreen_and_frame_loop.md) shows how.
6. Do not treat a lock on the layer as protection against the compositor.
7. Test on screens with and without compositing.

---

## Pitfalls and Antipatterns

### Erase, Then Draw

```c fragment
/* Wrong: a round of the compositor can start between the two calls. */
IGraphics->RectFill(win->RPort, 0, 0, w - 1, h - 1);   /* background */
draw_objects(win->RPort);
```

```c fragment
/* Right: the window gets the finished picture in one operation. */
IGraphics->RectFill(&off, 0, 0, w - 1, h - 1);         /* off-screen RastPort */
draw_objects(&off);
IGraphics->BltBitMapRastPort(off.BitMap, 0, 0, win->RPort, 0, 0, w, h, 0xC0);
```

### Waiting for the Vertical Blank to Avoid Tearing

```c fragment
/* Useless against tearing: synchronizes the drawing into the surface,
   not the copy to the screen. */
IGraphics->WaitTOF();
IGraphics->RectFill(win->RPort, 0, 0, w - 1, h - 1);
```

In a composited window `WaitTOF()` does nothing against tearing. As a pace for the loop it worked here: on the emulated X5000 it returned every 16.7 ms. That is one emulated card at 60 Hz; what the call waits for with other drivers is not established, so it is a wait, not a clock. Take the time from `ReadEClock()` and prefer a timer in a window, as [Full Screen and Frame Loop](fullscreen_and_frame_loop.md#the-vertical-blank-on-a-graphics-card) prescribes. Program and compositor wake up at the same vertical blank. Which one comes first depends on priorities, and by default `compose.task` has the higher one, so the new picture waits for the next round.

On a screen **without** compositing the same two lines are the classic method and do help: the fill goes into the visible bitmap right after the blank. Whether the result is free of tearing depends on how fast the card finishes, which was not measured; and what `WaitTOF()` waits for with each driver is only partly known. Both questions are treated in [Getting the Picture to the Monitor](fullscreen_and_frame_loop.md#getting-the-picture-to-the-monitor) and [The Vertical Blank on a Graphics Card](fullscreen_and_frame_loop.md#the-vertical-blank-on-a-graphics-card).

### The Player That Blocks Its Own Output

```c fragment
/* Wrong: a polling loop above priority 1. compose.task never runs. */
IExec->SetTaskPri(IExec->FindTask(NULL), 5);
while (running)
    if (time_for_next_picture()) show_picture();
```

```c fragment
/* Right: the same priority does no harm if the task sleeps between pictures. */
while (running) {
    IExec->Wait(1UL << timer_port->mp_SigBit);
    IExec->GetMsg(timer_port);
    show_picture();
    start_timer_for_next_picture();
}
```

`compose.task` has priority 1. Whoever computes at a higher priority without waiting stops the picture, also his own; see [What Can Stop the Screen](#what-can-stop-the-screen).

### Testing Without Compositing

Compositing is a user setting. On a screen without it there is no `compose.task` and no surface, and drawing is visible after less than 0.1 ms.[^nocomp] A program that was tested only there can flicker on other systems, and the reverse. Test both; `SA_Compositing` selects the mode for a screen of your own.

---

## Compared with AmigaOS 3.x

On 3.x drawing was visible when the call returned, and `WaitTOF()` before drawing was the way to a clean picture. Both are wrong in a composited window.

The gain is on the other side: a window can be moved, covered and uncovered without any work for the program, because its surface stays complete.

---

## Compared with Other Systems

The table compares the path of one window. Descriptions of the other systems follow their public documentation:[^others]

| | AmigaOS 4.1 | Linux, Wayland | Windows |
|---|---|---|---|
| Who combines the windows | `compose.task`, one per composited screen | compositor process | Desktop Window Manager |
| What it reads | the surface, while the program may draw into it | the last committed buffer | an off-screen surface to which the drawing is redirected, or the buffers of a swap chain |
| Clock for programs | timer.device; `WaitTOF()` only as a wait, 16.7 ms apart on the one emulated card measured | frame callback | `DwmFlush()`, waitable swap chain |
| Way past the compositor | [own screen, `SA_Compositing` FALSE](fullscreen_and_frame_loop.md) | up to the compositor | independent flip |

A Wayland client commits a finished buffer, and the compositor shows only committed buffers. Here the compositor reads the same surface that the program draws into, at any moment. There is no commit, no frame callback and no presentation time.

---

## FAQ

**Why does my animation run at 30 pictures per second?** Because `compose.task` needs two frames of a 60 Hz display for each round, see [Why This Gives 30 Updates per Second](#why-this-gives-30-updates-per-second).

**Can I ask the compositor to run now?** No public call is known here. The rate can be changed only by private calls of Intuition.

---

## What Is Not Known

- The rate on real cards. The loop is the same code, but no measurement from a real board was available.
- Which operations take the compose lock exclusively, apart from changes to the layers themselves.
- Whether the private rate setting is used by any system program.

---

## References

- intuition.library 54.28 (symbols and disassembly), graphics.library 54.248 with layers.library 54.12
- SDK 54.25: `graphics/layers.h`, `graphics/clip.h`, `intuition/gui.h`, `intuition/screens.h`
- SDK autodocs: `graphics.doc` (`WaitTOF`, `BltBitMapRastPort`), `layers.doc` (`LockLayer`, `LockLayerInfo`)
- x5000-emu, `docs/amigaos-compositing.md` §1–3 (the command stream of one composition; it calls the compositor a part of graphics.library, which the symbols of intuition.library contradict)

## See Also

- [Full Screen and Frame Loop](fullscreen_and_frame_loop.md) — the way past the compositor: own screen, vertical blank, complete program
- [Compositing](compositing.md) — surfaces, masks, opaqueness, `CompositeTags()`
- [Graphics Stack](graphics_stack.md) — the layers below `RectFill()`
- [RadeonHD and RadeonRX](radeon_hd_and_rx_drivers.md) — what happens when the GPU does not answer
- [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md) — priorities
- [timer.device](../09_devices/timer_device.md) — the clock behind the rhythm
- [Intuition on OS 4](../08_gui/intuition_os4.md)

[^measured]: The program is the example in this article. The code was read in 54.28 and 54.248. All measurements here come from the emulated X5000 with an emulated card at 60 Hz, on intuition.library 54.28 with graphics.library 54.248 and on 54.26 with 54.226. No value from a real card was available.
[^path]: Disassembly of intuition.library 54.28, `ComposeTask` 0x01056BCC and `Compose` 0x0102D110, and of graphics.library 54.248, 0x010CC304; times measured.
[^hook]: `graphics/layers.h` for tags and message; intuition.library 54.28, `ComposeHookFunction` 0x01030894. The names of the compositor's functions are in the symbol table of that module.
[^flags]: Names and values from `graphics/layers.h`, where they are "System private"; effects from the disassembly of graphics.library 54.248, 0x010CC304. The value 0x8C00 was read from a screen. `LCM_COMPOSE`: 0x010CC410, read, not measured. `LIF_SYNCALWAYS` during the opening of a screen: intuition.library 54.28, 0x0105E934; the cost of permanent synchronous composition is our conclusion.
[^damage]: intuition.library 54.28, `AddRectToDamageSet` 0x0102C584.
[^loop]: Disassembly of intuition.library 54.28, 0x01056BCC; the priority was read on the running system. `GUIA_VSyncCompose` is in `intuition/gui.h`; it was on, and `GUIA_ShareComposeBitMap` off, on both systems.
[^vsync]: `intuition/gui.h`: the comment at the head of the attribute list and the entry of `GUIA_VSyncCompose` with its applicability marks; the state on the test systems was read, see the note on the loop.
[^rhythm]: The loop comes from the disassembly of intuition.library 54.28. The 60 Hz row agrees with the measurement; the rows for 50 and 75 Hz are calculated from the loop. For the row "Off" of the table the private flag of the test program's own screen was cleared.
[^latency]: Emulated card. A second run gave the same medians, but a maximum of 52 ms on 54.28 and 41 ms on 54.26.
[^compose]: Disassembly of intuition.library 54.28, 0x0102D110 to 0x0102DE9C; direct composition without a buffer: 0x0102E6B0; compose lock: 0x0102D35C. `GUIA_ShareComposeBitMap`: `intuition/gui.h`. Tearing and flicker are conclusions from the code; they were not observed.
[^half]: Six trials on each of the two systems.
[^pointer]: The screen bitmap was read under the pointer. That the pointer survives a hang is our conclusion from the way input.device drives it.
[^move]: The explanation by the regular tick is our conclusion. The priority change: intuition.library 54.28, `startGadget` 0x010633A8 and `dGadget` 0x0106382C.
[^stop]: Busy task: measured. Compose lock: disassembly. The GPU, the crash and `Forbid()`: concluded.
[^example]: The numbers of fills say something about the emulator only. The 12 updates were counted on emulated machines, too, and are no value for real boards. The advice in the table under "Choosing a Technique" is concluded from the measurements.
[^nocomp]: Measured on 54.28 with special effects switched off. The order of wake-ups in the paragraph above is concluded from the priorities.
[^others]: Wayland protocol, [`wl_surface`](https://wayland.app/protocols/wayland) (`commit`, `frame`), and [linux-dmabuf](https://wayland.app/protocols/linux-dmabuf-v1), where direct scan-out is a choice of the compositor; Microsoft, [Desktop Window Manager](https://learn.microsoft.com/en-us/windows/win32/dwm/dwm-overview), [`DwmFlush()`](https://learn.microsoft.com/en-us/windows/win32/api/dwmapi/nf-dwmapi-dwmflush), [flip model and independent flip](https://learn.microsoft.com/en-us/windows/win32/direct3ddxgi/for-best-performance--use-dxgi-flip-model), [waitable swap chains](https://learn.microsoft.com/en-us/windows/uwp/gaming/reduce-latency-with-dxgi-1-3-swap-chains).
[^mergepic]: The two limits are those of `AddRectToDamageSet` in intuition.library 54.28, as in the paragraph above; sizes and positions of the six rectangles were chosen for the picture.
