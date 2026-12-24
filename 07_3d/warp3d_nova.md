[← Home](../README.md) · [3D Graphics](README.md)

# Warp3D Nova — Contexts, Buffers, Submission and Errors

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE; Warp3DNova.library 1.68 with the 1.7x SDK headers; Radeon Southern Islands and Polaris

## Overview

Warp3D Nova is the native 3D API for graphics cards that have programmable shaders. It has no fixed pipeline. You supply a vertex shader and a fragment shader as SPIR-V binaries, put vertices and constants into **buffer objects**, describe everything else in **state objects**, record draw calls into a queue, and **submit** the queue to the GPU (Graphics Processing Unit).

The name suggests an update of [Warp3D](warp3d.md). It is not one: the two share no function, no structure and no driver. It is also not a part of AmigaOS, but of A-EON's [Enhancer Software](../16_updates/enhancer_software.md).

This article explains the object model, one frame from start to end, the synchronization rules and the error model. Shaders, buffers and textures are treated step by step in [Nova Shaders and Resources](nova_shaders_and_resources.md). If you do not need this level, [OpenGL ES 2](opengl_es2.md) runs on top of Nova and hides most of it.

---

## Architecture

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

**Warp3DNova.library is small.** It finds the graphics card, opens the matching driver and hands out contexts; the 1.68 file is 28 KB long. The drivers in `LIBS:Warp3DNova/` are 3.5 MB each and contain the shader compiler [RE module sizes and SPIR-V parser classes of W3DN_SI.library]. `W3DN_SI` serves Southern Islands; `W3DN_GCN` serves Polaris and was added with version 1.56 in July 2018 [AutoDoc Warp3D Nova Readme].

### Two calling conventions in one API

The library has an ordinary interface, `struct Warp3DNovaIFace`, `"main"` version 1. The context is not an interface. It is a C structure full of function pointers, and you call `context->Clear(...)`. The first argument, the context itself, does **not** appear in the call: the pointers are declared `APICALL`, and the compiler passes the pointer in front of the arrow, as it does for every AmigaOS 4 interface.

```c sdk=Warp3DNova/Context.h
	/** Destroys this context.
	void APICALL (*Destroy)(struct W3DN_Context_s *self);
	uint32 APICALL (*Submit)(struct W3DN_Context_s *self, W3DN_ErrorCode *errCode);
```

So the call is `context->Destroy()`, not `context->Destroy(context)`. Compilers without support for this convention cannot use the headers directly.

---

## Finding a GPU and Creating a Context

`W3DN_GetGPUsList()`, `W3DN_GetScreenModeList()`, `W3DN_BestModeID()` and `W3DN_CreateContext()` share one set of tags. Each tag narrows the search [AutoDoc Warp3DNova.doc/W3DN_GetGPUsList]:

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

Ask for features **when creating the context**. The library then refuses a GPU that cannot do what you need, and you have one place to handle that, not twenty. No software driver was found on the reference volume, so `W3DN_DRIVER_BEST` amounts to a hardware driver there [RE directory contents].

`W3DN_BestModeID()` returned an 8-bit mode before version 1.71 [AutoDoc Warp3DNova.doc/W3DN_BestModeID]. Version 1.68 of the reference volume has that bug; check the depth of the mode you get.

---

## The Object Model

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

**State is an object, not a global.** In OpenGL one part of a program breaks another by leaving a state behind. In Nova every function that sets or uses state takes a render state object as its first parameter. NULL stands for the **default RSO** that each context has. Small programs use NULL everywhere; larger ones create one RSO for each material or pass, set it up once, and select it by passing it to the draw call.

**A master RSO** shares the frame buffer, the viewport and the scissor. After `RSOSetMaster(rso, master)` these three come from the master, and the RSO's own values are ignored. A resized window then costs one update instead of fifty. To name the default RSO as a source or master, pass `W3DN_DEFAULT_RSO`, since NULL already means "no master" [SDK Warp3DNova/Context.h].

**Threads.** Several tasks may render through one context if each uses its own RSOs; no semaphore is needed for the state [AutoDoc Warp3DNova.doc]. This is about state only. The documentation does not promise an order between queues filled by different tasks, and it was not tested here.

**Frame buffer objects.** The default frame buffer object exists but is empty. Attach a color target and, if needed, a depth buffer with `FBBindBuffer()`:

| Attachment | Tag | Result |
|---|---|---|
| `W3DN_FB_COLOR_BUFFER_0` | `W3DNTag_BitMap` | render into a graphics.library bitmap |
| `W3DN_FB_COLOR_BUFFER_0` | `W3DNTag_Texture` | render into a texture (needs `W3DN_Q_RENDERTOTEXTURE`) |
| `W3DN_FB_DEPTH_STENCIL` | `W3DNTag_AllocDepthStencil` | let Nova allocate a private depth buffer |

