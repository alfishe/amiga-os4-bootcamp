[← Home](../README.md) · [Toolchain](README.md)

# C Runtimes — newlib, clib2, clib4

<!-- type: concept -->

> **Applies to**: SDK 54.25 with GCC 11.5.0; run on AmigaOS 4.1 FE with newlib.library 53.36 (emulated X5000)

## Overview

A *C runtime*, or C library, is the code behind the standard functions of C: `printf()`, `malloc()`, `fopen()`, and the part that runs before `main()`. AmigaOS itself has none. The system interface is `exec.library` and `dos.library`; the standard functions are a layer on top, and three projects have written that layer.

- **newlib** is the standard. Its code is in `newlib.library`, a part of the operating system.
- **clib2** is linked into the program, so it needs nothing on the system.
- **clib4** is a descendant of clib2 with its code in `clib4.library`, which the user has to install. It offers most for software from Unix systems.

You choose with one option of the compiler, `-mcrt`. The choice decides which systems the program starts on, how it treats file names, whether threads may use the library, and which ported libraries you can link. It cannot be changed file by file: all parts of a program must use the same one.

The differences are larger than you might expect from three versions of the same standard. Compile the same program with each of them: one result refuses to start on an older system, one prints nothing for `%f`, and one accepts `/tmp/file` only if a library was added at link time.

