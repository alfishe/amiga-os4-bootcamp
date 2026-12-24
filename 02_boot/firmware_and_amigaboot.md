[← Home](../README.md) · [Boot Sequence](README.md)

# Firmware and amigaboot

> **Type**: concept
> **Applies to**: AmigaOne X5000 (U-Boot 2014.04 of 17 October 2016, amigaboot 53.21); other AmigaOne boards use different firmware

## Overview

Overwrite eight kilobytes on the microSD card of an X5000, and the machine no longer offers AmigaOS at all. The disk is intact, U-Boot is intact, amigaboot is intact. What is gone is a block of text variables. The U-Boot binary carries built-in defaults for that case, but they are the generic defaults of the chip vendor and mention neither a menu nor AmigaOS `[RE]`.

That shows how the firmware of this machine works. **The AmigaOS boot is not coded into U-Boot. It is configured.** One variable loads the menu pictures, shows them and starts the menu, and the menu runs a command called `boota`. That command loads amigaboot, a separate program that knows partitions, Amiga file systems and the Kickstart list.

3.x needed nothing like this. Its Kickstart was in ROM, and the ROM contained the code to reach a disk. The X5000 has no ROM with AmigaOS in it, DDR memory that must be trained before use, and disks behind controllers that need drivers. U-Boot supplies all of that and was available as source for this processor family. The price is a second operating environment with its own variables, console and failure modes, underneath AmigaOS.

All `[RE]` facts in this article come from one dumped card and its disassembly, documented in x5000-emu. The emulated system behind the `[Live]` facts skips the firmware.

## The Boot Card

The P5020 has no classic boot ROM with a monitor. Its pre-boot loader (PBL) reads a fixed place on a memory card. The place is wired into the chip: byte 0x1000.

```text
 byte offset on the microSD card (no partition table, no file system)
 0x00000000  +--------------------------------------------+
             | empty                                      |
 0x00001000  +--------------------------------------------+
             | reset configuration word, register writes, |  read by the P5020
             | U-Boot image (512 KiB)                     |
 0x00089200  +--------------------------------------------+
             | U-Boot environment, 8 KiB with CRC32       |  read and written by U-Boot
             |                                            |  and by nonvolatile.library
 0x0008D400  +--------------------------------------------+
             | microcode of the network controller        |
 0x000A0000  +--------------------------------------------+
             | pictures of the boot menu                  |
 0x00800000  +--------------------------------------------+
             | amigaboot 53.21 (ELF, 66,120 bytes)        |  loaded by "boota"
 0x00900000  +--------------------------------------------+
             | loader for MorphOS                         |
 0x02000000  +--------------------------------------------+
             | boot animation, 36 pictures of 1024 x 768  |
             +--------------------------------------------+
```

The offsets are `[RE]` for the 2016 card. The programs find their parts by absolute block number. U-Boot does not know a file called amigaboot; it reads 300 blocks from block 0x4000 and checks that they start with an ELF header `[RE]`. A firmware update image is therefore a copy of the whole card area. The update instructions on the web write 0x2A400 blocks (88,604,672 bytes) from block 0 `[Web]`, and that range includes the variables.

## From Reset to amigaboot

```mermaid
flowchart TD
    A["Power-on"] --> B["PBL reads byte 0x1000:<br/>configuration word, register writes"]
    B --> C["1 MiB of platform cache<br/>becomes SRAM, U-Boot copied in"]
    C --> D["U-Boot: DDR, address windows,<br/>PCI Express, UART, SATA, USB"]
    D --> E{"Environment<br/>CRC valid?"}
    E -->|"no"| F["Built-in defaults:<br/>network boot of a Linux kernel"]
    E -->|"yes"| G["preboot: pictures to RAM,<br/>animation, amigabootmenu"]
    G -->|"no key"| H["entry amigabootmenu_default"]
    G -->|"key"| I["user selects an entry"]
    I --> J["choice saved to the card"]
    J --> H
    H -->|"0: AmigaOS"| K["boota: amigaboot at 0x200000"]
    H -->|"1: MorphOS, 2: Linux"| L["other systems"]
```

Phase by phase:

