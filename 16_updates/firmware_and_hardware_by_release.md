[← Home](../README.md) · [Updates and Releases](README.md)

# Firmware and Hardware by Release — Boot Files in Each Package, What a Newer Kernel Touches

<!-- type: reference -->

> **Applies to**: AmigaOS 4.1 Final Edition to FE Update 3; mainly the AmigaOne X5000 (kernels 53.89, 54.30, 54.57), other machines as far as the packages show

## Overview

This page lists, release by release, the files that stand before the kernel in the boot (firmware, amigaboot, loader), and the hardware or firmware values that a newer kernel uses for the first time. The data come from the version strings of the files in the discs and archives, from the change logs and from the kernel code; nothing was checked on a board. See [Boot by Machine](../02_boot/boot_by_machine.md) for what each stage does, and [Kernel and DOS History](kernel_dos_history.md) for what the kernels changed for programs.

## Boot Files of the X5000 by Release

The answer in one sentence: **no AmigaOS package examined here contains U-Boot, and only the disc of 2016 contains amigaboot.** An update replaces the loader and the kernel, and leaves the boot card alone.[^x5000]

| Release | U-Boot | amigaboot | Loader (`Kickstart/loader`) | Kernel |
|---|---|---|---|---|
| Final Edition disc for the X5000, 2016 | not in the package; lives on the boot card of the machine | `amigaboot.ub` 53.21 (13.6.2016), with the tool `UpdateAmigaBoot` 54.3 (22.10.2016) | 53.8 (26.4.2016) | 53.89 (28.11.2016) |
| FE Update 1 archive | – | – | – | none for the X5000: the disc is already at this level |
| FE Update 2 (two builds of December 2020), its reissue of January 2021 and the Hotfix | – | none found | 54.2 (7.5.2020) | 54.28 (21.12.2020) in the two December builds, 54.30 (1.1.2021) in the reissue and in the Hotfix |
| FE Update 3 | – | none found | 54.3 (25.4.2022) | 54.57 (29.7.2023) |

"None found" means that the list of files with a version string, made from each archive, has no amigaboot; the archives were not searched for files without one.

What is on a real boot card is known from one card only: U-Boot 2014.04, built on 17 October 2016, and amigaboot 53.21. [Firmware and amigaboot](../02_boot/firmware_and_amigaboot.md) describes that card. So the combination that can be confirmed is U-Boot 2014.04 with amigaboot 53.21 and any of the three loader and kernel pairs above.

Three statements in the change logs touch the firmware without naming a version:

| Release | Module | Statement |
|---|---|---|
| FE Update 2 | `bootsd.resource` 54.9 | "new U-Boot format of the X5000/40": the card of an X5000/40 stores its variables in another format than the card examined |
| FE Update 2 | `ehci.usbhcd` 53.26 | the driver sets up the internal USB port of the X5000/40 itself, and the log expects a newer U-Boot to correct the port, too |
| FE Update 2 | loader 54.2 | hands the device tree of the firmware directly to the kernel, and corrects the size of the MMU table on the X5000 and A1222 |

No change log read here says that an update **requires** a newer U-Boot or a newer amigaboot.

## Boot Files of the Other Machines

