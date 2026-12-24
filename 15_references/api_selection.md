[← Home](../README.md) · [References](README.md)

# Which Call to Use — Old to New, Library by Library

> **Type**: reference
> **Applies to**: SDK 54.25; availability checked on AmigaOS 4.1 Final Edition Update 1 (exec 53.89, dos 53.158, graphics 54.226, intuition 54.26) on the emulated X5000

## Overview

This page answers one question: you know a call from AmigaOS 3.x, Picasso96 or an early OS 4 SDK; which call belongs in new code, and since which version does it exist? Each table is one library. Whether an old function still exists at all is counted in [API Coverage](os3_api_coverage.md), and the order of work in a port is described in [AmigaOS 4 for 3.x Programmers](../00_overview/os4_for_3x_programmers.md).

## How to Read the Tables

| Column | Meaning |
|---|---|
| **Old** | The call in existing sources. **Bold** marks calls that the header or autodoc calls deprecated or obsolete; the others work and are not discouraged by the documentation |
| **Use** | The recommended call. Variable-argument forms (`…Tags`) are shown; a form with a tag list exists for each |
| **Since** | Version of the library in which the *new* call appeared, as the autodoc gives it. "—" means that the autodoc names no version |

Every interface method in a "Use" column exists on the reference system, and no dos method among them leads to the "not implemented" routine. This was checked with a program that compared the offset of each method with `Data.PositiveSize`, looked for empty slots, and compared the dos slots with the address of the stub `[Live]`. It does not prove that each call works in each case. The exceptions, calls that the SDK declares but this system lacks, are in [Do Not Use Yet](#do-not-use-yet).

"Since" matters for programs that must run on older releases; [Versions](../00_overview/os_versions.md) maps library versions to releases.

## exec.library

| Old | Use | Since | Note |
|---|---|---|---|
| **`AllocMem()`**, **`AllocVec()`** | `AllocVecTags()` | V51 | Say `MEMF_PRIVATE` or `MEMF_SHARED`; `MEMF_ANY` is not a valid `AVT_Type`. See [Memory](../03_exec/memory.md) |
| **`FreeMem()`** | `FreeVec()` | V36 | No size argument. Only for memory from `AllocVec…()`, never for `AllocMem()` |
| **`AllocAbs()`** | `AllocNamedMemory()` for data shared by name | V51 | Only if the purpose was a well-known place. There is no replacement for a fixed address `[Inferred]` |
| **`AllocEntry()`** | `AllocTaskMemEntry()` | V51 | For memory that is freed with the task |
| **`CreatePool()`**, **`DeletePool()`** | `AllocSysObjectTags(ASOT_MEMPOOL, …)`, `FreeSysObject()` | V50 | `AllocVecPooled()` and `FreeVecPooled()` stay |
| Pool of equal pieces, private free list | `AllocSysObjectTags(ASOT_ITEMPOOL, …)`, `ItemPoolAlloc()`, `ItemPoolFree()` | V50 | [Memory](../03_exec/memory.md#pools) |
| **`CreateMsgPort()`**, **`CreatePort()`** | `AllocSysObjectTags(ASOT_PORT, …)` | V50 | [Messages and Signals](../03_exec/messages_and_signals.md) |
| **`CreateIORequest()`**, `CreateExtIO()` | `AllocSysObjectTags(ASOT_IOREQUEST, …)` | V50 | Give `ASOIOR_Size` and `ASOIOR_ReplyPort` |
| `InitSemaphore()` on a structure of your own | `AllocSysObjectTags(ASOT_SEMAPHORE, …)` | V50 | |
| `Forbid()` around your own data | `MutexObtain()`, `MutexRelease()` with `ASOT_MUTEX` | V52 | Shared read access needs a semaphore: [Synchronization](../03_exec/synchronization.md) |
| `AddTask()`, `CreateTask()` of amiga.lib | `CreateTaskTags()` | V50 | The autodoc prefers it to `AddTask()`. The growing stack that it gives as a reason was not found in exec 53.89: [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md) |
| **`StackSwap()`** | `NewStackRunTags()` | V52.6 | Runs a function on a new stack |
| **`MakeLibrary()`** | `CreateLibraryTags()` | V50 | `MakeLibrary()` is for 68k libraries only: [Writing a Library](../04_executables/writing_a_library.md) |
| `OpenLibrary()` alone | `OpenLibrary()` + `GetInterface()` | V50 | [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md) |
| `SetFunction()` | `SetMethod()`, only for debugging tools | — | Its own autodoc advises against use in applications |
| **`CachePreDMA()`**, **`CachePostDMA()`** | `StartDMA()`, `GetDMAList()`, `EndDMA()` | V50 | [PCI Drivers](../14_driver_development/pci_drivers.md) |
| **`CacheClearU()`** | `CacheClearE()` for the changed range | V37 | |
| **`SetSR()`**, **`GetCC()`**, **`ObtainQuickVector()`** | nothing | | The first two raise an alert, the third returns 0 |
| `kprintf()` of debug.lib | `DebugPrintF()` | V50 | [Kernel Debug Output](../13_diagnostics/kernel_debug_output.md) |
| `SysBase->AttnFlags` for the processor | `GetCPUInfoTags()` | V50 | |
| `SysBase->ThisTask` | `FindTask(NULL)` | — | The field is obsolete: [ExecBase](../03_exec/execbase_and_structures.md) |

*`[SDK interfaces/exec.h: DEPRECATED marks]` `[AutoDoc exec.doc]`*

## dos.library

[API Coverage](os3_api_coverage.md#renamed) has the complete lists of the 17 obsolete and 16 renamed functions. These are the ones a port meets first, plus replacements that no rename list shows:

| Old | Use | Since | Note |
|---|---|---|---|
| **`Examine()`**, **`ExamineFH()`** | `ExamineObjectTags()`, `FreeDosObject()` | V51.104 | [Examining Objects](../05_dos/examining_objects.md) |
| **`ExNext()`**, **`ExAll()`** | `ObtainDirContextTags()`, `ExamineDir()`, `ReleaseDirContext()` | V51.104 | |
| **`Seek()`** to move | `ChangeFilePosition()` | V51.64 | Returns a truth value, not the old position |
| **`Seek()`** to ask | `GetFilePosition()`, `GetFileSize()` | V51.64, V51.62 | 64 bit |
| **`SetFileSize()`** | `ChangeFileSize()` | V51.64 | |
| **`CreateProc()`** | `CreateNewProcTags()` | V36 | [Processes](../05_dos/processes.md) |
| **`Execute()`** | `SystemTags()` | V36 | |
| **`DeviceProc()`**, `GetDeviceProc()` | `GetDeviceProcFlags()` | V50 | Free the result with `FreeDeviceProc()` |
| **`SetVBuf()`** | `SetFileHandleAttrTags()` | V51.49 | |
| **`SetOwner()`** | `SetOwnerInfoTags()` | V52.18 | |
| **`ReadItem()`** | `ReadLineItem()` | V51 | |
| `Open()` with `FGets()`, `FPuts()` | `FOpen()`, `FClose()` with the buffered calls | V51 | `Open()` with `Read()` and `Write()` is for unbuffered access. Call `FFlush()` between buffered and unbuffered access to one handle |
| `FGets()` for lines of unknown length | `FReadLine()` | V51.47 | |
| `Info()` | `GetDiskInfoTags()` | V51.96 | Accepts a name; `Info()` still works |
| `AllocMem(sizeof(struct FileInfoBlock), …)` | not needed with `ExamineObjectTags()` | | `DOS_FIB` is deprecated since V51 |
| `LockDosList()`, `NextDosEntry()` to list volumes | `AllocDosObjectTags(DOS_VOLUMELIST, …)` | V53.52 | Gives a private copy; no lock is held while the program works |
| **`FreeDosEntry()`** | `FreeDosObject(DOS_DOSLIST, …)` | V52.16 | `MakeDosEntry()` is a stub for `AllocDosObject()` since the same version |
| `pr->pr_WindowPtr = …` | `SetProcWindow()` | V50 | -1 suppresses requesters |
| `CreateDir()` in a loop | `CreateDirTree()` | V50 | |
| `Inhibit()`, `Format()` with a name | `InhibitPort()`, `FormatPort()` if the port is known | V53.88 | |
| Packet with `PutMsg()` | A dos function; if there is none, `DoPkt()` or `SendPkt()` | V36 | `DoPkt64()` does not work here, see below |
| Assuming that a segment list is a chain of hunks | `GetSegListInfoTags()` | V50 | [ELF Executables](../04_executables/elf_executables.md) |

*`[AutoDoc dos.doc, dos.obsolete.doc]` `[SDK interfaces/dos.h, dos/dos.h]`*

`LockRecord()` and `UnLockRecord()` keep their names but take 64-bit offsets; code with the 3.x prototype needs a look, not a rename `[SDK interfaces/dos.h]`.

## graphics.library, Picasso96, CyberGraphX

| Old | Use | Since | Note |
|---|---|---|---|
| `InitBitMap()` + `AllocRaster()` | `AllocBitMapTags()`, `FreeBitMap()` | V53.7 | For older systems `AllocBitMap()` |
| `bm->Planes[]`, `bm->BytesPerRow` | `LockBitMapTags()` … `UnlockBitMap()` | V54 | The address is valid only inside the lock: [Framebuffers](../06_graphics/framebuffers_and_vram.md) |
| `bm->Depth`, width from `BytesPerRow` | `GetBitMapAttr()` | V39 | |
| `WritePixelArray8()`, `WriteChunkyPixels()` | `WritePixelArray()` for true color; the old ones stay right for pen numbers | V54 | |
| `ReadPixel()`, `WritePixel()` with pens | `ReadPixelColor()`, `WritePixelColor()` | V54 | One pixel at a time stays slow; use arrays |
| `ObtainBestPen()` for a fixed color | `RectFillColor()`, or `RPTAG_APenColor` in `SetRPAttrs()` | V54, V51 | The color tags have effect only on a direct-mapped (true-color) bitmap |
| `BltBitMap()`, `BltTemplate()` and their relatives | `BltBitMapTags()` | V51 | One call for bitmaps, RastPorts, templates and memory; the source types are listed in [Bitmaps and RastPorts](../06_graphics/bitmaps_and_rastports.md) |
| `BitMapScale()` | `CompositeTags()` | V53 | Scales, filters, blends: [Compositing](../06_graphics/compositing.md) |
| Sprites, BOBs, `QBlit()` | `CompositeTags()` | V53 | No blitter or sprite hardware on an X5000 |
| `SetRGB4()`, `LoadRGB4()` | `SetRGB32()`, `LoadRGB32()` | V39 | Only for screens with a palette |
| Mode ID as a constant | `BestModeID()`, or an ASL screen mode request | V39 | [Displays and Modes](../06_graphics/displays_and_modes.md) |
| `VBeamPos()` for timing | `WaitTOF()`; `timer.device` for time | — | [Timer](../09_devices/timer_device.md) |

*`[AutoDoc graphics.doc]`*

The Picasso96 functions with a direct replacement are deprecated since graphics 54.177 `[AutoDoc Picasso96API.doc]`:

| Picasso96API | graphics.library |
|---|---|
| **`p96AllocBitMap()`**, **`p96FreeBitMap()`** | `AllocBitMapTags()`, `FreeBitMap()` |
| **`p96LockBitMap()`**, **`p96UnlockBitMap()`** | `LockBitMapTags()`, `UnlockBitMap()` |
| **`p96LockBitMapToBoard()`**, **`p96UnlockBitMapFromBoard()`** | `LockBitMapToBoardTags()`, `UnlockBitMapFromBoard()` |
| **`p96ReadPixel()`**, **`p96WritePixel()`** | `ReadPixelColor()`, `WritePixelColor()` |
| **`p96ReadPixelArray()`**, **`p96WritePixelArray()`** | `ReadPixelArray()`, `WritePixelArray()` |
| **`p96RectFill()`** | `RectFillColor()` |
| **`p96PIP_Close()`** and the other PIP calls | `PIP_Close()`, `PIP_OpenTags()`, `PIP_SetTags()`, `PIP_GetTags()` (V54.212) |

The autodoc of graphics names the PIP functions but describes no arguments or tags; only `p96PIP_Close()` carries the deprecation note `[AutoDoc graphics.doc/PIP_Open, Picasso96API.doc]`. The Picasso96 autodoc remains the description to read.

cybergraphics.library is present as version 43.0 for existing programs. Its functions carry no deprecation mark in the SDK. For new code the graphics.library calls of the same purpose are preferable, because that is where the pixel formats and the drivers are maintained `[Inferred]`; see [Graphics Evolution](../06_graphics/graphics_evolution.md).

## intuition.library and BOOPSI

| Old | Use | Since | Note |
|---|---|---|---|
| `OpenWindow()`, `OpenScreen()` with structures | `OpenWindowTags()`, `OpenScreenTags()` | V36 | |
| `SetWindowTitles()`, `WindowLimits()`, writing to `struct Window` | `SetWindowAttrs()`, `GetWindowAttrs()` | V50 | The old functions remain valid; the fields were never writable. [Intuition](../08_gui/intuition_os4.md) |
| Reading `struct Screen` fields | `GetScreenAttrs()` | V50 | |
| `AutoRequest()`, `BuildSysRequest()` | `EasyRequest()`; in ReAction programs requester.class | V36 | |
| `SetPointer()` | `SetWindowPointer()` | V39 | |
| `RefreshGadgets()` | `RefreshGList()` | — | Superset with a count; `RefreshGadgets()` always redraws to the end of the list |
| `ModifyProp()` | `NewModifyProp()`, or a BOOPSI gadget | — | Redraws only what changed |
| `DoMethod()`, `CoerceMethod()`, `DoSuperMethod()` of amiga.lib | `IDoMethod()`, `ICoerceMethod()`, `IDoSuperMethod()` | V50 | For class code. Applications use `SetGadgetAttrs()` and the like for gadgets in a window |
| `SetGadgetAttrs()` + `RefreshGList()` | `RefreshSetGadgetAttrs()` | V50 | Refreshes only when the class asks for it |
| **`BUTTON_GetClass()`** and other `…_GetClass()` | `OpenClass()`, `CloseClass()` | V50 | Returns the class pointer for `NewObject()` |
| `LockLayers()` for drawing over a screen | `LockScreen()`, `UnlockScreen()` | V50 | Avoids the deadlock with input that the autodoc describes. Never nest it: a second call by the same task led to a crash of input.device, see [Known Defects](../13_diagnostics/known_defects.md#i1-nested-lockscreen) |
| `LockIBase()` to walk the screens | `LockScreenList()`, `UnlockScreenList()` | V50 | |
| Polling for a closing public screen | `StartScreenNotifyTags()` | V50 | |
| `GetPrefs()`, `SetPrefs()` | `GetScreenDrawInfo()`, `GetGUIAttrs()` for what the look needs | V36, V50 | Parts of `struct Preferences` are superseded since V36, and `SetPrefs()` ignores some of its fields |
| Names such as `WINDOWACTIVE`, `GADGETUP` | `WFLG_WINDOWACTIVE`, `IDCMP_GADGETUP` | V36 | The old names are in `intuition/iobsolete.h` |

*`[AutoDoc intuition.doc]` `[SDK intuition/iobsolete.h]`*

## layers, icon, asl, workbench, locale

| Old | Use | Since | Note |
|---|---|---|---|
| **`InitLayers()`**, **`FattenLayerInfo()`**, **`ThinLayerInfo()`** | `NewLayerInfo()`, `DisposeLayerInfo()` | — | |
| `CreateUpfrontHookLayer()` and the other create calls | `CreateLayer()` | V45 | One tag call for all variants |
| `GetDiskObject()`, `GetDiskObjectNew()` | `GetIconTags()` | V44 | The autodoc calls it a superset; the old call is fine for reading tool types |
| `PutDiskObject()` | `PutIconTags()` | V44 | |
| Copying a `struct DiskObject` | `DupDiskObject()` | V44 | |
| Drawing `do_Gadget` images | `DrawIconState()` | V44 | Modern icons have no planar image to draw `[Inferred]` |
| **`AllocFileRequest()`**, **`RequestFile()`**, **`FreeFileRequest()`** | `AllocAslRequestTags()`, `AslRequestTags()`, `FreeAslRequest()` | V36 | |
| **`ASLFR_FilterFunc`**, **`ASLFR_HookFunc`** | `ASLFR_FilterHook` for the first | V52.27 | The autodoc names no replacement for the second |
| Starting a program with an own `WBStartup` | `OpenWorkbenchObject()` | V44 | |
| `FormatString()` with 32-bit data | `FormatString32()` | V51.12 | `FormatString()` assumes a data stream aligned to 16 bits, as on the 68k |

*`[AutoDoc layers.doc, icon.doc, asl.doc, workbench.doc, locale.doc]`*

## utility.library, amiga.lib, Assembly Helpers

| Old | Use | Since | Note |
|---|---|---|---|
| `hook->h_Entry(…)` | `CallHookPkt()` | V36 | The only call that handles 68k and PowerPC hooks |
| `RawDoFmt()` with a `putch` stub | `SNPrintf()`, `VSNPrintf()`, `ASPrintf()` | V50 | [utility.library](../11_libraries/utility_library.md) |
| `strcpy()`, `strcat()` into fixed buffers | `Strlcpy()`, `Strlcat()` | V50 | |
| `CopyMem()` on overlapping memory | `MoveMem()` | V51 | |
| Loops that clear or fill | `ClearMem()`, `SetMem()` | V51, V50 | |
| `RangeRand()`, `FastRand()` | `Random()` | V50 | |
| `SMult32()`, `UDivMod32()` and relatives | C operators on `int32`, `int64` | | Not in the OS 4 interface |
| `NewList()` of amiga.lib | `NewList()` or `NewMinList()` of exec | — | |
| `mathieee…` libraries | C floating point | | |
| Inline 68k assembly, `EmulateTags()` as a shortcut | C | | [`EmulateTags()`](../04_executables/petunia_68k.md) is for calling existing 68k code only |

*`[AutoDoc utility.doc]` `[SDK interfaces/exec.h, interfaces/utility.h]`*

## Devices and Hardware

| Old | Use | Details |
|---|---|---|
| `audio.device` | `ahi.device` | [Sound](../09_devices/ahi_audio.md) |
| `trackdisk.device`, `scsi.device` by name | The device named in the DOS list, with 64-bit commands | [Block Storage](../09_devices/block_storage.md) |
| `gameport.device`, `lowlevel.library` for joysticks | AmigaInput | [API Coverage](os3_api_coverage.md#modules-on-a-running-system) |
| `TR_GETSYSTIME` request | `GetSysTime()` of the timer interface | [Timer](../09_devices/timer_device.md) |
| Busy loop for microseconds | `MicroDelay()` (V51.17) of the timer interface, for hardware only | [Timer](../09_devices/timer_device.md) |
| `CD_ASKKEYMAP`, `CD_SETKEYMAP` | `CD_ASKKEYMAP_POINTERS`, `CD_SETKEYMAP_POINTERS` | `console.doc` |
| `CD_ASKDEFAULTKEYMAP`, `CD_SETDEFAULTKEYMAP` | `AskKeyMapDefault()`, `SetKeyMapDefault()` | `console.doc`, `keymap.doc` |
| `ChipRevBits0`, `AttnFlags` to identify the machine | `GetMachineInfoTags()` | `expansion.doc` |
| `GMIT_MemorySize` | `GMIT_MemoryAvailable` | The first is a deprecated alias |

*`[AutoDoc console.doc, timer.doc, expansion.doc]`*

## Do Not Use Yet

These look like the modern answer in SDK 54.25. On FE Update 1, the reference system, they are missing or raise an alert `[Live]` `[RE: dos 53.158]`. The third column tells where they exist, as slots with a function of their own `[Live]`: "U2" is FE Update 2 with Hotfix (exec 54.30, dos 54.112), "U3" is FE Update 3 (exec 54.57, dos 54.136).

| Tempting call | State on FE Update 1 | Exists in | Use until then |
|---|---|---|---|
| `IExec->GetSystemInfo()` | beyond the end of the interface; V54.27 | U2, U3 | `GetCPUInfoTags()`, `GetMachineInfoTags()` |
| `IExec->SetTaskAffinity()` | beyond the end; V54.48 | U3 | nothing; one core is used |
| `IExec->FindResidentTagList()` | beyond the end | U2, U3 | `FindResident()` |
| `IDOS->HexToLongLong()`, `StrToLongLong()` | beyond the end; V54.134 | U3 | `strtoull()`, `strtoll()` of the C library |
| `IDOS->DoPkt64()` | stub | U2, U3 | a dos function that is 64-bit anyway |
| `IDOS->AsyncIO()` | stub | U2, U3 | a child process for the I/O |
| `IDOS->WaitForChildExit()`, `CheckForChildExit()` | stub | U3; in U2 with a [gap](../05_dos/processes.md) | `NP_NotifyOnDeathSigTask` |
| `IDOS->GetContext()`, `SetContext()`, `GetFinalData()`, `SetChildPID()` | stub; in U2 a stub that returns 0 | U3 | `NP_UserData`, death messages |
| `IDOS->SubLock()`, `RelativePath()` | stub; missing in U2 | U3 | `SameLock()` and `ParentDir()` in a loop |
| `IDOS->DupCmdPathList()` | the slot holds another function | U2, U3 | leave the path to `SystemTags()` |
| `IUtility->SortList()`, `SortMinList()` | beyond the end; V54.2 | U2, U3 | your own sort, or a skip list |
| `IGraphics->SetRastColor()` | beyond the end | U2, U3 | `RectFillColor()` over the whole area |

The complete list with the method of measurement is in [API Coverage](os3_api_coverage.md#declared-but-not-implemented). A program can test the first kind at run time. The second kind passes this test, so it needs a version check:

```c
#include <stddef.h>
#include <stdio.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <proto/utility.h>

/* TRUE if the interface of the running system is long enough for the method. */
#define HAS_METHOD(iface, type, method) \
    ((iface)->Data.PositiveSize >= offsetof(struct type, method) + sizeof(APTR))

int main(void)
{
    printf("utility SortList: %s\n",
           HAS_METHOD(IUtility, UtilityIFace, SortList) ? "yes" : "no");
    printf("dos HexToLongLong: %s\n",
           HAS_METHOD(IDOS, DOSIFace, HexToLongLong) ? "yes" : "no");
    printf("dos DoPkt64: %s, but dos is %u.%u\n",
           HAS_METHOD(IDOS, DOSIFace, DoPkt64) ? "yes" : "no",
           DOSBase->lib_Version, DOSBase->lib_Revision);
    return 0;
}
```

Built with `-lauto` and run on the reference system, it printed `[Live]`:

```text
utility SortList: no
dos HexToLongLong: no
dos DoPkt64: yes, but dos is 53.158
```

On FE Update 2 the first line says `yes`, on FE Update 3 the first two `[Live]`.

## Pitfalls

- **`FreeVec()` for everything.** The autodoc defines `FreeVec()` only for memory from the `AllocVec…()` calls; `AllocMem()` belongs to `FreeMem()`, which needs the size `[AutoDoc exec.doc/FreeVec, FreeMem]`. Change allocation and release together.
- **Mechanical replacement of results.** `Seek()` returned the old position and -1 on error, `ChangeFilePosition()` returns true or false. A test `== -1` compiles and never reports an error.
- **Comparing with `TRUE`.** Since V50 the dos autodocs demand a test against zero only; some calls return −1, others 1 or a pointer `[AutoDoc dos.doc/AAA-Compatibility-Notice]`.
- **New is not always better.** `GetDiskObject()`, `SetAPen()`, `BltBitMapRastPort()` and `Lock()` are neither deprecated nor slow by nature. Replace a call when it is marked, when it carries a limit you can hit, or when you need the feature.

## References

- SDK 54.25: `interfaces/exec.h`, `interfaces/dos.h`, `interfaces/graphics.h`, `interfaces/intuition.h`, `interfaces/Picasso96API.h`, `dos/obsolete.h`, `dos/dos.h`, `intuition/iobsolete.h`
- AutoDocs: `exec.doc`, `dos.doc`, `dos.obsolete.doc`, `graphics.doc`, `Picasso96API.doc`, `intuition.doc`, `layers.doc`, `icon.doc`, `asl.doc`, `workbench.doc`, `locale.doc`, `utility.doc`, `console.doc`, `timer.doc`, `expansion.doc`
- Live check of the method slots: AmigaOS 4.1 FE Update 1 on the emulated X5000

## See Also

- [AmigaOS 3.x API Coverage in OS 4](os3_api_coverage.md)
- [AmigaOS 4 for 3.x Programmers](../00_overview/os4_for_3x_programmers.md)
- [Interface Catalog](interface_catalog.md)
- [AmigaOS 4 Versions](../00_overview/os_versions.md)
