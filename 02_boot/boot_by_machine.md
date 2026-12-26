[← Home](../README.md) · [Boot Sequence](README.md)

# Boot by Machine — Firmware, Loaders and Hand-Over from Classic PowerPC Cards to the A1222

<!-- type: concept -->

> **Applies to**: AmigaOS 4.0 to 4.1 FE Update 3 on all supported machines. Only the X5000 path was disassembled; the Classic, Pegasos II and Sam460ex were run in emulators; the AmigaOne, Sam440, X1000 and A1222 are described from published sources

## Overview

Every computer that runs AmigaOS 4 has to do the same thing after power-on: get the Kickstart, the core files of the system, from a disk into memory and start the kernel. This article compares how the different machines do that, from a Classic Amiga with a PowerPC card to the A1222. It tells you which program runs first on your machine, where that program is stored, how it finds the Kickstart, where its settings are kept, and where a failed start has most likely stopped.

You should know the general chain first. The [Boot Overview](boot_overview.md) explains it for the AmigaOne X5000 and defines the terms Kickstart, Kicklayout, loader and resident; the [Glossary](../00_overview/glossary.md) has the rest.

AmigaOS 4 runs on seven families of boards and starts in **five different ways**. One family begins on a 68k processor that is put into reset for good a few seconds later. Two keep the boot program of AmigaOS in hidden blocks beside the partition table of the hard disk. Two load it as an ordinary file with an Open Firmware name, although one of them has no Open Firmware. And the two newest keep it on a memory card inside the case, where no disk tool shows it; for the A1222 this rests on thin evidence.

The reason is the history of the machines. AmigaOS 4 never had a board of its own. It moved from one small maker to the next, and every maker brought the firmware of its own world: U-Boot from embedded Linux boards, Open Firmware from the workstation tradition, the Common Firmware Environment (CFE) of a chip vendor. None of them knows what a Kickstart is. So each machine got a small AmigaOS program that the firmware can start and that knows Amiga partitions and file systems. [Hardware Platforms](../00_overview/hardware_platforms.md) tells the history of the boards.

The good news is how early the differences end. **From the first line of the kernel on, all machines print the same milestones in the same order**, and from the first resident module on they run mostly the same files.[^same] Advice about the Startup-Sequence, the boot menu of AmigaOS or boot priorities therefore carries over from one machine to another. Advice about firmware variables, boot blocks and loader files does not.

### Find Your Machine

