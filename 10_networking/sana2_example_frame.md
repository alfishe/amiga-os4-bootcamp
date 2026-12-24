[← Home](../README.md) · [Networking](README.md)

# SANA-II Example Driver: Frame and Virtual Host — Device Frame, softpeer_answer(), 68k Callers

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 Final Edition, SDK 54.25; both listings are compiled and linked with GCC 11, and were not run

## Overview

This page holds the two files that turn the SANA-II part of [`softpeer.device`](sana2_example_driver.md) into a module that can be loaded: the frame of an Exec device, and the virtual host that answers ARP (Address Resolution Protocol) requests and pings. Read the example article first; it explains what the driver does and lists the SANA-II part, `softpeer.c`.

Both files were written after the run that the example article reports. They compile, and they link with `softpeer.c` without an unresolved symbol, but they were not loaded on a system. Treat them as a starting point that you test yourself, with the checks at the end of the example article.

The frame follows [Exec Device Skeleton](../14_driver_development/exec_device_skeleton.md) wherever it can; that article explains why `Open()` raises the open count before it waits, and why the task ends under `Forbid()`.

## Prerequisites

- [SANA-II Example Driver](sana2_example_driver.md): the first file, and the functions `attach()`, `begin_io()` and `unit_task()` that the frame calls
- [Exec Device Skeleton](../14_driver_development/exec_device_skeleton.md): the `__device` interface, open and close, safe unloading

## Who Calls What

```mermaid
flowchart TB
    subgraph DEV["softpeer_dev.c"]
        OP["dev_Open()"]
        CL["dev_Close()"]
        BI["dev_BeginIO()"]
        AB["dev_AbortIO()"]
    end
    subgraph S2["softpeer.c"]
        AT["attach()"]
        BE["begin_io()"]
        UT["unit_task()"]
        TX["transmit()"]
    end
    subgraph HO["softpeer_host.c"]
        AN["softpeer_answer()"]
    end
    OP -->|"first open: CreateTaskTags()"| UT
    OP --> AT
    BI -->|"all but NSCMD_DEVICEQUERY"| BE
    BE -->|"PutMsg()"| UT
    AB -->|"mark, Signal()"| UT
    CL -->|"last close: quit, Signal(), wait"| UT
    UT --> TX
    TX --> AN
```

*The frame never touches a request list. It marks, queues and signals; the unit task does the rest.*

## The Device Frame

This file is the skeleton with one unit and four changes. `Open()` asks for a request of the size of `struct IOSana2Req`, creates the record of the opener and hands the tag list to `attach()`. It honors `SANA2OPF_MINE`: an exclusive open fails with `IOERR_UNITBUSY` while the unit is in use, and so does every later open while the exclusive one exists. `AbortIO()` only marks the request and sets `abort`, because the request may sit in one of several lists that belong to the task. And `NSCMD_DEVICEQUERY` reports `NSDEVTYPE_SANA2`.[^frame]

