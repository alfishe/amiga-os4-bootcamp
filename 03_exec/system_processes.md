[← Home](../README.md) · [Exec](README.md)

# System Processes — Who Runs, Who Started It, What Stops Without It

> **Type**: reference
> **Applies to**: AmigaOS 4.1 FE Update 2 with hotfix (exec 54.30, dos 54.112); differences to Update 1 (exec 53.89, dos 53.158) are marked. Measured on the emulated AmigaOne X5000

## Overview

An idle Workbench has more than 90 tasks and processes, and most of them were not started by the user. This article lists them by the module that creates them: name, priority, what the task waits for, and which operation stops when the task no longer runs. The names are those that a task monitor, a crash log or the serial log shows. How tasks work is explained in [Tasks and Scheduling](tasks_and_scheduling.md), the order in which they appear in [From Startup to Workbench](../02_boot/startup_to_workbench.md).

## How This List Was Made

- **Inventory** `[Live]`: both task lists of ExecBase, with priority, wait mask, stack bounds, and for processes `pr_ProcessID`, `pr_ParentID` and `pr_Flags`, read from the memory of two running guests.
- **Creator** `[Live]` `[RE]`: the parent ID, the line `_impl_AddTask` in the boot log, and the module that contains the address where the task waits.
- **What stops** `[Live]`: one task at a time was stopped with `SuspendTask()` for up to 0.8 s. Meanwhile a second process tried 17 to 19 ordinary operations: open a library from disk, read and write files, open a window, post an input event, start a command and so on. The victim was then restarted. Every blocked operation continued and ended normally.

The last method answers a limited question. "Not blocked" means: *none of these operations needs this task within that time*. A crash can also do damage that a suspension cannot, such as a semaphore that is never released or memory left half changed. Where a table says "nothing blocked", read it in that sense.

Three rules make the list readable:

1. **A parent ID of 0 means "started by a task", not "started by nobody".** Processes from drivers and Kickstart modules have it.
2. **The parent is often gone.** `Initial CLI` (process 6) starts the file systems, `ramlib`, `reaper.task`, `IPrefs`, `Workbench` and more, and ends when the Startup-Sequence is finished. Their `pr_ParentID` is still 6 `[Live]`.
3. **The parent is not always the owner.** A library that is loaded from disk is initialized on the process `ramlib`. A server that it starts there has `ramlib` as its parent: `string.gadget server`, `Camd Wait Proc`, `select.gadget prefs` `[Live]`.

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

*`[Live]` exec 54.30: parent IDs and the order in the boot log.*

## Which Tasks Block What

The result of the suspension test, for the tasks that did block something:

