[← Home](../README.md)

# Devices

A device takes a request, goes away, and answers later. AmigaOS 4 kept this idea from 1985 and changed nearly everything behind it: the timer has a new clock, sound no longer needs Paula, and disks are found instead of configured. Start with the device model if you want to talk to any of them; the other articles follow one kind of hardware each.

| Article | What you find there |
|---|---|
| [The Device Model — Who Owns a Request After `AbortIO()`](device_model.md) | Send commands to any device, wait for them with a time limit, and know when the buffer is yours again. |
| [timer.device — Waiting and Measuring Time](timer_device.md) | Choose the right way to wait or measure time, and build a periodic beat that does not drift. |
| [Block Storage — From `Read()` to the Disk](block_storage.md) | Follow a read from your program to the disk, and learn which sizes, alignments and commands to use. |
| [Disks and Partitions — How Disks Become Volumes, and the 2 TiB Limit](disks_and_partitions.md) | Understand how a plugged-in disk gets its volumes and names, and why space above 2 TiB is dangerous. |
| [CD and Optical Drives — Why `CD1:` Becomes `CD2:`](cd_and_optical.md) | See why a disc changes its DOS name, how audio tracks become files, and what makes a disc bootable. |
| [The USB Stack — How Drivers Are Found, Started and Replaced](usb_stack.md) | Learn how the stack finds and starts drivers, and list everything on the bus from your own program. |
| [Sound — How AHI Plays, Mixes and Shares the Card](ahi_audio.md) | Play a gapless stream or notes with exact timing, and find out why the sound card may be busy. |
| [AmigaInput — Finding a Joystick That Is Really There](amigainput.md) | Read joysticks and gamepads without falling for absent devices, wrong offsets or mixed modes. |
