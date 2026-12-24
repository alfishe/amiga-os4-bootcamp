[← Home](../README.md) · [Exec](README.md)

# Libraries and Interfaces — GetInterface, Versions, SetMethod

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE (exec 53.x); differences in 54.x are marked

## Overview

A *library* is a file of functions that programs share. It is loaded once, and every program that opens it uses the same copy. Nearly all of AmigaOS is made of libraries: dos.library for files, graphics.library for drawing, and the kernel itself, exec.library.

An *interface* is the table through which a program calls these functions. It is a C structure of function pointers with a header in front, so a call such as `IUtility->Stricmp()` is an ordinary indirect C call. A library can have several interfaces, each with a name and a version; the one with the normal functions is called `main`.

Getting the table takes two steps. `OpenLibrary()` loads the library if necessary and returns the *library base*, a small structure that stands for the open library: it carries the version number that you test, and it is what you hand to `CloseLibrary()` at the end. A native program cannot call anything through it. `GetInterface()` then returns the table. The linker option `-lauto` can do both steps for you, so many programs never show them.

If you come from AmigaOS 3.x: there one step was enough, because the functions hung on the base itself. The section [Compared with the 3.x Jump Table](#compared-with-the-3x-jump-table) shows both layouts side by side.

The design has a trap. **The compiler fixes the offset of every method, and nobody checks it at run time.** A program built with a new SDK, running on an older system, reads a function pointer from beyond the end of the table and jumps there. The library version is the only protection, and testing it is the program's job.

You should know C and function pointers. Programs usually keep both pointers in global variables with fixed names, `UtilityBase` and `IUtility`; [The Usual Form: Global Pointers](#the-usual-form-global-pointers) explains who defines them. Which libraries and interfaces exist is listed in the [Interface Catalog](../15_references/interface_catalog.md); how to build a library of your own is in [Writing a Library](../04_executables/writing_a_library.md).

---

## Basic Use

```c fragment
/* Excerpt: the pattern without error checks. */
struct Library *UtilityBase = IExec->OpenLibrary("utility.library", 53);
struct UtilityIFace *IUtility =
    (struct UtilityIFace *)IExec->GetInterface(UtilityBase, "main", 1, NULL);

if (IUtility->Stricmp("Amiga", "AMIGA") == 0)
    printf("equal\n");

IExec->DropInterface((struct Interface *)IUtility);
IExec->CloseLibrary(UtilityBase);
```

The two numbers mean different things. `OpenLibrary()` takes the lowest **library version** that will do. `GetInterface()` takes the exact **interface version**, which is almost always 1. The 53 is a version of utility.library; which number goes with which release of the system is in [OS Versions](../00_overview/os_versions.md#what-a-v-mark-means), and how to find the number for a given function in [SDK Layout](../12_toolchain/sdk_layout.md#how-to-read-the-version-marks). Release both in the reverse order. A [complete program](#complete-example-open-by-hand) with all checks follows below.

### Which Way for Which Need?

| Need | Use |
|---|---|
| An ordinary program, all libraries mandatory | `-lauto` |
| An optional library, or a clear error message | `OpenLibrary()` and `GetInterface()` by hand |
| A method newer than the oldest supported system | library version from the autodoc. `PositiveSize` only if none is documented: it proves that the slot exists, not that the method works |
| Per-caller state inside a library | an interface with `IFLF_PRIVATE` and a `Clone` method |
| Change the layout of an existing interface | a second interface version beside the first |
| Observe calls while debugging | `SetMethod()` |

---

## The Three Objects

A library that is open consists of a base, an extension of the base, and one or more interfaces:

```mermaid
flowchart LR
    PROG["Program"] -->|"OpenLibrary()"| BASE["struct Library<br/>lib_PosSize = 48"]
    BASE -->|"base + lib_PosSize"| EXT["struct ExtendedLibrary"]
    EXT -->|"ILibrary"| MGR["__library v1<br/>Open, Close,<br/>LibExpunge, GetInterface"]
    EXT -->|"Interfaces list"| M1["main v1"]
    EXT -->|"Interfaces list"| MGR
    EXT -->|"MainIFace"| M1
    M1 -->|"Data.LibBase"| BASE
    PROG -->|"GetInterface(main, 1)"| M1
```

The 48 bytes in the diagram are those of utility.library 54.1; other libraries have other sizes.[^objects]

### Library Base

`struct Library` looks as it did in 3.x, with one change. The padding byte is now `lib_ABIVersion`:

```c sdk=exec/libraries.h
enum enABIVersion
{
    LIBABI_68K    = 0, /* A 68k library (pre OS4) */
    LIBABI_MIFACE = 1  /* V50 multi interface library */
};      
```

The structure is 34 bytes long, not a multiple of four: the header packs it to two bytes on purpose, for compatibility.

### ExtendedLibrary

Native libraries carry a second structure behind the positive part, at `base + lib_PosSize`. It holds the list of interfaces, a pointer to the manager interface (`ILibrary` for libraries, `IDevice` for devices) and `MainIFace`, which the header comments as "For 68k cross-calls". Programs do not need it. Debuggers do, and it explains why a library object must not be allocated by hand.

### Interface

Every interface starts with 60 bytes of `InterfaceData`:

```c sdk=exec/interfaces.h
struct InterfaceData
{
    struct Node     Link;              /* Node for linking several interfaces */   
    struct Library *LibBase;           /* Library this interface belongs to */     

    uint32          RefCount;          /* Reference count */                       
    uint32          Version;           /* Version number of the interface */       
    uint32          Flags;             /* Various flags (see below) */             
    uint32          CheckSum;          /* Checksum of the interface */             
    uint32          PositiveSize;      /* Size of the function pointer part, (with this struct) */     
    uint32          NegativeSize;      /* Size of the data area */
    APTR            IExecPrivate;      /* Private copy of IExec */
    APTR            EnvironmentVector; /* Base address for base relative code */
    uint32          Reserved3;
    uint32          Reserved4;
};
```

Four standard methods follow at offsets 60 to 72: `Obtain`, `Release`, `Expunge`, `Clone`. The library's own methods start at offset 76. Two sizes describe the object, like the two sizes of an old library base: function pointers in the positive direction, optional instance data in the negative direction.

```text
 iface - NegativeSize   ┌──────────────────────────────┐
                        │ instance data (often none)   │
 iface + 0              ├──────────────────────────────┤
                        │ InterfaceData, 60 bytes      │
 iface + 60             ├──────────────────────────────┤
                        │ Obtain Release Expunge Clone │
 iface + 76             ├──────────────────────────────┤
                        │ library methods, 4 bytes each│
 iface + PositiveSize   └──────────────────────────────┘
```

---

## What a Call Looks Like

`IExec->AllocSysObjectTags(...)` compiles to four instructions:[^call]

```asm
lwz   r3,24(r30)     # r3 = IExec: the hidden first argument, Self
lwz   r9,704(r3)     # load the method pointer; 704 = offset of the method
mtctr r9
bctrl
```

In a disassembly the offset 704 is all you see of the function, and a table of offsets turns it back into a name. The base is not involved in the call; a method that needs it finds it in `Self->Data.LibBase`, at offset 16.

The C source does not show `Self`. Methods are declared `APICALL`, which is `__attribute__((libcall))` for GCC, and the attribute makes the compiler pass the interface pointer as a hidden first argument. The source therefore looks like a C++ method call. A function that you install with `SetMethod()` must declare `Self` explicitly.

### Compared with the 3.x Jump Table

Interfaces solve three problems of the 3.x jump table: it needed a base pointer in the 68k register `A6`, it could describe only one set of functions per library, and its entries were 68k `JMP` instructions.

In 3.x the base was everything. `A6` pointed to it, and the jump table lay directly below: 6 bytes per entry, first four standard entries, then the first function of the library at −30 (read out of the [interface descriptions](../12_toolchain/sdk_layout.md#interface-descriptions) in the SDK). OS 4 has turned the table around and moved it into the second object:

<img src="assets/jump_table_and_interface.svg" width="980" alt="Left: A6 points to the library base, 68k jump instructions lie at negative offsets below it. Right: r3 points to an interface with function pointers at positive offsets, and its field LibBase points back to the library">

*Left, the table lies in front of the base, at negative offsets. Right, it is part of an object of its own; the numbers 1 to 3 are the four instructions above.*[^picture]

---

## Two Counters to Balance

Give an interface back with the partner of the call that got it: `DropInterface()` after `GetInterface()`, `Release()` after `Obtain()`.[^counts]

| Counter | Up | Down | Protects |
|---|---|---|---|
| `lib_OpenCnt` | `OpenLibrary()` | `CloseLibrary()` | the library and its code |
| `Data.RefCount` | `GetInterface()`, `Obtain()` | `DropInterface()`, `Release()` | the interface object |

The whole life of a library in one program, with the counter that each call moves. The library file is loaded only if no program has it in memory yet:

```mermaid
sequenceDiagram
    participant P as Program
    participant E as exec and ramlib
    participant L as Library base and<br/>manager interface
    participant M as Interface main
    P->>E: OpenLibrary(name, lowest version)
    opt library not in memory
        Note over E: ramlib loads the file from disk
        Note over L,M: init code creates base and interfaces
    end
    E->>L: Open(): lib_OpenCnt + 1
    E-->>P: library base
    P->>E: GetInterface(base, "main", 1, NULL)
    E->>M: Obtain(): RefCount + 1
    E-->>P: interface pointer
    P->>M: method calls, directly, without exec
    P->>E: DropInterface(): RefCount - 1
    P->>E: CloseLibrary()
    E->>L: Close(): lib_OpenCnt - 1
    Note over L,M: count 0: the library stays in memory until it is<br/>expunged (removed when memory is short or on request)
```

*The two halves mirror each other: what was obtained last is given back first. Between `GetInterface()` and `DropInterface()` exec takes no part in the calls.* How a library reacts to `Open`, `Close` and an expunge is in [Writing a Library](../04_executables/writing_a_library.md#what-happens-in-each-function).

If an interface is passed to another task, that task calls `Obtain()` on it and `Release()` when it is finished; the interface survives until the last user releases it. The library base needs its own guarantee: keep it open until every task is done, or let each task open it.

---

## Complete Example: Open by Hand

With `-lauto`, the linker adds constructors that open the libraries and interfaces a program refers to. The example does the same by hand, and then asks for a method that may be missing. `IExec` comes from the C startup code.

```c
#include <stddef.h>
#include <stdio.h>

#include <exec/exec.h>
#include <interfaces/utility.h>
#include <proto/exec.h>

int main(void)
{
    struct Library *base;
    struct UtilityIFace *iface;
    int rc = 20;

    /* 1. The library: this version or newer. */
    base = IExec->OpenLibrary("utility.library", 53);
    if (base == NULL) {
        printf("utility.library 53 is required\n");
        return rc;
    }

    /* 2. The interface: exactly this version. */
    iface = (struct UtilityIFace *)IExec->GetInterface(base, "main", 1, NULL);
    if (iface != NULL) {
        uint32 needed = offsetof(struct UtilityIFace, SortList) + sizeof(APTR);

        printf("%s %u.%u, interface \"%s\" v%lu\n",
               base->lib_Node.ln_Name, base->lib_Version, base->lib_Revision,
               iface->Data.Link.ln_Name, (unsigned long)iface->Data.Version);
        printf("table: %lu bytes, references: %lu\n",
               (unsigned long)iface->Data.PositiveSize,
               (unsigned long)iface->Data.RefCount);

        /* 3. The method: present only if the table is long enough. */
        printf("SortList(): %s\n",
               iface->Data.PositiveSize >= needed ? "present" : "missing");

        printf("Stricmp: %ld\n", (long)iface->Stricmp("Amiga", "AMIGA"));

        /* 4. Release in reverse order. */
        IExec->DropInterface((struct Interface *)iface);
        rc = 0;
    } else {
        printf("no main interface, version 1\n");
    }

    IExec->CloseLibrary(base);
    return rc;
}
```

Its output on the emulated X5000, where the method is indeed missing:[^example]

```text
utility.library 54.1, interface "main" v1
table: 364 bytes, references: 141
SortList(): missing
Stricmp: 0
```

Both cleanup functions, `DropInterface()` and `CloseLibrary()`, ignore NULL, so a single exit path that releases everything is safe.

The example includes `interfaces/utility.h` and uses local variables with names of its own, against the rule to include the `proto/` header ([SDK Layout](../12_toolchain/sdk_layout.md#headers)). It does so to show the two objects without any help: `proto/utility.h` would declare a global `IUtility`, and that variable already belongs to the startup code, as the next section explains.

---

## The Usual Form: Global Pointers

A real program does not pass interface pointers around. It keeps one global variable per library base and one per interface, and every source file reaches them through the `proto/` header. `proto/intuition.h` contains, in short:

```c fragment
/* What proto/intuition.h declares: declarations, not definitions */
extern struct Library        *IntuitionBase;
extern struct IntuitionIFace *IIntuition;
```

The names are fixed by the header: `<Name>Base` and `I<Name>`, as the header of each library spells them. The header only **declares** the variables. Somebody must **define** them, once in the whole program, and fill them before the first call:[^globals]

| Who defines and opens | When |
|---|---|
| The C startup code | always, for a few libraries; see the table below |
| `libauto.a`, linked with `-lauto` | for every other library whose global interface pointer the program refers to. It opens them before `main()`, asks for version 0, and aborts the program if one is missing |
| You | without `-lauto`, or for a library that may be missing: one definition at file scope and an open and a close function |

What the startup code of each C library already defines, so that your own definition is either unnecessary or an error:

| C library | Defined by the startup code | If the program defines the name again |
|---|---|---|
| newlib (the default) | `SysBase`, `IExec`, `DOSBase`, `IDOS`; also `UtilityBase` and `IUtility` | linker error "multiple definition" for the first four. A definition of `UtilityBase` or `IUtility` without an initializer is merged with the one of the startup code: it is the same variable, already filled |
| clib4 | `SysBase`, `IExec`, `DOSBase`, `IDOS`, `UtilityBase`, `IUtility`, `ElfBase`, `IElf` | linker error "multiple definition" |
| clib2 | `IExec` and `IDOS`; not `IUtility` | linker error for `IExec` and `IDOS` |

So `IExec` and `IDOS` are there in every program with startup code, and you never open exec.library or dos.library yourself. With newlib and clib4, `IUtility` is there too: do not assign to it and do not drop it, the C library uses it.

The form for everything else. The file that defines the pointers also opens and closes them; all other source files include `proto/intuition.h` and call `IIntuition->...`:

```c
#include <proto/exec.h>
#include <proto/dos.h>
#include <proto/intuition.h>
#include <proto/graphics.h>

/* The definitions: exactly once in the program, with the names of the proto headers */
struct Library        *IntuitionBase;
struct IntuitionIFace *IIntuition;
struct Library        *GfxBase;
struct GraphicsIFace  *IGraphics;

static void close_libs(void)
{
    /* Reverse order; both calls accept NULL */
    IExec->DropInterface((struct Interface *)IGraphics);
    IExec->CloseLibrary(GfxBase);
    IExec->DropInterface((struct Interface *)IIntuition);
    IExec->CloseLibrary(IntuitionBase);

    IGraphics = NULL;      GfxBase = NULL;
    IIntuition = NULL;     IntuitionBase = NULL;
}

static BOOL open_libs(void)
{
    IntuitionBase = IExec->OpenLibrary("intuition.library", 53);
    if (IntuitionBase != NULL)
        IIntuition = (struct IntuitionIFace *)
            IExec->GetInterface(IntuitionBase, "main", 1, NULL);

    GfxBase = IExec->OpenLibrary("graphics.library", 53);
    if (GfxBase != NULL)
        IGraphics = (struct GraphicsIFace *)
            IExec->GetInterface(GfxBase, "main", 1, NULL);

    if (IIntuition != NULL && IGraphics != NULL)
        return TRUE;

    IDOS->Printf("intuition.library and graphics.library 53 are required\n");
    close_libs();
    return FALSE;
}

int main(void)
{
    if (!open_libs())
        return RETURN_FAIL;

    /* From here on, every source file that includes the proto headers can call */
    IIntuition->DisplayBeep(NULL);
    IGraphics->WaitTOF();

    close_libs();
    return RETURN_OK;
}
```

Compiles and links with newlib and without `-lauto`; not run. The global pointers start as `NULL`, so one test of the two interface pointers at the end covers all four steps.

Two more switches of the `proto/` headers matter when you define pointers yourself. A file compiled with `__NOLIBBASE__` or `__NOGLOBALIFACE__` defined gets no `extern` declaration of the base or of the interface; libraries and plug-ins use that to keep their pointers in a structure of their own and not in globals. And do not combine a definition of your own with `-lauto` for the same library: the pointer would have two definitions, or be opened by one side and closed by the other.

### Where the First Pointer Comes From

`IExec` cannot be opened, because `OpenLibrary()` is a method of `IExec`. The C startup code receives ExecBase and takes the interface from it: `ExecBase->MainInterface`. A program built without startup code must do the same; [ELF Executables](../04_executables/elf_executables.md) describes the entry point.

---

## How GetInterface() Decides

Two pieces of code decide, and only the first belongs to exec:[^decide]

1. If the library is not a native library (`lib_ABIVersion` is not 1), exec looks for a *foreign interface*: one that was added for this library by another module. Steps 2 to 5 do not apply.
2. If the manager interface supplies its own `GetInterface` method, that method decides alone. The library manager interface has a slot for this.
3. Otherwise exec searches the interface list by name.
4. The version must be **equal** to the requested version. If `GIT_FLAGS` is not zero, at least **one** of the requested flags must be set in the interface.
5. On success, exec calls `Obtain()`, which increments `RefCount`. If the interface has `IFLF_PRIVATE`, it calls `Clone()` instead, so that every caller gets a private instance.

The second piece is `ramlib`, the Kickstart module that loads libraries from disk. It has replaced the `GetInterface` vector of exec. Its version calls the original, and if the result is NULL, it tries to load a file from `LIBS:` whose initialization can add the interface, then calls the original once more. This applies to native and to 68k libraries.

```mermaid
flowchart TB
    subgraph RAMLIB["ramlib.kmod"]
        R1["IExec->GetInterface() arrives here;<br/>call the original"]
        R2{"result NULL,<br/>first pass?"}
        R3["load LIBS:name.l.interface;<br/>its init code can add the interface"]
    end
    subgraph EXEC["exec: the original"]
        E1{"native library?"}
        EF["search for a foreign interface"]
        E2{"manager has its own<br/>GetInterface method?"}
        EM["that method decides alone"]
        E3{"name, version and<br/>flags match?"}
        E4{"IFLF_PRIVATE?"}
        CL["Clone()"]
        OB["Obtain()"]
    end
    R1 --> E1
    E1 -->|"no"| EF
    E1 -->|"yes"| E2
    E2 -->|"yes"| EM
    E2 -->|"no"| E3
    E3 -->|"yes"| E4
    E4 -->|"yes"| CL
    E4 -->|"no"| OB
    E3 -->|"no: NULL"| R2
    EF -->|"not found: NULL"| R2
    R2 -->|"yes"| R3
    R3 -->|"second pass"| R1
    R2 -->|"no"| NULL["the program gets NULL"]
```

*The boxes without a way out return an interface to the program, with one exception: a NULL from a manager's own method also goes to ramlib.*

Here is how that works out for utility.library:[^calls]

| Call | Result |
|---|---|
| `"main"`, version 1 | interface; `RefCount` 134 → 135 |
| `"MAIN"`, version 1 | the same interface; `RefCount` 136 |
| `"main"`, version 0 | NULL |
| `"main"`, version 2 | NULL |
| `"nosuch"`, version 1 | NULL |
| `"main"`, version 1, `GIT_FLAGS` = `IFLF_PROTECTED` | NULL |

**Interface versions are not library versions.** `OpenLibrary()` accepts "this version or newer"; `GetInterface()` accepts an exact match. An interface with version 2 is a different, possibly incompatible, table. application.library 53.12 exports `application` and `prefsobjects` in both version 1 and version 2, so old and new programs each get the layout they were compiled for.

New methods, on the other hand, are appended without a new interface version. The `main` interface of exec has been version 1 all along, with 250 methods in 53.89, 262 in 54.30 and 268 in 54.57 and in the header of SDK 54.25, each number including the four standard methods.[^count] The interface version therefore says nothing about the presence of a method.

In two places the code is more generous than the autodoc, and you should not rely on it. The name lookup ignores case, although the documentation calls names case sensitive: write the documented case, because a later kernel may follow the documentation. And a request for the flags 0x0009 returned an interface that has only 0x0008, where the autodoc can be read as "all of them": request one flag at a time and check `Data.Flags` yourself.[^lenient]

### Foreign Interfaces: Native Calls into 68k Libraries

rexxsyslib.library 53.4 is still a 68k library: `lib_ABIVersion` is 0. `GetInterface(base, "main", 1, NULL)` nevertheless returns an interface, whose node name is `rexxsyslib.library.main`. The code comes from a separate file, `LIBS:rexxsyslib.l.main`. The naming scheme replaces the extension by its first letter: `<name>.l.<interface>`. The system disk has more of them, among others `bsdsocket.l.main`, `cybergraphics.l.main` and `resource.l.main`.[^foreign]

Which checks exec performs on such a file before it uses it, we did not trace.

The fallback is also tried for native libraries. After each failed request in the table above, the debug kernel logged `[_impl_OpenLibrary] Library "utility.l.main" not found` or `"utility.l.nosuch" not found`. A misspelled interface name therefore costs a search on disk, and `GetInterface()` can wait. The caller may be a plain task: ramlib runs the search itself for a process, and passes it as a message to its own process for a task.

The other direction, 68k programs that call native libraries, uses the old jump table below the base. `CLT_Vector68K` supplies it and `CLT_Legacy` names the interface it calls; how to build such a table is in [A 68k Jump Table for a Native Library](../04_executables/library_68k_jump_table.md). Not every library bothers. utility.library has a negative size of 428 bytes, room for 71 old-style vectors of 6 bytes, while application.library has 24 bytes, only the four standard ones. A 68k program can open the second one but cannot call any of its functions.[^legacy]

### Private Instances: IFLF_PRIVATE and Clone

With `IFLF_PRIVATE` in its flags, an interface is copied for each caller, so a library can keep data per caller. A `Clone` method must set `IFLF_CLONED`. If it sets `IFLF_CLONE_EXPUNGE` as well, `DropInterface()` calls `Expunge` at count zero (V53.31); otherwise nobody frees the clone.[^clone]

---

## SetMethod(): Replacing a Function

`SetMethod()` replaces one pointer in an interface, so that every later call through this interface reaches your function. The autodoc is blunt: "THIS FUNCTION IS DANGEROUS. Don't use it." Its purpose is debugging. The operating system uses it in normal operation all the same. Compare the vectors of `IExec` with the address range of the kernel, and you see who has been there:[^patched]

| Patched by | Methods of `IExec` |
|---|---|
| `ramlib.kmod` | `OpenLibrary`, `CloseLibrary`, `RemLibrary`, `CloseDevice`, `RemDevice`, `GetInterface`, `DropInterface` |
| `C:SetPatch` | `AvailMem`, `FreeMem`, `FreeVec`, `OpenDevice` |
| `locale.library` | `RawDoFmt` |
| `keyboard.device.kmod` | `ColdReboot`, `IceColdReboot` |

`ramlib` also replaces `OpenDevice`, eight methods in all, but `C:SetPatch` runs later, in the Startup-Sequence, and replaces it again. In `IUtility`, `locale.library` replaces `Stricmp`, `Strnicmp`, `ToLower` and `ToUpper`; see [utility.library](../11_libraries/utility_library.md). A disassembly of the kernel alone therefore does not show what these methods do in a running system.

The replacement itself is short.[^setmethod]

1. If `IFLF_PROTECTED` is set, return NULL.
2. `Forbid()`.
3. Exchange the pointer, set `IFLF_CHANGED`, recompute the checksum with `SumInterface()`, clear `IFLF_UNMODIFIED`.
4. `Permit()` and return the old pointer.

The flags leave a trace: `IExec` and `IUtility` both have `Flags` 0x0008, that is `IFLF_CHANGED` without `IFLF_UNMODIFIED`, while an untouched interface shows 0x0010.

The call takes the interface, the offset of the method and the new function, and returns the old pointer. The prototype, a replacement function that calls the old one and removes itself, the question whether 68k callers pass through it, and what OS 4 offers in place of a 3.x `SetFunction()` patch are in [Patching System Functions](patching_system_functions.md).

Why does the autodoc warn? A patch is global: all programs share the interface, so every caller runs your code, on its own stack. It is also hard to undo. Another program may have patched the method after you and kept your pointer, or a task may be inside your function when you unload it. And a patch can be incomplete, because the tag list version and the varargs version of a function are two different slots: patching one should leave the other as it was.

---

## Best Practices

1. Ask for the lowest library version whose functions you use, not for the version of your SDK.
2. Ask for interface version 1 unless the documentation names another one.
3. Test the library version before each method that is newer than that.
4. Check both results, and release in reverse order on one exit path.
5. Pass the interface pointer to other functions, not only the base.
6. Let every task that uses an interface hold a reference of its own.
7. Write the documented case of an interface name.
8. Get interfaces at the start of the program, not in a loop or under `Forbid()`: a failed request searches the disk.
9. Leave `SetMethod()` to debugging tools; first look for a [documented way](patching_system_functions.md#what-replaces-a-setfunction-patch) to learn what you want to know.

---

## Pitfalls

### 1. "I Need Interface Version 53": Two Kinds of Version

```c fragment
/* Wrong: 53 is a library version. There is no interface version 53. */
iface = IExec->GetInterface(base, "main", 53, NULL);
```

`GetInterface()` compares for equality and returns NULL. The library version belongs into `OpenLibrary()`:

```c fragment
/* Right. */
base  = IExec->OpenLibrary("utility.library", 53);
iface = IExec->GetInterface(base, "main", 1, NULL);
```

### 2. "It Compiles, so It Exists": Methods Behind the End of the Table

```c fragment
/* Wrong on exec 53.89: the slot is past the end of the table. */
IExec->GetSystemInfoTags(TAG_DONE);
```

`GetSystemInfoTags()` has the offset 1104. The table of `IExec` ends at 1132 bytes in the header and in 54.57, at 1108 in 54.30 and at 1060 in 53.89 ([ExecBase and Structures](execbase_and_structures.md#interfacedata)). On 53.89 the program calls whatever word follows the table:

<img src="assets/fixed_offset_shorter_table.svg" width="900" alt="Four bars for the exec interface table. Offset 1104 lies inside the table of the header, of exec 54.57 and of 54.30, but behind the end of the table of 53.89">

*The same offset, four tables: only in the last bar does it point past the end.*[^sizes]

Correct:

```c fragment
/* Excerpt: V54.27 is the version given by the autodoc. */
if (LIB_IS_AT_LEAST((struct Library *)SysBase, 54, 27))
    IExec->GetSystemInfoTags(TAG_DONE);
```

A slot inside `PositiveSize` is no proof either. In dos.library 53.158 the slot of `SubLock()` exists, but it points to the same stub as the reserved slots, and so do 13 other methods that arrived in V54. dos 54.112 (FE Update 2) implements six of the 14. Four others lead to a stub that returns 0 without an alert, and the last four, `SubLock()` among them, lie behind the end of its table, which is [shorter than the older one](../16_updates/kernel_dos_history.md#why-the-interface-became-shorter). In dos 54.136 (FE Update 3) all 14 have a function of their own. The test of `SortList` in the example above is safe only because that slot is missing altogether; the autodoc dates it V54.2, and a version check is the better test.[^stubs]

The [Interface Catalog](../15_references/interface_catalog.md) lists all affected methods.

### 3. "Close the Library First": Wrong Order of Release

```c fragment
/* Wrong order. */
IExec->CloseLibrary(base);
IExec->DropInterface((struct Interface *)iface);
```

After `CloseLibrary()` the library may be expunged, and the interface object goes with it. `DropInterface()` then works on freed memory. Drop first, close second:

```c fragment
/* Right. */
IExec->DropInterface((struct Interface *)iface);
IExec->CloseLibrary(base);
```

### 4. "The Base Is All I Need to Pass": Code from 3.x

```c fragment
/* Wrong: the callee cannot call anything through a base. */
static int32 compare(struct Library *UtilityBase, CONST_STRPTR a, CONST_STRPTR b);
/* Right. */
static int32 compare(struct UtilityIFace *IUtility, CONST_STRPTR a, CONST_STRPTR b);
```

Code ported from 3.x often stores only `FooBase` and expects callees to work with it. Pass or store the interface pointer. The base is needed for version checks and for `CloseLibrary()`.

### 5. "Devices Have No Interface": Functions of timer.device

A device such as timer.device has an interface too, but its base comes from `io_Device` after `OpenDevice()`. Get the interface from that base, and drop it before `CloseDevice()`:

```c fragment
/* Excerpt: OpenDevice() with the request `tr` has succeeded. */
struct Library *TimerBase = (struct Library *)tr->Request.io_Device;
struct TimerIFace *ITimer =
    (struct TimerIFace *)IExec->GetInterface(TimerBase, "main", 1, NULL);
```

---

## Compared with Other Systems

| System | Shared code | How a function is found | When a function is missing |
|---|---|---|---|
| **AmigaOS 4** | library with interfaces | fixed offset in a table, table asked for by name | the program jumps past the table, unless it tests the version |
| AmigaOS 3.x | library | fixed negative offset from the base in `A6` | the program jumps past the table, unless it tests the version |
| MorphOS, AROS | library | fixed offset from the base | as in 3.x |
| Linux | shared object, `.so` | by symbol name, at load time or at the first call | the program does not start, or ends with an error |
| Windows | DLL | by name or number, at load time | the program does not start |
| Windows COM | object with interfaces | fixed offset in a table, table asked for by a 128-bit identifier | `QueryInterface()` fails |

The comparison with COM goes furthest: a table of pointers, a reference count, and `Obtain`/`Release` in the place of `AddRef`/`Release`. But there is no interface inheritance, no 128-bit identifier and no `QueryInterface` from one interface to the next. The library base is the place to ask.[^others]

Habits from two other systems lead to errors here.

From **AmigaOS 3.x** programmers bring `-552(a6)`-style offsets, `SetFunction()` patches and `MakeLibrary()`. None of them applies to native interfaces, and `CreateLibrary()` is the only supported way to build a library in V50 and higher.[^create]

From **Linux** comes the expectation that the loader checks symbols. Here there is no symbol lookup: linking against a newer header does not produce an "undefined symbol" at load time but a wild jump at call time. OS 4 also has `.so` files with symbol lookup, which are a different mechanism: see [Shared Objects](../04_executables/shared_objects.md).

---

## FAQ

**`GetInterface()` returns NULL, but the library is open. Why?** Usually the wrong version, 53 instead of 1, or a misspelled name. See [How GetInterface() Decides](#how-getinterface-decides).

**How do I learn which functions my system has?** From the library version, and from the [Interface Catalog](../15_references/interface_catalog.md) for the systems examined there.

---

## References

- SDK 54.25: `exec/interfaces.h`, `exec/libraries.h`, `exec/execbase.h`, `interfaces/exec.h`, `interfaces/utility.h`
- SDK 54.25 autodocs: `exec.doc` (`GetInterface`, `DropInterface`, `MakeInterface`, `SetMethod`, `SumInterface`, `CreateLibrary`)
- x5000-emu, `docs/os4-internals.md` §4 (interface offsets)

## See Also

- [ExecSG Overview](execsg_overview.md)
- [Interface Catalog](../15_references/interface_catalog.md)
- [Patching System Functions](patching_system_functions.md)
- [Lists and Nodes](lists_and_nodes.md)
- [Writing a Library](../04_executables/writing_a_library.md)
- [Shared Objects](../04_executables/shared_objects.md)
- [ELF Executables](../04_executables/elf_executables.md)

[^objects]: The structures are defined in `exec/libraries.h` and `exec/interfaces.h`, the two sizes in `exec.doc/MakeInterface`. The header does not say where `ExtendedLibrary` lies; we checked the place on the emulated X5000, where the back pointer `Parent` found there equals the base.
[^call]: Output of `ppc-amigaos-gcc` 11. `APICALL` is defined in `amiga_compiler.h`, `LibBase` in `exec/interfaces.h`.
[^picture]: Right side: `struct InterfaceData` in `exec/interfaces.h` and the compiler output above. Left side: the 3.x layout as we conclude it from the interface descriptions in the SDK.
[^decide]: `_impl_GetInterface` in the disassembly of `kernel.debug` 53.89, checked against live calls; `ramlib.kmod` 53.19, whose code the `GetInterface` vector points to on a running system. The slot of the manager interface: `exec/interfaces.h`.
[^calls]: utility.library 54.1 on exec 53.89, emulated X5000. The results are the same with exec 54.30 and 54.57.
[^count]: Interface sizes read on the three running systems, and `interfaces/exec.h`.
[^lenient]: `exec.doc/GetInterface` against live calls: the case on exec 53.89, 54.30 and 54.57, where 53.89 uses the case-insensitive list search according to its disassembly; the flags on 53.89.
[^foreign]: Base, interface and file list read on the emulated X5000 with exec 53.89, the log lines from its debug kernel. How ramlib treats processes and tasks: disassembly of `ramlib.kmod` 53.19.
[^legacy]: `exec.doc/CreateLibrary`; the negative sizes were read from the two library bases on a running system.
[^counts]: `exec.doc/DropInterface` and `exec.doc/GetInterface`.
[^example]: exec 53.89, utility.library 54.1. That the cleanup functions accept NULL stands in `exec.doc`; `MainInterface` in `exec/execbase.h`.
[^patched]: Emulated X5000, exec 53.89. The owners were identified by comparing the code at each address with the files on the system disk; the eighth method of ramlib was read in the disassembly of `ramlib.kmod` 53.19. The quotation: `exec.doc/SetMethod`.
[^setmethod]: Disassembly of `kernel.debug` 53.89; the flags read on the running system. That the varargs slot keeps its old function is our conclusion from the two offsets.
[^clone]: `exec/interfaces.h` and `exec.doc/DropInterface`.
[^sizes]: The offset and the size 1132 were computed from `interfaces/exec.h`, the others are `PositiveSize` read on the emulated X5000 with the three versions.
[^stubs]: Vectors of dos.library compared on the running systems; `utility.doc/SortList`.
[^create]: Stated in `exec.doc/CreateLibrary`.
[^others]: AmigaOS 3.x: ROM Kernel Reference Manual on [library calls](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node0290.html) and [the jump table](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node0012.html). MorphOS: [`exec/libraries.h`](https://morphos-team.net/sdk/includes/exec/libraries.html). AROS: [`libcall.h`](https://github.com/aros-development-team/AROS/blob/master/compiler/arossupport/include/libcall.h). That a missing function is a wild jump on these three is our conclusion from the table. Linux: [ld.so(8)](https://man7.org/linux/man-pages/man8/ld.so.8.html) and [dlopen(3)](https://man7.org/linux/man-pages/man3/dlopen.3.html). Windows: [load-time linking](https://learn.microsoft.com/en-us/windows/win32/dlls/load-time-dynamic-linking), [export by ordinal](https://learn.microsoft.com/en-us/cpp/build/determining-which-exporting-method-to-use) and the error ["Entry Point Not Found"](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-erref/596a1078-e883-4972-9bbc-49e60bebca55). COM: [interfaces](https://learn.microsoft.com/en-us/windows/win32/com/interfaces-and-interface-implementations), [QueryInterface](https://learn.microsoft.com/en-us/windows/win32/api/unknwn/nf-unknwn-iunknown-queryinterface%28refiid_void%29), [GUID](https://learn.microsoft.com/en-us/windows/win32/api/guiddef/ns-guiddef-guid) and [reference counts](https://learn.microsoft.com/en-us/windows/win32/com/rules-for-managing-reference-counts).
[^globals]: The declarations and the two switches: `proto/intuition.h` and the other `proto/` headers of SDK 54.25. The tables: symbols of `crtbegin.o` of newlib and clib4 in the compiler image (GCC 11.5.0), and test programs that were linked, not run, with each of the three C libraries: with and without a definition of `IExec`, `IDOS`, `IUtility` and `IIntuition`. What `-lauto` does on failure: [Cross Compiling](../12_toolchain/cross_compiling.md).
