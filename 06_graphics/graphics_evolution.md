[← Home](../README.md) · [Graphics](README.md)

# Graphics Evolution — From Bitplanes in Chip RAM to RGBA Surfaces in VRAM

> **Type**: concept
> **Applies to**: AmigaOS 4.0 to 4.1 FE; AmigaOS 1.x–3.x only as the starting point

## Overview

A Workbench screen of 1280×800 in 32-bit color needs 4,000 KiB. That is almost twice the largest chip RAM of an Amiga 4000, for one screen, before any window has a surface of its own. On the test system the same desktop with a few windows occupies about 49 MiB of video memory [Live]. Between these two numbers lies a change of model, not only of size.

The original graphics.library was written against one display chip: pixels are spread over bitplanes, the planes are in chip RAM, CPU and chipset share that memory, and the display hardware can show any part of it. Every step since then broke one of these assumptions. RTG (retargetable graphics) broke "one chip" and "planar". PCI cards broke "same byte order". AmigaOS 4.1 broke "a window is a part of the screen". Cards with gigabytes of memory broke "the CPU can reach every pixel".

The application interface survived all of it, which is why old constructs such as `struct BitMap` look familiar in AmigaOS 4 and mean something else. This article explains what each step changed for applications and for drivers.

---

## The Steps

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

| Step | Where pixels live | Who draws | What the application had to change |
|---|---|---|---|
| Planar | Chip RAM, bitplanes | Blitter, CPU | nothing: this is the original contract |
| EGS and similar | Board memory, chunky | Board blitter through a private API | Nothing in the Workbench emulation; for more than 256 colors, a separate API |
| CyberGraphX, Picasso96 | Board memory; fast RAM when off-screen or full | Board blitter, else CPU | Stop writing to `Planes[]`; lock, or use chunky calls |
| OS 4.0 | The same, over PCI or AGP | Chip driver in PowerPC code | Recompile; no custom chips on most machines |
| OS 4.1 | One RGBA surface per window | 2D engine and 3D engine | Stop reading or patching the screen bitmap |
| RadeonHD and later | VRAM of which the CPU may see only a part | Shader core on newer chips | Nothing for 2D; 3D drivers use a resource manager |

[Web 1] [Web 2] [Web 3] [Web 4] [Inferred: last column, from the interfaces discussed below]

---

## Step 1: The Planar Contract, and Why It Failed

With *n* bitplanes, one pixel is spread over *n* bytes in *n* places. This saves memory when a screen has 4 colors. It is slow when it has 256, and it has no useful meaning for 16 million: three times eight planes would need 24 separate accesses for one pixel. The Advanced Graphics Architecture (AGA) stopped at eight planes and 2 MB of chip RAM.

The interface leaked the implementation. `struct BitMap` holds plane pointers, programs calculated addresses from them, and the operating system promised that the memory is reachable by the blitter. Code of that kind cannot run on a graphics card at any speed, because a card has no planes.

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

For a screen on a graphics card the content is a disguise: `Depth` said 8 for a 32-bit bitmap, `Planes[0]` was the address in video memory, and `Planes[1]` pointed to private data [Live]. `BytesPerRow` is 16 bits wide and cannot describe every bitmap.

---

## Step 2: Graphics Cards With Their Own World

The first cards came with software of their own, and each maker's was different. EGS (Enhanced Graphics System), written by Viona Development and used by the Piccolo and Spectrum boards, was a display system next to the Amiga one, with its own screens and windows. It was shown in April 1992 with the GVP EGS 110/24 card [Web 1]. A separate *Workbench emulation* put Workbench and other Intuition screens on the card [Web 17], but usually with 16 or 256 colors at most; deeper screens were only for programs written for that system. Magazines discussed EGS as a possible standard, but its compatibility with most applications was limited [Web 1].

The Retina is dated 1992, too; the hardware database lists a driver RetinaEmu for it [Web 5]. How many colors its Workbench had is not clear: the same article says 24 bits in one place and four colors in another [Web 1].

For an application this meant one port per display system. For the user it meant two sets of screens: Intuition knew nothing of the EGS screens and could not flip to them [Web 17].

---

## Step 3: System RTG — CyberGraphX and Picasso96

