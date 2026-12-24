[← Home](../README.md) · [Executables, Linking and 68k Code](README.md)

# Shared Objects — SObjs:, Binding, dlopen()

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE (elf.library 53.27); differences in 54.x are marked

## Overview

A *shared object* is a file of compiled code, with the ending `.so`, that a program is joined with when it starts or while it runs. The idea comes from Unix systems. AmigaOS 4 supports it beside its own Amiga libraries, and has done so since elf.library 52.2.

Why a second mechanism? Large programs from Unix systems expect to be cut into parts that the linker joins at run time: a program calls into an object, the object calls back into the program, and both use the same global variable. An Amiga library cannot do that. Its functions are reached through an interface, its data is private, and it knows nothing about the symbols of its caller.

The name promises more than AmigaOS delivers. Start a program twice, let both copies load the same `.so` file, and print the address of one function in it: the two addresses differ. On Linux they may differ too, but both map to the same physical pages. Here they are two copies in memory. A shared object on AmigaOS is shared as a file, not in memory.[^copies]

You meet shared objects in two situations: you port a program that brings them, or you want plug-ins that use functions and variables of your program. For everything else a library is the better choice. Hans-Jörg Frieden, one of the authors of AmigaOS 4, names the drawbacks himself in the AmigaOS wiki. He recommends shared objects for ported software and for plug-ins of one application, and libraries for nearly everything else.[^frieden]

You should know what a program file contains, see [ELF Executables](elf_executables.md), and how an Amiga library is called, see [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md).

## Basic Use

For a program that uses POSIX functions, loading works as on Linux:

```c fragment
/* Excerpt: dlfcn.h, linked with libdl.so (see "Loading by Hand"). */
void *plug = dlopen("plug.so", RTLD_LOCAL);

if (plug != NULL) {
    int (*mul)(int) = (int (*)(int))dlsym(plug, "plug_mul");
    if (mul != NULL)
        printf("%d\n", mul(6));
    dlclose(plug);
} else {
    printf("%s\n", dlerror());
}
```

