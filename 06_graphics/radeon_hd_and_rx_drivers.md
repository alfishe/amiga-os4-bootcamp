[← Home](../README.md) · [Graphics](README.md)

# RadeonHD and RadeonRX — How the Drivers Work and How They Fail

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; RadeonHD.chip 3.7 and 2.22, RadeonRX.chip 2.11, PCIGraphics.card 53.18

A graphics processing unit (GPU) that hangs has two different outcomes on an X5000. With RadeonRX.chip 2.11 the serial log names the ring that hung, and after three seconds the driver attempts a soft reset. With RadeonHD.chip there is no reset, and usually no report either: the function that waits for the end of a GPU job knows no exit except success. The task that called it spins forever. If it holds the graphics lock at that moment, every other task that wants to draw stops behind it.[^hang]

The two drivers are close relatives all the same. Their hardware code comes from open-source drivers written for Linux, placed under an interface from the 1990s, and they bring along what that interface never had: microcode, command rings in memory, fences, and a memory manager that moves buffers between RAM and video memory (VRAM). Most of the differences in stability and speed come from three decisions: where the rings live, how a wait ends, and who controls the clocks.

**This is what the code says, not what cards were seen to do.** RadeonRX.chip 2.11 was watched running on an emulated Polaris card; nothing here was measured on a real one.[^basis]

---

## Versions, and Where They Come From

| | RadeonHD.chip | RadeonRX.chip |
|---|---|---|
| Examined | 3.7 (19.11.2019), 2.22 (25.3.2017) | 2.11 (26.1.2022) |
| Cards | X1300 to HD 7000, some R5, R7 and R9 | RX 460 to RX 580: Polaris 10, 11, 12 |
| Origin of the hardware code | X.org driver xf86-video-radeonhd and Linux radeon | Linux amdgpu 4.13 |
| Resident helper | `CardPatch` | `RXCardPatch` |
| Resources for 3D and video | `RadeonHD_RM.resource` | `RadeonRX_RM.resource`, `RadeonRX_DPM.resource` |
| Own tasks | `rhd_gc` | `rx_gc`, `rx_pm` |

None of these versions came with AmigaOS itself. The X5000 disc of AmigaOS 4.1 FE contains RadeonHD 0.65 (12.8.2016), the "lite" build according to its version string, and no FE update replaces it. Version 2.22 comes from Enhancer Software 1.3 to 1.5 of A-EON Technology, 3.6 and 3.7 from the betas of 2.0 and from 2.2. The 3.x versions, among other things, add GPU-only VRAM (3.1) and a fix for GPU addresses above 4 GiB (3.7).

RadeonRX had been sold since October 2018 as version 1.11, together with RadeonHD 3.6, in the "Enhancer Software Graphics Upgrade". Of the Enhancer packages examined here, only the betas of 2.0 and version 2.2 contain it; see [Enhancer Software](../16_updates/enhancer_software.md).

Later versions exist, and nothing here has been checked against them: RadeonRX 2.12 of January 2023, and RadeonHD 5, a separate product for Southern Islands only, with a new code base, GART and dynamic power management (5.14 in September 2022, 5.20 for the Sam460 in April 2024).[^versions]

---

## How the Driver Gets Hold of the Card

PCIGraphics.card finds a board by an ID table and opens the chip driver by name. That table knows `RadeonHD.chip` but not `RadeonRX.chip`. The RX driver works anyway, because it does not wait to be called.[^patch]

```mermaid
sequenceDiagram
    participant K as Kernel
    participant P as RXCardPatch, priority 65
    participant C as PCIGraphics.card
    participant G as Graphics start-up, priority 63
    participant X as RadeonRX.chip
    K->>P: initialize resident
    P->>P: scan display-class PCI devices
    P->>C: SetMethod() on FindCard and InitCard
    G->>C: FindCard()
    C->>P: hook: is it one of my cards?
    G->>C: InitCard()
    C->>P: hook
    P->>X: open and initialize
    P->>P: AddIntServer()
```

