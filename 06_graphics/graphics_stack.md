[← Home](../README.md) · [Graphics](README.md)

# Graphics Stack — From a Drawing Call to the Monitor

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE (graphics.library 54.x); differences in other versions are marked

Call `IGraphics->RectFill()` on a window and nothing on the monitor changes. The call returns, the pixels exist, but they are in the window's own surface in video memory (VRAM). The visible picture is assembled later by a different task and a different unit of the graphics chip. A program that reads the screen bitmap right after drawing gets the old pixels.[^front]

On AmigaOS 3.x this could not happen. There a window is a set of rectangles on the screen bitmap, the chipset displays that bitmap from chip RAM, and a graphics card is an add-on that patches the system. Current AmigaOS 4.1 machines have no chipset below the system. The add-on, Picasso96, became the native graphics system, and a compositor was put between window and screen.

So a pixel now passes through five layers: the application, windowing (Intuition and layers), graphics.library with its RTG core (retargetable graphics), a pair of drivers, and the card with its graphics processing unit (GPU).

---

## The Layers

```mermaid
flowchart TD
    APP["Application"] --> INT
    APP --> GFX
    APP --> W3D["Warp3D, Warp3D Nova"]
    subgraph INTL["intuition.library"]
        INT["screens, windows"]
        COMP["compose.task"]
    end
    subgraph KMOD["graphics.library.kmod"]
        LAY["layers.library<br/>one surface per layer"]
        GFX["graphics.library<br/>drawing, bitmaps, CompositeTags()"]
        RTG["rtg.library<br/>board memory, software fallback"]
    end
    INT --> LAY
    LAY --> GFX
    COMP --> GFX
    GFX --> RTG
    RTG --> CARD["PCIGraphics.card<br/>finds the board"]
    RTG --> CHIP["ATIRadeon.chip, RadeonHD.chip<br/>or RadeonRX.chip"]
    CARD --> CHIP
    CHIP --> HW["GPU registers, command FIFO or ring"]
    RTG -->|"CPU access"| VRAM["VRAM through the PCI aperture"]
    W3D -->|"pins the bitmap"| GFX
    W3D -->|"commands, shared chip"| CHIP
    W3D -->|"some registers, R200"| HW
```

Follow the arrows into graphics.library: the application and the compositor use the same entrance. To graphics.library the compositor is a client like your program.

On an X5000 with FE Update 1, these are the modules behind the boxes:[^modules]

| Layer | Module | Version seen | Task |
|---|---|---|---|
| Windowing | intuition.library | 54.26 | Screens, windows, gadgets |
| Clipping and surfaces | layers.library | 54.12 | Layer order, damage, one bitmap per layer |
| Drawing API | graphics.library | 54.226 | `GraphicsIFace`, 218 slots in this version, 219 in 54.248 and 54.256 |
| RTG core | rtg.library | 54.90 | Bitmap placement, choice between chip and CPU |
| Old RTG API | Picasso96API.library | 54.18 | `p96...()` calls for existing programs |
| Older RTG API | cybergraphics.library | 43.0 | CyberGraphX calls for existing programs |
| Board driver | PCIGraphics.card | 53.15 | PCI scan, address windows, interrupt |
| Chip driver | ATIRadeon.chip | 53.29 | Modes, cursor, 2D engine, composition |

### One File, Six Libraries

On disk most of this is a single Kickstart file. `graphics.library.kmod` contains graphics.library, rtg.library, layers.library, Picasso96API.library, cybergraphics.library and cgxvideo.library. Hyperion announced it for the Final Edition in 2014 as a "unified graphics library with RTG support", and its strings still carry the Picasso96 copyright of 1996 by Alexander Kneer and Tobias Abt.[^kmod]

For a program this means that RTG is no longer optional, and that the P96 functions have moved into graphics.library. From graphics.library 54.177 the `p96` calls are documented as deprecated in favor of functions such as `AllocBitMapTags()`, `LockBitMapTags()` and `WritePixelArray()`.[^p96]

### Where 3D Is Attached

Warp3D drivers do not draw through graphics.library. They need the 2D side for two things: to pin a bitmap in video memory, and to share the chip with the 2D driver. For the pinning there is `LockBitMapToBoardTagList()`, which the autodoc reserves for 3D drivers.

