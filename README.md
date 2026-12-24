# AmigaOS 4 Bootcamp — Developer's Guide and Reference

**From power-on to shaders and drivers, on PowerPC**

> A technical reference and course for AmigaOS 4: how the system is built, how to program it, and how to look inside it. For newcomers who can read C, and for experienced Amiga developers.

---

## What Is AmigaOS 4?

AmigaOS 4 is the version of AmigaOS for PowerPC processors. Hyperion Entertainment developed it from the sources of AmigaOS 3.1. Version 4.0 was released in 2006, version 4.1 in 2008, and the current 4.1 Final Edition received its latest update in October 2025. It runs on Classic Amigas with a PowerPC accelerator card and on machines built for it, from the AmigaOne of the early 2000s to the AmigaOne X5000 and A1222.

For a user it is still an Amiga: Workbench, screens, the Shell, ARexx. For a programmer the familiar libraries, devices and message ports are there as well, but the technology behind them is new:

| | AmigaOS 3.x | AmigaOS 4 | Read more |
|---|---|---|---|
| Processor | Motorola 68k | PowerPC | [PowerPC for AmigaOS 4](01_hardware/powerpc_for_os4.md) |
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
| **[Overview](00_overview/README.md)** | History, machines, versions, porting from 3.x, glossary |
| **[Hardware](01_hardware/README.md)** and **[PowerPC](17_powerpc/README.md)** | X5000 and Classic boards, address maps, PCI Express, interrupts; instruction set, caches, MMU, exceptions, performance |
| **[Boot](02_boot/README.md)** | Firmware, amigaboot, Kicklayout, kernel start, DOS boot, Workbench |
| **[Exec kernel](03_exec/README.md)** | Interfaces, memory, tasks, messages, locks, interrupts, virtual memory |
| **[Executables](04_executables/README.md)** | ELF, shared objects, PowerPC ABI, writing a library, 68k emulation |
| **[DOS](05_dos/README.md)** | Files, processes, Shell, handlers, file systems |
| **[Graphics](06_graphics/README.md)** and **[3D](07_3d/README.md)** | Bitmaps, screen modes, video memory, compositing, drivers; Warp3D, MiniGL, Warp3D Nova, OpenGL ES 2 |
| **[User interface](08_gui/README.md)** | Intuition, ReAction, BOOPSI, input |
| **[Devices](09_devices/README.md)**, **[networking](10_networking/README.md)**, **[libraries](11_libraries/README.md)** | Disks, sound, USB, timer; sockets, SANA-II; DataTypes, locale, scripting |
| **[Driver development](14_driver_development/README.md)** | Exec devices, PCI, USB, AHI, each with a complete example |
| **[Toolchain](12_toolchain/README.md)** and **[diagnostics](13_diagnostics/README.md)** | Cross compiler, SDK, C libraries, debugging; crash logs, hangs, known defects |
| **[References](15_references/README.md)** and **[updates](16_updates/README.md)** | Old call to new call, interfaces, versions; what each release changed |

### Quick Start

| You are... | Start here |
|---|---|
| **New to AmigaOS** | [Machines](00_overview/hardware_platforms.md) → [History](00_overview/history.md) → [Boot overview](02_boot/boot_overview.md) → [Exec overview](03_exec/execsg_overview.md), with the [Glossary](00_overview/glossary.md) at hand |
| **Coming from AmigaOS 3.x** | [AmigaOS 4 for 3.x programmers](00_overview/os4_for_3x_programmers.md) → [Libraries and interfaces](03_exec/libraries_and_interfaces.md) → [Which call to use](15_references/api_selection.md) |
| **Writing your first program** | [Cross compiling](12_toolchain/cross_compiling.md) → [Libraries and interfaces](03_exec/libraries_and_interfaces.md) → [Memory](03_exec/memory.md) → [Files](05_dos/dos_overview.md) → [A window with ReAction](08_gui/reaction_basics.md) |
| **Doing graphics or 3D** | [Graphics stack](06_graphics/graphics_stack.md) → [Bitmaps](06_graphics/bitmaps_and_rastports.md) → [3D overview](07_3d/3d_overview.md) |
| **Writing a driver** | [Device model](09_devices/device_model.md) → [Driver models](14_driver_development/driver_models.md) → [Caches and DMA](17_powerpc/caches_and_dma.md) |
| **Looking for a fault** | [Crash logs](13_diagnostics/crash_logs.md) → [Diagnosing hangs](13_diagnostics/diagnosing_hangs.md) → [Known defects](13_diagnostics/known_defects.md) |

