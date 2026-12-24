[← Home](../README.md) · [Graphics](README.md)

# Window to Screen — One Frame from RectFill() to the Monitor

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE with compositing; code read in intuition.library 54.28 and graphics.library 54.248, measured there and on 54.26 / 54.226

## Overview

A program filled a small window without a pause: 246,000 times in one second. The visible screen changed 29 times. Not 60, although the display ran at 60 Hz and `WaitTOF()` returned every 16.7 ms [Live, emulated card].

The reason is not a slow graphics processing unit (GPU). A composited screen has a task of its own, `compose.task`, that copies window contents to the screen at a pace it sets itself. In the default setting it waits twice in each round: once for a timer of 1/60 second, then for the next vertical blank. On a 60 Hz display the two waits do not fit into one frame, so it takes two.

This article follows one drawing call through that machinery: which step runs in which task, which locks are involved, and why a half-finished picture can become visible. The composition itself, with its operators and surfaces, is in [Compositing](compositing.md); the libraries on the way are in [Graphics Stack](graphics_stack.md).

---

## The Whole Path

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

| Phase | Runs in | Lock | Typical time |
|---|---|---|---|
| 1. Draw into the surface | The program | Its own layer | Immediately, queued on the GPU |
| 2. Record the damage | The program | Semaphore of the damage list | Immediately |
| 3. Wait for a round | `compose.task` | None | 0 to about 33 ms |
| 4. Compose and copy | `compose.task` | "Compose lock", shared | Per rectangle |
| 5. Scan out | Display engine | None | Up to one frame |

[RE: intuition.library 54.28, `ComposeTask` 0x01056BCC, `Compose` 0x0102D110; graphics.library 54.248, 0x010CC304] [Live]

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

Intuition installs this hook when it opens a composited screen, with the tags `LAYERINFO_ComposeHook` and `LAYERINFO_ComposeLock` [SDK graphics/layers.h] [RE: intuition.library 54.28, `ComposeHookFunction` 0x01030894]. **The compositor is a part of intuition.library**, not of graphics.library: the names of its functions are in the symbol table of the module. The graphics library supplies `CompositeTags()` and `BltBitMap()`.

### Now or later?

The bits in `Layer_Info.Flags` decide what the layer code asks for:

| Flag | Value | Effect |
|---|---|---|
| `LIF_OFFSCREEN` | 0x0400 | Layers have surfaces; without it there is no hook call |
| `LIF_SYNCCOMPOSE` | 0x0800 | Composition inside the calling task is allowed |
| `LIF_SYNCALWAYS` | 0x1000 | Together with `LIF_SYNCCOMPOSE`: always compose inside the calling task |
| `LIF_COLLECTONLY` | 0x2000 | Only collect damage |
| `LIF_IGNORE` | 0x4000 | Do nothing |

[SDK graphics/layers.h: names and values, "System private"] [RE: graphics.library 54.248, 0x010CC304: effects]

A composited screen had the value 0x8C00: surfaces, and synchronous composition allowed but not forced; the remaining bit is `LIF_OPTIMIZE`, 0x8000 [Live]. With this value there are two cases:

- **Ordinary drawing** sends `LCM_DAMAGE`. The program pays for adding a rectangle to a list, no more.
- **A layer operation by a task that has locked the `Layer_Info` and all layers** sends `LCM_COMPOSE`. The composition runs at once, in the task that moves or resizes the layer [RE: graphics.library 54.248, 0x010CC410; not measured separately].

Intuition sets `LIF_SYNCALWAYS` while it opens a screen and clears it after `compose.task` has been created. If the task cannot be created, the bit stays, and every drawing call composes for itself [RE: intuition.library 54.28, 0x0105E934]. The system stays usable, but each small `RectFill()` then costs a full composition [Inferred].

### The damage list

