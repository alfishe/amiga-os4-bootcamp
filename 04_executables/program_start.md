[← Home](../README.md) · [Executables, Linking and 68k Code](README.md)

# Program Start — from the Shell or Workbench to main()

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE (dos 53.158 and 54.112, elf.library 53.27); statements read from the autodocs of SDK 54.25 are marked as such

## Overview

Between the Return key in a Shell and the first line of `main()` lie eight stations: the command is looked up, the file is read, relocated and protected, shared objects are added, a stack is made, sometimes a process is created, and the C library prepares itself. Each station runs in a known process, needs known helpers and takes known locks. This page walks through them in order, for a start from the Shell, with `Run`, from Workbench, and for a 68k program.

Type `Dir` and nothing new appears in the task list. That is the first surprise for a programmer from Linux: **a command typed in a Shell runs inside the Shell's own process**, on a new stack, and returns into it like a subroutine. Only `Run`, a script started in the background or a double click create a process. So "which process hangs" has two different answers for what looks like the same event.

The second surprise is how many strangers a start depends on. One process loads all libraries from disk for the whole system, one task per disk port moves the blocks, one semaphore guards the list of processes, and the stack of every command comes from the page layer of the kernel, where the kernel deadlock K1 lives. When "the machine is fine, but no program starts any more", one of these has stopped, and the station at which a start stands tells which.

The details of each station are in the article that owns it; this page gives the order, the actors and the places to wait. You should know what a process is ([Processes](../05_dos/processes.md)) and what a seglist is ([ELF Executables](elf_executables.md)).

## The Four Ways to Start

| Start | Process that loads the file | Process that runs `main()` | New process | Name in the task list |
|---|---|---|---|---|
| Command typed in a Shell | the Shell | **the same Shell** | no | that of the Shell, e.g. `Shell Process`; the name of the command is in the CLI structure, not in the task |
| `Run command`, script in the background | a new shell process made by `System()` | that new process | yes | `Background CLI` |
| `SystemTags()` from a program | the shell process that `SystemTags()` creates | that process | yes | `Background CLI` in the examined logs; not checked for every caller |
| Double click, `OpenWorkbenchObject()`, list of `WBStartup` | not examined: `Workbench` or a helper of it | a new process | yes | the name of the program |

The first three rows are the two ways of the autodoc: the Shell starts synchronous commands with `RunCommand()` and asynchronous ones with `System()`. All of them, and `CreateNewProc()` too, end in one internal function, `Internal_RunCommand()`, which allocates the stack and calls the entry point.[^ways]

