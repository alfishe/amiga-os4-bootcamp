[← Home](../README.md) · [DOS](README.md)

# Starting Programs — SystemTags, Captured Output, ReadArgs, Return Codes

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 FE; described for dos.library 53.158. Functions of V54 are marked

## Overview

To start another program, a program hands a command line to `IDOS->SystemTags()`. DOS starts a shell process for it, the shell finds the command, loads it and runs it, and your program gets the return code. It is the counterpart of `system()` in C.

This page shows the call in its plain form, then the three things that a program usually wants next: the **output** of the command, a command that runs **in the background**, and the other side of the same contract, reading **your own arguments** with `ReadArgs()` and returning a code that the caller can test.

A program is started in one of two ways, and it must cope with both. From a **Shell** it gets a line of text as its arguments, an input and an output stream, and a CLI structure that describes the shell. From **Workbench**, by a double click on its icon, it gets none of these: Workbench sends it a message with locks and names instead. This page covers the Shell side. What a program receives from Workbench is the subject of [Workbench Start](../08_gui/workbench_startup.md), and what the system does between the call and `main()` is in [Program Start](../04_executables/program_start.md).

You should know what a file handle and `IoErr()` are ([dos.library Overview](dos_overview.md)). Processes of your own, with a function as their body, are in [Processes](processes.md).

---

## Prerequisites

