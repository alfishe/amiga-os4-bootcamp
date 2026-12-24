[← Home](../README.md) · [Graphics](README.md)

# Bitmaps and RastPorts — Formats, Colors, Blits, Off-Screen Drawing

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE; measured with graphics.library 54.226 on the emulated AmigaOne X5000, screen 1280 × 800, 32-bit ARGB

## Overview

Allocate an ARGB bitmap with `BMATags_Clear, TRUE` and read a pixel. The value is not 0. In a private bitmap it was 0xAAAAAAAA, in one with the screen as friend 0xFFCFCFCF, the gray of the Workbench `[Live]`. "Clear" means "fill with **pen** 0", and what pen 0 looks like depends on the bitmap.

This is the general pattern of graphics.library in OS 4. The functions are those of 1985: a `RastPort` with pens, drawing modes and a font. Behind them are bitmaps with 32 bits per pixel, on a card that knows no pens. Two color systems live side by side, the numbered pen and the color 0xAARRGGBB, and each call belongs to one of them. Those who mix them get wrong colors, not errors.

Minimum versions: `BltBitMapTags()` and the color tags of `SetRPAttrs()` need V51, `AllocBitMapTags()` V53.7; `RectFillColor()`, `ReadPixelColor()`, `WritePixelArray()`, `BMA_ISRTG`, `BMA_BITSPERPIXEL` and `BMA_PIXELFORMAT` need V54 `[AutoDoc: graphics.doc]` `[SDK: graphics/gfx.h]`.

This article explains the two objects, the color rules, the copy functions, and how to draw off-screen safely. Where a bitmap is stored, when it moves and how to lock it is the subject of [Framebuffers and VRAM](framebuffers_and_vram.md); which call uses the graphics processing unit (GPU) is in [Acceleration](acceleration.md).

## Two Objects

```mermaid
flowchart LR
    subgraph RP["struct RastPort: how to draw"]
        P["pens, colors, mode, font, position"]
        L["Layer: clipping"]
    end
    subgraph BM["struct BitMap: where the pixels are"]
        F["format, size"]
        M["memory or VRAM"]
    end
    W["Window->RPort"] --> RP
    O["own RastPort,<br/>InitRastPort()"] --> RP
    RP -->|"BitMap"| BM
    RP -->|"RectFill(), Text(), Draw()"| BM
    B1["BltBitMapTags()"] --> BM
    C["CompositeTags()"] --> BM
```

- The **bitmap** has pixels and a format, but no idea of clipping.
- The **RastPort** has the drawing state. If its `Layer` is set, all drawing is clipped to it. If not, the coordinates are the responsibility of the program.

The struct `BitMap` still has the field `Planes[]`. For all bitmaps of a graphics card it is meaningless. Ask with `GetBitMapAttr()`, and distinguish the two kinds with `BMA_ISRTG`.

| Bitmap | `BMA_ISRTG` | Lockable |
|---|---|---|
| `AllocBitMapTags()` with friend or format | 1 | yes |
| `AllocBitMap(64, 32, 4, BMF_CLEAR, NULL)`: no friend, 4 bits | 0, classic planar | no, the lock is `NULL` |

`[Live]`

## Pixel Formats

The names in `graphics/gfx.h` give the order of the bytes in memory, for the formats with 24 and 32 bits. Measured by writing the color 0xFF112233 to the first pixel and reading the memory through a lock `[Live]`:

| Format | No. | Bytes in memory | `BMA_DEPTH` | Bits per pixel | Read back |
|---|---|---|---|---|---|
| `PIXF_CLUT` | 1 | `33` | 8 | 8 | pen number |
| `PIXF_R8G8B8` | 2 | `11 22 33` | 24 | 24 | exact |
| `PIXF_B8G8R8` | 3 | `33 22 11` | 24 | 24 | exact |
| `PIXF_A8R8G8B8` | 6 | `FF 11 22 33` | 24 | 32 | exact |
| `PIXF_A8B8G8R8` | 7 | `FF 33 22 11` | 24 | 32 | exact |
| `PIXF_R8G8B8A8` | 8 | `11 22 33 FF` | 24 | 32 | exact |
| `PIXF_B8G8R8A8` | 9 | `33 22 11 FF` | 24 | 32 | exact |
| `PIXF_R5G6B5` | 10 | `11 06` | 16 | 16 | 0xFF102031 |
| `PIXF_R5G6B5PC` | 4 | `06 11` | 16 | 16 | 0xFF102031 |
| `PIXF_R5G5B5` | 11 | `08 86` with a random top bit | 15 | 16 | 0xFF102131 |
| `PIXF_ALPHA8` | 21 | `33` | 8 | 8 | |

