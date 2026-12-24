[← Home](../README.md) · [Graphics](README.md)

# Graphics Evolution — From Bitplanes in Chip RAM to RGBA Surfaces in VRAM

<!-- type: concept -->

> **Applies to**: AmigaOS 4.0 to 4.1 FE; AmigaOS 1.x–3.x only as the starting point

## Overview

This article tells how graphics on the Amiga got from the custom chips of 1985 to the graphics cards that AmigaOS 4 uses, and what each step changed for programs. You do not need it to draw a rectangle. It helps when an interface looks strange: why a bitmap must be locked before you touch it, why you allocate it with a "friend", or why the fields of `struct BitMap` do not mean what they say. The answers lie in the order of events.

Two words first. In a **planar** picture the bits of one pixel are spread over several separate areas of memory, the *bitplanes*. In a **chunky** picture all bits of a pixel lie together, as on every graphics card. *Chip RAM* is the part of an old Amiga's memory that its display chips can reach; *video memory* (VRAM) is the memory on a graphics card. [Bitmaps and RastPorts](bitmaps_and_rastports.md) explains the bitmap of today.

The distance covered is easy to see in numbers. A Workbench screen of 1280×800 in 32-bit color needs 4,000 KiB. That is almost twice the largest chip RAM of an Amiga 4000, for one screen, before any window has a surface of its own. On an emulated X5000 the same desktop with a few windows occupies about 49 MiB of video memory.[^desktop]

More memory alone does not get you from the first number to the last. The original graphics.library was written for one display chip: pixels are spread over bitplanes in chip RAM, CPU and chipset share that memory, and the display hardware can show any part of it. RTG (retargetable graphics) gave up the single chip and the planes, PCI cards the common byte order, and AmigaOS 4.1 the idea that a window is a part of the screen. On cards with gigabytes of memory, the CPU cannot even reach every pixel.

The programming interface survived all of it. That is why `struct BitMap` looks familiar in AmigaOS 4 and means something else.

---

## Six Steps Since 1985

```mermaid
timeline
    1985 : Bitplanes in chip RAM
    1992 : EGS and Retina, each with its own software
    1995 : CyberGraphX, true color for Workbench
    1996 : Picasso96, card and chip drivers
    2004 : OS 4.0 pre-release, native PowerPC Picasso96
    2008 : OS 4.1, one surface per window
    2012 : RadeonHD 0.53, VRAM manager with paging
    2014 : Final Edition, RTG inside graphics.library
    2015 : RadeonHD 2.9, least recently used first
```

Each step moved the pixels somewhere else, and each time it was the application that had to unlearn something:

| Step | Where pixels live | Who draws | What the application had to change |
|---|---|---|---|
| Planar | Chip RAM, bitplanes | Blitter, CPU | Nothing: this is the original contract |
| EGS and similar | Board memory, chunky | Board blitter through a private API | Nothing in the Workbench emulation; for more than 256 colors, a separate API |
| CyberGraphX, Picasso96 | Board memory; fast RAM when off-screen or full | Board blitter, else CPU | Stop writing to `Planes[]`; lock, or use chunky calls |
| OS 4.0 | The same, over PCI or AGP | Chip driver in PowerPC code | Recompile; no custom chips on most machines |
| OS 4.1 | One RGBA surface per window | 2D engine and 3D engine | Stop reading or patching the screen bitmap |
| RadeonHD and later | VRAM of which the CPU may see only a part | Shader core on newer chips | Nothing for 2D; 3D drivers use a resource manager |

The sections below take the steps one by one.[^steps]

---

## 1985: Bitplanes in Chip RAM, and Their Limits

With *n* bitplanes, one pixel is spread over *n* bytes in *n* places. This saves memory when a screen has 4 colors. It is slow when it has 256, and it makes no sense for 16 million: three times eight planes would need 24 separate accesses for one pixel. The Advanced Graphics Architecture (AGA) stopped at eight planes and 2 MB of chip RAM.

