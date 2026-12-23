[← Home](../README.md) · [Updates and Releases](README.md)

# Graphics and GUI History — graphics.library, Chip Drivers, Intuition, Console, ReAction, Workbench

> **Type**: reference
> **Applies to**: AmigaOS 4.0 for Classic (2007) to AmigaOS 4.1 Final Edition Update 3 (2025)

## Overview

This article lists what changed in the display and user interface part of AmigaOS 4 from release to release: first a summary by subsystem, then a table per library. It keeps three kinds of statements apart. **Stated** is what a change log says. **In the code** is what the shipped files show `[RE]`. **Tested** is what a program observed in a running guest `[Live]`. A stated fix without an entry in the other two columns is not verified. How the graphics parts work together is explained in [Graphics Stack](../06_graphics/graphics_stack.md); dates and packages of the releases are in the [Release Matrix](release_matrix.md).

Short names used in the tables:

| Name | Package |
|---|---|
| 4.0 | 4.0 for Classic, disc of November 2007 |
| 4.1 U2 | 4.1 with Update 2, disc for Classic, 2011 |
| 4.1 U3 to U6 | the four update archives of 2011 and 2012 |
| FE | Final Edition, discs for Pegasos II, Sam460ex and Classic, 2014 |
| X5000 disc | Final Edition for the X5000, 2016 |
| FE U1, FE U2, FE U3 | Final Edition Updates 1 (2016), 2 (2020, with hotfix 2021) and 3 (2025) |

Not found, and therefore not examined: the 4.0 pre-releases, the update of July 2007, the first edition of 4.1, and 4.1 Update 1. Changes listed for "4.1 U2" can come from any of them. The archives of Updates 3 to 6 have short read-me files without version numbers; only the Final Edition updates have a change log by module.

## Summary

### What improved

