[← Home](../README.md) · [3D Graphics](README.md)

# MiniGL — OpenGL 1.x Over Warp3D, GLUT, Porting

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; minigl.library and mglut.library 2.21 to 2.24; cards with a Warp3D driver

## Overview

MiniGL is the OpenGL of AmigaOS for the older graphics cards. It offers the functions of OpenGL 1.x, the API of the late 1990s in which a program calls `glBegin()`, sends corners and colors, and lets the library do the mathematics of camera and light. Most OpenGL games and demos that run on AmigaOS 4 with Voodoo or older Radeon cards were ported with it.

The name understates it. MiniGL has the matrix stacks, lighting, fog, display lists, evaluators, NURBS surfaces, selection mode and four texture units. What it lacks is everything that needs a programmable chip, above all shaders.

It also has no way to draw without a card: **MiniGL has no software renderer**. It translates OpenGL calls into [Warp3D](warp3d.md) calls, and where there is no Warp3D driver, there is no MiniGL.[^intro] [Which Card Runs What](3d_overview.md#which-card-runs-what) lists the cards.

It consists of two shared libraries. **minigl.library** has OpenGL and the utility functions of GLU, **mglut.library** has GLUT (OpenGL Utility Toolkit), which opens the window and runs the event loop.

You should know the basics of OpenGL 1.x; this article explains what is different here.

---

## Basic Use

With GLUT, a program contains nothing that is special to AmigaOS:

```c fragment
/* Excerpt: display() clears, draws and calls glutSwapBuffers() */
glutInit(&argc, argv);
glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGB | GLUT_DEPTH);
glutCreateWindow("MiniGL");             /* from here on GL calls are allowed */
glEnable(GL_DEPTH_TEST);
glutDisplayFunc(display);
glutMainLoop();
```

The [complete program](#complete-example-a-program-with-glut) shows the drawing and the build command. A program that opens its own window uses [a context without GLUT](#a-context-without-glut).

---

## How MiniGL Works

```mermaid
graph TD
    P["Program: glBegin(), glDrawElements()"] -->|"inline or libGL.a stub"| CC["mini_CurrentContext"]
    P --> GT["mglut.library: window, events"]
    CC -->|"GLContextIFace"| M["minigl.library"]
    GT --> M
    M --> T["Transform, light, clip on the CPU (AltiVec if present)"]
    T --> W["Warp3D.library"]
    W --> H["W3D_R200, W3D_Radeon, W3D_Napalm, ..."]
```

Three design decisions explain most of the behavior you will see.

### The Current Context

A context is a `struct GLContextIFace`, and its address is held in one global variable of your program, `mini_CurrentContext`. Each `gl*` function is a small inline function that calls a method through this pointer:

```c sdk=mgl/minigl.h
#define CC mini_CurrentContext
MGLAPI void glBegin(GLenum mode)
	CC->GLBegin(mode);
```

There is no check for NULL. Calling a GL function before a context exists reads through a null pointer and crashes.

### Vertices Are Processed on the CPU

Warp3D draws triangles in screen coordinates. MiniGL multiplies matrices, computes lighting, clips against the view volume and up to six user planes, divides by w, and passes the result on. The cost of a scene is therefore CPU time. With AltiVec, vertex transformation and matrix multiplication use the vector unit; the environment variable `MiniGl/UseVectorUnit` set to `0` or `off` disables that. The X5000 gains nothing from it, because its CPU cores (e5500) have no AltiVec unit.

### Variants of a Function

Specific variants are mapped to one general one. `glVertex3f()`, `glVertex2i()` and the others all call `GLVertex4f` with floats; every color function ends in `GLColor4f`. The interface stays small, but `double` precision is lost at the first step.

### Where the Time Goes

How the work is divided shows in a profile of GLQuake on an emulated R200: 42 percent of the instructions were spent in the game and MiniGL together, 37.5 percent in the W3D_R200 driver, 6 percent in Warp3D.library. A `glBegin(GL_POLYGON)` with four vertices becomes one Warp3D draw call each time.[^profile]

---

## Complete Example: a Program With GLUT

```c inc=MiniGL
/* mgl_cube.c: GLUT program for MiniGL; link with -lglut -lGLU -lGL -lauto */
#include <GL/glut.h>
#include <stdio.h>
#include <stdlib.h>

static const char USED stack_cookie[] = "$STACK:65536";

static GLfloat angle;

static void display(void)
{
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
    glLoadIdentity();
    glTranslatef(0.0f, 0.0f, -4.0f);
    glRotatef(angle, 1.0f, 1.0f, 0.0f);
    glutSolidCube(1.5);
    glutSwapBuffers();
}

static void reshape(int w, int h)
{
    glViewport(0, 0, w, h);
    glMatrixMode(GL_PROJECTION);
    glLoadIdentity();
    gluPerspective(45.0, (GLdouble)w / (h ? h : 1), 1.0, 20.0);
    glMatrixMode(GL_MODELVIEW);
}

static void idle(void)
{
    angle += 1.0f;
    if (angle >= 360.0f)
        exit(0);                        /* one turn, then stop */
    glutPostRedisplay();
}

int main(int argc, char **argv)
{
    GLint units = 0, size = 0;

    glutInit(&argc, argv);
    glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGB | GLUT_DEPTH);
    glutInitWindowSize(400, 300);
    glutCreateWindow("MiniGL");

    glGetIntegerv(GL_MAX_TEXTURE_UNITS_ARB, &units);
    glGetIntegerv(GL_MAX_TEXTURE_SIZE, &size);
    printf("%s | %s\n%d units, %d texels\n%s\n",
           (const char *)glGetString(GL_RENDERER),
           (const char *)glGetString(GL_VERSION), units, size,
           (const char *)glGetString(GL_EXTENSIONS));

    glEnable(GL_DEPTH_TEST);
    glEnable(GL_LIGHTING);
    glEnable(GL_LIGHT0);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);

    glutDisplayFunc(display);
    glutReshapeFunc(reshape);
    glutIdleFunc(idle);
    glutMainLoop();
    return 0;
}
```

The build command, with the MiniGL developer files installed:

```sh
SDKL=/opt/ppc-amigaos/ppc-amigaos/SDK/local      # cross compiler; SDK:local on AmigaOS
ppc-amigaos-gcc -mcrt=newlib -O2 -I$SDKL/common/include/MiniGL mgl_cube.c -o mgl_cube \
    -L$SDKL/newlib/lib/MiniGL -lglut -lGLU -lGL -lauto
```

The program starts with the line `MiniGL/Warp3D ATI Radeon (radeon r200) | 1.3` on an emulated R200 and ends by itself.[^cube]

Keep the order of the libraries, because GLUT uses GLU and GLU uses GL. The stack cookie `$STACK:65536` asks the shell for a larger stack; the demos of the package carry one, and the NURBS functions need it. The context exists after `glutCreateWindow()`, not before, so every GL call belongs below that line. And `glutMainLoop()` does not return in the original GLUT, which is why programs leave with `exit()`.

### Where the Developer Files Are

SDK 54.25 has the MiniGL headers in the common include directory: `mgl/`, `interfaces/` and `proto/` directly, and `GL/` one level deeper, below `MiniGL/`. So the compiler needs an additional path ending in `include/MiniGL`. The static libraries `libGL.a`, `libGLU.a` and `libglut.a` are one level deeper, too: in `newlib/lib/MiniGL/`, `clib2/lib/MiniGL/` and `clib4/lib/MiniGL/` below `local`. So the linker needs a `-L` path as well. GL4ES and Mesa have their own `GL/gl.h`; see [3D overview](3d_overview.md#pitfalls).

---

## A Context Without GLUT

A program that handles its own window and events uses the library interface:[^window]

```c inc=MiniGL
/* mgl_window.c: a MiniGL context without GLUT; link with -lGL -lauto */
#include <GL/gl.h>
#include <mgl/gl.h>
#include <mgl/minigl.h>
#include <intuition/intuition.h>
#include <proto/exec.h>
#include <proto/intuition.h>
#include <proto/minigl.h>
#include <stdio.h>

struct Library *MiniGLBase;
struct MiniGLIFace *IMiniGL;

int main(void)
{
    void *ctx = NULL;
    BOOL running = TRUE;
    float blue = 0.0f;

    MiniGLBase = IExec->OpenLibrary("minigl.library", 2);
    if (MiniGLBase != NULL)
        IMiniGL = (struct MiniGLIFace *)
            IExec->GetInterface(MiniGLBase, "main", 1, NULL);
    if (IMiniGL != NULL)
        ctx = IMiniGL->CreateContextTags(
                  MGLCC_Windowed, TRUE,
                  MGLCC_Width, 400, MGLCC_Height, 300,
                  MGLCC_Buffers, 2,
                  MGLCC_CloseGadget, TRUE,
                  TAG_DONE);
    if (ctx != NULL) {
        struct Window *win;

        mglMakeCurrent(ctx);
        mglEnableSync(GL_TRUE);         /* swap waits for the vertical blank */
        win = mglGetWindowHandle();     /* the window that MiniGL opened */
        if (!IIntuition->ModifyIDCMP(win, IDCMP_CLOSEWINDOW | IDCMP_RAWKEY))
            running = FALSE;
        while (running) {
            struct IntuiMessage *msg;

            /* take what has arrived; never wait here */
            while ((msg = (struct IntuiMessage *)IExec->GetMsg(win->UserPort))) {
                if (msg->Class == IDCMP_CLOSEWINDOW)
                    running = FALSE;
                IExec->ReplyMsg((struct Message *)msg);
            }
            blue = blue < 1.0f ? blue + 0.01f : 0.0f;
            glClearColor(0.0f, 0.2f, blue, 1.0f);
            glClear(GL_COLOR_BUFFER_BIT);
            mglSwitchDisplay();
        }
        mglDeleteContext();
    } else {
        printf("no MiniGL context\n");
    }
    if (IMiniGL != NULL)
        IExec->DropInterface((struct Interface *)IMiniGL);
    if (MiniGLBase != NULL)
        IExec->CloseLibrary(MiniGLBase);
    return 0;
}
```

The loop asks the window for its messages with `GetMsg()`, which does not wait, and draws the next frame. The window belongs to MiniGL; `mglGetWindowHandle()` returns it, and `ModifyIDCMP()` tells Intuition which messages the program wants. The SDK example `drawbuffer.c` does the same. Key codes, the mouse and the loss of focus are described in [Input for Games](../08_gui/game_input.md), pacing in [Full Screen and Frame Loop](../06_graphics/fullscreen_and_frame_loop.md).

The tags `MGLCC_...` in `mgl/gl.h` select size, screen mode, number of buffers, close gadget, stencil buffer and more. The header gives a comment to five of them only, and the README describes none; the meaning of the others is taken from their names and from the examples:

| Tag | Meaning |
|---|---|
| `MGLCC_Width`, `MGLCC_Height` | size of the drawing area |
| `MGLCC_Windowed` | TRUE: a window on the public screen, as in the examples. That MiniGL opens a screen of its own without it follows from the names `MGLCC_ScreenMode` and `MGLCC_CloseWorkbench`; not documented, not tested |
| `MGLCC_ScreenMode` | display ID for that screen ([Choosing a Mode](../06_graphics/displays_and_modes.md#choosing-a-mode)); by its name, not tested |
| `MGLCC_PixelDepth` | bits per pixel; the SDK example passes 16 |
| `MGLCC_Buffers` | 2 for double buffering |
| `MGLCC_CloseGadget`, `MGLCC_SizeGadget` | gadgets of the window |
| `MGLCC_WindowLeft`, `MGLCC_WindowTop`, `MGLCC_OffsetX`, `MGLCC_OffsetY` | position; by their names, not tested |
| `MGLCC_StencilBuffer` | TRUE to allocate a stencil buffer |
| `MGLCC_Bitmap` | draw into a bitmap of the program; by its name, not tested |
| `MGLCC_PrivateBuffers`, `MGLCC_FrontBuffer`, `MGLCC_BackBuffer` | the program supplies the buffers as bitmaps: 1 for one, 2 for two. The SDL port uses this to draw into its own window |
| `MGLCC_VertexBufferSize`, `MGLCC_TextureBufferSize`, `MGLCC_VBOSize` | sizes of internal buffers |

For full screen with your own input handling, the safe way is a screen and a window of your own and a context with private buffers, as the SDL port does it; the simple way would be to leave out `MGLCC_Windowed` and take the window from `mglGetWindowHandle()`, which is not documented and was not tried here.[^tags] `CreateContext()` with tags is the replacement for the many `mglChoose...()` functions of version 1.x, which some old sources still call. Their prototypes, and that of `MGLInit()`, are still in `mgl/gl.h`, but `libGL.a` of version 2.24 does not define them, so such a program compiles and then fails to link.

Useful methods of the context, with their inline names:

| Function | Purpose |
|---|---|
| `mglSwitchDisplay()` | show the finished frame |
| `mglEnableSync()` | wait for the vertical blank |
| `mglGetWindowHandle()` | the Intuition window, for your own IDCMP handling |
| `mglResizeContext()` | after a size change |
| `mglLockMode()` | when to take the Warp3D lock, see below |
| `mglPinTexture()` | keep a texture in video memory |
| `mglSetTextureRenderTarget()` | draw into a texture; 0 returns to the window |
| `mglGetProcAddress()` | look up a function by name |

---

## Coverage: Which Functions Are Missing

The header `GL/gl.h` of MiniGL is the complete one for OpenGL 1.1. The library is not. Of 336 declared functions, 55 have no implementation:[^coverage]

| Group | Missing |
|---|---|
| Accumulation buffer | `glAccum`, `glClearAccum` |
| Color index mode | all `glIndex*`, `glIndexMask`, `glIndexPointer`, `glClearIndex` |
| Feedback mode | `glFeedbackBuffer`, `glPassThrough` |
| Edge flags | `glEdgeFlagPointer`, `glEdgeFlagv` |
| Pixel maps | `glPixelMap*`, `glGetPixelMap*` |
| Texture coordinates | `glTexCoord3*` for double, int and short; most vector and short variants of 1, 2 and 4 |
| Texture generation | `glTexGend`, `glTexGenf` and their vector variants for double and int (`glTexGeni` and `glTexGenfv` exist) |
| Queries | `glGetTexGen*`, `glGetTexEnvfv`, `glGetPolygonStipple` |
| Fog | `glFogiv` |

They fail at link time, or with the inline headers as an implicit or unresolved function. The usual repair is one line: replace `glTexCoord2dv(v)` with `glTexCoord2f(v[0], v[1])`.

Beyond 1.1, these are available: `glActiveTexture()` and `glMultiTexCoord2f()`/`4f()`, `glDrawRangeElements()`, compiled vertex arrays, buffer objects. **There are no shaders, no frame buffer objects in the OpenGL sense, no 3D textures and no `glBlendFuncSeparate()`.**

### Limits Compiled Into the Library

```c sdk=mgl/config.h
#define MGL_MODELVIEW_STACK_SIZE   40
#define MGL_PROJECTION_STACK_SIZE  10
#define MGL_TEXTURE_STACK_SIZE     10
#define MGL_ATTRIB_STACK_SIZE 30
#define NAME_STACK_SIZE 40
#define MGL_MAXVERTS 2048
#define MAX_TEXTURE_UNITS	4
#define MGL_MAX_LIGHTS			8
#define MGL_MAX_CLIPPLANES		6
#define MGL_MAX_EVAL_ORDER		20
```

The number of texture units is the smaller of four and what the driver has. Ask with `GL_MAX_TEXTURE_UNITS_ARB`.

The library builds its extension string at run time from the capabilities of the driver. On an emulated R200, version 2.21 reports `GL_VERSION` "1.3", three texture units with 2048 texels, and among others the extensions `GL_ARB_multitexture`, `GL_EXT_compiled_vertex_arrays`, `GL_ARB_texture_env_combine`, `GL_ARB_texture_env_crossbar`, `GL_ARB_texture_env_dot3`, `GL_ARB_vertex_buffer_object`, `GL_EXT_texture_compression_s3tc` and `GL_EXT_texture_filter_anisotropic`. There is no extension for textures whose sides are no power of two.

---

## Locking

Warp3D needs the hardware lock while it draws, and the lock can stop the whole system ([Warp3D](warp3d.md)). MiniGL hides it. The header names three modes, `MGL_LOCK_AUTOMATIC`, `MGL_LOCK_MANUAL` and `MGL_LOCK_SMART`, and the library is built with "smart" preferred.

What "smart" does exactly is not documented. The README mentions a watchdog task, in the changes of 2.1 and 2.3, and possible deadlocks of the smart lock that 2.2 corrected. From the names and these remarks we conclude that the lock is kept across several draw calls and released after a time limit, a flush or the end of the frame:[^lock]

```mermaid
stateDiagram-v2
    [*] --> Unlocked
    Unlocked --> Locked: first draw call
    Locked --> Locked: more draw calls in time
    Locked --> Unlocked: time limit, flush, end of the frame
    Unlocked --> [*]: context deleted
    note right of Locked: exact rules inferred, not documented
```

Call `glFlush()` or finish the frame before long computations, and do not wait for user input between `glBegin()` and `glEnd()`.

---

## Porting Notes

1. **Start with the include path and the link order**, before changing the source. `-DMINIGL` is no longer needed since 2.1.
2. **Replace missing variants** from the table above.
3. **Keep textures at power-of-two sizes.** Warp3D demands it, and there is no extension for others in the string.
4. **Set every state you use.** The README of 2.23 admits that the defaults for the blend function and the texture filters were not those of the specification. Together with the driver bug described in [Warp3D](warp3d.md#pitfalls), a program that enables `GL_BLEND` without `glBlendFunc()` can show a white picture.
5. **Prefer vertex arrays to immediate mode.** Buffer objects compile, but they are ordinary memory: no upload is saved.
6. **Expect no error report.** Errors are set for `glGetError()`, but a missing Warp3D driver shows up as a failure to create the context.
7. **SDL programs** get a MiniGL context from the SDL 2 and SDL 3 ports when they ask for OpenGL 1.3 exactly, with no profile; any other version leads to another library. The ports are in the cross-compiler image, and [SDL, GL4ES and Mesa](sdl_gl4es_mesa.md#sdl-which-3d-library-a-context-gets) has the rule, the build line and what else SDL uses.

### Colors Given as Integers

If a port comes out too dark or in garish colors, look at how it sets them. The inline functions convert integer colors in their own way:

```c sdk=mgl/minigl.h
MGLAPI void glColor3b(GLbyte red, GLbyte green, GLbyte blue)
	CC->GLColor4f((GLfloat)red/255.0f,(GLfloat)green/255.0f,(GLfloat)blue/255.f, 1.0f);
MGLAPI void glColor3ui(GLuint red, GLuint green, GLuint blue)
	CC->GLColor4f((GLfloat)red/429496795.0f,(GLfloat)green/429496795.0f,(GLfloat)blue/429496795.f, 1.0f);
```

Two things deviate from OpenGL. A **signed** byte is divided by 255, not mapped so that 127 is full intensity: `glColor3b(127, 0, 0)` is half red. And the divisor for 32-bit values is 429,496,795, a tenth of the correct 4,294,967,295; a digit is missing, and every value above ten percent is out of range. `glColor3ub()` and the float functions are correct. Use those.

---

## Versions of MiniGL

| Version | Notable changes |
|---|---|
| 2.0 | shared libraries; evaluators, selection, `glDrawPixels()`, GLU project functions, much of GLUT |
| 2.2 | 1D textures, spotlights, rendering into your own bitmaps, AltiVec |
| 2.8 | anisotropic filtering |
| 2.11 | texture environment combine and dot3 extensions; flat shading per specification |
| 2.21 | buffer object functions (data stays in system memory), S3TC through a substitute compressor, depth read-back |
| 2.23 | `glMapBufferRange()`, base-vertex drawing, variants for the A1222 |
| 2.24 | `GL_VENDOR` contains the library version |

Both libraries are part of AmigaOS: 2.5 on the FE discs for the Sam460 and the Classic, 2.21 (30.11.2015) on the X5000 disc, 2.24 in FE Update 2. From 2.24 on, a program can read the version with `glGetString(GL_VENDOR)`; for older ones read `lib_Version` and `lib_Revision`.[^versions]

---

## When to Use MiniGL, and When Not

| Situation | Choice |
|---|---|
| Port of an OpenGL 1.x program, R200 or older card | **MiniGL** |
| The same port on Southern Islands or Polaris | GL4ES or Mesa; or MiniGL over NovaBridge, see [3D overview](3d_overview.md#bridges-and-newer-paths) |
| Program needs GLSL (OpenGL Shading Language) | [ogles2](opengl_es2.md) or Mesa |
| New program for old cards | MiniGL; [Warp3D](warp3d.md) only if its overhead hurts |

---

## Best Practices

1. Make no GL call before the context exists.
2. Set the blend function, the texture filters and every other state you use.
3. Use the float functions and `glColor3ub()`, not the other integer variants.
4. Draw with vertex arrays instead of immediate mode, and collect triangles with the same state.
5. Keep the sides of textures at powers of two.
6. End the frame or call `glFlush()` before a long computation.
7. Keep GL calls in one task and one module.
8. Test every pointer from `mglGetProcAddress()`.

---

## Pitfalls

### 1. The Early Call: GL Before the Context

```c fragment
/* WRONG: crashes, mini_CurrentContext is still NULL */
glutInit(&argc, argv);
glEnable(GL_DEPTH_TEST);
glutCreateWindow("demo");

/* RIGHT */
glutInit(&argc, argv);
glutCreateWindow("demo");
glEnable(GL_DEPTH_TEST);
```

**Why it fails**: the inline function dereferences the pointer at once. On systems where the GL library checks for a current context, the same mistake goes unnoticed.

### 2. The Second Pointer: `mini_CurrentContext` in Another Module

```c fragment
/* WRONG: excerpt from a plug-in with its own copy of libGL.a */
void plugin_draw(void) { glBegin(GL_TRIANGLES); /* ... */ }

/* RIGHT: the program passes its context */
void plugin_draw(void *ctx) { mglMakeCurrent(ctx); glBegin(GL_TRIANGLES); /* ... */ }
```

**Why it fails**: the pointer is a global variable in the static `libGL.a`. It follows that a plug-in or a shared object that is linked with its own copy of `libGL.a` has its own pointer, which is NULL.

### 3. The Shared Context: Two Tasks, One Pointer

For the same reason there is one current context for the program, not one for each task. A comment in the context structure states that a context is assumed to be used by one drawing thread only. Let one task draw, and send it messages from the others.

### 4. The Buggy Extension: Trusting the Compiled Vertex Arrays

`glLockArraysEXT()` is offered, but the configuration header calls the implementation "buggy and incomplete". Version 2.23 fixed some of it. If a port shows broken geometry, switch the extension off first.[^config]

### 5. The False Promise: Assuming Hardware Vertex Buffers

`GL_ARB_vertex_buffer_object` in the extension string makes engines choose their buffer path. In MiniGL the buffers are in system memory and exist for source compatibility only. An engine that tunes itself for real buffers may do more work than with plain arrays.

The string also does not prove that an **old binary** can get the functions. `mglGetProcAddress()` comes from the static `libGL.a`, so its table is as old as the program. The game Enelin7, built for MiniGL 2.0, sees the extension of the installed 2.24, gets 0 for `glGenBuffers` and jumps to it. A program linked with the current library gets valid pointers for `glGenBuffers` and `glGenBuffersARB`. Test each pointer that you look up:[^enelin]

```c fragment
/* WRONG: excerpt */
genBuffers = mglGetProcAddress("glGenBuffers");
genBuffers(1, &vbo);

/* RIGHT */
genBuffers = mglGetProcAddress("glGenBuffers");
if (genBuffers == NULL)
    use_vertex_arrays();
```

The pitfalls 2, 3 and 5 have one cause, the border between the static `libGL.a` in each module and the shared library:

```mermaid
flowchart TB
    subgraph PROG["Program, linked with its libGL.a"]
        T1["Task A: gl calls"]
        T2["Task B: gl calls"]
        MC["mini_CurrentContext:<br/>one global variable"]
        GP["Table of mglGetProcAddress():<br/>as old as this libGL.a"]
    end
    subgraph PLUG["Plug-in, linked with its own libGL.a"]
        T3["gl call"]
        MC2["a second mini_CurrentContext:<br/>NULL"]
    end
    subgraph LIB["minigl.library, the installed version"]
        CTX["Context: struct GLContextIFace"]
        EXT["Extension string"]
    end
    T1 --> MC
    T2 --> MC
    MC --> CTX
    T3 --> MC2
    MC2 --> X["read through a null pointer"]
    EXT -.->|"may name functions that<br/>the old table lacks"| GP
```

---

## Compared With Other Systems

| MiniGL | OpenGL on Linux | Where the comparison ends[^others] |
|---|---|---|
| `minigl.library`, a shared library | `libGL` | works only with a Warp3D driver; there is no software renderer |
| GLUT, or `CreateContextTags()` | GLUT, or GLX | there is no GLX |
| `mglGetProcAddress()` | `glXGetProcAddress()` | its table is as old as the program |
| `mglSwitchDisplay()` | `glXSwapBuffers()` | |
| buffer objects in system memory | buffer objects, usually in video memory | source compatibility only |

On AmigaOS 3.x, MiniGL was a static library, and a program opened its context with `mglChooseWindowMode()` and `MGLInit()`.[^old] Remove its old headers from the SDK before you use the new ones; the README asks for that expressly.

GLUT programs from Linux compile nearly unchanged.

If you learned modern OpenGL, think of 1998. Matrices are a stack in the API, and lighting is a state. Code for core profile 3.x cannot be brought to MiniGL in a sensible way.

---

## FAQ

**Does MiniGL support shaders?** No. Use [ogles2](opengl_es2.md), GL4ES or Mesa, on a card that supports them.

**The program ends with "no MiniGL context". Why?** Most often the card has no Warp3D driver, see [Which Card Runs What](3d_overview.md#which-card-runs-what).

**Why is the picture white or too dark?** White: set `glBlendFunc()`, see [Porting Notes](#porting-notes). Dark or garish: see [Colors Given as Integers](#colors-given-as-integers).

---

## References

- MiniGL 2.24 developer package: `README`, demos, `libGL.a`, `libGLU.a`, `libglut.a`
- SDK 54.25: `mgl/gl.h`, `mgl/minigl.h`, `mgl/config.h`, `mgl/context.h`, `interfaces/minigl.h`, `interfaces/glut.h`
- x5000-emu, `docs/qemu-patches.md` §3.130, §3.146
- [OpenGL 1.1 reference pages, Khronos registry](https://registry.khronos.org/OpenGL/)
- [Warp3D, Wikipedia](https://en.wikipedia.org/wiki/Warp3D): origin of MiniGL in game ports

## See Also

- [Warp3D](warp3d.md): the layer below, its lock and its driver bugs
- [3D Graphics Overview](3d_overview.md): cards, bridges and alternatives
- [OpenGL ES 2](opengl_es2.md): the way to shaders

[^intro]: MiniGL `README`, version 2.24. The current context and the inline functions of the next section are in `mgl/minigl.h`, the vector unit in the README under 2.2.
[^profile]: x5000-emu, `docs/qemu-patches.md` §3.146; the polygon: §3.130.
[^versions]: Changes from the README of version 2.24, versions from the files on the discs and in the update.
[^coverage]: Comparison of `MiniGL/GL/gl.h` with the functions in `mgl/minigl.h`, SDK 54.25.
[^cube]: Compiled without warnings and linked with the libraries of SDK 54.25 and with those of the MiniGL 2.24 developer package; run with minigl.library 2.21 and 2.24 on the emulated X5000. The need of the NURBS functions for stack: README under 2.1.
[^tags]: `mgl/gl.h` for the names and the five comments; `SDK/Examples/minigl/drawbuffer.c` for the use of `MGLCC_Windowed`, `MGLCC_CloseGadget`, `MGLCC_Buffers`, `MGLCC_PixelDepth` and for the message loop; `src/video/amigaos4/SDL_os4minigl.c` of the SDL port for the private buffers.
[^window]: An earlier version of this program, which showed one frame and ended after two seconds, was run on the same system and ended without an error message. The version with the message loop compiles; it was not run. The missing functions were looked for in the symbol table of `libGL.a` 2.24.
[^lock]: Modes and the preferred one from `mgl/config.h` and the headers; remarks from the README.
[^config]: `mgl/config.h`; the remark on threads in the section before is in `mgl/context.h`. The separate pointer of a second module is our conclusion from its definition in `libGL.a`.
[^enelin]: README under 2.21 for the buffers. The game: x5000-emu, `testdata/evidence/w3d-games/README.md`. The valid pointers were obtained on the emulated X5000.
[^others]: [GLX 1.4](https://registry.khronos.org/OpenGL/specs/gl/glx1.4.pdf), [GLUT 3](https://www.opengl.org/resources/libraries/glut/glut-3.spec.pdf) and the section on buffer objects in [OpenGL 1.5](https://registry.khronos.org/OpenGL/specs/gl/glspec15.pdf).
[^old]: [Makefile](https://hyperion-entertainment.com/svn/MiniGL/tags/H2RELEASE/makefile.68k) and [list of functions](https://www.hyperion-entertainment.com/svn/MiniGL/tags/start/doc/Functions) in the source of the old MiniGL.