| Machine | Firmware | Boot program in the packages | Loader or equivalent |
|---|---|---|---|
| Pegasos II | Open Firmware, in the ROM of the board; in no package | `amigaboot.of` 53.3 (12.1.2009) on the Final Edition disc; 53.21 (13.6.2016) in the FE Update 1 archive; none found in FE Updates 2 and 3 | loader 53.5 (27.6.2011) on the disc; 54.2 with FE Update 2, 54.3 with FE Update 3 |
| AmigaOne X1000 | CFE; in no package | `amigaboot.of` 53.21 in the FE Update 1 archive, the same file as for the Pegasos II; none found later | loader 54.2 and 54.3 as above; the X1000 discs were not available |
| Sam460ex | U-Boot, in the flash memory of the board; in no package | the Second-Level Booter `slb_v2` 1.19 (26.11.2008) on the Final Edition disc | loader 53.5 on the disc; 54.2 and 54.3 as above |
| Sam440ep, AmigaOne SE, XE, Micro-A1 | U-Boot | no disc examined | loader 53.5 in Update 3; 54.2 and 54.3 as above |
| Classic with PowerPC card | the 68k Kickstart ROM and the ROM of the card | `C:BootLoader`, a 68k program: 52.4 with 4.0, 53.1 with 4.1 Update 2 and the Final Edition, 53.2 (14.6.2016) with FE Update 1; `BootVGA` 52.4, then 53.1 (22.6.2016) with FE Update 1 | none: BootLoader does the work |
| A1222 | U-Boot | none; FE Update 3 has a newlib.library for the machine and no kernel | – |

