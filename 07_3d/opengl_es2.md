[← Home](../README.md) · [3D Graphics](README.md)

# OpenGL ES 2 — ogles2.library over Warp3D Nova

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE, SDK 54.25; ogles2.library 2.11 and 3.3; Radeon cards supported by Warp3D Nova

## Overview

`ogles2.library` implements the full function set of OpenGL ES 2.0 on top of [Warp3D Nova](warp3d_nova.md). It is the most portable way to use shaders on AmigaOS 4: the `gl*` functions behave as the Khronos specification says, source text in GLSL (OpenGL ES Shading Language) is compiled at run time, and the same rendering code runs on phones, on Linux and in browsers with small changes.

Only the connection to the operating system is special. Other systems use EGL to create a context and to swap buffers. Here a handful of functions with the prefix **`agl`** does that job, controlled by tags.

The library was written by Daniel Müßener for A-EON Technology and is part of the Enhancer Software. It needs a graphics card that Nova supports. It does **not** work with the R200 and older cards that [MiniGL](minigl.md) uses.

---

## Architecture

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

The library file is 2.5 MB long. Most of that is the Khronos GLSL compiler, which has been integrated since version 1.15; before, the library started an external tool and passed files through `T:` [AutoDoc OpenGLES2.doc]. The way of a shader is therefore: GLSL text, then SPIR-V, then GPU code in the Nova driver. Two compilers run one after the other, so compile shaders while loading, never within a frame.

### What the wrapper adds to Nova

| OpenGL ES feature | Nova | What the library does |
|---|---|---|
| `glVertexAttribPointer()` with a pointer into RAM | only buffers | copies into internal VBOs; hashes the data and skips the upload if nothing changed |
| `glUniform*()` one by one | a memory block | collects the values and writes them into data buffers |
| GLSL `texture2D()`, no `#version` line | rejected by the compiler | patches the source (tag `OGLES2_CCT_SHADER_COMPAT_PATCH`, on by default) |
| RGB textures with 3 bytes | not on Southern Islands | converts to RGBA |
| origin bottom left | top left | flips viewport and scissor, also for texture targets |
| binding points for textures | read-only sampler units in the shader | rebinds textures from logical to physical units |

