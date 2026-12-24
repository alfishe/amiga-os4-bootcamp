[← Home](../README.md) · [Graphics](README.md)

# Compositing — Window Surfaces and CompositeTags()

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 (V53) and later; measured on graphics.library 54.226

## Overview

*Compositing* means that a picture is put together from several others, with transparency where wanted. AmigaOS 4.1 uses the word for two things, and this article covers both:

- The **system compositor** builds the desktop. Each window draws into a bitmap of its own, its *surface*, and `compose.task`, a task of intuition.library, blends the surfaces into the picture on the screen. That is why windows can be transparent, have shadows and arbitrary shapes, and need no refresh when uncovered.
- **`CompositeTags()`** is the function of graphics.library that does the blending, and programs may use it too. It blends, scales, tints and maps triangles from one bitmap to another, on the graphics processing unit (GPU) if the driver supports it.

Before, on AmigaOS 3.x, a window was a part of the screen bitmap. Moving it meant repairing the damage behind it, transparency was not possible, and scaling was the job of the simple `BitMapScale()`. AmigaOS 4.1 introduced compositing in 2008 for Radeon R100 and R200 cards. The Radeon HD families followed one after the other during 2012.[^history]

If you only open windows, you get the first part without doing anything. For the second part you should know bitmaps, RastPorts and colors of the form 0xAARRGGBB ([Bitmaps and RastPorts](bitmaps_and_rastports.md)). The first two digits are *alpha*, the opacity of a pixel: 0xFF hides what is behind it, 0x00 is invisible.

