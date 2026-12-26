[← Home](../README.md)

# Hardware

The machines on which AmigaOS 4 runs, one folder for each. Choose your machine; its page describes the hardware and links to the software for it.

| Machine | Processor and design |
|---|---|
| [AmigaOne X5000](x5000/README.md) | P5020 or P5040 (e5500 cores, 2.0 or 2.2 GHz); a system-on-chip with nearly all devices inside, PCI Express |
| [AmigaOne X1000](x1000/README.md) | PA6T-1682M (1.8 GHz); a system-on-chip with a PC south bridge behind PCI Express |
| [Sam460ex](sam460ex/README.md) | 460EX (1.0 to 1.15 GHz); a system-on-chip on a small board; also Sam460cr, Sam460LE and AmigaOne 500 |
| [Pegasos II](pegasos2/README.md) | G3 or G4 (600 MHz or 1.0 GHz) with two bridge chips, PCI and an AGP slot |
| [Classic Amigas with a PowerPC card](classic/README.md) | 603e or 604e (150 to 240 MHz) beside a 68k processor, custom chips, Zorro |

Machines without a folder of their own:

| Machine | What there is |
|---|---|
| AmigaOne SE, XE and Micro-A1 | [Description](../00_overview/hardware_platforms.md#amigaone-se-xe-and-micro-a1), [start of the system](../02_boot/boot_by_machine.md#amigaone-se-xe-and-micro-a1-u-boot-and-the-second-level-booter) |
| Sam440ep | [Description](../00_overview/hardware_platforms.md#sam440ep-and-sam460ex), [comparison with the Sam460ex](sam460ex/sam460ex.md#the-sam-boards), [start of the system](../02_boot/boot_by_machine.md#sam440-and-sam460-the-same-scheme-with-published-source) |
| A1222 | [Description](../00_overview/hardware_platforms.md#a1222), [start of the system](../02_boot/boot_by_machine.md#amigaone-x5000-and-a1222-the-firmware-card); from published text only |

What holds for all machines is elsewhere:

- [Hardware Platforms](../00_overview/hardware_platforms.md): all machines side by side, and which release supports which
- [PowerPC](../17_powerpc/README.md): the processor, starting with [PowerPC for AmigaOS 4](../17_powerpc/powerpc_for_os4.md)
- [Boot by Machine](../02_boot/boot_by_machine.md): how each of them starts
- [Driver Development](../14_driver_development/README.md): the drivers of each machine and how a program finds a device
- [Drivers Across Machines](../14_driver_development/drivers_across_machines.md): what a driver must not assume
