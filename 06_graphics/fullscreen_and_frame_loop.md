[← Home](../README.md) · [Graphics](README.md)

# Full Screen and Frame Loop — Own Screen, Double Buffering, Vertical Sync, Pointer, Timing

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 FE (intuition.library 54.x, graphics.library 54.x). The two programs on this page compile and were **not run**; measured values are quoted from the articles named and come from emulated machines

## Overview

A game or a video player wants three things from the system that an ordinary program does not ask for: the whole monitor, one finished picture for each refresh of the monitor, and a loop that reads input, advances time and draws without ever standing still. This page puts the pieces together: which screen and window to open, how the picture gets to the monitor, what to wait for between two pictures, and how the pointer and the title bar disappear. It ends with one complete skeleton that runs full screen or in a window.

You should know how to open a window and read its messages ([Intuition on OS 4](../08_gui/intuition_os4.md#basic-use)), how to draw into an off-screen bitmap ([Bitmaps and RastPorts](bitmaps_and_rastports.md)) and how to choose a display mode ([Displays and Modes](displays_and_modes.md)). Keyboard and mouse are the subject of [Input for Games](../08_gui/game_input.md), sound that of [Sound for Games and Players](../09_devices/sound_for_games.md). If you use a 3D API, the buffer swap belongs to it; see [3D Overview](../07_3d/3d_overview.md).

Why is this a page of its own? Because the obvious way loses half the pictures. A window on a desktop with compositing shows **30 pictures per second on a 60 Hz monitor**, however fast the program draws: a task of the system copies the window to the screen at its own pace.[^thirty] The same drawing calls on a screen of your own without compositing reach the visible bitmap directly, and the program alone decides when.

That freedom has a price. On such a screen nothing protects the picture: what you draw while the monitor reads the bitmap is seen half finished. So the program must show a picture in one short operation, at the right moment, and this page is mostly about these two words.

---

## Basic Use: The Loop

Every variant on this page is this loop with other calls in the last two lines:

```c fragment
/* win is open, back is an off-screen bitmap with win->RPort->BitMap as friend. */
while (running) {
    read_all_messages(win);          /* GetMsg() until NULL, never WaitPort() here */
    advance_game(elapsed_time());    /* fixed steps, measured with ReadEClock() */
    draw_picture(back);              /* complete picture, off-screen */
    IGraphics->WaitTOF();            /* wait: next vertical blank, or a timer */
    IGraphics->BltBitMapRastPort(back, 0, 0, win->RPort, 0, 0, w, h, 0xC0);
}
```

It is a fragment because the four functions are yours; the [complete example](#complete-example-a-skeleton-for-window-and-full-screen) fills them in. `WaitTOF()` puts the task to sleep until the graphics system reports the next *vertical blank*, the pause of the monitor between two pictures.

---

## Window or Screen of Your Own

The first decision is where the picture appears. It sets the frame rate you can reach.

| | Window on the desktop | Own screen, `SA_Compositing` FALSE | Own screen, `SA_Compositing` TRUE |
|---|---|---|---|
| Who writes the visible bitmap | `compose.task` | your program | `compose.task` |
| Pictures per second at 60 Hz | 30 | as many as you show | 30 |
| Half-finished pictures | not if you transfer the picture in one call | possible: timing is your job | as in a window |
| Extra video memory | the surface of the window | none | surface of the window and a back buffer of screen size |
| Other windows, requesters, notifications over the picture | yes | only those opened on your screen | the same, with transparency and shadows |
| Pointer | of the desktop | yours to hide | yours to hide |

The 30 pictures are a measurement on an emulated X5000 and a property of the compositor's loop, not of the card; [Window to Screen](window_to_screen.md#why-this-gives-30-updates-per-second) explains it and names the cases, 50 Hz for one, where the number differs. The column on the right costs what compositing costs and gains only what compositing gives: choose it if you want transparent windows or shadows on your own screen, not for a game.[^table]

```mermaid
flowchart TD
    Q{"Must the user see other<br/>windows beside the picture?"}
    Q -- yes --> W["Window on the desktop:<br/>one transfer per frame,<br/>a timer as the clock"]
    Q -- no --> T{"Transparent windows or shadows<br/>needed on your own screen?"}
    T -- yes --> C["Own screen, SA_Compositing TRUE:<br/>behaves like a window on the desktop"]
    T -- no --> S["Own screen, SA_Compositing FALSE,<br/>backdrop window over all of it"]
    S --> P{"How does the picture<br/>reach the screen bitmap?"}
    P -- "3D API" --> G["The swap call of the API"]
    P -- "2D, copy" --> B["WaitTOF(), then one blit<br/>or one CompositeTags()"]
    P -- "2D, flip" --> F["ChangeScreenBuffer():<br/>documented, not run here"]
```

*A program that offers both window and full screen walks this chart twice and keeps one drawing function for both; only the wait and the transfer differ.*

---

## The Recipe for Full Screen

This base recommends one recipe, and the other graphics articles refer to it:

```c fragment
struct Screen *scr = IIntuition->OpenScreenTags(NULL,
    SA_LikeWorkbench, TRUE,     /* mode, depth and colors of the desktop */
    SA_Compositing,   FALSE,    /* no compose.task, no surfaces */
    SA_ShowTitle,     FALSE,    /* title bar behind backdrop windows */
    SA_Quiet,         TRUE,     /* no title bar, no screen gadgets */
    SA_Title,         "My game",
    TAG_DONE);

struct Window *win = IIntuition->OpenWindowTags(NULL,
    WA_CustomScreen, scr,
    WA_Left, 0, WA_Top, 0, WA_Width, scr->Width, WA_Height, scr->Height,
    WA_Backdrop, TRUE, WA_Borderless, TRUE, WA_Activate, TRUE,
    WA_RMBTrap, TRUE,                           /* right button: no menus */
    WA_PointerType, POINTERTYPE_NONE,           /* no pointer over the window */
    WA_IDCMP, IDCMP_RAWKEY | IDCMP_ACTIVEWINDOW | IDCMP_INACTIVEWINDOW,
    TAG_DONE);
```

What each tag is for:[^tags]

| Tag | Effect | Without it |
|---|---|---|
| `SA_LikeWorkbench` | the mode the user has chosen for the desktop, which is known to work on this monitor | 640 × 480 with 8 bits or less; see [Opening a Screen](displays_and_modes.md#opening-a-screen-which-tags-decide) |
| `SA_Compositing`, FALSE (V53) | "traditional layer handling": windows draw into the screen bitmap | the user's preference decides; a screen like the Workbench was composited in the test |
| `SA_ShowTitle`, FALSE | backdrop windows cover the screen's title bar | the bar lies over your picture |
| `SA_Quiet` | Intuition draws no title bar and no screen gadgets | harmless here, since the window covers the bar |
| `WA_Backdrop`, `WA_Borderless` | a window without frame behind all others, over the whole screen | a frame and a title around the picture |
| `WA_RMBTrap` | the right mouse button arrives as a message and opens no menu | a menu bar appears on a right click |
| `WA_PointerType`, `POINTERTYPE_NONE` (V53.37) | no pointer while it is over this window | the desktop's arrow over the game |

The window is not decoration. It is where the messages of keyboard and mouse arrive, and its `RastPort` clips your drawing if a requester opens on the screen.

Others arrived at the same recipe: the SDL port for AmigaOS 4 opens its full screen with these screen tags and a borderless backdrop window ([SDL, GL4ES and Mesa](../07_3d/sdl_gl4es_mesa.md)).

**Render small, scale up.** Do not change the mode to gain speed. Keep the desktop's mode, draw the picture at the size your program can afford, and let `CompositeTags()` scale it into the window; [Changing the Mode for a Game](displays_and_modes.md#5-changing-the-mode-for-a-game) gives the reasons, and the skeleton below does it. `CompositeTags()` is a drawing call and works on screens with and without compositing; the name does not tie it to the compositor.

**Check what you got.** `SA_LikeWorkbench` is an attempt with fallbacks. Read size and pixel format from the open screen, and ask it whether compositing is really off: `IIntuition->GetScreenAttr(scr, SA_Compositing, &value, sizeof(value))`, where `value` is a `BOOL`, as the autodoc lists the attribute. The skeleton below does it.

---

## Getting the Picture to the Monitor

On a screen without compositing the screen bitmap is what the monitor shows. There are three ways to get a new picture into it.

```mermaid
sequenceDiagram
    participant P as Program
    participant O as Off-screen bitmap
    participant S as Screen bitmap
    participant M as Monitor
    P->>O: draw the complete picture
    alt copy
        P->>P: WaitTOF()
        P->>S: one blit or CompositeTags()
        Note over S,M: the monitor reads the bitmap<br/>while the copy runs
    else flip
        P->>S: ChangeScreenBuffer(): the off-screen<br/>bitmap becomes the screen bitmap
        Note over S,M: no pixel is copied, the old bitmap<br/>is free when the message arrives
    end
    S->>M: scan-out, line by line
```

### Copy After the Vertical Blank

Draw the picture into an off-screen bitmap that has the screen as its friend, wait for the vertical blank, and transfer it with one call: `BltBitMapRastPort()` for a picture of screen size, `CompositeTags()` if it has to be scaled. Both run on the graphics chip when the bitmaps lie in video memory ([Acceleration](acceleration.md#table-of-calls-gpu-or-cpu)).

Is that free of tearing? Only if the copy has passed every line before the monitor reads it. The copy starts at the vertical blank and the monitor starts at the top a moment later, so a copy that the chip finishes within the blanking time, or that stays ahead of the beam, leaves no seam. Nobody guarantees it. On the emulated card drawing was visible in the screen bitmap after less than 0.1 ms; how long a real Radeon needs for a full-screen copy was not measured here.[^copy] Of the three ways this is the only one whose calls were all run for this base, on the emulated X5000.

### Flip: AllocScreenBuffer() and ChangeScreenBuffer()

A *flip* copies nothing. The screen gets a second bitmap, the program draws into the one that is not shown, and one call makes the card show it. This is *double buffering*, and the interface for it has existed since AmigaOS 3.0 (V39):[^flipdoc]

| Call | What it does |
|---|---|
| `AllocScreenBuffer(screen, NULL, SB_SCREEN_BITMAP)` | wraps the bitmap that the screen shows now |
| `AllocScreenBuffer(screen, NULL, SB_COPY_BITMAP)` | allocates a second bitmap and copies the current picture into it |
| `ChangeScreenBuffer(screen, buffer)` | shows the bitmap of that buffer; returns 0 if Intuition cannot do it now, for example while the user holds a menu |
| `buffer->sb_DBufInfo->dbi_SafeMessage` | replied when the old bitmap may be drawn into |
| `buffer->sb_DBufInfo->dbi_DispMessage` | replied when the new picture has been shown once and the next change is allowed |
| `FreeScreenBuffer(screen, buffer)` | frees a buffer; all of them before `CloseScreen()` |

```c sdk=intuition/screens.h
struct ScreenBuffer
{
    struct BitMap   *sb_BitMap;   /* BitMap of this buffer    */
    struct DBufInfo *sb_DBufInfo; /* DBufInfo for this buffer */
};
```

**State on AmigaOS 4.** The three functions are in `IIntuition` of SDK 54.25, and the documentation wiki of AmigaOS 4 still describes them with an example. Neither it nor the autodoc says a word about graphics cards. The makers of the drivers do: the change log of RadeonRX.chip lists "page-flipping (a.k.a., double/multi-buffering)" as repaired in version 1.3, and in the code of 2.11 showing another bitmap of the same size is one write to an address register of the display engine. And code in current use relies on the calls: the example `Logo` of the Warp3D Nova SDK draws into the hidden buffer of a screen and shows it with `ChangeScreenBuffer()` ([Warp3D Nova](../07_3d/warp3d_nova.md)).[^flipstate]

**What is not known.** We did not run a flip on any system. Open are: whether `ChangeScreenBuffer()` succeeds on every driver, whether the change waits for the vertical blank on a card, and whether the two messages arrive as on the custom chips. Treat the unit below as the documented protocol, test it on the card you ship for, and keep the copy method as the fallback when `AllocScreenBuffer()` returns `NULL`.

Use a flip only on a screen with `SA_Compositing` FALSE. On a composited screen `compose.task` writes into the screen bitmap after every change of a window, so there are two writers; this is our conclusion from how the compositor works, not a test.[^flipcomp]

The protocol as a unit of four functions. It compiles and was not run:

```c
#include <proto/exec.h>
#include <proto/graphics.h>
#include <proto/intuition.h>
#include <graphics/view.h>
#include <intuition/screens.h>

/* Two buffers for a screen opened with SA_Compositing, FALSE.
   port_safe and port_disp are message ports of the caller. */
struct Flip {
    struct Screen       *scr;
    struct ScreenBuffer *buf[2];
    struct MsgPort      *port_safe, *port_disp;
    BOOL                 safe, shown;   /* FALSE while a message is under way */
    int                  back;          /* index of the buffer to draw into */
};

BOOL flip_init(struct Flip *f, struct Screen *scr,
               struct MsgPort *port_safe, struct MsgPort *port_disp)
{
    f->scr = scr;
    f->port_safe = port_safe;
    f->port_disp = port_disp;
    f->safe = f->shown = TRUE;
    f->back = 1;
    /* Buffer 0 is the bitmap that the screen shows now, buffer 1 is new. */
    f->buf[0] = IIntuition->AllocScreenBuffer(scr, NULL, SB_SCREEN_BITMAP);
    f->buf[1] = IIntuition->AllocScreenBuffer(scr, NULL, SB_COPY_BITMAP);
    if (f->buf[0] == NULL || f->buf[1] == NULL) {
        IIntuition->FreeScreenBuffer(scr, f->buf[1]);    /* NULL is allowed */
        IIntuition->FreeScreenBuffer(scr, f->buf[0]);
        f->buf[0] = f->buf[1] = NULL;
        return FALSE;
    }
    for (int i = 0; i < 2; i++) {
        f->buf[i]->sb_DBufInfo->dbi_SafeMessage.mn_ReplyPort = port_safe;
        f->buf[i]->sb_DBufInfo->dbi_DispMessage.mn_ReplyPort = port_disp;
    }
    return TRUE;
}

static void await(struct MsgPort *port, BOOL *arrived)
{
    while (!*arrived) {
        if (IExec->GetMsg(port) != NULL) *arrived = TRUE;
        else IExec->WaitPort(port);
    }
}

/* The bitmap to draw the next picture into. Waits until the monitor has
   stopped showing it. */
struct BitMap *flip_back(struct Flip *f)
{
    await(f->port_safe, &f->safe);
    return f->buf[f->back]->sb_BitMap;
}

/* Show the back buffer. Waits until the previous picture has been shown
   once. Returns FALSE if Intuition refused; then try again later. */
BOOL flip_show(struct Flip *f)
{
    await(f->port_disp, &f->shown);
    if (!IIntuition->ChangeScreenBuffer(f->scr, f->buf[f->back]))
        return FALSE;
    f->safe = f->shown = FALSE;         /* both messages are under way now */
    f->back ^= 1;
    return TRUE;
}

/* Call before CloseScreen(), after the last flip. */
void flip_exit(struct Flip *f)
{
    if (f->buf[0] == NULL)
        return;
    await(f->port_safe, &f->safe);
    await(f->port_disp, &f->shown);
    IGraphics->WaitBlit();              /* the autodoc of FreeScreenBuffer() asks for it */
    IIntuition->FreeScreenBuffer(f->scr, f->buf[1]);
    IIntuition->FreeScreenBuffer(f->scr, f->buf[0]);
    f->buf[0] = f->buf[1] = NULL;
}
```

The waits in it have no time limit. That is the protocol of the autodoc; if a driver never replies, the program hangs in `WaitPort()`. A cautious program waits for the message port **and** a timer ([A Time Limit for Another Operation](../09_devices/timer_device.md#a-time-limit-for-another-operation)) and falls back to copying when the timer wins.

The screen bitmap carries whatever Intuition draws on the screen. On a flipped screen keep to one borderless backdrop window, draw into the bitmap of the back buffer with a `RastPort` of your own, and open no requesters: the autodoc warns that drawing into the wrong buffer damages menus and gadgets, and the wiki says that windows with borders cannot be supported.

### The Swap of a 3D API

With MiniGL, OpenGL ES 2 or Warp3D Nova the context owns the buffers, and its swap call does the copy or the flip. Open the screen and the window as above and hand the window to the context; the articles of [the 3D section](../07_3d/README.md) show how.

---

## The Vertical Blank on a Graphics Card

Two calls of graphics.library wait for the beam: `WaitTOF()` and `WaitBOVP()`. Their autodocs are those of AmigaOS 3.x and describe the custom chips. This is what is established for cards:

| Statement | Source |
|---|---|
| `WaitTOF()` puts the task to sleep until the vertical blank interrupt has run | autodoc |
| On the emulated X5000 with a Radeon 9000 it returned every 16.7 ms on a 60 Hz screen | measured, [Window to Screen](window_to_screen.md) |
| `compose.task` itself waits with `WaitTOF()` | disassembly, the same article |
| `WaitBOVP(&screen->ViewPort)` waits until the beam has passed the end of that screen; the autodoc calls it a busy wait | autodoc |
| The SDK example `CompositeYUVBlitStream` calls `WaitBOVP(&window->WScreen->ViewPort)` before each frame; the examples of the Warp3D Nova SDK do the same | SDK; [Warp3D Nova](../07_3d/warp3d_nova.md) |
| ATIRadeon.chip has a vertical blank interrupt and a wait function that polls a status bit without a time limit | disassembly |
| RadeonHD.chip has vertical blank interrupts for the Radeon HD families since 0.49; RadeonRX.chip since 1.2, plus a "non-interrupt wait for vblank" | their change logs |

What is **not** established: which of these mechanisms `WaitTOF()` uses with each driver, what it does when the card has no interrupt line (both Radeon drivers then [run without interrupts](radeon_hd_and_rx_drivers.md#interrupts)), and its rate on a 50 or 75 Hz mode. The old interrupt `INTB_VERTB` is no guide: it is simulated, irregular, and was not delivered at all on one emulated machine ([The Vertical Blank](../03_exec/interrupts_and_exceptions.md#the-vertical-blank)); whether `WaitTOF()` depends on it was not traced.[^vblank]

Three rules follow:

1. **`WaitTOF()` is a wait, not a clock.** Take the time from `ReadEClock()` and move the game by the time that has passed. Then a monitor with 50, 60 or 75 Hz, or a wait that returns late, changes the smoothness and not the speed.
2. **Give the user a switch.** `WaitTOF()` has no time limit, and a program cannot add one from inside the same task. If a driver never reports a vertical blank, a loop whose only wait is `WaitTOF()` stands still, on a screen without pointer and gadgets. That this happens on some machine is not established, and neither is the opposite. Offer "vertical synchronization off", and wait with timer.device then, as the skeleton does with its `NOVSYNC` argument.
3. **Measure at the start if the rate matters.** Time ten `WaitTOF()` calls with `ReadEClock()`. The refresh rate computed from the mode's data [can be wrong](displays_and_modes.md#querying-a-mode-size-depth-format-refresh-rate).

In a window on a composited desktop `WaitTOF()` does not prevent tearing and is not needed for it: the compositor copies when it wants. Use a timer there.

---

## Time: Fixed Steps and a Sleeping Task

The loop measures time with `ITimer->ReadEClock()`, which costs no request and no wait ([timer.device](../09_devices/timer_device.md#itimer-reading-the-clock-without-a-request)). The logic advances in steps of fixed length, as many as real time has passed, and the picture is drawn once after them. If the machine is too slow, limit the number of steps per picture and drop the rest; otherwise the game tries to catch up forever.

Between two pictures the task must sleep: in `WaitTOF()`, in a timer request, or in `Wait()`. A loop that asks "is it time yet?" without sleeping takes the processor from everybody. At a priority above 1 it also stops `compose.task` and with it every composited screen ([What Can Stop the Screen](window_to_screen.md#what-can-stop-the-screen)). Leave the priority of the drawing task at 0. A task that feeds sound may sit higher if it runs for a moment and waits again ([Tasks and Scheduling](../03_exec/tasks_and_scheduling.md)).

How late a timer request returns on a real board is not known here; under emulation a 20 ms request came back after 22 to 23 ms on average ([Latency](../09_devices/timer_device.md#latency-how-late-a-request-comes-back)). So compute each wait from the clock, as "until the next beat", never as a constant.

---

## Events, Focus and the Pointer

**Messages.** Read all messages of the window at the start of each frame with `GetMsg()` until it returns `NULL`, and reply each one before you act on it. Never call `WaitPort()` in a running game: it would stop the loop until the user touches something. Which classes carry keys, buttons and movement is in [Input for Games](../08_gui/game_input.md).

**Losing the focus.** The user can bring another screen to the front at any time, with the keyboard or because a requester opens elsewhere. Your window then gets `IDCMP_INACTIVEWINDOW`. Pause, treat all keys as released, and now do wait in `WaitPort()` until `IDCMP_ACTIVEWINDOW` arrives. A full-screen program that keeps drawing in the background wastes the machine.

**Pointer.** `WA_PointerType, POINTERTYPE_NONE` at opening, or `IIntuition->SetWindowPointer(win, WA_PointerType, POINTERTYPE_NONE, TAG_DONE)` later, removes the pointer while it is over the window; `POINTERTYPE_NORMAL` brings it back for a menu of your own. The pointer is a separate layer of the display hardware and not part of the picture, so hiding it changes nothing in the bitmap, and a visible pointer costs no drawing time.[^pointer] Keeping the pointer inside the window (`WA_GrabFocus`, `WA_MouseLimits`) and relative movement are in [Input for Games](../08_gui/game_input.md#hiding-and-confining-the-pointer).

**Screen blanker.** A game that is played with a controller gets no keyboard or mouse input, and the blanker starts. Register with application.library and hold it back: [Blanker and Game Mode](../08_gui/application_library.md#blanker-and-game-mode).

---

## Changing Between Window and Full Screen

There is no call that turns a window into a screen. Close the window, open the screen and the backdrop window on it (or the reverse), and continue the loop with the new window pointer. Three things need care:

1. Bitmaps with a friend have the pixel format of the screen they were made for. If the new screen has another format, allocate them again and upload the pictures once more; keep the originals in system memory. That formats can differ between two screens of one card is in [Displays and Modes](displays_and_modes.md#the-display-database).
2. A 3D context is bound to its window. Create it again unless the API documents a way to move it.
3. Read and reply the messages of the old window before `CloseWindow()`, and drop every pointer into it.

That bitmaps must be made again is our conclusion from the friend rule; switching was not tried here.

---

## Complete Example: A Skeleton for Window and Full Screen

The program draws a box that moves at the same speed on every machine, at 640 × 360, and scales the picture into the window with the aspect ratio kept. Without arguments it opens its own screen and waits with `WaitTOF()`. `WINDOW` opens a window on the Workbench instead and waits with timer.device. `NOVSYNC` uses the timer on the own screen too. Esc ends it. Link with `-lauto`; `ITimer` is opened by hand.

**It compiles; it was not run.** Every single call in it is used in a tested example elsewhere in this base, except the hook, which follows the SDK example `CompositeYUV`, and `GetScreenAttr()`, which follows its autodoc.

```c
#include <proto/exec.h>
#include <proto/graphics.h>
#include <proto/intuition.h>
#include <proto/layers.h>
#include <proto/timer.h>
#include <devices/timer.h>
#include <graphics/composite.h>
#include <graphics/gfx.h>
#include <graphics/layers.h>
#include <intuition/pointerclass.h>
#include <libraries/keymap.h>
#include <utility/hooks.h>
#include <stdio.h>
#include <string.h>

#define GAME_W  640                     /* the picture is always drawn at this size */
#define GAME_H  360
#define STEP_US 16667                   /* one step of the game logic: 1/60 s */

struct TimerIFace *ITimer;              /* defined here: not opened by -lauto */

static uint64 now_us(void)
{
    struct EClockVal e;
    uint32 freq = ITimer->ReadEClock(&e);
    uint64 ticks = ((uint64)e.ev_hi << 32) | e.ev_lo;

    /* Seconds and the rest apart: ticks * 1000000 overflows 64 bits after
       some days of uptime, 8.5 days at the 25 MHz of an X5000. */
    return ticks / freq * 1000000ULL + ticks % freq * 1000000ULL / freq;
}

/* ---- showing the picture: scaled into the window, clipped by layers ---- */

struct Present {
    struct BitMap *src;                 /* GAME_W x GAME_H, friend of the window */
    int32  x, y;                        /* where the picture starts in the window */
    int32  scale;                       /* 16.16 fixed point, the same in x and y */
    uint32 error;                       /* result of the last CompositeTags() */
};

/* Called by layers.library once for each visible rectangle of the window.
   rp->BitMap is the bitmap to draw into, msg->Bounds the rectangle in it. */
static uint32 present_hook(struct Hook *hook, struct RastPort *rp,
                           struct BackFillMessage *msg)
{
    struct Present *p = hook->h_Data;

    p->error = IGraphics->CompositeTags(COMPOSITE_Src, p->src, rp->BitMap,
        COMPTAG_SrcWidth,   GAME_W,     /* a bitmap can be wider than asked for */
        COMPTAG_SrcHeight,  GAME_H,
        COMPTAG_ScaleX,     p->scale,
        COMPTAG_ScaleY,     p->scale,
        COMPTAG_OffsetX,    msg->Bounds.MinX - msg->OffsetX + p->x,
        COMPTAG_OffsetY,    msg->Bounds.MinY - msg->OffsetY + p->y,
        COMPTAG_DestX,      msg->Bounds.MinX,
        COMPTAG_DestY,      msg->Bounds.MinY,
        COMPTAG_DestWidth,  msg->Bounds.MaxX - msg->Bounds.MinX + 1,
        COMPTAG_DestHeight, msg->Bounds.MaxY - msg->Bounds.MinY + 1,
        COMPTAG_Flags,      COMPFLAG_SrcFilter | COMPFLAG_IgnoreDestAlpha,
        TAG_DONE);
    return 0;
}

/* Compute scale and position for the inner area of the window: as large as
   possible, aspect ratio kept, centered. Clear the bars around the picture. */
static void layout(struct Window *win, struct Present *p)
{
    int32 w = win->Width  - win->BorderLeft - win->BorderRight;
    int32 h = win->Height - win->BorderTop  - win->BorderBottom;
    int32 sx = (int32)(((int64)w << 16) / GAME_W);
    int32 sy = (int32)(((int64)h << 16) / GAME_H);

    p->scale = sx < sy ? sx : sy;
    if (p->scale < 0x0100) p->scale = 0x0100;       /* never 0: that is an error */
    p->x = win->BorderLeft + (w - (int32)(((int64)GAME_W * p->scale) >> 16)) / 2;
    p->y = win->BorderTop  + (h - (int32)(((int64)GAME_H * p->scale) >> 16)) / 2;
    if (w > 0 && h > 0)
        IGraphics->RectFillColor(win->RPort, win->BorderLeft, win->BorderTop,
            win->BorderLeft + w - 1, win->BorderTop + h - 1, 0xFF000000);
}

static void present(struct Window *win, struct Present *p)
{
    struct Hook hook;
    struct Rectangle r;

    r.MinX = p->x;
    r.MinY = p->y;
    r.MaxX = p->x + (int32)(((int64)GAME_W * p->scale) >> 16) - 1;
    r.MaxY = p->y + (int32)(((int64)GAME_H * p->scale) >> 16) - 1;
    memset(&hook, 0, sizeof(hook));
    hook.h_Entry = (HOOKFUNC)present_hook;
    hook.h_Data  = p;
    p->error = COMPERR_Success;
    ILayers->DoHookClipRects(&hook, win->RPort, &r);

    if (p->error != COMPERR_Success) {              /* no scaling: plain copy, */
        int32 w = win->Width  - win->BorderLeft - win->BorderRight;   /* kept */
        int32 h = win->Height - win->BorderTop  - win->BorderBottom;  /* inside */

        IGraphics->BltBitMapRastPort(p->src, 0, 0, win->RPort,
            win->BorderLeft, win->BorderTop,
            w < GAME_W ? w : GAME_W, h < GAME_H ? h : GAME_H, 0xC0);
    }
}

/* ---- the game: a box that moves, one step per 1/60 s ---- */

static void draw(struct RastPort *rp, int32 pos)
{
    IGraphics->RectFillColor(rp, 0, 0, GAME_W - 1, GAME_H - 1, 0xFF102030);
    IGraphics->RectFillColor(rp, pos, 150, pos + 59, 209, 0xFFFFD000);
}

static void run(struct Window *win, struct BitMap *back, struct TimeRequest *tr,
                BOOL vsync)
{
    struct RastPort rp;                 /* draws into the back buffer, no layer */
    struct Present  p = { back, 0, 0, 0x10000, COMPERR_Success };
    BOOL   running = TRUE, active = TRUE, told = FALSE;
    int32  pos = 0, dir = 4;
    uint64 sim = now_us(), frame = sim;

    IGraphics->InitRastPort(&rp);
    rp.BitMap = back;
    layout(win, &p);

    while (running) {
        struct IntuiMessage *m;

        /* 1. Input: take everything that waits; block only while paused. */
        if (!active)
            IExec->WaitPort(win->UserPort);
        while ((m = (struct IntuiMessage *)IExec->GetMsg(win->UserPort)) != NULL) {
            uint32 cls = m->Class;
            uint16 code = m->Code;
            IExec->ReplyMsg((struct Message *)m);   /* reply first, then act */

            if (cls == IDCMP_CLOSEWINDOW) running = FALSE;
            if (cls == IDCMP_RAWKEY && code == RAWKEY_ESC) running = FALSE;
            if (cls == IDCMP_NEWSIZE) layout(win, &p);
            if (cls == IDCMP_INACTIVEWINDOW) active = FALSE;
            if (cls == IDCMP_ACTIVEWINDOW) { active = TRUE; sim = frame = now_us(); }
        }
        if (!running || !active)
            continue;

        /* 2. Logic: as many fixed steps as real time has passed, at most 5. */
        uint64 t = now_us();
        int steps = 0;
        while (t - sim >= STEP_US && steps < 5) {
            pos += dir;
            if (pos <= 0 || pos >= GAME_W - 60) dir = -dir;
            sim += STEP_US;
            steps++;
        }
        if (steps == 5) sim = t;                    /* too slow: do not chase */

        /* 3. Draw the complete picture off-screen. */
        draw(&rp, pos);

        /* 4. Wait for the moment to show it, then show it in one operation. */
        if (vsync) {
            IGraphics->WaitTOF();                   /* next vertical blank */
        } else {
            frame += STEP_US;                       /* a beat without drift */
            t = now_us();
            if (frame > t) {
                tr->Request.io_Command = TR_ADDREQUEST;
                tr->Time.Seconds      = 0;
                tr->Time.Microseconds = (uint32)(frame - t);
                IExec->DoIO((struct IORequest *)tr);
            } else {
                frame = t;
            }
        }
        present(win, &p);
        if (p.error != COMPERR_Success && !told) {
            printf("CompositeTags() error %lu: unscaled copy\n", p.error);
            told = TRUE;
        }
    }
}

int main(int argc, char **argv)
{
    BOOL windowed = FALSE, vsync = TRUE;
    int  rc = 20;

    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "WINDOW") == 0)  windowed = TRUE;
        if (strcmp(argv[i], "NOVSYNC") == 0) vsync = FALSE;
    }
    if (windowed) vsync = FALSE;        /* in a window the timer is the clock */

    struct MsgPort *port = IExec->AllocSysObject(ASOT_PORT, NULL);
    struct TimeRequest *tr = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
        ASOIOR_ReplyPort, port, ASOIOR_Size, sizeof(struct TimeRequest), TAG_DONE);

    if (port != NULL && tr != NULL &&
        IExec->OpenDevice("timer.device", UNIT_MICROHZ, (struct IORequest *)tr, 0) == 0) {
        struct Screen *scr = NULL;
        struct Window *win = NULL;
        struct BitMap *back = NULL;
        uint32 error = 0;

        ITimer = (struct TimerIFace *)IExec->GetInterface(
            (struct Library *)tr->Request.io_Device, "main", 1, NULL);

        if (windowed) {
            win = IIntuition->OpenWindowTags(NULL,
                WA_Title, "Frame loop", WA_InnerWidth, GAME_W, WA_InnerHeight, GAME_H,
                WA_MinWidth, 160, WA_MinHeight, 120, WA_MaxWidth, ~0, WA_MaxHeight, ~0,
                WA_DragBar, TRUE, WA_DepthGadget, TRUE, WA_CloseGadget, TRUE,
                WA_SizeGadget, TRUE, WA_Activate, TRUE, WA_NoCareRefresh, TRUE,
                WA_IDCMP, IDCMP_CLOSEWINDOW | IDCMP_RAWKEY | IDCMP_NEWSIZE |
                          IDCMP_ACTIVEWINDOW | IDCMP_INACTIVEWINDOW,
                TAG_DONE);
        } else {
            scr = IIntuition->OpenScreenTags(NULL,
                SA_LikeWorkbench, TRUE,     /* the user's mode: known to work */
                SA_Compositing,   FALSE,    /* drawing goes to the visible bitmap */
                SA_ShowTitle,     FALSE,    /* title bar behind backdrop windows */
                SA_Quiet,         TRUE,     /* and not drawn at all */
                SA_Title,         "Frame loop",
                SA_ErrorCode,     &error,
                TAG_DONE);
            if (scr != NULL) {
                BOOL composited = FALSE;    /* the attribute is a BOOL: 16 bits */

                IIntuition->GetScreenAttr(scr, SA_Compositing,
                                          &composited, sizeof(composited));
                if (composited)
                    printf("the screen is composited: half the frame rate\n");
                win = IIntuition->OpenWindowTags(NULL,
                    WA_CustomScreen, scr,
                    WA_Left, 0, WA_Top, 0, WA_Width, scr->Width, WA_Height, scr->Height,
                    WA_Backdrop, TRUE, WA_Borderless, TRUE, WA_Activate, TRUE,
                    WA_RMBTrap, TRUE,       /* no menu bar on the right button */
                    WA_NoCareRefresh, TRUE,
                    WA_PointerType, POINTERTYPE_NONE,
                    WA_IDCMP, IDCMP_RAWKEY | IDCMP_ACTIVEWINDOW | IDCMP_INACTIVEWINDOW,
                    TAG_DONE);
            } else {
                printf("no screen, error %lu\n", error);
            }
        }

        if (win != NULL)
            back = IGraphics->AllocBitMapTags(GAME_W, GAME_H, 32,
                BMATags_Friend, win->RPort->BitMap,     /* format of the screen */
                BMATags_Displayable, TRUE, TAG_DONE);

        if (ITimer != NULL && back != NULL) {
            run(win, back, tr, vsync);
            rc = 0;
        }

        if (back != NULL) {
            APTR lock = IGraphics->LockBitMapTags(back, TAG_DONE);  /* waits for the GPU */
            if (lock != NULL) IGraphics->UnlockBitMap(lock);
            IGraphics->FreeBitMap(back);
        }
        if (win != NULL) IIntuition->CloseWindow(win);
        if (scr != NULL) IIntuition->CloseScreen(scr);
        if (ITimer != NULL) IExec->DropInterface((struct Interface *)ITimer);
        IExec->CloseDevice((struct IORequest *)tr);
    }
    if (tr != NULL) IExec->FreeSysObject(ASOT_IOREQUEST, tr);
    if (port != NULL) IExec->FreeSysObject(ASOT_PORT, port);
    return rc;
}
```

What to look at:

- **`present()`** is the answer to "which bitmap is the destination when `CompositeTags()` draws into a window". `CompositeTags()` takes bitmaps and knows no clipping. `DoHookClipRects()` calls the hook once for each visible rectangle of the window's layer and tells it the bitmap and the rectangle; the hook restricts the operation to that rectangle. [Compositing](compositing.md#drawing-into-a-window) explains the arithmetic of the offsets.
- **The fallback** copies unscaled if `CompositeTags()` reports an error, for example for a pixel format that it does not take. Without `COMPFLAG_HardwareOnly` a card without a usable 3D engine does the scaling in software, which is correct and slow.
- **`COMPOSITE_Src`** replaces the destination; the picture is opaque, so no blending is needed.
- **The back buffer** has the window's bitmap as its friend, so it has the pixel format of the screen and lies in video memory while there is room.
- **Before `FreeBitMap()`** the program locks and unlocks the bitmap, which waits for the graphics chip ([Freeing a Bitmap That the GPU Still Reads](acceleration.md#freeing-a-bitmap-that-the-gpu-still-reads)).
- **When paused** the loop blocks in `WaitPort()` and uses no processor time.

To add a flip, call `flip_init()` after opening the screen, draw into `flip_back()` with a `RastPort` of your own, and replace `present()` by `flip_show()`.

---

## When to Use What, and What Not

| Program | Choice | Not |
|---|---|---|
| Game, full screen | own screen by the [recipe](#the-recipe-for-full-screen), copy after `WaitTOF()` | a composited screen: 30 pictures at 60 Hz |
| Game in a window | one transfer per frame, timer as the clock, at most the rate of the compositor | `WaitTOF()` against tearing |
| Video player in a window | one `CompositeTags()` per frame through the hook, audio as the clock ([Playback Position](../09_devices/sound_for_games.md#playback-position)) | a timer alone when sound plays |
| Video player, full screen | the same on an own screen without compositing | a mode change to the size of the film |
| 3D game | screen and window by the recipe, context on the window, swap of the API | own blits into the same window |
| Tool with a preview | a window on the desktop | an own screen |

Do not use an own screen because it "feels" faster. It takes the desktop away from the user, and a program that hangs on it leaves a black monitor. Offer both, and start in a window unless the user chose otherwise.

---

## Best Practices

1. Open the screen with `SA_LikeWorkbench` and `SA_Compositing, FALSE`, and check both after opening.
2. Cover the screen with one borderless backdrop window and take all input from it.
3. Draw the complete picture off-screen and show it with one call.
4. Take time from `ReadEClock()`, never from the count of `WaitTOF()` calls.
5. Sleep between pictures, at priority 0.
6. Offer a setting that replaces `WaitTOF()` by a timer.
7. Pause and wait in `WaitPort()` when the window becomes inactive.
8. Render at a size the machine can afford and scale with `CompositeTags()`.
9. Test in a window on a composited desktop and on your own screen: the two behave differently.

---

## Pitfalls and Antipatterns

### 1. The Spinner

```c fragment
/* Wrong: never sleeps. Above priority 1 it also stops every composited screen. */
while (running) {
    if (now_us() >= next) { draw_and_show(); next += 16667; }
}
```

```c fragment
/* Right: the task sleeps until the next beat. */
while (running) {
    draw_and_show();
    sleep_until(next += 16667);      /* timer.device, or WaitTOF() */
}
```

### 2. The Frame Counter as a Clock

```c fragment
/* Wrong: the speed of the game is the refresh rate of the monitor. */
IGraphics->WaitTOF();
x += 4;
```

```c fragment
/* Right: steps of fixed length, as many as time has passed. */
while (now_us() - sim >= STEP_US) { x += 4; sim += STEP_US; }
IGraphics->WaitTOF();
```

The first version runs a quarter faster on a 75 Hz mode, and slower whenever a picture takes longer than one refresh.

### 3. The Screen Without a Mode

```c fragment
/* Wrong: 640 x 480 with 8 bits; true colors drawn into it are garbage. */
scr = IIntuition->OpenScreenTags(NULL, SA_Depth, 32, TAG_DONE);
```

```c fragment
/* Right: the user's mode, or SA_DisplayID from BestModeID() with depth 24. */
scr = IIntuition->OpenScreenTags(NULL, SA_LikeWorkbench, TRUE,
                                 SA_Compositing, FALSE, TAG_DONE);
```

### 4. Erase, Then Draw, on the Visible Bitmap

On a screen without compositing every call into `win->RPort` is on the monitor at once. A loop that clears the window and then draws the objects flickers, with or without `WaitTOF()`. Draw off-screen; transfer once.

### 5. Blocking for Input

`WaitPort()` or `Wait()` on the window alone, inside a running game, stops the animation until a key is pressed. Wait for the frame clock, and read the port without waiting.

### 6. Forgetting the Way Back

A program that crashes or hangs on its own screen leaves the user in front of it. Keep the screen's standard behavior: do not set `SA_Exclusive`, do not disable the keyboard shortcuts for switching screens, and close the screen on every exit path, in the reverse order of opening.

---

## Compared with AmigaOS 3.x

| | AmigaOS 3.x | AmigaOS 4.1 |
|---|---|---|
| Screen of a game | own screen, often with its own `ViewPort` tricks | own screen, mode of the desktop, `SA_Compositing` FALSE |
| Double buffering | `AllocScreenBuffer()`, `ChangeScreenBuffer()`, messages of `DBufInfo` | the same calls exist; behavior on cards not tested here. Copy after `WaitTOF()` is the tested way |
| `WaitTOF()` | the vertical blank interrupt of the chipset, 50 or 60 Hz | a wait whose source on a card was not traced; every 16.7 ms on the one card measured |
| `WaitBOVP()`, `VBeamPos()` | beam position of the chipset | `WaitBOVP()` is used by an SDK example; what `VBeamPos()` returns for a card was not examined |
| Scrolling with `ScrollVPort()`, dual playfield, copper effects | hardware of the custom chips | no counterpart on a card; draw the picture |
| Speed of the logic | often tied to the 50 Hz frame | must come from a clock |
| Lower resolution for speed | a mode with fewer pixels | render small, scale with `CompositeTags()` |

A port keeps its screen and its loop and replaces what touched the chipset. If the old code flips screen buffers, it compiles unchanged; test it on the target card before you rely on it.[^old]

---

## Compared with Other Systems

| | AmigaOS 4.1 | Linux, KMS | Windows | SDL |
|---|---|---|---|---|
| Full screen past the compositor | own screen, `SA_Compositing` FALSE | a plane of your own, or unredirected window | flip model, independent flip | `SDL_WINDOW_FULLSCREEN` |
| Flip | `ChangeScreenBuffer()` | atomic commit, page flip | `Present()` of a swap chain | `SDL_RenderPresent()`, `SDL_GL_SwapWindow()` |
| Notice that the flip happened | reply to `dbi_DispMessage` | page flip event | waitable swap chain | return of the call |
| Wait for the vertical blank | `WaitTOF()` | vertical blank event | `WaitForVBlank()` | swap interval |
| Frame clock | `ReadEClock()` | `clock_gettime()` | `QueryPerformanceCounter()` | `SDL_GetPerformanceCounter()` |

The largest difference is that nothing here is tied together. A swap chain presents, waits and reports in one call; on AmigaOS the program waits with one call, transfers with another, and learns nothing about when the picture was seen.[^others] SDL hides all of it; see [SDL, GL4ES and Mesa](../07_3d/sdl_gl4es_mesa.md).

---

## FAQ

**Why does my full-screen game show only 30 pictures per second?** Its screen is composited. Pass `SA_Compositing, FALSE`, and check with `GetScreenAttr()`.

**Does `WaitTOF()` work on my card?** It did on the one emulated card that was measured. For others see [The Vertical Blank on a Graphics Card](#the-vertical-blank-on-a-graphics-card); offer a switch.

**Should I use `ChangeScreenBuffer()`?** If you can test on the cards of your users. It avoids the copy and, where the driver synchronizes the flip, the seam. Nothing here proves that it does.

**Can I draw directly into the screen bitmap through a lock?** `LockBitMapTags()` works on it, but a lock blocks screen switching and raises your priority ([Locking](framebuffers_and_vram.md#locking)), and the processor writes video memory slowly. Draw in system memory and upload once with `WritePixelArray()`.

**How do I get rid of the title bar in the window variant?** You do not: in a window the frame belongs to the user. `WA_Borderless` removes it, and with it the gadgets for moving and closing.

---

## What Is Not Known

- Whether and how `ChangeScreenBuffer()` works with ATIRadeon.chip, RadeonHD.chip and RadeonRX.chip, and whether the flip is synchronized.
- What `WaitTOF()` waits for with each driver, and what it does without an interrupt.
- How long a full-screen blit or `CompositeTags()` takes on a real card, and so whether the copy method tears there.
- Anything about the two programs on this page beyond the fact that they compile.

---

## References

- SDK 54.25: `intuition/screens.h`, `intuition/intuition.h`, `intuition/pointerclass.h`, `graphics/view.h`, `graphics/composite.h`, `graphics/layers.h`; example `Examples/CompositeYUV`
- SDK autodocs: `intuition.doc` (`OpenScreenTagList`, `AllocScreenBuffer`, `ChangeScreenBuffer`, `FreeScreenBuffer`), `graphics.doc` (`WaitTOF`, `WaitBOVP`, `AllocDBufInfo`, `ChangeVPBitMap`, `CompositeTagList`), `layers.doc/DoHookClipRects`
- AmigaOS Documentation Wiki, "Intuition Screens", section "Double Buffering": <https://wiki.amigaos.net/wiki/Intuition_Screens>
- RadeonHD 3.7 and RadeonRX 2.2, Readme files (Enhancer Software 2.0 beta 33)
- x5000-emu, `docs/radeon.md` §10, `research/radeon-polaris`

## See Also

- [Window to Screen](window_to_screen.md) — the compositor's loop and the 30 pictures per second
- [Displays and Modes](displays_and_modes.md) — choosing and checking the mode
- [Compositing](compositing.md) — `CompositeTags()`: scaling, drawing into a window, video frames
- [Acceleration](acceleration.md) — which transfer runs on the graphics chip
- [Input for Games](../08_gui/game_input.md) — keys, mouse, pointer
- [timer.device](../09_devices/timer_device.md) — the clock and the wait
- [Sound for Games and Players](../09_devices/sound_for_games.md) — several sounds, playback position, latency
- [3D Overview](../07_3d/3d_overview.md) — when a 3D API presents the picture

[^thirty]: Measured on the emulated X5000 with intuition.library 54.26 and 54.28; [Window to Screen](window_to_screen.md), where the mechanism is read from the code of the compositor.
[^table]: Rates and the behavior of surfaces: [Window to Screen](window_to_screen.md), measured under emulation; the back buffer of screen size is from the disassembly quoted there. The row on other windows is our conclusion from what a screen is.
[^tags]: `intuition.doc` (`OpenScreenTagList`, `ShowTitle`) for the screen tags, with the version of `SA_Compositing` and the remark that the user's preference decides when it is missing; `intuition/intuition.h` and `intuition/pointerclass.h` for the window tags and their versions. The results of opening without a mode and of a screen like the Workbench were measured on the emulated X5000, see [Displays and Modes](displays_and_modes.md).
[^copy]: The 0.1 ms: [Window to Screen](window_to_screen.md#testing-without-compositing), emulated card. The condition for a picture without a seam is our reasoning about a copy and a beam; no tearing was looked for.
[^flipdoc]: `intuition.doc` (`AllocScreenBuffer`, `ChangeScreenBuffer`, `FreeScreenBuffer`) and `graphics.doc/AllocDBufInfo`, all marked V39 and unchanged in SDK 54.25.
[^flipstate]: `interfaces/intuition.h` of SDK 54.25; AmigaOS Documentation Wiki, see References; RadeonRX 2.2, Readme, entry for 1.3; the register write is from the reconstruction of RadeonRX.chip 2.11, x5000-emu, `research/radeon-polaris`, as quoted in [RadeonHD and RadeonRX](radeon_hd_and_rx_drivers.md#outputs-and-modes). The other drivers were not examined for it. The Nova example and the SDL port are quoted from the two linked articles, where their sources are named.
[^flipcomp]: Concluded from [Phase 4](window_to_screen.md#phase-4-composition-and-copy), where the compositor copies into the screen bitmap and never flips.
[^vblank]: `graphics.doc` (`WaitTOF`, `WaitBOVP`); SDK, `Examples/CompositeYUV/CompositeYUVBlitStream.c`; ATIRadeon.chip 53.29: x5000-emu, `docs/radeon.md` §10; RadeonHD 3.7 and RadeonRX 2.2, Readme files. The measured interval and the call inside `compose.task` are from [Window to Screen](window_to_screen.md).
[^pointer]: `intuition/pointerclass.h`, where `POINTERTYPE_NONE` is described as "the pointer is deactivated"; the hardware layer of the pointer was observed on the emulated X5000, see [Phase 5](window_to_screen.md#phase-5-scan-out-and-pointer). Hiding the pointer was not tried.
[^old]: Left column: [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2), `intuition.doc` and `graphics.doc`. That the old code compiles follows from the unchanged prototypes in SDK 54.25.
[^others]: Linux: [KMS](https://docs.kernel.org/gpu/drm-kms.html) for atomic commits, page flip and vertical blank events. Windows: Microsoft, [flip model](https://learn.microsoft.com/en-us/windows/win32/direct3ddxgi/for-best-performance--use-dxgi-flip-model), [waitable swap chains](https://learn.microsoft.com/en-us/windows/uwp/gaming/reduce-latency-with-dxgi-1-3-swap-chains), [`WaitForVBlank()`](https://learn.microsoft.com/en-us/windows/win32/api/dxgi/nf-dxgi-idxgioutput-waitforvblank), [`QueryPerformanceCounter()`](https://learn.microsoft.com/en-us/windows/win32/api/profileapi/nf-profileapi-queryperformancecounter). SDL 2: [`SDL_GL_SetSwapInterval()`](https://wiki.libsdl.org/SDL2/SDL_GL_SetSwapInterval), [`SDL_RenderPresent()`](https://wiki.libsdl.org/SDL2/SDL_RenderPresent), [`SDL_GetPerformanceCounter()`](https://wiki.libsdl.org/SDL2/SDL_GetPerformanceCounter).
