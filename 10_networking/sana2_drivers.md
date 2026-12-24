[← Home](../README.md) · [Networking](README.md)

# SANA-II Network Drivers — The Request Comes Before the Data

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 Final Edition with Roadshow (`bsdsocket.library` 4.307)

A network driver has a problem that a disk driver does not have: data arrives that nobody asked for. When a disk delivers, there is always a request with a buffer waiting for it. A network card receives a frame at any moment, for any protocol, and must put it somewhere.

SANA-II, the Amiga's network driver standard, turns the order around. The protocol stack keeps a supply of `CMD_READ` requests waiting in the driver, one queue per packet type. A frame that finds no waiting request is lost, because the driver keeps no backlog. And the driver never learns what the stack's buffers look like: `ios2_Data` is an opaque value, and the only way to move bytes in or out is to call a function that the stack supplied when it opened the driver.

The standard dates from the 68k era, and so do these functions. They take their arguments in 68k registers, which a PowerPC driver cannot simply call. AmigaOS 4 adds the command `S2_SANA2HOOK`, which replaces them with an ordinary hook. Everything else is a normal Exec device in `DEVS:Networks`, and its frame is the one in [Exec device skeleton](../14_driver_development/exec_device_skeleton.md).

## From the Interface File to the Card

```mermaid
flowchart TB
    CFG["DEVS:NetInterfaces/name"] --> ANI["AddNetInterface"]
    ANI --> RS["bsdsocket.library (Roadshow)"]
    RS -->|"OpenDevice() with copy functions"| DRV
    RS -->|"CMD_WRITE"| DRV
    RS -->|"32 IP + 4 ARP CMD_READ, always pending"| Q
    subgraph DRV["SANA-II device"]
        Q["Read queues, one set per opener"]
        T["Unit task"]
        ISR["Interrupt server"]
    end
    T -->|"copy hook"| RS
    ISR -->|"Signal()"| T
    T --> Q
    HW["Network card, descriptor rings"] --> ISR
    T <-->|"DMA buffers"| HW
```

The numbers 32 and 4 are the defaults of Roadshow, the stack of AmigaOS 4, for `IPREQUESTS` and `ARPREQUESTS`. On an idle interface all 36 really are pending in the driver.[^reads]

### The Request

`struct IOSana2Req` extends `struct IORequest`, not `struct IOStdReq`:

```c sdk=devices/sana2.h
struct IOSana2Req
{
    struct IORequest ios2_Req;

    ULONG ios2_WireError;                     /* wire type specific error */
    ULONG ios2_PacketType;                    /* packet type */
    UBYTE ios2_SrcAddr[SANA2_MAX_ADDR_BYTES]; /* source address */
    UBYTE ios2_DstAddr[SANA2_MAX_ADDR_BYTES]; /* dest address */
    ULONG ios2_DataLength;                    /* length of packet data */
    APTR  ios2_Data;                          /* packet data */
    APTR  ios2_StatData;                      /* statistics data pointer */
    APTR  ios2_BufferManagement;              /* see SANA-II OpenDevice adoc */
};
```

`io_Error` is the general error (`S2ERR_…`), `ios2_WireError` the detail (`S2WERR_…`). For `S2_ONEVENT` the same field carries the event mask, in both directions.

`ios2_BufferManagement` changes its meaning. It is a tag list when `OpenDevice()` is called, and the driver replaces it with a value of its own, usually a pointer to a record for this opener. The stack copies the request to make more, so the value comes back in every one of them.

Normally `ios2_Data` is the payload without the Ethernet header. With `SANA2IOF_RAW` in `io_Flags` the header belongs to the data.[^spec]

## Life Cycle

### What Roadshow Sends

This is what a driver sees from its first second on, logged with `bsdsocket.library` 4.307:[^log]

| Step | Command | Caller | Remark |
|---|---|---|---|
| 1 | `OpenDevice()`, flags 0 | `AddNetInterface` | tags `S2_CopyToBuff`, `S2_CopyFromBuff`, `S2_DMACopyToBuff32`, `S2_DMACopyFromBuff32`; all four functions are 68k code (`IsNative()` is FALSE) |
| 2 | `S2_SANA2HOOK` (0xC008) | `AddNetInterface` | first command; the hook offers the same four methods |
| 3 | `S2_DEVICEQUERY` | `AddNetInterface` | maximum packet size (MTU), speed, hardware type |
| 4 | `S2_GETSTATIONADDRESS` | `AddNetInterface` | |
| 5 | `S2_CONFIGINTERFACE` | `AddNetInterface` | the hardware starts here |
| 6 | 32 × `CMD_READ` 0x0800, 4 × `CMD_READ` 0x0806 | `AddNetInterface` | IP and ARP |
| 7 | 2 × `CMD_WRITE` 0x0806 | `AddNetInterface` | ARP frames of 28 bytes |
| 8 | `S2_ADDMULTICASTADDRESS` | `AddNetInterface` | the example answers `IOERR_NOCMD`; the interface still works for unicast |
| 9 | `CMD_WRITE` | any process that sends | |
| 10 | `CMD_READ` | `TCP/IP Control` | each answered read comes back at once |

