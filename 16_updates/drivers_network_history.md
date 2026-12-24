[← Home](../README.md) · [Updates and Releases](README.md)

# Drivers and Network History — USB, Storage, File Systems, Network, Audio, Input

<!-- type: reference -->

> **Applies to**: AmigaOS 4.0 for Classic (2007) to AmigaOS 4.1 Final Edition Update 3 (2025)

## Overview

This article lists what changed in the drivers and the network software of AmigaOS from 4.0 (2007) to Final Edition Update 3 (2025): USB, disks, file systems, network, sound and input. For each module it gives the version in every release, what the change log says about it, and what was found in the file itself. The modules lie in `SYS:Kickstart`, `DEVS:`, `L:` and `LIBS:` of an installed system. How the parts work is explained elsewhere, in [The USB Stack](../09_devices/usb_stack.md), [Block Storage](../09_devices/block_storage.md), [bsdsocket.library](../10_networking/bsdsocket.md) and [Sound](../09_devices/ahi_audio.md).

## How to Read the Tables

- FE is the Final Edition. "4.1 U3" is the update of 2011, "FE U3" that of 2025. Dates are in the [Release Matrix](release_matrix.md).
- "Stated" is what a change log or read-me says. Without a remark it is a claim that nobody here checked.
- A change log alone does not tell you what your program can use. `getaddrinfo()` got its code in FE U3, and the log does not mention it; for USB sound one update brought the functions and the next one the transport, but no package has a driver for a sound card. Where file and announcement differ, the text says so.

## Improvements

If you are deciding on an update: USB, encryption and sockets gained most in FE Update 3, disks in FE Update 2.[^improved]