One property of `CompositeTags()` is good to know from the start. Blend a half-transparent red over an empty bitmap, then blend the result over a window, and the red comes out too dark. Nothing failed. The function takes colors with *straight* alpha as input and writes *premultiplied* colors, already multiplied by alpha, as output, so the second pass multiplied again. The autodoc mentions only half of this asymmetry; [The Alpha Rules](#the-alpha-rules) explain how to live with it.[^measured]

---

## Basic Use

A transparent picture over an opaque one, at position 40, 30:

```c fragment
/* sprite has straight alpha, target is opaque; both were allocated with a friend. */
uint32 err = IGraphics->CompositeTags(COMPOSITE_Src_Over_Dest, sprite, target,
    COMPTAG_Flags,   COMPFLAG_IgnoreDestAlpha,      /* target stays opaque */
    COMPTAG_OffsetX, 40,
    COMPTAG_OffsetY, 30,
    TAG_DONE);
if (err != COMPERR_Success)
    printf("CompositeTags failed: %lu\n", err);
```

A window that lets the desktop shine through needs one tag, and the compositor does the rest:

```c fragment
struct Window *win = IIntuition->OpenWindowTags(NULL,
    WA_Title, "Half transparent", WA_Width, 300, WA_Height, 200,
    WA_Opaqueness, 128,                             /* 0 to 255 */
    TAG_DONE);
```

---

## Part 1: The System Compositor

Whether a screen is composited is a property of the screen, set by the user's preference or by the program that opens it.

A card without hardware composition does not switch the compositor off. On an emulated Pegasos II and an emulated Sam460ex, a screen with `SA_Compositing` still gave its windows surfaces, and the CPU did the blending. Only on an emulated Classic with AGA did a window have no surface.[^software]

### Surfaces

Two fields of `struct Layer` carry the whole idea, the surface and its opaqueness:

```c sdk=graphics/clip.h
    struct BitMap *BitMap;              /* layer's own off-screen bitmap */
    UBYTE   Opaqueness;                 /* layer opaqueness */
```

On a composited Workbench every layer has a 32-bit ARGB bitmap of its own: windows, the title bar and the backdrop. The bitmaps are in video memory (VRAM) unless the card ran full; then surfaces can be found in system RAM. Each layer has a single `ClipRect`, whatever covers it. Three values of opaqueness turned up: 255, 0, and 230 for windows with 90 percent opacity.

`window->RPort->BitMap` still names the screen bitmap. The drawing functions find the surface through the layer. This keeps old programs working that only pass the `RastPort` on, and breaks those that take the bitmap out of it.

<img src="assets/compositing_surface_stack.svg" width="980" alt="Backdrop, window A and window B as separate surfaces above each other; window B is multiplied by its 8-bit mask and an opaqueness of 230; the layers are blended into the back buffer, and only the damaged rectangle is copied into the screen bitmap">

*A program draws into a bitmap at the left; the monitor shows the one at the right. Between them, note the mask and opaqueness of window B, and that only the damaged rectangle reaches the screen bitmap. Window positions are examples, not to scale.*[^stack]

### How the Screen Is Updated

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

The CPU moves no pixels in this process. It prepares state and rectangles: one draw command for each layer in each damaged rectangle. The mask is a separate 8-bit bitmap per window. It holds rounded corners and shadows, so the application's own drawing does not need to care about them.[^update] [Window to Screen](window_to_screen.md) follows one such update in detail.

### What a Window Costs

A hidden window costs the same as a visible one. Surface sizes are rounded up to multiples of 32 in both directions, which gives these amounts:[^cost]

| Borderless window | VRAM used |
|---|---|
| 100 × 100 | 65,568 bytes |
| 400 × 300 | 532,512 bytes |
| 800 × 600 | 1,945,632 bytes |
| 1200 × 700 | 3,424,288 bytes |

This is rounded width × rounded height × 4, plus 32 bytes. A window with a frame needs more: 300 × 200 took 384,704 bytes, of which the surface explains 286,720. An 8-bit mask of the same size would add 71,680; the rest is not explained. All of it comes back when the window closes.

An application with many large windows occupies VRAM that others then do not get; see [Framebuffers and VRAM](framebuffers_and_vram.md#migration-and-eviction).

### Controls

What a program may decide is a matter of a few tags, all V53:[^controls]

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

---

## Part 2: CompositeTags()

`uint32 IGraphics->CompositeTags(operator, source, dest, ...)` computes `dest = source OP dest` for all pixels of a clip rectangle (V53).

### The Order of Operations

1. Cut the source rectangle (`COMPTAG_SrcX`, `SrcY`, `SrcWidth`, `SrcHeight`).
2. Scale it (`COMPTAG_ScaleX`, `ScaleY`, 16.16 fixed point), with a filter if `COMPFLAG_SrcFilter` is set.
3. Place it at `COMPTAG_OffsetX`, `OffsetY`, relative to the destination **bitmap**, not to the destination rectangle.
4. Combine with the alpha: from the pixel, or a mask bitmap, multiplied by or replaced with a constant.
5. Apply the operator, and keep only pixels inside the destination rectangle (`COMPTAG_DestX` and so on).

The names in steps 3 and 5 invite a mistake: `DestX` is a clip boundary, `OffsetX` is the position. Setting only `DestX` and `DestY` does not move the picture. It stays at the origin and loses its left and upper part.

<img src="assets/compositetags_offset_and_clip.svg" width="980" alt="A rectangle is cut from the source, doubled in size, placed in the destination bitmap by OffsetX and OffsetY, and cut by the destination rectangle; below, setting only DestX and DestY leaves the picture at the origin and cuts it, while OffsetX and OffsetY move it">

*Follow the rectangle: it starts at 40, 20 in the source and has 80 × 60 pixels; a scale of 2.0 makes it 160 × 120; `OffsetX` 90 and `OffsetY` 50 place it; the destination rectangle at 140, 80 with 160 × 80 pixels cuts it. The coordinates are examples, to scale.*[^order]

If you use a mask together with a source rectangle, set `COMPTAG_SrcAlphaX` and `SrcAlphaY` yourself. The autodoc gives 0 as their default, the header the values of `COMPTAG_SrcX` and `SrcY`, and we did not test which one is right.

### Scaling to Fit a Rectangle

The scale factor is **destination size divided by source size**, as a 16.16 fixed-point number: 0x00010000 is 1.0, 0x00020000 doubles, 0x00008000 halves. `COMP_FLOAT_TO_FIX()` converts from a `float`. To fit a picture into a rectangle with its aspect ratio kept, take the smaller of the two factors for both directions and center what remains:

```c fragment
/* src is sw x sh pixels; the target rectangle is tw x th at tx, ty in dst. */
float fx = (float)tw / sw, fy = (float)th / sh;
float f  = fx < fy ? fx : fy;                   /* the smaller one: nothing is cut */
int32 w  = (int32)(sw * f), h = (int32)(sh * f);

uint32 err = IGraphics->CompositeTags(COMPOSITE_Src, src, dst,
    COMPTAG_SrcWidth,   sw,                     /* not the padded width of the bitmap */
    COMPTAG_SrcHeight,  sh,
    COMPTAG_ScaleX,     COMP_FLOAT_TO_FIX(f),
    COMPTAG_ScaleY,     COMP_FLOAT_TO_FIX(f),
    COMPTAG_OffsetX,    tx + (tw - w) / 2,      /* position in dst */
    COMPTAG_OffsetY,    ty + (th - h) / 2,
    COMPTAG_DestX,      tx,                     /* never write outside the rectangle */
    COMPTAG_DestY,      ty,
    COMPTAG_DestWidth,  tw,
    COMPTAG_DestHeight, th,
    COMPTAG_Flags,      COMPFLAG_SrcFilter | COMPFLAG_IgnoreDestAlpha,
    TAG_DONE);
```

`COMPOSITE_Src` replaces the destination and suits an opaque picture such as a video frame; use `COMPOSITE_Src_Over_Dest` if the source has transparent parts. `COMPFLAG_SrcFilter` asks for bilinear filtering, which the software path may ignore. The bars beside the picture are not touched: fill them once yourself. The arguments are those of the autodoc and of the SDK example `CompositeYUV`; the fragment was not run.[^scale]

### Drawing into a Window

`CompositeTags()` takes bitmaps, not RastPorts, and it does not clip against windows. A window has no bitmap that a program may simply write to: `window->RPort->BitMap` names the screen bitmap, and on a composited screen the picture of the window is in a surface of its own. There are two correct ways to get a composite into a window.

**Through the clip rectangles of the layer.** `ILayers->DoHookClipRects(hook, window->RPort, &rectangle)` locks the layer and calls your hook once for each part of the rectangle that can be drawn into. The hook receives the RastPort and a `struct BackFillMessage`. Draw into `rp->BitMap`, restricted to `msg->Bounds`; these are coordinates in that bitmap. `msg->OffsetX` and `OffsetY` say where the corner of `Bounds` lies inside the layer, so the bitmap position of a point at `x`, `y` of the window is `Bounds.MinX - OffsetX + x`:

```c fragment
/* In the hook: place src at x, y of the window, clipped to this rectangle. */
IGraphics->CompositeTags(COMPOSITE_Src, src, rp->BitMap,
    COMPTAG_OffsetX,    msg->Bounds.MinX - msg->OffsetX + x,
    COMPTAG_OffsetY,    msg->Bounds.MinY - msg->OffsetY + y,
    COMPTAG_DestX,      msg->Bounds.MinX,
    COMPTAG_DestY,      msg->Bounds.MinY,
    COMPTAG_DestWidth,  msg->Bounds.MaxX - msg->Bounds.MinX + 1,
    COMPTAG_DestHeight, msg->Bounds.MaxY - msg->Bounds.MinY + 1,
    COMPTAG_Flags,      COMPFLAG_IgnoreDestAlpha,
    TAG_DONE);
```

The same code serves both kinds of screen, because the layer names the bitmap: the screen bitmap and one rectangle for each visible part on a screen without compositing, the surface on a composited one. This is how the SDK example `CompositeYUV` scales a video frame into a window, and the complete program in [Full Screen and Frame Loop](fullscreen_and_frame_loop.md#complete-example-a-skeleton-for-window-and-full-screen) does the same with scaling and aspect ratio. Use only bitmap calls inside the hook, not calls that take a layered RastPort. We did not run a hook of this kind; which bitmap a composited layer passes to it is the contract of the function and the practice of the SDK example, not something read back here.[^window]

**Through an off-screen bitmap.** Composite into a bitmap of your own that has the window as its friend, then copy it with one `BltBitMapRastPort()`, which clips like every RastPort call. This costs video memory of the size of the window and one more copy inside VRAM, and uses only steps that were measured for this base. It is also the way to combine several composites into one picture before the window gets it, which a composited window needs to avoid [half-finished pictures](window_to_screen.md#half-finished-pictures).

Never pass `window->RPort->BitMap` or the screen bitmap with the window's coordinates added: on a composited screen the next round of the compositor overwrites what you drew, and on any screen you write over windows that lie on top of yours.

### Operators

The operators are those of Porter and Duff; the autodoc merely points to the header. For this table a source of 0x80FF0000 was combined with a destination of 0x400000FF. S and D are premultiplied colors, Sa and Da alpha values:[^operators]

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

With two opaque pictures, the formulas reduce to a question of shape: which of the three areas survives, only source, overlap, or only destination?

<img src="assets/porter_duff_operators.svg" width="980" alt="Thirteen small pictures, one for each operator, with an opaque source square S and an opaque destination square D that overlap: for example, Src_Over_Dest keeps everything with S on top, Src_In_Dest keeps only the overlap from S, Src_Out_Dest only the part of S outside D, Src_Xor_Dest everything but the overlap; Maximum and Minimum are marked as to be avoided">

*Computed from the formulas with Sa and Da 0 or 1, not screenshots. The source bitmap is taken as transparent around S. What an operator does to destination pixels that the source rectangle does not cover was not tested.*

Two operators are missing from the table on purpose. **Avoid `COMPOSITE_Maximum` and `COMPOSITE_Minimum`.** On the Radeon 9000 both gave the same result, which cannot be right for two different operations. The software path of graphics.library 54.248 failed in its own way and left the destination unchanged. And in RadeonRX.chip 2.11 the blend table has 13 entries for 15 operators, so the last two read beyond it.[^maxmin]

### The Alpha Rules

1. **Input is straight.** The function multiplies color with alpha itself. Do not pass premultiplied pictures, unless you also override the alpha.
2. **Output is premultiplied** when the destination has alpha. `COMPOSITE_Src` of 0x80FF0000 stored 0x80800000. The software path does the same: `COMPOSITE_Src_Over_Dest` onto transparent black stored 0x807F0000.
3. **With `COMPFLAG_IgnoreDestAlpha`** the destination counts as opaque, and its alpha byte stays unchanged. The result is an ordinary picture. This is the normal case for a window or a screen.

The rules as a path of one pixel, the half-transparent red 0x80FF0000 from the Overview:

```mermaid
flowchart TD
    S["Source 0x80FF0000,<br/>straight alpha"] --> C1["CompositeTags()<br/>multiplies color by alpha"]
    C1 -- "COMPFLAG_IgnoreDestAlpha,<br/>opaque destination" --> O["Ordinary picture,<br/>destination alpha unchanged"]
    C1 -- "destination with alpha" --> P["Stored 0x80800000,<br/>premultiplied"]
    P -- "used as a source" --> C2["CompositeTags()<br/>multiplies by alpha again"]
    C2 --> D["Too dark"]
```

*The left path is rule 3 and ends well. The right path is rules 2 and 1 in a row: the output of the first call is not a legal input of the second.*

Use rule 3 whenever possible. If you need layers with alpha as an intermediate result, you are stuck: no flag marks a source as premultiplied. Either compose directly onto the final opaque target, or do the multi-layer work with a 3D API.

### Return Values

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

Test for `!= COMPERR_Success` first, because the documents do not agree on the rest. The autodoc does not list codes 6 and 7 and names `COMPERR_Value` for an unknown operator, but 54.226 returned 6.[^errors]

### Triangles

With `COMPTAG_VertexArray` the source becomes a texture on a list of triangles, with `s`, `t`, `w` coordinates for perspective. This is the only 2D way to rotate a bitmap. The vertices hold positions in the destination bitmap, so the tags for the source rectangle, the scale and the offset are ignored.

It worked in hardware with the Radeon 9000 driver. Without hardware there is nothing to fall back on: the autodoc states that, as of 4.1 Update 3, this mode has no software path. It also warns that indices are not checked, and a wrong one can lock the system.[^order]

### YUV Sources: Video Frames

Video decoders deliver pictures in YUV: brightness (Y) for each pixel, and two color values (U, V) that several pixels share. `CompositeTags()` can take such a bitmap as its **source** and let the graphics chip convert to RGB while it scales. That saves the processor the conversion of every pixel of every frame, which is the reason why this is the path for a video player.[^yuv]

**Formats.** `graphics/gfx.h` defines seven YUV formats, numbers 14 to 20. The SDK example offers four of them: `PIXF_YUV420P` and `PIXF_YUV410P`, with three separate planes, and the packed formats `PIXF_YUV422CGX` (bytes Y0 U0 Y1 V0) and `PIXF_YUV422PC` (V0 Y0 U0 Y1). Which of them a driver accepts is not documented: ask with `COMPFLAG_HardwareOnly`, as below.

**Allocation.** Without a friend, because a friend [wins over the format](framebuffers_and_vram.md#where-a-new-bitmap-goes) and would give you ARGB:

```c fragment
struct BitMap *frame = IGraphics->AllocBitMapTags(width, height, 32,
    BMATags_PixelFormat, PIXF_YUV420P,
    BMATags_Displayable, TRUE,          /* may go to video memory */
    TAG_DONE);
```

By the placement rules such a bitmap starts in system memory and is moved to video memory when it is first used as a source that the chip supports.

**Filling the planes.** A YUV bitmap cannot be drawn into with RastPort calls. Lock it and write the bytes. For the planar formats the lock returns one address and one row length per plane:

```c sdk=graphics/gfx.h
struct PlanarYUVInfo
{
	APTR YMemory;
	APTR UMemory;
	APTR VMemory;
	uint32 YBytesPerRow;
	uint32 UBytesPerRow;
	uint32 VBytesPerRow;
};
```

```c fragment
struct PlanarYUVInfo yuv;
APTR lock = IGraphics->LockBitMapTags(frame, LBM_PlanarYUVInfo, &yuv, TAG_DONE);
if (lock != NULL) {
    for (uint32 y = 0; y < height; y++)         /* Y: one byte per pixel */
        memcpy((uint8 *)yuv.YMemory + y * yuv.YBytesPerRow, y_plane + y * width, width);
    for (uint32 y = 0; y < height / 2; y++) {   /* 4:2:0: U and V at half size */
        memcpy((uint8 *)yuv.UMemory + y * yuv.UBytesPerRow, u_plane + y * (width / 2), width / 2);
        memcpy((uint8 *)yuv.VMemory + y * yuv.VBytesPerRow, v_plane + y * (width / 2), width / 2);
    }
    IGraphics->UnlockBitMap(lock);
}
```

Each plane has its own row length; never compute it. The fragment follows the SDK example and was not run. `BMATags_Clear` fills the planar formats with black: Y with 0, U and V with 128.

**Frames from a software decoder.** Writing through a lock means writing video memory with the processor, row by row. The SDK example `CompositeYUVBlitStream` shows the other way: decode into a second YUV bitmap allocated with `BMATags_UserPrivate`, which stays in system memory, and transfer each frame with one `BltBitMap()` to the bitmap in video memory. Its author notes that this lets the system use DMA where the machine has it, and that it needs graphics.library V54.

**The call.** The same as for any other source; the conversion needs one more tag at most:

| Tag | Values |
|---|---|
| `COMPTAG_SrcYUVStandard` | `COMPYUV_BT601` (0) for standard definition, `COMPYUV_BT709` (1) for high definition |
| `COMPTAG_SrcYUVMatrix` | pointer to 12 `float32`: a 3 × 4 matrix by rows, the fourth column is the offset; Y, U and V are in the range 0 to 1 |

Give the source size with `COMPTAG_SrcWidth` and `COMPTAG_SrcHeight`: the bitmap can be wider than requested, and the padding would show as a stripe at the right edge. Scale and place it as in [Scaling to Fit a Rectangle](#scaling-to-fit-a-rectangle), into a window as in [Drawing into a Window](#drawing-into-a-window).

**Which drivers do it.** As far as their documents and code say:

| Driver | YUV as a source |
|---|---|
| ATIRadeon.chip 53.29 (Radeon 7000 to 9250) | refused all YUV formats in the test |
| RadeonHD.chip | "composited video" since 2.1 for the HD 5000 and 6000 series, since 2.2 also for the HD 2000 to 4000, HD 69xx and HD 7000 series. Not stated for 0.65, the version on the X5000 disc |
| RadeonRX.chip | compositing since 1.6; the code of 2.11 handles the planar formats. Not seen running here |
| SM502 of the Sam460ex, software path | not tested |

**The fallback.** Probe once at start with a small bitmap of the format you want and `COMPFLAG_HardwareOnly`. If the result is not `COMPERR_Success`, convert each frame to ARGB on the processor and upload it with one `WritePixelArray()` ([Choosing the Fast Call](acceleration.md#choosing-the-fast-call)); the scaling can still be done by `CompositeTags()` from the ARGB bitmap where the card composites at all. The SDK example falls back to an overlay window instead.

### Showing Video: Which Way

Five things in an AmigaOS 4 system claim to show video. Only the first two are part of AmigaOS:[^video]

| Way | What it is | Needs | Developer files |
|---|---|---|---|
| `CompositeTags()` with a YUV source | conversion and scaling by the 3D engine, into any window | a driver that composites YUV, see above | SDK: header, autodoc, example `CompositeYUV` |
| Overlay window: `PIP_OpenTags()` (V54.212), formerly `p96PIP_OpenTags()` | a window whose content the display hardware mixes in from a separate bitmap | a card and driver with an overlay; which ones is not documented, and none was tried here | the autodoc of graphics names the calls without their tags; the tags are described in `Picasso96API.doc` |
| va.library | decoding of compressed video by the card, a port of the Linux library libva | Enhancer Software; a driver exists for Radeon RX cards only | installed by the package into the SDK: autodocs and `Examples/VALib`; not examined here |
| Warp2D.library | a 2D drawing library on top of Warp3D Nova, with batches, scaling and rotation | Enhancer Software, Warp3D Nova and a card with a Nova driver | installed by the package: autodocs and `Examples/Warp2D`; not examined here |
| Warp3D Nova or OpenGL ES 2 | the frame as a texture, conversion in a shader of your own | a card with a Nova driver | [Warp3D Nova](../07_3d/warp3d_nova.md), [OpenGL ES 2](../07_3d/opengl_es2.md) |

For a player that should run on every machine, the order is: `CompositeTags()` with YUV where the probe succeeds, ARGB upload otherwise. va.library is the only way to let the card *decode*, and it limits the program to RX cards with Enhancer Software; which codecs it handles is not stated in its Readme. The decoder of an RX card also needs its firmware file in `SYS:Firmware` ([Blocks and Microcode](radeon_driver_internals.md#2-blocks-and-microcode)). The third and fourth library are not in SDK 54.25, so no example of this base uses them.

---

## Example: Three Blends and Their Results

The program links with `-lauto`.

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
    IGraphics->WaitBlit();              /* for planar bitmaps only; see below */
    if (dst != NULL) IGraphics->FreeBitMap(dst);
    if (src != NULL) IGraphics->FreeBitMap(src);
    IIntuition->UnlockPubScreen(NULL, scr);
    return rc;
}
```

With hardware composition it prints:[^example]

```text
opaque target:      error 0, 0xff80007f
transparent target: error 0, 0x80800000
constant alpha:     error 0, 0xff404040
```

Line 2 shows the premultiplied result: the red component is 0x80, not 0xFF. Because of `COMPFLAG_HardwareOnly` the program reports error 3 for each line on a machine without hardware composition.

The `WaitBlit()` before `FreeBitMap()` is what the autodoc asks for and does nothing for a bitmap on a card. What protects a card bitmap that the chip may still read, and a form that does not depend on the version of graphics.library, is in [Freeing a Bitmap That the GPU Still Reads](acceleration.md#freeing-a-bitmap-that-the-gpu-still-reads).

---

## When to Use What, and What Not

| Goal | Choice |
|---|---|
| Unscaled opaque copy | `BltBitMap()`, 2D engine |
| Copy with transparency or scaling | `CompositeTags()` |
| Rotated or distorted picture | `CompositeTags()` with triangles, only with hardware support |
| Transparent or shaped window | `WA_Opaqueness`, `WA_AlphaClips`, `WA_AlphaHook`; the compositor does the rest |
| Many layers with alpha, own effects | [Warp3D Nova](../07_3d/warp3d_nova.md) or [OpenGL ES 2](../07_3d/opengl_es2.md) |
| Full-screen game or player | Own screen with `SA_LikeWorkbench` and `SA_Compositing` FALSE, picture scaled with `CompositeTags()`: saves a surface and a pass. See [Full Screen and Frame Loop](fullscreen_and_frame_loop.md) |
| Video frames | `CompositeTags()` with a YUV source, see [Showing Video](#showing-video-which-way) |

Reasons **not** to use `CompositeTags()`:

- The copy is plain and opaque. `BltBitMap()` is simpler and has no alpha rules.
- The result is a layer with alpha that will be blended again. No flag marks a source as premultiplied, see [The Alpha Rules](#the-alpha-rules).
- The program must rotate pictures on machines without hardware composition. The triangle mode has no software path.
- Source or destination is a `BMATags_UserPrivate` bitmap. The CPU does the work then.

---

## Best Practices

1. Keep the final target opaque and pass `COMPFLAG_IgnoreDestAlpha`.
2. Store pictures with straight alpha, not premultiplied.
3. Position with `COMPTAG_OffsetX` and `COMPTAG_OffsetY`; use `COMPTAG_DestX` and its relatives only to clip.
4. Test for `!= COMPERR_Success`, and use `COMPFLAG_HardwareOnly` while you develop.
5. Convert unusual formats to ARGB first.
6. Clip negative positions yourself, by moving the source rectangle.
7. Do not keep large hidden windows open: each costs its full surface.

---

## Pitfalls and Antipatterns

### The Double Multiplication

```c fragment
/* Wrong: temp becomes premultiplied, the last call multiplies again. */
IGraphics->CompositeTags(COMPOSITE_Src_Over_Dest, shadow, temp, TAG_DONE);
IGraphics->CompositeTags(COMPOSITE_Src_Over_Dest, sprite, temp, TAG_DONE);
IGraphics->CompositeTags(COMPOSITE_Src_Over_Dest, temp, window_bm, TAG_DONE);
```

```c fragment
/* Right: every step goes onto the opaque target. */
IGraphics->CompositeTags(COMPOSITE_Src_Over_Dest, shadow, window_bm,
    COMPTAG_Flags, COMPFLAG_IgnoreDestAlpha, TAG_DONE);
IGraphics->CompositeTags(COMPOSITE_Src_Over_Dest, sprite, window_bm,
    COMPTAG_Flags, COMPFLAG_IgnoreDestAlpha, TAG_DONE);
```

In the first version `temp` is a transparent bitmap that collects the shadow and the sprite; edges and shadows get too dark in the window. `window_bm` stands for the opaque bitmap that ends up in the window: the bitmap that a hook of `DoHookClipRects()` receives, or an off-screen bitmap of your own; see [Drawing into a Window](#drawing-into-a-window).

### DestX Instead of OffsetX

```c fragment
/* Wrong: the picture stays at 0, 0 and loses its left and upper part. */
IGraphics->CompositeTags(COMPOSITE_Src_Over_Dest, sprite, target,
    COMPTAG_DestX, 40, COMPTAG_DestY, 30, TAG_DONE);
```

```c fragment
/* Right: the offset is the position. */
IGraphics->CompositeTags(COMPOSITE_Src_Over_Dest, sprite, target,
    COMPTAG_OffsetX, 40, COMPTAG_OffsetY, 30, TAG_DONE);
```

`COMPTAG_DestX` and `COMPTAG_DestY` are the corner of a clip rectangle; see [The Order of Operations](#the-order-of-operations).

### Negative Offsets on the R100 and R200 Driver

The autodoc allows negative `COMPTAG_OffsetX` and `COMPTAG_OffsetY`. ATIRadeon.chip 53.29 compares them as unsigned numbers while clipping. The rectangle then seems to be empty, and the driver returns success **without drawing**: a centered picture that is larger than the target disappears. Enlarge `COMPTAG_SrcX` and `COMPTAG_SrcY` by the hidden part instead:[^negative]

```c fragment
/* x is negative: skip the part of the source that lies outside. No scaling here. */
if (x < 0) { src_x = -x; width += x; x = 0; }
IGraphics->CompositeTags(COMPOSITE_Src_Over_Dest, sprite, target,
    COMPTAG_SrcX, src_x, COMPTAG_SrcWidth, width,
    COMPTAG_OffsetX, x, TAG_DONE);
```

### Assuming That a Software Path Always Exists

Triangle mode has none. And forced software composition (`COMPFLAG_ForceSoftware`) with a set of mixed source formats crashed inside graphics.library 54.226, with a jump to address 0. Which format triggers it was not isolated. For exotic formats, convert to ARGB first.

### User-Private Bitmaps

A `BMATags_UserPrivate` bitmap never enters VRAM, so with `COMPFLAG_HardwareOnly` it gives error 3 as source and as destination. Without the flag, the CPU does the blend.

### Reading the Front Buffer

The screen bitmap shows the last composition. See [Graphics Stack](graphics_stack.md#reading-the-screen-to-see-your-own-drawing).

---

## Compared with AmigaOS 3.x

| | AmigaOS 3.x | AmigaOS 4.1 with compositing |
|---|---|---|
| Contents of a window | visible part in the screen bitmap | complete, in a surface of its own |
| Uncovering | copy from a backing store, or a refresh by the program | next composition |
| Transparency, shadows, shapes | rectangular windows, no transparency | alpha per window and per pixel |
| Scaling a bitmap | `BitMapScale()` | `CompositeTags()`, by the 3D engine |
| Price | memory only for the hidden parts of smart refresh windows | VRAM for every window, visible or not |

The left column holds for AmigaOS up to 3.2.[^old]

Two habits from there are of no use any more:

- Avoiding `WFLG_SMART_REFRESH` to save memory. With compositing, simple refresh layers have a full surface too.
- Waiting for `IDCMP_REFRESHWINDOW` as a sign that the window became visible. When the surface is intact, uncovering should cause no refresh event; we conclude this from the complete surface and did not trace the event itself.

---

## Compared with Other Systems

| | AmigaOS 4.1 | Linux, Wayland | Windows | macOS |
|---|---|---|---|---|
| Compositor | `compose.task` | Mutter, KWin and others | Desktop Window Manager | WindowServer |
| How a window delivers its picture | draws into its surface, read at any time | commits a finished buffer | redirected surface or swap chain | layers with backing store |
| Blend function for programs | `CompositeTags()` | XRender, Cairo | `AlphaBlend()`, Direct2D | Core Graphics |
| Alpha expected from the source | straight | premultiplied | premultiplied | either; the image states which |
| Notice before the next frame | none | frame callback | `WaitForVBlank()` | display link |

The compositor of AmigaOS is not replaceable, there is no protocol to hand it buffers, and no frame callback. Pace your drawing with a timer or with `WaitTOF()`, which waits for the next vertical blank, and accept that composition happens later; [Full Screen and Frame Loop](fullscreen_and_frame_loop.md) has the loop.[^others] Cairo and `AlphaBlend()` expect premultiplied input; this function does not. OpenGL leaves the choice to the program through the blend factors.[^premul]

---

## FAQ

**Is compositing active on my screen?** Look at the layer: `win->WLayer->BitMap` is neither `NULL` nor the bitmap of the screen. The program in [Graphics Stack](graphics_stack.md#example-print-the-active-stack) does this.

**Can I rotate a bitmap?** Yes, with [triangles](#triangles), but only on hardware that supports it.

**When does my drawing become visible?** At the next round of the compositor. [Window to Screen](window_to_screen.md) has the times.

---

## References

- Hyperion Entertainment, "Announcing AmigaOS 4.1", July 11, 2008: <https://hyperion-entertainment.com/index.php/news/36-amigaos-4x/60-announcing-amigaos-41>
- SDK 54.25: `graphics/composite.h`, `graphics/gfx.h`, `graphics/clip.h`, `graphics/layers.h`, `intuition/intuition.h`, `intuition/screens.h`; examples `CompositeYUV`, `CompositeYUVExt` and `CompositeYUVBlitStream` in `Examples/CompositeYUV`
- SDK autodocs: `graphics.doc` (`CompositeTagList`, `AllocBitMapTagList`, `LockBitMapTagList`, the entries of the `PIP_` calls), `layers.doc/DoHookClipRects`, `Picasso96API.doc/p96PIP_OpenTagList`
- Enhancer Software 2.0 beta 33: Readme files of RadeonRX 2.2, va.library 1.4 and Warp2D 1.3
- RadeonHD 2.22, Readme (from Enhancer Software 1.3 to 1.5; the X5000 disc has 0.65); RadeonHD 3.7, Readme
- x5000-emu, `docs/amigaos-compositing.md`, `research/radeon-polaris/re`

## See Also

- [Full Screen and Frame Loop](fullscreen_and_frame_loop.md) — a complete program that scales a picture into a window or its own screen
- [Acceleration](acceleration.md) — which formats and calls the hardware takes
- [Framebuffers and VRAM](framebuffers_and_vram.md) — surfaces compete for this memory
- [Graphics Stack](graphics_stack.md)
- [Graphics Drivers](graphics_drivers.md) — the compose function in the driver
- [3D Overview](../07_3d/3d_overview.md)

[^measured]: Pixels, layers and return values in this article were read on the emulated X5000 with graphics.library 54.226, ATIRadeon.chip 53.29 and an emulated Radeon 9000 (R200), unless a footnote names another system.
[^history]: "Announcing AmigaOS 4.1", see References; for the Radeon HD families the change log in the RadeonHD 3.7 Readme: HD 2000 to 4000 with RadeonHD.chip 0.32 (January 2012), HD 5000 and 6000 with 0.49 (July), Southern Islands with 0.54 (September).
[^software]: Pegasos II and Sam460ex with graphics.library 54.248, Classic with 54.148.
[^stack]: Layer bitmaps and opaqueness values as measured; the back buffer and the damaged rectangle from the command stream of ATIRadeon.chip 53.29, x5000-emu, `docs/amigaos-compositing.md` §3.
[^update]: Command stream of ATIRadeon.chip 53.29, x5000-emu, `docs/amigaos-compositing.md` §3; `compose.task` and the delay between surface and front buffer were observed on the running system.
[^cost]: Difference of `GBD_FreeMemory` before and after opening the window. That a mask accounts for the 71,680 bytes is an assumption.
[^controls]: `intuition/intuition.h` and `intuition/screens.h`.
[^order]: `graphics.doc/CompositeTagList`; the disputed default for the mask position is in `graphics/composite.h`.
[^operators]: Results of the hardware path of ATIRadeon.chip 53.29, read back after each blend; operator list in `graphics/composite.h`.
[^maxmin]: Whether driver or emulator is to blame for the hardware result was not found. Software path: emulated Pegasos II (QEMU). RadeonRX: disassembly, x5000-emu, `research/radeon-polaris/re`.
[^errors]: Names from `graphics/composite.h`; codes 0, 3 and 6 were seen, the others not. `graphics.doc/CompositeTagList`.
[^yuv]: Tags and the two standards: `graphics.doc/CompositeTagList` and `graphics/composite.h`. Formats: `graphics/gfx.h`. Allocation, lock, the stripe at the edge and the transfer from a private bitmap: SDK, `Examples/CompositeYUV` (`CompositeYUV.c`, `CompositeYUVBlitStream.c`, readme), written by the author of the Radeon drivers; clearing: `graphics.doc/AllocBitMapTagList`. RadeonHD: Readme of 3.7, entries for 2.1 to 2.3. RadeonRX: Readme of 2.2 for 1.6, and the reconstruction of 2.11, x5000-emu, `research/radeon-polaris`. The refusal by ATIRadeon.chip and the placement rules were measured on the emulated X5000; nothing else in this section was run.
[^scale]: `graphics.doc/CompositeTagList` for the order of operations and the fixed-point format; `graphics/composite.h` for the macro; the padded width: [Pixel Formats in Memory](bitmaps_and_rastports.md#pixel-formats-in-memory).
[^window]: `layers.doc/DoHookClipRects`, which names off-screen clip rectangles among those the hook is called for and tells the hook to use bitmap operations; SDK, `Examples/CompositeYUV/CompositeYUV.c`, function `fillWindowWithBitMap()`. That `RPort->BitMap` of a window is the screen bitmap was measured: [Graphics Stack](graphics_stack.md#how-one-rectfill-reaches-the-screen).
[^video]: `graphics.doc`, the entries of the `PIP_` calls (54.212), and `Picasso96API.doc`; va.library 1.4 and Warp2D 1.3, Readme files in Enhancer Software 2.0 beta 33. Which packages contain them: [Enhancer Software](../16_updates/enhancer_software.md).
[^example]: Output from the emulated X5000 with a Radeon 9000. Error 3 was seen on an emulated Pegasos II, Sam460ex and Classic. The advice in the table under "When to Use What, and What Not" is concluded from the mechanisms described.
[^premul]: Cairo manual, [`CAIRO_FORMAT_ARGB32`](https://www.cairographics.org/manual/cairo-Image-Surfaces.html); Microsoft, [`BLENDFUNCTION`](https://learn.microsoft.com/en-us/windows/win32/api/wingdi/ns-wingdi-blendfunction).
[^negative]: Disassembly of ATIRadeon.chip 53.29, `.text` 0xC680 and following; x5000-emu, `docs/amigaos-compositing.md` §6.2. The emulated X5000 runs a copy of the driver with the comparison corrected; there a negative offset draws as documented.
[^old]: [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2): `layers.doc` for the clip rectangles and the backing store of smart refresh layers, `graphics.doc/BitMapScale`, and the window tags in `intuition/intuition.h`, none of which sets a shape or a transparency.
[^others]: Linux: Wayland, [`wl_surface`](https://wayland.app/protocols/wayland); [Mutter](https://mutter.gnome.org/); [KWin](https://invent.kde.org/plasma/kwin/-/blob/master/README.md); [Render protocol](https://www.x.org/releases/current/doc/renderproto/renderproto.txt). Windows: Microsoft, [Desktop Window Manager](https://learn.microsoft.com/en-us/windows/win32/dwm/dwm-overview), [flip model](https://learn.microsoft.com/en-us/windows/win32/direct3ddxgi/for-best-performance--use-dxgi-flip-model), [alpha modes of Direct2D](https://learn.microsoft.com/en-us/windows/win32/direct2d/supported-pixel-formats-and-alpha-modes), [`WaitForVBlank()`](https://learn.microsoft.com/en-us/windows/win32/api/dxgi/nf-dxgi-idxgioutput-waitforvblank). macOS: Apple, [Quartz Window Services](https://developer.apple.com/documentation/coregraphics/quartz-window-services), [the WindowServer process](https://developer.apple.com/library/archive/technotes/tn2083/_index.html), [Core Animation](https://developer.apple.com/library/archive/documentation/Cocoa/Conceptual/CoreAnimation_guide/CoreAnimationBasics/CoreAnimationBasics.html), [`CGImageAlphaInfo`](https://developer.apple.com/documentation/coregraphics/cgimagealphainfo), [`CADisplayLink`](https://developer.apple.com/documentation/quartzcore/cadisplaylink). OpenGL: [`glBlendFunc()`](https://registry.khronos.org/OpenGL-Refpages/gl4/html/glBlendFunc.xhtml).
