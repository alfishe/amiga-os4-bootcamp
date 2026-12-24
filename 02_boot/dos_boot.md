[← Home](../README.md) · [Boot Sequence](README.md)

# The DOS Boot — How a Disk Becomes `SYS:`

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE on the AmigaOne X5000 (dos 53.158, strap 53.4, mounter.library 53.19, bootmenu 53.12, Startup-Sequence 53.11)

The Kickstart contains a file `diskboot.config` with fifteen disk drivers. The driver of the X5000's own SATA ports is not among them, and neither is the USB disk driver. The resident `diskboot` reads the list, finds no driver on this board, and returns zero. The machine boots from its SATA disk all the same.

The reason is that two generations of boot code live side by side. The older one **pulls**: it knows the names of all drivers, opens each one, tries every unit, and mounts what it finds. The newer one **pushes**: a driver that has found a disk announces it to mounter.library, and that library reads the partition table and adds the boot nodes. The X5000 drivers use the new way.

On 3.x, a hard disk controller brought its driver in its own ROM, configured by the autoconfig system, and that ROM code added the boot nodes. PCI cards for PCs and on-chip controllers have no Amiga ROM. Something else had to connect "a driver exists" with "a volume can be booted", first by a list in the Kickstart, later by an announcement.

After that point the classic machinery takes over, nearly unchanged: a list of boot nodes sorted by priority, `strap`, dos.library, `S:Startup-Sequence`, `LoadWB`.[^setup]

## From the Driver to the Boot Node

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

The mounter understands four layouts: GPT (GUID partition table), MBR (master boot record), RDB, and media without partitions. Only the Rigid Disk Block (RDB) carries Amiga boot priorities.

### Three Finders, One List

Both generations fill the same list. Nothing after it knows how a node got there:

```mermaid
flowchart LR
    subgraph PULL["Pull: Pegasos II, Sam460ex"]
        CFG["diskboot.config"] -->|"driver names"| DB["diskboot, -45:<br/>opens drivers,<br/>tries units"]
    end
    subgraph PUSH["Push: X5000"]
        SATA["p5020sata.device"] -->|"AnnounceDevice()"| MNT["mounter.library, -45:<br/>reads GPT, MBR, RDB"]
        USB["massstorage.usbfd"] -->|"AnnounceDevice()"| MNT
    end
    CFG -.->|"only without<br/>diskboot"| MB["mediaboot, -46:<br/>opens drivers,<br/>tries units"]
    DB -->|"AddBootNode()"| ML["MountList of<br/>expansion.library"]
    MNT -->|"AddBootNode()"| ML
    ML --> BM["bootmenu, -50:<br/>preferred device"]
    BM --> ST["strap, -60:<br/>picks a node"]
    ST --> DOS["dos.library"]
```

*Numbers are resident priorities. The X5000 contains both paths, but `diskboot` finds none of its drivers there.*[^finders]

`mediaboot` has no arrow to the list. Its code opens and closes each unit and adds no node itself. The drivers probably announce their disks at that moment, but we have not seen that path in use.

| Resident | Priority | Method | On the observed X5000 |
|---|---|---|---|
| `diskboot` | −45 | opens the drivers named in `diskboot.config` | none of them is present |
| `mounter.library` | −45 | waits for announcements | mounts the SATA disk |
| `mediaboot` | −46 | only without `diskboot`: opens the drivers of the same list | `Diskboot is present. Skip mounting static devices.` |

A line in `diskboot.config` has the form `device units flags`, for example `sii3114ide.device 16 3`. Flag 1 means hard disks, 2 optical drives, 3 both. Values from 4 up include logical units. The file is a data module of the Kickstart, so a change needs a reboot. For an older PCI controller, both the driver and `diskboot.config` must be in the kicklayout. See [Kicklayout and Loader](kicklayout_and_loader.md).

USB disks go the announcement way too, but they need time, since the bus has to be enumerated. The resident `USB boot point delay` at −49 exists for that. Its file contains the message `Boot delay timed out before USB bus was enumerated`, so it waits for the enumeration, with a time limit.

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

## bootmenu Asks Before the Disk Is Chosen

