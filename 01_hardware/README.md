[← Home](../README.md)

# Hardware

The PowerPC machines as the operating system sees them.

| File | Topic |
|---|---|
| [pcie.md](pcie.md) | PCI Express on the X5000: reaching a card, three address spaces, configuration space, boot scan, interrupts, DMA, byte order, a program that lists the bus, comparison with Zorro and Linux |
| [powerpc_for_os4.md](powerpc_for_os4.md) | What a C program sees of the processor: safe compiler options, CPU families, `GetCPUInfo()`, FPU and SPE, AltiVec, why 64-bit registers are not safe, cache lines, alignment |
| [amigaone_x5000.md](amigaone_x5000.md) | The board of the X5000 block by block: SoC devices, buses and slots, the driver of each device, clocks, how to find a device, unused hardware, what the firmware leaves behind |
| [address_map.md](address_map.md) | How to classify a pointer, effective and physical address map at boot and at run time, TLB1 entries, SoC register offsets, registers of the interrupt controller |
| [interrupts_and_timers.md](interrupts_and_timers.md) | From device to interrupt server: MPIC, three numbering schemes, interrupt numbers of the X5000, decrementer shared by scheduler and timer.device, time base, watchdog, choosing a time source |
| [classic_powerpc.md](classic_powerpc.md) | OS 4 on BlizzardPPC and CyberStormPPC: hand-over from the 68k, memory classes, Zorro memory as swap, which memory option to use, comparison with PowerUP and WarpOS, board registers, address map |
| [classic_hardware_access.md](classic_hardware_access.md) | How programs and drivers reach the hardware of a Classic Amiga under OS 4: when special code is needed, testing for custom chips, chip memory, interrupts, 68k drivers, bus speeds, PCI bus boards, list of drivers |
