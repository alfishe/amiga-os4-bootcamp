[← Home](../README.md)

# References

Which call replaces the one you know, does it exist on the version your users have, and who says so? The tables of this section answer such questions. The newest SDK declares functions that an older system lacks or answers with an alert, so look here before you trust a prototype.

| Article | What you find there |
|---|---|
| [Which Call to Use](api_selection.md) | The modern replacement for each old call, library by library, with the version it needs and the new calls to avoid |
| [AmigaOS 3.x API Coverage](os3_api_coverage.md) | What is missing, renamed or deprecated against 3.1 and 3.2, and which functions kept their name but changed their behavior |
| [Interface Catalog](interface_catalog.md) | All libraries of a running system with their interfaces, and the methods that the SDK promises but the system does not have |
| [Module Versions](module_versions.md) | Version, date and size of each system file on the X5000 measured here, to compare with your own installation |
| [Sources](sources.md) | Which source to ask for what, the errors each is known for, and who wins when two disagree |

## The Test Systems

"Measured" in a footnote means measured on one of these six systems. All of them ran in emulators, and each differs from a real machine in some way:

| System | Kernel | Not genuine: do not read these as properties of AmigaOS or of the machine |
|---|---|---|
| AmigaOne X5000, FE Update 1, Update 2 with Hotfix, Update 3 | 53.89, 54.30, 54.57 | a private emulator; the systems contain parts of Enhancer Software (third party) |
| Pegasos II with G4, FE Update 2 with Hotfix | 54.30 debug | QEMU; its built-in firmware and a separate loader replace Open Firmware and `amigaboot.of`; a graphics driver that is not from Hyperion; disk filled by a script, not by the installer |
| Sam460ex, FE Update 2 with Hotfix | 54.30 debug | QEMU; U-Boot built for the emulator; disk at an added SATA controller; disk filled by a script |
| Classic: Amiga 4000, CyberStormPPC 604e, AGA, Final Edition 53.71 | 53.70 debug | UAE with the processor core of QEMU; files unpacked, not installed; no PCI bus; one Zorro board belongs to the emulator |

No emulator says anything about speed, caches or electrical behavior. Clock rates reported there are values of the emulator.
