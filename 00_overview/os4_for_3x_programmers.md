[← Home](../README.md) · [Overview](README.md)

# AmigaOS 4 for 3.x Programmers

> **Type**: guide
> **Applies to**: AmigaOS 4.1 Final Edition, SDK 54.25; measured on the emulated X5000 (exec 53.89, dos 53.158, graphics 54.226)

## Overview

A clean 3.x program written in C compiles for AmigaOS 4 with few changes. That is the misleading part. [Nine out of ten functions of 3.1](../15_references/os3_api_coverage.md) still exist under their old name, so the compiler finds little to complain about. The trouble is in what no function list shows: a plain `char` that has become unsigned, a callback that is called directly, a pointer handed to hardware, a two-gigabyte limit, a chip register that is not there.

This guide is a map for the way from 3.x to 4.x. It tells which programs need no port, what breaks, in which order to fix it, and which article explains each replacement. It assumes that you know AmigaOS 3.x and C.

### Prerequisites

- Source code that builds with a C compiler for 3.x, preferably without warnings
- The SDK for AmigaOS 4, native or as a cross compiler with `ppc-amigaos-gcc`
- For testing: any AmigaOS 4 system, and its serial or debug output

## Does the Program Need a Port?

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

68k programs run next to native ones, translated at run time by [Petunia](../04_executables/petunia_68k.md). They call the same libraries through the old jump tables. The system itself still uses this: ARexx and the `AUDIO:` handler of 4.1 FE are 68k code `[RE: file headers]`. A port is worth the work for speed, for memory beyond the old limits, or for the newer interfaces.

There is no way to mix both kinds in one executable. A program is an ELF file for the PowerPC or a HUNK file for the 68k. The border lies at library calls, hooks and `EmulateTags()`.

## What Breaks, at a Glance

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

The rows about chip memory, custom chips, `audio.device`, `trackdisk.device`, `scsi.device` and `gameport.device` describe native machines. A Classic Amiga with a PowerPC card still has this hardware and these devices, and the Pegasos II has a `gameport.device` `[Live]`: see [Classic and Native](classic_and_native.md).

## Step 1: Get It to Compile

Build with all warnings on:

```sh
ppc-amigaos-gcc -mcrt=newlib -std=gnu99 -O2 -Wall -Wextra -o prog prog.c -lauto
```

- **Includes.** `#include <proto/dos.h>` stays. Prototype headers in `clib/` and compiler-specific pragma files are not needed.
- **Library calls.** Two ways lead to native calls. Defining `__USE_INLINE__` before the `proto` headers keeps `AllocVec(…)` as it is and turns it into an interface call. The clean way is to write `IExec->AllocVec(…)`, which names the interface, avoids clashes with your own function names, and makes the later steps easy to search for. Use the first to get started and the second for code that will live on.
- **Opening libraries.** A library base is no longer enough. Each `OpenLibrary()` needs a `GetInterface()`, and each `CloseLibrary()` a `DropInterface()` before it. The linker option `-lauto` does it for the usual libraries.
- **Old names in DOS.** `#include <dos/obsolete.h>` defines the old names of 16 renamed functions and many structure fields. It also maps 12 old calls, among them `Examine()`, `ExNext()`, `Seek()` and `Execute()`, to their `OBSOLETE…` versions. So old code compiles, with deprecation warnings, and keeps its old limits `[SDK dos/obsolete.h]`, checked with the compiler. Treat it as a first step, not as the port.
- **Signed characters.** Plain `char` is **unsigned** `[Live]`. `char c = getc(f); if (c == EOF)` never ends, and `-1` in a `char` table becomes 255. Write `int8` or `signed char`; compile once with `-fsigned-char` to see if a bug disappears.

## Step 2: Remove the Hardware

Search for `0xDFF`, `custom.`, `ciaa`, `Disable()` and assembly files. For each hit, decide which system function replaces it. Do not trust a library call only because it links:

| Call | Without custom chips |
|---|---|
| `WaitBlit()`, `OwnBlitter()` | return at once |
| `VBeamPos()` | a counter that adds one per call; measured `0 1 2 3 4 5` |
| `GetSprite()` | returns a number, shows nothing |
| `CMove()`, `CWait()` | fill a copper list that is never executed |
| `SetSR()`, `GetCC()` | raise an alert and return 0 |

