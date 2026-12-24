[← Home](../README.md) · [Graphics](README.md)

# Compositing — Window Surfaces and CompositeTags()

> **Type**: concept
> **Applies to**: AmigaOS 4.1 (V53) and later; measured on graphics.library 54.226

## Overview

Blend a half-transparent red over an empty bitmap with `CompositeTags()`, then blend the result over a window. The red comes out too dark. Nothing failed: the function takes colors with *straight* alpha as input and writes *premultiplied* colors as output. The second pass multiplied by alpha again [Live]. This asymmetry is the most important thing to know about the function, and the autodoc mentions only half of it.

Compositing in AmigaOS 4.1 has two sides that share one engine:

- **The system compositor.** Each window draws into a surface of its own. A system task, `compose.task` of intuition.library, blends the surfaces into the picture on the screen; [From Window to Screen](window_to_screen.md) follows it in detail. Windows can be transparent, have shadows and arbitrary shapes, and need no refresh when uncovered.
- **`CompositeTags()`**, the same operation for applications: blend, scale, tint and map triangles from one bitmap to another, in hardware when the card can.

Both use the 3D engine of the graphics chip, and both have a software path. On an emulated Pegasos II and an emulated Sam460ex, whose drivers offer no hardware composition, a screen with `SA_Compositing` still gave its windows surfaces, and the CPU did the blending. On an emulated Classic with AGA a window had no surface [Live: graphics.library 54.248, 54.148 on the Classic]. AmigaOS 4.1 introduced both sides in 2008 for Radeon R100 and R200 cards [Web 1]; support for Radeon HD followed in 2012, one chip family after the other: HD 2000 to 4000 with RadeonHD.chip 0.32 (January), HD 5000 and 6000 with 0.49 (July), Southern Islands with 0.54 (September) (RadeonHD 3.7, Readme; dates of its change log).

---

## Part 1: The System Compositor

### Surfaces

`struct Layer` got two fields: the surface and the opaqueness.

```c sdk=graphics/clip.h
    struct BitMap *BitMap;              /* layer's own off-screen bitmap */
    UBYTE   Opaqueness;                 /* layer opaqueness */
```

On the composited Workbench of the test system, every layer had a 32-bit ARGB bitmap of its own: windows, the title bar and the backdrop. The bitmaps are in video memory (VRAM) unless the card ran full; then surfaces can be found in system RAM. Each layer had a single `ClipRect`, whatever covered it. Opaqueness values were 255, 230 for windows with 90 percent opacity, and 0 [Live].

`window->RPort->BitMap` still names the screen bitmap. The drawing functions find the surface through the layer. This keeps old programs working that only pass the `RastPort` on, and breaks those that take the bitmap out of it.

The picture shows how these surfaces, the mask and opaqueness of a window, and the two bitmaps of the next section belong together. A program draws into the bitmap at the left; the monitor shows the one at the right.

<img src="assets/compositing_surface_stack.svg" width="980" alt="Backdrop, window A and window B as separate surfaces above each other; window B is multiplied by its 8-bit mask and an opaqueness of 230; the layers are blended into the back buffer, and only the damaged rectangle is copied into the screen bitmap">

*Drawn from the layer bitmaps and opaqueness values measured with graphics.library 54.226 [Live, emulated X5000] and from the command stream of ATIRadeon.chip 53.29 [RE: x5000-emu, `docs/amigaos-compositing.md` §3]. Window positions are examples, not to scale.*

### One update of the screen

```mermaid
sequenceDiagram
    participant A as Application
    participant S as Window surface
    participant T as compose.task
    participant B as Back buffer
    participant F as Front buffer
    A->>S: draw, 2D engine
    Note over S,T: area marked as damaged
    T->>B: backdrop or title bar, opaque
    loop each layer over the area, back to front
        T->>B: surface × mask × opaqueness, blended OVER
    end
    T->>F: copy the area, 2D engine
```

[RE: x5000-emu, `docs/amigaos-compositing.md` §3, from the command stream of ATIRadeon.chip 53.29] [Live: `compose.task`, delay between surface and front buffer]

The CPU moves no pixels in this process. It prepares state and rectangles: one draw command for each layer in each damaged rectangle. The mask is a separate 8-bit bitmap per window; it holds rounded corners and shadows, so the application's own drawing does not need to care about them.

### What a window costs

Surface sizes are rounded up to multiples of 32 in both directions.

