[← Home](../README.md)

# 3D Graphics

AmigaOS 4 has two worlds of 3D, and your graphics card decides in which one you live. On older Radeon and Voodoo cards, Warp3D fills triangles that the CPU has computed. On Southern Islands and Polaris cards, Warp3D Nova runs your shaders. Each has an OpenGL on top, and neither runs on the other's cards without a bridge.

Read the overview first; it tells you which of the other articles apply to your machine.

| Article | What you find there |
|---|---|
| [3D Graphics Overview](3d_overview.md) | Which API runs on which card, how to choose one, and a program that asks the machine at run time. |
| [Warp3D](warp3d.md) | How to draw with the older cards, why the hardware lock can freeze the system, and which driver bugs to avoid. |
| [MiniGL](minigl.md) | How to port an OpenGL 1.x program, which functions are declared but missing, and where colors go wrong. |
| [Warp3D Nova](warp3d_nova.md) | How contexts, state objects and submissions work together, and when you must wait for the GPU. |
| [Nova Shaders and Resources](nova_shaders_and_resources.md) | How to get from GLSL source to a textured quad, one resource after the other, with complete code. |
| [OpenGL ES 2](opengl_es2.md) | How to create a context without EGL, port existing ES 2 code, and avoid the hidden costs of the wrapper. |
