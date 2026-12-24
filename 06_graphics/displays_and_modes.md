[← Home](../README.md) · [Graphics](README.md)

# Displays and Modes — Display IDs, Screens, DDC, Monitor Files

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE; measured with graphics.library 54.226 and intuition.library 54.26 on the emulated AmigaOne X5000 with an emulated Radeon 9000 and the emulator's monitor

## Overview

Ask for the best mode with 32 bits, `BestModeID(…, BIDTAG_MinDepth, 32, TAG_DONE)`, and the answer is `INVALID_ID`: no such mode. Ask for 24, and you get "1280x800 ARGB32" `[Live]`. The system counts bits of color, not bits of a pixel, and the maximum is 24.

Ask `OpenScreenTags()` without a mode for a screen of depth 24, and the call succeeds. The screen has 640 × 480 pixels and **8 bits** `[Live]`. No error, but a program that writes true colors into it shows garbage.

Both come from the same source. The display database of 1990 was built for the custom chips: a 32-bit number names a mode, and mode 0 is a PAL screen. OS 4 has kept the interface, put the modes of the graphics card into it, and left the old numbers as aliases. A program has to name what it wants and to check what it got.

This article explains the database, the choice of a mode, screens, and where the list of modes comes from. How the driver programs the mode is part of [Graphics Drivers](graphics_drivers.md).

## The Display Database

Each mode has a 32-bit **display ID**. `NextDisplayInfo()` walks through all of them, `GetDisplayInfoData()` returns facts about one.

```mermaid
flowchart TD
    M["Monitor"] -->|"DDC: EDID data"| G["graphics.library, at start"]
    C["Card driver:<br/>formats and limits"] --> G
    F["DEVS:Monitors icon:<br/>MODE, HSYNC, VSYNC, DDCMODE"] -->|"LoadMonDrvs"| G
    G --> DB["Display database"]
    DB --> B["BestModeID()"]
    DB --> N["NextDisplayInfo(),<br/>GetDisplayInfoData()"]
    DB --> R["ScreenMode requester,<br/>ScreenMode prefs"]
    B --> S["OpenScreenTags(SA_DisplayID)"]
    N --> S
    R --> S
```

The sources of the arrows into graphics.library: the autodoc of `GetMonitorDataTagList()` for DDC, the system's `ScreenModes.doc` for the monitor files; that the card driver contributes the limits follows from the values below `[Inferred]`.

The test system had 105 IDs `[Live]`:

| Group | Count | Example |
|---|---|---|
| Classic IDs, default and PAL monitor | 68 | 0x00029000, `PAL:640x480 HighRes` |
| Boot mode | 1 | 0x000F9024, `BootVGA:Productivity`, reported as not available |
| Modes of the card, 12 sizes in 3 formats | 36 | 0x500B1300, `Board 0:1280x800 ARGB32` |

The three formats were CLUT with depth 8, RGB16 with depth 16 and ARGB32 with depth 24. The sizes ranged from 640 × 480 to 2048 × 1152. Count, sizes and formats belong to the driver. An emulated Pegasos II and an emulated Sam460ex had 83 IDs each, 15 of them for the card. The SM502 of the Sam460ex offered depths 8 and 16 only, and the 24-bit modes of the Pegasos II were RGB24, with 3 bytes per pixel `[Live]`.

### The Classic IDs Are Not What They Were

`0x00029000` means PAL high resolution, 640 × 256, on a classic Amiga. Here its name is `PAL:640x480 HighRes`, and its nominal size is 640 × 480. Some of the old IDs are mapped to a mode of the card like this. Others, such as HAM (0x00000800) and Extra Half-Brite (0x00000080), report their old sizes and have no name `[Live]`. A screen with ID 0x00021800 (HAM) could be opened; its bitmap was planar, `BMA_PIXELFORMAT` 0 `[Live]`. What such a screen shows on the monitor was not checked.

Test `DIPF_IS_RTG` (0x80000000) in `PropertyFlags` to leave out the old group, and `ModeNotAvailable()` to leave out the boot mode.

### What the Structures Say

```c sdk=graphics/displayinfo.h
#define DIPF_IS_HWCOMPOSITE       0x00400000 /* can support hardware
#define DIPF_IS_PREFERREDMODE     0x00800000 /* preferred/native resolution of
#define DIPF_IS_RTG               0x80000000 /* mode is RTG and does not
```