Steps 6 and 10 are the main idea of SANA-II as a cycle: the request is there first, and the hardware answers it later. The diagram shows a driver that copies in its task, like `p50x0_eth.device` and the example below. `TCP/IP Control` is the process of Roadshow. `ConfigureNetInterface` is the command that takes the interface down and up again, and it sends the new reads itself.

```mermaid
sequenceDiagram
    participant N as Network card
    participant I as Interrupt server
    participant U as Unit task
    participant R as TCP/IP Control
    participant C as ConfigureNetInterface
    Note over U,R: 32 IP and 4 ARP reads wait in the driver
    loop each frame
        N->>I: interrupt, frame received
        I->>U: Signal()
        alt CMD_READ of this type waits
            U->>R: copy hook, data into the buffer of the stack
            U-->>R: ReplyMsg(), read is answered
            R->>U: the same CMD_READ again
        else only S2_READORPHAN waits
            Note over U: the orphan read<br/>gets the frame
        else no read waits
            Note over U: the frame is lost
        end
    end
    C->>U: S2_OFFLINE
    U-->>R: all 36 reads back with an error
    C->>U: S2_ONLINE, then 32 + 4 new reads
```

Two things in the log are easy to get wrong in a driver. `BeginIO()` runs in the context of arbitrary processes; a `ping` command called it directly. State that it shares with the driver's own task needs a lock or, better, belongs to the task alone. And reads are returned by a different process from the one that sent them first, so a driver must not remember "the task of the opener".

`ConfigureNetInterface soft OFFLINE` sends `S2_OFFLINE`. The driver returns all 36 reads with an error, and Roadshow does not send them again until `ONLINE` has sent `S2_ONLINE`. In between, `ping` reports `ret=-1` for each packet.

To unload a driver that you are testing, use `RemoveNetInterface` with `FORCE`. Without it, the command returned 10 for an interface that had been used. With it, the interface was removed and the driver closed, and `RemDevice()` then unloaded it.

### The States of a Unit

```mermaid
stateDiagram-v2
    [*] --> Opened: OpenDevice()
    Opened --> Online: S2_CONFIGINTERFACE
    Online --> Offline: S2_OFFLINE
    Offline --> Online: S2_ONLINE
    note right of Opened: queries work
    note right of Online
        a second S2_CONFIGINTERFACE gives
        S2ERR_BAD_STATE, S2WERR_IS_CONFIGURED
    end note
    note right of Offline
        pending and new reads and writes
        end with S2ERR_OUTOFSERVICE,
        event requests stay
    end note
```

After `OpenDevice()`, queries work, but the card should not run yet. A driver that starts it here receives frames before anybody can read them. `p50x0_eth.device` 52.6 calls its set-up code only from the handler of `S2_CONFIGINTERFACE`.[^states]

`S2_CONFIGINTERFACE` sets the station address and brings the unit online. It works once; a second attempt gives `S2ERR_BAD_STATE` with `S2WERR_IS_CONFIGURED`. Roadshow's documentation gives the same limit for its option `HARDWAREADDRESS`. Only a driver whose address cannot be set may ignore the command and accept it again.

When the unit goes offline, all pending reads and writes go back with `S2ERR_OUTOFSERVICE`, and new ones are refused with the same error. Event requests stay. `S2_ONLINE` brings the unit back.

`S2_ONEVENT` is how a program learns about these changes: the request stays in the driver until one of the events in its mask happens. If the unit is already in the state that is asked for, the request returns at once.

## Copying Packet Data

### Two Generations of Callbacks

A native driver cannot call the functions from the tags as C functions. It needs `IExec->EmulateTags()` with the registers named, and each call enters the 68k emulation. With the hook the same copy is a native call. That is worth an extra command, but you must support both ways, because an older stack never sends it.[^callbacks]

