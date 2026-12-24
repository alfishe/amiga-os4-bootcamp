[← Home](../README.md) · [3D Graphics](README.md)

# SDL, GL4ES and Mesa — Ported Layers, Back Ends, Build Lines

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 FE; the cross-compiler image `walkero/amigagccondocker:os4-gcc11` as of November 2026 with SDL 2.32.10, SDL 3.4.20, GL4ES 1.1.5 and the headers of mesa.library 1.0. All examples compile and link in that image; none was run

## Overview

SDL (Simple DirectMedia Layer) is a portable library that gives a game one API for window, input, sound, timing and an OpenGL context on every system. GL4ES is a translation layer that offers desktop OpenGL up to about 2.1 on top of OpenGL ES 2. Mesa is the free implementation of OpenGL that Linux uses; a port for AmigaOS 4 has existed since 2026. This article says what each of the three sits on in AmigaOS 4, what a build with the cross compiler looks like, and which machine at the user's end each of them needs.

Most games that reach AmigaOS 4 were not written for it. They were written for SDL, and their renderer calls desktop OpenGL. **Not one of the three layers is a part of AmigaOS or of SDK 54.25**; they are ports by members of the community, and a developer gets them with the cross-compiler image ([Image and Installer](../12_toolchain/sdk_layout.md#image-and-installer)).

A port through these layers still ends in the libraries of the other articles. An SDL window is an Intuition window, SDL sound is an AHI request, and an OpenGL context of SDL is a context of [MiniGL](minigl.md), [ogles2.library](opengl_es2.md) or `mesa.library`. Which of the three it becomes is decided by **three numbers that the program sets before it opens its window**, and the card in the machine decides whether that library can draw at all ([Which Card Runs What](3d_overview.md#which-card-runs-what)).

What follows comes from the files in the image, from the documentation that the ports install, and from the public source of the SDL port. No machine with a card that Warp3D Nova supports was available, so nothing here was run; where a statement is read from source and not from documentation, the text says so.

You should know how a program is built with the cross compiler ([Cross-Compiling](../12_toolchain/cross_compiling.md)) and what the three C runtimes are ([C Runtimes](../12_toolchain/c_runtimes.md)).

---

## Basic Use

An SDL 2 program needs no change in its source. The build line names the library; the include path of the OpenGL ES 2 headers is needed only when the program includes them:

```sh
# in the image; SDK stands for /opt/ppc-amigaos/ppc-amigaos/SDK
ppc-amigaos-gcc -O2 -Wall game.c -o game -lSDL2
ppc-amigaos-gcc -O2 -Wall -I$SDK/local/clib4/include/ogles2 -I$SDK/local/clib4/include \
    game_gl.c -o game_gl -lSDL2
```

Both lines link `libSDL2.a` for newlib statically. The [complete example](#complete-example-sdl-2-with-an-opengl-es-2-context) below was built with the second one.[^build]

---

## What Sits on What

```mermaid
flowchart LR
    APP["Game or player"] --> SDL["SDL 2 or SDL 3"]
    APP -->|"desktop OpenGL calls"| G4["GL4ES"]
    SDL -->|"window, events, pointer"| INT["Intuition: windows, own screen, IDCMP"]
    SDL -->|"2D renderer"| COMP["graphics.library: CompositeTags()"]
    SDL -->|"sound"| AHI["ahi.device"]
    SDL -->|"joysticks"| AIN["AmigaInput.library"]
    SDL -->|"OpenGL 1.3"| MGL["minigl.library"]
    SDL -->|"OpenGL ES 2.0"| OGL["ogles2.library"]
    SDL -->|"every other version"| MESA["mesa.library"]
    G4 --> OGL
    MGL --> W3D["Warp3D: R200 and older"]
    OGL --> NOVA["Warp3D Nova"]
    NOVA --> CARD["Southern Islands, Polaris"]
    MESA --> CARD
```

*SDL chooses one of three OpenGL libraries; GL4ES always ends in ogles2.library. Mesa reaches the same cards without Nova.*

The system parts behind each SDL subsystem, for SDL 2 and SDL 3 alike:[^backends]

| SDL subsystem | AmigaOS 4 part | Article |
|---|---|---|
| Window, events | Intuition window with IDCMP messages, among them `IDCMP_RAWKEY`, `IDCMP_MOUSEBUTTONS`, `IDCMP_MOUSEMOVE` with `IDCMP_DELTAMOVE`, `IDCMP_EXTENDEDMOUSE`, `IDCMP_NEWSIZE`, `IDCMP_ACTIVEWINDOW` and `IDCMP_INACTIVEWINDOW` | [Input for Games](../08_gui/game_input.md) |
| Full screen | a screen of its own, opened with `SA_LikeWorkbench` and `SA_Compositing` FALSE, and a borderless backdrop window on it | [Full Screen and Frame Loop](../06_graphics/fullscreen_and_frame_loop.md) |
| 2D renderer (`SDL_Renderer`) | `compositing`, the default: graphics.library, with ARGB8888, IYUV and YV12 textures. Also `software`, `opengl` (Mesa) and `opengles2` (ogles2.library) | [Compositing](../06_graphics/compositing.md) |
| OpenGL context | minigl.library, ogles2.library or mesa.library, see the next section | |
| Audio | `ahi.device` unit 0 with two linked requests; 8, 16 or 32 bits, 1, 2 or 8 channels | [AHI Audio](../09_devices/ahi_audio.md) |
| Joystick, game controller | AmigaInput.library; a table in the library maps 19 named pads to the SDL controller layout | [AmigaInput](../09_devices/amigainput.md) |
| Timer | timer.device, `ReadEClock()` and `UNIT_WAITECLOCK` | [Timer Device](../09_devices/timer_device.md) |
| Threads | DOS processes from `CreateNewProcTags()`, at the priority of the caller | [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md) |
| Screen blanker | application.library | [Application Library](../08_gui/application_library.md) |
| Haptic, Power, Vulkan; in SDL 3 also Camera, GPU, Pen and Sensor | not supported | |

A player that shows video frames through an `SDL_Renderer` with a YV12 or IYUV texture therefore gets the scaling of `CompositeTags()` without calling it. A 3D game creates an OpenGL context instead; the environment variables and hints for the renderer do not apply to it.

---

## What the Image Contains

| Package | Version | Headers below `SDK/local` | Libraries below `SDK/local` | Documentation |
|---|---|---|---|---|
| SDL 2 | 2.32.10 | `newlib/include/SDL2`, `clib4/include/SDL2` | `libSDL2.a`, `libSDL2-2.32.so`, each also as `_debug`, in `newlib/lib` and `clib4/lib` | `Documentation/SDL2/README-amigaos4.md` |
| SDL 2 add-ons | | `common/include/SDL2` | `SDL2_image`, `SDL2_mixer`, `SDL2_ttf`, `SDL2_net`, `SDL2_gfx` | |
| SDL 3 | 3.4.20 | `newlib/include/SDL3`, `clib4/include/SDL3` | `libSDL3.a`, `libSDL3-3.4.so` | `Documentation/SDL3/README-amigaos4.md` |
| GL4ES for newlib | not stated in the files | `common/include/GL4ES/GL` | `newlib/lib/GL4ES/libgl4es.a`, `libGLU_gl4es.a`, and `libSDL_gl4es.a` and `libSDL2_gl4es.a`, older SDL builds whose OpenGL context is GL4ES | `Documentation/GL4ES`, the general readme of the project |
| GL4ES for clib4 | 1.1.5 | `clib4/include/GL4ES` | `clib4/lib/GL4ES/libGL.a`, `libGL.so`, `libGL.so.1` | |
| ogles2 | interface of 3.3 | `clib4/include/ogles2`, `clib4/include/proto` and `interfaces` | `clib4/lib/ogles2/libogles2.a` | none |
| Mesa | interface of mesa.library 1.0 | `common/include/mesa`, `common/include/interfaces/mesa.h` | `common/lib/mesa/libGL.a`, `libGLESv2.a` | none |

There is no SDL 1.2 in the image apart from `libSDL_gl4es.a` and an `SDL_ttf` for it; `SDL.h` of version 1.2 is not there.[^image]

The libraries for the user's machine are another matter. A statically linked program carries SDL and GL4ES in its own file. `ogles2.library`, `minigl.library`, `mesa.library`, AHI and AmigaInput must be installed on the machine that runs it.

---

## SDL: Which 3D Library a Context Gets

The port looks at the profile and the version that the program requests with `SDL_GL_SetAttribute()` **before** it creates the window:[^select]

| Profile mask | Version | Library | Runs on |
|---|---|---|---|
| none (the default mask) | exactly 1.3 | minigl.library | cards with a Warp3D driver: R200 and older, newer ones with NovaBridge or `W3D_SI` |
| `SDL_GL_CONTEXT_PROFILE_ES` | exactly 2.0 | ogles2.library | cards with a Nova driver |
| anything else | whatever was asked | mesa.library | Southern Islands and Polaris with the drivers that Mesa needs, see [Mesa](#mesa) |

The readme states the rule in these words: a Mesa context "will be attempted if versions don't match exactly to MiniGL or OGLES2". A program that asks for OpenGL 2.1, as most desktop ports do, therefore asks for Mesa and gets nothing on a machine without it. So does a program that sets no attribute at all: the default of SDL 2 for a desktop build is version 2.1 with no profile, not 1.3. SDL does not fall back to another library by itself. If your renderer can live with OpenGL ES 2, ask for it by its three numbers, as the example does.

The source of the port shows the same order: MiniGL first, then ogles2, then Mesa, the last one for ES 2.0 and 3.0 to 3.2, for core profiles from 3.2, and for compatibility versions 1.0 to 4.6.

For desktop OpenGL 2.x **without Mesa**, the route is GL4ES. An SDL library built for it replaces the OpenGL part of SDL; see [GL4ES](#gl4es).

---

## Building an SDL Program

| Wish | Build line in the image | Checked |
|---|---|---|
| SDL 2, newlib, static | `ppc-amigaos-gcc game.c -o game -lSDL2` | links |
| SDL 2, clib4, static | `ppc-amigaos-gcc -mcrt=clib4 game.c -o game -lSDL2` | links |
| SDL 3, newlib, static | `ppc-amigaos-gcc game.c -o game -lSDL3` | links |
| SDL 2 as shared object | `-use-dynld -lSDL2`, as the readme gives it | **does not link**; with `-athread=native` added it links, and SDL is still static: see below |

**`-lSDL2` links statically in the image.** The shared objects are there only under their versioned names, `libSDL2-2.32.so`; the link `libSDL2.so` that the linker looks for is made by the installer of the SDL package on an Amiga. The readme's line `-use-dynld -lSDL2` stops in the image with undefined `__gthread_` symbols from `libgcc.so`, as every `-use-dynld` link does there until a thread model is named ([Shared Objects](../04_executables/shared_objects.md)). With `-use-dynld -athread=native -lSDL2` it links, and the linker still takes `libSDL2.a`: the program then needs `libgcc.so` and `libc.so` at run time and carries SDL in its own file. A static program is the usual form anyway, as the readme says.

**`sdl2-config` and `sdl2.pc` print paths of a native installation**, `/SDK/local/newlib/...`. They are of no use to a cross build as they are; the compiler of the image already searches `SDK/local/newlib/include`, so `#include <SDL2/SDL.h>` works without any `-I`.

**The OpenGL headers need a path.** `SDL_opengles2.h` includes `<GLES2/gl2.h>`, and the image keeps that file below `clib4/include/ogles2`, together with `proto/ogles2.h` one level up. Without both `-I` options of the build line in [Basic Use](#basic-use) the compiler stops with `GLES2/gl2platform.h: No such file or directory`. These directories contain only headers of ported libraries, no C runtime, and a newlib program can use them.

**Plain `gl` calls are macros.** The adapted `GLES2/gl2platform.h` includes the inline header of ogles2.library, which turns `glClear(x)` into `IOGLES2->glClear(x)`. The static SDL library defines the global `IOGLES2` and fills it when it loads ogles2.library, which happens when the window with `SDL_WINDOW_OPENGL` is created. So the calls of the program link without a further library, and they work only after the context exists. A program that stores `gl` functions in pointers must fetch them with `SDL_GL_GetProcAddress()`, because a macro has no address; [OpenGL ES 2 in Practice](opengl_es2_in_practice.md#how-plain-gl-calls-resolve) has the details.[^link]

---

## Complete Example: SDL 2 With an OpenGL ES 2 Context

```c inc=ogles2
/* sdl_gles2.c: SDL 2 window with an OpenGL ES 2 context, until close or Esc. */
#include <SDL2/SDL.h>
#include <SDL2/SDL_opengles2.h>
#include <stdio.h>

int main(int argc, char **argv)
{
    SDL_Window *win = NULL;
    SDL_GLContext ctx = NULL;
    int running = 1, w = 640, h = 480, rc = 20;

    if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_EVENTS) != 0) {
        printf("SDL_Init: %s\n", SDL_GetError());
        return 20;
    }
    /* Exactly ES 2.0 selects ogles2.library in the AmigaOS 4 port. */
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_PROFILE_MASK, SDL_GL_CONTEXT_PROFILE_ES);
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_MAJOR_VERSION, 2);
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_MINOR_VERSION, 0);
    SDL_GL_SetAttribute(SDL_GL_DEPTH_SIZE, 16);

    win = SDL_CreateWindow("SDL 2 with OpenGL ES 2",
              SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED, w, h,
              SDL_WINDOW_OPENGL | SDL_WINDOW_RESIZABLE);
    if (win != NULL)
        ctx = SDL_GL_CreateContext(win);
    if (ctx == NULL) {
        printf("no window or context: %s\n", SDL_GetError());
        goto out;
    }
    if (SDL_GL_SetSwapInterval(1) != 0)
        printf("no vertical sync: %s\n", SDL_GetError());
    printf("%s\n", (const char *)glGetString(GL_VERSION));

    while (running) {
        SDL_Event ev;
        float t = SDL_GetTicks() / 1000.0f;

        while (SDL_PollEvent(&ev)) {
            if (ev.type == SDL_QUIT)
                running = 0;
            else if (ev.type == SDL_KEYDOWN &&
                     ev.key.keysym.scancode == SDL_SCANCODE_ESCAPE)
                running = 0;
            else if (ev.type == SDL_WINDOWEVENT &&
                     ev.window.event == SDL_WINDOWEVENT_SIZE_CHANGED)
                SDL_GL_GetDrawableSize(win, &w, &h);
        }
        glViewport(0, 0, w, h);
        glClearColor(0.5f + 0.5f * SDL_sinf(t), 0.2f, 0.4f, 1.0f);
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
        /* ... shaders, buffers and draw calls as on any other system ... */
        SDL_GL_SwapWindow(win);
    }
    rc = 0;

out:
    if (ctx != NULL)
        SDL_GL_DeleteContext(ctx);
    if (win != NULL)
        SDL_DestroyWindow(win);
    SDL_Quit();
    return rc;
}
```

> [!NOTE]
> Compiles and links in the image, for newlib and for clib4; not run. On a machine without a card that Nova supports, the creation of the context must fail, and the program then prints the text of `SDL_GetError()` and ends.

Three details are specific to this port, all read in its source:[^port]

- **Vertical sync.** `SDL_GL_SetSwapInterval(1)` does not pass a flag to ogles2.library; the context is always created with `OGLES2_CCT_VSYNC` 0. The swap function of the port calls `WaitTOF()` of graphics.library before `aglSwapBuffers()` instead, in a window as on a screen. What that wait is worth on each machine is the subject of [Full Screen and Frame Loop](../06_graphics/fullscreen_and_frame_loop.md).
- **Full screen.** `SDL_WINDOW_FULLSCREEN` opens a screen of the port's own, without compositing, and a borderless backdrop window on it.
- **Mouse.** The window traps the right mouse button (`WFLG_RMBTRAP`), so it reaches the program as a button and opens no menu. Relative mouse mode uses `IDCMP_DELTAMOVE`; a grabbed pointer uses `WA_GrabFocus` and `WA_MouseLimits`.

---

## GL4ES

GL4ES presents desktop OpenGL 1.x and 2.x and translates it to OpenGL ES 2 calls: the matrix stack, lighting and `glBegin()` become shaders that it generates, and GLSL of the desktop dialect is rewritten. On AmigaOS 4 it is a **link library**, not a system library. It opens `ogles2.library` itself, so the user needs exactly what an [ogles2 program](opengl_es2.md) needs: a card with a Nova driver and Enhancer Software.

**The context.** GL4ES has no context API of its own on this system. It defines functions with the names of the ogles2 ones (`aglCreateContext2()`, `aglMakeCurrent()`, `aglSwapBuffers()`, `aglDestroyContext()`, `aglSetParams2()`, `aglGetProcAddress()`) as ordinary C functions that do their own bookkeeping and then call the library. The tags are those of [ogles2](opengl_es2.md#creating-a-context). No header of the package declares these functions; the examples of the image declare them by hand, and so does this one.

```c inc=GL4ES
/* gl4es_triangle.c: desktop OpenGL 1.x calls through GL4ES, in a window. */
#include <GL/gl.h>
#include <intuition/intuition.h>
#include <proto/exec.h>
#include <proto/intuition.h>

/* GL4ES brings its own functions with the names of the ogles2 ones.  No
   header of the package declares them, and the tag is the value that
   ogles2/ogles2_defs.h gives OGLES2_CCT_WINDOW. */
void *aglCreateContext2(ULONG *errcode, struct TagItem *tags);
void aglDestroyContext(void *context);
void aglMakeCurrent(void *context);
void aglSwapBuffers(void);
#define CCT_WINDOW ((1UL << 31) + 1)

int main(void)
{
    struct Window *win;
    struct TagItem tags[] = { { CCT_WINDOW, 0 }, { TAG_DONE, 0 } };
    ULONG err = 0;
    void *ctx = NULL;
    BOOL running = TRUE;

    win = IIntuition->OpenWindowTags(NULL,
              WA_Title, "GL4ES",
              WA_InnerWidth, 640, WA_InnerHeight, 480,
              WA_DragBar, TRUE, WA_DepthGadget, TRUE, WA_CloseGadget, TRUE,
              WA_Activate, TRUE,
              WA_IDCMP, IDCMP_CLOSEWINDOW,
              TAG_DONE);
    if (win == NULL)
        return 20;
    tags[0].ti_Data = (ULONG)win;
    ctx = aglCreateContext2(&err, tags);
    if (ctx != NULL) {
        aglMakeCurrent(ctx);
        glViewport(0, 0, 640, 480);
        while (running) {
            struct Message *msg;

            glClearColor(0.0f, 0.0f, 0.2f, 1.0f);
            glClear(GL_COLOR_BUFFER_BIT);
            glBegin(GL_TRIANGLES);              /* fixed function, as in 1.x */
            glColor3f(1.0f, 0.0f, 0.0f); glVertex2f(0.0f, 0.8f);
            glColor3f(0.0f, 1.0f, 0.0f); glVertex2f(-0.7f, -0.6f);
            glColor3f(0.0f, 0.0f, 1.0f); glVertex2f(0.7f, -0.6f);
            glEnd();
            aglSwapBuffers();

            IExec->WaitPort(win->UserPort);     /* a still picture: sleep */
            while ((msg = IExec->GetMsg(win->UserPort)) != NULL) {
                if (((struct IntuiMessage *)msg)->Class == IDCMP_CLOSEWINDOW)
                    running = FALSE;
                IExec->ReplyMsg(msg);
            }
        }
        aglDestroyContext(ctx);
    }
    IIntuition->CloseWindow(win);
    return ctx != NULL ? 0 : 20;
}
```

> [!NOTE]
> Compiles and links in the image with both lines below; not run. `IExec` and `IIntuition` come from `-lauto`. A moving picture needs the loop of [OpenGL ES 2 in Practice](opengl_es2_in_practice.md#complete-example-a-textured-quad-in-a-frame-loop), which does not wait for a message.

```sh
# newlib
ppc-amigaos-gcc -O2 -Wall -I$SDK/local/common/include/GL4ES gl4es_triangle.c -o gl4es_triangle \
    -L$SDK/local/newlib/lib/GL4ES -lgl4es -lauto
# clib4
ppc-amigaos-gcc -mcrt=clib4 -O2 -Wall -I$SDK/local/clib4/include/GL4ES gl4es_triangle.c \
    -o gl4es_triangle -L$SDK/local/clib4/lib/GL4ES -lGL -lauto
```

GL4ES is not tied to clib4: the image has it for both runtimes, under different names. Add `-lGLU_gl4es` for the GLU functions with newlib; the image has no GLU for clib4.

**SDL with GL4ES.** `libSDL2_gl4es.a` and `libSDL_gl4es.a` in `newlib/lib/GL4ES` are builds of SDL 2 and SDL 1.2 whose OpenGL functions create a GL4ES context. A program linked with `-lSDL2_gl4es -lgl4es` asks SDL for an ordinary OpenGL 2.1 context and gets one from GL4ES. Their SDL versions are not stated in the files, and the image has no headers for SDL 1.2.

**What GL4ES does not do**, in the words of its readme: reading the depth or stencil buffer does not work, there is no accumulation buffer and no `GL_FEEDBACK` mode, a frame buffer object has one color attachment, 3D textures are a single layer, and the shader conversion is "really crude", so that only simple shaders work. It exposes OpenGL 2.1 by default. It calls its AmigaOS 4 support work in progress.

**Settings.** GL4ES reads environment variables at start, for example `LIBGL_VSYNC`, `LIBGL_FPS`, `LIBGL_NOBANNER`, `LIBGL_SHRINK` for large textures and `LIBGL_BATCH` to merge draw calls; `USAGE.md` in the image lists all of them. On AmigaOS a user sets them with `SetEnv`. Which of them have an effect in the AmigaOS build was not examined here.[^gl4es]

---

## Mesa

Mesa is the newest of the three paths and the only one that offers OpenGL beyond 2.1 and OpenGL ES 3. The image contains its developer files and nothing else: no library to run, no example, no documentation.

What the headers establish:[^mesa]

- The library is `mesa.library`, interface `"main"` version 1, global `IMesa`. `mesa/mesa_defs.h` holds the types and tags, and the unchanged Khronos headers stand below `common/include/mesa` (`GL/`, `GLES2/`, `GLES3/`, `KHR/`).
- Every OpenGL function is a method of the interface: 1,301 of them. `common/lib/mesa/libGL.a` holds one stub for each, which calls through `IMesa`, and `libGLESv2.a` holds 358 for OpenGL ES. Ported code with plain `gl` names links against these.
- A context is separate from the thing it draws into, as in EGL:

| Step | Method | Tags |
|---|---|---|
| 1. Wrap the window | `MesaCreateWindowDrawable(window, tags, &drawable)` | `MESA_DRAWABLE_DEPTH_BITS`, `MESA_DRAWABLE_STENCIL_BITS`, `MESA_DRAWABLE_SAMPLES`, `MESA_DRAWABLE_DOUBLE_BUFFERED` |
| 2. Create the context | `MesaCreateContext(drawable, tags, &context)` | `MESA_CONTEXT_API` (`MESA_API_OPENGL` or `MESA_API_GLES2`), `MESA_CONTEXT_PROFILE`, `MESA_CONTEXT_MAJOR_VERSION`, `MESA_CONTEXT_MINOR_VERSION`, `MESA_CONTEXT_SHARE_WITH` |
| 3. Make it current | `MesaMakeCurrent(context, draw, read)` | |
| 4. Each frame | `gl` calls, then `MesaSwapBuffers(drawable)` | |
| 5. End | `MesaUnbindCurrent()`, `MesaDestroyContext()`, `MesaDestroyDrawable()` | |

Every method returns a `MesaStatus`, with `MESA_STATUS_OK` as 0 and codes such as `MESA_STATUS_SCREEN_UNAVAILABLE`, `MESA_STATUS_CONTEXT_FAILED` and `MESA_STATUS_GPU_FAILED`. The header promises that an unsupported tag is rejected and never ignored. `MesaCreateBitmapDrawable()` draws into a bitmap of your own, and `MesaGetProcAddress()` finds a function by name. `MESA_DRAWABLE_SAMPLES` asks for multisampling, for which the context tags of ogles2.library have no counterpart.

The SDL port calls these methods in exactly this order, which is the only use of them that we have seen. **We have not built or run a Mesa program**, and the base has no account of its limits, its speed or its errors. What the user needs is stated by the author of the port and repeated in the [3D overview](3d_overview.md#bridges-and-newer-paths): FE Update 3 and a current RadeonHD or RadeonRX driver. For everything else read the readme in the Mesa archive on OS4Depot.

Mesa's `GL/gl.h` is the fourth file of that name in the image, next to those of MiniGL and of GL4ES for two runtimes. Give the compiler exactly one of the directories.

---

## Choosing a Path for a Port

| Path | The user must have | OpenGL level | C runtime | Take it when |
|---|---|---|---|---|
| SDL or own code with [MiniGL](minigl.md) | a card with a Warp3D driver; MiniGL is part of AmigaOS | 1.3 subset, no shaders | newlib, clib2, clib4 | the game is fixed-function OpenGL 1.x and old cards matter |
| SDL or own code with [ogles2](opengl_es2.md) | a card with a Nova driver, Enhancer Software ([what a program may assume without it](../16_updates/enhancer_software.md#what-a-program-may-assume-without-the-package)) | ES 2.0 | newlib or clib4 | the renderer is, or can become, OpenGL ES 2; fewest layers |
| GL4ES | the same as ogles2; nothing more, it is linked into the program | desktop 1.x to 2.1, with the limits above | newlib or clib4 | a desktop OpenGL port whose shaders are simple, for the users who have Enhancer Software today |
| Mesa | Southern Islands or Polaris, FE Update 3, a current RadeonHD or RadeonRX driver, mesa.library | up to 4.6 and ES 3.2, as its author states | not examined | the source needs OpenGL 3 or later, or shaders that GL4ES cannot convert |

No figures compare the speed of these paths in this base; none was measured.

---

## Best Practices

1. Set profile and version before `SDL_CreateWindow()`, and choose them by the library you want.
2. Treat a failed `SDL_GL_CreateContext()` as normal: print `SDL_GetError()` and name the cards that the chosen library supports.
3. Link SDL statically unless you have a reason not to.
4. Give the compiler one directory with OpenGL headers, the one of the library you link.
5. Fetch function pointers with `SDL_GL_GetProcAddress()`; do not take the address of a `gl` name.
6. Do not rely on `SDL_GL_SetSwapInterval()` alone for pacing; measure the time of a frame and sleep if the loop runs too fast.
7. Set `SDL_HINT_APP_NAME` before `SDL_Init()`; the port registers the program with application.library under that name.

---

## Pitfalls

### 1. The Generous Request: OpenGL 2.1 From SDL

```c fragment
/* WRONG on AmigaOS 4 unless mesa.library is installed: this is not 1.3
   and not ES 2.0, so the port tries Mesa and nothing else */
SDL_GL_SetAttribute(SDL_GL_CONTEXT_MAJOR_VERSION, 2);
SDL_GL_SetAttribute(SDL_GL_CONTEXT_MINOR_VERSION, 1);

/* RIGHT for ogles2.library */
SDL_GL_SetAttribute(SDL_GL_CONTEXT_PROFILE_MASK, SDL_GL_CONTEXT_PROFILE_ES);
SDL_GL_SetAttribute(SDL_GL_CONTEXT_MAJOR_VERSION, 2);
SDL_GL_SetAttribute(SDL_GL_CONTEXT_MINOR_VERSION, 0);
```

**Why it fails**: the library is chosen by an exact match, see [Which 3D Library a Context Gets](#sdl-which-3d-library-a-context-gets). For desktop OpenGL 2.1 without Mesa, link the GL4ES build of SDL.

### 2. The Missing Link: `-use-dynld -lSDL2` in the Image

The readme's line does not link in the image at all; it needs `-athread=native` as well. Then it produces a program with SDL linked statically, because `libSDL2.so` does not exist there. A program that must load SDL at run time needs that link, made by hand or by the installer of the SDL package, and the shared object on the user's machine. We did not build such a program.

### 3. The Lower-Case Name: Makefiles of the GL4ES Examples

The makefiles in `SDK/Examples/GL4ES` say `-lglu_gl4es`, and one source, `sdl2/example01`, includes `<GL/GLU.h>`. The files are called `libGLU_gl4es.a` and `GL/glu.h`. On an Amiga file names ignore case; in the image on Linux the build stops with "No such file". The makefiles name no include or library directory either, and the newlib examples include `proto/ogles2.h`, which the image has only below `clib4/include`. With the paths of this article and the names corrected, the `torus` example links.[^examples]

### 4. The Test in the Emulator

The readme of SDL says that emulators do not support hardware compositing or 3D, and names two helper programs for them. A context that cannot be created in QEMU or UAE says nothing about the program. The software renderer of SDL is the one that always works.

---

## FAQ

**Must I swap bytes in pixel data?** `SDL_endian.h` sets `SDL_BYTEORDER` to `SDL_BIG_ENDIAN` for PowerPC, and the packed formats such as `SDL_PIXELFORMAT_ARGB8888` are defined by value, not by byte position. Code that uses these names is right without changes. Code that casts pixels to bytes with an x86 layout in mind is not.

**Are AltiVec routines of SDL active?** No. The readme says that AltiVec support is disabled in the port for compatibility.

**SDL 2 or SDL 3?** Both are in the image and use the same system parts. SDL 3 lacks more subsystems (Camera, GPU, Pen, Sensor), and its readme says that the triangle geometry of the compositing renderer does not work properly.

---

## References

- Cross-compiler image `walkero/amigagccondocker:os4-gcc11`: `SDK/local/Documentation/SDL2/README-amigaos4.md`, `SDL3/README-amigaos4.md`, `GL4ES/README.md` and `USAGE.md`; `SDK/Examples/GL4ES`; `SDK/local/common/include/mesa/mesa_defs.h` and `interfaces/mesa.h`
- [SDL for AmigaOS 4, source repository](https://github.com/AmigaPorts/SDL): directories `src/video/amigaos4`, `src/audio/amigaos4`, `src/joystick/amigaos4`, `src/timer/amigaos4`, `src/thread/amigaos4`, branch SDL2 as of December 2026
- [GL4ES source repository](https://github.com/ptitSeb/gl4es)
- [Mesa for AmigaOS 4, OS4Depot](https://os4depot.net/?function=showfile&file=development/library/graphics/mesa.lha)
- [SDL 2 migration guide](https://wiki.libsdl.org/SDL2/MigrationGuide) and [SDL 3 migration guide](https://wiki.libsdl.org/SDL3/README/migration), named by the readme files

## See Also

- [3D Graphics Overview](3d_overview.md): which card runs which library
- [OpenGL ES 2](opengl_es2.md) and [OpenGL ES 2 in Practice](opengl_es2_in_practice.md): the library below SDL and GL4ES on modern cards
- [MiniGL](minigl.md): OpenGL 1.x for older cards
- [Full Screen and Frame Loop](../06_graphics/fullscreen_and_frame_loop.md): own screen, vertical sync and pacing
- [Input for Games](../08_gui/game_input.md): the IDCMP messages that SDL turns into its events
- [SDK Layout](../12_toolchain/sdk_layout.md): what the image adds to SDK 54.25

[^build]: Both lines were run in the image; the first links a program that includes only `<SDL2/SDL.h>`, the second the example of this article, also with `-mcrt=clib4`. Without the second `-I` the example stops at `ogles2/ogles2_defs.h`. The programs were not started.
[^backends]: Readme files of the SDL 2 and SDL 3 ports in the image for the renderers, the joystick table, the requirements and the unsupported subsystems. The IDCMP classes, the screen tags, the AHI unit and formats, the timer unit and the process creation were read in the source of the port, branch SDL2, December 2026. The library files in the image contain the names `ahi.device`, `AmigaInput.library`, `minigl.library`, `ogles2.library` and `mesa.library`.
[^image]: Listing of the image. Versions from `SDL_version.h`, `sdl2.pc`, `sdl3.pc` and `clib4/lib/GL4ES/pkgconfig/gl.pc`; the Mesa numbers from `mesa/mesa_defs.h`. That the two `_gl4es` SDL libraries create GL4ES contexts follows from their symbols, which call `aglCreateContext2`.
[^select]: `README-amigaos4.md` of SDL 2 and SDL 3, section "About OpenGL"; the order of the tests and the version ranges for Mesa from `src/video/amigaos4/SDL_os4video.c` of the port, branch SDL2, December 2026; the default version from `SDL_GL_ResetAttributes()` in `src/video/SDL_video.c` of the same branch, which the port does not override. The library in the image is 2.32.10 and may differ in the ranges.
[^link]: Linker runs in the image. `libSDL2.a` defines `IOGLES2`, `IMiniGL` and `IMesa` as global variables (symbol table). The include chain was read in `clib4/include/ogles2/GLES2/gl2platform.h`. When the library is loaded was read in the source of the port.
[^port]: `src/video/amigaos4/SDL_os4opengles2.c`, `SDL_os4modes.c`, `SDL_os4window.c` and `SDL_os4mouse.c` of the port, branch SDL2, December 2026. Not observed on a running system.
[^gl4es]: Symbol tables of `libgl4es.a` and `clib4/lib/GL4ES/libGL.a`: both define the `agl` functions and refer to `IOGLES2`; the newlib one contains the text "cannot open ogles2 Library". Declarations by hand: `SDK/Examples/GL4ES/from_minigl/torus/torus_gl4es.c`. Limits and variables: `README.md` and `USAGE.md` of GL4ES in the image, which describe the project for all systems.
[^mesa]: `mesa/mesa_defs.h` and `interfaces/mesa.h` in the image; stub counts from the symbol tables of the two link libraries; call order from `src/video/amigaos4/SDL_os4mesa.c` of the SDL port.
[^examples]: Tried in the image: the makefile line of `from_minigl/torus` fails at `GL/gl.h`; with `-I$SDK/local/common/include/GL4ES -I$SDK/local/clib4/include/ogles2 -I$SDK/local/clib4/include`, `-L$SDK/local/newlib/lib/GL4ES` and `-lGLU_gl4es` it links, with warnings about redefined constants.
