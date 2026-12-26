[← Home](../README.md) · [Driver Development](README.md)

# Exec Device Skeleton — `__device` Interface, Unit Task, Abort, Unload

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 Final Edition; the example was built with GCC 11 and run on an emulated X5000 with kernel 53.89

## Overview

An Exec device is a module that carries out commands for other programs. They open it by name, send it I/O requests such as "read 512 bytes", and get each request back when it is done. Drivers for disks, network cards and serial ports have this form, but also services without hardware such as `timer.device`. This guide shows how to write one. It prints a complete device, `kbsampler.device`, that you can compile, try, and use as the frame for your own driver.

If you have written a library, you know most of it already: a device is a library with two more functions. `BeginIO()` receives a request, and `AbortIO()` asks to end one early. That part is quickly written. The hard part is what the two functions promise:

- `BeginIO()` may be called from an interrupt and must not wait.
- `AbortIO()` may arrive while the hardware is working on the request, while the request waits in a queue, or a moment after it has completed.
- `Close()` must not return before the last instruction of the device's own task has run, because the next step may be to unload the code.

`kbsampler.device` handles all of these cases, and a test program provokes them. Its "hardware" is a timer: a read takes 100 ms and then delivers a pattern. Everything around it is what a driver for a real card needs. The [PCI guide](pci_drivers.md) supplies the other half.

---

## When to Write a Device, and When Not

| Situation | Write |
|---|---|
| Several tasks share one piece of hardware | a device: its queue puts their requests in order |
| Operations take long, and callers want to go on or to abort | a device: requests are asynchronous by nature |
| Existing software expects the commands of a class, e.g. trackdisk or SANA-II | a device with exactly these commands |
| The callers want functions with several arguments and results | a [library](../04_executables/writing_a_library.md), or a device with a `main` interface |
| One program uses the hardware alone | no module; put the code into the program |
| Sound, graphics or a USB gadget | not a device, see [Driver Models](driver_models.md) |

---

## Prerequisites

- [Writing a Library](../04_executables/writing_a_library.md): resident tag, `CLT_` tags and the manager interface are the same and are not explained again here
- The life cycle of an IORequest as the caller sees it, described in [The Device Model](../09_devices/device_model.md): `OpenDevice()`, `DoIO()` or `SendIO()` with `WaitIO()`, `CloseDevice()`
- The SDK compiler

---

## Steps

### Step 1: Decide Who Runs What

```mermaid
flowchart LR
    subgraph Caller["Caller's task or interrupt"]
        B["BeginIO"]
        A["AbortIO"]
    end
    subgraph Unit["Unit task"]
        P["Private list"] --> C["Current request"]
    end
    B -->|"fast command"| R["Finish at once"]
    B -->|"slow command: PutMsg"| Q["Unit message port"]
    Q --> P
    A -->|"mark and signal"| Unit
    C -->|"start, wait"| H["Hardware"]
    C -->|"ReplyMsg"| RP["Caller's reply port"]
```

The unit task owns the hardware and all pending requests. `BeginIO()` only puts a request into the port, and `AbortIO()` only leaves a note. No other code touches the queue, so no lock is needed for it.

The alternative without a task is a queue that `BeginIO()` and the interrupt server share, protected by `Disable()`. It saves two task switches per request. It is the right design for a device whose operations are short, and the wrong one as soon as the driver must wait for a reset or retry after an error, because neither side can wait.

### Step 2: Export `__device` Instead of `__library`

Exec creates devices and libraries with the same function, and three things tell the modules apart:[^create]

| | Library | Device |
|---|---|---|
| Resident `rt_Type` and `ln_Type` | `NT_LIBRARY` | `NT_DEVICE` |
| Name of the manager interface | `__library` | `__device` |
| Vectors | 8 | the same 8, then `BeginIO`, `AbortIO` |

The order of the vectors must match `struct DeviceManagerInterface`. No type check protects the table: it is an array of `APTR`, and a missing entry shifts everything after it.

`Open()` returns nothing. The result goes to `ior->io_Error`, and the header notes that earlier releases of the file declared a return value, "which was/is wrong".

### Step 3: Open and Close

`Open()` checks, in this order:

1. **The size of the request.** `io_Message.mn_Length` tells how large the caller's structure is. New devices should refuse a request that is too small.
2. **The unit number.**
3. **The unit's task.** The first opener starts it and waits until it is ready or has failed.

The fourth argument, `flags`, is the last argument of the caller's `OpenDevice()`. Exec passes it on unchanged, and its bits are defined by the device class, not by exec: SANA-II has `SANA2OPF_MINE` for exclusive use of a unit and `SANA2OPF_PROM` for promiscuous mode, trackdisk has `TDF_ALLOW_NON_3_5`. The skeleton defines none, so its listing marks the argument as unused. A device of a class with an exclusive flag checks it at this point, under the mutex: it refuses with `IOERR_UNITBUSY` when the caller wants a unit alone that is already open, and when an earlier opener has it alone.[^flags]

While `Open()` waits, other tasks run, and one of them may open the same unit. So a mutex in the device base serializes them. The open count of the device is raised before *any* wait, also before the wait for the mutex. Otherwise a closer that holds the mutex could bring the count to 0 and expunge the device, and the mutex with it, while the next opener waits for that mutex. For the same reason `Close()` lowers the count last, after it has released the mutex. Do not count on exec for protection here: kernel 53.89 calls `Open()` and `Close()` without `Forbid()`.[^open]

A gap of a few instructions remains. If the last `Close()` returns `NULL` because no expunge was requested yet, a `RemDevice()` of another task may run after the final `Permit()` and before the function has returned. A device cannot close this gap alone, because the return instruction is part of its own code.

Seen from exec, the module passes through four states. Two counters and one flag decide between them: the open count of the device, the open count of each unit, and `LIBF_DELEXP`, the note that an expunge was asked for while somebody had the device open.

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Loaded: first OpenDevice()
    Loaded --> Open: Open()
    Open --> Loaded: last Close()
    Open --> Marked: Expunge() is refused
    Marked --> Open: new Open()
    Marked --> [*]: last Close() expunges
    Loaded --> [*]: Expunge()
