[← Home](../README.md) · [Devices](README.md)

# CD and Optical Drives — ATAPI, CDFileSystem, Audio Tracks, Booting

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE; measured on the emulated AmigaOne X5000 with CDFileSystem 53.4, mounter.library 53.19, p5020sata.device 54.69, usbdisk.device 53.83, diskimage.device 53.4

## Overview

Insert a data CD, and it appears as `CD1:`. Replace it with another one, and `CD1:` may answer "No disk present", while the new disc sits on the desktop. It is now in `CD2:`, although the machine has a single drive `[Live]`. Put the first disc back, and it is in `CD1:` again.

The reason is that on OS 4 an optical drive is not a DOS device. The mounter treats a disc as it treats a USB stick: as a medium that comes and goes. It recognizes media by their layout, and for a disc the layout is its size.

The rest follows a short chain. A block driver passes SCSI commands to the drive, on SATA with the packet commands of ATAPI (ATA Packet Interface); the mounter detects the disc, and **CDFileSystem** turns it into files, including audio tracks, which appear as AIFF files. There is no `cd.device`. The SDK still contains its autodoc, but that describes the CD32.

This article covers the discovery of a drive, the commands on the wire, the rules by which CDFileSystem picks a format, audio, and booting. The general path of a read is in [Block Storage](block_storage.md).

## Three Ways to a CD Volume

| Way | Driver | Found by | DOS name |
|---|---|---|---|
| ATAPI drive on SATA | `p5020sata.device` | the driver announces it to the mounter | `CD1:` |
| USB drive | `usbdisk.device` | the driver announces it to the mounter | `USB0:` |
| Image file | `diskimage.device`, units 4 and 5 | mountlist in `DEVS:DOSDrivers` | `ICD0:`, `ICD1:` |

`[Live]`. The number is the unit number of the medium.

For older controllers there is a fourth way. The file `Kickstart/diskboot.config` lists drivers with a number of units and flags, where 2 means "mount CD/DVD". The module `diskboot` opens these units one after the other during boot. The drivers of the X5000 are not in the list and do not need it `[Live]`. [The DOS Boot](../02_boot/dos_boot.md) explains how the finders divide the work.

```mermaid
flowchart LR
    ATAPI["ATAPI drive"] --> SATA["p5020sata.device"]
    USB["USB drive"] --> UD["usbdisk.device"]
    IMG["ISO, CUE, NRG, ... file"] --> DI["diskimage.device"]
    SATA -->|"AnnounceDevice"| M["mounter.library"]
    UD -->|"AnnounceDevice"| M
    OLD["a1ide.device, ..."] --> DB["diskboot,<br/>diskboot.config"]
    M --> FS["CDFileSystem<br/>one process per DOS device"]
    DB --> FS
    DI -->|"mountlist"| FS
    FS -->|"HD_SCSICMD"| SATA
    FS -->|"HD_SCSICMD"| UD
    FS -->|"HD_SCSICMD"| DI
```

## What Happens When a Disc Goes In

An ATAPI drive does not interrupt when the tray closes, so the driver has to ask. The sequence below was recorded at the emulated drive of the SATA port `[Live, emulated]`:

| Time | Command | Sender | Purpose |
|---|---|---|---|
| every 2 s | TEST UNIT READY | driver | medium present? |
| every 2 s, while empty | plus REQUEST SENSE | driver | reason: 2/3A, no medium |
| 0 ms | READ CAPACITY(10), twice | driver, mounter | number of sectors, sector size |
| 0.4 to 6 ms | READ(10), sectors 0 to 15, one by one | mounter | search for an RDB |
| 6.5 ms | READ(10), sector 0, twice | mounter | GPT and MBR |
| 7.7 ms | READ TOC, format 2, 0x450 bytes | mounter | sessions and tracks |
| 8.7 to 18 ms | READ(10), sectors 0, 16, 256, READ TOC | mounter, then CDFileSystem | ISO 9660, HFS, UDF signatures |
| 18 to 27 ms | READ(10), sectors 16 to 19, 21, 22 | CDFileSystem | volume descriptors, path table, root directory |

