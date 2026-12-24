[← Home](../README.md) · [3D Graphics](README.md)

# Nova Shaders and Resources — From GLSL to a Textured Quad

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 FE; Warp3DNova.library 1.68 and later; Radeon Southern Islands and Polaris

## Overview

This guide shows how to draw a textured, tinted rectangle with Warp3D Nova, the 3D library for Radeon cards of the Southern Islands and Polaris generations. It covers everything that a draw call needs: writing and compiling the shaders, storing vertices and constants in buffers, uploading an image as a texture, and drawing into a texture instead of the screen.

Nova has no ready-made way to draw "a picture on a rectangle". The card runs only programs that you supply, and it reads only memory that you have described. So before the first triangle appears, six things must exist:

| Object | What it is |
|---|---|
| shader pipeline | two programs for the card: the vertex shader places the corners, the fragment shader colors the pixels |
| vertex buffer object (VBO) | the corners of the triangles, in memory that the card can read |
| data buffer object (DBO) | constants for the shaders, such as a matrix and a color |
| texture | the image |
| sampler | how the image is read: filtered or not, repeated or not |
| frame buffer | the bitmap that receives the picture |

Miss one, or describe it in the wrong order, and you may get an error code from the draw call, or a black window and no error at all. Here they are built in the order in which you would write the code. For a first 3D program, [OpenGL ES 2](opengl_es2.md) needs less preparation.

> [!IMPORTANT]
> The code compiles, but nothing here was rendered, because no card that Nova supports was available. What happens at run time is taken from the documentation.[^status]

---

## Prerequisites

