# AmigaOS 4 from the Inside

Ask AmigaOS 4 for "any memory" with `MEMF_ANY`, as many an old Amiga program does, and you get nothing, with gigabytes free. Look for the Kickstart ROM of an AmigaOne and there is none: about fifty files are read from the hard disk and linked into one at every power-on. Change the bitmap of the screen behind the system's back, and nothing shows up, because each window now has a picture of its own and the graphics card puts them together.

AmigaOS 4 looks like the Amiga you know, down to the names of its functions. Behind the names, almost everything was built again for PowerPC. Most of what has been written about the Amiga describes the other system, the one on the 68k, and following it here leads to programs that compile, start and fail in puzzling ways.

These pages describe what is really there: how the machine boots, what the kernel does when you allocate a block or wait for a signal, how a pixel gets to the screen, how to write a library or a driver, and which bugs are not yours. They cover everything from a Classic Amiga with a PowerPC card to the AmigaOne X5000. The 68k system has its own base, [amiga-bootcamp](https://github.com/alfishe/amiga-bootcamp).

## Where to Start

- **You know AmigaOS 3.x** and want to know what still holds: [AmigaOS 4 for 3.x Programmers](00_overview/os4_for_3x_programmers.md), then the table of [old calls and new calls](15_references/api_selection.md).
- **You want to see a program run today**: set up the [toolchain](12_toolchain/README.md), then read how [libraries and interfaces](03_exec/libraries_and_interfaces.md) work, the one idea that every line of OS 4 code depends on.
- **You want to know how it all starts**: [From Power-On to Workbench](02_boot/boot_overview.md) follows the X5000 from the power button to Workbench.
- **You came for graphics**: [Graphics Evolution](06_graphics/graphics_evolution.md) goes from bitplanes to video memory, and the [3D overview](07_3d/3d_overview.md) tells you which of four 3D interfaces your card can use.
- **Your machine hangs**: [Known Defects](13_diagnostics/known_defects.md) lists what is broken in the system itself, so that you do not look for it in your program.
- **You write a driver**: [Driver Development](14_driver_development/README.md), with [caches and DMA](17_powerpc/caches_and_dma.md) next to it.
- **You are here for the history**: [how AmigaOS 4 came about](00_overview/history.md), contracts, lawsuits and all.

## How the Parts Fit Together

The numbers are the sections of this base:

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

| Article | What you find there |
|---|---|
| [AmigaOS 4 for 3.x Programmers](00_overview/os4_for_3x_programmers.md) | What breaks after your old program has compiled, and seven steps to repair it in a sensible order |
| [The Machines of AmigaOS 4](00_overview/hardware_platforms.md) | Every computer from the PowerPC cards of 1997 to the A1222, with its processor, its story and the first release that ran on it |
| [History of AmigaOS 4](00_overview/history.md) | How a contract of 2001 led to releases, lawsuits and a settlement in 2026, and which traces of it are still in the system |
| [Versions of AmigaOS 4](00_overview/os_versions.md) | How to find out what a system really contains, and which kernel, library and SDK versions belong to which release |
| [What Update 2 Changed](00_overview/update2_changes.md) | Which functions Update 2 added, which only stopped complaining, and which old defects it left in place |
| [Glossary](00_overview/glossary.md) | Short definitions of all terms, and the familiar words that mean something else here |
| [Classic and Native](00_overview/classic_and_native.md) | Where an Amiga with a PowerPC card and an X5000 really differ, and how one program file can serve both |

### 01 — [Hardware](01_hardware/README.md)

| Article | What you find there |
|---|---|
| [PowerPC for AmigaOS 4](01_hardware/powerpc_for_os4.md) | How one binary runs on every machine, and why the compiler option for your own CPU can give wrong numbers. |
| [AmigaOne X5000](01_hardware/amigaone_x5000.md) | What is on the board, which driver serves it, and which parts of the chip lie idle. |
| [Address Map of the X5000](01_hardware/address_map.md) | What a pointer from a crash log points to, and where each register block lies. |
| [PCI Express on the X5000](01_hardware/pcie.md) | Why one card register has three addresses, how to get the right one, and who swaps the bytes. |
| [Interrupts and Timers of the X5000](01_hardware/interrupts_and_timers.md) | How a device reaches your interrupt server, which number to use, and how one register keeps time for everybody. |
| [AmigaOS 4 on Classic PowerPC Cards](01_hardware/classic_powerpc.md) | How the 68k starts the PowerPC and is switched off, and why a Zorro memory board does not add free memory. |
| [Hardware Access on a Classic Amiga](01_hardware/classic_hardware_access.md) | How to reach Paula, Zorro boards and PCI cards under AmigaOS 4, which drivers are still 68k code, and what is slow. |

### 02 — [Boot Sequence](02_boot/README.md)

| Article | What you find there |
|---|---|
| [From Power-On to Workbench](02_boot/boot_overview.md) | The whole chain on one page, and how to tell from the serial log which program was running when it stopped. |
| [Firmware and amigaboot](02_boot/firmware_and_amigaboot.md) | Why AmigaOS is only a setting in the firmware, which variables decide, and how not to lose them. |
| [Kicklayout and Loader](02_boot/kicklayout_and_loader.md) | How fifty files become one Kickstart, how to add a second configuration, and how to translate a crash address. |
| [Kernel Cold Start](02_boot/kernel_coldstart.md) | How the kernel gets from no memory and no tasks to multitasking, and which memory it really protects. |
| [Resident Modules](02_boot/resident_modules.md) | All 87 Kickstart modules in start order, and the flags and priority that your own module needs. |
| [The DOS Boot](02_boot/dos_boot.md) | How a driver announces a disk, how `strap` picks one, and why a partition may be passed over. |
| [From Startup to Workbench](02_boot/startup_to_workbench.md) | What each command of the Startup-Sequence starts or waits for, and which step is guilty when the desktop stays away. |

### 03 — [Exec](03_exec/README.md)

| Article | What you find there |
|---|---|
| [ExecSG — What the Kernel Protects and What It Leaves Open](03_exec/execsg_overview.md) | Which of your bugs the MMU catches, whose task runs your callback, and what a crashed task leaves behind. |
| [Libraries and Interfaces — Why `OpenLibrary()` Is Not Enough](03_exec/libraries_and_interfaces.md) | How a native program gets from a library name to a callable function, and what goes wrong with interface names, versions and reference counts. |
| [Memory — Why `MEMF_ANY` Always Fails](03_exec/memory.md) | Which memory type to ask for, what the tags really do, when a pool pays off, and how to replace the old flags. |
| [Memory System Internals — How 64 Bytes Can Cost a Page](03_exec/memory_system_internals.md) | Follow an allocation down to the physical page, and learn why small blocks can be expensive and what happens when memory runs out. |
| [Virtual Memory and Pager — Pages, Windows and a Deadlock](03_exec/virtual_memory_pager.md) | Read a page table entry, use memory that has no address yet, and avoid provoking the hang that freezes a Shell start. |
| [Tasks and Scheduling — Who Runs, for How Long, on Which Stack](03_exec/tasks_and_scheduling.md) | Why a busy program can starve another, how large a stack must be, and how to end a worker task without a crash. |
| [System Processes — Who Runs, Who Started It, What Stops Without It](03_exec/system_processes.md) | Look up a task name from a crash log: who created it, what it waits for, and what stops when it hangs. |
| [Messages and Signals — Ports, Ownership and Lost Wake-Ups](03_exec/messages_and_signals.md) | Why a server sleeps with a message in its port, who owns a message when, and a server task that ends cleanly. |
| [Synchronization — Which Lock to Take and What It Costs](03_exec/synchronization.md) | Whom a mutex, a semaphore, `Forbid()` and `Disable()` hold up, and how to avoid losing a wake-up or a lock. |
| [Kernel Locks and Deadlocks — When `AvailMem()` Never Returns](03_exec/kernel_locks_and_deadlocks.md) | Two ways in which the kernel itself can hang your machine, how to recognize them, and what a program can do to avoid them. |
| [Interrupts and Exceptions — How Handlers Run and What They May Do](03_exec/interrupts_and_exceptions.md) | Write an interrupt server, a soft interrupt or a trap handler, and know what is forbidden inside and which kernels break it. |
| [ExecBase and Structures — Sizes, Offsets and Live Values](03_exec/execbase_and_structures.md) | Decode a crash log, a memory dump or a disassembly when all you have is an address and a few words of memory. |

### 04 — [Executables, Linking and 68k Code](04_executables/README.md)

| Article | What you find there |
|---|---|
| [ELF Executables](04_executables/elf_executables.md) | What happens between `LoadSeg()` and `main()`, why `strip -R` ruins a program, and what a seglist looks like now |
| [Shared Objects](04_executables/shared_objects.md) | Why a `.so` file is loaded once per program, how symbols are found, and when a library is the better choice |
| [PowerPC ABI](04_executables/ppc_abi.md) | Which register holds what in a call, a stack frame or a crash log, and how methods with variable arguments differ |
| [Writing a Library](04_executables/writing_a_library.md) | A complete library in one C file, with the build, a test of its whole life, and the mistakes that crash it |
| [68k Code and Petunia](04_executables/petunia_68k.md) | How 68k code runs inside the native system, how to call it from yours, and which old programs cannot work |

### 05 — [DOS](05_dos/README.md)

| Article | What you find there |
|---|---|
| [dos.library Overview](05_dos/dos_overview.md) | Which old calls return wrong answers, which function really runs, and how to replace a file without losing it. |
| [Examining Objects](05_dos/examining_objects.md) | How to scan directories, survive links that lead in circles, and hear about changes without polling. |
| [Processes](05_dos/processes.md) | How to start threads and programs, get their results, and end them without freezing the machine. |
| [Shell and Scripts](05_dos/shell_and_scripts.md) | How to write scripts that take arguments, notice errors and report them, with the traps of pipes and quoting. |
| [Inside dos.library](05_dos/dos_internals.md) | Why volumes appear late, programs take six seconds to close, and one stopped process can block all others. |
| [Handlers and File Systems](05_dos/handlers_and_filesystems.md) | How a name finds its file system, what a call costs, and how to write a DOS device in one program. |
| [File System Catalog](05_dos/filesystem_catalog.md) | What FFS, SFS, NGFS and FAT can hold, where they cut or fail, and which editions include them. |
| [NGFileSystem and Its Journal](05_dos/ngfs.md) | What NGFS writes and when, what a power cut leaves behind, and how to dismount without losing data. |

### 06 — [Graphics](06_graphics/README.md)

| Article | What you find there |
|---|---|
| [Graphics Evolution](06_graphics/graphics_evolution.md) | How bitplanes in chip RAM became surfaces in video memory, and what programs and drivers had to unlearn at each step |
| [Graphics Stack](06_graphics/graphics_stack.md) | Which library, driver and task a drawing call passes through, and why reading the screen afterwards returns the old picture |
| [Bitmaps and RastPorts](06_graphics/bitmaps_and_rastports.md) | Why a cleared bitmap is gray, how pens and true colors get along, and how to draw off-screen without leaving the bitmap |
| [Displays and Modes](06_graphics/displays_and_modes.md) | How to find a mode and open a screen that really has the size and depth you asked for |
| [Framebuffers and VRAM](06_graphics/framebuffers_and_vram.md) | Where a bitmap is stored, when it moves, what a lock does, and why reading video memory is so slow |
| [Acceleration](06_graphics/acceleration.md) | Which calls run on the graphics chip and which on the CPU, and how to stay on the fast path |
| [Compositing](06_graphics/compositing.md) | How windows get transparent, how to use `CompositeTags()`, and why its result turns dark when you blend it twice |
| [Graphics Drivers](06_graphics/graphics_drivers.md) | How card and chip driver share the work, and the undocumented function table through which the system calls them |
| [RadeonHD and RadeonRX](06_graphics/radeon_hd_and_rx_drivers.md) | How the drivers of current cards work inside, what each does when the GPU hangs, and how to read its serial log |
| [Window to Screen](06_graphics/window_to_screen.md) | Why a window on a 60 Hz display shows 30 pictures per second, and how half-drawn frames become visible |

### 07 — [3D Graphics](07_3d/README.md)

| Article | What you find there |
|---|---|
| [3D Graphics Overview](07_3d/3d_overview.md) | Which API runs on which card, how to choose one, and a program that asks the machine at run time. |
| [Warp3D](07_3d/warp3d.md) | How to draw with the older cards, why the hardware lock can freeze the system, and which driver bugs to avoid. |
| [MiniGL](07_3d/minigl.md) | How to port an OpenGL 1.x program, which functions are declared but missing, and where colors go wrong. |
| [Warp3D Nova](07_3d/warp3d_nova.md) | How contexts, state objects and submissions work together, and when you must wait for the GPU. |
| [Nova Shaders and Resources](07_3d/nova_shaders_and_resources.md) | How to get from GLSL source to a textured quad, one resource after the other, with complete code. |
| [OpenGL ES 2](07_3d/opengl_es2.md) | How to create a context without EGL, port existing ES 2 code, and avoid the hidden costs of the wrapper. |

### 08 — [User Interface](08_gui/README.md)

| Article | What you find there |
|---|---|
| [Intuition in AmigaOS 4 — A Window You Can Change While It Is Open](08_gui/intuition_os4.md) | Change an open window, read the mouse wheel, share one port between windows, and avoid a call that kills input for everybody. |
| [ReAction Basics — Windows and Forms Without Coordinates](08_gui/reaction_basics.md) | Build a form that follows the font and the window size, up to a complete program with a list and an iconify button. |
| [ReAction Class Catalog — Which Class Draws What](08_gui/reaction_class_catalog.md) | Find the ready-made class for a job, its main attributes, and the names in the SDK that your system does not have yet. |
| [BOOPSI on PowerPC — Your Gadget Runs in Another Task](08_gui/boopsi_on_ppc.md) | Write a gadget class of your own, and know which of its methods run in the task of input.device, where waiting is forbidden. |
| [application.library — Programs That Can Be Asked to Quit](08_gui/application_library.md) | Let a program run once only, quit when asked, keep its preferences as XML, show notifications and hold back the screen blanker. |
| [Menus, Requesters and Icons — Old Calls and New Objects](08_gui/menus_requesters_icons.md) | Menus whose items keep their identity when you move them, context menus, requesters that stay visible, and why PNG icons do not load. |
| [The Input Path — Why Ctrl-Amiga-Amiga Can Be Dead](08_gui/input_path.md) | Follow a key from the USB report to your window, see where it can get stuck, and tell a dead kernel from a waiting task. |

### 09 — [Devices](09_devices/README.md)

| Article | What you find there |
|---|---|
| [The Device Model — Who Owns a Request After `AbortIO()`](09_devices/device_model.md) | Send commands to any device, wait for them with a time limit, and know when the buffer is yours again. |
| [timer.device — Waiting and Measuring Time](09_devices/timer_device.md) | Choose the right way to wait or measure time, and build a periodic beat that does not drift. |
| [Block Storage — From `Read()` to the Disk](09_devices/block_storage.md) | Follow a read from your program to the disk, and learn which sizes, alignments and commands to use. |
| [Disks and Partitions — How Disks Become Volumes, and the 2 TiB Limit](09_devices/disks_and_partitions.md) | Understand how a plugged-in disk gets its volumes and names, and why space above 2 TiB is dangerous. |
| [CD and Optical Drives — Why `CD1:` Becomes `CD2:`](09_devices/cd_and_optical.md) | See why a disc changes its DOS name, how audio tracks become files, and what makes a disc bootable. |
| [The USB Stack — How Drivers Are Found, Started and Replaced](09_devices/usb_stack.md) | Learn how the stack finds and starts drivers, and list everything on the bus from your own program. |
| [Sound — How AHI Plays, Mixes and Shares the Card](09_devices/ahi_audio.md) | Play a gapless stream or notes with exact timing, and find out why the sound card may be busy. |
| [AmigaInput — Finding a Joystick That Is Really There](09_devices/amigainput.md) | Read joysticks and gamepads without falling for absent devices, wrong offsets or mixed modes. |

### 10 — [Networking](10_networking/README.md)

| Article | What you find there |
|---|---|
| [bsdsocket.library — Your Sockets Belong to a Library Base](10_networking/bsdsocket.md) | How to wait for sockets and signals together, hand a connection to another process, and avoid functions that report success and do nothing. |
| [SANA-II Network Drivers — The Request Comes Before the Data](10_networking/sana2_drivers.md) | How a driver receives packets nobody asked for, what the stack sends it, and a complete driver to start from. |

### 11 — [Libraries](11_libraries/README.md)

| Article | What you find there |
|---|---|
| [utility.library — Tags, Hooks, Strings and Sorted Containers](11_libraries/utility_library.md) | How to format, cut, compare and sort text in code that has no C library, and where the results surprise. |
| [DataTypes — Loading Pictures and Sounds, Writing a Class](11_libraries/datatypes.md) | How to load any picture without losing its transparency, get at sound samples, and write a decoder class. |
| [Locale and Character Sets — Catalogs, 8-Bit Text and UTF-8](11_libraries/locale_and_charsets.md) | How to translate a program, exchange UTF-8 with the world, and avoid the catalog request that crashes. |
| [Scripting — ARexx Ports and Python](11_libraries/scripting_arexx_python.md) | How to give a program an ARexx port and control others from ARexx or Python, with the parts that fail. |

### 12 — [Toolchain](12_toolchain/README.md)

| Article | What you find there |
|---|---|
| [Cross Compiling](12_toolchain/cross_compiling.md) | From an empty directory to a program that ran in a guest, and the options that compile but do not work |
| [C Runtimes](12_toolchain/c_runtimes.md) | Whether to take newlib, clib2 or clib4, and why one call to a young function stops your program from starting |
| [Building Projects](12_toolchain/building_projects.md) | A makefile that turns a program into a release: version string, stack, icon, archive, and a check for old systems |
| [Debugging Programs](12_toolchain/debugging_programs.md) | How to catch overflows, freed memory and undefined behavior at the faulty line, without Valgrind and with a gdb that barely works |
| [What Is in the SDK](12_toolchain/sdk_layout.md) | Where to find a header, tool or autodoc, which of two files with one name wins, and what each SDK changed |

### 13 — [Diagnostics and Reverse Engineering](13_diagnostics/README.md)

| Article | What you find there |
|---|---|
| [Reading Crash Logs](13_diagnostics/crash_logs.md) | How to turn the addresses of a crash report into a source line, and which statements of the report are wrong |
| [Diagnosing Hangs](13_diagnostics/diagnosing_hangs.md) | A small heartbeat program and a decision tree that tell you which part of a frozen system is still alive |
| [Kernel Debug Output](13_diagnostics/kernel_debug_output.md) | How to read the log that every system keeps, get more into it, and print to it from your own code |
| [Known Defects](13_diagnostics/known_defects.md) | 38 faults of the system itself, how to recognize each of them, and how to work around it |
| [Looking Inside a Running System](13_diagnostics/live_inspection.md) | How to list tasks, read stacks and set breakpoints in an emulated machine that no longer answers |
| [Reverse Engineering ELF Files](13_diagnostics/reverse_engineering_elf.md) | How to give names to the anonymous calls in a stripped program, library or Kickstart module |

### 14 — [Driver Development](14_driver_development/README.md)

| Article | What you find there |
|---|---|
| [Driver Models — Which Kind of Module Your Hardware Needs](14_driver_development/driver_models.md) | Find out which kind of module your hardware needs, who loads it, and what it may use at that time. |
| [PCI Drivers — From Finding the Card to a Clean Shutdown](14_driver_development/pci_drivers.md) | Find and claim a card, reach its registers, share its interrupt and move data by DMA without corrupting memory. |
| [Exec Device Skeleton — How to Queue, Abort and Unload](14_driver_development/exec_device_skeleton.md) | Build a native device that queues, aborts and unloads safely, and test it with a program that provokes the races. |
| [Writing an AHI Audio Driver — First Without a Sound Card](14_driver_development/audio_drivers.md) | Get a sound driver running without hardware, then replace the simulated chip with a real card. |
| [Writing a USB Function Driver — One C File Instead of the SDK Template](14_driver_development/usb_function_driver.md) | Write a driver that starts when its USB device is plugged in and leaves when it is pulled out. |

### 15 — [References](15_references/README.md)

| Article | What you find there |
|---|---|
| [Which Call to Use](15_references/api_selection.md) | The modern replacement for each old call, library by library, with the version it needs and the new calls to avoid |
| [AmigaOS 3.x API Coverage](15_references/os3_api_coverage.md) | What is missing, renamed or deprecated against 3.1 and 3.2, and which functions kept their name but changed their behavior |
| [Interface Catalog](15_references/interface_catalog.md) | All libraries of a running system with their interfaces, and the methods that the SDK promises but the system does not have |
| [Module Versions](15_references/module_versions.md) | Version, date and size of each system file on the X5000 measured here, to compare with your own installation |
| [Sources](15_references/sources.md) | Which source to ask for what, the errors each is known for, and who wins when two disagree |

### 16 — [Updates and Releases](16_updates/README.md)

| Article | What you find there |
|---|---|
| [Release Matrix — Which AmigaOS 4 Is This?](16_updates/release_matrix.md) | Name a release from three version numbers, see what an update requires, and look up some fifty modules in every package. |
| [Regressions — Did the Update Break It?](16_updates/regressions.md) | Follow each known defect through three updates and learn which new behavior is an error and which only looks like one. |
| [Final Edition Update 3 — What You Get and What the Log Says](16_updates/update3.md) | What to check before installing the newest update, what can break your program, and every module it replaces. |
| [Final Edition and FE Update 1 — What Each Disc and Archive Contains](16_updates/final_edition_and_update1.md) | Why the same release name covers different C libraries and USB stacks, and what the installer can leave undone. |
| [From 4.0 to 4.1 Update 6 — What the Read-Me Files Left Out](16_updates/os40_to_update6.md) | How memory stayed locked for years, and which silent changes in exec and DOS still matter to your code. |
| [Kernel and DOS History — Which Version Fixed What](16_updates/kernel_dos_history.md) | From which version a function really works, which kernel to avoid, and what is still broken in the newest one. |
| [Graphics and GUI History — Which Release Brought What](16_updates/graphics_gui_history.md) | When copies use DMA and when the CPU takes over, and how to test for new window and gadget features. |
| [Drivers and Network History — What Works Since When](16_updates/drivers_network_history.md) | What became of USB sound, large disks and name lookup, and why an icon can stop the USB stack. |
| [Enhancer Software — Third-Party Files on Your System Disk](16_updates/enhancer_software.md) | Tell third-party files from system files, and repair what breaks when both are installed over each other. |

### 17 — [PowerPC](17_powerpc/README.md)

| Article | What you find there |
|---|---|
| [Instruction Set — Reading Disassembly, Writing Inline Assembly](17_powerpc/instruction_set.md) | How to read a disassembled kernel function line by line, and how to write inline assembly that GCC cannot misunderstand. |
| [Cores Compared — Pipelines, Latencies, Caches and Kernels](17_powerpc/cores_compared.md) | What an addition, a cache miss or a wrong branch costs on each core that runs OS 4, and which kernel serves it. |
| [Exceptions and Privilege — What Happens Between a Crash and Its Report](17_powerpc/exceptions_and_privilege.md) | What the numbers in a crash report mean, and how a program gets into supervisor mode by failing on purpose. |
| [Memory Management Unit — How an Address Finds Its Page](17_powerpc/mmu.md) | Why code in ordinary heap memory cannot run, and who finds the page of an address on each kind of machine. |
| [Memory Order and Atomic Operations — Shared Counters, Barriers, Device Registers](17_powerpc/memory_model_and_atomics.md) | Which barrier a driver needs, how to count safely from two tasks, and why `Forbid()` orders nothing. |
| [Caches and DMA — Generated Code and Buffers for Devices](17_powerpc/caches_and_dma.md) | How to run generated code and share buffers with a device without losing data, on every machine. |
| [Floating Point and Vectors — FPU, AltiVec and SPE on Every Machine](17_powerpc/floating_point_and_vectors.md) | What the FPU, AltiVec and the A1222 do to your results, and how to choose the right code at run time. |
| [Performance — Measuring, Compiler Options, Loops and Memory](17_powerpc/performance.md) | How to measure a loop on real hardware, find what it waits for, and pick compiler options that help. |

<!-- kb-index:end -->

## Can You Rely on It?

Statements come from the SDK, from disassembled system files and from experiments on running systems; the footnotes of each article say which. All experiments ran [in emulators](15_references/README.md#the-test-systems), so nothing here tells you how fast a real machine is. Where we do not know something, the text says so. Every complete C example compiles against SDK 54.25.

If you find an error, or want to add something, [AGENTS.md](AGENTS.md) has the rules for articles.

## License

[Creative Commons Attribution-ShareAlike 4.0](LICENSE). AmigaOS, its SDK and its documentation belong to their owners; this repository contains none of their binaries.