**CyberGraphX** (Thomas Sontowski and Frank Mariak, later with phase5 [Web 6]) came in 1995 with the CyberVision 64. According to Wikipedia it was the first RTG software that allowed full true-color screens for Workbench and for applications [Web 1]; the note on the Retina above limits this claim. **Picasso96** (Alexander Kneer and Tobias Abt, named in the copyright text of graphics.library [RE: 54.226, strings]) followed in 1996 for the cards of Village Tronic and is largely compatible with it [Web 1]. Both do the same trick: they replace functions of graphics.library, so that `RectFill()` or `Text()` on a card's bitmap goes to a card driver.

### What changed for applications

1. **Bitmaps became opaque.** You allocate with a *friend* bitmap and accept the result's format.
2. **A pixel format appeared.** The enumeration of CyberGraphX and the one of Picasso96 differ in their values; the Picasso96 numbers are the ones that survive as `PIXF_...` in graphics.library [SDK cybergraphx/cybergraphics.h] [SDK libraries/Picasso96.h] [SDK graphics/gfx.h].
3. **Direct access needs a lock.** Between lock and unlock the bitmap has an address. Outside, it may move between card and system memory.
4. **Chunky transfers became functions**: `WritePixelArray()` in CyberGraphX, `p96WritePixelArray()` in Picasso96.

### What changed for drivers

Picasso96 split the driver. A *card* driver knows the bus glue, a *chip* driver knows the graphics chip, and both share a `BoardInfo` structure with state and function pointers. All drawing functions are optional: the core supplies a default that uses the CPU [Web 7]. This is still the driver model of AmigaOS 4; see [Graphics Drivers](graphics_drivers.md).

### Memory of the time

| Card | Year | Bus | Memory |
|---|---|---|---|
| Picasso II | 1993 | Zorro II | 1 or 2 MB |
| CyberVision 64 | 1995 | Zorro III | 2 or 4 MB |
| Picasso IV | 1996 | Zorro II and III | 4 MB |
| CyberVision PPC | 1998 | local PCI | 8 MB, 3D chip Permedia 2 |

[Web 8] [Web 9] [Web 10] [Web 11]

With 2 MB, one 1024×768 screen in 16-bit color leaves room for almost nothing else (1,536 KiB). Moving bitmaps between card and fast RAM was the normal case. This explains two rules that still hold: a bitmap has no fixed address, and an allocation with a friend may legally end up in system memory.

---

## Step 4: AmigaOS 4.0 — The Same Model, Native

The AmigaOS 4.0 feature list of January 2003 names "Picasso 96 V3" as its RTG system, which "bypasses" the built-in graphics modes of the chipset [Web 12]. A PowerPC-native Picasso96 arrived in the developer pre-release update of October 2004 [Web 3].

What was different was the machine. The AmigaOne has no custom chips, so RTG changed from an option to the only display. Two consequences:

- **Byte order.** PCI cards are little-endian by nature, the CPU is big-endian. Drivers use byte swappers in the card's aperture. The names `PIXF_R5G6B5PC` and similar mark formats with PC byte order. [Framebuffers and VRAM](framebuffers_and_vram.md) shows the swapper at work.
- **Drivers before DOS.** The display driver must be a Kickstart module, because there is no other output during start-up.

---

## Step 5: AmigaOS 4.1 — Windows Become Surfaces

AmigaOS 4.1, announced in July 2008 and released in August or September ([the sources differ](../00_overview/history.md)), contained "3D hardware accelerated" Porter/Duff image composition [Web 2]. The hardware path needed a Radeon R100 or R200 [Web 2]. The alpha channel, until then the unused fourth byte of a 32-bit pixel, now has a meaning. The headers still say "A unused alpha channel" next to `PIXF_A8R8G8B8` [SDK graphics/gfx.h]; for composition this is obsolete.

| Property | Before | With compositing |
|---|---|---|
| Window content | Visible part on the screen, hidden parts in small backing bitmaps | One surface for the complete window |
| Moving a window | Blit on the screen, repair damage behind it | New position of a rectangle at the next composition |
| Uncovering a simple refresh window | Application must redraw | Content is still in the surface |
| VRAM for windows | About the visible area | Sum of all window areas |
| Unit of the GPU (graphics processing unit) | 2D blitter | 3D engine, textured rectangles |

[Live: layer bitmaps, reading a window behind another] [Inferred: first column from the 3.x layers model]

<img src="assets/window_storage_before_after.svg" width="980" alt="Before: the screen bitmap holds window B and the visible part of window A, and only the hidden part of A lies in a small backing bitmap. With compositing: A and B each have a complete surface off-screen, and the 3D engine blends both into the screen bitmap">

