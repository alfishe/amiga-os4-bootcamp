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

## 01 — Hardware

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `01_hardware/powerpc_for_os4.md` | concept | Families 4xx/6xx/7xx/74xx/PA6T/e500/e5500, FPU, AltiVec and SPE, caches, `GetCPUInfo()` | `exec.doc`, `exec/exectags.h`, e5500 manual, Live |
| ✅ | `01_hardware/amigaone_x5000.md` | concept | P5020 board block diagram, buses, devices and their drivers | x5000-emu `x5000-peripherals.md`, `x5000-machine.md` |
| ✅ | `01_hardware/address_map.md` | reference | Effective and physical address map at boot and at run time | x5000-emu `os4-boot-chain.md` §2, `os4-internals.md` §2; Live |
| ✅ | `01_hardware/pcie.md` | concept | Three address spaces, configuration access, BAR mapping, endian borders | x5000-emu `os4-pcie.md`; `expansion.doc` |
| ✅ | `01_hardware/interrupts_and_timers.md` | concept | MPIC, vector numbers, decrementer, time base | x5000-emu `x5000-peripherals.md` §2; `interrupts.h` |
| ✅ | `01_hardware/classic_powerpc.md` | concept | OS 4 on BlizzardPPC and CyberStormPPC: two processors, start from the 68k side, memory classes and Zorro memory, board registers, address map | Classic discs 52.21, 53.46, 53.71; Classic kernels; Kicklayouts |
| ✅ | `01_hardware/classic_hardware_access.md` | concept | Custom chips and Paula under a PowerPC kernel: chip memory, interrupts, 68k and native drivers, Zorro and PCI buses, how a program asks for the chips | Classic disc 53.71; Classic kernels; Classic FAQ; `expansion.doc`, `exec.doc` |
| ✅ | `01_hardware/amigaone_x1000.md` | concept | PA6T-1682M board ("Nemo"): block diagram at bus level, bridges, slots, on-board devices and the drivers that serve them, Xena/XMOS, CFE hand-over | Linux PA Semi and Nemo sources and device tree; A-EON and Varisys documents; PA6T documents; wiki.amigaos.net; kernel and driver files of the X1000 packages |
| ✅ | `01_hardware/sam460ex.md` | concept | AMCC 460EX board: block diagram at bus level, PLB/OPB/EBC, PCI and PCIe, SATA, USB, SM502, on-board devices and their drivers | ACube manual; AMCC 460EX manual; Linux canyonlands and QEMU sam460ex sources; emulated Sam460ex; Sam460 Kickstart files |
| ✅ | `01_hardware/pegasos2.md` | concept | Pegasos II: Marvell MV64361 system controller and VIA VT8231 south bridge, CPU cards, PCI and AGP, on-board devices and their drivers | bPlan documents and Open Firmware device tree; Linux chrp and QEMU pegasos2 sources; emulated Pegasos II; Pegasos Kickstart files |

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

## 04 — Executables, Linking and 68k Code

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `04_executables/elf_executables.md` | concept | What an OS 4 ELF file looks like, how it is loaded and relocated, HUNK and script loading | `elf.doc`, `hunk.doc`, `dos.doc`; a compiled binary; Live |
| ✅ | `04_executables/shared_objects.md` | concept | `.so` files, `SObjs:`, `dlopen()`, elf.library, why they differ from libraries | `elf.doc`; newlib docs; Live |
| ✅ | `04_executables/ppc_abi.md` | reference | Registers, stack frame, varargs, `VARARGS68K`, small data, base-relative code | compiler output; `amiga_compiler.h`; SVR4 PPC ABI |
| ✅ | `04_executables/writing_a_library.md` | guide | A complete library with manager and main interface, IDL, init tags | `exec.doc/CreateLibrary`; `Tools/IDLTool`; compiler |
| ✅ | `04_executables/petunia_68k.md` | concept | 68k emulation, `EmulateTags()`, stubs, what cannot work | `exec.doc`, `exec/emulation.h`; Live |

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

## 07 — 3D Graphics

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `07_3d/3d_overview.md` | concept | Four APIs, two hardware generations: which runs where and which to choose | all 3D SDKs; Live library list; web |
| ✅ | `07_3d/warp3d.md` | concept | The fixed-function API: contexts, state, textures, vertex arrays, drivers | `warp3d.doc`, `warp3d/warp3d.h`; multitexture paper |
| ✅ | `07_3d/warp3d_nova.md` | concept | Contexts, buffers, draw loop, submit and fences, error model | `Warp3DNova.doc`, Nova SDK headers and examples |
| ✅ | `07_3d/nova_shaders_and_resources.md` | guide | GLSL to SPIR-V, shader pipelines, vertex and data buffers, textures, render targets | Nova SDK examples; `Warp3DNova.doc` |
| ✅ | `07_3d/opengl_es2.md` | concept | ogles2.library: context creation, extensions, relation to Nova | `OpenGLES2.doc`, `interfaces/ogles2.h` |
| ✅ | `07_3d/minigl.md` | concept | MiniGL and mglut: coverage of OpenGL 1.x, porting notes, limits | MiniGL SDK headers, examples, README |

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

