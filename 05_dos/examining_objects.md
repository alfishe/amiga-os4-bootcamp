[← Home](../README.md) · [DOS](README.md)

# Examining Objects — Directories, Links, Paths, Notification

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE; `ExamineObject()` and `ExamineDir()` need dos.library 51.104. Measured with 53.158 on the emulated AmigaOne X5000; the marked checks also with 54.112 on the emulated X5000 and Pegasos II

## Overview

Scan `RAM:d2` after somebody has put a link into it that points to `RAM:d2` itself. The path `RAM:d2/loop/loop/loop/…` is valid at any depth: sixty steps were accepted `[Live]`. A recursive scan that enters it never ends, and dos.library does not stop it on this file system.

Reading a directory is easy on OS 4, easier than on 3.x: one call opens a context, one call returns the next entry, one call frees everything. The hard part is to interpret what comes back. Is it a file, or a link to one? Is the string a name or a path? Is the entry still there? Has it changed since?

This article covers the four things that belong together here: the examine functions, links, paths, and notification about changes.

## Two Functions Instead of Five

| 3.x | OS 4 | For |
|---|---|---|
| `Examine()`, `ExamineFH()` | `ExamineObjectTags()` | one object, by name, lock or file handle |
| `ExNext()`, `ExAll()`, `ExAllEnd()` | `ObtainDirContextTags()`, `ExamineDir()`, `ReleaseDirContext()` | all entries of a directory |

Why new ones: the structures of the old ones end at 107 characters for a name, 79 for a comment and 32 bits for a size `[AutoDoc: dos.obsolete.doc/OBSOLETEExamine]`. The new structure has pointers to strings and an `int64`:

```c sdk=dos/dos.h
struct ExamineData
{
    struct MinNode   EXDnode;     /* MinList node.                           */
    uint32           EXDinfo;     /* General purpose user data.     [Note 0] */
```

```c sdk=dos/dos.h
    uint32           Type;        /* Entry type; use EXD_IS_ macros below.   */
```

The other public fields are `FileSize`, `Date`, `RefCount`, `ObjectID`, `Name`, `Comment`, `Link`, `Protection`, `OwnerUID` and `OwnerGID` `[SDK: dos/dos.h]`. DOS or the file system allocates the structure, never the program.

### How a Scan Works

```mermaid
sequenceDiagram
    participant P as Program
    participant D as dos.library
    participant F as File system
    P->>D: ObtainDirContextTags(name, fields)
    D->>D: Lock(name), memory pool
    P->>D: ExamineDir(ctx)
    D->>F: read the directory
    F-->>D: list of ExamineData
    D-->>P: first entry
    loop from memory
        P->>D: ExamineDir(ctx)
        D-->>P: next entry
    end
    P->>D: ExamineDir(ctx)
    D-->>P: NULL, IoErr() = 232
    P->>D: ReleaseDirContext(ctx)
    Note over P,D: frees all entries, unlocks
```

The timing shows the mechanism. With 800 files in a directory on `RAM:`, the first `ExamineDir()` took 1.8 to 2.9 ms, and all other calls together 0.2 to 0.5 ms `[Live, emulated]`. The file system had delivered the whole directory in the first step. The autodoc says that file systems "generally" do this, but may use several steps when memory is short, and that emulated scans may never do it.

Consequences:

- The list is a snapshot. Entries can be deleted or renamed by others before you reach them.
- A huge directory costs memory at once, not step by step.
- On a file system with packets only, DOS emulates the function with `ExAll()` or `ExNext()`. This works without a change in the program. FastFileSystem 53.2 went this way; 62 entries came back complete, but with the reference count 0 `[Live]`. The macro `EXD_IS_EMULATED()` reports it from 54.93 on; 53.158 does not set the bit.

### Ask Only for the Fields You Need

`EX_DataFields` is a mask. A field that was not requested has a harmless-looking default `[Live]`:

| Requested | Not requested, value found |
|---|---|
| only `EXF_TYPE` | `Name` is `"?"`, `FileSize` is −1 |
| only `EXF_NAME` | `Type` is 0xFE: neither `EXD_IS_FILE()` nor `EXD_IS_DIRECTORY()` is true |

`"?"` is a pattern character. A program that passes this name to a delete command by pattern would be in trouble, so test each new mask once.

Always give the mask. The default is the `EXF_ALL` of the V53 SDK, not that of V54 `[AutoDoc: dos.doc/ObtainDirContext]`.

### Is It Faster Than ExNext()?

Not always. Times of the second pass in one run `[Live, emulated]`:

| Directory | Entries | `ExNext()` loop | `ExamineDir()` loop |
|---|---|---|---|
| `RAM:` | 15 | 335 µs | 163 µs |
| `ENV:` | 40 | 351 µs | 211 µs |
| FFS (FastFileSystem) on a floppy image | 62 | about 2310 µs | about 1900 µs |
| SFS (SmartFilesystem), `C:` | 170 | 155 µs | 565 µs |
| SFS, `LIBS:` | 79 | 92 µs | 372 µs |

On SmartFilesystem 1.293 the old call was faster in every run, by a factor of 4 to 19 for `C:`. The reason was not examined. These are emulator times: `ExamineDir()` on `C:` took between 0.6 and 2.9 ms in different runs, so only the order counts. Correct data is the reason for the new functions, not speed.

## Links

Two kinds exist, and they behave differently at every point `[AutoDoc: dos.doc/MakeLink, ExamineDir]`:

| | Hard link | Soft link |
|---|---|---|
| Points to | the object | a path, stored as text |
| Resolved by | the file system | DOS, after `ERROR_IS_SOFT_LINK` from the file system |
| Other volume | no | yes |
| Can be broken | no | yes |
| Can form a loop | should be refused by the file system | yes |
| `EXD_IS_LINK()` in a scan | true | true |
| Second macro that is true | `EXD_IS_FILE()` or `EXD_IS_DIRECTORY()` | `EXD_IS_SOFTLINK()` |
| `ed->Link` | the name of the target, no path | the stored path |
| `FileSize` | size of the file; on `RAM:` −1 since ram-handler 54.24 | −1 |

Which file systems support them is listed in the [File System Catalog](filesystem_catalog.md).

A scan of a test directory on `RAM:` `[Live]`, ram-handler 53.172:

```text
'hard'   Type 00000101  LINK file  size 5   link 'file'
'loop'   Type 00000100  LINK soft  size -1  link 'RAM:d2'
'broken' Type 00000100  LINK soft  size -1  link 'RAM:d2/none'
'file'   Type 00000001  file       size 5   link ''
```

With ram-handler 54.24 (Update 2) the line for `hard` says size −1 `[Live]`. Its code fills in a size only for the plain file type, not for the type of a hard link `[RE]`. A program that adds up sizes must therefore expect −1 for a hard link too. `ExamineObjectTags()` with the name of the link describes the target, with its size `[Live]`; opening the link and calling `GetFileSize()` works too.

**Test for a link first.** The type of a soft link does not say what it points to. To find out, examine the target:

```c fragment
/* Excerpt: ed is a soft link; the scan was started with EX_SetCurrentDir.
   Requesters are off: the target volume may not be mounted. */
struct ExamineData *target = IDOS->ExamineObjectTags(
    EX_StringNameInput, ed->Name, TAG_DONE);
if (target == NULL)
    PrintBroken(ed->Name);                 /* 205, or the volume is absent */
else
    IDOS->FreeDosObject(DOS_EXAMINEDATA, target);
```

`ExamineObjectTags()` with a name resolves the link. In the test it returned the *target's* name, `file`, for the link `soft` `[Live]`. So the function cannot tell that a name is a link. Three ways do:

1. A scan of the parent directory, as above.
2. `LockTags(LK_Name, name, LK_ResolveSL, FALSE, TAG_DONE)` (tag from 53.117): fails with `ERROR_IS_SOFT_LINK` (233) if the last part is a soft link `[Live]`.
3. `EX_RawStringNameInput`, from 54.54 on. In 54.112 and 54.136 it returns the link itself; in 53.158 it fails with 116 `[Live]`.

`Delete()` and `Rename()` work on the soft link itself, everything else on the target. After `Delete("RAM:d2/soft")` the file `RAM:d2/file` was still there `[Live]`.

### Hard Links on RAM:

```c fragment
/* WRONG on FE Update 2: excerpt */
IDOS->MakeLink("RAM:link", (APTR)lock, LINK_HARD);
```

**Why it fails**: ram-handler 54.24 crashes here. For a name directly in the root, DOS passes no directory lock (0), and `FSCreateHardLink()` reads the volume from it without a test: a DSI (data storage interrupt) at address 0x0000000C, module offset 0x4644 `[RE]`. The handler is a [vector port](handlers_and_filesystems.md#way-2-vector-ports), so the crash hits the *calling program*. It dies with the lock of the file system in its hands, and in the test the guest answered no further job until it was restarted `[Live]`, emulated X5000. Versions 53.171 and 53.172 do not have this access `[RE]`.

**Right**: create hard links in a subdirectory. `RAM:d/link` worked with 54.24 on the emulated X5000 and Pegasos II `[Live]`.

### The Limit of 15 Is Not a Safety Net

The autodoc says that all DOS functions stop after 15 soft links in a path with `ERROR_TOO_MANY_LEVELS`. Observed `[Live]`:

| File system | Path with many soft links | Counter `LK_SoftLinks` |
|---|---|---|
| FastFileSystem 53.2 | 15 work, the 16th fails with 217 | correct, 3 of 3 |
| ram-handler 53.172, 54.24 | 60 work | wrong, 2 for a path with 3 links (54.24: 2 for 60 links); 0 for a chain of links that point to each other |

A recursive program must protect itself: do not enter links. If the user asks for it, enter a link once and compare the `ObjectID` or use `SameLock()` against the directories above.

## Complete Example: Size of a Directory Tree

The program adds up all files below a directory. It does not follow links, stops at Ctrl-C and reports every error. Interfaces come from `-lauto`. Note what is missing: there is no path buffer, so the recursion needs little stack.

```c
#include <dos/dos.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <stdio.h>

struct Totals {
    uint64 bytes;
    uint32 files, dirs, links;
};

/* Add up one directory level and all levels below. Returns 0 or an error. */
static int32 scan(CONST_STRPTR name, struct Totals *sum)
{
    struct ExamineData *ed;
    int32 error;

    /* EX_SetCurrentDir: the names found below are valid paths as they are */
    APTR ctx = IDOS->ObtainDirContextTags(
        EX_StringNameInput, name,
        EX_SetCurrentDir,   TRUE,
        EX_DataFields,      EXF_NAME | EXF_TYPE | EXF_SIZE,
        TAG_DONE);
    if (ctx == NULL)
        return IDOS->IoErr();

    for (;;) {
        ed = IDOS->ExamineDir(ctx);
        if (ed == NULL) {
            error = IDOS->IoErr();
            if (error == ERROR_NO_MORE_ENTRIES)
                error = 0;                      /* the normal end */
            break;
        }
        if (IDOS->CheckSignal(SIGBREAKF_CTRL_C)) {
            error = ERROR_BREAK;
            break;
        }
        if (EXD_IS_LINK(ed)) {                  /* first: a link is a file or */
            sum->links++;                       /* directory too; never enter */
        } else if (EXD_IS_DIRECTORY(ed)) {
            sum->dirs++;
            error = scan(ed->Name, sum);
            if (error != 0)
                break;
        } else if (EXD_IS_FILE(ed)) {
            sum->files++;
            sum->bytes += ed->FileSize;         /* -1 for everything but files */
        }
    }
    IDOS->ReleaseDirContext(ctx);               /* restores the current dir */
    return error;
}

int main(int argc, char **argv)
{
    CONST_STRPTR  path = argc > 1 ? argv[1] : "";
    struct Totals sum = { 0 };
    APTR  window = IDOS->SetProcWindow((APTR)-1);   /* no requesters */
    int32 error = scan(path, &sum);

    IDOS->SetProcWindow(window);
    if (error != 0) {
        IDOS->PrintFault(error, path);
        return RETURN_ERROR;
    }
    printf("%llu bytes in %lu files, %lu directories, %lu links\n",
           sum.bytes, sum.files, sum.dirs, sum.links);
    return RETURN_OK;
}
```

Run on the emulated X5000 `[Live]`:

```text
SYS:   894618696 bytes in 31087 files, 1485 directories, 0 links
RAM:   234357 bytes in 16 files, 3 directories, 1 links
```

`EX_SetCurrentDir` makes the scanned directory current, and `ReleaseDirContext()` restores the old one. That is why `scan(ed->Name)` works. It is also why the contexts must be released in reverse order, and by the same process that obtained them.

`ExamineDir(NULL)` is safe and leaves `IoErr()` alone. A failed `ObtainDirContextTags()` can therefore run into the loop and be handled at its end `[AutoDoc: dos.doc/ExamineDir]`.

### Files Instead of a Directory

The autodoc of `ObtainDirContext()` demands a directory. For a file on `RAM:` the function still succeeded, and the first `ExamineDir()` failed with `ERROR_OBJECT_WRONG_TYPE` (212) `[Live]`. The example handles both.

### Filtering, Keeping, Sorting

- `EX_MatchString` takes a pattern prepared by `ParsePatternNoCase()`. DOS then returns only matching entries; it still reads all.
- `EX_ResetContext` starts the same context again and keeps all options that you do not change, except `EX_SetCurrentDir`: give it again with each new source, otherwise the old current directory is restored and relative names fail `[AutoDoc: dos.doc/ObtainDirContext]`.
- An entry may be taken out of the internal list with `IExec->Remove()` and put into your own list. Then DOS does not reuse it, and you can sort the entries or change the directory at leisure. The memory still belongs to the context.

Without `Remove()` an entry may be reused by the next call `[AutoDoc: dos.doc/ExamineDir]`.

**Changing the directory during the scan.** Deleting each of 800 files as soon as it was returned worked on `RAM:` `[Live]`. The autodoc calls it unwise, because it depends on the snapshot. Collect first, then change.

## Paths

| You have | You want | Function |
|---|---|---|
| lock, file handle | path for display | `NameFromLock()`, `NameFromFH()` |
| lock, file handle | path to use again | `DevNameFromLock()`, `DevNameFromFH()` with `DN_FULLPATH` |
| path + name | joined path | `AddPart()` |
| path | last part, directory part | `FilePart()`, `PathPart()` |
| name of an assign | all its directories | `GetDeviceProcFlags()` in a loop |
| path | parent directory and last name | `ResolvePath()`, from 53.137, rarely needed |

`[AutoDoc: dos.doc]`

For the same lock the two families returned `System_Rec:C` and `ADH0:C` `[Live]`. Volume names can occur twice, device names cannot.

### Multi-Assigns Hide Entries

`LIBS:` of the test system consists of two directories, `ADH0:Libs` and `ADH0:MUI/Libs` `[Live]`. Functions treat this differently:

| Call | Looks into |
|---|---|
| `Open("LIBS:x")`, `Lock("LIBS:x")` | both, in order: `muimaster.library` was found in the second |
| `Lock("LIBS:")`, scan of `"LIBS:"` | **only the first**: 79 entries, all from `ADH0:Libs` |
| `MatchFirst("LIBS:mui#?")` | only the first: nothing found. With `ADO_Flags, APF_MultiAssigns` for `AllocDosObjectTags()` all parts, three matches |
| `Rename()`, `MakeLink()` | only the first `[AutoDoc: dos.doc/MakeLink]` |

A program that lists plug-ins in an assign must walk through all parts. This program prints them. It links with `-lauto`.

```c
#include <dos/dos.h>
#include <dos/dosextens.h>
#include <proto/dos.h>
#include <stdio.h>

int main(int argc, char **argv)
{
    CONST_STRPTR   name = argc > 1 ? argv[1] : "LIBS:";
    struct DevProc *dp = NULL;
    TEXT  path[MAX_DOS_PATH + 1];
    BOOL  more;

    do {
        /* Passing dp back frees it, also when the result is NULL. */
        dp = IDOS->GetDeviceProcFlags(name, dp, LDF_ASSIGNS);
        if (dp == NULL) {
            printf("%s: error %ld\n", name, IDOS->IoErr());
            return RETURN_WARN;
        }
        more = (dp->dvp_Flags & DVPF_MULTIASSIGN) != 0;
        if (IDOS->DevNameFromLock(dp->dvp_Lock, path, sizeof(path), DN_FULLPATH))
            printf("%s\n", path);
    } while (more);
    IDOS->FreeDeviceProc(dp);
    return RETURN_OK;
}
```

## Notification

`StartNotify()` tells a program that a file or directory has changed, without polling. The request names a path, and the path does not have to exist yet. A request for `RAM:nodir/sub/f` was accepted before any of the three existed, and it fired when the file was created `[Live]`.

What is new since 3.x: from 52.33 on, dos.library has a notification service of its own, the process `dos_filedir_notify`. It takes over when a file system refuses a request `[AutoDoc: dos.doc/StartNotify]`. On the test system this was the normal case. The flag `NRF_DOS_NOTIFY_ONLY`, which DOS sets if it handles the request itself, was set for `RAM:`, `ENV:` and SFS, with 54.112 for NGFS too; only FFS served requests itself `[Live]`.

This service sees changes that go through dos.library on this machine `[AutoDoc: "local file and directory notification"]`. A change by another computer on a network volume, or by a program that writes to the block device, is invisible to it `[Inferred]`.

The way of a change through this service `[RE]` `[Live]`; a file system that serves requests itself, like FFS, does not take part in it:

```mermaid
sequenceDiagram
    participant C as changing program
    participant D as dos.library
    participant N as dos_filedir_notify
    participant W as watching program
    W->>D: StartNotify()
    C->>D: Open(), Write()
    Note over D: no notification
    C->>D: Close() after a change
    D--)N: message about the change
    D-->>C: returns, the program goes on
    N->>N: compare with the names of all requests
    alt NRF_SEND_SIGNAL
        N--)W: signal
    else NRF_SEND_MESSAGE
        N--)W: message
        W-->>N: ReplyMsg()
    else NRF_CALL_HOOK
        N->>N: call the hook
        Note over N: the hook runs here.<br/>Until it returns,<br/>nobody else is notified
    end
```

### What Triggers It

Measured on `RAM:`, for a request on the file and one on its directory; the result was the same for both `[Live]`:

| Event | Signal |
|---|---|
| `Open()` as new file, `Write()` | no |
| `Close()` after a change | **yes** |
| open and close without a change | no |
| comment, protection bits | yes |
| rename away, rename back, delete | yes |
| change in a subdirectory | no |

So a long download is reported once, at its end. The delay between `Close()` and the signal was mostly 0.25 to 0.3 ms, to the call of a hook 0.15 to 0.25 ms `[Live, emulated]`.

### Which Method

| Method | Good for | Mind |
|---|---|---|
| `NRF_SEND_SIGNAL` | a program with one event loop | several changes can become one signal; no information on what changed |
| `NRF_SEND_MESSAGE` | several requests at one port | reply to each message that you took from the port, before `EndNotify()`; that call replies to those still queued |
| `NRF_CALL_HOOK` | to learn name and kind of the change | runs in the process `dos_filedir_notify`, not in yours |

With a hook on a directory the calls were, in order `[Live]`:

```text
new file:       action 0 (add)     'new'
written again:  action 0 (add)     'new'
renamed:        action 2 (delete)  'new',   action 0 (add) 'new2'
comment:        action 1 (change)  'new2'
deleted:        action 2 (delete)  'new2'
```

Opening an existing file with `MODE_NEWFILE` reports "add", not "change". A program that counts files must check its own list.

The hook holds up the notification service for everybody. Copy the name into a message for your own process and return.

### Example: Watch One File

```c
#include <dos/dos.h>
#include <dos/dostags.h>
#include <dos/notify.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <stdio.h>

static void report(CONST_STRPTR name)
{
    struct ExamineData *ed = IDOS->ExamineObjectTags(
        EX_StringNameInput, name, TAG_DONE);

    if (ed != NULL) {
        printf("%s: %lld bytes\n", name, ed->FileSize);
        IDOS->FreeDosObject(DOS_EXAMINEDATA, ed);
    } else {
        printf("%s: gone, error %ld\n", name, IDOS->IoErr());
    }
    fflush(stdout);
}

int main(int argc, char **argv)
{
    CONST_STRPTR name = argc > 1 ? argv[1] : "RAM:T/watched";
    int    rc = RETURN_FAIL;
    int8   bit = IExec->AllocSignal(-1);

    if (bit == -1)
        return rc;

    struct NotifyRequest *nr = IDOS->AllocDosObjectTags(DOS_NOTIFYREQUEST,
        ADO_NotifyName,         name,
        ADO_NotifyMethod,       NRF_SEND_SIGNAL,
        ADO_NotifyTask,         IExec->FindTask(NULL),
        ADO_NotifySignalNumber, bit,
        TAG_DONE);

    if (nr != NULL) {
        if (IDOS->StartNotify(nr)) {
            uint32 got;
            printf("watching %s (%s)\n", nr->nr_FullName,
                   (nr->nr_Flags & NRF_DOS_NOTIFY_ONLY) ? "dos.library"
                                                        : "file system");
            fflush(stdout);
            do {
                got = IExec->Wait((1UL << bit) | SIGBREAKF_CTRL_C);
                if (got & (1UL << bit))
                    report(name);        /* one signal can stand for many changes */
            } while (!(got & SIGBREAKF_CTRL_C));
            IDOS->EndNotify(nr);
            rc = RETURN_OK;
        } else {
            IDOS->PrintFault(IDOS->IoErr(), name);
        }
        IDOS->FreeDosObject(DOS_NOTIFYREQUEST, nr);
    }
    IExec->FreeSignal(bit);
    return rc;
}
```

Links with `-lauto`. Run with a script that created, extended and deleted the file `[Live]`:

```text
watching RAM:T/watched (dos.library)
RAM:T/watched: 6 bytes
RAM:T/watched: 12 bytes
RAM:T/watched: gone, error 205
```

For variables in `ENV:` use `NotifyVar()`. Its hook runs in the process that changes the variable. It reacted to `SetVar()`, `DeleteVar()` and the command `SetEnv`, but **not** to `Echo >ENV:name` `[Live]`: that is a file operation and bypasses the variable functions.

## When to Use What

| Task | Use |
|---|---|
| size, date or type of one known object | `ExamineObjectTags()` |
| size of an open file | `GetFileSize()` |
| does it exist? | `Lock()`, with requesters off |
| list a directory | `ObtainDirContextTags()` and `ExamineDir()` |
| pattern given by the user, over several levels | `MatchFirst()`, `MatchNext()` |
| react to a change | `StartNotify()`, then examine again |

`MatchFirst()` still fills the old `FileInfoBlock` before 54.70: `ap_ExData` was `NULL` in 53.158, and set in 54.112 and 54.136 `[Live]`. Use the macros `AP_GET_NAME()` and `AP_GET_SIZE()`; with old versions their limits remain those of 3.x.

## Pitfalls

### 1. Treating NULL as the End

```c fragment
/* WRONG: excerpt */
while ((ed = IDOS->ExamineDir(ctx)) != NULL)
    Add(ed);
SaveCompleteList();
```

**Why it fails**: `NULL` also means a read error or a removed medium. The program stores half a list as the whole one; a backup or synchronization tool then deletes the rest.

**Right**: only `IoErr() == ERROR_NO_MORE_ENTRIES` is the end. Read it before `ReleaseDirContext()` if any other DOS call lies between.

### 2. Freeing an Entry

**Wrong**: `FreeDosObject(DOS_EXAMINEDATA, ed)` for an entry from `ExamineDir()`.

**Why it fails**: the entry is still in the list of the context and is freed again by `ReleaseDirContext()`.

**Right**: free only what came from `ExamineObjectTags()`.

### 3. Protection Bits the Wrong Way Round

**Wrong**: `if (ed->Protection & EXDF_OTR_READ)` and `if (ed->Protection & EXDF_NO_READ)` read the same way.

**Why it fails**: the four bits for the owner are inverted, 1 means "forbidden", while the bits for group and others are 1 for "allowed". The V54 header renames the first group to `EXDF_NO_READ`, `EXDF_NO_WRITE`, `EXDF_NO_EXECUTE`, `EXDF_NO_DELETE` for this reason `[SDK: dos/dos.h, dos/obsolete.h]`.

**Right**: 0 is the default and means "everything allowed" to the owner.

### 4. Notification Without a First Look

**Wrong**: start the notification after reading the file.

**Why it fails**: a change between both steps is lost.

**Right**: `StartNotify()` first, then read, then wait. Or set `NRF_NOTIFY_INITIAL`.

### 5. Modifying the Request

**Wrong**: reuse the `NotifyRequest` for the next name while it is active, or free it without `EndNotify()`.

**Why it fails**: DOS keeps the pointer, not a copy. The structure and your signal number must live until `EndNotify()`.

## What 3.x and Linux Programmers Get Wrong

- **3.x**: no alignment of `FileInfoBlock`, no `Lock()` before a scan, and no copying of the structure for a recursion. Old habits here only add code.
- **3.x**: sizes of directories and soft links are −1, not 0. Adding up `FileSize` without a test gives a wrong sum.
- **Linux**: there are no entries `.` and `..`. `stat()` corresponds to `ExamineObjectTags()`; there is no exact `lstat()` before 54.54.
- **Linux**: names are case-insensitive on all tested file systems. `Rename("bar", "BaR")` is legal and useful.
- **Linux**: notification is per path, as with `inotify`, but it has no queue with the signal method, and it does not descend into subdirectories.

## What Is Not Known

- Why `ExNext()` is faster on SmartFilesystem, and whether this holds on real hardware.
- How network file systems for OS 4 answer a notification request; none was available.
- Behavior of a directory with more entries than fit into memory.

## References

- SDK 54.25: `dos/dos.h`, `dos/notify.h`, `dos/dostags.h`, `dos/dosextens.h`, `dos/anchorpath.h`, `dos/obsolete.h`
- AutoDocs: `dos.doc` (`ObtainDirContext`, `ExamineDir`, `ExamineObject`, `MakeLink`, `LockTagList`, `ResolvePath`, `GetDeviceProcFlags`, `StartNotify`, `NotifyVar`, `MatchFirst`)
- Guest runs: scans, links, notification on `RAM:`, `ENV:`, SFS and an FFS floppy image; all examples `[Live]`

## See Also

- [dos.library Overview](dos_overview.md)
- [Handlers and File Systems](handlers_and_filesystems.md)
- [File System Catalog](filesystem_catalog.md)
- [AmigaOS 4 for 3.x Programmers](../00_overview/os4_for_3x_programmers.md)
