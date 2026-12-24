[← Home](../README.md) · [Exec](README.md)

# System Processes — Who Runs, Who Started It, What Stops Without It

<!-- type: reference -->

> **Applies to**: AmigaOS 4.1 FE Update 2 with hotfix (exec 54.30, dos 54.112) on the AmigaOne X5000; differences to Update 1 (exec 53.89, dos 53.158) are marked "U1"

## Overview

The system processes are the tasks and processes that AmigaOS starts for itself: helpers of the kernel, drivers, file systems and the services of the desktop. An idle Workbench runs more than 90 of them, and their names turn up in task monitors, crash logs and the serial log. This page lists for each one who creates it, its priority and stack, and which operations stop without it; the signals that the important ones wait for at rest are in [one table](#what-they-wait-for-at-rest). [Tasks and Scheduling](tasks_and_scheduling.md) explains what tasks, processes and priorities are, [From Startup to Workbench](../02_boot/startup_to_workbench.md) the order in which they appear.

---

## Who Starts Whom

The kernel starts the drivers and the services of dos.library. The first Shell, `Initial CLI`, runs the Startup-Sequence and starts file systems, services and Workbench. Workbench starts the programs of WBStartup:

```mermaid
flowchart TD
    E["exec.task<br/>(temporary)"] --> K["drivers: SATA, USB,<br/>input.device, Mounter Task"]
    E --> D["dos service processes<br/>PID 1 to 5"]
    E --> I["Initial CLI, PID 6<br/>(temporary)"]
    I --> F["file systems and handlers"]
    I --> R["ramlib"]
    I --> X["reaper.task,<br/>ramlib.support"]
    I --> P["IPrefs, ConClip,<br/>RexxMaster"]
    I --> W["Workbench"]
    I --> N["shell of Network-Startup<br/>(temporary)"]
    N --> T["TCP/IP processes"]
    W --> S["programs of WBStartup"]
    R -->|"library init"| G["string.gadget server,<br/>Camd Wait Proc, ..."]
    K -->|"after USBCtrl START"| M["Mounter GUI, USB stack Process,<br/>hid.usbfd"]
```

### Reading the Parent IDs

Every process has a number, its process ID (PID), and stores the ID of its parent. The parent IDs of a running system do not always show the real creator.

A parent ID of 0 means "started by a task", not "started by nobody": drivers and Kickstart modules start their processes that way. The parent may also be long gone. `Initial CLI`, process 6, starts the file systems, `ramlib`, `reaper.task`, `IPrefs`, `Workbench` and more, then ends with the Startup-Sequence, and its children go on naming 6 as their parent. Not all of them were wanted by a script: the residents of the AFTERDOS pass are initialized on `Initial CLI`, so the process that such a resident creates, `reaper.task` for example, a resident of the kernel, gets 6 as its parent too.

The parent is not always the owner either. A library that is loaded from disk is initialized on the process `ramlib`, so a server that it starts there becomes a child of `ramlib`: `string.gadget server`, `Camd Wait Proc` and `select.gadget prefs` all look as if `ramlib` had wanted them.[^parents]

---

## Which Tasks Block What

This table shows what stops working when one task does not run. To find out, one task at a time was held with `SuspendTask()` for up to 0.8 s, while a second process tried ordinary things: open a library, write a file, open a window, start a command. These are the tasks that at least one operation waited for:[^suspend]

| Suspended | Blocked | Still worked |
|---|---|---|
| `ramlib` | `OpenLibrary()` of a library that is not in memory | `OpenLibrary()` of a loaded library; everything else |
| `input.device` | an input event sent with `IND_WRITEEVENT`; the keyboard, and with it Ctrl-Amiga-Amiga; by our reasoning also the mouse, which uses the same task. See [Input Path](../08_gui/input_path.md#what-happens-when-one-station-stops) | files, new windows, new commands |
| `p5020sata.device Port 0` | a read from the system disk that is not in the cache | reads from the cache |
| `dos_filedir_notify` | file notification (`StartNotify()`) | the change of the file itself |
| `dos_signal_server` | notification of changes of the DosList | the change of the DosList itself |
| `reaper.task` | the Grim Reaper window for a crashed program | all operations of the test |
| `Exec Command and Control` (54.30) | a reply from its own port, which no program needs | all operations of the test |
| `ENV` handler, only Update 1 | opening a `CON:` window | reading a variable with `GetVar()` |
| `compose.task`, only with compositing | opening a window, therefore also a `CON:` window | files, libraries, commands |

Two groups are missing from the table, because nothing waited for them.

**File systems**: with the process of the boot file system suspended, files could still be read, created and deleted. The reason is that DOS calls their functions directly through a [vector port](../05_dos/handlers_and_filesystems.md), and those functions run on the process that asked. This holds for `NGFileSystem`, `SmartFilesystem`, `RAM:`, `ENV:` and `APPDIR:`. The handler process is needed for start, end and old-style packets. NGFileSystem gives it one more duty, writing changes to the disk 1.5 s after the last one, so while it is suspended new files should exist in memory only ([NGFileSystem From the Inside](../05_dos/ngfs.md#one-write-from-the-call-to-the-disk)).[^fs]

**`Workbench`**: a dead Workbench is an empty or frozen desktop, not a dead system. `ramlib.support`, `ELF Collector`, `dos_lock_handler` and `dos_nbmd_process` do delayed work, and their loss shows late or never.

"Not blocked" means that none of the tried operations needed the task within that time. A crash can do damage that a suspension cannot, such as a semaphore that is never released or memory left half changed.

For diagnosis this suggests an order of suspicion. If the pointer moves and windows can be dragged, so that the desktop looks healthy, but programs that need a library from disk no longer start, the machine may have lost only `ramlib` or the disk driver. Two tests from a Shell that still answers tell them apart: a command that is resident or already in memory and opens a library that is **not** in memory needs `ramlib` and the disk; a read of a file that was not read since the boot needs only the disk driver. [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md#class-g-new-programs-do-not-start) has this case as a class of its own, and [Program Start](../04_executables/program_start.md#where-a-start-can-block) lists every station at which the start of a program can wait.

### What They Wait For at Rest

To judge a stopped system, compare `tc_SigWait` of a task with its value at rest. These are the masks of an idle Workbench, read from outside in one moment:[^waitmasks]

| Task | `tc_SigWait` at rest | Reading |
|---|---|---|
| `idle.task` | 0, state running | it never waits |
| `input.device` | 0x80000000 | one port |
| `Workbench` | 0x80000000 | one port |
| `ramlib` | 0x80001000 | a port and Ctrl-C |
| `ramlib.support` | 0x80005000 | a port, Ctrl-C and Ctrl-E |
| `reaper.task` | 0x00007000 | the three break signals Ctrl-C, Ctrl-D, Ctrl-E, used as its own signals |
| `ELF Collector` | 0x00000100 | `SIGF_DOS` |
| `p5020sata.device Port 0`, `Port 1` | 0xD000F000 | three allocated signals and the four break bits |
| `USB stack` | 0xF8007000 | five allocated signals and three break bits |
| `EHCI Controller Task Unit 0`, `1` | 0xBE009000 | |
| `hub.usbfd` | 0x30000000 | |
| `hid.usbfd` | 0xE0000000 | |
| `HID Keyboard`, `HID Mouse` | 0x90001000, 0x80001000 | |
| SmartFilesystem handler | 0xE0000100 | three signals and `SIGF_DOS` |
| `CON/con-handler` | 0xA0000100 | |
| `dos_filedir_notify` | 0x40001000 | |
| `dos_signal_server` | 0x0000F000 | the four break bits |
| `dos_lock_handler`, `dos_nbmd_process` | 0x00001100 | Ctrl-C and `SIGF_DOS` |
| `compose.task` | **0x00000010** | `SIGF_SINGLE`, at rest |

Three things to keep in mind. The upper bits are signals that the task allocated itself, counted down from bit 31, so the same task has the same mask in every boot only as long as it allocates in the same order; treat a different upper bit as a hint, not as a fault. A mask of 0x00000010 alone normally means "waits for a lock" and is the mark of a victim in a hang, but `compose.task` shows it at rest: it uses `SIGF_SINGLE` for its own purpose. And the table is one observation of exec 53.89; for the other systems the masks were not collected.

---

## Kernel

In this and the following tables "Pri" is the priority, where a higher number runs first, and "Stack" is the stack size in bytes.

| Task | Pri | Stack | Waits for | Role and creator |
|---|---|---|---|---|
| `idle.task` | −128 | 4096 | never waits | runs when nobody else can; kernel resident |
| `exec.task` | | | | temporary: initializes the residents, removes itself when dos.library has started |
| `reaper.task` | 10 | 32760 | 3 signals | **a process.** Receives crashed tasks and starts `SYS:System/GrimReaper` for each; kernel resident of the AFTERDOS pass |
| `Exec Command and Control` | 30 | 16384 | port `ECC_COM_PORT` | only 54.30: resident "Command and Control Launch" 54.1 |
| `DMA1 Channel 1 Handler` to `DMA2 Channel 4 Handler` | 0 | 16384 | 2 signals | only 54.30: 8 tasks of fsldma.resource 53.4, one per DMA (direct memory access) channel of the processor |

`reaper.task` is the only process that turns a crash into a window.[^kernel] With `reaper.task` suspended, a program that wrote to an unmapped address went into the state `TS_CRASHED` (7) and stayed there without a word on the screen. After `RestartTask()`, a child of `reaper.task` appeared and ran GrimReaper. So the absence of a window does not prove that nothing crashed. The serial log of the debug kernel still has the line about the fatal exception, which the kernel writes itself; the long report with registers comes from `reaper.task`.[^reaper] See [Exceptions](interrupts_and_exceptions.md) and [Kernel Debug Output](../13_diagnostics/kernel_debug_output.md).

`Exec Command and Control` has the highest priority of all tasks, but no work yet. In 54.30 it creates the public port `ECC_COM_PORT`, then loops over `WaitPort()`, `GetMsg()` and `ReplyMsg()` without looking at the message. SDK 54.25 does not mention the port, and what it is planned for is unknown. Do not send to it.[^ecc]

The DMA tasks wait for work from programs that use fsldma.resource. On the system we examined nobody does: no other module in `Kickstart`, `Devs`, `Libs` and `L` names this resource.

---

## dos.library and Loader Services

| Process | PID | Pri | Role |
|---|---|---|---|
| `dos_lock_handler` | 1 | 5 | keeps the locks of file systems that were dismounted |
| `dos_nbmd_process` | 2 | 5 | changes the DosList for callers that must not wait |
| `dos_signal_server` | 3 | −5 | reports changes of the DosList and the process list |
| `dos_filedir_notify` | 4 | 5 | delivers file notifications |
| `dos_appdir_server` | 5 | −120 | only 53.158; `APPDIR:` is a separate handler in Update 2 |
| `ELF Collector` | 5; U1: 7 | 0 | frees ELF handles that nobody uses; elf.library |
| `Initial CLI` | 6 | | temporary: the Shell of the Startup-Sequence |
| `ramlib` | varies | 1 | loads libraries, devices and classes from disk and runs their init code |
| `ramlib.support` | varies | −2; U1: −1 | removes unused libraries again |

The four or five `dos_…` processes carry the flag `PRF_SERVERPROCESS`; [Inside dos.library](../05_dos/dos_internals.md#the-server-processes) explains their work.[^dos]

`ramlib` is one process for the whole system, and all loads from disk pass through it one after another. A library whose init code waits, for a requester or for another task that itself opens a library, should therefore hold back every later `OpenLibrary()` from disk. That is our conclusion from the design; the test above showed the effect with a suspended `ramlib`. None of this is built into exec. At its start, `ramlib` replaces eight methods of the exec interface with its own through `SetMethod()`, among them `OpenLibrary()` and `OpenDevice()`.[^ramlib]

`ELF Collector` does not wait for a signal. It runs a loop with `Delay(25)` and so wakes up twice a second for as long as the system runs.

---

## Drivers

These are the names on an X5000. Drivers of other boards have others.[^drivers]

| Task | Pri | Stack | Created by |
|---|---|---|---|
| `input.device` | 20 | 65536 | input.device; the input handlers of Intuition and of commodities run on this task |
| `USB stack` | 18 | 16384 | usbsys.device |
| `EHCI Controller Task Unit 0`, `1` | 15 | 32768 | ehci.usbhcd, one per controller |
| `p5020sata.device Port 0`, `1` | 12 | 60000 | p5020sata.device, one per port |
| `hub.usbfd` | 0 | 32760 | USB stack, one per hub, including the root hubs |
| `hid.usbfd` | 10 | 32760 | USB stack, one **process** per interface |
| `HID Keyboard`, `HID Mouse` | 10 | 65528 | `hid.usbfd` |
| `USB stack Process` | 0 | 65528 | usbsys.device, after `USBCtrl START` in the Startup-Sequence: reads the descriptions of function drivers and starts the full stack |
| `MassStorage Notifier` | 0 | 32000 | massstorage.usbfd: tells the mounter about units |
| `Mounter Task` | −1 | 60000 | mounter.library: finds partitions and announces them |
| `Mounter Companion Process` | −1 | 65528 | mounter.library: loads file systems from `L:`; appears directly after `USB stack Process`, for a reason not traced |
| `Mounter GUI` | 0 | 81912 | mounter.library: a commodity with a window |
| `diskimage.device unit n` | 4 | 81912 | diskimage.device; parent is the file system that opened the unit |
| `P50x0 Ethernet` | 20 | 4096 | p50x0_eth.device |

Three more names appear in the boot log and then vanish: `USB Fkt Init`, `USB FD fkt start` and `USB FD ifc start`. The first ends after it has set up a device. The other two are **renamed**: a task added as `USB FD fkt start` is later found as `hub.usbfd`, at the same address. Search a log for the address, not only for the name.

`P50x0 Ethernet` lives on 4096 bytes of stack without a guard page, because its driver adds it as a plain task, with `CreateTaskTags()` or a stack of its own, and not as a process. How close it comes to the limit was not measured. See [Stacks](tasks_and_scheduling.md#stacks).

---

## Handlers and File Systems

Every mounted device that has been used has a process named `<device>/<handler> <version>`:

| Process | Pri | Stack | Started |
|---|---|---|---|
| `DH0/NGFileSystem 54.34`, `ADH0/SmartFilesystem 1.293` | 10 | 32760 | by `Initial CLI`, before the first file can be read |
| `RAM/ram-handler 54.24` | 10 | 16376 | AFTERDOS resident |
| `ENV/env-handler 54.18` | 5 | 32760; U1: 16376 | AFTERDOS resident |
| `ICD0/CDFileSystem 53.8` | 10 | 65528 | `Mount` in the Startup-Sequence |
| `IDF0/FastFileSystem 53.2` | 5 | 65528 | `Mount` |
| `CON/con-handler 53.82`, `RAW/…` | 5 | 32760 or 65528 | one per opened stream or window |
| `APPDIR`, `AUDIO`, `RANDOM`, `URL` | 5 | 64 KB; `URL`: 503800 | `Mount` |
| `TEXTCLIP/textclip-handler 53.4` | 3 | 65528 | `Mount` |
| `appdir envarc manager` | −50 | 65528 | appdir-handler 54.17 |
| `SFS DosList handler` | 19 | 32760 | the first `SmartFilesystem` process, so only on a system with an SFS (SmartFilesystem) partition |

Do not be alarmed by a crowd of `CON` processes. Every program that is started from the desktop and opens a console has one, even when no window is visible: `AmiDock`, `DefIcons`, `ContextMenus`, `NotificationServer` and so on each own a `CON/con-handler`. An Update 2 system with a single Shell window had nine. A console window that you can see adds `WinFrame 1 Process` from console.device, with priority 5 and a stack of 256 KB.[^handlers]

---

## Graphics

| Task | Pri | Stack | Created by |
|---|---|---|---|
| `compose.task` | 1 | 32768 | intuition.library, one per screen with compositing |
| `bootimage` | | 16384 | module `bootimage`, temporary: the picture during the boot; ends when Workbench opens its screen |

A system without `compose.task` is not broken. The task belongs to a screen that has `SA_Compositing`, and it comes and goes with it:[^compose]

| System | `SA_Compositing` of the Workbench screen | `compose.task` on the desktop | While a screen with `SA_Compositing, TRUE` was open | After closing it |
|---|---|---|---|---|
| Update 2, intuition 54.28 | 0 | none | created | gone |
| Update 1, intuition 54.26 | 1 | present | a second one | the first one |

The two systems differ here because of a setting, not because of the update. With compositing, opening a window waits for this task ([Compositing](../06_graphics/compositing.md) explains what it does); without it, there is one part fewer that can stop the desktop. On a machine that freezes this makes an easy experiment: switch off the compositing effects and watch whether the behavior changes.

---

## Services of the Startup

| Process | Pri | Started by | Role |
|---|---|---|---|
| `« IPrefs »` | 0 | Startup-Sequence | reads the preferences in `ENV:Sys` and applies them, also after each change |
| `DST watcher` | 0 | timezone.library, on `IPrefs` | switches between standard and daylight saving time |
| `datatypes.library` | 0 | datatypes.library, on `IPrefs` | up to 20 short processes of this name appear during the boot, one remains |
| `application.library messageserver` | 0 | application.library | a **task** with 4000 bytes of stack; frees returned messages |
| `ConClip` | 0 | Startup-Sequence | clipboard for console windows |
| `RexxMaster` | 4 | Startup-Sequence (`RexxMast`) | ARexx server |
| `string.gadget server` | 1 | string.gadget, on `ramlib` | known from the name only |
| `texteditor.gadget Clipboard Server` | 1 | texteditor.gadget, on `ramlib` | known from the name only |
| `select.gadget prefs` | 0 | select.gadget, on `ramlib` | known from the name only |
| `Camd Wait Proc` | 5 | camd.library, on `ramlib` | MIDI |

The process name of IPrefs really contains the characters « and » (Latin-1 0xAB and 0xBB), so `FindTask("IPrefs")` returns `NULL`.[^startup]

### Network

`AddNetInterface` in `S:Network-Startup` opens bsdsocket.library, and the library starts four processes, all with priority 0. Their parent is the Shell of `Network-Startup`, which has ended by then.[^net]

| Process | Role |
|---|---|
| `TCP/IP Log` | log output |
| `TCP/IP Configuration` | setup of interfaces, DHCP |
| `TCP/IP Superserver` | starts servers on demand, like inetd |
| `TCP/IP Control` | the control process of the stack |

The driver task `P50x0 Ethernet` runs at priority 20 and the protocol stack at 0. A program that calculates at priority 1 or higher should therefore keep the driver running and the protocols waiting; we concluded this from the numbers and did not test it.

### Workbench

| Process | Pri | Role |
|---|---|---|
| `Workbench` | 1 | the desktop; started by `LoadWB` |
| `Workbench DosList Notify` | 1 | learns from `dos_signal_server` that a volume came or went |
| `Workbench Clipboard Server` | 1 | clipboard |
| `AmiDock`, `AsyncWB`, `DefIcons`, `ContextMenus`, `NotificationServer` | 0 | started at the end of the boot, parent `Workbench` |
| `ClickToFront` | 21 | the same, but above `input.device` |

`AsyncWB` exists so that copying does not stop the `Workbench` process.[^wb]

**A priority is a momentary value.** In one session of an Update 1 system the priority of `Workbench` jumped between 1 and −120 several times per second. In a later session of the same system it stayed at 1, as it always did under Update 2. The process was waiting in its main loop both times, and who changes the value was not found.[^wbpri] While it is −120, any busy program at priority 0 or even −1 stops the desktop. Read a priority several times before you draw a conclusion.

---

## Differences Between Update 1 and Update 2

| Process | Update 1 (53.89) | Update 2 (54.30) |
|---|---|---|
| `Exec Command and Control`, 8 DMA tasks | absent | new |
| `dos_appdir_server` | PID 5, −120 | absent |
| `appdir envarc manager` | absent | −50, from appdir-handler 54.17 |
| `ELF Collector` | started by `Initial CLI`, stack 65528 | started with dos.library, stack 69624 |
| `ramlib.support` | −1 | −2 |
| `dos_filedir_notify` | stack 16376 | stack 20472 |
| `ENV` handler | stack 16376; a `CON:` window waits for it | stack 32760; a `CON:` window does not |

The rest of the update is in [What FE Update 2 Changed](../00_overview/update2_changes.md).

### Update 3

With Update 3 (exec 54.57) two processes have a new priority: `ELF Collector` −5 instead of 0, and `dos_filedir_notify` 4 instead of 5. The other tasks of the kernel, of dos.library and of the desktop kept their names and priorities; what they wait for and what they block was not compared.[^u3]

If the list shows `bootkeyboard.usbfd` (priority 5) and `bootmouse.usbfd` (15), but no `USB stack Process`, `hid.usbfd`, `HID Keyboard` or `HID Mouse`, the full USB stack probably did not take over from the simple boot drivers. We saw this after the stack had crashed during a boot ([U1](../13_diagnostics/known_defects.md#u1-long-lines-in-usb-driver-descriptions)).

---

## How to List the Tasks

The example in [From Startup to Workbench](../02_boot/startup_to_workbench.md) prints all processes in the order of their creation, with the parents. `ProcessScan()` sees processes only. Plain tasks, such as `USB stack` or `compose.task`, are in the lists of ExecBase, and reading those needs `Disable()`; see [Looking Inside a Running System](../13_diagnostics/live_inspection.md).

Three things together tell who created a task: the parent ID, the line `_impl_AddTask` in the boot log, and the module that contains the address where the task waits.

If you want to repeat the suspension test, do it on a system without unsaved work. `SuspendTask()` stops the victim wherever it is, also while it holds a semaphore. If your test program then needs that semaphore, nobody is left to restart the victim. So call nothing but `CreateNewProcTags()` and `Delay()` between `SuspendTask()` and `RestartTask()`, and try the operations in the child process.

---

## Still Unknown

- What happens when `USB stack`, an `EHCI` task or a TCP/IP process crashes.
- How much differs on other machines. A real X5000 runs the same binaries, so the roles should be the same there, plus the tasks of additional drivers. The emulated Pegasos II and Sam460ex run two tasks that the X5000 kernel does not start: the process `pager` (priority 9) and the task `page_sweep` (12); see [Memory System Internals](memory_system_internals.md#why-the-x5000-never-pages).

---

## References

- SDK 54.25: `dos/dosextens.h`; `exec.doc` (`SuspendTask`, `RestartTask`), `dos.doc` (`ProcessScan`, `GetPID`), `ramlib.doc`, `appdir-handler.doc`
- Disassembly of the kernels 53.89 and 54.30, dos.library 53.158 and 54.112, elf.library, ramlib, mounter.library, usbsys.device, workbench.library
- x5000-emu, `docs/os4-pager-deadlock.md`

## See Also

- [Tasks and Scheduling](tasks_and_scheduling.md)
- [Inside dos.library](../05_dos/dos_internals.md)
- [NGFileSystem From the Inside](../05_dos/ngfs.md)
- [Input Path](../08_gui/input_path.md)
- [From Startup to Workbench](../02_boot/startup_to_workbench.md)
- [Resident Modules](../02_boot/resident_modules.md)
- [Crash Logs](../13_diagnostics/crash_logs.md)
- [Looking Inside a Running System](../13_diagnostics/live_inspection.md)

[^parents]: Parent IDs and the order in the boot log (`debuglevel=7`), read from two running systems on the emulated X5000, exec 53.89 and 54.30. The diagram shows 54.30. Both kernels carry a patch of the pager and the alert code (x5000-emu, `docs/os4-pager-deadlock.md`), which does not touch the tasks listed here.
[^suspend]: Tested on the emulated X5000 with exec 53.89 and 54.30 unless a row names one; `compose.task` on 53.89 only. 17 to 19 operations were tried for each task. The victim was then restarted, and every blocked operation continued and ended normally.
[^fs]: The process of the boot file system was suspended in both systems, `NGFileSystem` and `SmartFilesystem`. The delay of 1.5 s is from the disassembly of NGFileSystem; that new files stay in memory meanwhile is our conclusion.
[^kernel]: Priorities and stacks read from the running system, exec 54.30; roles from the disassembly.
[^reaper]: Tried on the emulated X5000, exec 54.30. Who writes which part of the report was read in the disassembly.
[^ecc]: The loop was read in the disassembly of 54.30. A test message came back at once. Autodocs and headers were searched for the port name.
[^dos]: PIDs and priorities from the running systems, roles from the disassembly of dos.library, elf.library and ramlib.
[^ramlib]: The replacement was read in the disassembly of ramlib in both versions; `OpenLibrary()` and `OpenDevice()` are the documented ones, `ramlib.doc`.
[^drivers]: Emulated X5000, exec 54.30; names and priorities are the same with 53.89.
[^handlers]: Emulated X5000, exec 54.30 unless a row is marked U1. `SFS DosList handler` was seen in the Update 1 system; the Update 2 system has no SFS partition.
[^compose]: Both emulated X5000 systems, with a test program that opened and closed the screen. That a missing dependency makes the desktop more robust is our reasoning.
[^startup]: Names and priorities from the running system, roles from strings and code of the modules.
[^net]: Processes from the running system; the roles are taken from their names and the strings of bsdsocket.library.
[^wb]: Emulated X5000, names and priorities from the running system.
[^wbpri]: The later session was watched for 6 seconds. No module of that system disk contains a direct call with this constant, and the two systems start different commodities.
[^u3]: One list from the emulated X5000 with exec 54.57, compared with Update 2 by name and priority. That the boot drivers are a sign of a stack that did not take over is our conclusion.
[^waitmasks]: Task list of an idle emulated X5000 with exec 53.89, read with the task script of x5000-emu from the stopped guest; `tools/os4probe.py` and `taskstack.py` of [Live Inspection](../13_diagnostics/live_inspection.md) print the same field. The names of the bits: `dos/dos.h` (`SIGBREAKF_CTRL_C` 0x1000 to `SIGBREAKF_CTRL_F` 0x8000) and `exec/tasks.h` (`SIGF_SINGLE` 0x10, `SIGF_DOS` 0x100).