The rows come from the change log [AutoDoc OpenGLES2.doc], except the one about `glUniform*()`, which follows from the Nova interface [Inferred]. The change log is the best documentation of the behavior and worth reading as a whole. The copy in Enhancer Software 2.2 covers all versions up to 3.3. The main corrections of 2.0 to 3.3 are listed in [Enhancer Software](../16_updates/enhancer_software.md#ogles2library).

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

| Tag | Meaning |
|---|---|
| `OGLES2_CCT_WINDOW` | render for this Intuition window; the GPU is chosen by the window's screen |
| `OGLES2_CCT_MODEID` | the library opens a full screen in this mode |
| `OGLES2_CCT_BITMAP` | render into your own bitmap; you do the display |
| `OGLES2_CCT_CONTEXT_FOR_MODEID` | choose the GPU by a mode ID without opening a screen |
| `OGLES2_CCT_DEPTH`, `OGLES2_CCT_STENCIL` | depth and stencil bits |
| `OGLES2_CCT_VSYNC` | wait for the vertical blank; for screens, meaningless for windows |
| `OGLES2_CCT_RESIZE_VIEWPORT` | adjust the viewport when the window size changes |
| `OGLES2_CCT_SHADER_COMPAT_PATCH` | patch old GLSL source, default TRUE |
| `OGLES2_CCT_DEBUG_SHADER_LOG` (3.0) | return a detailed shader log even after success; default FALSE |
| `OGLES2_CCT_DETECT_UNINITIALIZED_GLSL_VARS` (3.0) | search shaders for uninitialized variables: 1 warns in the log, 2 fails the compilation; default 0 |
| `OGLES2_CCT_SHARE_WITH` (3.3) | an existing context whose Nova context, textures, VBOs, shaders and programs are shared |
| `OGLES2_CCT_SPIRV_OPTIMIZE` | present in the header; not documented |

All tags except the last are described in the change log [AutoDoc OpenGLES2.doc]. The code of version 3.3 agrees with the description of `OGLES2_CCT_SHARE_WITH` [RE ogles2.library 3.3, `CreateContextWithParams`].

**Use the functions that end in 2.** `aglCreateContext2()`, `aglCreateContextTags2()`, `aglSetParams2()` and `aglSetParamsTags2()` are current. The header renamed the old ones to `aglCreateContext_AVOID` and so on, so that old source fails to compile rather than misbehave [SDK interfaces/ogles2.h].

### The error code is not an error code

`aglCreateContext2(ULONG *errcode, struct TagItem *tags)` suggests a detailed answer. In version 3.3 there is none. The disassembled function never stores the first parameter and never writes through it; success and failure differ only in the returned pointer [RE ogles2.library 3.3, `OGLES2_aglCreateContext2`]. Both 2.11 and 3.3 behave this way in a test: the call failed on a machine without a Nova card, and the code was still 0 [Live]. So initialize the variable, print it for information, and decide by the pointer.

### Making it current

A context must be current before any `gl*` call. Without one, the result is undefined in versions before 3.3; since 3.3 every `gl*` call checks for a context first [AutoDoc OpenGLES2.doc, history]. The first context you create becomes current by itself. If another one was current, it stays so [RE ogles2.library 3.3, `CreateContextWithParams`]. Do not rely on either rule, but call `aglMakeCurrent()`.

`aglMakeCurrent(NULL)` does nothing in version 3.3: it returns before touching the current context [RE]. Code that uses it to "release" a context for another task, as with EGL, has no effect. The current context belongs to the interface, not to the task; keep all GL calls in one task.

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

## A Complete Program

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

It compiles without warnings against SDK 54.25. It was run with ogles2.library 2.11 and 3.3 on the emulated machine used here, which has no card supported by Nova. There it opens the window, prints `no context (code 0)` and ends [Live]. **The rendering part has never been executed here.** On a working system, the first lines show the version string, which in version 3.3 has the form "OpenGL ES 2.0 3.3 on top of Warp3D Nova" [RE string table of ogles2.library 3.3].

Points worth noticing:

- `OGLES2Base` and `IOGLES2` are defined in the program, since `proto/ogles2.h` declares them `extern`. With the static inline headers (`__USE_INLINE__`), the calls could be written as plain `glClear()`.
- Shader source uses `#version 100`, the version of OpenGL ES 2.
- There is no `glViewport()` call. The specification sets the initial viewport to the window size. After a resize it does not, unless `OGLES2_CCT_RESIZE_VIEWPORT` is set.
- Destroying the context frees all GL objects.

### Porting code that uses `<GLES2/gl2.h>`

The cross-compiler image, not SDK 54.25 itself ([Image and Installer](../12_toolchain/sdk_layout.md#image-and-installer)), has the standard headers below the directory `ogles2` of the clib4 includes, with an adapted `gl2platform.h` [SDK]. With that directory in the include path, foreign code compiles unchanged; only context creation and the event loop need work. The OpenGL ES 3 headers next to them are there **for convenience only**. They let source compile that includes them but uses ES 2 functions; the functions of ES 3 do not exist in the library [AutoDoc OpenGLES2.doc].

To load functions by name, use `aglGetProcAddress()`.

---

## Changing Parameters Later

`aglSetParamsTags2()` accepts several of the tags after creation:

```c fragment
/* excerpt: IOGLES2 and a current context exist */
IOGLES2->aglSetParamsTags2(OGLES2_CCT_VSYNC, TRUE, TAG_DONE);
IOGLES2->aglSetParamsTags2(OGLES2_CCT_BITMAP, new_bitmap, TAG_DONE);
IOGLES2->aglSetParamsTags2(OGLES2_CCT_WINDOW, win, TAG_DONE);
```

This is how a program switches between window and full screen while textures and shaders survive. The condition is that both are on the **same GPU** [AutoDoc OpenGLES2.doc]. If the user drags the program to a screen on another card, you must create a new context and load everything again.

---

## Extensions

The table compares the extension strings found in the two library files [RE string tables]. Query `GL_EXTENSIONS` at run time all the same.

| Extension | 2.11 | 3.3 | Use |
|---|---|---|---|
| `GL_OES_element_index_uint` | yes | yes | 32-bit indices |
| `GL_EXT_texture_filter_anisotropic` | yes | yes | sharper slanted surfaces |
| `GL_EXT_texture_format_BGRA8888` | yes | yes | upload B, G, R, A bytes without swizzling |
| `GL_OES_texture_float`, `GL_OES_texture_float_linear` | yes | yes | float textures with filtering |
| `GL_EXT_frag_depth` | yes | yes | write depth in the fragment shader |
| `GL_OES_mapbuffer` | yes | yes | map a buffer into memory |
| `GL_OES_packed_depth_stencil` | yes | yes | combined depth and stencil |
| `GL_OES_get_program_binary` | yes | yes | cache linked programs |
| `GL_OES_draw_elements_base_vertex` | yes | yes | base vertex for indices |
| `GL_OES_texture_npot` | no | yes | full use of sizes that are no power of two |
| `GL_OES_vertex_type_10_10_10_2` | no | yes | packed normals |
| `GL_AOS4_texture_format_RGB332` and relatives | no | yes | AmigaOS-specific packed formats |

Two functions go beyond ES 2 without an extension string: `glPolygonMode()` and `glProvokingVertex()` are in the interface [SDK interfaces/ogles2.h]. The string `GL_ARB_provoking_vertex` announces the second one.

**Binary shaders.** `glShaderBinary()` accepts SPIR-V with the format `GL_SHADER_BINARY_FORMAT_SPIR_V`. This skips the GLSL stage. The files are the ones described in [Nova Shaders and Resources](nova_shaders_and_resources.md).

---

## Performance

- **Use buffer objects.** Drawing from client memory works, but every change of the data is an upload. The author measured a scene of 1,024 balls without buffer objects: 3.3 frames per second before the hashing was added in version 1.11 and 12.5 to 16 after it, on his own unnamed machine [AutoDoc OpenGLES2.doc]. Static data belongs in `GL_STATIC_DRAW` buffers.
- **Batch.** The log names the number of Nova submissions as one of the main costs. `glFinish()` and `glReadPixels()` in the middle of a frame need the finished picture so far, so they force an early submission [Inferred].
- **Avoid formats that are converted.** `GL_RGB` data is expanded by the CPU at every upload. Store RGBA or BGRA.
- **Compile once.** With `GL_OES_get_program_binary` you can keep linked programs. They contain SPIR-V, not GPU code, so they save only the GLSL step. Version 3.3 changed the format [AutoDoc OpenGLES2.doc], so keep the source as a fallback for the time after an update.

No measurements were made here.

---

## When to Use It

| Situation | Choice |
|---|---|
| New program with shaders for modern cards | **ogles2**: standard API, one task, GLSL |
| Desktop OpenGL 1.x or 2.x source | GL4ES, which itself runs on ogles2 |
| OpenGL 3 and later, or ES 3 | Mesa's `mesa.library`, see [3D overview](3d_overview.md#bridges-and-newer-paths) |
| Rendering from several tasks, own buffer management | [Warp3D Nova](warp3d_nova.md) |
| R200 or older card | [MiniGL](minigl.md) |

---

## Pitfalls

### 1. Including the wrong `gl.h`

Wrong: include `<GL/gl.h>` and link against ogles2. Why: that header belongs to MiniGL, GL4ES or Mesa, depending on the path, and declares functions that ES 2 does not have, such as `glBegin()`. Right: `<proto/ogles2.h>` or `<GLES2/gl2.h>` from the `ogles2` directory.

### 2. Missing precision in fragment shaders

Desktop shaders have no `precision` statement. In ES 2, a fragment shader without a default for `float` is an error. Add `precision mediump float;`, or `highp` where it is needed.

### 3. A resized window shows a cropped or small picture

The library adjusted the viewport by itself until 1.19. That was against the specification and was removed; the tag `OGLES2_CCT_RESIZE_VIEWPORT` brings it back. Set the tag, or call `glViewport()` from your `IDCMP_NEWSIZE` handler.

### 4. Reading success from the error code

Wrong:

```c fragment
/* err may stay 0 although no context was created */
ctx = IOGLES2->aglCreateContextTags2(&err, OGLES2_CCT_WINDOW, win, TAG_DONE);
if (err == 0)
    start_rendering(ctx);
```

Why: see above, the code stays 0 when the creation fails. Right: test `ctx != NULL`.

### 5. Textures with odd sizes turn blurry or sharp unexpectedly

Early versions switched the filter to a non-mipmapped one if a texture whose sides are no power of two was used with a mipmap filter, because Nova drew garbage at that time. Nova fixed this in 1.51 [AutoDoc Warp3D Nova Readme]. The change log never says that the workaround was dropped; 3.0 only adds `GL_OES_texture_npot` to the extension string and states that such textures had always worked [AutoDoc OpenGLES2.doc]. In strict ES 2, such textures allow neither mipmaps nor repeat. Use power-of-two sizes unless `GL_OES_texture_npot` is present.

### 6. Opening the library on an unsupported card

`OpenLibrary()` succeeds on every machine. The first call that knows the hardware is the creation of the context. Do it early, before you load a hundred megabytes of data.

---

## For Programmers from Other Systems

- **From Linux or Android:** `aglCreateContextTags2()` replaces display, config, surface and context of EGL. There is one surface for each context. There is no `eglMakeCurrent()` with a second task.
- **From WebGL 1:** the shaders can be used as they are. Typed arrays become plain C arrays; the byte order is that of the CPU, the library converts.
- **From MiniGL or OpenGL 1.x:** nothing of the fixed pipeline is left. Matrix stack, lighting, fog and immediate mode are yours to write, or use GL4ES.

---

## References

- Cross-compiler image, not in the installer of SDK 54.25: `ogles2/ogles2_defs.h`, `interfaces/ogles2.h`, `proto/ogles2.h`
- `OpenGLES2.doc` on the system volume: introduction and change log up to version 1.22; the copy in Enhancer Software 2.2 goes up to 3.3
- `Readme` of Warp3D Nova 1.58 and 54.16
- Disassembly of ogles2.library 3.3 from Enhancer Software 2.2
- [OpenGL ES 2.0 specification, Khronos](https://registry.khronos.org/OpenGL/specs/es/2.0/es_full_spec_2.0.pdf) [Web]
- [GL4ES](https://github.com/ptitSeb/gl4es) [Web]

## See Also

- [3D Graphics Overview](3d_overview.md): cards and alternatives
- [Warp3D Nova](warp3d_nova.md): the layer below
- [Nova Shaders and Resources](nova_shaders_and_resources.md): GLSL and SPIR-V in detail
- [MiniGL](minigl.md): OpenGL 1.x for older cards
