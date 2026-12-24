[← Home](../README.md) · [Executables, Linking and 68k Code](README.md)

# Shared Objects

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE (elf.library 53.27); differences in 54.x are marked

## Overview

Start a program twice on AmigaOS 4, let both copies load the same `.so` file, and print the address of one function in it. The two addresses differ `[Live]`. On Linux they may differ too, but both map to the same physical pages. Here they are two copies in memory: a "shared object" on AmigaOS is not shared.

So why does it exist? Not to save memory. Large programs from Unix systems expect to be cut into parts that the linker joins at run time: a program calls into an object, the object calls back into the program, and both use the same global variable. An Amiga library cannot do that. Its functions are reached through an interface, its data is private, and it knows nothing about the symbols of its caller. AmigaOS 4 therefore offers ELF shared objects in addition to libraries, and has done so since elf.library 52.2 `[AutoDoc elf/DLOpen]`.

The name of the assign shows the split:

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

Hans-Jörg Frieden, one of the authors of AmigaOS 4, lists the same drawbacks in the AmigaOS wiki and recommends shared objects for ported software and for plug-ins of one application, and libraries for nearly everything else `[Web]`.

## What Uses Them

The examined Update 1 disk has 37 entries in `SObjs/`, 45 MB in total. There are the C and C++ run-time objects (`libc.so`, `libgcc.so`, `libstdc++.so`, `libpthread.so`), and many ported ones such as `libz`, `libpng16`, `libfreetype`, and `libcairo` `[RE]`. Only a few system programs need them, for example `C/Python` and the `ntfs` tools. No library, device, or Kickstart module on that disk has a `DT_NEEDED` entry `[RE]`. Shared objects need a running system with files, so Kickstart modules and device drivers cannot use them `[Web]`.

## The File

GCC builds a shared object with `-fPIC -shared`:

```sh
ppc-amigaos-gcc -mcrt=newlib -O1 -fPIC -shared plug.c -o plug.so
```

The result differs from an [ordinary executable](elf_executables.md) in these points `[RE]`:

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
2. An object that is already in the list of *this* program is not loaded again. The comparison uses the name and ignores case `[RE]`. The list hangs on the ELF handle of the main program, which is why two programs never share an entry.
3. The relocations are applied. A symbol is searched first in the main program, then in the loaded objects in list order `[RE]`. A definition in the program therefore replaces one in an object.
4. The code and constants become read-only, and the constructors run.

### The Search Path

A name with a colon, for example `Work:MyApp/plug.so`, is absolute. Only that file is tried. Every other name is searched in this order `[AutoDoc elf/DLOpen]`:

| Step | Place | Remark |
|---|---|---|
| 1 | current directory | depends on how the program was started |
| 2 | `DT_RPATH` | main program only, one path only |
| 3 | `PROGDIR:` | directory of the program |
| 4 | `PROGDIR:SObjs/` | the right place for private objects |
| 5 | `SOBJS:` | system-wide |

### Lazy Binding

A call to a function in another object goes through an 8-byte entry in the PLT. Normally elf.library fills in all entries while it loads the program (eager binding). With the environment variable `ELF.LazyBinding` set to `yes`, `on`, or `1`, it leaves the entries alone `[RE]`:

- The first call lands in a resolver inside elf.library, which saves the argument registers and searches the symbol by name.
- The resolver patches the entry. If the target is less than 8 MiB away, the entry becomes a direct branch. elf.library does not use the full 32 MiB reach of the instruction. Otherwise the entry goes through an address table.
- All later calls use the patched entry.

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

