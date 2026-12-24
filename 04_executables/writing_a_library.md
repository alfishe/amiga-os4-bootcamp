[← Home](../README.md) · [Executables, Linking and 68k Code](README.md)

# Writing a Library — Interfaces, Init Tags, Building, Expunge

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 FE (exec 53.89 and 54.30); built with GCC 11.5.0

## Overview

A library is a file with functions that several programs use at the same time. It is loaded once, on the first `OpenLibrary()`, and stays in memory at least as long as somebody has it open. You write one when more than one program shall share code or data, or when a part of your program shall be replaceable without a new build.

This guide builds a complete library, `kbdemo.library`, in one C file. It has two interfaces, a private lock, a method with variable arguments, and a clean end, and you can load it, use it, and remove it from memory again.[^tested]

AmigaOS 4 needs neither assembler for this nor the jump table of negative offsets that 3.x wanted. A library is an ordinary [ELF executable](elf_executables.md) with a `struct Resident` in it, a small record that tells the system what the file contains. The record points to a tag list. exec passes the list to `CreateLibrary()`, which allocates the base, builds the interfaces, and calls your init function.

One change of thinking is needed. In 3.x the four standard vectors of every library (Open, Close, Expunge and a reserved one) shared one jump table with the real functions, which began at the fifth slot. Here the management functions live in an interface of their own, named `__library`. Programs call the functions of the interface `main` and never see the other one. [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md) explains the model from the side of the user.

### Prerequisites

