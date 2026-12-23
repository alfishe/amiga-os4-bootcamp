[← Home](../README.md)

# Driver Development

Writing native drivers.

| File | Topic |
|---|---|
| [driver_models.md](driver_models.md) | Which contract each device class uses: module kind, loader, interface, hardware discovery, interrupts, DMA |
| [pci_drivers.md](pci_drivers.md) | Find, lock and map a PCI card, share its interrupt, move data by DMA; complete tested program |
| [exec_device_skeleton.md](exec_device_skeleton.md) | A complete native device: `__device` interface, unit task, quick I/O, abort, safe unload; with its test program |
| [audio_drivers.md](audio_drivers.md) | An AHI sub-driver: contract, playback loop, mode file; a complete driver without hardware, and what a real card adds |
| [usb_function_driver.md](usb_function_driver.md) | A native USB function driver: descriptor file, claiming, bulk transfers, detach; complete tested driver |
