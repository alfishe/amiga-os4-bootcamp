[← Home](../README.md) · [3D Graphics](README.md)

# Warp3D Nova — Contexts, Buffers, Submission and Errors

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; Warp3DNova.library 1.68 with the 1.7x SDK headers; Radeon Southern Islands and Polaris

## Overview

Warp3D Nova is the 3D library for graphics cards with programmable shaders, that is, for Radeon cards of the Southern Islands and Polaris generations. A *shader* is a small program that runs on the card: a *vertex shader* computes where the corners of a triangle go, a *fragment shader* computes the color of each pixel inside. Nova loads your shaders, gives them data, and starts the GPU (Graphics Processing Unit).

The name suggests an update of [Warp3D](warp3d.md). It is not one: the two share no function, no structure and no driver. Warp3D takes a triangle and draws it. Nova takes programs, because newer cards no longer have the fixed functions that Warp3D switches on and off ([history](3d_overview.md#why-there-are-two-generations)).

The work of a program looks like this. You supply a vertex shader and a fragment shader as SPIR-V binaries, a compiled intermediate format. You put vertices and constants into **buffer objects**, describe everything else in **state objects**, and record draw calls into a queue. Nothing happens until you **submit** the queue to the GPU.

Nova hides little. It tells you when the GPU has finished, but it will not stop you from overwriting a buffer that is still being read. Its wrapper [OpenGL ES 2](opengl_es2.md) hides most of this and is the better start for most programs. Both belong to A-EON's [Enhancer Software](../16_updates/enhancer_software.md) and not to AmigaOS.

Objects, frames, synchronization and errors are the subject here. [Nova Shaders and Resources](nova_shaders_and_resources.md) then builds shaders, buffers and textures step by step. If you do not know yet which API fits your card, read the [3D Graphics Overview](3d_overview.md) first.

---

## Basic Use

A frame consists of recorded calls, one submission and, where needed, a wait:

```c fragment
/* Excerpt: ctx is a context with a frame buffer, a pipeline and buffers */
ctx->Clear(NULL, blue, &far_z, NULL);                /* recorded */
ctx->DrawElements(NULL, W3DN_PRIM_TRIANGLES, 0, 6, vbo, 2);
uint32 id = ctx->Submit(&err);                       /* now the GPU starts */
/* ... prepare the next frame in other buffers ... */
if (id != 0)
    err = ctx->WaitDone(id, 1000000);                /* at most one second */
```

`NULL` as the first parameter means the default set of states. The [complete program](#complete-example-clear-a-bitmap) shows how the context is made; the sections before it explain the parts.

---

## The Library and Its Drivers

```mermaid
graph TD
    A["Application"] -->|"IW3DNova methods"| L["Warp3DNova.library: find GPU, open driver"]
    A -->|"context->...()"| C["W3DN_Context"]
    L -->|"W3DN_CreateContext()"| C
    C --> D["W3DN_SI.library or W3DN_GCN.library"]
    D -->|"SPIR-V to GPU code"| SC["Shader compiler in the driver"]
    D -->|"video memory, command submission"| K["RadeonHD or RadeonRX driver"]
    K --> G["GPU"]
```

Warp3DNova.library finds the graphics card, opens the matching driver and hands out contexts; the 1.68 file is 28 KB long. The drivers in `LIBS:Warp3DNova/` are about a hundred times larger, because they contain the shader compiler. `W3DN_SI` serves Southern Islands; `W3DN_GCN` serves Polaris and was added with version 1.56 in July 2018.[^sizes]

### Two Calling Conventions in One API

The library has an ordinary interface, `struct Warp3DNovaIFace`, `"main"` version 1. The context is not an interface. It is a C structure full of function pointers, and you call `context->Clear(...)`. The first argument, the context itself, does **not** appear in the call: the pointers are declared `APICALL`, and the compiler passes the pointer in front of the arrow, as it does for every AmigaOS 4 interface.

```c sdk=Warp3DNova/Context.h
	/** Destroys this context.
	void APICALL (*Destroy)(struct W3DN_Context_s *self);
	uint32 APICALL (*Submit)(struct W3DN_Context_s *self, W3DN_ErrorCode *errCode);
```

So the call is `context->Destroy()`, not `context->Destroy(context)`. Compilers without support for this convention cannot use the headers directly.

---

## Finding a GPU and Creating a Context

`W3DN_GetGPUsList()`, `W3DN_GetScreenModeList()`, `W3DN_BestModeID()` and `W3DN_CreateContext()` share one set of tags. Each tag narrows the search:[^gpus]

| Tag | Meaning |
|---|---|
| `W3DNTag_Screen` | the GPU that shows this screen; NULL means the default public screen |
| `W3DNTag_ModeID` | the GPU behind this screen mode |
| `W3DNTag_BoardNum` | a graphics board number |
| `W3DNTag_ReqFeature` | a feature the GPU must have, for example `W3DN_Q_RENDERTOTEXTURE`; may appear several times |
| `W3DNTag_Min` | after a `W3DNTag_ReqFeature` with a number: the minimum |
| `W3DNTag_DesiredScreenWidth`, `W3DNTag_DesiredScreenHeight` | wanted size, matched within 10 percent; both are mandatory for `W3DN_BestModeID()` |
| `W3DNTag_GPU` | for `W3DN_GetScreenModeList()` and `W3DN_CreateContext()`: one entry of the GPU list |
| `W3DNTag_DriverType` | context only: `W3DN_DRIVER_BEST`, `W3DN_DRIVER_HARDWARE`, `W3DN_DRIVER_SOFTWARE` |

Ask for features **when creating the context**. The library then refuses a GPU that cannot do what you need, and you have one place to handle that, not twenty. Do not count on software rendering as a fallback: the examined installation contained no software driver, so `W3DN_DRIVER_BEST` amounts to a hardware driver.

Check the depth of the mode that `W3DN_BestModeID()` gives you. Before version 1.71 it returned an 8-bit mode, and 1.68 still has that bug.

---

## Render State Objects

```mermaid
graph TD
    RSO["Render state object (RSO)"] --> FBO["Frame buffer object: color, depth/stencil"]
    RSO --> SP["Shader pipeline: vertex + fragment shader"]
    RSO --> VA["Vertex attribute bindings"]
    RSO --> DB["Shader data buffer bindings"]
    RSO --> TU["Texture units: texture + sampler"]
    RSO --> ST["Viewport, scissor, depth, blend, cull"]
    VA --> VBO["Vertex buffer object (VBO)"]
    DB --> DBO["Data buffer object (DBO)"]
    M["Master RSO"] -.->|"frame buffer, viewport, scissor"| RSO
```

In OpenGL one part of a program breaks another by leaving a state behind. In Nova every function that sets or uses state takes a **render state object** (RSO) as its first parameter. NULL stands for the default RSO that each context has. Small programs use NULL everywhere; larger ones create one RSO for each material or pass, set it up once, and select it by passing it to the draw call.

### Master RSO

A *master RSO* shares the frame buffer, the viewport and the scissor. After `RSOSetMaster(rso, master)` these three come from the master, and the RSO's own values are ignored. A resized window then costs one update instead of fifty. To name the default RSO as a source or master, pass `W3DN_DEFAULT_RSO`, since NULL already means "no master".

### Several Tasks

Several tasks may render through one context if each uses its own RSOs; no semaphore is needed for the state. This is about state only. The documentation does not promise an order between queues filled by different tasks, and it was not tested here.[^rso]

### Frame Buffer Objects

A *frame buffer object* names the bitmaps or textures that receive the picture. The default one exists but is empty. Attach a color target and, if needed, a depth buffer with `FBBindBuffer()`:

| Attachment | Tag | Result |
|---|---|---|
| `W3DN_FB_COLOR_BUFFER_0` | `W3DNTag_BitMap` | render into a graphics.library bitmap |
| `W3DN_FB_COLOR_BUFFER_0` | `W3DNTag_Texture` | render into a texture (needs `W3DN_Q_RENDERTOTEXTURE`) |
| `W3DN_FB_DEPTH_STENCIL` | `W3DNTag_AllocDepthStencil` | let Nova allocate a private depth buffer |

The allocated depth buffer takes its size from the attached color buffer. Bind the color first, and bind both again after a resize. `FBGetStatus()` tells whether the combination is usable.

### Defaults That Surprise

The default viewport is a **2D mode**: no clipping, and the vertex shader outputs pixels. A 3D program must call `SetViewport()`. The origin is the **top left** corner, unlike OpenGL; pass `y = height` and a negative height to get OpenGL's orientation.

Depth **test** is off, but depth **write** is on. Culling and stencil are off. And the scissor limits `Clear()`, too.[^defaults]

---

## One Frame: Record, Submit, Wait

```mermaid
sequenceDiagram
    participant A as Application
    participant C as Context queue
    participant G as GPU
    participant W as Window
    A->>C: Clear(), DrawElements(), ...
    Note over C: recorded, not executed
    A->>C: id = Submit()
    C->>G: command buffer
    A->>W: BltBitMapRastPort(back buffer)
    Note over G: draws, then blits, in order
    A->>A: prepare the next frame in other buffers
    A->>G: WaitDone(id, timeout)
    G-->>A: W3DNEC_SUCCESS or W3DNEC_TIMEOUT
```

The draw calls only fill the queue; `Submit()` hands it to the GPU. The blit to the window can follow at once, and the wait comes last, when the program needs a buffer again.

---

## Submission and Synchronization

Draw calls go into a queue in the driver. Nothing reaches the GPU before `Submit()`, which returns a **submit ID**. IDs are the fences of Nova:

| Call | Behavior |
|---|---|
| `Submit(&err)` | sends the queue; returns the ID, or 0 for failure |
| `IsDone(id)` | TRUE if the GPU has passed this ID; does not wait |
| `WaitDone(id, timeout)` | waits; the timeout is in microseconds, 0 means forever |
| `WaitIdle(timeout)` | submits what is queued and waits until the GPU is idle |

An empty queue is not a failure. `Submit()` then sets `W3DNEC_QUEUEEMPTY` and returns the ID of the previous submission. Test the ID, not the error code, to decide about success.

You need a wait when the CPU reads something the GPU wrote, such as the bitmap in the example. You also need one before the CPU overwrites a buffer that a submitted draw call still reads. The API does not protect you here: "in use" is your knowledge. Either wait, or keep two or three copies of every dynamic buffer and rotate them.

```mermaid
stateDiagram-v2
    [*] --> Free
    Free --> Writing: DBOLock
    Writing --> Ready: BufferUnlock
    Ready --> InFlight: draw + Submit
    InFlight --> Free: IsDone / WaitDone
```

You need no wait for a hardware blit from the back buffer after `Submit()`, because the GPU executes both in order. If graphics.library performs the blit with the CPU, this does not hold.[^submit]

Use one submission for each frame or pass; the author of ogles2.library names the number of submissions as one of Nova's main costs. For the same reason do not call `WaitDone()` directly after every `Submit()`: CPU and GPU then take turns, and neither is busy for the whole frame. With two or three buffers in rotation, the CPU writes the next frame while the GPU still draws the present one:

<img src="assets/submit_turns_or_overlap.svg" width="980" alt="Two timing charts. With WaitDone directly after each Submit, the CPU waits while the GPU draws and the GPU idles while the CPU writes. With buffers A, B and C in rotation, the CPU writes frame 2 into B while the GPU draws frame 1 from A, and so on; both lanes stay filled">

*Taking turns above, overlapping below. The picture shows the principle: no times were measured, and it is not to scale.*[^turns]

---

## The Error Model

Functions that create something return a pointer and write a code through their first parameter, `errCode`, which may be NULL. All others return the code. There is no sticky error as in `glGetError()`. `W3DN_GetErrorString()` turns a code into text.

| Code | Typical cause |
|---|---|
| `W3DNEC_NODRIVER` | no GPU matched the tags, or no driver for it |
| `W3DNEC_UNSUPPORTED` | a feature or setting the GPU lacks |
| `W3DNEC_NOVRAM` | video memory exhausted; distinct from `W3DNEC_NOMEMORY` |
| `W3DNEC_ILLEGALBITMAP` | the bitmap lies on another card or in system memory |
| `W3DNEC_INCOMPLETEFRAMEBUFFER` | drawing before `FBBindBuffer()` |
| `W3DNEC_NOSHADERPIPELINE` | the RSO has no pipeline |
| `W3DNEC_MISSINGVERTEXARRAYS`, `W3DNEC_MISSINGSHADERDATABUFFERS` | the shader reads an input that is not bound |
| `W3DNEC_SHADERERRORS` | SPIR-V was not accepted; read the log |
| `W3DNEC_TIMEOUT` | `WaitDone()` gave up; the work may still finish |

Check **every** draw call in debug builds. Mistakes in the setup, such as a missing buffer, are reported there and not where the mistake was made. For more information, the developer versions of the libraries write messages to the serial debug output; the Enhancer package contains `.debug` files for the library and both drivers.[^errors]

---

## Complete Example: Clear a Bitmap

The program opens the library, creates a context, clears an off-screen bitmap and reads one pixel back. It needs no shaders.

```c
/* nova_clear.c: create a Nova context, clear an off-screen bitmap, wait. */
#include <exec/exec.h>
#include <graphics/gfx.h>
#include <intuition/screens.h>
#include <Warp3DNova/Warp3DNova.h>
#include <Warp3DNova/Context.h>
#include <interfaces/Warp3DNova.h>
#include <proto/exec.h>
#include <proto/graphics.h>
#include <proto/intuition.h>
#include <stdio.h>

#define SIZE 256

static struct Warp3DNovaIFace *IW3DNova;

static int check(const char *what, W3DN_ErrorCode err)
{
    if (err == W3DNEC_SUCCESS)
        return 1;
    printf("%s: %s (%d)\n", what, IW3DNova->W3DN_GetErrorString(err), (int)err);
    return 0;
}

static void render(W3DN_Context *ctx, struct BitMap *bm)
{
    const float blue[4] = { 0.0f, 0.0f, 1.0f, 1.0f };
    const double far_z = 1.0;
    W3DN_ErrorCode err;
    uint32 id;

    /* NULL as frame buffer or render state means "the default one".
       Color first: the depth buffer takes its size from it. */
    err = ctx->FBBindBufferTags(NULL, W3DN_FB_COLOR_BUFFER_0,
                                W3DNTag_BitMap, bm, TAG_DONE);
    if (!check("bind color", err))
        return;
    err = ctx->FBBindBufferTags(NULL, W3DN_FB_DEPTH_STENCIL,
                                W3DNTag_AllocDepthStencil, W3DNPF_DEPTH,
                                TAG_DONE);
    if (!check("bind depth", err) ||
        !check("status", ctx->FBGetStatus(NULL)))
        return;

    /* negative height: y grows upward, as in OpenGL */
    ctx->SetViewport(NULL, 0.0, SIZE, SIZE, -SIZE, 0.0, 1.0);
    if (!check("clear", ctx->Clear(NULL, blue, &far_z, NULL)))
        return;

    id = ctx->Submit(&err);
    if (id == 0) {
        check("submit", err);
        return;
    }
    err = ctx->WaitDone(id, 1000000);       /* one second, in microseconds */
    if (check("wait", err)) {
        struct RastPort rp;

        IGraphics->InitRastPort(&rp);
        rp.BitMap = bm;
        printf("pixel 0x%08lx\n",
               (unsigned long)IGraphics->ReadPixelColor(&rp, 8, 8));
    }
}

int main(void)
{
    struct Library *base = IExec->OpenLibrary("Warp3DNova.library", 1);
    struct Screen *scr = NULL;
    struct BitMap *bm = NULL;
    W3DN_Context *ctx = NULL;
    W3DN_ErrorCode err = W3DNEC_SUCCESS;

    if (base != NULL)
        IW3DNova = (struct Warp3DNovaIFace *)
            IExec->GetInterface(base, "main", 1, NULL);
    if (IW3DNova == NULL) {
        printf("Warp3D Nova is not installed\n");
        goto out;
    }
    scr = IIntuition->LockPubScreen(NULL);
    if (scr == NULL)
        goto out;

    ctx = IW3DNova->W3DN_CreateContextTags(&err,
              W3DNTag_Screen, scr,
              W3DNTag_DriverType, W3DN_DRIVER_HARDWARE,
              TAG_DONE);
    if (ctx == NULL) {
        check("context", err);
        goto out;
    }
    printf("%s on board %lu\n", ctx->drvName, (unsigned long)ctx->boardNum);

    bm = IGraphics->AllocBitMapTags(SIZE, SIZE,
             IGraphics->GetBitMapAttr(scr->RastPort.BitMap, BMA_DEPTH),
             BMATags_Friend, scr->RastPort.BitMap,
             BMATags_Displayable, TRUE,
             TAG_DONE);
    if (bm != NULL)
        render(ctx, bm);

out:
    if (ctx != NULL)
        ctx->Destroy();                     /* frees all objects of the context */
    if (bm != NULL)
        IGraphics->FreeBitMap(bm);
    if (scr != NULL)
        IIntuition->UnlockPubScreen(NULL, scr);
    if (IW3DNova != NULL)
        IExec->DropInterface((struct Interface *)IW3DNova);
    if (base != NULL)
        IExec->CloseLibrary(base);
    return 0;
}
```

> [!NOTE]
> The part after the context has never been executed here. The emulated machine has an R200 class card, for which Nova has no driver, and the program ends with `context: no driver (5)`, which is `W3DNEC_NODRIVER`, with Nova 1.68 and with 54.16.[^program]

---

## Limits and Versions

Both drivers implement only a subset of SPIR-V, and there are no boolean uniforms. A data buffer object (DBO) holds 32-bit data only. Southern Islands has no RGB textures with 8 bits for each channel. Vertex attributes shorter than four components are filled with (0, 0, 0, 1) since 1.47.

Older versions had two more problems worth knowing. Before 1.59, arrays with different element sizes could not be mixed in one vertex buffer object (VBO), and follow-up corrections came until 1.64. On an RX 570 or 580, versions before 1.84, and again 54.1 to 54.3, cause freezes and corruption.[^limits]

Testing for a version takes care, because the numbers jump. The 1.x series ends with 1.85, and the edition in Enhancer Software 2.2 is 54.16. The two lines overlap: 54.1 (3.3.2021) is older than 1.85 (28.4.2021, announced in June). `OpenLibrary("Warp3DNova.library", 1)` accepts all of them. For a fix that came with 1.71, test `lib_Version > 1 || lib_Revision >= 71`. For the correction for RX 570/580, 54.1 to 54.3 must fail the test too. [Enhancer Software](../16_updates/enhancer_software.md) lists the versions release by release.[^versions]

The two lines of version numbers by date:

```mermaid
timeline
    2018 to 2019 : July 2018, 1.56, W3DN_GCN for Polaris
                 : December 2019, 1.68
    2021 : March, 54.1
         : April, 1.85, the last of 1.x
    2022 : April, 54.16, in Enhancer Software 2.2
```

---

## When to Use Nova, and When Not

| Use Nova | Use something else |
|---|---|
| You write an engine and want explicit control over buffers and waits | You port OpenGL code: take [ogles2](opengl_es2.md), GL4ES or Mesa |
| You render from several tasks | You need cards older than Southern Islands: take [Warp3D](warp3d.md) |
| You ship shaders as binaries, compiled from GLSL (OpenGL Shading Language) or HLSL (its Direct3D counterpart) | You must compile GLSL at run time: ogles2 contains a compiler |

---

## Best Practices

1. State the features you need when you create the context.
2. Bind color first, then depth, and bind both again after each resize.
3. Call `SetViewport()` before you draw anything in 3D.
4. Create one RSO for each material or pass, with a common master for frame buffer and viewport.
5. Submit once for each frame or pass.
6. Keep two or three copies of every buffer that changes, and ask `IsDone()` before you reuse one.
7. Check the result of every draw call in debug builds.
8. End every tag list with `TAG_DONE`.
9. Test versions by version and revision, and refuse 54.1 to 54.3 on an RX 570 or 580.

---

## Pitfalls

### 1. The Second Self: Passing the Context as a Parameter

```c fragment
/* WRONG: the prototype in the header shows "self", the call must not */
context->Destroy(context);          /* too many arguments */

/* RIGHT */
context->Destroy();
```

**Why it fails**: `APICALL` adds the pointer.

### 2. The Endless List: Tags Without `TAG_DONE`

```c fragment
/* WRONG: excerpt */
ctx->FBBindBufferTags(NULL, W3DN_FB_COLOR_BUFFER_0, W3DNTag_BitMap, bm);

/* RIGHT */
ctx->FBBindBufferTags(NULL, W3DN_FB_COLOR_BUFFER_0, W3DNTag_BitMap, bm, TAG_DONE);
```

**Why it fails**: `FBBindBufferTags()`, `DBOSetBufferTags()` and `CompileShaderTags()` all end in "...". The compiler cannot see a missing terminator, and the function then reads tags from the stack. The SDK readme mentions that its own examples had this mistake. Look here first if a call works in one build and fails in another.

### 3. The Overtaken GPU: Overwriting a Buffer That Is in Flight

```c fragment
/* WRONG: excerpt. The same buffer in every frame */
lock = ctx->DBOLock(&err, dbo, 0, 0);

/* RIGHT: a ring of three; id[] holds the submit ID that used each buffer */
n = (n + 1) % 3;
if (id[n] != 0 && !ctx->IsDone(id[n]))
    ctx->WaitDone(id[n], 0);
lock = ctx->DBOLock(&err, dbo[n], 0, 0);
```

**Why it fails**: the program writes new matrices without a wait. It works while the GPU is faster than the CPU, then objects jump in complex scenes.

### 4. The Silent Screen: Nothing Appears, No Error

Is `SetViewport()` called? The default is pixel coordinates. Is the picture upside down, so that your culling removes everything? Is the depth test on while the depth buffer was never cleared? Did you call `Submit()`? Check in this order. A longer list is in [Nova Shaders and Resources](nova_shaders_and_resources.md#checklist-nothing-on-the-screen).

### 5. The Old Depth: Rebinding Only the Color Bitmap

```c fragment
/* WRONG: excerpt, after a resize */
ctx->FBBindBufferTags(NULL, W3DN_FB_COLOR_BUFFER_0, W3DNTag_BitMap, bm, TAG_DONE);

/* RIGHT: the depth buffer again as well */
ctx->FBBindBufferTags(NULL, W3DN_FB_COLOR_BUFFER_0, W3DNTag_BitMap, bm, TAG_DONE);
ctx->FBBindBufferTags(NULL, W3DN_FB_DEPTH_STENCIL,
                      W3DNTag_AllocDepthStencil, W3DNPF_DEPTH, TAG_DONE);
```

**Why it fails**: the private depth buffer keeps the old dimensions.

### 6. The Phantom Methods: Names in the Autodoc That Do Not Exist

The introduction of the autodoc mentions `CreateTextureSampler()`, `UnlockBuffer()` and `DestroyContext()`. The methods are `CreateTexSampler()`, `BufferUnlock()` and `Destroy()`. Its example for `BufferUnlock()` also passes wrong arguments; the correct form is `BufferUnlock(lock, writeOffset, writeSize)`. When both differ, the header is right.[^names]

---

## Compared With Other APIs

| Nova | OpenGL | Vulkan | Where the comparison ends[^others] |
|---|---|---|---|
| render state object | vertex array object, program binding and most of the global state in one | pipeline plus descriptor sets | `NULL` is a valid object, the default one |
| shader pipeline from SPIR-V | program from GLSL | pipeline from SPIR-V | two stages only: vertex and fragment |
| VBO, DBO | vertex buffer, uniform buffer | buffers in memory you allocate | the driver tracks video memory for you |
| `Submit()`, submit ID | `glFlush()`, sync objects | `vkQueueSubmit()`, fences | no command buffer objects, and no queues to choose from |
| `WaitDone()` | `glClientWaitSync()` | `vkWaitForFences()` | nobody checks whether a buffer is in use |
| returned error code | `glGetError()` | `VkResult` | no sticky error |

If you come from Vulkan, SPIR-V and submission look familiar. Missing are command buffer objects, descriptor sets, barriers, memory allocation and queues to choose from.

If you come from Warp3D, you will not find a hardware lock. Your program cannot stop the desktop by holding one, but you must know when the GPU is finished.

---

## FAQ

**Does Nova run my old Warp3D program?** No. The separate driver NovaBridge connects the two, see [Bridges and Newer Paths](3d_overview.md#bridges-and-newer-paths).

**Can I pass GLSL source to Nova?** No, it takes SPIR-V. Compile during your build, or use [ogles2](opengl_es2.md), which contains a compiler.

**Is there software rendering without a supported card?** Do not count on it: the examined installation contained no software driver.

---

## References

- Warp3D Nova SDK: `Warp3DNova/Warp3DNova.h`, `Warp3DNova/Context.h`, `interfaces/Warp3DNova.h`; Autodoc `Warp3DNova.doc`; examples HelloTriangle, Gears, RenderToTex
- `Readme` and `W3DN_SI_Readme` of the Warp3D Nova documentation (Hans de Ruiter, A-EON Technology)
- [Warp3D Nova 1.85, amiga-news.de, June 2021](https://amiga-news.de/en/news/AN-2021-06-00030-EN.html)
- [Warp3D Nova, wiki.amiga.org, archived copy](https://web.archive.org/web/20250415013314/https://wiki.amiga.org/index.php/Warp3D_Nova): list of supported cards
- [SPIR-V specification, Khronos](https://registry.khronos.org/SPIR-V/)

## See Also

- [Nova Shaders and Resources](nova_shaders_and_resources.md): the practical companion of this article
- [OpenGL ES 2](opengl_es2.md): the wrapper over Nova
- [3D Graphics Overview](3d_overview.md): cards, drivers and alternatives
- [Warp3D](warp3d.md): the older API

[^sizes]: Sizes of version 1.68: 3.5 MB for each driver on the examined system, 2.7 MB in beta 29 of Enhancer Software 2.0, which is another build with the same version number. The classes of a SPIR-V parser are visible in W3DN_SI.library. Polaris support: change log in the Warp3D Nova readme.
[^gpus]: `Warp3DNova.doc/W3DN_GetGPUsList` and `W3DN_BestModeID`.
[^rso]: `Warp3DNova.doc` for the render states and threads, `Warp3DNova/Context.h` for the default RSO as master.
[^defaults]: `Warp3DNova.doc`, for the viewport and its orientation the entry `SetViewport`.
[^program]: Compiled without warnings against the Nova headers and SDK 54.25, run on the emulated X5000.
[^submit]: `Warp3DNova.doc/Submit`; the order of draw and blit is noted in the HelloTriangle example of the SDK.
[^turns]: Drawn from the rules in `Warp3DNova.doc/WaitDone` and `IsDone`. The remark on submissions is in `OpenGLES2.doc`.
[^errors]: Codes from `Warp3DNova/Warp3DNova.h`. The causes combine its comments with the function descriptions; not all have been provoked here. The `.debug` files are in Enhancer Software 2.2.
[^limits]: Warp3D Nova readme in the versions for 1.58 and 54.16, with known issues and change log. The newer one lists the limits on 32-bit data, boolean uniforms and SPIR-V for both drivers, W3DN_SI and W3DN_GCN. RGB textures: `OpenGLES2.doc`.
[^versions]: Dates from the readme for 54.16, the announcement of 1.85 from amiga-news.de (see References).
[^names]: `Warp3DNova.doc` compared with `Warp3DNova/Context.h`.
[^others]: [OpenGL 4.6](https://registry.khronos.org/OpenGL/specs/gl/glspec46.core.pdf) and [Vulkan 1.0](https://registry.khronos.org/vulkan/specs/1.0/html/vkspec.html).