Speed is only half of the problem, because the interface exposes the implementation. `struct BitMap` holds plane pointers, programs calculated addresses from them, and the operating system promised that the memory is reachable by the blitter. Code of that kind cannot run on a graphics card at any speed, because a card has no planes.

The structure still exists in the AmigaOS 4 SDK, with the same members:

```c sdk=graphics/gfx.h
struct BitMap
{
    uint16   BytesPerRow;
    uint16   Rows;
    uint8    Flags;
    uint8    Depth;
    uint16   pad;
    PLANEPTR Planes[8];
};
```

For a screen on a graphics card its content is a disguise. On the X5000, `Depth` said 8 for a 32-bit bitmap, `Planes[0]` was the address in video memory, and `Planes[1]` pointed to private data.[^bitmap] `BytesPerRow` is 16 bits wide and cannot describe every bitmap.

---

## 1992: EGS and Retina, Cards with Their Own Software

The first cards came with software of their own, and each maker's was different. EGS (Enhanced Graphics System), written by Viona Development and used by the Piccolo and Spectrum boards, was a second display system next to the Amiga one, with its own screens and windows. It was shown in April 1992 with the GVP EGS 110/24 card. Magazines discussed it as a possible standard, but it worked with few existing applications.[^egs]

Workbench and other Intuition screens reached such a card only through a separate *Workbench emulation*, usually with 16 or 256 colors at most. Deeper screens were for programs written for EGS. An application therefore needed one port per display system, and the user lived with two sets of screens: Intuition knew nothing of the EGS screens and could not flip to them.

The Retina is dated 1992, too, and has a driver called RetinaEmu. How many colors its Workbench had is not clear: the same source says 24 bits in one place and four colors in another.[^retina]

---

## 1995 and 1996: CyberGraphX and Picasso96

The way out was to leave Intuition in charge and replace what lies below it. **CyberGraphX**, by Thomas Sontowski and Frank Mariak, came in 1995 with the CyberVision 64. According to Wikipedia it was the first RTG software with full true-color screens for Workbench and for applications, though the doubt about the Retina touches this claim. **Picasso96**, by Alexander Kneer and Tobias Abt, followed in 1996 for the cards of Village Tronic and is largely compatible with it. Both do the same trick: they replace functions of graphics.library, so that `RectFill()` or `Text()` on a card's bitmap goes to a card driver.[^rtg]

### What Changed for Applications

Bitmaps became opaque. You allocate one with a *friend* bitmap and accept the format that comes back. Direct access needs a lock: only between lock and unlock does the bitmap have an address, because at any other time it may move between card and system memory. Copying chunky pixels became a function call, `WritePixelArray()` in CyberGraphX and `p96WritePixelArray()` in Picasso96.

With chunky pixels came the pixel format. The two systems number their formats differently, and the Picasso96 numbers are the ones that survive as `PIXF_...` in graphics.library.[^formats]

### What Changed for Drivers

Picasso96 split the driver in two. A *card* driver knows the bus glue, a *chip* driver knows the graphics chip, and both share a `BoardInfo` structure with state and function pointers. All drawing functions are optional: the core supplies a default that uses the CPU.[^p96] This is still the driver model of AmigaOS 4; see [Graphics Drivers](graphics_drivers.md).

### Rules That Come from Small Card Memories

| Card | Year | Bus | Memory |
|---|---|---|---|
| Picasso II | 1993 | Zorro II | 1 or 2 MB |
| CyberVision 64 | 1995 | Zorro III | 2 or 4 MB |
| Picasso IV | 1996 | Zorro II and III | 4 MB |
| CyberVision PPC | 1998 | local PCI | 8 MB, 3D chip Permedia 2 |

With 2 MB, one 1024×768 screen in 16-bit color (1,536 KiB) leaves room for almost nothing else.[^cards] Moving bitmaps between card and fast RAM was the normal case. Two rules that still hold come from there: a bitmap has no fixed address, and an allocation with a friend may legally end up in system memory.