---

> **Scope:** AmigaOS 4.0 to 4.1 Final Edition with its updates, on all PowerPC machines. The examples compile against SDK 54.25.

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
| [os4_for_3x_programmers.md](00_overview/os4_for_3x_programmers.md) | A porting map from 3.x to 4.x: what breaks, what replaces it, in which order to fix it, best practices, comparison with 3.x and Linux |
| [hardware_platforms.md](00_overview/hardware_platforms.md) | All AmigaOS 4 machines from PowerPC cards to X5000 and A1222: CPU, chipset, firmware, dates, first supported release, choosing a machine for tests |
| [history.md](00_overview/history.md) | Origin, releases and rights from the contract of 2001 to Update 3 and the settlement of 2026: dated facts, related systems, what was announced and not released, conflicts between sources, traces in the system |
| [os_versions.md](00_overview/os_versions.md) | Release names, version.library numbers, kernel and SDK versions, what V50 to V54 marks mean, checking a version in code |
| [update2_changes.md](00_overview/update2_changes.md) | Final Edition Update 1 and Update 2 compared from the inside: interface slots, stubs that changed, modules by real code size, residents, processes, kernel, and what the update did not repair |
| [glossary.md](00_overview/glossary.md) | Terms and abbreviations in alphabetical order with a link to the explaining article; words that mean something else on 3.x or Linux |
| [classic_and_native.md](00_overview/classic_and_native.md) | AmigaOS 4 on Classic Amigas and on machines designed for PowerPC, subsystem by subsystem: the same, Classic, native; what a program must ask and never assume |

### 01 — [Hardware](01_hardware/README.md)

| File | Topic |
|---|---|
| [pcie.md](01_hardware/pcie.md) | PCI Express on the X5000: reaching a card, three address spaces, configuration space, boot scan, interrupts, DMA, byte order, a program that lists the bus, comparison with Zorro and Linux |
| [powerpc_for_os4.md](01_hardware/powerpc_for_os4.md) | What a C program sees of the processor: safe compiler options, CPU families, `GetCPUInfo()`, FPU and SPE, AltiVec, why 64-bit registers are not safe, cache lines, alignment |
| [amigaone_x5000.md](01_hardware/amigaone_x5000.md) | The board of the X5000 block by block: SoC devices, buses and slots, the driver of each device, clocks, how to find a device, unused hardware, what the firmware leaves behind |
| [amigaone_x1000.md](01_hardware/amigaone_x1000.md) | The board of the X1000 ("Nemo") at bus level: PA6T-1682M with its blocks as PCI devices on bus 0, SB600 south bridge behind one root port, slots, physical address map, interrupt inputs, the AmigaOS driver of each device and what has none (on-board Ethernet, second core), Xena and Xorro wiring, comparison with the X5000; from published sources, not checked on hardware |
| [sam460ex.md](01_hardware/sam460ex.md) | The Sam460ex at bus level: at a glance, the buses of the 460EX (PLB, AHB, OPB, DCR, EBC) and what hangs on each, SATA or the one-lane PCIe slot, the cascade of four interrupt controllers, 36-bit address map with the firmware's 32-bit windows, the AmigaOS driver of each block, unused hardware, Sam440ep, Sam460cr/LE and X5000 compared, what the emulated board lacks |
| [pegasos2.md](01_hardware/pegasos2.md) | The Pegasos II block by block: MV64361 system controller and VT8231 south bridge, the two PCI buses with device numbers and the AGP slot wired as 66 MHz PCI, the interrupt chain from the 8259 pair into the Marvell chip, address map, the AmigaOS driver of each device, what has no driver (gigabit port, FireWire), comparison with the first Pegasos, AmigaOne XE and X5000 |
| [address_map.md](01_hardware/address_map.md) | How to classify a pointer, effective and physical address map at boot and at run time, TLB1 entries, SoC register offsets, registers of the interrupt controller |
| [interrupts_and_timers.md](01_hardware/interrupts_and_timers.md) | From device to interrupt server: MPIC, three numbering schemes, interrupt numbers of the X5000, decrementer shared by scheduler and timer.device, time base, watchdog, choosing a time source |
| [classic_powerpc.md](01_hardware/classic_powerpc.md) | OS 4 on BlizzardPPC and CyberStormPPC: hand-over from the 68k, memory classes, Zorro memory as swap, which memory option to use, comparison with PowerUP and WarpOS, board registers, address map |
| [classic_hardware_access.md](01_hardware/classic_hardware_access.md) | How programs and drivers reach the hardware of a Classic Amiga under OS 4: when special code is needed, testing for custom chips, chip memory, interrupts, 68k drivers, bus speeds, PCI bus boards, list of drivers |

