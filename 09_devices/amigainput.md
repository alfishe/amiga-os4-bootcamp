[← Home](../README.md) · [Devices](README.md)

# AmigaInput — Joysticks, Gamepads and Their Drivers

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE; AmigaInput.library 53.3, hid.usbfd 53.12, usbhidgate.library 53.3, lowlevel.library 52.3, measured on the emulated X5000 without a joystick; the empty list also with 53.4 (FE Update 2)

## Overview

Ask AmigaInput.library on the test system which joysticks it knows, and it names four. The machine has none. The list contains every unit of every *configured* driver, among them two drivers for the game port of a Sound Blaster Live that is not installed. A game that takes the first joystick of the list has chosen a device that never moves. On three other systems the same question gives an empty list, without even the mouse, because no drivers were configured there.

AmigaOS 3.x had two joystick ports at fixed addresses, `gameport.device` above them and `lowlevel.library` for games. On an X5000 `gameport.device` does not exist `[Live]`. A gamepad now has any number of axes and buttons and may be plugged in at any time. AmigaInput.library answers this with three ideas:

1. **Drivers are files** in `LIBS:AmigaInput/`. Each one describes its units.
2. **A program asks** what an axis or a button is and where its value is.
3. **A context** belongs to one program and optionally to one window. If the window is inactive, the program gets nothing.

The library is small and mostly unchanged since 2011. The parts of it that need no hardware can be tested with the mouse, which is also an AmigaInput device.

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

`hid.usbfd` is the function driver for all HID devices. The [USB stack](usb_stack.md) starts it when a device is attached. It reads the report descriptor and creates a handler for each application that the device declares: mouse, keyboard, joystick or consumer control. Its strings show the split `[RE]` `hid.usbfd 53.12`:

- Mouse and keyboard events go to `input.device`, as ever. Two processes with the names "HID Mouse" and "HID Keyboard" do it.
- A joystick or gamepad goes to `usbhidgate.library`. If this library is missing, the driver writes `No usbhidgate.library` to the log.

`usbhidgate.library` is only an exchange point. The other user on the disk is `Generic_usb.driver`, which opens it and has a process with a port of its own `[RE]`. So a gamepad needs three modules that were made at three different times, and an input handler of `input.device` should not see a gamepad `[Inferred]`.

The chain for gamepads was read from the files. It was not seen working, because no gamepad was attached.

### Which Drivers Are Loaded

`AIN_CreateContext()` loads the drivers, not the opening of the library. After it these modules were in memory `[Live]`:

| Module | Version | In the list of devices |
|---|---|---|
| `Generic_Mouse.driver` | 52.1 | `Generic_Mouse` |
| `Generic_usb.driver` | 53.3 | nothing: no gamepad attached |
| `PCI_GamePort.driver` | 53.1 | `PCI_GamePort` |
| `PCI_GamePortHornet.driver` | 52.2 | `PCI_HornetGP` |
| `PCI_Soundcard.driver` | 52.2 | `PCI_sblive` |
| `PCI_SoundCardHornet.driver` | 52.2 | `PCI_sblive_hornet` |

These are exactly the drivers named in `ENV:Sys/AmigaInput/AmigaInput.prefs`. `Generic_Keyboard.driver` and `PCI_CatweaselJoystick.driver` are in the directory but not in the file, and were not loaded. So **copying a driver to the directory is not enough**: the user must open the AmigaInput preferences program, which writes the list `[Inferred]`. The drivers stayed in memory after the program had ended `[Live]`.

**Without the file the list is empty.** Three FE Update 2 systems with AmigaInput.library 53.4 (emulated X5000, Pegasos II and Sam460ex) have the drivers in `LIBS:AmigaInput` but no `AmigaInput.prefs`. There `AIN_CreateContext()` succeeds, `AIN_EnumDevices()` returns FALSE without calling your function, and `AIN_GetError()` gives 21, `AINERR_NO_DEVICES` `[Live]`. Tell the user to open the preferences program instead of ending silently.

Calibration and dead zones are in further files such as `Generic_usb_0.prefs`. The drivers apply them, and a program receives corrected values `[AutoDoc]` `AmigaInput.doc/AIN_ReadDevice`.

---

## Using the Library

The interface has the name `main` and the type `struct AIN_IFace`.

| Step | Call | Note |
|---|---|---|
| 1 | `AIN_CreateContext(1, tags)` | 1 is the API version; 99 returned NULL `[Live]` |
| 2 | `AIN_EnumDevices(ctx, function, data)` | your function gets each device; return TRUE to stop |
| 3 | `AIN_Query(ctx, id, what, arg, &value, size)` | offsets, names, classes |
| 4 | `AIN_ObtainDevice(ctx, id)` | starts the driver for this unit |
| 5 | `AIN_ReadDevice()` or `AIN_GetEvent()` | two modes, see below |
| 6 | `AIN_ReleaseDevice()`, `AIN_DeleteContext()` | |

