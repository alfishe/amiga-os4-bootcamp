[← Home](../README.md) · [3D Graphics](README.md)

# MiniGL — OpenGL 1.x over Warp3D

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE; minigl.library and mglut.library 2.21 to 2.24; cards with a Warp3D driver

## Overview

MiniGL is an implementation of a large subset of OpenGL 1.x. It translates OpenGL calls into [Warp3D](warp3d.md) calls. Most OpenGL games and demos that run on AmigaOS 4 with Voodoo or older Radeon cards were ported with it.

It consists of two shared libraries: **minigl.library** has OpenGL and the utility functions of GLU, **mglut.library** has GLUT, which opens the window and runs the event loop.

The name understates it. The matrix stacks, lighting, fog, display lists, evaluators, NURBS surfaces, selection mode and four texture units are there. What is missing is everything that needs a programmable chip, and everything for which there is no Warp3D driver: **MiniGL has no software renderer** [AutoDoc MiniGL README].

---

## Architecture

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

**1. The current context is an interface pointer.** A context is a `struct GLContextIFace`, and its address is held in one global variable of your program, `mini_CurrentContext`. Each `gl*` function is a small inline function that calls a method through this pointer [SDK mgl/minigl.h]:

```c sdk=mgl/minigl.h
#define CC mini_CurrentContext
MGLAPI void glBegin(GLenum mode)
	CC->GLBegin(mode);
```

The inline function has no check for NULL. Calling a GL function before a context exists reads through a null pointer and crashes.

**2. All vertex work happens on the CPU.** Warp3D draws triangles in screen coordinates. MiniGL multiplies matrices, computes lighting, clips against the view volume and up to six user planes, divides by w, and passes the result on. The cost of a scene is therefore CPU time. With AltiVec, vertex transformation and matrix multiplication use the vector unit; the environment variable `MiniGl/UseVectorUnit` set to `0` or `off` disables that [AutoDoc MiniGL README, 2.2]. The CPU cores of the X5000 (e5500) have no AltiVec unit, so this path does not help there.

**3. Specific variants are mapped to one general one.** `glVertex3f()`, `glVertex2i()` and the others all call `GLVertex4f` with floats; every color function ends in `GLColor4f`. The interface stays small, but `double` precision is lost at the first step.

The profile of GLQuake on the emulated R200 shows the balance: 42 percent of the instructions were spent in the game and MiniGL together, 37.5 percent in the W3D_R200 driver, 6 percent in Warp3D.library (x5000-emu, `docs/qemu-patches.md` §3.146). The profile also shows that `glBegin(GL_POLYGON)` with four vertices becomes one Warp3D draw call each time (§3.130).

---

## Versions

| Version | Notable changes |
|---|---|
| 2.0 | shared libraries; evaluators, selection, `glDrawPixels()`, GLU project functions, much of GLUT |
| 2.2 | 1D textures, spotlights, rendering into your own bitmaps, AltiVec |
| 2.8 | anisotropic filtering |
| 2.11 | texture environment combine and dot3 extensions; flat shading per specification |
| 2.21 | buffer object functions (data stays in system memory), S3TC through a substitute compressor, depth read-back |
| 2.23 | `glMapBufferRange()`, base-vertex drawing, variants for the A1222 |
| 2.24 | `GL_VENDOR` contains the library version |

The changes come from the README of version 2.24. Both libraries are part of AmigaOS: 2.5 on the FE discs for the Sam460 and the Classic, 2.21 (30.11.2015) on the X5000 disc and on the reference volume, 2.24 in FE Update 2 [RE module version strings]. From 2.24 on, a program can read the version with `glGetString(GL_VENDOR)`; for older ones read `lib_Version` and `lib_Revision`.

---

## Coverage of OpenGL

The header `GL/gl.h` of MiniGL is the complete one for OpenGL 1.1. **A prototype there does not mean that a function exists.** A comparison of the header with the functions in `mgl/minigl.h` (SDK 54.25) shows 55 declared functions of 336 without an implementation [SDK MiniGL/GL/gl.h, mgl/minigl.h]:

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

### Limits compiled into the library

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

The library builds its extension string at run time from the capabilities of the driver. On the emulated R200, version 2.21 reports among others `GL_ARB_multitexture`, `GL_EXT_compiled_vertex_arrays`, `GL_ARB_texture_env_combine`, `GL_ARB_texture_env_crossbar`, `GL_ARB_texture_env_dot3`, `GL_ARB_vertex_buffer_object`, `GL_EXT_texture_compression_s3tc` and `GL_EXT_texture_filter_anisotropic` [Live]. `GL_VERSION` is "1.3" there, and three texture units with 2048 texels are available [Live]. There is no extension for textures whose sides are no power of two.

---

## A Program with GLUT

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

**Status:** compiled without warnings and linked with these libraries, both from SDK 54.25 and from the MiniGL 2.24 developer package. The program was run with minigl.library 2.21 and 2.24 on the emulated X5000 with an R200 card [Live]. It starts with the line `MiniGL/Warp3D ATI Radeon (radeon r200) | 1.3` and ends by itself.

