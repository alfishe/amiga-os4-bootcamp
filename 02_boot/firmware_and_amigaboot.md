[← Home](../README.md) · [Boot Sequence](README.md)

# Firmware and amigaboot — Boot Card, U-Boot Variables, Choice of the Kickstart

<!-- type: concept -->

> **Applies to**: AmigaOne X5000 (U-Boot 2014.04 of 17 October 2016, amigaboot 53.21); other AmigaOne boards use different firmware

## Overview

Firmware is the software that belongs to a board and runs before any operating system. On the AmigaOne X5000 it is **U-Boot**, an open-source boot loader that is common on embedded boards. U-Boot makes the memory and the disks work and then starts **amigaboot**, a small program whose only task is to find AmigaOS on a disk and load its core files, the Kickstart. This article explains what both programs do, how to change their settings, and what to do if AmigaOS is no longer offered at start.

An Amiga of the 3.x time needed nothing like this, because its Kickstart was in ROM together with the code to reach a disk. The X5000 has no ROM with AmigaOS in it, its DDR memory must be trained before anybody can use it, and its disks sit behind controllers that need drivers. U-Boot does all of that and was available as source for this processor family. The price is a second operating environment underneath AmigaOS, with its own variables, its own console and its own ways to fail.

Both programs are on a microSD card inside the case, together with the settings. U-Boot itself knows nothing about AmigaOS: it carries the generic defaults of the chip vendor and would try to boot a Linux kernel over the network. **The AmigaOS boot is not coded into U-Boot, it is configured there**, in eight kilobytes of text on that card. One variable loads the menu pictures, shows them and starts the menu, and the menu runs a command called `boota`, which loads amigaboot. Overwrite the block of variables, and the machine stops offering AmigaOS at all, although the disk, U-Boot and amigaboot are intact.[^card]

The [Boot Overview](boot_overview.md) shows where these two programs stand in the whole start. What happens to the files that amigaboot has loaded is described in [Kicklayout and Loader](kicklayout_and_loader.md).

---

## From Reset to amigaboot

The flowchart follows the board from power-on to the call of amigaboot; the numbered steps below explain its boxes:

```mermaid
flowchart TD
    A["Power-on: the pre-boot<br/>loader reads the card:<br/>configuration word,<br/>register writes"] --> C["1 MiB of platform cache<br/>becomes SRAM, U-Boot copied in"]
    C --> D["U-Boot: DDR training,<br/>moves itself to the<br/>top of RAM"]
    D --> E{"Environment<br/>CRC valid?"}
    E -->|"no"| F["Built-in defaults:<br/>no menu, network boot<br/>of a Linux kernel"]
    E -->|"yes"| P["Address windows,<br/>PCI Express, graphics<br/>card, console"]
    P --> G["preboot: pictures to<br/>RAM, first picture,<br/>amigabootmenu"]
    G --> M["Menu, first call: USB,<br/>USB keyboard, SATA,<br/>then the animation"]
    M -->|"no key"| H["entry named by<br/>amigabootmenu_default"]
    M -->|"key"| I["user selects an entry;<br/>another system is saved<br/>as the default"]
    H --> R{"Which entry?"}
    I --> R
    R -->|"0: AmigaOS"| K["boota: amigaboot<br/>at 0x200000"]
    R -->|"1: MorphOS,<br/>2: Linux"| L["other systems"]
```

