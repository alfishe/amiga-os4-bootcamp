[← Home](../README.md) · [3D Graphics](README.md)

# 3D Graphics Overview — Four APIs, Two Hardware Generations

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE, SDK 54.25; Warp3D 53, Warp3D Nova 1.68 and later, ogles2.library 2.11 and later, MiniGL 2.21 and later

## Overview

A 3D graphics API lets a program describe a scene as triangles and leaves the drawing to the graphics card. AmigaOS 4 has four of them: **Warp3D**, **MiniGL**, **Warp3D Nova** and **OpenGL ES 2** (`ogles2.library`). This article explains what each one does, which graphics cards it needs, and how a program finds out what the machine can do.

You need a 3D API for games, model viewers and everything else that draws many textured triangles in motion. For windows, icons and scaled pictures you do not: graphics.library does that, see [Compositing](../06_graphics/compositing.md).

**The graphics card decides which of the four your program can use, not the version of AmigaOS.** All the 3D libraries can be installed on one volume and open without an error, and some of them will still be unable to draw a triangle, because none of their drivers knows the card in the machine.

The supported cards belong to two generations. Each has its own low-level API, and an OpenGL-like library on top of it:

- On **older cards** (Permedia 2, Voodoo 3 to 5, and Radeon models such as the 7000, 9000 and 9250) you use Warp3D, or MiniGL if you want a subset of OpenGL 1.x.
- On **Southern Islands and Polaris cards** (most of the Radeon HD 7700 to 7900, and Radeon RX models such as the 460 and 580) you use Warp3D Nova, or `ogles2.library` if you want OpenGL ES 2.

A program that runs on other people's machines cannot know the card in advance. It must ask for a driver or a context [at run time](#finding-out-at-run-time), and must have an answer for "no".

Some terms used in all articles of this section: a *vertex* is a corner of a triangle, a *texture* is an image that is put on it, a *shader* is a small program that runs on the card, and a *context* is the object that connects a program, a driver and a bitmap to draw into.

---

## From the Program to the Card

```mermaid
graph TD
    A["OpenGL 1.x program"] --> M["minigl.library"]
    B["Warp3D program"] --> W["Warp3D.library"]
    C["OpenGL ES 2 program"] --> E["ogles2.library"]
    D["Nova program"] --> N["Warp3DNova.library"]
    A2["OpenGL 1.x / 2.x program"] --> G["GL4ES"]
    M --> W
    G --> E
    E --> N
    W --> WD["W3D_Permedia2, W3D_Avenger, W3D_Napalm, W3D_Radeon, W3D_R200"]
    N --> ND["W3DN_SI, W3DN_GCN"]
    WD --> OC["Permedia 2, Voodoo 3-5, Radeon R100/R200"]
    ND --> NC["Radeon Southern Islands, Polaris"]
```

*From the program at the top to the card at the bottom. GL4ES is a translation layer for programs written for desktop OpenGL.*

---

## Which Card Runs What

| Card family | 2D driver it needs | Warp3D, MiniGL | Nova, OpenGL ES 2 | The 3D driver comes with |
|---|---|---|---|---|
| Permedia 2 | `3DLabsPermedia2.chip` | yes | no | AmigaOS |
| Voodoo 3, 4, 5 | `3dfxVoodoo.chip` | yes | no | AmigaOS |
| Radeon R100 (7000) and R200 (9000, 9250 and relatives) | `ATIRadeon.chip` | yes | no | AmigaOS |
| Radeon R300 to R500 | `ATIRadeon.chip` for the R300, `RadeonHD.chip` from the X1300 on | no driver found; the header only reserves `W3D_CHIP_RADEON_R300` | no | – |
| Radeon HD before Southern Islands | `RadeonHD.chip` up to 3.x | no driver found; the header only reserves `W3D_CHIP_EVERGREEN` | no | – |
| Radeon HD 7700 to 7900 except 7790, R7 240/250/265, R9 270/280 | `RadeonHD.chip` | only with the separate `W3D_SI` or NovaBridge driver | yes, `W3DN_SI` | Enhancer Software 1.3 or later |
| Radeon RX 460, 470, 480, 540, 550, 560, 560D, 570, 580 | `RadeonRX.chip` | only with NovaBridge | yes, `W3DN_GCN` | Enhancer Software 1.4 or 2.2, **not 1.5**, or the separate Graphics Upgrade; an RX 570 or 580 needs Nova 1.84 or 54.4 at least |

