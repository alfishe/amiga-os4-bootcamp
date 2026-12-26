[← Home](../README.md) · [Boot Sequence](README.md)

# Boot Overview — Stages, Programs, Reading the Serial Log

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE on the AmigaOne X5000; other machines are compared below

## Overview

Booting is everything that happens between pressing the power button and seeing the desktop. No single program does it. A chain of programs does, in which each one prepares the machine a little further, loads the next one, and hands over. On an AmigaOne X5000 the chain begins with U-Boot, the firmware on a small memory card, continues with the kernel and the system modules of AmigaOS, and ends with the Workbench, the desktop.

This article shows the whole chain on one page: which programs take part, where they are stored, what each one leaves for the next, and how to see where a start has stopped. Each stage has an article of its own, linked below. You need no knowledge of AmigaOS internals here; unknown terms are in the [Glossary](../00_overview/glossary.md).

The core of the system is called the **Kickstart**: the kernel *exec*, the DOS library, the graphics library and the drivers that are needed to reach the first disk. In the Amigas of the 1980s and 1990s it was a ROM chip. An AmigaOne has no such ROM. About fifty separate files, nearly all of them ELF programs, are read from the boot partition at every power-on and linked into a ROM-like image in RAM.[^chain] So you can replace one file on the hard disk, `Kickstart/kernel`, and the next reset runs a different kernel. Nothing is flashed and no installer runs.

That creates a problem that AmigaOS 3.x never had. Something must read files from a partitioned disk before AmigaOS exists, and something else must link them, and neither can use exec, dos.library or an AmigaOS driver. The chain of small programs is the answer. Each one runs in the state that its predecessor left behind, does one job, and passes on a few registers and memory structures.