The attribution to a sender is inferred from the disassembly of both modules. The whole recognition takes about 40 commands. A real drive needs time to spin up before the first of them succeeds; the mounter allows for that with repeated TEST UNIT READY commands, up to 15 of them `[RE: mounter.library 53.19]`.

On average one second passes between closing the tray and the reaction, because of the polling interval.

### Why the Disc Changes Its Name

The mounter remembers the layout of every medium that it has seen on a driver: start, end and file system type of each partition. A disc is a single partition from sector 0 to the last one. If a new disc has the same length as an earlier one, it gets the old unit and the old DOS device back. If not, it gets the next number `[RE]` `[Live]`:

| Action | `CD1:` | `CD2:` |
|---|---|---|
| Disc A, 450 sectors, present at boot | volume A | – |
| Disc B, also 450 sectors | volume B | – |
| Disc C, 888 sectors | No disk present | volume C |
| Disc A | volume A | No disk present |
| Disc C | No disk present | volume C |

The Exec unit moves with it. While disc C was in the drive, `OpenDevice("p5020sata.device", 1, ...)` failed and unit 2 worked. With an empty drive both failed. A program with a fixed unit number in its settings will therefore stop working after a change of discs.

This rests on images in an emulated drive. The logic is in software and does not depend on the drive, but a real one was not tested.

## The SCSI Commands

`p5020sata.device` and `usbdisk.device` give raw SCSI access through `HD_SCSICMD`. For an ATAPI drive the SATA driver passes command blocks of 6 to 16 bytes through unchanged `[RE]`. CDFileSystem uses these `[RE: CDFileSystem 53.4]` `[Live]`:

| Command | Code | Use |
|---|---|---|
| READ TOC | 0x43 | tracks, sessions, type of each track |
| READ CD MSF | 0xB9 | audio sectors, 2352 bytes; Video CD sectors, 2324 or 2328 bytes |
| READ CD-DA | 0xD8 | fallback, vendor command of old drives |
| MODE SELECT(6), READ(10) | 0x15, 0x28 | second fallback: switch the sector size to 2352, read, switch back |

Ordinary data goes through the block commands of the driver. The driver translates them to READ(10) `[Live]`. The documentation asks for a drive that follows ATAPI or SCSI-3 MMC, and warns that audio, Video CD and multisession may be slow or fail with older ones `[AutoDoc: cdfs.readme]`.

## Which Format Is Shown

A disc often carries several directory trees. CDFileSystem supports ISO 9660, Rock Ridge with the Amiga extensions, Joliet, HFS, HFS+, UDF, audio, Video CD and multisession, but not sets of several volumes `[AutoDoc: CDFileSystem.doc]`. This is the choice for generated discs `[Live]`:

| Disc contains | Shown |
|---|---|
| ISO 9660 with Rock Ridge, and Joliet | the ISO tree with Rock Ridge |
| ISO 9660 and Joliet | Joliet: `A Long Mixed-Case Name.text` |
| ISO 9660 and HFS | ISO 9660 |
| ISO 9660 and HFS, Ctrl held | HFS |

The first row has a practical consequence. One image had Rock Ridge attributes but no Rock Ridge *names*. It appeared with the bare names in capitals, although Joliet had the right ones. If a disc shows `README.TXT` where another system shows `readme.txt`, this is a likely reason.

Keys held while the disc is recognized:

| Key | Effect | Evidence |
|---|---|---|
| Ctrl | hybrid disc: HFS instead of ISO 9660 | `[Live]`. `cdfs.readme` says so; the newer `CDFileSystem.doc` states the reverse and is wrong for version 53.4 |
| Ctrl | mixed disc: hides the data track | `[AutoDoc]`, not tested |
| Shift | mixed disc: hides the audio tracks | `[AutoDoc]`, not tested |