| Question | Where | Observed |
|---|---|---|
| Is it usable? | `ModeNotAvailable(id)`, 0 is good | 0xFFFFFFFF for an unknown ID |
| Which size? | `DimensionInfo.Nominal`, a rectangle: width is `MaxX - MinX + 1` | |
| How big may a screen be? | `MaxRasterWidth`, `MaxRasterHeight` | card modes: 4032 × 4096 with 32 bits, 4096 × 4096 otherwise |
| Which depth? | `MaxDepth` | 8, 16, 24 |
| Which pixel format? | `DisplayInfo.PixelFormat`, from V54 | 6, `PIXF_A8R8G8B8` |
| Native resolution of the monitor? | `DIPF_IS_PREFERREDMODE` | only on the three modes with 1280 × 800 |
| Hardware compositing? | `DIPF_IS_HWCOMPOSITE` | on 16 and 24 bits, not on 8 |
| Refresh rate? | `MonitorInfo` (`DTAG_MNTR`): `TotalRows` × `TotalColorClocks` × 280 ns is the time of one frame | 828 × 57 for 1280 × 800: about 76 Hz; 525 × 113 for 640 × 480: about 60 Hz |
| Name? | `NameInfo.Name` | empty for part of the old IDs |

`[Live]`. The fields `HorTotal` and `PixelClock` of `DisplayInfo` are documented from V54.254; here they were 0. An exact refresh rate is thus not available in this version. The value from `MonitorInfo` is rounded, because `TotalColorClocks` counts whole units of 280 ns `[SDK: graphics/displayinfo.h]`; it was not compared with the timing that the driver programs. Do not take it for the measured rate either: on a screen like the Workbench, the emulated card gave a vertical blank every 16.7 ms, thus 60 Hz and not 76 ([Window to Screen](window_to_screen.md)) `[Live, emulated card]`. If the rate matters, measure the interval of `WaitTOF()`.

Structures can grow. The return value of `GetDisplayInfoData()` is the number of bytes written; a program compiled with a newer header must not use fields beyond it.

## Choosing a Mode

Three ways:

| Way | For |
|---|---|
| `SA_LikeWorkbench, TRUE` | "the same as the desktop": the safest, but only an attempt with fallbacks; check the result `[AutoDoc: intuition.doc/OpenScreenTagList]` |
| `BestModeID()` | a size and minimum depth are known |
| Requester, `ASL_ScreenModeRequest` of asl.library | the user decides; remember the choice |

Answers of `BestModeID()` `[Live]`:

| Request | Result |
|---|---|
| 1280 × 800, minimum depth 24 | 1280 × 800 ARGB32 |
| 1280 × 800, minimum depth **32** | `INVALID_ID` |
| 1280 × 800, no depth | 1280 × 800 **CLUT8** |
| 900 × 700, minimum depth 16 | 1024 × 768 RGB16 |
| 320 × 240, minimum depth 24 | 640 × 480 ARGB32 |
| minimum depth 24, no size | 640 × 480 ARGB32 |
| 320 × 256, no depth | 0x00021000, `PAL:640x480 LowRes` |

Rules that follow: always give the size **and** `BIDTAG_MinDepth`. Ask for 24 first, then for 15: on the emulated Sam460ex, 24 gave `INVALID_ID`, and 15 gave an RGB16 mode `[Live]`. Without a depth the smallest one wins, and small sizes can lead into the PAL group. The size without tags is 640 × 200 `[AutoDoc: graphics.doc/BestModeIDA]`.

`BestModeID()` compares the aspect ratio first and the size second: the nominal size sets the ratio, and the desired size, which defaults to the nominal one, decides between modes of the same ratio `[AutoDoc: graphics.doc/BestModeIDA]`. If you need "at least this size" exactly, scan the database yourself, as the example does.

## Screens

What `OpenScreenTags()` did with the combinations `[Live]`:

| Tags | Mode | Result |
|---|---|---|
| none | 0x00000000 | 640 × 480, depth **1** |
| `SA_Depth` 24 | 0x00000000 | 640 × 480, depth **8** |
| `SA_LikeWorkbench` | 0x500B1300 | 1280 × 800, depth 24, compositing on |
| ARGB32 mode, `SA_Depth` 24, 32, 8 or missing | as given | depth 24 every time |
| CLUT8 mode, `SA_Depth` 24 | as given | depth 8 |
| unknown mode | | `NULL`, `SA_ErrorCode` 6, `OSERR_UNKNOWNMODE` |
| ARGB32 mode, `SA_Width` 640, `SA_Height` 400 | as given | 640 × 400 |
| the same, 2000 × 1500 | as given | 2000 × 1500, larger than the display |

So for the modes of the card **the mode decides the depth**, not `SA_Depth`. The tag is only a wish. After opening, ask the bitmap: `GetBitMapAttr(screen->RastPort.BitMap, BMA_PIXELFORMAT)`.

A custom screen opened by mode ID reported `SA_Compositing` 0, the one like the Workbench 1 `[Live]`. The autodoc says that without the tag the user's preferences decide `[AutoDoc: intuition.doc/OpenScreenTagList]`. A program that wants transparent windows on its own screen must ask for it; see [Compositing](compositing.md).

## Example: Pick a Mode and Open a Screen

The program reads the monitor data, looks for the smallest mode with 24 bits that holds 1000 × 700 pixels, and opens a screen behind all others. The interfaces come from `-lauto`.

```c
#include <proto/exec.h>
#include <proto/graphics.h>
#include <proto/intuition.h>
#include <graphics/displayinfo.h>
#include <graphics/gfx.h>
#include <graphics/modeid.h>
#include <graphics/monitor.h>
#include <intuition/screens.h>
#include <stdio.h>

/* The smallest direct color mode that holds width x height. If there is none,
   the monitor's native mode, if there is one. */
static uint32 find_mode(uint32 width, uint32 height)
{
    uint32 id = INVALID_ID, best = INVALID_ID, native = INVALID_ID;
    uint32 best_area = 0xFFFFFFFF;

    while ((id = IGraphics->NextDisplayInfo(id)) != INVALID_ID) {
        struct DisplayInfo   disp;
        struct DimensionInfo dims;

        if (IGraphics->ModeNotAvailable(id) != 0 ||
            !IGraphics->GetDisplayInfoData(NULL, &disp, sizeof(disp),
                                           DTAG_DISP, id) ||
            !IGraphics->GetDisplayInfoData(NULL, &dims, sizeof(dims),
                                           DTAG_DIMS, id))
            continue;
        if (!(disp.PropertyFlags & DIPF_IS_RTG) || dims.MaxDepth < 24)
            continue;                    /* depth is 24, never 32 */

        uint32 w = dims.Nominal.MaxX - dims.Nominal.MinX + 1;
        uint32 h = dims.Nominal.MaxY - dims.Nominal.MinY + 1;
        if (disp.PropertyFlags & DIPF_IS_PREFERREDMODE)
            native = id;
        if (w >= width && h >= height && w * h < best_area) {
            best = id;
            best_area = w * h;
        }
    }
    return best != INVALID_ID ? best : native;
}

int main(void)
{
    CONST_STRPTR product = "unknown";
    uint32 hmin = 0, hmax = 0, vmin = 0, vmax = 0;
    int    rc = 5;

    int32 tags = IGraphics->GetMonitorDataTags(0, 0,
        GMD_Product,  &product,
        GMD_HSyncMin, &hmin, GMD_HSyncMax, &hmax,
        GMD_VSyncMin, &vmin, GMD_VSyncMax, &vmax, TAG_DONE);
    printf("monitor %s, %lu-%lu Hz lines, %lu-%lu Hz frames, %ld tags\n",
           product, hmin, hmax, vmin, vmax, tags);

    uint32 id = find_mode(1000, 700);
    if (id == INVALID_ID) {
        printf("no direct color mode\n");
        return rc;
    }

    uint32 error = 0;
    struct Screen *screen = IIntuition->OpenScreenTags(NULL,
        SA_DisplayID, id,
        SA_Depth,     24,
        SA_Title,     "Mode test",
        SA_Quiet,     TRUE,
        SA_Behind,    TRUE,              /* do not disturb the user */
        SA_ErrorCode, &error,
        TAG_DONE);
    if (screen != NULL) {
        struct BitMap *bm = screen->RastPort.BitMap;
        printf("mode 0x%08lx, screen %d x %d, depth %lu, format %lu\n",
               id, screen->Width, screen->Height,
               IGraphics->GetBitMapAttr(bm, BMA_DEPTH),
               IGraphics->GetBitMapAttr(bm, BMA_PIXELFORMAT));
        IIntuition->CloseScreen(screen);
        rc = 0;
    } else {
        printf("mode 0x%08lx failed, error %lu\n", id, error);
    }
    return rc;
}
```

