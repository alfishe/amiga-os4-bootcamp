# Coverage Plan

> The only place for planning state. Standards and gates: [AGENTS.md](AGENTS.md).

Status: ⬜ planned · ✏️ written, gates pass · ✅ independently reviewed, findings fixed

Order of work. Priority is the machine from the inside: boot, kernel, drivers by device class, disks and optical media, graphics and video memory, 3D, sound, and how complete the APIs are against 3.x.

| Wave | Articles |
|---|---|
| 1 | 02 all; 03 first five; 04 all; 07 all |
| 2 | 06 evolution, stack, framebuffers, acceleration, compositing, drivers; 09 device model, block storage, partitions, optical, USB, AHI; 05 handlers, file system catalog; 14 driver models, PCI, device skeleton, USB, audio; 01 PCIe; 15 3.x coverage; 00 guide for 3.x programmers |
| 3 | rest of 03, 05, 06, 09, 14; 01; 10 |
| 4 | 00, 08, 11, 12, 13, 15 |
| 5 | system internals on Update 2 (exec 54.30): kernel locks, memory system, processes, DOS and NGFS internals, input path, frame path, modern Radeon drivers, startup, stability |
| 6 | 16: every OS 4 release and update from 4.0 to 4.1 FE Update 3, compared module by module; changes, fixes and regressions by subsystem |
| 7 | 17: the PowerPC architecture and the cores of OS 4 machines; AmigaOS 4 on Classic Amigas against machines designed for PowerPC |

---

## 00 — Overview

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `00_overview/history.md` | history | Origin, owners, releases 4.0 to 4.1 FE updates, dated and sourced | web; kernel copyright lines |
| ✅ | `00_overview/os_versions.md` | reference | Version matrix: release, exec/dos/graphics versions, features that arrived | web; SDK `V5x` marks in headers and autodocs |
| ✅ | `00_overview/hardware_platforms.md` | history | AmigaOne, Pegasos II, Sam, X1000, X5000, A1222, Classic PPC: CPU, chipset, limits | web; `exec/exectags.h` CPU and machine enums |
| ✅ | `00_overview/os4_for_3x_programmers.md` | guide | What breaks and what replaces it: a porting map from 3.x to 4.x | `exec.doc`, `dos.doc`, `dos.obsolete.doc` |
| ✅ | `00_overview/glossary.md` | reference | Terms and abbreviations | all sections |
| ✅ | `00_overview/update2_changes.md` | reference | What changed inside the system between Final Edition Update 1 (exec 53.89) and Update 2 (exec 54.30): modules, interfaces, methods, processes, defaults | module versions and vector tables of both systems; release notes; Live on both |
| ✅ | `00_overview/classic_and_native.md` | reference | AmigaOS 4 on Classic Amigas and on machines designed for PowerPC, subsystem by subsystem: the same, different, missing, and what follows for a program | discs and updates for Classic, Sam460ex, Pegasos II, X5000; SDK |
| ✅ | `00_overview/os4_for_posix_programmers.md` | guide | Entry for a C programmer from Linux or another POSIX system: process, thread, signal, file descriptor, path, shared library, `mmap()`, `fork()`, `select()`, permissions and packages mapped to what AmigaOS 4 has instead, each with the article that explains it; what has no counterpart; volumes and assigns; first steps in Shell and Workbench, return codes; a program that waits, answers Ctrl-C and cleans up | SDK headers and autodocs, toolchain image, logs; written after the reader review |

## 01 — Hardware

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `01_hardware/x5000/amigaone_x5000.md` | machine | P5020 board block diagram, buses | x5000-emu `x5000-peripherals.md`, `x5000-machine.md` |
| ✅ | `01_hardware/x5000/address_map.md` | reference | Effective and physical address map at boot and at run time | x5000-emu `os4-boot-chain.md` §2, `os4-internals.md` §2; Live |
| ✅ | `01_hardware/x5000/pcie.md` | machine | Three address spaces, configuration access, BAR mapping, endian borders | x5000-emu `os4-pcie.md`; `expansion.doc` |
| ✏️ | `01_hardware/x5000/sata.md` | machine | The two Freescale SATA controllers: ports, command slots, registers, link set-up | P5020RM ch. 21; Linux `sata_fsl.c`; board manual; x5000-emu `x5000-peripherals.md` §9 |
| ✏️ | `01_hardware/x5000/xena_and_xorro.md` | machine | XMOS coprocessor, mailbox and CPLD registers, loading, Xorro slot | Cyrus Plus Technical Reference Manual 1.1.1; XMOS X8006; kernel 54.57 |
| ✅ | `01_hardware/x5000/interrupts_and_timers.md` | machine | MPIC, vector numbers, decrementer, time base | x5000-emu `x5000-peripherals.md` §2; `interrupts.h` |
| ✅ | `01_hardware/classic/classic_powerpc.md` | machine | OS 4 on BlizzardPPC and CyberStormPPC: two processors, memory classes and Zorro memory, board registers, address map | Classic discs 52.21, 53.46, 53.71; Classic kernels; Kicklayouts |
| ✅ | `01_hardware/x1000/amigaone_x1000.md` | machine | PA6T-1682M board ("Nemo"): block diagram at bus level, bridges, slots, Xena/XMOS, CFE hand-over | Linux PA Semi and Nemo sources and device tree; A-EON and Varisys documents; PA6T documents; wiki.amigaos.net; kernel and driver files of the X1000 packages |
| ✅ | `01_hardware/sam460ex/sam460ex.md` | machine | AMCC 460EX board: block diagram at bus level, PLB/OPB/EBC, PCI and PCIe, SATA, USB, SM502 | ACube manual; AMCC 460EX manual; Linux canyonlands and QEMU sam460ex sources; emulated Sam460ex; Sam460 Kickstart files |
| ✅ | `01_hardware/pegasos2/pegasos2.md` | machine | Pegasos II: Marvell MV64361 system controller and VIA VT8231 south bridge, CPU cards, PCI and AGP | bPlan documents and Open Firmware device tree; Linux chrp and QEMU pegasos2 sources; emulated Pegasos II; Pegasos Kickstart files |

