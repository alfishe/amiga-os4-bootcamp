[← Home](../README.md) · [References](README.md)

# Module Versions — Kickstart, Libraries, Devices, Handlers

<!-- type: reference -->

> **Applies to**: AmigaOS 4.1 FE for the X5000, recovery media with later additions

## Overview

These tables list version, date and size of the system files on one AmigaOS 4.1 volume: the Kickstart modules, `LIBS:`, `DEVS:` and `L:`. The volume is the system disk of an emulated X5000 with FE Update 1, on which most articles of this knowledge base were measured first, so you can compare your own files with the ones an article speaks of. **It also carries third-party files**, listed in [Files That Are Not Part of AmigaOS](#files-that-are-not-part-of-amigaos). See [Resident Modules](../02_boot/resident_modules.md) for the modules of a running kernel in start order, and [AmigaOS 4 Versions](../00_overview/os_versions.md) for the releases.

---

## Why the Module Version Counts

"AmigaOS 4.1 FE" is not one version. On this volume the kernel is of November 2016, while Warp3D Nova and ogles2 are of late 2019. When an article says that something was observed on FE Update 1, the version of the module counts, not the name of the release. Compare it with yours before you rely on an offset or suspect a known defect; in the Shell, `Version FULL dos.library` prints it.

<img src="assets/module_dates.svg" width="1000" alt="Histogram of the dates of 150 system files by year: one file of 1989, nine from 1999 to 2005, a rise from 2006 to 28 files in 2016, and 15 files of 2017 to 2019 that are younger than the kernel; the 15 files of Enhancer Software are drawn as the upper part of their bars">

*The bars left of the dashed line are what the kernel of November 2016 came with or found in place; the 15 files right of it were added later. Eleven of those 15 belong to Enhancer Software; the other four are `expat.library`, `z.library`, `amisslmaster.library` and `codesets.library`.*[^dates]

Newer modules exist: the SDK 54.25 autodocs describe functions from V54.48 of exec and V54.134 of dos. Offsets and defects do not carry over to them without a check.[^newer]

---

## Files That Are Not Part of AmigaOS

These files carry the version numbers of [Enhancer Software](../16_updates/enhancer_software.md) and not those of an AmigaOS disc or FE update:[^enhancer]

- Kickstart: `RadeonHD.chip` 2.22 with its debug build, `SmartFilesystem` 1.293, `diskcache.library.kmod` 3.31
- Libraries and handlers: `ClipView.library`, `Warp3DNova.library` with `W3DN_GCN` and `W3DN_SI`, `exif.library`, `filesysbox.library` 54.8, `geocode.library`, `ogles2.library`, `zip.library`, `ssh2-handler` 53.10

The files do not come from one release of the package. RadeonHD.chip 2.22, filesysbox.library 54.8 and ssh2-handler 53.10 match Enhancer Software 1.5; Warp3D Nova 1.68 and ogles2.library 2.11 match only the beta 29 of 2.0 (December 2019). **So what this base measured with Nova or ogles2 on this system are results of a beta.**

`mpega.library` 2.4 of 2004 is third-party as well, but not from this package as installed here: the first Enhancer archive examined that contains it is 2.2. Where the copy on this disk came from is not known.

AmigaOS has its own, other versions of five of them: RadeonHD 0.61 and 0.65, SmartFilesystem up to 1.290, diskcache.library up to 3.30, filesysbox.library 53.38 and 54.9, ssh2-handler 53.12. Other files of the volume can be third-party, too.

---

## Kickstart

A file in the Kickstart directory is not necessarily active. The boot loader takes `.kmod` files, and the file systems, cards and USB drivers next to them, only when the kicklayout names them.

The kicklayout of this volume, version 53.10, has 47 active module lines. Commented out are `kernel.debug`, `ATIRadeon.chip`, `3DLabsPermedia2.chip`, `3dfxVoodoo.chip`, the six drivers for PCI disk controllers (`sii*`, `lsi53c8xx`, `it8212ide`) and `xena.resource.kmod`. It is not the stock file: the one on the X5000 disc has the same version string, 55 active module lines and only `kernel.debug` commented out.[^kicklayout]

In all tables of this page, a dagger (†) marks files without a `$VER:` string, in which a tool that searches for one finds nothing. Their version comes from a plain identification string of the form `name version (date)`. Dates are written as in the file.[^method]

| File | Version | Date | Size (bytes) |
|---|---|---|---|
| `3DLabsPermedia2.chip` | 7.33 | 1.6.2014 | 27,844 |
| `3dfxVoodoo.chip` | 7.27 | 10.12.2010 | 96,836 |
| `ATIRadeon.chip` | 53.29 | 3.11.2016 | 149,600 |
| `CDFileSystem` | 53.4 | 20.9.2012 | 77,576 |
| `FastFileSystem` | 53.2 | 11.3.2009 | 159,852 |
| `FileSystem.resource.kmod` | 53.1 | 12.2.2011 | 4,848 |
| `NGFileSystem` | 54.34 | 9.11.2016 | 162,624 |
| `PCIGraphics.card` | 53.15 | 13.10.2016 | 49,208 |
| `RadeonHD.chip` | 2.22 † | 25.3.2017 | 1,672,456 |
| `RadeonHD.chip.debug` | 2.22 † | 25.3.2017 | 1,753,408 |
| `SmartFilesystem` | 1.293 | 19.11.2015 | 202,980 |
| `battclock.resource.kmod` | 54.1 | 1.5.2016 | 20,276 |
| `bootimage` | 53.4 | 5.10.2014 | 18,476 |
| `bootkeyboard.usbfd` | 52.3 | 1.4.2007 | 14,652 |
| `bootmenu.kmod` | 53.12 | 22.6.2016 | 58,152 |
| `bootmouse.usbfd` | 53.3 | 20.1.2016 | 10,800 |
| `bootsd.resource.kmod` | 54.5 | 26.10.2016 | 23,484 |
| `con-handler.kmod` | 53.78 | 14.04.2016 | 77,624 |
| `console.device.kmod` | 53.99 | 5.05.2016 | 168,252 |
| `diskboot.kmod` | 53.11 † | 19.04.2014 | 28,272 |
| `diskcache.library.kmod` | 3.31 † | 25.10.2015 | 22,408 |
| `dos.library.kmod` | 53.158 | 21.9.2015 | 554,704 |
| `ehci.usbhcd` | 53.24 | 27.11.2016 | 58,840 |
| `elf.library.kmod` | 53.27 | 18.10.2016 | 59,726 |
| `env-handler.kmod` | 54.5 | 16.8.2014 | 23,912 |
| `gadtools.library.kmod` | 53.7 | 7.8.2014 | 64,392 |
| `graphics.library.kmod` | 54.226 | 13.9.2016 | 1,078,104 |
| `hub.usbfd` | 53.10 | 23.9.2012 | 28,368 |
| `hunk.library.kmod` | 53.4 | 2.5.2011 | 67,264 |
| `input.device.kmod` | 53.5 | 16.2.2014 | 14,412 |
| `intuition.library.kmod` | 54.26 | 21.6.2016 | 851,292 |
| `it8212ide.device.kmod` | 53.20 | 24.9.2014 | 84,288 |
| `kernel` | 53.89 | 28.11.2016 | 725,264 |
| `kernel.debug` | 53.89 | 28.11.2016 | 1,200,288 |
| `keyboard.device.kmod` | 53.12 | 26.4.2015 | 18,000 |
| `keymap.library.kmod` | 53.9 | 4.5.2014 | 68,892 |
| `loader` | 53.8 | 26.4.2016 | 26,788 |
| `lsi53c8xx.device.kmod` | 53.20 | 24.9.2014 | 83,016 |
| `massstorage.usbfd` | 53.83 | 27.11.2016 | 55,780 |
| `mounter.library` | 53.19 | 13.11.2016 | 65,320 |
| `newlib.library.kmod` | 53.36 | 17.9.2016 | 638,088 |
| `nonvolatile.library.kmod` | 54.2 | 26.08.2015 | 12,592 |
| `nvram.resource.kmod` | 52.1 | 11.12.2006 | 4,652 |
| `ohci.usbhcd` | 53.21 | 21.11.2015 | 60,320 |
| `p5020sata.device.kmod` | 54.69 | 4.11.2016 | 162,460 |
| `petunia.library.kmod` | 53.6 | 13.11.2013 | 1,164,004 |
| `ram-handler.kmod` | 53.172 | 21.9.2015 | 43,112 |
| `ramdrive.device.kmod` | 52.6 | 7.5.2008 | 10,744 |
| `ramlib.kmod` | 53.19 | 30.6.2011 | 16,792 |
| `shell.kmod` | 53.15 | 11.11.2013 | 129,164 |
| `sii0680ide.device.kmod` | 53.20 | 24.9.2014 | 86,136 |
| `sii3112ide.device.kmod` | 53.20 | 24.9.2014 | 85,128 |
| `sii3114ide.device.kmod` | 53.20 | 24.9.2014 | 85,908 |
| `sii3512ide.device.kmod` | 53.20 | 24.9.2014 | 85,128 |
| `strap.kmod` | 53.4 | 20.9.2012 | 19,476 |
| `timer.device.kmod` | 53.2 | 17.9.2014 | 68,636 |
| `uhci.usbhcd` | 53.13 | 21.9.2012 | 55,636 |
| `usbresource.library` | 53.14 | 15.8.2015 | 11,704 |
| `usbsys.device` | 53.14 | 15.8.2015 | 108,444 |
| `xena.resource.kmod` | 53.2 | 8.10.2015 | 6,135 |

---

## Libs:

Of the subdirectories of `LIBS:`, only the Warp3D and Warp3D Nova drivers are listed. The files for AmiSSL, AmigaInput, the XPK packers and XAD are not. For the versions that loaded libraries report see the [Interface Catalog](interface_catalog.md).

| File | Version | Date | Size (bytes) |
|---|---|---|---|
| `AmigaInput.library` | 53.3 | 30.5.2011 | 29,768 |
| `ClipView.library` | 1.10 | 28.9.2016 | 217,948 |
| `Warp3D.library` | 53.27 † | 24.05.2016 | 70,795 |
| `Warp3DNova.library` | 1.68 | 14.12.2019 | 28,500 |
| `Warp3DPPC.library` | 4.3 † | 18.1.2008 | 11,380 |
| `amigaguide.library` | 53.8 | 11.12.2015 | 56,576 |
| `amisslmaster.library` | 4.2 | 07.03.2018 | 27,582 |
| `application.library` | 53.12 † | 2.5.2010 | 154,472 |
| `asl.library` | 53.49 | 17.9.2013 | 153,824 |
| `avcodec.library` | 51.52 | 25.1.2008 | 1,915,584 |
| `bsdsocket.library` | 4.307 | 9.2.2012 | 514,508 |
| `btree.library` | 53.3 | 6.9.2015 | 25,188 |
| `bullet.library` | 44.1 † | 1.5.99 | 26,496 |
| `bzip2.library` | 53.4 | 28.3.2014 | 147,476 |
| `camd.library` | 53.6 | 9.4.2013 | 45,244 |
| `codesets.library` | 6.21 | 16.01.2018 | 138,756 |
| `commodities.library` | 53.7 | 29.8.2013 | 24,040 |
| `datatypes.library` | 54.6 | 8.1.2016 | 65,356 |
| `diskfont.library` | 53.9 | 4.11.2014 | 61,776 |
| `diskio.library` | 53.14 | 28.9.2014 | 24,000 |
| `exif.library` | 53.1 | 23.4.2017 | 240,848 |
| `expat.library` | 53.6 | 15.1.2017 | 272,284 |
| `filesysbox.library` | 54.8 | 26.4.2018 | 110,116 |
| `ft2.library` | 53.2 | 21.12.2011 | 659,312 |
| `geocode.library` | 1.4 | 12.11.2017 | 23,748 |
| `icon.library` | 53.16 | 24.2.2014 | 212,912 |
| `iffparse.library` | 53.1 | 5.11.2008 | 22,804 |
| `locale.library` | 54.2 | 28.5.2016 | 88,112 |
| `lowlevel.library` | 52.3 | 12.9.2007 | 19,752 |
| `lzma.library` | 53.5 | 11.8.2015 | 213,324 |
| `mathffp.library` | 52.1 † | 8.12.2006 | 1,468 |
| `mathieeedoubbas.library` | 52.1 | 8.12.2006 | 3,384 |
| `mathieeedoubtrans.library` | 52.2 | 8.7.2007 | 16,692 |
| `mathieeesingbas.library` | 52.1 | 8.12.2006 | 3,408 |
| `mathieeesingtrans.library` | 45.4 † | 12.12.2000 | 6,956 |
| `mathtrans.library` | 52.1 † | 8.12.2006 | 3,648 |
| `mglut.library` | 2.21 † | 30.11.2015 | 169,808 |
| `minigl.library` | 2.21 † | 30.11.2015 | 1,380,252 |
| `mpega.library` | 2.4 | 17.03.04 | 109,492 |
| `newicon.library` | 45.0 † | 27.10.00 | 3,588 |
| `ogles2.library` | 2.11 | 11.11.2019 | 2,491,304 |
| `popupmenu.library` | 53.11 | 27.4.2013 | 91,652 |
| `powerpc.library` | 16.41 † | 15.3.2009 | 153,248 |
| `pthreads.library` | 53.11 | 20.11.2013 | 77,392 |
| `realtime.library` | 53.5 † | 27.10.2012 | 15,416 |
| `resource.library` | 44.103 † | 28.11.2001 | 7,348 |
| `rexxmathlib.library` | 45.2 | 24.2.2001 | 5,696 |
| `rexxsupport.library` | 34.9 † | 01-DEC-89 | 2,524 |
| `rexxsyslib.library` | 53.4 † | 21.2.2013 | 35,544 |
| `screenblanker.library` | 53.6 | 10.12.2012 | 26,212 |
| `timesync.library` | 53.7 † | 30.4.2013 | 15,448 |
| `timezone.library` | 53.8 † | 26.7.2013 | 73,040 |
| `triton.library` | 7.1 | 19.11.9 | 56,948 |
| `update.library` | 53.13 | 5.2.2014 | 39,760 |
| `usbhidgate.library` | 53.3 | 4.9.2015 | 12,800 |
| `usergroup.library` | 4.30 | 11.3.2009 | 35,352 |
| `version.library` | 53.15 | 7.5.2016 | 6,820 |
| `wbstartup.library` | 53.8 | 26.9.2013 | 10,512 |
| `workbench.library` | 53.53 | 11.9.2014 | 546,692 |
| `xadmaster.library` | 13.1 † | 19.03.2006 | 351,220 |
| `xpkmaster.library` | 5.2 † | 08.09.1999 | 43,808 |
| `z.library` | 53.9 | 30.7.2017 | 108,076 |
| `zip.library` | 53.9 | 13.4.2018 | 115,860 |
| `Warp3DNova/W3DN_GCN.library` | 1.68 | 14.12.2019 | 3,455,008 |
| `Warp3DNova/W3DN_SI.library` | 1.68 | 14.12.2019 | 3,450,896 |
| `Warp3D/GFXdrivers/W3D_Picasso96.library` | 53.12 † | 24.7.2015 | 138,284 |
| `Warp3D/HWdrivers/W3D_Avenger.library` | 53.1 † | 10.7.2008 | 151,466 |
| `Warp3D/HWdrivers/W3D_Napalm.library` | 53.1 † | 10.7.2008 | 179,697 |
| `Warp3D/HWdrivers/W3D_Permedia2.library` | 53.4 † | 6.5.2013 | 292,240 |
| `Warp3D/HWdrivers/W3D_R200.library` | 53.30 | 27.5.2016 | 174,092 |
| `Warp3D/HWdrivers/W3D_Radeon.library` | 53.23 | 24.04.2016 | 273,992 |

---

## Devs:

These are the devices at the top level of `DEVS:`. The network drivers in `DEVS:Networks/` are not listed. The Kickstart devices (timer, input, console, SATA) are in the first table.

| File | Version | Date | Size (bytes) |
|---|---|---|---|
| `ahi.device` | 6.6 | 27.09.05 | 144,020 |
| `audio.device` | 53.3 | 11.9.2014 | 19,152 |
| `catweasel.device` | 53.14 † | 21.05.2014 | 1,238,497 |
| `catweaselsid.device` | 1.5 † | 01.07.2013 | 95,208 |
| `clipboard.device` | 53.3 | 28.2.2010 | 14,284 |
| `diskimage.device` | 53.4 | 13.1.2015 | 47,240 |
| `printer.device` | 53.1 | 21.11.2008 | 73,016 |
| `printtofile.device` | 52.1 | 6.12.2006 | 9,136 |
| `serial.device` | 54.1 | 28.5.2016 | 25,464 |
| `usbprinter.device` | 53.2 † | 12.11.2009 | 22,194 |

---

## L:

The RAM, CON, ENV and APPDIR handlers are in the Kickstart, not here.

| File | Version | Date | Size (bytes) |
|---|---|---|---|
| `AHI-Handler` | 6.2 | 28.09.05 | 6,136 |
| `CrossDOSFileSystem` | 53.11 | 27.9.2012 | 148,060 |
| `NTFileSystem3G` | 53.32 | 4.10.2014 | 582,240 |
| `Port-Handler` | 52.2 | 3.9.2007 | 6,108 |
| `aux-handler` | 53.4 | 29.12.2011 | 22,528 |
| `launch-handler` | 53.38 | 19.4.2014 | 15,708 |
| `queue-handler` | 53.3 | 26.2.2010 | 17,804 |
| `random-handler` | 52.1 | 10.12.2006 | 8,580 |
| `ssh2-handler` | 53.10 | 20.9.2018 | 194,516 |
| `textclip-handler` | 53.1 | 28.2.2010 | 28,600 |

---

## References

- Files of the AmigaOS 4.1 FE X5000 recovery volume, read with a string search
- Kickstart configuration: `Kickstart/kicklayout`, version 53.10, of the examined volume and of the FE disc for the X5000

## See Also

- [Interface Catalog](interface_catalog.md)
- [Resident Modules](../02_boot/resident_modules.md)
- [Kicklayout and Loader](../02_boot/kicklayout_and_loader.md)

[^newer]: `exec.doc/SetTaskAffinity` and `dos.doc/HexToLongLong`.
[^dates]: Counted from the date column of the four tables below, 151 files; `triton.library` is left out because its date string "19.11.9" has no readable year. The Enhancer files are the 15 named in the next section, with both builds of `RadeonHD.chip` and the two Nova drivers counted singly.
[^enhancer]: Found by comparing versions with the FE discs and updates and with the packages of Enhancer Software; the releases are matched in [Enhancer Software](../16_updates/enhancer_software.md#modules-by-version). The version string of `mpega.library` names its author and calls it a clone of mpega.library for AmigaOS 4.
[^kicklayout]: Both kicklayout files read and compared. The emulated system itself was started with a changed copy that enables `kernel.debug` and `ATIRadeon.chip`, because the emulated board has an older Radeon card.
[^method]: Version and date from the first `$VER:` string in each file. Version, date and size of all 151 files were compared with the files of the volume once more in December 2026; all agree. Where a module marked with a dagger was loaded in the running system, the version there is the same, for example 53.12 for `application.library`.
