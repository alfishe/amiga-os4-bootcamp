[← Home](../README.md) · [Boot Sequence](README.md)

# Kicklayout and Loader — Module List, Linking, Relocation, Memory Layout

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 FE on the AmigaOne X5000 (`Kickstart/loader` 53.8, kicklayout 53.10, kernel 53.89)

## Overview

The core of AmigaOS, called the Kickstart, consists of about fifty files in the drawer `SYS:Kickstart`: the kernel, libraries, drivers and file systems. Two things turn them into a running system. The **kicklayout** is a text file that lists which of these files belong to a configuration. The **loader** is a small program that puts the listed files together in memory and starts the kernel. You edit the kicklayout when you add a disk driver, try a debug kernel or keep two versions of the system on one machine.

If you know how a program is built, you know the principle. The files are compiled modules, the kicklayout is the link script, and the loader is the linker. The unusual part is the time: the linking happens on your machine, at every boot.

On AmigaOS 3.x, the ROM build linked all modules once, at the factory, to fixed addresses at 0xF80000. That stopped working when the Kickstart moved to disk. Boards need different drivers, modules are updated one by one, and nobody can link a ROM image for every combination. So AmigaOS 4 ships the modules as **relocatable ELF files**, files whose code can be moved to any address.

`Kickstart/loader` is a 26 KiB binary without any operating system beneath it. It takes the raw files that [amigaboot](firmware_and_amigaboot.md) has read, decides where each section goes, relocates everything, looks up four symbols in the kernel and calls the kernel. When it is done, RAM contains what a ROM contained before: a block of code and RomTags, the headers by which exec finds its [resident modules](resident_modules.md).[^loader]