The picture splits four of these values into bits. In R5G6B5 the value is 0x1106, five bits of red (00010), six of green (001000) and five of blue (00110), so green crosses the border between the two bytes.

<img src="assets/pixel_format_bits.svg" width="980" alt="Bits of the color 0xFF112233 in memory: A8R8G8B8 with one byte per channel; R5G6B5 as 11 06 with green across the byte border; R5G6B5PC as 06 11 with green in two pieces; R5G5B5 as 08 86 or 88 86 with an unused top bit">

*Bytes measured with graphics.library 54.226 on the emulated X5000 [Live]; the division into fields follows from the format names and agrees with these bytes.*

Four things to read from this table:

- **The depth of a 32-bit bitmap is 24.** Alpha does not count. A test such as `if (depth == 32)` never succeeds. Use `BMA_PIXELFORMAT`.
- **`PC` means little-endian.** The two bytes of a 16-bit value are swapped.
- **The unused bit** of the 15-bit formats keeps its old content. Do not compare pixels in memory as whole words.
- **The width grows.** A bitmap of 33 pixels had `BMA_WIDTH` 48, or 64 and 128 for some YUV formats. Its own size is `BMA_ACTUALWIDTH`, from V54.

The YUV formats 14 to 20 could be allocated, but not drawn into; `ReadPixelColor()` returned 0 `[Live]`. They are sources for `CompositeTags()`.

## Allocation

```c sdk=graphics/gfx.h
#define BMATags_Friend                     (TAG_USER+0)
#define BMATags_PixelFormat                (TAG_USER+2)
#define BMATags_Clear                      (TAG_USER+3)
#define BMATags_Displayable                (TAG_USER+4)
#define BMATags_UserPrivate                (TAG_USER+17)
```

| Purpose | Tags |
|---|---|
| Copy to a window often | `BMATags_Friend`, window or screen bitmap, plus `BMATags_Displayable` |
| Fixed format, computed by the CPU | `BMATags_PixelFormat`, `BMATags_UserPrivate` |
| Old pen-based code | `PIXF_CLUT`, and a color table for each copy |

The friend also passes on its **palette**. That is the real reason why pens work in a bitmap with a friend and fail in one without:

| `SetAPen()`, then `RectFill()` | Friend: screen | Private ARGB, no friend |
|---|---|---|
| pen 0 | 0xFFCFCFCF | 0xFFAAAAAA |
| pen 1 | 0xFF000000 | 0x00000000 |
| pen 2 | 0xFFFFFFFF | 0x00000000 |
| pen 3 | 0xFF4A8ABD | 0x00000000 |

`[Live]`. The connection to the palette is a conclusion from these numbers `[Inferred]`. In a private bitmap use colors only. `BMATags_Clear` gave the same gray as pen 0 there, but with another alpha byte: 0xAAAAAAAA instead of 0xFFAAAAAA `[Live]`.

A new bitmap without `BMATags_Clear` holds whatever was in the memory before. Fill it yourself with `RectFillColor()`, then the value is known.

## Pens and Colors

`SetRPAttrs()` sets both kinds. Pens and colors overwrite each other, the last call wins `[Live]`:

```c sdk=graphics/rpattr.h
#define RPTAG_APen            0x80000002 /* get/set apen */
#define RPTAG_APenColor       0x80000009 /* get/set apen color 0xaarrggbb */
#define RPTAG_BPenColor       0x8000000A /* get/set bpen color 0xaarrggbb */
#define RPTAG_OPenColor       0x8000000B /* get/set open color 0xaarrggbb */
```

| Action on an ARGB bitmap | Pixel afterward |
|---|---|
| `RPTAG_APenColor` 0xFF204060, `RectFill()` | 0xFF204060 |
| `RPTAG_APenColor` 0x40204060, `RectFill()` | 0x40204060 |
| `RectFillColor(…, 0x40204060)` | 0x40204060 |
| `SetAPen(rp, 1)`, `RectFill()` | color of pen 1 |
| `COMPLEMENT`, `RectFill()` on pen 0 (0xFFCFCFCF) | 0x00303030: **alpha is inverted too** |