The allocated depth buffer takes its size from the attached color buffer. Bind the color first, and bind both again after a resize. `FBGetStatus()` tells whether the combination is usable.

### Defaults that surprise

- Depth **test** is off, depth **write** is on. Culling and stencil are off.
- The default viewport is a **2D mode**: no clipping, and the vertex shader outputs pixels. A 3D program must call `SetViewport()`.
- The origin is the **top left** corner, unlike OpenGL. Pass `y = height` and a negative height to get OpenGL's orientation [AutoDoc Warp3DNova.doc/SetViewport].
- The scissor limits `Clear()`, too.

---

## One Frame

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

A complete program that performs the first half, without shaders:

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

It compiles without warnings against the Nova headers and SDK 54.25. It was run on the emulated X5000 of this knowledge base, which has an R200 class card. Nova has no driver for that, and the program ends with `context: no driver (5)`, which is `W3DNEC_NODRIVER`, with Nova 1.68 and with 54.16 [Live]. **The part after the context has never been executed here.**

---

## Submission and Synchronization

Draw calls go into a queue in the driver. Nothing reaches the GPU before `Submit()`, which returns a **submit ID**. IDs are the fences of Nova:

| Call | Behavior |
|---|---|
| `Submit(&err)` | sends the queue; returns the ID, or 0 for failure |
| `IsDone(id)` | TRUE if the GPU has passed this ID; does not wait |
| `WaitDone(id, timeout)` | waits; the timeout is in microseconds, 0 means forever |
| `WaitIdle(timeout)` | submits what is queued and waits until the GPU is idle |

An empty queue is not a failure. `Submit()` then sets `W3DNEC_QUEUEEMPTY` and returns the ID of the previous submission [AutoDoc Warp3DNova.doc/Submit]. Test the ID, not the error code, to decide about success.

**What needs a wait:**

- The CPU reads something the GPU wrote, such as the bitmap in the example.
- The CPU overwrites a buffer that a submitted draw call still reads. The API does not protect you here: "in use" is your knowledge. Either wait, or keep two or three copies of every dynamic buffer and rotate them.

**What needs none:** a hardware blit from the back buffer after `Submit()`. The GPU executes both in order, as the HelloTriangle example of the SDK notes. If graphics.library performs the blit with the CPU, this does not hold.

```mermaid
stateDiagram-v2
    [*] --> Free
    Free --> Writing: DBOLock
    Writing --> Ready: BufferUnlock
    Ready --> InFlight: draw + Submit
    InFlight --> Free: IsDone / WaitDone
```

Use one submission for each frame or pass. The author of ogles2.library names the number of submissions as one of Nova's main costs [AutoDoc OpenGLES2.doc]. For the same reason do not call `WaitDone()` directly after every `Submit()`: CPU and GPU then take turns, and neither is busy for the whole frame. With two or three buffers in rotation, the CPU writes the next frame while the GPU still draws the present one:

<img src="assets/submit_turns_or_overlap.svg" width="980" alt="Two timing charts. With WaitDone directly after each Submit, the CPU waits while the GPU draws and the GPU idles while the CPU writes. With buffers A, B and C in rotation, the CPU writes frame 2 into B while the GPU draws frame 1 from A, and so on; both lanes stay filled">

*Drawn from the rules in this section [AutoDoc Warp3DNova.doc/WaitDone, IsDone]. Qualitative: no times were measured, not to scale.*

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

The causes in the second column combine the comments in the header with the function descriptions [SDK Warp3DNova/Warp3DNova.h]. Not all have been provoked here.

Check **every** draw call in debug builds. Mistakes in the setup, such as a missing buffer, are reported there and not where the mistake was made. For more information, the developer versions of the libraries write messages to the serial debug output; the Enhancer package contains `.debug` files for the library and both drivers [RE file list of Enhancer Software 2.2].

---

## Limits to Know

| Limit | Source |
|---|---|
| Before 1.59: arrays with different element sizes cannot be mixed in one VBO. Follow-up corrections until 1.64 | Readme for 1.58, known issues; Readme for 54.16, change log |
| A DBO holds 32-bit data only | Readme for 1.58 and 54.16 |
| No boolean uniforms; only a subset of SPIR-V is supported | Readme for 1.58 and 54.16 |
| Vertex attributes shorter than four components are filled with (0, 0, 0, 1) since 1.47 | Readme change log |
| No RGB textures with 8 bits for each channel on Southern Islands | [AutoDoc OpenGLES2.doc] |
| Freezes and corruption on RX 570/580 before 1.84, and in 54.1 to 54.3 | Readme for 54.16, change log |