Put the file into the drawer of the program or into `SObjs/` below it. A [complete example](#complete-example-a-plug-in-without-the-posix-layer) without the POSIX functions follows below.

## Library or Shared Object

The two have little in common except their purpose:

| | Library | Shared object |
|---|---|---|
| Directory | `LIBS:` | `SOBJS:` |
| File | `name.library`, `ET_EXEC` | `libname.so`, `ET_DYN` |
| Loader | ramlib and exec | elf.library |
| Code in memory | once | once per program |
| Writable data | one library base for all callers | one copy per program |
| Version check | in `OpenLibrary()` and `GetInterface()` | none |
| Binding | by offset in an interface | by symbol name |
| Callable from 68k code | possible | no |
| Can export variables by name | no, only fields of the library base | yes |

Two programs that use the same object and the same library show the difference in memory:

```mermaid
flowchart LR
    FILE["SOBJS:plug.so"] -->|"loaded by A"| C1
    FILE -->|"loaded by B"| C2
    subgraph P1["Program A"]
        C1["plug.so, copy 1:<br/>code and data,<br/>listed at ELF handle A"]
    end
    subgraph P2["Program B"]
        C2["plug.so, copy 2:<br/>code and data,<br/>listed at ELF handle B"]
    end
    P1 -->|"OpenLibrary()"| L["x.library:<br/>one copy of the code,<br/>one library base"]
    P2 -->|"OpenLibrary()"| L
```

### When to Use Which

| Situation | Choice | Reason |
|---|---|---|
| New reusable component | [library](writing_a_library.md) | one copy, version checks, usable from every compiler |
| Port of a program with 20 `.so` dependencies | shared objects, or static linking | the interfaces are not yours to change |
| Plug-in for one application | shared object | direct access to host symbols and variables |
| Plug-in API for other developers | library | the interface is versioned |
| Driver, handler, Kickstart module | library or device | shared objects need a process and a file system |
| Single tool that needs `libz` | link statically | no installation, no version conflict |

## Which Programs Use Shared Objects

Mostly ported software. The system disk of Update 1 has 37 entries in `SObjs/`, 45 MB in total: the C and C++ run-time objects (`libc.so`, `libgcc.so`, `libstdc++.so`, `libpthread.so`) and many ported ones such as `libz`, `libpng16`, `libfreetype`, and `libcairo`. Only a few system programs need them, for example `C/Python` and the `ntfs` tools.

No library, device, or Kickstart module on that disk depends on a shared object. Kickstart modules and device drivers could not, because shared objects need a running system with files.[^users]

## What Is in the File

GCC builds a shared object with `-fPIC -shared`:

```sh
ppc-amigaos-gcc -mcrt=newlib -O1 -fPIC -shared plug.c -o plug.so
```

The result differs from an [ordinary executable](elf_executables.md) in these points:[^file]

| Property | Program | Shared object |
|---|---|---|
| `e_type` | `ET_EXEC` | `ET_DYN` |
| Link base | 0x01000000 | 0x10000000 |
| `.dynamic` section | absent in static programs | present |
| `DT_NEEDED` | absent in static programs | `libgcc.so`, `libc.so` |
| Symbols for binding | none needed | `.dynsym`, `.dynstr`, `.hash` |
| `DT_AMIGAOS_DYNVERSION` (0x6000000E) | 2 in dynamic programs | 2 |
| Global data access | absolute | through a table (`.got2`) |

`DT_AMIGAOS_DYNVERSION` is specific to AmigaOS. It tells elf.library which layout the call table (PLT, procedure linkage table) has. Files without the tag count as version 1.

A static program is one without a `.dynamic` section. The GCC default is static linking, because the driver passes `-Bstatic`. The option `-use-dynld` removes that and lets the linker bind to `.so` files.

## How a Dynamic Program Starts

```mermaid
flowchart TB
    A["LoadSeg(program)"] --> B["Load sections"]
    B --> C{"DT_NEEDED name left?"}
    C -->|"yes: next name"| D{"Already in this program?"}
    D -->|"no"| F["Search and load the file"]
    F -->|"not found"| X["Requester, load fails"]
    F -->|"loaded: walk its own<br/>DT_NEEDED names too"| C
    D -->|"yes"| E["Count one more user"]
    E --> C
    C -->|"no"| G["Relocate, bind symbols"]
    G --> H["Constructors, then main()"]
```

1. elf.library loads the sections of the program, then each object named in `DT_NEEDED`, recursively.
2. An object that is already in the list of *this* program is not loaded again. The comparison uses the name and ignores case. The list hangs on the ELF handle of the main program, which is why two programs never share an entry.
3. The relocations are applied. A symbol is searched first in the main program, then in the loaded objects in list order. A definition in the program therefore replaces one in an object.
4. The code and constants become read-only, and the constructors run.[^start]

If an object is missing, the load should end with a requester and an error. In practice elf.library before 54.5 may take the program down with Guru 0100000F, and with a stock kernel the whole system: see [Pitfall 2](#2-the-requester-nobody-sees).

### The Search Path

A name with a colon, for example `Work:MyApp/plug.so`, is absolute. Only that file is tried. Every other name is searched in this order:[^path]

| Step | Place | Remark |
|---|---|---|
| 1 | current directory | depends on how the program was started |
| 2 | `DT_RPATH` | main program only, one path only |
| 3 | `PROGDIR:` | directory of the program |
| 4 | `PROGDIR:SObjs/` | the right place for private objects |
| 5 | `SOBJS:` | system-wide |

### Lazy Binding

A call to a function in another object goes through an 8-byte entry in the PLT. Normally elf.library fills in all entries while it loads the program (eager binding). With the environment variable `ELF.LazyBinding` set to `yes`, `on`, or `1`, it leaves the entries alone, and the first call of each function does the work:

```mermaid
sequenceDiagram
    participant C as Caller
    participant P as PLT entry
    participant R as Resolver in elf.library
    participant T as Target function
    Note over C,T: First call
    C->>P: call
    P->>R: unpatched entry leads to the resolver
    R->>R: save argument registers, search the name
    alt symbol not found
        Note over R: requester, then the<br/>process is suspended<br/>forever
    else target less than 8 MiB away
        R->>P: patch entry to a direct branch
        R->>T: jump to the target
        T-->>C: return
    else target farther away
        R->>P: patch entry to use the address table
        R->>T: jump to the target
        T-->>C: return
    end
    Note over C,T: Every later call
    C->>P: call
    P->>T: patched entry, no resolver
    T-->>C: return
```

*The branch "symbol not found" also applies to an entry that eager binding could not resolve: it still leads to the resolver, see [Pitfalls](#pitfalls).*[^lazy]

The direct branch is used only for targets less than 8 MiB away, although the instruction would reach 32 MiB. Everything farther goes through the address table.

Lazy binding shortens the start of a large program and moves the errors from the start to a random later moment.

## Loading by Hand

elf.library exports three functions for run-time loading: `DLOpen()`, `DLSym()`, and `DLClose()`. They take the ELF handle of the calling program as the first argument, because the list of objects belongs to it. That handle must be open; the copy that dos.library keeps is closed, so a program reopens it first.

The calls of the [complete example](#complete-example-a-plug-in-without-the-posix-layer) in their order. The first three only reopen the handle:

```mermaid
sequenceDiagram
    participant H as Host program
    participant D as dos.library
    participant E as elf.library
    participant P as Copy of the object
    H->>D: GetProcSegList(), GetSegListInfoTags(GSLI_ElfHandle)
    D-->>H: the closed ELF handle of the program
    H->>E: OpenElfTags(OET_ElfHandle)
    E-->>H: the handle, open
    H->>E: DLOpen(handle, name, flags)
    E->>E: search the file, see The Search Path
    E->>P: load a copy for this program, list it at the handle
    E-->>H: object handle, or NULL
    H->>E: DLSym(handle, object, name, &address)
    E-->>H: ELF32_NO_ERROR and the address
    H->>P: call through the address, elf.library takes no part
    H->>E: DLClose(handle, object)
    H->>E: CloseElfTags(handle, CET_ReClose, TRUE)
```

The POSIX functions `dlopen()`, `dlsym()`, `dlclose()`, and `dlerror()` are a thin layer on top, in `libdl.so`, with the header `dlfcn.h`. Do not be surprised if your cross compiler lacks the link library: ours did, but a program linked against the `libdl.so` of a system disk worked. They behave as you would expect, up to the point where a second process comes in:[^dl]

| Action | Result |
|---|---|
| `dlopen("nosuch.so")` | NULL, `dlerror()` = `required object missing` |
| `dlopen("plug.so")` twice in one program | the same handle |
| `dlsym()` for a missing name | NULL |
| Function address in the parent and in a child process | 0x7F70F538 and 0x7F6D7538 |
| Counter in the object after the child used its copy | unchanged in the parent |

## Complete Example: A Plug-In Without the POSIX Layer

The plug-in has no dependencies at all, so it is linked with `-nostdlib`:

```c
/* ppc-amigaos-gcc -O1 -fPIC -shared -nostdlib leaf.c -o leaf.so */
int plug_scale = 5;

int plug_mul(int value)
{
    return value * plug_scale;
}
```

The host is an ordinary static program that expects the plug-in in its own directory. It prints 30 and then 54. Automatic opening of elf.library needs `-lauto`.[^example]

```c
#include <proto/dos.h>
#include <proto/elf.h>
#include <proto/exec.h>
#include <dos/dostags.h>
#include <stdio.h>

typedef int (*MulFunc)(int);

/* Returns an open handle for the running program, or NULL. */
static Elf32_Handle open_self(void)
{
    Elf32_Handle closed = NULL;
    BPTR seglist = IDOS->GetProcSegList(NULL, GPSLF_RUN);

    if (seglist != ZERO)
        IDOS->GetSegListInfoTags(seglist, GSLI_ElfHandle, &closed, TAG_DONE);
    if (closed == NULL)
        return NULL;
    return IElf->OpenElfTags(OET_ElfHandle, closed, TAG_DONE);
}

int main(void)
{
    int rc = RETURN_FAIL;
    Elf32_Handle self = open_self();
    if (self == NULL)
        return rc;

    /* LOCAL: DLSym() with ELF32_RTLD_DEFAULT does not search the plug-in. */
    APTR plug = IElf->DLOpen(self, "leaf.so", ELF32_RTLD_LOCAL);
    if (plug != NULL)
    {
        APTR mul = NULL, scale = NULL;

        if (IElf->DLSym(self, plug, "plug_mul", &mul) == ELF32_NO_ERROR &&
            IElf->DLSym(self, plug, "plug_scale", &scale) == ELF32_NO_ERROR)
        {
            printf("%d\n", ((MulFunc)mul)(6));
            *(int *)scale = 9;          /* variables are exported too */
            printf("%d\n", ((MulFunc)mul)(6));
            rc = RETURN_OK;
        }
        /* No pointer into the plug-in may be used after this line. */
        IElf->DLClose(self, plug);
    }
    else
        printf("cannot load leaf.so\n");

    IElf->CloseElfTags(self, CET_ReClose, TRUE, TAG_DONE);
    return rc;
}
```

`ELF32_RTLD_LOCAL` limits only the special handles of `DLSym()`. The routine that binds relocations walks the whole object list and does not test the flag, so do not use it to hide clashing names.

A static host exports no symbols. If the plug-in needs functions of the host, pass their addresses in a structure. The alternative is a dynamic host linked with `-use-dynld -Wl,--export-dynamic`; without the second option our test host had no `host_value` in its dynamic symbol table.

## Best Practices

1. Prefer a library, or static linking, whenever you are free to choose.
2. Ship private objects in `PROGDIR:SObjs/`, never in `SOBJS:`.
3. Link objects with `-Wl,--no-undefined` and read the list.
4. Look at `DT_NEEDED` of the finished program with `readelf -d`, and ship what it names.
5. Ask for each function of a plug-in with `DLSym()` or `dlsym()` before you use it.
6. Drop all pointers into an object before you close it.
7. Leave `ELF.LazyBinding` off while you test, so that errors appear at the start.

## Pitfalls

### 1. "The Silent Missing Symbol": Found at the First Call

A program starts, its window opens, and you conclude that all symbols were found. They need not have been. The eager binding of elf.library 53.27 does not report a function it cannot resolve; the PLT entry simply stays on the resolver. The first call of the function opens a requester, "Unable to resolve symbol", and the process is suspended forever. It cannot release its locks or windows any more.

Check at build time with `-Wl,--no-undefined`:

```sh
# Wrong: links without a word, even with a misspelled function name.
ppc-amigaos-gcc -mcrt=newlib -fPIC -shared plug.c -o plug.so
# Right: a check, which fails and lists what is open.
ppc-amigaos-gcc -mcrt=newlib -fPIC -shared -Wl,--no-undefined plug.c -o plug.so
```

The linker then lists every open symbol. `INewlib` and the functions of the host are expected in that list, because the main program supplies them. In addition, test a plug-in with `DLSym()` for each function that you need.

### 2. "The Requester Nobody Sees"

An installer or a background script starts a dynamic program whose object is missing. For a missing `DT_NEEDED` entry elf.library opens a requester through intuition.library before it returns the error, and the script waits until somebody clicks.

It can get worse after the click. When `C:Python` lacked `libz.so.1`, the error path freed a wrong address, the program ended in Guru 0100000F, and a stock kernel froze with it. FE Update 3 with elf.library 54.5 repairs this ([L1](../13_diagnostics/known_defects.md#l1-missing-shared-object)). `DLOpen()` with a missing file name only returned NULL when we tried it, but an existing plug-in with a missing dependency takes the `DT_NEEDED` path.

Ship the objects in `PROGDIR:SObjs/`, and look at the finished program to see what it needs:

```sh
ppc-amigaos-readelf -d myprogram | grep NEEDED
```

### 3. "Last Installer Wins"

Copy your own build of `libpng16.so` to `SOBJS:`, and the next program gets it, with your compile options. There is no version check. Private copies belong in `PROGDIR:SObjs/`, which is searched before `SOBJS:`. For the system directory, replace a file only with a compatible newer one.

### 4. "Linked, but Still Static"

```sh
# Wrong.
ppc-amigaos-gcc -mcrt=newlib main.c -L. -lplug -o main
```

The driver links with `-Bstatic` and does not consider `libplug.so`. Add `-use-dynld`. With GCC 11.5.0 the link then failed with undefined `__gthread_` symbols from `libgcc.so`, until a thread model was selected with `-athread=native` or `-athread=single`:

```sh
# Right.
ppc-amigaos-gcc -mcrt=newlib -use-dynld -athread=native main.c -L. -lplug -o main
```

### 5. "Shared Between Processes": Global Variables as a Channel

```c fragment
/* Wrong: program B has a variable of the same name in its own copy. */
extern int plug_scale;
plug_scale = 9;             /* program A */
```

A global variable in an object cannot exchange data between two programs, because each program has its own copy. Use a library base, a named message port, or named memory in exec.[^pitfalls]

## Compared with Other Systems

| | AmigaOS 4 `.so` | Linux `.so` | Windows DLL |
|---|---|---|---|
| Loader | elf.library | `ld.so`, in the process | part of the system |
| Code of two programs | two copies | one copy | one copy, if loaded at the same address |
| Data | one copy per program | one copy per program | one copy per program |
| Search path | current directory, `PROGDIR:`, `SOBJS:` | `LD_LIBRARY_PATH`, run path, cache of `ldconfig`, standard directories | directory of the program, system directories, current directory, `PATH` |
| Versions | none | symbol versions and names such as `libz.so.1` | by file name or manifest |
| Object uses symbols of the program | yes, with `--export-dynamic` | yes, with `--export-dynamic` | only by linking against the exports of one named program |
| Missing function | process stops at the first call | error at the start or at the first call | error at the start |

AmigaOS 3.x has no shared objects. The model of Linux explains binding, the tables and the POSIX calls well. It ends at memory: shared objects save none here.[^others]

From **Linux**: there is no `ld.so`, no `LD_LIBRARY_PATH`, and no `ldconfig`. The interpreter name that the linker writes into the file, `/usr/lib/ld.so.1`, has no meaning here. A file name such as `libz.so.1` must exist as a file or link. `DT_RPATH` in a shared object is ignored, and only one path is honored in the program.

From **3.x**: `OpenLibrary()` does not open shared objects, and closing the last program does not leave the object in memory for the next one.

## Open Questions

We did not check whether elf.library 54.x shares code pages between programs. The wiki text describes 4.1 Update 3, and our test 4.1 FE. We have also not tried `GetSOHandles()`, which is documented to list the shared objects of a program: it is newer (V53.42) than the elf.library 53.27 of our tests.

## References

- SDK 54.25: `elf.doc` (`DLOpen`, `DLSym`, `DLClose`, `InitSHLibs`), `libraries/elf.h`, newlib `dlfcn.h`
- AmigaOS wiki, [The Right Tool for the Job (Shared Objects)](https://wiki.amigaos.net/wiki/The_Right_Tool_for_the_Job_(Shared_Objects)), Hans-Jörg Frieden
- Disassembly of elf.library 53.27; output of GCC 11.5.0 and binutils 2.40
- Test programs in the emulated X5000

## See Also

- [ELF Executables](elf_executables.md)
- [PowerPC ABI](ppc_abi.md)
- [Writing a Library](writing_a_library.md)
- [Interface Catalog](../15_references/interface_catalog.md)

[^copies]: Tested with `dlopen()` in a parent and a child process on the emulated X5000, elf.library 53.27. Shared objects since 52.2: `elf.doc/DLOpen`.
[^frieden]: AmigaOS wiki, "The Right Tool for the Job", see References.
[^users]: Files and `DT_NEEDED` entries of the Update 1 disk. The reason for drivers comes from the wiki article.
[^file]: Output of GCC 11.5.0 and binutils 2.40, and the disassembly of elf.library 53.27 for the meaning of the tag.
[^start]: Disassembly of elf.library 53.27.
[^path]: Documented in `elf.doc/DLOpen`.
[^lazy]: Disassembly of elf.library 53.27.
[^dl]: Emulated X5000, elf.library 53.27.
[^example]: Run on the emulated X5000 with elf.library 53.27, and with 53.30 on the emulated Pegasos II and Sam460ex. The meaning of the flag: `elf.doc/DLOpen`; that the binding ignores it was read in the disassembly of 53.27.
[^pitfalls]: The requesters were read in the disassembly of elf.library 53.27. The one for a missing object, and the crash after it, were also seen on an emulated X5000: x5000-emu, `docs/os4-defects.md` §3. The missing version check is described in the wiki article, the thread models are options of GCC 11.5.0.
[^others]: Linux: [ld.so(8)](https://man7.org/linux/man-pages/man8/ld.so.8.html), [ldconfig(8)](https://man7.org/linux/man-pages/man8/ldconfig.8.html), [dlopen(3)](https://man7.org/linux/man-pages/man3/dlopen.3.html) and the [program loader](https://github.com/torvalds/linux/blob/master/fs/binfmt_elf.c). Windows: [advantages of dynamic linking](https://learn.microsoft.com/en-us/windows/win32/dlls/advantages-of-dynamic-linking), [data of a DLL](https://learn.microsoft.com/en-us/windows/win32/dlls/dynamic-link-library-data), [search order](https://learn.microsoft.com/en-us/windows/win32/dlls/dynamic-link-library-search-order), [side-by-side assemblies](https://learn.microsoft.com/en-us/windows/win32/sbscs/about-side-by-side-assemblies-), [mutual imports](https://learn.microsoft.com/en-us/cpp/build/mutual-imports), [PE format](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format) and the error ["Entry Point Not Found"](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-erref/596a1078-e883-4972-9bbc-49e60bebca55).