What to know about the pieces:

- **The order of libraries matters** for the static linker: GLUT uses GLU, GLU uses GL.
- **The stack cookie** `$STACK:65536` asks the shell for a larger stack. The demos of the package carry one; the NURBS functions need it [AutoDoc MiniGL README, 2.1].
- **The context exists after `glutCreateWindow()`**, not before. Every GL call belongs below that line.
- **`glutMainLoop()`** does not return in the original GLUT, and programs leave with `exit()`.

### Where the developer files are

SDK 54.25 has the MiniGL headers in the common include directory: `mgl/`, `interfaces/` and `proto/` directly, and `GL/` one level deeper, below `MiniGL/`. So the compiler needs an additional path ending in `include/MiniGL`. The static libraries `libGL.a`, `libGLU.a` and `libglut.a` are one level deeper, too: in `newlib/lib/MiniGL/`, `clib2/lib/MiniGL/` and `clib4/lib/MiniGL/` below `local`. So the linker needs a `-L` path as well [SDK]. GL4ES and Mesa have their own `GL/gl.h`; see [3D overview](3d_overview.md#pitfalls).

---

## A Context without GLUT

A program that handles its own window and events uses the library interface:

```c inc=MiniGL
/* mgl_window.c: a MiniGL context without GLUT; link with -lGL -lauto */
#include <GL/gl.h>
#include <mgl/gl.h>
#include <mgl/minigl.h>
#include <proto/exec.h>
#include <proto/dos.h>
#include <proto/minigl.h>
#include <stdio.h>

struct Library *MiniGLBase;
struct MiniGLIFace *IMiniGL;

int main(void)
{
    void *ctx = NULL;

    MiniGLBase = IExec->OpenLibrary("minigl.library", 2);
    if (MiniGLBase != NULL)
        IMiniGL = (struct MiniGLIFace *)
            IExec->GetInterface(MiniGLBase, "main", 1, NULL);
    if (IMiniGL != NULL)
        ctx = IMiniGL->CreateContextTags(
                  MGLCC_Windowed, TRUE,
                  MGLCC_Width, 400, MGLCC_Height, 300,
                  MGLCC_Buffers, 2,
                  TAG_DONE);
    if (ctx != NULL) {
        mglMakeCurrent(ctx);
        glClearColor(0.0f, 0.2f, 0.6f, 1.0f);
        glClear(GL_COLOR_BUFFER_BIT);
        mglSwitchDisplay();
        IDOS->Delay(100);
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

This one was run in the same guest and ended without an error message [Live]. The tags `MGLCC_...` in `mgl/gl.h` select size, screen mode, number of buffers, close gadget, stencil buffer and more [SDK mgl/gl.h]. `CreateContext()` with tags is the replacement for the many `mglChoose...()` functions of version 1.x, which some old sources still call. Their prototypes, and that of `MGLInit()`, are still in `mgl/gl.h`, but `libGL.a` of version 2.24 does not define them, so such a program compiles and then fails to link [RE symbol table of libGL.a 2.24].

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

## Locking

Warp3D needs the hardware lock while it draws, and the lock can stop the whole system ([Warp3D](warp3d.md)). MiniGL hides it. The header names three modes: `MGL_LOCK_AUTOMATIC`, `MGL_LOCK_MANUAL` and `MGL_LOCK_SMART`. The library is built with "smart" preferred [SDK mgl/config.h]. The README mentions a watchdog task, in the changes of 2.1 and 2.3, and possible deadlocks of the smart lock that 2.2 corrected [AutoDoc MiniGL README]. From the names and these remarks, the lock is kept across several draw calls and released after a time limit, a flush or the end of the frame; the exact rules are not documented [Inferred].

```mermaid
stateDiagram-v2
    [*] --> Unlocked
    Unlocked --> Locked: first draw call
    Locked --> Locked: more draw calls in time
    Locked --> Unlocked: time limit, flush, end of the frame
    Unlocked --> [*]: context deleted
    note right of Locked: exact rules inferred, not documented
```

For you this means: call `glFlush()` or finish the frame before long computations, and do not wait for user input between `glBegin()` and `glEnd()`.

---

## Porting Notes

1. **Start with the include path and the link order**, before changing the source. `-DMINIGL` is no longer needed since 2.1.
2. **Replace missing variants** from the table above.
3. **Keep textures at power-of-two sizes.** Warp3D demands it, and there is no extension for others in the string.
4. **Set every state you use.** The README of 2.23 admits that the defaults for the blend function and the texture filters were not those of the specification. Together with the driver bug described in [Warp3D](warp3d.md#pitfalls), a program that enables `GL_BLEND` without `glBlendFunc()` can show a white picture.
5. **Prefer vertex arrays to immediate mode.** Buffer objects compile, but they are ordinary memory: no upload is saved.
6. **Expect no error report.** Errors are set for `glGetError()`, but a missing Warp3D driver shows up as a failure to create the context.
7. **SDL programs** can use MiniGL through an SDL build with OpenGL support; the details depend on that build and are not covered here.

### Colors given as integers

The inline functions convert integer colors in their own way [SDK mgl/minigl.h]:

```c sdk=mgl/minigl.h
MGLAPI void glColor3b(GLbyte red, GLbyte green, GLbyte blue)
	CC->GLColor4f((GLfloat)red/255.0f,(GLfloat)green/255.0f,(GLfloat)blue/255.f, 1.0f);
MGLAPI void glColor3ui(GLuint red, GLuint green, GLuint blue)
	CC->GLColor4f((GLfloat)red/429496795.0f,(GLfloat)green/429496795.0f,(GLfloat)blue/429496795.f, 1.0f);
```

Two things deviate from OpenGL. A **signed** byte is divided by 255, not mapped so that 127 is full intensity: `glColor3b(127, 0, 0)` is half red. And the divisor for 32-bit values is 429,496,795, a tenth of the correct 4,294,967,295; a digit is missing. Every value above ten percent is out of range. `glColor3ub()` and the float functions are correct. Use those.

---

## When to Use MiniGL

| Situation | Choice |
|---|---|
| Port of an OpenGL 1.x program, R200 or older card | **MiniGL** |
| The same port on Southern Islands or Polaris | GL4ES or Mesa; or MiniGL over NovaBridge, see [3D overview](3d_overview.md#bridges-and-newer-paths) |
| Program needs GLSL (OpenGL Shading Language) | [ogles2](opengl_es2.md) or Mesa |
| New program for old cards | MiniGL; [Warp3D](warp3d.md) only if its overhead hurts |

---

## Pitfalls

### 1. GL calls before the context

Wrong:

```c fragment
/* crashes: mini_CurrentContext is still NULL */
glutInit(&argc, argv);
glEnable(GL_DEPTH_TEST);
glutCreateWindow("demo");
```

Why: the inline function dereferences the pointer at once. On systems where the GL library checks for a current context, the same mistake goes unnoticed. Right: move all GL calls behind `glutCreateWindow()`.

### 2. A copy of `mini_CurrentContext` in a second module

The pointer is a global variable in the static `libGL.a`. If a plug-in or a shared object is linked with its own copy of `libGL.a`, it has its own pointer, which is NULL. Pass the context to the module and call `mglMakeCurrent()` there [Inferred from the definition in libGL.a].

### 3. Two tasks, one pointer

For the same reason there is one current context for the program, not one for each task. A comment in the context structure states that a context is assumed to be used by one drawing thread only [SDK mgl/context.h].

### 4. Trusting the compiled vertex arrays

`glLockArraysEXT()` is offered, but the configuration header calls the implementation "buggy and incomplete" [SDK mgl/config.h]. Version 2.23 fixed some of it. If a port shows broken geometry, switch the extension off first.

### 5. Assuming hardware vertex buffers

`GL_ARB_vertex_buffer_object` in the extension string makes engines choose their buffer path. In MiniGL the buffers are in system memory and exist for source compatibility only [AutoDoc MiniGL README, 2.21]. An engine that tunes itself for real buffers may do more work than with plain arrays.

The string also does not prove that an **old binary** can get the functions. `mglGetProcAddress()` comes from the static `libGL.a`, so its table is as old as the program. The game Enelin7, built for MiniGL 2.0, sees the extension of the installed 2.24, gets 0 for `glGenBuffers` and jumps to it (x5000-emu, `testdata/evidence/w3d-games/README.md`). A program linked with the current library gets valid pointers for `glGenBuffers` and `glGenBuffersARB` [Live]. Test each pointer that you look up.

---

## For Programmers from Other Systems

- **From Linux:** GLUT programs compile nearly unchanged. There is no GLX. `glXGetProcAddress()` becomes `mglGetProcAddress()`.
- **From AmigaOS 3.x:** the old static MiniGL with `mglChooseWindowMode()` and `MGLInit()` has been replaced by shared libraries. Remove the old headers from the SDK first; the README asks for that expressly.
- **From modern OpenGL:** think of 1998. Matrices are a stack in the API, and lighting is a state. Code for core profile 3.x cannot be brought to MiniGL in a sensible way.

---

## References

- MiniGL 2.24 developer package: `README`, demos, `libGL.a`, `libGLU.a`, `libglut.a`
- SDK 54.25: `mgl/gl.h`, `mgl/minigl.h`, `mgl/config.h`, `mgl/context.h`, `interfaces/minigl.h`, `interfaces/glut.h`
- x5000-emu, `docs/qemu-patches.md` §3.130, §3.146
- [OpenGL 1.1 reference pages, Khronos registry](https://registry.khronos.org/OpenGL/) [Web]
- [Warp3D, Wikipedia](https://en.wikipedia.org/wiki/Warp3D): origin of MiniGL in game ports [Web]

## See Also

- [Warp3D](warp3d.md): the layer below, its lock and its driver bugs
- [3D Graphics Overview](3d_overview.md): cards, bridges and alternatives
- [OpenGL ES 2](opengl_es2.md): the way to shaders
