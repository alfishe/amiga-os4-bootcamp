[← Home](../README.md)

# Hardware

An AmigaOne X5000 is nearly a computer on one chip, and a Classic Amiga with a PowerPC card is two computers that share a bus. AmigaOS 4 runs on both and shows a program almost the same machine. The word "almost" is what these pages are about: which addresses are real, who delivers an interrupt, how long a cache line is, and which hardware nobody uses.

| Article | What you find there |
|---|---|
| [PowerPC for AmigaOS 4](powerpc_for_os4.md) | How one binary runs on every machine, and why the compiler option for your own CPU can give wrong numbers. |
| [AmigaOne X5000](amigaone_x5000.md) | What is on the board, which driver serves it, and which parts of the chip lie idle. |
| [Address Map of the X5000](address_map.md) | What a pointer from a crash log points to, and where each register block lies. |
| [PCI Express on the X5000](pcie.md) | Why one card register has three addresses, how to get the right one, and who swaps the bytes. |
| [Interrupts and Timers of the X5000](interrupts_and_timers.md) | How a device reaches your interrupt server, which number to use, and how one register keeps time for everybody. |
| [AmigaOS 4 on Classic PowerPC Cards](classic_powerpc.md) | How the 68k starts the PowerPC and is switched off, and why a Zorro memory board does not add free memory. |
| [Hardware Access on a Classic Amiga](classic_hardware_access.md) | How to reach Paula, Zorro boards and PCI cards under AmigaOS 4, which drivers are still 68k code, and what is slow. |