| | Tags at open time | `S2_SANA2HOOK` |
|---|---|---|
| Defined in | the specification up to revision 3.1 | the proposal for revision 5, and the OS 4 header |
| Call | function pointer, arguments in A0, A1, D0 | `IUtility->CallHookPkt(hook, request, message)` |
| Code | 68k | native or 68k, `CallHookPkt()` decides |
| Selected by | the tag | `schm_Method` in the message |
| Obligation | every driver | optional; without it the command returns `IOERR_NOCMD` |

The hook arrives as the first command after `OpenDevice()`, and replaces the functions from the tags completely. `s2h_Methods` is a **pointer** to a table that ends with `TAG_END` and must contain `S2_CopyToBuff` and `S2_CopyFromBuff`; a driver that finds them missing reports `S2WERR_FUNCTIONS_MISSING`. Hook and table stay valid until `CloseDevice()`, and the caller must not touch them, so the driver may keep the pointer.

Not every driver has caught up. `rtl8139.device` 53.5 lists `S2_SANA2HOOK` among its commands; the command table in `p50x0_eth.device` 52.6 does not contain it.

The callback returns FALSE if it could not copy, for example because the stack has no buffer left. The driver then completes the request with `S2ERR_NO_RESOURCES` and `S2WERR_BUFF_ERROR`.

The specification requires the copy functions and the packet filter to be callable from an interrupt: no memory allocation, no waiting. A driver may therefore copy in its interrupt server. `p50x0_eth.device` does not. It copies received packets in its task, and packets to send in the context of the caller, because its `BeginIO()` handler calls the transmit function directly.

### DMA Callbacks, and Why the X5000 Driver Ignores Them

`S2_DMACopyToBuff32` and `S2_DMACopyFromBuff32` do not copy. They return the address of the stack's buffer, so that the card can read or write it directly, or NULL if the buffer is not suitable: it must be contiguous, aligned to 32 bits and have a length that is a multiple of 4. NULL is a normal answer, so a driver needs the copying path in any case.

On AmigaOS 4 the returned address is a virtual address. A driver would have to pass it to `StartDMA()` and `GetDMAList()` for every packet, and accept that the buffer can consist of several physical fragments. [PCI drivers](../14_driver_development/pci_drivers.md) shows these calls.

`p50x0_eth.device`, the driver for the network controller in the X5000's processor, does not bother. It keeps 32 descriptors with fixed 2048-byte buffers per direction, maps them once, and copies each packet, as Roadshow's counters show after 426 packets:[^copystats]

| `struct SANA2CopyStats` | Count |
|---|---|
| DMA in, DMA out | 0, 0 |
| Byte copies in | 247, equal to the packets received |
| Byte copies out | 179, equal to the packets sent |
| Word copies out | 0 |

The driver is not a part of AmigaOS but of the [Enhancer Software](../16_updates/enhancer_software.md).

**Which to use.** Start with fixed buffers and one copy per packet: one mapping at start, no alignment cases, no question of who owns the buffer. DMA into the stack's buffers is worth the work only if the copy is a measured bottleneck and the card accepts fragments. No measurement that compares the two on real hardware is known here.

## Interrupts and DMA in a Real Driver

The example below has no hardware. With a card, the work is divided like this:

| Event | Place | What to do |
|---|---|---|
| Module init | `dev_Init` | find the card, else fail. `p50x0_eth.device` creates its task `P50x0 Ethernet` here |
| `S2_CONFIGINTERFACE` | unit task | allocate rings, `StartDMA()`, install the interrupt server, set the address, enable receive |
| Interrupt | server | acknowledge the card, `Signal()` the unit task, return nonzero only if the card was the source |
| Signal in the task | unit task | walk the receive ring: `CacheClearE()` or the mapping rules of the PCI guide, `receive()`, give the descriptor back |
| `CMD_WRITE` | unit task | copy into a free transmit buffer, start it. **No free descriptor: keep the request queued** |
| Transmit done | server, then task | reply to the write, take the next one from the queue |
| `S2_OFFLINE`, last close | unit task | stop the card first, then `EndDMA()`, `RemIntServer()`, free the rings |

