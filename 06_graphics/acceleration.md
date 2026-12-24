[← Home](../README.md) · [Graphics](README.md)

# Acceleration — Which Engine Does Which Call

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE (graphics.library 54.x); the measured table is for ATIRadeon.chip 53.29

## Overview

*Acceleration* means that a graphics call is carried out by the graphics card and not by the processor. The graphics processing unit (GPU) fills, copies and blends pixels in its own video memory (VRAM), while the CPU goes on with the program. AmigaOS 4 decides for each call which of the two does the work. This article shows how the decision is made, which calls reached the GPU in a test, and how to write a program so that it stays on the fast path.

Any program works without this knowledge, because the software path always gives a correct result. The knowledge pays off when a program draws a lot: games, players, viewers, anything animated. You should know what a bitmap is ([Bitmaps and RastPorts](bitmaps_and_rastports.md)) and that it can lie in VRAM or in system memory ([Framebuffers and VRAM](framebuffers_and_vram.md)).

Two calls show what is at stake. `BltBitMapTagList()` with `BLITA_UseSrcAlpha` and `CompositeTags()` with `COMPOSITE_Src_Over_Dest` both blend a sprite over a background, and give the same colors, on the same bitmaps in the same VRAM. On an X5000 with a Radeon 9000, the second one runs on the graphics chip. The first one runs on the CPU, which has to fetch every pixel of the destination back across the bus before it can blend.

Nothing tells you which of the two you got. A program that takes the software path does not look broken, only slow. The dividing line is not where intuition puts it, either: with the driver measured here, `RectFill()`, `BltBitMap()` and `Draw()` reach the hardware, while `Text()`, `WritePixelArray()` and `BitMapScale()` do not.[^measured]

---

## Basic Use: Three Habits

Most programs are fast enough if they keep to these three rules:

```c fragment
/* 1. A friend puts the bitmap into VRAM, in the format of the screen. */
bm = IGraphics->AllocBitMapTags(w, h, 32, BMATags_Friend, win->RPort->BitMap,
                                BMATags_Displayable, TRUE, TAG_DONE);

/* 2. Pixels computed by the CPU go up once, in one call. */
IGraphics->WritePixelArray((uint8 *)pixels, 0, 0, w * 4, PIXF_A8R8G8B8, &rp, 0, 0, w, h);

/* 3. Scaling and transparency are the job of CompositeTags(). */
IGraphics->CompositeTags(COMPOSITE_Src_Over_Dest, bm, target,
    COMPTAG_Flags, COMPFLAG_IgnoreDestAlpha, COMPTAG_OffsetX, x, COMPTAG_OffsetY, y, TAG_DONE);
```

---

## The Four Workers: 2D Engine, 3D Engine, CPU, DMA

A graphics call can end up with four different workers. The GPU has a 2D engine for fills and copies and a 3D engine for textured rectangles. The CPU can do everything. Some processor chips also carry a DMA engine (direct memory access) that copies long runs of memory without the CPU.

| Worker | Reads and writes | Good at | Used by AmigaOS for |
|---|---|---|---|
| **2D engine** | VRAM only | Solid fill, copy with raster operation, lines, one-bit patterns | Classic graphics.library calls, final copy to the front buffer |
| **3D engine** | VRAM only | Textured rectangles, scaling, blending | `CompositeTags()`, window composition, Warp3D |
| **CPU** | System RAM fast, VRAM slowly | Everything | Fallback, text, uploads, conversion |
| **DMA engine of the SoC** | System RAM and PCI | Long linear copies | Some machines; on the X5000 not used by graphics.library 54.226 and 54.248, used from 54.256 on if the hardware is there |

The second column decides most cases. Neither engine of the GPU gets at your bitmap in system RAM, and the CPU gets at VRAM only slowly.[^workers]

Drawn as a map, the table shows who reaches which memory:

```mermaid
flowchart TD
    subgraph HOST["Computer"]
        CPU["CPU"]
        DMA["DMA engine of the SoC,<br/>some machines"]
    end
    RAM["System RAM"]
    VRAM["VRAM"]
    subgraph CARD["Graphics card"]
        E2["2D engine:<br/>fill, copy, line"]
        E3["3D engine:<br/>scale, blend"]
    end
    CPU <-->|"fast"| RAM
    CPU <-->|"slowly, through<br/>the aperture"| VRAM
    DMA <--> RAM
    DMA <-->|"PCI"| VRAM
    VRAM <--> E2
    VRAM <--> E3
```

*No arrow leads from an engine of the card to system RAM. A bitmap that lies there is either moved to VRAM first, or the CPU does the call.*

On chips without a 2D engine the driver stands in for it. RadeonRX.chip does the work of the first row with nine small shaders, and a program sees no difference.[^rx]

---

## How the System Chooses between GPU and CPU

```mermaid
flowchart TD
    C["graphics.library call"] --> CLIP["clip to layer, split into rectangles"]
    CLIP --> V{"All bitmaps<br/>in VRAM?"}
    V -- no --> MIG{"Can the source<br/>migrate?"}
    MIG -- yes --> F
    MIG -- no --> SW
    V -- yes --> F{"Format and size<br/>supported by chip?"}
    F -- no --> SW
    F -- yes --> H{"BoardInfo has a function<br/>for this operation?"}
    H -- no --> SW["wait for the GPU,<br/>CPU routine on the aperture"]
    H -- yes --> HW["chip driver writes<br/>commands to the FIFO"]
```

The driver model is built on optional functions: whatever a chip driver leaves out, the CPU does. A missing function is therefore no error and leaves no trace. ATIRadeon.chip, for example, installs nothing for area patterns and for planar-to-chunky blits, so a patterned `RectFill()` is CPU work while a plain one is not.[^decision]

A fallback also costs more than its own time. Before the CPU may touch VRAM, everything that is queued for the GPU has to be finished. One software call between hardware calls empties the pipeline, and the GPU idles until the CPU is done. This is our conclusion from the driver interface, not a measurement.[^pipeline]

---

## Table of Calls: GPU or CPU

This is the result for one driver, ATIRadeon.chip 53.29, with 64 × 64 bitmaps in 32-bit ARGB in VRAM:

| Call | Worker | Note |
|---|---|---|
| `RectFill()`, `JAM1` | 2D | Fill |
| `RectFill()`, `COMPLEMENT` | 2D | Raster operation 0x55 |
| `RectFill()` with area pattern | **CPU** | |
| `RectFillColor()` | 2D | Alpha byte is stored, not blended |
| `SetRast()`, `EraseRect()` | 2D | Fill |
| `Draw()`, horizontal and diagonal | 2D | A horizontal line is sent as a fill |
| `ScrollRaster()` | 2D | A copy, then a fill of the exposed strip |
| `BltBitMap()`, VRAM to VRAM | 2D | Minterm 0xC0 and 0x60 |
| `BltBitMap()` from a RAM bitmap, same format | 2D | The source was moved to VRAM first |
| `BltBitMap()` from a 16-bit bitmap | **CPU** | Format conversion |
| `BltTemplate()`, one bit | 2D | Data sent through the command stream |
| `BltBitMapTags()`, 8-bit alpha template | **CPU** | |
| `BltBitMapTags()` with `BLITA_UseSrcAlpha` or `BLITA_Alpha` | **CPU** | Use `CompositeTags()` |
| `BltBitMapTags()` from an ARGB array in RAM | **CPU** | Upload |
| `Text()` | **CPU** | Default font |
| `WritePixelArray()`, `ReadPixelArray()`, `WritePixelColor()` | **CPU** | Upload and read back |
| `BitMapScale()` | **CPU** | Use `CompositeTags()` |
| `CompositeTags()`, supported formats | 3D | |

The pattern behind the table: this driver's 2D engine takes one color or one copy at a time. Anything that converts, blends or scales goes to the CPU, unless you ask for it through `CompositeTags()`.[^measured]

Other drivers draw the line elsewhere, and later versions of graphics.library may choose differently. Without a usable 3D engine even the last row changes: the example below composited no format in hardware on an emulated Pegasos II, an emulated Sam460ex with its SM502 and an emulated Classic with AGA.

### RadeonHD and RadeonRX: What Is Known

