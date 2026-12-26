[← Home](../README.md) · [Devices](README.md)

# The USB Stack — Parts, Boot, Driver Choice, Transfers, Versions

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 Final Edition; most of it was examined with usbsys.device 53.14 (FE Update 1) on an emulated X5000. Later stacks can do more, see [Versions](#versions)

## Overview

The USB stack is the part of AmigaOS 4 that finds the devices on the Universal Serial Bus, chooses a driver for each of them, and moves their data. Keyboard, mouse, USB sticks, card readers and gamepads all go through it. If you only use such devices, you never see it: a stick appears as a volume, a key press as an input event. You need this page if you want to know why a device is not recognized, talk to a USB gadget from a program, or write a driver.

The stack consists of a center, `usbsys.device`, and drivers of two kinds. A **host controller driver** knows one type of USB controller chip. A **function driver** knows one class of USB devices, for example storage or keyboards. The center connects the two, so a function driver works with every controller.

AmigaOS 3.x had no USB in the system; third parties supplied stacks with their own driver interfaces. In OS 4 the stack is part of the Kickstart, the set of modules that is loaded before anything else, and its interfaces are documented in the SDK.

It has to be there that early because mouse, keyboard and possibly the boot disk are USB devices. They must work in the boot menu, when there is no file system to load a driver from and no process to run one in. Later the stack has to change over to the drivers on disk, without losing the devices that the user is touching. Most of the design follows from this: two registries for drivers, one in memory and one on disk; two sets of drivers for mouse and keyboard, small ones for the boot and a full one for later; and a module with no other job than to hold back the boot until the bus has been searched.

You should know what a device and an I/O request are ([The Device Model](device_model.md)). To write a driver of your own, continue with [Writing a USB Function Driver](../14_driver_development/usb_function_driver.md).

---

## Choosing Your Way In

| Task | Use |
|---|---|
| Read a USB stick | the file system; you never see USB |
| Read a gamepad | AmigaInput.library |
| Talk to a gadget from one program | open `usbsys.device`, find and claim the interface |
| Make a gadget work as soon as it is plugged in | a function driver with a descriptor file |
| Support a device in the boot menu | a function driver in the Kickstart, registered in memory |
| A new controller chip | an HCD |

Take the first row that fits. A program that claims an interface itself is right for a tool that the user starts by hand; a function driver is right for everything that should work without being started. Before you write a driver for a gamepad or a keyboard-like gadget, check whether it follows the HID standard (human interface devices): then the driver exists already.

---

## The Terms of USB

| Term | Meaning |
|---|---|
| Function | one attached device |
| Interface | a logical unit of a function, such as "keyboard" or "storage". It has nothing to do with the interfaces of AmigaOS libraries |
| Endpoint | an address within an interface that data goes to or comes from |
| Descriptor | a small record in which the device describes itself: vendor, product, class, interfaces, endpoints |
| Class | a number for the kind of device, for example 3 for HID and 8 for storage |
| Hub, root hub | a function that adds ports; the root hub is the set of ports at the controller itself |

A keyboard with a built-in pointing device is one function with two interfaces and needs two drivers.

---

## The Parts

```mermaid
flowchart TB
    APP["Program that opens usbsys.device"] --> SYS
    FD["Function drivers<br/>hub, hid, massstorage"] --> SYS["usbsys.device<br/>the stack"]
    RES["usbresource.library<br/>registry in memory"] --> SYS
    DSK["DEVS:USB/fdclasses, DEVS:USB/hcd<br/>registry on disk"] --> SYS
    SYS --> E["ehci.usbhcd"]
    SYS --> O["ohci.usbhcd, uhci.usbhcd"]
    E --> HW["USB controllers"]
    O --> PCI["PCI cards"]
    FD --> IN["input.device"]
    FD --> MNT["mounter.library"]
```

| Part | Kind of module | Task |
|---|---|---|
| `usbsys.device` | Exec device, `main` interface | knows the bus topology, loads drivers, passes requests |
| `usbresource.library` | library | list of drivers and controllers that registered in memory |
| `*.usbhcd` | Exec device, `main` interface | host controller driver (HCD): moves data for one type of controller |
| `*.usbfd` | library | function driver (FD): speaks the protocol of one class of USB device |
| `*.fdclass` | text file | tells the stack which FD handles which descriptors |
| `USBCtrl` | command | starts, stops and restarts the stack |

### Tasks of the Stack

Each driver instance has a process or task of its own. A driver may therefore block in `DoIO()` or `Wait()` without harm to others, and a crashed driver stops only its device. In a task list the names tell you where a request is:[^tasks]

| Task | Priority | Role |
|---|---|---|
| `USB stack` | 18 | the center: requests, notifications |
| `USB stack Process` | 0 | the part that may use DOS: loads drivers and reads descriptor files |
| `EHCI Controller Task Unit 0`, `Unit 1` | 15 | one for each controller |
| `USB Fkt Init` | — | short-lived: initializes one newly attached function |
| `USB FD ifc start`, `USB FD fkt start` | — | runs one function driver; it carries the name of the driver while that runs |
| `hid.usbfd`, `hub.usbfd` | 10, 0 | drivers that stay |

---

## From the Reset to the Desktop

```mermaid
sequenceDiagram
    participant R as Boot sequence
    participant S as usbsys.device
    participant H as ehci.usbhcd
    participant F as Boot drivers
    participant D as Drivers on disk
    R->>R: usbresource.library, then FDs<br/>and HCDs register, priority -46
    R->>S: init, priority -48
    S->>H: open units, init root hubs
    S->>F: start hub, keyboard, mouse drivers
    activate R
    Note over R: USB boot point delay,<br/>priority -49, holds the boot
    F-->>S: USBIfcDriverRunning()
    Note over S,F: A hub reports only after everything behind it was added
    Note over R,S: The wait ends after the last report, or by timeout
    deactivate R
    R->>R: boot menu, then DOS
    R->>S: USBCtrl START in the Startup-Sequence
    S->>S: USB stack Process, full boot
    S->>D: read DEVS:USB, start hid.usbfd
    F->>F: weakly bound boot drivers leave
```

**1. Registration.** The function drivers (FDs) and host controller drivers (HCDs) in the Kickstart are residents with priority −46. They add themselves to usbresource.library with `USBResRegisterFD()` and `USBResRegisterHCD()`. At that point usbresource.library is already there and the stack is not yet running. The developer guide of the SDK reserves the priorities −46 and −47 for this step.

**2. Start of the stack.** `usbsys.device` has priority −48. It opens the registered HCDs and initializes their root hubs. A root hub is the set of ports at the controller itself, and it is handled by the ordinary `hub.usbfd`.

**3. Waiting.** The resident `USB boot point delay` with priority −49 holds the boot until the drivers report that they run. A hub driver reports only after it has added everything behind it, so the last report means that the tree is complete. A timeout ends the wait in any case, with the message "Boot delay timed out before USB bus was enumerated".

**4. Full boot.** The arrival of DOS alone does not trigger this step. `S:Startup-Sequence` runs `USBCtrl START`, after `IPrefs`, and only then does `USB stack Process` appear, the part of the stack that can read files. Without a startup sequence you should be left with the drivers from memory.

The changeover itself is a matter of one tag. The boot drivers for keyboard and mouse are registered with *weak binding* (`USBA_FD_WeakBinding`), which means "end me when the stack is fully booted". Their tasks end, `hid.usbfd` is loaded from `DEVS:USB/fd`, and it takes over the devices.[^boot]

For [resident modules](../02_boot/resident_modules.md) and the later steps see the boot section.

---

## How a Driver Is Chosen

When a hub reports a new device, the stack reads its descriptors and searches both registries. An entry on disk is a short text file. This is the one of the HID driver (keyboards, mice and other human interface devices):

```text
FUNCTIONDRIVER
NAME      "HID driver"
CLASS     0x03
TYPE      INTERFACE
PRI       5
DRIVER    "hid.usbfd"
```

A keyword that is missing matches everything. `CLASS` alone takes every device of the class; `VENDOR` with `PRODUCT` takes one model. The driver with the highest `PRI` (0 to 255) is asked first, and "asked" is meant literally: the stack starts the driver, and the driver may refuse with `USBERR_UNSUPPORTED`. Then the next one gets its turn.[^choice]

The search for a driver is a loop over the candidates, and the driver has the last word:

```mermaid
flowchart TD
    H["A hub reports a new function"] --> D["The stack reads its descriptors"]
    D --> S["Candidates from both registries:<br/>usbresource.library and the<br/>.fdclass files read at the start"]
    S --> M{"A matching entry<br/>that was not tried?"}
    M -- no --> N["No driver is started"]
    M -- yes --> P["Start the driver of the entry with<br/>the highest PRI, in a process of its own"]
    P --> R{"What does its<br/>entry function return?"}
    R -- "USBERR_UNSUPPORTED" --> M
    R -- "USBERR_NOERROR" --> B["Handled: the search ends"]
```

*A driver that accepts the device stays inside its entry function while it serves it, so the second answer usually comes only after the device has left.*

So you can take a device away from the system. A USB stick normally goes to `massstorage.usbfd`, with priority 5. After an example driver had been registered for the stick's vendor and product with priority 10, the same stick went to the example driver.

**The files are read only when the stack starts.** A new `.fdclass` file in `DEVS:USB/fdclasses` has no effect on a device that is plugged in afterwards. It takes a `USBCtrl RESTART`, which asks the user for permission in a requester. A program that wants to add a driver without a restart must call `USBResRegisterFD()`, and that works at once. For HCDs there is no such way: they are opened only while the stack boots.

### What Is Installed, and What Is Missing

| Descriptor file | Class | Priority |
|---|---|---|
| `bootkeyboard`, `bootmouse` | 3, boot subclass | 1 |
| `hid` | 3 | 5 |
| `massstorage` | 8 | 5 |
| `ptp` (cameras) | 6 | 1 |
| `camdmidi` | 1, subclass 3 | 0 |
| `hub` | 9 | 0 |

There is no descriptor for a printer class, for USB audio streaming, for video or for Bluetooth in the examined FE Update 1 installation. `usbprinter.device` exists, but it is an Exec device that somebody has to open, and opening it without a printer did not return within 20 seconds.

---

## Ownership: Raw and Claimed Objects

A USB device can disappear at any time, also in the middle of a function call. The stack protects its structures with two levels of reference:

| | Raw (`UsbRawInterface`) | Claimed (`UsbInterface`) |
|---|---|---|
| You get it from | `USBFindInterface()` or the startup message | `USBClaimInterface()` |
| Holders | many | one |
| Allows | reading cached descriptors and attributes | transfers |
| Give back with | `USBUnlockInterface()` | `USBDeclaimInterface()` |

The same pair exists for functions. While one of the references is held, the memory stays valid even if the device is gone; only the transfers fail, with `USBERR_DETACHED` (−11). A claimer can give a message port and receives a notification when the device leaves.

The two references of a program that found an interface itself and claimed it:

```mermaid
stateDiagram-v2
    Raw: raw reference, locked - descriptors readable
    state "claim held, next to the raw reference" as Held {
        Claimed: device attached - transfers allowed
        Gone: device detached - structures still valid
        Claimed --> Gone: detach notification to the port
    }
    [*] --> Raw: USBFindInterface()
    Raw --> Claimed: USBClaimInterface()
    Held --> Raw: USBDeclaimInterface()
    Raw --> [*]: USBUnlockInterface()
    note right of Gone: transfers fail with USBERR_DETACHED, -11
```

*`USBDeclaimInterface()` ends only the claim: afterwards no driver owns the interface and no port is bound to it. The raw reference from `USBFindInterface()` is a second, separate one and still has to be unlocked, also when the device is gone. Not documented: whether it may be unlocked while the claim is held, and who unlocks the reference of a startup message.*[^claim]

In a search the order matters. `USBFindInterface()` returns a locked reference, and it needs the previous one to find the next. So the previous one may be unlocked only *after* the next call.[^guide]

---

## A Transfer

An FD does not know packets, frames or controllers. It fills a `struct USBIOReq`, an IORequest with extra fields, and sends it to `usbsys.device` with `DoIO()` or `SendIO()`:

```mermaid
sequenceDiagram
    participant F as Function driver
    participant S as usbsys.device
    participant H as HCD task
    participant C as Controller
    F->>S: CMD_READ, endpoint, buffer
    S->>H: CMD_READ, USBIOReqHCD
    H->>C: transfer descriptors
    C->>C: many packets on the bus
    C-->>H: interrupt
    H-->>S: ReplyMsg, io_Error, io_Actual
    S-->>F: ReplyMsg
```

| Transfer type | Used for | Request |
|---|---|---|
| Control | commands, descriptors | `io_SetupData` plus data, or the helper `USBEPControlXfer()` |
| Bulk | disks, printers | data only |
| Interrupt | keyboard, hub state | data only; the controller polls at the interval of the endpoint |
| Isochronous | audio, video | several transfer setups per request; stack 53.17 or later |

`USBIOReq` structures must come from `USBAllocRequest()`. The stack keeps private data beside them to take back requests when a device disappears. There is no quick I/O: every request is queued.

### Alignment of the Buffer

A function driver passes an ordinary pointer. Mapping it for the controller is the job of the HCD. The controller transfers directly to memory, and a CPU cache line that contains both the edge of the buffer and unrelated data would be damaged by that. So the HCD must copy the edges, or all, through a buffer of its own, unless the caller promises that the memory around the buffer is safe. That promise is the flag `USBIOF_BUFFER_CACHEALIGNED` in `io_UsbFlags`, which exists since stack 53.18.

### Byte Order

USB is little-endian and the stack converts nothing, because it does not know which bytes form a number. Descriptor fields of 16 bits need `LE_WORD()` from `usb/usb.h`.

---

## Host Controllers

An HCD is an Exec device with the suffix `.usbhcd`. Its `main` interface tells it about the bus (`USBHCInitRootHub()`, `USBHCAddFunction()`, `USBHCAddEndPoint()`), and `CMD_READ` and `CMD_WRITE` carry the data. The stack opens it exclusively, so a second `OpenDevice()` returns `IOERR_UNITBUSY` (−6).[^hcd]

| HCD | Hardware on the X5000 | State |
|---|---|---|
| `ehci.usbhcd` 53.24 | both controllers inside the P5020 | 2 units open |
| `ohci.usbhcd` 53.21 | only with a PCI card | loaded, not opened |
| `uhci.usbhcd` 53.13 | only with a PCI card | loaded, not opened |

Other machines use other drivers of the same set. A Pegasos II runs `uhci.usbhcd` with two units and a Sam460ex `ehci.usbhcd`; the Classic installation has only `highway.usbhcd` 1.7, for the clock port.

On the X5000, the on-chip controllers are at 0xFE210100 and 0xFE211100, with the virtual interrupts 60 and 61. The driver has this knowledge in its code, next to a branch for another machine. The controllers are EHCI-compatible, with one port each and with extra registers of the chip vendor around the standard ones. The standard registers are little-endian, the extra ones from offset 0x400 on big-endian.[^p5020usb] On the X5000/20 the high speed of these ports has a hardware fault, see [High Speed on the X5000](#high-speed-on-the-x5000).

#### High Speed on the X5000

**The X5000/20 is affected, the X5000/40 probably not; the second part is our conclusion.** The controllers of the P5020 can negotiate high speed, 480 Mbit/s, but the chip maker does not support it: "High-speed operation is not supported", says the manual, because of erratum A-005275. According to the engineers who wrote the workaround for Linux, the hardware then **corrupts received packets at random**. Full speed (12 Mbit/s) and low speed (1.5 Mbit/s) are not affected. The P5020 has the fault in its revisions 1.0 and 2.0, the P5040 of the X5000/40 only in revision 1.0. A published start message of an X5000/20 shows revision 2.0. The manual of the P5040 describes revision 2.1 and lists 480 Mbit/s as supported. Which revision the boards of the X5000/40 carry was not seen; the firmware prints it at the start, in the line that begins with `CPU0:`.

The cure is one bit in the port register, which makes the port connect at full speed only. Linux sets it if the device tree of the machine marks the controller as affected; whether that of the X5000 does was not checked. `ehci.usbhcd` did not set it in our logs, so nothing we saw keeps a real board from running at high speed, with errors that software has to repeat or report. Whether this explains USB trouble on real boards was not examined.

To see what your machine does, look at the speed in a bus listing such as the one further down on this page. On an X5000/20 a hub or stick at "high speed" on `ehci.usbhcd` works in the faulty mode. At full speed it transfers at most about 1.5 MB/s. Large copies belong on SATA or on a USB card with a controller of its own.[^hsfault]

#### USB 3 and Slow Devices

A driver for xHCI, the USB 3 standard, is not installed; the constant `USB_SPEED_SUPER` in the SDK shows that the interface has room for it.

Many PC boards with an EHCI controller have a companion controller (OHCI or UHCI) for slow devices. The P5020 has none, so a full-speed keyboard here runs on the EHCI driver. The transaction translator that this needs is in the controller itself. A driver uses it with the ordinary data structures of EHCI: it reads the speed of the attached device from two bits of the port register that the EHCI standard does not have, and enters 0 as the address of the hub. Whether `ehci.usbhcd` follows this in every case was not traced.

---

## Complete Example: List the Bus

The program prints the tree of functions with their endpoints, and then the driver of each interface. It only reads, and it can run while all devices are in use.

```c
#include <exec/exec.h>
#include <proto/exec.h>
#include <proto/usbsys.h>
#include <usb/system.h>
#include <usb/usb.h>
#include <stdio.h>

struct USBSysIFace *IUSBSys;

/* A string descriptor holds UTF-16 in little-endian order. */
static void print_string(struct USBBusDscHead *d)
{
    if (d != NULL)
    {
        const uint8 *p = (const uint8 *)d + 2;
        const uint8 *end = (const uint8 *)d + d->dh_Length;
        for (; p + 1 < end; p += 2)
            putchar((p[1] == 0 && p[0] >= 32 && p[0] < 127) ? p[0] : '?');
        IUSBSys->USBFreeDescriptors(d);
    }
    else
        printf("(no name)");
}

static void show_function(struct UsbRawFunction *f)
{
    static const char * const speeds[] = { "low", "full", "high", "super" };
    struct USBBusDevDsc *dev = NULL;
    struct USBBusCfgDsc *cfg = NULL;
    struct USBBusDscHead *product = NULL, *d;
    STRPTR hcd = NULL;
    uint32 unit = 0, speed = 0;
    int32 level = 0;

    IUSBSys->USBGetRawFunctionAttrs(f,
        USBA_DeviceDesc,        &dev,
        USBA_ConfigurationDesc, &cfg,
        USBA_ProductName,       &product,
        USBA_HCD_Name,          &hcd,
        USBA_HCD_Unit,          &unit,
        USBA_DeviceSpeed,       &speed,
        USBA_Level,             &level,
        TAG_DONE);

    printf("%*s%s/%lu %s speed", (int)level * 2, "", hcd ? hcd : (STRPTR)"?",
           unit, speed < 4 ? speeds[speed] : "?");
    if (dev != NULL)
        printf(" %04X:%04X class %02X", LE_WORD(dev->dd_VendorID),
               LE_WORD(dev->dd_Product), dev->dd_Class);
    printf(" ");
    print_string(product);
    printf("\n");

    for (d = (struct USBBusDscHead *)cfg; d != NULL; d = IUSBSys->USBNextDescriptor(d))
    {
        if (d->dh_Type == USBDESC_INTERFACE)
        {
            struct USBBusIntDsc *i = (struct USBBusIntDsc *)d;
            printf("%*s  interface %u alt %u class %02X/%02X/%02X\n",
                   (int)level * 2, "", i->id_InterfaceID, i->id_AltSetting,
                   i->id_Class, i->id_Subclass,
                   i->id_Protocol);
        }
        else if (d->dh_Type == USBDESC_ENDPOINT)
        {
            struct USBBusEPDsc *e = (struct USBBusEPDsc *)d;
            printf("%*s    endpoint %02X type %u max %u interval %u\n",
                   (int)level * 2, "", e->ed_Address, e->ed_Attributes & 3,
                   LE_WORD(e->ed_MaxPacketSize), e->ed_Interval);
        }
    }

    IUSBSys->USBFreeDescriptors((struct USBBusDscHead *)dev);
    IUSBSys->USBFreeDescriptors((struct USBBusDscHead *)cfg);
    IExec->FreeVec(hcd);
}

static void show_interface(struct UsbRawInterface *r)
{
    struct USBBusIntDsc *i = NULL;
    struct USBBusDscHead *product = NULL;
    STRPTR owner = NULL;

    IUSBSys->USBGetRawInterfaceAttrs(r, USBA_InterfaceDesc, &i,
        USBA_ProductName, &product, USBA_OwnerStr, &owner, TAG_DONE);
    if (i != NULL)
        printf("class %02X/%02X/%02X driven by %-24s ", i->id_Class,
               i->id_Subclass, i->id_Protocol, owner ? owner : (STRPTR)"nobody");
    print_string(product);
    printf("\n");
    IUSBSys->USBFreeDescriptors((struct USBBusDscHead *)i);
    IExec->FreeVec(owner);
}

int main(void)
{
    struct MsgPort *port = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);
    struct IORequest *io = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
        ASOIOR_Size, sizeof(struct USBIOReq), ASOIOR_ReplyPort, port, TAG_DONE);

    if (io != NULL && IExec->OpenDevice("usbsys.device", 0, io, 0) == 0)
    {
        struct Library *base = (struct Library *)io->io_Device;
        IUSBSys = (struct USBSysIFace *)IExec->GetInterface(base, "main", 1, NULL);
        if (IUSBSys != NULL)
        {
            struct UsbRawFunction *f = NULL, *next;
            uint32 full = 0, hcds = 0;

            IUSBSys->USBGetStackAttrs(USBA_Stack_Fullbooted, &full,
                USBA_Stack_NumberofHCDs, &hcds, TAG_DONE);
            printf("usbsys.device %u.%u, %s, %lu host controller drivers\n",
                   base->lib_Version, base->lib_Revision,
                   full ? "full boot" : "boot drivers only", hcds);

            /* Get the next function before the lock on this one goes. */
            while ((next = IUSBSys->USBFindFunction(f, USBA_SeeClaimed, TRUE,
                                                    TAG_DONE)) != NULL)
            {
                if (f != NULL)
                    IUSBSys->USBUnlockFunction(f);
                f = next;
                show_function(f);
            }
            if (f != NULL)
                IUSBSys->USBUnlockFunction(f);

            struct UsbRawInterface *r = NULL, *nextr;
            while ((nextr = IUSBSys->USBFindInterface(r, USBA_SeeClaimed, TRUE,
                                                      TAG_DONE)) != NULL)
            {
                if (r != NULL)
                    IUSBSys->USBUnlockInterface(r);
                r = nextr;
                show_interface(r);
            }
            if (r != NULL)
                IUSBSys->USBUnlockInterface(r);
            IExec->DropInterface((struct Interface *)IUSBSys);
        }
        IExec->CloseDevice(io);
    }
    IExec->FreeSysObject(ASOT_IOREQUEST, io);
    IExec->FreeSysObject(ASOT_PORT, port);
    return 0;
}
```

Output of an emulated X5000 with a stick plugged in while the system ran:

```text
usbsys.device 53.14, full boot, 2 host controller drivers
ehci.usbhcd/1 full speed 0000:0000 class 09 Front Roothub (ehci.usbhcd/1)
  interface 0 alt 0 class 09/00/00
    endpoint 81 type 3 max 64 interval 255
ehci.usbhcd/0 full speed 0000:0000 class 09 Rear Roothub (ehci.usbhcd/0)
  interface 0 alt 0 class 09/00/00
    endpoint 81 type 3 max 64 interval 255
  ehci.usbhcd/0 high speed 0409:55AA class 09 QEMU USB Hub
    interface 0 alt 0 class 09/00/00
      endpoint 81 type 3 max 2 interval 255
    ehci.usbhcd/0 full speed 0627:0001 class 00 QEMU USB Keyboard
      interface 0 alt 0 class 03/01/01
        endpoint 81 type 3 max 8 interval 10
    ehci.usbhcd/0 full speed 0627:0001 class 00 QEMU USB Mouse
      interface 0 alt 0 class 03/01/02
        endpoint 81 type 3 max 4 interval 10
    ehci.usbhcd/0 full speed 46F4:0001 class 00 QEMU USB HARDDRIVE
      interface 0 alt 0 class 08/06/50
        endpoint 81 type 2 max 64 interval 0
        endpoint 02 type 2 max 64 interval 0
class 09/00/00 driven by hub.usbfd                Front Roothub (ehci.usbhcd/1)
class 09/00/00 driven by hub.usbfd                Rear Roothub (ehci.usbhcd/0)
class 09/00/00 driven by hub.usbfd                QEMU USB Hub
class 03/01/01 driven by hid.usbfd                QEMU USB Keyboard
class 03/01/02 driven by hid.usbfd                QEMU USB Mouse
class 08/06/50 driven by MassStorage Device Task  QEMU USB HARDDRIVE
```

The root hubs have no vendor ID, because the HCD invents their descriptors so that a hub driver can treat them like a real hub. They report full speed. The hub in this list runs at high speed; the emulated controller has no fault there.

Look for `massstorage.usbfd` as the owner of the stick, and you will not find it. It started a `MassStorage Device Task` and returned; the library is not open any more, and the task holds the claim. At the same time `usbdisk.device` 53.83 appeared in the device list. It answers trackdisk commands, SCSI and 64-bit access like the SATA driver, and from here on a USB disk is an ordinary [block device](../14_driver_development/driver_models.md).

---

## Best Practices

1. Allocate transfer requests with `USBAllocRequest()`, never with `AllocSysObject()`.
2. Check `lib_Version` and `lib_Revision` of the device before you use a feature from the [version tables](#versions).
3. Claim an interface before you transfer, and give a message port with the claim to hear about a detach.
4. Unlock the previous object of a search only after you have the next one.
5. Convert every 16-bit descriptor field with `LE_WORD()`.
6. Register with `USBResRegisterFD()` if the driver must work without a restart of the stack.
7. Keep only driver descriptions in `DEVS:USB/fdclasses`.

---

## Pitfalls

### 1. The Method That Is Not There

```c fragment
/* Wrong: FE Update 1 has no such method, and the call jumps into nothing */
IUSBSys = (struct USBSysIFace *)IExec->GetInterface(base, "main", 1, NULL);
IUSBSys->USBGetFrameNumber(/* ... */);
```

The interface version says nothing about the methods. Compare the version and revision of the device with the [tables below](#versions):

```c fragment
/* Right: 53.18 brought the frame numbers */
if (base->lib_Version > 53 ||
    (base->lib_Version == 53 && base->lib_Revision >= 18)) {
    /* now USBGetFrameNumber() may be called */
}
```

### 2. The Homemade Request

```c fragment
/* Wrong for transfers */
io = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
    ASOIOR_Size, sizeof(struct USBIOReq), ASOIOR_ReplyPort, port, TAG_DONE);
```

Such a request is good enough to *open* the device, but not for transfers. The stack looks for private data beside it and rejects the request with −15, `USBERR_BADARGS`; its own message says "you MUST use USBAllocRequest()".[^badargs]

### 3. The Claim on a Ghost

If you ignore the detach notification, your claim keeps the structures of the stack in memory, and the port of the hub stays connected with a dead function. Reply to the notification, stop the I/O, declaim.

### 4. The Early Unlock

```c fragment
/* Wrong: r is unlocked before the search has used it */
IUSBSys->USBUnlockInterface(r);
r = IUSBSys->USBFindInterface(r, TAG_DONE);

/* Right */
next = IUSBSys->USBFindInterface(r, TAG_DONE);
IUSBSys->USBUnlockInterface(r);
r = next;
```

### 5. The Misread Error

A timeout can arrive before the detach message. The guide of the stack says that `USBERR_TIMEOUT` or `USBERR_XFERFAIL` may appear in place of `USBERR_DETACHED` while the stack does not know yet. Treat a series of errors as a hint and wait for the notification.

---

## Versions

The `main` interface has grown at its end from update to update, but its version number is 1 in all of them, so `GetInterface()` always succeeds. If you call a new method of an old `usbsys.device`, your program jumps to whatever lies behind the function table. Check the version of the device instead. FE Update 1 has 66 methods, while the header of SDK 54.25 declares 76.[^versions]

| | FE Update 1, X5000 | FE Update 2 | FE Update 3 |
|---|---|---|---|
| `usbsys.device` | 53.14 | 53.22 | 53.31 |
| `main`: size, methods | 324, 66 | 356, 74 | 364, 76 |
| New at the end | – | `USBGetEndPointAttrs()`, `USBGetFrameNumber()`, isochronous functions | `USBTraceIoHcdA()`, `USBTraceIoHcd()` |
| `ehci.usbhcd` | 53.24 | 53.26, no isochronous code visible | 53.42, descriptors for isochronous transfers |

The functions for isochronous transfers thus exist from FE Update 2 on. On an EHCI controller the transfers themselves seem to need FE Update 3; that is our conclusion from the code, we did not run any.

FE Update 3 brought a problem of its own: **`usbsys.device` 53.31 crashes at each start if a file in `DEVS:USB/fdclasses` has a very long line**, for example a third-party icon. Keep only driver descriptions there. 53.22 only reported an error for the same file.

Fields and keywords have their own minimum versions. Check `lib_Version` and `lib_Revision` of `io_Device` before you use one of them.

| Feature | Needs usbsys.device |
|---|---|
| `io_TimeOut` in the request | 53.6 |
| owner, speed and level of a function | 53.9 |
| isochronous transfers with several setups | 53.17 |
| `io_UsbFlags`, frame numbers | 53.18 |
| `PRODUCTS` in descriptor files | 53.30 |

---

## Compared With Other Systems

| Concept | AmigaOS 4 | Linux | Where the comparison ends |
|---|---|---|---|
| Center of the stack | `usbsys.device` | USB core | |
| Controller driver | `*.usbhcd` | `ehci-hcd`, `ohci-hcd` | opened only while the stack boots |
| Driver for a class | `*.usbfd` | interface driver, `usb_driver` | each instance is a sequential program with a process of its own |
| Choice of the driver | `.fdclass` file, `PRI` | ID table of the module | the driver with the highest priority is asked first and may refuse |
| Transfer | `USBIOReq`, comes back as a message | URB with a completion callback | no callback in interrupt context |
| Access from a program | claim the interface through the same API as a driver | `libusb`, `usbfs` | no layer in between, and none needed |
| Isochronous transfer | several setups per request, [recent stacks only](#versions) | isochronous URB | |

AmigaOS 3.x had no USB API of its own. A driver written for one of the third-party stacks has to be adapted to this one.[^compare]

---

## FAQ

**My device is not recognized. What can I check?** Run the example program. If the device is listed but "driven by nobody", no driver accepts it. If it is not listed, the controller or its driver does not see it.

**Does USB 3 work?** There is no driver for xHCI, the USB 3 standard, in the examined installation.

**Are there drivers for USB sound, Bluetooth or printers?** There was no descriptor for them in FE Update 1; see [What Is Installed, and What Is Missing](#what-is-installed-and-what-is-missing).

---

## References

- SDK 54.25: `usb/system.h`, `usb/usb.h`, `interfaces/usbsys.h`; `usbsys.doc`, `usbfd.doc`, `usbhcd.doc`, `usbresource.doc`; `Documentation/Developer Info/USB/FunctionDriverGuide.pdf` version 0.5
- NXP, *QorIQ P5020 Reference Manual*, P5020RM, Rev. 5, chapter 16
- NXP, *QorIQ P5040 Reference Manual*, P5040RM, Rev. 3, chapter 16
- [Linux patch for the erratum](https://lists.openwall.net/linux-kernel/2015/10/09/6), October 2015
- x5000-emu, `docs/x5000-peripherals.md` §8

## See Also

- [Drivers and Network History](../16_updates/drivers_network_history.md#usb): the USB modules from release to release
- [Known Defects](../13_diagnostics/known_defects.md#u1-long-lines-in-usb-driver-descriptions): the crash of usbsys.device 53.31 on an icon
- [Writing a USB function driver](../14_driver_development/usb_function_driver.md): the example driver mentioned here
- [Driver models by device class](../14_driver_development/driver_models.md): USB among the other classes
- [DOS boot](../02_boot/dos_boot.md): how a USB disk becomes a boot device
- [Resident modules](../02_boot/resident_modules.md): the priorities around −46
- [Module versions](../15_references/module_versions.md): versions of all USB modules

[^tasks]: Task list of the emulated X5000, usbsys.device 53.14.
[^boot]: Steps and priorities from `Documentation/Developer Info/USB/FunctionDriverGuide.pdf` in the SDK, `usbsys.doc/USBIfcDriverRunning` and the boot log of the emulated X5000. The timeout is known only from its message in usbsys.device 53.14. The weak binding tag was read in bootkeyboard.usbfd 52.3 and bootmouse.usbfd 53.3, its meaning in `usb/system.h`. What a boot without startup sequence leaves is our conclusion.
[^choice]: Rules from `usbfd.doc/--descriptor--`; the return values and the process from `usbfd.doc/USBFDRunFunction` and `USBFDRunInterface`; the rule for HCDs from `usbresource.doc/USBResRegisterHCDA`. The stick, the late `.fdclass` file, the restart and the registration from a program were tried on the emulated X5000, and the installed files listed there.
[^claim]: `usbsys.doc/USBClaimInterface`, `USBDeclaimInterface`, `USBFindInterfaceA`, `USBLockInterface` and `USBUnlockInterface`. The claim returns a pointer of its own, which cannot be locked or unlocked; every reference from `USBFindInterface()` "must" be unlocked after use. Not tried on a running system.
[^guide]: `FunctionDriverGuide.pdf`, also for `USBAllocRequest()` and the errors before a detach message. The alignment flag is described in `usb/system.h`, the byte order in `usbsys.doc/--overview--`.
[^hcd]: Methods from `usbhcd.doc`. Drivers, units and the refused second open from the emulated X5000, Pegasos II, Sam460ex and Classic Amiga. Addresses and interrupts from x5000-emu, `docs/x5000-peripherals.md` §8.3.
[^p5020usb]: P5020 manual, sections 16.1.1 and 16.1.2 (speeds, erratum USB A-005275), 16.3 (registers, byte order), 16.3.6 and 16.3.23 (ports, no companion, port speed), 16.10.1 (the built-in transaction translator), table 25-1 (internal interrupts 28 and 29, which are the virtual interrupts 60 and 61). The data sheet of the P5020 also calls the controllers "full-speed USB 2.0".
[^hsfault]: P5040: P5040 manual, sections 16.1.1 and 16.1.2, and table 7-2 for the revision. Statement of the chip maker and the port bit PFSC: P5020 manual, sections 16.1.2 and 16.3.23. Effect of the fault and affected revisions: [Linux patch for the erratum](https://lists.openwall.net/linux-kernel/2015/10/09/6), written at Freescale. Revision of the board: start message of the firmware on a real X5000/20, `P5020, Version: 2.0, (0x82200020)`. AmigaOS: all writes to the port register in the logs of the emulated X5000 lie between 0x1000 and 0x1101; the bit has the value 0x01000000. 1.5 MB/s: 12 Mbit/s divided by 8, before the overhead of the protocol.
[^versions]: Interface sizes measured on the emulated X5000 and compared with `interfaces/usbsys.h`; the remarks on `ehci.usbhcd` come from the disassembly. The crash was seen on the emulated X5000 and traced in the code. The minimum versions of single features stand in the comments of `usb/system.h` and in `usbfd.doc`.
[^badargs]: Error seen with usbsys.device 53.14 and 53.22, the message found among the strings of 53.14.
[^compare]: Linux: [USB host API](https://docs.kernel.org/driver-api/usb/usb.html), [EHCI driver](https://docs.kernel.org/usb/ehci.html), [Writing USB Device Drivers](https://docs.kernel.org/driver-api/usb/writing_usb_driver.html), [USB Request Block](https://docs.kernel.org/driver-api/usb/URB.html); [libusb](https://libusb.sourceforge.io/api-1.0/index.html). AmigaOS 3.x: [Poseidon](https://aminet.net/package/driver/other/PoseidonMain) is one of the third-party stacks.
