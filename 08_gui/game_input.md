[← Home](../README.md) · [User Interface](README.md)

# Input for Games — Raw Keys, Qualifiers, Mouse Buttons and Relative Movement, Pointer

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 FE, intuition.library V50 and later; `WA_PointerType` needs V53.37. Written from the SDK 54.25 headers and autodocs; the example compiles and was not run

## Overview

A game on AmigaOS 4 reads keyboard and mouse from the **message port of its window**. Intuition, the window system, sends one message per key press, key release, button and mouse movement to the window that is active. This page lists the message classes a game needs, the codes of the usual game keys, the bits for Shift, Ctrl and Alt, and the window attributes that give relative mouse movement, keep the right button from opening menus, hide the pointer and keep it inside the window.

There is **no call that answers "which keys are down now"**. A PC game asks for the keyboard state once per frame; here the program gets the changes and keeps the state itself, in an array of its own. That costs ten lines, and two details decide whether it works: a held key repeats, and the repeated messages must not count as new presses; and when the window loses the focus, the release messages go elsewhere, so the array must be cleared.

You should have seen a window opened and its messages read: [Intuition in AmigaOS 4](intuition_os4.md#basic-use). Gamepads and joysticks do not come through the window; they are the subject of [AmigaInput](../09_devices/amigainput.md). What happens to a key before it becomes a message is in [The Input Path](input_path.md). The frame loop around the input code, and the pointer on a screen of your own, are in [Full Screen and Frame Loop](../06_graphics/fullscreen_and_frame_loop.md).

---

## Basic Use

Ask for the classes when the window is opened, then handle each message by its class:

```c fragment
/* Fragment: the tags a game adds to OpenWindowTags() */
WA_IDCMP,       IDCMP_RAWKEY | IDCMP_MOUSEBUTTONS | IDCMP_MOUSEMOVE | IDCMP_DELTAMOVE |
                IDCMP_ACTIVEWINDOW | IDCMP_INACTIVEWINDOW | IDCMP_CLOSEWINDOW,
WA_ReportMouse, TRUE,               /* without it no IDCMP_MOUSEMOVE arrives */
WA_RMBTrap,     TRUE,               /* the right button is a button, not the menu */
WA_Activate,    TRUE,

/* Fragment: in the loop, for each message m taken with GetMsg() */
switch (m->Class) {
case IDCMP_RAWKEY:
    if (!(m->Qualifier & IEQUALIFIER_REPEAT))            /* ignore key repeat */
        down[m->Code & 0x7F] = !(m->Code & IECODE_UP_PREFIX);
    break;
case IDCMP_MOUSEMOVE:                                    /* deltas, because of IDCMP_DELTAMOVE */
    dx += m->MouseX;
    dy += m->MouseY;
    break;
case IDCMP_INACTIVEWINDOW:
    memset(down, 0, sizeof(down));                       /* the releases will not come */
    break;
}
```

`down[]` is the keyboard state: 128 bytes, indexed by raw key code. The game logic reads it once per frame, the way it would read the result of a state query on another system.

### Which Source for Which Input

```mermaid
flowchart TD
    Q{"What does the<br/>game read?"}
    Q -- "keys as buttons:<br/>move, jump, fire" --> RK["IDCMP_RAWKEY:<br/>position codes, press and release"]
    Q -- "typed text:<br/>name, chat" --> TX["IDCMP_RAWKEY, converted<br/>with MapRawKey()"]
    Q -- "mouse as a pointer:<br/>menus, strategy" --> MA["IDCMP_MOUSEMOVE alone:<br/>position in the window"]
    Q -- "mouse look" --> MD["IDCMP_MOUSEMOVE with IDCMP_DELTAMOVE,<br/>pointer hidden and confined"]
    Q -- "gamepad, joystick" --> AI["AmigaInput,<br/>polled once per frame"]
    RK --> ST["State array of the program,<br/>cleared on IDCMP_INACTIVEWINDOW"]
    TX --> ST
```

---

## The Messages a Game Needs

Every message is a `struct IntuiMessage`. The class says what happened, and four fields carry the data:[^classes]

| Class | Sent when | `Code` | Other fields |
|---|---|---|---|
| `IDCMP_RAWKEY` | a key goes down, repeats or goes up | raw key code, bit 7 (`IECODE_UP_PREFIX`) set for the release | `Qualifier`; `IAddress` points to the codes of the keys before it, for dead keys |
| `IDCMP_MOUSEBUTTONS` | a button changes and Intuition does not use the click itself | `SELECTDOWN`, `SELECTUP`, `MENUDOWN`, `MENUUP`, `MIDDLEDOWN`, `MIDDLEUP` | `MouseX`, `MouseY`: position in the window |
| `IDCMP_MOUSEMOVE` | the mouse moves; needs `WA_ReportMouse` | — | `MouseX`, `MouseY`: position, or the movement if `IDCMP_DELTAMOVE` is set too |
| `IDCMP_EXTENDEDMOUSE` (V51) | the wheel turns | `IMSGCODE_INTUIWHEELDATA` | `IAddress` points to `struct IntuiWheelData`; see [New and Extended Messages](intuition_os4.md#new-and-extended-messages) |
| `IDCMP_ACTIVEWINDOW` | the window gets the focus | — | take the mouse again |
| `IDCMP_INACTIVEWINDOW` | the window loses the focus | — | clear the key state, pause, release the mouse |
| `IDCMP_NEWSIZE` | the window has a new size | — | read `Width` and `Height` of the window |
| `IDCMP_CLOSEWINDOW` | the close gadget was clicked | — | end the program |
| `IDCMP_INTUITICKS` | about ten times per second while the window is active | — | a slow clock; this page uses it to renew `WA_GrabFocus` |

All input classes reach only the active window. `Seconds` and `Micros` of the message are the time of the event, not the time you read it; what clock that is, is described in [The Clock of the Messages](input_path.md#the-clock-of-the-messages).

Copy what you need and reply to the message at once. Intuition keeps sending while a program holds messages, and for mouse movement it stops at the number given with `WA_MouseQueue` and drops further movement until the program replies.[^queue] A game that takes all waiting messages once per frame is on the safe side.

---

## Keys

### Raw Key Codes

A raw key code names a **position on the keyboard**, not a character. The key right of Caps Lock has code 0x20 on every keyboard: it is `A` on a US or German layout and `Q` on a French one. That is what a game wants for movement keys: "W, A, S, D" means four positions under the left hand, whatever is printed on them.

The codes are those of the classic Amiga keyboard; the driver of a USB keyboard translates into them. The letter and digit keys follow the rows. This first table is taken from the raw key table of the AmigaOS wiki, because the SDK headers do not list these keys; of its codes only 0x20 was seen on a running system here:

| Row (US legend) | Codes |
|---|---|
| `` ` `` `1` `2` … `9` `0` `-` `=` | 0x00, 0x01 to 0x0A, 0x0B, 0x0C |
| `Q` `W` `E` `R` `T` `Y` `U` `I` `O` `P` | 0x10 to 0x19 |
| `A` `S` `D` `F` `G` `H` `J` `K` `L` | 0x20 to 0x28 |
| `Z` `X` `C` `V` `B` `N` `M` | 0x31 to 0x37 |
| Numeric pad `0`; `1` `2` `3`; `4` `5` `6`; `7` `8` `9` | 0x0F; 0x1D to 0x1F; 0x2D to 0x2F; 0x3D to 0x3F |
| Numeric pad `.` `-` `+` `Enter` | 0x3C, 0x4A, 0x5E, 0x43 |

So W, A, S and D are 0x11, 0x20, 0x21 and 0x22. The SDK has **no names for the letter and digit keys**; define your own. For the keys that are the same on all keyboards it has names, in `libraries/keymap.h`:[^codes]

| Key | Name | Code |
|---|---|---|
| Space | `RAWKEY_SPACE` | 0x40 |
| Backspace, Tab | `RAWKEY_BACKSPACE`, `RAWKEY_TAB` | 0x41, 0x42 |
| Enter (numeric pad), Return | `RAWKEY_ENTER`, `RAWKEY_RETURN` | 0x43, 0x44 |
| Esc | `RAWKEY_ESC` | 0x45 |
| Del, Insert | `RAWKEY_DEL`, `RAWKEY_INSERT` | 0x46, 0x47 |
| Page Up, Page Down | `RAWKEY_PAGEUP`, `RAWKEY_PAGEDOWN` | 0x48, 0x49 |
| Cursor up, down, right, left | `RAWKEY_CRSRUP`, `RAWKEY_CRSRDOWN`, `RAWKEY_CRSRRIGHT`, `RAWKEY_CRSRLEFT` | 0x4C, 0x4D, 0x4E, 0x4F |
| F1 to F10 | `RAWKEY_F1` to `RAWKEY_F10` | 0x50 to 0x59 |
| F11, F12 | `RAWKEY_F11`, `RAWKEY_F12` | 0x4B, 0x6F |
| Help | `RAWKEY_HELP` | 0x5F |
| Left Shift, right Shift | `RAWKEY_LSHIFT`, `RAWKEY_RSHIFT` | 0x60, 0x61 |
| Caps Lock | `RAWKEY_CAPSLOCK` | 0x62 |
| Ctrl | `RAWKEY_LCTRL` | 0x63; the header notes that the right Ctrl key gives the same code |
| Left Alt, right Alt | `RAWKEY_LALT`, `RAWKEY_RALT` | 0x64, 0x65 |
| Left and right Amiga key (Windows key on a PC keyboard) | `RAWKEY_LCOMMAND`, `RAWKEY_RCOMMAND` | 0x66, 0x67 |
| Home, End | `RAWKEY_HOME`, `RAWKEY_END` | 0x70, 0x71 |

Insert, Page Up, Page Down, F11, F12, Home and End are marked "not on classic keyboards" in the header: a Classic Amiga with its own keyboard cannot produce them, so do not make them the only way to an action. `intuition/intuition.h` has a second set of names for the cursor keys, `CURSORUP`, `CURSORDOWN`, `CURSORLEFT` and `CURSORRIGHT`, with the same values.

A release has the same code with bit 7 set: `m->Code & IECODE_UP_PREFIX` is the test, `m->Code & 0x7F` the key. Codes fit in 7 bits, which is why the state array has 128 entries. Keys with 16-bit codes, F13 to F15 in the header, arrive in a class of their own, `IDCMP_EXTENDEDKEYBOARD` (V51), which a game rarely needs.

### Qualifiers: Shift, Ctrl, Alt

The field `Qualifier` of **every** input message, mouse messages included, holds the state of the modifier keys and mouse buttons at the time of the event. The bits are in `devices/inputevent.h`:

| Bit | Value | Set while |
|---|---|---|
| `IEQUALIFIER_LSHIFT`, `IEQUALIFIER_RSHIFT` | 0x0001, 0x0002 | a Shift key is down |
| `IEQUALIFIER_CAPSLOCK` | 0x0004 | Caps Lock is on |
| `IEQUALIFIER_CONTROL` | 0x0008 | Ctrl is down |
| `IEQUALIFIER_LALT`, `IEQUALIFIER_RALT` | 0x0010, 0x0020 | an Alt key is down |
| `IEQUALIFIER_LCOMMAND`, `IEQUALIFIER_RCOMMAND` | 0x0040, 0x0080 | an Amiga key is down |
| `IEQUALIFIER_NUMERICPAD` | 0x0100 | the key of this message is on the numeric pad |
| `IEQUALIFIER_REPEAT` | 0x0200 | this message is a key repeat, not a new press |
| `IEQUALIFIER_MIDBUTTON`, `IEQUALIFIER_RBUTTON`, `IEQUALIFIER_LEFTBUTTON` | 0x1000, 0x2000, 0x4000 | a mouse button is down |
| `IEQUALIFIER_RELATIVEMOUSE` | 0x8000 | the mouse values of the event are movements |

The modifier keys also send `IDCMP_RAWKEY` messages of their own, with the codes 0x60 to 0x67. For "Shift is held, so run", either source works: the entry in your state array, or the qualifier of the latest message. The array is the better habit, because it is also right while no message arrives.

### Key Repeat

A key that is held sends its press again and again, at the rate of the user's preferences. Each repeated message has `IEQUALIFIER_REPEAT` set, and there is one release at the end. For the state array, skip the repeated messages, as the fragment above does: they change nothing. For a text field, use them: that is what makes a held Backspace delete a word.

### Text in a Game: Releases and Characters Together

`IDCMP_VANILLAKEY` delivers characters after the keymap of the user was applied, and is the simple way to read text. But a window that asks for `IDCMP_RAWKEY` and `IDCMP_VANILLAKEY` together **never sees a key release**, a side effect that the autodoc states plainly.[^vanilla] A game needs the releases. Two ways out:

1. **Ask for `IDCMP_RAWKEY` only and convert yourself**, with `MapRawKey()` of keymap.library. Build an input event from the message, and the call returns the characters that the key produces with the current qualifiers, in the user's keymap:

   ```c fragment
   /* Fragment: m is an IDCMP_RAWKEY message for a press; call before ReplyMsg() */
   struct InputEvent ie = { 0 };
   char text[8];

   ie.ie_Class        = IECLASS_RAWKEY;
   ie.ie_Code         = m->Code;
   ie.ie_Qualifier    = m->Qualifier;
   ie.ie_EventAddress = *(APTR *)m->IAddress;     /* the keys before it: dead keys */
   int16 n = IKeymap->MapRawKey(&ie, text, sizeof(text), NULL);   /* NULL: default keymap */
   /* n > 0: n bytes in text, not terminated; n == 0: no character; -1: buffer too small */
   ```

   The characters are in the character set of the keymap, one byte each, not UTF-8; see [Locale and Character Sets](../11_libraries/locale_and_charsets.md).

2. **Switch the classes while text is entered**: `IIntuition->ModifyIDCMP(win, flags)` with `IDCMP_VANILLAKEY` added when the text field opens, and without it when it closes. Clear the state array at both changes.

The first way also gives you the name of a key for a "press the key for Jump" screen: convert the code without qualifiers and show the character.

---

## Mouse

### Buttons

`IDCMP_MOUSEBUTTONS` reports each change with a code: `SELECTDOWN` and `SELECTUP` for the left button, `MENUDOWN` and `MENUUP` for the right, `MIDDLEDOWN` and `MIDDLEUP` for the middle one. The release codes are the press codes with `IECODE_UP_PREFIX`. `MouseX` and `MouseY` give the place of the click, relative to the upper left corner of the window, border included.

Two rules decide which clicks arrive:

- **The right button belongs to the menus**, unless the window has `WA_RMBTrap` set. Without the tag a right click on your window opens the menu bar of the screen, and you get no button message. The attribute can be changed later with `SetWindowAttrs()`, for a game that has menus in its title screen.
- **Intuition keeps the clicks it uses itself**: on a gadget, the title bar or the borders. A borderless window without gadgets gets all of them.

`devices/inputevent.h` also defines codes for a fourth and a fifth button (`IECODE_4TH_BUTTON`, `IECODE_5TH_BUTTON`). Whether a window receives them as `IDCMP_MOUSEBUTTONS` is not documented, and it was not tested here.

### Position or Movement

`IDCMP_MOUSEMOVE` needs the window attribute `WA_ReportMouse`; without it the class is silent unless a gadget asks for movement. Its coordinates have two meanings:[^delta]

| Classes asked for | `MouseX`, `MouseY` | For |
|---|---|---|
| `IDCMP_MOUSEMOVE` | position of the pointer in the window | menus, strategy games, drawing |
| `IDCMP_MOUSEMOVE` and `IDCMP_DELTAMOVE` | movement since the last report, raw and unscaled | mouse look, steering |

The deltas are what the mouse reported, before the pointer acceleration of the preferences, and they keep coming when the pointer has reached the edge of the screen: the autodoc gives this as their purpose, movement "regardless of screen/window/display boundaries". Several movement messages can wait in the port; **add them up** and use the sum once per frame.

A window cannot have both meanings at once. A game that uses the pointer in its menus and mouse look in play changes the class with `ModifyIDCMP()` when it changes its mode.

### Hiding and Confining the Pointer

For mouse look the pointer must be invisible and must not leave the window, or a click lands in another program's window and takes the focus away.

- **Hide**: `WA_PointerType, POINTERTYPE_NONE`, as a tag of `OpenWindowTags()` or later with `IIntuition->SetWindowPointer(win, WA_PointerType, POINTERTYPE_NONE, TAG_DONE)`. The pointer is hidden only while it is over this window. The tag needs intuition.library V53.37; `POINTERTYPE_NORMAL` brings the pointer back.[^pointer]
- **Confine**: `WA_GrabFocus, n` keeps the pointer inside the window while the window is active, for `n` ticks of about a tenth of a second, at most 100. The limit is deliberate: a crashed program must not hold the mouse forever. A game renews the grab before it runs out, for example once per second on `IDCMP_INTUITICKS`, with `SetWindowAttrs()`. `WA_GrabFocus, 0` ends the grab. `WA_MouseLimits` (V51) takes a `struct IBox` and narrows the area to a rectangle inside the window.

Release both when the game is paused or shows a requester, and on `IDCMP_INACTIVEWINDOW`. Hiding, grabbing and delta movement together were not run here; the example below compiles them in the order the autodocs describe.

### The Mouse Through AmigaInput

The mouse is also a device of [AmigaInput](../09_devices/amigainput.md#where-the-values-are), where its axes add up all movement. That looks like mouse look for free, but the window is the better source: it needs no configured drivers (the AmigaInput list was empty on three systems examined), it follows the focus by itself, and the buttons come in the same message stream as the keys. Use AmigaInput for the mouse only if the program has no window.

---

## Losing the Focus

When the user clicks another window or switches screens, the game's window becomes inactive and gets `IDCMP_INACTIVEWINDOW`. From that moment keys and buttons go to another window, **including the releases of keys that are still held**. A state array that is not cleared now keeps the player running into a wall after the return.

| On `IDCMP_INACTIVEWINDOW` | On `IDCMP_ACTIVEWINDOW` |
|---|---|
| clear the key and button state | start with an empty state; do not guess what is held |
| pause the game, or at least the input | — |
| show the pointer, end the grab | hide and grab again, if the game is in mouse-look mode |
| lower the sound or stop it | resume |

An AmigaInput context that was created with `AINCC_Window` follows the same rule by itself: it delivers nothing while its window is inactive.

---

## Complete Example: Key State, Mouse Look, Focus

The program opens a window, keeps the state of all keys and three buttons, adds up relative mouse movement, hides and confines the pointer while the window is active, and prints a line whenever a key or button changes. Esc or the close gadget ends it. It is built with `-lauto`, which opens the interfaces of exec, dos and intuition; keymap.library is opened by hand. It compiles; it was not run.

```c
#include <devices/inputevent.h>
#include <dos/dos.h>
#include <intuition/intuition.h>
#include <intuition/pointerclass.h>
#include <libraries/keymap.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <proto/intuition.h>
#include <proto/keymap.h>
#include <stdio.h>
#include <string.h>

#define KEY_W 0x11                           /* positions; the SDK has no names for them */
#define KEY_A 0x20
#define KEY_S 0x21
#define KEY_D 0x22
#define BTN_LEFT   1
#define BTN_RIGHT  2
#define BTN_MIDDLE 4
#define GRAB_TICKS 20                        /* 2 seconds, renewed every second */

struct Library     *KeymapBase;
struct KeymapIFace *IKeymap;

static uint8  down[128];                     /* 1 while the key is held */
static uint32 buttons;
static int32  look_x, look_y;                /* movement since the last use */

static void capture(struct Window *win, BOOL on)
{
    IIntuition->SetWindowPointer(win,
        WA_PointerType, on ? POINTERTYPE_NONE : POINTERTYPE_NORMAL, TAG_DONE);
    IIntuition->SetWindowAttrs(win, WA_GrabFocus, on ? GRAB_TICKS : 0, TAG_DONE);
}

static void button(uint32 bit, BOOL pressed)
{
    if (pressed)
        buttons |= bit;
    else
        buttons &= ~bit;
}

/* The character a key produces without qualifiers, for messages to the player. */
static char label(uint16 code, APTR prev)
{
    struct InputEvent ie;
    char text[8];

    memset(&ie, 0, sizeof(ie));
    ie.ie_Class        = IECLASS_RAWKEY;
    ie.ie_Code         = code;
    ie.ie_EventAddress = prev;
    if (IKeymap->MapRawKey(&ie, text, sizeof(text), NULL) == 1 && text[0] > ' ')
        return text[0];
    return '?';
}

int main(void)
{
    struct Window *win = NULL;
    BOOL running = TRUE;
    uint32 ticks = 0;

    KeymapBase = IExec->OpenLibrary("keymap.library", 50);
    if (KeymapBase != NULL)
        IKeymap = (struct KeymapIFace *)IExec->GetInterface(KeymapBase, "main", 1, NULL);
    if (IKeymap == NULL)
        goto out;

    win = IIntuition->OpenWindowTags(NULL,
        WA_Title,       "Input for games: Esc ends",
        WA_InnerWidth,  480,
        WA_InnerHeight, 270,
        WA_DragBar,     TRUE,
        WA_DepthGadget, TRUE,
        WA_CloseGadget, TRUE,
        WA_Activate,    TRUE,
        WA_ReportMouse, TRUE,                /* needed for IDCMP_MOUSEMOVE */
        WA_RMBTrap,     TRUE,                /* right button: a button, no menu */
        WA_IDCMP,       IDCMP_RAWKEY | IDCMP_MOUSEBUTTONS | IDCMP_MOUSEMOVE | IDCMP_DELTAMOVE |
                        IDCMP_ACTIVEWINDOW | IDCMP_INACTIVEWINDOW | IDCMP_INTUITICKS |
                        IDCMP_CLOSEWINDOW,
        TAG_DONE);
    if (win == NULL)
        goto out;
    capture(win, TRUE);

    while (running)
    {
        struct IntuiMessage *m;
        BOOL changed = FALSE;

        if (IExec->Wait(1UL << win->UserPort->mp_SigBit | SIGBREAKF_CTRL_C) & SIGBREAKF_CTRL_C)
            break;
        while ((m = (struct IntuiMessage *)IExec->GetMsg(win->UserPort)) != NULL)
        {
            uint32 class = m->Class;         /* copy, then reply at once */
            uint16 code = m->Code, qual = m->Qualifier;
            int16  mx = m->MouseX, my = m->MouseY;
            APTR   prev = class == IDCMP_RAWKEY && m->IAddress ? *(APTR *)m->IAddress : NULL;

            IExec->ReplyMsg((struct Message *)m);
            switch (class)
            {
            case IDCMP_RAWKEY:
                if (qual & IEQUALIFIER_REPEAT)
                    break;                   /* held key: no new press */
                down[code & 0x7F] = !(code & IECODE_UP_PREFIX);
                if (code == RAWKEY_ESC)
                    running = FALSE;
                else if (!(code & IECODE_UP_PREFIX))
                    printf("key 0x%02x '%c' pressed\n", code, label(code, prev));
                changed = TRUE;
                break;
            case IDCMP_MOUSEBUTTONS:
                switch (code)
                {
                case SELECTDOWN: button(BTN_LEFT, TRUE);    break;
                case SELECTUP:   button(BTN_LEFT, FALSE);   break;
                case MENUDOWN:   button(BTN_RIGHT, TRUE);   break;
                case MENUUP:     button(BTN_RIGHT, FALSE);  break;
                case MIDDLEDOWN: button(BTN_MIDDLE, TRUE);  break;
                case MIDDLEUP:   button(BTN_MIDDLE, FALSE); break;
                }
                changed = TRUE;
                break;
            case IDCMP_MOUSEMOVE:            /* deltas: add up all that waited */
                look_x += mx;
                look_y += my;
                break;
            case IDCMP_INTUITICKS:           /* about 10 per second */
                if (++ticks % 10 == 0)
                    IIntuition->SetWindowAttrs(win, WA_GrabFocus, GRAB_TICKS, TAG_DONE);
                break;
            case IDCMP_ACTIVEWINDOW:
                capture(win, TRUE);
                break;
            case IDCMP_INACTIVEWINDOW:       /* the releases will go elsewhere */
                memset(down, 0, sizeof(down));
                buttons = 0;
                capture(win, FALSE);
                changed = TRUE;
                break;
            case IDCMP_CLOSEWINDOW:
                running = FALSE;
                break;
            }
        }
        if (changed)
        {
            /* A game reads the state here, once per frame. */
            printf("W%d A%d S%d D%d shift %d buttons %lu look %ld,%ld\n",
                   down[KEY_W], down[KEY_A], down[KEY_S], down[KEY_D],
                   down[RAWKEY_LSHIFT] | down[RAWKEY_RSHIFT],
                   buttons, look_x, look_y);
            look_x = look_y = 0;
        }
    }
    capture(win, FALSE);
out:
    if (win)
        IIntuition->CloseWindow(win);
    IExec->DropInterface((struct Interface *)IKeymap);     /* NULL is allowed */
    IExec->CloseLibrary(KeymapBase);                       /* here too */
    return win != NULL ? RETURN_OK : RETURN_FAIL;
}
```

This program sleeps in `Wait()` until input arrives, which suits a test. A game does not wait: it takes all waiting messages with the inner `while` loop at the start of each frame and goes on. How the frame is paced is in [Full Screen and Frame Loop](../06_graphics/fullscreen_and_frame_loop.md) and [timer.device](../09_devices/timer_device.md).

---

## Best Practices

1. Keep the key state in an array of 128 entries, indexed by `Code & 0x7F`.
2. Skip messages with `IEQUALIFIER_REPEAT` for the state, use them for text.
3. Clear the state on `IDCMP_INACTIVEWINDOW`, and pause.
4. Bind movement keys by raw code, show their names with `MapRawKey()`, and let the user change the bindings.
5. Set `WA_RMBTrap` if the right button is a game button.
6. Add up all `IDCMP_DELTAMOVE` movements of a frame before you use them.
7. Renew `WA_GrabFocus` about once per second, and end it when the game pauses.
8. Copy the fields of a message and reply before you act on it.
9. Do not make a key that a Classic keyboard lacks the only way to an action.

---

## Pitfalls

### 1. Both Key Classes

```c fragment
/* Wrong for a game: no release ever arrives */
WA_IDCMP, IDCMP_RAWKEY | IDCMP_VANILLAKEY,

/* Right: raw keys only, characters through MapRawKey() */
WA_IDCMP, IDCMP_RAWKEY,
```

With both classes a key that makes a character arrives as `IDCMP_VANILLAKEY`, and releases are not sent at all, not even for keys whose press came as `IDCMP_RAWKEY`. The player starts to walk and never stops.

### 2. The Repeat Taken for a Press

```c fragment
/* Wrong: fires again and again while the key is held */
if (m->Class == IDCMP_RAWKEY && m->Code == RAWKEY_SPACE)
    fire();

/* Right */
if (m->Class == IDCMP_RAWKEY && m->Code == RAWKEY_SPACE &&
    !(m->Qualifier & IEQUALIFIER_REPEAT))
    fire();
```

The repeated messages have the same code as the first press. Only the qualifier bit tells them apart.

### 3. The Key Held Across a Focus Change

The player holds W, clicks into another window, lets go, and comes back: the array still says that W is down, because the release went to the other window. Clear the array when the window becomes inactive. Do not try to read the "real" state on return; there is no call for it.

### 4. The Letter Instead of the Position

```c fragment
/* Wrong: on a French keyboard these four characters are scattered */
if (ch == 'w') forward();

/* Right: the position under the left hand */
if (down[0x11]) forward();
```

Characters depend on the user's keymap, positions do not. For movement keys compare raw codes; for text compare characters.

### 5. Movement Without `WA_ReportMouse`

A window that asks for `IDCMP_MOUSEMOVE` without the attribute `WA_ReportMouse` gets no movement, and no error either. The class selects the messages, the attribute makes Intuition produce them.

### 6. The Grab That Runs Out

`WA_GrabFocus` ends by itself after at most 100 ticks. A game that sets it once at the start loses the pointer to the neighbor window ten seconds later. Renew it while the game is in mouse-look mode.

---

## Compared With Other Systems

| | AmigaOS 4 | SDL 2 | Windows | Linux, evdev |
|---|---|---|---|---|
| Key by position | raw key code in `IDCMP_RAWKEY` | scancode | scan code in `WM_KEYDOWN`, raw input | key code of the event |
| Key as character | `IDCMP_VANILLAKEY`, or `MapRawKey()` | text input event | `WM_CHAR` | a library such as xkbcommon |
| State of all keys | kept by the program | `SDL_GetKeyboardState()` | `GetKeyboardState()` | kept by the program, or an `ioctl` |
| Key repeat | qualifier bit `IEQUALIFIER_REPEAT` | field `repeat` of the event | bit 30 of the message parameter | event value 2 |
| Relative mouse | `IDCMP_DELTAMOVE` | relative mouse mode | raw input | relative axis events |
| Pointer hidden, confined | `WA_PointerType`, `WA_GrabFocus` with a time limit | relative mouse mode does both | `ShowCursor()`, `ClipCursor()` | a request to the window system |

The closest relative is evdev: the system reports changes, and the state is the program's business. The time limit of the grab has no counterpart in the others: there a program holds the mouse until it lets go or ends.[^compare]

---

## FAQ

**How do I ask whether a key is down right now?** You look into your own array. Intuition offers no query; it reports changes, and only to the active window.

**Can I read the keyboard matrix, as old games did?** Not on a machine with a USB keyboard: the driver feeds input.device, and there is no matrix. [The Input Path](input_path.md) describes the way of a key.

**Which code has the key left of 1, or the key between left Shift and Z?** 0x00, and 0x30 on keyboards that have that key. The full table with the codes of USB keyboards is in the AmigaOS wiki, [Keymap Library](https://wiki.amigaos.net/wiki/Keymap_Library).

**Do the left and right Ctrl keys differ?** Not by their code: the header says that the right key gives the code of the left one "for now".

**Does SDL do all this for me?** An SDL program uses the scancodes and the relative mouse mode of SDL; see [SDL, GL4ES and Mesa](../07_3d/sdl_gl4es_mesa.md).

---

## References

- SDK 54.25: `intuition/intuition.h`, `intuition/pointerclass.h`, `devices/inputevent.h`, `libraries/keymap.h`, `interfaces/keymap.h`
- AutoDocs: `intuition.doc` (`OpenWindowTagList`, `ModifyIDCMP`, `SetWindowAttrsA`, `SetWindowPointerA`), `keymap.doc` (`MapRawKey`)
- AmigaOS wiki: [Keymap Library](https://wiki.amigaos.net/wiki/Keymap_Library), with the table of all raw key codes

## See Also

- [Intuition in AmigaOS 4](intuition_os4.md)
- [The Input Path](input_path.md)
- [AmigaInput](../09_devices/amigainput.md)
- [Full Screen and Frame Loop](../06_graphics/fullscreen_and_frame_loop.md)
- [timer.device](../09_devices/timer_device.md)
- [Locale and Character Sets](../11_libraries/locale_and_charsets.md)

[^classes]: `intuition/intuition.h` (classes, `struct IntuiMessage`, the button codes) and `intuition.doc/ModifyIDCMP`, which describes each class. That `IAddress` of a raw key message points to the earlier key codes is shown by the `MapRawKey()` example of the AmigaOS wiki, [Keymap Library](https://wiki.amigaos.net/wiki/Keymap_Library).
[^queue]: `intuition.doc/OpenWindowTagList`, tags `WA_MouseQueue` and `WA_RptQueue`; the limits can be read in [Queues and limits](input_path.md#messages-that-are-not-replied-to).
[^codes]: Names and values from `libraries/keymap.h`, whose comment says that these codes are "assumed to be the same on all keyboards". The rows of letters, digits and the numeric pad are from the raw key table of the AmigaOS wiki, [Keymap Library](https://wiki.amigaos.net/wiki/Keymap_Library); 0x20 for the key `A` was also seen in the messages of the emulated X5000 ([The Input Path](input_path.md)). The other codes were not checked on a running system.
[^vanilla]: `intuition.doc/ModifyIDCMP`, the paragraph on `IDCMP_VANILLAKEY`; the table in [Which Message Is Sent](input_path.md#which-message-is-sent) shows the same from a run. Return values of `MapRawKey()`: `keymap.doc/MapRawKey`.
[^delta]: `intuition.doc/ModifyIDCMP`, paragraphs on `IDCMP_MOUSEMOVE` and `IDCMP_DELTAMOVE`, and the comment at `MouseX` in `struct IntuiMessage`. That the deltas are taken before the pointer acceleration is how we read "raw (unscaled)"; it was not measured.
[^pointer]: `WA_PointerType` and its version: `intuition.doc/OpenWindowTagList`; `POINTERTYPE_NONE`: `intuition/pointerclass.h`, "the pointer is deactivated". `WA_GrabFocus` and `WA_MouseLimits`: the same autodoc and the comments in `intuition/intuition.h`. None of the three was run here.
[^compare]: SDL 2: [`SDL_GetKeyboardState()`](https://wiki.libsdl.org/SDL2/SDL_GetKeyboardState), [`SDL_KeyboardEvent`](https://wiki.libsdl.org/SDL2/SDL_KeyboardEvent), [`SDL_SetRelativeMouseMode()`](https://wiki.libsdl.org/SDL2/SDL_SetRelativeMouseMode). Windows: [`WM_KEYDOWN`](https://learn.microsoft.com/en-us/windows/win32/inputdev/wm-keydown), [`GetKeyboardState()`](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getkeyboardstate), [raw input](https://learn.microsoft.com/en-us/windows/win32/inputdev/raw-input), [`ClipCursor()`](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-clipcursor). Linux: [event codes](https://docs.kernel.org/input/event-codes.html).