## 10 — Networking

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `10_networking/bsdsocket.md` | concept | Roadshow stack, `ISocket`, per-task state, event loop, newlib sockets | `bsdsocket.doc`; Live run |
| ✅ | `10_networking/sana2_drivers.md` | concept | SANA-II on OS 4, network configuration files, driver life cycle | `devices/sana2.h`; `DEVS:NetInterfaces`; Live |
| ✅ | `10_networking/sana2_example_driver.md` | guide | `softpeer.device`, a complete SANA-II driver with a virtual host behind it: structure, listing, build, test, troubleshooting | `devices/sana2.h`; SANA-II specification; Live run |

## 11 — Libraries

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `11_libraries/utility_library.md` | concept | Tags, hooks, dates, 64-bit math, strings, `SkipList` | `utility.doc`; Live run |
| ✅ | `11_libraries/datatypes.md` | concept | Loading pictures and sound, alpha, layout, display | `datatypes.doc`, `picture_dtc.doc`; Live run |
| ✅ | `11_libraries/datatypes_class.md` | guide | Writing a decoder class: `OM_NEW`, private class, library and descriptor (split from `datatypes.md`) | `datatypes.doc`, `picture_dtc.doc`, `interfaces/dtclass.h`; Live run |
| ✅ | `11_libraries/locale_and_charsets.md` | concept | Catalogs, character sets, UTF-8 limits, `Localize` and CatComp | `locale.doc`, `diskfont.doc`; SDK tools |
| ✅ | `11_libraries/scripting_arexx_python.md` | guide | ARexx ports with arexx.class, Python 2.5 and its amiga modules | `arexx_cl.doc`, `rexxsyslib.doc`; Live run |

## 12 — Toolchain

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `12_toolchain/sdk_layout.md` | reference | What is in the SDK, versions, headers, autodocs, tools | SDK 54.25 |
| ✅ | `12_toolchain/cross_compiling.md` | guide | Docker toolchain, options, linking, running the result in a guest | compiler image; `tools/`; Live run |
| ✅ | `12_toolchain/c_runtimes.md` | concept | newlib, clib2, clib4: start-up, file names, threads, choice | SDK headers; newlib docs; web |
| ✅ | `12_toolchain/building_projects.md` | guide | Makefiles, version strings, stack cookie, icons, packaging | SDK tools; compiler |
| ✅ | `12_toolchain/debugging_programs.md` | guide | DebugPrintF, Sashimi, gdb, munge options, memory checking | `debug_lib.doc`, `exec.doc`; Live run |

## 13 — Diagnostics and Reverse Engineering

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `13_diagnostics/crash_logs.md` | guide | Grim Reaper and crash logs: reading registers, stack trace and modules | Live crash test; `exec/tasks.h` |
| ✅ | `13_diagnostics/kernel_debug_output.md` | guide | Debug kernel, `debuglevel`, serial log anatomy, milestones | x5000-emu `debugging-boot.md`; Live log |
| ✅ | `13_diagnostics/live_inspection.md` | guide | Reading lists, tasks and page tables from outside with QEMU | `tools/os4probe.py`; x5000-emu |
| ✅ | `13_diagnostics/reverse_engineering_elf.md` | guide | Interfaces in disassembly, naming calls, module relocation | x5000-emu `os4-internals.md` §4; compiler output |
| ✅ | `13_diagnostics/known_defects.md` | reference | Kernel and driver defects with evidence and state | x5000-emu `os4-defects.md`, `os4-pager-deadlock.md` |
| ✅ | `13_diagnostics/diagnosing_hangs.md` | guide | Hangs of the kernel and of the graphical system: recording the log, a heartbeat, classes of hangs, next steps | known defects; kernel disassembly; Live logs |

## 14 — Driver Development

| Status | Article | Type | Scope | Primary sources |
|---|---|---|---|---|
| ✅ | `14_driver_development/pci_drivers.md` | guide | `IPCI`, finding a device, resource ranges, interrupts, DMA | `expansion.doc`, `expansion/pci.h`; x5000-emu `os4-pcie.md`; Live run |
| ✅ | `14_driver_development/exec_device_skeleton.md` | guide | A complete native device with a unit task | `exec.doc`; compiler |
| ✅ | `14_driver_development/usb_function_driver.md` | guide | A USB function driver: matching, attach, pipes | `usbfd.doc`, SDK USB examples and paper |
| ✅ | `14_driver_development/driver_models.md` | concept | Map of driver models by device class: block, optical, file system, graphics, 3D, audio, network, USB, input, serial, resources; who loads them, what interface they export, how interrupts and DMA work | SDK headers; Live interface list; x5000-emu |
| ✅ | `14_driver_development/audio_drivers.md` | guide | An AHI sub-driver on OS 4: library layout, playback loop, mode files | `ahi_sub.doc`, `libraries/ahi_sub.h`; x5000-emu `audio.md`, driver research |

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
