[← Home](../README.md) · [Devices](README.md)

# Block Storage — From Read() to the Disk and Back

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE on an X5000 with p5020sata.device 54.69 and a SmartFilesystem disk. The file system and cache versions described, SmartFilesystem 1.293 and diskcache.library 3.31, come from [Enhancer Software](../16_updates/enhancer_software.md); those that belong to AmigaOS, 1.290 and 3.30, may differ

## Overview

*Block storage* is everything that stores data in numbered blocks of a fixed size: hard disks, solid-state drives, USB sticks, optical discs, disk images. This page follows a read from a program's `Read()` down to such a disk and back. It shows which parts of the system are involved, which of them keeps data in memory, and how a program can speak to a disk directly when files are not enough.

Most programs never need that. They read and write files through dos.library, and the layers below do the rest: the **file system** knows where the pieces of a file lie, the **disk cache** (diskcache.library) keeps recently used blocks in memory, and the **device driver**, for example `p5020sata.device`, moves blocks between memory and the disk. You need the lower layers if you write a repair, backup or partition tool, a file system or a driver, or if you want to know why a program reads slowly.

The way down is shorter than it used to be. On AmigaOS 3.x a read meant a packet to the file system process, a task switch, an I/O request from there to the driver, and the same way back. With SmartFilesystem (SFS) on OS 4 the file system process is not involved at all. The code of the file system, of the cache library and of the driver's entry point runs as function calls inside your `Read()`, and the request that reaches the SATA driver names *your program* as the task to wake.[^caller] The first task switch happens at the driver, where one task per SATA port takes requests from a queue, builds a command for the controller, and sleeps until the interrupt.

One property of the cache matters to every program: it has a sharp edge at 64 KiB. Smaller reads go through it, while reads of that size and more bypass it. Read the same 4 KiB twice, and the second time the disk stays silent. Read the same 1 MiB twice, and you wait twice.[^cache]

How requests work in general is explained in [The Device Model](device_model.md), which you should know before you use a disk driver yourself. How a disk is found and cut into partitions is told in [Disks and Partitions](disks_and_partitions.md). This page takes the caller's side; what a disk driver itself must implement so that the mounter, the cache and the file systems accept it is in [Block Device Driver](../14_driver_development/block_device_driver.md).

---

## Choosing the Layer

| Task | Use |
|---|---|
| Files | dos.library |
| Blocks of one partition, for a repair tool | diskio.library: 64-bit block numbers relative to the partition, own cache, `DIOS_Inhibit` and `DIOS_ReadOnly` tags |
| A whole disk, partition tables | the device with `NSCMD_TD_READ64` |
| Drive functions of an optical drive | the device with `HD_SCSICMD` |
| Appearance and removal of media | mounter.library as a driver, `TD_ADDCHANGEINT` as a file system |

Do not open the device to make file access faster. You would lose the cache, and you would have to know the layout of the file system.

If you do need the device, the normal read command is `NSCMD_TD_READ64`. Its byte offset has 64 bits, divided over two fields:

```c fragment
/* io is a struct IOStdReq, opened on the disk driver; sector is a uint64 */
uint64 offset = sector * 512;

io->io_Command = NSCMD_TD_READ64;
io->io_Data    = buffer;                    /* MEMF_SHARED, aligned to 64 bytes */
io->io_Length  = 4096;                      /* a multiple of the sector size */
io->io_Offset  = (uint32)offset;            /* lower half */
io->io_Actual  = (uint32)(offset >> 32);    /* upper half: an input here */
if (IExec->DoIO((struct IORequest *)io) == 0)
    use(buffer, io->io_Actual);             /* now the bytes transferred */
```