1. **PBL.** It applies the reset configuration word (clock ratios, serial lanes) and a list of register writes. Those turn 1 MiB of the platform cache into static RAM, because no DDR memory works yet. U-Boot is copied there `[RE]`.
2. **U-Boot, part 1.** It reads the memory modules' descriptions over I²C, trains the DDR controller and moves itself to the top of RAM. Then it sets the local access windows and the fixed entries of the MMU, enumerates PCI Express and assigns the addresses of all cards.
3. **U-Boot, part 2.** The main loop runs the variable `preboot`. On the dumped card its value is `run loadbmps;bmp d 0x20000000;ami`. U-Boot accepts unique command prefixes, so `ami` means `amigabootmenu` `[RE]`.
4. **Menu.** Without a key press, the menu runs its default entry after the animation. If the user selects another system, the menu writes the number back to the card, so **choosing Linux once makes Linux the default** `[RE]`.
5. **boota.** It loads amigaboot, copies its sections to 0x200000 and calls it with register r3 pointing to a small block: memory base, memory size, bus clock, CPU clock, and T, the top of the RAM that a loader may use `[RE]`.

AmigaOS inherits the result of phase 2. The kernel and the drivers never program the address windows, bus numbers or base address registers themselves `[RE]`. A card that U-Boot does not enumerate does not exist for AmigaOS.

## Firmware Variables

The environment is a list of `name=value` strings. U-Boot, amigaboot and AmigaOS all read it.

| Variable | Read by | Meaning |
|---|---|---|
| `os4_commandline` | amigaboot, passed to the kernel | kernel options, at most 200 characters in amigaboot 53.21 `[RE]` |
| `os4_bootdevice` | amigaboot | `auto` = boot DOS from the partition that supplied the Kickstart; or a device name such as `DH1` `[RE]` |
| `boot_config` | amigaboot | default configuration `[RE]` |
| `bootable_only` | amigaboot | `Y`, `y` or `1`: ignore partitions without the bootable flag `[RE]` |
| `amigaboot_quiet` | U-Boot menu, amigaboot | `Y`, `y` or `1`: amigaboot prints no banner and no menu. The U-Boot menu tests it differently: unless the value is `N` or `n`, it sends all further text to the serial port only, even if the variable is missing `[RE]` |
| `boota_timeout` | amigaboot | countdown of its menu in seconds, default 5 `[RE]` |
| `amigabootmenu_default` | U-Boot menu | entry that starts without a key; 0 = AmigaOS `[RE]` |
| `amigabootmenu_timeout`, `amigabootmenu_animate`, `amigabootmenu_animcycles` | U-Boot menu | end and length of the animation `[RE]` |
| `bootmenu_waitticks` | AmigaOS `bootmenu` | 25, 50 or 100 ticks: extra wait for USB input devices (bootmenu documentation) |
| `preboot`, `loadbmps` | U-Boot | start the menu; deleting them removes the menu `[RE]` |

Kernel options that make sense in `os4_commandline`: `serial` enables the debug output on the serial port. `debuglevel=N` sets the amount for the debug kernel, and `munge` fills freed memory with patterns to expose use after free `[Web]`. Without `serial` the port stays silent whatever the level `[RE]`.

### From U-Boot

Press a key during the animation to open the menu, then `m` for the command line:

```sh
printenv os4_commandline
setenv os4_commandline serial debuglevel=1
setenv os4_bootdevice auto
saveenv
boota
```

`setenv` changes only RAM. Without `saveenv` the change ends with the next reset. That is useful: test with `setenv` and `boota` first, then save.

### From AmigaOS

`C:NVGetVar` and `C:NVSetVar` do the same from a shell. They use nonvolatile.library, which reads and writes the environment sector through `bootsd.resource` `[RE]`. The change goes to the card at once, so there is no equivalent of the `setenv` trial run.

## amigaboot

amigaboot is a 66 KiB program with an unusual property: **it has no drivers**. It searches memory for the signature `UBootAPI`, which a U-Boot built with the API option keeps there, and does all input and output through that table `[RE]`:

| Call used | Purpose |
|---|---|
| character input, test, output | menu, messages |
| device enumeration, open, read | every disk that U-Boot initialized |
| environment read | the variables above |
| timer | countdown |
| reset | the only way back: when amigaboot returns, the board restarts |

