[← Home](../README.md)

# 3D Graphics

Warp3D, Warp3D Nova, OpenGL ES 2 and MiniGL.

| File | Topic |
|---|---|
| [3d_overview.md](3d_overview.md) | Warp3D, MiniGL, Warp3D Nova and OpenGL ES 2: which runs on which card, how to choose, why there are two generations, what each leaves to the program, asking the hardware at run time, bridges such as NovaBridge, GL4ES and Mesa, what belongs to AmigaOS and what to Enhancer Software |
| [warp3d.md](warp3d.md) | Warp3D for the older cards: context and state, the hardware lock, a frame step by step, separate and interleaved vertex arrays, textures, multitexturing, API levels V1 to V5, a triangle as complete program, driver bugs to work around |
| [warp3d_nova.md](warp3d_nova.md) | Warp3D Nova: finding a GPU, contexts, render state objects, frame buffers, defaults that surprise, submission and waits, the error model, versions and their limits, comparison with OpenGL and Vulkan |
| [nova_shaders_and_resources.md](nova_shaders_and_resources.md) | Nova step by step: GLSL to SPIR-V, pipelines, vertex and data buffers, byte order, textures and samplers, rendering into a texture, the complete unit for a textured quad, checklist for a black screen |
| [opengl_es2.md](opengl_es2.md) | `ogles2.library`: context creation and its tags, the complete triangle program, porting code that uses `GLES2/gl2.h`, extensions by version, what the wrapper adds to Nova, performance, comparison with EGL and WebGL |
| [minigl.md](minigl.md) | MiniGL and MGLUT: OpenGL 1.x over Warp3D, programs with and without GLUT, missing functions and limits, locking, porting notes, wrong integer colors, versions |
