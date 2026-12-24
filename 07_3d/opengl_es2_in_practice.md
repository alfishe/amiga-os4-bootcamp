[← Home](../README.md) · [3D Graphics](README.md)

# OpenGL ES 2 in Practice — Build Line, Frame Loop, Textures, Limits, Full Screen

<!-- type: guide -->

> **Applies to**: AmigaOS 4.1 FE; ogles2.library 2.x and 3.x from Enhancer Software; cross-compiler image `walkero/amigagccondocker:os4-gcc11`. The examples compile and link; they were not run, because no machine with a card that Warp3D Nova supports was available

## Overview

This guide takes a program for `ogles2.library` from the compiler line to a window that animates, reacts to its gadgets and shows a texture. [OpenGL ES 2](opengl_es2.md) explains the library itself: what it is, how a context is created, and what it adds to Warp3D Nova. Read that article first; this one answers the questions that come up on the first day of a port.

A triangle that turns 200 times and ends is not a game. A game needs a loop that never blocks, a window that can be resized and closed, a texture whose colors are not swapped, and a build line that a makefile can hold. **None of this is hard, but every piece has one detail that is special on AmigaOS 4**: the `gl` names are macros, the byte order is the other one, the window belongs to Intuition, and the limits of the card are not written down anywhere.

The guide is ordered like the work: build, versions, the complete loop, then textures, limits, shaders, full screen and threads. Where the base has no answer, the section says so and shows the query that gives it on the user's machine.

---

## Basic Use

```sh
# in the image; SDK stands for /opt/ppc-amigaos/ppc-amigaos/SDK
ppc-amigaos-gcc -O2 -Wall -I$SDK/local/clib4/include -I$SDK/local/clib4/include/ogles2 \
    gles_loop.c -o gles_loop -lauto
```

