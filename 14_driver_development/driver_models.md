[← Home](../README.md) · [Driver Development](README.md)

# Driver Models by Device Class

> **Type**: concept
> **Applies to**: AmigaOS 4.1 Final Edition; measured on Update 1 components for the AmigaOne X5000 (kernel 53.89) in the QEMU X5000 machine. Classic Amiga, Pegasos II and Sam460ex are named where they were compared

## Overview

AmigaOS 4 has no driver framework in the sense of the Linux device model. There is no bus core that matches a table of IDs and calls `probe()`, no common driver structure and no device tree of bound hardware. Instead each device class has its own contract, and only some of those contracts are Exec devices. A SATA driver is an Exec device; a graphics driver is a library that ends in `.chip`; an audio driver is a library that another device opens; a USB function driver is a library that runs as a process; a joystick driver is a library that is read from a timer interrupt.

So the first question for a new driver is not "how do I write an AmigaOS 4 driver" but "which of the contracts do I implement, and who will call me". This article answers that for every class. Other articles then build one of each: [an Exec device](exec_device_skeleton.md), [a PCI driver core](pci_drivers.md), [an AHI driver](audio_drivers.md) and [a USB function driver](usb_function_driver.md).

What all classes share is small, and it is the whole common layer:

1. Every native driver is an ELF module with a **resident tag** and at least one **interface**. A device exports a manager interface called `__device`, a library exports `__library` [SDK: `exec/interfaces.h`] [Live]. On a Classic Amiga some 68k drivers remain, without interfaces: `trackdisk.device` 52.3, `scsi.device` 52.5 and `paula.audio` 4.33 [Live].
2. Hardware on PCI is found through the `pci` interface of expansion.library. Hardware inside the P5020 is not enumerated at all; the driver knows the address [AutoDoc: `expansion.doc`] [RE: x5000-emu, `docs/x5000-peripherals.md`].
3. Interrupts go through one call, `IExec->AddIntServer()`, for PCI cards and on-chip units alike [AutoDoc: `exec.doc/AddIntServer`].

## Architecture

```mermaid
flowchart TB
    subgraph SVC["System services"]
        DOS["dos.library"] --> FS["File system process"]
        GFX["graphics.library"]
        AHI["ahi.device"]
        NET["TCP/IP stack"]
    end
    subgraph DRV["Drivers"]
        SATA["p5020sata.device,<br/>block device"]
        CARD["PCIGraphics.card"] --> CHIP["ATIRadeon.chip,<br/>RadeonHD.chip"]
        AUD["DEVS:AHI/*.audio"]
        ETH["DEVS:Networks/*.device"]
    end
    subgraph USBG["USB"]
        UD["usbdisk.device,<br/>block device"] -->|"transfers"| USB["usbsys.device,<br/>the stack"]
        USB <-->|"starts it /<br/>its transfers"| FD["*.usbfd library"]
        FD -->|"massstorage<br/>creates"| UD
        USB --> HCD["*.usbhcd device"]
    end
    K["Hardware access: expansion.library, IExec, registers"]
    FS --> SATA & UD
    GFX --> CARD
    AHI --> AUD
    NET --> ETH
    SATA & CHIP & AUD & ETH & HCD --> K
```

The arrows show who calls whom, unless their label says something else. `usbsys.device` is in the middle of its class: it calls the host controller driver below it and starts the function drivers, which send their transfers back through it. `massstorage.usbfd` closes a loop: it creates `usbdisk.device` and needs mounter.library, so a USB disk appears to DOS as one more block device [RE: strings of `massstorage.usbfd` 53.83]. Its transfers go through the USB stack and not to a controller of its own: the task of `massstorage.usbfd` holds the claim on the interface ([The USB Stack](../09_devices/usb_stack.md)).

### The four module kinds

| Kind | Exported interface | Called by | Runs in | Classes |
|---|---|---|---|---|
| Exec device | `__device`, 10 methods | any task that has an IORequest | caller's task, then usually a unit task | block, network, serial, keyboard, USB host controller |
| Private library | `main`, contract of the class | exactly one framework module | framework's task, or an interrupt | graphics, 3D, audio, AmigaInput |
| Library started as a program | `main` with `USBFDRunFunction()` or `USBFDRunInterface()` | USB stack | its own process | USB function |
| Handler | DOS packets or a vector port | dos.library | its own process or the caller's | file systems, port handler |

