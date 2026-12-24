[← Home](../README.md) · [Devices](README.md)

# Disks and Partitions — RDB, MBR, GPT and the Mounter

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE with mounter.library 53.19 and the X5000 drivers p5020sata.device 54.69 and usbdisk.device 53.83. The SmartFilesystem, 1.293, is the one from [Enhancer Software](../16_updates/enhancer_software.md), not a part of AmigaOS

## Overview

A disk is one long row of numbered blocks. A **partition** is a range of these blocks with a file system of its own, and a **partition table** at the start of the disk lists the ranges. When a disk appears, at power-on or because you plug in a USB stick, something has to read that table, recognize the file system in each partition, and give it a name such as `DH0:` so that programs can use it. On AmigaOS 4 this is the work of one library, **mounter.library**. This page describes what it does with a disk, how the names come about, and where the limits are.

The mounter understands three kinds of tables, and also a medium without any:

- the **Rigid Disk Block** (RDB), the Amiga's own format, which stores a name, a file system type and a boot priority for each partition;
- the **Master Boot Record** (MBR), the old format of the PC, which you find on most USB sticks;
- the **GUID Partition Table** (GPT), its successor for large disks.

On AmigaOS 3.x only the RDB existed, and each disk driver read it by itself, from its own ROM. That meant the same code in every driver, and no help with media that come and go. In OS 4 the drivers only tell the mounter that a unit exists. It gives names, chooses file systems by content, survives unplugging, and creates the *boot nodes*, the entries from which the system may start.

