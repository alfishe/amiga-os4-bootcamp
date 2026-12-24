[← Home](../README.md) · [Boot Sequence](README.md)

# The DOS Boot — Boot Nodes, Boot Menu, strap, dos.library

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE on the AmigaOne X5000 (dos 53.158, strap 53.4, mounter.library 53.19, bootmenu 53.12, Startup-Sequence 53.11)

## Overview

The DOS boot is the part of the start in which AmigaOS finds a disk to start from. The kernel is already running at this point, but there are no files yet: dos.library, which provides them, needs a volume first. At the end of the DOS boot this volume is mounted under the name `SYS:`, and the first Shell reads the script `S:Startup-Sequence` from it.

You need this article if a machine shows the picture that asks for a disk, if it starts from the wrong partition, or if you write a driver for a disk controller. The stages before it are in the [Boot Overview](boot_overview.md), and the commands of the script are explained one by one in [From Startup to Workbench](startup_to_workbench.md).

Four terms are enough to follow it:

| Term | Meaning |
|---|---|
| boot node | an entry that says "this partition can be started from", with a priority |
| `MountList` | the list of all boot nodes, kept by expansion.library, highest priority first |
| resident | a module of the Kickstart that exec starts by itself, in the order of its priority ([Resident Modules](resident_modules.md)) |
| `strap` | the resident that takes a node from the list and starts dos.library from it; the name is short for bootstrap |

On AmigaOS 3.x, a hard disk controller brought its driver in its own ROM, configured by the autoconfig system, and that ROM code added the boot nodes. PCI cards for PCs and on-chip controllers have no Amiga ROM. Something else had to connect "a driver exists" with "a volume can be booted".

AmigaOS 4 has two answers, one from each generation of its boot code. The older one **pulls**: it knows the names of all drivers, opens each one, tries every unit, and mounts what it finds. The newer one **pushes**: a driver that has found a disk announces it, and mounter.library reads the partition table and adds the boot nodes. After that point the classic machinery takes over, nearly unchanged: a list of boot nodes sorted by priority, `strap`, dos.library, `S:Startup-Sequence`, `LoadWB`.[^setup]

---

## Two Ways to Find a Disk

Both generations fill the same list. Nothing after it knows how a node got there:

```mermaid
flowchart TB
    subgraph PULL["Pull: Pegasos II, Sam460ex"]
        direction TB
        CFG["diskboot.config:<br/>driver names"] --> DB["diskboot, -45:<br/>opens drivers,<br/>tries units"]
        CFG -.->|"only without<br/>diskboot"| MB["mediaboot, -46:<br/>opens drivers,<br/>tries units"]
    end
    subgraph PUSH["Push: X5000"]
        direction TB
        SATA["p5020sata.device"] -->|"AnnounceDevice()"| MNT["mounter.library, -45:<br/>reads GPT, MBR, RDB"]
        USB["massstorage.usbfd"] -->|"AnnounceDevice()"| MNT
    end
    DB -->|"AddBootNode()"| ML["MountList of<br/>expansion.library"]
    MNT -->|"AddBootNode()"| ML
    ML --> BM["bootmenu, -50:<br/>preferred device"]
    BM --> ST["strap, -60:<br/>picks a node"]
    ST --> DOS["dos.library"]
```

*Numbers are resident priorities. The X5000 contains both paths, but `diskboot` finds none of its drivers there.*[^finders]

The X5000 shows why you should know both. Its Kickstart contains a file `diskboot.config` with fifteen disk drivers, but the driver of its own SATA ports is not among them, and neither is the USB disk driver. The resident `diskboot` reads the list, finds no driver on this board, and returns zero. The machine boots from its SATA disk all the same, because the X5000 drivers use the newer way.

`mediaboot` has no arrow to the list. Its code opens and closes each unit and adds no node itself. The drivers probably announce their disks at that moment, but we have not seen that path in use.

| Resident | Priority | Method | On the observed X5000 |
|---|---|---|---|
| `diskboot` | −45 | opens the drivers named in `diskboot.config` | none of them is present |
| `mounter.library` | −45 | waits for announcements | mounts the SATA disk |
| `mediaboot` | −46 | only without `diskboot`: opens the drivers of the same list | `Diskboot is present. Skip mounting static devices.` |