Each driver file contains two `Resident` structures. One is the library, with priority −128. The other is a small patch module of priority 65, so it runs just before the graphics start-up at 63. It scans PCI for display-class functions and puts the cards that the firmware has already initialized first. Then it opens PCIGraphics.card and replaces two methods of its interface, `FindCard()` and `InitCard()`, at offsets 76 and 80. Cards it does not know go to the original method, so both drivers should get along when they are installed together.

Since nothing else loads the patch, and DOS does not exist yet, **the driver file must be in the kicklayout**. See [Kicklayout and Loader](../02_boot/kicklayout_and_loader.md).

The card list survives a warm start. It is kept as named memory (`RHDCards`, `RXCards`), as is a copy of the video BIOS. After changing a card, do a cold start to be sure that it is read afresh.

---

## Start-Up of the GPU

### 1. The Video BIOS as a Program

The option ROM of a PC graphics card is made for x86, and an X5000 cannot run it. It does not have to. The video BIOS of these cards also contains tables of commands in *AtomBIOS*, a byte code, and the driver has an interpreter for it. It uses the tables to set modes and clocks and to find out which connectors exist.

The image is taken from named memory `AtomBIOS:bus.dev,fn` if there is one. Otherwise it is copied from the ROM of the card, which is mapped for a moment over the VRAM window. The initialization table runs only if the card does not look initialized; the log then says whether "GPU post" was needed.

Without a readable ROM nothing works. RadeonHD.chip reports "ERROR: Could not obtain the AtomBIOS", RadeonRX.chip "Couldn't get AtomBIOS". The RadeonHD interpreter also has a time limit with the message "AtomBIOS is stuck in a loop for more than %d seconds. Aborting".[^atombios]

### 2. Blocks and Microcode

A Polaris GPU is brought up block by block. The debug build logs every step; the explanations on the right are ours:[^blocks]

```text
add ip block number 0 <vi_common>
add ip block number 1 <gmc_v8_0>          memory controller and GART
add ip block number 2 <tonga_ih>          interrupt ring
add ip block number 3 <amdgpu_powerplay>  clocks, voltage, fan
add ip block number 4 <dce_v11_0>         display engine
add ip block number 5 <gfx_v8_0>          command processors and shaders
add ip block number 6 <uvd_v6_0>          video decoder
```

The memory controller starts first, because the later blocks put their data into memory that it manages. Two blocks of the Linux driver are missing: SDMA, the engine for direct memory access (DMA), and the video encoder (VCE). Copies are done by the command processor instead.

The command processors, the memory controller and the power controller run microcode, which the driver must load after each reset:

| | RadeonHD 3.7 | RadeonRX 2.11 |
|---|---|---|
| Storage | Inside the driver file | Inside the file, zstd compressed since 1.18 |
| Loading of the command processor | Not examined | The power controller loads it on request |
| Video decoder | Not loaded by the chip driver: it has no such path | `SYS:Firmware/amdgpu/polaris1x_uvd.bin`, x = 0, 1, 2 |
| When the video decoder starts | — | First render manager context |

The video decoder is the odd one out. Its microcode is not in the kickstart part of the driver but in files under `SYS:Firmware`. If they are missing, hardware video decoding on an RX card can fail while everything else works. One more file may turn up there, `SYS:Firmware/radeon/TAHITI_uvd.bin`; which program loads it was not examined.

### 3. Ring Test

When the block `gfx_v8_0` starts, the driver writes a value to a scratch register, submits a packet that changes it, and waits. The log then has "ring test on 0 succeeded in 137 usecs" for the graphics ring and the same for the eight compute rings and an internal one. The time varies from boot to boot; this one is from an emulator.

**This is the best single line to look for in a serial log.** It proves that the GPU fetched a command from memory and ran it. You need the debug build for it, because the release build does not contain the message.

---

## Rings, Fences and Coherence

A ring is a circular buffer. The CPU writes packets and moves the write pointer; the GPU reads, moves the read pointer, and at the end of each job writes a sequence number to memory: the *fence*. Waiting for the GPU means comparing this number.

```mermaid
flowchart LR
    T["Calling task"] -->|"commands"| IB["Command buffer<br/>4 to 256 KiB"]
    IB -->|"address of buffer"| R["Ring"]
    R --> CP["Command processor"]
    CP --> SH["Shaders"]
    CP -->|"sequence number"| F["Fence"]
    F -->|"polled by CPU"| T
    SH --> V["VRAM"]
```