A fifth kind, the **resource**, is no driver interface but a lookup by name: `IExec->OpenResource()` returns a pointer and there is no open count, no close and no common structure behind it [AutoDoc: `exec.doc/OpenResource`]. On the running system most entries of the resource list do not have a valid library version, because they are not libraries [Live].

### `__device`: the native device contract

The size of a native interface shows how the device contract relates to the library contract. On the X5000 system, the `__library` interface of every library is 92 bytes and the `__device` interface of every device is 100 bytes [Live]. An interface has a 60-byte header, so these are 8 and 10 methods. The two extra ones are the last two here:

```c sdk=exec/interfaces.h
struct DeviceManagerInterface
{
    VOID               APICALL (*Open)        (struct DeviceManagerInterface *Self,
                                               struct IORequest *ior, uint32 unit,
                                               uint32 flags);
    APTR               APICALL (*Close)       (struct DeviceManagerInterface *Self,
                                               struct IORequest *ior);
    VOID               APICALL (*BeginIO)     (struct DeviceManagerInterface *Self,
                                               struct IORequest *ior);
    VOID               APICALL (*AbortIO)     (struct DeviceManagerInterface *Self,
                                               struct IORequest *ior);
};
```

(The excerpt leaves out `Obtain`, `Release`, `Expunge`, `Clone`, `LibExpunge` and `GetInterface`, which a library has too.)

A device may add interfaces of its own next to `__device`. That split is the best guide to the character of a class [Live]:

| Exports only `__device` | Exports `__device` and `main` |
|---|---|
| `p5020sata.device`, `p50x0_eth.device`, `rtl8139.device`, `serial.device`, `keyboard.device` | `timer.device`, `input.device`, `console.device`, `clipboard.device`, `ramdrive.device`, `ahi.device`, `usbsys.device`, `*.usbhcd`, `diskimage.device`, `printtofile.device` |

Drivers for a piece of hardware are plain command devices. The devices that have methods are system services, with one exception: the USB host controller drivers, whose `main` interface manages endpoints.

## Who loads a driver, and when

The time of loading decides what a driver may use. The bold arrow is the border: to the left of it there is no DOS, no process and no file.

```mermaid
flowchart LR
    subgraph L1["Kernel: residents of the Kickstart"]
        direction TB
        A["63: graphics.library,<br/>card and chip"] --> B["-45: mounter.library"]
        B --> C["-46: SATA driver,<br/>USB host drivers,<br/>USB boot function drivers"]
        C --> D["-48: usbsys.device,<br/>starts the USB stack"]
    end
    subgraph L2["dos.library"]
        direction TB
        E["File system of the<br/>boot partition"]
    end
    subgraph L3["Startup scripts"]
        direction TB
        F["USBCtrl START:<br/>function drivers from disk"]
        H["Network stack:<br/>its device"]
        G["Start sound: AHI,<br/>audio drivers"]
    end
    subgraph L4["First user"]
        direction TB
        I["OpenDevice():<br/>serial, printer"]
        J["Warp3D, AmigaInput:<br/>their drivers"]
    end
    L1 ==>|"from here on:<br/>DOS, processes, files"| L2
    L2 --> L3 --> L4
```

*Order and priorities: kernel 53.89 on the emulated X5000 [Live], see [Resident Modules](../02_boot/resident_modules.md) and [Startup to Workbench](../02_boot/startup_to_workbench.md). In FE Update 3 `ehci.usbhcd` has −45. The mounter finds the partitions on the left side; their file systems start on the right side.*

**From the Kickstart.** The module is listed in the kicklayout. amigaboot reads the file, and `Kickstart/loader` links it into memory before the kernel starts. Its resident tag is initialized before dos.library exists. The boot log shows it plainly: `p5020sata.device` prints `Library "dos.library" not found` and carries on [Live]. Such a driver cannot read a preferences file, cannot start a process and must run from what is in the kicklayout. See [kicklayout and loader](../02_boot/kicklayout_and_loader.md) and [resident modules](../02_boot/resident_modules.md).

**From disk during startup.** The network device and the audio drivers are loaded by the software that uses them, in the startup scripts.

**On demand.** `IExec->OpenDevice()` finds a device in `DEVS:` when no module of that name is in memory. A name with a path works too: `Networks/rtl8139.device` was loaded and initialized by a plain `OpenDevice()` [Live]. The device list that a system shows is therefore a record of what was used, not of what exists.