*`[RE: graphics 54.226, exec 53.89]`, `[Live]`*

So a loop that waits for a raster line with `VBeamPos()` ends, but after no particular time. Replace timing loops with `timer.device`, and frame synchronization with `WaitTOF()`. For double buffering in a window, see [Acceleration](../06_graphics/acceleration.md).

To ask whether custom chips exist, call `IExpansion->GetMachineInfoTags()` with `GMIT_Extensions` and search the string for `classic.customchips` `[AutoDoc expansion.doc/GetMachineInfo]`. audio.device does so `[RE: audio.device 53.3]`. The emulated X5000 returns `bus.pci bus.pcie` `[Live]`. Do not read `GfxBase->ChipRevBits0`: it was `0x1F` on a machine without any `[Live]`.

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

The old calls run, and the compiler reports them as deprecated. Change them where the *type* of memory matters: messages and structures that other tasks see need `MEMF_SHARED`.

Two reflexes to unlearn. `MEMF_ANY` is not a valid `AVT_Type`: the allocation returns `NULL` `[Live, see Memory]`. And code that a program writes into its own buffer, such as a JIT compiler or a patch stub, needs `MEMF_EXECUTABLE` and a cache clear.

Multitasking keeps its rules, so `Forbid()` still works. It is a weak design, because it stops every other task and does not survive a `Wait()`. Use a mutex or a semaphore for your own data.

## Step 4: Callbacks

A pointer to code can now mean two processors. So every callback goes through a function that checks:

```c fragment
result = hook->h_Entry(hook, object, message);              /* wrong: may be 68k code */
result = IUtility->CallHookPkt(hook, object, message);      /* right */
```

Your own hook functions become plain C functions with the signature `uint32 f(struct Hook *, APTR object, APTR message)`. Note the order: on the 68k the message was in `A1` and the object in `A2`, and many programs listed the parameters in register order.

Interrupt handlers and servers change too. A server gets `(struct ExceptionContext *, struct ExecBase *, APTR data)`, a software interrupt `(int32, struct ExecBase *, APTR data)` `[AutoDoc exec.doc/AddIntServer, Cause]`. Code that took its data from `A1` must take the third argument.

Functions with variable arguments that pass a tag list on need the attribute `VARARGS68K` and `va_startlinear()`: on the PowerPC the arguments of `...` do not lie side by side in memory. [PowerPC ABI](../04_executables/ppc_abi.md) has a tested example.

## Step 5: DOS

The old calls stop at 2 GB and at names of 107 characters. The following program lists a directory with sizes, as thousands of 3.x programs do with `Lock()`, `Examine()` and `ExNext()`. It was run on the emulated X5000 with `S:` as argument.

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

What changed against the 3.x version:

1. No `Lock()`, no `FileInfoBlock`, no alignment to four bytes: the context replaces them.
2. `EX_DataFields` names the fields the program needs. A file system may skip the rest.
3. Success and failure look alike, `NULL`. Only `IoErr()` tells the end of the directory from an error.
4. `ExamineData` belongs to the context and is freed with it.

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

- A screen on a graphics card has 8, 16 or 32 bits per pixel, always chunky. `Planes[0]` of the 32-bit Workbench screen's bitmap pointed to `0x80004000`, with 5120 bytes per row. The field `Depth` said 8, `GetBitMapAttr()` with `BMA_DEPTH` 24 `[Live]`: one chunky area, neither 8 nor 24 planes. Code that walks `Planes[]` up to `Depth` reads wild pointers.
- Draw through `WritePixelArray()` or `BltBitMapTags()`. If the CPU must write pixels itself, use `LockBitMapTags()` around it, as [Framebuffers and Video Memory](../06_graphics/framebuffers_and_vram.md) describes.
- Pens still work, but `SetRPAttrs()` and `RectFillColor()` accept true colors directly.
- Windows may be drawn into their own memory and combined later by the compositor. Reading the screen to find out what is in a window does not work reliably.

## Step 7: Devices and Time