1. **Pre-boot loader (PBL).** This part of the processor reads a fixed place on the card. It applies the reset configuration word (clock ratios, serial lanes) and a list of register writes. No DDR memory works yet, so the writes turn 1 MiB of the platform cache into static RAM, and U-Boot is copied there. If the card gives no valid data, because it is missing, empty or damaged, the chip stops its reset here and waits for the next one: no processor core has run, and there is no U-Boot line on the serial port.[^pbl]
2. **U-Boot, part 1.** This step has two halves. First U-Boot reads the memory modules' descriptions over I²C, trains the DDR controller and moves itself to the top of RAM. Then it sets the local access windows (the address ranges of the chip's buses) and the fixed entries of the MMU, enumerates PCI Express and assigns the addresses of all cards. Between the two halves it reads the environment from the card, so the decision about its checksum falls before the first PCI Express card is seen. With the built-in defaults the same set-up follows, but no `preboot` and therefore no menu. What this step leaves in the MMU is listed in [The Map at Boot](../01_hardware/x5000/address_map.md#the-map-at-boot-what-u-boot-hands-over), what it leaves in the devices in [What the Firmware Leaves Behind](../14_driver_development/machine_x5000.md#what-the-firmware-leaves-behind).
3. **U-Boot, part 2.** The main loop runs the variable `preboot`. On the dumped card its value is `run loadbmps;bmp d 0x20000000;ami`. U-Boot accepts unique command prefixes, so `ami` means `amigabootmenu`. At its first call the menu starts USB, the USB keyboard and the SATA ports, and then plays the animation.
4. **Menu.** Without a key press, the menu runs its default entry after the animation. If you select another system, the menu writes the number back to the card, so **choosing Linux once makes Linux the default**.
5. **boota.** It loads amigaboot, copies its sections to 0x200000 and calls it with register r3 pointing to a small block: memory base, memory size, bus clock, CPU clock, and T, the top of the RAM that a loader may use. The offsets are in [The Loader Contract](loader_contract.md#u-boot-to-amigaboot).

AmigaOS lives with the result of step 2. The kernel and the drivers never program the address windows, the bus numbers or the base address registers themselves. A card that U-Boot does not enumerate does not exist for AmigaOS. [What the System Needs](what_the_system_needs.md) lists block by block what the later stages expect to find.

### What U-Boot and amigaboot Print

On the serial port, and on the screen if `amigaboot_quiet` is `N`, each program can be told by its lines. These are the ones to look for in a log, in the order of a good start:[^printed]

| Line | Printed by | Meaning |
|---|---|---|
| `U-Boot 2014.04 (Oct 17 2016 - 08:22:22)` | U-Boot | first line after reset; `CPU:`, `Core:`, `Board: CYRUS` and the clock table follow |
| `X5000> ` | U-Boot | its prompt: the menu was left, or `preboot` is missing |
| `## Starting application at 0x00200000 ...` | U-Boot, `boota` | the **last line of U-Boot**: amigaboot is called |
| `AmigaOS 4.x U-Boot Bootloader V53.21` | amigaboot | its banner, in red; not printed with `amigaboot_quiet` |
| `Please choose a configuration to boot:` | amigaboot | its menu; not printed with `amigaboot_quiet` |
| `Loading loader [...] 0 %`, then one line per file | amigaboot | the Kickstart files are read through U-Boot |
| `Loading finished [####] 100 %` | amigaboot | all files are in memory |
| `About to call loader entry at 0x...` | amigaboot | the **last line of amigaboot** |
| nothing | loader | a loader that works prints no line; its [error messages](kicklayout_and_loader.md#loader-messages) start with `Loader:` |
| `[ColdStart] ExecSG` | kernel | only with `serial` in `os4_commandline` |

Two lines mark a failed start. `No bootable devices found. Press any key to return to the firmware.` comes from amigaboot when no disk that U-Boot knows has a Kicklayout; the key resets the board. `boota: MMC init failed` comes from U-Boot when it cannot read the card.

---

## Firmware Variables

The environment is a list of `name=value` strings, read by U-Boot, amigaboot and AmigaOS alike.[^variables] The board manual of 2014 describes an older set for the start of AmigaOS, with `aosautoboot` and `bootmenu_0` to `bootmenu_4`; the card of 2016 has none of these.

| Variable | Read by | Meaning |
|---|---|---|
| `os4_commandline` | amigaboot, passed to the kernel | kernel options, at most 200 characters in amigaboot 53.21 |
| `os4_bootdevice` | amigaboot | `auto` = boot DOS from the partition that supplied the Kickstart; or a device name such as `DH1` |
| `boot_config` | amigaboot | default configuration |
| `bootable_only` | amigaboot | `Y`, `y` or `1`: ignore partitions without the bootable flag |
| `amigaboot_quiet` | U-Boot menu, amigaboot | `Y`, `y` or `1`: amigaboot prints no banner and no menu |
| `boota_timeout` | amigaboot | countdown of its menu in seconds, default 5 |
| `amigabootmenu_default` | U-Boot menu | entry that starts without a key; 0 = AmigaOS |
| `amigabootmenu_timeout`, `amigabootmenu_animate`, `amigabootmenu_animcycles` | U-Boot menu | end and length of the animation |
| `bootmenu_waitticks` | AmigaOS `bootmenu` | 25, 50 or 100 ticks: extra wait for USB input devices |
| `preboot`, `loadbmps` | U-Boot | start the menu; deleting them removes the menu |

### The Two Meanings of amigaboot_quiet

`amigaboot_quiet` has a trap, because the U-Boot menu tests it differently from amigaboot. Unless the value is `N` or `n`, the menu sends all further text to the serial port only, even if the variable does not exist.

### Kernel Options in os4_commandline

Three kernel options make sense in `os4_commandline`. `serial` enables the debug output on the serial port; without it the port stays silent whatever the level. `debuglevel=N` sets the amount for the debug kernel, and `munge` fills freed memory with patterns to expose use after free.[^options]

### Changing a Variable From U-Boot

Press a key during the animation to open the menu, then `m` for the command line:

```sh
printenv os4_commandline
setenv os4_commandline serial debuglevel=1
setenv os4_bootdevice auto
saveenv
boota
```

`setenv` changes only RAM, and without `saveenv` the change ends with the next reset. Use that: test with `setenv` and `boota` first, then save.

### Changing a Variable From AmigaOS

`C:NVGetVar` and `C:NVSetVar` do the same from a shell:

```sh
NVGetVar os4_commandline
NVSetVar os4_bootdevice auto
```

They use nonvolatile.library, which reads and writes the environment sector through `bootsd.resource`. The change goes to the card at once, so here there is no trial run.

### Where a Change Lands

The two ways differ in where the new value is stored, and the diagram shows why only one of them allows a trial run:

```mermaid
flowchart LR
    subgraph UB["U-Boot"]
        SE["setenv"] --> RAM["environment<br/>in RAM"]
        MENU["menu: another<br/>system selected"]
    end
    subgraph OS["AmigaOS"]
        NV["NVSetVar,<br/>SetUBootVar()"] --> NVL["nonvolatile.library"] --> BSD["bootsd.resource"]
    end
    ENV["boot card: environment,<br/>8 KiB with CRC32"]
    RAM -->|"saveenv"| ENV
    MENU -->|"saves the choice"| ENV
    BSD -->|"at once"| ENV
    UPD["update image,<br/>written from block 0"] -->|"replaces all variables"| ENV
    ENV -->|"at reset, if<br/>the CRC is valid"| RAM
    RAM -->|"environment read<br/>of the U-Boot API"| AB["amigaboot"]
    AB -->|"os4_commandline<br/>in r6"| LK["loader, then kernel"]
```

Everything that starts AmigaOS reads the copy in RAM. `setenv` changes only that copy, so a reset undoes it. The three arrows into the card are permanent, and the one from the update image replaces every variable at once.

---

## amigaboot: Finding and Loading the Kickstart

amigaboot is a 66 KiB program that reads disks, prints menus and counts seconds without containing a single driver. All of that is done by U-Boot. amigaboot searches memory for the signature `UBootAPI`, which a U-Boot built with the API option keeps there, and does all input and output through that table. Where it searches, the layout behind the signature and the numbers of the calls are in [The Loader Contract](loader_contract.md#the-ubootapi-table).[^amigaboot]

| Call used | Purpose |
|---|---|
| character input, test, output | menu, messages |
| device enumeration, open, read | every disk that U-Boot initialized |
| environment read | the variables above |
| timer | countdown |
| reset | the only way back: when amigaboot returns, the board restarts |

The sequence diagram shows one start with the menu. Every arrow from amigaboot to U-Boot is a call through that table, and only U-Boot touches the hardware:

```mermaid
sequenceDiagram
    participant C as Boot card
    participant U as U-Boot
    participant A as amigaboot
    participant D as Disks
    participant L as loader
    U->>C: boota: read 300 blocks from block 0x4000
    U->>A: copy to 0x200000, call with r3
    A->>U: find the UBootAPI table, read the variables
    loop every disk that U-Boot initialized
        A->>U: enumerate, open, read
        U->>D: read blocks
        Note over A: RDB, partitions,<br/>Kickstart/Kicklayout
    end
    alt amigaboot_quiet is set
        Note over A: default configuration at once
    else
        A->>U: print the menu, test for keys, timer
        Note over A: choice, or default<br/>after the countdown
    end
    A->>U: read the EXEC file and all MODULE files
    U->>D: read blocks
    Note over A: add the nodes BootDevice and dtb
    A->>L: call byte 0 of the EXEC file with r4, r5, r6
    Note over U,A: nothing returns: a return of<br/>amigaboot resets the board
```

After the last arrow nothing calls U-Boot again. From here on a disk is reachable only through a driver in the Kickstart.

This decides what is bootable. amigaboot sees a disk only if U-Boot has a driver for its controller. A PCI SATA card with an AmigaOS driver works fine from Workbench and should still be invisible here; that is our conclusion, since amigaboot has no other way to a disk.

What amigaboot does bring along is knowledge of formats. It has read-only code for the Rigid Disk Block (RDB) partition table, for the file systems FFS (Fast File System), SFS (Smart File System) and NGFS, and for ISO 9660 on optical discs. A Kickstart on a partition with any other file system cannot be found.

### What amigaboot Does, Step by Step

1. Find the U-Boot API and read the variables.
2. For every disk: read the RDB, walk the partitions, look for `Kickstart/Kicklayout` on each.
3. Choose a configuration. The default is the one named by `boot_config`; if that variable is missing, the one on the partition with the highest boot priority. With `amigaboot_quiet` the default starts at once. Otherwise a menu lists all configurations and starts the default after the countdown.
4. Read the `EXEC` file and all `MODULE` files completely into RAM. Nothing is parsed.
5. Add extra list nodes: `BootDevice` if `os4_bootdevice` asks for it, and `dtb`, a small [device tree with only a `/memory` node](loader_contract.md#the-device-tree-that-amigaboot-builds).
6. Call the first byte of the `EXEC` file.

### Kickstart and Boot Volume Are Two Decisions

Step 3 decides about the Kickstart only. Which volume dos.library boots is a second decision, made later by the Kickstart itself:

```mermaid
flowchart TB
    subgraph D["Which DOS volume? bootmenu and strap decide"]
        direction TB
        D0["boot nodes of<br/>all partitions"] --> D1{"BootDevice module<br/>or os4_bootdevice?"}
        D1 -->|"device name"| D2["this device<br/>is preferred"]
        D1 -->|"os4_bootdevice<br/>= auto"| D3["the partition of the<br/>Kickstart is preferred"]
        D1 -->|"neither"| D4["the highest<br/>priority decides"]
        D2 --> D5["dos.library starts<br/>from this node"]
        D3 --> D5
        D4 --> D5
    end
    subgraph K["Which Kickstart? amigaboot decides"]
        direction TB
        K1["partitions with a Kicklayout;<br/>bootable_only: only those<br/>with the bootable flag"] --> K4{"boot_config set?"}
        K4 -->|"yes"| K5["default: configuration<br/>with this name"]
        K4 -->|"no"| K6["default: partition with the<br/>highest boot priority"]
        K5 --> K7{"amigaboot_quiet?"}
        K6 --> K7
        K7 -->|"yes"| K8["start the<br/>default at once"]
        K7 -->|"no"| K9["menu with<br/>countdown"]
    end
```

*Two independent decisions, as they fall when the user does not choose in one of the two menus. What wins if both a `BootDevice` module and `os4_bootdevice` exist is not documented; not tested here.*[^decisions]

### Memory Use

The heap of amigaboot lies between T − 96 MiB and T − 64 MiB, and everything that is handed over lies in the last 64 MiB below T. A [picture of the memory](kicklayout_and_loader.md#memory-layout) shows it together with the later stages. So there is a limit to the size of a Kickstart, but 48 files with less than 10 MiB in total are far from it.[^size]

---

## Example: Read the Boot Variables from a Program

nonvolatile.library offers `GetUBootVar`, `SetUBootVar` and `FreeUBootVar` for the firmware variables. Reading is harmless. The library can be missing, so every step is checked.

```c
#include <interfaces/nonvolatile.h>
#include <libraries/nonvolatile.h>
#include <proto/exec.h>
#include <stdio.h>

int main(void)
{
    static const CONST_STRPTR names[] = {
        "os4_commandline", "os4_bootdevice", "boot_config",
        "bootable_only", "amigaboot_quiet", NULL
    };
    int rc = 20;
    struct Library *base = IExec->OpenLibrary("nonvolatile.library", 53);

    if (base == NULL) {
        printf("no nonvolatile.library: is the boot card readable?\n");
        return rc;
    }

    struct NVIFace *inv = (struct NVIFace *)
        IExec->GetInterface(base, "main", 1, NULL);
    if (inv != NULL) {
        for (int i = 0; names[i] != NULL; i++) {
            CONST_STRPTR value = inv->GetUBootVar(names[i]);
            printf("%s = %s\n", names[i], value != NULL ? value : "(not set)");
            if (value != NULL)
                inv->FreeUBootVar(value);
        }
        IExec->DropInterface((struct Interface *)inv);
        rc = 0;
    }
    IExec->CloseLibrary(base);
    return rc;
}
```

We could run only the failure path, on an emulated X5000 without a boot card. There the program prints `no nonvolatile.library: is the boot card readable?`, because `bootsd.resource` finds no card, returns 0 from its init code, and nonvolatile.library then refuses to open. The success path was compiled but not run.

---

## Which Mechanism to Use

| You want to | Use | Avoid when |
|---|---|---|
| select among several Kickstarts at each start | several `LABEL`s, `amigaboot_quiet N` | the machine must start unattended: rely on the countdown |
| keep the DOS boot volume tied to the Kickstart | `os4_bootdevice auto` | a rescue Kickstart must boot another partition |
| tie one configuration to one device | `MODULE Kickstart/BootDevice` in the kicklayout | the disk moves between machines with other device names |
| test kernel options once | `setenv` and `boota`, no `saveenv` | no serial or video console |
| change a setting from a script | `NVSetVar` | the value is untested: a wrong `preboot` removes the menu |

---

## Best Practices

1. Write down the output of `printenv` before you change anything.
2. Test with `setenv` and `boota`, and save only what works.
3. Keep a second boot card that you have tested.
4. Set `os4_bootdevice` to `auto` as soon as you have more than one Kickstart.
5. Set `amigaboot_quiet` to `N` while you debug, so that messages appear on the monitor.
6. Do not touch `preboot` and `loadbmps` unless you have a serial console.

---

## Pitfalls

### 1. The Update That Erases the Variables

You write the update image to the card and reboot, and your settings are gone. The image covers the environment sector, so all variables are replaced, among them `ethaddr` and `eth1addr`, which must match the addresses printed on the mainboard.[^update] Write down the output of `printenv` first, prepare the image on a **second** card, and keep the old one unchanged.

### 2. The Ignored Boot Priority

You raise the boot priority of the new partition, and the old Kickstart still runs. The priority is only the default for the case that `boot_config` is missing; if it is set, it wins. Check both variables:

```sh
NVGetVar boot_config
NVGetVar os4_bootdevice
```

`boot_config` decides about the Kickstart, `os4_bootdevice` about the DOS volume. They are independent, so the kernel from one partition can boot the Workbench of another.

### 3. The Picture That Looks Like a Hang

The last picture of the animation stays on the screen, and somebody presses reset. Unless `amigaboot_quiet` is `N`, the menu has redirected the text to the serial port, and amigaboot reads all Kickstart files without any sign of life on the monitor. Set the variable to `N` while you debug, or attach a serial cable.

### 4. The Talkative Serial Device

On the dumped card, `stdin` contains `serial`. Every character that arrives there counts as a key press: it stops the countdown or selects a menu entry. A program that sends characters during the boot can therefore stop an unattended boot. If you use the port for output only, set `stdin` to `usbkbd`.[^update] The board manual lists `stdin` with both devices among the settings that should not be changed, so note the old value: without a working USB keyboard the serial port is the only way back to the menu.[^stdin]

---

## Compared with Other Firmware

| | X5000 | Pegasos II | AmigaOS 3.x | PC with Linux[^others] |
|---|---|---|---|---|
| Firmware | U-Boot | Open Firmware | none: the Kickstart ROM starts at once | UEFI |
| Finds the system | amigaboot | `amigaboot.of` | the ROM itself | GRUB or another boot loader |
| Settings | variables on the boot card | see [Hardware Platforms](../00_overview/hardware_platforms.md) | battery-backed memory for a few values; boot priorities on the disk | non-volatile variables of the firmware |
| Disk drivers of the early stage | in U-Boot | in the firmware | in the ROMs of system and controllers | in UEFI |
| List of what to load | `Kickstart/Kicklayout` | the same | fixed in the ROM | `grub.cfg` |

If you know U-Boot from Linux boards or the Early Startup menu from 3.x, note three differences:

- **There is no `CONFIG_HDBOOT` style script to edit.** Changing `bootcmd` has no effect on AmigaOS, because `preboot` starts the menu before `bootcmd` is considered.
- **`fdt` commands do not influence AmigaOS.** amigaboot builds its own small tree and drops the one of U-Boot.
- **Early Startup Control exists twice.** The graphical U-Boot menu has the title "AmigaONE Early Startup Control", but the menu for disabling partitions is `bootmenu` in the Kickstart, which runs much later. See [The DOS Boot](dos_boot.md).

---

## FAQ

**AmigaOS is no longer offered after a firmware update. What now?** The update has replaced the variables, see [the first pitfall](#1-the-update-that-erases-the-variables). Restore them from your notes or put the old card back.

**Can I read the card on another computer?** Only as raw blocks. It has no file system, so no files are visible.

**I selected Linux once, and now it starts every time.** The menu saves the choice. Select AmigaOS again, or set `amigabootmenu_default` to 0.

---

## Internals: Layout of the Boot Card

The card has no partition table and no file system. The P5020 has no classic boot ROM with a monitor. Its pre-boot loader (PBL) can read from several kinds of memory. Pins of the board select the memory card, and the place on the card is wired into the chip: byte 0x1000.[^pbl]

<img src="assets/boot_card_layout.svg" width="980" alt="The boot card from byte 0 to 0x02000000 and beyond, not to scale: empty start, reset configuration word with U-Boot at 0x1000, environment at 0x89200, network microcode at 0x8D400, menu pictures at 0xA0000, amigaboot at 0x800000, MorphOS loader at 0x900000, animation at 0x02000000; a bracket marks the 84.5 MiB that a firmware update overwrites, which includes the environment">

*Find the yellow block: the variables lie in the middle of the range that an update writes. The column on the right names the program that reads each area.*[^cardpic]

| Byte offset | Content | Read by |
|---|---|---|
| 0x00000000 | empty | |
| 0x00001000 | reset configuration word, register writes, U-Boot image (512 KiB) | the P5020 |
| 0x00089200 | U-Boot environment, 8 KiB with CRC32 | U-Boot; read and written by nonvolatile.library |
| 0x0008D400 | microcode of the network controller | U-Boot |
| 0x000A0000 | pictures of the boot menu | U-Boot, `loadbmps` |
| 0x00800000 | amigaboot 53.21 (ELF, 66,120 bytes) | U-Boot, `boota` |
| 0x00900000 | loader for MorphOS | U-Boot, `bootmorphos` |
| 0x02000000 | boot animation, 36 pictures of 1024 x 768 | U-Boot, `loadbmps` |

Every program finds its parts by absolute block number. U-Boot does not know a file called amigaboot; it reads 300 blocks from block 0x4000 and checks that they start with an ELF header. A firmware update is therefore a copy of the whole card area. The update instructions on the web write 0x2A400 blocks (88,604,672 bytes) from block 0, and that range includes your variables.[^update]

---

## Internals: The Contract with the Loader

amigaboot comes with the board and `Kickstart/loader` with the operating system. They are updated separately, so the interface between them matters. Four registers carry it:[^contract]

| Register | Content |
|---|---|
| r3 | pointer to the string `AmigaOS4`; the loader ignores it |
| r4 | Exec-style list of files; each node has a pointer to the name, a type (1 = EXEC, 2 = MODULE), flags, and the address and size of the raw file |
| r5 | boot information block, 0x48 bytes: memory base and size, CPU and bus clock, serial speed, pointer to the device tree |
| r6 | command line, or NULL |

The exact layouts, with every offset, a decoded list node and the fields that nobody reads, are in a reference page of their own: [The Loader Contract](loader_contract.md#amigaboot-to-loader). The same page has the list of what the loader relies on without checking it: translation on in address space 0, RAM mapped one to one from address 0 to at least 0x02400000, the register window of the processor chip at 0xFE000000, a usable stack in r1, and raw files that do not lie where the loader is going to build the Kickstart image. That last condition is the reason why amigaboot puts them at the top of RAM.

**The bus clock must not be zero.** The kernel derives the timer periods from it with a loop that shifts until the top bit is set, and with 0 that loop never ends. What you see is silence after the first messages.

The device tree is easy to get wrong when you compare machines. With the real amigaboot a `dtb` node is in the list, and the kernel gets a pointer to it in r7. It needs the tree for memory above 2 GiB: with the option `moremem` it takes the size from there. The emulated X5000 of this knowledge base usually skips U-Boot and amigaboot and enters the loader with a list that the emulator built, a **direct boot**; there is no such node then, and the kernel receives no tree. [The Direct Boot of the Emulator](loader_contract.md#the-direct-boot-of-the-emulator) says what that start sets up.

---

## Firmware, amigaboot and Loader by Release

A release of AmigaOS replaces the loader and the kernel, which are files of the system. It does **not** replace U-Boot, and only the first X5000 disc brings an amigaboot. So the firmware of a machine cannot be told from its AmigaOS version:[^releases]

| Release for the X5000 | U-Boot | amigaboot | `Kickstart/loader` | Kernel |
|---|---|---|---|---|
| Final Edition disc for the X5000, 2016 | not in the package | `amigaboot.ub` 53.21 (13.6.2016), with the tool `UpdateAmigaBoot` 54.3 (22.10.2016) | 53.8 (26.4.2016) | 53.89 (28.11.2016) |
| FE Update 1 archive | not in the package | not in the package | not in the package | none for the X5000; the disc already has this level |
| FE Update 2 | not in the package | not in the package | 54.2 (7.5.2020) | 54.28 (21.12.2020); with the Hotfix 54.30 (1.1.2021) |
| FE Update 3 | not in the package | not in the package | 54.3 (25.4.2022) | 54.57 (29.7.2023) |

What is known about the firmware itself comes from other places:

- **One card was read out**: U-Boot 2014.04 built on 17 October 2016 with amigaboot 53.21, the pair this article describes. Which U-Boot other machines carry is not known here.
- **A later firmware exists.** Notes about an image of 5 October 2018 mention other offsets on the card; no dump confirms them, and whether it contains a newer amigaboot is not known.
- **X5000/40.** FE Update 2 states for `bootsd.resource` 54.9 a "new U-Boot format of the X5000/40", and for `ehci.usbhcd` 53.26 that a newer U-Boot is expected to correct a USB port of that model. Neither names a version. No card of an X5000/40 was examined.
- **No release states that it needs a newer U-Boot or amigaboot.** The change logs of FE Update 2 and 3 contain no such condition. The copied system disk of a real X5000 with FE Update 2 (kernel 54.30) started in the emulator behind the U-Boot and amigaboot of 2016, so that pair works with the Kickstart of FE Update 2. FE Update 3 was not started this way.

For the other machines, as far as the discs and archives show:

| Machine | Firmware | AmigaOS boot program | Loader |
|---|---|---|---|
| Classic | Kickstart 3.x ROM, not part of AmigaOS 4 | `BootLoader` 52.4 (19.1.2007) with 4.0, 53.1 (23.4.2009) with 4.1 Update 2 and the Final Edition, 53.2 (14.6.2016) with FE Update 1 | none |
| AmigaOne SE, XE, Micro-A1 | U-Boot, in no package | the SLB; no disc for this machine was examined, and the update archives bring none | 53.5 (27.6.2011) with 4.1 Update 3, 54.2, 54.3 |
| Sam440ep, Sam460ex | U-Boot, in no package | `slb_v2` 1.19 (26.11.2008) on the Final Edition disc for the Sam460ex | 53.5, 54.2, 54.3 |
| Pegasos II | Open Firmware, in no package | `amigaboot.of` 53.3 (12.1.2009) on the Final Edition disc, 53.21 (13.6.2016) in FE Update 1; none in FE Update 2 and 3 | `loader.of` 53.5, 54.2, 54.3 |
| X1000 | CFE, in no package | `amigaboot.of` 53.21 in FE Update 1; earlier files were not examined | `loader.of` 54.2, 54.3; earlier files were not examined |
| A1222 | U-Boot on a card, in no package | in no package | in no package; the change log of 54.2 names the board |

The paths of these machines are compared in [Boot by Machine](boot_by_machine.md), the changes of the loader versions in [Kernel and DOS History](../16_updates/kernel_dos_history.md#the-loader).

---

## What Is Not Known

- The card layout of the later firmware (`2018-10-05`). Notes about it mention different offsets, and no dump confirms them.
- The meaning of the word at offset 0 of the boot information block inside the kernel, and the other open points of the hand-over: [The Loader Contract](loader_contract.md#what-is-not-known).
- Which U-Boot and amigaboot versions exist besides the pair that was read out, and on which machines.
- The source of the A-EON changes to U-Boot is not public, so what was read in the binary cannot be compared with source code.

---

## References

- x5000-emu, `docs/x5000-boot-sd.md` §3 to §7 (card dump, U-Boot commands, menu, amigaboot)
- x5000-emu, `docs/os4-boot-chain.md` §3, §4, §5.4, §5.5 (firmware, contract, boot information)
- SDK autodocs: `nonvolatile.doc` (`GetUBootVar`, `SetUBootVar`, `FreeUBootVar`)
- AmigaOS 4.1 FE documentation: `bootmenu.doc` 53.10, `NVSetVar.doc`
- NXP, *QorIQ P5020 Reference Manual*, P5020RM, Rev. 5, chapters 4 and 5; A-EON Technology, *Cyrus Plus Motherboard Technical Reference Manual* 1.1.1, section 9
- [Debug Kernel, wiki.amigaos.net](https://wiki.amigaos.net/wiki/Debug_Kernel)
- [AmigaOne X5000 Update U-Boot, wiki.amiga.org, archived copy](https://web.archive.org/web/20230603182633/http://wiki.amiga.org/index.php/AmigaOne_X5000_Update_Uboot)

## See Also

- [Boot Overview](boot_overview.md)
- [Kicklayout and Loader](kicklayout_and_loader.md)
- [The Loader Contract](loader_contract.md): the registers and structures between U-Boot, amigaboot, loader and kernel
- [The DOS Boot](dos_boot.md)

[^card]: Unless another source is named, the statements about the card, U-Boot and its menu come from the dump of one card of 2016 and its disassembly (x5000-emu, `docs/x5000-boot-sd.md`). The emulated system skips the firmware.
[^cardpic]: Offsets from the dump of one card of 2016 (x5000-emu, `docs/x5000-boot-sd.md`). The end of the update range is 0x2A400 blocks of 512 bytes, which is byte 0x05480000 or 84.5 MiB; the block count is from the update instructions cited below. The board manual of July 2014, table 15, gives the same start blocks for the first three areas: 8 for the image of the pre-boot loader, 1097 for the environment (16 blocks), 1130 for the network microcode (128 blocks).
[^pbl]: P5020 manual, sections 4.6.1 (steps 10 to 18 of the reset), 4.6.3.1 (choice of the source), 5.4.4, 5.4.5 (errors) and table 5-6 (start address 0x1000 on a memory card). Not tried on a board.
[^stdin]: *Cyrus Plus Motherboard Technical Reference Manual* 1.1.1, table 16 (`serial,usbkbd`); the older variables are in its table 17. The consequence for the way back is our conclusion.
[^update]: [AmigaOne X5000 Update U-Boot](https://web.archive.org/web/20230603182633/http://wiki.amiga.org/index.php/AmigaOne_X5000_Update_Uboot). That the image covers the variables follows from the block range and the layout of the dumped card.
[^variables]: Meanings read in the disassembly of U-Boot and amigaboot 53.21; `bootmenu_waitticks` from `bootmenu.doc`.
[^options]: `serial` and its effect from the disassembly, the other two from the [Debug Kernel](https://wiki.amigaos.net/wiki/Debug_Kernel) page.
[^amigaboot]: Disassembly of amigaboot 53.21, like the steps and the memory limits below.
[^decisions]: The Kickstart decision from the disassembly of amigaboot 53.21, the DOS decision from `bootmenu.doc` 53.10.
[^size]: Counted on the emulated X5000 with 48 modules.
[^contract]: Disassembly of amigaboot 53.21 and loader 53.8 (x5000-emu, `docs/os4-boot-chain.md`). The effects of a bus clock of zero and of `moremem` were read in the kernel; the silence is an observed symptom.
[^printed]: Texts from the strings and the disassembly of U-Boot 2014.04 and amigaboot 53.21 (x5000-emu, `docs/x5000-boot-sd.md` §5, §7.5); their order as seen when the dumped card was started in the emulator (`docs/firmware-boot-walkthrough.md` §4, §11). No log of a physical board was used for this table. That `amigaboot_quiet` removes banner and menu is from the disassembly; whether the `Loading` lines remain then was not recorded.
[^releases]: Versions and dates of the files on the discs and in the update archives; loader: [Kernel and DOS History](../16_updates/kernel_dos_history.md#the-loader); kernels and what an archive lacks: [Final Edition and Update 1](../16_updates/final_edition_and_update1.md), [Final Edition Update 3](../16_updates/update3.md#other-machines). X5000/40: change log of FE Update 2, see [Update 2 Changes](../00_overview/update2_changes.md) and [Drivers and Network History](../16_updates/drivers_network_history.md). The firmware of 2018: a note in x5000-emu, `docs/x5000-boot-sd.md` §13. The start of the copied system disk: `docs/firmware-boot-walkthrough.md` §14.
[^others]: For 3.x: [reset](http://amigadev.elowar.com/read/ADCD_2.1/Hardware_Manual_guide/node0171.html), [boot process of 3.x](http://amigadev.elowar.com/read/ADCD_2.1/Devices_Manual_guide/node007C.html), [battery-backed memory](http://amigadev.elowar.com/read/ADCD_2.1/Devices_Manual_guide/node010C.html) and [partition blocks](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node0422.html). For the PC: [starting the kernel from EFI](https://docs.kernel.org/admin-guide/efi-stub.html), [efibootmgr(8)](https://manpages.debian.org/testing/efibootmgr/efibootmgr.8.en.html) and the [GRUB manual](https://web.archive.org/web/2023/https://www.gnu.org/software/grub/manual/grub/grub.html).