At priority −50 the resident `bootmenu` asks for user input. It must run after the USB stack, because there is no other keyboard, and before `strap`. Both mouse buttons or the Help key open the menu; ScrollLock acts as Help on a PC keyboard. Ctrl or the middle mouse button skip the Startup-Sequence without a menu.

Without a key press the resident waits 5 ticks and continues. If your USB keyboard or mouse is too slow for that, the firmware variable `bootmenu_waitticks` extends the time to 25, 50 or 100 ticks.[^wait]

`bootmenu` also applies the **preferred boot device**. Two sources can name it: a kicklayout module `BootDevice`, or the firmware variable `os4_bootdevice`, which amigaboot turns into such a module. Without either the log says `No preferred BootDevice specified`, and the priority decides.

## strap Walks the List

The name is short for bootstrap. For each node in the list, 53.4 does the following:

```mermaid
flowchart TD
    A["next node in MountList"] -->|"no more nodes"| N["No boot device found:<br/>picture that asks for a disk"]
    A --> B{"ln_Type is<br/>NT_BOOTNODE?"}
    B -->|"no"| A
    B -->|"yes"| J{"boot blocks declared<br/>in the DosEnvec?"}
    J -->|"no"| C{"ln_Name =<br/>ConfigDev?"}
    J -->|"yes"| K["read them; if valid,<br/>boot from their code"]
    K -->|"invalid"| A
    C -->|"0"| A
    C -->|"1"| F["move the node to the head<br/>of the list"]
    C -->|"pointer"| D{"board has a valid<br/>DiagArea with boot code?"}
    D -->|"no"| A
    D -->|"yes"| F
    F --> G{"ConfigDev is a<br/>pointer?"}
    G -->|"yes"| E["call the BootPoint code<br/>of the board, native or 68k"]
    E -->|"returns: node goes back<br/>to its old place"| A
    G -->|"no"| H["FindResident dos.library.ppc,<br/>else dos.library"]
    H --> I["InitResident:<br/>does not return on success"]
```

**Boot blocks come first.** If the environment vector of a node (`DosEnvec`) has more than 18 entries and `de_BootSectors` is not 0, `strap` treats the partition as a boot block device. It opens the driver, reads the blocks and checks for `BOOT` or `DOS` and for the checksum. An invalid block means "next node", not "start dos.library". This holds for a hard disk partition as well as for a floppy. Partitions that are meant to start dos.library directly need 0 there.

Moving the node to the head of the list is the hand-over protocol. dos.library takes the first node of `MountList` as the boot device: `Bootnode from expansion->mountlist is device name "ADH0"`.

If no node works, `strap` prints `No boot device found!` and shows the picture that asks for a disk. The strings also name `trackdisk.device` and `a1floppy.device`: that part of the file serves machines with a floppy drive.

### The Log Line `Skipping non-boot node` Is Harmless

A boot log of the X5000 contains the line `Skipping non-boot node 0x6FFA83E2 (type = 111)`. No driver added such a node. The address is expansion.library's base plus 0x4A, which is the offset of `MountList` in `struct ExpansionBase` (74). So `strap` starts its walk **at the list header itself** and treats it as the first node. The "type" 111 is 0x6F, the first byte of the pointer in `lh_TailPred`, and the check for `NT_BOOTNODE` (16) rejects it.

The logs of other machines agree with this explanation. The Pegasos II and Sam460ex print the same address, and Classic, whose heap ends at 0x3FFFFFFF, prints `0x3FFA83E2 (type = 63)`, which is 0x3F. So the line is harmless, by our reading, and you can ignore it.[^header]

### On Other Machines

From `strap` on, the emulated Pegasos II, Sam460ex and Classic behave alike. What comes before differs. The Pegasos II and Sam460ex systems have no `mounter.library` in the Kickstart; their nodes appear while `diskboot` runs, which opens the PCI and on-board disk drivers in its list: the older way. Their CD drive was in the list with priority 10 and was skipped as a non-boot node; the disk with priority 5 was chosen.

On Classic, `strap` first treated `DF0` as a boot block device and started the 68k `trackdisk.device` for it, then went on to `DH1`.

## dos.library Starts

`strap` runs on `exec.task`, and the start of dos.library ends that task:

1. dos.library is created, and finds the residents `con-handler`, `filesystem` and `shell`.
2. It adds its service processes: `dos_lock_handler`, `dos_nbmd_process`, `dos_signal_server`, `dos_filedir_notify`, `dos_appdir_server`.
3. It adds the process `Initial CLI`.
4. `exec.task` removes itself: `BootCli process started, initial doslib create task now ending`. dos 54.x words it differently: `"Initial CLI" process started, doslib creation task now ending.`
5. `Initial CLI` starts the file system of the boot partition, here the process `ADH0/SmartFilesystem 1.293`, and the handlers for `CON:` and `RAW:`.
6. It runs the residents of the AFTERDOS pass. One of them is `ramlib`; from then on, `OpenLibrary()` can load from `LIBS:`.
7. It creates the basic assigns and runs the Startup-Sequence. Before the first line of the script, `ENVARC:` is `SYS:Prefs/Env-Archive`, and `LOCALE:` and `CLASSES:` exist.

```mermaid
flowchart TB
    subgraph X["exec.task"]
        A1["strap starts<br/>dos.library"] --> A2["add the service<br/>processes"] --> A3["add Initial CLI"] --> A4["remove itself"]
    end
    subgraph I["Initial CLI"]
        B1["start the boot file<br/>system, CON:, RAW:"] --> B2["start the AFTERDOS<br/>residents"] --> B3["create the<br/>basic assigns"] --> B4["run the<br/>Startup-Sequence"]
    end
    subgraph F["File system process, here ADH0"]
        C1["serves the boot volume"]
    end
    subgraph R["ramlib"]
        D1["loads from LIBS: for<br/>OpenLibrary()"]
    end
    A3 ==>|"hand-over"| B1
    B1 -->|"creates"| C1
    B2 -->|"creates"| D1
    C1 -.->|"script file"| B4
```

*Each box group is one task or process; the thick arrow is the hand-over.*[^dosstart]

Step 5 explains an old rule in new clothes. The file system of the boot partition must be in the Kickstart, because it is needed before anything can be read. `FFS`, `NGFS` and the CD file system are there. `SFS` is there on the examined volume because Enhancer Software was installed; the Kickstart of the X5000 disc does not have it, the ones for the Pegasos II, Sam460ex and Classic do. The FAT and NTFS file systems are installed in `L:`, so a partition of that type cannot be the boot volume of a stock system.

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

The two hooks differ. `User-Startup` runs **in the foreground**: a command there that waits stops the boot before the Workbench. `Network-Startup` runs in the background, so nothing after it can assume that the network is up. Network and Workbench are a race: with dos 53.158 `Workbench` appeared in the log before three of the four TCP/IP processes, with dos 54.112 after all of them.[^race]

`LoadWB` starts the Workbench process and returns. The Workbench then starts the programs in the list of the `WBStartup` preferences. It opens the drawer `SYS:WBStartup` only if that list cannot be read. Every step is described in [From Startup to Workbench](startup_to_workbench.md).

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

## When to Use Which Hook

| You want to | Use | Do not use |
|---|---|---|
| make another partition the default | boot priority in the RDB, or `os4_bootdevice` | an edited Startup-Sequence that reassigns `SYS:` |
| boot once from another partition | the boot menu | changed priorities |
| start a background program | the list in `Prefs/WBStartup`, or `C:WBStartupCTRL ADD` | `S:User-Startup`, if it needs the Workbench screen; the drawer `SYS:WBStartup`, which is [normally not read](startup_to_workbench.md) |
| add an assign or a path | `S:User-Startup` | `S:Startup-Sequence`: updates replace it |
| support a new disk controller | `AnnounceDevice()` in the driver | your own partition parser and `AddBootNode()` |

## Pitfalls

### A Boot Disk Driver That Returns Too Early

The driver calls `AnnounceDevice()` in its init code and returns. The call only sends a message, so `strap` can run before the mounter has read the partition table, and the machine shows the insert-disk picture. It would work on some boots, which makes such an error hard to find. Pass `MNTA_AnnounceCompletedHook` and wait for it, with a timeout, since a disk without a readable partition table must not stop the boot. This follows from the autodoc; we have not provoked the failure.

