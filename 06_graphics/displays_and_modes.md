[← Home](../README.md) · [Graphics](README.md)

# Displays and Modes — Display IDs, Screens, DDC, Monitor Files

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE (graphics.library 54.x, intuition.library 54.x); the mode lists are those of emulated cards

## Overview

A **display mode** says how the picture on the monitor is built: how many pixels wide and high, how many colors, how many times per second. AmigaOS keeps all modes that card and monitor can show in the *display database* of graphics.library, and gives each a number, the **display ID**. A program that opens a screen of its own picks a mode from this database; the user picks the mode of the Workbench in the ScreenMode preferences.

A **screen** in AmigaOS is a complete desktop with its own size, mode and colors. Several can be open at a time, one in front of the other. Most programs open their windows on the Workbench screen and need nothing from this page. You need it for a game, a video player or any program with a screen of its own, and when a monitor does not get the mode it should. How bitmaps store their colors is explained in [Bitmaps and RastPorts](bitmaps_and_rastports.md).

The database was designed in 1990 for the custom chips, where mode 0 is the low resolution of the chipset. OS 4 kept the interface, put the modes of the graphics card into it, and left the old numbers as aliases. This has two consequences that catch almost every newcomer:

- Ask for the best mode with 32 bits, `BestModeID(…, BIDTAG_MinDepth, 32, TAG_DONE)`, and the answer is `INVALID_ID`: no such mode. Ask for 24, and you get "1280x800 ARGB32". The system counts bits of color, not bits of a pixel, and **the maximum is 24**.
- `OpenScreenTags()` with a depth of 24 and no mode succeeds, with a screen of 640 × 480 pixels and **8 bits**. A program that writes true colors into it shows garbage, and no error code says why.[^opening]

So a program has to name what it wants, and check what it got.

---

## Basic Use: Open a Screen

The short way takes the user's own mode, which is known to work on this monitor:

```c fragment
struct Screen *scr = IIntuition->OpenScreenTags(NULL,
    SA_LikeWorkbench, TRUE,             /* mode, size and colors of the desktop */
    SA_Title,         "My screen",
    TAG_DONE);
```

If you need a certain size, ask the database first, with size **and** depth, and pass on the ID:

```c fragment
uint32 id = IGraphics->BestModeID(
    BIDTAG_NominalWidth,  1024,
    BIDTAG_NominalHeight, 768,
    BIDTAG_MinDepth,      24,           /* never 32 */
    TAG_DONE);
if (id != INVALID_ID)
    scr = IIntuition->OpenScreenTags(NULL, SA_DisplayID, id, TAG_DONE);
```

Close it with `CloseScreen()`, after all windows on it.

---

## The Display Database

Each mode has a 32-bit **display ID**. `NextDisplayInfo()` walks through all of them, `GetDisplayInfoData()` returns facts about one. The list itself is put together at start-up from three sources: what the monitor says about itself, what the card can do, and what the user has written into a monitor file.[^sources]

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

The database is longer than you would expect. On the X5000 it had 105 IDs, and only a third of them are modes of the card:[^idlist]

| Group | Count | Example |
|---|---|---|
| Classic IDs, default and PAL monitor | 68 | 0x00029000, `PAL:640x480 HighRes` |
| Boot mode | 1 | 0x000F9024, `BootVGA:Productivity`, reported as not available |
| Modes of the card, 12 sizes in 3 formats | 36 | 0x500B1300, `Board 0:1280x800 ARGB32` |

The three formats were CLUT with depth 8, RGB16 with depth 16 and ARGB32 with depth 24. The sizes ranged from 640 × 480 to 2048 × 1152.

Do not expect the same list elsewhere, because count, sizes and formats belong to the driver. An emulated Pegasos II and an emulated Sam460ex had 83 IDs each, 15 of them for the card. The SM502 of the Sam460ex offered depths 8 and 16 only, and the 24-bit modes of the Pegasos II were RGB24, with 3 bytes per pixel.