One might expect an interrupt at the end of a job. Neither driver uses it for this; both poll the fence, and the interrupt server exists for the vertical blank.[^fence]

### Where the Rings Live

Polling is cheap only if the CPU polls its own cache and not a register behind PCI Express. So rings and fences belong in system RAM. Two things are needed for that: the GPU's address table for system memory, called GART (graphics address remapping table), and a machine in which PCI devices see the contents of the CPU caches.[^gart]

| | RadeonHD 3.7 | RadeonRX 2.11, coherent machine | RadeonRX 2.11, other machine |
|---|---|---|---|
| GART | "not supported by memory manager yet" | 3072 MiB | "Disabling GART" |
| Rings, fences, command buffers | VRAM | System RAM | VRAM |
| Large copies between RAM and VRAM | CPU | GPU | CPU |
| Extra work | — | — | Flush of the card's host data path, one buffer at a time |

RadeonRX does not test the hardware for this. It decides by the CPU model that `GetCPUInfoTags()` returns for `GCIT_Model`: models above 17 count as coherent, except 19. In the numbers of `exec/exectags.h`:

| CPU | `GCIT_Model` | GART |
|---|---|---|
| PA6T (X1000) | 18 | On |
| 460EX (Sam460) | 19 | Off |
| P50xx (X5000) | 21 | On |
| P10xx (A1222) | 22 | On |

The Sam460 earned its exception. According to the Readme, version 2.3 "disabled GART on platforms that don't have full memory coherency (e.g., Sam460). It causes freezing on those platforms". There is no switch to override the choice.

While a RAM page is bound to the GART, the driver maps it cache-inhibited through the `mmu` interface and restores the old attributes afterwards. It gets the physical addresses by `StartDMA()` and `GetDMAList()`. For your code this should mean that a bitmap in system RAM can be slow to read while the GPU uses it, although `TypeOfMem()` says that it is ordinary memory.

---

## The Memory Manager

The RTG core (retargetable graphics) of graphics.library knows one linear block of VRAM. Modern cards have more VRAM than the PCI window shows: the emulated Polaris card has 2048 MiB behind a window of 256 MiB. So both drivers replace the allocator of the core. Their manager has four places for a buffer:

| Place | CPU access | GPU access |
|---|---|---|
| System RAM | Normal | None |
| GART | Through the cache-inhibited mapping | Over PCI Express (RX only) |
| Visible VRAM | Through the PCI window | Full speed |
| GPU-only VRAM | None: must be copied | Full speed |

What matters is who copies between these places. The GPU copies directly between the two parts of VRAM. The CPU cannot reach the GPU-only part, so data on its way between there and ordinary RAM takes two copies, with a staging buffer in between:[^manager]

```mermaid
flowchart LR
    subgraph RAM["System RAM"]
        SYS["ordinary buffers"]
        GART["GART pages<br/>RadeonRX only"]
    end
    subgraph VRAM["Video memory"]
        VIS["visible part"]
        STG["staging buffer,<br/>also visible"]
        INV["GPU-only part"]
    end
    SYS <-->|"CPU"| VIS
    SYS <-->|"CPU"| STG
    STG <-->|"GPU"| INV
    VIS <-->|"GPU"| INV
    GART <-->|"GPU, any part"| VRAM
```

When a buffer is allocated, its usage flags select an ordered list of places, and the first with space wins. If VRAM is full, the least recently used buffers are moved out. A lock on a buffer in GPU-only VRAM first moves it to a place that the CPU can reach; if that is visible VRAM, the GPU copies the buffer there directly. Memory that the GPU may still read is not freed at once but later, by the task `rx_gc` or `rhd_gc`.

Programs do not always tell the truth about usage, and since 2.9 RadeonRX counts. A buffer that was declared "GPU only" but is locked by the CPU again and again is treated as streaming data.

Copies are the expensive part. RadeonRX with GART hands them to the command processor if a row is wider than 64 bytes and the whole copy larger than 4096 bytes. RadeonHD 3.7 has no GART: `rhdGARTInit` only prints "is not implemented yet". So the CPU does every copy between RAM and visible VRAM, staging buffers included, and the GPU copies only inside VRAM.

