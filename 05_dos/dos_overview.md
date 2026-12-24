[← Home](../README.md) · [DOS](README.md)

# dos.library Overview

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; described for dos.library 53.158 (Update 1). Functions of V54 are marked

Create a file with a name of 200 characters on `RAM:` and ask for that name in the 3.x way, with `Lock()` and `Examine()`. The call reports success and returns 107 characters. There is no error and no hint, and no file has the name that you were given.[^cut]

Nearly every function of the 3.x library is still there, and most of them behave as before. But some carry limits in their *data structures*: 107 characters for a name, 79 for a comment, 32 bits for a size. Nobody can widen those fields without breaking the old programs that read them. So dos.library got a second set of functions beside the first, and the old set got the prefix `OBSOLETE`.

A ported program can therefore compile, run, and return wrong answers the first time it meets a long name or a big file. Each call that takes a size, a position or a name has to come from the new set.

## What Stayed, What Changed

Locks, file handles, assigns, patterns and `ReadArgs()` work as you know them. What changed is mostly the shape of the data: 64 bits for sizes, room for long names, tag lists in place of structures that could never grow.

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

Of the 154 functions of 3.1, only `AbortPkt()` is missing by name.[^coverage] [API Coverage](../15_references/os3_api_coverage.md) lists the renamed and obsolete ones. A few that kept their names no longer do the same job, and these are the ones to search your source for:

- `Exit()` cannot be called by native code.
- `CreateProc()` starts a process without current directory, streams and variables.
- An exclusive lock on a directory is silently a shared one. A program that used `EXCLUSIVE_LOCK` on a directory as a mutex has no mutex any more: a second lock on the same directory of `RAM:` succeeded.
- Files in `ENV:` should no longer be opened directly. Variables have functions of their own: `SetVar()`, `GetVar()`, `NotifyVar()`.[^notequal]

In return you get things that 3.x never had: 64-bit access, process notification, child processes, and a notification when the DOS list changes.

## Which Version Has Which Function

"OS 4" is not one version of dos.library. The header you compile with today contains functions that an installed 4.1 FE may not have, or may have only as a slot that leads to a stub.