- A Nova context and a bound frame buffer. Both are made in [Warp3D Nova](warp3d_nova.md), which also has the rules for `Submit()` and `WaitDone()`.
- A supported card, see [Which Card Runs What](3d_overview.md#which-card-runs-what). Nova itself is part of A-EON's [Enhancer Software](../16_updates/enhancer_software.md), not of AmigaOS.
- The headers of the Nova developer package. They come with Enhancer Software, in its drawer `SDK/Warp3DNova`, and are neither in SDK 54.25 nor in the usual cross-compiler image; [Warp3D Nova](warp3d_nova.md#overview) has the build line.
- `glslangValidator`, the compiler for shaders, on the machine where you build. The same drawer has a build for AmigaOS in `local/C`; on another system the Khronos tool of the same name serves, with the caveat under [Compile to SPIR-V](#compile-to-spir-v).
- Basic knowledge of 3D graphics: what a vertex, a matrix and a texture coordinate are.

---

## The Way of the Data

```mermaid
graph LR
    GLSL["tex.vert, tex.frag"] -->|"glslangValidator -G"| SPV["*.spv"]
    SPV -->|"CompileShaderTags()"| SH["2 shaders"]
    SH -->|"CreateShaderPipelineTags()"| P["Pipeline"]
    V["Vertices, indices"] -->|"VBOLock()"| VBO["VBO"]
    U["Matrix, tint"] -->|"DBOLock()"| DBO["DBO"]
    I["Image"] -->|"TexUpdateImage()"| T["Texture + sampler"]
    P --> D["DrawElements()"]
    VBO --> D
    DBO --> D
    T --> D
```

*From the files on the left to the draw call: every path ends in an object that `DrawElements()` uses.*

---

## Step 1: Write the Shaders

Nova takes SPIR-V, an intermediate binary format. You normally write GLSL (OpenGL Shading Language) and compile it during your build. Use `#version 310 es` (or 430 and later), so that you can write `layout(location = n)` on uniforms, and then **give every input, output and uniform a location, and every sampler a binding.** These numbers are the contract between the shader and your C code.

The vertex shader `tex.vert`:

```glsl
#version 310 es
precision highp float;

layout(location = 0) in vec3 vertPosition;
layout(location = 1) in vec2 vertTexCoord;

layout(location = 0) uniform mat4 mvp;
layout(location = 1) uniform vec4 tint;

layout(location = 0) out vec4 color;
layout(location = 1) out vec2 texCoord;

void main() {
    gl_Position = mvp * vec4(vertPosition, 1.0);
    color = tint;
    texCoord = vertTexCoord;
}
```

The fragment shader `tex.frag`:

```glsl
#version 310 es
precision mediump float;

layout(location = 0) in vec4 color;
layout(location = 1) in vec2 texCoord;
layout(binding = 0) uniform sampler2D image;
layout(location = 0) out vec4 fragColor;

void main() {
    fragColor = color * texture(image, texCoord);
}
```

Why numbers instead of names? The GLSL compiler writes variables without a location in the order in which the code **uses** them, not in the order of declaration. A vertex shader that declares `first` before `second` but reads `second` first produces a SPIR-V file with `second` in front. A C structure that mirrors the declarations would then put the wrong bytes into each variable.[^order]

If you must use shaders without locations, ask for the position by name with `ShaderGetOffset()`. It returns a byte offset for uniforms, an index for everything else, and `(uint32)~0` for failure.

### Compile to SPIR-V

```sh
glslangValidator -G -o tex.vert.spv tex.vert
glslangValidator -G -o tex.frag.spv tex.frag
```

`-G` selects SPIR-V for OpenGL semantics; `-V` would produce the Vulkan variant, which numbers resources differently. The file extension tells the tool the shader stage. The Nova developer package contains a PowerPC build of the tool; any current host version works, too, since SPIR-V files are the same everywhere.

> [!WARNING]
> **A current glslangValidator rejects the shaders of the Nova examples.** With version 16.7.0, the desktop shaders with `#version 130` and `#version 140` fail with "Desktop shaders for OpenGL SPIR-V require version 330 or higher", and `texturecube.vert` fails because its outputs have no location. The tool from the Nova package is older and more tolerant. Either use that one, or add locations as above. The option `--aml` assigns locations automatically, but then you are back to asking for each offset.

The driver implements only a **subset** of SPIR-V, and newer compilers can emit instructions that older drivers do not know. `OpSelect` was added in 1.48 for exactly this reason. Test each shader with the oldest Nova version you support.[^spirv]

---

## Step 2: Load Shaders and Link a Pipeline

`CompileShaderTags()` turns SPIR-V into code for the graphics processing unit (GPU). It is the expensive step, so do it while loading. The input is a file (`W3DNTag_FileName`, only from a DOS process) or memory (`W3DNTag_DataBuffer` with `W3DNTag_DataSize`).

A **pipeline** joins one vertex and one fragment shader. The outputs of the first must match the inputs of the second by location; a mismatch gives `W3DNEC_SHADERSINCOMPATIBLE`.

Ask for the log always, not only after a failure. `W3DNTag_Log` returns a string or NULL, it can be filled even on success, and you must free it with `DestroyShaderLog()`. `W3DNTag_LogLevel` sets the detail; `W3DNLL_DISASSEMBLY` shows the generated GPU code if the driver supports it. The autodoc spells the tag `W3DNTag_logLevel`; the header has the capital L.[^compile]

---

## Step 3: Geometry in a Vertex Buffer

One VBO can hold several **arrays**, among them the index array. The size, the usage hint and the maximum number of arrays are fixed at creation.

The example needs 104 bytes: four vertices of 20 bytes, then six 32-bit indices. A vertex holds the position, three floats from offset 0, and the texture coordinate, two floats from offset 12. Position and coordinate are therefore two arrays in the same 80 bytes, both with a stride of 20. The indices start at offset 80 with a stride of 4.

<img src="assets/nova_vbo_layout.svg" width="980" alt="104 bytes of a vertex buffer: four vertices with x, y, z, u, v, then six indices; array 0 takes x, y, z with stride 20, array 1 takes u, v from offset 12 with stride 20, array 2 takes the indices from offset 80">

*Two arrays interleaved in the vertices, the third behind them. The numbers come from `struct vertex` and `make_geometry()` in the [complete unit](#the-complete-unit).*

`BindVertexAttribArray(rso, 0, vbo, 0)` connects array 0 to shader location 0, and `BindVertexAttribArray(rso, 1, vbo, 1)` array 1 to location 1. Array 2 is not bound; it is an argument of `DrawElements()`.

**Order matters: `VBOSetArray()` before `VBOLock()`.** The CPU is big-endian and the GPU little-endian. The driver swaps the data when you unlock, and it takes the element size from the array description. If you describe the layout afterwards, the driver cannot know how to swap.

This also explains a limit of older drivers: up to 1.58, arrays with elements of different size (8, 16 and 32 bits) cannot share a VBO. Version 1.59 removed the limit, and corrections of it followed until 1.64. The example uses 32-bit indices next to float vertices, which works with every version. For 16-bit indices, create a second VBO if older drivers matter.

`VBOLock(&err, vbo, readOffset, readSize)` returns a `W3DN_BufferLock`. The two numbers name the part you want to **read**. Pass 0 and 0 when you overwrite the data: the driver then skips a slow copy from video memory. The buffer pointer always points to the start of the VBO, whatever offset you give, and it is valid only until the unlock. `BufferUnlock(lock, writeOffset, writeSize)` names the part you **wrote**, and only that part is guaranteed to reach the GPU.[^vbo]

The order of the calls, and where the bytes change their order:

```mermaid
sequenceDiagram
    participant A as Program, big-endian
    participant D as Nova driver
    participant G as VBO, little-endian
    A->>D: CreateVertexBufferObjectTags(size, usage, number of arrays)
    A->>D: VBOSetArray() for each array
    Note over D: knows the element size of each array
    A->>D: VBOLock(0, 0)
    Note over D,G: nothing to read: no copy back from video memory
    D-->>A: W3DN_BufferLock with the buffer pointer
    A->>A: write vertices and indices in CPU byte order
    A->>D: BufferUnlock(lock, writeOffset, writeSize)
    D->>G: swap each element by its size, transfer the written part
    Note over A: the buffer pointer is no longer valid
```

The usage hint tells the driver how often the contents change:

| Usage hint | Meaning |
|---|---|
| `W3DN_STATIC_DRAW` | written once, drawn many times |
| `W3DN_DYNAMIC_DRAW` | changed now and then |
| `W3DN_STREAM_DRAW` | changed every frame or nearly |
| `..._READ`, `..._COPY` | the same frequencies, for data that the GPU writes |

---

## Step 4: Constants in a Data Buffer

Uniforms are not set one by one. They live in a block of memory, and **the block looks like a C structure** with the fields in the order of their locations. For `tex.vert` this is:

```c fragment
/* taken from the complete unit below */
struct uniforms { float mvp[16]; float tint[4]; };   /* mirrors tex.vert */
```

The rest follows the pattern of the VBO: create with `CreateDataBufferObjectTags()`, describe with `DBOSetBufferTags()`, then lock, write, unlock, and bind with `BindShaderDataBuffer()` for the vertex or the fragment stage. One DBO can hold several buffers, for example one for each stage, at offsets that you choose. Use 32-bit types only, no `bool`.

Two mistakes are common here. GLSL matrices are stored by columns, so element `[12]` to `[14]` of `mvp` is the translation; transposing by accident is the usual reason for a distorted picture. And a structure is easily forgotten after a shader change. Compare `ShaderGetTotalStorage()` with its size at start-up to find that.

Do not leave gaps in the locations. The documentation says that locations set the **order** of the variables, not their byte offsets, and it does not say what happens to a variable that the shader never uses. glslangValidator 16.7.0 keeps an unused uniform in the file. If in doubt, compare `ShaderGetOffset()` with `offsetof()` for each field.[^dbo]

---

## Step 5: Texture and Sampler

Nova separates the **image** (texture) from the **way it is read** (sampler). One texture can be read filtered and unfiltered in the same shader.

### Pixel Format and Byte Order

The type of a texture is the pair of pixel format and element format, for example `W3DNPF_RGBA` with `W3DNEF_UINT8`. Bytes are in the order R, G, B, A **in memory**, on every machine. AmigaOS bitmaps are usually ARGB, and there is no ARGB pixel format. Instead you rotate the channels when the shader reads them:

| Byte in memory | Contains | Format calls it | So set |
|---|---|---|---|
| 0 | alpha | red | `SWIZZLE_A` = `W3DN_SWIZZLE_RED` |
| 1 | red | green | `SWIZZLE_R` = `W3DN_SWIZZLE_GREEN` |
| 2 | green | blue | `SWIZZLE_G` = `W3DN_SWIZZLE_BLUE` |
| 3 | blue | alpha | `SWIZZLE_B` = `W3DN_SWIZZLE_ALPHA` |

Not every combination works on every GPU. RGB with 8 bits per channel is not supported by Southern Islands. Query with `W3DN_GetTexFmtInfo()`.

The rule about bytes covers `W3DNEF_UINT8`. For elements wider than one byte (16-bit and 32-bit integers, floats, depth values, and the packed formats such as `W3DNEF_UINT16_5_6_5`) the description of `TexUpdateImage()` says nothing about byte order. The description of `W3DN_GetTexFmtInfo()` does, in passing: a format counts as not native "even if the only conversion needed is byte-swapping for endianness correction". So the driver swaps, and you pass such elements in the order of the CPU, as you do for vertex data. This is our reading of the autodoc; no texture of that kind was uploaded here.[^wide]

### Mipmaps and Samplers

*Mipmaps* are smaller copies of the image for distant surfaces. Create the texture with `mipmapped` set to TRUE, upload level 0, and call `TexGenMipMaps(tex, 0, 1000)`; a large last level means "down to the smallest". The feature is `W3DN_Q_MIPMAPGENERATION`. Since 1.58, floating-point textures cannot be mipmapped.

The defaults of a sampler are nearest filtering and repeat. A NULL texture reads as plain white, which is handy: the same shader draws untextured objects. A mipmap filter such as `W3DN_LINEAR_MIPMAP_LINEAR` needs a mipmapped texture.

### A Bitmap as a Texture

`BindBitMapAsTexture()` reads an ordinary bitmap without a copy, if `W3DN_Q_BITMAPASTEXTURE` is supported. The bitmap must be in video memory of the same card, and you must unbind it before you free it.[^tex]

---

## The Complete Unit

This translation unit contains everything from the steps above. Call `quad_create()` once after you have a context, `quad_draw()` between `Clear()` and `Submit()`, and `quad_destroy()` when the GPU is idle. The program around it, with a window, a back buffer, the frame loop and the blit that makes the quad visible, is [Complete Example: a Frame in a Window](warp3d_nova.md#complete-example-a-frame-in-a-window); a comment there marks the three places.

```c
/* nova_quad.c: resources for one textured quad.  Link into a program that
   has opened Warp3DNova.library and created a context. */
#include <exec/exec.h>
#include <Warp3DNova/Warp3DNova.h>
#include <Warp3DNova/Context.h>
#include <interfaces/Warp3DNova.h>
#include <proto/exec.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>

extern struct Warp3DNovaIFace *IW3DNova;

struct vertex   { float pos[3]; float uv[2]; };
struct uniforms { float mvp[16]; float tint[4]; };   /* mirrors tex.vert */

enum { ATTR_POS = 0, ATTR_UV = 1, ARRAY_INDEX = 2, NUM_ARRAYS = 3 };

struct quad {
    W3DN_Shader *vs, *fs;
    W3DN_ShaderPipeline *pipeline;
    W3DN_VertexBuffer *vbo;
    W3DN_DataBuffer *dbo;
    W3DN_Texture *tex;
    W3DN_TextureSampler *sampler;
};

static BOOL ok(const char *what, W3DN_ErrorCode err)
{
    if (err == W3DNEC_SUCCESS)
        return TRUE;
    printf("%s: %s\n", what, IW3DNova->W3DN_GetErrorString(err));
    return FALSE;
}

static W3DN_Shader *load_shader(W3DN_Context *ctx, const char *file)
{
    W3DN_ErrorCode err = W3DNEC_SUCCESS;
    const char *log = NULL;
    W3DN_Shader *sh;

    sh = ctx->CompileShaderTags(&err,
             W3DNTag_FileName, file,
             W3DNTag_Log, &log,
             TAG_DONE);
    if (log != NULL) {                      /* can exist on success, too */
        printf("%s: %s\n", file, log);
        ctx->DestroyShaderLog(log);
    }
    if (sh == NULL)
        ok(file, err);
    return sh;
}

static BOOL make_geometry(W3DN_Context *ctx, struct quad *q)
{
    static const struct vertex v[4] = {
        { { -1.0f, -1.0f, 0.0f }, { 0.0f, 1.0f } },
        { {  1.0f, -1.0f, 0.0f }, { 1.0f, 1.0f } },
        { {  1.0f,  1.0f, 0.0f }, { 1.0f, 0.0f } },
        { { -1.0f,  1.0f, 0.0f }, { 0.0f, 0.0f } }
    };
    static const uint32 idx[6] = { 0, 1, 2, 0, 2, 3 };
    W3DN_ErrorCode err;
    W3DN_BufferLock *lock;

    q->vbo = ctx->CreateVertexBufferObjectTags(&err, sizeof(v) + sizeof(idx),
                 W3DN_STATIC_DRAW, NUM_ARRAYS, TAG_DONE);
    if (q->vbo == NULL)
        return ok("vertex buffer", err);

    /* the layout first: the driver derives the byte swapping from it */
    if (!ok("positions", ctx->VBOSetArray(q->vbo, ATTR_POS, W3DNEF_FLOAT, FALSE,
                3, sizeof(struct vertex), offsetof(struct vertex, pos), 4)) ||
        !ok("coordinates", ctx->VBOSetArray(q->vbo, ATTR_UV, W3DNEF_FLOAT, FALSE,
                2, sizeof(struct vertex), offsetof(struct vertex, uv), 4)) ||
        !ok("indices", ctx->VBOSetArray(q->vbo, ARRAY_INDEX, W3DNEF_UINT32, FALSE,
                1, sizeof(uint32), sizeof(v), 6)))
        return FALSE;

    lock = ctx->VBOLock(&err, q->vbo, 0, 0);    /* 0, 0: nothing is read */
    if (lock == NULL)
        return ok("lock", err);
    memcpy(lock->buffer, v, sizeof(v));
    memcpy((uint8 *)lock->buffer + sizeof(v), idx, sizeof(idx));
    return ok("unlock", ctx->BufferUnlock(lock, 0, sizeof(v) + sizeof(idx)));
}

/* argb: big-endian 0xAARRGGBB pixels, as graphics.library uses them */
static BOOL make_texture(W3DN_Context *ctx, struct quad *q,
                         uint32 *argb, uint32 w, uint32 h)
{
    W3DN_ErrorCode err;

    q->tex = ctx->CreateTexture(&err, W3DN_TEXTURE_2D, W3DNPF_RGBA,
                                W3DNEF_UINT8, w, h, 1, FALSE,
                                W3DN_STATIC_DRAW);
    if (q->tex == NULL)
        return ok("texture", err);
    /* memory bytes are A R G B, the format says R G B A: rotate */
    err = ctx->TexSetParametersTags(q->tex,
              W3DN_TEXTURE_SWIZZLE_R, W3DN_SWIZZLE_GREEN,
              W3DN_TEXTURE_SWIZZLE_G, W3DN_SWIZZLE_BLUE,
              W3DN_TEXTURE_SWIZZLE_B, W3DN_SWIZZLE_ALPHA,
              W3DN_TEXTURE_SWIZZLE_A, W3DN_SWIZZLE_RED,
              TAG_DONE);
    if (!ok("swizzle", err) ||
        !ok("upload", ctx->TexUpdateImage(q->tex, argb, 0, 0, w * 4, 0)))
        return FALSE;

    q->sampler = ctx->CreateTexSampler(&err);
    if (q->sampler == NULL)
        return ok("sampler", err);
    return ok("filter", ctx->TSSetParametersTags(q->sampler,
              W3DN_TEXTURE_MIN_FILTER, W3DN_LINEAR,
              W3DN_TEXTURE_MAG_FILTER, W3DN_LINEAR,
              W3DN_TEXTURE_WRAP_S, W3DN_CLAMP_TO_EDGE,
              W3DN_TEXTURE_WRAP_T, W3DN_CLAMP_TO_EDGE,
              TAG_DONE));
}

BOOL quad_create(W3DN_Context *ctx, struct quad *q,
                 uint32 *argb, uint32 w, uint32 h)
{
    W3DN_ErrorCode err;

    memset(q, 0, sizeof(*q));
    q->vs = load_shader(ctx, "PROGDIR:tex.vert.spv");
    q->fs = load_shader(ctx, "PROGDIR:tex.frag.spv");
    if (q->vs == NULL || q->fs == NULL)
        return FALSE;
    q->pipeline = ctx->CreateShaderPipelineTags(&err,
                      W3DNTag_Shader, q->vs,
                      W3DNTag_Shader, q->fs, TAG_DONE);
    if (q->pipeline == NULL)
        return ok("pipeline", err);

    if (ctx->ShaderGetTotalStorage(q->vs) > sizeof(struct uniforms)) {
        printf("tex.vert and struct uniforms do not match\n");
        return FALSE;
    }
    q->dbo = ctx->CreateDataBufferObjectTags(&err, sizeof(struct uniforms),
                 W3DN_STREAM_DRAW, 1, TAG_DONE);
    if (q->dbo == NULL)
        return ok("data buffer", err);
    if (!ok("data layout", ctx->DBOSetBufferTags(q->dbo, 0, 0,
                               sizeof(struct uniforms), q->vs, TAG_DONE)))
        return FALSE;

    return make_geometry(ctx, q) && make_texture(ctx, q, argb, w, h);
}

/* Overwrites the only DBO.  Call it once per submission, and only after
   WaitDone() on the submission that used the DBO before. */
BOOL quad_draw(W3DN_Context *ctx, struct quad *q, const struct uniforms *u)
{
    W3DN_ErrorCode err;
    W3DN_BufferLock *lock = ctx->DBOLock(&err, q->dbo, 0, 0);

    if (lock == NULL)
        return ok("lock", err);
    memcpy(lock->buffer, u, sizeof(*u));
    if (!ok("unlock", ctx->BufferUnlock(lock, 0, sizeof(*u))) ||
        !ok("pipeline", ctx->SetShaderPipeline(NULL, q->pipeline)) ||
        !ok("bind positions",
            ctx->BindVertexAttribArray(NULL, ATTR_POS, q->vbo, ATTR_POS)) ||
        !ok("bind coordinates",
            ctx->BindVertexAttribArray(NULL, ATTR_UV, q->vbo, ATTR_UV)) ||
        !ok("bind constants",
            ctx->BindShaderDataBuffer(NULL, W3DNST_VERTEX, q->dbo, 0)) ||
        !ok("bind texture", ctx->BindTexture(NULL, 0, q->tex, q->sampler)))
        return FALSE;
    return ok("draw", ctx->DrawElements(NULL, W3DN_PRIM_TRIANGLES, 0, 6,
                                        q->vbo, ARRAY_INDEX));
}

/* Call only when the GPU has finished: WaitDone() on the last submit ID. */
void quad_destroy(W3DN_Context *ctx, struct quad *q)
{
    ctx->BindTexture(NULL, 0, NULL, NULL);
    ctx->BindVertexAttribArray(NULL, ATTR_POS, NULL, 0);
    ctx->BindVertexAttribArray(NULL, ATTR_UV, NULL, 0);
    ctx->BindShaderDataBuffer(NULL, W3DNST_VERTEX, NULL, 0);
    ctx->SetShaderPipeline(NULL, NULL);

    if (q->sampler)  ctx->DestroyTexSampler(q->sampler);
    if (q->tex)      ctx->DestroyTexture(q->tex);
    if (q->vbo)      ctx->DestroyVertexBufferObject(q->vbo);
    if (q->dbo)      ctx->DestroyDataBufferObject(q->dbo);
    if (q->pipeline) ctx->DestroyShaderPipeline(q->pipeline);
    if (q->fs)       ctx->DestroyShader(q->fs);
    if (q->vs)       ctx->DestroyShader(q->vs);
}
```

`quad_create()` may leave a half-built object behind; `quad_destroy()` accepts that, since every pointer starts as NULL. `Destroy()` on the context would also free everything, but explicit release keeps a long-running program from growing.

**The unit has one DBO, so it allows one quad for each submission.** A second `quad_draw()` before `Submit()` would overwrite the constants of the first, because the draw is only queued; a call in the next frame without a wait would overwrite data that the GPU may still read. For several objects or for parallel frames, create one DBO for each, or one DBO with several buffers, and rotate them. The autodoc recommends two or three copies for data that changes often.

The attribute numbers do double duty here: array 0 in the VBO feeds location 0, array 1 feeds location 1. They are different number spaces, and `BindVertexAttribArray(rso, attribute, vbo, array)` connects them. If you mix them up, you are in good company: the SDK's own HelloTriangle had both swapped until version 1.33.[^unit]

All the numbers that tie the C code of the unit to the two shaders, in one picture:

```mermaid
flowchart LR
    subgraph C["C code"]
        A0["VBO array 0: pos"]
        A1["VBO array 1: uv"]
        A2["VBO array 2: indices"]
        U0["struct uniforms: mvp, tint"]
        TX["Texture and sampler"]
    end
    subgraph S["tex.vert and tex.frag"]
        L0["in, location 0: vertPosition"]
        L1["in, location 1: vertTexCoord"]
        M0["uniform, location 0: mvp<br/>uniform, location 1: tint"]
        B0["sampler2D, binding 0: image"]
    end
    A0 -->|"BindVertexAttribArray(rso, 0, vbo, 0)"| L0
    A1 -->|"BindVertexAttribArray(rso, 1, vbo, 1)"| L1
    A2 -->|"argument of DrawElements()"| IX["index fetch"]
    U0 -->|"BindShaderDataBuffer(): fields<br/>in the order of the locations"| M0
    TX -->|"BindTexture(rso, 0, ...)"| B0
```

*In `BindVertexAttribArray(rso, attribute, vbo, array)` the first number is the location in the shader and the second the array in the VBO. Here they are equal by choice, not by rule.*

---

## Step 6: Render to a Texture

Shadows, mirrors and post-processing draw into a texture first. Ask for the feature when you create the context:

```c fragment
/* excerpt; error checks left out */
ctx = IW3DNova->W3DN_CreateContextTags(&err,
          W3DNTag_Screen, screen,
          W3DNTag_ReqFeature, W3DN_Q_RENDERTOTEXTURE,
          TAG_DONE);
target = ctx->CreateTexture(&err, W3DN_TEXTURE_2D, W3DNPF_RGBA,
                            W3DNEF_UINT8, 512, 512, 1, FALSE,
                            W3DN_DYNAMIC_COPY);
fbo = ctx->CreateFrameBuffer(&err);
ctx->FBBindBufferTags(fbo, W3DN_FB_COLOR_BUFFER_0,
                      W3DNTag_Texture, target, TAG_DONE);
ctx->FBBindBufferTags(fbo, W3DN_FB_DEPTH_STENCIL,
                      W3DNTag_AllocDepthStencil, W3DNPF_DEPTH, TAG_DONE);

pass1 = ctx->CreateRenderStateObject(&err);
ctx->SetRenderTarget(pass1, fbo);
ctx->SetViewport(pass1, 0.0, 512.0, 512.0, -512.0, 0.0, 1.0);
```

```mermaid
flowchart LR
    subgraph ONE["one Submit() for both passes"]
        subgraph P1["Pass 1, RSO pass1"]
            SC["scene"] --> D1["draw, 512 × 512"]
            Z["own depth buffer"] --- D1
        end
        T[("texture target")]
        subgraph P2["Pass 2, default RSO"]
            Q["screen quad"] --> D2["draw"]
        end
        D1 -->|"color output"| T
        T -->|"BindTexture()"| D2
    end
    D2 --> B["bitmap"]
```

The texture is the output of the first pass and an input of the second. A separate RSO (render state object) for each pass keeps the two sets of state apart, so nothing has to be restored. The RenderToTex example of the SDK does it with one RSO and rebinds the frame buffer twice for each frame; both are valid.

Never read a texture while it is the render target. Bind something else to its unit first. All attachments should have the same size; otherwise the smallest one limits the drawing.

If you want to read the depth values, create a texture with `W3DNPF_DEPTH` (needs `W3DN_Q_DEPTHTEXTURE`) and attach it with `W3DNTag_Texture`. The buffer from `W3DNTag_AllocDepthStencil` is private and cannot be read.[^rtt]

---

## Checklist: Nothing on the Screen

| Check | How |
|---|---|
| Does every call succeed? | test every return code, `DrawElements()` included |
| Is the frame buffer complete? | `FBGetStatus()` |
| Is the viewport set? | the default is a 2D mode with pixel coordinates |
| Are the matrices right? | set `mvp` to the identity: the quad fills the viewport |
| Is the texture the problem? | bind NULL: the quad becomes plain tint |
| Is it culling or depth? | disable `W3DN_CULLBACK` and `W3DN_DEPTHTEST` |
| Was it submitted? | the ID of `Submit()` is not 0, and the code is not `W3DNEC_QUEUEEMPTY` |

---

## Best Practices

1. Give every shader input, output and uniform a location and every sampler a binding.
2. Compile shaders to SPIR-V at build time and into GPU code while loading, not during a frame.
3. Always ask for the shader log, print it, and free it.
4. Describe the layout of a buffer first, then lock, write and unlock.
5. Pass 0 and 0 as the read range when you overwrite a buffer.
6. Compare `ShaderGetTotalStorage()` with the size of your C structure at start-up.
7. Use four floats for a vertex color and 32-bit indices if old drivers matter.
8. Have one DBO, or one buffer in it, for each object and frame in flight.
9. Unbind and wait before you destroy an object.

---

## Pitfalls

### 1. The Late Layout: Describing It After Writing the Data

```c fragment
/* WRONG: the driver cannot know what to swap */
lock = ctx->VBOLock(&err, vbo, 0, 0);
memcpy(lock->buffer, vertices, size);
ctx->BufferUnlock(lock, 0, size);
ctx->VBOSetArray(vbo, 0, W3DNEF_FLOAT, FALSE, 3, stride, 0, count);

/* RIGHT: the layout first */
ctx->VBOSetArray(vbo, 0, W3DNEF_FLOAT, FALSE, 3, stride, 0, count);
lock = ctx->VBOLock(&err, vbo, 0, 0);
memcpy(lock->buffer, vertices, size);
ctx->BufferUnlock(lock, 0, size);
```

**Why it fails**: byte swapping happens while the data is transferred. The same order holds for `DBOSetBufferTags()`.

### 2. The Packed Color: Bytes in the Vertex Array

```c fragment
/* WRONG with older drivers: bytes next to floats */
struct vertex { float pos[3]; uint8 rgba[4]; };

/* RIGHT */
struct vertex { float pos[3]; float rgba[4]; };
```

**Why it fails**: OpenGL programs like to store a vertex color as four bytes next to float positions. Up to Nova 1.58, that breaks the rule about equal element sizes within one VBO. It may not work even in a VBO of its own: the author of ogles2.library noted in August 2018 that Nova did not support vertex attributes with unsigned byte elements, and added a conversion. The readme does not say whether later versions do. Use four floats.

### 3. The Flat Depth: zNear Equal to zFar

```c fragment
/* WRONG: excerpt, the last two values are zNear and zFar */
ctx->SetViewport(NULL, 0.0, height, width, -height, 0.0, 0.0);

/* RIGHT */
ctx->SetViewport(NULL, 0.0, height, width, -height, 0.0, 1.0);
```

**Why it fails**: the autodoc of `SetViewport()` calls equal values illegal. The change log says that W3DN_SI accepts them since 1.49, because Quake III uses them. Avoid them in new code, and do not depend on the rejection.

### 4. The Hasty Cleanup: Destroying Objects That Are Still in Use

```c fragment
/* WRONG: excerpt */
id = ctx->Submit(&err);
ctx->DestroyTexture(tex);

/* RIGHT: wait, unbind, destroy */
id = ctx->Submit(&err);
ctx->WaitDone(id, 0);
ctx->BindTexture(NULL, 0, NULL, NULL);
ctx->DestroyTexture(tex);
```

**Why it fails**: `DestroyTexture()` right after `Submit()` can free memory that the GPU is about to read. The autodoc makes it your responsibility that the texture is no longer in use. The change log says that W3DN_SI got safety code in 1.28, so that destroying items still in the pipeline does not crash; it promises nothing about the picture or about other drivers.[^pitfalls]

### 5. The Sheared Picture: Ignoring the Row Length

```c fragment
/* WRONG for an image with padded rows */
ctx->TexUpdateImage(tex, pixels, 0, 0, width * 4, 0);

/* RIGHT: the bytes from one row to the next, as the source has them */
ctx->TexUpdateImage(tex, pixels, 0, 0, bytesPerRow, 0);
```

**Why it fails**: `TexUpdateImage()` takes the bytes in one source row. Image loaders and bitmaps often pad rows. Passing `width * 4` for a padded image gives a sheared picture.

### 6. The Task Without Files: Loading Shaders From a Plain Task

```c fragment
/* WRONG in a task made with exec functions */
sh = ctx->CompileShaderTags(&err, W3DNTag_FileName, "PROGDIR:tex.vert.spv", TAG_DONE);

/* RIGHT: a process has loaded the file into memory before */
sh = ctx->CompileShaderTags(&err, W3DNTag_DataBuffer, data,
                            W3DNTag_DataSize, size, TAG_DONE);
```

**Why it fails**: `W3DNTag_FileName` works only in a DOS process.

---

## FAQ

**Can I use the shaders of an OpenGL program?** Often, after small changes: a `#version` that allows locations, a location for each variable, and a compilation with `glslangValidator -G`.

**Why SPIR-V and not GLSL?** Nova contains no GLSL compiler. The driver translates SPIR-V into the code of the GPU; [ogles2.library](opengl_es2.md) adds a compiler for GLSL in front of it.

**Do I have to swap bytes for the card?** No. Describe each buffer correctly, and the driver swaps when you unlock it, see [Step 3](#step-3-geometry-in-a-vertex-buffer).

---

## References

- Warp3D Nova SDK: `Warp3DNova/Context.h`, `Warp3DNova/Warp3DNova.h`; Autodoc `Warp3DNova.doc`; examples TextureCube, RenderToTex, DepthCube, BitMapCube, ShaderInfo
- `Readme` of Warp3D Nova 1.58 and 54.16: known limitations and change log
- `OpenGLES2.doc`: notes on texture formats of Southern Islands
- [glslang, Khronos reference compiler](https://github.com/KhronosGroup/glslang)
- [OpenGL ES Shading Language 3.10](https://registry.khronos.org/OpenGL/specs/es/3.1/GLSL_ES_Specification_3.10.pdf): layout qualifiers

## See Also

- [Warp3D Nova](warp3d_nova.md): contexts, render states, submission, errors
- [OpenGL ES 2](opengl_es2.md): the same work with GLSL at run time
- [3D Graphics Overview](3d_overview.md): which cards can run this

[^status]: The shaders were compiled and disassembled on a development host, the C code was compiled without warnings against the Nova headers.
[^order]: Stated in `Warp3DNova.doc` and confirmed by compiling such a shader. `ShaderGetOffset()` has its own entry there.
[^spirv]: Known limitations and change log in the Warp3D Nova readme. The error messages come from our own attempt.
[^compile]: `Warp3DNova.doc/CompileShader`, compared with `Warp3DNova/Warp3DNova.h`.
[^vbo]: `Warp3DNova.doc/VBOLock`. Mixed element sizes: known limitations of 1.58 and change log for 54.16, both in the readme.
[^dbo]: `Warp3DNova.doc`; the restriction to 32-bit types is in the readme, the unused uniform was tried with the compiler.
[^wide]: `Warp3DNova.doc/W3DN_GetTexFmtInfo`, tag `W3DNFmtTag_NativeTexture`, and `Warp3DNova.doc/TexUpdateImage`; the element formats are in `Warp3DNova/Warp3DNova.h`.
[^tex]: `Warp3DNova.doc/CreateTexture` for the byte order; `OpenGLES2.doc` for RGB on Southern Islands; the readme for floating-point textures.
[^unit]: `Warp3DNova.doc/BindShaderDataBuffer` for the copies, change log in the readme for HelloTriangle.
[^rtt]: `Warp3DNova.doc/FBBindBuffer` for the sizes of the attachments.
[^pitfalls]: Byte colors: `OpenGLES2.doc`. Equal depth values: `Warp3DNova.doc/SetViewport` and the readme. Destroying: `Warp3DNova.doc/DestroyTexture` and the readme.
