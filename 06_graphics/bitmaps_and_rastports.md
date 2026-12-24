[← Home](../README.md) · [Graphics](README.md)

# Bitmaps and RastPorts — Formats, Colors, Blits, Off-Screen Drawing

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE (graphics.library 54.x)

## Overview

A **bitmap** is a rectangle of pixels in memory: a screen, the contents of a window, a picture you loaded. A **RastPort** is the drawing tool that works on a bitmap. It knows the colors, the font, the drawing mode and the current position, and every call such as `RectFill()` or `Text()` takes one as its first argument. With these two objects a program draws in windows, prepares pictures off-screen and copies them to where they are needed. Both belong to graphics.library.

This article shows how to allocate a bitmap, how to draw into it with the right colors, how to copy it, and how the pixels lie in memory. You should know how to call a library through its interface ([Libraries and Interfaces](../03_exec/libraries_and_interfaces.md)) and have seen a window opened ([Intuition on OS 4](../08_gui/intuition_os4.md#basic-use)). Where a bitmap is stored and how to reach its pixels directly is the subject of [Framebuffers and VRAM](framebuffers_and_vram.md).

The functions are those of 1985: a `RastPort` with pens, drawing modes and a font. Behind them are bitmaps with 32 bits per pixel, on a card that knows no pens. So **two color systems live side by side**: the *pen*, a number that a palette translates into a color, and the color itself, 0xAARRGGBB with a byte each for alpha (opacity), red, green and blue. Each call belongs to one of the systems. If you mix them, you get no error message, only the wrong color.

Most calls for true color need graphics.library V54, which came with the Final Edition ([which release carries which V number](../00_overview/os_versions.md#milestones-for-developers)). `BltBitMapTags()` and the color tags of `SetRPAttrs()` are older (V51), and so is `AllocBitMapTags()` (V53.7).[^versions]

---

## Basic Use: Draw Off-Screen, Then Copy

A picture is prepared in a bitmap of its own and appears in the window with a single copy:

```c fragment
/* win is an open window; W and H are the size of the picture. */
struct BitMap *bm = IGraphics->AllocBitMapTags(W, H, 32,
    BMATags_Friend,      win->RPort->BitMap,    /* the same format as the screen */
    BMATags_Displayable, TRUE,
    TAG_DONE);

if (bm != NULL) {
    struct RastPort rp;
    IGraphics->InitRastPort(&rp);               /* default values */
    rp.BitMap = bm;                             /* draw into this bitmap */

    IGraphics->RectFillColor(&rp, 0, 0, W - 1, H - 1, 0xFF203040);   /* background */
    IGraphics->RectFillColor(&rp, 10, 10, 49, 29, 0xFFFFD000);       /* a yellow box */

    IGraphics->BltBitMapRastPort(bm, 0, 0, win->RPort, 20, 30, W, H, 0xC0);
    IGraphics->FreeBitMap(bm);
}
```

`InitRastPort()` prepares a RastPort without clipping, so every coordinate must lie inside the bitmap. The value 0xC0 is the *minterm* for a plain copy, a code from the days of the blitter. The [complete example](#complete-example) adds text and clipping.

---

## The Two Objects: BitMap and RastPort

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

These are the fields of the RastPort that programs read or set. For everything else use the functions, because colors and other new attributes are not in the old fields:

| Field | Meaning | Set with |
|---|---|---|
| `Layer` | Clipping region, `NULL` for none | comes with a window, or from `CreateUpfrontLayer()` |
| `BitMap` | Bitmap to draw into | assignment, for a RastPort of your own |
| `FgPen`, `BgPen` | Pen numbers | `SetAPen()`, `SetBPen()`, `SetRPAttrs()` |
| `DrawMode` | `JAM1`: foreground only; `JAM2`: background too; `COMPLEMENT`: invert | `SetDrMd()`, `SetRPAttrs()` |
| `cp_x`, `cp_y` | Position where text and lines start | `Move()` |
| `Font` | Current font | `SetFont()` |
| `FGColor`, `BGColor`, `OColor` | Colors 0xAARRGGBB; the header says "don't peek or poke directly!" | `SetRPAttrs()` |

`struct BitMap` still has the field `Planes[]`, which is meaningless for every bitmap of a graphics card. Ask with `GetBitMapAttr()` instead. `BMA_ISRTG` tells the two kinds apart:

| Bitmap | `BMA_ISRTG` | Lockable |
|---|---|---|
| `AllocBitMapTags()` with friend or format | 1 | yes |
| `AllocBitMap(64, 32, 4, BMF_CLEAR, NULL)`: no friend, 4 bits | 0, classic planar | no, the lock is `NULL` |

Where a bitmap is stored, when it moves and how to lock it is the subject of [Framebuffers and VRAM](framebuffers_and_vram.md).

---

## Allocating a Bitmap

`AllocBitMapTags(width, height, depth, …)` returns a bitmap, and tags say what kind. `FreeBitMap()` returns the memory and accepts `NULL`.

```c sdk=graphics/gfx.h
#define BMATags_Friend                     (TAG_USER+0)
#define BMATags_PixelFormat                (TAG_USER+2)
#define BMATags_Clear                      (TAG_USER+3)
#define BMATags_Displayable                (TAG_USER+4)
#define BMATags_UserPrivate                (TAG_USER+17)
```

`BMATags_Displayable` says that the bitmap may be put into the memory of the graphics card; the autodoc equates it with the old flag `BMF_DISPLAYABLE`. Hardware composition needs it, and a bitmap for a screen needs it. It is a permission, not a placement: where the bitmap really lies is in [Where a New Bitmap Goes](framebuffers_and_vram.md#where-a-new-bitmap-goes).

Which tags you need depends on who fills the bitmap and where it goes:

| Purpose | Tags |
|---|---|
| Copy to a window often | `BMATags_Friend`, window or screen bitmap, plus `BMATags_Displayable` |
| Fixed format, computed by the CPU | `BMATags_PixelFormat`, `BMATags_UserPrivate` |
| Old pen-based code | `PIXF_CLUT`, and a color table for each copy |

### What the Friend Does

The *friend* is an existing bitmap that the new one should resemble, so that copies between the two need no conversion. It is usually explained as a matter of speed. It also seems to pass on its **palette**, and that would be the reason why pens work in a bitmap with a friend and fail in one without. The friend supplies the format, and nothing else is shared: the new bitmap has its own memory, its content is independent of the friend, and it stays valid when the friend is freed. The palette is our conclusion; the colors are measured:[^palette]

| `SetAPen()`, then `RectFill()` | Friend: screen | Private ARGB, no friend |
|---|---|---|
| pen 0 | 0xFFCFCFCF | 0xFFAAAAAA |
| pen 1 | 0xFF000000 | 0x00000000 |
| pen 2 | 0xFFFFFFFF | 0x00000000 |
| pen 3 | 0xFF4A8ABD | 0x00000000 |

In a private bitmap, use colors only.

### What BMATags_Clear Does

`BMATags_Clear, TRUE` does not give zeros. "Clear" means "fill with **pen** 0", and what pen 0 looks like depends on the bitmap: 0xFFCFCFCF, the gray of the Workbench, in one with the screen as friend, 0xAAAAAAAA in a private one.[^measured] `BMATags_Clear` thus gives the same gray as pen 0 in a private bitmap, but with another alpha byte: 0xAAAAAAAA instead of 0xFFAAAAAA.

A new bitmap without `BMATags_Clear` holds whatever was in the memory before. Fill it yourself with `RectFillColor()`, then the value is known.

---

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

The two systems side by side, and what each does on the three kinds of bitmap measured above:

```mermaid
flowchart TD
    subgraph PEN["Pen system"]
        SP["SetAPen(), RPTAG_APen"]
        RD["ReadPixel(): pen number,<br/>-1 if the color belongs to none"]
    end
    subgraph COL["Color system"]
        SC["RPTAG_APenColor,<br/>RectFillColor()"]
        RC["ReadPixelColor(): 0xAARRGGBB"]
    end
    SP --> ST["One state in the RastPort:<br/>the last call wins"]
    SC --> ST
    ST --> T{"Bitmap"}
    T -- "ARGB, friend of the screen" --> A["Pen: color of that pen on the screen<br/>Color: stored as given, alpha included"]
    T -- "ARGB, private, no friend" --> B["Pen: 0x00000000, except pen 0<br/>Color: stored as given, alpha included"]
    T -- "CLUT" --> C["Pen: stored as the pen number<br/>Color: no effect, or its lowest byte as a pen"]
```

*A private bitmap has no palette, so pens fail there. A CLUT bitmap stores no colors, so colors fail there.*

### Text Writes Alpha

`Text()` with an anti-aliased font on a fully transparent bitmap, color 0xFFFF8000, leaves pixels like these:

| Mode | Some of the resulting pixels |
|---|---|
| `JAM1` | 0x00000000, 0x74743A00, 0xDDDD6F00, 0xFBFB7E00 |
| `JAM2`, back color 0xFF0000FF | 0xFF0000FF, 0xFF743A8A, 0xFFFB7E03 |

In the first row the color is already multiplied by the alpha value: 0x74 of 0xFF gives 0x74 and 0x3A. The text layer is in **premultiplied** form. `CompositeTags()` expects straight alpha and has [no flag for a premultiplied source](compositing.md#the-alpha-rules), so blending the layer with it multiplies twice and makes the edges dark. Draw the text directly onto the opaque target instead. With `JAM2` the result is opaque and has no such problem.

---

## Pixel Formats in Memory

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

---

## Copying and Blending

| Function | From | To | For |
|---|---|---|---|
| `BltBitMap()` | bitmap | bitmap | plain copy, no clipping |
| `BltBitMapRastPort()` | bitmap | RastPort | copy into a window |
| `BltBitMapTags()` | bitmap, RastPort or array | the same | conversion, masks, blending |
| `WritePixelArray()`, `ReadPixelArray()` | array | RastPort, and back | upload, download, from V54 |
| `CompositeTags()` | bitmap | bitmap | scaling, blending by the GPU |

### BltBitMapTags(): Source and Destination Types

`BLITA_SrcType` and `BLITA_DestType` say what the pointers in `BLITA_Source` and `BLITA_Dest` are:[^types]

| Type | Object | As destination |
|---|---|---|
| `BLITT_BITMAP`, the default | `struct BitMap *` | yes |
| `BLITT_RASTPORT` | `struct RastPort *` | yes |
| `BLITT_TEMPLATE` | 1-bit mask in memory | no |
| `BLITT_ALPHATEMPLATE` | 8-bit alpha mask in memory | no |
| `BLITT_CHUNKY` | array of 8-bit pen numbers | yes |
| `BLITT_RGB16`, `BLITT_RGB24`, `BLITT_ARGB32` | array of colors with 16, 24 or 32 bits | yes |

For arrays give the row length with `BLITA_SrcBytesPerRow` or `BLITA_DestBytesPerRow`.

### BltBitMapTags(): the Return Value

`BltBitMapTags()` (V51) can do nearly everything, but its return value follows none of the usual conventions:[^blit]

| Value | Meaning | Seen with |
|---|---|---|
| −1 | success | |
| 0 | failed | width or height missing, source missing |
| 1 to n | position of an unknown tag; nothing was drawn | unknown third tag returned 3 |

`if (BltBitMapTags(…))` treats an unknown tag as success, and `if (!error)` takes a failure for success. Compare with −1.

### Blending Changes the Alpha of the Target

Blending with `BltBitMapTags()` writes the alpha byte as well. Here an 8 × 8 source with 0x80FF0000 meets a destination with 0xFF0000FF:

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

### Shapes with a Mask: from BltMaskBitMapRastPort() to Alpha

A sprite, an icon or a brush is a rectangle of which only a shape should be drawn. Code from AmigaOS 3.x does that with a *mask*, one bit per pixel, and `BltMaskBitMapRastPort()`. The call still exists with its old description: a single bit plane as mask, and one of two minterms. On AmigaOS 4 there are three ways, and the newest is the simplest:[^mask]

| Way | Transparency lives in | Edges | Call |
|---|---|---|---|
| Alpha in the picture | the alpha byte of each pixel of a 32-bit source | soft, 256 steps | `BltBitMapTags()` with `BLITA_UseSrcAlpha`, or `CompositeTags()` |
| Separate 8-bit mask | an array of one byte per pixel | soft | `BltBitMapTags()` with `BLITA_AlphaMask`, or a `PIXF_ALPHA8` bitmap as `COMPTAG_SrcAlphaMask` |
| One-bit mask, as in 3.x | a bit plane | hard | `BltMaskBitMapRastPort()`, or `BltBitMapTags()` with `BLITA_MaskPlane` |

```c fragment
/* A sprite with alpha in its pixels, drawn into a window. */
int32 r = IGraphics->BltBitMapTags(
    BLITA_Source,      sprite,                  /* 32-bit bitmap, straight alpha */
    BLITA_Dest,        win->RPort,
    BLITA_DestType,    BLITT_RASTPORT,          /* clipped like every RastPort call */
    BLITA_DestX,       x,
    BLITA_DestY,       y,
    BLITA_Width,       w,
    BLITA_Height,      h,
    BLITA_UseSrcAlpha, TRUE,
    TAG_DONE);
if (r != -1) { /* failed, see the table of return values above */ }
```

What a port has to decide:

- **Keep the one-bit mask** if the graphics are planar or CLUT pictures with a mask plane and should stay that way. The old call was not tried here on a bitmap of a graphics card. Its autodoc asks for a mask with the dimensions of the source's planes, which says nothing for a bitmap that has no planes; if you keep it, test it with a source in video memory.
- **Convert once at load time** for everything else: make a 32-bit bitmap and set alpha to 0xFF where the mask bit is 1 and to 0x00 where it is 0. From then on one call draws the sprite, with the blending measured in the table above, and `CompositeTags()` can do it on the graphics chip. picture.datatype delivers pictures with alpha in this form already ([DataTypes](../11_libraries/datatypes.md)).
- `BLITA_AlphaMask`, `BLITA_UseSrcAlpha` and `BLITA_UseDestAlpha` (the autodoc misspells the last one) exclude one another, and `BLITA_MaskPlane` cannot be combined with any of them. Alpha blits ignore `BLITA_Minterm`. The row length that the driver wants for an alpha mask comes from `GetBoardBytesPerRow()`.
- A blit with a mask **from** the RastPort of a smart-refresh window does not work, says the autodoc. Keep sources in bitmaps of your own.
- Remember what blending does to the destination's alpha. Into a window it does not matter; into a bitmap that is blended again later, use `CompositeTags()`.

The fragment uses tags whose effect was measured for this article; the two mask tags were not tried.

---

## Clipping for Off-Screen Drawing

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

The line with `LAYERS_NOBACKFILL` is essential. Without it **`DeleteLayer()`** fills the area behind the removed layer with the background, here pen 0, and the finished picture is gone: the program then printed `plate 0, text 0, other 2304` on a 24-bit screen, too, and all pixels were 0xFFCFCFCF.

To show the label in a window: `BltBitMapRastPort(bm, 0, 0, window->RPort, x, y, 96, 24, 0xC0)`.

---

## When to Use What, and What Not

| Situation | Choice | Not |
|---|---|---|
| Some rectangles and texts in a window | draw directly into `window->RPort` | a bitmap in between: it costs memory and a copy |
| Picture that is redrawn often | off-screen bitmap with friend, one copy | many drawing calls in the visible window, which can flicker |
| Sprite or icon with a shape | 32-bit bitmap with alpha, `BLITA_UseSrcAlpha` or `CompositeTags()` | a one-bit mask for new graphics |
| Animation at the rate of the monitor | [Full Screen and Frame Loop](fullscreen_and_frame_loop.md) | a loop of drawing calls without a clock |
| Pixels computed by the CPU | array and `WritePixelArray()` | `WritePixelColor()` for each pixel |
| Scaling, transparency, many sprites | `CompositeTags()` | `BitMapScale()`; `BLITA_UseSrcAlpha`, which ran on the CPU where it was measured |
| A bitmap larger than the card accepts | tiles, or an array in memory | one huge bitmap: it ends up in [system memory](framebuffers_and_vram.md#where-a-new-bitmap-goes) |
| Load an image file | `picture.datatype`: [DataTypes](../11_libraries/datatypes.md) | a file parser of your own |

---

## Best Practices

1. Allocate with a friend whenever the bitmap will be copied to a window or screen.
2. Use colors, `RPTAG_APenColor` and `RectFillColor()`, and keep pens for screens with a palette.
3. Fill a new bitmap yourself; do not rely on its first content.
4. Set color, mode and font at the start of every drawing function.
5. Use a layer for every off-screen drawing whose size you do not control.
6. Compare the result of `BltBitMapTags()` with −1.
7. Ask for `BMA_PIXELFORMAT`, not for the depth.
8. Free in the reverse order: layer, layer info, bitmap.

---

## Pitfalls and Antipatterns

### 1. Expecting Zeros from BMATags_Clear

```c fragment
/* Wrong: the background is pen 0, opaque gray on a Workbench. */
bm = IGraphics->AllocBitMapTags(w, h, 32, BMATags_Friend, friend,
                                BMATags_Clear, TRUE, TAG_DONE);
```

```c fragment
/* Right. */
bm = IGraphics->AllocBitMapTags(w, h, 32, BMATags_Friend, friend, TAG_DONE);
IGraphics->RectFillColor(&rp, 0, 0, w - 1, h - 1, 0x00000000);
```

### 2. Pens in a Private Bitmap

```c fragment
/* Wrong: no friend, so pen 1 is 0x00000000. */
bm = IGraphics->AllocBitMapTags(w, h, 32, BMATags_PixelFormat, PIXF_A8R8G8B8,
                                BMATags_UserPrivate, TRUE, TAG_DONE);
rp.BitMap = bm;
IGraphics->SetAPen(&rp, 1);
IGraphics->RectFill(&rp, 0, 0, 9, 9);
```

```c fragment
/* Right. */
IGraphics->SetRPAttrs(&rp, RPTAG_APenColor, 0xFF000000, TAG_DONE);
IGraphics->RectFill(&rp, 0, 0, 9, 9);
```

`SetAPen(&rp, 1)` in a bitmap without a friend draws 0x00000000: invisible on black, and transparent when blended. There is no palette behind the pen. Use `RPTAG_APenColor`. If you need a pen's color, read it from the screen with `GetRGB32()`.

### 3. The Leftover Color

A program sets `SetRPAttrs(window->RPort, RPTAG_APenColor, …)`, and later a function assumes pen 1 without setting it. It draws in the old color, because color and pen share one state. Let each drawing function set what it uses. For own colors use a copy of the RastPort structure:

```c fragment
struct RastPort own = *win->RPort;        /* same bitmap, same clipping */
IGraphics->SetRPAttrs(&own, RPTAG_APenColor, 0xFFFF8000, TAG_DONE);
IGraphics->RectFill(&own, 0, 0, 9, 9);   /* win->RPort keeps its color */
```

### 4. COMPLEMENT on a Bitmap with Alpha

A rubber band drawn with `COMPLEMENT` into a bitmap that is blended later becomes transparent, because the alpha byte is inverted together with the color. Use a separate overlay, or draw in an opaque color and restore from a copy.

### 5. Computing with the Requested Width

Neither the requested width nor `BMA_WIDTH` tells you the length of a row or the size of your picture. The row length comes from the lock, the size of the picture from your own variables or `BMA_ACTUALWIDTH`.

### 6. The Success That Was a Failure

```c fragment
/* Wrong: 0 means failed, and a tag that this version does not know gives a
   positive number. Nothing was drawn, yet the test is "true". */
if (IGraphics->BltBitMapTags(BLITA_Source, bm, BLITA_Dest, dest,
                             BLITA_Width, w, BLITA_Height, h, TAG_DONE))
    show_result();
```

```c fragment
/* Right. */
if (IGraphics->BltBitMapTags(BLITA_Source, bm, BLITA_Dest, dest,
                             BLITA_Width, w, BLITA_Height, h, TAG_DONE) == -1)
    show_result();
```

---

## Compared with AmigaOS 3.x

Most of 3.x still works as it did: the RastPort functions, `BltBitMap()` with minterms, fonts, layers, and planar bitmaps for icons and masks. What does not carry over is everything that knew the hardware:

- `bm->Planes[0]` and `bm->BytesPerRow` say nothing about a screen or window bitmap, and `BMA_FLAGS` is 0 for the bitmaps of a card.
- Write masks and color cycling need a palette, thus a CLUT screen.
- `BitMapScale()` works, but `CompositeTags()` replaces it.
- `BltMaskBitMapRastPort()` exists, but shapes are better drawn with alpha: [Shapes with a Mask](#shapes-with-a-mask-from-bltmaskbitmaprastport-to-alpha).
- Sources written for CyberGraphX need other calls and can collide with names of graphics.library: the table of old and new calls in [Choosing the Right API](../15_references/api_selection.md#graphicslibrary-picasso96-cybergraphx).
- Blitter nodes and `OwnBlitter()` have no relation to the graphics card.

For the `p96…` functions of Picasso96 there are successors in graphics.library, for example `AllocBitMapTags()`, `LockBitMapTags()` and `WritePixelArray()`. The pixel format numbers of the RGB formats are the same as the old `RGBFB_` values.[^p96]

---

## Compared with Other Systems

| AmigaOS 4 | Windows GDI | Cairo (Linux) | Core Graphics (macOS) |
|---|---|---|---|
| `struct RastPort` | device context (`HDC`) | `cairo_t` | `CGContext` |
| `struct BitMap` | `HBITMAP` | `cairo_surface_t` | bitmap context, `CGImage` |
| `BMATags_Friend` | `CreateCompatibleBitmap()` | `cairo_surface_create_similar()` | `CGLayer` |
| `RPTAG_APenColor` | selected brush or pen object | `cairo_set_source_rgba()` | fill color |
| `Layer` | clipping region | `cairo_clip()` | clipping path |
| `BltBitMapRastPort()` | `BitBlt()` | `cairo_paint()` with a surface as source | `CGContextDrawImage()` |

The comparison ends at the drawing model.[^others] A RastPort resembles a cairo context without a stack and without paths. Transparent drawing is not the default. Colors are 0xAARRGGBB as a number *and*, in an `A8R8G8B8` bitmap, in memory, because the machine is big-endian.

---

## FAQ

**Why is the depth of my 32-bit bitmap 24?** Alpha does not count as color. `BMA_BITSPERPIXEL` gives 32, see [Pixel Formats in Memory](#pixel-formats-in-memory).

**Does `RectFillColor()` with alpha 0x80 draw a transparent rectangle?** No, it stores the alpha. Blending is the work of [`CompositeTags()`](compositing.md).

**Can I keep the address of the pixels?** Only for a `BMATags_UserPrivate` bitmap. For all others lock first: [Locking](framebuffers_and_vram.md#locking).

---

## What Is Not Known

- What happens when you draw outside a bitmap without a layer.
- The row lengths of RadeonHD and RadeonRX; the values here are of one emulated card, and [other drivers give others](framebuffers_and_vram.md#where-a-new-bitmap-goes).
- How `BLITA_Alpha` computes the alpha of the result when both alphas differ; only the values above were measured.

---

## References

- SDK 54.25: `graphics/gfx.h`, `graphics/rastport.h`, `graphics/rpattr.h`, `graphics/blitattr.h`, `graphics/layers.h`
- AutoDocs: `graphics.doc` (`AllocBitMapTagList`, `GetBitMapAttr`, `LockBitMapTagList`, `BltBitMapTagList`, `SetRPAttrsA`, `ReadPixelColor`, `WritePixelArray`), `layers.doc`

## See Also

- [Framebuffers and VRAM](framebuffers_and_vram.md)
- [Compositing](compositing.md)
- [Acceleration](acceleration.md)
- [Displays and Modes](displays_and_modes.md)
- [Full Screen and Frame Loop](fullscreen_and_frame_loop.md) — the off-screen bitmap in a game loop
- [Graphics Evolution](graphics_evolution.md) — which generation of calls to use

[^mask]: `graphics.doc/BltMaskBitMapRastPort`, unchanged from 3.x, and `graphics.doc/BltBitMapTagList` with its notes, from which the exclusions, the remark on minterms and the smart-refresh limit are taken; `graphics/blitattr.h`; `graphics/composite.h` for `COMPTAG_SrcAlphaMask`. The advice to convert is ours.
[^measured]: Pixel values in this article were read back on the emulated X5000 with graphics.library 54.226 and a screen of 1280 × 800 in 32-bit ARGB, where no other source is named.
[^versions]: `graphics.doc`, entries of the functions, and `graphics/gfx.h`. V54: `RectFillColor()`, `ReadPixelColor()`, `WritePixelArray()`, `BMA_ISRTG`, `BMA_BITSPERPIXEL` and `BMA_PIXELFORMAT`.
[^formats]: The color was written to the first pixel and the memory read through a lock, on the emulated X5000.
[^bits]: Bytes measured as in the table; the division into fields follows from the format names and agrees with these bytes.
[^types]: `graphics/blitattr.h`. The tests in this article used bitmaps, ARGB arrays and chunky arrays.
[^palette]: Four pens drawn with `RectFill()` into both kinds of bitmap. That the friend passes on its palette is concluded from these numbers; the documentation does not say so.
[^colors]: The quotation on alpha is from `graphics.doc`. Everything else read back from the bitmap, or from the screen after composition.
[^blit]: `graphics.doc/BltBitMapTagList`; the cases in the last column and the blending results were tried on the emulated X5000.
[^example]: Output from the emulated X5000. The 16-bit screen was that of an emulated Sam460ex, the planar one that of an emulated Classic.
[^p96]: `graphics/gfx.h` and `libraries/Picasso96.h` compared.
[^others]: Windows: Microsoft, [device contexts](https://learn.microsoft.com/en-us/windows/win32/gdi/about-device-contexts), [graphic objects](https://learn.microsoft.com/en-us/windows/win32/gdi/graphic-objects), [clipping regions](https://learn.microsoft.com/en-us/windows/win32/gdi/clipping-regions), [`CreateCompatibleBitmap()`](https://learn.microsoft.com/en-us/windows/win32/api/wingdi/nf-wingdi-createcompatiblebitmap), [`BitBlt()`](https://learn.microsoft.com/en-us/windows/win32/api/wingdi/nf-wingdi-bitblt). Cairo manual: [`cairo_t`](https://www.cairographics.org/manual/cairo-cairo-t.html), [`cairo_surface_t`](https://www.cairographics.org/manual/cairo-cairo-surface-t.html). macOS: Apple, [Quartz 2D Programming Guide](https://developer.apple.com/library/archive/documentation/GraphicsImaging/Conceptual/drawingwithquartz2d/dq_overview/dq_overview.html), chapters on contexts, paths, images and `CGLayer`.
