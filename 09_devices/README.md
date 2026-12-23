[← Home](../README.md)

# Devices

Exec devices and the hardware behind them.

| File | Topic |
|---|---|
| [ahi_audio.md](ahi_audio.md) | Sound: the path from a program through AHI, mixer and driver to the card; modes, units, sharing; audio.device as an AHI client |
| [device_model.md](device_model.md) | Devices from the caller's side: life of an IORequest, who runs a command, quick I/O, `__device` and `main` interfaces, New Style Device query, abort and time limits, buffer rules |
| [block_storage.md](block_storage.md) | One read from `Read()` to the SATA controller and back: diskcache.library, the port task, DMA descriptors, disk commands and which driver knows them, USB disks, flushing |
| [usb_stack.md](usb_stack.md) | The USB stack: modules and tasks, boot drivers and full boot, driver choice, claiming, transfers, versions |
| [disks_and_partitions.md](disks_and_partitions.md) | What mounter.library does with a disk: RDB, MBR, GPT and unpartitioned media, choice of file system, names and boot priority, unplugging, limits above 2 TiB, reading an RDB |
| [cd_and_optical.md](cd_and_optical.md) | Optical drives without cd.device: discovery, SCSI commands on the wire, why a disc changes its DOS name, choice between ISO, Rock Ridge, Joliet and HFS, audio tracks as AIFF files, booting from a CD |
| [timer_device.md](timer_device.md) | One decrementer for everything: units and why `UNIT_VBLANK` equals `UNIT_MICROHZ`, the E-clock of four machines, `ITimer`, measured delays, periodic work without drift, time limits |
| [amigainput.md](amigainput.md) | Joysticks and gamepads: the way from a USB gamepad through HID driver and usbhidgate.library, which drivers are loaded, absent devices in the list, polling and events measured with the mouse, testing without a joystick, what is missing for a driver author |
