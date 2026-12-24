[← Home](../README.md) · [3D Graphics](README.md)

# OpenGL ES 2 — ogles2.library, Contexts, Extensions, Porting

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE, SDK 54.25; ogles2.library 2.11 and 3.3; Radeon cards supported by Warp3D Nova

## Overview

OpenGL ES 2 is a standard 3D API, known from phones and, as WebGL, from web browsers. On AmigaOS 4 the library `ogles2.library` implements it. A program describes its scene with triangles, textures and *shaders*, small programs in the language GLSL (OpenGL ES Shading Language) that run on the graphics card, and calls the standard functions with the prefix `gl`.

For most new 3D programs on modern cards this is the best choice. The API is documented by the Khronos specification, there are many books and examples for it, and the code stays portable. Rendering code written for a phone or for WebGL runs on AmigaOS 4 with small changes: `ogles2.library` implements the full function set of OpenGL ES 2.0, and shader source is compiled at run time.

Only the connection to the operating system is special. Other systems use EGL to create a context and to swap buffers. Here a handful of functions with the prefix **`agl`** does that job, controlled by tags.

The library sits on top of [Warp3D Nova](warp3d_nova.md), so it needs a graphics card that Nova supports, a Radeon of the Southern Islands or Polaris generation. It does **not** work with the R200 and older cards that [MiniGL](minigl.md) uses. It was written by Daniel Müßener for A-EON Technology and is part of the [Enhancer Software](../16_updates/enhancer_software.md), not of AmigaOS.

