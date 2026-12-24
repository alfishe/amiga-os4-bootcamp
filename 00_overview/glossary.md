[← Home](../README.md) · [Overview](README.md)

# Glossary — Terms and Abbreviations

<!-- type: reference -->

> **Applies to**: AmigaOS 4.0 to 4.1 Final Edition

## Overview

This glossary explains the terms and abbreviations that the articles of this knowledge base use, in alphabetical order. Each entry has a short definition and a link to the article with the mechanism and the sources. Words that mean something else on AmigaOS 3.x or on Linux, such as *shared object* or *library*, stand together under [False Friends](#false-friends); read that table once from top to bottom if you come from one of these systems.

## A to C

| Term | Meaning | More |
|---|---|---|
| **68k** | The Motorola 68000 family, the processors of the first Amigas. Their programs run in emulation | [Petunia](../04_executables/petunia_68k.md) |
| **A1222, A1222 Plus** | Small board with a P1022 processor. Its cores have no classic floating-point unit | [Hardware Platforms](hardware_platforms.md) |
| **AHI** | The sound system: `ahi.device`, a mode database and one driver library per card type. `audio.device` is a client of it | [Sound](../09_devices/ahi_audio.md) |
| **AltiVec** | Vector unit of the G4 and, in a compatible form, of the PA6T. The X5000 has none | [PowerPC](../01_hardware/powerpc_for_os4.md) |
| **amigaboot** | Boot program of AmigaOS on the X5000 and A1222, `amigaboot.of` on the Pegasos II and X1000. It knows partitions and Amiga file systems and reads the Kickstart files. The first AmigaOnes and the Sam boards use the Second-Level Booter (SLB) in the boot blocks of the disk instead | [Firmware and amigaboot](../02_boot/firmware_and_amigaboot.md), [Boot by Machine](../02_boot/boot_by_machine.md) |
| **AmigaInput** | Library with drivers for joysticks and gamepads; the interface for game controllers on machines without a game port | [Driver Models](../14_driver_development/driver_models.md) |
| **AmiUpdate** | Program that updates single components between releases | [Versions](os_versions.md) |
| **Aperture** | The part of video memory that the CPU can reach through a window of the bus | [Framebuffers and VRAM](../06_graphics/framebuffers_and_vram.md) |
| **ATAPI** | Protocol that carries SCSI commands to optical drives over an ATA connection | [CD and Optical Drives](../09_devices/cd_and_optical.md) |
| **BAR** | Base Address Register: where a PCI card listens on the bus | [PCI Express](../01_hardware/pcie.md) |
| **Big-endian** | Most significant byte first. The CPU, structures and most Amiga files; PCI devices are little-endian | [PCI Express](../01_hardware/pcie.md#byte-order-at-each-border) |
| **BoardInfo** | Structure through which the graphics core, card driver and chip driver talk to each other | [Graphics Drivers](../06_graphics/graphics_drivers.md#boardinfo-the-real-interface) |
| **BOOPSI** | Object system of Intuition: classes, objects, methods. The base of ReAction and DataTypes | [BOOPSI on PowerPC](../08_gui/boopsi_on_ppc.md) |
| **Boot node** | Entry for a partition that can start the system, sorted by boot priority | [DOS Boot](../02_boot/dos_boot.md) |
| **BPTR** | Pointer from the time of BCPL: an address divided by 4. Locks and file handles are passed this way; treat it as an opaque value | [DOS Overview](../05_dos/dos_overview.md) |
| **Card driver, chip driver** | The two halves of a graphics driver: one finds the card on the bus, one knows the chip family | [Graphics Drivers](../06_graphics/graphics_drivers.md#the-parts) |
| **Chunky** | One value per pixel, side by side in memory. The opposite of *planar* | [Graphics Evolution](../06_graphics/graphics_evolution.md) |
| **Classic Amiga** | Amiga 1200, 3000 or 4000 with a PowerPC card, as opposed to a *native* machine that was designed for PowerPC | [Classic and Native](classic_and_native.md) |
| **Compositing** | Combining images with alpha, by the graphics chip if the driver supports it. Both a system feature for windows and a call, `CompositeTags()` | [Compositing](../06_graphics/compositing.md) |
| **Custom chips** | The graphics, sound and I/O chips of the Amiga. Only a Classic Amiga has them | [Classic and Native](classic_and_native.md) |
| **CyberGraphX** | Graphics system for cards on 3.x. On OS 4 a library for old programs | [Graphics Evolution](../06_graphics/graphics_evolution.md) |

## D to F

| Term | Meaning | More |
|---|---|---|
| **DAR** | Data Address Register: the address whose access caused a crash | [Crash Logs](../13_diagnostics/crash_logs.md) |
| **DataType** | Class that loads a file format by content, chosen by the system | [DataTypes](../11_libraries/datatypes.md) |
| **DBO** | Data buffer object: constants for a shader in Warp3D Nova | [Nova Shaders](../07_3d/nova_shaders_and_resources.md) |
| **DDC, EDID** | Two lines in the video cable, and the description that a monitor sends over them | [Displays and Modes](../06_graphics/displays_and_modes.md#the-monitor-ddc) |
| **Death message** | Message that DOS sends when a process has ended, with its return code | [Processes](../05_dos/processes.md) |
| **Decrementer** | CPU register that counts down and raises an exception at zero. Source of task switches and timer requests | [Interrupts and Timers](../01_hardware/interrupts_and_timers.md) |
| **Directory context** | Object that holds the state of a directory scan with `ExamineDir()` | [Examining Objects](../05_dos/examining_objects.md) |
| **diskcache.library** | Block cache between file system and device | [Block Storage](../09_devices/block_storage.md) |
| **Display ID** | 32-bit number of a screen mode. Do not store it as a constant | [Displays and Modes](../06_graphics/displays_and_modes.md) |
| **DMA** | Direct memory access: a device reads or writes memory without the processor | [Memory](../03_exec/memory.md#memory-for-devices) |
| **DosType** | 32-bit number that names a file system, such as 0x53465302 for `SFS\2` | [File System Catalog](../05_dos/filesystem_catalog.md) |
| **DSI** | Data Storage Interrupt: the exception after an access to an address that is not mapped or not allowed | [Crash Logs](../13_diagnostics/crash_logs.md) |
| **EA** | Effective address: the address that a program uses, before translation by the MMU | [PCI Express](../01_hardware/pcie.md#the-three-address-spaces) |
| **e5500** | Processor core of the X5000, 64-bit by design, used in 32-bit mode | [PowerPC](../01_hardware/powerpc_for_os4.md) |
| **E-clock** | Clock behind `ReadEClock()`. About 0.7 MHz on a 68k Amiga. On OS 4 the time base: 25 MHz on the X5000, 33.3 MHz on the Pegasos II, 1150 MHz on the Sam460ex, all emulated[^clock] | [timer.device](../09_devices/timer_device.md) |
| **EmuTrap** | The stub through which emulated 68k code enters a native function | [Petunia](../04_executables/petunia_68k.md#from-68k-to-native-the-emutrap) |
| **Endpoint** | Address inside a USB device that data goes to | [USB Stack](../09_devices/usb_stack.md) |
| **Enhancer Software** | Separately sold package of A-EON Technology, not a part of AmigaOS. Contains RadeonHD.chip, RadeonRX.chip, Warp3D Nova and ogles2.library, and replaces commands, classes and datatypes of the system | [Enhancer Software](../16_updates/enhancer_software.md) |
| **ExceptionContext** | Structure with the saved registers of interrupted code; an interrupt server gets a pointer to it | [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md#the-context) |
| **exec** | The kernel of AmigaOS: tasks, memory, messages, interrupts, libraries. In AmigaOS 4 it is *ExecSG* | [ExecSG Overview](../03_exec/execsg_overview.md) |
| **ExecSG** | "Second generation" exec: the kernel of AmigaOS 4 | [ExecSG Overview](../03_exec/execsg_overview.md) |
| **Extended memory object** | Memory without a fixed address, seen through a movable window; for more than the address space can hold | [Virtual Memory](../03_exec/virtual_memory_pager.md) |
| **FE** | Final Edition, the edition of 4.1 published in 2014 | [Versions](os_versions.md) |
| **FFS, SFS, JXFS, NGFS** | The file systems for hard disk partitions; which of them a system has depends on the disc | [File System Catalog](../05_dos/filesystem_catalog.md) |
| **FileSysBox** | Library that does the packet work for a file system. Its programming model comes from FUSE | [Handlers and File Systems](../05_dos/handlers_and_filesystems.md#filesysbox) |
| **Friend bitmap** | Bitmap given at allocation; the new one gets a compatible format and place | [Bitmaps and RastPorts](../06_graphics/bitmaps_and_rastports.md) |
| **Function driver (FD)** | USB driver for a kind of device, as opposed to the controller driver | [USB Stack](../09_devices/usb_stack.md#the-parts) |

## G to K

| Term | Meaning | More |
|---|---|---|
| **GART** | Table that lets a graphics chip read main memory through translated addresses | [Acceleration](../06_graphics/acceleration.md) |
| **GPT, MBR** | Partition tables of the PC world; the mounter reads both | [Disks and Partitions](../09_devices/disks_and_partitions.md) |
| **Grim Reaper** | The window that reports a crashed task and offers to continue, kill or debug | [Crash Logs](../13_diagnostics/crash_logs.md) |
| **Guru, alert** | Number of a system error. The crash report of a single task prints one too, as "Guru Meditation" | [Crash Logs](../13_diagnostics/crash_logs.md#step-2-what-happened) |
| **HAL** | Hardware abstraction layer: the part of the kernel that knows MMU, interrupt controller and serial port | [ExecSG Overview](../03_exec/execsg_overview.md) |
| **Handler** | Process that serves a device name such as `CON:` or a partition | [Handlers and File Systems](../05_dos/handlers_and_filesystems.md) |
| **HCD** | Host controller driver of the USB stack, file name `*.usbhcd` | [USB Stack](../09_devices/usb_stack.md#host-controllers) |
| **Hook** | Structure with a function pointer and data, for callbacks. Call it with `CallHookPkt()` | [utility.library](../11_libraries/utility_library.md) |
| **HUNK** | File format of 68k executables. Native programs use ELF | [ELF Executables](../04_executables/elf_executables.md) |
| **IDCMP** | Messages from Intuition to a window: clicks, keys, size changes | [Intuition](../08_gui/intuition_os4.md#new-and-extended-messages) |
| **Interface** | Table of function pointers with data, reference count and version, obtained from a library with `GetInterface()`. Most libraries call theirs `main` | [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md) |
| **Interrupt server** | Function in the chain of one interrupt number; returns whether the interrupt was its own | [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md#writing-an-interrupt-server) |
| **Intuition** | The library for screens, windows, menus and gadgets | [Intuition](../08_gui/intuition_os4.md) |
| **IORequest** | Message that asks a device for an operation | [Device Model](../09_devices/device_model.md) |
| **ISI** | Instruction Storage Interrupt: execution at an address that holds no executable code | [Crash Logs](../13_diagnostics/crash_logs.md) |
| **Item pool** | Allocator for many objects of one size | [Memory](../03_exec/memory.md#pools) |
| **Kernel debug output** | Text of kernel and drivers, sent to the serial port or a memory buffer | [Kernel Debug Output](../13_diagnostics/kernel_debug_output.md) |
| **Kicklayout** | Text file that lists the Kickstart modules to load | [Kicklayout and Loader](../02_boot/kicklayout_and_loader.md#the-kicklayout-file) |
| **Kickstart** | The kernel and the modules that the loader brings into memory. On OS 4 files on the disk, not a ROM | [From Power-On to Workbench](../02_boot/boot_overview.md) |

## L to P

| Term | Meaning | More |
|---|---|---|
| **`-lauto`** | Linker option that opens the usual libraries and interfaces at program start; for programs, not for libraries | [For 3.x Programmers](os4_for_3x_programmers.md#step-1-get-it-to-compile) |
| **Loader** | `Kickstart/loader`: relocates the modules and starts the kernel | [Kicklayout and Loader](../02_boot/kicklayout_and_loader.md#what-the-loader-does) |
| **LVO** | Library vector offset: the negative offset of a function in a 68k library. Native code does not use it | [Libraries and Interfaces](../03_exec/libraries_and_interfaces.md) |
| **`MEMF_SHARED`, `MEMF_PRIVATE`, `MEMF_EXECUTABLE`** | The three memory types of `AllocVecTags()` | [Memory](../03_exec/memory.md#three-types-two-heaps) |
| **MiniGL** | OpenGL 1.x subset on top of Warp3D | [MiniGL](../07_3d/minigl.md) |
| **MMU** | Memory Management Unit: the part of the processor that translates the addresses of programs into addresses of the hardware | [MMU](../17_powerpc/mmu.md) |
| **Mounter** | `mounter.library`: reads partition tables and creates the DOS devices | [Disks and Partitions](../09_devices/disks_and_partitions.md) |
| **MPIC** | Interrupt controller in the P5020 | [Interrupts and Timers](../01_hardware/interrupts_and_timers.md) |
| **Mutex** | Lock for one owner at a time, recursive by default, without shared access | [Synchronization](../03_exec/synchronization.md#mutex) |
| **newlib** | The C library of the system, `newlib.library`, and the default of the SDK compiler. Alternatives: clib2, clib4 | [ELF Executables](../04_executables/elf_executables.md) |
| **Nova** | Short for Warp3D Nova: 3D interface with shaders. Not an extension of Warp3D | [3D Overview](../07_3d/3d_overview.md) |
| **NSD** | New Style Device: standard by which a device reports its type and commands | [Device Model](../09_devices/device_model.md) |
| **Opaqueness** | Transparency value of a whole window, 0 to 255 | [Compositing](../06_graphics/compositing.md#controls) |
| **P5020** | System-on-chip of the X5000/20: two e5500 cores and controllers | [AmigaOne X5000](../01_hardware/amigaone_x5000.md) |
| **PA6T** | Processor of the AmigaOne X1000 | [Hardware Platforms](hardware_platforms.md) |
| **Packet** | Message to a file system or handler, with type, arguments and two results | [Handlers and File Systems](../05_dos/handlers_and_filesystems.md#way-1-packets) |
| **Pager** | Code that supplies the content of a page that is not in memory | [Virtual Memory](../03_exec/virtual_memory_pager.md) |
| **PAMU** | IOMMU of the P5020, which can limit the memory that a bus master reaches | [PCI Express](../01_hardware/pcie.md#direct-memory-access) |
| **Pen** | Number of a color, as opposed to the color itself | [Bitmaps and RastPorts](../06_graphics/bitmaps_and_rastports.md#pens-and-colors) |
| **Petunia** | The translating 68k emulator; a second one interprets | [Petunia](../04_executables/petunia_68k.md#two-emulators) |
| **PEX1, PEX2** | The two PCI Express controllers of the X5000 in use | [PCI Express](../01_hardware/pcie.md) |
| **Picasso96, P96** | Graphics system for cards on 3.x, and the origin of the OS 4 driver model. Its API is deprecated for new code | [Graphics Evolution](../06_graphics/graphics_evolution.md) |
| **PID** | Process identifier; unlike a pointer, it is safe to ask about after the process has ended | [Processes](../05_dos/processes.md) |
| **Planar** | One bit per pixel in each of several bitplanes | [Graphics Evolution](../06_graphics/graphics_evolution.md) |
| **Process** | Task with DOS context: current directory, streams, `IoErr()` | [Processes](../05_dos/processes.md#task-process-shell-process) |

## Q to S

| Term | Meaning | More |
|---|---|---|
| **Quantum** | Time after which a task of equal priority gets its turn: 50 ms on the X5000, the Pegasos II and Classic, 29 ms on the emulated Sam460ex[^clock] | [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md#the-quantum-is-50-ms) |
| **Quick I/O** | Device operation done inside the call, without a message | [Device Model](../09_devices/device_model.md) |
| **RadeonHD, RadeonRX, ATIRadeon** | Chip drivers for three generations of Radeon cards | [Graphics Drivers](../06_graphics/graphics_drivers.md#chip-drivers) |
| **RastPort** | Drawing state: bitmap, layer, pens, font, mode | [Bitmaps and RastPorts](../06_graphics/bitmaps_and_rastports.md#the-two-objects-bitmap-and-rastport) |
| **RDB** | Rigid Disk Block: the partition table of the Amiga, in blocks 0 to 15 | [Disks and Partitions](../09_devices/disks_and_partitions.md) |
| **ReAction** | The set of BOOPSI classes for forms: windows, layouts, gadgets | [ReAction Basics](../08_gui/reaction_basics.md) |
| **Resident module, RomTag** | Code or data that announces itself with a `struct Resident` and is started by priority | [Resident Modules](../02_boot/resident_modules.md) |
| **Roadshow** | The TCP/IP stack behind `bsdsocket.library` | [bsdsocket](../10_networking/bsdsocket.md) |
| **RTG** | Retargetable graphics: drawing through a driver, independent of the hardware | [Graphics Stack](../06_graphics/graphics_stack.md) |
| **SANA-II** | Driver standard for network cards | [SANA-II Drivers](../10_networking/sana2_drivers.md) |
| **Segment list** | What `LoadSeg()` returns. Its structure depends on the file type; ask `GetSegListInfoTags()` | [ELF Executables](../04_executables/elf_executables.md) |
| **Semaphore** | Lock with one owner or several readers | [Synchronization](../03_exec/synchronization.md#signalsemaphore) |
| **SetPatch** | Command early in the `Startup-Sequence` that installs corrections in the running system | [Memory](../03_exec/memory.md#the-old-calls) |
| **Shared object** | ELF file `*.so` linked at run time. Each program gets its own copy | [Shared Objects](../04_executables/shared_objects.md) |
| **Signal** | One of 32 bits per task, with which tasks wake each other | [Messages and Signals](../03_exec/messages_and_signals.md) |
| **Skip list, splay tree** | Two sorted containers of utility.library | [utility.library](../11_libraries/utility_library.md) |
| **Slab** | Batch of memory divided into slots of one size | [Memory](../03_exec/memory.md#from-request-to-address) |
| **Small data** | Data addressed relative to register `r13`, up to 64 KiB | [PowerPC ABI](../04_executables/ppc_abi.md) |
| **SoC** | System-on-chip: processor cores and device controllers in one chip, such as the P5020, the 440EP and the 460EX | [Hardware Platforms](hardware_platforms.md) |
| **Soft interrupt** | Function that runs after the interrupt servers and before tasks, started with `Cause()` | [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md#soft-interrupts) |
| **Soft link** | Directory entry with a path as its content | [Examining Objects](../05_dos/examining_objects.md#links) |
| **SPE** | Signal Processing Engine: unit of the e500v2 that calculates floating point in general registers | [PowerPC](../01_hardware/powerpc_for_os4.md) |
| **SPIR-V** | Binary intermediate format for shaders, the input of Nova | [Nova Shaders](../07_3d/nova_shaders_and_resources.md) |
| **Stub** | Function that exists but does not do its work, or a short piece of code that leads elsewhere | [API Coverage](../15_references/os3_api_coverage.md#declared-but-not-implemented) |
| **Surface** | Bitmap into which a window is drawn before the compositor shows it | [Compositing](../06_graphics/compositing.md) |

## T to Z

| Term | Meaning | More |
|---|---|---|
| **Tag list** | Array of `struct TagItem`, pairs of a name and a value, that ends with `TAG_DONE` | [utility.library](../11_libraries/utility_library.md) |
| **Task** | Unit of scheduling with a stack and signals, without DOS context | [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md#task-or-process) |
| **Time base** | 64-bit counter of the CPU. Its frequency depends on the machine, see *E-clock* | [Interrupts and Timers](../01_hardware/interrupts_and_timers.md) |
| **TLB** | Translation Lookaside Buffer: the cache of address translations in the CPU | [Virtual Memory](../03_exec/virtual_memory_pager.md) |
| **U-Boot** | Firmware of the X5000 and other boards | [Firmware and amigaboot](../02_boot/firmware_and_amigaboot.md) |
| **V50, V53.12** | Version of a library, with revision. "V54" says nothing about the release of the system | [Versions](os_versions.md) |
| **`VARARGS68K`** | Function attribute that places variable arguments side by side in memory, as tag lists need it | [PowerPC ABI](../04_executables/ppc_abi.md) |
| **VBO** | Vertex buffer object: vertices in memory of the graphics card | [Nova Shaders](../07_3d/nova_shaders_and_resources.md) |
| **Vector port** | Table of functions of a file system that DOS calls directly in the process of the caller; since dos 53.95 | [Handlers and File Systems](../05_dos/handlers_and_filesystems.md#way-2-vector-ports) |
| **Virtual IRQ** | Interrupt number as `AddIntServer()` takes it, as opposed to the source number of the controller | [Interrupts and Timers](../01_hardware/interrupts_and_timers.md) |
| **VRAM** | Video memory on the graphics card | [Framebuffers and VRAM](../06_graphics/framebuffers_and_vram.md) |
| **Warp3D** | The older 3D interface, for chips with fixed functions | [Warp3D](../07_3d/warp3d.md) |
| **Workbench** | The desktop of AmigaOS | [From Startup to Workbench](../02_boot/startup_to_workbench.md) |
| **X1000, X5000** | AmigaOne boards with PA6T and P5020 or P5040 | [Hardware Platforms](hardware_platforms.md) |
| **Xena, Xorro** | XMOS microcontroller on the X1000 and X5000, and the slot that belongs to it | [AmigaOne X5000](../01_hardware/amigaone_x5000.md) |

## False Friends

If you come from Linux, start with *library*, *shared object* and *shared memory*; if you come from 3.x, with *Kickstart ROM* and *chip memory*. *Nova* is in the list because its name suggests an upgrade of Warp3D, and it is a different interface.

| Word | Elsewhere | On AmigaOS 4 |
|---|---|---|
| **Kickstart ROM** | A chip (classic Amiga)[^elsewhere] | Files in `SYS:Kickstart` |
| **Library** | Code linked by name (Linux) | A module opened at run time, one copy for all programs, with interfaces |
| **Shared object** | One copy of code for all (Linux) | A copy for each program |
| **Shared memory** | Must be requested and mapped (Linux) | The normal case: all tasks use one address space |
| **Private memory** | Protected from others (Linux) | A statement of intent; the kernel does not enforce it, see [Memory](../03_exec/memory.md#why-private-memory-is-not-private)[^private] |
| **Chip memory** | Memory of the custom chips (3.x) | Real memory on a Classic Amiga; elsewhere accepted as a flag without a meaning |
| **Interface** | Network interface; abstract type | The function table of a library. Also a group of endpoints in USB, and a network interface in Roadshow |
| **Handler** | A signal or interrupt function | First of all a DOS process or its code; interrupt functions are called servers |
| **Exception** | CPU event; C++ `throw` | Both the CPU event and an exec mechanism, in which a signal calls a function of the task |
| **Device** | A file in `/dev` | An exec module that takes IORequests, or a DOS name with a colon. `ahi.device` is the first, `DH0:` the second |
| **Nova** | – | Warp3D Nova shares only the name with Warp3D |

## References

- The linked articles, which cite the sources of each statement; [Sources](../15_references/sources.md) says what each kind of source can prove
- The headers of the SDK for the names of structures and constants[^sdk]

## See Also

- [AmigaOS 4 for 3.x Programmers](os4_for_3x_programmers.md)
- [Sources](../15_references/sources.md)
- [Interface Catalog](../15_references/interface_catalog.md)

[^clock]: Read on the emulated machines, for the time slice also on an emulated Classic Amiga; the linked articles have the measurements.
[^private]: Read in the disassembly of exec 53.89. In 54.30 and 54.57 shared and private blocks still have the same access rights.
[^sdk]: `exec/interfaces.h`, `exec/exectags.h`, `exec/resident.h` and `utility/tagitem.h` of SDK 54.25.
[^elsewhere]: Classic Amiga: Amiga ROM Kernel Reference Manual, Libraries, [memory](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node0018.html) and [libraries in ROM](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node0012.html). Linux: manual pages [dlsym(3)](https://man7.org/linux/man-pages/man3/dlsym.3.html), [shm_overview(7)](https://man7.org/linux/man-pages/man7/shm_overview.7.html), [mmap(2)](https://man7.org/linux/man-pages/man2/mmap.2.html), [signal(7)](https://man7.org/linux/man-pages/man7/signal.7.html), [null(4)](https://man7.org/linux/man-pages/man4/null.4.html), [netdevice(7)](https://man7.org/linux/man-pages/man7/netdevice.7.html); kernel documentation of [interrupt handlers](https://docs.kernel.org/core-api/genericirq.html) and [CPU exceptions](https://docs.kernel.org/arch/x86/exception-tables.html); shared code in Ulrich Drepper, ["How To Write Shared Libraries"](https://www.akkadia.org/drepper/dsohowto.pdf). Languages: [exceptions in C++](https://eel.is/c++draft/except.pre), [interfaces in Java](https://docs.oracle.com/javase/specs/jls/se21/html/jls-9.html).
