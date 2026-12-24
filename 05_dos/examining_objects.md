[← Home](../README.md) · [DOS](README.md)

# Examining Objects

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; `ExamineObject()` and `ExamineDir()` need dos.library 51.104. Differences between 53.158 and 54.112 are marked

Scan `RAM:d2` after somebody has put a link into it that points to `RAM:d2` itself. The path `RAM:d2/loop/loop/loop/…` is valid at any depth; sixty steps were tried. A recursive scan that enters it never ends, and on this file system dos.library does not stop it.[^loop]

Reading a directory is easier on OS 4 than on 3.x: one call opens a context, one call returns the next entry, one call frees everything. The hard part is to interpret what comes back. An entry may be a file or only a link to one. The string may be a name or a whole path. And between the moment the entry was read and the moment you use it, somebody may have deleted it.

## Two Functions Instead of Five

| 3.x | OS 4 | For |
|---|---|---|
| `Examine()`, `ExamineFH()` | `ExamineObjectTags()` | one object, by name, lock or file handle |
| `ExNext()`, `ExAll()`, `ExAllEnd()` | `ObtainDirContextTags()`, `ExamineDir()`, `ReleaseDirContext()` | all entries of a directory |

The old structures end at 107 characters for a name, 79 for a comment and 32 bits for a size. The new one has pointers to strings and an `int64`, and DOS or the file system allocates it, never the program:[^structure]

```c sdk=dos/dos.h
struct ExamineData
{
    struct MinNode   EXDnode;     /* MinList node.                           */
    uint32           EXDinfo;     /* General purpose user data.     [Note 0] */
```

```c sdk=dos/dos.h
    uint32           Type;        /* Entry type; use EXD_IS_ macros below.   */
```

The other public fields are `FileSize`, `Date`, `RefCount`, `ObjectID`, `Name`, `Comment`, `Link`, `Protection`, `OwnerUID` and `OwnerGID`.

### The First Call Reads Everything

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

Timing gives the mechanism away. With 800 files in a directory on `RAM:` of an emulated machine, the first `ExamineDir()` took 1.8 to 2.9 ms, and all other calls together 0.2 to 0.5 ms: the file system had delivered the whole directory in the first step.[^scan] The list you walk through is therefore a snapshot, and others can delete or rename entries before you reach them. It also means that a huge directory costs its memory at once. File systems "generally" work this way, says the autodoc, but they may use several steps when memory is short.

An old file system that knows only packets needs no change in your program, because DOS emulates the function with `ExAll()` or `ExNext()`. FastFileSystem 53.2 went this way; 62 entries came back complete, but with the reference count 0. The macro `EXD_IS_EMULATED()` reports the emulation from 54.93 on; 53.158 does not set the bit.

### Ask Only for the Fields You Need

`EX_DataFields` is a mask. A field that you did not request has a harmless-looking default:

| Requested | Not requested, value found |
|---|---|
| only `EXF_TYPE` | `Name` is `"?"`, `FileSize` is −1 |
| only `EXF_NAME` | `Type` is 0xFE: neither `EXD_IS_FILE()` nor `EXD_IS_DIRECTORY()` is true |

`"?"` is a pattern character. Pass this name to a command that deletes by pattern, and you are in trouble, so test each new mask once. Always give the mask, too: the default is the `EXF_ALL` of the V53 SDK, not that of V54.[^mask]

### Is It Faster Than `ExNext()`?

Not always. These are emulator times, from the second pass in one run:[^exnext]

| Directory | Entries | `ExNext()` loop | `ExamineDir()` loop |
|---|---|---|---|
| `RAM:` | 15 | 335 µs | 163 µs |
| `ENV:` | 40 | 351 µs | 211 µs |
| FFS (FastFileSystem) on a floppy image | 62 | about 2310 µs | about 1900 µs |
| SFS (SmartFilesystem), `C:` | 170 | 155 µs | 565 µs |
| SFS, `LIBS:` | 79 | 92 µs | 372 µs |

On SmartFilesystem 1.293 the old call won every time, by a factor of 4 to 19 for `C:`, for an unknown reason. Use the new functions because their data is correct, not because they are fast.

## Links

Two kinds exist, and they behave differently at every point:[^links]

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

The [File System Catalog](filesystem_catalog.md) says which file systems support them. In a scan of a test directory on `RAM:` (ram-handler 53.172) they look like this:

```text
'hard'   Type 00000101  LINK file  size 5   link 'file'
'loop'   Type 00000100  LINK soft  size -1  link 'RAM:d2'
'broken' Type 00000100  LINK soft  size -1  link 'RAM:d2/none'
'file'   Type 00000001  file       size 5   link ''
```

With ram-handler 54.24 (Update 2) the line for `hard` says size −1, because its code fills in a size only for the plain file type.[^hardsize] A program that adds up sizes must therefore expect −1 for a hard link too. To get the real size, call `ExamineObjectTags()` with the name of the link, which describes the target, or open the link and ask `GetFileSize()`.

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

`ExamineObjectTags()` with a name resolves the link so thoroughly that it returned the *target's* name, `file`, for the link `soft`. It cannot tell you that a name is a link. Three other ways can:

1. A scan of the parent directory, as above.
2. `LockTags(LK_Name, name, LK_ResolveSL, FALSE, TAG_DONE)` (tag from 53.117), which fails with `ERROR_IS_SOFT_LINK` (233) if the last part is a soft link.
3. `EX_RawStringNameInput`, from 54.54 on. In 54.112 and 54.136 it returns the link itself; in 53.158 it fails with 116.

`Delete()` and `Rename()` work on the soft link itself, everything else on the target. After `Delete("RAM:d2/soft")` the file `RAM:d2/file` was still there.

### Hard Links on RAM:

On Update 2, one line can take the file system down:

```c fragment
/* WRONG on FE Update 2: excerpt */
IDOS->MakeLink("RAM:link", (APTR)lock, LINK_HARD);
```