The [complete example](#complete-example-the-first-block-of-a-partition) finds the device below a DOS name and checks which commands it has.

---

## One Read, End to End

```mermaid
sequenceDiagram
    participant P as Program
    participant F as SFS and diskcache code
    participant T as Port task, priority 12
    participant H as SATA controller
    P->>F: Read(), function calls in the program's context
    alt block in the cache
        F-->>P: copy, no driver call
    else miss, or 64 KiB and more
        F->>T: DoIO, BeginIO puts the request into the port
        Note over P: program sleeps in DoIO
        T->>T: StartDMA, GetDMAList, fill descriptor
        T->>H: set the slot bit in the command queue
        H->>H: DMA into memory
        H-->>T: interrupt 84 or 85, handler signals the task
        T->>T: EndDMA, set io_Error and io_Actual
        T-->>P: ReplyMsg wakes the program
        F-->>P: result of Read()
    end
```

1. **dos.library** finds the file system from the file handle and calls it. For SFS, NGFS, `RAM:` and `ENV:` that is a direct call; for CDFileSystem, CrossDOS and FFS a packet and a process switch. [Handlers and File Systems](../05_dos/handlers_and_filesystems.md) describes both kinds.
2. **The file system** translates a file position into a block of the partition, and the partition into a byte offset on the disk.
3. **diskcache.library** serves the read from memory, or calls `DoIO()` with `NSCMD_TD_READ64`.
4. **The driver's `BeginIO`** checks the command number, clears `IOF_QUICK` and passes the request to the port task.
5. **The port task** checks offset and length, splits the transfer if needed, and pins the buffer with `StartDMA()`. The physical pieces become the entries of a descriptor table.
6. **The controller** transfers the data by itself. The interrupt handler reads the status and signals the port task; the completion runs in the task, not in the interrupt.
7. **`ReplyMsg()`** wakes the program inside `DoIO()`.

---

## The Disk Cache

diskcache.library is a Kickstart module with a single customer, SmartFilesystem. The other file systems bring their own buffers. The cache is made of lines of 16 KiB, each with a valid bit and a dirty bit for every 512-byte sector.

Its size is fixed when the machine starts: one tenth of the memory that is free at that moment, which gave 211,910,656 bytes, about 202 MiB, on a machine with 2 GiB. If a tenth would be less than 12.8 MiB, it takes one fortieth, but at least 2 MiB. Each disk has one semaphore and one request, and both are held during `DoIO()`.

A transfer of 0x10000 bytes or more goes past the cache, cut into pieces of 64 KiB. (A device named `raid.device` is exempt from the cutting.) Traces of single `Read()` calls on a file that had not been read before show what arrives at the disk:[^cache]

| Program's reads | Commands at the disk | Second pass |
|---|---|---|
| 4 KiB, repeated | 16 KiB for every fourth read, none for the others | none |
| 64 KiB from a position that is block aligned | one of 64 KiB, straight into the program's buffer | the same again |
| 1 MiB | 16 of 64 KiB, one after the other | the same again |
| 100,001 bytes from offset 1 | 16 KiB, then 64 KiB and 33 KiB, then 16 KiB | not tested |

<img src="assets/diskcache_line_and_bypass.svg" width="960" alt="Three reads and their disk commands: four reads of 4 KiB share one cached command of 16 KiB; 1 MiB becomes 16 direct commands of 64 KiB; 100,001 bytes from offset 1 become a cache line, two direct commands and another cache line">

*Case c) asks for 100,001 bytes and moves 129 KiB.*

Only whole sectors can bypass the cache, which explains the last row. The 511 bytes up to the first sector border and the 162 bytes after the last one go through a cache line of 16 KiB each. The 194 sectors between them, 99,328 bytes, are read directly as 64 KiB and 33 KiB.[^split]

For a program this means that there is no read-ahead beyond the line: reading sequentially in 4 KiB steps, you wait for the disk every fourth time. It also means that big reads leave nothing behind. If you need the data again, keep it. And every 64 KiB costs a round trip through the port task, although the driver could do more; a direct request of 4 MiB is served with commands of 128 KiB.