---

## 2004: AmigaOS 4.0, Native Picasso96

The AmigaOS 4.0 feature list of January 2003 names "Picasso 96 V3" as its RTG system, which "bypasses" the built-in graphics modes of the chipset. A PowerPC-native Picasso96 arrived in the developer pre-release update of October 2004.[^os40]

What had changed was the machine around it. The AmigaOne has no custom chips, so RTG turned from an option into the only display. The display driver now had to be a Kickstart module, because there is no other output during start-up. And it had to deal with byte order: PCI cards are little-endian by nature, the CPU is big-endian. Drivers use byte swappers in the card's aperture, which [Framebuffers and VRAM](framebuffers_and_vram.md) shows at work. The names `PIXF_R5G6B5PC` and similar mark formats with PC byte order.

---

## 2008: AmigaOS 4.1, One Surface per Window

AmigaOS 4.1, announced in July 2008 and released in August or September ([the sources differ](../00_overview/history.md)), contained "3D hardware accelerated" Porter/Duff image composition. The hardware path needed a Radeon R100 or R200.[^os41] The alpha channel, until then the unused fourth byte of a 32-bit pixel, got a meaning. `graphics/gfx.h` still says "A unused alpha channel" next to `PIXF_A8R8G8B8`; for composition this is obsolete.

| Property | Before | With compositing |
|---|---|---|
| Window content | Visible part on the screen, hidden parts in small backing bitmaps | One surface for the complete window |
| Moving a window | Blit on the screen, repair damage behind it | New position of a rectangle at the next composition |
| Uncovering a simple refresh window | Application must redraw | Content is still in the surface |
| VRAM for windows | About the visible area | Sum of all window areas |
| Part of the graphics chip that does the work | 2D blitter | 3D engine, textured rectangles |

<img src="assets/window_storage_before_after.svg" width="980" alt="Before: the screen bitmap holds window B and the visible part of window A, and only the hidden part of A lies in a small backing bitmap. With compositing: A and B each have a complete surface off-screen, and the 3D engine blends both into the screen bitmap">

