[← Home](../README.md) · [Graphics](README.md)

# Framebuffers and VRAM — Apertures, Byte Order, Bitmap Placement

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE (graphics.library 54.x, rtg.library 54.x)

## Overview

A graphics card has memory of its own, the **video memory** (VRAM). The picture on the monitor lies there, in an area called the **framebuffer**, and so do most bitmaps that programs draw with. The rest of the bitmaps are in the ordinary memory of the computer, here called system RAM. This article explains which bitmap goes where, when it moves, how a program reaches its pixels directly, and what lies between the processor and the memory of the card.

The place matters because of speed. The graphics processing unit (GPU) can draw only into VRAM, and the CPU reads VRAM slowly, across a bus. The same drawing call can therefore be done by the GPU for one bitmap and by the CPU for another. If you only draw into windows, the system takes care of this. You need this article when you allocate bitmaps, compute pixels yourself, or wonder why a program is slow. [Bitmaps and RastPorts](bitmaps_and_rastports.md) explains the bitmap itself. The sections on apertures and byte order at the end are for programmers of drivers and for the curious.

In AmigaOS 4 a bitmap is a handle with a **current** place. The graphics system picks the place at allocation, may change it when the bitmap is used, and pins it only while you hold a lock. AmigaOS 3.x worked differently before graphics cards came: a bitmap was memory at a fixed address, which the custom chips and the CPU shared.

The system never reports a poor place as an error. `AllocBitMapTags(200, 100, 32, ...)` can return an 8-bit bitmap in system memory: without a friend bitmap, a pixel format or a display ID, the depth of 32 is silently ignored. The same call with a friend gives a 32-bit bitmap in VRAM, and on a full card a 32-bit bitmap in system memory.[^measured]

The rules below were found by experiment with one card, a Radeon 9000 with 128 MiB, in an emulated X5000. The placement rules belong to the operating system, so we expect them on other cards too. Limits and formats are properties of the driver.

---

## Basic Use: Allocate, Lock, Write, Unlock

```c fragment
/* scr is a locked screen; the friend brings format and VRAM. */
struct BitMap *bm = IGraphics->AllocBitMapTags(200, 100, 32,
    BMATags_Friend,      scr->RastPort.BitMap,
    BMATags_Displayable, TRUE, TAG_DONE);
if (bm == NULL) return FALSE;

APTR base; uint32 bpr, fmt;
APTR lock = IGraphics->LockBitMapTags(bm,
    LBM_BaseAddress, &base,             /* address of the first pixel */
    LBM_BytesPerRow, &bpr,              /* distance from row to row */
    LBM_PixelFormat, &fmt, TAG_DONE);
if (lock != NULL) {
    if (fmt == PIXF_A8R8G8B8)
        *(uint32 *)((uint8 *)base + 5 * bpr + 10 * 4) = 0xFF204060;   /* x 10, y 5 */
    IGraphics->UnlockBitMap(lock);      /* from here on base is invalid */
}
```

