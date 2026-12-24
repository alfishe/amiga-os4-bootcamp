[← Home](../README.md) · [Graphics](README.md)

# Framebuffers and VRAM — Apertures, Byte Order, Bitmap Placement

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE (graphics.library 54.x, rtg.library 54.x)

## Overview

`AllocBitMapTags(200, 100, 32, ...)` can return an 8-bit bitmap in system memory. It is not an error: without a friend bitmap, a pixel format or a display ID, the depth of 32 is silently ignored [Live]. The same call with a friend gives a 32-bit bitmap in video memory (VRAM). With a full card it gives a 32-bit bitmap in system memory, again without an error.

A bitmap in AmigaOS 4 is a handle with a **current** place. The graphics system decides the place at allocation, may change it when the bitmap is used, and pins it only while you hold a lock. The cost of a drawing call depends on this place more than on the call itself: the graphics chip can draw only into VRAM, and the CPU reads VRAM slowly because the mapping is not cached.

This article explains what a framebuffer is on a PCI Express card, how the CPU sees it, how byte order is handled, and which rules decide where a bitmap lives.

Measurements are from an emulated X5000 with a Radeon 9000 model, 128 MiB, graphics.library 54.226, ATIRadeon.chip 53.29. The placement rules come from the operating system and are expected to hold on other cards; limits and formats are properties of the driver [Inferred].

---

## The Framebuffer Is an Ordinary Bitmap

A framebuffer is the part of VRAM that the display controller scans out. For AmigaOS 4 it is the bitmap of the front screen, nothing more. The display controller gets three facts: start offset, row length, pixel format.

| Property of the Workbench screen | Value | Display register |
|---|---|---|
| Size | 1280 × 800, 32 bits | mode timing registers |
| Base address, CPU view | 0x80004000 | `CRTC_OFFSET` = 0x4000 |
| Bytes per row | 5,120 | `CRTC_PITCH` = 0xA0 (units of 8 pixels) |
| Format | `PIXF_A8R8G8B8` (6) | depth field of `CRTC_GEN_CNTL` |

[Live: `LockBitMapTags()` and register reads]

Bringing another screen to the front moves its bitmap into VRAM if necessary and points the controller at it. A screen opened with `SA_Behind` had its bitmap in system memory. After `ScreenToFront()` it was in VRAM, and it stayed there after `ScreenToBack()` [Live]. So a screen in the background can cost no VRAM until it has been shown once.

---

## Apertures: How the CPU Sees VRAM

A PCI card exposes its resources through base address registers (BARs). The test card has three. BAR 0, 128 MiB and prefetchable, starts at 0x80000000 and shows the VRAM from offset 0. The first 16 KiB hold the hardware cursor, the front screen follows at 0x80004000. The emulated card reports 124 MiB of memory, up to 0x87C00000, which is offset 0x07C00000; the emulator keeps the last 4 MiB for itself, so a real card can differ. BAR 2 shows 64 KiB of display, 2D and 3D registers from 0x88000000 to 0x88010000, and BAR 1 shows the first 256 bytes of the same registers through I/O space:

<img src="assets/aperture_map.svg" width="980" alt="BAR 0 from 0x80000000 shows the video memory from offset 0: 16 KiB hardware cursor, the front screen bitmap at 0x80004000 or offset 0x4000, then other bitmaps up to 0x87C00000 or offset 124 MiB; BAR 2 at 0x88000000 shows 64 KiB of registers, and BAR 1 shows the first 256 bytes of the same registers in I/O space">

*Addresses of the emulated X5000 with the Radeon 9000 model, exec 53.89. The offsets on the right are the CPU addresses minus 0x80000000. Not to scale.*

[Live: resource ranges and `CONFIG_MEMSIZE`] [RE: ATIRadeon.chip 53.29, x5000-emu, `docs/radeon.md` §3]

Four address spaces meet here. A pointer that is correct in one is wrong in the next:

```mermaid
flowchart LR
    EA["Effective address<br/>0x80004000<br/>what a program uses"] -->|"CPU page tables"| PA["Physical address<br/>0xC_00004000<br/>36 bits"]
    PA -->|"PCIe outbound window"| BUS["PCI bus address<br/>0xE0004000<br/>value in the BAR"]
    BUS -->|"card aperture"| OFF["VRAM offset<br/>0x4000"]
    OFF -->|"memory controller base"| GPU["GPU address<br/>used in engine registers"]
```

