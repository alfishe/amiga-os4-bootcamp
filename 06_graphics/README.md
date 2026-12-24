[← Home](../README.md)

# Graphics

How a program draws, where its pixels are stored, and how they reach the monitor: graphics.library, Picasso96, the compositor and the drivers of the graphics cards. New to the subject? Read [Graphics Stack](graphics_stack.md) first, then [Bitmaps and RastPorts](bitmaps_and_rastports.md).

| File | Topic |
|---|---|
| [graphics_stack.md](graphics_stack.md) | The layers from application call to GPU register, the path of one drawing call step by step, which call to choose, the six libraries in `graphics.library.kmod`, where 3D is attached, start-up order, comparison with Wayland, Windows and macOS |
| [graphics_evolution.md](graphics_evolution.md) | From planar chip RAM over EGS, CyberGraphX and Picasso96 to window surfaces and GPU-only VRAM; what each step changed for programs and drivers, which generation of calls to use |
| [bitmaps_and_rastports.md](bitmaps_and_rastports.md) | What a bitmap and a RastPort are, allocation with a friend, pens against colors, pixel formats byte by byte, what `BMATags_Clear` really does, alpha in fills and text, `BltBitMapTags()` types and return values, clipped off-screen drawing, shapes with a mask or with alpha |
| [displays_and_modes.md](displays_and_modes.md) | Opening a screen in the right mode, the display database and its old PAL aliases, what `BestModeID()` and `OpenScreenTags()` really return, monitor data over DDC, `DEVS:Monitors` tool types |
| [framebuffers_and_vram.md](framebuffers_and_vram.md) | Where a new bitmap goes and which kind to allocate, migration to and from VRAM, locking, apertures, byte order |
| [acceleration.md](acceleration.md) | Which call runs on the 2D engine, the 3D engine or the CPU; what is known and not known for RadeonHD and RadeonRX, how the system chooses, the fast call for each task, when the CPU is better, freeing a bitmap the GPU still reads, DMA and AltiVec |
| [compositing.md](compositing.md) | Window surfaces and the system compositor; what a window costs; `CompositeTags()`: order of operations, operators, alpha rules, scaling to fit a rectangle, drawing into a window through the layer's clip rectangles, operators, alpha rules, return codes, triangles, YUV video frames, the five ways to show video, known defects |
| [graphics_drivers.md](graphics_drivers.md) | Card and chip drivers, which driver a card needs, start-up order, the `BoardInfo` function table, command transport, sharing the GPU with 3D, bus and CPU addresses |
| [radeon_hd_and_rx_drivers.md](radeon_hd_and_rx_drivers.md) | RadeonHD.chip 3.7 and RadeonRX.chip 2.11 for users and programmers: versions, table of cards with driver and 3D support, choice of a card, outputs, interrupts and clocks, differences from ATIRadeon.chip, a program that names the driver, what each driver does when the GPU hangs, reading its serial log |
| [radeon_driver_internals.md](radeon_driver_internals.md) | How the two Radeon drivers work inside: patch module, AtomBIOS, blocks and microcode, ring test, rings, fences and GART, which machines count as coherent, memory manager and copies, what a bitmap lock waits for, the endless loop of RadeonHD and the soft reset of RadeonRX, comparison with Linux amdgpu |
| [window_to_screen.md](window_to_screen.md) | One frame followed from `RectFill()` to the monitor: damage hook, the loop of compose.task and why it shows 30 pictures per second at 60 Hz, half-drawn frames, flicker and how to avoid it, latency, pointer, what freezes the screen, a program that measures the rate |
| [fullscreen_and_frame_loop.md](fullscreen_and_frame_loop.md) | The screen, window and loop of a game or player: window against own screen with and without compositing, one recipe for full screen, copy after the vertical blank against `ChangeScreenBuffer()` and what is known about either on a graphics card, `WaitTOF()` and `WaitBOVP()`, fixed time steps, lost focus, hiding the pointer, a complete skeleton for window and full screen that compiles and was not run |