### The File diskboot.config

A line in `diskboot.config` has the form `device units flags`, for example `sii3114ide.device 16 3`. Flag 1 means hard disks, 2 optical drives, 3 both. Values from 4 up include logical units. The file is a data module of the Kickstart, so a change needs a reboot. For an older PCI controller, both the driver and `diskboot.config` must be in the kicklayout. See [Kicklayout and Loader](kicklayout_and_loader.md).

### USB Disks Need Time

USB disks go the announcement way too, but they need time, since the bus has to be enumerated. The resident `USB boot point delay` at −49 exists for that. Its file contains the message `Boot delay timed out before USB bus was enumerated`, so it waits for the enumeration, with a time limit.

---

## From the Driver to the Boot Node: AnnounceDevice()

This is the newer way in detail, for the SATA disk of the X5000:

```mermaid
sequenceDiagram
    participant E as exec.task
    participant P as p5020sata.device
    participant M as Mounter Task
    participant X as expansion.library
    E->>M: mounter.library, priority -45, adds the task
    E->>P: p5020sata.device launch, priority -46
    P->>P: one task per port, link reset
    P->>M: AnnounceDevice: unit 0
    M->>P: open unit 0, read the partition table
    M->>X: AddBootNode ADH0, priority 0
    M->>X: AddBootNode ADH1, priority -128
    P-->>E: launch code returns
```

The same steps in the boot log:

```text
unit 0 announced
dev_open(unitNumber=0) [Mounter Task]
[_exp_AddBootNode] bootPri = 0, flags = 0
[_exp_AddBootNode] Name: ADH0
[_exp_AddBootNode] bootPri = -128, flags = 0
[_exp_AddBootNode] Name: ADH1
launch_dev() exit
```

Two properties of `AnnounceDevice()` make this work. First, it can be called before dos.library exists. In that case the partitions become boot nodes through expansion.library; later they are mounted at once. Second, it does not block, because the mounter works in its own task.

The second property is also a trap. A driver that supplies boot disks must wait until the mounter is done, or `strap` may look at an empty list. The tag `MNTA_AnnounceCompletedHook` exists for that. The mounter has no timeout of its own; the driver must implement one. `p5020sata.device` seems to follow this protocol, since its init code returns only after both boot nodes exist.[^announce]

