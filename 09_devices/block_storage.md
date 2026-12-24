[← Home](../README.md) · [Devices](README.md)

# Block Storage — From Read() to the Disk and Back

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE; measured on the emulated AmigaOne X5000 with p5020sata.device 54.69, SmartFilesystem 1.293, diskcache.library 3.31, usbdisk.device 53.83. SmartFilesystem 1.293 and diskcache.library 3.31 come from [Enhancer Software](../16_updates/enhancer_software.md); the versions that belong to AmigaOS, 1.290 and 3.30, were not measured here

## Overview

A program reads 4 KiB of a file on a SmartFilesystem (SFS) partition. On AmigaOS 3.x this meant a packet to the file system process, a task switch, an I/O request from there to the driver, and the same way back. On the examined OS 4 system the file system process is not involved. The request that reaches the SATA driver names the *program* as the task to wake: the code of the file system, of the cache library and of the driver's entry point all ran as function calls inside `Read()` `[Live]`.

The first task switch happens at the driver. One task per SATA port takes requests from a queue, builds a command for the controller, and sleeps until the interrupt. In between lies a cache with a sharp edge: reads up to a little under 64 KiB go through it, reads of 64 KiB and more bypass it and go to the disk each time `[RE]` `[Live]`.

This article follows one read through all layers, then looks at each layer: cache, driver, controller, and the differences for USB. How a disk is found and cut into partitions is in [Disks and Partitions](disks_and_partitions.md). How requests work in general is in [The Device Model](device_model.md).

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

1. **dos.library** finds the file system from the file handle and calls it. For SFS, NGFS, `RAM:` and `ENV:` that is a direct call; for CDFileSystem, CrossDOS and FFS a packet and a process switch. See the DOS section for both kinds.
2. **The file system** translates a file position into a block of the partition, and the partition into a byte offset on the disk.
3. **diskcache.library** serves the read from memory, or calls `DoIO()` with `NSCMD_TD_READ64`.
4. **The driver's `BeginIO`** checks the command number, clears `IOF_QUICK` and passes the request to the port task.
5. **The port task** checks offset and length, splits the transfer if needed, and pins the buffer with `StartDMA()`. The physical pieces become the entries of a descriptor table.
6. **The controller** transfers the data by itself. The interrupt handler reads the status and signals the port task; the completion runs in the task, not in the interrupt `[RE]`.
7. **`ReplyMsg()`** wakes the program inside `DoIO()`.

The proof for step 1 is in the cache library: before each `DoIO()` it writes the current task into the reply port, so that one permanent request can serve all callers. After a `Read()` the port names the reading program `[Live]` `[RE]`.

## The Cache

diskcache.library is a Kickstart module and is used by one component only, SmartFilesystem `[RE: string search in all Kickstart and L: modules]`. The other file systems bring their own buffers.

| Property | Value | Evidence |
|---|---|---|
| Size | One tenth of the memory that is free when the library starts. If that would be less than 12.8 MiB, one fortieth, but at least 2 MiB | `[RE]` |
| Size on a 2 GiB machine | 211,910,656 bytes, about 202 MiB | `[Live]` |
| Line | 16 KiB, with a valid bit and a dirty bit for each 512-byte sector | `[RE]` |
| Bypass | Length of 0x10000 bytes or more | `[RE]` `[Live]` |
| Split | Direct transfers are cut into pieces of 64 KiB. A device named `raid.device` is exempt | `[RE]` `[Live]` |
| Concurrency | One semaphore and one request per disk, held during `DoIO()` | `[RE]` |

Traces of single `Read()` calls on a file that had not been read before `[Live]`:

| Program's reads | Commands at the disk | Second pass |
|---|---|---|
| 4 KiB, repeated | 16 KiB for every fourth read, none for the others | none |
| 64 KiB from a position that is block aligned | one of 64 KiB, straight into the program's buffer | the same again |
| 1 MiB | 16 of 64 KiB, one after the other | the same again |
| 100,001 bytes from offset 1 | 16 KiB, then 64 KiB and 33 KiB, then 16 KiB | not tested |

