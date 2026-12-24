[← Home](../README.md) · [DOS](README.md)

# Handlers and File Systems — Packets, Vector Ports, FileSysBox

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE; vector ports need dos.library 53.95. Measured with dos.library 53.158 on the emulated AmigaOne X5000; port types also with 54.112 on the emulated X5000, Pegasos II and Sam460ex

## Overview

Duplicate a lock and release it again, 2000 times. On `RAM:` one pair takes 1.5 µs. On a CD it takes 41 µs, and on a FAT stick 61 µs, although none of the three reads a sector for it `[Live, emulated]`.

The difference is the way into the file system. In AmigaOS 3.x every file system is a process with a message port, and every operation is a message, a **DOS packet**: send, switch the task, work, reply, switch back. OS 4 still has this. Since dos.library 53.95 there is a second way, the **vector port**: a message port with a table of functions behind it. DOS calls the function directly, in the context of the program that wanted the operation, like a library call.

Both exist side by side, and the file systems of one machine use a mixture. That has consequences. Which process runs the code, whose stack is used, who needs locks, and what a debugger shows are different from volume to volume.

This article explains how DOS finds a handler, both kinds of calls, their cost, and how to write one. What lies below the file system is the subject of [Block Storage](../09_devices/block_storage.md). The individual file systems are listed in the [File System Catalog](filesystem_catalog.md).

## From a Name to a Handler

A name like `USB3C:docs/a.txt` begins with a device, a volume or an assign. DOS looks it up in the **DosList**, a system-wide list of these three kinds of nodes. A device node says how to start its handler:

```c sdk=dos/dosextens.h
struct DeviceNode   /* DEVICE structure; dn_Type==DLT_DEVICE */
{
    BPTR             dn_Next;        /* BPTR to next entry in the chain     */
    int32            dn_Type;        /* always DLT_DEVICE for dos "devices" */
    struct MsgPort * dn_Port;        /* msg port to the handler process.    */
```

```c sdk=dos/dosextens.h
    BSTR             dn_Handler;     /* BSTR name to loadseg if seglist==0  */
    int32            dn_StackSize;   /* stacksize for the handler process   */
    int32            dn_Priority;    /* task priority for handler process   */
    BPTR             dn_Startup;     /* startupstr / FileSysStartupMsg /int */
    BPTR             dn_SegList;     /* segment for the handler process.    */
```

The first access starts the handler `[AutoDoc: dos.dospackets.doc/ACTION_STARTUP]`:

```mermaid
flowchart TD
    A["Open(NAME:file)"] --> B["Look up NAME in the DosList"]
    B --> C{"dn_Port set?"}
    C -->|"yes"| H["Use this port"]
    C -->|"no"| D{"dn_SegList set?"}
    D -->|"no"| E["LoadSeg(dn_Handler)"]
    D -->|"yes"| F["Create a process,<br/>send ACTION_STARTUP"]
    E --> F
    F --> G["Handler sets dn_Port, or<br/>returns a port in dp_Arg4"]
    G --> H
    H --> I{"valid vector port, and<br/>function not NULL?"}
    I -->|"yes"| J["Call the function directly"]
    I -->|"no"| K["Send a packet, wait for the reply"]
```

Details that matter:

- `dn_Startup` of a disk points to a `FileSysStartupMsg` with the name of the block device, the unit and the environment vector. For other handlers it can be a string or a number.
- A handler that does not set `dn_Port` gets a **new process for every access**. `CON:` works like that on purpose: every window has its own. In the device list of the test system, `CON:`, `RAW:`, `PIPE:`, `TCP:` and `SER:` had no port `[Live]`, 53.158 and 54.112.
- The process name contains the version of the handler since 53.102: `IDF0/FastFileSystem 53.2`. This makes the task list a useful tool.
- Volume nodes are created by the file system, not by DOS, when a medium is present.