| Version | What came |
|---|---|
| V50 | tag functions, `AllocSegList()`, `CreateDirTree()`, `DosControl()`, `NP_Child` |
| V51 | `FReadLine()` (51.47), `SetFileHandleAttr()` (51.49), 64-bit sizes and positions (51.62 to 51.64), death messages (51.55), `ProcessScan()` (51.75), `ExamineObject()` and `ExamineDir()` (51.104) |
| V52 | notification inside dos.library (52.33) |
| V53 | `LockTagList()` (53.56), `GetPID()` (53.58), [vector ports](handlers_and_filesystems.md) (53.95), `ResolvePath()` (53.137) |
| V54 | `EX_RawStringNameInput` (54.54), `EXD_IS_EMULATED()` (54.93), `WaitForChildExit()` (54.107; [reliable from 54.120](dos_internals.md#waitforchildexit-and-checkforchildexit)), `SetChildPID()` (54.126) |

Final Edition Update 1 ships 53.158, so everything in the last row is missing there. Update 2 (54.112) lacks only `SetChildPID()`, and Update 3 (54.136) has all of it.[^versions]

A *tag* that your version does not know is ignored, and what happens then depends on the rest of the tag list. With `EX_RawStringNameInput` on 53.158 the call failed with `ERROR_REQUIRED_ARG_MISSING` (116), because after dropping the tag no name was left. A missing *function* is worse. The [Interface Catalog](../15_references/interface_catalog.md) explains the stub slots and shows a safe test.

## Which Function Really Runs

A new function does not need a new file system. dos.library tries the best way first and goes down step by step until something answers. Old functions are translated upward in the same manner.[^fallback]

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

How well this works depends on what is at the bottom. Take a file of 10 bytes and jump to position 4 GiB + 5, far behind its end:

| File system | Result of `ChangeFilePosition()` |
|---|---|
| FastFileSystem 53.2, packets | fails, `ERROR_OBJECT_TOO_LARGE` (207) |
| SmartFilesystem 1.293 | fails, `ERROR_SEEK_ERROR` (219), position unchanged |
| ram-handler 53.172, vector port | **succeeds, position is 5** |

The first two refuse. The RAM handler uses only the low 32 bits of the position, lands on byte 5 and reports success. This is a [defect](../13_diagnostics/known_defects.md#f1-ram-disk-and-4-gib-offsets), still present in version 54.24 of Updates 2 and 3.[^seek4g] So do not test 64-bit code on `RAM:`, and check `GetFilePosition()` after a jump if a wrong position would destroy data.

## Results and Errors

### Testing a Boolean Result

DOS functions promise "zero or non-zero", nothing more. `Write()` returns a count, `MatchFirst()` an error code, `SystemTags()` a return code with −1 for "not started". The boolean ones that were tried returned −1, except `DosControlTags()`, which returned 1, and the autodoc says that these values changed in the past and will change again.[^truth]

```c fragment
/* Excerpt */
if (IDOS->Close(fh) == TRUE)      /* WRONG: TRUE is 1, the result was -1 */
if (IDOS->Close(fh))              /* right */
```

### When `IoErr()` Is Valid

`IoErr()` reads one field of your process, `pr_Result2`, and any later DOS call may write it. After a failed `Delete()` the field holds 205. Here is what is left of it after one more call:[^ioerr]

| Call in between | `IoErr()` afterward |
|---|---|
| `Open("NIL:")`, `Close()` | 205 |
| `printf()` of a line, not flushed | 205 |
| `fflush(stdout)` | 0 |
| `Lock("RAM:")` with success | 0 |
| `ChangeFilePosition()` with success | 0 |

Success sometimes clears the code and sometimes does not. Read `IoErr()` only after a function has reported failure; the few exceptions are documented, for example the process ID after `CreateNewProcTags()`. Read it at once, into a variable, before `Close()`, `UnLock()` or `printf()` can touch it. And when a function of your own fails, let it call `SetIoErr(error)` as its last act, so that the caller can use `PrintFault()`.

In a plain task `IoErr()` returns 0, because a task has no such field.

### Requesters Block the Caller

A path with an unknown volume does not fail. It opens a requester, "Please insert volume", and the call waits for a human. In a server process or an automatic test this looks exactly like a hang.[^requester] Switch the requesters off where nobody is watching:

```c fragment
/* Excerpt: no requesters while this process checks the path */
APTR old = IDOS->SetProcWindow((APTR)-1);
BPTR lock = IDOS->Lock(path, SHARED_LOCK);
int32 error = lock ? 0 : IDOS->IoErr();       /* 218, ERROR_DEVICE_NOT_MOUNTED */
IDOS->SetProcWindow(old);
```

## Buffered and Unbuffered I/O

Each file handle can be used in two ways. `Read()` and `Write()` go to the file system at once. `FRead()`, `FWrite()`, `FGetC()`, `FPuts()` and `Printf()` go through a buffer that belongs to the file handle; its default size is a system setting, 32768 bytes. Since V51 the way you open the file matters too: `FOpen()` allocates the buffer at once, with the size you give, and `Open()` only when the first buffered call needs it.[^buffer]

On 3.x the rule was simple: small pieces need a buffer, because every direct call costs a packet, a message to another process and back. On OS 4 the rule depends on the file system. These are times of an emulator, not of an X5000; only the relations are of interest:[^times]

| Operation | Time |
|---|---|
| `RAM:`, 1 MiB with one `Read()` | 0.4 ms |
| `RAM:`, 1 MiB with one `FRead()` | 22 to 24 ms |
| `RAM:`, 1 MiB in pieces of 32 bytes, `Read()` | 8.7 to 12 ms |
| `RAM:`, 1 MiB in pieces of 32 bytes, `FRead()` | 27 to 45 ms |
| SFS (SmartFilesystem), piece of 32 bytes, `Read()` | 1.0 to 5.9 µs each |
| SFS, piece of 32 bytes, `FRead()` | 0.8 to 0.9 µs each |

Buffering does not make a big transfer faster. It adds a copy, and the implementation copies slowly. For small pieces the old rule still holds on SFS. `RAM:` answers through a *vector port*, a direct function call in place of a packet, and there even 32 bytes at a time were cheaper without the buffer.

| Use | When |
|---|---|
| `Read()`, `Write()` with 64 KiB or more | copying, loading whole files |
| `FOpen()` and the `F…` functions | text, small records, output in lines |
| `SetFileHandleAttrTags(fh, FH_Locking, FALSE, …)` | `FGetC()` in a long loop, one process only: 0.055 instead of 0.188 µs per call, emulated |
| `FReadLine()` | lines of unknown length |

### Never Mix Both on One File

The buffer and the file system do not know each other's position. This program runs without an error and writes the letters in the wrong order:

```c fragment
/* WRONG: excerpt. The file contains "BAC", not "ABC" */
IDOS->FPutC(fh, 'A');       /* stays in the buffer */
IDOS->Write(fh, "B", 1);    /* goes to the file now */
IDOS->FPutC(fh, 'C');
IDOS->Close(fh);            /* writes "AC" */
```

<img src="assets/buffer_order.svg" width="720" alt="Buffer and file after each of the four calls: the A waits in the buffer while the B goes to the file directly, then C joins A, and Close() writes AC behind the B, so the file contains BAC">

*The A is still waiting in the buffer when the B goes past it into the file.*[^bac]

Reading is no better. After one `FGetC()` from a file of three bytes, `Read()` returned 0, end of file, because the buffer had already taken all three. Call `FFlush()` before you change from one kind to the other, or stay with one kind.

## Structures Come From DOS, Not From Your Stack

Structures that DOS may extend later come from `AllocDosObjectTags()` and go back with `FreeDosObject()`. These matter in new code:

```c sdk=dos/dos.h
#define DOS_ANCHORPATH      6   /* for MatchFirst/MatchNext (V50) */
#define DOS_INFODATA        7   /* for Info() aligned InfoData (V50) */
#define DOS_NOTIFYREQUEST   8   /* for Notify request functions (V51)  */
#define DOS_FREADLINEDATA  10   /* for FReadLine() structure. (V51) */
#define DOS_EXAMINEDATA    11   /* for filesystem ExamineData allocations.(V51) */
#define DOS_VOLUMELIST     13   /* for struct list with attached nodes. (V53.52) */
```

The most dangerous of them is `DOS_ANCHORPATH`. Its layout changed in V50. If the structure does not come from `AllocDosObject()`, DOS takes it for the old layout, and your program reads its fields at the wrong places.[^objects]

Buffers for names have fixed minimum sizes, and the autodoc announces that shorter ones can fail in later versions.

```c sdk=dos/dos.h
#define   MAX_DOS_NAME                255
#define   MAX_DOS_PATH                4000
```

Both numbers count bytes without the final zero, so a buffer needs `MAX_DOS_PATH + 1`. Two path buffers in one function already take 8 KiB of stack. A file system can have lower limits of its own; the [File System Catalog](filesystem_catalog.md) lists them.

## Complete Example: Replace a File Safely

A program that writes its settings into the existing file loses them if the disk is full. The usual cure is to write a new file and rename it over the old one. On AmigaOS the last step differs from POSIX: `Rename()` never replaces an existing file, it fails with `ERROR_OBJECT_EXISTS`. The interfaces come from `-lauto`.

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

It prints:[^example]

```text
14 bytes: first version
15 bytes: second version
```

Between `Delete()` and the second `Rename()` there is a moment in which no file with the final name exists. If that second `Rename()` fails, the example keeps the temporary file, because it is then the only copy. If `Delete()` fails, the old file is intact and the temporary one is removed. If your program cannot live with the gap, rename the old file to a backup name first, and look for that name at the next start.

Do not ignore the result of `FClose()`. The last bytes are written there, so a program that skips the check reports success on a full disk. Note also that `Rename()` works while the file is open elsewhere, but `Delete()` then fails with `ERROR_OBJECT_IN_USE` (202). And because `Read()` takes an `int32`, a single read cannot exceed 2 GiB − 1, whatever the file size says.

## Pitfalls

### 1. Including `dos/obsolete.h` and Stopping There

**Wrong**: the program compiles with the old names, so the port is finished.

**Why it fails**: the header maps `Examine()` to `OBSOLETEExamine()`, with all its limits. Names above 107 characters are cut, sizes above 4 GiB are reported as 4 GiB − 1.[^obsolete]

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

**Why it fails**: DOS stores results, the current directory and the port for replies in `struct Process`. Behind a `struct Task` there is other memory. The autodoc marks the functions as not callable from tasks; `Open("NIL:")` is a documented exception.

**Right**: `CreateNewProcTags()`, see [Processes](processes.md).

### 4. Using a Volume Name as an Address

**Wrong**: store the result of `NameFromLock()` and use it later as a path.

**Why it fails**: two volumes can have the same name. `NameFromLock()` returns the volume name (`System_Rec:C`), and the next `Lock()` may find the other disk.

**Right**: `DevNameFromLock()` with `DN_FULLPATH` for a path that is used again (`ADH0:C`), `NameFromLock()` only for display.[^names]

## What 3.x and Linux Programmers Get Wrong

**`CurrentDir()` is a macro now.** The function behind it is `SetCurrentDir()`. The rule stays: give back the lock you found.

**`""` is the current directory.** `Lock("")` succeeds. An empty string from a bug is therefore a valid path, and a recursive delete with it does real harm. Linux programmers get a second surprise from `/`: at the start of a path it means "parent", and the root of the current volume is `:`.

**An open file cannot be deleted.** There is no `unlink()` of a file in use, and the replacement by rename is not atomic. DOS has no `errno` per thread either, but one `IoErr()` per process, and a "process" shares all memory with the others.

## What Is Not Known

How the buffered functions behave with files above 4 GiB, and how long buffered and direct I/O take on a real X5000. Neither was tested here.

## References

- SDK 54.25: `dos/dos.h`, `dos/obsolete.h`, `dos/dosextens.h`, `dos/filehandler.h`, `interfaces/dos.h`
- AutoDocs: `dos.doc` (`AAA-Compatibility-Notice`, `Open`, `FOpen`, `IoErr`, `ChangeFilePosition`, `GetFileSize`, `SetFileHandleAttr`, `NameFromLock`, `DosControl`), `dos.obsolete.doc`

## See Also

- [Examining Objects](examining_objects.md)
- [Processes](processes.md)
- [Shell and Scripts](shell_and_scripts.md)
- [Handlers and File Systems](handlers_and_filesystems.md)
- [File System Catalog](filesystem_catalog.md)
- [AmigaOS 4 for 3.x Programmers](../00_overview/os4_for_3x_programmers.md)

[^cut]: Tried on the emulated AmigaOne X5000 with dos.library 53.158. Unless another version is named, all measurements in this article come from that system.
[^coverage]: Names compared in the headers; behavior and limits from `dos.doc` and `dos.obsolete.doc`.
[^notequal]: `dos.obsolete.doc/OBSOLETEExit` and `OBSOLETECreateProc`; `dos.doc/Open` and `StartNotify` for the variables. The directory lock was tried on the running system.
[^versions]: Introduction of each function from `dos.doc`. Presence checked on running systems with 53.158, 54.112 and 54.136. `EX_RawStringNameInput` works in the latter two.
[^fallback]: `dos.doc/ChangeFilePosition`; `dos.obsolete.doc/OBSOLETEExamine` and `OBSOLETEExNext`. The name `FSChangeFilePosition()` is that of the vector table in `dos/filehandler.h`.
[^seek4g]: Measured with the versions in the table. On the same RAM handler a jump to 0x80000000 or 0xFFFFFFFF failed correctly.
[^truth]: Return values observed on the running system; the warning is in `dos.doc`.
[^ioerr]: Observed on the running system. The result in a plain task is documented: `dos.doc/IoErr`.
[^requester]: One of our own test programs stopped this way. The wait ended when the missing name existed and a disk was inserted; seen once.
[^buffer]: Default size read with `DosControlTags(DC_FHBufferR)`; `FOpen()` and `Open()` from `dos.doc/Open`.
[^times]: Measured on the emulated X5000; SFS is SmartFilesystem. The explanation by packets and vector ports is our conclusion from the numbers.
[^bac]: The result "BAC" was read back from the file. The states in between follow from the rules of the buffer; they are our conclusion.
[^objects]: `dos.doc/MatchFirst` for the anchor, `dos.doc/AAA-Compatibility-Notice` for the buffer sizes, constants from `dos/dos.h`.
[^example]: The example was run on the emulated X5000. The behavior of `Rename()` and `Delete()` on open files was tried on `RAM:`.
[^obsolete]: Both limits are documented in `dos.obsolete.doc/OBSOLETEExamine`.
[^names]: `dos.doc/NameFromLock`; both names seen on the running system.