How fast the CPU copies depends on its vector unit. Each driver has an AltiVec copy loop, one for the SPE (Signal Processing Engine) of the A1222, and one that uses floating-point registers. The e5500 core of the X5000 has neither AltiVec nor SPE and gets the last one.[^copies]

The practical rule is the same for both: **do not make the CPU read or lock what the GPU draws.** It costs a wait for the whole GPU, then possibly a copy of the buffer.

---

## What a Lock Costs, and What a Hang Does

A buffer can only be moved or handed to the CPU when the GPU does not use it. So the lock function of the render manager takes the RTG core's board lock (`LockBoards()`). If the buffer must move, it waits until the chip is idle and moves the buffer; only then does it release the board lock. graphics.library takes the same lock at more than 50 places of its own, so other tasks that draw stop there.[^boardlock]

Now let the GPU never finish. The diagram follows one lock of task A, while task B only wants to draw:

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

The bar is the time in which the driver holds the board lock. The messages are those of the idle wait; for RadeonRX they read "Wait idle timed out. GPU busy" and "GFX ring hung. Performing a GPU reset".[^idlewait] For a single fence, the waits compare like this:

| | RadeonHD 2.22 and 3.7 | RadeonRX 2.11 |
|---|---|---|
| Polling | 1 µs busy delay, always | 1 µs first, then 20 to 640 µs with a timer wait that lets other tasks run |
| Timeout argument | Only tested for zero, never counted | Honored |
| Message | None; "wait idle failed" if the caller waits for an idle chip | After 0.2 s "Wait done %u on ring %u timed out. GPU busy", repeated |
| After about 3 s | Still polling | "Ring %u hung. Performing a GPU reset" |
| Recovery | None | Soft reset, no full reset |

### RadeonHD: an Endless Loop

The wait function has two polling loops, one for the case with a timeout and one without. Neither counts. Both leave only when the fence is reached. All five versions examined, 0.65, 2.22, 3.6 and 3.7 in the release build and 2.22 and 3.7 in the debug build, behave this way, and the function is installed in all four places that build a render manager context. Its name is `rhdRMCtxR6XXWaitDone`: it serves chips from the R600 on. The X1300 to X1950 (R500) also have separate 2D code, whose waits were not examined.[^endless]

What you would see is a frozen display with a running CPU. The pointer can stay alive, since a polling task does not stop interrupts and the pointer is moved by registers. This picture is our conclusion from the code.

The separate wait for an idle chip starts with a limited loop. After 2,000,000 rounds of 1 µs it prints "wait idle failed. Status:" and register values, in the release build too. But if the last fence is still open after that, it calls the endless wait as well.

### RadeonRX: a Reset That May Not Help

After the message the driver runs the soft-reset steps of the Linux code, without its fallback, the full reset. Whether a real card recovers is not known. (The Readme of 1.15 calls a "soft-reset" of these cards "a matter of luck", but there it means the restart of the machine, for which the driver has reset hooks.)

A second function, the wait for complete idleness, has a defect on its timeout path: it returns without releasing the mutex of the command processor. Inside the driver only the callback for a restart of the machine passes a timeout to it, so normal use does not reach this path. A 3D driver that does would block all later submissions.[^rxreset]

A single line "timed out. GPU busy" is not a hang. It also appears when one job takes longer than 0.2 s. The emulated card produced it once during start-up of Workbench in some runs, and up to 16 such lines in a row while a 3D program waited for slow drawing. The system continued.

### Reading the Serial Log

For a frozen system the debug build is worth the effort. It writes to the serial port, not to the screen; see [Kernel Debug Output](../13_diagnostics/kernel_debug_output.md). Then look at the last lines:[^log]

| Last lines | Meaning |
|---|---|
| No line of the driver at all | Module missing in the kicklayout, or the release build: it prints little |
| "Could not obtain the AtomBIOS" (HD), "Couldn't get AtomBIOS" (RX) | ROM of the card not readable |
| "UBoot has not initialized the graphics card's interrupt line" | No interrupt: the driver continues without it |
| Debug build: block messages, no "ring test … succeeded" | Memory controller, microcode or bus access |
| "Disabling GART" on an X5000 | Not expected with 2.11: report it |
| "Wait done … timed out", without "hung" after it | A slow job |
| "Ring … hung" | The GPU stopped in a command buffer; note which program ran |
| "wait idle failed. Status:" and registers | RadeonHD: the GPU was still busy after about 2 s |
| Nothing, display frozen, RadeonHD | Possibly the endless wait above |