### 02 — [Boot Sequence](02_boot/README.md)

| File | Topic |
|---|---|
| [boot_overview.md](02_boot/boot_overview.md) | The whole boot chain on one page: what the Kickstart is, seven stages and who loads whom, reading the serial log to find the stage that failed, three places for a disk driver, other machines, comparison with AmigaOS 3.x and Linux |
| [boot_by_machine.md](02_boot/boot_by_machine.md) | The five ways AmigaOS 4 reaches its kernel, machine by machine: 68k ROM and BootLoader on Classic, U-Boot with the SLB in boot blocks on AmigaOne and Sam, Open Firmware and amigaboot.of on the Pegasos II, CFE on the X1000, the firmware card of X5000 and A1222; matrix of firmware, loader, settings and early output, kernel differences, the same setting on each machine, where a start stops |
| [firmware_and_amigaboot.md](02_boot/firmware_and_amigaboot.md) | U-Boot and its variables, changing them from U-Boot and from AmigaOS, how amigaboot finds and loads a Kickstart, Kickstart and boot volume as two decisions, layout of the boot card, contract with the loader |
| [kicklayout_and_loader.md](02_boot/kicklayout_and_loader.md) | Syntax of the kicklayout, adding a second configuration, what the loader does, data files as modules, when to add a module, loader error messages, memory layout, relocation of a crash address, hand-over to the kernel |
| [kernel_coldstart.md](02_boot/kernel_coldstart.md) | The seven phases from `HAL_start` to multitasking: address map, MMU set-up and access rights, memory systems, ExecBase, StartExec, first tasks; time base and quantum, kernel options, addresses on other machines |
| [resident_modules.md](02_boot/resident_modules.md) | `struct Resident` field by field, the three start passes and the order within them, all 87 residents of a running system with priority, flags, file and role, flags and priority for a new module, other machines and kernels |
| [dos_boot.md](02_boot/dos_boot.md) | How a disk becomes a boot node: diskboot, mounter.library and `AnnounceDevice()`; boot menu, how `strap` chooses the boot volume, start of dos.library, which hook to use, a listing of boot priorities |
| [startup_to_workbench.md](02_boot/startup_to_workbench.md) | From the first Shell to the desktop: every step of the Startup-Sequence, what waits and what runs in parallel, preferences, network, why the WBStartup drawer is not read, where to add a program, finding the step that hangs |

### 03 — [Exec](03_exec/README.md)

