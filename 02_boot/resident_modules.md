[← Home](../README.md) · [Boot Sequence](README.md)

# Resident Modules

> **Type**: reference
> **Applies to**: AmigaOS 4.1 FE on the AmigaOne X5000 (exec 53.89, a kicklayout with 48 modules, among them the debug kernel and three files of Enhancer Software); totals for three other machines

## Overview

A resident module is a piece of code or data that announces itself with a `struct Resident`, also called RomTag, declared in `exec/resident.h`. At boot, exec scans the Kickstart areas, collects the tags in the array `ExecBase->ResModules`, and starts them in three passes. This article lists all 87 residents of a running X5000 system in start order, with priority, flags, version and role. How the Kickstart gets into memory is described in [Kicklayout and Loader](kicklayout_and_loader.md); what happens before the first pass in [Kernel Cold Start](kernel_coldstart.md).

The list was read from a running system, and the order was checked against the boot log `[Live]`. The board was emulated. The modules are the real ones, but a real board has a boot card and a Radeon HD card, so `bootsd.resource`, nonvolatile.library and the graphics drivers behave differently there.

## The Structure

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

The structure is 26 bytes long. The header packs it to 2-byte alignment (`#pragma pack(2)`), as on the 68k, so the pointers after `rt_MatchWord` are not aligned to 4 bytes.

| Flag | Value | Meaning |
|---|---|---|
| `RTF_AUTOINIT` | 0x80 | `rt_Init` points to data from which exec creates a library or device |
| `RTF_NATIVE` | 0x20 | `rt_Init` is PowerPC code; without it, exec assumes 68k code |
| `RTF_GRAPHICS` | 0x08 | used by graphics.library; no resident in this list has it |
| `RTF_AFTERDOS` | 0x04 | start in the pass after dos.library is up |
| `RTF_SINGLETASK` | 0x02 | start before multitasking |
| `RTF_COLDSTART` | 0x01 | start in the main pass |

## The Three Passes

```mermaid
flowchart LR
    S["Scan:<br/>87 RomTags"] --> A["SINGLETASK<br/>120 to 105"]
    A -->|"StartExec"| B["COLDSTART<br/>127 to -60"]
    B -->|"strap starts dos.library"| C["AFTERDOS<br/>127 to -127"]
    C --> D["Startup-Sequence"]
    B -.->|"FindResident(),<br/>OpenLibrary()"| E["on demand:<br/>no pass flag"]
    C -.-> E
```

| Pass | Runs on | Residents | May use |
|---|---|---|---|
| SINGLETASK | no task | 5, of which 4 start here | memory, no signals |
| COLDSTART | `exec.task` | 58 | everything started before, no dos.library |
| AFTERDOS | the initial CLI process `[AutoDoc]` | 9 | dos.library; disk-based libraries once `ramlib` runs |
| none | the caller | 16 | depends on the caller |

<img src="assets/resident_priority_ladder.svg" width="980" alt="All 87 residents on a priority axis from 127 to -128, in four columns: SINGLETASK, COLDSTART, AFTERDOS and no pass flag. The COLDSTART column ends with strap at -60, after a cluster of nine disk and USB modules at -46; only the AFTERDOS residents below ramlib at -99 may use LIBS:.">