How the chip is shared depends on the driver. On the R200, the command packets of the 3D driver go through ATIRadeon.chip, while W3D_R200 writes the surface registers itself; see [Warp3D](../07_3d/warp3d.md#how-a-call-reaches-the-card).[^threed] The Nova drivers submit their work through the resource of the RadeonHD or RadeonRX driver; see [Graphics Drivers](graphics_drivers.md#sharing-the-gpu-with-3d). The [3D Overview](../07_3d/3d_overview.md) covers the 3D side.

---

## How the Stack Comes Up

There is a picture before there is a file system. That order explains why graphics drivers are Kickstart modules and not files in `DEVS:`.

1. **Cold start, priority 63.** The graphics start-up resident runs before DOS exists. See [Kicklayout and Loader](../02_boot/kicklayout_and_loader.md).
2. **Board driver.** graphics.library opens `PCIGraphics.card`. This driver holds a table of PCI vendor and product IDs and maps each to a chip driver name.
3. **Chip driver.** It receives a `BoardInfo` structure and fills it with function pointers: set a mode, pan, fill, blit, draw a line, compose.
4. **Mode.** The boot picture is shown in a mode of its own, 640 × 480 with 8 bits. The Workbench screen opens later, on the X5000 observed here with mode ID 0x500B1300, 1280 × 800 with 32 bits.
5. **DOS.** Monitor files in `DEVS:Monitors` are read later. They add configuration such as mode settings; they do not contain the driver.

If no driver accepts the card, graphics.library has the message "cannot configure your graphics board!" ready.[^startup] On a machine without custom chips you will find it only in the serial log. There is no other display path, and the text console is itself a client of the graphics system.

---

## The Life of One RectFill

```mermaid
sequenceDiagram
    participant A as Application
    participant K as compose.task
    participant G as graphics.library
    participant C as Chip driver
    participant V as VRAM
    A->>G: RectFill(window RastPort)
    G->>G: clip against the layer
    G->>C: FillRect(BoardInfo, layer bitmap)
    C->>V: 2D engine fills the window surface
    G-->>A: return, screen still old
    K->>G: CompositeTags(), damaged area
    G->>C: compose
    C->>V: 3D engine blends surfaces into a back buffer
    K->>G: BltBitMap() to the screen bitmap
    G->>C: copy
    C->>V: 2D engine updates the visible bitmap
```

The first trap is right at the beginning. With compositing active, `window->RPort->BitMap` is the **screen** bitmap, for every window. The real target is `RPort->Layer->BitMap`, which the header describes as the "layer's own off-screen bitmap".

graphics.library clips against the layer, and here a 3.x programmer expects many small rectangles. There was exactly one `ClipRect` per composited layer, however many windows covered it. An obscured window is still drawn completely.

Now the RTG core checks three things. Is the bitmap in VRAM, is the pixel format supported, and does the chip driver provide this operation? If all three are true, the chip draws; otherwise the CPU does. [Acceleration](acceleration.md) has the list of calls.

The call returns. Reading the pixel back through the window's `RastPort` gives the new color, while the front buffer, the bitmap that the monitor shows, still has the old one. Then compose.task redraws the changed area, with the same two public functions that a program would use, `CompositeTags()` and `BltBitMap()`. On the emulated X5000 the front buffer had the new color after two `WaitTOF()` calls; on real hardware the number may differ.[^life] [Window to Screen](window_to_screen.md#phase-1-and-2-drawing-and-damage) follows this part in detail.

Without compositing, the layer draws into the screen bitmap directly, as on 3.x, and there is nothing to assemble afterwards. Which of the two applies is a property of the screen; see [Compositing](compositing.md).

---

## Example: Print the Active Stack

The program names the drivers and the memory of board 0, and tells whether the Workbench screen is composited. It links with automatic library opening (`-lauto`).

```c
#include <proto/exec.h>
#include <proto/graphics.h>
#include <proto/intuition.h>
#include <graphics/board.h>
#include <graphics/clip.h>
#include <intuition/intuition.h>
#include <stdio.h>

int main(void)
{
    CONST_STRPTR name = "?", board = "?", chip = "?";
    uint64 total = 0, internal = 0, avail = 0;
    uint16 vendor = 0, product = 0;

    int32 n = IGraphics->GetBoardDataTags(0,
        GBD_BoardName, &name,
        GBD_BoardDriver, &board,
        GBD_ChipDriver, &chip,
        GBD_PCIVendorID, &vendor,
        GBD_PCIProductID, &product,
        GBD_TotalMemory, &total,
        GBD_InternalMemorySize, &internal,
        GBD_FreeMemory, &avail,
        TAG_DONE);
    if (n < 0) {
        printf("no graphics board 0\n");
        return 5;
    }
    printf("%s (PCI %04x:%04x), %s + %s\n", name, vendor, product, board, chip);
    printf("VRAM: %lu KiB for bitmaps, %lu KiB in total, %lu KiB free\n",
           (uint32)(total >> 10), (uint32)(internal >> 10), (uint32)(avail >> 10));

    struct Screen *scr = IIntuition->LockPubScreen(NULL);
    if (scr != NULL) {
        struct Window *win = IIntuition->OpenWindowTags(NULL,
            WA_PubScreen, scr, WA_Width, 200, WA_Height, 100,
            WA_Title, "probe", TAG_DONE);
        if (win != NULL) {
            struct BitMap *own = win->WLayer->BitMap;
            printf("window draws into %s\n",
                   (own != NULL && own != scr->RastPort.BitMap)
                       ? "its own surface (compositing on)"
                       : "the screen bitmap (compositing off)");
            IIntuition->CloseWindow(win);
        }
        IIntuition->UnlockPubScreen(NULL, scr);
    }
    return 0;
}
```

`GetBoardDataTags()` returns the number of tags it processed. A tag that the library does not know leaves its variable unchanged, so initialize every variable. `GBD_FreeInternalMemorySize` is such a case: the autodoc introduces it with V54.241, and 54.226 ignores it.[^example]

---

## What Is Left of 3.x

Nearly all names of 3.x are still there. This is what stands behind them now:[^analog]

| 3.x concept | On AmigaOS 4.1 |
|---|---|
| `BitMap`, `RastPort`, `Layer`, `ViewPort` | Present. `BitMap` is often only a handle; see [Framebuffers and VRAM](framebuffers_and_vram.md) |
| `RectFill()`, `Text()`, `BltBitMap()` | Present, same semantics |
| Custom chip registers, Copper lists, `OwnBlitter()` | No hardware on PowerPC-only machines. The calls remain in the interface for compatibility and classic Amigas |
| Planar bitmaps | Still possible in system memory, never displayed by a PCI card |
| Hardware sprites | One hardware pointer, driven by the chip driver |
| Picasso96 as an add-on | Built in, native code |
| Smart refresh and simple refresh | API kept. With compositing every layer has a surface |
| `SetFunction()` patches for RTG | Not needed, and they do not catch internal interface calls |

---

## Choosing the Entry Point

| You want | Use | Avoid |
|---|---|---|
| Draw in a window | `GraphicsIFace` with `window->RPort` | Anything that locks the screen bitmap |
| Upload a finished image | `WritePixelArray()` or an off-screen bitmap | `WritePixelColor()` in a loop |
| Scale, blend, rotate a bitmap | `CompositeTags()` | `BitMapScale()`, which ran on the CPU where it was measured |
| Touch pixels directly | `LockBitMapTags()` for a short time | Computing from `bm->Planes[0]` |
| Full 3D | Warp3D Nova or OpenGL ES 2 | Emulating it with `CompositeTags()` triangles |
| Support old source code | `Picasso96API`, `cybergraphics` | Either of them in new code |

---

## Pitfalls

### Reading the Screen to See Your Own Drawing

```c fragment
/* Fragment: wrong with compositing. The screen bitmap is one or more frames late. */
IGraphics->RectFill(win->RPort, 0, 0, 9, 9);
IGraphics->BltBitMap(scr->RastPort.BitMap, win->LeftEdge, win->TopEdge,
                     myBitMap, 0, 0, 10, 10, 0xC0, 0xFF, NULL);
```

The front buffer has not been composed yet, and it may show another window on top. Read through the window instead: `ReadPixelArray()` or `ClipBlit()` with `win->RPort` uses the layer's own surface.

### Drawing into the Front Buffer

A write into the screen bitmap at the position of a window is visible, but only until the next composition of that area replaces it. The window's own content never changes.[^overlay] Rubber bands and overlays that rely on drawing "over everything" into `screen->RastPort` therefore vanish. Use a borderless window with transparency.

### Treating the Board Driver as the GPU Driver

`PCIGraphics.card` knows no chip. A card that is found but shows no picture is usually a problem of the `.chip` file: a wrong module in the kicklayout, or a chip ID the driver does not know.

### What a 3.x Programmer Will Get Wrong

- Opening `Picasso96API.library` to find out whether RTG exists. The RTG code always exists, also on a Classic without a graphics card, where `GetBoardDataTags()` finds no board 0.[^noboard] Ask `GetBitMapAttr()` for the properties of the bitmap you have.
- Expecting `LVO` patches of `RectFill` to see everything. System modules call through interfaces.
- Believing that covered window areas are not drawn. They are, and they cost time on the GPU.

### What a Linux Programmer Will Get Wrong

There is no kernel and user split here, no `/dev/dri`, no context per process and no memory protection between GPU clients. The board memory is mapped readable and writable for user mode, so any program can overwrite the screen.[^aperture] The equivalent of a display server is a set of shared libraries that run in the caller's task, plus one compositor task.

---

## References

- Hyperion Entertainment, news of October 27, 2014, AmigaOS 4.1 Final Edition: <https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/157-amigaos-41-final-edition>
- SDK 54.25: `graphics/board.h`, `graphics/clip.h`, `interfaces/graphics.h`
- SDK autodocs: `graphics.doc` (`GetBoardDataTagList`, `LockBitMapToBoardTagList`), `Picasso96API.doc`
- x5000-emu, `docs/graphics-drivers.md`, `docs/amigaos-compositing.md` §5, `research/drivers/README.md`

## See Also

- [Graphics Evolution](graphics_evolution.md) — how the stack got this shape
- [Framebuffers and VRAM](framebuffers_and_vram.md) — where bitmaps live
- [Acceleration](acceleration.md) — which call is done by which engine
- [Compositing](compositing.md) — window surfaces and `CompositeTags()`
- [Window to Screen](window_to_screen.md) — the compositor step by step, with measured times
- [Graphics Drivers](graphics_drivers.md) — card, chip and `BoardInfo`
- [Driver Models](../14_driver_development/driver_models.md) — the contracts of other device classes
- [Module Versions](../15_references/module_versions.md)

[^front]: Read back on the emulated X5000: AmigaOS 4.1 FE Update 1, graphics.library 54.226, with a Radeon 9000 model (128 MiB). Unless a footnote says otherwise, all measurements in this article come from this system; driver versions and chip limits differ on other cards.
[^modules]: Library list and `GetBoardDataTags()` on the running system. The slot counts of 54.248 and 54.256 were read on the systems with FE Update 2 and Update 3.
[^kmod]: Version strings and copyright text in `graphics.library.kmod` 54.226; announcement of the Final Edition, see References.
[^p96]: Deprecation notice in `Picasso96API.doc`.
[^threed]: `graphics.doc/LockBitMapToBoardTagList`. R200: disassembly and command traces, x5000-emu, `docs/qemu-patches.md` §3.55 and §3.152.
[^startup]: Order and priority from the boot log; the ID table from PCIGraphics.card 53.15; the functions of the chip driver from x5000-emu, `docs/amigaos-compositing.md` §5.1; the boot mode from x5000-emu, `docs/graphics-drivers.md` §6.1; the Workbench mode with `GetVPModeID()`; the message from the strings of `graphics.library.kmod` 54.226. That it reaches only the serial log is our conclusion.
[^life]: `graphics/clip.h` for the layer's bitmap; the rest observed on the running system by reading layers, clip rectangles and pixels before and after the call.
[^example]: Run with graphics.library 54.226. 54.248 and 54.256 know the tag. `graphics.doc/GetBoardDataTagList`.
[^analog]: Our comparison, from the SDK interfaces, the library list and the measurements above.
[^overlay]: Tried on the running system.
[^noboard]: Emulated Classic (UAE) with AGA.
[^aperture]: `GetMemoryAttrs()` on the aperture of the card.
