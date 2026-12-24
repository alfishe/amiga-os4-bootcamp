[← Home](../README.md) · [Graphics](README.md)

# Graphics Drivers — Card, Chip and BoardInfo

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE (graphics.library 54.226, PCIGraphics.card 53.15); chip drivers as stated

## Overview

The SDK has no chapter on graphics drivers, no header for them and no example. The contract between graphics.library and a driver exists only in the binaries and in its ancestor: the Picasso96 driver kit of the 68k systems. The function table that the PowerPC driver ATIRadeon.chip fills has the same order and the same offsets as the Picasso96 structure of the 1990s, down to the 2-byte alignment of the 68k structure [RE: ATIRadeon.chip 53.29, x5000-emu, `docs/amigaos-compositing.md` §5.1].

A driver consists of two libraries. The **card** driver knows how the board is connected. The **chip** driver knows the graphics processor. A machine designed for PowerPC needs one card driver only, for PCI, and one chip driver per family. The Classic edition adds card drivers for Zorro boards; see [below](#what-a-3x-programmer-will-get-wrong). Everything else, from bitmap management to the software fallback, belongs to the RTG (retargetable graphics) core in graphics.library.

This article describes the split, the shared structure, how a driver talks to the chip, and how the driver generations differ. It is meant for understanding and debugging. Writing a new driver from this information alone is not realistic, because the structure is not documented for AmigaOS 4.

---

## The Parts

```mermaid
flowchart LR
    G["graphics.library<br/>rtg.library core"] -->|"opens by name"| C["PCIGraphics.card<br/>ID table"]
    C -->|"opens by name"| H["*.chip<br/>GPU driver"]
    H -.->|"RadeonHD, RadeonRX:<br/>patch FindCard, InitCard"| C
    G <-->|"function pointers,<br/>board state"| BI["BoardInfo"]
    C --> BI
    H --> BI
    H -->|"PCI ranges"| X["expansion.library<br/>pci interface"]
    H --> GPU["registers, FIFO, VRAM"]
    RM["RadeonHD_RM.resource<br/>RadeonRX_RM.resource"] --- H
    D3["Warp3D Nova drivers"] --> RM
```

| Module | Contract | Main interface, with the four standard functions |
|---|---|---|
| `PCIGraphics.card` 53.15 | Find a board, open the chip driver, install the interrupt server | 84 bytes, 6 functions |
| `ATIRadeon.chip` 53.29 | Initialize the chip, fill `BoardInfo` | 80 bytes, 5 functions |

"By name" is the original design, and ATIRadeon.chip works like this. `RadeonHD.chip` and `RadeonRX.chip` do not wait to be called. Each file has a second resident of priority 65 that replaces `FindCard()` and `InitCard()` of PCIGraphics.card before the graphics start-up at 63 [RE: RadeonRX.chip 2.11, 0x010055C4; RadeonHD.chip 2.22 and 3.7 have the same second resident]. This is how a card works whose driver is missing in the table: PCIGraphics.card does not contain the name `RadeonRX.chip`. See [How the Driver Gets Hold of the Card](radeon_hd_and_rx_drivers.md#how-the-driver-gets-hold-of-the-card).

[Live: interface sizes] [RE: PCIGraphics.card 53.15, `.text` 0xD74, `AddIntServer()` call] The public description of the 68k model has the same shape: card drivers export `FindCard()` and `InitCard()`, chip drivers only `InitChip()` [Web 1]. AmigaOS 4 adds the standard interface functions such as `Obtain()` and `Release()` in front, so two and one functions remain, the same number as in the 68k model.

### Chip drivers

| File | Graphics processors | State |
|---|---|---|
| `3dfxVoodoo.chip` | Voodoo 3, 4, 5 | In the system, active in the kicklayout of the X5000 disc |
| `3DLabsPermedia2.chip` | Permedia 2 | In the system, active in the kicklayout of the X5000 disc |
| `CirrusGD5446.chip` | Picasso IV class | Name in the table of PCIGraphics.card. The file, a 68k driver, is on the Classic disc only |
| `SiliconMotion502.chip` | SM502, on the board of the Sam460ex | 53.10 on the Sam460 disc, 53.12 in FE Update 3; the active driver on an emulated Sam460ex |
| `ATIRadeon.chip` | Radeon R100, R200, R300 | In the system, active in the kicklayout of the X5000 disc |
| `RadeonHD.chip` | Radeon X1300 to HD 7000, some R5, R7, R9 | Default on the X5000. The X5000 disc has 0.65, a "lite" build; 2.22 on the test volume and all newer versions come from [Enhancer Software](../16_updates/enhancer_software.md), sold separately |
| `RadeonRX.chip` | Polaris 10, 11, 12 | Sold separately |

[RE: PCIGraphics.card 53.15, strings; files of the FE discs and updates] [Live: `GetBoardDataTags()` on the emulated Sam460ex, QEMU] [Web 2] and RadeonHD 2.22, Readme. The 3.x and earlier RadeonHD drivers cover Radeon X1300 to HD 7000; from version 5 on, only Southern Islands chips [Web 2]. The kicklayout of the test volume switches the first two and ATIRadeon.chip off; the one on the X5000 disc does not [RE]. The table describes these two, not every installation: the edition licensed to Hyperion for the X1000 and Sam460 CDs is "RadeonHD Lite", limited to 800 × 600 and without compositing [Web 2]. The version strings of 0.61 on the Sam460 disc and of 0.65 on the X5000 disc also say `RadeonHD.chip.lite` [RE]; the limits of 0.65 were not tested.

---

## Start-Up

The sequence for a driver that is opened by name, such as ATIRadeon.chip:

```mermaid
sequenceDiagram
    participant G as Graphics start-up resident
    participant C as PCIGraphics.card
    participant H as Chip driver
    participant P as expansion.library, pci
    participant X as GPU
    Note over G: priority 63, before DOS
    G->>C: open library, find card
    C->>P: search for known vendor and device IDs
    C->>H: open the chip library named in the table
    H->>P: GetResourceRange(), VRAM and registers
    H->>X: reset, memory controller, PLL, microcode
    C->>C: AddIntServer() with the chip driver's vertical blank handler
    H->>X: read the monitor's EDID over DDC
    H-->>G: BoardInfo complete
    G->>H: set mode, draw the boot picture
```

[Live: boot log of the debug kernel] [RE: register trace, x5000-emu, `docs/radeon.md` §3.3; the call order inside graphics.library is inferred there]

Details with practical weight:

- **The chip driver must be in the kicklayout.** At priority 63 no file system exists. Modules are found by name in the resident list, first `PCIGraphics.card`, then the chip [Live: boot log].
- **Order in the kicklayout does not select the driver.** The chip driver has resident priority −128 and waits until the card driver asks for it [Live: boot log].
- **EDID** (Extended Display Identification Data, the monitor's own description) limits the modes offered. On the test system the driver read it by toggling a pin pair in software [RE: x5000-emu, `docs/graphics-drivers.md` §6.3].
- **A monitor file is a second, later step.** When DOS ran the file "Radeon R7 250" from `DEVS:Monitors`, the system tried to open a library `Radeon R7 250.card`. It does not exist; the message in the serial log is harmless [Live: boot log].

---

## BoardInfo: the Real Interface

graphics.library allocates the structure, card and chip driver fill it [RE: x5000-emu, `docs/graphics-drivers.md` §1.1]. After initialization the RTG core uses only this structure. An extract, without claim of completeness:

| Offset | Function | On ATIRadeon.chip |
|---|---|---|
| +0 | Register base | Address of the register window |
| +4, +12 | Memory base and size | Behind the cursor block of 16 KiB |
| +294 | Set display timing | PLL and display controller |
| +298 | Pan | Start offset and row length of the display controller |
| +306 | Convert a bitmap address for the active aperture | |
| +310 | Formats that can coexist | Returns −2: all but "none" |
| +330 | Set memory mode | Byte swapper of the aperture |
| +354 | Wait for the blitter | Polls the status register |
| +382, +390 | Fill, invert | 2D engine |
| +398, +430 | Copy with and without plane mask | 2D engine |
| +406 | One-bit template | Data through the command stream |
| +422 | Line | 2D engine |
| **+474** | **Compose** | 3D engine; unused slot in the 68k version |
| +518 to +530 | Hardware pointer: enable, position, image, colors | Cursor registers |

[RE: ATIRadeon.chip 53.29, x5000-emu, `docs/amigaos-compositing.md` §5.1]

The table says a lot about the system:

- **Drawing functions are optional.** An empty slot means software. The 68k documentation says that the core "always provides a safe default" [Web 1]. This is why a new chip can start with a driver that only sets modes.
- **`SetMemoryMode` explains the byte order behavior** in [Framebuffers and VRAM](framebuffers_and_vram.md#byte-order): the core calls it with the format of the bitmap that the CPU is going to touch.
- **Compositing was fitted into a reserved slot.** The structure did not change shape for AmigaOS 4.1.
- **No memory manager in the driver.** ATIRadeon.chip does not install an allocator, so the core manages the video memory. RadeonHD.chip brings its own [RE] and RadeonHD 2.22, Readme.

Sources conflict on the composition slot. The static analysis reads that it accepts only the four 32-bit formats; in the tests, hardware composition also worked with 8-, 15- and 16-bit sources [Live]. The measurement is the safer statement; how the driver gets there is open.

---

## How the Driver Talks to the Chip

| | ATIRadeon (R200) | RadeonRX (Polaris) |
|---|---|---|
| Registers | BAR 2, 64 KiB | BAR 5, 256 KiB |
| Command transport | CPU writes packets into a FIFO window in the register space | Ring buffer in memory, read by the card |
| Drawing | Fixed 2D engine, fixed 3D engine | Shaders for everything, nine programs |
| Copies between RAM and VRAM | CPU through the aperture | Command processor DMA when available |
| Video memory | Core's allocator | Own manager with visible and invisible pools |
| Bases of bitmaps | Any 32-byte step; the driver corrects through x offsets | 256-byte alignment, else software |
| Ancestry | "2001–2007 Forefront Technologies" | Port of the Linux amdgpu driver, version 4.13 |

[RE: ATIRadeon.chip 53.29, x5000-emu, `docs/graphics-drivers.md` §7, `docs/radeon.md` §3.1] [RE: RadeonRX.chip 2.11, x5000-emu, `research/radeon-polaris`]

The FIFO (first in, first out) model is simple and synchronous: when the queue is full, the CPU polls. The ring model lets the CPU continue. In exchange it needs fences, numbers that the GPU writes to memory when a job is done, and it is fast only if the CPU sees these writes in its own cache. Both ring drivers [poll the fences](radeon_hd_and_rx_drivers.md#rings-fences-and-coherence); they do not use a completion interrupt. RadeonRX.chip 2.11 decides by the platform: strings in the file say that the address table for system memory (GART) is disabled when the platform is not fully coherent, and that command buffers go to VRAM when no GART space can be had [RE: RadeonRX.chip 2.11, strings]. RadeonHD.chip 3.7 has no such test; its strings say that its memory manager does not support GART yet [RE: RadeonHD.chip 3.7, strings].

### Sharing the GPU with 3D

A 3D driver must allocate memory and submit commands on the same chip. Three generations of answers:

1. **Warp3D on R100 and R200**: the 3D driver works next to the 2D driver on the same registers and locks bitmaps to the board. See [Warp3D](../07_3d/warp3d.md).
2. **`RadeonHD_RM.resource`** (RadeonHD 0.53, 2012): a resource manager. 3D drivers open a context, allocate buffers and submit command buffers through it, and the manager moves buffers between VRAM and RAM [Web 3] [RE: RadeonHD.chip 2.22, exported names].
3. **`RadeonRX_RM.resource`**: the same idea for Polaris with its own functions [RE: RadeonRX.chip 2.11, strings].

The consequence for users: a Warp3D Nova driver works only with the matching 2D driver.

---

## Example: What the Driver Sees

The program prints the address windows of the active graphics card through the same calls that the chip driver uses. It opens the `pci` interface by hand and links with `-lauto` for the rest. It was run on the test system.

```c
#include <proto/exec.h>
#include <proto/graphics.h>
#include <interfaces/expansion.h>
#include <expansion/pci.h>
#include <graphics/board.h>
#include <stdio.h>

int main(void)
{
    uint16 vendor = 0, product = 0;
    CONST_STRPTR chip = "?";
    int rc = 20;

    if (IGraphics->GetBoardDataTags(0, GBD_PCIVendorID, &vendor,
            GBD_PCIProductID, &product, GBD_ChipDriver, &chip, TAG_DONE) < 0) {
        printf("no graphics board\n");
        return rc;
    }

    struct Library *base = IExec->OpenLibrary("expansion.library", 50);
    struct PCIIFace *ipci = NULL;
    if (base != NULL)
        ipci = (struct PCIIFace *)IExec->GetInterface(base, "pci", 1, NULL);

    if (ipci != NULL) {
        struct PCIDevice *dev = ipci->FindDeviceTags(
            FDT_VendorID, vendor, FDT_DeviceID, product, FDT_Index, 0, TAG_DONE);
        if (dev != NULL) {
            printf("%04x:%04x, driver %s\n", vendor, product, chip);
            for (int bar = 0; bar < 6; bar++) {
                struct PCIResourceRange *r = dev->GetResourceRange(bar);
                if (r == NULL) continue;
                printf("BAR %d: %-6s CPU 0x%08lx, bus 0x%08lx, %lu KiB%s\n", bar,
                       (r->Flags & PCI_RANGE_IO) ? "I/O" : "memory",
                       r->BaseAddress, r->Physical & ~0xFUL, r->Size >> 10,
                       (r->Flags & PCI_RANGE_PREFETCH) ? ", prefetchable" : "");
                dev->FreeResourceRange(r);
            }
            ipci->FreeDevice(dev);
            rc = 0;
        }
        IExec->DropInterface((struct Interface *)ipci);
    }
    if (base != NULL) IExec->CloseLibrary(base);
    return rc;
}
```

Output on the emulated X5000 with exec 53.89 [Live]:

```text
1002:4966, driver ATIRadeon.chip
BAR 0: memory CPU 0x80000000, bus 0xe0000000, 131072 KiB, prefetchable
BAR 1: I/O    CPU 0x00001000, bus 0x00001000, 0 KiB
BAR 2: memory CPU 0x88000000, bus 0xe8000000, 64 KiB
```

`BaseAddress` is the address for the CPU. With exec 53.89 `Physical` holds the raw register content: the bus address, with flags in the low bits. **This changed**: with exec 54.30 both fields contained the CPU address, 0x80000000 and 0x88000000, while the registers still held 0xE0000008 and 0xE8000000 [Live]. The kernels with exec 54.30 and 54.57 copy one field to the other [RE: 0x0100B208 and 0x0100B4E8]. A program that needs the bus address reads the register with `ReadConfigLong()`. `FindDeviceTags()` takes the first card with this ID; with two identical cards this may be the other one.

---

## When Which Driver Applies

| Situation | Driver to use |
|---|---|
| X5000 or X1000 with a Radeon HD 5000–7000 or R7 | `RadeonHD.chip`; 3D on Southern Islands only, through Warp3D Nova or a separately sold Warp3D driver |
| Polaris card (RX 460 to RX 580 class) | `RadeonRX.chip` |
| Older AmigaOne, Sam440, Pegasos II with Radeon 7000 to 9250 | `ATIRadeon.chip`; the Warp3D drivers for R100 and R200 are part of the system |
| Same old card in an X5000 | `ATIRadeon.chip` 53.29 needs a patch with exec 53.89; see below |

[Web 2] [Inferred: from ID tables and the 3D driver list]. Which card has which 3D driver is in [3D Overview](../07_3d/3d_overview.md).

---

## Pitfalls

### Using the bus address as a CPU pointer

```c fragment
/* Fragment: works only where bus and CPU addresses are equal,
   or where the kernel stores the CPU address in both fields. */
volatile uint32 *regs = (volatile uint32 *)(r->Physical & ~0xFUL);
```

ATIRadeon.chip 53.29 contains this mistake. On older machines both addresses were equal; on the X5000 with exec 53.89 the driver would access address 0xE0000000 instead of 0x80000000. The test system runs a patched copy [RE: x5000-emu, `docs/graphics-drivers.md` §8.1]. From exec 54.30 on, `Physical` contains the CPU address, so the mistake should have no effect there [Inferred: the unpatched driver was not tested with it]. Use `BaseAddress`, which is right with every version.

### Forgetting the byte order of registers

Registers are little-endian. ATIRadeon.chip switches on a byte swapper in the card and then uses normal loads, but the command FIFO is not covered by it and needs byte-reversed stores [RE: x5000-emu, `docs/graphics-drivers.md` §7.1]. One driver, two rules.

### Returning success for work that was not done

The composition function of ATIRadeon.chip returns success for some rectangles without drawing; see [Compositing](compositing.md#negative-offsets-on-the-r100-and-r200-driver). The core cannot detect it, so there is no fallback. A driver function that cannot handle a case must call the default or report the error.

### Diagnosing without the serial port

When the graphics driver fails, nothing is visible. The kernel's debug output on the serial port names each module that is found and initialized. If `PCIGraphics.card` appears and no `.chip` follows, the card's ID is unknown or the chip module is missing in the kicklayout.

### What a 3.x programmer will get wrong

A 68k Picasso96 driver is not excluded. The Classic edition loads 12 card and 8 chip drivers in the 68k HUNK format as Kickstart modules, among them `PicassoIV.card` and `CirrusGD5446.chip` [RE: files of the FE Classic disc], and runs their start-up code in the emulation [Live: boot log, emulated Classic (UAE), exec 53.70]. graphics.library tests with `IsNative()` whether a function in `BoardInfo` is PowerPC code, and calls it through `EmulateTags()` if not [RE: graphics.library 54.248, 0x0109D5F0]. These drivers are for Zorro boards, so they are of no use on a machine without Zorro slots; see [Classic with PowerPC](../01_hardware/classic_powerpc.md). What did change: `DEVS:Monitors` does not load the driver any more; the kicklayout does.

### What a Linux programmer will get wrong

There is no kernel module and no privilege border. The chip driver is a library in the shared address space, its functions run in the task of the calling program, and a crash in it is a crash of that program. There is no mode-setting interface for programs and no generic memory manager like TTM; RadeonRX brings a private copy of such a design along.

---

## References

- [Web 1] Individual Computers, "P96 Driver Development" (68k): <https://wiki.icomp.de/wiki/P96_Driver_Development>
- [Web 2] Amiga wiki, "RadeonHD": <https://wiki.amiga.org/radeonhd>
- [Web 3] amiga-news.de, RadeonHD driver 0.53, September 19, 2012: <https://amiga-news.de/en/news/AN-2012-09-00052-EN.html>
- SDK 54.25: `expansion/pci.h`, `interfaces/expansion.h`, `graphics/board.h`
- RadeonHD 2.22, Readme (from Enhancer Software 1.3 to 1.5; the X5000 disc has 0.65)
- x5000-emu, `docs/graphics-drivers.md`, `docs/amigaos-compositing.md` §5–6, `docs/radeon.md` §3, `research/radeon-polaris`

## See Also

- [Driver Models](../14_driver_development/driver_models.md) — other device classes
- [Kicklayout and Loader](../02_boot/kicklayout_and_loader.md) — how the modules get into memory
- [Resident Modules](../02_boot/resident_modules.md) — priorities and initialization
- [Graphics Stack](graphics_stack.md) · [Acceleration](acceleration.md) · [Framebuffers and VRAM](framebuffers_and_vram.md)
- [3D Overview](../07_3d/3d_overview.md) — which 3D API fits which card