## 02 — Boot Sequence

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `02_boot/boot_overview.md` | concept | The whole chain on one page: stages, who loads whom, time line, comparison with 3.x | x5000-emu `os4-boot-chain.md` §1; Live log |
| ✅ | `02_boot/firmware_and_amigaboot.md` | concept | U-Boot, boot card, environment variables, amigaboot, the contract with the loader | x5000-emu `x5000-boot-sd.md`, `os4-boot-chain.md` §3–4; `bootmenu.doc` |
| ✅ | `02_boot/kicklayout_and_loader.md` | concept | Kicklayout format, module linking, relocation, memory layout, hand-over | x5000-emu `os4-boot-chain.md` §4–5 |
| ✅ | `02_boot/kernel_coldstart.md` | concept | `HAL_start`, MMU set-up, memory systems, first tasks | x5000-emu `os4-boot-chain.md` §6; Live log |
| ✅ | `02_boot/resident_modules.md` | reference | Every resident of a running system in start order: priority, flags, role | Live probe; `exec/resident.h`; x5000-emu §7–8 |
| ✅ | `02_boot/dos_boot.md` | concept | diskboot, mounter, strap, boot device choice, Startup-Sequence, Workbench | x5000-emu §7–8; `S:Startup-Sequence`; Live log |
| ✅ | `02_boot/startup_to_workbench.md` | concept | From the first Shell to a usable desktop: startup scripts, assigns, SetPatch, IPrefs, network, Workbench, WBStartup; who starts what and in which order | startup scripts and serial log of Update 2; Live |
| ✅ | `02_boot/boot_by_machine.md` | concept | How the boot differs between Classic with BlizzardPPC or CyberStormPPC, Sam440 and Sam460, AmigaOne X1000, X5000, A1222, the first AmigaOnes and Pegasos II: firmware, loader, Kickstart source, variables, console; where the paths join | Articles of 02 and 01; logs of the emulated Classic, Pegasos II and Sam460; firmware manuals of the makers; wiki.amigaos.net |
| ✅ | `02_boot/loader_contract.md` | reference | Reference for the three hand-overs of the X5000 boot, offset by offset: the block and the `UBootAPI` table between U-Boot and amigaboot, the file list, boot information block and required processor state at the entry of the loader, the registers at `HAL_start`, `HAL_BootArea` and one module table entry; the emulator's direct boot as the smallest working case; what stand-in loaders show for Pegasos II and AmigaOne | SDK headers and autodocs, toolchain image, logs; written after the reader review |
| ✅ | `02_boot/classic_start_and_memory.md` | concept | How AmigaOS 4 starts on a Classic Amiga and what it does with the memory: hand-over from the 68k, what the kernel finds at its entry, memory classes, Zorro memory as swap, `NORAMPAGER`, which memory option to use | as `01_hardware/classic/classic_powerpc.md`, from which it was separated |
| ✅ | `02_boot/what_the_system_needs.md` | concept | What must answer for an X5000 to reach the Workbench: where the boot touches hardware first, the hard requirements with the bits that must clear by themselves, what may be missing and what each absence costs (SD card, clock chip, SATA, USB, Ethernet), register-level additions of the kernels 54.30 and 54.57, one table of all differences between the emulated and the real e5500 with links, and what is known for the other boards | SDK headers and autodocs, toolchain image, logs; written after the reader review |

## 03 — Exec

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `03_exec/execsg_overview.md` | concept | What ExecSG is, layers, HAL, what is protected and what is not | `exec.doc`; x5000-emu `os4-internals.md`; Live |
| ✅ | `03_exec/libraries_and_interfaces.md` | concept | ExtendedLibrary, InterfaceData, `GetInterface()`, versions, SetMethod, 68k cross-calls | `exec/interfaces.h`, `exec/libraries.h`; Live interface list |
| ✅ | `03_exec/memory.md` | concept | `AllocVecTagList()`, memory types, locking, pools, slab caches, MEMF_CHIP | `exec.doc`, `exec/memory.h`; Live allocation tests |
| ✅ | `03_exec/virtual_memory_pager.md` | concept | Page table, memory attributes, extended memory objects, paging, the known deadlock | `exec.doc`, `exec/extmem.h`; x5000-emu `os4-internals.md`, `os4-pager-deadlock.md` |
| ✅ | `03_exec/tasks_and_scheduling.md` | concept | Task, ETask, priorities, quantum, stack, CreateTaskTags; live task list | `exec/tasks.h`, `exec.doc`; Live |
| ✅ | `03_exec/messages_and_signals.md` | concept | Signals, ports, AllocSysObject, ownership of messages | `exec.doc`, `exec/ports.h` |
| ✅ | `03_exec/synchronization.md` | concept | Mutex, SignalSemaphore, Forbid, Disable: cost, rules, lock order | `exec.doc`, `exec/semaphores.h`; Live timing; x5000-emu |
| ✅ | `03_exec/interrupts_and_exceptions.md` | concept | Interrupt servers, soft interrupts, traps, exception context | `exec/interrupts.h`, `exec/tasks.h`, `exec.doc` |
| ✅ | `03_exec/execbase_and_structures.md` | reference | Offsets of ExecBase, Task, Library, InterfaceData, Resident, with live values | `exec/*.h`; Live |
| ✅ | `03_exec/kernel_locks_and_deadlocks.md` | concept | The locks inside the kernel, their order, the pager deadlock and the alert under a lock in 53.89 and 54.30: mechanism, how a hang looks from outside, how the fix works | x5000-emu `os4-pager-deadlock.md`, `os4-defects.md`; disassembly; Live |
| ✅ | `03_exec/memory_system_internals.md` | concept | Below AllocVecTagList: slab caches, VM areas, resource map, page allocator, free lists, what an allocation really does | x5000-emu `os4-internals.md`; `exec.doc`; disassembly; Live |
| ✅ | `03_exec/system_processes.md` | reference | Every task and process of a running system: who creates it, priority, what it waits for, what happens if it dies | Live task lists of both systems; serial log; module strings |
| ✅ | `03_exec/lists_and_nodes.md` | concept | Exec lists for the application programmer: `struct Node` and `struct List` field by field, why the list header is two overlapping nodes, initializing, adding, sorting with `Enqueue()`, walking with `GetHead()` and `GetSucc()`, the loop that removes safely, a complete sorted list, typical errors | SDK headers and autodocs, toolchain image, logs; written after the reader review |
| ✅ | `03_exec/patching_system_functions.md` | guide | For patch authors: what OS 4 offers in place of a 3.x `SetFunction()` patch, by purpose; `SetMethod()` with prototype, rules for the replacement function, why removal is the hard part, a complete patch that counts calls and removes itself, whether 68k callers pass through an interface patch | SDK headers and autodocs, toolchain image, logs; written after the reader review |
| ✅ | `03_exec/worker_process.md` | guide | The two-task example as a process: a child process that creates its own port, the start handshake that tells the parent its address, jobs and a quit message, the death message of dos.library as the only exit of the parent's loop, shared memory for everything that crosses, complete program | SDK headers and autodocs, toolchain image, logs; written after the reader review |