For more than a few pixels, compute the picture in ordinary memory and upload it with one `WritePixelArray()`, as the [complete example](#example-a-gradient-written-correctly-into-any-format) does.

---

## Where a New Bitmap Goes

```mermaid
flowchart TD
    A["AllocBitMapTags()"] --> UP{"BMATags_UserPrivate?"}
    UP -- yes --> RAM["System RAM, forever"]
    UP -- no --> F{"Friend on a board<br/>or DisplayID?"}
    F -- no --> P{"PixelFormat given?"}
    P -- yes --> RAMF["System RAM,<br/>requested format"]
    P -- no --> CL["System RAM, 8-bit CLUT<br/>or planar"]
    F -- yes --> D{"Dimensions within<br/>the chip limit?"}
    D -- no --> RAMB["System RAM,<br/>board format"]
    D -- yes --> S{"Enough free VRAM?"}
    S -- no --> RAMB
    S -- yes --> V["VRAM"]
```

The diagram in words: without a friend, a format or a display ID you get the least useful kind of bitmap; with a friend on the card you get VRAM as long as there is room.

**The friend wins over the format.** With the screen as a friend, requests for RGBA, 16-bit, 8-bit, 24-bit and YUV formats all returned ARGB, the screen's format. The exception was `PIXF_ALPHA8`, which gave an 8-bit alpha bitmap in VRAM.[^placement]

Two tags promise more than they do. `BMATags_Displayable` alone does not mean VRAM; without a friend it changed only the row alignment. `BMATags_DisplayID` does give VRAM, but with the row length of the mode: 5,120 bytes per row for a bitmap 200 pixels wide on a 1280 pixel mode.

A bitmap can also be too large for the chip. With 32 bits per pixel, a width of 4032 was placed in VRAM and 4064 was not; a height of 4096 was, and 4097 was not. Beyond the limit you get system RAM, without an error.

Finally, never calculate `width * 4`. The row length is rounded up, and the step belongs to the driver. `GetBoardBytesPerRow()` returned multiples of 128 bytes for 8-, 16- and 32-bit formats, so 100 pixels of 32 bits take 512 bytes. A bitmap 200 pixels wide with 16 bits took 512 bytes per row here, 416 on an emulated Pegasos II and 448 on an emulated Sam460ex.

---

## Which Bitmap for Which Job

These recommendations follow from the placement rules above:[^jobs]

| Job | Allocate with | Reason |
|---|---|---|
| Image shown often, rarely changed | Friend + `BMATags_Displayable` | Lives in VRAM, GPU copies |
| Software rendering, every frame | `BMATags_UserPrivate`, or plain memory + `WritePixelArray()` | Cached reads and writes, one upload |
| Source for scaling or blending | Friend, or a supported format with `BMATags_Displayable` | Composition needs VRAM |
| Alpha mask | Friend + `PIXF_ALPHA8` | One byte per pixel, usable as a mask |
| Video frames (YUV) | `BMATags_PixelFormat, PIXF_YUV420P` and `BMATags_Displayable`, **no friend**, where the driver composites it: [YUV Sources](compositing.md#yuv-sources-video-frames) | Needs RadeonHD 2.1 or newer; refused by the Radeon 9000; with RadeonRX the code is there, but nothing was run |
| Icon or one-bit mask | Standard planar bitmap | `BltTemplate()` and friends |

---

## Migration and Eviction

A bitmap in system memory can move to VRAM later (*migration*), and one in VRAM can be moved out again when space is needed (*eviction*). A 32-bit displayable bitmap without a friend started in RAM. Used once as the source of a `BltBitMap()` to a VRAM bitmap of the same format, it was in VRAM and stayed there. With a different format the CPU converted, and the source stayed in RAM. As a source of `CompositeTags()`, every format that the chip supports was uploaded. `RectFill()` alone did not move a bitmap.

What happens on a full card depends on how badly the operation needs VRAM:[^eviction]

| Request | Result when VRAM is full |
|---|---|
| Allocate with a friend | The new bitmap is in system RAM; nothing is evicted |
| Blit from a RAM bitmap | Works, source stays in RAM; nothing is evicted |
| Show a screen (`ScreenToFront()`) | Other bitmaps are moved out of VRAM |
| `LockBitMapToBoardTags()` | Other bitmaps are moved out of VRAM |

Only the operations that **must** have VRAM cause eviction. The victims were older unlocked bitmaps, not the ones used a moment before. That fits a least-recently-used order, but the policy is not documented.

The victims need not be yours. In one run a single `LockBitMapToBoardTags()` on a full card pushed out 5.7 MiB that other programs had in VRAM before, and in another run two of nine window layers were found with their surface in system RAM.

```mermaid
stateDiagram-v2
    direction LR
    InRAM: in system RAM
    InVRAM: in VRAM
    LockedRAM: locked in RAM
    LockedVRAM: locked in VRAM
    Board: board lock, in VRAM
    Private: user private, never moves
    [*] --> InRAM: no friend, or card full
    [*] --> InVRAM: with friend
    [*] --> Private: BMATags_UserPrivate
    InRAM --> InVRAM: blit source, or shown
    InVRAM --> InRAM: evicted
    InRAM --> LockedRAM: LockBitMapTags()
    LockedRAM --> InRAM: UnlockBitMap()
    InVRAM --> LockedVRAM: LockBitMapTags()
    LockedVRAM --> InVRAM: UnlockBitMap()
    InRAM --> Board: LockBitMapToBoardTags()
    Board --> InVRAM: UnlockBitMapFromBoard()
```

The lock of a program leaves the bitmap where it is. Only the board lock for 3D drivers brings it into VRAM first, if it is not there already; `UnlockBitMapFromBoard()` ends that lock.

First come, first served has an unpleasant effect: the bitmaps that a program allocates last, often the ones it needs most, are the ones in system memory. An application with a large image cache should allocate its rendering target first.

All this describes the RTG core (retargetable graphics) with the ATIRadeon driver. RadeonHD.chip has "VRAM buffer management, including paging" of its own since version 0.53 and a least-recently-used policy since 2.9.[^radeonhd] How its paging and the core's migration work together was not tested.

---

## Locking

```c sdk=graphics/gfx.h
#define LBM_BaseAddress   (LBM_TagBase + 1)
#define LBM_BytesPerRow   (LBM_TagBase + 2)
#define LBM_PixelFormat   (LBM_TagBase + 3)
#define LBM_PlanarYUVInfo (LBM_TagBase + 4)
#define LBM_IsOnBoard     (LBM_TagBase + 5)
```

`LockBitMapTags()` gives a program the address of the pixels, and `UnlockBitMap()` ends the access. In between, a lock does five things: it waits for the blitter, prevents relocation, sets the [byte order](#byte-order) of the window through which the CPU sees the card, blocks screen switching, and raises the priority of the task. The last two affect everybody else on the machine, so a lock must be short. The autodoc gives about one second as the maximum.[^lock]

`LockBitMapToBoardTagList()` is a different function for 3D drivers. It pins the bitmap in VRAM, but does **not** wait for the blitter and does not prepare CPU access.

For a software renderer there is a type that needs no lock dance. A `BMATags_UserPrivate` bitmap never moves, so its address may be kept. From V54.233 on, `GetBitMapAttr()` returns it with `BMA_BASEADDRESS`, and the row length with `BMA_BYTESPERROW`. For older versions the autodocs disagree: the entry of `LockBitMapTagList()` offers the lock as the way to get address and row length, the one of `AllocBitMapTagList()` says that the lock should not be used on such a bitmap. Which of the two holds on an older version was not tested. A program that must run there avoids the question: allocate the pixels as plain memory with `AllocVecTags()`, where address and row length are your own, and upload with `WritePixelArray()`. The price for the fixed address: `CompositeTags()` cannot use the bitmap in hardware, neither as source nor as destination.

### Example: a Gradient, Written Correctly into Any Format

The program renders into system memory in one known format and lets the system convert and upload. It then checks the placement of the target. It links with `-lauto`.[^example]

```c
#include <proto/exec.h>
#include <proto/graphics.h>
#include <proto/intuition.h>
#include <graphics/gfx.h>
#include <graphics/rastport.h>
#include <stdio.h>

#define W 256
#define H 64

int main(void)
{
    int rc = 20;
    struct Screen *scr = IIntuition->LockPubScreen(NULL);
    if (scr == NULL) return rc;

    uint32 *pix = IExec->AllocVecTags(W * H * sizeof(uint32),
        AVT_Type, MEMF_PRIVATE, TAG_DONE);
    struct BitMap *bm = IGraphics->AllocBitMapTags(W, H, 32,
        BMATags_Friend, scr->RastPort.BitMap,
        BMATags_Displayable, TRUE, TAG_DONE);

    if (pix != NULL && bm != NULL) {
        struct RastPort rp;
        APTR base = NULL;
        uint32 bpr = 0, fmt = 0;
        BOOL board = FALSE;

        for (int y = 0; y < H; y++)
            for (int x = 0; x < W; x++)
                pix[y * W + x] = 0xFF000000u | (uint32)x << 16 | (uint32)(y * 4);

        IGraphics->InitRastPort(&rp);
        rp.BitMap = bm;
        /* Converts from ARGB to whatever format bm has. */
        IGraphics->WritePixelArray((uint8 *)pix, 0, 0, W * 4, PIXF_A8R8G8B8,
                                   &rp, 0, 0, W, H);

        APTR lock = IGraphics->LockBitMapTags(bm,
            LBM_BaseAddress, &base, LBM_BytesPerRow, &bpr,
            LBM_PixelFormat, &fmt, LBM_IsOnBoard, &board, TAG_DONE);
        if (lock != NULL) {
            /* Read one pixel only: every read crosses the bus. */
            uint32 raw = (fmt == PIXF_A8R8G8B8)
                ? *(volatile uint32 *)((uint8 *)base + 32 * bpr + 128 * 4) : 0;
            IGraphics->UnlockBitMap(lock);      /* before any output */
            printf("%s, format %lu, %lu bytes per row, pixel(128,32) = 0x%08lx\n",
                   board ? "VRAM" : "system RAM", fmt, bpr, raw);
            rc = 0;
        }
    }
    if (bm != NULL) {
        IGraphics->WaitBlit();          /* what the autodoc asks for; see the note below */
        IGraphics->FreeBitMap(bm);
    }
    IExec->FreeVec(pix);
    IIntuition->UnlockPubScreen(NULL, scr);
    return rc;
}
```

`WaitBlit()` before `FreeBitMap()` is what the autodoc asks for; for a bitmap on a card it does nothing. Here it does not matter, because the last operation was a lock, and a lock waits for the graphics chip. After a blit or a composite use the form in [Freeing a Bitmap That the GPU Still Reads](acceleration.md#freeing-a-bitmap-that-the-gpu-still-reads).

---

## Best Practices

1. Give every bitmap a friend, unless the CPU alone works on it.
2. Allocate the bitmaps you draw into first, caches last.
3. Compute pixels in system memory and upload once per frame.
4. Take address, row length and format from the lock, and forget them at the unlock.
5. Hold a lock for as short as possible: no output, no waiting, no graphics calls inside.
6. Do not read from VRAM in a loop.
7. Check `LBM_IsOnBoard` once for the bitmaps on which your speed depends.

---

## Pitfalls and Antipatterns

### Keeping the Address after Unlock

```c fragment
/* Wrong: base may point to another bitmap a moment later. */
APTR lock = IGraphics->LockBitMapTags(bm, LBM_BaseAddress, &base, TAG_DONE);
IGraphics->UnlockBitMap(lock);
memset(base, 0, size);
```

```c fragment
/* Right: write between lock and unlock. */
APTR lock = IGraphics->LockBitMapTags(bm, LBM_BaseAddress, &base,
                                      LBM_BytesPerRow, &bpr, TAG_DONE);
if (lock != NULL) {
    memset(base, 0, bpr * height);
    IGraphics->UnlockBitMap(lock);
}
```

The bitmap can move to system memory, and VRAM is writable for all programs. So the result is a damaged picture of another program and no exception.

### Printing or Drawing under a Lock

```c fragment
/* Wrong: the console window wants to draw while graphics are locked. */
lock = IGraphics->LockBitMapTags(bm, LBM_BytesPerRow, &bpr, TAG_DONE);
printf("%lu bytes per row\n", bpr);
IGraphics->UnlockBitMap(lock);
```

```c fragment
/* Right. */
lock = IGraphics->LockBitMapTags(bm, LBM_BytesPerRow, &bpr, TAG_DONE);
if (lock != NULL) IGraphics->UnlockBitMap(lock);
printf("%lu bytes per row\n", bpr);
```

`printf()` to a console window draws, drawing locks the target, and screen switching is disabled. Collect the data, unlock, then print. The autodoc says that graphics calls under a lock are possible but should be avoided.

### Trusting the Depth Argument

`AllocBitMapTags(w, h, 32, TAG_DONE)` gives 8 bits per pixel. State a friend, a format or a display ID, then verify with `GetBitMapAttr()`. For a `PIXF_ALPHA8` bitmap, `BMA_PIXELFORMAT` returned 1 (CLUT) while `LBM_PixelFormat` returned 21, so prefer the lock when the difference counts.

### Testing Success Instead of Placement

An allocation that fell back to system memory succeeds. The program is correct and very slow. In a renderer, check `LBM_IsOnBoard` once after allocation and tell the user, or reduce the size.

### Blending under a Lock

```c fragment
/* Wrong: every pixel is read back across the bus. */
for (x = 0; x < width; x++)
    row[x] = blend(row[x], color_of(x));       /* row lies in VRAM */
```

```c fragment
/* Right: the same loop on a buffer in system memory, then one upload. */
for (x = 0; x < width; x++)
    buf[x] = blend(buf[x], color_of(x));
IGraphics->WritePixelArray((uint8 *)buf, 0, 0, width * 4, PIXF_A8R8G8B8,
                           &rp, 0, y, width, 1);
```

Reads from VRAM are [not cached](#the-mapping-is-not-cached). In a real program the buffer holds the whole picture, and the upload happens once per frame.

---

## The Framebuffer: Bitmap of the Front Screen

A framebuffer is the part of VRAM that the display controller scans out. For AmigaOS 4 it is the bitmap of the front screen, nothing more. The display controller gets three facts: start offset, row length, pixel format. For a Workbench screen they can be read directly from the registers of the card:[^registers]

| Property of the Workbench screen | Value | Display register |
|---|---|---|
| Size | 1280 × 800, 32 bits | mode timing registers |
| Base address, CPU view | 0x80004000 | `CRTC_OFFSET` = 0x4000 |
| Bytes per row | 5,120 | `CRTC_PITCH` = 0xA0 (units of 8 pixels) |
| Format | `PIXF_A8R8G8B8` (6) | depth field of `CRTC_GEN_CNTL` |

Bringing another screen to the front moves its bitmap into VRAM if necessary and points the controller at it. A screen opened with `SA_Behind` had its bitmap in system memory. After `ScreenToFront()` it was in VRAM, and it stayed there after `ScreenToBack()`. So a screen in the background can cost no VRAM until it has been shown once.

---

## Apertures: How the CPU Sees VRAM

A PCI card exposes its resources through base address registers (BARs), and each BAR opens a window, the aperture. The Radeon 9000 has three:

<img src="assets/aperture_map.svg" width="980" alt="BAR 0 from 0x80000000 shows the video memory from offset 0: 16 KiB hardware cursor, the front screen bitmap at 0x80004000 or offset 0x4000, then other bitmaps up to 0x87C00000 or offset 124 MiB; BAR 2 at 0x88000000 shows 64 KiB of registers, and BAR 1 shows the first 256 bytes of the same registers in I/O space">

*Read it from the left: the addresses are what a program sees, the offsets on the right are the same addresses minus 0x80000000. Not to scale.*[^apertures]

BAR 0 is 128 MiB of prefetchable memory and shows the VRAM from offset 0. The first 16 KiB hold the hardware cursor, the front screen follows at 0x80004000. The card reports 124 MiB, up to 0x87C00000, which is offset 0x07C00000; the emulator keeps the last 4 MiB for itself, so a real card can differ. BAR 2 shows 64 KiB of display, 2D and 3D registers from 0x88000000 to 0x88010000, and BAR 1 the first 256 bytes of the same registers through I/O space.

Four address spaces meet here. A pointer that is correct in one is wrong in the next:

```mermaid
flowchart LR
    EA["Effective address<br/>0x80004000<br/>what a program uses"] -->|"CPU page tables"| PA["Physical address<br/>0xC_00004000<br/>36 bits"]
    PA -->|"PCIe outbound window"| BUS["PCI bus address<br/>0xE0004000<br/>value in the BAR"]
    BUS -->|"card aperture"| OFF["VRAM offset<br/>0x4000"]
    OFF -->|"memory controller base"| GPU["GPU address<br/>used in engine registers"]
```

On older AmigaOnes the effective address and the bus address of a card may be equal, and drivers have relied on that. On the X5000 they differ. For your own PCI code, read the address from the resource range and do not calculate it. [PCI Express on the X5000](../01_hardware/x5000/pcie.md#the-three-address-spaces) draws the address spaces side by side for both controllers.

### Aperture Size and VRAM Size Are Two Numbers

Nothing guarantees that the window is as large as the memory behind it:

| Case | Example | Consequence |
|---|---|---|
| Aperture ≥ VRAM | Radeon 9000, 128 MiB window, 124 MiB usable | Everything is CPU accessible |
| Aperture < VRAM | 1 GiB card with a 256 MiB window | graphics.library places bitmaps in the first part only |
| Aperture < VRAM | 2048 MiB behind a window of 256 MiB (emulated Polaris model) | The CPU sees one eighth; the rest is for the GPU only |
| VRAM in two PCI functions | some Radeon 9250 with 2 × 128 MiB | Only the first block is used |

<img src="assets/aperture_and_vram_size.svg" width="980" alt="Four bars in one scale: Radeon 9000 with 124 MiB, all visible to the CPU; Radeon 9250 with two blocks of 128 MiB, only the first in use; a 1 GiB card with 256 MiB visible and 768 MiB for the GPU only; a 2048 MiB card with 256 MiB visible and 1792 MiB for the GPU only">

*The bars share one scale. On the two larger cards most of the memory, 768 and 1792 MiB, is out of reach for the CPU.*[^sizes]

`GetBoardDataTags()` reports both numbers. `GBD_TotalMemory` is the CPU accessible memory for bitmaps, `GBD_InternalMemorySize` includes the rest. On the Radeon 9000 both are 126,960 KiB.

The invisible part is not wasted. 3D drivers place textures there, and drivers with their own memory manager move data in and out with the graphics processing unit (GPU). RadeonRX.chip 2.11 needs a working GPU copy for this and says in a log string that it cannot use GPU-only VRAM otherwise.

### The Mapping Is Not Cached

| Region | Attributes | Meaning |
|---|---|---|
| VRAM aperture | 0x86 | Cache inhibited, coherent, read and write for user mode |
| Registers | 0x8E | The same, plus guarded: no speculative or reordered access |
| Bitmap in system RAM | 0x80 | Cached, read and write |

The attributes look harmless and decide everything about speed.[^attributes] A write to PCI Express can be posted: the CPU sends it and continues. A read must wait for the answer of the card, one small transaction at a time, since no cache line can be fetched. We therefore expect **reading back from VRAM** to be the most common performance bug in ported software, though an emulator gives no timing to prove it. Compose in system memory and upload once, or keep everything on the GPU.

---

## Byte Order

The CPU stores the pixel 0x80112233 as bytes `80 11 22 33`. A little-endian display engine reads the same bytes as 0x33221180. There are two ways out, and AmigaOS 4 uses both.

The card can **swap in the aperture**: it reverses bytes while the CPU accesses VRAM. The program keeps its big-endian view, the chip its little-endian one. Or the bitmap has **a format with PC byte order**. `PIXF_R5G6B5PC`, `PIXF_B8G8R8A8` and others describe memory as the chip likes it, and the CPU must write bytes in that order.

With ATIRadeon.chip you can watch the first way at work. The register `SURFACE_CNTL` changes with each lock:[^swap]

| Locked bitmap format | `SURFACE_CNTL` | Swap |
|---|---|---|
| `PIXF_A8R8G8B8`, `PIXF_R8G8B8A8` | 0x00A00000 | 32-bit |
| `PIXF_R5G6B5`, `PIXF_R5G5B5` | 0x00500000 | 16-bit |
| `PIXF_CLUT`, `PIXF_ALPHA8`, `PIXF_R5G6B5PC`, `PIXF_A8B8G8R8`, `PIXF_B8G8R8A8` | 0 | none |

It is one register for the whole card. **The swap setting belongs to the card, not to the bitmap.** While a 32-bit bitmap is locked, the whole aperture swaps 32-bit words. If a program accesses a 16-bit bitmap at the same time through an old pointer, the bytes arrive in the wrong order. The lock is what makes the setting valid.

<img src="assets/aperture_byte_swap.svg" width="980" alt="Three panels. Without a swap the bytes 80 11 22 33 reach the video memory unchanged and the display engine reads 0x33221180. With the 32-bit swap they lie as 33 22 11 80 and the engine reads 0x80112233. With the 16-bit swap the bytes 11 06 lie as 06 11 and the engine reads 0x1106">

*Compare what the CPU writes with what the engine reads: only the swap that matches the pixel size gives the same number on both sides.*[^swapbytes]

Under a lock, the program itself sees none of this. For the color 0x80112233 it finds these bytes:

| Format | Bytes in memory order |
|---|---|
| `PIXF_A8R8G8B8` | 80 11 22 33 |
| `PIXF_A8B8G8R8` | 80 33 22 11 |
| `PIXF_R8G8B8A8` | 11 22 33 80 |
| `PIXF_B8G8R8A8` | 33 22 11 80 |
| `PIXF_R8G8B8` | 11 22 33 |
| `PIXF_R5G6B5` | 11 06 |
| `PIXF_R5G6B5PC` | 06 11 |
| `PIXF_R5G5B5` | 88 86 |

---

## Compared with AmigaOS 3.x

`MEMF_CHIP` has no relation to video memory. `BMF_DISPLAYABLE` is not a promise of a place. And 16-bit formats lose precision: 0xFF112233 written to a `PIXF_R5G6B5` bitmap reads back as 0xFF102031.

---

## Compared with Other Systems

| AmigaOS 4 | Linux | Windows | Vulkan |
|---|---|---|---|
| Bitmap with a changing place | GEM or TTM buffer object | WDDM allocation | image bound to device memory |
| Friend, `BMATags_UserPrivate` | placement flags of the driver | default and system pools of Direct3D 9 | choice of the memory type |
| Eviction from a full card | TTM eviction | video memory manager | often the operating system, unseen by the program |
| `LockBitMapTags()` | `mmap()` of the buffer object | `LockRect()` of a surface | `vkMapMemory()` |
| `BMATags_UserPrivate` + `WritePixelArray()` | shadow buffer and upload | system memory surface and `UpdateSurface()` | staging buffer |

The comparison ends at the control you have.[^others] There is no `mmap()` of a private buffer object, no explicit fence, and no choice of a memory domain beyond the tags of the allocation. The nearest equivalent to "map, write, unmap" is lock, write, unlock, but the lock is global to the graphics system, not to the buffer.

---

## FAQ

**How do I force a bitmap into VRAM?** Allocate it with a friend on the card while there is space. The board lock can force it, but it is meant for 3D drivers and throws out the bitmaps of others.

**How much VRAM is free?** `GetBoardDataTags()` with `GBD_FreeMemory`. The value changes with every window that opens.

**Why is a row longer than width × 4?** Rows are padded to what the chip needs, and each driver pads differently. Use `LBM_BytesPerRow`.

**Does the lock convert the pixels for me?** No. You get the format of the bitmap; only the byte order across the bus is set for you.

---

## References

- Hyperion forum, posts by Hans de Ruiter and Hans-Joerg Frieden, August 16–17, 2011: <https://forum-quelle.hyperion-entertainment.com/viewtopic.php?p=3028>
- SDK 54.25: `graphics/gfx.h`, `graphics/board.h`
- SDK autodocs: `graphics.doc` (`AllocBitMapTagList`, `LockBitMapTagList`, `LockBitMapToBoardTagList`, `GetBoardDataTagList`, `GetBitMapAttr`, `GetBoardBytesPerRow`)
- RadeonHD 2.22, Readme (from Enhancer Software 1.3 to 1.5; the X5000 disc has 0.65)
- x5000-emu, `docs/radeon.md` §3, `docs/os4-pcie.md` §6, `research/radeon-polaris`

## See Also

- [Graphics Stack](graphics_stack.md)
- [Acceleration](acceleration.md) — what the place of a bitmap means for speed
- [Compositing](compositing.md) — what windows cost in VRAM
- [Graphics Evolution](graphics_evolution.md) — why these rules look as they do
- [Memory](../03_exec/memory.md) — system memory types and attributes
- [Virtual Memory and Pager](../03_exec/virtual_memory_pager.md) — paging of system memory, unrelated to VRAM paging

[^measured]: Allocations tried on the emulated X5000 with a Radeon 9000 model, 128 MiB, graphics.library 54.226 and ATIRadeon.chip 53.29. Measured values without another source in this article come from that system.
[^registers]: `LockBitMapTags()` for the left column, register reads for the right one.
[^apertures]: Resource ranges of the card and the register `CONFIG_MEMSIZE`, read on the emulated X5000 with exec 53.89; use of the first 16 KiB from the disassembly of ATIRadeon.chip 53.29, x5000-emu, `docs/radeon.md` §3. The address spaces below: BAR values read on the same system, and the X5000 kernel 53.89, x5000-emu, `docs/os4-pcie.md` §6.5–6.6.
[^sizes]: The 1 GiB card and the Radeon 9250 are described in the Hyperion forum, see References. The Radeon 9000 and the 2048 MiB card are emulated models. The two tags: `graphics.doc/GetBoardDataTagList`. RadeonRX: strings of the driver.
[^attributes]: Low byte of `GetMemoryAttrs()`. The cost of reads is concluded from these attributes and from the way PCI Express transactions work.
[^swap]: Register read while a bitmap of each format was locked, ATIRadeon.chip 53.29.
[^swapbytes]: Swap modes as measured in the table above. The bytes in video memory after a swap were not read back; they follow from the swap.
[^placement]: One allocation for each branch of the diagram, format and size, then `LockBitMapTags()` with `LBM_IsOnBoard`.
[^eviction]: Observed by filling the card and then checking the place of every bitmap. The order of the victims is concluded from which bitmaps moved. Board lock: `graphics.doc/LockBitMapToBoardTagList`.
[^radeonhd]: RadeonHD 2.22, Readme.
[^lock]: `graphics.doc/LockBitMapTagList`, and register reads for the byte order. The wait for the blitter is not in that entry; it follows from the entry of `LockBitMapToBoardTagList()`, which names its absence as the difference. `UserPrivate`: `graphics.doc` (`GetBitMapAttr`, `LockBitMapTagList`, `AllocBitMapTagList`); the refusal by `CompositeTags()` was measured.
[^example]: Run on the emulated X5000.
[^jobs]: Our conclusion; the limits for YUV and the Radeon 9000 are measured, the RadeonHD version is from its Readme.
[^others]: Linux: [DRM memory management](https://docs.kernel.org/gpu/drm-mm.html), memory domains in [`amdgpu_drm.h`](https://github.com/torvalds/linux/blob/master/include/uapi/drm/amdgpu_drm.h), shadow planes in the [KMS helpers](https://docs.kernel.org/gpu/drm-kms-helpers.html). Windows: Microsoft, [video memory manager](https://learn.microsoft.com/en-us/windows-hardware/drivers/display/video-memory-management-and-gpu-scheduling), [`D3DPOOL`](https://learn.microsoft.com/en-us/windows/win32/direct3d9/d3dpool), [`LockRect()`](https://learn.microsoft.com/en-us/windows/win32/api/d3d9/nf-d3d9-idirect3dsurface9-lockrect), [`UpdateSurface()`](https://learn.microsoft.com/en-us/windows/win32/api/d3d9/nf-d3d9-idirect3ddevice9-updatesurface). Vulkan: Khronos, specification, [memory allocation](https://github.com/KhronosGroup/Vulkan-Docs/blob/main/chapters/memory.adoc), [paging of device memory](https://github.com/KhronosGroup/Vulkan-Docs/blob/main/appendices/VK_EXT_pageable_device_local_memory.adoc), and the [guide](https://github.com/KhronosGroup/Vulkan-Guide/blob/main/chapters/memory_allocation.adoc) for staging buffers.
