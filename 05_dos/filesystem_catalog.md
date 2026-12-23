[← Home](../README.md) · [DOS](README.md)

# File System Catalog — FFS, SFS, NGFS, FAT, NTFS, CDFS, RAM and Handlers

> **Type**: reference
> **Applies to**: AmigaOS 4.1 FE; versions and limits from Update 1 (dos.library 53.158) on the emulated AmigaOne X5000; differences of Update 2 are marked

## Overview

This catalog lists the file systems and handlers of one AmigaOS 4.1 FE installation for the X5000, with their versions, DOS types and limits. "Measured" values were found by creating files on generated 12 GiB volumes until the operation failed. How DOS talks to a file system is explained in [Handlers and File Systems](handlers_and_filesystems.md), and how one is chosen for a partition in [Disks and Partitions](../09_devices/disks_and_partitions.md).

## Which One for What

SmartFilesystem and NGFS do not come with every edition. Four Final Edition discs were compared. NGFS is only on that of the X5000. SmartFilesystem 1.290 and JXFileSystem 4.34, which was not examined here, are on those of the Pegasos II, the Sam460 and Classic, but not on that of the X5000; the 1.293 of this catalog is from [Enhancer Software](../16_updates/enhancer_software.md), a third-party package `[RE]`.

| Purpose | Choice | Reason |
|---|---|---|
| System and data partition | SFS\2 | files above 4 GiB, Kickstart file, used by the examined system itself |
| Names above 107 characters, long comments, hard links and big files together | NGFS | the only one with all four; its documentation calls the SFS variants "far more mature" |
| Exchange with a PC | FAT32 | present, automatic; files below 2 GiB only |
| Classic Amiga media, floppy images | FFS | reads all `DOS\x` types |
| Temporary files | RAM | see the warning below |

## Disk File Systems

| File system | Version | DOS type | Access | Location |
|---|---|---|---|---|
| FastFileSystem | 53.2 (11.3.2009) | 0x444F5300 to 0x444F5307 | packets | Kickstart |
| SmartFilesystem | 1.293 (19.11.2015, Enhancer Software); AmigaOS: 1.290 | 0x53465300 (SFS\0), 0x53465302 (SFS\2) | private function port | Kickstart |
| NGFileSystem | 54.34 (9.11.2016) | 0x4E474600 (NGF\0) | vector port | Kickstart |
| CDFileSystem | 53.4 (20.9.2012) | 0x43443031 | packets | Kickstart |
| CrossDOSFileSystem | 53.11 (27.9.2012) | 0x46415432 | packets | `L:` |
| NTFileSystem3G | 53.32 (4.10.2014) | 0x4E544653 | not measured | `L:` |
| exFATFileSystem, Ext2FileSystem | not installed | 0x46415458, 0x45585402 | – | known to the mounter only |

`[Live]`, `[RE: version strings]`; the last row from `mounter_readme`. FE Update 2 brings CDFileSystem 53.8, still with packets `[Live]`, and NTFileSystem3G 54.5 `[RE]`. For NGFS that file names 0x4E474653 as the type, which is wrong: the table in mounter.library 53.19 has 0x4E474600 `[RE]`. A partition with 0x4E474600 was mounted and formatted, as the documentation of NGFS says `[Live]`.

`FileSystemAttr()` reports the type 0x53465300 for both SFS variants, so it cannot tell them apart. The type in the environment vector can.

## Measured Limits

| | FFS (DOS\7) | SFS\0 | SFS\2 | NGFS | FAT32 |
|---|---|---|---|---|---|
| Name, characters | 107 | 107 | 107 | 255 | 106 |
| Longer name | cut silently | cut silently | cut silently | cut silently | see note 1 |
| Comment, characters | 79 | 79 | 79 | at least 1000 | 78 |
| Greatest size accepted, bytes | 0x7FFFFFFE | 0xFFFFFFFE | at least 12 GiB | at least 12 GiB | 0x7FFFFFFE, note 2 |
| Case-insensitive | yes | yes | yes | yes | yes |
| Hard links | yes | no (209) | no (209) | yes | no (209) |
| Soft links | yes | yes | yes | yes | no (209) |