**Why it fails**: ram-handler 54.24 crashes here. For a name directly in the root, DOS passes no directory lock (0), and `FSCreateHardLink()` reads the volume from it without a test, which ends in a DSI (data storage interrupt) at address 0x0000000C. The handler is a [vector port](handlers_and_filesystems.md#way-2-vector-ports), so the crash hits the *calling program*. It dies with the lock of the file system in its hands, and in the test the system did no further work until it was restarted. Versions 53.171 and 53.172 do not have this access.[^hardcrash]

**Right**: create hard links in a subdirectory. `RAM:d/link` works with 54.24.

### The Limit of 15 Soft Links

The autodoc says that all DOS functions stop after 15 soft links in a path with `ERROR_TOO_MANY_LEVELS`. FFS keeps this promise. The RAM disk does not even count correctly:[^limit15]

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

Two results:[^example]

```text
SYS:   894618696 bytes in 31087 files, 1485 directories, 0 links
RAM:   234357 bytes in 16 files, 3 directories, 1 links
```

`EX_SetCurrentDir` makes the scanned directory current, and `ReleaseDirContext()` restores the old one. That is why `scan(ed->Name)` works. It is also why the contexts must be released in reverse order, and by the same process that obtained them.

`ExamineDir(NULL)` is safe and leaves `IoErr()` alone, so a failed `ObtainDirContextTags()` can run into the loop and be handled at its end. The function demands a directory, but do not rely on it to refuse a file. For a file on `RAM:` it succeeded, and only the first `ExamineDir()` failed, with `ERROR_OBJECT_WRONG_TYPE` (212). The example handles both.

### Filtering, Keeping, Sorting

`EX_MatchString` takes a pattern prepared by `ParsePatternNoCase()`. DOS then returns only matching entries, though it still reads all.

`EX_ResetContext` starts the same context again and keeps all options that you do not change, with one exception. Give `EX_SetCurrentDir` again with each new source, otherwise the old current directory is restored and relative names fail.

An entry may be reused by the next call. To keep it, take it out of the internal list with `IExec->Remove()` and put it into your own; then you can sort the entries or change the directory at leisure. The memory still belongs to the context.[^keep]

Deleting each of 800 files as soon as it was returned worked on `RAM:`, but only thanks to the snapshot, and the autodoc calls it unwise. Collect first, then change.

## Paths

| You have | You want | Function |
|---|---|---|
| lock, file handle | path for display | `NameFromLock()`, `NameFromFH()` |
| lock, file handle | path to use again | `DevNameFromLock()`, `DevNameFromFH()` with `DN_FULLPATH` |
| path + name | joined path | `AddPart()` |
| path | last part, directory part | `FilePart()`, `PathPart()` |
| name of an assign | all its directories | `GetDeviceProcFlags()` in a loop |
| path | parent directory and last name | `ResolvePath()`, from 53.137, rarely needed |

The first two rows look alike and are not. For the same lock the two families returned `System_Rec:C` and `ADH0:C`. Volume names can occur twice, device names cannot.[^paths]

### Multi-Assigns Hide Entries

On an installation with MUI, `LIBS:` can consist of two directories, `ADH0:Libs` and `ADH0:MUI/Libs`. `Open("LIBS:x")` and `Lock("LIBS:x")` look into both, in order, so a program finds `muimaster.library` in the second. But `Lock("LIBS:")`, or a scan of `"LIBS:"`, sees **only the first**: 79 entries, all from `ADH0:Libs`. `Rename()` and `MakeLink()` use only the first as well.

`MatchFirst("LIBS:mui#?")` finds nothing either, unless you pass `ADO_Flags, APF_MultiAssigns` to `AllocDosObjectTags()`; then it searches all parts, and three matches appear.[^multi]

A program that lists plug-ins in an assign must walk through all parts. This one prints them. It links with `-lauto`.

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

`StartNotify()` tells a program that a file or directory has changed, without polling. The request names a path, and the path does not have to exist yet. A request for `RAM:nodir/sub/f` was accepted before any of the three existed, and it fired when the file was created.

On 3.x this was the job of each file system. From 52.33 on, dos.library has a notification service of its own, the process `dos_filedir_notify`, which takes over when a file system refuses a request. This has become the normal case: `RAM:`, `ENV:` and SFS leave the work to DOS, with 54.112 NGFS too, and only FFS served requests itself. The flag `NRF_DOS_NOTIFY_ONLY` in the request tells you who does it.[^notify]

The service sees changes that go through dos.library on this machine. A change by another computer on a network volume, or by a program that writes to the block device, must stay invisible to it; that is our conclusion from the way it works:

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

### What Triggers a Notification

The same events trigger a request on the file and one on its directory:[^trigger]

| Event | Signal |
|---|---|
| `Open()` as new file, `Write()` | no |
| `Close()` after a change | **yes** |
| open and close without a change | no |
| comment, protection bits | yes |
| rename away, rename back, delete | yes |
| change in a subdirectory | no |

So a long download is reported once, at its end. The report itself is quick: the signal mostly came 0.25 to 0.3 ms after `Close()`, the call of a hook after 0.15 to 0.25 ms, in the emulator.

### Which Method

| Method | Good for | Mind |
|---|---|---|
| `NRF_SEND_SIGNAL` | a program with one event loop | several changes can become one signal; no information on what changed |
| `NRF_SEND_MESSAGE` | several requests at one port | reply to each message that you took from the port, before `EndNotify()`; that call replies to those still queued |
| `NRF_CALL_HOOK` | to learn name and kind of the change | runs in the process `dos_filedir_notify`, not in yours |

Only the hook tells you what happened, and it has its own idea of it. With a hook on a directory the calls were, in order:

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

It links with `-lauto`. With a script that creates, extends and deletes the file, it prints:

```text
watching RAM:T/watched (dos.library)
RAM:T/watched: 6 bytes
RAM:T/watched: 12 bytes
RAM:T/watched: gone, error 205
```

For variables in `ENV:` use `NotifyVar()`. Its hook runs in the process that changes the variable. It reacts to `SetVar()`, `DeleteVar()` and the command `SetEnv`, but **not** to `Echo >ENV:name`, which is a file operation and bypasses the variable functions.[^notifyvar]

## When to Use What

| Task | Use |
|---|---|
| size, date or type of one known object | `ExamineObjectTags()` |
| size of an open file | `GetFileSize()` |
| does it exist? | `Lock()`, with requesters off |
| list a directory | `ObtainDirContextTags()` and `ExamineDir()` |
| pattern given by the user, over several levels | `MatchFirst()`, `MatchNext()` |
| react to a change | `StartNotify()`, then examine again |

`MatchFirst()` still fills the old `FileInfoBlock` before 54.70: `ap_ExData` is `NULL` in 53.158, and set in 54.112 and 54.136. Use the macros `AP_GET_NAME()` and `AP_GET_SIZE()`; with old versions their limits remain those of 3.x.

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

**Why it fails**: the four bits for the owner are inverted, 1 means "forbidden", while the bits for group and others are 1 for "allowed". The V54 header renames the first group to `EXDF_NO_READ`, `EXDF_NO_WRITE`, `EXDF_NO_EXECUTE`, `EXDF_NO_DELETE` for this reason.

**Right**: 0 is the default and means "everything allowed" to the owner.

### 4. Notification Without a First Look

**Wrong**: start the notification after reading the file.

**Why it fails**: a change between both steps is lost.

**Right**: `StartNotify()` first, then read, then wait. Or set `NRF_NOTIFY_INITIAL`.

### 5. Modifying the Request

**Wrong**: reuse the `NotifyRequest` for the next name while it is active, or free it without `EndNotify()`.

**Why it fails**: DOS keeps the pointer, not a copy. The structure and your signal number must live until `EndNotify()`.

## What 3.x and Linux Programmers Get Wrong

Old 3.x habits mostly add code that is no longer needed: aligning a `FileInfoBlock`, calling `Lock()` before a scan, copying the structure for a recursion. One thing does need care. The size of a directory or soft link is −1, not 0, so adding up `FileSize` without a test gives a wrong sum.

A Linux programmer will miss the entries `.` and `..`, which do not exist here. `stat()` corresponds to `ExamineObjectTags()`; there is no exact `lstat()` before 54.54. Names are case-insensitive on all file systems we tested, and `Rename("bar", "BaR")` is legal and useful. Notification is per path, as with `inotify`, but with the signal method it has no queue, and it does not descend into subdirectories.

## What Is Not Known

Why `ExNext()` is faster on SmartFilesystem, and whether this holds on real hardware. How a particular network file system for OS 4 answers a notification request: the autodoc says that most of them do not support notification, and none was available for a test. How a directory behaves that has more entries than fit into memory.

## References

- SDK 54.25: `dos/dos.h`, `dos/notify.h`, `dos/dostags.h`, `dos/dosextens.h`, `dos/anchorpath.h`, `dos/obsolete.h`
- AutoDocs: `dos.doc` (`ObtainDirContext`, `ExamineDir`, `ExamineObject`, `MakeLink`, `LockTagList`, `ResolvePath`, `GetDeviceProcFlags`, `StartNotify`, `NotifyVar`, `MatchFirst`)

## See Also

- [dos.library Overview](dos_overview.md)
- [Handlers and File Systems](handlers_and_filesystems.md)
- [File System Catalog](filesystem_catalog.md)
- [AmigaOS 4 for 3.x Programmers](../00_overview/os4_for_3x_programmers.md)

[^loop]: Tried with ram-handler 53.172 and 54.24. All observations in this article come from the emulated AmigaOne X5000 with dos.library 53.158; where 54.112 or 54.24 is named, that version was run too, on the emulated X5000 and in part on the emulated Pegasos II.
[^structure]: `dos/dos.h`; the old limits from `dos.obsolete.doc/OBSOLETEExamine`.
[^scan]: Times measured on the emulated X5000. The behavior of file systems is described in `dos.doc/ExamineDir`, which adds that emulated scans may never deliver everything in one step.
[^mask]: Defaults observed on the running system; the default mask from `dos.doc/ObtainDirContext`.
[^exnext]: Emulated X5000, dos.library 53.158. `ExamineDir()` on `C:` took between 0.6 and 2.9 ms in different runs, so only the order counts.
[^links]: `dos.doc/MakeLink` and `ExamineDir`; the entries for `FileSize` and the scan below were observed on the running system.
[^hardsize]: Seen on the running system and in the disassembly of ram-handler 54.24. The three ways to detect a link, and the results of `Delete()`, were tried as well.
[^hardcrash]: Disassembly of ram-handler 53.171, 53.172 and 54.24 (module offset 0x4644). The crash was observed on the emulated X5000; the right way was run on the emulated X5000 and Pegasos II.
[^limit15]: `dos.doc` for the promise; the table is measured with the versions named in it.
[^example]: Run on the emulated X5000.
[^keep]: This section: `dos.doc/ObtainDirContext` and `ExamineDir`; deleting during the scan was tried.
[^paths]: Functions from `dos.doc`; the two names were returned by the running system.
[^multi]: Observed on the running system, whose `LIBS:` has these two parts. `Rename()` and `MakeLink()`: `dos.doc/MakeLink`.
[^notify]: `dos.doc/StartNotify`, which calls the service "local file and directory notification". Who serves which file system was read from the flag on running systems. The diagram follows the disassembly of dos.library; a file system that serves requests itself, like FFS, does not take part in it.
[^trigger]: Measured on `RAM:` with the signal and the hook method.
[^notifyvar]: The process that runs the hook: `dos.doc/NotifyVar`. The four ways to change a variable were tried.