## 04 — Executables, Linking and 68k Code

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `04_executables/elf_executables.md` | concept | What an OS 4 ELF file looks like, how it is loaded and relocated, HUNK and script loading | `elf.doc`, `hunk.doc`, `dos.doc`; a compiled binary; Live |
| ✅ | `04_executables/shared_objects.md` | concept | `.so` files, `SObjs:`, `dlopen()`, elf.library, why they differ from libraries | `elf.doc`; newlib docs; Live |
| ✅ | `04_executables/ppc_abi.md` | reference | Registers, stack frame, varargs, `VARARGS68K`, small data, base-relative code | compiler output; `amiga_compiler.h`; SVR4 PPC ABI |
| ✅ | `04_executables/writing_a_library.md` | guide | A complete library with manager and main interface, IDL, init tags | `exec.doc/CreateLibrary`; `Tools/IDLTool`; compiler |
| ✅ | `04_executables/petunia_68k.md` | concept | 68k emulation, `EmulateTags()`, stubs, what cannot work | `exec.doc`, `exec/emulation.h`; Live |
| ✅ | `04_executables/library_68k_jump_table.md` | guide | Keeping the 68k jump table of a ported library: the table format of `CLT_Vector68K`, EmuTrap records and stubs in C that read `d0`, `a0` and `a6`, old offsets, `CLT_Legacy` and `CLT_NoLegacyIFace`, the complete `kbdemo.library` with two 68k functions, a test through `EmulateTags()`, devices, FDTrans | SDK headers and autodocs, toolchain image, logs; written after the reader review |
| ✅ | `04_executables/program_start.md` | concept | The start of a program from end to end: a Shell command in the Shell's own process, `Run` and `SystemTags()` with a new process, the Workbench start with its message, what a 68k start adds; for each of eight stations the process that runs it, the helpers it needs (`ramlib`, the disk driver task), the lock it takes, and what a start that blocks there looks like; a program that reports how it was started | SDK headers and autodocs, toolchain image, logs; written after the reader review |

## 05 — DOS

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `05_dos/dos_overview.md` | concept | What changed since 3.x: objects, tags, errors, large files, obsolete calls | `dos.doc`, `dos.obsolete.doc`; `dos_sdk 54` |
| ✅ | `05_dos/examining_objects.md` | concept | `ExamineObjectTags()`, `ObtainDirContext()`, links, path handling | `dos.doc`; Live run |
| ✅ | `05_dos/file_notification.md` | concept | `StartNotify()`, the three methods, triggers, `NotifyVar()` | `dos.doc`, `dos/notify.h`; Live run |
| ✅ | `05_dos/processes.md` | concept | `CreateNewProcTags()`, child processes, NP_ tags, death messages, launching programs | `dos.doc`, `dos/dostags.h`; Live run |
| ✅ | `05_dos/handlers_and_filesystems.md` | concept | Packets versus vector ports, DosList, FileSysBox | `filesysbox.doc`, `dos/filehandler.h`, `dos.dospackets.doc` |
| ✅ | `05_dos/filesystem_catalog.md` | reference | FFS2, SFS, NGFS, CDFS, NTFS, RAM, special handlers: limits and module versions | Live module list; x5000-emu; web |
| ✅ | `05_dos/shell_and_scripts.md` | guide | OS 4 shell features, startup files, new commands | `shell.doc`, guest documentation; Live run |
| ✅ | `05_dos/dos_internals.md` | concept | Inside dos.library: helper processes, vector ports against packets, lock handler, notification, death messages, asynchronous I/O of V54 | `dos.doc`; disassembly; Live on both versions |
| ✅ | `05_dos/ngfs.md` | concept | NGFileSystem from the inside: on-disk layout, journal, bitmap, limits, behavior after a crash | x5000-emu NGFS format notes; handler strings; Live |
| ✅ | `05_dos/starting_programs.md` | guide | `SystemTags()`: the plain call and its three results, synchronous against background with stream ownership, capturing the output of a command in a file or through `PIPE:`, stopping a command by PID, `ReadArgs()` templates and the type of each result slot, return codes | SDK headers and autodocs, toolchain image, logs; written after the reader review |