| File | Topic |
|---|---|
| [execsg_overview.md](03_exec/execsg_overview.md) | ExecSG at a glance: the services of the kernel and where each is explained, changes from exec 3.x, kernel layers and HAL, why exec calls run in user mode, which memory is protected and which is not, what happens to a crashed task, comparison with Linux, Windows and Mac OS 9 |
| [libraries_and_interfaces.md](03_exec/libraries_and_interfaces.md) | How native calls work: `OpenLibrary()` and `GetInterface()` step by step, opening by hand or with `-lauto`, library base, ExtendedLibrary and interface objects, how `GetInterface()` matches names and versions, foreign interfaces for 68k libraries, reference counts, `SetMethod()`, comparison with COM and `.so` files |
| [memory.md](03_exec/memory.md) | `AllocVecTags()` and the three memory types that exist, what `TypeOfMem()` and `AvailMem()` really report, item and memory pools with relative cost, replacing 3.x flags, DMA buffers |
| [memory_system_internals.md](03_exec/memory_system_internals.md) | What an allocation really does: slot or whole pages and what each costs, VM areas, the 31 slab buckets, resource maps, page descriptors and lists, the buddy backend, why a small aligned block costs a page, what a freed block looks like, the order of events when memory runs out |
| [virtual_memory_pager.md](03_exec/virtual_memory_pager.md) | Below the allocator: VM areas, extended memory objects larger than the address space with rules and defects, paging and locking per machine, page table format, the `mmu` interface, the lock-order deadlock of the page layer |
| [tasks_and_scheduling.md](03_exec/tasks_and_scheduling.md) | Tasks versus processes, when to use a helper, task states, how the next task is chosen, the quantum (50 ms, shorter on the Sam460ex), live priorities, guarded and unguarded stacks, ending a worker task safely, multiple cores |
| [system_processes.md](03_exec/system_processes.md) | Every task and process of a running system: who creates it, priority, stack, what it waits for, and which operations stop when it is suspended; differences between Update 1 and Update 2 |
| [messages_and_signals.md](03_exec/messages_and_signals.md) | Signals as wake-ups without a count and ports as lists, when to use which, what `Signal()`, `Wait()`, `PutMsg()` and `ReplyMsg()` do inside exec, message ownership, a server task with an orderly end, public ports, antipatterns with corrections, comparison with Linux and Windows |
| [synchronization.md](03_exec/synchronization.md) | Choosing between mutex, `SignalSemaphore`, `Forbid()` and `Disable()`: what each one stops, relative cost, queueing and hand-over, the late wake-up after `MutexRelease()`, lock order, lost signals, writer starvation, comparison with POSIX and Windows |
| [kernel_locks_and_deadlocks.md](03_exec/kernel_locks_and_deadlocks.md) | The locks of the memory system and their order, which exec calls share one semaphore, the pager deadlock and the alert under a lock step by step, how a hang looks from outside, what a program can do, how the repair works, unproven candidates for further hangs |
| [interrupts_and_exceptions.md](03_exec/interrupts_and_exceptions.md) | The four mechanisms and when to use them, from the interrupt line to a server, interrupt numbers, the simulated vertical blank, soft interrupts, trap handlers per task, task exceptions, what a handler may do, comparison with Linux and Windows |
| [execbase_and_structures.md](03_exec/execbase_and_structures.md) | Offsets and sizes of ExecBase, Task, Process, Library, InterfaceData, Resident, ExceptionContext and the small structures, live values, 3.x layout compared, a checking program |

### 04 — [Executables, Linking and 68k Code](04_executables/README.md)

| File | Topic |
|---|---|
| [elf_executables.md](04_executables/elf_executables.md) | ELF files and their sections, what `LoadSeg()` accepts, load-time relocation in seven steps, access rights, the seglist in memory in three layouts, `$STACK:`, HUNK files and scripts, a program that inspects itself |
| [shared_objects.md](04_executables/shared_objects.md) | Shared objects: when to use them instead of a library, `SObjs:`, search path, eager and lazy binding, `dlopen()` and `DLOpen()`, a plug-in example, missing symbols and objects |
| [ppc_abi.md](04_executables/ppc_abi.md) | PowerPC ABI: registers, stack frame, arguments and results, variable arguments, interface calls, small data, base-relative code, type sizes, predefined macros, comparison with other ABIs |
| [writing_a_library.md](04_executables/writing_a_library.md) | A complete library in one C file: when a library is the right choice, manager and main interface, init tags, building, testing, expunge, design choices, six typical errors with corrections, troubleshooting |
| [petunia_68k.md](04_executables/petunia_68k.md) | 68k emulation: interpreter and Petunia, what to do with an old program, EmuTrap stubs, `EmulateTags()`, `IsNative()` and hooks, what cannot work, the Compatibility list, comparison with Rosetta and Mac OS |

### 05 — [DOS](05_dos/README.md)

