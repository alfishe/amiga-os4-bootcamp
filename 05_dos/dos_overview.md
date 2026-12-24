[← Home](../README.md) · [DOS](README.md)

# dos.library Overview — Objects, 64 Bits, Errors, Buffers

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; described for dos.library 53.158 (Update 1). Functions of V54 are marked

## Overview

dos.library is the part of AmigaOS that a program uses to work with files, directories, volumes and other programs. It opens and reads files, finds the file system behind a path such as `RAM:T/settings.txt`, starts processes, and runs the shell. Almost every program needs it, if only through the `fopen()` of its C library.

You call it through the interface `IDOS`. Files and directories are represented by opaque values of type `BPTR`: a *file handle* for an open file, a *lock* for an object that you want to refer to and keep from being deleted. A call that fails usually returns zero or −1, and `IDOS->IoErr()` then tells you why.

Nearly every function of the 3.x library is still there, and most of them behave as before. But some carry limits in their *data structures*: 107 characters for a name, 79 for a comment, 32 bits for a size. Nobody can widen those fields without breaking the old programs that read them. So dos.library got a second set of functions beside the first, and the affected old ones got the prefix `OBSOLETE`.

The old set does not warn you. Create a file with a name of 200 characters on `RAM:` and ask for that name in the 3.x way, with `Lock()` and `Examine()`. The call reports success and returns 107 characters, a name that no file has.[^cut] A ported program can therefore compile, run, and return wrong answers the first time it meets a long name or a big file. Each call that takes a size, a position or a name has to come from the new set.