## 06 — Graphics

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `06_graphics/graphics_stack.md` | concept | From an application call to a register write: libraries, cards, chips | x5000-emu `graphics-drivers.md`, `radeon.md`; Live library list |
| ✅ | `06_graphics/bitmaps_and_rastports.md` | concept | `AllocBitMapTags()`, pixel formats, `LockBitMapTags()`, `BltBitMapTags()` | `graphics.doc`, `graphics/gfx.h`; Live run |
| ✅ | `06_graphics/compositing.md` | concept | `CompositeTags()`, operators, alpha, vertex arrays, hardware limits | `graphics.doc`, `graphics/composite.h`; x5000-emu `amigaos-compositing.md` |
| ✅ | `06_graphics/graphics_drivers.md` | concept | PCIGraphics.card and `.chip` modules, BoardInfo, monitors, VRAM | x5000-emu `graphics-drivers.md`; Live |
| ✅ | `06_graphics/displays_and_modes.md` | concept | Display IDs, screens, mode choice, DDC, `Devs:Monitors` | `graphics.doc`, `Picasso96API.doc`; Live run |
| ✅ | `06_graphics/graphics_evolution.md` | concept | From planar chip RAM through CyberGraphX and Picasso96 to RGBA surfaces in hundreds of MB of PCIe video memory: what each step changed for applications and drivers | NDK 3.2, `Picasso96API.doc`, `graphics.doc`; x5000-emu; web |
| ✅ | `06_graphics/framebuffers_and_vram.md` | concept | Where a bitmap lives: VRAM layout, apertures, pitch, pixel formats, endian swapping, eviction, mapping over PCIe | x5000-emu `graphics-drivers.md` §2, §5, `radeon.md`; Live run |
| ✅ | `06_graphics/acceleration.md` | concept | Who draws: 2D engine, 3D engine, DMA, CPU; which call is accelerated on which chip, measured costs | x5000-emu `amigaos-compositing.md`, `graphics-drivers.md`; Live run |
| ✅ | `06_graphics/radeon_hd_and_rx_drivers.md` | concept | The chip drivers of current cards for users and programmers: versions, choice of a card, display and power, differences from ATIRadeon.chip, behavior in a GPU hang, serial log | RadeonHD.chip, RadeonRX.chip binaries and debug builds; x5000-emu Polaris research |
| ✅ | `06_graphics/radeon_driver_internals.md` | concept | Inside these drivers: patch module, start-up, microcode, rings, memory manager, the waits in the code, comparison with Linux amdgpu | RadeonHD.chip, RadeonRX.chip binaries and debug builds; x5000-emu Polaris research |
| ✅ | `06_graphics/window_to_screen.md` | concept | One frame from RectFill() in a window to the monitor: layers, damage, compose.task, page flip, pointer | `graphics.doc`, `layers.doc`; Live trace |
| ✅ | `06_graphics/fullscreen_and_frame_loop.md` | guide | The screen, window and loop of a game or player: window against own screen with and without compositing, one recipe for full screen, copy after the vertical blank against `ChangeScreenBuffer()` and what is known about either on a graphics card, `WaitTOF()` and `WaitBOVP()`, fixed time steps, lost focus, hiding the pointer, a complete skeleton for window and full screen that compiles and was not run | SDK headers and autodocs, toolchain image, logs; written after the reader review |

## 07 — 3D Graphics

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `07_3d/3d_overview.md` | concept | Four APIs, two hardware generations: which runs where and which to choose | all 3D SDKs; Live library list; web |
| ✅ | `07_3d/warp3d.md` | concept | The fixed-function API: contexts, state, textures, vertex arrays, drivers | `warp3d.doc`, `warp3d/warp3d.h`; multitexture paper |
| ✅ | `07_3d/warp3d_nova.md` | concept | Contexts, buffers, draw loop, submit and fences, error model | `Warp3DNova.doc`, Nova SDK headers and examples |
| ✅ | `07_3d/nova_shaders_and_resources.md` | guide | GLSL to SPIR-V, shader pipelines, vertex and data buffers, textures, render targets | Nova SDK examples; `Warp3DNova.doc` |
| ✅ | `07_3d/opengl_es2.md` | concept | ogles2.library: context creation, extensions, relation to Nova | `OpenGLES2.doc`, `interfaces/ogles2.h` |
| ✅ | `07_3d/minigl.md` | concept | MiniGL and mglut: coverage of OpenGL 1.x, porting notes, limits | MiniGL SDK headers, examples, README |
| ✅ | `07_3d/opengl_es2_in_practice.md` | guide | An ogles2 program from the compiler line to a moving picture: where the headers and `libogles2.a` are and which C runtime they fit, how plain `gl` calls resolve, which library version to require, a complete frame loop with resize, close and a texture, byte order of texture data, the limits to ask the driver for, accepted GLSL, full screen, one task for all GL calls | SDK headers and autodocs, toolchain image, logs; written after the reader review |
| ✅ | `07_3d/sdl_gl4es_mesa.md` | guide | SDL 2 and 3, GL4ES and Mesa as the cross-compiler image ships them: versions and files, which system part each SDL subsystem uses, which of MiniGL, ogles2 and Mesa an SDL OpenGL context becomes, build lines that were linked, an SDL 2 program with an OpenGL ES 2 context, a GL4ES program, the calls of a Mesa context, choosing a path for a port | SDK headers and autodocs, toolchain image, logs; written after the reader review |

## 08 — User Interface

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `08_gui/intuition_os4.md` | concept | What is new in Intuition: tags, menus, borderless and alpha windows, IDCMP extensions | `intuition.doc`, `intuition/*.h` |
| ✅ | `08_gui/reaction_basics.md` | guide | window.class event loop from an empty window to a resizable form | `window_cl.doc`, `layout_gc.doc`; SDK GUI examples; Live run |
| ✅ | `08_gui/reaction_class_catalog.md` | reference | Every ReAction class: purpose, header, main attributes, version | `*_gc.doc`, `*_ic.doc`, `*_cl.doc`; Live |
| ✅ | `08_gui/boopsi_on_ppc.md` | concept | Writing classes with native dispatchers, `ICoerceMethod()`, hooks | `intuition.doc`, `intuition/classes.h` |
| ✅ | `08_gui/application_library.md` | concept | Registration, preferences, notifications, Ringhio, blanker and docky links | `application.doc`; SDK example; Live run |
| ✅ | `08_gui/menus_requesters_icons.md` | concept | menu.class, requester.class, asl, icon.library PNG and dual icons | `menu_cl.doc`, `requester_cl.doc`, `asl.doc`, `icon.doc` |
| ✅ | `08_gui/input_path.md` | concept | A key press from the USB interrupt to the IntuiMessage: every task, handler and queue on the way, and where it can stop | `input.doc`, `intuition.doc`, USB SDK; Live |
| ✅ | `08_gui/game_input.md` | guide | Keyboard and mouse for a game: the IDCMP classes and their fields, table of raw key codes and qualifier bits, key state kept by the program, key repeat, text with `MapRawKey()`, mouse buttons and the right-button trap, relative movement, hiding and confining the pointer, what to do when the focus is lost; complete program that compiles | SDK headers and autodocs, toolchain image, logs; written after the reader review |
| ✅ | `08_gui/reaction_application.md` | guide | One program that joins the four parts of a desktop application: ReAction window, menuclass menu, ARexx port and catalog; one `Wait()` on `WINDOW_SigMask`, `AREXX_SigMask` and Ctrl-C, one function per action for gadget, menu item and command, labels from the catalog with built-in defaults, the dispose order; complete program that compiles, test of a translation, pitfalls | SDK headers and autodocs, toolchain image, logs; written after the reader review |
| ✅ | `08_gui/workbench_startup.md` | guide | What `main()` receives after a double click (`argc` 0, the WBStartup message), arguments as lock and name, current directory and `PROGDIR:`, reading tool types with `FindToolType()` and `MatchToolValue()`, stack size from the icon, one program for Shell and Workbench start, making icons: default images, project icons with a default tool, a picture as a true-color icon | SDK headers and autodocs, toolchain image, logs; written after the reader review |