```

*"Loaded": the open count is 0, and the device stays in memory until somebody asks for an expunge; in the test below `RemDevice()` does. "Marked": the open count is above 0 and `LIBF_DELEXP` is set. A new `Open()` clears the flag again.*

`Close()` clears `io_Device` and `io_Unit`. A request that is used after its close then stops with a null pointer instead of corrupting a unit that belongs to others. The last closer ends the task and waits for its end.

### Step 4: End a Task Safely

A task cannot tell "I have ended"; it can only tell "I am about to". If the closer were to run between the signal and the last instruction, and unloaded the code, the task would return into freed memory. `Forbid()` closes this hole:

```c fragment
IExec->Forbid();
u->state = UNIT_GONE;
IExec->Signal(u->waiter, SIGF_SINGLE);
/* return: Exec removes the task, and only then the Forbid() ends */
```

The waiting side loops on `state`, because `SIGF_SINGLE` is also used by the system for short waits and may arrive for another reason.

The whole life of a unit task, from the first open to the last close, with the two handshakes:

```mermaid
sequenceDiagram
    participant O as Opener
    participant D as Open() and Close()
    participant U as Unit task
    O->>D: OpenDevice(), the first for this unit
    D->>D: Forbid, lib_OpenCnt + 1, Permit
    D->>D: MutexObtain
    D->>U: CreateTaskTags(), state STARTING
    activate U
    Note over D: Wait(SIGF_SINGLE) while<br/>the state is STARTING
    U->>U: opens timer.device, sets up its port
    U-->>D: state RUNNING, Signal
    D->>D: unit_OpenCnt + 1, MutexRelease
    D-->>O: io_Error 0
    Note over O,U: requests
    O->>D: CloseDevice(), the last for this unit
    D->>D: MutexObtain, clear io_Device and io_Unit
    D->>U: quit, Signal
    Note over D: Wait(SIGF_SINGLE) while<br/>the state is RUNNING
    U->>U: closes the timer, frees port and request
    U-->>D: Forbid, state GONE, Signal
    Note over D,U: the task returns: exec removes it,<br/>and only then the Forbid ends
    deactivate U
    D->>D: MutexRelease
    D->>D: Forbid, lib_OpenCnt - 1, Expunge if asked for, Permit
    D-->>O: segment list or NULL
```

*The open count goes up before the first wait and down after the last one. In between, the closer cannot run before the task has left the code, because the task's `Forbid()` ends only with the task.*

### Step 5: BeginIO

```mermaid
stateDiagram-v2
    [*] --> Idle: OpenDevice
    Idle --> Port: slow command, PutMsg
    Idle --> Done: fast command
    Port --> Pending: unit task collects
    Pending --> Current: hardware is free
    Current --> Done: completed
    Pending --> Done: aborted
    Current --> Done: hardware stopped
    Done --> Idle: WaitIO
```

A command can end in two ways. If it is **finished at once** and the caller had set `IOF_QUICK`, leave the flag set and do *not* reply; if the flag was clear, call `ReplyMsg()`. If it is **queued**, clear `IOF_QUICK` *before* `PutMsg()`. After `PutMsg()` the request belongs to the unit task and may already be finished, so do not read or write it again.

`DoIO()` sets the quick flag and skips the wait when it is still set on return. `SendIO()` clears it. So the flag is a question from the caller and an answer from the device, in the same bit.[^calls]

Set `io_Error` and `io_Actual` for every command, including those that fail. A caller that reuses a request otherwise sees the values of the one before.

### Step 6: AbortIO

`AbortIO()` must first find out if the request is still under way. Its `ln_Type` tells: `PutMsg()` sets `NT_MESSAGE`, `ReplyMsg()` sets `NT_REPLYMSG`. The skeleton then stores `IOERR_ABORTED` in `io_Error` and signals the unit task. The task finds the mark wherever the request is, in its list or in the hardware.

Between the check and the mark the request could complete. `Forbid()` around both, and around the completion in the unit task, closes this gap. It lasts a few instructions on each side.

```mermaid
sequenceDiagram
    participant C as Caller
    participant B as BeginIO() and AbortIO()
    participant U as Unit task
    participant H as Hardware,<br/>here the timer
    C->>B: SendIO(CMD_READ)
    B->>U: clear IOF_QUICK, PutMsg(): ln_Type is NT_MESSAGE
    B-->>C: returns at once
    U->>U: GetMsg(), private list
    U->>H: start: 100 ms
    alt the hardware finishes
        H-->>U: signal
        U->>U: Forbid, fill the buffer, ReplyMsg(), Permit
    else the caller aborts first
        C->>B: AbortIO()
        B->>U: Forbid, NT_MESSAGE? then io_Error = IOERR_ABORTED, Signal, Permit
        U->>H: stop
        U->>U: Forbid, ReplyMsg(), Permit
    end
    U-->>C: request in the reply port: ln_Type is NT_REPLYMSG
    C->>C: WaitIO()
    Note over C,B: an AbortIO() from here on finds<br/>NT_REPLYMSG and does nothing
```

*Both functions of the left lifeline run in the caller's task and never wait. Only the unit task replies, so a request is replied exactly once whichever side is faster.*

`AbortIO()` does not wait, and the caller must still call `WaitIO()`. A device that ignores `AbortIO()` is legal, but then the `WaitIO()` that a program needs before `CloseDevice()` takes as long as the hardware likes, also after Ctrl-C.

### Step 7: Build

```sh
ppc-amigaos-gcc -mcrt=newlib -std=gnu99 -O2 -Wall -Wextra -nostartfiles \
    -o kbsampler.device kbsampler.c
```

`OpenDevice()` accepts a full path, so the file can be tested from `RAM:` and need not be in `DEVS:`.

---

## Complete Example: The Device

```c
#include <exec/exec.h>
#include <exec/exectags.h>
#include <exec/interfaces.h>
#include <exec/resident.h>
#include <devices/newstyle.h>
#include <devices/timer.h>
#include <dos/dos.h>
#include <interfaces/exec.h>
#include <stddef.h>

#define DEVNAME  "kbsampler.device"
#define VERSION  1
#define REVISION 0
#define VSTRING  DEVNAME " 1.0 (22.12.2026)"
#define NUMUNITS 2

enum { UNIT_STARTING, UNIT_RUNNING, UNIT_GONE };

struct SamplerBase;

struct SamplerUnit
{
    struct Unit         unit;        /* must be first: io_Unit points here */
    struct SamplerBase *base;
    struct Task        *task;
    struct Task        *waiter;      /* task that starts or stops the unit */
    volatile uint32     state;       /* one of the values above */
    volatile BOOL       quit;
    volatile uint8      seed;        /* first sample, set with CMD_WRITE */
};

