[← Home](../README.md) · [Updates and Releases](README.md)

# Graphics and GUI History — Which Release Brought What

<!-- type: reference -->

> **Applies to**: AmigaOS 4.0 for Classic (2007) to AmigaOS 4.1 Final Edition Update 3 (2025)

Add `WA_IconifyGadget` to a window under FE Update 3, and Intuition draws the iconify gadget that programs used to build by hand. Click it, and a program that was not prepared closes its window: the click arrives as `IDCMP_CLOSEWINDOW`, told apart only by the value 1 in `Code`. Under FE Update 2 the same program opens the same window without the gadget and without an error.

Novelties in this part of the system tend to arrive like that, as a tag or a flag in an interface that looks unchanged. So it pays to know which version brought what. The sections below follow graphics.library, the chip drivers, Intuition, the console, ReAction and Workbench from 4.0 to FE Update 3, and look closer at the biggest addition of the last update, copies by DMA. How the graphics parts work together is explained in [Graphics Stack](../06_graphics/graphics_stack.md).

Short names in the tables: "4.1 U3" to "U6" are the update archives of 2011 and 2012, FE the Final Edition of 2014, "X5000 disc" the one of 2016, "FE U1" to "FE U3" its updates of 2016, 2020 (with a hotfix in 2021) and 2025. "Stated" is what a change log or read-me says; without a remark next to it, nobody here verified it. Packages and dates are in the [Release Matrix](release_matrix.md).[^sources]

## What Improved