Small and large reads of the same file never contradict each other. After a direct read the library overlays sectors that are dirty in the cache, and after a direct write it updates the lines it has. A program that opens the driver itself has no such protection and does not see dirty lines. Call `IDOS->Inhibit()` or `FlushVolume()` first. **On NGFS neither call writes anything**; there the changes reach the disk 1.5 s after the last one ([NGFS](../05_dos/ngfs.md#flushvolume-does-not-flush)).

### Writes and Flushing

Small writes only mark sectors dirty. The library writes them when the file system asks for it or when it needs the line. Large writes go to the driver at once: a file of 200,000 bytes produced its four data writes immediately, and the changed directory and bitmap blocks followed at the flush as a group of single sectors.

**Nothing tells the disk to empty its own write cache.** A FLUSH CACHE command never appeared in the trace. `FlushVolume()` ends with ordinary writes on SFS, with none at all on NGFS, and `CMD_UPDATE` on the SATA driver returns success without doing anything. We conclude that a disk with a volatile write cache may lose sectors that the file system considers safe, if the power fails in that moment. The USB driver behaves better: it was seen sending SYNCHRONIZE CACHE after writes.[^flush]

The way of a write on SFS and the SATA driver, with the step that is missing at its end:

```mermaid
sequenceDiagram
    participant P as Program
    participant F as SFS and diskcache code
    participant D as p5020sata.device
    participant K as Disk with its own write cache
    P->>F: Write(), small
    Note over F: sectors marked dirty in a cache line
    P->>F: Write(), large
    F->>D: data writes, at once
    D->>K: write commands
    P->>F: FlushVolume()
    F->>D: dirty sectors, as ordinary writes
    D->>K: write commands
    D-->>F: error 0
    F-->>P: done
    Note over D,K: never seen: FLUSH CACHE
    Note over K: sectors may still be in volatile memory
```

*`CMD_UPDATE`, which would be the request for the missing step, returns success and sends nothing.*

---

## Disk Commands and Which Driver Knows Them

Every disk driver still speaks the command set of the floppy driver, extended twice. `trackdisk.doc` in the SDK has not even been rewritten: it talks about floppies, chip memory and track buffers. So the useful question is which driver knows which command. These are the three disk drivers of an X5000; which of the commands a new driver must answer is the subject of [Block Device Driver](../14_driver_development/block_device_driver.md):[^commands]

| Command | Number | SATA | USB | diskimage | Remark |
|---|---|---|---|---|---|
| `CMD_READ`, `CMD_WRITE` | 2, 3 | yes | yes | yes | 32-bit byte offset: first 4 GiB only |
| `NSCMD_TD_READ64`, `NSCMD_TD_WRITE64`, `NSCMD_TD_FORMAT64` | 0xC000, 0xC001, 0xC003 | yes | yes | yes | The normal way |
| `NSCMD_TD_SEEK64` | 0xC002 | no | yes | no | Without use |
| `TD_READ64` family | 24–27 | no, see pitfall 6 | yes | yes | Older numbers; the header recommends the NSD ones |
| `ETD_*` | 0x8000 + n, 0xE000 | no | no | yes | Fail if the disk was changed |
| `CMD_UPDATE`, `CMD_CLEAR` | 4, 5 | success, no action | yes | yes | See [the flush](#writes-and-flushing) |
| `TD_CHANGENUM`, `TD_CHANGESTATE` | 13, 14 | yes | yes | yes | `io_Actual` = 0 means: medium present |
| `TD_PROTSTATUS` | 15 | yes | yes | yes | 1 for the optical drive |
| `TD_ADDCHANGEINT`, `TD_REMCHANGEINT` | 20, 21 | yes | yes | yes | The request stays with the driver until removed |
| `TD_GETGEOMETRY` | 22 | yes | yes | yes | 32-bit sector count |
| `NSCMD_TD_GETGEOMETRY64` | 0xA004 | yes | yes | no | 64-bit sector count |
| `TD_EJECT` | 23 | no | no | yes | |
| `HD_SCSICMD` | 28 | partly | yes | yes | See below |
| `NSCMD_TD_CHANGEUNIT` | 0xA005 | yes | yes | no | For the mounter: it moves the medium behind a unit to another unit number, so that a number a client still has open is never reused for a new medium. The user's side: [Unplugging and Plugging Again](disks_and_partitions.md#unplugging-and-plugging-again); the driver's side: [A Unit Number per Medium](../14_driver_development/block_device_driver.md#step-7-a-unit-number-per-medium) |
| `NSCMD_TD_ADDSTATCALLBACK` | 0xA006 | no | yes | no | Reports reads and writes, e.g. for an activity light |

Other machines have other lists. `peg2ide.device` (Pegasos II) and `sii3112ide.device` (Sam460ex), both 53.22 from FE Update 2, report the same list as each other. Against the SATA column they have `TD_SEEK`, `NSCMD_TD_SEEK64` and the `TD_READ64` family in addition, and lack `CMD_UPDATE`, `NSCMD_TD_GETGEOMETRY64` and `NSCMD_TD_CHANGEUNIT`. Rely on these named differences and not on a total: our notes give 22 commands for the two drivers, which these differences do not produce from the 20 of the SATA driver, and the answer itself was not kept.[^idecount] `cybppc.device` 53.2 on a Classic Amiga lists neither the `TD_READ64` family nor these three, and `trackdisk.device` 52.3 there has no 64-bit command at all. **`NSCMD_TD_READ64` is the only 64-bit read that all tested hard disk drivers have in common.**

**Offsets.** The 64-bit commands take the byte offset in two fields: `io_Offset` holds the lower half, `io_Actual` the upper half. Offset and length must be multiples of the sector size; otherwise the driver answers −5 or −4.

**Geometry.** The SATA driver reports a disk as one head, one sector per track and as many cylinders as sectors. Above 2^32 sectors it reports 8 sectors per track, see [Disks and Partitions](disks_and_partitions.md). Cylinders have no physical meaning any more and only survive as the unit in which an RDB describes partitions.

**SCSI commands on a SATA disk.** `HD_SCSICMD` works fully on an optical drive, where the packet goes to the drive. On a disk the driver itself imitates three commands: TEST UNIT READY, INQUIRY and READ CAPACITY(10). Everything else, such as MODE SENSE or START STOP UNIT, returns −3, and `scsi_Actual` stays 0 even though data was delivered. SMART tools and spin-down utilities written for SCSI cannot work through this path.

---

## USB Disks

A USB stick reaches the same command set by another road:

```mermaid
flowchart TB
    SFS["SmartFilesystem"] --> DC["diskcache.library"]
    DC -->|"direct reads:<br/>64 KiB each"| CMD["Block commands,<br/>e.g. NSCMD_TD_READ64"]
    OTH["Other file systems,<br/>CDFileSystem"] --> CMD
    CMD --> SD
    CMD --> UD
    SD["SATA:<br/>p5020sata.device, port task"] -->|"commands of<br/>up to 128 KiB"| SC["SATA controller"]
    UD["USB:<br/>usbdisk.device unit n"] --> MS["massstorage.usbfd"]
    MS -->|"SCSI reads of 32 KiB,<br/>as bulk transfers"| US["usbsys.device"]
    US --> HC["ehci, ohci or<br/>uhci .usbhcd"]
```

*The transfer shrinks on the way: 64 KiB from the cache library, 32 KiB on the bus. The 32 KiB are those of one emulated stick.*

`massstorage.usbfd` is started by the USB stack for each storage device. It creates `usbdisk.device` when needed and gives each logical unit of the stick a unit number. Every command then becomes a SCSI command. Before the first read each medium is asked with INQUIRY, TEST UNIT READY, READ CAPACITY(10) and MODE SENSE(10), and a request of 1 MiB became 32 SCSI reads of 32 KiB, one after the other.[^usb]

Three firmware variables influence the driver. `usb_massstorage_limit_64` limits a transfer to 64 sectors for sticks that fail with more, and `usb_massstorage_ignore` lists devices to leave alone. The third, `usb_massstorage_paranoia`, is not documented; its messages in the driver speak of reading blocks again and comparing SHA-1 checksums. The 32 KiB above equal 64 sectors, but whether that is the default or a setting of the examined system was not checked.

---

## Complete Example: The First Block of a Partition

The program finds the device below a DOS name and reads the first block of the partition, with a 64-bit offset if the driver can do that, and with a check where it cannot.

```c
/* firstblock NAME: read the first block of a DOS partition from its device */
#include <proto/exec.h>
#include <proto/dos.h>
#include <devices/newstyle.h>
#include <dos/filehandler.h>
#include <exec/errors.h>
#include <stdio.h>

static BOOL Has64(struct IOStdReq *io)
{
    struct NSDeviceQueryResult q = { 0 };

    io->io_Command = NSCMD_DEVICEQUERY;
    io->io_Data = &q;
    io->io_Length = sizeof(q);
    if (IExec->DoIO((struct IORequest *)io) != 0 || q.DeviceType != NSDEVTYPE_TRACKDISK)
        return FALSE;
    for (const uint16 *c = q.SupportedCommands; *c != 0; c++)
        if (*c == NSCMD_TD_READ64)
            return TRUE;
    return FALSE;
}

/* One entry point for both offset sizes. Returns 0 or an IOERR_/TDERR_ code. */
static int32 ReadBytes(struct IOStdReq *io, BOOL has64, uint64 offset, APTR buffer, uint32 length)
{
    if (!has64 && (offset + length) >> 32)
        return IOERR_BADADDRESS;            /* never let the offset wrap */
    io->io_Command = has64 ? NSCMD_TD_READ64 : CMD_READ;
    io->io_Data = buffer;
    io->io_Length = length;
    io->io_Offset = (uint32)offset;
    io->io_Actual = (uint32)(offset >> 32); /* input for the 64-bit command only */
    return IExec->DoIO((struct IORequest *)io);
}

int main(int argc, char **argv)
{
    int rc = RETURN_FAIL;
    struct FileSystemData *fsd = argc > 1 ?
        IDOS->GetDiskFileSystemData(argv[1]) : NULL;
    if (fsd == NULL) {
        printf("no disk file system: error %ld\n", (long)IDOS->IoErr());
        return RETURN_FAIL;
    }

    const struct DosEnvec *env = fsd->fsd_Environment;
    uint32 sector = env->de_SectorSize * sizeof(uint32);
    uint64 start = (uint64)env->de_LowCyl * env->de_Surfaces * env->de_SectorPerTrack * sector;
    uint32 length = sector < 4096 ? 4096 : sector;

    struct MsgPort *port = IExec->AllocSysObject(ASOT_PORT, NULL);
    struct IOStdReq *io = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
        ASOIOR_Size, sizeof(*io) + 128, ASOIOR_ReplyPort, port, TAG_END);
    uint8 *buffer = IExec->AllocVecTags(length, AVT_Type, MEMF_SHARED,
        AVT_Alignment, 64, TAG_END);

    if (port && io && buffer &&
        IExec->OpenDevice(fsd->fsd_DeviceName, fsd->fsd_DeviceUnit,
                          (struct IORequest *)io, fsd->fsd_DeviceFlags) == 0) {
        BOOL has64 = Has64(io);
        int32 error = ReadBytes(io, has64, start, buffer, length);

        printf("%s unit %lu, 64-bit commands: %s\n", fsd->fsd_DeviceName,
               (unsigned long)fsd->fsd_DeviceUnit, has64 ? "yes" : "no");
        printf("partition starts at byte %llu, sector size %lu\n",
               (unsigned long long)start, (unsigned long)sector);
        printf("error %ld, first long 0x%08lx, DOS type 0x%08lx\n", (long)error,
               (unsigned long)*(uint32 *)buffer, (unsigned long)env->de_DosType);
        rc = error ? RETURN_ERROR : RETURN_OK;
        IExec->CloseDevice((struct IORequest *)io);
    }

    IExec->FreeVec(buffer);
    if (io)   IExec->FreeSysObject(ASOT_IOREQUEST, io);
    if (port) IExec->FreeSysObject(ASOT_PORT, port);
    IDOS->FreeDiskFileSystemData(fsd);
    return rc;
}
```

Its output for a SATA partition and a USB stick:

```text
ADH1:   p5020sata.device unit 0, 64-bit commands: yes
        partition starts at byte 2153742336, sector size 512
        error 0, first long 0x53465302, DOS type 0x53465302
USB1:   usbdisk.device unit 1, 64-bit commands: yes
        partition starts at byte 512, sector size 512
        error 0, first long 0xeb3c9042, DOS type 0x46415432
```

`GetDiskFileSystemData()` does not start the file system when it is given a device name with a colon. So the program also works on a partition whose file system would crash.[^example]

---

## Best Practices

1. For large files read in pieces of 64 KiB or more, at positions aligned to 512 bytes, into a buffer aligned to 64 bytes.
2. For many small reads rely on the cache, and do not build a second one of your own.
3. Keep data from large reads if you need them again; the cache does not.
4. Query the driver before you use a 64-bit command, and compute offsets in `uint64`.
5. Set `io_Offset` *and* `io_Actual` before each 64-bit command, and compare `io_Actual` with the length after it.
6. Call `IDOS->Inhibit()` before you touch blocks below a mounted file system.
7. Take device, unit and flags from the DOS list, not from a constant: driver names differ from machine to machine.

---

## Pitfalls

### 1. The 4 GiB Wrap

```c fragment
/* Wrong: block is a uint32 */
io->io_Command = CMD_READ;
io->io_Offset = block * 512;
```

The product wraps at 2^32. The driver reads block `n − 8388608` without an error, and a write destroys the first partition. Calculate in `uint64`, use `NSCMD_TD_READ64`, and refuse the access if the driver does not have it, as `ReadBytes()` in the example does.

### 2. The Stale Upper Half

```c fragment
/* Wrong: io_Actual still holds the length of the last transfer */
io->io_Command = NSCMD_TD_READ64;
io->io_Offset  = (uint32)offset;
IExec->DoIO((struct IORequest *)io);

/* Right */
io->io_Command = NSCMD_TD_READ64;
io->io_Offset  = (uint32)offset;
io->io_Actual  = (uint32)(offset >> 32);
IExec->DoIO((struct IORequest *)io);
```

Reuse a request for `NSCMD_TD_READ64`, set only `io_Offset`, and the read goes to a place terabytes away: `io_Actual` is the upper half of the offset, and it still holds the byte count of the last transfer. On an 8 GB disk the SATA driver answered −4; an address that the command cannot express gives −5. On a disk large enough, the wrong block is read without an error. Set both fields before each command.

### 3. The Cache Benchmark

A loop of 4 KiB reads does not measure the disk. Three of four reads are copies from the cache, and a second run contains no disk access at all. Use reads of 64 KiB or more at positions aligned to 512 bytes, and say so.

### 4. The Crooked Buffer

```c fragment
/* Wrong: every command is copied once more */
IDOS->Read(file, buffer + 2, 65536);
```

Read 64 KiB blocks into `buffer + 2`, and the result is correct, but the driver allocates, copies and frees 64 KiB for each command. Allocate with `AVT_Alignment, 64`.

### 5. The Write Behind the File System's Back

```c fragment
/* Right: name is the DOS device, for example "DH1:" */
if (IDOS->Inhibit(name, DOSTRUE)) {
    write_blocks(io);
    IDOS->Inhibit(name, DOSFALSE);
}
```

Without `Inhibit()` the file system and the cache do not know about the change, and will overwrite it or return old data. The name must be that of the device; since V51.30 volume names and assigns are refused.

### 6. The Silent No

```c fragment
/* Wrong: error 0, and nothing was read */
io->io_Command = TD_READ64;
if (IExec->DoIO((struct IORequest *)io) == 0)
    use(buffer);
```

Do not send command 24 to any disk driver and trust `io_Error`. `p5020sata.device` 54.69 rejects the command with −3 only when length, offset and `io_Actual` are all zero, which is the usual probe. A real request of 512 bytes came back with error 0, `io_Actual` 0 and an untouched buffer, and the program then works with whatever was in it. Look for `NSCMD_TD_READ64` in the answer to `NSCMD_DEVICEQUERY`, and compare `io_Actual` with the length after each transfer.[^probe]

---

## Inside the SATA Driver

`p5020sata.device` contains a port of the Linux libata code with a back end for the Freescale controller. Even the messages in the debug log are those of libata.[^driver]

```mermaid
flowchart TB
    U["Unit"] -->|"request, by PutMsg()"| Q["Port task, priority 12"]
    Q -->|"one work item per request"| W["Work list: requests and events"]
    W --> C["libata core: command, retry, error handling"]
    C --> D["Descriptor: slot 0 to 15"]
    D --> HW["SATA controller"]
    HW -->|"interrupt handler, signal"| Q
```

The diagram shows one port; the other one has the same parts. The tasks are named `p5020sata.device Port 0` and `Port 1` and have priority 12. Port 0 uses the first controller with the virtual interrupt 84, port 1 the second with 85.

**A port is not a unit.** The port task belongs to the hardware. A unit is attached to it when a medium is found and detached when the medium goes away. That is what makes numbers change on removable media.

**Only one command runs at a time.** The driver uses the 16 slots in turn, but starts the next command only when the current one is done, so four requests sent together were executed strictly in order. The controller can hold 16 commands and supports native command queuing (NCQ), and the code of the driver contains messages about it. The emulated disk does not offer NCQ, so we cannot say whether the driver uses it on a real one.

Still, a long request does not lock out others. After each piece of 128 KiB the rest is put at the end of the work list, and a second program gets its turn.

The buffer should be aligned to 64 bytes, in address and length. That is a rule of the driver; the controller itself needs only a multiple of 4. If the buffer is not aligned to 64 bytes, the driver allocates a buffer of its own, transfers into that, and copies.

### What the Controller Reads From Memory

Registers and descriptors of the controller are little-endian; the CPU is big-endian. The driver converts them. The *data* is a byte stream and is not converted.[^descriptor]

```text
Command header table (CHBA), 16 bytes per slot, 16 slots
  +0x0  physical address of the command descriptor
  +0x4  number of PRDs << 16 | length of the command block in bytes
  +0x8  total transfer length
  +0xc  flags: snoop 0x200, NCQ 0x100, ATAPI 0x20 | slot number

Command descriptor, one per slot, 0x450 bytes apart
  +0x00  32 bytes  register block for the disk: command, LBA, count
  +0x20  32 bytes  the disk's answer
  +0x40  16 bytes  ATAPI packet for optical drives
  +0x60  16 bytes per physical region (PRD): address, two reserved words,
         flags (snoop 0x10000000) | byte count
```

A 64 KiB buffer in one physical piece needs one PRD. A buffer 0x40 bytes into a page needed two, as its last bytes fell into another page:

```text
READ DMA  lba 648215  128 sectors
  prd 0   address 0x1b2d0040  length 0xffc0
  prd 1   address 0x19519000  length 0x0040
```

The size of 0x450 bytes is a choice of the driver and leaves room for 63 regions. In the manual a descriptor has 16 entries, and one of them can point to a longer list.

The flag "snoop" lets the controller see the CPU caches: the one in the header applies to the descriptor, the one in each PRD to the data. `StartDMA()` and `EndDMA()` are called nevertheless, because they also keep the mapping in place while the transfer runs.

---

## Compared With Other Systems

| Layer | AmigaOS 4 | AmigaOS 3.x | Linux |
|---|---|---|---|
| File call | dos.library, direct call into SFS, NGFS or `RAM:` | dos.library, packet to a process | system call, VFS |
| Cache | diskcache.library for SFS, fixed size; other file systems have their own buffers | buffers of each file system (`AddBuffers`) | one page cache for everything, grows and shrinks |
| Read past the cache | automatic from 64 KiB on (SFS) | – | `O_DIRECT` |
| Order of requests | order of arrival, long ones in pieces of 128 KiB | – | I/O scheduler, if one is set for the disk |
| Driver interface | exec device with trackdisk and NSD commands | the same, often `scsi.device` | block layer, libata, SCSI layer |
| Raw access | `OpenDevice()`, no permission needed | the same | `/dev/sda`, normally for root and the group `disk` |

For a 3.x programmer, two settings have lost their meaning:[^compare]

- **`de_Mask` and `de_MaxTransfer` are not needed for SATA.** The partitions of the examined disk have the mask 0x7fffffff and a maximum of 0xfffffff, and unaligned transfers work, because the driver bounces them. The 3.x manual describes both as a help for older hard drive systems: they limit the memory and the length of one transfer.
- **`AddBuffers` has little to do with the main cache.** The buffers of an SFS partition are the file system's own; the cache is sized by the library.

---

## FAQ

**Is my file on the disk after `Close()`?** Not necessarily: small writes can wait in the cache. `FlushVolume()` writes them on SFS, but not on NGFS; see [Writes and Flushing](#writes-and-flushing).

**Why do SMART tools not work on a SATA disk?** They send SCSI commands, and the driver imitates only three of them for a hard disk.

**Can I use disks above 2 TiB?** The commands have 64-bit offsets; the limits lie elsewhere, see [Large Disks](disks_and_partitions.md#large-disks).

---

## Versions and Open Questions

What we say about the inside of the SATA driver was read in one version, 54.69. From FE Update 2 on the X5000 uses `p50x0sata.device`, which may behave differently, and the drivers for PCI cards (`sii3114ide.device` and others) may queue in another way. Commands with 48-bit addresses do work: READ DMA EXT was seen on an emulated 5 TiB disk, see [Disks and Partitions](disks_and_partitions.md#large-disks). How long an X5000 needs for a request is open; the 0.4 ms of a one-sector read under emulation say nothing about hardware.

---

## References

- SDK 54.25: `devices/trackdisk.h`, `devices/newstyle.h`, `devices/scsidisk.h`, `libraries/mounter.h`, `dos/filehandler.h`
- `trackdisk.doc`, `diskio.doc`, `exec.doc` (`StartDMA`, `GetDMAList`, `EndDMA`), `dos.doc` (`GetDiskFileSystemData`, `Inhibit`)
- NXP, *QorIQ P5020 Reference Manual*, P5020RM, Rev. 5, chapter 21
- x5000-emu, `docs/x5000-peripherals.md` §9

## See Also

- [The Device Model](device_model.md)
- [Disks and Partitions](disks_and_partitions.md)
- [The DOS Boot](../02_boot/dos_boot.md)
- [Handlers and File Systems](../05_dos/handlers_and_filesystems.md)
- [Memory](../03_exec/memory.md)
- [Block Device Driver](../14_driver_development/block_device_driver.md)
- [Driver Models by Device Class](../14_driver_development/driver_models.md)

[^cache]: Sizes, line format, locking and the bypass were read in the disassembly of diskcache.library 3.31. The cache size, the bypass and the commands per read were also observed on the emulated X5000, in the trace of the emulated controller. That no other Kickstart module and nothing in `L:` uses the library comes from a search for its name in these files.
[^caller]: Before each `DoIO()` the cache library writes the current task into the reply port, so that one permanent request can serve all callers. After a `Read()` the port named the reading program. Seen in the disassembly of 3.31 and on the emulated X5000.
[^split]: Calculated from line and sector size, for a file that starts on a sector border. The disk commands themselves are from the trace.
[^flush]: Controller trace on the emulated X5000 and disassembly of p5020sata.device 54.69; NGFS with NGFileSystem 54.34. The loss of data after a power failure is our conclusion and was not tried.
[^driver]: Disassembly of p5020sata.device 54.69; task names, interrupts and the order of execution from the task list, the boot log and the controller trace of the emulated X5000. 16 commands and NCQ: P5020 manual, sections 21.2 and 21.4.3. Offsets of 4, 8, 16 and 32 bytes caused a copy, 64 did not.
[^descriptor]: Layout from x5000-emu, `docs/x5000-peripherals.md` §9.6, which was derived by disassembly; it agrees with the P5020 manual, section 21.4.4 with tables 21-1 to 21-4, 21-8 and 21-9, which also gives the limit of 4 bytes. The two PRDs are from the controller trace. The purpose of `StartDMA()` is described in `exec.doc/StartDMA`.
[^idecount]: The 20 numbers of `p5020sata.device` 54.69 are listed in [Driver Models](../14_driver_development/driver_models.md#block-devices). Six more (`TD_SEEK`, `NSCMD_TD_SEEK64`, four of the `TD_READ64` family) and three fewer give 23; without the two numbers 0x1D and 0x1E that no SDK header names, 21. Which of the two holds, or whether one named difference is wrong, cannot be decided without a new query on the emulated Pegasos II or Sam460ex.
[^commands]: Support as reported by `NSCMD_DEVICEQUERY` on the emulated machines: p5020sata.device 54.69, usbdisk.device 53.83 and diskimage.device on the X5000, the others on an emulated Pegasos II, Sam460ex and Classic Amiga. Numbers from `devices/trackdisk.h`, `devices/newstyle.h` and `libraries/mounter.h`. Errors, geometry and the three imitated SCSI commands were tried on the X5000 and read in the SATA driver.
[^usb]: Trace of an emulated stick and disassembly of massstorage.usbfd 53.83. The first two variables are described in the `usb_massstorage_readme`; the third is known only from the strings of the driver.
[^example]: Output from the emulated X5000. The behavior of the call is described in `dos.doc/GetDiskFileSystemData`; diskio.library, named under [Choosing the Layer](#choosing-the-layer), in `diskio.doc`; the V51.30 rule of pitfall 5 in `dos.doc/Inhibit`.
[^probe]: Tried on the emulated X5000 and read in the driver code, which leaves `io_Error` as the caller sent it. The −4 of pitfall 2 was seen on the same machine, the −5 only in the code.
[^compare]: AmigaOS 3.x: [`AddBuffers()`](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node013A.html), [AmigaDOS Packets](https://wiki.amigaos.net/wiki/AmigaDOS_Packets), the [SCSI device](http://amigadev.elowar.com/read/ADCD_2.1/Devices_Manual_guide/node0073.html) and [`OpenDevice()`](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node0221.html); `Mask` and `MaxTransfer` in the [description of the mount file](https://wiki.amigaos.net/wiki/AmigaOS_Manual:_AmigaDOS_Additional_Amiga_Directories). Linux: [VFS](https://docs.kernel.org/filesystems/vfs.html), [page cache](https://docs.kernel.org/admin-guide/mm/concepts.html), [open(2)](https://man7.org/linux/man-pages/man2/open.2.html) for `O_DIRECT`, [multi-queue block layer](https://docs.kernel.org/block/blk-mq.html), [libata](https://docs.kernel.org/driver-api/libata.html), and the [default udev rules](https://github.com/systemd/systemd/blob/main/rules.d/50-udev-default.rules.in) for the group. A dash means that we found no source.
