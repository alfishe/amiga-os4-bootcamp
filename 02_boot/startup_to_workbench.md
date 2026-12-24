[← Home](../README.md) · [Boot Sequence](README.md)

# From Startup to Workbench — Who Starts What, and in Which Order

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE Update 2 with hotfix (exec 54.30, dos 54.112, Startup-Sequence 53.12); differences to Update 1 (exec 53.89, Startup-Sequence 53.11) are marked. Measured on the emulated AmigaOne X5000; other machines and Update 3 where stated

## Overview

Put a program with an icon into `SYS:WBStartup`, reboot, and it may not start. No message appears. The drawer is the documented place for such programs, and the code that reads it still exists. On a normal Final Edition system it is not reached, because a preferences file has taken its place.

The desktop is full of such details, because it is not built by one program. A script of some 30 commands runs from top to bottom. Some commands do their work and end. Others leave a process behind, or send a signal to a driver that has been waiting since the Kickstart. A few start something in the background, and nobody waits for the result. There is no service manager that knows which part depends on which.

This article follows the boot from the first Shell to the programs of the desktop. The part before it, from the disk driver to `Initial CLI`, is described in [The DOS Boot](dos_boot.md). What the processes do later, and what stops when one is missing, is in [System Processes](../03_exec/system_processes.md).

## The Sequence

```mermaid
sequenceDiagram
    participant S as Initial CLI
    participant I as IPrefs
    participant U as USB stack Process
    participant N as network shell
    participant W as Workbench
    Note over S: AFTERDOS residents, basic assigns
    Note over S: SetPatch, assigns,<br/>monitors, datatypes
    S->>I: IPrefs
    Note over I: timezone, datatypes, fonts
    Note over S,I: when IPrefs returns<br/>to the script is not known
    S->>U: USBCtrl START, returns at once
    par script
        Note over S: Mount, one entry<br/>after another
    and USB
        Note over U: function drivers from disk<br/>replace the simple ones
    end
    Note over S: ConClip, RexxMast
    Note over S: User-Startup:<br/>the script waits for its end
    S->>N: Run Network-Startup, returns at once
    S->>W: LoadWB, returns at once
    par network
        Note over N: four TCP/IP processes,<br/>then the Ethernet driver
    and desktop
        Note over W: wbstartup.library,<br/>then its programs
    and script
        Note over S: Run SoundPlayer,<br/>EndCLI ends the process
    end
```

Blocks marked `par` run at the same time, so the order between their parts can change from boot to boot. In the log, the four TCP/IP processes appeared before `Workbench`, and the task of the Ethernet driver after it. *Order from the boot log of exec 54.30, emulated X5000 `[Live]`. The picture shows no durations.*

## Phase 1: Before the First Command

`Initial CLI` is process 6. It is an ordinary Shell with an unusual start. Before it reads the script it does the following `[Live]` `[RE]` dos 54.112:

1. It starts the file systems of the boot disk and the first `CON:` and `RAW:` handlers.
2. It initializes the residents of the AFTERDOS pass. In the log appear: the disk-based parts of newlib.library, `reaper.task`, petunia.library, `ramlib`, `ram-handler`, `env-handler`.
3. It creates assigns that the script itself needs. The strings of dos.library name `ENVARC:` (`SYS:Prefs/Env-Archive`), `LOCALE:`, `CLASSES:` and `SObjs:` (`SYS:SObjs`).
4. It opens the script `S:Startup-Sequence` with a console of this kind: `CON:///-1/AmigaDOS/Auto/Close/Simple/NoHistory`. `Auto` means that the window opens at the first output. A clean boot therefore shows no window.

