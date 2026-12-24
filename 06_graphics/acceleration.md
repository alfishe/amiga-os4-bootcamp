[← Home](../README.md) · [Graphics](README.md)

# Acceleration — Which Engine Does Which Call

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE (graphics.library 54.x); the measured table is for ATIRadeon.chip 53.29

## Overview

"The driver is accelerated" says little about a program. On the test system `RectFill()`, `BltBitMap()` and `Draw()` ran on the graphics chip. `Text()`, `WritePixelArray()`, `BitMapScale()` and every blit with alpha through `BltBitMapTagList()` ran on the CPU, on the same bitmap in the same video memory [Live]. A program that blends with the wrong one of two equivalent functions gets the CPU, and the CPU has to read the destination across the bus.

Up to four workers can execute a graphics call: the 2D engine of the graphics processing unit (GPU), its 3D engine, the CPU, and on some machines a DMA (direct memory access) engine on the processor chip. AmigaOS does not tell you which one was used, because the software path always gives a result. This article shows how the decision is made, which calls ended where, and how to stay on the fast path.

---

## The Four Workers

| Worker | Reads and writes | Good at | Used by AmigaOS for |
|---|---|---|---|
| **2D engine** | VRAM only | Solid fill, copy with raster operation, lines, one-bit patterns | Classic graphics.library calls, final copy to the front buffer |
| **3D engine** | VRAM only | Textured rectangles, scaling, blending | `CompositeTags()`, window composition, Warp3D |
| **CPU** | System RAM fast, VRAM slowly | Everything | Fallback, text, uploads, conversion |
| **DMA engine of the SoC** | System RAM and PCI | Long linear copies | Some machines; on the X5000 not used by graphics.library 54.226 and 54.248, prepared in 54.256 |

[Live] [RE: graphics.library.kmod 54.226, strings]

On chips without a 2D engine the driver emulates the first row with shaders: RadeonRX.chip uses nine of them [RE: RadeonRX.chip 2.11, x5000-emu `research/radeon-polaris`]. For the application the result is the same.

---

## How the Decision Is Made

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

[RE: x5000-emu, `docs/amigaos-compositing.md` §5.1] [Live] [Web 1]

Two points in this picture explain most performance surprises:

1. **A missing function is not an error.** The driver model is built on optional functions with CPU defaults [Web 1]. ATIRadeon.chip does not install functions for area patterns and for planar-to-chunky blits, so these are CPU work on this card [RE: ATIRadeon.chip 53.29, x5000-emu, `docs/amigaos-compositing.md` §5.1].
2. **The CPU path must wait.** Before the CPU touches VRAM, all queued GPU work has to be finished. One software operation between hardware operations therefore costs more than its own time: it empties the pipeline [Inferred: from the `WaitBlitter` function in the driver table and the lock semantics].

---

## Measured: Call by Call

Method: before each call another operation put a known value into the raster operation register of the 2D engine and into the color offset register of the 3D engine. After the call the registers were read again. A change identifies the engine, no change means the CPU did the work. Each call was repeated four times with the same result. Bitmaps were 64 × 64, 32-bit ARGB, in VRAM.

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

[Live: graphics.library 54.226, ATIRadeon.chip 53.29, emulated card]

The table describes one driver. Without a 3D engine the last row changes, too: the example below composited no format in hardware on an emulated Pegasos II, an emulated Sam460ex with its SM502 and an emulated Classic with AGA [Live]. RadeonHD and RadeonRX install other functions, and later graphics.library versions may choose differently. The test does not show how the CPU did its work, and it does not measure time.

---

## CompositeTags() Is the Modern Blitter

For everything except plain copies, fills and lines, `CompositeTags()` (V53) is the call with the best chance of hardware support: it scales, filters, blends, tints and maps triangles in one step. What it needs:

- Source and destination are not `BMATags_UserPrivate`.
- The formats are in the driver's lists. As source, the Radeon 9000 driver took 8-bit CLUT, 8-bit alpha, 15- and 16-bit formats and all four 32-bit orders. As destination, it took the 15- and 16-bit formats and ARGB, ABGR and BGRA, but not RGBA, CLUT or alpha. All 24-bit and YUV formats were refused [Live].
- `COMPFLAG_IgnoreDestAlpha` when the destination has no useful alpha. The autodoc names the reason: the R200 driver then needs no temporary texture [AutoDoc graphics.doc/CompositeTagList].

`COMPSRC_SOLIDCOLOR` as a source was refused by the hardware path of this driver [Live]. For a blended fill, use a small bitmap of one color as the source and scale it.

Details of operators and alpha are in [Compositing](compositing.md).

---

## DMA and Vector Units

graphics.library contains code for particular processors, chosen at start-up.