| Borderless window | VRAM used |
|---|---|
| 100 × 100 | 65,568 bytes |
| 400 × 300 | 532,512 bytes |
| 800 × 600 | 1,945,632 bytes |
| 1200 × 700 | 3,424,288 bytes |

[Live: difference of `GBD_FreeMemory`]

This is rounded width × rounded height × 4, plus 32 bytes. A window with a frame needs more: 300 × 200 took 384,704 bytes, of which the surface explains 286,720. An 8-bit mask of the same size would add 71,680 [Inferred]; the rest is not explained. All of it came back when the window closed [Live].

A hidden window costs the same as a visible one. An application with many large windows occupies VRAM that others then do not get; see [Framebuffers and VRAM](framebuffers_and_vram.md#migration-and-eviction).

### Controls

| Level | Tag | Effect |
|---|---|---|
| Screen | `SA_Compositing` | TRUE, FALSE, or ~0 for the user's preference |
| Screen | `SA_WindowDropShadows` | Allow shadows |
| Window | `WA_Opaqueness` | 0 to 255 for the whole window |
| Window | `WA_FadeTime` | Duration of an opaqueness change, in microseconds |
| Window | `WA_OverrideOpaqueness` | The user's global setting does not apply |
| Window | `WA_AlphaClips`, `WA_AlphaHook` | Alpha map of the window, fixed or computed |
| Window | `WA_NoHitThreshold` | Pixels up to this opaqueness let mouse clicks pass. Default 16; −1 makes the whole window tangible |
| Window | `WA_DropShadows` | FALSE: never; TRUE: always allowed; −1, the default: only with a visible border |

[SDK intuition/intuition.h, intuition/screens.h; all V53]

---

## Part 2: CompositeTags()

`uint32 IGraphics->CompositeTags(operator, source, dest, ...)` computes `dest = source OP dest` for all pixels of a clip rectangle (V53).

### The order of operations

1. Cut the source rectangle (`COMPTAG_SrcX`, `SrcY`, `SrcWidth`, `SrcHeight`).
2. Scale it (`COMPTAG_ScaleX`, `ScaleY`, 16.16 fixed point), with a filter if `COMPFLAG_SrcFilter` is set.
3. Place it at `COMPTAG_OffsetX`, `OffsetY`, relative to the destination **bitmap**, not to the destination rectangle.
4. Combine with the alpha: from the pixel, or a mask bitmap, multiplied by or replaced with a constant. Set `COMPTAG_SrcAlphaX` and `SrcAlphaY` yourself when you use a mask and a source rectangle: the autodoc gives 0 as their default, the header the values of `COMPTAG_SrcX` and `SrcY` [AutoDoc graphics.doc/CompositeTagList] [SDK graphics/composite.h]. Which one is right was not tested here.
5. Apply the operator, and keep only pixels inside the destination rectangle (`COMPTAG_DestX` and so on).

[AutoDoc graphics.doc/CompositeTagList]

Note the names: `DestX` is a clip boundary, `OffsetX` is the position. The picture uses these example values: the source rectangle starts at 40, 20 and has 80 × 60 pixels; a scale of 2.0 makes it 160 × 120; `OffsetX` 90 and `OffsetY` 50 place it; the destination rectangle starts at 140, 80 and has 160 × 80 pixels. Setting only `DestX` and `DestY` does not move the picture: it stays at the origin and loses its left and upper part.

<img src="assets/compositetags_offset_and_clip.svg" width="980" alt="A rectangle is cut from the source, doubled in size, placed in the destination bitmap by OffsetX and OffsetY, and cut by the destination rectangle; below, setting only DestX and DestY leaves the picture at the origin and cuts it, while OffsetX and OffsetY move it">

*Drawn from the autodoc entry of `CompositeTagList()` [AutoDoc graphics.doc]; the coordinates are examples, to scale.*

### Operators

The autodoc refers to the header for the operators; the formulas are those of Porter and Duff. Inputs for the measurement: source 0x80FF0000, destination 0x400000FF.

| Operator | Meaning | Result (ARGB) |
|---|---|---|
| `COMPOSITE_Clear` | 0 | 00000000 |
| `COMPOSITE_Src` | S | 80800000 |
| `COMPOSITE_Dest` | D | 40000040 |
| `COMPOSITE_Src_Over_Dest` | S + D(1−Sa) | A0800020 |
| `COMPOSITE_Dest_Over_Src` | D + S(1−Da) | A0600040 |
| `COMPOSITE_Src_In_Dest` | S·Da | 20200000 |
| `COMPOSITE_Dest_In_Src` | D·Sa | 20000020 |
| `COMPOSITE_Src_Out_Dest` | S(1−Da) | 60600000 |
| `COMPOSITE_Dest_Out_Src` | D(1−Sa) | 20000020 |
| `COMPOSITE_Src_Atop_Dest` | S·Da + D(1−Sa) | 40200020 |
| `COMPOSITE_Dest_Atop_Src` | D·Sa + S(1−Da) | 80600020 |
| `COMPOSITE_Src_Xor_Dest` | S(1−Da) + D(1−Sa) | 80600020 |
| `COMPOSITE_Plus` | S + D | C0800040 |

S and D are premultiplied colors, Sa and Da alpha values [Live: hardware path, ATIRadeon.chip 53.29 on an emulated R200].

With two opaque pictures, the formulas reduce to a question of shape: which of the three areas survives, only source, overlap, or only destination?

<img src="assets/porter_duff_operators.svg" width="980" alt="Thirteen small pictures, one for each operator, with an opaque source square S and an opaque destination square D that overlap: for example, Src_Over_Dest keeps everything with S on top, Src_In_Dest keeps only the overlap from S, Src_Out_Dest only the part of S outside D, Src_Xor_Dest everything but the overlap; Maximum and Minimum are marked as to be avoided">

*The shapes are computed from the formulas in the table, with Sa and Da 0 or 1; they are not screenshots. The source bitmap is taken as transparent around S. What an operator does to destination pixels that the source rectangle does not cover was not tested here.*

`COMPOSITE_Maximum` and `COMPOSITE_Minimum` are not in the table: both gave the same result here, which cannot be right for two different operations. The software path of graphics.library 54.248 failed in its own way: both operators left the destination unchanged [Live, emulated Pegasos II, QEMU]. The cause in the hardware path, driver or emulator, was not found. In RadeonRX.chip 2.11 the blend table has 13 entries for 15 operators, so the last two read beyond it [RE: RadeonRX.chip 2.11, x5000-emu `research/radeon-polaris/re`]. **Avoid both operators.**

### The alpha rules

1. **Input is straight.** The function multiplies color with alpha itself. Do not pass premultiplied pictures, unless you also override the alpha.
2. **Output is premultiplied** when the destination has alpha. `COMPOSITE_Src` of 0x80FF0000 stored 0x80800000. The software path does the same: `COMPOSITE_Src_Over_Dest` onto transparent black stored 0x807F0000 [Live].
3. **With `COMPFLAG_IgnoreDestAlpha`** the destination counts as opaque, and its alpha byte stays unchanged. The result is an ordinary picture. This is the normal case for a window or a screen.

Use rule 3 whenever possible. If you need layers with alpha as an intermediate result, there is no flag that marks a source as premultiplied. Two solutions: compose directly onto the final opaque target, or do the multi-layer work with a 3D API.

### Return values

| Code | Name | Typical cause |
|---|---|---|
| 0 | `COMPERR_Success` | Done, or clipped away completely |
| 1 | `COMPERR_Incompatible` | Format not supported |
| 2 | `COMPERR_Value` | Illegal argument |
| 3 | `COMPERR_SoftwareFallback` | `COMPFLAG_HardwareOnly` was set and the hardware cannot do it |
| 4 | `COMPERR_OutOfMemory` | No temporary memory |
| 5 | `COMPERR_Generic` | Unknown error |
| 6 | `COMPERR_UnknownOperator` | Operator above 14 |
| 7 | `COMPERR_MissingInput` | A mandatory tag is missing |

[SDK graphics/composite.h] [Live: 0, 3, 6]

The autodoc does not list codes 6 and 7 and names `COMPERR_Value` for an unknown operator; the test system returned 6 [Live]. Test for `!= COMPERR_Success` first.

### Triangles

With `COMPTAG_VertexArray` the source becomes a texture on a list of triangles, with `s`, `t`, `w` coordinates for perspective. The tags for the source rectangle, the scale and the offset are ignored in this mode: the vertices hold positions in the destination bitmap [AutoDoc graphics.doc/CompositeTagList]. This is the only 2D way to rotate a bitmap. It worked in hardware on the test driver [Live]. The autodoc states that, as of 4.1 Update 3, there is no software fallback for it, and that indices are not checked: a wrong index can lock the system [AutoDoc graphics.doc/CompositeTagList].

### YUV sources

Drivers can accept video formats as a source and convert to RGB, with `COMPTAG_SrcYUVStandard` for the color standard, or `COMPTAG_SrcYUVMatrix` for a matrix of your own [AutoDoc graphics.doc/CompositeTagList]. RadeonHD.chip has this since version 2.1 (Readme); the Radeon 9000 driver refused all YUV formats [Live]. The SDK contains the example `CompositeYUV`.

---

## Example: Three Blends and Their Results

The program links with `-lauto` and was run on the test system.

```c
#include <proto/exec.h>
#include <proto/graphics.h>
#include <proto/intuition.h>
#include <graphics/composite.h>
#include <graphics/gfx.h>
#include <graphics/rastport.h>
#include <stdio.h>

static struct BitMap *surface(struct BitMap *friend_bm, uint32 format)
{
    return IGraphics->AllocBitMapTags(64, 64, format == PIXF_ALPHA8 ? 8 : 32,
        BMATags_Friend, friend_bm, BMATags_PixelFormat, format,
        BMATags_Displayable, TRUE, BMATags_Clear, TRUE, TAG_DONE);
}

static void fill(struct BitMap *bm, uint32 argb)
{
    struct RastPort rp;
    IGraphics->InitRastPort(&rp);
    rp.BitMap = bm;
    IGraphics->RectFillColor(&rp, 0, 0, 63, 63, argb);
}

static uint32 pixel(struct BitMap *bm)
{
    struct RastPort rp;
    IGraphics->InitRastPort(&rp);
    rp.BitMap = bm;
    return IGraphics->ReadPixelColor(&rp, 32, 32);
}

int main(void)
{
    struct Screen *scr = IIntuition->LockPubScreen(NULL);
    if (scr == NULL) return 5;

    struct BitMap *front = scr->RastPort.BitMap;
    struct BitMap *src = surface(front, PIXF_A8R8G8B8);
    struct BitMap *dst = surface(front, PIXF_A8R8G8B8);
    int rc = 20;

    if (src != NULL && dst != NULL) {
        /* 1. Straight alpha in, destination treated as opaque. */
        fill(src, 0x80FF0000);          /* red, half transparent */
        fill(dst, 0xFF0000FF);          /* blue, opaque */
        uint32 err = IGraphics->CompositeTags(COMPOSITE_Src_Over_Dest, src, dst,
            COMPTAG_Flags, COMPFLAG_HardwareOnly | COMPFLAG_IgnoreDestAlpha,
            TAG_DONE);
        printf("opaque target:      error %lu, 0x%08lx\n", err, pixel(dst));

        /* 2. The same into a transparent target: the result is premultiplied. */
        fill(dst, 0x00000000);
        err = IGraphics->CompositeTags(COMPOSITE_Src_Over_Dest, src, dst,
            COMPTAG_Flags, COMPFLAG_HardwareOnly, TAG_DONE);
        printf("transparent target: error %lu, 0x%08lx\n", err, pixel(dst));

        /* 3. Constant alpha on an opaque picture. */
        fill(src, 0xFFFFFFFF);
        fill(dst, 0xFF000000);
        err = IGraphics->CompositeTags(COMPOSITE_Src_Over_Dest, src, dst,
            COMPTAG_Flags, COMPFLAG_HardwareOnly | COMPFLAG_IgnoreDestAlpha,
            COMPTAG_SrcAlpha, COMP_FLOAT_TO_FIX(0.25f), TAG_DONE);
        printf("constant alpha:     error %lu, 0x%08lx\n", err, pixel(dst));
        rc = 0;
    }
    IGraphics->WaitBlit();
    if (dst != NULL) IGraphics->FreeBitMap(dst);
    if (src != NULL) IGraphics->FreeBitMap(src);
    IIntuition->UnlockPubScreen(NULL, scr);
    return rc;
}
```

Output on the test system [Live, emulated card]:

```text
opaque target:      error 0, 0xff80007f
transparent target: error 0, 0x80800000
constant alpha:     error 0, 0xff404040
```

Line 2 shows the premultiplied result: the red component is 0x80, not 0xFF. Because of `COMPFLAG_HardwareOnly` the program reports error 3 for each line on a machine without hardware composition [Live: emulated Pegasos II, Sam460ex and Classic].

---

## When to Use What

| Goal | Choice |
|---|---|
| Unscaled opaque copy | `BltBitMap()`, 2D engine |
| Copy with transparency or scaling | `CompositeTags()` |
| Rotated or distorted picture | `CompositeTags()` with triangles, only with hardware support |
| Transparent or shaped window | `WA_Opaqueness`, `WA_AlphaClips`, `WA_AlphaHook`; the compositor does the rest |
| Many layers with alpha, own effects | [Warp3D Nova](../07_3d/warp3d_nova.md) or [OpenGL ES 2](../07_3d/opengl_es2.md) |
| Full-screen game with own buffers | Own screen, `SA_Compositing` FALSE: saves a surface and a pass |

[Inferred: from the mechanisms above]

---

## Pitfalls

### Chaining results with alpha

```c fragment
/* Fragment: wrong. temp becomes premultiplied, the second call multiplies again. */
IGraphics->CompositeTags(COMPOSITE_Src_Over_Dest, sprite, temp, TAG_DONE);
IGraphics->CompositeTags(COMPOSITE_Src_Over_Dest, temp, window_bm, TAG_DONE);
```

Edges and shadows get dark. Compose both steps onto the opaque target with `COMPFLAG_IgnoreDestAlpha`.

### Negative offsets on the R100 and R200 driver

The autodoc allows negative `COMPTAG_OffsetX` and `COMPTAG_OffsetY`. ATIRadeon.chip 53.29 compares them as unsigned numbers while clipping. The rectangle then seems to be empty, and the driver returns success **without drawing** [RE: ATIRadeon.chip 53.29, `.text` 0xC680 and following; x5000-emu, `docs/amigaos-compositing.md` §6.2]. A centered picture that is larger than the target disappears. The test system runs a copy of the driver with the comparison corrected; there a negative offset draws as documented [Live]. Workaround without a negative offset: enlarge `COMPTAG_SrcX` and `COMPTAG_SrcY` by the hidden part instead.

### Assuming that a software path always exists

Triangle mode has none. And in the tests here, forced software composition (`COMPFLAG_ForceSoftware`) with a set of mixed source formats crashed inside graphics.library 54.226, with a jump to address 0 [Live]. Which format triggers it was not isolated. For exotic formats, convert to ARGB first.

### User-private bitmaps

A `BMATags_UserPrivate` bitmap never enters VRAM, so with `COMPFLAG_HardwareOnly` it gave error 3 as source and as destination [Live]. Without the flag, the CPU does the blend.

### Reading the front buffer

The screen bitmap shows the last composition. See [Graphics Stack](graphics_stack.md#reading-the-screen-to-see-your-own-drawing).

### What a 3.x programmer will get wrong

- Avoiding `WFLG_SMART_REFRESH` to save memory. With compositing, simple refresh layers had a full surface too [Live].
- Waiting for `IDCMP_REFRESHWINDOW` as a sign that the window became visible. Uncovering causes no refresh event when the surface is intact [Inferred: from the complete surface; the event itself was not traced].

### What a Linux programmer will get wrong

The compositor is not replaceable, there is no protocol to hand it buffers, and no frame callback. Synchronize with `WaitTOF()` and accept that composition happens later. The blend functions of OpenGL or Cairo expect premultiplied input; this function does not.

---

## References

- [Web 1] Hyperion Entertainment, "Announcing AmigaOS 4.1", July 11, 2008: <https://hyperion-entertainment.com/index.php/news/36-amigaos-4x/60-announcing-amigaos-41>
- SDK 54.25: `graphics/composite.h`, `graphics/clip.h`, `intuition/intuition.h`, `intuition/screens.h`; example `CompositeYUV`
- SDK autodocs: `graphics.doc` (`CompositeTagList`, `AllocBitMapTagList`)
- RadeonHD 2.22, Readme (from Enhancer Software 1.3 to 1.5; the X5000 disc has 0.65); RadeonHD 3.7, Readme
- x5000-emu, `docs/amigaos-compositing.md`, `research/radeon-polaris/re`

## See Also

- [Acceleration](acceleration.md) — which formats and calls the hardware takes
- [Framebuffers and VRAM](framebuffers_and_vram.md) — surfaces compete for this memory
- [Graphics Stack](graphics_stack.md)
- [Graphics Drivers](graphics_drivers.md) — the compose function in the driver
- [3D Overview](../07_3d/3d_overview.md)