## 09 — Devices

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `09_devices/device_model.md` | concept | IORequest life cycle, native device interface, quick I/O, NSD | `exec/io.h`, `exec/devices.h`, `devices/newstyle.h`, `exec.doc`; Live |
| ✅ | `09_devices/timer_device.md` | concept | Units, `ITimer`, EClock, resolution measured on a running system | `timer.doc`; Live run |
| ✅ | `09_devices/usb_stack.md` | concept | usbsys.device, HCDs, function drivers, boot support | `usbsys.doc`, `usbfd.doc`, `usbhcd.doc`; x5000-emu |
| ✅ | `09_devices/ahi_audio.md` | concept | AHI modes, device and library interface, drivers | AHI docs; x5000-emu `audio.md`; Live |
| ✅ | `09_devices/amigainput.md` | concept | Joysticks and other input: AmigaInput.library | `AmigaInput.doc`; SDK headers |
| ✅ | `09_devices/block_storage.md` | concept | SATA, disk devices, RDB, mounter, diskcache, trackdisk commands | `trackdisk.doc`, `mounter.doc`; x5000-emu |
| ✅ | `09_devices/disks_and_partitions.md` | concept | RDB on large disks, 64-bit block access, partition discovery, mounter, booting from a partition | `devices/hardblocks.h`, `mounter.doc`, `partition_gc.doc`; x5000-emu boot chain; Live |
| ✅ | `09_devices/cd_and_optical.md` | concept | Optical drives: ATAPI through the SATA and USB drivers, CDFileSystem, audio tracks, booting from CD, what became of cd.device | `cd.doc`, `devices/scsidisk.h`; kicklayout, diskboot.config, module strings; Live |
| ✅ | `09_devices/sound_for_games.md` | guide | Sound for a game or media player: one path for music and effects, several sounds at once through requests or channels with two programs that compile, one-shot and looped sounds, a stream on a channel, playback position for audio and video sync, where latency comes from, pause and volume, the late buffer, table of sample formats, sound hardware and driver per machine, sound over HDMI, which findings are AHI rules and which belong to one driver | SDK headers and autodocs, toolchain image, logs; written after the reader review |

## 10 — Networking

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `10_networking/bsdsocket.md` | concept | Roadshow stack, `ISocket`, per-task state, event loop, newlib sockets | `bsdsocket.doc`; Live run |
| ✅ | `10_networking/sana2_drivers.md` | concept | SANA-II on OS 4, network configuration files, driver life cycle | `devices/sana2.h`; `DEVS:NetInterfaces`; Live |
| ✅ | `10_networking/sana2_example_driver.md` | guide | `softpeer.device`, a complete SANA-II driver with a virtual host behind it: structure, listing, build, test, troubleshooting | `devices/sana2.h`; SANA-II specification; Live run |
| ✅ | `10_networking/sana2_example_frame.md` | guide | The two other files of `softpeer.device`, compiled and not run: the Exec device frame with exclusive opens, `AbortIO()` and `NSCMD_DEVICEQUERY`, and the virtual host that answers ARP and ping; whether a SANA-II driver needs a 68k jump table | SDK headers and autodocs, toolchain image, logs; written after the reader review |
| ✅ | `10_networking/sockets_in_event_loops.md` | guide | A window plus sockets in one loop: who calls `Wait()` decides between `WaitSelect()` with the window's signal mask and socket events; both with prototypes and code, events report changes and not states; a client that does not block: non-blocking `connect()` finished with `SO_ERROR`, time limit, name lookup in a second process; complete window that listens on a port, pitfalls, comparison with GLib and Winsock | SDK headers and autodocs, toolchain image, logs; written after the reader review |
| ✅ | `10_networking/tls_with_amissl.md` | guide | TLS on top of a connected socket: opening AmiSSL through `amisslmaster.library` with the socket interface and `errno` of the process, a context that verifies the server, `SSL_set_fd()` with an `ISocket` descriptor, release in reverse; complete function, what is not covered, pitfalls | SDK headers and autodocs, toolchain image, logs; written after the reader review |

## 11 — Libraries

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `11_libraries/utility_library.md` | concept | Tags, hooks, dates, 64-bit math, strings, `SkipList` | `utility.doc`; Live run |
| ✅ | `11_libraries/datatypes.md` | concept | Loading pictures and sound, alpha, layout, display | `datatypes.doc`, `picture_dtc.doc`; Live run |
| ✅ | `11_libraries/datatypes_class.md` | guide | Writing a decoder class: `OM_NEW`, private class, library and descriptor (split from `datatypes.md`) | `datatypes.doc`, `picture_dtc.doc`, `interfaces/dtclass.h`; Live run |
| ✅ | `11_libraries/locale_and_charsets.md` | concept | Catalogs, character sets, UTF-8 limits, `Localize` and CatComp | `locale.doc`, `diskfont.doc`; SDK tools |
| ✅ | `11_libraries/scripting_arexx_python.md` | guide | ARexx ports with arexx.class, Python 2.5 and its amiga modules | `arexx_cl.doc`, `rexxsyslib.doc`; Live run |
| ✅ | `11_libraries/making_catalogs.md` | guide | From a list of texts to the catalog file: the `.cd` description and the `.ct` translation of one program, the header and the catalog made with flexcat on a cross-compiler (commands that were run, the template flexcat needs, what it does with UTF-8), the CatComp lines, a makefile rule, where the catalog lies and how to test it, comparison with gettext | SDK headers and autodocs, toolchain image, logs; written after the reader review |