The first four come from the readme that is installed with Nova [AutoDoc Warp3D Nova Readme], in the versions for 1.58 and for 54.16. The newer one lists the second and third as limits of both drivers, W3DN_SI and W3DN_GCN, and no longer has the first.

Version numbers jump: the 1.x series ends with 1.85, which was announced in June 2021 [Web 1], and the edition in Enhancer Software 2.2 is 54.16 [RE module version strings]. The two lines overlap: 54.1 (3.3.2021) is older than 1.85 (28.4.2021) [AutoDoc Warp3D Nova Readme for 54.16]. The versions release by release: [Enhancer Software](../16_updates/enhancer_software.md). `OpenLibrary("Warp3DNova.library", 1)` accepts all of them. For a fix that came with 1.71, test `lib_Version > 1 || lib_Revision >= 71`. For the correction for RX 570/580, 54.1 to 54.3 must fail the test too.

---

## When to Use Nova

| Use Nova | Use something else |
|---|---|
| You write an engine and want explicit control over buffers and waits | You port OpenGL code: take [ogles2](opengl_es2.md), GL4ES or Mesa |
| You render from several tasks | You need cards older than Southern Islands: take [Warp3D](warp3d.md) |
| You ship shaders as binaries, compiled from GLSL (OpenGL Shading Language) or HLSL (its Direct3D counterpart) | You must compile GLSL at run time: ogles2 contains a compiler |

---

## Pitfalls

### 1. Passing the context as a parameter

Wrong:

```c fragment
/* the prototype in the header shows "self", the call must not */
context->Destroy(context);          /* too many arguments */
```

Why: `APICALL` adds the pointer. Right: `context->Destroy();`.

### 2. A tag list without `TAG_DONE`

`FBBindBufferTags()`, `DBOSetBufferTags()` and `CompileShaderTags()` all end in "...". The compiler cannot see a missing terminator, and the function then reads tags from the stack. The SDK readme mentions that its own examples had this mistake. Look here first if a call works in one build and fails in another.

### 3. Overwriting a buffer that is in flight

The program writes new matrices into the same DBO each frame without a wait. It works while the GPU is faster than the CPU, then objects jump in complex scenes. Use a ring of buffers and check `IsDone()` before you reuse one.

### 4. Nothing appears, no error

Check in this order: is `SetViewport()` called (the default is pixel coordinates)? Is the picture upside down and your culling removes everything? Is the depth test on while the depth buffer was never cleared? Did you call `Submit()`?

### 5. The depth buffer has the old size

After a resize only the color bitmap was rebound. The private depth buffer keeps the old dimensions. Bind `W3DN_FB_DEPTH_STENCIL` with `W3DNTag_AllocDepthStencil` again.

### 6. Names in the Autodoc that do not exist

The introduction of the Autodoc mentions `CreateTextureSampler()`, `UnlockBuffer()` and `DestroyContext()`. The methods are `CreateTexSampler()`, `BufferUnlock()` and `Destroy()` [SDK Warp3DNova/Context.h]. The Autodoc example for `BufferUnlock()` also passes wrong arguments; the correct form is `BufferUnlock(lock, writeOffset, writeSize)`. When both differ, the header is right.

---

## For Programmers from Other Systems

- **OpenGL:** an RSO is a vertex array object, a program binding and most of the global state in one. There is no `glGetError()`, and `NULL` is a valid object, the default one.
- **Vulkan:** SPIR-V and submission look familiar. Missing are command buffer objects, descriptor sets, barriers, memory allocation and queues to choose from. The driver tracks video memory for you, but not whether a buffer is in use.
- **Warp3D:** there is no hardware lock. You never freeze the system, but you must know when the GPU is finished.

---

## References

- Warp3D Nova SDK: `Warp3DNova/Warp3DNova.h`, `Warp3DNova/Context.h`, `interfaces/Warp3DNova.h`; Autodoc `Warp3DNova.doc`; examples HelloTriangle, Gears, RenderToTex
- `Readme` and `W3DN_SI_Readme` of the Warp3D Nova documentation (Hans de Ruiter, A-EON Technology)
- [Web 1] [Warp3D Nova 1.85, amiga-news.de, June 2021](https://amiga-news.de/en/news/AN-2021-06-00030-EN.html)
- [Warp3D Nova, wiki.amiga.org](https://wiki.amiga.org/index.php/Warp3D_Nova): list of supported cards [Web]
- [SPIR-V specification, Khronos](https://registry.khronos.org/SPIR-V/)

## See Also

- [Nova Shaders and Resources](nova_shaders_and_resources.md): the practical companion of this article
- [OpenGL ES 2](opengl_es2.md): the wrapper over Nova
- [3D Graphics Overview](3d_overview.md): cards, drivers and alternatives
- [Warp3D](warp3d.md): the older API
