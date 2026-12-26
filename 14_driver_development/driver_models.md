[← Home](../README.md) · [Driver Development](README.md)

# Driver Models — Contracts, Loading and Hardware Access by Device Class

<!-- type: concept -->

> **Applies to**: AmigaOS 4.1 Final Edition, mainly the drivers of an AmigaOne X5000 with FE Update 1. Classic Amiga, Pegasos II and Sam460ex are named where they differ

## Overview

A driver is a module that knows one piece of hardware and offers it to the rest of the system in a form that others can use. This page is the starting point if you want to write one, or if you want to know which file on your disk serves which hardware. It answers three questions for each class of hardware: what kind of module the driver is, who loads it and when, and how it finds its card.

These answers differ from class to class, because AmigaOS 4 has no common driver model. Each class has its own **contract**, that is, a set of functions or commands that somebody else expects from the driver. Only some of these contracts are Exec devices. A SATA driver is an Exec device. A graphics driver is a library that ends in `.chip`, an audio driver a library that another device opens. A USB function driver is a library that runs as a process, and a joystick driver a library that is read from a timer interrupt.

The classes grew at different times, and each came with its own framework: Picasso96 for graphics, AHI for sound, SANA-II for networks. AmigaOS 4 kept these frameworks and put a new hardware layer below them, but it did not unify them.

This has a consequence that programmers from other systems do not expect. Put a new PCI card into the machine, copy its driver to `DEVS:`, reboot, and nothing happens. No part of the system walks the PCI bus, matches IDs and opens drivers, and nobody calls a `probe()` as in Linux. Only USB matches devices with drivers by itself. For everything else you hook the driver into the framework of its class.

