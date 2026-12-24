[← Home](../README.md) · [Devices](README.md)

# AmigaInput — Joysticks, Gamepads and Their Drivers

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; AmigaInput.library 53.3 on an emulated X5000, the empty list with 53.4 (FE Update 2). The path of a USB gamepad was read from the files, not tried with a device

## Overview

AmigaInput is the part of AmigaOS 4 through which a program reads joysticks and gamepads. It consists of a library, `AmigaInput.library`, and a set of drivers, one for each kind of controller. A program asks the library which controllers there are, chooses one, and then reads the positions of its axes and the state of its buttons, whatever the hardware behind them is.

AmigaOS 3.x had it easier: two joystick ports at fixed addresses, `gameport.device` above them and `lowlevel.library` for games. On an X5000 `gameport.device` does not exist. A gamepad now has any number of axes and buttons and may be plugged in at any time. So AmigaInput.library makes drivers into files, in `LIBS:AmigaInput/`, each of which describes its units, and a program has to ask what an axis or a button is and where its value lies.

It asks within a **context**, a handle that belongs to one program and optionally to one window. While that window is inactive, the program gets nothing, so a game in the background does not react to the stick.

Before you use the list of devices, know what it means: **it contains every unit of every *configured* driver, not every joystick that is plugged in.** The library may name four joysticks on a machine that has none, among them the game port of a Sound Blaster Live that is not installed. A game that takes the first joystick of the list has then chosen a device that never moves. On another system the same question gives an empty list, without even the mouse, because no drivers were ever configured there.[^list]

The library is small and mostly unchanged since 2011. You can try much of it without a joystick, because the mouse is an AmigaInput device too. For the mouse and keyboard of an ordinary program, and of a game, use the messages of your window: [Input for Games](../08_gui/game_input.md) lists the message classes for keys, buttons and movement, the key codes, and how to get relative movement and a hidden pointer.