`[Live]`. On a CLUT bitmap `RPTAG_APenColor` had no effect: the last pen stayed. `RectFillColor()` stored the lowest byte of the color as the pen number `[Live]`.

The autodoc says that the alpha part is "currently ignored and should be set to 0xFF". In fact it is stored if the format has an alpha channel, but not used for blending; a 24-bit bitmap reads back 0xFF [Live]. Filling with 0x40… does not give a transparent rectangle over the old content; it replaces the content by pixels that count as transparent later, when `CompositeTags()` reads them. The system compositor ignores the alpha of the pixels in an ordinary window: fills with alpha 0xFF, 0x80 and 0x00 gave the same color on the screen `[Live]`. It uses the window's mask and [opaqueness](compositing.md#controls).

`ReadPixelColor()` returns a color. `ReadPixel()` returns a pen number, and −1 when the color belongs to none `[Live]`.

### Text Writes Alpha

`Text()` with an anti-aliased font on a fully transparent bitmap, color 0xFFFF8000 `[Live]`:

| Mode | Some of the resulting pixels |
|---|---|
| `JAM1` | 0x00000000, 0x74743A00, 0xDDDD6F00, 0xFBFB7E00 |
| `JAM2`, back color 0xFF0000FF | 0xFF0000FF, 0xFF743A8A, 0xFFFB7E03 |

