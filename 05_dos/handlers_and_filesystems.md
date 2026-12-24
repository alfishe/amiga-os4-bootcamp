[← Home](../README.md) · [DOS](README.md)

# Handlers and File Systems — Packets, Vector Ports, FileSysBox

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; vector ports need dos.library 53.95

## Overview

A program opens `RAM:notes.txt`, `USB0:photo.jpg` and `CON:` with the same call, `IDOS->Open()`. What happens behind the colon is the work of a **handler**, a module that serves a device name. A handler that keeps files and directories on a medium is called a **file system**; others produce or consume a stream of bytes, such as the shell window `CON:` or the pipe `PIPE:`. dos.library finds the right one, starts it when it is needed and passes the request on.

Read this article if you want to write a handler or a file system, or if you want to understand why one volume is fast and another slow, and which process hangs when a disk does not answer. To use files in a program, the [dos.library Overview](dos_overview.md) is enough. The individual file systems are listed in the [File System Catalog](filesystem_catalog.md); what lies below them is told in [Block Storage](../09_devices/block_storage.md).

In AmigaOS 3.x every file system is a process with a message port, and every operation is a message, a **DOS packet**: send, switch the task, work, reply, switch back. OS 4 still has this. Since dos.library 53.95 there is a second way, the **vector port**, a message port with a table of functions behind it. DOS calls the function directly, in the context of the program that wanted the operation, like a library call.

The difference is easy to measure. Duplicate a lock and release it again, 2000 times. In an emulator, one pair takes 1.5 µs on `RAM:`. On a CD it takes 41 µs, and on a FAT stick 61 µs, although none of the three reads a sector for it.[^timing]

The file systems of one machine use a mixture of both, so the answers to some basic questions change from volume to volume: which process runs the code, whose stack it uses, who needs locks, and what a debugger shows.

You should know [message ports](../03_exec/messages_and_signals.md) and [processes](processes.md).

---

## Basic Use: Is It a File System?

Handlers such as `CON:`, `PIPE:` and `SER:` serve streams only. A file system also has directories, locks and a volume. The packet `ACTION_IS_FILESYSTEM` asks which of the two is behind a port. For a port with vectors DOS says yes without asking, because only file systems have them.

Every program that gets a name from a user should ask before it tries to list or lock:

```c fragment
/* Excerpt: name comes from the user */
if (IDOS->IsFileSystem(name))
    ShowDirectory(name);
```

`FileSystemAttrTags()` (V51.46) tells more about a volume: the greatest name length, the DOS type, the version string, the flush timeouts. Old file systems do not know this call. DOS then derives some answers itself, for the name length even by a test on the volume, if that is writable.[^attr]

---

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

Nothing runs until somebody uses the name. The first access starts the handler:[^start]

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

For a disk, `dn_Startup` points to a `FileSysStartupMsg` with the name of the block device, the unit and the environment vector. For other handlers it can be a string or a number. Volume nodes are not made by DOS at all; the file system creates them when a medium is present.

A handler that does not set `dn_Port` gets a **new process for every access**. `CON:` works like that on purpose, because every window needs its own, and in the device list `RAW:`, `PIPE:`, `TCP:` and `SER:` have no port either. Since 53.102 the process name contains the version of the handler, for example `IDF0/FastFileSystem 53.2`, which makes the task list a useful tool.

Walk through the DosList only between `LockDosList()` and `UnLockDosList()`, and do nothing slow in between. A handler that itself needs the list must not wait for it; it uses `NonBlockingModifyDosEntry()` (V51) to change it.

---

## Way 1: Packets

A packet is a small structure with a type, up to seven arguments and two results. Its message goes to the handler's port, the result comes back to a port of the caller, and the caller waits. Every call therefore costs at least two task switches. The reward is simplicity: one process works through its port, requests are serialized, and the handler needs no locks.

The format shows its age. Arguments are `BPTR` and `BSTR`, so strings had 255 characters at most; since V52 DOS can send longer, terminated ones ("XBSTR"). Paths arrive unresolved, and the file system parses `dir/dir/name` itself and handles the links in it. Arguments have 32 bits, so file positions above 2 GiB need the 64-bit packet types 8001 to 8004.[^packets]