Output `[Live]`:

```text
monitor QEMU Monitor, 30000-160000 Hz lines, 50-125 Hz frames, 5 tags
mode 0x50021300, screen 1024 x 768, depth 24, format 6
```

`SA_Behind` keeps the test invisible. A real program leaves it out. If no mode is big enough, the function returns the native mode, and the program has to scale its picture or scroll. On the emulated Sam460ex and on the emulated Classic with AGA it prints that there is no direct color mode `[Live]`: a program for these machines needs a second search with 15 or 16 bits, or CLUT.

## The Monitor: DDC

The driver asks the monitor for its description, the EDID (Extended Display Identification Data) block, through two lines of the video cable, the Display Data Channel (DDC). `GetMonitorDataTags(board, monitor, …)`, from V54, returns the content. The test system answered `[Live]`:

| Tag | Value |
|---|---|
| `GMD_VendorID`, `GMD_Product` | `RHT`, `QEMU Monitor` |
| `GMD_HSyncMin`, `GMD_HSyncMax` | 30000 to 160000 Hz |
| `GMD_VSyncMin`, `GMD_VSyncMax` | 50 to 125 Hz |
| `GMD_DotClockMax` | 250000000 Hz |
| `GMD_DisplayWidth`, `GMD_DisplayHeight` | 32 × 20 cm |
| `GMD_EDIDVersion`, `GMD_EDIDRevision` | 1, 4 |

- The function returns the number of tags it could process, or −1 for a board or monitor that does not exist. Variables of missing tags keep their value, so initialize them.
- Only monitor 0 exists: one display per board `[AutoDoc: graphics.doc/GetMonitorDataTagList]`.
- With width in pixels and centimeters you can compute the resolution in dots per inch. The values are whole centimeters, and some devices give wrong ones; offer a setting.

A monitor behind an old switch, or an old monitor, may send nothing. Then only the monitor file counts.

## DEVS:Monitors

A monitor file is a small program with an icon. The tool types of the icon are the configuration. `LoadMonDrvs` in the Startup-Sequence starts it, see [DOS Boot](../02_boot/dos_boot.md). The file does **not** contain the driver; the files for different cards on the test system had the same size.

| Tool type | Meaning | Default |
|---|---|---|
| `BOARDTYPE` | which card driver to use; overrides the file name | file name |
| `BOARDNAME` | in the installed icon; graphics.library 54.226 and 54.248 do not contain the word, so it should have no effect there `[Inferred]` | |
| `HSYNCMIN`, `HSYNCMAX` | range of the line frequency in Hz | 31500, 38000 |
| `VSYNCMIN`, `VSYNCMAX` | range of the frame rate in Hz | 60, 75 |
| `MODE=1280x1024@60` | defines a mode | |
| `DDCMODE` | use of the monitor's own data. Accepted words in the library: `YES`, `1`, `ON`, `TRUE`, `ALL`; `PREFERRED`; `60HZ`, `SIXTYHERTZ` | |
| `SETTINGSFILE` | binary mode file of the old Picasso96Mode | |
| `INTERRUPT`, `NOINTERRUPT`, `CMPLENGTH`, `DISABLEFAKENATIVE` | seen in the icon or in the library, not described in `ScreenModes.doc` | |

`[Live: ScreenModes.doc 54.1, tool types of the installed icon, strings in graphics.library]`

More forms of `MODE`: `MODE=1280x1024x8,16@60` limits the depths; behind the rate `i` means interlace, `d` double scan, and `r` reduced blanking, for 60 Hz only; `+hsync` or `-vsync` set the polarity.

On the test system all `MODE` and frequency lines were in parentheses, which disables them, and `DDCMODE=All` was active. The mode list was therefore made without a line in the icon `[Inferred: from the icon and the list]`. What each value of `DDCMODE` does is not documented in the files at hand; the words suggest all modes of the monitor, only its preferred one, or only those with 60 Hz `[Inferred]`.

