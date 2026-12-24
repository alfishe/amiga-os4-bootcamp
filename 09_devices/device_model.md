[← Home](../README.md) · [Devices](README.md)

# The Device Model — IORequests, Quick I/O, New Style Devices

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; checked in most detail with exec 53.89

## Overview

A *device* in AmigaOS is a module that performs commands for programs: read these sectors, wake me in two seconds, play this buffer. Most of them drive hardware, such as `p5020sata.device` for the disks of an X5000; some, like `clipboard.device`, only offer a service. All of them are used in the same way, which is the subject of this page. If you have learned to talk to one device, you know how to talk to all of them.

You do not call a function per command. You fill a structure, the **I/O request** (`struct IORequest`), with a command number, a buffer and a length, and hand it to the device. The request is a message of exec, the kernel. When the device has finished, it sends the message back to a *reply port* of your program. So the program can wait for the answer, or do something else in the meantime and have several requests running at once.

A request is a message that changes owner. From the moment you send it until the reply, the request and its buffer belong to the device, and you can only *ask* to have them back early. Most rules about devices follow from this. Send four disk reads to `p5020sata.device`, for example, and abort the last one while it still waits behind the other three. `AbortIO()` returns at once, but the read is performed anyway, and the buffer is written. A program that freed the buffer after `AbortIO()` has just let the disk controller write into memory that belongs to somebody else.[^abort]

AmigaOS 4 kept this contract from 3.x, and even the layout of `struct IORequest`. What changed is the way in: a native device has an interface named `__device` instead of the negative jump table, and may offer a second interface with ordinary functions. The rules for buffers are new as well, because a 3.x program never had to think about 64-byte cache lines.

You should know what messages, ports and signals are ([Messages and Signals](../03_exec/messages_and_signals.md)). This is the caller's side. To build a device, see [Exec Device Skeleton](../14_driver_development/exec_device_skeleton.md); which classes of hardware are devices at all is the subject of [Driver Models](../14_driver_development/driver_models.md).

---

## Basic Use

Every use of a device has the same seven steps. This excerpt reads one sector:

```c fragment
/* 1. a port for the reply, 2. a request that names it */
struct MsgPort *port = IExec->AllocSysObject(ASOT_PORT, NULL);
struct IOStdReq *io = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
    ASOIOR_Size, sizeof(struct IOStdReq), ASOIOR_ReplyPort, port, TAG_END);

/* 3. open unit 0: this binds the request to the driver */
if (IExec->OpenDevice("p5020sata.device", 0, (struct IORequest *)io, 0) == 0) {
    io->io_Command = CMD_READ;              /* 4. fill in the command */
    io->io_Data    = buffer;                /*    MEMF_SHARED memory */
    io->io_Length  = 512;
    io->io_Offset  = 0;
    IExec->DoIO((struct IORequest *)io);    /* 5. run it and wait */
    if (io->io_Error == 0)                  /* 6. look at the result */
        use(buffer, io->io_Actual);
    IExec->CloseDevice((struct IORequest *)io);   /* 7. close, then free */
}
IExec->FreeSysObject(ASOT_IOREQUEST, io);
IExec->FreeSysObject(ASOT_PORT, port);
```

