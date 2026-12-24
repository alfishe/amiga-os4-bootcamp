[← Home](../README.md) · [Graphics](README.md)

# Bitmaps and RastPorts — Formats, Pens, Colors, Copies

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE (graphics.library 54.x)

Allocate an ARGB bitmap with `BMATags_Clear, TRUE` and read a pixel. The value is not 0. In a private bitmap it is 0xAAAAAAAA, in one with the screen as friend 0xFFCFCFCF, the gray of the Workbench. "Clear" means "fill with **pen** 0", and what pen 0 looks like depends on the bitmap.[^measured]

The functions of graphics.library are those of 1985: a `RastPort` with pens, drawing modes and a font. Behind them are bitmaps with 32 bits per pixel, on a card that knows no pens. So two color systems live side by side, the numbered pen and the color 0xAARRGGBB, and each call belongs to one of them. If you mix them, you get no error message, only the wrong color.

Most calls for true color need graphics.library V54, which came with the Final Edition. `BltBitMapTags()` and the color tags of `SetRPAttrs()` are older (V51), and so is `AllocBitMapTags()` (V53.7).[^versions]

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

The **bitmap** has pixels and a format, but no idea of clipping. The **RastPort** has the drawing state. If its `Layer` is set, all drawing is clipped to it. If not, keeping the coordinates inside is your job.

`struct BitMap` still has the field `Planes[]`, which is meaningless for every bitmap of a graphics card. Ask with `GetBitMapAttr()` instead. `BMA_ISRTG` tells the two kinds apart:

| Bitmap | `BMA_ISRTG` | Lockable |
|---|---|---|
| `AllocBitMapTags()` with friend or format | 1 | yes |
| `AllocBitMap(64, 32, 4, BMF_CLEAR, NULL)`: no friend, 4 bits | 0, classic planar | no, the lock is `NULL` |

Where a bitmap is stored, when it moves and how to lock it is the subject of [Framebuffers and VRAM](framebuffers_and_vram.md).

## Pixel Formats, Byte by Byte

The names in `graphics/gfx.h` are easy to read once you know the rule: for formats with 24 and 32 bits, they give the order of the bytes in memory. `PC` at the end means little-endian; the two bytes of a 16-bit value are swapped. The table shows where the color 0xFF112233 ends up:[^formats]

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

The most frequent mistake hides in the fourth column. **The depth of a 32-bit bitmap is 24**, because alpha does not count, so a test such as `if (depth == 32)` never succeeds. Use `BMA_PIXELFORMAT`.

The 15-bit formats have a bit to spare, and it keeps its old content. Do not compare such pixels in memory as whole words.

<img src="assets/pixel_format_bits.svg" width="980" alt="Bits of the color 0xFF112233 in memory: A8R8G8B8 with one byte per channel; R5G6B5 as 11 06 with green across the byte border; R5G6B5PC as 06 11 with green in two pieces; R5G5B5 as 08 86 or 88 86 with an unused top bit">

*In R5G6B5 the value is 0x1106: five bits of red (00010), six of green (001000), five of blue (00110). Watch green cross the border between the two bytes, and fall into two pieces when the bytes are swapped.*[^bits]

The YUV formats 14 to 20 can be allocated, but not drawn into; `ReadPixelColor()` returns 0. They are sources for `CompositeTags()`.

A bitmap may also be wider than you asked for. One of 33 pixels had `BMA_WIDTH` 48, or 64 and 128 for some YUV formats. Your own number comes back from `BMA_ACTUALWIDTH`, from V54.

## The Friend Brings the Palette

```c sdk=graphics/gfx.h
#define BMATags_Friend                     (TAG_USER+0)
#define BMATags_PixelFormat                (TAG_USER+2)
#define BMATags_Clear                      (TAG_USER+3)
#define BMATags_Displayable                (TAG_USER+4)
#define BMATags_UserPrivate                (TAG_USER+17)
```

Which tags you need depends on who fills the bitmap and where it goes:

| Purpose | Tags |
|---|---|
| Copy to a window often | `BMATags_Friend`, window or screen bitmap, plus `BMATags_Displayable` |
| Fixed format, computed by the CPU | `BMATags_PixelFormat`, `BMATags_UserPrivate` |
| Old pen-based code | `PIXF_CLUT`, and a color table for each copy |

A friend is usually explained as a matter of speed. It also seems to pass on its **palette**, and that would be the reason why pens work in a bitmap with a friend and fail in one without. The palette is our conclusion; the colors are measured:[^palette]

| `SetAPen()`, then `RectFill()` | Friend: screen | Private ARGB, no friend |
|---|---|---|
| pen 0 | 0xFFCFCFCF | 0xFFAAAAAA |
| pen 1 | 0xFF000000 | 0x00000000 |
| pen 2 | 0xFFFFFFFF | 0x00000000 |
| pen 3 | 0xFF4A8ABD | 0x00000000 |

