[← Home](../README.md) · [Overview](README.md)

# AmigaOS 4 for 3.x Programmers — Replacements, Porting Steps, Pitfalls

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 Final Edition, SDK 54.25

## Overview

AmigaOS 4 keeps the libraries, the function names and most of the ideas of AmigaOS 3.x, but it runs on the PowerPC instead of the 68k. A native program is therefore compiled again, calls the system through *interfaces* (tables of function pointers) instead of negative offsets, and no longer reaches the custom chips. This guide shows a programmer who knows AmigaOS 3.x and C what changes and what replaces it, and leads through a port in seven steps.

The first step is often easy. [Nine out of ten functions of 3.1](../15_references/os3_api_coverage.md) still exist under their old names, and a clean program in C may need few changes to build.

The surprises come when it runs: a loop that has always read its files correctly never comes to an end. That loop compares a `char` with `EOF`. Plain `char` is unsigned here, so it can never be −1.[^char] The compiler had no reason to complain, and this is typical. What breaks a port is hardly ever a missing function. It is a callback that is called directly, a pointer handed to hardware, a file size that stops at two gigabytes, a chip register that is not there. The steps go through these places in the order in which you will want to fix them.

If AmigaOS itself is new to you, begin with [ExecSG Overview](../03_exec/execsg_overview.md) and [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md) instead.

### Prerequisites

- Source code that builds with a C compiler for 3.x, preferably without warnings
- The SDK for AmigaOS 4, native or as a cross compiler with `ppc-amigaos-gcc`: [Cross Compiling](../12_toolchain/cross_compiling.md)
- For testing: any AmigaOS 4 system, and its serial or debug output, see [Kernel Debug Output](../13_diagnostics/kernel_debug_output.md)

## Does the Program Need a Port?

Perhaps not. 68k programs run next to native ones, translated at run time by [Petunia](../04_executables/petunia_68k.md), and call the same libraries through the old jump tables. The system relies on this itself: ARexx and the `AUDIO:` handler of 4.1 FE are still 68k code.[^m68k] A port is worth the work for speed, for memory beyond the old limits, or for the newer interfaces.

```mermaid
flowchart TB
    A{"Touches custom chips, or boots by itself?"}
    A -->|"yes"| U["Keep it: UAE, or replace the hardware layer"]
    A -->|"no"| B{"Fast enough in emulation?"}
    B -->|"yes"| P["Keep the 68k binary: Petunia runs it as a normal process"]
    B -->|"no, or it needs OS 4 features"| C{"Language?"}
    C -->|"C or C++"| D["Recompile: this guide"]
    C -->|"68k assembly"| E["Rewrite the assembly parts in C first"]
    P --> F{"Is it a plug-in or patch for native programs?"}
    F -->|"yes"| D
```

You cannot do it by halves within one executable. A program is an ELF file for the PowerPC or a HUNK file for the 68k, and the border between the two lies at library calls, hooks and `EmulateTags()`.

The picture shows where the two kinds of code meet:

```mermaid
flowchart TB
    MC["68k code:<br/>HUNK file, translated by Petunia"]
    NC["Native program:<br/>ELF file, PowerPC code"]
    SF["SetFunction() patch"]
    subgraph LIB["Library"]
        JT["Jump table,<br/>negative offsets"]
        IF["Interface,<br/>IExec->..."]
        FN["Library function"]
        JT --> FN
        IF --> FN
    end
    MC -->|"call through the library base"| JT
    NC -->|"method call"| IF
    SF -.->|"changes only"| JT
    FN -->|"CallHookPkt()"| HK["Hook of either kind:<br/>68k or PowerPC code"]
    NC -->|"EmulateTags()"| MC
```

*Both programs reach the same library function, through different tables. A `SetFunction()` patch changes the jump table only, which is why native programs do not see it.*

## What Changes

The smallest visible change is the library call. This is the same call on both systems:

```c fragment
buffer = AllocVec(size, MEMF_PUBLIC | MEMF_CLEAR);          /* 3.x */

buffer = IExec->AllocVecTags(size,                          /* OS 4 */
    AVT_Type,           MEMF_SHARED,
    AVT_ClearWithValue, 0,
    TAG_DONE);
```

`IExec` is the interface of exec.library, and the function is a member of it. The options became tags.

Most of the changes have one of two causes. Code now has two instruction sets, so everything that pointed directly at a function goes through the system. And hardware is out of reach: addresses are virtual, bitmaps live on a graphics card, the custom chips are gone.

| 3.x habit | On AmigaOS 4 | Replacement | Details |
|---|---|---|---|
| `SysBase` in `A6`, negative offsets | library functions are methods of an interface | `IExec->`, `GetInterface()` | [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md) |
| Register arguments, `__asm`, `__saveds` | the PowerPC ABI passes arguments in r3–r10 | plain C functions | [PowerPC ABI](../04_executables/ppc_abi.md) |
| HUNK files, overlays | ELF, shared objects | relink | [ELF Executables](../04_executables/elf_executables.md) |
| `MEMF_CHIP`, `MEMF_FAST` | accepted by `AllocMem()`, without meaning; only on Classic Amigas `MEMF_CHIP` still gives chip memory | `AllocVecTags()` with `MEMF_SHARED` or `MEMF_PRIVATE` | [Memory](../03_exec/memory.md) |
| Pointer = bus address | pages are mapped anywhere | `StartDMA()`, `GetDMAList()` | [PCI Drivers](../14_driver_development/pci_drivers.md) |
| `CreateMsgPort()`, `CreateIORequest()` | deprecated, still work | `AllocSysObjectTags()` | [below](#step-3-memory-and-exec-objects) |
| `MakeLibrary()`, jump tables | 68k libraries only | `CreateLibrary()` | [Writing a Library](../04_executables/writing_a_library.md) |
| `SetFunction()` patches | native programs do not see them | hooks, notification; `SetMethod()` for debuggers | [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md) |
| `Examine()`, `ExNext()`, `Seek()` | renamed to `OBSOLETE…` | `ExamineDir()`, 64-bit calls | [below](#step-5-dos) |
| Planar bitmaps, `Planes[]` | bitmaps are opaque, often in video memory | `LockBitMapTags()`, `BltBitMapTags()` | [Graphics Evolution](../06_graphics/graphics_evolution.md) |
| Copper, blitter, sprites | calls exist, nothing behind them | `CompositeTags()`, 3D interfaces | [Compositing](../06_graphics/compositing.md) |
| `audio.device`, four channels | a wrapper around AHI (53.3); on Classic it still programs Paula (53.2) | `ahi.device` | [Sound](../09_devices/ahi_audio.md) |
| `trackdisk.device`, `scsi.device` | other names, same commands | ask the DOS list | [Device Model](../09_devices/device_model.md) |
| `gameport.device`, CIA and potgo resources | absent on an X5000 | AmigaInput, `timer.device` | [API Coverage](../15_references/os3_api_coverage.md) |

The rows about chip memory, custom chips, `audio.device`, `trackdisk.device`, `scsi.device` and `gameport.device` describe machines designed for PowerPC. A Classic Amiga with a PowerPC card still has this hardware and these devices, and the Pegasos II has a `gameport.device`; see [Classic and Native](classic_and_native.md).

## Step 1: Get It to Compile

Build with all warnings on:

```sh
ppc-amigaos-gcc -mcrt=newlib -std=gnu99 -O2 -Wall -Wextra -o prog prog.c -lauto
```

`#include <proto/dos.h>` stays as it is. Prototype headers in `clib/` and compiler-specific pragma files are no longer needed.

For the library calls you have a choice. Define `__USE_INLINE__` before the `proto` headers, and `AllocVec(…)` remains in the source and turns into an interface call. Or write `IExec->AllocVec(…)`, which names the interface, avoids clashes with your own function names, and makes the later steps easy to search for. The first gets you started; use the second for code that will live on.

A library base alone is not enough any more. Each `OpenLibrary()` needs a `GetInterface()`, and each `CloseLibrary()` a `DropInterface()` before it. The linker option `-lauto` does this for the usual libraries.

Old DOS code compiles with `#include <dos/obsolete.h>`. The header defines the old names of 16 renamed functions and many structure fields, and maps 12 old calls, among them `Examine()`, `ExNext()`, `Seek()` and `Execute()`, to their `OBSOLETE…` versions.[^obsolete] You get deprecation warnings, and you keep the old limits. Treat it as a first step, not as the port.

Last, look at your characters. With an unsigned `char`, `char c = getc(f); if (c == EOF)` never ends, and `-1` in a `char` table becomes 255. Write `int8` or `signed char`. If you suspect more such places, compile once with `-fsigned-char` and see whether a bug disappears.

## Step 2: Remove the Hardware

Search for `0xDFF`, `custom.`, `ciaa`, `Disable()` and assembly files. For each hit, decide which system function replaces it, and do not trust a library call only because it links. Several of them are still there with nothing behind them:

| Call | Without custom chips |
|---|---|
| `WaitBlit()`, `OwnBlitter()` | return at once |
| `VBeamPos()` | a counter that adds one per call: `0 1 2 3 4 5` |
| `GetSprite()` | returns a number, shows nothing |
| `CMove()`, `CWait()` | fill a copper list that is never executed |
| `SetSR()`, `GetCC()` | raise an alert and return 0 |

A loop that waits for a raster line with `VBeamPos()` therefore ends, but after no particular time.[^stubs] Replace timing loops with `timer.device`, and frame synchronization with `WaitTOF()`. For double buffering in a window, see [Acceleration](../06_graphics/acceleration.md).

Do not read `GfxBase->ChipRevBits0` to find out whether there are custom chips: it was `0x1F`, a full set, on a machine without any. Call `IExpansion->GetMachineInfoTags()` with `GMIT_Extensions` and search the string for `classic.customchips`, as `audio.device` does. An X5000 answers `bus.pci bus.pcie`.[^chips]

## Step 3: Memory and exec Objects

| 3.x | OS 4 |
|---|---|
| `AllocMem(n, MEMF_PUBLIC)` … `FreeMem(p, n)` | `AllocVecTags(n, AVT_Type, MEMF_SHARED, TAG_DONE)` … `FreeVec(p)` |
| `MEMF_CLEAR` | `AVT_ClearWithValue, 0` |
| `MEMF_CHIP` for a DMA buffer | `AVT_Contiguous, TRUE`, `AVT_Lock, TRUE`, then `StartDMA()` |
| `CreatePool()` | `AllocSysObjectTags(ASOT_MEMPOOL, …)` |
| `CreateMsgPort()` | `AllocSysObjectTags(ASOT_PORT, TAG_DONE)` |
| `CreateIORequest(port, size)` | `AllocSysObjectTags(ASOT_IOREQUEST, ASOIOR_Size, size, ASOIOR_ReplyPort, port, TAG_DONE)` |
| `InitSemaphore()` on your own structure | `AllocSysObjectTags(ASOT_SEMAPHORE, …)`, or `ASOT_MUTEX` if you need no shared locking |
| `StackSwap()` | `NewStackRunTags()` |

The old calls run, and the compiler reports them as deprecated. You need not change them all at once. Change them where the *type* of memory matters: messages and structures that other tasks see need `MEMF_SHARED`.

Two reflexes have to go. `MEMF_ANY` is not a valid `AVT_Type`, and the allocation returns `NULL` ([Memory](../03_exec/memory.md)). And code that a program writes into its own buffer, such as a JIT compiler or a patch stub, needs `MEMF_EXECUTABLE` and a cache clear.

Multitasking keeps its rules, so `Forbid()` still works. It is a weak design all the same, because it stops every other task and does not survive a `Wait()`. Use a mutex or a semaphore for your own data.

## Step 4: Callbacks

A pointer to code can now mean two processors, so every callback goes through a function that checks:

```c fragment
result = hook->h_Entry(hook, object, message);              /* wrong: may be 68k code */
result = IUtility->CallHookPkt(hook, object, message);      /* right */
```

Your own hook functions become plain C functions with the signature `uint32 f(struct Hook *, APTR object, APTR message)`. Note the order: on the 68k the message was in `A1` and the object in `A2`, and many programs listed the parameters in register order.

Interrupt code changes in the same way. A server gets `(struct ExceptionContext *, struct ExecBase *, APTR data)`, a software interrupt `(int32, struct ExecBase *, APTR data)`.[^servers] Code that took its data from `A1` must take the third argument.

Functions with variable arguments that pass a tag list on need the attribute `VARARGS68K` and `va_startlinear()`, because on the PowerPC the arguments of `...` do not lie side by side in memory. [PowerPC ABI](../04_executables/ppc_abi.md) has a tested example.

## Step 5: DOS

The old calls stop at 2 GB and at names of 107 characters. The following program lists a directory with sizes, as thousands of 3.x programs do with `Lock()`, `Examine()` and `ExNext()`.[^example]

```c
#include <dos/dos.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct Entry
{
    struct Entry *next;
    uint64        size;                      /* 3.x: LONG, wrong from 2 GB on */
    BOOL          is_dir;
    char          name[];                    /* 3.x: char[108] */
};

static void *new_shared(uint32 bytes)
{
    return IExec->AllocVecTags(bytes, AVT_Type, MEMF_SHARED,
                               AVT_ClearWithValue, 0, TAG_DONE);
}

static BOOL scan(CONST_STRPTR path, struct Entry **list)
{
    struct ExamineData *ed;
    int32 err = ERROR_NO_FREE_STORE;
    APTR ctx = IDOS->ObtainDirContextTags(
        EX_StringNameInput, path,
        EX_DataFields,      EXF_TYPE | EXF_SIZE | EXF_NAME,
        TAG_DONE);

    if (ctx == NULL)
        return FALSE;
    while ((ed = IDOS->ExamineDir(ctx)) != NULL)
    {
        size_t len = strlen(ed->Name) + 1;
        struct Entry *e = new_shared(sizeof(*e) + len);

        if (e == NULL)
            break;
        memcpy(e->name, ed->Name, len);      /* ed belongs to the context */
        e->is_dir = EXD_IS_DIRECTORY(ed);
        e->size   = EXD_IS_FILE(ed) ? ed->FileSize : 0;
        e->next   = *list;
        *list     = e;
    }
    if (ed == NULL)
        err = IDOS->IoErr();                 /* read it before the next DOS call */
    IDOS->ReleaseDirContext(ctx);
    if (err == ERROR_NO_MORE_ENTRIES)
        return TRUE;
    IDOS->SetIoErr(err);                     /* for PrintFault() in the caller */
    return FALSE;
}

int main(int argc, char **argv)
{
    CONST_STRPTR path = argc > 1 ? argv[1] : "SYS:";
    struct Entry *list = NULL, *next;
    uint64 total = 0;
    int rc = RETURN_OK;

    if (!scan(path, &list))
    {
        IDOS->PrintFault(IDOS->IoErr(), path);
        rc = RETURN_ERROR;
    }
    for (struct Entry *e = list; e != NULL; e = next)
    {
        next = e->next;
        if (e->is_dir)
            printf("%-30s   (dir)\n", e->name);
        else
            printf("%-30s %7llu\n", e->name, e->size);
        total += e->size;
        IExec->FreeVec(e);
    }
    printf("%llu bytes in files\n", total);
    return rc;
}
```

The directory context replaces the `Lock()`, the `FileInfoBlock` and its alignment to four bytes. `EX_DataFields` names the fields that the program needs, and a file system may skip the rest. The `ExamineData` belongs to the context and is freed with it, which is why the name is copied. The trap is at the end of the loop: success and failure both look like `NULL`, and only `IoErr()` tells the end of the directory from an error.

The other DOS changes in short:

| 3.x | OS 4 |
|---|---|
| `Seek(fh, 0, OFFSET_END); Seek(fh, 0, OFFSET_BEGINNING)` for the size | `GetFileSize(fh)`, −1 on error |
| `Seek(fh, pos, OFFSET_BEGINNING)` | `ChangeFilePosition(fh, pos, OFFSET_BEGINNING)`, returns a truth value, not the old position |
| `CreateProc()` | `CreateNewProcTags()` |
| `Execute()` | `SystemTags()` |
| `CurrentDir(lock)` | `SetCurrentDir(lock)` |

## Step 6: Graphics and Input

Programs that use Intuition, layers and `RastPort` drawing work without change: all 124 functions of intuition.library and all 163 of graphics.library in 3.1 exist. Problems start where a program looks into a bitmap.

A screen on a graphics card has 8, 16 or 32 bits per pixel, always chunky, and its bitmap structure does not say so. We looked at the one of a 32-bit Workbench screen. `Planes[0]` pointed to `0x80004000`, with 5120 bytes per row. The field `Depth` said 8, `GetBitMapAttr()` with `BMA_DEPTH` said 24, and there were neither 8 nor 24 planes but one chunky area.[^bitmap] Code that walks `Planes[]` up to `Depth` reads wild pointers.

So draw through `WritePixelArray()` or `BltBitMapTags()`. If the CPU must write pixels itself, put `LockBitMapTags()` around it, as [Framebuffers and Video Memory](../06_graphics/framebuffers_and_vram.md) describes. Pens still work, but `SetRPAttrs()` and `RectFillColor()` accept true colors directly. And do not read the screen to find out what is in a window: windows may be drawn into their own memory and combined later by the compositor.

## Step 7: Devices and Time

Check every `OpenDevice()`. In 3.x some of them could hardly fail, so the check is often missing. On an X5000 `gameport.device` does not open, and neither do `parallel`, `trackdisk`, `scsi`, `cd` and `narrator`.

The E-clock is no longer 709 kHz. It runs at 25 MHz on an X5000 and at 1150 MHz on a Sam460ex, both measured under emulation, so use the value that `ReadEClock()` returns and never a constant. The difference of two time stamps needs care too. In 32 bits it overflows after 172 seconds on the X5000 instead of 100 minutes, and after 3.7 seconds on the Sam460ex. Subtract all 64 bits.[^devices]

Delays by counting loops are wrong everywhere: the processor became faster, the timer did not. Byte order, at last, is no problem. The CPU is big-endian like the 68k, so files need no conversion; only PCI devices are little-endian.

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| Crash with the program counter in data or at an odd address | a hook or library function called through a 68k-style pointer, or a method beyond the end of an older interface |
| Data access exception at a small address (DAR below about `0x1000`) in your own code | interface pointer never obtained, or `-lauto` does not know the library. `IGadTools->FreeGadgets()` through a `NULL` interface gave DAR `0x54`, the offset of the method |
| Loop that reads a file never ends | `char` compared with `EOF` or −1 |
| Tag lists passed through a wrapper arrive as garbage | missing `VARARGS68K` |
| Allocation returns `NULL` with much memory free | `MEMF_ANY`, or combined flags, in `AVT_Type` |
| Alert during a call that used to work | an obsolete function such as `GetCC()`, or a slot that this version does not implement |
| A structure read from disk is shifted | own structure: the compiler aligns `uint32` to 4 bytes; the system headers use 2-byte packing for the old structures, your code does not |
| Works, but the other program does not see my patch | `SetFunction()` |

## Best Practices

1. Build with `-Wall -Wextra` and read every warning before the first start.
2. Get the program running with the old calls first, then replace them one library at a time.
3. Write `IExec->` and `IDOS->` in code that will live on; keep `__USE_INLINE__` for the first build.
4. Call every hook through `CallHookPkt()`.
5. Create ports, I/O requests and semaphores with `AllocSysObjectTags()`.
6. Use the 64-bit file calls and `ExamineDir()` for everything that touches files.
7. Draw through graphics.library, never into `Planes[]`.
8. Ask for the version of a library before you call a function that is newer than your oldest target.
9. Test on more than one system: an old and a new update, and if possible a Classic and a native machine.

## Pitfalls

### Keeping the Old Interface "for Now"

```c fragment
struct Library *GadToolsBase;
struct GadToolsIFace *IGadTools;

GadToolsBase = IExec->OpenLibrary("gadtools.library", 39);
IGadTools->FreeGadgets(list);             /* wrong: IGadTools was never set */
```

A base without an interface compiles and links, once the program defines both variables. The call reads the method pointer at a small offset from address 0, which is not mapped, and the task is suspended. Obtain the interface and check it, or link with `-lauto` and open nothing by hand:

```c fragment
GadToolsBase = IExec->OpenLibrary("gadtools.library", 53);
if (GadToolsBase != NULL)
    IGadTools = (struct GadToolsIFace *)
        IExec->GetInterface(GadToolsBase, "main", 1, NULL);
if (IGadTools != NULL)
    IGadTools->FreeGadgets(list);         /* right */
```

### Porting the Workaround

Many 3.x programs contain code for small or old systems: double buffering with `ChangeScreenBuffer()` for chip memory, own memory managers, own font caches, a `Forbid()` around each list. Port the purpose, not the workaround. The new system calls are usually shorter than the old code.

```c fragment
IExec->Forbid();                          /* works, but stops every other task */
IExec->AddTail(&list, node);
IExec->Permit();

IExec->MutexObtain(listMutex);            /* better: only users of the list wait */
IExec->AddTail(&list, node);
IExec->MutexRelease(listMutex);
```

### Testing Only on One Version

The SDK is newer than many installed systems. A program that calls `IDOS->HexToLongLong()` builds with SDK 54.25, but in FE Update 1 (dos 53.158) and FE Update 2 (54.112) the interface ends before that method, and the call would jump to whatever follows the table. Only 54.136 of FE Update 3 has it.[^slots] Ask for the version in which a function appeared, and compare `Data.PositiveSize` when in doubt. [Versions](os_versions.md#asking-at-run-time) has a complete example.

```c fragment
if (LIB_IS_AT_LEAST(DOSBase, 54, 134))    /* the autodoc says V54.134 */
    IDOS->HexToLongLong(text, &value);
```

### Expecting 3.2

AmigaOS 3.2 (2021) is not an ancestor of AmigaOS 4; it was developed after the two lines had split. What they share by name is listed in [API Coverage](../15_references/os3_api_coverage.md), together with the few 3.2 functions that OS 4 lacks.

## Old and New Compared

| Subject | AmigaOS 3.x | AmigaOS 4 | Linux |
|---|---|---|---|
| Processor, byte order | 68k, big-endian | PowerPC, big-endian | depends on the processor; x86 is little-endian |
| Program file | HUNK | ELF | ELF |
| Library call | jump at a negative offset of the base | method of an interface | function linked by name |
| Address space | one for all programs | one for all programs, but virtual | one for each process |
| 68k programs | run directly | run in emulation | run directly on a 68k machine, elsewhere through an emulator |
| Shared data | pointer in a message | pointer in a message | pipe, socket or shared memory |

The comparison with Linux ends at protection:[^compare] AmigaOS 4 uses the MMU for virtual memory and access rights, but it does not separate one program from another ([ExecSG Overview](../03_exec/execsg_overview.md)).

## FAQ

**Must I port at all?** Not if the 68k program is fast enough and leaves the hardware alone: see [Does the Program Need a Port?](#does-the-program-need-a-port).

**Can one source serve both systems?** Yes. Start with `__USE_INLINE__`, which keeps the old spelling of the calls, and put the parts that differ under `#ifdef __amigaos4__`.

**Do I have to convert my data files?** No. Both processors are big-endian. Only structures that the compiler lays out differently need attention, see [Troubleshooting](#troubleshooting).

**Can a native program use 68k code?** Yes, through the system: hooks with `CallHookPkt()`, other functions with `EmulateTags()`, see [Petunia](../04_executables/petunia_68k.md). Some 68k libraries have an interface supplied by a separate file, see [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md).

## References

- SDK 54.25: `dos/obsolete.h`, `dos/dos.h`, `interfaces/exec.h`, `interfaces/dos.h`, `exec/exectags.h`, `expansion/expansion.h`
- AutoDocs: `exec.doc`, `dos.doc`, `dos.obsolete.doc`, `utility.doc/CallHookPkt`, `graphics.doc`
- AmigaOS 3.x background: [amiga-bootcamp](https://github.com/alfishe/amiga-bootcamp)

## See Also

- [AmigaOS 3.x API Coverage in OS 4](../15_references/os3_api_coverage.md)
- [ExecSG Overview](../03_exec/execsg_overview.md)
- [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md)
- [Driver Models by Device Class](../14_driver_development/driver_models.md)

[^char]: `ppc-amigaos-gcc` 11.5.0 defines `__CHAR_UNSIGNED__`.
[^m68k]: File headers of the two components on an installed 4.1 FE.
[^obsolete]: `dos/obsolete.h` of SDK 54.25, checked with the compiler.
[^stubs]: Disassembly of graphics 54.226 and exec 53.89, and test programs on the emulated X5000.
[^chips]: `expansion.doc/GetMachineInfo`; the use in `audio.device` was read in the disassembly of version 53.3. `ChipRevBits0` and the string `bus.pci bus.pcie` were read on the emulated X5000.
[^servers]: `exec.doc/AddIntServer` and `exec.doc/Cause`.
[^example]: The program was run on the emulated X5000 (dos 53.158) with `S:` as argument.
[^bitmap]: Emulated X5000, graphics 54.226.
[^devices]: Emulated X5000 with exec 53.89, where `ex_EClockFrequency` read 25000000, and emulated Sam460ex. The DAR in the table under Troubleshooting was seen on the X5000 too.
[^slots]: Size of the interface, read in the running systems of all three updates.
[^compare]: AmigaOS 3.x: [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2), `dos/doshunks.h`, `exec.doc/MakeLibrary`, and the ROM Kernel Reference Manual on [library calls](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node0012.html). Linux: [byteorder(3)](https://man7.org/linux/man-pages/man3/byteorder.3.html), [elf(5)](https://man7.org/linux/man-pages/man5/elf.5.html), [dlsym(3)](https://man7.org/linux/man-pages/man3/dlsym.3.html), [virtual memory](https://docs.kernel.org/admin-guide/mm/concepts.html), [fork(2)](https://man7.org/linux/man-pages/man2/fork.2.html), [Linux/m68k](https://docs.kernel.org/arch/m68k/kernel-options.html), [foreign binaries](https://docs.kernel.org/admin-guide/binfmt-misc.html), [pipe(7)](https://man7.org/linux/man-pages/man7/pipe.7.html), [unix(7)](https://man7.org/linux/man-pages/man7/unix.7.html), [shm_overview(7)](https://man7.org/linux/man-pages/man7/shm_overview.7.html).