| Suspended | Blocked | Still worked |
|---|---|---|
| `ramlib` | `OpenLibrary()` of a library that is not in memory | `OpenLibrary()` of a loaded library; everything else |
| `input.device` | an input event sent with `IND_WRITEEVENT`; the keyboard stops too, and with it Ctrl-Amiga-Amiga `[Live]`; the mouse uses the same task `[Inferred]`. See [Input Path](../08_gui/input_path.md#what-happens-when-one-station-stops) | files, new windows, new commands |
| `p5020sata.device Port 0` | a read from the system disk that is not in the cache | reads from the cache |
| `dos_filedir_notify` | file notification (`StartNotify()`) | the change of the file itself |
| `dos_signal_server` | notification of changes of the DosList | the change of the DosList itself |
| `reaper.task` | the Grim Reaper window for a crashed program | all operations of the test |
| `Exec Command and Control` (54.30) | a reply from its own port, which no program needs | all operations of the test |
| `ENV` handler, only Update 1 | opening a `CON:` window | reading a variable with `GetVar()` |
| `compose.task`, only with compositing | opening a window, therefore also a `CON:` window | files, libraries, commands |

`[Live]`, exec 53.89 and 54.30 unless a row names one. `compose.task` was tested on 53.89 only.

What did **not** block is just as informative:

- **File systems.** The process of the boot file system was suspended, `NGFileSystem` as well as `SmartFilesystem`. Files were read, created, written and deleted all the same. The reason is the [vector port](../05_dos/handlers_and_filesystems.md): DOS calls the functions of the file system directly, and they run on the process that asked. The handler process is needed for start, end and old-style packets. For NGFileSystem it has one more duty: it writes the changes to the disk, 1.5 s after the last one `[RE]`. While it is suspended, new files exist in memory only `[Inferred]`; see [NGFileSystem From the Inside](../05_dos/ngfs.md#one-write-from-the-call-to-the-disk). The same is true for `RAM:`, `ENV:` and `APPDIR:`.
- **`Workbench`.** Windows, commands and files of others do not need it. A dead Workbench is an empty or frozen desktop, not a dead system.
- **`ramlib.support`, `ELF Collector`, `dos_lock_handler`, `dos_nbmd_process`.** They do delayed work. Their loss shows late or never.

A consequence for diagnosis: a machine whose mouse pointer moves and whose windows can be dragged, but where programs that need a library from disk no longer start, may have lost only `ramlib` or the disk driver. See [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md).

## Kernel

| Task | Pri | Stack | Waits for | Role and creator |
|---|---|---|---|---|
| `idle.task` | −128 | 4096 | never waits | runs when nobody else can; kernel resident |
| `exec.task` | | | | temporary: initializes the residents, removes itself when dos.library has started |
| `reaper.task` | 10 | 32760 | 3 signals | **a process.** Receives crashed tasks and starts `SYS:System/GrimReaper` for each; kernel resident of the AFTERDOS pass |
| `Exec Command and Control` | 30 | 16384 | port `ECC_COM_PORT` | only 54.30: resident "Command and Control Launch" 54.1 |
| `DMA1 Channel 1 Handler` to `DMA2 Channel 4 Handler` | 0 | 16384 | 2 signals | only 54.30: 8 tasks of fsldma.resource 53.4, one per DMA (direct memory access) channel of the processor |

`[Live]` for priority and stack, `[RE]` for the role.

**`Exec Command and Control`** has the highest priority of all tasks and an important name. In 54.30 it does nothing yet: the task creates the public port `ECC_COM_PORT` and then runs a loop of `WaitPort()`, `GetMsg()` and `ReplyMsg()` without looking at the message `[RE]`. A test message came back at once `[Live]`. The port is not mentioned in the autodocs or headers of SDK 54.25. Do not send to it.

**`reaper.task`** is the only process that turns a crash into a window. The test on a private guest shows what happens without it `[Live]` exec 54.30: `reaper.task` was suspended, then a program wrote to an unmapped address. The program went into the state `TS_CRASHED` (7) and stayed there, and no window came. After `RestartTask()` for `reaper.task`, a process with the parent `reaper.task` appeared and ran GrimReaper. So a crash without a window does not prove that nothing crashed; the serial log of the debug kernel still has the line about the fatal exception, because the kernel writes that itself. The long report with registers comes from `reaper.task` `[RE]`, see [Exceptions](interrupts_and_exceptions.md) and [Kernel Debug Output](../13_diagnostics/kernel_debug_output.md).

**The DMA tasks** wait for work from programs that use fsldma.resource. No other installed module in `Kickstart`, `Devs`, `Libs` and `L` of the examined system names this resource `[RE]`.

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

`[Live]`; roles `[RE]`. The four or five `dos_…` processes carry the flag `PRF_SERVERPROCESS`, and [Inside dos.library](../05_dos/dos_internals.md#the-server-processes) explains their work.

- **`ramlib`** is one process for the whole system. All loads from disk pass through it one after another. A library whose init code waits, for example for a requester or for another task that itself opens a library, holds back every later `OpenLibrary()` from disk. This follows from the design `[Inferred]`; the test above showed the effect with a suspended `ramlib`. The process does not sit inside exec: it replaces eight methods of the exec interface with its own at the start, through `SetMethod()` `[RE]` ramlib of both versions; `OpenLibrary()` and `OpenDevice()` are the documented ones `[AutoDoc]` `ramlib.doc`.
- **`ELF Collector`** does not wait for a signal. It runs a loop with `Delay(25)` `[RE]`, so it wakes up twice a second for as long as the system runs.

## Drivers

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
| `Mounter Companion Process` | −1 | 65528 | mounter.library: loads file systems from `L:`. In both boot logs it appears directly after `USB stack Process`; what triggers it was not traced |
| `Mounter GUI` | 0 | 81912 | mounter.library: a commodity with a window |
| `diskimage.device unit n` | 4 | 81912 | diskimage.device; parent is the file system that opened the unit |
| `P50x0 Ethernet` | 20 | 4096 | p50x0_eth.device |

`[Live]` exec 54.30; the names and priorities are the same with 53.89. Drivers of other boards have other names.

Three names appear in the boot log and then vanish: `USB Fkt Init`, `USB FD fkt start` and `USB FD ifc start`. The first ends after it has set up a device. The other two are **renamed**: a task that is added as `USB FD fkt start` is later found as `hub.usbfd`, at the same address `[Live]`. Search a log for the address, not only for the name.

`P50x0 Ethernet` has 4096 bytes of stack and no guard page, because its driver adds it with `CreateTaskTags()` or a stack of its own and not as a process. How close it comes to this limit was not measured. See [Stacks](tasks_and_scheduling.md#stacks).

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
| `SFS DosList handler` | 19 | 32760 | the first `SmartFilesystem` process; seen in Update 1 only, because the Update 2 system has no SFS (SmartFilesystem) partition |

`[Live]` exec 54.30 unless marked.

**Many `CON` processes are normal.** Every program that is started from the desktop and opens a console has one, even when no window is visible: `CON/con-handler` with the parent `AmiDock`, `DefIcons`, `ContextMenus`, `NotificationServer` and so on. The Update 2 guest had nine of them with one Shell window open. A visible console window adds `WinFrame 1 Process` from console.device with priority 5 and a stack of 256 KB `[Live]`.

## Graphics

| Task | Pri | Stack | Created by |
|---|---|---|---|
| `compose.task` | 1 | 32768 | intuition.library, one per screen with compositing |
| `bootimage` | | 16384 | module `bootimage`, temporary: the picture during the boot; ends when Workbench opens its screen |

A system without `compose.task` is not broken. The task belongs to a screen that has `SA_Compositing`. The test on both guests `[Live]`:

| Guest | `SA_Compositing` of the Workbench screen | `compose.task` on the desktop | While a screen with `SA_Compositing, TRUE` was open | After closing it |
|---|---|---|---|---|
| Update 2, intuition 54.28 | 0 | none | created | gone |
| Update 1, intuition 54.26 | 1 | present | a second one | the first one |

So the difference between the two guests is a setting, not a change of the update. What the task does is explained in [Compositing](../06_graphics/compositing.md). With it, opening a window waits for this task; without it, there is no such dependency. That is one part less that can stop the desktop, and an easy experiment on a machine that freezes: switch off the compositing effects and watch whether the behavior changes `[Inferred]`.

## Services of the Startup

| Process | Pri | Started by | Role |
|---|---|---|---|
| `« IPrefs »` | 0 | Startup-Sequence | reads the preferences in `ENV:Sys` and applies them, also after each change |
| `DST watcher` | 0 | timezone.library, on `IPrefs` | switches between standard and daylight saving time |
| `datatypes.library` | 0 | datatypes.library, on `IPrefs` | up to 20 short processes of this name appear during the boot, one remains |
| `application.library messageserver` | 0 | application.library | a **task** with 4000 bytes of stack; frees returned messages |
| `ConClip` | 0 | Startup-Sequence | clipboard for console windows |
| `RexxMaster` | 4 | Startup-Sequence (`RexxMast`) | ARexx server |
| `string.gadget server` | 1 | string.gadget, on `ramlib` | role from the name only |
| `texteditor.gadget Clipboard Server` | 1 | texteditor.gadget, on `ramlib` | role from the name only |
| `select.gadget prefs` | 0 | select.gadget, on `ramlib` | role from the name only |
| `Camd Wait Proc` | 5 | camd.library, on `ramlib` | MIDI |

`[Live]`; roles `[RE]` from strings and code. The process name of IPrefs really contains the characters « and » (Latin-1 0xAB and 0xBB): `FindTask("IPrefs")` returns `NULL` `[Live]`.

### Network

`AddNetInterface` in `S:Network-Startup` opens bsdsocket.library, and the library starts four processes, all with priority 0 `[Live]`:

| Process | Role, from the name and the strings of the library `[RE]` |
|---|---|
| `TCP/IP Log` | log output |
| `TCP/IP Configuration` | setup of interfaces, DHCP |
| `TCP/IP Superserver` | starts servers on demand, like inetd |
| `TCP/IP Control` | the control process of the stack |

They have the ended Shell of `Network-Startup` as their parent. With the driver task `P50x0 Ethernet` at priority 20 and the stack at 0, a program that calculates at priority 1 or higher keeps the driver running and the protocol processes waiting `[Inferred]`. What happens when one of them dies was not tested.

### Workbench

| Process | Pri | Role |
|---|---|---|
| `Workbench` | 1 | the desktop; started by `LoadWB` |
| `Workbench DosList Notify` | 1 | learns from `dos_signal_server` that a volume came or went |
| `Workbench Clipboard Server` | 1 | clipboard |
| `AmiDock`, `AsyncWB`, `DefIcons`, `ContextMenus`, `NotificationServer` | 0 | started at the end of the boot, parent `Workbench` |
| `ClickToFront` | 21 | the same, but above `input.device` |

`[Live]`. `AsyncWB` exists so that copying does not stop the `Workbench` process.

**A priority is a momentary value.** In one session of the Update 1 guest the priority of `Workbench` changed between 1 and −120 several times per second. In a later session of the same system it stayed at 1 for the 6 seconds of the test, as it always did in the Update 2 guest `[Live]`. The process was waiting in its main loop both times. Which program does this was not found: no module of that system disk contains a direct call with this constant `[RE]`, and the two systems start different commodities. While the value is −120, any busy program at priority 0 or even −1 stops the desktop. Read a priority several times before you draw a conclusion.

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

`[Live]`. The rest of the update is in [What Update 2 Changed](../00_overview/update2_changes.md).

### Update 3

One list was taken from a system with Update 3 (exec 54.57, emulated X5000) and compared with Update 2 by name and priority only `[Live]`. Two processes have a new priority: `ELF Collector` −5 instead of 0, and `dos_filedir_notify` 4 instead of 5. The other tasks of the kernel, of dos.library and of the desktop are the same. In this boot the full USB stack had crashed ([U1](../13_diagnostics/known_defects.md#u1-long-lines-in-usb-driver-descriptions)). `USB stack Process`, `hid.usbfd`, `HID Keyboard` and `HID Mouse` were therefore missing from the list, and the simple drivers `bootkeyboard.usbfd` (priority 5) and `bootmouse.usbfd` (15) were still at work. These two tasks are a sign that the full stack did not take over `[Inferred]`.

## Looking for Yourself

- The example in [From Startup to Workbench](../02_boot/startup_to_workbench.md) prints all processes in the order of their creation, with the parents.
- `ProcessScan()` sees processes only. Plain tasks, such as `USB stack` or `compose.task`, are in the lists of ExecBase. Reading them needs `Disable()`; see [Live Inspection](../13_diagnostics/live_inspection.md).
- Do not try the suspension test on a system with unsaved work. `SuspendTask()` stops the victim wherever it is, also while it holds a semaphore. If your test program then needs that semaphore, nobody is left to restart the victim. The test program used here called only `CreateNewProcTags()` and `Delay()` between the two calls, and tried the operations in the child process.

## Unknown or Not Tested

- All tests ran in the emulator. On a real X5000 the same binaries run, so the roles should be the same; a check would be to print the list there and compare it. Additional drivers will add tasks.
- What happens when `USB stack`, an `EHCI` task or a TCP/IP process crashes.
- Who changes the priority of `Workbench` in the Update 1 guest.
- The purpose planned for `Exec Command and Control`.
- What the tasks wait for and what they block with 54.57. Only names and priorities were compared, see [Update 3](#update-3).
- Other machines were not compared in full. Two names are missing here on purpose: the process `pager` (priority 9) and the task `page_sweep` (12) run on the emulated Pegasos II and Sam460ex, but the X5000 kernel does not start them `[Live]` `[RE]`; see [Memory System Internals](memory_system_internals.md#descriptors).

## References

- Task lists, process structures and boot logs of both guests, `debuglevel=7` `[Live]`; both kernels carry a patch of the pager and the alert code (x5000-emu, `docs/os4-pager-deadlock.md`), which does not touch the tasks listed here
- Disassembly of the kernels 53.89 and 54.30, dos.library 53.158 and 54.112, elf.library, ramlib, mounter.library, usbsys.device, workbench.library `[RE]`
- SDK 54.25: `dos/dosextens.h`; `exec.doc` (`SuspendTask`, `RestartTask`), `dos.doc` (`ProcessScan`, `GetPID`), `ramlib.doc`, `appdir-handler.doc`

## See Also

- [Tasks and Scheduling](tasks_and_scheduling.md)
- [Inside dos.library](../05_dos/dos_internals.md)
- [NGFileSystem From the Inside](../05_dos/ngfs.md)
- [Input Path](../08_gui/input_path.md)
- [From Startup to Workbench](../02_boot/startup_to_workbench.md)
- [Resident Modules](../02_boot/resident_modules.md)
- [Crash Logs](../13_diagnostics/crash_logs.md)
- [Live Inspection](../13_diagnostics/live_inspection.md)