Rectangles are merged while they are added. Two rectangles become one if the surrounding rectangle has at most 16,384 pixels, or at most 1.5 times the pixels of both together. Rectangles that still overlap are cut, so that no pixel is composed twice [RE: intuition.library 54.28, `AddRectToDamageSet` 0x0102C584].

The consequence: many small changes close together cost one operation; a clock at the left edge and a meter at the right edge stay two small ones.

---

## Phase 3: The Rhythm of compose.task

There is one `compose.task` for each composited screen [RE], with priority 1 [Live]. Its loop is short [RE: intuition.library 54.28, 0x01056BCC]:

1. Compose whatever is damaged.
2. Send a request to timer.device for 1/60 second.
3. Wait for the timer or for the signal to quit.

The task wakes up 60 times per second even when nothing changes; it then finds an empty list and goes back to sleep. The value 60 is a constant of Intuition, not the refresh rate of the monitor. Private Intuition calls can change it; no preferences program for it is known here.

In step 1, before it takes the first rectangle, the task calls `WaitTOF()` if vertical synchronization is on. It is the attribute `GUIA_VSyncCompose`, which was on in both test systems [SDK intuition/gui.h] [Live].

### Why this gives 30 updates per second

<img src="assets/compose_task_rhythm.svg" width="980" alt="Timing of compose.task over 100 ms: at 50 Hz composition and the 16.7 ms timer fit into one frame and give 50 updates per second; at 60 Hz the timer ends just after a blank and the task waits for the next one, 30 updates; at 75 Hz every second blank is lost, 37.5 updates">

*Loop: [RE: intuition.library 54.28]. The row for 60 Hz agrees with the measurement below [Live, emulated card]; the rows for 50 and 75 Hz are [Inferred] from the loop. The width of the composition is not measured and not to scale.*

The timer starts after the composition, so at 60 Hz it ends just *after* the next vertical blank. `WaitTOF()` then waits for the one after that. A frame of 20.0 ms leaves room for both waits, a frame of 13.3 ms does not.

| Setting | Updates of the screen | Interval, median |
|---|---|---|
| Vertical synchronization on, 54.28 | 45 in 1.5 s | 33.3 ms |
| The same, 54.26 | 45 in 1.5 s | 33.4 ms |
| Off, 54.28 | 89 in 1.5 s | 16.8 ms |

