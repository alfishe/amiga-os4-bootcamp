# AmigaOS 4 Bootcamp — Developer's Guide and Reference

**From power-on to shaders and drivers, on PowerPC**

> A technical reference and course for AmigaOS 4: how the system is built, how to program it, and how to look inside it. For newcomers who can read C, and for experienced Amiga developers.

---

## What Is AmigaOS 4?

AmigaOS 4 is the version of AmigaOS for PowerPC processors; AmigaOS is the operating system of the Amiga computers that Commodore sold until 1994. Hyperion Entertainment developed it from the sources of AmigaOS 3.1. Version 4.0 was released in 2006, version 4.1 in 2008, and the current 4.1 Final Edition received its latest update in October 2025. It runs on Classic Amigas with a PowerPC accelerator card and on machines built for it, from the AmigaOne of the early 2000s to the AmigaOne X5000 and A1222.

For a user it is still an Amiga: Workbench, screens, the Shell, ARexx. For a programmer the familiar libraries, devices and message ports are there as well, but the technology behind them is new:

| | AmigaOS 3.x | AmigaOS 4 | Read more |
|---|---|---|---|
| Processor | Motorola 68k | PowerPC | [PowerPC for AmigaOS 4](17_powerpc/powerpc_for_os4.md) |
| Kickstart | in ROM | files on disk, loaded at every start | [From Power-On to Workbench](02_boot/boot_overview.md) |
| Library calls | jump table in front of the library base | interfaces, structures of function pointers | [Libraries and Interfaces](03_exec/libraries_and_interfaces.md) |
| Program files | HUNK | ELF | [ELF Executables](04_executables/elf_executables.md) |
| Memory | physical addresses, chip and fast RAM | virtual addresses, one address space shared by all programs | [Memory](03_exec/memory.md) |
| Graphics | bitplanes, custom chips | graphics cards, windows composited by the GPU where the driver can | [Graphics Evolution](06_graphics/graphics_evolution.md) |
| 68k programs | native | emulated, if they use the system and not the custom chips | [68k Code and Petunia](04_executables/petunia_68k.md) |

## Why This Exists

Most Amiga documentation describes the 68k system, and much of it is wrong for AmigaOS 4. What is published about AmigaOS 4 is spread over the SDK, a wiki, forums and read-me files, and some of it exists nowhere but in the code. This repository brings it together in one cross-linked place, checked against the SDK and running systems.

