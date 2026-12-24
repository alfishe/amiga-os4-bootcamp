[← Home](../README.md) · [References](README.md)

# AmigaOS 3.x API Coverage in OS 4

> **Type**: reference
> **Applies to**: SDK 54.25 headers against the NDK 3.1 and NDK 3.2 function lists; behavior measured on AmigaOS 4.1 Final Edition (exec 53.89, dos 53.158, graphics 54.226, intuition 54.26) on the emulated X5000

## Overview

This page counts which functions of AmigaOS 3.1 and 3.2 exist in the native interfaces of AmigaOS 4, library by library, and lists every name that is missing, renamed or deprecated. The short answer to "is it a full equivalent" is: almost every function of 3.1 is there by name, but the parts that stand for custom hardware are empty, and some calls keep their name and change their meaning. The step-by-step view for porting is in [AmigaOS 4 for 3.x Programmers](../00_overview/os4_for_3x_programmers.md).

## Result

| 3.1 functions, 43 libraries, devices and resources | Count | Share |
|---|---|---|
| Public functions in the 3.1 lists | 1013 | 100 % |
| Present under the same name | 870 | 86 % |
| … of these marked `DEPRECATED` in the header | 22 | 2 % |
| Present under a new name | 36 | 4 % |
| Not in a native interface | 107 | 11 % |
| … of these in 8 modules that have no native interface at all | 94 | 9 % |
| … single functions missing from an otherwise present library | 13 | 1 % |

*Computed from FD files and `interfaces/*.h` `[SDK]`; shares are rounded.*

Of the 870 functions under the same name, 848 are not deprecated (870 − 22). The picture puts these numbers in proportion:

<img src="assets/coverage_of_31.svg" width="960" alt="Bar of 1013 functions: 848 same name, 22 deprecated, 36 renamed, 94 in modules without a native interface, 13 single functions missing; a second bar shows 413 new methods to the same scale">

*Numbers of the table above and of the next paragraph; 87 of the 94 are the functions of the math libraries `[SDK]`. A matching name says nothing about the behavior.*

In the 35 modules that do have an interface, 906 of 919 functions (99 %) are present. The same 35 interfaces add **413** methods that 3.1 did not have, not counting private slots and variable-argument twins.

## Method and Limits

| Step | Detail |
|---|---|
| 3.1 list | the `fd/*_lib.fd` files of the NDK 3.1, `##public` entries |
| 3.2 list | the FD files of the NDK 3.2 R4 minus those of 3.1; `==version` in the SFD files and the autodocs separate the 3.5/3.9 heritage (V44, V45) from 3.1.4 and 3.2 (V46, V47) |
| OS 4 list | every method in `include/interfaces/*.h`, all interfaces of a header together, without `Obtain`, `Release`, `Expunge`, `Clone` |
| Match | same name; then `OBSOLETE` or `OBSOLETE_` + name; then the rename macros in `dos/obsolete.h` |
| Not counted | private and reserved slots; static functions of `amiga.lib`; device commands |

What a match does **not** prove:

1. **Behavior.** The tables below list known differences; there may be others.
2. **Presence on a machine.** A header may describe a module that a given system does not have. See [Modules](#modules-on-a-running-system).
3. **Implementation.** Some new methods are declared and only raise an alert. See [Declared but Not Implemented](#declared-but-not-implemented).
4. **The 68k side.** 68k programs call the old jump tables, not these interfaces. The tables here are about native code.

AmigaOS 3.2 (2021) was developed after the split. A function of 3.2 that OS 4 lacks is therefore not a *loss*, and one that both have may have been ported in either direction: the release notes of 3.2 say that some gadget attributes were "backported from OS4", and that jump table slots were reserved to stay compatible with intuition.library of OS 4 `[Web]`.

## Coverage by Module

"Renamed" functions exist under another name. "New" are methods without a counterpart in 3.x.

| Module | 3.1 functions | Same name | Deprecated | Renamed | Missing | From 3.5/3.9 | From 3.1.4/3.2 | New in OS 4 |
|---|---|---|---|---|---|---|---|---|
| amigaguide | 18 | 18 | 0 | 0 | 0 | — | — | 0 |
| asl | 6 | 3 | 0 | 3 | 0 | 2 of 2 | — | 3 |
| battclock.resource | 3 | 3 | 0 | 0 | 0 | — | — | 2 |
| battmem.resource | 4 | 4 | 0 | 0 | 0 | — | — | 0 |
| bullet | 5 | 5 | 0 | 0 | 0 | — | — | 1 |
| card.resource | 17 | 17 | 0 | 0 | 0 | — | — | 0 |
| cia.resource | 4 | 4 | 0 | 0 | 0 | — | — | 0 |
| colorwheel.gadget | 2 | 2 | 0 | 0 | 0 | — | — | 0 |
| commodities | 26 | 26 | 0 | 0 | 0 | — | — | 3 |
| console.device | 2 | 2 | 0 | 0 | 0 | — | — | 4 |
| datatypes | 15 | 15 | 0 | 0 | 0 | 8 of 8 | — | 8 |
| disk.resource | 6 | 0 | 0 | 0 | 6 | — | — | 0 |
| diskfont | 5 | 5 | 0 | 0 | 0 | 3 of 3 | 9 of 9 | 2 |
| dos | 154 | 120 | 0 | 33 | 1 | — | 3 of 7 | 117 |
| datatype classes | 1 | 1 | 0 | 0 | 0 | — | — | 0 |
| exec | 118 | 112 | 22 | 0 | 6 | 1 of 1 | — | 105 |
| expansion | 21 | 21 | 0 | 0 | 0 | — | — | 6 |
| gadtools | 19 | 19 | 0 | 0 | 0 | — | 0 of 2 | 0 |
| graphics | 163 | 163 | 0 | 0 | 0 | — | — | 27 |
| icon | 12 | 12 | 0 | 0 | 0 | 12 of 12 | — | 0 |
| iffparse | 40 | 40 | 0 | 0 | 0 | — | — | 0 |
| input.device | 1 | 1 | 0 | 0 | 0 | — | — | 0 |
| intuition | 124 | 124 | 0 | 0 | 0 | — | 3 of 3 | 67 |
| keymap | 4 | 4 | 0 | 0 | 0 | — | — | 6 |
| layers | 32 | 32 | 0 | 0 | 0 | 4 of 4 | — | 16 |
| locale | 24 | 24 | 0 | 0 | 0 | — | — | 4 |
| lowlevel | 15 | 15 | 0 | 0 | 0 | — | — | 0 |
| mathffp, mathtrans, four mathieee | 87 | 0 | 0 | 0 | 87 | — | — | 0 |
| misc.resource | 2 | 2 | 0 | 0 | 0 | — | — | 0 |
| nonvolatile | 7 | 7 | 0 | 0 | 0 | — | — | 3 |
| potgo.resource | 3 | 3 | 0 | 0 | 0 | — | — | 0 |
| ramdrive.device | 2 | 2 | 0 | 0 | 0 | — | — | 0 |
| realtime | 10 | 10 | 0 | 0 | 0 | — | — | 0 |
| rexxsyslib | 10 | 10 | 0 | 0 | 0 | 6 of 6 | 0 of 1 | 0 |
| timer.device | 5 | 5 | 0 | 0 | 0 | — | — | 2 |
| translator | 1 | 0 | 0 | 0 | 1 | — | — | 0 |
| utility | 38 | 32 | 0 | 0 | 6 | — | 1 of 5 | 37 |
| workbench | 7 | 7 | 0 | 0 | 0 | 8 of 8 | 1 of 1 | 0 |
| **Sum** | **1013** | **870** | 22 | **36** | **107** | **44 of 44** | **17 of 28** | **413** |

*"Same name" includes the deprecated ones. "Deprecated" counts only functions that kept their name; most of the `OBSOLETE…` functions of dos carry the mark too. "x of y": y functions were added in that era, x of them are in OS 4.*

The ReAction gadget and image classes of 3.5/3.9 are present too: 75 of their 77 functions; `ShowChooser()` and `HideChooser()` are missing. From 3.2, OS 4 lacks trackfile.device (8 functions), the listview class, and `HighlightSetFormat()` of texteditor.gadget.

## Missing by Name

| Library | 3.1 function | Instead |
|---|---|---|
| dos | `AbortPkt()` | nothing; never worked in 3.x either |
| exec | `OldOpenLibrary()` | `OpenLibrary()` |
| exec | `Debug()` | the DebugIFace of exec, `IExec->DebugPrintF()` |
| exec | `ChildFree()`, `ChildOrphan()`, `ChildStatus()`, `ChildWait()` | `NP_Child` and `NP_NotifyOnDeathSigTask` tags of `CreateNewProcTags()`; also gone from the 3.2 lists |
| utility | `SMult32()`, `UMult32()`, `SDivMod32()`, `UDivMod32()`, `SMult64()`, `UMult64()` | C operators on `int32` and `int64` |
| disk.resource | all six | no floppy controller to arbitrate |
| math libraries | all 87 | C floating point; the PowerPC has a hardware unit |
| translator | `Translate()` | nothing |

Functions of 3.2 that OS 4 does not have: `VolumeRequestHook()`, `SelectError()`, `DoShellMethodTagList()`, `ScanStackToken()` (dos; OS 4 has `SelectErrorOutput()`), `Strncpy()`, `Strncat()`, `SDivMod64()`, `UDivMod64()` (utility; OS 4 has `Strlcpy()`, `Strlcat()`), `SetDesignFontA()`, `ScaleGadgetRectA()` (gadtools), `GetRexxBufferFromMsg()` (rexxsyslib).

## Renamed

**asl.library.** `AllocFileRequest()`, `FreeFileRequest()` and `RequestFile()` are now `OBSOLETE_AllocFileRequest()`, `OBSOLETE_FreeFileRequest()` and `OBSOLETE_RequestFile()` `[SDK interfaces/asl.h]`. Use `AllocAslRequest()`, `FreeAslRequest()` and `AslRequest()`.

**dos.library.** Two different things happened. Seventeen functions got the prefix `OBSOLETE`, because their 32-bit sizes or fixed name lengths cannot be repaired. Sixteen were only renamed for consistency.

| Obsolete 3.x call | Use |
|---|---|
| `Seek()`, `SetFileSize()` | `ChangeFilePosition()`, `GetFilePosition()`, `ChangeFileSize()` (64 bit) |
| `Examine()`, `ExamineFH()` | `ExamineObjectTags()` |
| `ExNext()`, `ExAll()`, `ExAllEnd()` | `ObtainDirContextTags()`, `ExamineDir()`, `ReleaseDirContext()` |
| `CreateProc()` | `CreateNewProcTags()` |
| `Execute()` | `SystemTags()` |
| `DeviceProc()` | `GetDeviceProcFlags()` |
| `Exit()` | the C function `exit()` |
| `VFWritef()` | `VFPrintf()`, with C format strings `[Inferred]` from the function names; the autodoc gives no replacement |
| `SetVBuf()` | `SetFileHandleAttrTags()` |
| `SetOwner()` | `SetOwnerInfoTags()` |
| `InternalLoadSeg()`, `InternalUnLoadSeg()` | `LoadSeg()`, `UnLoadSeg()`; for HUNK files also hunk.library |
| `NewLoadSeg()` | `LoadSeg()` |

| 3.x name | OS 4 name |
|---|---|
| `DeleteFile()` | `Delete()` |
| `CurrentDir()` | `SetCurrentDir()` |
| `Flush()` | `FFlush()` |
| `UnGetC()` | `FUnGetC()` |
| `SetFileDate()` | `SetDate()` |
| `ReadLink()` | `ReadSoftLink()` |
| `GetConsoleTask()`, `SetConsoleTask()` | `GetConsolePort()`, `SetConsolePort()` |
| `GetFileSysTask()`, `SetFileSysTask()` | `GetFileSysPort()`, `SetFileSysPort()` |
| `GetCurrentDirName()`, `SetCurrentDirName()` | `GetCliCurrentDirName()`, `SetCliCurrentDirName()` |
| `GetProgramName()`, `SetProgramName()` | `GetCliProgramName()`, `SetCliProgramName()` |
| `GetPrompt()`, `SetPrompt()` | `GetCliPrompt()`, `SetCliPrompt()` |

*`[SDK dos/obsolete.h]`, `[AutoDoc dos.doc, dos.obsolete.doc]`. `dos/obsolete.h` defines all the old names of the second table as macros. It also maps 12 of the 17 names of the first table to their `OBSOLETE…` versions; `Exit()`, `VFWritef()`, `InternalLoadSeg()`, `InternalUnLoadSeg()` and `NewLoadSeg()` are left out.*

## Deprecated in exec.library

Of the 3.1 functions the header marks 22, and a compiler warns about each use `[SDK interfaces/exec.h]`:

| Group | Functions | Use |
|---|---|---|
| Memory | `AllocMem`, `FreeMem`, `AllocVec`, `AllocAbs`, `AllocEntry`, `Allocate`, `Deallocate`, `AddMemList` | `AllocVecTags()` with explicit `AVT_Type`, `AVT_Lock`, `AVT_Contiguous` |
| Pools | `CreatePool`, `DeletePool` | `AllocSysObjectTags(ASOT_MEMPOOL, …)` |
| Objects | `CreateMsgPort`, `DeleteMsgPort`, `CreateIORequest`, `DeleteIORequest` | `AllocSysObjectTags()` |
| 68k processor | `SetSR`, `GetCC`, `AllocTrap`, `FreeTrap`, `ObtainQuickVector`, `CacheClearU` | none, or `CacheClearE()` |
| Structures, stack | `InitStruct`, `StackSwap` | C initializers, `NewStackRun()` |

Not marked in the header but obsolete by the autodoc: `MakeLibrary()` (only for 68k libraries, use `CreateLibrary()`), and `CachePreDMA()` / `CachePostDMA()` (use `StartDMA()` / `EndDMA()`) `[AutoDoc exec.doc]`.

## Same Name, Different Behavior

| Function | On OS 4 | Evidence |
|---|---|---|
| `SetSR()`, `GetCC()` | raise an alert, return 0 | `[AutoDoc exec.doc]`, `[RE: exec 53.89]` |
| `ObtainQuickVector()` | always returns 0 | `[AutoDoc exec.doc]`, `[RE: exec 53.89]` |
| `AllocMem()` with `MEMF_CHIP` | succeeds; returns ordinary memory (`TypeOfMem()` = `0x180F`). On a Classic system it returns real chip memory (`0x0703`) | `[Live]`; [Classic PowerPC Cards](../01_hardware/classic_powerpc.md) |
| `AvailMem(MEMF_CHIP)` | 2097120 bytes, because the stock `S:Startup-Sequence` runs `SetPatch … ADDCHIPRAM=2`; it says nothing about what `AllocMem()` can give | `[Live]`, see [Memory](../03_exec/memory.md) |
| `Supervisor()` | calls a C function `f(struct ExecIFace *)` | `[AutoDoc exec.doc]` |
| `AddIntServer()` | numbers above 15 are system interrupts; the handler gets `ExceptionContext` | `[AutoDoc exec.doc]` |
| `SetFunction()` | changes a slot of the old jump table; native programs do not see the patch. For an interface there is `SetMethod()`, which its own autodoc advises against | `[AutoDoc exec.doc/SetMethod]`, [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md) |
| `WaitBlit()`, `OwnBlitter()`, `DisownBlitter()` | return at once without custom chips | `[RE: graphics 54.226]` |
| `VBeamPos()` | without custom chips a counter that rises by one per call | `[RE: graphics 54.226]`, `[Live: 0 1 2 3 4 5]` |
| `CMove()`, `CWait()`, `UCopperListInit()` | still build copper lists in memory; nothing executes them | `[RE: graphics 54.226]` |
| `GetSprite()` | hands out a sprite number; there is no hardware sprite | `[Live]` |
| `AllocBitMap()` | `Planes[0]` may point to chunky data, on a card behind an address the CPU should not assume | `[Live: 24-bit screen bitmap, 5120 bytes per row]` |
| `FattenLayerInfo()` | does nothing, returns `TRUE`, since V45 | `[AutoDoc layers.doc]`, `[RE: layers 54.12]` |
| `ThinLayerInfo()` | only frees a scratch list, since V45 | `[AutoDoc layers.doc]` |
| `LockRecord()`, `UnLockRecord()` | offset and length are `int64`, so a function pointer or wrapper with the 3.x prototype no longer fits; the 32-bit versions are `OBSOLETELockRecord()` and `OBSOLETEUnLockRecord()` | `[SDK interfaces/dos.h]` |
| `OBSOLETESeek()` on files over 2 GB | cannot express the position; the return value is ambiguous | `[AutoDoc dos.obsolete.doc]` |
| `OpenDevice("audio.device")` | a wrapper that plays through [AHI](../09_devices/ahi_audio.md) | `[RE: audio.device 53.3]`, `[Live]` |

graphics.library is the best example of the difference between name and function: it scores 163 of 163, and about a tenth of these calls stand for a blitter, a copper or sprites that an X5000 does not have.

## Declared but Not Implemented

A header can be newer than the system. In the reverse direction of the usual question, these methods of SDK 54.25 are **not usable** on FE Update 1 with dos 53.158 and exec 53.89:

| Case | Methods |
|---|---|
| The slot leads to one common routine that raises an alert and returns 0 | dos: `StartPart`, `DoPkt64`, `AsyncIO`, `WaitForChildExit`, `CheckForChildExit`, `GetContext`, `SetContext`, `GetFinalData`, `SetChildPID`, `GetCliEpilog`, `SetCliEpilog`, `RelativePath`, `SubLock` |
| The slot holds another function | dos: `DupCmdPathList` has the address of `OBSOLETESeek` |
| The live interface is shorter than the header | exec: `FindResidentTagList`, `GetSystemInfo`, `SetTaskAffinity`; dos: `HexToLongLong`, `StrToLongLong`; graphics: `SetRastColor`; utility: `SortList`, `SortMinList`; elf: `GetSOHandles`; usbresource: `USBResAddHook`, `USBResRemoveHook`; usbsys.device: ten methods, see [USB Stack](../09_devices/usb_stack.md) |

*Found by comparing the vector tables of the running system with the headers `[Live]`, `[RE]`. A call beyond the table jumps to whatever follows it: check `Data.PositiveSize` or the library version first, as [Interface Catalog](interface_catalog.md) shows.*

FE Update 2 (dos 54.112, exec 54.30) closes a part of the gaps. In FE Update 3 (dos 54.136, exec 54.57) every dos, exec, graphics, utility, elf and usbresource method of this table has a slot of its own `[Live]`. The [Interface Catalog](interface_catalog.md#slots-that-exist-but-do-nothing) has the state for each method; usbsys.device was not compared again.

## Modules on a Running System

The function count ignores whether a module exists. On the emulated X5000 every name was opened `[Live]`:

| 3.x module | X5000 with 4.1 FE | Comment |
|---|---|---|
| All libraries of the table except the next rows | present, native, interface `main` | |
| mathffp, mathtrans, four mathieee libraries | present, **no interface** | for 68k programs; some are still 68k code |
| bullet.library 44.1 | present, no interface | 68k code; ft2.library is the native font engine |
| nonvolatile.library | does not open | version 54.2 is a Kickstart module, but its initialization fails without a storage resource (`nvram.resource` or `bootsd.resource`), which the emulated machine lacks; a real X5000 was not tested `[Live: debug log]` |
| translator.library | absent | autodoc only |
| battclock, FileSystem resources | present | |
| battmem, card, cia, ciaa, ciab, disk, misc, potgo resources | absent | classic hardware |
| input, keyboard, timer, console, clipboard, ramdrive devices | present | |
| audio.device | on disk | client of AHI |
| printer, serial devices | on disk | |
| gameport.device | absent | joysticks belong to AmigaInput.library |
| parallel, narrator, trackdisk, scsi, cd devices | absent | |

Absent here does not mean absent everywhere: AmigaOS 4 also runs on Classic Amigas with PowerPC cards, and those systems carry the drivers of their hardware, many of them as 68k code: [Classic PowerPC Cards](../01_hardware/classic_powerpc.md#drivers-native-68k-patched).

Block devices have the largest practical difference. The X5000 has no `scsi.device` and no `trackdisk.device`; its disks belong to `p5020sata.device` and to USB. The *protocol* survived: the new devices still answer as type "trackdisk" with the commands of that family; [Device Model](../09_devices/device_model.md) lists them. A program must take the device name from the DOS list or from the user.

## New in OS 4

| Area | Methods or modules |
|---|---|
| exec | interfaces, tagged memory allocation, mutexes, named memory, item pools, AVL trees, DMA lists, trackables, `MMUIFace`, `DebugIFace` |
| dos | 64-bit file access, directory contexts, notification of processes and DOS list, segment tracking, process IDs |
| utility | skip lists, splay trees, SHA-1, UTF-8 and UCS-4, `Strlcpy()`, `Random()` |
| graphics | `CompositeTagList()`, bitmap locking to a board, `RectFillColor()`, overlay (PIP) windows |
| intuition | BOOPSI calls as methods, GUI preferences, gradients, screen notification |
| layers | per-layer and per-window alpha, shape changes, backfill hooks |
| expansion | the `pci` interface, `GetMachineInfo()` |
| New modules with interfaces | Picasso96API, Warp3D, elf, hunk, application, screenblanker, diskio, filesysbox, mounter, usbsys, usbfd, usbhcd, camd, AmigaInput, AmiSSL, expat, z, bzip2, lzma, timezone, timesync |
| Resources | fsldma, i2c, bootsd, nvram, xena, performancemonitor |

## Pitfalls

- **Counting names is not testing.** `GetCC()` compiles, links, runs, and raises an alert. Read the behavior table before trusting a clean build.
- **An open that failed in 3.x could be ignored.** Programs that open `gameport.device` or `ciaa.resource` without a check worked on every Amiga ever built. On the X5000 the result is `NULL`; Classic systems have both, and the Pegasos II has `gameport.device` `[Live]`.
- **Private use of public structures.** The lists say nothing about fields. `struct GfxBase` still has its chip fields: `ChipRevBits0` read `0x1F` on a machine without a chipset `[Live]`. It cannot be used to detect one.
- **3.2 code does not port by name either.** A program that uses `ErrorOutput()` works on both; one that uses `SelectError()` does not.

## References

- SDK 54.25: `include/interfaces/*.h`, `dos/obsolete.h`
- AutoDocs: `exec.doc`, `dos.doc`, `dos.obsolete.doc`, `graphics.doc`, `layers.doc`, `utility.doc`, `asl.doc`
- NDK 3.1, `fd/*_lib.fd`; NDK 3.2 Release 4, `FD`, `SFD`, `Autodocs`, `ReleaseNotes/intuition-RelNotes`: <https://www.hyperion-entertainment.com/>
- Live and disassembly checks: AmigaOS 4.1 FE on the emulated X5000

## See Also

- [AmigaOS 4 for 3.x Programmers](../00_overview/os4_for_3x_programmers.md)
- [Interface Catalog](interface_catalog.md)
- [Module Versions](module_versions.md)
- [Petunia and 68k Code](../04_executables/petunia_68k.md)