## 12 — Toolchain

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `12_toolchain/sdk_layout.md` | reference | What is in the SDK, versions, headers, autodocs, tools | SDK 54.25 |
| ✅ | `12_toolchain/cross_compiling.md` | guide | Docker toolchain, options, linking, running the result in a guest | compiler image; `tools/`; Live run |
| ✅ | `12_toolchain/c_runtimes.md` | concept | newlib, clib2, clib4: start-up, file names, threads, choice | SDK headers; newlib docs; web |
| ✅ | `12_toolchain/building_projects.md` | guide | Makefiles, version strings, stack cookie, icons, packaging | SDK tools; compiler |
| ✅ | `12_toolchain/debugging_programs.md` | guide | DebugPrintF, Sashimi, gdb, munge options, memory checking | `debug_lib.doc`, `exec.doc`; Live run |
| ✅ | `12_toolchain/porting_3x_sources.md` | guide | 3.x sources under GCC: what the compiler does with `__saveds`, `__asm`, `__chip`, `geta4()`, `__interrupt` and pragma files, and the form that builds on both systems; the macros of `amiga_compiler.h`; structures with the 68k layout by `#pragma pack(2)`; a program without C startup code; one source for both systems; what a porter needs to know about MUI | SDK headers and autodocs, toolchain image, logs; written after the reader review |
| ✅ | `12_toolchain/porting_little_endian_code.md` | guide | Porting x86 and ARM sources and their data to big-endian PowerPC: where to look, reading little-endian files with shifts or `__builtin_bswap` (one `lwbrx`), which endian headers each C library has, structures, packing and bit-fields, the `scalar_storage_order` attribute, which byte order AHI, graphics.library, Nova and sockets expect, unsigned `char`, 32-bit `long`, misaligned `float`, a WAV loader for both byte orders | SDK headers and autodocs, toolchain image, logs; written after the reader review |
| ✅ | `12_toolchain/shipping_a_program.md` | guide | The LhA archive with one drawer and its icon, which release to promise with the library versions each release implies, a pre-release checklist, what is known about OS4Depot and the two installers | SDK headers and autodocs, toolchain image, logs; written after the reader review |
| ✅ | `12_toolchain/test_system.md` | guide | A system to run a program on when you own no Amiga: which AmigaOS 4.1 editions are sold as downloads and which QEMU machine each fits (pegasos2, sam460ex, amigaone), firmware files and the BBoot loader, what "a changed start" means in this base, network card and user-mode network, moving a file by HTTP, USB stick with FAT32 or archive with what was tested and what was not, which risks an emulator can and cannot cover, a program that reports what the test system covers | SDK headers and autodocs, toolchain image, logs; written after the reader review |

## 13 — Diagnostics and Reverse Engineering

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `13_diagnostics/crash_logs.md` | guide | Grim Reaper and crash logs: reading registers, stack trace and modules | Live crash test; `exec/tasks.h` |
| ✅ | `13_diagnostics/kernel_debug_output.md` | guide | Debug kernel, `debuglevel`, serial log anatomy, milestones | x5000-emu `debugging-boot.md`; Live log |
| ✅ | `13_diagnostics/live_inspection.md` | guide | Reading lists, tasks and page tables from outside with QEMU | `tools/os4probe.py`; x5000-emu |
| ✅ | `13_diagnostics/reverse_engineering_elf.md` | guide | Interfaces in disassembly, naming calls, module relocation | x5000-emu `os4-internals.md` §4; compiler output |
| ✅ | `13_diagnostics/known_defects.md` | reference | Kernel and driver defects with evidence and state | x5000-emu `os4-defects.md`, `os4-pager-deadlock.md` |
| ✅ | `13_diagnostics/diagnosing_hangs.md` | guide | Hangs of the kernel and of the graphical system: recording the log, a heartbeat, classes of hangs, next steps | known defects; kernel disassembly; Live logs |
| ✅ | `13_diagnostics/graphics_3d_sound_defects.md` | reference | Index of the defects of RadeonHD.chip, RadeonRX.chip, the compositor, Warp3D, Warp3D Nova, ogles2, MiniGL and sound that other articles describe: by symptom (frozen picture, black 3D window, wrong colors, no sound), by module and version, with the basis of each entry | SDK headers and autodocs, toolchain image, logs; written after the reader review |

