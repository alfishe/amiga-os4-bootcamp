[← Home](../../README.md) · [Hardware](../README.md)

# AmigaOne X5000

Desktop computer with a Freescale P5020 (X5000/20) or P5040 (X5000/40). Nearly all devices sit inside the processor chip. Start with the overview of the machine; the other articles each take one part of the hardware.

| File | Topic |
|---|---|
| [amigaone_x5000.md](amigaone_x5000.md) | The machine and its board: key data, the two models, revisions, buses and slots, blocks of the P5020 and what works, devices on the board, clocks, reset and power lines, unused hardware, comparison |
| [address_map.md](address_map.md) | How to classify a pointer, effective and physical address map at boot and at run time, TLB1 entries, SoC register offsets, registers of the interrupt controller |
| [pcie.md](pcie.md) | PCI Express of the X5000: two controllers and their slots, three address spaces with the windows, configuration space, what the boot scan finds and assigns, interrupt lines, I/O window, DMA path and PAMU, byte order at each border |
| [sata.md](sata.md) | The two SATA controllers of the P5020: Freescale interface instead of AHCI, ports and lanes, how a command runs, command slots, registers with bits, finding a drive, optical drives, comparison |
| [xena_and_xorro.md](xena_and_xorro.md) | Xena, the XMOS microcontroller: chip and threads, mailbox and registers of the board logic (CPLD), both interrupts, loading by JTAG or from flash, contacts of the Xorro slot, serial header, state under AmigaOS, difference from the X1000 |
| [interrupts_and_timers.md](interrupts_and_timers.md) | The MPIC and its registers, three numbering schemes, interrupt numbers of the X5000, equal priorities, time base, decrementer, watchdog, unused timers |

## Software for This Machine

- **Start of the system**: [the firmware card](../../02_boot/boot_by_machine.md#amigaone-x5000-and-a1222-the-firmware-card), [what AmigaOS expects of the hardware](../../02_boot/what_the_system_needs.md)
- **Drivers and finding a device**: [Programming the AmigaOne X5000](../../14_driver_development/machine_x5000.md)
- **PCI cards**: [PCI Access on the X5000](../../14_driver_development/x5000_pci_access.md)
- **Interrupts and time**: [Interrupts and Timing on the X5000](../../14_driver_development/x5000_interrupts_and_timing.md)