| Machine | Starts with | Section |
|---|---|---|
| Amiga 1200, 3000, 4000 with BlizzardPPC or CyberStormPPC | Kickstart 3.x ROM and `C:BootLoader` | [Classic Amigas](#classic-amigas-with-blizzardppc-or-cyberstormppc) |
| AmigaOne SE, XE, Micro-A1 | U-Boot and the SLB in boot blocks | [AmigaOne SE, XE and Micro-A1](#amigaone-se-xe-and-micro-a1-u-boot-and-the-second-level-booter) |
| Sam440ep, Sam460ex | U-Boot and the SLB in boot blocks | [Sam440 and Sam460](#sam440-and-sam460-the-same-scheme-with-published-source) |
| Pegasos II | Open Firmware and the file `amigaboot.of` | [Pegasos II](#pegasos-ii-open-firmware-and-a-file-named-amigabootof) |
| AmigaOne X1000 | CFE and the file `amigaboot.of` | [AmigaOne X1000](#amigaone-x1000-cfe-starts-the-same-file) |
| AmigaOne X5000, A1222 | U-Boot and amigaboot on a memory card | [X5000 and A1222](#amigaone-x5000-and-a1222-the-firmware-card) |

If the machine does not start, go to [Where a Start Stops](#where-a-start-stops-by-machine); to change a setting, to [The Same Setting on Each Machine](#the-same-setting-on-each-machine).

---

## Where the Paths Join

```mermaid
flowchart LR
    subgraph FW["Before the kernel: different on every machine"]
        C["Classic: ROM 3.x on the 68k,<br/>BootLoader"]
        A["AmigaOne: U-Boot, SLB, loader"]
        S["Sam440, Sam460: U-Boot, SLB, loader"]
        P["Pegasos II: Open Firmware,<br/>amigaboot.of, loader.of"]
        X1["X1000: CFE,<br/>amigaboot.of, loader.of"]
        X5["X5000: U-Boot, amigaboot, loader"]
        T["A1222: U-Boot, amigaboot<br/>by one source, not examined"]
    end
    K["Kernel file of the machine:<br/>ColdStart, MMU, ExecBase"]
    C & A & S & P & X1 & X5 & T --> K
    K --> R["Resident modules:<br/>SINGLETASK, COLDSTART"]
    R --> ST["bootmenu and strap<br/>choose the boot volume"]
    ST --> D["dos.library, Startup-Sequence,<br/>Workbench"]
```

Every path consists of the same three jobs, done by different programs:

1. **Firmware** makes memory, buses and at least one disk controller work. On a Classic Amiga the old Kickstart ROM and AmigaOS 3.x play this role.
2. **A boot program of AmigaOS** reads the `Kicklayout`, the text file that lists the Kickstart files, and loads these files into memory. Its name is `BootLoader`, SLB, `amigaboot.of` or amigaboot.
3. **A loader** links the files and calls the kernel. Only Classic has none: there the boot program starts the kernel itself.

The kernel is the first common point, with one reservation: it is a **different file for each machine family**. What is common is its source and its behavior, not its bytes. Behind it, the file systems, dos.library, Intuition and nearly everything else are the same files everywhere.[^same]

### The Matrix

<img src="assets/boot_matrix_by_machine.svg" width="1000" alt="Matrix of seven machine families against eight boot stages: firmware, where it is stored, where settings are kept, the program that finds the Kickstart, where that program is stored, the EXEC line of the Kicklayout, menus before the kernel, and output before the kernel; three cells of the A1222 have a red frame for one weak source or none">

*Read a column to follow one machine from reset to the kernel, and a row to see what changes between machines. The colored bar at the left of each cell marks the five ways to start. The sections below give the source of every cell.*[^matrix]

### Three Generations of the Boot Program

The program that finds the Kickstart has moved twice, each time further away from the disk that it boots:

```mermaid
timeline
    title Where the AmigaOS boot program is stored
    2002 to 2010 : SLB in boot blocks of the disk : AmigaOne : Sam440, Sam460
    2007 : BootLoader, a 68k command : Classic
    2009 to 2012 : amigaboot.of, a file on a partition : Pegasos II : X1000
    2016 : amigaboot.ub, firmware card : X5000
```

*The years are those of the first AmigaOS 4 release or loader file for the machine; see the sections below.*[^generations]

Each step removed a dependency. Boot blocks tie the boot program to one disk and to the tool that partitioned it. A file can be copied, but it has to lie on a partition that the firmware understands. The card of the X5000 frees the disk completely: an X5000 boot disk needs no boot code at all. The price is that the boot program is now updated like firmware and not like a file of the system.

---

## Classic Amigas with BlizzardPPC or CyberStormPPC

A Classic Amiga has no PowerPC firmware. Its Kickstart 3.x ROM runs on the 68k processor, mounts the AmigaOS 4 partition as a 3.x volume and executes its `S:Startup-Sequence`. That script calls `C:BootLoader`, a 68k program, which does the work of both amigaboot and the loader and then gives the machine to the PowerPC.[^classic]

```mermaid
flowchart TD
    A(["Power on: the 68k starts"]) --> B["Kickstart 3.x ROM:<br/>mounts the boot partition"]
    B --> C["S:Startup-Sequence<br/>runs on the 68k"]
    C --> D["C:BootLoader reads<br/>KickLayout-A1200, -A3000,<br/>-A4000 or -A4000T"]
    D --> E["Kernel and modules into<br/>accelerator RAM"]
    E --> F["ROM copy patched, reset vector<br/>written to 0xFFF00100"]
    F --> G["Reset of the Amiga"]
    G --> H["68k: releases the PowerPC,<br/>then stops"]
    H --> I{"PowerPC: first word of<br/>the kernel is 0x60000000?"}
    I -->|"yes"| J(["Kernel entry"])
    I -->|"no"| X["Screen color changes,<br/>machine resets"]
```

| Question | Answer on Classic |
|---|---|
| Who finds the Kickstart? | `BootLoader`, through the file system of AmigaOS 3.x. The boot partition must lie in the first 4 GiB of the disk and use a file system that the 68k can run |
| Which disks can boot? | those that the 68k side reaches. A disk at a PCI controller cannot: its driver is PowerPC code |
| Kicklayout | one file per model, chosen by `BootLoader`. Its `EXEC` line names `Kickstart/kernel`: there is no loader file |
| Settings | none in the firmware. Kernel options are arguments of `BootLoader` in the Startup-Sequence |
| Output before the kernel | a new background color before each step, written to the color register at 0xDFF180 |
| Kernel address | code from 0x08800000 on the emulated Amiga 4000 with CyberStormPPC; a BlizzardPPC has its memory at 0x10000000 or higher |
| Warm reset | returns to AmigaOS 4 from the image in memory, without the 68k detour |

The kernel does three things here that no other machine needs. It puts the 68k into reset and keeps it there, it switches off all interrupts and DMA (direct memory access) of the custom chips, and it finds out by itself where it runs: the board from the address at which it was loaded, the Amiga model from strings in the ROM, the clock by measuring the time base against a CIA timer. The Startup-Sequence then runs a second time, now on the PowerPC, and `BootLoader` does nothing.

[Classic Amiga: Start and Memory](classic_start_and_memory.md) follows the hand-over register by register. Nothing of this was seen on a real board; the BlizzardPPC is known from code only.

---

## AmigaOne SE, XE and Micro-A1: U-Boot and the Second-Level Booter

The first AmigaOne boards introduced the scheme that the Sam boards inherited. U-Boot, the firmware, contains a command written for AmigaOS, `boota`. It does not look for files. It reads a small program from reserved blocks at the start of the hard disk, the **Second-Level Booter (SLB)**, and starts it. The SLB then finds the Kicklayout and loads the Kickstart.[^a1]

The blocks belong to the partition table of the Amiga, the Rigid Disk Block (RDB). The SDK header says in its history that "V50 adds support for booting off the AmigaOne by the use of the secondary bootstrap code in the RDSK", and the RDB got a new field for it:

```c sdk=devices/hardblocks.h
    ULONG rdb_BootStrapCode;     /* Secondary bootstrap code. Uses sector type BOOT */
```

You install the SLB with Media Toolbox, the partitioning tool of AmigaOS 4, from the file `L:slb_v2`. A disk that was partitioned without this step has partitions and no boot code, and the firmware cannot start AmigaOS from it.

```mermaid
sequenceDiagram
    participant U as U-Boot
    participant F as boota, inside U-Boot
    participant D as Boot disk
    participant S as SLB
    participant L as Kickstart/loader
    participant K as kernel
    U->>U: countdown, menu, then the variable bootcmd
    U->>F: boota
    loop boot1, boot2, boot3
        F->>D: read the first sectors, look for a BOOT block
        D-->>F: chain of BOOT blocks, an ELF program
    end
    alt no SLB on any source
        F-->>U: message, back to the U-Boot prompt
    else SLB found
        F->>S: call it with a table of U-Boot functions
        S->>D: partitions, Kicklayout, Kickstart files
        S->>L: start the EXEC file
        L->>K: link the modules, call the kernel
    end
```

*The inner steps are those of the U-Boot source for the Sam460ex, described in the next section. For the AmigaOne only the outline is published.*

| Question | Answer on the AmigaOne |
|---|---|
| Firmware | U-Boot, version 1.1.1 in the user guide cited here, which says that AmigaOS 4 needs at least 1.0.0. The image has 512 KiB. Its source is lost, according to the QEMU project |
| Settings | U-Boot variables in non-volatile memory, saved with `saveenv` or from the menu |
| Boot sources | the variables `boot1`, `boot2` and `boot3` name device classes in the order to try, for example `cdrom` and `ide` |
| What the SLB reads | the partitions of the selected device that are marked bootable in Media Toolbox, and `Kickstart/Kicklayout` on them |
| `EXEC` line | `Kickstart/loader` |
| Menus | first a text countdown: Enter stops it and leads to the U-Boot prompt. Then, if `bootcmd` starts the menu, a countdown with a progress bar: Enter opens the boot selection, whose choices hold for this start only; any other key opens the preferences |
| Output before the kernel | the screen (`stdout=vga`) or the serial port (`stdout=serial`) at the speed in `baudrate`, with 8 data bits, no parity and 1 stop bit. The wiki gives 9600 as the default; the user guide sets 115200 in its example. Read the variable before you connect a terminal |

A few variables matter for AmigaOS on these boards:[^a1vars]

| Variable | Meaning |
|---|---|
| `boot_method` | `boota` for AmigaOS, `diskboot` to load a Linux image directly |
| `bootcmd` | `menu; run menuboot_cmd`: show the menu, then run what it selected |
| `menuboot_cmd` | for AmigaOS `ide reset; boota; boota; boota`: one `boota` for each boot source. The menu writes this variable |
| `boota_timeout` | seconds that the menu of the SLB waits, 10 in the wiki |
| `boot_config` | label of the default configuration in the Kicklayout |
| `os4_commandline` | options for the AmigaOS kernel; the wiki lists `debuglevel=0` as the usual value |
| `a1ide_conf`, `sii0680ide_conf`, `sii3112ide_conf` and similar | what is attached to a controller, one digit per port: 0 nothing, 1 hard disk, 2 CD or DVD drive. Not set means that the buses are scanned |

The U-Boot project itself once contained an early `boota` for the AmigaOne G3SE. It shows the principle in about a hundred lines: search the first 16 blocks of an IDE disk for a `BOOT` block with a correct checksum, follow the chain of blocks while checking each checksum, and copy the 123 longwords of data in each block to the load address. The first longword of the first block is not code but the offset of the entry point. If the variable `autostart` is `yes`, the code is called with the board information, the variable `amiga_bootargs` and the disk. The AmigaOne code entered U-Boot in November 2002. The firmware that was shipped does more, as its menus, its boot sources and its variables show, and its source is not available. Do not read this file as the code of U-Boot 1.1.1 on an AmigaOne.[^a1early]

How the SLB passes the files to the loader on this machine is not documented; not tested here. A stand-in for the SLB in emulators shows one hand-over that the loader accepts, see [The Hand-Over, Machine by Machine](#the-hand-over-machine-by-machine).

---

## Sam440 and Sam460: the Same Scheme, with Published Source

The boards of ACube use U-Boot with the same `boota` and the same SLB. For the Sam460ex the source of a U-Boot is public: the QEMU project keeps a copy based on ACube's version `2010.06.05` of April 2011, changed for the emulated board. Everything in this section that is called "the source" refers to that copy. A real board can differ in details, and the Sam440ep has an older U-Boot, 1.3.1d in February 2011.[^samsrc]

The file with the command calls itself "the AOS 4.x primary bootloader", and its messages speak of a first-level bootloader (FLB) and a second-level one. This is what `boota` does:

1. It reads `boot1`, `boot2` and `boot3` and keeps those that name a known source.
2. On a hard disk it reads the sectors from 0 to 256 one by one until it finds one that starts with `BOOT` and has a correct checksum. It follows the chain of such blocks and puts the contents together.
3. On a CD it reads the boot image that the disc declares. From the network it loads a file by TFTP, named by `netboot_file` or else `OS4Bootloader`, of at most 640 KiB. A help text that is left in the source as a comment calls this source "broken-TFTP-booting-dont-try-me".
4. It checks that the result is an ELF program. A good one is announced with `found AOS4 SLB`.
5. It calls the entry point with one argument, a pointer to a table of callbacks.

The table is the whole interface between firmware and SLB, and it explains why the SLB needs no driver. It contains functions to print and to read a key, to walk through the disks and read sectors, to read and set U-Boot variables, to allocate memory for the Kickstart modules, to get the board information, to decompress, and to draw on the screen. It carries a version number, 4 in this source. If the two sides do not match, the SLB returns an error code, and U-Boot prints `Second level bootloader is too old; please upgrade it.` or `Second level bootloader requires a newer BIOS version; please upgrade.`

| Question | Answer in the source for the Sam460ex |
|---|---|
| Default boot order | `boot1=ssiicdrom`, `boot2=ssii`, `boot3=usb`: by the names of the constants, CD and disk at a Silicon Image serial ATA controller, then a USB disk |
| Other source names | `s4sii`, `s4siicdrom`, `psii`, `psiicdrom`, `ucdrom`, `sata2-460`, `net` |
| Start of AmigaOS | `bootcmd=menu; run menuboot_cmd`, `menuboot_cmd=boota`, `boot_method=boota` |
| Kernel options | `os4_commandline=debuglevel=0` |
| Console | `stdout=vga`, `stdin=usbkbd`; serial speed 115200 |
| Where the variables are kept | an EEPROM, with 1 KiB for the whole environment |
| SLB on the Final Edition disc | `slb_v2` 1.19 of 26 November 2008 |
| `EXEC` line | `Kickstart/loader` |

Three properties follow from the scheme. A USB stick or an SD card can boot AmigaOS if it has an RDB with the SLB, a bootable partition and a copy of the system; ACube describes this in a guide of its own. A PCI controller can boot only if U-Boot has a source name for it. And the SLB belongs to the disk, so a new version reaches only the disks on which somebody installs it.[^samuse]

On the emulated Sam460ex the kernel 54.30 prints its banner on the same serial port, directly after the last line of U-Boot. That emulated run used a U-Boot built for the emulator and a disk at an added controller, so it shows nothing about the SLB on a real board.[^samlog]

---

## Pegasos II: Open Firmware and a File Named amigaboot.of

The Pegasos II has Open Firmware, in an implementation based on SmartFirmware; its image has 512 KiB. Open Firmware is a Forth system with a prompt, a tree that describes all devices, and a `boot` command that loads a file from a disk. That last ability removes the need for boot blocks: the AmigaOS boot program is a file, `amigaboot.of`.[^peg]

```mermaid
flowchart TD
    A(["Power on"]) --> B["Open Firmware: probe devices,<br/>build the device tree"]
    B --> C{"auto-boot? is true<br/>and no Esc key"}
    C -->|"no"| D["ok prompt: the user types<br/>boot hd:0 amigaboot.of"]
    C -->|"yes"| E["boot-command with<br/>boot-device and boot-file"]
    D --> F["Firmware reads amigaboot.of from<br/>a partition it understands"]
    E --> F
    F --> G["amigaboot.of: list of<br/>configurations, countdown"]
    G --> H["Kickstart files into memory"]
    H --> I["EXEC file: Kickstart/loader.of"]
    I --> J(["Kernel entry"])
```

The installation guide starts the disc with two commands and the installed system with one:

```sh
boot cd bootloader_prepare
boot cd amigaboot.of
boot hd:0 amigaboot.of bootdevice=DH0
```

`hd:0` is the first partition of the first hard disk, the one that holds `amigaboot.of`; partitions count from 0. The disk number is the trap: `hd` without a number is the first disk, `hd0:` is the second and `hd1:` the third. `bootdevice=` names the partition from which AmigaOS itself is to boot; replace `DH0` by the name of yours. The guide calls this argument essential when a start-up file of the firmware launches the system on a machine that also has MorphOS, "to avoid some problems" with the boot priority of the other system.

| Question | Answer on the Pegasos II |
|---|---|
| Where `amigaboot.of` lies | on a partition that the firmware can read. The guide creates a separate partition named `boot` for it, with FFS, 100 MB or more, and with "Automount" and "Bootable" switched off |
| What the firmware reads | not tested here, and no document of the maker was found. Two Linux installation guides of the time name FFS and ext2 or ext3 on a disk with an RDB; one of them adds SFS and an unofficial support for primary partitions of a PC partition table |
| Settings | Open Firmware variables in non-volatile memory (NVRAM), changed with `setenv` at the prompt |
| Scripts on the disc | `bootloader_prepare` creates `os4_commandline`, `boota_timeout` and `os4_bootdevice`. `bootloader_setup` sets `boot-device`, `boot-file` and `boot-command` for the hard disk |
| Unattended start | `auto-boot?` set to true runs `boot-command` unless a key is pressed within `auto-boot-timeout`, a time in milliseconds. The installation guide names Esc as the key |
| `EXEC` line | `Kickstart/loader.of` |
| Versions | `amigaboot.of` 53.3 of 2009 on the Final Edition disc, 53.21 of 2016 in FE Update 1; `loader.of` 53.5, later 54.2 and 54.3 |

The kernel for this machine contains `openfirmware.resource`. The SDK has an interface for it with functions to walk the device tree, read properties and call RTAS, the run-time services of the firmware. So here the kernel keeps the firmware's description of the hardware, which no other path in this article does to that extent.[^pegof]

The Pegasos II of this knowledge base ran in QEMU without the firmware ROM. A stand-in loader, BBoot, read the Kickstart from an archive and started `loader.of`; before that it added address properties to the nodes of the device tree. From there on the log is that of a real kernel. Everything in this section before `loader.of` therefore comes from the disc and from documents, not from a run. What BBoot hands to `loader.of`, and what it has to repair in the device tree first, is the only description of this hand-over that we found: [The Hand-Over, Machine by Machine](#the-hand-over-machine-by-machine).[^pegemu]

---

## AmigaOne X1000: CFE Starts the Same File

The X1000 has neither U-Boot nor Open Firmware. Its firmware is CFE, a firmware with a command prompt, a `boot` command for files and a menu built from variables. AmigaOS reuses what it had: the X1000 gets `amigaboot.of` and `loader.of`, the files of the Pegasos II family, and its kernel also contains `openfirmware.resource`. The vendor's guide speaks of "the OpenFirmware AmigaBoot menu". How a machine without Open Firmware presents itself to these programs is not documented; not tested here.[^x1000]

```mermaid
flowchart TD
    A(["Power on"]) --> B["CFE: board set-up,<br/>menu with the X1000 logo"]
    B -->|"key F"| C["CFE prompt"]
    B -->|"entry for AmigaOS"| D["MENU_0_COMMAND: boot with a file<br/>system option and ide0.0:amigaboot.of"]
    C --> D
    D --> E{"File found?"}
    E -->|"no"| X["Error message of CFE,<br/>back to the menu or prompt"]
    E -->|"yes"| F["amigaboot.of scans CD and disks<br/>for bootable partitions"]
    F --> G["Second menu: configurations<br/>from the Kicklayouts, countdown"]
    G --> H["Kickstart files into memory"]
    H --> I["loader.of"]
    I --> J(["Kernel entry"])
```

The menu entries are pairs of variables. The AmigaOS wiki shows these two, for a hard disk and for a CD:

```sh
MENU_0_COMMAND=setenv amigaboot_quiet Y ;boot -fs=amigafs ide0.0:amigaboot.of
MENU_1_COMMAND=setenv amigaboot_quiet Y ;boot -fs=iso atapi0.1:amigaboot.of
```

They show the main property of CFE: **it does not detect file systems**. The command must name the file system and the unit, and if either is wrong, the file is not found. The wiki lists ISO for discs and FFS2, ext2 or FAT for hard disks and CompactFlash cards as what CFE can read.

| Question | Answer on the X1000 |
|---|---|
| Which drives CFE can boot from | only those at the connectors labeled SATA 0 and SATA 2. Other drives work under AmigaOS and are invisible to the firmware. Which drive belongs where is told in two ways: the vendor's guide wants the optical drive at SATA 0 and the hard disk at SATA 2, while the wiki explains its menu commands, the ones above, by a hard disk at SATA 0. Firmware listings of two machines show one arrangement each, so both work, and the unit in the menu command must match the cabling: [AmigaOne X1000](../01_hardware/x1000/amigaone_x1000.md#sata-connectors-and-the-firmware) |
| What `amigaboot.of` searches | by the wiki, the SATA optical drive, the SATA disk and IDE devices for bootable partitions with FFS2 or SFS that hold a system, and it takes the Kickstart from the partition with the highest boot priority. The same page and the vendor's guide add a limit: only the first drive that has one is used |
| Where `amigaboot.of` lies | on an FFS partition that CFE can read. Usually this is a small partition of its own, not bootable and not mounted, which users call `BHD0`; the installer of FE Update 1 asks for the destination. Users also report a copy on the system partition; whether CFE can start that one when the partition uses SFS is disputed among them |
| Settings | CFE variables. `setenv -p` makes a variable permanent; without `-p` it lasts until the next reset. The `saveenv` of U-Boot is not used. Where CFE keeps the variables is not documented; the firmware flash and its parts are described in [AmigaOne X1000](../01_hardware/x1000/amigaone_x1000.md#what-is-on-the-board) |
| Keyboard | must be plugged directly into the USB port next to the audio connectors, or CFE does not see it. The vendor's guide calls it the bottom port; the wiki adds that a keyboard with a built-in hub does not work there |
| Serial port | header "RS232 #0" on the board; the second header carries no debug output. 115200 baud, 8 data bits, no parity, 1 stop bit. An AmigaOS developer states that CFE cannot change the speed |
| Kernel options | the CFE variable `os4_commandline`, which `amigaboot.of` reads and passes on. A user's list shows `DEBUGLEVEL=0 SERIAL`, and a beta tester calls that the default |
| DOS boot volume, second menu | by forum posts, `os4_bootdevice=auto` and `amigaboot_quiet=N` work as on the X5000 |
| `EXEC` line | no Kicklayout of this machine was examined. `loader.of` is our conclusion from the update archives, which bring this file for the X1000 |
| Without a hard disk | the vendor's guide warns that the AmigaOS boot program then refuses to start and the machine restarts endlessly |

How good are these sources? `setenv -p` and the role of `amigaboot.of` are in the AmigaOS wiki. The serial speed, the content of `os4_commandline` and `os4_bootdevice` come from forum posts of developers, beta testers and users, which agree with each other. The vendor's own CFE guide, which would settle them, was not available.[^x1000weak]

---

## AmigaOne X5000 and A1222: the Firmware Card

On the X5000 everything before the Kickstart sits on a microSD card inside the case, without partition table or file system: the reset configuration of the processor, U-Boot, its variables, the pictures of the menu, and amigaboot at byte 0x800000. The disc of the system calls the file `amigaboot.ub` and brings a tool, `UpdateAmigaBoot`, to write it. The hard disk needs no boot code. [Firmware and amigaboot](firmware_and_amigaboot.md) describes this path in full; here is the summary for comparison.[^x5000]

```mermaid
flowchart TD
    subgraph CARD["microSD card, raw blocks"]
        P["Reset configuration,<br/>U-Boot image"] --> U["U-Boot: DDR, PCI Express,<br/>SATA, USB"]
        U --> M["preboot: pictures, menu"]
        M -->|"boota"| AB["amigaboot,<br/>card byte 0x800000"]
    end
    subgraph DISK["Hard disk, any bootable partition"]
        KL["Kickstart/Kicklayout"] --> LD["Kickstart/loader"]
        LD --> KE(["Kernel entry"])
    end
    AB -->|"reads through U-Boot:<br/>RDB, FFS, SFS, NGFS, ISO 9660"| KL
```

| Question | Answer on the X5000 |
|---|---|
| Who finds the Kickstart? | amigaboot 53.21. It searches every disk that U-Boot has initialized and every partition on it |
| Driver of the disk | in U-Boot. amigaboot calls U-Boot through a table of functions, as the SLB does on the Sam |
| Settings | U-Boot variables in a block of 8 KiB on the card; `saveenv` in U-Boot, `NVSetVar` in AmigaOS |
| Menus | the graphical U-Boot menu, then the list of amigaboot unless `amigaboot_quiet` is set |
| Output before the kernel | serial port at 115200 baud; on the screen only if `amigaboot_quiet` is `N` |
| X5000/40 | the change log of FE Update 2 mentions a "new U-Boot format of the X5000/40" for `bootsd.resource` 54.9; no card of this model was examined |
| Versions by release | only the first disc brings an amigaboot, and no release brings a U-Boot: [Firmware, amigaboot and Loader by Release](firmware_and_amigaboot.md#firmware-amigaboot-and-loader-by-release) |
| Hand-over to loader and kernel | read register by register: [The Loader Contract](loader_contract.md) |

**The A1222 is outside what this knowledge base can describe.** There is no article about its board, no kernel file was available, no boot card was read, and no emulator runs it; the three paragraphs that follow are all there is, and a search in the other sections finds no more. The machine follows the X5000 in what is known, and little is known. Its U-Boot is on a microSD card on the board, it shows a boot menu in the colors and fonts of a Classic Amiga, and that menu leads to a system information page and to a command line with the prompt `A1222>`. The system has a tool, `SDBackup`, to save and restore the firmware on the card, and the loader 54.2 names the A1222 in its change log beside the X5000. All this comes from two blog posts of one owner and from the change log.[^a1222]

Three further statements have a single weak source each. The AmigaOS wiki says in one sentence that X1000, X5000 and A1222 all use amigaboot and that the later machines store it on the on-board card. Its table of U-Boot variables, with `boota` and `os4_commandline`, is headed as valid for the X5000 and A1222 too, but it is the table of the older boards. And the owner's blog says that the A1222 "only supports using NGFS on the boot partition, same as for the X5000". For the X5000 that is not a limit of the boot program: amigaboot 53.21 has code for FFS and SFS as well. So the sentence may describe what the installer sets up, and whether an A1222 starts from FFS or SFS was not tested here.

The place of amigaboot on the card, the values of the variables and the port on which the kernel speaks are not documented; not tested here. Neither is the `EXEC` line: that it names `Kickstart/loader` is our conclusion from the change log of loader 54.2. The kernel of the A1222 is not part of the updates of Hyperion, and none was available for this knowledge base.

---

## The Hand-Over, Machine by Machine

The sections above end where the boot program has the Kickstart files in memory. What it then passes to the `EXEC` file, and what that file passes to the kernel, was read in the code for the X5000 only. For the other machines this table says how far the knowledge goes, so that you need not search the board articles for it:[^handover]

| Machine | Boot program to `EXEC` file | `EXEC` file to kernel |
|---|---|---|
| X5000 | r3 = `AmigaOS4`, r4 = list of files, r5 = block with memory size and clocks, r6 = command line; all offsets known | `HAL_BootArea` and five registers; all offsets known: [The Loader Contract](loader_contract.md) |
| Pegasos II | by the stand-in BBoot: the same four registers and the same list, but r5 is the entry point of the Open Firmware client interface. The original `amigaboot.of` was not examined | not known |
| AmigaOne SE, XE, Micro-A1 | by BBoot: the same four registers, r5 = the board information structure of U-Boot. The original SLB was not examined | not known |
| Sam440ep, Sam460ex | not known. Only the step before it is public, the table of callbacks between U-Boot and the SLB | not known |
| X1000 | not known | not known |
| A1222 | not known | not known; no kernel was available |
| Classic | there is no `EXEC` program: `BootLoader` links the modules itself | registers and memory at the kernel entry: [Classic Amiga: Start and Memory](classic_start_and_memory.md) |

So the register scheme of the X5000 loader is at least a family trait: a program written to stand in for two older boot programs passes the same four arguments. The Pegasos II loader started its kernel with them in our run; for the AmigaOne we have only the word of BBoot's documentation. BBoot shows only what these loaders accept, not what the original boot programs pass, and nothing about the structures behind the kernel entry. Details and the source are in [The Loader Contract](loader_contract.md#on-other-machines).

On the Pegasos II the hand-over includes the device tree. BBoot adds an `assigned-addresses` property to every PCI node, assigns the base address registers where the emulator's firmware has not, cuts 64-bit base address registers down to 32 bits because the kernel of this machine cannot handle them, enables the USB functions of the board, and names the `/rtas` node. Which nodes and properties the kernel reads afterward, and whether it calls the firmware after the hand-over, was not examined.

---

## What the Kernel Does Differently

The kernel is built once per machine family, and its lowest layer, the hardware abstraction layer (HAL), is where the paths leave their last traces. All values come from emulated machines or from the kernel files; "n.e." means not examined.[^hal]

| | Classic A4000 | Pegasos II | Sam460ex | X5000 |
|---|---|---|---|---|
| Kernel version examined | 53.70 | 54.30 | 54.30 | 53.89 |
| Who calls the kernel | a reset vector written by `BootLoader` | `loader.of` | `loader` | `loader` |
| Kickstart code from | 0x08800000 | 0x01800000 | 0x01800000 | 0x01800000 |
| Constants and data from | 0x09000000 | 0x02000000 | 0x01F00000 | 0x02000000 |
| Kernel heap from | 0xC0000000 | 0xE0000000 | 0xF0000000 | 0xE0000000 |
| Learns about the board from | its load address and strings in the ROM | the device tree of the firmware | n.e. | a block of values from the loader; fixed addresses |
| Time base | measured against a CIA timer | 33.3 MHz | 1150 MHz | 25 MHz, from the bus clock that U-Boot reports |
| Kind of MMU | hash table, 32 bits | hash table, 32 bits | hash table searched by software | software TLB with a flat table |
| Pager | runs; pages went to Zorro memory and to disk | process runs, found no device | process runs, found no device | modules not started |
| Wait of `bootmenu` | 5 ticks | 100 ticks | 65 ticks | 5 ticks |
| Own resident modules | `cia.resource`, `trackdisk.device`, `scsi.device`, `cybppc.device` | `openfirmware.resource`, `peg2ide.device`, `ps2.resource` | `sam460sata.device`, `nvram.resource`, `fpga.resource` | `bootsd.resource`, `p5020sata.device` |

For the machines that were not run: the X1000 has a hash table MMU of the 64-bit kind and, from kernel 54.30 on, no paging; its kernel carries `openfirmware.resource` and a DMA resource of its own. The AmigaOne and Sam440 kernels have valid pager modules. The Sam kernels use a constant for the length of a time slice, so it should shrink with a faster processor. Details are in [MMU](../17_powerpc/mmu.md), [Virtual Memory and Pager](../03_exec/virtual_memory_pager.md) and [Kernel Cold Start](kernel_coldstart.md#on-other-machines).

One line of the X5000 log is easily misread. The debug kernel prints `Checking for OpenFirmware` during the cold start, on a machine that has none. The line names a test, not a result.

---

## The Same Setting on Each Machine

| You want to | Classic | AmigaOne, Sam | Pegasos II | X1000 | X5000 |
|---|---|---|---|---|---|
| pass kernel options | arguments of `BootLoader` | `os4_commandline` | `os4_commandline` | `os4_commandline` | `os4_commandline` |
| choose where the boot program comes from | boot priority, as the 3.x ROM sees it | `boot1` to `boot3` | `boot-device`, `boot-file` | unit and file system in the menu command | fixed: the card |
| choose the Kickstart configuration | done by `BootLoader`, by model | `boot_config` on the AmigaOne, or the U-Boot menu | list of `amigaboot.of` | list of `amigaboot.of` | `boot_config`, or the list |
| choose the DOS boot volume | boot priority | boot priority | `bootdevice=` argument, `os4_bootdevice` | boot priority, `os4_bootdevice` | `os4_bootdevice` |
| set the countdown of the list | – | `boota_timeout` | `boota_timeout` | not documented | `boota_timeout` |
| keep a change | edit the script | `saveenv` | `setenv` | `setenv -p` | `saveenv` |

The rows for Classic and the X5000 rest on files and disassembly, the others on the documents named in the sections above. On every machine the boot menu of AmigaOS itself, opened with both mouse buttons or the Help key, comes later and works the same; see [The DOS Boot](dos_boot.md#the-boot-menu-and-the-preferred-boot-device).[^settings]

---

## Example: Report the Machine and Its Firmware

A program cannot ask how it was booted, but it can ask on which machine it runs, and that decides the path. `GetMachineInfoTags()` of expansion.library returns the machine type. Two resources tell more where they exist: `biosversion.resource` holds the version string of the firmware, and `openfirmware.resource` exists where the kernel kept a device tree. Both are optional, so the program treats their absence as a normal answer.

```c
#include <exec/execbase.h>
#include <expansion/expansion.h>
#include <resources/biosversion.h>
#include <proto/exec.h>
#include <proto/expansion.h>

#include <stdio.h>

static CONST_STRPTR boot_path(uint32 type)
{
    switch (type) {
    case MACHINETYPE_BLIZZARDPPC:
    case MACHINETYPE_CYBERSTORMPPC: return "Kickstart 3.x ROM, C:BootLoader";
    case MACHINETYPE_AMIGAONE:
    case MACHINETYPE_SAM440:
    case MACHINETYPE_SAM460:        return "U-Boot, SLB in the RDB, Kickstart/loader";
    case MACHINETYPE_PEGASOS2:      return "Open Firmware, amigaboot.of, loader.of";
    case MACHINETYPE_X1000:         return "CFE, amigaboot.of, loader.of";
    case MACHINETYPE_X5000_20:
    case MACHINETYPE_X5000_40:      return "U-Boot and amigaboot on the card, Kickstart/loader";
    case MACHINETYPE_A1222:         return "U-Boot on a card; the rest was not examined";
    default:                        return "unknown machine";
    }
}

int main(void)
{
    struct ExecBase *eb = (struct ExecBase *)SysBase;
    uint32 type = MACHINETYPE_UNKNOWN;
    CONST_STRPTR name = NULL;

    struct Library *base = IExec->OpenLibrary("expansion.library", 53);
    if (base == NULL)
        return 20;

    struct ExpansionIFace *iexp = (struct ExpansionIFace *)
        IExec->GetInterface(base, "main", 1, NULL);
    if (iexp == NULL) {
        IExec->CloseLibrary(base);
        return 20;
    }

    iexp->GetMachineInfoTags(GMIT_Machine,       &type,
                             GMIT_MachineString, &name,
                             TAG_DONE);
    printf("kernel    exec %u.%u\n", eb->LibNode.lib_Version, eb->LibNode.lib_Revision);
    printf("machine   %lu, %s\n", type, name != NULL ? name : "no name");
    printf("boots by  %s\n", boot_path(type));

    /* A resource is not opened with a count: there is nothing to close. */
    struct BIOSVersionResource *bios = IExec->OpenResource(BIOSVER_NAME);
    if (bios != NULL)
        printf("firmware  %s (%lu.%lu.%lu)\n", bios->bvr_Version,
               bios->bvr_DecodedMajor, bios->bvr_DecodedMinor, bios->bvr_DecodedPLevel);
    else
        printf("firmware  no biosversion.resource on this system\n");

    printf("tree      %s\n", IExec->OpenResource("openfirmware.resource") != NULL
           ? "openfirmware.resource is present" : "no openfirmware.resource");

    IExec->DropInterface((struct Interface *)iexp);
    IExec->CloseLibrary(base);
    return 0;
}
```

The program compiles against SDK 54.25 and was not run. What to expect follows from other findings: type 9 and the name `AmigaOne X5000/20` on an X5000, types 2, 5 and 7 on the emulated Classic, Pegasos II and Sam460ex. `biosversion.resource` was found as a Kickstart file only for the AmigaOne and the Sam440, in 4.1 Update 3, so "no biosversion.resource" is the likely answer elsewhere. The table in `boot_path()` is this article in ten lines; it is knowledge about machines, not something the system reports.[^example]

---

## Where a Start Stops, by Machine

| Machine | Symptom | Likely stage and cause |
|---|---|---|
| Classic | screen stays in one color | a step of `BootLoader`; the color names it. The "MapROM" option of the board must be off |
| Classic | the 3.x Workbench appears | `BootLoader` was not reached: the script is not the one of AmigaOS 4, or the partition is not readable for the 68k |
| AmigaOne, Sam | `FLB: no SLB found in any of the designated boot sources` | no boot code on the disk, or `boot1` to `boot3` do not name its controller |
| AmigaOne, Sam | `Second level bootloader is too old` or `requires a newer BIOS version` | SLB and U-Boot do not fit; update the one that the message names |
| AmigaOne, Sam | `No configuration file found in any partitions` | the SLB runs but finds no Kicklayout: no partition is marked bootable, or the file is missing |
| Pegasos II | the `ok` prompt appears | no automatic start is set up; type the `boot` command or run `bootloader_setup` |
| Pegasos II | AmigaOS loads a Kickstart and then boots another system partition | the `bootdevice=` argument is missing |
| X1000 | `Failed to load amigaboot.of: Insufficient memory` | by the wiki, CFE prints this when it finds no optical drive. A wrong unit or file system in the menu command also ends with the file not being loaded; the text for that case is not documented |
| X1000 | no reaction to the keyboard in the menu | keyboard not at the USB port next to the audio connectors, or connected through a hub |
| X1000 | endless restart | no hard disk attached |
| X5000 | AmigaOS is not offered any more | the variables on the card were overwritten |
| all | Kickstart loads, then silence | the kernel runs but `serial` is missing in its options; or a module list without a disk driver |

The messages of the Sam are quoted from the U-Boot source, the others from the documents of each section. From the kernel banner on, use the list of milestones in the [Boot Overview](boot_overview.md#how-far-did-it-get-reading-the-serial-log); it is valid for all machines.[^fail]

---

## Best Practices

1. Find out which of the five paths your machine uses before you follow any boot advice from a forum.
2. Write down the firmware variables and their values before you change one, on every machine with firmware.
3. On AmigaOne and Sam, install the SLB whenever you partition a disk that is to boot.
4. On Pegasos II and X1000, check after an update that the new `amigaboot.of` reached the boot partition.
5. On X5000 and A1222, keep a tested copy of the firmware card.
6. Attach the boot disk to a controller that the first stage can read: the 68k on Classic, a named source in U-Boot, SATA 0 and SATA 2 on the X1000.
7. Capture the serial port from power-on where the firmware uses it, and note the background color where it does not.

---

## Pitfalls

### 1. The Borrowed Command

You read how to change a variable on an X5000 and type it into an X1000:

```sh
setenv os4_commandline serial debuglevel=1
saveenv
```

The first line works until the next reset, and the second is the U-Boot way to store variables. CFE stores a variable only with the option `-p`:

```sh
setenv -p os4_commandline "serial debuglevel=1"
```

The variable `os4_commandline` has the same name on the machines with firmware, which hides that the firmware around it differs. On the Pegasos II the same change is made at the Open Firmware prompt, and on Classic by editing the line with `BootLoader` in the Startup-Sequence.

### 2. The Disk Without Boot Code

You partition a new disk on a Sam460, copy the system, mark the partition bootable, and U-Boot answers `no SLB found`. Bootable partitions are not enough on the AmigaOne and Sam boards: the first stage looks for `BOOT` blocks, and only Media Toolbox writes them, from `L:slb_v2`. The opposite mistake exists too. An X5000 disk needs no boot code, and installing one there has no effect on the start.

### 3. The Loader That Was Not Updated

On a Pegasos II or an X1000, `amigaboot.of` is read from a small partition of its own, not from the system partition. An update that copies the new file to the system partition leaves the machine starting with the old one, without any message. The installer of FE Update 1 asks for the destination on an extra page; after a manual update, compare the versions of both files with the `Version` command.

### 4. The Controller That Only AmigaOS Knows

A disk works perfectly under Workbench and the machine cannot start from it. The first stage has its own, much shorter list of controllers:

| Machine | The first stage reads |
|---|---|
| Classic | what AmigaOS 3.x reaches on the 68k: no PCI controllers |
| AmigaOne, Sam | the sources that U-Boot has a name for |
| X1000 | the connectors SATA 0 and SATA 2 |
| X5000 | the controllers with a driver in U-Boot |

See [Three Places for a Disk Driver](boot_overview.md#three-places-for-a-disk-driver).

### 5. The Boot Path of an Emulator

AmigaOS 4 in QEMU often starts in a way that no real machine uses. The emulated Pegasos II and AmigaOne can run a stand-in loader instead of the firmware and `amigaboot.of`, the emulated Sam460ex has a U-Boot built for the emulator, and the X5000 model used for this knowledge base jumps straight to the loader ([The Direct Boot of the Emulator](loader_contract.md#the-direct-boot-of-the-emulator)). What you learn there about firmware variables, menus and boot blocks is about the emulator. What you learn from the kernel banner on is about AmigaOS.

---

## Compared with Other Systems

The same boards start other systems, and those show which part of the path belongs to the board and which to AmigaOS:[^others]

| Board | AmigaOS 4 | Linux on the same firmware |
|---|---|---|
| AmigaOne | `boot_method=boota`: SLB from the boot blocks | `boot_method=diskboot`: an image from a partition, directly |
| Pegasos II | `boot hd:0 amigaboot.of` | `boot cd install/pegasos`: the kernel as a file, no intermediate program |
| X1000 | `boot -fs=amigafs ide0.0:amigaboot.of` | `boot -elf -noints -z -fatfs cf0:zImage-4.20` |
| X5000 | `boota`: amigaboot from the card | a kernel image and a device tree file, read with `fatload` from a partition of a memory card in one user's variables |

Linux needs no second stage because its kernel is one file that the firmware can load. AmigaOS needs one because its Kickstart is a list of about fifty files on an Amiga file system. MorphOS has a boot program of its own on the card of the X5000, and AROS is not covered here.

If you know the boot of a PC, these comparisons help:

| AmigaOS 4 | Nearest equivalent | Where the comparison ends |
|---|---|---|
| SLB in `BOOT` blocks beside the RDB | the core image of GRUB in the gap behind the master boot record | the SLB is found by a block signature and a chain, not at a fixed sector |
| `amigaboot.of` on a boot partition | a boot loader file on the EFI system partition | the firmware has no list of boot entries for it; a variable or a menu command names the file |
| amigaboot at a fixed byte of the card | U-Boot on the SD card of many ARM boards, at a sector fixed by the processor | the same idea; on the X5000 the operating system's own loader lies there too |
| `BootLoader` on Classic | `kexec` or `loadlin`: a running system starts another kernel | the processor changes as well |

AmigaOS 3.x needed none of this, because its Kickstart was in ROM. See the [Boot Overview](boot_overview.md#compared-with-amigaos-3x-and-other-systems).

---

## FAQ

**Can I move a boot disk from one machine to another?** Not without changes. The kernel is a different file, the list of Kickstart modules differs, and so does the boot code: a disk from an X5000 has none for a Sam, and file systems that are Kickstart modules on one disc are missing on another. See [Final Edition and Update 1](../16_updates/final_edition_and_update1.md).

**Does my disk need the "AmigaOne boot code" that Media Toolbox offers?** Only on the AmigaOne SE, XE, Micro-A1, Sam440 and Sam460. An AmigaOS developer states that no other platform used the SLB.[^slbonly]

**Which machines can start AmigaOS from a USB stick?** The Sam boards, documented by ACube: the stick needs the SLB, and "USB HD" must be a boot source in the U-Boot menu. For the others no reliable statement was found.

**Can AmigaOS be started over the network?** The U-Boot source for the Sam460ex has a network source that loads the SLB by TFTP, and its own comment calls it broken. Not tested here.

**Why does the X1000 use files with `.of` in the name?** It shares the boot program and the loader with the Pegasos II. How CFE serves them is not documented.

**Where do I see the first messages?** See the last row of [the matrix](#the-matrix). On Classic there is no text before the kernel, only colors.

---

## What Is Not Known

- **A1222**: the boot program beyond one sentence of the wiki, its place on the card, the values of the variables, the file systems it accepts, the `EXEC` line, the serial port, the hand-over, and the kernel as a whole. No other article of this base has more.
- **AmigaOne SE, XE, Micro-A1**: the firmware as shipped. Its source is lost, and no machine or image was examined; the variables come from the AmigaOS wiki and a user guide.
- **X1000**: the interface between CFE and `amigaboot.of`, the place where CFE keeps its variables, and the vendor's CFE guide.
- **Pegasos II**: the file systems that the firmware reads, beyond what two Linux guides say, and whether `amigaboot.of` uses the firmware for all disk access.
- **Hand-over on the machines with `loader.of` and on AmigaOne and Sam**: registers and structures were read for the X5000 only. What a stand-in loader shows for the Pegasos II and the AmigaOne is in [The Hand-Over, Machine by Machine](#the-hand-over-machine-by-machine); what any of these loaders passes to its kernel is not known.
- **Firmware versions by release**: no AmigaOS package contains a firmware, so the versions on real machines are known only for the one X5000 card that was read: [Firmware, amigaboot and Loader by Release](firmware_and_amigaboot.md#firmware-amigaboot-and-loader-by-release).
- **Sam440ep**: nothing was examined beyond the news of its firmware update and the kernel files.
- **Real hardware**: no statement in this article was checked on a physical machine.

---

## References

- This knowledge base: [Firmware and amigaboot](firmware_and_amigaboot.md), [Classic Amiga: Start and Memory](classic_start_and_memory.md), [Kernel Cold Start](kernel_coldstart.md), [Final Edition and Update 1](../16_updates/final_edition_and_update1.md), [Final Edition Update 3](../16_updates/update3.md)
- Logs of the emulated Classic A4000 (exec 53.70), Pegasos II and Sam460ex (exec 54.30) and X5000 (exec 53.89)
- SDK 54.25: `devices/hardblocks.h`, `expansion/expansion.h`, `resources/biosversion.h`, `interfaces/openfirmware.h`
- [U-Boot for the emulated Sam460ex, QEMU project](https://github.com/qemu/u-boot-sam460ex): `board/ACube/common/cmd_boota.c`, `sys_dep.h`, `sys_dep.c`, `include/configs/Sam460ex.h`
- [U-Boot 2008.10, `board/MAI/AmigaOneG3SE/cmd_boota.c`](https://github.com/u-boot/u-boot/blob/v2008.10/board/MAI/AmigaOneG3SE/cmd_boota.c)
- [QEMU: AmigaNG boards](https://www.qemu.org/docs/master/system/ppc/amigang.html)
- AmigaOS wiki: [BIOS](https://wiki.amigaos.net/wiki/UserDoc:BIOS), [AmigaOne X1000](https://wiki.amigaos.net/wiki/AmigaOne_X1000)
- A-EON Technology: [AmigaONE X1000 Quick Start Guide](https://intuitionbase.com/sites/default/files/2024-08/x1000_quickstartguide.pdf)
- ACube Systems: [How to make an AmigaOS 4 bootable USB key or SD card for Sam4x0](https://intuitionbase.com/sites/default/files/2024-08/Make_Bootable_USB-SD_QuickGuide_v.1.0.pdf)
- [Installation of AmigaOS 4.1 on the Pegasos II, English version](https://intuitionbase.com/sites/default/files/2024-08/Installation_AmigaOS_4.1_Pegasos2_English.pdf)
- CodeGen: SmartFirmware User Manual, [copy on the MorphOS 3.17 disc](https://archive.org/download/morphos-3.17/morphos-3.17.iso/Docs%2FSFUserManual.pdf)
- Intuition Base: [U-Boot on the AmigaOne](https://intuitionbase.com/book/amigaone-hardware/page/u-boot), [Using the boot configurations](https://intuitionbase.com/articles/using-boot-configurations)

## See Also

- [Boot Overview](boot_overview.md): the chain and its terms, on the X5000
- [Firmware and amigaboot](firmware_and_amigaboot.md): U-Boot, the card and amigaboot of the X5000 in depth
- [Kicklayout and Loader](kicklayout_and_loader.md): what happens to the files once they are in memory
- [The Loader Contract](loader_contract.md): registers and structures of the hand-overs, on the X5000 and as far as known elsewhere
- [Kernel Cold Start](kernel_coldstart.md): the common part, with the addresses of four machines
- [The DOS Boot](dos_boot.md): boot nodes, the boot menu of AmigaOS, `strap`
- [Classic Amiga: Start and Memory](classic_start_and_memory.md): the hand-over from the 68k
- [Classic and Native](../00_overview/classic_and_native.md): both kinds of machine, subsystem by subsystem
- [Hardware Platforms](../00_overview/hardware_platforms.md): the machines, their processors and dates

[^same]: The milestones were compared in the logs of the emulated X5000 (exec 53.89), Classic A4000 (53.70), Pegasos II and Sam460ex (54.30); see [Boot Overview](boot_overview.md#on-other-machines). Which files are common follows from the comparison of the discs in [Final Edition and Update 1](../16_updates/final_edition_and_update1.md#the-three-discs-of-2014-are-not-the-same). For the machines that were not run, the common start is our conclusion from the fact that all kernels of a release carry one version and date.
[^matrix]: Each column is documented in the section about its machine. The 512 KiB of the AmigaOne and Pegasos II firmware are the sizes of the images that the [QEMU documentation](https://www.qemu.org/docs/master/system/ppc/amigang.html) tells users to extract.
[^generations]: SLB: the V50 note in `devices/hardblocks.h`; `slb_v2` 1.19 of 26 November 2008 on the Final Edition disc for the Sam460ex. `BootLoader` 52.4 came with AmigaOS 4.0 for Classic, released on 30 November 2007 ([Kernel and DOS History](../16_updates/kernel_dos_history.md), [Hardware Platforms](../00_overview/hardware_platforms.md#classic-amigas-with-powerpc-cards)). `amigaboot.of` 53.3 is dated 12 January 2009, and the X1000 reached customers in 2012. `amigaboot.ub` 53.21 on the X5000 disc is dated 13 June 2016. That the SLB was used on the AmigaOne and Sam boards only is the statement cited in the FAQ.
[^classic]: All of it from [Classic Amiga: Start and Memory](classic_start_and_memory.md), which rests on the disassembly of `BootLoader` 53.2 and of the Classic kernels, on `BootLoader.doc`, and on an emulated Amiga 4000 with CyberStormPPC. The `EXEC` line and the four Kicklayouts are those of the Final Edition disc for Classic.
[^a1]: Outline, menus, keys, the serial format and the partitions that the SLB reads: Intuition Base, [U-Boot](https://intuitionbase.com/book/amigaone-hardware/page/u-boot), a user guide for U-Boot 1.1.1 of 2004. `EXEC` line: [Using the boot configurations](https://intuitionbase.com/articles/using-boot-configurations), also of 2004. Neither says where on the disk the SLB lies; that it is loaded from the RDB says a [blog post about the boot process](https://amigablogs.net/node/937), a user's description, and it fits the header. Firmware image and lost source: [QEMU documentation](https://www.qemu.org/docs/master/system/ppc/amigang.html). The RDB field and the quotation: `devices/hardblocks.h`. `L:slb_v2`: guide of ACube for the Sam boards, see the next section; for the AmigaOne the file name is our conclusion from the common scheme. In the [Hyperion forum](https://forum.hyperion-entertainment.com/viewtopic.php?p=42153) users say that Media Toolbox asks for it as "AmigaOne boot code", confirmed there for the Sam boards.
[^a1vars]: [AmigaOS wiki, BIOS](https://wiki.amigaos.net/wiki/UserDoc:BIOS), one table for the U-Boot machines that does not always say which board a line belongs to. It gives 9600 as the default of `baudrate` and names `a1ide.device` as the reader of `a1ide_conf`; a [blog post about the boot process](https://amigablogs.net/node/937), a user's description, says that `boota` needs these variables too. That the menu writes `menuboot_cmd`: the user guide of Intuition Base.
[^a1early]: [`cmd_boota.c` in U-Boot 2008.10](https://github.com/u-boot/u-boot/blob/v2008.10/board/MAI/AmigaOneG3SE/cmd_boota.c) and `get_bootcode()` in `disk/part_amiga.c`, which has the limit of 16 blocks; the tag `U-Boot-1_1_1` has the same code. The date is the entry "Patch by Thomas Frieden, 13 Nov 2002: Add code for AmigaOne board" in `CHANGELOG-before-U-Boot-1.1.5`. That the shipped firmware differs is our conclusion from the variables and menus that this file does not know.
[^samsrc]: [U-Boot for the emulated Sam460ex](https://github.com/qemu/u-boot-sam460ex), state of July 2018; its README names the origin and warns against using it on a real board. The QEMU project's newer copy at GitLab is based on a later version of ACube and was not compared. Steps and messages: `board/ACube/common/cmd_boota.c` and `cmd_boota.h`. Callback table: `sys_dep.h`. Source names: `sys_dep.c`. Defaults, serial speed and the place of the variables: `include/configs/Sam460ex.h`. Sam440ep: [news of 22 February 2011](https://amiga-news.de/en/news/AN-2011-02-00047-EN.html), which mentions the output of the SLB.
[^samuse]: ACube Systems, [How to make an AmigaOS 4 bootable USB key or SD card for Sam4x0](https://intuitionbase.com/sites/default/files/2024-08/Make_Bootable_USB-SD_QuickGuide_v.1.0.pdf). Version of `slb_v2`: file on the Final Edition disc for the Sam460ex. `EXEC` line: [Kicklayout and Loader](kicklayout_and_loader.md#the-file-on-other-machines). The other two properties are our conclusions from the source.
[^samlog]: Serial log of the emulated Sam460ex with the debug kernel 54.30. The U-Boot of that run reports "bad CRC, using default environment", so no saved variable took part.
[^peg]: Firmware: [QEMU documentation](https://www.qemu.org/docs/master/system/ppc/amigang.html). Commands, disk and partition numbers, the `boot` partition and the remark about MorphOS: [installation guide for the Pegasos II](https://intuitionbase.com/sites/default/files/2024-08/Installation_AmigaOS_4.1_Pegasos2_English.pdf), a translated user guide; it writes `DHY` where the example here has `DH0`, and it does not describe the scripts. Variables and the order of the firmware start: SmartFirmware User Manual. Scripts, versions and the `EXEC` line: files of the Final Edition disc and of the updates, see [Final Edition and Update 1](../16_updates/final_edition_and_update1.md#the-pegasos-ii-disc) and [Kernel and DOS History](../16_updates/kernel_dos_history.md). File systems: [Gentoo handbook for PowerPC, 2008](https://web.archive.org/web/20081002114847/http://www.gentoo.org/doc/en/handbook/hb-install-ppc-disk.xml), "ext2, ext3 or affs1", and [openSUSE, Pegasos quick start](https://web.archive.org/web/20090226192803/http://en.opensuse.org/PegasosQuickStart), which adds SFS and the PC partition table; neither was checked against the firmware.
[^pegof]: `interfaces/openfirmware.h` of the SDK. That the resource is part of the kernels for the Pegasos II and the X1000: [Kernel and DOS History](../16_updates/kernel_dos_history.md#built-in-resources). What the kernel reads from the tree was not examined.
[^pegemu]: Serial log of the emulated Pegasos II: the stand-in, [BBoot](https://codeberg.org/qmiga/bboot) 0.8, prints `Parsing Kicklayout`, `Loading loader.of`, 55 more lines of this kind and `Starting exec`, and before that `Added assigned-addresses` for each PCI node.
[^x1000]: Firmware and menu: A-EON Technology, [AmigaONE X1000 Quick Start Guide](https://intuitionbase.com/sites/default/files/2024-08/x1000_quickstartguide.pdf), also for the quotation, its order of the connectors, the keyboard, the serial header and the warning about a missing hard disk. Menu commands, file systems of CFE and the search of `amigaboot.of`: [AmigaOS wiki, AmigaOne X1000](https://wiki.amigaos.net/wiki/AmigaOne_X1000); the wiki writes the option for discs once as `-fs=iso` and once as `-fs=isofs`. Files: `amigaboot.of` 53.21 "for the Pegasos II and the X1000" and the extra installer page in [Final Edition and Update 1](../16_updates/final_edition_and_update1.md#only-in-the-archive), `loader.of` in [Final Edition Update 3](../16_updates/update3.md#other-machines). The partition `BHD0`: [Epsilon's World, May 2015](https://www.epsilonsworld.com/search/label/u-boot), a remark in a post about another machine, and the forum thread named in the next footnote.
[^x1000weak]: `setenv -p` and `amigaboot.of` as the reader of `os4_commandline`: [AmigaOS wiki, Advanced Serial Debugging Guide](https://wiki.amigaos.net/wiki/Advanced_Serial_Debugging_Guide). Hyperion forum: [`setenv -p` instead of `saveenv`](https://forum.hyperion-entertainment.com/viewtopic.php?p=16608), [serial settings, the two headers and a hand-typed list of variables](https://forum-quelle.hyperion-entertainment.com/viewtopic.php?p=19115), [the default of `os4_commandline`](https://forum.hyperion-entertainment.com/viewtopic.php?p=28673), [`os4_bootdevice`](https://forum.hyperion-entertainment.com/viewtopic.php?p=31526), [where users keep `amigaboot.of`](https://forum.hyperion-entertainment.com/viewtopic.php?p=39897). The quick start guide refers to a "Firmware and Booting Guide" on the disc, and the wiki to `SYS:Documentation/X1000_CFE.pdf`.
[^x5000]: [Firmware and amigaboot](firmware_and_amigaboot.md), from the dump of one card of 2016 and the disassembly of U-Boot 2014.04 and amigaboot 53.21; places on the card and serial speed also in the board manual, tables 15 and 16. File names on the disc: [Final Edition and Update 1](../16_updates/final_edition_and_update1.md#only-on-the-x5000-disc). X5000/40: [Update 2 Changes](../00_overview/update2_changes.md).
[^a1222]: Card, menu and prompt: [Epsilon's World, January 2016](https://www.epsilonsworld.com/search/label/u-boot), about a board for beta testers. Backup tool and the remark about NGFS: [Epsilon's World, March 2024](https://www.epsilonsworld.com/2024/03/looking-at-new-amigaone-a1222-part-1.html). amigaboot on the card: [AmigaOS wiki, How AmigaOS Works](https://wiki.amigaos.net/wiki/UserDoc:How_AmigaOS_Works), which calls the card a "CF card". Variables: [AmigaOS wiki, BIOS](https://wiki.amigaos.net/wiki/UserDoc:BIOS). File systems of amigaboot 53.21: [Firmware and amigaboot](firmware_and_amigaboot.md). Loader 54.2: change log of FE Update 2, see [Kernel and DOS History](../16_updates/kernel_dos_history.md). Missing kernel: [Final Edition Update 3](../16_updates/update3.md#other-machines).
[^handover]: X5000: disassembly of amigaboot 53.21, loader 53.8 and kernel 53.89, see [The Loader Contract](loader_contract.md). Pegasos II and AmigaOne: source of [BBoot](https://codeberg.org/qmiga/bboot) (`bboot.c`, `brd_pegasos2.c`, `brd_amigaone.c`), state of December 2026; this base ran the Pegasos II kernel 54.30 behind BBoot 0.8 and did not run the AmigaOne. Sam: the callback table in `sys_dep.h` of the U-Boot source named above.
[^hal]: Addresses, time base and heap: [Kernel Cold Start](kernel_coldstart.md#on-other-machines). Classic: [Classic Amiga: Start and Memory](classic_start_and_memory.md). Wait of `bootmenu`: [The DOS Boot](dos_boot.md). Resident modules: [Resident Modules](resident_modules.md) and the logs. MMU: [MMU](../17_powerpc/mmu.md#three-kinds-of-mmu). Pager: [Virtual Memory and Pager](../03_exec/virtual_memory_pager.md#paging). Time slice: [Tasks and Scheduling](../03_exec/tasks_and_scheduling.md). That the time base of the P5020 runs at 1/32 of the platform clock: P5020 manual, section 28.3.16. That the Pegasos II kernel takes its knowledge from the device tree is our conclusion from the resource and from the properties that the stand-in loader had to add; the Sam460ex log prints a bus clock of 230 MHz without naming its origin.
[^settings]: Classic: [Classic and Native](../00_overview/classic_and_native.md#boot). X5000: [Firmware and amigaboot](firmware_and_amigaboot.md#firmware-variables). AmigaOne: [AmigaOS wiki, BIOS](https://wiki.amigaos.net/wiki/UserDoc:BIOS). Sam: defaults in the U-Boot source. Pegasos II: scripts of the disc and the installation guide; that Open Firmware stores a variable at once is the description of `setenv` in the SmartFirmware User Manual. X1000: wiki and forum posts as above.
[^example]: Machine types: `expansion/expansion.h`; the values seen are listed in [Hardware Platforms](../00_overview/hardware_platforms.md#the-machines). `biosversion.resource.kmod` 53.3 of 11 May 2011 is among the files of 4.1 Update 3 for the AmigaOne and the Sam440; the comment in `resources/biosversion.h` gives "U-Boot 1.1.4" as an example of the string. The list of resources of the emulated X5000 contains neither resource.
[^fail]: Messages of `boota` and the error codes of the SLB: `cmd_boota.c` and `slb/sbl_errcodes.h` in the U-Boot source for the Sam460ex; that the AmigaOne prints the same texts is not confirmed. Classic: [Classic Amiga: Start and Memory](classic_start_and_memory.md). X1000: wiki and quick start guide. X5000: [Firmware and amigaboot](firmware_and_amigaboot.md#pitfalls).
[^others]: AmigaOne: [AmigaOS wiki, BIOS](https://wiki.amigaos.net/wiki/UserDoc:BIOS). Pegasos II: [QEMU documentation](https://www.qemu.org/docs/master/system/ppc/amigang.html). X1000: a [guide for a Linux distribution](https://forum.hyperion-entertainment.com/viewtopic.php?p=47123) in the Hyperion forum. X5000: variables of a user's machine in the [Hyperion forum](https://forum-quelle.hyperion-entertainment.com/viewtopic.php?p=40202), and the card layout in [Firmware and amigaboot](firmware_and_amigaboot.md#internals-layout-of-the-boot-card). PC: [GRUB manual](https://web.archive.org/web/2023/https://www.gnu.org/software/grub/manual/grub/grub.html), section "BIOS installation", and [the EFI stub of Linux](https://docs.kernel.org/admin-guide/efi-stub.html). ARM boards: [U-Boot on Allwinner boards](https://docs.u-boot.org/en/latest/board/allwinner/sunxi.html), where the processor reads sector 16 of the card. `kexec`: [kexec(8)](https://man7.org/linux/man-pages/man8/kexec.8.html).
[^slbonly]: [Hyperion forum](https://forum.hyperion-entertainment.com/viewtopic.php?p=42153): "the SLB was only used on the SEs, XEs, µA1, Sam 440s and 460s. No other platform used it".