---

## Display, Interrupts, Power

**Do not buy a card with DisplayPort only.** Both drivers set modes through AtomBIOS tables, and neither supports DisplayPort. RadeonHD says so in a message, "DisplayPort outputs are currently not supported", and the RX port contains no code for the DisplayPort link training that a monitor needs. Use HDMI or DVI. 3840 × 2160 needs a Southern Islands card or newer.[^display]

Showing another bitmap of the same size writes one address register. If size or format changes, the full mode set runs, and the monitor may lose the picture for a moment. The pointer is a separate hardware layer with alpha.

A PCI interrupt line of 0xFF, "not assigned", makes both drivers run without interrupts. The alternative is MSI (message signaled interrupts), where the card sends an interrupt as a memory write. RadeonHD 2.4 "added support for MSI (needed for Cyrus motherboards)"; Cyrus is the board of the X5000. RadeonRX uses MSI only if the system has already enabled it, which was not the case on the emulated machine.

The clocks are where the two differ most in daily use. RadeonRX has dynamic power management since 1.4: the task `rx_pm` runs once per second at priority 100, and powers the video decoder down when it is idle. For RadeonHD no dynamic power management was found. It has a list of cards whose clocks it limits, because they were unstable. The performance of an HD card therefore seems to depend on the clocks that the driver sets at start.

---

## Differences from ATIRadeon.chip

| | ATIRadeon.chip 53.29 | RadeonHD 3.7 | RadeonRX 2.11 |
|---|---|---|---|
| Found by | ID table of PCIGraphics.card | Own patch module | Own patch module |
| Commands | CPU fills a FIFO | Ring in VRAM | Ring in RAM or VRAM |
| Fill and copy | 2D engine | 2D engine on R500 (X1300 to X1950), shaders from R600 on | Shaders |
| Allocator | RTG core | Own | Own |
| VRAM beyond the window | Not used (concluded) | Since 3.1 | Since 1.10 |
| Row length of a bitmap | Multiple of 128 bytes | Not examined | Multiple of 256 bytes |

The last row matters to programs.[^compare] A 32-bit bitmap 160 pixels wide has 640 bytes of pixels per row. That is also its row length with ATIRadeon.chip, but on RadeonRX it is 768. Code that computes `width * 4` works on the first and writes a sheared picture on the second. Always take `BytesPerRow` from `LockBitMapTags()`.

---

## Example: Which Driver Is Running?

The first question of every graphics bug report. The program prints driver and version, the CPU model that decides about the GART, and whether the resources and tasks of the driver exist. Link with `-lauto`.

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

## When to Use What

| Situation | Choice |
|---|---|
| Hang without any message on RadeonHD | Debug build and serial log; then a test with 3D and compositing off, to find the user of the GPU |
| Sporadic freezes, choice between two cards | Prefer the driver that reports hangs: RadeonRX |
| A program uploads pictures all the time | RadeonRX on a coherent machine: copies run on the GPU |
| Card with DisplayPort only | Not usable with these versions |
| 3D driver or video player | Use the `*_RM.resource` through Warp3D Nova; the interface has no public documentation in SDK 54.25 |

---

## Pitfalls

### Computing the Row Length

```c fragment
/* Fragment: wrong on RadeonRX, where rows are multiples of 256 bytes. */
uint32 *pixel = (uint32 *)base + y * width + x;
```

```c fragment
/* Fragment: bytesPerRow comes from LBM_BytesPerRow of LockBitMapTags(). */
uint32 *pixel = (uint32 *)((uint8 *)base + y * bytesPerRow) + x;
```

### Holding a Bitmap Lock While Waiting for Something Else

A lock on a bitmap can hold the buffer in place, and the driver may have to wait for the GPU to grant it. Lock, copy, unlock. Do not call DOS or wait for a signal in between.