CDFileSystem reports every disc as read-only. Names may have up to 107 characters `[Live]`.

## Audio Tracks Are Files

An audio disc has no file system. CDFileSystem invents one:

```text
Unit    Size Used Free Full Errors Status    Name
ICD0: 1,722K  750    0 100%      0 Read Only AudioCD_02000002EE

Track01                      705654 ----rwed 01-Jan-78 00:00:00
Track02                     1058454 ----rwed 01-Jan-78 00:00:00
```

`[Live]`, a generated disc with 4 and 6 seconds of sound, mounted from a CUE file. The volume name contains the number of tracks (0x02) and the length in sectors (0x000002EE = 750). It serves as an identification of the disc, and two different discs can share it.

Each file is an AIFF file of 54 bytes header plus the samples: 4 s × 75 sectors × 2352 bytes + 54 = 705,654. The header exists only in the memory of the file system:

```text
46 4f 52 4d 00 0a c4 6e 41 49 46 46 43 4f 4d 4d   FORM....AIFFCOMM
00 00 00 12 00 02 00 02 b1 10 00 10 40 0e ac 44   2 channels, 176400 frames, 16 bits, 44100 Hz
00 00 00 00 00 00 53 53 4e 44 00 0a c4 48 00 00   SSND
00 00 00 00 00 00 | 00 00 00 00 01 f5 fe 0b ...   first sample 0, second 0x01F5
```

A CD delivers samples in little-endian order, AIFF is big-endian. The image contains `f5 01`, the file `01 f5`: CDFileSystem swaps every sample while reading `[Live]`. "Ripping" a track is therefore `Copy CD1:Track01 RAM:`, and any program that plays AIFF plays the disc. The path to the speaker is digital, through [AHI](ahi_audio.md).

```mermaid
sequenceDiagram
    participant P as Program
    participant F as CDFileSystem process
    participant D as Driver
    participant C as Drive
    P->>F: packet: Read() of CD1:Track01
    F->>D: HD_SCSICMD, READ CD MSF (0xB9)
    D->>C: ATAPI packet
    alt drive accepts the command
        C-->>D: sectors of 2352 bytes
        D-->>F: raw samples, little-endian
    else drive rejects the command
        C-->>D: error
        D-->>F: io_Error
        F->>D: READ CD-DA (0xD8)
        Note over F,D: If this fails too: MODE SELECT<br/>to 2352 bytes, then READ(10)
        D-->>F: raw samples, little-endian
    end
    F->>F: swap bytes, add the header at offset 0
    F-->>P: AIFF data
```

The emulated ATAPI drive has no audio discs, so the commands in this diagram come from disassembly, and the file contents from the image device.

What this scheme does not give: play, pause and position in the drive itself, sub-channel data, CD-Text and error correction for scratched discs. `Utilities/PlayCD` exists as a player `[Live]`; how it drives the disc was not examined.

## What Became of cd.device

`cd.doc` in the SDK describes a device with `CD_PLAYLSN`, `CD_READXL`, `CD_ADDFRAMEINT` and more. It is the ROM device of the CD32 `[Inferred: from its commands and text]`. On the X5000 `OpenDevice("cd.device", 0, ...)` returns −1 `[Live]`.

| CD32 command | On OS 4 |
|---|---|
| `CD_READ` | `NSCMD_TD_READ64`, or read the file |
| `CD_TOCLSN`, `CD_TOCMSF` | READ TOC with `HD_SCSICMD` |
| `CD_PLAYLSN`, `CD_PLAYTRACK` | read `TrackNN` and play with AHI |
| `CD_QCODELSN` | READ SUB-CHANNEL with `HD_SCSICMD`, if the drive supports it |
| `CD_READXL` | no equivalent; use asynchronous reads |
| `CD_ADDCHANGEINT` | `TD_ADDCHANGEINT`, or notification about volumes from input.device |
| `CD_EJECT` | START STOP UNIT (0x1B) with `HD_SCSICMD`; not tested. Of the three disk drivers only `diskimage.device` lists `TD_EJECT`, see [Block Storage](block_storage.md) |