### Loading per class

| Class | Module | Opened by | When |
|---|---|---|---|
| Block | `*.device` in Kickstart | its own resident tag starts it; units are announced to mounter.library or listed in `diskboot.config` | cold start, priority −46 |
| Optical | none of its own: the SATA, IDE or USB block driver | `CDFileSystem`, started by the mounter | cold start or medium inserted |
| File system | Kickstart module or `L:` handler | dos.library, at first access or at mount | after the mounter found a partition |
| Graphics | `PCIGraphics.card` and one `*.chip` | graphics.library opens the card, the card opens the chip | cold start, priority 63 |
| Warp3D | `LIBS:Warp3D/HWdrivers/*.library` and `GFXdrivers/*.library` | `Warp3D.library` | first 3D program |
| Warp3D Nova | `LIBS:Warp3DNova/W3DN_*.library` | `Warp3DNova.library` | first 3D program |
| Audio | `DEVS:AHI/*.audio` | `ahi.device` | when mode files are added, then at each AudioID use |
| Network | `DEVS:Networks/*.device` | TCP/IP stack, named in `DEVS:NetInterfaces/` | startup scripts |
| USB host | `*.usbhcd` in Kickstart (also `DEVS:USB/hcd`) | `usbsys.device` | priority −48 |
| USB function | `*.usbfd` in Kickstart or `DEVS:USB/fd` | USB stack, by descriptor match | when a device is attached |
| Input | `keyboard.device`, HID function driver, `LIBS:AmigaInput/*.driver` | `input.device`, USB stack, AmigaInput.library | cold start, attach, first use |
| Serial | `serial.device` in `DEVS:` | `OpenDevice()` or the port handler | first use |
| Printer | `printer.device`, then a file in `DEVS:Printers` | `PRT:` or a program | first use |
| Resources | resident module | nobody: `OpenResource()` only looks it up | cold start |

Sources: boot log and lists of the running system [Live]; `usbresource.doc` and `usbfd.doc` for USB [AutoDoc]; [3D overview](../07_3d/3d_overview.md) for the 3D files.

## The classes one by one

### Block devices

The class contract is the trackdisk command set, extended by 64-bit commands and SCSI pass-through. The device answers the new style device query, and the answer is the most reliable description of what it can do. `p5020sata.device` 54.69 reports device type 5 (trackdisk) and these commands [Live]:

| Group | Commands |
|---|---|
| Classic | `CMD_READ` 2, `CMD_WRITE` 3, `CMD_UPDATE` 4, `CMD_CLEAR` 5, `TD_MOTOR` 9, `TD_FORMAT` 0x0B, `TD_CHANGENUM` 0x0D, `TD_CHANGESTATE` 0x0E, `TD_PROTSTATUS` 0x0F, `TD_ADDCHANGEINT` 0x14, `TD_REMCHANGEINT` 0x15, `TD_GETGEOMETRY` 0x16 |
| SCSI | `HD_SCSICMD` 0x1C |
| 64-bit | `NSCMD_TD_READ64` 0xC000, `NSCMD_TD_WRITE64` 0xC001, `NSCMD_TD_FORMAT64` 0xC003 |
| Mounter | `NSCMD_TD_GETGEOMETRY64` 0xA004, `NSCMD_TD_CHANGEUNIT` 0xA005 [SDK: `libraries/mounter.h`] |
| Not named in the headers read here | 0x1D, 0x1E |

`HD_SCSICMD` is what makes one driver serve disks and optical drives: a file system for CDs sends SCSI commands through it. The driver looks for no PCI device; the two SATA controllers are on the P5020 and their addresses are constants [RE: x5000-emu, `docs/x5000-peripherals.md` §9].

Each port has a task at priority 12, `p5020sata.device Port 0` and `Port 1`, and each has an interrupt server named `SATA Interrupt Handler` on virtual interrupts 84 and 85 [Live]. The driver uses `StartDMA()` and `GetDMAList()` to turn the caller's buffer into physical segments [RE: `p5020sata.device.kmod` 54.69, interface call offsets 672 and 680]. From FE Update 2 on, the driver is called `p50x0sata.device` ([Drivers and Network History](../16_updates/drivers_network_history.md)). The older PCI IDE drivers (`sii3112ide.device`, `sii3114ide.device`, `it8212ide.device`) contain no such calls [RE: same scan]. How a driver announces its units is in [DOS boot](../02_boot/dos_boot.md).

