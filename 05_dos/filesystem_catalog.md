[← Home](../README.md) · [DOS](README.md)

# File System Catalog — FFS, SFS, NGFS, FAT, NTFS, CDFS, RAM and Handlers

<!-- type: reference -->

> **Applies to**: AmigaOS 4.1 FE; versions and limits from Update 1 on the AmigaOne X5000, differences of Update 2 are marked

## Overview

This catalog lists the file systems and handlers of AmigaOS 4.1 with their limits, versions and peculiarities. A *file system* organizes files and directories on a disk or in memory; a *handler* serves a device name without files behind it, such as `CON:` for a shell window. The modules lie among the Kickstart files or in `L:`. How DOS talks to them is explained in [Handlers and File Systems](handlers_and_filesystems.md), and how the system picks one for a partition in [Disks and Partitions](../09_devices/disks_and_partitions.md).

---

## Choosing a File System

| Purpose | Take | Mind |
|---|---|---|
| system or data partition | SFS\2, if you have it | not beyond 2 TiB; not on the X5000 disc |
| the same without SFS | NGFS or FFS | FFS ends every file at 2 GiB; the documentation of NGFS calls SFS more mature, see [below](#ngfs) |
| long names, long comments, hard links and big files together | NGFS | its journal does not protect everything |
| classic Amiga media, floppy images | FFS | |
| exchange with a PC | FAT32 | safe only for files below 2 GiB |
| temporary files | `RAM:` | takes memory; not for tests with positions beyond 4 GiB |

The table as a series of questions, with the two conditions that decide whether SFS is a choice at all:

```mermaid
flowchart TD
    S["A partition or a place for files"] --> T{"Temporary files, small<br/>against the free memory?"}
    T -->|"yes"| RAM["RAM:"]
    T -->|"no"| X{"Exchange with a PC?"}
    X -->|"yes"| FAT["FAT32<br/>files below 2 GiB only"]
    X -->|"no"| C{"Classic Amiga media<br/>or floppy images?"}
    C -->|"yes"| FFS["FFS"]
    C -->|"no"| N{"Long names, long comments,<br/>hard links and big files together?"}
    N -->|"yes"| NGFS["NGFS<br/>X5000 edition only"]
    N -->|"no"| H{"SFS on this system?"}
    H -->|"yes"| B{"Partition reaches<br/>beyond 2 TiB?"}
    B -->|"no"| SFS["SFS\2"]
    B -->|"yes"| ALT["NGFS or FFS<br/>FFS ends every file at 2 GiB"]
    H -->|"no"| ALT
```

The X5000 disc of AmigaOS 4.1 Final Edition offers two Amiga file systems for a hard disk partition, and both have a catch. The Fast File System (FFS) ends every file at 2 GiB. NGFileSystem (NGFS) takes much larger files, but its own documentation calls the two variants of the Smart File System (SFS) "far more mature", and SFS is not on that disc.

A wrong choice may go unnoticed for a long time, because most limits give no warning: a name that is too long is simply cut, by FFS, SFS and NGFS alike.

For a system or data partition, take **SFS\2** if you have it. It stores files above 4 GiB, its module is a Kickstart file, and the X5000 system examined here boots from it. The exception is a partition that reaches beyond 2 TiB: SFS 1.293 writes it to the wrong place.

Whether you have it depends on the edition. The discs for the Pegasos II, the Sam460 and Classic contain SmartFilesystem 1.290. Owners of an X5000 get version 1.293 with [Enhancer Software](../16_updates/enhancer_software.md), a third-party package; without it, the choice is between NGFS and FFS. NGFS in turn comes only with the X5000 edition.[^editions]

**NGFS** is the choice when you need names above 107 characters, long comments, hard links and big files together. No other file system here has all four. Before you trust it with a system partition, read what its journal does not protect, [below](#ngfs).

**FFS** is for classic Amiga media and floppy images, because it reads all `DOS\x` types. **FAT32** is for exchange with a PC: it is always present and is recognized automatically, but it is safe only for files below 2 GiB. Temporary files belong on **`RAM:`**, as long as they are small compared with the free memory.

JXFileSystem 4.34 is on the same three discs as SmartFilesystem 1.290. It was not examined.

---

## Limits, Versions and DOS Types

A *DOS type* is the 32-bit number that names a file system in the partition table. SFS\0 and SFS\2 are the two variants of the Smart File System.

| | FFS | SFS\0 | SFS\2 | NGFS | FAT32 |
|---|---|---|---|---|---|
| Name, characters | 107 (DOS\7) | 107 | 107 | 255 | 106 |
| Longer name | cut silently | cut silently | cut silently | cut silently | not found again, see [FAT](#fat) |
| Comment, characters | 79 | 79 | 79 | at least 1000; documented: block size − 20 | 78 |
| Greatest file size accepted, bytes | 0x7FFFFFFE | 0xFFFFFFFE | at least 12 GiB | at least 12 GiB; documented: 2^64−1 | 0x7FFFFFFE, more by [appending](#fat) |
| Volume size | not examined | 127 to 128 GB (documented, not tested) | no published limit found; wrong [beyond 2 TiB](#sfs) | 10 MB to 2^64−1 bytes (documented) | not examined |
| Block size, bytes (documented) | not examined | 512 to 32768 | not examined | 512 to 32768 | not examined |
| Hard links | yes | no | no | yes | no |
| Soft links | yes | yes | yes | yes | no |
| Module | FastFileSystem 53.2 (11.3.2009) | SmartFilesystem 1.293 (19.11.2015) | the same | NGFileSystem 54.34 (9.11.2016) | CrossDOSFileSystem 53.11 (27.9.2012) |
| Loaded from | Kickstart | Kickstart | Kickstart | Kickstart | `L:` |
| DOS type | 0x444F5300 to 0x444F5307 | 0x53465300 | 0x53465302 | 0x4E474600 (NGF\0) | 0x46415432 |
| Access by DOS | packets | private function port | private function port | vector port | packets |

All of them ignore case in names. Where a kind of link is missing, the call fails with `ERROR_ACTION_NOT_KNOWN` (209).[^limits]

The second row matters most to a program. A name that is too long produces no error, so two long names that differ only at the end become the same name. If you create files with generated names, compare the length with the limit yourself.

---

## The Disk File Systems One by One

### FFS

FFS is on all four discs that were compared. Its files stop at 2 GiB because it treats sizes as signed 32-bit integers. Names of 107 characters need a partition of type DOS\6 or DOS\7. Making a file large in one step, instant on SFS and NGFS, is slow here because FFS writes to the new blocks. In the emulator it took minutes for 2 GiB.

After a crash FFS validates the volume. Until that is done you probably cannot write to it (our conclusion). Its cache holds only file system structures, and changes are flushed after 1 second without activity. How the X5000 boots from it is told in [Firmware and amigaboot](../02_boot/firmware_and_amigaboot.md).[^ffs]

### SFS

The two variants are not compatible on disk. SFS\2 was made for files above the limits of 2 and 4 GB. `FileSystemAttr()` does not help to tell them apart, since it reports the type 0x53465300 for both; read the type in the environment vector instead.

Take the 2 TiB border seriously. Nothing warns you when a partition lies beyond it, and the data land in a part of the disk that may belong to another partition. [Large Disks](../09_devices/disks_and_partitions.md#large-disks) shows the case and what to do. It was seen with version 1.293; whether 1.290 has the same fault is not known.

SFS caches through [diskcache.library](../09_devices/block_storage.md). It flushes after 20 seconds of continuous activity, or after 0.5 seconds of rest.[^sfs]

### NGFS

NGFS has a journal, but it protects one cluster of 32 blocks at a time, not a whole operation. The order of writing is not the documented one either. The documentation promises user data first; the recorded order was file header and first data, directory, rest of the data, bitmap. After a power cut a file can therefore have holes, as [NGFileSystem and Its Journal](ngfs.md#the-order-of-the-clusters) shows.

Do not rely on `FlushVolume()` or `Inhibit()` before you dismount or switch off. On NGFS both return success [without writing](ngfs.md#flushvolume-does-not-flush). Wait two seconds without changes instead, because the file system writes by itself after 1.5 seconds of rest. Removable media are the exception: there it writes at once. If you pull out such a medium while files are open, NGFS closes them, without a requester and without a way back, according to its documentation.

An X5000 can boot from NGFS; the older loader slb-v2, used on machines such as the Sams, cannot. The two main caches take about 0.4 % of the memory or of the partition size each, and the `MaxTransfer` and `Mask` values of the partition are ignored. The documented minimum of 10 MB is not enforced: the code accepts volumes [from 1 MiB to 100 PiB](ngfs.md#block-size).

If you write a mount entry by hand, beware of `mounter_readme`. It gives 0x4E474653 as the type; the right one is 0x4E474600.[^ngfs]

### FAT

CrossDOSFileSystem handles FAT12, FAT16 and FAT32. It reacts to a long name worse than the others: the file was created, but could not be found again under that name.

The 2 GiB limit has a gap. `ChangeFileSize()` and `ChangeFilePosition()` fail above it with `ERROR_OBJECT_TOO_LARGE` (207), but appending with `Write()` works, and a file grew to 0x80001000 bytes that way. A program that only copies from start to end can therefore produce a file in which others cannot seek.

If a medium is pulled out while files are open, FAT asks for it with a requester, "You MUST replace volume". It reports no flush timeouts, and no boot node was seen for it on the X5000.[^fat]

### CD, NTFS and Others

CDFileSystem 53.4 (20.9.2012, DOS type 0x43443031) is loaded with the Kickstart and works with packets; Update 2 brings version 53.8, still with packets. More about discs is in [CD and Optical Drives](../09_devices/cd_and_optical.md).

NTFS is served by `L:NTFileSystem3G` 53.32 (4.10.2014, 0x4E544653), in Update 2 by version 54.5. The mounter also knows types for exFAT (0x46415458) and ext2 (0x45585402), but their modules, exFATFileSystem and Ext2FileSystem, are not installed.[^disk]

---

## The RAM Disk

`RAM:` keeps files in memory; they are gone after a reboot. It allows names of up to 255 characters. A growing file takes memory at once. A test that enlarged a file step by step beyond the memory of the machine stopped the whole system, for an unknown reason. Check `AvailMem()` before you write large files.

File positions beyond 4 GiB are wrong: the handler uses only their low 32 bits and reports success, see the [dos.library Overview](dos_overview.md#positions-beyond-4-gib).

FE Update 2 brought a further trap with ram-handler 54.24. `MakeLink("RAM:name", …, LINK_HARD)`, a hard link in the root of `RAM:`, crashes the calling program, and `RAM:` stays locked. [Examining Objects](examining_objects.md#hard-links-on-ram) has the details.

---

## Device Names and Their Modules

Many names with a colon do not belong to a disk. When one of them turns up in a crash log or misbehaves after an update, this table leads to the module and its version. The first five rows are volumes or look like them, the others are streams.

| Device | Module | Update 1 | Update 2 | What it is |
|---|---|---|---|---|
| `RAM:` | ram-handler | 53.172 | 54.24 | RAM disk; vector port, DOS type 0x52414D01 |
| `ENV:` | env-handler | 54.5 | 54.18 | vector port, 0x444F5309, names up to 107; reports itself as 502 blocks of 4096 bytes |
| `APPDIR:` | part of dos.library; from Update 2 on `L:appdir-handler` | 53.158 | 54.17 | vector port, 0x41504401, read-only |
| `TEXTCLIP:` | textclip-handler | 53.1 | 53.4 | packets; not a file system for DOS |
| `ICD0:`, `IDF0:` | CDFileSystem, FastFileSystem on `diskimage.device` | – | – | image files as volumes |
| `CON:`, `RAW:` | con-handler (Kickstart) | 53.78 | 53.82 | shell windows |
| `PIPE:` | queue-handler | 53.3 | 53.4 | data between two programs |
| `SER:`, `PAR:`, `PRT:` | Port-Handler | 52.2 | 52.2 | serial, parallel, printer |
| `AUX:` | aux-handler | 53.4 | 53.4 | shell over a serial line |
| `AUDIO:` | AHI-Handler | 6.2 | 6.2 | sound output, see [AHI Audio](../09_devices/ahi_audio.md) |
| `RANDOM:` | random-handler | 52.1 | 52.1 | random bytes |
| `URL:` | launch-handler | 53.38 | 53.39 | opens an address in the right program |
| (not mounted) | ssh2-handler | 53.10 (Enhancer Software) | 53.12 | remote access over SSH |

The modules of the streams are in `L:`, except con-handler. Each stream device has a mount entry in `DEVS:DOSDrivers` that names its module, `PIPE:` and `PAR:` too. You will look in vain for `TCP:` there. It has no file in `L:` and no mount entry, because `bsdsocket.library` adds it when it starts, see [Sockets](../10_networking/bsdsocket.md).[^devices]

---

## What Is Not Known

- **Crashes and removal**: how SFS and FAT come out of a crash, and what FFS and SFS do when a medium is pulled out, was not tested.
- **`MaxTransfer` and `Mask`** were not examined for FFS, SFS and FAT, nor was the cache of FAT.
- **NTFS**: only the version was read; reading, writing and the kind of access were not tested.
- **Large volumes**: none above 20 GiB was filled or checked.
- **Later versions**: those distributed after Update 2 are not covered.
- **Speed**: timings under emulation would say nothing about the choice of a file system, so there are none here.

---

## References

1. [Smart File System, Wikipedia](https://en.wikipedia.org/wiki/Smart_File_System)
2. [SFS with support for large files, amiga-news.de, February 2006](https://amiga-news.de/en/news/AN-2006-02-00099-EN.html)
3. AmigaOS 4.1 FE documentation: `NGFileSystem.doc`, `CrossDOSFileSystem.txt`, `mounter_readme`, `FastFileSystem/README`
4. SDK 54.25: `dos/errors.h`; `dos.doc/FileSystemAttr`

## See Also

- [Handlers and File Systems](handlers_and_filesystems.md)
- [Disks and Partitions](../09_devices/disks_and_partitions.md)
- [CD and Optical Drives](../09_devices/cd_and_optical.md)
- [Block Storage](../09_devices/block_storage.md)
- [Module Versions](../15_references/module_versions.md)

[^editions]: The files of four Final Edition discs were compared. The quotation is from the documentation of NGFS.
[^limits]: Limits of names, comments, sizes and links: found on the emulated X5000 by creating files on 12 GiB volumes until the operation failed. Sizes were set with `ChangeFileSize()`. On SFS\2 and NGFS, different data written at offset 16 and at 4 GiB + 16 could be told apart afterward. The greatest size for FFS was derived from the growth of the used blocks, because the test program did not return its result. Documented limits: SFS\0 from the Wikipedia article, NGFS from `NGFileSystem.doc`. Types and kinds of access from the emulated X5000, Update 1 (dos.library 53.158) and Update 2; versions from the version strings of the files.
[^ffs]: Reason for the 2 GiB, partition types for long names and contents of the cache from `FastFileSystem/README`; the flush timeout as `FileSystemAttr()` reports it, which gave no value for continuous activity.
[^sfs]: Purpose and incompatibility of SFS\2 from amiga-news.de (in References). The fault beyond 2 TiB was observed in the emulator. Use of the cache library from the disassembly; timeouts as `FileSystemAttr()` reports them.
[^ngfs]: Removable media, caches, ignored values and slb-v2 from `NGFileSystem.doc`; the order of writing and the 1.5 s from the recorded disk commands in the emulator; accepted volume sizes from the disassembly of 54.34. The table in mounter.library 53.19 has 0x4E474600, and a partition with this type was mounted and formatted, as the documentation of NGFS says.
[^fat]: The FAT variants from `CrossDOSFileSystem.txt`; everything else seen on the emulated X5000.
[^disk]: Versions from the version strings of the files, CDFileSystem also on the running systems; the exFAT and ext2 types from `mounter_readme`.
[^devices]: Devices, port types and DOS types read on running systems with Update 1 and Update 2; versions from the version strings of the files. The purpose of each stream is our conclusion from its name, except for `AUDIO:`. The number 53.158 for `APPDIR:` is that of dos.library.
