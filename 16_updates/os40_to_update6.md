[← Home](../README.md) · [Updates and Releases](README.md)

# From 4.0 to 4.1 Update 6 — Changes Library by Library

> **Type**: reference
> **Applies to**: AmigaOS 4.0 for Classic (2007), 4.1 with Update 2 for Classic (2011), 4.1 Updates 3 to 6 (2011–2012)

## Overview

Version, stated change and change in the code for each important module between the 4.0 disc and Update 6, the last package before the Final Edition. The read-me files of these packages are short: Update 3 has a list of keywords, Update 6 has none. Most of what follows therefore comes from comparing the files. Dates, prerequisites and the version table are in the [Release Matrix](release_matrix.md); the next step is in [Final Edition and FE Update 1](final_edition_and_update1.md).

"Update 3" in this article is the update of **August 2011**, not FE Update 3 of 2025.

## How to Read the Tables

| Column | Meaning |
|---|---|
| Stated | what the read-me of the package says, paraphrased. It is a claim of the publisher |
| In the code | a difference found by comparing the two files `[RE]`. "–" means that nothing was identified, not that nothing changed |

Nothing in this article was tested on a running 4.0 or 4.1 system before the Final Edition: such a guest was not available. Where a behavior was checked on FE Update 1, the text says so.

Method: functions were compared after removing addresses that the linker fills in. Many kernels and libraries of 4.1 still have their symbol tables, so changed functions can be named. In kernels of the same platform the result is sharp: Update 3 changed six named functions of the Classic kernel. When a module was built with another compiler, nearly all functions differ, and the count says nothing about real changes; such modules are marked "rebuilt".

Two gaps limit the article. The first edition of 4.1 (2008) and its Update 1 were not available, so the step from 4.0 to Update 2 contains three releases at once. And that step was compared on the Classic discs only.

## 4.0 Classic to 4.1 Update 2

