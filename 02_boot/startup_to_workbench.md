[← Home](../README.md) · [Boot Sequence](README.md)

# From Startup to Workbench — Startup-Sequence, Preferences, Network, WBStartup

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE Update 2 with hotfix (exec 54.30, dos 54.112, Startup-Sequence 53.12) on the X5000; differences to Update 1 (exec 53.89, Startup-Sequence 53.11), other machines and Update 3 where stated

## Overview

When AmigaOS has mounted its boot disk, it opens a Shell without a window and lets it run a script, `S:Startup-Sequence`. This script turns a bare system into a usable desktop. It sets paths and names, loads screen modes and preferences, starts USB and the network, and ends with the Workbench, the program that draws the desktop. This article explains each step of the script, where to add a program of your own, and how to find the step at which a start gets stuck.

You should know what a Shell command and an assign are; [Shell and Scripts](../05_dos/shell_and_scripts.md) explains both. The part before the first Shell, from the disk driver to the process `Initial CLI`, is described in [The DOS Boot](dos_boot.md). What the processes do later, and what stops when one is missing, is in [System Processes](../03_exec/system_processes.md).

The desktop is not built by one program. Some 30 commands run from top to bottom. Some do their work and end. Others leave a process behind, or send a signal to a driver that has been waiting since the Kickstart. A few start something in the background, and nobody waits for the result. There is no service manager that knows which part depends on which.

