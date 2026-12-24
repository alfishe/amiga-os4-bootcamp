[← Home](../README.md) · [Driver Development](README.md)

# Block Device Driver — Commands, Geometry, Media Change, What the Mounter and File Systems Expect

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 Final Edition, SDK 54.25. The requirements are collected from the SDK and from drivers observed on emulated machines; the example compiles and was not run

## Overview

A block device driver is an Exec device that stores and returns numbered sectors: a disk, a memory card, a USB stick, an optical drive. File systems sit on top of it and never touch the hardware themselves. This guide says what such a driver has to answer so that the system finds its media, mounts the partitions on them and survives a medium that is pulled out.

You need two things first. The frame of the device (open, close, unit task, quick I/O, abort, unload) is the one in [Exec Device Skeleton](exec_device_skeleton.md), and this guide only replaces the commands inside it. The caller's view of the same commands is in [Block Storage](../09_devices/block_storage.md); read its command table once, because it shows what the shipped drivers really do.

The contract is older than the machines. Every disk driver of AmigaOS 4 still speaks the command set of the floppy driver `trackdisk.device`, extended by 64-bit offsets, by SCSI pass-through and by four commands for the mounter. **No single SDK document lists what a new driver must implement.** The list below is therefore put together from three kinds of evidence, and each row says which one it rests on: what the header or autodoc demands, what the system's own callers were seen to send, and what the shipped drivers have in common.

The second half of the job has nothing to do with sectors. A driver has to tell the system that a unit exists, give every inserted medium a unit number that nobody still holds, and wake the file systems when a medium comes or goes. On the X5000 the partner for all of this is mounter.library.

---

## Who Talks to a Block Driver

Three callers matter. The **mounter** opens a unit as soon as the driver announces it, asks for the geometry, reads the partition table and creates DOS devices. Each **file system** then opens the unit again for its partition and sends reads and writes. A **disk tool** opens the unit directly and may send anything, above all SCSI commands.

```mermaid
sequenceDiagram
    participant D as Block driver
    participant M as Mounter Task
    participant F as File system
    Note over D: medium found
    D->>M: AnnounceDevice(name, unit 3)
    M->>D: OpenDevice(), NSCMD_DEVICEQUERY
    M->>D: geometry, reads of the first blocks
    M-->>D: hook: first scan done
    M->>F: DOS device created
    F->>D: OpenDevice(), TD_ADDCHANGEINT
    F->>D: reads and writes
    Note over D: medium removed
    D->>F: Cause() the change interrupt
    D->>M: DenounceDevice(name, unit 3)
    Note over D: medium found again,<br/>unit 3 still open
    D->>M: AnnounceDevice(name, unit 4)
    M->>D: read the partition table of unit 4
    M->>D: NSCMD_TD_CHANGEUNIT to 3
    D->>F: Cause() the change interrupt
```

*The second half is the part that the floppy contract never had: a number per medium, and the mounter moving a known medium back to its old number.*

What each caller was seen to send, or is documented to send:[^callers]

| Caller | Commands | How we know |
|---|---|---|
| mounter.library 53.19 | `NSCMD_DEVICEQUERY`; `NSCMD_TD_GETGEOMETRY64` if listed there, else `TD_GETGEOMETRY`; single-block reads of blocks 0 to 15, 0 and 1; `NSCMD_TD_CHANGEUNIT` for a medium it knows | its code, and the trace of an emulated disk and disc |
| mounter.library, optical drives | through `HD_SCSICMD`: TEST UNIT READY up to 15 times, READ CAPACITY(10), READ TOC | its code, and the packet trace of an emulated drive |
| diskcache.library 3.31 for SmartFilesystem | `NSCMD_TD_READ64` and the matching write, with `DoIO()`, in pieces of at most 64 KiB | its code, and a controller trace |
| CDFileSystem 53.4 | block reads; through `HD_SCSICMD`: READ TOC, READ CD MSF, READ CD-DA, MODE SELECT(6) | its code, and the packet trace |
| any file system on a removable medium | `TD_ADDCHANGEINT`, then status commands from the interrupt | `trackdisk.doc`; which file system sends which status command was not recorded |
| FastFileSystem, NGFS, CrossDOS | not recorded command by command | – |

The last row is a real gap, not modesty. Nobody has traced these file systems at the level of Exec commands for this base. The practical answer is the next section.

---

## The Command Set

Take the commands that the shipped drivers of two generations have in common, and add the mounter's commands if your media can be removed. `p5020sata.device` 54.69 (X5000) and the IDE drivers `peg2ide.device` and `sii3112ide.device` 53.22 (Pegasos II, Sam460ex) all boot their emulated machines. A command that one of them lacks cannot be a condition for a working disk on that kind of machine.[^core]

