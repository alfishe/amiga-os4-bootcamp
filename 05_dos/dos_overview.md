[← Home](../README.md) · [DOS](README.md)

# dos.library Overview — Objects, 64 Bits, Errors, Buffers

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE; measured with dos.library 53.158 on the emulated AmigaOne X5000. Functions of V54 are marked

## Overview

Create a file with a name of 200 characters on `RAM:` and ask for the name in the 3.x way, with `Lock()` and `Examine()`. The call reports success and returns 107 characters `[Live]`. No error, no hint. The returned name is the name of no file.

This is typical for the state of dos.library in OS 4. Nearly every function of 3.x is there, and most of them behave as before. But a group of them carries limits in its *data structures*: 107 characters for a name, 79 for a comment, 32 bits for a size. These cannot be repaired without breaking old programs. So dos.library got a second set of functions beside the first, and the old set got the prefix `OBSOLETE`.

The consequence for a program: it is not enough that it compiles and runs. Each call that takes a size, a position or a name must come from the new set. This article explains the ideas behind the new set, what falls back to what, and how errors and buffers work. Three areas have their own articles: [Examining Objects](examining_objects.md), [Processes](processes.md) and [Handlers and File Systems](handlers_and_filesystems.md).

## What Stayed, What Changed

| Area | 3.x | OS 4 |
|---|---|---|
| Locks, file handles, `BPTR` | yes | the same; a `BPTR` is still an address divided by 4 |
| Assigns, `PROGDIR:`, patterns, `ReadArgs()` | yes | the same |
| Structures made by the program | often on the stack | from `AllocDosObjectTags()` |
| File size, position | `LONG` | `int64` in new functions |
| Names in buffers | 30 to 107 characters, 255 for a path | 255 for a name, 4000 for a path |
| Many parameters | fixed structures | tag lists |
| Buffered I/O | one task per file handle | locked by a semaphore |
| Way to the file system | packets | packets or direct calls |
| BCPL world: `GlobVec`, `Exit()` | present | gone, or a stub |

`[AutoDoc: dos.doc, dos.obsolete.doc]`

### Is It a Full Equivalent of 3.x?

By function name nearly: of 154 functions of 3.1 one is missing, `AbortPkt()`. [API Coverage](../15_references/os3_api_coverage.md) has the lists of renamed and obsolete functions. By behavior, these points are **not** equivalent:

- `Exit()` cannot be called by native code `[AutoDoc: dos.obsolete.doc/OBSOLETEExit]`.
- `CreateProc()` starts a process without current directory, streams and variables `[AutoDoc: dos.obsolete.doc/OBSOLETECreateProc]`.
- An exclusive lock on a directory is silently a shared one. A second lock on the same directory succeeded `[Live]`, `RAM:`. A program that used `EXCLUSIVE_LOCK` on a directory as a mutex has none any more.
- Files in `ENV:` should no longer be opened directly; variables have their own functions, `SetVar()`, `GetVar()`, `NotifyVar()` `[AutoDoc: dos.doc/Open, StartNotify]`.

In the other direction, 3.x has no counterpart for 64-bit access, process notification, child processes, or the DOS list notification.

## The Versions Behind the Functions

"OS 4" is not one version of dos.library. A header of today contains functions that a 4.1 FE installation does not have, or has only as a slot that leads to a stub.

