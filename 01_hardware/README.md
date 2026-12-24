[← Home](../README.md)

# Hardware

The PowerPC machines as the operating system sees them.

| File | Topic |
|---|---|
| [pcie.md](pcie.md) | PCI Express on the X5000: reaching a card, three address spaces, configuration space, boot scan, interrupts, DMA, byte order, a program that lists the bus, comparison with Zorro and Linux |
| [powerpc_for_os4.md](powerpc_for_os4.md) | What a C program sees of the processor: safe compiler options, CPU families, `GetCPUInfo()`, FPU and SPE, AltiVec, why 64-bit registers are not safe, cache lines, alignment |
| [amigaone_x5000.md](amigaone_x5000.md) | The board of the X5000 block by block: SoC devices, buses and slots, the driver of each device, clocks, how to find a device, unused hardware, what the firmware leaves behind |
| [amigaone_x1000.md](amigaone_x1000.md) | The board of the X1000 ("Nemo") at bus level: PA6T-1682M with its blocks as PCI devices on bus 0, SB600 south bridge behind one root port, slots, physical address map, interrupt inputs, the AmigaOS driver of each device and what has none (on-board Ethernet, second core), Xena and Xorro wiring, comparison with the X5000; from published sources, not checked on hardware |
| [sam460ex.md](sam460ex.md) | The Sam460ex at bus level: at a glance, the buses of the 460EX (PLB, AHB, OPB, DCR, EBC) and what hangs on each, SATA or the one-lane PCIe slot, the cascade of four interrupt controllers, 36-bit address map with the firmware's 32-bit windows, the AmigaOS driver of each block, unused hardware, Sam440ep, Sam460cr/LE and X5000 compared, what the emulated board lacks |
| [pegasos2.md](pegasos2.md) | The Pegasos II block by block: MV64361 system controller and VT8231 south bridge, the two PCI buses with device numbers and the AGP slot wired as 66 MHz PCI, the interrupt chain from the 8259 pair into the Marvell chip, address map, the AmigaOS driver of each device, what has no driver (gigabit port, FireWire), comparison with the first Pegasos, AmigaOne XE and X5000 |
| [address_map.md](address_map.md) | How to classify a pointer, effective and physical address map at boot and at run time, TLB1 entries, SoC register offsets, registers of the interrupt controller |
| [what_the_system_needs.md](what_the_system_needs.md) | What must answer for an X5000 to reach the Workbench: where the boot touches hardware first, the hard requirements with the bits that must clear by themselves, what may be missing and what each absence costs (SD card, clock chip, SATA, USB, Ethernet), register-level additions of the kernels 54.30 and 54.57, one table of all differences between the emulated and the real e5500 with links, and what is known for the other boards |
| [interrupts_and_timers.md](interrupts_and_timers.md) | From device to interrupt server: MPIC, three numbering schemes, interrupt numbers of the X5000, decrementer shared by scheduler and timer.device, time base, watchdog, choosing a time source |
| [classic_powerpc.md](classic_powerpc.md) | OS 4 on BlizzardPPC and CyberStormPPC: hand-over from the 68k, memory classes, Zorro memory as swap, which memory option to use, comparison with PowerUP and WarpOS, board registers, address map |
| [classic_hardware_access.md](classic_hardware_access.md) | How programs and drivers reach the hardware of a Classic Amiga under OS 4: when special code is needed, testing for custom chips, chip memory, interrupts, 68k drivers, bus speeds, PCI bus boards, list of drivers |