- **Open and check.** `OpenDevice("gameport.device", …)` failed on the X5000, and so did `parallel`, `trackdisk`, `scsi`, `cd` and `narrator` `[Live]`. In 3.x these opens could hardly fail, so the check is often missing.
- **The E-clock is not 709 kHz.** `ex_EClockFrequency` read 25000000 on the emulated X5000 `[Live]`. Always use the value that `ReadEClock()` returns. A 32-bit difference overflows after 172 seconds instead of 100 minutes, and after 3.7 seconds on a Sam460ex, whose E-clock runs at 1150 MHz (emulated) `[Live]`. Subtract all 64 bits.
- **Faster processor, same timer.** Delays by counting loops are wrong everywhere.
- **Byte order.** The CPU is big-endian like the 68k, so files need no conversion. PCI devices are little-endian.

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| Crash with the program counter in data or at an odd address | a hook or library function called through a 68k-style pointer, or a method beyond the end of an older interface |
| Data access exception at a small address (DAR below about `0x1000`) in your own code | interface pointer never obtained, or `-lauto` does not know the library. `IGadTools->FreeGadgets()` through a `NULL` interface gave DAR `0x54`, the offset of the method `[Live]` |
| Loop that reads a file never ends | `char` compared with `EOF` or −1 |
| Tag lists passed through a wrapper arrive as garbage | missing `VARARGS68K` |
| Allocation returns `NULL` with much memory free | `MEMF_ANY`, or combined flags, in `AVT_Type` |
| Alert during a call that used to work | an obsolete function such as `GetCC()`, or a slot that this version does not implement |
| A structure read from disk is shifted | own structure: the compiler aligns `uint32` to 4 bytes; the system headers use 2-byte packing for the old structures, your code does not |
| Works, but the other program does not see my patch | `SetFunction()` |

## Pitfalls

### Keeping the Old Interface "for Now"

```c fragment
struct Library *GadToolsBase;
struct GadToolsIFace *IGadTools;

GadToolsBase = IExec->OpenLibrary("gadtools.library", 39);
IGadTools->FreeGadgets(list);             /* wrong: IGadTools was never set */
```

A base without an interface compiles and links, once the program defines both variables. The call reads the method pointer at a small offset from address 0, which is not mapped, and the task is suspended. Obtain the interface and check it, or link with `-lauto` and open nothing by hand.

### Porting the Workaround

Many 3.x programs contain code for small or old systems: double buffering with `ChangeScreenBuffer()` for chip memory, own memory managers, own font caches, a `Forbid()` around each list. Port the purpose, not the workaround. The new system calls are usually shorter than the old code.

### Testing Only on One Version

The SDK is newer than many installed systems. A program that calls `IDOS->HexToLongLong()` builds with SDK 54.25, but the interface of dos.library ends before that method in FE Update 1 (53.158) and FE Update 2 (54.112); 54.136 of FE Update 3 has it `[Live]`. The call would jump to whatever follows the table. Ask for the version in which the function appeared, and compare `Data.PositiveSize` when in doubt.

### Expecting 3.2

AmigaOS 3.2 (2021) is not an ancestor of AmigaOS 4; it was developed after the two lines had split. What they share by name is listed in [API Coverage](../15_references/os3_api_coverage.md), together with the few 3.2 functions that OS 4 lacks.

## References

- SDK 54.25: `dos/obsolete.h`, `dos/dos.h`, `interfaces/exec.h`, `interfaces/dos.h`, `exec/exectags.h`, `expansion/expansion.h`
- AutoDocs: `exec.doc`, `dos.doc`, `dos.obsolete.doc`, `utility.doc/CallHookPkt`, `graphics.doc`
- AmigaOS 3.x background: [amiga-bootcamp](https://github.com/alfishe/amiga-bootcamp)
- Live measurements: AmigaOS 4.1 FE on the emulated X5000

## See Also

- [AmigaOS 3.x API Coverage in OS 4](../15_references/os3_api_coverage.md)
- [ExecSG Overview](../03_exec/execsg_overview.md)
- [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md)
- [Driver Models by Device Class](../14_driver_development/driver_models.md)