[Live: BAR values] [RE: X5000 kernel 53.89, x5000-emu, `docs/os4-pcie.md` §6.5–6.6]

On older AmigaOnes the effective address and the bus address of a card may be equal, and drivers have relied on that. On the X5000 they differ. For your own PCI code, read the address from the resource range and do not calculate it. [PCI Express on the X5000](../01_hardware/pcie.md#the-three-address-spaces) draws the address spaces side by side for both controllers.

### Aperture size and VRAM size are two numbers

Three cases exist; the second has two examples:

| Case | Example | Consequence |
|---|---|---|
| Aperture ≥ VRAM | Radeon 9000, 128 MiB window, 124 MiB usable | Everything is CPU accessible |
| Aperture < VRAM | 1 GiB card with a 256 MiB window [Web 1] | graphics.library places bitmaps in the first part only |
| Aperture < VRAM | 2048 MiB behind a window of 256 MiB [Live, emulated Polaris model] | The CPU sees one eighth; the rest is for the GPU only |
| VRAM in two PCI functions | some Radeon 9250 with 2 × 128 MiB [Web 1] | Only the first block is used |

<img src="assets/aperture_and_vram_size.svg" width="980" alt="Four bars in one scale: Radeon 9000 with 124 MiB, all visible to the CPU; Radeon 9250 with two blocks of 128 MiB, only the first in use; a 1 GiB card with 256 MiB visible and 768 MiB for the GPU only; a 2048 MiB card with 256 MiB visible and 1792 MiB for the GPU only">

*Sizes from the table; 768 and 1792 MiB are the differences. The 9000 and the 2048 MiB card are emulated models [Live], the other two are described in [Web 1].*

`GetBoardDataTags()` reports both: `GBD_TotalMemory` is the CPU accessible memory for bitmaps, `GBD_InternalMemorySize` includes the rest [AutoDoc graphics.doc/GetBoardDataTagList]. On the test card both are 126,960 KiB [Live].

The invisible part is not wasted. 3D drivers place textures there, and drivers with their own memory manager move data in and out with the GPU. RadeonRX.chip 2.11 needs a working GPU copy for this and says in a log string that it cannot use GPU-only VRAM otherwise [RE: RadeonRX.chip 2.11, strings].

### The mapping is not cached

| Region | Attributes | Meaning |
|---|---|---|
| VRAM aperture | 0x86 | Cache inhibited, coherent, read and write for user mode |
| Registers | 0x8E | The same, plus guarded: no speculative or reordered access |
| Bitmap in system RAM | 0x80 | Cached, read and write |

[Live: `GetMemoryAttrs()`, low byte]

Reads are the expensive direction. A write to PCI Express can be posted: the CPU sends it and continues. A read must wait for the answer of the card, one small transaction at a time, since no cache line can be fetched. **Reading back from VRAM is the most common performance bug in ported software** [Inferred: from the attributes and the PCI Express transaction model; the emulator gives no usable timing]. Compose in system memory and upload once, or keep everything on the GPU.

---

## Byte Order

The CPU stores the pixel 0x80112233 as bytes `80 11 22 33`. A little-endian display engine reads the same bytes as 0x33221180. Two solutions exist, and AmigaOS 4 uses both:

1. **Swap in the aperture.** The card reverses bytes while the CPU accesses VRAM. The program keeps its big-endian view, the chip its little-endian one.
2. **Use a format with PC byte order.** `PIXF_R5G6B5PC`, `PIXF_B8G8R8A8` and others describe memory as the chip likes it. The CPU must then write bytes in that order.

With ATIRadeon.chip the first way is visible in the register `SURFACE_CNTL`, whose value changes with each lock:

| Locked bitmap format | `SURFACE_CNTL` | Swap |
|---|---|---|
| `PIXF_A8R8G8B8`, `PIXF_R8G8B8A8` | 0x00A00000 | 32-bit |
| `PIXF_R5G6B5`, `PIXF_R5G5B5` | 0x00500000 | 16-bit |
| `PIXF_CLUT`, `PIXF_ALPHA8`, `PIXF_R5G6B5PC`, `PIXF_A8B8G8R8`, `PIXF_B8G8R8A8` | 0 | none |

[Live: register read while the bitmap was locked, ATIRadeon.chip 53.29]

This has a consequence that is easy to miss: **the swap setting belongs to the card, not to the bitmap**. While a 32-bit bitmap is locked, the whole aperture swaps 32-bit words. If a program accesses a 16-bit bitmap at the same time through an old pointer, the bytes arrive in the wrong order. The lock is what makes the setting valid.

<img src="assets/aperture_byte_swap.svg" width="980" alt="Three panels. Without a swap the bytes 80 11 22 33 reach the video memory unchanged and the display engine reads 0x33221180. With the 32-bit swap they lie as 33 22 11 80 and the engine reads 0x80112233. With the 16-bit swap the bytes 11 06 lie as 06 11 and the engine reads 0x1106">

*Swap modes from the table above [Live: ATIRadeon.chip 53.29, emulated Radeon 9000]. The bytes in video memory after a swap were not read back; they follow from the swap [Inferred].*

The memory layout that a program sees under a lock, for the color 0x80112233:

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

[Live]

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

[Live: allocation tests]

Details that matter in practice:

- **The friend wins over the format.** With the screen as a friend, requests for RGBA, 16-bit, 8-bit, 24-bit and YUV formats all returned ARGB, the screen's format. The exception was `PIXF_ALPHA8`, which gave an 8-bit alpha bitmap in VRAM [Live].
- **`BMATags_Displayable` alone does not mean VRAM.** Without a friend it changed only the row alignment [Live].
- **`BMATags_DisplayID`** gives VRAM, but the row length of the mode: 5,120 bytes per row for a bitmap 200 pixels wide on a 1280 pixel mode [Live].
- **Large bitmaps**: with 32 bits per pixel, a width of 4032 was placed in VRAM and 4064 was not; a height of 4096 was placed in VRAM and 4097 was not [Live]. A bitmap beyond the limit is allocated in system RAM without an error.
- **Row length** is rounded up. `GetBoardBytesPerRow()` returned multiples of 128 bytes for 8-, 16- and 32-bit formats: 100 pixels of 32 bits take 512 bytes [Live]. The step belongs to the driver: a bitmap 200 pixels wide with 16 bits took 512 bytes per row here, 416 on an emulated Pegasos II and 448 on an emulated Sam460ex [Live]. Never calculate `width * 4`.

---

## Migration and Eviction

A bitmap in system memory can move to VRAM later. A 32-bit displayable bitmap without a friend started in RAM. Used once as the source of a `BltBitMap()` to a VRAM bitmap of the same format, it was in VRAM and stayed there. With a different format the CPU converted and the source stayed in RAM. As a source of `CompositeTags()`, every format that the chip supports was uploaded [Live]. `RectFill()` alone did not move a bitmap.

When VRAM is full, two behaviors appeared [Live]:

| Request | Result when VRAM is full |
|---|---|
| Allocate with a friend | The new bitmap is in system RAM; nothing is evicted |
| Blit from a RAM bitmap | Works, source stays in RAM; nothing is evicted |
| Show a screen (`ScreenToFront()`) | Other bitmaps are moved out of VRAM |
| `LockBitMapToBoardTags()` | Other bitmaps are moved out of VRAM |

Only the operations that **must** have VRAM cause eviction. In the test the victims were older unlocked bitmaps, not the ones used a moment before, which is consistent with a least-recently-used order; the exact policy is not documented [Inferred: from which bitmaps moved].

The victims need not belong to the program that causes the eviction. In one run a single `LockBitMapToBoardTags()` on a full card pushed out 5.7 MiB that other programs had in VRAM before, and in another run two of nine window layers were found with their surface in system RAM [Live].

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

The lock of a program leaves the bitmap where it is. Only the board lock for 3D drivers brings it into VRAM first, if it is not there already; `UnlockBitMapFromBoard()` ends that lock [AutoDoc graphics.doc/LockBitMapToBoardTagList].

First come, first served has an unpleasant effect: the bitmaps that a program allocates last, often the ones it needs most, are the ones in system memory. An application with a large image cache should allocate its rendering target first.

These rules describe the RTG (retargetable graphics) core with the ATIRadeon driver. RadeonHD.chip has "VRAM buffer management, including paging" of its own since version 0.53 and a least-recently-used policy since 2.9 (RadeonHD 2.22, Readme). How its paging and the core's migration work together was not tested here.

---

## Locking

```c sdk=graphics/gfx.h
#define LBM_BaseAddress   (LBM_TagBase + 1)
#define LBM_BytesPerRow   (LBM_TagBase + 2)
#define LBM_PixelFormat   (LBM_TagBase + 3)
#define LBM_PlanarYUVInfo (LBM_TagBase + 4)
#define LBM_IsOnBoard     (LBM_TagBase + 5)
```

A lock does five things: it waits for the blitter, prevents relocation, sets the aperture's byte order, blocks screen switching, and raises the priority of the task [AutoDoc graphics.doc/LockBitMapTagList] [Live: byte order]. The wait is not in that entry; it follows from the entry of `LockBitMapToBoardTagList()`, which names its absence as the difference. Because of the last three it must be short. The autodoc gives about one second as the maximum.

`LockBitMapToBoardTagList()` is a different function for 3D drivers. It pins the bitmap in VRAM, but does **not** wait for the blitter and does not prepare CPU access [AutoDoc graphics.doc/LockBitMapToBoardTagList].

A `BMATags_UserPrivate` bitmap never moves, so its address may be kept. From V54.233 on, `GetBitMapAttr()` returns it with `BMA_BASEADDRESS`, and the row length with `BMA_BYTESPERROW`. For older versions the autodocs disagree: the entry of `LockBitMapTagList()` offers the lock as the way to get address and row length, the one of `AllocBitMapTagList()` says that the lock should not be used on such a bitmap [AutoDoc graphics.doc]. It is the right type for a software renderer. The price: `CompositeTags()` cannot use it in hardware, neither as source nor as destination [Live].

### Example: a gradient, written correctly into any format

The program renders into system memory in one known format and lets the system convert and upload. It then checks the placement of the target. It links with `-lauto` and was run on the test system.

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
        IGraphics->WaitBlit();
        IGraphics->FreeBitMap(bm);
    }
    IExec->FreeVec(pix);
    IIntuition->UnlockPubScreen(NULL, scr);
    return rc;
}
```

---

## Which Bitmap for Which Job

| Job | Allocate with | Reason |
|---|---|---|
| Image shown often, rarely changed | Friend + `BMATags_Displayable` | Lives in VRAM, GPU copies |
| Software rendering, every frame | `BMATags_UserPrivate`, or plain memory + `WritePixelArray()` | Cached reads and writes, one upload |
| Source for scaling or blending | Friend, or a supported format with `BMATags_Displayable` | Composition needs VRAM |
| Alpha mask | Friend + `PIXF_ALPHA8` | One byte per pixel, usable as a mask |
| Video frames (YUV) | `PIXF_YUV420P` where the driver composites it | Needs RadeonHD 2.1 or newer; refused by the Radeon 9000 |
| Icon or one-bit mask | Standard planar bitmap | `BltTemplate()` and friends |

[Live] [Inferred: from the placement rules above]

---

## Pitfalls

### Keeping the address after unlock

```c fragment
/* Fragment: wrong. base may point to another bitmap a moment later. */
APTR lock = IGraphics->LockBitMapTags(bm, LBM_BaseAddress, &base, TAG_DONE);
IGraphics->UnlockBitMap(lock);
memset(base, 0, size);
```

The bitmap can move to system memory, and VRAM is writable for all programs, so the result is a damaged picture of another program and no exception. Write between lock and unlock.

### Printing or drawing under a lock

`printf()` to a console window draws, drawing locks the target, and screen switching is disabled. Collect the data, unlock, then print. The autodoc says that graphics calls under a lock are possible but should be avoided.

### Trusting the depth argument

`AllocBitMapTags(w, h, 32, TAG_DONE)` gave 8 bits per pixel. State a friend, a format or a display ID, then verify with `GetBitMapAttr()`. For a `PIXF_ALPHA8` bitmap, `BMA_PIXELFORMAT` returned 1 (CLUT) while `LBM_PixelFormat` returned 21, so prefer the lock when the difference counts [Live].

### Testing success instead of placement

An allocation that fell back to system memory succeeds. The program is correct and very slow. In a renderer, check `LBM_IsOnBoard` once after allocation and tell the user, or reduce the size.

### What a 3.x programmer will get wrong

`MEMF_CHIP` has no relation to video memory. `BMF_DISPLAYABLE` is not a promise of a place. And 16-bit formats lose precision: 0xFF112233 written to a `PIXF_R5G6B5` bitmap reads back as 0xFF102031 [Live].

### What a Linux programmer will get wrong

There is no `mmap()` of a private buffer object, no explicit fence and no choice of memory domain. The nearest equivalent to "map, write, unmap" is lock, write, unlock, but the lock is global to the graphics system, not to the buffer.

---

## References

- [Web 1] Hyperion forum, posts by Hans de Ruiter and Hans-Joerg Frieden, August 16–17, 2011: <https://forum-quelle.hyperion-entertainment.com/viewtopic.php?p=3028>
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