<img src="assets/diskcache_line_and_bypass.svg" width="960" alt="Three reads and their disk commands: four reads of 4 KiB share one cached command of 16 KiB; 1 MiB becomes 16 direct commands of 64 KiB; 100,001 bytes from offset 1 become a cache line, two direct commands and another cache line">

*Commands from the traces above `[Live, emulated]`: SmartFilesystem 1.293, diskcache.library 3.31. The split of case c) into bytes is calculated.*

Case c) asks for 100,001 bytes and moves 129 KiB, because only whole sectors can bypass the cache. The 511 bytes up to the first sector border and the 162 bytes after the last one go through a cache line of 16 KiB each. The 194 sectors between them, 99,328 bytes, are read directly as 64 KiB and 33 KiB `[Inferred: from the line and sector size, for a file that starts on a sector border]`.

Consequences:

- **There is no read-ahead** beyond the line. A program that reads sequentially in 4 KiB steps waits for the disk every fourth time.
- **Big reads do not fill the cache.** A program that reads the same 1 MiB twice waits twice. If you need the data again, keep it.
- **Every 64 KiB costs a round trip** through the port task. The driver could do more: a direct request of 4 MiB is served with commands of 128 KiB `[Live]`.
- **Data stays coherent.** After a direct read the library overlays sectors that are dirty in the cache; after a direct write it updates the lines it has `[RE]`.
- **Raw access is not coherent.** A program that opens the driver itself does not see dirty lines. Call `IDOS->Inhibit()` or `FlushVolume()` first. **On NGFS neither call writes anything**; there the changes reach the disk 1.5 s after the last one ([NGFS](../05_dos/ngfs.md#flushvolume-does-not-flush)) `[RE]` `[Live]` NGFileSystem 54.34.

### Writing

Small writes only mark sectors dirty. The library writes them when the file system asks for it or when it needs the line. Large writes go to the driver at once. In a test a file of 200,000 bytes produced the four data writes immediately; the changed directory and bitmap blocks followed as a group of single sectors at the flush `[Live]`.

What did **not** appear in the trace is a FLUSH CACHE command. `FlushVolume()` ends with ordinary writes on SFS, with none at all on NGFS, and `CMD_UPDATE` on the SATA driver returns success without doing anything `[RE]` `[Live]`. A disk with a volatile write cache may therefore lose sectors that the file system considers safe, if the power fails in that moment `[Inferred]`. The USB driver behaves better: it was seen sending SYNCHRONIZE CACHE after writes `[Live]`.

## The SATA Driver

`p5020sata.device` contains a port of the Linux libata code with a back end for the Freescale controller. The messages in the debug log are those of libata `[RE]`.

```mermaid
flowchart TB
    U["Unit"] -->|"request, by PutMsg()"| Q["Port task, priority 12"]
    Q -->|"one work item per request"| W["Work list: requests and events"]
    W --> C["libata core: command, retry, error handling"]
    C --> D["Descriptor: slot 0 to 15"]
    D --> HW["SATA controller"]
    HW -->|"interrupt handler, signal"| Q
```

The diagram shows one port; the other one has the same parts. The tasks are named `p5020sata.device Port 0` and `Port 1` and have priority 12. Port 0 uses the first controller with the virtual interrupt 84, port 1 the second with 85 `[Live: task list and boot log]`.

**A port is not a unit.** The port task belongs to the hardware. A unit is attached to it when a medium is found and detached when the medium goes away. That is what makes numbers change on removable media `[RE]`.

**One command at a time.** The driver uses the 16 slots in turn, but starts the next command only when the current one is done. Four requests sent together were executed strictly in order `[Live]`. The code contains native command queuing (NCQ) messages, but the emulated disk does not offer NCQ, so its use on real disks is not tested here.

**A long request does not block others.** After each piece of 128 KiB the rest is put at the end of the work list, so a second program gets its turn `[RE]`.

**Bounce buffers.** If the address or length is not a multiple of 64, the driver allocates a buffer, transfers into that, and copies `[RE]`. Offsets of 4, 8, 16 and 32 bytes caused it, 64 did not `[Live]`.

### The descriptor

Registers and descriptors of the controller are little-endian; the CPU is big-endian. The driver converts them. The *data* is a byte stream and is not converted.

```text
Command header table (CHBA), 16 bytes per slot, 16 slots
  +0x0  physical address of the command descriptor
  +0x4  number of PRDs << 16 | length of the command block
  +0x8  total transfer length
  +0xc  flags: ATAPI, NCQ, snoop | slot number

Command descriptor, one per slot, 0x450 bytes apart
  +0x00  32 bytes  register block for the disk: command, LBA, count
  +0x20  32 bytes  the disk's answer
  +0x40  16 bytes  ATAPI packet for optical drives
  +0x60  16 bytes per physical region (PRD): address, ..., byte count
```

Source: x5000-emu, `docs/x5000-peripherals.md` §9.6 `[RE]`. A 64 KiB buffer in one physical piece needs one PRD. A buffer 0x40 bytes into a page needed two, as its last bytes fell into another page `[Live]`:

```text
READ DMA  lba 648215  128 sectors
  prd 0   address 0x1b2d0040  length 0xffc0
  prd 1   address 0x19519000  length 0x0040
```

The flag "snoop" lets the controller see the CPU caches. `StartDMA()` and `EndDMA()` are called nevertheless, because they also keep the mapping in place while the transfer runs `[AutoDoc: exec.doc/StartDMA]`.

## The Commands

The interface to every disk driver is the command set of the floppy driver, extended twice. `trackdisk.doc` in the SDK is still the text about floppies, with chip memory and track buffers. This table says what the commands do in the three disk drivers of the live system.

| Command | Number | SATA | USB | diskimage | Remark |
|---|---|---|---|---|---|
| `CMD_READ`, `CMD_WRITE` | 2, 3 | yes | yes | yes | 32-bit byte offset: first 4 GiB only |
| `NSCMD_TD_READ64`, `NSCMD_TD_WRITE64`, `NSCMD_TD_FORMAT64` | 0xC000, 0xC001, 0xC003 | yes | yes | yes | The normal way |
| `NSCMD_TD_SEEK64` | 0xC002 | no | yes | no | Without use |
| `TD_READ64` family | 24–27 | no, see pitfall 6 | yes | yes | Older numbers; the header recommends the NSD ones |
| `ETD_*` | 0x8000 + n, 0xE000 | no | no | yes | Fail if the disk was changed |
| `CMD_UPDATE`, `CMD_CLEAR` | 4, 5 | success, no action | yes | yes | See "Writing" |
| `TD_CHANGENUM`, `TD_CHANGESTATE` | 13, 14 | yes | yes | yes | `io_Actual` = 0 means: medium present |
| `TD_PROTSTATUS` | 15 | yes | yes | yes | 1 for the optical drive |
| `TD_ADDCHANGEINT`, `TD_REMCHANGEINT` | 20, 21 | yes | yes | yes | The request stays with the driver until removed |
| `TD_GETGEOMETRY` | 22 | yes | yes | yes | 32-bit sector count |
| `NSCMD_TD_GETGEOMETRY64` | 0xA004 | yes | yes | no | 64-bit sector count |
| `TD_EJECT` | 23 | no | no | yes | |
| `HD_SCSICMD` | 28 | partly | yes | yes | See below |
| `NSCMD_TD_CHANGEUNIT` | 0xA005 | yes | yes | no | For the mounter |
| `NSCMD_TD_ADDSTATCALLBACK` | 0xA006 | no | yes | no | Reports reads and writes, e.g. for an activity light |

Support as reported by `NSCMD_DEVICEQUERY` `[Live]`, numbers from `devices/trackdisk.h`, `devices/newstyle.h` and `libraries/mounter.h` `[SDK]`.

**Other machines have other lists.** On FE Update 2, `peg2ide.device` 53.22 (Pegasos II) and `sii3112ide.device` 53.22 (Sam460ex) report the same 22 commands `[Live, emulated]`. Against the SATA column they have `TD_SEEK`, `NSCMD_TD_SEEK64` and the `TD_READ64` family in addition, and lack `CMD_UPDATE`, `NSCMD_TD_GETGEOMETRY64` and `NSCMD_TD_CHANGEUNIT`. `cybppc.device` 53.2 on a Classic Amiga lists neither the `TD_READ64` family nor these three. `trackdisk.device` 52.3 there has no 64-bit command at all. `NSCMD_TD_READ64` is the only 64-bit read that all hard disk drivers tested have in common.

**Offsets.** The 64-bit commands take the byte offset in two fields: `io_Offset` holds the lower half, `io_Actual` the upper half. Offset and length must be multiples of the sector size; otherwise the driver answers −5 or −4 `[RE]` `[Live]`.

**Geometry.** The SATA driver reports a disk as one head, one sector per track and as many cylinders as sectors `[Live]`. Above 2^32 sectors it reports 8 sectors per track, see [Disks and Partitions](disks_and_partitions.md). Cylinders have no physical meaning any more. They only survive as the unit in which an RDB describes partitions.

**SCSI commands on a SATA disk.** `HD_SCSICMD` works fully on an optical drive, where the packet goes to the drive. On a disk the driver itself imitates three commands: TEST UNIT READY, INQUIRY and READ CAPACITY(10). Everything else, such as MODE SENSE or START STOP UNIT, returns −3. `scsi_Actual` stays 0 even though data was delivered `[RE]` `[Live]`. SMART tools and spin-down utilities written for SCSI cannot work through this path.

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

*Transfer sizes seen on the emulated X5000 `[Live]`: diskcache.library 3.31. The 32 KiB are those of one emulated stick.*

`massstorage.usbfd` is started by the USB stack for each storage device. It creates `usbdisk.device` when needed and gives each logical unit of the stick a unit number `[RE]`. Differences to SATA:

- Every command becomes a SCSI command. For each medium the trace shows INQUIRY, TEST UNIT READY, READ CAPACITY(10) and MODE SENSE(10) before the first read `[Live]`.
- A request of 1 MiB became 32 SCSI reads of 32 KiB, one after the other `[Live]`.
- Three firmware variables influence it. `usb_massstorage_limit_64` limits a transfer to 64 sectors for sticks that fail with more, and `usb_massstorage_ignore` lists devices to leave alone `[AutoDoc: usb_massstorage_readme]`. `usb_massstorage_paranoia` appears only in the driver; its messages speak of reading blocks again and comparing SHA-1 checksums `[RE: strings]`. The 32 KiB seen above equal 64 sectors; whether that is the default or a setting of this guest was not checked.

## A Complete Example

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

Run in the guest `[Live]`:

```text
ADH1:   p5020sata.device unit 0, 64-bit commands: yes
        partition starts at byte 2153742336, sector size 512
        error 0, first long 0x53465302, DOS type 0x53465302
USB1:   usbdisk.device unit 1, 64-bit commands: yes
        partition starts at byte 512, sector size 512
        error 0, first long 0xeb3c9042, DOS type 0x46415432
```

`GetDiskFileSystemData()` does not start the file system when it is given a device name with a colon `[AutoDoc: dos.doc]`. So the program also works on a partition whose file system would crash.

### Which interface to use

| Task | Use |
|---|---|
| Files | dos.library |
| Blocks of one partition, for a repair tool | diskio.library: 64-bit block numbers relative to the partition, own cache, `DIOS_Inhibit` and `DIOS_ReadOnly` tags `[AutoDoc: diskio.doc]` |
| A whole disk, partition tables | the device with `NSCMD_TD_READ64` |
| Drive functions of an optical drive | the device with `HD_SCSICMD` |
| Appearance and removal of media | mounter.library as a driver, `TD_ADDCHANGEINT` as a file system |

## Pitfalls

### 1. `CMD_READ` beyond 4 GiB

```c fragment
/* WRONG: excerpt, block is a uint32 */
io->io_Command = CMD_READ;
io->io_Offset = block * 512;
```

**Why it fails**: the product wraps at 2^32. The driver reads block `n − 8388608` without an error. With a write it destroys the first partition.

**Right**: calculate in `uint64`, use `NSCMD_TD_READ64`, and refuse the access if the driver does not have it.

### 2. A stale `io_Actual`

**Wrong**: reuse the request for `NSCMD_TD_READ64` and set only `io_Offset`.

**Why it fails**: `io_Actual` is the upper half of the offset, and it still holds the byte count of the last transfer. The read goes to a place terabytes away. On the 8 GB test disk the SATA driver answered −4 `[Live]`; an address that the command cannot express gives −5 `[RE]`. On a disk large enough, the wrong block is read without an error.

**Right**: set both fields before each command.

### 3. Measuring the disk with small reads

**Wrong**: time a loop of 4 KiB reads and call the result disk speed.

**Why**: three of four reads are copies from the cache, and a second run contains no disk access at all.

**Right**: use reads of 64 KiB or more at positions aligned to 512 bytes, and say so.

### 4. Many small unaligned buffers

**Wrong**: `Read()` 64 KiB blocks into `buffer + 2`.

**Why**: the result is correct, but the driver allocates, copies and frees 64 KiB for each command.

**Right**: allocate with `AVT_Alignment, 64`.

### 5. Writing to the device below a mounted file system

**Why it fails**: the file system and the cache do not know about it, and will overwrite the change or return old data.

**Right**: `IDOS->Inhibit(name, DOSTRUE)`, write, `IDOS->Inhibit(name, DOSFALSE)`. The name must be that of the device; since V51.30 volume names and assigns are refused `[AutoDoc: dos.doc/Inhibit]`.

### 6. `TD_READ64` without a query

**Wrong**: send command 24 to any disk driver and trust `io_Error`.

**Why it fails**: `p5020sata.device` 54.69 rejects the command with −3 only when length, offset and `io_Actual` are all zero, which is the usual probe. A real request of 512 bytes came back with error 0, `io_Actual` 0 and an untouched buffer `[Live]` `[RE]`. The program then works with whatever was in the buffer.

**Right**: look for `NSCMD_TD_READ64` in the answer to `NSCMD_DEVICEQUERY`, and compare `io_Actual` with the length after each transfer.

## What 3.x and Linux Programmers Get Wrong

- **`de_Mask` and `de_MaxTransfer` are not needed for SATA.** The partitions of the test disk have the mask 0x7fffffff and a maximum of 0xfffffff, and unaligned transfers work, because the driver bounces them. On 3.x a wrong value destroyed data.
- **`AddBuffers` has little to do with the main cache.** The buffers of an SFS partition are the file system's own; the cache is sized by the library.
- **There is no unified page cache.** Memory used by diskcache.library is fixed when the machine starts. It neither grows nor shrinks with demand.
- **There is no I/O scheduler.** Requests are executed in the order of arrival; the only fairness is the split into 128 KiB pieces.
- **There is no `O_DIRECT` flag.** The size of the read is the switch.

## What Is Not Known

- Whether the driver uses NCQ on suitable real disks. The emulated disks do not offer it. The commands with 48-bit addresses were seen: READ DMA EXT on an emulated 5 TiB disk, see [Disks and Partitions](disks_and_partitions.md#large-disks).
- How long an X5000 needs for a request. Under emulation a one-sector read takes about 0.4 ms, which says nothing about hardware.
- How the drivers for PCI cards (`sii3114ide.device` and others) differ in queueing. Only the command lists of two IDE drivers were read.
- Whether `p50x0sata.device`, the driver for the X5000 from FE Update 2 on, behaves like 54.69.

## References

- SDK 54.25: `devices/trackdisk.h`, `devices/newstyle.h`, `devices/scsidisk.h`, `libraries/mounter.h`, `dos/filehandler.h`
- `trackdisk.doc`, `diskio.doc`, `exec.doc` (`StartDMA`, `GetDMAList`, `EndDMA`), `dos.doc` (`GetDiskFileSystemData`, `Inhibit`)
- Disassembly of `p5020sata.device` 54.69 and `diskcache.library` 3.31; strings of `massstorage.usbfd` 53.83 `[RE]`
- x5000-emu, `docs/x5000-peripherals.md` §9
- Traces of the emulated controller (QEMU) during test programs `[Live]`

## See Also

- [The Device Model](device_model.md)
- [Disks and Partitions](disks_and_partitions.md)
- [The DOS Boot](../02_boot/dos_boot.md)
- [Memory](../03_exec/memory.md)
- [Driver Models by Device Class](../14_driver_development/driver_models.md)