**The table above was not measured for the two drivers that an X5000 normally runs.** The method needs a card whose registers can be read while it works, and only the Radeon 9000 was available that way. What follows comes from the code and the Readme files of the drivers; nothing in it was timed, and nothing was seen on a real card:[^hdrx]

| Question | RadeonHD.chip | RadeonRX.chip 2.11 |
|---|---|---|
| Fill, inversion, copy inside VRAM | graphics chip: shaders, the 2D engine on X1300 to X1950 | graphics chip: shaders. The bitmap must start at a multiple of 256 bytes and have a row length that is a multiple of 8 pixels, otherwise the CPU does it |
| `CompositeTags()` | graphics chip, family by family since 0.32; "full 2D graphics acceleration" by its Readme | graphics chip since 1.6; operators up to `COMPOSITE_Plus`, see [Operators](compositing.md#operators) |
| YUV source for `CompositeTags()` | since 2.1 and 2.2, see [YUV Sources](compositing.md#yuv-sources-video-frames) | code present |
| Upload from system memory: `WritePixelArray()`, blit from a RAM bitmap | a CPU copy in every case, since the driver has no GART | the graphics chip fetches the data if the machine is coherent, a row is wider than 64 bytes and the copy larger than 4096 bytes; otherwise the CPU |
| Row length | not examined | multiple of 256 bytes |
| `Text()`, `BitMapScale()`, `BltBitMapTags()` with alpha, area patterns, 16-bit sources | not measured | not measured |
| Pixel format of a friend of the screen, largest bitmap that stays in VRAM | not measured | not measured |

For the rows marked "not measured" assume the CPU, as with the Radeon 9000: the advice under [Choosing the Fast Call](#choosing-the-fast-call) costs nothing if the driver turns out to be better. One large upload per frame is the right pattern on both drivers, and on RadeonRX it is the one case where the upload itself leaves the CPU; [Who Copies, and How Fast](radeon_driver_internals.md#who-copies-and-how-fast) has the details. Whether a blend or a scale reaches the chip you can ask at run time, with `COMPFLAG_HardwareOnly` as in the [example below](#example-what-the-installed-driver-accelerates).

---

## CompositeTags(): Formats the Hardware Accepts

For everything except plain copies, fills and lines, `CompositeTags()` (V53) has the best chance of hardware support. It scales, filters, blends, tints and maps triangles in one step. In return it is particular about what you hand it.

Neither bitmap may be `BMATags_UserPrivate`, and both formats must be in the driver's lists. As a source, the Radeon 9000 driver took 8-bit CLUT, 8-bit alpha, the 15- and 16-bit formats and all four 32-bit orders. As a destination, it took the 15- and 16-bit formats and ARGB, ABGR and BGRA, but not RGBA, CLUT or alpha. It refused all 24-bit and YUV formats.

Set `COMPFLAG_IgnoreDestAlpha` when the destination has no useful alpha: it saves the driver for R200 chips a temporary texture. For a blended fill, use a small bitmap of one color as the source and scale it, because this driver refused `COMPSRC_SOLIDCOLOR` in hardware.[^composite]

Operators and alpha rules are the subject of [Compositing](compositing.md).

---

## Choosing the Fast Call

| Task | Fast | Slow |
|---|---|---|
| Animation frame rendered by the CPU | Render in system RAM, one `WritePixelArray()` per frame | Render through a lock in VRAM with blending |
| Sprites and tiles | Bitmaps with a friend, `BltBitMap()` or `CompositeTags()` | `WritePixelArray()` for each tile |
| Transparent sprites | `CompositeTags()`, ARGB or alpha mask | `BLITA_UseSrcAlpha` |
| Scaling | `CompositeTags()` with `COMPFLAG_SrcFilter` | `BitMapScale()` |
| Double buffering in a window | Draw in an off-screen friend bitmap, one `BltBitMapRastPort()` | Read the window, modify, write back |
| Full-screen animation | Own screen without compositing, one transfer per frame: [Full Screen and Frame Loop](fullscreen_and_frame_loop.md) | A composited screen, or many drawing calls into the visible bitmap |
| Video frames | YUV bitmap as a source of `CompositeTags()` where the driver takes it: [YUV Sources](compositing.md#yuv-sources-video-frames) | Converting every frame to RGB on the CPU without need |
| Screenshot | One large `ReadPixelArray()` | `ReadPixelColor()` in a loop |
| Many texts | Draw once into an off-screen bitmap, blit it | `Text()` every frame |

These recommendations follow from the measured table and from the cost of reading VRAM; they were not timed one by one.[^fast]

---

## When the CPU Is the Better Choice

| Situation | Why |
|---|---|
| A few pixels, or one small update now and then | the difference is rarely visible, and simple code is worth more |
| A software renderer that reads its own picture | the picture belongs in system memory, where reads are cached; upload the result |
| Results that must be exact and equal on all machines | scaling filters and rounding belong to the driver and can differ |
| Many effects per pixel, or thousands of triangles | neither: use [Warp3D Nova](../07_3d/warp3d_nova.md) or [OpenGL ES 2](../07_3d/opengl_es2.md) |

---

## Example: What the Installed Driver Accelerates

The answers differ from card to card, so a program that depends on them should ask.

### Reading the Current Settings

This program prints the acceleration settings and tests which source formats the installed driver composites in hardware. Link it with `-lauto`.

```c
#include <proto/exec.h>
#include <proto/graphics.h>
#include <proto/intuition.h>
#include <graphics/composite.h>
#include <graphics/control.h>
#include <graphics/gfx.h>
#include <stdio.h>

static const struct { uint32 format; const char *name; } formats[] = {
    { PIXF_CLUT, "CLUT" },         { PIXF_A8R8G8B8, "ARGB" },
    { PIXF_R5G6B5, "RGB565" },     { PIXF_R8G8B8, "RGB24" },
    { PIXF_ALPHA8, "ALPHA8" },     { PIXF_YUV420P, "YUV420P" }
};

int main(void)
{
    BOOL dma = FALSE, altivec = FALSE, soft = FALSE;

    IGraphics->GraphicsControlTags(GCTRL_GetUseDMA, &dma,
        GCTRL_GetUseAltiVec, &altivec,
        GCTRL_GetForceSWComposite, &soft, TAG_DONE);
    printf("DMA %s, AltiVec %s, software compositing %s\n",
           dma ? "on" : "off", altivec ? "on" : "off",
           soft ? "forced" : "not forced");

    struct Screen *scr = IIntuition->LockPubScreen(NULL);
    if (scr == NULL) return 5;
    struct BitMap *dst = IGraphics->AllocBitMapTags(64, 64, 32,
        BMATags_Friend, scr->RastPort.BitMap,
        BMATags_Displayable, TRUE, TAG_DONE);

    for (uint32 i = 0; dst != NULL && i < sizeof formats / sizeof formats[0]; i++) {
        struct BitMap *src = IGraphics->AllocBitMapTags(64, 64, 32,
            BMATags_PixelFormat, formats[i].format,
            BMATags_Displayable, TRUE, TAG_DONE);
        if (src == NULL) {
            printf("%-8s no bitmap\n", formats[i].name);
            continue;
        }
        uint32 err = IGraphics->CompositeTags(COMPOSITE_Src, src, dst,
            COMPTAG_Flags, COMPFLAG_HardwareOnly | COMPFLAG_IgnoreDestAlpha,
            TAG_DONE);
        printf("%-8s %s (%lu)\n", formats[i].name,
               err == COMPERR_Success ? "hardware" : "not in hardware", err);
        IGraphics->WaitBlit();          /* what the autodoc asks for; see Pitfalls */
        IGraphics->FreeBitMap(src);
    }
    int rc = (dst != NULL) ? 0 : 20;
    if (dst != NULL) IGraphics->FreeBitMap(dst);
    IIntuition->UnlockPubScreen(NULL, scr);
    return rc;
}
```

On the emulated X5000 with a Radeon 9000 it reports DMA off and AltiVec off; CLUT, ARGB, RGB565 and ALPHA8 in hardware; RGB24 and YUV420P refused with error 3.[^example]

"DMA off" says nothing about a real X5000: the emulator has no DMA controller, so the answer is FALSE there under every version. On a board, graphics.library 54.256 switches DMA on by itself when its two conditions hold, see [DMA and Vector Units](#dma-and-vector-units); what it reports there was not read. A program need not care. One large upload per frame is right with and without DMA, since DMA is used only for copies of 4096 bytes and more.

`GraphicsControlTags()` can also change these settings. They are the user's global preferences, and the autodoc asks applications to read them only.

---

## Best Practices

1. Allocate all bitmaps of a drawing chain with a friend on the card.
2. Upload once per frame, in one large `WritePixelArray()`.
3. Blend and scale with `CompositeTags()`, never with `BLITA_UseSrcAlpha` or `BitMapScale()`.
4. Draw texts that do not change once, off-screen, and copy them.
5. Group the work: first all GPU calls, then CPU calls and locks.
6. Test with `COMPFLAG_HardwareOnly` during development to see which blends reach the GPU.
7. Measure on the real machine, not in an emulator.

---

## Pitfalls and Antipatterns

### Blending with BltBitMapTagList

```c fragment
/* Slow: correct result, but done by the CPU in VRAM. */
IGraphics->BltBitMapTags(BLITA_Source, sprite, BLITA_Dest, target,
    BLITA_Width, w, BLITA_Height, h,
    BLITA_UseSrcAlpha, TRUE, TAG_DONE);
```

For every pixel the CPU reads source and destination through the uncached aperture. The replacement:

```c fragment
/* Fast: the same colors, done by the 3D engine. The destination keeps its alpha. */
uint32 err = IGraphics->CompositeTags(COMPOSITE_Src_Over_Dest, sprite, target,
    COMPTAG_Flags, COMPFLAG_IgnoreDestAlpha | COMPFLAG_HardwareOnly,
    COMPTAG_OffsetX, x, COMPTAG_OffsetY, y, TAG_DONE);
```

`COMPFLAG_HardwareOnly` makes the slow path visible as an error code. Remove it in the released program, or handle the error.

### Mixing Engines in a Loop

```c fragment
/* Slow: each Text() waits for the fill before it. */
for (i = 0; i < n; i++) {
    IGraphics->RectFillColor(rp, x, y[i], x + w - 1, y[i] + h - 1, 0xFF203040);
    IGraphics->Move(rp, x + 4, y[i] + baseline);
    IGraphics->Text(rp, line[i], length[i]);
}
```

```c fragment
/* Better: one wait for all fills together. */
for (i = 0; i < n; i++)
    IGraphics->RectFillColor(rp, x, y[i], x + w - 1, y[i] + h - 1, 0xFF203040);
for (i = 0; i < n; i++) {
    IGraphics->Move(rp, x + 4, y[i] + baseline);
    IGraphics->Text(rp, line[i], length[i]);
}
```

A loop that alternates a hardware fill with `Text()` or a lock makes the CPU wait for the GPU in each round. Sort the work: first all fills and blits, then all CPU drawing.

### Freeing a Bitmap That the GPU Still Reads

Drawing calls return before the chip has finished, so it seems natural to call `WaitBlit()` before freeing. For a bitmap on a card that does nothing. `WaitBlit()` waits only for the blitter of the custom chips; it tests a flag in the library base and returns at once when the flag is 0, as it was on the emulated X5000. The autodoc demands the call before `FreeBitMap()` for standard Amiga bitmaps, and the examples in this section make it for that case.[^waitblit]

What saves you is `FreeBitMap()`, which does wait for the card although the autodoc does not say so. In graphics.library 54.248 it takes the lock of the board and calls the driver's function "wait for the blitter" before it releases the memory.[^freebitmap] Other versions were not checked. To be independent of the version, lock and unlock the bitmap with `LockBitMapTags()` and `UnlockBitMap()` first: a lock [waits for the GPU](framebuffers_and_vram.md#locking).

```c fragment
/* Independent of the version of graphics.library. */
APTR lock = IGraphics->LockBitMapTags(bm, TAG_DONE);
if (lock != NULL) IGraphics->UnlockBitMap(lock);
IGraphics->FreeBitMap(bm);
```

### Trusting Timings from an Emulator

An emulated card executes a blit on the host's processor. The ratio between CPU and GPU work on real hardware cannot be derived from it. Measure on the target machine.

---

## DMA and Vector Units

At start-up graphics.library looks at the processor and picks code made for it. What you gain depends on the machine:

| Machine or CPU | Special path |
|---|---|
| X5000 (P5020, P5040) | "P50XX optimizations". No DMA in 54.226 and 54.248. **54.256 (FE Update 3) copies with the DMA controller** if exec is 54.46 or later and `fsldma.resource` is present |
| X1000 (PA6T) | DMA copies through `pasemi_dma.resource`, AltiVec |
| Sam440, Sam460 (PPC440ep, PPC460ex) | Own optimized paths; DMA was on when asked on an emulated Sam460ex. Hyperion names the on-chip DMA engines of machines since the Sam440 as one purpose of the new library; which calls use them was not examined |
| G4 and other AltiVec CPUs | AltiVec copy and conversion |

On some cards the DMA path works in one direction only: copies from VRAM to RAM are disabled behind the PEX8112 bridge and for the Radeon 7000.[^dma]

On the X5000, DMA came late. The processor has DMA channels, and the SDK documents `fsldma.resource` for the P5020, P5040 and P1022 with a function `CopyMemDMA()`. But graphics.library 54.226 does not know the resource. The X5000 kernel of FE Update 2 contains it, and graphics.library 54.248 still asks only for the PA6T engine. The two came together in FE Update 3. Since then, copies from RAM to video memory use DMA from 4096 bytes on and copies back from 256 bytes on; smaller ones and every failure go to the CPU. The log message asks for kernel 54.41, while the code requires 54.46.[^fsldma] Whether this is faster on a board is not known here, because the emulator has no such DMA engine. [Graphics and GUI History](../16_updates/graphics_gui_history.md#how-graphicslibrary-54256-copies-with-dma) describes the mechanism.

For a copy between system RAM and video memory on an X5000, graphics.library 54.256 therefore decides like this:

```mermaid
flowchart TD
    C["Copy between system RAM<br/>and video memory"] --> K{"exec 54.46 or later and<br/>fsldma.resource present?"}
    K -- no --> CPU["CPU loop over the aperture"]
    K -- yes --> D{"Direction?"}
    D -- "RAM to video memory" --> U{"4096 bytes<br/>or more?"}
    D -- "video memory to RAM" --> B{"256 bytes<br/>or more?"}
    U -- no --> CPU
    B -- no --> CPU
    U -- yes --> DMA["DMA controller copies"]
    B -- yes --> DMA
    DMA -- "failure" --> CPU
```

The other way to relieve the CPU would be to let the card fetch the data. For that the GPU needs an address table for system memory, the GART. RadeonHD.chip has carried the message that GART is "not supported by memory manager yet" from 2.22 to 3.7, and 3.7 adds "GART based copies not implemented". RadeonRX.chip 2.11 does have GART code, but disables it when the "platform doesn't have full memory coherence"; which machines that excludes was not tested.[^gart] So unless one of the platform paths above applies, an upload is a CPU loop over the window through which the card shows its memory, the aperture.

---

## Compared with AmigaOS 3.x

On a classic Amiga the blitter was the accelerator. It worked on chip RAM, the CPU could reach the same memory, and a fast CPU often won. With a graphics card the roles are fixed by the bus.

`OwnBlitter()`, `BlitMode` tricks and blitter interrupts do nothing useful for a PCI card. `GfxBase` has no chip revision that says how fast the card is. And "use the CPU, it is faster than the blitter" was true for chip RAM on a fast 68k CPU. Over PCI Express we expect the CPU to lose on operations that read much VRAM, because every read waits for the card.

---

## Compared with Other Systems

| AmigaOS 4 | Linux | Windows | macOS |
|---|---|---|---|
| 2D engine through the chip driver | EXA, later Glamor on the 3D engine | GDI acceleration, later Direct2D on the 3D engine | Core Animation on the graphics hardware |
| Software fallback in the RTG core | Pixman | GDI in software | Core Graphics, on the CPU |
| `CompositeTags()` | XRender extension | `AlphaBlend()`, Direct2D bitmaps | layer composition |
| Calls go to the driver one by one | command buffers, handed to the DRM driver | command buffers of WDDM | Metal command buffers |

On Linux and Windows the direction was the same: 2D drawing moved from the 2D engine to the 3D engine.[^others] AmigaOS has no command buffer that you fill and submit for 2D. Each call goes to the driver at once, and batching is your job. `CompositeTags()` with a vertex array is the one 2D call that takes many textured triangles at once.

---

## FAQ

**How can I see whether a call was accelerated?** Only `CompositeTags()` tells you, with `COMPFLAG_HardwareOnly`. For the others there is no query; the [table of calls](#table-of-calls-gpu-or-cpu) was made by reading registers of the card.

**And on a Radeon HD or RX card?** The same: only `CompositeTags()` can be asked. For `WritePixelArray()`, `BltBitMapTags()` with alpha and `BitMapScale()` nothing was measured there; [what is known](#radeonhd-and-radeonrx-what-is-known) comes from the drivers' code and documents.

**Is `Text()` slow?** It ran on the CPU in this test. For a few lines that does not matter. A text that is drawn every frame belongs into an off-screen bitmap.

**Is a bitmap in system memory always slow?** No. For drawing by the CPU it is the faster place. It is slow only as a partner of the GPU, which cannot reach it.

---

## References

- Individual Computers, "P96 Driver Development" (68k version of the same driver model): <https://wiki.icomp.de/wiki/P96_Driver_Development>
- Hyperion Entertainment, "Update 3 for AmigaOS 4.1 Final Edition", October 18, 2025: <https://hyperion-entertainment.com/index.php/news/36-amigaos-4x/325-update-3-for-amigaos-41-final-edition-available>
- Hyperion Entertainment, "AmigaOS 4.1 Final Edition", October 27, 2014: <https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/157-amigaos-41-final-edition>
- SDK 54.25: `graphics/blitattr.h`, `graphics/composite.h`, `graphics/control.h`, `resources/fsldma.h`
- SDK autodocs: `graphics.doc` (`CompositeTagList`, `GraphicsControlTagList`, `BltBitMapTagList`), `fsldmares.doc`
- x5000-emu, `docs/amigaos-compositing.md` §5, `research/radeon-polaris`
- RadeonHD 3.7 and RadeonRX 2.2, Readme files (Enhancer Software 2.0 beta 33)

## See Also

- [Compositing](compositing.md) — operators, alpha rules, scaling, video frames, known defects
- [Full Screen and Frame Loop](fullscreen_and_frame_loop.md) — the frame loop of a game or player
- [RadeonHD and RadeonRX](radeon_hd_and_rx_drivers.md) — the drivers of current cards
- [Framebuffers and VRAM](framebuffers_and_vram.md) — why the place of a bitmap decides
- [Graphics Drivers](graphics_drivers.md) — the function table behind the decision
- [Graphics Stack](graphics_stack.md)
- [Warp3D Nova](../07_3d/warp3d_nova.md) — when 2D calls are not enough

[^measured]: Measured on the emulated X5000 with graphics.library 54.226, ATIRadeon.chip 53.29 and an emulated Radeon 9000. Before each call another operation put a known value into the raster operation register of the 2D engine and into the color offset register of the 3D engine; afterwards the registers were read again. A change identifies the engine, no change means the CPU did the work. Each call was repeated four times with the same result. The test shows neither how the CPU did its work nor how long it took. The failures without a 3D engine come from the example program on the other emulated systems.
[^workers]: Use of the engines measured as described under the table of calls; the DMA row from the strings and code of `graphics.library.kmod` 54.226, 54.248 and 54.256.
[^rx]: Disassembly of RadeonRX.chip 2.11; x5000-emu, `research/radeon-polaris`.
[^decision]: Driver model with CPU defaults: "P96 Driver Development", see References. The path of a call and the functions that ATIRadeon.chip 53.29 leaves out: x5000-emu, `docs/amigaos-compositing.md` §5.1, from disassembly and register traces.
[^pipeline]: Concluded from the `WaitBlitter` function in the driver table and from the meaning of a bitmap lock.
[^hdrx]: RadeonHD: Readme of 3.7 (the quotation and the versions that brought compositing and composited video), and [RadeonHD and RadeonRX](radeon_hd_and_rx_drivers.md#differences-from-atiradeonchip) for the engines. RadeonRX: Readme of 2.2 for the versions, reconstruction of 2.11 (x5000-emu, `research/radeon-polaris`) for the alignment rule and the operators. Uploads: [Radeon Driver Internals](radeon_driver_internals.md#who-copies-and-how-fast). The advice below the table is our conclusion.
[^composite]: Formats, refusals and `COMPSRC_SOLIDCOLOR` tried with ATIRadeon.chip 53.29 on an emulated Radeon 9000. The remark on the R200 is in `graphics.doc/CompositeTagList`.
[^dma]: X5000: log line at start-up; `GCTRL_GetUseDMA` returned FALSE with 54.226, 54.248 and 54.256, with the last one because the emulator has no such controller; condition read in the code of 54.256. X1000, Sam, AltiVec and the PEX8112 exception: strings in `graphics.library.kmod` 54.226. `GCTRL_GetUseDMA` returned TRUE on an emulated Sam460ex and `GCTRL_GetUseAltiVec` TRUE on an emulated Pegasos II with a G4, both with 54.248. Hyperion's statement: announcement of the Final Edition, see References.
[^fsldma]: `fsldmares.doc`; strings of graphics.library 54.226 and 54.248; resource lists of the emulated X5000 (absent with FE Update 1, present in the kernel of FE Update 2). 54.256 has a resident "GFX FSL DMA" and the messages "gfx FSL DMA enabled" and "not available"; limits and kernel version read in its code. The announcement of Update 3 speaks only of "DMA operation on supported hardware" in the new kernels.
[^gart]: Strings in RadeonHD.chip 2.22 and 3.7 and RadeonRX.chip 2.11.
[^example]: Run with graphics.library 54.226 and ATIRadeon.chip 53.29.
[^fast]: Our conclusion from the table under "Table of Calls: GPU or CPU" and from the uncached aperture.
[^waitblit]: Disassembly of `WaitBlit` in graphics.library 54.226 and 54.248; the flag was read on the running system. The demand is in `graphics.doc/FreeBitMap`.
[^freebitmap]: Disassembly of graphics.library 54.248, `FreeBitMap` at 0x01035644; the driver function is at `BoardInfo` +354. That a lock is a safe substitute is our conclusion from its documented waiting.
[^others]: Linux: manual page [exa(4)](https://www.x.org/releases/current/doc/man/man4/exa.4.xhtml), [Glamor](https://www.freedesktop.org/wiki/Software/Glamor/), [Pixman](http://www.pixman.org/), the [Render protocol](https://www.x.org/releases/current/doc/renderproto/renderproto.txt) and, for command buffers, [DRM memory management](https://docs.kernel.org/gpu/drm-mm.html). Windows: Microsoft, ["Comparing Direct2D and GDI Hardware Acceleration"](https://learn.microsoft.com/en-us/windows/win32/direct2d/comparing-direct2d-and-gdi), [GDI as fallback of a driver](https://learn.microsoft.com/en-us/windows-hardware/drivers/display/hooking-versus-punting), [`AlphaBlend()`](https://learn.microsoft.com/en-us/windows/win32/api/wingdi/nf-wingdi-alphablend), [command and DMA buffers](https://learn.microsoft.com/en-us/windows-hardware/drivers/display/introduction-to-command-and-dma-buffers). macOS: Apple, [Core Animation](https://developer.apple.com/library/archive/documentation/Cocoa/Conceptual/CoreAnimation_guide/CoreAnimationBasics/CoreAnimationBasics.html), [drawing on the CPU, compositing on the GPU](https://developer.apple.com/library/archive/documentation/Cocoa/Conceptual/CoreAnimation_guide/ImprovingAnimationPerformance/ImprovingAnimationPerformance.html), [`MTLCommandBuffer`](https://developer.apple.com/documentation/metal/mtlcommandbuffer).
