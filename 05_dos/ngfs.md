[← Home](../README.md) · [DOS](README.md)

# NGFileSystem From the Inside — Layout, Journal, Crashes

<!-- type: concept -->

> **Applies to**: NGFileSystem 54.34 (9.11.2016), from the X5000 disc of AmigaOS 4.1 FE; Updates 1 to 3 contain no other version

## Overview

NGFileSystem (NGFS) is a file system for hard disk partitions that comes with the AmigaOne X5000 edition of AmigaOS 4.1. It stores big files, names of up to 255 characters, long comments and hard links, and the X5000 can boot from it. Programs use it through dos.library like any other file system.

It was built with a *journal*, a small reserved area on the disk. A change is first written there and then to its real place, so that an interrupted write can be repeated at the next start. That is why a volume is there at once after a crash, without the long validation of the older Fast File System. It is tempting to conclude that the volume is also intact.

It need not be. In a test, an emulated machine was "switched off" while a file of 100,000 bytes was being written. On the next start NGFS replayed its journal without a complaint. The file was in the directory with the right size, 64 KiB of its content were missing, and its blocks were marked as **free**. The next file that was written to the volume got these blocks: its header landed on the first data block of the first file.[^method]

The reason is the unit of the journal. It protects one group of 32 blocks against a half-finished write. It does not protect an operation, and a new file changes at least three groups: its header, the directory, and the *bitmap*, the table of used and free blocks. You can live with that once you know when NGFS writes, what the order is, and which calls only claim to flush.

If you only want to use NGFS, read the next two sections. The rest shows the mechanism for programmers and for the repair of damaged volumes. The limits of NGFS beside other file systems are in the [File System Catalog](filesystem_catalog.md); how a file system is connected to DOS is told in [Handlers and File Systems](handlers_and_filesystems.md).

---

## Basic Use and Best Practices

