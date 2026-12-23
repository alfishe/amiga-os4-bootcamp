[← Home](../README.md)

# Hardware

The PowerPC machines as the operating system sees them.

| File | Topic |
|---|---|
| [pcie.md](pcie.md) | PCI Express on the X5000: three address spaces, boot scan, BAR mapping, interrupts, byte order |
| [powerpc_for_os4.md](powerpc_for_os4.md) | CPU families, `GetCPUInfo()`, FPU and SPE, AltiVec, why 64-bit registers are not safe, cache lines, compiler options |
| [amigaone_x5000.md](amigaone_x5000.md) | The board of the X5000 block by block: SoC devices, slots, clocks, firmware leftovers, and the driver of each device |
| [address_map.md](address_map.md) | Effective and physical address map at boot and at run time, SoC register offsets, how to classify a pointer |
| [interrupts_and_timers.md](interrupts_and_timers.md) | From device to interrupt server: MPIC, three numbering schemes, decrementer shared by scheduler and timer.device, time base, watchdog |
| [classic_powerpc.md](classic_powerpc.md) | OS 4 on BlizzardPPC and CyberStormPPC: hand-over from the 68k, memory classes, Zorro memory as swap, custom chip interrupts, 68k drivers, bus boards, tests that lie on other machines |