`[Live, emulated]`. Sizes were set with `ChangeFileSize()`. On SFS\2 and NGFS, different data written at offset 16 and at 4 GiB + 16 could be told apart afterwards. The number in parentheses is `ERROR_ACTION_NOT_KNOWN`. For FFS the maximum was derived from the growth of the used blocks, because the test program did not return its result.

1. The file was created, but not found again under the long name.
2. `ChangeFileSize()` and `ChangeFilePosition()` fail above 2 GiB with `ERROR_OBJECT_TOO_LARGE` (207). Appending with `Write()` works: a file grew to 0x80001000 bytes. A program that only copies from start to end can therefore produce a file that others cannot seek in.

Two observations about time: `ChangeFileSize()` returned at once on SFS and NGFS, while FFS took minutes for 2 GiB, because it writes to the new blocks `[Live, emulated]`.

## Documented Limits

| File system | Limit | Source |
|---|---|---|
| SFS\0 | volume 127 to 128 GB; block size 512 to 32768 bytes | `[Web]` [1]; not tested here |
| SFS\2 | made for files above the 2 and 4 GB limits; not compatible with SFS\0 on disk | `[Web]` [2] |
| SFS\2 | volume: no published limit found. A partition above 2 TiB is **written to the wrong place** by 1.293 | `[Live]`, see [Disks and Partitions](../09_devices/disks_and_partitions.md#large-disks) |
| NGFS | volume 10 MB to 2^64−1 bytes, file 2^64−1 bytes, block size 512 to 32768 bytes, comment: block size − 20. The code of 54.34 accepts volumes from 1 MiB to 100 PiB, see [NGFS](ngfs.md#block-size) `[RE]` | `[AutoDoc: NGFileSystem.doc]` |
| CrossDOS | FAT12, FAT16, FAT32 | `[AutoDoc: CrossDOSFileSystem.txt]` |

## Behavior

| | FFS | SFS | NGFS | FAT |
|---|---|---|---|---|
| After a crash | validation; until then not writable `[Inferred]` | not tested | journal, one cluster of 32 blocks at a time. The documentation says that user data are written first; the recorded order was file header and first data, directory, rest of the data, bitmap `[Live]`. After a power cut a file can have holes: [details](ngfs.md#the-order-of-the-clusters) | not tested |
| Cache | file system structures only `[AutoDoc: FastFileSystem/README]` | [diskcache.library](../09_devices/block_storage.md) `[RE]` | two own caches, about 0.4 % of memory or partition size each `[AutoDoc]` | not examined |
| Flush timeouts, active / inactive | – / 1 s | 20 s / 0.5 s | – / 1.5 s, measured from the disk commands `[Live, emulated]` | not reported |
| `MaxTransfer`, `Mask` | not examined | not examined | ignored `[AutoDoc]` | not examined |
| Medium pulled out while files are open | not tested | not tested | files are closed, no requester, no return `[AutoDoc]` | requester "You MUST replace volume" `[Live]` |
| Boot volume on the X5000 | see [Firmware and amigaboot](../02_boot/firmware_and_amigaboot.md) | yes, the examined system `[Live]` | yes; not with the older loader slb-v2 `[AutoDoc]` | no boot node seen `[Live]` |

Flush timeouts as reported by `FileSystemAttr()` `[Live]`, except NGFS. NGFS writes to removable media at once `[AutoDoc]`. On NGFS, `FlushVolume()` and `Inhibit()` return success without writing: wait two seconds without changes before you dismount or switch off ([NGFS](ngfs.md#flushvolume-does-not-flush)).

## Special File Systems

| Device | Module | Version | Notes |
|---|---|---|---|
| `RAM:` | ram-handler | 53.172 | vector port, DOS type 0x52414D01, names up to 255 characters |
| `ENV:` | env-handler | 54.5 | vector port, 0x444F5309, names up to 107; reports itself as 502 blocks of 4096 bytes |
| `APPDIR:` | part of dos.library; from FE Update 2 on `L:appdir-handler` 54.17 | 53.158 | vector port, 0x41504401, read-only |
| `TEXTCLIP:` | textclip-handler | 53.1 | packets; not a file system for DOS |
| `ICD0:`, `IDF0:` | CDFileSystem, FastFileSystem on `diskimage.device` | – | image files as volumes |

`[Live]`, Update 1. Update 2 has ram-handler 54.24, env-handler 54.18 and textclip-handler 53.4, with the same port types `[Live]`.

**Warning about `RAM:`.** Growing a file there uses memory at once. A test that enlarged a file step by step beyond the memory of the machine stopped the whole guest `[Live]`. The cause was not examined. Check `AvailMem()` before you write large files.

**Warning about hard links in the root of `RAM:`.** With ram-handler 54.24 (FE Update 2), `MakeLink("RAM:name", …, LINK_HARD)` crashes the calling program, and `RAM:` stays locked: [Examining Objects](examining_objects.md#hard-links-on-ram).

## Stream Handlers

| Device | Module in `L:` | Version | Purpose |
|---|---|---|---|
| `CON:`, `RAW:` | con-handler (Kickstart) | 53.78 | shell windows |
| `PIPE:` | queue-handler | 53.3 | data between two programs |
| `SER:`, `PAR:`, `PRT:` | Port-Handler | 52.2 | serial, parallel, printer |
| `AUX:` | aux-handler | 53.4 | shell over a serial line |
| `AUDIO:` | AHI-Handler | 6.2 | sound output, see [AHI Audio](../09_devices/ahi_audio.md) |
| `RANDOM:` | random-handler | 52.1 | random bytes |
| `URL:` | launch-handler | 53.38 | opens an address in the right program |
| (not mounted) | ssh2-handler | 53.10 | remote access over SSH |

`[Live]` for the devices, `[RE: version strings]` for the modules, all from Update 1. Newer in Update 2: con-handler 53.82, queue-handler 53.4, launch-handler 53.39, ssh2-handler 53.12 `[RE]`. The module is named in the mount entry of each device in `DEVS:DOSDrivers`, for `PIPE:` and `PAR:` too. `TCP:` is present too. It has no file in `L:` and no mount entry: `bsdsocket.library` adds it when it starts, see [Sockets](../10_networking/bsdsocket.md). The purpose is inferred from the name, except for `AUDIO:`.

## What Is Not Known

- NTFS: only the version was read. Reading and writing were not tested.
- Volume limits: nothing above 20 GiB was filled or checked.
- Speed: timings under emulation would say nothing about the choice of a file system.
- Versions distributed after the examined installation.

## References

1. [Smart File System, Wikipedia](https://en.wikipedia.org/wiki/Smart_File_System) `[Web]`
2. [SFS with support for large files, amiga-news.de, February 2006](https://amiga-news.de/en/news/AN-2006-02-00099-EN.html) `[Web]`
3. AmigaOS 4.1 FE documentation: `NGFileSystem.doc`, `CrossDOSFileSystem.txt`, `mounter_readme`, `FastFileSystem/README`
4. SDK 54.25: `dos/errors.h`; `dos.doc/FileSystemAttr`
5. Guest runs on generated volumes of 12 GiB `[Live]`

## See Also

- [Handlers and File Systems](handlers_and_filesystems.md)
- [Disks and Partitions](../09_devices/disks_and_partitions.md)
- [CD and Optical Drives](../09_devices/cd_and_optical.md)
- [Block Storage](../09_devices/block_storage.md)
- [Module Versions](../15_references/module_versions.md)