**No real gamepad stands behind this page.** The calls were tried with the mouse as a device and with drivers whose hardware was absent. Which axes and buttons a common USB pad reports, whether triggers arrive as axes or as buttons, and whether plugging and unplugging is noticed while a program runs, is not known here; see [Open Questions](#open-questions). Plan a game accordingly: [What a Game Should Ship With](#what-a-game-should-ship-with).

---

## Basic Use

This excerpt reads a joystick once, for example in each frame of a game. The device ID comes from the list, which the [complete example](#complete-example-find-a-device-and-watch-it) shows how to search:

```c fragment
APTR ctx = IAIN->AIN_CreateContext(1, NULL);             /* API version 1 */
AIN_DeviceHandle *dev = IAIN->AIN_ObtainDevice(ctx, id);
int32 x_at = 0, fire_at = 0, *data;

/* Where in the data do the values lie? Ask once. */
IAIN->AIN_Query(ctx, id, AINQ_AXIS_OFFSET,   0, &x_at,    sizeof(x_at));
IAIN->AIN_Query(ctx, id, AINQ_BUTTON_OFFSET, 0, &fire_at, sizeof(fire_at));

/* In each frame: */
if (IAIN->AIN_ReadDevice(ctx, dev, (APTR *)&data)) {
    int32 x    = data[x_at];                             /* -32768 to 32767 */
    int32 fire = data[fire_at];                          /* 0 or 1 */
}

IAIN->AIN_ReleaseDevice(ctx, dev);
IAIN->AIN_DeleteContext(ctx);
```

The results of `AIN_CreateContext()`, `AIN_ObtainDevice()` and `AIN_Query()` must be tested, which is left out here.

### When to Use AmigaInput, and When Not

| Program | Use |
|---|---|
| New game with gamepad | AmigaInput, polling once per frame |
| Mouse and keyboard in a game | IDCMP messages of your window, not AmigaInput: [Input for Games](../08_gui/game_input.md) |
| Ported 3.x game | `lowlevel.library`, with a keyboard alternative |
| Port with SDL | SDL: [SDL, GL4ES and Mesa](../07_3d/sdl_gl4es_mesa.md) |
| Mouse or keyboard for the whole system | input handler of `input.device` |

---

## From the Stick to the Program

```mermaid
flowchart TB
    PAD["USB gamepad"] --> HID["hid.usbfd: parses the HID report"]
    HID --> GATE["usbhidgate.library"]
    GATE --> GU["Generic_usb.driver"]
    MOUSE["USB mouse"] --> HID
    HID --> INP["input.device"]
    INP --> GM["Generic_Mouse.driver"]
    PCI["Game port of a sound card"] --> GP["PCI_GamePort.driver and others, timer interrupt"]
    GU --> AIN["AmigaInput.library"]
    GM --> AIN
    GP --> AIN
    PREF["AmigaInput.prefs: list of drivers"] --> AIN
    AIN --> APP["Program: poll or events"]
    AIN --> LL["lowlevel.library: ReadJoyPort()"]
```

### The USB Path

`hid.usbfd` is the function driver for all HID devices. The [USB stack](usb_stack.md) starts it when a device is attached. It reads the report descriptor and creates a handler for each application that the device declares: mouse, keyboard, joystick or consumer control.[^usb]

Mouse and keyboard events go to `input.device`, as ever, through two processes with the names "HID Mouse" and "HID Keyboard". A joystick or gamepad goes to `usbhidgate.library` instead. If this library is missing, the driver writes `No usbhidgate.library` to the log. The library is only an exchange point; at its other end sits `Generic_usb.driver`, which has a process with a port of its own.

So a gamepad needs three modules that were made at three different times, and an input handler of `input.device` should not see it at all.

### Which Drivers Are Loaded

`AIN_CreateContext()` loads the drivers, not the opening of the library, and it loads only those named in `ENV:Sys/AmigaInput/AmigaInput.prefs`. On the machine whose list named four joysticks these were:[^loaded]

| Module | Version | In the list of devices |
|---|---|---|
| `Generic_Mouse.driver` | 52.1 | `Generic_Mouse` |
| `Generic_usb.driver` | 53.3 | nothing: no gamepad attached |
| `PCI_GamePort.driver` | 53.1 | `PCI_GamePort` |
| `PCI_GamePortHornet.driver` | 52.2 | `PCI_HornetGP` |
| `PCI_Soundcard.driver` | 52.2 | `PCI_sblive` |
| `PCI_SoundCardHornet.driver` | 52.2 | `PCI_sblive_hornet` |

`Generic_Keyboard.driver` and `PCI_CatweaselJoystick.driver` are in the directory but not in the file, and were not loaded. As far as we can tell, the user must open the AmigaInput preferences program, which writes the list. Once loaded, the drivers stay in memory after your program has ended.

**Without the file the list is empty.** `AIN_CreateContext()` succeeds, `AIN_EnumDevices()` returns FALSE without calling your function, and `AIN_GetError()` gives 21, `AINERR_NO_DEVICES`. Tell the user to open the preferences program instead of ending silently.

Calibration and dead zones are in further files such as `Generic_usb_0.prefs`. The drivers apply them, and a program receives corrected values.

---

## Using the Library

The interface has the name `main` and the type `struct AIN_IFace`. A program goes through these steps:[^api]

| Step | Call | Note |
|---|---|---|
| 1 | `AIN_CreateContext(1, tags)` | 1 is the API version; 99 returned NULL |
| 2 | `AIN_EnumDevices(ctx, function, data)` | your function gets each device; return TRUE to stop |
| 3 | `AIN_Query(ctx, id, what, arg, &value, size)` | offsets, names, classes |
| 4 | `AIN_ObtainDevice(ctx, id)` | starts the driver for this unit |
| 5 | `AIN_ReadDevice()` or `AIN_GetEvent()` | two modes, see below |
| 6 | `AIN_ReleaseDevice()`, `AIN_DeleteContext()` | |

### Is the Device Connected?

The query `AINQ_CONNECTED` tells whether a joystick is really there. Not every driver answers it, as the first row shows:

| Device | Type | Axes, buttons, hats | `AINQ_CONNECTED` |
|---|---|---|---|
| `Generic_Mouse` | mouse | 2, 3, 0 | **the query fails** |
| `PCI_GamePort` | joystick | 0, 4, 1 | 0 |
| `PCI_HornetGP` | joystick | 0, 8, 0 | 0 |
| `PCI_sblive` | joystick | 0, 4, 1 | 0 |
| `PCI_sblive_hornet` | joystick | 0, 8, 0 | 0 |

There are three answers: yes, no and "this driver does not know the question". `AINQ_SUBCLASS` and `AINQ_LAYOUT_CLASS` are weaker hints; all four PCI drivers call themselves a flight stick.

From the context to a device that is really there:

```mermaid
flowchart TD
    C["AIN_CreateContext()"] --> F{"AmigaInput.prefs<br/>names drivers?"}
    F -- no --> E["Empty list: AIN_GetError() gives 21,<br/>AINERR_NO_DEVICES"]
    F -- yes --> L["List: every unit of every loaded driver,<br/>plugged in or not"]
    L --> Q{"AINQ_CONNECTED<br/>for each device"}
    Q -- "1" --> Y["Connected: use it"]
    Q -- "0" --> N["Not connected: skip it"]
    Q -- "query fails" --> U["The driver does not know the question:<br/>the mouse driver answers so"]
    E --> K["Point the user to the preferences<br/>program, go on with the keyboard"]
```

The numbers in `AIN_Device` can also be provisional: `PCI_sblive_hornet` reported 0 axes in the list and 2 in the query. Query after obtaining the device. And do not read too much into the result of `AIN_EnumDevices()`. It is TRUE only if your function returned TRUE for a device, so FALSE does not mean that there were none.

### Where the Values Are

`AIN_ReadDevice()` returns a pointer to an array of `int32`. Its layout is different for each device, and the offsets come from the library:

| Query | Mouse | `PCI_GamePort` |
|---|---|---|
| `AINQ_BUTTON_OFFSET`, 0 | 0 | 0 |
| `AINQ_AXIS_OFFSET`, 0 | 3 | query fails, no axes |
| `AINQ_AXIS_OFFSET`, 1 | 4 | query fails |
| `AINQ_HAT_OFFSET`, 0 | query fails | 8 |

Axes and hats go from −32768 to 32767, digital buttons are 0 or 1, analog buttons 0 to 32767. The array belongs to the driver: read only, and copy what you want to keep. Each call returned the same pointer.

**The mouse does not follow the rule for axes.** It adds up the movement: after a step of +7 and two of +5 the X axis was 17, and a second read without movement gave 17 again. For a mouse take the difference between two reads. Whether the sum goes on growing when the pointer has reached the edge of the screen was not tested.

The sum looks like ready-made mouse look, and still the window is the better source for the mouse of a game: its messages need no configured drivers (the list can be empty, as said above), they carry the buttons and the keys in the same stream, and with `IDCMP_DELTAMOVE` they report movement beyond the screen edge by documentation. [Input for Games](../08_gui/game_input.md#position-or-movement) shows it.

### Polling or Events, but Not Both

| | Polling | Events |
|---|---|---|
| Set-up | nothing | `AINCC_Port` for the context, then `AIN_SetDeviceParameter(ctx, dev, AINDP_EVENT, TRUE)` |
| Get data | `AIN_ReadDevice()` | wait for the port, then `AIN_GetEvent()` until NULL |
| Value of a mouse axis | sum | **movement since the last event** |
| Right for | games with a frame loop | programs that sleep |

The calls of both modes in order:

```mermaid
sequenceDiagram
    participant P as Program
    participant L as AmigaInput.library
    participant D as Driver
    P->>L: AIN_CreateContext(1, tags)
    L->>D: load the drivers named in AmigaInput.prefs
    P->>L: AIN_EnumDevices(), AIN_Query()
    P->>L: AIN_ObtainDevice(ctx, id)
    L->>D: start the driver for this unit
    alt polling, once per frame
        P->>L: AIN_ReadDevice()
        L-->>P: pointer to the int32 array of the driver
    else events
        P->>L: AIN_SetDeviceParameter(AINDP_EVENT, TRUE)
        Note over P,L: needs AINCC_Port in the context
        L-->>P: signal of the port
        loop until NULL
            P->>L: AIN_GetEvent(), then AIN_FreeEvent()
        end
    end
    P->>L: AIN_ReleaseDevice(), AIN_DeleteContext()
```

The port and the window are given as tags when the context is created. The window ties the context to the focus: while it is inactive, the context delivers nothing.

```c fragment
/* Fragment: win is the game's window, port a message port of this program */
struct TagItem tags[] = {
    { AINCC_Window, (uint32)win  },     /* input only while this window is active */
    { AINCC_Port,   (uint32)port },     /* needed for event mode only */
    { TAG_DONE, 0 }
};
APTR ctx = IAIN->AIN_CreateContext(1, tags);
```

Both tags can also be set later with `AIN_Set()`, according to the autodoc. Switching to events without a port fails with error 14, `AINERR_NO_PORT`. The port only gives you the signal. Do not use `GetMsg()` on it; `AIN_GetEvent()` returns the event, and `AIN_FreeEvent()` releases it. One movement in both directions gives two events, one per axis, with the same time stamp.[^events]

Do not mix the modes, because of a defect. **In event mode `AIN_ReadDevice()` gives wrong mouse values**, although the call succeeds. After a movement of (9, 4) the array contained x = 13, y = 0, three times out of three, while the events themselves were correct. The driver apparently adds both movements to the X axis, and the error stays in the sums after switching back to polling.

`TimeStamp` grew by 65,537 to 65,557 for one second of waiting. That looks like a fixed-point number, seconds in the upper 16 bits and fractions in the lower ones, and would wrap after 18 hours.

---

## Complete Example: Find a Device and Watch It

The program lists all devices, takes a connected joystick or else the mouse, and shows changes for two seconds. The interface is obtained by hand; exec and dos come from the startup code.

```c
#include <stdio.h>

#include <amigainput/amigainput.h>
#include <dos/dos.h>
#include <interfaces/amigainput.h>
#include <proto/dos.h>
#include <proto/exec.h>

static struct AIN_IFace *IAIN;

struct choice {
    APTR ctx;
    BOOL found;
    AIN_DeviceID id;
    uint32 type;
};

static int32 query(APTR ctx, AIN_DeviceID id, uint32 what, uint32 arg, int32 fallback)
{
    int32 value = 0;

    return IAIN->AIN_Query(ctx, id, what, arg, &value, sizeof(value))
         ? value : fallback;
}

/* Take a joystick that is really there, else the mouse */
static BOOL look_at(AIN_Device *dev, void *user)
{
    struct choice *c = user;
    int32 there = query(c->ctx, dev->DeviceID, AINQ_CONNECTED, 0, -1);

    printf("%-20s type %lu, %lu axes, %lu buttons, %lu hats, connected: %s\n",
           dev->DeviceName, dev->Type, dev->NumAxes, dev->NumButtons,
           dev->NumHats, there < 0 ? "no answer" : there ? "yes" : "no");
    if (dev->Type == AINDT_JOYSTICK && there > 0) {
        c->found = TRUE;
        c->id = dev->DeviceID;
        c->type = dev->Type;
        return TRUE;                    /* stop here */
    }
    if (dev->Type == AINDT_MOUSE && !c->found) {
        c->found = TRUE;
        c->id = dev->DeviceID;
        c->type = dev->Type;
    }
    return FALSE;                       /* show me the next one */
}

static void poll_device(APTR ctx, AIN_DeviceHandle *dev, AIN_DeviceID id)
{
    int32 x = query(ctx, id, AINQ_AXIS_OFFSET, 0, -1);
    int32 y = query(ctx, id, AINQ_AXIS_OFFSET, 1, -1);
    int32 fire = query(ctx, id, AINQ_BUTTON_OFFSET, 0, -1);
    int32 old_x = 0, old_y = 0, old_fire = 0;
    int i;

    for (i = 0; i < 100; i++) {         /* 2 seconds */
        int32 *data;

        if (!IAIN->AIN_ReadDevice(ctx, dev, (APTR *)&data)) {
            printf("read: %s\n", IAIN->AIN_GetErrorString(IAIN->AIN_GetError(ctx)));
            return;
        }
        if ((x >= 0 && data[x] != old_x) || (y >= 0 && data[y] != old_y) ||
            (fire >= 0 && data[fire] != old_fire)) {
            old_x = x >= 0 ? data[x] : 0;
            old_y = y >= 0 ? data[y] : 0;
            old_fire = fire >= 0 ? data[fire] : 0;
            printf("x %ld, y %ld, fire %ld\n", old_x, old_y, old_fire);
        }
        IDOS->Delay(1);
    }
}

int main(void)
{
    struct Library *base = IExec->OpenLibrary("AmigaInput.library", 53);
    int rc = RETURN_FAIL;

    if (base != NULL)
        IAIN = (struct AIN_IFace *)IExec->GetInterface(base, "main", 1, NULL);
    if (IAIN != NULL) {
        APTR ctx = IAIN->AIN_CreateContext(1, NULL);    /* API version 1 */

        if (ctx != NULL) {
            struct choice c = { ctx, FALSE, 0, 0 };

            IAIN->AIN_EnumDevices(ctx, (APTR)look_at, &c);
            if (c.found) {
                AIN_DeviceHandle *dev = IAIN->AIN_ObtainDevice(ctx, c.id);

                if (dev != NULL) {
                    printf("using the %s\n",
                           c.type == AINDT_MOUSE ? "mouse" : "joystick");
                    poll_device(ctx, dev, c.id);
                    IAIN->AIN_ReleaseDevice(ctx, dev);
                    rc = RETURN_OK;
                } else {
                    printf("obtain: %s\n",
                           IAIN->AIN_GetErrorString(IAIN->AIN_GetError(ctx)));
                }
            } else {
                printf("no usable device (error %ld): "
                       "are drivers set in the AmigaInput preferences?\n",
                       (long)IAIN->AIN_GetError(ctx));
            }
            IAIN->AIN_DeleteContext(ctx);
        }
        IExec->DropInterface((struct Interface *)IAIN);
    }
    IExec->CloseLibrary(base);
    return rc;
}
```

In this output a changed version of the program sent two artificial mouse movements to `input.device`, (12, −4) and back:

```text
Generic_Mouse        type 1, 2 axes, 3 buttons, 0 hats, connected: no answer
PCI_GamePort         type 3, 0 axes, 4 buttons, 1 hats, connected: no
PCI_HornetGP         type 3, 0 axes, 8 buttons, 0 hats, connected: no
PCI_sblive           type 3, 0 axes, 4 buttons, 1 hats, connected: no
PCI_sblive_hornet    type 3, 0 axes, 8 buttons, 0 hats, connected: no
using the mouse
x 12, y -4, fire 0
x 0, y 0, fire 0
```

---

## What a Game Should Ship With

AmigaInput defines **no standard layout**: button 0 is the first button that the device reports, and nothing says which one is "A" or "Start". No list of tested pads exists in the sources used here. A game that should work on machines its author never saw therefore needs:

1. **A choice of the device**, from the entries that pass the `AINQ_CONNECTED` test, remembered in the game's settings by name.
2. **A binding screen**: "press the button for Jump", stored per device name. Read all buttons and axes of the device, and take the one that changes. This also settles whether a trigger is an axis or a button on that pad.
3. **A dead zone of your own** for analog axes, as a setting. What the driver filters is not known.
4. **Keyboard and mouse as a full alternative**, since the list can be empty.
5. **A way to choose again** without a restart, because nothing here shows that a pad plugged in later is noticed.

---

## Testing Without a Joystick

Most of a game's input code can be tested without one:

| What you want to test | What you need |
|---|---|
| Listing, queries, errors | any system |
| Polling and events | the mouse, moved by hand or by `IND_WRITEEVENT` to `input.device` |
| Joysticks that are listed but absent | a system whose preferences list the game port drivers |
| No devices at all, error 21 | a system without `AmigaInput.prefs` |
| Axes with a center, hats, dead zones | a real gamepad |
| Plugging in while the program runs | a real gamepad |

For the last two rows, keep the code that interprets values in a function of your own that takes numbers. It can then be tested with a table. An emulator helps only if it can pass a USB gamepad to the guest, which we have not tried.

---

## Old Games and `lowlevel.library`

All 15 functions of 3.x exist ([API Coverage](../15_references/os3_api_coverage.md)), and the library uses AmigaInput internally. The user assigns AmigaInput units to ports in the preferences (`LowLevel.prefs`).[^lowlevel]

Without assignment `ReadJoyPort()` returned 0, `JP_TYPE_NOTAVAIL`, for the ports 0 to 3. On 3.x port 0 was the mouse. A ported game that waits there for a mouse button waits forever.

---

## Best Practices

1. Take a joystick only if `AINQ_CONNECTED` answers with yes, or let the user choose.
2. Query offsets after obtaining the device, and never assume a layout.
3. Decide for polling or for events, and stay with it.
4. For a mouse, use the difference between two reads, not the value.
5. Let the user assign the buttons, and store the device by name, not by ID.
6. When the list is empty, point the user to the AmigaInput preferences and go on with the keyboard.
7. Release the device and delete the context at the end.

---

## Pitfalls

### 1. The First Joystick of the List

```c fragment
/* Wrong: the first joystick may belong to a card that is not there */
if (dev->Type == AINDT_JOYSTICK)
    take(dev->DeviceID);

/* Right */
int32 there = 0;
if (dev->Type == AINDT_JOYSTICK &&
    IAIN->AIN_Query(ctx, dev->DeviceID, AINQ_CONNECTED, 0, &there, sizeof(there)) &&
    there)
    take(dev->DeviceID);
```

### 2. The Fixed Offset

```c fragment
int32 *data;
IAIN->AIN_ReadDevice(ctx, dev, (APTR *)&data);
x = data[0];            /* Wrong: for the mouse this is the left button */
```

Query `AINQ_AXIS_OFFSET` once after you have obtained the device, as under [Basic Use](#basic-use). If the query fails, the axis does not exist.

### 3. The Second Obtain

In one context the second `AIN_ObtainDevice()` for the same device returns NULL with error 11, `AINERR_DOUBLEOBTAIN`. Two contexts could both obtain the mouse, although the document speaks of different devices for different contexts.

### 4. The Old Error

```c fragment
/* Wrong: the error may be left over from an earlier call */
IAIN->AIN_ReadDevice(ctx, dev, (APTR *)&data);
if (IAIN->AIN_GetError(ctx) != 0) ...

/* Right: the return value decides, the error explains */
if (!IAIN->AIN_ReadDevice(ctx, dev, (APTR *)&data))
    puts(IAIN->AIN_GetErrorString(IAIN->AIN_GetError(ctx)));
```

A successful call does not reset the error. After an error 14 a correct `AIN_Set()` still showed 14.

### 5. The Stuck Fire Button

If the device is inactive, `AIN_ReadDevice()` returns FALSE, error 1, and the data pointer is NULL. With `AINCC_Window` this happens each time the user clicks on another window. Treat it as "all buttons released"; otherwise the ship keeps firing.

### 6. No Alternative

Many users have no joystick. A game must be playable with the keyboard, and must not end because the list is empty.

---

## Writing a Driver

A driver is an AmigaOS library with the name `*.driver` whose interface contains the functions of `AI_Driver.doc`:[^driver]

| Function | Task |
|---|---|
| `AINS_TestUnit(id)` | is the hardware there? TRUE if it cannot be tested |
| `AINS_InitDriver(id)` | allocate the unit; install the timer interrupt if you must sample |
| `AINS_Read(id)` | return the last sample, fast |
| `AINS_Read_KBD(id, buffer)` | key matrix, 0 if this is not a keyboard |
| `AINS_SetEventMode(id, mode)` | remember the mode for this unit |
| `AINS_CleanUp(id)` | free the unit |

The order of the values must be axes, buttons, hats, says the document. The mouse driver has the buttons first (0 to 2) and the axes behind them. For programs this makes no difference if they use the offsets.

**The SDK is not sufficient.** The document refers to a structure `AIN_ModInfo` that describes axes, buttons and names, but no header of SDK 54.25 contains it, nor the interface of a driver. The interface of `Generic_Mouse.driver` has 19 methods, four of them the usual ones of every interface. Of the other 15 only six are documented. Without the old driver kit or disassembly, a new driver is not possible.

For **USB** you rarely need one: a gamepad that follows the HID standard is a matter for `hid.usbfd` and `Generic_usb.driver`. A gamepad with its own protocol needs a USB function driver, and for that there is documentation; see [The USB Stack](usb_stack.md). How it would hand its data to `usbhidgate.library` is not documented. [Driver Models](../14_driver_development/driver_models.md) compares the driver classes.

---

## Compared With Other Systems

| | AmigaInput | AmigaOS 3.x | SDL, XInput | Linux |
|---|---|---|---|---|
| How to name a controller | device ID from the list | port number, 0 to 3 in `lowlevel.library` | index | event file, `/dev/input/event*` |
| What the buttons mean | not defined, button 0 is the first that the device reports | joystick with one or two buttons, or the pad of the CD32 | a standard layout | codes such as `BTN_SOUTH` |
| Read the state | `AIN_ReadDevice()` | `ReadJoyPort()` | a state query per frame | read events, keep the state yourself |
| Wait for changes | `AIN_GetEvent()` and a port | read request to `gameport.device` | event queue of SDL; none in XInput | `select()`, or a blocking read |
| Which program receives | the one whose window is active, with `AINCC_Window` | whoever calls; `ReadJoyPort()` serves one task at a time | SDL: by default the active window | everybody who has opened the file, unless one program grabs the device |

For ported code from 3.x: there are no ports 0 and 1. A device has an ID, and it can probably change when drivers or devices change. Do not count on the hardware registers and `gameport.device` either. The device is missing on the X5000 and the Sam460ex. It opens (52.1) on a Pegasos II and on a Classic Amiga. On Linux gamepads and mice are found in the same place; here `input.device` is not the place to look for gamepads.[^compare]

---

## FAQ

**The list is empty. Is the library broken?** No, no drivers are configured. The user has to open the AmigaInput preferences program; see [Which Drivers Are Loaded](#which-drivers-are-loaded).

**Must I write a driver for my USB gamepad?** Usually not. If it follows the HID standard, `hid.usbfd` and `Generic_usb.driver` are responsible for it.

---

## Open Questions

Everything that needs a gamepad is open: the USB chain in operation, hats, dead zones, plugging and unplugging. For force feedback the header has nothing. `AIN_RequestDevice()` and `AIN_FreeRequest()`, a requester for choosing a device, are in the interface and have tags in the header (`AIREQ_…`), but no autodoc. We also did not try `Generic_Keyboard.driver`, or to obtain a PCI game port that is not there.

---

## References

- SDK 54.25: `amigainput/amigainput.h`, `interfaces/amigainput.h`, `libraries/lowlevel.h`
- SDK 54.25 autodocs: `AmigaInput.doc`, `AI_Driver.doc`, `Gameport_pci.doc`, `lowlevel.doc`

## See Also

- [The USB Stack](usb_stack.md)
- [Driver Models](../14_driver_development/driver_models.md)
- [The Input Path](../08_gui/input_path.md)
- [Device Model](device_model.md)
- [API Coverage](../15_references/os3_api_coverage.md)

[^list]: Four joysticks on the emulated X5000 with FE Update 1; an empty list on three systems with FE Update 2, the emulated X5000, Pegasos II and Sam460ex. All three have the drivers in `LIBS:AmigaInput` but no `AmigaInput.prefs`. The presence of `gameport.device` was checked on the emulated machines, also a Classic Amiga.
[^usb]: Strings and imports of hid.usbfd 53.12, usbhidgate.library 53.3 and `Generic_usb.driver` 53.3. That input handlers do not see a gamepad is our conclusion.
[^loaded]: Modules in memory on the emulated X5000, compared with the files in `LIBS:AmigaInput/` and `ENVARC:Sys/AmigaInput/`. Calibration is described in `AmigaInput.doc/AIN_ReadDevice`. That the preferences program writes the list is our conclusion.
[^api]: `AmigaInput.doc`, `amigainput/amigainput.h` and `interfaces/amigainput.h`; value ranges and the inactive window are from the autodoc. All measured answers in this section and in the pitfalls come from AmigaInput.library 53.3 on the emulated X5000. An API version of 99 returned NULL.
[^events]: Emulated X5000 with artificial mouse movements. The meaning of `TimeStamp` is inferred from its growth.
[^driver]: `AI_Driver.doc`, compared with the headers of SDK 54.25 and the interface of `Generic_Mouse.driver` 52.1 in memory.
[^lowlevel]: The use of AmigaInput was read in lowlevel.library 52.3; `ReadJoyPort()` was called on the emulated X5000.
[^compare]: AmigaOS 3.x: [`ReadJoyPort()`](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node0468.html) in the autodoc of lowlevel.library, and the gameport chapter of *Amiga ROM Kernel Reference Manual: Devices*, [reading events](http://amigadev.elowar.com/read/ADCD_2.1/Devices_Manual_guide/node00B5.html). SDL 2: [`SDL_GameControllerOpen()`](https://wiki.libsdl.org/SDL2/SDL_GameControllerOpen), [button events](https://wiki.libsdl.org/SDL2/SDL_ControllerButtonEvent), [the default for programs in the background](https://wiki.libsdl.org/SDL2/SDL_HINT_JOYSTICK_ALLOW_BACKGROUND_EVENTS). Windows: [Getting Started with XInput](https://learn.microsoft.com/en-us/windows/win32/xinput/getting-started-with-xinput). Linux: [input subsystem](https://docs.kernel.org/input/input.html), [gamepad specification](https://docs.kernel.org/input/gamepad.html), and [`evdev.c`](https://github.com/torvalds/linux/blob/master/drivers/input/evdev.c) for the distribution to all readers.
