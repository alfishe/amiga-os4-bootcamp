[← Home](../README.md)

# Boot Sequence

From power-on to the Workbench on an AmigaOne X5000.

| File | Topic |
|---|---|
| [boot_overview.md](boot_overview.md) | The whole boot chain on one page: what the Kickstart is, seven stages and who loads whom, reading the serial log to find the stage that failed, three places for a disk driver, other machines, comparison with AmigaOS 3.x and Linux |
| [firmware_and_amigaboot.md](firmware_and_amigaboot.md) | U-Boot and its variables, changing them from U-Boot and from AmigaOS, how amigaboot finds and loads a Kickstart, Kickstart and boot volume as two decisions, layout of the boot card, contract with the loader |
| [kicklayout_and_loader.md](kicklayout_and_loader.md) | Syntax of the kicklayout, adding a second configuration, what the loader does, data files as modules, when to add a module, loader error messages, memory layout, relocation of a crash address, hand-over to the kernel |
| [kernel_coldstart.md](kernel_coldstart.md) | The seven phases from `HAL_start` to multitasking: address map, MMU set-up and access rights, memory systems, ExecBase, StartExec, first tasks; time base and quantum, kernel options, addresses on other machines |
| [resident_modules.md](resident_modules.md) | `struct Resident` field by field, the three start passes and the order within them, all 87 residents of a running system with priority, flags, file and role, flags and priority for a new module, other machines and kernels |
| [dos_boot.md](dos_boot.md) | How a disk becomes a boot node: diskboot, mounter.library and `AnnounceDevice()`; boot menu, how `strap` chooses the boot volume, start of dos.library, which hook to use, a listing of boot priorities |
| [startup_to_workbench.md](startup_to_workbench.md) | From the first Shell to the desktop: every step of the Startup-Sequence, what waits and what runs in parallel, preferences, network, why the WBStartup drawer is not read, where to add a program, finding the step that hangs |