**One limit can cost you data: 2 TiB.** Every layer of AmigaOS 4.1 has its own idea of how wide a block number is, and the layers do not check each other. We created a partition at 3 TiB on a disk of 5 TiB. It appeared, `Format` accepted it, and files could be written and read back. But the file system was writing at 1 TiB, and whatever had been there would have been destroyed.[^large] Keep everything below 2 TiB; [Large Disks](#large-disks) has the details.

How the boot nodes lead to a running system is told in [The DOS Boot](../02_boot/dos_boot.md); how blocks travel between disk and program, in [Block Storage](block_storage.md).

---

## Choosing a Partition Table

| Situation | Recommendation |
|---|---|
| Disk up to 2 TiB | RDB, any file system. No restriction found |
| Disk above 2 TiB, SATA, RDB | Keep every partition below 2 TiB from the start of the disk; leave the rest unused |
| Disk above 2 TiB, GPT | Do not use on SATA with this mounter version |
| Disk above 2 TiB over USB | Only the first 2 TiB |
| Data exchange with a PC | FAT32 stick, MBR or GPT |

For the disk of an AmigaOS machine the RDB is the natural choice: it is the only one of the three that stores a DOS name, a file system type and a boot priority. An MBR or GPT partition gets a [generated name](#names-and-boot-priority), and the mounter has to guess its file system. Which file system to put into a partition is discussed in the [File System Catalog](../05_dos/filesystem_catalog.md).

Media Toolbox writes an RDB. Its result can be checked with the [example program](#complete-example-list-the-partitions-of-a-disk) below.

---

## From a Unit to Mounted Volumes

```mermaid
flowchart TD
    A["Driver: AnnounceDevice(name, unit)"] --> B["Mounter Task opens the unit,<br/>reads the geometry"]
    B --> C["Look for an RDB in blocks 0 to 15"]
    C --> D["MBR signature in block 0?<br/>then GPT in block 1"]
    D -->|"no GPT"| E["MBR entries and<br/>extended partitions"]
    D -->|"GPT"| F["All non-empty entries"]
    E --> G{"any partition?"}
    F --> G
    G -->|"no"| H["Whole medium is one partition"]
    G -->|"yes"| I["Identify the file system<br/>of each partition"]
    H --> I
    I --> J{"seen before under<br/>another unit?"}
    J -->|"yes"| K["CHANGEUNIT to the old number"]
    J -->|"no"| L["Name it, mount it or<br/>add a boot node"]
```

The order of the steps decides what happens to unusual disks:[^scan]

1. **Geometry.** The mounter asks the driver with `NSCMD_DEVICEQUERY` whether it knows `NSCMD_TD_GETGEOMETRY64`. If not, it falls back to `TD_GETGEOMETRY`, and the disk ends for it at 2^32 blocks.
2. **RDB.** It reads blocks 0 to 15, one at a time, until it finds `RDSK` with a correct checksum. An MBR in block 0 does not stop this search. A disk may therefore carry both tables, and the mounter collects the partitions of both.
3. **GPT.** Only if block 0 ends with 0x55 0xAA does the mounter look for `EFI PART` in block 1. Entries must have 128 bytes. The type GUID is **not** evaluated.
4. **MBR.** Only if step 3 found no partition. Types 0x05 and 0x0F are followed as extended partitions.
5. **No table.** The whole medium is treated as one partition. That covers floppy-like USB sticks and all optical discs.
6. **Overlaps.** The list is sorted by start block and nested ranges are resolved.

One damaged block spoils an RDB. If the ID or the checksum of any `PART` block is wrong, the mounter drops **all** partitions of that RDB and goes on as if there were none. A disk that suddenly shows no partitions may have lost only one block of the list.

The scan runs when a unit is announced, and we found no function in the library to repeat it. Two tools work by hand, though we have not tried either.[^tools] Ctrl-Alt-M opens a small window of the mounter with buttons to mount and dismount; the environment variable `Mounter/CX_POPKEY` changes the key. `SYS:System/Mounter` is a separate, older program that reads an RDB and mounts its partitions, for example `Mounter DEVICE=p5020sata.device UNIT=0`. By default it unmounts a partition of the same name first.

---

## How the File System Is Chosen

An RDB names the file system with a DOS type. The other formats do not, so the mounter has to find out:

| Table | Partition type | Decision |
|---|---|---|
| RDB | – | DOS type of the partition block. All `DOS\x` types go to the FFS entry |
| MBR | 0x01, 0x04, 0x06, 0x0B, 0x0C, 0x0E | FAT, without looking |
| MBR | 0x07 | exFAT if its signature is found, else NTFS |
| MBR | other, e.g. 0x83 | probe the content |
| GPT | any | probe the content |
| none | – | probe the content; on optical drives CDFS first |

Probing means one test function per known file system, in a fixed order, each looking for its signature in the first blocks. The mounter knows these eight; the last column says whether the handler was present in an FE Update 1 installation:[^types]

| DOS type | File system | Present in the examined system |
|---|---|---|
| 0x43443031 | `SYS:Kickstart/CDFileSystem` | yes |
| 0x46415432 (FAT) | `L:CrossDOSFileSystem` | yes |
| 0x444F5307 (FFS) | `L:FastFileSystem` | as a Kickstart module |
| 0x4E544653 (NTFS) | `L:NTFileSystem3G` | yes |
| 0x53465300, 0x53465302 (SFS) | `SYS:Kickstart/SmartFileSystem` | yes |
| 0x4E474600 (NGFS) | `SYS:Kickstart/NGFileSystem` | yes |
| 0x46415458 (exFAT) | `L:exFATFileSystem` | no |
| 0x45585402 (ext2) | `L:Ext2FileSystem` | no |

(The readme file of the mounter prints 0x4E474653 for NGFS. That is only the short name `NGFS` in ASCII; the type is 0x4E474600.)

A partition whose handler is missing does not appear, and neither does an unknown one. There is no message. A stick with FAT, an empty partition of type 0x83 and a second FAT simply showed two volumes, and only a gap in the names gave the third partition away.

The decision for one partition, with its two silent exits:

```mermaid
flowchart TD
    P["Partition found"] --> T{"Which table?"}
    T -- RDB --> R["DOS type of the<br/>partition block"]
    T -- MBR --> M{"Partition type?"}
    T -- "GPT, or no table" --> PR
    M -- "0x01, 0x04, 0x06,<br/>0x0B, 0x0C, 0x0E" --> FAT["FAT, without looking"]
    M -- "0x07" --> X{"exFAT signature?"}
    X -- yes --> EX["exFAT"]
    X -- no --> NT["NTFS"]
    M -- other --> PR["Probe: one test per known<br/>file system, in a fixed order"]
    R --> H{"Handler present?"}
    FAT --> H
    EX --> H
    NT --> H
    PR -- recognized --> H
    PR -- "not recognized" --> GONE["No DOS device, no message"]
    H -- no --> GONE
    H -- yes --> OK["DOS device, or boot node"]
```

The choice can be overridden with the environment variables `USB/FD/MassStorage/<type>FILESYSTEM`, `...DOSTYPE` and `...CONTROL`. The prefix is historic and applies to all disks. The same readme promises a type `DEFAULT` that sets parameters for unsupported file systems, with the values of FAT. Do not count on it: mounter.library 53.19 does not contain that string, and gives up an unidentified partition.

---

## Names and Boot Priority

| Origin | DOS name | Boot priority | Buffers |
|---|---|---|---|
| RDB, bootable flag set | the name in the partition block | from the partition block | from the partition block |
| RDB, bootable flag not set | same | −128 | same |
| MBR | prefix, unit, letter | −128 | 200 |
| GPT | prefix, unit, letter | 0 | 0 |
| Whole medium | prefix and unit | 8 | 200 |
| Optical disc | prefix and unit | −128, or 10 for an AmigaOS boot disc | 500 |

The priorities are those of boot nodes, made before DOS starts. A medium that is mounted later, for example a second CD, shows `de_BootPri` 0 in its environment, and at that time the value has no use.[^names]

The **prefix** is a hint from the driver: `USB` for the USB driver, `DH` for a SATA disk and `CD` for a SATA optical drive. The **letter** starts with C and counts partitions, also those that are not mounted, so the stick from above gave `USB3C:` and `USB3E:`. With a single partition there is no letter: `USB1:`. The letter is not cosmetic, because CrossDOSFileSystem reads it to find its partition in an MBR. If a name exists already, the mounter tries others, up to 16 times.

Two flags of the partition block matter: bootable, as in the table, and `PBFF_NOMOUNT`, which the mounter respects.

Only file systems that are already resident can become boot nodes. The FAT partitions of a SATA disk that was present at power-on got none; they were mounted when dos.library was up. We conclude that a FAT volume cannot be `SYS:`.

`DEVS:DOSDrivers` is not involved in any of this. It serves devices that do not announce themselves, for example the image units `IDF0:` and `ICD0:`.

---

## Unplugging and Plugging Again

A DOS device cannot be removed while programs hold locks on it. So the mounter does not try. This is what happened to a USB stick with two partitions:[^unplug]

| Action | Volumes | DOS devices | Unit |
|---|---|---|---|
| Plug in | MULTIA, MULTIB appear | `USB3C:`, `USB3E:` created | 3 |
| Unplug | both disappear | both stay | 3, no medium |
| Same stick again | both appear | the old ones work again | 4 (inferred from the next row), then changed back to 3 |
| Unplug, other stick | volume SUPER appears | `USB5:` created, old ones stay | 5 |

The third row is the clever part. A driver must give each inserted medium a new unit number as long as the old unit is open. The mounter compares the partition list of the new unit with those of units without a medium: same driver, same ranges, same file system types. On a match it sends `NSCMD_TD_CHANGEUNIT`, and the driver moves the medium to the old number. Open locks become valid again.

```mermaid
sequenceDiagram
    participant D as usbdisk.device
    participant M as Mounter Task
    participant F as USB3C file system
    D->>M: DenounceDevice, unit 3
    D->>F: disk change interrupt: no medium
    Note over F: volume node removed, device node stays
    D->>M: AnnounceDevice, unit 4
    M->>D: read the partition table of unit 4
    Note over M: identical to unit 3
    M->>D: CHANGEUNIT, unit 4 becomes 3
    D->>F: disk change interrupt: medium present
    F->>F: read the volume again
```

The same rule applies to optical discs, with a visible effect: a disc of another size gets another DOS name, see [CD and Optical Drives](cd_and_optical.md#why-the-disc-changes-its-name).

The comparison uses positions and types, not a serial number. Two sticks partitioned by the same tool with the same size should therefore look identical to it.

**Do not pull a stick while it is being used.** CrossDOS answered with a requester that insists on the old volume ("You MUST replace volume SUPER in device USB5"), and every program that touched this device waited.

---

## The Rigid Disk Block on Disk

The format is that of 3.x, and its numbers are big-endian, like the CPU. Four kinds of blocks form linked lists; every pointer is a block number, and 0xFFFFFFFF ends a list. Any of blocks 0 to 15 may hold the start (`RDB_LOCATION_LIMIT` is 16).

```text
RDSK ── rdb_PartitionList ──────► PART ─► PART ─► PART ─► 0xFFFFFFFF
   ├─── rdb_FileSysHeaderList ──► FSHD ─► FSHD ─► ...
   │                               └────► LSEG ─► LSEG ─► ...   file system code
   └─── rdb_BootStrapCode ──────► BOOT ─► BOOT ─► ...           second-level boot loader (V50)
```

OS 4 added `rdb_BootStrapCode` and the block type `BOOT`, for machines whose firmware loads the second-level bootloader from the RDB. The X5000 does not need it, see [Firmware and amigaboot](../02_boot/firmware_and_amigaboot.md). The list of bad blocks is obsolete.[^rdb]

More important is what no longer works. File system code in `FSHD` and `LSEG` blocks is not loaded for announced disks: mounter.library has no code that reads these blocks. Only the older finder `diskboot` does, for the drivers in `diskboot.config`. On SATA and USB the file system must therefore be in the Kickstart or in `L:`.

A partition is described by the same environment vector that a DOS device has:

```c sdk=devices/hardblocks.h
    TEXT  pb_DriveName[32];   /* preferred DOS device name: BSTR form */
                              /* (not used if this name is in use) */
    ULONG pb_Reserved2[15];   /* filler to 32 longwords */
    ULONG pb_Environment[20]; /* environment vector for this partition */
```

Start and size are given in cylinders. The byte offset is

```text
de_LowCyl × de_Surfaces × de_SectorPerTrack × de_SectorSize × 4
```

`de_SectorSize` counts longwords, not bytes. The SDK renamed several fields against 3.x: `de_SizeBlock` is now `de_SectorSize` and `de_BlocksPerTrack` is `de_SectorPerTrack`. How the track is split into heads and sectors does not matter, as long as the product is right. The RDB of one 8 GB disk speaks of 4 heads and 16 sectors, while the partitions in the same table say 2 × 32.

---

## Complete Example: List the Partitions of a Disk

`rdbinfo` lists the partitions of a disk and marks those that a 32-bit file system would misplace.

```c
/* rdbinfo DEVICE UNIT: print the partitions of a Rigid Disk Block */
#include <proto/exec.h>
#include <proto/dos.h>
#include <devices/hardblocks.h>
#include <devices/newstyle.h>
#include <devices/trackdisk.h>
#include <dos/filehandler.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define END_OF_LIST 0xFFFFFFFFUL

static int32 ReadBlock(struct IOStdReq *io, uint32 sector, uint32 block, APTR buffer)
{
    uint64 offset = (uint64)block * sector;

    io->io_Command = NSCMD_TD_READ64;
    io->io_Data = buffer;
    io->io_Length = sector;
    io->io_Actual = (uint32)(offset >> 32);
    io->io_Offset = (uint32)offset;
    return IExec->DoIO((struct IORequest *)io);
}

/* RDB blocks: ID, size in longwords, checksum that makes the sum zero */
static BOOL IsValid(const uint32 *block, uint32 id, uint32 sector)
{
    uint32 sum = 0;

    if (block[0] != id || block[1] < 2 || block[1] > sector / 4)
        return FALSE;
    for (uint32 i = 0; i < block[1]; i++)
        sum += block[i];
    return sum == 0;
}

static void ShowPartition(const struct PartitionBlock *pb, uint32 sector)
{
    const uint32 *env = pb->pb_Environment;
    uint64 cylinder = (uint64)env[DE_SURFACES] * env[DE_SECSPERTRACK];
    uint64 first = env[DE_LOWCYL] * cylinder;
    uint64 count = ((uint64)env[DE_UPPERCYL] + 1 - env[DE_LOWCYL]) * cylinder;
    uint32 type = env[DE_TABLESIZE] >= DE_DOSTYPE ? env[DE_DOSTYPE] : 0;
    int32 pri = env[DE_TABLESIZE] >= DE_BOOTPRI ? (int32)env[DE_BOOTPRI] : 0;
    uint8 len = pb->pb_DriveName[0];           /* BCPL string: length, characters */

    printf("%.*s: blocks %llu-%llu, %llu MiB, type 0x%08lx, pri %ld%s%s%s\n",
           len < 31 ? len : 31, (const char *)&pb->pb_DriveName[1],
           (unsigned long long)first, (unsigned long long)(first + count - 1),
           (unsigned long long)(count * sector >> 20), (unsigned long)type, (long)pri,
           (pb->pb_Flags & PBFF_BOOTABLE) ? ", bootable" : "",
           (pb->pb_Flags & PBFF_NOMOUNT) ? ", not mounted" : "",
           first + count > 0x100000000ULL ? ", ABOVE BLOCK 2^32" : "");
}

int main(int argc, char **argv)
{
    CONST_STRPTR name = argc > 1 ? argv[1] : "p5020sata.device";
    uint32 unit = argc > 2 ? strtoul(argv[2], NULL, 0) : 0;
    struct DriveGeometry geo;
    uint32 *block = NULL;
    BOOL open = FALSE;
    int rc = RETURN_FAIL;

    struct MsgPort *port = IExec->AllocSysObject(ASOT_PORT, NULL);
    struct IOStdReq *io = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
        ASOIOR_Size, sizeof(*io) + 128, ASOIOR_ReplyPort, port, TAG_END);
    if (!port || !io || IExec->OpenDevice(name, unit, (struct IORequest *)io, 0) != 0) {
        printf("cannot open %s unit %lu\n", name, (unsigned long)unit);
        goto cleanup;
    }
    open = TRUE;

    memset(&geo, 0, sizeof(geo));
    io->io_Command = TD_GETGEOMETRY;
    io->io_Data = &geo;
    io->io_Length = sizeof(geo);
    if (IExec->DoIO((struct IORequest *)io) != 0 || geo.dg_SectorSize < 256)
        goto cleanup;

    block = IExec->AllocVecTags(geo.dg_SectorSize, AVT_Type, MEMF_SHARED,
                                AVT_Alignment, 64, TAG_END);
    if (block == NULL)
        goto cleanup;

    uint32 at;
    for (at = 0; at < RDB_LOCATION_LIMIT; at++)
        if (ReadBlock(io, geo.dg_SectorSize, at, block) == 0 &&
            IsValid(block, IDNAME_RIGIDDISK, geo.dg_SectorSize))
            break;
    if (at == RDB_LOCATION_LIMIT) {
        printf("no RDB in the first %d blocks\n", RDB_LOCATION_LIMIT);
        rc = RETURN_WARN;
        goto cleanup;
    }

    struct RigidDiskBlock *rdb = (struct RigidDiskBlock *)block;
    printf("RDB in block %lu, %lu cylinders, %lu heads, %lu sectors\n",
           (unsigned long)at, (unsigned long)rdb->rdb_Cylinders,
           (unsigned long)rdb->rdb_Heads, (unsigned long)rdb->rdb_Sectors);

    uint32 next = rdb->rdb_PartitionList;
    for (int guard = 0; next != END_OF_LIST && guard < 128; guard++) {
        if (ReadBlock(io, geo.dg_SectorSize, next, block) != 0 ||
            !IsValid(block, IDNAME_PARTITION, geo.dg_SectorSize)) {
            printf("bad partition block %lu\n", (unsigned long)next);
            break;
        }
        struct PartitionBlock *pb = (struct PartitionBlock *)block;
        ShowPartition(pb, geo.dg_SectorSize);
        next = pb->pb_Next;
    }
    rc = RETURN_OK;

cleanup:
    IExec->FreeVec(block);
    if (open) IExec->CloseDevice((struct IORequest *)io);
    if (io)   IExec->FreeSysObject(ASOT_IOREQUEST, io);
    if (port) IExec->FreeSysObject(ASOT_PORT, port);
    return rc;
}
```

Output for an 8 GB system disk and for the 5 TiB disk:

```text
RDB in block 0, 238400 cylinders, 4 heads, 16 sectors
ADH0: blocks 2048-4206527, 2052 MiB, type 0x53465302, pri 0, bootable
ADH1: blocks 4206528-8440063, 2067 MiB, type 0x53465302, pri 0

RDB in block 0, 81920 cylinders, 64 heads, 2048 sectors
RLOW: blocks 262144-4456447, 2048 MiB, type 0x53465302, pri 0
RHIGH: blocks 6442450944-6484393983, 20480 MiB, type 0x53465302, pri 0, ABOVE BLOCK 2^32
```

`ADH1` has the priority 0 in the table and no bootable flag; the mounter turned that into −128.

The first disk of this output as a picture, with the lists from the section before:

<img src="assets/rdb_on_disk.svg" width="980" alt="Blocks 0 to 15 of a disk with RDSK in block 0; from it three lists lead to a BOOT block, to FSHD and LSEG blocks, and to two PART blocks. Below, the disk of 15,257,600 blocks to scale: ADH0 from block 2,048 to 4,206,527, ADH1 from 4,206,528 to 8,440,063, and the rest in no partition.">

*Two things to see: the table itself needs almost no room, and nearly half of this disk belongs to no partition. A `PART` block names its partition by cylinders, not by a pointer; the dashed arrows stand for that description.*[^rdbpic]

---

## Large Disks

A block number of 32 bits and blocks of 512 bytes give 2 TiB. This is what each layer did with a 5 TiB disk, emulated and mostly empty:[^large]

| Layer | Beyond 2 TiB |
|---|---|
| `p5020sata.device` | Works. Reads block 6,442,450,944 with READ DMA EXT |
| `usbdisk.device` | Knows the full size, but a read beyond block 2^32 returns −5 |
| `TD_GETGEOMETRY` | Number of sectors stays at 4,294,967,295. The 64-bit command gives the right value |
| mounter.library, GPT entries | Found and identified with 64-bit numbers |
| mounter.library, RDB entries | Range calculated with 32 bits. The environment is passed on unchanged |
| SmartFilesystem 1.293 | **Wraps.** A partition at block 6,442,450,944 was formatted and written at block 2,147,483,648 |
| MBR | Cannot describe it: 32-bit start and size fields |

<img src="assets/large_disk_2tib_limit.svg" width="960" alt="A 5 TiB disk to scale: the partition at 3 TiB is written at 1 TiB. Bars below show that only the SATA driver and the GPT scanner reach the whole disk; five other layers end or go wrong at 2 TiB">

*The partition `RHIGH`, 20 GiB, belongs at 3 TiB and is written at 1 TiB. The two block numbers differ by exactly 2^32, that is 2 TiB.*

Another trap hits *all* GPT partitions of such a disk on SATA, even the first one. The driver describes a disk above 2^32 sectors with 8 sectors per track, a smaller one with 1. The mounter calculates the cylinders of a GPT partition for its own track size, but the DOS device got the value 8. So the first partition was looked for at 8 MiB instead of 1 MiB and appeared as "Uninitialized", with a warning of the FAT file system that the partition is larger than the disk. A click on "Format" at this point would write into the wrong place. The same image on a USB port, where the driver always reports one sector per track, was mounted correctly.

### Open Questions

Several things are still open. We do not know which of its parts makes SmartFilesystem lose the upper bits, and whether 1.290, the version of AmigaOS, does so as well. NGFileSystem documents a limit of 2^64−1 bytes and its own block handling, but neither it nor FFS was tested above 2 TiB. The GPT error may be gone with FE Update 2: its mounter.library 53.20 is practically the same as 53.19 ([Drivers and Network History](../16_updates/drivers_network_history.md)), but the SATA driver is a newer one. Optical discs work with sectors of 2048 bytes; disks that present 4096-byte sectors to the host were not tested.

---

## Best Practices

1. Use an RDB for disks that stay in the machine, and MBR with FAT32 for sticks that travel to a PC.
2. End the last partition below 2 TiB from the start of the disk.
3. Identify a volume by its volume name, never by `USB3C:` or a unit number.
4. Calculate offsets in `uint64`, and take the sector size from the environment or from the geometry.
5. Compare `de_TableSize` with the index of a field before you read it.
6. Do not unplug a stick while a program uses it.
7. After writing a new table restart, or unplug and replug the medium, before you format.

---

## Pitfalls

### 1. The 32-Bit Product

```c fragment
/* Wrong */
uint32 start = env[DE_LOWCYL] * env[DE_SURFACES] * env[DE_SECSPERTRACK] * 512;
```

The byte offset overflows at 4 GiB. Even the block number overflows at 2 TiB, as in SmartFilesystem 1.293.

```c fragment
/* Right: 64 bits, and the sector size of the environment (in longwords) */
uint64 start = (uint64)env[DE_LOWCYL] * env[DE_SURFACES] * env[DE_SECSPERTRACK]
             * env[DE_SECSIZE] * sizeof(uint32);
```

### 2. The Short Environment

```c fragment
/* Wrong: this field may not exist */
pri = env[DE_BOOTPRI];
/* Right */
pri = env[DE_TABLESIZE] >= DE_BOOTPRI ? (int32)env[DE_BOOTPRI] : 0;
```

The environment vector has a variable length. `de_TableSize` was 16 for RDB partitions and 19 for USB partitions on the same machine, and fields beyond it are somebody else's memory. A program that reads `de_BootSectors` from every environment reads garbage from some. Compare `de_TableSize` with `DE_DOSTYPE`, `DE_CONTROL` and so on before each access.

### 3. The Remembered `USB3C:`

Do not store `USB3C:` in a configuration file. The number depends on the order of plugging. Use the volume name.

### 4. The Meddling Driver

After `AnnounceDevice()` the mounter owns the unit until it is denounced. A driver that keeps using it for its own tests disturbs the scan. Finish all tests first, then announce.

### 5. The Table Swapped Underneath

If you write a new table while partitions of the old one are mounted, the DOS devices keep the old environment, and the file system continues to write to the old place. Use Media Toolbox, restart, then format. For a medium in a port that allows it, unplugging and plugging in again also starts a new scan.

---

## Compared With Other Systems

| | AmigaOS 4 | AmigaOS 3.x | Linux |
|---|---|---|---|
| Who reads the table | mounter.library, for all drivers | each disk driver by itself | the kernel's block layer |
| Formats | RDB, MBR, GPT, none | RDB | all of these and more |
| Where the file system code comes from | Kickstart modules and `L:` | also from `FSHD` and `LSEG` blocks of the disk | kernel modules, FUSE |
| Name of a partition | from the RDB, or made from prefix, unit and letter | from the RDB | `/dev/sda1`, plus UUID and label |
| Mounting | automatic | automatic for RDB disks, `Mount` for others | `/etc/fstab`, udisks |
| Taking away | `C:Dismount` removes the DOS device; `Assign` has [no `DISMOUNT` any more](../16_updates/kernel_dos_history.md) since FE Update 2 | `Assign DH0: DISMOUNT` only takes the name from the list | `umount` |

What this means for habits from the other systems:[^assign]

- **There is no native `HDToolBox`** in the examined installation. Media Toolbox writes the RDB. For tools of your own there is a partition editor gadget class, `partition.gadget`.
- **A driver does not read the RDB.** On 3.x this was the duty of each driver. A native OS 4 driver calls `AnnounceDevice()` and is done.
- **`Mount` is not needed for a recognized disk**, nor is there an `fstab`. Plugging in is enough.
- **There is no `/dev/sda1`.** A partition is not an Exec unit. The unit is the whole disk, and the offset is applied by the file system. Every program that opens the device sees all partitions.
- **The GPT type does not matter.** Linux tools may set it wrong without an effect here.

---

## FAQ

**My disk shows no partitions. Why?** One bad `PART` block makes the mounter drop [all partitions of an RDB](#from-a-unit-to-mounted-volumes). For a PC disk, the file system may be unknown, or its handler may be missing in `L:`.

**Can I boot from a USB stick or a FAT partition?** A FAT partition got no boot node on the examined system, so we conclude that it cannot be `SYS:`. Boot nodes of other media are treated in [The DOS Boot](../02_boot/dos_boot.md).

**Why does my stick have another name today?** The number is the unit, and that depends on the order of plugging.

**Can I put a file system into the RDB, as on 3.x?** It is not loaded for SATA and USB disks. The handler must be in the Kickstart or in `L:`.

---

## References

- SDK 54.25: `devices/hardblocks.h`, `dos/filehandler.h`, `libraries/mounter.h`; `mounter.doc`, `partition_gc.doc`
- AmigaOS 4.1 FE: `Documentation/mounter_readme`, `Documentation/System/Mounter.doc`, CrossDOS documentation

## See Also

- [Block Storage](block_storage.md)
- [The Device Model](device_model.md)
- [CD and Optical Drives](cd_and_optical.md)
- [File System Catalog](../05_dos/filesystem_catalog.md)
- [The DOS Boot](../02_boot/dos_boot.md)
- [Resident Modules](../02_boot/resident_modules.md)

[^large]: Emulated X5000 with sparse 5 TiB disk images, GPT and RDB, and a trace of the disk controller. Only the row about RDB entries in mounter.library was read in the disassembly. The picture is drawn from the table and the output of `rdbinfo`.
[^scan]: Disassembly of mounter.library 53.19, checked on the emulated X5000 with generated disk images: MBR with an extended partition, GPT, RDB, and no table.
[^tools]: Described in `Documentation/mounter_readme` and `Documentation/System/Mounter.doc`; the buttons are known from the strings of the library. The program `Mounter` is 52.2 of 2007 in FE Update 1 and 53.2 of 2017 in FE Update 2. The title of its documentation names other versions, 44.3 and 53.1.
[^types]: Decisions from the disassembly of mounter.library 53.19; paths, types and environment variables from `Documentation/mounter_readme`. The value for NGFS is confirmed by the table inside the library and the NGFS documentation. The stick with three partitions was tried on the emulated X5000.
[^names]: Disassembly of mounter.library 53.19. Names, the RDB and optical rows, `PBFF_NOMOUNT` and the late FAT partitions were also observed on the emulated X5000. The use of the letter is described in the CrossDOS documentation.
[^unplug]: Emulated X5000 with usbdisk.device 53.83; the comparison of partition lists from the disassembly of mounter.library 53.19. The duty to give a new number is in `mounter.doc/DenounceDevice`. The confusion of two like sticks is our conclusion.
[^rdb]: `devices/hardblocks.h` and `dos/filehandler.h`; the missing loader for `FSHD` and `LSEG` from the disassembly of mounter.library 53.19 and `diskboot` 53.11. The rule of pitfall 4 is in `mounter.doc`, the gadget class in `partition_gc.doc`.
[^assign]: AmigaOS 3.x: *Amiga ROM Kernel Reference Manual: Devices*, [how a driver uses the RDB](http://amigadev.elowar.com/read/ADCD_2.1/Devices_Manual_guide/node007A.html) and [file systems from the RDB](http://amigadev.elowar.com/read/ADCD_2.1/Devices_Manual_guide/node007B.html); mount files in the [AmigaDOS manual](https://wiki.amigaos.net/wiki/AmigaOS_Manual:_AmigaDOS_Additional_Amiga_Directories); a copy of the 3.1 command reference for [`Assign`](https://www.jaruzel.com/amiga/amiga-os-command-reference-help/assign.html): the option `DISMOUNT` frees no resources and is meant for software development. Linux: [partition formats of the block layer](https://github.com/torvalds/linux/blob/master/block/partitions/Kconfig), [FUSE](https://docs.kernel.org/filesystems/fuse/fuse.html), [sd(4)](https://man7.org/linux/man-pages/man4/sd.4.html), [mount(8)](https://man7.org/linux/man-pages/man8/mount.8.html) for UUID and label, [fstab(5)](https://man7.org/linux/man-pages/man5/fstab.5.html), [umount(8)](https://man7.org/linux/man-pages/man8/umount.8.html), [udisks](https://storaged.org/doc/udisks2-api/latest/udisks.8.html).
[^rdbpic]: Geometry and partitions from the output of the example on the emulated X5000; the number of blocks is the product of the three geometry values. Where the two `PART` blocks lie on this disk was not printed.
