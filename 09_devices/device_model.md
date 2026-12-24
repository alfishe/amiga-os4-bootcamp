[← Home](../README.md) · [Devices](README.md)

# The Device Model — Who Owns a Request After `AbortIO()`

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; checked in most detail with exec 53.89

Send four disk reads to `p5020sata.device`, then abort the last one while it still waits behind the other three. `AbortIO()` returns at once. The read is performed anyway, `WaitIO()` reports success, and the buffer has been written. A program that freed the buffer after `AbortIO()` has just let a DMA engine write into memory that belongs to somebody else.[^abort]

The driver did nothing wrong. A request is a message that changes owner: from `BeginIO()` until the reply it belongs to the device, and the caller can only ask to have it back early. Most rules about devices follow from this.

AmigaOS 4 kept that contract from 3.x, and even the layout of `struct IORequest`. What changed is the way in. The negative jump table with `BeginIO` at offset −30 and `AbortIO` at −36 is now an entry for old programs; a native device has an interface named `__device`, and may offer a second one with ordinary methods. The memory rules are new as well, because a 3.x program never had to think about 64-byte cache lines.

This is the caller's side. To build a device, see [Exec Device Skeleton](../14_driver_development/exec_device_skeleton.md); which classes of hardware are devices at all is the subject of [Driver Models](../14_driver_development/driver_models.md).

## A Request Is a Message With a Command in It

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

You will not find a file descriptor or a kernel object. The pair `io_Device` and `io_Unit` is the whole "open" state, so opening once is enough: copy the opened request with `ASOIOR_Duplicate`, and each copy can be in flight at the same time.

## From `BeginIO()` to the Reply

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

## Two Doors into a Device

A native device is a library with two more manager methods, `BeginIO` and `AbortIO`. They sit in the interface `__device`, version 1. `IExec->BeginIO()` finds it by itself, so programs never obtain it.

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

## Memory for a Request

On 3.x the question was "is the buffer in chip memory?". On OS 4 three other questions take its place.

**Who can see it?** The request and the buffer are used by another task, sometimes by an interrupt. Allocate the buffer as `MEMF_SHARED`. The request from `AllocSysObject()` is safe.

**Is it aligned?** The SATA driver accepts any address. But if the address or the length is not a multiple of 64, the size of a cache line on the X5000's e5500 cores, it allocates a buffer of its own, lets the hardware fill that, and copies. An unaligned buffer is therefore correct and slower.[^align]

**Is it contiguous?** No, and it does not matter. The driver calls `StartDMA()` and `GetDMAList()`, which translate the virtual range into a list of physical pieces. How that ends in a descriptor table is shown in [Block Storage](block_storage.md). A caller needs neither physical addresses nor `CachePreDMA()`.

## Errors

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

## A Complete Example: Read a Disk, but Not Forever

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

## What `AbortIO()` Is Worth

That depends on the device alone. `timer.device` gives a running delay of 5 s back at once, with error −2. `p5020sata.device` ignores the call even for a request that has not started. These are the four reads from the beginning of this page:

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

## Pitfalls

### 1. Freeing the Buffer After `AbortIO()`

```c fragment
/* WRONG: excerpt */
IExec->AbortIO((struct IORequest *)io);
IExec->FreeVec(buffer);
```

`AbortIO()` does not wait, and the device may still write into the buffer. The right order is `AbortIO()`, `WaitIO()`, `FreeVec()`.

### 2. Waiting for a Signal That Is Already Spent

```c fragment
/* WRONG: excerpt */
IExec->SendIO((struct IORequest *)io);
IExec->Wait(1UL << port->mp_SigBit);
IExec->WaitIO((struct IORequest *)io);
```

`WaitIO()` on a finished request takes it from the port without touching the signal, so the bit of an earlier request may still be set and `Wait()` returns early. If several requests share the port, the signal may also belong to another one. Treat the signal as a hint and test the state in a loop, as `DoIOTimeout()` does, and clear stale bits with `SetSignal()` before sending.[^calls]

### 3. Asking `CheckIO()` Whether a Request Is in Flight

The autodoc warns that `CheckIO()` reports a request that was never started as still in progress. On running systems a fresh request from `AllocSysObject()` is reported as finished, because it already has the type `NT_REPLYMSG`. So the answer depends on how the memory was initialized. (The autodoc of `DoIO()` even calls it illegal to start a request of type `NT_REPLYMSG`. In practice every fresh and every finished request has this type, and reusing one after `WaitIO()` works.)[^checkio]

