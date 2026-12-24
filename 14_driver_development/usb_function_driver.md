[← Home](../README.md) · [Driver Development](README.md)

# USB Function Driver — Descriptor File, Claiming, Transfers, Detach

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 Final Edition; the example was run with usbsys.device 53.14 on an emulated X5000 with an emulated USB stick

## Overview

A USB function driver is a module that knows how to talk to one kind of USB device: a storage stick, a scanner, a programmer for chips. The [USB stack](../09_devices/usb_stack.md) of AmigaOS 4 finds the device, starts the driver when a matching device is plugged in, and transports the data. The driver only has to know the protocol of the device. It never sees the USB controller, an interrupt, or an address on the bus. This guide shows how to write such a driver, with a complete example that was run.

A native driver fits into one C file. In outline it does five things:

1. **Describe** the devices it is meant for, in a small text file.
2. **Accept or refuse** a device that the stack offers.
3. **Claim** the device's interface and find its *endpoints*, the addresses for data.
4. **Transfer** data with I/O requests.
5. **Leave** when the device is unplugged.

The example claims the interface of a USB stick, sends the SCSI command `INQUIRY` to it by three bulk transfers, waits until the stick is unplugged and leaves cleanly. Replace the middle part with the protocol of your device.

The SDK contains a template too, `Examples/USB/FDTemplate`. Do not start from it. It dates from the time before native interfaces and brings an assembler startup file, register parameters and a 68k jump table. A driver for the current system is much simpler, but the template does not show it, and the developer guide explains only the program variant in detail.

---

## Choosing the Form

### Program or Driver?

| | Self-starting | Auto-starting |
|---|---|---|
| Form | ordinary program | library with the suffix `.usbfd` |
| Finds the device by | `USBFindInterface()` | startup message of the stack |
| Starts | when the user runs it | when the device is plugged in |
| Good for | scanners, programmers, tests | disks, input devices, adapters |

Start with the program: errors are easier to find, and the part from `USBClaimInterface()` on is the same in both. The guide of the SDK gives the same advice.[^guide]

### Interface or Function?

A driver can take a whole function or a single interface. Prefer the interface. The stack then configures the device and lets other drivers handle its other interfaces. Take the whole function only for a vendor device whose interfaces belong together.

### When Not to Write One

