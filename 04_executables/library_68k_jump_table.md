[← Home](../README.md) · [Executables, Linking and 68k Code](README.md)

# A 68k Jump Table for a Native Library — CLT_Vector68K, EmuTrap Stubs, Old Offsets

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 FE, SDK 54.25. The example compiles; it was not run

## Overview

A 68k program calls a library function with `jsr -30(a6)`: register `a6` holds the library base, and a table of jump instructions lies directly below it. A native AmigaOS 4 library has no such table for its own functions; its clients call through [interfaces](../03_exec/libraries_and_interfaces.md). This guide shows how a native library gets the old table back, so that unchanged 68k programs keep working after the library itself was ported.

You need it in exactly one case: a library (or device) that existed for AmigaOS 3.x, has 68k clients that will not be rebuilt, and is now native code. For a new library the answer of the SDK is not to do it: the autodoc calls support for 68k callers "generally discouraged" and allows it "for backward compatibility".[^discouraged]

The mechanism has three parts, and all of them are data:

- one **EmuTrap record** per function, ten bytes that make the 68k emulator switch to PowerPC code,
- one **stub** per function, a C function that copies the 68k registers into C arguments and calls the method of the interface,
- the **vector table**, an array of pointers to the records, which `CreateLibrary()` receives in the tag `CLT_Vector68K`.