Keep a flag "I have sent this", and abort and wait only for requests that carry it.

### 4. One Request, Two Commands

Reusing a request before `WaitIO()` relinks a node that is still in a list. The damage appears later, in an unrelated `GetMsg()`. Use one request per command in flight, made with `ASOIOR_Duplicate`, and close the device once, with the original.

### 5. Closing With Requests in Flight

`CloseDevice()` does not wait for them, and the device may be expunged while its task holds your request. Wait for every request, then close.

## What 3.x and Linux Programmers Get Wrong

- **`DEV_BEGINIO` is not the way in.** `exec/io.h` still defines the offsets −30 and −36, but they describe the 68k jump table. PowerPC code calls `IExec->BeginIO()`, which has been part of exec since V50; before, it was in a link library.
- **`CreateIORequest()` and `CreateMsgPort()` are deprecated** in `interfaces/exec.h`. Use `AllocSysObject()`.
- **There is no page cache behind a device.** `CMD_READ` always goes to the driver. Caching is the matter of diskcache.library and the file systems.
- **`SendIO()` is not a non-blocking read.** There is no "would block" result. The operation is always started, and completes later.
- **Several requests do not mean parallel execution.** The SATA driver takes the four requests of the opening one after the other.
- **Any program may open the disk.** Exec has no permission check, and a raw write goes past every file system.

One question stays open: which devices accept `SendIO()` from an interrupt. `timer.device` does, says its autodoc under `TR_ADDREQUEST`. For the drivers of disks, input and USB we found no statement in either direction.

## References

- SDK 54.25: `exec/io.h`, `exec/devices.h`, `exec/interfaces.h`, `exec/errors.h`, `devices/newstyle.h`, `interfaces/exec.h`
- `exec.doc`: `OpenDevice`, `DoIO`, `SendIO`, `BeginIO`, `CheckIO`, `WaitIO`, `AbortIO`, `AllocSysObject`, `StartDMA`, `GetDMAList`

## See Also

- [Block Storage](block_storage.md)
- [Driver Models by Device Class](../14_driver_development/driver_models.md)
- [Exec Device Skeleton](../14_driver_development/exec_device_skeleton.md)
- [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md)
- [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md)
- [AHI Audio](ahi_audio.md)

[^abort]: Order, error codes and the transferred data observed on the emulated X5000 with p5020sata.device 54.69 and exec 53.89; so was the aborted timer request. That a freed buffer would be overwritten is our conclusion, we did not try it.
[^request]: Structure from `exec/io.h`. The duty to set `mn_Length` is in `exec.doc/OpenDevice`, `ASOIOR_Duplicate` in `exec.doc/AllocSysObject`. That `AllocSysObject()` fills the length was seen on the emulated X5000.
[^calls]: `exec.doc` under `DoIO`, `SendIO`, `BeginIO` and `WaitIO`; the method of the device in `exec/interfaces.h`.
[^quick]: The division of commands was read in the disassembly of `BeginIO` in p5020sata.device 54.69; flags, types, signals and times come from the emulated X5000.
[^devices]: Every device was opened and queried on the emulated X5000 with FE Update 1, only `usbsys.device` 53.22 comes from a different installation. `ahi.device` and `console.device` were opened with unit −1, which gives access without a real unit. `__device` was 100 bytes long on each of them.
[^nsd]: `devices/newstyle.h`. The answers were measured on the emulated X5000; all devices of the table set `io_Actual` and `SizeAvailable` to 16. The meaning of 0x1d and 0x1e was read in the driver code of p5020sata.device 54.69. `USBERR_BADARGS` is defined in `usb/system.h`. The 128 spare bytes are advice from `exec.doc/OpenDevice`.
[^align]: Disassembly of p5020sata.device 54.69. A test with buffers at offsets of 4, 8, 16, 32 and 64 bytes showed direct DMA only for the last one.
[^errors]: Names from `exec/errors.h`. Observed on the emulated X5000: −1 for unit 1 without a drive, −3 for `TD_EJECT`, −4 for a read of 1000 bytes, and the stale `io_Actual`.
[^example]: The output comes from the emulated X5000. The program also ran on an emulated Pegasos II and Sam460ex (`peg2ide.device`, `sii3112ide.device` 53.22) and on an emulated Classic Amiga (`cybppc.device` 53.2).
[^checkio]: `exec.doc/CheckIO` and `exec.doc/DoIO`; tried with exec 53.89, 54.30 and 54.57.
