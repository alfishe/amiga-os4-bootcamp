[← Home](../README.md)

# Devices

Exec devices and the hardware behind them.

| File | Topic |
|---|---|
| [ahi_audio.md](ahi_audio.md) | Sound: playing a buffer and a gapless stream, choice between device and low-level interface, the path from a program through AHI, mixer and driver to the card; who can play at the same time; modes, units and preferences; audio.device as an AHI client; antipatterns, comparison with Paula and ALSA, FAQ |
| [sound_for_games.md](sound_for_games.md) | Sound for a game or media player: one path for music and effects, several sounds at once through requests or channels with two programs that compile, one-shot and looped sounds, a stream on a channel, playback position for audio and video sync, where latency comes from, pause and volume, the late buffer, table of sample formats, sound hardware and driver per machine, sound over HDMI, which findings are AHI rules and which belong to one driver |
| [device_model.md](device_model.md) | Devices from the caller's side: basic use in seven steps, life of an IORequest, who runs a command, quick I/O, `__device` and `main` interfaces, New Style Device query, buffer rules, error codes, abort and time limits; when to use a device directly, antipatterns, comparison with `io_uring` and overlapped I/O, FAQ |
| [block_storage.md](block_storage.md) | Choosing between files, partition and raw disk; one read from `Read()` to the SATA controller and back; diskcache.library and its 64 KiB limit, flushing, disk commands and which driver knows them, USB disks, first block of a partition as an example; inside the SATA driver: port task, DMA descriptors |
| [usb_stack.md](usb_stack.md) | The USB stack: terms, modules and tasks, boot drivers and full boot, driver choice, claiming, transfers, host controllers; program that lists the bus; versions and what each one added; which way in for which task, antipatterns, comparison with Linux, FAQ |
| [disks_and_partitions.md](disks_and_partitions.md) | What mounter.library does with a disk: choosing a partition table, RDB, MBR, GPT and unpartitioned media, choice of file system, names and boot priority, unplugging, reading an RDB, the 2 TiB limit layer by layer, antipatterns, FAQ |
| [cd_and_optical.md](cd_and_optical.md) | Optical drives without cd.device: basic use, discovery, why a disc changes its DOS name, choice between ISO, Rock Ridge, Joliet and HFS, audio tracks as AIFF files, SCSI commands on the wire, booting from a CD, images; reading a table of contents, antipatterns, FAQ |
| [timer_device.md](timer_device.md) | Waiting and measuring: basic use, the six units and why `UNIT_VBLANK` equals `UNIT_MICROHZ`, choosing between unit, function and `Delay()`, one decrementer for everything, the E-clock of four machines, measured latency, `ITimer`, periodic work without drift, time limits, antipatterns, comparison with POSIX and Windows, FAQ |
| [amigainput.md](amigainput.md) | Joysticks and gamepads: basic use, when to use AmigaInput, the way from a USB gamepad through HID driver and usbhidgate.library, which drivers are loaded, absent devices in the list, polling and events measured with the mouse, testing without a joystick, lowlevel.library, what is missing for a driver author, antipatterns, FAQ |