| Topic | Since |
|---|---|
| One graphics.library instead of several files: `rtg.library`, `layers.library`, `Picasso96API.library` and `cybergraphics.library` are created by one module | FE |
| Copies between RAM and video memory by the DMA controller of the Freescale CPUs (X5000, A1222), see [below](#how-graphicslibrary-54256-copies-with-dma) | FE U3 |
| Display modes down to 25 Hz, 4K modes from the monitor's EDID data (Extended Display Identification Data) | FE U3 |
| `PIXF_ALPHA8` bitmaps are reported and written correctly | FE U2 |
| Shell windows with menus, buttons to close tabs, jumping between screens | FE U3 |
| An iconify gadget by a window tag instead of a self-made one | FE U3 |
| Text editor class with adjustable undo limits and "replace all" in one step | FE U3 |

## What Was Fixed

The oldest repair is in the last row: the log dates the bug report to 1992. All rows are as stated in the change logs.[^blit]

| Defect | Fixed in |
|---|---|
| Glitches with several graphics cards; corrupted display database | graphics.library 54.226, FE U1 |
| System lock-up in Intuition that needed a hard reset; the log names no trigger | intuition.library 54.26, FE U1 |
| Lock-up of the console with long lines, because the wrong mutex was released | console.device 53.105, FE U2 |
| Stale data drawn on the Sam460ex, because the DMA routines returned too early | graphics.library 54.248, FE U2 |
| Corruption by a blit inside one bitmap with a negative horizontal and no vertical offset | graphics.library 54.256, FE U3 |
| Freeze when a subclass of `window.class` opened a window with the default backfill | window.class 54.14, FE U2 |
| Default tools of Workbench got the directory of the project, not of the tool, in the first argument | workbench.library 53.67, FE U3 |

## What Stayed or Became Broken

Three of these survive simply because no update contains a newer driver.[^open]

| Topic | State |
|---|---|
| [G1](../13_diagnostics/known_defects.md#g1-pcigraphicscard-loses-the-start-of-video-memory): lost writes to the first 64 KiB of video memory | open. FE U3 contains no `PCIGraphics.card`; 53.18 of FE U2 stays installed |
| [G2](../13_diagnostics/known_defects.md#g2-atiradeonchip-and-pci-addresses), [G3](../13_diagnostics/known_defects.md#g3-negative-offsets-in-compositing): ATIRadeon.chip on the X5000, negative offsets in compositing | open. The driver is 53.29 of 2016; neither FE U2 nor FE U3 contains a newer one. G2 should have no effect with the kernels of FE U2 and FE U3; not tested |
| [I1](../13_diagnostics/known_defects.md#i1-nested-lockscreen): nested `LockScreen()` crashes input.device | open: the same crash with intuition.library 54.33; not in the change log |
| [G4](../13_diagnostics/known_defects.md#g4-forced-software-composition): crash in forced software composition | unknown. With graphics.library 54.256 each of the 21 source formats alone works; the mixture that crashed was not repeated. Not in the change log |
| IPrefs 53.33, announced for FE U3 | **not in the archive**. The program that lists the windows that prevent a screen reset, and that stores the new date order, is missing; only its help text is there. The newest IPrefs in any package is 53.29 |
| DMA on a Freescale system with an older kernel | graphics.library 54.256 refuses DMA and copies with the CPU, see [below](#how-graphicslibrary-54256-copies-with-dma) |
| Alt-Tab in the console | replaced by right Amiga with `<` and `>`; stated as a change, not as a fix |

## How graphics.library 54.256 Copies with DMA

The change log has one line: "DMA support for P1000 and P5000 CPUs (A1222, X5000)". What stands behind it is a complete new path for copies between RAM and the graphics card, in which a controller in the processor chip moves the data while the CPU does other work. Your program needs no change for it. Large rectangles in one call profit, many small ones do not. If a defect appears only on an X5000 or A1222 with FE U3, switch DMA off with `GCTRL_SetUseDMA` and compare.[^dma]

Earlier versions had DMA only for the PA6T of the X1000 and for the Sam boards.

### Start-Up, and a Message That Asks for Too Little

A resident module named "GFX FSL DMA" starts at priority −10, after `fsldma.resource` at 0. It goes on only if `GetCPUInfo()` reports the P50XX or the P10XX family. Then it tests the kernel, and here the code and its own message disagree. The code requires **exec 54.46**; the message that it prints otherwise asks for "version 54.41", which is not enough.

If the kernel will do, the module opens `fsldma.resource`, starts one task, "gfx FSL DMA handler", with **priority 0**, and installs five copy functions: RAM to video memory, video memory to RAM, inside video memory, and rectangles in the first two directions. One line on the serial port tells the result: "gfx FSL DMA enabled", or that DMA is not available because the set-up failed, or the request for a newer kernel. A program can ask with `GCTRL_GetUseDMA`, see [Acceleration](../06_graphics/acceleration.md#reading-the-current-settings).

So graphics.library must not be updated alone. The kernel of FE Update 2 is 54.30 and too old; FE Update 3 brings 54.57. Its archive has **no kernel for the A1222**, and for exec the change log says "Not applicable for Tabor/A1222". Whether an A1222 uses the new path depends on the kernel that it already has.

### When the CPU Copies After All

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

| Copy | DMA is used if | Otherwise |
|---|---|---|
| RAM to video memory | 4096 bytes or more | CPU |
| video memory to RAM | 256 bytes or more, and not switched off for the card | CPU |
| inside video memory | 4096 bytes or more, and source and destination have the same offset modulo 4 | CPU, through a buffer in RAM |
| rectangle, RAM to or from video memory | more than one row, more than 256 bytes per row, not a planar YUV format | row by row with the functions above; one copy if the rows are contiguous |

The limit for reading is so low, presumably, because a CPU read from the card waits for each answer from the bus, while writes can be collected.[^limits]

"Switched off for the card" is a flag that start-up sets for a Radeon 7000 and for cards behind a PEX8112 bridge, as it did before for the PA6T. The new rectangle copy from video memory tests only whether DMA is on, not this flag, so with such a card a rectangle can still be read by DMA. That was found in the code and not tested; `GCTRL_SetUseDMA` switches both off.

### What It Costs

Every failure ends in the CPU copy, and the caller is not told. It can be a failed `StartDMA()`, no memory for the descriptor list, or no free channel. For a plain copy the CPU then does the whole job. A rectangle falls back to the row functions of the table, and these try DMA again for every row that reaches their limit, so a rectangle whose DMA fails can cost one failed attempt per row.

Copies do not run side by side. `fsldma.resource` offers eight channels, but all callers share one handler task, and two programs that upload textures wait for each other. The caller sleeps meanwhile. That frees the CPU for other tasks, which is the gain, at the price of two task switches per copy, which is the likely reason for the limits.

The handler has priority 0, and no code was found that raises it for an urgent caller. A task at priority 10 that copies a bitmap can therefore be delayed by any busy task at priority 1. This follows from the design and was not observed. Nor was any speed measured, because the emulated X5000 has no DMA controller.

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

The slots include `Obtain()` to `Clone()`. The four embedded libraries, 54.90, 54.12, 54.18 and 43.0, exist for old programs, and the OS itself has moved away from them: FE U2 removed the calls of `cybergraphics.library` from five ReAction classes and from `printer.device`. New programs should use graphics.library directly, see [Graphics Evolution](../06_graphics/graphics_evolution.md).[^gfx]

The two updates with a detailed log, topic by topic:

| Version | Topic | Stated | Checked |
|---|---|---|---|
| 54.248 | Formats | `PIXF_CLUT` to `PIXF_CLUT` in `WritePixelArray()`; writing into `PIXF_ALPHA8` | `PIXF_ALPHA8` works |
| 54.248 | `GetBitMapAttr()` | returned `PIXF_CLUT` for `PIXF_ALPHA8` bitmaps | wrong in 54.226, right in 54.248 |
| 54.248 | Video memory | an attribute for the free memory of the card in bytes; eviction looks at recent use; cleanup in composite | the tag is in the SDK, `graphics/board.h` |
| 54.248 | Alpha masks | `CompositeTagList()` refused masks of the right size, because padding was compared | – |
| 54.248 | Processors | SPE copy routines and the on-board display of the A1222; higher DMA limit and `MicroDelay()` instead of `usleep()` for the PA6T; premature end of DMA on the Sam460ex | – |
| 54.248 | Low memory | global pointers could be destroyed | – |
| 54.248 | Fonts | two errors in the comparison of aspect ratios made `OpenDiskFont()` return the wrong font or reload one for nothing | – |
| 54.256 | DMA | support for P1000 and P5000 | in the code |
| 54.256 | Monitors | 25 Hz as the lowest vertical frequency; 4K modes from EDID 1.4; tolerance for bad range limits | the texts for the limits now print variable values where 54.248 had fixed ones |
| 54.256 | Modes | overflow of the pixel clock at 4K; 4K modes added by hand were discarded; clocks above 340 MHz are refused if the driver returns index 0, as RadeonHD before 2.23 does | – |
| 54.256 | Blit | overlap with a negative horizontal offset | defect not reproduced with 54.226 and 54.248 |

With an old RadeonHD driver the rule for 340 MHz makes the highest modes disappear instead of fail. A newer driver should bring them back.

### The Same Calls Under Three Versions

| Test | 54.226 | 54.248 | 54.256 |
|---|---|---|---|
| Pixel format that `GetBitMapAttr()` reports for a `PIXF_ALPHA8` bitmap | 1, `PIXF_CLUT` | 21, `PIXF_ALPHA8` | 21, `PIXF_ALPHA8` |
| `WritePixelArray()` of 64 bytes into it, read back by `LockBitMapTags()` | 64 of 64 wrong | 0 wrong | 0 wrong |
| `BltBitMap()` inside one bitmap, no vertical offset, horizontal −1, −3, −4, −8, −17 and +1, +3, +8, +17; three kinds of 32-bit bitmaps of 64 × 8 pixels | 0 wrong pixels | 0 wrong pixels | 0 wrong pixels |
| `GCTRL_GetUseDMA` | FALSE | FALSE | FALSE |
| `MoreFlags` of a `buttongclass` object (intuition.library 54.26, 54.28, 54.33) | 0 | 0 | 0x00000400 |
| Gadgets of a window with `WA_IconifyGadget` | 3 | 3 | 4; the new one has the type 0x8295 and stands left of the depth gadget |

These ran on the emulated X5000 with a Radeon of the R200 family.[^tests] The blit was always right, also in the versions that the change log calls defective. That does not refute the log: the defect may need another size, another format, a path that this driver does not take, or a real card.

## Card and Chip Drivers

If you use a Radeon HD or RX card, this table is not about your driver. The RadeonHD versions on the discs are only a start; the drivers in use are products of their own and newer than any package here, see [RadeonHD and RadeonRX](../06_graphics/radeon_hd_and_rx_drivers.md). The read-me files of Updates 5 and 6 already recommended RadeonHD 0.32 or later from another vendor, because older ones could corrupt the display.[^versions]

| Driver | Versions in the packages | Stated changes |
|---|---|---|
| `PCIGraphics.card` | 4.0: 52.4; 4.1 U2: 53.2; U5: 53.4; FE: 53.9; FE U1: 53.15; FE U2: 53.18 | FE U1: identifiers for Radeon "Oland". FE U2: on-board display of the A1222, no longer preferred to a real card |
| `ATIRadeon.chip` | 52.6; 53.20; U3: 53.23; U5: 53.25; FE: 53.28; FE U1: 53.29 | FE U1: monitor data with older graphics.library versions; transparency in compositing on 16-bit screens |
| `SiliconMotion502.chip` | U3: 53.9; FE: 53.10; FE U3: 53.12 | FE U3: PCI bursts, up to 4096 × 2048, reading of monitor data, modes of odd width |
| `3DLabsPermedia2.chip` | 7.26; U3: 7.28; U4: 7.30; FE: 7.33 | U4: swapped colors |
| `3dfxVoodoo.chip` | 7.25; 7.26; FE: 7.27 | – |
| `RadeonHD.chip` | 0.61 on the Sam460ex disc, 0.65 on the X5000 disc, both "lite" builds by their version strings; 2.22, 3.6 and 3.7 come from [Enhancer Software](enhancer_software.md) | – |

A dash means that no read-me or change log mentions the driver.

For Classic cards, time stopped in 2007. The disc of 4.0 has 13 card drivers and 8 chip drivers for cards such as Picasso IV and CyberVision; the Final Edition for Classic has the same files, and no update archive contains a new one.

Warp3D went from 52.1 to 53.1 (4.1 U2), 53.7 (U3), 53.13 (U5), 53.22 (FE) and 53.27 (FE U1). FE U1 states depth and stencil functions and S3TC (DXT) textures for the R100 and R200 drivers. MiniGL went from 1.4 to 2.24 (FE U2). FE U3 contains neither. See [Warp3D](../07_3d/warp3d.md) and [MiniGL](../07_3d/minigl.md).

## intuition.library

The interface has had 234 slots in every release since 4.0. What 54.33 brought are tags and flags, so a program cannot find out by looking for a method. The SDK gives V54.31 as the first version for all three; test for that number.[^intuition]

**`WA_IconifyGadget`** is ignored by older versions: the window opens without the gadget. Below V54.31, add your own. A click arrives as `IDCMP_CLOSEWINDOW` with the value 1 in `Code`, and a program that does not look at `Code` closes its window instead of iconifying.

**`GMORE_BOOPSIGADGET`** distinguishes objects of `gadgetclass` from gadgets that a program filled in by hand. Under 54.26 and 54.28 a `buttongclass` object has `MoreFlags` 0, so a clear flag proves something only from V54.31 on.

**`GMORE_FREEIMAGE`** passes the ownership of the image to the gadget. On an older version the image would never be freed: a leak, not a crash.

| Release | Version | Stated |
|---|---|---|
| 4.0 | 52.4 (7.6.2007) | – |
| 4.1 U2 | 53.30 (2.1.2010) | – |
| 4.1 U3 | 53.32 (16.2.2011) | "Updated Intuition and GUI components" |
| 4.1 U4 | 53.35 (6.9.2011) | aspect ratio of gadgets on wide screens |
| FE | 54.10 (8.10.2014) | no change log found |
| X5000 disc, FE U1 | 54.26 (21.6.2016) | lock-up of the system; native modes redirected at boot on Classic machines; false `MENUPICK` when a parent item is selected after a sub-item |
| FE U2 | 54.28 (3.12.2019) | image `TABCLOSEIMAGE`; workaround for remains of the border when a hidden window is sized. The file ships with debug symbols |
| FE U3 | 54.33 (16.5.2025) | `WA_IconifyGadget`; `GMORE_BOOPSIGADGET` and `GMORE_FREEIMAGE`; fallback to the mode `BOOTVGA`; colored pointer images; crash through an invalid friend bitmap |

## Console

Since FE U1 a user can stop your program with the scroll wheel. Scrolling back in the history stops the output, and because the write does not return, it stops the program that writes, until the cursor is visible again. This is intended. A program that must not stop should not write its log to a console.

`console.device` draws the text windows; `con-handler` is the DOS side of `CON:`, see [Handlers and File Systems](../05_dos/handlers_and_filesystems.md). Between 4.1 U2 and FE both went up by more than 70 revisions, and no text about this step was found.[^versions]

| Release | console.device | con-handler | Stated |
|---|---|---|---|
| 4.0 | 52.4 | 52.3 | – |
| 4.1 U2 | 53.1 | 53.1 | – |
| FE | 53.83 | 53.72 | no change log found |
| X5000 disc, FE U1 | 53.99 | 53.78 | scrolling back stops the output, and so the program, until the cursor is visible again |
| FE U2 | 53.105 | 53.82 | wrong mutex released; several commands separated by line feeds; "Save History" lost the last line |
| FE U3 | 53.130 (8.9.2024) | unchanged | see the next table |

FE U3 has the longest list of any module in this article:

| Group | Stated |
|---|---|
| New | menus; buttons to close tabs; list of all units; jump between screens; `ForceVisible`; backdrop windows; own tab labels; blink and strike-through; palette by an escape sequence; default font from the preferences |
| Limits | 64 shells per window; ring buffer 4096 instead of 256 bytes |
| Changed habits | next and previous tab with right Amiga and `>` or `<`, no longer Alt-Tab; close button on the left; the scroll wheel works only over the window; history saved as nothing, current buffer or whole session |
| Fixed | crashes when resizing, iconifying during output, or shrinking below the minimum; lock-ups when shells open and close quickly; deadlocks with Intuition; cursor, highlighting, cut and paste |

Is it a rewrite? The size does not support the word. The executable code grew from 137,000 to 143,816 bytes, and both versions have about 420 functions. The module now uses `bitmap.image` and the images `TBImages:cancel` for the tabs, and tests for a number of 64 when a shell is added. The files `console.prefs` and `console.catalog` are not new; 53.99 and 53.105 already name them. "Extended, with many repairs" is what the evidence supports.[^console]

## ReAction Classes

Two changes can break a program that relied on the old behavior. `WM_RESTORE` of `window.class` returns FALSE since 54.14 if no saved position exists, where it always returned 1 before. And the event `WMHI_VANILLAKEY` comes at key down, not key up. In FE U2 the sliders and scrollers also got a workaround for programs that never send `GM_LAYOUT`. Do not rely on it: `layout.gadget` sends the method for you. The classes are explained in the [Class Catalog](../08_gui/reaction_class_catalog.md).

What the change logs state, as far as a program can notice it:

| Class | Version | Change |
|---|---|---|
| `window.class` | 54.7 | `WA_CloseGadget` can be set back to FALSE; the wrong IDCMP hook could be used |
| | 54.14 | `WM_RESTORE` returns FALSE if no saved position exists; before, it always returned 1. `WMHI_VANILLAKEY` comes at key down, not key up, carries the character, and also works in a window without a layout. A freeze with subclasses is fixed |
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

The versions behind it; a dot means that the package has no newer file:[^versions]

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

## Workbench and Its Libraries

Workbench 53.67 contains things that its change log does not mention. New strings in the file describe a window "System Information" (CPU and bus speed, memory, vendor and product of expansion boards, with "Save report..."), and there are the texts "Check disk...", "Open root" and "Flush libraries". The disk check names the program `SYS:System/NGFCheck`. No package has that program in `SYS:System`; the X5000 disc has it as `C:NGFCheck`. So the menu item probably needs a file that AmigaOS itself does not deliver.[^workbench]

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

| Module | Course | Stated |
|---|---|---|
| `icon.library` | 52.4; 53.12; U3: 53.13; FE: 53.16; FE U2: 54.6 | FE U2: resolves the path of the icon, needed for `APPDIR:` |
| `asl.library` | 52.5; 53.38; U3: 53.45; U5: 53.46; FE: 53.49; FE U2: 53.54 | FE U2: multi-assigns in the file requester; screen could not close after a requester; selection lost when the directory changed |
| `application.library` | 52.1; 53.10; U3: 53.12; FE U2: 53.29, hotfix 53.30 | U3: "Improved notifications support", without a module name. FE U2: notifications without the program Ringhio; ARexx port renamed to `NOTIFYA`, which breaks old scripts; notifications stay while the user is away |
| `diskfont.library` | 52.5; 53.4; FE: 53.5; FE U1: 53.9; FE U2: 53.13 | FE U1: duplicated `.otag` files; FE U2: vertical position of outline fonts. Both logs tell the user to run `SYS:System/FixFonts` once |
| `datatypes.library` | 52.3; 53.4; FE U1: 54.6; FE U2: 54.7; FE U3: 54.9 | FE U1 announces 54.7 and contains 54.6; FE U3: memory corruption if opened before `AddDataTypes` ran |
| ScreenMode preferences | 52.5; 53.20; U5: 53.23; FE: 53.24; FE U2: 53.27; FE U3: 53.30 | FE U2: 30 Hz as the lowest rate; FE U3: exact frequencies, crash when the last resolution is deleted |
| ContextMenus | 52.3; 53.1; FE: 54.22; FE U1: 54.24; FE U2: 54.25; FE U3: 54.29 | FE U3 announces "53.29"; crash in copy and paste |
| MUI (`muimaster.library`) | 20.2282; 20.2309; FE: 20.6271; X5000 disc: 21.1; FE U2: 21.210; FE U3: 21.227 | MUI 5 since FE U1 |

## Not Known

- What changed between 4.1 Update 2 and the Final Edition in graphics.library, Intuition and console: no change log was found.
- Which programs met the fixed Intuition lock-up of 54.26, and whether other lock-ups remain.
- Speed of the DMA path on a real X5000 or A1222.
- Whether the IPrefs 53.33 that FE U3 announces was ever published.

## References

- AmigaOS 4.1 Update 3 archive, read-me; Updates 4, 5 and 6 archives, `ReadMe.guide`
- FE Update 1, FE Update 2 with hotfix, and FE Update 3 archives, `ChangeLog.guide`, chapters Graphics, Intuition, Console, ReAction or BOOPSI, Libraries, Preferences
- Version strings and disassembly of the modules in these packages and on the discs
- SDK 54.25: `graphics/gfx.h`, `graphics/board.h`, `intuition/intuition.h`, `classes/window.h`, `resources/fsldma.h`, `fsldmares.doc`, `intuition.doc`
- x5000-emu, `docs/os4-defects.md` §6 and `docs/radeon.md` §7, for G1 and G2

## See Also

- [Final Edition Update 3](update3.md)
- [Regressions](regressions.md)
- [Release Matrix](release_matrix.md)
- [What Update 2 Changed](../00_overview/update2_changes.md)
- [Acceleration](../06_graphics/acceleration.md)
- [Known Defects](../13_diagnostics/known_defects.md)
- [Intuition on OS 4](../08_gui/intuition_os4.md)

[^sources]: The 4.0 pre-releases, the update of July 2007, the first edition of 4.1, and 4.1 Update 1 were not available, so changes listed for "4.1 U2" can come from any of them. The archives of Updates 3 to 6 have short read-me files without version numbers; only the Final Edition updates have a change log by module.
[^blit]: The corruption by the blit did not show in a test of the older versions, see "The Same Calls Under Three Versions".
[^open]: Contents of the packages; I1 (one run) and G4 tried on the emulated X5000 with FE U3. That G2 has no effect is our conclusion.
[^dma]: Disassembly of `graphics.library.kmod` 54.256; 54.226 and 54.248 contain no such code. Link addresses: init function 0x01001C68, handler task 0x010BA608, copy functions 0x010B22C0 (RAM to video memory), 0x010B2524 (video memory to RAM), 0x010B2854 (inside video memory), 0x01072FB0 and 0x01073160 (rectangles), loop over the rows 0x01072F50. In the emulator the start-up reports that DMA is not available.
[^limits]: Conditions in the copy functions for the P50XX. The missing test of the flag is at 0x0107316C. The reason for the low limit is our conclusion.
[^gfx]: Versions from the strings of the files, slots from the length of the function table; 218 and 219 were also read in running systems. The tag for free video memory is in SDK `graphics/board.h`. That a newer RadeonHD driver brings the modes back is our conclusion.
[^tests]: FE U1 (graphics.library 54.226), FE U2 (54.248) and FE U3 (54.256). `GCTRL_GetUseDMA` can only be FALSE there, because the emulator has no controller.
[^versions]: Version strings of the files in the packages and on the discs, against the change logs.
[^intuition]: SDK `intuition/intuition.h` and `intuition.doc/OpenWindowTagList`; the first version in a package is 54.33. The two tags were tried under 54.26, 54.28 and 54.33 on the emulated X5000; in 54.33 the flag is set at 0x0108ED14. The leak is our conclusion. Slots counted in the files from 4.0 on, and read in the running systems with 54.26 to 54.33.
[^console]: Compared in the code of 53.105 and 53.130; the test for 64 is at 0x01021C10. Only 19 functions are identical, but the file was also built with another compiler, so this number is no measure of the edits.
[^workbench]: Strings that 53.67 has and 53.62 does not. The windows were not opened.