*Drawn from the table above: the left half is [Inferred] from the 3.x layers model, the right half follows the layer bitmaps of graphics.library 54.226 [Live, emulated X5000]. Not to scale. The back buffer between the surfaces and the screen is left out; [Compositing](compositing.md#surfaces) shows it.*

This step made VRAM size matter. Each window costs width × height × 4 bytes, whether it is visible or not. For the driver it added one entry, a compose function, whose implementation needs the 3D part of the chip.

AmigaOS 4.1 Final Edition (2014) then merged the RTG core into the graphics.library module [Web 13] and gave graphics.library its own calls for what had needed P96 or CyberGraphX: `LockBitMapTagList()`, `WritePixelArray()`, `GetBoardDataTagList()`, all V54 [AutoDoc graphics.doc].

---

## Step 6: More Memory Than the CPU Can See

Picasso96 describes a board by a base address and a size. This contains one more assumption of 1996: **all memory of the card is mapped**. The window through which a PCI card shows its memory is a base address register (BAR), and on many cards it covers 256 MiB, whatever the size of the VRAM.

The author of the RadeonHD driver stated the problem in 2011 for a card with 1 GiB: "only 256 MiB is visible to the CPU over the PCIe/PCI bus; the rest is only accessible by the GPU", and since Picasso96 expects direct access, it can use only the visible part [Web 4]. At that time the driver used some of the rest as a scratch area for overlapping blits.

The answers came in stages:

| Stage | Mechanism | Source |
|---|---|---|
| RadeonHD 0.53, 2012 | Driver-owned VRAM manager with paging: buffers can exceed the VRAM, the least used ones are kept in RAM. Shared with 3D drivers through `RadeonHD_RM.resource` | [Web 14] [Web 15] |
| RadeonHD 2.9, 2015 | Least-recently-used policy for paging | RadeonHD 2.22, Readme |
| graphics.library 54 | `GBD_InternalMemorySize`: size with VRAM "that is not CPU accessible", separate from `GBD_TotalMemory` | [AutoDoc graphics.doc/GetBoardDataTagList] |
| RadeonHD 3.1, 2017 | The resource for 3D drivers can use all VRAM, including the part that only the GPU reaches | RadeonHD 3.7, Readme |
| RadeonHD 3.x | "64-bit VRAM support" | [Web 16] |
| RadeonRX 2.11 | Separate pools for visible and invisible VRAM, moved by GPU copies | [RE: RadeonRX.chip 2.11, x5000-emu `research/radeon-polaris`] |

So a 2 GiB card is not a 2 GiB framebuffer for graphics.library; the [bars in Framebuffers and VRAM](framebuffers_and_vram.md#aperture-size-and-vram-size-are-two-numbers) show the proportion. It is a CPU-visible window for bitmaps, and a large area in which textures and buffers of the 3D drivers live. The kernel sets a further limit: it treats the lower half of a 64-bit BAR as a 32-bit BAR, and the PCIe window of an X5000 is 512 MiB [RE: X5000 kernel 53.89, x5000-emu, `docs/os4-pcie.md` §4, §6.5]. A BAR resized to several gigabytes, common on PCs, could not be mapped there [Inferred: from these two numbers].

---

## What Moved to the GPU, and What Did Not

- Fills, copies, lines and mono templates went to a 2D engine with the first RTG cards and are still there.
- Composition went to the 3D engine with 4.1.
- The driver for the newest cards uses no 2D engine at all: RadeonRX draws fills and copies through the 3D pipeline with small shaders [RE: RadeonRX.chip 2.11, x5000-emu `research/radeon-polaris`].
- Text, pixel uploads and format conversion remained CPU work in the measured version. See [Acceleration](acceleration.md).

---

## Example: Three Eras in One Program

The program allocates the same picture size in three ways and prints what it got. It links with `-lauto` and was run on the test system.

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

## When to Use Which Generation of Calls

| Calls | Use for | Do not use for |
|---|---|---|
| graphics.library V54 | All new code | Programs that must run on 4.1 before the Final Edition |
| `CompositeTags()` (V53) | Scaling, blending, video | Bitmaps in unsupported formats; see [Compositing](compositing.md) |
| Picasso96API | Ports of existing 3.x sources | New code: deprecated since graphics 54.177 |
| cybergraphics.library | Existing binaries and sources | New code: the library is a compatibility layer, version 43.0 of 2002 on the test system |
| Planar calls, `BltTemplate()` | One-bit masks, icons, fonts | Pictures |

[AutoDoc Picasso96API.doc] [Live: library versions]

---

## Pitfalls

### Computing addresses from the BitMap structure

```c fragment
/* Fragment: wrong on every graphics card. Planes[0] may be stale,
   Planes[1] is not a plane, Depth does not say how large a pixel is. */
uint8 *p = bm->Planes[0] + y * bm->BytesPerRow + x / 8;
```

Lock the bitmap and use the address, the row length and the format that the lock returns. All three are valid only until `UnlockBitMap()`.

### Assuming that the format you see is the format you will always see

A 32-bit screen was `PIXF_A8R8G8B8` on the test card. The RadeonHD Readme states that 16-bit screens on Southern Islands cards are little-endian since version 2.4 (August 2014), because these chips no longer support big-endian 16-bit bitmaps and textures. A program that hard-codes `PIXF_R5G6B5` swaps colors on such a screen. Ask for the format, or let `WritePixelArray()` convert.

### Reporting total card memory as usable bitmap memory

`GBD_InternalMemorySize` counts memory that no bitmap lock can reach. Use `GBD_TotalMemory` and `GBD_FreeMemory` for bitmap decisions.

### What a 3.x programmer will get wrong

The names CyberGraphX and Picasso96 still open libraries, so it is easy to believe that they are the graphics system. They are front ends. A query such as "is this a CyberGraphX bitmap?" answers a question of 1996.

### What a Linux programmer will get wrong

This history has no equivalent of the kernel mode-setting and buffer-sharing work. Memory management is per driver: RadeonHD and RadeonRX have managers of their own, the older ATIRadeon driver relies on the RTG core.

---

## References

- [Web 1] Wikipedia, "Retargetable graphics": <https://en.wikipedia.org/wiki/Retargetable_graphics>
- [Web 2] Hyperion Entertainment, "Announcing AmigaOS 4.1", July 11, 2008: <https://hyperion-entertainment.com/index.php/news/36-amigaos-4x/60-announcing-amigaos-41>
- [Web 3] Hyperion Entertainment, "First AmigaOS 4.0 Pre-Release update available", October 10, 2004: <https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/84-first-amigaos-40-pre-release-update-available>
- [Web 4] Hyperion forum, posts by Hans de Ruiter, August 16, 2011: <https://forum-quelle.hyperion-entertainment.com/viewtopic.php?p=3028>
- [Web 5] Amiga Hardware Database, Retina: <https://amiga.resource.cx/exp/retina>
- [Web 6] Wikipedia, "CyberGraphX", for the authors and phase5: <https://en.wikipedia.org/wiki/CyberGraphX>
- [Web 7] Individual Computers, "P96 Driver Development": <https://wiki.icomp.de/wiki/P96_Driver_Development>
- [Web 8] Amiga Hardware Database, Picasso II: <https://amiga.resource.cx/exp/picasso2>
- [Web 9] Amiga Hardware Database, CyberVision 64: <https://amiga.resource.cx/exp/cybervision64>
- [Web 10] Amiga Hardware Database, Picasso IV: <https://amiga.resource.cx/exp/picasso4>
- [Web 11] Amiga Hardware Database, CyberVision PPC: <https://amiga.resource.cx/exp/cybervisionppc>
- [Web 12] Hyperion Entertainment, "AmigaOS 4.0 features", January 7, 2003: <https://ftp.fau.de/mirrors/aminet/docs/anno/amigaos40features.pdf>
- [Web 13] Hyperion Entertainment, "AmigaOS 4.1 Final Edition", October 27, 2014: <https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/157-amigaos-41-final-edition>
- [Web 14] amiga-news.de, RadeonHD driver 0.53, September 19, 2012: <https://amiga-news.de/en/news/AN-2012-09-00052-EN.html>
- [Web 15] Hans de Ruiter, "RadeonHD_RM.resource Test 2 (VRAM paging)": <https://hdrlab.org.nz/projects/amiga-os-4-projects/radeonhd-driver/radeonhd-development-log/radeonhd-rm-resource-test-2-vram-paging>
- [Web 16] Amiga wiki, "RadeonHD": <https://wiki.amiga.org/radeonhd>
- [Web 17] Brian Wright, "EGS FAQ", in Amiga Report 2.05: <https://bigbookofamigahardware.com/amigareport/www.amigareport.com/ar205/p1-8.html>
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
