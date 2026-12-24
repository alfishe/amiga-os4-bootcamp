[← Home](../README.md) · [Updates and Releases](README.md)

# Final Edition and FE Update 1 — Changes Library by Library

<!-- type: reference -->

> **Applies to**: AmigaOS 4.1 Final Edition (2014), Final Edition for the X5000 (November 2016), Final Edition Update 1 (December 2016)

## Overview

AmigaOS 4.1 Final Edition is the complete system that was published on disc in December 2014, two years after Update 6; FE Update 1 followed as an archive in December 2016, and the X5000 got a disc of its own with that level a month before. This article lists module by module what the Final Edition changed against 4.1 Update 6, how its discs differ, what FE Update 1 brought on top, and what its installer can leave undone. Package dates and prerequisites are in the [Release Matrix](release_matrix.md), the steps before in [4.0 to Update 6](os40_to_update6.md), and the step after in [What FE Update 2 Changed](../00_overview/update2_changes.md).

## Same Release Name, Different Modules

"4.1 Final Edition Update 1" does not name one set of files. On an X5000 it means a C library of 2016 and a USB stack of 2015. On every other machine the C library is from 2014, and the USB stack was five years old when the update appeared. Both systems call themselves by the same release name, and even the version number of version.library is the same; see [Newer on the X5000 Disc](#newer-on-the-x5000-disc-not-in-the-archive).

Every program linked with newlib uses the C library of the system, so an error that appears only on the X5000 may come from this difference and not from the hardware. In a bug report, give the version of the module and not only the release.

The Final Edition of 2014 was no uniform product either. The three discs compared here carry different builds of files with the same name, and one of them brings a library that the others have dropped.

## Final Edition Against 4.1 Update 6

The largest change is in graphics.library. It grew from 177 KB to 846 KB and took over rtg.library, Picasso96API and layers.library, which no longer exist as files. A tool that looks for these files, or replaces them, fails. A program that opens them by name does not notice, because `graphics.library.kmod` contains six libraries, these three among them ([The Graphics Stack](../06_graphics/graphics_stack.md)). The functions of Picasso96 continue in graphics.library under new names, see [Graphics Evolution](../06_graphics/graphics_evolution.md).

<img src="assets/graphics_four_files_to_one.svg" width="1000" alt="Left, four separate files of 4.1 Update 5: graphics.library 53.4, rtg.library 53.28, layers.library 53.7 and Picasso96API.library 53.4; right, the single file graphics.library.kmod of the Final Edition, which contains graphics.library 54.148 and the libraries rtg, layers, Picasso96API, cybergraphics and cgxvideo">

*Three files disappear from the disc, and their names live on inside the one that is left.*[^fourfiles]

The console device nearly tripled in size, and the RAM disk was rewritten. In dos, slots that were empty in 53.112 work in 53.157, so test for V53.157 or the version in the autodoc.

No change log of the Final Edition was found, so the table rests on the files alone. "Before" is the last version in any earlier package. Two years lie between, in which components were delivered one by one, so a change listed here can have reached users before December 2014.[^fe]

| Module | Before | FE 2014 | In the code |
|---|---|---|---|
| graphics | 53.4 | 54.148 | 177 KB → 846 KB: takes over rtg.library, Picasso96API and layers.library, which are gone as separate files. Slots 188 → 211: monitor data, bitmap locking, true-color pixels, pixel arrays |
| kernel | 53.34 | 53.70 | extended memory objects; Zorro RAM pager 54.1; support for G-REX bridges; more detail in crash output; the utility.library inside is now 54.1, with 12 new functions for string length, UTF-8 and UCS-4; PCI capability functions. exec `main` still has 244 slots |
| dos | 53.112 | 53.157 | slots 310 → 313; `ResolvePath`, `GetFileSystemVectorPort`, `FileHandleScan`, `WriteProtectVolumePort` get code; three more reserved slots. SDK 54.25 gives these places the names `SetCliEpilog`, `RelativePath` and `SubLock`, see [why](kernel_dos_history.md#why-the-interface-became-shorter) |
| console.device | 53.1 | 53.83 | 46 KB → 135 KB: tabs, history, menus |
| con-handler | 53.1 | 53.72 | 37 KB → 55 KB; the counterpart of the new console |
| ram-handler | 53.3 | 53.171 | rewritten as a vector-port file system with settings such as block size and memory pools; needs dos 53.95 |
| env-handler | 52.2 | 54.5 | first change since 4.0 |
| intuition | 53.35 | 54.10 | the same 234 slots |
| massstorage.usbfd | 53.13 | 53.39 | 56 KB → 76 KB: own window for mounting; recognizes NTFS, exFAT and ext2 by name |
| mounter.library | – | 53.2 | new: mounts partitions and removable media |
| bootmenu, strap | 53.3, 52.3 | 53.6, 53.4 | boot menu has a USB page and stores settings in nonvolatile memory; strap rewritten |
| PCIGraphics.card | 53.4 | 53.9 | the Radeon HD IDs remain, the card code is back to 6 KB from 23 KB |
| RadeonHD.chip | – | 0.61 | on the Sam460ex disc; before, this driver was a separate product |
| IDE and SATA drivers | 53.15 | 53.20 | – |
| usbsys, ohci | 53.12, 53.19 | 53.12, 53.19 | **unchanged since Update 4** |
| window.class, layout.gadget | 53.48, 53.19 | 54.1, 54.2 | window.class has per-window data (`WindowData`) |
| workbench | 53.49 | 53.53 | – |
| Warp3D, R200, Radeon | 53.13, 53.16, 53.15 | 53.22, 53.26, 53.21 | `W3D_SetMaxAnisotropy` |
| newlib | 53.19 | 53.30 | 885 → 910 slots |
| pthreads | 53.9 | 53.11 | 13 new slots |
| shell, petunia, elf | 53.12, 53.4, 53.18 | 53.15, 53.6, 53.19 | – |
| MUI | 20.2344 | 20.6271 | many classes of MUI 4 in new files |

New on the disc are NTFileSystem3G 53.32 with ten `ntfs…` commands, filesysbox.library 53.38, diskio.library 53.14, btree.library 53.1, bzip2.library 53.4, network drivers for RTL8139, RTL8169, VIA Rhine and 3Com cards, more AHI drivers, `Prefs/Console`, FileCompare, AutoInfo, AutoBorderSize, and the `rtg` monitor driver.

### The Three Discs of 2014 Are Not the Same

Most of the system is byte for byte identical on all three discs: dos, elf, graphics, Intuition, the consoles, the handlers, Workbench, ReAction's window and layout classes, Warp3D, MUI, the USB stack and the network stack. Only the USB host drivers for EHCI, OHCI and UHCI are missing on the Classic disc. The following files share a name and are not the same. For different hardware that can be on purpose, but for the two gadgets and the Permedia driver no reason is known; one disc simply has the older file.[^discs]

| Module | Pegasos II | Sam460ex | Classic |
|---|---|---|---|
| kernel | 53.70 "Pegasos 2 version" | 53.70 "Sam460 version" | 53.70 "Classic PowerPC" |
| newlib | 53.30, 574,912 bytes | 53.30, **574,888 bytes** | as Pegasos II |
| button.gadget | 53.19 (14.10.2014) | 53.19 | **53.18** (1.7.2014) |
| slider.gadget | 53.15 (15.10.2014) | 53.15 | **53.14** (11.12.2013) |
| audio.device | 53.3 (11.9.2014) | 53.3 | **53.2** (18.10.2009) |
| serial.device | 53.9 (14.6.2012) | 53.9 | **52.1** (23.4.2007), 68k code |
| battclock.resource | 53.1 (14.11.2011) | 53.3 (28.11.2010) | 53.1, another build |
| nvram.resource | 52.1 (11.12.2006) | 53.3 (18.5.2010) | – |
| gameport.device | 52.1 (7.12.2006) | – | 52.1, another build |
| 3DLabsPermedia2.chip | **7.30** (2.10.2011) | 7.33 (1.6.2014) | 7.33 |
| cs4281.audio (AHI) | **5.6** (12.5.2013) | 5.5 (26.7.2009) | – |

FE Update 1 brings button.gadget and serial.device to one level on all machines, but **not** slider.gadget, which it does not contain. The update also says that serial.device did not work on the Pegasos II and that setting the clock failed there. If AmiUpdate delivered nothing in between, that means serial.device 53.9 and battclock.resource 53.1.

### The Pegasos II Disc

This machine starts from Open Firmware, so its disc brings a boot program, scripts for the firmware prompt and a few drivers of its own:[^pegasos]

| File | Purpose |
|---|---|
| `amigaboot.of` 53.3 (12.1.2009) | boot program for Open Firmware, in the root of the disc. The installer copies it to the boot partition, which on the Pegasos II and X1000 is a separate one: [Boot by Machine](../02_boot/boot_by_machine.md) |
| `bootloader_prepare`, `bootloader_setup` | Forth scripts for the firmware prompt. The first creates the variables `os4_commandline`, `boota_timeout` and `os4_bootdevice` and starts the disc; the second sets `boot-device`, `boot-file` and `boot-command` for the hard disk |
| `loader.of` 53.5 (27.6.2011) | loader, the same file as in 4.1 Update 3 |
| peg2ide.device 53.20 (24.9.2014) | on-board IDE. Its settings come from a small text module, `nvram.config`; a second file, `nvram_nodma.config`, sets all transfer modes to 0 and is commented out in the Kicklayout |
| ps2.resource 52.1 | PS/2 ports |
| pegparallel.device 53.1 (9.1.2009) | parallel port |

Owners should know three more things about it. There is **no `RadeonHD.chip` on this disc**. The Sam460ex disc has a limited version of the driver, and its installer therefore switches compositing off; the Pegasos II installer tests the hardware and chooses the setting. Apart from this one line and the page about the driver, `install.py` is the same on both discs.

Then there is a leftover, `LIBS:Picasso96API.library` 2.356, byte for byte the file of 4.1 Update 2. The installer copies the whole `System` drawer, so an installed system has it too, and no update script removes it. It should do no harm: the library inside `graphics.library.kmod` is already in memory when a program asks for the name, so the old file should never be loaded.

And the disc does not start the same modules as the system it installs. The Kicklayout of the disc loads mounter.library and nvram.resource; the one of the installed system names neither, although both files are copied.

## FE Update 1

The change log of this update is detailed for some modules and has one general line for others, dos.library and elf.library among them. It also reads as if written for people who had followed AmiUpdate. It corrects an error of diskfont 53.8 and mentions an elf.library 53.23, while the discs of 2014 have 53.5 and 53.19.

What it leaves out concerns programmers most. Six exec slots and seven graphics slots arrived without a word. A program that needs `GetTaskAttrs()` or a `PIP_` function must test for the version in the autodoc, because an unchanged "4.1 Final Edition" of 2014 has neither; [Versions](../00_overview/os_versions.md#milestones-for-developers) lists milestones.

Two version numbers in the log are wrong. datatypes.library is 54.6 in the archive and 54.7 in the log, amigaguide.datatype 53.6 in the archive and 53.8 in the log. The first package known to have datatypes 54.7 is FE Update 2, and that has amigaguide.datatype 53.7. If you look for one of these fixes, check the file and not the log.

In the tables, "stated" paraphrases the change log; such a fix is a claim unless the last column says more. The last column shows what a comparison of the files brought out.[^u1]

### Kernel, DOS, Consoles

| Module | FE | FE U1 | Stated | In the files |
|---|---|---|---|---|
| kernel | 53.70 | 53.89 | extended memory objects failed in some cases; Zorro 3 and mainboard memory can be system memory with `NORAMPAGER` on Classic; a short press of the power button is enough to switch the X1000 off; better stability and speed | **not stated:** six new slots, 244 → 250: `AttemptSemaphoreWithSignal`, `AttemptSemaphoreSharedWithSignal`, `GetTaskAttrs`, `GetTaskAttrsTags` and two for disabling mutexes that are already called obsolete. The image is linked to another address |
| dos | 53.157 | 53.158 | bug fixes, stability | the same 313 slots |
| elf | 53.19 | 53.27 | stability | 125 → 148 functions; `Version` 53.7 was adapted to it |
| console.device, con-handler | 53.83, 53.72 | 53.99, 53.78 | output stops while the user scrolls back in the history | menu items to close a shell and to go to the previous or next one |
| ram-handler | 53.171 | 53.172 | bug fixes | knows an option for extended memory and prints that the V53 handler does not offer it |
| bootmenu | 53.6 | 53.12 | mode records for native Classic screen modes were not fully initialized and could corrupt memory | contains a system check, 53.1 |
| battclock.resource | 53.1, 53.3 | 54.1 | setting the clock failed on the Pegasos II | 3 KB → 13 KB; code for clocks on PCI and on I2C; needs exec 53.74 |
| serial.device | 52.1, 53.9 | 54.1 | did not work on the Pegasos II | – |

### Graphics, GUI, 3D

| Module | FE | FE U1 | Stated | In the files |
|---|---|---|---|---|
| graphics | 54.148 | 54.226 | glitches with several graphics cards; a wrong structure alignment could corrupt the display database; stability and speed | **not stated:** overlay windows. Slots 211 → 218: `PIP_OpenTagList`, `PIP_Close`, `PIP_SetTagList`, `PIP_GetTagList` and their tag forms |
| intuition | 54.10 | 54.26 | could lock up the system; Classic display modes were not redirected in BootVGA mode; a wrong menu message with sub-menus | half of the functions changed, no new slot |
| ATIRadeon.chip | 53.28 | 53.29 | DDC setup failed with older graphics libraries; transparency errors on 16-bit screens | rebuilt with an older compiler, GCC 4.2.0 |
| PCIGraphics.card | 53.9 | 53.15 | IDs for Radeon "Oland" | also Bonaire, Hainan and one Cirrus chip, which are not stated |
| window.class | 54.1 | 54.7 | close gadget could not be switched off again; font not passed on; result of the wrong IDCMP hook could be used | – |
| button.gadget | 53.18, 53.19 | 53.21 | size and alignment with `BUTTON_BitMap` | 6 of 23 functions changed |
| texteditor.gadget | 53.21 | 53.24 | ARexx commands with arguments; redo buffer | – |
| Warp3D | 53.22 | 53.27 | special stencil operations; driver search | rebuilt with GCC 4.2.0 |
| W3D_R200, W3D_Radeon | 53.26, 53.21 | 53.30, 53.23 | 16-bit depth buffer, DXT textures, full stencil functions, many fixes | R200 grew from 87 KB to 100 KB |
| minigl, mglut | 2.5 | 2.21 | buffer objects, but only in system memory and only so that source code compiles; S3TC, more formats | nine new slots, exactly the nine stated functions |
| datatypes | 53.4 | 54.6 | crash with `DTST_MEMORY`; wrong icons | the archive contains 54.6 while the log speaks of **54.7** |
| MUI | 20.6271 | 21.1 | 5.0-2016R1 | installed only if the system has no muimaster of version 21.1 |

### Libraries, USB, Tools

The archive has new USB drivers, but leaves usbsys.device and usbresource.library at 53.12, although 53.14 existed since August 2015.

| Module | FE | FE U1 | Stated | In the files |
|---|---|---|---|---|
| locale | 53.7 | 54.2 | catalogs are also searched in `CURRDIR:` | it works, with a side effect, see [below](#localelibrary-542-catalogs-from-currdir) |
| diskfont | 53.5 | 53.9 | a bug **of 53.8** created duplicate `.otag` files; run `SYS:System/FixFonts` once | 61 KB → 53 KB |
| amigaguide | 53.3 | 53.8 | leaks; access to freed structures; asynchronous clients get `ShutdownMsgID` when the user closes the window; paths up to 1024 bytes | – |
| codesets | 6.18 | 6.20 | link to a log | a table for Windows-1258 |
| xadmaster | 13.1 | 13.2 | names in LhA archives keep their spaces | file grew by 40 KB |
| btree, lzma | 53.1, – | 53.3, 53.5 | new headers; liblzma 5.2.1 | lzma.library is new for updated machines |
| massstorage.usbfd | 53.39 | 53.83 | crash at warm reboot | 76 KB → 37 KB: the window for mounting is gone from it |
| mounter.library | 53.2 | 53.19 | stability | takes over that work; reads `diskboot.config`. By the log of FE Update 2, the treatment of floppy-like media was lost in the move and came back with 53.20 |
| ehci.usbhcd | 53.18 | 53.24 | PCI cards were ignored on machines with a built-in controller, such as the Sam460ex | recognizes the P50xx and P10xx processors; variable `ehci_early_stop` |
| ohci.usbhcd | 53.19 | 53.21 | zero-length packets for KryoFlux | – |
| bootmouse.usbfd | 53.2 | 53.3 | Logitech receiver 0x046D/0xC51A | both IDs and a message about the quirk are in the file |
| shared objects | copies | links | the Final Edition had copies in place of soft links | the installer deletes the copies and makes links. New: fontconfig 2.12.1, HarfBuzz 0.9.28, libpng16 |
| Installation Utility | 53.12 | 53.18 | many fixes, own menu, localized | 148 KB → 549 KB |
| Installer | 53.2 | 53.9 | reports 43.1 again to old scripts | – |
| Media Toolbox, SP_Engine | 53.3, 53.13 | 53.4, 53.14 | disks above 2 TB | – |
| Python | 53.35 | 53.37 | adapted to the Installation Utility | – |
| LhA | – | 2.15 | new in the distribution | – |
| version.library | 53.14 | 53.15 | marks the update | code 1768 → 2484 bytes; can print on a console |

Two rows of this table belong together. Mounting moved from the USB disk driver to a library of its own, and that library is only there if the Kicklayout loads it:

```mermaid
flowchart TD
    M1["Final Edition, 2014:<br/>massstorage.usbfd 53.39, 76 KB,<br/>with its own window for mounting"]
    M1 -->|"the driver keeps the USB protocol"| M2["FE Update 1:<br/>massstorage.usbfd 53.83, 37 KB"]
    M1 -->|"mounting moves out"| L2["FE Update 1:<br/>mounter.library 53.19<br/>mounts, reads diskboot.config"]
    M2 -->|"leaves mounting to"| L2
    L2 --> K{"Boot configuration has a<br/>MODULE line for mounter.library?"}
    K -->|"yes"| OK["USB sticks are mounted"]
    K -->|"no"| NO["no mounting in<br/>this configuration"]
```

The installer adds the missing line once, at the end of the Kicklayout; see [Troubleshooting](#troubleshooting-installing-fe-update-1).

The log also covers amigaguide.datatype, picture.datatype, text.datatype, AsyncWB, ClickToFront, ContextMenus, NotePad, WBStartup, Workbench preferences, Warp3D_Picasso96 53.12 and ten localizations, of which Czech, Dutch and Finnish are new. It removes `CatComp` 51.9, the old catalog compiler; translators find the current one in the SDK.

### locale.library 54.2: Catalogs from `CURRDIR:`

Since locale.library 54.2, catalogs are also searched in `CURRDIR:`. That works, but the texts of a program now depend on the current directory. Here is a catalog in the drawer `T:kbl/Catalogs/<language>/`, opened by name with a foreign built-in language. The first two rows are for a name that was never opened before:[^catalog]

| Current directory of the process | `OpenCatalog()` |
|---|---|
| `RAM:` | `NULL`, the built-in string is used |
| the drawer that contains `Catalogs` | catalog opened, string from the file |
| `RAM:` again, after `CloseCatalog()` | catalog opened: the library still has it in memory |

The result depends on the directory from which a program is started, and a drawer with a catalog of the same name changes the texts of a foreign program. The third row makes it worse: a second program, started later in `RAM:`, still got the catalog that the first one had loaded. When you test translations, restart or flush memory between two attempts.

The installer of the update itself assigns `CURRDIR:` to `LOCALE:`, with the comment that this is for locale.library below 53.8. That shows the problem which the change solves.

## The X5000 Disc Compared with the Archive

The disc of 28 November 2016 is a complete Final Edition with the level of FE Update 1. Outside of MUI, 56 program files are byte for byte the same in both packages, among them dos, graphics, intuition, console, con-handler, elf, massstorage, ram-handler, datatypes, locale and Warp3D; so are 133 files of MUI. The rest differs in three ways.[^x5000]

<img src="assets/fe_update1_two_systems.svg" width="1000" alt="Two columns with the same release name: a machine with the Final Edition of 2014 and the FE Update 1 archive, and the X5000 disc of November 2016; a band of 56 program files and 133 MUI files that are identical, version.library 53.15 in two builds, eleven modules that are newer on the X5000 disc, and the files that only one side has">

*The green band is where a defect found on the X5000 is likely on other machines too. Everything below it is where the two systems part, although both answer "Final Edition Update 1".*

### Newer on the X5000 Disc, Not in the Archive

| Module | Other machines after FE Update 1 | X5000 disc |
|---|---|---|
| newlib | 53.30 (12.2.2014) | 53.36 (17.9.2016) |
| usbsys, usbresource | 53.12 (15.9.2011) | 53.14 (15.8.2015) |
| nonvolatile | 53.5 (11.1.2012) | 54.2 (26.8.2015), reads its variables from the SD card |
| keyboard.device | 53.11 | 53.12 |
| loader | 53.5 | 53.8 |
| RadeonHD.chip | 0.61, on the Sam460ex disc | 0.65 (12.8.2016)|
| IPrefs | 53.24 | 53.26 |
| rtl8139, rtl8169, via-rhine, rtl8029 | 53.4, 53.4, 53.5, 53.2 | 53.5, 53.5, 53.6, 53.5 |
| usbhidgate.library | 53.2 | 53.3 |
| AmiUpdate | 2.35 | 2.39 |
| `C:USBCtrl` | 53.12 | 53.14 |

Two AHI drivers (cmi8738, cs4281) and System_Rollback are newer too. Both versions of RadeonHD.chip in this table are `RadeonHD.chip.lite` by their version strings.

### Only on the X5000 Disc

| Module | Purpose |
|---|---|
| p5020sata.device 54.69 | SATA ports of the processor |
| bootsd.resource 54.5 | access to the SD card with the firmware variables |
| NGFileSystem 54.34, `C:NGFCheck` | new file system; see [File System Catalog](../05_dos/filesystem_catalog.md) |
| xena.resource 53.2 | the XMOS chip; the driver checks the machine first. The log of FE Update 2 states support for the X5000 only for 53.3 |
| amigaboot.ub, UpdateAmigaBoot | second-stage loader |

Before you move a disk from an older machine, look at its file systems. SmartFilesystem, JXFileSystem and diskcache.library are Kickstart files on the older discs and are **not** in the Kickstart of the X5000 disc. Partitions with SFS or JXFS need these files from another source. SmartFilesystem 1.293 and diskcache.library 3.31 are in [Enhancer Software](enhancer_software.md).

### Only in the Archive

BootVGA and BootLoader for Classic Amigas, `amigaboot.of` 53.21 for the Pegasos II and the X1000, kernels for all machines except the X5000, xadmaster 13.2, and Installation Utility 53.18.

### Two Builds of version.library 53.15

| | X5000 disc | Archive |
|---|---|---|
| Version string | 53.15 (7.5.2016) | 53.15 (28.12.2016) |
| Release string | "Release 4.1 - Final Edition Update 1" | the same words are in the file |
| Bytes | differ | |

`lib_Version` and `lib_Revision` cannot tell the two apart; `Version FULL` shows the date. A program that must know the machine asks for the machine, not for the release.

## Troubleshooting: Installing FE Update 1

These cases were worked out from the installation script, the change log and the contents of the archive; no installation was run.[^install]

| Symptom | Cause | Remedy |
|---|---|---|
| Fonts missing or listed twice | the font cache was made by an older diskfont.library; 53.8 could create `.otag` files twice | run `SYS:System/FixFonts` after the restart, as the log demands |
| X1000 or Pegasos II starts with the old loader | `amigaboot.of` goes to a separate boot partition | choose the right destination on the extra page of the installer |
| New module in `Kickstart`, but not active | the loader reads the module list, not the drawer | check the [Kicklayout](../02_boot/kicklayout_and_loader.md) |
| Mounting of USB sticks is gone in one boot configuration | massstorage.usbfd 53.83 leaves mounting to mounter.library. The Kicklayouts that the Pegasos II and Sam460ex discs install do not list that module; the four of the Classic disc do. Where no line names it, the script appends `MODULE Kickstart/mounter.library` once, **at the end of the file**, so only the last configuration gets it. The file on the disc has a single configuration; this affects users who added others | copy the line into every configuration |
| Update installed on a system before the Final Edition | the script does not test the version | compare with the [Release Matrix](release_matrix.md#recognize-a-release) |
| X5000 with this archive | no X5000 kernel in it; the common modules would replace equal or newer files | do not install it; the disc has this level |

## Known Defects of This Level

Defects that were found on this level are collected in [Known Defects](../13_diagnostics/known_defects.md), and the classes of hangs in [Diagnosing Hangs](../13_diagnostics/diagnosing_hangs.md). A defect found there on the X5000 disc is likely on other machines with the archive when the module is one of the identical files, and open when it is in the table of [newer modules](#newer-on-the-x5000-disc-not-in-the-archive).

## Not Known

- The changes of the Final Edition as the developers see them.
- The Final Edition discs for the A1, the Sam440 and the X1000, and the components that AmiUpdate delivered between 2012 and 2016.
- Whether the stated fixes work, except for the one that was tested.
- Why the X5000 modules of the table above were left out of the archive.

## References

- Discs: Final Edition for the Pegasos II (53.54, 28.10.2014), for Sam460ex (53.58), for Classic (53.71), for the X5000 (53.25, 28.11.2016).
- Archive: FE Update 1, `ChangeLog.guide` 1.10 (21.12.2016), `install.py` 53.18, modules.
- SDK 54.25: `interfaces/exec.h`, `interfaces/graphics.h`, `interfaces/dos.h`
- Hyperion Entertainment: [Final Edition](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/158-amigaos-41-final-edition-now-shipping), [X5000 pre-release](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/176-amigaos-41-final-edition-update-1-pre-release-for-the-amigaone-x5000), [FE Update 1](https://www.hyperion-entertainment.com/index.php/news/36-amigaos-4x/177-announcing-amigaos-41-final-edition-update-1)

## See Also

- [Final Edition Update 3](update3.md)
- [Kernel and DOS History](kernel_dos_history.md)
- [Drivers and Network History](drivers_network_history.md)
- [Release Matrix](release_matrix.md)
- [What FE Update 2 Changed](../00_overview/update2_changes.md)
- [Module Versions](../15_references/module_versions.md): the X5000 reference system in full
- [Graphics and GUI History](graphics_gui_history.md): the same period by subsystem
- [Graphics Evolution](../06_graphics/graphics_evolution.md)

[^fe]: Version strings, interface tables and code of the files on the discs, compared with the packages before. Many modules were rebuilt with another compiler between 2012 and 2016, so counts of changed functions are given only where they mean something.
[^fourfiles]: Versions before the Final Edition from [Graphics and GUI History](graphics_gui_history.md#graphicslibrary); the six libraries in the file from [The Graphics Stack](../06_graphics/graphics_stack.md#graphicslibrarykmod-six-libraries-in-one-file). The versions that the embedded libraries report were read in FE Update 1.
[^discs]: The discs for Pegasos II (53.54), Sam460ex (53.58) and Classic (53.71), compared file by file. The last two numbers come from the names of the images. Which versions the statements of FE Update 1 mean is our conclusion.
[^pegasos]: Files and `install.py` of the disc. Its list of network hardware names the on-board 100 Mbit port with `via-rhine.device` and has no entry for the gigabit port. That the old Picasso96API file is never loaded is our conclusion.
[^u1]: FE Update 1 archive, ChangeLog 1.10, entries under the names of the modules (the Shell commands under AmigaDOS, the 3D drivers under Warp3D), against the modules of the same archive and of the Final Edition discs. That the log is written for users of AmiUpdate is our conclusion.
[^catalog]: A test program on the emulated X5000 with FE Update 1, locale.library 54.2. The comment about `CURRDIR:` is in `install.py`. The advice to flush memory is our conclusion.
[^x5000]: Comparison of the files in both packages. xena.resource: ChangeLog of FE Update 2 under Kickstart. The release string of the first build of version.library was also read in the running system.
[^install]: `FixFonts`: ChangeLog of FE Update 1 under diskfont.library. The causes in the first, third and fourth row are partly our conclusion from the files.
