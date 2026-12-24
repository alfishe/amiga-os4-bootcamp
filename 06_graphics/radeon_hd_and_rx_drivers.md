[← Home](../README.md) · [Graphics](README.md)

# RadeonHD and RadeonRX — The Chip Drivers of Current Cards

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; RadeonHD.chip 3.7 and 2.22, RadeonRX.chip 2.11, PCIGraphics.card 53.18

## Overview

RadeonHD.chip and RadeonRX.chip are the drivers for the Radeon graphics cards that current AmigaOS 4 machines use. RadeonHD.chip serves the cards from the X1300 to the HD 7000 series, RadeonRX.chip the newer Polaris cards, RX 460 to RX 580. Each is a *chip driver*: a library that sets the display mode and operates the graphics processing unit (GPU) on behalf of graphics.library. Programs do not call it directly.

This article helps you to choose a card, to find out which driver runs, and to understand a frozen display. It presupposes nothing but the idea of a driver; [Graphics Drivers](graphics_drivers.md) explains how a chip driver is loaded, and [Framebuffers and VRAM](framebuffers_and_vram.md) explains the video memory (VRAM). How the two drivers work inside is in [Radeon Driver Internals](radeon_driver_internals.md).

The two drivers are close relatives: their hardware code comes from open-source drivers written for Linux. Most of the differences in stability and speed come from three decisions:

- **Where the command queues lie.** RadeonRX can keep them in system RAM and let the GPU copy between RAM and VRAM. With RadeonHD the CPU does these copies.
- **How a wait for the GPU ends.** RadeonRX gives up after a time, RadeonHD does not.
- **Who controls the clocks.** RadeonRX adjusts them while it runs. For RadeonHD nothing of the kind was found.

The second decision matters most when a GPU *hangs*, that is, stops in the middle of a job and never reports its end. With RadeonRX.chip 2.11 the serial log names the queue that hung, and after three seconds the driver attempts a soft reset. With RadeonHD.chip there is no reset, and usually no report either: the function that waits for the end of a GPU job knows no exit except success. The task that called it spins forever. If it holds the graphics lock at that moment, every other task that wants to draw stops behind it.[^hang]

**This is what the code says, not what cards were seen to do.** RadeonRX.chip 2.11 was watched running on an emulated Polaris card; nothing here was measured on a real one.[^basis]

---

## Versions and Origin

None of the versions in the table came with AmigaOS itself. They are part of [Enhancer Software](../16_updates/enhancer_software.md), a commercial package of A-EON Technology.

| | RadeonHD.chip | RadeonRX.chip |
|---|---|---|
| Examined | 3.7 (19.11.2019), 2.22 (25.3.2017) | 2.11 (26.1.2022) |
| Cards | X1300 to HD 7000, some R5, R7 and R9 | RX 460 to RX 580: Polaris 10, 11, 12 |
| Origin of the hardware code | X.org driver xf86-video-radeonhd and Linux radeon | Linux amdgpu 4.13 |

**RadeonHD.** The X5000 disc of AmigaOS 4.1 FE contains RadeonHD 0.65 (12.8.2016), the "lite" build according to its version string, and no FE update replaces it. Version 2.22 comes from Enhancer Software 1.3 to 1.5, versions 3.6 and 3.7 from the betas of 2.0 and from 2.2. The 3.x versions, among other things, make the part of the VRAM usable that only the GPU can reach (3.1) and fix GPU addresses above 4 GiB (3.7).

**RadeonRX.** It had been sold since October 2018 as version 1.11, together with RadeonHD 3.6, in the "Enhancer Software Graphics Upgrade". Of the Enhancer packages examined here, only the betas of 2.0 and version 2.2 contain it.

**Later versions** exist, and nothing here has been checked against them. RadeonRX 2.12 is of January 2023. RadeonHD 5 is a separate product for *Southern Islands* cards only, the chip family of most cards from the HD 7700 to the HD 7900, with a new code base, its own access to system RAM (GART) and dynamic power management; 5.14 appeared in September 2022, 5.20 for the Sam460 in April 2024.[^versions]