| Topic | Since | Evidence |
|---|---|---|
| One graphics.library instead of several files: `rtg.library`, `layers.library`, `Picasso96API.library` and `cybergraphics.library` are created by one module | FE | their version strings are in `graphics.library.kmod`, and the separate files are gone `[RE]` |
| Copies between RAM and video memory by the DMA controller of the Freescale CPUs (X5000, A1222) | FE U3 | stated; in the code; see [below](#the-dma-path-of-graphicslibrary-54256) |
| Display modes down to 25 Hz, 4K modes from the monitor's EDID data (Extended Display Identification Data) | FE U3 | stated; message texts changed accordingly `[RE]` |
| `PIXF_ALPHA8` bitmaps are reported and written correctly | FE U2 | stated; tested, see [Tests](#tests) |
| Shell windows with menus, buttons to close tabs, jumping between screens | FE U3 | stated; strings `[RE]` |
| An iconify gadget by a window tag instead of a self-made one | FE U3 | stated; tested, see [Tests](#tests) |
| Text editor class with adjustable undo limits and "replace all" in one step | FE U3 | stated |

### What was fixed

| Defect | Fixed in | Evidence |
|---|---|---|
| Glitches with several graphics cards; corrupted display database | graphics.library 54.226, FE U1 | stated |
| System lock-up in Intuition that needed a hard reset | intuition.library 54.26, FE U1 | stated, without a trigger |
| Lock-up of the console with long lines, because the wrong mutex was released | console.device 53.105, FE U2 | stated |
| Stale data drawn on the Sam460ex, because the DMA routines returned too early | graphics.library 54.248, FE U2 | stated |
| Corruption by a blit inside one bitmap with a negative horizontal and no vertical offset | graphics.library 54.256, FE U3 | stated; the defect did not show in a test of the older versions, see [Tests](#tests) |
| Freeze when a subclass of `window.class` opened a window with the default backfill | window.class 54.14, FE U2 | stated |
| Default tools of Workbench got the directory of the project, not of the tool, in the first argument | workbench.library 53.67, FE U3 | stated; the log dates the bug report to 1992 |

### What stayed or became broken

| Topic | State |
|---|---|
| [G1](../13_diagnostics/known_defects.md#g1-pcigraphicscard-loses-the-start-of-video-memory): lost writes to the first 64 KiB of video memory | open. FE U3 contains no `PCIGraphics.card`; 53.18 of FE U2 stays installed `[RE]` |
| [G2](../13_diagnostics/known_defects.md#g2-atiradeonchip-and-pci-addresses), [G3](../13_diagnostics/known_defects.md#g3-negative-offsets-in-compositing): ATIRadeon.chip on the X5000, negative offsets in compositing | open. The driver is 53.29 of 2016; neither FE U2 nor FE U3 contains a newer one `[RE]`. G2 should have no effect with the kernels of FE U2 and FE U3 `[Inferred]`, not tested |
| [I1](../13_diagnostics/known_defects.md#i1-nested-lockscreen): nested `LockScreen()` crashes input.device | open: the same crash with intuition.library 54.33, one run `[Live]`; not in the change log |
| [G4](../13_diagnostics/known_defects.md#g4-forced-software-composition): crash in forced software composition | unknown. With graphics.library 54.256 each of the 21 source formats alone works `[Live]`; the mixture of the first test was not repeated. Not in the change log |
| IPrefs 53.33, announced for FE U3 | **not in the archive**. The program that lists the windows that prevent a screen reset, and that stores the new date order, is missing; only its help text is there `[RE]`. The newest IPrefs in any package is 53.29 |
| DMA on a Freescale system with an older kernel | graphics.library 54.256 refuses DMA and copies with the CPU, see [below](#the-dma-path-of-graphicslibrary-54256) `[RE]` |
| Alt-Tab in the console | replaced by right Amiga with `<` and `>`; stated as a change, not as a fix |

## The DMA Path of graphics.library 54.256

DMA (direct memory access) means here that a controller in the processor chip copies the data while the CPU does other work. The change log has one line: "DMA support for P1000 and P5000 CPUs (A1222, X5000)". The rest of this section is from the code. Addresses are link addresses of `graphics.library.kmod` 54.256 `[RE]`. Versions 54.226 and 54.248 contain no such code; they had DMA only for the PA6T of the X1000 and for the Sam boards.

### Start-up

1. A resident module named "GFX FSL DMA" starts at priority −10, after `fsldma.resource` at 0 (init function at 0x01001C68).
2. It continues only if `GetCPUInfo()` reports the P50XX or the P10XX family.
3. It tests the kernel. The code requires **exec 54.46**. The message that it prints otherwise asks for "version 54.41", which is not enough.
4. It opens `fsldma.resource` and starts one task, "gfx FSL DMA handler", with **priority 0** (0x010BA608).
5. It installs five copy functions: RAM to video memory, video memory to RAM, inside video memory, and rectangles in the first two directions.

The result is one line on the serial port: "gfx FSL DMA enabled", or that DMA is not available because the set-up failed, or the request for a newer kernel. A program can ask with `GCTRL_GetUseDMA`, see [Acceleration](../06_graphics/acceleration.md#reading-the-current-settings).

The kernel test matters for updates. The kernel of FE Update 2 is 54.30 and too old; FE Update 3 brings 54.57 `[RE]`. The FE Update 3 archive has **no kernel for the A1222**; its change log says "Not applicable for Tabor/A1222" for exec. Whether an A1222 uses the new path depends on the kernel that it already has. That was not examined.

### A copy

```mermaid
flowchart TB
    A["Copy requested"] --> B{"Large enough, direction allowed?"}
    B -- "no" --> C["CPU loop: 64 bytes per step through FPU registers"]
    B -- "yes" --> D["Message to 'gfx FSL DMA handler', caller waits"]
    D --> E["Handler: physical addresses, descriptors, fsldma.resource"]
    E --> F{"Result code is success?"}
    F -- "yes" --> G["Caller continues"]
    F -- "no, plain copy" --> C
    F -- "no, rectangle: row by row" --> B
```

| Copy | DMA is used if | Otherwise | Address |
|---|---|---|---|
| RAM to video memory | 4096 bytes or more | CPU | 0x010B22C0 |
| video memory to RAM | 256 bytes or more, and not switched off for the card | CPU | 0x010B2524 |
| inside video memory | 4096 bytes or more, and source and destination have the same offset modulo 4 | CPU, through a buffer in RAM | 0x010B2854 |
| rectangle, RAM to or from video memory | more than one row, more than 256 bytes per row, not a planar YUV format | row by row with the functions above; one copy if the rows are contiguous | 0x01072FB0, 0x01073160 |

*Conditions in the copy functions for the P50XX, graphics.library 54.256 `[RE]`.*

The low limit for reading is plausible: a CPU read from the card waits for each answer from the bus, while writes can be collected `[Inferred]`. "Switched off for the card" is a flag that start-up sets for a Radeon 7000 and for cards behind a PEX8112 bridge, as it did before for the PA6T `[RE]`. The new rectangle copy from video memory tests only whether DMA is on, not this flag (0x0107316C) `[RE]`. With such a card a rectangle can therefore still be read by DMA. Not tested; `GCTRL_SetUseDMA` switches both off.

### Fallback and cost

- **Every failure ends in the CPU copy.** The reasons can be: a failed `StartDMA()`, no memory for the descriptor list, or no free channel. For a plain copy the CPU then does the whole job. A rectangle falls back to the row functions of the table, and these try DMA again for every row that reaches their limit: 4096 bytes for writing, 256 bytes for reading (loop at 0x01072F50). So a rectangle whose DMA fails can cost one failed attempt per row. The caller is not told `[RE]`.
- **One transfer at a time.** `fsldma.resource` offers eight channels, but all callers share one handler task `[RE]`. Two programs that upload textures wait for each other.
- **The caller sleeps.** The CPU is free for other tasks in the meantime, which is the gain. The price is two task switches per copy, and that is the likely reason for the limits in the table `[Inferred]`.
- **Priority inversion is possible.** The handler has priority 0, and no code was found that raises it for an urgent caller `[RE]`. A task at priority 10 that copies a bitmap can be delayed by any busy task at priority 1 `[Inferred]`. Not observed; the emulator cannot show it.
- **No timing was measured.** The emulated X5000 has no DMA controller: there the start-up reports that DMA is not available `[Live]`. This says nothing about a real X5000.

What to do in a program: nothing special is needed. Large rectangles in one call profit; many small ones do not. If a defect appears only on an X5000 or A1222 with FE U3, switch DMA off with `GCTRL_SetUseDMA` and compare.

## graphics.library

| Release | Version | Slots of `main` | Stated | In the code |
|---|---|---|---|---|
| 4.0 | 52.1 (7.12.2006) | 186 | – | driver system in `rtg.library` 41.4301 and `Picasso96API.library` 2.344 |
| 4.1 U2 | 53.4 (11.3.2009) | 188 | – | `rtg.library` 41.4340 |
| 4.1 U3 | unchanged | | "Faster 2D graphics support" | new are `rtg.library` 41.4355 and `layers.library` 53.6 |
| 4.1 U4 | unchanged | | – | `layers.library` 53.7, `Picasso96API.library` 2.359 |
| 4.1 U5 | unchanged | | optimized DMA copy on Sam440ep and Sam460ex, in kernel and `rtg.library` | `rtg.library` 53.28, `Picasso96API.library` 53.4 |
| FE | 54.148 (26.9.2014) | 211 | no change log found | the separate libraries move into this module |
| X5000 disc, FE U1 | 54.226 (13.9.2016) | 218 | several cards; alignment of a structure in the display database; stability and speed | contains `rtg.library` 54.90, `layers.library` 54.12, `Picasso96API.library` 54.18, `cybergraphics.library` 43.0 |
| FE U2 | 54.248 (23.2.2020) | 219 | see the next table | new slot `SetRastColor()`; the four libraries inside keep their versions |
| FE U3 | 54.256 (1.4.2025) | 219 | see the next table | DMA; the four libraries inside keep their versions |

*Versions: strings of the files `[RE]`. Slots: length of the function table in the file `[RE]`; the values 218 and 219 were also read in the running guests `[Live]`. Slots include `Obtain()` to `Clone()`.*

The embedded libraries exist for old programs. The new code of the OS itself has moved away from them: FE U2 removed the calls of `cybergraphics.library` from five ReAction classes and from `printer.device` (stated). New programs should use graphics.library directly, see [Graphics Evolution](../06_graphics/graphics_evolution.md).

| Version | Topic | Stated | Checked |
|---|---|---|---|
| 54.248 | Formats | `PIXF_CLUT` to `PIXF_CLUT` in `WritePixelArray()`; writing into `PIXF_ALPHA8` | `PIXF_ALPHA8`: tested |
| 54.248 | `GetBitMapAttr()` | returned `PIXF_CLUT` for `PIXF_ALPHA8` bitmaps | tested: wrong in 54.226, right in 54.248 |
| 54.248 | Video memory | an attribute for the free memory of the card in bytes; eviction looks at recent use; cleanup in composite | the tag is in the SDK, `graphics/board.h` |
| 54.248 | Alpha masks | `CompositeTagList()` refused masks of the right size, because padding was compared | – |
| 54.248 | Processors | SPE copy routines and the on-board display of the A1222; higher DMA limit and `MicroDelay()` instead of `usleep()` for the PA6T; premature end of DMA on the Sam460ex | – |
| 54.248 | Low memory | global pointers could be destroyed | – |
| 54.248 | Fonts | two errors in the comparison of aspect ratios made `OpenDiskFont()` return the wrong font or reload one for nothing | – |
| 54.256 | DMA | support for P1000 and P5000 | in the code, not testable here |
| 54.256 | Monitors | 25 Hz as the lowest vertical frequency; 4K modes from EDID 1.4; tolerance for bad range limits | the texts for the limits now print variable values where 54.248 had fixed ones `[RE]` |
| 54.256 | Modes | overflow of the pixel clock at 4K; 4K modes added by hand were discarded; clocks above 340 MHz are refused if the driver returns index 0, as RadeonHD before 2.23 does | – |
| 54.256 | Blit | overlap with a negative horizontal offset | defect not reproduced with 54.226 and 54.248 |

The rule for 340 MHz has a side effect: with an old RadeonHD driver the highest modes disappear instead of failing. A newer driver brings them back `[Inferred]`.

## Card and Chip Drivers

| Driver | Versions in the packages | Stated changes |
|---|---|---|
| `PCIGraphics.card` | 4.0: 52.4; 4.1 U2: 53.2; U5: 53.4; FE: 53.9; FE U1: 53.15; FE U2: 53.18 | FE U1: identifiers for Radeon "Oland". FE U2: on-board display of the A1222, no longer preferred to a real card |
| `ATIRadeon.chip` | 52.6; 53.20; U3: 53.23; U5: 53.25; FE: 53.28; FE U1: 53.29 | FE U1: monitor data with older graphics.library versions; transparency in compositing on 16-bit screens |
| `SiliconMotion502.chip` | U3: 53.9; FE: 53.10; FE U3: 53.12 | FE U3: PCI bursts, up to 4096 × 2048, reading of monitor data, modes of odd width |
| `3DLabsPermedia2.chip` | 7.26; U3: 7.28; U4: 7.30; FE: 7.33 | U4: swapped colors |
| `3dfxVoodoo.chip` | 7.25; 7.26; FE: 7.27 | – |
| `RadeonHD.chip` | 0.61 on the Sam460ex disc, 0.65 on the X5000 disc, both "lite" builds by their version strings `[RE]`; 2.22, 3.6 and 3.7 come from [Enhancer Software](enhancer_software.md) | – |

*Versions `[RE]`. A dash means that no read-me or change log mentions the driver.*

- **RadeonHD and RadeonRX are products of their own.** The versions on the discs are only a start. The drivers in use are newer than any package here; see [RadeonHD and RadeonRX](../06_graphics/radeon_hd_and_rx_drivers.md). The read-me files of Updates 5 and 6 already recommended RadeonHD 0.32 or later from another vendor, because older ones could corrupt the display.
- **Classic cards.** The disc of 4.0 has 13 card drivers and 8 chip drivers for cards such as Picasso IV and CyberVision, all of 2007; the Final Edition for Classic has the same files `[RE]`. No update archive examined here contains a new one.
- **3D.** Warp3D went from 52.1 to 53.1 (4.1 U2), 53.7 (U3), 53.13 (U5), 53.22 (FE) and 53.27 (FE U1). FE U1 states depth and stencil functions and S3TC (DXT) textures for the R100 and R200 drivers. MiniGL went from 1.4 to 2.24 (FE U2). FE U3 contains neither `[RE]`. See [Warp3D](../07_3d/warp3d.md) and [MiniGL](../07_3d/minigl.md).

## intuition.library

| Release | Version | Stated | In the code or tested |
|---|---|---|---|
| 4.0 | 52.4 (7.6.2007) | – | |
| 4.1 U2 | 53.30 (2.1.2010) | – | |
| 4.1 U3 | 53.32 (16.2.2011) | "Updated Intuition and GUI components" | |
| 4.1 U4 | 53.35 (6.9.2011) | aspect ratio of gadgets on wide screens | |
| FE | 54.10 (8.10.2014) | no change log found | |
| X5000 disc, FE U1 | 54.26 (21.6.2016) | lock-up of the system; native modes redirected at boot on Classic machines; false `MENUPICK` when a parent item is selected after a sub-item | 234 slots `[Live]` |
| FE U2 | 54.28 (3.12.2019) | image `TABCLOSEIMAGE`; workaround for remains of the border when a hidden window is sized | 234 slots; ships with debug symbols `[RE]` |
| FE U3 | 54.33 (16.5.2025) | `WA_IconifyGadget`; `GMORE_BOOPSIGADGET` and `GMORE_FREEIMAGE`; fallback to the mode `BOOTVGA`; colored pointer images; crash through an invalid friend bitmap | 234 slots; `WA_IconifyGadget` and `GMORE_BOOPSIGADGET` work `[Live]`; the flag is set at 0x0108ED14 `[RE]` |

The three novelties of 54.33 are tags and flags, not functions. The interface has the same size, so a program cannot find out by looking for a method. The SDK gives V54.31 as the first version for all three `[SDK]` `intuition/intuition.h`, `[AutoDoc]` `intuition.doc/OpenWindowTagList`; the first version in a package is 54.33 `[RE]`:

- **`WA_IconifyGadget`** is ignored by older versions. A test program opened a window with the tag under 54.26 and 54.28: the window opened, with three gadgets and without an iconify gadget `[Live]`. Test for V54.31 and otherwise add your own gadget. A click arrives as `IDCMP_CLOSEWINDOW` with the value 1 in `Code` `[AutoDoc]`: a program that does not look at `Code` closes its window instead of iconifying.
- **`GMORE_BOOPSIGADGET`** distinguishes objects of `gadgetclass` from gadgets that a program filled in by hand. Under 54.26 and 54.28 a `buttongclass` object has `MoreFlags` 0 `[Live]`. A clear flag proves something only from V54.31 on.
- **`GMORE_FREEIMAGE`** passes the ownership of the image to the gadget. On an older version the image is never freed: a leak, not a crash `[Inferred]`.

## Console

`console.device` draws the text windows; `con-handler` is the DOS side of `CON:`, see [Handlers and File Systems](../05_dos/handlers_and_filesystems.md).

| Release | console.device | con-handler | Stated |
|---|---|---|---|
| 4.0 | 52.4 | 52.3 | – |
| 4.1 U2 | 53.1 | 53.1 | – |
| FE | 53.83 | 53.72 | no change log found |
| X5000 disc, FE U1 | 53.99 | 53.78 | scrolling back stops the output, and so the program, until the cursor is visible again |
| FE U2 | 53.105 | 53.82 | wrong mutex released; several commands separated by line feeds; "Save History" lost the last line |
| FE U3 | 53.130 (8.9.2024) | unchanged | see below |

*Versions `[RE]`. Between 4.1 U2 and FE both modules went up by more than 70 revisions. No text about this step was found; it is the largest gap in the record of the console.*

FE U3 has the longest list of any module in this article. In groups:

| Group | Stated |
|---|---|
| New | menus; buttons to close tabs; list of all units; jump between screens; `ForceVisible`; backdrop windows; own tab labels; blink and strike-through; palette by an escape sequence; default font from the preferences |
| Limits | 64 shells per window; ring buffer 4096 instead of 256 bytes |
| Changed habits | next and previous tab with right Amiga and `>` or `<`, no longer Alt-Tab; close button on the left; the scroll wheel works only over the window; history saved as nothing, current buffer or whole session |
| Fixed | crashes when resizing, iconifying during output, or shrinking below the minimum; lock-ups when shells open and close quickly; deadlocks with Intuition; cursor, highlighting, cut and paste |

**Is it a rewrite?** The size does not support the word. The executable code grew from 137,000 to 143,816 bytes, and both versions have about 420 functions `[RE]`. Only 19 functions are identical, but the file was also built with another compiler, so this number is no measure of the edits. What is visible: the module now uses `bitmap.image` and the images `TBImages:cancel` for the tabs, and tests for a number of 64 when a shell is added (0x01021C10) `[RE]`. The files `console.prefs` and `console.catalog` are not new; 53.99 and 53.105 already name them `[RE]`. "Extended, with many repairs" is what the evidence supports.

**A side effect of FE U1 to know:** a program that writes to a shell stops when the user scrolls back, because the write does not return. This is intended. A program that must not stop should not write its log to a console `[Inferred]`.

## ReAction Classes

Versions at the points where a change is documented `[RE]`; a dot means that the package has no newer file:

| Class | 4.0 | 4.1 U2 | FE | FE U1 | FE U2 | FE U3 |
|---|---|---|---|---|---|---|
| `window.class` | 52.1 | 53.34 | 54.1 | 54.7 | 54.14 | 54.16 |
| `layout.gadget` | 52.2 | 53.17 | 54.2 | · | 54.8 | 54.10 |
| `listbrowser.gadget` | 52.5 | 53.38 | 53.62 | · | 53.74 | 53.81 |
| `texteditor.gadget` | 52.3 | 53.15 | 53.21 | 53.24 | 53.28 | 53.32 |
| `clicktab.gadget` | 52.2 | 53.34 | 53.44 | · | 53.50 | 53.51 |
| `string.gadget` | 52.1 | 53.15 | 53.20 | · | 53.22 | 53.24 |
| `button.gadget` | 52.1 | 53.12 | 53.19 | 53.21 | 53.22 | · |
| `checkbox.gadget` | 52.1 | 53.8 | · | · | 53.12 | 53.13 |
| `chooser.gadget` | 52.1 | 53.14 | 53.21 | · | 53.22 | · |
| `requester.class` | 52.2 | 53.16 | · | · | 53.20 | · |

The column FE shows the Sam460ex and Pegasos II discs, which are equal here; the Classic disc has `button.gadget` 53.18. `checkbox.gadget` had 53.9 and `requester.class` 53.18 from 4.1 U3 on; the Final Edition contains the same versions.

Stated changes that a program can notice:

| Class | Version | Change |
|---|---|---|
| `window.class` | 54.7 | `WA_CloseGadget` can be set back to FALSE; the wrong IDCMP hook could be used |
| | 54.14 | `WM_RESTORE` returns FALSE if no saved position exists; before, it always returned 1. `IDCMP_VANILLAKEY` events come at key down, not key up, and carry the character. A freeze with subclasses is fixed |
| | 54.16 | `WINDOW_CopyTitle` copies the title; changing `WA_PubScreenName` opens the window only if it was open before |
| `layout.gadget` | 54.8 | `PAGE_NoDispose` is obeyed; notifications of nested layouts; `SetAttrs()` no longer called on plain images |
| | 54.10 | `PAGE_CurrentObject`; `RefreshPageGadget()` crashed with a subclass of `page.gadget` |
| `listbrowser.gadget` | 53.74 | sorting of hierarchical lists; crash with `LBCIA_CopyTitle`; comparison of strings of different length |
| | 53.81 | `LBRE_EDIT` was reported before the new value was stored; Tab ends inline editing |
| `texteditor.gadget` | 53.32 | limits for undo as tags, higher defaults; method for "replace all", undone in one step |
| `string.gadget` | 53.24 | password display no longer replaces the text buffer for a moment, which another task could see |
| `clicktab.gadget` | 53.50 | the close button reacted beside its image; overflow with many tabs |
| `speedbar.gadget` | 53.14 | button numbers of 16 bits |
| `getfont.gadget` | 53.11 | default maximum height 128 |

Two of these changes can break a program that relied on the old behavior: the return value of `WM_RESTORE`, and the moment of `IDCMP_VANILLAKEY`. In FE U2 the sliders and scrollers also got a workaround for programs that never send `GM_LAYOUT`. Do not rely on it: `layout.gadget` sends the method for you. The classes are explained in the [Class Catalog](../08_gui/reaction_class_catalog.md).

## Workbench and Its Libraries

| Release | workbench.library | Stated |
|---|---|---|
| 4.0 | 52.8 | – |
| 4.1 U2 | 53.25 | – |
| 4.1 U3 | 53.37 | – |
| 4.1 U4 | 53.42 | nameless drawer icons after drag and drop; wrong sizes in text mode; inconsistent `WBRun` |
| 4.1 U5 | 53.45 | – |
| 4.1 U6 | 53.49 | menu item "Update software..." |
| FE | 53.53 | no change log found; FE U1 has no newer one |
| FE U2 | 53.62 (13.11.2018) | "Shutdown..." with soft reset, hard reset or power off; file names up to 255 characters in one structure; Picasso96 calls replaced |
| FE U3 | 53.67 (1.10.2025) | "GBytes" in the title bar; ARexx command `WORKBENCH.SHUTDOWN`; order of the view by date; directory of the default tool; slow placing of icons; errors in `OpenWorkbenchObjectA()` up to crashes |

**Not in the change log of FE U3, but in the file** `[RE]`: the strings of 53.67 that 53.62 does not have describe a window "System Information" (CPU and bus speed, memory, vendor and product of expansion boards, with "Save report..."), and the texts "Check disk...", "Open root" and "Flush libraries". The disk check names the program `SYS:System/NGFCheck`. The X5000 disc has that program as `C:NGFCheck`, and no package has it in `SYS:System`. So the menu item probably needs a file that AmigaOS itself does not deliver `[Inferred]`. The windows were not opened for this article.

| Module | Course `[RE]` | Stated |
|---|---|---|
| `icon.library` | 52.4; 53.12; U3: 53.13; FE: 53.16; FE U2: 54.6 | FE U2: resolves the path of the icon, needed for `APPDIR:` |
| `asl.library` | 52.5; 53.38; U3: 53.45; U5: 53.46; FE: 53.49; FE U2: 53.54 | FE U2: multi-assigns in the file requester; screen could not close after a requester; selection lost when the directory changed |
| `application.library` | 52.1; 53.10; U3: 53.12; FE U2: 53.29, hotfix 53.30 | U3: "Improved notifications support", without a module name. FE U2: notifications without the program Ringhio; ARexx port renamed to `NOTIFYA`, which breaks old scripts; notifications stay while the user is away |
| `diskfont.library` | 52.5; 53.4; FE: 53.5; FE U1: 53.9; FE U2: 53.13 | FE U1: duplicated `.otag` files; FE U2: vertical position of outline fonts. Both logs tell the user to run `SYS:System/FixFonts` once |
| `datatypes.library` | 52.3; 53.4; FE U1: 54.6; FE U2: 54.7; FE U3: 54.9 | FE U1 announces 54.7 and contains 54.6; FE U3: memory corruption if opened before `AddDataTypes` ran |
| ScreenMode preferences | 52.5; 53.20; U5: 53.23; FE: 53.24; FE U2: 53.27; FE U3: 53.30 | FE U2: 30 Hz as the lowest rate; FE U3: exact frequencies, crash when the last resolution is deleted |
| ContextMenus | 52.3; 53.1; FE: 54.22; FE U1: 54.24; FE U2: 54.25; FE U3: 54.29 | FE U3 announces "53.29"; crash in copy and paste |
| MUI (`muimaster.library`) | 20.2282; 20.2309; FE: 20.6271; X5000 disc: 21.1; FE U2: 21.210; FE U3: 21.227 | MUI 5 since FE U1 |

## Tests

Programs run in three guests on the emulated X5000 with a Radeon of the R200 family: FE U1 (graphics.library 54.226), FE U2 (54.248) and FE U3 (54.256) `[Live]`.

| Test | 54.226 | 54.248 | 54.256 |
|---|---|---|---|
| Pixel format that `GetBitMapAttr()` reports for a `PIXF_ALPHA8` bitmap | 1, `PIXF_CLUT` | 21, `PIXF_ALPHA8` | 21, `PIXF_ALPHA8` |
| `WritePixelArray()` of 64 bytes into it, read back by `LockBitMapTags()` | 64 of 64 wrong | 0 wrong | 0 wrong |
| `BltBitMap()` inside one bitmap, no vertical offset, horizontal −1, −3, −4, −8, −17 and +1, +3, +8, +17; three kinds of 32-bit bitmaps of 64 × 8 pixels | 0 wrong pixels | 0 wrong pixels | 0 wrong pixels |
| `GCTRL_GetUseDMA` | FALSE | FALSE | FALSE (no controller in the emulator) |
| `MoreFlags` of a `buttongclass` object (intuition.library 54.26, 54.28, 54.33) | 0 | 0 | 0x00000400 |
| Gadgets of a window with `WA_IconifyGadget` | 3 | 3 | 4; the new one has the type 0x8295 and stands left of the depth gadget |

The blit result does not refute the change log. The defect may need another size, another format, a path that this driver does not take, or a real card.

## Not Known

- What changed between 4.1 Update 2 and the Final Edition in graphics.library, Intuition and console: no change log was found.
- Which programs met the fixed Intuition lock-up of 54.26, and whether other lock-ups remain.
- Speed of the DMA path on a real X5000 or A1222.
- Whether the IPrefs 53.33 that FE U3 announces was ever published.

## References

- AmigaOS 4.1 Update 3 archive, read-me; Updates 4, 5 and 6 archives, `ReadMe.guide`
- FE Update 1, FE Update 2 with hotfix, and FE Update 3 archives, `ChangeLog.guide`, chapters Graphics, Intuition, Console, ReAction or BOOPSI, Libraries, Preferences
- Version strings and disassembly of the modules in these packages and on the discs named in the Overview `[RE]`
- SDK 54.25: `graphics/gfx.h`, `graphics/board.h`, `intuition/intuition.h`, `classes/window.h`, `resources/fsldma.h`, `fsldmares.doc`, `intuition.doc`
- x5000-emu, `docs/os4-defects.md` §6 and `docs/radeon.md` §7, for G1 and G2

## See Also

- [Final Edition Update 3, Module by Module](update3.md)
- [Regressions](regressions.md)
- [Release Matrix](release_matrix.md)
- [What Update 2 Changed](../00_overview/update2_changes.md)
- [Acceleration](../06_graphics/acceleration.md)
- [Known Defects](../13_diagnostics/known_defects.md)
- [Intuition on OS 4](../08_gui/intuition_os4.md)