There is no change log for this step. The "stated" features are those of the announcements collected in [History](../00_overview/history.md#2008-to-2012-version-41): paging, hardware compositing, JXFS, Cairo, notifications, `AppDir:`, shadows and fading.

| Module | 4.0 | 4.1 U2 | In the code |
|---|---|---|---|
| kernel | 52.15 | 53.16 | the pager gets a page cache: about 40 new functions named `page_cache_*`, `pager_*`, `rampager_*`, `diskpager_*`. The pager itself is older: 52.15 has `pager.resource` and page-in and page-out functions for a disk partition. New is also a backend that pages to Zorro memory, with the kernel option `NORAMPAGER`. Stack traces with symbol names. New debugger commands for memory map, page statistics and alignment. **The number of exec slots stays at 244** |
| dos | 52.22 | 53.58 | slots 282 → 293; `LockTagList`, `LockTags`, `GetPID`, `AddBuffers` and the new `FlushVolume` get code, the other ten new slots are empty. The code of 53.48, the file in the Kickstart drawer of the disc, is larger by almost a quarter |
| elf | 52.4 | 53.12 | a message when a shared object cannot be loaded; a program with an unresolved symbol is suspended with a message at run time. The search in `PROGDIR:SObjs` is older, 52.4 has it |
| ramlib | 52.1 | 53.10 | rewritten: 6 KB → 11 KB. A second process, `ramlib.support`, expunges libraries when memory is low. The current directory and the drawer of the program are now searched as `CURRDIR:` and `PROGDIR:`; 52.1 searched the same places with their locks |
| graphics | 52.1 | 53.4 | `CompositeTagList`, `CompositeTags`; 320 of 511 functions identical |
| layers | 52.1 | 53.5 | slots 52 → 63: `ComposeLayers`, `ChangeLayerAlpha`, `SetForegroundAlpha`, `SetLayerOpaqueness` and others. The code grew by half |
| intuition | 52.4 | 53.30 | settings for shadows and window frames; `ActivateGadget` is implemented differently. 234 slots before and after |
| ATIRadeon.chip | 52.6 | 53.20 | 64 KB → 94 KB of code with the compositing part |
| asl | 52.5 | 53.38 | rewritten on ReAction classes; `AslControl` |
| workbench | 52.8 | 53.25 | 334 KB → 415 KB of code |
| icon | 52.4 | 53.12 | 84 of 208 functions identical, the rest changed or new |
| usbsys, usbresource | 52.8 | 53.6 | rewritten and smaller; `USBAllocObject`, `USBFreeObject` |
| Warp3D | 52.1 | 53.1 | rebuilt; first W3D_Permedia2 driver, 52.30 |
| minigl, mglut | 1.4 | 2.2 | about 120 new slots in minigl |
| console, con-handler | 52.4, 52.3 | 53.1, 53.1 | nearly the same size; no new feature found |
| timer.device, env-handler | 52.4, 52.2 | 53.1, 52.2 | rebuilt; env-handler is not even that |

New files `[RE]`: JXFileSystem 4.34, four SATA and PATA drivers (`sii0680ide`, `sii3112ide`, `sii3114ide`, `sii3512ide` 53.3), x86emu.resource, wbstartup.library, expat.library, z.library, Ringhio with its preferences, launch-handler, AsyncWB, RAWBInfo and DefIcons in a new place, and about 25 shared objects from Cairo to SQLite. Missing against the 4.0 disc: YAM, Epistula, DvPlayer and avcodec.library.

**Not new, although the strings suggest it:** a library in the drawer of the program or in its `Libs` drawer is found by `OpenLibrary()` without a path in 4.0 too. ramlib 52.1 has no string `PROGDIR:`, but it reads `pr_CurrentDir` and `pr_HomeDir` of the caller, makes first the one and then the other its own current directory, and tries the plain name, `libs/` and `classes/` in each `[RE]`. See [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md).

## Update 3 (August 2011)

Everything here is compared with the 4.1 Update 2 disc for Classic.

| Module | Before | After | Stated | In the code |
|---|---|---|---|---|
| kernel | 53.16 | 53.22 | various fixes for stability | six functions of the Classic kernel changed, among them `_impl_AddTask`, `_impl_PageMap`, `_impl_AllocNamedMemory` and the function that unlocks memory, see [below](#three-kernels-and-one-memory-lock) |
| dos | 53.58 | 53.76 | better stability and speed | about 415 new strings against 53.48. Public functions now check their arguments and print a message with the name of the calling process. Slots 293 → 300; `ObtainConsoleData`, `NameFromPort`, `SameFH`, `Serialize` and others get code. Special cases for two old programs, Miami and FinalCalc |
| elf | 53.12 | 53.14 | shared object issues fixed | 96 of 125 functions identical |
| ramlib | 53.10 | 53.19 | – | loading split into `Load_Seg` and `Find_Seg_RomTag`; almost every function edited. **Not in the read-me** |
| newlib | 53.10 | 53.18 | – | 636 of 1000 functions identical |
| usbsys, usbresource | 53.6 | 53.11 | USB 2.0 | `USBLogPrintf`, `USBScan`, `USBScanA` |
| ehci, ohci, uhci | – | 53.15, 53.18, 53.7 | USB 2.0 (EHCI) | the OHCI and UHCI drivers are new names in the archive too |
| massstorage | 53.6 | 53.13 | – | messages for SCSI sense keys; two variables, `usb_massstorage_limit_64` and `usb_massstorage_ignore`; needs usbsys 53.9 |
| keyboard.device | 52.1 | 53.5 | AmigaOne keyboards with key swap | says "non Classic Amiga release"; reads `kbddev_*` variables from the firmware |
| keymap | 53.1 | 53.3 | Finnish keyboard | – |
| IDE and SATA drivers | 53.3 | 53.8 | updated | – |
| i2c.resource, Sam440 and Sam460 | – | 53.2 | I2C support | new file |
| SiliconMotion502.chip, Sam460ex | – | 53.9 | better Sam460ex support | new file |
| intuition | 53.30 | 53.32 | updated | 1247 of 1334 functions identical |
| layers, ATIRadeon.chip | 53.5, 53.20 | 53.6, 53.23 | faster 2D graphics | 165 of 191 layers functions identical |
| rtg | 41.4340 | 41.4355 | faster 2D graphics | – |
| application | 53.10 | 53.12 | notifications | 70 KB → 91 KB |
| workbench | 53.25 | 53.37 | – | – |
| Warp3D, R200, Radeon drivers | 53.1, 53.3, 53.3 | 53.7, 53.9, 53.6 | updated and improved | – |
| version.library | 53.2 | 53.7 | one consistent release string with the update number | `GetReleaseString` gets a new implementation; localized variants appear |
| MUI | 20.2309 | 20.2328 | prepared for MUI 4.0 programs | – |

Two limits are stated and stayed true through Update 6: Classic Amigas get no USB 2.0, and on the Sam460ex the EHCI driver switches the OHCI driver off because both cannot run at once on that chip.

## Update 4 (December 2011)

| Module | Before | After | Stated | In the code |
|---|---|---|---|---|
| kernel | 53.22 | 53.25 | problem in low-memory situations fixed | on Classic, four existing functions changed. Two are real edits: the unlock function, see [below](#three-kernels-and-one-memory-lock), and one that updates resources. `ReadTaskContext` and `WriteTaskContext` are new for the debug interface; the autodoc marks the first as V53.25 `[AutoDoc]` |
| dos | 53.76 | 53.90 | **nothing** | the largest unstated change of the update, see [below](#update-4-made-dos-ready-for-vector-ports) |
| elf | 53.14 | 53.17 | programs with shared objects misbehaved at unloading | `Elf32_CloseSOLib` tests the use count before it walks the dynamic section, not inside the loop. Opening and closing a shared object now call the debug hook of the task |
| layers | 53.6 | 53.7 | – | 5 of 187 functions changed |
| intuition | 53.32 | 53.35 | gadget proportions on wide screens | 72 of 1334 functions changed |
| button, colorwheel, getfont, getscreenmode, gradientslider, scroller | | 53.15, 53.6, 53.9, 53.8, 53.6, 53.13 | same item | exactly two changed functions in each: a small common fix, as stated `[Inferred]` |
| listbrowser, texteditor, clicktab, window.class | | 53.52, 53.19, 53.39, 53.48 | – | 7 to 18 changed functions |
| usbsys | 53.11 | 53.12 | several USB issues | asks a device three times for its descriptor before it gives up |
| ehci, ohci, uhci | 53.15, 53.18, 53.7 | 53.17, 53.19, 53.12 | same item | ehci lost its limit of seven ports; uhci shrank from 49 KB to 38 KB |
| 3DLabsPermedia2.chip | 7.28 | 7.30 | swapped colors fixed | 19 changed functions |
| shell | 53.7 | 53.9 | – | the template of `IF` got `LT` and `LE`; another built-in command now reads its argument to the end of the line. **Not in the read-me** |
| bsdsocket | 4.292 | 4.302 (13.9.2010) | much better DHCP | the file is 15 months older than the update |
| locale, popupmenu | 53.3, 53.5 | 53.4, 53.8 | – | **not in the read-me** |
| workbench | 53.37 | 53.42 | nameless drawer icons; wrong sizes in text mode | – |
| WBRun | 53.2 | 53.4 | inconsistent behavior fixed | – |
| scsi.device patch, Classic | – | 1.4 | swap on SCSI drives | PowerPC modules for A1200, A4000 and A4000T |

The archive also has the drawer `Emulation` with ROM and Workbench files of AmigaOS 3.x, and RunInUAE.

## Update 5 (August 2012)

| Module | Before | After | Stated | In the code |
|---|---|---|---|---|
| kernel | 53.25 | 53.34 | DMA copy on Sam440EP and Sam460ex | confirmed: `dma4xx_memcpy`, see [below](#dma-copy-in-update-5). Unstated: `DropInterface` and `AllocSysObject` changed on **all** machines, see [below](#two-silent-changes-in-exec); on the two Sam boards also the set-up of CPU, MMU and L2 cache |
| dos | 53.90 | 53.112 | **nothing** | record locks rewritten; a packet emulation for `ExNext()`; warnings for wrong use of `ExamineDir()`; three new empty slots |
| elf | 53.17 | 53.18 | programs with shared objects crashed at exit | rebuilt, 114 of 130 named functions differ, so the fix could not be identified. The check for a relocation outside of its section is not new; 52.4 has the same message |
| rtg | 41.4355 | 53.28 | DMA copy | copy routines per CPU: AltiVec, PA6T, PPC440EP, PPC460EX, 74xx. The code that programs the DMA controller was in 41.4355 already |
| PCIGraphics.card | 53.2 | 53.4 | – | device IDs of Radeon HD 5000 to 7600. **Not in the read-me** |
| Picasso96API | 2.359 | 53.4 | – | same functions under a new version line |
| IDE and SATA drivers | 53.8 | 53.15 | UDMA by default, except on the AmigaOne XE and Micro | additional PIO and non-data commands |
| keyboard.device | 53.5 | 53.10 | – | 9 KB → 12 KB |
| nonvolatile | 53.2 | 53.5 | – | – |
| SmartFilesystem | 1.286 | 1.290 | – | warns when it is called through `DoPkt32` in a dangerous way |
| shell | 53.9 | 53.12 | – | 11 changed functions |
| bsdsocket | 4.302 | 4.307 | – | rebuilt |
| Warp3D, R200, Radeon, Permedia2 | 53.7, 53.9, 53.6, 52.36 | 53.13, 53.16, 53.15, 52.42 | drivers much improved | drivers got smaller; about 30 new functions in R200 and Radeon |
| pthreads | 53.7 | 53.9 | – | **not in the read-me** |
| camd.library | – | 53.2 | new | new file |
| catweasel.device, catweaselsid.device, joystick driver | – | 53.1 | new | new files |
| sm502.audio, Mixer | – | 6.3, 1.32 | sound on the AmigaOne 500 | new file |
| Startup-Sequence, Network-Startup | | 53.10, 53.2 | network starts in the background | new script |

The read-me names one exception to UDMA, and the documentation in the same archive agrees: `a1ide.device` uses the best PIO mode unless the firmware variable `a1ide_xfer` asks for more `[RE]`.

## Update 6 (November 2012)

Twelve program files, among them the Installation Utility twice; no kernel, no list of fixes.

| Module | Version | Purpose |
|---|---|---|
| AmiUpdate, with CopyStore, System_Rollback and RebootDeamon | 2.22, with 2.6, 2.1 and 2.2 | online updates |
| update.library | 53.9 | new |
| `Prefs/Updates` | 53.6 | location of the rollback drawer, schedule |
| workbench | 53.45 → 53.49 | menu item "Update software…"; also a string for the removal of an incomplete item in the requester |
| version.library | 53.10 → 53.11 | release name |
| Installation Utility | 53.9 → 53.11 | |
| sb600ide.device, xena.resource (X1000 only) | 53.15, 53.1 | first files for the X1000 in this series |
| Kicklayouts | 53.5 to 53.8 | one per machine |

From here on, components were delivered one by one `[Web]` ([amiga-news.de](https://amiga-news.de/en/news/AN-2012-12-00001-EN.html)). That is why the Final Edition of 2014 contains many versions that no package had before.

## The Changes in Detail

### Three Kernels and One Memory Lock

Locked memory must not be paged out. Each page has a lock count, and unlocking must visit the same pages as locking. `LockMem()` and `UnlockMem()` find the memory area of an address and call the lock or unlock method of that area. The unlock method, `vmarea_unlockmemory` in the symbol table, had wrong loop bounds twice `[RE]`:

| Kernel | Release | First page | Number of pages | Effect |
|---|---|---|---|---|
| all | lock method, for comparison | `address & ~0xFFF` | `(size + 0xFFF) >> 12` | |
| 52.15, 53.16 | 4.0 Classic, Update 2 | `address & 0xFFF`, the offset instead of the page | always 0 | the loop never runs: **no page is unlocked** |
| 53.22 | Update 3 | `address & ~0xFFF` | `(size + 0x1000) >> 12` | one page too many when the size is a multiple of 4096 |
| 53.25, 53.34 | Updates 4, 5 | `address & ~0xFFF` | `(size + 0xFFF) >> 12` | the same pages as the lock method |

For a block of two whole pages, 8192 bytes, the formulas give 0, 3 and 2 pages:

<img src="assets/unlock_page_counts.svg" width="1000" alt="Pages visited when 8192 aligned bytes are unlocked: none in 52.15 and 53.16, three in 53.22, the right two in 53.25 and 53.34. Below, 4096 bytes that start in the middle of a page touch two pages and only the first is visited">

*Calculated from the loop bounds in the table, `vmarea_unlockmemory` of the kernels named `[RE]`; not run.*

- Up to 53.16 every locked page stays locked. A system with swap slowly loses memory that it could page out.
- In 53.22 the lock count of the next page is lowered. If somebody else had locked that page, it can be paged out too early.
- The read-me of Update 4 says that a kernel problem in low-memory situations was fixed. On Classic, the step from the 53.22 row to the 53.25 row is the only edit of memory code in that kernel, so it is probably this fix `[Inferred]`.

One flaw is left in 53.34, for locking and unlocking alike. The count ignores the offset of the start address, and `UnlockMem()` passes the address on without aligning it: 4096 bytes that begin in the middle of a page cover two pages, and only the first is visited `[RE]`. A driver that locks memory for these kernels is safe with page-aligned buffers. The kernels of the Final Edition have no symbols, and the function was not followed there. See [Virtual Memory and the Pager](../03_exec/virtual_memory_pager.md).

### Two Silent Changes in exec

Both came with kernel 53.34 in Update 5, on all six machines, and neither is in the read-me `[RE]`.

**Reference counts.** The default `Obtain()` and `Release()` of an interface returned the count from *before* the call. Since 53.34 they return the *new* count. `DropInterface()` uses that kind of information: after the release it looks at the count, and if it is zero, the interface is a clone and `IFLF_CLONE_EXPUNGE` is set, it calls `Expunge()`. Before, `DropInterface()` called `Release()` and nothing else.

**Cleared system objects.** `AllocSysObject()` allocated hooks, nodes, memory pools and interrupts without `MEMF_CLEAR`. Since 53.34 it adds the flag. Extra space that a program asks for, for example with `ASOHOOK_Size`, is zero from Update 5 on and random before.

Both behaviors were checked on FE Update 1 (exec 53.89), FE Update 2 with Hotfix (54.30) and FE Update 3 (54.57) `[Live]`: `Obtain()` returned 32 when the count went from 31 to 32, and in 200 hooks of 256 bytes no byte behind `struct Hook` was set, while `AllocVecTags()` without a clear tag returned old contents 200 times out of 200.

Advice: do not use the result of `Obtain()`, and clear your part of a system object yourself if the program shall run on anything older than Update 5.

### Update 4 Made DOS Ready for Vector Ports

A vector port lets dos call functions of a file system directly instead of sending packets; [DOS Internals](../05_dos/dos_internals.md) explains the mechanism. The read-me of Update 4 does not mention dos. The file has a new function `Get_FSVP`. It tests whether a message port has the node type 28, which the SDK calls `NT_FILESYSTEM` `[SDK exec/nodes.h]`, and whether the table of vectors has the wanted version. More than 40 public functions ask it before they do their work `[RE]`, from `Open`, `Read` and `Write` over `ExamineDir`, `Rename` and `SetComment` to `GetDiskInfo` and `StartNotify`. When it finds nothing, the function sends a packet as before `[Inferred]` from the code around the call in `Open`.

The same version implements `IsFileSystemPort`, `InhibitPort`, `FormatPort`, `SerializePort` and `FlushVolumePort`, and gives the record locks 64-bit offsets. So the vector-port interface was in the field three years before the Final Edition, whose ram-handler uses it.

**Slots come before their code.** From release to release dos shows the same pattern: a slot first points to a common empty function, and the next release fills it `[RE]`.

| dos | Slots | Slots that got code | New empty slots |
|---|---|---|---|
| 53.48 (disc) | 289 | `AddBuffers` | `FlushVolume`, `ObtainConsoleData` to `DevNameFromPort` |
| 53.58 (Update 2) | 293 | `LockTagList`, `GetPID`, `FlushVolume` | `SameFH`, `LockRecord` and `UnLockRecord` with 64 bits, `IsFileSystemPort` |
| 53.76 (Update 3) | 300 | `ObtainConsoleData`, `NameFromPort`, `DevNameFromPort`, `SameFH`, `Serialize` | `InhibitPort` to `FlushVolumePort`, `FileHandleScan`, `GetFileSystemVectorPort`, `ResolvePath` |
| 53.90 (Update 4) | 307 | the five `…Port` functions, 64-bit record locks | `WriteProtectVolumePort`, `AsyncIO`, `WaitForChildExit`, `GetContext`, … |
| 53.112 (Update 5) | 310 | none | `GetFinalData`, `SetChildPID`, `GetCliEpilog` |

For a program this means that a non-`NULL` method pointer proves nothing. Test the version that the autodoc names.

### DMA Copy in Update 5

The kernels for the Sam440EP and Sam460ex have a function `Internal_MemCpy4xx`, and `CopyMem()` and `CopyMemQuick()` lead to it `[RE]`. It gives the work to the DMA controller of the chip when all conditions hold:

| Condition | Otherwise |
|---|---|
| size is even and larger than 65,535 bytes | copy by CPU |
| source and destination are aligned to 4 bytes | copy by CPU |
| the destination does not begin inside the source block | copy by CPU |

Larger blocks are cut into pieces of 2 MB. The function runs in the context of the caller, so a big copy still blocks the calling task. No measurement was made here.

### Shared Objects: Three Fixes in Three Updates

Each of the Updates 3, 4 and 5 states a fix for shared objects. The code supports the second claim: in 53.17 the walk through the dynamic section, which releases dependent objects, happens only when the use count has reached zero `[RE]`. For the third nothing was identified, because 53.18 was built differently and nearly every function differs. Whether all crashes at exit are gone is not tested here. Since 53.17 a debugger is told about shared objects: the debug hook of a task gets `DBHMT_SHAREDOBJECTOPEN` and `DBHMT_SHAREDOBJECTCLOSE` `[RE]` `[SDK exec/exectags.h]`.

## Changes That No Read-Me Mentions

| Update | Change |
|---|---|
| 3 | ramlib reworked; usbsys got `USBScan`; massstorage got two firmware variables |
| 4 | DOS uses vector ports; `IF` understands `LT` and `LE`; new locale and popupmenu libraries |
| 5 | new meaning of the result of `Obtain()`; cleared system objects; DOS packet emulation; Radeon HD IDs; new pthreads |
| 6 | the X1000 driver for its SATA ports |

`[RE]`. When software behaves differently after one of these updates, look here before you suspect the program.

## Not Known

- What 4.1 (2008), the Quick Fix and Update 1 changed individually.
- Whether the machines other than Classic had the same modules in Update 2.
- Behavior on a running system for everything that is marked `[RE]` only.
- The reason for the rebuilt elf.library in Update 5.

## References

- Discs: 4.0 Classic 52.21 (19.11.2007); 4.1 with Update 2 Classic 53.46 (13.4.2011).
- Archives of 4.1 Updates 3, 4, 5 and 6: ReadMe files, `install.py`, modules.
- SDK 54.25: `exec/interfaces.h`, `exec/exectags.h`; autodoc `exec.doc`
- Hyperion Entertainment: [Update 3](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/145-amigaos41update3), [Update 4](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/146-amigaos41update4)
- [AmigaOS 4.1 Update 5](https://www.amigaos.net/content/125/amigaos-41-update-5) (amigaos.net)
- [Update 6 released](https://amiga-news.de/en/news/AN-2012-12-00001-EN.html) (amiga-news.de)

## See Also

- [Kernel and DOS History](kernel_dos_history.md): the same modules up to FE Update 3
- [Drivers and Network History](drivers_network_history.md)
- [Release Matrix](release_matrix.md)
- [Graphics and GUI History](graphics_gui_history.md): graphics, Intuition and ReAction across all releases
- [Shared Objects](../04_executables/shared_objects.md)
- [Interface Catalog](../15_references/interface_catalog.md): slots of the reference system, with empty ones marked
- [Block Storage](../09_devices/block_storage.md)