```c
/* softpeer_dev.c: the Exec device around the SANA-II part in softpeer.c. */
#include <exec/exec.h>
#include <exec/exectags.h>
#include <exec/interfaces.h>
#include <exec/resident.h>
#include <devices/newstyle.h>
#include <devices/sana2.h>
#include <dos/dos.h>
#include <interfaces/exec.h>
#include <interfaces/utility.h>

#define DEVNAME  "softpeer.device"
#define VERSION  1
#define REVISION 0
#define VSTRING  DEVNAME " 1.0 (24.12.2026)"
#define MAXDATA  1500
#define HEADER   14

/* The same two structures as in softpeer.c; in a project they go into a header. */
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

struct Opener {
    struct Node       node;
    APTR              copyTo, copyFrom;
    struct Hook      *filter;
    struct Sana2Hook *hook;
    struct List       reads;
};

/* in softpeer.c */
extern void unit_task(struct Base *b);
extern void attach(struct Base *b, struct Opener *o, struct IOSana2Req *io);
extern void begin_io(struct Base *b, struct IOSana2Req *io);

int32 _start(STRPTR args UNUSED, int32 len UNUSED, struct ExecBase *sysBase UNUSED)
{
    return RETURN_FAIL;                  /* somebody ran the file in a shell */
}

static uint32 iface_Obtain(struct Interface *Self)
{
    return ++Self->Data.RefCount;
}

static uint32 iface_Release(struct Interface *Self)
{
    return --Self->Data.RefCount;
}

static void cleanup(struct Base *b)
{
    struct ExecIFace *IExec = b->IExec;

    IExec->FreeSysObject(ASOT_MUTEX, b->mutex);      /* NULL is allowed */
    IExec->FreeSysObject(ASOT_MUTEX, b->gate);
    IExec->DropInterface((struct Interface *)b->IUtility);
    IExec->CloseLibrary(b->utilityBase);
}

static APTR dev_Expunge(struct DeviceManagerInterface *Self)
{
    struct Base *b = (struct Base *)Self->Data.LibBase;
    struct ExecIFace *IExec = b->IExec;
    struct Library *lib = &b->dev.dd_Library;
    APTR seglist = (APTR)b->segList;

    if (lib->lib_OpenCnt > 0) {
        lib->lib_Flags |= LIBF_DELEXP;
        return NULL;
    }
    IExec->Remove(&lib->lib_Node);
    cleanup(b);
    IExec->DeleteLibrary(lib);
    return seglist;
}

/* Called with the gate held.  Waits until the task has set up its port. */
static BOOL task_start(struct Base *b)
{
    struct ExecIFace *IExec = b->IExec;

    b->quit = b->abort = FALSE;
    b->configured = b->online = FALSE;
    b->state  = 1;
    b->waiter = IExec->FindTask(NULL);
    b->task   = IExec->CreateTaskTags(DEVNAME, 5, unit_task, 16384, AT_Param1, b, TAG_DONE);
    if (b->task == NULL) {
        b->state = 0;
        return FALSE;
    }
    while (b->state == 1)                /* SIGF_SINGLE may arrive for other reasons */
        IExec->Wait(SIGF_SINGLE);
    return TRUE;
}

static void task_stop(struct Base *b)
{
    struct ExecIFace *IExec = b->IExec;

    b->waiter = IExec->FindTask(NULL);
    b->quit   = TRUE;
    IExec->Signal(b->task, SIGBREAKF_CTRL_C);
    while (b->state != 0)
        IExec->Wait(SIGF_SINGLE);
}

static VOID dev_Open(struct DeviceManagerInterface *Self, struct IORequest *ior,
                     uint32 unitNum, uint32 flags)
{
    struct Base *b = (struct Base *)Self->Data.LibBase;
    struct ExecIFace *IExec = b->IExec;
    struct IOSana2Req *io = (struct IOSana2Req *)ior;
    struct Opener *o;

    ior->io_Error = IOERR_OPENFAIL;
    if (ior->io_Message.mn_Length < sizeof(struct IOSana2Req) || unitNum != 0)
        return;

    IExec->Forbid();
    b->dev.dd_Library.lib_OpenCnt++;     /* keeps Expunge away while we wait */
    IExec->Permit();
    IExec->MutexObtain(b->gate);
    o = IExec->AllocVecTags(sizeof *o, AVT_Type, MEMF_SHARED, AVT_ClearWithValue, 0, TAG_DONE);
    if (b->exclusive || ((flags & SANA2OPF_MINE) && b->unit.unit_OpenCnt > 0))
        ior->io_Error = IOERR_UNITBUSY;  /* somebody has it, or wants it, alone */
    else if (o != NULL && (b->unit.unit_OpenCnt > 0 || task_start(b))) {
        attach(b, o, io);                /* the tag list becomes the cookie */
        o->node.ln_Pri = (flags & SANA2OPF_MINE) ? 1 : 0;   /* remembered for Close() */
        b->exclusive = (flags & SANA2OPF_MINE) != 0;
        b->unit.unit_OpenCnt++;
        b->dev.dd_Library.lib_Flags &= ~LIBF_DELEXP;
        ior->io_Unit  = &b->unit;
        ior->io_Error = IOERR_SUCCESS;
        ior->io_Message.mn_Node.ln_Type = NT_REPLYMSG;   /* "not in use" */
    }
    IExec->MutexRelease(b->gate);
    if (ior->io_Error != IOERR_SUCCESS) {
        IExec->FreeVec(o);               /* NULL is allowed */
        IExec->Forbid();
        b->dev.dd_Library.lib_OpenCnt--;
        IExec->Permit();
    }
}

static APTR dev_Close(struct DeviceManagerInterface *Self, struct IORequest *ior)
{
    struct Base *b = (struct Base *)Self->Data.LibBase;
    struct ExecIFace *IExec = b->IExec;
    struct Opener *o = ((struct IOSana2Req *)ior)->ios2_BufferManagement;
    struct Library *lib = &b->dev.dd_Library;
    APTR seglist = NULL;

    /* The caller has aborted and collected all its requests before, as
       CloseDevice() demands; none of them points to the record any more. */
    IExec->MutexObtain(b->gate);
    IExec->MutexObtain(b->mutex);
    IExec->Remove(&o->node);
    IExec->MutexRelease(b->mutex);
    if (o->node.ln_Pri == 1)
        b->exclusive = FALSE;
    IExec->FreeVec(o);
    ior->io_Device = NULL;               /* catches use after close */
    ior->io_Unit   = NULL;
    if (--b->unit.unit_OpenCnt == 0)
        task_stop(b);
    IExec->MutexRelease(b->gate);

    /* Last: from here on an expunge may free the base and the gate. */
    IExec->Forbid();
    if (--lib->lib_OpenCnt == 0 && (lib->lib_Flags & LIBF_DELEXP))
        seglist = dev_Expunge(Self);
    IExec->Permit();
    return seglist;
}

static const uint16 commands[] = {
    CMD_READ, CMD_WRITE, CMD_FLUSH, S2_DEVICEQUERY, S2_GETSTATIONADDRESS,
    S2_CONFIGINTERFACE, S2_MULTICAST, S2_BROADCAST, S2_ONEVENT, S2_READORPHAN,
    S2_ONLINE, S2_OFFLINE, NSCMD_DEVICEQUERY, S2_SANA2HOOK, 0
};

/* Runs in the caller's task.  Must not wait. */
static VOID dev_BeginIO(struct DeviceManagerInterface *Self, struct IORequest *ior)
{
    struct Base *b = (struct Base *)Self->Data.LibBase;

    if (ior->io_Command == NSCMD_DEVICEQUERY) {
        struct IOStdReq *io = (struct IOStdReq *)ior;    /* this command uses its fields */
        struct NSDeviceQueryResult *q = io->io_Data;

        if (io->io_Length < sizeof *q)
            io->io_Error = IOERR_BADLENGTH;
        else {
            q->SizeAvailable     = sizeof *q;
            q->DeviceType        = NSDEVTYPE_SANA2;
            q->DeviceSubType     = 0;
            q->SupportedCommands = (uint16 *)commands;
            io->io_Actual        = sizeof *q;
            io->io_Error         = IOERR_SUCCESS;
        }
        if (!(io->io_Flags & IOF_QUICK))
            b->IExec->ReplyMsg(&io->io_Message);
        return;
    }
    begin_io(b, (struct IOSana2Req *)ior);
}

static VOID dev_AbortIO(struct DeviceManagerInterface *Self, struct IORequest *ior)
{
    struct Base *b = (struct Base *)Self->Data.LibBase;
    struct ExecIFace *IExec = b->IExec;

    IExec->Forbid();
    if (ior->io_Message.mn_Node.ln_Type == NT_MESSAGE) {  /* queued or in a list */
        ior->io_Error = IOERR_ABORTED;   /* the task replies; see flush_all() */
        b->abort = TRUE;
        IExec->Signal(b->task, SIGBREAKF_CTRL_C);
    }
    IExec->Permit();
}

static struct Library *dev_Init(struct Library *lib, APTR seglist, struct Interface *exec)
{
    struct Base *b = (struct Base *)lib;
    struct ExecIFace *IExec = (struct ExecIFace *)exec;

    lib->lib_Node.ln_Type = NT_DEVICE;
    lib->lib_Node.ln_Pri  = 0;
    lib->lib_Node.ln_Name = (STRPTR)DEVNAME;
    lib->lib_Flags        = LIBF_SUMUSED | LIBF_CHANGED;
    lib->lib_Version      = VERSION;
    lib->lib_Revision     = REVISION;
    lib->lib_IdString     = (APTR)VSTRING;

    b->segList = (BPTR)seglist;
    b->IExec   = IExec;
    IExec->NewList(&b->openers);
    IExec->NewList(&b->events);
    IExec->NewList(&b->orphans);
    b->gate  = IExec->AllocSysObjectTags(ASOT_MUTEX, TAG_DONE);
    b->mutex = IExec->AllocSysObjectTags(ASOT_MUTEX, TAG_DONE);
    b->utilityBase = IExec->OpenLibrary("utility.library", 50);
    if (b->utilityBase != NULL)
        b->IUtility = (struct UtilityIFace *)IExec->GetInterface(b->utilityBase, "main", 1, NULL);
    if (b->gate == NULL || b->mutex == NULL || b->IUtility == NULL) {
        cleanup(b);                      /* a driver for a card also ends here without one */
        IExec->DeleteLibrary(lib);
        return NULL;
    }
    return lib;
}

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
    { CLT_DataSize,      sizeof(struct Base) },
    { CLT_InitFunc,      (uint32)dev_Init },
    { CLT_Interfaces,    (uint32)interfaces },
    { CLT_NoLegacyIFace, TRUE },         /* no 68k jump table: native callers only */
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

`SANA2OPF_PROM`, the promiscuous mode, needs nothing here: without a card there is no address filter to switch off. A driver for a card switches the filter of the card off at this point. The specification ties the mode to an exclusive open, so such a driver refuses the flag without `SANA2OPF_MINE`.

### Does a SANA-II Driver Need a 68k Jump Table?

Not for Roadshow. The frame passes `CLT_NoLegacyIFace`, so the device has only the `__device` interface and no table of 68k entry points, and the stack of AmigaOS 4 works with such a device: `AddNetInterface`, `ping` and the stack's own process all reach `BeginIO()` through `SendIO()`, `DoIO()` and `AbortIO()` of exec. What stays 68k in Roadshow's use of a driver is the opposite direction, the copy functions in the tag list, and `copy()` handles those.

A 68k table matters only if a 68k program opens the driver itself: a 68k network stack, or an old tool that reads packets through SANA-II. Such a device must be created without `CLT_NoLegacyIFace` and with a 68k vector table; how that table is built is shown in [A 68k Jump Table for a Native Library](../04_executables/library_68k_jump_table.md#a-device). No device with such a table was built here, and which of the shipped network drivers have one was not examined.[^legacy]

## The Virtual Host

`softpeer_answer()` gets a complete frame and its length, writes the reply over it and returns TRUE; it returns FALSE if the host has nothing to say. The reply has the same length as the request, which is what `transmit()` assumes when it passes the frame on to `receive()`. The length is tested before every read: a frame that is shorter than the headers it claims to have gets no answer, where it would otherwise be completed by bytes of an earlier frame in the driver's buffer.

```c
/* softpeer_host.c: the virtual host x.y.z.2 at the other end of the cable.
   It answers ARP requests for an address that ends in .2, and pings to it. */