struct SamplerBase
{
    struct Device      dev;          /* must be first */
    BPTR               segList;
    struct ExecIFace  *IExec;
    APTR               mutex;        /* serializes Open() and Close() */
    struct SamplerUnit units[NUMUNITS];
};

int32 _start(STRPTR args UNUSED, int32 len UNUSED, struct ExecBase *sysBase UNUSED)
{
    return RETURN_FAIL;              /* somebody ran the file in a shell */
}

/* ---- the unit task: owner of the "hardware" ---- */

static void reply(struct ExecIFace *IExec, struct IOStdReq *io)
{
    IExec->ReplyMsg(&io->io_Message);
}

static void fill(struct SamplerUnit *u, struct IOStdReq *io)
{
    uint8 *dst = io->io_Data;
    uint32 i;

    for (i = 0; i < io->io_Length; i++)
        dst[i] = (uint8)(u->seed + i);
    io->io_Actual = io->io_Length;
}

static void unit_loop(struct SamplerUnit *u, struct ExecIFace *IExec, struct TimeRequest *tr)
{
    struct MsgPort  *port    = &u->unit.unit_MsgPort;
    struct IOStdReq *current = NULL;
    struct List      pending;
    uint32 portMask  = 1UL << port->mp_SigBit;
    uint32 timerMask = 1UL << tr->Request.io_Message.mn_ReplyPort->mp_SigBit;

    IExec->NewList(&pending);
    while (!u->quit)
    {
        struct Message *msg;
        struct Node *node, *next;

        IExec->Wait(portMask | timerMask | SIGBREAKF_CTRL_C);

        while ((msg = IExec->GetMsg(port)) != NULL)
            IExec->AddTail(&pending, &msg->mn_Node);

        /* requests that AbortIO() has marked while they waited */
        for (node = IExec->GetHead(&pending); node != NULL; node = next)
        {
            struct IOStdReq *io = (struct IOStdReq *)node;
            next = IExec->GetSucc(node);
            if (io->io_Error == IOERR_ABORTED)
            {
                IExec->Remove(node);
                reply(IExec, io);
            }
        }

        if (current != NULL)
        {
            BOOL done = (IExec->CheckIO((struct IORequest *)tr) != NULL);
            if (!done && current->io_Error == IOERR_ABORTED)
            {
                IExec->AbortIO((struct IORequest *)tr);    /* stop the hardware */
                done = TRUE;
            }
            if (done)
            {
                IExec->WaitIO((struct IORequest *)tr);
                IExec->Forbid();     /* AbortIO() must not run in between */
                if (current->io_Error != IOERR_ABORTED)
                    fill(u, current);
                reply(IExec, current);
                IExec->Permit();
                current = NULL;
            }
        }

        if (current == NULL &&
            (current = (struct IOStdReq *)IExec->RemHead(&pending)) != NULL)
        {
            tr->Request.io_Command = TR_ADDREQUEST;        /* start the hardware */
            tr->Time.Seconds       = 0;
            tr->Time.Microseconds  = 100000;
            IExec->SendIO((struct IORequest *)tr);
        }
    }
}

static void unit_task(struct SamplerUnit *u)
{
    struct ExecIFace   *IExec = u->base->IExec;
    struct MsgPort     *port  = &u->unit.unit_MsgPort;
    struct MsgPort     *tport = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);
    struct TimeRequest *tr    = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
        ASOIOR_Size, sizeof(struct TimeRequest), ASOIOR_ReplyPort, tport, TAG_DONE);
    int8 sig = IExec->AllocSignal(-1);

    if (tr != NULL && sig != -1 &&
        IExec->OpenDevice("timer.device", UNIT_MICROHZ, (struct IORequest *)tr, 0) == 0)
    {
        port->mp_Node.ln_Type = NT_MSGPORT;
        port->mp_Flags   = PA_SIGNAL;
        port->mp_SigBit  = sig;
        port->mp_SigTask = IExec->FindTask(NULL);
        IExec->NewList(&port->mp_MsgList);

        u->state = UNIT_RUNNING;
        IExec->Signal(u->waiter, SIGF_SINGLE);
        unit_loop(u, IExec, tr);
        IExec->CloseDevice((struct IORequest *)tr);
    }
    if (sig != -1)
        IExec->FreeSignal(sig);
    IExec->FreeSysObject(ASOT_IOREQUEST, tr);
    IExec->FreeSysObject(ASOT_PORT, tport);

    /* Nobody may unload the code before this task has left it. The
       Forbid() ends when Exec removes the task. */
    IExec->Forbid();
    u->state = UNIT_GONE;
    IExec->Signal(u->waiter, SIGF_SINGLE);
}

/* ---- starting and stopping a unit, called with the mutex held ---- */

/* SIGF_SINGLE may arrive for other reasons, so the state decides. */
static void unit_wait(struct ExecIFace *IExec, struct SamplerUnit *u, uint32 oldState)
{
    while (u->state == oldState)
        IExec->Wait(SIGF_SINGLE);
}

static BOOL unit_start(struct SamplerBase *base, struct SamplerUnit *u)
{
    struct ExecIFace *IExec = base->IExec;

    u->base   = base;
    u->quit   = FALSE;
    u->state  = UNIT_STARTING;
    u->waiter = IExec->FindTask(NULL);
    u->task   = IExec->CreateTaskTags(DEVNAME " unit", 10, unit_task, 16384,
        AT_Param1, u, TAG_DONE);
    if (u->task == NULL)
        return FALSE;
    unit_wait(IExec, u, UNIT_STARTING);
    return u->state == UNIT_RUNNING;
}

static void unit_stop(struct SamplerBase *base, struct SamplerUnit *u)
{
    struct ExecIFace *IExec = base->IExec;

    u->waiter = IExec->FindTask(NULL);
    u->quit   = TRUE;
    IExec->Signal(u->task, SIGBREAKF_CTRL_C);
    unit_wait(IExec, u, UNIT_RUNNING);
}

/* ---- the "__device" manager interface ---- */

static uint32 iface_Obtain(struct Interface *Self)
{
    return ++Self->Data.RefCount;
}

static uint32 iface_Release(struct Interface *Self)
{
    return --Self->Data.RefCount;
}