If you write such a driver, four facts complete the picture. The functions are in mounter.library, interface `main`, called `IMounter` in the SDK (`interfaces/mounter.h`); a resident at priority −46 opens it with `OpenLibrary()` and `GetInterface()` like any library, because mounter.library has started at −45. The hook is called with object and message `NULL`, so only its `h_Data` tells you which unit is meant. `DenounceDevice()` with the same name and unit reports that a medium is gone. And the library can be missing: the Kickstarts of the emulated Pegasos II and Sam460ex have none, and there `diskboot` opens the driver by name from `diskboot.config`, so a driver that wants to boot everywhere must simply work when its units are opened and announce only where the library exists. The complete code, with the hook, the wait and the time limit, compiled and not run, is in [Block Device Driver, Step 8](../14_driver_development/block_device_driver.md#step-8-announce-the-unit).

The mounter understands four layouts: GPT (GUID partition table), MBR (master boot record), RDB, and media without partitions. Only the Rigid Disk Block (RDB) carries Amiga boot priorities.

---

## The Boot Node

expansion.library keeps a list of nodes, sorted by priority:

```c sdk=expansion/expansionbase.h
struct BootNode
{
    struct Node bn_Node;
    UWORD       bn_Flags;
    APTR        bn_DeviceNode;
};
```

`bn_Node.ln_Pri` is the boot priority of the partition. `bn_Node.ln_Name` does not hold a name. It holds the pointer to a `ConfigDev`, the description of an expansion board. The autodoc of `AddBootNode()` names the priorities +5 for the floppy, 0 for hard disks, −5 for a network disk and **−128 for "do not boot"**, and it says that a node without a `ConfigDev` is not bootable.

A PCI or on-chip controller has no `ConfigDev`. `strap` 53.4 contains the solution: it accepts the value 1 in place of the pointer. Such a node has no boot code of its own, and `strap` starts dos.library directly for it.[^node]

### The Life of a Boot Node

A node exists for a few moments only, between the driver that found the disk and dos.library, which consumes it. The state diagram shows the ways it can go; the sections below explain each transition:

```mermaid
stateDiagram-v2
    [*] --> Announced: AnnounceDevice() by the driver, or diskboot opens the unit
    Announced --> Listed: partition table read, AddBootNode() with the boot priority
    Listed --> Preferred: bootmenu, named by BootDevice or chosen by the user
    Listed --> Examined: strap walks the list from its head
    Preferred --> Examined
    Examined --> Skipped: invalid boot blocks, ConfigDev 0, or a board without boot code
    Examined --> Head: accepted, moved to the head of the list
    Head --> BootVolume: dos.library takes the first node
    Listed --> OtherVolume: never examined, a node before it was accepted
    Skipped --> [*]
    BootVolume --> [*]
    OtherVolume --> [*]
```

Only one node ever reaches `BootVolume`; it becomes `SYS:`. A node that loses is not lost: in the observed boot `ADH1`, with priority −128, was never examined, and its file system process appeared a few log lines after the one of `ADH0`. How `bootmenu` marks the preferred node is [not known](#what-is-not-known).[^life]

---

## The Boot Menu and the Preferred Boot Device

At priority −50 the resident `bootmenu` asks for user input. It must run after the USB stack, because there is no other keyboard, and before `strap`. Both mouse buttons or the Help key open the menu; ScrollLock acts as Help on a PC keyboard. Ctrl or the middle mouse button skip the Startup-Sequence without a menu.

Without a key press the resident waits 5 ticks and continues. A tick is the time unit of dos.library, 1/50 s; counted in that unit, 5 ticks are 0.1 s. If your USB keyboard or mouse is too slow for that, the firmware variable `bootmenu_waitticks` extends the time to 25, 50 or 100 ticks (0.5, 1 or 2 s).[^wait]

`bootmenu` also applies the **preferred boot device**. Two sources can name it: a kicklayout module `BootDevice`, or the firmware variable `os4_bootdevice`, which amigaboot turns into such a module. Without either the log says `No preferred BootDevice specified`, and the priority decides.

The flowchart puts the two jobs of the resident in the order of its log lines: first the preferred device, then the wait for a key:

```mermaid
flowchart TD
    A["bootmenu starts,<br/>priority -50"] --> P{"module BootDevice<br/>present?"}
    P -->|"yes: line in the kicklayout, or made<br/>by amigaboot from os4_bootdevice"| P1["the named device<br/>is preferred"]
    P -->|"no"| P2["No preferred BootDevice<br/>specified: priority decides"]
    P1 --> W["wait for input: 5 ticks, or 25, 50, 100<br/>with bootmenu_waitticks"]
    P2 --> W
    W --> K{"input during<br/>the wait?"}
    K -->|"both mouse buttons,<br/>or Help"| M["early startup menu:<br/>the user chooses"]
    K -->|"Ctrl, or middle<br/>mouse button"| S["no menu; the Startup-Sequence<br/>will be skipped"]
    K -->|"none"| N["Continuing normal<br/>boot sequence"]
    M --> ST["strap, priority -60"]
    S --> ST
    N --> ST
```

All three exits end at `strap`. The resident changes what `strap` will find at the head of the list, and nothing else; it starts no volume itself.

---

## strap: Choosing the Boot Node

For each node in the list, 53.4 does the following. The flowchart has two ends, the picture that asks for a disk and the start of dos.library; every rejection leads to the rounded box at the bottom, and from there back to the top:

```mermaid
flowchart TD
    A["take the next node<br/>of MountList"] -->|"no more nodes"| N["No boot device found:<br/>picture that asks for a disk"]
    A --> B{"ln_Type is<br/>NT_BOOTNODE?"}
    B -->|"no"| S
    B -->|"yes"| J{"boot blocks declared<br/>in the DosEnvec?"}
    J -->|"yes"| K["read them; if valid,<br/>boot from their code"]
    K -->|"invalid"| S
    J -->|"no"| C{"ln_Name =<br/>ConfigDev?"}
    C -->|"0"| S
    C -->|"pointer"| D{"board has a valid<br/>DiagArea with boot code?"}
    D -->|"no"| S
    D -->|"yes"| F
    C -->|"1"| F["move the node to the<br/>head of the list"]
    F -->|"ConfigDev is<br/>a pointer"| E["call the BootPoint code<br/>of the board, native or 68k"]
    E -->|"returns: node goes back<br/>to its old place"| S
    F -->|"ConfigDev is 1"| H["FindResident dos.library.ppc,<br/>else dos.library"]
    H --> I["InitResident:<br/>does not return on success"]
    S(["skip: go on with<br/>the next node"]) -.-> A
```

### Partitions with Boot Blocks

This check comes before all others. If the environment vector of a node (`DosEnvec`) has more than 18 entries and `de_BootSectors` is not 0, `strap` treats the partition as a boot block device. It opens the driver, reads the blocks and checks for `BOOT` or `DOS` and for the checksum. An invalid block means "next node", not "start dos.library". This holds for a hard disk partition as well as for a floppy. Partitions that are meant to start dos.library directly need 0 there.

### The Hand-Over to dos.library

Moving the node to the head of the list is the hand-over protocol. dos.library takes the first node of `MountList` as the boot device: `Bootnode from expansion->mountlist is device name "ADH0"`.

If no node works, `strap` prints `No boot device found!` and shows the picture that asks for a disk. The strings also name `trackdisk.device` and `a1floppy.device`: that part of the file serves machines with a floppy drive.

---

## dos.library Starts

`strap` runs on `exec.task`, and the start of dos.library ends that task:

1. dos.library is created, and finds the residents `con-handler`, `filesystem` and `shell`.
2. It adds its service processes: `dos_lock_handler`, `dos_nbmd_process`, `dos_signal_server`, `dos_filedir_notify`, `dos_appdir_server`.
3. It adds the process `Initial CLI`.
4. `exec.task` removes itself: `BootCli process started, initial doslib create task now ending`. dos 54.x words it differently: `"Initial CLI" process started, doslib creation task now ending.`
5. `Initial CLI` starts the file system of the boot partition, here the process `ADH0/SmartFilesystem 1.293`, and the handlers for `CON:` and `RAW:`.
6. It runs the residents of the AFTERDOS pass. One of them is `ramlib`; from then on, `OpenLibrary()` can load from `LIBS:`.
7. It creates the basic assigns and runs the Startup-Sequence. Before the first line of the script, `ENVARC:` is `SYS:Prefs/Env-Archive`, and `LOCALE:` and `CLASSES:` exist.

The same steps, sorted by the task or process that carries them out:

```mermaid
sequenceDiagram
    participant X as exec.task
    participant I as Initial CLI
    participant F as File system process, here ADH0
    participant R as ramlib
    Note over X: strap starts dos.library
    Note over X: adds five service processes
    X->>I: adds the process
    Note over X: removes itself
    I->>F: starts the file system of the boot partition
    Note over I: starts the CON: and RAW: handlers
    Note over I: AFTERDOS residents, 127 down to -10
    I->>R: resident ramlib, -99
    Note over R: from here OpenLibrary()<br/>can load from LIBS:
    Note over I: AFTERDOS residents, -100 down to -127
    Note over I: basic assigns
    F-->>I: S:Startup-Sequence
    Note over I: runs the script
```

*Each lifeline is one task or process. The arrow from `exec.task` to `Initial CLI` is the hand-over: everything below it runs on a process of dos.library.*[^dosstart]

Step 5 has a consequence for the choice of the boot volume. The file system of the boot partition must be in the Kickstart, because it is needed before anything can be read. `FFS`, `NGFS` and the CD file system are there. `SFS` is there on the examined volume because Enhancer Software was installed; the Kickstart of the X5000 disc does not have it, the ones for the Pegasos II, Sam460ex and Classic do. The FAT and NTFS file systems are installed in `L:`, so a partition of that type cannot be the boot volume of a stock system.

---

## Startup-Sequence to Workbench

The script `S:Startup-Sequence` 53.11, in five blocks:

| Block | Commands | Result |
|---|---|---|
| patches | `SetPatch QUIET WAITFORVALIDATE ADDCHIPRAM=2` | system patches; waits until volumes are valid |
| RAM and assigns | `MakeDir RAM:T RAM:Clipboards`, `Assign ...` | `T:`, `CLIPS:`, `KEYMAPS:`, `REXX:`, `HELP:` and more |
| display and input | `LoadMonDrvs`, `AddDataTypes`, `IPrefs` | monitors, data types, preferences |
| devices | `USBCtrl START`, `Mount DEVS:DOSDrivers/...` | the full USB stack, additional volumes |
| user level | `ConClip`, `RexxMast`, `S:User-Startup`, `S:Network-Startup`, `LoadWB`, `EndCLI` | Workbench |

Near the end it calls two scripts of yours:

```sh
If EXISTS S:User-Startup
  Execute S:User-Startup
EndIf
If EXISTS S:Network-Startup
  Run >NIL: <NIL: *>NIL: Execute S:Network-Startup
EndIf
```

The two hooks differ. `User-Startup` runs **in the foreground**: a command there that waits [stops the boot](startup_to_workbench.md#2-the-server-that-keeps-the-shell) before the Workbench. `Network-Startup` runs in the background, so nothing after it can assume that the network is up. Network and Workbench are a race: with dos 53.158 `Workbench` appeared in the log before three of the four TCP/IP processes, with dos 54.112 after all of them.[^race]

`LoadWB` starts the Workbench process and returns. The Workbench then starts the programs in the list of the `WBStartup` preferences. It opens the drawer `SYS:WBStartup` only if that list cannot be read. Every step is described in [From Startup to Workbench](startup_to_workbench.md).

---

## Example: Show the Mounted Partitions and Their Boot Priority

After the boot, boot nodes are not a reliable source: dos.library has consumed them. In the observed system `MountList` held a single leftover node, for `ADH1`, with its type cleared. dos.library still knows the environment vector of each partition, which includes the boot priority. `GetDiskFileSystemData()` returns it without walking the DOS list by hand.

```c
#include <dos/dos.h>
#include <dos/filehandler.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <stdio.h>

int main(void)
{
    struct List *devices = IDOS->AllocDosObjectTags(DOS_VOLUMELIST,
        ADO_Type, LDF_DEVICES, ADO_AddColon, TRUE, TAG_DONE);
    if (devices == NULL)
        return 20;

    for (struct Node *n = IExec->GetHead(devices); n != NULL; n = IExec->GetSucc(n)) {
        /* NULL for handlers such as CON: and RAM:, which have no disk. */
        struct FileSystemData *fsd = IDOS->GetDiskFileSystemData(n->ln_Name);
        if (fsd == NULL)
            continue;
        const struct DosEnvec *env = fsd->fsd_Environment;
        if (env != NULL && env->de_TableSize >= DE_BOOTPRI)
            printf("%-8s %s unit %lu, boot priority %ld\n", n->ln_Name,
                   fsd->fsd_DeviceName, fsd->fsd_DeviceUnit, (int32)env->de_BootPri);
        IDOS->FreeDiskFileSystemData(fsd);
    }
    IDOS->FreeDosObject(DOS_VOLUMELIST, devices);
    return 0;
}
```

Output on the emulated X5000, shortened:

```text
ADH0:    p5020sata.device unit 0, boot priority 0
ADH1:    p5020sata.device unit 0, boot priority -128
IDF0:    diskimage.device unit 0, boot priority 0
ICD0:    diskimage.device unit 4, boot priority 2
SER:     serial.device unit 0, boot priority 0
```

Only the first two lines took part in the boot. The others were mounted later from `DEVS:DOSDrivers`, where the priority has no effect. `ICD0:` has the highest number of all and could never have been booted.

---

## Where to Make a Change

| You want to | Use | Do not use |
|---|---|---|
| make another partition the default | boot priority in the RDB, or `os4_bootdevice` | an edited Startup-Sequence that reassigns `SYS:` |
| boot once from another partition | the boot menu | changed priorities |
| start a background program | the list in `Prefs/WBStartup`, or `C:WBStartupCTRL ADD` | `S:User-Startup`, if it needs the Workbench screen; the drawer `SYS:WBStartup`, which is [normally not read](startup_to_workbench.md) |
| add an assign or a path | `S:User-Startup` | `S:Startup-Sequence`: updates replace it |
| support a new disk controller | `AnnounceDevice()` in the driver | your own partition parser and `AddBootNode()` |

---

## Best Practices

1. Give every bootable partition a priority of its own, and −128 to all that must not boot.
2. Set `os4_bootdevice` to `auto` if each Kickstart belongs to the system on its own partition.
3. Let a disk driver announce its units; do not add boot nodes yourself.
4. Wait for the end of the announcement in a driver of a boot disk, with a time limit.
5. Keep your changes in `S:User-Startup`, and send every command that does not end to the background.
6. Remember the Ctrl key at start: it skips the Startup-Sequence and gives you a Shell for repairs.

---

## Pitfalls

### 1. The Early Return

```c fragment
/* Wrong for a boot disk: excerpt from the init code of a driver */
IMounter->AnnounceDevice("my.device", 0, NULL);
return deviceBase;
```

The driver announces its disk in its init code and returns. The call only sends a message, so `strap` can run before the mounter has read the partition table, and the machine shows the insert-disk picture. It would work on some boots, which makes such an error hard to find. Pass a hook and wait until it is called:

```c fragment
/* Right: the hook signals this task when the first scan is done */
if (IMounter->AnnounceDeviceTags("my.device", 0,
        MNTA_AnnounceCompletedHook, done_hook,
        TAG_DONE))
{
    /* ... wait for the signal or for a timer.device request, whichever is first ... */
}
return deviceBase;
```

The time limit is your job, and the fragment leaves out the wait; a version that compiles is in [Block Device Driver](../14_driver_development/block_device_driver.md#step-8-announce-the-unit). A disk without a readable partition table must not stop the boot. If the call returns `FALSE`, nothing was sent, and the hook is never called. This follows from the autodoc; we have not provoked the failure.

### 2. Two Partitions with the Same Priority

If two partitions have boot priority 0, "the first disk" is not a rule you can rely on. The order depends on which node was added first, and that depends on the order in which drivers find their disks. Give each bootable partition a different priority, and −128 to all that must not boot.

### 3. Kickstart and System from Different Partitions

You start a new Kickstart from `ADH1` in the amigaboot menu, and `SYS:` is still the old volume. The firmware chooses the Kickstart, `strap` chooses the volume, and without `os4_bootdevice` the second choice uses the priority alone. `NVSetVar os4_bootdevice auto` ties them together. See [Firmware and amigaboot](firmware_and_amigaboot.md).

---

## Compared with AmigaOS 3.x and Linux

| Task | AmigaOS 4 on the X5000 | AmigaOS 3.x | Linux[^others] |
|---|---|---|---|
| Find the disk driver | the driver is a Kickstart module and announces its disks | ROM of the controller board, or `scsi.device` in the Kickstart | driver in the kernel or in the initial RAM disk |
| Read the partition table | mounter.library, for all drivers | each disk driver by itself | the block layer of the kernel |
| Choose the boot volume | highest boot priority, or the preferred device | highest boot priority | `root=` on the kernel command line |
| First program | Shell with `S:Startup-Sequence` | the same | `/sbin/init` |
| Mount further volumes | mounter.library, `DEVS:DOSDrivers` | `DEVS:DOSDrivers` | `/etc/fstab`, mount units |

What programmers of these systems get wrong:

- **`Install` is normally not needed for a hard disk.** A partition without declared boot blocks (`de_BootSectors` = 0) starts dos.library directly, and no boot block is read. With a nonzero value the old rule applies, and an invalid boot block makes the partition unbootable.
- **`SYS:` is not "the first partition".** It is the partition whose node was at the head of the list when dos.library started.
- **There is no `/etc/fstab`.** Partitions of announced disks are mounted by the mounter; `DEVS:DOSDrivers` covers the rest.
- **There is no service manager.** The order in the script is the only dependency system.

---

## FAQ

**The picture asks for a disk although the disk is fine. Why?** `strap` found no usable boot node. Either no driver announced or opened the disk, or every partition is excluded: it is marked as not bootable, or it declares boot blocks and they are invalid.

**Can I boot from a USB stick?** The system has the parts for it: the USB disk driver is a Kickstart module and announces its disks, and `USB boot point delay` waits for them. The partition also needs a file system that is in the Kickstart. We have not tried it.

**Can I boot from an NTFS or FAT partition?** Not with a stock system, because these file systems are in `L:`, on the disk that is not mounted yet.

---

## On Other Machines

From `strap` on, the emulated Pegasos II, Sam460ex and Classic behave alike. What comes before differs. The Pegasos II and Sam460ex systems have no `mounter.library` in the Kickstart; their nodes appear while `diskboot` runs, which opens the PCI and on-board disk drivers in its list: the older way. Their CD drive was in the list with priority 10 and was skipped as a non-boot node; the disk with priority 5 was chosen.

On Classic, `strap` first treated `DF0` as a boot block device and started the 68k `trackdisk.device` for it, then went on to `DH1`. The hard disk partitions of that machine came the older way: the log prints their names (`DH1`, `SWA2`, `XF0`) while `diskboot` runs and `cybppc.device` scans its SCSI targets, although this Kickstart contains mounter.library 53.2 as well. Which module created the node of `DF0` cannot be seen at the debug level of that log.[^classicnodes]

---

## The Log Line `Skipping non-boot node` Is Harmless

A boot log of the X5000 contains the line `Skipping non-boot node 0x6FFA83E2 (type = 111)`. No driver added such a node. The address is expansion.library's base plus 0x4A, which is the offset of `MountList` in `struct ExpansionBase` (74). So `strap` starts its walk **at the list header itself** and treats it as the first node. The "type" 111 is 0x6F, the first byte of the pointer in `lh_TailPred`, and the check for `NT_BOOTNODE` (16) rejects it.

The two structures side by side, with the offsets of `exec/lists.h` and `exec/nodes.h`:

```text
offset   struct List (MountList)       the same bytes read as struct Node
  +0     lh_Head      first node       ln_Succ   the first real node
  +4     lh_Tail      0                ln_Pred
  +8     lh_TailPred  0x6F......       ln_Type = 0x6F = 111, ln_Pri, ln_Name
 +12     lh_Type, l_pad                (rest of ln_Name)
```

`ln_Succ` of this false node is `lh_Head`, the first real node, and the next line of the log is indeed `Device node "ADH0" is boot point device`. Both structures are packed to 2 bytes, so `ln_Name` begins at offset 10.

The logs of other machines agree with this explanation. The Pegasos II and Sam460ex print the same address, and Classic, whose heap ends at 0x3FFFFFFF, prints `0x3FFA83E2 (type = 63)`, which is 0x3F. So the line is harmless, by our reading, and you can ignore it.[^header]

---

## What Is Not Known

- The time limit of `USB boot point delay`.
- How `bootmenu` changes the list for a preferred device: by priority or by order.
- The program `romboot` at −40. Its strings name `DF0`, `FD0`, `trackdisk.device`; it did nothing visible in the observed boot.

---

## References

- Boot log of the debug kernel 53.89 in the emulated X5000, `debuglevel=7`
- Disassembly of `Kickstart/strap.kmod` 53.4; strings of `dos.library.kmod` 53.158 and `usbsys.device` 53.14
- SDK 54.25: `expansion/expansionbase.h`, `dos/filehandler.h`; `expansion.doc` (`AddBootNode`), `mounter.doc` (`AnnounceDevice`), `ramlib.doc`
- AmigaOS 4.1 FE: `S/Startup-Sequence` 53.11, `Documentation/bootmenu.doc`, `Documentation/mounter_readme`
- x5000-emu, `docs/os4-boot-chain.md` §7 and §8.5

## See Also

- [Resident Modules](resident_modules.md)
- [Boot Overview](boot_overview.md)
- [From Startup to Workbench](startup_to_workbench.md)
- [Disks and Partitions](../09_devices/disks_and_partitions.md)
- [Firmware and amigaboot](firmware_and_amigaboot.md)
- [Kicklayout and Loader](kicklayout_and_loader.md)

[^setup]: Observed on an emulated X5000 with one SATA disk that has two SFS (Smart File System) partitions, `ADH0` and `ADH1`. All log lines below come from its debug kernel unless another machine is named.
[^announce]: The rules come from `mounter.doc/AnnounceDevice`. That the SATA driver follows them is our conclusion from the order of its log lines.
[^finders]: Emulated machines; the calls of `massstorage.usbfd` 53.83 and `mediaboot` 53.19 from the disassembly.
[^node]: Priorities from `expansion.doc/AddBootNode`; the value 1 and the order of the checks below from the disassembly of `strap.kmod` 53.4.
[^life]: The transitions are those of the sections of this article and have their sources there. The two file system processes, `ADH0/SmartFilesystem 1.293` and `ADH1/SmartFilesystem 1.293`, follow `Initial CLI` in the log of the debug kernel 53.89; `strap` printed a line for `ADH0` only.
[^classicnodes]: Log of the emulated Amiga 4000 with CyberStormPPC, exec 53.70, debug level 1: the three names stand between the line `Initializing module diskboot 53.11` and the next `Initializing` line, among the messages of `cybppc.device`.
[^wait]: Keys and variable from `bootmenu.doc`. The log shows 5 ticks on the emulated X5000 and Classic, 65 on the Sam460ex and 100 on the Pegasos II. The length of a tick is `TICKS_PER_SECOND` (50) in `dos/dos.h`; that `bootmenu` counts in this unit is our assumption, its documentation names no unit and the wait was not timed.
[^header]: Conclusion from the disassembly, the address arithmetic and the values in the running system.
[^dosstart]: Log of dos 53.158 on the emulated X5000. The end of `exec.task` is two lines there: `[_impl_RemTask] Removing 0x6FFAA1E0 (self) = exec.task`, then `[_impl_SuspendTask] Suspending self (exec.task)`. The same pair follows each of the 79 tasks that remove themselves in that log, so the second line is a step of the removal and not a task that stays suspended; the task lists of the running systems contain no `exec.task`. The AFTERDOS pass on this process is documented in `ramlib.doc`; the assigns are strings and code in `dos.library.kmod`.
[^race]: Order of the tasks in the log with 53.158: `IPrefs`, the USB stack process, `Mounter Companion Process`, `ConClip`, `RexxMaster`, `TCP/IP Log`, `Workbench`, then the other three TCP/IP processes. With 54.112 all four stand before `Workbench`. The use of the `WBStartup` list was read in workbench.library 53.53 and 53.62.
[^others]: For 3.x: [boot process of 3.x](http://amigadev.elowar.com/read/ADCD_2.1/Devices_Manual_guide/node007C.html), [how a driver uses the partition table](http://amigadev.elowar.com/read/ADCD_2.1/Devices_Manual_guide/node007A.html), [changes of V44](https://www.codewiz.org/projects/amiga/V44_Changes/V44_Changes_guide/node0012.html) for `scsi.device` in the ROM, [AmigaOS 3.1 Command Reference](https://www.jaruzel.com/amiga/amiga-os-command-reference-help/) for `Mount`. For Linux: [initramfs](https://docs.kernel.org/filesystems/ramfs-rootfs-initramfs.html), [parameters of the kernel](https://docs.kernel.org/admin-guide/kernel-parameters.html), [partition code of the block layer](https://github.com/torvalds/linux/blob/master/block/partitions/core.c), [fstab(5)](https://man7.org/linux/man-pages/man5/fstab.5.html) and [systemd.mount(5)](https://man7.org/linux/man-pages/man5/systemd.mount.5.html).