The 68k system has a base of its own: [amiga-bootcamp](https://github.com/alfishe/amiga-bootcamp).

### What's Inside

| Layer | Coverage |
|---|---|
| **[Overview](00_overview/README.md)** | History, machines, versions, entry for POSIX programmers, porting from 3.x, glossary |
| **[Hardware](01_hardware/README.md)** and **[PowerPC](17_powerpc/README.md)** | one folder for each machine: X5000, X1000, Sam460ex, Pegasos II, Classic Amigas; instruction set, caches, MMU, exceptions, performance |
| **[Boot](02_boot/README.md)** | Firmware, amigaboot, Kicklayout, kernel start, DOS boot, Workbench |
| **[Exec kernel](03_exec/README.md)** | Interfaces, memory, tasks, messages, locks, interrupts, virtual memory |
| **[Executables](04_executables/README.md)** | ELF, shared objects, PowerPC ABI, writing a library, 68k emulation |
| **[DOS](05_dos/README.md)** | Files, processes, Shell, handlers, file systems |
| **[Graphics](06_graphics/README.md)** and **[3D](07_3d/README.md)** | Bitmaps, screen modes, video memory, compositing, drivers; Warp3D, MiniGL, Warp3D Nova, OpenGL ES 2 |
| **[User interface](08_gui/README.md)** | Intuition, ReAction, BOOPSI, input |
| **[Devices](09_devices/README.md)**, **[networking](10_networking/README.md)**, **[libraries](11_libraries/README.md)** | Disks, sound, USB, timer; sockets, SANA-II; DataTypes, locale, scripting |
| **[Driver development](14_driver_development/README.md)** | Exec devices, block devices, PCI, USB, AHI, each with a complete example; SANA-II network drivers are in the networking section |
| **[Toolchain](12_toolchain/README.md)** and **[diagnostics](13_diagnostics/README.md)** | Cross compiler, a system to test on, SDK, C libraries, porting sources, shipping, debugging; crash logs, hangs, known defects |
| **[References](15_references/README.md)** and **[updates](16_updates/README.md)** | Old call to new call, interfaces, versions; what each release changed |

### Quick Start

| You are... | Start here |
|---|---|
| **New to AmigaOS** | [AmigaOS 4 for POSIX programmers](00_overview/os4_for_posix_programmers.md), with the concept map and the first steps in Shell and Workbench → [Machines](00_overview/hardware_platforms.md) → [Exec overview](03_exec/execsg_overview.md) → [Files](05_dos/dos_overview.md) → [Shell](05_dos/shell_and_scripts.md) → [A window with ReAction](08_gui/reaction_basics.md), with the [Glossary](00_overview/glossary.md) at hand; then the path "Writing your first program". Background, when you want it: [History](00_overview/history.md), [Boot overview](02_boot/boot_overview.md) |
| **Coming from AmigaOS 3.x** | [AmigaOS 4 for 3.x programmers](00_overview/os4_for_3x_programmers.md) → [3.x sources under GCC](12_toolchain/porting_3x_sources.md) → [Libraries and interfaces](03_exec/libraries_and_interfaces.md) → [C runtimes](12_toolchain/c_runtimes.md) → [Which call to use](15_references/api_selection.md) |
| **Writing your first program** | [Cross compiling](12_toolchain/cross_compiling.md) → [A system to test on](12_toolchain/test_system.md) → [Libraries and interfaces](03_exec/libraries_and_interfaces.md) → [Memory](03_exec/memory.md) → [Lists and nodes](03_exec/lists_and_nodes.md) → [Tasks](03_exec/tasks_and_scheduling.md) → [Messages and signals](03_exec/messages_and_signals.md) → [Files](05_dos/dos_overview.md) → [A window with ReAction](08_gui/reaction_basics.md) → [Window, menu, ARexx port and catalog in one program](08_gui/reaction_application.md), with [Making a catalog](11_libraries/making_catalogs.md) → [Started from Workbench](08_gui/workbench_startup.md) → [Building projects](12_toolchain/building_projects.md) → [Shipping](12_toolchain/shipping_a_program.md). When the program grows: [a worker process](03_exec/worker_process.md) for work beside the window, [starting other programs](05_dos/starting_programs.md), [sockets in an event loop](10_networking/sockets_in_event_loops.md); what happens between the Shell and `main()`: [Program start](04_executables/program_start.md) |
| **Doing graphics or 3D** | [Graphics stack](06_graphics/graphics_stack.md) → [Bitmaps](06_graphics/bitmaps_and_rastports.md) → [From window to screen](06_graphics/window_to_screen.md) → [3D overview](07_3d/3d_overview.md) → [OpenGL ES 2](07_3d/opengl_es2.md) → [OpenGL ES 2 in practice](07_3d/opengl_es2_in_practice.md) |
| **Writing a game or media player** | the graphics path, then [Full screen and frame loop](06_graphics/fullscreen_and_frame_loop.md) → [Game input](08_gui/game_input.md) → [Sound for games](09_devices/sound_for_games.md), which builds on [AHI](09_devices/ahi_audio.md) → [Timer](09_devices/timer_device.md) → [Tasks](03_exec/tasks_and_scheduling.md) → [SDL, GL4ES and Mesa](07_3d/sdl_gl4es_mesa.md); coming from x86 or ARM: [Porting little-endian code](12_toolchain/porting_little_endian_code.md) |
| **Writing a driver** | [Device model](09_devices/device_model.md) → [Driver models](14_driver_development/driver_models.md) → [PCI drivers](14_driver_development/pci_drivers.md) → [Interrupts](03_exec/interrupts_and_exceptions.md) → [Caches and DMA](17_powerpc/caches_and_dma.md) → [Drivers across machines](14_driver_development/drivers_across_machines.md) → [Reset and reboot](14_driver_development/reset_callbacks.md); then by kind of device: [Exec device skeleton](14_driver_development/exec_device_skeleton.md), [Block device driver](14_driver_development/block_device_driver.md), [SANA-II network drivers](10_networking/sana2_drivers.md) |
| **Building an emulator or bringing up a board** | [What the system expects of the hardware](02_boot/what_the_system_needs.md) → [Boot by machine](02_boot/boot_by_machine.md) → [The loader contract](02_boot/loader_contract.md) → [Kernel cold start](02_boot/kernel_coldstart.md) → [Registers the kernel uses](17_powerpc/kernel_register_use.md) → [Live inspection](13_diagnostics/live_inspection.md) |
| **Looking for a fault** | [Crash logs](13_diagnostics/crash_logs.md) → [Diagnosing hangs](13_diagnostics/diagnosing_hangs.md) → [Known defects](13_diagnostics/known_defects.md) → [Graphics, 3D and sound defects](13_diagnostics/graphics_3d_sound_defects.md) |

---

> **Scope:** AmigaOS 4.0 to 4.1 Final Edition with its updates, on all PowerPC machines. The examples compile against SDK 54.25. One machine is covered from published text only: for the A1222 there was no kernel, no boot card and no emulator, see [the firmware card](02_boot/boot_by_machine.md#amigaone-x5000-and-a1222-the-firmware-card).

## Sources

Statements come from the SDK and its documentation, from processor manuals, from published sources, from disassembled system files, and from experiments. The footnotes of each article name them, and [Sources](15_references/sources.md) describes the main ones. The experiments ran [in emulators](15_references/README.md#the-test-systems), so timings are not those of a real machine.

---

## Documentation Map

How the parts of the system fit together. The numbers are the sections of this base:

```mermaid
flowchart TB
    P["Programs, native<br/>and emulated 68k<br/>(04, 12)"]
    GUI["Intuition, ReAction<br/>(08)"]
    G3["Warp3D, Nova,<br/>OpenGL ES 2<br/>(07)"]
    DOS["dos.library, file systems<br/>(05)"]
    NET["Network stack<br/>(10)"]
    LIB["Other libraries<br/>(11)"]
    G2["graphics.library<br/>(06)"]
    DEV["Devices: disk, sound,<br/>USB, timer<br/>(09)"]
    DRV["Hardware drivers<br/>(14)"]
    EX["Kernel: exec and HAL<br/>(03)"]
    HW["PowerPC and boards<br/>(17, 01)"]
    FW["Firmware, loader<br/>(02)"]
    P --> GUI
    GUI --> G2
    P --> G2 & G3 & LIB & NET & DEV & DOS
    DOS --> DEV
    G2 & G3 & NET & DEV --> DRV
    DRV --> EX
    EX --> HW
    HW -.->|"runs first"| FW
    FW -.->|"loads and starts"| EX
```

Only the main direction of the calls is drawn. Every part also calls exec directly, and drivers access their hardware themselves. Section 16 follows the changes from release to release, 13 is about finding faults, 15 holds the tables to look things up in, and 00 leads over from 3.x.

<!-- kb-index:begin -->

### 00 — [Overview](00_overview/README.md)

| File | Topic |
|---|---|
| [os4_for_posix_programmers.md](00_overview/os4_for_posix_programmers.md) | Entry for a C programmer from Linux or another POSIX system: process, thread, signal, file descriptor, path, shared library, `mmap()`, `fork()`, `select()`, permissions and packages mapped to what AmigaOS 4 has instead, each with the article that explains it; what has no counterpart; volumes and assigns; first steps in Shell and Workbench, return codes; a program that waits, answers Ctrl-C and cleans up |
| [os4_for_3x_programmers.md](00_overview/os4_for_3x_programmers.md) | A porting map from 3.x to 4.x: what breaks, what replaces it, in which order to fix it; which mixtures of 68k and native code are legitimate, what replaces a `SetFunction()` patch, `WaitTOF()` and `Disable()` today, structures with the 68k layout; best practices, comparison with 3.x and Linux |
| [hardware_platforms.md](00_overview/hardware_platforms.md) | All AmigaOS 4 machines from PowerPC cards to X5000 and A1222: CPU, chipset, firmware, dates, first supported release, choosing a machine for tests |
| [history.md](00_overview/history.md) | Origin, releases and rights from the contract of 2001 to Update 3 and the settlement of 2026: dated facts, related systems, what was announced and not released, conflicts between sources, traces in the system |
| [os_versions.md](00_overview/os_versions.md) | Release names, version.library numbers, kernel and SDK versions, what V50 to V54 marks mean, checking a version in code |
| [update2_changes.md](00_overview/update2_changes.md) | Final Edition Update 1 and FE Update 2 compared from the inside: interface slots, stubs that changed, modules by real code size, residents, processes, kernel, and what the update did not repair |
| [glossary.md](00_overview/glossary.md) | Terms and abbreviations in alphabetical order with a link to the explaining article, from the desktop and DOS vocabulary (drawer, icon, tool type, assign, volume, lock, Shell) to kernel and driver terms; words that mean something else on 3.x or Linux |
| [classic_and_native.md](00_overview/classic_and_native.md) | AmigaOS 4 on Classic Amigas and on machines designed for PowerPC, subsystem by subsystem: the same, Classic, native; what a program must ask and never assume |

### 01 — [Hardware](01_hardware/README.md)

| File | Topic |
|---|---|
| [AmigaOne X5000](01_hardware/x5000/README.md) | P5020 or P5040 (e5500 cores, 2.0 or 2.2 GHz); a system-on-chip with nearly all devices inside, PCI Express |
| [AmigaOne X1000](01_hardware/x1000/README.md) | PA6T-1682M (1.8 GHz); a system-on-chip with a PC south bridge behind PCI Express |
| [Sam460ex](01_hardware/sam460ex/README.md) | 460EX (1.0 to 1.15 GHz); a system-on-chip on a small board; also Sam460cr, Sam460LE and AmigaOne 500 |
| [Pegasos II](01_hardware/pegasos2/README.md) | G3 or G4 (600 MHz or 1.0 GHz) with two bridge chips, PCI and an AGP slot |
| [Classic Amigas with a PowerPC card](01_hardware/classic/README.md) | 603e or 604e (150 to 240 MHz) beside a 68k processor, custom chips, Zorro |

#### [AmigaOne X5000](01_hardware/x5000/README.md)

| File | Topic |
|---|---|
| [amigaone_x5000.md](01_hardware/x5000/amigaone_x5000.md) | The machine and its board: key data, the two models, revisions, buses and slots, blocks of the P5020 and what works, devices on the board, clocks, reset and power lines, unused hardware, comparison |
| [address_map.md](01_hardware/x5000/address_map.md) | How to classify a pointer, effective and physical address map at boot and at run time, TLB1 entries, SoC register offsets, registers of the interrupt controller |
| [pcie.md](01_hardware/x5000/pcie.md) | PCI Express of the X5000: two controllers and their slots, three address spaces with the windows, configuration space, what the boot scan finds and assigns, interrupt lines, I/O window, DMA path and PAMU, byte order at each border |
| [sata.md](01_hardware/x5000/sata.md) | The two SATA controllers of the P5020: Freescale interface instead of AHCI, ports and lanes, how a command runs, command slots, registers with bits, finding a drive, optical drives, comparison |
| [xena_and_xorro.md](01_hardware/x5000/xena_and_xorro.md) | Xena, the XMOS microcontroller: chip and threads, mailbox and registers of the board logic (CPLD), both interrupts, loading by JTAG or from flash, contacts of the Xorro slot, serial header, state under AmigaOS, difference from the X1000 |
| [interrupts_and_timers.md](01_hardware/x5000/interrupts_and_timers.md) | The MPIC and its registers, three numbering schemes, interrupt numbers of the X5000, equal priorities, time base, decrementer, watchdog, unused timers |

#### [AmigaOne X1000](01_hardware/x1000/README.md)

| File | Topic |
|---|---|
| [amigaone_x1000.md](01_hardware/x1000/amigaone_x1000.md) | The machine and its board ("Nemo"): key data, PA6T-1682M and SB600 at bus level, slots and which card fits, SATA connectors, address map, Xena and Xorro, interrupt inputs, clocks, comparison with the X5000; from published sources, not checked on hardware |

#### [Sam460ex](01_hardware/sam460ex/README.md)

| File | Topic |
|---|---|
| [sam460ex.md](01_hardware/sam460ex/sam460ex.md) | The machine and its board: key data, block diagrams of the 460EX and its buses (PLB, AHB, OPB, DCR, EBC), SATA or the one-lane PCIe slot, cascade of four interrupt controllers, 36-bit address map, clocks, what works and what is unused under AmigaOS, Sam440ep, Sam460cr/LE and X5000 compared, FAQ |

#### [Pegasos II](01_hardware/pegasos2/README.md)

| File | Topic |
|---|---|
| [pegasos2.md](01_hardware/pegasos2/pegasos2.md) | The machine and its board: processor cards, MV64361 system controller and VT8231 south bridge, two PCI buses with device numbers, the AGP slot wired as 66 MHz PCI, interrupt chain, address map, what works under AmigaOS, comparison with the first Pegasos, AmigaOne XE and X5000, FAQ |

#### [Classic Amigas with a PowerPC Card](01_hardware/classic/README.md)

| File | Topic |
|---|---|
| [classic_powerpc.md](01_hardware/classic/classic_powerpc.md) | The machines and their cards: BlizzardPPC and CyberStormPPC compared, two processors, four kinds of memory, custom chips, bus speeds, PCI bus boards, board registers, address map |

### 02 — [Boot Sequence](02_boot/README.md)

| File | Topic |
|---|---|
| [boot_overview.md](02_boot/boot_overview.md) | The whole boot chain on one page: what the Kickstart is, seven stages and who loads whom, reading the serial log to find the stage that failed, three places for a disk driver, other machines, comparison with AmigaOS 3.x and Linux |
| [boot_by_machine.md](02_boot/boot_by_machine.md) | The five ways AmigaOS 4 reaches its kernel, machine by machine: 68k ROM and BootLoader on Classic, U-Boot with the SLB in boot blocks on AmigaOne and Sam, Open Firmware and amigaboot.of on the Pegasos II, CFE on the X1000, the firmware card of X5000 and A1222; matrix of firmware, loader, settings and early output, what is known of the hand-over to loader and kernel on each machine, kernel differences, the same setting on each machine, where a start stops |
| [firmware_and_amigaboot.md](02_boot/firmware_and_amigaboot.md) | U-Boot and its variables, changing them from U-Boot and from AmigaOS, how amigaboot finds and loads a Kickstart, what both print on the serial port, Kickstart and boot volume as two decisions, layout of the boot card, summary of the contract with the loader, which firmware, amigaboot and loader each release brings |
| [kicklayout_and_loader.md](02_boot/kicklayout_and_loader.md) | Syntax of the kicklayout, adding a second configuration, what the loader does, data files as modules, when to add a module, loader error messages, memory layout, relocation of a crash address, hand-over to the kernel |
| [loader_contract.md](02_boot/loader_contract.md) | Reference for the three hand-overs of the X5000 boot, offset by offset: the block and the `UBootAPI` table between U-Boot and amigaboot, the file list, boot information block and required processor state at the entry of the loader, the registers at `HAL_start`, `HAL_BootArea` and one module table entry; the emulator's direct boot as the smallest working case; what stand-in loaders show for Pegasos II and AmigaOne |
| [kernel_coldstart.md](02_boot/kernel_coldstart.md) | The seven phases from `HAL_start` to multitasking: address map, MMU set-up and access rights, memory systems, ExecBase, StartExec, first tasks; which phase printed a log line, how the kernel identifies the machine; time base and quantum, kernel options, addresses on other machines |
| [resident_modules.md](02_boot/resident_modules.md) | `struct Resident` field by field, the three start passes and the order within them, all 87 residents of a running system with priority, flags, file and role, flags and priority for a new module, other machines and kernels |
| [dos_boot.md](02_boot/dos_boot.md) | How a disk becomes a boot node: diskboot, mounter.library and `AnnounceDevice()`; boot menu, how `strap` chooses the boot volume, start of dos.library, which hook to use, a listing of boot priorities |
| [startup_to_workbench.md](02_boot/startup_to_workbench.md) | From the first Shell to the desktop: every step of the Startup-Sequence, what waits and what runs in parallel, preferences, network, why the WBStartup drawer is not read, where to add a program, finding the step that hangs |
| [classic_start_and_memory.md](02_boot/classic_start_and_memory.md) | How AmigaOS 4 starts on a Classic Amiga and what it does with the memory: hand-over from the 68k, what the kernel finds at its entry, memory classes, Zorro memory as swap, `NORAMPAGER`, which memory option to use |
| [what_the_system_needs.md](02_boot/what_the_system_needs.md) | What must answer for an X5000 to reach the Workbench: where the boot touches hardware first, the hard requirements with the bits that must clear by themselves, what may be missing and what each absence costs (SD card, clock chip, SATA, USB, Ethernet), register-level additions of the kernels 54.30 and 54.57, one table of all differences between the emulated and the real e5500 with links, and what is known for the other boards |

### 03 — [Exec](03_exec/README.md)

| File | Topic |
|---|---|
| [execsg_overview.md](03_exec/execsg_overview.md) | ExecSG at a glance: the services of the kernel and where each is explained, changes from exec 3.x, kernel layers and HAL, why exec calls run in user mode, which memory is protected and which is not, what happens to a crashed task, comparison with Linux, Windows and Mac OS 9 |
| [libraries_and_interfaces.md](03_exec/libraries_and_interfaces.md) | How native calls work: `OpenLibrary()` and `GetInterface()` step by step, opening by hand or with `-lauto`, the global pointers that `proto/` headers expect and which of them the startup code defines, library base, ExtendedLibrary and interface objects, how `GetInterface()` matches names and versions, foreign interfaces for 68k libraries, reference counts, `SetMethod()`, comparison with COM and `.so` files |
| [patching_system_functions.md](03_exec/patching_system_functions.md) | For patch authors: what OS 4 offers in place of a 3.x `SetFunction()` patch, by purpose; `SetMethod()` with prototype, rules for the replacement function, why removal is the hard part, a complete patch that counts calls and removes itself, whether 68k callers pass through an interface patch |
| [lists_and_nodes.md](03_exec/lists_and_nodes.md) | Exec lists for the application programmer: `struct Node` and `struct List` field by field, why the list header is two overlapping nodes, initializing, adding, sorting with `Enqueue()`, walking with `GetHead()` and `GetSucc()`, the loop that removes safely, a complete sorted list, typical errors |
| [memory.md](03_exec/memory.md) | `AllocVecTags()` and the three memory types that exist, what `TypeOfMem()` and `AvailMem()` really report, item and memory pools with relative cost, replacing 3.x flags, DMA buffers |
| [memory_system_internals.md](03_exec/memory_system_internals.md) | What an allocation really does: slot or whole pages and what each costs, VM areas, the 31 slab buckets, resource maps, page descriptors and lists, the buddy backend, why a small aligned block costs a page, what a freed block looks like, the order of events when memory runs out |
| [virtual_memory_pager.md](03_exec/virtual_memory_pager.md) | Below the allocator: VM areas, extended memory objects larger than the address space with rules and defects, paging and locking per machine, page table format, the `mmu` interface, the lock-order deadlock of the page layer |
| [tasks_and_scheduling.md](03_exec/tasks_and_scheduling.md) | Tasks versus processes, when to use a helper, task states, how the next task is chosen by preemption and by `Wait()`, the quantum (50 ms, shorter on the Sam460ex) and who counts it, what a task switch saves and what is known of the saved registers, live priorities, guarded and unguarded stacks, ending a worker task safely, multiple cores |
| [worker_process.md](03_exec/worker_process.md) | The two-task example as a process: a child process that creates its own port, the start handshake that tells the parent its address, jobs and a quit message, the death message of dos.library as the only exit of the parent's loop, shared memory for everything that crosses, complete program |
| [system_processes.md](03_exec/system_processes.md) | Every task and process of a running system: who creates it, priority, stack, which operations stop when it is suspended, the wait masks of the important ones at rest; differences between Update 1 and Update 2 |
| [messages_and_signals.md](03_exec/messages_and_signals.md) | Signals as wake-ups without a count and ports as lists, when to use which, what `Signal()`, `Wait()`, `PutMsg()` and `ReplyMsg()` do inside exec, message ownership, a server task with an orderly end, public ports, antipatterns with corrections, comparison with Linux and Windows |
| [synchronization.md](03_exec/synchronization.md) | Choosing between mutex, `SignalSemaphore`, `Forbid()` and `Disable()`: what each one stops, relative cost, queueing and hand-over, the late wake-up after `MutexRelease()`, lock order, layout of semaphore and request for dump readers, lost signals, writer starvation, comparison with POSIX and Windows |
| [kernel_locks_and_deadlocks.md](03_exec/kernel_locks_and_deadlocks.md) | The locks of the memory system and their order, which exec calls share one semaphore, how to name an unknown semaphore address and for which kernels the offsets hold, the pager deadlock and the alert under a lock step by step, how a hang looks from outside, what a program can do, how the repair works, unproven candidates for further hangs |
| [interrupts_and_exceptions.md](03_exec/interrupts_and_exceptions.md) | The four mechanisms and when to use them, from the interrupt line to a server, interrupt numbers, the simulated vertical blank, soft interrupts, trap handlers per task, task exceptions, what a handler may do, comparison with Linux and Windows |
| [execbase_and_structures.md](03_exec/execbase_and_structures.md) | Offsets and sizes of ExecBase with the identified private fields, the three meanings of address 4, Task, Process, Library, InterfaceData, Resident, ExceptionContext and the small structures, live values, 3.x layout compared, a checking program |

### 04 — [Executables, Linking and 68k Code](04_executables/README.md)

| File | Topic |
|---|---|
| [elf_executables.md](04_executables/elf_executables.md) | ELF files and their sections, what `LoadSeg()` accepts, load-time relocation in seven steps, access rights, the seglist in memory in three layouts, where the stack size comes from (five requests, Workbench, `NewStackRunTags()`), `$STACK:`, HUNK files and scripts, a program that inspects itself |
| [program_start.md](04_executables/program_start.md) | The start of a program from end to end: a Shell command in the Shell's own process, `Run` and `SystemTags()` with a new process, the Workbench start with its message, what a 68k start adds; for each of eight stations the process that runs it, the helpers it needs (`ramlib`, the disk driver task), the lock it takes, and what a start that blocks there looks like; a program that reports how it was started |
| [shared_objects.md](04_executables/shared_objects.md) | Shared objects: when to use them instead of a library, `SObjs:`, search path, eager and lazy binding, `dlopen()` and `DLOpen()`, a plug-in example, missing symbols and objects |
| [ppc_abi.md](04_executables/ppc_abi.md) | PowerPC ABI: registers, stack frame, arguments and results, variable arguments, interface calls, small data, base-relative code, type sizes, structures with a 68k layout and the alignment hazard, predefined macros, comparison with other ABIs |
| [writing_a_library.md](04_executables/writing_a_library.md) | A complete library in one C file: when a library is the right choice, manager and main interface, init tags, building, testing, expunge, design choices, coming from a 3.x library (methods for register functions, data per opener, client headers written by hand, no A4), six typical errors with corrections, troubleshooting |
| [library_68k_jump_table.md](04_executables/library_68k_jump_table.md) | Keeping the 68k jump table of a ported library: the table format of `CLT_Vector68K`, EmuTrap records and stubs in C that read `d0`, `a0` and `a6`, old offsets, `CLT_Legacy` and `CLT_NoLegacyIFace`, the complete `kbdemo.library` with two 68k functions, a test through `EmulateTags()`, devices, FDTrans |
| [petunia_68k.md](04_executables/petunia_68k.md) | 68k emulation: interpreter and Petunia, what to do with an old program, EmuTrap stubs, a native callback that 68k code calls with `jsr`, `EmulateTags()`, `IsNative()` and hooks, how to judge the speed, what cannot work, the Compatibility list, comparison with Rosetta and Mac OS |

### 05 — [DOS](05_dos/README.md)

| File | Topic |
|---|---|
| [dos_overview.md](05_dos/dos_overview.md) | Paths, volumes, assigns and locks, open modes and appending, reading text lines, standard streams; what changed since 3.x: old and new function sets, 64-bit fallbacks, truth values, `IoErr()` and error texts, buffered versus direct I/O with measurements, objects and buffer sizes, safe replacement of a file, versions and their functions |
| [examining_objects.md](05_dos/examining_objects.md) | `ExamineObjectTags()` and the fields of `ExamineData`, directory contexts and what a scan really does, field masks, `ExNext()` against `ExamineDir()`, file dates, hard and soft links, path functions, multi-assigns, the pattern characters and a `MatchFirst()` loop, summing up a directory tree |
| [file_notification.md](05_dos/file_notification.md) | `StartNotify()`: how changes reach a program, which events trigger, signal against message against hook with code for each, watching one file, `NotifyVar()` for `ENV:` variables |
| [processes.md](05_dos/processes.md) | Task, process and shell process, `CreateNewProcTags()` and its defaults, the start function, order of events at process end, death messages against other handshakes, `NP_Child`, a worker pool |
| [starting_programs.md](05_dos/starting_programs.md) | `SystemTags()`: the plain call and its three results, synchronous against background with stream ownership, capturing the output of a command in a file or through `PIPE:`, stopping a command by PID, `ReadArgs()` templates and the type of each result slot, return codes |
| [shell_and_scripts.md](05_dos/shell_and_scripts.md) | A first script, startup files, `*>` and pipes with `IN:`, script arguments, variables, comparisons, return codes of real commands, nested scripts, a tested copy script, new commands since 3.x, comparison with POSIX shells, troubleshooting |
| [dos_internals.md](05_dos/dos_internals.md) | Which function to use on which version, the server processes inside dos.library, the DosList lock and what it stops, half-second change signals, order of process cleanup, why `WaitForChildExit()` can return at once or hang, how `AsyncIO()` works, points where one process blocks the system |
| [handlers_and_filesystems.md](05_dos/handlers_and_filesystems.md) | What a handler is and what a file system is, how DOS finds and starts one, packets versus vector ports with measured cost, the private port of SFS, choosing between them, FileSysBox, orderly shutdown, a complete stream handler |
| [filesystem_catalog.md](05_dos/filesystem_catalog.md) | Which file system for which disk; FFS, SFS, NGFS, FAT, NTFS, CDFS, RAM and stream handlers: versions, DOS types, measured limits for names, comments, file sizes and links |
| [ngfs.md](05_dos/ngfs.md) | NGFileSystem: rules for safe use, when to take it, layout on disk, how a write reaches the disk 1.5 s later, what the journal protects and what not, states after a power cut, `FlushVolume()` without a flush, NGFCheck |

### 06 — [Graphics](06_graphics/README.md)

| File | Topic |
|---|---|
| [graphics_stack.md](06_graphics/graphics_stack.md) | The layers from application call to GPU register, the path of one drawing call step by step, which call to choose, the six libraries in `graphics.library.kmod`, where 3D is attached, start-up order, comparison with Wayland, Windows and macOS |
| [graphics_evolution.md](06_graphics/graphics_evolution.md) | From planar chip RAM over EGS, CyberGraphX and Picasso96 to window surfaces and GPU-only VRAM; what each step changed for programs and drivers, which generation of calls to use |
| [bitmaps_and_rastports.md](06_graphics/bitmaps_and_rastports.md) | What a bitmap and a RastPort are, allocation with a friend, pens against colors, pixel formats byte by byte, what `BMATags_Clear` really does, alpha in fills and text, `BltBitMapTags()` types and return values, clipped off-screen drawing, shapes with a mask or with alpha |
| [displays_and_modes.md](06_graphics/displays_and_modes.md) | Opening a screen in the right mode, the display database and its old PAL aliases, what `BestModeID()` and `OpenScreenTags()` really return, monitor data over DDC, `DEVS:Monitors` tool types |
| [framebuffers_and_vram.md](06_graphics/framebuffers_and_vram.md) | Where a new bitmap goes and which kind to allocate, migration to and from VRAM, locking, apertures, byte order |
| [acceleration.md](06_graphics/acceleration.md) | Which call runs on the 2D engine, the 3D engine or the CPU; what is known and not known for RadeonHD and RadeonRX, how the system chooses, the fast call for each task, when the CPU is better, freeing a bitmap the GPU still reads, DMA and AltiVec |
| [compositing.md](06_graphics/compositing.md) | Window surfaces and the system compositor; what a window costs; `CompositeTags()`: order of operations, operators, alpha rules, scaling to fit a rectangle, drawing into a window through the layer's clip rectangles, operators, alpha rules, return codes, triangles, YUV video frames, the five ways to show video, known defects |
| [graphics_drivers.md](06_graphics/graphics_drivers.md) | Card and chip drivers, which driver a card needs, start-up order, the `BoardInfo` function table, command transport, sharing the GPU with 3D, bus and CPU addresses |
| [radeon_hd_and_rx_drivers.md](06_graphics/radeon_hd_and_rx_drivers.md) | RadeonHD.chip 3.7 and RadeonRX.chip 2.11 for users and programmers: versions, table of cards with driver and 3D support, choice of a card, outputs, interrupts and clocks, differences from ATIRadeon.chip, a program that names the driver, what each driver does when the GPU hangs, reading its serial log |
| [radeon_driver_internals.md](06_graphics/radeon_driver_internals.md) | How the two Radeon drivers work inside: patch module, AtomBIOS, blocks and microcode, ring test, rings, fences and GART, which machines count as coherent, memory manager and copies, what a bitmap lock waits for, the endless loop of RadeonHD and the soft reset of RadeonRX, comparison with Linux amdgpu |
| [window_to_screen.md](06_graphics/window_to_screen.md) | One frame followed from `RectFill()` to the monitor: damage hook, the loop of compose.task and why it shows 30 pictures per second at 60 Hz, half-drawn frames, flicker and how to avoid it, latency, pointer, what freezes the screen, a program that measures the rate |
| [fullscreen_and_frame_loop.md](06_graphics/fullscreen_and_frame_loop.md) | The screen, window and loop of a game or player: window against own screen with and without compositing, one recipe for full screen, copy after the vertical blank against `ChangeScreenBuffer()` and what is known about either on a graphics card, `WaitTOF()` and `WaitBOVP()`, fixed time steps, lost focus, hiding the pointer, a complete skeleton for window and full screen that compiles and was not run |

### 07 — [3D Graphics](07_3d/README.md)

| File | Topic |
|---|---|
| [3d_overview.md](07_3d/3d_overview.md) | Warp3D, MiniGL, Warp3D Nova and OpenGL ES 2: which runs on which card, how to choose, why there are two generations, what each leaves to the program, asking the hardware at run time, bridges such as NovaBridge, GL4ES and Mesa, what belongs to AmigaOS and what to Enhancer Software |
| [warp3d.md](07_3d/warp3d.md) | Warp3D for the older cards: context and state, the hardware lock, a frame step by step, separate and interleaved vertex arrays, textures, multitexturing, API levels V1 to V5, a triangle as complete program, driver bugs to work around |
| [warp3d_nova.md](07_3d/warp3d_nova.md) | Warp3D Nova: finding a GPU, contexts, render state objects, frame buffers, defaults that surprise, submission and waits, the error model, versions and their limits, comparison with OpenGL and Vulkan |
| [nova_shaders_and_resources.md](07_3d/nova_shaders_and_resources.md) | Nova step by step: GLSL to SPIR-V, pipelines, vertex and data buffers, byte order, textures and samplers, rendering into a texture, the complete unit for a textured quad, checklist for a black screen |
| [opengl_es2.md](07_3d/opengl_es2.md) | `ogles2.library`: context creation and its tags, the complete triangle program, porting code that uses `GLES2/gl2.h`, extensions by version, what the wrapper adds to Nova, performance, comparison with EGL and WebGL |
| [opengl_es2_in_practice.md](07_3d/opengl_es2_in_practice.md) | An ogles2 program from the compiler line to a moving picture: where the headers and `libogles2.a` are and which C runtime they fit, how plain `gl` calls resolve, which library version to require, a complete frame loop with resize, close and a texture, byte order of texture data, the limits to ask the driver for, accepted GLSL, full screen, one task for all GL calls |
| [minigl.md](07_3d/minigl.md) | MiniGL and MGLUT: OpenGL 1.x over Warp3D, programs with and without GLUT, missing functions and limits, locking, porting notes, wrong integer colors, versions |
| [sdl_gl4es_mesa.md](07_3d/sdl_gl4es_mesa.md) | SDL 2 and 3, GL4ES and Mesa as the cross-compiler image ships them: versions and files, which system part each SDL subsystem uses, which of MiniGL, ogles2 and Mesa an SDL OpenGL context becomes, build lines that were linked, an SDL 2 program with an OpenGL ES 2 context, a GL4ES program, the calls of a Mesa context, choosing a path for a port |

### 08 — [User Interface](08_gui/README.md)

| File | Topic |
|---|---|
| [intuition_os4.md](08_gui/intuition_os4.md) | Open a window and change it later, what Intuition gained since 3.x: attributes that change at run time, wheel and toolbox messages, shared ports, screen notification, shared pictures; measured defaults and a system-wide crash to avoid |
| [reaction_basics.md](08_gui/reaction_basics.md) | Build a resizable form with window.class and layout.gadget: opening classes, weights, event loop, list handling, changing an open window; complete program that was run, comparison with GadTools, Qt, GTK and CSS |
| [reaction_application.md](08_gui/reaction_application.md) | One program that joins the four parts of a desktop application: ReAction window, menuclass menu, ARexx port and catalog; one `Wait()` on `WINDOW_SigMask`, `AREXX_SigMask` and Ctrl-C, one function per action for gadget, menu item and command, labels from the catalog with built-in defaults, the dispose order; complete program that compiles, test of a translation, pitfalls |
| [reaction_class_catalog.md](08_gui/reaction_class_catalog.md) | Which class for which purpose; all gadget, image and helper classes with purpose, main attributes and installed version; built-in classes, additions since V50, SDK names newer than the system |
| [boopsi_on_ppc.md](08_gui/boopsi_on_ppc.md) | Classes, objects and dispatchers, when to write a class, 68k and native hook entries, a measured table of which gadget methods run in input.device, `GM_EXTENT`, complete custom gadget class, comparison with GObject, Qt and Cocoa |
| [application_library.md](08_gui/application_library.md) | Register a program and when to do so: single instance, standard messages, XML preferences objects, notifications, blanker and game mode, dock icons; measured results and interface version trap |
| [menus_requesters_icons.md](08_gui/menus_requesters_icons.md) | Menu objects with stable IDs, context menus, which requester for which question, requester.class and asl, old menus with `struct NewMenu`, localized labels, icon image formats, scaling, and why PNG icons do not load, which tool edits icons |
| [workbench_startup.md](08_gui/workbench_startup.md) | What `main()` receives after a double click (`argc` 0, the WBStartup message), arguments as lock and name, current directory and `PROGDIR:`, reading tool types with `FindToolType()` and `MatchToolValue()`, stack size from the icon, one program for Shell and Workbench start, making icons: default images, project icons with a default tool, a picture as a true-color icon |
| [game_input.md](08_gui/game_input.md) | Keyboard and mouse for a game: the IDCMP classes and their fields, table of raw key codes and qualifier bits, key state kept by the program, key repeat, text with `MapRawKey()`, mouse buttons and the right-button trap, relative movement, hiding and confining the pointer, what to do when the focus is lost; complete program that compiles |
| [input_path.md](08_gui/input_path.md) | Which way to read keys; a key press from the USB report to the IntuiMessage: keyboard driver, input.device, handler chain with priorities, Intuition's states, queues and limits; what a stall looks like, why Ctrl-Amiga-Amiga can be dead; handler probe that was run |

### 09 — [Devices](09_devices/README.md)

| File | Topic |
|---|---|
| [ahi_audio.md](09_devices/ahi_audio.md) | Sound: playing a buffer and a gapless stream, choice between device and low-level interface, the path from a program through AHI, mixer and driver to the card; who can play at the same time; modes, units and preferences; audio.device as an AHI client; antipatterns, comparison with Paula and ALSA, FAQ |
| [sound_for_games.md](09_devices/sound_for_games.md) | Sound for a game or media player: one path for music and effects, several sounds at once through requests or channels with two programs that compile, one-shot and looped sounds, a stream on a channel, playback position for audio and video sync, where latency comes from, pause and volume, the late buffer, table of sample formats, sound hardware and driver per machine, sound over HDMI, which findings are AHI rules and which belong to one driver |
| [device_model.md](09_devices/device_model.md) | Devices from the caller's side: basic use in seven steps, life of an IORequest, who runs a command, quick I/O, `__device` and `main` interfaces, New Style Device query, buffer rules, error codes, abort and time limits; when to use a device directly, antipatterns, comparison with `io_uring` and overlapped I/O, FAQ |
| [block_storage.md](09_devices/block_storage.md) | Choosing between files, partition and raw disk; one read from `Read()` to the SATA controller and back; diskcache.library and its 64 KiB limit, flushing, disk commands and which driver knows them, USB disks, first block of a partition as an example; inside the SATA driver: port task, DMA descriptors |
| [usb_stack.md](09_devices/usb_stack.md) | The USB stack: terms, modules and tasks, boot drivers and full boot, driver choice, claiming, transfers, host controllers; program that lists the bus; versions and what each one added; which way in for which task, antipatterns, comparison with Linux, FAQ |
| [disks_and_partitions.md](09_devices/disks_and_partitions.md) | What mounter.library does with a disk: choosing a partition table, RDB, MBR, GPT and unpartitioned media, choice of file system, names and boot priority, unplugging, reading an RDB, the 2 TiB limit layer by layer, antipatterns, FAQ |
| [cd_and_optical.md](09_devices/cd_and_optical.md) | Optical drives without cd.device: basic use, discovery, why a disc changes its DOS name, choice between ISO, Rock Ridge, Joliet and HFS, audio tracks as AIFF files, SCSI commands on the wire, booting from a CD, images; reading a table of contents, antipatterns, FAQ |
| [timer_device.md](09_devices/timer_device.md) | Waiting and measuring: basic use, the six units and why `UNIT_VBLANK` equals `UNIT_MICROHZ`, choosing between unit, function and `Delay()`, one decrementer for everything, the E-clock of four machines, measured latency, `ITimer`, periodic work without drift, time limits, antipatterns, comparison with POSIX and Windows, FAQ |
| [amigainput.md](09_devices/amigainput.md) | Joysticks and gamepads: basic use, when to use AmigaInput, the way from a USB gamepad through HID driver and usbhidgate.library, which drivers are loaded, absent devices in the list, polling and events measured with the mouse, testing without a joystick, lowlevel.library, what is missing for a driver author, antipatterns, FAQ |

### 10 — [Networking](10_networking/README.md)

| File | Topic |
|---|---|
| [bsdsocket.md](10_networking/bsdsocket.md) | Sockets on Roadshow: a first client, choosing an interface, one library base per process, errors and Ctrl-C, `WaitSelect()` and socket events measured, handing sockets to another process, newlib sockets, functions without code in 4.307, an echo server, antipatterns, comparison with Linux and Winsock |
| [sockets_in_event_loops.md](10_networking/sockets_in_event_loops.md) | A window plus sockets in one loop: who calls `Wait()` decides between `WaitSelect()` with the window's signal mask and socket events; both with prototypes and code, events report changes and not states; a client that does not block: non-blocking `connect()` finished with `SO_ERROR`, time limit, name lookup in a second process; complete window that listens on a port, pitfalls, comparison with GLib and Winsock |
| [tls_with_amissl.md](10_networking/tls_with_amissl.md) | TLS on top of a connected socket: opening AmiSSL through `amisslmaster.library` with the socket interface and `errno` of the process, a context that verifies the server, `SSL_set_fd()` with an `ISocket` descriptor, release in reverse; complete function, what is not covered, pitfalls |
| [sana2_drivers.md](10_networking/sana2_drivers.md) | SANA-II network drivers: read queues, what Roadshow really sends, states of a unit, the command set with what the specification demands and what Roadshow was seen to send, fields of `S2_DEVICEQUERY`, events and a pulled cable, multicast, copy hooks from 68k tags to `S2_SANA2HOOK`, DMA callbacks and how to read the copy counters, interrupts, interface files, antipatterns, comparison with Linux |
| [sana2_example_driver.md](10_networking/sana2_example_driver.md) | `softpeer.device`: the complete SANA-II part of a driver with a virtual host behind it, the three files and their status, how to build and test it without a card, troubleshooting |
| [sana2_example_frame.md](10_networking/sana2_example_frame.md) | The two other files of `softpeer.device`, compiled and not run: the Exec device frame with exclusive opens, `AbortIO()` and `NSCMD_DEVICEQUERY`, and the virtual host that answers ARP and ping; whether a SANA-II driver needs a 68k jump table |

### 11 — [Libraries](11_libraries/README.md)

| File | Topic |
|---|---|
| [utility_library.md](11_libraries/utility_library.md) | What the library offers and when to prefer it to the C library: tags, hooks from two processors, bounded strings and their two ways to count, UTF-8 functions, skip lists and splay trees measured, dates, random numbers |
| [datatypes.md](11_libraries/datatypes.md) | Loading any picture or sound: files recognized by content, descriptors and classes, where the alpha channel gets lost and how to keep it, `PMODE_V43`, sound attributes that differ between class versions, display in a window, scaling and saving |
| [datatypes_class.md](11_libraries/datatypes_class.md) | Teaching the system a new file format: private or public class, what `OM_NEW` has to do, a tested decoder inside a program, library interface and descriptor for installation, porting a 3.x class |
| [locale_and_charsets.md](11_libraries/locale_and_charsets.md) | Translating a program: opening catalogs, format strings and dates; one 8-bit character set per system, catalogs and their conversion measured, the crash when a catalog is requested in UTF-8, sorting, fonts per character set, converting to and from UTF-8 |
| [making_catalogs.md](11_libraries/making_catalogs.md) | From a list of texts to the catalog file: the `.cd` description and the `.ct` translation of one program, the header and the catalog made with flexcat on a cross-compiler (commands that were run, the template flexcat needs, what it does with UTF-8), the CatComp lines, a makefile rule, where the catalog lies and how to test it, comparison with gettext |
| [scripting_arexx_python.md](11_libraries/scripting_arexx_python.md) | Controlling programs by text commands: when to offer a port, a first script, an ARexx port with arexx.class, the commands and templates a program should offer, the loop next to a window, starting macros, reading replies, the Amiga modules of Python 2.5, Python as an ARexx host, what does not work, comparison with D-Bus, COM and AppleScript |

### 12 — [Toolchain](12_toolchain/README.md)

| File | Topic |
|---|---|
| [sdk_layout.md](12_toolchain/sdk_layout.md) | Where to find what; directories and versions of SDK 54.25, header families and which file wins when two have the same name, link libraries, autodocs and the methods without one, what third-party ports are included; how the SDK changed from 53.24 to 54.25, which old source SDK 53.30 breaks, and what the cross-compiler image adds to the official SDK |
| [cross_compiling.md](12_toolchain/cross_compiling.md) | Cross or native compiler; the Docker compiler image from an empty directory to a program that ran in a guest, with a three-line hello first; Shell, execute bit and return codes by hand; options that work and options that do not, processor options, kinds of libraries, C++ thread model and the newlib version trap |
| [test_system.md](12_toolchain/test_system.md) | A system to run a program on when you own no Amiga: which AmigaOS 4.1 editions are sold as downloads and which QEMU machine each fits (pegasos2, sam460ex, amigaone), firmware files and the BBoot loader, what "a changed start" means in this base, network card and user-mode network, moving a file by HTTP, USB stick with FAT32 or archive with what was tested and what was not, which risks an emulator can and cannot cover, a program that reports what the test system covers |
| [c_runtimes.md](12_toolchain/c_runtimes.md) | newlib, clib2 and clib4, which one to choose, compared by test: where the code lives, start-up, the newlib version that each function demands, Unix file names, shared `errno`, threads, what is freed at the end, what is behind `malloc()` and who may free a block, POSIX threads per runtime |
| [building_projects.md](12_toolchain/building_projects.md) | A makefile with version string, stripped and debug files, a check of the required newlib version; how much stack a program gets and how to measure what it uses; icon and drawer icon made by program; the archive target; one file with AltiVec and what each compiler option does; a build for gprof; CMake toolchain file, BumpRev, `configure` |
| [shipping_a_program.md](12_toolchain/shipping_a_program.md) | The LhA archive with one drawer and its icon, which release to promise with the library versions each release implies, a pre-release checklist, what is known about OS4Depot and the two installers |
| [porting_3x_sources.md](12_toolchain/porting_3x_sources.md) | 3.x sources under GCC: what the compiler does with `__saveds`, `__asm`, `__chip`, `geta4()`, `__interrupt` and pragma files, and the form that builds on both systems; the macros of `amiga_compiler.h`; structures with the 68k layout by `#pragma pack(2)`; a program without C startup code; one source for both systems; what a porter needs to know about MUI |
| [porting_little_endian_code.md](12_toolchain/porting_little_endian_code.md) | Porting x86 and ARM sources and their data to big-endian PowerPC: where to look, reading little-endian files with shifts or `__builtin_bswap` (one `lwbrx`), which endian headers each C library has, structures, packing and bit-fields, the `scalar_storage_order` attribute, which byte order AHI, graphics.library, Nova and sockets expect, unsigned `char`, 32-bit `long`, misaligned `float`, a WAV loader for both byte orders |
| [debugging_programs.md](12_toolchain/debugging_programs.md) | Making errors stop where they happen: guard pages through the `mmu` interface, the kernel option `munge` measured, GCC undefined-behavior traps with a handler, stack protector; which tool fits which problem, which `DebugPrintF()` formats fail, and what gdb 6.3 can and cannot do |

### 13 — [Diagnostics and Reverse Engineering](13_diagnostics/README.md)

| File | Topic |
|---|---|
| [crash_logs.md](13_diagnostics/crash_logs.md) | Reading a crash log line by line: exception type, registers, stack trace; from section and offset to the source line, statements of the report that are wrong, a short way for your own programs, bare kernel addresses, what a fault in a driver task or in interrupt code looks like, and a stack trace program; a program that classifies addresses |
| [diagnosing_hangs.md](13_diagnostics/diagnosing_hangs.md) | Which part of a hung system still runs: recording the debug output, a heartbeat program for scheduler, input and memory lock, seven classes of hangs with the last lines of the log, among them "the system runs but no new program starts" with a second indicator program, finding a stuck interrupt server, what a real board allows, where to look next, what the updates changed |
| [kernel_debug_output.md](13_diagnostics/kernel_debug_output.md) | The debug buffer and the serial port, `DumpDebugBuffer`, `KDebug`, stock and debug kernel compared, anatomy of the log, `DebugPrintF()` and its format errors, which kernel and level to use when |
| [known_defects.md](13_diagnostics/known_defects.md) | 39 defects of kernel, loader, DOS, file system, network, USB and graphics modules with version, evidence, relevance for real hardware, state and workaround; an index by symptom, and the entries that concern driver code |
| [graphics_3d_sound_defects.md](13_diagnostics/graphics_3d_sound_defects.md) | Index of the defects of RadeonHD.chip, RadeonRX.chip, the compositor, Warp3D, Warp3D Nova, ogles2, MiniGL and sound that other articles describe: by symptom (frozen picture, black 3D window, wrong colors, no sound), by module and version, with the basis of each entry |
| [live_inspection.md](13_diagnostics/live_inspection.md) | A guest seen from the host: outside or inside, QEMU monitor commands and their TLB limit, translating an address by hand, `os4probe.py`, a script for the stack of a sleeping task, from a task that waits for a semaphore to the owner of the lock with a script that prints the circles, crashed and suspended tasks, what is possible on other machines than the X5000, source-level debugging with the host gdb, procedure for a hung system |
| [reverse_engineering_elf.md](13_diagnostics/reverse_engineering_elf.md) | Reading stripped programs and libraries: when it is worth it, the interface call pattern, a script that names calls from the SDK headers, from the `Resident` structure to every method, names for addresses of a running system, a worked example on dos.library, Intuition and the kernel file: symbols that are still there, the vector table of `IExec`, internal functions by the strings of the debug kernel, function boundaries |

### 14 — [Driver Development](14_driver_development/README.md)

| File | Topic |
|---|---|
| [driver_models.md](14_driver_development/driver_models.md) | Start here: which contract each device class uses, choosing the contract with a link to each guide, module kind and processor mode, loader and time of loading, hardware discovery, interrupts, DMA; program that lists the drivers in memory; comparison with 3.x, Linux and Windows including locking, antipatterns, FAQ |
| [pci_drivers.md](14_driver_development/pci_drivers.md) | Read a register in ten lines; program or module; find, lock and map a PCI card, where a module takes the lock, share its interrupt, move data by DMA, the recipe for a descriptor ring, the orderly end; complete program, run on the emulated X5000 before its last change; what differs on other machines, troubleshooting, antipatterns, comparison with Zorro and Linux, FAQ |
| [reset_callbacks.md](14_driver_development/reset_callbacks.md) | Stopping a card before a restart: `AddResetCallback()` and `RemResetCallback()` with prototype and context (user mode, under `Forbid()`), which kinds of restart reach the callback and which do not, why a driver must also reset its card at start; complete program for a network chip (compiles, not run), pitfalls, comparison with the 3.x keyboard reset handler and Linux, what is not known |
| [drivers_across_machines.md](14_driver_development/drivers_across_machines.md) | What a PCI driver must not assume, machine by machine: register pointer against address register, I/O ports, configuration space, DMA addresses, cache coherency and line size, interrupt controllers and shared lines on the X5000, X1000, Sam460ex, Pegasos II and Classic bus boards; what an emulator cannot show; program that prints the facts of the machine it runs on; what is not known |
| [exec_device_skeleton.md](14_driver_development/exec_device_skeleton.md) | When to write a device; a complete native one step by step: `__device` interface, unit task, open flags, quick I/O, abort, safe unload; its test program, from the skeleton to hardware, 68k callers, porting a 3.x device, the device as a Kickstart module (resident flags; not built), troubleshooting, antipatterns, FAQ |
| [block_device_driver.md](14_driver_development/block_device_driver.md) | A disk driver on top of the device skeleton: who sends what (mounter, cache library, CDFileSystem), the command set with what is required and why, 64-bit offsets, `DriveGeometry` and `DriveGeometry64`, change interrupts, `HD_SCSICMD` and the three commands a disk imitates, error codes, a unit number per medium and `NSCMD_TD_CHANGEUNIT`, announcing to mounter.library with hook and time limit; example of a RAM-backed unit (compiles, not run), stated gaps, pitfalls, comparison with 3.x and Linux, FAQ |
| [audio_drivers.md](14_driver_development/audio_drivers.md) | An AHI sub-driver: contract, capability flags, playback loop, mode file; a complete driver without hardware, and what a real card adds; troubleshooting, antipatterns, comparison with ALSA, FAQ |
| [usb_function_driver.md](14_driver_development/usb_function_driver.md) | A native USB function driver: program or driver, interface or function, descriptor file, claiming, bulk transfers, a control request, the read loop of an interrupt endpoint, detach, boot drivers, offering an Exec device (design, not built); complete tested driver, troubleshooting, antipatterns, comparison with Linux and `libusb`, FAQ |
| [machine_x5000.md](14_driver_development/machine_x5000.md) | AmigaOne X5000: the driver of each block with interrupt numbers, register model of each block, finding a device, a program that lists the drivers present, what the firmware leaves behind, GPIO writes, pitfalls |
| [x5000_pci_access.md](14_driver_development/x5000_pci_access.md) | PCI cards of the X5000 from a program: which address for which purpose, `BaseAddress` against `Physical`, I/O ports, `MapInterrupt()`, no MSI, DMA addresses, who swaps bytes, rules for fixed addresses, a program that lists the bus, pitfalls, comparison with Zorro and Linux, FAQ |
| [x5000_interrupts_and_timing.md](14_driver_development/x5000_interrupts_and_timing.md) | Interrupts and time on the X5000: from the line to the server step by step, which number `AddIntServer()` takes, servers of a running system, rules, how timer.device and the scheduler share the decrementer, a program that measures waits, choosing a time source, pitfalls, comparison with 3.x and Linux |
| [machine_x1000.md](14_driver_development/machine_x1000.md) | AmigaOne X1000: the driver of each part, the Ethernet port without a driver, Xena units, finding a device, a program that sorts the PCI devices (compiles, not run), pitfalls, what is not documented |
| [machine_sam460ex.md](14_driver_development/machine_sam460ex.md) | Sam460ex: telling the models apart with a program (compiles, not run), finding a device, the driver of each block, kernel mappings, interrupt numbers, time base, pitfalls (J16, 36-bit addresses, EHCI against OHCI, emulator against board), what is not known |
| [machine_pegasos2.md](14_driver_development/machine_pegasos2.md) | Pegasos II: finding a device, a program that names the on-board PCI devices (compiles, not run), the driver of each block, interrupts, what the kernel needs from the device tree, what the emulator showed, pitfalls, what is not known |
| [machine_classic.md](14_driver_development/machine_classic.md) | Classic Amigas: when special code is needed, testing for custom chips, chip memory, interrupts, chip registers from native code, 68k drivers, PCI bus boards, drivers on the disc, pitfalls |

### 15 — [References](15_references/README.md)

| File | Topic |
|---|---|
| [interface_catalog.md](15_references/interface_catalog.md) | Every library of a running system with its interfaces and slot counts; methods the SDK declares that a 53.x system lacks or fills with a stub, for FE Updates 1 to 3; checking for a method at run time |
| [module_versions.md](15_references/module_versions.md) | Versions, dates and sizes of the Kickstart modules, libraries, devices and handlers of the first live system (X5000, FE Update 1), with its third-party files listed |
| [os3_api_coverage.md](15_references/os3_api_coverage.md) | How complete OS 4 is against 3.1 and 3.2: counts per library, missing and renamed functions, same name with other behavior |
| [api_selection.md](15_references/api_selection.md) | Old call to new call for exec, dos, graphics, Picasso96, Intuition, layers, icon, utility and devices, with the version each new call needs and the SDK calls that do not work on 53.x |
| [sources.md](15_references/sources.md) | SDK, autodocs, live tests, hardware manuals, publisher and community sites: which source answers which question, known errors, and what to do when they disagree |

### 16 — [Updates and Releases](16_updates/README.md)

| File | Topic |
|---|---|
| [release_matrix.md](16_updates/release_matrix.md) | All releases from 4.0 Classic to Final Edition Update 3: date, package, kernel, prerequisite, machines; version of 50 main modules in each; builds that share a version number; files that a later release downgraded |
| [graphics_gui_history.md](16_updates/graphics_gui_history.md) | graphics.library, chip drivers, Intuition, console, ReAction, Workbench across all releases: improvements, fixes, what stayed broken; how the DMA copies of graphics.library 54.256 work and when the CPU takes over |
| [os40_to_update6.md](16_updates/os40_to_update6.md) | 4.0 Classic, 4.1 Update 2 and Updates 3 to 6, all packages at a glance, then library by library: stated changes against changes in the code; memory unlock error in three kernels, new result of `Obtain()`, vector ports in DOS, DMA copy |
| [final_edition_and_update1.md](16_updates/final_edition_and_update1.md) | Final Edition 2014 against Update 6, FE Update 1 against its change log, unstated API and version slips; how the discs for Pegasos II, Sam460ex and Classic differ; the X5000 disc of 2016 against the archive: which modules other machines never got |
| [kernel_dos_history.md](16_updates/kernel_dos_history.md) | exec, loader, dos, elf, newlib, Shell commands, `RAM:` and `ENV:` across all releases: what improved, what was fixed, what stayed broken in 54.57; interface tables slot by slot with the version from which a method works; the hotfix checked in the code; DMA in `CopyMem()` and its switch |
| [drivers_network_history.md](16_updates/drivers_network_history.md) | USB, storage, file systems, network, audio, input across all releases: isochronous USB, the crash of the USB stack on icons in FE Update 3, `getaddrinfo()` that works at last, what was announced and not shipped |
| [update3.md](16_updates/update3.md) | FE Update 3 at a glance and module by module: version before and after, stated against found in the code and in a running system; what the installer does, other machines, what is not in the change log, traps after the update |
| [enhancer_software.md](16_updates/enhancer_software.md) | The third-party package of A-EON Technology, releases 1.3 to 2.2 with the betas of 2.0: what it contains, how to tell its files from those of AmigaOS, recommended versions, where RadeonHD 2.22 and 3.7, RadeonRX, Nova and ogles2 come from, module versions, stated changes against the code, which files collide with FE Updates 1 to 3 and what each order of installation does |
| [regressions.md](16_updates/regressions.md) | Whether to update; every known defect followed through FE Updates 1 to 3; proven regressions such as the USB stack crash of FE Update 3; errors that change logs admit; behavior changes that break old programs; suspicions |
| [firmware_and_hardware_by_release.md](16_updates/firmware_and_hardware_by_release.md) | What stands before the kernel in each release: U-Boot, amigaboot, loader and kernel of the X5000 from the 2016 disc to FE Update 3, boot files of Pegasos II, X1000, Sam and Classic, what the change logs say about firmware; hardware and firmware values that kernels 54.30 and 54.57 use for the first time; what is not known |

### 17 — [PowerPC](17_powerpc/README.md)

| File | Topic |
|---|---|
| [powerpc_for_os4.md](17_powerpc/powerpc_for_os4.md) | What a C program sees of the processor: safe compiler options, CPU families, `GetCPUInfo()`, FPU and SPE, AltiVec, why 64-bit registers are not safe, cache lines, alignment |
| [exceptions_and_privilege.md](17_powerpc/exceptions_and_privilege.md) | What an exception is, reading a privileged register, trap types in a crash report, user and supervisor mode, the MSR, vectors and IVORs of the seven kernels, the path of an exception through the HAL, critical, debug and machine check levels, instructions that the kernel emulates, every case that ends without a report, the address space at each step of a stub, how `SuperState()` works |
| [memory_model_and_atomics.md](17_powerpc/memory_model_and_atomics.md) | Which tool when: atomic operation, lock or barrier; lost updates, weak ordering, `sync`, `lwsync`, `eieio` and `isync`, reservations with `lwarx`/`stwcx.`, which barriers the kernels use in locks and device access, byte order, an atomic counter that was run, comparison with Linux and C11 |
| [caches_and_dma.md](17_powerpc/caches_and_dma.md) | Which call for generated code and which for DMA, line sizes, cache instructions, `CacheClearE()` flag by flag on seven kernels and a defect in three of them, coherency of DMA per machine, `StartDMA()` and `EndDMA()` from inside |
| [cores_compared.md](17_powerpc/cores_compared.md) | Look-up tables for 603e, 604e, 750, 74xx, 440EP, 460EX, PA6T, e500v2 and e5500 with sources: properties a program must ask for, which kernel file serves which core and machine, pipelines, branch prediction, latencies in cycles and nanoseconds, caches, address translation |
| [kernel_register_use.md](17_powerpc/kernel_register_use.md) | Every special register and privileged instruction in the X5000 kernels 53.89 and 54.30 by a scan of the files: written once at start, used on every exception, in the TLB miss handlers, for timers and caches; the decoded timer control values, the cache routines that wait for a bit to clear, what the kernel expects the firmware to have left, what is in neither kernel, and what was not examined |
| [mmu.md](17_powerpc/mmu.md) | What an MMU does and which exec function answers which question; hash table, BAT and software-TLB machines compared, the segment rule for executable memory, TLB0 and TLB1 of the X5000, its miss handler, the way from a TLB miss to the pager, TLB1 as a crash report prints it, what the hardware and the handler each write into the MAS registers, memory attributes of a program |
| [instruction_set.md](17_powerpc/instruction_set.md) | A first listing explained, instruction formats, registers and condition fields, the mnemonics that OS 4 modules consist of (counted), `Enqueue()` of exec read line by line, inline assembly with correct constraints and what each mistake costs |
| [floating_point_and_vectors.md](17_powerpc/floating_point_and_vectors.md) | Which unit for which data, which machine has FPU, AltiVec or SPE; rounding, NaN, fused operations as measured; lazy FPU in the kernel and its undefined start state; `VRSAVE`; which compiler options give AltiVec code; the FPU emulation bridge of the A1222 and what is known about building SPE code; run-time choice |
| [performance.md](17_powerpc/performance.md) | Where to start and when not to optimize; measuring with the time base and `performancemonitor.resource` (which kernels have it, what it really counts), GCC options checked by their output, dependency chains, branches, TLB, prefetch, store-load collisions, typical antipatterns, what emulation cannot show |

<!-- kb-index:end -->

## Contributing

[AGENTS.md](AGENTS.md) has the rules for articles, [PLAN.md](PLAN.md) the coverage.

## License

[Creative Commons Attribution-ShareAlike 4.0](LICENSE). AmigaOS, its SDK and its documentation belong to their owners; this repository contains none of their binaries.
