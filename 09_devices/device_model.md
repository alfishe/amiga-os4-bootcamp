[← Home](../README.md) · [Devices](README.md)

# The Device Model — IORequests, Quick I/O, New Style Devices

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE; measured with exec 53.89 and p5020sata.device 54.69 on the emulated AmigaOne X5000

## Overview

Send four disk reads to `p5020sata.device`, then abort the last one while it waits behind the other three. `AbortIO()` returns at once. The read is performed anyway, `WaitIO()` reports success, and the buffer has been written `[Live]`. A program that freed the buffer after `AbortIO()` has just let a DMA engine write into memory that belongs to somebody else.

This is not a driver bug. It is the contract of an Exec device: a request is a message that changes owner. From `BeginIO()` until the reply it belongs to the device, and the caller can only ask to have it back early. Everything in this article follows from that one rule.

AmigaOS 4 kept the contract of 3.x, and even the layout of `struct IORequest`. What changed is the way into the device. The negative jump table with `BeginIO` at offset −30 and `AbortIO` at −36 is now a compatibility entry; a native device has an interface named `__device` `[SDK]`. Devices may offer a second interface with ordinary methods. And because the CPU and the caches are no longer those of 1985, memory for a request has rules that a 3.x program did not know.

This article explains devices from the caller's side. [Exec Device Skeleton](../14_driver_development/exec_device_skeleton.md) builds one, and [Driver Models](../14_driver_development/driver_models.md) says which classes of hardware are devices at all.

## The Request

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

`struct IORequest` ends after `io_Error`. Every class defines its own larger structure behind this head: `struct TimeRequest`, `struct AHIRequest`, `struct IOStdReq`. The device cannot see which one it was given, except through `io_Message.mn_Length`. `AllocSysObject()` fills that field `[Live]`; a request that a program builds by hand must set it itself `[AutoDoc: exec.doc/OpenDevice]`.

| Field | Written by | Meaning |
|---|---|---|
| `mn_ReplyPort` | caller | Where the finished request goes |
| `mn_Node.ln_Type` | exec, device | `NT_MESSAGE` while active, `NT_REPLYMSG` when finished |
| `io_Device`, `io_Unit` | `Open()` of the device | The binding. `io_Unit` is private to the driver |
| `io_Command` | caller | 0–8 have a common meaning, 9 and up belong to the class |
| `io_Flags` | both | Bit 0 is `IOF_QUICK`, the rest belongs to the device |
| `io_Error` | device | 0, or a negative code of exec, or a positive code of the class |
| `io_Actual` | device | Bytes transferred. For some commands a result, for 64-bit commands an *input* |

There is no file descriptor and no kernel object. The pair `io_Device` and `io_Unit` is the whole "open" state, so a second request can share it: copy the opened request with `ASOIOR_Duplicate`, and each copy can be in flight at the same time `[AutoDoc: exec.doc/AllocSysObject]`.

## Life Cycle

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

The two states "Idle" and "Done" look the same to `CheckIO()`: both say "finished". The difference is that in the second one the request is still linked into the port's list. `WaitIO()` is the step that unlinks it, which is why it must follow every `SendIO()`, also when `CheckIO()` already reported the end. Whether `AbortIO()` is honored or ignored is up to the device: see [What `AbortIO()` Is Worth](#what-abortio-is-worth).

### What one command does

1. **The caller fills the request** and calls `DoIO()`, `SendIO()` or `BeginIO()`. `DoIO()` sets `io_Flags` to `IOF_QUICK`. `SendIO()` sets it to 0. `BeginIO()` leaves the flags alone `[AutoDoc]`.
2. **Exec calls the device's `BeginIO` method** in the context of the caller. There is no system call and no copy; it is an indirect function call `[SDK: exec/interfaces.h]`.
3. **The device chooses.** Either it finishes the command now, or it clears `IOF_QUICK`, marks the request `NT_MESSAGE` and passes it on, usually to the message port of a unit task.
4. **Completion.** If `IOF_QUICK` is still set, the device returns and that is the completion: no message, no signal. Otherwise it calls `ReplyMsg()`, which signals the owner of the reply port.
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