static APTR dev_Expunge(struct DeviceManagerInterface *Self)
{
    struct SamplerBase *base = (struct SamplerBase *)Self->Data.LibBase;
    struct ExecIFace *IExec = base->IExec;
    struct Library *lib = &base->dev.dd_Library;
    APTR seglist = (APTR)base->segList;

    if (lib->lib_OpenCnt > 0)
    {
        lib->lib_Flags |= LIBF_DELEXP;
        return NULL;
    }
    IExec->Remove(&lib->lib_Node);
    IExec->FreeSysObject(ASOT_MUTEX, base->mutex);
    IExec->DeleteLibrary(lib);
    return seglist;
}

static VOID dev_Open(struct DeviceManagerInterface *Self, struct IORequest *ior,
                     uint32 unitNum, uint32 flags UNUSED)
{
    struct SamplerBase *base = (struct SamplerBase *)Self->Data.LibBase;
    struct ExecIFace *IExec = base->IExec;
    struct SamplerUnit *u;

    ior->io_Error = IOERR_OPENFAIL;
    if (ior->io_Message.mn_Length < sizeof(struct IOStdReq) || unitNum >= NUMUNITS)
        return;

    IExec->Forbid();
    base->dev.dd_Library.lib_OpenCnt++;    /* keeps Expunge away while we wait, */
    IExec->Permit();                       /* also while we wait for the mutex */
    IExec->MutexObtain(base->mutex);
    u = &base->units[unitNum];
    if (u->unit.unit_OpenCnt > 0 || unit_start(base, u))
    {
        u->unit.unit_OpenCnt++;
        base->dev.dd_Library.lib_Flags &= ~LIBF_DELEXP;
        ior->io_Unit  = &u->unit;
        ior->io_Error = IOERR_SUCCESS;
        ior->io_Message.mn_Node.ln_Type = NT_REPLYMSG;   /* "not in use" */
    }
    IExec->MutexRelease(base->mutex);
    if (ior->io_Error != IOERR_SUCCESS)
    {
        IExec->Forbid();
        base->dev.dd_Library.lib_OpenCnt--;
        IExec->Permit();
    }
}

static APTR dev_Close(struct DeviceManagerInterface *Self, struct IORequest *ior)
{
    struct SamplerBase *base = (struct SamplerBase *)Self->Data.LibBase;
    struct ExecIFace *IExec = base->IExec;
    struct SamplerUnit *u = (struct SamplerUnit *)ior->io_Unit;
    struct Library *lib = &base->dev.dd_Library;
    APTR seglist = NULL;

    IExec->MutexObtain(base->mutex);
    ior->io_Device = NULL;                 /* catches use after close */
    ior->io_Unit   = NULL;
    if (--u->unit.unit_OpenCnt == 0)
        unit_stop(base, u);
    IExec->MutexRelease(base->mutex);

    /* Last: from here on an expunge may free the base and the mutex. */
    IExec->Forbid();
    if (--lib->lib_OpenCnt == 0 && (lib->lib_Flags & LIBF_DELEXP))
        seglist = dev_Expunge(Self);
    IExec->Permit();
    return seglist;
}

static const uint16 commands[] = { CMD_READ, CMD_WRITE, NSCMD_DEVICEQUERY, 0 };

/* Runs in the caller's task, possibly in an interrupt. Must not wait. */
static VOID dev_BeginIO(struct DeviceManagerInterface *Self, struct IORequest *ior)
{
    struct ExecIFace *IExec = ((struct SamplerBase *)Self->Data.LibBase)->IExec;
    struct SamplerUnit *u = (struct SamplerUnit *)ior->io_Unit;
    struct IOStdReq *io = (struct IOStdReq *)ior;

    io->io_Error  = IOERR_SUCCESS;
    io->io_Actual = 0;
    switch (io->io_Command)
    {
        case CMD_READ:                     /* slow: needs the hardware */
            io->io_Flags &= ~IOF_QUICK;
            IExec->PutMsg(&u->unit.unit_MsgPort, &io->io_Message);
            return;                        /* do not touch io any more */

        case CMD_WRITE:                    /* fast: one byte */
            if (io->io_Length == 1)
            {
                u->seed = *(uint8 *)io->io_Data;
                io->io_Actual = 1;
            }
            else
                io->io_Error = IOERR_BADLENGTH;
            break;

        case NSCMD_DEVICEQUERY:
        {
            struct NSDeviceQueryResult *q = io->io_Data;
            if (io->io_Length < sizeof(*q))
            {
                io->io_Error = IOERR_BADLENGTH;
                break;
            }
            q->SizeAvailable     = sizeof(*q);
            q->DeviceType        = NSDEVTYPE_UNKNOWN;
            q->DeviceSubType     = 0;
            q->SupportedCommands = (uint16 *)commands;
            io->io_Actual        = sizeof(*q);
            break;
        }
        default:
            io->io_Error = IOERR_NOCMD;
            break;
    }
    if (!(io->io_Flags & IOF_QUICK))
        IExec->ReplyMsg(&io->io_Message);
}

static VOID dev_AbortIO(struct DeviceManagerInterface *Self, struct IORequest *ior)
{
    struct ExecIFace *IExec = ((struct SamplerBase *)Self->Data.LibBase)->IExec;
    struct SamplerUnit *u = (struct SamplerUnit *)ior->io_Unit;

    IExec->Forbid();
    if (ior->io_Message.mn_Node.ln_Type == NT_MESSAGE)     /* still in flight */
    {
        ior->io_Error = IOERR_ABORTED;
        IExec->Signal(u->task, SIGBREAKF_CTRL_C);
    }
    IExec->Permit();
}

static struct Library *dev_Init(struct Library *lib, APTR seglist, struct Interface *exec)
{
    struct SamplerBase *base = (struct SamplerBase *)lib;
    struct ExecIFace *IExec = (struct ExecIFace *)exec;

    lib->lib_Node.ln_Type = NT_DEVICE;
    lib->lib_Node.ln_Pri  = 0;
    lib->lib_Node.ln_Name = (STRPTR)DEVNAME;
    lib->lib_Flags        = LIBF_SUMUSED | LIBF_CHANGED;
    lib->lib_Version      = VERSION;
    lib->lib_Revision     = REVISION;
    lib->lib_IdString     = (APTR)VSTRING;

    base->segList = (BPTR)seglist;
    base->IExec   = IExec;
    base->mutex   = IExec->AllocSysObjectTags(ASOT_MUTEX, TAG_DONE);
    if (base->mutex == NULL)               /* also: return NULL without hardware */
    {
        IExec->DeleteLibrary(lib);
        return NULL;
    }
    return lib;
}

/* ---- tables ---- */

