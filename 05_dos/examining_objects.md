[← Home](../README.md) · [DOS](README.md)

# Examining Objects — ExamineData, Directory Scans, Links, Paths

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; `ExamineObject()` and `ExamineDir()` need dos.library 51.104. Differences between 53.158 and 54.112 are marked

## Overview

To *examine* an object means to ask the file system what it knows about a file or directory without opening it: name, size, date, protection bits, comment, and whether it is a file, a directory or a link. A program needs this whenever it lists a drawer, shows the size of a file, searches for plug-ins or copies a directory tree. The functions belong to dos.library and are called through `IDOS`.

Reading a directory is easier on OS 4 than on 3.x: one call opens a *directory context*, one call returns the next entry, one call frees everything. The old functions still exist, but their structures cannot hold long names or big files.

The hard part is to interpret what comes back. An entry may be a file or only a link to one. The string may be a name or a whole path. And between the moment the entry was read and the moment you use it, somebody may have deleted it.

Links are the most common way to get it wrong. Scan `RAM:d2` after somebody has put a link into it that points to `RAM:d2` itself. The path `RAM:d2/loop/loop/loop/…` is valid at any depth; sixty steps were tried. A recursive scan that enters it never ends, and on this file system dos.library does not stop it.[^loop]

You should know what a lock and `IoErr()` are; the [dos.library Overview](dos_overview.md) explains both. How to be told when a file changes is the subject of [File Notification](file_notification.md).

---

## Basic Use

Ask for one object by its name:

```c fragment
struct ExamineData *ed = IDOS->ExamineObjectTags(
    EX_StringNameInput, "S:Startup-Sequence", TAG_DONE);

if (ed != NULL) {
    if (EXD_IS_FILE(ed))
        printf("%s: %lld bytes\n", ed->Name, ed->FileSize);
    IDOS->FreeDosObject(DOS_EXAMINEDATA, ed);
}
```

List a directory:

```c fragment
struct ExamineData *ed;
APTR ctx = IDOS->ObtainDirContextTags(
    EX_StringNameInput, "SYS:",
    EX_DataFields,      EXF_NAME | EXF_TYPE,     /* what we want to know */
    TAG_DONE);

if (ctx != NULL) {
    while ((ed = IDOS->ExamineDir(ctx)) != NULL)
        printf("%s\n", ed->Name);                /* belongs to the context */
    if (IDOS->IoErr() != ERROR_NO_MORE_ENTRIES)
        IDOS->PrintFault(IDOS->IoErr(), "SYS:"); /* the list is incomplete */
    IDOS->ReleaseDirContext(ctx);
}
```