*The tables of this article as a picture. The green areas are the recommended priorities for own modules, see [Choosing Flags and Priority](#choosing-flags-and-priority-for-a-new-module). Emulated X5000, exec 53.89 `[Live]`.*

Within a pass:

1. The **higher priority** starts first. The full range is −128 to 127.
2. **Equal priority: the lower address of the RomTag** starts first. In the array of this system the rule holds without exception `[Live]`. The address depends on two things: the loader places modules in the order of the kicklayout, but all read-only sections come before all data sections ([picture](kicklayout_and_loader.md#what-the-loader-does)). A RomTag in `.data` therefore follows every equal one in `.rodata`. `p5020sata.device launch` shows it: its file stands **before** the USB modules in the kicklayout, its tag is at 0x02398B80 in the data area, and it starts after them.
3. For two tags with the **same name**, only one stays in the array: the one with the higher version, then the higher priority, then the later one `[AutoDoc]`.

If an init function crashes, the last `Initializing` line of the boot log names it.

## SINGLETASK Pass

| Priority | Resident | Version | Flags | Kickstart file | Role |
|---|---|---|---|---|---|
| 120 | `flush.resident` | 53.1 | 0x22 | `kernel` | allocates the buffer used to flush caches |
| 110 | `expansion.library` | 53.1 | 0xA2 | `kernel` | expansion library; holds the list of boot nodes |
| 106 | `post reset code of timer.device` | 53.2 | 0x22 | `timer.device.kmod` | timer work right after a reset |
| 105 | `exec.library` | 53.89 | 0x22 | `kernel` | `StartExec`: interrupts, scheduler, first task; multitasking on |

One more resident carries this flag: `uhci_early_stop`, priority 102. It has both pass flags (0x23). exec.library at priority 105 does not return to this pass, so the resident starts in the next one `[Live]`.

## COLDSTART Pass

| Priority | Resident | Version | Flags | Kickstart file | Role |
|---|---|---|---|---|---|
| 127 | `Shutdown Handler` | 53.1 | 0x21 | `kernel` | interrupt server of the power button (virtual IRQ 20) |
| 105 | `diag init` | – | 0x21 | `kernel` | scans PCI Express, lists the cards and their addresses |
| 104 | `newlib.library` | 53.36 | 0xA1 | `newlib.library.kmod` | C library of native programs |
| 103 | `utility.library` | 54.1 | 0x21 | `kernel` | tags, hooks, dates |
| 102 | `uhci_early_stop` | 53.1 | 0x23 | `uhci.usbhcd` | stops USB 1 controllers that the firmware left running |
| 90 | `idle.task` | 53.1 | 0x21 | `kernel` | adds the idle task |
| 90 | `emusetup hack` | 53.1 | 0x21 | `kernel` | looks for a Radeon card |
| 90 | `emulator.resource` | 53.1 | 0x21 | `kernel` | interface to the 68k emulation |
| 90 | `memdebug.resident` | 52.2 | 0x21 | `kernel` | memory debugging support |
| 89 | `async_serial_debug.resident` | 53.1 | 0x21 | `kernel` | asynchronous serial debug output |
| 80 | `FileSystem.resource` | 53.1 | 0x21 | `FileSystem.resource.kmod` | registry of file systems by DOS type; adds `filesystem` (FFS, Fast File System) |
| 79 | `CDFileSystem` | 53.4 | 0x21 | `CDFileSystem` | registers the CD and DVD file system |
| 79 | `SmartFilesystem` | 1.293 | 0x21 | `SmartFileSystem` | registers SFS (Smart File System) |
| 75 | `i2c.resource` | 53.2 | 0x21 | `kernel` | access to the I²C buses |
| 70 | `battclock.resource` | 54.1 | 0x21 | `battclock.resource.kmod` | battery-backed clock on the I²C bus |
| 65 | `CardPatch` | – | 0x21 | `RadeonHD.chip` | replaces two methods of PCIGraphics.card before the graphics start-up, see [Radeon HD and RX Drivers](../06_graphics/radeon_hd_and_rx_drivers.md#how-the-driver-gets-hold-of-the-card) |
| 64 | `timer.device` | 53.2 | 0x21 | `timer.device.kmod` | timers; reads the clock |
| 64 | `ohci_early_stop` | – | 0x21 | `ohci.usbhcd` | as `uhci_early_stop`, for OHCI |
| 64 | `ehci_early_stop` | – | 0x21 | `ehci.usbhcd` | as `uhci_early_stop`, for EHCI (USB 2.0) controllers |
| 63 | `Graphics Startup` | 54.226 | 0x21 | `graphics.library.kmod` | graphics.library, graphics card driver, boot picture |
| 62 | `bootsd.resource` | 54.5 | 0x21 | `bootsd.resource.kmod` | raw access to the boot card; found none in the emulator |
| 62 | `graphicsPPC_PIV_support` | 52.1 | 0x21 | `graphics.library.kmod` | Picasso IV support |
| 60 | `newmemory.resource` | 52.2 | 0x21 | `kernel` | memory services |
| 60 | `pager.resource` | 52.1 | 0x21 | `kernel` | paging of virtual memory |
| 60 | `nonvolatile.library` | 54.2 | 0xA1 | `nonvolatile.library.kmod` | firmware variables; refuses without a boot card |
| 46 | `keymap.library` | 53.9 | 0xA1 | `keymap.library.kmod` | keyboard maps |
| 45 | `keyboard.device` | 53.12 | 0xA1 | `keyboard.device.kmod` | keyboard events |
| 44 | `reset handler of timer.device` | 53.2 | 0x21 | `timer.device.kmod` | callback for a reset |
| 40 | `input.device` | 53.5 | 0xA1 | `input.device.kmod` | input event task |
| 25 | `ramdrive.device` | 52.6 | 0xA1 | `ramdrive.device.kmod` | RAM disk that survives a reset |
| 20 | `ramdrive boot unit` | – | 0x21 | `ramdrive.device.kmod` | boot node for a `BootRAD.adf` image, if one was loaded |
| 10 | `intuition.library` | 54.26 | 0xA1 | `intuition.library.kmod` | screens, windows, gadgets |
| 9 | `Intuition Patches` | – | 0x21 | `graphics.library.kmod` | graphics card support inside Intuition |
| 5 | `NGFileSystem` | 54.34 | 0x21 | `NGFileSystem` | registers NGFS |
| 5 | `console.device` | 53.99 | 0xA1 | `console.device.kmod` | text output in windows |
| 0 | `acpi.resource` | 53.4 | 0x21 | `kernel` | power management functions |
| 0 | `elf.library` | 53.27 | 0xA1 | `elf.library.kmod` | loads native programs |
| 0 | `hunk.library` | 53.4 | 0xA1 | `hunk.library.kmod` | loads 68k programs |
| 0 | `GFX PA6T DMA` | – | 0x21 | `graphics.library.kmod` | DMA for the CPU of the AmigaOne X1000; nothing to do here |
| 0 | `usbresource.library` | 53.14 | 0xA1 | `usbresource.library` | USB services for drivers |
| −35 | `syscheck` | 53.1 | 0x21 | `bootmenu.kmod` | part of the boot menu file; purpose not known |
| −40 | `romboot` | 52.3 | 0x21 | `strap.kmod` | second RomTag of the strap file; its strings name `DF0`, `FD0` and floppy drivers |
| −45 | `diskboot` | 53.11 | 0x21 | `diskboot.kmod` | opens the drivers in `diskboot.config` and mounts their partitions |
| −45 | `mounter.library` | 53.19 | 0xA1 | `mounter.library` | reads partition tables of announced disks |
| −46 | `mediaboot` | 53.19 | 0x21 | `mounter.library` | mounts static devices only if diskboot is absent |
| −46 | `bootmouse.usbfd` | 53.3 | 0xA1 | `bootmouse.usbfd` | USB mouse |
| −46 | `bootkeyboard.usbfd` | 52.3 | 0xA1 | `bootkeyboard.usbfd` | USB keyboard |
| −46 | `hub.usbfd` | 53.10 | 0xA1 | `hub.usbfd` | USB hubs |
| −46 | `massstorage.usbfd` | 53.83 | 0xA1 | `massstorage.usbfd` | USB sticks and disks |
| −46 | `uhci.usbhcd` | 53.13 | 0xA1 | `uhci.usbhcd` | USB 1 controllers (UHCI) |
| −46 | `ohci.usbhcd` | 53.21 | 0xA1 | `ohci.usbhcd` | USB 1 controllers (OHCI) |
| −46 | `ehci.usbhcd` | 53.24 | 0xA1 | `ehci.usbhcd` | USB 2 controllers; the on-chip ones on this board |
| −46 | `p5020sata.device launch` | – | 0x21 | `p5020sata.device.kmod` | starts the driver of the on-chip SATA ports |
| −48 | `usbsys.device` | 53.14 | 0xA1 | `usbsys.device` | the USB stack |
| −49 | `USB boot point delay` | – | 0x21 | `usbsys.device` | waits, so that the controllers started by `usbsys.device` can find USB disks |
| −50 | `bootmenu` | 53.12 | 0x21 | `bootmenu.kmod` | early startup menu; chooses the boot device |
| −55 | `alert.hook` | – | 0x21 | `kernel` | displays alerts |
| −60 | `strap` | 53.4 | 0x21 | `strap.kmod` | finds the boot node, starts dos.library |

The groups are easy to see. From 105 down to 60 come services and hardware access, from 46 to 0 the user interface and the program loaders. Everything below 0 deals with finding a disk. The gap at −35 to −60 is where a driver for a boot device belongs: after the services it needs, before `strap` at −60.

## AFTERDOS Pass

| Priority | Resident | Version | Flags | Kickstart file | Role |
|---|---|---|---|---|---|
| 127 | `newlib stdio` | 53.36 | 0x24 | `newlib.library.kmod` | standard I/O part of newlib |
| 120 | `reaper.task` | 53.1 | 0x24 | `kernel` | adds the Grim Reaper task for crashed programs |
| 0 | `env-handler` | 54.5 | 0x24 | `env-handler.kmod` | `ENV:` handler |
| 0 | `petunia.library` | 53.6 | 0xA4 | `petunia.library.kmod` | 68k just-in-time emulation |
| −10 | `appdir-handler` | 53.158 | 0x24 | `dos.library.kmod` | `APPDIR:` handler, inside dos.library |
| −99 | `ramlib` | 53.19 | 0x24 | `ramlib.kmod` | loads libraries and devices from disk |
| −100 | `modules` | 52.2 | 0x24 | `kernel` | writes the list of Kickstart modules and their addresses to the log |
| −110 | `ram handler` | 53.172 | 0x24 | `ram-handler.kmod` | `RAM:` handler |
| −127 | `newlib locale` | 53.36 | 0x24 | `newlib.library.kmod` | locale part of newlib; first libraries from disk |

**Sources disagree** about `ramlib`. Its autodoc describes it as the first module of this pass. In the measured system it is the sixth, after the residents with priorities 127, 120, 0, 0 and −10 `[Live]`. The practical rule stays valid: a resident in this pass with a priority above −99 cannot open libraries from disk. `newlib locale` at −127 can, and it is the first to do so in the log.

## Residents without a Pass Flag

| Priority | Resident | Version | Flags | Kickstart file | Role |
|---|---|---|---|---|---|
| 0 | `diskcache.library` | 3.31 | 0xA0 | `diskcache.library.kmod` | block cache for file systems |
| 0 | `Picasso96API.library` | 54.18 | 0xA0 | `graphics.library.kmod` | Picasso96 programming interface |
| 0 | `PCIGraphics.card` | 53.15 | 0xA0 | `PCIGraphics.card` | finds PCI graphics cards |
| 0 | `diskboot.config` | – | 0x00 | `diskboot.config` | data file with a list of disk drivers |
| −81 | `filesystem` | 53.2 | 0x20 | `FastFileSystem` | FFS and OFS; found by dos.library as the default file system |
| −120 | `kdebug.resident` | 52.2 | 0x20 | `kernel` | kernel debugger; not started in the observed boot |
| −120 | `dos.library.ppc` | 53.158 | 0x20 | `dos.library.kmod` | dos.library, started by strap |
| −120 | `dos.library` | 53.158 | 0x00 | `dos.library.kmod` | 68k entry of dos.library |
| −120 | `gadtools.library` | 53.7 | 0xA0 | `gadtools.library.kmod` | gadgets and menus |
| −121 | `con-handler` | 53.78 | 0x20 | `con-handler.kmod` | `CON:` and `RAW:` handler |
| −122 | `shell` | 53.15 | 0x20 | `shell.kmod` | the shell |
| −128 | `kernel` | 53.89 | 0x20 | `kernel` | identifies the kernel version |
| −128 | `structure allocator` | – | 0x00 | `kernel` | marker; flags 0 |
| −128 | `bootimage` | 53.4 | 0x00 | `bootimage` | pictures of the boot screen |
| −128 | `RadeonHD.chip` | 2.22 | 0xA0 | `RadeonHD.chip` | driver for Radeon HD cards; not used in the observed boot |
| −128 | `ATIRadeon.chip` | 53.29 | 0xA0 | `ATIRadeon.chip` | driver for older Radeon cards |

Exec never starts these by itself. Somebody asks for them:

| Resident | Started by | Evidence |
|---|---|---|
| `PCIGraphics.card`, `ATIRadeon.chip` | `Graphics Startup` | log lines 504 and 512, within its init `[Live]` |
| `dos.library.ppc` | `strap` | `FindResident()` followed by its init `[Live]` |
| `filesystem`, `con-handler`, `shell` | dos.library | three `FindResident()` calls at its start `[Live]` |
| `diskcache.library` | the SFS process of the first partition | log `[Live]` |
| `gadtools.library`, `Picasso96API.library` | programs of the Startup-Sequence | log `[Live]` |
| `diskboot.config` | `diskboot` | log `[Live]` |

How a library in this table comes to life depends on the time. Once `ramlib` has patched `OpenLibrary()`, a failed search in memory is followed by a search among the residents, then on disk: the log shows `Library "gadtools.library" not found`, then `Found resident module gadtools.library`, then its init `[Live]`. Before that, `OpenLibrary()` finds only libraries that are already initialized: the log has `Library "elf.library" not found` while its resident was present but had not started `[Live]`, and the caller must use `FindResident()` and `InitResident()` itself, as `strap` and `Graphics Startup` do.

## On Other Machines

The structure and the rules hold on all machines that were examined. The array was sorted by priority and then by RomTag address without exception on each of them `[Live]` (emulated):

| System | Total | SINGLETASK | COLDSTART | AFTERDOS | No pass flag |
|---|---|---|---|---|---|
| X5000, 53.89 | 87 | 5 | 58 | 9 | 16 |
| X5000, 54.30 | 97 | 5 | 67 | 8 | 18 |
| Pegasos II, 54.30 | 95 | 5 | 62 | 10 | 19 |
| Sam460ex, 54.30 | 96 | 5 | 63 | 10 | 19 |
| Classic A4000, 53.70 | 119 | 4 | 60 | 13 | 42 |

- **Common part.** The four residents that start before multitasking, with priorities 120, 110, 106 and 105, and the end of the COLDSTART pass from `syscheck` (−35) to `strap` (−60) are the same everywhere, except for the disk and USB drivers.
- **Hardware.** The difference is in the drivers: `openfirmware.resource` and `peg2ide.device` on the Pegasos II, `sam460sata.device` on the Sam460ex, `cia.resource`, `trackdisk.device`, `scsi.device` and `cybppc.device` on Classic.
- **68k residents.** 30 of the residents on Classic have no `RTF_NATIVE`. In the X5000 list above only `dos.library` and three data modules or markers lack it.
- **`mounter.library`** was a Kickstart module on the X5000 and on Classic, but not in the Pegasos II and Sam460ex systems. There `diskboot` adds the boot nodes.
- **Three residents that exec cannot find.** The X5000 kernels contain `pager launch`, `pager backend init` and `page_sweeper launch` with the match word 0x0000, so they are missing from the list (54.30: 0x0107752E, 0x010775BA and 0x01077476) `[RE]`. On the other three machines they are valid and start. See [Memory System Internals](../03_exec/memory_system_internals.md#descriptors).

## Example: Print the List

The program prints all residents with a flag from the command line, or all of them. It reads the array only and changes nothing.

```c
#include <exec/execbase.h>
#include <exec/resident.h>
#include <proto/exec.h>
#include <stdio.h>
#include <stdlib.h>

static const char *pass_name(uint8 flags)
{
    if (flags & RTF_SINGLETASK) return (flags & RTF_COLDSTART) ? "SC" : "S ";
    if (flags & RTF_COLDSTART)  return " C";
    if (flags & RTF_AFTERDOS)   return "A ";
    return "- ";
}

int main(int argc, char **argv)
{
    uint8 mask = (argc > 1) ? (uint8)strtoul(argv[1], NULL, 0) : 0;
    uint32 *tag = (uint32 *)((struct ExecBase *)SysBase)->ResModules;

    while (tag != NULL && *tag != 0) {
        if (*tag & 0x80000000UL) {              /* link to the next array */
            tag = (uint32 *)(*tag & 0x7FFFFFFFUL);
            continue;
        }
        const struct Resident *r = (const struct Resident *)*tag++;
        if (mask != 0 && !(r->rt_Flags & mask))
            continue;
        printf("%4d %s 0x%02X v%-3u %s\n", r->rt_Pri, pass_name(r->rt_Flags),
               r->rt_Flags, r->rt_Version,
               r->rt_Name != NULL ? r->rt_Name : "(no name)");
    }
    return 0;
}
```

Output for the argument `0x04`, the AFTERDOS pass `[Live]`:

```text
 127 A  0x24 v53  newlib stdio
 120 A  0x24 v53  reaper.task
   0 A  0x24 v54  env-handler
   0 A  0xA4 v53  petunia.library
 -10 A  0x24 v53  appdir-handler
 -99 A  0x24 v53  ramlib
-100 A  0x24 v52  modules
-110 A  0x24 v53  ram handler
-127 A  0x24 v53  newlib locale
```

To look up one module, use `FindResident(name)`. The newer `FindResidentTags()` is declared in the SDK 54.25 headers but does not exist in exec 53.89: the interface object ends before it, and calling it from a program crashes. exec 54.30 and 54.57 have it `[Live]`. See [Interface Catalog](../15_references/interface_catalog.md) for the check.

## Choosing Flags and Priority for a New Module

| Module | Flags | Priority |
|---|---|---|
| driver for a boot disk | `RTF_COLDSTART`, `RTF_NATIVE` | between −45 and −50, after `mounter.library` |
| library that others open | `RTF_AUTOINIT`, `RTF_NATIVE`, no pass flag | −120 by convention |
| hardware that must be silenced early | `RTF_COLDSTART`, `RTF_NATIVE` | above 63, before `Graphics Startup` |
| handler or service that needs dos.library | `RTF_AFTERDOS`, `RTF_NATIVE` | −100 and below |

The two conventions, −120 without a class and −100 downward for `RTF_AFTERDOS`, come from the autodoc of `InitCode` `[AutoDoc]`. The system itself does not follow them everywhere: `PCIGraphics.card` has 0, `petunia.library` starts at 0.

## Pitfalls

### 1. Forgetting `RTF_NATIVE`

**Wrong**: `.rt_Flags = RTF_COLDSTART` in a PowerPC module.

**Why**: exec takes `rt_Init` for 68k code and tries to emulate PowerPC instructions.

**Right**: `RTF_NATIVE | RTF_COLDSTART`.

### 2. A driver at priority 0 that announces its units

**Wrong**: put a boot disk driver at 0, because "devices are at 0".

**Why**: mounter.library starts at −45. A driver that runs earlier finds no one to announce its disk to.

**Right**: −46 like `p5020sata.device launch`, or use the priority to control the order among drivers.

### 3. Relying on the order of equals

**Wrong**: two modules at −46, where the second needs the first.

**Why**: their order follows from the RomTag addresses, that is, from the lines in the kicklayout, which users edit, and from the section in which the compiler put each tag.

**Right**: different priorities.

## What Is Not Known

- The purpose of `syscheck` and `structure allocator`.

The tables are valid for exec 53.89. The two newer systems have more residents, 97 with exec 54.30 and 99 with 54.57 instead of 87; what is present depends on the kicklayout as well. For the modules present in all three, only two priorities differ: `env-handler` moved from 0 to −111 in Update 2, and `ehci.usbhcd` from −46 to −45 in FE Update 3 `[Live]`.

## References

- `ExecBase->ResModules` of the running system, exec 53.89 `[Live]`
- Boot log of the debug kernel, `debuglevel=7` `[Live]`
- x5000-emu, `docs/os4-boot-chain.md` §7.2 and §8.4 (roles, order of an earlier run) `[RE]`
- SDK 54.25: `exec/resident.h`; `exec.doc` (`InitCode`, `InitResident`, `FindResident`); `ramlib.doc`

## See Also

- [Kernel Cold Start](kernel_coldstart.md)
- [The DOS Boot](dos_boot.md)
- [Kicklayout and Loader](kicklayout_and_loader.md)
- [Module Versions](../15_references/module_versions.md)