#include <exec/types.h>

#define HEADER 14                        /* destination, source, type */

static const uint8 host_mac[6] = { 0x02, 0, 0, 0, 0, 0x02 };

static uint32 get16(const uint8 *p)
{
    return p[0] << 8 | p[1];
}

static void bytes(uint8 *to, const uint8 *from, uint32 n)
{
    while (n--)
        to[n] = from[n];
}

/* Internet checksum: one's complement sum of 16-bit words. */
static uint32 checksum(const uint8 *p, uint32 n)
{
    uint32 sum = 0;

    for (; n > 1; p += 2, n -= 2)
        sum += get16(p);
    if (n)
        sum += p[0] << 8;
    while (sum >> 16)
        sum = (sum & 0xFFFF) + (sum >> 16);
    return ~sum & 0xFFFF;
}

/* frame: a complete Ethernet frame of size bytes.  Returns TRUE if the
   host answers; the reply then stands in the same buffer, same length. */
BOOL softpeer_answer(uint8 *frame, uint32 size)
{
    uint8 *p = frame + HEADER, ip[4];

    if (size < HEADER + 20)              /* too short for either header */
        return FALSE;
    switch (get16(frame + 12)) {
    case 0x0806:                         /* ARP for Ethernet and IPv4 */
        if (size < HEADER + 28)          /* the ARP packet has 28 bytes */
            return FALSE;
        if (get16(p) != 1 || get16(p + 2) != 0x0800 || p[4] != 6 || p[5] != 4)
            return FALSE;
        if (get16(p + 6) != 1 || p[27] != 2)   /* a request, and for x.y.z.2 */
            return FALSE;                /* the stack also asks for its own address */
        bytes(ip, p + 24, 4);            /* the address that was asked for */
        bytes(p + 18, p + 8, 10);        /* target := sender, hardware and IP */
        bytes(p + 8, host_mac, 6);       /* sender := the host */
        bytes(p + 14, ip, 4);
        p[7] = 2;                        /* operation: reply */
        break;
    case 0x0800: {                       /* IPv4: only ICMP echo to x.y.z.2 */
        uint32 hlen = (p[0] & 0x0F) * 4, total = get16(p + 2);
        uint8 *icmp = p + hlen;

        if (p[0] >> 4 != 4 || hlen < 20 || total < hlen + 8 || total > size - HEADER)
            return FALSE;
        if (p[9] != 1 || p[19] != 2 || (get16(p + 6) & 0x3FFF) || icmp[0] != 8)
            return FALSE;                /* not ICMP, not for us, a fragment, no request */
        bytes(ip, p + 12, 4);            /* swap source and destination; */
        bytes(p + 12, p + 16, 4);        /* the header checksum stays valid */
        bytes(p + 16, ip, 4);
        icmp[0] = 0;                     /* echo reply */
        icmp[2] = icmp[3] = 0;
        total = checksum(icmp, total - hlen);
        icmp[2] = total >> 8;
        icmp[3] = total;
        break;
    }
    default:
        return FALSE;
    }
    bytes(frame, frame + 6, 6);          /* back to the sender */
    bytes(frame + 6, host_mac, 6);
    return TRUE;
}
```

The test `p[27] != 2` is not a detail. When an interface comes up, the stack asks by ARP for its **own** address, to find out whether another machine already uses it. A host that answered every ARP request would claim that address.[^probe]

## Pitfalls

### The Host That Answers Everything

```c fragment
/* WRONG: replies to every ARP request, also to the stack's question about its own address */
if (get16(p + 6) != 1)
    return FALSE;