This article explains what is special on AmigaOS. For the `gl` functions themselves use the specification under [References](#references). The build line, a frame loop with events, textures, limits and full screen are in the companion guide [OpenGL ES 2 in Practice](opengl_es2_in_practice.md); programs that reach the library through SDL or GL4ES are covered in [SDL, GL4ES and Mesa](sdl_gl4es_mesa.md). If you are not sure which API fits, start with the [3D Graphics Overview](3d_overview.md).

---

## Basic Use

```c fragment
/* Excerpt: win is an Intuition window, error checks are left out */
void *ctx = IOGLES2->aglCreateContextTags2(&err, OGLES2_CCT_WINDOW, win, TAG_DONE);
IOGLES2->aglMakeCurrent(ctx);

IOGLES2->glClearColor(0.0f, 0.2f, 0.6f, 1.0f);
IOGLES2->glClear(GL_COLOR_BUFFER_BIT);
/* ... shaders, buffers, glDrawArrays() ... */
IOGLES2->aglSwapBuffers();              /* show the finished frame */

IOGLES2->aglDestroyContext(ctx);        /* frees all GL objects, too */
```

Four `agl` functions form the frame; everything between them is standard OpenGL ES 2. The [complete program](#complete-example-a-turning-triangle) adds the library, the window, the shaders and the checks.

---

## How It Works: From GLSL to the Card

```mermaid
graph TD
    P["Program with gl2.h"] -->|"IOGLES2 methods"| L["ogles2.library"]
    G["GL4ES: OpenGL 1.x/2.x"] --> L
    L --> C["GLSL to SPIR-V compiler, built in"]
    L --> S["GL state, names, error checks"]
    L --> E["Internal VBOs for client arrays"]
    C --> N["Warp3DNova.library"]
    S --> N
    E --> N
    N --> D["W3DN_SI or W3DN_GCN"]
```

The library file is 2.5 MB long, and most of that is the Khronos GLSL compiler. It has been integrated since version 1.15; before, the library started an external tool and passed files through `T:`. The way of a shader is therefore GLSL text, then SPIR-V, then GPU code in the Nova driver. Two compilers run one after the other, so compile shaders while loading, never within a frame.

A shader can enter this chain at two places:

```mermaid
flowchart TD
    SRC["glShaderSource():<br/>GLSL text"] --> PATCH["Patch for old GLSL,<br/>on by default"]
    PATCH --> GC["glCompileShader():<br/>GLSL compiler of ogles2.library"]
    GC --> SPV["SPIR-V"]
    BIN["glShaderBinary():<br/>SPIR-V file"] --> SPV
    PB["Saved program binary,<br/>GL_OES_get_program_binary"] --> SPV
    SPV --> NC["Shader compiler in<br/>W3DN_SI or W3DN_GCN"]
    NC --> GPU["GPU code"]
```

*Binary shaders and saved programs skip the first compiler. Nothing skips the second: GPU code is never stored. [Extensions](#extensions) and [Performance](#performance) describe both shortcuts.*

### What the Wrapper Adds to Nova

Nova is stricter and more primitive than OpenGL ES 2, and the library fills the gap. Several rows of this table are hidden work that you pay for:[^adds]

| OpenGL ES feature | Nova | What the library does |
|---|---|---|
| `glVertexAttribPointer()` with a pointer into RAM | only buffers | copies into internal VBOs; hashes the data and skips the upload if nothing changed |
| `glUniform*()` one by one | a memory block | collects the values and writes them into data buffers |
| GLSL `texture2D()`, no `#version` line | rejected by the compiler | patches the source (tag `OGLES2_CCT_SHADER_COMPAT_PATCH`, on by default); [what the patch covers](opengl_es2_in_practice.md#shaders-versions-the-patch-precision) |
| RGB textures with 3 bytes | not on Southern Islands | converts to RGBA |
| origin bottom left | top left | flips viewport and scissor, also for texture targets |
| binding points for textures | read-only sampler units in the shader | rebinds textures from logical to physical units |

For one draw call the first rows of the table mean this; the order of the three preparations is not documented:

```mermaid
flowchart TD
    DR["glDrawArrays() or glDrawElements()"] --> V{"Vertex data from a<br/>pointer into RAM?"}
    V -- "no: buffer object" --> Q
    V -- yes --> H{"Same hash as at<br/>the last upload?"}
    H -- yes --> Q
    H -- no --> UP["Copy into an internal VBO"]
    UP --> Q
    DR --> U["Write the collected glUniform values<br/>into data buffers"]
    DR --> T["Rebind textures to the<br/>sampler units of the shader"]
    U --> Q["Draw call in the queue of Nova"]
    T --> Q
    Q --> S["aglSwapBuffers(): Submit()"]
```

The change log in `OpenGLES2.doc` is the best documentation of the behavior and worth reading as a whole. The copy in Enhancer Software 2.2 covers all versions up to 3.3; the main corrections of 2.0 to 3.3 are listed in [Enhancer Software](../16_updates/enhancer_software.md#ogles2library).

---

## Creating a Context

```c sdk=ogles2/ogles2_defs.h
	OGLES2_CCT_WINDOW,
	OGLES2_CCT_MODEID,
	OGLES2_CCT_DEPTH,
	OGLES2_CCT_STENCIL,
	OGLES2_CCT_VSYNC,
	OGLES2_CCT_BITMAP,
	OGLES2_CCT_RESIZE_VIEWPORT,
	OGLES2_CCT_SHARE_WITH,
```

The tag that names the target also chooses the GPU. The others are options:[^tags]

| Tag | Meaning |
|---|---|
| `OGLES2_CCT_WINDOW` | render for this Intuition window; the GPU is chosen by the window's screen |
| `OGLES2_CCT_MODEID` | the library opens a full screen in this mode, given as a display ID ([Choosing a Mode](../06_graphics/displays_and_modes.md#choosing-a-mode)). It gives the program no window for input; see [Full Screen](opengl_es2_in_practice.md#full-screen) for the better way |
| `OGLES2_CCT_BITMAP` | render into your own bitmap; you do the display |
| `OGLES2_CCT_CONTEXT_FOR_MODEID` | choose the GPU by a mode ID without opening a screen |
| `OGLES2_CCT_DEPTH`, `OGLES2_CCT_STENCIL` | depth and stencil bits |
| `OGLES2_CCT_VSYNC` | on a screen, the swap waits for the vertical blank. In a window the tag has no effect: the swap copies the picture and returns, and the program must pace itself, see [Pacing](opengl_es2_in_practice.md#pacing-what-a-swap-in-a-window-does) |
| `OGLES2_CCT_RESIZE_VIEWPORT` | adjust the viewport when the window size changes |
| `OGLES2_CCT_SHADER_COMPAT_PATCH` | patch old GLSL source, default TRUE |
| `OGLES2_CCT_DEBUG_SHADER_LOG` (3.0) | return a detailed shader log even after success; default FALSE |
| `OGLES2_CCT_DETECT_UNINITIALIZED_GLSL_VARS` (3.0) | search shaders for uninitialized variables: 1 warns in the log, 2 fails the compilation; default 0 |
| `OGLES2_CCT_SHARE_WITH` (3.3) | an existing context whose Nova context, textures, VBOs, shaders and programs are shared |
| `OGLES2_CCT_SPIRV_OPTIMIZE` | present in the header; not documented |

**Use the functions that end in 2.** `aglCreateContext2()`, `aglCreateContextTags2()`, `aglSetParams2()` and `aglSetParamsTags2()` are current. The header renamed the old ones to `aglCreateContext_AVOID` and so on, so that old source fails to compile rather than misbehave.

### The Error Code Stays 0

`aglCreateContext2(ULONG *errcode, struct TagItem *tags)` suggests a detailed answer. There is none. In version 3.3 the function never writes through its first parameter, and 2.11 behaves the same way; success and failure differ only in the returned pointer. On a machine without a Nova card the call fails, and the code is still 0.[^errcode] So initialize the variable, print it for information, and decide by the pointer.

### Making It Current

A context must be current before any `gl*` call. Without one, the result is undefined in versions before 3.3; since 3.3 every `gl*` call checks for a context first. The first context you create becomes current by itself, but if another one was current, it stays so. Do not rely on either rule, and call `aglMakeCurrent()`.

`aglMakeCurrent(NULL)` does nothing in version 3.3: it returns before touching the current context. Code that uses it to "release" a context for another task, as with EGL, has no effect. The current context belongs to the interface, not to the task; keep all GL calls in one task. What that means for a loader thread is answered in [Threads: One Task Calls GL](opengl_es2_in_practice.md#threads-one-task-calls-gl).[^current]

```mermaid
sequenceDiagram
    participant A as Program
    participant O as ogles2.library
    participant N as Nova
    A->>O: aglCreateContextTags2(&err, WINDOW, win, ...)
    O->>N: W3DN_CreateContext for the window's screen
    A->>O: aglMakeCurrent(ctx)
    loop each frame
        A->>O: glClear, glUniform, glDrawArrays
        O->>N: buffers, state, draw calls
        A->>O: aglSwapBuffers()
        O->>N: Submit
        Note over O: copy to the window or swap the screen
    end
    A->>O: aglDestroyContext(ctx)
```

---

## Complete Example: a Turning Triangle

The program opens a window, turns a triangle for 200 frames and ends.

```c
/* gles_triangle.c: OpenGL ES 2 in a window, 200 frames, then exit. */
#include <exec/exec.h>
#include <intuition/intuition.h>
#include <proto/exec.h>
#include <proto/intuition.h>
#include <proto/ogles2.h>
#include <stdio.h>

struct Library *OGLES2Base;
struct OGLES2IFace *IOGLES2;

static const char vs[] =
    "#version 100\n"
    "attribute vec2 pos;\n"
    "uniform float angle;\n"
    "void main() {\n"
    "  float c = cos(angle), s = sin(angle);\n"
    "  gl_Position = vec4(c * pos.x - s * pos.y, s * pos.x + c * pos.y, 0.0, 1.0);\n"
    "}\n";
static const char fs[] =
    "#version 100\n"
    "precision mediump float;\n"
    "void main() { gl_FragColor = vec4(1.0, 0.6, 0.1, 1.0); }\n";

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

static void render(void)
{
    static const GLfloat tri[] = { 0.0f, 0.8f, -0.7f, -0.6f, 0.7f, -0.6f };
    GLuint v = compile(GL_VERTEX_SHADER, vs);
    GLuint f = compile(GL_FRAGMENT_SHADER, fs);
    GLuint prog, vbo;
    GLint ok = 0, angle;
    int i;

    if (v == 0 || f == 0)
        return;                         /* aglDestroyContext frees the rest */
    prog = IOGLES2->glCreateProgram();
    IOGLES2->glAttachShader(prog, v);
    IOGLES2->glAttachShader(prog, f);
    IOGLES2->glBindAttribLocation(prog, 0, "pos");
    IOGLES2->glLinkProgram(prog);
    IOGLES2->glGetProgramiv(prog, GL_LINK_STATUS, &ok);
    if (!ok)
        return;
    IOGLES2->glUseProgram(prog);
    angle = IOGLES2->glGetUniformLocation(prog, "angle");

    IOGLES2->glGenBuffers(1, &vbo);
    IOGLES2->glBindBuffer(GL_ARRAY_BUFFER, vbo);
    IOGLES2->glBufferData(GL_ARRAY_BUFFER, sizeof(tri), tri, GL_STATIC_DRAW);
    IOGLES2->glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 0, NULL);
    IOGLES2->glEnableVertexAttribArray(0);

    IOGLES2->glClearColor(0.1f, 0.1f, 0.2f, 1.0f);
    for (i = 0; i < 200; i++) {
        IOGLES2->glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
        IOGLES2->glUniform1f(angle, i * 0.03f);
        IOGLES2->glDrawArrays(GL_TRIANGLES, 0, 3);
        IOGLES2->aglSwapBuffers();
    }
    printf("glGetError: 0x%x\n", IOGLES2->glGetError());
}

int main(void)
{
    struct Window *win = NULL;
    void *ctx = NULL;
    ULONG err = 0;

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
              WA_InnerWidth, 400, WA_InnerHeight, 300,
              WA_DragBar, TRUE, WA_DepthGadget, TRUE,
              TAG_DONE);
    if (win == NULL)
        goto out;

    ctx = IOGLES2->aglCreateContextTags2(&err,
              OGLES2_CCT_WINDOW, win,
              OGLES2_CCT_DEPTH, 16,
              OGLES2_CCT_VSYNC, 0,
              OGLES2_CCT_RESIZE_VIEWPORT, TRUE,
              TAG_DONE);
    if (ctx == NULL) {
        printf("no context (code %lu)\n", (unsigned long)err);
        goto out;
    }
    IOGLES2->aglMakeCurrent(ctx);
    printf("%s\n%s\n", (const char *)IOGLES2->glGetString(GL_VERSION),
           (const char *)IOGLES2->glGetString(GL_EXTENSIONS));
    render();

out:
    if (ctx != NULL)
        IOGLES2->aglDestroyContext(ctx);
    if (win != NULL)
        IIntuition->CloseWindow(win);
    if (IOGLES2 != NULL)
        IExec->DropInterface((struct Interface *)IOGLES2);
    if (OGLES2Base != NULL)
        IExec->CloseLibrary(OGLES2Base);
    return 0;
}
```

> [!NOTE]
> The rendering part was not tried, because the emulated machine has no card supported by Nova. There the program opens the window, prints `no context (code 0)` and ends, with ogles2.library 2.11 and 3.3.

On a working system, the first lines show the version string, which in version 3.3 has the form "OpenGL ES 2.0 3.3 on top of Warp3D Nova".[^program]

`OGLES2Base` and `IOGLES2` are defined in the program, since `proto/ogles2.h` declares them `extern`. With `__USE_INLINE__` defined, or with `<GLES2/gl2.h>` included, the calls can be written as plain `glClear()`: the names are then macros that call through `IOGLES2`. The shader source uses `#version 100`, the version of OpenGL ES 2.

The compiler line, the link library `libogles2.a` and the C runtimes are described in [Building](opengl_es2_in_practice.md#building-headers-libraries-c-runtime), and which version to ask for in place of the 2 of this example in [Which Version to Require](opengl_es2_in_practice.md#which-version-to-require). The same guide continues this program to [a loop with events, a resizable window and a texture](opengl_es2_in_practice.md#complete-example-a-textured-quad-in-a-frame-loop).

There is no `glViewport()` call. The specification sets the initial viewport to the window size. After a resize it does not, unless `OGLES2_CCT_RESIZE_VIEWPORT` is set. Nor does the program delete its GL objects, because destroying the context frees them all.

### Porting Code That Uses `<GLES2/gl2.h>`

The cross-compiler image, not SDK 54.25 itself ([Image and Installer](../12_toolchain/sdk_layout.md#image-and-installer)), has the standard headers below the directory `ogles2` of the clib4 includes, with an adapted `gl2platform.h`. With that directory in the include path, foreign code compiles unchanged: the adapted header turns every bare `gl` name into a call through the global `IOGLES2`, which the program defines and opens, or which the link library `libogles2.a` supplies. [How Plain `gl` Calls Resolve](opengl_es2_in_practice.md#how-plain-gl-calls-resolve) has the details and the build lines.

Only context creation and the event loop need work. The first is the handful of `agl` calls above; the second is an ordinary Intuition message loop that must not block, shown in [the frame loop example](opengl_es2_in_practice.md#complete-example-a-textured-quad-in-a-frame-loop). To load functions by name, use `aglGetProcAddress()`.

Do not be misled by the OpenGL ES 3 headers next to them, which are there **for convenience only**. They let source compile that includes them but uses ES 2 functions; the functions of ES 3 do not exist in the library.[^es3]

---

## Changing Parameters Later

`aglSetParamsTags2()` accepts several of the tags after creation:

```c fragment
/* excerpt: IOGLES2 and a current context exist */
IOGLES2->aglSetParamsTags2(OGLES2_CCT_VSYNC, TRUE, TAG_DONE);
IOGLES2->aglSetParamsTags2(OGLES2_CCT_BITMAP, new_bitmap, TAG_DONE);
IOGLES2->aglSetParamsTags2(OGLES2_CCT_WINDOW, win, TAG_DONE);
```

This is how a program switches between window and full screen while textures and shaders survive. The condition is that both are on the **same GPU**. If the user drags the program to a screen on another card, you must create a new context and load everything again.

---

## Extensions

Query `GL_EXTENSIONS` at run time. This is what to expect from the two versions:[^extensions]

| Extension | 2.11 | 3.3 | Use |
|---|---|---|---|
| `GL_OES_element_index_uint` | yes | yes | 32-bit indices |
| `GL_EXT_texture_filter_anisotropic` | yes | yes | sharper slanted surfaces |
| `GL_EXT_texture_format_BGRA8888` | yes | yes | upload B, G, R, A bytes without reordering the channels first |
| `GL_OES_texture_float`, `GL_OES_texture_float_linear` | yes | yes | float textures with filtering |
| `GL_EXT_frag_depth` | yes | yes | write depth in the fragment shader |
| `GL_OES_mapbuffer` | yes | yes | map a buffer into memory |
| `GL_OES_packed_depth_stencil` | yes | yes | combined depth and stencil |
| `GL_OES_get_program_binary` | yes | yes | cache linked programs |
| `GL_OES_draw_elements_base_vertex` | yes | yes | base vertex for indices |
| `GL_OES_texture_npot` | no | yes | full use of sizes that are no power of two |
| `GL_OES_vertex_type_10_10_10_2` | no | yes | packed normals |
| `GL_AOS4_texture_format_RGB332` and relatives | no | yes | AmigaOS-specific packed formats |

Neither string names a compressed texture format, a depth texture or multisampling; ask for the limits of the card at run time as shown in [Limits](opengl_es2_in_practice.md#limits-ask-at-run-time).

Two functions go beyond ES 2: `glPolygonMode()` and `glProvokingVertex()` are in the interface. Only the second one is announced, by the string `GL_ARB_provoking_vertex`.

### Binary Shaders

`glShaderBinary()` accepts SPIR-V with the format `GL_SHADER_BINARY_FORMAT_SPIR_V`. This skips the GLSL stage. The files are the ones described in [Nova Shaders and Resources](nova_shaders_and_resources.md).

---

## Performance

**Use buffer objects.** Drawing from client memory works, but every change of the data is an upload. The author measured a scene of 1,024 balls without buffer objects: 3.3 frames per second before the hashing was added in version 1.11 and 12.5 to 16 after it, on his own unnamed machine. Static data belongs in `GL_STATIC_DRAW` buffers.

**Batch.** The change log names the number of Nova submissions as one of the main costs. `glFinish()` and `glReadPixels()` in the middle of a frame need the finished picture so far. Version 3.2 corrected both for not waiting until the GPU had finished, so from 3.2 each of them costs a submission and a wait; that they also submit in older versions is our conclusion, and the cost was not measured. Do not read pixels back in every frame.

**Avoid formats that are converted.** `GL_RGB` data is expanded by the CPU at every upload. Store RGBA or BGRA.

**Compile once.** With `GL_OES_get_program_binary` you can keep linked programs. They contain SPIR-V, not GPU code, so they save only the GLSL step. Version 3.3 changed the format, so keep the source as a fallback for the time after an update.[^performance]

---

## When to Use OpenGL ES 2, and When Not

| Situation | Choice |
|---|---|
| New program with shaders for modern cards | **ogles2**: standard API, one task, GLSL |
| Desktop OpenGL 1.x or 2.x source | [GL4ES](sdl_gl4es_mesa.md#gl4es), which itself runs on ogles2 |
| SDL program | SDL asks for ES 2.0 and gets this library, see [SDL, GL4ES and Mesa](sdl_gl4es_mesa.md) |
| OpenGL 3 and later, or ES 3 | Mesa's `mesa.library`, see [3D overview](3d_overview.md#bridges-and-newer-paths) |
| Rendering from several tasks, own buffer management | [Warp3D Nova](warp3d_nova.md); its rules for several tasks are documented but were not tested here |
| R200 or older card | [MiniGL](minigl.md) |

---

## Best Practices

1. Create the context early, and decide by the returned pointer.
2. Use the functions that end in 2, and call `aglMakeCurrent()` once after the creation.
3. Keep all GL calls in one task.
4. Compile and link shaders while loading, and print the log if it fails.
5. Put static geometry into buffer objects.
6. Store textures as RGBA or BGRA, with power-of-two sizes.
7. Set `OGLES2_CCT_RESIZE_VIEWPORT` or handle the new size yourself.
8. Look for an extension in `GL_EXTENSIONS` before you use it.
9. When the window moves to a screen of another card, create a new context and load everything again.

---

## Pitfalls

### 1. The Foreign Header: Including the Wrong `gl.h`

```c fragment
/* WRONG with ogles2 */
#include <GL/gl.h>

/* RIGHT */
#include <proto/ogles2.h>          /* or <GLES2/gl2.h> from the ogles2 directory */
```

**Why it fails**: the first header belongs to MiniGL, GL4ES or Mesa, depending on the path, and declares functions that ES 2 does not have, such as `glBegin()`.

### 2. The Missing Precision: Desktop Shaders

```glsl
// WRONG in a fragment shader of ES 2: no precision for float
void main() { gl_FragColor = vec4(1.0, 0.6, 0.1, 1.0); }

// RIGHT
precision mediump float;
void main() { gl_FragColor = vec4(1.0, 0.6, 0.1, 1.0); }
```

**Why it fails**: desktop shaders have no `precision` statement. In ES 2, a fragment shader without a default for `float` is an error. Use `highp` where it is needed and where the card has it; the query is in [Limits](opengl_es2_in_practice.md#limits-ask-at-run-time).

### 3. The Small Picture: a Resized Window

```c fragment
/* WRONG: the viewport keeps its first size */
ctx = IOGLES2->aglCreateContextTags2(&err, OGLES2_CCT_WINDOW, win, TAG_DONE);

/* RIGHT */
ctx = IOGLES2->aglCreateContextTags2(&err, OGLES2_CCT_WINDOW, win,
                                     OGLES2_CCT_RESIZE_VIEWPORT, TRUE, TAG_DONE);
```

**Why it fails**: the picture is cropped or too small after a resize. The library adjusted the viewport by itself until 1.19. That was against the specification and was removed; the tag brings it back. Set the tag, or call `glViewport()` from your `IDCMP_NEWSIZE` handler.

### 4. The Friendly Zero: Reading Success From the Error Code

```c fragment
/* WRONG: err may stay 0 although no context was created */
ctx = IOGLES2->aglCreateContextTags2(&err, OGLES2_CCT_WINDOW, win, TAG_DONE);
if (err == 0)
    start_rendering(ctx);

/* RIGHT */
if (ctx != NULL)
    start_rendering(ctx);
```

**Why it fails**: the code stays 0 when the creation fails, see [The Error Code Stays 0](#the-error-code-stays-0).

### 5. The Odd Size: Textures That Are No Power of Two

They can turn blurry or sharp unexpectedly. Early versions switched the filter to a non-mipmapped one if a texture whose sides are no power of two was used with a mipmap filter, because Nova drew garbage at that time. Nova fixed this in 1.51. The change log of ogles2 never says that the workaround was dropped; 3.0 only adds `GL_OES_texture_npot` to the extension string and states that such textures had always worked. In strict ES 2, such textures allow neither mipmaps nor repeat. Use power-of-two sizes unless `GL_OES_texture_npot` is present.[^npot]

### 6. The Late Surprise: Opening the Library on an Unsupported Card

`OpenLibrary()` succeeds on every machine. The first call that knows the hardware is the creation of the context. Do it early, before you load a hundred megabytes of data.

---

## Compared With Other Systems

| AmigaOS 4 | Linux and Android | WebGL 1 | Where the comparison ends[^others] |
|---|---|---|---|
| `aglCreateContextTags2()` | display, config, surface and context of EGL | `getContext("webgl")` | one surface for each context |
| `aglMakeCurrent()` | `eglMakeCurrent()` | none | belongs to the interface, not to the task; NULL does not release the context in 3.3 |
| `aglSwapBuffers()` | `eglSwapBuffers()` | automatic, before the browser composes the page | |
| `aglGetProcAddress()` | `eglGetProcAddress()` | none; `getExtension()` returns an object with the functions | |
| `OGLES2_CCT_SHARE_WITH` (3.3) | share context of `eglCreateContext()` | none | |
| `gl` functions | the same | methods of the context object | |

From WebGL 1, the shaders can be used as they are. Typed arrays become plain C arrays; the byte order is that of the CPU, the library converts.

From MiniGL or OpenGL 1.x, nothing of the fixed pipeline is left. Matrix stack, lighting, fog and immediate mode are yours to write, or use GL4ES.

---

## FAQ

**Can I use OpenGL ES 3 functions, since the headers are there?** No. The headers exist so that source compiles; the functions are not in the library. See [Porting Code That Uses `<GLES2/gl2.h>`](#porting-code-that-uses-gles2gl2h).

**Where do I find out what a version changed?** In the change log in `OpenGLES2.doc`; the main corrections are listed in [Enhancer Software](../16_updates/enhancer_software.md#ogles2library).

---

## References

- Cross-compiler image, not in the installer of SDK 54.25: `ogles2/ogles2_defs.h`, `interfaces/ogles2.h`, `proto/ogles2.h`
- `OpenGLES2.doc` as installed with version 2.11: introduction and change log up to version 1.22; the copy in Enhancer Software 2.2 goes up to 3.3
- `Readme` of Warp3D Nova 1.58 and 54.16
- Disassembly of ogles2.library 3.3 from Enhancer Software 2.2
- [OpenGL ES 2.0 specification, Khronos](https://registry.khronos.org/OpenGL/specs/es/2.0/es_full_spec_2.0.pdf)
- [GL4ES](https://github.com/ptitSeb/gl4es)

## See Also

- [OpenGL ES 2 in Practice](opengl_es2_in_practice.md): build line, frame loop, textures, limits, full screen, threads
- [SDL, GL4ES and Mesa](sdl_gl4es_mesa.md): the ported layers above this library
- [3D Graphics Overview](3d_overview.md): cards and alternatives
- [Warp3D Nova](warp3d_nova.md): the layer below
- [Nova Shaders and Resources](nova_shaders_and_resources.md): GLSL and SPIR-V in detail
- [MiniGL](minigl.md): OpenGL 1.x for older cards

[^adds]: Change log in `OpenGLES2.doc`, also for the compiler. The row about `glUniform*()` is our conclusion from the Nova interface.
[^tags]: Change log in `OpenGLES2.doc` and `ogles2/ogles2_defs.h`. The disassembly of version 3.3 (`CreateContextWithParams`) agrees with the description of `OGLES2_CCT_SHARE_WITH`. The renamed functions are in `interfaces/ogles2.h`.
[^errcode]: Read in the disassembly of version 3.3 (`OGLES2_aglCreateContext2`), and observed with 2.11 and 3.3.
[^current]: The check since 3.3 is in the change log of `OpenGLES2.doc`; which context becomes current, and the effect of NULL, were read in the disassembly of version 3.3 (`CreateContextWithParams`, `aglMakeCurrent`).
[^program]: Compiled without warnings against SDK 54.25. The version string was read in the library file of version 3.3.
[^es3]: Described in `OpenGLES2.doc`, like the condition of the same GPU in the next section.
[^extensions]: Extension strings found in the two library files; the functions are in `interfaces/ogles2.h`.
[^performance]: Change log in `OpenGLES2.doc`. The corrections to `glFinish()` and `glReadPixels()` are in its entry for 3.2; that both submit in older versions is our conclusion. No measurements were made here.
[^npot]: Readme of Warp3D Nova for the correction, change log in `OpenGLES2.doc` for the rest.
[^others]: [EGL 1.5](https://registry.khronos.org/EGL/specs/eglspec.1.5.pdf), [EGL on Android](https://source.android.com/docs/core/graphics/arch-egl-opengl) and [WebGL 1.0](https://registry.khronos.org/webgl/specs/latest/1.0/).
