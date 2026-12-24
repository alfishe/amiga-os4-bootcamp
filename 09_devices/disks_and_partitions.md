[← Home](../README.md) · [Devices](README.md)

# Disks and Partitions — RDB, MBR, GPT and the Mounter

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE; measured on the emulated AmigaOne X5000 with mounter.library 53.19, p5020sata.device 54.69, usbdisk.device 53.83, SmartFilesystem 1.293 (from [Enhancer Software](../16_updates/enhancer_software.md), not a part of AmigaOS)

## Overview

Put a 5 TiB disk into the machine and create a partition at 3 TiB in its Rigid Disk Block (RDB). The partition appears, `Format` accepts it, files can be written and read back. Everything looks right. The trace of the disk controller shows that the file system writes at 1 TiB `[Live]`. The start block has lost its 33rd bit somewhere, and whatever lies at 1 TiB is being destroyed.

This is the state of large disks on AmigaOS 4.1: every layer has its own idea of how wide a block number is, and the layers do not check each other. The driver is 64-bit clean, the partition scanner nearly so, and the tested SmartFilesystem is not. The limit that is safe with everything is 2 TiB.

On AmigaOS 3.x the question of partitions was simpler, because only one format existed and each disk driver read it by itself, from its own ROM. OS 4 moved this work into one library, **mounter.library**. It understands four layouts (RDB, the Master Boot Record (MBR) and the GUID Partition Table (GPT) of the PC, and a medium without a table), gives names, chooses file systems by content, survives unplugging, and creates the boot nodes. The drivers only tell it that a unit exists.

This article explains what the mounter does with a disk and where the limits are. How the boot nodes lead to a running system is told in [The DOS Boot](../02_boot/dos_boot.md); how blocks travel is told in [Block Storage](block_storage.md).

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

The steps in detail `[RE: mounter.library 53.19]` `[Live]`:

1. **Geometry.** The mounter asks the driver with `NSCMD_DEVICEQUERY` whether it knows `NSCMD_TD_GETGEOMETRY64`. If not, it falls back to `TD_GETGEOMETRY`, and the disk ends for it at 2^32 blocks.
2. **RDB.** It reads blocks 0 to 15, one at a time, until it finds `RDSK` with a correct checksum. An MBR in block 0 does not stop this search. A disk may therefore carry both tables, and the mounter collects the partitions of both.
3. **GPT.** Only if block 0 ends with 0x55 0xAA does the mounter look for `EFI PART` in block 1. Entries must have 128 bytes. The type GUID is **not** evaluated.
4. **MBR.** Only if step 3 found no partition. Types 0x05 and 0x0F are followed as extended partitions.
5. **No table.** The whole medium is treated as one partition. That covers floppy-like USB sticks and all optical discs.
6. **Overlaps.** The list is sorted by start block and nested ranges are resolved.

One damaged block spoils an RDB: if the ID or the checksum of any `PART` block is wrong, the mounter drops **all** partitions of that RDB and goes on as if there were none `[RE]`. A disk that suddenly shows no partitions may have lost only one block of the list.

The scan runs when a unit is announced. A function to repeat it was not found in the library `[RE]`. Two tools work by hand `[AutoDoc: mounter_readme]` `[AutoDoc: Mounter.doc]`; neither was tested here:

- Ctrl-Alt-M opens a small window of the mounter, with buttons to mount and dismount `[RE: strings]`. The environment variable `Mounter/CX_POPKEY` changes the key.
- `SYS:System/Mounter` is a separate, older program: 52.2 of 2007 in FE Update 1, 53.2 of 2017 in FE Update 2 `[RE: version strings]`. The title of its documentation names other versions, 44.3 and 53.1. It reads an RDB and mounts its partitions, for example `Mounter DEVICE=p5020sata.device UNIT=0`. By default it unmounts a partition of the same name first.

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

`[RE]`. Probing means: one test function per known file system, in a fixed order, each looking for its signature in the first blocks. The table of file systems is documented in the `mounter_readme` of the installation:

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

For NGFS the readme prints 0x4E474653. That is the short name `NGFS` in ASCII; the table inside mounter.library 53.19 holds the type 0x4E474600 next to it `[RE]`, and the documentation of NGFS gives the same type.