The first part of this article is about the file and its use. The second part, from [Loader Messages](#loader-messages) on, is for debugging: error texts, memory addresses, relocation, and the registers at the hand-over.

---

## The Kicklayout File

The file lies next to the modules, in `SYS:Kickstart/`, and any text editor will do. Shortened, it looks like this:

```text
; $VER: Kicklayout-AmigaOneX5000 53.10 (24.10.2016)
LABEL AmigaOS 4.1 Final Edition
EXEC Kickstart/loader
;MODULE Kickstart/kernel.debug
MODULE Kickstart/kernel
;
MODULE Kickstart/FastFileSystem
MODULE Kickstart/diskboot.kmod
MODULE Kickstart/diskboot.config
MODULE Kickstart/graphics.library.kmod
MODULE Kickstart/RadeonHD.chip
```

| Element | Rule |
|---|---|
| `LABEL text` | starts a configuration; the text appears in the amigaboot menu and can be named in `boot_config` |
| `EXEC file` | exactly one per configuration; the program that amigaboot jumps to |
| `MODULE file` | one per module, path relative to the partition root |
| `;` | comment; amigaboot 53.21 also accepts `#` |
| comment-only line | ignored; safe as a visual separator |
| empty line | **ends the configuration** |

The last rule is the one to remember. The file looks like a list with free formatting, but an empty line is syntax. Insert one in the middle, and the second half of the modules belongs to nothing, while the first half has no graphics driver or no dos.library. The machine stops booting. A line that contains only `;` does no harm.

The comment at the top of the real file explains `EXEC` as "the main kernel", which contains exec.library. That is history. On the X5000 the line names the loader, and the kernel is an ordinary `MODULE`. Keep it the first one: the loader fills its areas in list order, and the kernel's code then lands at the start of the code area.

### From a Line of Text to a Resident

A `MODULE` line passes through three programs before exec can start what it names. The diagram follows one line; the labels on the arrows say in which form it is passed on:

```mermaid
flowchart TD
    subgraph F["Kickstart/kicklayout"]
        L1["LABEL: a configuration<br/>begins"] --> X1["EXEC: exactly one"]
        L1 --> M1["MODULE: one line<br/>per file"]
        M1 -.->|"empty line ends<br/>the configuration"| L2["LABEL: the next<br/>configuration"]
    end
    subgraph AB["amigaboot"]
        N["list node per raw file:<br/>name, type 1 or 2,<br/>address, size"]
        EX["extra nodes:<br/>BootDevice, dtb"]
    end
    subgraph LD["loader"]
        T["module table at 0x3200:<br/>0xE6 bytes per type 2 node"] --> K{"first word<br/>of the file"}
        K -->|"0x7F454C46"| ELF["ELF: sections go to<br/>the code, read-only<br/>and data areas"]
        K -->|"0x000003F3"| HUNK["HUNK with PowerPC<br/>code: data area"]
        K -->|"anything else"| DATA["data file: data area,<br/>RomTag built in front"]
    end
    subgraph KE["kernel"]
        R["scan for RomTags:<br/>ExecBase->ResModules"]
    end
    X1 -->|"type 1"| N
    M1 -->|"type 2"| N
    N -->|"r4"| T
    EX -->|"added to<br/>the list"| N
    ELF -->|"RomTag of the module"| R
    DATA -->|"RomTag with flags 0"| R
```

Only the frame `Kickstart/kicklayout` is a file that you edit. Everything else is rebuilt at every start, which is why a change in the kicklayout needs nothing but a reset. The details of each step are in [What the Loader Does](#what-the-loader-does) and [Module Types](#module-types-elf-hunk-and-data-files).

### Adding a Second Configuration

Never edit the only configuration. Append a copy, separated by an empty line:

```text
LABEL AmigaOS 4.1 Final Edition
EXEC Kickstart/loader
MODULE Kickstart/kernel
; ... all other modules ...

LABEL Debug kernel
EXEC Kickstart/loader
MODULE Kickstart/kernel.debug
; ... all other modules ...
```

Then set the firmware variable `amigaboot_quiet` to `N`, so amigaboot shows the menu. See [Firmware and amigaboot](firmware_and_amigaboot.md).

### The List Counts, Not the Version String

The version string at the top does not tell you which modules a system loads. The file on the X5000 disc and the one on the system we examined both say 53.10, but the first has 55 active `MODULE` lines and the second has 47. On the disc everything except `kernel.debug` is switched on. The examined system has ten more lines commented out: three drivers for other graphics cards, six for PCI disk controllers, and `xena.resource`.

It also has two lines that the disc lacks, `SmartFileSystem` and `diskcache.library.kmod`. They came with [Enhancer Software](../16_updates/enhancer_software.md), as did its newer `RadeonHD.chip` (2.22 instead of 0.65). So read the list, not the version.[^lists]

### The File on Other Machines

The syntax is the same everywhere, the `EXEC` line is not:

| Disc | `EXEC` line | Active `MODULE` lines |
|---|---|---|
| Sam460ex | `Kickstart/loader` | 59 |
| Pegasos II | `Kickstart/loader.of` | 55 |
| Classic, `KickLayout-A4000` | `Kickstart/kernel` | 82 |

On Classic there is no loader between `BootLoader` and the kernel, and there is one file for each Amiga model.

---

## What the Loader Does

The loader works in seven steps, and four of them can end in an error message and an endless loop:

```mermaid
flowchart TD
    A["Entry: copy itself<br/>to 0x01000000"] --> B["Collect: one table entry per file<br/>at 0x3200, 0xE6 bytes each"]
    B -->|"no module found"| X
    B --> C["Preload: read the headers,<br/>add up the section sizes"]
    C --> D["Layout: choose the size of<br/>code, rodata and data areas"]
    D --> E["Load: copy the sections,<br/>apply the relocations"]
    E --> F["Look up four symbols<br/>in the kernel"]
    F --> G["Fill HAL_BootArea<br/>inside the kernel data"]
    G --> H["Call HAL_start"]
    C -->|"damaged file, wrong CPU"| X["Print a message,<br/>loop forever"]
    E -->|"area overflow,<br/>bad relocation"| X
    F -->|"symbol missing"| X
```

1. **Move itself.** amigaboot may put the raw file anywhere. The first instructions find out where they run and copy the image to 0x01000000, the address for which it was linked.
2. **Collect.** The loader walks the file list from register r4. Each node of that list has a type (1 for the `EXEC` file, 2 for a `MODULE` file) and a word of flags, in which amigaboot sets bit 0 for "load this file". Every node of type 2 with that bit gets an entry in the **module table** at 0x3200; the layout of node and entry is in [The Loader Contract](loader_contract.md#the-file-list-in-r4). The table outlives the loader; the kernel copies it, and refuses more than 160 modules.
3. **Preload.** The first 32-bit word decides the kind of file (next section). Sizes are summed up, nothing is copied yet.
4. **Layout.** Now all sizes are known, and the areas can be placed.
5. **Load.** Sections are copied and relocated.
6. **Symbols.** The loader needs `HAL_start` (or `_start`), `HAL_serial_putchar`, `HAL_serial_getchar` and `HAL_BootArea` from the kernel's ELF symbol table. If the kernel also has the optional symbol `HAL_RODataSize`, the loader stores the size of the read-only area there.
7. **Hand-over.** It fills a structure in the kernel's data and jumps.

<img src="assets/loader_sections_to_areas.svg" width="980" alt="Four files in list order on the left; their code goes to the area at 0x01800000, their constants to 0x02000000, their data and the wrapped text file to 0x02120000, so the kernel's three sections move by three different distances">

*Follow the kernel from left to right: its three sections end up in three areas, each moved by a different distance. Four of the 47 modules are drawn.*[^sections]

The loader goes over the files twice because the code and the constants of **all** modules are gathered in common areas, and the read-only area can start only where the code area ends. Not every module has all kinds of sections: `diskboot.kmod` has no `.data`, only `.sbss` and `.bss`, and `p5020sata.device.kmod` keeps a RomTag in `.data`. Within each area the order is that of the list, which decides the [start order of residents with equal priority](resident_modules.md#the-three-passes). The benefit of common areas comes later: the kernel sets the rights of each area with one mapping, see [Kernel Cold Start](kernel_coldstart.md).

### Module Types: ELF, HUNK and Data Files

| First word | Kind | Treatment |
|---|---|---|
| 0x7F454C46 | ELF | `.text` to the code area, `.rodata` to the read-only area, `.data` and `.bss` to the data area |
| 0x000003F3 | AmigaDOS HUNK | accepted for PowerPC code, placed in the data area; 68k files are refused |
| anything else | data file | wrapped in a RomTag |

All modules of the examined list are ELF except one, `diskboot.config`, which is a text file. It takes the third path, a small mechanism that you can use for your own data. The loader builds a `struct Resident` in front of the file contents. `rt_Name` is the file name without the path, and `rt_Init` points at the contents:

```c sdk=exec/resident.h
struct Resident
{
    uint16            rt_MatchWord; /* word to match on (ILLEGAL) */
    struct Resident * rt_MatchTag;  /* pointer to the above */
    APTR              rt_EndSkip;   /* address to continue scan */
    uint8             rt_Flags;     /* various tag flags */
    uint8             rt_Version;   /* release version number */
    uint8             rt_Type;      /* type of module (NT_XXXXXX) */
    int8              rt_Pri;       /* initialization priority */
    CONST_STRPTR      rt_Name;      /* pointer to node name */
    CONST_STRPTR      rt_IdString;  /* pointer to identification string */
    APTR              rt_Init;      /* pointer to init code */
};
```

The flags are 0, so exec never tries to run it. Any later module finds the file with `FindResident()` and needs no file system. Four such modules are known:[^data]

- `diskboot.config` is the list of disk drivers for `diskboot`, see [The DOS Boot](dos_boot.md).
- `BootDevice` is a text file with a DOS device name, which the boot menu takes as the preferred device. The name of the module is case-sensitive.
- `BootRAD.adf` is a disk image for ramdrive.device, which offers it as the bootable device `BOOTRAD`, unit 100 with boot priority −8. The name is case-sensitive. The documentation allows images of 1440K and 1760K, but loader 53.8 gives a data module of this name size 0 if it is larger than 1 MiB, and skips it.
- `dtb` is a device tree. The loader itself looks for this name and passes the pointer to the kernel.

---

## Example: Read a Data Module

The program finds a wrapped data file by name and prints it. It compares `rt_Init` with `rt_EndSkip` so that it never reads past the module.

```c
#include <exec/resident.h>
#include <proto/exec.h>
#include <stdio.h>
#include <string.h>

int main(int argc, char **argv)
{
    CONST_STRPTR name = (argc > 1) ? argv[1] : "diskboot.config";
    const struct Resident *r = IExec->FindResident(name);

    if (r == NULL) {
        printf("%s: no such resident\n", name);
        return 5;
    }
    /* The loader's wrapper has no flags, type 0 and version 1. */
    if (r->rt_Flags != 0 || r->rt_Type != 0 || r->rt_Version != 1) {
        printf("%s is not a data module\n", name);
        return 5;
    }

    const char *text = (const char *)r->rt_Init;
    const char *end = (const char *)r->rt_EndSkip;
    if (text == NULL || end <= text)
        return 10;

    printf("%s: RomTag %p, contents %p, %ld bytes\n", name, r, text,
           (long)(end - text));
    fwrite(text, 1, strnlen(text, (size_t)(end - text)), stdout);
    return 0;
}
```

Without an argument it prints the 442 bytes of `diskboot.config`. The first lines, from the emulated X5000:

```text
diskboot.config: RomTag 0x2389800, contents 0x238982c, 442 bytes
; $VER: diskboot.config 53.9 (26.02.2014)
;
; Device unit flags:
;  1  = mount HD
```

The test for flags, type and version is a heuristic. Nothing in the tag says "this was a data file".

---

## When to Change the Kicklayout

| Situation | Kicklayout? | Reason |
|---|---|---|
| driver for the controller of the boot disk | yes | dos.library cannot read anything before it runs |
| graphics driver for the boot display | yes | `Graphics Startup` runs at priority 63, before the screen and input modules |
| debug kernel | yes, as a second `LABEL` | the kernel is a module |
| newer version of a library that is a Kickstart module | yes | the copy in memory wins: `OpenLibrary()` accepts any version that is high enough, so a file in `LIBS:` is not even looked at |
| library that is not in the kicklayout | no | `ramlib` loads it from `LIBS:` |
| driver for a second controller or a network card | no | disk-based drivers can be replaced without a reboot into another Kickstart |

Every module costs load time through the firmware's disk driver and space in the 8 MiB code area, whether it is used or not.

---

## Best Practices

1. Leave the working `LABEL` alone and put every experiment into a copy of it.
2. Separate groups with a line that contains only `;`.
3. Keep the kernel as the first `MODULE`.
4. Set `amigaboot_quiet` to `N` before the first test, so that the menu appears.
5. Add only what must run before the boot volume is mounted; load the rest from disk.
6. Keep an eye on the size of the code: 8 MiB for all modules together.
7. After an update, compare the list with your own changes.

---

## Pitfalls

### 1. The Empty Line for Readability

```text
; Wrong
MODULE Kickstart/ramlib.kmod

MODULE Kickstart/graphics.library.kmod
```

The first configuration ends after `ramlib.kmod`. `graphics.library` and everything below it are lost. Use a line with only `;` as separator, as the delivered file does:

```text
; Right
MODULE Kickstart/ramlib.kmod
;
MODULE Kickstart/graphics.library.kmod
```

### 2. The Only Configuration

If you replace `Kickstart/kernel` by a test version in the only `LABEL` and it fails, you have no way back: loader errors happen before AmigaOS, so there is no shell to undo the change. Make [a second `LABEL`](#adding-a-second-configuration), or a second bootable partition with its own `Kickstart` drawer.

### 3. The File Name with the Wrong Case

Amiga file systems ignore case, and the kicklayout relies on it. The file on the examined volume names `SmartFileSystem`, while the file on disk is `SmartFilesystem`. Copy the drawer to a case-sensitive file system for a build or an emulator, and the module is missing. Tools that parse a kicklayout must compare names without case.

### 4. The Stripped Module

A strip tool that removes relocations saves space and makes the module useless. The loader needs the `.rela` sections of every module, since no module runs at its link address, and it needs a few symbols of the kernel. Remove only debug information and keep the relocations. A module built with the commands of the guides in this base has the right form as it is: the compiler driver passes `-q` (`--emit-relocs`) to the linker by default, and `ppc-amigaos-strip --strip-debug`, like plain `ppc-amigaos-strip`, keeps the relocations ([ELF Executables](../04_executables/elf_executables.md#pitfalls)). Only `strip -R .rela.text` and tools of other ELF systems remove them. That such a file is accepted follows from the format; we have not put a module of our own into a kicklayout.

---

## Compared with AmigaOS 3.x and Linux

| | AmigaOS 4 | AmigaOS 3.x | Linux[^others] |
|---|---|---|---|
| Form of the core | separate relocatable files | one ROM image | one kernel image, plus loadable modules |
| List of the parts | `Kickstart/kicklayout`, a text file | fixed when the ROM was built | kernel configuration; list of modules in the initial RAM disk |
| Linked | at every boot, by the loader | once, at the factory | kernel when it is built, modules when they are loaded |
| Addresses | depend on the list | the same in every machine with this ROM | kernel: depend on the build; modules: chosen at loading |
| Add a driver | copy a file, add a line | a ROM on the controller board, or a patch in RAM | install a module; rebuild the RAM disk if the module is needed before the root volume |
| How parts find each other | by name, through exec | by name, through exec | by exported symbols |

What this means in practice:

- **The Kickstart image is not write-protected by hardware.** It is RAM. The protection comes from the kernel's MMU entries and is effective only for the code, see [Kernel Cold Start](kernel_coldstart.md#3-mmu-code-is-protected-data-is-not).
- **There is no fixed address to patch.** A 3.x patch tool relied on known ROM addresses. Here every update or added module moves everything after it.
- **It is not an initramfs.** The modules are not files in a mounted volume. They exist only as linked sections plus RomTags, and the original file image is gone after the boot.
- **Modules are not resolved against each other.** Unlike Linux kernel modules, they have no symbol dependencies. A missing module shows up later, when somebody calls `OpenLibrary()`.

---

## FAQ

**Which file do I edit?** `Kickstart/kicklayout` on the partition from which the machine boots. A copy on another partition has no effect on this one.

**May I remove modules that I do not need?** Drivers for hardware that is not present can be commented out; the examined system does this with ten lines. Test it in a second configuration.

---

## Loader Messages

A normal boot prints none of these. Each of them except the first is followed by an endless loop, so the message is the last thing you will see:

| Message | Cause |
|---|---|
| `fdt_check_header() failed` | the boot information block points to an invalid device tree; the boot continues |
| `Loader: No modules loaded` | empty module list |
| `Loader: Failed to preload ...` | the header of a file is damaged, or the file is truncated |
| `Loader: Could not preload module list` | at least one module failed in this step, for any reason |
| `Loader: Module ... is no PPC module` | ELF file for another CPU |
| `Loader: Cannot load 68k module ...` | HUNK file with 68k code |
| `Loader: Code Area overflow` | more than 8 MiB of code |
| `Loader: Read-only Data Area overflow ...`, `Loader: Data Area overflow` | a section does not fit into its area |
| `xLoader: Reloc out of range` | a relocation does not fit its field |
| `Loader: Error loading module ...`, `Loader: Loading of modules failed` | a module could not be copied or relocated; the first message names the module and the reason |
| `Loader: Error while searching for symbols` | no kernel in the list, or a stripped one |
| `Loader: Launch() returned!?!` | the kernel returned from `HAL_start` |

---

## Memory Layout

The Kickstart image is built between memory that is already in use and memory that is used again soon after:

<img src="assets/low_memory_three_moments.svg" width="980" alt="Physical memory in three columns: raw files at the top of RAM after amigaboot; module table, loader, code, read-only and data areas after the loader; vectors, page table over the dead loader and Kickstart areas when the kernel runs, everything else free">

*Low memory at three moments: when amigaboot is done, when the loader is done, when the kernel runs.*[^moments]

amigaboot runs at 0x200000. Its heap lies between T − 96 MiB and T − 64 MiB and the raw files above that, where T is the top of the RAM that a loader may use ([Firmware and amigaboot](firmware_and_amigaboot.md#memory-use)). So the files cannot lie where the image will be built. The loader at 0x01000000 is dead after the hand-over, and the kernel puts its [page table](kernel_coldstart.md#3-mmu-code-is-protected-data-is-not) of 8 MiB there. All memory outside the kernel's own areas goes to the page pool, the raw files and the module table included.

For the examined kicklayout with its 47 modules, the loader arrives at these numbers:

| Start | Content | Used |
|---|---|---|
| 0x00003200 | module table, 47 entries of 0xE6 bytes | up to 0x00005C3A |
| 0x00FFFFF0, downward | scratch memory of the loader | |
| 0x01000000 | loader image | 26 KiB |
| 0x01800000 | code area, 8 MiB: the kernel, then the modules in list order | 0x5C35E0 bytes |
| 0x02000000 | read-only area, 0x120000 bytes: constants, strings, most RomTags | 0x11E3E0 bytes |
| 0x02120000 | data area up to 0x02400000: `.data`, `.sdata`, `.sbss`, `.bss` | 0x259A20 bytes |

They follow from three rules. The **code area** starts at 0x01800000, and its size is the smallest of 512 KiB, 1, 2, 4 or 8 MiB that is large enough. The **read-only area** follows directly and is rounded up to 64 KiB. **Read-only plus data** together take a power of two of at least 1 MiB, here 4 MiB.

The first rule has a limit that you can hit: **8 MiB of code is the maximum**, and the examined set already uses 5.8 MiB. The layout step does not check whether more is needed. The message `Loader: Code Area overflow` comes from the next step, when a section no longer fits.

You can find the result in a running system. The RomTag of the kernel is at 0x02000000, the one of dos.library at 0x02028ED4, both in the read-only area, and the wrapped `diskboot.config` is at 0x02389800 in the data area. That system loads 48 modules, so its numbers differ from the table: the debug kernel stands in place of the kernel, and the emulator adds one line to the list, the driver for its graphics card. The debug kernel is larger, so the data area starts at 0x02140000 instead of 0x02120000.[^moments]

The fields of one entry of the module table, which map an address to a module in a memory dump, are listed in [The Loader Contract](loader_contract.md#one-entry-of-the-module-table).

---

## Relocation

If a crash log gives you an address inside the kernel, this is the section you need. The kernel file is linked for 0x01000080, an address the loader itself occupies, so everything moves, and each area has its own distance between link address and run address:

| Section | Linked at | Loaded at | Distance |
|---|---|---|---|
| `.text` | 0x01000080 | 0x01800000 | +0x007FFF80 |
| `.rodata` | 0x01069000 | 0x02000000 | +0x00F97000 |
| `.data` to `.bss` | 0x01083000 | 0x02120000 | +0x0109D000 |

To translate a crash address into a place in the file, subtract the distance of the right section, not a single base address. The table belongs to the kernel 53.89 (not the debug kernel) at the first position. For any other module or list, the distances are different.

For another module, the log of the debug kernel helps: the resident `modules` prints for each file the lines `Code:`, `ROData:` and `Data:` with the addresses at which its sections begin. The decision is always the same:

```mermaid
flowchart TD
    A["address from<br/>the crash log"] --> B{"in which area?"}
    B -->|"0x01800000 to<br/>0x01FFFFFF"| C["code area: .text"]
    B -->|"0x02000000 to the<br/>start of the data area"| D["read-only area: .rodata"]
    B -->|"data area to<br/>0x023FFFFF"| E["data area: .data,<br/>.sdata, .sbss, .bss"]
    B -->|"other"| X["not in the Kickstart:<br/>see the Address Map"]
    C --> F["find the module whose<br/>section contains the address"]
    D --> F
    E --> F
    F --> G["offset = address minus the<br/>start of that section in memory"]
    G --> H["address in the file = link address<br/>of that section plus the offset"]
```

Three subtractions with three different numbers, one per area: that is the whole difference to a system with one load address. In the log of 53.89 only the start addresses of the `ROData:` and `Data:` lines are usable. Their end addresses lie beyond the start of the next module.[^modlog]

The four data sections of a module move by a common distance, because small-data addressing uses 16-bit offsets from one base register. The code of all modules is within 8 MiB, so a relative branch (24-bit field, ±32 MiB) between modules would fit; modules nevertheless call each other through interfaces only.

---

## The Hand-Over to the Kernel

The loader passes almost nothing in registers. It writes what the kernel needs into a structure inside the kernel's own data, and then jumps:

```mermaid
sequenceDiagram
    participant A as amigaboot
    participant L as loader
    participant H as HAL_BootArea
    participant K as HAL_start
    A->>L: r4 list, r5 boot info, r6 command line
    L->>H: code, data and module table addresses
    L->>H: RAM size, CPU and bus clock
    L->>H: copy of the command line
    L->>K: r3 = pointer to four words, r4 = 0x1111
    L->>K: r5:r6 = "FDTVALID", r7 = device tree or 0
```

r3 points to four words on the loader's stack: memory base, memory size, CPU clock and bus clock, copied from the boot information block. `HAL_start` of kernel 53.89 reads neither r3 nor r4, so a program that enters the kernel in place of the loader need not provide them; what it must provide is `HAL_BootArea`.

Most of what the kernel learns about the machine is in `HAL_BootArea`. The structure has no public header. Use it to read a crash dump, not as an API. The table has the fields that matter; the complete structure with every offset, also those that are zero or unknown, is in [The Loader Contract](loader_contract.md#hal_bootarea).

| `HAL_BootArea` offset | Content |
|---|---|
| +0x000, +0x004 | addresses of the kernel's serial output and input functions |
| +0x014, +0x018 | start and end of the code area |
| +0x01C, +0x020 | start of the read-only data area, end of the used part of the data area |
| +0x028, +0x02C | module table address and number of entries |
| +0x034 | RAM size |
| +0x044 | command line, 256 bytes |
| +0x14C, +0x150 | CPU clock and bus clock in Hz |

The two registers with the text `FDTVALID` look like a guard: a kernel started by an older loader would find garbage there and ignore r7. That is our reading, not a documented purpose. If a module list has no `dtb` entry, r7 is 0. That is the case in the [direct boot of the emulator](loader_contract.md#the-direct-boot-of-the-emulator), which enters the loader without U-Boot and amigaboot, while amigaboot 53.21 adds such an entry.

---

## What Is Not Known

- The constant 0x1111 in r4 at `HAL_start`. The kernel's use of it was not found.
- Offsets +0x24, +0x30 and +0x144 of `HAL_BootArea`: the loader writes them, a use in the kernel was not found.
- The option `PUBMEM=` on the command line is parsed by loader 53.8, but no later code reads the result. What it was meant for is not documented.

---

## References

- x5000-emu, `docs/os4-boot-chain.md` §4.2, §5 (loader disassembly and simulation), §8.7 (file name case)
- `Kickstart/kicklayout` 53.10 of AmigaOS 4.1 FE for the X5000: the file of the examined volume and the one on the disc (`System/Kickstart/kicklayout`); Kicklayouts of the discs for Sam460ex, Pegasos II and Classic
- `Documentation/bootmenu.doc` 53.10 (`BootDevice` module), `Documentation/Kickstart/ramdrive_dev.doc` (`BootRAD.adf` module)
- SDK 54.25: `exec/resident.h`; `exec.doc` (`FindResident`, `OpenLibrary`)
- Resident list of the running system, read from `ExecBase`

## See Also

- [Boot Overview](boot_overview.md)
- [Firmware and amigaboot](firmware_and_amigaboot.md)
- [The Loader Contract](loader_contract.md): file list, boot information block, module table entry and `HAL_BootArea` field by field
- [Kernel Cold Start](kernel_coldstart.md)
- [Resident Modules](resident_modules.md)
- [Module Versions](../15_references/module_versions.md)

[^loader]: What this article says about the loader comes from the disassembly of loader 53.8 and a simulation that executed it, both in x5000-emu, `docs/os4-boot-chain.md` §5.
[^lists]: The file on a system volume used in the emulated X5000, compared with `System/Kickstart/kicklayout` of the X5000 disc. The tables of other machines come from the Final Edition discs.
[^sections]: Kernel 53.89, not the debug kernel. Sections and order from the files, distances from the simulated loader.
[^modlog]: Log of the debug kernel 53.89 on the emulated X5000, `debuglevel=7`: the kernel has `Code: 0x01800000 - 0x0189F220`, the next module starts its code at 0x0189F220. For `FastFileSystem` the log prints `ROData: 0x02018400 - 0x02382E00`, although the next module's read-only section starts at 0x02018900. The ranges of the areas are those of the [memory layout](#memory-layout).
[^data]: `BootDevice` from `bootmenu.doc`, `BootRAD.adf` from `ramdrive_dev.doc` of AmigaOS 4.1 FE; the limit of 1 MiB from the disassembly of loader 53.8, where `dtb` was found too.
[^moments]: First column: amigaboot 53.21, disassembly. Second: simulated loader 53.8 with 47 modules. Third, and the addresses in the running system: emulated X5000, debug kernel 53.89 with 48 modules. The 48th module: the emulator's start script enables the line of `ATIRadeon.chip` for its emulated card (x5000-emu, `docs/os4-boot-chain.md` §4.3).
[^others]: For 3.x: [memory map of the A3000](http://amigadev.elowar.com/read/ADCD_2.1/Hardware_Manual_guide/node00D4.html), [drivers in the ROM of a board](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node041B.html), [changes of V44](https://www.codewiz.org/projects/amiga/V44_Changes/V44_Changes_guide/node0012.html) for modules loaded into RAM, and [`FindResident()`](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node0209.html). For Linux: [building modules](https://docs.kernel.org/kbuild/modules.html), [initramfs](https://docs.kernel.org/filesystems/ramfs-rootfs-initramfs.html), [initrd](https://docs.kernel.org/admin-guide/initrd.html), [modprobe(8)](https://man7.org/linux/man-pages/man8/modprobe.8.html) and [depmod(8)](https://man7.org/linux/man-pages/man8/depmod.8.html).