| File | Topic |
|---|---|
| [dos_overview.md](05_dos/dos_overview.md) | What changed since 3.x: old and new function sets, 64-bit fallbacks, truth values and `IoErr()`, buffered versus direct I/O with measurements, objects and buffer sizes, safe replacement of a file, versions and their functions |
| [examining_objects.md](05_dos/examining_objects.md) | `ExamineObjectTags()` and the fields of `ExamineData`, directory contexts and what a scan really does, field masks, `ExNext()` against `ExamineDir()`, hard and soft links, path functions, multi-assigns, summing up a directory tree |
| [file_notification.md](05_dos/file_notification.md) | `StartNotify()`: how changes reach a program, which events trigger, signal against message against hook, watching one file, `NotifyVar()` for `ENV:` variables |
| [processes.md](05_dos/processes.md) | Task, process and shell process, `CreateNewProcTags()` and its defaults, order of events at process end, death messages against other handshakes, `NP_Child`, a worker pool, `SystemTags()` results and stream ownership, stopping a program by PID |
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
| [bitmaps_and_rastports.md](06_graphics/bitmaps_and_rastports.md) | What a bitmap and a RastPort are, allocation with a friend, pens against colors, pixel formats byte by byte, what `BMATags_Clear` really does, alpha in fills and text, `BltBitMapTags()` types and return values, clipped off-screen drawing |
| [displays_and_modes.md](06_graphics/displays_and_modes.md) | Opening a screen in the right mode, the display database and its old PAL aliases, what `BestModeID()` and `OpenScreenTags()` really return, monitor data over DDC, `DEVS:Monitors` tool types |
| [framebuffers_and_vram.md](06_graphics/framebuffers_and_vram.md) | Where a new bitmap goes and which kind to allocate, migration to and from VRAM, locking, apertures, byte order |
| [acceleration.md](06_graphics/acceleration.md) | Which call runs on the 2D engine, the 3D engine or the CPU; how the system chooses, the fast call for each task, when the CPU is better, freeing a bitmap the GPU still reads, DMA and AltiVec |
| [compositing.md](06_graphics/compositing.md) | Window surfaces and the system compositor; what a window costs; `CompositeTags()`: order of operations, operators, alpha rules, return codes, triangles, known defects |
| [graphics_drivers.md](06_graphics/graphics_drivers.md) | Card and chip drivers, which driver a card needs, start-up order, the `BoardInfo` function table, command transport, sharing the GPU with 3D, bus and CPU addresses |
| [radeon_hd_and_rx_drivers.md](06_graphics/radeon_hd_and_rx_drivers.md) | RadeonHD.chip 3.7 and RadeonRX.chip 2.11 for users and programmers: versions, choice of a card, outputs, interrupts and clocks, differences from ATIRadeon.chip, a program that names the driver, what each driver does when the GPU hangs, reading its serial log |
| [radeon_driver_internals.md](06_graphics/radeon_driver_internals.md) | How the two Radeon drivers work inside: patch module, AtomBIOS, blocks and microcode, ring test, rings, fences and GART, which machines count as coherent, memory manager and copies, what a bitmap lock waits for, the endless loop of RadeonHD and the soft reset of RadeonRX, comparison with Linux amdgpu |
| [window_to_screen.md](06_graphics/window_to_screen.md) | One frame followed from `RectFill()` to the monitor: damage hook, the loop of compose.task and why it shows 30 pictures per second at 60 Hz, half-drawn frames, flicker and how to avoid it, latency, pointer, what freezes the screen, a program that measures the rate |

### 07 — [3D Graphics](07_3d/README.md)

