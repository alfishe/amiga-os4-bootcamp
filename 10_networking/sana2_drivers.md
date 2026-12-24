[← Home](../README.md) · [Networking](README.md)

# SANA-II Network Drivers — Read Queues, Copy Hooks, Unit States, Interrupts

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 Final Edition with Roadshow (`bsdsocket.library` 4.307)

## Overview

A network driver is the program that connects the TCP/IP stack with a network card: it takes packets from the stack and sends them, and hands received packets back. On the Amiga all network drivers follow one standard, SANA-II. A driver written to it works with any stack that knows the standard, on AmigaOS 4 with Roadshow, which is inside [bsdsocket.library](bsdsocket.md). You need this article if you write or debug such a driver; for a program that only uses the network, the socket library is enough.

A SANA-II driver is a normal Exec device, a file in `DEVS:Networks`. Other tasks talk to it by sending it requests: `CMD_WRITE` to send a packet, `CMD_READ` to receive one, and a set of `S2_` commands for addresses and the state of the link.

Receiving is the unusual part, because data arrives that nobody asked for. When a disk delivers, there is always a request with a buffer waiting for it. A network card receives a frame at any moment, for any protocol, and must put it somewhere. SANA-II turns the order around. The stack keeps a supply of `CMD_READ` requests waiting in the driver, one queue per packet type. A frame that finds no waiting request is lost, because the driver keeps no backlog.

The driver also never learns what the stack's buffers look like. `ios2_Data` is an opaque value, and the only way to move bytes in or out is to call a function that the stack supplied when it opened the driver. The standard dates from the 68k era, and so do these functions: they take their arguments in 68k registers, which a PowerPC driver cannot simply call. AmigaOS 4 adds the command `S2_SANA2HOOK`, which replaces them with an ordinary hook.

You should know how an Exec device works ([Device Model](../09_devices/device_model.md), [Exec Device Skeleton](../14_driver_development/exec_device_skeleton.md)). The code of a driver that runs without a card is in [SANA-II Example Driver](sana2_example_driver.md).

## Basic Use: Answering a Read

The central pattern in a few lines, taken from the example driver and shortened. The stack offers a buffer, the driver keeps the request, and a received frame completes it:

```c fragment
/* BeginIO(), in the process of the caller: keep the request for later. */
case CMD_READ:
    io->ios2_Req.io_Flags &= ~IOF_QUICK;
    b->IExec->PutMsg(&b->unit.unit_MsgPort, &io->ios2_Req.io_Message);
    return;

/* Unit task: a frame f of size bytes has arrived, io waits for its type. */
b->IExec->Remove((struct Node *)io);
io->ios2_DataLength = size - HEADER;                /* without the Ethernet header */
if (copy(b, io, S2_CopyToBuff, io->ios2_Data, (APTR)(f + HEADER), io->ios2_DataLength))
    finish(b, io, 0, 0);                            /* ReplyMsg(): the stack has the data */
else
    finish(b, io, S2ERR_NO_RESOURCES, S2WERR_BUFF_ERROR);
```

`copy()` calls the hook of the stack, and `finish()` sets the error fields and replies.

### When to Write a SANA-II Driver

| You have | Write |
|---|---|
| an Ethernet card, or other hardware that carries packets | a SANA-II driver |
| a program that needs TCP or UDP | no driver: [sockets](bsdsocket.md) |
| a program that wants to see or send packets of its own type | no driver: open the existing one with copy functions of your own, and send it `CMD_READ` and `CMD_WRITE` with your packet type |
| a PCI card of another kind | see [Driver Models](../14_driver_development/driver_models.md) |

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

<img src="assets/sana2_frame_and_request.svg" width="900" alt="An Ethernet frame of destination address, source address, packet type and payload, with the request fields ios2_DstAddr, ios2_SrcAddr and ios2_PacketType below the 14-byte header; a normal request covers only the payload with ios2_Data, a request with SANA2IOF_RAW the whole frame">

*The header of a normal request travels in fields of the request, the payload behind `ios2_Data`. The two address fields have room for more than the 6 bytes of Ethernet.*[^frame]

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
| 8 | `S2_ADDMULTICASTADDRESS` | `AddNetInterface` | the driver that made this log answers `IOERR_NOCMD`; the interface still works for unicast |
| 9 | `CMD_WRITE` | any process that sends | |
| 10 | `CMD_READ` | `TCP/IP Control` | each answered read comes back at once |

