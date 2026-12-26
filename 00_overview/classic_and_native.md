[← Home](../README.md) · [Overview](README.md)

# Classic and Native — AmigaOS 4 on Two Kinds of Machine

<!-- type: reference -->

> **Applies to**: AmigaOS 4.0 to 4.1 FE Update 3, on Classic Amigas with a BlizzardPPC or CyberStormPPC card and on "native" machines, designed for PowerPC: AmigaOne, Pegasos II, Sam440, Sam460, X1000, X5000, A1222

## Overview

AmigaOS 4 runs on two kinds of machine. A **Classic Amiga** is an Amiga 1200, 3000 or 4000 with a PowerPC card: a 68k processor starts it, and the graphics and sound chips of the Amiga, the *custom chips*, are there with their own *chip memory*. A **native** machine, such as the AmigaOne X5000 or the Sam460ex, was designed for the PowerPC and shares nothing with the Amiga but the operating system.

One program file serves both, if it does not assume the hardware of one of them. This article compares the two subsystem by subsystem. If you only want the rules for a portable program, go to [What a Program Must Ask](#what-a-program-must-ask). The machines one by one are in [Hardware Platforms](hardware_platforms.md), unknown terms in the [Glossary](glossary.md).

## The Differences at a Glance

| Question | Classic | Native |
|---|---|---|
| Who starts the computer? | the 68k with the Kickstart 3.x ROM | firmware on the PowerPC |
| Processor | 603e or 604e, 150 to 240 MHz | from the 440EP at 400 MHz to the P5040 at 2.2 GHz |
| Cache on the chip | level 1 only | most with level 2 |
| Main memory | up to 256 MB on a BlizzardPPC | 128 MB to several GB |
| Custom chips, chip memory | yes | no |
| Graphics cards | Zorro cards, PCI Radeon up to R200 | PCI, AGP or PCI Express; Radeon HD and RX in the newer machines |
| 3D interfaces | Warp3D, MiniGL | also Warp3D Nova, OpenGL ES 2, on newer cards |
| USB | host driver for one clock port controller | host drivers for USB 2.0 and 1.1 controllers |

Two words in this table belong to the Amiga. *Zorro* is its own expansion bus. A Classic Amiga has no PCI slots; a *bus board* such as the Mediator adds them, behind Zorro III or, in an Amiga 1200, without any Zorro slot.

Above the hardware the two sides run the same files. The discs of 2014 for Classic, Pegasos II and Sam460ex were compared byte for byte. The files of dos, elf, graphics, Intuition, Warp3D, MUI, the USB stack and the network stack are identical, and so is all of ReAction except two gadget classes ([comparison](../16_updates/final_edition_and_update1.md#the-three-discs-of-2014-are-not-the-same)). What differs is the kernel, the drivers and the way the machine starts.[^overview]

<img src="assets/classic_native_layers.svg" width="960" alt="Layers of AmigaOS 4: programs, ReAction, MUI, Intuition, graphics.library, Warp3D, dos, elf, USB and network stack are common to Classic and native machines; kernel, drivers, start and hardware are separate">

*The upper half is one set of files; the split begins at the kernel and the drivers. The following sections go through it, beginning at the power switch.*

## Boot

A Classic Amiga starts twice. The 68k comes up with Kickstart 3.x from its ROM and begins the `S:Startup-Sequence` of the boot partition. That script runs `C:BootLoader`, a 68k program, which loads the PowerPC kernel and hands the machine over. Then the same script runs again, this time on the PowerPC.

A native machine has no second operating system to lean on. Its firmware reads the boot disk with drivers of its own. That removes the detour and adds a dependency: a new disk controller needs a driver in up to three places, in the firmware, in the Kickstart and on the disk.

The two chains side by side:

```mermaid
flowchart TB
    subgraph NA["Native machine"]
        direction TB
        N1["Firmware on the PowerPC:<br/>U-Boot, Open Firmware or CFE"] --> N2["amigaboot, amigaboot.of or the SLB"]
        N2 --> N3["Kickstart/loader or loader.of"]
        N3 --> N4["PowerPC kernel"]
        N4 --> N5["S:Startup-Sequence, once"]
        N5 -.->|"warm reset"| N1
    end
    subgraph CL["Classic Amiga"]
        direction TB
        C1["68k: Kickstart 3.x from the ROM"] --> C2["S:Startup-Sequence,<br/>first run, on the 68k"]
        C2 --> C3["C:BootLoader, a 68k program:<br/>loads the PowerPC kernel"]
        C3 --> C4["Hand-over:<br/>the 68k is held in reset"]
        C4 --> C5["PowerPC kernel"]
        C5 --> C6["S:Startup-Sequence,<br/>second run, on the PowerPC"]
        C6 -.->|"warm reset:<br/>image in memory"| C5
    end
```

*On a Classic Amiga a complete 68k system runs before the first PowerPC instruction; a native machine reaches the kernel through its firmware alone. The dotted arrows show where a warm reset starts again.*

| Aspect | Classic | Native |
|---|---|---|
| First program | Kickstart 3.x in ROM, on the 68k | the firmware |
| Loader | `C:BootLoader` | `amigaboot`, `amigaboot.of` or, on the first AmigaOnes and the Sam boards, the Second-Level Booter (SLB) in the boot blocks; then `Kickstart/loader` or `loader.of`. Per machine: [Boot by Machine](../02_boot/boot_by_machine.md) |
| Kernel options | argument of `BootLoader` | variable of the firmware |
| `S:Startup-Sequence` | runs twice | runs once |
| Warm reset | returns to AmigaOS 4 from the image in memory | starts at the firmware |

**Firmware.** AmigaOne, Sam, X5000 and A1222 have U-Boot, the Pegasos II has Open Firmware, and the X1000 has the Common Firmware Environment (CFE). The kernel gets values from it, for example the bus clock on the X5000. On a Classic Amiga it works with addresses and with strings in the ROM.

**Kicklayout.** This text file lists the kernel and the modules to load. A native machine has one, `Kicklayout`. The Classic disc has one per model: `KickLayout-A1200`, `-A3000`, `-A4000` and `-A4000T`.

**Startup-Sequence.** From `SetPatch` on, the script is nearly the same on both sides. Only the Classic one has `BindDrivers`, the command that starts drivers for Zorro cards; FE Update 3 repaired it according to its change log.

On the X5000 the chain has seven stages, the first three on a memory card that no disk tool shows. [From Power-On to Workbench](../02_boot/boot_overview.md) walks through them, and [Firmware and amigaboot](../02_boot/firmware_and_amigaboot.md) describes the hand-over.[^boot]

## Kernel and Processor

Every machine has its own kernel file, with the same version number and the same `IExec` interface. Of the processors in a machine, AmigaOS 4 uses one: the 68k of a Classic Amiga is held in reset, and the other cores of a native chip with two or four stay unused. What a program can notice are the edges of the processor.

| Aspect | Classic | Native |
|---|---|---|
| CPU family | `60X` | `7X0`, `74XX`, `4XX`, `PA6T`, `E5500`, `E500` |
| Vector unit | none | AltiVec on G4, compatible unit on the PA6T; none on the others |
| Floating point | hardware | hardware; **emulated** on the A1222 |
| `Disable()` | also writes to a custom chip register over the bus | processor register only |

"Native" is not one target. The step from a Sam440 to an X5000 is, in our judgment, larger than the step from a CyberStormPPC to a Sam440: a 64-bit core, a cache line of 64 bytes instead of 32, another interrupt controller. A binary for the common part runs everywhere. One built with `-mcpu=e5500`, or with AltiVec code outside a guarded path, does not, and the reason differs from machine to machine. The [table of compiler options](../17_powerpc/powerpc_for_os4.md#64-bit-cores-in-a-32-bit-system) says which are safe.

Two differences concern only programs that work close to the processor:

- **Floating-point registers of a new task.** On Classic the unit is on from the start, and the registers hold zeros or random values. On native machines it is off until the task uses it, and then the registers hold the values of the last user.
- **Trap handlers.** `SetTaskTrap()` installs a function that is called when the task causes an exception. All classes work on Classic (exec 53.70) and on the Pegasos II and Sam460ex (54.30). On the X5000, handlers for program exceptions are [broken](../13_diagnostics/known_defects.md#k8-program-exceptions-jump-to-address-0) in 54.30 and 54.57.[^kernel]

## Memory

`AllocVecTagList()`, its types and virtual addresses work the same everywhere, but the bottleneck is reversed. A Classic system runs out of **memory** and has addresses left. An X5000 with 4 GB runs out of **addresses** first: all programs share one 32-bit address space, and the primary heap gets 1.5 GiB of it.

Large data therefore belongs in an *extended memory object* (`ASOT_EXTMEM`), memory of which the program maps a window. On native machines this is the way to use more than the shared address space. On a Classic machine with 256 MB it gains little, and the same program needs the small-memory path that it should have anyway.

| Aspect | Classic | Native |
|---|---|---|
| Speed | accelerator RAM fast, Zorro and mainboard RAM slow | one class of main memory |
| `MEMF_CHIP` | real memory for the custom chips, at most 2 MB | treated as `MEMF_SHARED` |
| Paging | to Zorro III RAM first, then to a swap partition | to a swap partition, not on every machine |
| Page 0: not mapped | `AllowBasePageAccess` maps it | no such option in the kernels from 53.89 on |

**Slow memory.** The Classic kernel uses Zorro RAM as swap space. The RAM on the mainboard lies idle. The option `NORAMPAGER` turns both into ordinary system memory, slower than the memory of the accelerator ([memory after the start](../02_boot/classic_start_and_memory.md#memory-after-the-start)).

**`MEMF_CHIP`.** On both sides `AllocMem()` accepts the flag and `AllocVecTags()` refuses it. That `AllocMem()` succeeds says nothing about custom chips.

**Paging on native machines.** The X5000 does not page, nor does the X1000 with exec 54.x: their kernels do not start the pager.

**Page table.** This is the kernel's list of which address belongs to which memory page. A program can never write to it. It can read it on Classic, the Pegasos II and the Sam460ex; on the X5000 with 54.30 it is protected.

One rule holds on both sides without exception: only `MEMF_EXECUTABLE` memory can be executed, and `SetMemoryAttrs()` cannot add the right later.[^memory]

## Caches and Address Translation

The size of the cache line is a common trap in native ports. A cache line is the block in which the processor moves memory into its cache: 32 bytes on Classic and most native machines, 64 on the X5000 and the X1000. The instruction `dcbz` clears one line. Code that clears memory with it in steps of 32 bytes is correct on every Classic card. On the X5000 it destroys data. Ask for the value with `GCIT_CacheLineSize`.

Address translation, from the addresses of a program to those of the memory chips, is the kernel's business. Its variety explains why there is a kernel for each machine. All of them give the tasks one address space with pages of 4 KB, but the tables behind it differ:

| Machine | How the processor finds a page |
|---|---|
| Classic | hashed page table of 8 MB; block registers (BAT) for kernel and I/O |
| AmigaOne, Pegasos II | hashed table and BAT |
| X1000 | hashed table with segment buffer |
| Sam440, Sam460 | translation buffer (TLB) filled by software |
| X5000 | one flat table of 8 MiB, searched by software |

[Memory Management Unit](../17_powerpc/mmu.md) explains these terms. On a Classic Amiga the kernel also uses a page fault for a purpose that was not seen on native machines: with a Mediator 1200 it moves the window through which the processor sees the PCI cards.

Device registers must not be cached. On Classic these are the custom chips, Zorro and the bus board; on native machines the registers of the system-on-chip (SoC, processor and controllers in one chip) and the PCI windows.[^caches]

## Interrupts and Time

The vertical blank is the interrupt at the end of each displayed picture. On a Classic Amiga it comes from the chips. A native machine imitates it, and although `VBlankFrequency` says 50 there too, the real rate is another one: under emulation we counted 63 and 70 calls per second on the X5000 and about 33 on the Pegasos II, and none within 2 seconds on the Sam460ex. An animation that counts vertical blanks runs at a different speed on each.

For measuring time use `ReadEClock()` and its return value, the number of ticks per second. It differs between machines:

| Machine | Ticks per second of `ReadEClock()` |
|---|---|
| Classic | measured against the timer chip (CIA) at boot |
| X5000/20 | 25 MHz, from the firmware |
| Pegasos II | 33.3 MHz |
| Sam460ex | 1150 MHz, the clock of the CPU |

A task runs for 50 ms before another one of the same priority gets its turn, on both sides; on the Sam460ex it is 29 ms, see [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md#the-quantum-is-50-ms). All native rates and clocks in this section come from emulated machines; real boards may differ.

A driver meets another difference. The interrupt numbers 0 to 15, named in `hardware/intbits.h`, are real sources of the custom chips on a Classic Amiga. On a native machine they are mostly empty, and the vertical blank (`INTB_VERTB`) is imitated. The lines of the native interrupt controller have the numbers from 16 on.[^interrupts]

| Aspect | Classic | Native |
|---|---|---|
| Servers from `AddIntServer()`, called with a context pointer | also 68k servers, run in emulation | PowerPC code |
| Numbers from 16 | not used by the PCI drivers of the kernel | lines of the interrupt controller |
| `MapInterrupt()` of a PCI card | always 3 (`PORTS`), with Mediator, Prometheus and Firestorm | a number for each line |
| Who shares the interrupt | all PCI cards, one chain | cards on the same line |

## Graphics

Both sides use the same graphics.library, with Picasso96 inside, the system for graphics cards. A Classic Amiga can still show a planar screen, whose pixels are spread over several bit planes, through its chips. To a PCI card behind a bus board and Zorro III it moves about 8 to 10 MB/s, by the claim of the publisher, so copying whole frames from main memory is out of the question.

| Aspect | Classic | Native |
|---|---|---|
| Path to the card | bus board behind Zorro III | PCI, AGP, PCI Express |
| Planar screens | displayed by the chips, `graphics68k.kmod` | no hardware; old mode IDs can be mapped to card modes |
| `CompositeTags()` accelerated on | Radeon up to R200 | Radeon R100 and R200, Radeon HD, Radeon RX |
| Help with copying | blitter for chip memory | DMA in the SoC, AltiVec copies |

`CompositeTags()` draws with transparency and scaling. It also has a software path, so it works without such a card. The machines with DMA (direct memory access, copying without the processor) for graphics are Sam440, Sam460, X1000 and, from FE Update 3, the X5000.

**Drivers.** All FE discs have `ATIRadeon`, `3dfxVoodoo` and `3DLabsPermedia2`. The Classic disc adds 12 card and 8 chip drivers for Zorro and `CVisionPPC.card`, and has no `RadeonHD.chip`. The native discs add `RadeonHD` (Sam460, X5000) and `siliconmotion502` (Sam460). Drivers for newer Radeon HD and RX cards are sold separately.

**What newer cards add.** A Radeon HD or RX executes shader programs; its drivers draw everything with them, and Warp3D Nova gives your program access to the same units. A card with gigabytes of video memory can hold every bitmap of the desktop. The CPU sees only a part of that memory through its window, so the rule that a locked bitmap is a pointer into video memory is weaker than on older cards ([Framebuffers and VRAM](../06_graphics/framebuffers_and_vram.md)).

**What FE Update 3 adds.** graphics.library 54.256 copies with the DMA controller of the X5000 when exec 54.46 or later and `fsldma.resource` are present, and [FE Update 3](../16_updates/update3.md) added 4K modes.

A program gets all this without a test if it keeps its bitmaps in video memory and calls `BltBitMapTags()` and `CompositeTags()`. It loses it, on both kinds of machine, when it draws pixels with the CPU into a locked bitmap.[^graphics]

## 3D Graphics

Warp3D runs on both kinds of machine, its successor Warp3D Nova only on native ones. An old PCI Radeon in a Sam440 and the same card behind a Mediator run the same driver; only the bus and the processor differ. Warp3D and MiniGL are therefore the interfaces that reach everybody. Nova and OpenGL ES 2 need a newer Radeon, and the Classic disc has no driver for any card that they support.

| Interface | Classic | Native |
|---|---|---|
| Warp3D, MiniGL | Voodoo 3, 4, 5; Radeon R100, R200; Permedia 2 | the same cards; Radeon HD and RX with commercial drivers |
| Warp3D Nova, OpenGL ES 2 | – | Radeon HD of the Southern Islands family, Radeon RX 400 and 500 |
| What to expect | fixed functions, small textures over a slow bus | shaders, large buffers |

The same Warp3D libraries and five hardware drivers are on all four FE discs; the X5000 disc has newer builds of some. The driver for the Permedia 2 is called "beta".[^threed]

## Sound

Play sound through AHI, the sound system of AmigaOS 4. On a Classic Amiga, Paula, the sound chip of the Amiga, is the one a program can count on. On an X5000 it can count on nothing: sound comes from a card or a USB device. AHI hides the difference.

Old programs use `audio.device`, with the interface of 3.x. On Classic, version 53.2 programs Paula, and its samples must lie in chip memory. On native machines, version 53.3 is only a layer above AHI and takes samples from any memory.

Every disc has the AHI drivers `device.audio` and `filesave.audio`. The Classic disc adds `paula.audio` (68k code), a driver for the ESS Solo-1, and helper files for Zorro sound cards. The native discs add eight or more PCI drivers, among them SB128, Envy24, CMI8738 and the AC97 of the VIA chips, and SM502 on the Sam460.[^sound]

## Storage

On a Classic machine the IDE port runs in PIO (programmed I/O) mode 0, and the processor copies every word itself. On-board SATA moves data by DMA in requests of 128 KiB. So on native machines the size of a request matters, and on a Classic machine each byte costs processor time. Large sequential requests are right for both.

| Aspect | Classic | Native |
|---|---|---|
| On-board | IDE; SCSI of the CyberStorm; floppy | SATA in the SoC (X5000, Sam460), IDE with DMA (Pegasos II, AmigaOne) |
| PCI controllers | `sii0680`, `sii3112`, `sii3114`, `sii3512`, no start from them | the same, and more |
| Optical drives | at IDE or SCSI | SATA, IDE or USB |
| Not supported | SCSI of the BlizzardPPC and of the A4000T | floppy drives |

**Boot partition.** On Classic it must lie in the first 4 GiB and have a file system that the 68k can use. On a native machine it must be one that the firmware or `amigaboot` can read. A CD drive at the CyberStorm can start the Classic disc.

**File systems.** FFS, CDFileSystem, CrossDOS and NTFS are on every FE disc; CDFileSystem reads ISO and audio discs. SFS and JXFS are on the Classic, Pegasos II and Sam460ex discs, for the last two in the Kickstart. The Classic disc has FFS and SFS a second time in `L:`. NGFileSystem is on the X5000 disc.

**Floppy.** The Kicklayouts of the Pegasos II, Sam460ex and X5000 discs have no `trackdisk.device`.[^storage]

## USB, Network, Input

The USB stack, Roadshow with its `bsdsocket.library` and input.device are the same files with the same raw key codes. The difference is how much hardware stands behind them.

**USB.** A Classic Amiga has one driver, `highway.usbhcd` 1.7, for a controller at the clock port, a small connector on the mainboard, and no USB 2.0. Native machines have three: `ehci` for USB 2.0, since 4.1 Update 3, and `ohci` and `uhci` for USB 1.1. The X5000 has two EHCI controllers in its SoC. Isochronous transfers, used for sound and video, are in the interface since FE Update 2. The EHCI driver has them from FE Update 3 on, which was not tested; for Classic no driver was found.

**Network.** Few drivers are on the discs:

| Aspect | Classic | Native |
|---|---|---|
| Drivers on the FE disc | `rtl8029`, `usbadm8511`, PPP | also `rtl8139`, `rtl8169`, `eth3com`, `via-rhine`; `ppc460ex_eth` on the Sam460 |
| On-board port | none | Sam460, Pegasos II (100 Mbit), X5000 |

The driver for the port of the X5000 is of 2018 and not on the disc. Zorro network cards need a driver that is not on the disc either: a NetInterfaces description for an Ariadne card has been in `Storage` since 4.0, its driver has not.

**Keyboard, mouse, game controllers.** A Classic Amiga has its own keyboard and game port, and USB with a Highway. Native machines use USB, and the Pegasos II also PS/2. Games on Classic reach a controller through `gameport.device` and `lowlevel.library`; on native machines it is a USB device or hangs at the game port of a sound card. `gameport.device` is in the Kicklayout of Classic and the Pegasos II and missing on the Sam460ex and the X5000. AmigaInput has nearly the same drivers on all discs, but whether it serves the ports of the Amiga was not examined.

The keyboard is the difference that reaches your users. An Amiga keyboard has no Insert, Page Up, Page Down, Home, End, F11, F12, Print Screen, Break or Menu key. Give every function on such a key a second way to reach it.[^input]

## 68k Programs

A Classic Amiga has a 68k on its board and does not use it. The processor is held in reset, and old programs run in the same emulation as on every other machine: an interpreter in the kernel and Petunia, a translator, whose 53.6 is the same file on the Classic and the X5000 disc. The 603e or 604e thus imitates a chip that sits next to it, while the faster native machines should be far ahead.

A program that writes to 0xDFF000 reaches real registers on a Classic Amiga and nothing on a native one. That does not make it work: it still runs in a translator, with virtual memory, under an operating system that owns the chips. 68k drivers for Zorro cards are a different matter. The system itself loads them on a Classic Amiga ([68k Code and Petunia](../04_executables/petunia_68k.md)).[^m68k]

## Releases and Updates

Versions 4.0 and 4.1 came to Classic later than to native machines. Since the Final Edition, each update has a kernel for it:

| Release | Classic | Native |
|---|---|---|
| 4.0 | 30 November 2007 | December 2006, for the AmigaOne |
| 4.1 | May 2011, with Update 2 | from 2008 |
| Updates 3 to 5 | own kernel | own kernels |
| Update 6 | no folder of its own | five folders |
| FE Update 1 | kernel | kernels for all but the X5000 and the A1222 |
| FE Updates 2 and 3 | kernel | kernels for all but the A1222 |

Besides the kernels, the three FE updates brought Classic a newer `BootLoader` and BootVGA (both in FE Update 1) and `p96Config`, and native machines new loaders and drivers for the X5000.

Development went on mainly for native machines: graphics, DMA, isochronous USB and SATA were extended until 2025. The Classic modules for USB, Zorro and the custom chips date from 2004 to 2016.

A fix for Classic does not always come early. The memory allocator of the BlizzardPPC was broken from kernel 53.80 to 54.28 according to the change log, that is, in the whole time of FE Update 1; see [Known Regressions](../16_updates/regressions.md). Which machines each package serves is in the [Release Matrix](../16_updates/release_matrix.md#which-machines-a-package-serves).[^updates]

## What a Program Must Ask

A program that runs on both kinds of machine asks for the property it needs, never for the machine:

| Before you | Ask | Not |
|---|---|---|
| use custom chips or `MEMF_CHIP` | `GetMachineInfoTags(GMIT_Extensions, ...)`, the word `classic.customchips` | `AvailMem(MEMF_CHIP)`, `TypeOfMem()`, `ChipRevBits0`, the machine type |
| use AGA features | the word `classic.aga` | the machine name |
| use a PCI card | `FindDevice()` on the `pci` interface | the word `bus.pci`: it is constant on Classic |
| execute AltiVec code | `GCIT_VectorUnit` | the CPU family |
| use `dcbz` | `GCIT_CacheLineSize` | 32 |
| choose a compositing effect | the result of `CompositeTags()` for a small test | the machine, the card name |
| use Nova or OpenGL ES 2 | open the library **and** create a context | the presence of the file |
| convert ticks to seconds | the return value of `ReadEClock()` | 709,379 or 25,000,000 |
| allocate a large cache | the allocation itself, plus a user setting | `AvailMem(MEMF_LARGEST)` |
| play sound | AHI, with the default unit | `audio.device` with fixed memory types |

The old ways to look for custom chips give wrong answers, because AmigaOS 4 tries not to disturb old code. Every wrong method in the first row says "yes" on an X5000, a Pegasos II and a Sam460ex, and there is no custom chip on any of these boards. `AvailMem(MEMF_CHIP | MEMF_TOTAL)` returns the size of all memory, `TypeOfMem()` sets the `MEMF_CHIP` bit for an ordinary block from `AllocMem()`, and `ChipRevBits0` answers 0x1F, a complete AGA chip set. Only the feature string is honest: on the X5000 it reads `bus.pci bus.pcie`. The strings of the Classic kernels, and a complete program that asks, are in [Programming a Classic Amiga](../14_driver_development/machine_classic.md#example-asking-about-the-machine).[^agalie]

## What a Program Must Never Assume

These assumptions follow from the tables above. All of them hold on some machine, which is why a test on your own does not find them.

| Assumption | Fails on |
|---|---|
| There is a gigabyte of memory | Classic, Sam440 |
| Memory is all equally fast | Classic with `NORAMPAGER` |
| Reading from the screen is cheap | all; worst behind Zorro |
| A frame can be copied from main memory in time | Classic with a bus board |
| My interrupt server is alone on its line | Classic with PCI, shared lines on native machines |
| The vertical blank has 50 Hz | native machines |
| The hardware of the Amiga is absent on AmigaOS 4 | Classic |
| The hardware of the Amiga is present if the CPU is slow | Sam440, AmigaOne |
| The 68k can take over some work | all |
| USB works at 480 Mbit/s | Classic; OHCI and UHCI controllers |
| A window fits in 1024 × 768, or 24-bit color is there | Classic on the custom chips |
| "It runs on my X5000" | everything else |

## Choosing a Target

| Program | Useful target |
|---|---|
| Tool, editor, network client | the common part of all machines. The code needs no run-time check for the platform; trying the program on more than one machine is still worth it, see [Choosing a Machine for Development and Tests](hardware_platforms.md#choosing-a-machine-for-development-and-tests) |
| Player, viewer | the common part, with a setting for quality and cache size |
| Game with Warp3D | runs on both kinds; small textures as an option |
| Game with Nova or OpenGL ES 2 | native machines with a Radeon HD or RX; say so |
| Image or video processing | AltiVec and scalar path, extended memory objects; expect a factor of more than ten in clock rate between the machines |
| Chip set demo, tracker for Paula | Classic only |

## Not Known

No speed comparison between the two kinds was made here; the only speeds of Classic buses are statements of the publisher. Which third-party drivers extend a Classic system beyond the disc was not collected. The A1222 has no kernel in any archive examined, so what the tables say about it rests on published sources.

## References

- Discs: 4.0 for Classic (52.21), 4.1 Update 2 for Classic (53.46), Final Edition for Classic (53.71), Sam460ex (53.58), Pegasos II (53.54), X5000 (53.25): modules, Kicklayouts, `S:Startup-Sequence`, Classic FAQ 3.4
- Archives of 4.1 Updates 3 to 6 and FE Updates 1 to 3: folders per machine, change logs
- SDK 54.25: `expansion/expansion.h`, `exec/exectags.h`, `libraries/keymap.h`; autodocs `expansion.doc/GetMachineInfo`, `exec.doc/AllocMem`

## See Also

- [Classic Amiga with a PowerPC Card](../01_hardware/classic/classic_powerpc.md): the machine; [Start and Memory](../02_boot/classic_start_and_memory.md): how the hand-over and the memory classes work
- [Programming a Classic Amiga](../14_driver_development/machine_classic.md): chip memory, interrupts, 68k drivers and buses
- [Hardware Platforms](hardware_platforms.md): the machines one by one
- [Release Matrix](../16_updates/release_matrix.md): which package contains what
- [PowerPC for AmigaOS 4](../17_powerpc/powerpc_for_os4.md): differences between the CPUs
- [Memory Management Unit](../17_powerpc/mmu.md), [Caches and DMA](../17_powerpc/caches_and_dma.md): the processors in detail
- [AmigaOS 4 for 3.x Programmers](os4_for_3x_programmers.md): porting

[^agalie]: Asked on the emulated X5000, Pegasos II and Sam460ex with exec 54.30; all three answered in the same way. The feature string comes from `GetMachineInfoTags()` with `GMIT_Extensions`, `expansion.doc/GetMachineInfo`.
[^overview]: The files were compared on three discs, not on every native machine. Processors and clocks: published sources, listed in [Hardware Platforms](hardware_platforms.md#the-machines). Classic memory: the Classic FAQ 3.4 on the disc. Drivers: the discs. Cards for the 3D interfaces: [3D Overview](../07_3d/3d_overview.md#which-card-runs-what).
[^boot]: The discs with their Kicklayouts and scripts, and `BootLoader.doc`. Which machine has which firmware: published sources, see [Hardware Platforms](hardware_platforms.md#the-machines).
[^kernel]: Kernel files of the discs and archives. Families: `exec/exectags.h` and [PowerPC for AmigaOS 4](../17_powerpc/powerpc_for_os4.md#families). FPU registers and traps: tested on the emulated Classic Amiga (exec 53.70), Pegasos II, Sam460ex and X5000; see [Floating Point](../17_powerpc/floating_point_and_vectors.md#the-kernel-and-the-fpu-registers) and [Exceptions](../17_powerpc/exceptions_and_privilege.md#the-program-exception). `Disable()`: disassembly of the Classic kernel 53.16, tried with 53.70; the rules for the X5000 are in [Interrupts and Timing on the X5000](../14_driver_development/x5000_interrupts_and_timing.md#disable).
[^memory]: Classic: disassembly of the kernels 53.16 and 53.89, `BootLoader.doc`, the Classic FAQ, and measurements with exec 53.70. `MEMF_CHIP`: `exec.doc/AllocMem`; it and the right to execute were tried on all four emulated machines. Page table: one program read it, another wrote to it, and the store raised an exception on Classic, Pegasos II and Sam460ex. Paging on the X5000 and X1000: resident tags of the kernels, see [Virtual Memory and Pager](../03_exec/virtual_memory_pager.md). The heap of 1.5 GiB was measured on the emulated X5000. `AllowBasePageAccess`: strings in the kernel files; among the native ones only the 53.70 of the Pegasos II disc has it.
[^caches]: Disassembly of the kernels 53.16 and 53.89. Cache lines: published processor data, measured only on the emulated X5000; see [Caches](../17_powerpc/powerpc_for_os4.md#caches) and [Caches and DMA](../17_powerpc/caches_and_dma.md).
[^interrupts]: Classic: disassembly of the kernel 53.16. Native: measured on the emulated X5000; vertical blank, time base and time slice also on the emulated Pegasos II and Sam460ex. More in [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md#interrupt-numbers).
[^graphics]: Drivers: the discs. Bus speed and compositing on Classic: the Classic FAQ on the disc. Native machines: [Graphics Drivers](../06_graphics/graphics_drivers.md#when-which-driver-applies) and [Acceleration](../06_graphics/acceleration.md#dma-and-vector-units). 4K modes: files of FE Update 3.
[^threed]: The four FE discs and the Classic FAQ; cards of native machines: [3D Overview](../07_3d/3d_overview.md).
[^sound]: Driver files on the discs and the two versions of `audio.device`; the X5000 is described in [Sound](../09_devices/ahi_audio.md).
[^storage]: Classic: disc, FAQ and installation notes. X5000: [Block Storage](../09_devices/block_storage.md) and [CD and Optical](../09_devices/cd_and_optical.md).
[^input]: Drivers and Kicklayouts of the discs; [USB Stack](../09_devices/usb_stack.md#host-controllers), [4.0 to Update 6](../16_updates/os40_to_update6.md), [SANA-II Drivers](../10_networking/sana2_drivers.md). Missing keys: `libraries/keymap.h`, comment "Not on classic keyboards".
[^m68k]: Files of the discs and the disassembled kernels. No speeds were compared; "far ahead" is our conclusion from the clock rates.
[^updates]: Folders, kernels and change logs in the update archives. Dates and prerequisites: [Release Matrix](../16_updates/release_matrix.md).