`NULL` ends the loop in both cases, at the end of the directory and after an error, and only `IoErr()` tells them apart. A [complete program](#complete-example-size-of-a-directory-tree) that walks through a whole tree follows below.

### Which Function for Which Purpose?

| Task | Use |
|---|---|
| size, date or type of one known object | `ExamineObjectTags()` |
| size of an open file | `GetFileSize()` |
| does it exist? | `Lock()`, with requesters off |
| list a directory | `ObtainDirContextTags()` and `ExamineDir()` |
| pattern given by the user, over several levels | `MatchFirst()`, `MatchNext()` |
| all directories behind an assign such as `LIBS:` | `GetDeviceProcFlags()`, see [Multi-Assigns Hide Entries](#multi-assigns-hide-entries) |
| react to a change | `StartNotify()`, then examine again, see [File Notification](file_notification.md) |

---

## The Functions and Their Result

| 3.x | OS 4 | For |
|---|---|---|
| `Examine()`, `ExamineFH()` | `ExamineObjectTags()` | one object, by name, lock or file handle |
| `ExNext()`, `ExAll()`, `ExAllEnd()` | `ObtainDirContextTags()`, `ExamineDir()`, `ReleaseDirContext()` | all entries of a directory |

The old structures end at 107 characters for a name, 79 for a comment and 32 bits for a size. The new one has pointers to strings and an `int64`, and DOS or the file system allocates it, never the program:[^structure]

```c sdk=dos/dos.h
struct  ExamineData
{
    struct MinNode   EXDnode;     /* MinList node.                           */
    uint32           EXDinfo;     /* General purpose user data.     [Note 0] */
    uint32           EXDinfo2;    /* General purpose user data 2.   [Note 0] */

    /* Private members exclusively for the FS & DOS, never change these.     */
    APTR             FSPrivate;   /* FILESYSTEM ONLY - Private usage.        */
    APTR             DOSPrivate;  /* DOSLIB ONLY - Private context.          */
                                  /*                                         */
    /* The following are public fields.                                      */
    uint32           StructSize;  /* (RO) Full size of the structure.        */
    uint32           Type;        /* Entry type; use EXD_IS_ macros below.   */
    int64            FileSize;    /* Size of a file, otherwise set to -1LL.  */
    struct DateStamp Date;        /* Days, Mins, Ticks.                      */
    uint32           RefCount;    /* Object hardlink references.    [Note 1] */
    uint64           ObjectID;    /* Unique object identifier.      [Note 2] */
    STRPTR           Name;        /* (RO) Object name string.                */
    uint32           NameSize;    /* (RO) Allocated size of the name buffer. */
    STRPTR           Comment;     /* (RO) Comment string for Files and Dirs. */
    uint32           CommentSize; /* (RO) Allocated size of comment buffer.  */
    STRPTR           Link;        /* (RO) Target name for links.    [Note 3] */
    uint32           LinkSize;    /* (RO) Allocated size of target buffer.   */
    uint32           Protection;  /* Protection status bitmask.              */
    uint32           OwnerUID;    /* User info.  [Note 4]                    */
    uint32           OwnerGID;    /* Group info. [Note 4]                    */
    uint32           Reserved2;   /* DOS reserved field.                     */
    uint32           Reserved3;   /* DOS reserved field.                     */
    uint32           Reserved4;   /* DOS reserved field.                     */
};
```

The fields that a program reads:

| Field | Type | Content |
|---|---|---|
| `Type` | `uint32` | test it with the macros `EXD_IS_LINK()`, `EXD_IS_SOFTLINK()`, `EXD_IS_DIRECTORY()` and `EXD_IS_FILE()`; [links first](#links) |
| `FileSize` | `int64` | size of a file, otherwise −1 |
| `Date` | `struct DateStamp` | time of the last change: days, minutes and ticks, see [File Dates](#file-dates) |
| `RefCount` | `uint32` | references by hard links: 1 if there is no other, 2 for one additional link; 0 if the file system does not count |
| `ObjectID` | `uint64` | identifies the object |
| `Name`, `Comment` | `STRPTR` | read-only strings |
| `Link` | `STRPTR` | target of a link, see [Links](#links) |
| `Protection` | `uint32` | bit mask; the bits of the owner are [inverted](#3-the-inverted-bits-protection-the-wrong-way-round) |
| `OwnerUID`, `OwnerGID` | `uint32` | user and group |
| `EXDinfo`, `EXDinfo2` | `uint32` | free for your own use |

### File Dates

A `struct DateStamp` has three `int32` fields: `ds_Days` counts the days since 1 January 1978, `ds_Minute` the minutes since midnight, and `ds_Tick` the ticks within the minute. A *tick* is 1/50 s (`TICKS_PER_SECOND` in `dos/dos.h`), on every machine and whatever the display does. Two calls turn the stamp into something useful:[^dates]

```c fragment
/* Excerpt: ed is a struct ExamineData * with EXF_DATE requested */
uint32 seconds = IDOS->DateStampToSeconds(&ed->Date);   /* since 1.1.1978 */

char day[LEN_DATSTRING], date[LEN_DATSTRING], time[LEN_DATSTRING];
struct DateTime dt = { 0 };                 /* <dos/datetime.h> */
dt.dat_Stamp   = ed->Date;
dt.dat_Format  = FORMAT_ISO;                /* 2026-12-24; FORMAT_DEF: as the user set it */
dt.dat_StrDay  = day;
dt.dat_StrDate = date;
dt.dat_StrTime = time;
if (IDOS->DateToStr(&dt))
    printf("%s %s %s\n", day, date, time);
```

`DateStampToSeconds()` (V50) gives the seconds since 1978 that [utility.library](../11_libraries/utility_library.md) converts with `Amiga2Date()`, and that differ from Unix time by the eight years between 1970 and 1978. `CompareDates()` compares two stamps directly, and `IDOS->DateStamp()` fills one with the current time. The header and the autodoc do not say in which time zone a file system stores the stamp; not tested here.

### How a Scan Works

The first `ExamineDir()` lets the file system deliver the directory, and the later calls only walk through a list in memory:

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

---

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
        if (IDOS->CheckSignal(SIGBREAKF_CTRL_C)) {  /* Ctrl-C only sets a bit: ask */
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

Ctrl-C does not end a program on AmigaOS. It sets a signal bit of the process, and the program must look at it; `CheckSignal()` does that without waiting, see [Messages and Signals](../03_exec/messages_and_signals.md).

`EX_SetCurrentDir` makes the scanned directory current, and `ReleaseDirContext()` restores the old one. That is why `scan(ed->Name)` works. It is also why the contexts must be released in reverse order, and by the same process that obtained them.

`ExamineDir(NULL)` is safe and leaves `IoErr()` alone, so a failed `ObtainDirContextTags()` can run into the loop and be handled at its end. The function demands a directory, but do not rely on it to refuse a file. For a file on `RAM:` it succeeded, and only the first `ExamineDir()` failed, with `ERROR_OBJECT_WRONG_TYPE` (212). The example handles both.

---

## Filtering, Keeping, Sorting

`EX_MatchString` takes a pattern prepared by `ParsePatternNoCase()`. DOS then returns only matching entries, though it still reads all. The prepared form needs a buffer of twice the length of the pattern plus 2 bytes, and it must stay valid as long as the context is used:[^match]

```c fragment
/* Excerpt: only the icons of a directory */
CONST_STRPTR pattern = "#?.info";                /* 7 characters */
char buffer[2 * 7 + 2];                          /* twice the length, plus 2 */

if (IDOS->ParsePatternNoCase(pattern, buffer, sizeof(buffer)) >= 0)
    ctx = IDOS->ObtainDirContextTags(EX_StringNameInput, "SYS:",
                                     EX_MatchString,     buffer,
                                     EX_DataFields,      EXF_NAME | EXF_TYPE,
                                     TAG_DONE);
```

The result of `ParsePatternNoCase()` is 1 if the string contains wildcards, 0 if not, and −1 if the buffer was too small. The pattern characters are listed [below](#patterns-over-several-levels-matchfirst).

`EX_ResetContext` starts the same context again and keeps all options that you do not change, with one exception. Give `EX_SetCurrentDir` again with each new source, otherwise the old current directory is restored and relative names fail.

An entry may be reused by the next call. To keep it, take it out of the internal list with `IExec->Remove()` and put it into your own; then you can sort the entries or change the directory at leisure. The memory still belongs to the context.[^keep]

Deleting each of 800 files as soon as it was returned worked on `RAM:`, but only thanks to the snapshot, and the autodoc calls it unwise. Collect first, then change.

---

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

The second row of the table, who resolves the link, decides most of the others. A soft link costs a round trip back to DOS, and its target may be on another volume:

```mermaid
sequenceDiagram
    participant P as Program
    participant D as dos.library
    participant F as File system<br/>of the link
    participant T as File system<br/>of the target
    Note over P,T: hard link
    P->>D: Open() with the name of the link
    D->>F: open
    F->>F: resolves the link itself
    F-->>D: file handle of the object
    D-->>P: file handle
    Note over P,T: soft link
    P->>D: Open() with the name of the link
    D->>F: open
    F-->>D: ERROR_IS_SOFT_LINK
    D->>D: take the stored path
    D->>T: open the stored path
    T-->>D: file handle, or an error if the link is broken
    D-->>P: result
```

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

---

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

On an installation with MUI (Magic User Interface, a GUI toolkit that is separate from the system's own ReAction classes), `LIBS:` can consist of two directories, `ADH0:Libs` and `ADH0:MUI/Libs`. `Open("LIBS:x")` and `Lock("LIBS:x")` look into both, in order, so a program finds `muimaster.library` in the second. But `Lock("LIBS:")`, or a scan of `"LIBS:"`, sees **only the first**: 79 entries, all from `ADH0:Libs`. `Rename()` and `MakeLink()` use only the first as well.

Which call reaches which part of the assign:

```mermaid
flowchart LR
    O["Open() and Lock()<br/>of a name inside LIBS:"] --> A1
    O -->|"not found in the first"| A2
    L["Lock() of LIBS: itself, a scan,<br/>Rename(), MakeLink()"] --> A1
    M["MatchFirst() with<br/>APF_MultiAssigns"] --> A1
    M --> A2
    G["GetDeviceProcFlags()<br/>in a loop"] --> A1
    G --> A2
    subgraph ASSIGN["LIBS: as a multi-assign"]
        A1["first part<br/>ADH0:Libs"]
        A2["second part<br/>ADH0:MUI/Libs"]
    end
```

*Count the arrows into the second part: three kinds of calls reach it, and the plain directory functions are not among them.*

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

---

## Patterns Over Several Levels: MatchFirst()

A *pattern* is a name with wildcards. The characters are those of `ParsePattern()`:[^pattern]

| Pattern | Matches | Example |
|---|---|---|
| `?` | any single character | `data?.txt` |
| `#x` | the expression `x` zero or more times | `a#bc` matches `ac`, `abc`, `abbc` |
| `#?` | anything; the `*` of other systems | `#?.info` |
| `(a\|b)` | one of the alternatives | `#?.(c\|h)` |
| `~x` | everything that does not match `x` | `~(#?.info)` |
| `[abc]`, `[a-z]`, `[~a-z]` | one character of the set, of the range, not of the set | `file[0-9]` |
| `%` | the empty string | `(tmp\|%)file` |
| `'` | takes the special meaning from the next character | `'#'?` matches the name `#?` |
| `*` | the same as `#?`, **only** if the user has switched it on in the DOS preferences | |

For file names use the functions with `NoCase` in their name, `ParsePatternNoCase()` and `MatchPatternNoCase()`, since names do not distinguish upper and lower case. The Shell does not expand patterns; each command does, with the functions of this section.

`MatchFirst()` finds the first object that matches a pattern such as `Work:#?/#?.c`, and `MatchNext()` the following ones. The pattern may stand in several parts of the path. Both return 0 for success and otherwise an error code, `ERROR_NO_MORE_ENTRIES` at the end; `MatchEnd()` frees everything, also after an error. You pass the pattern as it is: `MatchFirst()` parses it itself.

The state of the search is a `struct AnchorPath`, and it must come from `AllocDosObjectTags()`. `ADO_Strlen` asks for a buffer in which DOS builds the full path of each match, and `ADO_Mask` names the signals that shall break the search. The program below prints every match with its size. It links with `-lauto`; it compiles and was not run.

```c
#include <dos/anchorpath.h>
#include <dos/dos.h>
#include <dos/dostags.h>
#include <proto/dos.h>
#include <stdio.h>

int main(int argc, char **argv)
{
    CONST_STRPTR pattern = argc > 1 ? argv[1] : "SYS:#?/#?.info";
    int rc = RETURN_OK;

    struct AnchorPath *ap = IDOS->AllocDosObjectTags(DOS_ANCHORPATH,
        ADO_Strlen, MAX_DOS_PATH + 1,       /* room for the full path */
        ADO_Mask,   SIGBREAKF_CTRL_C,       /* Ctrl-C ends the search */
        TAG_DONE);
    if (ap == NULL) {
        IDOS->PrintFault(IDOS->IoErr(), "anchor");
        return RETURN_FAIL;
    }

    int32 error = IDOS->MatchFirst(pattern, ap);    /* 0 is success here */
    while (error == 0) {
        if (AP_IS_FILE(ap))
            printf("%10lld  %s\n", (long long)AP_GET_SIZE(ap), ap->ap_Buffer);
        else
            printf("       dir  %s\n", ap->ap_Buffer);
        error = IDOS->MatchNext(ap);
    }
    IDOS->MatchEnd(ap);                     /* always, also after an error */

    if (error != ERROR_NO_MORE_ENTRIES) {   /* the normal end */
        IDOS->PrintFault(error, pattern);   /* ERROR_BREAK after Ctrl-C */
        rc = RETURN_ERROR;
    }
    IDOS->FreeDosObject(DOS_ANCHORPATH, ap);
    return rc;
}
```

`ap_Buffer` holds the path for showing it to the user. To *work* on a match, the autodoc recommends the other way: make `ap->ap_Current->an_Lock` the current directory with `SetCurrentDir()`, use the plain name from `AP_GET_NAME(ap)`, and set the old directory again. That hits the right object even when two volumes have the same name.

`MatchFirst()` does not descend into directories by itself; it visits what the pattern names. Setting `APF_DODIR` in `ap_Flags` after a match that is a directory makes the next `MatchNext()` enter it; for a plain recursive walk the [directory context](#complete-example-size-of-a-directory-tree) is simpler.

`MatchFirst()` still fills the old `FileInfoBlock` before 54.70: `ap_ExData` is `NULL` in 53.158, and set in 54.112 and 54.136. Use the macros `AP_GET_NAME()`, `AP_GET_SIZE()` and `AP_IS_FILE()`, which read whichever of the two exists; with old versions their limits remain those of 3.x, 107 characters for a name and 4 GiB for a size.

---

## When to Examine, and When Not

**Examine** when you need facts about an object, or when you show a list to the user.

**Do not examine** in these cases:

- *To test whether an operation will work.* Try the operation and read `IoErr()`. Between the test and the use the object can change.
- *To find a library, a class or a file by its known name.* `Open()` and `Lock()` search all directories of an assign; a scan does not.
- *To watch for changes.* Repeated scans read the whole directory each time. Use [File Notification](file_notification.md).
- *Under the lock of the DosList.* Every examination can lead to a file system, see [Inside dos.library](dos_internals.md#2-the-locked-question-dos-calls-under-the-doslist-lock).

---

## Best Practices

1. Always give `EX_DataFields`, with exactly the fields that you use.
2. Test for a link before you test for a file or directory.
3. Treat `ExamineDir()` returning `NULL` as the end only if `IoErr()` is `ERROR_NO_MORE_ENTRIES`.
4. Add up `FileSize` only for files, and expect −1 for links and directories.
5. Collect the names first, then delete or rename.
6. Do not enter links in a recursion.
7. Release contexts in the process that obtained them, nested ones with `EX_SetCurrentDir` in reverse order.
8. Switch requesters off while no user is watching.
9. Use `DevNameFromLock()` for a path that is stored, `NameFromLock()` for one that is shown.

---

## Pitfalls

### 1. The Half List: Treating NULL as the End

```c fragment
/* WRONG: excerpt */
while ((ed = IDOS->ExamineDir(ctx)) != NULL)
    Add(ed);
SaveCompleteList();
```

**Why it fails**: `NULL` also means a read error or a removed medium. The program stores half a list as the whole one; a backup or synchronization tool then deletes the rest.

```c fragment
/* RIGHT: excerpt */
while ((ed = IDOS->ExamineDir(ctx)) != NULL)
    Add(ed);
if (IDOS->IoErr() == ERROR_NO_MORE_ENTRIES)
    SaveCompleteList();
```

Read `IoErr()` before `ReleaseDirContext()` if any other DOS call lies between.

### 2. The Double Free: Freeing an Entry of a Context

```c fragment
/* WRONG: excerpt */
ed = IDOS->ExamineDir(ctx);
IDOS->FreeDosObject(DOS_EXAMINEDATA, ed);

/* RIGHT: the context owns its entries */
IDOS->ReleaseDirContext(ctx);
```

**Why it fails**: the entry is still in the list of the context and is freed again by `ReleaseDirContext()`. Free only what came from `ExamineObjectTags()`.

### 3. The Inverted Bits: Protection the Wrong Way Round

```c fragment
/* WRONG: excerpt. Both read as "may be read" */
if (ed->Protection & EXDF_OTR_READ)    /* others may read */
if (ed->Protection & EXDF_NO_READ)     /* the owner may NOT read */

/* RIGHT */
if (!(ed->Protection & EXDF_NO_READ))  /* the owner may read */
```

**Why it fails**: the four bits for the owner are inverted, 1 means "forbidden", while the bits for group and others are 1 for "allowed". The V54 header renames the first group to `EXDF_NO_READ`, `EXDF_NO_WRITE`, `EXDF_NO_EXECUTE`, `EXDF_NO_DELETE` for this reason. The value 0 is the default and means "everything allowed" to the owner.

### 4. The Endless Loop: Entering Links in a Recursion

```c fragment
/* WRONG: excerpt. True for a hard link to a directory too */
if (EXD_IS_DIRECTORY(ed))
    scan(ed->Name, sum);

/* RIGHT */
if (EXD_IS_LINK(ed))
    sum->links++;
else if (EXD_IS_DIRECTORY(ed))
    scan(ed->Name, sum);
```

**Why it fails**: a link can lead back to a directory above, and [DOS does not always stop it](#the-limit-of-15-soft-links).

### 5. The Missing Mask: Reading a Field You Did Not Request

`Name` is then `"?"`, a pattern character, and `FileSize` is −1. See [Ask Only for the Fields You Need](#ask-only-for-the-fields-you-need).

---

## Compared With Other Systems

| AmigaOS 4 | AmigaOS 3.x | Linux and POSIX | Where the comparison ends[^others] |
|---|---|---|---|
| `ExamineObjectTags()` | `Examine()` | `stat()` | there is no exact `lstat()` before 54.54 |
| `ObtainDirContextTags()`, `ExamineDir()`, `ReleaseDirContext()` | `ExNext()`, `ExAll()` | `opendir()`, `readdir()`, `closedir()` | one call delivers name, size, date and type; the entries `.` and `..` do not exist |
| `MatchFirst()`, `MatchNext()` | the same | `glob()` | the pattern is `#?`; `*` works only if the user has switched it on |
| `ObjectID` | none; `fib_DiskKey` is private to the file system and not always filled | inode number | |
| `DevNameFromLock()` | `NameFromLock()` | `realpath()` | |
| names ignore case | the same | names respect case; ext4 can switch that off for a directory | `Rename("bar", "BaR")` is legal and useful |

Names are case-insensitive on all file systems we tested.

Old 3.x habits mostly add code that is no longer needed: aligning a `FileInfoBlock`, calling `Lock()` before a scan, copying the structure for a recursion. One thing does need care. The size of a directory or soft link is −1, not 0, so adding up `FileSize` without a test gives a wrong sum.

---

## FAQ

**How do I test whether a file exists?** Call `Lock()` with requesters switched off, and `UnLock()` the result. To open the file afterward, call `Open()` at once and handle the error instead.

**Why does a scan of `LIBS:` miss a library that programs find?** The assign has several directories and the scan sees the first, see [Multi-Assigns Hide Entries](#multi-assigns-hide-entries).

**How do I get the size of a directory?** Add up its files, as the [example](#complete-example-size-of-a-directory-tree) does. `FileSize` of a directory is −1.

**Is the new way faster?** Not on every file system, see [Is It Faster Than `ExNext()`?](#is-it-faster-than-exnext)

---

## What Is Not Known

Why `ExNext()` is faster on SmartFilesystem, and whether this holds on real hardware. How a directory behaves that has more entries than fit into memory.

---

## References

- SDK 54.25: `dos/dos.h`, `dos/dostags.h`, `dos/dosextens.h`, `dos/anchorpath.h`, `dos/obsolete.h`
- AutoDocs: `dos.doc` (`ObtainDirContext`, `ExamineDir`, `ExamineObject`, `MakeLink`, `LockTagList`, `ResolvePath`, `GetDeviceProcFlags`, `MatchFirst`, `ParsePattern`, `DateStamp`, `DateToStr`)

## See Also

- [dos.library Overview](dos_overview.md)
- [File Notification](file_notification.md)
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
[^dates]: `dos.doc/DateStamp` for the three fields and the tick of 20 ms, `DateStampToSeconds` and `DateToStr`; `dos/datetime.h` for the formats and `LEN_DATSTRING`. The fragment was not run.
[^match]: `dos.doc/ObtainDirContext`, under `EX_MatchString`, and `dos.doc/ParsePatternNoCase` for the size of the buffer and the result. The fragment was not run.
[^pattern]: `dos.doc/ParsePattern` for the characters, `dos.doc/MatchFirst` and `dos/anchorpath.h` for the structure, the tags and the macros. Which versions set `ap_ExData` was read on running systems.
[^paths]: Functions from `dos.doc`; the two names were returned by the running system.
[^multi]: Observed on the running system, whose `LIBS:` has these two parts. `Rename()` and `MakeLink()`: `dos.doc/MakeLink`.
[^others]: For 3.x: [dos.library autodocs of 3.x](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node0138.html) (`Examine`, `ExNext`, `ExAll`, `MatchFirst`, `ParsePattern`, `NameFromLock`) and [*Rom Kernel Reference Manual: DOS*, Thomas Richter](https://ftp.fau.de/aminet/docs/misc/rkrm-dos.pdf), which covers `fib_DiskKey` and the missing entries `.` and `..`. For Linux and POSIX: [stat(2)](https://man7.org/linux/man-pages/man2/stat.2.html), [opendir(3)](https://man7.org/linux/man-pages/man3/opendir.3.html), [readdir(3)](https://man7.org/linux/man-pages/man3/readdir.3.html), [closedir(3)](https://man7.org/linux/man-pages/man3/closedir.3.html), [glob(3)](https://man7.org/linux/man-pages/man3/glob.3.html), [realpath(3)](https://man7.org/linux/man-pages/man3/realpath.3.html), [inode(7)](https://man7.org/linux/man-pages/man7/inode.7.html) and [ext4](https://docs.kernel.org/admin-guide/ext4.html) for names without regard to case.
