[← Home](../README.md) · [DOS](README.md)

# NGFileSystem From the Inside — Layout, Journal, Crashes

> **Type**: concept
> **Applies to**: NGFileSystem 54.34 (9.11.2016, "Interim X-5000 version"), DOS type 0x4E474600; the file comes from the X5000 disc; no archive of FE Update 1, 2 or 3 contains another one

## Overview

NGFileSystem (NGFS) is a file system of the AmigaOne X5000, and it has a journal. After a crash there is no validation and no waiting: the volume is there at once. It is tempting to conclude that it is also intact.

It need not be. In a test, a file of 100,000 bytes was written, and the machine was "switched off" in the middle of the disk writes. On the next start NGFS replayed its journal without a complaint. The file was in the directory with the right size, 64 KiB of its content were missing, and its blocks were marked as **free**. The next file that was written to the volume got these blocks: its header landed on the first data block of the first file `[Live]`.

The reason is the unit of the journal. It protects one group of 32 blocks against a half-finished write. It does not protect an operation, and a new file changed at least three groups in the tests: header, directory and bitmap. This article shows the layout on the disk, the way of a write, what the journal does and does not do, and how to work with the consequences.

What was examined and how:

- **On disk**: the format notes of x5000-emu, made from an NGFS partition written by an X5000 and from the handler. New parts here: hard links, extension blocks, the journal head.
- **In the code**: the disassembly of the handler `[RE]`. These statements hold for every machine that runs this file.
- **In operation**: an emulated X5000 (dos 53.158, `p5020sata.device`) with an empty 200 MiB partition. The emulator recorded every write command in order. Any prefix of this recording is a possible state after a power cut, and such states were mounted again.

No crash was provoked on a real board. A real drive adds effects of its own; they are named where they matter.

Limits and features beside other file systems are in the [File System Catalog](filesystem_catalog.md).

## Layout on the Disk

All numbers are big-endian. A block is 512 bytes to 16 KiB by default, and the documentation of NGFS allows 32 KiB when it is set by hand; every pointer is a 64-bit block number relative to the start of the partition.

The picture shows the volume from the test, 200 MiB with blocks of 1 KiB:

<img src="assets/ngfs_volume_layout.svg" width="900" alt="NGFS volume of 204,800 blocks: signature, filler and root block at the start, a copy of the root block in the last block, and in the middle only 61 blocks with bitmap, journal and the single root directory, to which the root block points">

*Source: root block of the test volume and recorded write commands of its formatting `[Live]`, NGFileSystem 54.34 on the emulated X5000.*

Bitmap, journal and root directory are in the **middle** of the volume. Of 204,800 blocks the bitmap took 27, from 99,843 on. The 33 blocks of the journal began at 99,870, and the root directory was block 99,903. Block 0 holds a signature and the parameters as text, block 1 is only a filler. All other blocks are for files and directories.

The root block does not describe the root directory. It holds the volume name and the geometry: number of blocks, positions of bitmap, journal and root directory. If one of the two copies is damaged, the other is used `[RE]`. The root directory itself exists only once.

### Block Size

The size is chosen when the volume is formatted, from a table in the handler `[RE]`. A larger value in Media Toolbox wins, a smaller one is ignored `[AutoDoc: NGFileSystem.doc]`.

| Partition up to | Block size | One group of 32 blocks |
|---|---|---|
| 10 MiB | 512 | 16 KiB |
| 1 GiB | 1024 | 32 KiB |
| 100 GiB | 2048 | 64 KiB |
| 10 TiB | 4096 | 128 KiB |
| 1 PiB | 8192 | 256 KiB |
| 100 PiB | 16384 | 512 KiB |

The documentation gives a minimum of 10 MB and a maximum of 2^64−1 bytes. The code accepts 1 MiB and more, and refuses more than 100 PiB with `ERROR_BAD_NUMBER` `[RE]`. Nobody will meet the upper limit; the lower one is useful for test volumes.

### The Common Header

Each block of metadata begins with the same fields:

| Offset | Size | Field |
|---|---|---|
| 0x00 | 8 | own block number |
| 0x08 | 8 | parent: the directory that contains the object |
| 0x10 | 2 | type |
| 0x14 | 4 | checksum: the 32-bit sum of the whole block is 0 |
| 0x18 | 8 | next extension block, 0 = none |