### Optical drives

There is no optical driver class. An ATAPI drive is a unit of the SATA, IDE or USB mass storage driver, and `CDFileSystem` works on that unit. On the test system `CDFileSystem` 53.4 runs as two processes, `ICD0` and `ICD1`, on units of `diskimage.device`, which presents an image file as a drive [Live]. A `cd.device` does not exist: `OpenDevice("cd.device", 0, ...)` fails with `IOERR_OPENFAIL` (−1) [Live].

### File systems

A file system is a program that dos.library starts as a process, one per mounted volume. The task list shows `ADH0/SmartFilesystem 1.293`, `IDF0/FastFileSystem 53.2` and `ICD0/CDFileSystem 53.4`, all with a priority set by the mount entry [Live]. SmartFilesystem 1.293 is a part of [Enhancer Software](../16_updates/enhancer_software.md), not of AmigaOS.

The contract exists in two forms. The old one is DOS packets on a message port, the same as in AmigaOS 3.x. The new one, since dos.library 53.95, is the **vector port**: a message port followed by a table of functions.

```c sdk=dos/filehandler.h
struct FileSystemVectorPort
{
   struct MsgPort            MP;
   struct FileSystemVectors  FSV;
};
```

dos.library checks the port before each call. When it is a valid vector port and the entry for this function is not `NULL`, DOS calls the function directly in the context of the calling process; otherwise it falls back to a packet [SDK: `dos/filehandler.h`] [AutoDoc: `dos.dospackets.doc`]. A file system can thus move over function by function. The direct call saves two task switches per operation, and it costs the file system its implicit serialization: with packets one process handled one request at a time, with vectors any number of callers can be inside the code. The autodoc requires a semaphore or mutex around shared data [AutoDoc: `dos.dospackets.doc`]. A file system never touches interrupts or DMA. It passes the caller's buffer down to the block device in `io_Data`.

### Graphics: card and chip

Both modules are libraries with private `main` interfaces: `PCIGraphics.card` 84 bytes (6 methods), `ATIRadeon.chip` 80 bytes (5 methods) [Live]. The interfaces are only the entrance. The real contract is a Picasso96 `BoardInfo` structure that graphics.library allocates and the chip driver fills with function pointers: set the palette, pan, fill, blit [RE: x5000-emu, `docs/graphics-drivers.md` §1]. The SDK does not document it.

The board is found through the `pci` interface. The driver maps nothing itself: it reads the base address of the memory and register windows from the resource ranges. On the test system it installed `VBInt PCIGraphics.card (0)`, a server at priority 100, on virtual interrupt 56, for the vertical blank [Live]. `ATIRadeon.chip` uploads command processor microcode and draws by writing command packets into a FIFO window in the register space. It has no ring buffer in main memory, so the CPU carries every command to the card [RE: x5000-emu, `docs/graphics-drivers.md` §7.1]. Drivers for newer cards use a ring that the card reads by itself; see [graphics drivers](../06_graphics/graphics_drivers.md).

### Warp3D and Warp3D Nova