In a crash or hang report this is why a command appears as `Shell Process` in one case and as `Background CLI` in another, see [Reading Crash Logs](../13_diagnostics/crash_logs.md#the-task-name-is-background-cli).

## A Native Start from the Shell, Station by Station

```mermaid
sequenceDiagram
    participant S as Shell process:<br/>dos.library, elf.library
    participant D as Disk driver<br/>task
    participant K as exec:<br/>memory, pages
    participant R as ramlib
    participant P as Program:<br/>_start, main()
    Note over S: 1 look up the command
    S->>D: 2 LoadSeg(): read the file
    D-->>S: blocks not in the cache
    S->>K: 3 allocate, relocate,<br/>protect
    opt 4 DT_NEEDED entries
        S->>D: read each shared object
    end
    S->>K: 5 NewStackRun():<br/>map a stack
    S->>P: 6 call _start,<br/>same task
    Note over P: 7 C library set-up
    P->>R: 8 OpenLibrary() of a<br/>library not in memory
    R->>D: LoadSeg() on ramlib
    R-->>P: library base
    Note over P: constructors, main()
    P-->>S: return code
    S->>K: unmap the stack,<br/>unload the seglist
```

*The Shell process and the program are one task: the program's lane is drawn apart only to show whose code runs. The disk driver and `ramlib` are tasks of their own, and a start waits whenever one of them does not answer.*

### 1. Find the Command

The Shell looks for the name on the resident list, in the current directory and in the directories of `Path`, in this order; the first hit wins. A file with the script bit is read as text by the same Shell and never reaches the loader. [Shell and Scripts](../05_dos/shell_and_scripts.md#which-file-runs-when) has the flow.

Every path with a device, volume or assign name is resolved through the DosList, which the Shell reads under the shared lock of that list. A process that died while holding the DosList stops every start here, and every other `Lock()` and `Open()` as well ([Inside dos.library](../05_dos/dos_internals.md#where-the-whole-system-can-stop)).

### 2. Read the File

`LoadSeg()` opens the file and reads it. On the examined file systems the code of the file system runs **on the calling process**, here the Shell, through a vector port; the handler process is not needed for a read. Behind it stands the driver of the disk: a block that is not in the cache is fetched by the port task of the SATA driver, and the caller waits for its reply. [System Processes](../03_exec/system_processes.md#which-tasks-block-what) shows both in a test: with `p5020sata.device Port 0` suspended, a read from the system disk that was not cached waited; with the file system's own process suspended, files could still be read.

A handler that works with packets only, or a volume on a network, adds its handler process to the chain: the caller waits in `DoPkt()` without a time limit.

### 3. Load and Relocate

`LoadSeg()` passes an ELF file to elf.library and a HUNK file to hunk.library. Both are Kickstart modules and are in memory. The seven steps of the ELF loader are described in [How a Program Is Loaded](elf_executables.md#how-a-program-is-loaded): allocate a block for each part, read the sections, apply the relocations, make code and constants read-only through the MMU interface of exec, register the seglist.

All of it runs on the calling process. The allocations go through the normal allocator of exec and take its locks for a short time each, among them the VM area lock ([Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md#lookup-identifying-a-lock)).

### 4. Shared Objects

Most programs skip this station. A program with a `.dynamic` section names the objects it needs in `DT_NEEDED` entries, and elf.library searches and loads each of them, recursively, before the relocations are applied: more file reads as in station 2, more allocations as in station 3 ([How a Dynamic Program Starts](shared_objects.md#how-a-dynamic-program-starts)).

Two ways to wait begin here. For an object that is not found, elf.library opens a **requester** through intuition.library before it returns the error, and the start waits for a click, also when nobody can see the requester ([pitfall 2 there](shared_objects.md#2-the-requester-nobody-sees), and defect [L1](../13_diagnostics/known_defects.md#l1-missing-shared-object) for what can follow the click). A symbol that cannot be resolved is not reported at the start at all: the first call of the function opens a requester, and the process is then suspended forever ([pitfall 1 there](shared_objects.md#1-the-silent-missing-symbol-found-at-the-first-call)).

### 5. Make the Stack

`RunCommand()` chooses the stack size, the largest of five requests ([Stack Size](elf_executables.md#stack-size-where-the-number-comes-from)), and runs the entry point on a new stack with `NewStackRun()`. That function does not use the normal allocator: it maps pages for the stack, with guard pages below, directly through the page layer of the kernel, and unmaps them when the command returns.[^stack]

This is the station of defect [K1](../13_diagnostics/known_defects.md#k1-deadlock-in-the-pager). Mapping takes the page lock and then the backend lock, unmapping takes them in the other order. One Shell that starts a command at the moment when the command of another shell process ends can leave both waiting for each other, and every later allocation of the system waits behind them. [Hang 1](../03_exec/kernel_locks_and_deadlocks.md#hang-1-page-lock-against-backend-lock) shows the sequence and the observed case, which had exactly these two actors: a `Shell Process` and a `Background CLI`.

### 6. Enter the Program

The entry point `_start` is called with the argument string in `r3`, its length in `r4` and the exec base in `r5`, still on the Shell's process. While the command runs, the process carries the command's seglist in `pr_CurrentSeg`, its arguments and its stack size; `RunCommand()` restores these fields afterwards.[^entry]

No process is created for a synchronous command, so by our reading the list of processes and its semaphore `DosCliProc` are not needed for it: the autodoc describes `RunCommand()` as running "from the calling process context". **This was not traced, and one note of the same autodoc speaks against taking it for granted**: every command started through `RunCommand()` generates a "process list change signal" (`NotifyProcListChange()`, V51.81). The Shell therefore passes code that deals with the process list at each command; whether that code takes the semaphore is not known.

### 7. The C Library Starts

The startup code linked into the program opens utility.library and newlib.library, hands over to newlib, and newlib builds the C context, opens the standard streams and splits the arguments ([Start-up](../12_toolchain/c_runtimes.md#start-up)). Both libraries are in memory on a running system, so no disk is needed. If newlib.library is older than the program requires, the start ends here with a message and return code 20.

A program built with clib2 does the same work with code of its own. One built with clib4 needs the file `clib4.library`, which is not part of the system and normally comes from disk, through the next station.

### 8. Constructors and -lauto

Before `main()`, the constructors run. With `-lauto` these are the functions that open the libraries the program uses ([Cross Compiling](../12_toolchain/cross_compiling.md)). A library that is already in memory is opened at once. One that is not must be loaded, and **every load from disk in the whole system is done by the one process `ramlib`**, one after the other: `ramlib` calls `LoadSeg()` for the library, stations 2 and 3 again on its own task, and runs the init code of the library.

So a start waits here when `ramlib` is busy: with the init code of some other library that waits for a requester, with a disk that does not answer, or because `ramlib` itself was caught by K1. A library that is not found costs time as well: `ramlib` searches several directories before `OpenLibrary()` returns `NULL`.

Then `main()` runs.

## Run, SystemTags() and Other New Processes

`Run command` and `SystemTags()` put two stations before the eight: a process is created, and a shell is started in it that reads the command line. The loading (stations 1 to 4) then happens **in the new process**, not in the caller, which is why a caller of an asynchronous `SystemTags()` returns at once, also for a command that does not exist.

Creating a process is described in [The Life of a Process](../05_dos/dos_internals.md#the-life-of-a-process): the creator allocates and fills the `struct Process`, opens the default streams and adds the task; the new process enters itself into the process list under the semaphore `DosCliProc`, exclusively, and then calls the code on the user stack with `NewStackRunTags()`. At its end it leaves the list under the same semaphore.

| Added station | Runs on | Needs | Waits when |
|---|---|---|---|
| Create the process: structure, streams, task stack | the caller | memory; `NIL:` or the given streams | allocations wait (K1, K2) |
| Enter the process list | the new process | `DosCliProc`, exclusive | a holder of `DosCliProc` does not return, for example a hook of `ProcessScan()` |
| Start a shell for the command line | the new process | the shell segment, a Kickstart module | |
| Stations 1 to 8 | the new process | as above | as above |
| End: `NP_ExitCode`, leave the list, cleanup, unload, death message | the new process | `DosCliProc`, exclusive, once more | as for entering; the parent waits if it waits for the death message |

A new process does not start at once. In the emulator `CreateNewProcTags()` returned after 1.2 to 2.2 ms, and the child's function began 0.5 to 2.5 ms after that ([Start Is Not Immediate](../05_dos/processes.md#start-is-not-immediate)).

A program must not be started by `LoadSeg()` plus `CreateNewProcTags()` without further care: startup code that finds no CLI structure waits for a Workbench startup message, forever if nobody sends one ([Starting Other Programs](../05_dos/processes.md#starting-other-programs)).

## Start from Workbench

A double click is a start without a Shell: no command line, no CLI structure. Instead the program gets a message.

1. Workbench finds the program file: for a tool icon the file itself, for a project icon the default tool named in the icon. `OpenWorkbenchObject()` does the same on request of a program and also searches the Shell path.[^wbfind]
2. The file is loaded with the loader of stations 2 to 4. In which process is **not examined**: the processes that the `WBStartup` list starts have `Workbench` as their parent, and that is all the logs show.
3. A new process is created, named after the program, with the stack size from the icon (`do_StackSize`). For programs without a valid number Workbench uses a default of its own, 4096 bytes by the autodoc; the minimum from the DOS preferences applies on top, by our reading of the rule for `NP_StackSize`.[^wbstack]
4. Workbench sends a `struct WBStartup` message to the message port of the new process, `pr_MsgPort`. It carries the seglist and the list of arguments: the program itself first, then every icon that was selected with it, each as a lock on a directory and a name. The field `sm_ToolWindow`, a "description of window" by the comment in the header, is reserved, and nothing is passed in it.
5. The startup code of the program sees that `pr_CLI` is zero, **waits for that message** before it does anything else, and keeps it. The SDK header puts the rule strictly: no library may be opened and no DOS function called before the message is fetched.
6. At the end the startup code replies to the message. After the reply the program must touch nothing: Workbench may unload its code at once.[^wbmsg]

```mermaid
sequenceDiagram
    participant W as Workbench
    participant N as New process:<br/>startup code
    participant M as main()
    W->>W: find tool, LoadSeg()
    W->>N: create the process, stack size from the icon
    W->>N: PutMsg(): struct WBStartup to pr_MsgPort
    N->>N: pr_CLI is zero: WaitPort(), GetMsg()
    N->>M: C library set-up, constructors, main()
    M-->>N: return
    N-->>W: ReplyMsg() as the last action
    W->>W: release arguments, unload the code
```

What the program does with the message, how it reads its tool types and arguments, and what the C libraries make of `argc` and `argv` in this case, is the subject of [Workbench Start](../08_gui/workbench_startup.md).

Stations 7 and 8 are the same as for a Shell start, with one addition: a newlib program that writes to standard output gets a console window ([Start-up](../12_toolchain/c_runtimes.md#start-up)), and opening a `CON:` window needs the console handler and, with compositing, `compose.task`.

What blocks Workbench itself while it starts a program was not measured. Copying runs in the helper `AsyncWB` so that the `Workbench` process stays free ([System Processes](../03_exec/system_processes.md#workbench)); whether loading a program does is not known. `OpenWorkbenchObject()` can report success although the program was not launched ([Processes](../05_dos/processes.md#starting-other-programs)), so its result does not tell.

## What a 68k Start Adds

A HUNK file takes the same road, with hunk.library at station 3, and with four additions. [68k Code and Petunia](petunia_68k.md#how-a-68k-program-runs) describes the emulation itself.

| Addition | Where | Can it wait? |
|---|---|---|
| The file is compared, by size and checksum, with the list `DEVS:applications.dos` | dos.library, after the load | reads of that file as in station 2. When and how often the list is read, at each start or once, was not examined |
| An entry there with `RUNOPTION` 2 or 3 denies the program with a message, or asks | dos.library | **yes**: a requester. A start from a script waits for a click like at station 4 |
| The stack is locked in memory, as if `NP_LockStack` were set | exec, when the stack is made | `LockMem()` is among the users of the VM area lock ([list](../03_exec/kernel_locks_and_deadlocks.md#who-takes-the-vm-area-lock)); no wait was observed |
| The code is translated by Petunia, or interpreted | not examined | not known |

Open for the last row: in whose context Petunia translates, and where the translated code is kept. No task of Petunia's own appears in the task lists of the examined systems ([System Processes](../03_exec/system_processes.md)), which suggests the process of the program itself; that is a conclusion from the absence, not an observation. Whether the memory for translated code comes from the normal allocator or from the page layer, and with it whether a 68k start is more exposed to K1 than a native one, was not examined.

Every call of the 68k program into a system library crosses into native code ([EmuTrap](petunia_68k.md#from-68k-to-native-the-emutrap)), so from station 7 on a 68k program depends on `ramlib` and the disk exactly as a native one does. Its libraries may be 68k files themselves, each with its own entry in the Compatibility list.

## Where a Start Can Block

The stations again, as a lookup table: what a start that stands at each of them looks like from outside. "Others" tells whether the rest of the system is affected, which is the difference between one hung program and the hang class "new programs do not start" of [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md#class-g-new-programs-do-not-start).

| Station | Runs on | Depends on | Lock | When it blocks | Others |
|---|---|---|---|---|---|
| 1 Path lookup | starter | DosList | DosList, shared | every path with a device or assign name waits; the starter sits in `ObtainSemaphore()` called from `LockDosList()` | all starts, all `Open()` and `Lock()`; pure calculation goes on |
| 2 Read the file | starter | disk driver task (`p5020sata.device Port 0` on the X5000); for packet handlers the handler process | those of the file system | starter waits for the reply of the driver or in `DoPkt()` | everything that reads this disk from outside the cache; cached files still load |
| 3 Load, relocate | starter | exec memory | VM area lock and the locks below it, briefly | only when the memory system is blocked | everything that allocates |
| 4 Shared objects | starter | as 2 and 3; intuition for the requester | | requester for a missing object, perhaps invisible; later a suspended process for a missing symbol | only this start; a Shell that ran it synchronously is blocked with it |
| 5 Stack | starter | page layer | page lock, backend lock | K1: two tasks wait for each other | soon everything: every allocation queues up behind them |
| New process | new process | process list | `DosCliProc`, exclusive | a holder never returns: the Shell accepts `Run` and nothing happens | every start and end of a process; whether typed commands are affected is [not settled](#6-enter-the-program) |
| Workbench message | new process | Workbench | | no message arrives: the process waits in `WaitPort()` | only this process |
| 68k check | starter | `DEVS:applications.dos` | | requester of `RUNOPTION` 2 or 3 | only this start |
| 7 C library | program | newlib.library in memory | | does not wait; an old newlib ends the start with return code 20 | |
| 8 `-lauto`, `OpenLibrary()` | program, then `ramlib` | `ramlib`; disk as in 2 | | `ramlib` is busy or stuck: the program waits for the reply | every `OpenLibrary()`, `OpenDevice()` and class load from disk; libraries in memory still open |

"Starter" is the Shell for a typed command and the new process for `Run`, `SystemTags()` and, as far as known, Workbench.

Three of the rows stop the whole system for new programs while running ones go on: the DosList, `DosCliProc` and `ramlib`.

### What Was Observed and What Is Derived

Nothing on this page was seen on a real board, and no start was traced instruction by instruction. The rows of the table rest on four kinds of knowledge, and only the first is an observation:[^basis]

| Station or row | Observed in the emulator | Read in code or documentation | Our conclusion |
|---|---|---|---|
| 1 Path lookup | – | search order: Shell documentation; shared lock of the DosList: code of dos.library 54.112 | that a dead holder of the DosList stops every start |
| 2 Read the file | with `p5020sata.device Port 0` suspended for up to 0.8 s, an uncached read waited; with the file system process suspended, files were still read (exec 53.89) | – | the wait in `DoPkt()` for packet handlers |
| 3 Load, relocate | – | steps of the loader: elf.library 53.27; the locks: kernel 54.30 | that it blocks only with the memory system |
| 4 Shared objects | the requester for a missing object, and the crash after the click, in one case | both requesters and the suspension after an unresolved symbol: code of elf.library 53.27. The second requester was never seen | – |
| 5 Stack | **the deadlock K1 itself**: in three hung guests with exec 53.89 both tasks stood in `NewStackRun()`, one mapping the stack of a new command, one unmapping the stack of a finished one; in a fourth run the pair was `ramlib` and the first Shell | lock order: kernel 53.89, 54.30, 54.57 | – |
| New process, `DosCliProc` | – | exclusive use at entry and exit: code of dos.library 54.112 | every effect of a holder that does not return; that typed commands are not affected |
| Workbench message | – | protocol: SDK headers | the Workbench side, taken from AmigaOS 3.x |
| 68k check | – | documentation of the compatibility list; `LockMem()` in the kernel | whether and where it waits |
| 7 C library | – | start-up code of the SDK | – |
| 8 `ramlib` | with `ramlib` suspended for up to 0.8 s, `OpenLibrary()` of a library that was not in memory waited; libraries in memory opened (exec 53.89) | – | the reasons why `ramlib` would be busy for long; the cost of a library that is not found |

A suspension of 0.8 s shows who waits for whom. It does not show what a system looks like after minutes in that state, and a crash can leave damage that a suspension cannot. On a real board there is no view into a hung system; the tests that tell the rows apart from outside are in [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md#class-g-new-programs-do-not-start), and the way to read the waiting tasks under an emulator is in [Live Inspection](../13_diagnostics/live_inspection.md).

## Complete Example: How Was I Started?

A program can read most of this page from its own process: whether it has a CLI structure, whether that CLI was made by `Run`, how large its stack is and who its parent is. Build it with newlib and start it three times, from a Shell, with `Run`, and by double click on an icon.

```c
#include <proto/exec.h>
#include <proto/dos.h>
#include <dos/dosextens.h>
#include <stdio.h>

int main(void)
{
    struct Process *me = (struct Process *)IExec->FindTask(NULL);
    struct CommandLineInterface *cli = IDOS->Cli();
    uint32 stack = (uint32)me->pr_Task.tc_SPUpper - (uint32)me->pr_Task.tc_SPLower;
    BPTR seglist = IDOS->GetProcSegList(NULL, GPSLF_RUN);
    struct PseudoSegList *native = NULL;

    printf("task name      : %s\n", me->pr_Task.tc_Node.ln_Name);
    printf("process ID     : %lu, parent %lu\n",
           (unsigned long)me->pr_ProcessID, (unsigned long)me->pr_ParentID);

    if (cli == NULL)
        printf("started without a CLI: Workbench, or CreateNewProc()\n");
    else if (cli->cli_Background)
        printf("CLI with the background flag: made by Run, a process of its own\n");
    else
        printf("CLI without the background flag: a typed command runs in the Shell's process\n");

    printf("stack          : %lu bytes in use by this task, pr_StackSize %lu\n",
           (unsigned long)stack, (unsigned long)me->pr_StackSize);
    printf("stack request  : %lu ($STACK: cookie of the file)\n",
           (unsigned long)IDOS->FindSegmentStackSize(seglist));

    IDOS->GetSegListInfoTags(seglist, GSLI_Native, &native, TAG_DONE);
    printf("seglist        : %s\n", native != NULL ? "native PowerPC code" : "not native");

    return RETURN_OK;
}
```

Compiles; **not run**, so the three texts it prints are what the headers and autodocs lead us to expect, not observed output. `cli_Background` is documented as "CLI created by 'RUN'"; what it holds in a process made by `SystemTags()` was not read back. `tc_SPUpper` and `tc_SPLower` are the limits of the stack the task runs on at this moment, which for a Shell command is the stack that `RunCommand()` made and not the stack of the Shell. `FindSegmentStackSize()` can return the value of another program for 20 seconds, see [pitfall 5 of ELF Executables](elf_executables.md#5-the-cookie-of-the-previous-program).[^example]

## Best Practices

1. State the stack your program needs with a `$STACK:` cookie **and** check it at the start; a Workbench start and a `CreateNewProc()` start can give much less than a Shell.
2. Ship shared objects in `PROGDIR:SObjs/`, and link plug-ins with `-Wl,--no-undefined`: both requesters of station 4 are then impossible.
3. Start other programs with `SystemTags()` or `OpenWorkbenchObject()`, not with `LoadSeg()` and `CreateNewProcTags()`.
4. Test a program that scripts will start unattended on a system where its objects and libraries are missing: every requester is a start that waits.
5. Keep hooks of `ProcessScan()` and code under the DosList lock short and free of waits: they hold up every start.
6. When a start hangs, note first what a second Shell can still do: a resident command, a command from disk, a command that needs a library from disk. The three tell stations 1, 2 and 8 apart.

## Pitfalls

### 1. "It Is a Process, It Has a Name"

A tool looks for a running command with `FindTask("mycommand")` and finds nothing: the command runs in a Shell, and the task is the Shell, or a `Background CLI`. The kernel's log lines print that task name too, while the crash report has a line with the name of the command. Identify a running command by its process ID and CLI number, not by the task name.

### 2. "The Start Hung in My Program"

The window never opens, so the bug is sought in `main()`. A start that waits in station 4, 5 or 8 has not reached `main()`; a line printed first thing in `main()` settles it. If the line is missing, the program waits in a constructor (`-lauto`: a library from disk), for a requester, or it is not your program that hangs.

### 3. "Run Returned, So It Started"

`Run` and an asynchronous `SystemTags()` report that a process was created. The command is looked up, loaded and started later, in that process; a missing file or a failed load shows only in the output of the new process.

## Compared with Other Systems

| | AmigaOS 4 | AmigaOS 3.x | Linux |
|---|---|---|---|
| Typed command runs in | the Shell's process | the Shell's process | a child made by `fork()`, replaced by `execve()` |
| File is loaded by | the starter, completely, before the first instruction | the same | the kernel maps it; pages are read when touched |
| Shared libraries | opened at run time by the program; loads from disk in one system process | the same | mapped into the process by the dynamic linker |
| Stack | made per command, with guard pages | made per command, no guard | part of the new address space, grows on demand |
| Desktop start | a message to the new process, replied at exit | the same | an ordinary process start |

The Linux model that fits best is not `execve()` but `dlopen()` followed by a function call: the Shell loads code into the address space that it shares with everybody and calls it.[^others]

## What Is Not Known

- In which process Workbench loads a program, and what the `Workbench` process cannot do in the meantime.
- Whether `DEVS:applications.dos` is read at every 68k start.
- Where Petunia translates and which allocator serves the translated code.
- Whether a synchronous Shell command touches `DosCliProc` at all. Our reading is no; the process list change signal that `RunCommand()` generates leaves it open.
- The default of `cli_DefaultStack` in a new Shell; it was not read back.
- Timings of the stations on hardware. Nothing here was measured on a physical machine.

## References

- SDK 54.25 autodocs: `dos.doc` (`RunCommand`, `CreateNewProc`, `SystemTagList`, `LoadSeg`, `FindSegmentStackSize`, `DosControl`), `exec.doc` (`NewStackRun`), `workbench.doc` (`OpenWorkbenchObjectA`, `WorkbenchControlA`)
- SDK 54.25 headers: `dos/startup.h`, `dos/dosextens.h`, `workbench/startup.h`
- The articles linked at each station, which name their own sources

## See Also

- [ELF Executables](elf_executables.md)
- [Shared Objects](shared_objects.md)
- [68k Code and Petunia](petunia_68k.md)
- [Processes](../05_dos/processes.md)
- [Inside dos.library](../05_dos/dos_internals.md)
- [System Processes](../03_exec/system_processes.md)
- [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md)
- [C Runtimes](../12_toolchain/c_runtimes.md)
- [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md)

[^basis]: Suspension tests: [System Processes](../03_exec/system_processes.md#which-tasks-block-what). The hung guests: x5000-emu, `docs/os4-internals.md` §8.2, §8.3 and §8.5, where the stacks of both tasks are symbolized; shown in [Hang 1](../03_exec/kernel_locks_and_deadlocks.md#hang-1-page-lock-against-backend-lock). Code of dos.library: [Inside dos.library](../05_dos/dos_internals.md). Code of elf.library and the two cases: [Shared Objects](shared_objects.md).
[^ways]: `dos.doc/RunCommand`, "V50 NOTES": the call order of `RunCommand()`, `System()`, `CreateProc()` and `Execute()` into `Internal_RunCommand()`, and "The Shell-handler starts programs via two of these entry points". The task names are those of the debug kernel logs of the emulated X5000; the name of a Workbench program is from the same logs (`AsyncWB`, `DefIcons`, `ContextMenus`).
[^stack]: `exec.doc/NewStackRun` ("called by various kickstart modules (including DOS) to launch all processes or tasks with their own stack frame"), `dos.doc/RunCommand` for the size. The path into the page layer and the lock order: [Kernel Locks and Deadlocks](../03_exec/kernel_locks_and_deadlocks.md), from the disassembly of exec 54.30.
[^entry]: `dos.doc/RunCommand`: the parameters of `_start`, the list of process fields that are set for the command and restored afterwards, and in its NOTES the sentence on the process list change signal. The registers follow from the three parameters and the [PowerPC ABI](ppc_abi.md).
[^wbfind]: Autodoc `workbench.doc/OpenWorkbenchObjectA`, section NOTES: the search along the Shell path and in the caller's current directory, and the choice of the default tool for a project icon.
[^wbstack]: `workbench.doc/WorkbenchControlA`, tags `WBCTRLA_GetDefaultStackSize` and `WBCTRLA_SetDefaultStackSize`; `dos.doc/CreateNewProc`, tag `NP_StackSize`: "Minimum values less that what DOS Prefs specifies are ignored". Parent of the started programs: [System Processes](../03_exec/system_processes.md#workbench).
[^wbmsg]: Structure: `workbench/startup.h`. `sm_ToolWindow` as reserved: wiki, [Workbench Library](https://wiki.amigaos.net/wiki/Workbench_Library). The rules for the program are the "Mandatory Caveats" and the example in `dos/startup.h`. That Workbench creates the process, sends the message and unloads the code after the reply is the protocol of AmigaOS 3.x, which these headers continue; the Workbench side was not traced on OS 4.
[^example]: Fields from `dos/dosextens.h`; `dos.doc/GetProcSegList`, `GetSegListInfo` and `FindSegmentStackSize`. Compiled with GCC 11.5.0.
[^others]: Linux: [execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html), [fork(2)](https://man7.org/linux/man-pages/man2/fork.2.html), [ld.so(8)](https://man7.org/linux/man-pages/man8/ld.so.8.html). AmigaOS 3.x: [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2), `dos.doc/RunCommand` and `workbench/startup.h`; the stack guard pages of OS 4: [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md#stacks).
