[← Home](../README.md) · [References](README.md)

# Which Call to Use — Old to New, Library by Library

<!-- type: reference -->

> **Applies to**: SDK 54.25; availability checked on AmigaOS 4.1 Final Edition Update 1

## Overview

These tables give, for each library of AmigaOS 4, the call that belongs in new code instead of an older one from AmigaOS 3.x, Picasso96 or an early OS 4 SDK. The calls are methods of the interfaces in the SDK headers, `include_h/interfaces/`; the versions come from the autodocs. Calls that the SDK declares but FE Update 1 cannot run are collected in [Do Not Use Yet](#do-not-use-yet). See [AmigaOS 4 for 3.x Programmers](../00_overview/os4_for_3x_programmers.md) for the order of work in a port, and [API Coverage](os3_api_coverage.md) for whether an old function still exists.

---

## How to Read the Tables

| Column | Meaning |
|---|---|
| **Old** | The call in existing sources. **Bold** marks calls that the header or autodoc calls deprecated or obsolete; the others work and are not discouraged by the documentation |
| **Use** | The recommended call. Variable-argument forms (`…Tags`) are shown; a form with a tag list exists for each |
| **Since** | Version of the library in which the *new* call appeared, as the autodoc gives it. "—" means that the autodoc names no version |

"Since" matters for programs that must run on older releases; [Versions](../00_overview/os_versions.md) maps library versions to releases. Outside "Do Not Use Yet", every interface method in a "Use" column exists on the system named above, and no dos method among them is a stub. That it exists does not prove that it works in each case.[^slots]

For one old call, the columns are read in this order:

```mermaid
flowchart TD
    A["old call in your source"] --> B{"Bold in the table: deprecated<br/>or obsolete?"}
    B -->|"yes"| R["replace it"]
    B -->|"no"| C{"Does it carry a limit you can hit,<br/>or lack a feature you need?"}
    C -->|"no"| K["keep it"]
    C -->|"yes"| R
    R --> D{"Is the new call listed under<br/>Do Not Use Yet?"}
    D -->|"yes"| W["use the interim call named there"]
    D -->|"no"| E{"'Since' newer than the oldest<br/>system you support?"}
    E -->|"yes"| V["test lib_Version and keep<br/>the old call as a fallback"]
    E -->|"no"| U["use the new call"]
```

---

## exec.library

Most of these replacements follow one idea: you no longer allocate a system structure and fill it, you ask exec for the finished object.[^exec]

| Old | Use | Since | Note |
|---|---|---|---|
| **`AllocMem()`**, **`AllocVec()`** | `AllocVecTags()` | V51 | Say `MEMF_PRIVATE` or `MEMF_SHARED`; `MEMF_ANY` is not a valid `AVT_Type`. See [Memory](../03_exec/memory.md) |
| **`FreeMem()`** | `FreeVec()` | V36 | No size argument. Only for memory from `AllocVec…()`, never for `AllocMem()` |
| **`AllocAbs()`** | `AllocNamedMemory()` for data shared by name | V51 | Only if the purpose was a well-known place. There is no replacement for a fixed address |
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
| `SetFunction()` | the documented notification for the purpose; `SetMethod()` only for debugging tools | — | Its own autodoc advises against use in applications. What replaces which patch: [Patching System Functions](../03_exec/patching_system_functions.md#what-replaces-a-setfunction-patch) |
| **`CachePreDMA()`**, **`CachePostDMA()`** | `StartDMA()`, `GetDMAList()`, `EndDMA()` | V50 | [PCI Drivers](../14_driver_development/pci_drivers.md) |
| **`CacheClearU()`** | `CacheClearE()` for the changed range | V37 | |
| **`SetSR()`**, **`GetCC()`**, **`ObtainQuickVector()`** | nothing | | The first two raise an alert, the third returns 0 |
| `kprintf()` of debug.lib | `DebugPrintF()` | V50 | [Kernel Debug Output](../13_diagnostics/kernel_debug_output.md) |
| `SysBase->AttnFlags` for the processor | `GetCPUInfoTags()` | V50 | |
| `SysBase->ThisTask` | `FindTask(NULL)` | — | The field is obsolete: [ExecBase](../03_exec/execbase_and_structures.md) |

---

## dos.library

[API Coverage](os3_api_coverage.md#renamed) has the complete lists of the 17 obsolete and 16 renamed functions. These are the ones a port meets first, plus replacements that no rename list shows:[^dos]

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

One change hides behind an unchanged name: `LockRecord()` and `UnLockRecord()` now take 64-bit offsets. Code with the 3.x prototype needs a look, not a rename.

---

## graphics.library, Picasso96, CyberGraphX

The first two rows are the ones that cannot wait. Code that computes addresses from `struct BitMap` fails on every graphics card; the rest is about speed and color. Where a call is right and a driver gets it wrong, the index [Graphics, 3D and Sound Defects](../13_diagnostics/graphics_3d_sound_defects.md) names the driver and its version.[^graphics]

| Old | Use | Since | Note |
|---|---|---|---|
| `InitBitMap()` + `AllocRaster()` | `AllocBitMapTags()`, `FreeBitMap()` | V53.7 | For older systems `AllocBitMap()` |
| `bm->Planes[]`, `bm->BytesPerRow` | `LockBitMapTags()` … `UnlockBitMap()` | V54 | The address is valid only inside the lock: [Framebuffers](../06_graphics/framebuffers_and_vram.md) |
| `bm->Depth`, width from `BytesPerRow` | `GetBitMapAttr()` | V39 | |
| `WritePixelArray8()`, `WriteChunkyPixels()` | `WritePixelArray()` for true color; the old ones stay right for pen numbers | V54 | |
| `ReadPixel()`, `WritePixel()` with pens | `ReadPixelColor()`, `WritePixelColor()` | V54 | One pixel at a time stays slow; use arrays |
| `ObtainBestPen()` for a fixed color | `RectFillColor()`, or `RPTAG_APenColor` in `SetRPAttrs()` | V54, V51 | The color tags have effect only on a direct-mapped (true-color) bitmap |
| `BltBitMap()`, `BltTemplate()` and their relatives | `BltBitMapTags()` | V51 | One call for bitmaps, RastPorts, templates and memory; the source types are listed in [Bitmaps and RastPorts](../06_graphics/bitmaps_and_rastports.md) |
| `BltMaskBitMapRastPort()` for a shape | still valid for a one-bit mask; for soft edges `BltBitMapTags()` with `BLITA_UseSrcAlpha` or `BLITA_AlphaMask` | V51 for the call; the tags carry no version in the header | The three ways side by side: [Shapes with a Mask](../06_graphics/bitmaps_and_rastports.md#shapes-with-a-mask-from-bltmaskbitmaprastport-to-alpha) |
| `BitMapScale()` | `CompositeTags()` | V53 | Scales, filters, blends: [Compositing](../06_graphics/compositing.md) |
| Sprites, BOBs, `QBlit()` | `CompositeTags()` | V53 | No blitter or sprite hardware on an X5000 |
| `SetRGB4()`, `LoadRGB4()` | `SetRGB32()`, `LoadRGB32()` | V39 | Only for screens with a palette |
| Mode ID as a constant | `BestModeID()`, or an ASL screen mode request | V39 | [Displays and Modes](../06_graphics/displays_and_modes.md) |
| `VBeamPos()` for timing | `timer.device` for time and for the pace of a frame loop; `WaitTOF()` at most as an extra, never as the only wait | — | On a graphics card `WaitTOF()` follows no beam. It was measured only on the emulated X5000 (every 16.7 ms). The simulated vertical blank interrupt differed in rate from machine to machine and called no server in 2 s on one emulated machine; whether `WaitTOF()` depends on it was not traced. [Timer](../09_devices/timer_device.md), [The Vertical Blank](../03_exec/interrupts_and_exceptions.md#the-vertical-blank), [From Window to Screen](../06_graphics/window_to_screen.md) |

The Picasso96 functions with a direct replacement are deprecated since graphics 54.177:[^p96]

| Picasso96API | graphics.library |
|---|---|
| **`p96AllocBitMap()`**, **`p96FreeBitMap()`** | `AllocBitMapTags()`, `FreeBitMap()` |
| **`p96LockBitMap()`**, **`p96UnlockBitMap()`** | `LockBitMapTags()`, `UnlockBitMap()` |
| **`p96LockBitMapToBoard()`**, **`p96UnlockBitMapFromBoard()`** | `LockBitMapToBoardTags()`, `UnlockBitMapFromBoard()` |
| **`p96ReadPixel()`**, **`p96WritePixel()`** | `ReadPixelColor()`, `WritePixelColor()` |
| **`p96ReadPixelArray()`**, **`p96WritePixelArray()`** | `ReadPixelArray()`, `WritePixelArray()` |
| **`p96RectFill()`** | `RectFillColor()` |
| **`p96PIP_Close()`** and the other PIP calls | `PIP_Close()`, `PIP_OpenTags()`, `PIP_SetTags()`, `PIP_GetTags()` (V54.212) |

For the PIP functions keep the Picasso96 autodoc at hand. The one of graphics names them but describes no arguments or tags.

cybergraphics.library is present as version 43.0 for existing programs, and its functions carry no deprecation mark in the SDK. For new code we still recommend the graphics.library calls of the same purpose, because that is where the pixel formats and the drivers are maintained; see [Graphics Evolution](../06_graphics/graphics_evolution.md). The table maps the calls by their prototypes; the pairs were not run against each other:[^cgx]

| cybergraphics.library | graphics.library | What differs |
|---|---|---|
| `GetCyberMapAttr()` with `CYBRMATTR_WIDTH`, `_HEIGHT`, `_DEPTH` | `GetBitMapAttr()` with `BMA_WIDTH`, `BMA_HEIGHT`, `BMA_DEPTH` | nothing |
| `GetCyberMapAttr()` with `CYBRMATTR_BPPIX`, `_PIXFMT`, `_ISCYBERGFX` | `GetBitMapAttr()` with `BMA_BYTESPERPIXEL`, `BMA_PIXELFORMAT`, `BMA_ISRTG` (V54) | the pixel format is a `PIX_FMT` value of `graphics/gfx.h`, not a `PIXFMT_` number of CyberGraphX |
| `GetCyberMapAttr()` with `CYBRMATTR_XMOD` | `LBM_BytesPerRow` inside a lock; `BMA_BYTESPERROW` only from V54.233 | |
| `LockBitMapTags()` with `LBMI_BASEADDRESS`, `LBMI_BYTESPERROW`, `LBMI_PIXFMT`; `UnLockBitMap()` | `LockBitMapTags()` with `LBM_BaseAddress`, `LBM_BytesPerRow`, `LBM_PixelFormat`; `UnlockBitMap()` | same name, other tags; the unlock call differs by one capital letter. Width and height come from `GetBitMapAttr()` |
| `WritePixelArray(src, srcX, srcY, srcMod, rp, destX, destY, w, h, RECTFMT_…)` | `WritePixelArray(src, srcX, srcY, srcBytesPerRow, PIXF_…, rp, destX, destY, w, h)` | same name; the format moved from the last place to the fifth and is a `PIX_FMT` |
| `ReadPixelArray(dest, destX, destY, destMod, rp, srcX, srcY, w, h, RECTFMT_…)` | `ReadPixelArray(rp, srcX, srcY, dest, destX, destY, destBytesPerRow, PIXF_…, w, h)` | same name; source first |
| `ReadRGBPixel()`, `WriteRGBPixel()` | `ReadPixelColor()`, `WritePixelColor()` | |
| `FillPixelArray(rp, x, y, w, h, argb)` | `RectFillColor(rp, xMin, yMin, xMax, yMax, argb)` | corners instead of a size |
| `MovePixelArray()` | `BltBitMapTags()` or `ClipBlit()` | |
| `ScalePixelArray()`, `WritePixelArrayAlpha()`, `BltTemplateAlpha()` | `CompositeTags()`, or `BltBitMapTags()` with `BLITA_UseSrcAlpha` | the source must be a bitmap or one of the source types of `BltBitMapTags()`: [Compositing](../06_graphics/compositing.md) |
| `BestCModeIDTags()`, `GetCyberIDAttr()`, `AllocCModeListTags()`, `CModeRequestTags()` | `BestModeID()`, `GetDisplayInfoData()`, `NextDisplayInfo()`, the ASL screen mode requester | [Displays and Modes](../06_graphics/displays_and_modes.md) |
| `DoCDrawMethodTags()` | `LockBitMapTags()` … `UnlockBitMap()` | |
| `InvertPixelArray()`, `WriteLUTPixelArray()`, `ExtractColor()`, `CVideoCtrlTags()`, `IsCyberModeID()` | no call of the same purpose found | keep the cybergraphics call |

**The name clash decides silently.** `ReadPixelArray()`, `WritePixelArray()` and `LockBitMapTags()` exist in both libraries with different arguments. With explicit interfaces there is no doubt: `ICyberGfx->WritePixelArray()` is the old call and `IGraphics->WritePixelArray()` the new one. With `__USE_INLINE__` both `inline4` headers define a macro of the same name, the header that is included **last** wins, and the compiler does not warn about the redefinition, because both are system headers. With `proto/cybergraphics.h` after `proto/graphics.h`, old source compiles and reaches cybergraphics.library as before. In the other order `WritePixelArray()` with the old argument list stops with a type error at the fifth or sixth argument, which is the lucky case; `LockBitMapTags()` takes a tag list in both libraries, so it compiles and passes `LBMI_` tags to graphics.library, which does not know them. So in ported CyberGraphX source, either include `proto/cybergraphics.h` last, or write the interface in front of these three calls.

---

## intuition.library and BOOPSI

Little is deprecated here. Many of the old calls remain valid, and the new ones mainly save you from touching structures yourself.[^intuition]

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
| `AllocScreenBuffer()`, `ChangeScreenBuffer()` for double buffering | the same calls, on a screen of your own without compositing; in a window, draw off screen and copy | V39 | Still in the SDK and used by current examples; not run on a graphics card here. Protocol and open points: [Flip](../06_graphics/fullscreen_and_frame_loop.md#flip-allocscreenbuffer-and-changescreenbuffer) |
| `LockIBase()` to walk the screens | `LockScreenList()`, `UnlockScreenList()` | V50 | |
| Polling for a closing public screen | `StartScreenNotifyTags()` | V50 | |
| `GetPrefs()`, `SetPrefs()` | `GetScreenDrawInfo()`, `GetGUIAttrs()` for what the look needs | V36, V50 | Parts of `struct Preferences` are superseded since V36, and `SetPrefs()` ignores some of its fields |
| Names such as `WINDOWACTIVE`, `GADGETUP` | `WFLG_WINDOWACTIVE`, `IDCMP_GADGETUP` | V36 | The old names are in `intuition/iobsolete.h` |

---

## layers, icon, asl, workbench, locale

| Old | Use | Since | Note |
|---|---|---|---|
| **`InitLayers()`**, **`FattenLayerInfo()`**, **`ThinLayerInfo()`** | `NewLayerInfo()`, `DisposeLayerInfo()` | — | |
| `CreateUpfrontHookLayer()` and the other create calls | `CreateLayer()` | V45 | One tag call for all variants |
| `GetDiskObject()`, `GetDiskObjectNew()` | `GetIconTags()` | V44 | The autodoc calls it a superset; the old call is fine for reading tool types |
| `PutDiskObject()` | `PutIconTags()` | V44 | |
| Copying a `struct DiskObject` | `DupDiskObject()` | V44 | |
| Drawing `do_Gadget` images | `DrawIconState()` | V44 | Modern icons have no planar image to draw |
| **`AllocFileRequest()`**, **`RequestFile()`**, **`FreeFileRequest()`** | `AllocAslRequestTags()`, `AslRequestTags()`, `FreeAslRequest()` | V36 | |
| **`ASLFR_FilterFunc`**, **`ASLFR_HookFunc`** | `ASLFR_FilterHook` for the first | V52.27 | The autodoc names no replacement for the second |
| Starting a program with an own `WBStartup` | `OpenWorkbenchObject()` | V44 | |
| `FormatString()` with 32-bit data | `FormatString32()` | V51.12 | `FormatString()` assumes a data stream aligned to 16 bits, as on the 68k |

The versions are those of the respective library, so V44 and V45 are older than any OS 4.[^small]

---

## utility.library, amiga.lib, Assembly Helpers

Much of what amiga.lib or a private assembly file used to provide is now in exec or utility, or simply in C:[^utility]

| Old | Use | Since | Note |
|---|---|---|---|
| `hook->h_Entry(…)` | `CallHookPkt()` | V36 | The only call that handles 68k and PowerPC hooks |
| `RawDoFmt()` with a `putch` stub | `SNPrintf()`, `VSNPrintf()`, `ASPrintf()` | V50 | [utility.library](../11_libraries/utility_library.md) |
| `strcpy()`, `strcat()` into fixed buffers | `Strlcpy()`, `Strlcat()` | V50 | |
| `CopyMem()` on overlapping memory | `MoveMem()` | V51 | |
| Loops that clear or fill | `ClearMem()`, `SetMem()` | V51, V50 | |
| `RangeRand()`, `FastRand()` | `Random()` | V50 | |
| `SMult32()`, `UDivMod32()` and relatives | C operators on `int32`, `int64` | | Not in the OS 4 interface |
| `NewList()` of amiga.lib | `NewList()` or `NewMinList()` of exec | V50 | |
| `mathieee…` libraries | C floating point | | |
| Inline 68k assembly, `EmulateTags()` as a shortcut | C | | [`EmulateTags()`](../04_executables/petunia_68k.md) is for calling existing 68k code only |

---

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

The documentation of these calls is spread over several autodocs; where no article covers a call, the table names the autodoc.[^devices]

---

## Libraries Without a Table

gadtools, commodities, iffparse, datatypes, keymap, diskfont, rexxsyslib and the other libraries of 3.1 that have no table above were looked at and have no table because nothing needs replacing: all their 3.1 functions exist under the same names ([OS 3 API Coverage](os3_api_coverage.md)), and the SDK marks none of them as deprecated in favor of another call. What they need is the interface in front of the call, as every library does. Newer alternatives exist beside some of them, ReAction beside GadTools and `menuclass` beside `struct Menu`, and those are choices, not replacements: [ReAction Basics](../08_gui/reaction_basics.md).

---

## Do Not Use Yet

These look like the modern answer in SDK 54.25. On FE Update 1 they are missing or raise an alert. The third column tells where they exist: "U2" is FE Update 2 with Hotfix (exec 54.30, dos 54.112), "U3" is FE Update 3 (exec 54.57, dos 54.136).[^notyet]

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

The three states behind the words of the second column, and how each row moves through the updates:

<img src="assets/not_yet_matrix.svg" width="1000" alt="Matrix of twelve groups of SDK 54.25 methods on FE Update 1, 2 and 3: on FE Update 1 six are missing behind the end of the interface, five are stubs and one slot holds another function; FE Update 2 fills seven, leaves SetTaskAffinity and the two number functions missing, has a gap or a silent stub in two rows, and no longer has the slots of SubLock and RelativePath; FE Update 3 fills all; a last column names the test that tells, interface size or library version">

*Read a row from left to right. FE Update 2 does not help in every row: `SetTaskAffinity()` and the number functions stay missing there, and `SubLock()` goes from a stub that raises an alert to a place behind the end of the interface. The last column says which run-time test tells the truth on all three systems.*[^matrix]

The complete list is in [API Coverage](os3_api_coverage.md#declared-but-not-implemented).

A program can test the first kind, "beyond the end", at run time. A stub passes this test, so it needs a version check:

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

Built with `-lauto` and run on FE Update 1, it prints:

```text
utility SortList: no
dos HexToLongLong: no
dos DoPkt64: yes, but dos is 53.158
```

On FE Update 2 the first line says `yes`, on FE Update 3 the first two.

---

## Pitfalls

**`FreeVec()` for everything.** The autodoc defines `FreeVec()` only for memory from the `AllocVec…()` calls; `AllocMem()` belongs to `FreeMem()`, which needs the size. Change allocation and release together.

**Mechanical replacement of results.** `Seek()` returned the old position and -1 on error, `ChangeFilePosition()` returns true or false. A test `== -1` still compiles and misses every failure, because failure is now 0.

**Comparing with `TRUE`.** Since V50 the dos autodocs demand a test against zero only; some calls return −1, others 1 or a pointer.[^pitfalls]

**Replacing what is not broken.** `GetDiskObject()`, `SetAPen()`, `BltBitMapRastPort()` and `Lock()` are neither deprecated nor slow by nature. Replace a call when it is marked, when it carries a limit you can hit, or when you need the feature.

---

## References

- SDK 54.25: `interfaces/exec.h`, `interfaces/dos.h`, `interfaces/graphics.h`, `interfaces/intuition.h`, `interfaces/Picasso96API.h`, `dos/obsolete.h`, `dos/dos.h`, `intuition/iobsolete.h`
- AutoDocs: `exec.doc`, `dos.doc`, `dos.obsolete.doc`, `graphics.doc`, `Picasso96API.doc`, `intuition.doc`, `layers.doc`, `icon.doc`, `asl.doc`, `workbench.doc`, `locale.doc`, `utility.doc`, `console.doc`, `timer.doc`, `expansion.doc`

## See Also

- [AmigaOS 3.x API Coverage in OS 4](os3_api_coverage.md)
- [AmigaOS 4 for 3.x Programmers](../00_overview/os4_for_3x_programmers.md)
- [Interface Catalog](interface_catalog.md)
- [AmigaOS 4 Versions](../00_overview/os_versions.md)

[^slots]: Checked on the emulated X5000 (exec 53.89, dos 53.158, graphics 54.226, intuition 54.26) with a program that compared the offset of each method with `Data.PositiveSize`, looked for empty slots, and compared the dos slots with the address of the "not implemented" routine.
[^exec]: Deprecation marks in `interfaces/exec.h`; versions and purposes from `exec.doc`. That `AllocAbs()` has no replacement for a fixed address is our conclusion.
[^dos]: `dos.doc`, `dos.obsolete.doc`, `interfaces/dos.h` (also for the 64-bit record locks) and `dos/dos.h`.
[^graphics]: Entries of the functions in `graphics.doc`.
[^cgx]: Prototypes in `interfaces/cybergraphics.h` and `interfaces/graphics.h`, constants in `cybergraphx/cybergraphics.h`, `graphics/gfx.h` and `graphics/blitattr.h`. The name clash: macros in `inline4/cybergraphics.h` and `inline4/graphics.h`; both include orders were compiled with the GCC 11 cross compiler, a call with the CyberGraphX argument list each. Nothing of this was run.
[^p96]: Deprecation notes in `Picasso96API.doc`; of the PIP calls only `p96PIP_Close()` carries one. `graphics.doc/PIP_Open` for the missing description. The version of cybergraphics.library was read on the emulated X5000.
[^intuition]: `intuition.doc`; old names in `intuition/iobsolete.h`.
[^small]: `layers.doc`, `icon.doc`, `asl.doc`, `workbench.doc`, `locale.doc`. That modern icons have no planar image to draw is our conclusion.
[^utility]: `utility.doc`, `interfaces/exec.h`, `interfaces/utility.h`.
[^devices]: `console.doc`, `timer.doc`, `expansion.doc`, `keymap.doc`.
[^notyet]: Slots read on the emulated X5000 with FE Update 1, 2 and 3; "exists" means a slot with a function of its own. Stubs identified in the disassembly of dos 53.158.
[^matrix]: The states are those of the table above and of the [Interface Catalog](interface_catalog.md#methods-the-sdk-declares-but-the-system-lacks), read on the emulated X5000. "Size" is the test with `Data.PositiveSize` shown below; "version" is named where the autodoc gives one. `FindResidentTagList()` and `SetRastColor()` have no version in their autodocs.
[^pitfalls]: `dos.doc/AAA-Compatibility-Notice`; for the first item `exec.doc/FreeVec` and `FreeMem`.
