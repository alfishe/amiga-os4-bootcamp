[← Home](../README.md)

# Driver Development

Writing native drivers.

| File | Topic |
|---|---|
| [driver_models.md](driver_models.md) | Start here: which contract each device class uses, choosing the contract with a link to each guide, module kind and processor mode, loader and time of loading, hardware discovery, interrupts, DMA; program that lists the drivers in memory; comparison with 3.x, Linux and Windows including locking, antipatterns, FAQ |
| [pci_drivers.md](pci_drivers.md) | Read a register in ten lines; program or module; find, lock and map a PCI card, where a module takes the lock, share its interrupt, move data by DMA, the recipe for a descriptor ring, the orderly end; complete program, run on the emulated X5000 before its last change; what differs on other machines, troubleshooting, antipatterns, comparison with Zorro and Linux, FAQ |
| [reset_callbacks.md](reset_callbacks.md) | Stopping a card before a restart: `AddResetCallback()` and `RemResetCallback()` with prototype and context (user mode, under `Forbid()`), which kinds of restart reach the callback and which do not, why a driver must also reset its card at start; complete program for a network chip (compiles, not run), pitfalls, comparison with the 3.x keyboard reset handler and Linux, what is not known |
| [drivers_across_machines.md](drivers_across_machines.md) | What a PCI driver must not assume, machine by machine: register pointer against address register, I/O ports, configuration space, DMA addresses, cache coherency and line size, interrupt controllers and shared lines on the X5000, X1000, Sam460ex, Pegasos II and Classic bus boards; what an emulator cannot show; program that prints the facts of the machine it runs on; what is not known |
| [exec_device_skeleton.md](exec_device_skeleton.md) | When to write a device; a complete native one step by step: `__device` interface, unit task, open flags, quick I/O, abort, safe unload; its test program, from the skeleton to hardware, 68k callers, porting a 3.x device, the device as a Kickstart module (resident flags; not built), troubleshooting, antipatterns, FAQ |
| [block_device_driver.md](block_device_driver.md) | A disk driver on top of the device skeleton: who sends what (mounter, cache library, CDFileSystem), the command set with what is required and why, 64-bit offsets, `DriveGeometry` and `DriveGeometry64`, change interrupts, `HD_SCSICMD` and the three commands a disk imitates, error codes, a unit number per medium and `NSCMD_TD_CHANGEUNIT`, announcing to mounter.library with hook and time limit; example of a RAM-backed unit (compiles, not run), stated gaps, pitfalls, comparison with 3.x and Linux, FAQ |
| [audio_drivers.md](audio_drivers.md) | An AHI sub-driver: contract, capability flags, playback loop, mode file; a complete driver without hardware, and what a real card adds; troubleshooting, antipatterns, comparison with ALSA, FAQ |
| [usb_function_driver.md](usb_function_driver.md) | A native USB function driver: program or driver, interface or function, descriptor file, claiming, bulk transfers, a control request, the read loop of an interrupt endpoint, detach, boot drivers, offering an Exec device (design, not built); complete tested driver, troubleshooting, antipatterns, comparison with Linux and `libusb`, FAQ |

## By Machine

Which driver serves which part, how a program finds a device, and what goes wrong on this machine. The machines themselves are described in [Hardware](../01_hardware/README.md).

| File | Topic |
|---|---|
| [machine_x5000.md](machine_x5000.md) | AmigaOne X5000: the driver of each block with interrupt numbers, register model of each block, finding a device, a program that lists the drivers present, what the firmware leaves behind, GPIO writes, pitfalls |
| [x5000_pci_access.md](x5000_pci_access.md) | PCI cards of the X5000 from a program: which address for which purpose, `BaseAddress` against `Physical`, I/O ports, `MapInterrupt()`, no MSI, DMA addresses, who swaps bytes, rules for fixed addresses, a program that lists the bus, pitfalls, comparison with Zorro and Linux, FAQ |
| [x5000_interrupts_and_timing.md](x5000_interrupts_and_timing.md) | Interrupts and time on the X5000: from the line to the server step by step, which number `AddIntServer()` takes, servers of a running system, rules, how timer.device and the scheduler share the decrementer, a program that measures waits, choosing a time source, pitfalls, comparison with 3.x and Linux |
| [machine_x1000.md](machine_x1000.md) | AmigaOne X1000: the driver of each part, the Ethernet port without a driver, Xena units, finding a device, a program that sorts the PCI devices (compiles, not run), pitfalls, what is not documented |
| [machine_sam460ex.md](machine_sam460ex.md) | Sam460ex: telling the models apart with a program (compiles, not run), finding a device, the driver of each block, kernel mappings, interrupt numbers, time base, pitfalls (J16, 36-bit addresses, EHCI against OHCI, emulator against board), what is not known |
| [machine_pegasos2.md](machine_pegasos2.md) | Pegasos II: finding a device, a program that names the on-board PCI devices (compiles, not run), the driver of each block, interrupts, what the kernel needs from the device tree, what the emulator showed, pitfalls, what is not known |
| [machine_classic.md](machine_classic.md) | Classic Amigas: when special code is needed, testing for custom chips, chip memory, interrupts, chip registers from native code, 68k drivers, PCI bus boards, drivers on the disc, pitfalls |

## Related Articles in Other Sections

A driver author needs these as well; they live where their subject does.

- **Network drivers**: [SANA-II Drivers](../10_networking/sana2_drivers.md) for the contract, [SANA-II Example Driver](../10_networking/sana2_example_driver.md) for a complete one without a card.
- **The module frame**: [Writing a Library](../04_executables/writing_a_library.md) is the prerequisite of every guide above; [A 68k Jump Table](../04_executables/library_68k_jump_table.md) for a device that 68k programs open.
- **Interrupts**: [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md) for what a server may call and touch; [Interrupts and Timers of the X5000](../01_hardware/x5000/interrupts_and_timers.md) for the controller and the numbers.
- **Addresses and memory**: [PCI Express on the X5000](../01_hardware/x5000/pcie.md) for the three addresses of one register; [Caches and DMA](../17_powerpc/caches_and_dma.md) for what `StartDMA()` does and what it leaves to the driver.
- **The caller's side**: [The Device Model](../09_devices/device_model.md), [Block Storage](../09_devices/block_storage.md), [The USB Stack](../09_devices/usb_stack.md), [AHI](../09_devices/ahi_audio.md).
- **Start with the system**: [Resident Modules](../02_boot/resident_modules.md), [Kicklayout and Loader](../02_boot/kicklayout_and_loader.md), [DOS Boot](../02_boot/dos_boot.md) for announcing a disk.
- **Finding errors**: [Kernel Debug Output](../13_diagnostics/kernel_debug_output.md), [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md), [Known Defects](../13_diagnostics/known_defects.md).
- **A machine to try it on**: [A System to Test On](../12_toolchain/test_system.md), with a section on a test bench for drivers.