A recognized partition whose handler is missing does not appear, and neither does an unknown one. In the test a stick with FAT, an empty type 0x83 partition and a second FAT showed two volumes; the gap was only visible in the names `[Live]`.

The choice can be overridden with the environment variables `USB/FD/MassStorage/<type>FILESYSTEM`, `...DOSTYPE` and `...CONTROL`. The prefix is historic and applies to all disks `[AutoDoc: mounter_readme]`.

Sources conflict on one point. The same file says that the type `DEFAULT` sets parameters for unsupported file systems, with the values of FAT. In mounter.library 53.19 the string `DEFAULT` does not occur, and an unidentified partition is given up `[RE]`; the type 0x83 partition above behaved accordingly `[Live]`.

## Names, Boot Priority, Environment

| Origin | DOS name | Boot priority | Buffers |
|---|---|---|---|
| RDB, bootable flag set | the name in the partition block | from the partition block | from the partition block |
| RDB, bootable flag not set | same | −128 | same |
| MBR | prefix, unit, letter | −128 | 200 |
| GPT | prefix, unit, letter | 0 | 0 |
| Whole medium | prefix and unit | 8 | 200 |
| Optical disc | prefix and unit | −128, or 10 for an AmigaOS boot disc | 500 |

`[RE]`; names, RDB and optical rows also `[Live]`. The priorities are those of boot nodes, made before DOS starts. A medium that was mounted later showed `de_BootPri` 0 in its environment, for example a second CD `[Live]`; at that time the value has no use.

- The **prefix** is a hint from the driver: `USB` for the USB driver, `DH` for a SATA disk and `CD` for a SATA optical drive `[Live]`.
- The **letter** starts with C and counts partitions, also those that are not mounted. The stick from above gave `USB3C:` and `USB3E:`. With a single partition there is no letter: `USB1:`. The letter is not cosmetic. CrossDOSFileSystem reads it to find its partition in an MBR `[AutoDoc: CrossDOS documentation]`.
- If the name exists already, the mounter tries other names, up to 16 times `[RE]`.
- `PBFF_NOMOUNT` is respected: such a partition was not mounted `[Live]`.
- Only file systems that are already resident can become boot nodes. The FAT partitions of a SATA disk that was present at power-on got no boot node; they were mounted when dos.library was up `[Live]`. This alone rules out a FAT volume as `SYS:` `[Inferred]`.

`DEVS:DOSDrivers` is not involved in any of this. It serves devices that do not announce themselves, for example the image units `IDF0:` and `ICD0:`.

## Unplugging and Plugging Again

A DOS device cannot be removed while programs hold locks on it. So the mounter does not try. What happened to a USB stick with two partitions `[Live]`:

| Action | Volumes | DOS devices | Unit |
|---|---|---|---|
| Plug in | MULTIA, MULTIB appear | `USB3C:`, `USB3E:` created | 3 |
| Unplug | both disappear | both stay | 3, no medium |
| Same stick again | both appear | the old ones work again | 4 (inferred from the next row), then changed back to 3 |
| Unplug, other stick | volume SUPER appears | `USB5:` created, old ones stay | 5 |

The third row is the clever part. A driver must give each inserted medium a new unit number as long as the old unit is open `[AutoDoc: mounter.doc/DenounceDevice]`. The mounter compares the partition list of the new unit with those of units without a medium: same driver, same ranges, same file system types. On a match it sends `NSCMD_TD_CHANGEUNIT`, and the driver moves the medium to the old number `[RE]`. Open locks become valid again.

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

The comparison uses positions and types, not a serial number. Two sticks partitioned by the same tool with the same size look identical `[Inferred]`.

**Do not pull a stick while it is being used.** CrossDOS answered with a requester that insists on the old volume ("You MUST replace volume SUPER in device USB5"), and every program that touched this device waited `[Live]`.

## The Rigid Disk Block

The format is that of 3.x. Four kinds of blocks form linked lists; every pointer is a block number, and 0xFFFFFFFF ends a list. Any of blocks 0 to 15 may hold the start (`RDB_LOCATION_LIMIT` is 16).

```text
RDSK ── rdb_PartitionList ──────► PART ─► PART ─► PART ─► 0xFFFFFFFF
   ├─── rdb_FileSysHeaderList ──► FSHD ─► FSHD ─► ...
   │                               └────► LSEG ─► LSEG ─► ...   file system code
   └─── rdb_BootStrapCode ──────► BOOT ─► BOOT ─► ...           second-level boot loader (V50)
```