Steps 6 and 10 are the main idea of SANA-II as a cycle: the request is there first, and the hardware answers it later. The diagram shows a driver that copies in its task, like `p50x0_eth.device` and the [example](sana2_example_driver.md). `TCP/IP Control` is the process of Roadshow. `ConfigureNetInterface` is the command that takes the interface down and up again, and it sends the new reads itself.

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

### Taking an Interface Down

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

For each packet a driver therefore goes through this decision, in both directions:

```mermaid
flowchart TD
    A["Bytes must go into, or come out of, ios2_Data"] --> D{"Does the driver try<br/>the DMA callbacks?"}
    D -->|"yes"| Q["S2_DMACopyToBuff32 or<br/>S2_DMACopyFromBuff32"]
    Q -->|"an address"| M["the card reads or writes<br/>the buffer of the stack"]
    Q -->|"NULL"| H
    D -->|"no"| H{"Did this opener send<br/>S2_SANA2HOOK?"}
    H -->|"yes"| N["CallHookPkt(hook, request, message)<br/>schm_Method selects the copy"]
    H -->|"no"| E["EmulateTags(): 68k function<br/>with A0, A1, D0"]
    N --> R{"Result"}
    E --> R
    R -->|"TRUE"| OK["complete the request"]
    R -->|"FALSE"| ER["S2ERR_NO_RESOURCES,<br/>S2WERR_BUFF_ERROR"]
```