If the device follows the HID standard (keyboards, mice, gamepads that conform to it) or the mass storage class, the system has a driver already. If the hardware is a serial adapter or a network adapter, other programs will expect an Exec device of that class, so the function driver should offer one. [Offering an Exec Device](#offering-an-exec-device) says what is known about that and what is not.

---

## Prerequisites

- [The USB Stack](../09_devices/usb_stack.md): functions, interfaces, claiming, how a driver is chosen
- [Writing a Library](../04_executables/writing_a_library.md): the shell around the driver
- The protocol of the device. For class devices it is a public specification; for vendor devices you must have it or find it out
- A device that no important driver needs. The example takes a stick away from the mass storage driver

---

## Steps

```mermaid
sequenceDiagram
    participant H as hub.usbfd
    participant S as USB stack
    participant P as Driver process
    H->>S: new function on port
    S->>S: read descriptors, match drivers
    S->>P: OpenLibrary, USBFDRunInterface(startup message)
    P->>S: USBClaimInterface(raw, reference, port)
    P->>S: descriptors, endpoints, DoIO
    H->>S: port is empty
    S->>P: USBNM_TYPE_INTERFACEDETACH
    P->>S: ReplyMsg, USBDeclaimInterface
    P-->>S: return USBERR_NOERROR
```

### Step 1: Describe the Device

`DEVS:USB/fdclasses/kbinquiry.fdclass`:

```text
FUNCTIONDRIVER
NAME      "KB inquiry example"
VENDOR    0x46F4
PRODUCT   0x0001
CLASS     0x08
TYPE      INTERFACE
PRI       10
DRIVER    "kbinquiry.usbfd"
STACK     16384
```

The first line is mandatory, and `TYPE` decides which of the two entry points is called. The IDs are those of the stick in QEMU. The priority must be above the 5 of `massstorage.fdclass`, or the general driver wins. The driver itself goes to `DEVS:USB/fd`.[^descriptor]

Set `STACK` generously. The minimum is 4 KiB, and formatted output alone can need a good part of that.

### Step 2: Export the Interface

A function driver is a library whose `main` interface has four methods beside the standard ones:

```c sdk=interfaces/usbfd.h
struct USBFDIFace
{
	struct InterfaceData Data;

	ULONG APICALL (*Obtain)(struct USBFDIFace *Self);
	ULONG APICALL (*Release)(struct USBFDIFace *Self);
	void APICALL (*Expunge)(struct USBFDIFace *Self);
	struct Interface * APICALL (*Clone)(struct USBFDIFace *Self);
	void APICALL (*USBFDGetAttrsA)(struct USBFDIFace *Self, struct TagItem * taglist);
	void APICALL (*USBFDGetAttrs)(struct USBFDIFace *Self, ...);
	LONG APICALL (*USBFDRunFunction)(struct USBFDIFace *Self, struct USBFDStartupMsg * startmsg);
	LONG APICALL (*USBFDRunInterface)(struct USBFDIFace *Self, struct USBFDStartupMsg * startmsg);
};
```

`USBFDGetAttrsA()` answers questions of the stack. Leave the values of unknown tags as they are. Only a driver for the boot phase must support a tag here (step 7).

### Step 3: Accept or Refuse

The stack calls `USBFDRunInterface()` on a process that it has created for this device. The startup message contains an opened `usbsys.device`, the raw interface and its descriptor.

What you return is a decision about the next driver, not a success code:

| Situation | Return |
|---|---|
| `Object` is `NULL` | `USBERR_UNSUPPORTED` |
| the descriptor shows a device that you cannot drive | `USBERR_UNSUPPORTED` |
| somebody else has claimed it | `USBERR_UNSUPPORTED` |
| your device, but your initialization failed | tell the user, return `USBERR_NOERROR` |
| your device, and it has been unplugged | `USBERR_NOERROR` |

The function returns when the device is gone, not before. If it returns early, the stack may close and expunge the library while a task of yours still runs in its code. `massstorage.usbfd` does return early after it has started a task; that is allowed only with locking of your own.

For the stick of the example and the two drivers that want it, the decision runs like this:

```mermaid
flowchart TB
    A["Stick 46F4:0001<br/>is plugged in"] --> B["The stack reads the descriptors:<br/>function class 00,<br/>interface 08/06/50"]
    B --> C["Drivers whose entry matches<br/>the interface, by priority"]
    C --> D["kbinquiry.usbfd, PRI 10:<br/>new process,<br/>USBFDRunInterface()"]
    D --> Q{"What does<br/>it return?"}
    Q -->|"USBERR_NOERROR,<br/>when the stick is gone"| E["The interface was taken:<br/>no other driver is asked"]
    Q -->|"USBERR_UNSUPPORTED"| F["massstorage.usbfd, PRI 5:<br/>the next driver<br/>gets its turn"]
```

### Step 4: Claim and Look

`USBClaimInterface()` takes the raw reference, a value of your choice that comes back in notifications, and a message port. The value must not be `NULL`. In the auto-starting driver you did not lock the raw interface, so do not unlock it: each unlock pairs with a lock of your own.[^claim]

Then read the endpoints from the descriptors instead of assuming numbers. An endpoint is identified by its complete `ed_Address`, including bit 7 for the direction: 0x81 and 0x01 are two endpoints. The pointer from `USBGetEndPoint()` belongs to the interface and is not freed. It becomes invalid when you select another alternate setting.

### Step 5: Transfer

One `struct USBIOReq` from `USBAllocRequest()` can serve all transfers of a sequential driver.

- `io_EndPoint`, `io_Command`, `io_Data`, `io_Length`: always set all four. The documentation does not promise that they survive a request.
- `io_TimeOut` in microseconds protects against a silent device. The field exists since stack 53.6.
- `io_Actual` can be less than `io_Length`: a short packet ends a transfer. That is no error.
- Multi-byte fields are little-endian.
- Allocate buffers with `MEMF_SHARED` and cache line alignment. The controller reads them by DMA.

After `USBERR_STALL` (−32) an endpoint refuses further work until it is cleared with `USBEPDestall()`. A stall is a normal answer of many devices to a command they do not know.

What to do with the result of a transfer:

```mermaid
flowchart TB
    T["DoIO() returns"] --> Q{"Error?"}
    Q -->|"USBERR_NOERROR"| A{"io_Actual less<br/>than io_Length?"}
    A -->|"no"| OK["Complete"]
    A -->|"yes"| SH["A short packet ended<br/>the transfer: no error"]
    Q -->|"USBERR_STALL, -32"| ST["USBEPDestall(), then go on:<br/>the device did not know<br/>the command"]
    Q -->|"USBERR_TIMEOUT, -35"| TO["No answer: wrong endpoint<br/>direction, wrong byte order,<br/>or the device was pulled out"]
    Q -->|"USBERR_BUFFEROVERFLOW, -36"| BO["The device sent more: the rest<br/>is lost. Ask for a multiple of<br/>the maximum packet size"]
    TO --> N["A detach notification<br/>may follow"]
```

#### A Control Request

Most vendor devices want a command on the control endpoint before any data flows. Endpoint 0, the default control pipe, belongs to every interface, so `USBGetEndPoint()` with the number 0 finds it from the claimed interface. A control transfer begins with a setup packet of eight bytes, `struct USBBusSetupData` in `usb/usb.h`:

| Field | Size | Content |
|---|---|---|
| `sd_RequestType` | 8 bits | direction, type and recipient: one `USBSDT_DIR_`, one `USBSDT_TYP_` and one `USBSDT_REC_` value |
| `sd_Request` | 8 bits | the command; for a vendor request the device's documentation defines it |
| `sd_Value`, `sd_Index` | 16 bits each | arguments of the command |
| `sd_Length` | 16 bits | bytes in the data stage that follows |

The three 16-bit fields are little-endian on the bus. `USBEPControlXfer()` builds the packet, swaps these fields, sends the request and waits for it; it also clears a stall on the endpoint by itself. The data stage is not converted: its bytes are yours. If you fill the structure yourself instead and pass it in `io_SetupData` with `io_SetupLength`, swap the three fields with `LE_WORD()`.[^control]

#### An Interrupt Endpoint

An interrupt endpoint delivers small reports such as key states or a link status. The controller polls it at the interval of the endpoint, and a read returns when the device has something to say. So a driver cannot use `DoIO()` for it: it would never see the detach. It sends the read with `SendIO()` and waits for two signals, the reply of the request and the notification port. Ask for one report at a time, at most the maximum packet size of the endpoint.

Both patterns as functions that a driver calls after `USBClaimInterface()`. They compile; they were not run:

```c
#include <exec/exec.h>
#include <interfaces/exec.h>
#include <interfaces/usbsys.h>
#include <usb/system.h>
#include <usb/usb.h>

/* A vendor request that reads a 16-bit value from the device.
   usbReq: the request from USBAllocRequest().  buf: MEMF_SHARED, 2 bytes or more. */
int32 read_vendor_word(struct USBSysIFace *IUSBSys, struct IORequest *usbReq,
                       struct UsbInterface *ifc, uint8 request, uint16 value,
                       uint8 *buf, uint16 *result)
{
    struct UsbEndPoint *ep0 = IUSBSys->USBGetEndPoint(NULL, ifc, 0);
    int32 got = 0, err;

    if (ep0 == NULL)
        return USBERR_NOENDPOINT;
    err = IUSBSys->USBEPControlXfer(usbReq, ep0,
        request,                                   /* sd_Request */
        USBSDT_DIR_DEVTOHOST | USBSDT_TYP_VENDOR | USBSDT_REC_DEVICE,
        value,                                     /* sd_Value, in host byte order */
        0,                                         /* sd_Index */
        buf, 2,                                    /* data stage, sd_Length */
        USBA_DataLength, (uint32)&got,
        TAG_DONE);
    if (err == USBERR_NOERROR && got != 2)
        err = USBERR_BADLENGTH;
    if (err == USBERR_NOERROR)
        *result = (uint16)(buf[0] | (buf[1] << 8));    /* the device sent it little-endian */
    return err;
}

/* Read reports from an interrupt IN endpoint until the device is pulled out.
   io: from USBAllocRequest().  buf: MEMF_SHARED, size = maximum packet size. */
void report_loop(struct ExecIFace *IExec, struct USBIOReq *io, struct UsbEndPoint *in,
                 struct MsgPort *notify, uint8 *buf, uint32 size,
                 void (*handle)(const uint8 *report, uint32 length))
{
    uint32 ioMask     = 1UL << io->io_Message.mn_ReplyPort->mp_SigBit;
    uint32 notifyMask = 1UL << notify->mp_SigBit;
    BOOL attached = TRUE;

    while (attached)
    {
        BOOL pending = TRUE;

        io->io_Command     = CMD_READ;
        io->io_EndPoint    = in;
        io->io_Data        = buf;
        io->io_Length      = size;
        io->io_SetupData   = NULL;                 /* no setup stage on this endpoint */
        io->io_SetupLength = 0;
        io->io_TimeOut     = 0;
        IExec->SendIO((struct IORequest *)io);

        while (pending)
        {
            uint32 sigs = IExec->Wait(ioMask | notifyMask);
            struct USBNotifyMsg *msg;

            if (sigs & notifyMask)
                while ((msg = (struct USBNotifyMsg *)IExec->GetMsg(notify)) != NULL)
                {
                    if (msg->Type == USBNM_TYPE_INTERFACEDETACH)
                        attached = FALSE;
                    IExec->ReplyMsg(&msg->Msg);
                }
            if (!attached)
                IExec->AbortIO((struct IORequest *)io);   /* harmless if it just ended */
            if (!attached || IExec->CheckIO((struct IORequest *)io) != NULL)
            {
                IExec->WaitIO((struct IORequest *)io);    /* takes the reply off the port */
                pending = FALSE;
            }
        }

        if (!attached)
            break;
        if (io->io_Error == USBERR_NOERROR)
            handle(buf, io->io_Actual);
        else if (io->io_Error != USBERR_TIMEOUT)
            break;                                 /* stall, bus error: give up or destall */
    }
}
```

The loop sets `io_TimeOut` to 0. The header says only that the field counts microseconds; whether 0 means "no limit" is not documented and was not tested here, so the loop treats `USBERR_TIMEOUT` as "no news" and asks again. The reply port of the request is the one the stack created for the driver's process, so its signal arrives in the process that runs this loop.[^interrupt]

### Step 6: Leave When the Device Leaves

The stack sends a `struct USBNotifyMsg` to your port. Reply it, end all requests, declaim, return. In a driver with a request in progress, wait for both signals, and use `SendIO()` instead of `DoIO()`:

```c fragment
uint32 got = IExec->Wait(ioMask | notifyMask);
if (got & notifyMask)
{
    IExec->AbortIO((struct IORequest *)io);
    IExec->WaitIO((struct IORequest *)io);
    /* reply the notification, then leave */
}
```

### Step 7: Drivers for the Boot

A driver that must work in the boot menu needs three changes. They come from the guide of the SDK; we have not built this variant.[^guide]

1. Put it into the Kickstart with resident priority −46 or −47, and register it in its init function with `USBResRegisterFD()` instead of a descriptor file.
2. Do not use dos.library. The driver runs on a task and not on a process.
3. Answer `USBA_FD_SignalsRunning` with `TRUE` in `USBFDGetAttrsA()` and call `USBIfcDriverRunning()` when the device is ready. The boot waits for it.

### Step 8: Install and Test

```sh
ppc-amigaos-gcc -mcrt=newlib -std=gnu99 -O2 -Wall -Wextra -nostartfiles \
    -o kbinquiry.usbfd kbinquiry.c
```

Copy the driver to `DEVS:USB/fd` and the descriptor file to `DEVS:USB/fdclasses`. **Put nothing else into the second drawer, no icons either.** The stack reads every file there, and in `usbsys.device` 53.31 of FE Update 3 a line of 2051 characters or more overwrites foreign memory; a third-party icon there crashed the stack at each start, see [U1](../13_diagnostics/known_defects.md#u1-long-lines-in-usb-driver-descriptions).[^install]

The stack reads descriptor files only when it starts. After copying, use `USBCtrl RESTART` and confirm the requester, or reboot. All USB devices disappear for a moment, including the mouse and keyboard.

For a test without a restart, register the driver from a small program. The entry works at once for the next device that is plugged in:

```c
#include <exec/exec.h>
#include <proto/exec.h>
#include <proto/usbresource.h>
#include <usb/system.h>
#include <stdio.h>

struct USBResourceIFace *IUSBResource;

int main(void)
{
    struct Library *base = IExec->OpenLibrary("usbresource.library", 53);
    LONG err = 0;
    APTR key = NULL;

    if (base == NULL)
        return 20;
    IUSBResource = (struct USBResourceIFace *)IExec->GetInterface(base, "main", 1, NULL);
    if (IUSBResource != NULL)
    {
        key = IUSBResource->USBResRegisterFD(
            USBA_FD_Name,            "kbinquiry.usbfd",
            USBA_FD_Title,           "KB inquiry example",
            USBA_FD_InterfaceDriver, TRUE,
            USBA_Class,              0x08,
            USBA_VendorID,           0x46F4,
            USBA_ProductID,          0x0001,
            USBA_Priority,           10,
            USBA_StackSize,          16384,
            USBA_ErrorCode,          &err,
            TAG_DONE);
        printf("registration key %p, error %ld\n", key, err);
        IExec->DropInterface((struct Interface *)IUSBResource);
    }
    IExec->CloseLibrary(base);
    return key ? 0 : 20;
}
```

Keep the returned key and pass it to `USBResUnregisterFD()` when the entry is no longer wanted.

---

## Complete Example: Ask a Stick for Its Name

```c
#include <exec/exec.h>
#include <exec/exectags.h>
#include <exec/interfaces.h>
#include <exec/resident.h>
#include <dos/dos.h>
#include <interfaces/dos.h>
#include <interfaces/exec.h>
#include <interfaces/usbfd.h>
#include <interfaces/usbsys.h>
#include <usb/system.h>
#include <usb/usb.h>

#define LIBNAME  "kbinquiry.usbfd"
#define VERSION  1
#define REVISION 0
#define VSTRING  LIBNAME " 1.0 (22.12.2026)"

struct DriverBase
{
    struct Library    lib;           /* must be first */
    BPTR              segList;
    struct ExecIFace *IExec;
};

/* Everything one attached interface needs. Lives on the process stack. */
struct Session
{
    struct ExecIFace   *IExec;
    struct DOSIFace    *IDOS;
    struct USBSysIFace *IUSBSys;
    struct USBIOReq    *io;
    struct UsbEndPoint *in, *out;
    BPTR                log;
};

int32 _start(STRPTR args UNUSED, int32 len UNUSED, struct ExecBase *sysBase UNUSED)
{
    return RETURN_FAIL;
}

/* ---- talking to the target ---- */

/* One bulk transfer. Returns the error of the request. */
static int32 bulk(struct Session *s, uint16 cmd, APTR data, uint32 length)
{
    struct ExecIFace *IExec = s->IExec;

    s->io->io_Command  = cmd;
    s->io->io_EndPoint = (cmd == CMD_READ) ? s->in : s->out;
    s->io->io_Data     = data;
    s->io->io_Length   = length;
    s->io->io_TimeOut  = 2000000;            /* 2 s, field exists since 53.6 */
    return IExec->DoIO((struct IORequest *)s->io);
}

/* SCSI INQUIRY through the bulk-only transport of USB mass storage. */
static void inquiry(struct Session *s)
{
    struct ExecIFace *IExec = s->IExec;
    struct DOSIFace *IDOS = s->IDOS;
    uint8 *buf = IExec->AllocVecTags(128, AVT_Type, MEMF_SHARED,
        AVT_Alignment, 64, AVT_ClearWithValue, 0, TAG_DONE);
    int32 err;

    if (buf == NULL)
        return;
    buf[0] = 'U'; buf[1] = 'S'; buf[2] = 'B'; buf[3] = 'C';  /* signature */
    buf[4] = 1;                              /* tag */
    buf[8] = 36;                             /* data length, little-endian */
    buf[12] = 0x80;                          /* data goes to the host */
    buf[14] = 6;                             /* length of the command */
    buf[15] = 0x12;                          /* INQUIRY */
    buf[19] = 36;

    err = bulk(s, CMD_WRITE, buf, 31);
    if (err == USBERR_NOERROR)
        err = bulk(s, CMD_READ, buf + 64, 36);
    if (err == USBERR_NOERROR)
    {
        buf[64 + 32] = 0;
        IDOS->FPrintf(s->log, "inquiry: %lu bytes, \"%s\"\n",
                      s->io->io_Actual, buf + 64 + 8);
        err = bulk(s, CMD_READ, buf, 13);    /* status of the command */
        IDOS->FPrintf(s->log, "status: %ld\n", (int32)buf[12]);
    }
    if (err != USBERR_NOERROR)
        IDOS->FPrintf(s->log, "transfer error %ld\n", err);
    IExec->FreeVec(buf);
}

/* Find the two bulk endpoints in the descriptors of the interface. */
static BOOL find_endpoints(struct Session *s, struct UsbInterface *ifc)
{
    struct USBSysIFace *IUSBSys = s->IUSBSys;
    struct USBBusDscHead *list, *d;

    list = IUSBSys->USBIntGetAltSetting((struct IORequest *)s->io, ifc, TAG_DONE);
    for (d = list; d != NULL; d = IUSBSys->USBNextDescriptor(d))
    {
        struct USBBusEPDsc *e = (struct USBBusEPDsc *)d;
        if (d->dh_Type != USBDESC_ENDPOINT || (e->ed_Attributes & 3) != 2)
            continue;
        if (e->ed_Address & 0x80)
            s->in = IUSBSys->USBGetEndPoint(NULL, ifc, e->ed_Address);
        else
            s->out = IUSBSys->USBGetEndPoint(NULL, ifc, e->ed_Address);
    }
    IUSBSys->USBFreeDescriptors(list);
    return s->in != NULL && s->out != NULL;
}

/* ---- the driver, running in a process of its own ---- */

static void drive(struct Session *s, struct USBFDStartupMsg *start,
                  struct UsbInterface *ifc, struct MsgPort *notify)
{
    struct ExecIFace *IExec = s->IExec;
    BOOL attached = TRUE;

    s->io = s->IUSBSys->USBAllocRequest(start->USBReq, TAG_DONE);
    if (s->io != NULL && find_endpoints(s, ifc))
        inquiry(s);
    s->IDOS->FPrintf(s->log, "waiting for detach\n");
    s->IDOS->FFlush(s->log);

    while (attached)
    {
        struct USBNotifyMsg *msg;
        IExec->WaitPort(notify);
        while ((msg = (struct USBNotifyMsg *)IExec->GetMsg(notify)) != NULL)
        {
            if (msg->Type == USBNM_TYPE_INTERFACEDETACH)
                attached = FALSE;
            IExec->ReplyMsg(&msg->Msg);
        }
    }
    s->IDOS->FPrintf(s->log, "detached\n");
    if (s->io != NULL)
        s->IUSBSys->USBFreeRequest(s->io);
}

static LONG fd_RunInterface(struct USBFDIFace *Self, struct USBFDStartupMsg *start)
{
    struct ExecIFace *IExec = ((struct DriverBase *)Self->Data.LibBase)->IExec;
    struct UsbRawInterface *raw = start->Object;
    struct Session s = { 0 };
    LONG result = USBERR_UNSUPPORTED;        /* "try the next driver" */
    struct Library *dosBase;
    struct MsgPort *notify;

    if (raw == NULL)
        return USBERR_UNSUPPORTED;

    s.IExec = IExec;
    dosBase = IExec->OpenLibrary("dos.library", 52);
    s.IDOS = (struct DOSIFace *)IExec->GetInterface(dosBase, "main", 1, NULL);
    s.IUSBSys = (struct USBSysIFace *)IExec->GetInterface(
        (struct Library *)start->USBReq->io_Device, "main", 1, NULL);
    notify = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);

    if (s.IDOS != NULL && s.IUSBSys != NULL && notify != NULL)
    {
        s.log = s.IDOS->Open("RAM:kbinquiry.log", MODE_NEWFILE);
        if (s.log != ZERO)
        {
            struct UsbInterface *ifc = s.IUSBSys->USBClaimInterface(raw, raw, notify);
            if (ifc != NULL)
            {
                s.IDOS->FPrintf(s.log, "claimed\n");
                result = USBERR_NOERROR;     /* from here on it is ours */
                drive(&s, start, ifc, notify);
                s.IUSBSys->USBDeclaimInterface(ifc);
            }
            s.IDOS->Close(s.log);
        }
    }

    IExec->FreeSysObject(ASOT_PORT, notify);
    IExec->DropInterface((struct Interface *)s.IUSBSys);
    IExec->DropInterface((struct Interface *)s.IDOS);
    IExec->CloseLibrary(dosBase);
    return result;
}

static LONG fd_RunFunction(struct USBFDIFace *Self UNUSED,
                           struct USBFDStartupMsg *start UNUSED)
{
    return USBERR_UNSUPPORTED;
}

static void fd_GetAttrsA(struct USBFDIFace *Self UNUSED, struct TagItem *tags UNUSED)
{
    /* No tag supported: this driver does not signal that it is running. */
}

static void VARARGS68K fd_GetAttrs(struct USBFDIFace *Self UNUSED, ...)
{
}

/* ---- library shell ---- */

static uint32 iface_Obtain(struct Interface *Self)
{
    return ++Self->Data.RefCount;
}

static uint32 iface_Release(struct Interface *Self)
{
    return --Self->Data.RefCount;
}

static struct Library *lib_Open(struct LibraryManagerInterface *Self, uint32 version UNUSED)
{
    struct Library *lib = Self->Data.LibBase;
    struct ExecIFace *IExec = ((struct DriverBase *)lib)->IExec;

    IExec->Forbid();        /* two devices: two processes may be here */
    lib->lib_OpenCnt++;
    lib->lib_Flags &= ~LIBF_DELEXP;
    IExec->Permit();
    return lib;
}

static APTR lib_Expunge(struct LibraryManagerInterface *Self)
{
    struct DriverBase *base = (struct DriverBase *)Self->Data.LibBase;
    struct ExecIFace *IExec = base->IExec;
    APTR seglist = (APTR)base->segList;

    if (base->lib.lib_OpenCnt > 0)
    {
        base->lib.lib_Flags |= LIBF_DELEXP;
        return NULL;
    }
    IExec->Remove(&base->lib.lib_Node);
    IExec->DeleteLibrary(&base->lib);
    return seglist;
}

static APTR lib_Close(struct LibraryManagerInterface *Self)
{
    struct Library *lib = Self->Data.LibBase;
    struct ExecIFace *IExec = ((struct DriverBase *)lib)->IExec;
    APTR seglist = NULL;

    IExec->Forbid();        /* nobody may open between the test and the expunge */
    if (--lib->lib_OpenCnt == 0 && (lib->lib_Flags & LIBF_DELEXP))
        seglist = lib_Expunge(Self);
    IExec->Permit();
    return seglist;
}

static struct Library *lib_Init(struct Library *lib, APTR seglist, struct Interface *exec)
{
    struct DriverBase *base = (struct DriverBase *)lib;

    lib->lib_Node.ln_Type = NT_LIBRARY;
    lib->lib_Node.ln_Name = (STRPTR)LIBNAME;
    lib->lib_Flags        = LIBF_SUMUSED | LIBF_CHANGED;
    lib->lib_Version      = VERSION;
    lib->lib_Revision     = REVISION;
    lib->lib_IdString     = (APTR)VSTRING;
    base->segList = (BPTR)seglist;
    base->IExec   = (struct ExecIFace *)exec;
    return lib;
}

static const APTR manager_vectors[] =
{
    iface_Obtain, iface_Release, NULL, NULL,
    lib_Open, lib_Close, lib_Expunge, NULL,
    (APTR)-1
};

static const struct TagItem manager_tags[] =
{
    { MIT_Name,        (uint32)"__library" },
    { MIT_VectorTable, (uint32)manager_vectors },
    { MIT_Version,     1 },
    { TAG_DONE,        0 }
};

static const APTR main_vectors[] =
{
    iface_Obtain, iface_Release, NULL, NULL,
    fd_GetAttrsA, fd_GetAttrs, fd_RunFunction, fd_RunInterface,
    (APTR)-1
};

static const struct TagItem main_tags[] =
{
    { MIT_Name,        (uint32)"main" },
    { MIT_VectorTable, (uint32)main_vectors },
    { MIT_Version,     1 },
    { TAG_DONE,        0 }
};

static const struct TagItem *const interfaces[] = { manager_tags, main_tags, NULL };

static const struct TagItem lib_tags[] =
{
    { CLT_DataSize,      sizeof(struct DriverBase) },
    { CLT_InitFunc,      (uint32)lib_Init },
    { CLT_Interfaces,    (uint32)interfaces },
    { CLT_NoLegacyIFace, TRUE },
    { TAG_DONE,          0 }
};

static const struct Resident lib_res USED =
{
    RTC_MATCHWORD,
    (struct Resident *)&lib_res,
    (APTR)(&lib_res + 1),
    RTF_NATIVE | RTF_AUTOINIT,
    VERSION,
    NT_LIBRARY,
    0,
    LIBNAME,
    "\0$VER: " VSTRING "\r\n" + 7,
    (APTR)lib_tags
};
```

The log file after the stick was plugged in and pulled out again:[^run]

```text
claimed
inquiry: 36 bytes, "QEMU    QEMU HARDDISK   "
status: 0
waiting for detach
detached
```

Behind the second and third line of the log are three transfers. The picture shows what travels in each:

<img src="assets/inquiry_three_transfers.svg" width="980" alt="First transfer: 31 bytes to the OUT endpoint with the signature USBC, the tag 1, the length 36 with its low byte first, the flag 0x80, the command length 6 and a command block that begins with 0x12; second transfer: 36 bytes from the IN endpoint with the name of the stick; third transfer: 13 bytes from the IN endpoint, the last one is the status 0">

*The two longwords after the signature are little-endian: the example sets byte 4 and byte 8, the first byte of each. On a big-endian CPU a plain store of a `uint32` would put the value into the last byte.*[^bytes]

While the stick is plugged in, the stack names `kbinquiry.usbfd` as the owner of the interface, and the library has an open count of 1. When the stick is removed the count goes back to 0.

---

## Offering an Exec Device

A USB serial or network adapter is useful only if programs find an Exec device of the class they know: a serial device, or a SANA-II device for the network stack. The SDK has no guide for this combination and we have not built one. What the system's own driver for USB disks does can be seen from outside:[^usbdisk]

| Observation on `massstorage.usbfd` 53.83 | What it tells |
|---|---|
| The resident list has one tag, `massstorage.usbfd`, and none named `usbdisk.device` | one module; the device is not a second resident |
| `usbdisk.device` 53.83 appeared in the device list when a stick was plugged in | the function driver creates the device in memory when it first needs it |
| A `MassStorage Device Task` holds the claim; the open count of the library is 0 | the claim and the transfers belong to a task per device, not to the stack's call of the driver |
| After unplugging, the unit stays and reports "no medium"; the next stick gets a new unit number | a unit outlives its hardware as long as somebody has it open |

How that driver creates the device, whether it ever removes it, and what a request receives that is in flight at the moment of the detach, we have not examined.

From this and from the [device skeleton](exec_device_skeleton.md) follows a design that we recommend but have **not built or tested**:

1. **One file.** The `.usbfd` library contains the device's functions too. On the first attach it builds the device with `IExec->CreateLibrary()` from tags with a `__device` interface, as in the skeleton, and adds it with `IExec->AddDevice()`.
2. **One unit for each attached interface, and the driver process is its unit task.** `BeginIO()` only queues the request to the unit's port. The process that runs `USBFDRunInterface()` owns the USB requests and waits for three signals: the unit's port, the USB replies and the notification port.
3. **At detach** the process ends its USB requests, fails every queued request with the error the class defines for vanished hardware, marks the unit as empty, declaims the interface and returns. The unit structure stays while its open count is above 0, because callers still hold a pointer to it in `io_Unit`. `BeginIO()` on an empty unit fails at once.
4. **Unloading.** The device's code is the library's code. Refuse to expunge the library as long as the device exists, and remove the device only when no unit is open.
5. **Plugging in again.** A network or serial adapter should get its old unit back, so that the programs that have it open go on. For disks the rule is the opposite, a new unit number for each medium; see [Block Device Driver](block_device_driver.md).

---

## Best Practices

1. Develop the protocol part as an ordinary program, then move it into the driver.
2. Match vendor and product, unless you really support a whole class.
3. Prefer an interface driver to a function driver.
4. Return `USBERR_UNSUPPORTED` for everything that is not yours, so that the next driver gets its turn.
5. Read endpoints from the descriptors; do not assume numbers.
6. Set all four fields of a request, and a time limit, before each transfer.
7. Keep all data of a device on the stack or in a structure of its own, never in globals.
8. Reply every notification, end the I/O, declaim, and only then return.

---

## Troubleshooting

### The Driver Is Never Started

- The stack was not restarted after the descriptor file was copied.
- `FUNCTIONDRIVER` is not on the first line.
- Another driver with a higher priority accepted the device. The program in [The USB Stack](../09_devices/usb_stack.md) shows the owner of each interface.
- The class is checked against the *interface*, not the function. Most functions have class 0 and say what they are in the interface descriptor. The stick reports class 00 for the function and 08/06/50 for the interface.

### The Driver Starts and a General Driver Takes the Device

The return value was `USBERR_UNSUPPORTED`. The usual reason is a failed `USBClaimInterface()` or a missing library.

### `DoIO()` Returns `USBERR_TIMEOUT` (−35)

The device did not answer. Check the direction of the endpoint and the byte order of the length in the command. If the device has been pulled out, this error can come before the notification.

### `USBERR_BUFFEROVERFLOW` (−36)

The device sent more than `io_Length`. The buffer is full and the rest is lost. Ask for a multiple of the maximum packet size.

### The Old Version Keeps Running After an Update

The library is still in memory. An open count of 0 does not mean that it has been unloaded; the example stays in the library list after the device is gone. Flush unused libraries or reboot.

---

## Pitfalls

### 1. Closing What the Stack Has Opened

`startmsg->USBReq` and its reply port belong to the stack, and the header forbids you to close the one or delete the other. Get your own interface pointer from `io_Device`, and drop only that.

### 2. The Unanswered Notification

```c fragment
/* Wrong: leaves without a reply */
if (IExec->GetMsg(notifyPort) != NULL)
    return USBERR_NOERROR;

/* Right */
while ((msg = IExec->GetMsg(notifyPort)) != NULL) {
    if (((struct USBNotifyMsg *)msg)->Type == USBNM_TYPE_INTERFACEDETACH)
        detached = TRUE;
    IExec->ReplyMsg(msg);
}
```

The message is more than a signal to leave. It belongs to the stack, which tracks the replies. Call `ReplyMsg()` for every message on the port, also for types that you do not know.[^install]

### 3. The Configuration Changed Behind the Stack

Do not send `SET_CONFIGURATION` or `SET_INTERFACE` as control transfers. The stack has to rebuild its endpoints and forbids these two commands. Use `USBFktSetConfiguration()` and `USBIntSetAltSetting()`.

### 4. The Global Endpoint

```c fragment
static struct UsbEndPoint *in;      /* wrong: shared by all devices */

struct Session {                    /* right: one per device, on the stack */
    struct UsbEndPoint *in, *out;
    /* ... */
};
```

A global variable works until somebody plugs in a second stick. The library exists once, and two sticks run two processes in the same code.

### 5. Matching Too Much

`CLASS 0xFF` means "vendor specific". Without `VENDOR`, your driver is started for every such device. Give vendor and product.

---

## Compared With Other Systems

| Step | AmigaOS 4 | Linux kernel | `libusb` in a program |
|---|---|---|---|
| Matching | descriptor file or `USBResRegisterFD()` | ID table in the module | the program searches |
| Entry | `USBFDRunInterface()`, runs until the device is gone | `probe()`, returns quickly | – |
| Leaving | message on a port | `disconnect()` callback | error or hotplug callback |
| Transfer | `DoIO()` or `SendIO()` | URB with a callback | `libusb_bulk_transfer()` |
| Where the code runs | process of its own | kernel | the program |

The difference that matters most is the second row. `probe()` returns quickly in Linux and the work goes on elsewhere. Here the entry point *is* the driver, and it returns when the device is gone.[^compare]

AmigaOS 3.x had no USB in the system, so there is no older system API to port from.

---

## FAQ

**Do I need to know the USB controller?** No. The same driver works on every controller that the stack supports.

**Can my driver replace a system driver?** Yes, for a certain device: give vendor and product and a higher priority. The example does this with a stick.

**Can I test without the hardware?** The example ran with an emulated stick. For a vendor device you need the device itself.

---

## References

- SDK 54.25: `interfaces/usbfd.h`, `interfaces/usbsys.h`, `usb/system.h`, `usb/usb.h`; `usbfd.doc`, `usbsys.doc`, `usbresource.doc`; `Documentation/Developer Info/USB/FunctionDriverGuide.pdf`; `Examples/USB/FDTemplate`
- [USB Mass Storage Class, Bulk-Only Transport 1.0](https://www.usb.org/document-library/mass-storage-bulk-only-10): layout of the command and status blocks

## See Also

- [The USB stack](../09_devices/usb_stack.md): what happens around the driver
- [Driver models by device class](driver_models.md): USB function drivers among the other models
- [Writing a library](../04_executables/writing_a_library.md): resident tag, manager interface, expunge
- [Exec device skeleton](exec_device_skeleton.md): when the driver should offer a device of its own

[^guide]: `Documentation/Developer Info/USB/FunctionDriverGuide.pdf` in the SDK, also for the two forbidden control transfers.
[^descriptor]: `usbfd.doc/--descriptor--`; the meaning of the return values in step 3 is in `usbfd.doc/USBFDRunInterface`.
[^control]: `usb/usb.h` for the structure, the constants and `LE_WORD()`; `usbsys.doc/USBEPControlXferA` for the mapping of the arguments, the byte order and the stall; `usbsys.doc/USBGetEndPoint` for endpoint 0. The example was compiled and not run; the complete driver below uses bulk transfers only.
[^interrupt]: `usbsys.doc/CMD_READ` for interrupt endpoints and the size of a read; `io_TimeOut` and `struct USBFDStartupMsg` (the reply port) in `usb/system.h`. The complete driver below used the request from `USBAllocRequest()` with `DoIO()` in the driver's process on the emulated X5000.
[^usbdisk]: Emulated X5000, FE Update 1: the resident list, and the device, the task and the open count with a stick attached as described in [The USB Stack](../09_devices/usb_stack.md); the unit numbers are from [Disks and Partitions](../09_devices/disks_and_partitions.md#unplugging-and-plugging-again). `AddDevice()` and `CreateLibrary()` are in `exec.doc`. The design below is our conclusion.
[^claim]: `usbsys.doc/USBClaimInterface` and `usbsys.doc/USBUnlockInterface`. The example does not unlock the raw interface, and it works.
[^install]: The long line was found in the disassembly of usbsys.device 53.31 and the crash seen on the emulated X5000. The stack restart and the registration in memory were tried there with 53.14. That the stack tracks replies is shown by a stage named "Handling FD notify replies" in 53.14; the ban on closing its request is in `usb/system.h`.
[^run]: Emulated X5000 with an emulated stick (46F4:0001). Registration in memory and by descriptor file gave the same result.
[^bytes]: Bytes as the example sets them, answer as logged on the emulated X5000. The names of the fields are those of the Bulk-Only Transport specification in the References.
[^compare]: Linux: [Writing USB Device Drivers](https://docs.kernel.org/driver-api/usb/writing_usb_driver.html) and [USB Request Block](https://docs.kernel.org/driver-api/usb/URB.html). `libusb`: [device handling](https://libusb.sourceforge.io/api-1.0/group__libusb__dev.html), [synchronous transfers](https://libusb.sourceforge.io/api-1.0/group__libusb__syncio.html) with their error codes, [hotplug callbacks](https://libusb.sourceforge.io/api-1.0/libusb_hotplug.html).
