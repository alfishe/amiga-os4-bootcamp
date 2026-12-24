[← Home](../README.md)

# Graphics

Draw into a window on AmigaOS 4.1 and the monitor shows nothing yet. Your pixels are in a surface of their own; a task of Intuition will blend it into the screen later, with the 3D engine if there is one and with the CPU if not. These articles follow a pixel along that way and show where time is lost, where bitmaps go when the card is full, and why the same sprite can be drawn by two calls at very different cost.

If you are new to this, begin with the evolution or the stack. If your program is slow, go to acceleration; if it flickers, to the way from window to screen.

| Article | What you find there |
|---|---|
| [Graphics Evolution](graphics_evolution.md) | How bitplanes in chip RAM became surfaces in video memory, and what programs and drivers had to unlearn at each step |
| [Graphics Stack](graphics_stack.md) | Which library, driver and task a drawing call passes through, and why reading the screen afterwards returns the old picture |
| [Bitmaps and RastPorts](bitmaps_and_rastports.md) | Why a cleared bitmap is gray, how pens and true colors get along, and how to draw off-screen without leaving the bitmap |
| [Displays and Modes](displays_and_modes.md) | How to find a mode and open a screen that really has the size and depth you asked for |
| [Framebuffers and VRAM](framebuffers_and_vram.md) | Where a bitmap is stored, when it moves, what a lock does, and why reading video memory is so slow |
| [Acceleration](acceleration.md) | Which calls run on the graphics chip and which on the CPU, and how to stay on the fast path |
| [Compositing](compositing.md) | How windows get transparent, how to use `CompositeTags()`, and why its result turns dark when you blend it twice |
| [Graphics Drivers](graphics_drivers.md) | How card and chip driver share the work, and the undocumented function table through which the system calls them |
| [RadeonHD and RadeonRX](radeon_hd_and_rx_drivers.md) | How the drivers of current cards work inside, what each does when the GPU hangs, and how to read its serial log |
| [Window to Screen](window_to_screen.md) | Why a window on a 60 Hz display shows 30 pictures per second, and how half-drawn frames become visible |
