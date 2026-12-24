[← Home](../README.md) · [3D Graphics](README.md)

# Warp3D — Contexts, Hardware Lock, Vertex Arrays, Textures

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE, SDK 54.25; Warp3D.library 53.27, API level V5; Permedia 2, Voodoo 3/4/5, Radeon R100 and R200

## Overview

Warp3D is the 3D library of AmigaOS for the older graphics cards: Permedia 2, Voodoo 3 to 5, and the first Radeon generations up to the R200. A program gives it triangles, and the card fills them with color, texture, fog, blending and a depth test. This is a *fixed-function* API: the card has a set of built-in operations, and you switch them on and off.

It is the lowest layer of 3D on these cards. **There are no matrices, no lights and no clipping against a view volume.** Look for the camera, and you will not find one. You pass triangles whose corners are already in pixels. Everything that turns a model into those pixels is your job, on the CPU, or that of [MiniGL](minigl.md), which is built on Warp3D and offers a subset of OpenGL.

So most new programs should start with MiniGL. Use Warp3D itself for sprites and effects in screen coordinates, for a renderer that does its own mathematics, or to maintain a program that uses it already.

Four things carry the whole API:

- a **context** (`W3D_Context`), which ties a driver to a bitmap and holds the state;
- **textures** (`W3D_Texture`), images that are put on triangles;
- **array pointers**, which say where the *vertices* are, the corners of the triangles;
- the **hardware lock**, inside which drawing happens.

The API belongs to the older cards. From Southern Islands on, use [Warp3D Nova](warp3d_nova.md) or [OpenGL ES 2](opengl_es2.md); the [3D overview](3d_overview.md) helps with the choice. You should know bitmaps and screens, see [Bitmaps and RastPorts](../06_graphics/bitmaps_and_rastports.md).

---

## Basic Use

One frame, reduced to the calls that matter:

```c fragment
/* Excerpt: ctx is a context, tri an array of three vertices */
IWarp3D->W3D_VertexPointer(ctx, &tri[0].x, sizeof(tri[0]), W3D_VERTEX_F_F_F, 0);
IWarp3D->W3D_ColorPointer(ctx, &tri[0].r, sizeof(tri[0]),
                          W3D_COLOR_FLOAT, W3D_CMODE_RGBA, 0);

if (IWarp3D->W3D_LockHardware(ctx) == W3D_SUCCESS) {
    IWarp3D->W3D_DrawArray(ctx, W3D_PRIMITIVE_TRIANGLES, 0, 3);
    IWarp3D->W3D_UnLockHardware(ctx);
}
IWarp3D->W3D_FlushFrame(ctx);
```