static const APTR manager_vectors[] =
{
    iface_Obtain, iface_Release, NULL, NULL,
    dev_Open, dev_Close, dev_Expunge, NULL,
    dev_BeginIO, dev_AbortIO,
    (APTR)-1
};

static const struct TagItem manager_tags[] =
{
    { MIT_Name,        (uint32)"__device" },
    { MIT_VectorTable, (uint32)manager_vectors },
    { MIT_Version,     1 },
    { TAG_DONE,        0 }
};

static const struct TagItem *const interfaces[] = { manager_tags, NULL };

static const struct TagItem dev_tags[] =
{
    { CLT_DataSize,      sizeof(struct SamplerBase) },
    { CLT_InitFunc,      (uint32)dev_Init },
    { CLT_Interfaces,    (uint32)interfaces },
    { CLT_NoLegacyIFace, TRUE },
    { TAG_DONE,          0 }
};

static const struct Resident dev_res USED =
{
    RTC_MATCHWORD,
    (struct Resident *)&dev_res,
    (APTR)(&dev_res + 1),
    RTF_NATIVE | RTF_AUTOINIT,
    VERSION,
    NT_DEVICE,
    0,
    DEVNAME,
    "\0$VER: " VSTRING "\r\n" + 7,
    (APTR)dev_tags
};
```

---

## Complete Example: The Test

```c
#include <exec/exec.h>
#include <exec/execbase.h>
#include <devices/newstyle.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <stdio.h>

static void show(const char *what, struct IOStdReq *io)
{
    printf("%-22s error %3d, actual %lu, quick %s\n", what, io->io_Error,
           io->io_Actual, (io->io_Flags & IOF_QUICK) ? "yes" : "no");
}

int main(int argc, char **argv)
{
    CONST_STRPTR name = (argc > 1) ? argv[1] : "RAM:kbsampler.device";
    struct MsgPort *port = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);
    struct IOStdReq *a = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
        ASOIOR_Size, sizeof(struct IOStdReq), ASOIOR_ReplyPort, port, TAG_DONE);
    int rc = 20;

    if (a != NULL && IExec->OpenDevice(name, 0, (struct IORequest *)a, 0) == 0)
    {
        struct Device *dev = a->io_Device;
        struct NSDeviceQueryResult q = { 0 };
        uint8 seed = 0x40, buf[8] = { 0 }, buf2[8] = { 0 };

        printf("opened %s", (char *)dev->dd_Library.lib_IdString);
        printf(", open count %u\n", dev->dd_Library.lib_OpenCnt);

        a->io_Command = NSCMD_DEVICEQUERY;
        a->io_Data    = &q;
        a->io_Length  = sizeof(q);
        IExec->DoIO((struct IORequest *)a);
        show("query (DoIO)", a);

        a->io_Command = CMD_WRITE;
        a->io_Data    = &seed;
        a->io_Length  = 1;
        IExec->SendIO((struct IORequest *)a);
        IExec->WaitIO((struct IORequest *)a);
        show("write (SendIO)", a);

        a->io_Command = CMD_READ;
        a->io_Data    = buf;
        a->io_Length  = sizeof(buf);
        IExec->DoIO((struct IORequest *)a);
        show("read (DoIO)", a);
        printf("  data %02X %02X %02X ... %02X\n", buf[0], buf[1], buf[2], buf[7]);

        a->io_Command = 999;
        IExec->DoIO((struct IORequest *)a);
        show("command 999", a);

        /* Two requests at once: the first runs, the second waits.
           Abort the second, then the first. */
        a->io_Command = CMD_READ;
        struct IOStdReq *b = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
            ASOIOR_Duplicate, a, TAG_DONE);
        if (b != NULL)
        {
            b->io_Data = buf2;
            IExec->SendIO((struct IORequest *)a);
            IExec->SendIO((struct IORequest *)b);
            IDOS->Delay(1);
            IExec->AbortIO((struct IORequest *)b);
            IExec->WaitIO((struct IORequest *)b);
            show("queued, aborted", b);
            printf("  first one is still %s\n",
                   IExec->CheckIO((struct IORequest *)a) ? "DONE" : "running");
            IExec->AbortIO((struct IORequest *)a);
            IExec->WaitIO((struct IORequest *)a);
            show("running, aborted", a);
            IExec->AbortIO((struct IORequest *)a);     /* harmless: it is done */
            show("aborted after the end", a);
            IExec->FreeSysObject(ASOT_IOREQUEST, b);
        }

        IExec->CloseDevice((struct IORequest *)a);
        IExec->Forbid();                               /* unload the code */
        dev = (struct Device *)IExec->FindName(
            &((struct ExecBase *)SysBase)->DeviceList, "kbsampler.device");
        if (dev != NULL)
            IExec->RemDevice(dev);
        dev = (struct Device *)IExec->FindName(
            &((struct ExecBase *)SysBase)->DeviceList, "kbsampler.device");
        IExec->Permit();
        printf("after close: device %s, unit task %s\n",
               dev ? "in memory" : "gone",
               IExec->FindTask("kbsampler.device unit") ? "RUNNING" : "gone");
        rc = 0;
    }
    else
        printf("cannot open %s\n", name);

    IExec->FreeSysObject(ASOT_IOREQUEST, a);
    IExec->FreeSysObject(ASOT_PORT, port);
    return rc;
}
```

Its output on the emulated X5000:[^test]

```text
opened kbsampler.device 1.0 (22.12.2026), open count 1
query (DoIO)           error   0, actual 16, quick yes
write (SendIO)         error   0, actual 1, quick no
read (DoIO)            error   0, actual 8, quick no
  data 40 41 42 ... 47
command 999            error  -3, actual 0, quick yes
queued, aborted        error  -2, actual 0, quick no
  first one is still running
