[← Home](../README.md)

# Driver Development

Your card is in the slot, and AmigaOS 4 does not care: nothing looks for a driver unless the class of the hardware provides for it. So begin with the driver models, which tell you what to write and who will call it. The four guides after it each contain a complete driver or program that compiles.

| Article | What you find there |
|---|---|
| [Driver Models — Which Kind of Module Your Hardware Needs](driver_models.md) | Find out which kind of module your hardware needs, who loads it, and what it may use at that time. |
| [PCI Drivers — From Finding the Card to a Clean Shutdown](pci_drivers.md) | Find and claim a card, reach its registers, share its interrupt and move data by DMA without corrupting memory. |
| [Exec Device Skeleton — How to Queue, Abort and Unload](exec_device_skeleton.md) | Build a native device that queues, aborts and unloads safely, and test it with a program that provokes the races. |
| [Writing an AHI Audio Driver — First Without a Sound Card](audio_drivers.md) | Get a sound driver running without hardware, then replace the simulated chip with a real card. |
| [Writing a USB Function Driver — One C File Instead of the SDK Template](usb_function_driver.md) | Write a driver that starts when its USB device is plugged in and leaves when it is pulled out. |