Walk through the DosList only between `LockDosList()` and `UnLockDosList()`, and do nothing slow in between. A handler that itself needs the list must not wait for it. It uses `NonBlockingModifyDosEntry()` (V51) to change it `[AutoDoc: dos.doc/AddDosEntry]`.

## Way 1: Packets

A packet is a small structure with a type, up to seven arguments and two results. Its message goes to the handler's port, the result comes back to a port of the caller.

| Property | Consequence |
|---|---|
| One process works through its port | Requests are serialized; the handler needs no locks |
| The caller waits | Every call costs two task switches at least |
| Arguments are `BPTR` and `BSTR` | Strings had 255 characters at most; since V52 DOS can send longer, terminated ones ("XBSTR") |
| Paths arrive unresolved | The file system parses `dir/dir/name` itself and handles links |
| 32-bit arguments | File positions above 2 GiB need the 64-bit packet types 8001 to 8004 |

`[AutoDoc: dos.dospackets.doc]`

CDFileSystem (53.4 and 53.8), CrossDOSFileSystem 53.11, FastFileSystem 53.2 and most handlers in `L:` work this way `[Live]`. `L:appdir-handler` 54.17 is an exception: it has a vector port.

## Way 2: Vector Ports

```c sdk=dos/filehandler.h
struct FileSystemVectorPort
{
   struct MsgPort            MP;
   struct FileSystemVectors  FSV;
};
```

The first element is an ordinary port, so the structure can stand wherever a port is expected. The type of its node is `NT_FILESYSTEM`. After it comes a table with 50 function pointers, two of them reserved `[SDK: dos/filehandler.h]`. A few of them:

```c sdk=dos/filehandler.h
    struct Lock * (*FSLock)(struct FSVP *vp, int32 *res2, struct Lock *rel_lock, CONST_STRPTR obj, int32 mode);
```

```c sdk=dos/filehandler.h
    int32         (*FSRead)(struct FSVP *vp, int32 *res2, struct FileHandle *file, STRPTR buffer, int32 numbytes);
```

What changes for the author of a file system `[AutoDoc: dos.dospackets.doc]`:

1. **The caller's context.** Your code runs in a foreign process, on its stack, with its priority. Any number of callers can be inside at the same time, so all shared data needs a mutex or semaphore.
2. **No paths.** DOS resolves the path. A function gets a lock on the parent directory and *one* name.
3. **No BCPL.** Pointers are pointers, strings are C strings. File positions and file sizes are `int64`; the length of a single read or write stays `int32`.
4. **`NULL` means packet.** For a missing function DOS sends the matching packet. A file system can move over step by step. To refuse a function, supply a stub that returns 0 and `ERROR_ACTION_NOT_KNOWN`.
5. **Directory locks are always shared.** A request for an exclusive one is silently weakened.
6. **The process stays.** It receives the startup and shutdown packets and serves old programs that send packets on their own. For those DOS fills in the function `DOSEmulatePacket`, which translates a packet into a vector call.

```mermaid
sequenceDiagram
    participant P as Program
    participant D as dos.library
    participant H as Handler process
    Note over P,H: packet file system
    P->>D: UnLock(lock)
    D->>H: ACTION_FREE_LOCK
    Note over H: task switch, work
    H-->>D: reply
    D-->>P: result, second task switch
    Note over P,H: vector port
    P->>D: UnLock(lock)
    D->>D: FSUnLock() in the program's context
    D-->>P: result
    Note over P,H: old program, vector port
    P->>H: ACTION_FREE_LOCK, sent by hand
    H->>D: DOSEmulatePacket()
    D->>D: FSUnLock() in the handler's context
    H-->>P: reply
```

### What It Costs

The same operations on five volumes, average of 2000 calls `[Live, emulated]`. The absolute numbers are those of an emulator; the ratio shows the mechanism.

