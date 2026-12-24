[← Home](../README.md) · [Boot Sequence](README.md)

# Boot Overview

> **Type**: concept
> **Applies to**: AmigaOS 4.1 FE (AmigaOne X5000, exec 53.89, loader 53.8, amigaboot 53.21)

## Overview

Replace one file on an Amiga hard disk, `Kickstart/kernel`, and the next reset runs a different kernel. No ROM is flashed and no installer runs. There is no Kickstart ROM on an AmigaOne: about fifty separate files, nearly all of them ELF, are read from the boot partition at every power-on and linked into a ROM-like image in RAM `[RE]`.

That moves a problem that 3.x never had to the front of the boot. Something must read files from a partitioned disk before AmigaOS exists. Something else must link the files. Neither can use exec, dos or an AmigaOS driver. AmigaOS 4 on the X5000 solves this with a chain of programs. Each one runs in the state its predecessor left, does one job, and passes a few registers and memory structures on.

Two consequences follow for anybody who works on the system:

- **A failure belongs to one stage, and the stages fail differently.** U-Boot has a prompt, the loader stops in an endless loop, the kernel writes to a serial port. The first step of any diagnosis is to find out which program was running.
- **A driver for the boot disk is needed up to three times**: in U-Boot for amigaboot, in the Kickstart for dos.library, and on disk for everything else. A controller that Workbench can use is not necessarily one the machine can boot from.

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

*Three places for a disk driver. That amigaboot reaches only disks with a driver in U-Boot is a conclusion from its use of the UBootAPI table `[Inferred]`; see [Firmware and amigaboot](firmware_and_amigaboot.md).*

The observations below come from an emulated X5000 that enters the chain at the loader, with the debug kernel. Statements about U-Boot and amigaboot come from a disassembly of a real boot card. The tags say which is which.

## The Stages

| Stage | Program | Stored on | Started by | Ends when |
|---|---|---|---|---|
| 0 | P5020 pre-boot loader (hardware) | SoC; reads the boot card at byte 0x1000 | power-on | U-Boot is in on-chip static RAM (SRAM) |
| 1 | U-Boot 2014.04, board name CYRUS | boot card | stage 0 | `boota` calls amigaboot |
| 2 | amigaboot 53.21 | boot card, byte 0x800000 | U-Boot command `boota` | it jumps to the first byte of the loader |
| 3 | `Kickstart/loader` 53.8 | boot partition | amigaboot | it calls `HAL_start` in the kernel |
| 4 | `Kickstart/kernel` 53.89 | boot partition | the loader | multitasking is on |
| 5 | Kickstart modules (46 other files in the examined list, 54 on the X5000 disc) | boot partition | exec, by priority | `strap` hands over to dos.library |
| 6 | dos.library, `S:Startup-Sequence`, Workbench | boot partition | `strap` | the user stops it |

Stages 0 to 2 belong to the board, not to the operating system. Stage 0 is part of the processor. Stages 1 and 2 live on a microSD card inside the case, which has no file system and does not appear in a disk tool `[RE]`. Stages 3 to 6 belong to the installation, so two partitions can hold two complete and different Kickstarts.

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

One detail in the diagram surprises most readers. amigaboot loads **all** Kickstart files but understands none of them. It copies them into RAM as raw bytes, builds a list, and jumps to byte 0 of the file named by the `EXEC` line `[RE]`. The ELF parsing happens in the loader. This split lets a new loader or a new file format ship with the operating system, without a firmware update.

## The Time Line

```mermaid
sequenceDiagram
    participant UB as U-Boot
    participant AB as amigaboot
    participant LD as loader
    participant K as kernel
    participant M as modules
    participant D as dos.library
    UB->>AB: r3 = memory and clock block
    AB->>LD: r4 = files, r5 = boot info, r6 = command line
    LD->>K: HAL_start, r5 and r6 = "FDTVALID", r7 = FDT or 0
    K->>K: MMU, memory, ExecBase
    K->>M: SINGLETASK residents
    M->>K: exec.library: StartExec, multitasking on
    K->>M: COLDSTART residents, priority 127 down to -60
    M->>D: strap picks the boot node, starts dos
    D->>M: AFTERDOS residents
    D->>D: Initial CLI runs S:Startup-Sequence
```

What each phase leaves for the next:

