[← Home](../README.md)

# Boot Sequence

Between the power button of an AmigaOne X5000 and its desktop, half a dozen programs hand the machine to each other, and each of them can be the one that stops. AmigaOS has no ROM here: a memory card starts the firmware, the firmware reads the Kickstart from disk, a loader links it, and a kernel builds everything else from nothing. Begin with the overview, or go straight to the stage where your machine hangs.

| Article | What you find there |
|---|---|
| [From Power-On to Workbench](boot_overview.md) | The whole chain on one page, and how to tell from the serial log which program was running when it stopped. |
| [Firmware and amigaboot](firmware_and_amigaboot.md) | Why AmigaOS is only a setting in the firmware, which variables decide, and how not to lose them. |
| [Kicklayout and Loader](kicklayout_and_loader.md) | How fifty files become one Kickstart, how to add a second configuration, and how to translate a crash address. |
| [Kernel Cold Start](kernel_coldstart.md) | How the kernel gets from no memory and no tasks to multitasking, and which memory it really protects. |
| [Resident Modules](resident_modules.md) | All 87 Kickstart modules in start order, and the flags and priority that your own module needs. |
| [The DOS Boot](dos_boot.md) | How a driver announces a disk, how `strap` picks one, and why a partition may be passed over. |
| [From Startup to Workbench](startup_to_workbench.md) | What each command of the Startup-Sequence starts or waits for, and which step is guilty when the desktop stays away. |