[Live: an emulated card with 60 Hz; for the last row the private flag of the test's own screen was cleared] The emulator gives exact 60 Hz and nearly free composition. On a real card the composition takes longer, which makes the first case no better: the rule is in the loop, not in the speed.

For other refresh rates the same loop predicts [Inferred, not measured]:

| Monitor | Frame | Updates |
|---|---|---|
| 50 Hz | 20.0 ms | 50 per second, if composing takes less than 3.3 ms |
| 60 Hz | 16.7 ms | 30 per second |
| 75 Hz | 13.3 ms | 37.5 per second |

A 50 Hz mode can therefore look smoother in windowed video than a 60 Hz mode.

### Latency

The time from the return of `RectFill()` to the changed pixel in the screen bitmap, 60 trials at random moments:

| | Minimum | Quartile | Median | Quartile | Maximum |
|---|---|---|---|---|---|
| 54.28 | 17.7 ms | 20.9 ms | 25.0 ms | 29.1 ms | 33.1 ms |
| 54.26 | 5.3 ms | 19.9 ms | 24.8 ms | 29.5 ms | 46.1 ms |

[Live, emulated card] A second run gave the same medians, but a maximum of 52 ms on 54.28 and 41 ms on 54.26: under load a round can be missed. The scan-out comes on top.

---

## Phase 4: Composition and Copy

For each damaged rectangle the task blends the layers from back to front into a back buffer of screen size, then copies the rectangle with `BltBitMap()` into the screen bitmap [RE: intuition.library 54.28, 0x0102D110 to 0x0102DE9C]. Three details matter.

**There is no page flip.** The screen bitmap stays the same; the display engine reads it while the copy runs. Vertical synchronization means only that the task starts after a vertical blank. If all copies are done before the beam reaches them, there is no tearing. With a large damaged area, or many rectangles, the later copies can be overtaken [Inferred].

**The back buffer costs memory.** 1920 × 1080 with 32 bits needs 8 MiB per screen. The option `GUIA_ShareComposeBitMap` lets screens share one [SDK intuition/gui.h]; it was off in both systems [Live]. If neither the shared back buffer nor a temporary one can be allocated, the task composes directly into the visible bitmap [RE: intuition.library 54.28, 0x0102E6B0]. The picture is right in the end, but the building of it is visible as flicker [Inferred].

**The task takes no layer locks.** In the default setting it asks only for the shared "compose lock" and does not wait for it: if it is taken, the damage stays in the list for the next round [RE: 0x0102D35C]. The next section shows the effect.

### Half-finished pictures

A program locked its layer, filled the left half of the window, waited, filled the right half, and unlocked:

```text
left half visible 10 to 33 ms after it was drawn, right half still old
right half visible 33 to 34 ms after it was drawn
```

[Live: both systems, six trials each] `LockLayer()` protects a layer against other tasks that draw or move it. **It does not hold back the compositor.** Holding the lock of another window, or `LockLayerInfo()`, did not delay the update either [Live].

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

The bar is the time in which the program holds the layer lock. The back buffer is left out. The upper half follows the measurement above; the lower half is [Inferred] from the same mechanism.

So a window that is erased and then drawn again in many steps can flicker, even with a surface of its own. The solution is the old one: draw into an off-screen bitmap and transfer it with a single call.

### Two windows at once

Two windows drawn directly after each other appeared in the same round, less than 0.1 ms apart, in all 16 trials [Live, emulated card, both systems]. There is no guarantee: if the round starts between the two calls, they are 33 ms apart.

---

## Phase 5: Scan-Out and Pointer

The display engine of the card reads the screen bitmap line by line. A change of the *bitmap*, when screens change or a game flips buffers, is a register write by the chip driver and independent of `compose.task`; see [RadeonHD and RadeonRX](radeon_hd_and_rx_drivers.md#display-interrupts-power).

The mouse pointer is not part of the composition. It is a separate layer of the display engine; the driver sets position and image by registers ([Graphics Drivers](graphics_drivers.md#boardinfo-the-real-interface)). In the screen bitmap no pixel differed under the pointer [Live, emulated card]. Two things follow:

- The pointer moves smoothly at the full refresh rate, windows follow at the rate of `compose.task`: half of it at 60 Hz.
- **A moving pointer does not show that the graphics system is alive.** If `compose.task` or the GPU hangs, the pointer can still move, because input.device updates it [Inferred].

### Moving a window

`MoveWindow()` only puts a request in a queue. It returned after less than 0.1 ms, and the window was at its new place 57 to 101 ms later in eight trials on 54.28, 27 to 105 ms in four on 54.26 [Live, emulated card]. The frequent value of 100 ms suggests that Intuition does the work with the next input event, and that without mouse or keyboard this is the regular tick, ten times per second [Inferred].

While the user drags a window or another gadget, Intuition raises `compose.task` to priority 21, one above input.device, and restores the normal value at the end [RE: intuition.library 54.28, `startGadget` 0x010633A8, `dGadget` 0x0106382C].

---

## What Can Stop the Screen

| Cause | What is seen | Evidence |
|---|---|---|
| A busy task with priority 2 or higher | Nothing is updated; the pointer moves | [Live]: no update in 200 ms, normal again after returning to priority 0 |
| A hung GPU | The same, permanently | [Inferred]: see [RadeonHD and RadeonRX](radeon_hd_and_rx_drivers.md#what-a-lock-costs-and-what-a-hang-does) |
| A task that keeps the compose lock | Damage is collected, not shown | [RE] |
| A crash inside a drawing call | That program stops; if it held a graphics lock, all | [Inferred] |
| `Forbid()` for a long time | Everything except interrupts | [Inferred] |

The first line is the easiest mistake. Priority 1 is low: a video player that "needs" priority 5 and polls instead of waiting blocks its own output.

---

## Example: Measuring the Rate of the Compositor

The program opens a composited screen for one second, fills a window as fast as possible, and counts how often the screen bitmap changes. Link with `-lauto`. It was run on both test systems.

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
    return (uint32)(ticks * 1000000ULL / freq);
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

Output on 54.28 and on 54.26 [Live, emulated card]:

```text
246441 fills, 29 updates of the screen in 1 s
187099 fills, 29 updates of the screen in 1 s
```

On the emulated Pegasos II and Sam460ex, where the CPU composes in software, the program counted 12 updates [Live, emulated: not a value for real boards]. The rule of two frames therefore holds only when the composition itself is short [Inferred].

On a real machine the program shows two things at once: whether the rule of two frames applies there too, and how many fills the GPU accepts. Reading the screen bitmap directly is slow on real cards and allowed here only as a measurement.

---

## When to Use What

| Goal | Do | Do not |
|---|---|---|
| Animation in a window | Draw at most once per frame, `WaitTOF()` or a timer in between | Draw as fast as possible: most pictures are never seen |
| No flicker | Off-screen bitmap, then one `BltBitMapRastPort()` | Rely on `LockLayer()` |
| 60 pictures per second | Own screen with own buffers, `SA_Compositing` FALSE | A window on a composited 60 Hz screen |
| Know when a picture is visible | Not possible exactly; count on up to two frames | Read the screen bitmap |
| Background computation | Priority 0 or lower | Priority above 1 without waiting |

[Inferred: from the measurements above]

---

## Pitfalls

### Erase, then draw

```c fragment
/* Fragment: a round of the compositor can start between the two calls. */
IGraphics->RectFill(win->RPort, 0, 0, w - 1, h - 1);   /* background */
draw_objects(win->RPort);
```

```c fragment
/* Fragment: the window gets the finished picture in one operation. */
IGraphics->RectFill(&off, 0, 0, w - 1, h - 1);         /* off-screen RastPort */
draw_objects(&off);
IGraphics->BltBitMapRastPort(off.BitMap, 0, 0, win->RPort, 0, 0, w, h, 0xC0);
```

### Waiting for the vertical blank to avoid tearing

```c fragment
/* Fragment: synchronizes the drawing into the surface, not the copy to the screen. */
IGraphics->WaitTOF();
IGraphics->RectFill(win->RPort, 0, 0, w - 1, h - 1);
```

In a composited window `WaitTOF()` is useful as a clock, not against tearing. Program and compositor wake up at the same vertical blank; which one comes first depends on priorities, and by default `compose.task` has the higher one. The new picture then waits for the next round [Inferred].

### Testing without compositing

Compositing is a user setting. On a screen without it there is no `compose.task` and no surface, and drawing was visible after less than 0.1 ms [Live, 54.28 with special effects switched off]. A program that was tested only there can flicker on other systems, and the reverse. Test both; `SA_Compositing` selects the mode for a screen of your own.

### What a 3.x programmer will get wrong

On 3.x drawing was visible when the call returned, and `WaitTOF()` before drawing was the way to a clean picture. Both are wrong in a composited window.

### What a Linux programmer will get wrong

A Wayland client commits a finished buffer, and the compositor shows only committed buffers. Here the compositor reads the same surface that the program draws into, at any moment. There is no commit, no frame callback and no presentation time.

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

- [Compositing](compositing.md) — surfaces, masks, opaqueness, `CompositeTags()`
- [Graphics Stack](graphics_stack.md) — the layers below `RectFill()`
- [RadeonHD and RadeonRX](radeon_hd_and_rx_drivers.md) — what happens when the GPU does not answer
- [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md) — priorities
- [timer.device](../09_devices/timer_device.md) — the clock behind the rhythm
- [Intuition on OS 4](../08_gui/intuition_os4.md)
