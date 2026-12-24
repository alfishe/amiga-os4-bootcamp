[← Home](../README.md) · [Exec](README.md)

# Libraries and Interfaces — GetInterface, Versions, SetMethod

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE (exec 53.x); differences in 54.x are marked

## Overview

On AmigaOS 4, `OpenLibrary()` alone is useless. It returns a library base, and there is nothing a native program can call through it. The functions are in a second object, an *interface*, which has to be requested by name and version:

```c fragment
/* Excerpt: the pattern without error checks. */
struct Library *UtilityBase = IExec->OpenLibrary("utility.library", 53);
struct UtilityIFace *IUtility =
    (struct UtilityIFace *)IExec->GetInterface(UtilityBase, "main", 1, NULL);
```

An interface is a C structure of function pointers with a header in front. A call is an ordinary indirect C call, and the interface pointer travels as the first argument. That solves three problems of the 3.x jump table: it needed a base pointer in the 68k register `A6`, it could describe only one set of functions per library, and its entries were 68k `JMP` instructions.

The design has a cost that surprises people. **The compiler fixes the offset of every method, and nobody checks it at run time.** A program built with a new SDK, running on an older system, reads a function pointer from beyond the end of the table and jumps there. The library version is the only protection, and testing it is the program's job.

---

## The Three Objects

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

The size in the diagram is that of utility.library 54.1 `[Live]`.

### Library Base

`struct Library` looks as it did in 3.x, with one change. The padding byte is now `lib_ABIVersion`:

```c sdk=exec/libraries.h
enum enABIVersion
{
    LIBABI_68K    = 0, /* A 68k library (pre OS4) */
    LIBABI_MIFACE = 1  /* V50 multi interface library */
};      
```

The structure is 34 bytes long, not a multiple of four: the header packs it to two bytes on purpose, for compatibility `[SDK]` `exec/libraries.h`.

### ExtendedLibrary

Native libraries carry a second structure behind the positive part, at `base + lib_PosSize`. The header defines the structure `[SDK]` `exec/libraries.h` but not its place; the place was checked in a running system, where the back pointer `Parent` found there equals the base `[Live]`. It holds the list of interfaces, a pointer to the manager interface (`ILibrary` for libraries, `IDevice` for devices) and `MainIFace`, which the header comments as "For 68k cross-calls". Programs do not need it. Debuggers do, and it explains why a library object must not be allocated by hand.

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

Four standard methods follow at offsets 60 to 72: `Obtain`, `Release`, `Expunge`, `Clone`. The library's own methods start at offset 76. Two sizes describe the object, like the two sizes of an old library base: function pointers in the positive direction, optional instance data in the negative direction `[AutoDoc]` `exec.doc/MakeInterface`.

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

`IExec->AllocSysObjectTags(...)` compiles to four instructions `[RE]` (compiler output, `ppc-amigaos-gcc` 11):

```asm
lwz   r3,24(r30)     # r3 = IExec: the hidden first argument, Self
lwz   r9,704(r3)     # load the method pointer; 704 = offset of the method
mtctr r9
bctrl
```

- The offset 704 identifies the function. When you read a disassembly, a table of offsets gives the names.
- The C source does not show `Self`. Methods are declared `APICALL`, which is `__attribute__((libcall))` for GCC `[SDK]` `amiga_compiler.h`. The attribute makes the compiler pass the interface pointer as a hidden first argument, so the source looks like a C++ method call. A function that you install with `SetMethod()` must declare `Self` explicitly.
- The tag version and the varargs version of a function are two different slots.

The base is not involved in the call. The method can find it in `Self->Data.LibBase`, at offset 16 `[SDK]`.