| Volume | File system | Port type | `DupLock()` + `UnLock()` | `DoPkt(ACTION_SAME_LOCK)` |
|---|---|---|---|---|
| `RAM:` | ram-handler 53.172 | 28, vector port | 1.5 µs | 19 µs |
| `ENV:` | env-handler 54.5 | 28, vector port | 1.5 µs | 18 µs |
| `ADH0:` | SmartFilesystem 1.293 | 27 | 4.4 µs | 0.2 µs |
| `USB0:` | CDFileSystem 53.4 | 4, message port | 41 µs | 18 µs |
| `USB1:` | CrossDOSFileSystem 53.11 | 4, message port | 61 µs | 24 µs |

A packet costs about 20 µs here, a vector call about 1 µs or less. A second run gave the same picture with up to 45 % higher values for the packets. Compare that with a read of 512 bytes from the disk, 438 µs in the same environment (see [Block Storage](../09_devices/block_storage.md)). For big sequential reads the kind of port is irrelevant. For scanning a directory tree, for `Lock()` and `UnLock()` in a loop, and for cached files it decides.

### The Third Kind: SFS

SmartFilesystem fits neither description. The type of its port is 27, in version 1.293 from [Enhancer Software](../16_updates/enhancer_software.md) and in AmigaOS's own 1.290 (emulated Pegasos II and Sam460ex) `[Live]`. This is the number that `exec/nodes.h` calls reserved. In 1.293 the structure does carry function pointers after the message port, in another layout. `DoPkt()` to this port took 0.2 µs. That is not enough for a task switch, so DOS does not even send the packet; it turns it into a function call `[Inferred]`. This looks like an early, private form of the vector port. It is not documented.

Practical meaning: reads on an SFS volume run completely in the calling process. In the trace of a read, the reply port of the disk request belonged to the program itself `[Live]`. A program that dies inside such a call can take a semaphore of the file system with it `[Inferred]`.

## Is It a File System?

A **handler** serves streams: `CON:`, `PIPE:`, `SER:`. A **file system** also has directories, locks and a volume. The question is answered by `ACTION_IS_FILESYSTEM`. For a port with vectors DOS says yes without asking, because only file systems have them.

Every program that gets a name from a user should ask before it tries to list or lock:

```c fragment
/* Excerpt: name comes from the user */
if (IDOS->IsFileSystem(name))
    ShowDirectory(name);
```

More about a volume is available from `FileSystemAttrTags()` (V51.46): the greatest name length, the DOS type, the version string, the flush timeouts. Old file systems do not know this call. DOS then derives some answers itself, for the name length even by a test on the volume, if that is writable `[AutoDoc: dos.doc/FileSystemAttr]`.

## Writing One

| Approach | Effort | Suited for |
|---|---|---|
| Stream handler with packets | small: open, read, write, close | devices, generated data, protocols |
| `filesysbox.library` | medium: path-based callbacks | porting FUSE file systems, network and archive file systems |
| Vector port | large: all of locks, notification, volumes, medium changes | a fast native disk file system |
| Packet file system | large, and slower | none; for old sources only |

For the third way the autodoc names two tools of the SDK: `FSVPTool` creates a skeleton, `FSTest` tests the result. They were not in the SDK installation used here.

### FileSysBox

`filesysbox.library` (54.8 in the examined system) takes over packets, locks, notification, file handles and timeouts. The file system supplies a table of callbacks known from FUSE: `getattr`, `readdir`, `read` and others, with paths as strings and negative `errno` values as errors `[AutoDoc: filesysbox.doc]` `[SDK: libraries/filesysbox.h]`.

```c fragment
/* Excerpt: body of a handler process, msg is its startup message */
struct FbxFS *fs = IFileSysBox->FbxSetupFSTags(msg, &ops, sizeof(ops), NULL,
    FBXT_FSFLAGS, FBXF_ENABLE_UTF8_NAMES | FBXF_ENABLE_32BIT_UIDS,
    TAG_END);
if (fs != NULL) {
    IFileSysBox->FbxEventLoop(fs);      /* returns after the dismount */
    IFileSysBox->FbxCleanupFS(fs);
}
```

