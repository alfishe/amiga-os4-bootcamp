[← Home](../README.md) · [Overview](README.md)

# Classic and Native — One Program File, Two Kinds of Amiga

<!-- type: reference -->

> **Applies to**: AmigaOS 4.0 to 4.1 FE Update 3, on Classic Amigas with a BlizzardPPC or CyberStormPPC card and on "native" machines, designed for PowerPC: AmigaOne, Pegasos II, Sam440, Sam460, X1000, X5000, A1222

Ask an X5000 which chip set it has, the way programs have always asked, and `ChipRevBits0` answers 0x1F: a complete AGA chip set. `AvailMem()` declares all of its memory to be chip memory. There is no custom chip anywhere on that board.[^agalie]

The answers are wrong because AmigaOS 4 runs the same program file on two kinds of machine and tries not to disturb old code on either. On one side stands an Amiga 1200, 3000 or 4000 with a PowerPC card, a 68k that starts the computer, and real chip memory. On the other stand machines that share nothing with the Amiga but the operating system. One binary serves both, as long as it asks the right questions. If you only want those questions, go to [What a Program Must Ask](#what-a-program-must-ask); the sections before it show where the two worlds really differ, and where they do not.

## What They Share and What They Do Not

| Question | Classic | Native |
|---|---|---|
| Who starts the computer? | the 68k with the Kickstart 3.x ROM | firmware on the PowerPC |
| Processor | 603e or 604e, 150 to 240 MHz, level 1 cache only on the chip | from the 440EP at 400 MHz to the P5040 at 2.2 GHz, most with level 2 cache |
| Main memory | up to 256 MB on a BlizzardPPC | 128 MB to several GB |
| Custom chips, chip memory | yes | no |
| Graphics | custom chips, Zorro cards, PCI Radeon up to R200 behind a bus board | PCI, AGP or PCI Express; the newer machines Radeon HD and RX |
| 3D interfaces | Warp3D, MiniGL | also Warp3D Nova, OpenGL ES 2, on newer cards |
| USB | host driver for one clock port controller | host drivers for EHCI (USB 2.0), OHCI and UHCI (USB 1.1) controllers |

Above the hardware the two sides run the same files. On the discs of 2014 for Classic, Pegasos II and Sam460ex, the files of dos, elf, graphics, Intuition, Warp3D, MUI, the USB stack, the network stack and all of ReAction except two gadget classes are the same byte for byte ([comparison](../16_updates/final_edition_and_update1.md#the-three-discs-of-2014-are-not-the-same)). What differs is the kernel, the drivers and the way the machine starts.[^overview]

<img src="assets/classic_native_layers.svg" width="960" alt="Layers of AmigaOS 4: programs, ReAction, MUI, Intuition, graphics.library, Warp3D, dos, elf, USB and network stack are common to Classic and native machines; kernel, drivers, start and hardware are separate">

*The upper half is one set of files; the split begins at the kernel and the drivers. The following sections go through it, beginning at the power switch.*

## Boot: A Classic Amiga Starts Twice

On a Classic Amiga the 68k comes up with Kickstart 3.x from its ROM and begins the `S:Startup-Sequence` of the boot partition. That script runs `C:BootLoader`, a 68k program, which loads the PowerPC kernel and hands the machine over. Then the same script runs again, this time on the PowerPC.

A native machine has no second operating system to lean on. Its firmware reads the boot disk with drivers of its own, which removes the detour and adds a dependency: a new disk controller needs a driver in up to three places, in the firmware, in the Kickstart and on the disk. On the X5000 the chain has seven stages, the first three on a memory card that no disk tool shows; [From Power-On to Workbench](../02_boot/boot_overview.md) walks through them, and [Firmware and amigaboot](../02_boot/firmware_and_amigaboot.md) describes the hand-over.[^boot]

| Aspect | Classic | Native |
|---|---|---|
| First program | Kickstart 3.x in ROM, on the 68k | U-Boot (AmigaOne, Sam, X5000, A1222), Open Firmware (Pegasos II), Common Firmware Environment (CFE, X1000) |
| Loader | `C:BootLoader`, started from `S:Startup-Sequence` | `amigaboot` or `amigaboot.of`, then `Kickstart/loader` or `loader.of` |
| Kicklayout, the text file that lists kernel and modules | one per model: `KickLayout-A1200`, `-A3000`, `-A4000`, `-A4000T` | one: `Kicklayout` |
| Kernel options | argument of `BootLoader` | variable of the firmware |
| Hardware description | addresses, strings in the ROM | the kernel gets values from the firmware, for example the bus clock on the X5000 |
| `S:Startup-Sequence` | runs twice; has `BindDrivers`, repaired by FE Update 3 according to its change log | runs once, no `BindDrivers`; from `SetPatch` on nearly the same script |
| Warm reset | returns to AmigaOS 4 from the image in memory | starts at the firmware |

## Kernel: One Interface, a File per Machine

Every machine has its own kernel file with the same version number and the same `IExec` interface. What a program can notice are the edges of the processor.

| Aspect | Classic | Native |
|---|---|---|
| CPU family | `60X` | `7X0`, `74XX`, `4XX`, `PA6T`, `E5500`, `E500` |
| Vector unit | none | AltiVec on G4, compatible unit on the PA6T; none on the others |
| Floating point | hardware | hardware; **emulated** on the A1222 |
| Processors used | one; the 68k is held in reset | one, also on chips with two or four cores |
| FPU registers at the start of a task | on; zeros or random values | off until used; then the values of the last user |
| Trap handlers from `SetTaskTrap()` | all classes work (exec 53.70) | work on Pegasos II and Sam460ex (54.30); on the X5000 [broken for program exceptions](../13_diagnostics/known_defects.md#k8-program-exceptions-jump-to-address-0) in 54.30 and 54.57 |
| `Disable()` | also writes to a custom chip register over the bus | processor register only |

"Native" is not one target. The step from a Sam440 to an X5000 is, in our judgment, larger than the step from a CyberStormPPC to a Sam440: a 64-bit core, a cache line of 64 bytes instead of 32, another interrupt controller. A binary for the common part runs everywhere. One built with `-mcpu=e5500`, or with AltiVec code outside a guarded path, does not, and the reason differs from machine to machine. The [table of compiler options](../01_hardware/powerpc_for_os4.md#64-bit-cores-in-a-32-bit-system) says which are safe.[^kernel]

## Memory: What Runs Out First

`AllocVecTagList()`, its types and virtual addresses work the same everywhere, but the bottleneck is reversed. A Classic system runs out of **memory** and has addresses left. An X5000 with 4 GB runs out of **addresses** first: all programs share one 32-bit address space, and the primary heap gets 1.5 GiB of it. Large data belongs in an extended memory object, of which the program maps a window. On a Classic machine the same program needs the small-memory path that it should have anyway.

| Aspect | Classic | Native |
|---|---|---|
| Speed classes | accelerator RAM fast; Zorro RAM slow, used as swap; mainboard RAM slow, idle without `NORAMPAGER` | one class of main memory |
| `MEMF_CHIP`: accepted by `AllocMem()`, refused by `AllocVecTags()` | real memory for the custom chips, at most 2 MB | treated as `MEMF_SHARED` |
| Page table: never writable for a program | readable | readable on the Pegasos II and Sam460ex, protected on the X5000 with 54.30 |
| Paging | to Zorro III RAM first, then to a swap partition | to a swap partition only; not on the X5000, nor on the X1000 with exec 54.x, whose kernels do not start the pager |
| Extended memory objects (`ASOT_EXTMEM`) | little to gain with 256 MB | the way to use more than the shared address space |
| Page 0: not mapped | `AllowBasePageAccess` maps it | no such option in the kernels from 53.89 on |

One rule holds on both sides without exception: only `MEMF_EXECUTABLE` memory can be executed, and `SetMemoryAttrs()` cannot add the right later.[^memory]

## Caches: 32 or 64 Bytes per Line

The size of the cache line is a common trap in native ports. Code that clears memory with `dcbz` in steps of 32 bytes is correct on every Classic card. On the X5000, where a line has 64 bytes, it destroys data. Ask for the value with `GCIT_CacheLineSize`.

The page table below it is the kernel's business, but the variety explains why there is a kernel for each machine. All of them give the tasks one address space with pages of 4 KB.[^caches]

| Aspect | Classic | Native |
|---|---|---|
| Address translation | hashed page table of 8 MB, block registers (BAT) for kernel and I/O | X5000: one flat table of 8 MiB, searched by software. AmigaOne, Pegasos II: hashed table and BAT. X1000: hashed table with segment buffer. Sam: software TLB. See [MMU](../17_powerpc/mmu.md) |
| Access with a fault handler | paging, and also moving the PCI window of a Mediator 1200 | paging; not seen for a bus |
| Cache line | 32 bytes | 32 bytes; 64 on the X5000 and the X1000 |
| Uncached device registers | custom chips, Zorro, bus board | registers of the system-on-chip (SoC), PCI windows |

## Interrupts and Time: The Vertical Blank Is Imitated

On a Classic Amiga the vertical blank interrupt comes from the chips. A native machine imitates it, and although `VBlankFrequency` says 50 there too, the real rate is another one: under emulation we counted 63 and 70 calls per second on the X5000 and about 33 on the Pegasos II, and none within 2 seconds on the Sam460ex. An animation that counts vertical blanks runs at a different speed on each.

| Aspect | Classic | Native |
|---|---|---|
| Interrupt servers from `AddIntServer()`, called with a context pointer | also 68k servers, run in emulation | PowerPC code |
| Numbers 0 to 15, named in `hardware/intbits.h` | real sources of the custom chips | mostly empty; the vertical blank (`INTB_VERTB`) is imitated |
| Numbers from 16 | not used by the PCI drivers of the kernel | lines of the interrupt controller |
| PCI card, `MapInterrupt()` | Mediator, Prometheus, Firestorm: always 3 (`PORTS`), one chain for all cards | a number for each line; can be shared |
| Time base, returned by `ReadEClock()` | measured against the CIA at boot | X5000: from the firmware, 25 MHz. Pegasos II: 33.3 MHz. Sam460ex: 1150 MHz, the clock of the CPU |
| Time slice of a task | 50 ms | 50 ms; Sam460ex 29 ms, see [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md#the-quantum-is-50-ms) |

All native rates and clocks in this section come from emulated machines; real boards may differ.[^interrupts]

## Graphics: The Same Library over a Slow or a Fast Bus

Both sides use the same graphics.library, with Picasso96 inside. A Classic Amiga can still show a planar screen through its chips. To a PCI card behind a bus board and Zorro III it moves about 8 to 10 MB/s, by the claim of the publisher, so copying whole frames from main memory is out of the question.

| Aspect | Classic | Native |
|---|---|---|
| Planar screens | displayed by the chips, `graphics68k.kmod` | no hardware; old mode IDs can be mapped to card modes |
| Drivers on the FE disc, besides `ATIRadeon`, `3dfxVoodoo`, `3DLabsPermedia2` | 12 card and 8 chip drivers for Zorro, `CVisionPPC.card` | `RadeonHD` (Sam460, X5000), `siliconmotion502` (Sam460) |
| Newer cards | no `RadeonHD.chip` on the disc | Radeon HD and RX through separately sold drivers |
| `CompositeTags()`, which also has a software path | accelerated on a Radeon only, up to R200 | Radeon R100 and R200, Radeon HD, Radeon RX |
| Path to the card | bus board behind Zorro III | PCI, AGP, PCI Express |
| Help with copying | blitter for chip memory | DMA in the SoC (Sam440, Sam460, X1000, X5000 from FE Update 3), AltiVec copies |

The newer hardware opens most of its possibilities here. A Radeon HD or RX executes shader programs; its drivers draw everything with them, and Warp3D Nova gives your program access to the same units. A card with gigabytes of video memory can hold every bitmap of the desktop. The CPU sees only a part of that memory through its window, so the rule that a locked bitmap is a pointer into video memory is weaker than on older cards ([Framebuffers and VRAM](../06_graphics/framebuffers_and_vram.md)). graphics.library 54.256 copies with the DMA controller of the X5000 when exec 54.46 or later and `fsldma.resource` are present, and [FE Update 3](../16_updates/update3.md) added 4K modes.

A program gets all this without a test if it keeps its bitmaps in video memory and calls `BltBitMapTags()` and `CompositeTags()`. It loses it, on both kinds of machine, when it draws pixels with the CPU into a locked bitmap.[^graphics]

## 3D: Warp3D Runs on Both, Nova Does Not

An old PCI Radeon in a Sam440 and the same card behind a Mediator run the same driver; only the bus and the processor differ. Warp3D and MiniGL are therefore the interfaces that reach everybody. Nova and OpenGL ES 2 need a newer Radeon, and the Classic disc has no driver for any card that they support.[^threed]

| Aspect | Classic | Native |
|---|---|---|
| Warp3D, MiniGL: the same libraries and five hardware drivers on all four FE discs, newer builds of some on the X5000 disc | Voodoo 3, 4, 5; Radeon R100, R200; Permedia 2, called "beta" | the same cards; commercial drivers bring Warp3D to Radeon HD and RX |
| Warp3D Nova, OpenGL ES 2 | – | Radeon HD of the Southern Islands family, Radeon RX 400 and 500 |
| What to expect | fixed functions, small textures over a slow bus | shaders, large buffers |

## Sound: Play It Through AHI

Paula is the one sound chip a program can count on, on a Classic Amiga. On an X5000 it can count on nothing: sound comes from a card or a USB device. AHI hides the difference, and even `audio.device` is on native machines only a layer above it.[^sound]

| Aspect | Classic | Native |
|---|---|---|
| Drivers on the disc, besides `device.audio` and `filesave.audio` | `paula.audio` (68k code), ESS Solo-1; helper files for Zorro sound cards | eight or more PCI drivers, among them SB128, Envy24, CMI8738, AC97 of the VIA chips; SM502 on the Sam460 |
| `audio.device`, with the interface of 3.x | 53.2: programs Paula | 53.3: a layer over AHI |
| Its sample memory | chip memory | any memory |

## Storage: Copied by the Processor or by DMA

On a Classic machine the IDE port runs in PIO (programmed I/O) mode 0, and the processor copies every word itself. On-board SATA moves data by DMA in requests of 128 KiB. So on native machines the size of a request matters, and on a Classic machine each byte costs processor time. Large sequential requests are right for both.[^storage]

| Aspect | Classic | Native |
|---|---|---|
| File systems on the FE disc, besides FFS, CDFileSystem, CrossDOS and NTFS | SFS and JXFS; FFS and SFS a second time in `L:` | SFS and JXFS in the Kickstart of the Pegasos II and Sam460ex discs; NGFileSystem on the X5000 disc |
| PCI controllers | `sii0680`, `sii3112`, `sii3114`, `sii3512`, no start from them | the same, and more |
| On-board | IDE; SCSI of the CyberStorm; floppy | SATA in the SoC (X5000, Sam460), IDE with DMA (Pegasos II, AmigaOne) |
| Not supported | SCSI of the BlizzardPPC and of the A4000T | floppy drives: no `trackdisk.device` in the Kicklayouts of the Pegasos II, Sam460ex and X5000 discs |
| Boot partition | in the first 4 GiB, file system usable by the 68k | what the firmware or `amigaboot` can read |
| Optical drives (ISO and audio through CDFileSystem) | at IDE or SCSI; a drive at the CyberStorm can start the disc | SATA, IDE or USB |

## USB, Network, Input

The USB stack, Roadshow with its `bsdsocket.library` and input.device are the same files with the same raw key codes. The difference is how much hardware stands behind them. A Classic Amiga has one USB driver, `highway.usbhcd` 1.7, for a controller at the clock port, and no USB 2.0. For its network it has the few drivers in the first row of the table; Zorro network cards need a driver that is not on the disc.

| Aspect | Classic | Native |
|---|---|---|
| Network drivers on the FE disc | `rtl8029`, `usbadm8511`, PPP. A NetInterfaces description for an Ariadne card has been in `Storage` since 4.0, its driver has not | also `rtl8139`, `rtl8169`, `eth3com`, `via-rhine`; `ppc460ex_eth` on the Sam460 |
| On-board network port | none | Sam460, Pegasos II (100 Mbit), X5000 with a driver of 2018 that is not on the disc |
| USB host drivers | `highway.usbhcd` | `ehci`, `ohci`, `uhci`; the X5000 has two EHCI controllers in its SoC |
| USB 2.0 | no | since 4.1 Update 3; X5000 on board |
| Isochronous transfers, in the interface since FE Update 2 | no driver found | EHCI from FE Update 3; not tested |
| Keyboard and mouse | keyboard and game port of the Amiga, USB with a Highway | USB; PS/2 on the Pegasos II |
| `gameport.device` | in the Kicklayout | on the Pegasos II; missing on the Sam460ex and the X5000 |
| Game controllers | `gameport.device`, `lowlevel.library` | USB, game port of a sound card |

The keyboard is the difference that reaches your users. An Amiga keyboard has no Insert, Page Up, Page Down, Home, End, F11, F12, Print Screen, Break or Menu key. Give every function on such a key a second way to reach it. AmigaInput has nearly the same drivers on all discs, but whether it serves the ports of the Amiga was not examined.[^input]

## 68k Programs: The Real 68k Does Not Help

A Classic Amiga has a 68k on its board and does not use it. The processor is held in reset, and old programs run in the same emulation as on every other machine: an interpreter in the kernel and Petunia, whose 53.6 is the same file on the Classic and the X5000 disc. The 603e or 604e thus imitates a chip that sits next to it, while the faster native machines should be far ahead.

A program that writes to 0xDFF000 reaches real registers on a Classic Amiga and nothing on a native one. That does not make it work: it still runs in a translator, with virtual memory, under an operating system that owns the chips. 68k drivers for Zorro cards are a different matter. The system itself loads them on a Classic Amiga ([68k Code and Petunia](../04_executables/petunia_68k.md)).[^m68k]

## Updates: The Classic Came Later

| Aspect | Classic | Native |
|---|---|---|
| First release | 4.0, 30 November 2007 | 4.0 for the AmigaOne, December 2006 |
| 4.1 | with Update 2, May 2011 | from 2008 |
| Updates 3 to 5 | own kernel | own kernels |
| Update 6 | no folder of its own | five folders |
| FE Update 1 to 3 | kernel in each; extra: `BootLoader`, BootVGA in FE Update 1, `p96Config` | FE Update 1: kernels for all but the X5000 and the A1222; FE Update 2 and 3: for all but the A1222; extra: loaders, X5000 drivers |
| Development | USB, Zorro and custom chip modules date from 2004 to 2016 | graphics, DMA, isochronous USB, SATA were extended until 2025 |

A fix for Classic does not always come early. The memory allocator of the BlizzardPPC was broken from kernel 53.80 to 54.28 according to the change log, that is, in the whole time of FE Update 1; see [Known Regressions](../16_updates/regressions.md). Which machines each package serves is in the [Release Matrix](../16_updates/release_matrix.md#which-machines-a-package-serves).[^updates]

## What a Program Must Ask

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

Every wrong method in the first row says "yes" on an X5000, a Pegasos II and a Sam460ex. `AvailMem(MEMF_CHIP | MEMF_TOTAL)` returns the size of all memory, `TypeOfMem()` sets the `MEMF_CHIP` bit for an ordinary block from `AllocMem()`, and `ChipRevBits0` claims AGA. Only the feature string is honest: on the X5000 it reads `bus.pci bus.pcie`. The strings of the Classic kernels, and a complete program that asks, are in [Hardware Access on a Classic Amiga](../01_hardware/classic_hardware_access.md#example-asking-about-the-machine).[^agalie]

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
| Tool, editor, network client | the common part of all machines; no test for the platform |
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

- [Classic PowerPC Cards](../01_hardware/classic_powerpc.md): how the hand-over and the memory classes work
- [Hardware Access on a Classic Amiga](../01_hardware/classic_hardware_access.md): chip memory, interrupts, 68k drivers and buses
- [Hardware Platforms](hardware_platforms.md): the machines one by one
- [Release Matrix](../16_updates/release_matrix.md): which package contains what
- [PowerPC for AmigaOS 4](../01_hardware/powerpc_for_os4.md): differences between the CPUs
- [Memory Management Unit](../17_powerpc/mmu.md), [Caches and DMA](../17_powerpc/caches_and_dma.md): the processors in detail
- [AmigaOS 4 for 3.x Programmers](os4_for_3x_programmers.md): porting

[^agalie]: Asked on the emulated X5000, Pegasos II and Sam460ex with exec 54.30; all three answered in the same way. The feature string comes from `GetMachineInfoTags()` with `GMIT_Extensions`, `expansion.doc/GetMachineInfo`.
[^overview]: The files were compared on three discs, not on every native machine. Processors and clocks: published sources, listed in [Hardware Platforms](hardware_platforms.md#the-machines). Classic memory: the Classic FAQ 3.4 on the disc. Drivers: the discs. Cards for the 3D interfaces: [3D Overview](../07_3d/3d_overview.md#which-card-runs-what).
[^boot]: The discs with their Kicklayouts and scripts, and `BootLoader.doc`. Which machine has which firmware: published sources, see [Hardware Platforms](hardware_platforms.md#the-machines).
[^kernel]: Kernel files of the discs and archives. Families: `exec/exectags.h` and [PowerPC for AmigaOS 4](../01_hardware/powerpc_for_os4.md#families). FPU registers and traps: tested on the emulated Classic Amiga (exec 53.70), Pegasos II, Sam460ex and X5000; see [Floating Point](../17_powerpc/floating_point_and_vectors.md#the-kernel-and-the-fpu-registers) and [Exceptions](../17_powerpc/exceptions_and_privilege.md#the-program-exception). `Disable()`: disassembly of the Classic kernel 53.16, tried with 53.70; the rules for the X5000 are in [Interrupts and Timers](../01_hardware/interrupts_and_timers.md#disable).
[^memory]: Classic: disassembly of the kernels 53.16 and 53.89, `BootLoader.doc`, the Classic FAQ, and measurements with exec 53.70. `MEMF_CHIP`: `exec.doc/AllocMem`; it and the right to execute were tried on all four emulated machines. Page table: one program read it, another wrote to it, and the store raised an exception on Classic, Pegasos II and Sam460ex. Paging on the X5000 and X1000: resident tags of the kernels, see [Virtual Memory and Pager](../03_exec/virtual_memory_pager.md). The heap of 1.5 GiB was measured on the emulated X5000. `AllowBasePageAccess`: strings in the kernel files; among the native ones only the 53.70 of the Pegasos II disc has it.
[^caches]: Disassembly of the kernels 53.16 and 53.89. Cache lines: published processor data, measured only on the emulated X5000; see [Caches](../01_hardware/powerpc_for_os4.md#caches) and [Caches and DMA](../17_powerpc/caches_and_dma.md).
[^interrupts]: Classic: disassembly of the kernel 53.16. Native: measured on the emulated X5000; vertical blank, time base and time slice also on the emulated Pegasos II and Sam460ex. More in [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md#interrupt-numbers).
[^graphics]: Drivers: the discs. Bus speed and compositing on Classic: the Classic FAQ on the disc. Native machines: [Graphics Drivers](../06_graphics/graphics_drivers.md#when-which-driver-applies) and [Acceleration](../06_graphics/acceleration.md#dma-and-vector-units). 4K modes: files of FE Update 3.
[^threed]: The four FE discs and the Classic FAQ; cards of native machines: [3D Overview](../07_3d/3d_overview.md).
[^sound]: Driver files on the discs and the two versions of `audio.device`; the X5000 is described in [Sound](../09_devices/ahi_audio.md).
[^storage]: Classic: disc, FAQ and installation notes. X5000: [Block Storage](../09_devices/block_storage.md) and [CD and Optical](../09_devices/cd_and_optical.md).
[^input]: Drivers and Kicklayouts of the discs; [USB Stack](../09_devices/usb_stack.md#host-controllers), [4.0 to Update 6](../16_updates/os40_to_update6.md), [SANA-II Drivers](../10_networking/sana2_drivers.md). Missing keys: `libraries/keymap.h`, comment "Not on classic keyboards".
[^m68k]: Files of the discs and the disassembled kernels. No speeds were compared; "far ahead" is our conclusion from the clock rates.
[^updates]: Folders, kernels and change logs in the update archives. Dates and prerequisites: [Release Matrix](../16_updates/release_matrix.md).