| Machine or CPU | Special path | Evidence |
|---|---|---|
| X5000 (P5020, P5040) | "P50XX optimizations". No DMA in 54.226 and 54.248. **54.256 (FE Update 3) copies with the DMA controller** if exec is 54.46 or later and `fsldma.resource` is present | log line at start-up; `GCTRL_GetUseDMA` returned FALSE with all three, with 54.256 because the emulator has no such controller [Live]; code of 54.256 [RE] |
| X1000 (PA6T) | DMA copies through `pasemi_dma.resource`, AltiVec | strings [RE: graphics.library.kmod 54.226] |
| Sam440, Sam460 (PPC440ep, PPC460ex) | Own optimized paths. Hyperion names the on-chip DMA engines of machines since the Sam440 as one purpose of the new library [Web 3]; which calls use them was not examined | log strings [RE: graphics.library.kmod 54.226]; `GCTRL_GetUseDMA` returned TRUE on an emulated Sam460ex with 54.248 [Live] |
| G4 and other AltiVec CPUs | AltiVec copy and conversion | string "AltiVec/VMX enabled" [RE: graphics.library.kmod 54.226]; `GCTRL_GetUseAltiVec` returned TRUE on an emulated Pegasos II with a G4 and 54.248 [Live] |

The DMA path is switched off in one direction for cards behind certain bridges: a log string says that copies from VRAM to RAM are disabled for the PEX8112 bridge and for the Radeon 7000 [RE: graphics.library.kmod 54.226, strings].

The X5000 has DMA channels too. The SDK documents `fsldma.resource` for the P5020, P5040 and P1022 with a function `CopyMemDMA()` [AutoDoc fsldmares.doc]. graphics.library 54.226 contains no reference to it, and the resource was not present on the test system [RE: strings] [Live]. The X5000 kernel of FE Update 2 contains the resource, but graphics.library 54.248 still names only the PA6T engine [Live] [RE: strings]. graphics.library 54.256 of FE Update 3 has a resident "GFX FSL DMA" and the messages "gfx FSL DMA enabled" and "not available"; its message asks for kernel 54.41, but the code requires 54.46 [Live: resident list] [RE]. The announcement of the update speaks only of "DMA operation on supported hardware" in the new kernels [Web 2]. Copies from RAM to video memory use DMA from 4096 bytes on, copies back from 256 bytes on; smaller ones and every failure go to the CPU [RE]. The mechanism is in [Graphics and GUI History](../16_updates/graphics_gui_history.md#the-dma-path-of-graphicslibrary-54256). Whether it is faster on a board was not tested: the emulator has no such DMA engine.

GPU-initiated transfers are the other possibility: the card reads system memory by itself. The RadeonHD 2.22 driver contains the message that GART, the address table needed for this, is "not supported by memory manager yet" [RE: RadeonHD.chip 2.22, strings]. RadeonHD.chip 3.7 still contains that message, and a second one, "GART based copies not implemented" [RE: RadeonHD.chip 3.7, strings]. RadeonRX.chip 2.11 does have GART code, together with a message that it disables GART when the "platform doesn't have full memory coherence" [RE: RadeonRX.chip 2.11, strings]. Which machines that excludes was not tested. With the installed driver, an upload is a CPU loop over the aperture, unless the platform path above applies.

### Reading the current settings

The program prints the acceleration settings and tests which source formats the installed driver composites in hardware. It links with `-lauto` and was run on the test system.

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
        IGraphics->WaitBlit();
        IGraphics->FreeBitMap(src);
    }
    int rc = (dst != NULL) ? 0 : 20;
    if (dst != NULL) IGraphics->FreeBitMap(dst);
    IIntuition->UnlockPubScreen(NULL, scr);
    return rc;
}
```

Output on the test system: DMA off, AltiVec off; CLUT, ARGB, RGB565 and ALPHA8 in hardware; RGB24 and YUV420P refused with error 3 [Live].

`GraphicsControlTags()` can also change these settings. They are the user's global preferences: the autodoc asks applications to read them only.

---

## Staying on the Fast Path

| Task | Fast | Slow |
|---|---|---|
| Animation frame rendered by the CPU | Render in system RAM, one `WritePixelArray()` per frame | Render through a lock in VRAM with blending |
| Sprites and tiles | Bitmaps with a friend, `BltBitMap()` or `CompositeTags()` | `WritePixelArray()` for each tile |
| Transparent sprites | `CompositeTags()`, ARGB or alpha mask | `BLITA_UseSrcAlpha` |
| Scaling | `CompositeTags()` with `COMPFLAG_SrcFilter` | `BitMapScale()` |
| Double buffering in a window | Draw in an off-screen friend bitmap, one `BltBitMapRastPort()` | Read the window, modify, write back |
| Screenshot | One large `ReadPixelArray()` | `ReadPixelColor()` in a loop |
| Many texts | Draw once into an off-screen bitmap, blit it | `Text()` every frame |

[Inferred: from the measured table and the uncached aperture]

---

## Pitfalls

### Blending with BltBitMapTagList

```c fragment
/* Fragment: correct result, but done by the CPU in VRAM. */
IGraphics->BltBitMapTags(BLITA_Source, sprite, BLITA_Dest, target,
    BLITA_Width, w, BLITA_Height, h,
    BLITA_UseSrcAlpha, TRUE, TAG_DONE);