1. **Before you switch off, reset or dismount**: stop all writing to the volume and wait two seconds. No command replaces the wait, see [FlushVolume() Does Not Flush](#flushvolume-does-not-flush).
2. **After a crash**: run `NGFCheck` before the first write to the volume, and read its text, not its return code. See [Checking: NGFCheck](#checking-ngfcheck).
3. **If a file is reported as "not allocated"**: copy it to another volume, if its content is still good.
4. **Keep important data twice**, the second copy on another volume.
5. **Put many thousand files into subdirectories**, because a directory is searched from its first entry to the last.
6. **In a program**, use a signal of your own from `AllocSignal()` for everything that may be pending during a DOS call, never `SIGF_SINGLE`.

```sh
NGFCheck DH1:            ; report only
NGFCheck DH1: List       ; show the planned repairs
NGFCheck DH1: Repair     ; carry them out
```

---

## When to Use NGFS, and When Not

| Situation | Advice |
|---|---|
| Partition with long comments, hard links, long names | NGFS has all of them |
| Machine that crashes often: kernel experiments, driver tests | keep your sources on another volume; after a crash run `NGFCheck` before the first write |
| Data that must survive a power cut | not NGFS alone: copy, wait two seconds, verify the copy; no call can confirm it |
| Directory with many thousand files | expect slow first access; distribute into subdirectories |
| Removable disk | the documentation promises immediate writes, and says that files cannot be continued after a removal |

---

## One Write, From the Call to the Disk

```mermaid
sequenceDiagram
    participant P as your process
    participant C as cluster cache
    participant T as NGFS process
    participant D as disk
    P->>C: Write(), CreateDir(), Delete()
    Note over C: groups of 32 blocks marked dirty
    P-->>P: call returns
    Note over T: 1.5 s without a change
    T->>C: collect dirty groups
    loop for each dirty group
        T->>D: journal: group + head, one command
        T->>D: the same group in its real place
    end
    T->>D: clear the journal head
```

1. **The call runs in your process.** NGFS has a [vector port](handlers_and_filesystems.md): dos.library calls its functions directly. Each function that works on the volume first takes **one semaphore of the volume, exclusively**, for reading too. Two programs that read from the same volume take turns.
2. **Only the cache changes.** The cache is organized in *clusters*, groups of 32 blocks with an aligned number. By its code, the file `ENVARC:NFS_BLOCKS_PER_CLUSTER` can change the size to 16 or 64; other values fall back to 32, and a cluster must fit into the journal of the volume. This was not tried.
3. **The write waits.** Each change sets a counter to 15, which a timer counts down. When it reaches zero, about 1.5 seconds after the last change, the NGFS process writes everything.
4. **Every new change starts the counter again.** A program that created a small file every half second for 14 seconds caused no write at all in this time. Then all 28 files went out in one batch. Before that only a full cache or more than 100 queued commands force a write.[^write]

Step 4 is the important one for crashes: on a busy system the window of unsaved changes is not 1.5 seconds but as long as the activity lasts.

Volumes on `usbdisk.device` take another way. The documentation says that writes to removable media are immediate, and the code does treat this device name specially, but it was not tested.

### What It Costs

Every cluster is written to the [journal](#the-journal) first and then to its real place, and user data go this way as well, so everything is written twice. With 1 KiB blocks:[^cost]

| Operation | Write commands | Blocks written |
|---|---|---|
| Change 1 byte in an existing file | 5 | 131 |
| Create a file of 1 byte | 7 | 196 |
| Write a new file of 10 MB (9766 blocks) | 621 | 20,151 |

With 4 KiB blocks, as on a large partition, the first line comes to 131 × 4 KiB = 524 KiB for one byte. For an SSD the batches of step 4 soften this considerably.

---

## FlushVolume() Does Not Flush

`FlushVolume()` should return when everything is on the disk. For NGFS 54.34 that is not true. The function of the file system behind it executes the queued commands, which puts their changes into the cache, and returns `TRUE`. It does not call the routine that writes the cache. The call returned after 2 ms without a single write command; the writes came 1.5 s after the last change, as always. `Inhibit()` and the packet `ACTION_FLUSH` behave in the same way.

`DismountDevice()` is worse. It frees the cache without writing it, and every call in these sequences reported success:[^flush]

| Sequence | File after mounting again |
|---|---|
| `Close()`, `FlushVolume()`, `DismountDevice()` | missing (2 of 2) |
| the same with a pause of 1 s before `DismountDevice()` | missing |
| the same with a pause of 2 s | there |

There is a second layer below. NGFS sends only read, write and status commands to the driver, never `CMD_UPDATE`, and no FLUSH CACHE command reaches the disk. A drive with a write cache of its own may change the order once more. [Block Storage](../09_devices/block_storage.md) describes the same gap for the SATA driver.

**What works**: stop writing, wait two seconds, then dismount, reset or switch off. "Stop writing" includes other programs on the same volume.

---

## Layout on the Disk

All numbers are big-endian. A block is 512 bytes to 16 KiB by default, and the documentation of NGFS allows 32 KiB when it is set by hand; every pointer is a 64-bit block number relative to the start of the partition.

<img src="assets/ngfs_volume_layout.svg" width="900" alt="NGFS volume of 204,800 blocks: signature, filler and root block at the start, a copy of the root block in the last block, and in the middle only 61 blocks with bitmap, journal and the single root directory, to which the root block points">

*A volume of 200 MiB with blocks of 1 KiB. Everything that manages it lies in the **middle**.*[^layout]

Of 204,800 blocks the bitmap took 27, from 99,843 on. The 33 blocks of the journal began at 99,870, and the root directory was block 99,903. Block 0 holds a signature and the parameters as text, block 1 is only a filler. All other blocks are for files and directories.

The root block does not describe the root directory. It holds the volume name and the geometry: number of blocks, positions of bitmap, journal and root directory. If one of its two copies is damaged, the other is used. The root directory itself exists only once.

### Block Size

The size is chosen when the volume is formatted, from a table in the handler. A larger value in Media Toolbox wins, a smaller one is ignored.[^blocksize]

| Partition up to | Block size | One group of 32 blocks |
|---|---|---|
| 10 MiB | 512 | 16 KiB |
| 1 GiB | 1024 | 32 KiB |
| 100 GiB | 2048 | 64 KiB |
| 10 TiB | 4096 | 128 KiB |
| 1 PiB | 8192 | 256 KiB |
| 100 PiB | 16384 | 512 KiB |

The last column is the smallest amount that NGFS writes. It explains [the cost](#what-it-costs) of changing one byte.

The documentation gives a minimum of 10 MB and a maximum of 2^64−1 bytes. The code accepts 1 MiB and more, and refuses more than 100 PiB with `ERROR_BAD_NUMBER`. Nobody will meet the upper limit; the lower one is useful for test volumes.

### The Common Header

Each block of metadata begins with the same fields. The own number shows a block that was written to the wrong place, and the parent pointer allows a check without a walk through the tree.[^header]

| Offset | Size | Field |
|---|---|---|
| 0x00 | 8 | own block number |
| 0x08 | 8 | parent: the directory that contains the object |
| 0x10 | 2 | type |
| 0x14 | 4 | checksum: the 32-bit sum of the whole block is 0 |
| 0x18 | 8 | next extension block, 0 = none |

(For a completely full bitmap block the sum is the flag word at 0x10 instead.) The type says what follows:

| Type | Block |
|---|---|
| 0x0001 | file header |
| 0x0002 | directory |
| 0x000B | root block |
| 0x000C | bitmap |
| 0x000D | directory extension |
| 0x000E | file extension: more extents |
| 0x000F | comment |
| 0x0100 | soft link |
| 0x0101 | hard link |

### Files

A file is a header and a list of **extents**. An extent is a start block and a length. The header has room for (block size − 0x188) / 12 of them: 52, 138 or 308 for blocks of 1, 2 and 4 KiB. That is plenty for a file written in one go. Two files that were written alternately in pieces of 2 KiB got 200 extents each; the rest went into blocks of type 0x000E, with 81 extents per block, connected by field 0x18.

The header also keeps name, size, protection bits, owner and two dates, so the directory contains nothing but block numbers. A **hard link** is a block of its own with type 0x0101 and its own name. It points back to the file with the field at 0x150; the file counts its names at 0x140 and points to the first link at 0x148. A link found in a directory costs one more read.

Comments take a block of their own as well. This explains why they can be so long, and also that a comment of one letter needs a whole block.

### Directories

A directory is an unsorted array of block numbers, 0 for a free slot. A block of 1 KiB has 81 slots, one of 4 KiB 465, and more slots are in extension blocks. There is **no hash and no sorting**: a search walks the array and compares names, which are in the headers of the objects. The first access to a big directory must therefore read the header of every object before the one that is wanted. After that the cache helps.

---

## The Journal

The journal has 33 blocks: 32 for the copy of a cluster and one *head*, the last block:

| Offset | Size | Field |
|---|---|---|
| 0x00 | 8 | own block number |
| 0x14 | 4 | checksum |
| 0x28 | 8 | target: first block of the cluster |
| 0x30 | 4 | magic 0x4072B926 |
| 0x34 | 4 | number of blocks; **0 = nothing to do** |

At the start of a volume, NGFS reads the 33 blocks. If own number, magic and checksum are right and the length is not 0, it copies the blocks to the target and clears the length. Then it reads the root directory. There is no list of transactions, and neither a log line nor a message tells you that a replay took place.[^replay]

So the journal guarantees one thing: **a cluster is never left half old and half new**, except in the case described below. It cannot guarantee more, because the head has room for one target only.

### The Order of the Clusters

The documentation says that user data are written first and metadata afterward, and that metadata are consistent after a crash; it does add that the user data themselves are not protected. The disk sees another order. These are the groups of the 100,000-byte file in the test volume of 200 MiB, in the order in which they were written:

| Step | Group | Contents |
|---|---|---|
| 1 | 99,904 | file header and the first 30 KiB of data |
| 2 | 99,872 | root directory: the file becomes visible |
| 3 | 100,000 | the last 4 KiB of data |
| 4 | 99,968 | 32 KiB of data |
| 5 | 99,936 | 32 KiB of data |
| 6 | 99,840 | bitmap: the blocks become used |

The code explains it. The flush walks the list of the cache, in which clusters are ordered by use, and nothing in this loop asks whether a cluster contains data, a directory or the bitmap. In all batches we recorded, the bitmap was the last or next to last group. From write 2 to write 5 the file is therefore visible while its blocks are still marked as free:

<img src="assets/ngfs_new_file_writes.svg" width="900" alt="Matrix of six writes and seven parts of a new file: header and first data reach the disk with write 1, the directory entry with write 2, the rest of the data with writes 3 to 5, the bitmap with write 6. After writes 2 to 5 a power cut leaves a visible file whose blocks are free; after write 3 there are 64 KiB missing">

*A cut after write 2 loses 68 KiB of the file, after write 3 64 KiB, after write 4 32 KiB, and in each case its blocks count as free.*[^order]

### What a Power Cut Leaves Behind

| Operation | Cut after | Result |
|---|---|---|
| New file | file header | nothing visible, nothing lost |
| New file | directory | file visible, **data missing, blocks marked as free** |
| Rename from one directory to another | old directory | the file is in **neither** directory; header and data still exist |
| New hard link | directory | link works, its block is marked as free |
| Delete | directory | file gone, its blocks stay marked as used: lost space, harmless |

A new file that stops at its header, and a deletion, are harmless. The rename loses the file at once, but probably no more than that, because its blocks stay marked as used.

The dangerous cases are the new file whose directory entry is already written, and the new hard link, because there the damage grows. The free blocks belong to a file. In our test the next new file could not be created at the first attempt, later attempts succeeded, and then the listing showed the header block of the new file in the place of the old one's data. The first file was destroyed minutes *after* the crash, by a system that worked normally.[^cuts]

### The Journal Overwrites Itself

There is one more hole, and it is in the arithmetic. The journal is 33 blocks long, clusters are 32 blocks long, and the root directory is the first block behind the journal. **The cluster of the root directory therefore contains the end of the journal**, unless the root directory happens to start a cluster. In the test volume the cluster went from 99,872 to 99,903, and 31 of its 32 blocks belonged to the journal. The number depends on the size of the partition: with the layout shown under [Complete Example](#complete-example) it is 3.

When the root directory is saved, its copy is written to the journal, and then the group is written in place, over the journal. If this second command is interrupted between the copy of the last blocks and the head, the head is still valid, but part of the copy is already overwritten. The replay then writes wrong blocks. In the test volume the one that counts is the last copy block, 99,901: it belongs to the root directory. The other 31 blocks of the cluster are the journal itself.

<img src="assets/ngfs_journal_overlap.svg" width="900" alt="Three rows of blocks from 99,870 to 99,903: the journal with its copy and head, the group written in place over 31 journal blocks and cut before the head, and the result, in which the replay copies an overwritten block over the root directory">

*The replay copies a block that has just been overwritten, and puts it over the root directory.*

This state was constructed by cutting the command after 60 of 64 sectors, that is, after block 99,901, and the replay did overwrite the root directory with zeros. A drive that writes a command completely or not at all does not produce the state. Whether an SSD in a real X5000 can do so is not known.[^overlap]

**The start of the journal has the same problem, and no torn command is needed.** The cluster of the bitmap, 99,840 to 99,871, covers the first two journal blocks. When it has been written in place, the head is still valid until the next command, but the first two copy blocks, those for 99,840 and 99,841, are already overwritten with old journal contents. A cut at exactly this point would make the replay write a stale journal block to block 99,840. This was calculated; the state was not mounted. The second block was empty and did no harm, and block 99,840 was free at this time; if such a block is in use, its content is lost. The bitmap is saved with every new file, but the window is only as long as the gap between two commands.

What happened after the root directory was gone is worth knowing for every NGFS problem:

1. The device was mounted without an error message to the user. The kernel log had one line: `Assert 'ValidRelAddress (gd, address)' failed at src/objutil.c:35`.
2. Workbench asked for a lock on the new volume and **crashed with a DSI** (data storage interrupt, an access to an address that is not mapped) **in `NGFileSystem`**. The code stored an error number through a NULL pointer, at offset 0x9794 of the module.
3. Every later access to this volume did not return; three programs were still waiting after some minutes.

The second step is the price of the vector port: a defect of the file system kills the *program that calls it*. The third probably follows from it, since the dead process still owns the semaphore of the volume. In a [crash log](../13_diagnostics/crash_logs.md) with `NGFileSystem` in the stack trace, the named program is probably innocent, and all other programs that use this volume will hang.

---

## Checking: NGFCheck

The start of a volume checks the root directory only. `C:NGFCheck` 54.23 checks everything: `NGFCheck DH1:` reports, `List` shows the planned repairs, `Repair` performs them. After a crash it is the only way to find blocks that are used and marked as free.

It found the damage of the test above, but did not repair all of it. It reported `File 'one' seg 99906/98 not allocated`, 98 blocks. Its fault list, however, contained the blocks from 99,935 twice and those from 99,967 not at all, and after `Repair` the last 37 of the 98 blocks were still free in the bitmap. The next `NGFCheck` said `Total of 37 blocks in 2 segments, multiply allocated in bitmap`, then `Volume 'NG0:' looks OK`, with return code 0. A new file then used the same 37 blocks as the old one.[^check]

So **read the text, not the return code**, and do not trust `Repair` for longer runs of blocks: here everything behind the second group of the list was wrong. The safe repair for a file with "not allocated" is to copy it to another volume, if its content is still good, and to delete it only after everything else of value is copied as well. Deleting frees blocks that somebody else may own by then.

---

## Complete Example

The program reads the root block and the journal head from the raw device. It writes nothing. If the head is not empty on a volume that has been quiet for some seconds, something is wrong. The interfaces come from `-lauto`.

```c
/* ngfsinfo: read the layout of an NGFS volume and the state of its journal */
#include <devices/newstyle.h>
#include <dos/dos.h>
#include <dos/dosextens.h>
#include <dos/filehandler.h>
#include <exec/io.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <stdio.h>
#include <string.h>

#define ROOT_SECTORS 64            /* enough for blocks 0 to 2 of 8 KiB, and more */

struct Partition
{
    TEXT   device[64];
    uint32 unit, flags;
    uint64 start;                  /* first byte of the partition */
};

static uint32 be32(const uint8 *b, uint32 off)   /* the CPU is big-endian too */
{
    uint32 v;
    memcpy(&v, b + off, sizeof(v));
    return v;
}

static uint64 be64(const uint8 *b, uint32 off)
{
    return ((uint64)be32(b, off) << 32) | be32(b, off + 4);
}

/* Copy what we need and release the list at once. */
static BOOL find_partition(CONST_STRPTR name, struct Partition *p)
{
    BOOL found = FALSE;
    struct DosList *list = IDOS->LockDosList(LDF_DEVICES | LDF_READ);
    struct DosList *entry = IDOS->FindDosEntry(list, name, LDF_DEVICES);

    if (entry != NULL)
    {
        struct DeviceNode *dn = (struct DeviceNode *)entry;
        if (dn->dn_Startup > 64)
        {
            struct FileSysStartupMsg *fssm = BADDR(dn->dn_Startup);
            const struct DosEnvec *env = BADDR(fssm->fssm_Environ);
            const uint8 *bstr = BADDR(fssm->fssm_Device);
            uint32 len = bstr[0];

            if (len < sizeof(p->device) && env->de_TableSize >= DE_UPPERCYL)
            {
                memcpy(p->device, bstr + 1, len);
                p->device[len] = '\0';
                p->unit  = fssm->fssm_Unit;
                p->flags = fssm->fssm_Flags;
                p->start = (uint64)env->de_LowCyl * env->de_Surfaces *
                           env->de_SectorPerTrack * (env->de_SectorSize * 4);
                found = TRUE;
            }
        }
    }
    IDOS->UnLockDosList(LDF_DEVICES | LDF_READ);
    return found;
}

static BOOL read_at(struct IOStdReq *io, uint64 pos, APTR buf, uint32 len)
{
    io->io_Command = NSCMD_TD_READ64;
    io->io_Data    = buf;
    io->io_Length  = len;
    io->io_Offset  = (uint32)pos;
    io->io_Actual  = (uint32)(pos >> 32);
    return IExec->DoIO((struct IORequest *)io) == 0;
}

static BOOL sum_is(const uint8 *block, uint32 size, uint32 want)
{
    uint32 sum = 0, i;
    for (i = 0; i < size; i += 4)
        sum += be32(block, i);
    return sum == want;
}

static void show(struct IOStdReq *io, uint64 start, uint8 *buf)
{
    const uint8 *root = NULL;
    uint32 bs, jblocks;
    uint64 jstart, head;

    if (!read_at(io, start, buf, ROOT_SECTORS * 512) || be32(buf, 0) != 0x4E474600)
    {
        printf("no NGFS signature\n");
        return;
    }
    for (bs = 512; bs <= 8192; bs *= 2)       /* the root block is block 2 */
        if (be64(buf, 2 * bs) == 2 && be32(buf, 2 * bs + 0x1C8) == bs)
        {
            root = buf + 2 * bs;
            break;
        }
    if (root == NULL)
    {
        printf("no root block found for block sizes up to 8 KiB\n");
        return;
    }
    jstart  = be64(root, 0x1B0);
    jblocks = be32(root, 0x1B8);
    head    = jstart + jblocks - 1;
    printf("block size     %lu\n", (unsigned long)bs);
    printf("blocks         %llu\n", (unsigned long long)be64(root, 0x168));
    printf("bitmap         block %llu, %lu blocks\n",
           (unsigned long long)be64(root, 0x198), (unsigned long)be32(root, 0x1A0));
    printf("journal        block %llu, %lu blocks\n",
           (unsigned long long)jstart, (unsigned long)jblocks);
    printf("root directory block %llu\n", (unsigned long long)be64(root, 0x190));

    if (!read_at(io, start + head * bs, buf, bs))
        printf("journal head   cannot be read\n");
    else if (be64(buf, 0) != head || be32(buf, 0x30) != 0x4072B926 || !sum_is(buf, bs, 0))
        printf("journal head   not valid: would be ignored\n");
    else if (be32(buf, 0x34) == 0)
        printf("journal head   valid, empty\n");
    else
        printf("journal head   valid, %lu blocks for block %llu\n",
               (unsigned long)be32(buf, 0x34), (unsigned long long)be64(buf, 0x28));
}

int main(int argc, char **argv)
{
    struct Partition part;
    TEXT name[32];
    uint32 len;
    int rc = RETURN_FAIL;

    if (argc != 2 || (len = strlen(argv[1])) == 0 || len >= sizeof(name))
    {
        printf("usage: ngfsinfo DEVICE (for example DH0:)\n");
        return RETURN_ERROR;
    }
    strcpy(name, argv[1]);
    if (name[len - 1] == ':')
        name[len - 1] = '\0';
    if (!find_partition(name, &part))
    {
        printf("%s: no such disk device\n", name);
        return RETURN_ERROR;
    }

    struct MsgPort *port = IExec->AllocSysObjectTags(ASOT_PORT, TAG_END);
    struct IOStdReq *io = IExec->AllocSysObjectTags(ASOT_IOREQUEST,
        ASOIOR_Size, sizeof(struct IOStdReq), ASOIOR_ReplyPort, port, TAG_END);
    uint8 *buf = IExec->AllocVecTags(ROOT_SECTORS * 512, AVT_Type, MEMF_SHARED, TAG_END);

    if (io != NULL && buf != NULL &&
        IExec->OpenDevice(part.device, part.unit, (struct IORequest *)io, part.flags) == 0)
    {
        show(io, part.start, buf);
        IExec->CloseDevice((struct IORequest *)io);
        rc = RETURN_OK;
    }
    else
        printf("no memory, or %s unit %lu cannot be opened\n",
               part.device, (unsigned long)part.unit);
    IExec->FreeVec(buf);
    IExec->FreeSysObject(ASOT_IOREQUEST, io);
    IExec->FreeSysObject(ASOT_PORT, port);
    return rc;
}
```

Output for a system partition of slightly more than 1 GiB, hence blocks of 2 KiB:[^example]

```text
> ngfsinfo DH0:
block size     2048
blocks         525636
bitmap         block 255744, 34 blocks
journal        block 255778, 33 blocks
root directory block 255811
journal head   valid, empty

> ngfsinfo RAM:
RAM: no such disk device
```

The program copies the values from the DosList and releases the lock before it opens the device, for the reasons given in [Inside dos.library](dos_internals.md). Two results can mislead you. "Not valid" can also mean that the root directory was just written, because its cluster covers the head for a moment; run the program again. And reading the raw device beside a mounted file system shows the state of the disk, not that of the cache.

---

## Pitfalls

### 1. The Hasty Dismount: Dismounting Directly After Writing

```c fragment
/* WRONG: excerpt. All three calls succeed, and the file is lost */
IDOS->Close(file);
IDOS->FlushVolume("DH1:");
IDOS->DismountDevice("DH1:", DMDF_REMOVEDEVICE, NULL);
```

**Why it fails**: the cache is freed, not written.

**Right**, until a newer version is known to be better:

```c fragment
/* excerpt: nothing else may write to the volume in this time */
IDOS->Close(file);
IDOS->Delay(2 * TICKS_PER_SECOND);
IDOS->DismountDevice("DH1:", DMDF_REMOVEDEVICE, NULL);
```

This was tested with `DMDF_REMOVEDEVICE`, not with `DMDF_KEEPDEVICE`.

### 2. The Lost Signal: SIGF_SINGLE Across a DOS Call

```c fragment
/* WRONG: excerpt */
StartWorker(IExec->FindTask(NULL));      /* will send SIGF_SINGLE */
size = LoadConfig("DH0:config");         /* any DOS call on NGFS */
IExec->Wait(SIGF_SINGLE);                /* may wait forever */
```

**Why it fails**: NGFS uses the caller's task for its disk I/O. It lends its reply port to this task, with `SIGF_SINGLE` as the signal, and clears the bit first. A signal that has already arrived is lost. One `Lock()` on an NGFS volume is enough; with `RAM:`, `ENV:` and SFS the bit survives.[^single]

```c fragment
/* RIGHT: excerpt. A signal bit of our own */
int8 bit = IExec->AllocSignal(-1);          /* -1: none is free */
StartWorker(IExec->FindTask(NULL), bit);
size = LoadConfig("DH0:config");
IExec->Wait(1UL << bit);
IExec->FreeSignal(bit);
```

### 3. The Clean-Looking Volume: Believing the Quick Start

**Wrong**: after a crash the volume appears at once, so work continues.

**Why it fails**: the journal repaired one cluster. Wrong bits in the bitmap do not show until blocks are given out twice.

**Right**: `NGFCheck` before the first write. For the boot volume this is only partly possible, because the startup itself may write to it.

### 4. The Killed Owner: Removing a Program That Hangs in the File System

**Wrong**: remove a process that stopped inside `Lock()` or `Write()`.

**Why it fails**: it may own the semaphore of the volume. The volume is then blocked until the next start, and changes in the cache are never written.

**Right**: save data on *other* volumes, then restart.

---

## Compared With Other File Systems

| | NGFS 54.34 | FFS of AmigaOS | ext4 of Linux[^others] |
|---|---|---|---|
| After a crash | journal of one cluster, ready at once | validation: the bitmap is calculated again | journal, replayed at the next mount |
| Unit of protection | one aligned group of 32 blocks | none | all metadata blocks of an operation in one commit |
| Bitmap wrong after a crash | possible, until `NGFCheck` finds it | repaired by the validation | prevented by the journal |
| "Write everything now" | wait two seconds | `FlushVolume()`, as documented | `fsync()`, `sync` |
| Directory | unsorted array of block numbers | hash table | linear list or hashed tree |
| File data | list of extents | list of blocks | extents |
| Where the code runs | in the process that calls | in the process of the handler | in the kernel |

If you know ext4, you expect the journal to combine all metadata blocks of an operation in one commit. The one of NGFS protects one aligned group. There is no `fsync()` either: `FlushVolume()` has the right description, but does not do it in this version.

If you know FFS, "validated" meant that the bitmap was calculated again. NGFS never does that by itself.

On FFS, the handler process is the file system. On NGFS it is not. Suspending it does not stop reading or changing files; it stops saving them.

---

## FAQ

**Is NGFS safe for a system partition?** It works there, and the X5000 boots from it. It is weaker after a crash than its journal suggests. If you have SFS\2, the [catalog](filesystem_catalog.md#choosing-a-file-system) recommends that for system partitions.

**Can I switch the journal off?** Bit 0x40 of `ENVARC:NFS_SETTINGS` switches it on, and it is part of the default. Clearing it would only remove the one protection that NGFS has.

**Why is the first listing of a big directory slow?** NGFS must read the header of every object in it, see [Directories](#directories).

**All programs that use the volume hang. What now?** Probably one of them died inside the file system and still owns its semaphore. Save data on other volumes and restart.

---

## What Is Not Known

How often a crash on real hardware leaves such states, and how the drives in a real X5000 divide a 64 KiB or 128 KiB write when the power fails: everything here was done with an emulated machine and disk. Also open are the behavior on USB media and the meaning of the bits in `ENVARC:NFS_SETTINGS`. The default is 0x4051, and bit 0x40 switches the journal on. Versions newer than 54.34 were not available.

---

## References

- `NGFileSystem.doc` in the documentation of AmigaOS 4.1 FE; `ngfcheck.help`
- x5000-emu, `tools/amiga-ngfs/FORMAT.md` §§1–10: layout, header fields, bitmap, extents
- SDK 54.25: `dos/filehandler.h` (`struct FileSystemVectors`, `struct DosEnvec`), `dos/dosextens.h`; AutoDocs `dos.doc` (`FlushVolume`, `Inhibit`, `DismountDevice`)
- Disassembly of NGFileSystem 54.34: flush loop, journal write and replay, function for `FSFlush`, table of block sizes, function at module offset 0x9694

## See Also

- [Known Defects](../13_diagnostics/known_defects.md#f6-ngfs-loses-changes-at-dismount): F6 to F8 are the defects described here
- [File System Catalog](filesystem_catalog.md)
- [Handlers and File Systems](handlers_and_filesystems.md)
- [Inside dos.library](dos_internals.md)
- [Block Storage](../09_devices/block_storage.md)
- [Disks and Partitions](../09_devices/disks_and_partitions.md)

[^method]: Done on an emulated X5000 (dos.library 53.158, `p5020sata.device`) with an empty 200 MiB partition. The emulator recorded every write command in order. Any prefix of this recording is a possible state after a power cut, and such states were mounted again. All tests in this article were made this way; no crash was provoked on a real board, and a real drive adds effects of its own. Statements about how the handler works inside come from its disassembly and hold for every machine that runs this file.
[^layout]: Root block of the test volume and the recorded write commands of its formatting. The choice between the two root blocks is read from the code.
[^blocksize]: Table and limits from the disassembly; Media Toolbox, minimum and maximum from `NGFileSystem.doc`.
[^header]: Format notes of x5000-emu (see References), made from a partition written by an X5000 and from the handler. Hard links, extension blocks, the alternately written files and the journal head were examined on the test volume; the search in directories was read in the code.
[^write]: Semaphore, cluster size, counter and the two exceptions are from the disassembly. In the emulator the first write command came 1.48 to 1.53 seconds after the last change.
[^cost]: Counted in the recording. The value for 4 KiB blocks is calculated from it.
[^replay]: Read in the code, and tried: a state was mounted that ended right after a journal write. The recording shows exactly two commands, the group in its real place and the empty head.
[^order]: Order and contents of the groups from the recording. The state after write 3 was mounted, and 64 KiB were missing; the amounts for the other two cuts are derived from the table.
[^cuts]: Each state is a prefix of the recording, with the journal applied. The new file cut after its directory entry was mounted in the running system; the others were judged with the read-only checker of x5000-emu.
[^overlap]: Block numbers of the test volume. The state for the start of the journal was calculated from the recorded formatting.
[^flush]: Disassembly for what the functions do; times and results measured with dos.library 53.158. The missing commands were looked for in the code and in the recording.
[^check]: One case was tested, with NGFCheck 54.23; the cause in the program was not examined.
[^example]: Run on the emulated X5000 with FE Update 2.
[^single]: Read in the code and tried with dos.library 54.112 and 53.158.
[^others]: FFS: [*Rom Kernel Reference Manual: DOS*, Thomas Richter](https://ftp.fau.de/aminet/docs/misc/rkrm-dos.pdf) (validation, blocks of directories and files). ext4: kernel documentation of the [journal](https://docs.kernel.org/filesystems/ext4/journal.html), of [directories](https://docs.kernel.org/filesystems/ext4/directory.html) and of [extents](https://docs.kernel.org/filesystems/ext4/ifork.html), [fsync(2)](https://man7.org/linux/man-pages/man2/fsync.2.html) and [sync(2)](https://man7.org/linux/man-pages/man2/sync.2.html).