| File | Topic |
|---|---|
| [3d_overview.md](07_3d/3d_overview.md) | Warp3D, MiniGL, Warp3D Nova and OpenGL ES 2: which runs on which card, how to choose, why there are two generations, what each leaves to the program, asking the hardware at run time, bridges such as NovaBridge, GL4ES and Mesa, what belongs to AmigaOS and what to Enhancer Software |
| [warp3d.md](07_3d/warp3d.md) | Warp3D for the older cards: context and state, the hardware lock, a frame step by step, separate and interleaved vertex arrays, textures, multitexturing, API levels V1 to V5, a triangle as complete program, driver bugs to work around |
| [warp3d_nova.md](07_3d/warp3d_nova.md) | Warp3D Nova: finding a GPU, contexts, render state objects, frame buffers, defaults that surprise, submission and waits, the error model, versions and their limits, comparison with OpenGL and Vulkan |
| [nova_shaders_and_resources.md](07_3d/nova_shaders_and_resources.md) | Nova step by step: GLSL to SPIR-V, pipelines, vertex and data buffers, byte order, textures and samplers, rendering into a texture, the complete unit for a textured quad, checklist for a black screen |
| [opengl_es2.md](07_3d/opengl_es2.md) | `ogles2.library`: context creation and its tags, the complete triangle program, porting code that uses `GLES2/gl2.h`, extensions by version, what the wrapper adds to Nova, performance, comparison with EGL and WebGL |
| [minigl.md](07_3d/minigl.md) | MiniGL and MGLUT: OpenGL 1.x over Warp3D, programs with and without GLUT, missing functions and limits, locking, porting notes, wrong integer colors, versions |

### 08 — [User Interface](08_gui/README.md)

| File | Topic |
|---|---|
| [intuition_os4.md](08_gui/intuition_os4.md) | Open a window and change it later, what Intuition gained since 3.x: attributes that change at run time, wheel and toolbox messages, shared ports, screen notification, shared pictures; measured defaults and a system-wide crash to avoid |
| [reaction_basics.md](08_gui/reaction_basics.md) | Build a resizable form with window.class and layout.gadget: opening classes, weights, event loop, list handling, changing an open window; complete program that was run, comparison with GadTools, Qt, GTK and CSS |
| [reaction_class_catalog.md](08_gui/reaction_class_catalog.md) | Which class for which purpose; all gadget, image and helper classes with purpose, main attributes and installed version; built-in classes, additions since V50, SDK names newer than the system |
| [boopsi_on_ppc.md](08_gui/boopsi_on_ppc.md) | Classes, objects and dispatchers, when to write a class, 68k and native hook entries, a measured table of which gadget methods run in input.device, `GM_EXTENT`, complete custom gadget class, comparison with GObject, Qt and Cocoa |
| [application_library.md](08_gui/application_library.md) | Register a program and when to do so: single instance, standard messages, XML preferences objects, notifications, blanker and game mode, dock icons; measured results and interface version trap |
| [menus_requesters_icons.md](08_gui/menus_requesters_icons.md) | Menu objects with stable IDs, context menus, which requester for which question, requester.class and asl, icon image formats, scaling, and why PNG icons do not load |
| [input_path.md](08_gui/input_path.md) | Which way to read keys; a key press from the USB report to the IntuiMessage: keyboard driver, input.device, handler chain with priorities, Intuition's states, queues and limits; what a stall looks like, why Ctrl-Amiga-Amiga can be dead; handler probe that was run |

### 09 — [Devices](09_devices/README.md)

| File | Topic |
|---|---|
| [ahi_audio.md](09_devices/ahi_audio.md) | Sound: playing a buffer and a gapless stream, choice between device and low-level interface, the path from a program through AHI, mixer and driver to the card; who can play at the same time; modes, units and preferences; audio.device as an AHI client; antipatterns, comparison with Paula and ALSA, FAQ |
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
| [sana2_drivers.md](10_networking/sana2_drivers.md) | SANA-II network drivers: read queues, what Roadshow really sends, states of a unit, copy hooks from 68k tags to `S2_SANA2HOOK`, DMA callbacks, interrupts, interface files, antipatterns, comparison with Linux |
| [sana2_example_driver.md](10_networking/sana2_example_driver.md) | `softpeer.device`: the complete SANA-II part of a driver with a virtual host behind it, how to build and test it without a card, troubleshooting |

### 11 — [Libraries](11_libraries/README.md)