CDFileSystem (53.4 and 53.8), CrossDOSFileSystem 53.11, FastFileSystem 53.2 and most handlers in `L:` work this way. `L:appdir-handler` 54.17 is an exception: it has a vector port.

---

## Way 2: Vector Ports

```c sdk=dos/filehandler.h
struct FileSystemVectorPort
{
   struct MsgPort            MP;
   struct FileSystemVectors  FSV;
};
```

The first element is an ordinary port, so the structure can stand wherever a port is expected. The type of its node is `NT_FILESYSTEM`. After it comes a table with 50 function pointers, two of them reserved. A few of them:

```c sdk=dos/filehandler.h
    struct Lock * (*FSLock)(struct FSVP *vp, int32 *res2, struct Lock *rel_lock, CONST_STRPTR obj, int32 mode);
```

```c sdk=dos/filehandler.h
    int32         (*FSRead)(struct FSVP *vp, int32 *res2, struct FileHandle *file, STRPTR buffer, int32 numbytes);
```

For the author of a file system this reverses the roles.[^vector] Your code runs in a foreign process, on its stack, with its priority. Any number of callers can be inside at the same time, so all shared data needs a mutex or semaphore.

In exchange the interface became pleasant. DOS resolves the path, and a function gets a lock on the parent directory and *one* name. Pointers are pointers and strings are C strings. File positions and file sizes are `int64`; only the length of a single read or write stays `int32`. Directory locks are always shared, and a request for an exclusive one is silently weakened.

A file system can move over step by step, because `NULL` in the table means "use a packet": for a missing function DOS sends the matching one. To refuse a function, supply a stub that returns 0 and `ERROR_ACTION_NOT_KNOWN`.

The process stays, too. It receives the startup and shutdown packets and serves old programs that send packets on their own. For those DOS fills in the function `DOSEmulatePacket`, which translates a packet into a vector call. The last part of the diagram shows this detour:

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

These are averages of 2000 calls in an emulator. The absolute numbers mean little, the ratio shows the mechanism:

| Volume | File system | Port type | `DupLock()` + `UnLock()` | `DoPkt(ACTION_SAME_LOCK)` |
|---|---|---|---|---|
| `RAM:` | ram-handler 53.172 | 28, vector port | 1.5 µs | 19 µs |
| `ENV:` | env-handler 54.5 | 28, vector port | 1.5 µs | 18 µs |
| `ADH0:` | SmartFilesystem 1.293 | 27 | 4.4 µs | 0.2 µs |
| `USB0:` | CDFileSystem 53.4 | 4, message port | 41 µs | 18 µs |
| `USB1:` | CrossDOSFileSystem 53.11 | 4, message port | 61 µs | 24 µs |

A packet costs about 20 µs here, a vector call about 1 µs or less. Compare that with a read of 512 bytes from the disk, 438 µs in the same environment (see [Block Storage](../09_devices/block_storage.md)). For big sequential reads the kind of port is irrelevant. For scanning a directory tree, for `Lock()` and `UnLock()` in a loop, and for cached files it decides.

### The Third Kind: SFS

SmartFilesystem fits neither description. The type of its port is 27, a number that `exec/nodes.h` calls reserved, both in version 1.293 from [Enhancer Software](../16_updates/enhancer_software.md) and in AmigaOS's own 1.290. In 1.293 the structure carries function pointers after the message port, in a layout of its own. `DoPkt()` to this port took 0.2 µs, which is not enough for a task switch. We conclude that DOS does not even send the packet but turns it into a function call. It looks like an early, private form of the vector port, and it is not documented.[^sfs]

You notice it when something goes wrong. Reads on an SFS volume run completely in the calling process; even the reply port of the disk request belongs to the program itself. By the same logic, a program that dies inside such a call can take a semaphore of the file system with it.

---

## Choosing How to Write One