- `FbxSetupFS()` answers the startup message, also on failure. Call `FbxReturnMountMsg()` only if you never get that far.
- Names in FUSE are UTF-8, AmigaOS names have the charset of the locale. `FBXF_ENABLE_UTF8_NAMES` converts them.
- The price is a string path in every call. Each callback has to find its object again.
- For debugging, set `ENV:FBX_DBGFLAGS` to a mask, e.g. 0xff for everything.

The autodoc allows `NULL` instead of the message if a DOS type is given. A small test that did so from an ordinary program ended in a data storage exception before a volume appeared `[Live]`. The cause was not examined; it may well be in the test. The excerpt above was not run.

## A Complete Example

A stream handler does not need its own file. A device node with a filled `dn_Port` is enough: DOS then starts nothing and sends the packets to this port. This makes development easy, because the "handler" is a program that can print.

```c
/* hello: a DOS device in one small program. HELLO:name reads as "Hello, name!" */
#include <proto/exec.h>
#include <proto/dos.h>
#include <dos/dosextens.h>
#include <dos/dostags.h>
#include <stdio.h>
#include <string.h>

struct OpenFile {                       /* our state for one open file */
    uint32 length, position;
    TEXT   text[320];
};

static uint32 openFiles;

/* ACTION_FINDINPUT: Arg1 = BPTR FileHandle, Arg2 = BPTR lock, Arg3 = BSTR name */
static int32 DoOpen(const struct DosPacket *dp, int32 *error)
{
    struct FileHandle *fh = BADDR(dp->dp_Arg1);
    const uint8 *bstr = BADDR(dp->dp_Arg3);
    int len = bstr[0];
    const char *name = (const char *)bstr + 1;

    for (int i = 0; i < len; i++)       /* the name still contains "HELLO:" */
        if (name[i] == ':') {
            name += i + 1;
            len -= i + 1;
            break;
        }

    struct OpenFile *of = IExec->AllocVecTags(sizeof(*of), AVT_Type, MEMF_SHARED,
                                              AVT_ClearWithValue, 0, TAG_END);
    if (of == NULL) {
        *error = ERROR_NO_FREE_STORE;
        return DOSFALSE;
    }
    of->length = snprintf(of->text, sizeof(of->text), "Hello, %.*s!\n", len, name);
    fh->fh_Arg1 = (int32)of;            /* comes back in every later packet */
    openFiles++;
    return DOSTRUE;
}

/* ACTION_READ: Arg1 = fh_Arg1, Arg2 = buffer, Arg3 = length */
static int32 DoRead(const struct DosPacket *dp)
{
    struct OpenFile *of = (struct OpenFile *)dp->dp_Arg1;
    uint32 count = of->length - of->position;

    if (count > (uint32)dp->dp_Arg3)
        count = dp->dp_Arg3;
    memcpy((APTR)dp->dp_Arg2, of->text + of->position, count);
    of->position += count;
    return count;                       /* 0 is end of file, -1 would be an error */
}

static void HandlePacket(struct DosPacket *dp)
{
    int32 result = DOSFALSE, error = 0;

    switch (dp->dp_Type) {
    case ACTION_FINDINPUT:
        result = DoOpen(dp, &error);
        break;
    case ACTION_READ:
        result = DoRead(dp);
        break;
    case ACTION_END:
        IExec->FreeVec((APTR)dp->dp_Arg1);
        openFiles--;
        result = DOSTRUE;
        break;
    case ACTION_IS_FILESYSTEM:          /* a stream handler, no directories */
        break;
    default:
        error = ERROR_ACTION_NOT_KNOWN;
        break;
    }
    IDOS->ReplyPkt(dp, result, error);
}

static void ServePort(struct MsgPort *port)
{
    struct Message *msg;

    while ((msg = IExec->GetMsg(port)) != NULL)
        if (msg->mn_Node.ln_Name)       /* a packet, not a foreign message */
            HandlePacket((struct DosPacket *)msg->mn_Node.ln_Name);
}

int main(void)
{
    struct MsgPort *port = IExec->AllocSysObject(ASOT_PORT, NULL);
    struct DosList *node = IDOS->MakeDosEntry("HELLO", DLT_DEVICE);
    int rc = RETURN_FAIL;

    if (port == NULL || node == NULL)
        goto cleanup;

    /* With a port in the node, DOS starts no process and sends packets here */
    ((struct DeviceNode *)node)->dn_Port = port;
    if (!IDOS->AddDosEntry(node)) {
        printf("HELLO: exists already\n");
        goto cleanup;
    }
    printf("HELLO: is ready, Ctrl-C ends it\n");
    rc = RETURN_OK;

    BOOL quit = FALSE, listed = TRUE;
    while (listed || openFiles > 0) {
        if (quit && listed) {
            /* Never wait for the list: its owner may be waiting for our reply */
            if (IDOS->AttemptLockDosList(LDF_ALL | LDF_WRITE)) {
                IDOS->RemDosEntry(node);
                IDOS->UnLockDosList(LDF_ALL | LDF_WRITE);
                listed = FALSE;
            } else
                IDOS->Delay(1);
        } else if (IExec->Wait((1UL << port->mp_SigBit) | SIGBREAKF_CTRL_C)
                   & SIGBREAKF_CTRL_C)
            quit = TRUE;
        ServePort(port);
    }

cleanup:
    if (node) IDOS->FreeDosEntry(node);
    if (port) IExec->FreeSysObject(ASOT_PORT, port);
    return rc;
}
```