### Blaming the Program on Top of the Stack

A crash or freeze appears in the task that happened to call the driver. The driver has no process of its own; its code runs in the caller. If the crash log shows an address inside `RadeonHD.chip.debug` or `RadeonRX.chip`, the task name says who asked, not who is at fault. See [Crash Logs](../13_diagnostics/crash_logs.md).

### What a 3.x Programmer Will Get Wrong

`WaitBlit()` habits do not transfer. A finished `BltBitMap()` call means that a command was queued. Reading the target requires a lock, which waits.

### What a Linux Programmer Will Get Wrong

The source is amdgpu, the environment is not. No kernel validates command streams, every client shares one GPU address space, and there is no scheduler that kills a job after a timeout.[^linux] A 3D program with a wrong buffer address can overwrite the screen or stop the GPU for all.

---

## What Is Not Known

- Whether the endless wait of RadeonHD causes the freezes that users see on real machines. The code allows it; no log of a real case was available.
- How often the soft reset of RadeonRX succeeds on a real Polaris card.
- How any RadeonHD version after 3.7 behaves in a hang. None was available. Of the versions between 2.22 and 3.7 only 3.6 was examined.

---

## References

- RadeonHD.chip 3.7 and 2.22, RadeonRX.chip 2.11: binaries, debug builds and Readme files; RadeonHD.chip 0.65 and 3.6: binaries
- PCIGraphics.card 53.18 and 53.15, ATIRadeon.chip 53.29
- SDK 54.25: `exec/exectags.h`, `graphics/board.h`, `interfaces/exec.h` (`mmu` interface, DMA functions)
- x5000-emu, `research/radeon-polaris` (design, emulated card, reconstruction of RadeonRX.chip 2.11), `docs/graphics-drivers.md`
- amiga-news.de, "Enhancer Software Graphics Upgrade", October 25, 2018: <https://amiga-news.de/en/news/AN-2018-10-00054-EN.html>
- amiga-news.de, RadeonRX 2.12, January 11, 2023: <https://amiga-news.de/en/news/AN-2023-01-00049-EN.html>
- amiga-news.de, RadeonHD V5, September 21, 2022: <https://amiga-news.de/en/news/AN-2022-09-00076-EN.html>
- amiga-news.de, RadeonHD 5.20 for the Sam460, April 5, 2024: <https://amiga-news.de/en/news/AN-2024-04-00014-EN.html>
- Amiga wiki, "RadeonHD": <https://wiki.amiga.org/radeonhd> (the page that the driver's Readme names; no claim here rests on it)

## See Also

- [Graphics Drivers](graphics_drivers.md) — card and chip split, `BoardInfo`
- [Framebuffers and VRAM](framebuffers_and_vram.md) — placement and locking from a program's view
- [Window to Screen](window_to_screen.md) — the compositor, the most frequent client of the driver
- [Acceleration](acceleration.md) — which call reaches the GPU
- [Warp3D Nova](../07_3d/warp3d_nova.md) — the main client of the render manager
- [PCI Express](../01_hardware/pcie.md) — windows, interrupts, byte order
- [Enhancer Software](../16_updates/enhancer_software.md) — which release has which driver, stated corrections per version
- [Known Defects](../13_diagnostics/known_defects.md)