The right column is a proposal based on the device commands, not a documented migration path.

## Booting From a CD

Two programs decide, at two different times.

**The firmware.** Something must first load the Kickstart. `amigaboot` recognizes a disc without an RDB if sector 16 contains `CD001` and the system identifier `AMIGA BOOT`. It then reads `Kickstart/Kicklayout` from ISO 9660 `[x5000-emu, docs/x5000-boot-sd.md §7.3]`. A Rigid Disk Block is not required.

**The mounter.** When the kernel runs, the same system identifier decides about the boot priority `[RE]` `[Live]`:

| Disc | Boot priority of its node |
|---|---|
| system identifier `AMIGA BOOT` | 10 |
| any other | −128, never booted |

This concerns discs that are present at power-on. A disc inserted later becomes a DOS device without a boot node; its environment showed the priority 0, which has no effect `[Live]`.

The usual hard disk partition has 0, so an AmigaOS disc wins. In a test, an ISO image with the changed identifier was present in the drive at power-on, while the Kickstart came from the card. The log then reads `Name: CD1`, `bootPri = 10`, and `Handover to dos for "CD1"`; the `Startup-Sequence` of the disc was read instead of that of the hard disk `[Live, emulated]`. Loading the Kickstart itself from a disc was not tested.

The identifier is a field of 32 characters at byte 8 of sector 16. With `mkisofs` it is set by `-sysid "AMIGA BOOT"`.

The CD32 and CDTV identifiers also occur in CDFileSystem as strings. What they cause was not examined; a 68k game disc does not boot on this hardware in any case.

## Images Instead of Discs

`diskimage.device` offers the same SCSI interface over a file, so CDFileSystem does not notice a difference. The formats are plug-ins in `DEVS:DiskImage`: CUE, CCD, NRG, MDS, CISO, DMG, UIF and others `[Live]`.

```sh
MountDiskImage DRIVE ICD0: INSERT RAM:album.cue
MountDiskImage DRIVE ICD0: EJECT
```

The first form was used for the audio test above; `EJECT` is taken from the argument template of the command. `ICD0:` has a fixed name, because it comes from a mountlist and not from the mounter.

## A Complete Example

`cdtoc` prints the table of contents of a disc through `HD_SCSICMD`.