You should have read [Writing a Library](writing_a_library.md), whose `kbdemo.library` is extended here, and the section [From 68k to Native: the EmuTrap](petunia_68k.md#from-68k-to-native-the-emutrap), which shows the record and the path of a call in a picture.

## Prerequisites

- The library from [Writing a Library](writing_a_library.md) and its build command
- The register assignment of every old function, from the FD or SFD file of the 3.x library: which argument is in which register, and at which offset the function lies
- For a test, a 68k client, or a native program that calls through the table with `EmulateTags()` as [below](#step-5-test-through-the-table)

## From the 68k Call to the Method

```mermaid
sequenceDiagram
    participant C as 68k client,<br/>emulated
    participant J as Jump table<br/>below the base
    participant R as EmuTrap<br/>record
    participant S as Stub,<br/>native C
    participant M as Method of<br/>"main"
    C->>J: jsr -30(a6),<br/>d0 and d1 set
    J->>R: jmp to the record<br/>of this slot
    R->>S: emulator calls it,<br/>r3 points to the 68k registers
    Note over S: base from a6, interface from<br/>struct ExtendedLibrary
    S->>M: Self->Scale(d0, d1)
    M-->>S: result in r3
    S-->>C: TRAPTYPE: result to d0,<br/>68k code goes on
```

The emulator does the switching. The library supplies the three boxes in the middle and nothing else.

## Step 1: The Table Format

`CLT_Vector68K` takes a pointer that `CreateLibrary()` passes on to `MakeFunctions()` unchanged. The table is therefore the old function array of 3.x: absolute pointers, one per slot, ended by −1.[^format]

| Entry | 68k offset | Content |
|---|---|---|
| 0 | −6 | Open |
| 1 | −12 | Close |
| 2 | −18 | Expunge |
| 3 | −24 | Reserved |
| 4 | −30 | first function of the library |
| 4 + n | −30 − 6·n | function n |
| last | | `(APTR)-1` |

Each pointer leads to a `struct EmuTrap`, not to code. For the 68k side the record *is* code: it begins with the instruction `jmp` to absolute address 0 (`TRAPINST`), which the emulator takes as the request to call the PowerPC function named in the record.

The first four entries are needed even though exec builds them by default when no table is given: your table replaces the whole array. The SDK supplies their stubs ready to copy (`Documentation/Tools/FDTrans/libStdVec.c`, and `devStdVec.c` for a device). Open and Close call the manager interface, Expunge and Reserved return 0.

**Keeping the old offsets** means keeping the old order. Entry 4 + n must be the function that the 3.x library had at −30 − 6·n. Where the old library had a private or removed function, put a record there whose stub returns 0; never close a gap.

## Step 2: Write a Stub

A stub has the fixed signature `uint32 stub(uint32 *regs)`. `regs` points to the register block of the 68k: sixteen longwords `d0` to `d7`, `a0` to `a7`. The constants `REG68K_D0` to `REG68K_A7` of `exec/emulation.h` are **byte** offsets, so an index into the array is the constant divided by 4.

```c fragment
/* Excerpt from the complete file below: Scale(value, factor)(d0,d1) at -30. */
static uint32 stub_Scale(uint32 *regs)
{
    struct KbDemoIFace *Self = (struct KbDemoIFace *)legacy_iface(regs);

    return (uint32)Self->Scale((int32)regs[REG68K_D0 / 4], (int32)regs[REG68K_D1 / 4]);
}

static const struct EmuTrap trap_Scale = { TRAPINST, TRAPTYPE, stub_Scale };
```

The stub finds its interface without a global variable. `a6` is the library base; `lib_PosSize` bytes behind the base lies a `struct ExtendedLibrary`, whose field `MainIFace` is the interface for calls from 68k code and whose field `ILibrary` is the manager interface:

```c sdk=exec/libraries.h
struct ExtendedLibrary
{
    struct Library *                 Parent;     /* Back pointer to self */
    struct LibraryManagerInterface * ILibrary;   /* Library interface */
    struct DeviceManagerInterface *  IDevice;    /* Device interface */
    struct List                      Interfaces; /* List of interfaces
                                                  * exported by this library */
    uint32                           ExtFlags;   /* Extended flags */
    struct Interface *               MainIFace;  /* For 68k cross-calls */
};
```

Which interface `MainIFace` is, the tag `CLT_Legacy` decides: it names the interface, and its default is `"main"`. A library whose native interface has another name, or that wants a separate interface for old callers, sets the tag.[^legacy]

| Question | Answer |
|---|---|
| Function returns a value | record type `TRAPTYPE` (4): the return value of the stub is stored in `d0` |
| Function returns nothing | `TRAPTYPENR` (5): `d0` keeps its value. The stubs that FDTrans generates use `TRAPTYPE` for these too, with a cast of the function pointer |
| Pointer argument | the register holds the address; cast it. All pointers are valid on both sides, there is one address space |
| Argument narrower than 32 bits | the 68k caller defines only the low word or byte: cast to the narrow type, do not use the whole register |
| Tag list or `...` function | a 68k caller always passes a pointer to the array. Give the interface an array form (`FooTagList()`, `FooA()`) and call that from the stub |
| Result in a second register or by flags | write it into `regs[]`; whether the emulator takes changed registers back was not tested here |
| Structures that the 68k client reads | must have the 68k layout, see [Types](ppc_abi.md#structures-with-a-68k-layout) |

## Step 3: Announce the Table

Two changes in the tag list of `CreateLibrary()`: add `CLT_Vector68K`, and **remove `CLT_NoLegacyIFace`**. With that tag set, exec keeps no interface for 68k calls, and the stubs would find nothing in `MainIFace`.[^nolegacy]

```c fragment
static const struct TagItem lib_tags[] =
{
    { CLT_DataSize,   sizeof(struct KbDemoBase) },
    { CLT_InitFunc,   (uint32)lib_Init },
    { CLT_Interfaces, (uint32)interfaces },
    { CLT_Vector68K,  (uint32)vectors_68k },    /* no CLT_NoLegacyIFace */
    { TAG_DONE,       0 }
};
```

## Step 4: The Complete Library

`kbdemo.library` with two functions for 68k callers: `Scale(value, factor)(d0,d1)` at −30 and `Calls()()` at −36. Compared with the file in [Writing a Library](writing_a_library.md#step-2-write-the-library), the part between the two marked lines is new, and one tag changed. The variable-argument method `Sum()` is left out to keep the file short.

```c
#include <exec/exec.h>
#include <exec/interfaces.h>
#include <exec/exectags.h>
#include <exec/resident.h>
#include <exec/emulation.h>
#include <dos/dos.h>
#include <interfaces/exec.h>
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
    uint32 APICALL (*Calls)(struct KbDemoIFace *Self);
};

/* ---- kbdemo.c: the private part ---- */

#define LIBNAME "kbdemo.library"
#define VERSION 2
#define REVISION 0
#define VSTRING LIBNAME " 2.0 (24.12.2026)"

struct KbDemoBase
{
    struct Library    lib;       /* must be first */
    BPTR              segList;
    struct ExecIFace *IExec;
    APTR              lock;
    uint32            calls;
};

int32 _start(STRPTR args UNUSED, int32 len UNUSED, struct ExecBase *sysBase UNUSED)
{
    return RETURN_FAIL;
}

static uint32 iface_Obtain(struct Interface *Self)
{
    return ++Self->Data.RefCount;
}

static uint32 iface_Release(struct Interface *Self)
{
    return --Self->Data.RefCount;
}

static int32 kb_Scale(struct KbDemoIFace *Self, int32 value, int32 factor)
{
    struct KbDemoBase *base = (struct KbDemoBase *)Self->Data.LibBase;
    struct ExecIFace *IExec = base->IExec;

    IExec->MutexObtain(base->lock);
    base->calls++;
    IExec->MutexRelease(base->lock);
    return value * factor;
}

static uint32 kb_Calls(struct KbDemoIFace *Self)
{
    return ((struct KbDemoBase *)Self->Data.LibBase)->calls;
}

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
    return seglist;
}

static APTR lib_Close(struct LibraryManagerInterface *Self)
{
    struct Library *lib = Self->Data.LibBase;

    lib->lib_OpenCnt--;
    if (lib->lib_OpenCnt == 0 && (lib->lib_Flags & LIBF_DELEXP))
        return lib_Expunge(Self);
    return NULL;
}

/* ======== new: the 68k side ======== */

/* a6 = library base; the extension behind it holds the interfaces. */
static struct ExtendedLibrary *extension(uint32 *regs)
{
    struct Library *base = (struct Library *)regs[REG68K_A6 / 4];

    return (struct ExtendedLibrary *)((uint32)base + base->lib_PosSize);
}

static struct Interface *legacy_iface(uint32 *regs)
{
    return extension(regs)->MainIFace;      /* the interface named by CLT_Legacy */
}

/* -6: Open. A 68k Open has no arguments besides the base. */
static uint32 stub_Open(uint32 *regs)
{
    return (uint32)extension(regs)->ILibrary->Open(0);
}

/* -12: Close */
static uint32 stub_Close(uint32 *regs)
{
    return (uint32)extension(regs)->ILibrary->Close();
}

/* -18 and -24: Expunge and Reserved do nothing from 68k code. */
static uint32 stub_Null(uint32 *regs UNUSED)
{
    return 0;
}

/* -30: Scale(value, factor)(d0,d1) */
static uint32 stub_Scale(uint32 *regs)
{
    struct KbDemoIFace *Self = (struct KbDemoIFace *)legacy_iface(regs);

    return (uint32)Self->Scale((int32)regs[REG68K_D0 / 4], (int32)regs[REG68K_D1 / 4]);
}

/* -36: Calls()() */
static uint32 stub_Calls(uint32 *regs)
{
    struct KbDemoIFace *Self = (struct KbDemoIFace *)legacy_iface(regs);

    return Self->Calls();
}

static const struct EmuTrap trap_Open     = { TRAPINST, TRAPTYPE, stub_Open };
static const struct EmuTrap trap_Close    = { TRAPINST, TRAPTYPE, stub_Close };
static const struct EmuTrap trap_Expunge  = { TRAPINST, TRAPTYPE, stub_Null };
static const struct EmuTrap trap_Reserved = { TRAPINST, TRAPTYPE, stub_Null };
static const struct EmuTrap trap_Scale    = { TRAPINST, TRAPTYPE, stub_Scale };
static const struct EmuTrap trap_Calls    = { TRAPINST, TRAPTYPE, stub_Calls };

/* The order is the 68k offset: entry n lies at -6 * (n + 1). */
static const APTR vectors_68k[] =
{
    (APTR)&trap_Open,       /*  -6 */
    (APTR)&trap_Close,      /* -12 */
    (APTR)&trap_Expunge,    /* -18 */
    (APTR)&trap_Reserved,   /* -24 */
    (APTR)&trap_Scale,      /* -30 */
    (APTR)&trap_Calls,      /* -36 */
    (APTR)-1
};

/* ======== end of the 68k side ======== */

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
        return NULL;
    return lib;
}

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
    kb_Scale, kb_Calls,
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
    { CLT_DataSize,   sizeof(struct KbDemoBase) },
    { CLT_InitFunc,   (uint32)lib_Init },
    { CLT_Interfaces, (uint32)interfaces },
    { CLT_Vector68K,  (uint32)vectors_68k },    /* changed: was CLT_NoLegacyIFace */
    { TAG_DONE,       0 }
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

The stubs follow the files that the SDK tool FDTrans generates, down to the way they reach the interfaces; one such file ships as an example (`Examples/Locale/Charsets/charset_68k.c`). **This library was compiled and not run**: no guest system was available for this article. The EmuTrap mechanism itself was run earlier with a record of our own, see [68k Code and Petunia](petunia_68k.md#from-68k-to-native-the-emutrap).[^source]

Build it as in [step 3 of the library guide](writing_a_library.md#step-3-build). Nothing in the command changes: the 68k side is PowerPC code and constant data.

## Step 5: Test Through the Table

The proper test is an old 68k client. Without one, a native program can play its part: `EmulateTags()` with the base as start address and `ET_Offset` enters the jump table exactly as `jsr -30(a6)` does. The call leaves native code, runs the `jmp` of the slot in the emulator, meets the record and comes back through your stub.

```c
#include <proto/exec.h>
#include <exec/emulation.h>
#include <dos/dos.h>
#include <stdio.h>

int main(void)
{
    int rc = RETURN_FAIL;
    struct Library *base = IExec->OpenLibrary("kbdemo.library", 2);

    if (base == NULL)
    {
        printf("kbdemo.library 2 not found\n");
        return RETURN_FAIL;
    }

    /* lib_NegSize tells how far the jump table reaches: 6 bytes per slot. */
    if (base->lib_NegSize >= 36)
    {
        uint32 product = IExec->EmulateTags(base,
            ET_Offset,     -30,             /* Scale(value, factor)(d0,d1) */
            ET_RegisterA6, base,
            ET_RegisterD0, 6,
            ET_RegisterD1, 7,
            TAG_DONE);
        uint32 calls = IExec->EmulateTags(base,
            ET_Offset,     -36,             /* Calls()() */
            ET_RegisterA6, base,
            TAG_DONE);

        printf("Scale: %lu, calls: %lu\n", (unsigned long)product, (unsigned long)calls);
        rc = (product == 42) ? RETURN_OK : RETURN_ERROR;
    }
    else
        printf("no 68k functions: jump table has %u bytes\n", (unsigned)base->lib_NegSize);

    IExec->CloseLibrary(base);
    return rc;
}
```

Compiles; not run. The method is the one that reached `FindTask()` through offset −294 of the exec base in the [experiments of the Petunia article](petunia_68k.md#from-native-to-68k-emulatetags). Expected output: `Scale: 42, calls: 1`. That a library without `CLT_Vector68K` has a jump table of 24 bytes, the four standard slots, is from the autodoc; the test of `lib_NegSize` rests on it.[^negsize]

## What the 68k Client Sees

| The client | Gets |
|---|---|
| calls `OpenLibrary("kbdemo.library", 2)` through the 68k table of exec | the same base as a native opener; there is one `struct Library` |
| reads `lib_Version`, `lib_Revision`, `lib_OpenCnt`, `lib_IdString` | the real fields: `struct Library` has the 68k layout in the SDK headers, so the offsets are those of 3.x |
| reads private data behind `struct Library` | whatever your base has there. An old client that knew the 3.x base layout needs that layout kept, with 2-byte packing |
| calls a slot beyond the table | undefined, as in 3.x |
| patches a slot with `SetFunction()` | changes what 68k callers reach. Native callers go through the interface and never see it, see [What Replaces a SetFunction() Patch](../03_exec/patching_system_functions.md#what-replaces-a-setfunction-patch) |

## A Device

A device differs in the standard slots only. Open takes the request in `a1`, the unit in `d0` and the flags in `d1`; Close takes the request in `a1`; after Expunge and Reserved follow BeginIO at −30 and AbortIO at −36, each with the request in `a1`. Open, Close, BeginIO and AbortIO call the manager interface, which for a device is a `struct DeviceManagerInterface`; Expunge and Reserved return 0 as in a library. The SDK has them in `Documentation/Tools/FDTrans/devStdVec.c`. A device that 68k programs open with `OpenDevice()` and drive with `DoIO()` may not need its own table at all, because those calls go through exec; whether exec then requires the six slots was not tested here. The skeleton of this base, [Exec Device Skeleton](../14_driver_development/exec_device_skeleton.md), has no 68k table.

## Generating the Table

For a library with many functions the SDK generates the stubs. FDTrans reads the SFD file of the old library and writes the file with stubs, records and `VecTable68K[]`; IDLTool turns the XML description that FDTrans can also write into the interface headers.[^tools]

| Tool | Input | Output |
|---|---|---|
| `fdtrans -x name_lib.sfd` | SFD file | XML description for IDLTool |
| FDTrans, stub mode | SFD file | 68k → PowerPC stubs with the table, as in `charset_68k.c` |
| `fdtrans -s name_lib.sfd` | SFD file | the other direction: glue (`LIBS:name.l.main`) that lets native programs call a **68k** library |

Both tools run on AmigaOS and are not in the cross compiler image; they were not run for this article. The option that selects the stub mode is not named in the files of the SDK that we read. For the opposite direction, native programs that call a library that stays 68k, see [Foreign Interfaces](../03_exec/libraries_and_interfaces.md#foreign-interfaces-native-calls-into-68k-libraries).

## When to Do This, and When Not

| Situation | Advice |
|---|---|
| Ported 3.x library with 68k clients that nobody rebuilds | add the table, keep every offset |
| Ported 3.x library whose clients are all rebuilt | no table; `CLT_NoLegacyIFace` |
| New library | no table |
| Library that stays 68k | nothing to do here; native callers need glue code instead |
| One native callback that 68k code calls with `jsr` | a single record, see [Native Code That 68k Code Calls Directly](petunia_68k.md#native-code-that-68k-code-calls-directly) |

Each call through the table crosses from the emulator into native code and back. The cost of a crossing was not measured.

## Pitfalls

### 1. "Both Tags": CLT_NoLegacyIFace Left In

```c fragment
/* Wrong: copied from a library without a table. */
{ CLT_Vector68K,     (uint32)vectors_68k },
{ CLT_NoLegacyIFace, TRUE },
```

The tag says that no interface serves old callers, and the stubs read exactly that interface from `MainIFace`. Remove the tag. What exec stores in `MainIFace` when both are given was not tested; the SDK example uses one or the other, never both.

### 2. "The Index Is the Constant": Byte Offsets Used as Indexes

```c fragment
/* Wrong: REG68K_A6 is 56, a byte offset. This reads longword 56. */
struct Library *base = (struct Library *)regs[REG68K_A6];
/* Right. */
struct Library *base = (struct Library *)regs[REG68K_A6 / 4];
```

The header warns about this in a comment: "watch out byteoffsets!"

### 3. "A Few Slots Saved": Closing a Gap

The old library had a private function at −42, and the new table leaves it out. Every function behind it moves up by six bytes, and an old client that calls −48 now reaches the wrong function with the wrong registers. Fill the slot with a record whose stub returns 0.

### 4. "The Stub Does the Work"

A stub that implements the function itself gives 68k and native callers two implementations that drift apart. Keep stubs to register copying, and put the work into the method.

## Unknown or Not Tested

- Whether the library above runs as written: it compiles and follows the SDK example.
- Whether the emulator copies changed entries of `regs[]` other than `d0` back to the 68k registers.
- Whether a record may lie in memory allocated at run time, and which memory type it then needs. The SDK examples use constant data of the module.
- The cost of one call through the table.

## References

- SDK 54.25: `exec/exectags.h` (`CLT_Vector68K`, `CLT_Legacy`, `CLT_NoLegacyIFace`), `exec/emulation.h`, `exec/libraries.h`
- SDK 54.25 autodocs: `exec.doc` (`CreateLibrary`, `MakeFunctions`, `Emulate`)
- SDK 54.25: `Examples/Locale/Charsets/charset_68k.c`, `charsetdriver.c` and `makefile.ppc`; `Documentation/Tools/FDTrans/` (`FDTrans.readme`, `libStdVec.c`, `devStdVec.c`, `CloningGlueCode.doc`)

## See Also

- [Writing a Library](writing_a_library.md)
- [68k Code and Petunia](petunia_68k.md)
- [PowerPC ABI](ppc_abi.md)
- [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md)
- [Exec Device Skeleton](../14_driver_development/exec_device_skeleton.md)

[^discouraged]: `exec.doc/CreateLibrary`, tag `CLT_Vector68K`.
[^format]: `exec.doc/CreateLibrary` for the hand-over to `MakeFunctions()`, `exec.doc/MakeFunctions` for absolute pointers and the end mark. The order of the entries, with Open first and the first own function fifth, is that of `VecTable68K[]` in the SDK example `charset_68k.c`; the offsets are those of a 3.x library. That an entry points to a record and not to code is from the same example.
[^legacy]: `exec.doc/CreateLibrary`, tag `CLT_Legacy`; the comment of the field in `exec/libraries.h`. That `MainIFace` holds the interface named by the tag is our conclusion from the two.
[^nolegacy]: `exec.doc/CreateLibrary`. The SDK example `charsetdriver.c` gives `CLT_Vector68K` when it is built with the table, and `CLT_NoLegacyIFace` when it is built without.
[^source]: Stub pattern: `Examples/Locale/Charsets/charset_68k.c` and `Documentation/Tools/FDTrans/libStdVec.c` of the SDK. Compiled and linked with GCC 11.5.0. In the linked file `stub_Scale` consists of the same instructions as the stub of elf.library 53.27 shown in the Petunia article: `a6` from offset 56 of the register block, `lib_PosSize` from offset 18 of the base, `MainIFace` from offset 32 behind it, then a jump through the method pointer. A record is 10 bytes (`sizeof(struct EmuTrap)`).
[^negsize]: `exec.doc/CreateLibrary`: without the tag "no 68k compatible jump table is generated, except for the default vectors Open, Close, Expunged, and the Reserved vector". Whether `lib_NegSize` is then exactly 24 was not read back for this article; [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md#foreign-interfaces-native-calls-into-68k-libraries) reports 24 bytes for such a library.
[^tools]: `Documentation/Tools/FDTrans/FDTrans.readme` and `CloningGlueCode.doc`, `Documentation/Tools/IDLTool/IDLTool.readme`; the header comment of `charset_68k.c` names FDTrans as its generator.