In 3.x the base was everything. `A6` pointed to it, and the jump table lay directly below: 6 bytes per entry, first four standard entries, then the first function of the library at −30 `[Inferred]` ([SDK Layout](../12_toolchain/sdk_layout.md#interface-descriptions)). OS 4 has turned the table around and moved it into the second object:

<img src="assets/jump_table_and_interface.svg" width="980" alt="Left: A6 points to the library base, 68k jump instructions lie at negative offsets below it. Right: r3 points to an interface with function pointers at positive offsets, and its field LibBase points back to the library">

*Left: 3.x offsets as above. Right: `struct InterfaceData` `[SDK]` and the compiler output quoted above `[RE]`. The numbers 1 to 3 belong to the four instructions.*

---

## How GetInterface() Decides

Two pieces of code decide. The first is exec itself, `_impl_GetInterface` `[RE]` exec 53.89, `kernel.debug`, checked against live calls `[Live]`:

1. If the library is not a native library (`lib_ABIVersion` is not 1), look for a *foreign interface*: one that was added for this library by another module. Steps 2 to 5 do not apply.
2. If the manager interface supplies its own `GetInterface` method, that method decides alone. The library manager interface has a slot for this `[SDK]` `exec/interfaces.h`.
3. Otherwise search the interface list by name.
4. The version must be **equal** to the requested version. If `GIT_FLAGS` is not zero, at least **one** of the requested flags must be set in the interface. A request for 0x0009 returned an interface that has only 0x0008 `[Live]`. The autodoc can be read as "all of them" `[AutoDoc]` `exec.doc/GetInterface`; request one flag at a time and check `Data.Flags` yourself.
5. On success, call `Obtain()`, which increments `RefCount`. If the interface has `IFLF_PRIVATE`, call `Clone()` instead, so that every caller gets a private instance.

The second piece is `ramlib` 53.19, the Kickstart module that loads libraries from disk. It has replaced the `GetInterface` vector of exec `[Live]` (the vector points into `ramlib.kmod`). Its version calls the original. If the result is NULL, it tries to load a file from `LIBS:` whose initialization can add the interface, and then calls the original once more `[RE]` `ramlib.kmod` 53.19. This applies to native and to 68k libraries.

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

*The other boxes without a way out return an interface to the program. A NULL from a manager's own method also goes to ramlib. `[RE]` exec 53.89 and ramlib 53.19.*

Measured with utility.library 54.1 `[Live]` exec 53.89; the results are the same with 54.30 and 54.57:

| Call | Result |
|---|---|
| `"main"`, version 1 | interface; `RefCount` 134 → 135 |
| `"MAIN"`, version 1 | the same interface; `RefCount` 136 |
| `"main"`, version 0 | NULL |
| `"main"`, version 2 | NULL |
| `"nosuch"`, version 1 | NULL |
| `"main"`, version 1, `GIT_FLAGS` = `IFLF_PROTECTED` | NULL |

Three observations:

- **Interface versions are not library versions.** `OpenLibrary()` accepts "this version or newer"; `GetInterface()` accepts an exact match. An interface with version 2 is a different, possibly incompatible, table. application.library 53.12 exports `application` and `prefsobjects` in both version 1 and version 2 `[Live]`, so old and new programs each get the layout they were compiled for.
- **The name lookup ignores case** in exec 53.89, 54.30 and 54.57 `[Live]`, because it uses the case-insensitive list search `[RE]` 53.89. The autodoc says that names are case sensitive `[AutoDoc]` `exec.doc/GetInterface`. Write the name in the documented case; a later kernel may follow the documentation.
- **New methods are appended without a new interface version.** The `main` interface of exec is version 1 with 250 methods in 53.89, 262 in 54.30, and 268 in 54.57 and in the SDK 54.25 header, each number including the four standard methods `[Live]` `[SDK]` `interfaces/exec.h`. The interface version therefore says nothing about the presence of a method.

### Foreign Interfaces: Native Calls into 68k Libraries

rexxsyslib.library 53.4 is still a 68k library: `lib_ABIVersion` is 0 `[Live]`. `GetInterface(base, "main", 1, NULL)` nevertheless returns an interface, whose node name is `rexxsyslib.library.main` `[Live]`. The code comes from a separate file, `LIBS:rexxsyslib.l.main`. The naming scheme replaces the extension by its first letter: `<name>.l.<interface>` `[Live]` (file list of the system disk: `bsdsocket.l.main`, `cybergraphics.l.main`, `resource.l.main` and others).

The fallback is also tried for native libraries. After each failed request in the table above, the debug kernel logged `[_impl_OpenLibrary] Library "utility.l.main" not found` or `"utility.l.nosuch" not found` `[Live]`. A misspelled interface name therefore costs a search on disk, and `GetInterface()` can wait. The caller may be a plain task: ramlib runs the search itself for a process, and passes it as a message to its own process for a task `[RE]` `ramlib.kmod` 53.19.

The other direction, 68k programs that call native libraries, uses the old jump table below the base. `CLT_Vector68K` supplies it and `CLT_Legacy` names the interface it calls `[AutoDoc]` `exec.doc/CreateLibrary`. Of the native libraries probed, utility.library has a negative size of 428 bytes, room for 71 old-style vectors of 6 bytes. application.library has 24 bytes, only the four standard ones `[Live]`. A 68k program can open the second one but cannot call any of its functions.

---

## Reference Counts

There are two counters, and both must be balanced. Give an interface back with the partner of the call that got it: `DropInterface()` after `GetInterface()`, `Release()` after `Obtain()` `[AutoDoc]` `exec.doc/DropInterface`.

| Counter | Up | Down | Protects |
|---|---|---|---|
| `lib_OpenCnt` | `OpenLibrary()` | `CloseLibrary()` | the library and its code |
| `Data.RefCount` | `GetInterface()`, `Obtain()` | `DropInterface()`, `Release()` | the interface object |

If an interface is passed to another task, that task calls `Obtain()` on it and `Release()` when it is finished; the interface survives until the last user releases it `[AutoDoc]` `exec.doc/GetInterface`. The library base needs its own guarantee: keep it open until every task is done, or let each task open it.

---

## Complete Example: Open by Hand

With `-lauto`, the linker adds constructors that open the libraries and interfaces a program refers to. The example does the same by hand, for a method that may be missing. `IExec` comes from the C startup code. The program was run on the emulated X5000 `[Live]`.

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

```text
utility.library 54.1, interface "main" v1
table: 364 bytes, references: 141
SortList(): missing
Stricmp: 0
```

Both cleanup functions accept NULL: `DropInterface()` and `CloseLibrary()` ignore it `[AutoDoc]` `exec.doc`. A single exit path that releases everything is therefore safe.

### Where the First Pointer Comes From

`IExec` cannot be opened, because `OpenLibrary()` is a method of `IExec`. The C startup code receives ExecBase and takes the interface from it: `ExecBase->MainInterface` `[SDK]` `exec/execbase.h`. A program built without startup code must do the same; [ELF Executables](../04_executables/elf_executables.md) describes the entry point.

---

## SetMethod() and the Checksum

`SetMethod()` replaces one pointer in an interface. Steps in exec 53.89 `[RE]` `kernel.debug`:

1. If `IFLF_PROTECTED` is set, return NULL.
2. `Forbid()`.
3. Exchange the pointer, set `IFLF_CHANGED`, recompute the checksum with `SumInterface()`, clear `IFLF_UNMODIFIED`.
4. `Permit()` and return the old pointer.

On the measured system `IExec` and `IUtility` both have `Flags` 0x0008, that is `IFLF_CHANGED` without `IFLF_UNMODIFIED`, while an untouched interface shows 0x0010 `[Live]`. A comparison of the vectors of `IExec` with the address range of the kernel shows who patched it `[Live]`:

| Patched by | Methods of `IExec` |
|---|---|
| `ramlib.kmod` | `OpenLibrary`, `CloseLibrary`, `RemLibrary`, `CloseDevice`, `RemDevice`, `GetInterface`, `DropInterface` |
| `C:SetPatch` | `AvailMem`, `FreeMem`, `FreeVec`, `OpenDevice` |
| `locale.library` | `RawDoFmt` |
| `keyboard.device.kmod` | `ColdReboot`, `IceColdReboot` |

`ramlib` also replaces `OpenDevice`, eight methods in all `[RE]` `ramlib.kmod` 53.19. `C:SetPatch` runs later, in the Startup-Sequence, and replaces it again, so the table shows `OpenDevice` there.

The owners were identified by comparing the code at each address with the files on the system disk. So the operating system uses `SetMethod()` in normal operation, and a disassembly of the kernel alone does not show what these methods do in a running system. In `IUtility`, `locale.library` replaces `Stricmp`, `Strnicmp`, `ToLower` and `ToUpper` `[Live]`, see [utility.library](../11_libraries/utility_library.md).

The autodoc is blunt: "THIS FUNCTION IS DANGEROUS. Don't use it." Its purpose is debugging `[AutoDoc]` `exec.doc/SetMethod`. The reasons:

- The patch is global. The interface is shared by all programs, so every caller runs your code, on its own stack.
- It cannot be removed safely. Another program may have patched the method after you and kept your pointer, or a task may be inside your function when you unload it.
- The varargs slot is separate from the tag list slot. Patching one leaves the other `[Inferred]` from the two offsets.

---

## Choosing

| Need | Use |
|---|---|
| An ordinary program, all libraries mandatory | `-lauto` |
| An optional library, or a clear error message | `OpenLibrary()` and `GetInterface()` by hand |
| A method newer than the oldest supported system | library version from the autodoc. `PositiveSize` only if none is documented: it proves that the slot exists, not that the method works |
| Per-caller state inside a library | an interface with `IFLF_PRIVATE` and a `Clone` method. `Clone` must set `IFLF_CLONED`; with `IFLF_CLONE_EXPUNGE` as well, `DropInterface()` calls `Expunge` at count zero (V53.31), otherwise nobody frees the clone `[SDK]` `exec/interfaces.h` `[AutoDoc]` `exec.doc/DropInterface` |
| Change the layout of an existing interface | a second interface version beside the first |
| Observe calls while debugging | `SetMethod()` |

---

## Pitfalls

### 1. "Version 53, Please"

```c fragment
/* Wrong: 53 is a library version. There is no interface version 53. */
iface = IExec->GetInterface(base, "main", 53, NULL);
```

`GetInterface()` compares for equality and returns NULL. Use the interface version, almost always 1.

### 2. "It Compiles, so It Exists"

```c fragment
/* Wrong on exec 53.89: the slot is past the end of the table. */
IExec->GetSystemInfoTags(TAG_DONE);
```

The slot offset is valid in the header and beyond `PositiveSize` on the running system. `GetSystemInfoTags()` has the offset 1104 `[SDK]` `interfaces/exec.h`. The table of `IExec` ends at 1132 bytes in the header and in 54.57, at 1108 in 54.30 and at 1060 in 53.89 `[SDK]` `[Live]` ([ExecBase and Structures](execbase_and_structures.md#interfacedata)). On 53.89 the program calls whatever word follows the table:

<img src="assets/fixed_offset_shorter_table.svg" width="900" alt="Four bars for the exec interface table. Offset 1104 lies inside the table of the header, of exec 54.57 and of 54.30, but behind the end of the table of 53.89">

*Sizes: `PositiveSize` read on the emulated X5000 `[Live]` and computed from the header `[SDK]`.*

Correct:

```c fragment
/* Excerpt: V54.27 is the version given by the autodoc. */
if (LIB_IS_AT_LEAST((struct Library *)SysBase, 54, 27))
    IExec->GetSystemInfoTags(TAG_DONE);
```

A slot inside `PositiveSize` is no proof either. In dos.library 53.158 the slot of `SubLock()` exists, but it points to the same stub as the reserved slots, and so do 13 other methods that arrived in V54 `[Live]`. dos 54.112 (FE Update 2) implements six of the 14, and its stub returns 0 without an alert. In dos 54.136 (FE Update 3) all 14 have a function of their own. The test of `SortList` in the example above is safe only because that slot is missing altogether; the autodoc dates it V54.2 `[AutoDoc]` `utility.doc/SortList`, and a version check is the better test.

The [Interface Catalog](../15_references/interface_catalog.md) lists all affected methods.

### 3. "Close the Library First"

```c fragment
/* Wrong order. */
IExec->CloseLibrary(base);
IExec->DropInterface((struct Interface *)iface);
```

After `CloseLibrary()` the library may be expunged, and the interface object goes with it. `DropInterface()` then works on freed memory. Drop first, close second.

### 4. "The Base Is All I Need to Pass"

Code ported from 3.x often stores only `FooBase` and expects callees to work with it. Pass or store the interface pointer. The base is needed for version checks and for `CloseLibrary()`.

### 5. "Devices Have No Interface"

A device such as timer.device has an interface too, but its base comes from `io_Device` after `OpenDevice()`. Get the interface from that base, and drop it before `CloseDevice()`.

---

## What Programmers From Other Systems Get Wrong

- **AmigaOS 3.x**: `-552(a6)`-style offsets, `SetFunction()` patches and `MakeLibrary()` do not apply to native interfaces. `CreateLibrary()` is the only supported way to build a library in V50 and higher `[AutoDoc]` `exec.doc/CreateLibrary`.
- **Linux**: there is no symbol lookup. Linking against a newer header does not produce an "undefined symbol" at load time; it produces a wild jump at call time. OS 4 also has `.so` files with symbol lookup, which are a different mechanism: see [Shared Objects](../04_executables/shared_objects.md).
- **Windows COM**: the resemblance is real (table of pointers, reference count, `Obtain`/`Release`), but there is no interface inheritance, no 128-bit identifier and no `QueryInterface` from one interface to the next. The library base is the place to ask.

---

## Unknown or Not Tested

- The checks that exec performs on a foreign interface file before using it were not traced.

---

## References

- SDK 54.25: `exec/interfaces.h`, `exec/libraries.h`, `exec/execbase.h`, `interfaces/exec.h`, `interfaces/utility.h`
- SDK 54.25 autodocs: `exec.doc` (`GetInterface`, `DropInterface`, `MakeInterface`, `SetMethod`, `SumInterface`, `CreateLibrary`)
- x5000-emu, `docs/os4-internals.md` §4 (interface offsets)

## See Also

- [ExecSG Overview](execsg_overview.md)
- [Interface Catalog](../15_references/interface_catalog.md)
- [Shared Objects](../04_executables/shared_objects.md)
- [ELF Executables](../04_executables/elf_executables.md)