*On the left, look for window A: it exists in two pieces, one of them on the screen. On the right it is whole, and the screen bitmap is only a result. Not to scale. The back buffer between the surfaces and the screen is left out; [Compositing](compositing.md#surfaces) shows it.*[^surfaces]

From here on the size of the video memory (VRAM) matters. Each window costs width × height × 4 bytes, whether it is visible or not. The driver got one new entry, a compose function, and with it the need to use the 3D part of the chip.

AmigaOS 4.1 Final Edition (2014) then merged the RTG core into the graphics.library module. What had needed P96 or CyberGraphX became part of the system interface: `LockBitMapTagList()`, `WritePixelArray()`, `GetBoardDataTagList()`, all V54.[^fe]

---

## 2012 and Later: Video Memory the CPU Cannot Reach

Picasso96 describes a board by a base address and a size. In this lies one more assumption of 1996: **all memory of the card is mapped**. A PCI card shows its memory through a window that a base address register (BAR) defines, and on many cards this window covers 256 MiB, whatever the size of the VRAM.

Hans de Ruiter, the author of the RadeonHD driver, stated the problem in 2011 for a card with 1 GiB: "only 256 MiB is visible to the CPU over the PCIe/PCI bus; the rest is only accessible by the GPU", the graphics processing unit. Since Picasso96 expects direct access, it can use only the visible part. At that time the driver used some of the rest as a scratch area for overlapping blits.[^visible]

The answers came in stages:

| Stage | Mechanism |
|---|---|
| RadeonHD 0.53, 2012 | Driver-owned VRAM manager with paging: buffers can exceed the VRAM, the least used ones are kept in RAM. Shared with 3D drivers through `RadeonHD_RM.resource` |
| RadeonHD 2.9, 2015 | Least-recently-used policy for paging |
| graphics.library 54 | `GBD_InternalMemorySize`: size with VRAM "that is not CPU accessible", separate from `GBD_TotalMemory` |
| RadeonHD 3.1, 2017 | The resource for 3D drivers can use all VRAM, including the part that only the GPU reaches |
| RadeonHD 3.x | "64-bit VRAM support" |
| RadeonRX 2.11 | Separate pools for visible and invisible VRAM, moved by GPU copies |

So a 2 GiB card gives graphics.library a window for bitmaps, and the 3D drivers a large area for textures and buffers behind it.[^stages] The [bars in Framebuffers and VRAM](framebuffers_and_vram.md#aperture-size-and-vram-size-are-two-numbers) show the proportion.

The trick of PC makers, a BAR resized to several gigabytes, would not help on an X5000. Its kernel treats the lower half of a 64-bit BAR as a 32-bit BAR, and the PCIe window is 512 MiB. From these two numbers we conclude that such a BAR could not be mapped.[^bar]

---

## Which Operations Moved to the GPU

Fills, copies, lines and mono templates went to a 2D engine with the first RTG cards and are still there. Composition went to the 3D engine with 4.1. The driver for the newest cards has given up the 2D engine altogether: RadeonRX draws even fills and copies through the 3D pipeline, with small shaders.[^rx]

Text, pixel uploads and format conversion were still CPU work with the one driver that was measured call by call. The table is in [Acceleration](acceleration.md).

---

## Which Generation of Calls to Use

Old programs keep running on the old interfaces, but new code has no reason to touch them:[^calls]

| Calls | Use for | Do not use for |
|---|---|---|
| graphics.library V54 | All new code | Programs that must run on 4.1 before the Final Edition |
| `CompositeTags()` (V53) | Scaling, blending, video | Bitmaps in unsupported formats; see [Compositing](compositing.md) |
| Picasso96API | Ports of existing 3.x sources | New code: deprecated since graphics 54.177 |
| cybergraphics.library | Existing binaries and sources | New code: the library is a compatibility layer, version 43.0 of 2002 |
| Planar calls, `BltTemplate()` | One-bit masks, icons, fonts | Pictures |

**Porting a source that uses one of the old libraries?** The table of old and new calls, call by call, for Picasso96 and for CyberGraphX is in [Choosing the Right API](../15_references/api_selection.md#graphicslibrary-picasso96-cybergraphx). Read its last paragraph before you compile: `WritePixelArray()`, `ReadPixelArray()` and `LockBitMapTags()` exist in cybergraphics.library and in graphics.library V54 under the same names with different arguments, and with `__USE_INLINE__` the header included last decides without a warning which one old code reaches. Shapes drawn through a one-bit mask are treated in [Bitmaps and RastPorts](bitmaps_and_rastports.md#shapes-with-a-mask-from-bltmaskbitmaprastport-to-alpha).

---

## Example: Bitmaps in the Manner of 1985, 1996 and 2008

The program allocates the same picture size in the manner of 1985, 1996 and 2008 and prints what it got. It links with `-lauto`.[^example]

```c
#include <proto/exec.h>
#include <proto/graphics.h>
#include <proto/intuition.h>
#include <graphics/gfx.h>
#include <stdio.h>

static void show(const char *name, struct BitMap *bm)
{
    APTR base = NULL;
    uint32 bpr = 0, fmt = PIXF_NONE;
    BOOL board = FALSE;

    if (bm == NULL) {
        printf("%-22s allocation failed\n", name);
        return;
    }
    APTR lock = IGraphics->LockBitMapTags(bm,
        LBM_BaseAddress, &base, LBM_BytesPerRow, &bpr,
        LBM_PixelFormat, &fmt, LBM_IsOnBoard, &board, TAG_DONE);
    if (lock != NULL) {
        IGraphics->UnlockBitMap(lock);
        printf("%-22s chunky, format %lu, %lu bytes per row, in %s\n",
               name, fmt, bpr, board ? "VRAM" : "system RAM");
    } else {
        printf("%-22s not lockable: planar, depth %lu\n",
               name, IGraphics->GetBitMapAttr(bm, BMA_DEPTH));
    }
}

int main(void)
{
    struct Screen *scr = IIntuition->LockPubScreen(NULL);
    if (scr == NULL) return 5;
    struct BitMap *friend_bm = scr->RastPort.BitMap;

    /* 1985: planes, no friend */
    struct BitMap *planar = IGraphics->AllocBitMap(200, 100, 8,
        BMF_DISPLAYABLE | BMF_CLEAR, NULL);
    /* 1996: chunky with an explicit format */
    struct BitMap *chunky = IGraphics->AllocBitMapTags(200, 100, 16,
        BMATags_PixelFormat, PIXF_R5G6B5, BMATags_Displayable, TRUE, TAG_DONE);
    /* 2008: a surface next to the screen */
    struct BitMap *surface = IGraphics->AllocBitMapTags(200, 100, 32,
        BMATags_Friend, friend_bm, BMATags_Displayable, TRUE, TAG_DONE);

    show("AllocBitMap, planar", planar);
    show("RGB565, no friend", chunky);
    show("friend of the screen", surface);

    if (surface != NULL) IGraphics->FreeBitMap(surface);
    if (chunky != NULL) IGraphics->FreeBitMap(chunky);
    if (planar != NULL) IGraphics->FreeBitMap(planar);
    IIntuition->UnlockPubScreen(NULL, scr);
    return 0;
}
```

---

## Best Practices

1. Treat a bitmap as a handle: ask `GetBitMapAttr()` for its properties, never read the structure.
2. Allocate with `AllocBitMapTags()` and a friend, and accept the format that comes back.
3. Lock for direct access, and forget address, row length and format after the unlock.
4. Leave format conversion to `WritePixelArray()`.
5. Use `GBD_TotalMemory` and `GBD_FreeMemory` when you plan bitmaps.
6. Do not open the Picasso96 or CyberGraphX libraries in new code.

---

## Pitfalls and Antipatterns

### Computing Addresses from the BitMap Structure

```c fragment
/* Wrong on every graphics card. Planes[0] may be stale,
   Planes[1] is not a plane, Depth does not say how large a pixel is. */
uint8 *p = bm->Planes[0] + y * bm->BytesPerRow + x / 8;
```

```c fragment
/* Right, here for a 32-bit format. */
APTR base; uint32 bpr, fmt;
APTR lock = IGraphics->LockBitMapTags(bm, LBM_BaseAddress, &base,
    LBM_BytesPerRow, &bpr, LBM_PixelFormat, &fmt, TAG_DONE);
if (lock != NULL) {
    if (fmt == PIXF_A8R8G8B8)
        *(uint32 *)((uint8 *)base + y * bpr + x * 4) = 0xFF204060;
    IGraphics->UnlockBitMap(lock);
}
```

Lock the bitmap and use the address, the row length and the format that the lock returns. All three are valid only until `UnlockBitMap()`.

### Hard-Coding the Pixel Format

A 32-bit screen was `PIXF_A8R8G8B8` on the Radeon 9000 measured here. On Southern Islands cards, 16-bit screens are little-endian since RadeonHD 2.4 (August 2014), because these chips no longer support big-endian 16-bit bitmaps and textures.[^southern] A program that hard-codes `PIXF_R5G6B5` swaps colors on such a screen. Ask for the format, or let `WritePixelArray()` convert.

### Reporting Total Card Memory as Usable Bitmap Memory

`GBD_InternalMemorySize` counts memory that no bitmap lock can reach. Use `GBD_TotalMemory` and `GBD_FreeMemory` for bitmap decisions.

### Taking CyberGraphX or Picasso96 for the Graphics System

The names CyberGraphX and Picasso96 still open libraries, so it is easy to believe that they are the graphics system. They are front ends. A query such as "is this a CyberGraphX bitmap?" answers a question of 1996.

---

## Compared with Other Systems

The other desktop systems made the last big step too, from windows that share the screen bitmap to windows with surfaces of their own that a compositor combines:[^others]

| System | Before | Windows with surfaces of their own |
|---|---|---|
| Mac OS | QuickDraw, drawing into the screen | Mac OS X: Quartz compositor in 2001, hardware accelerated as Quartz Extreme in 2002 |
| Linux | X11, drawing into the screen | Composite extension of X in 2004, Wayland from 2008 on |
| Windows | GDI, drawing into the screen | Desktop Window Manager of Vista, January 2007 |
| **AmigaOS** | graphics.library and layers | **4.1 in 2008** |

What AmigaOS kept is the more unusual part: the drawing interface of 1985 works on top of the compositor. AmigaOS has no equivalent of the kernel mode-setting and buffer-sharing work on Linux. Memory management is per driver: RadeonHD and RadeonRX have managers of their own, the older ATIRadeon driver relies on the RTG core.

---

## References

- Wikipedia, "Retargetable graphics": <https://en.wikipedia.org/wiki/Retargetable_graphics>
- Wikipedia, "CyberGraphX": <https://en.wikipedia.org/wiki/CyberGraphX>
- Brian Wright, "EGS FAQ", in Amiga Report 2.05: <https://bigbookofamigahardware.com/amigareport/www.amigareport.com/ar205/p1-8.html>
- Amiga Hardware Database: [Retina](https://amiga.resource.cx/exp/retina), [Picasso II](https://amiga.resource.cx/exp/picasso2), [CyberVision 64](https://amiga.resource.cx/exp/cybervision64), [Picasso IV](https://amiga.resource.cx/exp/picasso4), [CyberVision PPC](https://amiga.resource.cx/exp/cybervisionppc)
- Individual Computers, "P96 Driver Development": <https://wiki.icomp.de/wiki/P96_Driver_Development>
- Hyperion Entertainment, "AmigaOS 4.0 features", January 7, 2003: <https://ftp.fau.de/mirrors/aminet/docs/anno/amigaos40features.pdf>
- Hyperion Entertainment, "First AmigaOS 4.0 Pre-Release update available", October 10, 2004: <https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/84-first-amigaos-40-pre-release-update-available>
- Hyperion Entertainment, "Announcing AmigaOS 4.1", July 11, 2008: <https://hyperion-entertainment.com/index.php/news/36-amigaos-4x/60-announcing-amigaos-41>
- Hyperion Entertainment, "AmigaOS 4.1 Final Edition", October 27, 2014: <https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/157-amigaos-41-final-edition>
- Hyperion forum, posts by Hans de Ruiter, August 16, 2011: <https://forum-quelle.hyperion-entertainment.com/viewtopic.php?p=3028>
- amiga-news.de, RadeonHD driver 0.53, September 19, 2012: <https://amiga-news.de/en/news/AN-2012-09-00052-EN.html>
- Hans de Ruiter, "RadeonHD_RM.resource Test 2 (VRAM paging)": <https://hdrlab.org.nz/projects/amiga-os-4-projects/radeonhd-driver/radeonhd-development-log/radeonhd-rm-resource-test-2-vram-paging>
- Amiga wiki, "RadeonHD", archived copy: <https://web.archive.org/web/20251208161156/https://wiki.amiga.org/index.php?title=RadeonHD>
- SDK 54.25: `graphics/gfx.h`, `libraries/Picasso96.h`, `cybergraphx/cybergraphics.h`; autodocs `graphics.doc`, `Picasso96API.doc`
- RadeonHD 2.22, Readme with version history (from Enhancer Software 1.3 to 1.5; the X5000 disc has 0.65); RadeonHD 3.7, Readme
- x5000-emu, `docs/os4-pcie.md` §4 and §6.5, `research/radeon-polaris`

The dates before 2003 come from secondary sources; no contemporary primary source was checked.

## See Also

- [Graphics Stack](graphics_stack.md) — the result of this history
- [Framebuffers and VRAM](framebuffers_and_vram.md)
- [Compositing](compositing.md)
- [Graphics Drivers](graphics_drivers.md)
- [3D Overview](../07_3d/3d_overview.md) — the same generation change on the 3D side

[^desktop]: Measured on the emulated X5000, graphics.library 54.226, with an emulated Radeon 9000.
[^steps]: Dates and owners of the steps from the sources named in the sections below. The last column is our conclusion from the interfaces of each generation.
[^bitmap]: `graphics/gfx.h`; values read from the Workbench screen of the emulated X5000, graphics.library 54.226.
[^egs]: EGS, its first showing and the magazines: Wikipedia, "Retargetable graphics". Workbench emulation and separate screens: "EGS FAQ".
[^retina]: Date and RetinaEmu: Amiga Hardware Database, Retina. Colors: Wikipedia, "Retargetable graphics".
[^rtg]: Wikipedia, "Retargetable graphics"; for the authors of CyberGraphX, later with phase5, Wikipedia, "CyberGraphX". The authors of Picasso96 are named in the copyright text of graphics.library 54.226.
[^formats]: `cybergraphx/cybergraphics.h`, `libraries/Picasso96.h` and `graphics/gfx.h` compared.
[^p96]: "P96 Driver Development", see References.
[^cards]: Amiga Hardware Database, the pages of the four cards.
[^os40]: "AmigaOS 4.0 features" and the announcement of the pre-release update, both by Hyperion.
[^os41]: "Announcing AmigaOS 4.1", see References.
[^surfaces]: Right-hand side: layer bitmaps read on the emulated X5000 with graphics.library 54.226, among them the content of a window behind another. Left-hand side: concluded from the layers model of AmigaOS 3.x.
[^fe]: Announcement of the Final Edition, see References; `graphics.doc` for the version of the functions.
[^visible]: Posts in the Hyperion forum, August 16, 2011, see References.
[^stages]: 0.53: amiga-news.de and the development log of the driver. 2.9 and 3.1: Readme files of RadeonHD 2.22 and 3.7. The tag: `graphics.doc/GetBoardDataTagList`. "64-bit VRAM support": Amiga wiki, "RadeonHD". RadeonRX: disassembly of RadeonRX.chip 2.11; x5000-emu, `research/radeon-polaris`.
[^bar]: Disassembly of the X5000 kernel 53.89; x5000-emu, `docs/os4-pcie.md` §4 and §6.5.
[^rx]: Disassembly of RadeonRX.chip 2.11; x5000-emu, `research/radeon-polaris`.
[^example]: Run on the emulated X5000 with graphics.library 54.226.
[^calls]: `Picasso96API.doc`; version of cybergraphics.library read on the emulated X5000.
[^others]: Mac OS: Apple, [Imaging With QuickDraw](https://developer.apple.com/library/archive/documentation/mac/QuickDraw/QuickDraw-13.html); press releases on [Quartz](https://www.apple.com/newsroom/2000/01/05Apple-Unveils-Mac-OS-X/), on the [first release](https://www.apple.com/newsroom/2001/03/21Mac-OS-X-Hits-Stores-This-Weekend/) and on [Quartz Extreme](https://www.apple.com/newsroom/2002/05/06Apple-Previews-Jaguar-the-Next-Major-Release-of-Mac-OS-X/). Linux: [Composite protocol](https://www.x.org/releases/current/doc/compositeproto/compositeproto.txt), [release notes of X11R6.8](https://www.x.org/archive/X11R6.8.0/doc/RELNOTES.html), September 2004, and the [announcement of Wayland](https://hoegsberg.blogspot.com/2008/11/premature-publicity-is-better-than-no.html) by its author, November 2008. Windows: Microsoft, [Desktop Window Manager](https://learn.microsoft.com/en-us/windows/win32/dwm/dwm-overview) and [dates of Vista](https://learn.microsoft.com/en-us/lifecycle/products/windows-vista).
[^southern]: RadeonHD 2.22, Readme, version history.
