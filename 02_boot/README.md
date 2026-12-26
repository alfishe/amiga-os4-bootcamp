[← Home](../README.md)

# Boot Sequence

From power-on to the Workbench on an AmigaOne X5000.

The map shows the whole chain in the order in which the programs run. Each box names the article that describes it, and the three frames say where the code of that part is stored.

```mermaid
flowchart TB
    subgraph CARD["microSD boot card"]
        direction LR
        A["U-Boot: memory,<br/>PCI Express, disk<br/>drivers, menu<br/>firmware_and_amigaboot.md"] -->|"boota"| B["amigaboot: finds a<br/>Kicklayout, reads all<br/>its files raw<br/>firmware_and_amigaboot.md"]
    end
    subgraph KICK["Boot partition, drawer Kickstart"]
        direction LR
        C["loader: sorts the sections,<br/>relocates, calls the kernel<br/>kicklayout_and_loader.md"] -->|"HAL_start"| D["kernel cold start: MMU,<br/>memory, ExecBase,<br/>first task<br/>kernel_coldstart.md"]
        D -->|"RomTag scan"| E["residents: SINGLETASK and<br/>COLDSTART passes<br/>resident_modules.md"]
        E -->|"priority -45 to -60"| F["boot nodes, boot menu,<br/>strap, dos.library,<br/>Initial CLI<br/>dos_boot.md"]
    end
    subgraph SYS["Boot partition, the rest"]
        direction LR
        H["S:Startup-Sequence:<br/>about 30 commands<br/>startup_to_workbench.md"] -->|"LoadWB"| I["Workbench and the<br/>WBStartup list<br/>startup_to_workbench.md"]
    end
    CARD -->|"jump to byte 0<br/>of the loader"| KICK
    KICK -->|"boot volume mounted,<br/>Initial CLI opens the script"| SYS
```

*Read it top down for the time order. [boot_overview.md](boot_overview.md) covers all three frames on one page and tells from a serial log in which box a start has stopped.*

| File | Topic |
|---|---|
| [boot_overview.md](boot_overview.md) | The whole boot chain on one page: what the Kickstart is, seven stages and who loads whom, reading the serial log to find the stage that failed, three places for a disk driver, other machines, comparison with AmigaOS 3.x and Linux |
| [boot_by_machine.md](boot_by_machine.md) | The five ways AmigaOS 4 reaches its kernel, machine by machine: 68k ROM and BootLoader on Classic, U-Boot with the SLB in boot blocks on AmigaOne and Sam, Open Firmware and amigaboot.of on the Pegasos II, CFE on the X1000, the firmware card of X5000 and A1222; matrix of firmware, loader, settings and early output, what is known of the hand-over to loader and kernel on each machine, kernel differences, the same setting on each machine, where a start stops |
| [firmware_and_amigaboot.md](firmware_and_amigaboot.md) | U-Boot and its variables, changing them from U-Boot and from AmigaOS, how amigaboot finds and loads a Kickstart, what both print on the serial port, Kickstart and boot volume as two decisions, layout of the boot card, summary of the contract with the loader, which firmware, amigaboot and loader each release brings |
| [kicklayout_and_loader.md](kicklayout_and_loader.md) | Syntax of the kicklayout, adding a second configuration, what the loader does, data files as modules, when to add a module, loader error messages, memory layout, relocation of a crash address, hand-over to the kernel |
| [loader_contract.md](loader_contract.md) | Reference for the three hand-overs of the X5000 boot, offset by offset: the block and the `UBootAPI` table between U-Boot and amigaboot, the file list, boot information block and required processor state at the entry of the loader, the registers at `HAL_start`, `HAL_BootArea` and one module table entry; the emulator's direct boot as the smallest working case; what stand-in loaders show for Pegasos II and AmigaOne |
| [kernel_coldstart.md](kernel_coldstart.md) | The seven phases from `HAL_start` to multitasking: address map, MMU set-up and access rights, memory systems, ExecBase, StartExec, first tasks; which phase printed a log line, how the kernel identifies the machine; time base and quantum, kernel options, addresses on other machines |
| [resident_modules.md](resident_modules.md) | `struct Resident` field by field, the three start passes and the order within them, all 87 residents of a running system with priority, flags, file and role, flags and priority for a new module, other machines and kernels |
| [dos_boot.md](dos_boot.md) | How a disk becomes a boot node: diskboot, mounter.library and `AnnounceDevice()`; boot menu, how `strap` chooses the boot volume, start of dos.library, which hook to use, a listing of boot priorities |
| [startup_to_workbench.md](startup_to_workbench.md) | From the first Shell to the desktop: every step of the Startup-Sequence, what waits and what runs in parallel, preferences, network, why the WBStartup drawer is not read, where to add a program, finding the step that hangs |
| [classic_start_and_memory.md](classic_start_and_memory.md) | How AmigaOS 4 starts on a Classic Amiga and what it does with the memory: hand-over from the 68k, what the kernel finds at its entry, memory classes, Zorro memory as swap, `NORAMPAGER`, which memory option to use |
| [what_the_system_needs.md](what_the_system_needs.md) | What must answer for an X5000 to reach the Workbench: where the boot touches hardware first, the hard requirements with the bits that must clear by themselves, what may be missing and what each absence costs (SD card, clock chip, SATA, USB, Ethernet), register-level additions of the kernels 54.30 and 54.57, one table of all differences between the emulated and the real e5500 with links, and what is known for the other boards |