What OS 4 changed `[SDK: devices/hardblocks.h]`:

- `rdb_BootStrapCode` and the block type `BOOT` are new. Machines whose firmware loads the second-level bootloader from the RDB use it. The X5000 does not need it, see [Firmware and amigaboot](../02_boot/firmware_and_amigaboot.md).
- The list of bad blocks is obsolete.
- File system code in `FSHD` and `LSEG` blocks is not loaded for announced disks. The mounter.library 53.19 has no code that reads these blocks; only the older finder `diskboot` does, for the drivers in `diskboot.config` `[RE]`. On SATA and USB the file system must therefore be in the Kickstart or in `L:`.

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

`de_SectorSize` counts longwords, not bytes. The SDK renamed several fields against 3.x: `de_SizeBlock` is now `de_SectorSize` and `de_BlocksPerTrack` is `de_SectorPerTrack` `[SDK: dos/filehandler.h]`. For the third factor any split is legal, as long as the product is right. The RDB of the 8 GB test disk speaks of 4 heads and 16 sectors, while the partitions in the same table say 2 × 32 `[Live]`.

## Large Disks

A block number of 32 bits and blocks of 512 bytes give 2 TiB. This is what each layer did with a sparse 5 TiB disk `[Live, emulated]`:

| Layer | Beyond 2 TiB |
|---|---|
| `p5020sata.device` | Works. Reads block 6,442,450,944 with READ DMA EXT |
| `usbdisk.device` | Knows the full size, but a read beyond block 2^32 returns −5 |
| `TD_GETGEOMETRY` | Number of sectors stays at 4,294,967,295. The 64-bit command gives the right value |
| mounter.library, GPT entries | Found and identified with 64-bit numbers |
| mounter.library, RDB entries | Range calculated with 32 bits `[RE]`. The environment is passed on unchanged |
| SmartFilesystem 1.293 | **Wraps.** A partition at block 6,442,450,944 was formatted and written at block 2,147,483,648 |
| MBR | Cannot describe it: 32-bit start and size fields |

<img src="assets/large_disk_2tib_limit.svg" width="960" alt="A 5 TiB disk to scale: the partition at 3 TiB is written at 1 TiB. Bars below show that only the SATA driver and the GPT scanner reach the whole disk; five other layers end or go wrong at 2 TiB">