The pointers tell Warp3D where position and color of the first vertex are and how far it is to the next one. Between lock and unlock the card belongs to the program. The [complete program](#complete-example-one-triangle) adds the library, the bitmap, the context, the depth buffer and the cleanup.

---

## How a Call Reaches the Card

```mermaid
graph TD
    APP["Application or MiniGL"] -->|"IWarp3D methods"| W["Warp3D.library"]
    W -->|"hardware driver"| HW["Warp3D/HWdrivers/W3D_R200.library"]
    W -->|"graphics system driver"| GFX["Warp3D/GFXdrivers/W3D_Picasso96.library"]
    GFX --> G["graphics.library, ATIRadeon.chip"]
    HW -->|"command packets"| G
    HW -->|"surface registers"| CARD["Graphics card"]
    G -->|"command FIFO, registers"| CARD
    HW --> VRAM["Textures and depth buffer in video memory"]
```

The front end selects one **hardware driver** for each context, a library of its own in `LIBS:Warp3D/HWdrivers/`. Only Warp3D uses its interface, of type `W3DHWIFace`; the context keeps the pointer in `DriverIFace`. A second driver class in `LIBS:Warp3D/GFXdrivers/` connects Warp3D to the graphics system, so that both agree about bitmaps and video memory. The [3D overview](3d_overview.md#what-comes-with-amigaos-and-what-does-not) lists the drivers.

The 2D driver keeps working on the same card. Both sides feed one graphics processing unit (GPU), and that is why drawing needs the lock described below. On the R200 they even share the last step: there is no command ring, and the packets of a MiniGL game reached the card through a copy loop in ATIRadeon.chip that fills the [command FIFO](../06_graphics/graphics_drivers.md#how-the-driver-talks-to-the-chip). W3D_R200 itself writes the surface registers around texture uploads.[^drivers]

---

## From AmigaOS 3.x to 4: Calling and API Levels

Warp3D was written in 1998 for Classic Amigas ([history](3d_overview.md#why-there-are-two-generations)), and it shows. Structures are packed to 2-byte alignment, as a 68k compiler would lay them out; the header forces this with `#pragma pack(2)` on PowerPC, so do not copy the declarations into your own header without the pragma. `W3D_Bool` is a `short`, not a `BOOL`. Errors are returned as `uint32` codes, and functions that create something take a pointer to such a code.

What changed is the calling method. The functions are methods of `struct Warp3DIFace`, reached through the `"main"` interface version 1. The names keep their prefix, so a call reads `IWarp3D->W3D_SetState(...)`.[^header]

The API grew in levels, and the autodocs mark each function with the level that introduced it. All of them are present in the library that ships with AmigaOS 4:

| Level | Added |
|---|---|
| V1 | context, state, textures, single primitives (`W3D_DrawTriangle()`, fans, strips), depth and stencil buffers |
| V2 | driver enumeration: `W3D_GetDrivers()`, `W3D_QueryDriver()`, `W3D_RequestMode()` |
| V3 | `W3D_BestModeID()` |
| V4 (2001, before AmigaOS 4) | vertex arrays: `W3D_VertexPointer()`, `W3D_ColorPointer()`, `W3D_TexCoordPointer()`, `W3D_DrawArray()`, `W3D_DrawElements()` |
| V5 | multitexturing: `W3D_SetTextureBlend()`; `W3D_InterleavedArray()`, `W3D_ClearBuffers()`, fog coordinates, working stencil buffers |

New code should use the V4 and V5 functions. The single-primitive calls cannot use more than one texture, because `W3D_Vertex` has room for one set of texture coordinates only.

---

## The Context

`W3D_CreateContext()` needs three tags:

| Tag | Required | Meaning |
|---|---|---|
| `W3D_CC_BITMAP` | yes | the bitmap to draw into; must be in video memory for a hardware driver, and must never be a directly visible one |
| `W3D_CC_YOFFSET` | yes | first line of the drawing area in the bitmap; the way to do several buffers in one tall bitmap |
| `W3D_CC_DRIVERTYPE` | yes | `W3D_DRIVER_BEST`, `W3D_DRIVER_3DHW` or `W3D_DRIVER_CPU` |
| `W3D_CC_MODEID` | for screens | selects the card; may be left out in windowed mode, but give it anyway, since it removes the guess |
| `W3D_CC_GLOBALTEXENV` | no | one texture environment for all textures, as in OpenGL |
| `W3D_CC_FAST` | no | Warp3D may modify the vertex structures you pass |
| `W3D_CC_INDIRECT` | no | queue drawing; deprecated, the array functions ignore it |

Failure returns NULL and one of `W3D_ILLEGALINPUT` (a tag is missing), `W3D_NOMEMORY`, `W3D_NODRIVER`, `W3D_UNSUPPORTEDFMT` or `W3D_ILLEGALBITMAP`. Do not copy the example in the autodoc: its tag list lacks `TAG_DONE` at the end.[^context]

The structure is public, but nearly all of it is private to the drivers. Reading the description of the target is safe:

```c sdk=warp3d/warp3d.h
	uint32 format;              /* bitmap format (see below) */
	int    bprow;               /* bytes per row */
	int    width;               /* bitmap width */
	int    height;              /* bitmap height */
	int    depth;               /* bitmap depth */
	void        *drawmem;             /* base address for drawing operations */
```

### State

`W3D_SetState()` switches a feature on or off with `W3D_ENABLE` and `W3D_DISABLE` (values 1 and 2, not TRUE and FALSE). How the feature behaves is set by functions of its own, such as `W3D_SetBlendMode()`, `W3D_SetZCompareMode()`, `W3D_SetFogParams()` and `W3D_SetAlphaMode()`.

| State | Effect | Parameters come from |
|---|---|---|
| `W3D_GOURAUD` | interpolate vertex colors; otherwise flat | `W3D_ColorPointer()` or `W3D_SetCurrentColor()` |
| `W3D_ZBUFFER`, `W3D_ZBUFFERUPDATE` | depth test, depth write | `W3D_AllocZBuffer()`, `W3D_SetZCompareMode()` |
| `W3D_BLENDING` | alpha blending | `W3D_SetBlendMode()` |
| `W3D_TEXMAPPING`, `W3D_PERSPECTIVE` | texturing, perspective correction | `W3D_BindTexture()`, the `w` coordinate |
| `W3D_MULTITEXTURE` | several texture units; implies the global texture environment | `W3D_SetTextureBlend()` |
| `W3D_FOGGING`, `W3D_FOG_COORD` | fog, with its own coordinate array | `W3D_SetFogParams()`, `W3D_FogCoordPointer()` |
| `W3D_CULLFACE` | drop back faces | `W3D_SetFrontFace()` |

`W3D_SetState()` can return `W3D_UNSUPPORTEDSTATE`. Ask before you depend on something: `W3D_Query(context, W3D_Q_..., format)` returns `W3D_FULLY_SUPPORTED`, `W3D_PARTIALLY_SUPPORTED` or `W3D_NOT_SUPPORTED`, and plain numbers for the size queries such as `W3D_Q_MAXTEXWIDTH` and `W3D_Q_NUM_TMU`.

Beware of a small number. The value `W3D_NOT_SUPPORTED` is 5, and a size query can return it, too: for the Voodoo 3 driver and the format `W3D_FMT_A8R8G8B8`, `W3D_QueryDriver()` gives 5 as the maximum texture width and as the number of texture units. Check the format before you believe it.[^query]

---

## Drawing a Frame

```mermaid
sequenceDiagram
    participant A as Application
    participant W as Warp3D driver
    participant G as Graphics card
    A->>A: transform vertices, load textures
    A->>W: W3D_LockHardware()
    alt W3D_NOTVISIBLE
        W-->>A: no lock
        A->>A: skip the frame, do not unlock
    else W3D_SUCCESS
        W-->>A: locked
        activate W
        Note over A,G: system may be frozen: no DOS calls, no waiting
        A->>W: W3D_ClearBuffers()
        loop for each batch
            A->>W: W3D_BindTexture(), pointers
            A->>W: W3D_DrawArray() or W3D_DrawElements()
            W->>G: commands
        end
        A->>W: W3D_UnLockHardware()
        deactivate W
        A->>W: W3D_FlushFrame()
        A->>A: copy the back buffer to the window
    end
```

The bar in the diagram is the time under the lock; everything that can be done outside it stands outside.

### The Hardware Lock

Drawing and clearing need `W3D_LockHardware()`. It fixes the bitmap in video memory and gives the task exclusive access to the drawing engine. The documentation is blunt about the price: depending on the driver, the function may forbid multitasking or even disable interrupts, and the system is frozen in the locked state. So transform vertices, load files and allocate memory before the lock, and make no DOS call, no `printf()` and no wait inside it. A crash there can take the machine with it; the autodoc of `W3D_DrawElements()` warns that the requester for an access violation may freeze the machine entirely in that state.

Check the return value as well. `W3D_NOTVISIBLE` means that the bitmap is not in video memory at the moment. You do not hold the lock then: skip the frame, and do not call unlock.

### The End of a Frame

Every application must call `W3D_FlushFrame()` once for every finished frame. `W3D_WaitIdle()` waits for the card; you need it only when the CPU reads the result or the depth buffer.[^frame]

### Showing the Picture

The context draws into an invisible bitmap. For a window, copy it with `BltBitMapRastPort()` from the back buffer into the window's `RastPort`, once per frame; the same works for a borderless window on a screen of your own.

A screen can also have buffers of its own, which are exchanged without a copy. The calls belong to intuition.library, not to Warp3D: `AllocScreenBuffer()` creates a second buffer for the screen, and `ChangeScreenBuffer()` makes it the visible one. After each exchange, `W3D_SetDrawRegion()` with the bitmap of the buffer that is now hidden tells Warp3D where to draw; its autodoc names multibuffering as one of its two purposes. Whether these screen calls are still the right tool on a graphics card, and how the exchange is tied to the vertical blank, is described in [Full Screen and Frame Loop](../06_graphics/fullscreen_and_frame_loop.md). The example below draws off-screen only.[^show]

---

## Vertices

### The Classic Structure

```c sdk=warp3d/warp3d.h
	W3D_Float x, y;             /* window coordinates */
	W3D_Double z;               /* z coordinate. Double precision for 32bit
	W3D_Float w;                /* w coordinate. */
	W3D_Float u, v, tex3d;      /* u/v coordinates, and an additional for 3d
	W3D_Color    color;         /* vertex color */
	W3D_ColorRGB spec;          /* specular lighting color */
```

`x` and `y` are pixels in the drawing area with the origin at the top left. `u` and `v` count **texels**, 0 to the texture width, unless an array is declared normalized.

`z` lies in the range 0.0 to 1.0. With the usual compare mode `W3D_Z_LESS` a smaller value wins, so 0.0 is near and 1.0 is far. Clear the depth buffer to 1.0 explicitly: a NULL pointer as clear value means 0.0, and presumably no pixel can then pass `W3D_Z_LESS`.

The field `w` feeds perspective correction and fog. The fog description places 1.0 at the front plane and 0.0 at the back plane, so it seems to behave as the reciprocal of the clip-space w.[^vertex]

### Separate and Interleaved Arrays

V4 replaces structures by pointers with a byte stride, much like OpenGL 1.1. Three functions describe position, color and texture coordinates; they may point into the same array of your own structure. Offsets are free, there is no array size, and **nothing checks bounds**.

`W3D_TexCoordPointer()` is unusual: it takes the address of `u` and two byte offsets, from `u` to `v` and from `u` to `w`. For `W3D_Vertex` these are 4 and -4, since `w` stands in front of `u`.

With `W3D_Vertex` as the element of the array, the three pointers and the two offsets land here:

<img src="assets/w3d_vertex_layout.svg" width="980" alt="The 64 bytes of W3D_Vertex: x at 0, y at 4, the double z at 8, w at 16, u at 20, v at 24, tex3d at 28, the color r, g, b, a from 32, the specular color from 48 and l at 60. W3D_VertexPointer points to x, W3D_ColorPointer to the color, W3D_TexCoordPointer to u, with v 4 bytes behind and w 4 bytes in front of it.">

*`z` is the only double, which is why `w` begins at 16 and not at 12. For a structure of your own the same three calls apply, with your offsets and your stride.*[^vtxlayout]

V5 adds `W3D_InterleavedArray()`: one pointer, one bit mask. The order of the fields in memory is fixed, whatever order you list the flags in: position, fog, color, secondary color, texture coordinate sets of three floats each. It is the recommended form, since the driver can optimize it. It also invalidates every pointer set before; the two styles must not be mixed for one draw.[^v5]

The following unit draws indexed, textured triangles from an interleaved array:

```c
/* w3d_textured.c: texture upload and an indexed draw call. */
#include <exec/exec.h>
#include <warp3d/warp3d.h>
#include <interfaces/warp3d.h>

extern struct Warp3DIFace *IWarp3D;

struct tvertex {                 /* the order is dictated by the format flags */
    float x, y, z;
    uint32 rgba;                 /* 0xRRGGBBAA */
    float u, v, w;               /* 0.0 .. 1.0, see the flag below */
};

#define TFORMAT (W3D_VFORMAT_PACK_COLOR | W3D_VFORMAT_TCOORD_0)

/* pixels: width * height ARGB values.  They must stay allocated until the
   texture is freed: Warp3D uploads again from them after an eviction. */
W3D_Texture *make_texture(W3D_Context *ctx, uint32 *pixels,
                          uint32 width, uint32 height, uint32 *err)
{
    W3D_Texture *tex;

    tex = IWarp3D->W3D_AllocTexObjTags(ctx, err,
              W3D_ATO_IMAGE, pixels,
              W3D_ATO_FORMAT, W3D_A8R8G8B8,
              W3D_ATO_WIDTH, width,          /* powers of two only */
              W3D_ATO_HEIGHT, height,
              TAG_DONE);
    if (tex != NULL) {
        IWarp3D->W3D_SetFilter(ctx, tex, W3D_LINEAR, W3D_LINEAR);
        IWarp3D->W3D_SetWrapMode(ctx, tex, W3D_REPEAT, W3D_REPEAT, NULL);
    }
    return tex;
}

/* The caller holds the hardware lock. */
uint32 draw_textured(W3D_Context *ctx, W3D_Texture *tex,
                     struct tvertex *vertices, uint16 *indices, uint32 count)
{
    uint32 err;

    IWarp3D->W3D_SetState(ctx, W3D_AUTOTEXMANAGEMENT, W3D_ENABLE);
    IWarp3D->W3D_SetState(ctx, W3D_TEXMAPPING, W3D_ENABLE);
    IWarp3D->W3D_SetState(ctx, W3D_PERSPECTIVE, W3D_ENABLE);
    IWarp3D->W3D_SetState(ctx, W3D_GOURAUD, W3D_ENABLE);

    /* Program stage 0 explicitly; W3D_SetTexEnv() alone is not enough for the
       array functions with W3D_R200 53.30.  One-texture cards take the else. */
    if (IWarp3D->W3D_SetState(ctx, W3D_MULTITEXTURE, W3D_ENABLE) == W3D_SUCCESS)
        err = IWarp3D->W3D_SetTextureBlendTags(ctx,
                  W3D_BLEND_STAGE, 0, W3D_ENV_MODE, W3D_MODULATE,
                  W3D_BLEND_STAGE, 1, W3D_ENV_MODE, W3D_OFF,
                  TAG_DONE);
    else
        err = IWarp3D->W3D_SetTexEnv(ctx, tex, W3D_MODULATE, NULL);

    if (err == W3D_SUCCESS)
        err = IWarp3D->W3D_BindTexture(ctx, 0, tex);
    if (err == W3D_SUCCESS)
        err = IWarp3D->W3D_InterleavedArray(ctx, vertices,
                  sizeof(struct tvertex), TFORMAT, W3D_TEXCOORD_NORMALIZED);
    if (err == W3D_SUCCESS)
        err = IWarp3D->W3D_DrawElements(ctx, W3D_PRIMITIVE_TRIANGLES,
                  W3D_INDEX_UWORD, count, indices);

    IWarp3D->W3D_BindTexture(ctx, 0, NULL);  /* never leave a dying texture bound */
    return err;
}
```

> [!WARNING]
> **A texture can be missing without any error.** With W3D_R200 53.30, `W3D_SetTexEnv()` followed by `W3D_DrawElements()` drew the plain vertex color, and every call returned `W3D_SUCCESS`. The texture appeared once the blend stages had been set as above, and also after one call of `W3D_DrawTriangle()` with the same texture. This was seen on an emulated card; whether the driver or the emulation is at fault is not known. Setting the stages explicitly is correct in both cases.[^texture]

### Batching

Every draw call costs CPU time in Warp3D and in the driver, and it adds up quickly. On an emulated R200, each draw call of GLQuake costs about 3,000 instructions, and a frame has hundreds of them; W3D_R200 and Warp3D.library took more than 40 percent of all instructions.[^batch] Collect triangles that share texture and state and draw them with one `W3D_DrawElements()`.

---

## Textures

`W3D_AllocTexObj()` describes an image, it does not necessarily copy it. The image, its format, width and height are mandatory, and both sides must be powers of two. The pointer you pass is considered locked until `W3D_FreeTexObj()` or `W3D_UpdateTexImage()`.

### Mipmaps

*Mipmaps* are smaller copies of a texture for distant triangles. `W3D_ATO_MIPMAP` is a bit mask of the levels that Warp3D is to generate, with bit 0 standing for level 1, so bit n is level n+1. The other levels come from `W3D_ATO_MIPMAPPTRS`, a NULL-terminated array. Zero means that you supply all of them. Compressed formats cannot be generated. The autodoc also says "bit n to level n-1" in the same paragraph, but its worked example settles it: for a 128x128 texture with levels 3 and 5 supplied, the mask is 0x6B, which has exactly bits 2 and 4 clear.

### Textures in Video Memory

With `W3D_AUTOTEXMANAGEMENT`, Warp3D uploads on demand and evicts the least recently used texture. Without it, you call `W3D_UploadTexture()` and `W3D_ReleaseTexture()` yourself, and a draw call fails with `W3D_TEXNOTRESIDENT`. Allocate the depth buffer **before** textures go to the card; otherwise video memory can be too fragmented for it.

A texture therefore changes between two states for as long as it exists, and in both of them Warp3D holds the pointer to your image:

```mermaid
stateDiagram-v2
    Described: described, image in your memory
    Resident: copy in video memory
    [*] --> Described: W3D_AllocTexObj()
    Described --> Resident: used in a draw call, or W3D_UploadTexture()
    Resident --> Described: evicted as least recently used, or W3D_ReleaseTexture()
    Described --> [*]: W3D_FreeTexObj()
    Resident --> [*]: W3D_FreeTexObj()
    note right of Resident: each upload reads your image again
```

*The transitions without a function name happen only with automatic texture management. [Pitfall 2](#2-the-vanished-image-freeing-it-after-creating-the-texture) is an image that was freed while its texture lived on.*

### Formats

`W3D_GetTexFmtInfo()` returns a mask: `W3D_TEXFMT_SUPPORTED` alone means that the driver converts, `W3D_TEXFMT_FAST` that the card reads the format directly. Your data stays in normal big-endian order; W3D_R200, for example, copies textures into video memory through a byte-swapping window of the card.[^textures]

### Multitexturing

One texture unit applies a texture with `W3D_SetTexEnv()`: `W3D_REPLACE`, `W3D_DECAL`, `W3D_MODULATE` or `W3D_BLEND`. With `W3D_MULTITEXTURE` enabled, `W3D_SetTextureBlend()` programs a chain of stages instead. Its autodoc contains little more than a request that somebody write a better one. The real description is a separate paper in the Warp3D SDK, and in short it says this:

```mermaid
graph LR
    D["Vertex color"] --> S0["Stage 0: f(A, B, C)"]
    T0["Texture 0"] --> S0
    S0 -->|"previous"| S1["Stage 1: f(A, B, C)"]
    T1["Texture 1"] --> S1
    S1 --> F["Alpha test, fog, blending"]
```

There are two ways to program a stage. The **combined model** sets one `W3D_ENV_MODE` for each stage, and every driver with multitexturing has it. The **separate model** sets three arguments (`W3D_COLOR_ARG_A` and so on) and a function (`W3D_COLOR_COMBINE`) for color and for alpha. `W3D_Q_ENV_COMBINE` tells whether it exists; Voodoo 3 lacks it.

`W3D_BLEND_STAGE` must be the first tag, and all following tags belong to that stage until the next `W3D_BLEND_STAGE`. The default setup is undefined, so set all stages you use, and switch the next one off with `W3D_ENV_MODE, W3D_OFF`. Binding a NULL texture does not switch a stage off. The driver may validate late; a call with a NULL tag list validates the complete state and returns the real result.

```c fragment
/* light map: texture 0 times texture 1; not a complete program */
IWarp3D->W3D_SetState(ctx, W3D_TEXMAPPING, W3D_ENABLE);
IWarp3D->W3D_SetState(ctx, W3D_MULTITEXTURE, W3D_ENABLE);
IWarp3D->W3D_SetTextureBlendTags(ctx,
    W3D_BLEND_STAGE, 0, W3D_ENV_MODE, W3D_REPLACE,
    W3D_BLEND_STAGE, 1, W3D_ENV_MODE, W3D_MODULATE,
    W3D_BLEND_STAGE, 2, W3D_ENV_MODE, W3D_OFF,
    TAG_DONE);
if (IWarp3D->W3D_SetTextureBlend(ctx, NULL) != W3D_SUCCESS)
    fall_back_to_two_passes();
```

Both states are needed: `W3D_MULTITEXTURE` has no effect without `W3D_TEXMAPPING`. Ask for `W3D_Q_NUM_TMU` and `W3D_Q_NUM_BLEND` first, and leave out the last `W3D_OFF` stage if the card has only two. The emulated R200 reports three of each.

If you read the paper, trust the header for the names. The paper writes `W3D_COMBINE_DISABLE`, `W3D_VFORMAT_COLOR_PACK` and `W3D_FOG`; the header has `W3D_COMBINE_DISABLED`, `W3D_VFORMAT_PACK_COLOR` and `W3D_FOGGING`. The autodocs of `W3D_BindTexture()` and `W3D_TexCoordPointer()` still say that the unit must be 0; that is the V4 text.[^multi]

---

## Complete Example: One Triangle

The program draws one shaded triangle into an off-screen bitmap and reads two pixels back. It needs no window, so it is a good test of whether Warp3D works on a machine.

```c
/* w3d_offscreen.c: draw one Gouraud triangle into an off-screen bitmap. */
#include <exec/exec.h>
#include <graphics/gfx.h>
#include <intuition/screens.h>
#include <warp3d/warp3d.h>
#include <interfaces/warp3d.h>
#include <proto/exec.h>
#include <proto/graphics.h>
#include <proto/intuition.h>
#include <stdio.h>

#define SIZE 256

struct vertex {
    float x, y, z;              /* pixels, pixels, 0.0 near .. 1.0 far */
    float r, g, b, a;
};

static struct Warp3DIFace *IWarp3D;

static uint32 draw(W3D_Context *ctx)
{
    static struct vertex tri[3] = {
        { 128.0f,  16.0f, 0.5f,  1.0f, 0.0f, 0.0f, 1.0f },
        { 240.0f, 240.0f, 0.5f,  0.0f, 1.0f, 0.0f, 1.0f },
        {  16.0f, 240.0f, 0.5f,  0.0f, 0.0f, 1.0f, 1.0f }
    };
    W3D_Color black = { 0.0f, 0.0f, 0.0f, 1.0f };
    W3D_Double far_z = 1.0;
    uint32 err;

    IWarp3D->W3D_SetState(ctx, W3D_GOURAUD, W3D_ENABLE);
    IWarp3D->W3D_SetState(ctx, W3D_ZBUFFER, W3D_ENABLE);
    IWarp3D->W3D_SetState(ctx, W3D_ZBUFFERUPDATE, W3D_ENABLE);
    IWarp3D->W3D_SetZCompareMode(ctx, W3D_Z_LESS);
    IWarp3D->W3D_SetBlendMode(ctx, W3D_SRC_ALPHA, W3D_ONE_MINUS_SRC_ALPHA);

    IWarp3D->W3D_VertexPointer(ctx, &tri[0].x, sizeof(struct vertex),
                               W3D_VERTEX_F_F_F, 0);
    IWarp3D->W3D_ColorPointer(ctx, &tri[0].r, sizeof(struct vertex),
                              W3D_COLOR_FLOAT, W3D_CMODE_RGBA, 0);

    err = IWarp3D->W3D_LockHardware(ctx);
    if (err != W3D_SUCCESS)
        return err;                         /* not locked: do not unlock */
    err = IWarp3D->W3D_ClearBuffers(ctx, &black, &far_z, NULL);
    if (err == W3D_SUCCESS)
        err = IWarp3D->W3D_DrawArray(ctx, W3D_PRIMITIVE_TRIANGLES, 0, 3);
    IWarp3D->W3D_UnLockHardware(ctx);
    IWarp3D->W3D_FlushFrame(ctx);
    IWarp3D->W3D_WaitIdle(ctx);             /* the CPU reads the result next */
    return err;
}

int main(void)
{
    struct Library *Warp3DBase = IExec->OpenLibrary("Warp3D.library", 53);
    struct Screen *scr = NULL;
    struct BitMap *bm = NULL;
    W3D_Context *ctx = NULL;
    uint32 err = W3D_SUCCESS;

    if (Warp3DBase != NULL)
        IWarp3D = (struct Warp3DIFace *)
            IExec->GetInterface(Warp3DBase, "main", 1, NULL);
    if (IWarp3D == NULL) {
        printf("Warp3D is not available\n");
        goto out;
    }

    scr = IIntuition->LockPubScreen(NULL);
    if (scr != NULL)
        bm = IGraphics->AllocBitMapTags(SIZE, SIZE,
                 IGraphics->GetBitMapAttr(scr->RastPort.BitMap, BMA_DEPTH),
                 BMATags_Friend, scr->RastPort.BitMap,
                 BMATags_Displayable, TRUE,
                 TAG_DONE);
    if (bm == NULL) {
        printf("no screen or no bitmap\n");
        goto out;
    }

    ctx = IWarp3D->W3D_CreateContextTags(&err,
              W3D_CC_MODEID, IGraphics->GetVPModeID(&scr->ViewPort),
              W3D_CC_BITMAP, bm,
              W3D_CC_YOFFSET, 0,
              W3D_CC_DRIVERTYPE, W3D_DRIVER_BEST,
              W3D_CC_GLOBALTEXENV, TRUE,
              TAG_DONE);
    if (ctx == NULL) {
        printf("no context, error %ld\n", (long)(int32)err);
        goto out;
    }
    err = IWarp3D->W3D_AllocZBuffer(ctx);
    if (err == W3D_SUCCESS)
        err = draw(ctx);
    if (err == W3D_SUCCESS) {
        struct RastPort rp;

        IGraphics->InitRastPort(&rp);
        rp.BitMap = bm;
        printf("center 0x%08lx, corner 0x%08lx\n",
               (unsigned long)IGraphics->ReadPixelColor(&rp, 128, 160),
               (unsigned long)IGraphics->ReadPixelColor(&rp, 0, 0));
    } else {
        printf("drawing failed, error %ld\n", (long)(int32)err);
    }

out:
    if (ctx != NULL) {
        IWarp3D->W3D_FreeZBuffer(ctx);
        IWarp3D->W3D_DestroyContext(ctx);
    }
    if (bm != NULL)
        IGraphics->FreeBitMap(bm);
    if (scr != NULL)
        IIntuition->UnlockPubScreen(NULL, scr);
    if (IWarp3D != NULL)
        IExec->DropInterface((struct Interface *)IWarp3D);
    if (Warp3DBase != NULL)
        IExec->CloseLibrary(Warp3DBase);
    return 0;
}
```

On an emulated R200 it prints `center 0xff5b5352, corner 0xff000000`: a mixture of the three corner colors, and black. The alpha bits depend on the screen format.[^program]

Four habits in it are worth copying. The bitmap is a friend of the screen's bitmap, so it lies on the same card in the same format. The lock is as short as possible. Every exit goes through one cleanup path. And the blend function is set although blending is off, for the reason that comes next.

---

## When to Use Warp3D, and When Not

| Use it | Do not use it |
|---|---|
| Programs that must run on R200 and older cards | New programs for Radeon HD and RX cards |
| Maintaining an existing Warp3D program | Anything that needs shaders |
| Sprites and screen-space effects with blending and scaling | A scene with camera and lights: take [MiniGL](minigl.md) and let it do the mathematics |

---

## Best Practices

1. Create the back buffer as a friend of the bitmap you will copy it to.
2. Allocate the depth buffer before you upload textures.
3. Prepare everything outside the lock, and make no DOS call and no wait inside it.
4. Branch on the result of `W3D_LockHardware()`, and skip the frame if it is not `W3D_SUCCESS`.
5. Set the blend function and all blend stages yourself; do not rely on defaults.
6. Use the array functions of V4 and V5, and collect triangles with the same state into one call.
7. Call `W3D_FlushFrame()` once per frame, `W3D_WaitIdle()` only if the CPU reads the result.
8. Keep the image of a texture until the texture is freed.
9. Ask `W3D_Query()` before you use multitexturing, a format or a texture size.

---

## Pitfalls

### 1. The Trusted Default: Blending Without a Blend Function

```c fragment
/* WRONG: relies on a default that the documentation does not promise */
IWarp3D->W3D_SetState(ctx, W3D_BLENDING, W3D_ENABLE);

/* RIGHT: once after creating the context */
IWarp3D->W3D_SetBlendMode(ctx, W3D_SRC_ALPHA, W3D_ONE_MINUS_SRC_ALPHA);
IWarp3D->W3D_SetState(ctx, W3D_BLENDING, W3D_ENABLE);
```

**Why it fails**: W3D_R200 53.30 has a bug here. While it creates a context, it first stores the word for `W3D_SRC_ALPHA`/`W3D_ONE_MINUS_SRC_ALPHA` in its register copy and later overwrites it with zero, which is no valid factor pair. On the emulated card, two games that depend on the default come out white or washed out, and both draw correctly when the second store is removed. What a real R200 does with the zero word is unknown.[^blend]

### 2. The Vanished Image: Freeing It After Creating the Texture

```c fragment
/* WRONG: excerpt. Warp3D still uses pixels */
tex = make_texture(ctx, pixels, 256, 256, &err);
IExec->FreeVec(pixels);

/* RIGHT */
IWarp3D->W3D_FreeTexObj(ctx, tex);
IExec->FreeVec(pixels);
```

**Why it fails**: the habit comes from OpenGL, where `glTexImage2D()` copies. Warp3D keeps your pointer and reads it again when an evicted texture returns to the card. The result of freeing it is garbage in a texture minutes later.

### 3. The Lock You Never Had: Ignoring W3D_LockHardware()

```c fragment
/* WRONG: excerpt */
IWarp3D->W3D_LockHardware(ctx);
draw_scene(ctx);
IWarp3D->W3D_UnLockHardware(ctx);

/* RIGHT */
if (IWarp3D->W3D_LockHardware(ctx) == W3D_SUCCESS) {
    draw_scene(ctx);
    IWarp3D->W3D_UnLockHardware(ctx);
}
```

**Why it fails**: the lock can fail in normal operation. Code that ignores the result draws without a lock and then releases one it never had.

### 4. The Single Texel: Texture Coordinates From 0 to 1

```c fragment
/* WRONG: excerpt. u and v run from 0.0 to 1.0, but texels are expected */
IWarp3D->W3D_InterleavedArray(ctx, vertices, sizeof(struct tvertex), TFORMAT, 0);

/* RIGHT */
IWarp3D->W3D_InterleavedArray(ctx, vertices, sizeof(struct tvertex), TFORMAT,
                              W3D_TEXCOORD_NORMALIZED);
```

**Why it fails**: the default range is 0 to the texture width in texels. With 0..1 coordinates, the whole polygon shows a single texel, a flat color. Pass the flag, or scale.

### 5. The Visible Target: Drawing Into the Window's Bitmap

```c fragment
/* WRONG: a tag of W3D_CreateContextTags() */
W3D_CC_BITMAP, window->RPort->BitMap,

/* RIGHT: a bitmap of your own, copied with a function that clips */
W3D_CC_BITMAP, backbuffer,
```

**Why it fails**: the documentation forbids it. Even when it works, you draw over other windows, since Warp3D knows nothing about layers.

### 6. The Eye Plane: Triangles That Leave the Screen

There is no view-volume clipping. `W3D_AUTOCLIP` and the scissor limit pixels, but a triangle that crosses the plane of the eye has no meaningful screen coordinates at all. Clip in homogeneous coordinates before the perspective division.

---

## Compared With Other APIs

| Warp3D | OpenGL 1.x | Glide | Where the comparison ends[^others] |
|---|---|---|---|
| vertices in pixels | model coordinates and matrices | vertices in pixels; Glide 3 also takes clip coordinates | Warp3D is the part of OpenGL after the perspective division |
| `W3D_SetState(ctx, W3D_BLENDING, W3D_ENABLE)` | `glEnable(GL_BLEND)` | `grAlphaBlendFunction()` | `W3D_ENABLE` is 1 and `W3D_DISABLE` is 2 |
| `W3D_AllocTexObj()` | `glTexImage2D()` | the program manages texture memory | textures are managed for you, but your image is not copied |
| `W3D_VertexPointer()`, `W3D_DrawElements()` | `glVertexPointer()`, `glDrawElements()` | `grDrawVertexArray()` in Glide 3 | the calls are nearly those of OpenGL |
| `W3D_LockHardware()` | none | none for drawing; `grLfbLock()` gives the CPU access to the frame buffer | drawing outside the lock is not allowed |

Source for AmigaOS 3.x ports almost line by line. Add interface handling, check code that treats `W3D_Bool`, a `short`, as a 32-bit value, and stop using `W3D_CC_INDIRECT`.

---

## FAQ

**Can I use Warp3D with a Radeon HD or RX?** Only with an additional driver, see [Bridges and Newer Paths](3d_overview.md#bridges-and-newer-paths).

**Why is my triangle there, but without its texture?** Check `W3D_TEXMAPPING`, the range of the coordinates, and set the blend stages explicitly; see [the warning above](#separate-and-interleaved-arrays).

**Why does the machine freeze when my program crashes?** The crash happened under the hardware lock, see [The Hardware Lock](#the-hardware-lock). Debug the drawing code with as little as possible inside it.

**Do I need a window?** No. The [complete example](#complete-example-one-triangle) draws into a bitmap only.

---

## References

- SDK 54.25: `warp3d/warp3d.h`, `interfaces/warp3d.h`; Autodoc `warp3d.doc`
- Hans-Joerg Frieden and Thomas Frieden, *Warp3D V5 API Changes*, 2005 (in the Warp3D SDK as `w3d_multitexture_ext.pdf`), called "V5 paper" in the notes
- x5000-emu, `docs/qemu-patches.md` §3.55, §3.146, §3.152; `testdata/evidence/w3d-games/README.md`
- [UserDoc:Warp3D, AmigaOS wiki](https://wiki.amigaos.net/wiki/UserDoc:Warp3D): driver settings and card notes

## See Also

- [3D Graphics Overview](3d_overview.md): which API for which card
- [MiniGL](minigl.md): OpenGL 1.x on top of this API
- [Warp3D Nova](warp3d_nova.md): the shader-based successor for newer cards

[^header]: `warp3d/warp3d.h` for the layout, `interfaces/warp3d.h` for the methods, `warp3d.doc` for the levels.
[^drivers]: `DriverIFace` in `warp3d/warp3d.h`; the second driver class is described in the AmigaOS wiki. The path of the packets was traced in the emulator (x5000-emu, `docs/qemu-patches.md` §3.152), the surface registers in the disassembly of W3D_R200.library 53.30 (§3.55).
[^context]: `warp3d.doc/W3D_CreateContext`; the structure is in `warp3d/warp3d.h`.
[^query]: Return values from `warp3d/warp3d.h`; the answer for the Voodoo 3 driver was obtained on a running system without such a card.
[^show]: `warp3d.doc/W3D_SetDrawRegion` ("used for multibuffering and clipping") and `W3D_CreateContext`; the screen buffer calls are in `intuition.doc`. Not run here.
[^frame]: `warp3d.doc/W3D_LockHardware`, `W3D_DrawElements` and `W3D_FlushFrame`.
[^vertex]: `warp3d.doc/W3D_ClearZBuffer`, `W3D_SetZCompareMode` and `W3D_SetFogParams`. The statements about a NULL clear value and about the reciprocal are our conclusions from these entries.
[^v5]: The V5 paper, part II (see References).
[^texture]: Tried on the emulated R200 with W3D_R200 53.30; no real card was tested. The unit above was run there.
[^batch]: Profile of the game on the emulated R200 (x5000-emu, `docs/qemu-patches.md` §3.146). The count per frame differs between the notes: about 1,300 there, about 460 in §3.130. The ratio, not the absolute time, transfers to hardware.
[^textures]: `warp3d.doc/W3D_AllocTexObj` and `W3D_AllocZBuffer`; the byte-swapping window: x5000-emu, `docs/qemu-patches.md` §3.55.
[^multi]: V5 paper, part I, compared with `warp3d/warp3d.h`. The numbers of the R200 were reported by the driver on the emulated card.
[^program]: Values from a run on the emulated R200.
[^blend]: Disassembly of W3D_R200.library 53.30, first store at .text offset 0x493C, second at 0x4A2C. The games: x5000-emu, `testdata/evidence/w3d-games/README.md`.
[^others]: [OpenGL 1.3](https://registry.khronos.org/OpenGL/specs/gl/glspec13.pdf) and [Glide 3.0 Programming Guide](http://bitsavers.trailing-edge.com/components/3dfx/Glide_Programming_Guide_3.0_199806.pdf).
[^vtxlayout]: Offsets and the size of 64 bytes calculated from `warp3d/warp3d.h`, where `W3D_Float` is a `float`, `W3D_Double` a `double`, and the structures are packed to 2 bytes.