Rules `[ScreenModes.doc]`:

- The tool types are read once, at start. A change needs a reboot.
- A mode outside the frequency range is rejected, one outside the card's abilities is changed or rejected.
- Never keep a backup of an icon in `DEVS:Monitors`. With the same `BOARDTYPE` it is random which one is read first. Use `SYS:Storage/Monitors`.
- For a flat panel use its native resolution.

## Pitfalls

### 1. Depth 32

**Wrong**: `BIDTAG_MinDepth, 32`, or `if (dims.MaxDepth == 32)`.

**Why it fails**: the greatest depth is 24, also with 32 bits per pixel.

**Right**: 24, and `BMA_BITSPERPIXEL` or `BMA_PIXELFORMAT` for the layout.

### 2. A Screen Without SA_DisplayID

```c fragment
/* WRONG: excerpt. Succeeds with an 8-bit screen in a PAL mode */
s = IIntuition->OpenScreenTags(NULL, SA_Width, 1280, SA_Height, 800,
                               SA_Depth, 24, TAG_DONE);

/* RIGHT */
s = IIntuition->OpenScreenTags(NULL, SA_LikeWorkbench, TRUE, TAG_DONE);
```

### 3. A Display ID as a Constant

**Wrong**: `SA_DisplayID, 0x500B1300`, or only the ID in the settings file.

**Why it fails**: the number is valid for one card and one configuration. In the list above the numbers do not follow the sizes: 800 × 600 has 0x5000…, 640 × 480 has 0x5001…. Another monitor gives another list `[Inferred]`.

**Right**: store width, height and depth as well. At start, check the ID with `ModeNotAvailable()` and compare its size; otherwise search again.

### 4. Assuming a Size

**Wrong**: computing with `SA_Width` from the request.

**Right**: `screen->Width` and `screen->Height` after opening. A screen can be larger than the display; then the user has to scroll.

### 5. Changing the Mode for a Game

**Wrong**: a mode with 640 × 480, because the hardware is slow at more.

**Why it is doubtful**: a flat panel scales with blur, and a mode change takes a visible moment.

**Better**: keep the desktop's mode, render small, and scale with `CompositeTags()`.

## Compared with 3.x and Linux

**Full equivalents**: the functions of the database, `BestModeID()`, `OpenScreenTags()` with its tags, and the requester.

**Not equivalent**:

- `ViewPort`, `MakeVPort()` and copper lists do not describe the display of a card.
- Overscan, `DIPF_IS_PAL` and the pixel clock of the chipset mean nothing for board modes.
- Modes are added by icon tool types, not by a new `MonitorSpec`.

**For Picasso96 programmers**: `p96BestModeIDTagList()`, `p96GetModeIDAttr()` and `p96AllocModeListTagList()` are still in the SDK. The functions of graphics.library shown here do the same without a second library.

**For Linux programmers**: a screen is not an output with a mode of its own, but one of several full desktops on the same display, and each may have another mode. There is no equivalent to several outputs per card or to a change event when a monitor is plugged in `[Inferred: only monitor 0 is supported, and the tool types are read at start]`.

## What Is Not Known

- The exact effect of the values of `DDCMODE`.
- What an unscaled HAM or PAL screen shows on the monitor.
- Mode lists of RadeonHD and RadeonRX drivers with a real monitor; all values here come from an emulated card.

## References

- SDK 54.25: `graphics/displayinfo.h`, `graphics/modeid.h`, `graphics/monitor.h`, `intuition/screens.h`, `libraries/asl.h`
- AutoDocs: `graphics.doc` (`BestModeIDA`, `NextDisplayInfo`, `GetDisplayInfoData`, `ModeNotAvailable`, `GetMonitorDataTagList`), `intuition.doc/OpenScreenTagList`, `Picasso96API.doc`
- `ScreenModes.doc` 54.1, part of the system volume
- Guest runs: mode list, `BestModeID()`, screens, monitor data `[Live]`

## See Also

- [Graphics Stack](graphics_stack.md)
- [Bitmaps and RastPorts](bitmaps_and_rastports.md)
- [Compositing](compositing.md)
- [Graphics Drivers](graphics_drivers.md)
- [DOS Boot](../02_boot/dos_boot.md)
