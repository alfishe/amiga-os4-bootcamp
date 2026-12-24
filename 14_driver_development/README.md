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

## Related Articles in Other Sections

A driver author needs these as well; they live where their subject does.

- **Network drivers**: [SANA-II Drivers](../10_networking/sana2_drivers.md) for the contract, [SANA-II Example Driver](../10_networking/sana2_example_driver.md) for a complete one without a card.
- **The module frame**: [Writing a Library](../04_executables/writing_a_library.md) is the prerequisite of every guide above; [A 68k Jump Table](../04_executables/library_68k_jump_table.md) for a device that 68k programs open.
- **Interrupts**: [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md) for what a server may call and touch; [Interrupts and Timers of the X5000](../01_hardware/interrupts_and_timers.md) for the controller and the numbers.
- **Addresses and memory**: [PCI Express on the X5000](../01_hardware/pcie.md) for the three addresses of one register; [Caches and DMA](../17_powerpc/caches_and_dma.md) for what `StartDMA()` does and what it leaves to the driver.
- **The caller's side**: [The Device Model](../09_devices/device_model.md), [Block Storage](../09_devices/block_storage.md), [The USB Stack](../09_devices/usb_stack.md), [AHI](../09_devices/ahi_audio.md).
- **Start with the system**: [Resident Modules](../02_boot/resident_modules.md), [Kicklayout and Loader](../02_boot/kicklayout_and_loader.md), [DOS Boot](../02_boot/dos_boot.md) for announcing a disk.
- **Finding errors**: [Kernel Debug Output](../13_diagnostics/kernel_debug_output.md), [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md), [Known Defects](../13_diagnostics/known_defects.md).
- **A machine to try it on**: [A System to Test On](../12_toolchain/test_system.md), with a section on a test bench for drivers.
