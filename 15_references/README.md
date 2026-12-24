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

"Measured" in a footnote means measured on one of these six systems. All of them ran in emulators, and each differs from a real machine in some way:

| System | Kernel | Not genuine: do not read these as properties of AmigaOS or of the machine |
|---|---|---|
| AmigaOne X5000, FE Update 1, Update 2 with Hotfix, Update 3 | 53.89, 54.30, 54.57 | a private emulator; the systems contain parts of Enhancer Software (third party) |
| Pegasos II with G4, FE Update 2 with Hotfix | 54.30 debug | QEMU; its built-in firmware and a separate loader replace Open Firmware and `amigaboot.of`; a graphics driver that is not from Hyperion; disk filled by a script, not by the installer |
| Sam460ex, FE Update 2 with Hotfix | 54.30 debug | QEMU; U-Boot built for the emulator; disk at an added SATA controller; disk filled by a script |
| Classic: Amiga 4000, CyberStormPPC 604e, AGA, Final Edition 53.71 | 53.70 debug | UAE with the processor core of QEMU; files unpacked, not installed; no PCI bus; one Zorro board belongs to the emulator |

No emulator says anything about speed, caches or electrical behavior. Clock rates reported there are values of the emulator.