If your machine does not start, the chain is good news: the failure belongs to one program, and the programs fail differently. U-Boot has a prompt, the loader stops in an endless loop, the kernel writes to a serial port. Find out first [which of them was running](#how-far-did-it-get-reading-the-serial-log).

---

## The Seven Stages

The first three stages belong to the board, the other four to the installation of AmigaOS. Stage 0 is part of the processor, and the next two live on a microSD card inside the case. That card has no file system and no disk tool shows it, so it is easily forgotten.[^card] Stages 3 to 6 are files on the boot partition, which is why two partitions can hold two complete and different Kickstarts.

| Stage | Program | Stored on | Started by | Ends when |
|---|---|---|---|---|
| 0 | P5020 pre-boot loader (hardware) | system-on-chip (SoC); reads the boot card at byte 0x1000 | power-on | U-Boot is in on-chip static RAM (SRAM) |
| 1 | U-Boot 2014.04, board name CYRUS | boot card | stage 0 | `boota` calls amigaboot |
| 2 | amigaboot 53.21 | boot card, byte 0x800000 | U-Boot command `boota` | it jumps to the first byte of the loader |
| 3 | `Kickstart/loader` 53.8 | boot partition | amigaboot | it calls `HAL_start` in the kernel |
| 4 | `Kickstart/kernel` 53.89 | boot partition | the loader | multitasking is on |
| 5 | Kickstart modules (46 other files in the examined list, 54 on the X5000 disc) | boot partition | exec, by priority | `strap` hands over to dos.library |
| 6 | dos.library, `S:Startup-Sequence`, Workbench | boot partition | `strap` | the user stops it |

The first diagram sorts the programs by the place where they are stored:

```mermaid
flowchart TB
    ROM["P5020 pre-boot loader"] -->|"copies U-Boot to SRAM"| CARD
    subgraph CARD["microSD boot card"]
        direction LR
        UB["U-Boot"] -->|"boota"| AB["amigaboot"]
    end
    CARD -->|"amigaboot parses the kicklayout<br/>and reads all files raw"| KS
    subgraph KS["Boot partition, drawer Kickstart"]
        KL["kicklayout"]
        LD["loader"] -->|"links and relocates"| MO["modules"]
        LD -->|"links, relocates, calls"| KE["kernel"]
        KE -->|"RomTag scan,<br/>start by priority"| MO
    end
    KS -->|"dos.library runs"| SY["Boot partition, the rest:<br/>S:Startup-Sequence, LIBS:, C:"]
```

Look at the arrow from the card to the boot partition. amigaboot loads **all** Kickstart files and understands none of them: it copies them into RAM as raw bytes, builds a list, and jumps to byte 0 of the file that the `EXEC` line names. Only the loader knows what an ELF file is. Thanks to this split, a new loader or a new file format can ship with the operating system, without a firmware update.

### Who Does Which Job

The second diagram sorts the same chain by responsibility. Each lane is one program, and the boxes in it are the jobs that no other stage repeats:

```mermaid
flowchart TB
    subgraph L1["U-Boot"]
        direction LR
        a1["train the DDR memory,<br/>enumerate PCI Express"] --> a2["start SATA and USB,<br/>run the menu, boota"]
    end
    subgraph L2["amigaboot"]
        direction LR
        b1["read the partition tables,<br/>find Kickstart/Kicklayout"] --> b2["choose a configuration,<br/>read its files raw into RAM"]
    end
    subgraph L3["loader"]
        direction LR
        c1["sort the sections of all<br/>modules into three areas"] --> c2["relocate, fill HAL_BootArea"]
    end
    subgraph L4["kernel"]
        direction LR
        d1["page table, memory<br/>systems, ExecBase"] --> d2["scan for RomTags,<br/>StartExec: first task"]
    end
    subgraph L5["residents on exec.task"]
        direction LR
        e1["graphics, input,<br/>USB and SATA drivers"] --> e2["boot nodes, boot menu,<br/>strap picks a node"]
    end
    subgraph L6["dos.library and Initial CLI"]
        direction LR
        f1["start the file system<br/>of the boot partition"] --> f2["AFTERDOS residents,<br/>basic assigns"]
    end
    subgraph L7["S:Startup-Sequence"]
        direction LR
        g1["assigns, screen modes,<br/>preferences, full USB"] --> g2["network in the<br/>background, LoadWB"]
    end
    L1 -->|"r3"| L2
    L2 -->|"r4, r5, r6"| L3
    L3 -->|"HAL_start"| L4
    L4 -->|"multitasking on"| L5
    L5 -->|"InitResident()<br/>of dos.library"| L6
    L6 -->|"Initial CLI opens<br/>the script"| L7
```

Hardware set-up is the firmware's job alone, reading files before AmigaOS exists is amigaboot's, and linking is the loader's. If a job fails, you know from the lane which program to look at and which article to open.

The lanes also differ in what the machine can do while they run, and that decides how a failure shows itself:

<img src="assets/boot_stages_capabilities.svg" width="980" alt="Stages 1 to 6 from U-Boot to the Startup-Sequence as seven columns; rows show who translates addresses, whether tasks exist, how a file is read, and how a failure shows: U-Boot prompt, reset, loader message and endless loop, a serial log that stops, the last Initializing line or the picture that asks for a disk, a log without Initial CLI, a boot picture that stays">

*Read a column to see what one stage can rely on, and a row to see where a capability appears. Files are readable twice with a gap between: through U-Boot until amigaboot jumps, and through dos.library after `strap`.*[^caps]

---

## What Each Stage Leaves Behind

No stage calls the previous one back. All that passes between them are a few registers and structures in memory:

```mermaid
sequenceDiagram
    participant UB as U-Boot
    participant AB as amigaboot
    participant LD as loader
    participant K as kernel
    participant M as modules
    participant D as dos.library
    UB->>AB: r3 = memory<br/>and clock block
    AB->>LD: r4 = files, r5 = boot info,<br/>r6 = command line
    LD->>K: HAL_start, r5 and r6 =<br/>FDTVALID, r7 = FDT or 0
    Note over K: MMU, memory, ExecBase
    K->>M: SINGLETASK residents
    Note over K,M: exec.library is the fourth of them:<br/>StartExec, multitasking on
    K->>M: COLDSTART residents,<br/>priority 127 down to -60
    M->>D: strap picks the boot<br/>node, starts dos.library
    D->>M: AFTERDOS residents
    Note over D: Initial CLI runs<br/>S:Startup-Sequence
```

1. **Firmware.** RAM works, the MMU maps it one to one, PCI Express is enumerated and the cards have their addresses. AmigaOS relies on all of that and never repeats it. See [Firmware and amigaboot](firmware_and_amigaboot.md).
2. **amigaboot.** The Kickstart files sit in the top 64 MiB of usable RAM, described by an Exec-style list.
3. **Loader.** The modules have been taken apart and sorted into three areas: code from 0x01800000, read-only data from 0x02000000, and the data behind it. A module table at 0x3200 describes them. See [Kicklayout and Loader](kicklayout_and_loader.md).
4. **Kernel.** There is a new page table, there are memory lists, an ExecBase, a list of residents, and at the end the first tasks. See [Kernel Cold Start](kernel_coldstart.md).
5. **Residents.** A *resident* is a module that exec finds by a small header, the RomTag, and starts by itself. 58 of them start in the COLDSTART pass of the observed system and bring up graphics, USB, SATA and the file systems. See [Resident Modules](resident_modules.md).
6. **DOS.** The boot volume is mounted, 9 more residents start, and the first shell runs the Startup-Sequence. See [The DOS Boot](dos_boot.md).[^leaves]

---

## How Far Did It Get? Reading the Serial Log

The debug kernel reports every step on the serial port. These lines mark the transitions, in the order in which they appear:[^log]

| Line in the log (shortened) | Meaning |
|---|---|
| `U-Boot 2014.04 (Oct 17 2016 - 08:22:22)` | stage 1: U-Boot runs |
| `## Starting application at 0x00200000 ...` | last line of U-Boot: amigaboot is called |
| `AmigaOS 4.x U-Boot Bootloader V53.21`, `Loading ...` lines | stage 2: amigaboot reads the Kickstart files |
| `About to call loader entry at 0x...` | last line of amigaboot; a loader that works prints nothing |
| `[ColdStart] exec 53.89 (28.11.2016)` | stage 4: the kernel owns the CPU |
| `[HAL_SetupMMU] Setting up MMU` | the kernel builds its own page table |
| `No ExecBase found` | normal at a cold start: address 4 holds no valid ExecBase yet |
| `Let the good times roll !!! Multitasking enabled` | the scheduler runs |
| `Initializing rom tag Shutdown Handler` | first resident of the COLDSTART pass |
| `[strap] Device node "ADH0" is boot point device` | a boot device was found |
| `[strap] Handover to dos for "ADH0"` | end of stage 5 |
| `Adding Task ..., Initial CLI` | the first shell process exists |
| `BootCli process started, initial doslib create task now ending` | the cold start task removes itself. With dos 54.x: `"Initial CLI" process started, doslib creation task now ending.` |

The first four rows were not taken from the same log as the rest, because the emulated system of this base normally skips the firmware. They are the texts of the two programs, seen in this order when the dumped firmware card was started in the emulator; [What U-Boot and amigaboot Print](firmware_and_amigaboot.md#what-u-boot-and-amigaboot-print) has the full list and its limits.

If the last line on the port comes from the loader, no kernel ran. If not even the line of U-Boot appears, although the cable works, look at the boot card: when the pre-boot loader finds no valid data there, the P5020 stops its reset, and no program ever starts.[^noreset] If only the lines of the kernel are missing, look at the command line before you suspect the kernel. Without the word `serial` in the firmware variable `os4_commandline`, the kernel sends nothing to the port. It writes its debug output to a memory buffer instead, which `C:DumpDebugBuffer` shows after the boot.[^serial]

The flowchart turns the table into questions. Start at the top with the captured log; every exit names the article that covers the stage that was running:

```mermaid
flowchart TD
    A{"Line with<br/>[ColdStart]?"} -->|"no"| L{"Last line starts<br/>with Loader:?"}
    L -->|"yes"| B2["Loader stopped: Kicklayout<br/>and Loader, Loader Messages"]
    L -->|"no, the last text is from<br/>U-Boot or amigaboot"| B{"serial in<br/>os4_commandline?"}
    B -->|"no"| B1["The kernel is silent by design:<br/>add serial, boot again"]
    B -->|"yes"| B3["No Kickstart started:<br/>Firmware and amigaboot"]
    A -->|"yes"| C{"Multitasking<br/>enabled?"}
    C -->|"no"| C1["Stopped in phases 1 to 7:<br/>Kernel Cold Start"]
    C -->|"yes"| D{"[strap] Handover<br/>to dos?"}
    D -->|"no, strap printed<br/>No boot device found!"| D1["No usable boot node:<br/>The DOS Boot"]
    D -->|"no, strap never ran"| D2["The last Initializing rom tag<br/>line names the resident:<br/>Resident Modules"]
    D -->|"yes"| E{"Adding Task ...,<br/>Initial CLI?"}
    E -->|"no"| E1["dos.library did not start:<br/>The DOS Boot"]
    E -->|"yes"| F["The script runs: From<br/>Startup to Workbench"]
```

The exits lead to [Loader Messages](kicklayout_and_loader.md#loader-messages), [Firmware and amigaboot](firmware_and_amigaboot.md), [Kernel Cold Start](kernel_coldstart.md#the-seven-phases), [Resident Modules](resident_modules.md#order-within-a-pass), [The DOS Boot](dos_boot.md#strap-choosing-the-boot-node) and [Finding the Step That Stops the Boot](startup_to_workbench.md#finding-the-step-that-stops-the-boot). A normal start prints no loader message at all, so a log that ends with firmware text while `serial` is set can also mean that the loader or the first instructions of the kernel stopped without a word.

---

## Three Places for a Disk Driver

The chain has a consequence for everybody who writes or chooses a disk controller. The controller of the boot disk needs a driver up to three times: in U-Boot, so that amigaboot can read the Kickstart; in the Kickstart, so that dos.library can mount the boot volume; and on disk for everything else. A controller that works perfectly under Workbench may still be one the machine cannot boot from.

```mermaid
flowchart LR
    subgraph S1["Firmware"]
        AB["amigaboot"] -->|"UBootAPI table"| UD["driver in U-Boot"]
    end
    subgraph S2["Kickstart"]
        DOS["dos.library and<br/>file system"] --> KD["driver module"]
    end
    subgraph S3["Running system"]
        WB["Workbench and<br/>programs"] --> DD["driver from disk"]
    end
    UD -->|"reads the<br/>Kickstart files"| C1["Controller 1:<br/>bootable"]
    KD -->|"mounts the<br/>boot volume"| C1
    DD -->|"mounts more<br/>volumes"| C2["Controller 2: visible in<br/>Workbench, not bootable"]
```

*Three places for a disk driver. That amigaboot reaches only disks with a driver in U-Boot is our conclusion: its only access to disks is a table of functions that U-Boot offers. See [Firmware and amigaboot](firmware_and_amigaboot.md).*

---

## On Other Machines

From the kernel on, the story is the same everywhere: the emulated Pegasos II, Sam460ex and Classic Amiga print the same milestones in the same order. What differs is the way to the kernel. The Pegasos II has Open Firmware and a loader of its own, and on a Classic Amiga a 68k program under the old Kickstart starts the kernel directly.[^machines]

| | X5000 | Sam460ex | Pegasos II | Classic A4000 |
|---|---|---|---|---|
| Firmware | U-Boot | U-Boot | Open Firmware | Kickstart 3.x ROM on the 68k |
| Reads the Kicklayout | amigaboot | the Second-Level Booter (SLB) in the boot blocks of the disk | `amigaboot.of` | `C:BootLoader`, a 68k program |
| `EXEC` line | `Kickstart/loader` | `Kickstart/loader` | `Kickstart/loader.of` | `Kickstart/kernel` |
| `MODULE` lines on the FE disc | 55 | 59 | 55 | 82 |
| Residents in the system examined | 87 (53.89), 97 (54.30) | 96 (54.30) | 95 (54.30) | 119 (53.70) |

[Boot by Machine](boot_by_machine.md) follows each path from reset to the kernel. The addresses are compared in [Kernel Cold Start](kernel_coldstart.md#on-other-machines), and [Classic Amiga: Start and Memory](classic_start_and_memory.md) follows the hand-over from the 68k.

---

## Compared with AmigaOS 3.x and Other Systems

A 68000 Amiga had its Kickstart in ROM at a fixed address, linked at the factory for one kind of hardware. AmigaOS 4 runs on boards with different processors and controllers, and its modules are updated one by one. So the ROM became a drawer of files, and the link step moved to your machine.

| Topic | 3.x on a 68k Amiga[^old] | AmigaOS 4 on the X5000 |
|---|---|---|
| Kickstart | ROM of 512 KB at 0xF80000 | files in `SYS:Kickstart/`, linked at every boot |
| Who links the modules | the ROM build at the factory | the loader, on your machine |
| Reset | CPU fetches its vector from ROM | the P5020 reads a microSD card |
| Hardware set-up before exec | minimal: the copy of the ROM at address 0 is switched off | DDR, PCI Express, SATA, USB in U-Boot |
| Choice of the Kickstart | change the ROM or use a kick tool | choose a partition or a `LABEL` |
| Resident flags | COLDSTART, SINGLETASK, AFTERDOS | the same three passes, same structure |
| Boot code of a disk | floppy: 68k code in the boot block; hard disk: usually boot code in the ROM of its controller | only if the partition declares boot blocks; otherwise dos.library is started directly |
| Early Startup Control | both mouse buttons | both mouse buttons or Help, but also a separate U-Boot menu |

The last three rows sound familiar on purpose. RomTags, priorities, `strap`, boot nodes and `S:Startup-Sequence` still work as in the ROM Kernel Manuals. The part below exec was replaced and the part above it was kept, in our view because third-party software depends on it.

### Modern Equivalents

If you come from Linux, you expect one kernel image, a device tree and an initial RAM disk. These are the nearest equivalents:

| AmigaOS 4 on the X5000 | Linux on a similar board | Where the comparison ends[^linux] |
|---|---|---|
| U-Boot | U-Boot | the same program, in a version with an added menu and the command `boota` |
| amigaboot with the kicklayout | GRUB with `grub.cfg` | amigaboot loads some fifty files, not a kernel and one RAM disk |
| loader | the linker that built the kernel | it runs at every boot, not once when the kernel is built |
| kernel | kernel image | **built for one board** instead of reading its devices from a device tree |
| Kickstart modules | drivers built into the kernel, or loaded from the initial RAM disk | they are linked sections in memory, not files in a mounted volume |
| resident priorities | the order of initcalls | visible in each module as one signed number |
| `S:Startup-Sequence` | an `rc` script before the time of systemd | no dependencies between services, no supervision |

amigaboot does pass a flattened device tree (FDT), but all it contains is a `/memory` node.

---

## Example: Report How the System Was Started

The program shows the version of the running kernel, counts the residents of each pass, and prints the DOS device behind `SYS:`. `ResModules` is an array of pointers that ends with NULL. In the 3.x format an entry with bit 31 set points to another array, so the loop handles that case too.

```c
#include <exec/execbase.h>
#include <exec/resident.h>
#include <dos/dos.h>
#include <proto/dos.h>
#include <proto/exec.h>
#include <stdio.h>

int main(void)
{
    struct ExecBase *eb = (struct ExecBase *)SysBase;
    uint32 *tag = (uint32 *)eb->ResModules;
    uint32 total = 0, single = 0, cold = 0, after = 0;

    printf("exec.library %u.%u\n", eb->LibNode.lib_Version, eb->LibNode.lib_Revision);

    while (tag != NULL && *tag != 0) {
        if (*tag & 0x80000000UL) {              /* link to the next array */
            tag = (uint32 *)(*tag & 0x7FFFFFFFUL);
            continue;
        }
        const struct Resident *r = (const struct Resident *)*tag++;
        total++;
        if (r->rt_Flags & RTF_SINGLETASK) single++;
        if (r->rt_Flags & RTF_COLDSTART)  cold++;
        if (r->rt_Flags & RTF_AFTERDOS)   after++;
    }
    printf("%lu residents: %lu SINGLETASK, %lu COLDSTART, %lu AFTERDOS\n",
           total, single, cold, after);

    BPTR lock = IDOS->Lock("SYS:", SHARED_LOCK);
    if (lock != 0) {
        char name[256];
        if (IDOS->DevNameFromLock(lock, name, sizeof(name), DN_FULLPATH))
            printf("SYS: is %s\n", name);
        IDOS->UnLock(lock);
    }
    return 0;
}
```

On the emulated X5000 it prints:

```text
exec.library 53.89
87 residents: 5 SINGLETASK, 58 COLDSTART, 9 AFTERDOS
SYS: is ADH0:
```

The three counts need not add up to the total. A module can belong to two passes, as one does here, and 16 others belong to none: they start on demand.

---

## Which Stage Do You Need to Change?

| Goal | Change | Do not change |
|---|---|---|
| Test another kernel or module | a second `LABEL` in `Kickstart/kicklayout` | the only working configuration |
| Pass options to the kernel | `os4_commandline` in the firmware | `kicklayout`: it has no option syntax |
| Boot another partition | `os4_bootdevice`, `boot_config`, or the boot priority | the Startup-Sequence |
| Start a program at every boot | `S:User-Startup`, or the list in `Prefs/WBStartup` | the Kickstart; the drawer `SYS:WBStartup`, which is [normally not read](startup_to_workbench.md) |
| Load a driver before dos.library | a Kickstart module with a RomTag | `DEVS:`: it is not readable yet |

Put code into the Kickstart only when it must run before the boot volume is mounted. Everything else is easier to update and easier to repair from disk.

---

## Best Practices

1. Keep one configuration that works, and test new Kickstart files in a second `LABEL` or on a second partition.
2. Capture the serial port from power-on; a log that begins later does not show the stage that failed.
3. Back up the boot card as well as the hard disk.
4. Compare your log with the milestones above before you replace a file.
5. Put code on disk, not into the Kickstart, unless the boot volume cannot be mounted without it.

---

## Pitfalls

### 1. The Backup Without the Firmware

You image the hard disk, the card dies, you write a new one, and the machine does not boot. U-Boot, its variables and amigaboot exist only on the card. Without the saved variables, U-Boot falls back to built-in defaults that know nothing about AmigaOS and, as far as the default environment in the binary shows, try to load a Linux kernel over the network. Image both, the disk and the card.

### 2. The Silent Kernel

There is no serial output, so you replace the kernel, and nothing changes. Silence does not prove a dead kernel. The loader reports an error and then loops forever, and the serial log can be switched off; both look like a dead kernel. Capture the serial port from power-on. U-Boot, amigaboot, loader and kernel each have a banner or a message style of their own: U-Boot starts with `U-Boot 2014.04`, amigaboot with `AmigaOS 4.x U-Boot Bootloader`, every loader message with `Loader:`, and every kernel line with a function name in brackets. The lines are listed in [What U-Boot and amigaboot Print](firmware_and_amigaboot.md#what-u-boot-and-amigaboot-print) and [Loader Messages](kicklayout_and_loader.md#loader-messages).

### 3. The Boot Time from an Emulator

The emulated X5000 used here jumps straight to the loader and skips stages 0 to 2. The order of events is that of the real modules, the durations are not. Use emulation to learn about order and structures, and a real board to measure time.

---

## FAQ

**Can I have two versions of AmigaOS on one machine?** Yes. Each partition can have its own `Kickstart` drawer, and amigaboot lists all it finds, see [Firmware and amigaboot](firmware_and_amigaboot.md).

**Is there a kernel for all machines?** No. Each board has its own kernel file. Programs and libraries are common.

---

## What Is Not Known

- U-Boot in the version `2018-10-05` was released later for the board. Whether it kept the card layout of the 2016 version is not confirmed by a dump.
- An X5000 with FE Update 2 and its hotfix has exec 54.30. The stages are the same, but the addresses in this section were measured with 53.89.

---

## References

- Boot log of the debug kernel 53.89 in the emulated X5000, `debuglevel=7`
- x5000-emu, `docs/os4-boot-chain.md` §1, §5 to §7 (stages, loader, kernel)
- [Debug Kernel, wiki.amigaos.net](https://wiki.amigaos.net/wiki/Debug_Kernel)
- SDK 54.25: `exec/resident.h`, `exec/execbase.h`, `dos.doc` (`DevNameFromLock`)

## See Also

- [Firmware and amigaboot](firmware_and_amigaboot.md)
- [Kicklayout and Loader](kicklayout_and_loader.md)
- [Kernel Cold Start](kernel_coldstart.md)
- [Resident Modules](resident_modules.md)
- [The DOS Boot](dos_boot.md)
- [Module Versions](../15_references/module_versions.md)

[^chain]: The stages were read from the disassembly of a real boot card (U-Boot 2014.04, amigaboot 53.21) and of loader 53.8, both described in x5000-emu, `docs/os4-boot-chain.md` and `docs/x5000-boot-sd.md`.
[^card]: Dump of one card of 2016: no partition table, no file system. The board manual, table 15, describes the same areas by block number.
[^noreset]: P5020 manual, section 4.6.1, steps 12 and 16, and section 5.4.4. Not tried on a board.
[^leaves]: Items 1 to 3 from the disassembly. The numbers of residents were counted on an emulated X5000 with the debug kernel 53.89, which enters the chain at the loader.
[^caps]: Collected from the articles of this section, which give the sources: address translation and tasks from [Kernel Cold Start](kernel_coldstart.md), file access from [Firmware and amigaboot](firmware_and_amigaboot.md) and [The DOS Boot](dos_boot.md), the signs of a failure from [Kicklayout and Loader](kicklayout_and_loader.md#loader-messages), [Resident Modules](resident_modules.md#order-within-a-pass) and [The DOS Boot](dos_boot.md#the-hand-over-to-doslibrary). Stages 1 and 2 from the disassembly of a real boot card, the others from the emulated X5000 with exec 53.89.
[^log]: Log of the debug kernel 53.89 on the emulated X5000, `debuglevel=7`. Lines are shortened.
[^serial]: The role of `serial` was read in the disassembly; the memory buffer and `C:DumpDebugBuffer` are described on the [Debug Kernel](https://wiki.amigaos.net/wiki/Debug_Kernel) page.
[^machines]: Logs of the three emulated machines, and the Kicklayouts of the Final Edition discs. The emulated Pegasos II starts with substitutes for its firmware and for `amigaboot.of`, so its first two stages are known only from the disc and the documentation.
[^old]: [memory map of the A3000](http://amigadev.elowar.com/read/ADCD_2.1/Hardware_Manual_guide/node00D4.html), [reset](http://amigadev.elowar.com/read/ADCD_2.1/Hardware_Manual_guide/node0171.html), [boot process of 3.x](http://amigadev.elowar.com/read/ADCD_2.1/Devices_Manual_guide/node007C.html), [`exec/resident.h`](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node0643.html) and [Early Startup in the AmigaOS manual](https://wiki.amigaos.net/wiki/AmigaOS_Manual:_Early_Startup); a kick tool is [SKick](https://generic.aminet.net/util/boot/skick346.readme).
[^linux]: [U-Boot](https://docs.u-boot.org/en/latest/usage/cmd/bootm.html), [GRUB manual](https://web.archive.org/web/2023/https://www.gnu.org/software/grub/manual/grub/grub.html), [initramfs](https://docs.kernel.org/filesystems/ramfs-rootfs-initramfs.html), [booting PowerPC with a device tree](https://docs.kernel.org/arch/powerpc/booting.html), the order of initcalls in [`init/main.c`](https://github.com/torvalds/linux/blob/master/init/main.c), and [boot(7)](https://man7.org/linux/man-pages/man7/boot.7.html) for the scripts.