[^hang]: Read in the disassembly of both drivers; addresses in the notes to the section on hangs. Only the wait for a completely idle chip prints a warning in RadeonHD.
[^basis]: Sources are the release binaries, the debug builds that ship with the drivers, and their Readme files. Log lines of a running RadeonRX.chip 2.11 come from the emulated Polaris card of the x5000-emu project.
[^versions]: Version strings, `Resident` structures and strings of RadeonHD.chip 3.7 and RadeonRX.chip 2.11; x5000-emu, `research/radeon-polaris/re`. The origin of RadeonHD is concluded from the license texts next to its Readme and from the `rhd...` function names. Changes of the 3.x versions: RadeonHD 3.7, Readme. Sales and later versions: the four reports of amiga-news.de in References.
[^patch]: Strings of PCIGraphics.card 53.18; RadeonRX.chip 2.11, 0x010055C4, with the hooks at 0x01005C60 and 0x01005434. RadeonHD.chip 3.7 has the same construction. The names of the memory blocks are strings in both drivers. That both drivers coexist, and that a cold start is needed after a change of cards, are conclusions from this code.
[^atombios]: Strings of RadeonHD.chip 3.7 and RadeonRX.chip 2.11. On the emulated Polaris card the log says "No resident copy of the AtomBIOS found", then "GPU post is not needed".
[^blocks]: Log of the debug build of RadeonRX.chip 2.11 on the emulated Polaris card, also for the ring test. Missing blocks and the loading of microcode: x5000-emu, `research/radeon-polaris/design.md`, strings of both drivers, and RadeonRX.chip, Readme 1.12 and 1.18. That the ring test message is absent from the release build was checked in its strings.
[^fence]: RadeonHD.chip 3.7, 0x01092BE0; RadeonRX.chip 2.11, 0x0102C918.
[^gart]: Strings of both drivers; the decision by CPU model in RadeonRX.chip 2.11, 0x0101DD74–0x0101DFEC; "PCIE GART of 3072M enabled." in the log on the emulated card. Mapping of the pages: reconstruction of 2.11, x5000-emu, `research/radeon-polaris/re`; its effect on CPU reads is our conclusion.
[^manager]: RadeonHD.chip 3.7 debug build, function at 0x0109D75C, which moves a buffer, and Readme 3.1; for RadeonRX.chip 2.11 the reconstruction in x5000-emu, `research/radeon-polaris/re`, and Readme 2.9 for the counting of usage. The VRAM size is from the driver log on the emulated card.
[^copies]: RadeonRX.chip 2.11: reconstruction, as above. RadeonHD.chip 3.7 debug build: 0x0109F654, 0x01083980, 0x0109D75C, functions `cpuCopyToVRAM` and `gpuCopyToVRAM`. Copy loops: x5000-emu, `research/radeon-polaris/re`; RadeonHD, Readme 3.5; RadeonRX, Readme 1.7.
[^boardlock]: RadeonHD.chip 3.7 debug build, 0x0109EC44, idle wait 0x01094600; RadeonRX.chip 2.11, reconstruction; graphics.library 54.248, callers of 0x0104F454 and 0x0104F464.
[^idlewait]: RadeonHD.chip 3.7 debug build, 0x01093008; RadeonRX.chip 2.11, strings and reconstruction. The table: RadeonHD.chip 3.7, 0x01092BE0, and 2.22 debug build, 0x0108F7EC; RadeonRX.chip 2.11, 0x0102C918. What follows the soft reset on a real card is not known.
[^endless]: Release builds: 0.65 at 0x0107F280, 2.22 at 0x01091284, 3.6 and 3.7 at 0x01092BE0; in 0.65, 2.22 and 3.6 the function has 227 instructions each and differs only in offsets, addresses and branch hints. Debug builds: 2.22 at 0x0108F7EC; 3.7, installation at 0x01091E84, wait for an idle chip at 0x01093008 and 0x01094600.
[^rxreset]: Reset: reconstruction of 2.11, x5000-emu, `research/radeon-polaris/re`. Mutex: RadeonRX.chip 2.11, 0x0102BB44 → 0x0102BAE0; the effect on later submissions is our conclusion. Lines without a hang: log on the emulated Polaris card.
[^log]: Strings and code of both drivers.
[^display]: Strings of RadeonHD.chip 3.7; RadeonHD 2.22, Readme, for the large mode, MSI and the limited clocks; x5000-emu, `research/radeon-polaris`, for RadeonRX (page flip, power management and `rx_pm` from the reconstruction of 2.11, the MSI state from the log on the emulated card).
[^compare]: Disassembly of ATIRadeon.chip 53.29, RadeonHD.chip 3.7 and RadeonRX.chip 2.11; x5000-emu, `docs/graphics-drivers.md` §7, `research/radeon-polaris`. The row length of ATIRadeon.chip was measured.
[^example]: Run on the emulated X5000 with FE Update 2 and an emulated Radeon 9000. What an HD or RX card would show is concluded from the strings and start-up code.
[^linux]: Design notes of the emulated Polaris card, x5000-emu, `research/radeon-polaris/design.md`.