Run in the guest, with commands from a second shell `[Live]`. The end of the program was tested on the emulated X5000 and Pegasos II with dos 54.112, also while another process held the DosList and read from an open `HELLO:` file:

```text
> Type HELLO:world
Hello, world!
> Search HELLO:abc abc
     1 Hello, abc!
> List HELLO:
LIST: "HELLO:" cannot be listed: not a FileSystem device.
```

The packets behind the first command were `ACTION_IS_FILESYSTEM` (1027), `ACTION_FINDINPUT` (1005), `ACTION_READ` (82) and `ACTION_END` (1007).

After Ctrl-C the program first takes the node out of the list and then serves its port until all files are closed. `RemDosEntry()` alone would wait for the list. If the owner of the list has just sent a packet to `HELLO:`, both would wait for each other, so the program asks with `AttemptLockDosList()` and keeps answering packets until it succeeds `[AutoDoc: dos.doc/LockDosList]`. `NonBlockingModifyDosEntry()` does not fit here: it can return before the node is gone (see [Inside dos.library](dos_internals.md#changing-the-list-without-a-deadlock)), and the port must not be freed until then. One small gap remains: a program that has already looked up the port but not yet sent its packet.

## Shutdown

`DismountDevice()` sends `ACTION_SHUTDOWN`. A vector port file system then removes its volume node, passes all open locks, files and notifications to the public port `dos_lock_handler_port` with `ACTION_COLLECT`, and only then replies. From then on DOS answers for these objects, and programs can close them without a crash `[AutoDoc: dos.dospackets.doc/ACTION_SHUTDOWN]`. A handler that does not know the packet returns `ERROR_ACTION_NOT_KNOWN` and stays.

The order matters for a vector port, because callers do not queue `[AutoDoc: dos.dospackets.doc]`:

1. Take the lock of the file system exclusively, so that no caller is inside.
2. Set `FSV.Version` to 0. From now on DOS no longer calls the functions.
3. Remove the volume node, then clear `dn_Port`, exactly once. The next access may already start a new process, and a second clearing would wipe out *its* port.
4. Hand over the locks, files and notifications, then reply.

```mermaid
sequenceDiagram
    participant C as caller of DismountDevice()
    participant H as file system
    participant L as dos_lock_handler
    participant P as program with an open file
    C->>H: ACTION_SHUTDOWN
    activate H
    H->>H: take the lock exclusively
    Note over H,P: no caller is inside
    H->>H: FSV.Version = 0
    Note over H,P: DOS no longer calls the functions
    H->>H: remove the volume node, clear dn_Port once
    loop each lock, open file and notification
        H->>L: ACTION_COLLECT
    end
    H-->>C: reply
    deactivate H
    P->>L: Close()
    L-->>P: answered, no crash
```

If step 2 is missing, programs still jump into a file system that is being taken down.

## Pitfalls

### 1. Sending packets instead of calling DOS

```c fragment
/* WRONG: excerpt */
IDOS->DoPkt(port, ACTION_DELETE_OBJECT, lock, MKBADDR(bstr), 0, 0, 0);
```

**Why it fails**: it takes the slow way even for a vector port (19 µs on `RAM:`, where `IDOS->SameLock()` took between 0.2 and 1.4 µs `[Live, emulated]`), needs a `BSTR`, and bypasses the path resolution of DOS.

**Right**: `IDOS->Delete(name)`. For almost every packet there is a function.

### 2. Treating every message as a packet

**Why it fails**: other programs send private messages to file system ports. The autodoc asks for "excessive paranoia" here.

**Right**: check `ln_Name` for `NULL` before you use it as a packet, and reply to unknown types with `ERROR_ACTION_NOT_KNOWN`.

### 3. Not replying

**Why it fails**: the caller waits without a timeout and cannot be interrupted.

**Right**: one exit from the function that handles packets, with exactly one `ReplyPkt()`.

### 4. A vector function without a lock

**Why it fails**: it works in every test with one program, then two programs scan the volume at the same time.

**Right**: protect all shared data, with shared access for readers. Do not call the DOS functions of your own volume while you hold the lock.

### 5. Big buffers on the stack of a vector function

**Why it fails**: the stack belongs to the caller. You do not know its size.

**Right**: allocate buffers when the file is opened.

### 6. DOS calls in a handler process

**Why it fails**: a packet handler that opens a file on its own volume waits for itself. Even a requester "Please insert volume" needs DOS.

**Right**: leave such work to a second process.

## What 3.x and Linux Programmers Get Wrong

- **The field is `dn_Port`.** Sources for 3.x know it as `dn_Task`. It points to a message port.
- **`GlobVec` has two valid values**, −1 and −2. BCPL handlers do not exist any more.
- **File handles and locks are DOS objects.** File systems allocate locks with `AllocDosObject()`. Others are rejected when a dismounted file system hands them over `[AutoDoc: dos.dospackets.doc/ACTION_SHUTDOWN]`.
- **`Examine()` and `ExNext()` are packets of the old world.** New file systems implement `FSExamineDir`, see the functions `ExamineObjectTags()` and `ObtainDirContext()`.
- **For Linux programmers**: a vector port corresponds to `file_operations`, called in process context. A packet file system corresponds to FUSE: a server process with one request queue. The difference to both: there is no kernel boundary and no memory protection between program and file system.
- **There is no common page cache.** Each file system caches for itself, or uses [diskcache.library](../09_devices/block_storage.md).

## What Is Not Known

- The layout and history of the port type 27 of SmartFilesystem.
- Whether versions of CrossDOSFileSystem after 53.11 use vector ports.
- How much of the measured ratio remains on real hardware.

## References

- SDK 54.25: `dos/filehandler.h`, `dos/dosextens.h`, `dos/dos.h`, `libraries/filesysbox.h`; `dos.dospackets.doc`, `dos.doc`, `filesysbox.doc`
- Guest runs: device list with port types, timing of DOS calls and packets, handler from this article `[Live]`

## See Also

- [File System Catalog](filesystem_catalog.md)
- [Block Storage](../09_devices/block_storage.md)
- [Disks and Partitions](../09_devices/disks_and_partitions.md)
- [Driver Models](../14_driver_development/driver_models.md)
- [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md)
