[← Home](../README.md) · [Overview](README.md)

# Classic and Native — AmigaOS 4 on Two Kinds of Machine

> **Type**: reference
> **Applies to**: AmigaOS 4.0 to 4.1 FE Update 3. `[Live]` values come from emulated machines: X5000, Pegasos II and Sam460ex with exec 54.30, a Classic Amiga 4000 with CyberStormPPC with exec 53.70. The rest is read from discs, documentation and code

## Overview

This reference compares AmigaOS 4 on Classic Amigas with a PowerPC card (BlizzardPPC, CyberStormPPC) and on machines designed for PowerPC ("native": AmigaOne, Pegasos II, Sam440, Sam460, X1000, X5000, A1222), subsystem by subsystem. Each table says what is the same, what a Classic Amiga has, and what the native machines have; the native machines differ among themselves, so their column names the machine. The last sections turn the differences into rules for a program. The hardware of each machine is in [Hardware Platforms](hardware_platforms.md), how the Classic port works inside in [Classic PowerPC Cards](../01_hardware/classic_powerpc.md), release dates and module versions in the [Release Matrix](../16_updates/release_matrix.md), and the step from the 3.x programming interface in [AmigaOS 4 for 3.x Programmers](os4_for_3x_programmers.md).

## In One Table

| Question | Classic | Native |
|---|---|---|
| Who starts the computer? | the 68k with the Kickstart 3.x ROM | firmware on the PowerPC |
| Processor | 603e or 604e, 150 to 240 MHz, level 1 cache only on the chip | from the 440EP at 400 MHz to the P5040 at 2.2 GHz, most with level 2 cache |
| Main memory | up to 256 MB on a BlizzardPPC, according to the FAQ on the disc | 128 MB to several GB |
| Custom chips, chip memory | yes | no |
| Graphics | custom chips, Zorro cards, PCI Radeon up to R200 behind a bus board | PCI, AGP or PCI Express; the newer machines Radeon HD and RX |
| 3D interfaces | Warp3D, MiniGL | also Warp3D Nova, OpenGL ES 2, on newer cards |
| USB | host driver for one clock port controller | host drivers for EHCI (USB 2.0), OHCI and UHCI (USB 1.1) controllers |
| Same program file | yes | yes |