*The DMA branch always needs the copying branch behind it; see [DMA Callbacks](#dma-callbacks).*

The specification requires the copy functions and the packet filter to be callable from an interrupt: no memory allocation, no waiting. A driver may therefore copy in its interrupt server. `p50x0_eth.device` does not. It copies received packets in its task, and packets to send in the context of the caller, because its `BeginIO()` handler calls the transmit function directly.

### DMA Callbacks

`S2_DMACopyToBuff32` and `S2_DMACopyFromBuff32` do not copy. They return the address of the stack's buffer, so that the card can read or write it directly, or NULL if the buffer is not suitable: it must be contiguous, aligned to 32 bits and have a length that is a multiple of 4. NULL is a normal answer, so a driver needs the copying path in any case.

On AmigaOS 4 the returned address is a virtual address. A driver would have to pass it to `StartDMA()` and `GetDMAList()` for every packet, and accept that the buffer can consist of several physical fragments. [PCI drivers](../14_driver_development/pci_drivers.md) shows these calls.

`p50x0_eth.device`, the driver for the network controller in the X5000's processor, does not use them. It keeps 32 descriptors with fixed 2048-byte buffers per direction, maps them once, and copies each packet, as Roadshow's counters show after 426 packets:[^copystats]

| `struct SANA2CopyStats` | Count |
|---|---|
| DMA in, DMA out | 0, 0 |
| Byte copies in | 247, equal to the packets received |
| Byte copies out | 179, equal to the packets sent |
| Word copies out | 0 |

The driver is not a part of AmigaOS but of the [Enhancer Software](../16_updates/enhancer_software.md).

**Which to use.** Start with fixed buffers and one copy per packet: one mapping at start, no alignment cases, no question of who owns the buffer. DMA into the stack's buffers is worth the work only if the copy is a measured bottleneck and the card accepts fragments. No measurement that compares the two on real hardware is known here.

## Interrupts and DMA in a Real Driver

The [example driver](sana2_example_driver.md) has no hardware. With a card, the work is divided like this:

| Event | Place | What to do |
|---|---|---|
| Module init | `dev_Init` | find the card, else fail. `p50x0_eth.device` creates its task `P50x0 Ethernet` here |
| `S2_CONFIGINTERFACE` | unit task | allocate rings, `StartDMA()`, install the interrupt server, set the address, enable receive |
| Interrupt | server | acknowledge the card, `Signal()` the unit task, return nonzero only if the card was the source |
| Signal in the task | unit task | walk the receive ring: `CacheClearE()` or the mapping rules of the PCI guide, `receive()`, give the descriptor back |
| `CMD_WRITE` | unit task | copy into a free transmit buffer, start it. **No free descriptor: keep the request queued** |
| Transmit done | server, then task | reply to the write, take the next one from the queue |
| `S2_OFFLINE`, last close | unit task | stop the card first, then `EndDMA()`, `RemIntServer()`, free the rings |

The way of one packet out of the machine, as the table prescribes it:

```mermaid
sequenceDiagram
    participant S as Stack, in the process that sends
    participant B as BeginIO() of the driver
    participant U as Unit task
    participant I as Interrupt server
    participant N as Network card
    S->>B: CMD_WRITE, one of its write requests
    B->>U: queue the request
    alt a transmit descriptor is free
        U->>S: copy callback: data into the transmit buffer
        U->>N: start the descriptor
        N->>I: interrupt, transmit done
        I->>U: Signal()
        U-->>S: ReplyMsg() with the error fields
        U->>U: take the next write from the queue
    else all descriptors are busy
        Note over U: the request stays queued
        Note over S: no reply, so the stack runs out of write requests and waits
    end
```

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

## Best Practices

1. Keep all lists in the unit task, and let `BeginIO()` only queue or answer at once.
2. Support both the tags of `OpenDevice()` and `S2_SANA2HOOK`.
3. Start the card at `S2_CONFIGINTERFACE`, not at `OpenDevice()`.
4. Begin with fixed buffers and one copy per packet; add DMA into the buffers of the stack only for a measured reason.
5. Keep a write queued when no transmit descriptor is free.
6. At `S2_OFFLINE` return every read and write, the orphan reads too, and keep the event requests.
7. Stop the card before you call `EndDMA()` or free the rings.
8. Return nonzero from the interrupt server only if your card was the source.

## Pitfalls and Antipatterns

### Calling the Copy Function Directly

```c fragment
/* WRONG: the tag holds a pointer to 68k code with register arguments */
BOOL (*copyTo)() = (APTR)IUtility->GetTagData(S2_CopyToBuff, 0, tags);
copyTo(io->ios2_Data, frame, length);
```

```c fragment
/* RIGHT: the emulation runs it; with S2_SANA2HOOK use CallHookPkt() instead */
APTR copyTo = (APTR)IUtility->GetTagData(S2_CopyToBuff, 0, tags);
BOOL ok = (uint8)IExec->EmulateTags(copyTo, ET_RegisterA0, io->ios2_Data,
    ET_RegisterA1, frame, ET_RegisterD0, length, TAG_DONE) != 0;
```

In the first version the processor executes 68k instructions as PowerPC code. For the same reason `ios2_Data` must never be written to directly: only the copy functions know what it refers to.

### Serving Only the First Opener

```c fragment
/* WRONG: the second program that waits for this type never gets a frame */
for (n = b->IExec->GetHead(&b->openers); n; n = b->IExec->GetSucc(n))
    if (deliver(b, &((struct Opener *)n)->reads, f, size, FALSE))
        break;

/* RIGHT: every opener gets its own copy; orphans only what nobody wanted */
for (n = b->IExec->GetHead(&b->openers); n; n = b->IExec->GetSucc(n))
    taken |= deliver(b, &((struct Opener *)n)->reads, f, size, FALSE);
if (!taken)
    deliver(b, &b->orphans, f, size, TRUE);
```

Each opener has its own reads, and each of them gets its own copy of a frame of the type it waits for. Within one opener a frame satisfies one read. `S2_READORPHAN` gets only what no `CMD_READ` wanted.

### Keeping Requests on `S2_OFFLINE`

A stack that takes the interface down waits for its reads. A driver that keeps them blocks the shutdown, and one that forgets the orphan list does so only on some systems. Go through all lists, as `flush_all()` of the example does.

### Answering a Write Before the Data Is Copied

```c fragment
/* WRONG: after the reply the stack may free the buffer */
finish(b, io, 0, 0);
copy(b, io, S2_CopyFromBuff, f + HEADER, io->ios2_Data, io->ios2_DataLength);

/* RIGHT: copy first, then reply */
if (copy(b, io, S2_CopyFromBuff, f + HEADER, io->ios2_Data, io->ios2_DataLength))
    finish(b, io, 0, 0);
else
    finish(b, io, S2ERR_NO_RESOURCES, S2WERR_BUFF_ERROR);
```

Whether to reply after the copy or after the transmission is a trade-off: an early reply frees the stack's buffer sooner but cannot report a transmission error.

### Checking Too Little at Open Time

```c fragment
/* At the start of Open(): an old program may pass a shorter request. */
if (io->ios2_Req.io_Message.mn_Length < sizeof(struct IOSana2Req)) {
    io->ios2_Req.io_Error = IOERR_OPENFAIL;
    return;
}
```

Also refuse promiscuous or exclusive opens when the unit is in use, and later opens while an exclusive one exists.

## Compared with Other Systems

SANA-II was written for AmigaOS on the 68k, and AmigaOS 4 keeps the commands. New for a driver author are the hook, native code and memory that is mapped by an MMU.

| AmigaOS 4 | AmigaOS 3.x | Linux | Where the comparison ends |
|---|---|---|---|
| `CMD_READ` requests waiting in the driver | the same | the receive ring filled with buffers | the requests come from the stack, not from the driver |
| copy hook of `S2_SANA2HOOK` | functions with register arguments in the tags | none: an `sk_buff` travels through the layers | here a function of the stack copies the data at the driver boundary |
| no answer to a write | the same | `netif_stop_queue()` | the stack has a fixed number of write requests, and the driver slows it down by not answering them |
| `S2_ONLINE`, `S2_OFFLINE`, `S2_ONEVENT` | the same | `ndo_open()`, `ndo_stop()`, `netif_carrier_on()` | a program waits for the change with a request |
| `StartDMA()`, `GetDMAList()` | `CachePreDMA()` | `dma_map_single()` | |

A programmer from Linux should not look for a receive backlog in the driver interface: the 32 pending reads are the backlog. A programmer from AmigaOS 3.x must remember that the addresses that go into descriptors are physical addresses from `GetDMAList()`, not pointers. PCI cards read descriptors as little-endian values.[^compare]

## References

- SDK: `devices/sana2.h`, `exec/emulation.h`, `utility/hooks.h`; `exec.doc/EmulateTags`, `exec.doc/IsNative`, `utility.doc/CallHookPkt`
- SANA-II Network Device Driver Specification, revision 3.1 (2002), and the proposals for revisions 4 and 5, in the documentation of the AmigaOS 3.2 NDK
- [SANA-II Revision 7](https://wiki.amigaos.net/wiki/SANA-II_Revision_7), AmigaOS Documentation Wiki: the later text, which includes these proposals
- Roadshow: `AddNetInterface.doc`, `ConfigureNetInterface.doc`, `RemoveNetInterface.doc`, installed with AmigaOS 4.1 in `Documentation/Roadshow`
- x5000-emu, `docs/x5000-peripherals.md` §10 (Ethernet of the Frame Manager, FMan, and `p50x0_eth.device`)

## See Also

- [SANA-II Example Driver](sana2_example_driver.md): code, build and test
- [bsdsocket](bsdsocket.md): the socket API on top of the stack
- [Exec device skeleton](../14_driver_development/exec_device_skeleton.md): the frame around every driver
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
[^compare]: AmigaOS 3.x: [SANA-II on the wiki](https://wiki.amigaos.net/wiki/SANA-II_Revision_7), which holds the older commands and tags as well as `S2_SANA2HOOK`; [`CachePreDMA()`](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node01F3.html). Linux: [`struct sk_buff`](https://docs.kernel.org/networking/skbuff.html), [network devices](https://docs.kernel.org/networking/netdevices.html) for `ndo_open()` and `ndo_stop()`, [networking API](https://docs.kernel.org/networking/kapi.html) for `netif_stop_queue()`, [operational states](https://docs.kernel.org/networking/operstates.html) for `netif_carrier_on()`, [e1000 driver](https://docs.kernel.org/networking/device_drivers/ethernet/intel/e1000.html) as an example of a receive ring, [DMA API](https://docs.kernel.org/core-api/dma-api-howto.html).
[^frame]: Fields from `devices/sana2.h`, where the address arrays have `SANA2_MAX_ADDR_BYTES` entries. Who fills in which field, and the header of 14 bytes, are as in `transmit()` and `deliver()` of the [example driver](sana2_example_driver.md).