In a private bitmap, use colors only. `BMATags_Clear` gives the same gray as pen 0 there, but with another alpha byte: 0xAAAAAAAA instead of 0xFFAAAAAA.

A new bitmap without `BMATags_Clear` holds whatever was in the memory before. Fill it yourself with `RectFillColor()`, then the value is known.

## Pens and Colors

`SetRPAttrs()` sets both kinds. They share one state, and the last call wins:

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

On a CLUT bitmap it is the color that fails. `RPTAG_APenColor` had no effect, the last pen stayed, and `RectFillColor()` stored the lowest byte of the color as the pen number.

The autodoc says that the alpha part is "currently ignored and should be set to 0xFF". In fact it is stored if the format has an alpha channel, but not used for blending; a 24-bit bitmap reads back 0xFF. Filling with 0x40… does not lay a transparent rectangle over the old content. It replaces the content by pixels that count as transparent later, when `CompositeTags()` reads them.

In an ordinary window you will not see the difference. The system compositor ignores the alpha of the pixels there: fills with alpha 0xFF, 0x80 and 0x00 gave the same color on the screen. It uses the window's mask and [opaqueness](compositing.md#controls).

For reading there is one function per system, too. `ReadPixelColor()` returns a color. `ReadPixel()` returns a pen number, and −1 when the color belongs to none.[^colors]

### Text Writes Alpha

`Text()` with an anti-aliased font on a fully transparent bitmap, color 0xFFFF8000, leaves pixels like these:

| Mode | Some of the resulting pixels |
|---|---|
| `JAM1` | 0x00000000, 0x74743A00, 0xDDDD6F00, 0xFBFB7E00 |
| `JAM2`, back color 0xFF0000FF | 0xFF0000FF, 0xFF743A8A, 0xFFFB7E03 |