`p5020sata.device` shows the choice clearly `[RE: 54.69, BeginIO]`:

| Finished in the caller's context | Passed to the unit task |
|---|---|
| `NSCMD_DEVICEQUERY`, `TD_CHANGESTATE`, `TD_MOTOR`, removal of a disk change interrupt, unknown commands | reads, writes, `TD_FORMAT`, `HD_SCSICMD`, `TD_GETGEOMETRY`, `TD_CHANGENUM`, `TD_PROTSTATUS`, `CMD_UPDATE`, `CMD_CLEAR`, unit change |

The effect can be seen from outside. After `BeginIO()` with `IOF_QUICK` set, the query came back with the flag still set, type `NT_REPLYMSG` and no signal. The read came back with the flag cleared, type `NT_MESSAGE`, and a signal later `[Live]`. In the emulated machine a query costs 0.45 µs and a read of one sector 438 µs; these are times of the emulator, not of an X5000, but the ratio explains why the flag exists `[Live, emulated]`.

### Which call to use

| Situation | Call | Why |
|---|---|---|
| One command, the task has nothing else to do | `DoIO()` | Uses quick I/O when the device offers it |
| Several commands at once, or events from other sources | `SendIO()`, then `Wait()` | The task stays responsive |
| The device needs private flags in `io_Flags`, e.g. audio.device | `BeginIO()` and `WaitIO()` | The other two overwrite the flags `[AutoDoc]` |
| Code that runs in an interrupt | `SendIO()` or `BeginIO()` with a soft interrupt port, if the device's documentation allows it | Waiting is not possible |
| A small query in a tight loop | a method of the device's `main` interface, if there is one | No request at all, see below |

## Two Doors into a Device

A native device is a library with two more manager methods, `BeginIO` and `AbortIO`. They sit in the interface `__device`, version 1, 100 bytes long on every device that was examined `[Live]`. `IExec->BeginIO()` finds it by itself; programs never obtain it.

Some devices export a second interface, by convention `main`. Its methods are normal function calls and need the open request only to learn the library base:

```c fragment
/* Excerpt: "treq" was opened with OpenDevice("timer.device", ...) */
struct TimerIFace *ITimer = (struct TimerIFace *)
    IExec->GetInterface((struct Library *)treq->Request.io_Device, "main", 1, NULL);
```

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

All rows `[Live]`, all with FE Update 1 except `usbsys.device`; `ahi.device` and `console.device` were opened with unit −1, which gives access without a real unit. Only the drivers for physical disks and `keyboard.device` lack a second interface. Whether a device has one must be tested with `GetInterface()`; the query does not tell. `keyboard.device` 53.12 breaks this test: its interface list contains only `__device`, but `GetInterface()` returns 0xFFFFFFFF instead of NULL for any other name `[Live]`. Do not use or drop that value.

## New Style Devices

A plain device has no way to say what it can do. `CMD_READ` is number 2 for a disk and for a serial port, and command 0x18 means one thing to one disk driver and another thing to the next. The New Style Device standard (NSD) solves this with one command that every modern device answers:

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

Rules that follow from the header and the measurements:

- `NSCMD_DEVICEQUERY` is 0x4000. Clear the structure before each query `[SDK]`. The devices above set `io_Actual` and `SizeAvailable` to 16 `[Live]`.
- **Test the type first, then the command.** The numbers above 0x8000 only have a meaning within a type.
- **Do not send a command that is not in the list and rely on the error.** `p5020sata.device` does not list 0x18 (`TD_READ64`). It answers −3 if length and offset are zero, but with a length of 512 it reports error 0 and transfers nothing `[Live]`.
- The list has no order and need not be complete. `p5020sata.device` lists 0x1d and 0x1e, which no SDK header explains; the driver code shows a private pair that gets and sets driver options `[RE]`.
- **A failed query is not proof of a missing device.** `p50x0_eth.device` 52.6 works and answers −3 ([Driver Models](../14_driver_development/driver_models.md#network)).
- **The request can be the reason for the failure.** `usbsys.device` answers a query in an ordinary request with −15, which is `USBERR_BADARGS` `[SDK]` `usb/system.h`. The same query in a request from `USBAllocRequest()` succeeds `[Live]` usbsys.device 53.22. The error numbers of a class can overlap those of Exec and of other classes, so read them in the header of the class.
- Open an unknown device with a request of at least `sizeof(struct IOStdReq) + 128` bytes. Some devices initialize the request without checking its size `[AutoDoc: exec.doc/OpenDevice]`.

## Memory for a Request

On 3.x the question was "is the buffer in chip memory". On OS 4 it is replaced by three others:

**Who can see it?** The request and the buffer are used by another task, sometimes by an interrupt. Allocate the buffer as `MEMF_SHARED`. The request from `AllocSysObject()` is safe.

**Is it aligned?** The SATA driver accepts any address. But if the address or the length is not a multiple of 64, the size of a cache line on the X5000's e5500 cores, it allocates a buffer of its own, lets the hardware fill that, and copies `[RE]`. A test with offsets of 4, 8, 16, 32 and 64 bytes showed direct DMA only for the last one `[Live]`. An unaligned buffer is therefore correct and slower.

**Is it contiguous?** No, and it does not matter. The driver calls `StartDMA()` and `GetDMAList()`, which translate the virtual range into a list of physical pieces. How that ends in a descriptor table is shown in [Block Storage](block_storage.md). A caller needs neither physical addresses nor `CachePreDMA()`.

## Errors

| Code | Name | Typical cause |
|---|---|---|
| −1 | `IOERR_OPENFAIL` | No such device or unit. Unit 1 of the SATA driver without a drive gave this `[Live]` |
| −2 | `IOERR_ABORTED` | `AbortIO()` was honored |
| −3 | `IOERR_NOCMD` | Command unknown. `TD_EJECT` on the SATA driver `[Live]` |
| −4 | `IOERR_BADLENGTH` | A disk read of 1000 bytes `[Live]` |
| −5 | `IOERR_BADADDRESS` | Offset or address not acceptable |
| −6 | `IOERR_UNITBUSY` | Unit opened exclusively by another program |
| −7 | `IOERR_SELFTEST` | Hardware failed its self test |

Positive numbers belong to the class, for example `TDERR_*` for disks. `io_Actual` is reliable only when the command sets it: `NSCMD_TD_GETGEOMETRY64` left the value of the previous read in the field `[Live]`.

## A Complete Example

The program queries a device and reads the first 4 KiB of a disk with a time limit. The function `DoIOTimeout()` is the general pattern for "wait, but not forever".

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

Run in the guest, unit 0 of the SATA driver answers with the first bytes of its Rigid Disk Block, "RDSK" `[Live]`:

```text
p5020sata.device: type 5, commands 0x4000 0x1c 0x2 0x3 0x4 0x5 0x16 0xe 0xf 0xb 0xd 0x9 0x14 0x15 0xc000 0xc001 0xc003 0xa005 0xa004 0x1d 0x1e
read: error 0, 4096 bytes, first long 0x5244534b
```

The program also ran on an emulated Pegasos II and Sam460ex with their disk drivers, `peg2ide.device` and `sii3112ide.device` 53.22, and on an emulated Classic Amiga with `cybppc.device` 53.2 `[Live]`. Give the name of the driver as the argument: it differs from machine to machine, and from FE Update 2 on the X5000 driver itself is called `p50x0sata.device` ([Drivers and Network History](../16_updates/drivers_network_history.md)).

Note what the function does when the time is over: it asks for the abort and then waits without a limit. If the device ignores the abort, the program hangs until the command ends. That is unavoidable; the request and the buffer cannot be reused before.

## What `AbortIO()` Is Worth

| Device | Request state | Result |
|---|---|---|
| `timer.device` | 5 s delay running | Returned at once with −2 `[Live]` |
| `p5020sata.device` | Fourth in the queue | Ignored, error 0, data transferred `[Live]` |

The second line in detail. Four reads were sent, and the last one was aborted while it still waited:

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

*Order, error code and transferred data from the emulated X5000 `[Live]`: p5020sata.device 54.69. The replies of requests 1 to 3 are left out. The note about `FreeVec()` is a conclusion, it was not tried `[Inferred]`.*

An abort is useful for requests that may never end by themselves: timers, serial reads, network reads, audio. For a disk it buys nothing.

## Pitfalls

### 1. Freeing the buffer after AbortIO

```c fragment
/* WRONG: excerpt */
IExec->AbortIO((struct IORequest *)io);
IExec->FreeVec(buffer);
```

**Why it fails**: `AbortIO()` does not wait. The device may still write into the buffer.

**Right**: `AbortIO()`, then `WaitIO()`, then `FreeVec()`.

### 2. Waiting for a signal that is already spent

```c fragment
/* WRONG: excerpt */
IExec->SendIO((struct IORequest *)io);
IExec->Wait(1UL << port->mp_SigBit);
IExec->WaitIO((struct IORequest *)io);
```

**Why it fails**: `WaitIO()` on a finished request takes it from the port without touching the signal, so the bit of an earlier request may still be set `[AutoDoc: exec.doc/WaitIO]`. The `Wait()` returns early. If the port is shared by several requests, the signal may also belong to another one.

**Right**: treat the signal as a hint and test the state in a loop, as `DoIOTimeout()` does. Clear stale bits with `SetSignal()` before sending.

### 3. Using CheckIO as "is it in flight"

The autodoc warns that `CheckIO()` on a request that was never started reports it as still in progress `[AutoDoc: exec.doc/CheckIO]`. On exec 53.89, 54.30 and 54.57 a fresh request from `AllocSysObject()` already has the type `NT_REPLYMSG`, and `CheckIO()` reports it as finished `[Live]`. The two differ because the result depends on how the memory was initialized. The autodoc of `DoIO()` even calls it illegal to start a request of type `NT_REPLYMSG` `[AutoDoc: exec.doc/DoIO]`. The live system contradicts that: every fresh and every finished request has this type, and reusing one after `WaitIO()` works `[Live]`.

**Right**: keep a flag "I have sent this". Abort and wait only for requests that carry it.

### 4. One request, two commands

Reusing a request before `WaitIO()` relinks a node that is still in a list. The damage appears later, in an unrelated `GetMsg()`.

**Right**: one request per command in flight, made with `ASOIOR_Duplicate`. Close the device once, with the original.

### 5. Closing with requests in flight

`CloseDevice()` does not wait for them. The device may be expunged while its task holds your request.

**Right**: wait for every request, then close.

## What 3.x and Linux Programmers Get Wrong

- **`DEV_BEGINIO` is not the way in.** `exec/io.h` still defines the offsets −30 and −36, but they describe the 68k jump table. PowerPC code calls `IExec->BeginIO()`, which has been part of exec since V50; before, it was in a link library `[AutoDoc: exec.doc/BeginIO]`.
- **`CreateIORequest()` and `CreateMsgPort()` are marked as deprecated** in `interfaces/exec.h`. Use `AllocSysObject()`.
- **There is no page cache behind a device.** `CMD_READ` always goes to the driver. Caching is the matter of diskcache.library and the file systems.
- **`SendIO()` is not a non-blocking read.** There is no "would block" result. The operation is always started, and completes later.
- **Several requests do not imply parallel execution.** The SATA driver takes the four requests of the opening test one after the other `[Live]`.
- **Any program may open the disk.** Exec has no permission check, and a raw write goes past every file system.

## What Is Not Known

- Which devices accept `SendIO()` from an interrupt. The autodocs read for this article do not give a list.

## References

- SDK 54.25: `exec/io.h`, `exec/devices.h`, `exec/interfaces.h`, `exec/errors.h`, `devices/newstyle.h`, `interfaces/exec.h`
- `exec.doc`: `OpenDevice`, `DoIO`, `SendIO`, `BeginIO`, `CheckIO`, `WaitIO`, `AbortIO`, `AllocSysObject`, `StartDMA`, `GetDMAList`
- Disassembly of `p5020sata.device` 54.69 `[RE]`
- Test programs in an emulated X5000 (QEMU), exec 53.89 `[Live]`

## See Also

- [Block Storage](block_storage.md)
- [Driver Models by Device Class](../14_driver_development/driver_models.md)
- [Exec Device Skeleton](../14_driver_development/exec_device_skeleton.md)
- [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md)
- [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md)
- [AHI Audio](ahi_audio.md)