| Approach | Effort | Suited for |
|---|---|---|
| Stream handler with packets | small: open, read, write, close | devices, generated data, protocols |
| `filesysbox.library` | medium: path-based callbacks | porting FUSE file systems, network and archive file systems |
| Vector port | large: all of locks, notification, volumes, medium changes | a fast native disk file system |
| Packet file system | large, and slower | none; for old sources only |

```mermaid
flowchart TD
    A["What shall the name serve?"] --> B{"files and<br/>directories?"}
    B -->|"no, a stream of bytes"| C["stream handler with packets,<br/>see the complete example"]
    B -->|"yes"| D{"data on a local disk,<br/>speed matters?"}
    D -->|"no: archive, network,<br/>existing FUSE source"| E["filesysbox.library"]
    D -->|"yes"| F["vector port"]
```

**Do not write a handler at all** if only your own program needs the data. A function call is simpler, and a mistake in a handler can stop every program that uses the volume.

For a vector port the autodoc names two tools of the SDK: `FSVPTool` creates a skeleton, `FSTest` tests the result. They were not found in the installation of SDK 54.25 used here.

### FileSysBox

`filesysbox.library` takes over packets, locks, notification, file handles and timeouts. You supply a table of callbacks known from FUSE, `getattr`, `readdir`, `read` and others, with paths as strings and negative `errno` values as errors.[^fbx] The NTFS module of FE Update 2, NTFileSystem3G 54.5, needs this library ([Drivers and Network](../16_updates/drivers_network_history.md)).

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

`FbxSetupFS()` answers the startup message, also on failure. Call `FbxReturnMountMsg()` only if you never get that far. Names in FUSE are UTF-8, while AmigaOS names have the charset of the locale; `FBXF_ENABLE_UTF8_NAMES` converts them. The price of the comfort is a string path in every call, so each callback has to find its object again. For debugging, set `ENV:FBX_DBGFLAGS` to a mask, e.g. 0xff for everything.

The autodoc allows `NULL` instead of the message if a DOS type is given. A small test that did so from an ordinary program ended in a data storage exception before a volume appeared. The cause is not known, and the fault may well be in the test. The excerpt above was not run.

---

## Complete Example: a Stream Handler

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

Start it, and use the new device from a second shell:[^hello]

```text
> Type HELLO:world
Hello, world!
> Search HELLO:abc abc
     1 Hello, abc!
> List HELLO:
LIST: "HELLO:" cannot be listed: not a FileSystem device.
```

The packets behind the first command are `ACTION_IS_FILESYSTEM` (1027), `ACTION_FINDINPUT` (1005), `ACTION_READ` (82) and `ACTION_END` (1007).