The versions named in this section and in [Graphics Evolution](graphics_evolution.md#2012-and-later-video-memory-the-cpu-cannot-reach), in order:

```mermaid
timeline
    2012 to 2015 : 2012, RadeonHD 0.53, own VRAM manager and resource for 3D drivers
                 : 2014, RadeonHD 2.4, MSI
                 : 2015, RadeonHD 2.9, least recently used paging
    2016 to 2017 : 2016, RadeonHD 0.65 lite, on the X5000 disc
                 : 2017, RadeonHD 2.22
                 : 2017, RadeonHD 3.1, VRAM that only the GPU reaches
    2018 to 2019 : 2018, RadeonRX 1.11, sold with RadeonHD 3.6
                 : 2019, RadeonHD 3.7
    2022 to 2024 : 2022, RadeonRX 2.11
                 : 2022, RadeonHD 5.14, Southern Islands only
                 : 2023, RadeonRX 2.12
                 : 2024, RadeonHD 5.20 for the Sam460
```

*Version numbers do not follow the calendar: 0.65, the lite build on the X5000 disc, is younger than 2.9.*

---

## Choosing Card and Driver

The card decides which driver you need, so the choice is really one of the card:[^cards]

| Card | Chip family | Chip driver | 2D, compositing, video | 3D with Warp3D Nova |
|---|---|---|---|---|
| Radeon X1300 to X1950 | R500 | RadeonHD up to 3.x; "not recommended" by its Readme | 2D engine | no |
| Radeon HD 2000 to 4000 | R600, R700 | RadeonHD up to 3.x | compositing; YUV sources since 2.2 | no |
| Radeon HD 5000, 6000 | Evergreen, Northern Islands | RadeonHD up to 3.x | compositing; YUV sources since 2.1, HD 69xx since 2.2 | no |
| Radeon HD 7000 **except HD 7790**, R5 230/235/235X, R7 250X/265, R9 270/270X/280/280X | Southern Islands for the upper HD 7000 models; not stated for the others | RadeonHD up to 3.x; version 5 for Southern Islands only | compositing; YUV sources since 2.2 on Southern Islands | on Southern Islands, `W3DN_SI.library` |
| Radeon HD 7790 | excluded by the Readme without a reason | none | | |
| Radeon RX 460, 470D, 470, 480, 540, 550, 560D, 560, 570, 580 | Polaris | RadeonRX | compositing since 1.6; video decoding through va.library | `W3DN_GCN.library` |
| Anything newer, and RX cards of other families | | none known here | | |

The lists are those of the two Readme files, which name models and not PCI IDs: a card with a known name and an unusual chip can still be refused. Which model of the R5, R7 and R9 series has a Southern Islands chip, and therefore 3D, is listed in [3D Overview](../07_3d/3d_overview.md). The RadeonRX Readme asks for a machine with PCI Express and names the X1000, X5000, Sam460ex and A1222. No card of the table was run here; the drivers were examined on emulated cards and by reading their code.

Within a family, two questions settle most cases. Does the card have an HDMI or DVI output? And do you value a driver that reports a hang?

| Situation | Choice |
|---|---|
| Card with DisplayPort only | Not usable with these versions |
| Sporadic freezes, choice between two cards | RadeonRX, the driver that reports hangs |
| A program uploads pictures all the time | RadeonRX on a coherent machine: copies run on the GPU |

A machine is *coherent* if PCI devices see the contents of the CPU caches. RadeonRX treats the X1000, X5000 and A1222 as coherent and the Sam460 as not; see [Which Machines Are Coherent](radeon_driver_internals.md#which-machines-are-coherent).

If a RadeonHD system hangs without any message, take the debug build of the driver and a serial log. Then test with 3D and compositing off, to find the user of the GPU.

Authors of a 3D driver or a video player reach the GPU through Warp3D Nova. Below it lies the *render manager* of the chip driver, a resource named `RadeonHD_RM.resource` or `RadeonRX_RM.resource`. Its interface has no public documentation in SDK 54.25.

---

## Display, Interrupts, Power

### Outputs and Modes

**Do not buy a card with DisplayPort only.** Neither driver supports DisplayPort. RadeonHD says so in a message, "DisplayPort outputs are currently not supported", and the RX port contains no code for the DisplayPort link training that a monitor needs. Use HDMI or DVI. 3840 × 2160 needs a Southern Islands card or newer.[^display]

Both drivers set modes through AtomBIOS tables, small programs in the [video BIOS of the card](radeon_driver_internals.md#1-atombios-tables-of-the-video-bios). If size or format of the picture changes, the full mode set runs, and the monitor may lose the picture for a moment. Showing another bitmap of the same size writes one address register. The pointer is a separate hardware layer with alpha.

### Interrupts

A PCI interrupt line of 0xFF, "not assigned", makes both drivers run without interrupts. The alternative is MSI (message signaled interrupts), where the card sends an interrupt as a memory write. RadeonHD 2.4 "added support for MSI (needed for Cyrus motherboards)"; Cyrus is the board of the X5000. RadeonRX uses MSI only if the system has already enabled it, which was not the case on the emulated machine.

What does a program lose without the interrupt? Possibly the vertical blank. Both drivers deliver it by interrupt (RadeonHD since 0.49, RadeonRX since 1.2), and the Readme of RadeonRX also mentions a "non-interrupt wait for vblank", repaired in 1.3, so a wait by polling exists at least there. Whether `WaitTOF()` uses it when the interrupt is missing, and at what rate it then returns, was not examined. A game should therefore not depend on `WaitTOF()` alone; see [The Vertical Blank on a Graphics Card](fullscreen_and_frame_loop.md#the-vertical-blank-on-a-graphics-card).

### Clocks and Power

The clocks are where the two differ most in daily use. RadeonRX has dynamic power management since 1.4: the task `rx_pm` runs once per second at priority 100, and powers the video decoder down when it is idle.

For RadeonHD no dynamic power management was found. It has a list of cards whose clocks it limits, because they were unstable. The performance of an HD card therefore seems to depend on the clocks that the driver sets at start.

---

## Differences from ATIRadeon.chip

`ATIRadeon.chip` is the driver for the older Radeon 7000 to 9250. If you know that driver or a program written for it, three things are new.

**The way of commands.** ATIRadeon.chip writes commands into a FIFO, a small queue in the register space of the card. The newer drivers use a *ring*, a large queue in memory; [Rings, Fences and Coherence](radeon_driver_internals.md#rings-fences-and-coherence) explains it.

**The management of VRAM.** The CPU sees the VRAM through a window on the PCI bus, and a modern card has more VRAM than the window shows. The newer drivers bring an allocator of their own that also uses the rest.

**The row length of a bitmap.** This is the one that matters to programs.

| | ATIRadeon.chip 53.29 | RadeonHD 3.7 | RadeonRX 2.11 |
|---|---|---|---|
| Card is found by | ID table of PCIGraphics.card | Own patch module | Own patch module |
| Commands | FIFO, filled by the CPU | Ring in VRAM | Ring in RAM or VRAM |
| Fill and copy | 2D engine | Shaders; 2D engine on R500 | Shaders |
| VRAM allocator | RTG core | Own | Own |
| VRAM beyond the window | Not used (concluded) | Since 3.1 | Since 1.10 |
| Row length, multiple of | 128 bytes | Not examined | 256 bytes |

R500 means the cards X1300 to X1950; RadeonHD uses shaders from the next generation, R600, on. The RTG core (retargetable graphics) is the part of graphics.library that calls the drivers.[^compare]

Now the row length by example. A 32-bit bitmap 160 pixels wide has 640 bytes of pixels per row. That is also its row length with ATIRadeon.chip, but on RadeonRX it is 768. Code that computes `width * 4` works on the first and writes a sheared picture on the second. Always take `BytesPerRow` from `LockBitMapTags()`.

---

## Example: Which Driver Is Running?

Which driver runs, and in which version, is the first question of every graphics bug report. The program prints driver and version, then the CPU model, from which RadeonRX concludes whether the machine is coherent. At the end it lists the marks that a running driver leaves in the system:

| | RadeonHD.chip | RadeonRX.chip |
|---|---|---|
| Resources for 3D and video | `RadeonHD_RM.resource` | `RadeonRX_RM.resource`, `RadeonRX_DPM.resource` |
| Own tasks | `rhd_gc` | `rx_gc`, `rx_pm` |

Link with `-lauto`.

```c
#include <proto/exec.h>
#include <proto/graphics.h>
#include <exec/exectags.h>
#include <graphics/board.h>
#include <stdio.h>

int main(void)
{
    static const char *const res[] = { "RadeonHD_RM.resource",
        "RadeonRX_RM.resource", "RadeonRX_DPM.resource" };
    static const char *const task[] = { "rhd_gc", "rx_gc", "rx_pm" };
    CONST_STRPTR chip = "?";
    uint32 model = 0, line = 0;

    if (IGraphics->GetBoardDataTags(0, GBD_ChipDriver, &chip, TAG_DONE) < 0) {
        printf("no graphics board\n");
        return 20;
    }
    struct Library *lib = IExec->OpenLibrary(chip, 0);
    if (lib != NULL) {
        printf("driver   %s %u.%u\n", chip, lib->lib_Version, lib->lib_Revision);
        IExec->CloseLibrary(lib);
    }
    IExec->GetCPUInfoTags(GCIT_Model, &model, GCIT_CacheLineSize, &line, TAG_DONE);
    printf("CPU      model %lu, cache line %lu\n", model, line);

    for (int i = 0; i < 3; i++)
        printf("resource %-22s %s\n", res[i],
               IExec->OpenResource(res[i]) != NULL ? "yes" : "no");
    for (int i = 0; i < 3; i++) {
        IExec->Forbid();                     /* the list must not change */
        struct Task *t = IExec->FindTask(task[i]);
        int pri = t != NULL ? t->tc_Node.ln_Pri : 0;
        IExec->Permit();
        if (t != NULL) printf("task     %-22s priority %d\n", task[i], pri);
        else           printf("task     %-22s no\n", task[i]);
    }
    return 0;
}
```

With an ATIRadeon card there are none of the resources, and it prints:[^example]

```text
driver   ATIRadeon.chip 53.29
CPU      model 21, cache line 64
resource RadeonHD_RM.resource   no
resource RadeonRX_RM.resource   no
resource RadeonRX_DPM.resource  no
task     rhd_gc                 no
task     rx_gc                  no
task     rx_pm                  no
```

With a Radeon HD or RX card the resource and tasks of that driver should be listed; the program was not run on one.

---

## When the GPU Hangs

Most of the time the CPU and the GPU work side by side. Sometimes the CPU has to wait: a buffer can only be moved or handed to a program when the GPU does not use it. While it waits, the driver holds the *board lock* of graphics.library, and every other task that wants to draw needs the same lock. So a wait that never ends stops more than one program.

The diagram follows one lock of task A, while task B only wants to draw:

```mermaid
sequenceDiagram
    participant A as Task A
    participant R as Render manager<br/>of the driver
    participant L as Board lock<br/>of the RTG core
    participant G as GPU
    participant B as Task B
    A->>R: lock a buffer that must move
    R->>L: LockBoards()
    activate L
    R->>G: wait until the chip is idle
    B->>L: LockBoards(), to draw
    Note over B: waits
    alt RadeonHD, the GPU hangs
        Note over R: about 2 s: wait idle failed
        R->>G: poll the last fence without end
        Note over A,B: A spins, the lock stays taken, B waits forever
    else RadeonRX, the GPU hangs
        Note over R: 0.2 s: timed out, GPU busy
        Note over R: about 3 s: ring hung
        R->>G: soft reset, then wait again
    else the GPU finishes
        G-->>R: idle, last fence reached
        R->>R: move the buffer
        R->>L: UnlockBoards()
        L-->>B: lock granted, B draws
        deactivate L
        R-->>A: address
    end
```

*The bar is the time in which the driver holds the board lock. If the GPU finishes, B waits only a moment. If it hangs, everything depends on how the driver ends its wait.*

| The GPU hangs | RadeonHD 2.22 and 3.7 | RadeonRX 2.11 |
|---|---|---|
| Message | None in most cases | After 0.2 s "timed out. GPU busy", repeated |
| After about 3 s | Still polling | "Ring %u hung. Performing a GPU reset" |
| Recovery | None | Soft reset, no full reset |

**RadeonHD.** What you would see is a frozen display with a running CPU. The pointer can stay alive, since a polling task does not stop interrupts and the pointer is moved by registers. This picture is our conclusion from the code. A message, "wait idle failed", comes only if the caller waits for a completely idle chip, as in the diagram.

**RadeonRX.** After the message the driver runs the soft-reset steps of the Linux code. Whether a real card recovers is not known. (The Readme of 1.15 calls a "soft-reset" of these cards "a matter of luck", but there it means the restart of the machine, for which the driver has reset hooks.)

[Waiting for the GPU](radeon_driver_internals.md#waiting-for-the-gpu) shows the code behind this table.[^idlewait]

### A Slow Job Is Not a Hang

A single line "timed out. GPU busy" is no reason to worry. It also appears when one job takes longer than 0.2 s. The emulated card produced it once during start-up of Workbench in some runs, and up to 16 such lines in a row while a 3D program waited for slow drawing. The system continued.[^slowjob]

---

## Reading the Serial Log

For a frozen system the debug build is worth the effort. It writes to the serial port, not to the screen; see [Kernel Debug Output](../13_diagnostics/kernel_debug_output.md).

**The best single line to look for is "ring test on 0 succeeded".** It proves that the GPU fetched a command from memory and ran it. You need the debug build for it, because the release build does not contain the message. The [ring test](radeon_driver_internals.md#3-ring-test) belongs to the start of RadeonRX.

The tables below as a path through the log, from the start of the driver to a freeze:

```mermaid
flowchart TD
    A{"Any line of the driver<br/>in the serial log?"}
    A -- no --> A1["Module missing in the kicklayout,<br/>or release build"]
    A -- yes --> B{"Could not obtain the AtomBIOS,<br/>or Couldn't get AtomBIOS?"}
    B -- yes --> B1["ROM of the card not readable"]
    B -- no --> C{"Did the system start<br/>and freeze later?"}
    C -- "no; RadeonRX debug build: block messages,<br/>no ring test ... succeeded" --> C1["Memory controller,<br/>microcode or bus access"]
    C -- yes --> D{"What are<br/>the last lines?"}
    D -- "Wait done ... timed out,<br/>no hung after it" --> D1["A slow job"]
    D -- "Ring ... hung" --> D2["GPU stopped in a command buffer:<br/>note which program ran"]
    D -- "wait idle failed. Status:" --> D3["RadeonHD: GPU still busy<br/>after about 2 s"]
    D -- "nothing, RadeonHD" --> D4["Possibly the endless wait"]
```

If the line is missing, the trouble is in the start:[^log]

| Last lines | Meaning |
|---|---|
| No line of the driver at all | Module missing in the [kicklayout](../02_boot/kicklayout_and_loader.md), the list of modules to load, or the release build: it prints little |
| "Could not obtain the AtomBIOS" (HD), "Couldn't get AtomBIOS" (RX) | ROM of the card not readable |
| "UBoot has not initialized the graphics card's interrupt line" | No interrupt: the driver continues without it |
| Debug build: block messages, no "ring test … succeeded" | Memory controller, microcode or bus access |
| "Disabling GART" on an X5000 | Not expected with 2.11: report it |

If the system started and froze later, look for these:

| Last lines | Meaning |
|---|---|
| "Wait done … timed out", without "hung" after it | A slow job |
| "Ring … hung" | The GPU stopped in a command buffer; note which program ran |
| "wait idle failed. Status:" and registers | RadeonHD: the GPU was still busy after about 2 s |
| Nothing, display frozen, RadeonHD | Possibly the endless wait above |

---

## Best Practices

1. Prefer a card with HDMI or DVI outputs.
2. Keep the debug build of the driver at hand, together with a serial cable.
3. Write down driver version and card before you report a problem; the [example](#example-which-driver-is-running) prints the version.
4. Do a cold start after changing the card.
5. Install the files of the [video decoder](radeon_driver_internals.md#2-blocks-and-microcode) in `SYS:Firmware` for hardware video on an RX card.
6. In programs: take the row length from the lock, hold locks briefly, and do not read what the GPU draws; see [Pitfalls](radeon_driver_internals.md#pitfalls) in the article on the internals.

---

## Pitfalls and Antipatterns

### Computing the Row Length

```c fragment
/* Wrong on RadeonRX, where rows are multiples of 256 bytes. */
uint32 *pixel = (uint32 *)base + y * width + x;
```

```c fragment
/* Right: bytesPerRow comes from LBM_BytesPerRow of LockBitMapTags(). */
uint32 *pixel = (uint32 *)((uint8 *)base + y * bytesPerRow) + x;
```

### Changing the Card and Doing a Warm Start

Both drivers keep their list of cards and a copy of the video BIOS in memory that survives a warm start. After changing a card, do a cold start to be sure that both are read afresh; see [How the Driver Gets Hold of the Card](radeon_driver_internals.md#how-the-driver-gets-hold-of-the-card).

### Blaming the Program on Top of the Stack

A crash or freeze appears in the task that happened to call the driver. The driver has no process of its own; its code runs in the caller. If the crash log shows an address inside `RadeonHD.chip.debug` or `RadeonRX.chip`, the task name says who asked, not who is at fault. See [Crash Logs](../13_diagnostics/crash_logs.md).

---

## FAQ

**Which of the two drivers do I need?** The card decides: Polaris needs RadeonRX, the X1300 to HD 7000 series RadeonHD, and the Radeon 7000 to 9250 `ATIRadeon.chip`.

**Is RadeonHD a part of AmigaOS?** An old version is: 0.65 on the X5000 disc. The versions described here come from Enhancer Software, see [Versions and Origin](#versions-and-origin).

**The screen is frozen and the pointer moves. Is it the driver?** Possibly. A busy task of higher priority looks the same; [What Can Stop the Screen](window_to_screen.md#what-can-stop-the-screen) lists the causes.

**Does one line "timed out. GPU busy" mean that the card is broken?** No, a slow job is enough. Look for "hung" after it.

---

## What Is Not Known

- What `WaitTOF()` does with either driver when the card has no interrupt.
- Whether the endless wait of RadeonHD causes the freezes that users see on real machines. The code allows it; no log of a real case was available.
- How often the soft reset of RadeonRX succeeds on a real Polaris card.
- How any RadeonHD version after 3.7 behaves in a hang. None was available. Of the versions between 2.22 and 3.7 only 3.6 was examined.

---

## References

- RadeonHD.chip 3.7 and 2.22, RadeonRX.chip 2.11: binaries, debug builds and Readme files; RadeonHD.chip 0.65 and 3.6: binaries
- ATIRadeon.chip 53.29
- SDK 54.25: `exec/exectags.h`, `graphics/board.h`
- x5000-emu, `research/radeon-polaris` (design, emulated card, reconstruction of RadeonRX.chip 2.11), `docs/graphics-drivers.md`
- amiga-news.de, "Enhancer Software Graphics Upgrade", October 25, 2018: <https://amiga-news.de/en/news/AN-2018-10-00054-EN.html>
- amiga-news.de, RadeonRX 2.12, January 11, 2023: <https://amiga-news.de/en/news/AN-2023-01-00049-EN.html>
- amiga-news.de, RadeonHD V5, September 21, 2022: <https://amiga-news.de/en/news/AN-2022-09-00076-EN.html>
- amiga-news.de, RadeonHD 5.20 for the Sam460, April 5, 2024: <https://amiga-news.de/en/news/AN-2024-04-00014-EN.html>
- Amiga wiki, "RadeonHD", archived copy: <https://web.archive.org/web/20251208161156/https://wiki.amiga.org/index.php?title=RadeonHD> (the page that the driver's Readme names; no claim here rests on it)

## See Also

- [Radeon Driver Internals](radeon_driver_internals.md) — patch module, start-up, rings, memory manager, the waits in the code
- [Graphics Drivers](graphics_drivers.md) — card and chip split, `BoardInfo`
- [Framebuffers and VRAM](framebuffers_and_vram.md) — placement and locking from a program's view
- [Window to Screen](window_to_screen.md) — the compositor, the most frequent client of the driver
- [Acceleration](acceleration.md) — which call reaches the GPU
- [Enhancer Software](../16_updates/enhancer_software.md) — which release has which driver, stated corrections per version
- [Known Defects](../13_diagnostics/known_defects.md)

[^hang]: Read in the disassembly of both drivers; addresses in the notes to [Waiting for the GPU](radeon_driver_internals.md#waiting-for-the-gpu). Only the wait for a completely idle chip prints a warning in RadeonHD.
[^basis]: Sources are the release binaries, the debug builds that ship with the drivers, and their Readme files. Log lines of a running RadeonRX.chip 2.11 come from the emulated Polaris card of the x5000-emu project.
[^cards]: Models and the remark on the X1300 to X1950: Readme of RadeonHD 3.7, section "Requirements", and of RadeonRX 2.2; versions of composited video: history in the RadeonHD Readme. That version 5 serves Southern Islands only: see the note on versions. Nova drivers: [3D Overview](../07_3d/3d_overview.md). The family names are those of the Readme.
[^versions]: Version strings, `Resident` structures and strings of RadeonHD.chip 3.7 and RadeonRX.chip 2.11; x5000-emu, `research/radeon-polaris/re`. The origin of RadeonHD is concluded from the license texts next to its Readme and from the `rhd...` function names. Changes of the 3.x versions: RadeonHD 3.7, Readme. Sales and later versions: the four reports of amiga-news.de in References.
[^idlewait]: RadeonHD.chip 3.7 debug build, 0x01093008; RadeonRX.chip 2.11, strings and reconstruction. The table: RadeonHD.chip 3.7, 0x01092BE0, and 2.22 debug build, 0x0108F7EC; RadeonRX.chip 2.11, 0x0102C918. The complete message of RadeonRX is "Wait done %u on ring %u timed out. GPU busy". What follows the soft reset on a real card is not known.
[^slowjob]: Log on the emulated Polaris card, RadeonRX.chip 2.11.
[^log]: Strings and code of both drivers. That the ring test message is absent from the release build was checked in its strings.
[^display]: Strings of RadeonHD.chip 3.7; RadeonHD 2.22, Readme, for the large mode, MSI and the limited clocks; x5000-emu, `research/radeon-polaris`, for RadeonRX (page flip, power management and `rx_pm` from the reconstruction of 2.11, the MSI state from the log on the emulated card).
[^compare]: Disassembly of ATIRadeon.chip 53.29, RadeonHD.chip 3.7 and RadeonRX.chip 2.11; x5000-emu, `docs/graphics-drivers.md` §7, `research/radeon-polaris`. The row length of ATIRadeon.chip was measured.
[^example]: Run on the emulated X5000 with FE Update 2 and an emulated Radeon 9000. What an HD or RX card would show is concluded from the strings and start-up code.