In the first row the color is already multiplied by the alpha value: 0x74 of 0xFF gives 0x74 and 0x3A. The text layer is in **premultiplied** form. `CompositeTags()` expects straight alpha and has [no flag for a premultiplied source](compositing.md#the-alpha-rules), so blending the layer with it multiplies twice and makes the edges dark. Draw the text directly onto the opaque target instead. With `JAM2` the result is opaque and has no such problem.

## Copying, and a Return Value to Watch

| Function | From | To | For |
|---|---|---|---|
| `BltBitMap()` | bitmap | bitmap | plain copy, no clipping |
| `BltBitMapRastPort()` | bitmap | RastPort | copy into a window |
| `BltBitMapTags()` | bitmap, RastPort or array | the same | conversion, masks, blending |
| `WritePixelArray()`, `ReadPixelArray()` | array | RastPort, and back | upload, download, from V54 |
| `CompositeTags()` | bitmap | bitmap | scaling, blending by the GPU |

`BltBitMapTags()` (V51) can do nearly everything, but its return value follows none of the usual conventions:[^blit]

| Value | Meaning | Seen with |
|---|---|---|
| −1 | success | |
| 0 | failed | width or height missing, source missing |
| 1 to n | position of an unknown tag; nothing was drawn | unknown third tag returned 3 |

`if (BltBitMapTags(…))` treats an unknown tag as success, and `if (!error)` takes a failure for success. Compare with −1.

Blending holds a surprise as well. Here an 8 × 8 source with 0x80FF0000 meets a destination with 0xFF0000FF:

| Tags | Pixel |
|---|---|
| none | 0x80FF0000, plain copy including alpha |
| `BLITA_UseSrcAlpha` | 0x807F007F |
| `BLITA_Alpha`, 0x80808080 | 0x807F007F |
| both | 0x403F00BF |
| `BLITT_CHUNKY` with `BLITA_CLUT` | color from the table, alpha set to 0xFF |
| `BLITT_CHUNKY` without table, private bitmap | 0x00000000 |

After blending, the alpha of the *source* is in the destination: an opaque bitmap has become half-transparent. For a target that is read with its alpha later, use `CompositeTags()` or restore the alpha.

Overlapping copies inside one bitmap were correct in the one case tried, a shift of four pixels to the right. Which of these functions uses the graphics processing unit (GPU) is in [Acceleration](acceleration.md).

## Drawing Off-Screen Without Drawing Outside

A RastPort from `InitRastPort()` with your bitmap in `rp.BitMap` is enough for drawing, as long as every coordinate is inside. A text with an unknown width does not promise that. A layer clips everything, exactly as in a window: `RectFill(rp, -100, -100, 1000, 1000)` on a layer of 16 × 16 pixels changed only these.

Without a layer, do not even try it. Video memory (VRAM) and system memory behind the bitmap belong to others.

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

```text
plate 2010, text 89, other 205 pixels, depth 24
```

The 205 other pixels are the smoothed edges of the letters; the number depends on the font. The count compares exact 32-bit colors, so it needs a screen with 24 bits of color. On a 16-bit and on a planar screen all 2304 pixels are "other", because the stored colors are rounded.[^example]

The first version of this program printed `plate 0, text 0, other 2304` on a 24-bit screen, too. All pixels were 0xFFCFCFCF. The culprit was **`DeleteLayer()`**: it fills the area behind the removed layer with the background, here pen 0, and the finished picture is gone. The line with `LAYERS_NOBACKFILL` prevents it.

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

`SetAPen(&rp, 1)` in a bitmap without a friend draws 0x00000000: invisible on black, and transparent when blended. There is no palette behind the pen. Use `RPTAG_APenColor`. If you need a pen's color, read it from the screen with `GetRGB32()`.

### 3. The Color Stays

A program sets `SetRPAttrs(window->RPort, RPTAG_APenColor, …)`, and later a function assumes pen 1 without setting it. It draws in the old color, because color and pen share one state. Let each drawing function set what it uses. For own colors use a copy of the RastPort structure.

### 4. COMPLEMENT for a Selection Frame

A rubber band drawn with `COMPLEMENT` into a bitmap that is blended later becomes transparent, because the alpha byte is inverted together with the color. Use a separate overlay, or draw in an opaque color and restore from a copy.

### 5. Using the Requested Width

Neither the requested width nor `BMA_WIDTH` tells you the length of a row or the size of your picture. The row length comes from the lock, the size of the picture from your own variables or `BMA_ACTUALWIDTH`.

## Coming from 3.x or Linux

Most of 3.x still works as it did: the RastPort functions, `BltBitMap()` with minterms, fonts, layers, and planar bitmaps for icons and masks. What does not carry over is everything that knew the hardware:

- `bm->Planes[0]` and `bm->BytesPerRow` say nothing about a screen or window bitmap, and `BMA_FLAGS` is 0 for the bitmaps of a card.
- Write masks and color cycling need a palette, thus a CLUT screen.
- `BitMapScale()` works, but `CompositeTags()` replaces it.
- Blitter nodes and `OwnBlitter()` have no relation to the graphics card.

For the `p96…` functions of Picasso96 there are successors in graphics.library, for example `AllocBitMapTags()`, `LockBitMapTags()` and `WritePixelArray()`. The pixel format numbers of the RGB formats are the same as the old `RGBFB_` values.[^p96]

To a Linux programmer, a RastPort resembles a cairo context without a stack and without paths. Transparent drawing is not the default. Colors are 0xAARRGGBB as a number *and*, in an `A8R8G8B8` bitmap, in memory, because the machine is big-endian.

## What Is Not Known

- What happens when you draw outside a bitmap without a layer.
- The row lengths of RadeonHD and RadeonRX; the values here are of one emulated card, and [other drivers give others](framebuffers_and_vram.md#where-a-new-bitmap-goes).
- How `BLITA_Alpha` computes the alpha of the result when both alphas differ; only the values above were measured.

## References

- SDK 54.25: `graphics/gfx.h`, `graphics/rastport.h`, `graphics/rpattr.h`, `graphics/blitattr.h`, `graphics/layers.h`
- AutoDocs: `graphics.doc` (`AllocBitMapTagList`, `GetBitMapAttr`, `LockBitMapTagList`, `BltBitMapTagList`, `SetRPAttrsA`, `ReadPixelColor`, `WritePixelArray`), `layers.doc`

## See Also

- [Framebuffers and VRAM](framebuffers_and_vram.md)
- [Compositing](compositing.md)
- [Acceleration](acceleration.md)
- [Displays and Modes](displays_and_modes.md)

[^measured]: Pixel values in this article were read back on the emulated X5000 with graphics.library 54.226 and a screen of 1280 × 800 in 32-bit ARGB, where no other source is named.
[^versions]: `graphics.doc`, entries of the functions, and `graphics/gfx.h`. V54: `RectFillColor()`, `ReadPixelColor()`, `WritePixelArray()`, `BMA_ISRTG`, `BMA_BITSPERPIXEL` and `BMA_PIXELFORMAT`.
[^formats]: The color was written to the first pixel and the memory read through a lock, on the emulated X5000.
[^bits]: Bytes measured as in the table; the division into fields follows from the format names and agrees with these bytes.
[^palette]: Four pens drawn with `RectFill()` into both kinds of bitmap. That the friend passes on its palette is concluded from these numbers; the documentation does not say so.
[^colors]: The quotation on alpha is from `graphics.doc`. Everything else read back from the bitmap, or from the screen after composition.
[^blit]: `graphics.doc/BltBitMapTagList`; the cases in the last column and the blending results were tried on the emulated X5000.
[^example]: Output from the emulated X5000. The 16-bit screen was that of an emulated Sam460ex, the planar one that of an emulated Classic.
[^p96]: `graphics/gfx.h` and `libraries/Picasso96.h` compared.