So when the desktop does not come up, or comes up without its network, you have to know who was supposed to start what. A frequent example: you put a program with an icon into the drawer `SYS:WBStartup`, reboot, and it may not start, without any message. The drawer is the documented place for such programs, and the code that reads it still exists. On a normal Final Edition system it is not reached, because [a preferences file has taken its place](#the-list-has-replaced-the-drawer).

---

## The Sequence at a Glance

The diagram shows who starts whom. An arrow that "returns at once" is a start that the script does not wait for:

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

*The order of a boot with exec 54.30. The picture shows no durations.*[^log]

Blocks marked `par` run at the same time, so the order between their parts can change from boot to boot. In our log, the four TCP/IP processes appeared before `Workbench`, and the task of the Ethernet driver after it.

---

## Phase 1: Before the First Command

`Initial CLI` is process 6. It is an ordinary Shell with an unusual start. Before it reads the script it does the following:[^shell]

1. It starts the file systems of the boot disk and the first `CON:` and `RAW:` handlers.
2. It initializes the residents of the AFTERDOS pass. In the log appear: the disk-based parts of newlib.library, `reaper.task`, petunia.library, `ramlib`, `ram-handler`, `env-handler`.
3. It creates assigns that the script itself needs. The strings of dos.library name `ENVARC:` (`SYS:Prefs/Env-Archive`), `LOCALE:`, `CLASSES:` and `SObjs:` (`SYS:SObjs`).
4. It opens the script `S:Startup-Sequence` with a console of this kind: `CON:///-1/AmigaDOS/Auto/Close/Simple/NoHistory`. `Auto` means that the window opens at the first output. A clean boot therefore shows no window.

A [diagram](dos_boot.md#doslibrary-starts) shows which task or process does which step.

From step 2 on, libraries can be loaded from disk, because `ramlib` exists. Before that, every library must be in the Kickstart.

---

## Phase 2: The Script

The column to watch in the standard `S:Startup-Sequence` 53.12 (26.6.2017) is "Waits?". A command that waits can stop the boot; a command that does not wait gives no promise that its work is done.[^script]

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

The picture lists the same 17 steps from top to bottom and shows next to each what it leaves running:

<img src="assets/startup_sequence_lanes.svg" width="980" alt="The 17 steps of the Startup-Sequence from top to bottom, each marked as waiting, returning at once or unknown; to the right one lane per process that stays: IPrefs from step 7, USB stack Process from 8, handlers from 9, ConClip and RexxMaster from 11, the network shell from 13, Workbench from 15; Initial CLI ends at step 17 and the others go on">

*Follow a lane to the lower edge: everything that reaches it is still running when `Initial CLI` has ended. The heights show no durations.*[^lanes]

### SetPatch: Patches and Waiting for the Disks

`SetPatch` has little left to patch. It can apply corrections for devices that do not follow the New Style Device rules, from `DEVS:NSDPatch.cfg`. Its more important job is `WAITFORVALIDATE`. After a crash a file system repairs its structures at the next start; the option holds the boot until this has ended, because working on a disk that is being repaired is slow. Ctrl+C or both mouse buttons end the wait.[^setpatch]

### LoadMonDrvs: Screen Modes

The command runs the files in `DEVS:Monitors`. A monitor file belongs to a graphics card: the tooltype `BOARDNAME` of its icon names it. The graphics driver itself does not come from here; `ATIRadeon.chip` was initialized as a Kickstart module long before the first Shell. Monitor files for the wrong card did no harm on the emulated machine: the log shows only a failed search, `Library "Radeon HD 7700 Series.card" not found`, and the desktop came up.

The picture shown during the boot is a task of its own, `bootimage`. It ended after the Workbench process had been created.

### IPrefs: Applying the Preferences

`IPrefs` transports settings: it reads the files in `ENV:Sys` and hands them to the libraries that need them. It stays and does this again after each change. If a setting requires it, IPrefs has the Workbench screen closed and opened again.

Its start is followed by timezone.library, application.library, the font engine and about 20 short-lived processes named `datatypes.library`. That makes it the likely place where a damaged preferences file or a broken datatype stops the boot. Whether `IPrefs` returns to the script before all settings are applied was not determined.[^iprefs]

### USBCtrl: The Full USB Drivers

`USBCtrl START` does not start the USB stack from nothing. The stack in the Kickstart has already found keyboard, mouse and boot disks with simple drivers. The command tells it that disks exist now. A process appears, reads the descriptions of function drivers from disk, and replaces the simple drivers:

```text
[USB] INFO | "USB stack Process" | "" | Reading FD descriptors...
[USB] INFO | "USB stack Process" | "Rebind FD" | Weak FD "bootkeyboard.usbfd" for Ifc 0x6FEFF910 is being preempted.
[USB] INFO | "USB stack Process" | "Rebind FD" | Weak FD "bootmouse.usbfd" for Ifc 0x6FEFFAD0 is being preempted.
[USB] INFO | "USB stack Process" | "" | USB stack fullbooted
```

In the log of this boot the new drivers were bound several entries of `Mount` later. In between, the keyboard has neither the old nor the new driver, so a key pressed at this moment may be lost.

### Mount and LoadWB

`Mount` starts a handler only for entries that ask for it, with `ACTIVATE = 1` or `Mount = 1` in the mount file or `ACTIVATE=1` in the tooltypes of its icon. `TEXTCLIP:` shows that the file counts too: its icon has the tooltype switched off, its file says `Mount = 1`, and it was started. The other names, for example `PRT:`, wait for their first use. Entries for disk images (`ICD0:`, `IDF0:`) and `APPDIR:`, `AUDIO:`, `RANDOM:`, `TEXTCLIP:` and `URL:` got a process during the boot. Each of them adds loading time, see [File System Catalog](../05_dos/filesystem_catalog.md).

`LoadWB` returns immediately unless it is called with `DELAY`. The search path of the calling Shell becomes the path of every Shell that is later started from the desktop. This is why all `Path` commands stand before it.[^loadwb]

### Changes From 53.11 to 53.12

The two scripts of Update 1 and Update 2 differ in two places:

- `SetPatch` lost the argument `ADDCHIPRAM=2`. This option adds an old-style memory header for programs that read a private list of exec. **Old programs that depend on it fail with the new script.** To get it back, add the argument again.
- `APPDIR:` is no longer part of the fixed path. The script asks with `Assign exists` whether the handler is mounted. In Update 2 it is a file in `L:` with an entry in `DEVS:DOSDrivers`, not a part of dos.library.

### Other Machines and Update 3

The script of the emulated Pegasos II and Sam460ex with Update 2 is the same 53.12, without a different line. The Classic system without an update has 53.11, with commands that native machines lack: `C:ATA3.driver` and `C:BootLoader` at the top, for the start on the 68k, and `BindDrivers`.

The main processes appear in the same order in the logs of the X5000 with Update 2 and Update 3 and of the Pegasos II and Sam460ex with Update 2: `IPrefs`, `USB stack Process`, `ConClip`, `RexxMaster`, `TCP/IP Log`, `Workbench`, `AmiDock`. The archive of Update 3 contains no Startup-Sequence.

---

## Phase 3: Preferences, `ENV:` and `ENVARC:`

`ENVARC:` is a directory on the disk. `ENV:` holds the values that are valid now. A program in `Prefs` writes to `ENV:` for "Use" and to both for "Save". The resident `env-handler` serves `ENV:`, so it works before the script starts, and the script contains no `Copy ENVARC: ENV:` as on 3.x. That holds for Update 1 and Update 2 alike (`env-handler` 54.5 and 54.18).

The diagram shows who writes and who reads the two places during a start:

```mermaid
flowchart TB
    subgraph DISK["Boot volume"]
        ARC["ENVARC: =<br/>SYS:Prefs/Env-Archive"]
    end
    subgraph MEM["Handler"]
        ENV["ENV:, served by the<br/>resident env-handler"]
    end
    CLI["Initial CLI, before<br/>the script"] -->|"creates the assign"| ARC
    PREFS["program in Prefs"] -->|"Use and Save"| ENV
    PREFS -->|"Save only"| ARC
    ENV -->|"ENV:Sys"| IP["IPrefs"]
    IP -->|"hands settings over,<br/>again after each change"| LIBS["libraries, Workbench screen"]
    ENV -->|"ENV:Sys/wbstartup.prefs,<br/>first choice"| WBS["wbstartup.library"]
    ARC -->|"ENVARC:Sys/wbstartup.prefs,<br/>second choice"| WBS
    REP["repair Shell, booted<br/>without the script"] -.->|"rename the<br/>damaged file"| ARC
```

No arrow leads from `ENVARC:` to `ENV:`, because the script has no such step. How the handler takes over the saved values is not documented; not tested here.

This has a practical use. A setting that prevents the desktop from starting is a file under `SYS:Prefs/Env-Archive/Sys`. Boot without the Startup-Sequence, rename that file, and boot again.

---

## Phase 4: The Network Starts in the Background

`S:Network-Startup` 53.2 contains one command: `AddNetInterface QUIET DEVS:NetInterfaces/~(#?.info)`. It opens bsdsocket.library, which starts four processes and the Ethernet driver. With DHCP the command waits up to 60 seconds for an address, unless `TIMEOUT` says otherwise.[^dhcp]

The sequence diagram shows the two branches that begin at steps 13 and 15 of the script:

```mermaid
sequenceDiagram
    participant S as Initial CLI
    participant B as Background Shell
    participant A as AddNetInterface
    participant L as bsdsocket.library
    participant W as Workbench
    S->>B: Run Execute S:Network-Startup, returns at once
    S->>W: LoadWB, returns at once
    par network
        B->>A: AddNetInterface QUIET DEVS:NetInterfaces/...
        A->>L: opens the library
        Note over L: starts TCP/IP Log, Configuration,<br/>Superserver, Control
        Note over L: starts the Ethernet driver
        Note over A: with DHCP: waits up to 60 s<br/>for an address
        Note over B: then the commands below it:<br/>programs that need the network
    and desktop
        Note over W: programs of the WBStartup list<br/>start, with or without a network
    end
```

Nothing connects the two branches. The only place that is certain to come after `AddNetInterface` is the rest of `S:Network-Startup` itself.[^netproc]

The script runs in the background, **at the same time as `LoadWB`**. So nothing on the desktop may expect a working network at its start. A program that needs one belongs below `AddNetInterface` in the same script, or it must try again; see [bsdsocket.library](../10_networking/bsdsocket.md).

---

## Phase 5: Workbench and Its Programs

`LoadWB` creates the process `Workbench` with priority 1. In the log follow `Workbench Clipboard Server`, `Workbench DosList Notify`, and then wbstartup.library is loaded from disk. From this moment the extra programs start.

### The List Has Replaced the Drawer

`WBStartup` is the name of two different things. In this article it is the drawer, the list and the preferences program that decide **which** programs start with the desktop. The structure `struct WBStartup` is something else: the message that Workbench sends to **every** program it starts, also after a double click, and through which the program learns its icon and arguments. That message is a subject of [Processes](../05_dos/processes.md), not of the boot.

Here is the reason for the program that did not start. The code of workbench.library 53.62 decides like this:

1. Open wbstartup.library and let it read the list `wbstartup.prefs`. The library looks in `ENV:Sys` first and in `ENVARC:Sys` second (wbstartup.library 53.8).
2. If the list was read, start the programs in it. **The drawer `SYS:WBStartup` is not opened.**
3. Only if that fails, search the drawer as older versions did: find the icons, sort them by the tooltype `STARTPRI`, and respect `DONOTWAIT`.

As a flowchart, from `LoadWB` to the first program:

```mermaid
flowchart TD
    A["LoadWB"] --> B["process Workbench,<br/>priority 1"]
    B --> C["Workbench Clipboard Server,<br/>Workbench DosList Notify"]
    C --> D["wbstartup.library<br/>loaded from disk"]
    D --> E{"wbstartup.prefs<br/>in ENV:Sys?"}
    E -->|"yes"| G["take the next<br/>entry of the list"]
    E -->|"no"| F{"in ENVARC:Sys?"}
    F -->|"yes"| G
    F -->|"no: no list"| H["search the drawer SYS:WBStartup:<br/>icons, STARTPRI, DONOTWAIT"]
    G --> I{"bit 0x100 in<br/>its first word?"}
    I -->|"set: probably<br/>disabled"| J["not started"]
    I -->|"clear"| K["new process with<br/>the parent Workbench"]
```

The drawer is reached only through the rightmost exit, and a system with a readable list never takes it.

The running system agrees: its drawer held two programs with icons, and neither of them started. All programs that did start were on the list. The description of `LoadWB` still speaks of the drawer.[^list]

What a new installation probably starts can be seen in the presets of the system disk. The file there is called `startup.prefs`, is dated 2014 and has the same format; which program reads it was not found. It names AmiDock, AsyncWB, DefIcons, RAWBInfo, ScreenBlankerEngine, ClickToFront, ContextMenus, RinghioServer, DiskImageGUI, and a script for the work after the installation.

Two programs edit the list: `WBStartup` in `Prefs` for the user, and the command `WBStartupCTRL` for scripts and installers, with `ADD <path>`, `REMOVE <name>` and `QUIET`. The command writes to `SYS:Prefs/Env-Archive/Sys/wbstartup.prefs` unless `PATH` names another file. An entry can be switched off without being deleted. The bit 0x100 in the first word of an entry probably means "disabled": exactly the entries that had it were not started.[^wbctrl]

Every program on the list becomes a process with the parent `Workbench`. A program with a console output also causes a `CON` handler process; in the Update 2 system that was the case for five of the nine programs.

---

## Where to Add Your Own Program

| Your program | Place | Why |
|---|---|---|
| has a window or needs the desktop | the list of `WBStartup` | the Workbench screen exists |
| sets an assign, a path or a variable | `S:User-Startup` | runs before `LoadWB`, so all Shells inherit it |
| is a server without a window | `S:User-Startup` with `Run >NIL: <NIL:` | the script must not wait |
| needs the network | `S:Network-Startup`, below the command | a comment in the standard file names this place |
| is a device or file system | `DEVS:DOSDrivers` | `Mount` does the rest |
| must be there before the script | Kickstart module | see [Resident Modules](resident_modules.md) |

---

## Example: Print the Boot Order

You can ask a running system how it was started. DOS counts process IDs upward by one and does not use an ID twice while the system runs, at least not over several hundred processes that we watched. So the IDs preserve the order of creation. The program prints all processes sorted by ID, with the name of the parent.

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

An excerpt from Update 2 (54.30), columns ID, priority, name, parent:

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

`Initial CLI` was number 6 and is gone, so `(ended)` with ID 6 behind it is the script. A `-` means parent 0: the creator was a task, thus a driver or a Kickstart module. Gaps are short-lived processes; between 22 and 42 lie the datatype processes. Plain tasks do not appear, because they have no ID. The network has number 68 and Workbench 72, which shows how close the two run. Another boot can give another order.

The hook copies and does nothing else. `ProcessScan()` holds the list for this time, and during it no process can start or end.[^scan]

---

## Finding the Step That Stops the Boot

When the desktop does not appear, what you see tells you how far the script came. The table follows from the order of the steps; we have not produced these failures on purpose.

| Observation | Last step that worked | Look at |
|---|---|---|
| Boot picture, disk activity, no window | `SetPatch` waits for validation | the file system; both mouse buttons end the wait |
| Boot picture stays, no activity | between 5 and 7 | monitor file, a preferences file, a datatype |
| Mouse pointer and empty screen | up to 12 | a command in `S:User-Startup` that does not return |
| Desktop appears, network does not | 15 | `DEVS:NetInterfaces`, the driver |
| Desktop appears, dock and menus missing | 15 | the list of `WBStartup`, wbstartup.library |
| Desktop appears and freezes seconds later | 17 | programs of the list; disable half of them, then the other half |

The same table as a decision tree, for the moment when you sit in front of the machine:

```mermaid
flowchart TD
    A{"Does the desktop<br/>appear?"} -->|"no"| B{"Mouse pointer on<br/>an empty screen?"}
    B -->|"yes"| B1["Steps up to 12 worked: a command in<br/>S:User-Startup does not return"]
    B -->|"no, the boot<br/>picture stays"| C{"Disk activity?"}
    C -->|"yes"| C1["Step 1: SetPatch waits for validation;<br/>both mouse buttons end the wait"]
    C -->|"no"| C2["Between steps 5 and 7: monitor file,<br/>preferences file, datatype"]
    A -->|"yes"| D{"What is wrong?"}
    D -->|"no network"| D1["Step 15 worked: look at<br/>DEVS:NetInterfaces and the driver"]
    D -->|"no dock,<br/>no menus"| D2["Step 15 worked: the list of<br/>WBStartup, wbstartup.library"]
    D -->|"freezes after<br/>some seconds"| D3["Step 17 worked: programs of the list;<br/>disable half of them, then the other half"]
```

For a closer look, hold Ctrl at the start to skip the Startup-Sequence (see [The DOS Boot](dos_boot.md#the-boot-menu-and-the-preferred-boot-device)) and type the commands one by one. The Shell that you get lacks the assigns and paths that the script would have set. The debug kernel prints each new process, which gives the same answer without a change to the disk, see [Kernel Debug Output](../13_diagnostics/kernel_debug_output.md).

---

## Best Practices

1. Put your changes into `S:User-Startup`, never into `S:Startup-Sequence`.
2. Start everything that does not end by itself with `Run >NIL: <NIL:`.
3. Add desktop programs with the `WBStartup` preferences or `WBStartupCTRL`, not by copying icons.
4. Let a network program try again instead of expecting a connection at its start.
5. Set paths and assigns before `LoadWB`, so that every Shell inherits them.
6. Change one thing at a time, and remember the Ctrl key at start before you reboot.

---

## Pitfalls

### 1. The Icon in the Unread Drawer

An installer copies the program and its icon to `SYS:WBStartup`, and with a valid `wbstartup.prefs` nobody reads that drawer. Let the installer run the command that exists for this purpose. It is on the disks of Update 1 and Update 2 (version 53.8). The example follows its description and was not run here:

```sh
WBStartupCTRL ADD SYS:Utilities/Commodities/MyProgram QUIET
```

### 2. The Server That Keeps the Shell

`User-Startup` runs in the foreground, so this line stops the boot. `LoadWB` waits until `MyServer` ends:

```sh
MyServer
```

Send it to the background:

```sh
Run >NIL: <NIL: MyServer
```

### 3. The Program That Is Faster Than the Network

`User-Startup` runs before the network. A program in `S:User-Startup` that opens a connection and exits on an error finds no network, because `Network-Startup` begins later and in the background. Add the program at the end of `S:Network-Startup`. The standard file has a comment for it: "Add below this line applications that need a running network". It should still survive a failed first attempt, because a cable can be missing.

### 4. The Edited Startup-Sequence

`S:Startup-Sequence` belongs to the system. Update 2 has a newer version than Update 1, and when an update replaces the file, your additions go with it. Use `S:User-Startup`.

---

## Compared with AmigaOS 3.x and Linux

| Task | AmigaOS 4.1 FE | AmigaOS 3.x | Linux with systemd[^others] |
|---|---|---|---|
| Description of the start | one script, plus `S:User-Startup`, `S:Network-Startup` and the list of `WBStartup` | one script, plus `S:User-Startup` | unit files with dependencies |
| Drivers | Kickstart; USB drivers from disk | `BindDrivers` for expansion boards | udev loads modules |
| Settings | handler for `ENV:`, `IPrefs` | copy of `ENVARC:` in RAM, `IPrefs` | files read by each program |
| Network | script in the background | depends on the TCP/IP stack; AmiTCP, for example, enters its paths in `S:User-Startup` | a service of its own |
| Programs at login | list of `WBStartup` | drawer `SYS:WBStartup` | autostart entries of the desktop |
| If a step hangs | the boot stops there | the same | the unit fails after a timeout; units that do not require it start |

In detail:

- **`BindDrivers` and `Copy ENVARC: ENV:` are gone** from the script. Drivers are found by the Kickstart, and a handler serves `ENV:`. `Documentation/C` still describes `BindDrivers` for classic expansion hardware, but `C:` of the X5000 disks does not contain it.
- **`SetPatch` is not the system update.** Versions 3.5 and 3.9 used it to load new ROM modules. On OS 4 the Kickstart files on the disk are replaced directly.
- **There is no dependency graph.** `Run` is the only form of parallel start, and nothing like `After=network.target` exists.
- **A failed command does not stop the boot.** After `FailAt 21` only return codes from 21 on end the script. The missing part shows up later, in another program.

---

## What Is Not Known

- How long each phase takes on a real X5000. The order above comes from the emulator; a slower or faster disk can change the order of parts that run in parallel, for example USB and `Mount`.
- When exactly `IPrefs` returns to the script.
- The format of `wbstartup.prefs` beyond what is said above.
- Update 3 beyond the order of the processes.

---

## References

- Boot log of exec 54.30 and of 53.89, `debuglevel=7`; process lists of both systems
- `S:Startup-Sequence` 53.11 and 53.12, `S:Network-Startup` 53.2 of AmigaOS 4.1 FE
- Command descriptions in `Documentation/C` of the AmigaOS 4.1 disk: `SetPatch.doc`, `LoadWB.doc`, `IPrefs.doc`, `AddDataTypes.doc`, `LoadMonDrvs.doc`, `Mount.doc`, `WBStartupCTRL.doc`; `Documentation/usb/usbstack.doc`
- Disassembly or strings of dos.library 54.112, workbench.library 53.62, wbstartup.library 53.8, SetPatch 53.5, IPrefs 53.29
- SDK 54.25: `dos/dosextens.h`, `dos.doc` (`ProcessScan`)

## See Also

- [The DOS Boot](dos_boot.md)
- [System Processes](../03_exec/system_processes.md)
- [Input Path](../08_gui/input_path.md)
- [Resident Modules](resident_modules.md)
- [Shell and Scripts](../05_dos/shell_and_scripts.md)
- [USB Stack](../09_devices/usb_stack.md)
- [What FE Update 2 Changed](../00_overview/update2_changes.md)

[^log]: Boot log of the debug kernel on the emulated X5000 with Update 2. Log lines and process names in this article come from it unless another system is named.
[^lanes]: Steps and "Waits?" from the table above; the processes and the step after which each appears from the boot log of the debug kernel on the emulated X5000 with Update 2. Durations were not measured.
[^netproc]: The four process names from the process list of the running system, see [System Processes](../03_exec/system_processes.md); the rest from `Documentation/Roadshow/AddNetInterface.doc` and the script.
[^shell]: Steps 1 and 2 from the log, steps 3 and 4 from dos.library 54.112.
[^script]: Commands from the file on the system disk. "Waits?" combines the script (`Run` or not), the command descriptions and the order of processes in the log.
[^setpatch]: `Documentation/C/SetPatch.doc` and the code of SetPatch 53.5.
[^iprefs]: What it does: `Documentation/C/IPrefs.doc`. What follows its start: log. That a damaged file stops the boot here is our conclusion.
[^loadwb]: Command description on the system disk, `Documentation/C/LoadWB.doc`.
[^dhcp]: Command description on the system disk, `Documentation/Roadshow/AddNetInterface.doc`.
[^list]: The decision was read in the disassembly, the search order of the library in wbstartup.library 53.8. The two programs in the drawer were missing from both the boot log and the process list.
[^wbctrl]: Arguments and path: `Documentation/C/WBStartupCTRL.doc`. The bit was compared in the lists of the emulated X5000 with Update 1 and Update 2.
[^scan]: `dos.doc/ProcessScan`. The program was run on both systems.
[^others]: For 3.x: [AmigaOS 3.1 Command Reference](https://www.jaruzel.com/amiga/amiga-os-command-reference-help/) (`BindDrivers`, `IPrefs`, `ClickToFront` for the drawer `WBStartup`), [changes of V44](https://www.codewiz.org/projects/amiga/V44_Changes/V44_Changes_guide/node0012.html) and the [3.2 FAQ](https://ftp.fau.de/mirrors/aminet/docs/help/AmigaOS_3.2-FAQ.txt) for `SetPatch`, and the [installation notes of AmiTCP 4.0](https://discmaster.textfiles.com/view/184/Amiga%20Tools%205.iso/internet-tools/amitcp/amitcp-4.0/howtoinstall). For Linux: [systemd.unit(5)](https://man7.org/linux/man-pages/man5/systemd.unit.5.html), [systemd.service(5)](https://man7.org/linux/man-pages/man5/systemd.service.5.html), [systemd-networkd.service(8)](https://man7.org/linux/man-pages/man8/systemd-networkd.service.8.html), [loading modules for new devices](https://docs.kernel.org/driver-api/usb/hotplug.html), and the freedesktop.org specifications for [settings](https://specifications.freedesktop.org/basedir-spec/latest/) and [autostart](https://specifications.freedesktop.org/autostart-spec/latest/).
