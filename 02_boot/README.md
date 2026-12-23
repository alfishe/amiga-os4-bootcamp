[← Home](../README.md)

# Boot Sequence

From power-on to the Workbench on an AmigaOne X5000.

| File | Topic |
|---|---|
| [boot_overview.md](boot_overview.md) | The whole boot chain on one page: stages, who loads whom, log milestones, comparison with 3.x |
| [firmware_and_amigaboot.md](firmware_and_amigaboot.md) | Boot card, U-Boot, firmware variables, amigaboot and its contract with the loader |
| [kicklayout_and_loader.md](kicklayout_and_loader.md) | Kicklayout syntax, module linking, relocation, memory layout, hand-over to the kernel |
| [kernel_coldstart.md](kernel_coldstart.md) | `HAL_start`, MMU set-up, memory systems, ExecBase, StartExec, first tasks |
| [resident_modules.md](resident_modules.md) | All 87 residents of a running system in start order: priority, flags, file, role |
| [dos_boot.md](dos_boot.md) | diskboot, mounter, bootmenu, strap, dos.library, Startup-Sequence, Workbench |
| [startup_to_workbench.md](startup_to_workbench.md) | From the first Shell to the desktop: every step of the Startup-Sequence, what waits and what runs in parallel, preferences, network, why the WBStartup drawer is not read, finding the step that hangs |