1. **Firmware.** RAM works, the MMU maps it one to one, PCI Express is enumerated and the base address registers are assigned. AmigaOS relies on all of that and never repeats it `[RE]`. See [Firmware and amigaboot](firmware_and_amigaboot.md).
2. **amigaboot.** The Kickstart files sit in the top 64 MiB of usable RAM, described by an Exec-style list `[RE]`.
3. **Loader.** Code, read-only data and data of all modules are collected in three areas: code from 0x01800000, read-only data from 0x02000000, and the data behind it. A module table at 0x3200 describes them `[RE]`. See [Kicklayout and Loader](kicklayout_and_loader.md).
4. **Kernel.** New page table, memory lists, ExecBase, the list of residents, and at the end the first tasks. See [Kernel Cold Start](kernel_coldstart.md).
5. **Residents.** 58 modules start in the COLDSTART pass of the observed system. They bring up graphics, USB, SATA and the file systems `[Live]`. See [Resident Modules](resident_modules.md).
6. **DOS.** The boot volume is mounted, 9 more residents start, and the first shell runs the Startup-Sequence `[Live]`. See [The DOS Boot](dos_boot.md).

## Milestones in the Serial Log

The debug kernel reports every step on the serial port. These lines mark the transitions, in the order in which they appeared `[Live]`:

| Line in the log (shortened) | Meaning |
|---|---|
| `[ColdStart] exec 53.89 (28.11.2016)` | stage 4: the kernel owns the CPU |
| `[HAL_SetupMMU] Setting up MMU` | the kernel builds its own page table |
| `No ExecBase found` | normal at a cold start: address 4 holds no valid ExecBase yet |
| `Let the good times roll !!! Multitasking enabled` | the scheduler runs |
| `Initializing rom tag Shutdown Handler` | first resident of the COLDSTART pass |
| `[strap] Device node "ADH0" is boot point device` | a boot device was found |
| `[strap] Handover to dos for "ADH0"` | end of stage 5 |
| `Adding Task ..., Initial CLI` | the first shell process exists |
| `BootCli process started, initial doslib create task now ending` | the cold start task removes itself. With dos 54.x: `"Initial CLI" process started, doslib creation task now ending.` |

If the last line on the port comes from the loader, no kernel ran. If there is no output at all, check the command line first: without the word `serial` in the firmware variable `os4_commandline` the kernel sends nothing to the port `[RE]` and writes its debug output to a memory buffer, which `C:DumpDebugBuffer` shows after the boot `[Web]`.

## On Other Machines

The order of the stages from the kernel on is common to all machines that were started: the same milestones appear in the same order in the logs of the emulated Pegasos II, Sam460ex and Classic Amiga. The way to the kernel and the addresses differ `[Live]` `[RE]` (logs, Kicklayouts of the discs):

| | X5000 | Sam460ex | Pegasos II | Classic A4000 |
|---|---|---|---|---|
| Firmware | U-Boot | U-Boot | Open Firmware | Kickstart 3.x ROM on the 68k |
| Reads the Kicklayout | amigaboot | amigaboot | `amigaboot.of` | `C:BootLoader`, a 68k program |
| `EXEC` line | `Kickstart/loader` | `Kickstart/loader` | `Kickstart/loader.of` | `Kickstart/kernel` |
| `MODULE` lines on the FE disc | 55 | 59 | 55 | 82 |
| Residents in the system examined | 87 (53.89), 97 (54.30) | 96 (54.30) | 95 (54.30) | 119 (53.70) |