This article covers paths, files, errors and buffers. It assumes that you know what an interface is ([Libraries and Interfaces](../03_exec/libraries_and_interfaces.md)). Directories are the subject of [Examining Objects](examining_objects.md), starting other programs that of [Starting Programs](starting_programs.md), threads of your own that of [Processes](processes.md). The words assign, volume, lock and pattern are explained [below](#paths-and-names) and, in one line each, in the [Glossary](../00_overview/glossary.md). If you come from Linux, read [AmigaOS 4 for POSIX Programmers](../00_overview/os4_for_posix_programmers.md) first.

---

## Basic Use

```c fragment
BPTR fh = IDOS->Open("RAM:hello.txt", MODE_NEWFILE);   /* create or replace */

if (fh != ZERO) {
    if (IDOS->Write(fh, "Hello\n", 6) != 6)             /* count, or -1 */
        IDOS->PrintFault(IDOS->IoErr(), "hello.txt");
    IDOS->Close(fh);
} else {
    IDOS->PrintFault(IDOS->IoErr(), "hello.txt");      /* error as text */
}
```

`MODE_NEWFILE` creates the file or replaces its contents; the other [modes](#open-modes-and-appending) follow below. `ZERO` is the null value of a `BPTR`. How a path such as `RAM:hello.txt` is built is the subject of the [next section](#paths-and-names). A [complete program](#complete-example-replace-a-file-safely) follows below.

### Which Function for Which Purpose?

| You want to | Use |
|---|---|
| copy or load whole files | `Read()`, `Write()` with 64 KiB or more, see [Buffered and Unbuffered I/O](#buffered-and-unbuffered-io) |
| read or write text and small records | `FOpen()`, `FGets()`, `FReadLine()`, `FWrite()`, `Printf()`, see [Reading Text Lines](#reading-text-lines) |
| add to the end of a file | `MODE_UPDATE` and a jump to the end, see [Open Modes and Appending](#open-modes-and-appending) |
| move in a file, find its size, change it | `ChangeFilePosition()`, `GetFileSize()`, `ChangeFileSize()` |
| know size, date or type without opening | `ExamineObjectTags()`, see [Examining Objects](examining_objects.md) |
| test whether an object exists | `Lock()` with `SHARED_LOCK`, then `UnLock()` |
| rename, delete, create a directory | `Rename()`, `Delete()`, `CreateDir()` |
| read the arguments of a shell command | `ReadArgs()`, see [Starting Programs](starting_programs.md#reading-your-own-arguments-readargs) |
| start a program | `SystemTags()`, see [Starting Programs](starting_programs.md) |
| start a thread | `CreateNewProcTags()`, see [Processes](processes.md) |
| turn an error code into text | `PrintFault()`, `Fault()`, see [Error Codes and Their Text](#error-codes-and-their-text) |
| write portable C | `fopen()` and its relatives, see [C Runtimes](../12_toolchain/c_runtimes.md) |

---

## Paths and Names

A path begins with a name and a colon, then come directories separated by `/`. The name before the colon is one of three things, and a program rarely needs to know which:[^pathnames]

| Kind | Examples | What it is |
|---|---|---|
| Device | `DH0:`, `RAM:`, `CON:`, `NIL:` | the name of a drive, a partition or a stream, served by a [handler](handlers_and_filesystems.md) |
| Volume | `Workbench:`, `RAM Disk:` | the name of the medium that lies in a device. Two volumes may have the same name |
| Assign | `SYS:`, `LIBS:`, `T:`, `ENV:` | a system-wide name for a directory, or for several ([multi-assign](examining_objects.md#multi-assigns-hide-entries)) |

Names are not case-sensitive. [AmigaOS 4 for POSIX Programmers](../00_overview/os4_for_posix_programmers.md#paths-volumes-and-assigns) lists the assigns that every system has. Besides them, DOS knows a few names that mean something different in each process:

| Path | Means |
|---|---|
| `name`, `dir/name` | relative to the *current directory* of the process |
| `""` | the current directory itself |
| `:name`, `:` | relative to the root of the volume of the current directory; the root itself |
| `/name` | in the parent of the current directory; each further `/` goes one level up |
| `PROGDIR:name` | in the directory from which the running program was loaded. Use it for files that are shipped with the program |
| `CONSOLE:` | the console window of the process, if it has one |

A program started from a Shell inherits the current directory of the Shell. What one started from Workbench finds there is described in [Workbench Start](../08_gui/workbench_startup.md). A program changes it with `SetCurrentDir()`, which takes a lock and returns the old one.

**A lock** is the reference of DOS to a file or directory, as an open file handle is the reference to the contents of a file. As long as a lock exists, the object cannot be deleted. `Lock(name, SHARED_LOCK)` gets one that others may share: any number of shared locks and readers can exist at once. `EXCLUSIVE_LOCK` asks to be the only one: the header says "no other access is allowed", so it fails while anybody else holds a lock or has the file open, and while it exists every other `Lock()` and `Open()` of the file fails. Exclusive locks are for files only; on a directory a file system quietly gives a shared one, from V53 on. Every lock goes back with `UnLock()`. A lock is not a mutex for your own data; for that see [Synchronization](../03_exec/synchronization.md).

**A pattern** is a name with wildcards, such as `#?.info`. The Shell does not expand it: the command receives the pattern as text and matches it itself. The characters are listed under [Patterns](examining_objects.md#patterns-over-several-levels-matchfirst).

### Open Modes and Appending

| Mode | File must exist | Creates | Old contents | Others may open it too | Read and write |
|---|---|---|---|---|---|
| `MODE_OLDFILE` | yes | no | kept | yes, shared | both |
| `MODE_UPDATE` | no | if missing | kept | yes, shared | both |
| `MODE_NEWFILE` | no | yes | deleted | no, exclusive | both |

All three put the position at the beginning of the file.[^modes] There is no mode for appending. Open with `MODE_UPDATE` and jump to the end:

```c fragment
/* Excerpt: add one line to a log, creating the file if needed */
BPTR fh = IDOS->Open("RAM:T/my.log", MODE_UPDATE);

if (fh != ZERO) {
    if (IDOS->ChangeFilePosition(fh, 0, OFFSET_END))
        IDOS->Write(fh, "started\n", 8);
    IDOS->Close(fh);
}
```

Two programs that append this way at the same time can overwrite each other, because the jump and the write are two calls. `MODE_READWRITE` is the old name of `MODE_UPDATE`.

### Reading Text Lines

Open the file with `FOpen()`, which prepares the buffered functions; its third argument is the size of the buffer, and 0 takes the default. `FGets()` then reads one line into a buffer of yours:

```c fragment
/* Excerpt: print a text file line by line */
char line[256];
BPTR fh = IDOS->FOpen("S:User-Startup", MODE_OLDFILE, 0);

if (fh != ZERO) {
    while (IDOS->FGets(fh, line, sizeof(line)) != NULL)   /* NULL: end, or error */
        IDOS->Printf("%s", line);                        /* the line end is kept */
    IDOS->FClose(fh);
}
```

A line longer than the buffer comes in pieces; the piece without `\n` at its end is not the last one. For native programs a carriage return ends a line too, from 53.19 on. `FReadLine()` (V51.47) lifts the limit: it takes a `struct FReadLineData` from `AllocDosObjectTags(DOS_FREADLINEDATA, …)`, allocates as much memory as the line needs, and returns the length, with the text in `frld_Line`, or −1 for an error. Its autodoc does not say whether the line end is part of the result, nor how an empty line differs from the end of the file. Neither was tested here, so check both before you rely on it.[^lines]

### Standard Streams

Every process has an input and an output file handle, and perhaps one for errors: `IDOS->Input()`, `IDOS->Output()` and `IDOS->ErrorOutput()`. Never close them. In a Shell they are the window or whatever the user redirected; the error stream is `ZERO` unless somebody set one, and then error texts go to the output. `IDOS->Printf()` writes to `Output()`. The `stdout` of the C library ends in the same stream, with a buffer of its own in front, so do not mix `printf()` and `IDOS->Printf()` without `fflush()`; see [C Runtimes](../12_toolchain/c_runtimes.md#3-buffered-output-and-system).[^streams]

---

## What Changed Since AmigaOS 3.x

This section is for readers who know AmigaOS 3.x; others can go on to [Results and Errors](#results-and-errors). Locks, file handles, assigns, patterns and `ReadArgs()` work as you know them. What changed is mostly the shape of the data: 64 bits for sizes, room for long names, tag lists in place of structures that could never grow.

| Area | 3.x[^then] | OS 4 |
|---|---|---|
| Locks, file handles, `BPTR` | yes | the same. A `BPTR` is still an address divided by 4, but an application treats it as an opaque value and never converts or dereferences it |
| Assigns, `PROGDIR:`, patterns, `ReadArgs()` | yes | the same |
| Structures made by the program | often on the stack | from `AllocDosObjectTags()` |
| File size, position | `LONG` | `int64` in new functions |
| Names in buffers | field for 107 characters, 30 to 106 used by FFS; 255 for a path | 255 for a name, 4000 for a path |
| Many parameters | fixed structures | tag lists |
| Buffered I/O | no locking documented | locked by a semaphore |
| Way to the file system | packets | packets or direct calls |
| BCPL world: `GlobVec`, `Exit()` | present | gone, or a stub |

Of the 154 functions of 3.1, only `AbortPkt()` is missing by name.[^coverage] [API Coverage](../15_references/os3_api_coverage.md) lists the renamed and obsolete ones. A few that kept their names no longer do the same job, and these are the ones to search your source for:

- `Exit()` cannot be called by native code.
- `CreateProc()` starts a process without current directory, streams and variables.
- An exclusive lock on a directory is silently a shared one. A program that used `EXCLUSIVE_LOCK` on a directory as a mutex has no mutex any more: a second lock on the same directory of `RAM:` succeeded.
- Files in `ENV:` should no longer be opened directly. Variables have functions of their own: `SetVar()`, `GetVar()`, `NotifyVar()`.[^notequal]

In return you get things that 3.x never had: 64-bit access, process notification, child processes, and a notification when the DOS list changes.

---

## How a Call Finds Its File System

A new function does not need a new file system. A file system answers in one of two ways: through *packets*, messages to its process as on 3.x, or through a *vector port*, a table of functions that DOS calls directly ([Handlers and File Systems](handlers_and_filesystems.md)). dos.library tries the best way first and goes down step by step until something answers. Old functions are translated upward in the same manner.[^fallback]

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

### Positions Beyond 4 GiB

How well this works depends on what is at the bottom. Take a file of 10 bytes and jump to position 4 GiB + 5, far behind its end:

| File system | Result of `ChangeFilePosition()` |
|---|---|
| FastFileSystem 53.2, packets | fails, `ERROR_OBJECT_TOO_LARGE` (207) |
| SmartFilesystem 1.293 | fails, `ERROR_SEEK_ERROR` (219), position unchanged |
| ram-handler 53.172, vector port | **succeeds, position is 5** |

The first two refuse. The RAM handler uses only the low 32 bits of the position, lands on byte 5 and reports success. This is a [defect](../13_diagnostics/known_defects.md#f1-ram-disk-and-4-gib-offsets), still present in version 54.24 of Updates 2 and 3.[^seek4g] So do not test 64-bit code on `RAM:`, and check `GetFilePosition()` after a jump if a wrong position would destroy data.

---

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

In a plain [task](processes.md#task-process-shell-process), which is a thread of execution without the DOS part of a process, `IoErr()` returns 0, because a task has no such field.

### Error Codes and Their Text

The codes are defined in `dos/errors.h`, from 103 (`ERROR_NO_FREE_STORE`) upward: 202 is `ERROR_OBJECT_IN_USE`, 205 `ERROR_OBJECT_NOT_FOUND`, 218 `ERROR_DEVICE_NOT_MOUNTED`, 232 `ERROR_NO_MORE_ENTRIES`. `PrintFault(code, header)` prints the text for a code to the output stream. A program with a window needs the text in a buffer, and `Fault()` delivers it, in the language of the user once locale.library runs:[^fault]

```c fragment
/* Excerpt: "settings.txt: object not found" into a buffer */
char text[100];

if (IDOS->Fault(error, "settings.txt", text, sizeof(text)) > 0)
    ShowInWindow(text);            /* a function of your program */
```

The result is the length of the text. For an unknown code the text is `Error` and the number.

### Requesters Block the Caller

A path with an unknown volume does not fail. It opens a requester, "Please insert volume", and the call waits for a human. In a server process or an automatic test this looks exactly like a hang.[^requester] Switch the requesters off where nobody is watching:

```c fragment
/* Excerpt: no requesters while this process checks the path */
APTR old = IDOS->SetProcWindow((APTR)-1);
BPTR lock = IDOS->Lock(path, SHARED_LOCK);
int32 error = lock ? 0 : IDOS->IoErr();       /* 218, ERROR_DEVICE_NOT_MOUNTED */
IDOS->SetProcWindow(old);
```

---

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

Buffering does not make a big transfer faster. It adds a copy, and the implementation copies slowly. For small pieces the old rule still holds on SFS. `RAM:` answers through a vector port, and there even 32 bytes at a time were cheaper without the buffer.

| Use | When |
|---|---|
| `Read()`, `Write()` with 64 KiB or more | copying, loading whole files |
| `FOpen()` and the `F…` functions | text, small records, output in lines |
| `SetFileHandleAttrTags(fh, FH_Locking, FALSE, …)` | `FGetC()` in a long loop, one process only: 0.055 instead of 0.188 µs per call, emulated |
| `FGets()`, `FReadLine()` | text lines, see [Reading Text Lines](#reading-text-lines) |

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

---

## DOS Objects and Buffer Sizes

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

---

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

    BPTR fh = IDOS->FOpen(temp, MODE_NEWFILE, 0);    /* 0: default buffer size */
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

The function has five ways out, and they leave three different states on the disk:

```mermaid
flowchart TD
    W["FOpen(temp), FWrite(), FClose()"] --> WOK{"All succeeded?"}
    WOK -->|"no"| CLEAN["Delete(temp) if it was created:<br/>the old file is untouched"]
    WOK -->|"yes"| R1{"Rename(temp, name)"}
    R1 -->|"success"| NEW["The new version has<br/>the final name"]
    R1 -->|"another error"| CLEAN
    R1 -->|"ERROR_OBJECT_EXISTS"| DEL{"Delete(name)"}
    DEL -->|"fails: in use<br/>or protected"| CLEAN
    DEL -->|"success"| GAP["No file has the final name"]
    GAP --> R2{"Rename(temp, name)"}
    R2 -->|"success"| NEW
    R2 -->|"fails"| ONLY["The temporary file stays:<br/>it is the only copy"]
```

Between `Delete()` and the second `Rename()` there is a moment in which no file with the final name exists. If that second `Rename()` fails, the example keeps the temporary file, because it is then the only copy. If `Delete()` fails, the old file is intact and the temporary one is removed. If your program cannot live with the gap, rename the old file to a backup name first, and look for that name at the next start.

Do not ignore the result of `FClose()`. The last bytes are written there, so a program that skips the check reports success on a full disk. Note also that `Rename()` works while the file is open elsewhere, but `Delete()` then fails with `ERROR_OBJECT_IN_USE` (202). And because `Read()` takes an `int32`, a single read cannot exceed 2 GiB − 1, whatever the file size says.

---

## When to Use dos.library, and When Not

**Use it directly** when you need what the C library does not show: 64-bit positions, protection bits and comments, notification, locks, assigns, exact error codes, or a transfer without a buffer.

**Use something else** in these cases:

| Situation | Better | Why |
|---|---|---|
| portable program, plain files | `fopen()`, `fread()` | the C library calls DOS for you |
| variables in `ENV:` | `SetVar()`, `GetVar()`, `NotifyVar()` | files there should no longer be opened directly |
| I/O from a plain task | a process | DOS needs the fields of `struct Process` |
| transfer in the background | a child process, or `AsyncIOTags()` from Update 2 on | `Read()` and `Write()` keep the caller waiting; see [Inside dos.library](dos_internals.md#asynchronous-io) |
| sectors of a disk | the block device | see [Block Storage](../09_devices/block_storage.md) |

---

## Best Practices

1. Build once without `dos/obsolete.h`, and treat each error as a place to check.
2. Store sizes and positions in `int64`.
3. Test boolean results against zero, never against `TRUE`.
4. Copy `IoErr()` into a variable directly after the failed call.
5. Check the result of `Close()` and `FClose()` after writing.
6. Get structures from `AllocDosObjectTags()`, and give buffers `MAX_DOS_PATH + 1` or `MAX_DOS_NAME + 1` bytes.
7. Use either the buffered or the direct functions on one file handle, not both.
8. Switch requesters off where nobody can answer them, and restore them afterward.
9. Write important files under a temporary name and rename them at the end.
10. Compare the length of a generated name with the limit of the [file system](filesystem_catalog.md); most file systems cut a name that is too long without an error.

---

## Pitfalls

### 1. The Silent Header: `dos/obsolete.h` as the Whole Port

```c fragment
/* WRONG: compiles again, so the port seems finished */
#include <dos/obsolete.h>
```

**Why it fails**: the header maps `Examine()` to `OBSOLETEExamine()`, with all its limits. Names above 107 characters are cut, sizes above 4 GiB are reported as 4 GiB − 1.[^obsolete]

```c fragment
/* RIGHT: excerpt. Without the header, with the new function */
struct ExamineData *ed = IDOS->ExamineObjectTags(EX_StringNameInput, name, TAG_DONE);
```

### 2. The 2 GiB Size: `Seek()` for the File Size

```c fragment
/* WRONG: excerpt. Negative from 2 GiB on, and -1 is ambiguous */
IDOS->OBSOLETESeek(fh, 0, OFFSET_END);
int32 size = IDOS->OBSOLETESeek(fh, 0, OFFSET_BEGINNING);

/* RIGHT */
int64 size = IDOS->GetFileSize(fh);
```

### 3. The Taskless Call: DOS From a Plain Task

```c fragment
/* WRONG: excerpt. The function calls Lock() or printf() */
IExec->CreateTaskTags("worker", 0, worker, 65536, TAG_DONE);

/* RIGHT */
IDOS->CreateNewProcTags(NP_Start, worker, NP_StackSize, 65536, TAG_DONE);
```

**Why it fails**: DOS stores results, the current directory and the port for replies in `struct Process`. Behind a `struct Task` there is other memory. The autodoc marks the functions as not callable from tasks; `Open("NIL:")` is a documented exception. [Processes](processes.md) shows how to wait for the child.

### 4. The Ambiguous Volume: a Display Name as an Address

```c fragment
/* WRONG: excerpt. "System_Rec:C" is stored and used as a path later */
IDOS->NameFromLock(lock, path, sizeof(path));

/* RIGHT: "ADH0:C" */
IDOS->DevNameFromLock(lock, path, sizeof(path), DN_FULLPATH);
```

**Why it fails**: two volumes can have the same name. `NameFromLock()` returns the volume name, and the next `Lock()` may find the other disk. Use it for display only.[^names]

### 5. Truth Is Not 1: Comparing With `TRUE`

`if (IDOS->Close(fh) == TRUE)` treats a success as a failure, because the result was −1. See [Testing a Boolean Result](#testing-a-boolean-result).

### 6. The Two Paths: Buffered and Direct Calls on One File

`FPutC()` followed by `Write()` puts the bytes into the file in the wrong order. See [Never Mix Both on One File](#never-mix-both-on-one-file).

---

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

---

## Compared With Other Systems

| AmigaOS 4 | AmigaOS 3.x | Linux and POSIX | Where the comparison ends[^others] |
|---|---|---|---|
| file handle (`BPTR`) | the same | file descriptor | a pointer into shared memory, not an index into a table of the process |
| `Read()`, `Write()` | the same | `read()`, `write()` | |
| `FRead()`, `FWrite()`, `Printf()` | the same | stdio | buffered and direct calls work on the same handle, and must not be mixed |
| `IoErr()` | the same | `errno` | one per process, and later successful calls may clear it |
| `ChangeFilePosition()` | `Seek()` | `lseek()` | what works beyond 2 GiB depends on the file system |
| lock | the same | none; roughly a descriptor from `open()` with `O_PATH` | a lock can be exclusive, and it protects the object from deletion |
| `Rename()` | the same | `rename()` | never replaces an existing file |
| assign, `LIBS:` | the same | symbolic link, `$PATH` | one name can stand for several directories |

Four habits need attention, whichever system you come from:

**`CurrentDir()` is now `SetCurrentDir()`.** The old name is only a macro in `dos/obsolete.h`. The rule stays: give back the lock you found.

**`""` is the current directory.** `Lock("")` succeeds. An empty string from a bug is therefore a valid path, and a recursive delete with it does real harm. Linux programmers get a second surprise from `/`: at the start of a path it means "parent", and the root of the current volume is `:`.

**An open file cannot be deleted.** There is no `unlink()` of a file in use, and the replacement by rename is not atomic.

**Every process has its own `IoErr()`.** An AmigaOS process corresponds to a thread elsewhere, so this is like `errno`, which exists once per thread. The difference is that a successful DOS call may change the value too.

---

## FAQ

**Do I have to replace every old call?** No. `Lock()`, `Open()`, `Read()`, `Rename()` and most others are current. Replace those with the prefix `OBSOLETE`, and everything that handles a size or position in 32 bits.

**Why does my program hang at `Open()`?** Probably a requester waits for a volume that is not there, see [Requesters Block the Caller](#requesters-block-the-caller).

**Can I test code for big files on `RAM:`?** No. The RAM disk gets positions beyond 4 GiB wrong, see [Positions Beyond 4 GiB](#positions-beyond-4-gib).

**Is `FRead()` faster than `Read()`?** Only for small pieces, and not on every file system, see [Buffered and Unbuffered I/O](#buffered-and-unbuffered-io).

---

## What Is Not Known

How the buffered functions behave with files above 4 GiB, and how long buffered and direct I/O take on a real X5000. Neither was tested here.

---

## References

- SDK 54.25: `dos/dos.h`, `dos/errors.h`, `dos/obsolete.h`, `dos/dosextens.h`, `dos/filehandler.h`, `interfaces/dos.h`
- AutoDocs: `dos.doc` (`AAA-Compatibility-Notice`, `Open`, `FOpen`, `FGets`, `FReadLine`, `Lock`, `Fault`, `IoErr`, `ChangeFilePosition`, `GetFileSize`, `SetFileHandleAttr`, `NameFromLock`, `DosControl`), `dos.obsolete.doc`

## See Also

- [Examining Objects](examining_objects.md)
- [Starting Programs](starting_programs.md)
- [Processes](processes.md)
- [Shell and Scripts](shell_and_scripts.md)
- [Handlers and File Systems](handlers_and_filesystems.md)
- [File System Catalog](filesystem_catalog.md)
- [AmigaOS 4 for 3.x Programmers](../00_overview/os4_for_3x_programmers.md)
- [AmigaOS 4 for POSIX Programmers](../00_overview/os4_for_posix_programmers.md)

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
[^pathnames]: `dos.doc/Lock` for the forms of a name, with `""`, `:` and `PROGDIR:`; `dos.doc/Open` for `CONSOLE:`. The shared and exclusive lock, and the rule for directories from V53: `dos.doc/Lock` and `dos/dos.h`. The leading `/` for the parent directory is not in these entries; it is the rule of AmigaDOS since 1.x, described in the [DOS manual of Thomas Richter](https://ftp.fau.de/aminet/docs/misc/rkrm-dos.pdf) cited below.
[^modes]: `dos.doc/Open` and `FOpen`, and the comments at the three constants in `dos/dos.h`. `FOpen` states that `MODE_OLDFILE` opens "for buffered reading or writing". That a second `Open()` fails while a file is open with `MODE_NEWFILE` follows from the exclusive lock; it was not tried here.
[^lines]: `dos.doc/FGets` and `FReadLine`. Neither fragment of this section was run.
[^streams]: `dos.doc/Input`, `Output` and `ErrorOutput`. The buffer of the C library in front of the stream: observed with newlib, see the linked section.
[^fault]: `dos.doc/Fault` and `PrintFault`; numbers from `dos/errors.h`. The fragment was not run.
[^then]: [*Rom Kernel Reference Manual: DOS*, Thomas Richter](https://ftp.fau.de/aminet/docs/misc/rkrm-dos.pdf): limits of names and paths, buffers on the stack, packets, the Global Vector; [dos.library autodocs of 3.x](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node0138.html): `Seek`, `FRead`, `Exit`, `AllocDosObject`; [`dos/dos.h` of 3.x](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node05F8.html) for the fields.
[^others]: For 3.x: [dos.library autodocs of 3.x](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node0138.html) (`Read`, `FRead`, `IoErr`, `Seek`, `Lock`, `Rename`, `AssignAdd`). For Linux and POSIX: [open(2)](https://man7.org/linux/man-pages/man2/open.2.html) with `O_PATH`, [read(2)](https://man7.org/linux/man-pages/man2/read.2.html), [write(2)](https://man7.org/linux/man-pages/man2/write.2.html), [lseek(2)](https://man7.org/linux/man-pages/man2/lseek.2.html), [stdio(3)](https://man7.org/linux/man-pages/man3/stdio.3.html), [errno(3)](https://man7.org/linux/man-pages/man3/errno.3.html), [rename(2)](https://man7.org/linux/man-pages/man2/rename.2.html), [unlink(2)](https://man7.org/linux/man-pages/man2/unlink.2.html), [symlink(7)](https://man7.org/linux/man-pages/man7/symlink.7.html) and [environ(7)](https://man7.org/linux/man-pages/man7/environ.7.html).
