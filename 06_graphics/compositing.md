[← Home](../README.md) · [Graphics](README.md)

# Compositing — Window Surfaces and CompositeTags()

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 (V53) and later; measured on graphics.library 54.226

Blend a half-transparent red over an empty bitmap with `CompositeTags()`, then blend the result over a window. The red comes out too dark. Nothing failed: the function takes colors with *straight* alpha as input and writes *premultiplied* colors as output, so the second pass multiplied by alpha again. If you remember one thing about this function, let it be this asymmetry. The autodoc mentions only half of it.[^measured]

`CompositeTags()` is the public half of the machinery. It blends, scales, tints and maps triangles from one bitmap to another. The other half is the system compositor. Each window draws into a surface of its own, and `compose.task`, a task of intuition.library, blends the surfaces into the picture on the screen. That is why windows can be transparent, have shadows and arbitrary shapes, and need no refresh when uncovered.

AmigaOS 4.1 introduced both in 2008 for Radeon R100 and R200 cards. The Radeon HD families followed one after the other during 2012.[^history]

A card without hardware composition does not switch the compositor off. On an emulated Pegasos II and an emulated Sam460ex, a screen with `SA_Compositing` still gave its windows surfaces, and the CPU did the blending. Only on an emulated Classic with AGA did a window have no surface.[^software]

---

## Part 1: The System Compositor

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

### One Update of the Screen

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

### YUV Sources

Drivers can accept video formats as a source and convert to RGB, with `COMPTAG_SrcYUVStandard` for the color standard, or `COMPTAG_SrcYUVMatrix` for a matrix of your own. RadeonHD.chip has this since version 2.1; the Radeon 9000 driver refused all YUV formats. The SDK contains the example `CompositeYUV`.[^yuv]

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
    IGraphics->WaitBlit();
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

---

## Pitfalls

### Chaining Results with Alpha

```c fragment
/* Fragment: wrong. temp becomes premultiplied, the second call multiplies again. */
IGraphics->CompositeTags(COMPOSITE_Src_Over_Dest, sprite, temp, TAG_DONE);
IGraphics->CompositeTags(COMPOSITE_Src_Over_Dest, temp, window_bm, TAG_DONE);
```

Edges and shadows get dark. Compose both steps onto the opaque target with `COMPFLAG_IgnoreDestAlpha`.

### Negative Offsets on the R100 and R200 Driver

The autodoc allows negative `COMPTAG_OffsetX` and `COMPTAG_OffsetY`. ATIRadeon.chip 53.29 compares them as unsigned numbers while clipping. The rectangle then seems to be empty, and the driver returns success **without drawing**: a centered picture that is larger than the target disappears. Enlarge `COMPTAG_SrcX` and `COMPTAG_SrcY` by the hidden part instead.[^negative]

### Assuming That a Software Path Always Exists

Triangle mode has none. And forced software composition (`COMPFLAG_ForceSoftware`) with a set of mixed source formats crashed inside graphics.library 54.226, with a jump to address 0. Which format triggers it was not isolated. For exotic formats, convert to ARGB first.

### User-Private Bitmaps

A `BMATags_UserPrivate` bitmap never enters VRAM, so with `COMPFLAG_HardwareOnly` it gives error 3 as source and as destination. Without the flag, the CPU does the blend.

### Reading the Front Buffer

The screen bitmap shows the last composition. See [Graphics Stack](graphics_stack.md#reading-the-screen-to-see-your-own-drawing).

### What a 3.x Programmer Will Get Wrong

- Avoiding `WFLG_SMART_REFRESH` to save memory. With compositing, simple refresh layers have a full surface too.
- Waiting for `IDCMP_REFRESHWINDOW` as a sign that the window became visible. When the surface is intact, uncovering should cause no refresh event; we conclude this from the complete surface and did not trace the event itself.

### What a Linux Programmer Will Get Wrong

The compositor is not replaceable, there is no protocol to hand it buffers, and no frame callback. Synchronize with `WaitTOF()` and accept that composition happens later. The blend functions of OpenGL or Cairo expect premultiplied input; this function does not.

---

## References

- Hyperion Entertainment, "Announcing AmigaOS 4.1", July 11, 2008: <https://hyperion-entertainment.com/index.php/news/36-amigaos-4x/60-announcing-amigaos-41>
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
[^yuv]: `graphics.doc/CompositeTagList`; RadeonHD Readme; the refusal was measured.
[^example]: Output from the emulated X5000 with a Radeon 9000. Error 3 was seen on an emulated Pegasos II, Sam460ex and Classic. The advice in the table that follows is concluded from the mechanisms above.
[^negative]: Disassembly of ATIRadeon.chip 53.29, `.text` 0xC680 and following; x5000-emu, `docs/amigaos-compositing.md` §6.2. The emulated X5000 runs a copy of the driver with the comparison corrected; there a negative offset draws as documented.