- A cross compiler or the native SDK with `gcc`, see [Cross Compiling](../12_toolchain/cross_compiling.md)
- Knowledge of `OpenLibrary()` and `GetInterface()`
- The section on interface calls in [PowerPC ABI](ppc_abi.md#interface-calls)

### Do You Need a Library?

| Situation | Better choice |
|---|---|
| Several programs share functions, or data and a lock | a library |
| Plug-ins that other developers write | a library, because its interface has a version |
| Functions that one program uses | a static link library, `.a`: nothing to install |
| A ported program with its own `.so` files | [shared objects](shared_objects.md) |
| A service that works while no program calls it | a process with a [message port](../03_exec/messages_and_signals.md) |
| Access to hardware with requests that wait | a device, see [Exec Device Skeleton](../14_driver_development/exec_device_skeleton.md) |

## The Parts of a Library

```mermaid
flowchart TB
    RES["struct Resident, RTF_NATIVE and RTF_AUTOINIT"] -->|"rt_Init"| CLT["CreateLibrary() tags"]
    CLT -->|"CLT_DataSize"| SIZE["size of the base"]
    CLT -->|"CLT_InitFunc"| INIT["lib_Init()"]
    CLT -->|"CLT_Interfaces"| LIST["array of tag lists, NULL at the end"]
    LIST --> MAN["__library: MIT_Name, MIT_Version, MIT_VectorTable"]
    LIST --> MAIN["main: MIT_Name, MIT_Version, MIT_VectorTable"]
    MAN --> MV["Open, Close, Expunge"]
    MAIN --> FV["Scale, Sum, Calls"]
```

Both vector tables are arrays of function pointers that end with `(APTR)-1`. The first four entries are the same in every interface:

| Entry | Method | In this library |
|---|---|---|
| 0 | `Obtain` | counts one more user |
| 1 | `Release` | counts one user less |
| 2 | `Expunge` | `NULL`: exec frees the interface itself |
| 3 | `Clone` | `NULL`: no private copies |
| 4 to 7 | in `__library`: `Open`, `Close`, `LibExpunge`, `GetInterface` | the last is `NULL` |
| 4 and up | in `main`: your functions | |

`NULL` means "not implemented"; the header allows it for `Expunge` and `Clone`. The order after entry 3 is the binary contract with every program that was ever compiled against the library.

## Step 1: Describe the Interface

An interface is a C structure of function pointers after a `struct InterfaceData`. The SDK way is a description in XML (the "IDL", interface description language) that the tool IDLTool turns into the C header, `proto/` and `inline4/` files, and on request a skeleton library:

```xml
<?xml version="1.0" encoding="iso-8859-1"?>
<!DOCTYPE library SYSTEM "library.dtd">
<library name="kbdemo" basename="KbDemoBase" openname="kbdemo.library">
  <include>exec/types.h</include>
  <interface name="main" version="1.0" struct="KbDemoIFace" prefix="_kbdemo_"
             asmprefix="IKbDemo" global="IKbDemo">
    <method name="Obtain" result="uint32"/>
    <method name="Release" result="uint32"/>
    <method name="Expunge" result="void" status="unimplemented"/>
    <method name="Clone" result="struct Interface *" status="unimplemented"/>
    <method name="Scale" result="int32">
      <arg name="value" type="int32"/>
      <arg name="factor" type="int32"/>
    </method>
    <method name="Sum" result="int32">
      <arg name="count" type="uint32"/>
      <vararg name="value" type="int32"/>
    </method>
    <method name="Calls" result="uint32"/>
  </interface>
</library>
```

`idltool -a kbdemo.xml` generates all outputs, `idltool -k kbdemo.xml` the skeleton. IDLTool runs on AmigaOS and is not part of our cross compiler image, so we wrote the description but did **not run** the tool.[^idl] For a small library a header written by hand works equally well, and that is what follows.

## Step 2: Write the Library

The file is easier to follow from its end. `lib_res` is what exec looks for; it leads to `lib_tags`, these to the two vector tables, and the tables to the functions above them. In a real project the first part belongs in `interfaces/kbdemo.h`, so that programs can include it.

```c
#include <exec/exec.h>
#include <exec/interfaces.h>
#include <exec/exectags.h>
#include <exec/resident.h>
#include <dos/dos.h>
#include <interfaces/exec.h>
#include <stdarg.h>
#include <stddef.h>

/* ---- interfaces/kbdemo.h: the public part ---- */

struct KbDemoIFace
{
    struct InterfaceData Data;

    uint32 APICALL (*Obtain)(struct KbDemoIFace *Self);
    uint32 APICALL (*Release)(struct KbDemoIFace *Self);
    APTR Expunge_UNIMPLEMENTED;
    APTR Clone_UNIMPLEMENTED;
    int32  APICALL (*Scale)(struct KbDemoIFace *Self, int32 value, int32 factor);
    int32  APICALL (*Sum)(struct KbDemoIFace *Self, uint32 count, ...);
    uint32 APICALL (*Calls)(struct KbDemoIFace *Self);
};

/* ---- kbdemo.c: the private part ---- */

#define LIBNAME "kbdemo.library"
#define VERSION 1
#define REVISION 0
#define VSTRING LIBNAME " 1.0 (22.12.2026)"

struct KbDemoBase
{
    struct Library    lib;       /* must be first */
    BPTR              segList;
    struct ExecIFace *IExec;
    APTR              lock;      /* mutex that guards calls */
    uint32            calls;
};

/* The entry point, in case somebody runs the file from the shell. */
int32 _start(STRPTR args UNUSED, int32 len UNUSED, struct ExecBase *sysBase UNUSED)
{
    return RETURN_FAIL;
}

/* ---- methods shared by all interfaces ---- */

static uint32 iface_Obtain(struct Interface *Self)
{
    return ++Self->Data.RefCount;
}

static uint32 iface_Release(struct Interface *Self)
{
    return --Self->Data.RefCount;
}

/* ---- the "main" interface ---- */

static void count_call(struct KbDemoIFace *Self)
{
    struct KbDemoBase *base = (struct KbDemoBase *)Self->Data.LibBase;
    struct ExecIFace *IExec = base->IExec;

    IExec->MutexObtain(base->lock);
    base->calls++;
    IExec->MutexRelease(base->lock);
}

static int32 kb_Scale(struct KbDemoIFace *Self, int32 value, int32 factor)
{
    count_call(Self);
    return value * factor;
}

static int32 VARARGS68K kb_Sum(struct KbDemoIFace *Self, uint32 count, ...)
{
    va_list ap;
    int32 sum = 0;

    va_startlinear(ap, count);
    const int32 *arg = va_getlinearva(ap, const int32 *);
    while (count--)
        sum += *arg++;
    va_end(ap);
    count_call(Self);
    return sum;
}

static uint32 kb_Calls(struct KbDemoIFace *Self)
{
    return ((struct KbDemoBase *)Self->Data.LibBase)->calls;
}

/* ---- the "__library" manager interface ---- */

static struct Library *lib_Open(struct LibraryManagerInterface *Self, uint32 version UNUSED)
{
    struct Library *lib = Self->Data.LibBase;

    lib->lib_OpenCnt++;
    lib->lib_Flags &= ~LIBF_DELEXP;
    return lib;
}

static APTR lib_Expunge(struct LibraryManagerInterface *Self)
{
    struct KbDemoBase *base = (struct KbDemoBase *)Self->Data.LibBase;
    struct ExecIFace *IExec = base->IExec;

    if (base->lib.lib_OpenCnt > 0)
    {
        base->lib.lib_Flags |= LIBF_DELEXP;
        return NULL;
    }
    APTR seglist = (APTR)base->segList;
    IExec->Remove(&base->lib.lib_Node);
    IExec->FreeSysObject(ASOT_MUTEX, base->lock);
    IExec->DeleteLibrary(&base->lib);
    return seglist;              /* the caller unloads the code */
}

static APTR lib_Close(struct LibraryManagerInterface *Self)
{
    struct Library *lib = Self->Data.LibBase;

    lib->lib_OpenCnt--;
    if (lib->lib_OpenCnt == 0 && (lib->lib_Flags & LIBF_DELEXP))
        return lib_Expunge(Self);
    return NULL;
}

static struct Library *lib_Init(struct Library *lib, APTR seglist, struct Interface *exec)
{
    struct KbDemoBase *base = (struct KbDemoBase *)lib;
    struct ExecIFace *IExec = (struct ExecIFace *)exec;

    lib->lib_Node.ln_Type = NT_LIBRARY;
    lib->lib_Node.ln_Pri  = 0;
    lib->lib_Node.ln_Name = (STRPTR)LIBNAME;
    lib->lib_Flags        = LIBF_SUMUSED | LIBF_CHANGED;
    lib->lib_Version      = VERSION;
    lib->lib_Revision     = REVISION;
    lib->lib_IdString     = (APTR)VSTRING;

    base->segList = (BPTR)seglist;
    base->IExec   = IExec;
    base->calls   = 0;
    base->lock    = IExec->AllocSysObjectTags(ASOT_MUTEX, TAG_DONE);
    if (base->lock == NULL)
        return NULL;            /* no DeleteLibrary(): exec still uses the base */
    return lib;
}

/* ---- tables ---- */

static const APTR manager_vectors[] =
{
    iface_Obtain, iface_Release, NULL, NULL,
    lib_Open, lib_Close, lib_Expunge, NULL,
    (APTR)-1
};

static const struct TagItem manager_tags[] =
{
    { MIT_Name,        (uint32)"__library" },
    { MIT_VectorTable, (uint32)manager_vectors },
    { MIT_Version,     1 },
    { TAG_DONE,        0 }
};

static const APTR main_vectors[] =
{
    iface_Obtain, iface_Release, NULL, NULL,
    kb_Scale, kb_Sum, kb_Calls,
    (APTR)-1
};

static const struct TagItem main_tags[] =
{
    { MIT_Name,        (uint32)"main" },
    { MIT_VectorTable, (uint32)main_vectors },
    { MIT_Version,     1 },
    { TAG_DONE,        0 }
};

static const struct TagItem *const interfaces[] = { manager_tags, main_tags, NULL };

static const struct TagItem lib_tags[] =
{
    { CLT_DataSize,      sizeof(struct KbDemoBase) },
    { CLT_InitFunc,      (uint32)lib_Init },
    { CLT_Interfaces,    (uint32)interfaces },
    { CLT_NoLegacyIFace, TRUE },
    { TAG_DONE,          0 }
};

static const struct Resident lib_res USED =
{
    RTC_MATCHWORD,
    (struct Resident *)&lib_res,
    (APTR)(&lib_res + 1),
    RTF_NATIVE | RTF_AUTOINIT,
    VERSION,
    NT_LIBRARY,
    0,
    LIBNAME,
    "\0$VER: " VSTRING "\r\n" + 7,
    (APTR)lib_tags
};
```

### What Happens in Each Function

| Function | Called by | Duty |
|---|---|---|
| `_start()` | the shell, by mistake | return an error; must exist because the linker needs an entry point |
| `lib_Init()` | `CreateLibrary()`, once | fill the header, store the seglist and `IExec`, allocate resources |
| `lib_Open()` | each `OpenLibrary()` | count the opener, cancel a delayed expunge |
| `lib_Close()` | each `CloseLibrary()` | count down, run a delayed expunge |
| `lib_Expunge()` | `RemLibrary()`, or exec when memory is low | free everything, or refuse |

`lib_Expunge()` and `lib_Close()` return either `NULL` or the seglist. Returning the seglist is the order to unload the code. The function must therefore read `base->segList` *before* `DeleteLibrary()` frees the base.

Together, the functions keep the library in one of four states:

```mermaid
stateDiagram-v2
    state "Not in memory" as Out
    state "Loaded, open count 0" as Idle
    state "Open, count 1 or more" as Open
    state "Open, LIBF_DELEXP set" as Delayed
    [*] --> Out
    Out --> Idle: lib_Init() succeeds
    Idle --> Open: lib_Open()
    Open --> Idle: last lib_Close()
    Open --> Delayed: lib_Expunge() refuses, returns NULL
    Delayed --> Open: lib_Open() clears the flag
    Delayed --> Out: last lib_Close() returns the seglist
    Idle --> Out: lib_Expunge() returns the seglist
```

*If `lib_Init()` returns NULL, the library stays out of memory and the open fails. A last close without `LIBF_DELEXP` leaves the library loaded with an open count of 0; it goes only when somebody expunges it.*

The counters in `iface_Obtain()` and `iface_Release()` are not atomic; the skeleton in the SDK examples does the same.[^skeleton] If several tasks call `Obtain()` directly on one interface, guard the counter.

## Step 3: Build

```sh
ppc-amigaos-gcc -mcrt=newlib -std=gnu99 -O2 -Wall -Wextra \
    -nostartfiles -o kbdemo.library kbdemo.c
ppc-amigaos-strip --strip-debug kbdemo.library
```

`-nostartfiles` removes the C startup code, because a library has its own `_start`. There should be no warnings. `ppc-amigaos-readelf -S` should show `.rela.text` and `.rela.rodata`. Without them the library cannot be loaded at another address.

`-mcrt=newlib` selects headers here, but nothing initializes the C library. A call to `malloc()` or `printf()` ends as an undefined symbol at link time, or it uses an empty `INewlib`. Use exec, dos, and utility functions instead. If you need newlib, open `newlib.library` in `lib_Init()` and store its interface in the global `INewlib`.[^newlib]

## Step 4: Use It

```mermaid
sequenceDiagram
    participant P as Program
    participant X as exec and ramlib
    participant L as kbdemo.library
    P->>X: OpenLibrary("kbdemo.library", 1)
    X->>X: LoadSeg(), find struct Resident
    X->>L: lib_Init() from CreateLibrary()
    X->>L: lib_Open()
    X-->>P: library base
    P->>X: GetInterface(base, "main", 1, NULL)
    X-->>P: IKbDemo
    P->>L: IKbDemo->Scale(6, 7)
    P->>X: DropInterface(), CloseLibrary()
    X->>L: lib_Close()
```

The client is a fragment, because it includes the header from step 2:

```c fragment
struct Library *KbDemoBase = IExec->OpenLibrary("kbdemo.library", 1);
if (KbDemoBase != NULL)
{
    struct KbDemoIFace *IKbDemo = (struct KbDemoIFace *)
        IExec->GetInterface(KbDemoBase, "main", 1, NULL);

    if (IKbDemo != NULL)
    {
        printf("%ld\n", (long)IKbDemo->Scale(6, 7));
        printf("%ld\n", (long)IKbDemo->Sum(4, 1, 2, 3, 4));
        IExec->DropInterface((struct Interface *)IKbDemo);
    }
    IExec->CloseLibrary(KbDemoBase);
}
```

`OpenLibrary()` accepts a full path such as `RAM:kblib/kbdemo.library`, so a test needs no copy in `LIBS:`. For a plain name ramlib searches `LIBS:`, then `CLASSES:`, the current directory, and `PROGDIR:`, the last two also with their `Libs` and `Classes` subdirectories.[^ramlib]

## Step 5: Test the Whole Life

Opening and calling is the easy half. Test also the refusals and the end:[^life]

| Action | Result |
|---|---|
| Run the file in a shell | return code 20 |
| `OpenLibrary()` by path, version 1 | base; `lib_Node.ln_Name` is `kbdemo.library`, open count 1 |
| `OpenLibrary()` by name | same base, open count 2 |
| `OpenLibrary()` with version 2 | `NULL` |
| `GetInterface("main", 1)` | interface |
| `GetInterface("main", 2)` | `NULL` |
| `Scale(6, 7)`, `Sum(4, 1, 2, 3, 4)` | 42 and 10 |
| `Calls()` | 2 |
| `RemLibrary()` while open | library stays, `LIBF_DELEXP` is set |
| Last `CloseLibrary()` | library is gone from the exec list |

The interface name `Main` found the interface `main`, although the autodoc says that these names are case-sensitive. Use the exact spelling; the tested versions are more tolerant than their documentation.

After an expunge, copy the new version and open it again. A library that some program still holds open stays the old one in memory. ramlib watches the files of loaded libraries since V53 and flushes a changed library that has no openers.

## Design Choices

| Question | This example | Alternative |
|---|---|---|
| Where is `IExec`? | in the base, copied to a local variable | a static global, set in `lib_Init()`; fine as long as there is one base |
| Shared data | in the base, guarded by a mutex | data for each opener: a new base in `lib_Open()`, or `Clone()` with a private interface |
| 68k programs | cannot use the library | a 68k vector table in `CLT_Vector68K`, with one stub per function: [A 68k Jump Table for a Native Library](library_68k_jump_table.md) extends this library by one |
| New functions later | append to `main`, raise `VERSION` | a new interface, or `main` with `MIT_Version` 2 beside version 1 |
| Code sharing without a library | | [shared objects](shared_objects.md), one copy per program |

`CLT_NoLegacyIFace` tells exec that there is no old-style function table. Use it for every new library that has none.

Two version numbers look alike and work differently. The library version is "at least": `OpenLibrary("x.library", 5)` accepts 6. The interface version is "exactly": `GetInterface()` fails if it is not equal. Appending a method keeps the interface version. Changing the meaning or the arguments of a method needs a new one, and the old interface should stay in the list.

## Coming from a 3.x Library

The guide above builds a new library. If you port one from AmigaOS 3.x, four things have a fixed translation.

**1. Functions become methods.** A 3.x function took its arguments in registers and the base in `A6`. A method is a plain C function whose first parameter is the interface, `Self`; the base is `Self->Data.LibBase`. Nothing else replaces `A6`:

| 3.x | AmigaOS 4 |
|---|---|
| `LONG __asm Scale(register __d0 LONG value, register __d1 LONG factor, register __a6 struct KbDemoBase *base)` | `int32 kb_Scale(struct KbDemoIFace *Self, int32 value, int32 factor)`, base = `(struct KbDemoBase *)Self->Data.LibBase` |
| Open, Close, Expunge and the reserved vector at −6 to −24 | methods of the interface `__library` |
| function table of `MakeLibrary()` or the `RTF_AUTOINIT` table | `CLT_Interfaces` with one vector table per interface |
| FD or SFD file | the XML description, or a header written by hand |
| `__saveds`, `geta4()`, small data relative to `A4` | nothing, see point 4 |

**2. Data per opener.** A 3.x library that built a new base for every opener in its Open function kept per-task data that way. The documented way of AmigaOS 4 is a private interface: give `main` the flag `IFLF_PRIVATE` and a `Clone()` method, and every `GetInterface()` returns a copy with room for the data of that caller ([Private Instances](../03_exec/libraries_and_interfaces.md#private-instances-iflf_private-and-clone)). The copy belongs to whoever called `GetInterface()`, not to a task, so a program that passes its interface to a second task shares the data, as it shared the base in 3.x. Returning a different base from `lib_Open()` is what 3.x did; we did not test it on AmigaOS 4, and with `OpenLibrary()` running on the caller or on `ramlib` depending on whether the file is in memory, a library must not conclude from the opening task who its client is.[^opener]

**3. Client headers.** A 3.x library shipped `clib/`, `pragmas/`, `proto/` and the FD file. On AmigaOS 4 a client needs three small headers, which IDLTool generates from the XML description; since we could not run the tool, here is what they contain, written by hand for `kbdemo.library`:

| File | Content | Client writes |
|---|---|---|
| `interfaces/kbdemo.h` | `struct KbDemoIFace`, as in step 2 | |
| `proto/kbdemo.h` | includes the other two; declares `extern struct Library *KbDemoBase;` and `extern struct KbDemoIFace *IKbDemo;` | `#include <proto/kbdemo.h>`, then `IKbDemo->Scale(6, 7)` |
| `inline4/kbdemo.h` | one macro per method, used only with `__USE_INLINE__` | `Scale(6, 7)`, as old sources do |

The proto header only *declares* the two globals. For the libraries of the system, `-lauto` defines and opens them; **`-lauto` does not know your library**, so the client defines both variables and opens the library itself, or you ship a small link library that does it in a constructor. The following file holds all three headers and a client, so that it compiles as one unit:

```c
/* ---- interfaces/kbdemo.h ---- */
#include <exec/types.h>
#include <exec/exec.h>
#include <exec/interfaces.h>

struct KbDemoIFace
{
    struct InterfaceData Data;

    uint32 APICALL (*Obtain)(struct KbDemoIFace *Self);
    uint32 APICALL (*Release)(struct KbDemoIFace *Self);
    APTR Expunge_UNIMPLEMENTED;
    APTR Clone_UNIMPLEMENTED;
    int32  APICALL (*Scale)(struct KbDemoIFace *Self, int32 value, int32 factor);
    int32  APICALL (*Sum)(struct KbDemoIFace *Self, uint32 count, ...);
    uint32 APICALL (*Calls)(struct KbDemoIFace *Self);
};

/* ---- inline4/kbdemo.h: 3.x style calls, only on request ---- */
#ifdef __USE_INLINE__
#define Scale(value, factor) IKbDemo->Scale((value), (factor))
#define Sum(...)             IKbDemo->Sum(__VA_ARGS__)
#define Calls()              IKbDemo->Calls()
#endif

/* ---- proto/kbdemo.h ---- */
#ifndef __NOLIBBASE__
extern struct Library *KbDemoBase;
#endif
#ifndef __NOGLOBALIFACE__
extern struct KbDemoIFace *IKbDemo;
#endif

/* ---- client.c: in a real project it begins with
 *      #define __USE_INLINE__      (only for old sources)
 *      #include <proto/kbdemo.h>                           ---- */
#include <proto/exec.h>
#include <dos/dos.h>
#include <stdio.h>

struct Library     *KbDemoBase;     /* defined once in the program */
struct KbDemoIFace *IKbDemo;

static BOOL open_kbdemo(void)
{
    KbDemoBase = IExec->OpenLibrary("kbdemo.library", 1);
    if (KbDemoBase != NULL)
        IKbDemo = (struct KbDemoIFace *)IExec->GetInterface(KbDemoBase, "main", 1, NULL);
    return IKbDemo != NULL;
}

static void close_kbdemo(void)
{
    if (IKbDemo != NULL)
        IExec->DropInterface((struct Interface *)IKbDemo);
    if (KbDemoBase != NULL)
        IExec->CloseLibrary(KbDemoBase);
    IKbDemo = NULL;
    KbDemoBase = NULL;
}

int main(void)
{
    int rc = RETURN_FAIL;

    if (open_kbdemo())
    {
        printf("%ld\n", (long)IKbDemo->Scale(6, 7));
        rc = RETURN_OK;
    }
    close_kbdemo();
    return rc;
}
```

Compiles; not run. An old source file that defines `__USE_INLINE__` writes `Scale(6, 7)` and gets the macro. The two styles cannot be mixed in one source file: with the macros active, a call written with the interface pointer gets the pointer inserted a second time and fails to compile. This is as true for the headers of the system, so a file with `__USE_INLINE__` must write `OpenLibrary(...)` and not the interface form for exec as well. The form of the three headers is that of the generated headers of the SDK, for example `proto/utility.h` and `inline4/utility.h`, reduced to the AmigaOS 4 branch.[^headers]

**4. No A4, no `__saveds`.** A 3.x library reached its global data relative to `A4` or through absolute addresses, and functions called from outside had to load `A4` first. A library built as in step 3 addresses its globals absolutely, and the loader relocates those addresses; a function needs no preparation to use them, whoever calls it. So `__saveds` and `geta4()` are simply dropped. `-mbaserel` is **not** their heir for an ordinary library: it serves code with one data segment per opener and has traps of its own ([Base-Relative Data](ppc_abi.md#base-relative-data)). Do not build a library with `-msdata` either, because the caller owns `r13`.

Old 68k clients of the library are a separate matter: they need the jump table back, see [A 68k Jump Table for a Native Library](library_68k_jump_table.md).

## Best Practices

1. Keep the order of the methods for ever; append new ones at the end and raise the library version.
2. Put `VARARGS68K` on every implementation with `...`.
3. Keep everything that must be freed in the base, and free it in `lib_Expunge()`.
4. Refuse the expunge while somebody uses the library.
5. Let the caller supply buffers for results.
6. Protect shared data with a mutex, and hold it for a short time.
7. Keep `lib_Init()` and `lib_Expunge()` short, without waiting.
8. Test the refusals, the last close and a second open, not only the calls.

## Pitfalls

### 1. "The Global That Nobody Opened": Calling IDOS in a Library

```c fragment
/* Wrong. */
#include <proto/dos.h>

static int32 kb_Exists(struct KbDemoIFace *Self, CONST_STRPTR name)
{
    BPTR lock = IDOS->Lock(name, SHARED_LOCK);
    ...
```

In programs the startup code or `-lauto` sets `IDOS`. A library has no startup code. The symbol is undefined at link time, or it links against `libauto.a` and stays `NULL`. Open dos.library and its interface in `lib_Init()`, keep both in the base, and drop them in `lib_Expunge()`:

```c fragment
/* Right: base->IDOS was set in lib_Init(). */
static int32 kb_Exists(struct KbDemoIFace *Self, CONST_STRPTR name)
{
    struct DOSIFace *IDOS = ((struct KbDemoBase *)Self->Data.LibBase)->IDOS;
    BPTR lock = IDOS->Lock(name, SHARED_LOCK);
    ...
```

### 2. "Freed Before Read": The Seglist in the Base

```c fragment
/* Wrong. */
IExec->DeleteLibrary(&base->lib);
return (APTR)base->segList;
```

The base is freed memory by the second line. The value is often still correct, so the error appears only on a busy system. Copy the seglist to a local variable first, as `lib_Expunge()` does:

```c fragment
/* Right. */
APTR seglist = (APTR)base->segList;
IExec->DeleteLibrary(&base->lib);
return seglist;
```

### 3. "Sum of Garbage": VARARGS68K Forgotten

```c fragment
/* Wrong. */
static int32 kb_Sum(struct KbDemoIFace *Self, uint32 count, ...)
/* Right. */
static int32 VARARGS68K kb_Sum(struct KbDemoIFace *Self, uint32 count, ...)
```

The first form compiles and returns nonsense. The caller, through `APICALL`, puts the variable arguments on the stack, and the function looks for them in `r5` to `r10`. The table of vectors holds untyped pointers, so the compiler cannot warn. Put `VARARGS68K` on every implementation with `...`.

### 4. "Expunge That Waits"

```c fragment
/* Wrong: waits for a helper process, inside somebody's allocation. */
IExec->Signal(base->helper, SIGBREAKF_CTRL_C);
IExec->WaitPort(base->helper_done);
```

Do not open a requester, wait for a helper process, or write a file in `lib_Expunge()`. exec may call it from inside an allocation of any task when memory runs out, and that task can hold locks that your code needs.

Set `LIBF_DELEXP` and return `NULL` instead:

```c fragment
/* Right: refuse as long as something is active. */
if (base->lib.lib_OpenCnt > 0 || base->helper != NULL)
{
    base->lib.lib_Flags |= LIBF_DELEXP;
    return NULL;
}
```

End helper processes in `lib_Close()` when the last opener leaves.

### 5. "Clean Up in the Init Function"

```c fragment
/* Wrong: in lib_Init(), after a failure */
IExec->DeleteLibrary(lib);
return NULL;
```

`CreateLibrary()` is not finished when your init function returns. In exec 54.30 it writes `MainIFace` into the base afterward, also when the result was `NULL`, thus into freed memory. It does not free the base either. Free what *you* allocated and return `NULL`. The base of some hundred bytes stays allocated; the SDK example `skeletondocky` accepts this loss too.

In the same version exec calls the init function under `Forbid()`. A call that waits ends this protection for that time, so keep the function short.[^init]

### 6. "One Variable for All Programs"

```c fragment
/* Wrong: two callers share one buffer. */
static char text[32];
IUtility->SNPrintf(text, sizeof(text), "%ld", value);
return text;
```

The data of a library exists once, and two programs can be in the same function at the same time. A `static` buffer for a result that is returned to the caller will be overwritten sooner or later. Let the caller supply the buffer, or lock the data as `count_call()` does:

```c fragment
/* Right: the method gets buffer and size as arguments. */
IUtility->SNPrintf(buffer, size, "%ld", value);
```

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| `OpenLibrary()` returns `NULL`, the file exists | version in `rt_Version` too low, no `struct Resident` (missing `USED`), `lib_Init()` returned `NULL` |
| Opens, but `GetInterface()` returns `NULL` | wrong name or version, `CLT_Interfaces` array not ended by `NULL` |
| First call crashes | missing or displaced entry in the vector table; four standard methods come first |
| Old code still runs after a new build | the old library is in memory; close all users and flush it |
| Never leaves memory | an opener without `CloseLibrary()`, or a `lib_Close()` that ignores `LIBF_DELEXP` |
| Crash in small functions with global data | built with `-msdata` or `-mbaserel` options, see [PowerPC ABI](ppc_abi.md#data-addressing) |

The SDK contains a command that removes an unused library from memory; its page describes the options (`SDK:C/Expunge`).

## Compared with Other Systems

| | AmigaOS 4 | AmigaOS 3.x | Linux `.so` | Windows COM server |
|---|---|---|---|---|
| Entry into the file | `struct Resident` | `struct Resident` | table of symbols | `DllGetClassObject()` |
| Functions reached by | interface, offset | jump table, offset | name | interface, offset |
| Set-up code | `CLT_InitFunc` | init function or `RTF_AUTOINIT` table | constructors | class factory |
| Data | one base for all programs | one base for all programs | one copy per process | per object |
| When unloaded | nobody has it open, and memory is low or somebody asks | the same | last `dlclose()` or end of the process | `DllCanUnloadNow()` says yes |
| New functions | append, raise the version | append, raise the version | add a symbol | new interface identifier |

The comparison with a `.so` misleads most.[^others] One base serves all programs, so every function of a library must be safe for several callers at once.

## References

- SDK 54.25: `exec.doc` (`CreateLibrary`, `MakeInterface`, `InitResident`, `DeleteLibrary`, `OpenLibrary`, `GetInterface`), `ramlib.doc`
- SDK 54.25: `exec/interfaces.h`, `exec/resident.h`, `exec/libraries.h`, `interfaces/library.dtd`, IDLTool readme
- AmigaOS wiki: [How to Create an AmigaOS 4 Library](https://wiki.amigaos.net/wiki/How_to_create_an_AmigaOS_4_library), [Libraries and Devices](https://wiki.amigaos.net/wiki/Libraries_and_Devices)
- Library and test program built with GCC 11.5.0, run in the emulated X5000

## See Also

- [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md)
- [A 68k Jump Table for a Native Library](library_68k_jump_table.md)
- [ELF Executables](elf_executables.md)
- [PowerPC ABI](ppc_abi.md)
- [Shared Objects](shared_objects.md)
- [Interface Catalog](../15_references/interface_catalog.md)

[^tested]: Run on the emulated X5000 with exec 53.89 and 54.30 and on the emulated Pegasos II with 54.30.
[^idl]: The options come from the AmigaOS wiki, see References. The form of the file follows the descriptions in the SDK, for example `elf.xml`, and `interfaces/library.dtd`. The `NULL` entries: `exec/interfaces.h`.
[^skeleton]: `Examples/AmiDock/skeletondocky/init.c` in the SDK.
[^newlib]: AmigaOS wiki, "How to Create an AmigaOS 4 Library".
[^ramlib]: `ramlib.doc`, also for the watching of files.
[^life]: The test program wrote the library to `RAM:` and opened it by path. exec 53.89 and 54.30 gave the same results. Exact and minimum version, and the case of names: `exec.doc/GetInterface` and `exec.doc/OpenLibrary`.
[^opener]: `exec/interfaces.h` (`IFLF_PRIVATE`, `IFLF_CLONED`) and `exec.doc/GetInterface`. That loads from disk run on `ramlib`: [System Processes](../03_exec/system_processes.md#doslibrary-and-loader-services); on which task `lib_Open()` is then called was not examined.
[^headers]: `proto/utility.h` and `inline4/utility.h` of SDK 54.25, both marked as generated by IDLTool. That `-lauto` covers a fixed list of 67 system libraries: [The SDK](../12_toolchain/sdk_layout.md). Compiled with GCC 11.5.0.
[^init]: Disassembly of exec 54.30; other versions were not examined. That a waiting expunge can block on a lock of the allocating task, in pitfall 4, is our conclusion.
[^others]: AmigaOS 3.x: [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2), `exec.doc/InitResident`, `MakeLibrary`, `RemLibrary` and `AllocMem` (`MEMF_NO_EXPUNGE`). Linux: [dlopen(3)](https://man7.org/linux/man-pages/man3/dlopen.3.html) and [ld.so(8)](https://man7.org/linux/man-pages/man8/ld.so.8.html). COM: [DllGetClassObject](https://learn.microsoft.com/en-us/windows/win32/api/combaseapi/nf-combaseapi-dllgetclassobject), [IClassFactory](https://learn.microsoft.com/en-us/windows/win32/com/implementing-iclassfactory), [DllCanUnloadNow](https://learn.microsoft.com/en-us/windows/win32/api/combaseapi/nf-combaseapi-dllcanunloadnow), [interface design rules](https://learn.microsoft.com/en-us/windows/win32/com/interface-design-rules).