(For a completely full bitmap block the sum is the flag word at 0x10 instead.) The own number shows a block that was written to the wrong place, the parent pointer allows a check without a walk through the tree.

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

A file is a header and a list of **extents**. An extent is a start block and a length. The header has room for (block size − 0x188) / 12 of them: 52, 138 or 308 for blocks of 1, 2 and 4 KiB. Two files that were written alternately in pieces of 2 KiB got 200 extents each. The rest was in blocks of type 0x000E, with 81 extents per block, and field 0x18 connects them `[Live]`.

The header also keeps name, size, protection bits, owner and two dates. So the directory contains nothing but block numbers.

**Hard links** `[Live]`: a link is a block of its own with type 0x0101 and its own name. It points back to the file with the field at 0x150. The file counts its names at 0x140 and points to the first link at 0x148. A link found in a directory costs one more read.

**Comments** take a block of their own. This explains why they can be so long, and also that a comment of one letter needs a whole block.

### Directories

A directory is an unsorted array of block numbers, 0 for a free slot. A block of 1 KiB has 81 slots, one of 4 KiB 465. More slots are in extension blocks. There is **no hash and no sorting**: a search walks the array and compares names, which are in the headers of the objects `[RE]`. The first access to a big directory must therefore read the header of every object before the one that is wanted. After that the cache helps.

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

1. **The call runs in your process.** NGFS has a [vector port](handlers_and_filesystems.md): dos.library calls its functions directly. Each function that works on the volume first takes **one semaphore of the volume, exclusively**, for reading too `[RE]`. Two programs that read from the same volume take turns.
2. **Only the cache changes.** The cache is organized in *clusters*, groups of 32 blocks with an aligned number. The file `ENVARC:NFS_BLOCKS_PER_CLUSTER` can change the size to 16 or 64; other values fall back to 32, and a cluster must fit into the journal of the volume `[RE]`. This was not tried.
3. **The write waits.** Each change sets a counter to 15, which a timer counts down. When it reaches zero, the NGFS process writes everything `[RE]`. In the tests the first write command came 1.48 to 1.53 seconds after the last change `[Live, emulated]`.
4. **Every new change starts the counter again.** A program that created a small file every half second for 14 seconds caused no write at all in this time. Then all 28 files went out in one batch `[Live]`. Before that only a full cache or more than 100 queued commands force a write `[RE]`.

Step 4 is the important one for crashes: on a busy system the window of unsaved changes is not 1.5 seconds but as long as the activity lasts.

Volumes on `usbdisk.device` take another way. The documentation says that writes to removable media are immediate; the code treats this device name specially `[RE]`. It was not tested.

### What It Costs

The journal contains whole clusters, and user data go through it as well. Measured with 1 KiB blocks `[Live]`:

| Operation | Write commands | Blocks written |
|---|---|---|
| Change 1 byte in an existing file | 5 | 131 |
| Create a file of 1 byte | 7 | 196 |
| Write a new file of 10 MB (9766 blocks) | 621 | 20,151 |

Everything is written twice. With 4 KiB blocks, as on a large partition, the first line means 131 × 4 KiB = 524 KiB for one byte `[Inferred]`. For an SSD the batches of step 4 soften this considerably.

## The Journal

The journal has 33 blocks: 32 for the copy of a cluster and one *head*. The head is the last block:

| Offset | Size | Field |
|---|---|---|
| 0x00 | 8 | own block number |
| 0x14 | 4 | checksum |
| 0x28 | 8 | target: first block of the cluster |
| 0x30 | 4 | magic 0x4072B926 |
| 0x34 | 4 | number of blocks; **0 = nothing to do** |

At the start of a volume, NGFS reads the 33 blocks. If own number, magic and checksum are right and the length is not 0, it copies the blocks to the target and clears the length `[RE]`. Then it reads the root directory. That is all. No log line, no message, no list of transactions.

This worked in the test: a state was mounted that ended right after a journal write. The recording shows exactly two commands, the group in its real place and the empty head `[Live]`.

So the journal guarantees one thing: **a cluster is never left half old and half new**, except in the case described below. It cannot guarantee more, because the head has room for one target only.

### The Order of the Clusters

The documentation says that user data are written first and metadata afterward, and that metadata are consistent after a crash. The recording shows something else. These are the groups of the 100,000-byte file, in the order of the disk commands `[Live]`:

| Step | Group | Contents |
|---|---|---|
| 1 | 99,904 | file header and the first 30 KiB of data |
| 2 | 99,872 | root directory: the file becomes visible |
| 3 | 100,000 | the last 4 KiB of data |
| 4 | 99,968 | 32 KiB of data |
| 5 | 99,936 | 32 KiB of data |
| 6 | 99,840 | bitmap: the blocks become used |

The code explains it. The flush walks the list of the cache, in which clusters are ordered by use `[RE]`. Nothing in this loop asks whether a cluster contains data, a directory or the bitmap. In all batches of the tests the bitmap was the last or next to last group.

From write 2 to write 5 the file is visible while its blocks are still marked as free:

<img src="assets/ngfs_new_file_writes.svg" width="900" alt="Matrix of six writes and seven parts of a new file: header and first data reach the disk with write 1, the directory entry with write 2, the rest of the data with writes 3 to 5, the bitmap with write 6. After writes 2 to 5 a power cut leaves a visible file whose blocks are free; after write 3 there are 64 KiB missing">

*Source: order and contents of the groups from the recording `[Live]`, NGFileSystem 54.34 on the emulated X5000. The missing amounts, 68, 64 and 32 KiB after writes 2, 3 and 4, are derived from the table `[Inferred]`. In the state that was mounted, a cut after write 3, 64 KiB were missing `[Live]`.*

### What a Power Cut Leaves Behind

Each state is a prefix of the recording, with the journal applied:

| Operation | Cut after | Result |
|---|---|---|
| New file | file header | nothing visible, nothing lost |
| New file | directory | file visible, **data missing, blocks marked as free** |
| Rename from one directory to another | old directory | the file is in **neither** directory; header and data still exist |
| New hard link | directory | link works, its block is marked as free |
| Delete | directory | file gone, its blocks stay marked as used: lost space, harmless |

`[Live]` for the recording and for the second line, which was mounted in the guest; the others were judged with the read-only checker of x5000-emu.

Lines 1 and 5 are harmless. Line 3 loses the file at once, but no more than that, because its blocks stay marked as used `[Inferred]`. Lines 2 and 4 are the dangerous ones, because the damage grows. The free blocks belong to a file. In the test the next new file could not be created at the first attempt, later attempts succeeded, and then the listing showed the header block of the new file in the place of the old one's data `[Live]`. The first file was destroyed minutes *after* the crash, by a system that worked normally. Nobody would connect the two events.

### The Journal Overwrites Itself