running, aborted       error  -2, actual 0, quick no
aborted after the end  error  -2, actual 0, quick no
after close: device gone, unit task gone
```

The immediate commands kept the quick flag under `DoIO()`, while the read lost it, because it was queued. Aborting the waiting request did not disturb the running one. And although the device was opened by its path, its name in the device list is `kbsampler.device` without the path. Check these three points in your own device.

Races do not show up in a single run, so two more programs tried to break it. One ran 300 rounds with two opens each, on one or both units, sent a request to each and aborted them at once in 285 rounds. In these the first request returned `IOERR_ABORTED`, in the other 15 it completed; there was no other result. In the other, three processes opened and closed unit 0 200 times each and called `RemDevice()` while they had it open. All 600 opens succeeded, and no unit task was left.

> [!WARNING]
> **Open point: a possible leak.** After the 300 rounds of the first program the free memory was 8 to 12 KiB lower than before, that is 27 to 40 bytes per round. The cause was not found. It can be a leak in the skeleton, a leak in the test program, or memory that the system keeps for later use. Two measurements would decide: the same loop against a system device such as `timer.device`, and the same loop with 3000 rounds, because a leak grows with the rounds and a cache does not. Until somebody has made them, do not take the skeleton as proven free of leaks.

---

## From the Skeleton to Hardware

| In the skeleton | In a driver |
|---|---|
| `TR_ADDREQUEST` starts the work | write the descriptor, ring the doorbell register |
| timer reply wakes the task | the interrupt server signals the task |
| `AbortIO()` on the timer | stop the DMA engine, wait until it is idle, `EndDMA()` |
| `fill()` | `EndDMA()`, check the status register |
| no time limit | keep the timer request as a watchdog beside the interrupt signal |
| `dev_Init()` allocates a mutex | find and lock the card; return `NULL` if there is none |
| one request at a time | as many as the hardware has slots |

With a card in place of the timer, a third party enters: the interrupt server. It does as little as possible, and the unit task remains the only owner of the request. What a server may call and which memory it may touch is in [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md#writing-an-interrupt-server); where its interrupt number comes from is in [Interrupts and Timers](../01_hardware/x5000/interrupts_and_timers.md).

```mermaid
sequenceDiagram
    participant C as Caller
    participant U as Unit task
    participant X as exec
    participant K as Card
    participant I as Interrupt server
    C->>U: request, through BeginIO() and the unit port
    U->>X: StartDMA(), GetDMAList()
    U->>K: write the descriptor, ring the doorbell register
    U->>X: SendIO() of the timer request: the watchdog
    Note over U,X: Wait(): interrupt signal,<br/>timer signal, port signal
    alt the card finishes
        K->>I: interrupt
        I->>K: read the status, remove the reason
        I->>U: Signal()
    else the watchdog fires, or AbortIO() has marked the request
        U->>K: stop the DMA engine, wait until it is idle
    end
    U->>X: EndDMA()
    U->>K: read the status register
    U-->>C: ReplyMsg()
```

*Every arrow of the table above has its place here. [PCI Drivers](pci_drivers.md) has the code for the three lifelines on the right.*

**Hardware search at init or at open?** Returning `NULL` from init when there is no card keeps the module out of memory, and `OpenDevice()` fails with `IOERR_OPENFAIL`. The AHI drivers work this way. The alternative is to load always and refuse in `Open()`; this fits a device with several cards, one unit each.

**Priority of the unit task.** The drivers of the X5000 use 12 for SATA, 15 for the USB controller and 20 for Ethernet. A task that only starts transfers can have a high priority. One that copies much data should stay at the level of the programs that wait for the data.

**A `main` interface.** When commands do not fit, add a second interface to the module as `timer.device` does. A program gets it with `IExec->GetInterface()` on `io_Device`. [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md) explains the versioning.

**A disk driver.** The commands, the geometry and the media change that the mounter and the file systems expect are in [Block Device Driver](block_device_driver.md), which builds on this skeleton. One line of the skeleton must go first: `dev_BeginIO()` clears `io_Actual` on entry, and a 64-bit disk command carries the upper half of its offset in that field ([pitfall 1 there](block_device_driver.md#1-the-cleared-upper-half)).

**In the Kickstart.** A driver that is needed for booting is started by exec before DOS exists. The skeleton uses no DOS function, so nothing in it forbids that, but we have not built this variant. What is known is in [As a Kickstart Module](#as-a-kickstart-module).

**68k programs.** Only a caller that is 68k code needs more than the skeleton has. Native callers reach a device through its `__device` interface alone: exec's `OpenDevice()`, `DoIO()`, `SendIO()` and `AbortIO()` call its methods. The [SANA-II example driver](../10_networking/sana2_example_driver.md) has the frame of this skeleton, without a 68k table, and the native Roadshow stack worked with it. The copy functions that Roadshow hands to a driver are 68k code, but there the driver calls them, not the other way round.

The skeleton passes no `CLT_Vector68K`. Exec then builds only the four default entries of the old jump table: Open, Close, Expunge and the reserved one. A 68k program that jumps to offset −30 of the device base, as `BeginIO()` of the 3.x link library amiga.lib does, finds no function there. So plan a 68k table if the device belongs to a class with old 68k clients that the user will still run: terminal programs for a serial device, a 68k TCP/IP stack or packet monitor for a SANA-II device, disk tools for a block device. The table has six entries in the order of the old offsets: Open (−6), Close (−12), Expunge (−18), reserved (−24), BeginIO (−30) and AbortIO (−36). Each is a stub that takes its arguments from the 68k registers and calls the native function. According to the autodoc, such a device also leaves out `CLT_NoLegacyIFace`. The format of the table, a stub in C and the ready-made standard stubs of the SDK for a device are in [A 68k Jump Table for a Native Library](../04_executables/library_68k_jump_table.md#a-device). We have not built a device with such a table. Whether a 68k program that uses only exec's `DoIO()` and `SendIO()`, and never jumps into the device itself, gets by without it follows from the autodoc but was not tested here.[^m68k]

---

## As a Kickstart Module

A Kickstart module is a file that the boot loader puts into memory before the kernel starts, so that it works before any disk can be read; a driver for the boot disk has to be one. **We never built the skeleton as a Kickstart module.** This section collects what the headers, the modules of a running X5000 and its boot log establish, and names what is open.[^kick]

**The file.** The loader takes ELF files and needs their relocations. The compiler driver passes `-q` to the linker by default, and `ppc-amigaos-strip --strip-debug` keeps the relocations, so the file from [step 7](#step-7-build) already has the required form ([ELF Executables](../04_executables/elf_executables.md), [Kicklayout and Loader](../02_boot/kicklayout_and_loader.md#4-the-stripped-module)). This is our conclusion from those two articles and not a test with a module of our own. The suffix `.kmod` is not required: the list of the X5000 contains `Kickstart/usbsys.device`.

**The resident tag.** A pass flag such as `RTF_COLDSTART` and a priority make exec start the module. The running system shows two forms, and the flags table in [Resident Modules](../02_boot/resident_modules.md#choosing-flags-and-priority-for-a-new-module) names only the pass flag of each:

| Form | `rt_Flags` | `rt_Init` | Seen on the X5000 | What exec does in the pass |
|---|---|---|---|---|
| the device's own tag | `RTF_AUTOINIT`, `RTF_NATIVE`, `RTF_COLDSTART` (0xA1), type `NT_DEVICE` | the `CLT_` tags | `keyboard.device` 45, `input.device` 40, `console.device` 5, `usbsys.device` −48 | creates the device from the tags, calls its init function and adds it to the device list |
| a launch tag | `RTF_NATIVE`, `RTF_COLDSTART` (0x21), type 0 | a function | `p5020sata.device launch` −46; this file has no tag named `p5020sata.device` in the list | calls the function, which has to create the device itself |

For the skeleton the first form is the smaller change: keep `RTF_AUTOINIT`, add the pass flag and set the priority.

```c fragment
    RTF_NATIVE | RTF_AUTOINIT | RTF_COLDSTART,   /* 0xA1, as keyboard.device has */
    VERSION,
    NT_DEVICE,
    -46,                                         /* a boot disk driver: after mounter.library at -45 */