*Lazy binding. The branch "symbol not found" also applies to an entry that eager binding could not resolve: it still leads to the resolver, see [Pitfalls](#pitfalls). elf.library 53.27 `[RE]`.*

Lazy binding shortens the start of a large program and moves the errors from the start to a random later moment.

## Loading by Hand

elf.library exports three functions for run-time loading: `DLOpen()`, `DLSym()`, and `DLClose()`. They take the ELF handle of the calling program as the first argument, because the list of objects belongs to it. That handle must be open; the copy that dos.library keeps is closed, so a program reopens it first.

The POSIX functions `dlopen()`, `dlsym()`, `dlclose()`, and `dlerror()` are a thin layer on top, in `libdl.so`. Their header is `dlfcn.h`. The link library was not part of the cross compiler image used for this article, but a program linked against the `libdl.so` of a system disk worked `[Live]`.

A test with `dlopen()` in the emulated X5000 gave this result `[Live]`:

| Action | Result |
|---|---|
| `dlopen("nosuch.so")` | NULL, `dlerror()` = `required object missing` |
| `dlopen("plug.so")` twice in one program | the same handle |
| `dlsym()` for a missing name | NULL |
| Function address in the parent and in a child process | 0x7F70F538 and 0x7F6D7538 |
| Counter in the object after the child used its copy | unchanged in the parent |

## Example: A Plug-In Without the POSIX Layer

The plug-in has no dependencies at all, so it is linked with `-nostdlib`:

```c
/* ppc-amigaos-gcc -O1 -fPIC -shared -nostdlib leaf.c -o leaf.so */
int plug_scale = 5;

int plug_mul(int value)
{
    return value * plug_scale;
}
```

The host is an ordinary static program. It was run with the plug-in in its own directory. It printed 30 and then 54 `[Live]`, elf.library 53.27; with 53.30 the emulated Pegasos II and Sam460ex gave the same. Automatic opening of elf.library needs `-lauto`.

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

`ELF32_RTLD_LOCAL` limits only the special handles of `DLSym()` `[AutoDoc elf/DLOpen]`. The routine that binds relocations walks the whole object list and does not test the flag `[RE]`, so do not use it to hide clashing names.

A static host exports no symbols. If the plug-in needs functions of the host, pass their addresses in a structure. The alternative is a dynamic host linked with `-use-dynld -Wl,--export-dynamic`; without the second option the test host had no `host_value` in its dynamic symbol table `[RE]`.

## When to Use, When Not

| Situation | Choice | Reason |
|---|---|---|
| New reusable component | [library](writing_a_library.md) | one copy, version checks, usable from every compiler |
| Port of a program with 20 `.so` dependencies | shared objects, or static linking | the interfaces are not yours to change |
| Plug-in for one application | shared object | direct access to host symbols and variables |
| Plug-in API for other developers | library | the interface is versioned |
| Driver, handler, Kickstart module | library or device | shared objects need a process and a file system |
| Single tool that needs `libz` | link statically | no installation, no version conflict |

## Pitfalls

### 1. "The Silent Missing Symbol"

**Wrong**: start a program, see its window, and conclude that all symbols were found.

**Why**: the eager binding of elf.library 53.27 does not report a function it cannot resolve. The PLT entry stays on the resolver. The first call of the function opens a requester, "Unable to resolve symbol", and the process is suspended forever `[RE]`. It cannot release its locks or windows any more.

**Right**: check at build time with `-Wl,--no-undefined`. The linker then lists every open symbol. `INewlib` and the functions of the host are expected in that list, because the main program supplies them. In addition, test a plug-in with `DLSym()` for each function that you need.

### 2. "The Requester Nobody Sees"

**Wrong**: an installer or a background script starts a dynamic program whose object is missing.

**Why**: for a missing `DT_NEEDED` entry elf.library opens a requester through intuition.library before it returns the error `[RE]`. A script waits at this point until somebody clicks. `DLOpen()` with a missing file name only returned NULL in the test `[Live]`. An existing plug-in with a missing dependency takes the `DT_NEEDED` path.

**Right**: ship the objects in `PROGDIR:SObjs/`, and use `readelf -d` on the finished program to see what it needs.

### 3. "Last Installer Wins"

**Wrong**: copy your own build of `libpng16.so` to `SOBJS:`.

**Why**: there is no version check. The next program gets your build, with your compile options `[Web]`.

**Right**: private copies belong in `PROGDIR:SObjs/`, which is searched before `SOBJS:`. For the system directory, replace a file only with a compatible newer one.

### 4. "Linked, but Still Static"

**Wrong**:

```sh
ppc-amigaos-gcc -mcrt=newlib main.c -L. -lplug -o main
```

**Why**: the driver links with `-Bstatic` and does not consider `libplug.so`.

**Right**: add `-use-dynld`. With the tested GCC 11.5.0 the link then failed with undefined `__gthread_` symbols from `libgcc.so`, until a thread model was selected with `-athread=native` or `-athread=single` `[RE]`.

### 5. "Shared Between Processes"

**Wrong**: use a global variable in an object to exchange data between two programs.

**Why**: each program has its own copy `[Live]`.

**Right**: a library base, a named message port, or named memory in exec.

## What Programmers From Other Systems Get Wrong

- **From Linux**: there is no `ld.so`, no `LD_LIBRARY_PATH`, and no `ldconfig`. The interpreter name that the linker writes into the file, `/usr/lib/ld.so.1`, has no meaning here. A file name such as `libz.so.1` must exist as a file or link.
- **From Linux**: `DT_RPATH` in a shared object is ignored, and only one path is honored in the program `[AutoDoc]`.
- **From 3.x**: `OpenLibrary()` does not open shared objects, and closing the last program does not leave the object in memory for the next one.

## What Is Not Known

- `GetSOHandles()` exists since V53.42 `[AutoDoc]` and could not be tested with elf.library 53.27.
- Whether elf.library 54.x shares code pages between programs was not checked. The wiki text describes 4.1 Update 3, and the test here describes 4.1 FE.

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