You should know what a library and an interface are ([Libraries and Interfaces](../03_exec/libraries_and_interfaces.md)) and how a program uses a device ([The Device Model](../09_devices/device_model.md)). The contracts are built step by step in other articles: [an Exec device](exec_device_skeleton.md), [a block device](block_device_driver.md) on top of it, [a PCI driver core](pci_drivers.md), [an AHI driver](audio_drivers.md), [a USB function driver](usb_function_driver.md) and [a SANA-II network driver](../10_networking/sana2_drivers.md). What differs from machine to machine is collected in [Drivers Across Machines](drivers_across_machines.md), and a system to try a driver on is described in [A System to Test On](../12_toolchain/test_system.md#a-test-bench-for-drivers).

---

## What All Drivers Share

1. Every native driver is an ELF module with a **resident tag** and at least one **interface**. A device exports a manager interface called `__device`, a library exports `__library`. On a Classic Amiga some 68k drivers remain, without interfaces: `trackdisk.device` 52.3, `scsi.device` 52.5 and `paula.audio` 4.33.
2. Hardware on PCI is found through the `pci` interface of expansion.library. Hardware inside the P5020, the processor of the X5000, is not enumerated at all; the driver knows the address.
3. Interrupts go through one call, `IExec->AddIntServer()`, for PCI cards and on-chip units alike.[^common] The number it takes is a *virtual* interrupt number, one number space for all sources of a machine, explained in [Interrupts and Timers](../01_hardware/x5000/interrupts_and_timers.md#three-numbers-for-one-interrupt). The numbers in the sections below are such numbers of an X5000.
4. **Driver code runs in user mode.** A module is not a kernel module in the sense of Linux: "module" says how the code is loaded, not with which rights it runs. The functions of a driver run in the task of their caller or in a task of the driver, in user mode, like any program. Only interrupt servers and soft interrupts run in supervisor mode ([Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md#writing-an-interrupt-server)). Device registers are mapped so that user mode reaches them, and nothing protects a driver from a program or a program from a driver.[^usermode]

---

## Choosing the Contract

| You have | Write |
|---|---|
| A storage controller | an Exec device with the trackdisk and 64-bit commands, `HD_SCSICMD`, and an announcement to mounter.library: [Block Device Driver](block_device_driver.md); the announcement also in [DOS Boot](../02_boot/dos_boot.md) |
| A PCI network card | a SANA-II device in `DEVS:Networks`: [SANA-II Drivers](../10_networking/sana2_drivers.md) and the [example driver](../10_networking/sana2_example_driver.md) |
| A sound card | an AHI library in `DEVS:AHI` and a mode file: [Audio Drivers](audio_drivers.md) |
| A USB gadget with a vendor protocol | a function driver, or an ordinary program that claims the interface: [USB Function Driver](usb_function_driver.md) |
| A gamepad on USB | perhaps nothing: `Generic_usb.driver` may handle it; otherwise an AmigaInput driver, see [Input](#input) |
| A data acquisition card for one program | code in the program itself: `FindDeviceTags()`, `Lock()`, `AddIntServer()` need no driver module, see [PCI Drivers](pci_drivers.md) |
| A graphics card | not possible from the SDK alone: `BoardInfo` is not documented ([Graphics Drivers](../06_graphics/graphics_drivers.md)) |

An Exec device is the right default when several tasks must share the hardware, or when existing software expects the class commands. It is the wrong tool when the callers want functions with several arguments and results: every operation has to be squeezed into an IORequest. Then a library, or a device with a `main` interface like `timer.device`, is the better shape.

A module is not needed at all if one program uses the hardware alone. Start there: the code can move into a module later, and a restart of a program is faster than a reboot.

```mermaid
flowchart TB
    S["New hardware"] --> Q1{"Does a framework of the system<br/>serve this class: storage, network,<br/>sound, USB, game input?"}
    Q1 -->|"yes"| F["The module that the<br/>framework expects:<br/>see the table above"]
    Q1 -->|"no"| Q2{"Does one program use<br/>the hardware alone?"}
    Q2 -->|"yes"| P["No module: the code<br/>in the program"]
    Q2 -->|"no"| Q3{"What do the callers want?"}
    Q3 -->|"commands that queue,<br/>take time, can be aborted"| D["Exec device"]
    Q3 -->|"functions with several<br/>arguments and results"| L["Library, or a device<br/>with a main interface"]
    Q1 -->|"graphics"| G["Not possible from<br/>the SDK alone"]
```

---

## Who Calls Whom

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

The arrows show who calls whom, unless their label says something else. USB is the odd one. `usbsys.device` sits in the middle of its class: it calls the host controller driver below it and starts the function drivers, which send their transfers back through it. `massstorage.usbfd` closes a loop, because it creates `usbdisk.device` and needs mounter.library, so a USB disk appears to DOS as one more block device. Its transfers go through the USB stack and not to a controller of its own ([The USB Stack](../09_devices/usb_stack.md)).

### The Four Module Kinds

| Kind | Exported interface | Called by | Runs in | Classes |
|---|---|---|---|---|
| Exec device | `__device`, 10 methods | any task that has an IORequest | caller's task, then usually a unit task | block, network, serial, keyboard, USB host controller |
| Private library | `main`, contract of the class | exactly one framework module | framework's task, or an interrupt | graphics, 3D, audio, AmigaInput |
| Library started as a program | `main` with `USBFDRunFunction()` or `USBFDRunInterface()` | USB stack | its own process | USB function |
| Handler | DOS packets or a vector port | dos.library | its own process or the caller's | file systems, port handler |

The kind decides in which task or interrupt the code of a driver runs, and with that what it may do there: wait, use DOS, take a semaphore. The picture collects what the class sections below report for the drivers of an X5000:

<img src="assets/driver_contexts.svg" width="1000" alt="Matrix of nine driver classes and three contexts: block, network and serial devices take requests in the caller's task; SATA has a task per port at priority 12, Ethernet a task at priority 20, the USB host driver a task per controller at priority 15; a USB function driver is a process and has no interrupt; graphics, audio and AmigaInput drivers are called by their framework and work in interrupts">

*Read a row from left to right: the left box is entered by others, the middle one belongs to the driver, the right one is entered by the hardware. Only the USB function driver and the file system have nothing on the right.*[^contexts]

A fifth kind, the **resource**, is no driver interface but a lookup by name: `IExec->OpenResource()` returns a pointer and there is no open count, no close and no common structure behind it. Do not look for a library version in one, because most resources are not libraries.

### `__device`: A Library With Two More Methods

The size of a native interface shows how close a device is to a library. The `__library` interface of every library is 92 bytes and the `__device` interface of every device is 100 bytes. An interface has a 60-byte header, so these are 8 and 10 methods. The two extra ones are the last two here:[^common]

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

<img src="assets/library_and_device_interface.svg" width="860" alt="Both manager interfaces begin with the 60 bytes of struct InterfaceData and have the same eight function pointers at offsets 60 to 88; the device interface adds BeginIO at 92 and AbortIO at 96 and is 100 bytes long instead of 92">

*The first eight slots are in the same place in both, and exec creates both kinds of module with the same function; see [Exec Device Skeleton](exec_device_skeleton.md).*

A device may add interfaces of its own next to `__device`, and whether it does tells you much about its character. Drivers for a piece of hardware are plain command devices and export nothing else: `p5020sata.device`, `p50x0_eth.device`, `rtl8139.device`, `serial.device`, `keyboard.device`. The devices that also have a `main` interface are system services: `timer.device`, `input.device`, `console.device`, `clipboard.device`, `ramdrive.device`, `ahi.device`, `usbsys.device`, `diskimage.device`, `printtofile.device`. The one exception is the USB host controller driver, `*.usbhcd`, whose `main` interface manages endpoints.

---

## Who Loads a Driver, and When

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

*The mounter finds the partitions on the left side; their file systems start on the right side. In FE Update 3 `ehci.usbhcd` has −45. More in [Resident Modules](../02_boot/resident_modules.md) and [Startup to Workbench](../02_boot/startup_to_workbench.md).*

**From the Kickstart.** The module is listed in the kicklayout. amigaboot reads the file, and `Kickstart/loader` links it into memory before the kernel starts. Its resident tag is initialized before dos.library exists; `p5020sata.device` prints `Library "dos.library" not found` to the boot log and carries on. Such a driver cannot read a preferences file, cannot start a process and must run from what is in the [kicklayout](../02_boot/kicklayout_and_loader.md).[^loading]

**From disk during startup.** The network device and the audio drivers are loaded by the software that uses them, in the startup scripts.

**On demand.** `IExec->OpenDevice()` finds a device in `DEVS:` when no module of that name is in memory. A name with a path works too: a plain `OpenDevice()` loads and initializes `Networks/rtl8139.device`. The device list that a system shows is therefore a record of what was used, not of what exists.

The same for each class, to look up:

| Class | Module | Opened by | When |
|---|---|---|---|
| Block | `*.device` in Kickstart | its own resident tag starts it; units are announced to mounter.library or listed in `diskboot.config` | cold start, priority −46 |
| Optical | none of its own: the SATA, IDE or USB block driver | `CDFileSystem`, started by the mounter | cold start or medium inserted |
| File system | Kickstart module or `L:` handler | dos.library, at first access or at mount | after the mounter found a partition |
| Graphics | `PCIGraphics.card` and one `*.chip` | graphics.library opens the card, the card opens the chip | cold start, priority 63 |
| Warp3D | `LIBS:Warp3D/HWdrivers/*.library` and `GFXdrivers/*.library` | `Warp3D.library` | first 3D program |
| Warp3D Nova | `LIBS:Warp3DNova/W3DN_*.library` | `Warp3DNova.library` | first 3D program |
| Audio | `DEVS:AHI/*.audio` | `ahi.device` | when the first program opens `ahi.device`: AHI reads the mode files, and each file makes it open the driver that the file names |
| Network | `DEVS:Networks/*.device` | TCP/IP stack, named in `DEVS:NetInterfaces/` | startup scripts |
| USB host | `*.usbhcd` in Kickstart (also `DEVS:USB/hcd`) | `usbsys.device` | priority −48 |
| USB function | `*.usbfd` in Kickstart or `DEVS:USB/fd` | USB stack, by descriptor match | when a device is attached |
| Input | `keyboard.device`, HID function driver, `LIBS:AmigaInput/*.driver` | `input.device`, USB stack, AmigaInput.library | cold start, attach, first use |
| Serial | `serial.device` in `DEVS:` | `OpenDevice()` or the port handler | first use |
| Printer | `printer.device`, then a file in `DEVS:Printers` | `PRT:` or a program | first use |
| Resources | resident module | nobody: `OpenResource()` only looks it up | cold start |

---

## The Classes One by One

Each section describes the contract of one class and how its drivers find their hardware. Read the one that you need.

### Block Devices

The class contract is the trackdisk command set, extended by 64-bit commands and SCSI pass-through. The device answers the new style device query, and the answer is the most reliable description of what it can do. `p5020sata.device` 54.69 reports device type 5 (trackdisk) and these commands:[^block]

| Group | Commands |
|---|---|
| Classic | `CMD_READ` 2, `CMD_WRITE` 3, `CMD_UPDATE` 4, `CMD_CLEAR` 5, `TD_MOTOR` 9, `TD_FORMAT` 0x0B, `TD_CHANGENUM` 0x0D, `TD_CHANGESTATE` 0x0E, `TD_PROTSTATUS` 0x0F, `TD_ADDCHANGEINT` 0x14, `TD_REMCHANGEINT` 0x15, `TD_GETGEOMETRY` 0x16 |
| SCSI | `HD_SCSICMD` 0x1C |
| 64-bit | `NSCMD_TD_READ64` 0xC000, `NSCMD_TD_WRITE64` 0xC001, `NSCMD_TD_FORMAT64` 0xC003 |
| Mounter | `NSCMD_TD_GETGEOMETRY64` 0xA004, `NSCMD_TD_CHANGEUNIT` 0xA005; what the second is for: [Unplugging and Plugging Again](../09_devices/disks_and_partitions.md#unplugging-and-plugging-again) |
| Not named in the SDK headers | 0x1D, 0x1E |

`HD_SCSICMD` is what makes one driver serve disks and optical drives: a file system for CDs sends SCSI commands through it. The driver looks for no PCI device; the two SATA controllers are on the P5020 and their addresses are constants.

Each port has a task at priority 12, `p5020sata.device Port 0` and `Port 1`, and each has an interrupt server named `SATA Interrupt Handler` on virtual interrupts 84 and 85. The driver uses `StartDMA()` and `GetDMAList()` to turn the caller's buffer into physical segments, while we found no such calls in the older PCI IDE drivers (`sii3112ide.device`, `sii3114ide.device`, `it8212ide.device`). From FE Update 2 on, the driver is called `p50x0sata.device` ([Drivers and Network History](../16_updates/drivers_network_history.md)). How a driver announces its units is in [DOS Boot](../02_boot/dos_boot.md). This list says what one existing driver reports; what a new driver has to implement, command by command, is in [Block Device Driver](block_device_driver.md).

### Optical Drives

There is no optical driver class. An ATAPI drive is a unit of the SATA, IDE or USB mass storage driver, and `CDFileSystem` works on that unit. It works just as well on `diskimage.device`, which presents an image file as a drive. A `cd.device` does not exist: `OpenDevice("cd.device", 0, ...)` fails with `IOERR_OPENFAIL` (−1).

### File Systems

A file system is a program that dos.library starts as a process, one per mounted volume. A task list shows for example `ADH0/SmartFilesystem 1.293`, `IDF0/FastFileSystem 53.2` and `ICD0/CDFileSystem 53.4`, each with a priority set by the mount entry. (SmartFilesystem 1.293 is a part of [Enhancer Software](../16_updates/enhancer_software.md), not of AmigaOS.)

The contract exists in two forms. The old one is DOS packets on a message port, the same as in AmigaOS 3.x. The new one, since dos.library 53.95, is the **vector port**: a message port followed by a table of functions.[^fs]

```c sdk=dos/filehandler.h
struct FileSystemVectorPort
{
   struct MsgPort            MP;
   struct FileSystemVectors  FSV;
};
```

dos.library checks the port before each call. When it is a valid vector port and the entry for this function is not `NULL`, DOS calls the function directly in the context of the calling process; otherwise it falls back to a packet. A file system can thus move over function by function.

```mermaid
sequenceDiagram
    participant P as Program
    participant D as dos.library
    participant F as File system process
    participant B as Block device
    P->>D: Read()
    alt DOS packet
        D->>F: packet to the message port
        Note over P,D: the program sleeps:<br/>first task switch
        F->>B: request, io_Data is the caller's buffer
        B-->>F: reply
        F-->>D: the packet returns
        Note over P,D: the program wakes:<br/>second task switch
    else vector port, entry for this function is not NULL
        D->>D: calls the function of the file system,<br/>still in the process of the program
        D->>B: request, io_Data is the caller's buffer
        B-->>D: reply
    end
    D-->>P: result
```

The direct call saves two task switches per operation, but it costs the file system its implicit serialization. With packets one process handled one request at a time; with vectors any number of callers can be inside the code, so the autodoc requires a semaphore or mutex around shared data. A file system never touches interrupts or DMA. It passes the caller's buffer down to the block device in `io_Data`.

### Graphics: Card and Chip

Both modules are libraries with private `main` interfaces, `PCIGraphics.card` with 84 bytes (6 methods) and `ATIRadeon.chip` with 80 bytes (5 methods). The interfaces are only the entrance. The real contract is a Picasso96 `BoardInfo` structure that graphics.library allocates and the chip driver fills with function pointers: set the palette, pan, fill, blit. The SDK does not document it.[^gfx]

The board is found through the `pci` interface. The driver maps nothing itself: it reads the base address of the memory and register windows from the resource ranges. For the vertical blank it installs a server named `VBInt PCIGraphics.card (0)`, at priority 100, on virtual interrupt 56 of the examined machine.

`ATIRadeon.chip` uploads command processor microcode and draws by writing command packets into a FIFO window in the register space. It has no ring buffer in main memory, so the CPU carries every command to the card. Drivers for newer cards use a ring that the card reads by itself; see [Graphics Drivers](../06_graphics/graphics_drivers.md).

### Warp3D and Warp3D Nova

Both APIs repeat the pattern of a front library and private driver libraries. The front library finds out which board is in use and opens the driver for that chip family. The interfaces between them are not in the SDK.

A 3D driver works on a chip that the 2D driver already owns, and how they share the command processor and the interrupts is not documented. On the R200 the 3D commands were seen going through the FIFO code of `ATIRadeon.chip`; for the Radeon HD and RX resource managers see [Graphics Drivers](../06_graphics/graphics_drivers.md#sharing-the-gpu-with-3d). [Warp3D](../07_3d/warp3d.md) and [Warp3D Nova](../07_3d/warp3d_nova.md) cover the APIs above.

### Audio

The driver is a library whose `main` interface has the `AHIsub_` functions, documented for third parties: `AHIsub_AllocAudio()`, `AHIsub_Start()`, `AHIsub_Update()`, `AHIsub_Stop()`, `AHIsub_GetAttr()`, `AHIsub_HardwareControl()` and a few more. The driver tells AHI in the return value of `AHIsub_AllocAudio()` how much it wants to do itself. With `AHISF_MIXING` AHI mixes the channels in software and calls back into its mixer through a hook in the control structure.[^audio]

The hardware is found by **library initialization failing or not**. The first program that opens `ahi.device`, on a stock system the start sound, makes AHI read the mode files in `DEVS:AudioModes`, and each file causes its driver to be opened ([AHI](../09_devices/ahi_audio.md)). The driver looks for its PCI IDs during its library init and gives up when there is no card. In the log this reads as a series of `Initializing native autoinit fm801.audio` followed by `Library "fm801.audio" not found`. With an ES1370 in the machine, `sb128.audio` prints `SB128 found!`, installs an interrupt server on virtual interrupt 57 and stays loaded.

The autodoc asks drivers not to mix in the hardware interrupt but to signal a task or cause a software interrupt. It also warns that the driver must clear the CPU caches when the card reads the buffer by DMA.

### Network

A network driver is a SANA-II device: `CMD_READ` and `CMD_WRITE` for packets, and a set of `S2_` commands for address, multicast and link state. The stack passes copy functions as tags at open time (`S2_CopyToBuff`, `S2_CopyFromBuff`), so the driver does not have to know the buffer format of the stack. Those of Roadshow are 68k code; a hook for native calls follows with the command `S2_SANA2HOOK`, see [SANA-II Drivers](../10_networking/sana2_drivers.md).[^net]

The interface file names the device; nothing is probed:

```text
device=p50x0_eth.device
hardwaretype=Ethernet
configure=dhcp
```

Drivers differ in how much of the new style convention they follow. `rtl8139.device` 53.5 answers `NSCMD_DEVICEQUERY` with type 7 (SANA-II) and lists the extensions `S2_ADDMULTICASTADDRESSES` 0xC000, `S2_DELMULTICASTADDRESSES` 0xC001 and `S2_SANA2HOOK` 0xC008. `p50x0_eth.device` 52.6, which belongs to [Enhancer Software](../16_updates/enhancer_software.md), rejects the query with `IOERR_NOCMD` (−3). It runs a task `P50x0 Ethernet` at priority 20 and has servers on virtual interrupts 112, the Frame Manager of the chip, and 19, the interrupt line of the Ethernet PHY.

### USB Host Controllers

A host controller driver (HCD) is an Exec device with two halves. The `main` interface (`struct USBHCDIFace`, 120 bytes in all three HCDs of the X5000) manages functions and endpoints: initialize the root hub, add a function, add and remove an endpoint. The transfers themselves are `CMD_READ` and `CMD_WRITE` requests with an extended IORequest.[^usb]

`ehci.usbhcd` serves the two controllers inside the P5020 and also PCI cards. It recognizes the machine first (`[EHCI] Found P50xx CPU` in the log), then starts one task per controller at priority 15 and one interrupt server each, on 60 and 61. A unit belongs to the USB stack; a program that opens it gets error −6 (`IOERR_UNITBUSY`).

There is no guide for this class in this base. Start from `usbhcd.doc` of the SDK, which describes the interface method by method.

### USB Function Drivers

A function driver is a library with a `main` interface of 8 methods, and the stack runs one of them, `USBFDRunFunction()` or `USBFDRunInterface()`, on a new process. It matches descriptors, not addresses. The driver sees neither interrupts nor DMA: it allocates endpoints from the stack and sends requests with ordinary buffers. [The USB Stack](../09_devices/usb_stack.md) has the details.

### Input

Input has three separate models:[^input]

- `keyboard.device` is an Exec device inherited from the classic system and still opened by `input.device`. It knows `ps2.resource`, `psc.resource` and `cw_keyboard.device` as hardware sources. None of them exists on the X5000, so there it seems to have no hardware behind it.
- USB keyboards and mice are USB functions. `bootkeyboard.usbfd` and `bootmouse.usbfd` serve them until `hid.usbfd` can be loaded from disk; after that two tasks, `HID Keyboard` and `HID Mouse`, run at priority 10.
- Joysticks and gamepads belong to AmigaInput.library, whose drivers are libraries with `AINS_InitDriver()`, `AINS_TestUnit()`, `AINS_Read()`, `AINS_Read_KBD()`, `AINS_SetEventMode()` and `AINS_CleanUp()`. The driver may have to install a timer interrupt itself, and `AINS_Read()` returns the state sampled there. None of these drivers is in memory until a program uses the library.

`gameport.device` does not exist on the X5000 and the Sam460ex. Version 52.1 opens on a Pegasos II and on a Classic Amiga.

There is no guide for an AmigaInput driver here either. The SDK has `AI_Driver.doc` with the six functions and `libraries/amigainput.h`; the application side is in [AmigaInput](../09_devices/amigainput.md).

### Serial

`serial.device` 54.1 is a plain Exec device from `DEVS:`. It contains a table of machines with their UART addresses instead of finding hardware. It is also the clearest case of claiming hardware late: opening unit 1 adds a server on virtual interrupt 53, and closing it removes the server again. On the X5000 this unit leads nowhere: the board uses the pins of the third serial port as handshake lines of the first. `parallel.device` does not exist on the X5000 and the Sam460ex; it opens on a Pegasos II (53.1) and on a Classic Amiga (52.1).[^serial]

A driver for another serial chip is an Exec device with the commands of `devices/serial.h`; `serial_dev.doc` of the SDK describes each of them, and the [skeleton](exec_device_skeleton.md) is the frame. Old programs of this class are often 68k code, so read [68k callers](exec_device_skeleton.md#from-the-skeleton-to-hardware) there before you leave out the jump table. No such driver was written for this base.

### Printers

Printing has two layers. `printer.device` formats text and graphics with a driver from `DEVS:Printers`, then writes to a port device such as `usbprinter.device` or `printtofile.device`. The printer driver is not a library: it is a loadable file with a table of functions. In the examined installation `Generic` and `PostScript` are PowerPC ELF files, while `File` is still a 68k Hunk file and thus runs under emulation.

### Resources

Resources give access to small shared pieces of hardware, such as `i2c.resource`, `battclock.resource` and `kerneltiming.resource`. Because `OpenResource()` returns a naked pointer, each resource documents its own use. `i2c.resource` returns an interface pointer per bus, with a lock that keeps a transaction together.[^resources]

`fsldma.resource`, the interface to the DMA engines of the P5020, is documented in the SDK for the X5000, but FE Update 1 does not have it. The X5000 kernels of FE Update 2 and 3 contain it ([Kernel and DOS History](../16_updates/kernel_dos_history.md)).

---

## Interrupts, DMA and Buffers Compared

| Class | Finds hardware by | Interrupt server | Who moves the data | Buffer handling |
|---|---|---|---|---|
| Block (on-chip) | constant address | one per port, 84 and 85 | controller DMA | `StartDMA()` list of the caller's buffer |
| Block (PCI IDE) | PCI ID | `MapInterrupt()` result | controller DMA or PIO | `CacheClearE()` calls |
| File system | mount entry | none | block device | passes the caller's pointer down |
| Graphics | PCI ID table | 56 (vertical blank) | CPU into video memory and into the command FIFO (`ATIRadeon.chip`) | cache-inhibited windows; the register window is guarded too |
| 3D | front library | not documented | the card | resources in video memory |
| Audio | PCI ID, at library init | 57 with an ES1370 | card DMA | own buffer, cache flush per block |
| Network | constant address or PCI ID | 112 and 19 on-chip | controller DMA | own buffers, copy hooks of the stack |
| USB host | constant address or PCI class | 60 and 61 | controller DMA | caller's buffer, faster if cache aligned |
| USB function | descriptors | none | host controller | caller's buffer |
| AmigaInput | PCI or USB | timer interrupt | CPU | none |
| Serial | table of machines | 52 or 53, only while open | CPU, from the FIFO | not traced |

The numbers are the *virtual* interrupt numbers that `AddIntServer()` takes, on an X5000 ([Interrupts and Timers](../01_hardware/x5000/interrupts_and_timers.md#numbers-of-the-x5000)). A driver for a PCI card never writes such a number down: it asks `MapInterrupt()`. Two cards may share one number: with an RTL8139 and an ES1370 on the second PCIe controller, a combination that only the emulator allows, `MapInterrupt()` returned 57 for both, and the servers were chained. **Every PCI server must therefore test its own chip first.**

The column on buffers hides the most important difference between old and new drivers. Memory is not physically contiguous for a program in general, so a driver must translate the buffer page by page. The current API for it is `StartDMA()`, `GetDMAList()` and `EndDMA()`. But in the whole FE Update 1 installation only `p5020sata.device`, `p50x0_eth.device` and `eth3com.device` seem to use all three. The old way is a private contiguous buffer or a translation through the MMU interface; which of the two each of the others takes, we have not traced. A new driver should follow the three, not the majority. [PCI Drivers](pci_drivers.md) shows how.[^dma]

---

## Complete Example: List the Drivers in Memory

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

An excerpt of its output on the emulated X5000:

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

---

## Best Practices

1. Find out first who will call your driver; that decides its form.
2. Take the function and command set from the header of the class, and implement the base set completely.
3. Look for the hardware in the init function or in `Open()`, and fail cleanly when it is absent.
4. Test your own chip first in every PCI interrupt server: lines are shared.
5. Translate buffers with `StartDMA()`, `GetDMAList()` and `EndDMA()`.
6. Use tasks instead of processes, and no DOS, in a driver that belongs into the Kickstart; see [As a Kickstart Module](exec_device_skeleton.md#as-a-kickstart-module) for the resident flags and the state of what was tried.
7. Stop a bus-master card at a restart with a [reset callback](reset_callbacks.md).
8. Release everything in reverse order, and refuse `Expunge` while something is active.

---

## Pitfalls

### 1. Waiting for the Probe

A PCI driver in `DEVS:` waits forever for the system to notice its card, because nothing walks the PCI devices and opens drivers. Hook into the loader of the class instead: a kicklayout entry, a mode file, an interface file.

### 2. DOS Before DOS

```c fragment
/* Wrong in the init function of a Kickstart driver */
DOSBase = IExec->OpenLibrary("dos.library", 53);
if (DOSBase == NULL)
    return NULL;            /* always taken during a cold start */
```

Storage, graphics and USB host drivers are initialized before DOS exists. If your init function opens dos.library and fails without it, the driver never starts. Treat dos.library as optional and use Exec tasks, not processes, for units.

### 3. The Device That Is Not in the List

```c fragment
/* Wrong: says "no" until somebody has opened the device */
found = IExec->FindName(&base->DeviceList, "serial.device") != NULL;

/* Right: open it and look at the result */
found = IExec->OpenDevice("serial.device", 0, io, 0) == 0;
```

Disk-based devices appear in the list only after the first open. If the open succeeds, close the device again.

### 4. The Query as a Verdict

A failed `NSCMD_DEVICEQUERY` does not mean "not a usable device". `p50x0_eth.device` rejects it and works, and `usbsys.device` answers it only in a request from `USBAllocRequest()` ([Device Model](../09_devices/device_model.md#new-style-devices)). Use the query to find *additional* commands, and keep the class's base set as the fallback.

### 5. The Forgotten Interrupt Server

If a driver is expunged with its interrupt server still installed, the next interrupt jumps into freed memory. Nothing cleans up for you, as `devm_` functions do in Linux, and no reference of a driver core keeps the module loaded. A driver releases everything in the reverse order, and `Expunge` must refuse while something is active.

---

## Compared With AmigaOS 3.x and Other Systems

The layers are the same as those of a well-equipped AmigaOS 3.x system with a graphics card. What disappeared is the custom chipset below them, and with it `trackdisk.device` for real floppies, `gameport.device`, `parallel.device` and `cd.device` on the X5000.

| Topic | AmigaOS 3.x | AmigaOS 4 |
|---|---|---|
| Autoconfiguration | Zorro boards, `FindConfigDev()` | PCI scan by the kernel, `pci` interface |
| Device entry | register-based vectors at negative offsets | `__device` interface with `Self` |
| Interrupts | `INTB_PORTS` or `INTB_EXTER`, Paula levels 2 and 6 | source of the machine's interrupt controller (MPIC on the X5000), number from `MapInterrupt()` |
| DMA address | `CachePreDMA()` | `StartDMA()`; `CachePreDMA()` is obsolete since V50 |
| Graphics | Picasso96 card and chip files as an add-on | the same architecture inside the system |
| Audio | audio.device on Paula, AHI as an add-on | AHI is the system; `audio.device` 53.3 calls itself a "simple AHI wrapper" in its version text |
| USB | third-party stacks | part of the Kickstart |
| Hardware banging | possible, the chip registers are documented | no chipset to bang; other hardware belongs to its driver |

This describes machines designed for PowerPC.[^old] On a Classic Amiga the chips and Zorro boards are still there, and so are their drivers: `trackdisk.device`, `scsi.device`, `gameport.device`, `parallel.device`, and an `audio.device` 53.2 that programs Paula. See [Programming a Classic Amiga](machine_classic.md#old-drivers-run-in-emulation).

A driver author from Linux or Windows will look for these things:[^others]

| You look for | Linux | Windows | AmigaOS 4 |
|---|---|---|---|
| Match a card with its driver | ID table and `probe()` | Plug and Play manager, INF file | only for USB; otherwise the driver searches |
| List of all hardware | sysfs | Plug and Play device tree | none |
| One form for all drivers | kernel module with a class interface | driver object with dispatch table | device, library or handler, by class |
| Shared interrupt line | flag in `request_irq()` | declared resource | every line is shared |
| Protect data shared with the interrupt handler | `spin_lock_irqsave()` | `KeAcquireInterruptSpinLock()` | `Disable()` and `Enable()` in the task, nothing in the server: one core runs all tasks and servers ([pitfall 2 there](../03_exec/interrupts_and_exceptions.md#2-the-lock-in-a-handler)) |
| Protect data shared by tasks | mutex | mutex object | mutex or signal semaphore ([Synchronization](../03_exec/synchronization.md)) |
| Limit of the card's DMA addresses | DMA mask | `DEVICE_DESCRIPTION` | nothing; the driver checks the addresses ([PCI Drivers](pci_drivers.md#compared-with-other-systems)) |
| Stop the card at shutdown | `shutdown()` | `IRP_MN_SET_POWER` | `AddResetCallback()`, for a restart only: [Reset and Reboot](reset_callbacks.md) |
| Scatter-gather list | `dma_map_sg()` | `GetScatterGatherList()` | `StartDMA()`, `GetDMAList()` |
| Protection between drivers | none in the kernel | none in the kernel | none |

---

## FAQ

**Where do I put my driver file?** Where its framework looks: `DEVS:AHI` for audio, `DEVS:Networks` for a network card, `DEVS:USB/fd` for a USB function, the kicklayout for storage. The [table of classes](#who-loads-a-driver-and-when) lists all of them.

**Must a driver be in the Kickstart?** Only if it is needed before dos.library runs, for example for the boot disk or the first screen.

---

## References

- SDK 54.25: `exec/interfaces.h`, `exec/devices.h`, `dos/filehandler.h`, `libraries/ahi_sub.h`, `devices/newstyle.h`
- AutoDocs: `exec.doc`, `dos.dospackets.doc`, `expansion.doc`, `usbhcd.doc`, `usbfd.doc`, `usbresource.doc`, `ahi_sub.doc`, `AI_Driver.doc`, `i2cres.doc`, `fsldmares.doc`
- x5000-emu, `docs/x5000-peripherals.md` §2, §3.4, §9, §10; `docs/graphics-drivers.md` §1; `docs/audio.md`; `research/drivers/README.md`

## See Also

- [Resident modules](../02_boot/resident_modules.md): start order of the Kickstart drivers
- [DOS boot](../02_boot/dos_boot.md): how block devices become volumes
- [Libraries and interfaces](../03_exec/libraries_and_interfaces.md): the interface mechanism behind every contract
- [Interface catalog](../15_references/interface_catalog.md): sizes of the interfaces of all modules
- [3D overview](../07_3d/3d_overview.md): the 3D driver files
- [Block storage](../09_devices/block_storage.md), [AHI audio](../09_devices/ahi_audio.md), [graphics drivers](../06_graphics/graphics_drivers.md): the three largest classes in depth
- [Audio drivers](audio_drivers.md): an AHI driver step by step
- [Block device driver](block_device_driver.md), [SANA-II drivers](../10_networking/sana2_drivers.md), [USB function driver](usb_function_driver.md): the other guides
- [Interrupts and Exceptions](../03_exec/interrupts_and_exceptions.md) and [Interrupts and Timers of the X5000](../01_hardware/x5000/interrupts_and_timers.md): rules for a server, and the numbers
- [Caches and DMA](../17_powerpc/caches_and_dma.md): what a device and the CPU must agree on
- [Writing a library](../04_executables/writing_a_library.md): the module frame that every driver starts from
- [Kernel debug output](../13_diagnostics/kernel_debug_output.md): the first tool of a driver author
- [Reset and reboot](reset_callbacks.md): stopping a card before a restart
- [Drivers across machines](drivers_across_machines.md): X5000, X1000, Sam460ex, Pegasos II and Classic compared for a driver

[^common]: `exec/interfaces.h`, `expansion.doc`, `exec.doc/AddIntServer` and `exec.doc/OpenResource`. The fixed addresses are listed in x5000-emu, `docs/x5000-peripherals.md`. Interface names and sizes, the resource list and the second interfaces of devices come from the emulated X5000 (kernel 53.89), the 68k drivers from an emulated Classic Amiga.
[^usermode]: Supervisor mode for servers: `exec.doc/AddIntServer` and [Exceptions and Privilege](../17_powerpc/exceptions_and_privilege.md). User access to device windows: attributes read with `GetMemoryAttrs()` on the emulated X5000, see [Memory Attributes of a BAR](../01_hardware/x5000/pcie.md#memory-attributes-of-a-bar). That module functions run in user mode follows from how they are called, as plain function calls through an interface from the caller's task; the example of [PCI Drivers](pci_drivers.md) reached its card from an ordinary program.
[^contexts]: The cells repeat the sections of [The Classes One by One](#the-classes-one-by-one) and their footnotes; the audio row also uses [Audio Drivers](audio_drivers.md#mix-in-a-software-interrupt-not-in-a-task). All of it was observed on the emulated X5000 with kernel 53.89.
[^loading]: Boot log and module lists of the emulated X5000, kernel 53.89. The USB rows of the table follow `usbresource.doc` and `usbfd.doc`; the 3D files are described in the [3D overview](../07_3d/3d_overview.md).
[^block]: Query, tasks and interrupt servers on the emulated X5000; the mounter commands are defined in `libraries/mounter.h`. Addresses from x5000-emu, `docs/x5000-peripherals.md` §9; they and the interrupts agree with the P5020 manual, section 21.3 and table 25-1. The DMA calls were found as interface call offsets 672 and 680 in `p5020sata.device.kmod` 54.69 and looked for in the IDE drivers in the same way.
[^fs]: `dos/filehandler.h` and `dos.dospackets.doc`.
[^gfx]: Interface sizes and the interrupt server from the emulated X5000. `BoardInfo` and the FIFO from x5000-emu, `docs/graphics-drivers.md` §1 and §7.1; the 3D commands on the R200 from `docs/qemu-patches.md` §3.152.
[^audio]: `ahi_sub.doc`, for the interrupt and cache rules under `AHIsub_Start`. The log lines come from the emulated X5000, without and with an emulated ES1370.
[^net]: Tags and commands from `devices/sana2.h`; the answers to the query, the task and the interrupts from the emulated X5000. What the two interrupts are: P5020 manual, table 25-1 (Frame Manager, internal interrupt 80), and board manual, table 4 (external interrupt 3, PHY 1).
[^usb]: Structure of the interface from `usbhcd.doc`; the size, the tasks, the interrupts and the refused open from the emulated X5000. The interrupts agree with the P5020 manual, table 25-1.
[^input]: The hardware sources are strings in `keyboard.device.kmod` 53.12. Tasks and loaded modules from the emulated X5000. The driver functions are described in `AI_Driver.doc`. `gameport.device` was opened on four emulated machines.
[^serial]: The table of machines from x5000-emu, `docs/x5000-peripherals.md` §3.4; the interrupt server from the kernel log of the emulated X5000. Pins: the board manual, section 4.2, names two serial ports, the first with RTS and CTS; by the P5020 manual, sections 3.5.2 and 4.6.4.1, these two pins are those of UART 3, and the configuration word on the examined boot card selects RTS and CTS. `parallel.device` was opened on four emulated machines.
[^resources]: `i2cres.doc` and `fsldmares.doc`, compared with the resource list of the emulated X5000 with FE Update 1.
[^dma]: Interrupts from the kernel log of the emulated X5000. For DMA every driver module was searched for calls at the interface offsets 672, 676 and 680, and for `CacheClearE()` at 492. `CachePreDMA()` is declared obsolete since V50 in `exec.doc/CachePreDMA`; the "AHI wrapper" is a text in the file of audio.device 53.3.
[^old]: AmigaOS 3.x: [`FindConfigDev()`](http://amigadev.elowar.com/read/ADCD_2.1/Libraries_Manual_guide/node0417.html), [`BeginIO()`](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node0023.html), [`CachePreDMA()`](http://amigadev.elowar.com/read/ADCD_2.1/Includes_and_Autodocs_3._guide/node01F3.html); the [external interrupts](http://amigadev.elowar.com/read/ADCD_2.1/Hardware_Manual_guide/node0168.html) and the [sound hardware](http://amigadev.elowar.com/read/ADCD_2.1/Hardware_Manual_guide/node00D7.html) in the *Hardware Reference Manual*; [P96 driver development](https://wiki.icomp.de/wiki/P96_Driver_Development); [AHI 4.18](https://aminet.net/package/driver/audio/ahiusr_4.18); [Poseidon](https://aminet.net/package/driver/other/PoseidonMain) as an example of a USB stack.
[^others]: Linux: [PCI drivers](https://docs.kernel.org/PCI/pci.html), [driver model and sysfs](https://docs.kernel.org/driver-api/driver-model/overview.html), [DMA API](https://docs.kernel.org/core-api/dma-api-howto.html), ["No memory protection"](https://docs.kernel.org/kernel-hacking/hacking.html). Windows: [device nodes and the device tree](https://learn.microsoft.com/en-us/windows-hardware/drivers/gettingstarted/device-nodes-and-device-stacks), [INF files](https://learn.microsoft.com/en-us/windows-hardware/drivers/install/overview-of-inf-files), [driver objects](https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/introduction-to-driver-objects), [resource descriptors](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/ns-wdm-_cm_partial_resource_descriptor) for shared interrupts, [`GetScatterGatherList()`](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nc-wdm-pget_scatter_gather_list), [user mode and kernel mode](https://learn.microsoft.com/en-us/windows-hardware/drivers/gettingstarted/user-mode-and-kernel-mode). The rows on locking, the DMA limit and shutdown: Linux [locking](https://docs.kernel.org/kernel-hacking/locking.html), and `shutdown` and the DMA mask in the PCI and DMA pages above; Windows [`KeAcquireInterruptSpinLock()`](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nf-wdm-keacquireinterruptspinlock), [mutex objects](https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/introduction-to-mutex-objects), [`DEVICE_DESCRIPTION`](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/ns-wdm-_device_description), [`IRP_MN_SET_POWER`](https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/irp-mn-set-power). AmigaOS: `exec.doc/Disable`, `exec.doc/AddResetCallback`.