```

```c fragment
/* RIGHT: only for the address of the virtual host */
if (get16(p + 6) != 1 || p[27] != 2)
    return FALSE;
```

With the first version the stack is told that its own address is in use by another machine.

### Closing With Requests Still Out

`dev_Close()` frees the record of the opener. A read of that opener that still waits in a list keeps a pointer to the record in `ios2_BufferManagement`, and `deliver()` follows it at the next frame. The rule of `CloseDevice()` is therefore a hard one here: `AbortIO()` and `WaitIO()` for every request first ([Device Model](../09_devices/device_model.md)). A driver that wants to survive a careless caller goes through its lists in `Close()`, under the mutex, and replies what belongs to this opener.

## References

- SDK: `devices/sana2.h`, `devices/newstyle.h`, `exec/exectags.h`, `exec/resident.h`
- RFC 826 (ARP), RFC 791 (IPv4), RFC 792 (ICMP), RFC 1071 (Internet checksum)

## See Also

- [SANA-II Example Driver](sana2_example_driver.md): the SANA-II part, build, test, troubleshooting
- [SANA-II Network Drivers](sana2_drivers.md): the rules behind the code
- [Exec Device Skeleton](../14_driver_development/exec_device_skeleton.md): the frame, explained step by step
- [Writing a Library](../04_executables/writing_a_library.md): resident tag and `CreateLibrary()` tags

[^legacy]: `CLT_NoLegacyIFace` and `CLT_Vector68K` in `exec/exectags.h`. That Roadshow works with a device without a 68k table follows from the run of the example, whose frame was built like the skeleton; that the functions of the tags are 68k code is in [SANA-II Network Drivers](sana2_drivers.md#what-roadshow-sends).
[^probe]: The two ARP frames that follow `S2_CONFIGINTERFACE` are in the log of [What Roadshow Sends](sana2_drivers.md#what-roadshow-sends); that they ask for the interface's own address is our reading, their content was not recorded. Frame layouts: RFC 826 (ARP), RFC 791 (IPv4), RFC 792 (ICMP), RFC 1071 (checksum).
[^frame]: `SANA2OPF_MINE` and `SANA2OPF_PROM` in `devices/sana2.h`, `NSDEVTYPE_SANA2` and `struct NSDeviceQueryResult` in `devices/newstyle.h`; the flags, the tie of the promiscuous mode to an exclusive open and the refusal of a request that is too short from the SANA-II specification, revision 3.1, §6 and its entry for `OpenDevice`, which the [wiki text of revision 7](https://wiki.amigaos.net/wiki/SANA-II_Revision_7) repeats. The specification is not part of the SDK 54.25. `IOERR_UNITBUSY` for a refused exclusive open is the choice of this example; we found no code named for it. Compiled and linked with GCC 11 together with `softpeer.c`; not loaded on a system.