```

The block is a fragment because it shows four lines of `dev_res`. A second tag is needed only when something must run that is not the creation of the device.

**Nobody opens the units.** In the first form exec calls `dev_Init()` and nothing else. No `Open()` follows, so no unit task starts. A driver that supplies boot disks has to start its units during the init and announce them before it returns; the SATA driver's launch function creates its two port tasks and detects the link before it returns, so an init function may wait at this point. How to announce a disk is in [The DOS Boot](../02_boot/dos_boot.md) and in [Block Device Driver](block_device_driver.md).

**What is different at that time.** dos.library does not exist yet (`OpenLibrary()` for it fails in the SATA driver's log), so there are no files, no preferences and no processes. Which value the init function receives as segment list, and whether such a device may ever be expunged, is not documented and was not tested here. Our advice is to refuse every expunge in this variant.

**The kicklayout.** Copy the file into the `Kickstart` drawer of the boot partition and add one line, `MODULE Kickstart/kbsampler.device`, to a **copy** of the configuration under a second `LABEL`; see [Adding a Second Configuration](../02_boot/kicklayout_and_loader.md#adding-a-second-configuration). The place in the list matters only among residents of equal priority.

**What the log should show, and the way back.** For a tag of the first form the debug kernel prints `Initializing native autoinit keyboard.device V53, priority 45` and later `keyboard.device V53 initialized`. If the boot stops in an init function, the last `Initializing` line names the module. The way back is the untouched configuration in the menu of amigaboot. Without a second configuration or a second bootable partition there is none, because the loader runs before any shell.

Still open, besides the two points above: whether one file can serve both from `DEVS:` and from the Kickstart, and whether the skeleton as printed starts cleanly with flags 0xA1. The same holds for a USB function driver in the Kickstart ([step 7 there](usb_function_driver.md#step-7-drivers-for-the-boot)).

---

## Best Practices

1. Let one task own the hardware and the queue; everybody else sends messages and signals.
2. Set `io_Error` and `io_Actual` for every command, also for those that fail.
3. Answer `NSCMD_DEVICEQUERY` with a list that names exactly what you support.
4. Clear `IOF_QUICK` before `PutMsg()`, and do not touch the request afterwards.
5. Reply exactly once, or not at all when the quick flag stays set.
6. Check `mn_Length` and the unit number in `Open()` before anything else.
7. Raise the open count before every wait in `Open()`, and lower it last in `Close()`.
8. End the unit task under `Forbid()`, so that the code can be unloaded.
9. Test with two requests at once, with aborts, and with an unload; races do not show in a single run.

---

## Troubleshooting

### `OpenDevice()` Returns −1 and Nothing Is in the Log

Check that the file is a device and not a library: `rt_Type` must be `NT_DEVICE` and the manager interface must be named `__device`. Then check `mn_Length` of the request. A request allocated without `ASOIOR_Size` can be smaller than `struct IOStdReq`.

### `DoIO()` Never Returns

The request was finished without a reply although `IOF_QUICK` was clear, or it was queued and the unit's port has no owner. `mp_SigTask`, `mp_SigBit` and `mp_Flags` must be set by the unit task itself, because a signal belongs to the task that allocated it.

### The Reply Port Contains the Same Request Twice

A command was finished with `ReplyMsg()` although the quick flag was still set. The caller continued at once, reused the request, and the old reply is still in the port.

### The Program Crashes Some Time After `CloseDevice()`

The unit task was still running when the code was unloaded. See step 4.

### The Second Open of a Unit Hangs

`unit_start()` waits for a task that ended before it reported. Every exit path of the unit task must set `state`.

---

## Pitfalls

### 1. Waiting in `BeginIO`

```c fragment
/* Wrong: may be called from an interrupt */
IExec->MutexObtain(base->mutex);
start_hardware(io);
IExec->MutexRelease(base->mutex);

/* Right: hand the request to the task that may wait */
io->io_Flags &= ~IOF_QUICK;
IExec->PutMsg(&u->unit.unit_MsgPort, &io->io_Message);
return;
```

Do not obtain a mutex or call `IDOS` in `BeginIO()`. The caller may be an interrupt, or a task in `Forbid()` that relies on not being interrupted. Only finish trivial commands there, and queue the rest.

### 2. The Late Flag

```c fragment
/* Wrong: the request may already be finished */
IExec->PutMsg(&u->unit.unit_MsgPort, &io->io_Message);
io->io_Flags &= ~IOF_QUICK;
```

A unit task with a higher priority runs inside `PutMsg()` and replies, the caller has not yet looked, and the flag is changed in a request that is already done. Prepare the request completely and then send it, as above.

### 3. The Foreign Hand in the Queue

```c fragment
/* Wrong, in AbortIO() */
IExec->Remove(&ior->io_Message.mn_Node);
IExec->ReplyMsg(&ior->io_Message);