The tests for NULL are left out here. The [complete example](#complete-example-read-a-disk-with-a-time-limit) has them, and it also shows how to find out what a device can do before you send it a command.

---

## The Structure `IORequest`

```c sdk=exec/io.h
struct IOStdReq
{
    struct Message  io_Message;
    struct Device * io_Device;  /* device node pointer  */
    struct Unit *   io_Unit;    /* unit (driver private)*/
    uint16          io_Command; /* device command */
    uint8           io_Flags;
    int8            io_Error;   /* error or warning num */
    uint32          io_Actual;  /* actual number of bytes transferred */
    uint32          io_Length;  /* requested number bytes transferred*/
    APTR            io_Data;    /* points to data area */
    uint32          io_Offset;  /* offset for block structured devices */
};
```

`struct IORequest` ends after `io_Error`. Every class of device puts its own larger structure behind this head: `struct TimeRequest`, `struct AHIRequest`, or the `struct IOStdReq` above. The device cannot see which one it was given, except through `io_Message.mn_Length`. `AllocSysObject()` fills that field; if you build a request by hand, you have to.[^request]

| Field | Written by | Meaning |
|---|---|---|
| `mn_ReplyPort` | caller | Where the finished request goes |
| `mn_Node.ln_Type` | exec, device | `NT_MESSAGE` while active, `NT_REPLYMSG` when finished |
| `io_Device`, `io_Unit` | `Open()` of the device | The binding. `io_Unit` is private to the driver |
| `io_Command` | caller | 0–8 have a common meaning, 9 and up belong to the class |
| `io_Flags` | both | Bit 0 is `IOF_QUICK`, the rest belongs to the device |
| `io_Error` | device | 0, or a negative code of exec, or a positive code of the class |
| `io_Actual` | device | Bytes transferred. For some commands a result, for 64-bit commands an *input* |

The same structure byte by byte, with the four fields that `struct IOStdReq` adds:

<img src="assets/iorequest_layout.svg" width="980" alt="The 48 bytes of struct IOStdReq in two rows: the message head from byte 0 to 19 with list pointers, type, reply port and length; io_Device, io_Unit, io_Command, io_Flags and io_Error up to byte 31; then io_Actual, io_Length, io_Data and io_Offset. Each field is marked as written by the caller, the device, the Open() of the device, exec or both sides.">

*Read the marks as ownership: what the caller fills in before sending, and what it may read only after the reply. The bracket under the second row is the 64-bit offset of the disk commands in [Block Storage](block_storage.md#disk-commands-and-which-driver-knows-them).*[^layout]

There is no file descriptor and no kernel object behind a request. The pair `io_Device` and `io_Unit` is the whole "open" state, so opening once is enough: copy the opened request with `ASOIOR_Duplicate`, and each copy can be in flight at the same time.

---

## Life of a Request: From `BeginIO()` to the Reply

```mermaid
stateDiagram-v2
    state "Idle, NT_REPLYMSG" as Idle
    state "Owned by the device, NT_MESSAGE" as Busy
    state "On the reply port, NT_REPLYMSG" as Done
    [*] --> Idle: AllocSysObject, OpenDevice
    Idle --> Idle: DoIO or BeginIO, finished quickly
    Idle --> Busy: SendIO, or quick refused
    Busy --> Busy: AbortIO ignored
    Busy --> Done: ReplyMsg by the device
    Busy --> Done: AbortIO honored, error -2
    Done --> Idle: WaitIO
    Idle --> [*]: CloseDevice, FreeSysObject
```

"Idle" and "Done" look the same to `CheckIO()`, which answers "finished" for both. But in the second state the request is still linked into the list of the port, and `WaitIO()` is what unlinks it. That is why `WaitIO()` must follow every `SendIO()`, even when `CheckIO()` has already reported the end.

One command takes five steps:[^calls]

1. **The caller fills the request** and calls `DoIO()`, `SendIO()` or `BeginIO()`. `DoIO()` sets `io_Flags` to `IOF_QUICK`, `SendIO()` sets it to 0, `BeginIO()` leaves the flags alone.
2. **Exec calls the device's `BeginIO` method** in the context of the caller. There is no system call and no copy, only an indirect function call.
3. **The device chooses.** Either it finishes the command now, or it clears `IOF_QUICK`, marks the request `NT_MESSAGE` and passes it on, usually to the message port of a unit task.
4. **The command completes.** If `IOF_QUICK` is still set when the device returns, that was it: no message, no signal. Otherwise the device calls `ReplyMsg()` later, which signals the owner of the reply port.
5. **The caller collects the result** with `WaitIO()`. `DoIO()` includes this step.

```mermaid
sequenceDiagram
    participant C as Caller
    participant B as BeginIO of the device
    participant U as Unit task
    participant P as Reply port
    C->>B: function call, in the context of the caller
    Note over B,U: From here the request belongs to the device
    alt IOF_QUICK was set and the device finishes at once, for example NSCMD_DEVICEQUERY
        B->>B: finish the command, IOF_QUICK stays set
        B-->>C: return: no message, no signal
    else queued, for example a read
        B->>B: clear IOF_QUICK, set NT_MESSAGE
        B->>U: request to the port of the unit task
        B-->>C: return
        Note over C: works, or sleeps in Wait()
        U->>U: perform the command
        U->>P: ReplyMsg(), sets NT_REPLYMSG
        P-->>C: signal
        C->>P: WaitIO() unlinks the request
    end
    Note over C,B: Now the request belongs to the caller again
```

Step 3 is where devices differ. `p5020sata.device` finishes in the caller's context whatever needs no disk: `NSCMD_DEVICEQUERY`, `TD_CHANGESTATE`, `TD_MOTOR`, the removal of a disk change interrupt, and unknown commands. Everything else goes to the unit task: reads, writes, `TD_FORMAT`, `HD_SCSICMD`, `TD_GETGEOMETRY`, `TD_CHANGENUM`, `TD_PROTSTATUS`, `CMD_UPDATE`, `CMD_CLEAR` and the unit change.

You can watch the choice from outside. After `BeginIO()` with `IOF_QUICK` set, the query came back with the flag still set, type `NT_REPLYMSG` and no signal. The read came back with the flag cleared, type `NT_MESSAGE`, and a signal later. In an emulated X5000 the query took 0.45 µs and a read of one sector 438 µs. A real machine has other times, but the ratio shows why the flag exists.[^quick]

### `DoIO()`, `SendIO()` or `BeginIO()`?

| Situation | Call | Why |
|---|---|---|
| One command, the task has nothing else to do | `DoIO()` | Uses quick I/O when the device offers it |
| Several commands at once, or events from other sources | `SendIO()`, then `Wait()` | The task stays responsive |
| The device needs private flags in `io_Flags`, e.g. audio.device | `BeginIO()` and `WaitIO()` | The other two overwrite the flags |
| Code that runs in an interrupt | `SendIO()` or `BeginIO()` with a soft interrupt port, if the device's documentation allows it | Waiting is not possible |
| A small query in a tight loop | a method of the device's `main` interface, if there is one | No request at all, see below |

---

## Two Interfaces: `__device` and `main`

A native device is a library ([Libraries and Interfaces](../03_exec/libraries_and_interfaces.md)) with two more manager methods, `BeginIO` and `AbortIO`. They sit in the interface `__device`, version 1. `IExec->BeginIO()` finds it by itself, so programs never obtain it.

Many devices have a second interface, by convention called `main`. Its methods are normal function calls without any request; the open request is needed only to learn the library base:

```c fragment
/* Excerpt: "treq" was opened with OpenDevice("timer.device", ...) */
struct TimerIFace *ITimer = (struct TimerIFace *)
    IExec->GetInterface((struct Library *)treq->Request.io_Device, "main", 1, NULL);
```

Of the devices below, only the drivers for physical disks and `keyboard.device` lack it. The query of the next section does not tell you, so ask `GetInterface()`.[^devices]

| Device | Version | NSD type | Commands reported | `main` |
|---|---|---|---|---|
| `p5020sata.device` | 54.69 | 5, trackdisk | 21, see [Block Storage](block_storage.md) | no |
| `usbdisk.device` | 53.83 | 5, trackdisk | 27 | no |
| `diskimage.device` | 53.4 | 5, trackdisk | 32 | yes |
| `timer.device` | 53.2 | 2, timer | 0x9, 0xb, 0xa, 0x4000 | yes |
| `keyboard.device` | 53.12 | 3, keyboard | 1, 5–0xd, 0x4000 | no, see below |
| `input.device` | 53.5 | 4, input | 1, 6–0x1b, 0x4000 | yes |
| `console.device` | 53.99 | 6, console | 1–3, 9–0xc, 0xf–0x12, 0x4000 | yes |
| `clipboard.device` | 53.3 | 9, clipboard | 2–4, 9–0xc, 0x4000 | yes |
| `ahi.device` | 6.6 | 0, unknown | 1–3, 6–8, 0x4000 | yes |
| `usbsys.device` | 53.22 | 0, unknown | 2, 3, 0x4000; needs a [special request](#new-style-devices) | yes |

`keyboard.device` 53.12 breaks even that test. Its interface list contains only `__device`, but for any other name `GetInterface()` returns 0xFFFFFFFF instead of NULL. Do not use that value, and do not pass it to `DropInterface()`.

---

## New Style Devices

A plain device has no way to say what it can do. `CMD_READ` is number 2 for a disk and for a serial port, and command 0x18 means one thing to one disk driver and another thing to the next. The New Style Device standard (NSD) solves this with one command, `NSCMD_DEVICEQUERY` (0x4000), that nearly every modern device answers:

```c sdk=devices/newstyle.h
struct NSDeviceQueryResult
{
    uint32   DevQueryFormat;         /* this is type 0 */
    uint32   SizeAvailable;          /* bytes available */
    uint16   DeviceType;             /* what the device does */
    uint16   DeviceSubType;          /* depends on the main type */
    uint16 * SupportedCommands;      /* 0 terminated list of cmd's */
};
```

Clear the structure before each query. Then test the type first and the command second, because the numbers above 0x8000 only have a meaning within a type.[^nsd]

Take the list seriously: **do not send a command that is missing from it and count on an error.** `p5020sata.device` does not list 0x18 (`TD_READ64`). It answers −3 if length and offset are zero, but with a length of 512 it reports error 0 and transfers nothing. In the other direction the list helps less. It has no order and need not be complete, and it can contain commands that no header explains: 0x1d and 0x1e of the same driver are a private pair that gets and sets driver options.

A failed query, on the other hand, proves little. `p50x0_eth.device` 52.6 works and answers −3 ([Driver Models](../14_driver_development/driver_models.md#network)). `usbsys.device` answers −15 to an ordinary request, which is not an Exec error at all but `USBERR_BADARGS`; the same query in a request from `USBAllocRequest()` succeeds. Error numbers of a class can overlap those of Exec and of other classes, so read them in the header of the class.

Finally, open an unknown device with a request of at least `sizeof(struct IOStdReq) + 128` bytes. Some devices initialize the request without checking its size.

---

## Memory for Requests and Buffers

On 3.x the question was "is the buffer in chip memory?". On OS 4 three other questions take its place.

**Who can see it?** The request and the buffer are used by another task, sometimes by an interrupt. Allocate the buffer as `MEMF_SHARED`. The request from `AllocSysObject()` is safe.

**Is it aligned?** The SATA driver accepts any address. But if the address or the length is not a multiple of 64, the size of a cache line on the X5000's e5500 cores, it allocates a buffer of its own, lets the hardware fill that, and copies. An unaligned buffer is therefore correct and slower.[^align]

**Is it contiguous?** No, and it does not matter. The driver calls `StartDMA()` and `GetDMAList()`, which translate the virtual range into a list of physical pieces. How that ends in a descriptor table is shown in [Block Storage](block_storage.md). A caller needs neither physical addresses nor `CachePreDMA()`.

---

## Error Codes

The negative numbers belong to exec, the positive ones to the class, for example `TDERR_*` for disks.[^errors]

| Code | Name | Typical cause |
|---|---|---|
| −1 | `IOERR_OPENFAIL` | No such device or unit. Unit 1 of the SATA driver without a drive gave this |
| −2 | `IOERR_ABORTED` | `AbortIO()` was honored |
| −3 | `IOERR_NOCMD` | Command unknown. `TD_EJECT` on the SATA driver |
| −4 | `IOERR_BADLENGTH` | A disk read of 1000 bytes |
| −5 | `IOERR_BADADDRESS` | Offset or address not acceptable |
| −6 | `IOERR_UNITBUSY` | Unit opened exclusively by another program |
| −7 | `IOERR_SELFTEST` | Hardware failed its self test |

Read `io_Actual` only after commands that set it. `NSCMD_TD_GETGEOMETRY64` left the value of the previous read in the field.

---

## Complete Example: Read a Disk With a Time Limit

The program queries a device and reads the first 4 KiB of a disk with a time limit. The function `DoIOTimeout()` can be used for any request.

```c
/* devinfo DEVICE UNIT: query a device, then read 4 KiB with a time limit */
#include <proto/exec.h>
#include <proto/dos.h>
#include <devices/newstyle.h>
#include <devices/timer.h>
#include <exec/errors.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Runs the prepared request, but not longer than "seconds". */
static int32 DoIOTimeout(struct IORequest *io, struct TimeRequest *timer, uint32 seconds)
{
    struct IORequest *treq = (struct IORequest *)timer;
    uint32 ioSig = 1UL << io->io_Message.mn_ReplyPort->mp_SigBit;
    uint32 timerSig = 1UL << treq->io_Message.mn_ReplyPort->mp_SigBit;

    treq->io_Command = TR_ADDREQUEST;
    timer->Time.Seconds = seconds;
    timer->Time.Microseconds = 0;

    IExec->SetSignal(0, ioSig | timerSig); /* signals left over from earlier requests */
    IExec->SendIO(treq);
    IExec->SendIO(io);

    while (!IExec->CheckIO(io) && !IExec->CheckIO(treq))
        IExec->Wait(ioSig | timerSig);

    if (!IExec->CheckIO(io))
        IExec->AbortIO(io);           /* only a request: the device may ignore it */
    int32 error = IExec->WaitIO(io);  /* the device owns the request until now */

    if (!IExec->CheckIO(treq))
        IExec->AbortIO(treq);
    IExec->WaitIO(treq);
    return error;
}

static BOOL Supports(const uint16 *commands, uint16 command)
{
    while (*commands != 0)
        if (*commands++ == command)
            return TRUE;
    return FALSE;
}

int main(int argc, char **argv)
{
    CONST_STRPTR name = argc > 1 ? argv[1] : "p5020sata.device";
    uint32 unit = argc > 2 ? strtoul(argv[2], NULL, 0) : 0;
    BOOL diskOpen = FALSE, timerOpen = FALSE;
    int rc = RETURN_FAIL;

    struct MsgPort *diskPort = IExec->AllocSysObject(ASOT_PORT, NULL);
    struct MsgPort *timerPort = IExec->AllocSysObject(ASOT_PORT, NULL);
    /* 128 spare bytes: the size of an unknown device's request is not known */
    struct IOStdReq *io = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
        ASOIOR_Size, sizeof(struct IOStdReq) + 128,
        ASOIOR_ReplyPort, diskPort, TAG_END);
    struct TimeRequest *timer = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
        ASOIOR_Size, sizeof(struct TimeRequest),
        ASOIOR_ReplyPort, timerPort, TAG_END);
    uint8 *buffer = IExec->AllocVecTags(4096, AVT_Type, MEMF_SHARED,
        AVT_Alignment, 64, TAG_END);

    if (!diskPort || !timerPort || !io || !timer || !buffer)
        goto cleanup;

    timerOpen = IExec->OpenDevice(TIMERNAME, UNIT_VBLANK, (struct IORequest *)timer, 0) == 0;
    diskOpen = IExec->OpenDevice(name, unit, (struct IORequest *)io, 0) == 0;
    if (!timerOpen || !diskOpen) {
        printf("cannot open %s unit %lu\n", name, (unsigned long)unit);
        goto cleanup;
    }

    struct NSDeviceQueryResult query;
    memset(&query, 0, sizeof(query));
    io->io_Command = NSCMD_DEVICEQUERY;
    io->io_Data = &query;
    io->io_Length = sizeof(query);
    if (IExec->DoIO((struct IORequest *)io) != 0) {
        printf("not a new style device: error %d\n", io->io_Error);
        goto cleanup;
    }
    printf("%s: type %u, commands", io->io_Device->dd_Library.lib_Node.ln_Name,
           query.DeviceType);
    for (const uint16 *c = query.SupportedCommands; *c != 0; c++)
        printf(" 0x%x", *c);
    printf("\n");

    if (query.DeviceType == NSDEVTYPE_TRACKDISK &&
        Supports(query.SupportedCommands, NSCMD_TD_READ64)) {
        io->io_Command = NSCMD_TD_READ64;
        io->io_Data = buffer;
        io->io_Length = 4096;
        io->io_Actual = 0;    /* upper 32 bits of the byte offset */
        io->io_Offset = 0;    /* lower 32 bits */
        int32 error = DoIOTimeout((struct IORequest *)io, timer, 10);
        printf("read: error %ld, %lu bytes, first long 0x%08lx\n", (long)error,
               (unsigned long)io->io_Actual, (unsigned long)*(uint32 *)buffer);
    }
    rc = RETURN_OK;

cleanup:
    if (diskOpen)  IExec->CloseDevice((struct IORequest *)io);
    if (timerOpen) IExec->CloseDevice((struct IORequest *)timer);
    IExec->FreeVec(buffer);
    if (timer)     IExec->FreeSysObject(ASOT_IOREQUEST, timer);
    if (io)        IExec->FreeSysObject(ASOT_IOREQUEST, io);
    if (timerPort) IExec->FreeSysObject(ASOT_PORT, timerPort);
    if (diskPort)  IExec->FreeSysObject(ASOT_PORT, diskPort);
    return rc;
}
```

Unit 0 of the SATA driver answers with the first bytes of its Rigid Disk Block, "RDSK":

```text
p5020sata.device: type 5, commands 0x4000 0x1c 0x2 0x3 0x4 0x5 0x16 0xe 0xf 0xb 0xd 0x9 0x14 0x15 0xc000 0xc001 0xc003 0xa005 0xa004 0x1d 0x1e
read: error 0, 4096 bytes, first long 0x5244534b
```

Give the name of the driver as the argument, because it differs from machine to machine: `peg2ide.device` on a Pegasos II, `sii3112ide.device` on a Sam460ex, `cybppc.device` on a Classic Amiga with a CyberStormPPC. Even on the X5000 it changed, to `p50x0sata.device` from FE Update 2 on ([Drivers and Network History](../16_updates/drivers_network_history.md)).[^example]

Note what the function does when the time is over: it asks for the abort and then waits without a limit. If the device ignores the abort, the program hangs until the command ends. That is unavoidable, because the request and the buffer cannot be reused before.

---

## Aborting a Request

`AbortIO()` is a wish, and whether it is granted depends on the device alone. `timer.device` gives a running delay of 5 s back at once, with error −2. `p5020sata.device` ignores the call even for a request that has not started. These are the four reads from the Overview:

```mermaid
sequenceDiagram
    participant C as Caller
    participant T as SATA unit task
    C->>T: SendIO() four times, requests 1 to 4
    activate T
    Note over T: request 1 runs
    Note over C: AbortIO() on request 4<br/>calls the driver, returns<br/>at once, changes nothing
    Note over C,T: FreeVec() here would let the DMA<br/>write into foreign memory
    Note over T: requests 2 and 3 run,<br/>then request 4 runs<br/>and writes its buffer
    T-->>C: ReplyMsg() for request 4, error 0
    deactivate T
    Note over C: WaitIO() returns,<br/>only now the buffer<br/>may be freed
```

*Between `AbortIO()` and the reply the buffer still belongs to the driver. The replies to requests 1 to 3 are left out.*

An abort is useful for requests that may never end by themselves: timers, serial reads, network reads, audio. For a disk it buys nothing.

---

## When to Use a Device Directly

| You want to | Use |
|---|---|
| Read and write files | dos.library, see [DOS Overview](../05_dos/dos_overview.md) |
| Read blocks of a disk, for a repair or partition tool | the device, see [Block Storage](block_storage.md) |
| Wait, or measure time | [timer.device](timer_device.md) |
| Play a sound stream | [ahi.device](ahi_audio.md) |
| Get mouse and keyboard events of your window | messages of Intuition, see [The Input Path](../08_gui/input_path.md) |
| Talk to a USB gadget | a function driver, see [The USB Stack](usb_stack.md) |
| Read a gamepad | [AmigaInput.library](amigainput.md) |

As a rule, take the highest layer that does the job. A device knows nothing about files, about permissions or about other programs that use the same data.

---

## Best Practices

1. Create ports and requests with `AllocSysObject()`; it fills `mn_Length` and the message type.
2. Open a device whose request size you do not know with at least 128 spare bytes.
3. Query the device and check that a command is in the list before you send it.
4. Allocate buffers as `MEMF_SHARED` with `AVT_Alignment, 64`.
5. Use `DoIO()` unless there is something else to do or to wait for.
6. Set every input field before each command, also `io_Actual` for 64-bit commands.
7. Follow every `SendIO()` with exactly one `WaitIO()`, also after `AbortIO()`.
8. Remember in a flag of your own which requests are in flight.
9. Shut down in this order: abort, wait, close, free.

---

## Pitfalls

### 1. The Early Free

```c fragment
/* Wrong */
IExec->AbortIO((struct IORequest *)io);
IExec->FreeVec(buffer);
```

`AbortIO()` does not wait, and the device may still write into the buffer.

```c fragment
/* Right */
IExec->AbortIO((struct IORequest *)io);
IExec->WaitIO((struct IORequest *)io);
IExec->FreeVec(buffer);
```

### 2. The Spent Signal

```c fragment
/* Wrong */
IExec->SendIO((struct IORequest *)io);
IExec->Wait(1UL << port->mp_SigBit);
use(buffer);
```

`WaitIO()` on a finished request takes it from the port without touching the signal, so the bit of an earlier request may still be set and `Wait()` returns early. If several requests share the port, the signal may also belong to another one.[^calls]

```c fragment
/* Right: the signal is a hint, the state decides */
uint32 sig = 1UL << port->mp_SigBit;

IExec->SetSignal(0, sig);                   /* clear a stale bit */
IExec->SendIO((struct IORequest *)io);
while (!IExec->CheckIO((struct IORequest *)io))
    IExec->Wait(sig);
IExec->WaitIO((struct IORequest *)io);      /* unlinks the request */
use(buffer);
```

If there is nothing else to wait for, `WaitIO()` alone does all of this.

### 3. The Unsent Request

```c fragment
/* Wrong: was the request ever sent? */
if (!IExec->CheckIO((struct IORequest *)io))
    IExec->AbortIO((struct IORequest *)io);
IExec->WaitIO((struct IORequest *)io);
```

The autodoc warns that `CheckIO()` reports a request that was never started as still in progress. On running systems a fresh request from `AllocSysObject()` is reported as finished, because it already has the type `NT_REPLYMSG`. So the answer depends on how the memory was initialized. (The autodoc of `DoIO()` even calls it illegal to start a request of type `NT_REPLYMSG`. In practice every fresh and every finished request has this type, and reusing one after `WaitIO()` works.)[^checkio]

Keep a flag "I have sent this", and abort and wait only for requests that carry it.

### 4. One Request, Two Commands

```c fragment
/* Wrong: io is still with the device when it is changed and sent again */
IExec->SendIO((struct IORequest *)io);
io->io_Offset += 512;
IExec->SendIO((struct IORequest *)io);
```

Reusing a request before `WaitIO()` relinks a node that is still in a list. The damage appears later, in an unrelated `GetMsg()`.

```c fragment
/* Right: one request per command in flight */
struct IOStdReq *io2 = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
    ASOIOR_Duplicate, io, TAG_END);
```

Close the device once, with the original.

### 5. The Early Close

`CloseDevice()` does not wait for requests in flight, and the device may be expunged while its task holds yours. Wait for every request, then close.

### 6. The Untested Command

```c fragment
/* Wrong: error 0 does not prove that anything was read */
io->io_Command = TD_READ64;
if (IExec->DoIO((struct IORequest *)io) == 0)
    use(buffer);
```

A driver may answer an unknown command with error 0, as shown under [New Style Devices](#new-style-devices). Look for the command in the answer to `NSCMD_DEVICEQUERY`, and compare `io_Actual` with `io_Length` after a transfer.

---

## Compared With Other Systems

| AmigaOS 4 | AmigaOS 3.x | Linux and POSIX | Windows |
|---|---|---|---|
| Request sent with `SendIO()` | the same | submission entry of `io_uring` | overlapped I/O |
| Reply port and signal | the same | completion queue | event or completion port |
| `DoIO()` | the same | `pread()`, `ioctl()` | `ReadFile()`, `DeviceIoControl()` |
| `io_Device` and `io_Unit` | the same | file descriptor | handle |
| `AbortIO()` | the same | `io_uring` cancel request | `CancelIoEx()` |
| `NSCMD_DEVICEQUERY` | the same, where a driver supports it | `io_uring` lists its operations with `IORING_REGISTER_PROBE` | – |
| `IExec->BeginIO()`, interface `__device` | negative jump table | `file_operations` of a driver | dispatch table of a driver |

The analogy with `io_uring` or overlapped I/O carries far: submit, go on, collect the completion. It ends in these places:[^compare]

- **Everything happens in one address space.** `BeginIO()` is a function call into the driver, and the driver uses your buffer, not a copy.
- **`SendIO()` is not a non-blocking read.** There is no "would block" result. The operation is always started, and completes later.
- **There is no page cache behind a device.** `CMD_READ` always goes to the driver. Caching is the matter of diskcache.library and the file systems.
- **Several requests do not mean parallel execution.** The SATA driver takes the four requests of the Overview one after the other.
- **Any program may open the disk.** Exec has no permission check, and a raw write goes past every file system.

If you come from 3.x, two habits have to go:

- **`DEV_BEGINIO` is not the way in.** `exec/io.h` still defines the offsets −30 and −36 of `BeginIO` and `AbortIO`, but they describe the 68k jump table, an entry for old programs. PowerPC code calls `IExec->BeginIO()`, which has been part of exec since V50; before, it was in a link library.
- **`CreateIORequest()` and `CreateMsgPort()` are deprecated** in `interfaces/exec.h`. Use `AllocSysObject()`.

---

## FAQ

**Do I need one port per request?** No. Several requests can share a port. Then test each of them with `CheckIO()`, because the signal does not say which one is finished.

**What are the unit numbers?** Each device defines its own: a drive for a disk driver, a way of counting time for timer.device, a preset for ahi.device.

**Can I send a request from an interrupt?** `timer.device` allows it, says its autodoc under `TR_ADDREQUEST`. For the drivers of disks, input and USB we found no statement in either direction. The memory of such a request must never be swapped out. **The default request of `AllocSysObject()` fulfills that, as we read the sources**: it is `MEMF_SHARED`, and shared memory is locked unless you ask otherwise (`AVT_Lock` defaults to TRUE for every type but `MEMF_PRIVATE`). The autodoc of `ASOT_IOREQUEST` still tells you to override the type to `MEMF_PUBLIC` with `ASO_MemoryOvr`, a name from 3.x that `AllocVecTags()` no longer accepts, and the same autodoc says of that tag "DO NOT USE THIS TAG". So leave the default, and do not pass `MEMF_PRIVATE`. This is our conclusion, not a documented rule; [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md) and [Memory](../03_exec/memory.md) give the reasoning, and no request was sent from an interrupt here.[^irqreq]

**`WaitIO()` does not return. Why?** The device still owns the request: the command takes long or never ends, and the driver may have ignored your `AbortIO()`. See [Aborting a Request](#aborting-a-request).

---

## References

- SDK 54.25: `exec/io.h`, `exec/devices.h`, `exec/interfaces.h`, `exec/errors.h`, `devices/newstyle.h`, `interfaces/exec.h`
- `exec.doc`: `OpenDevice`, `DoIO`, `SendIO`, `BeginIO`, `CheckIO`, `WaitIO`, `AbortIO`, `AllocSysObject`, `StartDMA`, `GetDMAList`

## See Also

- [Block Storage](block_storage.md)
- [timer.device](timer_device.md)
- [Driver Models by Device Class](../14_driver_development/driver_models.md)
- [Exec Device Skeleton](../14_driver_development/exec_device_skeleton.md)
- [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md)
- [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md)
- [AHI Audio](ahi_audio.md)

[^abort]: Order, error codes and the transferred data observed on the emulated X5000 with p5020sata.device 54.69 and exec 53.89; so was the aborted timer request. That a freed buffer would be overwritten is our conclusion, we did not try it.
[^request]: Structure from `exec/io.h`. The duty to set `mn_Length` is in `exec.doc/OpenDevice`, `ASOIOR_Duplicate` in `exec.doc/AllocSysObject`. That `AllocSysObject()` fills the length was seen on the emulated X5000.
[^irqreq]: `exec.doc`: notes to `ASOT_IOREQUEST` ("override it to MEMF_PUBLIC"), `ASO_MemoryOvr` under `AllocSysObject`, the default of `AVT_Lock` under `AllocVecTagList`, and the description of `MEMF_PUBLIC` under `AllocMem`. That `AllocVecTags()` returns NULL for `MEMF_PUBLIC` was seen on the emulated X5000 ([Memory](../03_exec/memory.md)). Whether `AllocSysObject()` accepts `MEMF_PUBLIC` in `ASO_MemoryOvr` was not tried.
[^calls]: `exec.doc` under `DoIO`, `SendIO`, `BeginIO` and `WaitIO`; the method of the device in `exec/interfaces.h`.
[^quick]: The division of commands was read in the disassembly of `BeginIO` in p5020sata.device 54.69; flags, types, signals and times come from the emulated X5000.
[^devices]: Every device was opened and queried on the emulated X5000 with FE Update 1, only `usbsys.device` 53.22 comes from a different installation. `ahi.device` and `console.device` were opened with unit −1, which gives access without a real unit. `__device` was 100 bytes long on each of them.
[^nsd]: `devices/newstyle.h`. The answers were measured on the emulated X5000; all devices of the table set `io_Actual` and `SizeAvailable` to 16. The meaning of 0x1d and 0x1e was read in the driver code of p5020sata.device 54.69. `USBERR_BADARGS` is defined in `usb/system.h`. The 128 spare bytes are advice from `exec.doc/OpenDevice`.
[^align]: Disassembly of p5020sata.device 54.69. A test with buffers at offsets of 4, 8, 16, 32 and 64 bytes showed direct DMA only for the last one.
[^errors]: Names from `exec/errors.h`. Observed on the emulated X5000: −1 for unit 1 without a drive, −3 for `TD_EJECT`, −4 for a read of 1000 bytes, and the stale `io_Actual`.
[^example]: The output comes from the emulated X5000. The program also ran on an emulated Pegasos II and Sam460ex (`peg2ide.device`, `sii3112ide.device` 53.22) and on an emulated Classic Amiga (`cybppc.device` 53.2).
[^checkio]: `exec.doc/CheckIO` and `exec.doc/DoIO`; tried with exec 53.89, 54.30 and 54.57.
[^compare]: AmigaOS 3.x: *Amiga ROM Kernel Reference Manual: Devices*, [synchronous and asynchronous requests](http://amigadev.elowar.com/read/ADCD_2.1/Devices_Manual_guide/node0009.html); [`BeginIO()`](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node0023.html) and [`AbortIO()`](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node01D7.html); the [NSD commands](https://wiki.amigaos.net/wiki/NSD_Command_Specifications) and [NSDPatch](https://aminet.net/package/disk/misc/NSDPatch43_20), which adds them to older drivers. Linux: [io_uring(7)](https://man7.org/linux/man-pages/man7/io_uring.7.html), [io_uring_enter(2)](https://man7.org/linux/man-pages/man2/io_uring_enter.2.html), [io_uring_register(2)](https://man7.org/linux/man-pages/man2/io_uring_register.2.html), [pread(2)](https://man7.org/linux/man-pages/man2/pread.2.html), [ioctl(2)](https://man7.org/linux/man-pages/man2/ioctl.2.html), [VFS](https://docs.kernel.org/filesystems/vfs.html). Windows: [synchronous and asynchronous I/O](https://learn.microsoft.com/en-us/windows/win32/fileio/synchronous-and-asynchronous-i-o), [completion ports](https://learn.microsoft.com/en-us/windows/win32/fileio/i-o-completion-ports), [`ReadFile()`](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-readfile), [`DeviceIoControl()`](https://learn.microsoft.com/en-us/windows/win32/api/ioapiset/nf-ioapiset-deviceiocontrol), [`CancelIoEx()`](https://learn.microsoft.com/en-us/windows/win32/api/ioapiset/nf-ioapiset-cancelioex), [driver objects](https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/introduction-to-driver-objects).
[^layout]: Offsets calculated from `exec/nodes.h`, `exec/ports.h` and `exec/io.h`, which pack these structures to 2 bytes. Who writes a field: the table above; `io_Length`, `io_Data` and `io_Offset` are inputs of the caller for the disk commands.
