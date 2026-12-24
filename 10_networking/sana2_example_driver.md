[← Home](../README.md) · [Networking](README.md)

# SANA-II Example Driver — softpeer.device, Build, Test, Troubleshooting

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 Final Edition with Roadshow (`bsdsocket.library` 4.307); the SANA-II part was built with GCC 11 and run on an emulated X5000 with kernel 53.89, before the two additions named in Step 1; the two other files are compiled only

## Overview

`softpeer.device` is an Ethernet driver for AmigaOS 4 that needs no network card. Use it to see how the rules of [SANA-II Network Drivers](sana2_drivers.md) look in code, or as the starting point of a driver for a real card.

Behind its "cable" sits one virtual host with the address x.y.z.2. The function `softpeer_answer()` plays this host: it turns an ARP (Address Resolution Protocol) request or a ping into the reply and returns TRUE. A real driver has the card in its place. Because nothing else is on the cable, you can test the whole way from `ping` through the TCP/IP stack to the driver and back without hardware.

The driver consists of three files, and all three are printed: the SANA-II part on this page, the frame of an Exec device around it and the virtual host in [Frame and Virtual Host](sana2_example_frame.md). Their status differs. The SANA-II part is the code that carried `ping` on the emulated X5000. The frame and the virtual host of that run were not kept; the two files printed there were written again along the [Exec Device Skeleton](../14_driver_development/exec_device_skeleton.md), compile and link with the first, and were **not run**. Read "the example passed" below as a statement about the SANA-II part.

## Prerequisites

- [SANA-II Network Drivers](sana2_drivers.md): the read queue, the copy hook, the states of a unit
- [Exec Device Skeleton](../14_driver_development/exec_device_skeleton.md): resident tag, `OpenDevice()`, unit task, `AbortIO()`
- The SDK compiler, see [Cross-Compiling](../12_toolchain/cross_compiling.md)

## Structure of the Example

```mermaid
flowchart LR
    subgraph User["Task of the user"]
        AT["attach()<br/>at OpenDevice()"]
        BE["begin_io()"]
    end
    subgraph Task["Unit task"]
        CM["command()"] --> TX["transmit()"]
        TX --> AN["softpeer_answer()<br/>the virtual host"]
        AN --> RX["receive()"]
        RX --> DE["deliver()"]
        CM --> QU["read, orphan<br/>and event lists"]
        DE --> QU
    end
    BE -->|"answered at once"| FI["finish()"]
    BE -->|"PutMsg()"| CM
    TX --> CP["copy()"]
    DE --> CP
```

| Function | Runs in | Task |
|---|---|---|
| `attach()` | caller of `OpenDevice()` | turns the tag list into a record for this opener |
| `begin_io()` | any process | answers queries at once, sends the rest to the unit task |
| `command()` | unit task | changes the state of the unit, puts reads into the lists |
| `transmit()` | unit task | builds the frame, fetches the data from the stack |
| `receive()`, `deliver()` | unit task | finds a waiting read for each opener |
| `copy()` | unit task | calls the hook of the stack, or its 68k function |
| `flush()`, `flush_all()` | unit task | sends requests back: offline, abort, flush |
| `event()` | unit task | answers waiting `S2_ONEVENT` requests |

The unit task owns all lists, and before it ends it replies what is still in them and at its port with `IOERR_ABORTED`: the list of orphan reads and the list of event requests belong to the unit, not to an opener, and would otherwise keep requests of a caller that closed without collecting them. The mutex exists only because `OpenDevice()` and `CloseDevice()` change the list of openers in the caller's context.

One `ping`, followed through these functions:

```mermaid
sequenceDiagram
    participant P as ping
    participant S as Stack in bsdsocket.library
    participant B as begin_io(), in the task of the caller
    participant U as Unit task
    participant H as softpeer_answer()
    Note over S,U: the IP and ARP reads of the stack wait in the lists
    P->>S: echo request to x.y.z.2
    S->>B: CMD_WRITE, type 0x0800
    B->>U: PutMsg()
    U->>S: transmit(), copy(): S2_CopyFromBuff, payload behind the 14-byte header
    U-->>S: finish(): the write is answered
    U->>H: the frame
    H-->>U: TRUE, the reply stands in the same buffer
    U->>U: receive(), deliver(): a read for 0x0800 waits
    U->>S: copy(): S2_CopyToBuff, payload into the buffer of the stack
    U-->>S: finish(): the read is answered
    S->>B: the same CMD_READ again
    S-->>P: echo reply
```

*The write is answered before the virtual host replies. Before the first ping the same round runs with type 0x0806, for ARP.*

## Step 1: Lay Out the Files

| File | Content | Status |
|---|---|---|
| `softpeer.c` | everything that is specific to SANA-II: [Step 2](#step-2-the-sana-ii-part) | ran on the emulated X5000. Two additions are newer than that run: `transmit()` passes the frame length to `softpeer_answer()`, and `unit_task()` replies the requests that are left when it quits. With them: compiles; not run |
| `softpeer_dev.c` | resident tag, init, open and close with their checks, start and end of the task, `AbortIO()`, `NSCMD_DEVICEQUERY`: [Frame and Virtual Host](sana2_example_frame.md#the-device-frame) | compiles; not run |
| `softpeer_host.c` | `softpeer_answer()`, the virtual host: [Frame and Virtual Host](sana2_example_frame.md#the-virtual-host) | compiles; not run |

The first two files share `struct Base` and `struct Opener`. Both listings print them, so that each is a complete file; in your project, move the two structures into a header.

## Step 2: The SANA-II Part

```c
/* softpeer.device: a SANA-II Ethernet driver without hardware.  Behind its
   "cable" is one virtual host, address x.y.z.2, that answers ARP and ping. */
#include <exec/exec.h>
#include <exec/emulation.h>
#include <exec/exectags.h>
#include <devices/sana2.h>
#include <dos/dos.h>
#include <proto/exec.h>
#include <proto/utility.h>

#define DEVNAME "softpeer.device"
#define MAXDATA 1500
#define HEADER  14                       /* destination, source, type */

struct Base {
    struct Device         dev;           /* must be first */
    BPTR                  segList;
    struct ExecIFace     *IExec;
    struct Library       *utilityBase;
    struct UtilityIFace  *IUtility;
    APTR                  gate;          /* Open() and Close(), one at a time */
    APTR                  mutex;         /* list of openers and their reads */
    struct Unit           unit;
    struct Task          *task, *waiter;
    volatile int          state;         /* 0 no task, 1 starting, 2 running */
    volatile BOOL         quit, abort;
    BOOL                  configured, online, exclusive;
    struct List           openers, events, orphans;
    uint8                 mac[6], frame[HEADER + MAXDATA];
};

/* One per OpenDevice(); ios2_BufferManagement points here. */
struct Opener {
    struct Node       node;
    APTR              copyTo, copyFrom;  /* 68k register calling convention */
    struct Hook      *filter;
    struct Sana2Hook *hook;              /* set by S2_SANA2HOOK, replaces both */
    struct List       reads;
};

static const uint8 factory[6] = { 0x02, 0, 0, 0, 0, 0x01 };   /* 0x02: locally assigned */
static const uint8 everyone[6] = { 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF };

/* A module has no C library.  Build with -O1, else gcc makes this a memcpy(). */
static void move(void *to, const void *from, uint32 n)
{
    while (n--)
        ((uint8 *)to)[n] = ((const uint8 *)from)[n];
}

static void finish(struct Base *b, struct IOSana2Req *io, int8 error, uint32 wire)
{
    io->ios2_Req.io_Error = error;
    io->ios2_WireError = wire;
    if (!(io->ios2_Req.io_Flags & IOF_QUICK))
        b->IExec->ReplyMsg(&io->ios2_Req.io_Message);
}

/* The only way to reach packet data.  "to" or "from" is the caller's cookie. */
static BOOL copy(struct Base *b, struct IOSana2Req *io, uint32 method,
                 APTR to, APTR from, uint32 size)
{
    struct Opener *o = io->ios2_BufferManagement;
    APTR func = method == S2_CopyToBuff ? o->copyTo : o->copyFrom;

    if (o->hook) {
        struct SANA2CopyHookMsg m = { method, sizeof m, to, from, size };
        return b->IUtility->CallHookPkt(&o->hook->s2h_Hook, io, &m) != 0;
    }
    return func && (uint8)b->IExec->EmulateTags(func, ET_RegisterA0, to,
        ET_RegisterA1, from, ET_RegisterD0, size, TAG_DONE) != 0;
}

/* ---- everything from here to unit_task() runs in the unit task ---- */

static void event(struct Base *b, uint32 mask)
{
    struct Node *n, *next;

    for (n = b->IExec->GetHead(&b->events); n; n = next) {
        struct IOSana2Req *io = (struct IOSana2Req *)n;

        next = b->IExec->GetSucc(n);
        if (io->ios2_WireError & mask) {
            b->IExec->Remove(n);
            finish(b, io, 0, io->ios2_WireError & mask);
        }
    }
}

/* Reply all requests of a list, or only those that AbortIO() has marked. */
static void flush(struct Base *b, struct List *list, int8 error, BOOL markedOnly)
{
    struct Node *n, *next;

    for (n = b->IExec->GetHead(list); n; n = next) {
        struct IOSana2Req *io = (struct IOSana2Req *)n;

        next = b->IExec->GetSucc(n);
        if (!markedOnly || io->ios2_Req.io_Error == IOERR_ABORTED) {
            b->IExec->Remove(n);
            finish(b, io, error, error == S2ERR_OUTOFSERVICE ? S2WERR_UNIT_OFFLINE : 0);
        }
    }
}

static void flush_all(struct Base *b, int8 error, BOOL markedOnly)
{
    struct Node *n;

    for (n = b->IExec->GetHead(&b->openers); n; n = b->IExec->GetSucc(n))
        flush(b, &((struct Opener *)n)->reads, error, markedOnly);
    flush(b, &b->orphans, error, markedOnly);
    if (markedOnly || error == IOERR_ABORTED)
        flush(b, &b->events, error, markedOnly);
}

static BOOL deliver(struct Base *b, struct List *list, const uint8 *f, uint32 size, BOOL any)
{
    uint32 type = f[12] << 8 | f[13];
    struct Node *n;

    for (n = b->IExec->GetHead(list); n; n = b->IExec->GetSucc(n)) {
        struct IOSana2Req *io = (struct IOSana2Req *)n;
        struct Opener *o = io->ios2_BufferManagement;
        BOOL raw = (io->ios2_Req.io_Flags & SANA2IOF_RAW) != 0;

        if (!any && io->ios2_PacketType != type)
            continue;
        io->ios2_PacketType = type;
        move(io->ios2_DstAddr, f, 6);
        move(io->ios2_SrcAddr, f + 6, 6);
        io->ios2_DataLength = raw ? size : size - HEADER;
        io->ios2_Req.io_Flags &= ~(SANA2IOF_BCAST | SANA2IOF_MCAST);
        if (f[0] & 1)
            io->ios2_Req.io_Flags |= f[0] == 0xFF ? SANA2IOF_BCAST : SANA2IOF_MCAST;
        if (o->filter && !b->IUtility->CallHookPkt(o->filter, io, (APTR)(raw ? f : f + HEADER)))
            return TRUE;                 /* the stack does not want it */
        b->IExec->Remove(n);
        if (copy(b, io, S2_CopyToBuff, io->ios2_Data, (APTR)(raw ? f : f + HEADER),
                 io->ios2_DataLength))
            finish(b, io, 0, 0);
        else {
            finish(b, io, S2ERR_NO_RESOURCES, S2WERR_BUFF_ERROR);
            event(b, S2EVENT_ERROR | S2EVENT_RX | S2EVENT_BUFF);
        }
        return TRUE;
    }
    return FALSE;
}

static void receive(struct Base *b, const uint8 *f, uint32 size)
{
    BOOL taken = FALSE;
    struct Node *n;

    for (n = b->IExec->GetHead(&b->openers); n; n = b->IExec->GetSucc(n))
        taken |= deliver(b, &((struct Opener *)n)->reads, f, size, FALSE);
    if (!taken)
        deliver(b, &b->orphans, f, size, TRUE);      /* else the frame is lost */
}

extern BOOL softpeer_answer(uint8 *frame, uint32 size);   /* the other end of the cable */

static void transmit(struct Base *b, struct IOSana2Req *io)
{
    BOOL raw = (io->ios2_Req.io_Flags & SANA2IOF_RAW) != 0;
    uint8 *f = b->frame;
    uint32 size = raw ? io->ios2_DataLength : io->ios2_DataLength + HEADER;

    if (size > sizeof b->frame) {
        finish(b, io, S2ERR_MTU_EXCEEDED, 0);
        return;
    }
    if (!raw) {
        move(f, io->ios2_Req.io_Command == S2_BROADCAST ? everyone : io->ios2_DstAddr, 6);
        move(f + 6, b->mac, 6);
        f[12] = io->ios2_PacketType >> 8;
        f[13] = io->ios2_PacketType;
    }
    if (!copy(b, io, S2_CopyFromBuff, raw ? f : f + HEADER, io->ios2_Data, io->ios2_DataLength)) {
        finish(b, io, S2ERR_NO_RESOURCES, S2WERR_BUFF_ERROR);
        event(b, S2EVENT_ERROR | S2EVENT_TX | S2EVENT_BUFF);
        return;
    }
    /* A real card starts its DMA here and replies when the frame has left. */
    finish(b, io, 0, 0);
    if (softpeer_answer(f, size))
        receive(b, f, size);             /* real card: after the receive interrupt */
}

static void command(struct Base *b, struct IOSana2Req *io)
{
    struct Opener *o = io->ios2_BufferManagement;

    if (io->ios2_Req.io_Error == IOERR_ABORTED) {
        finish(b, io, IOERR_ABORTED, 0);
        return;
    }
    switch (io->ios2_Req.io_Command) {
    case S2_CONFIGINTERFACE:
    case S2_ONLINE:
        if (b->configured != (io->ios2_Req.io_Command == S2_ONLINE)) {
            finish(b, io, S2ERR_BAD_STATE,
                   b->configured ? S2WERR_IS_CONFIGURED : S2WERR_NOT_CONFIGURED);
            return;
        }
        if (!b->configured)
            move(b->mac, io->ios2_SrcAddr, 6);
        b->configured = b->online = TRUE;    /* a real driver starts the card here */
        finish(b, io, 0, 0);
        event(b, S2EVENT_ONLINE);
        return;
    case S2_OFFLINE:
        b->online = FALSE;
        flush_all(b, S2ERR_OUTOFSERVICE, FALSE);
        finish(b, io, 0, 0);
        event(b, S2EVENT_OFFLINE);
        return;
    case S2_ONEVENT:                     /* ios2_WireError holds the mask */
        if (io->ios2_WireError & (b->online ? S2EVENT_ONLINE : S2EVENT_OFFLINE))
            finish(b, io, 0, b->online ? S2EVENT_ONLINE : S2EVENT_OFFLINE);
        else
            b->IExec->AddTail(&b->events, (struct Node *)io);
        return;
    case CMD_FLUSH:
        flush_all(b, IOERR_ABORTED, FALSE);
        finish(b, io, 0, 0);
        return;
    }
    if (!b->online)
        finish(b, io, S2ERR_OUTOFSERVICE, S2WERR_UNIT_OFFLINE);
    else if (io->ios2_Req.io_Command == CMD_READ)
        b->IExec->AddTail(&o->reads, (struct Node *)io);
    else if (io->ios2_Req.io_Command == S2_READORPHAN)
        b->IExec->AddTail(&b->orphans, (struct Node *)io);
    else
        transmit(b, io);
}

void unit_task(struct Base *b)
{
    struct ExecIFace *IExec = b->IExec;
    struct MsgPort *port = &b->unit.unit_MsgPort;
    struct Message *m;

    port->mp_Node.ln_Type = NT_MSGPORT;
    port->mp_SigBit  = IExec->AllocSignal(-1);    /* a new task has free signals */
    port->mp_SigTask = IExec->FindTask(NULL);
    port->mp_Flags   = PA_SIGNAL;
    IExec->NewList(&port->mp_MsgList);
    b->state = 2;
    IExec->Signal(b->waiter, SIGF_SINGLE);
    while (!b->quit) {
        IExec->Wait(1UL << port->mp_SigBit | SIGBREAKF_CTRL_C);
        IExec->MutexObtain(b->mutex);
        if (b->abort) {
            b->abort = FALSE;
            flush_all(b, IOERR_ABORTED, TRUE);
        }
        while ((m = IExec->GetMsg(port)) != NULL)
            command(b, (struct IOSana2Req *)m);
        IExec->MutexRelease(b->mutex);
    }
    IExec->MutexObtain(b->mutex);        /* the last opener has closed: reply */
    while ((m = IExec->GetMsg(port)) != NULL)   /* what it left behind */
        finish(b, (struct IOSana2Req *)m, IOERR_ABORTED, 0);
    flush_all(b, IOERR_ABORTED, FALSE);  /* orphan reads and S2_ONEVENT requests */
    IExec->MutexRelease(b->mutex);
    IExec->Forbid();                     /* ends when Exec removes the task */
    b->state = 0;
    IExec->Signal(b->waiter, SIGF_SINGLE);
}

/* ---- called in the task of the user ---- */

/* OpenDevice(), after the usual checks: the tag list becomes a cookie. */
void attach(struct Base *b, struct Opener *o, struct IOSana2Req *io)
{
    struct TagItem *tags = io->ios2_BufferManagement;

    o->copyTo   = (APTR)b->IUtility->GetTagData(S2_CopyToBuff, 0, tags);
    o->copyFrom = (APTR)b->IUtility->GetTagData(S2_CopyFromBuff, 0, tags);
    o->filter   = (struct Hook *)b->IUtility->GetTagData(S2_PacketFilter, 0, tags);
    b->IExec->NewList(&o->reads);
    b->IExec->MutexObtain(b->mutex);
    b->IExec->AddTail(&b->openers, &o->node);
    b->IExec->MutexRelease(b->mutex);
    io->ios2_BufferManagement = o;
}

/* From dev_BeginIO().  What needs no waiting is answered here, the rest is queued. */
void begin_io(struct Base *b, struct IOSana2Req *io)
{
    struct Opener *o = io->ios2_BufferManagement;
    uint32 wire = 0;
    int8 error = 0;

    io->ios2_Req.io_Error = 0;
    switch (io->ios2_Req.io_Command) {
    case CMD_READ:    case CMD_WRITE:    case CMD_FLUSH:     case S2_BROADCAST:
    case S2_ONLINE:   case S2_OFFLINE:   case S2_READORPHAN: case S2_MULTICAST:
    case S2_ONEVENT:  case S2_CONFIGINTERFACE:
        io->ios2_Req.io_Flags &= ~IOF_QUICK;
        b->IExec->PutMsg(&b->unit.unit_MsgPort, &io->ios2_Req.io_Message);
        return;                          /* io belongs to the task now */

    case S2_DEVICEQUERY: {
        struct Sana2DeviceQuery q, *to = io->ios2_StatData;

        if (!to || to->SizeAvailable < 2 * sizeof(ULONG)) {
            error = S2ERR_BAD_ARGUMENT;
            wire = S2WERR_BAD_STATDATA;
            break;
        }
        q.SizeAvailable  = to->SizeAvailable;
        q.SizeSupplied   = to->SizeAvailable < sizeof q ? to->SizeAvailable : sizeof q;
        q.DevQueryFormat = q.DeviceLevel = 0;
        q.AddrFieldSize = 48;            /* bits */
        q.MTU           = MAXDATA;
        q.BPS           = 100000000;
        q.HardwareType  = S2WireType_Ethernet;
        q.RawMTU        = HEADER + MAXDATA;
        move(to, &q, q.SizeSupplied);
        break;
    }
    case S2_GETSTATIONADDRESS:
        move(io->ios2_SrcAddr, b->configured ? b->mac : factory, 6);
        move(io->ios2_DstAddr, factory, 6);
        break;
    case S2_SANA2HOOK:
        if (io->ios2_DataLength < sizeof(struct Sana2Hook))
            error = IOERR_BADLENGTH;
        else {
            struct Sana2Hook *h = io->ios2_Data;
            BOOL to = FALSE, from = FALSE;
            Tag *t;

            for (t = h->s2h_Methods; *t != TAG_END; t++) {
                to   |= *t == S2_CopyToBuff;
                from |= *t == S2_CopyFromBuff;
            }
            if (to && from)
                o->hook = h;
            else {
                error = S2ERR_BAD_ARGUMENT;
                wire = S2WERR_FUNCTIONS_MISSING;
            }
        }
        break;
    default:
        error = IOERR_NOCMD;
        break;
    }
    finish(b, io, error, wire);
}
```

## Step 3: Add the Frame and the Virtual Host

The two other files are in [SANA-II Example Driver: Frame and Virtual Host](sana2_example_frame.md), each as a complete listing:

- `softpeer_dev.c` is the [device skeleton](../14_driver_development/exec_device_skeleton.md) with one unit. Its `Open()` creates the record of the opener and calls `attach()`, its `BeginIO()` calls `begin_io()`, and its `AbortIO()` sets `io_Error` to `IOERR_ABORTED` and `abort` to TRUE and signals the task.
- `softpeer_host.c` contains `softpeer_answer()`. It gets a complete frame and its length, writes the reply over it and returns TRUE, or returns FALSE if the virtual host does not answer.

The same article answers whether a SANA-II driver needs a [68k jump table](sana2_example_frame.md#does-a-sana-ii-driver-need-a-68k-jump-table): not for Roadshow.

## Step 4: Add the Duties of a Real Driver

Some duties are left out, and a real driver must add them:[^duties]

- A second `S2_SANA2HOOK`, or one after the first read or write, must fail with `IOERR_UNITBUSY`. The example accepts it.
- `S2_ONEVENT` with an event that the driver does not know must return at once with `S2ERR_NOT_SUPPORTED` and `S2WERR_BAD_EVENT`. The example lets it wait.
- The statistics commands, type tracking and the multicast list are missing; see [The Command Set](sana2_drivers.md#the-command-set) for what each one is for.
- `Open()` refuses a request shorter than `struct IOSana2Req`, as revision 3.1 demands ("must reject all open requests with a request structure that is too short, e.g. an IOStdReq"). The proposal for revision 4 demands the opposite, so that a program can send `NSCMD_DEVICEQUERY` without knowing the device class. The two texts conflict; which rule the shipped drivers follow was not examined.

For a card, replace `softpeer_answer()` with the descriptor rings and the interrupt server described in [Interrupts and DMA](sana2_drivers.md#interrupts-and-dma-in-a-real-driver). The comments in `transmit()` mark the two places.

## Step 5: Build It and Bring the Interface Up

```sh
ppc-amigaos-gcc -mcrt=newlib -std=gnu99 -O1 -Wall -Wextra -nostartfiles -nostdlib \
    -o softpeer.device softpeer_dev.c softpeer.c softpeer_host.c
```

Build with `-O1`: a module has no C library, and with more optimization gcc turns the function `move()` into a call of `memcpy()`. With `-nostdlib` the linker reports such a call instead of binding it to a C library that nobody has opened. The three files link without an unresolved symbol.[^build]

Copy the driver to `RAM:` and write an interface file, for example `DEVS:NetInterfaces/softpeer`:

```text
device=RAM:softpeer.device
address=10.9.9.1
netmask=255.255.255.0
```

```sh
AddNetInterface DEVS:NetInterfaces/softpeer
ping -c 3 10.9.9.2
```

`ping` reports "3 packets transmitted, 3 packets received, 0% packet loss", also after `OFFLINE` and `ONLINE`. Roadshow uses the hook. The path through `EmulateTags()` compiles but is untested, because no stack that needs it was available.[^example]

To unload the driver, use `RemoveNetInterface softpeer FORCE`, then `RemDevice()` from a test program; see [Taking an Interface Down](sana2_drivers.md#taking-an-interface-down).

## Troubleshooting

**Test a driver on a machine that may crash, and restart instead of adding an interface again.**[^again]

| Symptom | Cause | Remedy |
|---|---|---|
| crash inside `bsdsocket.library` at the next `ping`, after `RemoveNetInterface … FORCE` and a second `AddNetInterface` | not known. It happened with the stock `rtl8139.device`, in the function that frees packet buffers ([N2](../13_diagnostics/known_defects.md#n2-network-interface-added-again)) | restart before you add the interface again |
| endless loop at the first `ping` directly after `AddNetInterface` | not known. An earlier build of the example hung once in the same function | restart |
| `RemoveNetInterface` returns 10 | the interface was used | add `FORCE` |
| the linker reports that `memcpy` is missing | optimization above `-O1` | build with `-O1` |
| `S2_ADDMULTICASTADDRESS` fails with `IOERR_NOCMD` | the example does not have the command | none needed for unicast; a real driver should support it |

## Checks Before You Release a Driver

These are the cases that the example passed with a test program as its only user:[^tests]

1. A write before the configuration, a second configuration and a frame that is too long return an error.
2. A hook table without `S2_CopyFromBuff` is refused.
3. `S2_OFFLINE` with a pending read, an orphan read and an event request behaves as described under [The States of a Unit](sana2_drivers.md#the-states-of-a-unit).
4. `CMD_FLUSH` returns the waiting requests.
5. 2000 reads aborted right after `SendIO()` all return `IOERR_ABORTED`.
6. `RemDevice()` unloads the module afterward.

## References

- SDK: `devices/sana2.h`, `exec/emulation.h`, `utility/hooks.h`; `exec.doc/EmulateTags`, `utility.doc/CallHookPkt`
- SANA-II Network Device Driver Specification, revision 3.1 (2002), and the proposals for revisions 4 and 5, in the documentation of the AmigaOS 3.2 NDK
- Roadshow: `AddNetInterface.doc`, `RemoveNetInterface.doc`, installed with AmigaOS 4.1 in `Documentation/Roadshow`

## See Also

- [SANA-II Network Drivers](sana2_drivers.md): the rules behind the code
- [SANA-II Example Driver: Frame and Virtual Host](sana2_example_frame.md): the two other files
- [Exec Device Skeleton](../14_driver_development/exec_device_skeleton.md): the frame, explained step by step
- [PCI Drivers](../14_driver_development/pci_drivers.md): registers, interrupts and DMA of a real card
- [bsdsocket.library](bsdsocket.md): the socket API on top of the stack

[^duties]: SANA-II specification; the first duty is in the proposal for revision 5.
[^example]: Run on the emulated X5000 with kernel 53.89, with Roadshow and `bsdsocket.library` 4.307, with the SANA-II part of Step 2 as it was before the frame length for `softpeer_answer()` and the flush at the end of `unit_task()` were added, and a frame and virtual host that are not the files printed in [Frame and Virtual Host](sana2_example_frame.md).
[^again]: Both observations are from the emulated X5000; the crash with `rtl8139.device` was observed once. The return value of `RemoveNetInterface` was seen in the same runs. The missing `memcpy`: the listing compiled with GCC 11 at `-O1` and `-O2`; only the second object refers to `memcpy`.
[^tests]: Test program on the emulated X5000, kernel 53.89; it also made an ARP exchange. The frame of that run was not the printed `softpeer_dev.c`, so repeat checks 5 and 6, which exercise `AbortIO()` and the unloading, with your own build.
[^build]: Compiled and linked with GCC 11 of the cross toolchain; `nm` shows no undefined symbol in the result. The file was not loaded on a system.
