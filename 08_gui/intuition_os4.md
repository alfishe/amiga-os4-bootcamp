[← Home](../README.md) · [User Interface](README.md)

# Intuition in AmigaOS 4 — Window Attributes, New Events, Shared Resources

<!-- type: concept -->

> **Applies to**: AmigaOS 4.0 (V50) to 4.1 FE, intuition.library 54.26 and 54.28; items of V54.31 are marked and do not exist in these versions

## Overview

Intuition is the part of AmigaOS that manages the user interface: screens, windows, menus, the mouse pointer, and the delivery of clicks and key presses to the right program. It is a shared library, `intuition.library`, and every program with a window calls it. This article describes what a programmer finds in the Intuition of AmigaOS 4: how windows are created and changed, which messages they receive, and what is new compared with AmigaOS 3.x.

The central idea is that **a window or screen is an object with attributes that can be read and changed at any time**. An attribute is a named property, such as the title, the size limits or the transparency. You pass a list of attributes when you open the window, and `SetWindowAttrs()` and `GetWindowAttrs()` accept many of the same names for the life of the window. In 3.x the list was read once, and each later change needed a function of its own, if there was one.

A 3.x program opens its window on AmigaOS 4 without a change, but two things surprise its author. The mouse wheel does nothing, because wheel events come in a message class that AmigaOS up to 3.1 did not have. And `window->Flags` says nothing about transparency, because the new properties of a window are not in `struct Window` at all. So use tags and attributes, and never write to the fields of `struct Window`.

For a form with buttons and lists, do not use Intuition directly but [ReAction](reaction_basics.md), which is built on it. You should know how a program waits for messages: see [Messages and Signals](../03_exec/messages_and_signals.md).

---

## Basic Use

```c fragment
/* Excerpt: error checks and the event loop are in the complete example */
struct Window *win = IIntuition->OpenWindowTags(NULL,
    WA_Title,       "Hello",
    WA_InnerWidth,  300,
    WA_InnerHeight, 100,
    WA_CloseGadget, TRUE,
    WA_DragBar,     TRUE,
    WA_IDCMP,       IDCMP_CLOSEWINDOW,      /* the events that we want */
    TAG_DONE);

/* Later: change a property of the open window. */
IIntuition->SetWindowAttrs(win, WA_Title, "Hello again", TAG_DONE);

IIntuition->CloseWindow(win);
```