If you have no special reason, take newlib; the [table below](#when-to-use-which) lists the reasons. You should be able to compile a program, see [Cross Compiling](cross_compiling.md).

---

## Basic Use

```sh
ppc-amigaos-gcc -mcrt=newlib -O2 -o hello hello.c     # the default
ppc-amigaos-gcc -mcrt=clib2  -O2 -o hello hello.c -lm # -lm for %f
ppc-amigaos-gcc -mcrt=clib4  -O2 -o hello hello.c     # needs clib4.library
```

Give the option when compiling and when linking. In a makefile it belongs into `CFLAGS` and `LDFLAGS`.

---

## When to Use Which

| Situation | Choice | Reason |
|---|---|---|
| New program for OS 4 | newlib | nothing to install, small, default of the SDK, most ported libraries |
| New program that must start on an unpatched 4.1 FE | newlib, and check `.__newlib_version` | |
| C++ with streams on older systems | clib2 | no version requirement |
| One source for 3.x and OS 4 | clib2 | exists for both |
| Port of Unix software with POSIX threads, 64-bit `off_t`, shared memory | clib4 | the functions exist; the user must install the library |
| Library, device, driver | none, or newlib opened by hand | [Writing a Library](../04_executables/writing_a_library.md) |
| A ported library you need exists for only one runtime | that runtime | parts cannot be mixed |

The rows are not equal in weight. A constraint that leaves no choice comes first, and newlib is what remains when none applies:

```mermaid
flowchart TD
    A{"What do you build?"}
    A -->|"library, device, driver"| N0["no C runtime, or<br/>newlib opened by hand"]
    A -->|"program"| B{"A ported library you need<br/>exists for one runtime only?"}
    B -->|"yes"| R["that runtime: parts<br/>cannot be mixed"]
    B -->|"no"| C{"POSIX threads, 64-bit off_t<br/>or shared memory needed?"}
    C -->|"yes"| C4["clib4: the user must<br/>install clib4.library"]
    C -->|"no"| D{"One source for<br/>3.x and OS 4?"}
    D -->|"yes"| C2["clib2"]
    D -->|"no"| E{"C++ streams, and it must<br/>start before FE Update 3?"}
    E -->|"yes"| C2
    E -->|"no"| NL["newlib; check .__newlib_version<br/>before each release"]
```

**Do not** switch the runtime to cure a crash. The most frequent causes, stack overflow and wrong `printf()` formats, exist in all of them.

---

## Why There Are Three

A compiler for 68k AmigaOS normally linked its own C library into every program. OS 4 made one library a system component, so a fix in `newlib.library` reaches every program without a new link. The price is a tie between program and system version, which can keep a program from starting.

clib2 came from the 3.x world and works on both. clib4 took its code and added what modern ported software expects: 64-bit file offsets, POSIX threads, semaphores, shared memory.[^clib4origin]

```mermaid
flowchart TD
    subgraph P1["newlib program"]
        A1["your code"] --> S1["stubs from libc.a:<br/>li r12,offset; b __NewlibCall"]
    end
    subgraph P2["clib2 program"]
        A2["your code"] --> S2["the functions themselves,<br/>linked from libc.a"]
    end
    subgraph P3["clib4 program"]
        A3["your code"] --> S3["stubs from libc.a:<br/>li r12,offset; b __Clib4Call"]
    end
    S1 --> L1["newlib.library<br/>Kickstart module"]
    S3 --> L3["clib4.library<br/>LIBS: or PROGDIR:"]
    L1 --> D["dos.library, exec.library"]
    S2 --> D
    L3 --> D
```

The stubs are two instructions long. For `fopen()` of newlib:

```asm
li  r12,1312          # offset of the function in the INewlib interface
b   __NewlibCall      # loads the interface, calls the function
```

This shows in the size of a "Hello, World": code and constants together have 1,245 bytes with newlib, 1,777 with clib4, 25,836 with clib2.[^size]

---

## Start-up

Much happens before `main()`. In a newlib program:[^startup]

1. The loader calls `_start` with the argument string, its length and `SysBase`. The code stores `SysBase` and takes `IExec` from it.
2. It opens `utility.library` 50 and `newlib.library` 52, each with its interface.
3. It reads the section `.__newlib_version` of the program, a list of required versions, and takes the highest one.
4. It passes control to a function inside newlib.library, with that version, the arguments, `main`, and the lists of constructors and destructors.
5. newlib compares it with its own version. Too old: message and return code 20, `main()` never runs.
6. It creates the C context, sets `IDOS`, opens standard input and output (a console window if started from Workbench), splits the arguments, runs the constructors, calls `main()`.
7. After `main()` or `exit()`: destructors, closing of streams, release of memory.

The same steps as a conversation. The point to see is who decides about the version: the program only reports what it needs, and the library refuses.

```mermaid
sequenceDiagram
    participant L as Loader
    participant S as _start, the startup<br/>code in the program
    participant N as newlib.library
    participant M as main()
    L->>S: argument string,<br/>its length, SysBase
    Note over S: stores SysBase, takes IExec from it,<br/>opens utility.library 50 and newlib.library 52,<br/>reads .__newlib_version, takes the highest entry
    S->>N: that version, arguments,<br/>main, constructor and<br/>destructor lists
    alt newlib.library is older than that version
        N-->>L: message, return code 20
    else it is new enough
        Note over N: C context, IDOS, standard<br/>input and output, arguments
        N->>M: constructors,<br/>then main()
        M-->>N: return, or exit()
        Note over N: destructors, closes<br/>streams, releases memory
        N-->>L: return code
    end
```

Constructors are also how `-lauto` opens libraries before `main()`.

The last step has a limit that matters. A program allocates 50 MB with `malloc()` and ends without `free()`: the next program finds the memory free again, with newlib and with clib2. Do the same with `AllocVecTags()`, and 50 MB are gone until the next restart. The C library cleans up its own objects, the operating system cleans up nothing.[^cleanup]

---

## newlib

### A Version for Every Function

Each stub in `libc.a` contributes one longword to `.__newlib_version`: the version of newlib.library in which the function appeared. A program that uses only old functions starts everywhere. **One call** to a young function makes the program depend on that version, and neither the compiler nor the linker reports it. A program that calls `strtoimax()` ends like this on a system with newlib.library 53.36:

```text
RAM:test requires newlib.library 53.73 or newer!
```

These are the requirements, with the systems between them:[^versions]

| Needs newlib.library | Functions |
|---|---|
| 53.23, 53.24 | `statvfs()`, `fstatvfs()`; `truncate64()`, `ftruncate64()` |
| 53.25 | `tcgetattr()` and the other `termios` functions, `random()`, `srandom()` |
| 53.26 | `glob()` |
| 53.30 | `getppid()` |
| **FE has 53.30; the X5000 disc, at the level of FE Update 1, has 53.36** | |
| 53.44 | `clock_gettime()`, `clock_getres()`, `sysconf()` |
| 53.49 | `getaddrinfo()`, `getnameinfo()`, `gethostbyname_r()` |
| 53.61 | `posix_memalign()` |
| **FE Update 2 has 53.62** | |
| 53.63, 53.64 | `llround()`; complex numbers, `logb()`, `nexttoward()` |
| 53.65 to 53.69 | wide-character input and output, `wcstok()`, `wcsftime()`, `wcstof()` |
| 53.73 | `strtoimax()`, `strtoumax()`, `malloc_usable_size()` |
| 53.75 | `asnprintf()` |
| 53.85 | `wcsdup()`, `__cxa_atexit()` |
| **FE Update 3 has 53.87** | |

The archive of FE Update 1 contains no newlib, so machines other than the X5000 stay at 53.30 after it.[^fe1newlib] On one axis:

<img src="assets/newlib_version_axis.svg" width="1000" alt="Axis of newlib.library revisions from 53.20 to 53.90 with the installed versions 53.30, 53.36, 53.62 and 53.87 above it and the revisions that groups of C functions require below it; C++ streams at 53.68 lie in the range that only FE Update 3 covers">

*Find the right-most mark of your program below the axis; every system whose mark above the axis lies left of it refuses to start the program.*

C++ streams use the wide-character functions, so every program with `<iostream>` needs 53.68, which means FE Update 3: [Cross Compiling](cross_compiling.md#the-library-version-trap).

Check a finished program before you publish it. The section is a list of big-endian longwords, upper half version, lower half revision:

```sh
ppc-amigaos-objdump -s -j .__newlib_version program
#  1001034 00340014 00350049 00000000
#  0x0034 = 52, 0x0014 = 20: the base, 52.20;  0x0035 = 53, 0x0049 = 73: 53.73
```

The highest value counts. To find the guilty function, link with `-Wl,-Map=map.txt` and look which `stub_*.o` objects were pulled in.

### Context

newlib stores the state of the program (streams, `errno`, memory pools) in a context, and the process has a pointer to it in `pr_CLibData`. `CreateNewProc()` copies the pointer to a child, which is why a child can use `printf()`. A process that has none uses a global fallback context; its `errno` can change at any time. The field is private to newlib, so never store your own data in it.

Exec tasks may use newlib, but not its file functions, because they have no DOS part.[^context]

---

## clib2

clib2 needs no particular system version, because it brings its code along. `__attribute__((constructor))`, `-lauto` and Workbench start work as with newlib; at a Workbench start clib2 sets the current directory to the directory of the program and opens a console window that appears at the first output and stays until the user closes it, see the table in [Workbench Start](../08_gui/workbench_startup.md#step-1-tell-the-two-starts-apart). Program-wide settings are variables that you define in your program: `__stack_size`, `__priority`, `__stdio_window_specification`, `__expand_wildcard_args` and more, all described in `clib2/include/dos.h`.

Two peculiarities cost time. **`printf("%5.2f")` prints nothing for the number** unless the program is linked with `-lm`, because the floating-point version of the formatting code is in `libm.a`. No message appears. And clib2 **is not safe for several processes**. The header describes a thread-safe variant, and the driver has an option `-mcrt=clib2-ts` for it, but the SDK lacks the files, and linking fails.[^clib2]

---

## clib4

clib4 needs the file `clib4.library`, which is not part of AmigaOS 4.1 FE. Its normal place is `LIBS:`, but a program also finds a copy in its own directory. Hyperion's SDK 54.25 does not contain clib4 either; the cross-compiler image adds it, with a copy of the library in `clib4/`. See [the article on the SDK](sdk_layout.md#image-and-installer).

**The files in the image do not fit together.** The library identifies itself as version 2.4, and the startup code demands 2.5:

```text
This program requires clib4.library version 2.5
```

Get the library that belongs to the startup code from the [clib4 project](https://github.com/AmigaLabs/clib4), which published release 2.5 on 20 October 2026. We have not tested that release. What this article says about the behavior of clib4 comes from the 2.4 library, made to run by a trick that is no solution for a user.[^clib4]

clib4 has headers that the others lack: `pthread.h`, `semaphore.h`, `sys/shm.h`, `sys/sem.h`, `sys/msg.h`, `poll.h`, `execinfo.h`, `aio.h`. The header `ogles2/` for OpenGL ES is also only in its tree; see [OpenGL ES 2](../07_3d/opengl_es2.md).

---

## Differences in Numbers

One test program, compiled three times:[^numbers]

| | newlib 53.36 | clib2 | clib4 2.4 |
|---|---|---|---|
| `sizeof(off_t)`, `st_size` | 4 | 4 | **8** |
| `sizeof(clock_t)` | **8** | 4 | 4 |
| `sizeof(time_t)` | 4 | 4 | 4 |
| time after 19 January 2038 | wraps to 1901 | stays at the last second | stays at the last second |
| `CLOCKS_PER_SEC` | 1,000,000 | 50 | 1,000,000 |
| `BUFSIZ` | 1,024 | 8,192 | 81,920 |
| `FOPEN_MAX` | 20 | 64 | 64 |
| alignment of a `malloc(100000)` result | 8 | 4 | 16 |
| `malloc(0)` | pointer | `NULL`; pointer with `-lunix` | pointer |
| `sizeof(long double)`, `sizeof(wchar_t)` | 8, 4 | 8, 4 | 8, 4 |

The first line decides about large files. **Files above 2 GB** need `fopen64()`, `fseeko64()`, `stat64()` and `off64_t` with newlib, and nothing special with clib4. Or use DOS: `GetFileSize()` and `ChangeFilePosition()` are 64-bit; see [DOS Overview](../05_dos/dos_overview.md).

A structure with `off_t`, `clock_t` or `struct stat` has another size with another runtime. If it is part of the interface of a library, this is what breaks when runtimes are mixed.

AltiVec data needs 16-byte alignment, and `malloc()` of newlib and clib2 does not promise it. Use `AllocVecTags()` with `AVT_Alignment`.

---

## Memory: What Is Behind malloc()

`malloc()` does not ask exec for every block. Each runtime keeps a heap of its own **per program**, takes larger pieces from exec for it, and gives the whole heap back when the program ends. That is why memory from `malloc()` is freed at the end and memory from `AllocVecTags()` is not. How each one does it:[^malloc]

| | newlib | clib2 | clib4 |
|---|---|---|---|
| Where the allocator runs | in `newlib.library`; the stub in the program only calls it | in the program, linked from `libc.a` | in `clib4.library` |
| Source of the memory | not documented; the library is closed | an exec memory pool, created at the start with `MEMF_PRIVATE`; optionally a slab allocator, switched on by defining `__slab_max_size` | an allocator object per program, with 16-byte alignment |
| Lock around `malloc()` and `free()` | not documented; two processes at once showed no error in our test | **none in the `libc.a` of the image**; the public source has a semaphore only in a build with `__THREAD_SAFE` | a mutex per program |
| At the end of the program | all blocks released | pool deleted, with all blocks | allocator destroyed |

Three rules follow, and they hold for all runtimes.

**Another task can read and write the block, but do not build on it.** All tasks run in one address space, and on the kernels examined private and shared blocks come from the same heap with the same access rights: [Memory](../03_exec/memory.md). The documentation, however, promises visibility to others only for `MEMF_SHARED`, and the heap of clib2 is requested as `MEMF_PRIVATE`. And the block lives only as long as your program runs: it dies with the heap. Never leave a `malloc()` block with something that outlives the program, such as a message that was not replied to, a hook, or a library.

**Only your own program may free it.** `free()` in another program belongs to another heap, also when both use the same runtime. Memory that changes its owner, for example a message that the receiver keeps, comes from exec: `AllocVecTags()` with `MEMF_SHARED`, freed with `FreeVec()` by whoever has it last. See [Memory](../03_exec/memory.md) and [Messages and Signals](../03_exec/messages_and_signals.md).

**Within one program, the worker processes share the heap.** A block allocated in the main process can be freed in a child and the other way round. With clib4 the source shows one allocator and one mutex for the program. With newlib it is not documented, and our test only ran `malloc()` and `free()` in two processes at the same time, each on its own blocks, without an error. With clib2 as built in the image nothing protects the pool, so guard `malloc()` and `free()` with your own semaphore as soon as a second process uses them, or let the workers use exec.

---

## File Names

By default all three take **Amiga paths**. `RAM:x` works, `./x` does not, and the parent directory is `/`, not `..`. For newlib and clib2, the option `-lunix` switches to Unix names, where the first part of an absolute path is the name of a volume or assign:[^names]

A **volume** is a disk or partition by its name, such as `RAM Disk:` or `Workbench:`. An **assign** is a name that stands for a directory, such as `LIBS:` for the libraries of the system or `T:` for temporary files. AmigaOS has no single tree with one root; every absolute path starts with such a name and a colon. [DOS Overview](../05_dos/dos_overview.md) explains them.

| `fopen()` with current directory `RAM Disk:` | default | with `-lunix` (newlib, clib2) |
|---|---|---|
| `RAM:x`, `x` | works | works |
| `/RAM/x`, `/ram/x` | error 2, `ENOENT` | works |
| `./x`, `d/../x` | error 2 | works |
| `getcwd()` returns | `RAM Disk:` | `/RAM Disk` |
| `readdir()` returns `.` and `..` | no | yes |
| `rename()` to an existing name | error 17, `EEXIST` | replaces the file |

How you switch it on differs a little. With newlib, `libunix.a` contains one object that defines a variable, so `int __unix_path_semantics = 1;` in your program has the same effect. With clib2, `-lunix` is necessary, and defining the variable alone changes nothing; clib2 then also expands wildcards such as `#?` in the arguments of the program, which newlib does not.

clib4 has no `libunix.a`. Its `unistd.h` declares `enableUnixPaths()` and `disableUnixPaths()`, and the library seems to look for a file `.unix` beside the program. We could not confirm that: the test crashed with the mismatched library.

The default mode has a trap for testers. `/T/x` works although Unix paths are off, at least on the RAM disk. The slash means "parent directory", the parent of the root is the root, and the RAM disk has a directory `T`. A program tested only there looks correct.

Pass Amiga paths to DOS functions in every mode. The translation happens inside the C library, so `IDOS->Open("/RAM/x", ...)` does not know it.

---

## Threads

A thread on OS 4 is a process that runs a function of your program: [Processes](../05_dos/processes.md). How far the C library supports it depends on the runtime:[^threads]

| Question | newlib | clib2 | clib4 |
|---|---|---|---|
| Do `printf()`, `malloc()`, `getcwd()` work in a child made with `NP_Entry`? | yes | yes | yes |
| `malloc()`/`free()` in two processes at once, 60,000 rounds each | no error found | not tested | no error found |
| Is `errno` separate for each thread? | **no** | **no** | **no** |
| Is `pthread.h` included? | in `local/newlib`, stub for `pthreads.library` | in `local/clib2`, the same | yes |

The `errno` line surprises every POSIX programmer: main program, child process and pthreads all reported the **same address** for `errno`. A failed `fopen()` in one thread overwrites the error of another. And "no error found" is a test result, not a guarantee; no document in the SDK promises thread safety for newlib.

### POSIX Threads

All three runtimes can build a program that uses `pthread.h`. They differ in where the code comes from:[^pthreads]

| | newlib | clib2 | clib4 |
|---|---|---|---|
| Header and link library | `local/newlib`, found without an option; link with `-lpthread` | `local/clib2`, the same | part of the runtime; link with `-lpthread` |
| Code at run time | `pthreads.library` of AmigaOS, version 53 or later; the link library is a stub that opens it | the same | in the runtime itself |
| What the user needs | nothing: the library is part of AmigaOS 4.1 | nothing | `clib4.library` |
| Threads, attributes, join, detach, cancel, once | yes | yes | yes |
| Mutexes, also recursive; condition variables with timed wait; read-write locks | yes | yes | yes |
| Thread-specific data with `pthread_key_create()` | yes | yes | yes |
| `sem_t` and `semaphore.h` | **no** | **no** | yes |
| `pthread_mutex_timedlock()`, barriers, spin locks, `pthread_kill()`, thread names | no | no | yes |
| Smallest stack, `PTHREAD_STACK_MIN` | 65,536 bytes | 65,536 bytes | 65,536 bytes |

The table lists what the link libraries of the image **contain**. Only a small test with newlib was run: threads were created and joined, and showed the shared `errno`. How complete and correct the functions are was not examined.

Is a pthread a process, so that it may call DOS and the C library? For clib4 yes, by its source: `pthread_create()` calls `CreateNewProcTags()` with `NP_Child`. For `pthreads.library` it is not documented in the SDK and was not examined here; test it with `FindTask(NULL)->tc_Node.ln_Type` in a thread before you rely on it.

Thread-local variables declared with `__thread` are emulated by libgcc. A C program that uses them links only with `-athread=native`, the option that C++ programs need anyway: [Cross Compiling](cross_compiling.md#c). That was linked, not run.

**For a ported engine**: keep its pthread code if it stays within the common rows of the table, and build with newlib. That is less work and less risk than rewriting the threading. Replace `sem_t` by a mutex and a condition variable, or by an exec semaphore. Remember that one core does the work on every machine today, so threads buy responsiveness, not speed: [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md). New code written for AmigaOS is better served by processes and messages, as in the example below.

### Rules

Rules that work with all runtimes:

1. In worker processes prefer DOS and exec functions. `IDOS->IoErr()` is per process.
2. Copy an error code immediately, or do not use it.
3. Protect shared streams with a semaphore.
4. Never call `exit()` in a child. newlib checks the caller and ends only that process with `RemTask()`; the others are undocumented.
5. The parent ends last.

### Example

Two workers examine files with DOS functions, keep their own error codes, and share `stdout` under a semaphore.

```c
#include <stdio.h>

#include <dos/dostags.h>
#include <exec/exectags.h>
#include <proto/dos.h>
#include <proto/exec.h>

struct Job {
    const char *name;           /* in  */
    long size;                  /* out */
    int32 dos_error;            /* out: own IoErr(), not errno */
    struct SignalSemaphore *io; /* protects stdout */
};

static int32 worker(STRPTR args, int32 length, struct ExecBase *sysbase)
{
    struct Job *job = IExec->FindTask(NULL)->tc_UserData;
    BPTR file = IDOS->Open(job->name, MODE_OLDFILE);

    if (file == ZERO) {
        job->dos_error = IDOS->IoErr();
    } else {
        job->size = (long)IDOS->GetFileSize(file);
        IDOS->Close(file);
    }
    IExec->ObtainSemaphore(job->io);
    printf("worker: %s done\n", job->name);
    fflush(stdout);
    IExec->ReleaseSemaphore(job->io);
    return 0;
}

int main(void)
{
    static struct Job jobs[2] = {
        { "C:Version", 0, 0, NULL }, { "RAM:does-not-exist", 0, 0, NULL }
    };
    int started = 0;
    struct SignalSemaphore *io = IExec->AllocSysObjectTags(ASOT_SEMAPHORE, TAG_DONE);
    struct MsgPort *port = IExec->AllocSysObjectTags(ASOT_PORT, TAG_DONE);
    struct DeathMessage *death[2] = { NULL, NULL };

    if (io != NULL && port != NULL) {
        for (int i = 0; i < 2; i++) {
            jobs[i].io = io;
            death[i] = IExec->AllocSysObjectTags(ASOT_MESSAGE,
                ASOMSG_Size, sizeof(struct DeathMessage),
                ASOMSG_ReplyPort, port, TAG_DONE);
            if (death[i] != NULL &&
                IDOS->CreateNewProcTags(NP_Entry, worker, NP_Name, "worker",
                    NP_UserData, &jobs[i], NP_Child, TRUE, NP_StackSize, 65536,
                    NP_NotifyOnDeathMessage, death[i], TAG_DONE) != NULL)
                started++;
        }
        while (started > 0) {           /* no way out before all have ended */
            IExec->WaitPort(port);
            while (IExec->GetMsg(port) != NULL)
                started--;
        }
        for (int i = 0; i < 2; i++)
            printf("%-20s size %ld, DOS error %ld\n",
                   jobs[i].name, jobs[i].size, jobs[i].dos_error);
    }
    for (int i = 0; i < 2; i++)
        IExec->FreeSysObject(ASOT_MESSAGE, death[i]);
    IExec->FreeSysObject(ASOT_PORT, port);
    IExec->FreeSysObject(ASOT_SEMAPHORE, io);
    return 0;
}
```

The output is the same with newlib and with clib2:

```text
worker: C:Version done
worker: RAM:does-not-exist done
C:Version            size 19020, DOS error 0
RAM:does-not-exist   size 0, DOS error 205
```

---

## Best Practices

1. Put `-mcrt` into one variable that compiler and linker both use.
2. Check `.__newlib_version` of the finished program, and state the requirement.
3. Link ported libraries only from the matching `local/` directory.
4. Use `fopen64()` and `off64_t`, or DOS functions, for files that can exceed 2 GB.
5. Free what you allocated from exec; the C library does not know about it.
6. In worker processes use DOS and exec functions and `IoErr()`.

---

## Pitfalls

### 1. Two Runtimes in One Program

```sh
# Wrong.
ppc-amigaos-gcc -mcrt=clib2 -c part.c
ppc-amigaos-gcc -mcrt=clib4 main.c part.o -o prog      # no error message
```

`part.o` was compiled with the structures of clib2 and is linked with functions of clib4. `struct stat` has another size, so `stat()` writes behind the variable. The linker accepts it. Use one `-mcrt` in `CFLAGS` *and* `LDFLAGS`, and only libraries from the matching `local/` directory:

```sh
# Right.
ppc-amigaos-gcc -mcrt=clib2 -c part.c
ppc-amigaos-gcc -mcrt=clib2 main.c part.o -o prog
```

### 2. errno After Another Thread Ran

```c fragment
/* Wrong in a program with several processes. */
if (fopen(name, "r") == NULL)
    report(errno);
```

`errno` is one variable for the whole program. Use DOS as in the example, or a semaphore around call and test:

```c fragment
/* Right: IoErr() belongs to the process that calls it. */
BPTR file = IDOS->Open(name, MODE_OLDFILE);
if (file == ZERO)
    report(IDOS->IoErr());
```

### 3. Buffered Output and system()

```c fragment
/* Wrong. */
printf("starting\n");
system("list");          /* the output of list can appear first */
```

`printf()` fills a buffer in the program, the command writes directly. With newlib and output into a file, the order was indeed wrong. Empty the buffer before `system()` and before `CreateNewProc()`:

```c fragment
/* Right. */
printf("starting\n");
fflush(stdout);
system("list");
```

### 4. "Works Here" With a Young Function

The developer's machine has a newer newlib than the user's. Inspect `.__newlib_version` in the release makefile, as shown in [Building Projects](building_projects.md).

### 5. Ctrl-C Ends the Program Inside printf()

newlib tests for Ctrl-C in its output functions and ends the program. Libraries and memory allocated from exec stay behind. Switch that off and test for the signal yourself:

```c fragment
signal(SIGINT, SIG_IGN);
/* ... in the main loop: */
if (IExec->SetSignal(0, SIGBREAKF_CTRL_C) & SIGBREAKF_CTRL_C)
    running = FALSE;            /* leave through the normal exit path */
```

A complete case is in [Sockets](../10_networking/bsdsocket.md).[^pitfalls]

---

## Compared with Other Systems

| System | C library | Where the code is | Tied to the system version |
|---|---|---|---|
| **AmigaOS 4** | newlib, clib2 or clib4, chosen by the program | system library, program, or installed library | newlib yes, clib2 no |
| AmigaOS 3.x | the one of the compiler | normally in the program | no |
| Linux | glibc in most distributions, musl in some such as Alpine | normally a shared object | yes; glibc checks by symbol versions |
| Windows | runtime of Visual C++ (UCRT) | DLL, or in the program | part of Windows since version 10; older versions need an update |
| macOS | libSystem | shared library, required | yes |

The closest relative of newlib's rule "too new for this system" is the message ``version `GLIBC_2.xx' not found`` on Linux.[^others]

What a programmer from 3.x or Linux may expect, and what happens:

| Expectation | OS 4 |
|---|---|
| The C library is linked in (3.x) | newlib and clib4 are system-wide libraries; the program has stubs |
| A new libc symbol gives a link or loader error (Linux) | the program starts and newlib's startup code refuses with return code 20 |
| `errno` is per thread | it is one variable |
| Process end frees everything | only what the C library knows |
| `/dev`, `/tmp`, `..` | volumes, the assign `T:`, `/`; Unix names only with `-lunix`. See [File Names](#file-names) |
| `fork()` | does not exist in newlib; use `CreateNewProcTags()` |

---

## FAQ

**Can I replace `newlib.library` on the user's system?** No. It is a Kickstart module, loaded with the kernel, and part of AmigaOS; a newer one comes only with a system update. If your program needs a newer version than the user has, there are two honest ways: avoid the young function, so that the program starts everywhere, or name the update in the requirements ("needs FE Update 2, newlib.library 53.62"). The table in [A Version for Every Function](#a-version-for-every-function) says which release has which version.

**Do I need a C library at all?** No. Programs can use exec and DOS alone, and libraries and drivers usually do.

---

## Open Questions

- How clib4 behaves with a matching library.
- Whether newlib is thread-safe by design. The tests found no error in `malloc()` and `printf()`; other functions were not examined.
- Where `newlib.library` takes the memory for `malloc()` from, and whether a block may be freed in another process of the same program.
- Whether a thread of `pthreads.library` is a DOS process.

---

## References

- SDK 54.25: `Documentation/Libs/newlib/releasenotes`, `clib2/include/dos.h`, `clib4/include/unistd.h`, `dos/dosextens.h`, `newlib/lib/crtbegin.o`, `newlib/lib/libc.a`, `clib4/lib/crtbegin.o`
- [clib4](https://github.com/AmigaLabs/clib4), source and releases
- [clib2](https://github.com/adtools/clib2), source

## See Also

- [Cross Compiling](cross_compiling.md)
- [Processes](../05_dos/processes.md): children, death messages
- [ELF Executables](../04_executables/elf_executables.md): loader, stack, entry point
- [Memory](../03_exec/memory.md): the memory of exec, from which the C library takes its heap
- [Writing a Library](../04_executables/writing_a_library.md)

[^clib4origin]: `clib4/LICENSE` and `clib4/include` in the cross-compiler image.
[^size]: Built with `-O2` and stripped; column `text` of `ppc-amigaos-size`. The stubs were read from `newlib/lib/libc.a` and `clib4/lib/libc.a`.
[^startup]: Disassembly of `newlib/lib/crtbegin.o`.
[^cleanup]: Tried on the emulated X5000.
[^versions]: Read from the stubs in the `libc.a` of SDK 54.25; the versions of the systems are those of the module in the packages. The message was printed on the emulated X5000.
[^fe1newlib]: Files of the FE Update 1 archive and of the X5000 disc, compared in [Final Edition and FE Update 1](../16_updates/final_edition_and_update1.md#newer-on-the-x5000-disc-not-in-the-archive).
[^context]: `dos/dosextens.h`, and `Documentation/Libs/newlib/releasenotes` in the SDK.
[^clib2]: `clib2/include/dos.h`; the missing number was seen on the emulated X5000.
[^clib4]: To collect the data, the revision number of the loaded library was changed in memory. The release date comes from the project page; the content of Hyperion's SDK from its installer archive.
[^numbers]: Run on the emulated X5000 with newlib.library 53.36; the column for clib4 comes from the patched 2.4 library, see above.
[^malloc]: newlib: the release at the end was tried on the emulated X5000, see Start-up; the test with two processes is the one in Threads. clib2: comment on the allocator in `clib2/include/stdlib.h`; `stdlib_malloc.c` of the [public source](https://github.com/adtools/clib2) for the pool, the flag and the semaphore; the objects `stdlib_malloc.o` and `stdlib_free.o` in `clib2/lib/libc.a` of the image refer to no lock. clib4: `library/stdlib/malloc.c` of the [public source](https://github.com/AmigaLabs/clib4), and the disassembly of `malloc` in `clib4.library` of the image, which passes an alignment of 16. Nothing in this section was run for clib2 and clib4.
[^pthreads]: Symbols of `local/newlib/lib/libpthread.a`, `local/clib2/lib/libpthread.a` and `clib4/lib/libpthread.a` in the image, their headers, and the string "Can't open pthreads.library 53" in the first two. `pthreads.library` on the system disks: [Release Matrix](../16_updates/release_matrix.md). clib4: `library/pthread/pthread_create.c` of the public source. A program with `pthread_create()` and `pthread_join()` was linked with each runtime.
[^names]: Tried with newlib and clib2 on the emulated X5000, with the RAM disk as current directory. For clib4: `clib4/include/unistd.h`, and a string in `clib4.library`.
[^threads]: Tried on the emulated X5000. The rule about `exit()`: release notes of newlib.
[^pitfalls]: The accepted link was tried with the tools of the image, the order of the output and Ctrl-C on the emulated X5000 with newlib.
[^others]: AmigaOS 3.x: [vbcc manual](http://www.ibaug.de/vbcc/doc/vbcc.pdf) and [C runtimes of the Amiga GCC](https://github.com/AmigaPorts/m68k-amigaos-gcc/blob/master/doc/runtimes.md). Linux: [libc(7)](https://man7.org/linux/man-pages/man7/libc.7.html), [Alpine Linux](https://www.alpinelinux.org/about/), [version check of glibc](https://github.com/bminor/glibc/blob/master/elf/dl-version.c), [errno(3)](https://man7.org/linux/man-pages/man3/errno.3.html), [_exit(2)](https://man7.org/linux/man-pages/man2/_exit.2.html), [hier(7)](https://man7.org/linux/man-pages/man7/hier.7.html), [fork(2)](https://man7.org/linux/man-pages/man2/fork.2.html). Windows: [Universal CRT](https://learn.microsoft.com/en-us/cpp/windows/universal-crt-deployment) and [`/MD`, `/MT`](https://learn.microsoft.com/en-us/cpp/build/reference/md-mt-ld-use-run-time-library). macOS: [QA1118](https://developer.apple.com/library/archive/qa/qa1118/_index.html) on static linking.
