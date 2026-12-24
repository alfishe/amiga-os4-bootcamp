[← Home](../README.md)

# Driver Development

Writing native drivers.

| File | Topic |
|---|---|
| [driver_models.md](driver_models.md) | Start here: which contract each device class uses, choosing the contract, module kind, loader and time of loading, hardware discovery, interrupts, DMA; program that lists the drivers in memory; comparison with 3.x, Linux and Windows, antipatterns, FAQ |
| [pci_drivers.md](pci_drivers.md) | Read a register in ten lines; program or module; find, lock and map a PCI card, share its interrupt, move data by DMA; complete tested program, troubleshooting, antipatterns, comparison with Zorro and Linux, FAQ |
| [exec_device_skeleton.md](exec_device_skeleton.md) | When to write a device; a complete native one step by step: `__device` interface, unit task, quick I/O, abort, safe unload; its test program, from the skeleton to hardware, troubleshooting, antipatterns, FAQ |
| [audio_drivers.md](audio_drivers.md) | An AHI sub-driver: contract, capability flags, playback loop, mode file; a complete driver without hardware, and what a real card adds; troubleshooting, antipatterns, comparison with ALSA, FAQ |
| [usb_function_driver.md](usb_function_driver.md) | A native USB function driver: program or driver, interface or function, descriptor file, claiming, bulk transfers, detach, boot drivers; complete tested driver, troubleshooting, antipatterns, comparison with Linux and `libusb`, FAQ |