There is one more hole, and it is in the arithmetic. The journal is 33 blocks long, clusters are 32 blocks long, and the root directory is the first block behind the journal. **The cluster of the root directory therefore contains the end of the journal**, unless the root directory happens to start a cluster. In the test volume the cluster went from 99,872 to 99,903, and 31 of its 32 blocks belonged to the journal. The number depends on the size of the partition: with the layout shown under [Complete Example](#complete-example) it is 3.

When the root directory is saved, its copy is written to the journal, and then the group is written in place, over the journal. If this second command is interrupted between the copy of the last blocks and the head, the head is still valid, but part of the copy is already overwritten. The replay then writes wrong blocks. In the test volume the one that counts is the last copy block, 99,901: it belongs to the root directory. The other 31 blocks of the cluster are the journal itself.

<img src="assets/ngfs_journal_overlap.svg" width="900" alt="Three rows of blocks from 99,870 to 99,903: the journal with its copy and head, the group written in place over 31 journal blocks and cut before the head, and the result, in which the replay copies an overwritten block over the root directory">

*Source: block numbers of the test volume `[Live]`, NGFileSystem 54.34 on the emulated X5000. The cut is a constructed state.*

This state was constructed by cutting the command after 60 of 64 sectors, that is, after block 99,901. The replay overwrote the root directory with zeros `[Live]`. A drive that writes a command completely or not at all does not produce the state. Whether an SSD in a real X5000 can do so is not known.

**The start of the journal has the same problem, and no torn command is needed.** The cluster of the bitmap, 99,840 to 99,871, covers the first two journal blocks. When it has been written in place, the head is still valid until the next command, but the first two copy blocks, those for 99,840 and 99,841, are already overwritten with old journal contents. The replay was calculated from the recorded formatting for a cut at exactly this point: it would write a stale journal block to block 99,840 `[Inferred]`. The second block was empty and did no harm. Block 99,840 was free at this time. If such a block is in use, its content is lost. The bitmap is saved with every new file, but the window is only as long as the gap between two commands. This state was not mounted.

What happened next is worth knowing for every NGFS problem:

1. The device was mounted without an error message to the user. The kernel log had one line: `Assert 'ValidRelAddress (gd, address)' failed at src/objutil.c:35`.
2. Workbench asked for a lock on the new volume and **crashed with a DSI** (data storage interrupt, an access to an address that is not mapped) **in `NGFileSystem`**. The code stored an error number through a NULL pointer, at offset 0x9794 of the module.
3. Every later access to this volume did not return; three programs were still waiting when the emulator was stopped after some minutes.

Step 2 is the price of the vector port: a defect of the file system kills the *program that calls it*. Step 3 follows, since the dead process still owns the semaphore of the volume `[Inferred]`. In a [crash log](../13_diagnostics/crash_logs.md) with `NGFileSystem` in the stack trace, the named program is probably innocent, and all other programs that use this volume will hang.

## FlushVolume() Does Not Flush

`FlushVolume()` should return when everything is on the disk. For NGFS 54.34 that is not true.

The function of the file system behind it executes the queued commands, which puts their changes into the cache, and returns `TRUE`. It does not call the routine that writes the cache `[RE]`. Measured: the call returned after 2 ms without a single write command; the writes came 1.5 s after the last change, as always. `Inhibit()` and the packet `ACTION_FLUSH` behaved in the same way `[Live]`.

`DismountDevice()` is worse. It frees the cache without writing it:

| Sequence | File after mounting again |
|---|---|
| `Close()`, `FlushVolume()`, `DismountDevice()` | missing (2 of 2) |
| the same with a pause of 1 s before `DismountDevice()` | missing |
| the same with a pause of 2 s | there |

`[Live]`, dos 53.158. All calls reported success.

There is a second layer below. NGFS sends only read, write and status commands to the driver, never `CMD_UPDATE` `[RE]`, and no FLUSH CACHE command reached the disk `[Live]`. A drive with a write cache of its own may change the order once more. [Block Storage](../09_devices/block_storage.md) describes the same gap for the SATA driver.

**What works**: stop writing, wait two seconds, then dismount, reset or switch off. "Stop writing" includes other programs on the same volume.

## Checking: NGFCheck

The start of a volume checks the root directory only. `C:NGFCheck` 54.23 checks everything: `NGFCheck DH1:` reports, `List` shows the planned repairs, `Repair` performs them. After a crash it is the only way to find blocks that are used and marked as free.

It found the damage of the test, but the repair was incomplete `[Live]`:

1. Reported: `File 'one' seg 99906/98 not allocated`, 98 blocks.
2. The fault list contained the blocks from 99,935 twice and those from 99,967 not at all.
3. After `Repair` the last 37 of the 98 blocks were still free in the bitmap.
4. The next `NGFCheck` said `Total of 37 blocks in 2 segments, multiply allocated in bitmap`, then `Volume 'NG0:' looks OK`, with return code 0.

A new file then used the same 37 blocks as the old one. So **read the text, not the return code**, and do not trust `Repair` for longer runs of blocks: here everything behind the second group of the list was wrong. One case was tested; the cause in the program was not examined. The safe repair for a file with "not allocated" is to copy it to another volume, if its content is still good, and to delete it only after everything else of value is copied as well. Deleting frees blocks that somebody else may own by then.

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

Output for a system partition of slightly more than 1 GiB, hence blocks of 2 KiB `[Live]`, Update 2:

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

- The values from the DosList are copied, and the lock is released before the device is opened. See [Inside dos.library](dos_internals.md) for the reason.
- "Not valid" can also mean that the root directory was just written: its cluster covers the head for a moment. Run the program again.
- Reading the raw device beside a mounted file system shows the state of the disk, not that of the cache.

## When to Use NGFS

| Situation | Advice |
|---|---|
| Partition with long comments, hard links, long names | NGFS has all of them |
| Machine that crashes often: kernel experiments, driver tests | keep your sources on another volume; after a crash run `NGFCheck` before the first write |
| Data that must survive a power cut | copy, wait two seconds, verify the copy; no call can confirm it |
| Directory with many thousand files | expect slow first access; distribute into subdirectories |
| Removable disk | the documentation promises immediate writes, and says that files cannot be continued after a removal |

## Pitfalls

### 1. Dismounting Directly After Writing

```c fragment
/* WRONG: excerpt. All three calls succeed, and the file is lost */
IDOS->Close(file);
IDOS->FlushVolume("DH1:");
IDOS->DismountDevice("DH1:", DMDF_REMOVEDEVICE, NULL);
```

**Why it fails**: see above. The cache is freed, not written.

**Right**, until a newer version is known to be better:

```c fragment
/* excerpt: nothing else may write to the volume in this time */
IDOS->Close(file);
IDOS->Delay(2 * TICKS_PER_SECOND);
IDOS->DismountDevice("DH1:", DMDF_REMOVEDEVICE, NULL);
```

The tests used `DMDF_REMOVEDEVICE`. `DMDF_KEEPDEVICE` was not tried.

### 2. SIGF_SINGLE Across a DOS Call

```c fragment
/* WRONG: excerpt */
StartWorker(IExec->FindTask(NULL));      /* will send SIGF_SINGLE */
size = LoadConfig("DH0:config");         /* any DOS call on NGFS */
IExec->Wait(SIGF_SINGLE);                /* may wait forever */
```

**Why it fails**: NGFS uses the caller's task for its disk I/O. It lends its reply port to this task, with `SIGF_SINGLE` as the signal, and clears the bit first `[RE]`. A signal that has already arrived is lost. Test: the bit was set, one `Lock()` on an NGFS volume followed, the bit was gone. With `RAM:`, `ENV:` and SFS it survived `[Live]`, dos 54.112 and 53.158.

**Right**: `AllocSignal()` for everything that may be pending during a DOS call.

### 3. Believing the Quick Start

**Wrong**: after a crash the volume appears at once, so work continues.

**Why it fails**: the journal repaired one cluster. Wrong bits in the bitmap do not show until blocks are given out twice.

**Right**: `NGFCheck` before the first write. For the boot volume this is only partly possible, because the startup itself may write to it.

### 4. Killing a Program That Hangs in the File System

**Wrong**: remove a process that stopped inside `Lock()` or `Write()`.

**Why it fails**: it may own the semaphore of the volume. The volume is then blocked until the next start, and changes in the cache are never written.

**Right**: save data on *other* volumes, then restart.

## What 3.x and Linux Programmers Get Wrong

- **A journal is not a transaction log here.** The journal of ext4 combines all metadata blocks of an operation in one commit. The one of NGFS protects one aligned group.
- **There is no `fsync()`.** `FlushVolume()` has the right description, but does not do it in this version.
- **"Validated" on FFS meant that the bitmap was calculated again.** NGFS never does that by itself.
- **The handler process is not the file system.** Suspending it does not stop reading or changing files. It stops saving them.

## What Is Not Known

- How often a crash on real hardware leaves such states.
- How drives in a real X5000 divide a 64 KiB or 128 KiB write when the power fails.
- The behavior on USB media, and the meaning of the bits in `ENVARC:NFS_SETTINGS`. The default is 0x4051; bit 0x40 switches the journal on `[RE]`.
- Versions newer than 54.34. None was available here.

## References

- `NGFileSystem.doc` in the documentation of AmigaOS 4.1 FE; `ngfcheck.help`
- x5000-emu, `tools/amiga-ngfs/FORMAT.md` §§1–10: layout, header fields, bitmap, extents
- SDK 54.25: `dos/filehandler.h` (`struct FileSystemVectors`, `struct DosEnvec`), `dos/dosextens.h`; AutoDocs `dos.doc` (`FlushVolume`, `Inhibit`, `DismountDevice`)
- `[RE]` NGFileSystem 54.34: flush loop, journal write and replay, function for `FSFlush`, table of block sizes, function at module offset 0x9694
- `[Live]` recording of all write commands of an emulated SATA disk; NGFCheck 54.23; kernel log of the crash

## See Also

- [Known Defects](../13_diagnostics/known_defects.md#f6-ngfs-loses-changes-at-dismount): F6 to F8 are the defects described here
- [File System Catalog](filesystem_catalog.md)
- [Handlers and File Systems](handlers_and_filesystems.md)
- [Inside dos.library](dos_internals.md)
- [Block Storage](../09_devices/block_storage.md)
- [Disks and Partitions](../09_devices/disks_and_partitions.md)