Events arrive as messages at `win->UserPort`, and only those that `WA_IDCMP` names. IDCMP is the Intuition Direct Communications Message Port. This window names no screen, so it opens on the default public screen, which is the Workbench unless the user chose another. A *public screen* is one on which other programs may open windows; `WA_PubScreenName` names a particular one, and the [glossary](../00_overview/glossary.md) has the other terms of the desktop.[^pubscreen] The [complete example](#example-two-windows-one-port-wheel) shows the loop that reads them.

### When to Use What

| Goal | Choice |
|---|---|
| Form, dialog, tool with buttons | window.class, [ReAction Basics](reaction_basics.md) |
| Game or video in a window | Intuition window, own drawing, `WA_UserPort` if there are several. Frame loop: [Full Screen and Frame Loop](../06_graphics/fullscreen_and_frame_loop.md); message classes for keys and mouse, and what to do on `IDCMP_INACTIVEWINDOW`: [Input for Games](game_input.md#the-messages-a-game-needs) |
| Full screen, pointer hidden | Own screen with `SA_LikeWorkbench` and `SA_Compositing` FALSE, a backdrop window with `WA_PointerType, POINTERTYPE_NONE` over all of it: [The Recipe for Full Screen](../06_graphics/fullscreen_and_frame_loop.md#the-recipe-for-full-screen) |
| Palette or toolbar | `WA_ToolBox`, handle `AWCODE_INTERIM` |
| Skinned window | `WA_Borderless` with `WA_AlphaClips`; keep a keyboard way to close it |
| Window that must be visible for a moment | `WindowToFront()` on a user action, not `WA_StayTop` |
| React to screen changes | `StartScreenNotifyTags()` with a port |

---

## What Changed Since AmigaOS 3.x

All 124 functions of the 3.1 library still exist ([API coverage](../15_references/os3_api_coverage.md)). What came on top:[^coverage]

| Area | AmigaOS 3.x | AmigaOS 4 |
|---|---|---|
| Screens, windows, gadgets, requesters, messages (IDCMP) | V36 to V40 | Same functions, structures and tags |
| Change window properties later | `SetWindowTitles()`, `WindowLimits()`, `ModifyIDCMP()`, ... | The same, plus `SetWindowAttrs()` (V50) |
| Hide a window | close and reopen; since 3.2 `HideWindow()`, `ShowWindow()` (V46), `WA_Hidden` | `HideWindow()`, `ShowWindow()`, `WA_Hidden` (V50) |
| Several windows on one port | `CloseWindowSafely()`, copied from the autodoc | `WA_UserPort` (V50) |
| Mouse wheel | none in V40; added in 3.2 (V47) | `IDCMP_EXTENDEDMOUSE` (V51) |
| Window shape, transparency, shadow | rectangles, opaque | `WA_ShapeRegion` (V50), `WA_Opaqueness` and others (V53) |
| Menus | `struct Menu` chains | The same, plus menu objects and context menus (V54): [Menus, Requesters and Icons](menus_requesters_icons.md) |
| GadTools gadgets and menus, ASL requesters | gadtools.library, asl.library | All 19 functions of gadtools.library behind `IGadTools->`; in asl.library only the three oldest names changed, see [API coverage](../15_references/os3_api_coverage.md). For new forms use [ReAction](reaction_basics.md) |
| MUI | separate package | Ships with the system; not described in this base, see [Sources That Use MUI](../12_toolchain/porting_3x_sources.md#sources-that-use-mui) |
| BOOPSI calls | `DoMethod()` in amiga.lib | Methods of the interface, `IIntuition->IDoMethod()` (V50) |
| Look of the system | pens in `DrawInfo` | 45 pens, gradients, images: GUI preferences (V50) |

The development went both ways: AmigaOS 3.2 has `IDCMP_EXTENDEDMOUSE`, `WA_Hidden`, `WA_PointerType` and `WA_IconifyGadget` with the values of AmigaOS 4.

---

## Where Intuition's Code Runs

Intuition is mostly not a task. It is code that runs in two places, and the gadget class code appears twice in the picture because it is the same code, called by whichever task needs it at the moment:[^twotasks]

```mermaid
flowchart TB
    HID["Mouse and keyboard drivers"] --> ID
    subgraph ID["input.device task, priority 20"]
        IH["Intuition input handler<br/>state machine: drag, menu, gadget"]
        IH -->|"BOOPSI methods"| GI["Gadget class code"]
    end
    subgraph AT["Application task"]
        APP["Program"] -->|"OpenWindow, SetWindowAttrs"| LIB["Intuition library code"]
        LIB -->|"BOOPSI methods"| GA["Gadget class code"]
    end
    IH -->|"IntuiMessage"| PORT["UserPort of the window"]
    PORT --> AT
    IH --> LOCK["Locks shared by both sides"]
    LIB --> LOCK
```

From this follow two rules, both valid since 1.x and still the cause of most freezes. Code that runs in the handler (custom gadgets, menu hooks) must not wait, print or call DOS; [BOOPSI on PowerPC](boopsi_on_ppc.md#which-task-runs-your-method) shows which code this is. And a task that holds an Intuition or layers lock while it waits for something else stops the mouse pointer and the keyboard for everybody.

The division of work also means that requests are asynchronous. `SizeWindow()`, `ActivateWindow()` and similar calls ask for a change, and the confirmation comes as a message. One call `SizeWindow(w, 20, 20)` produces, in this order: `IDCMP_NEWSIZE` with code 0 (`NSCODE_FINAL`), `IDCMP_CHANGEWINDOW`, `IDCMP_REFRESHWINDOW`.

The call only leaves a request. Intuition carries it out when it receives the next input event, and it gets one at least ten times per second, with the tick of input.device:[^sizewindow]

```mermaid
sequenceDiagram
    participant P as Program
    participant L as Intuition library code
    participant H as Intuition handler in input.device
    participant U as UserPort of the window
    P->>L: SizeWindow(w, 20, 20)
    L-->>P: returns, the window has its old size
    Note over H: next input event, or the tick
    H->>H: changes the size of the window
    H->>U: IDCMP_NEWSIZE, code NSCODE_FINAL
    H->>U: IDCMP_CHANGEWINDOW
    H->>U: IDCMP_REFRESHWINDOW
    P->>U: GetMsg(): the three messages, in this order
```

So do not read `win->Width` in the line after `SizeWindow()`. Wait for `IDCMP_NEWSIZE` or `IDCMP_CHANGEWINDOW`.

---

## Window Attributes

### Tags Added Since V50

| Tag | Since | Effect |
|---|---|---|
| `WA_UserPort` | V50 | Shared message port, see below |
| `WA_WindowBox` | V50 | Position and size as one `struct IBox` |
| `WA_Hidden` | V50 | Open without showing |
| `WA_ToolBox` | V50 | Palette window that does not take the activation |
| `WA_InFrontOf` | V50 | Place in the depth order; also `WINDOW_FRONTMOST`, `WINDOW_BACKMOST` |
| `WA_StayTop` | V50 | Always in front of normal windows |
| `WA_GrabFocus`, `WA_MouseLimits` | V50, V51 | Confine the pointer for a limited time |
| `WA_ShapeRegion`, `WA_ShapeHook` | V50 | Window that is not a rectangle |
| `WA_AutoAdjustDClip` | V50 | Move the window into the visible part of the screen |
| `WA_MenuHook`, `WA_NoMenuKeyVerify` | V50, V51 | Menu control |
| `WA_WindowName` | V51 | Stable name such as `App.Main`, for tools and preferences; not copied |
| `WA_AlphaClips`, `WA_AlphaHook`, `WA_Opaqueness`, `WA_OverrideOpaqueness`, `WA_FadeTime`, `WA_NoHitThreshold`, `WA_DropShadows` | V53 | Only with compositing, see [Compositing](../06_graphics/compositing.md#controls) |
| `WA_PointerType` | V53.37 | A pointer from the built-in set: hand, resize, forbidden, ... |
| `WA_MenuStrip`, `WA_ContextMenuHook` | V54 | [Menus](menus_requesters_icons.md) |
| `WA_IconifyGadget` | V54.31 | Iconify button. Reports `IDCMP_CLOSEWINDOW` with code 1 |

Shapes and alpha maps exclude `WA_GimmeZeroZero`.[^tags]

### Reading and Writing

Not every tag that can be set can be read:[^readable]

| Readable on 54.26 | Not readable |
|---|---|
| `WA_Opaqueness`, `WA_OverrideOpaqueness`, `WA_FadeTime`, `WA_NoHitThreshold`, `WA_DropShadows`, `WA_Hidden`, `WA_MouseQueue`, `WA_RptQueue`, `WA_WindowName`, `WA_MenuStrip`, `WA_ContextMenuHook`, `WA_InnerWidth` | `WA_StayTop`, `WA_ToolBox`, `WA_GrabFocus`, `WA_PointerType`, `WA_UserPort`, `WA_NoMenuKeyVerify`, `WA_Colors`, `WA_IconifyGadget` (unknown to this version) |

`GetWindowAttr()` returns the number of bytes, 0 for "cannot be read". The variable must have at least 4 bytes, also for a `BOOL` or `uint8` attribute. The list variants return 0 for success, otherwise **the number of the first tag that failed**.

**The list stops at the first error.** `SetWindowAttrs(w, WA_Opaqueness, 128, WA_Colors, 0, WA_Title, "new", TAG_DONE)` returns 2, and the title stays as it was. Put doubtful tags last, or set them alone.

`OpenWindowTags()` is different: there, a tag that the library does not know is no error. `WA_IconifyGadget` on 54.26 opens a normal window without the gadget and without `WFLG_HASICONIFY` in the flags. Test that flag, or let window.class make the button; see [ReAction Basics](reaction_basics.md).

A new window starts with opaqueness 255, fade time 0, hit threshold 16, mouse queue 5 and key repeat queue 3. `WA_DropShadows` comes back as `0x0000FFFF`, not as -1: the value is stored in 16 bits, so do not compare the 32-bit result with -1.

### Hidden Windows

`HideWindow()` moves the window behind all others and makes it invisible; it stays open, with its port and contents. An active window first gets `IDCMP_INACTIVEWINDOW`. `ActivateWindow()` on a hidden window has no effect.[^hide] Prefer it to closing when a tool window comes and goes. It still costs video memory: with compositing each window has a [surface](../06_graphics/compositing.md#what-a-window-costs).

### Toolbox Windows

A click in a `WA_ToolBox` window must reach the toolbox, but the document window should stay active. Intuition solves this with a short exchange. One click, as both ports see it (listed per port, so the order between the ports is not shown):

```text
document: IDCMP_INACTIVEWINDOW  code 1
document: IDCMP_ACTIVEWINDOW    code 1
toolbox:  IDCMP_ACTIVEWINDOW    code 1
toolbox:  IDCMP_INACTIVEWINDOW  code 1
```

Code 1 is `AWCODE_INTERIM` (V51). A program that saves its document or dims its cursor on `IDCMP_INACTIVEWINDOW` must ignore messages with this code. `ActivateWindow()` on a toolbox window does nothing, and whoever waits for `IDCMP_ACTIVEWINDOW` after it waits forever.[^toolbox]

### Staying in Front

A `WA_StayTop` window keeps its place when another window is sent to the front with `WindowToFront()`. Windows with this attribute can still cover each other.[^staytop]

---

## Shared Message Port

With `WA_UserPort`, all windows of a program report to one port, and `msg->IDCMPWindow` says which window a message belongs to. In 3.x this needed care: before closing, remove the messages of that window from the port, set `UserPort` to NULL, call `ModifyIDCMP()`. In AmigaOS 4, `CloseWindow()` does it all. It strips the messages of its own window and leaves those of the others. The program frees the port itself.[^shared]

---

## New and Extended Messages

Every `IntuiMessage` from Intuition is an `ExtIntuiMessage`. Since V50 it has a 32-bit code and a tag list, which is used by menu messages and is otherwise usually NULL:

```c sdk=intuition/intuition.h
struct ExtIntuiMessage
{
    struct IntuiMessage eim_IntuiMessage;
    struct TabletData  *eim_TabletData;
    ULONG               eim_LongCode; /* 32bit version of IntuiMessage.Code */
    struct TagItem     *eim_TagList;  /* optional taglist */
};
```

| Class | Code | Since | Meaning |
|---|---|---|---|
| `IDCMP_EXTENDEDMOUSE` | `IMSGCODE_INTUIWHEELDATA` (0x8000) | V51 | `IAddress` points to `struct IntuiWheelData` |
| `IDCMP_EXTENDEDKEYBOARD` | `IMSGCODE_INTUIRAWKEYDATA` (0x4000) | V51 | `IAddress` points to `struct IntuiRawKeyData` with a 16-bit key code. `libraries/keymap.h` defines three such codes, F13 to F15 (0x0103 to 0x0105); the media keys have ordinary 8-bit codes there, 0x72 to 0x77 |
| `IDCMP_ACTIVEWINDOW`, `IDCMP_INACTIVEWINDOW` | `AWCODE_INTERIM` | V51 | Toolbox click, see above |
| `IDCMP_NEWSIZE` | `NSCODE_INTERIM`, `NSCODE_FINAL` | V53.43 | During opaque resizing many interim sizes arrive; do expensive layout at the final one |
| `IDCMP_CLOSEWINDOW` | 1 | V54.31 | Iconify, not close |

Do not search for these names in the documentation; they are not reliable there. The autodoc calls the wheel code `EXMCODE_INTUIWHEELDATA`, and a comment in the header calls the key code `IMSGCODE_RAWKEYDATA`. Neither is defined anywhere in the SDK; the table has the names that compile. `IDCMP_EXTENDEDKEYBOARD` is in the header only, not in the autodoc.[^names]

The deltas of the wheel are signed. The autodoc declares the two fields unsigned, the header signed, and the header is right: an event with Y = -3 arrives as `WheelY` = -3. Only the active window receives wheel messages, and an active gadget swallows them unless it has `GA_NoFilterWheel`.[^wheel]

---

## Example: Two Windows, One Port, Wheel

The wheel changes the transparency of the active window. Links with `-lauto`.

```c
#include <proto/exec.h>
#include <proto/dos.h>
#include <proto/intuition.h>
#include <intuition/intuition.h>
#include <stdio.h>

struct View4 {
    struct Window *win;
    int32 opaque;
};

static struct Window *open_window(struct MsgPort *port, CONST_STRPTR title,
                                  CONST_STRPTR name, int32 left)
{
    return IIntuition->OpenWindowTags(NULL,
        WA_Title, title, WA_WindowName, name,
        WA_Left, left, WA_Top, 60, WA_InnerWidth, 200, WA_InnerHeight, 100,
        WA_MinWidth, 120, WA_MinHeight, 80, WA_MaxWidth, ~0, WA_MaxHeight, ~0,
        WA_CloseGadget, TRUE, WA_DragBar, TRUE, WA_DepthGadget, TRUE,
        WA_SizeGadget, TRUE, WA_Activate, TRUE,
        WA_FadeTime, 250000,                    /* microseconds */
        WA_UserPort, port,                      /* shared, never deleted by Intuition */
        WA_IDCMP, IDCMP_CLOSEWINDOW | IDCMP_NEWSIZE | IDCMP_EXTENDEDMOUSE,
        TAG_DONE);
}

static void wheel(struct View4 *v, const struct IntuiMessage *msg)
{
    const struct IntuiWheelData *w = msg->IAddress;

    if (msg->Code != IMSGCODE_INTUIWHEELDATA) return;   /* unknown structure */
    v->opaque -= w->WheelY * 16;
    if (v->opaque < 64) v->opaque = 64;
    if (v->opaque > 255) v->opaque = 255;
    IIntuition->SetWindowAttrs(v->win, WA_Opaqueness, v->opaque, TAG_DONE);
    printf("wheel %d, opaqueness %ld\n", w->WheelY, v->opaque);
}

int main(void)
{
    struct View4 v[2] = { { NULL, 255 }, { NULL, 255 } };
    struct MsgPort *port = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);
    if (port == NULL) return RETURN_FAIL;

    v[0].win = open_window(port, "One", "Demo.One", 60);
    v[1].win = open_window(port, "Two", "Demo.Two", 320);
    int rc = v[0].win != NULL || v[1].win != NULL ? RETURN_OK : RETURN_FAIL;

    while (v[0].win != NULL || v[1].win != NULL) {
        uint32 got = IExec->Wait((1UL << port->mp_SigBit) | SIGBREAKF_CTRL_C);
        struct IntuiMessage *msg;

        while ((msg = (struct IntuiMessage *)IExec->GetMsg(port)) != NULL) {
            struct View4 *who = msg->IDCMPWindow == v[0].win ? &v[0] : &v[1];
            BOOL close = FALSE;

            switch (msg->Class) {
            case IDCMP_CLOSEWINDOW:
                close = TRUE;
                break;
            case IDCMP_NEWSIZE:
                if (msg->Code == NSCODE_FINAL)      /* skip the interim sizes */
                    printf("new size %dx%d\n", who->win->Width, who->win->Height);
                break;
            case IDCMP_EXTENDEDMOUSE:
                wheel(who, msg);
                break;
            }
            IExec->ReplyMsg((struct Message *)msg);
            if (close) {                            /* after the reply */
                IIntuition->CloseWindow(who->win);  /* strips its messages */
                who->win = NULL;
            }
        }
        if (got & SIGBREAKF_CTRL_C) break;
    }
    IIntuition->CloseWindow(v[0].win);              /* NULL is allowed */
    IIntuition->CloseWindow(v[1].win);
    IExec->FreeSysObject(ASOT_PORT, port);
    return rc;
}
```

Turn the wheel by 3 and back by 1, resize a window, click the close button of the second one, then press Ctrl-C:[^example]

```text
wheel 3, opaqueness 207
wheel -1, opaqueness 223
new size 259x146
```

`SetWindowAttrs()` with `WA_Opaqueness` has no visible effect on a screen without compositing. Read `SA_Compositing` with `GetScreenAttrs()` if the program depends on it.

---

## Watching Screens and Windows

A program that wanted to know when a public screen closes, or that listed windows, polled in 3.x or patched functions. A patch of `OpenWindowTagList()` made with `SetFunction()` no longer sees the calls of native programs; this notification is the documented replacement, and [What Replaces a Patch](../00_overview/os4_for_3x_programmers.md#what-replaces-a-patch) lists the replacements for other patches. `StartScreenNotifyTags()` (V50) sends a message, a signal or calls a hook. `SNA_PubName` selects the screen, NULL means all. `SNA_Notify` selects events: screen or window opened, about to close, closed; Workbench opening and closing; locks of public screens; depth changes.

When another process opens and closes a window on Workbench, three messages arrive, `SNOTIFY_AFTER_OPENWINDOW`, `SNOTIFY_BEFORE_CLOSEWINDOW` and `SNOTIFY_AFTER_CLOSEWINDOW`, all with the same `snm_Object`. Your own actions are not reported.

Compare `snm_Object`, but do not follow the pointer: the window can be gone. It can also be NULL, usually after a failed attempt to open something. Two events are safe, `SNOTIFY_LOCKPUBSCREEN` and `SNOTIFY_UNLOCKPUBSCREEN`: there the pointer is a string that stays valid until you reply. For all others only `SNOTIFY_WAIT_REPLY` keeps the object alive, by stopping Intuition until you reply. If your program crashes in that moment, Intuition is blocked for good.[^notify]

The three messages for a window of another process, and what `SNOTIFY_WAIT_REPLY` changes:

```mermaid
sequenceDiagram
    participant O as Other process
    participant I as Intuition
    participant W as Your program, port from SNA_MsgPort
    W->>I: StartScreenNotifyTags(SNA_PubName, SNA_MsgPort, SNA_Notify)
    O->>I: OpenWindow()
    I->>W: SNOTIFY_AFTER_OPENWINDOW with snm_Object
    O->>I: CloseWindow()
    I->>W: SNOTIFY_BEFORE_CLOSEWINDOW, the same snm_Object
    alt SNOTIFY_WAIT_REPLY is set
        Note over I: waits, the window still exists
        W-->>I: ReplyMsg()
    else not set
        Note over I: goes on at once, snm_Object may already be invalid
    end
    I->>W: SNOTIFY_AFTER_CLOSEWINDOW, the same snm_Object
    W->>I: EndScreenNotify()
```

The most useful case is `SNOTIFY_BEFORE_CLOSEWB`: close or iconify the windows, so that the user can change the screen mode without a "please close all windows" requester.

---

## Shared Pictures

`ObtainBitMapSource()` loads a picture through datatypes, `ObtainBitMapInstance()` converts it for a screen. Both keep a system-wide cache with use counts: two requests for one PNG file give the same source, the same instance and the same `struct BitMap`, and the entry goes with the last release. An instance also contains a backfill hook, optionally with a gradient, ready for `WA_BackFill`.[^bitmaps]

Never draw into such a bitmap. It belongs to everyone.

---

## Look and Preferences

`DrawInfo` has version 3 with 45 pens, a pointer to its screen and an opaque handle to the GUI settings. `GetGUIAttrs()` reads the settings behind the handle: frame style, scroller style, fonts, spacing. The header states that applications should treat them as read-only and that only the system component IPrefs may change the global ones.[^look]

Do not trust `dri_Depth`. It was 8 on a screen whose bitmap has depth 24. Use `GetBitMapAttr(screen->RastPort.BitMap, BMA_DEPTH)` for decisions about color.

For custom drawing in the style of the system there are `ShadeRect()`, `DrawGradient()`, `EmbossDisableRect()` and `DoScrollHook()` (all V50, with autodocs).

### Functions Without Documentation

These methods are in `interfaces/intuition.h` but in no autodoc: `DrawSysImage()`, `FindMenuKey()`, `GetMarkedBlock()`, `SetMarkedBlock()`, `LockGUIPrefs()`, `OpenGUIPlugin()`, `ObtainIPluginList()`, `SetScreenBitMapInstance()`, `DisableTemplateRGB()`, `SetDisplayBeepHook()`, `IntuitionControl()`, and the class functions `FindClass()` and `LockClassList()`.[^undocumented] For `IntuitionControl()` the header adds: "No public tags defined so far". Do not build on them without tests.

---

## Best Practices

1. Set and read window properties through tags, never through the fields of `struct Window`.
2. Request only the message classes that you handle.
3. Copy what you need from a message, reply it, then act.
4. Use one port for all windows of a program, with `WA_UserPort`.
5. Ignore `AWCODE_INTERIM`, and do expensive layout only at `NSCODE_FINAL`.
6. Give each window a `WA_WindowName`.
7. Put doubtful tags last in `SetWindowAttrs()`: the list stops at the first error.
8. Test the version of the library before you rely on a tag that is newer than V50.
9. Clear the VERIFY flags before a DOS call.

---

## Pitfalls

### Nested LockScreen()

`LockScreen()` (V50) freezes the display for special drawing, such as dragging. The second call of the same task fails, as the autodoc says. It also does something that the autodoc does not say:

```c fragment
/* Fragment: never do this. */
IIntuition->LockScreen(screen, 100000);          /* TRUE */
IIntuition->LockScreen(screen, 100000);          /* FALSE, "already locked" */
IIntuition->UnlockScreen(screen);
```

Shortly after the unlock, input.device crashes with an access to an invalid address, called from intuition.library. From then on no window can be opened or closed by any program. A single lock and unlock does no harm.[^lockscreen] Keep one lock per screen in your program and never call the function to find out whether the screen is locked. Whether a second *task* that runs into the time limit causes the same was not tested.

### Closing Before the Reply

```c fragment
/* Fragment: wrong. CloseWindow() frees or strips the message you still hold. */
if (msg->Class == IDCMP_CLOSEWINDOW) IIntuition->CloseWindow(win);
IExec->ReplyMsg((struct Message *)msg);
```

```c fragment
/* Fragment: right. */
BOOL close = msg->Class == IDCMP_CLOSEWINDOW;

IExec->ReplyMsg((struct Message *)msg);
if (close) IIntuition->CloseWindow(win);
```

### VERIFY Messages and DOS

```c fragment
/* Fragment: wrong. If Open() shows a requester, both sides wait. */
file = IDOS->Open(name, MODE_OLDFILE);
```

With `IDCMP_MENUVERIFY`, `IDCMP_SIZEVERIFY` or `IDCMP_REQVERIFY`, Intuition waits for your reply. If your task is inside a DOS call that opened a requester, both wait for each other. A timeout limits the damage since V36, but the user sees a frozen system.[^verify]

```mermaid
sequenceDiagram
    participant P as Program
    participant D as DOS call
    participant I as Intuition
    P->>D: Open()
    D->>I: requester for the user
    Note over P: sleeps inside Open() until the requester is answered
    I->>P: VERIFY message at the UserPort
    Note over I: waits for the reply
    Note over P,I: nobody replies, the user sees a frozen system
    I->>I: timeout: stops waiting for the reply
```

*The program can only reply after `Open()` has returned, and `Open()` returns only after the user has answered. Intuition's handler [gives up after 30 ticks](input_path.md#station-3-intuitions-handler), about 3 s. The autodoc of `ModifyIDCMP()` calls the duration "user specified"; where a user would set it is not documented, and the handler examined counts a fixed 30.*

Clear these flags before file access:

```c fragment
/* Fragment: right. */
uint32 flags = win->IDCMPFlags;

IIntuition->ModifyIDCMP(win, flags & ~(IDCMP_MENUVERIFY | IDCMP_SIZEVERIFY | IDCMP_REQVERIFY));
file = IDOS->Open(name, MODE_OLDFILE);
IIntuition->ModifyIDCMP(win, flags);
```

### Assuming a Version

`WA_IconifyGadget` is silently ignored before V54.31. Methods of the interface must be checked as described in [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md).

### What a 3.x Programmer Will Get Wrong

- Taking `RPort->BitMap` of a window as the memory where its picture is. It names the screen; see [Compositing](../06_graphics/compositing.md#surfaces). As `BMATags_Friend` of a new bitmap it is still the right argument: a friend only supplies the pixel format.
- Double buffering an own screen out of habit with `AllocScreenBuffer()` and `ChangeScreenBuffer()`. The calls exist, but first read [Getting the Picture to the Monitor](../06_graphics/fullscreen_and_frame_loop.md#getting-the-picture-to-the-monitor), which compares the copy after the vertical blank with the flip.
- Waiting for wheel events as raw key codes 0x7A and 0x7B, the convention of 3.x (`RAWKEY_WHEEL_UP` in the NDK 3.2). Request `IDCMP_EXTENDEDMOUSE`.
- `SetPointer()` with sprite data for a wait pointer. Use `WA_BusyPointer` or `WA_PointerType`.

---

## Compared With Other Systems

| | AmigaOS 4 | AmigaOS 3.x | Linux (X11, Wayland) | Windows |
|---|---|---|---|---|
| Who manages windows | Intuition, code in the caller and in input.device | the same | X11: a display server and a window manager; Wayland: a compositor, which is also the display server | the system itself |
| How events arrive | messages at a port, one or several windows | the same | events on a connection | message queue of a thread |
| Choice of events | `WA_IDCMP` | the same | event mask, Wayland listeners | every message arrives; the rest goes to `DefWindowProc()` |
| Change a property later | `SetWindowAttrs()` | one function per property | window properties, protocol requests | `SetWindowLongPtr()` and others |
| Transparent windows | with compositing, V53 | none | compositor | layered windows, desktop compositor |

AmigaOS has no window manager process to restart and no protocol between client and server.[^others] Your drawing calls and part of your gadget code execute inside shared system state. A program that crashes with a lock held takes the desktop with it.

---

## References

- SDK 54.25: `intuition/intuition.h`, `intuition/screens.h`, `intuition/gui.h`, `intuition/notify.h`, `intuition/bitmapshare.h`, `interfaces/intuition.h`
- SDK autodocs: `intuition.doc`
- NDK 3.2 R4: `intuition/intuition.h`, for the comparison
- x5000-emu, `docs/os4-internals.md` §6

## See Also

- [ReAction Basics](reaction_basics.md)
- [BOOPSI on PowerPC](boopsi_on_ppc.md)
- [Menus, Requesters and Icons](menus_requesters_icons.md)
- [Input for Games](game_input.md) — the classic IDCMP classes for keys and mouse, key codes, pointer, focus
- [Workbench Start](workbench_startup.md) — what a program started by a double click receives
- [Full Screen and Frame Loop](../06_graphics/fullscreen_and_frame_loop.md)
- [Compositing](../06_graphics/compositing.md)
- [Displays and Modes](../06_graphics/displays_and_modes.md)
- [Messages and Signals](../03_exec/messages_and_signals.md)

[^coverage]: `intuition/intuition.h`, `intuition/screens.h` and `intuition.doc`. The functions and values of 3.2 are from the [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2) R4, compared with SDK 54.25.
[^twotasks]: x5000-emu, `docs/os4-internals.md` §6. The messages after `SizeWindow()` were recorded on the emulated X5000, like all behavior described in this article: with 54.26, most of it repeated on 54.28 with the same results.
[^pubscreen]: `intuition/intuition.h`, comments at `WA_PubScreenName` and `WA_PubScreen`; `intuition.doc/GetDefaultPubScreen` (a visitor window opens on the default public screen "without specifying the name", and the name is "Workbench" if no default was set).
[^tags]: `intuition/intuition.h` and `intuition.doc/OpenWindowTagList`.
[^readable]: Found by calling `GetWindowAttr()` with each tag on 54.26, which does not know `WA_IconifyGadget`. The return values are also in the autodoc; defaults and the stop at the first error were tested.
[^hide]: Documented in `intuition.doc/HideWindow`, and tested.
[^toolbox]: The click was injected with `AddIEvents()`. The endless wait is a warning in `intuition.doc/ActivateWindow`.
[^staytop]: First sentence tested, second from `intuition.doc/OpenWindowTagList`.
[^shared]: Tested with two windows on one port, both resized, messages of both waiting. After `CloseWindow(a)` the port held only the three messages of `b`; after `CloseWindow(b)` it was empty and still valid.
[^names]: Classes and codes from `intuition/intuition.h` and `intuition.doc/ModifyIDCMP`. The two wrong names were searched for in all headers, autodocs and examples of SDK 54.25. The tag list was NULL in every message of our tests that did not come from a menu.
[^wheel]: `intuition.doc/ModifyIDCMP` and `intuition/intuition.h`; the sign was tested with an injected event.
[^notify]: Documented in `intuition.doc/StartScreenNotifyTagList`; the three messages and the silence about own windows were tested.
[^bitmaps]: Cache tested, the second request with `BMS_NoDiskIO`. The backfill hook is in `intuition.doc/ObtainBitMapInstanceA`.
[^look]: `intuition/screens.h` and `intuition/gui.h`; version, pens and depth were read on the emulated X5000.
[^undocumented]: From a search over all autodocs of SDK 54.25; the quotation is from `intuition/intuition.h`.
[^example]: Run on the emulated X5000 with injected events.
[^lockscreen]: Intuition 54.26: all three runs, with time limits of 1,000 and 200,000 µs for the second call. 54.28 (FE Update 2): the same in one run. Emulated X5000.
[^verify]: Documented in `intuition.doc/ModifyIDCMP`.
[^others]: AmigaOS 3.x: [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2), `intuition.doc` and `intuition/intuition.h`. Linux: [X11 protocol](https://www.x.org/releases/current/doc/xproto/x11protocol.html) for connection and event mask, [ICCCM](https://www.x.org/releases/current/doc/xorg-docs/icccm/icccm.html) for window properties, [Wayland architecture](https://wayland.freedesktop.org/architecture.html), [client library](https://wayland.freedesktop.org/docs/html/apb.html) for listeners, [xdg-shell](https://wayland.app/protocols/xdg-shell) for requests such as the title. Windows: Microsoft, [windows](https://learn.microsoft.com/en-us/windows/win32/winmsg/about-windows), [messages and message queues](https://learn.microsoft.com/en-us/windows/win32/winmsg/about-messages-and-message-queues), [`DefWindowProc()`](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-defwindowprocw), [`SetWindowLongPtr()`](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setwindowlongptrw), [layered windows](https://learn.microsoft.com/en-us/windows/win32/winmsg/window-features), [Desktop Window Manager](https://learn.microsoft.com/en-us/windows/win32/dwm/dwm-overview).
[^sizewindow]: `intuition.doc/SizeWindow`: the window is sized "the next time Intuition receives an input event", at least ten times per second. That this work is done in the task of input.device is our conclusion from the methods that a gadget receives there after `SizeWindow()`, see [BOOPSI on PowerPC](boopsi_on_ppc.md#which-task-runs-your-method).