### Classic IDs: Aliases of the Old PAL Modes

`0x00029000` means PAL high resolution, 640 × 256, on a classic Amiga. Here its name is `PAL:640x480 HighRes`, and its nominal size is 640 × 480. Some of the old IDs are mapped to a mode of the card like this. Others, such as HAM (0x00000800) and Extra Half-Brite (0x00000080), report their old sizes and have no name.

A screen with ID 0x00021800 (HAM) can even be opened. Its bitmap is planar, with `BMA_PIXELFORMAT` 0. What it shows on the monitor was not checked.

Test `DIPF_IS_RTG` (0x80000000) in `PropertyFlags` to leave out the old group, and `ModeNotAvailable()` to leave out the boot mode.

### Querying a Mode: Size, Depth, Format, Refresh Rate

```c sdk=graphics/displayinfo.h
#define DIPF_IS_HWCOMPOSITE       0x00400000 /* can support hardware
#define DIPF_IS_PREFERREDMODE     0x00800000 /* preferred/native resolution of
#define DIPF_IS_RTG               0x80000000 /* mode is RTG and does not
```

The facts about a mode are spread over several structures. This is where to look, and what came back:[^structures]

| Question | Where | Observed |
|---|---|---|
| Is it usable? | `ModeNotAvailable(id)`, 0 is good | 0xFFFFFFFF for an unknown ID |
| Which size? | `DimensionInfo.Nominal`, a rectangle: width is `MaxX - MinX + 1` | |
| How big may a screen be? | `MaxRasterWidth`, `MaxRasterHeight` | card modes: 4032 × 4096 with 32 bits, 4096 × 4096 otherwise |
| Which depth? | `MaxDepth` | 8, 16, 24 |
| Which pixel format? | `DisplayInfo.PixelFormat`, from [V54](../00_overview/os_versions.md#milestones-for-developers) | 6, `PIXF_A8R8G8B8` |
| Native resolution of the monitor? | `DIPF_IS_PREFERREDMODE` | only on the three modes with 1280 × 800 |
| Hardware compositing? | `DIPF_IS_HWCOMPOSITE` | on 16 and 24 bits, not on 8 |
| Refresh rate? | `MonitorInfo` (`DTAG_MNTR`): `TotalRows` × `TotalColorClocks` × 280 ns is the time of one frame | 828 × 57 for 1280 × 800: about 76 Hz; 525 × 113 for 640 × 480: about 60 Hz |
| Name? | `NameInfo.Name` | empty for part of the old IDs |

The refresh rate is the weak spot. The fields `HorTotal` and `PixelClock` of `DisplayInfo` are documented from V54.254 and were 0 in 54.226, so only the calculation from `MonitorInfo` is left. It is rounded, because `TotalColorClocks` counts whole units of 280 ns. It can also be plain wrong: for the 1280 × 800 mode it gives 76 Hz, while the emulated card delivered a vertical blank every 16.7 ms, thus 60 Hz ([Window to Screen](window_to_screen.md)). If the rate matters, measure the interval of `WaitTOF()`, the call that waits for the next vertical blank, the pause of the monitor between two pictures.[^refresh]

Structures can grow. The return value of `GetDisplayInfoData()` is the number of bytes written; a program compiled with a newer header must not use fields beyond it.

---

## Choosing a Mode

| Way | For |
|---|---|
| `SA_LikeWorkbench, TRUE` | "the same as the desktop": the safest, but only an attempt with fallbacks; check the result |
| `BestModeID()` | a size and minimum depth are known |
| Requester, `ASL_ScreenModeRequest` of asl.library | the user decides; remember the choice |

`BestModeID()` always tries to be helpful, and that is the problem with it. Compare what was asked with what came back:[^bestmode]

| Request | Result |
|---|---|
| 1280 × 800, minimum depth 24 | 1280 × 800 ARGB32 |
| 1280 × 800, minimum depth **32** | `INVALID_ID` |
| 1280 × 800, no depth | 1280 × 800 **CLUT8** |
| 900 × 700, minimum depth 16 | 1024 × 768 RGB16 |
| 320 × 240, minimum depth 24 | 640 × 480 ARGB32 |
| minimum depth 24, no size | 640 × 480 ARGB32 |
| 320 × 256, no depth | 0x00021000, `PAL:640x480 LowRes` |

Always give the size **and** `BIDTAG_MinDepth`. Without a depth the smallest one wins, and small sizes can lead into the PAL group. Without a size the function assumes 640 × 200. Ask for 24 bits first, then for 15: on the emulated Sam460ex, 24 gave `INVALID_ID`, and 15 gave an RGB16 mode.

The size is not a minimum, either. `BestModeID()` compares the aspect ratio first and the size second: the nominal size sets the ratio, and the desired size, which defaults to the nominal one, decides between modes of the same ratio. If you need "at least this size" exactly, scan the database yourself, as the example below does.

### Letting the User Choose: the Screen Mode Requester

asl.library has a requester that lists the modes and returns the user's choice. `-lauto` opens the library; `IAsl` comes from `<proto/asl.h>`:

```c fragment
uint32 id = INVALID_ID;
struct ScreenModeRequester *req = IAsl->AllocAslRequestTags(ASL_ScreenModeRequest,
    ASLSM_TitleText,        "Screen mode for the game",
    ASLSM_InitialDisplayID, saved_id,           /* the last choice, or INVALID_ID */
    ASLSM_PropertyFlags,    DIPF_IS_RTG,        /* only modes of a graphics card ... */
    ASLSM_PropertyMask,     DIPF_IS_RTG,        /* ... judged by this flag alone */
    ASLSM_MinWidth,  640,
    ASLSM_MinHeight, 480,
    TAG_DONE);
if (req != NULL) {
    if (IAsl->AslRequestTags(req, TAG_DONE))    /* FALSE: canceled, or an error */
        id = req->sm_DisplayID;
    IAsl->FreeAslRequest(req);
}
```

The requester returns an ID and, in `sm_DisplayWidth`, `sm_DisplayHeight` and `sm_DisplayDepth`, what the user saw. Treat the ID like any other: open the screen with `SA_DisplayID` and check what you got. The tags and fields are those of `libraries/asl.h`; the fragment was not run, and how the requester presents the 24-bit modes was not looked at.[^asl]

Put together, a robust choice looks like this:

```mermaid
flowchart TD
    Q{"Is a certain size needed?"}
    Q -- no --> LW["SA_LikeWorkbench, TRUE"]
    Q -- "the user decides" --> RQ["Screen mode requester<br/>of asl.library"]
    Q -- yes --> B24["BestModeID() with size<br/>and BIDTAG_MinDepth 24"]
    B24 --> I1{"INVALID_ID?"}
    I1 -- yes --> B15["BestModeID() with size<br/>and BIDTAG_MinDepth 15"]
    B15 --> I2{"INVALID_ID?"}
    I2 -- yes --> CL["CLUT mode, or no screen"]
    I1 -- no --> OPEN["OpenScreenTags()<br/>with SA_DisplayID"]
    I2 -- no --> OPEN
    RQ --> OPEN
    LW --> OPEN2["OpenScreenTags()"]
    OPEN --> CHK["Check the result:<br/>Width and Height of the screen,<br/>BMA_PIXELFORMAT of its bitmap"]
    OPEN2 --> CHK
```

*No branch asks for 32, and every branch ends in the check.*

---

## Opening a Screen: Which Tags Decide

The same call with different tags opens very different screens:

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

For the modes of the card **the mode decides the depth**; `SA_Depth` is only a wish. After opening, ask the bitmap: `GetBitMapAttr(screen->RastPort.BitMap, BMA_PIXELFORMAT)`.

Compositing is another thing to check. The custom screen opened by mode ID reported `SA_Compositing` 0, the one like the Workbench 1. According to the autodoc the user's preferences decide when the tag is missing.[^opening] A program that wants transparent windows on its own screen must ask for it; see [Compositing](compositing.md).

A game or player must ask for the opposite. `SA_LikeWorkbench` alone gave a composited screen here, and on a composited screen a window shows only every second picture of a 60 Hz mode, at the price of one more bitmap of screen size in video memory ([Window to Screen](window_to_screen.md#why-this-gives-30-updates-per-second)). Add `SA_Compositing, FALSE`.

---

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

```text
monitor QEMU Monitor, 30000-160000 Hz lines, 50-125 Hz frames, 5 tags
mode 0x50021300, screen 1024 x 768, depth 24, format 6
```

`SA_Behind` keeps the test invisible; a real program leaves it out. If no mode is big enough, the function returns the native mode, and the program has to scale its picture or scroll.

On the emulated Sam460ex and on the emulated Classic with AGA the program prints that there is no direct color mode. For these machines you need a second search with 15 or 16 bits, or CLUT.[^example]

---

## The Monitor: DDC

The driver asks the monitor for its description through two lines of the video cable, the Display Data Channel (DDC). What comes back is the EDID block (Extended Display Identification Data), and `GetMonitorDataTags(board, monitor, …)`, from V54, returns its content. The emulator's monitor introduces itself like this:[^ddc]

| Tag | Value |
|---|---|
| `GMD_VendorID`, `GMD_Product` | `RHT`, `QEMU Monitor` |
| `GMD_HSyncMin`, `GMD_HSyncMax` | 30000 to 160000 Hz |
| `GMD_VSyncMin`, `GMD_VSyncMax` | 50 to 125 Hz |
| `GMD_DotClockMax` | 250000000 Hz |
| `GMD_DisplayWidth`, `GMD_DisplayHeight` | 32 × 20 cm |
| `GMD_EDIDVersion`, `GMD_EDIDRevision` | 1, 4 |

The function returns the number of tags it could process, or −1 for a board or monitor that does not exist. Variables of missing tags keep their value, so initialize them. Only monitor 0 exists: one display per board.

With the width in pixels and centimeters you can compute the resolution in dots per inch. The values are whole centimeters, and some devices give wrong ones, so offer a setting.

A monitor behind an old switch, or an old monitor, may send nothing. Then only the monitor file counts.

---

## Monitor Files in DEVS:Monitors

A monitor file in `DEVS:Monitors` holds the user's settings for a card and its monitor. It looks like a driver and is none. It is a small program with an icon, and the tool types of the icon are the configuration; files for different cards had the same size. `LoadMonDrvs` in the Startup-Sequence starts it, see [DOS Boot](../02_boot/dos_boot.md).[^tooltypes]

| Tool type | Meaning | Default |
|---|---|---|
| `BOARDTYPE` | which card driver to use; overrides the file name | file name |
| `BOARDNAME` | present in the installed icon; graphics.library 54.226 and 54.248 do not contain the word, so it should have no effect there | |
| `HSYNCMIN`, `HSYNCMAX` | range of the line frequency in Hz | 31500, 38000 |
| `VSYNCMIN`, `VSYNCMAX` | range of the frame rate in Hz | 60, 75 |
| `MODE=1280x1024@60` | defines a mode | |
| `DDCMODE` | use of the monitor's own data. Accepted words in the library: `YES`, `1`, `ON`, `TRUE`, `ALL`; `PREFERRED`; `60HZ`, `SIXTYHERTZ` | |
| `SETTINGSFILE` | binary mode file of the old Picasso96Mode | |
| `INTERRUPT`, `NOINTERRUPT`, `CMPLENGTH`, `DISABLEFAKENATIVE` | seen in the icon or in the library, not described in `ScreenModes.doc` | |

`MODE` takes more forms. `MODE=1280x1024x8,16@60` limits the depths. Behind the rate `i` means interlace, `d` double scan, and `r` reduced blanking, for 60 Hz only; `+hsync` or `-vsync` set the polarity.

With a monitor that answers over DDC you may need none of this. On the X5000 all `MODE` and frequency lines were in parentheses, which disables them, and `DDCMODE=All` was active, so the mode list was made without a line in the icon. What each value of `DDCMODE` does is not documented. The words suggest all modes of the monitor, only its preferred one, or only those with 60 Hz; that is a guess from the names.

The system's own `ScreenModes.doc` adds some rules:

- The tool types are read once, at start. A change needs a reboot.
- A mode outside the frequency range is rejected, one outside the card's abilities is changed or rejected.
- Never keep a backup of an icon in `DEVS:Monitors`. With the same `BOARDTYPE` it is random which one is read first. Use `SYS:Storage/Monitors`.
- For a flat panel use its native resolution.

---

## When to Open a Screen of Your Own

| Situation | Choice |
|---|---|
| Ordinary application | windows on the Workbench screen or another public screen; no mode needed |
| Full-screen game or video | own screen with `SA_LikeWorkbench` **and `SA_Compositing`, FALSE**, a borderless backdrop window over it, picture scaled with `CompositeTags()`: [Full Screen and Frame Loop](fullscreen_and_frame_loop.md#the-recipe-for-full-screen) |
| Exact pixel size required, for example for a video grab | own screen with a mode from the database, size checked after opening |
| Old program with a palette of 256 colors | own screen with a CLUT8 mode |
| Lower resolution to gain speed | do not; render small and scale, see [below](#5-changing-the-mode-for-a-game) |

---

## Best Practices

1. Start with `SA_LikeWorkbench`, and offer a ScreenMode requester for other wishes.
2. Pass size **and** `BIDTAG_MinDepth` to `BestModeID()`, 24 first, then 15.
3. Always give `SA_DisplayID` or `SA_LikeWorkbench`.
4. After opening, read size and pixel format from the screen.
5. Save width, height and depth in your settings, not only the ID, and check the ID at every start.
6. Say with `SA_Compositing` what you need if your program depends on it.
7. Measure `WaitTOF()` when the refresh rate matters.
8. For a game or player add `SA_Compositing, FALSE` and follow [Full Screen and Frame Loop](fullscreen_and_frame_loop.md).

---

## Pitfalls and Antipatterns

### 1. Asking for Depth 32

```c fragment
/* Wrong: INVALID_ID, because no mode is deeper than 24. */
id = IGraphics->BestModeID(BIDTAG_NominalWidth, 1280, BIDTAG_NominalHeight, 800,
                           BIDTAG_MinDepth, 32, TAG_DONE);
```

```c fragment
/* Right. */
id = IGraphics->BestModeID(BIDTAG_NominalWidth, 1280, BIDTAG_NominalHeight, 800,
                           BIDTAG_MinDepth, 24, TAG_DONE);
```

`BIDTAG_MinDepth, 32` finds nothing, and `if (dims.MaxDepth == 32)` is never true. The greatest depth is 24, also with 32 bits per pixel. Ask for 24, and for `BMA_BITSPERPIXEL` or `BMA_PIXELFORMAT` if you need the layout.

### 2. A Screen Without SA_DisplayID

```c fragment
/* Wrong: succeeds with an 8-bit screen in a PAL mode. */
s = IIntuition->OpenScreenTags(NULL, SA_Width, 1280, SA_Height, 800,
                               SA_Depth, 24, TAG_DONE);
```

```c fragment
/* Right. */
s = IIntuition->OpenScreenTags(NULL, SA_LikeWorkbench, TRUE, TAG_DONE);
```

### 3. A Display ID as a Constant

`SA_DisplayID, 0x500B1300` in the source, or only the ID in the settings file, works on the author's machine. The number is valid for one card and one configuration. It does not even follow the sizes: 800 × 600 had 0x5000…, 640 × 480 had 0x5001…. Expect another list with another monitor.

Store width, height and depth as well. At start, check the ID with `ModeNotAvailable()` and compare its size; otherwise search again:

```c fragment
/* saved_id, saved_width and saved_height come from the settings file. */
struct DimensionInfo dims;
if (IGraphics->ModeNotAvailable(saved_id) != 0 ||
    !IGraphics->GetDisplayInfoData(NULL, &dims, sizeof(dims), DTAG_DIMS, saved_id) ||
    dims.Nominal.MaxX - dims.Nominal.MinX + 1 != saved_width ||
    dims.Nominal.MaxY - dims.Nominal.MinY + 1 != saved_height)
    saved_id = find_mode(saved_width, saved_height);     /* from the example above */
```

### 4. Assuming a Size

Compute with `screen->Width` and `screen->Height` after opening, not with `SA_Width` from the request. A screen can be larger than the display; then the user has to scroll.

### 5. Changing the Mode for a Game

Switching to 640 × 480 because the hardware is slow at more is a doubtful bargain: a flat panel scales with blur, and a mode change takes a visible moment. Keep the desktop's mode, render small, and scale with `CompositeTags()`.

---

## Compared with AmigaOS 3.x

The functions of the database, `BestModeID()`, `OpenScreenTags()` with its tags and the requester work as you know them. What lies below does not. `ViewPort`, `MakeVPort()` and copper lists do not describe the display of a card. Overscan, `DIPF_IS_PAL` and the pixel clock of the chipset mean nothing for board modes. New modes are added by icon tool types, not by a new `MonitorSpec`.

If you used Picasso96, `p96BestModeIDTagList()`, `p96GetModeIDAttr()` and `p96AllocModeListTagList()` are still in the SDK. The functions of graphics.library shown here do the same without a second library.

---

## Compared with Other Systems

| AmigaOS 4 | Linux | Windows | macOS |
|---|---|---|---|
| Display ID | mode of a connector (KMS, RandR) | `DEVMODE` | `CGDisplayMode` |
| `NextDisplayInfo()` | `drmModeGetConnector()`, `xrandr` | `EnumDisplaySettings()` | `CGDisplayCopyAllDisplayModes()` |
| `GetMonitorDataTags()` | EDID in sysfs | EDID through WMI | vendor, model and serial number of the display |
| Screen | workspace | virtual desktop | space |
| `SA_DisplayID` | mode switch of the whole output | `ChangeDisplaySettings()` | `CGDisplaySetDisplayMode()` |

The comparison of screens with workspaces ends where modes begin. On Linux, an output has a mode, and desktops are spread over outputs.[^others] Here a screen is one of several full desktops on the same display, and each may have another mode. There is no equivalent to several outputs per card. Nor does there seem to be a change event when a monitor is plugged in, since the tool types are read only at start.[^linux]

---

## FAQ

**The mode I want is not in the list. What can I do?** Look at what the monitor reports ([The Monitor: DDC](#the-monitor-ddc)). If that is empty or wrong, add a `MODE` line to the monitor file and restart.

**Can I use two monitors?** Not on one card: `GetMonitorDataTags()` knows only monitor 0.

**Does a monitor file install a driver?** No. The driver is a Kickstart module, see [Graphics Drivers](graphics_drivers.md#start-up).

---

## What Is Not Known

- The exact effect of the values of `DDCMODE`.
- What an unscaled HAM or PAL screen shows on the monitor.
- Mode lists of RadeonHD and RadeonRX drivers with a real monitor; all values here come from an emulated card.

---

## References

- SDK 54.25: `graphics/displayinfo.h`, `graphics/modeid.h`, `graphics/monitor.h`, `intuition/screens.h`, `libraries/asl.h`
- AutoDocs: `graphics.doc` (`BestModeIDA`, `NextDisplayInfo`, `GetDisplayInfoData`, `ModeNotAvailable`, `GetMonitorDataTagList`), `intuition.doc/OpenScreen`, `Picasso96API.doc`
- `ScreenModes.doc` 54.1, part of the system volume

## See Also

- [Graphics Stack](graphics_stack.md)
- [Bitmaps and RastPorts](bitmaps_and_rastports.md)
- [Compositing](compositing.md)
- [Full Screen and Frame Loop](fullscreen_and_frame_loop.md) — the screen of a game or player, with its window and its loop
- [Graphics Drivers](graphics_drivers.md)
- [DOS Boot](../02_boot/dos_boot.md)

[^opening]: Tried on the emulated X5000 with graphics.library 54.226, intuition.library 54.26, an emulated Radeon 9000 and the emulator's monitor, one screen for each row of the table under "Opening a Screen". The rule for a missing `SA_Compositing` and the remark that `SA_LikeWorkbench` is only an attempt are in `intuition.doc/OpenScreen`.
[^sources]: DDC: `graphics.doc/GetMonitorDataTagList`. Monitor files: `ScreenModes.doc` of the system. That the card driver contributes the limits is our conclusion from the values that the modes report.
[^idlist]: Complete walk with `NextDisplayInfo()` on the emulated machines.
[^structures]: Read with `GetDisplayInfoData()` for every ID; layout and flags from `graphics/displayinfo.h`.
[^refresh]: Unit of `TotalColorClocks`: `graphics/displayinfo.h`. The interval of the vertical blank was measured on a screen like the Workbench on the emulated card; the timing that the driver programs was not examined.
[^asl]: `libraries/asl.h` for the request type, the tags with their comments and `struct ScreenModeRequester`; `asl.doc` (`AllocAslRequest`, `AslRequest`).
[^bestmode]: Calls tried on the emulated X5000. Order of comparison and default size: `graphics.doc/BestModeIDA`.
[^example]: Output from the emulated X5000.
[^ddc]: Read on the emulated X5000. One monitor per board: `graphics.doc/GetMonitorDataTagList`.
[^tooltypes]: `ScreenModes.doc` 54.1, the tool types of the installed icon and the strings in graphics.library. That the mode list came from DDC alone is concluded from the icon and the list.
[^linux]: Our conclusion: only monitor 0 is supported, and `ScreenModes.doc` says that the tool types are read at start.
[^others]: Linux: manual page [drm-kms(7)](https://manpages.debian.org/testing/libdrm-dev/drm-kms.7.en.html), [`drm_sysfs.c`](https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/drm_sysfs.c) for the EDID file, [xrandr(1)](https://www.x.org/releases/current/doc/man/man1/xrandr.1.xhtml), [virtual desktops](https://specifications.freedesktop.org/wm-spec/latest/ar01s03.html). Windows: Microsoft, [`DEVMODE`](https://learn.microsoft.com/en-us/windows/win32/api/wingdi/ns-wingdi-devmodew), [`EnumDisplaySettings()`](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-enumdisplaysettingsw), [`ChangeDisplaySettings()`](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-changedisplaysettingsw), [`WmiMonitorDescriptorMethods`](https://learn.microsoft.com/en-us/windows/win32/wmicoreprov/wmimonitordescriptormethods), [virtual desktops](https://learn.microsoft.com/en-us/windows/win32/api/shobjidl_core/nn-shobjidl_core-ivirtualdesktopmanager). macOS: Apple, [`CGDisplayMode`](https://developer.apple.com/documentation/coregraphics/cgdisplaymode), [`CGDisplayVendorNumber()`](https://developer.apple.com/documentation/coregraphics/cgdisplayvendornumber(_:)), [spaces](https://support.apple.com/guide/mac-help/work-in-multiple-spaces-mh14112/mac).
