[← Home](../README.md) · [User Interface](README.md)

# Intuition in AmigaOS 4 — A Window You Can Change While It Is Open

<!-- type: concept -->

> **Applies to**: AmigaOS 4.0 (V50) to 4.1 FE, intuition.library 54.26 and 54.28; items of V54.31 are marked and do not exist in these versions

A 3.x program opens its window on AmigaOS 4 without a change, and then two things surprise its author. The mouse wheel does nothing, because wheel events come in a message class that 3.x did not have. And `window->Flags` says nothing about transparency, because the new properties of a window are not in `struct Window` at all.

They are attributes. In 3.x, `OpenWindowTags()` took tags once, and each later change needed a function of its own, if there was one. AmigaOS 4 treats **a window or screen as an object with attributes that can be read and changed at any time**: `SetWindowAttrs()` and `GetWindowAttrs()` accept many of the same tags for the life of the window. So use tags and attributes, and never write to the fields of `struct Window`. For a form with buttons, do not use Intuition directly but [ReAction](reaction_basics.md).

---

## Nothing Was Taken Away

All 124 functions of the 3.1 library still exist ([API coverage](../15_references/os3_api_coverage.md)). What came on top:[^coverage]

| Area | AmigaOS 3.x | AmigaOS 4 |
|---|---|---|
| Screens, windows, gadgets, requesters, messages (IDCMP, Intuition Direct Communications Message Port) | V36 to V40 | Same functions, structures and tags |
| Change window properties later | `SetWindowTitles()`, `WindowLimits()`, `ModifyIDCMP()`, ... | The same, plus `SetWindowAttrs()` (V50) |
| Hide a window | close and reopen | `HideWindow()`, `ShowWindow()`, `WA_Hidden` (V50) |
| Several windows on one port | `CloseWindowSafely()`, copied from the autodoc | `WA_UserPort` (V50) |
| Mouse wheel | none in V40; added in 3.2 (V47) | `IDCMP_EXTENDEDMOUSE` (V51) |
| Window shape, transparency, shadow | rectangles, opaque | `WA_ShapeRegion` (V50), `WA_Opaqueness` and others (V53) |
| Menus | `struct Menu` chains | The same, plus menu objects and context menus (V54) |
| BOOPSI calls | `DoMethod()` in amiga.lib | Methods of the interface, `IIntuition->IDoMethod()` (V50) |
| Look of the system | pens in `DrawInfo` | 45 pens, gradients, images: GUI preferences (V50) |

The development went both ways: AmigaOS 3.2 has `IDCMP_EXTENDEDMOUSE`, `WA_Hidden`, `WA_PointerType` and `WA_IconifyGadget` with the values of AmigaOS 4.

---

## Two Tasks Share One Intuition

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
| `IDCMP_EXTENDEDKEYBOARD` | `IMSGCODE_INTUIRAWKEYDATA` (0x4000) | V51 | `IAddress` points to `struct IntuiRawKeyData`, 16-bit key codes, for example media keys |
| `IDCMP_ACTIVEWINDOW`, `IDCMP_INACTIVEWINDOW` | `AWCODE_INTERIM` | V51 | Toolbox click, see above |
| `IDCMP_NEWSIZE` | `NSCODE_INTERIM`, `NSCODE_FINAL` | V53.43 | During opaque resizing many interim sizes arrive; do expensive layout at the final one |
| `IDCMP_CLOSEWINDOW` | 1 | V54.31 | Iconify, not close |

Do not search for these names in the documentation; they are not reliable there. The autodoc calls the wheel code `EXMCODE_INTUIWHEELDATA`, and a comment in the header calls the key code `IMSGCODE_RAWKEYDATA`. Neither is defined anywhere in the SDK; the table has the names that compile. `IDCMP_EXTENDEDKEYBOARD` is in the header only, not in the autodoc.[^names]

The deltas of the wheel are signed. The autodoc declares the two fields unsigned, the header signed, and the header is right: an event with Y = -3 arrives as `WheelY` = -3. Only the active window receives wheel messages, and an active gadget swallows them unless it has `GA_NoFilterWheel`.[^wheel]

---

## Watching Screens and Windows

A program that wanted to know when a public screen closes, or that listed windows, polled in 3.x or patched functions. `StartScreenNotifyTags()` (V50) sends a message, a signal or calls a hook. `SNA_PubName` selects the screen, NULL means all. `SNA_Notify` selects events: screen or window opened, about to close, closed; Workbench opening and closing; locks of public screens; depth changes.

When another process opens and closes a window on Workbench, three messages arrive, `SNOTIFY_AFTER_OPENWINDOW`, `SNOTIFY_BEFORE_CLOSEWINDOW` and `SNOTIFY_AFTER_CLOSEWINDOW`, all with the same `snm_Object`. Your own actions are not reported.

Compare `snm_Object`, but do not follow the pointer: the window can be gone. It can also be NULL, usually after a failed attempt to open something. Two events are safe, `SNOTIFY_LOCKPUBSCREEN` and `SNOTIFY_UNLOCKPUBSCREEN`: there the pointer is a string that stays valid until you reply. For all others only `SNOTIFY_WAIT_REPLY` keeps the object alive, by stopping Intuition until you reply. If your program crashes in that moment, Intuition is blocked for good.[^notify]