Two shortcuts of the on-chip driver should not be copied. It has no transmit interrupt, so a write whose descriptor is still busy fails at once with `S2ERR_TX_FAILURE` instead of waiting. And of the two interrupt servers that it installs, 112 for the network controller and 19 for its PHY, the chip that drives the cable, the second claims every interrupt, although the line is shared with PCI Express. By the autodoc of `AddIntServer()` this would starve the servers behind it; the kernel calls them anyway, see [Known Defects](../13_diagnostics/known_defects.md#k3-interrupt-chains-do-not-stop).[^p50x0]

## Configuration Files

| File | Content |
|---|---|
| `DEVS:Networks/*.device` | the drivers |
| `DEVS:NetInterfaces/<name>` | one text file per interface. The file name is the interface name |
| `S:Network-Startup` | runs `AddNetInterface QUIET DEVS:NetInterfaces/~(#?.info)` at boot |

Nothing probes for cards. A driver is loaded because a file names it in a line such as `device=p50x0_eth.device`. A name without a path is looked up in `DEVS:Networks`. A complete path works too, so you can test a driver from `RAM:`. Options that matter for a driver author:[^options]

| Option | Effect on the driver |
|---|---|
| `unit=` | unit number for `OpenDevice()` |
| `iprequests=`, `writerequests=`, `arprequests=` | number of requests; defaults 32, 32, 4 |
| `iptype=`, `arptype=` | packet types; defaults 2048 and 2054 |
| `filter=ipandarp`, `filter=everything` | the driver is opened exclusively and in promiscuous mode (`SANA2OPF_MINE`, `SANA2OPF_PROM`) |
| `hardwareaddress=` | address for `S2_CONFIGINTERFACE` |

## Example: The SANA-II Half of a Driver

`softpeer.device` is an Ethernet driver without a card. Behind its "cable" sits one virtual host with the address x.y.z.2. The function `softpeer_answer()` plays this host: it turns an ARP request or a ping into the reply and returns TRUE. A real driver has the card in its place.

The listing is complete for everything that is specific to SANA-II. Not shown, because it is the same as in the [skeleton](../14_driver_development/exec_device_skeleton.md): the resident tag, open and close with their checks, start and end of the task, `AbortIO()` (sets `io_Error` to `IOERR_ABORTED` and `abort` to TRUE, signals the task) and `NSCMD_DEVICEQUERY` with `NSDEVTYPE_SANA2`.

Two duties are left out, and a real driver must add them. A second `S2_SANA2HOOK`, or one after the first read or write, must fail with `IOERR_UNITBUSY`; the example accepts it. `S2_ONEVENT` with an event that the driver does not know must return at once with `S2ERR_NOT_SUPPORTED` and `S2WERR_BAD_EVENT`; the example lets it wait.

The unit task owns all lists. The mutex exists only because `OpenDevice()` and `CloseDevice()` change the list of openers in the caller's context.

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

extern BOOL softpeer_answer(uint8 *frame);   /* the other end of the cable */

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
    if (softpeer_answer(f))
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

With Roadshow, an interface file with `device=RAM:softpeer.device`, `address=10.9.9.1` and `netmask=255.255.255.0` brings the driver up, and `ping -c 3 10.9.9.2` reports "3 packets transmitted, 3 packets received, 0% packet loss", also after `OFFLINE` and `ONLINE`. Roadshow uses the hook. The path through `EmulateTags()` compiles but is untested, because no stack that needs it was available.[^example]

**Test a driver on a machine that may crash, and restart instead of adding an interface again.** After `RemoveNetInterface … FORCE` and a second `AddNetInterface` for the stock `rtl8139.device`, the next `ping` crashed inside `bsdsocket.library`, in the function that frees packet buffers. An earlier build of the example hung once in the same function, in an endless loop, at the first `ping` directly after `AddNetInterface`. The cause is not known; see [Known defects](../13_diagnostics/known_defects.md#n2-network-interface-added-again).

## Pitfalls

### Calling the Copy Function Directly

```c fragment
/* WRONG: the tag holds a pointer to 68k code with register arguments */
BOOL (*copyTo)() = (APTR)IUtility->GetTagData(S2_CopyToBuff, 0, tags);
copyTo(io->ios2_Data, frame, length);
```

The processor executes 68k instructions as PowerPC code. For the same reason `ios2_Data` must never be written to directly: only the copy functions know what it refers to. Use the hook if there is one, else `EmulateTags()`, as in `copy()` above.

### Handing Out a Frame Twice, or Too Seldom

Each opener has its own reads, and each of them gets its own copy of a frame of the type it waits for. Within one opener a frame satisfies one read. A driver that stops after the first opener takes packets away from the second. `S2_READORPHAN` gets only what no `CMD_READ` wanted.

### Keeping Requests on `S2_OFFLINE`

A stack that takes the interface down waits for its reads. A driver that keeps them blocks the shutdown, and one that forgets the orphan list does so only on some systems. Go through all lists, as `flush_all()` does.

### Answering a Write Before the Data Is Copied

After `ReplyMsg()` the stack may free the buffer. Call the copy function first, and reply no earlier than that. Whether to reply after the copy or after the transmission is a trade-off: an early reply frees the stack's buffer sooner but cannot report a transmission error.

### Checking Too Little at Open Time

An old program may pass a shorter request. Compare `io_Message.mn_Length` with `sizeof(struct IOSana2Req)` and refuse. Refuse promiscuous or exclusive opens when the unit is in use, and later opens while an exclusive one exists.

### What Linux Programmers Get Wrong

There is no `sk_buff` that travels through the layers; a function of the stack copies the data at the driver boundary. There is no `netif_stop_queue()` either. The stack has a fixed number of write requests, and the driver slows it down by not answering them. And do not look for a receive backlog in the driver interface: the 32 pending reads are the backlog.

### What AmigaOS 3.x Programmers Get Wrong

The addresses that go into descriptors are physical addresses from `GetDMAList()`, not pointers. PCI cards read descriptors as little-endian values.

## References

- SDK: `devices/sana2.h`, `exec/emulation.h`, `utility/hooks.h`; `exec.doc/EmulateTags`, `exec.doc/IsNative`, `utility.doc/CallHookPkt`
- SANA-II Network Device Driver Specification, revision 3.1 (2002), and the proposals for revisions 4 and 5, in the documentation of the AmigaOS 3.2 NDK
- [SANA-II Revision 7](https://wiki.amigaos.net/wiki/SANA-II_Revision_7), AmigaOS Documentation Wiki: the later text, which includes these proposals
- Roadshow: `AddNetInterface.doc`, `ConfigureNetInterface.doc`, `RemoveNetInterface.doc`, installed with AmigaOS 4.1 in `Documentation/Roadshow`
- x5000-emu, `docs/x5000-peripherals.md` §10 (Ethernet of the Frame Manager, FMan, and `p50x0_eth.device`)

## See Also

- [bsdsocket](bsdsocket.md): the socket API on top of the stack
- [Exec device skeleton](../14_driver_development/exec_device_skeleton.md): the other half of the example
- [PCI drivers](../14_driver_development/pci_drivers.md): registers, interrupts and DMA with an RTL8139
- [Driver models](../14_driver_development/driver_models.md): network drivers compared with the other classes

[^reads]: Defaults from Roadshow's `AddNetInterface.doc`; the pending requests counted in a driver on the emulated X5000.
[^spec]: `devices/sana2.h` of the SDK and the SANA-II specification, revision 3.1.
[^log]: Printed for each `BeginIO()` by a version of the example driver on the emulated X5000. That the four functions of the tags are 68k code was tested with `IsNative()`, which returned FALSE. The other observations in this section come from the same runs.
[^states]: SANA-II specification, revision 3.1; the exception for a fixed address is in revision 7. `HARDWAREADDRESS` from `AddNetInterface.doc`. The set-up of `p50x0_eth.device` 52.6 read in the disassembly, `.text` 0x1558 and 0x3470.
[^callbacks]: Rules for the hook from the proposal for SANA-II revision 5, the rest from revision 3.1. Command tables and copy paths read in the disassembly; `p50x0_eth.device` 52.6 at `.text` 0x1068, 0x0260 and 0x3E78.
[^copystats]: Conditions for the buffer from the SANA-II specification. The counters are `struct SANA2CopyStats` on the emulated X5000 with `p50x0_eth.device` 52.6; the descriptors were read in its disassembly, x5000-emu, `docs/x5000-peripherals.md` §10.
[^p50x0]: `p50x0_eth.device` 52.6: task and interrupt numbers seen on the emulated X5000, the two shortcuts read in the disassembly. The other servers were called with exec 53.89.
[^options]: Roadshow, `AddNetInterface.doc`. The path in `RAM:` was used for the example.
[^example]: Built with GCC 11 and run on the emulated X5000 with kernel 53.89. With a test program as the only user: errors for a write before configuration, a second configuration, a frame that is too long and a hook table without `S2_CopyFromBuff`; an ARP exchange; `S2_OFFLINE` with a pending read, an orphan read and an event request; `CMD_FLUSH`; and 2000 reads aborted right after `SendIO()`, which all returned `IOERR_ABORTED`. `RemDevice()` afterward unloaded the module. The two missing duties are in the SANA-II specification, the first in the proposal for revision 5. The crash with `rtl8139.device` was observed once.