### A Program in User-Startup That Waits

```sh
MyServer
```

A line like this in `S:User-Startup` waits for the command to end, so `LoadWB` is never reached. The screen stays empty and it looks like a crash. Write `Run >NIL: MyServer`. To repair the system, hold Ctrl at start, which skips the Startup-Sequence.

### Two Partitions with the Same Priority

If two partitions have boot priority 0, "the first disk" is not a rule you can rely on. The order depends on which node was added first, and that depends on the order in which drivers find their disks. Give each bootable partition a different priority, and −128 to all that must not boot.

### Kickstart and System from Different Partitions

You start a new Kickstart from `ADH1` in the amigaboot menu, and `SYS:` is still the old volume. The firmware chooses the Kickstart, `strap` chooses the volume, and without `os4_bootdevice` the second choice uses the priority alone. `NVSetVar os4_bootdevice auto` ties them together. See [Firmware and amigaboot](firmware_and_amigaboot.md).

## What 3.x and Linux Programmers Get Wrong

- **`Install` is normally not needed for a hard disk.** A partition without declared boot blocks (`de_BootSectors` = 0) starts dos.library directly, and no boot block is read. With a nonzero value the old rule applies, and an invalid boot block makes the partition unbootable.
- **`SYS:` is not "the first partition".** It is the partition whose node was at the head of the list when dos.library started.
- **There is no `/etc/fstab`.** Partitions of announced disks are mounted by the mounter; `DEVS:DOSDrivers` covers the rest.
- **There is no service manager.** The order in the script is the only dependency system.

## What Is Not Known

- The time limit of `USB boot point delay`.
- How `bootmenu` changes the list for a preferred device: by priority or by order.
- The program `romboot` at −40. Its strings name `DF0`, `FD0`, `trackdisk.device`; it did nothing visible in the observed boot.

## References

- Boot log of the debug kernel 53.89 in the emulated X5000, `debuglevel=7`
- Disassembly of `Kickstart/strap.kmod` 53.4; strings of `dos.library.kmod` 53.158 and `usbsys.device` 53.14
- SDK 54.25: `expansion/expansionbase.h`, `dos/filehandler.h`; `expansion.doc` (`AddBootNode`), `mounter.doc` (`AnnounceDevice`), `ramlib.doc`
- AmigaOS 4.1 FE: `S/Startup-Sequence` 53.11, `Documentation/bootmenu.doc`, `Documentation/mounter_readme`
- x5000-emu, `docs/os4-boot-chain.md` §7 and §8.5

## See Also

- [Resident Modules](resident_modules.md)
- [From Power-On to Workbench](boot_overview.md)
- [Firmware and amigaboot](firmware_and_amigaboot.md)
- [Kicklayout and Loader](kicklayout_and_loader.md)

[^setup]: Observed on an emulated X5000 with one SATA disk that has two SFS (Smart File System) partitions, `ADH0` and `ADH1`. All log lines below come from its debug kernel unless another machine is named.
[^announce]: The rules come from `mounter.doc/AnnounceDevice`. That the SATA driver follows them is our conclusion from the order of its log lines.
[^finders]: Emulated machines; the calls of `massstorage.usbfd` 53.83 and `mediaboot` 53.19 from the disassembly.
[^node]: Priorities from `expansion.doc/AddBootNode`; the value 1 and the order of the checks below from the disassembly of `strap.kmod` 53.4.
[^wait]: Keys and variable from `bootmenu.doc`. The log shows 5 ticks on the emulated X5000 and Classic, 65 on the Sam460ex and 100 on the Pegasos II.
[^header]: Conclusion from the disassembly, the address arithmetic and the values in the running system.
[^dosstart]: Log of dos 53.158 on the emulated X5000. The AFTERDOS pass on this process is documented in `ramlib.doc`; the assigns are strings and code in `dos.library.kmod`.
[^race]: Order of the tasks in the log with 53.158: `IPrefs`, the USB stack process, `Mounter Companion Process`, `ConClip`, `RexxMaster`, `TCP/IP Log`, `Workbench`, then the other three TCP/IP processes. With 54.112 all four stand before `Workbench`. The use of the `WBStartup` list was read in workbench.library 53.53 and 53.62.