## 14 — Driver Development

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `14_driver_development/pci_drivers.md` | guide | `IPCI`, finding a device, resource ranges, interrupts, DMA | `expansion.doc`, `expansion/pci.h`; x5000-emu `os4-pcie.md`; Live run |
| ✅ | `14_driver_development/exec_device_skeleton.md` | guide | A complete native device with a unit task | `exec.doc`; compiler |
| ✅ | `14_driver_development/usb_function_driver.md` | guide | A USB function driver: matching, attach, pipes | `usbfd.doc`, SDK USB examples and paper |
| ✅ | `14_driver_development/driver_models.md` | concept | Map of driver models by device class: block, optical, file system, graphics, 3D, audio, network, USB, input, serial, resources; who loads them, what interface they export, how interrupts and DMA work | SDK headers; Live interface list; x5000-emu |
| ✅ | `14_driver_development/audio_drivers.md` | guide | An AHI sub-driver on OS 4: library layout, playback loop, mode files | `ahi_sub.doc`, `libraries/ahi_sub.h`; x5000-emu `audio.md`, driver research |
| ✅ | `14_driver_development/block_device_driver.md` | guide | A disk driver on top of the device skeleton: who sends what (mounter, cache library, CDFileSystem), the command set with what is required and why, 64-bit offsets, `DriveGeometry` and `DriveGeometry64`, change interrupts, `HD_SCSICMD` and the three commands a disk imitates, error codes, a unit number per medium and `NSCMD_TD_CHANGEUNIT`, announcing to mounter.library with hook and time limit; example of a RAM-backed unit (compiles, not run), stated gaps, pitfalls, comparison with 3.x and Linux, FAQ | SDK headers and autodocs, toolchain image, logs; written after the reader review |
| ✅ | `14_driver_development/drivers_across_machines.md` | guide | What a PCI driver must not assume, machine by machine: register pointer against address register, I/O ports, configuration space, DMA addresses, cache coherency and line size, interrupt controllers and shared lines on the X5000, X1000, Sam460ex, Pegasos II and Classic bus boards; what an emulator cannot show; program that prints the facts of the machine it runs on; what is not known | SDK headers and autodocs, toolchain image, logs; written after the reader review |
| ✅ | `14_driver_development/reset_callbacks.md` | guide | Stopping a card before a restart: `AddResetCallback()` and `RemResetCallback()` with prototype and context (user mode, under `Forbid()`), which kinds of restart reach the callback and which do not, why a driver must also reset its card at start; complete program for a network chip (compiles, not run), pitfalls, comparison with the 3.x keyboard reset handler and Linux, what is not known | SDK headers and autodocs, toolchain image, logs; written after the reader review |
| ✅ | `14_driver_development/machine_x5000.md` | guide | AmigaOne X5000: the driver of each block with interrupt numbers, register model of each block, finding a device, a program that lists the drivers present, what the firmware leaves behind, GPIO writes, pitfalls | as `01_hardware/x5000/amigaone_x5000.md`, from which it was separated |
| ✅ | `14_driver_development/x5000_pci_access.md` | guide | PCI cards of the X5000 from a program: which address for which purpose, `BaseAddress` against `Physical`, I/O ports, `MapInterrupt()`, no MSI, DMA addresses, who swaps bytes, rules for fixed addresses, a program that lists the bus, pitfalls, comparison with Zorro and Linux, FAQ | as `01_hardware/x5000/pcie.md`, from which it was separated |
| ✅ | `14_driver_development/x5000_interrupts_and_timing.md` | concept | Interrupts and time on the X5000: from the line to the server step by step, which number `AddIntServer()` takes, servers of a running system, rules, how timer.device and the scheduler share the decrementer, a program that measures waits, choosing a time source, pitfalls, comparison with 3.x and Linux | as `01_hardware/x5000/interrupts_and_timers.md`, from which it was separated |
| ✅ | `14_driver_development/machine_x1000.md` | guide | AmigaOne X1000: the driver of each part, the Ethernet port without a driver, Xena units, finding a device, a program that sorts the PCI devices (compiles, not run), pitfalls, what is not documented | as `01_hardware/x1000/amigaone_x1000.md`, from which it was separated |
| ✅ | `14_driver_development/machine_sam460ex.md` | guide | Sam460ex: telling the models apart with a program (compiles, not run), finding a device, the driver of each block, kernel mappings, interrupt numbers, time base, pitfalls (J16, 36-bit addresses, EHCI against OHCI, emulator against board), what is not known | as `01_hardware/sam460ex/sam460ex.md`, from which it was separated |
| ✅ | `14_driver_development/machine_pegasos2.md` | guide | Pegasos II: finding a device, a program that names the on-board PCI devices (compiles, not run), the driver of each block, interrupts, what the kernel needs from the device tree, what the emulator showed, pitfalls, what is not known | as `01_hardware/pegasos2/pegasos2.md`, from which it was separated |
| ✅ | `14_driver_development/machine_classic.md` | concept | Custom chips and Paula under a PowerPC kernel: chip memory, interrupts, 68k and native drivers, Zorro and PCI buses, how a program asks for the chips | Classic disc 53.71; Classic kernels; Classic FAQ; `expansion.doc`, `exec.doc` |

## 15 — References

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `15_references/module_versions.md` | reference | Kickstart modules, libraries and devices of an X5000 system with versions | Live |
| ✅ | `15_references/interface_catalog.md` | reference | Every library and the interfaces it exports, with sizes | Live; `interfaces/*.h` |
| ✅ | `15_references/api_selection.md` | reference | Old call to new call, per library | `dos.obsolete.doc`, `exec.doc`, `graphics.doc`, `intuition.doc` |
| ✅ | `15_references/sources.md` | reference | Primary and secondary sources, what each is good for | all |
| ✅ | `15_references/os3_api_coverage.md` | reference | Function by function: which AmigaOS 3.x library calls exist in 4.x, which became stubs, which are gone, how much is new | NDK 3.1 and 3.2 function lists against `interfaces/*.h`; Live |

## 16 — Updates and Releases

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `16_updates/release_matrix.md` | reference | Every release from 4.0 to 4.1 FE Update 3 with date, content and the version of each main module in it; two builds of the same update told apart | module inventory of the release archives |
| ✅ | `16_updates/os40_to_update6.md` | reference | 4.0 Classic, 4.1 Update 2 and Updates 3 to 6 of 2011 and 2012: what each one changed, library by library | archives, their notes, function-level comparison |
| ✅ | `16_updates/final_edition_and_update1.md` | reference | Final Edition 2014, FE Update 1 and the X5000 disk of 2016: what each one changed, library by library | archives, change log, function-level comparison |
| ✅ | `16_updates/update3.md` | reference | FE Update 3 of 2025, library by library: stated changes against changes found in the code; what is not in the change log | change log, function-level comparison, live system with exec 54.57 |
| ✅ | `16_updates/kernel_dos_history.md` | reference | exec, HAL, loader, dos, elf, newlib across all releases: improvements, fixes, code changes | change logs, disassembly |
| ✅ | `16_updates/graphics_gui_history.md` | reference | graphics, chip drivers, Intuition, console, ReAction, Workbench across all releases | change logs, disassembly |
| ✅ | `16_updates/drivers_network_history.md` | reference | USB, storage, file systems, network, audio, input across all releases | change logs, disassembly |
| ✅ | `16_updates/enhancer_software.md` | reference | Enhancer Software 1.3 to 2.2 of A-EON Technology with the betas of 2.0: module versions, stated changes against the code, installer, collisions with FE Updates 1 to 3 | release archives, Readme files and change logs, installer script, function-level comparison |
| ✅ | `16_updates/regressions.md` | reference | Defects by release: introduced, fixed, still present; stated fixes that the code confirms or does not | known defects, comparison of 53.89, 54.30 and 54.57 |
| ✅ | `16_updates/firmware_and_hardware_by_release.md` | reference | What stands before the kernel in each release: U-Boot, amigaboot, loader and kernel of the X5000 from the 2016 disc to FE Update 3, boot files of Pegasos II, X1000, Sam and Classic, what the change logs say about firmware; hardware and firmware values that kernels 54.30 and 54.57 use for the first time; what is not known | SDK headers and autodocs, toolchain image, logs; written after the reader review |

