[← Home](../README.md) · [3D Graphics](README.md)

# MiniGL

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; minigl.library and mglut.library 2.21 to 2.24; cards with a Warp3D driver

The name understates it. MiniGL has the matrix stacks, lighting, fog, display lists, evaluators, NURBS surfaces, selection mode and four texture units. Most OpenGL games and demos that run on AmigaOS 4 with Voodoo or older Radeon cards were ported with it.

What it lacks is everything that needs a programmable chip, and a way to draw without a card: **MiniGL has no software renderer**. It translates OpenGL calls into [Warp3D](warp3d.md) calls, and where there is no Warp3D driver, there is no MiniGL.[^intro]

It consists of two shared libraries. **minigl.library** has OpenGL and the utility functions of GLU, **mglut.library** has GLUT, which opens the window and runs the event loop.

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

**The current context is an interface pointer.** A context is a `struct GLContextIFace`, and its address is held in one global variable of your program, `mini_CurrentContext`. Each `gl*` function is a small inline function that calls a method through this pointer:

```c sdk=mgl/minigl.h
#define CC mini_CurrentContext
MGLAPI void glBegin(GLenum mode)
	CC->GLBegin(mode);
```

There is no check for NULL. Calling a GL function before a context exists reads through a null pointer and crashes.

**All vertex work happens on the CPU.** Warp3D draws triangles in screen coordinates. MiniGL multiplies matrices, computes lighting, clips against the view volume and up to six user planes, divides by w, and passes the result on. The cost of a scene is therefore CPU time. With AltiVec, vertex transformation and matrix multiplication use the vector unit; the environment variable `MiniGl/UseVectorUnit` set to `0` or `off` disables that. The X5000 gains nothing from it, because its CPU cores (e5500) have no AltiVec unit.

**Specific variants are mapped to one general one.** `glVertex3f()`, `glVertex2i()` and the others all call `GLVertex4f` with floats; every color function ends in `GLColor4f`. The interface stays small, but `double` precision is lost at the first step.

How the work is divided shows in a profile of GLQuake on an emulated R200: 42 percent of the instructions were spent in the game and MiniGL together, 37.5 percent in the W3D_R200 driver, 6 percent in Warp3D.library. A `glBegin(GL_POLYGON)` with four vertices becomes one Warp3D draw call each time.[^profile]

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

Both libraries are part of AmigaOS: 2.5 on the FE discs for the Sam460 and the Classic, 2.21 (30.11.2015) on the X5000 disc, 2.24 in FE Update 2. From 2.24 on, a program can read the version with `glGetString(GL_VENDOR)`; for older ones read `lib_Version` and `lib_Revision`.[^versions]

---

## Which Functions Are Missing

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

## A Program With GLUT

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

The tags `MGLCC_...` in `mgl/gl.h` select size, screen mode, number of buffers, close gadget, stencil buffer and more. `CreateContext()` with tags is the replacement for the many `mglChoose...()` functions of version 1.x, which some old sources still call. Their prototypes, and that of `MGLInit()`, are still in `mgl/gl.h`, but `libGL.a` of version 2.24 does not define them, so such a program compiles and then fails to link.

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
7. **SDL programs** can use MiniGL through an SDL build with OpenGL support; the details depend on that build and are not covered here.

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

## When to Use MiniGL

| Situation | Choice |
|---|---|
| Port of an OpenGL 1.x program, R200 or older card | **MiniGL** |
| The same port on Southern Islands or Polaris | GL4ES or Mesa; or MiniGL over NovaBridge, see [3D overview](3d_overview.md#bridges-and-newer-paths) |
| Program needs GLSL (OpenGL Shading Language) | [ogles2](opengl_es2.md) or Mesa |
| New program for old cards | MiniGL; [Warp3D](warp3d.md) only if its overhead hurts |

---

## Pitfalls

### 1. GL Calls Before the Context

```c fragment
/* crashes: mini_CurrentContext is still NULL */
glutInit(&argc, argv);
glEnable(GL_DEPTH_TEST);
glutCreateWindow("demo");
```

**Why it fails**: the inline function dereferences the pointer at once. On systems where the GL library checks for a current context, the same mistake goes unnoticed.

**Right**: move all GL calls behind `glutCreateWindow()`.

### 2. A Copy of `mini_CurrentContext` in a Second Module

The pointer is a global variable in the static `libGL.a`. It follows that a plug-in or a shared object that is linked with its own copy of `libGL.a` has its own pointer, which is NULL. Pass the context to the module and call `mglMakeCurrent()` there.

### 3. Two Tasks, One Pointer

For the same reason there is one current context for the program, not one for each task. A comment in the context structure states that a context is assumed to be used by one drawing thread only.

### 4. Trusting the Compiled Vertex Arrays

`glLockArraysEXT()` is offered, but the configuration header calls the implementation "buggy and incomplete". Version 2.23 fixed some of it. If a port shows broken geometry, switch the extension off first.[^config]

### 5. Assuming Hardware Vertex Buffers

`GL_ARB_vertex_buffer_object` in the extension string makes engines choose their buffer path. In MiniGL the buffers are in system memory and exist for source compatibility only. An engine that tunes itself for real buffers may do more work than with plain arrays.

The string also does not prove that an **old binary** can get the functions. `mglGetProcAddress()` comes from the static `libGL.a`, so its table is as old as the program. The game Enelin7, built for MiniGL 2.0, sees the extension of the installed 2.24, gets 0 for `glGenBuffers` and jumps to it. A program linked with the current library gets valid pointers for `glGenBuffers` and `glGenBuffersARB`. Test each pointer that you look up.[^enelin]

---

## For Programmers From Other Systems

GLUT programs from Linux compile nearly unchanged. There is no GLX; `glXGetProcAddress()` becomes `mglGetProcAddress()`.

On AmigaOS 3.x you used a static MiniGL with `mglChooseWindowMode()` and `MGLInit()`. Shared libraries have replaced it. Remove the old headers from the SDK first; the README asks for that expressly.

If you learned modern OpenGL, think of 1998. Matrices are a stack in the API, and lighting is a state. Code for core profile 3.x cannot be brought to MiniGL in a sensible way.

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
[^window]: Run on the same system; it ended without an error message. The missing functions were looked for in the symbol table of `libGL.a` 2.24.
[^lock]: Modes and the preferred one from `mgl/config.h` and the headers; remarks from the README.
[^config]: `mgl/config.h`; the remark on threads in the section before is in `mgl/context.h`. The separate pointer of a second module is our conclusion from its definition in `libGL.a`.
[^enelin]: README under 2.21 for the buffers. The game: x5000-emu, `testdata/evidence/w3d-games/README.md`. The valid pointers were obtained on the emulated X5000.
