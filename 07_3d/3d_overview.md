[← Home](../README.md) · [3D Graphics](README.md)

# 3D Graphics Overview — Four APIs, Two Hardware Generations

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE, SDK 54.25; Warp3D 53, Warp3D Nova 1.68 and later, ogles2.library 2.11 and later, MiniGL 2.21 and later

## Overview

AmigaOS 4 has no single 3D API. It has two low-level APIs, each tied to a hardware generation, and one OpenGL-like layer on top of each:

| API | Library | Programming model | Sits on | Hardware |
|---|---|---|---|---|
| **Warp3D** | `Warp3D.library` | fixed function: the application transforms, the card rasterizes | its own chip drivers | Permedia 2, Voodoo 3/4/5, Radeon R100 and R200 |
| **MiniGL** | `minigl.library`, `mglut.library` | OpenGL 1.x subset | Warp3D | the same |
| **Warp3D Nova** | `Warp3DNova.library` | shaders only, buffers, explicit submission | its own chip drivers | Radeon Southern Islands and Polaris |
| **OpenGL ES 2** | `ogles2.library` | OpenGL ES 2.0 | Warp3D Nova | the same |

The important consequence is that **the graphics card decides which API you can use, not the version of AmigaOS**. All five libraries can be installed on one volume, open without an error, and still be useless in pairs, because the card in the machine belongs to one generation only. A program must ask for a driver or a context, and must have an answer for "no".

Two things blur this clean picture and are treated below: bridge drivers that run old Warp3D programs on new cards, and a port of Mesa that bypasses Warp3D Nova.

---

## Why There Are Two Generations

Warp3D was released by Haage & Partner on December 18, 1998, for Classic Amigas with a 3D graphics board [Web 8]. The header still carries the date of its first version, "1.0 (20.05.98)", and the 1998 copyright [SDK warp3d/warp3d.h]. The cards of that time drew triangles whose corners were already in screen coordinates. The API mirrors this: a vertex is an `x`, `y` in pixels, a depth, a color and texture coordinates. There are no matrices and no lights in it. The API grew in levels. Vertex arrays came with V4 of April 2001, before AmigaOS 4, for 68k programs and for PowerPC programs under WarpUp [Web 9] [AutoDoc warp3d.doc/W3D_DrawArray]. AmigaOS 4 kept the API, compiled it as native PowerPC code, and brought V5 with multitexturing [Web 2] [AutoDoc warp3d.doc/W3D_SetTextureBlend]; the paper on V5 is from 2005.

Later cards removed the fixed-function path from the chip. A Southern Islands or Polaris GPU (Graphics Processing Unit) executes vertex and fragment programs and reads vertices from buffers in its own memory. Presenting such a chip through the Warp3D model costs performance and hides what the chip can do, so A-EON Technology commissioned a second API. **Warp3D Nova shares the name with Warp3D, but neither the interface nor the concepts**: no fixed pipeline, SPIR-V shaders as input, state in objects, explicit submission [AutoDoc Warp3DNova.doc]. It was first released in 2016 [Web 1].

Four of the steps from the model to the pixel changed their place:

- **Warp3D**: the program transforms, lights, clips and divides; the card rasterizes, textures and blends. See [Warp3D](warp3d.md).
- **MiniGL**: the library does the first four on the CPU; see [MiniGL](minigl.md#architecture).
- **Warp3D Nova**: transform and lighting are your shaders. Division by w and the limits of the view volume are a fixed step after the vertex shader. It works only after `SetViewport()`; the default is a 2D mode without it [AutoDoc Warp3DNova.doc/SetViewport].
- **OpenGL ES 2**: the same division of work, given by the standard: clipping and perspective division belong to the fixed part after the vertex shader [Web 7, sections 2.12 and 2.13].

<img src="assets/steps_per_api.svg" width="980" alt="Matrix of seven steps and four APIs. Transform, lighting, clipping and perspective division are done by your program on the CPU in Warp3D and by the library on the CPU in MiniGL. In Warp3D Nova and ogles2, transform, lighting and texturing are your shaders, and clipping, division, rasterizing and blending are fixed steps">

*Compiled from the list above. "Fixed step" means that you set parameters but supply no code.*

The OpenGL layers follow from this. MiniGL needs a fixed-function rasterizer below it, which Warp3D is. OpenGL ES 2 is defined around shaders, which Nova accepts after translation.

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

---

## What Is Installed on the Reference System

The version strings below were read from the files on the AmigaOS 4.1 FE volume for the X5000 that this knowledge base uses as its reference [RE module version strings]. The files come from two sources. **AmigaOS** contains Warp3D, its drivers, MiniGL and MGLUT; the X5000 disc has the versions below. The discs of 2014 for the Sam460 and the Classic have Warp3D 53.22 and MiniGL 2.5, and FE Update 2 brings MiniGL 2.24 [RE module version strings]. **Warp3D Nova and ogles2.library are not part of AmigaOS**: they belong to A-EON's Enhancer Software, and the versions here are on the level of a beta of its version 2.0; which release has which version is listed in [Enhancer Software](../16_updates/enhancer_software.md).

| File | Version | Role |
|---|---|---|
| `LIBS:Warp3D.library` | 53.27 (24.05.2016) | Warp3D front end |
| `LIBS:Warp3DPPC.library` | 4.3 (18.1.2008) | stub library of the WarpOS emulation, needed by old WarpOS programs; not a part of Warp3D for AmigaOS 4 [Web 2] |
| `LIBS:Warp3D/HWdrivers/W3D_Permedia2.library` | 53.4 (6.5.2013) | Permedia 2 |
| `LIBS:Warp3D/HWdrivers/W3D_Avenger.library` | 53.1 (10.7.2008) | Voodoo 3 |
| `LIBS:Warp3D/HWdrivers/W3D_Napalm.library` | 53.1 (10.7.2008) | Voodoo 4 and 5 |
| `LIBS:Warp3D/HWdrivers/W3D_Radeon.library` | 53.23 (24.04.2016) | Radeon R100 class |
| `LIBS:Warp3D/HWdrivers/W3D_R200.library` | 53.30 (27.5.2016) | Radeon R200 class |
| `LIBS:Warp3D/GFXdrivers/W3D_Picasso96.library` | 53.12 (24.7.2015) | allocation of resources on the graphics card, through Picasso96 [Web 2] |
| `LIBS:minigl.library`, `LIBS:mglut.library` | 2.21 (30.11.2015) | MiniGL and its GLUT |
| `LIBS:Warp3DNova.library` | 1.68 (14.12.2019) | Nova front end |
| `LIBS:Warp3DNova/W3DN_SI.library` | 1.68 (14.12.2019) | Southern Islands |
| `LIBS:Warp3DNova/W3DN_GCN.library` | 1.68 (14.12.2019) | Polaris |
| `LIBS:ogles2.library` | 2.11 (11.11.2019) | OpenGL ES 2 |

Newer versions exist. Enhancer Software 2.2 carries Nova 54.16 (22.04.2022) and ogles2 3.3 [RE module version strings]. Note the jump in the Nova numbering, from 1.x to 54.x: a check such as "version 1, revision 60 or later" must compare version first and revision second. The dates overlap, too: 1.85 is newer than 54.1 to 54.4 [AutoDoc Warp3D Nova Readme for 54.16].

### Which card runs what

| Card family | Warp3D, MiniGL | Nova, OpenGL ES 2 | Source |
|---|---|---|---|
| Permedia 2 | yes | no | driver on the volume [RE] |
| Voodoo 3, 4, 5 | yes | no | driver on the volume [RE] |
| Radeon R100 (7000) and R200 (9000, 9250 and relatives) | yes | no | drivers on the volume [RE]; user documentation names the 7000 and the 9250 [Web 2]; the reference guest has a 9000 |
| Radeon R300 to R500 | no driver on the volume | no | the header reserves `W3D_CHIP_RADEON_R300` [SDK warp3d/warp3d.h] |
| Radeon HD before Southern Islands | no driver on the volume | no | the header reserves `W3D_CHIP_EVERGREEN` [SDK warp3d/warp3d.h] |
| Radeon HD 7700 to 7900 except 7790, R7 240/250/265, R9 270/280 | only with the separate `W3D_SI` or NovaBridge driver | yes, `W3DN_SI` | [Web 3], [Web 4] |
| Radeon RX 460, 470, 480, 540, 550, 560, 560D, 570, 580 | only with NovaBridge | yes, `W3DN_GCN` | [Web 3], [Web 4] |

The driver for a Radeon HD on the 2D side says nothing about 3D. A 2D driver can support a chip for which neither Warp3D nor Nova has a driver, so a machine can have a perfect desktop and no 3D at all.

---

## Bridges and Newer Paths

**Old programs on new cards.** Two commercial Warp3D drivers fill the gap for Radeon HD cards. `W3D_SI`, on sale since April 2015 as "Warp3D-SI" [Web 10], implements Warp3D for Southern Islands. **NovaBridge** (first release in the Nova change log: 54.1, March 2021; presented as work in progress in October 2021 [Web 11]; on sale since October 2022) is a Warp3D hardware driver that issues Nova calls, so Warp3D and MiniGL programs run on every card Nova supports [Web 4]. Both are placed in `LIBS:Warp3D/HWdrivers/`; an application sees an ordinary Warp3D driver and needs no change. The readme of Nova 54.16 names three limits of NovaBridge: no chroma test, no line stippling and no logic operations [AutoDoc Warp3D Nova Readme for 54.16]. Neither driver was available for tests here.

**OpenGL 2.x programs.** GL4ES translates desktop OpenGL up to about 2.1 to OpenGL ES 2 [Web 5]. It is not part of SDK 54.25; the cross-compiler image used here ([Image and Installer](../12_toolchain/sdk_layout.md#image-and-installer)) adds its headers, a shared object `libGL.so.1` for the clib4 C library, and ported examples in `Examples/GL4ES` [SDK].

**Mesa.** On August 21, 2026 a port of Mesa 26.1.5 was released; the readme used here is that of version 1.2 of September 23. Its author states OpenGL up to 4.6 and OpenGL ES up to 3.2, on Southern Islands and Polaris cards, and says that it bypasses both ogles2.library and Warp3DNova.library and talks to the Radeon drivers directly [Web 6]. The headers of its `mesa.library` are not in SDK 54.25 but in the cross-compiler image, including `MesaIFace` with its `MesaCreateContext` [SDK interfaces/mesa.h]. The package needs FE Update 3 and the RadeonHD 3.x or 5.x, or the RadeonRX 2.x driver; its author advises against RadeonHD 3.x for its poor performance. None of these drivers can be tested on the reference machine. The performance claims in its readme are the author's.

The diagram shows the ways side by side. GL4ES and NovaBridge meet in Nova; `W3D_SI` and Mesa pass it by.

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

## Choosing an API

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

| Your situation | Choose | Why |
|---|---|---|
| Porting an OpenGL 1.x game or tool | [MiniGL](minigl.md) | the source compiles with few changes; matrices, lighting and clipping are done for you |
| Porting code with shaders in GLSL (OpenGL Shading Language) | GL4ES, Mesa or [ogles2](opengl_es2.md) | MiniGL has no shader functions at all |
| New program, modern cards only | [ogles2](opengl_es2.md) | a documented standard, GLSL at run time, code portable to other systems |
| New engine or driver-level work on modern cards | [Warp3D Nova](warp3d_nova.md) | several render states, explicit synchronization, SPIR-V, no GL state emulation |
| 2.5D or sprite work on old cards | [Warp3D](warp3d.md) | screen-space triangles with textures and blending are exactly what it does |
| Scaling and alpha blending of 2D images | none of them | the compositing function of graphics.library works with bitmaps and needs no 3D context |

When not to use the low-level APIs: if portability matters. Nothing outside AmigaOS runs Nova, and Warp3D exists elsewhere only as reimplementations.

> [!NOTE]
> The OpenGL ES 2 wrapper costs something. Its own change log names the number of submissions as one of Nova's main bottlenecks and describes hashing of client-side vertex data to avoid uploads [AutoDoc OpenGLES2.doc]. Nova gives you control over both. Measurements on real cards were not made here.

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

The program compiles without warnings against SDK 54.25. It was run on the emulated X5000 with a Radeon 9000 (R200) model [Live]:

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

- **`W3D_GetDrivers()` lists what is installed, not what works.** The machine has one Radeon card, yet drivers for Permedia 2 and Voodoo cards are in the list [Live]. An entry there proves nothing about the hardware. The result is a NULL-terminated array of pointers to `W3D_Driver`, strictly read-only [AutoDoc warp3d.doc/W3D_GetDrivers].
- `W3D_TestMode()` takes a mode ID and returns the driver for it, or NULL. This is the answer that counts.
- `W3DN_GetGPUsList()` takes filter tags. Without any, it lists every GPU with a Nova driver; the program limits it to the GPU of the screen. An R200 card is not such a GPU, so NULL is a normal answer there.
- ogles2.library and minigl.library have no query of that kind. The test is the creation of a context.

### Fallback strategy

A program that wants to run on both generations needs two renderers behind one internal interface. The order of the test matters:

1. Try `W3DN_CreateContext()` (or the context function of ogles2) for the screen the window is on.
2. If it fails, ask `W3D_TestMode()` for the Warp3D driver of that screen's mode ID. (`W3D_BestModeID()` finds a mode for a screen you are going to open; `W3D_RequestMode()` opens a requester for the user.)
3. If that fails too, use compositing or a CPU renderer, or tell the user which cards are supported.

Test for the **screen**, not for the machine. An X5000 can hold two cards of different generations, and only one of them shows your window.

---

## Shared Ground Rules

These hold for all four APIs:

- **Rendering goes to a bitmap in video memory that is not visible.** Finished frames are copied to the window or swapped. Warp3D says explicitly that directly visible bitmaps must not be given [AutoDoc warp3d.doc/W3D_CreateContext].
- **Allocate the back buffer as a friend of the target bitmap** with `BMATags_Friend` and `BMATags_Displayable`, so that it lands on the same card in the same format. The examples of the Nova SDK do this [SDK, HelloTriangle and others].
- **The CPU is big-endian, a Radeon is little-endian.** The APIs convert, provided you describe the data format correctly. Casting `uint32` pixels to byte arrays is where ports go wrong.
- **The GPU works later than the call returns.** Reading a result or reusing a buffer needs a wait: `W3D_WaitIdle()` in Warp3D, `WaitDone()` on a submit ID in Nova, `glFinish()` in the GL layers.
- **Use a context from one task only** unless the documentation says otherwise. Nova does: it allows several rendering threads if each has its own render state object [AutoDoc Warp3DNova.doc]. MiniGL's source assumes one drawing thread for each context [SDK mgl/context.h]. For Warp3D nothing is documented, so the rule there is a precaution [Inferred].

---

## Pitfalls

### 1. "The library opens, so 3D works"

Wrong:

```c fragment
/* a decision based on the file, not on the hardware */
have_3d = (IExec->OpenLibrary("Warp3DNova.library", 1) != NULL);
```

Why: all libraries of the table above are present on the reference volume, although a machine with an R200 card can use only the Warp3D side. Counting the entries of `W3D_GetDrivers()` is the same mistake, since it reports drivers for absent cards, too [Live]. Right: ask `W3D_TestMode()` or `W3DN_GetGPUsList()` for your screen, or create a context, and treat failure as a normal outcome.

### 2. Installing Nova for an old card, or MiniGL for a new one

Neither combination can work. MiniGL on a Radeon HD fails because there is no Warp3D driver below it. The cure is a Warp3D driver for that card (W3D_SI or NovaBridge), not a newer MiniGL.

### 3. Mixing up the headers called `GL/gl.h`

The cross-compiler image has MiniGL headers from SDK 54.25 and added GL4ES and Mesa headers with the same relative names, `GL/gl.h`, in different directories [SDK]. The include path decides which one a source file gets, and the MiniGL one defines the functions as inline calls into a MiniGL context. A program compiled with one set and linked with another library fails at link time at best. Give one `-I` path, and look at the preprocessor output if in doubt.

### 4. Expecting the chip constant to describe features

`W3D_ChipTypeEnum` comes with a warning in the header that no assumptions about capabilities may be based on it, because features may be emulated. Use `W3D_Query()`; for Nova use `W3DN_Query()`.

### 5. Assuming one card

`LockPubScreen(NULL)` gives the default public screen. If your window opens on another screen, a context for the default one may belong to a different card. Pass the screen, window or mode ID of the real target.

---

## For Programmers from Other Systems

- **From AmigaOS 3.x:** Warp3D is the same API you know, reached through `IWarp3D->`. The 68k library stub and the PowerPC interface have the same function names.
- **From Linux:** there is no GLX, no EGL and no window-system-independent context call. Each library has its own way to connect a context to an Intuition window: GLUT in MiniGL, `aglCreateContext2()` in ogles2, frame buffer attachment in Nova.
- **From Vulkan or Direct3D 12:** Nova resembles a small part of them, namely SPIR-V input and explicit submission. It has no command buffers to record, no memory heaps and no barriers. The API executes in order for each context.

---

## References

- SDK 54.25: `warp3d/warp3d.h`, `interfaces/warp3d.h`; cross-compiler image only: `interfaces/mesa.h`, `mesa/mesa_defs.h`; Autodoc `warp3d.doc`
- Warp3D Nova SDK: `Warp3DNova/Warp3DNova.h`; Autodoc `Warp3DNova.doc`
- `OpenGLES2.doc` and the MiniGL `README` of the system volume
- [Web 1] [Warp3D, Wikipedia](https://en.wikipedia.org/wiki/Warp3D): dates of the Nova releases
- [Web 2] [UserDoc:Warp3D, AmigaOS wiki](https://wiki.amigaos.net/wiki/UserDoc:Warp3D): cards for the old drivers; its list is marked incomplete
- [Web 3] [Warp3D Nova, wiki.amiga.org](https://wiki.amiga.org/index.php/Warp3D_Nova): supported cards, version 1.85
- [Web 4] [NovaBridge V54, amiga-news.de, October 2022](https://amiga-news.de/en/news/AN-2022-10-00116-EN.html) and [its announcement, December 2021](https://amiga-news.de/en/news/AN-2021-12-00047-EN.html)
- [Web 5] [GL4ES source repository](https://github.com/ptitSeb/gl4es)
- [Web 6] [Mesa for AmigaOS 4, OS4Depot](https://os4depot.net/?function=showfile&file=development/library/graphics/mesa.lha): readme of version 1.2
- [Web 7] [OpenGL ES 2.0.25 specification, Khronos](https://registry.khronos.org/OpenGL/specs/es/2.0/es_full_spec_2.0.pdf)
- [Web 8] [3D World, news page of Haage & Partner, December 1998](https://discmaster.textfiles.com/file/1049/Amiga%20Format%20CD38%20%281999-03-15%29%28Future%20Publishing%29%28GB%29%28Track%201%20of%203%29%5B%21%5D%5Bissue%201999-04%5D.iso/-websites-/haage%26partner/3dworld/main-e.htm), archived on a magazine CD of March 1999
- [Web 9] [Warp3D 4.0, Aminet, April 7, 2001](https://aminet.net/package/driver/video/Warp3D-4.0) and [its developer archive, June 2001](https://aminet.net/package/driver/video/Warp3DDev-4.0), whose header marks the vertex pointers "NEW for V4"
- [Web 10] [Warp3D-SI, amiga-news.de, April 2, 2015](https://amiga-news.de/en/news/AN-2015-04-00003-EN.html)
- [Web 11] [AmiWest report, amiga-news.de, October 2021](https://amiga-news.de/en/news/AN-2021-10-00039-EN.html)

## See Also

- [Warp3D](warp3d.md): the fixed-function API
- [Warp3D Nova](warp3d_nova.md): contexts, buffers and submission
- [Nova Shaders and Resources](nova_shaders_and_resources.md): from GLSL to a drawn triangle
- [OpenGL ES 2](opengl_es2.md): the wrapper over Nova
- [MiniGL](minigl.md): OpenGL 1.x over Warp3D
- [Module Versions](../15_references/module_versions.md): all version strings of the reference volume