| Command | Number | Where to handle it | Status |
|---|---|---|---|
| `NSCMD_DEVICEQUERY` | 0x4000 | `BeginIO`, at once | **Required.** Callers choose their commands from its list |
| `NSCMD_TD_READ64`, `NSCMD_TD_WRITE64` | 0xC000, 0xC001 | unit task | **Required.** The only 64-bit read that all tested hard disk drivers share; the system's cache library uses it |
| `CMD_READ`, `CMD_WRITE` | 2, 3 | unit task | **Required.** In every driver; reaches the first 4 GiB only |
| `TD_GETGEOMETRY` | 22 | `BeginIO` | **Required.** In every driver; the mounter falls back to it |
| `TD_CHANGENUM`, `TD_CHANGESTATE`, `TD_PROTSTATUS` | 13, 14, 15 | `BeginIO` | **Required.** In every driver; the autodoc allows them inside a change interrupt, so they must not wait |
| `TD_ADDCHANGEINT`, `TD_REMCHANGEINT` | 20, 21 | `BeginIO` | **Required.** In every driver, also for fixed disks |
| `TD_FORMAT`, `NSCMD_TD_FORMAT64` | 11, 0xC003 | unit task | In every driver. For a disk it is a write |
| `TD_MOTOR`, `CMD_CLEAR` | 9, 5 | `BeginIO` | In every driver. Success without action is enough |
| `HD_SCSICMD` | 28 | unit task | In every driver. See [Step 5](#step-5-hd_scsicmd) for how little a disk has to imitate |
| `CMD_UPDATE` | 4 | unit task, if it flushes | SATA and USB have it, the two IDE drivers do not |
| `NSCMD_TD_GETGEOMETRY64` | 0xA004 | `BeginIO` | Needed above 2^32 sectors. SATA and USB have it, the IDE drivers do not |
| `NSCMD_TD_CHANGEUNIT` | 0xA005 | unit task | Needed for removable media under the mounter. SATA and USB have it |
| `NSCMD_TD_ADDSTATCALLBACK`, `NSCMD_TD_REMSTATCALLBACK` | 0xA006, 0xA007 | – | Optional; only `usbdisk.device` has them |
| `TD_SEEK`, `NSCMD_TD_SEEK64`, `TD_EJECT`, `ETD_*`, `TD_READ64` family (24 to 27) | | – | Leave out. `trackdisk.h` calls the last family deprecated and tells clients to use the `NSCMD_` numbers |

Every other number gets `IOERR_NOCMD` (−3). Never return success for a command you do not carry out: [Block Storage](../09_devices/block_storage.md#6-the-silent-no) shows what a caller makes of that.

---

## Steps

Each step names the place in the skeleton that changes. The code is in [Complete Example](#complete-example-the-commands-of-a-ram-backed-unit).

### Step 1: Answer the Query as a Trackdisk Device

Return `NSDEVTYPE_TRACKDISK` (5) and the list of commands you really implement. The mounter decides from this list whether to send `NSCMD_TD_GETGEOMETRY64`, and a careful caller checks it for `NSCMD_TD_READ64` before it trusts a 64-bit read. The list is the contract; a number in it that the dispatcher does not know is a bug.

### Step 2: Reads, Writes and the 64-Bit Offset

`io_Offset` is a byte offset, `io_Length` a byte count, and both must be multiples of the sector size. The 64-bit commands use the same request and put the upper half of the offset into `io_Actual`:

```c fragment
/* Excerpt from the example: the unit task takes a request from its port */
uint64 offset = ((uint64)io->io_Actual << 32) | io->io_Offset;
```

This collides with one line of the skeleton. Its `BeginIO` starts with `io->io_Actual = 0`, which is right for a sampler and destroys half of the address here. **Read `io_Actual` before anything clears it**, and set it to the number of bytes moved when the command is done.

Slow commands go to the unit task exactly as `CMD_READ` does in the skeleton: clear `IOF_QUICK`, `PutMsg()` to the unit port, do not touch the request again. On completion `io_Actual` holds the bytes transferred. Careful callers compare it with the length, so a driver that reports an error after a partial transfer should say how far it got.

Buffers are whatever the caller has: unaligned, on a stack, or spread over several physical pieces. A driver that transfers by DMA pins them with `StartDMA()` and copies through a buffer of its own when the alignment does not fit; `p5020sata.device` does that below 64 bytes of alignment. The calls are in [PCI Drivers](pci_drivers.md#step-6-prepare-memory-for-dma) and [Caches and DMA](../17_powerpc/caches_and_dma.md).

### Step 3: Geometry

`TD_GETGEOMETRY` fills a structure that the caller supplies in `io_Data`, with `io_Length` set to its size:

```c sdk=devices/trackdisk.h
struct DriveGeometry
{
    ULONG dg_SectorSize;   /* in bytes */
    ULONG dg_TotalSectors; /* total # of sectors on drive */
    ULONG dg_Cylinders;    /* number of cylinders */
    ULONG dg_CylSectors;   /* number of sectors/cylinder */
    ULONG dg_Heads;        /* number of surfaces */
    ULONG dg_TrackSectors; /* number of sectors/track */
    ULONG dg_BufMemType;   /* preferred buffer memory type */
    UBYTE dg_DeviceType;   /* codes as defined in the SCSI-2 spec*/
    UBYTE dg_Flags;        /* flags, including removable */
    UWORD dg_Reserved;
};
```

| Field | What to write | Why |
|---|---|---|
| `dg_SectorSize` | the real sector size: 512, 2048 for a disc, 4096 | callers size their buffers and offsets by it |
| `dg_TotalSectors` | the sector count; 0xFFFFFFFF if it does not fit | the SATA driver was seen to report this ceiling for a 5 TiB disk |
| `dg_Cylinders`, `dg_Heads`, `dg_TrackSectors`, `dg_CylSectors` | cylinders = sectors, the other three 1 | the header calls the total the most accurate of its three descriptions; SATA and USB report this shape. Their product must equal the total |
| `dg_BufMemType` | a `MEMF_` type that callers should use for buffers | what the shipped drivers put here was not recorded; the example uses `MEMF_SHARED` |
| `dg_DeviceType` | `DG_DIRECT_ACCESS` (0) for a disk, `DG_CDROM` (5) for an optical drive | callers use it to decide whether SCSI commands make sense |
| `dg_Flags` | `DGF_REMOVABLE` if the medium can leave the drive | |

Keep "one head, one sector per track" for every size. The SATA driver switches to 8 sectors per track above 2^32 sectors, and the mounter then places every GPT partition of such a disk at eight times its offset; the USB driver, which always reports 1, has no such problem.[^geometry]

The 64-bit variant is defined next to the mounter, not in the trackdisk header:

```c sdk=libraries/mounter.h
struct DriveGeometry64
{
    uint32 dg_SectorSize; 					/* in bytes */
    uint64 dg_Reserved1;					/* 0 */
    uint64 dg_TotalSectors;					/* total # of sectors on drive */
    const struct TagItem *dg_BufMemTags;	/* tags describing the preferred buffer memory type more detailed than BufMemType */
    uint8 dg_DeviceType;					/* codes as defined in the SCSI-2 spec */
    uint8 dg_Flags;							/* flags, including removable */
    uint16 dg_Reserved2;					/* 0 */
};
```

There are no cylinders in it. Which tags `dg_BufMemTags` may carry and whether a caller accepts `NULL` is not documented; not tested here. The example passes `NULL`.

Both commands fail with `TDERR_DiskChanged` (29) while the unit has no medium, because there is nothing to describe.

### Step 4: Status Commands and the Change Interrupt

Three commands report through `io_Actual` and must be answered inside `BeginIO`, because `trackdisk.doc` allows a change interrupt to send them with `IOF_QUICK`:

| Command | `io_Actual` |
|---|---|
| `TD_CHANGESTATE` | 0 if a medium is present, anything else if not |
| `TD_CHANGENUM` | a counter that goes up at each insertion and each removal |
| `TD_PROTSTATUS` | 0 if writable, non-zero if protected |

`TD_ADDCHANGEINT` is the only command that the driver does not answer. The caller sends it with `SendIO()` and a `struct Interrupt` in `io_Data`; the driver keeps the request and calls `IExec->Cause()` on that interrupt at each change. The request comes back only when the caller sends `TD_REMCHANGEINT` **with the same request**.[^changeint]

That last rule has a consequence for the implementation that the autodoc does not spell out. When `TD_REMCHANGEINT` arrives, its request is still linked into your list of kept requests. Unlink it first, then complete it. A dispatcher that sends every command to the unit port with `PutMsg()` would link the node into a second list and corrupt both. The example therefore handles both commands in `BeginIO`, with interrupts disabled around the list operation, and never passes them on. It also checks that the request really is in the list: a caller that sends `TD_REMCHANGEINT` in a different request would otherwise make `Remove()` follow stale pointers.

Implement the pair for a fixed disk as well. The SATA driver lists it for disks that cannot be removed, and a caller written for removable media sends it to any driver; whether one of the file systems fails without it was not tried. The list simply never fires.

### Step 5: HD_SCSICMD

`io_Data` points to this structure, `io_Length` is its size:

```c sdk=devices/scsidisk.h
struct SCSICmd
{
    UWORD *scsi_Data;        /* word aligned data for SCSI Data Phase */
    ULONG  scsi_Length;      /* even length of Data area */
    ULONG  scsi_Actual;      /* actual Data used */
    UBYTE *scsi_Command;     /* SCSI Command (same options as scsi_Data) */
    UWORD  scsi_CmdLength;   /* length of Command */
    UWORD  scsi_CmdActual;   /* actual Command used */
    UBYTE  scsi_Flags;       /* includes intended data direction */
    UBYTE  scsi_Status;      /* SCSI status of command */
    UBYTE *scsi_SenseData;   /* sense data: filled if SCSIF_[OLD]AUTOSENSE */
    UWORD  scsi_SenseLength; /* size of scsi_SenseData, also bytes to */
    UWORD  scsi_SenseActual; /* amount actually fetched (0 means no sense) */
};
```

The driver reads `scsi_Command`, `scsi_CmdLength`, `scsi_Data`, `scsi_Length`, `scsi_Flags` and the two sense fields, and writes four fields of the structure and `io_Error`:

| Field | The driver writes |
|---|---|
| `scsi_Actual` | bytes of data really transferred |
| `scsi_CmdActual` | bytes of the command block used, normally `scsi_CmdLength` |
| `scsi_Status` | the SCSI status byte: 0 for GOOD, 2 for CHECK CONDITION |
| `scsi_SenseActual` | bytes of sense data stored, if `SCSIF_AUTOSENSE` was set and the status is CHECK CONDITION; else 0 |
| `io_Error` | 0, or `HFERR_BadStatus` (45) together with a status that is not GOOD |

How much SCSI a driver owes depends on what is behind it:[^scsi]

- **A drive that speaks SCSI or ATAPI itself** (optical drive, USB mass storage): pass the command block through. That is what makes CDFileSystem work on your driver without knowing it.
- **A disk that does not**: imitate a few commands and refuse the rest with `IOERR_NOCMD`. `p5020sata.device` 54.69 imitates exactly three on a SATA disk, TEST UNIT READY (0x00), INQUIRY (0x12) and READ CAPACITY(10) (0x25), and the X5000 boots from it. Tools that need MODE SENSE or START STOP UNIT fail on such a driver, which is a known limit and not a defect of yours.

Set `scsi_Actual`. Two shipped drivers leave it at 0 after delivering data, and every caller has to work around that ([CD and Optical Drives](../09_devices/cd_and_optical.md#1-the-untold-length)). All multi-byte values in SCSI data are big-endian, like the processor, but they are not aligned: write them byte by byte.

### Step 6: Error Codes

`io_Error` is a signed byte. Negative values are the general ones of `exec/errors.h`, positive ones belong to the device class:

| Situation | Code | Value | Basis |
|---|---|---|---|
| Unknown command | `IOERR_NOCMD` | −3 | header; SATA driver |
| Length not a multiple of the sector size, or range beyond the end | `IOERR_BADLENGTH` | −4 | SATA driver answered −4 for an offset beyond an 8 GB disk |
| Offset not a multiple of the sector size, or not expressible | `IOERR_BADADDRESS` | −5 | SATA driver; `usbdisk.device` beyond block 2^32 |
| `NSCMD_TD_CHANGEUNIT` to a number in use | `IOERR_UNITBUSY` | −6 | comment in `libraries/mounter.h` |
| Request ended by `AbortIO()` | `IOERR_ABORTED` | −2 | header; see the skeleton |
| No medium | `TDERR_DiskChanged` | 29 | header: "no disk in the drive" |
| Write to a protected medium | `TDERR_WriteProt` | 28 | header |
| Medium or drive failed | `TDERR_NotSpecified` | 20 | header: "general catchall" |
| SCSI command ended with a bad status | `HFERR_BadStatus` | 45 | `devices/scsidisk.h` |

Which code each file system turns into which requester is not recorded here. The `TDERR_` names for sector headers and checksums describe floppy tracks and have no use in a disk driver.[^errors]

### Step 7: A Unit Number per Medium

On a fixed disk a unit is a disk, and this step is empty. With removable media the rule comes from the mounter's documentation: **a unit number that a client still has open must not be given to another insertion, not even of the same medium.** A file system that still holds unit 3 would otherwise read a foreign medium through its old request without ever being told.[^unit]

So a unit structure is a number plus, at most, one medium, and the two are attached and detached at run time:

| Event | The driver |
|---|---|
| Medium found | takes a unit that has no medium and no opener, attaches the medium, raises the change counter, announces the unit |
| Medium gone | detaches it, raises the counter, fires the change interrupts of that unit, denounces the unit. Requests in flight end with `TDERR_DiskChanged`. The unit structure stays as long as it is open |
| `NSCMD_TD_CHANGEUNIT` on unit *n*, `io_Offset` = *k* | moves the medium of *n* to unit *k* and fires the change interrupts of both; `IOERR_UNITBUSY` if *k* has a medium. `io_Offset` = −1 asks for a number never used before |
| `OpenDevice()` for a unit without medium and without openers | may fail; the SATA driver does that for an empty optical drive |

The mounter sends `NSCMD_TD_CHANGEUNIT` when the partition list of a newly announced unit equals that of a unit without medium on the same driver. After the move the file system on the old number finds its volume again, and open locks become valid ([Disks and Partitions](../09_devices/disks_and_partitions.md#unplugging-and-plugging-again)). Without the command everything still works, but each insertion creates new DOS devices and the old ones stay empty for good.

The header documents the command in one comment: the new number is in `io_Offset`, −1 stands for a new one, `IOERR_UNITBUSY` is a possible answer. It also defines a `struct ChangeUnit` with a unit number and a block range, for making "parts of" a medium available under a number; no comment says which command takes it, and we did not find a caller. The example implements the `io_Offset` form only. What the mounter does with its own open on unit *n* after a successful move is not established either.

### Step 8: Announce the Unit

A unit that nobody announces is invisible on a system that uses the mounter. The call is in mounter.library, interface `main`:

```c fragment
/* Excerpt: prototypes from interfaces/mounter.h, without the Self argument */
BOOL AnnounceDeviceTags(CONST_STRPTR execDeviceName, uint32 unit, ...);
VOID DenounceDevice(CONST_STRPTR execDeviceName, uint32 unit);
```

- **The name** is the one `OpenDevice()` takes. The mounter keeps the pointer, so the string must live until the unit is denounced.[^announce]
- **The call does not wait.** It sends a message to the mounter's task and returns `TRUE` if that worked. The mounter then opens the unit like any other client, so `Open()` must already succeed.
- **After the call the mounter owns the unit.** Finish your own tests on the medium before, and do not reuse the number until you have denounced it and the mounter has closed it.
- **`MNTA_AnnounceCompletedHook`** names a `struct Hook` that the mounter calls once, when its first scan of the unit is over. Object and message are `NULL`, so the hook's own `h_Data` is the only way to know which unit is meant. A driver for a boot disk announces from its init code and must wait for this hook, or `strap` may look at an empty list of boot nodes ([DOS Boot](../02_boot/dos_boot.md#1-the-early-return)). The mounter has no time limit of its own; the driver supplies one.
- **`MNTA_DosNamePrefixHint`** proposes the prefix of the DOS names, such as `"USB"` for `USB0:`.
- **`DenounceDevice()`** reports that the medium of a unit is gone.

The hook runs in the mounter's context, later than you may expect: after a timeout your init code has long returned. The `struct Hook` and what `h_Data` points to must therefore outlive the wait. In the example both are in the unit structure, and the hook signals a task only while one is registered.

**Priority.** As a Kickstart module such a driver starts after mounter.library (resident priority −45) and before `strap` (−60); `p5020sata.device` uses −46 ([Resident Modules](../02_boot/resident_modules.md#choosing-flags-and-priority-for-a-new-module)). A driver loaded from disk can announce at any time.

**Where there is no mounter.** The Kickstarts of the emulated Pegasos II and Sam460ex systems contain no mounter.library; there the resident `diskboot` opens the drivers named in the file `diskboot.config` and tries their units ([DOS Boot](../02_boot/dos_boot.md#two-ways-to-find-a-disk)). For a driver that means: `OpenLibrary("mounter.library", 0)` may return `NULL`, and that is not an error. Announce when the library is there. In both cases keep `OpenDevice()` working for every unit that has a medium, which is all that `diskboot` asks for. What else `diskboot` expects of a driver, for example fixed unit numbers from 0 up, was not examined.

---

## Complete Example: The Commands of a RAM-Backed Unit

This file is the storage part of a driver whose medium is a block of memory. It is meant to be compiled together with the skeleton and contains three entry points for it. **It compiles; it was not run**, and no file system has been mounted on it.

| Function | Called from | In the skeleton it replaces |
|---|---|---|
| `block_quick()` | `dev_BeginIO()`, first line | the two assignments at its top (so that `io_Actual` is not cleared) and the `switch`. `Q_QUEUE`: clear `IOF_QUICK` and `PutMsg()` to the unit port. `Q_DONE`: reply unless `IOF_QUICK` is set. `Q_KEPT`: return at once |
| `block_slow()` | the unit task, for each request from its port | `fill()` and the timer that plays the hardware; the task replies afterwards |
| `block_media_changed()` | the task that watches the hardware, when a medium comes or goes, with the mutex of `dev_Open()` held | – |
| `block_open_mounter()`, `block_announce()` | the init function or the unit task, with a timer request of that task | – |

Two parts of the skeleton do not carry over and are not in this file. Its unit task starts at the first `OpenDevice()` and ends at the last close; a block driver must notice a medium and announce the unit while nobody has it open, so its task starts in the init function and lives as long as the device. And `dev_Open()` counts openers under the device's mutex, so the code that picks a unit "without openers" has to hold the same mutex, or an open can slip in between the test and the attachment. Both follow from the text of the two articles; like the rest of the example they were not run.

```c
#include <exec/exec.h>
#include <exec/errors.h>
#include <exec/interrupts.h>
#include <devices/newstyle.h>
#include <devices/scsidisk.h>
#include <devices/timer.h>
#include <devices/trackdisk.h>
#include <libraries/mounter.h>
#include <utility/hooks.h>
#include <interfaces/exec.h>
#include <interfaces/mounter.h>

#define SECTOR 512

struct Medium
{
    uint8 *data;                     /* sectors * SECTOR bytes */
    uint64 sectors;
    BOOL   writeProtected;
};

struct BlockUnit
{
    struct Unit            unit;         /* must be first: io_Unit points here */
    struct ExecIFace      *IExec;
    struct Medium *volatile medium;      /* NULL: no medium in this unit */
    volatile uint32        changeCount;
    struct List            changeInts;   /* requests kept by TD_ADDCHANGEINT; NewList() at init */
    struct Hook            scanned;      /* for the mounter, see block_announce() */
    struct Task *volatile  announcer;    /* task that waits for the first scan */
    uint32                 announceMask;
};

enum { Q_DONE, Q_KEPT, Q_QUEUE };

static const uint16 commands[] =
{
    CMD_READ, CMD_WRITE, CMD_UPDATE, CMD_CLEAR,
    TD_MOTOR, TD_FORMAT, TD_CHANGENUM, TD_CHANGESTATE, TD_PROTSTATUS,
    TD_ADDCHANGEINT, TD_REMCHANGEINT, TD_GETGEOMETRY, HD_SCSICMD,
    NSCMD_DEVICEQUERY, NSCMD_TD_READ64, NSCMD_TD_WRITE64, NSCMD_TD_FORMAT64,
    NSCMD_TD_GETGEOMETRY64, NSCMD_TD_CHANGEUNIT, 0
};

/* ---- part 1: called from BeginIO(), in the caller's context; must not wait ---- */

int32 block_quick(struct BlockUnit *u, struct IOStdReq *io)
{
    struct ExecIFace *IExec = u->IExec;
    struct Medium *m = u->medium;

    io->io_Error = IOERR_SUCCESS;        /* io_Actual stays: upper half of a 64-bit offset */
    switch (io->io_Command)
    {
        case NSCMD_DEVICEQUERY:
        {
            struct NSDeviceQueryResult *q = io->io_Data;
            if (q == NULL || io->io_Length < sizeof(*q))
            {
                io->io_Error = IOERR_BADLENGTH;
                break;
            }
            q->SizeAvailable     = sizeof(*q);
            q->DeviceType        = NSDEVTYPE_TRACKDISK;
            q->DeviceSubType     = 0;
            q->SupportedCommands = (uint16 *)commands;
            io->io_Actual        = sizeof(*q);
            break;
        }
        case TD_CHANGENUM:
            io->io_Actual = u->changeCount;
            break;
        case TD_CHANGESTATE:
            io->io_Actual = (m != NULL) ? 0 : 1;      /* 0 means: medium present */
            break;
        case TD_PROTSTATUS:
            if (m == NULL)
                io->io_Error = TDERR_DiskChanged;
            else
                io->io_Actual = m->writeProtected ? 1 : 0;
            break;
        case TD_GETGEOMETRY:
        {
            struct DriveGeometry *g = io->io_Data;
            if (g == NULL || io->io_Length < sizeof(*g))
                io->io_Error = IOERR_BADLENGTH;
            else if (m == NULL)
                io->io_Error = TDERR_DiskChanged;
            else
            {
                g->dg_SectorSize   = SECTOR;
                g->dg_TotalSectors = (m->sectors > 0xFFFFFFFFULL) ? 0xFFFFFFFFUL : (uint32)m->sectors;
                g->dg_Cylinders    = g->dg_TotalSectors;   /* one head, one sector per track */
                g->dg_CylSectors   = 1;
                g->dg_Heads        = 1;
                g->dg_TrackSectors = 1;
                g->dg_BufMemType   = MEMF_SHARED;
                g->dg_DeviceType   = DG_DIRECT_ACCESS;
                g->dg_Flags        = DGF_REMOVABLE;
                g->dg_Reserved     = 0;
                io->io_Actual      = sizeof(*g);
            }
            break;
        }
        case NSCMD_TD_GETGEOMETRY64:
        {
            struct DriveGeometry64 *g = io->io_Data;
            if (g == NULL || io->io_Length < sizeof(*g))
                io->io_Error = IOERR_BADLENGTH;
            else if (m == NULL)
                io->io_Error = TDERR_DiskChanged;
            else
            {
                g->dg_SectorSize   = SECTOR;
                g->dg_Reserved1    = 0;
                g->dg_TotalSectors = m->sectors;
                g->dg_BufMemTags   = NULL;
                g->dg_DeviceType   = DG_DIRECT_ACCESS;
                g->dg_Flags        = DGF_REMOVABLE;
                g->dg_Reserved2    = 0;
                io->io_Actual      = sizeof(*g);
            }
            break;
        }
        case TD_MOTOR:                       /* no motor: report "was off" */
        case CMD_CLEAR:                      /* no buffer of our own to drop */
        case CMD_UPDATE:                     /* nothing is held back in a RAM disk */
            io->io_Actual = 0;
            break;
        case TD_ADDCHANGEINT:                /* the request stays here until TD_REMCHANGEINT */
            if (io->io_Data == NULL)
            {
                io->io_Error = IOERR_BADADDRESS;
                break;
            }
            io->io_Flags &= ~IOF_QUICK;
            io->io_Message.mn_Node.ln_Type = NT_MESSAGE;
            IExec->Disable();
            IExec->AddTail(&u->changeInts, &io->io_Message.mn_Node);
            IExec->Enable();
            return Q_KEPT;                   /* no reply now */
        case TD_REMCHANGEINT:                /* arrives in the request that we still hold */
        {
            struct Node *n;
            BOOL kept = FALSE;

            IExec->Disable();                /* unlink only what really is in our list */
            for (n = u->changeInts.lh_Head; n->ln_Succ != NULL && !kept; n = n->ln_Succ)
                kept = (n == &io->io_Message.mn_Node);
            if (kept)
                IExec->Remove(&io->io_Message.mn_Node);
            IExec->Enable();
            if (!kept)
                io->io_Error = IOERR_BADADDRESS;     /* not the request of TD_ADDCHANGEINT */
            break;
        }
        default:
            return Q_QUEUE;                  /* PutMsg() to the unit port, as CMD_READ in the skeleton */
    }
    return Q_DONE;                           /* BeginIO replies unless IOF_QUICK is still set */
}

/* ---- part 2: called by the unit task for each request from its port ---- */

static void transfer(struct BlockUnit *u, struct IOStdReq *io, uint64 offset, BOOL write)
{
    struct Medium *m = u->medium;

    io->io_Actual = 0;
    if (m == NULL)
        io->io_Error = TDERR_DiskChanged;
    else if (offset % SECTOR != 0)
        io->io_Error = IOERR_BADADDRESS;
    else if (io->io_Length % SECTOR != 0 || offset / SECTOR + io->io_Length / SECTOR > m->sectors)
        io->io_Error = IOERR_BADLENGTH;
    else if (write && m->writeProtected)
        io->io_Error = TDERR_WriteProt;
    else
    {
        if (write)
            u->IExec->CopyMem(io->io_Data, m->data + offset, io->io_Length);
        else
            u->IExec->CopyMem(m->data + offset, io->io_Data, io->io_Length);
        io->io_Actual = io->io_Length;
    }
}

static void put32(uint8 *p, uint32 v)        /* SCSI data is big-endian, byte by byte */
{
    p[0] = (uint8)(v >> 24); p[1] = (uint8)(v >> 16); p[2] = (uint8)(v >> 8); p[3] = (uint8)v;
}

static void scsi(struct BlockUnit *u, struct IOStdReq *io)
{
    static const char ident[] = "KB      RAM block unit  0001";   /* vendor 8, product 16, revision 4 */
    struct SCSICmd *c = io->io_Data;
    struct Medium *m = u->medium;
    uint8 buf[36];
    uint32 len = 0, i;

    if (c == NULL || io->io_Length < sizeof(*c) || c->scsi_CmdLength < 6)
    {
        io->io_Error = IOERR_BADLENGTH;
        return;
    }
    c->scsi_Actual = 0;
    c->scsi_CmdActual = c->scsi_CmdLength;
    c->scsi_SenseActual = 0;
    c->scsi_Status = 0;                      /* GOOD */
    for (i = 0; i < sizeof(buf); i++)
        buf[i] = 0;
    switch (c->scsi_Command[0])
    {
        case 0x12:                           /* INQUIRY: answered with or without a medium */
            buf[1] = 0x80;                   /* removable; byte 0 = 0: direct access */
            buf[2] = 2;                      /* SCSI-2 */
            buf[3] = 2;                      /* response data format */
            buf[4] = 31;                     /* additional length */
            for (i = 0; i < 28; i++)
                buf[8 + i] = (uint8)ident[i];
            len = 36;
            break;
        case 0x00:                           /* TEST UNIT READY */
        case 0x25:                           /* READ CAPACITY(10) */
            if (m == NULL)
            {
                c->scsi_Status = 2;          /* CHECK CONDITION */
                io->io_Error = HFERR_BadStatus;
                if ((c->scsi_Flags & SCSIF_AUTOSENSE) && c->scsi_SenseData != NULL && c->scsi_SenseLength >= 14)
                {
                    for (i = 0; i < c->scsi_SenseLength; i++)
                        c->scsi_SenseData[i] = 0;
                    c->scsi_SenseData[0]  = 0x70;
                    c->scsi_SenseData[2]  = 2;       /* NOT READY */
                    c->scsi_SenseData[7]  = 6;
                    c->scsi_SenseData[12] = 0x3A;    /* MEDIUM NOT PRESENT */
                    c->scsi_SenseActual   = 14;
                }
            }
            else if (c->scsi_Command[0] == 0x25)
            {
                put32(buf, (m->sectors > 0xFFFFFFFFULL) ? 0xFFFFFFFFUL : (uint32)(m->sectors - 1));
                put32(buf + 4, SECTOR);
                len = 8;
            }
            break;
        default:
            io->io_Error = IOERR_NOCMD;
            break;
    }
    if (len > c->scsi_Length)
        len = c->scsi_Length;
    if (len > 0 && c->scsi_Data != NULL)
    {
        u->IExec->CopyMem(buf, c->scsi_Data, len);
        c->scsi_Actual = len;
    }
}

/* units: all unit structures of the device; the index is the unit number */
static void fire(struct BlockUnit *u)
{
    struct ExecIFace *IExec = u->IExec;
    struct Node *n;

    IExec->Disable();
    u->changeCount++;
    for (n = u->changeInts.lh_Head; n->ln_Succ != NULL; n = n->ln_Succ)
        IExec->Cause((struct Interrupt *)((struct IOStdReq *)n)->io_Data);
    IExec->Enable();
}

/* A medium arrived (m != NULL; old is ignored) or left the unit old (m == NULL).
   Returns the unit to announce or denounce. Call it with the mutex of dev_Open() held, so that
   unit_OpenCnt cannot change under the search. A struct Medium must stay allocated as long as
   BeginIO() of another task may still read it; this example never frees one. */
struct BlockUnit *block_media_changed(struct BlockUnit *units, uint32 count, struct BlockUnit *old, struct Medium *m)
{
    struct BlockUnit *u = old;
    uint32 i;

    if (m != NULL)                           /* never reuse a number that somebody still has open */
    {
        u = NULL;
        for (i = 0; i < count && u == NULL; i++)
            if (units[i].medium == NULL && units[i].unit.unit_OpenCnt == 0)
                u = &units[i];
        if (u == NULL)
            return NULL;                     /* all numbers taken: the medium stays unknown */
    }
    else if (u == NULL || u->medium == NULL)
        return NULL;                         /* nothing was attached there */
    u->medium = m;
    fire(u);
    return u;
}

void block_slow(struct BlockUnit *units, uint32 count, struct BlockUnit *u, struct IOStdReq *io)
{
    uint64 high = io->io_Actual;             /* only meaningful for the 64-bit commands */

    io->io_Actual = 0;                       /* read above; transfer() sets the byte count */
    switch (io->io_Command)
    {
        case CMD_READ:
            transfer(u, io, io->io_Offset, FALSE);
            break;
        case CMD_WRITE:
        case TD_FORMAT:
            transfer(u, io, io->io_Offset, TRUE);
            break;
        case NSCMD_TD_READ64:
            transfer(u, io, (high << 32) | io->io_Offset, FALSE);
            break;
        case NSCMD_TD_WRITE64:
        case NSCMD_TD_FORMAT64:
            transfer(u, io, (high << 32) | io->io_Offset, TRUE);
            break;
        case HD_SCSICMD:
            scsi(u, io);
            break;
        case NSCMD_TD_CHANGEUNIT:            /* the mounter knows this medium under another number */
        {
            int32 wanted = (int32)io->io_Offset;
            struct BlockUnit *to = NULL;
            uint32 i;

            if (wanted >= 0 && (uint32)wanted < count)
                to = &units[wanted];
            else if (wanted == -1)
                for (i = 0; i < count && to == NULL; i++)
                    if (units[i].medium == NULL && units[i].unit.unit_OpenCnt == 0)
                        to = &units[i];
            if (u->medium == NULL)
                io->io_Error = TDERR_DiskChanged;
            else if (to == NULL)
                io->io_Error = IOERR_BADADDRESS;
            else if (to != u && to->medium != NULL)
                io->io_Error = IOERR_UNITBUSY;
            else if (to != u)
            {
                to->medium = u->medium;
                u->medium = NULL;
                fire(u);                     /* gone here */
                fire(to);                    /* and present there */
            }
            break;
        }
        default:
            io->io_Error = IOERR_NOCMD;
            break;
    }
}

/* ---- part 3: tell the mounter, and wait for its first scan ---- */

static uint32 scan_done(struct Hook *hook, APTR object UNUSED, APTR message UNUSED)
{
    struct BlockUnit *u = hook->h_Data;      /* runs in the context of the mounter */
    struct ExecIFace *IExec = u->IExec;

    IExec->Forbid();
    if (u->announcer != NULL)
        IExec->Signal(u->announcer, u->announceMask);
    IExec->Permit();
    return 0;
}

/* tr: an open timer.device request (UNIT_VBLANK) whose reply port belongs to the calling task.
   name must stay valid until DenounceDevice(). Returns FALSE if nothing was announced. */
BOOL block_announce(struct BlockUnit *u, struct MounterIFace *IMounter, struct TimeRequest *tr,
                    CONST_STRPTR name, uint32 number, uint32 seconds)
{
    struct ExecIFace *IExec = u->IExec;
    uint32 timerMask = 1UL << tr->Request.io_Message.mn_ReplyPort->mp_SigBit;
    int8 bit = IExec->AllocSignal(-1);
    BOOL sent;

    if (bit < 0)
        return FALSE;
    u->scanned.h_Entry = (HOOKFUNC)scan_done;
    u->scanned.h_Data  = u;
    u->announceMask    = 1UL << bit;
    u->announcer       = IExec->FindTask(NULL);

    sent = IMounter->AnnounceDeviceTags(name, number, MNTA_AnnounceCompletedHook, &u->scanned, TAG_DONE);
    if (sent)
    {
        tr->Request.io_Command = TR_ADDREQUEST;
        tr->Time.Seconds       = seconds;
        tr->Time.Microseconds  = 0;
        IExec->SendIO(&tr->Request);
        IExec->Wait(u->announceMask | timerMask);     /* the scan or the time limit */
        if (IExec->CheckIO(&tr->Request) == NULL)
            IExec->AbortIO(&tr->Request);
        IExec->WaitIO(&tr->Request);
    }
    IExec->Forbid();                         /* a late hook finds no task to signal */
    u->announcer = NULL;
    IExec->Permit();
    IExec->FreeSignal(bit);
    return sent;
}

/* Called once, e.g. in the init function. Both results are NULL if the Kickstart has no mounter. */
struct MounterIFace *block_open_mounter(struct ExecIFace *IExec, struct Library **base)
{
    struct MounterIFace *IMounter = NULL;

    *base = IExec->OpenLibrary("mounter.library", 0);
    if (*base != NULL)
    {
        IMounter = (struct MounterIFace *)IExec->GetInterface(*base, "main", 1, NULL);
        if (IMounter == NULL)
        {
            IExec->CloseLibrary(*base);
            *base = NULL;
        }
    }
    return IMounter;
}

void block_close_mounter(struct ExecIFace *IExec, struct Library *base, struct MounterIFace *IMounter)
{
    if (IMounter != NULL)
        IExec->DropInterface((struct Interface *)IMounter);
    if (base != NULL)
        IExec->CloseLibrary(base);
}
```

What a real driver changes: `transfer()` becomes a command to the controller that the unit task starts and whose completion an interrupt reports, as in [From the Skeleton to Hardware](exec_device_skeleton.md#from-the-skeleton-to-hardware). `block_quick()` stays as it is, because none of its answers needs the hardware: the driver keeps the size, the protection state and the presence of a medium in memory and updates them when the hardware reports a change.

Two details of the example are decisions, not requirements. The index of a unit structure is its number, so "a number never used before" is approximated by "a unit that is empty and closed"; a driver that allocates unit structures on demand can keep counting upward as `usbdisk.device` does. And `block_announce()` waits in the calling task; in a unit task that also serves requests, fold the two signals into the main `Wait()` instead.

---

## What Is Not Established

The reader of a guide may assume that its author has seen the thing work. Here that is true for the callers' side and not for this driver:

- The example was compiled, not run. Whether the mounter accepts a unit with `dg_BufMemTags` of `NULL`, and what it does with `dg_BufMemType`, is not known.
- Which Exec commands FastFileSystem, NGFS and CrossDOS send, and how each reacts to the error codes of Step 6, was not traced.
- `NSCMD_TD_CHANGEUNIT` is implemented from one header comment and from the behavior of `usbdisk.device` seen from outside. `struct ChangeUnit` has no documented use.
- Commands 0x1D and 0x1E in the list of `p5020sata.device` have no name in the SDK headers. Do not implement them.
- `NSCMD_TD_ADDSTATCALLBACK` is described by a header comment only: a hook in `io_Data`, called with a `struct StatData` that says whether data was read or written. No caller was identified.
- `AbortIO()` on a request kept by `TD_ADDCHANGEINT`. The skeleton's `AbortIO` marks the request and signals the unit task, which does not know it, so the request stays kept; whether a shipped driver returns it was not examined.
- What `diskboot` requires of a driver in `diskboot.config` beyond a working `OpenDevice()`.
- Everything here was observed on emulated machines. Timing, spin-up and media that fail half-way do not occur there.

---

## Best Practices

1. List in `NSCMD_DEVICEQUERY` exactly the commands the dispatcher implements, and return `IOERR_NOCMD` for all others.
2. Answer status and geometry commands in `BeginIO` from values kept in memory; send only real transfers to the unit task.
3. Read the upper offset half from `io_Actual` before any code clears it.
4. Report one head and one sector per track, for every disk size.
5. Set `io_Actual`, and in SCSI commands `scsi_Actual`, to what was really moved.
6. Give each insertion a unit number that nobody has open, and implement `NSCMD_TD_CHANGEUNIT` so that the mounter can undo it.
7. Announce a unit only when `OpenDevice()` on it works and your own probing is finished.
8. For a boot disk, wait for the mounter's hook with a time limit, and keep the hook in memory that outlives the wait.
9. Treat a missing mounter.library as normal.
10. Do not read partition tables in the driver. The mounter does that, for RDB, MBR and GPT.

---

## Pitfalls

### 1. The Cleared Upper Half

```c fragment
/* Wrong: taken over from the skeleton's BeginIO */
io->io_Error  = IOERR_SUCCESS;
io->io_Actual = 0;
/* ... later, in the unit task ... */
offset = ((uint64)io->io_Actual << 32) | io->io_Offset;    /* always below 4 GiB */
```

Every 64-bit read lands in the first 4 GiB, without an error. A file system on a partition beyond that reads and writes the wrong blocks, and the damage shows only when the disk is fuller. Clear nothing in `BeginIO` but `io_Error`:

```c fragment
/* Right */
io->io_Error = IOERR_SUCCESS;
```

### 2. The Request in Two Lists

```c fragment
/* Wrong: every command goes to the unit task */
io->io_Flags &= ~IOF_QUICK;
IExec->PutMsg(&u->unit.unit_MsgPort, &io->io_Message);
```

For `TD_REMCHANGEINT` the request is the one that `TD_ADDCHANGEINT` left in the driver's list. `PutMsg()` links its node into the port's list while it is still a member of the other one. Unlink first:

```c fragment
/* Right: in BeginIO */
case TD_REMCHANGEINT:
    IExec->Disable();
    IExec->Remove(&io->io_Message.mn_Node);      /* the example first checks that it is in the list */
    IExec->Enable();
    break;                       /* then reply, unless IOF_QUICK is set */
```

### 3. The Waiting Status Command

```c fragment
/* Wrong: asks the drive */
case TD_CHANGESTATE:
    IExec->PutMsg(&u->unit.unit_MsgPort, &io->io_Message);
    return;
```

A change interrupt is a software interrupt. The autodoc lets it send the status commands with `IOF_QUICK`, and code in an interrupt cannot wait for a unit task. Keep the state of the medium in the unit structure and answer from there.

### 4. The Reused Number

```c fragment
/* Wrong: the drive has one unit, so the medium is always unit 0 */
units[0].medium = newMedium;
```

If a file system still has unit 0 open from the medium before, it now reads another medium through its old request. Its change interrupt tells it that something happened, but the mounter was never asked, and a medium with another partition layout is read with the old one. Take a unit without openers, announce it, and let the mounter send `NSCMD_TD_CHANGEUNIT` if the medium is the old one.

### 5. The Hook on the Stack

```c fragment
/* Wrong */
struct Hook done;                         /* local variable of the init function */
done.h_Entry = (HOOKFUNC)scan_done;
IMounter->AnnounceDeviceTags(name, 0, MNTA_AnnounceCompletedHook, &done, TAG_DONE);
/* ... wait at most 5 s, then return ... */
```

If the time limit ends the wait, the mounter still calls the hook when its scan is over, and by then the stack frame belongs to other code. Put the hook into the unit or the device base.

---

## Compared With AmigaOS 3.x and Linux

| | AmigaOS 4, X5000 | AmigaOS 3.x | Linux |
|---|---|---|---|
| Who reads the partition table | mounter.library, after the driver's announcement | the driver itself reads the RDB at start and creates the DOS nodes | the block layer, for the formats built into the kernel |
| How a disk becomes known | `AnnounceDevice()` per unit, or a list of driver names for `diskboot` | boot nodes from the driver; mount files for the rest | – |
| Requests | I/O requests with a command number, one message each | the same, with the 3.x numbers | requests from the multi-queue block layer |
| SCSI pass-through | `HD_SCSICMD`, complete only where a SCSI or ATAPI drive is behind it | `HD_SCSICMD` of the SCSI device | – |
| Medium change | change interrupt per opener, new unit number, `NSCMD_TD_CHANGEUNIT` | change interrupt, fixed unit number | – |

A dash means that we name no source for it here.[^compare]

For a 3.x author the two reversals are these: do not read the RDB and do not call `AddBootNode()` yourself, and do not assume that unit numbers are fixed. Everything else in a 3.x SCSI driver's command handling carries over, with the 64-bit numbers of `devices/newstyle.h` in place of the `TD_READ64` family.

---

## FAQ

**Do I have to implement the `TD_READ64` family (24 to 27)?** No. The header calls it deprecated, the SATA driver does not carry it out, and `NSCMD_TD_READ64` is what all tested hard disk drivers share.

**My disk cannot be removed. Do I need change interrupts and `TD_CHANGENUM`?** Implement them as commands that succeed. Every tested driver lists them, the SATA driver also for fixed disks; we did not try what breaks without them. The counter stays where it is and the interrupt list never fires.

**Does `CMD_UPDATE` have to flush the drive's write cache?** It should; the SATA driver returns success without sending a flush, and [Block Storage](../09_devices/block_storage.md#writes-and-flushing) describes what that risks. `usbdisk.device` sends SYNCHRONIZE CACHE after writes.

**How large may a request be?** No limit is documented. The cache library sends at most 64 KiB, a program that opens the driver itself may send megabytes. Split inside the driver; the SATA driver cuts into 128 KiB and lets other requests in between.

**Where do DOS names such as `USB0:` come from?** From the mounter, which uses the prefix hint of the announcement or its own rules ([Disks and Partitions](../09_devices/disks_and_partitions.md#names-and-boot-priority)). The driver never creates a DOS device.

**Can I test this without hardware?** A RAM-backed unit like the example exercises the whole contract except DMA and interrupts. `diskimage.device`, found on the examined X5000 installation, is a driver of that kind, with image files as media.

---

## References

- SDK: `devices/trackdisk.h`, `devices/newstyle.h`, `devices/scsidisk.h`, `libraries/mounter.h`, `interfaces/mounter.h`, `exec/errors.h`
- Autodocs: `trackdisk.doc`, `mounter.doc`
- [Block Storage](../09_devices/block_storage.md): which shipped driver knows which command, and the inside of the SATA driver
- [Disks and Partitions](../09_devices/disks_and_partitions.md): what the mounter does with an announced unit

## See Also

- [Exec Device Skeleton](exec_device_skeleton.md): the frame around these commands
- [Driver models by device class](driver_models.md#block-devices): where block devices stand among the driver classes
- [PCI drivers](pci_drivers.md): finding the controller, interrupts, DMA
- [DOS Boot](../02_boot/dos_boot.md): announcement, boot nodes and the two ways to find a disk
- [CD and Optical Drives](../09_devices/cd_and_optical.md): what an optical drive is asked through `HD_SCSICMD`
- [Device model](../09_devices/device_model.md): requests, quick I/O and ownership from the caller's side

[^callers]: Collected from the articles that recorded them: the mounter's scan from the disassembly of mounter.library 53.19 and generated disk images on the emulated X5000 ([Disks and Partitions](../09_devices/disks_and_partitions.md)); the cache library from the disassembly of diskcache.library 3.31 and a controller trace ([Block Storage](../09_devices/block_storage.md)); the optical commands from a packet trace of the emulated ATAPI drive and the disassembly of CDFileSystem 53.4 ([CD and Optical Drives](../09_devices/cd_and_optical.md)). The traces show SCSI or ATA commands at the drive, so the Exec command behind a single-block read of the mounter is known from its code only as far as those articles state it. The change interrupt is described in `trackdisk.doc/TD_ADDCHANGEINT`.
[^core]: Command lists as reported by `NSCMD_DEVICEQUERY` on the emulated X5000, Pegasos II and Sam460ex, from [Block Storage](../09_devices/block_storage.md#disk-commands-and-which-driver-knows-them). That a command missing from a booting driver is not required is our conclusion; it holds for the Kickstart of that machine, and the Pegasos II and Sam460ex systems have no mounter.library. The deprecation of commands 24 to 27 is a comment in `devices/trackdisk.h`. The mounter's fallback to `TD_GETGEOMETRY` was read in mounter.library 53.19.
[^geometry]: Field meanings from `devices/trackdisk.h`. The shapes reported by `p5020sata.device` 54.69 and `usbdisk.device` 53.83, the ceiling of 4,294,967,295 sectors and the misplaced GPT partitions were seen on the emulated X5000 with a sparse 5 TiB image ([Disks and Partitions](../09_devices/disks_and_partitions.md#large-disks)). `struct DriveGeometry64` and its command number are in `libraries/mounter.h`; no autodoc describes them.
[^changeint]: `trackdisk.doc`, entries `TD_ADDCHANGEINT`, `TD_CHANGENUM`, `TD_CHANGESTATE` and `TD_PROTSTATUS`. The text is the one written for the floppy driver. That the request must be unlinked before it is completed, and the handling in `BeginIO`, are our conclusions from "with that same IO request".
[^scsi]: Structure and flags from `devices/scsidisk.h`. The three imitated commands, the −3 for the others and the `scsi_Actual` of 0 were tried on the emulated X5000 and read in `p5020sata.device` 54.69. The sense data of the example (key 2, code 0x3A) is what the emulated ATAPI drive answered while empty. The INQUIRY answer of the example follows the SCSI-2 layout and was not compared with that of a shipped driver.
[^errors]: Names and values from `exec/errors.h`, `devices/trackdisk.h` and `devices/scsidisk.h`. The −4 and −5 of the SATA driver and the −5 of the USB driver were seen on the emulated X5000; the mapping of the remaining rows to situations is our reading of the header comments.
[^unit]: `mounter.doc/DenounceDevice` for the duty, `mounter.doc/AnnounceDevice` for the mounter's right to reassign a unit, the comment at `NSCMD_TD_CHANGEUNIT` in `libraries/mounter.h` for the command. The behavior of `usbdisk.device` 53.83 with a stick that is plugged in again, and of `p5020sata.device` 54.69 with discs, was observed on the emulated X5000; the comparison of partition lists was read in mounter.library 53.19.
[^announce]: `mounter.doc/AnnounceDevice` and `DenounceDevice`, tags from `libraries/mounter.h`, prototypes from `interfaces/mounter.h`. The priorities are those of the residents list of the X5000 Kickstart. That a hook must outlive a timed-out wait is our conclusion from "once the hook has been called, it will be never called again" and from the missing way to withdraw it.
[^compare]: AmigaOS 3.x: *Amiga ROM Kernel Reference Manual: Devices*, [how a driver uses the RDB](http://amigadev.elowar.com/read/ADCD_2.1/Devices_Manual_guide/node007A.html) and the [SCSI device](http://amigadev.elowar.com/read/ADCD_2.1/Devices_Manual_guide/node0073.html); the fixed unit numbers are the scheme in the comment of `devices/scsidisk.h`, target, logical unit and board as decimal digits. Linux: [partition formats of the block layer](https://github.com/torvalds/linux/blob/master/block/partitions/Kconfig) and the [multi-queue block layer](https://docs.kernel.org/block/blk-mq.html).
