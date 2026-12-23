[← Home](../README.md) · [Updates and Releases](README.md)

# Drivers and Network History — USB, Storage, File Systems, Network, Audio, Input

> **Type**: reference
> **Applies to**: AmigaOS 4.0 for Classic (2007) to AmigaOS 4.1 Final Edition Update 3 (2025)

## Overview

This article lists what changed in the drivers, file systems, network and input parts of AmigaOS 4 from release to release: a summary first, then a table per group. **Stated** is what a change log or read-me says, **in the code** is what the shipped files show `[RE]`, and **tested** is what was observed in a running guest `[Live]`. A stated fix without another column behind it is not verified. The short release names (4.1 U3, FE U1 and so on) and the packages that were not found are listed in [Graphics and GUI History](graphics_gui_history.md#overview); dates are in the [Release Matrix](release_matrix.md).

## Summary

### What improved

| Topic | Since | Evidence |
|---|---|---|
| USB 2.0 through an EHCI (Enhanced Host Controller Interface) driver; not on Classic Amigas | 4.1 U3 | stated; driver files `[RE]` |
| Isochronous USB transfers, needed for sound and video devices | functions of the stack: FE U2; EHCI driver: FE U3 | stated; in the code, see [below](#isochronous-transfers) |
| USB devices that do not follow the standard: repeated resets, ports switched off and on | FE U3 | stated; messages of `hub.usbfd` 53.20 `[RE]` |
| Media Toolbox handles disks above 2 TB | FE U1 | stated. This is the partitioning tool, not the file systems, see [below](#what-stayed-or-became-broken) |
| SATA of the P5040 and A1222, change of media | FE U2 | stated |
| NTFS as an installed file system; files over SSH | FE; FE U2 | files `[RE]`; stated for FE U2 |
| Network cards with RTL8168, RTL8111 and RTL8411 | FE U3 | stated; one more PCI identifier `[RE]` |
| `getaddrinfo()` and five related functions **work** | bsdsocket.library 4.370, FE U3 | **not in the change log of the update**; in the code; tested |
| Encryption: AmiSSL 5 instead of 3.7 of 2006 | FE U3 | files `[RE]` |
| Up to 24 more serial ports on PCI cards | FE U2 | stated |

### What was fixed

| Defect | Fixed in | Evidence |
|---|---|---|
| Crash at a warm restart in the USB disk driver | massstorage.usbfd 53.83, FE U1 | stated |
| Crash of the OHCI and UHCI drivers when a device is removed during a transfer | 53.22 and 53.15, FE U2 | stated |
| X5000/40: keyboard and mouse did not work on the internal USB | ehci.usbhcd 53.26, FE U2 | stated |
| Error in the write-through mode of the block cache, called "serious" by its author | diskio.library 53.21, FE U2 | stated |
| Lock-ups of the serial driver on the X5000 | serial.device 54.6, FE U2 | stated |
| Network drivers kept waiting requests at `S2_OFFLINE` and reported wrong event codes | four Ethernet drivers, FE U3 | stated |
| Crashes when a gamepad is removed and plugged in again | Generic_USB.driver 53.9, FE U3 | stated |

### What stayed or became broken

| Topic | State |
|---|---|
| **New in FE U3:** `usbsys.device` 53.31 can crash on a file with a long line in `DEVS:USB/fdclasses`, for example an icon | regression; in the code and seen, see [below](#regression-in-usbsysdevice-5331) |
| [F3](../13_diagnostics/known_defects.md#f3-smartfilesystem-above-2-tib): SmartFilesystem 1.293 (Enhancer Software) writes to wrong blocks above 2 TiB: **data loss** | open; 1.290 of AmigaOS was not tested, and no package after 4.1 U5 contains a changed SmartFilesystem for hard disks `[RE]` |
| [F4](../13_diagnostics/known_defects.md#f4-other-limits-above-2-tib): wrong geometry from `mounter.library`; read errors of `usbdisk.device` | mounter.library is not in FE U3 `[RE]`: open. massstorage.usbfd is newer (53.86); not retested |
| [N1](../13_diagnostics/known_defects.md#n1-name-functions-without-code): name functions without code | **fixed** in bsdsocket.library 4.370 |
| [N3](../13_diagnostics/known_defects.md#n3-service-names-in-getaddrinfo): service names in `getaddrinfo()` | **new in FE U3**: 4.370 returns success and port 0 for a service name, and error −8 without a socket type `[Live]` |
| [N2](../13_diagnostics/known_defects.md#n2-network-interface-added-again): crash after an interface is added again | not retested with 4.370 |
| [I3](../13_diagnostics/known_defects.md#i3-mouse-axes-in-amigainput): both mouse axes added to X | open: Generic_Mouse.driver is still 52.1 of 2007 `[RE]` |
| [I4](../13_diagnostics/known_defects.md#i4-getinterface-on-keyboarddevice): `GetInterface()` on keyboard.device | open: no newer keyboard.device than 53.12 `[RE]` |
| IPv6 | missing. The Roadshow documentation in FE U3 names it as a drawback to be resolved later |
| USB 3 (xHCI) | no driver in any package `[RE]` |

## USB

### Versions

| Module | 4.0 | 4.1 U2 | 4.1 U3 | 4.1 U4 | FE | FE U1 | FE U2 | FE U3 |
|---|---|---|---|---|---|---|---|---|
| `usbsys.device` | 52.8 | 53.6 | 53.11 | 53.12 | · | X5000: 53.14 | 53.22 | 53.31 |
| `ehci.usbhcd` | – | – | 53.15 | 53.17 | 53.18 | 53.24 | 53.26 | 53.42 |
| `ohci.usbhcd` | ? | ? | 53.18 | 53.19 | · | 53.21 | 53.22 | 53.24 |
| `uhci.usbhcd` | ? | ? | 53.7 | 53.12 | 53.13 | · | 53.15 | 53.16 |
| `hub.usbfd` | 52.4 | 53.6 | 53.8 | · | 53.10 | · | 53.11 | 53.20 |
| `hid.usbfd` | 52.6 | 53.2 | 53.7 | 53.8 | 53.12 | · | 53.14 | 53.23 |
| `massstorage.usbfd` | 52.9 | 53.6 | 53.13 | · | 53.39 | 53.83 | 53.84 | 53.86 |
| `bootkeyboard.usbfd` | 52.3 | · | · | · | · | · | · | 52.9 |
| `bootmouse.usbfd` | 52.2 | 53.1 | · | · | 53.2 | 53.3 | · | 53.9 |
| `camdmidi.usbfd` | – | – | – | – | 53.5 | · | 53.6 | 53.7 |
| `ptp.usbfd` (cameras) | – | 53.8 | · | · | 53.9 | · | · | · |

*Version strings of the files `[RE]`. A dot: no newer file in the package. "?": not on the discs examined, which are for Classic Amigas; 4.0 had `highway.usbhcd` for a Zorro card. "X5000": on the X5000 disc, not in the FE U1 archive.*

### Stated changes

| Release | Changes |
|---|---|
| 4.1 U3 | USB 2.0. On the Sam460ex EHCI and OHCI cannot work at the same time because of an error in the chip; EHCI wins |
| 4.1 U4 | "Fixed several USB issues" |
| FE U1 | EHCI: PCI cards were ignored on machines with a built-in controller. Mouse: one kind of Logitech receiver. OHCI: packets of length zero |
| FE U2 | stack: new interface to the host controller drivers (version 2), functions for isochronous transfers, single drivers can be stopped with `USBCtrl`, restart although programs hold locks, new detach logic, log switches. EHCI: soft retries for slow devices. Hub: power returns after an overcurrent. Mass storage: disks that report a failed inquiry although it succeeded |
| FE U3 | EHCI: isochronous transfers, error recovery for USB 1 devices. Stack: tracing, several products per driver description. HID (human interface devices): keyboards that report any number of keys, tablets. Mass storage: more sectors per track if the cylinder number is too large; two ports were freed twice |

### Isochronous transfers

An isochronous transfer has a reserved time slot in each frame and no repetition after an error. The support came in two halves:

| Layer | FE U2 | FE U3 |
|---|---|---|
| Functions in `usbsys.device` | present: `main` grew from 66 to 74 slots `[Live]` | present; 76 slots `[RE]` |
| Code in `ehci.usbhcd` | **none visible**: 53.26 has no message about isochronous transfers `[RE]` | messages about iTD and siTD, the descriptors for fast and for slow devices behind a hub, and about a full schedule `[RE]` |
| Code in `ohci.usbhcd`, for USB 1 cards | present, already in 53.21 of FE U1; not more than 4096 bytes per transfer `[RE]` | the same |
| Driver for a USB sound card in the package | none | **none**: the only new function drivers outside the Kickstart are `hid` and `camdmidi` `[RE]` |

So a program for FE U2 finds the functions, and on an EHCI controller, the only kind inside an X5000, nothing seems to carry the transfers `[Inferred]`. With FE U3 the path is complete, but a user who plugs in a USB sound card still hears nothing without a driver from elsewhere. Transfers of this kind were not tested. `uhci.usbhcd` 53.16 has no message about them.

### Debug switches

| Switch | Since | Effect |
|---|---|---|
| `LOG_ATTACHMENT`, `LOG_HCDCALLS`, `LOGTOSERIAL` | FE U2 | more log lines; the last one sends them to the serial port. In U-Boot: `usbsys_log_attachment`, `usbsys_log_hcdcalls`, `usbsys_log_toserial` (stated) |
| `VALIDATEIO` | FE U3 | checks the memory pages of the buffer of a request and rejects invalid ones. In U-Boot: `usbsys_validateio`. **Not in the change log** `[RE]` |

The switches are environment variables below `usb/system/`, for example `ENV:usb/system/VALIDATEIO`; the value 1 turns them on (value stated for the first three, names `[RE]`).

Set `VALIDATEIO` when you develop a function driver, but know its limit. The code (0x010060E8) reads the page attributes of the first and the last byte when the request is sent, and refuses it if one of the two pages is not mapped or not open to user programs `[RE]`. It finds NULL and wild pointers. It does not find a buffer that is too short, that was freed while its page is still mapped, or that is freed after the request was sent `[Inferred]`.

### Regression in usbsys.device 53.31

At start the stack reads the driver descriptions in `DEVS:USB/fdclasses`. It reads **every** file there, also icons.

| | 53.22 (FE U2) | 53.31 (FE U3) |
|---|---|---|
| Line longer than 1024 bytes | cut at 1024 (0x010017FC) | the buffer is enlarged **once by 1024 bytes**, then the whole line is copied (0x010013E0 to 0x01001454) |
| Result | "Error processing FDInfo" in the log; the start goes on | writes behind the buffer |

*Link addresses `[RE]`; both results observed with the same file `[Live]`.*

An icon is binary data, and its first "line" can be long. In the observed case it was a third-party icon, 9418 bytes up to the first line end. The process "USB stack Process" crashed at each of three starts, shortly after "Reading FD descriptors...". No driver description from disk was reported after that; the drivers of the Kickstart had started before and went on, among them the simple keyboard and mouse `[Live]`. What is lost are the drivers that are loaded from disk, such as `hid.usbfd` with wheel, extra keys and gamepads `[Inferred]`.

With the icon removed the same system finished the start: "...FD infos read", then "USB stack fullbooted" `[Live]`, one start. That start showed a second weak point: `hid.usbfd` 53.23 crashed twice after "Unable to open nonvolatile.library v52!". This library cannot be opened in the emulator, and `hid.usbfd` 53.14 of FE U2 survives that. On a real board the library is expected to open, so this is a missing check and not a known cause of trouble there `[Inferred]`.

**What to do:** keep no icons and no other foreign files in `DEVS:USB/fdclasses`. With FE U2 such an icon was harmless, so look for it before the update:

```sh
List DEVS:USB/fdclasses PAT #?.info
```

A driver author should not install an icon there.

## Storage

| Driver | Course `[RE]` | Stated |
|---|---|---|
| Silicon Image 0680, 3112, 3114, 3512 | 4.1 U2: 53.3; U3: 53.8; U5: 53.15; FE: 53.20; FE U2: 53.22 | U5: UDMA by default, except on AmigaOne XE and Micro. FE U2: base address from the resource range instead of the PCI register; memory leak |
| `a1ide`, `peg2ide`, `it8212ide`, `lsi53c8xx` | from U3: 53.8; U5: 53.15; later: 53.22 | as above |
| `sb600ide`, `sb600sata` (X1000) | `sb600ide` U6: 53.15; both FE U2: 53.22 | as above |
| `sam460sata.device` | U3: 53.8; U5: 53.15; FE: 53.20; FE U2: 53.22 | – |
| `p5020sata.device`, from FE U2 `p50x0sata.device` | X5000 disc: 54.69; FE U2: 54.79 (16.1.2020) | new name; A1222; coherent memory for descriptors; change of media reported to file systems; wrong queue length for ATAPI commands |
| `diskio.library` | FE: 53.14; FE U2: 53.21 | write-through error; flush without a valid request |
| `mounter.library` | FE: 53.2; FE U1: 53.19; FE U2: 53.20 | FE U1: "stability fixes". The code of 53.20 is practically that of 53.19 `[RE]` |
| `ramdrive.device` | 52.4; 52.6; FE U2: 54.1 | 64-bit commands, so that it can carry SFS or NGFS |
| Media Toolbox and `SP_Engine` | 4.1 U3: SP_Engine 53.10; FE: 53.13; FE U1: 53.14 with Media Toolbox 53.4 | FE U1: more than 2 TB |

**FE U3 contains no disk driver, no mounter.library and no diskio.library** `[RE]`. Everything about disks is at the level of FE U2, apart from USB disks.

Two points for an X5000 owner:

- **The renamed SATA driver needs a changed kicklayout.** A system can still run the old one: the disk used for the FE U3 tests here had `p5020sata.device` 54.69 under the new kernel `[Live]`. The kicklayout of the machine names the one that is loaded.
- **"More than 2 TB" in FE U1 is a trap.** The tool can create such partitions; SFS and the mounter did not handle them correctly in the tests listed as F3 and F4. Limits by file system: [Disks and Partitions](../09_devices/disks_and_partitions.md#large-disks).

## File Systems

| File system | Course `[RE]` | Remarks |
|---|---|---|
| FastFileSystem | 52.5; 4.1 U2: 53.2 | no newer version found |
| SmartFilesystem | 1.277; 4.1 U2: 1.286; U5: 1.290 | not on the X5000 disc; the X5000 test disks have 1.293 from [Enhancer Software](enhancer_software.md) |
| JXFileSystem | 4.1 U2: 4.34 | – |
| NGFileSystem | X5000 disc: 54.34 (9.11.2016) | calls itself "Interim X-5000 version"; not updated since. `NGFCheck` 54.23. See [NGFS](../05_dos/ngfs.md) |
| CDFileSystem | 52.11; 4.1 U2: 53.2; FE: 53.4; FE U2: 53.8 | FE U2: buffer overflow with long CD-TEXT |
| NTFileSystem3G | FE: 53.32; FE U2: 54.5 | FE U2: NTFS-3G of 2016; crash when the same partition was formatted twice; needs filesysbox.library 54.3 |
| `filesysbox.library` | FE: 53.38; FE U2: 54.9 | FE U2: 32-bit user numbers; new files get the protection 775 instead of 700 |
| CrossDOSFileSystem | 52.3; 4.1 U2: 53.3; U3: 53.7; FE: 53.11 | – |
| `ram-handler` | 52.2; 53.2; U3: 53.3; FE: 53.171; X5000 disc, FE U1: 53.172; FE U2: 54.24 | FE U2: faster count of used blocks; `Inhibit()` works; no hard link loops; names with colon or slash refused |
| `env-handler` | 52.2; FE: 54.5; FE U2: 54.18 | – |
| `appdir-handler` | FE U2: 54.17 | was a part of dos.library, now a file |
| `ssh2-handler` | FE U2: 53.12 | new: SFTP. Its change log names AmiSSL 4 as a requirement, but the package contains no AmiSSL `[RE]` |

FE U3 contains none of these files `[RE]`. The catalog with measured limits is in [File System Catalog](../05_dos/filesystem_catalog.md).

## Network

### Ethernet drivers

| Driver | Course `[RE]` | Stated |
|---|---|---|
| `rtl8139.device` | FE: 53.4; X5000 disc: 53.5; FE U2: 53.6; FE U3: 53.11 | see below; FE U3 also: receive pointer after an error |
| `rtl8169.device` | FE: 53.4; X5000 disc: 53.5; FE U2: 53.6; FE U3: 53.9 | see below; FE U3: PCI Express chips 8168, 8111, 8411 |
| `rtl8029.device` | 52.6; 4.1 U2: 53.2; X5000 disc: 53.5; FE U3: 53.6 | FE U3 only |
| `via-rhine.device` | FE: 53.5; X5000 disc: 53.6; FE U3: 53.7 | FE U3 only |
| `eth3com.device`, `ppc460ex_eth.device` | FE: 53.3 | – |

- **FE U2, both Realtek drivers:** outgoing packets are kept in a list of their own, and interrupts are masked while one is handled, which the log calls "a nice speed increase". Packets after the first one of a burst were not offered to the reader of unknown packet types.
- **FE U3, all four drivers:** `S2_OFFLINE` returns waiting requests, `S2_ONLINE` and `S2_OFFLINE` set `ios2_WireError`, and `S2_EVENT` requests can be aborted. This is what the standard asks for and what a protocol stack needs to notice a change; see [SANA-II Network Drivers](../10_networking/sana2_drivers.md#pitfalls).
- **The chips of FE U3, in the code:** 53.6 already had the PCI identifiers 0x8136, 0x8167, 0x8168 and 0x8169 of Realtek in its table. 53.9 adds only 0x10EC:0x8161 `[RE]`. So the new support is mostly in the handling of the chips, not in their recognition `[Inferred]`. The change log names four tested cards.

The built-in Ethernet of the X5000 is not in this table. Its driver, `p50x0_eth.device`, is in no AmigaOS disc or FE update examined. Version 52.6 (16.5.2018), used by the test systems `[Live]`, is in [Enhancer Software](enhancer_software.md) since 1.4 `[RE]`.

### Roadshow

| Release | bsdsocket.library | Stated |
|---|---|---|
| 4.0 | 4.289 (26.8.2007) | – |
| 4.1 U2 | 4.292 (11.3.2009) | – |
| 4.1 U4 | 4.302 (13.9.2010) | "much improved DHCP support" |
| 4.1 U5 | 4.307 (9.2.2012) | network starts in the background |
| FE, FE U1, FE U2 | unchanged | – |
| FE U3 | 4.370 (25.9.2025), Roadshow 1.15 | "bug fixes, improvements and additions"; `CheckRoadshowConfig`, `Offline`, `Online`, `SampleNetSpeed`; `wget` with SSL |

For more than 13 years the library stood still, and FE U3 is the first change. The interface has the same size in 4.307 and 4.370, 672 bytes, but not the same content:

| Function | 4.307 | 4.370 |
|---|---|---|
| `gethostbyname_r()`, `gethostbyaddr_r()`, `getaddrinfo()`, `freeaddrinfo()`, `gai_strerror()`, `getnameinfo()` | one common function that returns 0 | six different functions with code |
| `getaddrinfo("127.0.0.1", "80", ...)` | returns **0, which means success**, and leaves the result NULL | returns 0 and one entry with the right address and port |
| `getaddrinfo()` with "http" and `SOCK_STREAM` | the same | returns 0, but the entry has **port 0** |
| `getaddrinfo()` with "80" and socket type 0 or NULL hints | the same | −8, `EAI_SERVICE` |
| `getnameinfo()` with this entry | not called | "127.0.0.1", "80" |
| `gai_strerror(EAI_NONAME)` | NULL | a text |

*FE U1 with 4.307 and FE U3 with 4.370; the slots also in FE U2 `[Live]`. Code `[RE]`.*

The first trap is the return value of the old version. A program that checks only the return value goes on and reads through a NULL pointer. The version check must be yours:

```c fragment
/* excerpt: base and interface are open; error, host and port are set.
   port is a number as text, and hints.ai_socktype is SOCK_STREAM */
struct addrinfo *list = NULL;
struct Library *lib = SocketBase;

if (lib->lib_Version > 4 || (lib->lib_Version == 4 && lib->lib_Revision >= 370))
    error = ISocket->getaddrinfo(host, port, &hints, &list);
if (list == NULL)
    /* old library or no result: use gethostbyname() and copy the data */;
```

The second trap is in the new version: set `ai_socktype`, and pass the port as a number. `SBTC_HAVE_GETHOSTADDR_R_API` is another test: 4.307 does not know the tag, 4.370 answers TRUE `[Live]`.

4.370 is the first version in which the functions were found; whether a version between 4.307 and 4.370, published elsewhere, has them is not known. In 4.370, eighteen slots still share one function `[Live]`; they are not among the six above. More on versions: [bsdsocket.library](../10_networking/bsdsocket.md#version-gaps).

### AmiSSL

| Package | Version `[RE]` |
|---|---|
| 4.0 | 3.7 (2.4.2006), based on OpenSSL 0.9.7g by its file name |
| 4.1 to FE U2 | no newer version |
| FE U3 | 5.25 (12.10.2025), `amissl_v360.library`; the change log says 5.24 |

A system without FE U3 and without a separate AmiSSL cannot be expected to open a current HTTPS site: the encryption library is from 2006, before TLS 1.2 `[Inferred]`. AmiSSL is also distributed on its own.

## Audio

| Module | Course `[RE]` | Stated |
|---|---|---|
| `ahi.device` | 6.6 (27.9.2005) in all packages | – |
| AHI preferences | 6.2; FE: 6.5 | – |
| `audio.device` | 52.1; 4.1 U2: 53.2; FE for Pegasos II, Sam460ex and X5000: 53.3 | – |
| `sm502.audio` (Sam460ex) | U5: 6.3; FE: 6.5 | U5: new, for the AmigaOne 500. The read-me of U3 already names a sound driver for the Sam460ex, but its archive has none `[RE]` |
| `cmi8738.audio` | FE: 5.17; X5000 disc: 5.18 | FE U2: polling with a timer instead of interrupts on Sam boards |
| `cs4281.audio` | FE: 5.5; X5000 disc: 5.7 | FE U2: "actually works again" |
| `camd.library` (MIDI) | U5: 53.2; FE: 53.6; FE U2: 53.7 | U5: new in the OS; FE U2: two receive hooks |

The core of AHI is from 2005. Only the drivers around it changed, and FE U3 has no audio module except the MIDI driver for USB. For the CMI8738 the author of the change wrote that Classic machines were not checked. See [Sound](../09_devices/ahi_audio.md).

## Input and Ports

| Module | Course `[RE]` | Stated |
|---|---|---|
| `input.device` | 52.2; 53.3; U5: 53.4; FE: 53.5; FE U2: 53.6 | – |
| `keyboard.device` | 52.1; U3: 53.5; U5: 53.10; FE: 53.11; X5000 disc: 53.12 | U3: keyboards of the AmigaOne with exchangeable Alt and Amiga keys |
| `AmigaInput.library` | 52.2; 4.1 U2: 53.1; FE: 53.3; FE U2: 53.4 | – |
| `Generic_USB.driver` | 52.1; 4.1 U2: 53.3; FE U3: 53.9 | devices with an unequal number of X and Y axes; several buttons with one number; crash with an empty product name |
| `Generic_Mouse.driver` | 52.1 in all packages | – |
| AmigaInput preferences | 52.5; 4.1 U2: 53.10; FE U2: 53.13; FE U3: 53.14 | FE U3: crashes with the driver "none" and with missing units |
| Input preferences | FE U2: 53.6 | exchange of Alt and Amiga keys is on by default from the X5000/20 on |
| `serial.device` | 52.1; FE: 53.9; X5000 disc, FE U1: 54.1; FE U2: 54.6 | FE U1: Pegasos II. FE U2: PCI cards with 16C550 chips; A1222; handshake errors; crash at expunge |
| `timer.device` | 52.4; 53.1; FE: 53.2; FE U2: 53.4 | A1222 |

`hid.usbfd` 53.23 treats pointing devices that report absolute positions as tablets (stated). A touch screen or a virtual machine's tablet therefore changes its behavior with FE U3 `[Inferred]`. The simple keyboard driver 52.9 uses the same key remapping as the HID driver, so exchanged keys also work in the boot menu `[Inferred]`.

## Announced and Shipped

Differences between the change logs and the files in the same archive, for the modules of this article `[RE]`. IPrefs, ContextMenus and `datatypes.library` have such differences too, see [Graphics and GUI History](graphics_gui_history.md#workbench-and-its-libraries).

| Release | Module | Announced | In the archive |
|---|---|---|---|
| FE U2 | `launch-handler` | 54.28 | 53.39 |
| FE U2 | Mounter | 53.1 | 53.2 |
| FE U2 | `SATAControl` | 54.1 | 54.3 |
| FE U3 | AmiSSL | 5.24 | 5.25 |

Quote the version of the file, not of the log, in a bug report.

## Not Known

- Speed and stability of isochronous transfers, and whether the UHCI driver supports them.
- Whether the crash of the OHCI driver on removal is really gone: the change logs describe the cause, but no test exists here.
- Whether `massstorage.usbfd` 53.86 reads beyond 2 TiB.
- What Roadshow 1.15 changed besides the functions tested; its documentation in the archive has no list of changes by version.
- Behavior of the four Ethernet drivers after `S2_OFFLINE` on real cards.

## References

- AmigaOS 4.1 Update 3 archive, read-me; Updates 4, 5 and 6 archives, `ReadMe.guide`
- FE Update 1, FE Update 2 with hotfix, and FE Update 3 archives, `ChangeLog.guide`, chapters USB, Devices, Handlers, RAM Disk, Networking, Libraries, Preferences
- FE Update 3 archive, `Documentation/Roadshow`
- Version strings and disassembly of the modules in these packages `[RE]`
- Test programs for the socket functions in the guests with FE U1, FE U2 and FE U3; start logs of the last two `[Live]`
- SDK 54.25: `usbfd.doc`, `usb/system.h`, `interfaces/usbsys.h`, `interfaces/bsdsocket.h`

## See Also

- [Final Edition Update 3, Module by Module](update3.md)
- [Regressions](regressions.md)
- [Graphics and GUI History](graphics_gui_history.md)
- [Release Matrix](release_matrix.md)
- [The USB Stack](../09_devices/usb_stack.md)
- [Block Storage](../09_devices/block_storage.md)
- [AmigaInput](../09_devices/amigainput.md)
- [Known Defects](../13_diagnostics/known_defects.md)