| Topic | Since |
|---|---|
| USB 2.0 through an EHCI (Enhanced Host Controller Interface) driver; not on Classic Amigas | 4.1 U3 |
| Isochronous USB transfers, needed for sound and video devices, see [below](#isochronous-transfers-and-usb-sound) | functions of the stack: FE U2; EHCI driver: FE U3 |
| USB devices that do not follow the standard: repeated resets, ports switched off and on | FE U3 |
| Media Toolbox handles disks above 2 TB. This is the partitioning tool, not the file systems, see [below](#storage) | FE U1 |
| SATA of the P5040 and A1222, change of media | FE U2 |
| NTFS as an installed file system; files over SSH | FE; FE U2 |
| Network cards with RTL8168, RTL8111 and RTL8411 | FE U3 |
| `getaddrinfo()` and five related functions **work** | bsdsocket.library 4.370, FE U3 |
| Encryption: AmiSSL 5 instead of 3.7 of 2006 | FE U3 |
| Up to 24 more serial ports on PCI cards | FE U2 |

## Fixed Defects

As stated in the change logs; the last column names the entry:

| Defect | Fixed in |
|---|---|
| Crash at a warm restart in the USB disk driver | massstorage.usbfd 53.83, FE U1 |
| Crash of the OHCI and UHCI drivers when a device is removed during a transfer | 53.22 and 53.15, FE U2 |
| X5000/40: keyboard and mouse did not work on the internal USB. The driver sets up the port itself and, as a workaround, repeats failed transfers; the log expects a newer U-Boot to correct the port, too | ehci.usbhcd 53.26, FE U2 |
| Error in the write-through mode of the block cache, called "serious" by its author | diskio.library 53.21, FE U2 |
| Lock-ups of the serial driver on the X5000 | serial.device 54.6, FE U2 |
| Network drivers kept waiting requests at `S2_OFFLINE` and reported wrong event codes | four Ethernet drivers, FE U3 |
| Crashes when a gamepad is removed and plugged in again | Generic_USB.driver 53.9, FE U3 |

## Open Defects and Regressions

Two rows need attention before you install or partition anything: F3 can destroy data, and the first row can stop the USB stack right after an update.[^broken]

| Topic | State |
|---|---|
| **New in FE U3:** `usbsys.device` 53.31 can crash on a file with a long line in `DEVS:USB/fdclasses`, for example an icon | regression, see [below](#usb-stack-crash-on-long-lines-in-fdclasses) |
| [F3](../13_diagnostics/known_defects.md#f3-smartfilesystem-above-2-tib): SmartFilesystem 1.293 (Enhancer Software) writes to wrong blocks above 2 TiB: **data loss** | open; 1.290 of AmigaOS was not tested, and no package after 4.1 U5 contains a changed SmartFilesystem for hard disks |
| [F4](../13_diagnostics/known_defects.md#f4-other-limits-above-2-tib): wrong geometry from `mounter.library`; read errors of `usbdisk.device` | mounter.library is not in FE U3: open. massstorage.usbfd is newer (53.86); not retested |
| [N1](../13_diagnostics/known_defects.md#n1-name-functions-without-code): name functions without code | **fixed** in bsdsocket.library 4.370 |
| [N3](../13_diagnostics/known_defects.md#n3-service-names-in-getaddrinfo): service names in `getaddrinfo()` | **new in FE U3**: 4.370 returns success and port 0 for a service name, and error −8 without a socket type |
| [N2](../13_diagnostics/known_defects.md#n2-network-interface-added-again): crash after an interface is added again | not retested with 4.370 |
| [I3](../13_diagnostics/known_defects.md#i3-mouse-axes-in-amigainput): both mouse axes added to X | open: Generic_Mouse.driver is still 52.1 of 2007 |
| [I4](../13_diagnostics/known_defects.md#i4-getinterface-on-keyboarddevice): `GetInterface()` on keyboard.device | open: no newer keyboard.device than 53.12 |
| IPv6 | missing. The Roadshow documentation in FE U3 names it as a drawback to be resolved later |
| USB 3 (xHCI) | no driver in any package |

## USB

### USB Module Versions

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

A dot means that the package has no newer file. "X5000" marks a version on the X5000 disc that is not in the FE U1 archive. "?" stands for files that are not on the discs examined, which are for Classic Amigas; 4.0 had `highway.usbhcd` for a Zorro card.[^versions]

### USB Changes by Release

| Release | Changes, by the change logs |
|---|---|
| 4.1 U3 | USB 2.0. On the Sam460ex EHCI and OHCI cannot work at the same time because of an error in the chip; EHCI wins |
| 4.1 U4 | "Fixed several USB issues" |
| FE U1 | EHCI: PCI cards were ignored on machines with a built-in controller that is not a PCI device, such as the Sam460ex. Boot mouse driver: one kind of Logitech receiver. OHCI: packets of length zero |
| FE U2 | stack: new interface to the host controller drivers (version 2), functions for isochronous transfers, single drivers can be stopped with `USBCtrl`, restart although programs hold locks, new detach logic, log switches; a possible deadlock when the alternate setting of an interface changes is gone. EHCI: soft retries for slow devices. Hub: power returns after an overcurrent. Mass storage: a workaround for disks that report a failed inquiry although it succeeded. MIDI: works better behind a hub |
| FE U3 | EHCI: isochronous transfers, error recovery for USB 1 devices, speed. OHCI and UHCI: faster on the X5000. Stack: tracing, several pairs of vendor and product number in one function driver. HID (human interface devices): keyboards that report any number of keys, tablets. Mass storage: more sectors per track if the cylinder number is too large; two ports were freed twice |

### USB Stack Crash on Long Lines in `fdclasses`

At start the stack reads the driver descriptions in `DEVS:USB/fdclasses`, and it reads **every** file there, also icons. An icon is binary data, so its first "line" can be long. In the case that brought the defect to light it was a third-party icon with 9418 bytes up to the first line end.[^icon]

| | 53.22 (FE U2) | 53.31 (FE U3) |
|---|---|---|
| Line longer than 1024 bytes | cut at 1024 (0x010017FC) | the buffer is enlarged **once by 1024 bytes**, then the whole line is copied (0x010013E0 to 0x01001454) |
| Result | "Error processing FDInfo" in the log; the start goes on | writes behind the buffer |

With 53.31 the process "USB stack Process" crashed at each of three starts, shortly after "Reading FD descriptors...". The drivers of the Kickstart had started before and went on, among them the simple keyboard and mouse. No driver description from disk was reported after that, so what you lose should be the drivers that are loaded from disk, such as `hid.usbfd` with wheel, extra keys and gamepads.

**Keep no icons and no other foreign files in `DEVS:USB/fdclasses`.** With FE U2 such an icon was harmless, so look for it before the update:

```sh
List DEVS:USB/fdclasses PAT #?.info
```

If you write a USB driver, do not install an icon there.

The same start revealed a second weak point, `hid.usbfd` 53.23 crashing when `nonvolatile.library` cannot be opened. That happens in an emulator without NVRAM and is not expected on a real board; see [Regressions](regressions.md#hidusbfd-5323-without-nonvolatilelibrary).

### Isochronous Transfers and USB Sound

An isochronous transfer has a reserved time slot in each frame and no repetition after an error. Sound and video devices need it, and it came in two halves:[^iso]

| Layer | FE U2 | FE U3 |
|---|---|---|
| Functions in `usbsys.device` | present: `main` grew from 66 to 74 slots | present; 76 slots |
| Code in `ehci.usbhcd` | **none visible**: 53.26 has no message about isochronous transfers | messages about iTD and siTD, the descriptors for fast and for slow devices behind a hub, and about a full schedule |
| Code in `ohci.usbhcd`, for USB 1 cards | present, already in 53.21 of FE U1; not more than 4096 bytes per transfer | the same |
| Driver for a USB sound card in the package | none | **none**: the only new function drivers outside the Kickstart are `hid` and `camdmidi` |

A program for FE U2 finds the functions, but on an EHCI controller, the only kind inside an X5000, nothing seems to carry the transfers. With FE U3 the path is complete, and a user who plugs in a USB sound card still hears nothing without a driver from elsewhere. Whether the transfers work was not tested.

### Debug Switches of the USB Stack

FE U3 brought a switch that its change log does not mention. `VALIDATEIO` makes the stack look at the buffer of each request: it reads the page attributes of the first and the last byte when the request is sent, and refuses it if one of the two pages is not mapped or not open to user programs. That finds NULL and wild pointers. It cannot find a buffer that is too short, that was freed while its page is still mapped, or that is freed after the request was sent.[^switches]

| Switch | Since | Effect |
|---|---|---|
| `LOG_ATTACHMENT`, `LOG_HCDCALLS`, `LOGTOSERIAL` | FE U2 | more log lines; the last one sends them to the serial port. In U-Boot: `usbsys_log_attachment`, `usbsys_log_hcdcalls`, `usbsys_log_toserial` |
| `VALIDATEIO` | FE U3 | checks the memory pages of the buffer of a request and rejects invalid ones. In U-Boot: `usbsys_validateio` |

The switches are environment variables below `usb/system/`, for example `ENV:usb/system/VALIDATEIO`; the value 1 turns them on. The U-Boot variables of the three switches of FE U2 already work while the system boots; once the stack has started completely, the environment variable takes precedence if it exists.

## Storage

**Do not rely on the "more than 2 TB" of FE U1.** It applies to the partitioning tool. The tool can create such partitions, but SFS and the mounter did not handle them correctly in the tests behind F3 and F4. Limits by file system are in [Disks and Partitions](../09_devices/disks_and_partitions.md#large-disks).

FE U3 contains no disk driver, no mounter.library and no diskio.library. Everything about disks is at the level of FE U2, apart from USB disks. If you own an X5000, check which SATA driver it runs. The driver got a new name in FE U2, and the kicklayout must name the new one; an X5000 disk with the kernel of FE U3 was still running `p5020sata.device` 54.69.[^storage]

| Driver | Course | Stated |
|---|---|---|
| Silicon Image 0680, 3112, 3114, 3512 | 4.1 U2: 53.3; U3: 53.8; U5: 53.15; FE: 53.20; FE U2: 53.22 | U5: UDMA by default, except on AmigaOne XE and Micro. FE U2: base address from the resource range instead of the PCI register, which gives the address on the bus; memory leak |
| `a1ide`, `peg2ide`, `it8212ide`, `lsi53c8xx` | from U3: 53.8; U5: 53.15; later: 53.22 | as above |
| `sb600ide`, `sb600sata` (X1000) | `sb600ide` U6: 53.15; both FE U2: 53.22 | as above |
| `sam460sata.device` | U3: 53.8; U5: 53.15; FE: 53.20; FE U2: 53.22 | – |
| `p5020sata.device`, from FE U2 `p50x0sata.device` | X5000 disc: 54.69; FE U2: 54.79 (16.1.2020) | new name; A1222; coherent memory for descriptors; change of media reported to file systems; wrong queue length for ATAPI commands |
| `diskio.library` | FE: 53.14; FE U2: 53.21 | write-through error; flush without a valid request |
| `mounter.library` | FE: 53.2; FE U1: 53.19; FE U2: 53.20 | FE U1: "stability fixes". FE U2: media without partitions, such as floppies, may again use a unit number that exists; the code of 53.20 is practically that of 53.19 |
| `ramdrive.device` | 52.4; 52.6; FE U2: 54.1 | 64-bit commands, so that it can carry SFS or NGFS |
| Media Toolbox and `SP_Engine` | 4.1 U3: SP_Engine 53.10; FE: 53.13; FE U1: 53.14 with Media Toolbox 53.4 | FE U1: more than 2 TB |

## File Systems

None of these files is in FE U3. The catalog with measured limits is in [File System Catalog](../05_dos/filesystem_catalog.md).[^versions]

| File system | Course | Remarks |
|---|---|---|
| FastFileSystem | 52.5; 4.1 U2: 53.2 | no newer version found |
| SmartFilesystem | 1.277; 4.1 U2: 1.286; U5: 1.290 | not on the X5000 disc; the X5000 test disks have 1.293 from [Enhancer Software](enhancer_software.md) |
| JXFileSystem | 4.1 U2: 4.34 | – |
| NGFileSystem | X5000 disc: 54.34 (9.11.2016) | calls itself "Interim X-5000 version"; not updated since. `NGFCheck` 54.23. See [NGFS](../05_dos/ngfs.md) |
| CDFileSystem | 52.11; 4.1 U2: 53.2; FE: 53.4; FE U2: 53.8 | FE U2: buffer overflow with long CD-TEXT |
| NTFileSystem3G | FE: 53.32; FE U2: 54.5 | FE U2: NTFS-3G of 2016; crash when the same partition was formatted twice; needs filesysbox.library 54.3 |
| `filesysbox.library` | FE: 53.38; FE U2: 54.9 | FE U2: 32-bit user numbers; new files get the protection 775 instead of 700 |
| CrossDOSFileSystem | 52.3; 4.1 U2: 53.3; U3: 53.7; FE: 53.11 | – |
| `ram-handler` | 52.2; 53.2; U3: 53.3; FE: 53.171; X5000 disc, FE U1: 53.172; FE U2: 54.24 | FE U2: faster count of used blocks; `Inhibit()` always works; hard links to drawers may not form a loop; names with colon or slash refused |
| `env-handler` | 52.2; FE: 54.5; FE U2: 54.18 | FE U2: write protection also holds when the size of a file is changed; names with colon or slash refused |
| `appdir-handler` | FE U2: 54.17 | was a part of dos.library, now a file |
| `ssh2-handler` | FE U2: 53.12 | new: SFTP. The change log says that it uses AmiSSL 4, but the package contains no AmiSSL |

## Network

### Name Functions: `getaddrinfo()` in 4.307 and 4.370

The six newer functions that translate names into addresses, `getaddrinfo()` among them, work from bsdsocket.library 4.370 of FE U3 on. In every older version they share one stub that returns 0, which means success, but no address; a program that trusts the result goes on to read through a NULL pointer.

bsdsocket.library stood still from February 2012 to September 2025. Its interface has the same size in 4.307 and 4.370, 672 bytes, but not the same content:[^resolver]

| Function | 4.307 | 4.370 |
|---|---|---|
| `gethostbyname_r()`, `gethostbyaddr_r()`, `getaddrinfo()`, `freeaddrinfo()`, `gai_strerror()`, `getnameinfo()` | one common function that returns 0, already so in 4.289 of 2007 | six different functions with code |
| `getaddrinfo("127.0.0.1", "80", ...)` | returns **0, which means success**, and leaves the result NULL | returns 0 and one entry with the right address and port |
| `getaddrinfo()` with "http" and `SOCK_STREAM` | the same | returns 0, but the entry has **port 0** |
| `getaddrinfo()` with "80" and socket type 0 or NULL hints | the same | −8, `EAI_SERVICE` |
| `getnameinfo()` with this entry | not called | "127.0.0.1", "80" |
| `gai_strerror(EAI_NONAME)` | NULL | a text |

So check the version before the call:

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

In 4.370 itself, set `ai_socktype`, and pass the port as a number. `SBTC_HAVE_GETHOSTADDR_R_API` is another test: 4.307 does not know the tag, 4.370 answers TRUE.

The C library allows for older versions, too: by the change log, newlib.library 53.87 of the same update has a substitute for a missing or broken `gethostbyname_r()` in bsdsocket.library.[^newlib]

Whether a version between the two, published elsewhere, has the functions is not known. Eighteen slots of 4.370 still share one function, but none of the six above. More on versions: [bsdsocket.library](../10_networking/bsdsocket.md#functions-without-code).

On a time axis the gap before 4.370 shows its size, and two more parts stood still in the same way, the encryption library and the core of the sound system:

<img src="assets/network_audio_standstill.svg" width="1000" alt="Time axis from 2005 to 2026 with three rows: bsdsocket.library with versions in 2007, 2009, 2010 and 2012 and then none until 4.370 in September 2025; AmiSSL 3.7 of April 2006 and 5.25 of October 2025; ahi.device 6.6 of September 2005 on every disc; dashed lines mark the releases from 4.0 to FE Update 3">

*Follow a dashed release line downward: FE, FE U1 and FE U2 cross all three rows without meeting a new file.*[^standstill]

### Roadshow

| Release | bsdsocket.library | Stated |
|---|---|---|
| 4.0 | 4.289 (26.8.2007) | – |
| 4.1 U2 | 4.292 (11.3.2009) | – |
| 4.1 U4 | 4.302 (13.9.2010) | "much improved DHCP support" |
| 4.1 U5 | 4.307 (9.2.2012) | network starts in the background |
| FE, FE U1, FE U2 | unchanged | – |
| FE U3 | 4.370 (25.9.2025), Roadshow 1.15 | "bug fixes, improvements and additions"; `CheckRoadshowConfig`, `Offline`, `Online`, `SampleNetSpeed`; `wget` with SSL |

### Ethernet Drivers

A protocol stack notices that a card went offline when the driver returns its waiting requests. Until FE U3, the four drivers in the first rows kept them. By the change log, `S2_OFFLINE` now returns them, `S2_ONLINE` and `S2_OFFLINE` set `ios2_WireError` correctly, and the aborting of `S2_ONEVENT` requests on exit is repaired; see [SANA-II Network Drivers](../10_networking/sana2_drivers.md#keeping-requests-on-s2_offline).

FE U2 had worked on the speed of the two Realtek drivers. Interrupts are now masked while one is handled, so that the task of the driver gets through all waiting packets, which the log calls "a nice speed increase". It also cured an error: after the first accepted packet of a burst, the others were not offered to the reader of unknown packet types.[^logeth]

| Driver | Course | Stated |
|---|---|---|
| `rtl8139.device` | FE: 53.4; X5000 disc: 53.5; FE U2: 53.6; FE U3: 53.11 | see above; FE U3 also: receive pointer after an error, error code of `S2_ONEVENT` |
| `rtl8169.device` | FE: 53.4; X5000 disc: 53.5; FE U2: 53.6; FE U3: 53.9 | see above; FE U3: PCI Express chips 8168, 8111, 8411 |
| `rtl8029.device` | 52.6; 4.1 U2: 53.2; X5000 disc: 53.5; FE U3: 53.6 | FE U3 only |
| `via-rhine.device` | FE: 53.5; X5000 disc: 53.6; FE U3: 53.7 | FE U3 only |
| `eth3com.device`, `ppc460ex_eth.device` | FE: 53.3 | – |

The new chips of the last update were partly known before. `rtl8169.device` 53.6 already had the PCI identifiers 0x8136, 0x8167, 0x8168 and 0x8169 of Realtek in its table, and 53.9 adds only 0x10EC:0x8161. So the new support must be mostly in the handling of the chips, not in their recognition. The change log names four tested cards.[^ethernet]

The built-in Ethernet of the X5000 is missing in the table because its driver, `p50x0_eth.device`, is in no AmigaOS disc or FE update examined. Version 52.6 (16.5.2018) is in [Enhancer Software](enhancer_software.md) since 1.4.

### AmiSSL

Without FE U3 or a separate AmiSSL, a system cannot be expected to open a current HTTPS site, because its encryption library is from 2006, before TLS 1.2. AmiSSL is also distributed on its own. How a program opens it and makes a TLS connection is in [TLS with AmiSSL](../10_networking/tls_with_amissl.md).[^amissl]

| Package | Version |
|---|---|
| 4.0 | 3.7 (2.4.2006), based on OpenSSL 0.9.7g by its file name |
| 4.1 to FE U2 | no newer version |
| FE U3 | 5.25 (12.10.2025), `amissl_v360.library`; the change log says 5.24 |

## Audio

The core of AHI is from 2005, and only the drivers around it changed. FE U3 has no audio module except the MIDI driver for USB. For the CMI8738 the author of the change wrote that the driver still has to be checked on Classic machines. Playback of sound files gained in FE U2: `sound.datatype` 53.7 plays with a higher priority, so that sound continues under full CPU load, and works again on Classic machines. See [Sound](../09_devices/ahi_audio.md).[^versions]

| Module | Course | Stated |
|---|---|---|
| `ahi.device` | 6.6 (27.9.2005) on every disc; no update archive contains the file | – |
| AHI preferences | 6.2; FE: 6.5 | – |
| `audio.device` | 52.1; 4.1 U2: 53.2; FE for Pegasos II, Sam460ex and X5000: 53.3 | – |
| `sm502.audio` (Sam460ex) | U5: 6.3; FE: 6.5 | U5: new, for the AmigaOne 500. The read-me of U3 already names a sound driver for the Sam460ex, but its archive has none |
| `cmi8738.audio` | FE: 5.17; X5000 disc: 5.18 | FE U2: polling with a timer instead of interrupts on Sam boards |
| `cs4281.audio` | FE: 5.5; X5000 disc: 5.7 | FE U2: repaired "to actually work again" |
| `camd.library` (MIDI) | U5: 53.2; FE: 53.6; FE U2: 53.7 | U5: new in the OS; FE U2: `MIDI_RecvHook` and `MIDI_PartHook`, which call a program for incoming data and for changes of the participants |

## Input and Ports

A touch screen, or the tablet of a virtual machine, may behave differently after FE U3, because `hid.usbfd` 53.23 treats pointing devices that report absolute positions as tablets. Exchanged keys should now also work in the boot menu, since the simple keyboard driver 52.9 uses the same key remapping as the HID driver.[^input]

| Module | Course | Stated |
|---|---|---|
| `input.device` | 52.2; 53.3; U5: 53.4; FE: 53.5; FE U2: 53.6 | – |
| `keyboard.device` | 52.1; U3: 53.5; U5: 53.10; FE: 53.11; X5000 disc: 53.12 | U3: keyboards of the AmigaOne; the exchange of the Alt and Amiga keys is in `keymap.library` 53.3, with the firmware variable `keymap_swapaltamiga` |
| `AmigaInput.library` | 52.2; 4.1 U2: 53.1; FE: 53.3; FE U2: 53.4 | – |
| `Generic_USB.driver` | 52.1; 4.1 U2: 53.3; FE U3: 53.9 | devices with an unequal number of X and Y axes; several buttons or axes with one number; crash with an empty product name |
| `Generic_Mouse.driver` | 52.1 in all packages | – |
| AmigaInput preferences | 52.5; 4.1 U2: 53.10; FE U2: 53.13; FE U3: 53.14 | FE U2: the last entry of the lowlevel list was missing. FE U3: crashes with the driver "none" and with missing units |
| Input preferences | FE U2: 53.6 | exchange of Alt and Amiga keys is on by default from the X5000/20 on |
| `serial.device` | 52.1; FE: 53.9; X5000 disc, FE U1: 54.1; FE U2: 54.6 | FE U1: Pegasos II. FE U2: PCI cards with 16C550 chips; A1222; handshake errors; crash at expunge |
| `timer.device` | 52.4; 53.1; FE: 53.2; FE U2: 53.4 | A1222 |

## Version Mismatches Between Change Log and Archive

Quote the version of the file, not of the log, in a bug report. For the modules of this article the two disagree four times; IPrefs, ContextMenus and `datatypes.library` have such differences too, see [Graphics and GUI History](graphics_gui_history.md#workbench-and-its-libraries).[^versions]

| Release | Module | Announced | In the archive |
|---|---|---|---|
| FE U2 | `launch-handler` | 54.28 | 53.39 |
| FE U2 | Mounter | 53.1 | 53.2 |
| FE U2 | `SATAControl` | 54.1 | 54.3 |
| FE U3 | AmiSSL | 5.24 | 5.25 |

## Not Known

- Speed and stability of isochronous transfers, and whether the UHCI driver supports them; `uhci.usbhcd` 53.16 has no message about them.
- Whether the crash of the OHCI driver on removal is really gone. The change logs describe the cause; it was not tried.
- Whether `massstorage.usbfd` 53.86 reads beyond 2 TiB.
- What Roadshow 1.15 changed besides the functions tested; its documentation in the archive has no list of changes by version.
- Behavior of the four Ethernet drivers after `S2_OFFLINE` on real cards.

## References

- AmigaOS 4.1 Update 3 archive, read-me; Updates 4, 5 and 6 archives, `ReadMe.guide`
- FE Update 1, FE Update 2 with hotfix, and FE Update 3 archives, `ChangeLog.guide`, chapters USB, Devices, Kickstart (CDFileSystem, env-handler), Handlers, RAM Disk, Networking, Libraries, Preferences, System (Media Toolbox, Mounter), AmigaDOS (SATAControl)
- FE Update 3 archive, `Documentation/Roadshow`
- SDK 54.25: `usbfd.doc`, `usb/system.h`, `interfaces/usbsys.h`, `interfaces/bsdsocket.h`

## See Also

- [Final Edition Update 3](update3.md)
- [Regressions](regressions.md)
- [Graphics and GUI History](graphics_gui_history.md)
- [Release Matrix](release_matrix.md)
- [The USB Stack](../09_devices/usb_stack.md)
- [Block Storage](../09_devices/block_storage.md)
- [AmigaInput](../09_devices/amigainput.md)
- [Known Defects](../13_diagnostics/known_defects.md)

[^improved]: Change logs and read-me files of the releases. In the files themselves were found: the EHCI driver, the isochronous functions, the reset messages of `hub.usbfd` 53.20, one more PCI identifier for the network cards, NTFS and AmiSSL. The socket functions were read in the code and tried on the emulated X5000.
[^broken]: The state follows from which files the packages contain; the USB crash and N3 were seen on the emulated X5000 with FE U3.
[^icon]: Disassembly of both versions: 53.22 at 0x010017FC, 53.31 at 0x010013E0 to 0x01001454 (link addresses). Both results observed with the same icon on the emulated X5000. With the icon removed, one start went through: "...FD infos read", then "USB stack fullbooted". Which drivers are lost is our conclusion.
[^iso]: Slot counts from the running systems and, for FE U3, from the file; the messages are strings in the drivers. That nothing carries the transfers in FE U2 is concluded from the missing messages.
[^switches]: Change log of FE U2 for the first three switches and the value 1; names read in the file. `VALIDATEIO` from the disassembly of `usbsys.device` 53.31, 0x010060E8; what it cannot find follows from that code.
[^standstill]: Dates from the version strings given in the tables under [Roadshow](#roadshow), [AmiSSL](#amissl) and [Audio](#audio); release dates from the [Release Matrix](release_matrix.md#releases).
[^newlib]: Change log of FE Update 3, entry newlib.library 53.87; not tried.
[^logeth]: Change logs, entries rtl8139.device and rtl8169.device 53.6 (FE Update 2, chapter Devices) and the four drivers in FE Update 3, chapter Networking. The log writes `S2_EVENT`; the command is `S2_ONEVENT` in SDK `devices/sana2.h`.
[^versions]: Version strings of the files in each package, against the change log of the same archive.
[^storage]: Version strings of the files in each package. The old SATA driver was loaded on the disk used for the FE U3 tests on the emulated X5000.
[^resolver]: Tried on the emulated X5000 with FE U1 (4.307) and FE U3 (4.370); the slots also read in FE U2, the code in both files. The files of 4.0, 4.1 U2 and 4.1 U4 (4.289, 4.292, 4.302) have the same stub in the same six slots.
[^ethernet]: PCI tables read in the files; `p50x0_eth.device` 52.6 also runs on the test systems. That the support lies in the handling is our conclusion.
[^amissl]: Versions of the files; the OpenSSL version of AmiSSL 3.7 is taken from its file name. The statement about HTTPS is our conclusion from the date.
[^input]: The tablets are stated in the change log. The effect on touch screens and virtual machines and that on the boot menu are our conclusions.