The delicate part is the end. After Ctrl-C the program first takes the node out of the list and then serves its port until all files are closed. `RemDosEntry()` alone would wait for the list, and if the owner of the list has just sent a packet to `HELLO:`, both would wait for each other. So the program asks with `AttemptLockDosList()` and keeps answering packets until it succeeds. `NonBlockingModifyDosEntry()` does not fit here: it can return before the node is gone (see [Inside dos.library](dos_internals.md#changing-the-list-without-a-deadlock)), and the port must not be freed until then. One small gap remains: a program that has already looked up the port but not yet sent its packet.

---

## How a File System Leaves

`DismountDevice()` sends `ACTION_SHUTDOWN`. A vector port file system then removes its volume node, passes all open locks, files and notifications to the public port `dos_lock_handler_port` with `ACTION_COLLECT`, and only then replies. From then on DOS answers for these objects, and programs can close them without a crash. A handler that does not know the packet returns `ERROR_ACTION_NOT_KNOWN` and stays.

A vector port has to be careful about the order, because its callers do not queue:[^shutdown]

1. Take the lock of the file system exclusively, so that no caller is inside.
2. Set `FSV.Version` to 0. From now on DOS no longer calls the functions. Without this step, programs still jump into a file system that is being taken down.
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

---

## Best Practices

1. Ask `IsFileSystem()` before you list or lock a name that a user has typed.
2. Reply to every packet exactly once, and to unknown types with `ERROR_ACTION_NOT_KNOWN`.
3. Set `dn_Port` only if one process serves all users of the name.
4. In a vector function, protect shared data, keep the stack small and never trust the priority of the caller.
5. Never wait for the DosList in a handler; use `AttemptLockDosList()` or `NonBlockingModifyDosEntry()`.
6. Allocate locks and file handles with `AllocDosObject()`.
7. Test the shutdown while a program has a file open, and scan the volume with two programs at once.

---

## Pitfalls

### 1. The Hand-Made Packet: Sending Packets Instead of Calling DOS

```c fragment
/* WRONG: excerpt */
IDOS->DoPkt(port, ACTION_DELETE_OBJECT, lock, MKBADDR(bstr), 0, 0, 0);

/* RIGHT */
IDOS->Delete(name);
```

**Why it fails**: it takes the slow way even for a vector port (19 µs on `RAM:`, where `IDOS->SameLock()` took between 0.2 and 1.4 µs in the emulator), needs a `BSTR`, and bypasses the path resolution of DOS. For almost every packet there is a function.

### 2. The Trusting Port: Treating Every Message as a Packet

```c fragment
/* WRONG: excerpt */
HandlePacket((struct DosPacket *)msg->mn_Node.ln_Name);

/* RIGHT */
if (msg->mn_Node.ln_Name != NULL)
    HandlePacket((struct DosPacket *)msg->mn_Node.ln_Name);
```

**Why it fails**: other programs send private messages to file system ports. The autodoc asks for "excessive paranoia" here. Reply to unknown packet types with `ERROR_ACTION_NOT_KNOWN`.

### 3. The Forgotten Caller: Not Replying

```c fragment
/* WRONG: excerpt. The caller of a damaged file waits forever */
case ACTION_READ:
    if (of == NULL)
        return;

/* RIGHT: one exit for all cases, with exactly one reply */
case ACTION_READ:
    if (of == NULL) {
        result = -1;
        error  = ERROR_INVALID_LOCK;
    } else
        result = DoRead(dp);
    break;
/* ... after the switch ... */
IDOS->ReplyPkt(dp, result, error);
```

**Why it fails**: the caller waits without a timeout and cannot be interrupted.

### 4. The Crowded Function: a Vector Function Without a Lock

```c fragment
/* WRONG: excerpt, inside a vector function. Two programs can be here at once */
entry = FindInCache(volume, name);

/* RIGHT: shared access for readers */
IExec->ObtainSemaphoreShared(&volume->lock);
entry = FindInCache(volume, name);
IExec->ReleaseSemaphore(&volume->lock);
```

**Why it fails**: it works in every test with one program, then two programs scan the volume at the same time. Do not call the DOS functions of your own volume while you hold the lock.

### 5. The Borrowed Stack: Big Buffers in a Vector Function

```c fragment
/* WRONG: excerpt, inside a vector function */
uint8 block[65536];

/* RIGHT: allocated when the file was opened */
uint8 *block = open->buffer;
```

**Why it fails**: the stack belongs to the caller. You do not know its size.

### 6. The Self-Caller: DOS Calls in a Handler Process

```c fragment
/* WRONG: excerpt, in the process of a packet handler for MYVOL: */
BPTR fh = IDOS->Open("MYVOL:config", MODE_OLDFILE);
```

**Why it fails**: a packet handler that opens a file on its own volume waits for itself. Even a requester "Please insert volume" needs DOS.

**Right**: leave such work to a second process.

---

## Compared With Other Systems

| AmigaOS 4 | AmigaOS 3.x | Linux | Where the comparison ends[^others] |
|---|---|---|---|
| vector port | none | `file_operations`, called in process context | there is no kernel boundary and no memory protection between program and file system |
| packet file system | the only kind | FUSE, a server process in user space | there, the kernel stands between program and server |
| `filesysbox.library` | none in the system | libfuse | the callbacks have the same form |
| DosList | the same | mount table | also contains assigns and devices without a volume |
| stream handler, `PIPE:` | the same | character device, named pipe | |
| cache per file system, or [diskcache.library](../09_devices/block_storage.md) | buffers per file system | page cache | there is no common page cache |

Sources for 3.x know `dn_Port` as `dn_Task`, although it points to a message port. `GlobVec` has only two valid values left, −1 and −2, because BCPL handlers do not exist any more. File handles and locks are now DOS objects: file systems allocate locks with `AllocDosObject()`, and others are rejected when a dismounted file system hands them over. `Examine()` and `ExNext()` belong to the world of packets; a new file system implements `FSExamineDir` for the functions `ExamineObjectTags()` and `ObtainDirContext()`.

---

## FAQ

**Which way does my volume use?** The article lists the common ones under [What It Costs](#what-it-costs); the [File System Catalog](filesystem_catalog.md) has the rest.

**Do old programs that send packets still work with a vector port?** Yes. DOS translates the packet with `DOSEmulatePacket`, in the process of the handler.

**Is a handler a driver?** No. A driver, an exec device such as `usbdisk.device`, moves blocks or bytes. The handler gives them names and is a client of the driver.

**Can I develop a handler without installing it?** Yes, as the complete example does: a normal program puts its own port into the DosList.

---

## What Is Not Known

The layout and history of the port type 27 of SmartFilesystem. Whether versions of CrossDOSFileSystem after 53.11 use vector ports. How much of the measured ratio remains on real hardware.

---

## References

- SDK 54.25: `dos/filehandler.h`, `dos/dosextens.h`, `dos/dos.h`, `libraries/filesysbox.h`; `dos.dospackets.doc`, `dos.doc`, `filesysbox.doc`

## See Also

- [File System Catalog](filesystem_catalog.md)
- [Block Storage](../09_devices/block_storage.md)
- [Disks and Partitions](../09_devices/disks_and_partitions.md)
- [Driver Models](../14_driver_development/driver_models.md)
- [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md)

[^timing]: Measured on the emulated AmigaOne X5000 with dos.library 53.158, like all times in this article. A second run gave the same picture, with up to 45 % higher values for the packets.
[^start]: `dos.dospackets.doc/ACTION_STARTUP`; changing the list: `dos.doc/AddDosEntry`. The handlers without a port were seen in the device list with 53.158 and 54.112.
[^packets]: `dos.dospackets.doc`. Which file system has which kind of port was read from the running system, with 54.112 also on the emulated Pegasos II and Sam460ex.
[^vector]: `dos.dospackets.doc`; the structures are in `dos/filehandler.h`.
[^sfs]: Port types and the owner of the reply port observed on running systems: 1.293 on the emulated X5000, 1.290 on the emulated Pegasos II and Sam460ex. The two statements about function calls and about the semaphore are our conclusions.
[^attr]: Described in `dos.doc/FileSystemAttr`.
[^fbx]: `filesysbox.doc` and `libraries/filesysbox.h`; the library was 54.8 on the system we looked at.
[^hello]: Run on the emulated X5000. The end of the program was tested on the emulated X5000 and Pegasos II with dos.library 54.112, also while another process held the DosList and read from an open `HELLO:` file. The rule about waiting for the list: `dos.doc/LockDosList`.
[^shutdown]: Both the hand-over and the order are described in `dos.dospackets.doc/ACTION_SHUTDOWN`.
[^others]: For 3.x: [*Rom Kernel Reference Manual: DOS*, Thomas Richter](https://ftp.fau.de/aminet/docs/misc/rkrm-dos.pdf) (packets, device list, buffers, Queue-Handler) and the [list of modules in the 3.x autodocs](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node0000.html), which has no `filesysbox.library`. For Linux: [Virtual File System](https://docs.kernel.org/filesystems/vfs.html), [FUSE](https://docs.kernel.org/filesystems/fuse/fuse.html), the [callbacks of libfuse](https://libfuse.github.io/doxygen/structfuse__operations.html), [proc_pid_mountinfo(5)](https://man7.org/linux/man-pages/man5/proc_pid_mountinfo.5.html), [inode(7)](https://man7.org/linux/man-pages/man7/inode.7.html) and [fifo(7)](https://man7.org/linux/man-pages/man7/fifo.7.html).
