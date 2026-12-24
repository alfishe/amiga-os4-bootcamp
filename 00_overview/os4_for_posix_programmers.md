[← Home](../README.md) · [Overview](README.md)

# AmigaOS 4 for POSIX Programmers — Concept Map, What Has No Counterpart, First Steps on a Running System

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 Final Edition, SDK 54.25

## Overview

This page is for a programmer who knows C on Linux or another POSIX system and has never used an Amiga. AmigaOS is the operating system of the Amiga computers that Commodore sold until 1994; AmigaOS 4 is its version for PowerPC machines. The page maps the concepts you know (process, thread, signal, file descriptor, path, shared library) to what AmigaOS 4 has in their place, says what has no counterpart, and shows the first steps on a running system. Each row links the article with the detail.

Standard C works. A program with `main(argc, argv)`, `printf()`, `fopen()` and `malloc()` compiles with the cross compiler and runs from the command line, because the C library (newlib) translates these calls.[^stdc] What differs lies below the C library, and it differs more than the familiar function names suggest.

The largest difference: **there is no process in your sense**. All programs, all libraries and the kernel share one address space. A "process" is a thread of the whole system that owns a current directory and standard streams. A pointer is valid in every program, so programs exchange data by sending pointers, and a wild pointer in one program can damage any other. Nothing is copied, nothing is isolated, and little is cleaned up when a program ends.[^space]

The second difference is the way a program waits. There is no `select()` over everything. A task sleeps in `Wait()` on a mask of *signal bits*, and every source of events (window, timer, message port, Ctrl-C, optionally sockets) owns one bit.

You need no previous knowledge of AmigaOS for this page. [Cross Compiling](../12_toolchain/cross_compiling.md) builds the first program, [A System to Test On](../12_toolchain/test_system.md) says where it can run, and the [Glossary](glossary.md) explains single words.

## One Address Space

```mermaid
flowchart TB
    subgraph LINUX["Linux: one address space per process"]
        direction TB
        LA["Process A:<br/>code, heap, mapped libraries"]
        LB["Process B:<br/>code, heap, mapped libraries"]
        LK["Kernel:<br/>reached by system calls"]
        LA -->|"system call"| LK
        LB -->|"system call"| LK
    end
    subgraph AMIGA["AmigaOS 4: one address space for all"]
        direction TB
        PA["Program A:<br/>its code and stack"]
        PB["Program B:<br/>its code and stack"]
        LIB["Libraries: one copy,<br/>called through interfaces"]
        EX["exec.library, the kernel:<br/>an ordinary function call"]
        HEAP["One heap; a pointer is<br/>valid everywhere"]
        PA -->|"function call"| LIB
        PB -->|"function call"| LIB
        LIB --> EX
        PA -.->|"message with a pointer"| PB
        PA --> HEAP
        PB --> HEAP
    end
```

*On Linux two processes meet only in the kernel. On AmigaOS 4 they call the same copy of a library as ordinary functions and hand each other pointers into one heap.*

Code and constants are write-protected and address 0 is not mapped, so a NULL pointer access stops the task that made it. The heap, the stacks of other programs and the data of the kernel are writable for everybody.[^space]

## The Concept Map