## 17 — PowerPC

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `17_powerpc/instruction_set.md` | concept | Registers, instruction formats, the instructions that compilers emit, condition register, simplified mnemonics; reading a disassembly of an OS 4 function; inline assembly in GCC | EREF 2.0, e5500 manual; disassembly of OS modules; compiled examples |
| ✅ | `17_powerpc/memory_model_and_atomics.md` | concept | Weak ordering, `lwarx`/`stwcx.`, `sync`, `lwsync`, `eieio`, `isync`, guarded and cache-inhibited memory, device registers, byte order; how exec's own locks use them | EREF 2.0; exec disassembly; `exec.doc` |
| ✅ | `17_powerpc/caches_and_dma.md` | concept | Cache levels and line sizes per core, `dcbf`, `dcbst`, `dcbz`, `icbi`, coherency, self-modifying code, `CacheClearE()`, `CachePreDMA()`, `StartDMA()`, machines without coherent DMA | core manuals; exec disassembly; `exec.doc` |
| ✅ | `17_powerpc/mmu.md` | concept | Hash table and BATs against Book E TLB0 and TLB1; page sizes, WIMGE bits, protection; what ExecSG does on each family; TLB miss from hardware to pager | EREF 2.0, e5500 and e500mc manuals; HAL disassembly; Live |
| ✅ | `17_powerpc/exceptions_and_privilege.md` | concept | User and supervisor state, MSR, vectors and IVOR, save and restore registers, critical and machine check levels; the path of an exception through the HAL; emulated instructions | EREF 2.0; HAL disassembly; Live |
| ✅ | `17_powerpc/floating_point_and_vectors.md` | concept | FPU formats, rounding, exceptions, fused operations; AltiVec; SPE and embedded floating point of the A1222; what the e5500 lacks; choosing code at run time | EREF 2.0; `exec/exectags.h`; compiled examples; Live |
| ✅ | `17_powerpc/cores_compared.md` | reference | 603e, 604e, 750, 74xx, 440EP, 460EX, PA6T, e500v2, e5500: pipeline, units, latencies, caches, MMU type, vector unit, machines, kernel file | core manuals, web; kernel files of the releases |
| ✅ | `17_powerpc/performance.md` | guide | Measuring with the time base and the performance monitor, compiler options per core, scheduling, branches, load-store effects, prefetch, what emulation cannot show | e5500 manual; GCC documentation; `performancemonitor.resource`; Live |
| ✅ | `17_powerpc/kernel_register_use.md` | reference | Every special register and privileged instruction in the X5000 kernels 53.89 and 54.30 by a scan of the files: written once at start, used on every exception, in the TLB miss handlers, for timers and caches; the decoded timer control values, the cache routines that wait for a bit to clear, what the kernel expects the firmware to have left, what is in neither kernel, and what was not examined | SDK headers and autodocs, toolchain image, logs; written after the reader review |
| ✅ | `17_powerpc/powerpc_for_os4.md` | concept | Families 4xx/6xx/7xx/74xx/PA6T/e500/e5500, FPU, AltiVec and SPE, caches, `GetCPUInfo()` | `exec.doc`, `exec/exectags.h`, e5500 manual, Live |

## Diagram Coverage

Third pass over all sections: every passage that describes order, parallelism, hand-over, layering, state or layout gets a diagram or an illustration, by the table "Diagrams" in AGENTS.md. Boot comes first. ✅ here means: drawn, then every diagram compared with its sources and looked at as a rendered picture by a second reviewer.

Still open for lack of sourced data: block diagram of the Sam440ep at device level; lane assignment of the X1000 slots; transitions of Intuition's state machine; a time line of the boot with durations on hardware.

| Status | Sections | Expected at least |
|---|---|---|
| ✅ | 02 | Master map of the boot chain in the section index; swimlane of the stages; "where did it stop" decision tree; firmware and amigaboot sequence; boot card layout; resident passes as a sequence; boot node states; Startup-Sequence flow with what waits and what runs in parallel |
| ✅ | 00, 01, 17 | Block diagram per machine; time line of machines and releases; interrupt and exception paths; address translation per core family; cache and DMA sequence |
| ✅ | 03, 04, 05 | Task states; message round trip; library and interface life cycle; pager fault; ELF load; stack frame; packet round trip; process creation; notification |
| ✅ | 06, 07, 09 | Driver stacks for 2D and 3D; mode set; path of a draw call; compositing; video memory states; Nova pipeline; device I/O sequence; storage and USB stacks |
| ✅ | 08, 11, 10 | Input event path; BOOPSI dispatch; ReAction layout; datatype loading; socket and SANA-II packet paths |
| ✅ | 13, 14 | Diagnosis decision trees; driver life cycles per device class |
| ✅ | 12, 15, 16 | Build and cross-compile flow; where an update replaces which module |

## Later

Candidates without a slot: MUI on AmigaOS 4, multicore plans, A1222 and its SPE floating point, Emotion and media frameworks, clib4 in depth, installer and AmiUpdate.
