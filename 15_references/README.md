[← Home](../README.md)

# References

Tables to look things up: which call replaces which, what each library exports, which versions belong to a system, and where the information comes from.

| File | Topic |
|---|---|
| [interface_catalog.md](interface_catalog.md) | Every library of a running system with its interfaces and slot counts; methods the SDK declares that a 53.x system lacks or fills with a stub, for FE Updates 1 to 3; checking for a method at run time |
| [module_versions.md](module_versions.md) | Versions, dates and sizes of the Kickstart modules, libraries, devices and handlers of the first live system (X5000, FE Update 1), with its third-party files listed |
| [os3_api_coverage.md](os3_api_coverage.md) | How complete OS 4 is against 3.1 and 3.2: counts per library, missing and renamed functions, same name with other behavior |
| [api_selection.md](api_selection.md) | Old call to new call for exec, dos, graphics, Picasso96, Intuition, layers, icon, utility and devices, with the version each new call needs and the SDK calls that do not work on 53.x |
| [sources.md](sources.md) | SDK, autodocs, live tests, hardware manuals, publisher and community sites: which source answers which question, known errors, and what to do when they disagree |

## The Test Systems

"Measured" in a footnote means measured on one of these six systems. All of them ran in emulators, and each differs from a real machine in some way: (A reader who wants a test system of his own finds the public ways in [A System to Test On](../12_toolchain/test_system.md).)

| System | Kernel | Not genuine: do not read these as properties of AmigaOS or of the machine |
|---|---|---|
| AmigaOne X5000, FE Update 1, Update 2 with Hotfix, Update 3 | 53.89, 54.30, 54.57 | a private emulator that skips the firmware and jumps to the loader; devices missing, one patched driver and changed kernels, see [below](#the-emulated-x5000-in-detail); the systems contain parts of Enhancer Software (third party) |
| Pegasos II with G4, FE Update 2 with Hotfix | 54.30 debug | QEMU; its built-in firmware and a separate loader replace Open Firmware and `amigaboot.of`; a graphics driver that is not from Hyperion; disk filled by a script, not by the installer |
| Sam460ex, FE Update 2 with Hotfix | 54.30 debug | QEMU; U-Boot built for the emulator; disk at an added SATA controller; disk filled by a script |
| Classic: Amiga 4000, CyberStormPPC 604e, AGA, Final Edition 53.71 | 53.70 debug | UAE with the processor core of QEMU; files unpacked, not installed; no PCI bus; one Zorro board belongs to the emulator |

No emulator says anything about speed, caches or electrical behavior. Clock rates reported there are values of the emulator.

### The Emulated X5000 in Detail

Most articles were measured on this system, so its differences from a board are collected here. Each row names the article that states the fact:

| Part | On the emulated X5000 | Stated in |
|---|---|---|
| Start | no U-Boot and no amigaboot run: the emulator loads the Kickstart files and jumps straight to the loader. The kernel therefore gets no device tree, and firmware variables, boot menu and boot blocks are not exercised | [Boot by Machine](../02_boot/boot_by_machine.md#5-the-boot-path-of-an-emulator), [Firmware and amigaboot](../02_boot/firmware_and_amigaboot.md) |
| Boot card | none: `bootsd.resource` finds no card, so nonvolatile.library does not open | [Firmware and amigaboot](../02_boot/firmware_and_amigaboot.md) |
| Memory and graphics | 2 GiB and one Radeon 9000 behind a root port; the newer Radeon cards of a real X5000 were not emulated | [Address Map](../01_hardware/x5000/address_map.md) |
| PCIe | no switch and no PCI bridge: cards sit directly behind the root ports, and two cards can share one bus, which a board does not allow | [AmigaOne X5000](../01_hardware/x5000/amigaone_x5000.md), [PCI Express](../01_hardware/x5000/pcie.md) |
| Unknown registers | read as 0 and swallow writes | [Address Map](../01_hardware/x5000/address_map.md) |
| Absent hardware | no DMA controller, no caches, no EEPROM contents of a real machine, no analog behavior or timing | [Kernel and DOS History](../16_updates/kernel_dos_history.md#dma-in-copymem-is-off-by-default), [AmigaOne X5000](../01_hardware/x5000/amigaone_x5000.md) |
| Patched driver | `ATIRadeon.chip` 53.29 runs as a patched copy, because the original uses a bus address as a pointer | [PCI Express](../01_hardware/x5000/pcie.md), [Graphics Drivers](../06_graphics/graphics_drivers.md) |
| Changed kernels | 53.89 and 54.30 carried a patch against the defects K1 and K2 for most measurements; 54.57 had none and was changed only where the emulator lacks hardware | [Known Defects](../13_diagnostics/known_defects.md), [Regressions](../16_updates/regressions.md) |

This list is also the closest thing in this knowledge base to an answer to "what is enough for the system to start": the system reaches the Workbench with what the left column leaves. It is not a tested list of minimum hardware; no device was removed one by one. [What the System Needs](../02_boot/what_the_system_needs.md) sorts the same matter by the question of a board or emulator builder: which registers must answer, which blocks may be missing, and what each absence costs.