Processors and clocks: `[Web]`, sources in [Hardware Platforms](hardware_platforms.md#the-machines). Classic memory: `[RE]` (Classic FAQ 3.4). Drivers: `[RE]` (discs). Cards for the 3D interfaces: [3D Overview](../07_3d/3d_overview.md#which-card-runs-what).

The most important row is the last one. dos, elf, graphics, Intuition, ReAction except for two gadget classes, Warp3D, MUI, the USB stack and the network stack are byte for byte the same files on the discs of 2014 for Classic, Pegasos II and Sam460ex `[RE]` ([comparison](../16_updates/final_edition_and_update1.md#the-three-discs-of-2014-are-not-the-same)). The differences sit in the kernel, in drivers and in the start.

<img src="assets/classic_native_layers.svg" width="960" alt="Layers of AmigaOS 4: programs, ReAction, MUI, Intuition, graphics.library, Warp3D, dos, elf, USB and network stack are common to Classic and native machines; kernel, drivers, start and hardware are separate">

*Common files: compared on the discs of 2014 for Classic, Pegasos II and Sam460ex `[RE]`, not on every native machine. Lower half: the tables below, which go through the subsystems one by one.*

## Boot

| Aspect | The same | Classic | Native |
|---|---|---|---|
| First program | – | Kickstart 3.x in ROM, on the 68k | U-Boot (AmigaOne, Sam, X5000, A1222), Open Firmware (Pegasos II), Common Firmware Environment (CFE, X1000) |
| Loader | a Kicklayout lists the kernel and the modules | `C:BootLoader`, a 68k program started from `S:Startup-Sequence` of the same partition | `amigaboot` or `amigaboot.of`, then `Kickstart/loader` or `loader.of` |
| Kicklayout | text file, same syntax | one per model: `KickLayout-A1200`, `-A3000`, `-A4000`, `-A4000T` | one: `Kicklayout` |
| Kernel options | words on a command line | argument of `BootLoader` | variable of the firmware |
| Hardware description | – | addresses, strings in the ROM | the kernel gets values from the firmware, for example the bus clock on the X5000 |
| `S:Startup-Sequence` | from `SetPatch` on nearly the same | runs twice: on the 68k, then on the PowerPC; `BindDrivers`, repaired by FE Update 3 according to its change log | runs once, no `BindDrivers` |
| Warm reset | – | returns to AmigaOS 4 from the image in memory | starts at the firmware |

`[RE]` (discs and their Kicklayouts, `BootLoader.doc`). Firmware: `[Web]`, see [Hardware Platforms](hardware_platforms.md#overview-table).

**Native in detail.** The firmware removes a limit and adds a component. It reads the boot disk with drivers of its own, and no second operating system is involved. But a new controller now needs a driver in up to three places: firmware, Kickstart, disk. On the X5000 the chain has seven stages, the first three on a memory card that no disk tool shows; [Boot Overview](../02_boot/boot_overview.md) describes them, [Firmware and amigaboot](../02_boot/firmware_and_amigaboot.md) the hand-over.

## Kernel

| Aspect | The same | Classic | Native |
|---|---|---|---|
| Kernel file | same version numbers and `IExec` interface | own file, "Classic PowerPC" | own file for each machine |
| CPU family | user instruction set, binary interface (ABI) | `60X` | `7X0`, `74XX`, `4XX`, `PA6T`, `E5500`, `E500` |
| Vector unit | asked with `GCIT_VectorUnit` | none | AltiVec on G4, compatible unit on the PA6T; none on the others |
| Floating point | classic instructions in every program | hardware | hardware; **emulated** on the A1222 |
| Processors used | one | one; the 68k is held in reset | one, also on chips with two or four cores |
| FPU at the start of a task | contents not defined | on; zeros or random values | off until used; then the values of the last user |
| Trap handlers of a task | `SetTaskTrap()` | all classes work (53.70) | Pegasos II and Sam460ex 54.30: work; X5000: [broken for program exceptions](../13_diagnostics/known_defects.md#k8-program-exceptions-jump-to-address-0) in 54.30 and 54.57 |
| `Disable()` | stops interrupts and task switching | also writes to a custom chip register over the bus | processor register only |

Kernel: `[RE]`. Families: `[SDK]` `exec/exectags.h` and [PowerPC for AmigaOS 4](../01_hardware/powerpc_for_os4.md#families). FPU and traps: `[Live]`, see [Floating Point](../17_powerpc/floating_point_and_vectors.md#the-kernel-and-the-fpu-registers) and [Exceptions](../17_powerpc/exceptions_and_privilege.md#the-program-exception). `Disable()`: `[RE]` (kernel 53.16), `[Live]` (53.70); measured rules for the X5000 in [Interrupts and Timers](../01_hardware/interrupts_and_timers.md#disable).

**Native in detail.** "Native" is not one target either. The step from a Sam440 to an X5000 is larger than the step from a CyberStormPPC to a Sam440: a 64-bit core, a cache line of 64 instead of 32 bytes, another interrupt controller `[Inferred]`. A binary for the common part runs everywhere. A binary built with `-mcpu=e5500` or with AltiVec code outside a guarded path does not, and the reason differs from machine to machine; the [table of compiler options](../01_hardware/powerpc_for_os4.md#64-bit-cores-in-a-32-bit-system) says which are safe.

## Memory

| Aspect | The same | Classic | Native |
|---|---|---|---|
| Allocation | `AllocVecTagList()`, private and shared types, virtual addresses | the same | the same |
| Speed classes | – | accelerator RAM fast; Zorro RAM slow, used as swap; mainboard RAM slow, idle without `NORAMPAGER` | one class of main memory |
| `MEMF_CHIP` | accepted by `AllocMem()`, refused by `AllocVecTags()` | real memory for the custom chips, at most 2 MB | treated as `MEMF_SHARED` |
| Right to execute | only `MEMF_EXECUTABLE`; `SetMemoryAttrs()` cannot add it | the same | the same |
| Page table | not writable for a program | readable | readable on the Pegasos II and Sam460ex, protected on the X5000 with 54.30 |
| Paging | the pager is in the kernel | to Zorro III RAM first, then to a swap partition | to a swap partition only; not on the X5000, nor on the X1000 with exec 54.x, whose kernels do not start the pager |
| Extended memory objects | `ASOT_EXTMEM` in the interface | little to gain with 256 MB | the way to use more than the shared address space |
| Page 0 | not mapped | not mapped; `AllowBasePageAccess` maps it | not mapped |

Classic: `[RE]` (kernels 53.16 and 53.89, `BootLoader.doc`, Classic FAQ) and `[Live]`. `MEMF_CHIP`: `[AutoDoc]` `exec.doc/AllocMem`, `[Live]` on all four machines, as is the right to execute. Page table: `[Live]`, one program that reads it and one that writes: the store raised an exception on Classic, Pegasos II and Sam460ex. Paging on the X5000 and X1000: `[RE]` (resident tags of the kernels). Paging and objects: [Virtual Memory and Pager](../03_exec/virtual_memory_pager.md).

**Native in detail.** The bottleneck is reversed. A Classic system runs out of **memory** and has addresses left; an X5000 with 4 GB runs out of **addresses** first. All programs share one 32-bit address space, and on the X5000 the primary heap has 1.5 GiB of it `[Live]`. Large data belongs in an extended memory object, of which the program maps a window. On a Classic machine the same program would need the small-memory path that it should have anyway.

## MMU and Caches

| Aspect | The same | Classic | Native |
|---|---|---|---|
| Address translation | one address space for all tasks, pages of 4 KB | hashed page table of 8 MB, block registers (BAT) for kernel and I/O | X5000: one flat table of 8 MiB, searched by software. AmigaOne, Pegasos II: hashed table and BAT. X1000: hashed table with segment buffer. Sam: software TLB. See [MMU](../17_powerpc/mmu.md) |
| Access with a fault handler | used by exec for paging | also moves the PCI window of a Mediator 1200 | not seen for a bus |
| Cache line | asked with `GCIT_CacheLineSize` | 32 bytes | 32 bytes; 64 on the X5000 and the X1000 |
| Device registers | uncached mapping | custom chips, Zorro, bus board | registers of the system-on-chip (SoC), PCI windows |

`[RE]` (kernels 53.16 and 53.89). Cache lines: `[Web]` and `[Live]` for the X5000, see [Caches](../01_hardware/powerpc_for_os4.md#caches) and [Caches and DMA](../17_powerpc/caches_and_dma.md).

The cache line is the value that most often breaks a native port: code with `dcbz` in steps of 32 bytes is correct on every Classic card and destroys data on the X5000.

## Interrupts and Time

| Aspect | The same | Classic | Native |
|---|---|---|---|
| Interface | `AddIntServer()`, code with a context pointer | the same; 68k servers run in emulation | the same |
| Numbers 0 to 15 | names in `hardware/intbits.h` | real sources of the custom chips | mostly empty; the vertical blank is imitated |
| Numbers from 16 | – | not used by the PCI drivers of the kernel | lines of the interrupt controller |
| PCI card | `MapInterrupt()` gives the number | Mediator, Prometheus, Firestorm: always 3 (`PORTS`), one chain for all cards | a number for each line; can be shared |
| Vertical blank | `INTB_VERTB` | interrupt of the chips | imitated, so the rate varies: 63 and 70 per second on the X5000, about 33 on the Pegasos II, no call in 2 s on the Sam460ex, all emulated. `VBlankFrequency` says 50 |
| Time base | `ReadEClock()` returns the frequency | measured against the CIA at boot | X5000: from the firmware, 25 MHz. Pegasos II: 33.3 MHz. Sam460ex: 1150 MHz, the clock of the CPU |
| Time slice of a task | set by the kernel | 50 ms | 50 ms; Sam460ex 29 ms, see [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md#the-quantum-is-50-ms) |

Classic: `[RE]` (kernel 53.16). Native: `[Live]` on the emulated X5000, the last three rows on the emulated machines named there; see [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md#interrupt-numbers).

## Graphics and Video Memory

| Aspect | The same | Classic | Native |
|---|---|---|---|
| Libraries | graphics.library with Picasso96 inside, Intuition | the same files | the same files |
| Native planar screens | the interface exists | displayed by the chips, `graphics68k.kmod` | no hardware; old mode IDs can be mapped to card modes |
| Drivers on the FE disc | `ATIRadeon`, `3dfxVoodoo`, `3DLabsPermedia2` | also 12 card and 8 chip drivers for Zorro, `CVisionPPC.card` | also `RadeonHD` (Sam460, X5000), `siliconmotion502` (Sam460) |
| Newer cards | – | no `RadeonHD.chip` on the disc | Radeon HD and RX through separately sold drivers |
| Compositing | `CompositeTags()`, with a software path | accelerated on a Radeon only, up to R200 | Radeon R100 and R200, Radeon HD, Radeon RX |
| Path to the card | – | about 8 to 10 MB/s behind Zorro III, as claimed by the publisher | PCI, AGP, PCI Express |
| Helpers for copying | CPU | CPU; blitter for chip memory | DMA in the SoC (Sam440, Sam460, X1000, X5000 from FE Update 3), AltiVec copies |

Drivers: `[RE]` (discs). Speed and compositing on Classic: Classic FAQ `[RE]`. Native: [Graphics Drivers](../06_graphics/graphics_drivers.md#when-which-driver-applies), [Acceleration](../06_graphics/acceleration.md#dma-and-vector-units).

**Native in detail.** Here the newer hardware opens most possibilities:

- **Shaders.** A Radeon HD or RX executes programs. The drivers for them draw everything with shaders, and Warp3D Nova gives programs access to the same units.
- **Large video memory.** Cards with gigabytes hold every bitmap of the desktop. The CPU sees only a part of it through its window, so the rule "a locked bitmap is a pointer into video memory" is weaker than on older cards; see [Framebuffers and VRAM](../06_graphics/framebuffers_and_vram.md).
- **DMA copies.** graphics.library 54.256 uses the DMA controller of the X5000 when exec 54.46 or later and `fsldma.resource` are present.
- **Modes.** FE Update 3 added 4K modes `[RE]` ([Update 3](../16_updates/update3.md)).

A program gets these advantages without a test if it keeps bitmaps in video memory and calls `BltBitMapTags()` and `CompositeTags()`. It loses them when it draws pixels with the CPU into a locked bitmap, on both kinds of machine.

## 3D

| Aspect | The same | Classic | Native |
|---|---|---|---|
| Warp3D, MiniGL | the same libraries and five hardware drivers on all four FE discs; newer builds of some on the X5000 disc | Voodoo 3, 4, 5; Radeon R100, R200; Permedia 2, called "beta" | the same cards; commercial drivers bring Warp3D to Radeon HD and RX |
| Warp3D Nova, OpenGL ES 2 | – | no card that they support has a driver on the disc | Radeon HD of the Southern Islands family, Radeon RX 400 and 500 |
| Chip and API limits | – | fixed functions, small textures over a slow bus | shaders, large buffers |

`[RE]` (discs, Classic FAQ); native cards: [3D Overview](../07_3d/3d_overview.md). An old PCI Radeon in a Sam440 and the same card behind a Mediator run the same driver; only the bus and the processor differ.

## Sound

| Aspect | The same | Classic | Native |
|---|---|---|---|
| Interface for programs | AHI | the same | the same |
| Drivers on the disc | `device.audio`, `filesave.audio` | `paula.audio` (68k code), ESS Solo-1; helper files for Zorro sound cards | eight or more PCI drivers, among them SB128, Envy24, CMI8738, AC97 of the VIA chips; SM502 on the Sam460 |
| `audio.device` | interface of 3.x | 53.2: programs Paula | 53.3: a layer over AHI |
| Sample memory of `audio.device` | – | chip memory | any memory |
| Built-in sound chip | – | Paula, always | none on the X5000: a card or a USB device |

`[RE]` (discs); X5000: [Sound](../09_devices/ahi_audio.md).

## Storage and Optical Drives

| Aspect | The same | Classic | Native |
|---|---|---|---|
| File systems on the FE disc | FFS, CDFileSystem, CrossDOS, NTFS | also SFS and JXFS; FFS and SFS a second time in `L:` | SFS and JXFS in the Kickstart of the Pegasos II and Sam460ex discs; NGFileSystem on the X5000 disc |
| Drivers for PCI cards | `sii0680`, `sii3112`, `sii3114`, `sii3512` | the same, no start from them | the same, and more |
| On-board | – | IDE at PIO (programmed I/O) mode 0; SCSI of the CyberStorm; floppy | SATA in the SoC (X5000, Sam460), IDE with DMA (Pegasos II, AmigaOne) |
| Not supported | – | SCSI of the BlizzardPPC and of the A4000T | floppy drives: no `trackdisk.device` in the Kicklayouts of the Pegasos II, Sam460ex and X5000 discs |
| Boot partition | – | in the first 4 GiB, file system usable by the 68k | what the firmware or `amigaboot` can read |
| Optical | CDFileSystem reads ISO and audio | drive at IDE or SCSI, a drive at the CyberStorm can start the disc | SATA, IDE or USB |

Classic: `[RE]` (disc, FAQ, installation notes). X5000: [Block Storage](../09_devices/block_storage.md), [CD and Optical](../09_devices/cd_and_optical.md).

**Native in detail.** On-board SATA moves data by DMA in requests of 128 KiB. On a Classic machine with the IDE port in PIO mode 0, the processor copies every word itself. So the cost model is different: on native machines the size of a request matters, on a Classic machine each byte costs processor time. Large sequential requests are right for both.

## USB

| Aspect | The same | Classic | Native |
|---|---|---|---|
| Stack | usbsys.device, class drivers for hubs, keyboard, mouse, mass storage | the same | the same |
| Host drivers | – | `highway.usbhcd` 1.7 only | `ehci`, `ohci`, `uhci`; the X5000 has two EHCI controllers in its SoC |
| USB 2.0 | – | no | since 4.1 Update 3; X5000 on board |
| Isochronous transfers | in the interface since FE Update 2 | no driver found | EHCI from FE Update 3; not tested |

`[RE]` (discs); [USB Stack](../09_devices/usb_stack.md#host-controllers), [4.0 to Update 6](../16_updates/os40_to_update6.md).

## Network

| Aspect | The same | Classic | Native |
|---|---|---|---|
| Stack | Roadshow, `bsdsocket.library` | the same | the same |
| Drivers on the FE disc | `rtl8029`, `usbadm8511`, PPP | nothing else; Zorro cards need their own driver. A NetInterfaces description for an Ariadne card is in `Storage` since 4.0, its driver is not | also `rtl8139`, `rtl8169`, `eth3com`, `via-rhine`; `ppc460ex_eth` on the Sam460 |
| On-board port | – | none | Sam460, Pegasos II (100 Mbit), X5000 with a driver of 2018 that is not on the disc |

`[RE]` (discs); [SANA-II Drivers](../10_networking/sana2_drivers.md).

## Input

| Aspect | The same | Classic | Native |
|---|---|---|---|
| Events | input.device, same raw key codes | the same | the same |
| Keyboard and mouse | bootkeyboard and bootmouse for USB | keyboard and game port of the Amiga, USB with a Highway | USB; PS/2 on the Pegasos II |
| `gameport.device` | – | in the Kicklayout | on the Pegasos II; missing on the Sam460ex and the X5000 |
| Keys | – | no Insert, Page Up, Page Down, Home, End, F11, F12, Print Screen, Break, Menu | all keys of a PC keyboard |
| Game controllers | AmigaInput with nearly the same drivers on the discs | `gameport.device`, `lowlevel.library` | USB, game port of a sound card |

Modules: `[RE]` (Kicklayouts). Missing keys: `[SDK]` `libraries/keymap.h`, "Not on classic keyboards". Give every function on such a key a second way to reach it. Whether AmigaInput serves the ports of the Amiga was not examined.

## 68k Programs

| Aspect | The same | Classic | Native |
|---|---|---|---|
| CPU emulation | interpreter in the kernel and Petunia; petunia 53.6 is the same file on the Classic and the X5000 disc | the same; the real 68k is off | the same |
| Programs that use the system | run | run | run |
| Programs that write to 0xDFF000 | – | reach real registers | meet nothing |
| 68k drivers for Zorro cards | can be loaded | used by the system itself | no such hardware |
| Speed | depends on the PowerPC | a 603e or 604e emulates a 68k that the machine also has | the faster machines are far ahead `[Inferred]` |

`[RE]`; [68k Code and Petunia](../04_executables/petunia_68k.md). That a hardware program reaches real registers does not make it work: it still runs in a translator, with virtual memory and with an operating system that owns the chips.

## Updates and Support

| Aspect | Classic | Native |
|---|---|---|
| First release | 4.0, 30 November 2007 | 4.0 for the AmigaOne, December 2006 |
| 4.1 | with Update 2, May 2011 | from 2008 |
| Updates 3 to 5 | own kernel | own kernels |
| Update 6 | no folder of its own | five folders |
| FE Update 1 to 3 | kernel in each; extra: `BootLoader`, BootVGA in FE Update 1, `p96Config` | FE Update 1: kernels for all but the X5000 and the A1222; FE Update 2 and 3: for all but the A1222; extra: loaders, X5000 drivers |
| Development | USB, Zorro and custom chip modules date from 2004 to 2016 `[RE]` | graphics, DMA, isochronous USB, SATA were extended until 2025 |

`[RE]` (archives). Dates, prerequisites and the list of machines per package: [Release Matrix](../16_updates/release_matrix.md#which-machines-a-package-serves). A stated fix for Classic is not always early: the memory allocator of the BlizzardPPC was broken from kernel 53.80 to 54.28 according to the change log, that is, in the whole time of FE Update 1; see [Known Regressions](../16_updates/regressions.md).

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

Every wrong method in the first row says "yes" on the emulated X5000 with exec 54.30; the Pegasos II and the Sam460ex answer in the same way: `AvailMem(MEMF_CHIP | MEMF_TOTAL)` returned the size of all memory, `TypeOfMem()` had the `MEMF_CHIP` bit set for a block from `AllocMem()`, and `ChipRevBits0` was 0x1F, a complete AGA chip set. The feature string on the same machine was `bus.pci bus.pcie` `[Live]`. The strings of the Classic kernels are in [Classic PowerPC Cards](../01_hardware/classic_powerpc.md#example-asking-about-the-machine), with a complete program.

## What a Program Must Never Assume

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

`[Inferred]` from the tables above.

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

- No speed comparison between the two kinds was made here; the only speeds of Classic buses are statements in the FAQ on the disc.
- Which drivers from third parties extend a Classic system beyond the disc was not collected.
- The A1222 has no kernel in any archive examined; its row in these tables rests on published sources.

## References

- Discs `[RE]`: 4.0 for Classic (52.21), 4.1 Update 2 for Classic (53.46), Final Edition for Classic (53.71), Sam460ex (53.58), Pegasos II (53.54), X5000 (53.25): modules, Kicklayouts, `S:Startup-Sequence`, Classic FAQ 3.4
- Archives of 4.1 Updates 3 to 6 and FE Updates 1 to 3: folders per machine, change logs `[RE]`
- SDK 54.25: `expansion/expansion.h`, `exec/exectags.h`, `libraries/keymap.h`; autodocs `expansion.doc/GetMachineInfo`, `exec.doc/AllocMem`

## See Also

- [Classic PowerPC Cards](../01_hardware/classic_powerpc.md): how the hand-over, the memory classes and the 68k drivers work
- [Hardware Platforms](hardware_platforms.md): the machines one by one
- [Release Matrix](../16_updates/release_matrix.md): which package contains what
- [PowerPC for AmigaOS 4](../01_hardware/powerpc_for_os4.md): differences between the CPUs
- [Memory Management Unit](../17_powerpc/mmu.md), [Caches and DMA](../17_powerpc/caches_and_dma.md): the processors in detail
- [AmigaOS 4 for 3.x Programmers](os4_for_3x_programmers.md): porting