```

For every pixel the CPU reads source and destination through the uncached aperture. The replacement:

```c fragment
/* Fragment: the same colors, done by the 3D engine. The destination keeps its alpha. */
uint32 err = IGraphics->CompositeTags(COMPOSITE_Src_Over_Dest, sprite, target,
    COMPTAG_Flags, COMPFLAG_IgnoreDestAlpha | COMPFLAG_HardwareOnly,
    COMPTAG_OffsetX, x, COMPTAG_OffsetY, y, TAG_DONE);
```

`COMPFLAG_HardwareOnly` makes the slow path visible as an error code. Remove it in the released program, or handle the error.

### Mixing engines in a loop

A loop that alternates a hardware fill with `Text()` or a lock makes the CPU wait for the GPU in each round. Sort the work: first all fills and blits, then all CPU drawing.

### Freeing a bitmap that the GPU still reads

Drawing calls return before the chip has finished. `WaitBlit()` does not help: it waits only for the blitter of the custom chips. It tests a flag in the library base and returns at once when the flag is 0 [RE: graphics.library 54.226 and 54.248, `WaitBlit`]; on the test system it was 0 [Live]. The autodoc demands `WaitBlit()` before `FreeBitMap()` for standard Amiga bitmaps [AutoDoc graphics.doc/FreeBitMap]. The examples in this section call it for that case; for a bitmap on a card it does nothing.

`FreeBitMap()` itself does wait for the card, although the autodoc does not say so: for a bitmap on a board, graphics.library 54.248 takes the lock of the board and calls the driver's function "wait for the blitter" (`BoardInfo` +354) before it releases the memory [RE: graphics.library 54.248, `FreeBitMap` 0x01035644]. Other versions were not checked. To be independent of the version, lock and unlock the bitmap with `LockBitMapTags()` and `UnlockBitMap()` first: a lock [waits for the GPU](framebuffers_and_vram.md#locking) [Inferred].

### Trusting timings from an emulator

An emulated card executes a blit on the host's processor. The ratio between CPU and GPU work on real hardware cannot be derived from it. Measure on the target machine.

### What a 3.x programmer will get wrong

`OwnBlitter()`, `BlitMode` tricks and blitter interrupts do nothing useful for a PCI card. `GfxBase` has no chip revision that says how fast the card is. And "use the CPU, it is faster than the blitter" is wrong in general: it was true for chip RAM on a fast 68k CPU, while over PCI Express the CPU loses on every operation that reads VRAM.

### What a Linux programmer will get wrong

There is no command buffer that you fill and submit for 2D. Each call goes to the driver at once, and batching is your job. `CompositeTags()` with a vertex array is the only 2D call that takes many primitives.

---

## References

- [Web 1] Individual Computers, "P96 Driver Development" (68k version of the same driver model): <https://wiki.icomp.de/wiki/P96_Driver_Development>
- [Web 2] Hyperion Entertainment, "Update 3 for AmigaOS 4.1 Final Edition", October 18, 2025: <https://hyperion-entertainment.com/index.php/news/36-amigaos-4x/325-update-3-for-amigaos-41-final-edition-available>
- [Web 3] Hyperion Entertainment, "AmigaOS 4.1 Final Edition", October 27, 2014: <https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/157-amigaos-41-final-edition>
- SDK 54.25: `graphics/blitattr.h`, `graphics/composite.h`, `graphics/control.h`, `resources/fsldma.h`
- SDK autodocs: `graphics.doc` (`CompositeTagList`, `GraphicsControlTagList`, `BltBitMapTagList`), `fsldmares.doc`
- x5000-emu, `docs/amigaos-compositing.md` §5, `research/radeon-polaris`

## See Also

- [Compositing](compositing.md) — operators, alpha rules, known defects
- [Framebuffers and VRAM](framebuffers_and_vram.md) — why the place of a bitmap decides
- [Graphics Drivers](graphics_drivers.md) — the function table behind the decision
- [Graphics Stack](graphics_stack.md)
- [Warp3D Nova](../07_3d/warp3d_nova.md) — when 2D calls are not enough
