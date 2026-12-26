[← Home](../README.md) · [Graphics](README.md)

# Radeon Driver Internals — Start-Up, Rings, Memory Manager, Waits

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE; RadeonHD.chip 3.7 and 2.22, RadeonRX.chip 2.11, PCIGraphics.card 53.18

## Overview

This article explains how RadeonHD.chip and RadeonRX.chip work inside. They are the drivers for the Radeon cards of current AmigaOS 4 machines, and [RadeonHD and RadeonRX](radeon_hd_and_rx_drivers.md) describes them from the outside: versions, choice of a card, what to do when the display freezes. Read on here if you debug such a driver, write one, or want to know what a bitmap lock really costs. You should know what a chip driver is; [Graphics Drivers](graphics_drivers.md) explains it.

A graphics processing unit (GPU) is a computer of its own. It has its own memory, the VRAM, and runs its own programs. The driver starts it, feeds it with commands, decides which data lie in its memory, and finds out when a job is done.

The interface between graphics.library and its drivers dates from the 1990s and knows little of this. The hardware code of both drivers comes from open-source drivers written for Linux. It brings along what the old interface never had: microcode, command rings in memory, fences, and a memory manager that moves buffers between RAM and VRAM.

The article follows a driver from the start of the machine to its daily work:

| Part | When it works |
|---|---|
| [Patch module](#how-the-driver-gets-hold-of-the-card) | once, before the graphics start-up: claims the card |
| [Start-up](#start-up-of-the-gpu) | once: brings the GPU to life |
| [Rings and fences](#rings-fences-and-coherence) | for every job: commands to the GPU, completion back |
| [Memory manager](#the-memory-manager) | when a buffer is allocated, locked or moved out |
| [Waits](#waiting-for-the-gpu) | when the CPU needs a buffer that the GPU may still use |

**This is what the code says, not what cards were seen to do.** RadeonRX.chip 2.11 was watched running on an emulated Polaris card; nothing here was measured on a real one.[^basis]

---

## How the Driver Gets Hold of the Card

Normally a chip driver waits to be called. PCIGraphics.card finds a board by an ID table and opens the chip driver by name. That table knows `RadeonHD.chip` but not `RadeonRX.chip`. The RX driver works anyway, because it does not wait.[^patch]

Each driver file contains two `Resident` structures, the tags by which the kernel finds modules to start. One is the library, with priority −128. The other is a small patch module of priority 65, named `CardPatch` for RadeonHD and `RXCardPatch` for RadeonRX. It runs just before the graphics start-up at 63:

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

The patch module first scans PCI for display-class functions and puts the cards that the firmware has already initialized first. Then it opens PCIGraphics.card and replaces two methods of its interface, `FindCard()` and `InitCard()`, at offsets 76 and 80. From now on every search for a card passes through the driver. Cards it does not know go to the original method, so both drivers should get along when they are installed together.

Since nothing else loads the patch, and DOS does not exist yet, **the driver file must be in the kicklayout**. See [Kicklayout and Loader](../02_boot/kicklayout_and_loader.md).

The card list survives a warm start. It is kept as named memory (`RHDCards`, `RXCards`), as is a copy of the video BIOS. After changing a card, do a cold start to be sure that it is read afresh.

---

## Start-Up of the GPU

After power-on a GPU can do little. The driver needs three steps until it can draw: read the tables of the video BIOS, bring up the blocks of the chip and load their microcode, and test whether commands arrive.

The steps with their exits. The names of the messages are those of the drivers; the blocks and the ring test were watched with RadeonRX.chip 2.11:

```mermaid
flowchart TD
    A["Patch module has claimed the card"] --> B{"AtomBIOS image<br/>in named memory?"}
    B -- no --> C["Copy it from the<br/>ROM of the card"]
    C --> E{"Readable?"}
    E -- no --> F["Stop: Could not obtain<br/>the AtomBIOS (HD),<br/>Couldn't get AtomBIOS (RX)"]
    B -- yes --> G{"Does the card look<br/>initialized?"}
    E -- yes --> G
    G -- no --> H["Run the initialization<br/>table: GPU post"]
    G -- yes --> I["Bring up the blocks,<br/>memory controller first,<br/>and load their microcode"]
    H --> I
    I --> K{"Ring test: did the<br/>packet change the<br/>scratch register?"}
    K -- yes --> L["The GPU fetches<br/>and runs commands"]
    K -- no --> M["The debug build logs no<br/>ring test ... succeeded"]
    L -.-> N["Later, RadeonRX only:<br/>video decoder microcode<br/>from SYS:Firmware"]
```

*What the driver does after a failed ring test was not examined; only the missing log line is known.*

### 1. AtomBIOS: Tables of the Video BIOS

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

The command processors, the memory controller and the power controller run *microcode*, programs of the manufacturer that the driver must load after each reset. RadeonHD 3.7 has them inside the driver file. So has RadeonRX, zstd compressed since 1.18; there the power controller loads the microcode of the command processor on request. How RadeonHD loads the latter was not examined.

The video decoder is the odd one out. Its microcode is not in the kickstart part of the driver but in files under `SYS:Firmware`:

| | RadeonHD 3.7 | RadeonRX 2.11 |
|---|---|---|
| Microcode of the video decoder | Not loaded by the chip driver: it has no such path | `SYS:Firmware/amdgpu/polaris1x_uvd.bin`, x = 0, 1, 2 |
| When the video decoder starts | — | First render manager context |

If the files are missing, hardware video decoding on an RX card can fail while everything else works. One more file may turn up there, `SYS:Firmware/radeon/TAHITI_uvd.bin`; which program loads it was not examined.

### 3. Ring Test

When the block `gfx_v8_0` starts, the driver writes a value to a scratch register, submits a packet that changes it, and waits. If the value changes, the GPU has fetched a command from memory and run it.

The debug build then logs "ring test on 0 succeeded in 137 usecs" for the graphics ring and the same for the eight compute rings and an internal one. The time varies from boot to boot; this one is from an emulator. [Reading the Serial Log](radeon_hd_and_rx_drivers.md#reading-the-serial-log) uses this line for a diagnosis.

---

## Rings, Fences and Coherence

A *ring* is a circular buffer for commands. The CPU writes packets and moves the write pointer; the GPU reads and moves the read pointer. The commands of a job lie in a separate command buffer; the ring only receives the address of that buffer.

At the end of each job the GPU writes a sequence number to memory: the *fence*. Waiting for the GPU means comparing this number with the one of your job.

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

Polling is cheap only if the CPU polls its own cache and not a register behind PCI Express. So rings and fences belong in system RAM. Two things are needed for that:[^gart]

- **A GART** (graphics address remapping table), the GPU's address table for system memory. Without it the GPU cannot reach RAM.
- **A coherent machine**, one in which PCI devices see the contents of the CPU caches.

RadeonHD 3.7 fails the first condition. Its log says that GART is "not supported by memory manager yet", and `rhdGARTInit` only prints "is not implemented yet". RadeonRX has a GART of 3072 MiB and uses it on coherent machines; on others it reports "Disabling GART". This gives three cases:

| | RadeonHD 3.7 | RadeonRX, coherent | RadeonRX, not coherent |
|---|---|---|---|
| GART | None | 3072 MiB | Off |
| Rings, fences, command buffers | VRAM | System RAM | VRAM |
| Large copies between RAM and VRAM | CPU | GPU | CPU |

In the last case RadeonRX has extra work: it must flush the card's host data path, one buffer at a time.

### Which Machines Are Coherent

RadeonRX does not test the hardware for this. It decides by the CPU model that `GetCPUInfoTags()` returns for `GCIT_Model`: models above 17 count as coherent, except 19. In the numbers of `exec/exectags.h`:

| CPU | `GCIT_Model` | GART |
|---|---|---|
| PA6T (X1000) | 18 | On |
| 460EX (Sam460) | 19 | Off |
| P50xx (X5000) | 21 | On |
| P10xx (A1222) | 22 | On |

The Sam460 earned its exception. According to the Readme, version 2.3 "disabled GART on platforms that don't have full memory coherency (e.g., Sam460). It causes freezing on those platforms". There is no switch to override the choice.

### Side Effect: Slow Reads from RAM

While a RAM page is bound to the GART, the driver maps it cache-inhibited, that is, the CPU reads it past its caches. It does so through the `mmu` interface and restores the old attributes afterwards. It gets the physical addresses by `StartDMA()` and `GetDMAList()`.

For your code this should mean that a bitmap in system RAM can be slow to read while the GPU uses it, although `TypeOfMem()` says that it is ordinary memory.

---

## The Memory Manager

The RTG core (retargetable graphics) of graphics.library knows one linear block of VRAM. Modern cards have more VRAM than the PCI window shows, the part that the CPU can address: the emulated Polaris card has 2048 MiB behind a window of 256 MiB. So both drivers replace the allocator of the core.

### Four Places for a Buffer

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

### The Life of a Buffer

**Allocation.** The usage flags of a buffer select an ordered list of places, and the first with space wins. If VRAM is full, the least recently used buffers are moved out.

**Lock.** A lock on a buffer in GPU-only VRAM first moves it to a place that the CPU can reach. If that is visible VRAM, the GPU copies the buffer there directly.

**Release.** Memory that the GPU may still read is not freed at once but later, by the task `rx_gc` or `rhd_gc`.

Programs do not always tell the truth about usage, and since 2.9 RadeonRX counts. A buffer that was declared "GPU only" but is locked by the CPU again and again is treated as streaming data.

### Who Copies, and How Fast

Copies are the expensive part. RadeonRX with GART hands them to the command processor if a row is wider than 64 bytes and the whole copy larger than 4096 bytes. RadeonHD 3.7 has no GART. So the CPU does every copy between RAM and visible VRAM, staging buffers included, and the GPU copies only inside VRAM.

How fast the CPU copies depends on its vector unit. Each driver has an AltiVec copy loop, one for the SPE (Signal Processing Engine) of the A1222, and one that uses floating-point registers. The e5500 core of the X5000 has neither AltiVec nor SPE and gets the last one.[^copies]

The practical rule is the same for both: **do not make the CPU read or lock what the GPU draws.** It costs a wait for the whole GPU, then possibly a copy of the buffer.

---

## Waiting for the GPU

A buffer can only be moved or handed to the CPU when the GPU does not use it. The part of the driver that grants such locks, also to 3D drivers, is the *render manager*. Its lock function works in this order:[^boardlock]

1. It takes the RTG core's board lock (`LockBoards()`).
2. If the buffer must move, it waits until the chip is idle and moves the buffer.
3. Only then does it release the board lock.

graphics.library takes the same lock at more than 50 places of its own, so other tasks that draw stop there. The [diagram of a hang](radeon_hd_and_rx_drivers.md#when-the-gpu-hangs) shows what follows if the wait in step 2 does not end.

There are two kinds of wait: for one fence, and for an idle chip. For one fence, the drivers compare like this:[^idlewait]

| | RadeonHD 2.22 and 3.7 | RadeonRX 2.11 |
|---|---|---|
| Polling | 1 µs busy delay, always | 1 µs first, then 20 to 640 µs with a timer wait |
| Timeout argument | Only tested for zero, never counted | Honored |
| Message | None | After 0.2 s "Wait done %u on ring %u timed out. GPU busy", repeated |
| After about 3 s | Still polling | "Ring %u hung. Performing a GPU reset" |

During the timer waits of RadeonRX other tasks can run. The busy delay of RadeonHD keeps the CPU occupied.

### RadeonHD: an Endless Loop

The wait function has two polling loops, one for the case with a timeout and one without. Neither counts. Both leave only when the fence is reached.

All versions examined behave this way: 0.65, 2.22, 3.6 and 3.7 in the release build, and 2.22 and 3.7 in the debug build. The function is installed in all four places that build a render manager context. Its name is `rhdRMCtxR6XXWaitDone`: it serves chips from the R600 on. The X1300 to X1950 (R500) also have separate 2D code, whose waits were not examined.[^endless]

The separate wait for an idle chip starts with a limited loop. After 2,000,000 rounds of 1 µs it prints "wait idle failed. Status:" and register values, in the release build too. But if the last fence is still open after that, it calls the endless wait as well.

### RadeonRX: a Reset That May Not Help

The wait for an idle chip has messages of its own: "Wait idle timed out. GPU busy", then "GFX ring hung. Performing a GPU reset". After either kind of wait the driver runs the soft-reset steps of the Linux code, without its fallback, the full reset. Whether a real card recovers is not known.

A second function, the wait for complete idleness, has a defect on its timeout path: it returns without releasing the mutex of the command processor. Inside the driver only the callback for a restart of the machine passes a timeout to it, so normal use does not reach this path. A 3D driver that does would block all later submissions.[^rxreset]

---

## Pitfalls

### Holding a Bitmap Lock While Waiting for Something Else

```c fragment
/* Wrong: the disk decides how long the buffer stays locked. */
lock = IGraphics->LockBitMapTags(bm, LBM_BaseAddress, &base, TAG_DONE);
IDOS->Read(file, base, size);
IGraphics->UnlockBitMap(lock);
```

```c fragment
/* Right: read first, then upload without a lock of your own. */
if (IDOS->Read(file, buffer, size) == size)
    IGraphics->WritePixelArray(buffer, 0, 0, w * 4, PIXF_A8R8G8B8, &rp, 0, 0, w, h);
```

A lock on a bitmap can hold the buffer in place, and the driver may have to wait for the GPU to grant it. Lock, copy, unlock. Do not call DOS or wait for a signal in between.

### Reading the Target Right after a Blit

`WaitBlit()` habits do not transfer. A finished `BltBitMap()` call means that a command was queued. Reading the target requires a lock, which waits.

---

## Compared with the Linux Drivers

The source of RadeonRX is the Linux driver amdgpu, so a comparison shows best what had to be left out:

| | Linux amdgpu | RadeonRX.chip 2.11 |
|---|---|---|
| Place | kernel | library in the shared address space, runs in the calling task |
| Way from a program to the GPU | submission through the kernel | direct calls of the driver's functions |
| GPU address space | one for each process | one for all |
| End of a job | interrupt | the CPU polls the fence |
| Job that never ends | scheduler with a timeout; reset of the GPU where recovery is enabled | message, soft reset, no full reset |
| Copies | SDMA engine | command processor |

The source is amdgpu, the environment is not. No kernel stands between a program and the GPU, every client shares one GPU address space, and there is no scheduler that kills a job after a timeout.[^linux] A 3D program with a wrong buffer address can overwrite the screen or stop the GPU for all.

---

## References

- RadeonHD.chip 3.7 and 2.22, RadeonRX.chip 2.11: binaries, debug builds and Readme files; RadeonHD.chip 0.65 and 3.6: binaries
- PCIGraphics.card 53.18 and 53.15
- SDK 54.25: `exec/exectags.h`, `interfaces/exec.h` (`mmu` interface, DMA functions)
- x5000-emu, `research/radeon-polaris` (design, emulated card, reconstruction of RadeonRX.chip 2.11), `docs/graphics-drivers.md`

## See Also

- [RadeonHD and RadeonRX](radeon_hd_and_rx_drivers.md) — versions, choice of a card, which driver runs, reading the serial log
- [Graphics Drivers](graphics_drivers.md) — card and chip split, `BoardInfo`
- [Framebuffers and VRAM](framebuffers_and_vram.md) — placement and locking from a program's view
- [Window to Screen](window_to_screen.md) — the compositor, the most frequent client of the driver
- [Acceleration](acceleration.md) — which call reaches the GPU
- [Warp3D Nova](../07_3d/warp3d_nova.md) — the main client of the render manager
- [PCI Express](../01_hardware/x5000/pcie.md) — windows, interrupts, byte order

[^basis]: Sources are the release binaries, the debug builds that ship with the drivers, and their Readme files. Log lines of a running RadeonRX.chip 2.11 come from the emulated Polaris card of the x5000-emu project.
[^patch]: Strings of PCIGraphics.card 53.18; RadeonRX.chip 2.11, 0x010055C4, with the hooks at 0x01005C60 and 0x01005434. RadeonHD.chip 3.7 has the same construction. The names of the memory blocks are strings in both drivers. That both drivers coexist, and that a cold start is needed after a change of cards, are conclusions from this code.
[^atombios]: Strings of RadeonHD.chip 3.7 and RadeonRX.chip 2.11. On the emulated Polaris card the log says "No resident copy of the AtomBIOS found", then "GPU post is not needed".
[^blocks]: Log of the debug build of RadeonRX.chip 2.11 on the emulated Polaris card, also for the ring test. Missing blocks and the loading of microcode: x5000-emu, `research/radeon-polaris/design.md`, strings of both drivers, and RadeonRX.chip, Readme 1.12 and 1.18.
[^fence]: RadeonHD.chip 3.7, 0x01092BE0; RadeonRX.chip 2.11, 0x0102C918.
[^gart]: Strings of both drivers; the decision by CPU model in RadeonRX.chip 2.11, 0x0101DD74–0x0101DFEC; "PCIE GART of 3072M enabled." in the log on the emulated card. Mapping of the pages: reconstruction of 2.11, x5000-emu, `research/radeon-polaris/re`; its effect on CPU reads is our conclusion.
[^manager]: RadeonHD.chip 3.7 debug build, function at 0x0109D75C, which moves a buffer, and Readme 3.1; for RadeonRX.chip 2.11 the reconstruction in x5000-emu, `research/radeon-polaris/re`, and Readme 2.9 for the counting of usage. The VRAM size is from the driver log on the emulated card.
[^copies]: RadeonRX.chip 2.11: reconstruction, as above. RadeonHD.chip 3.7 debug build: 0x0109F654, 0x01083980, 0x0109D75C, functions `cpuCopyToVRAM` and `gpuCopyToVRAM`. Copy loops: x5000-emu, `research/radeon-polaris/re`; RadeonHD, Readme 3.5; RadeonRX, Readme 1.7.
[^boardlock]: RadeonHD.chip 3.7 debug build, 0x0109EC44, idle wait 0x01094600; RadeonRX.chip 2.11, reconstruction; graphics.library 54.248, callers of 0x0104F454 and 0x0104F464.
[^idlewait]: RadeonHD.chip 3.7 debug build, 0x01093008; RadeonRX.chip 2.11, strings and reconstruction. The table: RadeonHD.chip 3.7, 0x01092BE0, and 2.22 debug build, 0x0108F7EC; RadeonRX.chip 2.11, 0x0102C918. What follows the soft reset on a real card is not known.
[^endless]: Release builds: 0.65 at 0x0107F280, 2.22 at 0x01091284, 3.6 and 3.7 at 0x01092BE0; in 0.65, 2.22 and 3.6 the function has 227 instructions each and differs only in offsets, addresses and branch hints. Debug builds: 2.22 at 0x0108F7EC; 3.7, installation at 0x01091E84, wait for an idle chip at 0x01093008 and 0x01094600.
[^rxreset]: Reset: reconstruction of 2.11, x5000-emu, `research/radeon-polaris/re`. Mutex: RadeonRX.chip 2.11, 0x0102BB44 → 0x0102BAE0; the effect on later submissions is our conclusion. Lines without a hang: log on the emulated Polaris card.
[^linux]: Linux: [amdgpu driver core](https://docs.kernel.org/gpu/amdgpu/driver-core.html) for the address space of each process, the interrupt handler and SDMA; [module parameters](https://docs.kernel.org/gpu/amdgpu/module-parameters.html) for the timeout and the reset. RadeonRX: design notes of the emulated Polaris card, x5000-emu, `research/radeon-polaris/design.md`.
