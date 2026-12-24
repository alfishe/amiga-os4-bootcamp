[← Home](../README.md)

# Updates and Releases

What changed from release to release: per update, per library and per subsystem, from the change logs and from the code itself.

| File | Topic |
|---|---|
| [release_matrix.md](release_matrix.md) | All releases from 4.0 Classic to Final Edition Update 3: date, package, kernel, prerequisite, machines; version of 50 main modules in each; builds that share a version number; files that a later release downgraded |
| [graphics_gui_history.md](graphics_gui_history.md) | graphics.library, chip drivers, Intuition, console, ReAction, Workbench across all releases: improvements, fixes, what stayed broken; how the DMA copies of graphics.library 54.256 work and when the CPU takes over |
| [os40_to_update6.md](os40_to_update6.md) | 4.0 Classic, 4.1 Update 2 and Updates 3 to 6, all packages at a glance, then library by library: stated changes against changes in the code; memory unlock error in three kernels, new result of `Obtain()`, vector ports in DOS, DMA copy |
| [final_edition_and_update1.md](final_edition_and_update1.md) | Final Edition 2014 against Update 6, FE Update 1 against its change log, unstated API and version slips; how the discs for Pegasos II, Sam460ex and Classic differ; the X5000 disc of 2016 against the archive: which modules other machines never got |
| [kernel_dos_history.md](kernel_dos_history.md) | exec, loader, dos, elf, newlib, Shell commands, `RAM:` and `ENV:` across all releases: what improved, what was fixed, what stayed broken in 54.57; interface tables slot by slot with the version from which a method works; the hotfix checked in the code; DMA in `CopyMem()` and its switch |
| [drivers_network_history.md](drivers_network_history.md) | USB, storage, file systems, network, audio, input across all releases: isochronous USB, the crash of the USB stack on icons in FE Update 3, `getaddrinfo()` that works at last, what was announced and not shipped |
| [update3.md](update3.md) | FE Update 3 at a glance and module by module: version before and after, stated against found in the code and in a running system; what the installer does, other machines, what is not in the change log, traps after the update |
| [enhancer_software.md](enhancer_software.md) | The third-party package of A-EON Technology, releases 1.3 to 2.2 with the betas of 2.0: what it contains, how to tell its files from those of AmigaOS, recommended versions, where RadeonHD 2.22 and 3.7, RadeonRX, Nova and ogles2 come from, module versions, stated changes against the code, which files collide with FE Updates 1 to 3 and what each order of installation does |
| [regressions.md](regressions.md) | Whether to update; every known defect followed through FE Updates 1 to 3; proven regressions such as the USB stack crash of FE Update 3; errors that change logs admit; behavior changes that break old programs; suspicions |
| [firmware_and_hardware_by_release.md](firmware_and_hardware_by_release.md) | What stands before the kernel in each release: U-Boot, amigaboot, loader and kernel of the X5000 from the 2016 disc to FE Update 3, boot files of Pegasos II, X1000, Sam and Classic, what the change logs say about firmware; hardware and firmware values that kernels 54.30 and 54.57 use for the first time; what is not known |

FE Update 2 has no article of its own in this section. [What FE Update 2 Changed](../00_overview/update2_changes.md) compares two installed X5000 systems, FE Update 1 against FE Update 2 with Hotfix, from the inside; the contents of the FE Update 2 package are described in [kernel_dos_history.md](kernel_dos_history.md), [drivers_network_history.md](drivers_network_history.md) and [graphics_gui_history.md](graphics_gui_history.md).