The most useful case is `SNOTIFY_BEFORE_CLOSEWB`: close or iconify the windows, so that the user can change the screen mode without a "please close all windows" requester.

---

## Shared Pictures

`ObtainBitMapSource()` loads a picture through datatypes, `ObtainBitMapInstance()` converts it for a screen. Both keep a system-wide cache with use counts: two requests for one PNG file give the same source, the same instance and the same `struct BitMap`, and the entry goes with the last release. An instance also contains a backfill hook, optionally with a gradient, ready for `WA_BackFill`.[^bitmaps]

Never draw into such a bitmap. It belongs to everyone.

## Look and Preferences

`DrawInfo` has version 3 with 45 pens, a pointer to its screen and an opaque handle to the GUI settings. `GetGUIAttrs()` reads the settings behind the handle: frame style, scroller style, fonts, spacing. The header states that applications should treat them as read-only and that only the system component IPrefs may change the global ones.[^look]

Do not trust `dri_Depth`. It was 8 on a screen whose bitmap has depth 24. Use `GetBitMapAttr(screen->RastPort.BitMap, BMA_DEPTH)` for decisions about color.

For custom drawing in the style of the system there are `ShadeRect()`, `DrawGradient()`, `EmbossDisableRect()` and `DoScrollHook()` (all V50, with autodocs).

### Functions Without Documentation

These methods are in `interfaces/intuition.h` but in no autodoc: `DrawSysImage()`, `FindMenuKey()`, `GetMarkedBlock()`, `SetMarkedBlock()`, `LockGUIPrefs()`, `OpenGUIPlugin()`, `ObtainIPluginList()`, `SetScreenBitMapInstance()`, `DisableTemplateRGB()`, `SetDisplayBeepHook()`, `IntuitionControl()`, and the class functions `FindClass()` and `LockClassList()`.[^undocumented] For `IntuitionControl()` the header adds: "No public tags defined so far". Do not build on them without tests.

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

## When to Use What

| Goal | Choice |
|---|---|
| Form, dialog, tool with buttons | window.class, [ReAction Basics](reaction_basics.md) |
| Game or video in a window | Intuition window, own drawing, `WA_UserPort` if there are several |
| Full screen without compositing | Own screen, `SA_Compositing` FALSE; see [Displays and Modes](../06_graphics/displays_and_modes.md) |
| Palette or toolbar | `WA_ToolBox`, handle `AWCODE_INTERIM` |
| Skinned window | `WA_Borderless` with `WA_AlphaClips`; keep a keyboard way to close it |
| Window that must be visible for a moment | `WindowToFront()` on a user action, not `WA_StayTop` |
| React to screen changes | `StartScreenNotifyTags()` with a port |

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

### Reply First, Then Close

```c fragment
/* Fragment: wrong. CloseWindow() frees or strips the message you still hold. */
if (msg->Class == IDCMP_CLOSEWINDOW) IIntuition->CloseWindow(win);
IExec->ReplyMsg((struct Message *)msg);
```

Copy what you need, reply, then act. The example does this with a flag.

### VERIFY Messages and DOS

With `IDCMP_MENUVERIFY`, `IDCMP_SIZEVERIFY` or `IDCMP_REQVERIFY`, Intuition waits for your reply. If your task is inside a DOS call that opened a requester, both wait for each other. A timeout limits the damage since V36, but the user sees a frozen system. Clear these flags with `ModifyIDCMP()` before file access.[^verify]

### Assuming a Version

`WA_IconifyGadget` is silently ignored before V54.31. Methods of the interface must be checked as described in [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md).

### What a 3.x Programmer Will Get Wrong

- Taking `RPort->BitMap` of a window as the memory where its picture is. It names the screen; see [Compositing](../06_graphics/compositing.md#surfaces).
- Waiting for wheel events as raw key codes 0x7A and 0x7B, the convention of 3.x (`RAWKEY_WHEEL_UP` in the NDK 3.2). Request `IDCMP_EXTENDEDMOUSE`.
- `SetPointer()` with sprite data for a wait pointer. Use `WA_BusyPointer` or `WA_PointerType`.

### What a Linux Programmer Will Get Wrong

There is no window manager process to restart and no protocol between client and server. Your drawing calls and part of your gadget code execute inside shared system state. A program that crashes with a lock held takes the desktop with it.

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
- [Compositing](../06_graphics/compositing.md)
- [Displays and Modes](../06_graphics/displays_and_modes.md)
- [Messages and Signals](../03_exec/messages_and_signals.md)

[^coverage]: `intuition/intuition.h`, `intuition/screens.h` and `intuition.doc`. The values of 3.2 were compared in the NDK 3.2 R4 and SDK 54.25.
[^twotasks]: x5000-emu, `docs/os4-internals.md` §6. The messages after `SizeWindow()` were recorded on the emulated X5000, like all behavior described in this article: with 54.26, most of it repeated on 54.28 with the same results.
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