| Version | What came |
|---|---|
| V50 | tag functions, `AllocSegList()`, `CreateDirTree()`, `DosControl()`, `NP_Child` |
| V51 | `FReadLine()` (51.47), `SetFileHandleAttr()` (51.49), 64-bit sizes and positions (51.62 to 51.64), death messages (51.55), `ProcessScan()` (51.75), `ExamineObject()` and `ExamineDir()` (51.104) |
| V52 | notification inside dos.library (52.33) |
| V53 | `LockTagList()` (53.56), `GetPID()` (53.58), [vector ports](handlers_and_filesystems.md) (53.95), `ResolvePath()` (53.137) |
| V54 | `EX_RawStringNameInput` (54.54), `EXD_IS_EMULATED()` (54.93), `WaitForChildExit()` (54.107; [reliable from 54.120](dos_internals.md#waitforchildexit-and-checkforchildexit)), `SetChildPID()` (54.126) |

`[AutoDoc: dos.doc]`. The test system has 53.158 (FE Update 1), so everything in the last row is missing there. 54.112 (FE Update 2) lacks `SetChildPID()`, 54.136 (FE Update 3) has all of it `[Live]`. A tag that a version does not know is ignored, and the result depends on the rest of the tag list: `EX_RawStringNameInput` gave `ERROR_REQUIRED_ARG_MISSING` (116) in 53.158, because no name was left; it works in 54.112 and 54.136 `[Live]`. For *functions* the failure is worse; see [Interface Catalog](../15_references/interface_catalog.md) for stub slots and a safe test.

## Fallbacks: Which Function Really Runs

A new function does not need a new file system. dos.library tries the best way first and goes down step by step. Old functions are translated upward in the same manner.

```mermaid
flowchart TD
    N["ChangeFilePosition(), int64"] --> V{"file system has<br/>a vector port?"}
    V -->|"yes"| F["FSChangeFilePosition()"]
    V -->|"no"| P{"64-bit packet<br/>known?"}
    P -->|"yes"| Q["ACTION_CHANGE_FILE_POSITION64"]
    P -->|"no, ERROR_ACTION_NOT_KNOWN"| R{"value fits into<br/>signed 32 bits?"}
    R -->|"yes"| S["ACTION_SEEK, the 3.x packet"]
    R -->|"no"| E["ERROR_OBJECT_TOO_LARGE"]
    O["Examine(), ExNext()"] --> T{"file system knows<br/>the old packet?"}
    T -->|"yes"| U["ACTION_EXAMINE_OBJECT"]
    T -->|"no, V53.59+"| W["ExamineObject(), ExamineDir(),<br/>result cut to fit"]
```

`[AutoDoc: dos.doc/ChangeFilePosition; dos.obsolete.doc/OBSOLETEExamine, OBSOLETEExNext]`; the function name in the vector table from `dos/filehandler.h` `[SDK]`.

What this looks like, with a file of 10 bytes and a jump to 4 GiB + 5 `[Live]`:

| File system | Result of `ChangeFilePosition()` |
|---|---|
| FastFileSystem 53.2, packets | fails, `ERROR_OBJECT_TOO_LARGE` (207) |
| SmartFilesystem 1.293 | fails, `ERROR_SEEK_ERROR` (219), position unchanged |
| ram-handler 53.172, vector port | **succeeds, position is 5** |

The last row is a defect of the RAM handler, still present in 54.24, the version of FE Update 2 and 3 ([F1](../13_diagnostics/known_defects.md#f1-ram-disk-and-4-gib-offsets)): it uses only the low 32 bits. A jump to 0x80000000 or 0xFFFFFFFF failed correctly there. Do not test 64-bit code on `RAM:`, and check `GetFilePosition()` after a jump if a wrong position would destroy data.

## Results and Errors

### Truth Is Not 1

DOS functions return "zero or non-zero". `Write()` returns a count, `MatchFirst()` an error code, `SystemTags()` a return code with −1 for "not started". The boolean ones returned −1 in the tests, except `DosControlTags()`, which returned 1 `[Live]`. The autodoc says that these values changed in the past and will change again.

```c fragment
/* Excerpt */
if (IDOS->Close(fh) == TRUE)      /* WRONG: TRUE is 1, the result was -1 */
if (IDOS->Close(fh))              /* right */
```

### IoErr() Is a Slot, Not a History

`IoErr()` reads a field of the process, `pr_Result2`. Any later DOS call may write it. What the test program saw after a failed `Delete()` (error 205) `[Live]`:

| Call in between | `IoErr()` afterward |
|---|---|
| `Open("NIL:")`, `Close()` | 205 |
| `printf()` of a line, not flushed | 205 |
| `fflush(stdout)` | 0 |
| `Lock("RAM:")` with success | 0 |
| `ChangeFilePosition()` with success | 0 |

So success sometimes clears the code and sometimes does not. Three rules follow:

1. Read `IoErr()` only after a function has reported failure. The exceptions are documented, for example the process ID after `CreateNewProcTags()`.
2. Read it at once, into a variable, before `Close()`, `UnLock()` or `printf()`.
3. A function of yours that fails sets it last, with `SetIoErr(error)`. Then the caller can use `PrintFault()`.

In a plain task `IoErr()` returns 0, because there is no such field `[AutoDoc: dos.doc/IoErr]`.

### Requesters Are Hidden Waits

A path with an unknown volume does not fail. It opens a requester, "Please insert volume", and the call waits for a human. In a server process or a test this looks like a hang. One of the test programs for this article did exactly that. The wait ended when the missing name existed and a disk was inserted `[Live]`, seen once.

```c fragment
/* Excerpt: no requesters while this process checks the path */
APTR old = IDOS->SetProcWindow((APTR)-1);
BPTR lock = IDOS->Lock(path, SHARED_LOCK);
int32 error = lock ? 0 : IDOS->IoErr();       /* 218, ERROR_DEVICE_NOT_MOUNTED */
IDOS->SetProcWindow(old);
```

## Buffered and Unbuffered I/O

Each file handle can be used in two ways. `Read()` and `Write()` go to the file system at once. `FRead()`, `FWrite()`, `FGetC()`, `FPuts()` and `Printf()` go through a buffer of the file handle. Its default size is a system setting, 32768 bytes on the test system `[Live: DosControlTags(DC_FHBufferR)]`.

Since V51 the functions for opening differ as well: `FOpen()` allocates the buffer at once with the size you give, `Open()` only when the first buffered call needs it `[AutoDoc: dos.doc/Open]`.

What to use depends on the size of the pieces and on the kind of file system `[Live, emulated]`:

| Operation | Time |
|---|---|
| `RAM:`, 1 MiB with one `Read()` | 0.4 ms |
| `RAM:`, 1 MiB with one `FRead()` | 22 to 24 ms |
| `RAM:`, 1 MiB in pieces of 32 bytes, `Read()` | 8.7 to 12 ms |
| `RAM:`, 1 MiB in pieces of 32 bytes, `FRead()` | 27 to 45 ms |
| SFS (SmartFilesystem), piece of 32 bytes, `Read()` | 1.0 to 5.9 µs each |
| SFS, piece of 32 bytes, `FRead()` | 0.8 to 0.9 µs each |

These are times of an emulator, not of an X5000. Two relations are still instructive. Buffering does not make a big transfer faster; it adds a copy, and the implementation copies slowly. And the 3.x rule "small pieces need a buffer" came from the price of a packet. On a vector port the direct call was cheaper than the buffer.

| Use | When |
|---|---|
| `Read()`, `Write()` with 64 KiB or more | copying, loading whole files |
| `FOpen()` and the `F…` functions | text, small records, output in lines |
| `SetFileHandleAttrTags(fh, FH_Locking, FALSE, …)` | `FGetC()` in a long loop, one process only: 0.055 instead of 0.188 µs `[Live, emulated]` |
| `FReadLine()` | lines of unknown length |

### Never Mix Both on One File

The buffer and the file system do not know each other's position. The program below runs without an error and writes the wrong order `[Live]`:

```c fragment
/* WRONG: excerpt. The file contains "BAC", not "ABC" */
IDOS->FPutC(fh, 'A');       /* stays in the buffer */
IDOS->Write(fh, "B", 1);    /* goes to the file now */
IDOS->FPutC(fh, 'C');
IDOS->Close(fh);            /* writes "AC" */
```

<img src="assets/buffer_order.svg" width="720" alt="Buffer and file after each of the four calls: the A waits in the buffer while the B goes to the file directly, then C joins A, and Close() writes AC behind the B, so the file contains BAC">

*Source: the excerpt above; the result "BAC" was read back from the file `[Live]`. The states in between follow from the rules of the buffer `[Inferred]`.*

Reading is no better. After one `FGetC()` from a file of three bytes, `Read()` returned 0, end of file, since the buffer had taken all three. Call `FFlush()` before you change from one kind to the other, or use one kind only.

## Objects

Structures that DOS may extend later come from `AllocDosObjectTags()` and go back with `FreeDosObject()`. Those that matter in new code:

```c sdk=dos/dos.h
#define DOS_ANCHORPATH      6   /* for MatchFirst/MatchNext (V50) */
#define DOS_INFODATA        7   /* for Info() aligned InfoData (V50) */
#define DOS_NOTIFYREQUEST   8   /* for Notify request functions (V51)  */
#define DOS_FREADLINEDATA  10   /* for FReadLine() structure. (V51) */
#define DOS_EXAMINEDATA    11   /* for filesystem ExamineData allocations.(V51) */
#define DOS_VOLUMELIST     13   /* for struct list with attached nodes. (V53.52) */
```

The most dangerous of them is `DOS_ANCHORPATH`. Its layout changed in V50. If the structure does not come from `AllocDosObject()`, DOS takes it for the old layout, and the program reads its fields at the wrong places `[AutoDoc: dos.doc/MatchFirst]`.

Buffers for names have fixed minimum sizes. They are not suggestions: the autodoc announces that shorter buffers can fail in later versions `[AutoDoc: dos.doc/AAA-Compatibility-Notice]`.

```c sdk=dos/dos.h
#define   MAX_DOS_NAME                255
#define   MAX_DOS_PATH                4000
```

Both numbers count bytes without the final zero, so a buffer needs `MAX_DOS_PATH + 1`. A file system can have lower limits; [File System Catalog](filesystem_catalog.md) lists measured ones. Two path buffers in one function already take 8 KiB of stack.

## Complete Example: Replace a File Safely

A program that writes its settings into the existing file loses them if the disk is full. The usual cure is to write a new file and rename it. On AmigaOS the last step differs from POSIX: `Rename()` never replaces an existing file, it fails with `ERROR_OBJECT_EXISTS`. The interfaces come from `-lauto`.

```c
#include <dos/dos.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <stdio.h>
#include <string.h>

/* Replace the file "name" by a new version. Returns 0 or a DOS error code. */
static int32 save_file(CONST_STRPTR name, CONST_APTR data, uint32 length)
{
    char  temp[MAX_DOS_PATH + 1];
    int32 error = 0;

    /* Same directory as the target: Rename() does not cross volumes. */
    if (snprintf(temp, sizeof(temp), "%s.%lx", name,
                 IDOS->GetPID(NULL, GPID_PROCESS)) >= (int)sizeof(temp))
        return ERROR_LINE_TOO_LONG;

    BPTR fh = IDOS->FOpen(temp, MODE_NEWFILE, 0);
    if (fh == ZERO)
        return IDOS->IoErr();
    if (IDOS->FWrite(fh, data, 1, length) != length)
        error = IDOS->IoErr();                 /* save it: FClose() is a DOS call */
    if (!IDOS->FClose(fh) && error == 0)
        error = IDOS->IoErr();                 /* the buffer is written here */

    if (error != 0) {
        IDOS->Delete(temp);                    /* incomplete: remove it */
        return error;
    }
    if (!IDOS->Rename(temp, name)) {
        error = IDOS->IoErr();
        if (error == ERROR_OBJECT_EXISTS) {    /* Rename() never replaces */
            if (IDOS->Delete(name)) {
                if (IDOS->Rename(temp, name))
                    return 0;
                return IDOS->IoErr();          /* temp stays: the only copy */
            }
            error = IDOS->IoErr();             /* in use or protected */
        }
        IDOS->Delete(temp);                    /* the old file was not touched */
    }
    return error;
}

/* Read a whole file. The caller frees *data with FreeVec(). */
static int32 load_file(CONST_STRPTR name, char **data, uint32 *length)
{
    int32 error = 0;
    BPTR  fh = IDOS->Open(name, MODE_OLDFILE);

    if (fh == ZERO)
        return IDOS->IoErr();
    int64 size = IDOS->GetFileSize(fh);        /* 64 bits, -1 is an error */
    if (size < 0)
        error = IDOS->IoErr();
    else if (size > 0x7FFFFFFE)                /* Read() takes an int32 */
        error = ERROR_OBJECT_TOO_LARGE;
    else {
        *data = IExec->AllocVecTags((uint32)size + 1, AVT_Type, MEMF_PRIVATE,
                                    TAG_DONE);
        if (*data == NULL)
            error = ERROR_NO_FREE_STORE;
        else {
            int32 got = IDOS->Read(fh, *data, (int32)size);
            if (got < 0) {
                error = IDOS->IoErr();
                IExec->FreeVec(*data);
                *data = NULL;
            } else {
                (*data)[got] = '\0';
                *length = got;                 /* can be less than size */
            }
        }
    }
    IDOS->Close(fh);
    return error;
}

int main(int argc, char **argv)
{
    CONST_STRPTR name = argc > 1 ? argv[1] : "RAM:T/settings.txt";
    static const char *versions[] = { "first version\n", "second version\n" };

    for (int i = 0; i < 2; i++) {
        char  *text = NULL;
        uint32 length = 0;
        int32  error = save_file(name, versions[i], strlen(versions[i]));

        if (error == 0)
            error = load_file(name, &text, &length);
        if (error != 0) {
            IDOS->PrintFault(error, name);
            return RETURN_ERROR;
        }
        printf("%lu bytes: %s", length, text);
        IExec->FreeVec(text);
    }
    IDOS->Delete(name);
    return RETURN_OK;
}
```

Output on the test system `[Live]`:

```text
14 bytes: first version
15 bytes: second version
```

- Between `Delete()` and the second `Rename()` no file with the final name exists. If the second `Rename()` fails, the example keeps the temporary file, because it is then the only copy. If `Delete()` fails, the old file is intact and the temporary one is removed. If the gap matters, rename the old file to a backup name first, and look for that name at the next start.
- `FClose()` can fail, because the last bytes are written there. A program that ignores it reports success on a full disk.
- `Rename()` works while the file is open elsewhere; `Delete()` fails then with `ERROR_OBJECT_IN_USE` (202) `[Live]`, `RAM:`.
- `Read()` takes an `int32`, so a single read cannot exceed 2 GiB − 1 even with a 64-bit file size.

## Pitfalls

### 1. Including `dos/obsolete.h` and Stopping There

**Wrong**: the program compiles with the old names, so the port is finished.

**Why it fails**: the header maps `Examine()` to `OBSOLETEExamine()`, with all limits. Names above 107 characters are cut, sizes above 4 GiB are reported as 4 GiB − 1 `[AutoDoc: dos.obsolete.doc/OBSOLETEExamine]`.

**Right**: build once without the header and treat every error as a place to look at.

### 2. `Seek()` for the File Size

```c fragment
/* WRONG: excerpt. Negative from 2 GiB on, and -1 is ambiguous */
IDOS->OBSOLETESeek(fh, 0, OFFSET_END);
int32 size = IDOS->OBSOLETESeek(fh, 0, OFFSET_BEGINNING);

/* RIGHT */
int64 size = IDOS->GetFileSize(fh);
```

### 3. Calling DOS From a Task

**Wrong**: a task made with `CreateTaskTags()` calls `Lock()` or `printf()`.

**Why it fails**: DOS stores results, current directory and the port for replies in `struct Process`. Behind a `struct Task` there is other memory. The autodoc marks the functions as not callable from tasks; `Open("NIL:")` is a documented exception.

**Right**: `CreateNewProcTags()`, see [Processes](processes.md).

### 4. Comparing a Volume Name With a Path

**Wrong**: store `NameFromLock()` and use it later as a path.

**Why it fails**: two volumes can have the same name. `NameFromLock()` returns the volume name (`System_Rec:C`), and the next `Lock()` may find the other one.

**Right**: `DevNameFromLock()` with `DN_FULLPATH` for a path that is used again (`ADH0:C`), `NameFromLock()` only for display `[AutoDoc: dos.doc/NameFromLock]` `[Live]`.

## What 3.x and Linux Programmers Get Wrong

- **`CurrentDir()` is a macro now.** The function is `SetCurrentDir()`. The rule stays: give back the lock you found.
- **`""` is the current directory.** `Lock("")` succeeds. An empty string from a bug is therefore a valid path, and a recursive delete with it does real harm.
- **`/` at the start means "parent"**, not "root". The root of the current volume is `:`.
- **For Linux programmers**: an open file blocks its deletion, there is no `unlink()` of a file in use. The replacement by rename is not atomic. There is no `errno` per thread in DOS, but one `IoErr()` per process, and a "process" shares all memory with the others.

## What Is Not Known

- The behavior of files above 4 GiB in the buffered functions; not tested here.
- Real timing of buffered and direct I/O on an X5000.

## References

- SDK 54.25: `dos/dos.h`, `dos/obsolete.h`, `dos/dosextens.h`, `dos/filehandler.h`, `interfaces/dos.h`
- AutoDocs: `dos.doc` (`AAA-Compatibility-Notice`, `Open`, `FOpen`, `IoErr`, `ChangeFilePosition`, `GetFileSize`, `SetFileHandleAttr`, `NameFromLock`, `DosControl`), `dos.obsolete.doc`
- Guest runs: return values, error codes, positions, timing, the example `[Live]`

## See Also

- [Examining Objects](examining_objects.md)
- [Processes](processes.md)
- [Shell and Scripts](shell_and_scripts.md)
- [Handlers and File Systems](handlers_and_filesystems.md)
- [File System Catalog](filesystem_catalog.md)
- [AmigaOS 4 for 3.x Programmers](../00_overview/os4_for_3x_programmers.md)