| File | Topic |
|---|---|
| [utility_library.md](11_libraries/utility_library.md) | What the library offers and when to prefer it to the C library: tags, hooks from two processors, bounded strings and their two ways to count, UTF-8 functions, skip lists and splay trees measured, dates, random numbers |
| [datatypes.md](11_libraries/datatypes.md) | Loading any picture or sound: files recognized by content, descriptors and classes, where the alpha channel gets lost and how to keep it, `PMODE_V43`, sound attributes that differ between class versions, display in a window, scaling and saving |
| [datatypes_class.md](11_libraries/datatypes_class.md) | Teaching the system a new file format: private or public class, what `OM_NEW` has to do, a tested decoder inside a program, library interface and descriptor for installation, porting a 3.x class |
| [locale_and_charsets.md](11_libraries/locale_and_charsets.md) | Translating a program: opening and making catalogs, format strings; one 8-bit character set per system, catalogs and their conversion measured, the crash when a catalog is requested in UTF-8, sorting, fonts per character set, converting to and from UTF-8 |
| [scripting_arexx_python.md](11_libraries/scripting_arexx_python.md) | Controlling programs by text commands: when to offer a port, a first script, an ARexx port with arexx.class, starting macros, reading replies, the Amiga modules of Python 2.5, Python as an ARexx host, what does not work, comparison with D-Bus, COM and AppleScript |

### 12 — [Toolchain](12_toolchain/README.md)

| File | Topic |
|---|---|
| [sdk_layout.md](12_toolchain/sdk_layout.md) | Where to find what; directories and versions of SDK 54.25, header families and which file wins when two have the same name, link libraries, autodocs and the methods without one, what third-party ports are included; how the SDK changed from 53.24 to 54.25, which old source SDK 53.30 breaks, and what the cross-compiler image adds to the official SDK |
| [cross_compiling.md](12_toolchain/cross_compiling.md) | Cross or native compiler; the Docker compiler image from an empty directory to a program that ran in a guest; options that work and options that do not, processor options, kinds of libraries, C++ thread model and the newlib version trap |
| [c_runtimes.md](12_toolchain/c_runtimes.md) | newlib, clib2 and clib4, which one to choose, compared by test: where the code lives, start-up, the newlib version that each function demands, Unix file names, shared `errno`, threads, what is freed at the end |
| [building_projects.md](12_toolchain/building_projects.md) | A makefile with version string, stripped and debug files, a check of the required newlib version, icon made by program, LhA archive tested in the guest, CMake toolchain file, BumpRev, `configure` |
| [debugging_programs.md](12_toolchain/debugging_programs.md) | Making errors stop where they happen: guard pages through the `mmu` interface, the kernel option `munge` measured, GCC undefined-behavior traps with a handler, stack protector; which tool fits which problem, which `DebugPrintF()` formats fail, and what gdb 6.3 can and cannot do |

### 13 — [Diagnostics and Reverse Engineering](13_diagnostics/README.md)

| File | Topic |
|---|---|
| [crash_logs.md](13_diagnostics/crash_logs.md) | Reading a crash log line by line: exception type, registers, stack trace; from section and offset to the source line, statements of the report that are wrong, a short way for your own programs, and a stack trace program |
| [diagnosing_hangs.md](13_diagnostics/diagnosing_hangs.md) | Which part of a hung system still runs: recording the debug output, a heartbeat program for scheduler, input and memory lock, six classes of hangs with the last lines of the log, where to look next, best practices, what the updates changed |
| [kernel_debug_output.md](13_diagnostics/kernel_debug_output.md) | The debug buffer and the serial port, `DumpDebugBuffer`, `KDebug`, stock and debug kernel compared, anatomy of the log, `DebugPrintF()` and its format errors, which kernel and level to use when |
| [known_defects.md](13_diagnostics/known_defects.md) | 38 defects of kernel, loader, DOS, file system, network, USB and graphics modules with version, evidence, relevance for real hardware, state and workaround; an index by symptom |
| [live_inspection.md](13_diagnostics/live_inspection.md) | A guest seen from the host: outside or inside, QEMU monitor commands and their TLB limit, translating an address by hand, `os4probe.py`, a script for the stack of a sleeping task, source-level debugging with the host gdb, procedure for a hung system |
| [reverse_engineering_elf.md](13_diagnostics/reverse_engineering_elf.md) | Reading stripped programs and libraries: when it is worth it, the interface call pattern, a script that names calls from the SDK headers, from the `Resident` structure to every method, names for addresses of a running system |

### 14 — [Driver Development](14_driver_development/README.md)