### Choosing a Device

`AIN_EnumDevices()` returns TRUE only if your function returned TRUE for a device. If it returned FALSE for all of them, the result is FALSE, although there were devices `[Live]`.

The question for a real joystick is `AINQ_CONNECTED`. Measured answers `[Live]`:

| Device | Type | Axes, buttons, hats | `AINQ_CONNECTED` |
|---|---|---|---|
| `Generic_Mouse` | mouse | 2, 3, 0 | **the query fails** |
| `PCI_GamePort` | joystick | 0, 4, 1 | 0 |
| `PCI_HornetGP` | joystick | 0, 8, 0 | 0 |
| `PCI_sblive` | joystick | 0, 4, 1 | 0 |
| `PCI_sblive_hornet` | joystick | 0, 8, 0 | 0 |

So distinguish three answers: yes, no and "this driver does not know the question". `AINQ_SUBCLASS` and `AINQ_LAYOUT_CLASS` are weaker hints; all four PCI drivers call themselves a flight stick.

The numbers in `AIN_Device` can also be provisional: `PCI_sblive_hornet` reported 0 axes in the list and 2 in the query `[Live]`. Query after obtaining the device.

### Where the Values Are

`AIN_ReadDevice()` returns a pointer to an array of `int32`. Its layout is different for each device. The offsets come from the library:

| Query | Mouse | `PCI_GamePort` |
|---|---|---|
| `AINQ_BUTTON_OFFSET`, 0 | 0 | 0 |
| `AINQ_AXIS_OFFSET`, 0 | 3 | query fails, no axes |
| `AINQ_AXIS_OFFSET`, 1 | 4 | query fails |
| `AINQ_HAT_OFFSET`, 0 | query fails | 8 |

Axes and hats go from −32768 to 32767, digital buttons are 0 or 1, analog buttons 0 to 32767 `[AutoDoc]`. The array belongs to the driver: read only, and copy what you want to keep. The pointer was the same for each call `[Live]`.

**The mouse does not follow the rule for axes.** It adds up the movement: after a step of +7 and two of +5 the X axis was 17, and a second read without movement gave 17 again `[Live]`. For a mouse take the difference between two reads.

### Two Modes

| | Polling | Events |
|---|---|---|
| Set-up | nothing | `AINCC_Port` for the context, then `AIN_SetDeviceParameter(ctx, dev, AINDP_EVENT, TRUE)` |
| Get data | `AIN_ReadDevice()` | wait for the port, then `AIN_GetEvent()` until NULL |
| Value of a mouse axis | sum | **movement since the last event** |
| Right for | games with a frame loop | programs that sleep |

Measured `[Live]`:

- Without a port, switching to events fails with error 14, `AINERR_NO_PORT`.
- One movement in both directions gives two events, one per axis, with the same time stamp.
- **`AIN_ReadDevice()` gives wrong mouse values in event mode.** The call succeeds. But after a movement of (9, 4) the array contained x = 13, y = 0, in three of three runs; the events themselves were correct. The driver apparently adds both movements to the X axis. The error stays in the sums after switching back to polling. Do not mix the modes.
- Events are not taken from the port with `GetMsg()`. The port gives you the signal, `AIN_GetEvent()` the event, `AIN_FreeEvent()` releases it.
- `TimeStamp` grew by 65,537 to 65,557 for one second of waiting. It is a fixed-point number, seconds in the upper 16 bits and fractions in the lower ones `[Inferred]`. It wraps after 18 hours.

---

## Complete Example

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

Output `[Live]`. For the test, a changed version sent two artificial mouse movements to `input.device`, (12, −4) and back:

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

## Testing Without a Joystick

| What you want to test | How | Result here |
|---|---|---|
| Listing, queries, errors | any system | works |
| Polling and events | the mouse, moved by hand or by `IND_WRITEEVENT` to `input.device` | works |
| "No joystick" in your program | a system whose preferences list the game port drivers | four absent joysticks: a good test |
| No devices at all | a system without `AmigaInput.prefs` | empty list, error 21 |
| Axes with a center, hats, dead zones | a real gamepad | not possible here |
| Plugging in while the program runs | a real gamepad | not possible here |

Keep the code that interprets values in a function of your own that takes numbers. It can then be tested with a table. An emulator can only help if it can pass a USB gamepad to the guest; this was not tried.

---

## Writing a Driver

A driver is an AmigaOS library with the name `*.driver` whose interface contains the functions of `AI_Driver.doc` `[AutoDoc]`:

| Function | Task |
|---|---|
| `AINS_TestUnit(id)` | is the hardware there? TRUE if it cannot be tested |
| `AINS_InitDriver(id)` | allocate the unit; install the timer interrupt if you must sample |
| `AINS_Read(id)` | return the last sample, fast |
| `AINS_Read_KBD(id, buffer)` | key matrix, 0 if this is not a keyboard |
| `AINS_SetEventMode(id, mode)` | remember the mode for this unit |
| `AINS_CleanUp(id)` | free the unit |