In the first row the color is already multiplied by the alpha value: 0x74 of 0xFF gives 0x74 and 0x3A. The text layer is in **premultiplied** form. `CompositeTags()` expects straight alpha and has [no flag for a premultiplied source](compositing.md#the-alpha-rules), so blending the layer with it multiplies twice and makes the edges dark. Draw the text directly onto the opaque target instead. With `JAM2` the result is opaque and has no such problem.

## Copying

| Function | From | To | For |
|---|---|---|---|
| `BltBitMap()` | bitmap | bitmap | plain copy, no clipping |
| `BltBitMapRastPort()` | bitmap | RastPort | copy into a window |
| `BltBitMapTags()` | bitmap, RastPort or array | the same | conversion, masks, blending |
| `WritePixelArray()`, `ReadPixelArray()` | array | RastPort, and back | upload, download, from V54 |
| `CompositeTags()` | bitmap | bitmap | scaling, blending by the GPU |

`BltBitMapTags()` (V51) can do nearly everything. Its **return value** is unusual:

| Value | Meaning | Seen with |
|---|---|---|
| −1 | success | |
| 0 | failed | width or height missing, source missing |
| 1 to n | position of an unknown tag; nothing was drawn | unknown third tag returned 3 |

`[AutoDoc: graphics.doc/BltBitMapTagList]` `[Live]`

So `if (BltBitMapTags(…))` treats an unknown tag as success, and `if (!error)` takes a failure for success. Compare with −1.

Results of an 8 × 8 source with 0x80FF0000 on a destination with 0xFF0000FF `[Live]`:

| Tags | Pixel |
|---|---|
| none | 0x80FF0000, plain copy including alpha |
| `BLITA_UseSrcAlpha` | 0x807F007F |
| `BLITA_Alpha`, 0x80808080 | 0x807F007F |
| both | 0x403F00BF |
| `BLITT_CHUNKY` with `BLITA_CLUT` | color from the table, alpha set to 0xFF |
| `BLITT_CHUNKY` without table, private bitmap | 0x00000000 |

After blending, the alpha of the *source* is in the destination: an opaque bitmap has become half-transparent. For a target that is read with its alpha later, use `CompositeTags()` or restore the alpha.

Overlapping copies inside one bitmap were correct in a test with a shift of four pixels to the right `[Live]`.

## Drawing Off-Screen, With Clipping

A RastPort from `InitRastPort()` with your bitmap in `rp.BitMap` is enough for drawing, as long as every coordinate is inside. A text with an unknown width does not promise that. A layer clips everything, exactly as in a window. `RectFill(rp, -100, -100, 1000, 1000)` on a layer of 16 × 16 pixels changed only these `[Live]`.

What happens without a layer when drawing goes outside was not tested here. Do not try it: VRAM and system memory behind the bitmap belong to others.

### Complete Example

The function returns a label as a bitmap in the format of the screen. The main program copies it into an array and counts the colors. The interfaces come from `-lauto`.

```c
#include <proto/exec.h>
#include <proto/graphics.h>
#include <proto/intuition.h>
#include <proto/layers.h>
#include <graphics/blitattr.h>
#include <graphics/gfx.h>
#include <graphics/layers.h>
#include <graphics/rpattr.h>
#include <graphics/text.h>
#include <intuition/screens.h>
#include <stdio.h>
#include <string.h>

/* Draw text on a colored plate into a new bitmap. The bitmap has the format
   of friend. All drawing is clipped, so a long text does no harm. */
static struct BitMap *make_label(struct BitMap *friend, struct TextFont *font,
                                 CONST_STRPTR text, uint32 width, uint32 height)
{
    struct Layer_Info *info = ILayers->NewLayerInfo();
    struct Layer  *layer = NULL;
    struct BitMap *bm = IGraphics->AllocBitMapTags(width, height, 32,
        BMATags_Friend,      friend,
        BMATags_Displayable, TRUE,
        TAG_DONE);

    if (info != NULL && bm != NULL) {
        /* Otherwise DeleteLayer() fills the area with the background. */
        ILayers->InstallLayerInfoHook(info, LAYERS_NOBACKFILL);
        layer = ILayers->CreateUpfrontLayer(info, bm, 0, 0, width - 1,
                                            height - 1, LAYERSIMPLE, NULL);
    }
    if (layer != NULL) {
        struct RastPort *rp = layer->rp;         /* knows bitmap and clipping */

        /* A new bitmap has undefined content, BMATags_Clear gives pen 0. */
        IGraphics->RectFillColor(rp, 0, 0, width - 1, height - 1, 0xFF203040);
        IGraphics->SetFont(rp, font);
        IGraphics->SetRPAttrs(rp, RPTAG_APenColor, 0xFFFFD000,
                                  RPTAG_DrMd,      JAM1, TAG_DONE);
        IGraphics->Move(rp, 4, 4 + font->tf_Baseline);
        IGraphics->Text(rp, text, strlen(text));
        ILayers->DeleteLayer(0, layer);          /* bm stays */
    } else {
        IGraphics->FreeBitMap(bm);               /* NULL is allowed */
        bm = NULL;
    }
    if (info != NULL)
        ILayers->DisposeLayerInfo(info);
    return bm;
}

int main(void)
{
    struct Screen *screen = IIntuition->LockPubScreen(NULL);
    int rc = 20;

    if (screen == NULL)
        return rc;
    struct BitMap *bm = make_label(screen->RastPort.BitMap,
        screen->RastPort.Font, "A text that is much too long", 96, 24);

    if (bm != NULL) {
        static uint32 copy[24][96];              /* 0xAARRGGBB */
        int32 error = IGraphics->BltBitMapTags(
            BLITA_Source,          bm,
            BLITA_Dest,            copy,
            BLITA_DestType,        BLITT_ARGB32,
            BLITA_DestBytesPerRow, sizeof(copy[0]),
            BLITA_Width,           96,
            BLITA_Height,          24,
            TAG_DONE);

        if (error == -1) {                       /* -1 is success */
            uint32 plate = 0, text = 0, other = 0;
            for (int y = 0; y < 24; y++)
                for (int x = 0; x < 96; x++) {
                    if (copy[y][x] == 0xFF203040)      plate++;
                    else if (copy[y][x] == 0xFFFFD000) text++;
                    else                               other++;
                }
            printf("plate %lu, text %lu, other %lu pixels, depth %lu\n",
                   plate, text, other, IGraphics->GetBitMapAttr(bm, BMA_DEPTH));
            rc = 0;
        } else {
            printf("blit failed, %ld\n", error);
        }
        IGraphics->FreeBitMap(bm);
    }
    IIntuition->UnlockPubScreen(NULL, screen);
    return rc;
}
```

Output `[Live]`:

```text
plate 2010, text 89, other 205 pixels, depth 24
```

The 205 other pixels are the smoothed edges of the letters. The number depends on the font. The count compares exact 32-bit colors, so it needs a screen with 24 bits of color: on a 16-bit and on a planar screen all 2304 pixels were "other", because the stored colors are rounded [Live: emulated Sam460ex and Classic].

The first version of this program printed `plate 0, text 0, other 2304`. All pixels were 0xFFCFCFCF. The reason is **`DeleteLayer()`**: the area behind the removed layer is filled with the background, here pen 0, and the finished picture is gone. The line with `LAYERS_NOBACKFILL` prevents it.

To show the label in a window: `BltBitMapRastPort(bm, 0, 0, window->RPort, x, y, 96, 24, 0xC0)`.

## When to Use What

| Situation | Choice |
|---|---|
| Some rectangles and texts in a window | draw directly into `window->RPort` |
| Picture that is redrawn often | off-screen bitmap with friend, one copy |
| Pixels computed by the CPU | array and `WritePixelArray()` |
| Scaling, transparency, many sprites | `CompositeTags()` |
| Load an image file | `picture.datatype`, not own code |

## Pitfalls

### 1. Expecting 0 From BMATags_Clear

```c fragment
/* WRONG: excerpt. The background is pen 0, opaque gray on a Workbench */
bm = IGraphics->AllocBitMapTags(w, h, 32, BMATags_Friend, friend,
                                BMATags_Clear, TRUE, TAG_DONE);

/* RIGHT */
bm = IGraphics->AllocBitMapTags(w, h, 32, BMATags_Friend, friend, TAG_DONE);
IGraphics->RectFillColor(&rp, 0, 0, w - 1, h - 1, 0x00000000);
```

### 2. Pens in a Private Bitmap

**Wrong**: `SetAPen(&rp, 1)` in a bitmap without friend.

**Why it fails**: there is no palette, and the result is 0x00000000, invisible on black and transparent when blended.

**Right**: `RPTAG_APenColor`. If you need a pen's color, read it from the screen with `GetRGB32()`.

### 3. The Color Stays

**Wrong**: `SetRPAttrs(window->RPort, RPTAG_APenColor, …)`, and later a function that assumes pen 1 without setting it.

**Why it fails**: color and pen share one state.

**Right**: each drawing function sets what it uses. For own colors use a copy of the RastPort structure.

### 4. COMPLEMENT for a Selection Frame

**Wrong**: draw a rubber band with `COMPLEMENT` into a bitmap that is blended later.

**Why it fails**: the alpha byte is inverted with the color, and the frame becomes transparent.

**Right**: a separate overlay, or draw in an opaque color and restore from a copy.

### 5. Using the Requested Width

**Wrong**: compute the row length from the width, or draw up to `BMA_WIDTH`.

**Right**: row length from the lock, size of the picture from your own variables or `BMA_ACTUALWIDTH`.

## Compared with 3.x and Others

**Full equivalents**: RastPort functions, `BltBitMap()` with minterms, fonts, layers, and planar bitmaps for icons and masks. `BMA_FLAGS` 0 for bitmaps of a card is new.

**Not equivalent**:

- `bm->Planes[0]` and `bm->BytesPerRow` on a screen or window bitmap.
- Write masks and color cycling: they need a palette, thus a CLUT screen.
- `BitMapScale()` works, but `CompositeTags()` replaces it.
- Blitter nodes and `OwnBlitter()` have no relation to the graphics card.

**For Picasso96 programmers**: the `p96…` functions have successors in graphics.library, for example `AllocBitMapTags()`, `LockBitMapTags()` and `WritePixelArray()`. Pixel format numbers are the same as the old `RGBFB_` values for the RGB formats `[SDK: graphics/gfx.h, libraries/Picasso96.h]`.

**For Linux programmers**: a RastPort resembles a cairo context without a stack and without paths. Transparent drawing is not the default. Colors are 0xAARRGGBB as a number *and*, in an `A8R8G8B8` bitmap, in memory, because the machine is big-endian.

## What Is Not Known

- Behavior of drawing outside a bitmap without a layer.
- The row lengths of RadeonHD and RadeonRX; the values here are of one emulated card, and [other drivers give others](framebuffers_and_vram.md#where-a-new-bitmap-goes).
- How `BLITA_Alpha` computes the alpha of the result when both alphas differ; only the values above were measured.

## References

- SDK 54.25: `graphics/gfx.h`, `graphics/rastport.h`, `graphics/rpattr.h`, `graphics/blitattr.h`, `graphics/layers.h`
- AutoDocs: `graphics.doc` (`AllocBitMapTagList`, `GetBitMapAttr`, `LockBitMapTagList`, `BltBitMapTagList`, `SetRPAttrsA`, `ReadPixelColor`, `WritePixelArray`), `layers.doc`
- Guest runs: formats, pens, blits, text, the example `[Live]`

## See Also

- [Framebuffers and VRAM](framebuffers_and_vram.md)
- [Compositing](compositing.md)
- [Acceleration](acceleration.md)
- [Displays and Modes](displays_and_modes.md)