```c
/* cdtoc DEVICE UNIT: list the tracks of a disc with SCSI commands */
#include <proto/exec.h>
#include <proto/dos.h>
#include <devices/scsidisk.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define TOC_SIZE 804                    /* 4 bytes header + 100 entries of 8 */

struct Shared {                         /* everything the driver touches */
    struct SCSICmd cmd;
    uint8 cdb[12];
    uint8 sense[32];
};

static int32 Scsi(struct IOStdReq *io, struct Shared *s, const uint8 *cdb, uint32 cdbLen,
                  APTR data, uint32 length)
{
    memset(s, 0, sizeof(*s));
    memcpy(s->cdb, cdb, cdbLen);
    s->cmd.scsi_Data = data;
    s->cmd.scsi_Length = length;
    s->cmd.scsi_Command = s->cdb;
    s->cmd.scsi_CmdLength = cdbLen;
    s->cmd.scsi_Flags = SCSIF_READ | SCSIF_AUTOSENSE;
    s->cmd.scsi_SenseData = s->sense;
    s->cmd.scsi_SenseLength = sizeof(s->sense);

    io->io_Command = HD_SCSICMD;
    io->io_Data = &s->cmd;
    io->io_Length = sizeof(s->cmd);
    return IExec->DoIO((struct IORequest *)io);
}

static uint32 Be32(const uint8 *p)      /* SCSI data is big-endian, like the CPU */
{
    return ((uint32)p[0] << 24) | (p[1] << 16) | (p[2] << 8) | p[3];
}

int main(int argc, char **argv)
{
    CONST_STRPTR name = argc > 1 ? argv[1] : "p5020sata.device";
    uint32 unit = argc > 2 ? strtoul(argv[2], NULL, 0) : 1;
    static const uint8 testReady[6] = { 0x00 };
    static const uint8 readToc[10] = { 0x43, 0, 0, 0, 0, 0, 0, TOC_SIZE >> 8, TOC_SIZE & 255, 0 };
    BOOL open = FALSE;
    int rc = RETURN_FAIL;

    struct MsgPort *port = IExec->AllocSysObject(ASOT_PORT, NULL);
    struct IOStdReq *io = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
        ASOIOR_Size, sizeof(*io) + 128, ASOIOR_ReplyPort, port, TAG_END);
    struct Shared *s = IExec->AllocVecTags(sizeof(*s), AVT_Type, MEMF_SHARED, TAG_END);
    uint8 *toc = IExec->AllocVecTags(TOC_SIZE, AVT_Type, MEMF_SHARED,
                                     AVT_Alignment, 64, AVT_ClearWithValue, 0, TAG_END);
    if (!port || !io || !s || !toc ||
        IExec->OpenDevice(name, unit, (struct IORequest *)io, 0) != 0) {
        printf("cannot open %s unit %lu\n", name, (unsigned long)unit);
        goto cleanup;
    }
    open = TRUE;

    int32 err = Scsi(io, s, testReady, sizeof(testReady), NULL, 0);
    if (err != 0) {
        printf("not ready: error %ld, status %u, sense %x/%02x/%02x\n", (long)err,
               s->cmd.scsi_Status, s->sense[2] & 15, s->sense[12], s->sense[13]);
        rc = RETURN_WARN;
        goto cleanup;
    }

    err = Scsi(io, s, readToc, sizeof(readToc), toc, TOC_SIZE);
    if (err != 0 || (toc[0] == 0 && toc[1] < 2)) {
        printf("READ TOC: error %ld\n", (long)err);
        goto cleanup;
    }

    /* Use the length in the data: usbdisk.device leaves scsi_Actual at 0 */
    uint32 length = ((toc[0] << 8) | toc[1]) + 2;
    if (length > TOC_SIZE)
        length = TOC_SIZE;
    printf("tracks %u to %u\n", toc[2], toc[3]);
    for (uint32 at = 4; at + 8 <= length; at += 8) {
        const uint8 *t = toc + at;
        if (t[2] == 0xAA)
            printf("lead-out at sector %lu\n", (unsigned long)Be32(t + 4));
        else
            printf("track %2u: sector %lu, %s\n", t[2], (unsigned long)Be32(t + 4),
                   (t[1] & 4) ? "data" : "audio");
    }
    rc = RETURN_OK;

cleanup:
    if (open) IExec->CloseDevice((struct IORequest *)io);
    IExec->FreeVec(toc);
    IExec->FreeVec(s);
    if (io)   IExec->FreeSysObject(ASOT_IOREQUEST, io);
    if (port) IExec->FreeSysObject(ASOT_PORT, port);
    return rc;
}
```

Output for the audio image, for a data disc on SATA and for the hard disk `[Live]`:

```text
> cdtoc diskimage.device 4
tracks 1 to 2
track  1: sector 0, audio
track  2: sector 300, audio
lead-out at sector 750

> cdtoc p5020sata.device 2
tracks 1 to 1
track  1: sector 0, data
lead-out at sector 888

> cdtoc p5020sata.device 0
READ TOC: error -3
```

A SATA hard disk has no SCSI command set; the driver imitates only a few commands and refuses the others with `IOERR_NOCMD` (−3).