*Drawn from the table and the output of `rdbinfo` [below](#a-complete-example) `[Live, emulated]`; the RDB row `[RE]`. The partition is `RHIGH`, 20 GiB.*

The two block numbers differ by exactly 2^32, that is 2 TiB.

And one trap hits *all* GPT partitions of such a disk on SATA: the driver describes a disk above 2^32 sectors with 8 sectors per track, a smaller one with 1. The mounter calculates the cylinders of a GPT partition for its own track size, but the DOS device got the value 8. The first partition was looked for at 8 MiB instead of 1 MiB and appeared as "Uninitialized", with a warning of the FAT file system that the partition is larger than the disk. The same image on a USB port, where the driver always reports one sector per track, was mounted correctly `[Live]`.

A click on "Format" at this point would write into the wrong place.

### What to do

| Situation | Recommendation |
|---|---|
| Disk up to 2 TiB | RDB, any file system. No restriction found |
| Disk above 2 TiB, SATA, RDB | Keep every partition below 2 TiB from the start of the disk; leave the rest unused |
| Disk above 2 TiB, GPT | Do not use on SATA with this mounter version |
| Disk above 2 TiB over USB | Only the first 2 TiB |
| Data exchange with a PC | FAT32 stick, MBR or GPT |

Sector size matters too: optical discs work with 2048 bytes. Disks that present 4096-byte sectors to the host were not tested here.

NGFileSystem documents a limit of 2^64−1 bytes and its own block handling. Whether a partition above 2 TiB works with it was not tested.

## A Complete Example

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

Output for the 8 GB system disk and for the 5 TiB test disk `[Live]`:

```text
RDB in block 0, 238400 cylinders, 4 heads, 16 sectors
ADH0: blocks 2048-4206527, 2052 MiB, type 0x53465302, pri 0, bootable
ADH1: blocks 4206528-8440063, 2067 MiB, type 0x53465302, pri 0

RDB in block 0, 81920 cylinders, 64 heads, 2048 sectors
RLOW: blocks 262144-4456447, 2048 MiB, type 0x53465302, pri 0
RHIGH: blocks 6442450944-6484393983, 20480 MiB, type 0x53465302, pri 0, ABOVE BLOCK 2^32
```

`ADH1` has the priority 0 in the table and no bootable flag; the mounter turned that into −128.

## Pitfalls

### 1. Multiplying in 32 bits

```c fragment
/* WRONG: excerpt */
uint32 start = env[DE_LOWCYL] * env[DE_SURFACES] * env[DE_SECSPERTRACK] * 512;
```

**Why it fails**: the byte offset overflows at 4 GiB. Even the block number overflows at 2 TiB, as in SmartFilesystem 1.293.

**Right**: cast the first operand to `uint64`, and take the sector size from the environment.

### 2. Reading fields behind `de_TableSize`

**Wrong**: read `de_BootSectors` from every environment.

**Why it fails**: the vector has a variable length. `de_TableSize` was 16 for RDB partitions and 19 for USB partitions on the same machine `[Live]`. Fields beyond it are somebody else's memory.

**Right**: compare `de_TableSize` with `DE_DOSTYPE`, `DE_CONTROL` and so on before each access.

### 3. Taking the DOS name as identity

**Wrong**: store `USB3C:` in a configuration file.

**Why**: the number depends on the order of plugging.

**Right**: use the volume name.

### 4. Opening an announced unit exclusively

**Why it fails**: after `AnnounceDevice()` the mounter owns the unit until it is denounced `[AutoDoc: mounter.doc]`. A driver that keeps using it for its own tests disturbs the scan.

**Right**: finish all tests first, then announce.

### 5. Writing a new table under mounted partitions

**Why it fails**: the DOS devices keep the old environment. The file system continues to write to the old place.

**Right**: use Media Toolbox, restart, then format. For a medium in a port that allows it, unplugging and plugging in again also starts a new scan.

## What 3.x and Linux Programmers Get Wrong

- **There is no native `HDToolBox`** in the examined installation. Media Toolbox writes the RDB. For tools of your own there is a partition editor gadget class, `partition.gadget` `[AutoDoc: partition_gc.doc]`.
- **The driver does not read the RDB.** On 3.x this was the duty of each controller's ROM. A native OS 4 driver calls `AnnounceDevice()` and is done.
- **`Mount` is not needed for a recognized disk.** Nor is there an `fstab`. Plugging in is enough. To take a DOS device away there is `C:Dismount`.
- **There is no `/dev/sda1`.** A partition is not an Exec unit. The unit is the whole disk, and the offset is applied by the file system. Every program that opens the device sees all partitions.
- **The GPT type does not matter.** Linux tools may set it wrong without an effect here.

## What Is Not Known

- Which of its parts makes SmartFilesystem lose the upper bits, and whether the version of AmigaOS, 1.290, does so as well.
- Whether NGFS and FFS work above 2 TiB.
- Whether 4096-byte sector disks work.
- Whether the GPT mapping error still exists with FE Update 2. The code of mounter.library 53.20 is practically that of 53.19 `[RE]` ([Drivers and Network History](../16_updates/drivers_network_history.md)), but the error also depends on the SATA driver, which is a newer one there.

## References

- SDK 54.25: `devices/hardblocks.h`, `dos/filehandler.h`, `libraries/mounter.h`; `mounter.doc`, `partition_gc.doc`
- AmigaOS 4.1 FE: `Documentation/mounter_readme`, `Documentation/System/Mounter.doc`, CrossDOS documentation
- Disassembly of `mounter.library` 53.19 and `diskboot` 53.11 `[RE]`
- Guest runs with generated disk images: MBR with extended partition, GPT, RDB, without table, sparse 5 TiB disks with GPT and RDB; controller trace `[Live]`

## See Also

- [Block Storage](block_storage.md)
- [The Device Model](device_model.md)
- [CD and Optical Drives](cd_and_optical.md)
- [The DOS Boot](../02_boot/dos_boot.md)
- [Resident Modules](../02_boot/resident_modules.md)