The cards of the last two rows are the ones an X5000 is normally used with: RadeonHD.chip is the default driver of its system disc. AmigaOS alone has no 3D driver for either row; which cards owners really have is not recorded in this base. The exact releases and what a program may assume without the package are in [Enhancer Software](../16_updates/enhancer_software.md#what-a-program-may-assume-without-the-package); the 2D drivers of the two rows, their versions and the cards they accept are in [RadeonHD and RadeonRX Drivers](../06_graphics/radeon_hd_and_rx_drivers.md), those of the older cards in [Graphics Drivers](../06_graphics/graphics_drivers.md).

`W3D_SI` and NovaBridge are additional Warp3D drivers, sold separately, that let old programs run on newer cards. They are described under [Bridges and Newer Paths](#bridges-and-newer-paths).

A working desktop says nothing about 3D. The 2D driver can support a chip for which neither Warp3D nor Nova has a driver, and such a machine has a perfect desktop and no 3D at all.[^cards]

---

## Choosing an API

For a port, the version of OpenGL in the source code usually settles the question. For a new program, start from the cards that must work.

```mermaid
graph TD
    S{"New code or a port?"}
    S -->|"port"| P{"What does it use?"}
    S -->|"new"| H{"Which cards must work?"}
    P -->|"OpenGL 1.x"| PM["MiniGL"]
    P -->|"OpenGL 2.x, shaders"| PG["GL4ES or Mesa"]
    P -->|"OpenGL ES 2"| PE["ogles2"]
    H -->|"R200 and older"| HW["Warp3D or MiniGL"]
    H -->|"Southern Islands, Polaris"| HN["ogles2; Nova for full control"]
    H -->|"both"| HB["MiniGL, or two back ends"]
```

MiniGL covers both generations only where one of the two additional Warp3D drivers is installed on the newer cards. GL4ES and Mesa both bring desktop OpenGL to Southern Islands and Polaris. They differ in what the user must have installed, in the OpenGL level and in the limits of their shader support; [Choosing a Path for a Port](sdl_gl4es_mesa.md#choosing-a-path-for-a-port) puts them and ogles2 side by side with the criterion for each. The table gives the reasons for each choice.

| Your situation | Choose | Why |
|---|---|---|
| Porting an OpenGL 1.x game or tool | [MiniGL](minigl.md) | the source compiles with few changes; matrices, lighting and clipping are done for you |
| Porting code with shaders in GLSL (OpenGL Shading Language) | [ogles2](opengl_es2.md) if the renderer is or can become OpenGL ES 2; [GL4ES](sdl_gl4es_mesa.md#gl4es) for desktop OpenGL 2.x with simple shaders; [Mesa](sdl_gl4es_mesa.md#mesa) for OpenGL 3 and later | MiniGL has no shader functions at all. ogles2 and GL4ES need the same installation at the user's end; Mesa needs more |
| Porting an SDL game | the SDL 2 or SDL 3 port, with the OpenGL library chosen by the version the program asks for | [SDL, GL4ES and Mesa](sdl_gl4es_mesa.md) |
| New program, modern cards only | [ogles2](opengl_es2.md) | a documented standard, GLSL at run time, code portable to other systems |
| New engine or driver-level work on modern cards | [Warp3D Nova](warp3d_nova.md) | several render states, explicit synchronization, SPIR-V, no GL state emulation |
| 2.5D or sprite work on old cards | [Warp3D](warp3d.md) | screen-space triangles with textures and blending are exactly what it does |
| Scaling and alpha blending of 2D images | none of them | the compositing function of graphics.library works with bitmaps and needs no 3D context |

If portability matters, stay away from the low-level APIs. Nothing outside AmigaOS runs Nova, and Warp3D exists elsewhere only as reimplementations.

The OpenGL ES 2 wrapper costs something, though. Its own change log names the number of submissions as one of Nova's main bottlenecks and describes hashing of client-side vertex data to avoid uploads. Nova gives you control over both.[^wrapper]

---

## Why There Are Two Generations

Warp3D was released by Haage & Partner on December 18, 1998, for Classic Amigas with a 3D graphics board. The header still carries the date of its first version, "1.0 (20.05.98)". The cards of that time drew triangles whose corners were already in screen coordinates, and the API mirrors this: a vertex is an `x`, `y` in pixels, a depth, a color and texture coordinates. There are no matrices and no lights in it.

Vertex arrays came with V4 of April 2001, before AmigaOS 4, for 68k programs and for PowerPC programs under WarpUp. AmigaOS 4 kept the API, compiled it as native PowerPC code, and brought V5 with multitexturing; the paper on V5 is from 2005.[^warp3d]

Later cards removed the fixed-function path from the chip. A Southern Islands or Polaris GPU (Graphics Processing Unit) executes vertex and fragment programs and reads vertices from buffers in its own memory. Presenting such a chip through the Warp3D model costs performance and hides what the chip can do, so A-EON Technology commissioned a second API, first released in 2016. Warp3D Nova shares the name with Warp3D, but neither the interface nor the concepts: it has no fixed pipeline, takes SPIR-V shaders as input, keeps state in objects and leaves submission to the program.[^nova]

The dates of both generations and of the bridges between them (described [below](#bridges-and-newer-paths)) on one line:

```mermaid
timeline
    1998 to 2005 : 1998, Warp3D 1.0 for Classic Amigas with a 3D board
                 : 2001, Warp3D V4, vertex arrays
                 : 2005, paper on Warp3D V5, multitexturing
    2015 to 2018 : 2015, W3D_SI, Warp3D for Southern Islands
                 : 2016, Warp3D Nova, shaders only
                 : 2018, W3DN_GCN, Nova for Polaris
    2021 to 2022 : 2021, NovaBridge in the Nova change log
                 : 2022, NovaBridge on sale
    2026 : Mesa port, past Nova and ogles2
```

---

## What Each API Leaves to Your Program

Warp3D and MiniGL are fixed-function APIs: the card has a set of built-in operations, and you choose among them. Warp3D Nova and OpenGL ES 2 run shaders, small programs that you write for the card. With Nova you also decide when a batch of work is submitted to it.

| API | Library | Programming model | Sits on |
|---|---|---|---|
| **Warp3D** | `Warp3D.library` | fixed function: the application transforms, the card rasterizes | its own chip drivers |
| **MiniGL** | `minigl.library`, `mglut.library` | OpenGL 1.x subset | Warp3D |
| **Warp3D Nova** | `Warp3DNova.library` | shaders only, buffers, explicit submission | its own chip drivers |
| **OpenGL ES 2** | `ogles2.library` | OpenGL ES 2.0 | Warp3D Nova |

The practical difference shows when you follow a vertex from the model to the pixel. In [Warp3D](warp3d.md) your program transforms, lights, clips and divides; the card rasterizes, textures and blends. [MiniGL](minigl.md#how-minigl-works) does the first four for you, on the CPU.

In [Warp3D Nova](warp3d_nova.md) transform and lighting are your shaders, while division by w and the limits of the view volume are a fixed step after the vertex shader. That step works only after `SetViewport()`; without it you are in a 2D mode. [OpenGL ES 2](opengl_es2.md) divides the work in the same way, because the standard says so.[^steps]

<img src="assets/steps_per_api.svg" width="980" alt="Matrix of seven steps and four APIs. Transform, lighting, clipping and perspective division are done by your program on the CPU in Warp3D and by the library on the CPU in MiniGL. In Warp3D Nova and ogles2, transform, lighting and texturing are your shaders, and clipping, division, rasterizing and blending are fixed steps">

*Who does which step. "Fixed step" means that you set parameters but supply no code.*

This also explains the pairs. MiniGL needs a fixed-function rasterizer below it, which Warp3D is. OpenGL ES 2 is defined around shaders, which Nova accepts after translation.

---

## Rules for All Four APIs

**You draw into a hidden bitmap.** Rendering goes to video memory that is not visible, and finished frames are copied to the window or swapped; Warp3D says explicitly that directly visible bitmaps must not be given. Allocate this back buffer as a *friend* of the target bitmap, with `BMATags_Friend` and `BMATags_Displayable`, so that it lands on the same card in the same format; [What the Friend Does](../06_graphics/bitmaps_and_rastports.md#what-the-friend-does) and [Framebuffers and VRAM](../06_graphics/framebuffers_and_vram.md) explain both tags.

**Showing the frame is not part of the 3D API.** In a window, the finished picture is copied into the window, and on a screen with compositing the compositor of Intuition then shows it at its own rate: 30 updates per second on a 60 Hz mode, as measured in [From Window to Screen](../06_graphics/window_to_screen.md). A swap or a blit in a window does not wait for the monitor, so the program paces its loop itself. For a picture in step with the monitor a game opens a screen of its own without compositing; [Full Screen and Frame Loop](../06_graphics/fullscreen_and_frame_loop.md) has the program, [Displays and Modes](../06_graphics/displays_and_modes.md) the choice of the mode. The loops with events are in [OpenGL ES 2 in Practice](opengl_es2_in_practice.md#complete-example-a-textured-quad-in-a-frame-loop) and [Warp3D Nova](warp3d_nova.md#complete-example-a-frame-in-a-window).

**The CPU is big-endian, a Radeon is little-endian.** The APIs convert, provided you describe the data format correctly. Casting `uint32` pixels to byte arrays is where ports go wrong.

**The GPU works later than the call returns.** Reading a result or reusing a buffer needs a wait: `W3D_WaitIdle()` in Warp3D, `WaitDone()` on a submit ID in Nova, `glFinish()` in the GL layers.

**Use a context from one task only**, unless the documentation says otherwise. Nova does: it allows several rendering threads if each has its own render state object. MiniGL's source assumes one drawing thread for each context. For Warp3D nothing is documented, so there the rule is only a precaution.[^rules]

---

## Limits: Ask the Driver

No document of the four APIs lists texture sizes or other limits by card, and no card of the newer generation was available here. Each API has a query, and a program must use it:[^limitsq]

| Question | Warp3D | MiniGL | Warp3D Nova | ogles2 |
|---|---|---|---|---|
| The call | `W3D_Query(ctx, query, format)` | `glGetIntegerv()`, `GL_EXTENSIONS` | `W3DN_Query(gpu, query)`, `context->Query()` | `glGetIntegerv()`, `GL_EXTENSIONS` |
| Largest texture | `W3D_Q_MAXTEXWIDTH`, `W3D_Q_MAXTEXHEIGHT` | `GL_MAX_TEXTURE_SIZE`: 2048 on an emulated R200 | `W3DN_Q_MAXTEXWIDTH`, `W3DN_Q_MAXTEXHEIGHT`: not documented | `GL_MAX_TEXTURE_SIZE`: not documented |
| Texture units | `W3D_Q_NUM_TMU` | `GL_MAX_TEXTURE_UNITS_ARB`: 3 on an emulated R200, 4 at most | `W3DN_Q_MAXTEXUNITS` | `GL_MAX_TEXTURE_IMAGE_UNITS` |
| Sizes that are no power of two | `W3D_Q_RECTTEXTURES` for non-square ones; power of two is demanded | no extension | allowed; mipmaps for them: `W3DN_Q_NPOT_MIPMAPPING` | `GL_OES_texture_npot`, from 3.0 |
| Compressed textures | not examined | `GL_EXT_texture_compression_s3tc` is in the string on an emulated R200 | no query; ask `W3DN_GetTexFmtInfo()` | no extension string names one |
| Cube maps | none | none | `W3DN_Q_TEXTURE_CUBEMAP`, `W3DN_Q_MAXTEXCUBEMAPSIZE` | part of ES 2; `GL_MAX_CUBE_MAP_TEXTURE_SIZE` |
| Float textures | none | none | `W3DN_GetTexFmtInfo()` | `GL_OES_texture_float` |
| Anisotropic filter | `W3D_Q_ANISOTROPICFILTER`, `W3D_Q_MAXANISOTROPY` | `GL_EXT_texture_filter_anisotropic` | `W3DN_Q_ANISOTROPICFILTER`, `W3DN_Q_MAXANISOTROPY` | `GL_EXT_texture_filter_anisotropic` |
| Anti-aliasing | `W3D_Q_ANTI_FULLSCREEN` and relatives; driver support not examined | not examined | no query, no context tag | no context tag; not documented |
| Shader language | none | none | SPIR-V, compiled from GLSL or HLSL during the build | GLSL ES of OpenGL ES 2, `#version 100` |

"Not documented" means that we found no value in the headers, autodocs and readme files and could not read one from a card. The details for the two newer APIs are in [Capability Queries](warp3d_nova.md#capability-queries) and [Limits: Ask at Run Time](opengl_es2_in_practice.md#limits-ask-at-run-time); for MiniGL in [Limits Compiled Into the Library](minigl.md#limits-compiled-into-the-library).

---

## Finding Out at Run Time

Opening a library proves only that the file exists. The next program asks each API what it can drive **on the default public screen**. It uses `OpenLibrary()` and `GetInterface()` directly, so it starts even if everything is missing.

```c
/* gfx3d_probe.c: which 3D layers does this machine have?  Opens, reports, closes. */
#include <exec/exec.h>
#include <exec/interfaces.h>
#include <warp3d/warp3d.h>
#include <interfaces/warp3d.h>
#include <Warp3DNova/Warp3DNova.h>
#include <interfaces/Warp3DNova.h>
#include <intuition/screens.h>
#include <proto/exec.h>
#include <proto/graphics.h>
#include <proto/intuition.h>
#include <stdio.h>

static struct Interface *open_main(CONST_STRPTR name, struct Library **base)
{
    struct Interface *iface = NULL;

    *base = IExec->OpenLibrary(name, 0);
    if (*base != NULL) {
        iface = IExec->GetInterface(*base, "main", 1, NULL);
        printf("%-20s %u.%u%s\n", name, (*base)->lib_Version,
               (*base)->lib_Revision, iface ? "" : " (no main interface)");
    } else {
        printf("%-20s not installed\n", name);
    }
    return iface;
}

static void close_main(struct Interface *iface, struct Library *base)
{
    if (iface != NULL)
        IExec->DropInterface(iface);
    if (base != NULL)
        IExec->CloseLibrary(base);
}

int main(void)
{
    struct Library *base;
    struct Interface *iface;
    struct Screen *scr = IIntuition->LockPubScreen(NULL);

    if (scr == NULL)
        return 20;

    iface = open_main("Warp3D.library", &base);
    if (iface != NULL) {
        struct Warp3DIFace *IWarp3D = (struct Warp3DIFace *)iface;
        W3D_Driver **drv = IWarp3D->W3D_GetDrivers();
        W3D_Driver *active =
            IWarp3D->W3D_TestMode(IGraphics->GetVPModeID(&scr->ViewPort));

        printf("    this screen: %s\n", active ? active->name : "no driver");
        for (; drv != NULL && *drv != NULL; drv++)
            printf("    installed: %s, chip id %lu\n", (*drv)->name,
                   (unsigned long)(*drv)->ChipID);
    }
    close_main(iface, base);

    iface = open_main("Warp3DNova.library", &base);
    if (iface != NULL) {
        struct Warp3DNovaIFace *IW3DNova = (struct Warp3DNovaIFace *)iface;
        W3DN_ErrorCode err = W3DNEC_SUCCESS;
        W3DN_Gpu *list = IW3DNova->W3DN_GetGPUsListTags(&err,
                             W3DNTag_Screen, scr, TAG_DONE);
        W3DN_Gpu *gpu;

        if (list == NULL)
            printf("    no usable GPU: %s\n", IW3DNova->W3DN_GetErrorString(err));
        for (gpu = list; gpu != NULL; gpu = gpu->next)
            printf("    board %lu: %s (%s)\n", (unsigned long)gpu->boardNum,
                   gpu->name, gpu->libName);
        if (list != NULL)
            IW3DNova->W3DN_FreeGPUsList(list);
    }
    close_main(iface, base);

    close_main(open_main("ogles2.library", &base), base);
    close_main(open_main("minigl.library", &base), base);
    close_main(open_main("mesa.library", &base), base);
    IIntuition->UnlockPubScreen(NULL, scr);
    return 0;
}
```

With an emulated Radeon 9000 (R200) it prints:[^probe]

```text
Warp3D.library       53.27
    this screen: ATI R[v]2x0
    installed: ATI R[v]2x0, chip id 10
    installed: Permedia2, chip id 3
    installed: Voodoo Napalm, chip id 9
    installed: Voodoo Avenger, chip id 8
Warp3DNova.library   1.68
    no usable GPU: no driver
ogles2.library       2.11
minigl.library       2.21
mesa.library         not installed
```

The list of `W3D_GetDrivers()` is a trap. The machine has one Radeon card, yet drivers for Permedia 2 and Voodoo cards appear, because the function lists what is installed, not what works. The answer that counts comes from `W3D_TestMode()`: it takes a mode ID and returns the driver for it, or NULL.

On the Nova side, `W3DN_GetGPUsList()` takes filter tags. Without any, it lists every GPU with a Nova driver; the program limits it to the GPU of the screen. An R200 card is not such a GPU, so NULL is a normal answer here. ogles2.library and minigl.library have no query of that kind. For them, the test is the creation of a context.

### Fallback Strategy

A program that wants to run on both generations needs two renderers behind one internal interface. The order of the test matters:

1. Try `W3DN_CreateContext()` (or the context function of ogles2) for the screen the window is on.
2. If it fails, ask `W3D_TestMode()` for the Warp3D driver of that screen's mode ID. (`W3D_BestModeID()` finds a mode for a screen you are going to open; `W3D_RequestMode()` opens a requester for the user.)
3. If that fails too, use compositing or a CPU renderer, or tell the user which cards are supported.

Test for the **screen**, not for the machine. An X5000 can hold two cards of different generations, and only one of them shows your window.

---

## Bridges and Newer Paths

**Old programs on new cards.** Two commercial Warp3D drivers fill the gap for newer Radeon cards. `W3D_SI`, on sale since April 2015 as "Warp3D-SI", implements Warp3D for Southern Islands. **NovaBridge** is a Warp3D hardware driver that issues Nova calls, so Warp3D and MiniGL programs run on every card Nova supports. It first appears in the Nova change log as 54.1 in March 2021, was presented as work in progress in October 2021, and has been on sale since October 2022.

Both are placed in `LIBS:Warp3D/HWdrivers/`; an application sees an ordinary Warp3D driver and needs no change. The readme of Nova 54.16 names three limits of NovaBridge: no chroma test, no line stippling and no logic operations.[^bridges]

**OpenGL 2.x programs.** GL4ES translates desktop OpenGL up to about 2.1 to OpenGL ES 2. It is not part of SDK 54.25; the usual cross-compiler image ([Image and Installer](../12_toolchain/sdk_layout.md#image-and-installer)) adds its headers, static libraries for newlib and for clib4, a shared object `libGL.so.1` for clib4, and ported examples in `Examples/GL4ES`. It is linked into the program and needs ogles2.library on the user's machine. How a GL4ES program gets its context, the build lines and the limits are in [SDL, GL4ES and Mesa](sdl_gl4es_mesa.md#gl4es).[^gl4es]

**Mesa.** On August 21, 2026 a port of Mesa 26.1.5 was released. Its author states OpenGL up to 4.6 and OpenGL ES up to 3.2, on Southern Islands and Polaris cards, and says that it bypasses both ogles2.library and Warp3DNova.library and talks to the Radeon drivers directly.

The package needs FE Update 3 and the RadeonHD 3.x or 5.x, or the RadeonRX 2.x driver; its author advises against RadeonHD 3.x for its poor performance. The headers of its `mesa.library` are not in SDK 54.25 but in the cross-compiler image, including `MesaIFace` with its `MesaCreateContext`; [Mesa](sdl_gl4es_mesa.md#mesa) lists the calls of a context's life as the headers give them. We have not built or run a Mesa program.[^mesa]

**SDL.** The SDL 2 and SDL 3 ports are in the same image. Their OpenGL context is one of MiniGL, ogles2 or Mesa, chosen by the version the program asks for: [SDL, GL4ES and Mesa](sdl_gl4es_mesa.md).

GL4ES and NovaBridge meet in Nova; `W3D_SI` and Mesa pass it by:

```mermaid
graph LR
    subgraph prog["Programs"]
        W1["Warp3D, MiniGL"]
        GL["OpenGL 2.x"]
        G4["OpenGL up to 4.6"]
    end
    W1 --> WL["Warp3D.library"]
    GL --> GE["GL4ES"] --> OE["ogles2.library"] --> NV["Warp3DNova.library"]
    G4 --> MS["mesa.library"]
    WL --> OD["drivers for old cards"] --> C1["R200 and older"]
    WL --> SI["W3D_SI"] --> C2["Southern Islands"]
    WL --> NB["NovaBridge"] --> NV
    NV --> C2
    NV --> C3["Polaris"]
    MS --> RD["RadeonHD or RadeonRX driver"]
    RD --> C2
    RD --> C3
```

---

## What Comes With AmigaOS and What Does Not

Warp3D, its drivers, MiniGL and MGLUT are parts of AmigaOS. **Warp3D Nova and ogles2.library are not**: they belong to A-EON's Enhancer Software, and [its article](../16_updates/enhancer_software.md) lists which release has which version.

If your program checks for a minimum version of Nova, note that the numbering jumps from 1.x to 54.x. A check such as "version 1, revision 60 or later" must compare version first and revision second. The number does not tell you the age either, because 1.85 is newer than 54.1 to 54.4.[^numbering]

Versions differ with the edition. The discs of 2014 for the Sam460 and the Classic have Warp3D 53.22 and MiniGL 2.5, FE Update 2 brings MiniGL 2.24, and Enhancer Software 2.2 carries Nova 54.16 (22.04.2022) and ogles2 3.3. The files of an X5000 system with both AmigaOS and Enhancer Software look like this:[^files]

| File | Version | Role |
|---|---|---|
| `LIBS:Warp3D.library` | 53.27 (24.05.2016) | Warp3D front end |
| `LIBS:Warp3DPPC.library` | 4.3 (18.1.2008) | stub library of the WarpOS emulation, needed by old WarpOS programs; not a part of Warp3D for AmigaOS 4 |
| `LIBS:Warp3D/HWdrivers/W3D_Permedia2.library` | 53.4 (6.5.2013) | Permedia 2 |
| `LIBS:Warp3D/HWdrivers/W3D_Avenger.library` | 53.1 (10.7.2008) | Voodoo 3 |
| `LIBS:Warp3D/HWdrivers/W3D_Napalm.library` | 53.1 (10.7.2008) | Voodoo 4 and 5 |
| `LIBS:Warp3D/HWdrivers/W3D_Radeon.library` | 53.23 (24.04.2016) | Radeon R100 class |
| `LIBS:Warp3D/HWdrivers/W3D_R200.library` | 53.30 (27.5.2016) | Radeon R200 class |
| `LIBS:Warp3D/GFXdrivers/W3D_Picasso96.library` | 53.12 (24.7.2015) | allocation of resources on the graphics card, through Picasso96 |
| `LIBS:minigl.library`, `LIBS:mglut.library` | 2.21 (30.11.2015) | MiniGL and its GLUT |
| `LIBS:Warp3DNova.library` | 1.68 (14.12.2019) | Nova front end |
| `LIBS:Warp3DNova/W3DN_SI.library` | 1.68 (14.12.2019) | Southern Islands |
| `LIBS:Warp3DNova/W3DN_GCN.library` | 1.68 (14.12.2019) | Polaris |
| `LIBS:ogles2.library` | 2.11 (11.11.2019) | OpenGL ES 2 |

---

## Best Practices

1. Decide by the card of the screen your window is on, never by the presence of a library.
2. Take the highest-level API that fits: MiniGL or ogles2 before Warp3D or Nova.
3. Keep a way without 3D: compositing, a CPU renderer, or a message that names the supported cards.
4. Draw into a back buffer that is a friend of the target bitmap.
5. Use a context from one task.
6. Ask for capabilities with the query functions, not by the name or constant of the chip.
7. Check a minimum version of Nova by version first and revision second.
8. Compile with one set of GL headers.

---

## Pitfalls

### 1. The Open Library: "It Opens, so 3D Works"

```c fragment
/* WRONG: a decision based on the file, not on the hardware */
have_3d = (IExec->OpenLibrary("Warp3DNova.library", 1) != NULL);
```

```c fragment
/* RIGHT: excerpt. Ask for the GPU of the screen */
W3DN_Gpu *gpu = IW3DNova->W3DN_GetGPUsListTags(&err, W3DNTag_Screen, scr, TAG_DONE);
have_3d = (gpu != NULL);
if (gpu != NULL)
    IW3DNova->W3DN_FreeGPUsList(gpu);
```

**Why it fails**: all the libraries can be present on a machine with an R200 card, which can use only the Warp3D side. Counting the entries of `W3D_GetDrivers()` is the same mistake. For Warp3D ask `W3D_TestMode()`; with any API you can also create a context. Treat failure as a normal outcome.

### 2. The Wrong Generation: Nova for an Old Card, MiniGL for a New One

Neither combination can work. MiniGL on a Radeon HD fails because there is no Warp3D driver below it. The cure is a Warp3D driver for that card (W3D_SI or NovaBridge), not a newer MiniGL.

### 3. The Double Header: Mixing Up the Files Called `GL/gl.h`

```sh
# WRONG: two directories contain GL/gl.h, and the order decides
ppc-amigaos-gcc -Iinclude/MiniGL -Iinclude/GL4ES -c scene.c

# RIGHT: one set of headers, the one of the library you link
ppc-amigaos-gcc -Iinclude/MiniGL -c scene.c
```

**Why it fails**: the cross-compiler image has MiniGL headers from SDK 54.25 and added GL4ES and Mesa headers with the same relative names, `GL/gl.h`, in different directories. The include path decides which one a source file gets, and the MiniGL one defines the functions as inline calls into a MiniGL context. A program compiled with one set and linked with another library fails at link time at best. Look at the preprocessor output if in doubt.

### 4. The Telling Name: Expecting the Chip Constant to Describe Features

```c fragment
/* WRONG: excerpt */
if (driver->ChipID == W3D_CHIP_RADEON_R200)
    use_multitexture = TRUE;

/* RIGHT */
use_multitexture = IWarp3D->W3D_Query(ctx, W3D_Q_NUM_TMU, W3D_FMT_A8R8G8B8) > 1;
```

**Why it fails**: `W3D_ChipTypeEnum` comes with a warning in the header that no assumptions about capabilities may be based on it, because features may be emulated. Use `W3D_Query()`; for Nova use `W3DN_Query()`.

### 5. The Other Card: Assuming One Card

```c fragment
/* WRONG: excerpt. The window may be on another screen */
struct Screen *scr = IIntuition->LockPubScreen(NULL);

/* RIGHT */
struct Screen *scr = window->WScreen;
```

**Why it fails**: `LockPubScreen(NULL)` gives the default public screen. If your window opens on another screen, a context for the default one may belong to a different card. Pass the screen, window or mode ID of the real target.

---

## Compared With Other Systems

| AmigaOS 4 | Nearest relative | What is the same | Where the comparison ends[^others] |
|---|---|---|---|
| Warp3D | Glide on Voodoo cards; the lower half of OpenGL 1.x | vertices in screen coordinates, texture units, fixed functions | no matrices, no lights, no clipping against a view volume |
| MiniGL | OpenGL 1.x with GLUT | names and behavior of the functions | a subset, without shaders |
| Warp3D Nova | Vulkan, in part Direct3D 12 | explicit submission; SPIR-V input as in Vulkan | no command buffers to record, no memory heaps and no barriers; the API executes in order for each context |
| `ogles2.library` | OpenGL ES 2 with EGL | the standard functions and GLSL | the context comes from `aglCreateContext2()`, not from EGL |

**From AmigaOS 3.x** you know Warp3D already. It is the same API, reached through `IWarp3D->`; the 68k library stub and the PowerPC interface have the same function names.

**From Linux** you will look for GLX or EGL. There is neither, nor any window-system-independent context call. Each library has its own way to connect a context to an Intuition window: GLUT in MiniGL, `aglCreateContext2()` in ogles2, frame buffer attachment in Nova.

---

## FAQ

**My desktop works. Why do 3D programs say that there is no driver?** The 2D driver of the screen and the 3D drivers are separate, see [Which Card Runs What](#which-card-runs-what).

**Is there OpenGL above 2.x?** Not in AmigaOS or Enhancer Software. A port of Mesa exists for Southern Islands and Polaris cards, see [Bridges and Newer Paths](#bridges-and-newer-paths).

---

## References

- SDK 54.25: `warp3d/warp3d.h`, `interfaces/warp3d.h`; cross-compiler image only: `interfaces/mesa.h`, `mesa/mesa_defs.h`; Autodoc `warp3d.doc`
- Warp3D Nova SDK: `Warp3DNova/Warp3DNova.h`; Autodoc `Warp3DNova.doc`; readme of version 54.16
- `OpenGLES2.doc` and the MiniGL `README`, as installed with the libraries
- [Warp3D, Wikipedia](https://en.wikipedia.org/wiki/Warp3D): dates of the Nova releases
- [UserDoc:Warp3D, AmigaOS wiki](https://wiki.amigaos.net/wiki/UserDoc:Warp3D): cards for the old drivers; its list is marked incomplete
- [Warp3D Nova, wiki.amiga.org, archived copy](https://web.archive.org/web/20250415013314/https://wiki.amiga.org/index.php/Warp3D_Nova): supported cards, version 1.85
- [NovaBridge V54, amiga-news.de, October 2022](https://amiga-news.de/en/news/AN-2022-10-00116-EN.html) and [its announcement, December 2021](https://amiga-news.de/en/news/AN-2021-12-00047-EN.html)
- [GL4ES source repository](https://github.com/ptitSeb/gl4es)
- [Mesa for AmigaOS 4, OS4Depot](https://os4depot.net/?function=showfile&file=development/library/graphics/mesa.lha): readme of version 1.2
- [OpenGL ES 2.0.25 specification, Khronos](https://registry.khronos.org/OpenGL/specs/es/2.0/es_full_spec_2.0.pdf)
- [3D World, news page of Haage & Partner, December 1998](https://discmaster.textfiles.com/file/1049/Amiga%20Format%20CD38%20%281999-03-15%29%28Future%20Publishing%29%28GB%29%28Track%201%20of%203%29%5B%21%5D%5Bissue%201999-04%5D.iso/-websites-/haage%26partner/3dworld/main-e.htm), archived on a magazine CD of March 1999
- [Warp3D 4.0, Aminet, April 7, 2001](https://aminet.net/package/driver/video/Warp3D-4.0) and [its developer archive, June 2001](https://aminet.net/package/driver/video/Warp3DDev-4.0), whose header marks the vertex pointers "NEW for V4"
- [Warp3D-SI, amiga-news.de, April 2, 2015](https://amiga-news.de/en/news/AN-2015-04-00003-EN.html)
- [AmiWest report, amiga-news.de, October 2021](https://amiga-news.de/en/news/AN-2021-10-00039-EN.html)

## See Also

- [Warp3D](warp3d.md): the fixed-function API
- [Warp3D Nova](warp3d_nova.md): contexts, buffers and submission
- [Nova Shaders and Resources](nova_shaders_and_resources.md): from GLSL to a drawn triangle
- [OpenGL ES 2](opengl_es2.md): the wrapper over Nova
- [MiniGL](minigl.md): OpenGL 1.x over Warp3D
- [OpenGL ES 2 in Practice](opengl_es2_in_practice.md): build line, frame loop, textures, limits
- [SDL, GL4ES and Mesa](sdl_gl4es_mesa.md): the ported layers and their back ends
- [Full Screen and Frame Loop](../06_graphics/fullscreen_and_frame_loop.md): showing the frame, vertical sync, pacing
- [RadeonHD and RadeonRX Drivers](../06_graphics/radeon_hd_and_rx_drivers.md): the 2D drivers below Nova
- [Module Versions](../15_references/module_versions.md): all version strings of the reference volume

[^limitsq]: Query names from `warp3d/warp3d.h`, `Warp3DNova/Warp3DNova.h` and the OpenGL ES 2.0 specification; the MiniGL values were read on the emulated R200 with version 2.21, see [MiniGL](minigl.md). The remaining cells state what `OpenGLES2.doc`, `Warp3DNova.doc` and `warp3d.doc` say or do not say.
[^warp3d]: Release date from the news page of Haage & Partner, V4 from the Aminet archives, V5 from the AmigaOS wiki (all in References); version date and 1998 copyright in `warp3d/warp3d.h`; vertex arrays and multitexturing in `warp3d.doc/W3D_DrawArray` and `W3D_SetTextureBlend`.
[^nova]: Concepts from `Warp3DNova.doc`, the year from the Wikipedia article on Warp3D.
[^steps]: `Warp3DNova.doc/SetViewport`; OpenGL ES 2.0.25 specification, sections 2.12 and 2.13. The picture is compiled from this paragraph.
[^files]: Version strings read from the files of an AmigaOS 4.1 FE installation for the X5000. Its Nova and ogles2 are on the level of a beta of Enhancer Software 2.0. The remarks on `Warp3DPPC.library` and `W3D_Picasso96.library` are from the AmigaOS wiki. The other versions were read from the discs and archives named.
[^numbering]: Dates in the change log of the Warp3D Nova readme for 54.16.
[^cards]: Old cards: the drivers in the table of files; the AmigaOS wiki names the 7000 and the 9250, and we used an emulated 9000. New cards: wiki.amiga.org and the news on NovaBridge. "No driver found" refers to the X5000 installation; the reserved constants are in `warp3d/warp3d.h`.
[^bridges]: News of amiga-news.de from April 2015, October and December 2021 and October 2022, and the Warp3D Nova readme for 54.16. Neither driver was available for tests here.
[^gl4es]: GL4ES source repository; contents of the cross-compiler image.
[^mesa]: Readme of version 1.2 of September 23 on OS4Depot; the performance claims in it are the author's, and we could not test the port. The context function is in `interfaces/mesa.h`.
[^wrapper]: Both points are in the change log in `OpenGLES2.doc`. How much they matter on a real card was not measured here.
[^probe]: Run on the emulated X5000. The list of drivers is a NULL-terminated array of pointers to `W3D_Driver`, strictly read-only: `warp3d.doc/W3D_GetDrivers`.
[^rules]: `warp3d.doc/W3D_CreateContext` for the bitmap; the examples of the Nova SDK, for example HelloTriangle, allocate the back buffer this way. Threads: `Warp3DNova.doc` and `mgl/context.h` in the MiniGL source.
[^others]: [Glide 3.0 Programming Guide](http://bitsavers.trailing-edge.com/components/3dfx/Glide_Programming_Guide_3.0_199806.pdf), [OpenGL 1.3](https://registry.khronos.org/OpenGL/specs/gl/glspec13.pdf), [GLUT 3](https://www.opengl.org/resources/libraries/glut/glut-3.spec.pdf), [Vulkan 1.0](https://registry.khronos.org/vulkan/specs/1.0/html/vkspec.html), [Direct3D 12 compared with 11](https://learn.microsoft.com/en-us/windows/win32/direct3d12/important-changes-from-directx-11-to-directx-12), [OpenGL ES 2.0](https://registry.khronos.org/OpenGL/specs/es/2.0/es_full_spec_2.0.pdf), [EGL 1.5](https://registry.khronos.org/EGL/specs/eglspec.1.5.pdf) and [GLX 1.4](https://registry.khronos.org/OpenGL/specs/gl/glx1.4.pdf).
