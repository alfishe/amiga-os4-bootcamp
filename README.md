# AmigaOS 4 — The Developer's Source of Truth

**From the boot loader to shaders, on PowerPC**

A technical reference for AmigaOS 4.x: how the system is built, how to program it, and how to look inside it. Verified against the AmigaOS 4.1 SDK 54.25 and six running AmigaOS 4.1 Final Edition systems, all under emulation: three for the X5000 with Update 1 (exec 53.89), Update 2 with Hotfix (54.30) and Update 3 (54.57), and one each for the Pegasos II, the Sam460ex and a Classic Amiga with CyberStormPPC. Articles name the versions they were checked on.

---

## Why This Exists

AmigaOS 4 keeps the names of AmigaOS 3.x and replaces what is behind them: libraries export interfaces instead of jump tables, executables are ELF, memory is virtual, windows are composited by the GPU. Most Amiga documentation describes the old system, and much of it is wrong for the new one. This base covers AmigaOS 4 and the PowerPC processors it runs on, from Classic Amigas with a PowerPC card to the X5000, and marks every claim with its source.

For the 68k system see [amiga-bootcamp](https://github.com/alfishe/amiga-bootcamp).

## How to Trust It

| Tag | Source |
|---|---|
| `[SDK]` | SDK header or example |
| `[AutoDoc]` | SDK autodoc |
| `[Live]` | Observed in a running AmigaOS 4.1 FE system |
| `[RE]` | Disassembly |
| `[Manual]` | Processor manual or data sheet |
| `[Web]` | Published source, linked |
| `[Inferred]` | Conclusion, with its reasoning |

### The Test Systems

| System | Kernel | Not genuine: do not read these as properties of AmigaOS or of the machine |
|---|---|---|
| AmigaOne X5000, FE Update 1, Update 2 with Hotfix, Update 3 | 53.89, 54.30, 54.57 | a private emulator; the systems contain parts of Enhancer Software (third party) |
| Pegasos II with G4, FE Update 2 with Hotfix | 54.30 debug | QEMU; its built-in firmware and a separate loader replace Open Firmware and `amigaboot.of`; a graphics driver that is not from Hyperion; disk filled by a script, not by the installer |
| Sam460ex, FE Update 2 with Hotfix | 54.30 debug | QEMU; U-Boot built for the emulator; disk at an added SATA controller; disk filled by a script |
| Classic: Amiga 4000, CyberStormPPC 604e, AGA, Final Edition 53.71 | 53.70 debug | UAE with the processor core of QEMU; files unpacked, not installed; no PCI bus; one Zorro board belongs to the emulator |

No emulator says anything about speed, caches or electrical behavior. Clock rates reported there are values of the emulator.

Every diagram is rendered and every complete C example is compiled by the [quality gates](tools/README.md). The rules are in [AGENTS.md](AGENTS.md), coverage and status in [PLAN.md](PLAN.md).

## Documentation Map

The system from the outside in. The numbers are the sections of this base that describe each part:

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

Only the main direction of the calls is drawn. Every part also calls exec directly, and drivers access their hardware themselves. What changed from release to release is in 16, diagnosis in 13, tables in 15, the way from 3.x in 00.

<!-- kb-index:begin -->

### 00 — [Overview](00_overview/README.md)

| File | Topic |
|---|---|
| [os4_for_3x_programmers.md](00_overview/os4_for_3x_programmers.md) | A porting map from 3.x to 4.x: what breaks, what replaces it, in which order to fix it |
| [hardware_platforms.md](00_overview/hardware_platforms.md) | All AmigaOS 4 machines from PowerPC cards to X5000 and A1222: CPU, chipset, firmware, dates, first supported release |
| [history.md](00_overview/history.md) | Origin, releases and rights from the contract of 2001 to Update 3 and the settlement of 2026: dated facts, conflicts between sources, traces in the system |
| [os_versions.md](00_overview/os_versions.md) | Release names, version.library numbers, kernel and SDK versions, what V50 to V54 marks mean, checking a version in code |
| [update2_changes.md](00_overview/update2_changes.md) | Final Edition Update 1 and Update 2 compared from the inside: interface slots, stubs that changed, modules by real code size, residents, processes, kernel, and what the update did not repair |
| [glossary.md](00_overview/glossary.md) | Terms and abbreviations in alphabetical order with a link to the explaining article; words that mean something else on 3.x or Linux |
| [classic_and_native.md](00_overview/classic_and_native.md) | AmigaOS 4 on Classic Amigas and on machines designed for PowerPC, subsystem by subsystem: the same, Classic, native; what a program must ask and never assume |

### 01 — [Hardware](01_hardware/README.md)

| File | Topic |
|---|---|
| [pcie.md](01_hardware/pcie.md) | PCI Express on the X5000: three address spaces, boot scan, BAR mapping, interrupts, byte order |
| [powerpc_for_os4.md](01_hardware/powerpc_for_os4.md) | CPU families, `GetCPUInfo()`, FPU and SPE, AltiVec, why 64-bit registers are not safe, cache lines, compiler options |
| [amigaone_x5000.md](01_hardware/amigaone_x5000.md) | The board of the X5000 block by block: SoC devices, slots, clocks, firmware leftovers, and the driver of each device |
| [address_map.md](01_hardware/address_map.md) | Effective and physical address map at boot and at run time, SoC register offsets, how to classify a pointer |
| [interrupts_and_timers.md](01_hardware/interrupts_and_timers.md) | From device to interrupt server: MPIC, three numbering schemes, decrementer shared by scheduler and timer.device, time base, watchdog |
| [classic_powerpc.md](01_hardware/classic_powerpc.md) | OS 4 on BlizzardPPC and CyberStormPPC: hand-over from the 68k, memory classes, Zorro memory as swap, custom chip interrupts, 68k drivers, bus boards, tests that lie on other machines |

### 02 — [Boot Sequence](02_boot/README.md)

| File | Topic |
|---|---|
| [boot_overview.md](02_boot/boot_overview.md) | The whole boot chain on one page: stages, who loads whom, log milestones, comparison with 3.x |
| [firmware_and_amigaboot.md](02_boot/firmware_and_amigaboot.md) | Boot card, U-Boot, firmware variables, amigaboot and its contract with the loader |
| [kicklayout_and_loader.md](02_boot/kicklayout_and_loader.md) | Kicklayout syntax, module linking, relocation, memory layout, hand-over to the kernel |
| [kernel_coldstart.md](02_boot/kernel_coldstart.md) | `HAL_start`, MMU set-up, memory systems, ExecBase, StartExec, first tasks |
| [resident_modules.md](02_boot/resident_modules.md) | All 87 residents of a running system in start order: priority, flags, file, role |
| [dos_boot.md](02_boot/dos_boot.md) | diskboot, mounter, bootmenu, strap, dos.library, Startup-Sequence, Workbench |
| [startup_to_workbench.md](02_boot/startup_to_workbench.md) | From the first Shell to the desktop: every step of the Startup-Sequence, what waits and what runs in parallel, preferences, network, why the WBStartup drawer is not read, finding the step that hangs |

### 03 — [Exec](03_exec/README.md)

| File | Topic |
|---|---|
| [execsg_overview.md](03_exec/execsg_overview.md) | ExecSG at a glance: kernel layers and HAL, why exec calls run in user mode, which memory is protected and which is not, what happens to a crashed task |
| [libraries_and_interfaces.md](03_exec/libraries_and_interfaces.md) | How native calls work: library base, ExtendedLibrary and interface objects, how `GetInterface()` matches names and versions, foreign interfaces for 68k libraries, reference counts, `SetMethod()` |
| [memory.md](03_exec/memory.md) | `AllocVecTags()` and the three memory types that exist, what `TypeOfMem()` and `AvailMem()` really report, item and memory pools with relative cost, replacing 3.x flags, DMA buffers |
| [memory_system_internals.md](03_exec/memory_system_internals.md) | What an allocation really does: VM areas, the 31 slab buckets, resource maps, page descriptors and lists, the buddy backend, why a small aligned block costs a page, what a freed block looks like, the order of events when memory runs out |
| [virtual_memory_pager.md](03_exec/virtual_memory_pager.md) | Below the allocator: VM areas, page table format, the `mmu` interface, extended memory objects larger than the address space, paging, the lock-order deadlock of the page layer |
| [tasks_and_scheduling.md](03_exec/tasks_and_scheduling.md) | Tasks versus processes, how the next task is chosen, the quantum (50 ms, shorter on the Sam460ex), live priorities, guarded and unguarded stacks, ending a worker task safely |
| [system_processes.md](03_exec/system_processes.md) | Every task and process of a running system: who creates it, priority, stack, what it waits for, and which operations stop when it is suspended; differences between Update 1 and Update 2 |
| [messages_and_signals.md](03_exec/messages_and_signals.md) | Signals as wake-ups without a count and ports as lists, what `Signal()`, `Wait()`, `PutMsg()` and `ReplyMsg()` do inside exec, message ownership, a server task with an orderly end, public ports |
| [synchronization.md](03_exec/synchronization.md) | Mutex, `SignalSemaphore`, `Forbid()` and `Disable()`: what each one stops, relative cost, queueing and hand-over, the late wake-up after `MutexRelease()`, lock order, lost signals, writer starvation |
| [kernel_locks_and_deadlocks.md](03_exec/kernel_locks_and_deadlocks.md) | The locks inside the kernel and their order, which exec calls share one semaphore, the pager deadlock and the alert under a lock step by step, how a hang looks from outside, how the repair works, unproven candidates for further hangs |
| [interrupts_and_exceptions.md](03_exec/interrupts_and_exceptions.md) | From the interrupt line to a server, interrupt numbers, the simulated vertical blank, soft interrupts, trap handlers per task, task exceptions, what a handler may do |
| [execbase_and_structures.md](03_exec/execbase_and_structures.md) | Offsets and sizes of ExecBase, Task, Process, Library, InterfaceData, Resident, ExceptionContext and the small structures, live values, 3.x layout compared, a checking program |

### 04 — [Executables, Linking and 68k Code](04_executables/README.md)

| File | Topic |
|---|---|
| [elf_executables.md](04_executables/elf_executables.md) | ELF files, load-time relocation, the seglist in memory, HUNK files and scripts |
| [shared_objects.md](04_executables/shared_objects.md) | Shared objects: `SObjs:`, `dlopen()`, binding and search path, differences from libraries |
| [ppc_abi.md](04_executables/ppc_abi.md) | PowerPC ABI: registers, stack frame, variable arguments, small data, base-relative code, type sizes |
| [writing_a_library.md](04_executables/writing_a_library.md) | A complete library: manager and main interface, init tags, building, testing, expunge |
| [petunia_68k.md](04_executables/petunia_68k.md) | 68k emulation: interpreter and Petunia, `EmulateTags()`, EmuTrap stubs, what cannot work |

### 05 — [DOS](05_dos/README.md)

| File | Topic |
|---|---|
| [dos_overview.md](05_dos/dos_overview.md) | What changed since 3.x: old and new function sets, 64-bit fallbacks, truth values and `IoErr()`, buffered versus direct I/O with measurements, objects and buffer sizes, safe replacement of a file |
| [examining_objects.md](05_dos/examining_objects.md) | `ExamineObjectTags()`, directory contexts and what a scan really does, hard and soft links, multi-assigns, path functions, file notification and its triggers |
| [processes.md](05_dos/processes.md) | `CreateNewProcTags()` and its defaults, order of events at process end, death messages against other handshakes, a worker pool, `SystemTags()` results and stream ownership, stopping a program by PID |
| [shell_and_scripts.md](05_dos/shell_and_scripts.md) | Startup files, `*>` and pipes with `IN:`, script arguments, variables, comparisons, return codes of real commands, nested scripts, a tested copy script, troubleshooting |
| [dos_internals.md](05_dos/dos_internals.md) | The server processes inside dos.library, the DosList lock and what it stops, half-second change signals, order of process cleanup, why `WaitForChildExit()` can return at once or hang, how `AsyncIO()` works, points where one process blocks the system |
| [handlers_and_filesystems.md](05_dos/handlers_and_filesystems.md) | How DOS finds and starts a handler, packets versus vector ports with measured cost, the private port of SFS, FileSysBox, orderly shutdown, a complete stream handler |
| [filesystem_catalog.md](05_dos/filesystem_catalog.md) | FFS, SFS, NGFS, FAT, NTFS, CDFS, RAM and stream handlers: versions, DOS types, measured limits for names, comments, file sizes and links |
| [ngfs.md](05_dos/ngfs.md) | NGFileSystem from the inside: layout on disk, how a write reaches the disk 1.5 s later, what the journal protects and what not, states after a power cut, `FlushVolume()` without a flush, NGFCheck |

### 06 — [Graphics](06_graphics/README.md)

| File | Topic |
|---|---|
| [graphics_stack.md](06_graphics/graphics_stack.md) | The layers from application call to GPU register, start-up order, the path of one drawing call |
| [graphics_evolution.md](06_graphics/graphics_evolution.md) | From planar chip RAM over EGS, CyberGraphX and Picasso96 to window surfaces and GPU-only VRAM; what each step changed for programs and drivers |
| [bitmaps_and_rastports.md](06_graphics/bitmaps_and_rastports.md) | Pixel formats byte by byte, pens against colors, what `BMATags_Clear` really does, alpha in fills and text, `BltBitMapTags()` results, clipped off-screen drawing |
| [displays_and_modes.md](06_graphics/displays_and_modes.md) | The display database and its old PAL aliases, what `BestModeID()` and `OpenScreenTags()` really return, monitor data over DDC, `DEVS:Monitors` tool types |
| [framebuffers_and_vram.md](06_graphics/framebuffers_and_vram.md) | Apertures, byte order, bitmap placement rules, migration to and from VRAM, locking |
| [acceleration.md](06_graphics/acceleration.md) | Which call runs on the 2D engine, the 3D engine or the CPU; DMA and AltiVec; how to stay on the fast path |
| [compositing.md](06_graphics/compositing.md) | Window surfaces and the system compositor; `CompositeTags()` operators, alpha rules, formats, known defects |
| [graphics_drivers.md](06_graphics/graphics_drivers.md) | Card and chip drivers, the `BoardInfo` function table, command transport, sharing the GPU with 3D |
| [radeon_hd_and_rx_drivers.md](06_graphics/radeon_hd_and_rx_drivers.md) | Inside RadeonHD.chip 3.7 and RadeonRX.chip 2.11: patch module, AtomBIOS, microcode, rings and GART, memory manager, what each driver does when the GPU hangs, reading its serial log |
| [window_to_screen.md](06_graphics/window_to_screen.md) | One frame followed from `RectFill()` to the monitor: damage hook, the loop of compose.task and why it shows 30 pictures per second at 60 Hz, half-drawn frames, latency, pointer, what freezes the screen |

### 07 — [3D Graphics](07_3d/README.md)

| File | Topic |
|---|---|
| [3d_overview.md](07_3d/3d_overview.md) | Four APIs and two hardware generations: which runs where, how to choose, how to probe |
| [warp3d.md](07_3d/warp3d.md) | Warp3D: context, state, hardware lock, vertex arrays, textures, multitexturing |
| [warp3d_nova.md](07_3d/warp3d_nova.md) | Warp3D Nova: contexts, render state objects, buffers, submission and waits, errors |
| [nova_shaders_and_resources.md](07_3d/nova_shaders_and_resources.md) | Nova step by step: GLSL to SPIR-V, pipelines, vertex and data buffers, textures, render targets |
| [opengl_es2.md](07_3d/opengl_es2.md) | ogles2.library: context creation, extensions, what it adds to Nova |
| [minigl.md](07_3d/minigl.md) | MiniGL and mglut: OpenGL 1.x coverage, limits, porting notes |

### 08 — [User Interface](08_gui/README.md)

| File | Topic |
|---|---|
| [intuition_os4.md](08_gui/intuition_os4.md) | What Intuition gained since 3.x: attributes that change at run time, wheel and toolbox messages, shared ports, screen notification, shared pictures; measured defaults and a system-wide crash to avoid |
| [reaction_basics.md](08_gui/reaction_basics.md) | Build a resizable form with window.class and layout.gadget: opening classes, weights, event loop, list handling, changing an open window; complete program that was run |
| [reaction_class_catalog.md](08_gui/reaction_class_catalog.md) | All gadget, image and helper classes with purpose, main attributes and installed version; built-in classes, additions since V50, SDK names newer than the system |
| [boopsi_on_ppc.md](08_gui/boopsi_on_ppc.md) | Dispatcher signature, 68k and native hook entries, a measured table of which gadget methods run in input.device, `GM_EXTENT`, complete custom gadget class |
| [application_library.md](08_gui/application_library.md) | Register a program: single instance, standard messages, XML preferences objects, notifications, blanker and game mode, dock icons; measured results and interface version trap |
| [menus_requesters_icons.md](08_gui/menus_requesters_icons.md) | Menu objects with stable IDs, context menus, requester.class and asl choices, icon image formats, scaling, and why PNG icons do not load |
| [input_path.md](08_gui/input_path.md) | A key press from the USB report to the IntuiMessage: keyboard driver, input.device, handler chain with priorities, Intuition's states, queues and limits; what a stall looks like, why Ctrl-Amiga-Amiga can be dead; handler probe that was run |

### 09 — [Devices](09_devices/README.md)

| File | Topic |
|---|---|
| [ahi_audio.md](09_devices/ahi_audio.md) | Sound: the path from a program through AHI, mixer and driver to the card; modes, units, sharing; audio.device as an AHI client |
| [device_model.md](09_devices/device_model.md) | Devices from the caller's side: life of an IORequest, who runs a command, quick I/O, `__device` and `main` interfaces, New Style Device query, abort and time limits, buffer rules |
| [block_storage.md](09_devices/block_storage.md) | One read from `Read()` to the SATA controller and back: diskcache.library, the port task, DMA descriptors, disk commands and which driver knows them, USB disks, flushing |
| [usb_stack.md](09_devices/usb_stack.md) | The USB stack: modules and tasks, boot drivers and full boot, driver choice, claiming, transfers, versions |
| [disks_and_partitions.md](09_devices/disks_and_partitions.md) | What mounter.library does with a disk: RDB, MBR, GPT and unpartitioned media, choice of file system, names and boot priority, unplugging, limits above 2 TiB, reading an RDB |
| [cd_and_optical.md](09_devices/cd_and_optical.md) | Optical drives without cd.device: discovery, SCSI commands on the wire, why a disc changes its DOS name, choice between ISO, Rock Ridge, Joliet and HFS, audio tracks as AIFF files, booting from a CD |
| [timer_device.md](09_devices/timer_device.md) | One decrementer for everything: units and why `UNIT_VBLANK` equals `UNIT_MICROHZ`, the E-clock of four machines, `ITimer`, measured delays, periodic work without drift, time limits |
| [amigainput.md](09_devices/amigainput.md) | Joysticks and gamepads: the way from a USB gamepad through HID driver and usbhidgate.library, which drivers are loaded, absent devices in the list, polling and events measured with the mouse, testing without a joystick, what is missing for a driver author |

### 10 — [Networking](10_networking/README.md)

| File | Topic |
|---|---|
| [bsdsocket.md](10_networking/bsdsocket.md) | Sockets on Roadshow: one library base per process, errors and Ctrl-C, `WaitSelect()` and socket events measured, handing sockets to another process, newlib sockets, functions that are stubs in 4.307 |
| [sana2_drivers.md](10_networking/sana2_drivers.md) | SANA-II network drivers: what Roadshow really sends, copy hooks from 68k tags to `S2_SANA2HOOK`, DMA callbacks, interrupts, interface files, and a tested driver with a virtual host behind it |

### 11 — [Libraries](11_libraries/README.md)

| File | Topic |
|---|---|
| [utility_library.md](11_libraries/utility_library.md) | What is under every call: tags, hooks from two processors, bounded strings and their two ways to count, UTF-8 functions, skip lists and splay trees measured, dates, random numbers |
| [datatypes.md](11_libraries/datatypes.md) | Files recognized by content: descriptors and classes, where the alpha channel gets lost and how to keep it, `PMODE_V43`, sound attributes that differ between class versions, a tested decoder class |
| [locale_and_charsets.md](11_libraries/locale_and_charsets.md) | One 8-bit character set per system: catalogs and their conversion measured, the crash when a catalog is requested in UTF-8, sorting, fonts per character set, converting to and from UTF-8 |
| [scripting_arexx_python.md](11_libraries/scripting_arexx_python.md) | Controlling programs by text commands: an ARexx port with arexx.class, starting macros, reading replies, the Amiga modules of Python 2.5, Python as an ARexx host, what does not work |

### 12 — [Toolchain](12_toolchain/README.md)

| File | Topic |
|---|---|
| [sdk_layout.md](12_toolchain/sdk_layout.md) | Directories and versions of SDK 54.25, header families and which file wins when two have the same name, link libraries, autodocs and the methods without one, what third-party ports are included; how the SDK changed from 53.24 to 54.25, which old source SDK 53.30 breaks, and what the cross-compiler image adds to the official SDK |
| [cross_compiling.md](12_toolchain/cross_compiling.md) | The Docker compiler image from an empty directory to a program that ran in a guest; options that work and options that do not, processor options, kinds of libraries, C++ thread model and the newlib version trap |
| [c_runtimes.md](12_toolchain/c_runtimes.md) | newlib, clib2 and clib4 compared by test: where the code lives, start-up, the newlib version that each function demands, Unix file names, shared `errno`, threads, what is freed at the end, which one to choose |
| [building_projects.md](12_toolchain/building_projects.md) | A makefile with version string, stripped and debug files, a check of the required newlib version, icon made by program, LhA archive tested in the guest, CMake toolchain file, BumpRev, `configure` |
| [debugging_programs.md](12_toolchain/debugging_programs.md) | Making errors stop where they happen: guard pages through the `mmu` interface, the kernel option `munge` measured, GCC undefined-behavior traps with a handler, stack protector; which `DebugPrintF()` formats fail, and what gdb 6.3 can and cannot do |

### 13 — [Diagnostics and Reverse Engineering](13_diagnostics/README.md)

| File | Topic |
|---|---|
| [crash_logs.md](13_diagnostics/crash_logs.md) | Reading a crash log line by line: exception type, registers, stack trace; from section and offset to the source line, statements of the report that are wrong, and a stack trace program |
| [diagnosing_hangs.md](13_diagnostics/diagnosing_hangs.md) | Which part of a hung system still runs: recording the debug output, a heartbeat program for scheduler, input and memory lock, six classes of hangs with the last lines of the log, where to look next, what the updates changed |
| [kernel_debug_output.md](13_diagnostics/kernel_debug_output.md) | The debug buffer and the serial port, `DumpDebugBuffer`, `KDebug`, stock and debug kernel compared, anatomy of the log, `DebugPrintF()` |
| [known_defects.md](13_diagnostics/known_defects.md) | 38 defects of kernel, loader, DOS, file system, network, USB and graphics modules with version, evidence, relevance for real hardware, state and workaround |
| [live_inspection.md](13_diagnostics/live_inspection.md) | A guest seen from the host: QEMU monitor commands and their TLB limit, translating an address by hand, `os4probe.py`, a script for the stack of a sleeping task, source-level debugging with the host gdb, procedure for a hung system |
| [reverse_engineering_elf.md](13_diagnostics/reverse_engineering_elf.md) | Reading stripped programs and libraries: the interface call pattern, a script that names calls from the SDK headers, from the `Resident` structure to every method, names for addresses of a running system |

### 14 — [Driver Development](14_driver_development/README.md)

| File | Topic |
|---|---|
| [driver_models.md](14_driver_development/driver_models.md) | Which contract each device class uses: module kind, loader, interface, hardware discovery, interrupts, DMA |
| [pci_drivers.md](14_driver_development/pci_drivers.md) | Find, lock and map a PCI card, share its interrupt, move data by DMA; complete tested program |
| [exec_device_skeleton.md](14_driver_development/exec_device_skeleton.md) | A complete native device: `__device` interface, unit task, quick I/O, abort, safe unload; with its test program |
| [audio_drivers.md](14_driver_development/audio_drivers.md) | An AHI sub-driver: contract, playback loop, mode file; a complete driver without hardware, and what a real card adds |
| [usb_function_driver.md](14_driver_development/usb_function_driver.md) | A native USB function driver: descriptor file, claiming, bulk transfers, detach; complete tested driver |

### 15 — [References](15_references/README.md)

| File | Topic |
|---|---|
| [interface_catalog.md](15_references/interface_catalog.md) | Every library of a running system with its interfaces and slot counts; methods the SDK declares that a 53.x system lacks |
| [module_versions.md](15_references/module_versions.md) | Versions, dates and sizes of the Kickstart modules, libraries, devices and handlers of the first live system (X5000, FE Update 1), with its third-party files marked |
| [os3_api_coverage.md](15_references/os3_api_coverage.md) | How complete OS 4 is against 3.1 and 3.2: counts per library, missing and renamed functions, same name with other behavior |
| [api_selection.md](15_references/api_selection.md) | Old call to new call for exec, dos, graphics, Picasso96, Intuition, layers, icon, utility and devices, with the version each new call needs and the SDK calls that do not work on 53.x |
| [sources.md](15_references/sources.md) | SDK, autodocs, live tests, hardware manuals, publisher and community sites: which source answers which question, known errors, and what to do when they disagree |

### 16 — [Updates and Releases](16_updates/README.md)

| File | Topic |
|---|---|
| [release_matrix.md](16_updates/release_matrix.md) | All releases from 4.0 Classic to Final Edition Update 3: date, package, kernel, prerequisite, machines; version of 50 main modules in each; builds that share a version number; files that a later release downgraded |
| [graphics_gui_history.md](16_updates/graphics_gui_history.md) | graphics.library, chip drivers, Intuition, console, ReAction, Workbench across all releases: improvements, fixes, what stayed broken; how the DMA copies of graphics.library 54.256 work and when the CPU takes over |
| [os40_to_update6.md](16_updates/os40_to_update6.md) | 4.0 Classic, 4.1 Update 2 and Updates 3 to 6, library by library: stated changes against changes in the code; memory unlock error in three kernels, new result of `Obtain()`, vector ports in DOS, DMA copy |
| [final_edition_and_update1.md](16_updates/final_edition_and_update1.md) | Final Edition 2014 against Update 6, FE Update 1 against its change log, unstated API and version slips; how the discs for Pegasos II, Sam460ex and Classic differ; the X5000 disc of 2016 against the archive: which modules other machines never got |
| [kernel_dos_history.md](16_updates/kernel_dos_history.md) | exec, loader, dos, elf, newlib, Shell commands, `RAM:` and `ENV:` across all releases: what improved, what was fixed, what stayed broken in 54.57; interface tables slot by slot with the version from which a method works; the hotfix checked in the code; DMA in `CopyMem()` and its switch |
| [drivers_network_history.md](16_updates/drivers_network_history.md) | USB, storage, file systems, network, audio, input across all releases: isochronous USB, the crash of the USB stack on icons in FE Update 3, `getaddrinfo()` that works at last, what was announced and not shipped |
| [update3.md](16_updates/update3.md) | FE Update 3 module by module: version before and after, stated against found in the code and in a running system; what the installer does, other machines, what is not in the change log, traps after the update |
| [enhancer_software.md](16_updates/enhancer_software.md) | The third-party package of A-EON Technology, releases 1.3 to 2.2 with the betas of 2.0: where RadeonHD 2.22 and 3.7, RadeonRX, Nova and ogles2 come from, module versions, stated changes against the code, which files collide with FE Updates 1 to 3 and what each order of installation does |
| [regressions.md](16_updates/regressions.md) | Every known defect followed through FE Updates 1 to 3; proven regressions such as the USB stack crash of FE Update 3; errors that change logs admit; behavior changes that break old programs; suspicions |

### 17 — [PowerPC](17_powerpc/README.md)

| File | Topic |
|---|---|
| [exceptions_and_privilege.md](17_powerpc/exceptions_and_privilege.md) | User and supervisor mode, the MSR, vectors and IVORs of the seven kernels, the path of an exception through the HAL, critical, debug and machine check levels, instructions that the kernel emulates, how `SuperState()` works |
| [memory_model_and_atomics.md](17_powerpc/memory_model_and_atomics.md) | Weak ordering, `sync`, `lwsync`, `eieio` and `isync`, reservations with `lwarx`/`stwcx.`, which barriers the kernels use in locks and device access, byte order, an atomic counter that was run |
| [caches_and_dma.md](17_powerpc/caches_and_dma.md) | Line sizes, cache instructions, generated code, `CacheClearE()` flag by flag on seven kernels and a defect in three of them, coherency of DMA per machine, `StartDMA()` and `EndDMA()` from inside |
| [cores_compared.md](17_powerpc/cores_compared.md) | 603e, 604e, 750, 74xx, 440EP, 460EX, PA6T, e500v2 and e5500 in tables with sources: which kernel file serves which core and machine, pipelines, branch prediction, latencies in cycles and nanoseconds, caches, address translation |
| [mmu.md](17_powerpc/mmu.md) | Hash table, BAT and software-TLB machines compared, the segment rule for executable memory, TLB0 and TLB1 of the X5000, its miss handler, the way from a TLB miss to the pager, memory attributes of a program |
| [instruction_set.md](17_powerpc/instruction_set.md) | Instruction formats, registers and condition fields, the mnemonics that OS 4 modules consist of (counted), `Enqueue()` of exec read line by line, inline assembly with correct constraints and what each mistake costs |
| [floating_point_and_vectors.md](17_powerpc/floating_point_and_vectors.md) | Which machine has FPU, AltiVec or SPE; rounding, NaN, fused operations as measured; lazy FPU in the kernel and its undefined start state; `VRSAVE`; the FPU emulation bridge of the A1222; run-time choice |
| [performance.md](17_powerpc/performance.md) | Measuring with the time base and `performancemonitor.resource` (which kernels have it, what it really counts), GCC options checked by their output, dependency chains, branches, TLB, prefetch, store-load collisions, what emulation cannot show |

<!-- kb-index:end -->

## License

[Creative Commons Attribution-ShareAlike 4.0](LICENSE). AmigaOS, its SDK and its documentation belong to their owners; this repository contains none of their binaries.