| File | Topic |
|---|---|
| [driver_models.md](14_driver_development/driver_models.md) | Start here: which contract each device class uses, choosing the contract, module kind, loader and time of loading, hardware discovery, interrupts, DMA; program that lists the drivers in memory; comparison with 3.x, Linux and Windows, antipatterns, FAQ |
| [pci_drivers.md](14_driver_development/pci_drivers.md) | Read a register in ten lines; program or module; find, lock and map a PCI card, share its interrupt, move data by DMA; complete tested program, troubleshooting, antipatterns, comparison with Zorro and Linux, FAQ |
| [exec_device_skeleton.md](14_driver_development/exec_device_skeleton.md) | When to write a device; a complete native one step by step: `__device` interface, unit task, quick I/O, abort, safe unload; its test program, from the skeleton to hardware, troubleshooting, antipatterns, FAQ |
| [audio_drivers.md](14_driver_development/audio_drivers.md) | An AHI sub-driver: contract, capability flags, playback loop, mode file; a complete driver without hardware, and what a real card adds; troubleshooting, antipatterns, comparison with ALSA, FAQ |
| [usb_function_driver.md](14_driver_development/usb_function_driver.md) | A native USB function driver: program or driver, interface or function, descriptor file, claiming, bulk transfers, detach, boot drivers; complete tested driver, troubleshooting, antipatterns, comparison with Linux and `libusb`, FAQ |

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

### 17 — [PowerPC](17_powerpc/README.md)

| File | Topic |
|---|---|
| [exceptions_and_privilege.md](17_powerpc/exceptions_and_privilege.md) | What an exception is, reading a privileged register, trap types in a crash report, user and supervisor mode, the MSR, vectors and IVORs of the seven kernels, the path of an exception through the HAL, critical, debug and machine check levels, instructions that the kernel emulates, how `SuperState()` works |
| [memory_model_and_atomics.md](17_powerpc/memory_model_and_atomics.md) | Which tool when: atomic operation, lock or barrier; lost updates, weak ordering, `sync`, `lwsync`, `eieio` and `isync`, reservations with `lwarx`/`stwcx.`, which barriers the kernels use in locks and device access, byte order, an atomic counter that was run, comparison with Linux and C11 |
| [caches_and_dma.md](17_powerpc/caches_and_dma.md) | Which call for generated code and which for DMA, line sizes, cache instructions, `CacheClearE()` flag by flag on seven kernels and a defect in three of them, coherency of DMA per machine, `StartDMA()` and `EndDMA()` from inside |
| [cores_compared.md](17_powerpc/cores_compared.md) | Look-up tables for 603e, 604e, 750, 74xx, 440EP, 460EX, PA6T, e500v2 and e5500 with sources: properties a program must ask for, which kernel file serves which core and machine, pipelines, branch prediction, latencies in cycles and nanoseconds, caches, address translation |
| [mmu.md](17_powerpc/mmu.md) | What an MMU does and which exec function answers which question; hash table, BAT and software-TLB machines compared, the segment rule for executable memory, TLB0 and TLB1 of the X5000, its miss handler, the way from a TLB miss to the pager, memory attributes of a program |
| [instruction_set.md](17_powerpc/instruction_set.md) | A first listing explained, instruction formats, registers and condition fields, the mnemonics that OS 4 modules consist of (counted), `Enqueue()` of exec read line by line, inline assembly with correct constraints and what each mistake costs |
| [floating_point_and_vectors.md](17_powerpc/floating_point_and_vectors.md) | Which unit for which data, which machine has FPU, AltiVec or SPE; rounding, NaN, fused operations as measured; lazy FPU in the kernel and its undefined start state; `VRSAVE`; the FPU emulation bridge of the A1222; run-time choice |
| [performance.md](17_powerpc/performance.md) | Where to start and when not to optimize; measuring with the time base and `performancemonitor.resource` (which kernels have it, what it really counts), GCC options checked by their output, dependency chains, branches, TLB, prefetch, store-load collisions, typical antipatterns, what emulation cannot show |

<!-- kb-index:end -->

## Contributing

[AGENTS.md](AGENTS.md) has the rules for articles, [PLAN.md](PLAN.md) the coverage.

## License

[Creative Commons Attribution-ShareAlike 4.0](LICENSE). AmigaOS, its SDK and its documentation belong to their owners; this repository contains none of their binaries.