/* Right: leave a note for the owner of the list */
ior->io_Error = IOERR_ABORTED;
IExec->Signal(u->task, SIGBREAKF_CTRL_C);
```

Do not `Remove()` the message, even when you find it in `unit_MsgPort`. The unit task may be about to take it, and a `PutMsg()` from an interrupt can change the list in the middle of the operation. The right version also needs the check and the `Forbid()` of [step 6](#step-6-abortio).

### 4. The Missing `IExec`

The module is linked with `-nostartfiles`, so there is no startup code that sets a global `IExec`. Keep the pointer from the init function in the base. In the skeleton each function takes it from there.

---

## Compared With Other Systems

| | AmigaOS 4 | AmigaOS 3.x | Linux character driver |
|---|---|---|---|
| Entry points | interface `__device`, C functions with `Self` | jump table at negative offsets, arguments in registers | `struct file_operations` |
| Start of a command | `BeginIO(Self, request)` | request in A1, base in A6 | `read()`, `write()`, `ioctl()` |
| Unit | third of four arguments of `Open()` | in a register | minor number |
| End of a command | `ReplyMsg()`, or the quick flag | the same | return from the call, or wake a wait queue |
| Work that waits | task of the unit | task of the unit | work queue or kernel thread |
| Protection against unloading | open count, `Expunge` refuses | the same | module reference count, kept by the kernel |

### Porting a 3.x Device

The functions keep their meaning; what changes is how they are called and a few duties:

| 3.x device | Native OS 4 device |
|---|---|
| Open: request in A1, unit in D0, flags in D1, base in A6 | `Open(Self, ior, unit, flags)`; no return value, the result goes to `ior->io_Error` |
| Close: request in A1; returns the segment list or 0 | `Close(Self, ior)`, returns the same |
| BeginIO and AbortIO: request in A1, base in A6 | `BeginIO(Self, ior)`, `AbortIO(Self, ior)`, both without a return value |
| base from A6 | `Self->Data.LibBase` |
| function table and `MakeLibrary()`, or an auto-init table | `CLT_` tags behind a resident with `RTF_NATIVE` and `RTF_AUTOINIT`; vectors in the order of `struct DeviceManagerInterface` |
| unit task from `CreateTask()` of amiga.lib or `AddTask()` | `IExec->CreateTaskTags()`; a process only if the unit needs dos.library |
| size of the request rarely checked | refuse a request whose `mn_Length` is too small |
| `NSCMD_DEVICEQUERY` optional | answer it; native callers ask it to learn the type and the commands |
| 68k callers jump into the base | only with a 68k table, see [68k programs](#from-the-skeleton-to-hardware) |

The rules for `BeginIO()` are the old ones: it may be called from an interrupt and must not wait. To *call* a device, `BeginIO()` is a function of exec since V50; before that it was part of the link library amiga.lib.[^compare]

---

## FAQ

**Must I implement `AbortIO()`?** The function must exist. A device that ignores it is legal, but its users then wait as long as the hardware likes.

**Can 68k programs use the device?** Not this one. [From the Skeleton to Hardware](#from-the-skeleton-to-hardware) says for which devices that matters and what the 68k table contains.

**Can it go into the Kickstart?** Probably, with one more flag in the resident tag, but we have not tried it: [As a Kickstart Module](#as-a-kickstart-module).

**Where does the file go?** To `DEVS:`, or anywhere if programs open it by a full path.

---

## References

- SDK 54.25: `exec/interfaces.h`, `exec/devices.h`, `exec/io.h`, `exec/errors.h`, `exec/exectags.h`, `devices/newstyle.h`, `devices/timer.h`; `exec.doc`

## See Also

- [Writing a library](../04_executables/writing_a_library.md): the common part of both module types
- [A 68k jump table for a native library](../04_executables/library_68k_jump_table.md): the table that 68k callers of a device need
- [PCI drivers](pci_drivers.md): what to put in place of the timer
- [Block device driver](block_device_driver.md): the disk commands on top of this skeleton
- [Interrupts and exceptions](../03_exec/interrupts_and_exceptions.md): rules for the interrupt server that wakes the unit task
- [Interrupts and timers](../01_hardware/x5000/interrupts_and_timers.md): interrupt numbers of the machines
- [Resident modules](../02_boot/resident_modules.md): flags and priorities of the modules in the Kickstart
- [Driver models by device class](driver_models.md): commands that each class expects
- [Device model](../09_devices/device_model.md): the same contract from the caller's side
- [Tasks and scheduling](../03_exec/tasks_and_scheduling.md): `Forbid()`, signals, priorities
- [Libraries and interfaces](../03_exec/libraries_and_interfaces.md): how the interface table is built

[^create]: `exec.doc/CreateLibrary`, also for `CLT_Vector68K`; the vectors and the quoted remark are in `exec/interfaces.h`.
[^flags]: `exec.doc/OpenDevice` for the argument; the bits are in `devices/sana2.h` and `devices/trackdisk.h`, the error code in `exec/errors.h`. Where to check it is our conclusion from the skeleton's code.
[^m68k]: `exec.doc/CreateLibrary` for the default vectors and the two tags; `DEV_BEGINIO` and `DEV_ABORTIO` in `exec/io.h` for the offsets; the amiga.lib function is described in the 3.x autodoc linked below. Roadshow with the example driver: emulated X5000, see that article. Which programs need the table is our conclusion.
[^kick]: Flags and types: `exec/resident.h` and the resident list of the emulated X5000 with FE Update 1, the same on the system with Update 2. Log lines: debug kernel 53.89 on that machine; the `launch` function logged `create_sata_port(0)` and `(1)`, two `AddTask` lines and the link state before `Init function of p5020sata.device launch V54 returned 0x00000001`. The device list of the same system contains `p5020sata.device` 54.69, so the function creates it; how, we did not examine.
[^open]: The advice on the size and the use of a full path are in `exec.doc/OpenDevice`. In both functions `tc_TDNestCnt` was −1 on the emulated X5000. The remaining gap is our conclusion from the code.
[^calls]: `exec.doc` under `DoIO`, `BeginIO` and `AbortIO`.
[^test]: All programs of this section ran on kernel 53.89. The priorities of the system's drivers below are from the task list of the same machine.
[^compare]: AmigaOS 3.x: [example device](http://amigadev.elowar.com/read/ADCD_2.1/Devices_Manual_guide/node0201.html) in *Amiga ROM Kernel Reference Manual: Devices* and [`BeginIO()`](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node0023.html) in the autodoc of amiga.lib. Linux: [VFS](https://docs.kernel.org/filesystems/vfs.html) for `struct file_operations`, [device numbers](https://docs.kernel.org/admin-guide/devices.html), [workqueue](https://docs.kernel.org/core-api/workqueue.html), [wait queues and the module count](https://docs.kernel.org/kernel-hacking/hacking.html), and [`char_dev.c`](https://github.com/torvalds/linux/blob/master/fs/char_dev.c), which counts the module at each open.