The loader versions and the machines they serve are in [Kernel and DOS History](kernel_dos_history.md#the-loader).[^others]

## What a Newer X5000 Kernel Uses for the First Time

This table collects what the articles of this base state about new dependencies on hardware or firmware. It is a list of findings, **not the result of a complete comparison**: the kernels were not compared register by register.[^deps]

| Step | New dependency | What happens without it | Described in |
|---|---|---|---|
| 53.89 → 54.28 and 54.30 | device tree from the loader: loader 54.2 passes a pointer in r7 and the text `FDTVALID` in r5 and r6 | r7 is 0 when the module list has no `dtb` entry; the kernel starts without a tree | [Kicklayout and Loader](../02_boot/kicklayout_and_loader.md#the-hand-over-to-the-kernel) |
| | `fsldma.resource` 53.4: the DMA controllers of the processor chip. At its start it installs eight interrupt servers, on the kernel's interrupt numbers 44 to 51 | nothing uses it unless a program calls `CopyMemDMA()` | [Programming the AmigaOne X5000](../14_driver_development/machine_x5000.md#the-dma-engines) |
| | the P5040 is reported as a machine type of its own | – | [What FE Update 2 Changed](../00_overview/update2_changes.md#kernel) |
| | `Physical` of a PCI resource range now holds the CPU address, not the bus address | a driver that used the bus address as a pointer starts to work | [PCI Access on the X5000](../14_driver_development/x5000_pci_access.md#what-the-resource-range-contains) |
| 54.30 → 54.57 | performance monitor of the e5500: 28 instructions that access its counters, none in 54.30 | not tried without the registers | [Built-In Resources](kernel_dos_history.md#built-in-resources), [K13](../13_diagnostics/known_defects.md#k13-performancemonitorresource) |
| | second-level cache: the function that switches it on waits as long as the control register reads back the value that was written | a model whose register returns the written value never leaves the loop | [Final Edition Update 3](update3.md) |
| | board logic: the kernel maps two pages of the local bus, at 0xF5000000 and 0xF5008000, and names them "CPLD" (a programmable logic chip of the board) in its log; 53.89 and 54.30 print no such lines | whether and when the pages are read or written was not followed. By the board manual they are the index and the data register of the board logic: a revision number, fan speed, slot signals and the mailbox to Xena | [What Newer Kernels Touch in Addition](../02_boot/what_the_system_needs.md#what-newer-kernels-touch-in-addition) |
| | memory size from U-Boot: if it is 0, the kernel assumes 4 GB | – | [Other Kernel Changes](kernel_dos_history.md#other-kernel-changes) |
| | DMA copy in `CopyMem()`, behind a switch that is off by default; `fsldma.resource` 54.10; graphics.library 54.256 has a DMA path of its own | the CPU copies | [DMA in CopyMem](kernel_dos_history.md#dma-in-copymem-is-off-by-default), [Graphics and GUI History](graphics_gui_history.md#how-graphicslibrary-54256-copies-with-dma) |
| | outside the kernel: `hid.usbfd` 53.23 uses nonvolatile.library without a check | crash with a read at address 0xCC when the library does not open, which needs a boot card or NVRAM | [Regressions](regressions.md#hidusbfd-5323-without-nonvolatilelibrary) |

The kernel 54.57 measured for this base ran in the emulator with changes at the places where the emulator lacks hardware. Of these only the cache loop is described in an article.

## Not Known

- Whether amigaboot was ever replaced on machines in the field, and which versions other than 53.21 exist. `UpdateAmigaBoot` on the disc of 2016 shows that a way to replace it exists; it was not run.
- Which U-Boot an X5000/40 or an A1222 carries, and what the "new U-Boot format" of the X5000/40 is.
- What the cache code of loader 53.8, the loader of every X5000 that was never updated, does on a board. The change log of loader 54.2 names a jump into the kernel with unflushed caches as an error of the Pegasos II and AmigaOne loaders from 53.6 on. Loader 53.8 flushes the L2 cache, but its write that should invalidate the instruction cache goes to the wrong register: [What the Loader Does to the Caches](../02_boot/loader_contract.md#what-the-loader-does-to-the-caches). An emulator without caches cannot show the effect, and loaders 54.2 and 54.3 were not disassembled.
- The firmware versions of the Pegasos II, X1000 and Sam boards that each release was tested with. The packages do not say.
- A complete list of the special registers and devices that each kernel accesses.

## References

- Version strings of the files in the discs and archives listed in [Release Matrix](release_matrix.md#references)
- ChangeLog of FE Update 2: Kickstart (loader, `bootsd.resource`), USB (`ehci.usbhcd`)
- x5000-emu, `docs/x5000-boot-sd.md` and `docs/os4-boot-chain.md`: the boot card of 2016

## See Also

- [Boot by Machine](../02_boot/boot_by_machine.md): the five ways to the kernel
- [Firmware and amigaboot](../02_boot/firmware_and_amigaboot.md): the boot card of the X5000
- [Kicklayout and Loader](../02_boot/kicklayout_and_loader.md)
- [Kernel and DOS History](kernel_dos_history.md)
- [Release Matrix](release_matrix.md)
- [References: The Test Systems](../15_references/README.md#the-emulated-x5000-in-detail): what the emulated X5000 leaves out

[^x5000]: Version strings of `amigaboot.ub`, `UpdateAmigaBoot`, loader and kernel in the X5000 disc of 2016 and in the archives of FE Update 1, FE Update 2 (two builds, the reissued full archive and the Hotfix) and FE Update 3; see [Final Edition and Update 1](final_edition_and_update1.md#only-on-the-x5000-disc). The card: [Firmware and amigaboot](../02_boot/firmware_and_amigaboot.md). Statements of the change logs: [What FE Update 2 Changed](../00_overview/update2_changes.md#kickstart-modules), [Drivers and Network History](drivers_network_history.md), [Kernel and DOS History](kernel_dos_history.md#the-loader).
[^others]: Version strings of the files in the discs and archives; `amigaboot.of` 53.3 and the Pegasos II disc in [Final Edition and Update 1](final_edition_and_update1.md); BootLoader in [Kernel and DOS History](kernel_dos_history.md#the-loader); the A1222 in [Release Matrix](release_matrix.md#which-machines-a-package-serves). Firmware kinds: [Boot by Machine](../02_boot/boot_by_machine.md).
[^deps]: Each row repeats the article named in its last column, where the source is given: disassembly of the kernels 54.30 and 54.57, change logs of FE Updates 2 and 3, and runs on the emulated X5000. The interrupt numbers of `fsldma.resource` and the two "CPLD" pages are from the boot logs of the debug kernels 54.30 and 54.57 on the emulated X5000; the log of 53.89 has neither. The eight channels of the DMA controllers have the internal interrupts 12 to 19, which are these numbers minus 32: P5020 manual, table 25-1. Registers of the board logic: Cyrus Plus Motherboard Technical Reference Manual 1.1.1, section 7.1.
