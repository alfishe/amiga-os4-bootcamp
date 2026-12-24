[← Home](../README.md) · [Updates and Releases](README.md)

# Graphics and GUI History — graphics.library, Chip Drivers, Intuition, Console, ReAction, Workbench

<!-- type: reference -->

> **Applies to**: AmigaOS 4.0 for Classic (2007) to AmigaOS 4.1 Final Edition Update 3 (2025)

## Overview

This article lists what changed in the graphics and window system of AmigaOS from 4.0 (2007) to Final Edition Update 3 (2025). It gives the version of each module in every release, what the change log states, and what was found in the files. Use it to see since when a function or a repair exists, or whether an error you see is known. How the parts work together is explained in [Graphics Stack](../06_graphics/graphics_stack.md) and [Intuition on OS 4](../08_gui/intuition_os4.md).

## The Modules at a Glance

The system draws in layers. Workbench and the programs build their windows from ReAction classes, Intuition manages windows and screens, graphics.library draws into bitmaps, and a driver passes the work to the card. From a program down to the card:

```mermaid
flowchart TD
    APP["Workbench 53.67 and the programs"] --> RA["ReAction classes<br/>window.class 54.16, layout.gadget 54.10, ..."]
    APP --> CON["console.device 53.130<br/>text windows, such as the Shell"]
    RA --> INT["intuition.library 54.33<br/>screens, windows, gadgets, input events"]
    CON -->|"draws into a window"| INT
    INT --> GFX["graphics.library 54.256<br/>drawing, bitmaps, display modes"]
    GFX --> CARD["PCIGraphics.card 53.18<br/>finds the PCI card, opens the chip driver"]
    CARD --> CHIP["chip driver, one per family of chips:<br/>ATIRadeon.chip 53.29, SiliconMotion502.chip 53.12, ..."]
    CHIP --> HW["graphics card"]
```

The versions in the diagram are the newest in any package examined, those of FE Update 3 or of the last update that replaced the file.

Each layer has its own version number and its own section here:

| Part | Job | In 4.0 | Newest | Section |
|---|---|---|---|---|
| graphics.library | drawing, bitmaps, display modes | 52.1 | 54.256 | [graphics.library](#graphicslibrary) |
| card and chip drivers | access to one family of graphics cards | one per card | one per card | [Card and Chip Drivers](#card-and-chip-drivers) |
| intuition.library | screens, windows, gadgets, input events | 52.4 | 54.33 | [intuition.library](#intuitionlibrary) |
| console.device | text windows, such as the Shell | 52.4 | 53.130 | [Console](#console) |
| ReAction classes | ready-made gadgets, layout, windows | one per class | one per class | [ReAction Classes](#reaction-classes) |
| workbench.library | the desktop | 52.8 | 53.67 | [Workbench](#workbench-and-its-libraries) |

The three sections that follow the reading notes collect the improvements, repairs and open defects of all parts. The last part of the article explains one novelty in depth, the [DMA copies](#how-graphicslibrary-54256-copies-with-dma) of graphics.library 54.256. DMA (direct memory access) means that a controller moves the data instead of the CPU.

## How to Read the Tables

| Short name | Release |
|---|---|
| 4.1 U2 | the 4.1 disc with Update 2 |
| 4.1 U3 to U6 | the update archives of 2011 and 2012 |
| FE | the Final Edition of 2014 |
| X5000 disc | the Final Edition of 2016 for the X5000 |
| FE U1, FE U2, FE U3 | the updates of the Final Edition of 2016, 2020 (with a hotfix in 2021) and 2025 |

Packages and dates are in the [Release Matrix](release_matrix.md).

"Stated" is what a change log or read-me says; without a remark next to it, nobody here verified it.[^sources] A dash in a "Stated" column means that no log or read-me names the module. In a table of versions, a dot means that the package has no newer file, so the version to the left stays in place.

New features of Intuition often arrive as a tag or a flag in an interface that looks unchanged. Test the version of the library, not the presence of a method.

## Improvements

Most of what a user notices came with FE U3, above all in Shell windows and display modes. The new structure of graphics.library is older and came with the Final Edition.

| Topic | Since |
|---|---|
| One graphics.library instead of several files: `rtg.library`, `layers.library`, `Picasso96API.library` and `cybergraphics.library` are created by one module | FE |
| Copies between RAM and video memory by the DMA controller of the Freescale CPUs (X5000, A1222), see [below](#how-graphicslibrary-54256-copies-with-dma) | FE U3 |
| Display modes down to 25 Hz, 4K modes from the monitor's EDID data (Extended Display Identification Data) | FE U3 |
| `PIXF_ALPHA8` bitmaps are reported and written correctly | FE U2 |
| Shell windows with menus, buttons to close tabs, jumping between screens | FE U3 |
| An iconify gadget by a window tag instead of a self-made one | FE U3 |
| Text editor class with adjustable undo limits and "replace all" in one step | FE U3 |

## Fixed Defects

The oldest repair is in the last row: the log dates the bug report to 1992. All rows are as stated in the change logs.[^blit]

| Defect | Fixed in |
|---|---|
| Glitches with several graphics cards; corrupted display database | graphics.library 54.226, FE U1 |
| System lock-up in Intuition that needed a hard reset; the log names no trigger | intuition.library 54.26, FE U1 |
| Lock-up of the console with long lines, because the wrong mutex was released | console.device 53.105, FE U2 |
| Stale data drawn on the Sam460ex, because the DMA routines returned too early | graphics.library 54.248, FE U2 |
| Corruption by a blit inside one bitmap with a negative horizontal and no vertical offset | graphics.library 54.256, FE U3 |
| Freeze when a subclass of `window.class` opened a window with the default backfill | window.class 54.14, FE U2 |
| A default tool given without its full path got the directory of the project, not of the tool, in the first argument | workbench.library 53.67, FE U3 |

## Open Defects and Regressions

Four defects are known to be open. G1 to G3 are still there because FE U3 contains no newer driver.[^open]

| Defect | Effect | Why it is still open |
|---|---|---|
| [G1](../13_diagnostics/known_defects.md#g1-pcigraphicscard-loses-the-start-of-video-memory) | writes to the first 64 KiB of video memory are lost | FE U3 contains no `PCIGraphics.card`; 53.18 of FE U2 stays installed |
| [G2](../13_diagnostics/known_defects.md#g2-atiradeonchip-and-pci-addresses) | `ATIRadeon.chip` uses a wrong address on the X5000 | the driver is 53.29 of 2016; neither FE U2 nor FE U3 contains a newer one |
| [G3](../13_diagnostics/known_defects.md#g3-negative-offsets-in-compositing) | negative offsets in compositing | the same driver |
| [I1](../13_diagnostics/known_defects.md#i1-nested-lockscreen) | nested `LockScreen()` crashes input.device | the same crash with intuition.library 54.33; not in the change log |

G2 should have no effect with the kernels of FE U2 and FE U3; this was not tested.

**Unknown** is the state of [G4](../13_diagnostics/known_defects.md#g4-forced-software-composition), a crash in forced software composition. With graphics.library 54.256 each of the 21 source formats alone works, but the mixture that crashed was not repeated. The change log does not mention it.

Three more things can surprise you after the update to FE U3:

- **IPrefs 53.33 is announced, but not in the archive.** This program would list the windows that prevent a screen reset, and store the new date order. Only its help text is there. The newest IPrefs in any package is 53.29 of FE U2, whose log calls it 53.28.
- **DMA needs the new kernel.** On a Freescale system with an older one, graphics.library 54.256 refuses DMA and copies with the CPU, see [below](#start-up-and-the-required-kernel).
- **Alt-Tab in the console is gone.** Right Amiga with `<` and `>` replaces it; the log states this as a change, not as a fix.

## graphics.library

The Final Edition is the turning point. Until 4.1 U5, the driver system lived in files of its own, `rtg.library` and `Picasso96API.library`, with `layers.library` beside them, and the early updates changed these files and not graphics.library. The Final Edition moved them all into one module.[^gfx]

<img src="assets/graphics_four_files_to_one.svg" width="1000" alt="Left, four separate files of 4.1 Update 5: graphics.library 53.4, rtg.library 53.28, layers.library 53.7 and Picasso96API.library 53.4; right, the single file graphics.library.kmod of the Final Edition, which contains graphics.library 54.148 and the libraries rtg, layers, Picasso96API, cybergraphics and cgxvideo">

*Before 2014 an update could replace `rtg.library` and leave graphics.library alone, and the early updates did exactly that. Since the Final Edition there is one file and one version to ask for.*[^onefile]

| Release | graphics.library | Slots of `main` | `rtg.library` | `layers.library` | `Picasso96API.library` |
|---|---|---|---|---|---|
| 4.0 | 52.1 (7.12.2006) | 186 | 41.4301 | 52.1 | 2.344 |
| 4.1 U2 | 53.4 (11.3.2009) | 188 | 41.4340 | 53.5 | 2.356 |
| 4.1 U3 | · | · | 41.4355 | 53.6 | · |
| 4.1 U4 | · | · | · | 53.7 | 2.359 |
| 4.1 U5 | · | · | 53.28 | · | 53.4 |
| FE | 54.148 (26.9.2014) | 211 | inside | inside | inside |
| X5000 disc, FE U1 | 54.226 (13.9.2016) | 218 | 54.90 | 54.12 | 54.18 |
| FE U2 | 54.248 (23.2.2020) | 219 | 54.90 | 54.12 | 54.18 |
| FE U3 | 54.256 (1.4.2025) | 219 | 54.90 | 54.12 | 54.18 |

A slot is one entry in the function table of the interface; the numbers include `Obtain()` to `Clone()`. The new slot of FE U2 is `SetRastColor()`.

The module also provides `cybergraphics.library`, in version 43.0 from FE U1 on. The four embedded libraries exist for old programs, and the OS itself has moved away from them: FE U2 removed the calls of `cybergraphics.library` from five ReAction classes, `printer.device`, `animation.datatype`, `popupmenu.library` and `screenblanker.library`, and those of `Picasso96API.library` from Workbench and AmiDock.[^cgx] New programs should use graphics.library directly, see [Graphics Evolution](../06_graphics/graphics_evolution.md).

The logs say little about the releases before FE U2. U3 promises "Faster 2D graphics support". U5 names an optimized DMA copy on the Sam440ep and Sam460ex, in the kernel and in `rtg.library`. For the step to the Final Edition no change log was found. FE U1 names work on systems with several cards, the alignment of a structure in the display database, stability and speed.

### Changes in 54.248 (FE Update 2)

**Alpha bitmaps** are the change that a program notices first. `GetBitMapAttr()` returned `PIXF_CLUT` for a `PIXF_ALPHA8` bitmap, and writing into such a bitmap did not work. Both are right in 54.248; [the test below](#the-same-graphics-calls-under-three-versions) shows it. The function also tested the wrong flags for `BMDF_ALPHAMAP`, by the log, which is repaired as well. `WritePixelArray()` got the copy from `PIXF_CLUT` to `PIXF_CLUT`.[^log248]

**Video memory** is managed better. When memory on the card runs out, the choice of what to evict looks at recent use, and compositing cleans up. The new attribute `GBD_FreeInternalMemorySize` reports the free memory of the card in bytes.

**Three errors** were repaired, by the log:

- `CompositeTagList()` refused alpha masks of the right size, because padding was compared.
- With little memory, global pointers could be destroyed.
- Two errors in the comparison of aspect ratios made `OpenDiskFont()` return the wrong font, or reload one for nothing.

**Processor support** changed for three machines. The A1222 got copy routines for its SPE (Signal Processing Engine) and support for its on-board display. On the PA6T of the X1000 a copy from RAM to the card must now be larger before DMA is used, and the DMA code waits with `MicroDelay()` instead of `usleep()`. On the Sam460ex, DMA no longer ends too early.

### Changes in 54.256 (FE Update 3)

**DMA** now works on the P1000 and P5000 processors, that is, on the A1222 and X5000. The code confirms it, and [the last part of this article](#how-graphicslibrary-54256-copies-with-dma) explains it.

**Monitors** may go down to a vertical frequency of 25 Hz. 4K modes are read from EDID 1.4, the data block in which a monitor describes itself, and bad range limits in it are tolerated.[^log256] In the code, the texts for the limits now print variable values where 54.248 had fixed ones.

**4K modes** had two errors: the pixel clock overflowed, which could also happen at lower resolutions with a high refresh rate, and modes added by hand were discarded. There is also a new rule. Clocks above 340 MHz are refused if the driver returns index 0, as RadeonHD before 2.23 does. With such an old driver the highest modes therefore disappear instead of fail. A newer driver should bring them back.

**A blit inside one bitmap** with a negative horizontal offset and overlap is stated as repaired. The defect was not reproduced with 54.226 and 54.248.

### The Same Graphics Calls Under Three Versions

The same calls were made under FE U1, U2 and U3, on the emulated X5000 with a Radeon of the R200 family.[^tests] The first two rows show the repair of the alpha bitmaps:

| Test | 54.226 | 54.248 | 54.256 |
|---|---|---|---|
| Format that `GetBitMapAttr()` reports for a `PIXF_ALPHA8` bitmap | 1, `PIXF_CLUT` | 21, `PIXF_ALPHA8` | 21, `PIXF_ALPHA8` |
| `WritePixelArray()` of 64 bytes into it, read back by `LockBitMapTags()` | 64 of 64 wrong | 0 wrong | 0 wrong |
| `BltBitMap()` inside one bitmap | 0 wrong pixels | 0 wrong pixels | 0 wrong pixels |
| `GCTRL_GetUseDMA` | FALSE | FALSE | FALSE |

The blit was tried without vertical offset, with the horizontal offsets −1, −3, −4, −8, −17 and +1, +3, +8, +17, in three kinds of 32-bit bitmaps of 64 × 8 pixels. It was always right, also in the versions that the change log calls defective. That does not refute the log: the defect may need another size, another format, a path that this driver does not take, or a real card.

Two results for Intuition come from the same three systems, with intuition.library 54.26, 54.28 and 54.33. What they mean is explained [in its section](#three-additions-in-5433).

| Test | 54.26 | 54.28 | 54.33 |
|---|---|---|---|
| `MoreFlags` of a `buttongclass` object | 0 | 0 | 0x00000400 |
| Gadgets of a window with `WA_IconifyGadget` | 3 | 3 | 4 |

The fourth gadget has the type 0x8295 and stands left of the depth gadget.

## Card and Chip Drivers

If you use a Radeon HD or RX card, this section is not about your driver. The RadeonHD versions on the discs are only a start; the drivers in use are products of their own and newer than any package here, see [RadeonHD and RadeonRX](../06_graphics/radeon_hd_and_rx_drivers.md). The read-me files of Updates 5 and 6 already recommended RadeonHD 0.32 or later, which ACube and A-EON supplied, because older ones could corrupt the display.[^versions]

A driver has two halves. `PCIGraphics.card` finds the PCI card and opens the chip driver, and each chip driver serves one family of graphics chips:

| Driver | 4.0 | 4.1 U2 | U3 to U6 | FE | FE U1 | FE U2 | FE U3 |
|---|---|---|---|---|---|---|---|
| `PCIGraphics.card` | 52.4 | 53.2 | 53.4 (U5) | 53.9 | 53.15 | 53.18 | · |
| `ATIRadeon.chip` | 52.6 | 53.20 | 53.23 (U3), 53.25 (U5) | 53.28 | 53.29 | · | · |
| `SiliconMotion502.chip` | – | – | 53.9 (U3) | 53.10 | · | · | 53.12 |
| `3DLabsPermedia2.chip` | 7.26 | · | 7.28 (U3), 7.30 (U4) | 7.33 | · | · | · |
| `3dfxVoodoo.chip` | 7.25 | 7.26 | · | 7.27 | · | · | · |

The dashes mean that the package has no such driver. `RadeonHD.chip` is on two discs, 0.61 for the Sam460ex and 0.65 for the X5000, both "lite" builds by their version strings. The versions 2.22, 3.6 and 3.7 come from [Enhancer Software](enhancer_software.md).

The logs state changes for four of them, and nothing for `3dfxVoodoo.chip` and `RadeonHD.chip`:

- `PCIGraphics.card`: FE U1 added identifiers for the Radeon "Oland". FE U2 added the on-board display of the A1222 and no longer prefers it to a real card.
- `ATIRadeon.chip`: FE U1 repaired monitor data with older graphics.library versions, and transparency in compositing on 16-bit screens.
- `SiliconMotion502.chip`: FE U3 added PCI bursts and sizes up to 4096 × 2048, if the hardware allows them. It repaired the reading of monitor data and the display of modes with odd width.
- `3DLabsPermedia2.chip`: 4.1 U4 repaired swapped colors.[^logdrv]

**Drivers for the cards of Classic Amigas**, such as Picasso IV and CyberVision, have not changed since 2007. The disc of 4.0 has 13 card drivers and 8 chip drivers for them; the Final Edition for Classic has the same files, and no update archive contains a new one.

**The 3D libraries** Warp3D and MiniGL are not in FE U3. MiniGL went from 1.4 in 4.0 to 2.24 in FE U2. Warp3D had the versions below. For the last one the log states more stencil operations. Its drivers for the R100 and R200 families, `Warp3D_Radeon` 53.23 and `Warp3D_R200` 53.30, got a full set of stencil functions, compressed textures (DXT) and a depth buffer of 16 bits as an option.[^logw3d] See [Warp3D](../07_3d/warp3d.md) and [MiniGL](../07_3d/minigl.md).

| | 4.0 | 4.1 U2 | U3 | U5 | FE | FE U1 |
|---|---|---|---|---|---|---|
| Warp3D | 52.1 | 53.1 | 53.7 | 53.13 | 53.22 | 53.27 |

## intuition.library

The interface has had 234 slots in every release since 4.0, so it tells you nothing about the version. What came with FE U3 are three tags and flags.[^intuition]

### Three Additions in 54.33

54.33 is the first version in a package, but the SDK gives V54.31 for all three. Test for that number; a program cannot find out by looking for a method.

**`WA_IconifyGadget`** makes Intuition draw the iconify gadget that programs used to build by hand. Older versions ignore the tag: the window opens without the gadget and without an error. Below V54.31, add your own.

A click on the gadget arrives as `IDCMP_CLOSEWINDOW` with the value 1 in `Code`. A program that does not look at `Code` closes its window instead of iconifying.

**`GMORE_BOOPSIGADGET`** distinguishes objects of `gadgetclass` from gadgets that a program filled in by hand. Under 54.26 and 54.28 a `buttongclass` object has `MoreFlags` 0, so a clear flag proves something only from V54.31 on.

**`GMORE_FREEIMAGE`** passes the ownership of the image to the gadget. On an older version the image would never be freed: a leak, not a crash.

### Versions and Stated Changes

| Release | Version | Stated |
|---|---|---|
| 4.0 | 52.4 (7.6.2007) | – |
| 4.1 U2 | 53.30 (2.1.2010) | – |
| 4.1 U3 | 53.32 (16.2.2011) | "Updated Intuition and GUI components" |
| 4.1 U4 | 53.35 (6.9.2011) | aspect ratio of gadgets on wide screens |
| FE | 54.10 (8.10.2014) | no change log found |
| X5000 disc, FE U1 | 54.26 (21.6.2016) | lock-up of the system; two more points, see below |
| FE U2 | 54.28 (3.12.2019) | image `TABCLOSEIMAGE`; one workaround |
| FE U3 | 54.33 (16.5.2025) | the three additions; fallback mode; pointer images; one crash |

**54.26** repaired the lock-up listed under [Fixed Defects](#fixed-defects), and a false `MENUPICK` that came when a parent item was selected after one of its sub-items had been highlighted. On Classic machines, native display modes are now redirected to the graphics card during boot, as the BootVGA mode intends; before, they were not.[^logint]

**54.28** works around remains of the border that appeared when a hidden window was sized. The file ships with debug symbols.

**54.33** falls back to the mode `BOOTVGA` if no other mode works during boot, uses the colored pointer images of AISS instead of the monochrome ones, and no longer crashes through an invalid friend bitmap.

## Console

`console.device` draws the text windows; `con-handler` is the DOS side of `CON:`, see [Handlers and File Systems](../05_dos/handlers_and_filesystems.md).

**Since FE U1 a user can stop your program with the scroll wheel.** Scrolling back in the history stops the output, and because the write does not return, it stops the program that writes, until the cursor is visible again. This is intended. A program that must not stop should not write its log to a console.

| Release | console.device | con-handler | Stated |
|---|---|---|---|
| 4.0 | 52.4 | 52.3 | – |
| 4.1 U2 | 53.1 | 53.1 | – |
| FE | 53.83 | 53.72 | no change log found |
| X5000 disc, FE U1 | 53.99 | 53.78 | scrolling back stops the output |
| FE U2 | 53.105 | 53.82 | repairs, see below |
| FE U3 | 53.130 (8.9.2024) | · | the longest list of any module in this article |

Between 4.1 U2 and FE both modules went up by more than 70 revisions, and no text about this step was found.[^versions]

In FE U2, console.device 53.105 repaired the release of the wrong mutex, the text position when the cursor stood on an empty last line, and "Save History", which lost the last line. con-handler 53.82 accepts several commands separated by line feeds in one input, which only the 68k version could do before.[^logcon2]

### The Console of FE Update 3

By the change log, 53.130 brings much that is new:

- **Windows and tabs:** menus, buttons to close tabs, own tab labels, a list of all units in the window, a jump between screens, backdrop windows, and `ForceVisible`, which keeps the top left corner of a new window on the screen. The log of FE U2 already mentions a jump between screens, with a repair.
- **Text:** blink and strike-through, a palette by an escape sequence, and the default font from the preferences.
- **Limits:** 64 shells per window, and a ring buffer of 4096 instead of 256 bytes.
- **For programs:** the flag `IOF_WAIT_WRITE` for better synchronization with the writing task, and queries for the cursor position and the state of the screen.

Some habits change with it. Next and previous tab are now right Amiga and `>` or `<`, no longer Alt-Tab. The close button is on the left, and the scroll wheel works only over the window. The history can be saved as nothing, the current buffer or the whole session.

The repairs concern crashes when resizing, when iconifying during output, when shrinking below the minimum, and after lines were deleted. Lock-ups are fixed that came under high load or when shells opened and closed quickly, and deadlocks with Intuition. Cursor, highlighting, cut and paste, and problems with `C:Ed` and with scripts of Directory Opus were corrected, too.[^logcon3]

Is it a rewrite? The size does not support the word. The executable code grew from 137,000 to 143,816 bytes, and both versions have about 420 functions. The module now uses `bitmap.image` and the images `TBImages:cancel` for the tabs, and tests for a number of 64 when a shell is added. The files `console.prefs` and `console.catalog` are not new; 53.99 and 53.105 already name them. "Extended, with many repairs" is what the evidence supports.[^console]

## ReAction Classes

ReAction is the set of classes from which programs build their windows; the [Class Catalog](../08_gui/reaction_class_catalog.md) explains each one. This section has first the changes in behavior, then the versions.

### Changes That Can Break a Program

Two changes in `window.class` 54.14 (FE U2) matter to a program that relied on the old behavior:

- `WM_RESTORE` returns FALSE if no saved position exists. Before, it always returned 1.
- The event `WMHI_VANILLAKEY` comes at key down, not key up. It carries the character instead of the key code, and also works in a window without a layout.

In FE U2 the sliders and scrollers also got a workaround for programs that never send `GM_LAYOUT`. Do not rely on it: `layout.gadget` sends the method for you.[^logre]

### Other Stated Changes

This is what else the change logs state, as far as a program can notice it:

| Class | Version | Change |
|---|---|---|
| `window.class` | 54.7 | `WA_CloseGadget` can be set back to FALSE |
| | 54.7 | the result of the wrong IDCMP hook could be used |
| | 54.7 | `WINDOW_TextAttr` reaches the root gadget |
| | 54.14 | freeze with subclasses fixed |
| | 54.14 | saved window position of a program started in a Shell is stored under the name of the program, not of the Shell |
| | 54.16 | `WINDOW_CopyTitle` copies the title |
| | 54.16 | changing `WA_PubScreenName` opens the window only if it was open before |
| `layout.gadget` | 54.8 | `PAGE_NoDispose` is obeyed |
| | 54.8 | notifications of nested layouts |
| | 54.8 | `SetAttrs()` no longer called on plain images |
| | 54.10 | `PAGE_CurrentObject` |
| | 54.10 | `RefreshPageGadget()` crashed with a subclass of `page.gadget` |
| `listbrowser.gadget` | 53.74 | sorting of hierarchical lists |
| | 53.74 | crash with `LBCIA_CopyTitle` |
| | 53.74 | strings of different length no longer count as equal when sorted |
| | 53.74 | new: `LBCIA_SoftStyle`, `LBCIA_HorizJustify`; `LBNCA_VertJustify` now works |
| | 53.81 | `LBRE_EDIT` was reported before the new value was stored |
| | 53.81 | Tab ends inline editing |
| `texteditor.gadget` | 53.24 | ARexx commands with arguments |
| | 53.32 | limits for undo as tags, higher defaults |
| | 53.32 | method for "replace all", undone in one step |
| `string.gadget` | 53.24 | password display no longer replaces the text buffer for a moment, which another task could see |
| `clicktab.gadget` | 53.50 | the close button reacted beside its image |
| | 53.50 | overflow with many tabs |
| `button.gadget` | 53.22 | keyboard shortcut was ignored together with `BUTTON_DomainString` |
| `requester.class` | 53.20 | `REQI_ReturnEnds` and `REQS_ReturnEnds`: the Return key confirms the input |
| `radiobutton.gadget` | 53.11 | `RADIOBUTTON_LabelPlace` |
| `speedbar.gadget` | 53.14 | button numbers of 16 bits, `SBNA_ButtonID` |
| `getfont.gadget` | 53.11 | default maximum height 128 |

### Class Versions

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

The table leaves out Updates 3 to 6. `checkbox.gadget` had 53.9 and `requester.class` 53.18 from 4.1 U3 on; the Final Edition contains the same versions. The column FE shows the Sam460ex and Pegasos II discs, which are equal here; the Classic disc has `button.gadget` 53.18.[^versions]

## Workbench and Its Libraries

### workbench.library

The two updates of the Final Edition that touched Workbench changed what a user sees. FE U2 brought the menu item "Shutdown...", with soft reset, hard reset or, if the machine can do it, power off. Since FE U3 the title bar can show memory in "GBytes".

| Release | Version | Stated |
|---|---|---|
| 4.0 | 52.8 | – |
| 4.1 U2 | 53.25 | – |
| 4.1 U3 | 53.37 | – |
| 4.1 U4 | 53.42 | three repairs, see below |
| 4.1 U5 | 53.45 | – |
| 4.1 U6 | 53.49 | menu item "Update software..." |
| FE | 53.53 | no change log found; FE U1 has no newer one |
| FE U2 | 53.62 (13.11.2018) | "Shutdown..."; longer file names; Picasso96 calls replaced |
| FE U3 | 53.67 (1.10.2025) | new functions and repairs, see below |

**53.42** repaired nameless drawer icons after drag and drop, wrong sizes in text mode, and an inconsistent `WBRun`.

**53.62** accepts file names up to 255 characters in one structure.

**53.67** adds the ARexx command `WORKBENCH.SHUTDOWN` and an order of the view by date. It repairs the directory that a default tool gets, the slow placing of icons when a drawer changes from names to icons, and errors in `OpenWorkbenchObjectA()` that went up to crashes.[^logwb]

53.67 also contains things that its change log does not mention. New strings in the file describe a window "System Information" (CPU and bus speed, memory, vendor and product of expansion boards, with "Save report..."), and there are the texts "Check disk...", "Open root" and "Flush libraries".

The disk check names the program `SYS:System/NGFCheck`. No package has that program in `SYS:System`; the X5000 disc has it as `C:NGFCheck`. So the menu item probably needs a file that AmigaOS itself does not deliver.[^workbench]

### Other Libraries and Preferences

| Module | 4.0 | 4.1 U2 | U3 to U6 | FE | FE U1 | FE U2 | FE U3 |
|---|---|---|---|---|---|---|---|
| `icon.library` | 52.4 | 53.12 | 53.13 (U3) | 53.16 | · | 54.6 | · |
| `asl.library` | 52.5 | 53.38 | 53.45 (U3), 53.46 (U5) | 53.49 | · | 53.54 | · |
| `application.library` | 52.1 | 53.10 | 53.12 (U3) | · | · | 53.29, hotfix 53.30 | · |
| `diskfont.library` | 52.5 | 53.4 | · | 53.5 | 53.9 | 53.13 | · |
| `datatypes.library` | 52.3 | 53.4 | · | · | 54.6 | 54.7 | 54.9 |
| ScreenMode preferences | 52.5 | 53.20 | 53.23 (U5) | 53.24 | · | 53.27 | 53.30 |
| ContextMenus | 52.3 | 53.1 | · | 54.22 | 54.24 | 54.25 | 54.29 |
| MUI (`muimaster.library`) | 20.2282 | 20.2309 | up to 20.2344 (U5) | 20.6271 | 21.1 | 21.210 | 21.227 |

**Two changes need your attention.** The ARexx port for notifications, in `application.library`, was renamed to `NOTIFYA` in FE U2, which breaks old scripts. And after FE U1 and FE U2 you should run `SYS:System/FixFonts` once, as both logs say: FE U1 repaired duplicated `.otag` files, FE U2 the vertical position of outline fonts.

The other stated changes:

- **`icon.library`**, FE U2: resolves the path of the icon, needed for `APPDIR:`.
- **`asl.library`**, FE U2: multi-assigns in the file requester. Two errors are gone: a public screen sometimes could not close after a requester, and a selection of several files was lost when the contents of the drawer changed.
- **`application.library`**, U3: "Improved notifications support", without a module name. FE U2: notifications without the program Ringhio, and they stay while the user is away. `UnregisterApplication()` now also works with `UNREGAPP_WaitForUnlock` set to FALSE; before, it freed nothing and always returned FALSE. The hotfix removed unfinished code that could disturb other programs.
- **`datatypes.library`**, FE U1: repairs a crash with `DTST_MEMORY` objects. FE U3: repairs a memory corruption if it was opened before `AddDataTypes` ran.
- **ScreenMode**, FE U2: 30 Hz as the lowest rate. FE U3: exact frequencies; repairs a crash that came when the last resolution was deleted.
- **ContextMenus**, FE U3: repairs a crash in copy and paste.
- **MUI**: version 5 since FE U1.

For the modules of this section the log and the file disagree four times: FE U1 announces `datatypes.library` 54.7 and contains 54.6, and announces `amigaguide.datatype` 53.8 and contains 53.6; FE U2 announces IPrefs 53.28 and contains 53.29, and FE U3 announces ContextMenus "53.29" and contains 54.29.[^loglib]

## How graphics.library 54.256 Copies with DMA

This part is for those who work on speed or look for an error on an X5000 or A1222. A DMA controller in the processor chip moves the data between RAM and the graphics card while the CPU does other work. Earlier versions had this only for the PA6T of the X1000 and for the Sam boards.

The change log has one line about it: "DMA support for P1000 and P5000 CPUs (A1222, X5000)". What stands behind it is a complete new path for copies.[^dma]

- **Your program needs no change.** Large rectangles in one call profit, many small ones do not.
- **To look for an error**, switch DMA off with `GCTRL_SetUseDMA` and compare, if a defect appears only on an X5000 or A1222 with FE U3.
- **To see whether DMA is on**, ask with `GCTRL_GetUseDMA`, see [Acceleration](../06_graphics/acceleration.md#reading-the-current-settings).

### When the CPU Copies Instead

A copy goes to the controller only if it is large enough. Otherwise, and after every failure, the CPU does the work:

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

The limits depend on the direction:[^limits]

| Copy | DMA is used if | Otherwise |
|---|---|---|
| RAM to video memory | 4096 bytes or more | CPU |
| video memory to RAM | 256 bytes or more, and not switched off for the card | CPU |
| inside video memory | 4096 bytes or more, and source and destination have the same offset modulo 4 | CPU, through a buffer in RAM |
| rectangle, RAM to or from video memory | more than one row, more than 256 bytes per row, not a planar YUV format | row by row, with the functions above |

If the rows of a rectangle are contiguous, it is done as one plain copy. The limit for reading is so low, presumably, because a CPU read from the card waits for each answer from the bus, while writes can be collected.

"Switched off for the card" is a flag that start-up sets for a Radeon 7000 and for cards behind a PEX8112 bridge, as it did before for the PA6T. The new rectangle copy from video memory tests only whether DMA is on, not this flag, so with such a card a rectangle can still be read by DMA. That was found in the code and not tested; `GCTRL_SetUseDMA` switches both off.

### Start-Up and the Required Kernel

**Do not update graphics.library alone.** The DMA path requires exec 54.46. The kernel of FE Update 2 is 54.30 and too old; FE Update 3 brings 54.57.

For the A1222 the answer is open. The archive of FE Update 3 has **no kernel for the A1222**, and for exec the change log says "Not applicable for Tabor/A1222". Whether an A1222 uses the new path depends on the kernel that it already has.

The set-up is the work of a resident module, a part of the file that the system starts by itself during boot. It is named "GFX FSL DMA" and takes these steps:

1. It starts at priority −10, after `fsldma.resource` at 0.
2. It goes on only if `GetCPUInfo()` reports the P50XX or the P10XX family.
3. It tests the kernel. Here the code and its own message disagree: the code requires 54.46, while the message that it prints otherwise asks for "version 54.41", which is not enough.
4. It opens `fsldma.resource` and starts one task, "gfx FSL DMA handler", with **priority 0**.
5. It installs five copy functions: RAM to video memory, video memory to RAM, inside video memory, and rectangles in the first two directions.

One line on the serial port tells the result: "gfx FSL DMA enabled", or that DMA is not available because the set-up failed, or the request for a newer kernel.

### Costs and Limits of the DMA Path

**A failure is silent.** Every failure ends in the CPU copy, and the caller is not told. It can be a failed `StartDMA()`, no memory for the descriptor list, or no free channel. For a plain copy the CPU then does the whole job. A rectangle falls back to the row functions of the table, and these try DMA again for every row that reaches their limit, so a rectangle whose DMA fails can cost one failed attempt per row.

**Copies do not run side by side.** `fsldma.resource` offers eight channels, but all callers share one handler task, and two programs that upload textures wait for each other. The caller sleeps meanwhile. That frees the CPU for other tasks, which is the gain, at the price of two task switches per copy, which is the likely reason for the limits.

**An urgent caller can be delayed.** The handler has priority 0, and no code was found that raises it for such a caller. A task at priority 10 that copies a bitmap can therefore be delayed by any busy task at priority 1. This follows from the design and was not observed.

No speed was measured, because the emulated X5000 has no DMA controller.

## Not Known

- What changed between 4.1 Update 2 and the Final Edition in graphics.library, Intuition and console: no change log was found.
- Which programs met the fixed Intuition lock-up of 54.26, and whether other lock-ups remain.
- Speed of the DMA path on a real X5000 or A1222.
- Whether the IPrefs 53.33 that FE U3 announces was ever published.

## References

- AmigaOS 4.1 Update 3 archive, read-me; Updates 4, 5 and 6 archives, `ReadMe.guide`
- FE Update 1, FE Update 2 with hotfix, and FE Update 3 archives, `ChangeLog.guide`, chapters Graphics, Intuition, Console, ReAction or BOOPSI, Libraries, Diskfont, Datatypes, Commodities, Preferences, Warp3D, MiniGL; IPrefs is under AmigaDOS (FE U2) and Shell Commands (FE U3)
- Version strings and disassembly of the modules in these packages and on the discs
- SDK 54.25: `graphics/gfx.h`, `graphics/board.h`, `intuition/intuition.h`, `classes/window.h`, `resources/fsldma.h`, `fsldmares.doc`, `intuition.doc`
- x5000-emu, `docs/os4-defects.md` §6 and `docs/radeon.md` §7, for G1 and G2

## See Also

- [Final Edition Update 3](update3.md)
- [Regressions](regressions.md)
- [Release Matrix](release_matrix.md)
- [What FE Update 2 Changed](../00_overview/update2_changes.md)
- [Acceleration](../06_graphics/acceleration.md)
- [Known Defects](../13_diagnostics/known_defects.md)
- [Intuition on OS 4](../08_gui/intuition_os4.md)

[^sources]: The 4.0 pre-releases, the update of July 2007, the first edition of 4.1, and 4.1 Update 1 were not available, so changes listed for "4.1 U2" can come from any of them. The archives of Updates 3 to 6 have short read-me files without version numbers; only the Final Edition updates have a change log by module.
[^blit]: Entries of the modules named in the table: FE Update 1, chapters Graphics and Intuition; FE Update 2, chapters Console, Graphics and ReAction; FE Update 3, chapters Graphics and Libraries (workbench.library). The corruption by the blit did not show in a test of the older versions, see "The Same Graphics Calls Under Three Versions".
[^open]: Contents of the packages; I1 (one run) and G4 tried on the emulated X5000 with FE U3. That G2 has no effect is our conclusion.
[^dma]: Disassembly of `graphics.library.kmod` 54.256; 54.226 and 54.248 contain no such code. Link addresses: init function 0x01001C68, handler task 0x010BA608, copy functions 0x010B22C0 (RAM to video memory), 0x010B2524 (video memory to RAM), 0x010B2854 (inside video memory), 0x01072FB0 and 0x01073160 (rectangles), loop over the rows 0x01072F50. In the emulator the start-up reports that DMA is not available.
[^limits]: Conditions in the copy functions for the P50XX. The missing test of the flag is at 0x0107316C. The reason for the low limit is our conclusion.
[^gfx]: Versions from the strings of the files, slots from the length of the function table; 218 and 219 were also read in running systems. The tag for free video memory is in SDK `graphics/board.h`. That a newer RadeonHD driver brings the modes back is our conclusion.
[^tests]: FE U1 (graphics.library 54.226), FE U2 (54.248) and FE U3 (54.256). `GCTRL_GetUseDMA` can only be FALSE there, because the emulator has no controller.
[^onefile]: Versions from the table below; that the file also holds cybergraphics.library and cgxvideo.library: [The Graphics Stack](../06_graphics/graphics_stack.md#graphicslibrarykmod-six-libraries-in-one-file). Sizes: [Final Edition and FE Update 1](final_edition_and_update1.md#final-edition-against-41-update-6).
[^cgx]: Change log of FE Update 2, entries getcolor.gadget 53.11, gradientslider.gadget 53.7, listbrowser.gadget 53.74, penmap.image 53.6, scroller.gadget 53.16, printer.device 53.2, animation.datatype 53.3, popupmenu.library 53.14, screenblanker.library 53.7, workbench.library 53.62 and AmiDock 53.43.
[^log248]: Change log of FE Update 2, entry graphics.library 54.248, for this section. The tag is in SDK `graphics/board.h`.
[^log256]: Change log of FE Update 3, entry graphics.library 54.256, for this section.
[^logdrv]: Change logs of FE Update 1 (PCIGraphics.card 53.15, ATIRadeon.chip 53.29), FE Update 2 (PCIGraphics.card 53.18) and FE Update 3 (SiliconMotion502 53.12), chapter Graphics; read-me of Update 4.
[^logw3d]: Change log of FE Update 1, chapter Warp3D; MiniGL 2.24 from the log of FE Update 2.
[^logint]: Change logs, entries intuition.library 54.26 (FE Update 1), 54.28 (FE Update 2) and 54.33 (FE Update 3), for these three paragraphs.
[^logcon2]: Change log of FE Update 2, chapter Console.
[^logcon3]: Change log of FE Update 3, entry console.device 53.130, for this list and the two paragraphs after it. The flag is in SDK `devices/console.h`.
[^logre]: Change log of FE Update 2, entries window.class 54.14, slider.gadget 53.17 and scroller.gadget 53.16. For the table below: chapter ReAction in the logs of FE Update 1 and 2, chapter BOOPSI in that of FE Update 3, under the class and version of each row. The log of FE Update 1 writes `windows.class`.
[^logwb]: Change logs, entries workbench.library 53.62 (FE Update 2) and 53.67 (FE Update 3).
[^loglib]: Change logs under the name of each module; the hotfix has a log of its own with application.library 53.30.
[^versions]: Version strings of the files in the packages and on the discs, against the change logs.
[^intuition]: SDK `intuition/intuition.h` and `intuition.doc/OpenWindowTagList`; the first version in a package is 54.33. The two tags were tried under 54.26, 54.28 and 54.33 on the emulated X5000; in 54.33 the flag is set at 0x0108ED14. The leak is our conclusion. Slots counted in the files from 4.0 on, and read in the running systems with 54.26 to 54.33.
[^console]: Compared in the code of 53.105 and 53.130; the test for 64 is at 0x01021C10. Only 19 functions are identical, but the file was also built with another compiler, so this number is no measure of the edits.
[^workbench]: Strings that 53.67 has and 53.62 does not. The windows were not opened.
