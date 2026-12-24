[← Home](../README.md) · [Devices](README.md)

# CD and Optical Drives — ATAPI, CDFileSystem, Audio Tracks, Booting

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE with CDFileSystem 53.4 and mounter.library 53.19; examined with emulated drives and image files, not with a real drive

## Overview

Insert a data CD into an AmigaOS 4 machine, and it appears on the Workbench as a volume, usually with the DOS name `CD1:`. Its files can be read like those of any other disk. An audio CD appears as a volume too, and its tracks are sound files. This page explains how the system does this, what you can expect from the different kinds of discs, and how a program talks to the drive itself.

Three parts work together. A **block driver**, the same that serves the hard disks, passes commands to the drive; on SATA these are the packet commands of ATAPI (ATA Packet Interface), which are SCSI commands in an ATA envelope. The **mounter** ([Disks and Partitions](disks_and_partitions.md)) notices the disc and gives it a DOS name. **CDFileSystem** turns the contents of the disc into files.

There is no special device for CDs any more. `cd.device`, whose autodoc you still find in the SDK, belongs to the CD32; see [What Became of cd.device](#what-became-of-cddevice).

One behavior surprises everybody at first: **the DOS name belongs to the disc and not to the drive.** Replace the disc in `CD1:` with another one, and `CD1:` may answer "No disk present", while the new disc sits on the desktop. It is now in `CD2:`, although the machine has a single drive. Put the first disc back, and it is in `CD1:` again. The mounter treats a disc as it treats a USB stick, as a medium that comes and goes, and it recognizes media by their layout. For a disc the layout is its size. So use the volume name of a disc, not `CD1:`.

To follow the programming part you should know how requests are sent to a device: [The Device Model](device_model.md).

---

## Basic Use

No configuration is needed for a drive on SATA or USB. In a Shell, with a disc in the drive:

```sh
List CD1:                       ; the files of a data disc
Copy CD1:Track01 RAM:           ; "rip" the first track of an audio disc
MountDiskImage DRIVE ICD0: INSERT RAM:album.cue    ; use an image file as a disc
```

| You want to | Use | Section |
|---|---|---|
| Read files | the volume, through dos.library | – |
| Copy or play audio tracks | the files `TrackNN` of the disc | [Audio Tracks](#audio-tracks-are-files) |
| Use an ISO, CUE or NRG file | `MountDiskImage` | [Images](#images-instead-of-discs) |
| Read the table of contents, sub-channels, drive functions | `HD_SCSICMD` | [SCSI Commands](#the-scsi-commands), [example](#complete-example-read-the-table-of-contents) |
| Read raw 2048-byte sectors of a data disc | `NSCMD_TD_READ64` | [Block Storage](block_storage.md) |
| Start AmigaOS from a disc | a disc with the system identifier `AMIGA BOOT` | [Booting](#booting-from-a-cd) |

---

## Three Ways to a CD Volume

| Way | Driver | Found by | DOS name |
|---|---|---|---|
| ATAPI drive on SATA | `p5020sata.device` | the driver announces it to the mounter | `CD1:` |
| USB drive | `usbdisk.device` | the driver announces it to the mounter | `USB0:` |
| Image file | `diskimage.device`, units 4 and 5 | mountlist in `DEVS:DOSDrivers` | `ICD0:`, `ICD1:` |

The number in the name is the unit number of the medium.[^ways]

For older controllers there is a fourth way. The file `Kickstart/diskboot.config` lists drivers with a number of units and flags, where 2 means "mount CD/DVD". The module `diskboot` opens these units one after the other during boot. The drivers of the X5000 are not in the list and do not need it. [The DOS Boot](../02_boot/dos_boot.md) explains how the finders divide the work.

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

---

## What Happens When a Disc Goes In

An ATAPI drive does not interrupt when the tray closes, so the driver has to ask, every two seconds. On average one second passes before anything reacts. Then about 40 commands reach the drive in quick succession:[^insert]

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

The same commands by sender. All of them pass through the block driver; the arrows show who asked:

```mermaid
sequenceDiagram
    participant C as Drive
    participant D as p5020sata.device
    participant M as Mounter
    participant F as CDFileSystem
    loop every 2 s, drive empty
        D->>C: TEST UNIT READY, REQUEST SENSE
        C-->>D: 2/3A, no medium
    end
    Note over C: disc goes in
    D->>C: TEST UNIT READY
    D->>C: READ CAPACITY(10)
    D->>M: AnnounceDevice()
    M->>C: READ CAPACITY(10)
    M->>C: READ(10), sectors 0 to 15: an RDB?
    M->>C: READ(10), sector 0: GPT or MBR?
    M->>C: READ TOC: sessions and tracks
    Note over M,F: mounter first, then CDFileSystem:<br/>READ(10) of sectors 0, 16, 256, READ TOC.<br/>ISO 9660, HFS or UDF?
    F->>C: READ(10), sectors 16 to 19, 21, 22
    Note over F: volume descriptors,<br/>path table, root directory
```

*The mounter does to a disc what it does to every medium: it looks for partition tables first, although a disc has none.*

A real drive needs time to spin up before the first of them succeeds; the mounter allows for that with repeated TEST UNIT READY commands, up to 15 of them.

### Why the Disc Changes Its Name

The mounter remembers the layout of every medium that it has seen on a driver: start, end and file system type of each partition. A disc is a single partition from sector 0 to the last one. If a new disc has the same length as an earlier one, it gets the old unit and the old DOS device back. If not, it gets the next number:[^names]

| Action | `CD1:` | `CD2:` |
|---|---|---|
| Disc A, 450 sectors, present at boot | volume A | – |
| Disc B, also 450 sectors | volume B | – |
| Disc C, 888 sectors | No disk present | volume C |
| Disc A | volume A | No disk present |
| Disc C | No disk present | volume C |

The Exec unit moves with it. While disc C was in the drive, `OpenDevice("p5020sata.device", 1, ...)` failed and unit 2 worked. With an empty drive both failed. A program with a fixed unit number in its settings will therefore stop working after a change of discs.

Two discs with an equal number of sectors look the same to the mounter. What that means for rewritable media of the same size, we have not tried.

---

## Disc Formats and Which One Is Shown

A disc often carries several directory trees. CDFileSystem supports ISO 9660, Rock Ridge with the Amiga extensions, Joliet, HFS, HFS+, UDF, audio, Video CD and multisession, but not sets of several volumes. When there is more than one, it chooses:[^format]

| Disc contains | Shown |
|---|---|
| ISO 9660 with Rock Ridge, and Joliet | the ISO tree with Rock Ridge |
| ISO 9660 and Joliet | Joliet: `A Long Mixed-Case Name.text` |
| ISO 9660 and HFS | ISO 9660 |
| ISO 9660 and HFS, Ctrl held | HFS |

The first row has a side effect. One image had Rock Ridge attributes but no Rock Ridge *names*, and it appeared with the bare names in capitals, although Joliet had the right ones. If a disc shows `README.TXT` where another system shows `readme.txt`, this is a likely reason.

You can overrule the choice with a key held while the disc is recognized. Ctrl on a hybrid disc selects HFS instead of ISO 9660. `cdfs.readme` says so; `CDFileSystem.doc` beside it, in `Documentation/Kickstart`, states the reverse and is wrong for version 53.4. On a mixed disc, according to the documentation, Ctrl hides the data track and Shift hides the audio tracks; we have not tested these two.

CDFileSystem reports every disc as read-only. Names may have up to 107 characters.

---

## Audio Tracks Are Files

An audio disc has no file system, only tracks of samples. CDFileSystem presents each track as a file:[^audio]

```text
Unit    Size Used Free Full Errors Status    Name
ICD0: 1,722K  750    0 100%      0 Read Only AudioCD_02000002EE

Track01                      705654 ----rwed 01-Jan-78 00:00:00
Track02                     1058454 ----rwed 01-Jan-78 00:00:00
```

This disc has 4 and 6 seconds of sound. The volume name contains the number of tracks (0x02) and the length in sectors (0x000002EE = 750). It serves as an identification of the disc, and two different discs can share it.

Each file is an AIFF file of 54 bytes header plus the samples: 4 s × 75 sectors × 2352 bytes + 54 = 705,654. The header exists only in the memory of the file system:

```text
46 4f 52 4d 00 0a c4 6e 41 49 46 46 43 4f 4d 4d   FORM....AIFFCOMM
00 00 00 12 00 02 00 02 b1 10 00 10 40 0e ac 44   2 channels, 176400 frames, 16 bits, 44100 Hz
00 00 00 00 00 00 53 53 4e 44 00 0a c4 48 00 00   SSND
00 00 00 00 00 00 | 00 00 00 00 01 f5 fe 0b ...   first sample 0, second 0x01F5
```

A CD delivers samples in little-endian order, AIFF is big-endian. The disc contains `f5 01`, the file `01 f5`: CDFileSystem swaps every sample while reading. "Ripping" a track is therefore `Copy CD1:Track01 RAM:`, and any program that plays AIFF plays the disc. The path to the speaker is digital, through [AHI](ahi_audio.md).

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

What this scheme does not give you is play, pause and position in the drive itself, sub-channel data, CD-Text, and error correction for scratched discs. A player exists, `Utilities/PlayCD`; how it drives the disc was not examined.

---

## The SCSI Commands

`p5020sata.device` and `usbdisk.device` give raw SCSI access through `HD_SCSICMD`. For an ATAPI drive the SATA driver passes command blocks of 6 to 16 bytes through unchanged. CDFileSystem uses these:[^scsi]

| Command | Code | Use |
|---|---|---|
| READ TOC | 0x43 | tracks, sessions, type of each track |
| READ CD MSF | 0xB9 | audio sectors, 2352 bytes; Video CD sectors, 2324 or 2328 bytes |
| READ CD-DA | 0xD8 | fallback, vendor command of old drives |
| MODE SELECT(6), READ(10) | 0x15, 0x28 | second fallback: switch the sector size to 2352, read, switch back |

Ordinary data goes through the block commands of the driver, which translates them to READ(10). The documentation asks for a drive that follows ATAPI or SCSI-3 MMC, and warns that audio, Video CD and multisession may be slow or fail with older ones.

---

## What Became of cd.device

`cd.doc` in the SDK describes a device with `CD_PLAYLSN`, `CD_READXL`, `CD_ADDFRAMEINT` and more. Judging by its commands and text it is the ROM device of the CD32. On the X5000 `OpenDevice("cd.device", 0, ...)` returns −1. No document describes a migration path, so the right column is our proposal, based on what the devices can do:[^cddev]

| CD32 command | On OS 4 |
|---|---|
| `CD_READ` | `NSCMD_TD_READ64`, or read the file |
| `CD_TOCLSN`, `CD_TOCMSF` | READ TOC with `HD_SCSICMD` |
| `CD_PLAYLSN`, `CD_PLAYTRACK` | read `TrackNN` and play with AHI |
| `CD_QCODELSN` | READ SUB-CHANNEL with `HD_SCSICMD`, if the drive supports it |
| `CD_READXL` | no equivalent; use asynchronous reads |
| `CD_ADDCHANGEINT` | `TD_ADDCHANGEINT`, or notification about volumes from input.device |
| `CD_EJECT` | START STOP UNIT (0x1B) with `HD_SCSICMD`; not tested. Of the three disk drivers only `diskimage.device` lists `TD_EJECT`, see [Block Storage](block_storage.md) |

---

## Booting From a CD

Two programs decide, at two different times.

**The firmware** must first load the Kickstart. `amigaboot` recognizes a disc without an RDB if sector 16 contains `CD001` and the system identifier `AMIGA BOOT`. It then reads `Kickstart/Kicklayout` from ISO 9660. A Rigid Disk Block is not required.

**The mounter** comes when the kernel runs, and the same system identifier decides about the boot priority. A disc with `AMIGA BOOT` gets 10, any other −128, which means that it is never booted. The usual hard disk partition has 0, so an AmigaOS disc wins: with such a disc in the drive at power-on, the log reads `Name: CD1`, `bootPri = 10`, and `Handover to dos for "CD1"`, and the `Startup-Sequence` of the disc is read instead of that of the hard disk.[^bootcd]

The two decisions are independent, and both read the same field of the disc:

```mermaid
flowchart TD
    subgraph FW["1. Firmware: amigaboot loads the Kickstart"]
        A{"No RDB; sector 16 has CD001 and<br/>the system identifier AMIGA BOOT?"}
        A -- yes --> B["Read Kickstart/Kicklayout<br/>from ISO 9660"]
        A -- no --> C["Not a boot disc"]
    end
    subgraph MT["2. Mounter: the kernel runs"]
        D{"System identifier<br/>AMIGA BOOT?"}
        D -- yes --> E["Boot priority 10"]
        D -- no --> F["Boot priority -128:<br/>never booted"]
        E --> G["Wins over a hard disk partition with 0:<br/>the Startup-Sequence of the disc runs"]
    end
    FW ~~~ MT
```

All this concerns discs that are present at power-on. A disc inserted later becomes a DOS device without a boot node; its environment shows the priority 0, which has no effect.

The identifier is a field of 32 characters at byte 8 of sector 16. With `mkisofs` it is set by `-sysid "AMIGA BOOT"`.

The CD32 and CDTV identifiers also occur in CDFileSystem as strings. We do not know what they cause; a 68k game disc does not boot on this hardware in any case.

---

## Images Instead of Discs

`diskimage.device` offers the same SCSI interface over a file, so CDFileSystem does not notice a difference. The formats are plug-ins in `DEVS:DiskImage`: CUE, CCD, NRG, MDS, CISO, DMG, UIF and others.[^image]

```sh
MountDiskImage DRIVE ICD0: INSERT RAM:album.cue
MountDiskImage DRIVE ICD0: EJECT
```

`ICD0:` has a fixed name, because it comes from a mountlist and not from the mounter.

---

## Complete Example: Read the Table of Contents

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

Output for an audio image, for a data disc on SATA and for the hard disk:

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

---

## Best Practices

1. Open files by volume name; look for a drive by DOS type, not by the name `CD1:`.
2. Check `dg_DeviceType` for `DG_CDROM` before you send SCSI commands.
3. Take the length of an answer from the answer itself, not from `scsi_Actual`.
4. Keep command block, sense buffer and data in `MEMF_SHARED` memory; the driver uses them.
5. Take the sector size from the geometry; it is 2048 on a data disc.
6. Treat "no medium" and "cannot open" alike, and let the user try again.
7. Read audio through the `TrackNN` files unless you need sub-channel data.

---

## Pitfalls

### 1. The Untold Length

```c fragment
/* Wrong */
if (cmd.scsi_Actual < 4)
    return NOTHING_READ;
```

`usbdisk.device` 53.83 transfers the data but leaves `scsi_Actual` at 0. It fills `io_Actual` with the requested length instead, even if the drive sent less. `p5020sata.device` with an optical drive and `diskimage.device` do set `scsi_Actual`; for the few commands that the SATA driver imitates on a hard disk it stays 0 too, see [Block Storage](block_storage.md). Clear the buffer before the command, and use the length field that nearly every SCSI answer contains.[^actual]

```c fragment
/* Right, for READ TOC: the first two bytes hold the length that follows */
uint32 length = ((toc[0] << 8) | toc[1]) + 2;
if (length > TOC_SIZE)
    length = TOC_SIZE;
```

### 2. The Remembered Drive

`CD1:` and the unit number both belong to the disc, not to the drive. Open files by volume name. To find the drives, walk through the DOS list and select file systems with the DOS type 0x43443031.

### 3. The 512-Byte Sector

```c fragment
/* Wrong: 512 is not a multiple of the sector size */
io->io_Command = NSCMD_TD_READ64;
io->io_Length  = 512;
/* Right */
io->io_Length  = geo.dg_SectorSize;
```

`NSCMD_TD_READ64` with an offset or length that is not a multiple of 2048 is invalid on a disc. Ask for the geometry and use `dg_SectorSize`.

### 4. SCSI for Everybody

`HD_SCSICMD` exists on SATA disks as well, but most commands fail there. Check `dg_DeviceType` for `DG_CDROM` (5).

### 5. "No Medium" Taken for "No Drive"

An empty drive gives an error for `OpenDevice()` or for the first command, depending on driver and history. Report both cases to the user in the same way: insert a disc and try again.

---

## Compared With Other Systems

| | AmigaOS 4 | AmigaOS 3.x | Linux |
|---|---|---|---|
| Set-up | none, the drive is found | a mountlist such as `DEVS:DOSDrivers/CD0` with handler, device and unit | none for the drive; the disc is mounted with `mount` or through udisks |
| File system | Kickstart module CDFileSystem | a handler file in `L:` | kernel modules `isofs`, `udf`, `hfs` |
| Name | belongs to the disc | belongs to the drive | `/dev/sr0`, belongs to the drive |
| Audio disc | AIFF files, copy with `Copy` | – | no file system in the kernel; a ripper such as `cdparanoia` |
| Rock Ridge and Joliet on one disc | Rock Ridge | – | Rock Ridge, unless mounted with `norock` |
| Raw commands | `HD_SCSICMD` | `HD_SCSICMD` | `SG_IO` |

Two habits need care. **Nothing represents the drive permanently**, as `/dev/sr0` does. And **no `umount` is needed**: when a disc is ejected, its volume disappears without a command. The command `C:Dismount` exists, but it removes the DOS device, not the disc. What happens to a program with an open file on it was not tested for discs; for a stick see [Disks and Partitions](disks_and_partitions.md#unplugging-and-plugging-again).[^isofs]

---

## FAQ

**Why are the file names in capitals?** The disc has Rock Ridge attributes without Rock Ridge names, and they win over Joliet; see [Disc Formats](#disc-formats-and-which-one-is-shown).

**How do I play an audio CD?** Any program that plays AIFF files can play the tracks. `Utilities/PlayCD` is a player.

**Can I burn or format discs?** CDFileSystem reports every disc as read-only. For rewritable discs there is the tool `System/FormatCDRW`, which was not examined here.

---

## Limits of This Description

The logic above is in software, but a real ATAPI or USB drive may still surprise you, especially with audio. We have not written to DVD-RAM or CD-RW with FFS or SFS; the tool `System/FormatCDRW` is present. Copy-protected DVD video and Blu-ray were not examined either.

---

## References

- SDK 54.25: `devices/scsidisk.h`, `devices/trackdisk.h`; `cd.doc` (CD32), `mounter.doc`
- AmigaOS 4.1 FE documentation: `CDFileSystem.doc`, `cdfs.readme`; `Kickstart/diskboot.config`
- x5000-emu, `docs/x5000-boot-sd.md` §7.3

## See Also

- [Block Storage](block_storage.md)
- [Disks and Partitions](disks_and_partitions.md)
- [The Device Model](device_model.md)
- [AHI Audio](ahi_audio.md)
- [Handlers and File Systems](../05_dos/handlers_and_filesystems.md)
- [The DOS Boot](../02_boot/dos_boot.md)

[^ways]: Drives and names on the emulated X5000 with p5020sata.device 54.69, usbdisk.device 53.83 and diskimage.device 53.4; the driver list in `Kickstart/diskboot.config`.
[^insert]: Packet trace of the emulated ATAPI drive on the SATA port, so the times are those of the emulator. Which module sent a command is inferred from the disassembly of both. The 15 attempts were read in mounter.library 53.19.
[^names]: Disassembly of mounter.library 53.19 and a series of images in the emulated drive.
[^scsi]: Disassembly of CDFileSystem 53.4 and p5020sata.device 54.69, and the packet trace. The requirements for drives are in `cdfs.readme`.
[^format]: Supported formats and keys from `CDFileSystem.doc` and `cdfs.readme`. The choice, Ctrl on a hybrid disc and the length of names were tried with generated discs on the emulated X5000.
[^audio]: A generated disc, mounted from a CUE file with diskimage.device on the emulated X5000. The emulated ATAPI drive has no audio discs, so the commands in the diagram come from the disassembly of CDFileSystem 53.4.
[^cddev]: `cd.doc` in the SDK; the failed open on the emulated X5000. START STOP UNIT was not tested.
[^bootcd]: The rule of `amigaboot` from x5000-emu, `docs/x5000-boot-sd.md` §7.3; priorities from the disassembly of mounter.library 53.19. Tried on the emulated X5000 with an ISO image whose identifier was changed, while the Kickstart came from the card. Loading the Kickstart itself from a disc was not tested.
[^image]: Plug-ins as found in the FE Update 1 installation. The first command was used for the audio disc above, `EJECT` is taken from the argument template of the command.
[^actual]: Compared on the emulated X5000 with usbdisk.device 53.83, p5020sata.device 54.69 and diskimage.device 53.4.
[^isofs]: AmigaOS 3.x: mount files in the [AmigaDOS manual](https://wiki.amigaos.net/wiki/AmigaOS_Manual:_AmigaDOS_Additional_Amiga_Directories), an entry `CD0` as in the [readme of ODFileSystem](https://aminet.net/disk/cdrom/ODFileSystem.readme), a third-party file system, and [`HD_SCSICMD`](http://amigadev.elowar.com/read/ADCD_2.1/Devices_Manual_guide/node0078.html). Linux: [`fs/isofs/inode.c`](https://github.com/torvalds/linux/blob/master/fs/isofs/inode.c), comment in `isofs_fill_super()`, for Rock Ridge and Joliet; [mount(8)](https://man7.org/linux/man-pages/man8/mount.8.html); [udisks](https://storaged.org/doc/udisks2-api/latest/udisks.8.html); [UDF](https://docs.kernel.org/filesystems/udf.html) and [HFS](https://docs.kernel.org/filesystems/hfs.html); [device numbers](https://docs.kernel.org/admin-guide/devices.html) for `/dev/sr0`; [cdparanoia](https://xiph.org/paranoia/); [`scsi_ioctl.c`](https://github.com/torvalds/linux/blob/master/drivers/scsi/scsi_ioctl.c) for `SG_IO`. A dash means that we found no source.
