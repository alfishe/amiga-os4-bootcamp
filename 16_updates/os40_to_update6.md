[← Home](../README.md) · [Updates and Releases](README.md)

# From 4.0 to 4.1 Update 6 — Changes Library by Library

<!-- type: reference -->

> **Applies to**: AmigaOS 4.0 for Classic (2007), 4.1 with Update 2 for Classic (2011), 4.1 Updates 3 to 6 (2011–2012)

## Overview

This article lists what changed between AmigaOS 4.0 for Classic Amigas (2007) and Update 6 of AmigaOS 4.1 (2012), the last package before the Final Edition. The first part has one table per package with the version of each module before and after, what the read-me states and what a comparison of the files showed. The second part explains the changes that matter to a programmer, many of which no read-me mentions. Dates, prerequisites and the version table are in the [Release Matrix](release_matrix.md); the next step is in [Final Edition and FE Update 1](final_edition_and_update1.md).

## The Packages at a Glance

"Update 3" in this article is the update of **August 2011**, not FE Update 3 of 2025.[^glance]

| Package | Date | exec | dos | Main content |
|---|---|---|---|---|
| [4.0 for Classic](#40-classic-to-41-update-2) | November 2007 | 52.15 | 52.22 | complete system for Classic Amigas with a PowerPC card |
| [4.1 with Update 2](#40-classic-to-41-update-2), Classic | May 2011 | 53.16 | 53.58 | complete system: paging to disk and Zorro memory, compositing, notifications, JXFS |
| [Update 3](#update-3-august-2011) | August 2011 | 53.22 | 53.76 | USB 2.0, I2C on the Sam boards, argument checks in DOS |
| [Update 4](#update-4-december-2011) | December 2011 | 53.25 | 53.90 | DOS calls file systems through vector ports, ROM files of old Amigas for UAE, fixes |
| [Update 5](#update-5-august-2012) | August 2012 | 53.34 | 53.112 | DMA copy on two Sam boards, UDMA by default, camd.library |
| [Update 6](#update-6-november-2012) | November 2012 | 53.34 | 53.112 | online updates with AmiUpdate |

The packages came with a few lines of text, Update 6 with no list of fixes at all. Some of the changes that matter most to a programmer therefore appear nowhere: a different result from `Obtain()`, cleared system objects, a DOS that calls file systems directly.

## Package by Package

The following tables put two things next to each other. "Stated" paraphrases the read-me and is a claim of the publisher. The read-me files list features and almost never name a module or a version, and each calls its list "not necessarily complete"; which module an entry belongs to is therefore often our assignment, for example for "Faster 2D graphics support". "In the code" is a difference found by comparing the two files; a dash there means that nothing was identified, not that nothing changed. "Rebuilt" marks a module made with another compiler: nearly all its functions differ, and the count says nothing about real changes.[^method]

The matrix shows all packages at once, for the modules that a programmer meets most often:

<img src="assets/updates_3_to_6_matrix.svg" width="1000" alt="Matrix of eighteen modules against the packages 4.0, 4.1 Update 2 and Updates 3 to 6 with the version in each package; cells of the updates are marked as stated in the read-me, silent, stated in part or new file; dos 53.90 and 53.112, ramlib 53.19, the shell and bsdsocket 4.307 are silent, and Update 6 touches only workbench and version.library">

*Look for the dashed cells: these versions arrived without a word in the read-me, and two of them, dos 53.90 and kernel 53.34, changed behavior that programs can see. The matrix is a selection; the tables below have every module.*[^matrix]

None of the systems before the Final Edition was run for this article.

### 4.0 Classic to 4.1 Update 2

This step holds three releases at once, because neither the first 4.1 of 2008 nor its Update 1 was available, and it was compared on the Classic discs only. It has no change log. What was new is known from announcements, collected in [History](../00_overview/history.md#2008-to-2012-version-41): paging, hardware compositing, JXFS, Cairo, notifications, `AppDir:`, shadows and fading.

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

New files are JXFileSystem 4.34, four SATA and PATA drivers (`sii0680ide`, `sii3112ide`, `sii3114ide`, `sii3512ide` 53.3), x86emu.resource, wbstartup.library, expat.library, z.library, Ringhio with its preferences, launch-handler, AsyncWB, RAWBInfo and DefIcons in a new place, and about 25 shared objects from Cairo to SQLite. Gone since the 4.0 disc are YAM, Epistula, DvPlayer and avcodec.library.

The strings of ramlib suggest one more novelty that is none. 53.10 contains `PROGDIR:` and 52.1 does not, but 4.0 too finds a library in the drawer of the program or in its `Libs` drawer when `OpenLibrary()` gets no path. ramlib 52.1 reads `pr_CurrentDir` and `pr_HomeDir` of the caller, makes first the one and then the other its own current directory, and tries the plain name, `libs/` and `classes/` in each. See [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md).

### Update 3 (August 2011)

The repair of `UnlockMem()` is one of six changed functions in the Classic kernel; dos got the larger share of the work and now complains, with the name of the calling process, when it is given bad arguments. "Before" is the 4.1 Update 2 disc for Classic.

| Module | Before | After | Stated | In the code |
|---|---|---|---|---|
| kernel | 53.16 | 53.22 | various fixes for stability | six functions of the Classic kernel changed, among them `_impl_AddTask`, `_impl_PageMap`, `_impl_AllocNamedMemory` and the function that unlocks memory, see [below](#unlockmem-wrong-page-counts-up-to-update-3) |
| dos | 53.58 | 53.76 | better stability and speed | about 415 new strings against 53.48. Public functions now check their arguments and print a message with the name of the calling process. Slots 293 → 300; `ObtainConsoleData`, `NameFromPort`, `SameFH`, `Serialize` and others get code. Special cases for two old programs, Miami and FinalCalc |
| elf | 53.12 | 53.14 | shared object issues fixed | 96 of 125 functions identical |
| ramlib | 53.10 | 53.19 | – | loading split into `Load_Seg` and `Find_Seg_RomTag`; almost every function edited. **Not in the read-me** |
| newlib | 53.10 | 53.18 | – | 636 of 1000 functions identical |
| usbsys, usbresource | 53.6 | 53.11 | USB 2.0 | `USBLogPrintf`, `USBScan`, `USBScanA` |
| ehci, ohci, uhci | – | 53.15, 53.18, 53.7 | USB 2.0 (EHCI) | the OHCI and UHCI drivers are new names in the archive too |
| massstorage | 53.6 | 53.13 | – | messages for SCSI sense keys; two variables, `usb_massstorage_limit_64` and `usb_massstorage_ignore`; needs usbsys 53.9 |
| keyboard.device | 52.1 | 53.5 | AmigaOne keyboards | says "non Classic Amiga release"; reads `kbddev_*` variables from the firmware |
| keymap | 53.1 | 53.3 | Finnish keyboard; the firmware variable `keymap_swapaltamiga`, set to `on`, turns on the Boing key swap for AmigaOne keyboards | the name of the variable is in this library, not in keyboard.device |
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

The read-me also names new AmiSSL certificates, and a sound driver for the Sam460ex that is not in the archive; the first one came with Update 5.

Three limits are stated, and the read-me files repeat them up to Update 6:[^readme]

- Classic Amigas get no USB 2.0.
- On the Sam460ex the EHCI driver switches the OHCI driver off, because an error in the chip prevents both from running at once.
- An AmigaOne keyboard on an Amiga 1200 with a Lyra adapter may need the adapter reset to its factory defaults. The key swap of the adapter is then off, and that of AmigaOS takes its place.

### Update 4 (December 2011)

| Module | Before | After | Stated | In the code |
|---|---|---|---|---|
| kernel | 53.22 | 53.25 | problem in low-memory situations fixed | on Classic, four existing functions changed. Two are real edits: the unlock function, see [below](#unlockmem-wrong-page-counts-up-to-update-3), and one that updates resources. `ReadTaskContext` and `WriteTaskContext` are new for the debug interface; the autodoc `exec.doc` marks the first as V53.25 |
| dos | 53.76 | 53.90 | **nothing** | the largest unstated change of the update, see [below](#dos-5390-file-systems-called-through-vector-ports) |
| elf | 53.14 | 53.17 | programs with shared objects misbehaved at unloading | `Elf32_CloseSOLib` tests the use count before it walks the dynamic section, not inside the loop. Opening and closing a shared object now call the debug hook of the task |
| layers | 53.6 | 53.7 | – | 5 of 187 functions changed |
| intuition | 53.32 | 53.35 | gadget proportions on wide screens | 72 of 1334 functions changed |
| button, colorwheel, getfont, getscreenmode, gradientslider, scroller | | 53.15, 53.6, 53.9, 53.8, 53.6, 53.13 | same item as the row above | exactly two changed functions in each, apparently the small common fix that is stated |
| listbrowser, texteditor, clicktab, window.class | | 53.52, 53.19, 53.39, 53.48 | – | 7 to 18 changed functions |
| usbsys | 53.11 | 53.12 | several USB issues | asks a device three times for its descriptor before it gives up |
| ehci, ohci, uhci | 53.15, 53.18, 53.7 | 53.17, 53.19, 53.12 | same item as the row above | ehci lost its limit of seven ports; uhci shrank from 49 KB to 38 KB |
| 3DLabsPermedia2.chip | 7.28 | 7.30 | swapped colors fixed | 19 changed functions |
| shell | 53.7 | 53.9 | – | the template of `IF` got `LT` and `LE`; another built-in command now reads its argument to the end of the line. **Not in the read-me** |
| bsdsocket | 4.292 | 4.302 (13.9.2010) | much better DHCP | the file is 15 months older than the update |
| locale, popupmenu | 53.3, 53.5 | 53.4, 53.8 | – | **not in the read-me** |
| workbench | 53.37 | 53.42 | nameless drawer icons; wrong sizes in text mode | – |
| WBRun | 53.2 | 53.4 | inconsistent behavior fixed | – |
| scsi.device patch, Classic | – | 1.4 | swap on SCSI drives | PowerPC modules for A1200, A4000 and A4000T |

The archive also has RunInUAE, `NoDriveClick` for Classic Amigas, a new MUI, and the drawer `Emulation` with files for UAE: a part of Workbench 3.1 and four ROM files, namely Kickstart 34.4, 40.68 for the Amiga 1200, and 40.60 with its extension for the CD32. The read-me promises ROMs for "all classic Amiga models", which is more than the drawer holds.[^readme]

### Update 5 (August 2012)

| Module | Before | After | Stated | In the code |
|---|---|---|---|---|
| kernel | 53.25 | 53.34 | DMA copy on Sam440EP and Sam460ex | confirmed: `dma4xx_memcpy`, see [below](#dma-copy-in-copymem-on-the-sam-boards-update-5). Unstated: `DropInterface` and `AllocSysObject` changed on **all** machines, see [below](#exec-5334-result-of-obtain-and-cleared-system-objects); on the two Sam boards also the set-up of CPU, MMU and L2 cache |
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

The read-me also lists a complete Workbench 3.1 for UAE (Update 4 had only a part of it), eight photographs as Workbench backgrounds, and a new MUI. It adds a warning that Update 6 repeats: with a Radeon HD card use RadeonHD 0.32 or later, because older versions can corrupt the display.[^readme]

UDMA by default has one exception, in the read-me and in the documentation of the same archive: `a1ide.device` uses the best PIO mode unless the firmware variable `a1ide_xfer` asks for more.

### Update 6 (November 2012)

The last package before the Final Edition brought the means to do without packages: AmiUpdate fetches single components online, from a server of its own and only for registered users.[^readme] Of its twelve program files, two are the Installation Utility; there is no kernel.

| Module | Version | Purpose |
|---|---|---|
| AmiUpdate, with CopyStore, System_Rollback and RebootDeamon | 2.22, with 2.6, 2.1 and 2.2 | online updates |
| update.library | 53.9 | new |
| `Prefs/Updates` | 53.6 | location of the rollback drawer, schedule |
| workbench | 53.45 → 53.49 | menu item "Update software…"; also a string for the removal of an incomplete item in the requester |
| version.library | 53.10 → 53.11 | release name |
| Installation Utility | 53.9 → 53.11 | |
| sb600ide.device, xena.resource (X1000 only) | 53.15, 53.1 | first files for the X1000 in this series. `sb600ide.device` serves the IDE controller of the SB600 south bridge; the SATA ports have a driver of their own, `sb600sata.device`, which appears in these packages only with FE Update 2. Which file served the SATA ports before is not known: the X1000 discs were not available. See [AmigaOne X1000](../01_hardware/x1000/amigaone_x1000.md) |
| Kicklayouts | 53.5 to 53.8 | one per machine |

From here on, components were delivered one by one. That is why the Final Edition of 2014 contains many versions that no package had before.[^amiupdate]

## `UnlockMem()`: Wrong Page Counts up to Update 3

In the Classic kernels of 4.0 and 4.1 Update 2, `UnlockMem()` unlocks nothing: because of a wrong mask, the number of pages that it computes is always zero. Update 3 repaired it and unlocked one page too many; Update 4 made it agree with `LockMem()`, and its read-me says only that a problem in low-memory situations was fixed.

Locked memory must not be paged out. Each page has a lock count, and unlocking must visit exactly the pages that locking visited. `LockMem()` and `UnlockMem()` find the memory area of an address and call the lock or unlock method of that area. The lock method stayed the same; the loop bounds of the unlock method were wrong twice:[^unlock]

| Kernel | Release | First page | Number of pages | Effect |
|---|---|---|---|---|
| all | lock method, for comparison | `address & ~0xFFF` | `(size + 0xFFF) >> 12` | |
| 52.15, 53.16 | 4.0 Classic, Update 2 | `address & 0xFFF`, the offset instead of the page | always 0 | the loop never runs: **no page is unlocked** |
| 53.22 | Update 3 | `address & ~0xFFF` | `(size + 0x1000) >> 12` | one page too many when the size is a multiple of 4096 |
| 53.25, 53.34 | Updates 4, 5 | `address & ~0xFFF` | `(size + 0xFFF) >> 12` | the same pages as the lock method |

For a block of two whole pages, 8192 bytes, that makes 0, 3 and 2 pages:

<img src="assets/unlock_page_counts.svg" width="1000" alt="Pages visited when 8192 aligned bytes are unlocked: none in 52.15 and 53.16, three in 53.22, the right two in 53.25 and 53.34. Below, 4096 bytes that start in the middle of a page touch two pages and only the first is visited">

*Only the last kernels visit the pages that were locked. The lower part shows the flaw that stayed.*

On a kernel up to 53.16, every page that was ever locked stays locked, so a system with swap slowly loses memory that it could page out. 53.22 errs in the other direction: it lowers the lock count of the page behind the block, and if somebody else had locked that page, it can be paged out too early. The correction in 53.25 is the only edit of memory code in that Classic kernel, which makes it the probable subject of the read-me's low-memory fix.

One flaw is left in 53.34, for locking and unlocking alike. The count ignores the offset of the start address, and `UnlockMem()` passes the address on without aligning it. If 4096 bytes begin in the middle of a page, they cover two pages, and only the first is visited. A driver for these kernels is safe if its locked buffers are page-aligned. Whether the Final Edition still has this flaw is not known. See [Virtual Memory and the Pager](../03_exec/virtual_memory_pager.md).

## exec 53.34: Result of `Obtain()` and Cleared System Objects

Kernel 53.34 in Update 5 changed two habits of exec on all machines that the package serves (AmigaOne, Pegasos II, Sam440ep, Sam460ex and Classic), and the read-me mentions neither.[^silent]

The default `Obtain()` and `Release()` of an interface used to return the reference count from *before* the call. Since 53.34 they return the *new* count. `DropInterface()` depends on that kind of information. After the release it looks at the count, and if it is zero, the interface is a clone and `IFLF_CLONE_EXPUNGE` is set, it calls `Expunge()`. Before, `DropInterface()` called `Release()` and nothing else.

The other change can hide a bug for years. `AllocSysObject()` allocated hooks, nodes, memory pools and interrupts without `MEMF_CLEAR`; since 53.34 it adds the flag. Extra space that a program asks for, for example with `ASOHOOK_Size`, is zero from Update 5 on and random before. Code that forgets to initialize that space can work on every newer system and fail on an older one.

So do not use the result of `Obtain()`, and clear your part of a system object yourself if the program shall run on anything older than Update 5. Both behaviors still hold in FE Update 3.

## dos 53.90: File Systems Called Through Vector Ports

A vector port lets dos call functions of a file system directly instead of sending packets; [DOS Internals](../05_dos/dos_internals.md) explains the mechanism. The Final Edition uses it for its ram-handler, but the calling side had been in the field for three years by then. It arrived with Update 4, whose read-me does not mention dos.

The new function in that dos is called `Get_FSVP`. It tests whether a message port has the node type 28, which the SDK calls `NT_FILESYSTEM`, and whether the table of vectors has the wanted version. More than 40 public functions ask it before they do their work, from `Open`, `Read` and `Write` over `ExamineDir`, `Rename` and `SetComment` to `GetDiskInfo` and `StartNotify`. When it finds nothing, the function apparently sends a packet as before. The same version implements `IsFileSystemPort`, `InhibitPort`, `FormatPort`, `SerializePort` and `FlushVolumePort`, and gives the record locks 64-bit offsets.[^fsvp]

Both ways through dos 53.90, as the code suggests them:

```mermaid
flowchart TD
    A["program calls Open(), Read(),<br/>ExamineDir(), Rename(), ..."] --> B["dos 53.90: Get_FSVP looks at the<br/>message port of the file system"]
    B --> C{"Node type 28, NT_FILESYSTEM, and a<br/>vector table of the wanted version?"}
    C -->|"yes"| D["dos calls the function of the<br/>file system directly"]
    C -->|"no"| E["dos sends a packet to the port,<br/>as before"]
    D --> F["file system does the work"]
    E --> F
```

An old file system without a vector port takes the right branch and notices nothing. Whether a new one is called directly depends on its port alone, not on the program.

### Interface Slots Added Before Their Code

From release to release, dos follows the same habit: a new slot of the interface first points to a common empty function, and a later release fills it.[^slots]

| dos | Slots | Slots that got code | New empty slots |
|---|---|---|---|
| 53.48 (disc) | 289 | `AddBuffers` | `FlushVolume`, `ObtainConsoleData` to `DevNameFromPort` |
| 53.58 (Update 2) | 293 | `LockTagList`, `GetPID`, `FlushVolume` | `SameFH`, `LockRecord` and `UnLockRecord` with 64 bits, `IsFileSystemPort` |
| 53.76 (Update 3) | 300 | `ObtainConsoleData`, `NameFromPort`, `DevNameFromPort`, `SameFH`, `Serialize` | `InhibitPort` to `FlushVolumePort`, `FileHandleScan`, `GetFileSystemVectorPort`, `ResolvePath` |
| 53.90 (Update 4) | 307 | the five `…Port` functions, 64-bit record locks | `WriteProtectVolumePort`, `AsyncIO`, `WaitForChildExit`, `GetContext`, … |
| 53.112 (Update 5) | 310 | none | `GetFinalData`, `SetChildPID`, `GetCliEpilog` |

A method pointer that is not `NULL` therefore proves nothing. Test the version that the autodoc names.

## DMA Copy in `CopyMem()` on the Sam Boards (Update 5)

On the Sam440EP and Sam460ex, `CopyMem()` and `CopyMemQuick()` got a helper in Update 5: `Internal_MemCpy4xx`, which gives large copies to the DMA controller of the chip. It does so only if the size is even and larger than 65,535 bytes, source and destination are aligned to 4 bytes, and the destination does not begin inside the source block. In every other case the CPU copies.[^dma]

```mermaid
flowchart TD
    A["CopyMem() or CopyMemQuick(), kernel 53.34<br/>on a Sam440EP or Sam460ex"] --> B{"Size even and larger<br/>than 65,535 bytes?"}
    B -->|"no"| CPU["the CPU copies"]
    B -->|"yes"| C{"Source and destination<br/>aligned to 4 bytes?"}
    C -->|"no"| CPU
    C -->|"yes"| D{"Destination begins inside<br/>the source block?"}
    D -->|"yes"| CPU
    D -->|"no"| DMA["Internal_MemCpy4xx: DMA controller,<br/>pieces of 2 MB, the caller waits"]
```

Larger blocks are cut into pieces of 2 MB. The function runs in the context of the caller, so a big copy still blocks the calling task. How much time it saves was not measured.

## Shared Objects: Fixes in Updates 3, 4 and 5

Updates 3, 4 and 5 each promise to have fixed shared objects. The code bears out the second promise. In 53.17 the walk through the dynamic section, which releases dependent objects, happens only when the use count has reached zero. For the third, nothing could be identified, because 53.18 was built differently and nearly every function differs. Whether all crashes at exit are gone is not known.

Update 4 also helped debuggers: since 53.17 the debug hook of a task gets `DBHMT_SHAREDOBJECTOPEN` and `DBHMT_SHAREDOBJECTCLOSE`.[^elf]

## Changes That No Read-Me Mentions

When a program behaves differently after one of these updates, look here before you suspect the program.[^unstated]

| Update | Change |
|---|---|
| 3 | ramlib reworked; usbsys got `USBScan`; massstorage got two firmware variables |
| 4 | DOS uses vector ports; `IF` understands `LT` and `LE`; new locale and popupmenu libraries |
| 5 | new meaning of the result of `Obtain()`; cleared system objects; DOS packet emulation; Radeon HD IDs; new pthreads |
| 6 | `sb600ide.device`, the X1000 driver for the IDE view of its SB600 south bridge |

## Not Known

- What 4.1 (2008), the Quick Fix and Update 1 changed individually.
- Whether the machines other than Classic had the same modules in Update 2.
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

[^glance]: Public dates and versions from the [Release Matrix](release_matrix.md#releases), which names the sources. The public date of the 4.1 disc is disputed there.
[^matrix]: Versions and marks are those of the tables in this article; the 4.0 versions of rtg, PCIGraphics.card, massstorage, shell and bsdsocket and the versions 53.8, 53.10 and 53.45 come from the [Release Matrix](release_matrix.md#modules-by-release), [Graphics and GUI History](graphics_gui_history.md) and [Drivers and Network History](drivers_network_history.md). "Stated" follows the column of that name, and a dash or "nothing" there counts as silent. For gray cells the read-me was not compared.
[^readme]: `ReadMe.txt` of Update 3 (chapters 4 and 5) and `ReadMe.guide` of Updates 4, 5 and 6 (chapters "Known Limitations", "What's New in This Update" and, in Update 6, "Software Updates"), compared with the file lists of the archives.
[^unlock]: Disassembly of `vmarea_unlockmemory`, the name in the symbol table, in the kernels of the table; the page counts are calculated from the loop bounds, not observed. That the read-me of Update 4 means this edit is our conclusion. The kernels of the Final Edition have no symbols, and the function was not followed there.
[^silent]: Disassembly of kernels 53.25 and 53.34. Checked on running systems with exec 53.89, 54.30 and 54.57: `Obtain()` returned 32 when the count went from 31 to 32, and in 200 hooks of 256 bytes no byte behind `struct Hook` was set, while `AllocVecTags()` without a clear tag returned old contents 200 times out of 200.
[^fsvp]: Disassembly of dos.library 53.90; node type from SDK `exec/nodes.h`. The fallback to a packet is concluded from the code around the call in `Open`.
[^slots]: Interface tables of the dos.library files named, compared slot by slot.
[^dma]: Disassembly of kernel 53.34 for the two Sam boards.
[^elf]: Disassembly of elf.library 53.14, 53.17 and 53.18; message names from SDK `exec/exectags.h`.
[^unstated]: Each entry was found by comparing the files and is missing from the read-me of its package.
[^method]: Functions were compared after removing the addresses that the linker fills in. Many kernels and libraries of 4.1 still have their symbol tables, so changed functions can be named, and between kernels of the same platform the result is sharp. The columns "Before" and "After" come from the version strings of the files.
[^amiupdate]: [amiga-news.de](https://amiga-news.de/en/news/AN-2012-12-00001-EN.html), December 2012; module versions of Update 6 from its archive.
