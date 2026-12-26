[← Home](../README.md) · [Graphics](README.md)

# Graphics Drivers — Card, Chip and BoardInfo

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE (graphics.library 54.226, PCIGraphics.card 53.15); chip drivers as stated

## Overview

A graphics driver is the software that knows one kind of graphics card. It sets the display mode, moves the mouse pointer, and tells the graphics processing unit (GPU) to fill, copy and blend. Programs never call it. They call graphics.library, which passes the work on to the driver or, when the driver does not offer a function, does it with the CPU.

In AmigaOS 4 a driver consists of two libraries. The **card** driver knows how the board is connected, the **chip** driver knows the GPU. A machine designed for PowerPC needs one card driver only, `PCIGraphics.card`, and one chip driver per family, for example `RadeonHD.chip`. Everything else, from bitmap management to the software fallback, belongs to the RTG core (retargetable graphics) in graphics.library. The [Graphics Stack](graphics_stack.md) shows where the drivers sit among the other layers.

Users read this page to find out which driver a card needs and why a card stays dark. Developers read it to understand what happens below graphics.library and to debug it. The section [When Which Driver Applies](#when-which-driver-applies) answers the first question; the later sections go into the interface.

The division in two comes from Picasso96, the graphics card software of the 68k systems, and that ancestor is still in there. The function table that the PowerPC driver ATIRadeon.chip fills has the same order and the same offsets as the Picasso96 structure of the 1990s, down to the 2-byte alignment of the 68k.[^boardinfo]

There is no official description of all this. The SDK has no chapter on graphics drivers, no header for them and no example; the contract between graphics.library and a driver exists only in the binaries and in the Picasso96 driver kit. What follows helps you to understand and debug a driver. It is not enough to write one: for AmigaOS 4 the central structure is undocumented, and the table below is only an extract.

---

## Basic Use: Which Driver Is Active?

A program asks graphics.library, not the driver:

```c fragment
CONST_STRPTR name = "?", card = "?", chip = "?";

if (IGraphics->GetBoardDataTags(0,      /* first board */
        GBD_BoardName, &name, GBD_BoardDriver, &card, GBD_ChipDriver, &chip,
        TAG_DONE) >= 0)
    printf("%s: %s + %s\n", name, card, chip);
```

The name of the chip driver is the first thing to put into a report about a graphics problem.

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

`PCIGraphics.card` finds the board by its PCI IDs and opens the chip driver by the name in its table. The public description of the 68k model has the same shape: card drivers export `FindCard()` and `InitCard()`, chip drivers only `InitChip()`. AmigaOS 4 puts the four standard interface functions, such as `Obtain()` and `Release()`, in front, and two functions and one function remain.[^parts]

ATIRadeon.chip still works this way. `RadeonHD.chip` and `RadeonRX.chip` do not wait to be called. Each file has a second resident of priority 65 that replaces `FindCard()` and `InitCard()` of PCIGraphics.card before the graphics start-up at 63. So a card can work although the table does not know its driver: the name `RadeonRX.chip` appears nowhere in PCIGraphics.card. See [How the Driver Gets Hold of the Card](radeon_driver_internals.md#how-the-driver-gets-hold-of-the-card).

### Chip Drivers

| File | Graphics processors | State |
|---|---|---|
| `3dfxVoodoo.chip` | Voodoo 3, 4, 5 | In the system, active in the kicklayout of the X5000 disc |
| `3DLabsPermedia2.chip` | Permedia 2 | In the system, active in the kicklayout of the X5000 disc |
| `CirrusGD5446.chip` | Picasso IV class | Name in the table of PCIGraphics.card. The file, a 68k driver, is on the Classic disc only |
| `SiliconMotion502.chip` | SM502, on the board of the Sam460ex | 53.10 on the Sam460 disc, 53.12 in FE Update 3; the active driver on an emulated Sam460ex |
| `ATIRadeon.chip` | Radeon R100, R200, R300 | In the system, active in the kicklayout of the X5000 disc |
| `RadeonHD.chip` | Radeon X1300 to HD 7000, some R5, R7, R9 | Default on the X5000. The X5000 disc has 0.65, a "lite" build; 2.22 and all newer versions come from [Enhancer Software](../16_updates/enhancer_software.md), sold separately |
| `RadeonRX.chip` | Polaris 10, 11, 12 | Sold separately |

Which cards RadeonHD covers depends on its version: up to 3.x Radeon X1300 to HD 7000, from version 5 on only Southern Islands chips. The edition licensed to Hyperion for the X1000 and Sam460 CDs, "RadeonHD Lite", is limited to 800 × 600 and has no compositing. The version strings of 0.61 on the Sam460 disc and of 0.65 on the X5000 disc also say `RadeonHD.chip.lite`; whether 0.65 has the same limits was not tested. Until someone shows otherwise, expect them: on a system that has only the driver from the AmigaOS disc, a program should be prepared for a small screen and for `CompositeTags()` in software. With `COMPFLAG_HardwareOnly` it can ask ([Compositing](compositing.md#return-values)).[^chips]

---

## When Which Driver Applies

A driver is chosen by the chip on the card, not by the computer:

| Situation | Driver to use |
|---|---|
| X5000 or X1000 with a Radeon HD 5000–7000 or R7 | `RadeonHD.chip`; 3D on Southern Islands only, through Warp3D Nova or a separately sold Warp3D driver |
| Polaris card (RX 460 to RX 580 class) | `RadeonRX.chip` |
| Older AmigaOne, Sam440, Pegasos II with Radeon 7000 to 9250 | `ATIRadeon.chip`; the Warp3D drivers for R100 and R200 are part of the system |
| Same old card in an X5000 | `ATIRadeon.chip` 53.29 needs a patch with exec 53.89; see [below](#using-the-bus-address-as-a-cpu-pointer) |

Which card has which 3D driver is in [3D Overview](../07_3d/3d_overview.md).[^applies]

Both answers in one matrix, the 2D driver from this article and the 3D drivers from there:

<img src="assets/card_driver_matrix.svg" width="980" alt="Nine card families in rows: Permedia 2, Voodoo 3 to 5, SM502, Radeon R100, R200 and R300 with chip drivers that are part of AmigaOS, and Radeon X1300 to HD, Southern Islands and Polaris with RadeonHD.chip or RadeonRX.chip from Enhancer Software. Columns give the Warp3D driver, present for Permedia 2, Voodoo, R100 and R200, and the Nova driver, present only for Southern Islands and Polaris.">

*Read a row from left to right to see what a card gets. The gap in the middle is real: for the Radeon R300 and for the HD cards before Southern Islands there is a desktop and no 3D driver.*[^matrix]

---

## Start-Up

This is the sequence for a driver that is opened by name, such as ATIRadeon.chip:[^startup]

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

**The chip driver must be in the kicklayout.** At priority 63 no file system exists. Modules are found by name in the resident list, first `PCIGraphics.card`, then the chip. Their order in the kicklayout does not matter: the chip driver has resident priority −128 and waits until the card driver asks for it.

The monitor's own description, the EDID (Extended Display Identification Data), limits the modes offered. It comes over two lines of the video cable, the Display Data Channel (DDC), and ATIRadeon.chip reads it by toggling the pin pair in software.

A monitor file comes later and is a frequent source of false alarms. When DOS ran the file "Radeon R7 250" from `DEVS:Monitors`, the system tried to open a library `Radeon R7 250.card`. It does not exist, and the message in the serial log is harmless.

---

## BoardInfo: the Real Interface

graphics.library allocates the structure, card and chip driver fill it. After initialization the RTG core uses only this structure. An extract, with what ATIRadeon.chip puts there:[^boardinfo]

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

The bold line tells how compositing came into the system. AmigaOS 4.1 did not change the shape of the structure; it used a slot that had been reserved since the 68k version.

**Drawing functions are optional.** An empty slot means software, and the 68k documentation says that the core "always provides a safe default". This is why a new chip can start with a driver that only sets modes. Memory management is optional in the same sense: ATIRadeon.chip installs no allocator, so the core manages the video memory, while RadeonHD.chip brings its own.

The function at +330, `SetMemoryMode`, explains the byte order behavior in [Framebuffers and VRAM](framebuffers_and_vram.md#byte-order): the core calls it with the format of the bitmap that the CPU is going to touch.

One question about the composition slot is open. By the code it accepts only the four 32-bit formats, yet in practice hardware composition also worked with 8-, 15- and 16-bit sources. Trust the measurement; how the driver gets there is not known.

---

## How the Driver Talks to the Chip

The oldest and the newest of the Radeon drivers have little more in common than the structure they fill. BAR stands for *base address register*; each one opens an address window to the card.[^transport]

| | ATIRadeon (R200) | RadeonRX (Polaris) |
|---|---|---|
| Registers | BAR 2, 64 KiB | BAR 5, 256 KiB |
| Command transport | CPU writes packets into a FIFO window in the register space | Ring buffer in memory, read by the card |
| Drawing | Fixed 2D engine, fixed 3D engine | Shaders for everything, nine programs |
| Copies between RAM and VRAM | CPU through the aperture | Command processor DMA when available |
| Video memory | Core's allocator | Own manager with visible and invisible pools |
| Bases of bitmaps | Any 32-byte step; the driver corrects through x offsets | 256-byte alignment, else software |
| Ancestry | "2001–2007 Forefront Technologies" | Port of the Linux amdgpu driver, version 4.13 |

The FIFO (first in, first out) is simple: when the queue is full, the CPU polls. The ring lets the CPU continue. In exchange it needs fences, numbers that the GPU writes to memory when a job is done, and it is fast only if the CPU sees these writes in its own cache. Both ring drivers [poll the fences](radeon_driver_internals.md#rings-fences-and-coherence); they do not use a completion interrupt.

Not every AmigaOne can offer such memory. RadeonRX.chip 2.11 decides by the platform. If it is not fully coherent, the driver disables the address table for system memory (GART), and command buffers go to VRAM when no GART space can be had. RadeonHD.chip 3.7 has no such test; its strings say that its memory manager does not support GART yet.[^gart]

### Sharing the GPU with 3D

A 3D driver must allocate memory and submit commands on the same chip. Warp3D on R100 and R200 solved this by proximity: the 3D driver works next to the 2D driver on the same registers and locks bitmaps to the board. See [Warp3D](../07_3d/warp3d.md).

With RadeonHD 0.53 came a resource manager in 2012. Through `RadeonHD_RM.resource` 3D drivers open a context, allocate buffers and submit command buffers, and the manager moves buffers between VRAM and RAM. `RadeonRX_RM.resource` is the same idea for Polaris, with its own functions.[^resource] For users this has a simple consequence: a Warp3D Nova driver works only with the matching 2D driver.

---

## Example: Print the Address Windows of the Card

The program prints the address windows of the active graphics card through the same calls that the chip driver uses. It opens the `pci` interface by hand and links with `-lauto` for the rest. On the X5000 with exec 53.89 it prints:[^example]

```text
1002:4966, driver ATIRadeon.chip
BAR 0: memory CPU 0x80000000, bus 0xe0000000, 131072 KiB, prefetchable
BAR 1: I/O    CPU 0x00001000, bus 0x00001000, 0 KiB
BAR 2: memory CPU 0x88000000, bus 0xe8000000, 64 KiB
```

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

`BaseAddress` is the address for the CPU. The other field, `Physical`, **changed its meaning**. With exec 53.89 it holds the raw register content: the bus address, with flags in the low bits. With exec 54.30 both fields contained the CPU address, 0x80000000 and 0x88000000, while the registers still held 0xE0000008 and 0xE8000000. The kernels with exec 54.30 and 54.57 simply copy one field to the other. A program that needs the bus address reads the register with `ReadConfigLong()`.

`FindDeviceTags()` takes the first card with this ID; with two identical cards this may be the other one.

---

## Best Practices

1. Put the card driver, the chip driver and the files they need into the kicklayout; a driver on disk comes too late.
2. Match the 3D driver to the 2D driver: Warp3D Nova works only on top of the RadeonHD or RadeonRX driver of its card.
3. Keep a [second `LABEL`](../02_boot/kicklayout_and_loader.md#adding-a-second-configuration) with a known good driver in the kicklayout before you change versions.
4. Look for driver problems with the debug kernel and the serial port.
5. In PCI code use `BaseAddress` for access and `ReadConfigLong()` for the bus address.
6. Do not call functions of `BoardInfo` from a program: the structure is private and undocumented.

---

## Pitfalls and Antipatterns

### Using the Bus Address as a CPU Pointer

```c fragment
/* Wrong: works only where bus and CPU addresses are equal,
   or where the kernel stores the CPU address in both fields. */
volatile uint32 *regs = (volatile uint32 *)(r->Physical & ~0xFUL);
```

```c fragment
/* Right on every machine and with every kernel. */
volatile uint32 *regs = (volatile uint32 *)r->BaseAddress;
```

ATIRadeon.chip 53.29 itself contains this mistake. On older machines both addresses were equal. On the X5000 with exec 53.89 the driver would access address 0xE0000000 instead of 0x80000000, and works only when patched. From exec 54.30 on, `Physical` contains the CPU address, so the mistake should have no effect there; the unpatched driver was not tested with it.[^busaddress]

### Forgetting the Byte Order of Registers

Registers are little-endian. ATIRadeon.chip switches on a byte swapper in the card and then uses normal loads, but the command FIFO is not covered by it and needs byte-reversed stores.[^fifo]

### Returning Success for Work That Was Not Done

The composition function of ATIRadeon.chip returns success for some rectangles without drawing; see [Compositing](compositing.md#negative-offsets-on-the-r100-and-r200-driver). The core cannot detect it, so there is no fallback. A driver function that cannot handle a case must call the default or report the error.

### Diagnosing Without the Serial Port

When the graphics driver fails, nothing is visible. The kernel's debug output on the serial port names each module that is found and initialized. If `PCIGraphics.card` appears and no `.chip` follows, the card's ID is unknown or the chip module is missing in the kicklayout.

---

## Compared with AmigaOS 3.x

On 3.x a graphics card was an add-on: the monitor file in `DEVS:Monitors` loaded Picasso96 or CyberGraphX, and these patched graphics.library. On AmigaOS 4 the RTG core is a part of graphics.library, and the drivers are Kickstart modules. So `DEVS:Monitors` does not load the driver any more; the kicklayout does.

A 68k Picasso96 driver is not excluded. The Classic edition loads 12 card and 8 chip drivers in the 68k HUNK format as Kickstart modules, among them `PicassoIV.card` and `CirrusGD5446.chip`, and runs their start-up code in the emulation. graphics.library tests with `IsNative()` whether a function in `BoardInfo` is PowerPC code, and calls it through `EmulateTags()` if not.[^classic] These drivers are for Zorro boards, so they are of no use on a machine without Zorro slots; see [Programming a Classic Amiga](../14_driver_development/machine_classic.md#old-drivers-run-in-emulation).

---

## Compared with Other Systems

| AmigaOS 4 | Linux | Windows |
|---|---|---|
| `PCIGraphics.card` | PCI core and probing by ID table | PCI bus driver |
| `.chip` driver, `BoardInfo` | DRM driver with KMS, `struct drm_driver` | WDDM miniport driver, table of `DxgkDdi` functions |
| Default functions of the RTG core | helper libraries of DRM, software rendering | software fallback of GDI |
| `RadeonHD_RM.resource` | GEM and TTM, command submission by ioctl | video memory manager and scheduler |
| `DEVS:Monitors` | mode settings of the desktop | display settings in the registry |

AmigaOS has no kernel module for graphics and no privilege border.[^others] The chip driver is a library in the shared address space, its functions run in the task of the calling program, and a crash in it is a crash of that program. Programs cannot set a mode past graphics.library and Intuition, and there is no generic memory manager like TTM; RadeonRX brings a private copy of such a design along.

---

## FAQ

**The card is in the machine and the monitor stays dark. Where do I look?** At the serial output, see [Diagnosing Without the Serial Port](#diagnosing-without-the-serial-port).

**Do I need a file in `DEVS:Monitors`?** Not for the driver. It holds settings; with a monitor that describes itself you may need none, see [Displays and Modes](displays_and_modes.md#monitor-files-in-devsmonitors).

**Can two graphics drivers be installed together?** Several chip drivers can be in the kicklayout; the card decides which is used.

**Can I write a driver?** Not from public documents alone. [Driver Models](../14_driver_development/driver_models.md) has the device classes that are documented.

---

## References

- Individual Computers, "P96 Driver Development" (68k): <https://wiki.icomp.de/wiki/P96_Driver_Development>
- Amiga wiki, "RadeonHD", archived copy: <https://web.archive.org/web/20251208161156/https://wiki.amiga.org/index.php?title=RadeonHD>
- amiga-news.de, RadeonHD driver 0.53, September 19, 2012: <https://amiga-news.de/en/news/AN-2012-09-00052-EN.html>
- SDK 54.25: `expansion/pci.h`, `interfaces/expansion.h`, `graphics/board.h`
- RadeonHD 2.22, Readme (from Enhancer Software 1.3 to 1.5; the X5000 disc has 0.65)
- x5000-emu, `docs/graphics-drivers.md`, `docs/amigaos-compositing.md` §5–6, `docs/radeon.md` §3, `research/radeon-polaris`

## See Also

- [Driver Models](../14_driver_development/driver_models.md) — other device classes
- [Kicklayout and Loader](../02_boot/kicklayout_and_loader.md) — how the modules get into memory
- [Resident Modules](../02_boot/resident_modules.md) — priorities and initialization
- [Graphics Stack](graphics_stack.md) · [Acceleration](acceleration.md) · [Framebuffers and VRAM](framebuffers_and_vram.md)
- [3D Overview](../07_3d/3d_overview.md) — which 3D API fits which card

[^boardinfo]: Disassembly of ATIRadeon.chip 53.29, x5000-emu, `docs/amigaos-compositing.md` §5.1; who allocates the structure: `docs/graphics-drivers.md` §1.1. The quotation on defaults is from "P96 Driver Development". RadeonHD's own memory manager: disassembly and RadeonHD 2.22, Readme. The 8- to 16-bit sources were composited on the emulated X5000 with a Radeon 9000.
[^parts]: Interface sizes read on the emulated X5000; interrupt server: `AddIntServer()` call in PCIGraphics.card 53.15, `.text` 0xD74. 68k model: "P96 Driver Development". Second resident: RadeonRX.chip 2.11 at 0x010055C4, and the same in RadeonHD.chip 2.22 and 3.7.
[^chips]: Names in PCIGraphics.card 53.15; files and version strings of the FE discs and updates; `GetBoardDataTags()` on an emulated Sam460ex. RadeonHD: Readme of 2.22, and the Amiga wiki for the later versions and the Lite edition. "Active in the kicklayout" refers to the X5000 disc; the kicklayout of the X5000 system measured here switches the first two and ATIRadeon.chip off.
[^startup]: Boot log of the debug kernel on the emulated X5000, and a register trace, x5000-emu, `docs/radeon.md` §3.3; the call order inside graphics.library is inferred there. EDID: x5000-emu, `docs/graphics-drivers.md` §6.3.
[^transport]: ATIRadeon.chip 53.29: x5000-emu, `docs/graphics-drivers.md` §7 and `docs/radeon.md` §3.1. RadeonRX.chip 2.11: x5000-emu, `research/radeon-polaris`. Both from disassembly.
[^gart]: Strings in the two drivers.
[^resource]: amiga-news.de on RadeonHD 0.53; exported names of RadeonHD.chip 2.22; strings of RadeonRX.chip 2.11.
[^example]: Run on the emulated X5000 with exec 53.89, and again with 54.30 for the changed field. The copy of the field was read in the kernels with exec 54.30 and 54.57, at 0x0100B208 and 0x0100B4E8.
[^applies]: Amiga wiki, "RadeonHD"; the rest is concluded from the ID tables and the list of 3D drivers.
[^busaddress]: Disassembly, x5000-emu, `docs/graphics-drivers.md` §8.1. The emulated X5000 runs a patched copy.
[^fifo]: Disassembly, x5000-emu, `docs/graphics-drivers.md` §7.1.
[^classic]: Files of the FE Classic disc; boot log of an emulated Classic (UAE) with exec 53.70; test for native code in graphics.library 54.248, 0x0109D5F0.
[^others]: Linux: [PCI drivers](https://docs.kernel.org/PCI/pci.html), [`struct drm_driver`](https://docs.kernel.org/gpu/drm-internals.html), [KMS helpers](https://docs.kernel.org/gpu/drm-kms-helpers.html), [GEM and TTM](https://docs.kernel.org/gpu/drm-mm.html), [software rendering in Mesa](https://docs.mesa3d.org/drivers/llvmpipe.html), [display settings of GNOME](https://help.gnome.org/users/gnome-help/stable/look-resolution.html.en). Windows: Microsoft, [bus drivers and Plug and Play](https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/adding-a-pnp-device-to-a-running-system), [WDDM architecture](https://learn.microsoft.com/en-us/windows-hardware/drivers/display/windows-vista-and-later-display-driver-model-architecture), [table of driver functions](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/dispmprt/ns-dispmprt-_driver_initialization_data), [GDI as fallback](https://learn.microsoft.com/en-us/windows-hardware/drivers/display/hooking-versus-punting), [settings in the registry](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-changedisplaysettingsexw).
[^matrix]: The 2D columns repeat the table under [Chip Drivers](#chip-drivers). The 3D columns are those of [Which Card Runs What](../07_3d/3d_overview.md#which-card-runs-what) and of the file list in the same article; the sources are named there. No Warp3D driver was looked for on a Sam460ex.