That design decides what is bootable. amigaboot sees a disk only if U-Boot has a driver for its controller. A PCI SATA card with an AmigaOS driver works fine from Workbench and is still invisible here `[Inferred]`, from the fact that amigaboot has no other access path.

On top of the block reads, amigaboot has its own read-only file system code: the Rigid Disk Block (RDB) partition table, the file systems FFS (Fast File System), SFS (Smart File System) and NGFS, and ISO 9660 for optical discs `[RE]`. A Kickstart on a partition with any other file system cannot be found.

### Steps

1. Find the U-Boot API and read the variables.
2. For every disk: read the RDB, walk the partitions, look for `Kickstart/Kicklayout` on each.
3. Choose a configuration. The default is the one named by `boot_config`; if that variable is missing, the one on the partition with the highest boot priority. With `amigaboot_quiet` the default starts at once. Otherwise a menu lists all configurations and starts the default after the countdown.
4. Read the `EXEC` file and all `MODULE` files completely into RAM. Nothing is parsed.
5. Add extra list nodes: `BootDevice` if `os4_bootdevice` asks for it, and `dtb`, a small device tree with only a `/memory` node.
6. Call the first byte of the `EXEC` file.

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

*Two independent decisions, without a choice by the user in one of the two menus. What wins if both a `BootDevice` module and `os4_bootdevice` exist is not documented; not tested here. amigaboot 53.21 `[RE]`, bootmenu documentation 53.10.*

