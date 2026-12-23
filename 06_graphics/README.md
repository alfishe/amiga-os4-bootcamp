[← Home](../README.md)

# Graphics

graphics.library, Picasso96 and the GPU.

| File | Topic |
|---|---|
| [graphics_stack.md](graphics_stack.md) | The layers from application call to GPU register, start-up order, the path of one drawing call |
| [graphics_evolution.md](graphics_evolution.md) | From planar chip RAM over EGS, CyberGraphX and Picasso96 to window surfaces and GPU-only VRAM; what each step changed for programs and drivers |
| [bitmaps_and_rastports.md](bitmaps_and_rastports.md) | Pixel formats byte by byte, pens against colors, what `BMATags_Clear` really does, alpha in fills and text, `BltBitMapTags()` results, clipped off-screen drawing |
| [displays_and_modes.md](displays_and_modes.md) | The display database and its old PAL aliases, what `BestModeID()` and `OpenScreenTags()` really return, monitor data over DDC, `DEVS:Monitors` tool types |
| [framebuffers_and_vram.md](framebuffers_and_vram.md) | Apertures, byte order, bitmap placement rules, migration to and from VRAM, locking |
| [acceleration.md](acceleration.md) | Which call runs on the 2D engine, the 3D engine or the CPU; DMA and AltiVec; how to stay on the fast path |
| [compositing.md](compositing.md) | Window surfaces and the system compositor; `CompositeTags()` operators, alpha rules, formats, known defects |
| [graphics_drivers.md](graphics_drivers.md) | Card and chip drivers, the `BoardInfo` function table, command transport, sharing the GPU with 3D |
| [radeon_hd_and_rx_drivers.md](radeon_hd_and_rx_drivers.md) | Inside RadeonHD.chip 3.7 and RadeonRX.chip 2.11: patch module, AtomBIOS, microcode, rings and GART, memory manager, what each driver does when the GPU hangs, reading its serial log |
| [window_to_screen.md](window_to_screen.md) | One frame followed from `RectFill()` to the monitor: damage hook, the loop of compose.task and why it shows 30 pictures per second at 60 Hz, half-drawn frames, latency, pointer, what freezes the screen |