| POSIX | AmigaOS 4 | Where the comparison ends | Details |
|---|---|---|---|
| Process with its own address space | no counterpart | programs share one address space | [ExecSG Overview](../03_exec/execsg_overview.md#what-is-protected-and-what-is-not) |
| Process as the unit that has a directory and streams | *process* | it is a *task* with DOS data; it shares all memory | [Processes](../05_dos/processes.md#task-process-shell-process) |
| Thread, `pthread_create()` | new process with your function as entry, `CreateNewProcTags()`; or a bare *task* | no `join`: you build the end handshake yourself. A bare task must not call DOS | [Processes](../05_dos/processes.md), [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md#task-or-process) |
| `pthread.h` | exists as a port in the SDK | depends on the C library | [C Runtimes](../12_toolchain/c_runtimes.md#threads) |
| `fork()` | no counterpart | memory cannot be copied to a second address space | [Processes](../05_dos/processes.md#compared-with-other-systems) |
| `exec()`, `posix_spawn()`, `system()` | `SystemTags()` | the program runs in the same address space | [Starting Programs](../05_dos/starting_programs.md) |
| `waitpid()` | death message | no zombies; a result that nobody asked for is lost | [Processes](../05_dos/processes.md#how-a-process-ends) |
| `kill(pid, SIGINT)` | the signal bit `SIGBREAKF_CTRL_C` | the program must look for it | [Stop a Background Command](../05_dos/starting_programs.md#step-4-stop-a-background-command) |
| `kill(pid, SIGKILL)` | no safe counterpart | memory, locks and files of the victim stay behind | [Processes](../05_dos/processes.md#faq) |
| Signal handler | no counterpart in normal use. A *signal* here is one of 32 bits per task that the task reads with `Wait()` | signals do not interrupt anything | [Messages and Signals](../03_exec/messages_and_signals.md#signals) |
| `poll()`, `select()` | `Wait(mask)`; for sockets `WaitSelect()`, which also takes a signal mask | no time limit argument; a time limit is a timer request | [Messages and Signals](../03_exec/messages_and_signals.md#waiting-for-several-sources), [bsdsocket](../10_networking/bsdsocket.md#waiting-waitselect-and-events) |
| Pipe, Unix socket, message queue between processes | *message port*: a queue of messages that carry pointers | no copy, no back pressure, no end-of-file | [Messages and Signals](../03_exec/messages_and_signals.md#message-ports) |
| Mutex, read-write lock | mutex, `SignalSemaphore` | a crashed owner never releases | [Synchronization](../03_exec/synchronization.md) |
| File descriptor | *file handle*, an opaque `BPTR` | a pointer into shared memory, not an index of a table per process | [dos.library Overview](../05_dos/dos_overview.md#compared-with-other-systems) |
| `errno` | `IoErr()` of dos.library; `errno` in the C library | a successful DOS call may change `IoErr()`; newlib's `errno` is one variable for all threads | [dos.library Overview](../05_dos/dos_overview.md#when-ioerr-is-valid), [C Runtimes](../12_toolchain/c_runtimes.md) |
| One tree, `/`, mount points | *volumes*, *devices* and *assigns*, each a name with a colon: `RAM:`, `DH0:`, `LIBS:` | no common root | [below](#paths-volumes-and-assigns) |
| `.` and `..` | empty string and `/` | `/` at the start of a path means "parent" | [dos.library Overview](../05_dos/dos_overview.md#compared-with-other-systems) |
| `/dev/null`, `/tmp`, `$HOME` | `NIL:`, `T:`; no home directory | `T:` is on the RAM disk | [below](#paths-volumes-and-assigns) |
| `stat()`, `readdir()` | `ExamineObjectTags()`, `ExamineDir()` | | [Examining Objects](../05_dos/examining_objects.md) |
| `inotify` | `StartNotify()` | one request watches one file or one directory; a change further down in a subdirectory is not reported | [File Notification](../05_dos/file_notification.md) |
| `mmap()` of a file | no counterpart | read the file into memory | [Virtual Memory and Pager](../03_exec/virtual_memory_pager.md#compared-with-other-systems) |
| `mmap()` of anonymous or shared memory | `AllocVecTags()`; all memory is shared | no attach step: send the pointer | [Memory](../03_exec/memory.md) |
| Users, groups, permissions | protection bits per file; no accounts and no login | the bits bind well-behaved programs, the kernel separates no users | [below](#users-and-permissions) |
| Shared library (`.so` linked by name) | *library*: a module opened at run time with `OpenLibrary()`, called through an *interface*, a table of function pointers | one copy for all programs, with one copy of its data | [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md) |
| `dlopen()`, dynamic linking | *shared objects* exist too, in `SObjs:` | each program gets its own copy; system services are libraries, not shared objects | [Shared Objects](../04_executables/shared_objects.md#library-or-shared-object) |
| libc tied to the system | three C libraries to choose from; the default, newlib, is a system library | a newer function needs a newer system | [C Runtimes](../12_toolchain/c_runtimes.md) |
| System call | function call through `IExec->` or `IDOS->`, in user mode | a bad pointer crashes inside the system, in your task | [ExecSG Overview](../03_exec/execsg_overview.md) |
| Sockets | bsdsocket.library, or the socket functions of newlib | with bsdsocket.library a descriptor belongs to the library base that one process opened; a started program inherits none | [bsdsocket](../10_networking/bsdsocket.md) |
| `nice`, scheduler | fixed priorities, round robin among equals | a busy loop at a higher priority stops everything below it | [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md#how-the-next-task-is-chosen) |
| Stack that grows | fixed size, set at the start | an overflow hits guard pages or other memory | [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md#stacks) |
| `clock_gettime()`, `nanosleep()`, timers | timer.device; `Delay()` of dos.library for coarse waits | | [timer.device](../09_devices/timer_device.md) |
| Environment variables | local variables of a shell, and global ones in `ENV:` | a global variable is seen by all programs at once | [Shell and Scripts](../05_dos/shell_and_scripts.md#step-4-use-variables) |
| Device file, `ioctl()` | exec *device*: a module that takes I/O request messages | not a file | [Device Model](../09_devices/device_model.md) |
| Core dump, `dmesg` | crash report of the Grim Reaper; kernel debug buffer | the crashed task is suspended, not removed | [Crash Logs](../13_diagnostics/crash_logs.md), [Kernel Debug Output](../13_diagnostics/kernel_debug_output.md) |
| `gdb`, sanitizers, Valgrind | an old `gdb`; guard pages and kernel options instead of sanitizers | | [Debugging Programs](../12_toolchain/debugging_programs.md) |
| Package and package manager | no counterpart. Programs come as LhA archives, some with an Installer script; the system itself is updated by update packages and AmiUpdate | no dependency resolution | [Building Projects](../12_toolchain/building_projects.md), [Versions](os_versions.md) |
| X11 or Wayland client, toolkit | Intuition (screens, windows) with the ReAction classes | events arrive as messages at a port of your window | [ReAction Basics](../08_gui/reaction_basics.md) |
| `argv` from the shell | the same under the C library; `ReadArgs()` for the native template syntax | a start by double click has no `argv` | [Program Start](../04_executables/program_start.md), [Started from Workbench](../08_gui/workbench_startup.md) |

## What Has No Counterpart

Plan for these before you port, because no library call hides them:

- **Isolation.** A bug in your program can overwrite another program or the kernel. Test with the tools of [Debugging Programs](../12_toolchain/debugging_programs.md) before you give a program to users.
- **Cleanup at exit.** Memory from `AllocVecTags()`, open libraries, windows and message ports stay behind when a program ends without releasing them. The C library frees what it handed out itself (`malloc()`, `fopen()`), nothing more.[^exit] Every exit path has to release what the program acquired, in reverse order.
- **`fork()`.** Servers that fork per connection become one process with `WaitSelect()`, or one process per connection started with `CreateNewProcTags()`; see [bsdsocket](../10_networking/bsdsocket.md#several-processes).
- **Killing a program.** There is no `kill -9`. A program must answer Ctrl-C by itself, in every loop that can last.
- **`mmap()` of files, memory overcommit, a growing stack.**
- **Users.** There is no root, and no program can be denied anything by the kernel.

## Paths, Volumes and Assigns

A path begins with a name and a colon. Three kinds of names can stand there, and a program need not know which kind it has:[^paths]

| Kind | Examples | What it is |
|---|---|---|
| Device | `DH0:`, `USB0:`, `RAM:`, `CON:`, `NIL:` | a handler: a partition or drive, or a stream such as a console window |
| Volume | `Workbench:`, `RAM Disk:` | the name of the medium in a device. It stays valid when the medium moves to another drive, and the system asks for the volume if it is missing |
| Assign | `SYS:`, `C:`, `LIBS:`, `T:`, `ENV:`, `PROGDIR:` | a system-wide name for a directory, or for several directories |

After the colon, directories are separated by `/`. Names are not case-sensitive. A path without a colon is relative to the current directory of the process.

The assigns that every program meets:

| Assign | Points to | Linux, roughly |
|---|---|---|
| `SYS:` | the root of the boot volume | `/` |
| `C:` | commands | `/bin` |
| `LIBS:` | libraries | `/usr/lib` |
| `DEVS:` | devices and their settings | – |
| `L:` | handlers and file systems | – |
| `S:` | scripts, among them `S:Startup-Sequence` | `/etc` in part |
| `ENV:`, `ENVARC:` | global variables and preferences: the working copy, and the copy that survives a restart | `/etc`, in part |
| `T:` | temporary files, on the RAM disk | `/tmp` |
| `SObjs:` | shared objects | `/usr/lib` |
| `PROGDIR:` | the directory of the running program; a different one for each program | – |

`Assign` without arguments lists them all in a shell. How the start-up scripts create them is in [From Startup to Workbench](../02_boot/startup_to_workbench.md) and [DOS Boot](../02_boot/dos_boot.md); the DOS side of names, with locks and patterns, is in the [dos.library Overview](../05_dos/dos_overview.md).

The C library takes these paths as they are. `fopen("RAM:x", "w")` works, `fopen("/tmp/x", "w")` does not, unless the program is linked with `-lunix`; see [C Runtimes](../12_toolchain/c_runtimes.md#file-names).

## Users and Permissions

A file has protection bits: `r`, `w`, `e` and `d` allow reading, writing, executing and deleting; `s` marks a script, `p` a program that may be kept in memory, `a` a file that has been archived. Bits for group and others exist in the structures.[^bits] There are no user accounts behind them. Every program runs with the same rights, and since all memory is shared, the kernel has no means to hold one program to the bits of another user. Treat the bits as a guard against accidents: a file without `d` is not deleted by `Delete`, a file without `e` is not started by the shell.

A file copied from another system may arrive without the `e` bit. `Protect name +e` sets it.

## First Steps on a Running System

The desktop is called **Workbench**. Disks appear as icons; a directory is a **drawer**; a file is shown only if it has an icon, a second file named `name.info`, unless you switch the window to show all files. The command line is the **Shell** (older texts say CLI).

1. **Open a Shell.** Open the icon of the system disk, then the drawer `System`, and double-click `Shell`. A Shell also opens from its icon in the dock, and with `NewShell` typed in another Shell. The menu item "Execute Command" of Workbench runs a single command without a Shell window; its current directory is `RAM:`.[^shell]
2. **Look around.** `Dir` lists the current directory, `CD RAM:` changes it, `CD /` goes to the parent, `List` shows sizes and protection bits, `Info` the volumes, `Assign` the assigns. Commands are files in `C:`; their names are not case-sensitive. `Dir ?` prints the argument template of a command and waits for the arguments.
3. **Start your program.** Type its name with a path, such as `RAM:hello`, or change to its directory and type `hello`. The current directory is searched before the command path, so there is no `./`.[^search] If the answer is that the file is not executable, set the bit with `Protect RAM:hello +e`.
4. **Stop it.** Ctrl-C sends the break signal to the program in the Shell; Ctrl-D stops a script.[^shell] A program built with newlib ends at its next output call; a program that waits in `Wait()` without the Ctrl-C bit in its mask does not end. See [Messages and Signals](../03_exec/messages_and_signals.md#signals).
5. **Read the result.** `Echo $RC` prints the return code of the last command. The convention is not 0 to 255 as on POSIX, but four steps:[^rc]

| Value | Constant in `dos/dos.h` | Meaning | In a script |
|---|---|---|---|
| 0 | `RETURN_OK` | success | |
| 5 | `RETURN_WARN` | a warning; the work was done | `If WARN` |
| 10 | `RETURN_ERROR` | something failed | `If ERROR`; a script stops here by default |
| 20 | `RETURN_FAIL` | the program could not work at all | `If FAIL` |

   The examples of this base return these constants from `main()`; where one writes `return 20;`, it means `RETURN_FAIL`.

6. **Start it by double click.** That needs an icon, and the program then starts without `argv` and without the Shell's console: see [Started from Workbench](../08_gui/workbench_startup.md) and, for making the icon, [Building Projects](../12_toolchain/building_projects.md).

Where things are on the system disk:

| Drawer | Content |
|---|---|
| `C` | Shell commands |
| `System` | Shell and system tools |
| `Prefs` | preference editors |
| `Utilities` | small programs |
| `Libs`, `Devs`, `L`, `Classes` | libraries, devices, handlers, GUI classes |
| `Kickstart` | the kernel and the modules loaded at boot |
| `S` | start-up scripts |

Writing scripts is the subject of [Shell and Scripts](../05_dos/shell_and_scripts.md); its table [Compared With Other Shells](../05_dos/shell_and_scripts.md#compared-with-other-shells) maps the syntax of a POSIX shell.

## Complete Example: A Program That Behaves

The program below does what the sections above ask of every program: it waits without burning CPU time, answers Ctrl-C, releases what it took, and returns a code of the convention. It compiles; it was not run.[^example]

```c
#include <dos/dos.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <signal.h>
#include <stdio.h>

int main(int argc, char **argv)
{
    uint32 *counter;
    int rc = RETURN_OK;

    if (argc == 0)                       /* started by double click: no argv[] */
        return RETURN_FAIL;

    signal(SIGINT, SIG_IGN);             /* newlib shall not end us inside printf() */

    counter = IExec->AllocVecTags(sizeof(*counter),
                                  AVT_Type,           MEMF_PRIVATE,
                                  AVT_ClearWithValue, 0,
                                  TAG_DONE);
    if (counter == NULL)
        return RETURN_FAIL;

    printf("%s: counting, Ctrl-C ends\n", argv[0]);
    for (;;)
    {
        IDOS->Delay(50);                 /* 50 ticks = 1 s; the task sleeps */
        if (IExec->SetSignal(0, SIGBREAKF_CTRL_C) & SIGBREAKF_CTRL_C)
        {
            printf("break after %lu s\n", (unsigned long)*counter);
            rc = RETURN_WARN;
            break;                       /* leave by the normal path ... */
        }
        ++*counter;
    }

    IExec->FreeVec(counter);             /* ... because nobody else frees this */
    return rc;
}
```

Build it with `ppc-amigaos-gcc -mcrt=newlib -O2 -Wall -o count count.c -lauto`. The option `-lauto` opens dos.library and sets `IDOS`; `IExec` comes from the startup code. In a larger program `Delay()` gives way to one `Wait()` on all signal bits; [Messages and Signals](../03_exec/messages_and_signals.md#waiting-for-several-sources) shows that loop.

## Reading Order

1. [Cross Compiling](../12_toolchain/cross_compiling.md) and [A System to Test On](../12_toolchain/test_system.md): build and run a first program.
2. [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md): how every system call is made.
3. [Memory](../03_exec/memory.md), [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md), [Messages and Signals](../03_exec/messages_and_signals.md): the three things below every program.
4. [dos.library Overview](../05_dos/dos_overview.md) and [Processes](../05_dos/processes.md): files and helpers.
5. [ReAction Basics](../08_gui/reaction_basics.md): a window.
6. [C Runtimes](../12_toolchain/c_runtimes.md) when you port code that leans on POSIX, and [Porting Little-Endian Code](../12_toolchain/porting_little_endian_code.md) when it comes from x86 or ARM.

## Pitfalls

### 1. The Trusted Exit

```c fragment
if (error)
    exit(1);            /* wrong twice: the window, the port and the library stay
                           open, and 1 is no return code of the convention */
```

Release first, then return `RETURN_ERROR` or `RETURN_FAIL`.

### 2. The Signal Handler

A program that installs a handler for `SIGINT` and expects it to interrupt a blocking read waits forever. Put `SIGBREAKF_CTRL_C` into the mask of the `Wait()` that the program sleeps in.

### 3. The Unix Path

`/tmp/x`, `./x` and `../x` are not paths here. Use `T:x`, `x` and `/x`, or link with `-lunix`; never pass a Unix path to a `IDOS->` function.

### 4. The Polling Loop

A loop that polls without sleeping does not only waste power. Priorities are absolute, so it starves every task below it, and at a raised priority it freezes the desktop.

## FAQ

**Can I port a POSIX program without learning all this?** A command-line tool that uses only ISO C and files, often yes: newlib and `-lunix` carry it. As soon as it forks, maps files, uses signals or sockets with threads, the rows of the map apply.

**Is there a POSIX layer like Cygwin?** Not as a part of the system. The C libraries differ in how much POSIX they offer; clib4 offers the most. See [C Runtimes](../12_toolchain/c_runtimes.md#when-to-use-which).

**Why is everything in one address space?** Because the programs written since 1985 exchange pointers, and they still run. [ExecSG Overview](../03_exec/execsg_overview.md#compared-with-other-systems) lists what the design gains and costs.

## References

- SDK 54.25: `dos/dos.h` (return codes, protection bits), `exec/tasks.h`, `dos.doc`, `exec.doc`
- AmigaOS manual in the documentation wiki of Hyperion: [Understanding the Shell](https://wiki.amigaos.net/wiki/AmigaOS_Manual:_AmigaDOS_Understanding_the_Shell), [Workbench Fundamentals](https://wiki.amigaos.net/wiki/AmigaOS_Manual:_Workbench_Fundamentals), [Using the Workbench](https://wiki.amigaos.net/wiki/AmigaOS_Manual:_Workbench_Using)
- POSIX: [The Open Group Base Specifications](https://pubs.opengroup.org/onlinepubs/9699919799/)

## See Also

- [Glossary](glossary.md)
- [AmigaOS 4 for 3.x Programmers](os4_for_3x_programmers.md)
- [ExecSG Overview](../03_exec/execsg_overview.md)
- [Shell and Scripts](../05_dos/shell_and_scripts.md)

[^stdc]: [C Runtimes](../12_toolchain/c_runtimes.md) compares the three C libraries by test; its section "Start-up" shows how `main()` is reached.
[^space]: Measured page rights and the crash behavior: [ExecSG Overview](../03_exec/execsg_overview.md#what-is-protected-and-what-is-not), emulated X5000 with exec 53.89; the absence of protection between programs also in 54.30 and 54.57.
[^exit]: `exec.doc/AllocVecTagList` promises no release at the end of a task; what each C library frees was tested in [C Runtimes](../12_toolchain/c_runtimes.md). See also [Memory](../03_exec/memory.md#5-exit-frees-it).
[^paths]: `dos.doc/Lock`, `dos.doc/AssignLock` and the [dos.library Overview](../05_dos/dos_overview.md). The list of assigns is that of the start-up scripts described in [From Startup to Workbench](../02_boot/startup_to_workbench.md); `PROGDIR:` in `dos.doc/GetProgramDir`. The Linux column is our comparison, not a statement of a source.
[^bits]: `dos/dos.h` of SDK 54.25, `EXDF_` constants, and [Examining Objects](../05_dos/examining_objects.md#3-the-inverted-bits-protection-the-wrong-way-round). That no user accounts stand behind the bits is our conclusion from the shared address space; the SDK documents no login and no call that changes the user of a process.
[^shell]: AmigaOS manual, [Understanding the Shell](https://wiki.amigaos.net/wiki/AmigaOS_Manual:_AmigaDOS_Understanding_the_Shell): "Click on the Shell icon in the Workbench System drawer", and the key table for Ctrl-C and Ctrl-D. "Execute Command": [Using the Workbench](https://wiki.amigaos.net/wiki/AmigaOS_Manual:_Workbench_Using). The steps were not repeated for this page.
[^search]: The search order was read on our installations: [Shell and Scripts](../05_dos/shell_and_scripts.md#which-file-runs-when).
[^rc]: `dos/dos.h` of SDK 54.25; `If` and `FailAt` in [Shell and Scripts](../05_dos/shell_and_scripts.md#step-6-handle-errors).
[^example]: Compiled with `ppc-amigaos-gcc` 11.5.0 and `-mcrt=newlib`. The Ctrl-C behavior of newlib and the `signal()` call are from [C Runtimes](../12_toolchain/c_runtimes.md#5-ctrl-c-ends-the-program-inside-printf), where they were tested.