The order of the values must be: axes, buttons, hats, says the document. The mouse driver has the buttons first (0 to 2) and the axes behind them `[Live]`. For programs this makes no difference if they use the offsets.

**The SDK is not sufficient.** The document refers to a structure `AIN_ModInfo` that describes axes, buttons and names. No header of SDK 54.25 contains it, nor the interface of a driver `[SDK]`. The interface of `Generic_Mouse.driver` has 19 methods `[Live]`, four of them the usual ones of every interface. Of the other 15 only six are documented. Without the old driver kit or disassembly, a new driver is not possible.

For **USB** you rarely need one: a gamepad that follows the HID standard is a matter for `hid.usbfd` and `Generic_usb.driver`. A gamepad with its own protocol needs a USB function driver, and for that there is documentation; see [The USB stack](usb_stack.md). How it would hand its data to `usbhidgate.library` is not documented. [Driver Models](../14_driver_development/driver_models.md) compares the driver classes.

---

## `lowlevel.library`

All 15 functions of 3.x exist ([API Coverage](../15_references/os3_api_coverage.md)), and the library uses AmigaInput internally `[RE]`. The user assigns AmigaInput units to ports in the preferences (`LowLevel.prefs`).

Without assignment `ReadJoyPort()` returned 0, `JP_TYPE_NOTAVAIL`, for the ports 0 to 3 `[Live]`. On 3.x port 0 was the mouse. A ported game that waits there for a mouse button waits forever.

---

## When to Use What

| Program | Use |
|---|---|
| New game with gamepad | AmigaInput, polling once per frame |
| Mouse and keyboard in a game | IDCMP messages of your window, not AmigaInput |
| Ported 3.x game | `lowlevel.library`, with a keyboard alternative |
| Port with SDL | SDL; its AmigaOS version was not examined here |
| Mouse or keyboard for the whole system | input handler of `input.device` |

---

## Pitfalls

### 1. Fixed Offsets

```c fragment
int32 *data;
IAIN->AIN_ReadDevice(ctx, dev, (APTR *)&data);
x = data[0];            /* Wrong: for the mouse this is the left button */
```

Query `AINQ_AXIS_OFFSET` once after you have obtained the device. If it fails, the axis does not exist.

### 2. Obtaining a Device Twice

In one context the second `AIN_ObtainDevice()` for the same device returns NULL with error 11, `AINERR_DOUBLEOBTAIN`. Two contexts could both obtain the mouse `[Live]`, although the document speaks of different devices for different contexts.

### 3. Reading `AIN_GetError()` After Success

A successful call does not reset the error. After an error 14 a correct `AIN_Set()` still showed 14 `[Live]`. Look at the return value first.

### 4. Ignoring the Result of `AIN_ReadDevice()`

If the device is inactive the call returns FALSE, error 1, and the data pointer is NULL `[Live]`. With `AINCC_Window` this happens each time the user clicks on another window `[AutoDoc]`. Treat it as "all buttons released"; otherwise the ship keeps firing.

### 5. No Alternative

Many users have no joystick. A game must be playable with the keyboard, and must not end because the list is empty.

---

## What Programmers From Other Systems Get Wrong

- **3.x:** there are no ports 0 and 1. A device has an ID, and it can change when drivers or devices change. Store the name, not the ID `[Inferred]`.
- **3.x:** do not count on the hardware registers and `gameport.device`. The device is missing on the X5000 and the Sam460ex. It opens (52.1) on a Pegasos II and on a Classic Amiga `[Live, emulated]`.
- **SDL, XInput:** there is no standard layout. Button 0 is the first one that the device reports, so let the user assign buttons.
- **Linux:** there is no event file for each device. `input.device` is not the place to look for gamepads.

## Unknown or Not Tested

- Everything that needs a gamepad: the USB chain in operation, hats, dead zones, plugging and unplugging, force feedback (the header has nothing for it).
- `AIN_RequestDevice()` and `AIN_FreeRequest()`, a requester for choosing a device. They are in the interface and have tags in the header (`AIREQ_…`), but no autodoc. They need a user.
- Obtaining a PCI game port that is not there.
- `Generic_Keyboard.driver`.

## References

- SDK 54.25: `amigainput/amigainput.h`, `interfaces/amigainput.h`, `libraries/lowlevel.h`
- SDK 54.25 autodocs: `AmigaInput.doc`, `AI_Driver.doc`, `Gameport_pci.doc`, `lowlevel.doc`
- System disk: `LIBS:AmigaInput/`, `ENVARC:Sys/AmigaInput/`, strings of the modules named

## See Also

- [The USB Stack](usb_stack.md)
- [Driver Models](../14_driver_development/driver_models.md)
- [Device Model](device_model.md)
- [API Coverage](../15_references/os3_api_coverage.md)