A [diagram](dos_boot.md#doslibrary-starts) shows which task or process does which step.

From step 2 on, libraries can be loaded from disk, because `ramlib` exists. Before that, every library must be in the Kickstart.

## Phase 2: The Script

The standard `S:Startup-Sequence` 53.12 (26.6.2017), in order `[Live]`:

| Step | Command | Waits? | Leaves behind |
|---|---|---|---|
| 1 | `SetPatch QUIET WAITFORVALIDATE` | yes, until the volumes are valid | patches |
| 2 | `FailAt 21` | | from here on the script survives return codes up to 20 |
| 3 | `Version`, `SetEnv` | yes | `ENV:Workbench`, `ENV:Kickstart` |
| 4 | `MakeDir`, nine `Assign` commands | yes | `T:`, `CLIPS:`, `KEYMAPS:`, `PRINTERS:`, `REXX:`, `HELP:`, `AMISSL:`, `GHOSTSCRIPT:`, `PYTHON:` |
| 5 | `LoadMonDrvs` | yes | screen modes from the monitor files |
| 6 | `AddDataTypes REFRESH QUIET` | yes | the list of datatypes |
| 7 | `IPrefs` | not known, see below | process `« IPrefs »` and its children |
| 8 | `USBCtrl START` | no | `USB stack Process`; keyboard and mouse get their full drivers |
| 9 | `Mount QUIET DEVS:DOSDrivers/~(#?.info)` | yes | one handler process per active entry |
| 10 | `Path` | yes | the search path |
| 11 | `ConClip`, `RexxMast` | until each has detached | one process each |
| 12 | `Execute S:User-Startup` | **yes** | whatever the user wants |
| 13 | `Run ... Execute S:Network-Startup` | no | the network, some time later |
| 14 | `Makelink RAM:Disk.info`, `Path ADD APPDIR:` | yes | |
| 15 | `LoadWB` | no | process `Workbench` |
| 16 | `Run ... SoundPlayer QUIET` | no | the start sound |
| 17 | `EndCLI` | | `Initial CLI` ends |

*Commands `[Live]`. The column "Waits?" combines the script (`Run` or not), the command descriptions on the system disk and the order of processes in the log.*

### What the Commands Do

**`SetPatch`** has little left to patch. It can apply corrections for devices that do not follow the New Style Device rules, from `DEVS:NSDPatch.cfg`. Its more important job is `WAITFORVALIDATE`. After a crash a file system repairs its structures at the next start; the option holds the boot until this has ended, because working on a disk that is being repaired is slow. Ctrl+C or both mouse buttons end the wait. `[AutoDoc]` `Documentation/C/SetPatch.doc`, `[RE]` SetPatch 53.5.

**`LoadMonDrvs`** runs the files in `DEVS:Monitors`. A monitor file belongs to a graphics card: the tooltype `BOARDNAME` of its icon names it. The chip driver itself does not come from here; `ATIRadeon.chip` was initialized as a Kickstart module long before the first Shell. The monitor files on the Update 2 disk are for other cards than the emulated one, and the log shows only a failed search: `Library "Radeon HD 7700 Series.card" not found`. The desktop came up all the same `[Live]`. The picture shown during the boot is a task of its own, `bootimage`; it ended after the Workbench process had been created `[Live]`.

**`IPrefs`** transports settings: it reads the files in `ENV:Sys` and hands them to the libraries that need them. It stays and does this again after each change. If a setting requires it, IPrefs has the Workbench screen closed and opened again `[AutoDoc]` `Documentation/C/IPrefs.doc`. In the log, its start is followed by timezone.library, application.library, the font engine and about 20 short-lived processes named `datatypes.library` `[Live]`. The entry point is therefore the place where a damaged preferences file or a broken datatype stops the boot `[Inferred]`. Whether `IPrefs` returns to the script before all settings are applied was not determined.

**`USBCtrl START`** does not start the USB stack from nothing. The stack in the Kickstart has already found keyboard, mouse and boot disks with simple drivers. The command tells it that disks exist now. A process appears, reads the descriptions of function drivers from disk, and replaces the simple drivers `[Live]`:

```text
[USB] INFO | "USB stack Process" | "" | Reading FD descriptors...
[USB] INFO | "USB stack Process" | "Rebind FD" | Weak FD "bootkeyboard.usbfd" for Ifc 0x6FEFF910 is being preempted.
[USB] INFO | "USB stack Process" | "Rebind FD" | Weak FD "bootmouse.usbfd" for Ifc 0x6FEFFAD0 is being preempted.
[USB] INFO | "USB stack Process" | "" | USB stack fullbooted
```

In the log of this boot the new drivers were bound several entries of `Mount` later. For this time the keyboard has neither the old nor the new driver. So a key pressed at this moment may be lost `[Inferred]`.

**`Mount`** starts a handler only for entries that ask for it, with `ACTIVATE = 1` or `Mount = 1` in the mount file or `ACTIVATE=1` in the tooltypes of its icon. `TEXTCLIP:` shows that the file counts too: its icon has the tooltype switched off, its file says `Mount = 1`, and it was started `[Live]`. The other names, for example `PRT:`, wait for their first use. Entries for disk images (`ICD0:`, `IDF0:`) and `APPDIR:`, `AUDIO:`, `RANDOM:`, `TEXTCLIP:` and `URL:` got a process during the boot `[Live]`. Each of them adds loading time, see [File System Catalog](../05_dos/filesystem_catalog.md).

**`LoadWB`** returns immediately unless it is called with `DELAY`. The search path of the calling Shell becomes the path of every Shell that is later started from the desktop `[AutoDoc]` `Documentation/C/LoadWB.doc`. This is why all `Path` commands stand before it.

### Changes From 53.11 to 53.12

The two scripts of Update 1 and Update 2 differ in two places `[Live]`:

- `SetPatch` lost the argument `ADDCHIPRAM=2`. This option adds an old-style memory header for programs that read a private list of exec. **Old programs that depend on it fail with the new script.** To get it back, add the argument again.
- `APPDIR:` is no longer part of the fixed path. The script asks with `Assign exists` whether the handler is mounted. In Update 2 it is a file in `L:` with an entry in `DEVS:DOSDrivers`, not a part of dos.library.

### Other Machines and Update 3

The script of the emulated Pegasos II and Sam460ex with Update 2 is the same 53.12, without a different line. The Classic system without an update has 53.11, with commands that native machines lack: `C:ATA3.driver` and `C:BootLoader` at the top, for the start on the 68k, and `BindDrivers` `[Live]`.

The main processes appear in the same order in the logs of the X5000 with Update 2 and Update 3 and of the Pegasos II and Sam460ex with Update 2: `IPrefs`, `USB stack Process`, `ConClip`, `RexxMaster`, `TCP/IP Log`, `Workbench`, `AmiDock` `[Live]`. The archive of Update 3 contains no Startup-Sequence `[RE]`.

## Phase 3: Preferences, `ENV:` and `ENVARC:`

`ENVARC:` is a directory on the disk. `ENV:` holds the values that are valid now. A program in `Prefs` writes to `ENV:` for "Use" and to both for "Save". In Update 2 as in Update 1, `ENV:` is served by the resident `env-handler`, so it works before the script starts, and the script contains no `Copy ENVARC: ENV:` as on 3.x `[Live]`. The versions are 54.18 and 54.5.

This has a practical use. A setting that prevents the desktop from starting is a file under `SYS:Prefs/Env-Archive/Sys`. Boot without the Startup-Sequence, rename that file, and boot again.

## Phase 4: The Network

`S:Network-Startup` 53.2 contains one command: `AddNetInterface QUIET DEVS:NetInterfaces/~(#?.info)`. It opens bsdsocket.library, which starts four processes and the Ethernet driver. With DHCP the command waits up to 60 seconds for an address, unless `TIMEOUT` says otherwise `[AutoDoc]` `Documentation/Roadshow/AddNetInterface.doc`.

The script runs in the background, **at the same time as `LoadWB`**. In the log of 54.30 the four TCP/IP processes appear first, then the Workbench, then the task of the Ethernet driver `[Live]`. So nothing on the desktop may expect a working network at its start. A program that needs one belongs below `AddNetInterface` in the same script, or it must try again; see [bsdsocket.library](../10_networking/bsdsocket.md).

## Phase 5: Workbench and Its Programs

`LoadWB` creates the process `Workbench` with priority 1. In the log follow `Workbench Clipboard Server`, `Workbench DosList Notify`, and then wbstartup.library is loaded from disk. From this moment the extra programs start.

### The List Has Replaced the Drawer

The code of workbench.library 53.62 decides like this `[RE]`:

1. Open wbstartup.library and let it read the list `wbstartup.prefs`. The library looks in `ENV:Sys` first and in `ENVARC:Sys` second (wbstartup.library 53.8).
2. If the list was read, start the programs in it. **The drawer `SYS:WBStartup` is not opened.**
3. Only if that fails, search the drawer as older versions did: find the icons, sort them by the tooltype `STARTPRI`, and respect `DONOTWAIT`.

The live system agrees: its drawer held two programs with icons, and none of them appeared in the boot log or in the process list. All programs that did start were on the list `[Live]`. The description of `LoadWB` still speaks of the drawer.

What a new installation probably starts can be seen in the presets of the system disk. The file there is called `startup.prefs`, is dated 2014 and has the same format; which program reads it was not found. It names AmiDock, AsyncWB, DefIcons, RAWBInfo, ScreenBlankerEngine, ClickToFront, ContextMenus, RinghioServer, DiskImageGUI, and a script for the work after the installation `[Live]`.

Two programs edit the list: `WBStartup` in `Prefs` for the user, and the command `WBStartupCTRL` for scripts and installers, with `ADD <path>`, `REMOVE <name>` and `QUIET`. The command writes to `SYS:Prefs/Env-Archive/Sys/wbstartup.prefs` unless `PATH` names another file `[AutoDoc]` `Documentation/C/WBStartupCTRL.doc`. An entry can be switched off without being deleted: in both guests, exactly the entries with the bit 0x100 in their first word were not started `[Live]`, so this bit probably means "disabled" `[Inferred]`.

Every program on the list becomes a process with the parent `Workbench`. A program with a console output also causes a `CON` handler process; in the Update 2 guest that was the case for five of the nine programs.

## Example: The Boot Order After the Fact

DOS counts process IDs upward by one and does not use an ID twice while the system runs `[Live]` (seen over several hundred processes). So the IDs preserve the order of creation. The program prints all processes sorted by ID, with the name of the parent. It was run on both systems.

```c
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <dos/dosextens.h>
#include <exec/exec.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <utility/hooks.h>

#define MAX_PROCS 512

struct Entry
{
    uint32 pid;
    uint32 parent;
    int32  pri;
    char   name[40];
};

struct Table
{
    uint32       used;
    struct Entry entry[MAX_PROCS];
};

/* Called with the process list locked: copy, and nothing else. */
static int32 collect(struct Hook *hook, APTR user, struct Process *proc)
{
    struct Table *t = hook->h_Data;
    struct Entry *e;

    (void)user;
    if (t->used == MAX_PROCS)
        return 1;                       /* nonzero ends the scan */

    e = &t->entry[t->used++];
    e->pid    = proc->pr_ProcessID;
    e->parent = proc->pr_ParentID;
    e->pri    = proc->pr_Task.tc_Node.ln_Pri;
    if (proc->pr_Task.tc_Node.ln_Name != NULL)      /* the table was cleared */
        strncpy(e->name, proc->pr_Task.tc_Node.ln_Name, sizeof(e->name) - 1);
    return 0;
}

static int by_pid(const void *a, const void *b)
{
    const struct Entry *x = a, *y = b;
    return (x->pid > y->pid) - (x->pid < y->pid);
}

static const char *name_of(const struct Table *t, uint32 pid)
{
    uint32 i;

    if (pid == 0)
        return "-";
    for (i = 0; i < t->used; i++)
        if (t->entry[i].pid == pid)
            return t->entry[i].name;
    return "(ended)";
}

int main(void)
{
    struct Table *t = IExec->AllocVecTags(sizeof(*t), AVT_ClearWithValue, 0, TAG_DONE);
    struct Hook  *hook;
    uint32        i;

    if (t == NULL)
        return RETURN_FAIL;

    hook = IExec->AllocSysObjectTags(ASOT_HOOK,
                                     ASOHOOK_Entry, collect,
                                     ASOHOOK_Data,  t,
                                     TAG_DONE);
    if (hook != NULL)
    {
        IDOS->ProcessScan(hook, NULL, 0);
        IExec->FreeSysObject(ASOT_HOOK, hook);

        qsort(t->entry, t->used, sizeof(t->entry[0]), by_pid);
        for (i = 0; i < t->used; i++)
            printf("%4lu %4ld  %-34s %s\n", t->entry[i].pid, t->entry[i].pri,
                   t->entry[i].name, name_of(t, t->entry[i].parent));
    }
    IExec->FreeVec(t);
    return RETURN_OK;
}
```

An excerpt from Update 2 (54.30), columns ID, priority, name, parent `[Live]`:

```text
   4    5  dos_filedir_notify                 -
   5    0  ELF Collector                      -
   7   10  DH0/NGFileSystem 54.34             (ended)
  12   10  reaper.task                        (ended)
  14    1  ramlib                             (ended)
  20    0  « IPrefs »                         (ended)
  43    0  USB stack Process                  -
  46    5  APPDIR/appdir-handler 54.17        (ended)
  64    0  ConClip                            (ended)
  68    0  TCP/IP Log                         (ended)
  72    1  Workbench                          (ended)
  79    0  AmiDock                            Workbench
```

How to read it:

- **`(ended)` with ID 6 behind it is the script.** `Initial CLI` was number 6 and is gone.
- **`-` means parent 0**: the creator was a task, thus a driver or a Kickstart module.
- **Gaps are short-lived processes.** Between 22 and 42 lie the datatype processes.
- **The network number 68 before Workbench 72** shows how close the two run. Another boot can give another order.
- Plain tasks do not appear, because they have no ID.

The hook copies and does nothing else. `ProcessScan()` holds the list for this time, and during it no process can start or end `[AutoDoc]` `dos.doc/ProcessScan`.

## Which Step Is Guilty?

When the desktop does not appear, what you see tells you how far the script came:

| Observation | Last step that worked | Look at |
|---|---|---|
| Boot picture, disk activity, no window | `SetPatch` waits for validation | the file system; both mouse buttons end the wait |
| Boot picture stays, no activity | between 5 and 7 | monitor file, a preferences file, a datatype |
| Mouse pointer and empty screen | up to 12 | a command in `S:User-Startup` that does not return |
| Desktop appears, network does not | 15 | `DEVS:NetInterfaces`, the driver |
| Desktop appears, dock and menus missing | 15 | the list of `WBStartup`, wbstartup.library |
| Desktop appears and freezes seconds later | 17 | programs of the list; disable half of them, then the other half |

`[Inferred]` from the order of the steps; these failures were not produced on purpose.

For a closer look, hold Ctrl at the start to skip the Startup-Sequence (see [The DOS Boot](dos_boot.md#bootmenu)) and type the commands one by one. The debug kernel prints each new process, which gives the same answer without a change to the disk, see [Kernel Debug Output](../13_diagnostics/kernel_debug_output.md).

## Where to Add Your Own Program

| Your program | Place | Why |
|---|---|---|
| has a window or needs the desktop | the list of `WBStartup` | the Workbench screen exists |
| sets an assign, a path or a variable | `S:User-Startup` | runs before `LoadWB`, so all Shells inherit it |
| is a server without a window | `S:User-Startup` with `Run >NIL: <NIL:` | the script must not wait |
| needs the network | `S:Network-Startup`, below the command | a comment in the standard file names this place |
| is a device or file system | `DEVS:DOSDrivers` | `Mount` does the rest |
| must be there before the script | Kickstart module | see [Resident Modules](resident_modules.md) |

## Pitfalls

### 1. "It Is in the Drawer, So It Starts"

**Wrong**: an installer copies the program and its icon to `SYS:WBStartup`.

**Why**: with a valid `wbstartup.prefs` the drawer is not read.

**Right**: let the installer run the command that exists for this purpose. It is on the disks of Update 1 and Update 2 (version 53.8). The example follows its description and was not run here:

```sh
WBStartupCTRL ADD SYS:Utilities/Commodities/MyProgram QUIET
```

### 2. A Server That Keeps the Shell

**Wrong**, in `S:User-Startup`:

```sh
MyServer
```

**Why**: `User-Startup` runs in the foreground. `LoadWB` waits until `MyServer` ends.

**Right**:

```sh
Run >NIL: <NIL: MyServer
```

### 3. "User-Startup Runs After the Network"

**Wrong**: start a program in `S:User-Startup` that opens a connection and exits on an error.

**Why**: `Network-Startup` begins **after** `User-Startup`, and in the background.

**Right**: add it at the end of `S:Network-Startup`. The standard file has a comment for it: "Add below this line applications that need a running network" `[Live]`. The program should still survive a failed first attempt, because a cable can be missing.

### 4. Editing the Startup-Sequence

**Wrong**: add commands to `S:Startup-Sequence`.

**Why**: the file belongs to the system. Update 2 has a newer version than Update 1 `[Live]`, and when the file is replaced, your additions are gone `[Inferred]`.

**Right**: use `S:User-Startup`.

## What 3.x and Linux Programmers Get Wrong

- **`BindDrivers` and `Copy ENVARC: ENV:` are gone** from the script. Drivers are found by the Kickstart, and a handler serves `ENV:`. `Documentation/C` still describes `BindDrivers` for classic expansion hardware, but `C:` of the X5000 disks does not contain it `[Live]`.
- **`SetPatch` is not the system update.** The late 3.x versions used it to load new ROM modules. On OS 4 the Kickstart files on the disk are replaced directly.
- **There is no dependency graph.** `Run` is the only form of parallel start, and nothing like `After=network.target` exists.
- **A failed command does not stop the boot.** After `FailAt 21` only return codes from 21 on end the script. The missing part shows up later, in another program.

## What Is Not Known

- How long each phase takes on a real X5000. The order above comes from the emulator; a slower or faster disk can change the order of parts that run in parallel, for example USB and `Mount`.
- When exactly `IPrefs` returns to the script.
- The format of `wbstartup.prefs` beyond what is said above.
- Update 3 beyond the order of the processes.

## References

- Boot log of exec 54.30 and of 53.89, `debuglevel=7`; process lists of both systems `[Live]`
- `S:Startup-Sequence` 53.11 and 53.12, `S:Network-Startup` 53.2 of AmigaOS 4.1 FE `[Live]`
- Command descriptions in `Documentation/C` of the AmigaOS 4.1 disk: `SetPatch.doc`, `LoadWB.doc`, `IPrefs.doc`, `AddDataTypes.doc`, `LoadMonDrvs.doc`, `Mount.doc`, `WBStartupCTRL.doc`; `Documentation/usb/usbstack.doc`
- Disassembly or strings of dos.library 54.112, workbench.library 53.62, wbstartup.library 53.8, SetPatch 53.5, IPrefs 53.29 `[RE]`
- SDK 54.25: `dos/dosextens.h`, `dos.doc` (`ProcessScan`)

## See Also

- [The DOS Boot](dos_boot.md)
- [System Processes](../03_exec/system_processes.md)
- [Input Path](../08_gui/input_path.md)
- [Resident Modules](resident_modules.md)
- [Shell and Scripts](../05_dos/shell_and_scripts.md)
- [USB Stack](../09_devices/usb_stack.md)
- [What Update 2 Changed](../00_overview/update2_changes.md)