## Pitfalls

### 1. Trusting `scsi_Actual`

```c fragment
/* WRONG: excerpt */
if (cmd.scsi_Actual < 4)
    return NOTHING_READ;
```

**Why it fails**: `usbdisk.device` 53.83 transfers the data but leaves `scsi_Actual` at 0. It fills `io_Actual` with the requested length instead, even if the drive sent less. `p5020sata.device` with an optical drive and `diskimage.device` set `scsi_Actual` `[Live]`; for the few commands that the SATA driver imitates on a hard disk it stays 0 too, see [Block Storage](block_storage.md).

**Right**: clear the buffer before the command, and use the length field that nearly every SCSI answer contains.

### 2. Remembering `CD1:` or the unit number

**Why it fails**: both belong to the disc, not to the drive.

**Right**: open files by volume name. To find the drives, walk through the DOS list and select file systems with the DOS type 0x43443031.

### 3. Assuming 512 bytes per sector

**Why it fails**: `NSCMD_TD_READ64` with an offset or length that is not a multiple of 2048 is invalid on a disc.

**Right**: ask for the geometry and use `dg_SectorSize`.

### 4. Sending SCSI commands to every block device

**Why it fails**: `HD_SCSICMD` exists on SATA disks as well, but most commands fail there.

**Right**: check `dg_DeviceType` for `DG_CDROM` (5).

### 5. Taking "no medium" for "no drive"

**Why it fails**: an empty drive gives an error for `OpenDevice()` or for the first command, depending on driver and history.

**Right**: report both cases to the user in the same way: insert a disc and try again.

## What 3.x and Linux Programmers Get Wrong

- **No `L:CDFileSystem`, no `DEVS:DOSDrivers/CD0`.** On 3.x every user configured device, unit and memory type. On OS 4 the drive is found, and the file system is a Kickstart module.
- **There is no `/dev/cdrom`.** Nothing represents the drive permanently.
- **Rock Ridge wins over Joliet**, but the volume must have Rock Ridge names to profit from it.
- **No separate tool is needed for ripping.** Linux and Windows need one; here `Copy` is enough.
- **Mounting is automatic, and no `umount` is needed.** When a disc was ejected, its volume disappeared without a command `[Live]`. The command `C:Dismount` exists, but it removes the DOS device, not the disc. What happens to a program with an open file on it was not tested for discs; for a stick see [Disks and Partitions](disks_and_partitions.md#unplugging-and-plugging-again).

## What Is Not Known

- Whether real ATAPI and USB drives behave like the emulated ones, especially for audio.
- How Shift and Ctrl act on mixed discs.
- How the mounter treats rewritable media of the same size. Two discs with an equal number of sectors look the same to it.
- Writing to DVD-RAM and CD-RW with FFS or SFS. The tool `System/FormatCDRW` is present, but was not examined.
- Copy-protected DVD video and Blu-ray were not examined.

## References

- SDK 54.25: `devices/scsidisk.h`, `devices/trackdisk.h`; `cd.doc` (CD32), `mounter.doc`
- AmigaOS 4.1 FE documentation: `CDFileSystem.doc`, `cdfs.readme`; `Kickstart/diskboot.config`
- Disassembly of CDFileSystem 53.4 and mounter.library 53.19 `[RE]`
- x5000-emu, `docs/x5000-boot-sd.md` §7.3
- Guest runs with generated ISO, Joliet, HFS hybrid and CUE/BIN images; packet trace of the emulated ATAPI drive `[Live]`

## See Also

- [Block Storage](block_storage.md)
- [Disks and Partitions](disks_and_partitions.md)
- [The Device Model](device_model.md)
- [AHI Audio](ahi_audio.md)
- [Handlers and File Systems](../05_dos/handlers_and_filesystems.md)
- [The DOS Boot](../02_boot/dos_boot.md)