| You need | Where |
|---|---|
| file handles, `IoErr()`, `PrintFault()` | [dos.library Overview](dos_overview.md) |
| how the Shell finds a command, quoting and redirection | [Shell and Scripts](shell_and_scripts.md#which-file-runs-when) |
| what a process is | [Processes](processes.md#task-process-shell-process) |
| a cross compiler | [Cross-Compiling](../12_toolchain/cross_compiling.md) |

---

## Step 1: Run a Command and Wait

```c fragment
/* Excerpt: runs the command, returns when it has ended */
int32 rc = IDOS->SystemTags("Copy RAM:a RAM:b", TAG_DONE);
int32 error = IDOS->IoErr();      /* at once, before any other DOS call */
```

The call has three kinds of result:[^plain]

| `rc` | `IoErr()` | Meaning |
|---|---|---|
| −1 | the reason | no shell process could be started; the command did not run |
| 10 | 205, `ERROR_OBJECT_NOT_FOUND` | the shell ran, but found no command of this name |
| anything else | the secondary result of the command | the return code of the command: 0 for success, 5 for a warning, 10 for an error, 20 for a failure |

The second row is easy to miss, because a command may return 10 on its own account. Only the pair of 10 and 205 says "not found".

The string is a line as you would type it into a Shell window. The shell looks for the command on the resident list, in the current directory and in the directories of the path, which your program hands down from its own process; [Shell and Scripts](shell_and_scripts.md#which-file-runs-when) has the order. Redirection with `>` and `<` works. An argument with spaces needs double quotes, and a quote inside quotes is written `*"`, since the escape character of the Shell is the asterisk ([Step 4 there](shell_and_scripts.md#step-4-use-variables)).

Without tags the command uses the input, output and error streams of your process, and its current directory. That is right for a Shell command that calls another one. A program started from Workbench may have no usable streams at all, so a program with a window passes its own, as the next steps show. If your program prints with `printf()`, call `fflush(stdout)` before the call: the command writes directly, and your buffered text would otherwise appear after its output ([C Runtimes](../12_toolchain/c_runtimes.md#3-buffered-output-and-system)).

### Which Call for Which Purpose?

| You want to start | Use |
|---|---|
| a command line, with redirection and scripts | `SystemTags()` |
| a program as if its icon had been double-clicked | `OpenWorkbenchObject()` of workbench.library |
| a loaded segment list, inside your own process | `RunCommand()` |
| a function of your own program | `CreateNewProcTags()`, see [Processes](processes.md) |

Do not load a foreign program with `LoadSeg()` and start it with `CreateNewProcTags()`. The startup code of a program looks whether its process has a CLI structure. If not, it concludes that Workbench has started it, and waits for the startup message of Workbench. By default `CreateNewProcTags()` provides neither, so the program waits forever. The tag `NP_Cli, TRUE` attaches a CLI structure and so ends that wait; the autodoc names this use. You then pass the arguments with `NP_Arguments`, which needs a valid input stream, and you free the segment list yourself or with `NP_FreeSeglist`. Redirection, scripts and the search for the command remain the work of a shell, which is why `SystemTags()` is the normal call. `OpenWorkbenchObject()` has a weakness of its own: it can return success although the program could not be launched.[^owo]

---

## Step 2: Synchronous or in the Background

With `SYS_Asynch, TRUE` the call returns as soon as the shell process exists. The two modes differ in more than the waiting:[^system]

| | Synchronous | `SYS_Asynch, TRUE` |
|---|---|---|
| Returns | after the command | after the shell has started |
| Result | return code of the command | 0 |
| Not startable | −1 | −1 |
| `IoErr()` after a result other than −1 | secondary result of the command; 205 together with the result 10 means "command not found" | process ID (PID), from 51.77 |
| Streams you pass | stay open, you close them | **closed** by DOS, input and output; an error stream from `SYS_Error` only with `SYS_CloseError, TRUE` |
| Input or output you do not pass | the parent's are used | the parent's are used **and closed** |
| Error stream you do not pass | the parent's is used | none (`ZERO`); it is not inherited |

Who owns the file handles `in` and `out` that a program passes with `SYS_Input` and `SYS_Output`:

```mermaid
sequenceDiagram
    participant P as Program
    participant D as dos.library
    participant S as Shell process
    Note over P,S: synchronous
    P->>D: SystemTags(command, in, out)
    D->>S: run the command
    S-->>D: ended
    D-->>P: return code of the command
    P->>P: Close(in), Close(out)
    Note over P,S: with SYS_Asynch, TRUE
    P->>D: SystemTags(command, in, out)
    alt no shell could be started
        D-->>P: -1
        P->>P: Close(in), Close(out)
    else the shell has started
        D-->>P: 0, IoErr() is the process ID
        Note over P: in and out are no longer yours
        S->>S: runs the command
        S-->>D: ended
        D->>D: closes in and out
    end
```

The rows about streams are the ones that hurt. If the asynchronous call returns −1, all file handles that you passed still belong to you. If it returns 0, they no longer do. Never pass the same handle for two streams: it would be used, and in the background mode closed, twice.

A few commands, run synchronously:

| Command | Return value | `IoErr()` |
|---|---|---|
| `C:Version >NIL:` | 0 | 0 |
| `NoSuchCommand` | 10 | 205 |
| `Delete >NIL: RAM:nix` | 5 | 0 |
| `Quit 7` | 7 | 0 |

A missing command is *not* −1; that value means that no shell could be started. The asynchronous call tells you even less: with the missing command it returned 0 and a valid PID, and the error went only to the shell's output. If the result of a background command matters, call `SystemTags()` synchronously in a [child process](processes.md#basic-use) of your own.

`SYS_Input, ZERO` and `SYS_Output, ZERO` together give the command `NIL:` for both, from 53.65 on. That is the safe choice whenever the output is of no interest. `SYS_Output, ZERO` beside a real input handle means something else: the output goes to the stream of the input, which is how a command gets one console window for both. Pass the handle of the window as `SYS_Input` and `ZERO` as `SYS_Output`, never the same handle twice.

---

## Step 3: Capture the Output

The command writes to the file handle that you pass as `SYS_Output`. So open a file, pass its handle, wait, and read the file afterward. In the synchronous mode the handle stays yours.

The program below runs a command, by default `Version FULL`, and prints its output with line numbers. `T:` is the [assign](dos_overview.md#paths-and-names) for temporary files; the name contains the process ID from `GetPID()` (V53.58), so that two copies of the program do not share a file. The interfaces come from `-lauto`. It compiles; it was not run.

```c
#include <dos/dos.h>
#include <dos/dostags.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <stdio.h>

/* Run a command and wait. Its output goes into the file "name".
   Returns the result of SystemTags(); *error receives IoErr(). */
static int32 run_to_file(CONST_STRPTR command, CONST_STRPTR name, int32 *error)
{
    BPTR out = IDOS->Open(name, MODE_NEWFILE);

    if (out == ZERO) {
        *error = IDOS->IoErr();
        return -1;
    }
    int32 rc = IDOS->SystemTags(command,
        SYS_Input,  ZERO,               /* NIL:, from 53.65 on */
        SYS_Output, out,                /* a real handle: the capture */
        TAG_DONE);
    *error = IDOS->IoErr();             /* before Close() can change it */
    IDOS->Close(out);                   /* synchronous: still our handle */
    return rc;
}

/* Print a text file line by line. Returns 0 or a DOS error code. */
static int32 print_lines(CONST_STRPTR name)
{
    char   line[256];
    uint32 number = 0;
    BPTR   fh = IDOS->FOpen(name, MODE_OLDFILE, 0);   /* 0: default buffer */

    if (fh == ZERO)
        return IDOS->IoErr();
    while (IDOS->FGets(fh, line, sizeof(line)) != NULL)   /* NULL: end or error */
        printf("%3lu: %s", ++number, line);           /* the line end is kept */
    IDOS->FClose(fh);
    return 0;
}

int main(int argc, char **argv)
{
    CONST_STRPTR command = argc > 1 ? argv[1] : "Version FULL";
    char  name[64];
    int32 error = 0;

    snprintf(name, sizeof(name), "T:capture.%lx",
             IDOS->GetPID(NULL, GPID_PROCESS));

    int32 rc = run_to_file(command, name, &error);
    if (rc == -1) {
        IDOS->PrintFault(error, "not started");
        IDOS->Delete(name);             /* may exist, empty; no harm if not */
        return RETURN_FAIL;
    }
    if (rc == RETURN_ERROR && error == ERROR_OBJECT_NOT_FOUND)
        printf("no such command: %s\n", command);
    else
        printf("return code %ld\n", rc);

    error = print_lines(name);
    IDOS->Delete(name);
    if (error != 0) {
        IDOS->PrintFault(error, name);
        return RETURN_ERROR;
    }
    return RETURN_OK;
}
```

Three details of it carry over to other programs:

- **Errors are a second stream.** Without `SYS_Error` the command uses the error stream of your process. A command that has no error stream writes its error texts to its normal output, so many messages land in the file anyway. To be sure, open a second file and pass it as `SYS_Error`; do not pass the same handle twice.
- **`FGets()` keeps the line end** and cuts a line that is longer than the buffer into pieces. It returns `NULL` at the end of the file and after an error alike; the autodoc names no way to tell the two apart, and the example treats both as the end. `FReadLine()` takes lines of any length; see [Reading Text Lines](dos_overview.md#reading-text-lines).
- **The file is read after the command has ended.** For the output of a command that runs for minutes, this is too late. Then use a pipe.

### A Pipe Instead of a File

`PIPE:` is a stream device of the system: what one process writes into `PIPE:name`, another reads from the same name, in order. The buffer holds 4 KiB by default. **A writer that fills it waits until a reader takes data out, and a reader waits until data arrives.** The process that writes and the one that reads must not be the same.[^pipe]

This rules out the synchronous call. Your program would wait for the command, the command would wait for room in the pipe, and nobody would read. Start the command in the background and read while it runs:

```c fragment
/* Excerpt, not run: the name must be unique and begin with a letter */
BPTR out = IDOS->Open("PIPE:capture", MODE_NEWFILE);   /* writing end */
BPTR in  = IDOS->Open("PIPE:capture", MODE_OLDFILE);   /* reading end */

if (out != ZERO && in != ZERO &&
    IDOS->SystemTags(command, SYS_Asynch, TRUE,
                     SYS_Input, ZERO, SYS_Output, out, TAG_DONE) == 0) {
    out = ZERO;                         /* DOS closes it with the command */
    while ((got = IDOS->Read(in, buffer, sizeof(buffer))) > 0)
        /* ... use got bytes ... */;
}
if (out != ZERO) IDOS->Close(out);      /* only if the start failed */
if (in  != ZERO) IDOS->Close(in);
```

It is a fragment because one thing it depends on is not documented: what `Read()` returns when the writing end has been closed. The loop assumes 0, the usual end of a stream. The manual of the system does not say it, and it was not tested here. Until you have seen it work on your target, the temporary file is the way that needs no assumption.

---

## Step 4: Stop a Background Command

The program starts a command, waits one second and then sends Ctrl-C. It uses only the PID, never a `struct Process *`. The interfaces come from `-lauto`.

```c
#include <dos/dos.h>
#include <dos/dosextens.h>
#include <dos/dostags.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <utility/hooks.h>
#include <stdio.h>

/* Runs once per process, under the lock of the process list. */
static int32 signal_pid(struct Hook *hook, APTR pid, struct Process *proc)
{
    if (proc->pr_ProcessID != (uint32)pid)
        return FALSE;                       /* continue */
    IExec->Signal(&proc->pr_Task, (uint32)hook->h_Data);
    return TRUE;                            /* found, stop */
}

/* mask 0 only asks whether the process exists. */
static BOOL signal_process(uint32 pid, uint32 mask)
{
    struct Hook hook = { .h_Entry = (HOOKFUNC)signal_pid, .h_Data = (APTR)mask };
    return IDOS->ProcessScan(&hook, (APTR)pid, 0) != 0;
}

int main(int argc, char **argv)
{
    CONST_STRPTR command = argc > 1 ? argv[1] : "Wait 10";
    int32 limit = 50;                       /* ticks of 1/50 s: one second */

    int32 result = IDOS->SystemTags(command,
        SYS_Asynch, TRUE,
        SYS_Input,  ZERO,                   /* NIL:, from 53.65 on */
        SYS_Output, ZERO,
        TAG_DONE);
    uint32 pid = IDOS->IoErr();             /* PID, or the error for -1 */

    if (result == -1) {
        IDOS->PrintFault(pid, command);
        return RETURN_ERROR;
    }
    printf("process %lu\n", pid);
    while (signal_process(pid, 0) && limit-- > 0)
        IDOS->Delay(1);
    if (signal_process(pid, SIGBREAKF_CTRL_C)) {
        printf("still running, sent Ctrl-C\n");
        while (signal_process(pid, 0))      /* a program may ignore Ctrl-C */
            IDOS->Delay(1);
    }
    printf("ended\n");
    return RETURN_OK;
}
```

With the default argument it prints:[^limit]

```text
process 407
still running, sent Ctrl-C
ended
```

`ProcessScan()` (V51.75) holds a shared lock on the process list. No process can appear or vanish while the hook runs, so the pointer is safe there, and only there. The hook must not start a process or wait for one: that is a deadlock. A *hook* is a structure with a function pointer and a data word, see [utility.library](../11_libraries/utility_library.md).

Before 54.121 a process that was just created may not be in the list yet; a shell started with `SystemTags()` was found at once. Polling with `Delay()` keeps the example short; `Delay()` counts in ticks of 1/50 s. In a real program, `NotifyProcListChange()` sends you a signal for each change.

---

## Reading Your Own Arguments: ReadArgs()

A program started from a Shell gets its arguments twice. The C library splits the line at spaces and passes the pieces as `argc` and `argv`, as on any system. And `IDOS->ReadArgs()` parses the same line by a **template**, the way every command of the system does it. Plain `argv` is enough for a program with one or two fixed arguments. Use `ReadArgs()` when the program is a Shell command for other people: users then get keywords in any order, `name=value`, numbers that are checked, and the template as help when they type `command ?`.[^readargs]

A template is a list of names separated by commas. Each name may carry modifiers, and each fills one slot of an array of `int32`:

| In the template | Meaning | Array slot after success | When the argument is absent |
|---|---|---|---|
| `NAME` | a string, by position or as `NAME=x` | `STRPTR` | 0 (`NULL`) |
| `NAME/A` | required; `ReadArgs()` fails without it | as for its type | cannot happen |
| `NAME/K` | only with its keyword: `NAME x` or `NAME=x` | `STRPTR` | 0 |
| `NAME/N` | a decimal number, checked | `int32 *`, a pointer to the number | 0 |
| `NAME/S` | a switch | non-zero | 0 |
| `NAME/T` | a toggle, needs `yes`, `no`, `on` or `off` | non-zero or 0 | the slot keeps its old value |
| `NAME/F` | the rest of the line, keywords included | `STRPTR` | 0 |
| `NAME/M` | all strings that belong to no other name; once per template | `STRPTR *`, an array that ends with `NULL` | 0 |
| `N=NAME` | `N` as a short form of `NAME` | | |

Modifiers combine: `LINES/K/N` is a number that needs its keyword. The trap of the table is `/N`: the slot holds a **pointer** to the number, not the number, so that 0 can mean "not given".

The program below is a small `Type`: it prints files, optionally only the first lines. It links with `-lauto`; it compiles and was not run.

```c
#include <dos/dos.h>
#include <dos/rdargs.h>
#include <proto/dos.h>
#include <stdio.h>

#define TEMPLATE "FILE/A/M,LINES/K/N,NUMBER/S"
enum { ARG_FILE, ARG_LINES, ARG_NUMBER, ARG_COUNT };

static int32 show(CONST_STRPTR name, int32 lines, BOOL number)
{
    char  line[256];
    int32 count = 0;
    BPTR  fh = IDOS->FOpen(name, MODE_OLDFILE, 0);

    if (fh == ZERO)
        return IDOS->IoErr();
    while (count != lines && IDOS->FGets(fh, line, sizeof(line)) != NULL) {
        count++;
        if (number)
            printf("%4ld ", count);
        fputs(line, stdout);
    }
    IDOS->FClose(fh);
    return 0;
}

int main(int argc, char **argv)
{
    int32 args[ARG_COUNT] = { 0 };          /* clear it: absent means 0 */
    int   rc = RETURN_OK;

    if (argc == 0)                          /* started from Workbench: */
        return RETURN_FAIL;                 /* no command line to parse */

    struct RDArgs *rd = IDOS->ReadArgs(TEMPLATE, args, NULL);
    if (rd == NULL) {
        IDOS->PrintFault(IDOS->IoErr(), argv[0]);   /* e.g. 116: argument missing */
        return RETURN_FAIL;
    }

    CONST_STRPTR *files = (CONST_STRPTR *)args[ARG_FILE];        /* /M */
    int32 lines = args[ARG_LINES] ? *(int32 *)args[ARG_LINES]    /* /N */
                                  : -1;                          /* all */
    BOOL  number = args[ARG_NUMBER] != 0;                        /* /S */

    for (uint32 i = 0; files[i] != NULL && rc == RETURN_OK; i++) {
        int32 error = show(files[i], lines, number);
        if (error != 0) {
            IDOS->PrintFault(error, files[i]);
            rc = RETURN_ERROR;
        }
    }
    IDOS->FreeArgs(rd);                     /* frees the strings too */
    return rc;
}
```

Called as `show S:Startup-Sequence LINES 3 NUMBER`, as `show NUMBER LINES=3 S:Startup-Sequence` or with several files, it fills the same slots.

Mind these rules:

1. **Clear the array first.** `ReadArgs()` writes only the slots of arguments that were given.
2. **The strings belong to `ReadArgs()`.** They are valid until `FreeArgs()`, so call it last, on every way out after a success.
3. **A failure returns `NULL`** and leaves the reason in `IoErr()`; `PrintFault()` turns it into the text a user expects, for example for a missing required argument or a number that is none.
4. **`ReadArgs()` reads the line from the input stream of the process**, where the Shell has put it. A program started from Workbench has no such line. Test `argc == 0` and take the options from the icon instead; [Workbench Start](../08_gui/workbench_startup.md) shows how.
5. **A program with `argv` and `ReadArgs()` together is normal.** Examples of the SDK call `ReadArgs()` inside `main()`.

The same templates describe the arguments of a script (`.KEY`, see [Shell and Scripts](shell_and_scripts.md#step-3-take-arguments)) and of an ARexx command ([Scripting with ARexx and Python](../11_libraries/scripting_arexx_python.md)).

---

## Return Codes

The value that `main()` returns is what the caller gets from `SystemTags()`, and what a script tests with `If WARN`. Four values are agreed on:

```c sdk=dos/dos.h
#define RETURN_OK      0  /* No problems, success */
#define RETURN_WARN    5  /* A warning only, ie; for the shell 'IF' command */
```

`RETURN_ERROR` is 10 and `RETURN_FAIL` is 20. A script stops by default at 10 or more ([Step 6 of Shell and Scripts](shell_and_scripts.md#step-6-handle-errors)). Give the reason as a second value: call `IDOS->SetIoErr(code)` as the last DOS call before the return, and the caller finds it in `IoErr()`. Never return −1, which is reserved for "could not be started"; [Processes](processes.md#5-the-reserved-1-return-values-outside-the-convention) shows what becomes of it.

---

## When to Start a Program, and When Not

| Situation | Use |
|---|---|
| a system command does the job: `Copy`, `MakeDir`, `Assign` | often the DOS function behind it is shorter and reports errors better: `CreateDirTree()`, `Rename()`, `AssignLock()` |
| a program of somebody else, with arguments | `SystemTags()`, synchronous |
| the same, and the window must stay alive | `SystemTags()` synchronous in a [child process](processes.md), or asynchronous if the result does not matter |
| a helper that outlives your program | `SystemTags()` with `SYS_Asynch`, both streams `ZERO` |
| open a document with the program the user has chosen for it | `OpenWorkbenchObject()` |
| a part of your own program | `CreateNewProcTags()` with a function |

Starting a process costs about 2 ms in the emulator, and loading the command comes on top.[^cost] For something that happens once this does not matter; for a loop over a thousand files call the function, not the command.

---

## Best Practices

1. Read `IoErr()` directly after `SystemTags()`, and treat −1, the pair 10 and 205, and the rest as three different results.
2. Pass both streams to an asynchronous `SystemTags()`, and do not close them after success.
3. Never pass one handle for two streams.
4. Capture output in a file under `T:` with the process ID in its name, and delete the file afterward.
5. Put arguments with spaces into double quotes when you build a command line, and write a quote inside as `*"`.
6. Refer to a started process by its PID, and touch its structure only inside a `ProcessScan()` hook.
7. In your own commands, parse with `ReadArgs()`, clear the array before, call `FreeArgs()` after.
8. Return `RETURN_OK`, `RETURN_WARN`, `RETURN_ERROR` or `RETURN_FAIL`, and set the reason with `SetIoErr()`.

---

## Pitfalls

### 1. The Stolen Streams: Asynchronous `SystemTags()` Without Streams

```c fragment
/* WRONG: excerpt. DOS closes the Input() and Output() of this process */
IDOS->SystemTags("Copy a b", SYS_Asynch, TRUE, TAG_DONE);

/* RIGHT */
IDOS->SystemTags("Copy a b", SYS_Asynch, TRUE,
                 SYS_Input, ZERO, SYS_Output, ZERO, TAG_DONE);
```

**Why it fails**: in the background mode the shell closes its input and output at the end, also when they are the ones it inherited from you. The same handle for input and output is wrong as well: it is closed twice.

### 2. The Full Pipe: Synchronous Capture Through `PIPE:`

```c fragment
/* WRONG: excerpt. Hangs as soon as the command prints more than the buffer */
IDOS->SystemTags(command, SYS_Output, pipe_out, TAG_DONE);
while (IDOS->Read(pipe_in, buffer, sizeof(buffer)) > 0) { /* ... */ }
```

**Why it fails**: the command waits for room in the pipe, and the only reader waits for the command. Use a file, or `SYS_Asynch`, as in [A Pipe Instead of a File](#a-pipe-instead-of-a-file).

### 3. The Number That Is a Pointer: Reading a `/N` Slot Directly

```c fragment
/* WRONG: excerpt. Prints an address */
printf("%ld lines\n", args[ARG_LINES]);

/* RIGHT */
if (args[ARG_LINES] != 0)
    printf("%ld lines\n", *(int32 *)args[ARG_LINES]);
```

**Why it fails**: a number slot holds a pointer, so that an absent argument can be told from the number 0.

### 4. The Unquoted Name: Building a Command Line From a File Name

```c fragment
/* WRONG: excerpt. "My Letter" becomes two arguments */
snprintf(command, sizeof(command), "Type %s", name);

/* RIGHT, as long as the name contains no quote or asterisk */
snprintf(command, sizeof(command), "Type \"%s\"", name);
```

**Why it fails**: the shell splits the line at spaces. A name may also contain `"` and `*`, which need the escape `*` in front. Where a DOS function can do the job, it takes the name as it is.

---

## Compared With Other Systems

| Linux and POSIX | AmigaOS 3.x | AmigaOS 4 | Where the comparison ends[^others] |
|---|---|---|---|
| `system()` | `SystemTagList()`, `Execute()` | `SystemTags()` | −1 means "no shell"; a missing command is 10 with `IoErr()` 205, where a POSIX shell returns 127 |
| `posix_spawn()`, `fork()` and `exec()` | `SystemTagList()` with `SYS_Asynch` | the same, plus the PID in `IoErr()` | the program runs in the same address space; there is no `exec()` that replaces the caller |
| `popen()` | `PIPE:` by hand | `PIPE:` by hand, or a temporary file | no call returns a stream connected to the command |
| `waitpid()` | none | synchronous call, or a death message for a child of your own | an asynchronous shell process reports no result to anybody |
| `getopt()` | `ReadArgs()` | `ReadArgs()` | keywords in place of `-x` options; the template doubles as the help text |
| exit status 0 to 255 | `RETURN_OK` to `RETURN_FAIL` | the same | a second value travels in `IoErr()` |

---

## FAQ

**How do I get the return code of a background command?** Not from the asynchronous call. Call `SystemTags()` synchronously in a child of your own and take the result from its death message; see [Processes](processes.md#six-ways-to-learn-of-the-end).

**Where does the output go if I pass nothing?** To the output of your process. If that is a Shell window, into this window; for a program started from Workbench see [Workbench Start](../08_gui/workbench_startup.md).

**Can I pass a file name with spaces?** Yes, in double quotes; see pitfall 4.

**May I use `system()` of the C library instead?** Yes, for the plain synchronous case. Empty the output buffer of `printf()` first, see [C Runtimes](../12_toolchain/c_runtimes.md#3-buffered-output-and-system); how each runtime maps the result was not examined here.

**How does my program learn that it was started from Workbench?** `argc` is 0. The rest is in [Workbench Start](../08_gui/workbench_startup.md).

---

## What Is Not Known

What a reader of `PIPE:` gets when the writer closes its end, and whether a pipe may be opened for reading before anything was written to it: the manual does not say, and neither was tried. What `SystemTags()` costs on real hardware.

---

## References

- SDK 54.25: `dos/dostags.h` (`SYS_` tags), `dos/rdargs.h`, `dos/dos.h` (return codes), `dos/dosextens.h`
- AutoDocs: `dos.doc` (`System`, `ReadArgs`, `FreeArgs`, `FGets`, `ProcessScan`, `RunCommand`), `workbench.doc/OpenWorkbenchObjectA`
- [AmigaOS Manual: AmigaDOS Advanced Features](https://wiki.amigaos.net/wiki/AmigaOS_Manual:_AmigaDOS_Advanced_Features), "Using PIPE:"

## See Also

- [Processes](processes.md)
- [Shell and Scripts](shell_and_scripts.md)
- [dos.library Overview](dos_overview.md)
- [Program Start](../04_executables/program_start.md)
- [Workbench Start](../08_gui/workbench_startup.md)
- [AmigaOS 4 for POSIX Programmers](../00_overview/os4_for_posix_programmers.md)

[^plain]: `dos.doc/System` for −1 and the return code. The pair 10 and 205 for a missing command was observed on the emulated AmigaOne X5000 with dos.library 53.158, as were all results in the tables of this article.
[^owo]: The test of the startup code: [Program Start](../04_executables/program_start.md#start-from-workbench). `NP_Cli`, `NP_Arguments` and `NP_FreeSeglist`: `dos.doc/CreateNewProc`. The weakness of `OpenWorkbenchObject()` is documented in `workbench.doc/OpenWorkbenchObjectA`.
[^system]: `dos.doc/System` for the rules about streams, `ZERO` and the process ID; the results in the table of commands were observed on the running system.
[^pipe]: [AmigaOS Manual: AmigaDOS Advanced Features](https://wiki.amigaos.net/wiki/AmigaOS_Manual:_AmigaDOS_Advanced_Features), "Using PIPE:": first in, first out, "at least a 4 KB buffer per pipe-name", the waiting of both sides, and "the source and destination processes cannot be the same". The module is `L:queue-handler`, see the [File System Catalog](filesystem_catalog.md#device-names-and-their-modules).
[^limit]: This example was run on the emulated X5000 with dos.library 53.158, where the shell was found in the list at once. The rule for versions before 54.121: `dos.doc/ProcessScan`.
[^readargs]: `dos.doc/ReadArgs` for the template, the modifiers and the content of each slot; `dos/rdargs.h` for the prompt with the template. SDK examples that call it from `main()`: `Examples/PPP/ppp_sample.c`, `Examples/AHI/Extras/CloneAudioModes/CloneAudioModes.c`.
[^cost]: Time of `CreateNewProcTags()` on the emulated X5000, see [Processes](processes.md#start-is-not-immediate); the cost of a whole `SystemTags()` call was not measured.
[^others]: For 3.x: [dos.library autodocs of 3.x](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node0138.html) (`SystemTagList`, `Execute`, `ReadArgs`). For Linux and POSIX: [system(3)](https://man7.org/linux/man-pages/man3/system.3.html), [posix_spawn(3)](https://man7.org/linux/man-pages/man3/posix_spawn.3.html), [popen(3)](https://man7.org/linux/man-pages/man3/popen.3.html), [wait(2)](https://man7.org/linux/man-pages/man2/wait.2.html) and [getopt(3)](https://man7.org/linux/man-pages/man3/getopt.3.html); the exit status 127 for a command that was not found: [bash(1)](https://man7.org/linux/man-pages/man1/bash.1.html), "Exit Status".