The heap lies between T − 96 MiB and T − 64 MiB. Everything that is handed over lies in the last 64 MiB below T `[RE]`; a [picture of the memory](kicklayout_and_loader.md#memory-layout) shows it together with the later stages. The size of a Kickstart is therefore limited, though 48 files with less than 10 MiB in total are far from the limit `[Live]`.

## The Contract with the Loader

amigaboot and `Kickstart/loader` come from different update channels, so the interface between them matters. Four registers carry it `[RE]`:

| Register | Content |
|---|---|
| r3 | pointer to the string `AmigaOS4`; the loader ignores it |
| r4 | Exec-style list of files: name, type (1 = EXEC, 2 = MODULE), address, size |
| r5 | boot information block, 0x48 bytes |
| r6 | command line, or NULL |

The boot information block, as amigaboot 53.21 fills it and loader 53.8 reads it:

| Offset | Content | Used by the loader |
|---|---|---|
| +0x00 | memory base | forwarded; the kernel's use is unknown |
| +0x04 | memory size in bytes, 0 if 4 GiB or more | yes |
| +0x2C | CPU clock in Hz | yes |
| +0x30 | bus clock in Hz | yes |
| +0x34 | 115200, the serial speed | no |
| +0x3C | magic 0x12345678 | yes: +0x44 is valid |
| +0x42 | 16-bit size of the block, 0x48 | no |
| +0x44 | pointer to the device tree | checked, not kept |

What the loader silently requires on top: RAM is mapped one to one from address 0 to at least 0x02400000, r1 is a usable stack, and the raw files do not lie where the loader is going to build the Kickstart image `[RE]`. The placement at the top of RAM exists for that reason.

**The bus clock must not be zero.** The kernel derives the timer periods from it with a loop that shifts until the top bit is set, and with 0 that loop never ends `[RE]`. The observed symptom is silence after the first messages.

One point is easy to misread. In a direct boot of the emulator, the kernel receives no device tree, since the kicklayout contains none. With the real amigaboot a `dtb` node is in the list, and the kernel gets a pointer to it in r7 `[RE]`. The kernel needs it for memory above 2 GiB: with the option `moremem` it takes the size from there `[RE]`.

## Example: Read the Boot Variables from a Program

The interface functions for firmware variables are `GetUBootVar`, `SetUBootVar` and `FreeUBootVar` `[AutoDoc]`. Reading is harmless. The library can be missing, so every step is checked.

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

The program was run in the emulated X5000 without a boot card. There it printed `no nonvolatile.library: is the boot card readable?` `[Live]`: `bootsd.resource` finds no card, returns 0 from its init code, and nonvolatile.library then refuses to open. The success path was compiled but not run.

## Which Mechanism to Use

| You want to | Use | Avoid when |
|---|---|---|
| select among several Kickstarts at each start | several `LABEL`s, `amigaboot_quiet N` | the machine must start unattended: rely on the countdown |
| keep the DOS boot volume tied to the Kickstart | `os4_bootdevice auto` | a rescue Kickstart must boot another partition |
| tie one configuration to one device | `MODULE Kickstart/BootDevice` in the kicklayout | the disk moves between machines with other device names |
| test kernel options once | `setenv` and `boota`, no `saveenv` | no serial or video console |
| change a setting from a script | `NVSetVar` | the value is untested: a wrong `preboot` removes the menu |

## Pitfalls

### 1. Updating the firmware without saving the variables

**Wrong**: write the update image to the card and reboot.

**Why**: the image covers the environment sector. All variables are replaced, among them `ethaddr` and `eth1addr`, which must match the addresses printed on the mainboard `[Web]`.

**Right**: write down the output of `printenv`, prepare the image on a **second** card, and keep the old one unchanged.

### 2. Expecting `BootPri` to choose the Kickstart when `boot_config` is set

**Wrong**: raise the boot priority of the new partition, and wonder why the old Kickstart still runs.

**Why**: `boot_config` wins. The priority is only the default when that variable is missing.

**Right**: check both variables, `boot_config` for the Kickstart and `os4_bootdevice` for the DOS volume. They are independent, so the kernel from one partition can boot the Workbench of another.

### 3. Reading an empty screen as a hang

**Wrong**: the last animation picture stays on the screen, so the machine is reset.

**Why**: unless `amigaboot_quiet` is `N`, the menu redirects the text to the serial port. amigaboot then reads all Kickstart files without any sign of life on the monitor `[RE]`.

**Right**: set `amigaboot_quiet` to `N` while you debug, or attach a serial cable.

### 4. Putting a second `serial` consumer on the port

**Wrong**: leave a program connected that sends characters to the serial port during the boot.

**Why**: `stdin` contains `serial` on the dumped card. Every received character counts as a key press and stops the countdown or selects a menu entry `[RE]`.

**Right**: set `stdin` to `usbkbd` when the port is only used for output `[Web]`.

## What 3.x and Linux Programmers Get Wrong

- **There is no `CONFIG_HDBOOT` style script to edit.** Changing `bootcmd` has no effect on AmigaOS, because `preboot` starts the menu before `bootcmd` is considered.
- **`fdt` commands do not influence AmigaOS.** amigaboot builds its own small tree and drops the one of U-Boot.
- **Early Startup Control exists twice.** The graphical U-Boot menu has the title "AmigaONE Early Startup Control" `[RE]`, but the menu for disabling partitions is `bootmenu` in the Kickstart, which runs much later. See [The DOS Boot](dos_boot.md).

## What Is Not Known

- The card layout of the later firmware (`2018-10-05`). Notes about it mention different offsets, and no dump confirms them.
- The meaning of the word at offset 0 of the boot information block inside the kernel.
- The source of the A-EON changes to U-Boot is not public, so the `[RE]` facts cannot be compared with source code.

## References

- x5000-emu, `docs/x5000-boot-sd.md` §3 to §7 (card dump, U-Boot commands, menu, amigaboot)
- x5000-emu, `docs/os4-boot-chain.md` §3, §4, §5.4, §5.5 (firmware, contract, boot information)
- SDK autodocs: `nonvolatile.doc` (`GetUBootVar`, `SetUBootVar`, `FreeUBootVar`)
- AmigaOS 4.1 FE documentation: `bootmenu.doc` 53.10, `NVSetVar.doc`
- [Debug Kernel, wiki.amigaos.net](https://wiki.amigaos.net/wiki/Debug_Kernel) `[Web]`
- [AmigaOne X5000 Update U-Boot, wiki.amiga.org](https://wiki.amiga.org/index.php/AmigaOne_X5000_Update_Uboot) `[Web]`

## See Also

- [Boot Overview](boot_overview.md)
- [Kicklayout and Loader](kicklayout_and_loader.md)
- [The DOS Boot](dos_boot.md)