The line builds the [complete example](#complete-example-a-textured-quad-in-a-frame-loop) for newlib, the default C runtime. The two `-I` options are needed because the image keeps the headers of ogles2.library in the directory of ported libraries for clib4; that directory holds no C runtime, and a newlib program can use it. `-lauto` opens intuition.library and graphics.library. It does **not** open ogles2.library: the example does that itself.[^build]

---

## Building: Headers, Libraries, C Runtime

The developer files exist in two places, and they differ:[^files]

| | Enhancer Software, drawer `SDK/OpenGLES2` (seen in release 1.4) | Cross-compiler image |
|---|---|---|
| `proto/`, `interfaces/`, `inline4/ogles2.h`, `ogles2/ogles2_defs.h` | `local/common/include`, so in the default search path | `local/clib4/include` |
| `GLES2/gl2.h`, `GLES3/` | `local/common/include/GLES2`, in the default path | `local/clib4/include/ogles2/GLES2`, needs `-I` |
| Link library `libogles2.a` | `local/newlib/lib`, for newlib | `local/clib4/lib/ogles2`, for clib4; also `libGLESv2.a` |
| Examples | `boingtest`, `stenciltest` | none |

SDK 54.25 from Hyperion contains neither. The interface of the image is that of version 3.3.

| Program | Line in the image | Checked |
|---|---|---|
| calls `IOGLES2->...`, opens the library itself, newlib | as in [Basic Use](#basic-use) | links |
| the same with clib4 | `ppc-amigaos-gcc -mcrt=clib4 -I$SDK/local/clib4/include/ogles2 x.c -o x -lauto` | links |
| plain `gl` calls, library opened by the link library, clib4 | `ppc-amigaos-gcc -mcrt=clib4 -I$SDK/local/clib4/include/ogles2 x.c -o x -L$SDK/local/clib4/lib/ogles2 -logles2` | links |
| the same with newlib | the same without `-mcrt=clib4` | **fails**: `libogles2.a` of the image needs a function of clib4 (`__assertion_failure`) |

### How Plain `gl` Calls Resolve

Ported code is full of bare calls such as `glClear(GL_COLOR_BUFFER_BIT)`. There are two mechanisms behind that name, and which one you get depends on the header.

**Macros.** `inline4/ogles2.h` defines every function as a macro: `glClear(mask)` becomes `IOGLES2->glClear(mask)`. `proto/ogles2.h` includes that header only if `__USE_INLINE__` is defined. The adapted `GLES2/gl2platform.h` includes it **always**, so a source file that includes `<GLES2/gl2.h>` gets the macros without asking. The consequence is the same in both cases: the code compiles unchanged, and at link time it needs one global variable, `struct OGLES2IFace *IOGLES2`, which somebody must define and fill.

**Stub functions.** `libogles2.a` contains a real function for every name (172 of them in the image) that calls through `IOGLES2`, plus the variables `OGLES2Base` and `IOGLES2` and constructors that open the library before `main()` runs. Link it and you need not open anything. A program that takes the address of a `gl` function, for a table of pointers, needs these stubs or `aglGetProcAddress()`, because a macro with arguments has no address.

So the answer for a port is: include `<GLES2/gl2.h>` as on any system, add the include path, and either link `-logles2` or define and open `IOGLES2` yourself as the examples of this base do. The second way works with every C runtime. The macros do not tie the code to clib4; only the link library of the image does.[^plain]

---

## Which Version to Require

`OpenLibrary()` succeeds on every machine that has the file, whatever the card; the test for the hardware is the creation of the context. The version number matters for two other reasons.

**Functions.** The interface grew at its end with almost every release. A program compiled with the headers of 3.3 that calls a function missing in the installed library jumps beyond the end of the interface. The context functions that end in 2 and `aglGetProcAddress()` exist from 2.0, `glGetProgramBinaryOES()` from 2.9. Open the library with the lowest version that has every function you call; 2 is enough for everything in this guide.[^slots]

**The pair with Nova.** The author of the library states that newer versions of Nova exposed errors in older versions of ogles2, among them wrong output of `glDrawElements()` with 8-bit and 16-bit indices, and corrected them up to 3.2. [Enhancer Software](../16_updates/enhancer_software.md#ogles2library) therefore advises 3.2 or newer together with Nova 54.x. A program cannot repair the user's installation, but it can say what is wrong:

```c
/* ogles2_pair.c: warn about an ogles2.library that is too old for the
   installed Warp3D Nova.  Returns FALSE if the pair is known to be bad. */
#include <exec/exec.h>
#include <proto/exec.h>
#include <stdio.h>

BOOL ogles2_pair_ok(const struct Library *ogles2)
{
    struct Library *nova = IExec->OpenLibrary("Warp3DNova.library", 1);
    BOOL ok = TRUE;

    if (nova == NULL)
        return FALSE;                   /* no Nova: no context either */
    /* Nova 54.x with ogles2 before 3.2: wrong output is documented */
    if (nova->lib_Version >= 54 &&
        (ogles2->lib_Version < 3 ||
         (ogles2->lib_Version == 3 && ogles2->lib_Revision < 2))) {
        printf("ogles2.library %u.%u is too old for Warp3D Nova %u.%u: "
               "install both from the same release of Enhancer Software\n",
               ogles2->lib_Version, ogles2->lib_Revision,
               nova->lib_Version, nova->lib_Revision);
        ok = FALSE;
    }
    IExec->CloseLibrary(nova);
    return ok;
}
```

The version numbers of Nova jump from 1.x to 54.x and overlap in time; [Limits and Versions](warp3d_nova.md#limits-and-versions) explains how to compare them. Which package the user needs for which card is in [Enhancer Software](../16_updates/enhancer_software.md).

---

## Complete Example: a Textured Quad in a Frame Loop

The program opens a window that can be resized and closed, prints the limits of the card, uploads a texture and turns a quad until the user closes the window or presses Esc.

```c
/* gles_loop.c: a textured quad in a window, until the close gadget or Esc. */
#include <exec/exec.h>
#include <intuition/intuition.h>
#include <libraries/keymap.h>
#include <proto/exec.h>
#include <proto/graphics.h>
#include <proto/intuition.h>
#include <proto/ogles2.h>
#include <stdio.h>

#define TEX 64

struct Library *OGLES2Base;
struct OGLES2IFace *IOGLES2;

static const char vs[] =
    "#version 100\n"
    "attribute vec2 pos;\n"
    "attribute vec2 uv;\n"
    "uniform float angle;\n"
    "varying vec2 v_uv;\n"
    "void main() {\n"
    "  float c = cos(angle), s = sin(angle);\n"
    "  v_uv = uv;\n"
    "  gl_Position = vec4(c * pos.x - s * pos.y, s * pos.x + c * pos.y, 0.0, 1.0);\n"
    "}\n";
static const char fs[] =
    "#version 100\n"
    "precision mediump float;\n"
    "uniform sampler2D tex;\n"
    "varying vec2 v_uv;\n"
    "void main() { gl_FragColor = texture2D(tex, v_uv); }\n";

/* x, y, u, v for a triangle strip */
static const GLfloat quad[] = {
    -0.7f, -0.7f, 0.0f, 1.0f,    0.7f, -0.7f, 1.0f, 1.0f,
    -0.7f,  0.7f, 0.0f, 0.0f,    0.7f,  0.7f, 1.0f, 0.0f
};

static uint32 image[TEX * TEX];         /* ARGB, as AmigaOS pictures are */

static void print_limits(void)
{
    GLint v = 0, range[2] = { 0, 0 }, prec = 0;

    IOGLES2->glGetIntegerv(GL_MAX_TEXTURE_SIZE, &v);
    printf("max texture size      %d\n", (int)v);
    IOGLES2->glGetIntegerv(GL_MAX_CUBE_MAP_TEXTURE_SIZE, &v);
    printf("max cube map size     %d\n", (int)v);
    IOGLES2->glGetIntegerv(GL_MAX_RENDERBUFFER_SIZE, &v);
    printf("max renderbuffer size %d\n", (int)v);
    IOGLES2->glGetIntegerv(GL_MAX_TEXTURE_IMAGE_UNITS, &v);
    printf("fragment texture units %d\n", (int)v);
    IOGLES2->glGetIntegerv(GL_MAX_VERTEX_TEXTURE_IMAGE_UNITS, &v);
    printf("vertex texture units  %d\n", (int)v);
    IOGLES2->glGetIntegerv(GL_MAX_VERTEX_ATTRIBS, &v);
    printf("vertex attributes     %d\n", (int)v);
    IOGLES2->glGetIntegerv(GL_NUM_COMPRESSED_TEXTURE_FORMATS, &v);
    printf("compressed formats    %d\n", (int)v);
    IOGLES2->glGetShaderPrecisionFormat(GL_FRAGMENT_SHADER, GL_HIGH_FLOAT,
                                        range, &prec);
    printf("fragment highp        %s\n", prec != 0 ? "yes" : "no");
}

static GLuint compile(GLenum type, const char *src)
{
    GLuint sh = IOGLES2->glCreateShader(type);
    GLint ok = 0;

    IOGLES2->glShaderSource(sh, 1, &src, NULL);
    IOGLES2->glCompileShader(sh);
    IOGLES2->glGetShaderiv(sh, GL_COMPILE_STATUS, &ok);
    if (!ok) {
        char log[512] = "";

        IOGLES2->glGetShaderInfoLog(sh, sizeof(log), NULL, log);
        printf("shader: %s\n", log);
        IOGLES2->glDeleteShader(sh);
        return 0;
    }
    return sh;
}

/* Returns the location of the uniform "angle", or -1. */
static GLint setup(void)
{
    GLuint v = compile(GL_VERTEX_SHADER, vs);
    GLuint f = compile(GL_FRAGMENT_SHADER, fs);
    GLuint prog, vbo, tex;
    GLint ok = 0;
    int x, y;

    if (v == 0 || f == 0)
        return -1;                      /* aglDestroyContext frees the rest */
    prog = IOGLES2->glCreateProgram();
    IOGLES2->glAttachShader(prog, v);
    IOGLES2->glAttachShader(prog, f);
    IOGLES2->glBindAttribLocation(prog, 0, "pos");
    IOGLES2->glBindAttribLocation(prog, 1, "uv");
    IOGLES2->glLinkProgram(prog);
    IOGLES2->glGetProgramiv(prog, GL_LINK_STATUS, &ok);
    if (!ok)
        return -1;
    IOGLES2->glUseProgram(prog);

    IOGLES2->glGenBuffers(1, &vbo);
    IOGLES2->glBindBuffer(GL_ARRAY_BUFFER, vbo);
    IOGLES2->glBufferData(GL_ARRAY_BUFFER, sizeof(quad), quad, GL_STATIC_DRAW);
    IOGLES2->glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE,
                                   4 * sizeof(GLfloat), (const void *)0);
    IOGLES2->glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE,
                                   4 * sizeof(GLfloat),
                                   (const void *)(2 * sizeof(GLfloat)));
    IOGLES2->glEnableVertexAttribArray(0);
    IOGLES2->glEnableVertexAttribArray(1);

    /* A checkerboard as 0xAARRGGBB words, then each word rotated to
       0xRRGGBBAA: on a big-endian CPU these are the bytes R, G, B, A. */
    for (y = 0; y < TEX; y++)
        for (x = 0; x < TEX; x++) {
            uint32 argb = ((x ^ y) & 8) ? 0xFFFFA020 : 0xFF203060;

            image[y * TEX + x] = (argb << 8) | (argb >> 24);
        }
    IOGLES2->glGenTextures(1, &tex);
    IOGLES2->glBindTexture(GL_TEXTURE_2D, tex);
    IOGLES2->glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
    IOGLES2->glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
    IOGLES2->glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
    IOGLES2->glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
    IOGLES2->glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, TEX, TEX, 0,
                          GL_RGBA, GL_UNSIGNED_BYTE, image);
    IOGLES2->glUniform1i(IOGLES2->glGetUniformLocation(prog, "tex"), 0);
    if (IOGLES2->glGetError() != GL_NO_ERROR)
        return -1;
    return IOGLES2->glGetUniformLocation(prog, "angle");
}

static void frame_loop(struct Window *win, GLint angle)
{
    BOOL running = TRUE, resized = TRUE;
    uint32 frame = 0;

    IOGLES2->glClearColor(0.1f, 0.1f, 0.2f, 1.0f);
    while (running) {
        struct IntuiMessage *msg;

        /* Take everything that has arrived, but do not wait for more. */
        while ((msg = (struct IntuiMessage *)IExec->GetMsg(win->UserPort))) {
            uint32 cl = msg->Class;
            uint16 code = msg->Code;

            IExec->ReplyMsg((struct Message *)msg);
            if (cl == IDCMP_CLOSEWINDOW)
                running = FALSE;
            else if (cl == IDCMP_RAWKEY && code == RAWKEY_ESC)
                running = FALSE;
            else if (cl == IDCMP_NEWSIZE)
                resized = TRUE;
        }
        if (resized) {
            IOGLES2->glViewport(0, 0,
                win->Width - win->BorderLeft - win->BorderRight,
                win->Height - win->BorderTop - win->BorderBottom);
            resized = FALSE;
        }
        IOGLES2->glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
        IOGLES2->glUniform1f(angle, frame++ * 0.02f);
        IOGLES2->glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
        IOGLES2->aglSwapBuffers();
        IGraphics->WaitTOF();           /* pace the loop, leave time to others */
    }
}

int main(void)
{
    struct Window *win = NULL;
    void *ctx = NULL;
    ULONG err = 0;
    GLint angle;
    int rc = 20;

    OGLES2Base = IExec->OpenLibrary("ogles2.library", 2);
    if (OGLES2Base != NULL)
        IOGLES2 = (struct OGLES2IFace *)
            IExec->GetInterface(OGLES2Base, "main", 1, NULL);
    if (IOGLES2 == NULL) {
        printf("ogles2.library 2 or later is needed\n");
        goto out;
    }
    win = IIntuition->OpenWindowTags(NULL,
              WA_Title, "OpenGL ES 2",
              WA_InnerWidth, 640, WA_InnerHeight, 480,
              WA_MinWidth, 160, WA_MinHeight, 120,
              WA_MaxWidth, ~0, WA_MaxHeight, ~0,
              WA_DragBar, TRUE, WA_DepthGadget, TRUE,
              WA_CloseGadget, TRUE, WA_SizeGadget, TRUE,
              WA_Activate, TRUE, WA_RMBTrap, TRUE,
              WA_IDCMP, IDCMP_CLOSEWINDOW | IDCMP_NEWSIZE | IDCMP_RAWKEY,
              TAG_DONE);
    if (win == NULL)
        goto out;

    ctx = IOGLES2->aglCreateContextTags2(&err,
              OGLES2_CCT_WINDOW, win,
              OGLES2_CCT_DEPTH, 16,
              OGLES2_CCT_VSYNC, 0,
              TAG_DONE);
    if (ctx == NULL) {
        printf("no OpenGL ES 2 context (error %lu): no card that Warp3D Nova supports?\n",
               (unsigned long)err);
        goto out;
    }
    IOGLES2->aglMakeCurrent(ctx);
    printf("%s, library %u.%u\n",
           (const char *)IOGLES2->glGetString(GL_VERSION),
           OGLES2Base->lib_Version, OGLES2Base->lib_Revision);
    print_limits();
    angle = setup();
    if (angle >= 0) {
        frame_loop(win, angle);
        rc = 0;
    } else
        printf("setup failed, glGetError 0x%x\n", IOGLES2->glGetError());

out:
    if (ctx != NULL)
        IOGLES2->aglDestroyContext(ctx);
    if (win != NULL)
        IIntuition->CloseWindow(win);
    if (IOGLES2 != NULL)
        IExec->DropInterface((struct Interface *)IOGLES2);
    if (OGLES2Base != NULL)
        IExec->CloseLibrary(OGLES2Base);
    return rc;
}
```

> [!NOTE]
> Compiles without warnings and links for newlib and clib4; not run. On a machine without a card that Nova supports it prints the message about the missing context and ends.

The parts that differ from the [turning triangle](opengl_es2.md#complete-example-a-turning-triangle):

### The Loop Never Waits for a Message

A program with gadgets sleeps in `Wait()` until a message arrives. A game cannot: it must draw the next frame. So the loop takes every message that is there with `GetMsg()`, which returns NULL at once when the port is empty, and then draws. Copy what you need from a message and reply to it before you act; Intuition waits for the reply.

The window asks for three IDCMP classes: the close gadget, a new size, and raw keys. `RAWKEY_ESC` comes from `libraries/keymap.h`. Key codes for a game, key releases, the mouse, and what to do when the window loses the focus are the subject of [Input for Games](../08_gui/game_input.md).

### A New Size

After `IDCMP_NEWSIZE` the program sets the viewport to the inner size of the window, which is the size without the borders. It could leave that to the library with `OGLES2_CCT_RESIZE_VIEWPORT`; doing it by hand is the place where a game also recomputes its projection. The buffers behind the context are the library's business: its change log speaks only of the viewport as something that a program must adjust.[^resize]

### Pacing: What a Swap in a Window Does

`aglSwapBuffers()` submits the frame to Nova and copies the finished picture into the window. It does not wait for the monitor in a window. The tag `OGLES2_CCT_VSYNC` is for screens; the change log calls its message ports senseless in window mode and corrected a version that created them there.

A window on the Workbench screen is then shown by the compositor of Intuition, at the compositor's own rate and without tearing inside one picture: [From Window to Screen](../06_graphics/window_to_screen.md) measured 30 updates per second on a 60 Hz mode. A loop that swaps as fast as it can only produces pictures that nobody sees, and takes the processor from everything else.

So pace the loop yourself. The example calls `WaitTOF()` of graphics.library once per frame, which waits for the next vertical blank of the display and is what the SDL port does as well when vertical sync is requested. The wait has no time limit, and it is not established that every driver delivers a vertical blank; a program for users should offer a timer instead. [Full Screen and Frame Loop](../06_graphics/fullscreen_and_frame_loop.md) says what this call waits for on a graphics card, when it is not a reliable clock, and how a timer replaces it. For animation that must not depend on the frame rate, measure the time with `ReadEClock()` as in [Timer Device](../09_devices/timer_device.md) and move by the time that has passed, not by the frame counter that the example uses.[^swap]

---

## Textures: Byte Order and Formats

OpenGL ES defines `GL_RGBA` with `GL_UNSIGNED_BYTE` by **bytes in memory**: R, G, B, A, on every machine. AmigaOS pictures are usually 32-bit words in the order ARGB, and on this big-endian CPU the bytes in memory are then A, R, G, B. No format of OpenGL ES 2 describes that order, so one pass over the data is needed. The example rotates each word by 8 bits, which turns `0xAARRGGBB` into `0xRRGGBBAA`.

| Data you have, as bytes in memory | Upload as | Since | Conversion in the library |
|---|---|---|---|
| R, G, B, A | `GL_RGBA`, `GL_UNSIGNED_BYTE` | every version | none |
| B, G, R, A (a little-endian ARGB word, as x86 code and many files have it) | `GL_BGRA_EXT`, `GL_UNSIGNED_BYTE`; needs `GL_EXT_texture_format_BGRA8888` | 1.21 | none, according to the change log |
| A, R, G, B (an AmigaOS ARGB word) | rotate to RGBA first | | yours |
| R, G, B | `GL_RGB`, `GL_UNSIGNED_BYTE` | every version | expanded to RGBA by the CPU on Southern Islands |
| 16-bit packed (`GL_UNSIGNED_SHORT_5_6_5` and relatives) | as in the standard: one 16-bit word in the order of the CPU | every version | not documented |

Version 3.1 added `GL_UNSIGNED_INT_8_8_8_8` and `GL_UNSIGNED_INT_8_8_8_8_REV` as types. Its change log explains them: on this machine the first equals `GL_UNSIGNED_BYTE`, and the second is `GL_UNSIGNED_BYTE` with the bytes in little-endian order. Look for the strings `GL_AOS4_texture_format_RGBA8888` and `GL_AOS4_texture_format_RGBA8888REV` before you use them.

Texture files from an x86 system need care twice: the pixel words may be little-endian, and so are the numbers in the file header. A decoder that delivers bytes in the order R, G, B, A, as most PNG and JPEG libraries do, needs nothing.

Pictures that AmigaOS loads for you arrive as ARGB; [DataTypes](../11_libraries/datatypes.md) shows how to read them. Float textures, depth textures and anisotropic filtering are extensions, listed in [Extensions](opengl_es2.md#extensions).[^texture]

---

## Limits: Ask at Run Time

Neither `OpenGLES2.doc` nor the Nova documentation gives a table of limits by card, and no card was available here. The limits are properties of the driver; ogles2.library passes most of them on from Nova. The example prints the important ones at start. **A program must ask, and must not carry a number from another system.**

| Question | Query | Known |
|---|---|---|
| Largest 2D texture | `glGetIntegerv(GL_MAX_TEXTURE_SIZE)` | value not documented |
| Largest cube map | `GL_MAX_CUBE_MAP_TEXTURE_SIZE` | cube maps exist; a real value since Nova 1.23, before that the 2D limit was returned |
| Largest renderbuffer | `GL_MAX_RENDERBUFFER_SIZE` | not documented |
| Texture units in the fragment shader | `GL_MAX_TEXTURE_IMAGE_UNITS` | not documented |
| Textures in the vertex shader | `GL_MAX_VERTEX_TEXTURE_IMAGE_UNITS`; 0 means none | not documented; Nova has the query `W3DN_Q_VERTEX_TEXTUREFETCH` |
| Vertex attributes | `GL_MAX_VERTEX_ATTRIBS` | Nova demands at least 8 of a driver |
| Varying vectors | `GL_MAX_VARYING_VECTORS` | at least 8; a real value since Nova 1.20, before that 32 was returned |
| Compressed textures | `GL_NUM_COMPRESSED_TEXTURE_FORMATS`, then `GL_COMPRESSED_TEXTURE_FORMATS` | the extension strings of 2.11 and 3.3 name no compressed format (no S3TC, no ETC); expect 0 |
| `highp` in the fragment shader | `glGetShaderPrecisionFormat(GL_FRAGMENT_SHADER, GL_HIGH_FLOAT, ...)`; precision 0 means unsupported | the call returns useful values since 2016; the result was not read here |
| Anisotropy | `GL_MAX_TEXTURE_MAX_ANISOTROPY_EXT`, with the extension | not documented |
| Textures that are no power of two | string `GL_OES_texture_npot` | announced from 3.0 |
| Depth and stencil for an FBO | string `GL_OES_packed_depth_stencil`: `GL_DEPTH24_STENCIL8` | from 2.0; depth textures "not tested yet" in the change log |
| Multisampling (anti-aliasing) | `GL_SAMPLES` | no context tag asks for it; not documented |
| Free video memory | no query in OpenGL ES 2 | `GL_OUT_OF_MEMORY` from `glGetError()` after an upload is the standard's report; how the library behaves when Nova returns `W3DNEC_NOVRAM` is not documented |

The queries that Nova itself offers, by GPU and before a context exists, are listed in [Warp3D Nova](warp3d_nova.md#capability-queries).[^limits]

---

## Shaders: Versions, the Patch, Precision

The library compiles GLSL with the Khronos reference compiler, which is built in. What the documentation says about accepted source is little:[^glsl]

- Source **with `#version 100`**, the dialect of OpenGL ES 2, is what the standard defines, and what both examples of this base use.
- Source **without a `#version` line** goes through the compatibility patch first (tag `OGLES2_CCT_SHADER_COMPAT_PATCH`, on by default). The change log names what the patch handles: `texture2D`, `textureCube`, `texture2DProj`, `texture2DLod`, `texture2DProjLod` and `textureCubeLod`, which the compiler would otherwise reject, and `sampler2DRect` for rectangle textures. Since 2.3, if the patched source does not compile, the library tries the unpatched source.
- Which other `#version` values are accepted (`300 es`, `310 es`, desktop `120`) is **not documented; not tested here**. `glGetString(GL_SHADING_LANGUAGE_VERSION)` returns "OpenGL ES GLSL ES 1.0" in 3.2 and "OpenGL ES GLSL ES 1.4" in 3.3, which settles nothing. Functions of OpenGL ES 3 are not in the library in any case.
- The patch does not add a `precision` statement. A desktop fragment shader without one fails, see [Pitfalls](opengl_es2.md#pitfalls).
- Whether `highp` works in a fragment shader is a property of the driver that the standard lets you query, see the table above. Declare `mediump` by default and use `highp` where the query allows it.

For desktop GLSL beyond these repairs, GL4ES converts shaders before it passes them on: [SDL, GL4ES and Mesa](sdl_gl4es_mesa.md#gl4es).

---

## Full Screen

There are two ways, and the second is the one to take.

**`OGLES2_CCT_MODEID`: the library opens the screen.** The tag takes a display ID, which you find as described in [Displays and Modes](../06_graphics/displays_and_modes.md#choosing-a-mode); the example of the Enhancer SDK passes 0. `OGLES2_CCT_GET_WIDTH` and `OGLES2_CCT_GET_HEIGHT` take pointers to two `uint32` that receive the size. On such a screen `OGLES2_CCT_VSYNC` has its meaning: the swap waits for the vertical blank. What the documentation does not say is how the program reaches the screen or a window on it, and without a window there is no IDCMP port for keys and mouse. No function of the interface returns either.[^fullscreen]

**Your own screen and window, then `OGLES2_CCT_WINDOW`.** Open a screen, open a borderless backdrop window that covers it, and create the context for that window exactly as in the example. Input, the pointer and the switch back to a window on Workbench are then ordinary Intuition matters, described with a complete program in [Full Screen and Frame Loop](../06_graphics/fullscreen_and_frame_loop.md). The SDL port does it this way and never uses `OGLES2_CCT_MODEID`.

To change between a window and full screen while the program runs, pass the new target to `aglSetParamsTags2()` as in [Changing Parameters Later](opengl_es2.md#changing-parameters-later). Textures and shaders survive if both targets are on the same card.

---

## Threads: One Task Calls GL

A port often loads textures or compiles shaders on a second thread. The direct answer: **do not call `gl` functions from a second task.** The current context is stored for the interface, not for the task ([Making It Current](opengl_es2.md#making-it-current)), so two tasks that share `IOGLES2` share one current context and overwrite each other's choice.

| Wish | Answer |
|---|---|
| Decode files on a worker, upload on the render task | works: the worker touches no GL; pass the finished pixels through a message port |
| Second context with `OGLES2_CCT_SHARE_WITH` (3.3), used by a second task | not documented and not tested here: the tag shares the objects, but the documentation does not say that two tasks may be inside the library at once |
| A second interface from a second `GetInterface()` for the worker | not tested; whether the library keeps a current context for each interface instance is not known |
| GL task different from the task that opened the window | not documented. Keep both in one task: the IDCMP port of the window signals the task that opened it |

If loading must not stall the picture, split the work and not the context: read and decode in the worker, upload a limited amount per frame on the render task. For rendering from several tasks the API below, [Warp3D Nova](warp3d_nova.md#several-tasks), has rules; ogles2.library has none.[^threads]

---

## Best Practices

1. Include `<GLES2/gl2.h>` in ported code and `<proto/ogles2.h>` in your own; never a `GL/gl.h`.
2. Define and open `IOGLES2` yourself unless you link `libogles2.a`.
3. Open the library with the lowest version that has the functions you call, and warn about ogles2 older than 3.2 with Nova 54.x.
4. Empty the message port with `GetMsg()` in every frame, and reply before you act.
5. Set the viewport from the inner size of the window after every `IDCMP_NEWSIZE`.
6. Pace the loop; a swap in a window does not.
7. Convert ARGB words to RGBA bytes once, when loading, not in every frame.
8. Print the limits at start in debug builds, and size textures by `GL_MAX_TEXTURE_SIZE`.
9. For full screen, open your own screen and window and keep `OGLES2_CCT_WINDOW`.
10. Keep every `gl` call in one task.

---

## Pitfalls

### 1. The Address of a Macro

```c fragment
/* WRONG with the macro headers: glClear without arguments is not expanded,
   and no function of that name exists unless libogles2.a is linked */
void (*clear)(GLbitfield) = glClear;

/* RIGHT */
void (*clear)(GLbitfield) = (void (*)(GLbitfield))IOGLES2->aglGetProcAddress("glClear");
```

**Why it fails**: see [How Plain `gl` Calls Resolve](#how-plain-gl-calls-resolve). Before 2.9 `aglGetProcAddress()` returned pointers that expect the interface as first argument; the pointers are usable as plain C functions from 2.9.

### 2. Blue Faces: an ARGB Word Uploaded as RGBA

```c fragment
/* WRONG: pixels[] holds 0xAARRGGBB words; the bytes in memory are A, R, G, B */
IOGLES2->glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0,
                      GL_RGBA, GL_UNSIGNED_BYTE, pixels);

/* RIGHT: rotate each word to 0xRRGGBBAA first */
for (i = 0; i < w * h; i++)
    pixels[i] = (pixels[i] << 8) | (pixels[i] >> 24);
```

**Why it fails**: alpha lands in red, red in green, green in blue. The same code is right by accident on x86 for BGRA data, which is why a port brings it along.

### 3. The Busy Loop in a Window

```c fragment
/* WRONG: nothing waits; the loop takes all CPU time and most frames are never shown */
while (running) { handle_messages(); draw(); IOGLES2->aglSwapBuffers(); }
```

**Why it fails**: see [Pacing](#pacing-what-a-swap-in-a-window-does). Wait once per frame, for the vertical blank or for a timer.

### 4. Acting on a Replied Message

```c fragment
/* WRONG: the message belongs to Intuition again after the reply */
IExec->ReplyMsg((struct Message *)msg);
if (msg->Class == IDCMP_CLOSEWINDOW)
    running = FALSE;
```

**Why it fails**: Intuition reuses or frees the message. Copy `Class`, `Code` and whatever else you need first, as the example does.

---

## References

- Cross-compiler image: `clib4/include/ogles2/ogles2_defs.h`, `GLES2/gl2platform.h`, `inline4/ogles2.h`, `interfaces/ogles2.h`, `clib4/lib/ogles2/libogles2.a`
- Enhancer Software: `OpenGLES2.doc` with the change log up to 3.3; SDK drawer `SDK/OpenGLES2` with the example `boingtest`
- `Warp3DNova.doc/W3DN_Query` for the limits that Nova guarantees
- [OpenGL ES 2.0 specification, Khronos](https://registry.khronos.org/OpenGL/specs/es/2.0/es_full_spec_2.0.pdf): sections 3.6 and 3.7 for pixel formats, 6.1 for the queries
- [SDL for AmigaOS 4, source repository](https://github.com/AmigaPorts/SDL): `src/video/amigaos4/SDL_os4opengles2.c`

## See Also

- [OpenGL ES 2](opengl_es2.md): the library, its context tags and extensions
- [SDL, GL4ES and Mesa](sdl_gl4es_mesa.md): the same library reached through SDL or desktop OpenGL
- [Full Screen and Frame Loop](../06_graphics/fullscreen_and_frame_loop.md): own screen, vertical sync, pointer, timing
- [Input for Games](../08_gui/game_input.md): raw keys, mouse, focus
- [From Window to Screen](../06_graphics/window_to_screen.md): what the compositor does with the finished frame
- [Warp3D Nova](warp3d_nova.md): the layer below, with its own queries

[^build]: The line was run in the image with the example of this article; so were the lines of the table in the next section. The resulting programs were not started.
[^files]: Listing of the image and of the installation files of Enhancer Software 1.4, whose library is ogles2 1.22. The static link library is announced in `OpenGLES2.doc` for 1.17. The clib4 dependency is the linker's message; the symbol tables show it in the two start-up objects of the library.
[^plain]: Read in `GLES2/gl2platform.h`, `proto/ogles2.h` and `inline4/ogles2.h` of the image; stub count and the constructors from the symbol table of `libogles2.a`. A test file with bare `gl` and `agl` calls was compiled and linked in the four ways of the table.
[^slots]: Our conclusion from the order of the methods in `interfaces/ogles2.h` and the dates in the change log of `OpenGLES2.doc`: the functions ending in 2 stand between `glDrawElementsBaseVertexOES` and the buffer mapping functions that the change log announces for 2.0. Not checked against a library file of 2.0.
[^resize]: Change log in `OpenGLES2.doc`, entry of 5.3.2018 (1.19). That the library reallocates its buffers for a resized window is our reading of that entry; not observed.
[^swap]: `OpenGLES2.doc`, entries of 12.2.2018 and 5.3.2018, for the vertical sync setting and its message ports. That a swap in a window returns without waiting is our conclusion from them; not measured. The SDL port: `SDL_os4opengles2.c`.
[^texture]: OpenGL ES 2.0 specification, section 3.6.2, for the meaning of the formats; change log in `OpenGLES2.doc` for BGRA (entry of 29.4.2018), the conversion of RGB, and the types added in 3.1. The row on 16-bit types repeats the standard; the library was not tested.
[^limits]: Change log in `OpenGLES2.doc`, entry of 8.7.2016, for the queries that pass Nova's values on; `Warp3DNova.doc/W3DN_Query` for the minimum of 8; extension strings read in the library files of 2.11 and 3.3; `Warp3DNova/Warp3DNova.h` for `W3DNEC_NOVRAM`.
[^glsl]: Change log in `OpenGLES2.doc`: entries of 8.7.2016, 19.10.2016, 26.10.2016, 6.2.2019, 30.3.2019, 15.4.2022 and 30.4.2022.
[^fullscreen]: Tags from `ogles2/ogles2_defs.h`; their use from `boingtest/test.cpp` of the Enhancer SDK. `interfaces/ogles2.h` has no method that returns a screen or a window.
[^threads]: The storage of the current context is described in [OpenGL ES 2](opengl_es2.md#making-it-current) from the disassembly of 3.3. `OGLES2_CCT_SHARE_WITH`: change log entry of 30.4.2022. The rest states what is not documented.