Both APIs repeat the pattern of a front library and private driver libraries. The front library finds out which board is in use and opens the driver for that chip family. The interfaces between them are not in the SDK. A 3D driver works on a chip that the 2D driver already owns; the arrangement for sharing the command processor and interrupts is not documented. On the R200 the 3D commands were seen going through the FIFO code of `ATIRadeon.chip` [RE: x5000-emu, `docs/qemu-patches.md` §3.152]; for the Radeon HD and RX resource managers see [graphics drivers](../06_graphics/graphics_drivers.md#sharing-the-gpu-with-3d). [Warp3D](../07_3d/warp3d.md) and [Warp3D Nova](../07_3d/warp3d_nova.md) cover the APIs above.

### Audio

The driver is a library whose `main` interface has the `AHIsub_` functions, documented for third parties: `AHIsub_AllocAudio()`, `AHIsub_Start()`, `AHIsub_Update()`, `AHIsub_Stop()`, `AHIsub_GetAttr()`, `AHIsub_HardwareControl()` and a few more [AutoDoc: `ahi_sub.doc`]. The driver tells AHI in the return value of `AHIsub_AllocAudio()` how much it wants to do itself. With `AHISF_MIXING` AHI mixes the channels in software and calls back into its mixer through a hook in the control structure.

The hardware is found by **library initialization failing or not**. The first program that opens `ahi.device`, on a stock system the start sound, makes AHI read the mode files in `DEVS:AudioModes`, and each file causes its driver to be opened ([AHI](../09_devices/ahi_audio.md)). The driver looks for its PCI IDs during its library init and gives up when there is no card. In the log this reads as a series of `Initializing native autoinit fm801.audio` followed by `Library "fm801.audio" not found` [Live]. With an emulated ES1370 added to the machine, `sb128.audio` printed `SB128 found!`, installed an interrupt server on virtual interrupt 57 and stayed loaded [Live]. The scan comes before the first sound is played.

The autodoc asks drivers not to mix in the hardware interrupt but to signal a task or cause a software interrupt, and it warns that the driver must clear the CPU caches when the card reads the buffer by DMA [AutoDoc: `ahi_sub.doc/AHIsub_Start`].

### Network

A network driver is a SANA-II device: `CMD_READ` and `CMD_WRITE` for packets, and a set of `S2_` commands for address, multicast and link state. The stack passes copy functions as tags at open time, so the driver does not have to know the buffer format of the stack [SDK: `devices/sana2.h`, `S2_CopyToBuff`, `S2_CopyFromBuff`]. Those of Roadshow are 68k code; a hook for native calls follows with the command `S2_SANA2HOOK`, see [SANA-II Drivers](../10_networking/sana2_drivers.md).

The interface file names the device; nothing is probed:

```text
device=p50x0_eth.device
hardwaretype=Ethernet
configure=dhcp
```

Drivers differ in how much of the new style convention they follow. `rtl8139.device` 53.5 answers `NSCMD_DEVICEQUERY` with type 7 (SANA-II) and lists the extensions `S2_ADDMULTICASTADDRESSES` 0xC000, `S2_DELMULTICASTADDRESSES` 0xC001 and `S2_SANA2HOOK` 0xC008. `p50x0_eth.device` 52.6, which belongs to [Enhancer Software](../16_updates/enhancer_software.md), rejects the query with `IOERR_NOCMD` (−3) [Live]. The on-chip driver runs a task `P50x0 Ethernet` at priority 20 and has servers on virtual interrupts 112 and 19 [Live].

### USB host controllers

A host controller driver (HCD) is an Exec device with two halves. The `main` interface (`struct USBHCDIFace`) manages functions and endpoints: initialize the root hub, add a function, add and remove an endpoint. The transfers themselves are `CMD_READ` and `CMD_WRITE` requests with an extended IORequest [AutoDoc: `usbhcd.doc`]. All three HCDs of the X5000 system export a `main` interface of the same size, 120 bytes [Live].

`ehci.usbhcd` serves the two controllers inside the P5020 and also PCI cards. It recognizes the machine first (`[EHCI] Found P50xx CPU` in the log), then starts one task per controller at priority 15 and one interrupt server each, on 60 and 61 [Live]. An HCD opened by a program returned error −6 (`IOERR_UNITBUSY`): a unit belongs to the USB stack [Live].

### USB function drivers

A function driver is a library with a `main` interface of 8 methods, and the stack runs one of them, `USBFDRunFunction()` or `USBFDRunInterface()`, on a new process. It matches descriptors, not addresses. The driver sees neither interrupts nor DMA: it allocates endpoints from the stack and sends requests with ordinary buffers. [The USB stack](../09_devices/usb_stack.md) has the details.

### Input

Input has three separate models:

- `keyboard.device` is an Exec device inherited from the classic system and still opened by `input.device`. Its strings name `ps2.resource`, `psc.resource` and `cw_keyboard.device` as hardware sources [RE: `keyboard.device.kmod` 53.12]. None of them exists on the X5000 [Live], so the device is present there and has no hardware behind it [Inferred].
- USB keyboards and mice are USB functions. `bootkeyboard.usbfd` and `bootmouse.usbfd` serve them until `hid.usbfd` can be loaded from disk; after that two tasks, `HID Keyboard` and `HID Mouse`, run at priority 10 [Live].
- Joysticks and gamepads belong to AmigaInput.library, whose drivers are libraries with `AINS_InitDriver()`, `AINS_TestUnit()`, `AINS_Read()`, `AINS_Read_KBD()`, `AINS_SetEventMode()` and `AINS_CleanUp()`. The driver may have to install a timer interrupt itself, and `AINS_Read()` returns the state sampled there [AutoDoc: `AI_Driver.doc`]. None of these drivers is in memory until a program uses the library [Live].

`gameport.device` does not exist on the X5000 and the Sam460ex. Version 52.1 opens on a Pegasos II and on a Classic Amiga [Live].

### Serial

`serial.device` 54.1 is a plain Exec device from `DEVS:`. It contains a table of machines with their UART addresses instead of finding hardware [RE: x5000-emu, `docs/x5000-peripherals.md` §3.4]. It is also the clearest case of claiming hardware late: opening unit 1 added a server on virtual interrupt 53, and closing it removed the server again, both visible in the kernel log [Live]. `parallel.device` does not exist on the X5000 and the Sam460ex; it opens on a Pegasos II (53.1) and on a Classic Amiga (52.1) [Live].

### Printers

Printing has two layers. `printer.device` formats text and graphics with a driver from `DEVS:Printers`, then writes to a port device such as `usbprinter.device` or `printtofile.device`. The printer driver is not a library: it is a loadable file with a table of functions. In the tested installation `Generic` and `PostScript` are PowerPC ELF files, while `File` is still a 68k Hunk file and thus runs under emulation [Live].

### Resources

Resources give access to small shared pieces of hardware. The tested system has `i2c.resource`, `battclock.resource`, `kerneltiming.resource` and others [Live]. Because `OpenResource()` returns a naked pointer, each resource documents its own use. `i2c.resource` returns an interface pointer per bus, with a lock that keeps a transaction together [AutoDoc: `i2cres.doc`]. `fsldma.resource`, the interface to the DMA engines of the P5020, is documented in the SDK for the X5000 but was not in the resource list of the tested system with FE Update 1 [AutoDoc: `fsldmares.doc`] [Live]. The X5000 kernels of FE Update 2 and 3 contain it ([Kernel and DOS History](../16_updates/kernel_dos_history.md)).

## Interrupts, DMA and buffers compared

| Class | Finds hardware by | Interrupt server | Who moves the data | Buffer handling |
|---|---|---|---|---|
| Block (on-chip) | constant address | one per port, 84 and 85 | controller DMA | `StartDMA()` list of the caller's buffer |
| Block (PCI IDE) | PCI ID | `MapInterrupt()` result | controller DMA or PIO | `CacheClearE()` calls [RE: scan of call offset 492] |
| File system | mount entry | none | block device | passes the caller's pointer down |
| Graphics | PCI ID table | 56 (vertical blank) | CPU into video memory and into the command FIFO (`ATIRadeon.chip`) | cache-inhibited windows; the register window is guarded too |
| 3D | front library | not documented | the card | resources in video memory |
| Audio | PCI ID, at library init | 57 with an ES1370 | card DMA | own buffer, cache flush per block |
| Network | constant address or PCI ID | 112 and 19 on-chip | controller DMA | own buffers, copy hooks of the stack |
| USB host | constant address or PCI class | 60 and 61 | controller DMA | caller's buffer, faster if cache aligned |
| USB function | descriptors | none | host controller | caller's buffer |
| AmigaInput | PCI or USB | timer interrupt | CPU | none |
| Serial | table of machines | 52 or 53, only while open | CPU, from the FIFO | not traced |

The numbers are the *virtual* interrupt numbers that `AddIntServer()` takes. Two cards may share one number: with an RTL8139 and an ES1370 on the second PCIe controller, a combination that only the emulator allows, `MapInterrupt()` returned 57 for both, and the servers were chained [Live]. Every PCI server must therefore test its own chip first.

The DMA column hides the most important difference between old and new drivers. Memory is not physically contiguous for a program in general, so a driver must translate the buffer page by page. The current API for it is `StartDMA()`, `GetDMAList()` and `EndDMA()`. Of all drivers in the tested installation only `p5020sata.device`, `p50x0_eth.device` and `eth3com.device` contain calls at the offsets of all three functions [RE: scan of the call offsets 672, 676 and 680 in each module]. How each of the others gets its physical addresses was not traced; the old way is a private contiguous buffer or a translation through the MMU interface. A new driver should follow the three, not the majority. [PCI drivers](pci_drivers.md) shows how.

## What changed against AmigaOS 3.x

The table describes machines designed for PowerPC. On a Classic Amiga the chips and Zorro boards are still there, and so are their drivers: `trackdisk.device`, `scsi.device`, `gameport.device`, `parallel.device`, and an `audio.device` 53.2 that programs Paula [Live]. See [Classic Amigas](../01_hardware/classic_powerpc.md).

| Topic | AmigaOS 3.x | AmigaOS 4 |
|---|---|---|
| Autoconfiguration | Zorro boards, `FindConfigDev()` | PCI scan by the kernel, `pci` interface |
| Device entry | register-based vectors at negative offsets | `__device` interface with `Self` |
| Interrupts | `INTB_PORTS`, Paula level | source of the machine's interrupt controller (MPIC on the X5000), number from `MapInterrupt()` |
| DMA address | `CachePreDMA()` | `StartDMA()`; `CachePreDMA()` is obsolete since V50 [AutoDoc: `exec.doc/CachePreDMA`] |
| Graphics | Picasso96 card and chip files as an add-on | the same architecture inside the system |
| Audio | audio.device on Paula, AHI as an add-on | AHI is the system; `audio.device` 53.3 calls itself a "simple AHI wrapper" in its version text [RE: file strings] |
| USB | third-party stacks | part of the Kickstart |
| Hardware banging | common | no chipset to bang; other hardware belongs to its driver |

The layers are the same as those of a well-equipped AmigaOS 3.x system with a graphics card. What disappeared is the custom chipset below them, and with it `trackdisk.device` for real floppies, `gameport.device`, `parallel.device` and `cd.device` on the X5000. All of these returned an open error there [Live].

## Worked Example: A Driver Inventory

This program lists the driver modules in memory. It copies the facts between `Forbid()` and `Permit()` and prints afterwards, because output waits and a wait would break the exclusion.

```c
#include <exec/execbase.h>
#include <exec/interfaces.h>
#include <proto/exec.h>
#include <stdio.h>
#include <string.h>

#define MAXMOD 160

struct ModInfo
{
    char   name[40];
    uint16 version, revision, open;
    BOOL   isDevice;
    BOOL   native;
};

static struct ModInfo mod[MAXMOD];

/* Copy facts from one Exec list. Call it between Forbid() and Permit(). */
static uint32 collect(struct List *list, BOOL isDevice, uint32 n)
{
    struct Node *node;
    for (node = IExec->GetHead(list); node && n < MAXMOD; node = IExec->GetSucc(node))
    {
        struct Library *lib = (struct Library *)node;
        if (node->ln_Name == NULL)
            continue;
        strlcpy(mod[n].name, node->ln_Name, sizeof(mod[n].name));
        mod[n].version  = lib->lib_Version;
        mod[n].revision = lib->lib_Revision;
        mod[n].open     = lib->lib_OpenCnt;
        mod[n].isDevice = isDevice;
        mod[n].native   = (lib->lib_ABIVersion != 0);
        n++;
    }
    return n;
}

int main(void)
{
    static const char * const suffix[] =
        { ".card", ".chip", ".usbfd", ".usbhcd", ".audio", ".driver", NULL };
    struct ExecBase *base = (struct ExecBase *)SysBase;
    uint32 n = 0, i, k;

    IExec->Forbid();
    n = collect(&base->DeviceList, TRUE, n);
    n = collect(&base->LibList, FALSE, n);
    IExec->Permit();

    for (i = 0; i < n; i++)
    {
        const char *dot = strrchr(mod[i].name, '.');
        BOOL driver = mod[i].isDevice;
        for (k = 0; !driver && dot && suffix[k]; k++)
            driver = (strcmp(dot, suffix[k]) == 0);
        if (driver)
            printf("%-7s %-24s %3u.%-3u open=%-3u %s\n",
                   mod[i].isDevice ? "device" : "library", mod[i].name,
                   mod[i].version, mod[i].revision, mod[i].open,
                   mod[i].native ? "native" : "no interfaces");
    }
    return 0;
}
```

It was run in the emulated X5000. An excerpt of the output [Live]:

```text
device  timer.device              53.2   open=118 native
device  uhci.usbhcd               53.13  open=0   native
device  ehci.usbhcd               53.24  open=2   native
device  p5020sata.device          54.69  open=4   native
device  usbsys.device             53.14  open=10  native
device  p50x0_eth.device          52.6   open=1   native
library PCIGraphics.card          53.15  open=1   native
library ATIRadeon.chip            53.29  open=1   native
library hub.usbfd                 53.10  open=3   native
library hid.usbfd                 53.12  open=2   native
library sb128.audio                5.23  open=1   native
```

The open count shows use, not presence: `uhci.usbhcd` is resident with count 0 because the machine has no UHCI controller. `hub.usbfd` has 3 openers, and `hid.usbfd` has one opener for each input device.

## When to Use Which Contract

| You have | Write |
|---|---|
| A storage controller | an Exec device with the trackdisk and 64-bit commands, `HD_SCSICMD`, and an announcement to mounter.library |
| A PCI network card | a SANA-II device in `DEVS:Networks` |
| A sound card | an AHI library in `DEVS:AHI` and a mode file |
| A USB gadget with a vendor protocol | a function driver, or an ordinary program that claims the interface |
| A gamepad on USB | perhaps nothing: `Generic_usb.driver` may handle it; otherwise an AmigaInput driver |
| A data acquisition card for one program | code in the program itself: `FindDeviceTags()`, `Lock()`, `AddIntServer()` need no driver module |
| A graphics card | not possible from the SDK alone: `BoardInfo` is not documented |

An Exec device is the right default when several tasks must share the hardware, or when existing software expects the class commands. It is the wrong tool when the callers want functions with several arguments and results: every operation has to be squeezed into an IORequest. Then a library, or a device with a `main` interface like `timer.device`, is the better shape.

## Pitfalls

### Expecting a probe callback

*Wrong*: installing a PCI driver in `DEVS:` and waiting for the system to notice the card. *Why*: nothing walks the PCI devices and opens drivers. Only USB has automatic matching. *Right*: hook into the loader of the class: a kicklayout entry, a mode file, an interface file.

### Relying on DOS in a Kickstart driver

*Wrong*: opening dos.library in the init function and failing without it. *Why*: storage, graphics and USB host drivers are initialized before DOS exists. *Right*: treat dos.library as optional and use Exec tasks, not processes, for units.

### Testing for a device with FindName

*Wrong*: searching the device list for `serial.device` to see if the machine has a serial port. *Why*: disk-based devices appear only after the first open. *Right*: call `OpenDevice()` and handle the error.

### Assuming the new style query always works

*Wrong*: treating a failed `NSCMD_DEVICEQUERY` as "not a usable device". *Why*: `p50x0_eth.device` rejects it and works, and `usbsys.device` answers it only in a request from `USBAllocRequest()` ([Device Model](../09_devices/device_model.md#new-style-devices)). *Right*: use the query to find *additional* commands, and keep the class's base set as the fallback.

### What Linux programmers get wrong

There is no `devm_` cleanup and no driver core reference that keeps a module loaded. If a driver is expunged with its interrupt server still installed, the next interrupt jumps into freed memory. A driver releases everything in the reverse order, and `Expunge` must refuse while something is active.

## References

- SDK 54.25: `exec/interfaces.h`, `exec/devices.h`, `dos/filehandler.h`, `libraries/ahi_sub.h`, `devices/newstyle.h`
- AutoDocs: `exec.doc`, `dos.dospackets.doc`, `expansion.doc`, `usbhcd.doc`, `usbfd.doc`, `usbresource.doc`, `ahi_sub.doc`, `AI_Driver.doc`, `i2cres.doc`, `fsldmares.doc`
- x5000-emu, `docs/x5000-peripherals.md` §2, §3.4, §9, §10; `docs/graphics-drivers.md` §1; `docs/audio.md`; `research/drivers/README.md`
- Live measurements: inventory program above, device queries, interrupt servers from the debug kernel log, boot with an RTL8139 and an ES1370 added

## See Also

- [Resident modules](../02_boot/resident_modules.md): start order of the Kickstart drivers
- [DOS boot](../02_boot/dos_boot.md): how block devices become volumes
- [Libraries and interfaces](../03_exec/libraries_and_interfaces.md): the interface mechanism behind every contract
- [Interface catalog](../15_references/interface_catalog.md): sizes of the interfaces of all modules
- [3D overview](../07_3d/3d_overview.md): the 3D driver files
- [Block storage](../09_devices/block_storage.md), [AHI audio](../09_devices/ahi_audio.md), [graphics drivers](../06_graphics/graphics_drivers.md): the three largest classes in depth
- [Audio drivers](audio_drivers.md): an AHI driver step by step