The emulated Pegasos II starts with substitutes for firmware and `amigaboot.of`, so its first two stages are known from the disc and the documentation only. Addresses: [Kernel Cold Start](kernel_coldstart.md#on-other-machines). The Classic start: [Classic PowerPC Cards](../01_hardware/classic_powerpc.md).

## Where Classic Knowledge Misleads

| Topic | 3.x on a 68k Amiga | AmigaOS 4 on the X5000 |
|---|---|---|
| Kickstart | mask ROM or EPROM at 0xF80000 | files in `SYS:Kickstart/`, linked at every boot |
| Who links the modules | the ROM build at the factory | the loader, on your machine |
| Reset | CPU fetches its vector from ROM | the P5020 reads a microSD card |
| Hardware set-up before exec | minimal: overlay off, chip select | DDR, PCI Express, SATA, USB in U-Boot |
| Choice of the Kickstart | change the ROM or use a kick tool | choose a partition or a `LABEL` |
| Resident flags | COLDSTART, SINGLETASK, AFTERDOS | the same three passes, same structure |
| Boot code of a disk | 68k code in the boot block | only if the partition declares boot blocks; otherwise dos.library is started directly |
| Early Startup Control | both mouse buttons | both mouse buttons or Help, but also a separate U-Boot menu |

The lower half of the table is deliberately conservative. RomTags, priorities, `strap`, boot nodes and `S:Startup-Sequence` still work like in the ROM Kernel Manuals. The part below exec was replaced, the part above it was kept, because third-party software depends on it `[Inferred]`.

A Linux programmer expects one kernel image, a device tree and an initial RAM disk. The nearest equivalents are the linked Kickstart image, a kernel **built for one board** instead of a device tree, and the module list. amigaboot does pass a flattened device tree (FDT), but it contains only a `/memory` node `[RE]`.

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

The program was compiled and run in the emulated X5000 `[Live]`:

```text
exec.library 53.89
87 residents: 5 SINGLETASK, 58 COLDSTART, 9 AFTERDOS
SYS: is ADH0:
```

One module can carry two pass flags, and one without any of them starts on demand, so the three counts need not add up to the total. Here 16 residents have no pass flag and one has two.

## Which Stage Do You Need to Change?

| Goal | Change | Do not change |
|---|---|---|
| Test another kernel or module | a second `LABEL` in `Kickstart/kicklayout` | the only working configuration |
| Pass options to the kernel | `os4_commandline` in the firmware | `kicklayout`: it has no option syntax |
| Boot another partition | `os4_bootdevice`, `boot_config`, or the boot priority | the Startup-Sequence |
| Start a program at every boot | `S:User-Startup`, or the list in `Prefs/WBStartup` | the Kickstart; the drawer `SYS:WBStartup`, which is [normally not read](startup_to_workbench.md) |
| Load a driver before dos.library | a Kickstart module with a RomTag | `DEVS:`: it is not readable yet |

Put code into the Kickstart only when it must run before the boot volume is mounted. Everything else is easier to update and easier to repair from disk.

## Pitfalls

### 1. A backup without the boot card

**Wrong**: image the hard disk, then rewrite or replace the card and assume that the machine boots.

**Why**: U-Boot, its variables and amigaboot exist only on the card. Without the saved variables the built-in defaults know nothing about AmigaOS and try to load a Linux kernel over the network `[Inferred]`, a conclusion from the default environment in the U-Boot binary.

**Right**: image both the disk and the card.

### 2. Debugging the wrong stage

**Wrong**: "The kernel hangs, there is no output", so the kernel is swapped.

**Why**: the loader reports errors and then loops forever, and the serial log can be disabled. Both look like a dead kernel.

**Right**: capture the serial port from power-on. U-Boot, amigaboot, loader and kernel each have their own banner or message style.

### 3. Treating emulator time as machine time

**Wrong**: use timings of an emulated boot to argue about the real board.

**Why**: the direct boot of the emulator skips stages 0 to 2. Its order of events is that of the real modules, its timing is not.

**Right**: use emulation for the order and the structures, a real board for durations.

## What Is Not Known

- U-Boot in the version `2018-10-05` was released later for the board. Whether it kept the card layout of the 2016 version is not confirmed by a dump.
- An X5000 with AmigaOS 4.1 FE Update 2 and its hotfix has exec 54.30. The stages are the same, but the addresses in this section were measured with 53.89.

## References

- Boot log of the debug kernel 53.89 in the emulated X5000, `debuglevel=7`
- x5000-emu, `docs/os4-boot-chain.md` §1, §5 to §7 (stages, loader, kernel)
- x5000-emu, `docs/x5000-boot-sd.md` §3 to §7 (boot card, U-Boot, amigaboot)
- [Debug Kernel, wiki.amigaos.net](https://wiki.amigaos.net/wiki/Debug_Kernel) `[Web]`
- SDK 54.25: `exec/resident.h`, `exec/execbase.h`, `dos.doc` (`DevNameFromLock`)

## See Also

- [Firmware and amigaboot](firmware_and_amigaboot.md)
- [Kicklayout and Loader](kicklayout_and_loader.md)
- [Kernel Cold Start](kernel_coldstart.md)
- [Resident Modules](resident_modules.md)
- [The DOS Boot](dos_boot.md)
- [Module Versions](../15_references/module_versions.md)
